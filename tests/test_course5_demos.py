"""Course 5: every demo lesson is a cell of the SQL notebook and prints the committed output."""

from __future__ import annotations

import os
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import duckdb
import pytest

from dbx_ds import allleague, course4, data, eloplus, nbcells, queries, sqldemo
from tests.conftest import FIXTURE, REPO

NOTEBOOK = REPO / "notebooks" / "course5_sports_analytics_sql.sql"
GUIDE = REPO / "docs" / "course5" / "RUN-ON-DATABRICKS.md"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))
DEMOS = "1.1.5 1.2.4 1.3.2 1.3.3 1.3.5 2.1.3 2.1.5 2.2.2 2.2.4 2.3.3 2.3.4 3.1.3 3.1.4".split()
SEASON = "2015/2016"


@pytest.fixture(scope="module")
def ran() -> nbcells.Run:
    return nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FIXTURE)


@pytest.fixture(scope="module")
def con(ran: nbcells.Run) -> Any:
    return ran.namespace["spark"].con


@pytest.fixture(scope="module")
def analysis() -> course4.Analysis:
    return course4.analyse(data.connect(FIXTURE))


def test_each_demo_lesson_has_a_cell_in_lesson_order() -> None:
    lessons = [c.lesson for c in nbcells.parse(NOTEBOOK.read_text()) if c.lesson]
    assert list(dict.fromkeys(lessons)) == DEMOS


def test_output_on_the_fixture_is_the_committed_output(ran: nbcells.Run) -> None:
    assert ran.text() == (REPO / "expected" / "course5_fixture.txt").read_text()


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not built (run `make data`)")
def test_output_on_the_full_database_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FULL)
    assert run.text() == (REPO / "expected" / "course5_full.txt").read_text()


def test_full_output_carries_the_numbers_of_the_lessons() -> None:
    sections = nbcells.sections((REPO / "expected" / "course5_full.txt").read_text())
    for lesson, numbers in {
        "1.1.5": ["0.64", "7.2", "1507.2", "1492.8", "-2.8", "-12.8"],
        "1.2.4": ["Manchester United", "1656.4", "Liverpool", "1649.9"],
        "1.3.2": ["1481", "299", "1868.8", "1846.2", "1826.1", "1825.4", "1825.1"],
        "1.3.3": ["11917", "6596", "7466", "45.9", "25.4", "28.7", "1.545", "1.161"],
        "1.3.5": ["Leicester City", "81", "1665.9", "1695.8", "0.958", "0.923", "0.962"],
        "2.1.5": ["3003", "89.35", "Thomas Mueller"],
        "2.2.2": ["2199", "3003"],
        "2.2.4": ["Carles Puyol", "Cristiano Ronaldo", "Arjen Robben", "89.35", "87.46", "Mario Goetze"],
        "2.3.3": ["17", "27", "37", "38", "43", "56", "62", "145", "-11", "14"],
        "2.3.4": ["86.19", "53", "23"],
        "3.1.3": ["1481", "22248"],
        "3.1.4": ["Lionel Messi", "89.35", "94", "31"],
    }.items():
        for number in numbers:
            assert number in sections[lesson], (lesson, number)


def bare(text: str) -> str:
    """One line of SQL, without comments, the closing semicolon, or the clause DuckDB does not have."""
    lines = "\n".join(map(sqldemo.strip_comments, text.splitlines()))
    return sqldemo.for_duckdb(sqldemo.normalise(lines)).rstrip(";").strip()


def elo_query(name: str) -> str:
    """The text a notebook cell gives to DuckDB."""
    (cell,) = [c.source for c in nbcells.parse(NOTEBOOK.read_text()) if f'{name} = """' in c.source]
    assert f'\n"""\nrows = duck.execute({name}).fetchall()\n' in cell  # the text itself, not changed on the way
    return bare(cell.split('"""')[1])


def test_notebook_carries_the_two_queries_of_the_repo() -> None:
    assert elo_query("every_season") == bare((REPO / "sql" / "elo_dbx.sql").read_text())
    assert bare((REPO / "sql" / "mvp.sql").read_text()) in bare(NOTEBOOK.read_text())


def test_the_install_comes_before_duckdb_is_opened() -> None:
    """An install restarts Python on Databricks, so `duck` made before it would be gone."""
    text = NOTEBOOK.read_text()
    assert text.index("%pip install") < text.index("duck = data.connect(")


def test_databricks_itself_runs_no_recursion() -> None:
    """One season took more than 8 minutes there."""
    cells = [c for c in nbcells.parse(NOTEBOOK.read_text()) if re.search(r"\brecursive\b", c.source, re.I)]
    code = [c for c in cells if c.kind != "md"]
    assert [c.lesson for c in code if "WITH RECURSIVE" in c.source] == ["1.2.4", "1.3.2"]
    assert all(c.kind == "python" and "spark.sql" not in c.source for c in code)


def test_first_season_replay_is_the_repo_query_with_one_filter() -> None:
    first = elo_query("one_season")
    only = " AND season = (SELECT min(season) FROM Match)"
    assert first.count(only) == 1
    assert first.replace(only, "") == elo_query("every_season")


def test_tables_equal_python(con: duckdb.DuckDBPyConnection) -> None:
    source = data.connect(FIXTURE)
    elo = queries.python_elo(source)
    assert sorted(con.execute("SELECT * FROM elo_table").fetchall()) == elo
    assert sorted(con.execute("SELECT * FROM first_season").fetchall()) == [r for r in elo if r[0] == elo[0][0]]
    assert queries.compare("p", con.table("player_table").fetchall(), con.table("py_players").fetchall())[3] == 0


def test_standings_check_equals_python(con: duckdb.DuckDBPyConnection, analysis: course4.Analysis) -> None:
    league = course4.league_id(data.connect(FIXTURE))
    rows, rho = eloplus.standings_check(analysis.games, analysis.ratings, league, SEASON)
    ours = con.execute(
        "SELECT team_api_id, points, points_rank, elo_rank FROM standings ORDER BY points_rank"
    ).fetchall()
    assert ours == [(r.team_api_id, r.points, r.points_rank, r.elo_rank) for r in rows]
    assert f"{round(rho, 3):g}" in nbcells.sections((REPO / "expected" / "course5_fixture.txt").read_text())["1.3.5"]


def test_report_names_the_same_people_as_python(ran: nbcells.Run, analysis: course4.Analysis) -> None:
    league = course4.league_id(data.connect(FIXTURE))
    (report,) = [out for lesson, out in ran.outputs if lesson == "3.1.4"]
    lines = allleague.report_lines(analysis, league, SEASON)
    people = [ln for ln in lines if re.search(r"^\d\. |^MVP: |gap -?\d", ln)]
    names = [re.sub(r"^\d+\. |^MVP: |  [\d.]+$|[:,] .*$", "", ln) for ln in people]
    assert len(names) >= 7
    for name in names:
        assert name in report, name


def test_ratings_are_floats_because_spark_refuses_an_int_in_a_double_column() -> None:
    assert {type(p.overall_rating) for p in queries.python_mvp(data.connect(FIXTURE))} == {float}


def test_the_parity_cell_sees_a_planted_difference(con: duckdb.DuckDBPyConnection) -> None:
    (check,) = [c.source for c in nbcells.parse(NOTEBOOK.read_text()) if c.lesson == "3.1.3" and c.kind == "sql"]
    assert [row[2] for row in con.execute(check).fetchall()] == [0, 0]
    con.execute("BEGIN")
    con.execute("UPDATE py_elo SET rating = rating + 1 WHERE rowid = 0")
    con.execute("DELETE FROM py_players WHERE rowid = 0")
    con.execute("UPDATE py_players SET is_mvp = NOT is_mvp WHERE rowid = 1")
    con.execute("UPDATE py_players SET player_name = 'Someone Else' WHERE rowid = 2")
    assert [row[2] for row in con.execute(check).fetchall()] == [1, 3]
    con.execute("ROLLBACK")


def test_python_and_sql_courses_show_the_same_scores() -> None:
    """86.225 must not read 86.22 in one course and 86.23 in the other."""
    python, sql = (nbcells.sections((REPO / "expected" / f"course{n}_full.txt").read_text())["3.1.4"] for n in (4, 5))
    scores = re.findall(r"score (\d+\.\d+)", python)
    assert len(scores) == 6
    for score in scores:
        assert score.rstrip("0") in sql, score


def test_guide_covers_every_demo_and_says_where_it_ran() -> None:
    text = GUIDE.read_text()
    assert "Run on Databricks Free Edition on 31 December 2026" in text
    for lesson in DEMOS:
        assert f"### {lesson} " in text, lesson


def test_every_cell_reads_the_same_volume_without_an_extra_column() -> None:
    """`read_files` adds `_rescued_data` to every table on Databricks; a direct Parquet read does not."""
    text = NOTEBOOK.read_text()
    assert "read_files" not in text
    assert set(re.findall(r"parquet\.`(.*?)/\w+\.parquet`", text)) == {"/Volumes/main/default/soccer"}
    assert re.findall(r'"DBX_DS_DATA", "(.*?)"', text) == ["/Volumes/main/default/soccer"]


def test_the_second_cell_says_whether_the_ratings_are_made_up() -> None:
    cell = [c.source for c in nbcells.parse(NOTEBOOK.read_text()) if c.kind == "sql"][1]
    con = data.connect(FIXTURE)
    con.execute("CREATE TABLE ratings AS SELECT * FROM Player_Attributes")
    query = cell.replace("FROM Player_Attributes", "FROM ratings")
    assert (
        con.execute(query).fetchall()
        == [(data.ratings_note(con),)]
        == [("Small sample: every player rating here is made up.",)]
    )
    con.execute("UPDATE ratings SET overall_rating = overall_rating + 1 WHERE id = (SELECT min(id) FROM ratings)")
    assert con.execute(query).fetchall() == [("Player ratings: from the database.",)]


def test_an_unplayed_match_is_not_counted() -> None:
    (cell,) = [c.source for c in nbcells.parse(NOTEBOOK.read_text()) if c.lesson == "1.3.3"]
    con = duckdb.connect()
    con.execute("CREATE TABLE Match AS SELECT * FROM (VALUES (1, 0), (NULL, NULL)) t(home_team_goal, away_team_goal)")
    assert con.execute(cell).fetchone() == (1, 0, 0, 100.0, 0.0, 0.0, 1.0, 0.0)


def test_a_score_halfway_between_two_cents_rounds_up() -> None:
    player = next(p for p in queries.python_mvp(data.connect(FIXTURE)))
    assert allleague.shown_score(replace(player, score=86.225)) == 86.23
    assert allleague.shown_score(replace(player, score=86.2249)) == 86.22


@pytest.mark.parametrize(
    "change",
    ["overall_rating = overall_rating + 1", "appearances = appearances + 1", "win_share = win_share + 1"]
    + ["score = score + 1", "score_rank = score_rank + 1", "rating_rank = rating_rank + 1"]
    + ["is_mvp = NOT is_mvp", "is_adjacent = NOT is_adjacent", "player_name = 'Someone Else'"],
)
def test_the_parity_cell_compares_every_column(con: duckdb.DuckDBPyConnection, change: str) -> None:
    (check,) = [c.source for c in nbcells.parse(NOTEBOOK.read_text()) if c.lesson == "3.1.3" and c.kind == "sql"]
    con.execute("BEGIN")
    con.execute(f"UPDATE py_players SET {change} WHERE rowid = 0")
    assert [row[2] for row in con.execute(check).fetchall()] == [0, 1]
    con.execute("ROLLBACK")


def test_standings_rank_each_league_on_its_own(con: duckdb.DuckDBPyConnection) -> None:
    """The sample has one league, so half of its teams move to a second one here."""
    cell = next(c.source for c in nbcells.parse(NOTEBOOK.read_text()) if c.lesson == "1.3.5")
    con.execute("BEGIN")
    con.execute("UPDATE Match SET league_id = 2 WHERE home_team_api_id % 2 = 0")
    con.execute("DELETE FROM Match WHERE home_team_api_id % 2 <> away_team_api_id % 2")
    con.execute(cell)
    ranks = con.execute(
        "SELECT league_id, list(points_rank ORDER BY 1), list(elo_rank ORDER BY 1) FROM standings GROUP BY 1"
    )
    rows = ranks.fetchall()
    con.execute("ROLLBACK")
    assert len(rows) == 2
    for _, points, elo_ranks in rows:
        assert sorted(points) == sorted(elo_ranks) == list(range(1, len(points) + 1))


def test_the_install_line_of_a_sql_notebook_sits_in_a_python_cell() -> None:
    """Databricks reads a bare `%pip` cell of a SQL notebook as SQL and stops with a syntax error."""
    text = NOTEBOOK.read_text()
    assert "\n-- MAGIC %python\n-- MAGIC %pip install duckdb\n" in text
    assert text.count("%pip") == 1
    # the local runner skips this cell, so it must hold nothing else
    assert [(c.kind, c.source) for c in nbcells.parse(text) if "%pip" in c.source] == [("pip", "%pip install duckdb")]
