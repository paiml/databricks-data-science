"""The recursive Elo keeps to the rules Spark has for WITH RECURSIVE.

Measured on Apache Spark 4.2.1: a recursive reference may not sit in an aggregate, a window function, a sort, or on the
optional side of an outer join, and the recursion stops at 100 steps unless MAX RECURSION LEVEL says otherwise.
"""

from __future__ import annotations

import re

import pytest

from dbx_ds import nbcells, sqldemo
from tests.conftest import REPO

NOTEBOOK = "notebooks/course5_sports_analytics_sql.sql"  # gives its recursion to DuckDB, which has no step limit
SOURCES = ["sql/elo_dbx.sql", "sql/c5_views.sql"]
FULL_REPLAY_STEPS = 1694  # max(day) of elo_sides on the full database


def _text(name: str) -> str:
    """The file, or for the notebook its cells without the MAGIC marks."""
    text = (REPO / name).read_text()
    return "\n".join(cell.source for cell in nbcells.parse(text)) if name == NOTEBOOK else text


def _recursive_steps(name: str) -> list[tuple[int, str]]:
    """(recursion level, text of the recursive step) of every recursive query in the file."""
    text = "\n".join(sqldemo.strip_comments(line) for line in _text(name).splitlines())
    pattern = r"state\(day, pid, team, rating\)(?: MAX RECURSION LEVEL (\d+))? AS \((.*?)\n\)"
    return [(int(level or 100), body.split("UNION ALL", 1)[1]) for level, body in re.findall(pattern, text, re.S)]


@pytest.mark.parametrize("name", [*SOURCES, NOTEBOOK])
def test_recursive_step_uses_only_what_spark_allows(name: str) -> None:
    steps = _recursive_steps(name)
    assert len(steps) == _text(name).count("WITH RECURSIVE\n") > 0
    for level, step in steps:
        assert FULL_REPLAY_STEPS < level or name == NOTEBOOK
        assert not re.search(
            r"\b(OVER|GROUP BY|ORDER BY|DISTINCT|OUTER|LEFT|RIGHT|FULL|max|min|sum|count|avg)\b", step, re.I
        )


def test_for_duckdb_removes_the_recursion_clause_and_nothing_else() -> None:
    sql = "WITH RECURSIVE s(a) MAX RECURSION LEVEL 2000 AS (SELECT 1) SELECT * FROM s"
    assert sqldemo.for_duckdb(sql) == "WITH RECURSIVE s(a) AS (SELECT 1) SELECT * FROM s"
    for name in SOURCES:
        text = (REPO / name).read_text()
        assert sqldemo.for_duckdb(text) == text.replace(" MAX RECURSION LEVEL 2000", "") != text


def test_only_the_view_of_many_parameter_pairs_passes_the_row_limit() -> None:
    """One pair is about 507,000 rows on the full database. Two pass Spark's limit of 1,000,000 for a recursion."""
    assert "SELECT day, pid, team, rating FROM state LIMIT ALL;" in (REPO / "sql/c5_views.sql").read_text()
    for name in ("sql/elo_dbx.sql", NOTEBOOK):
        pairs = re.findall(r"params\(pid, .*?\) AS \(\n  VALUES \((.*)\)\n\)", _text(name))
        assert len(pairs) == _text(name).count("WITH RECURSIVE\n")
        assert all(pair.count("(") == pair.count("CAST(") for pair in pairs)


@pytest.mark.parametrize("name", [*SOURCES, NOTEBOOK])
def test_no_cast_to_varchar_without_a_length(name: str) -> None:
    """Spark wants VARCHAR(n) or STRING."""
    assert not re.search(r"\bAS VARCHAR\)", (REPO / name).read_text())
