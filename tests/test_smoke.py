"""The Databricks smoke test runs on local data and carries the Elo query of the repo."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pytest

from dbx_ds import data, queries, sqldemo
from tests.conftest import FIXTURE, REPO

SMOKE = REPO / "docs" / "smoke" / "smoke_test.sql"
ELO = sqldemo.normalise(sqldemo.parse((REPO / "sql" / "elo_dbx.sql").read_text())[0][1])


def _cells() -> dict[str, str]:
    """Check number to SQL, comments dropped."""
    out = {}
    for chunk in SMOKE.read_text().split("-- COMMAND ----------")[1:]:
        match = re.match(r"\s*-- check (\d+)", chunk)
        if match:
            out[match.group(1)] = sqldemo.normalise("\n".join(map(sqldemo.strip_comments, chunk.splitlines()))).rstrip(
                ";"
            )
    return out


def _local(sql: str, folder: Path) -> str:
    return sqldemo.for_duckdb(re.sub(r"parquet\.`/Volumes/[^`]*/(\w+\.parquet)`", rf"read_parquet('{folder}/\1')", sql))


def test_every_check_runs_and_only_the_last_one_fails() -> None:
    con = duckdb.connect()
    con.execute("CREATE MACRO assert_true(ok, message) AS CASE WHEN ok THEN NULL ELSE error(message) END")
    cells = _cells()
    assert list(cells) == [str(n) for n in range(1, len(cells) + 1)]
    *good, bad = cells.values()
    shown = {number: con.execute(_local(sql, FIXTURE)).fetchall() for number, sql in zip(cells, good, strict=False)}
    assert (
        shown["1"][0][1] == "dbx_ds_smoke"
    )  # a schema of its own: the reader's tables called Match or Team stay as they are
    assert shown["4"] == [(760, con.execute("SELECT count(DISTINCT date) FROM Match").fetchone()[0], 33)]  # type: ignore[index]
    with pytest.raises(duckdb.Error, match="negative goals"):
        con.execute(bad).fetchall()


def test_the_elo_checks_are_the_repo_query() -> None:
    elo_cells = [sql for sql in _cells().values() if "WITH RECURSIVE" in sql]
    one_season, everything = (re.sub(r"^CREATE OR REPLACE TABLE \w+ AS ", "", sql) for sql in elo_cells)
    assert everything == ELO
    assert one_season.replace(" AND season = '2008/2009'", "") == ELO != one_season


def test_the_full_replay_check_equals_python() -> None:
    con = data.connect(FIXTURE)
    sql = [s for s in _cells().values() if "WITH RECURSIVE" in s][1]
    con.execute(_local(sql, FIXTURE))
    rows = con.execute("SELECT season, team_api_id, rating FROM smoke_elo ORDER BY season, team_api_id").fetchall()
    assert rows == queries.python_elo(con)


def test_the_one_season_check_equals_python() -> None:
    """The fixture has no 2008/2009, so the same query runs on the first season it has."""
    con = data.connect(FIXTURE)
    first = queries.python_elo(con)[0][0]
    sql = next(s for s in _cells().values() if "WITH RECURSIVE" in s).replace("2008/2009", first)
    con.execute(_local(sql, FIXTURE))
    rows = con.execute("SELECT season, team_api_id, rating FROM smoke_elo_season ORDER BY team_api_id").fetchall()
    assert rows == [row for row in queries.python_elo(con) if row[0] == first] != []
