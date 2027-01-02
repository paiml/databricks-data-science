"""Course 4: every demo lesson is a cell or a command and prints the committed output."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from dbx_ds import allleague, cli, course4, data, elo, mvp, nbcells, queries
from tests.conftest import FIXTURE, REPO

NOTEBOOK = REPO / "notebooks" / "course4_sports_analytics_python.py"
GUIDE = REPO / "docs" / "course4" / "RUN-ON-DATABRICKS.md"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))
CELLS = "1.1.5 1.2.2 1.3.2 1.3.3 2.1.3 2.1.5 2.2.2 2.2.3 2.3.3 2.3.5 3.1.4".split()
COMMANDS = {"1.2.5": "tests/test_elo.py", "3.1.3": "tests/test_parity.py"}
RUST = {"1.3.6": "cargo run --release --manifest-path crates/valencia-big-o/Cargo.toml -- scaling"}
SEASON = "2015/2016"


@pytest.fixture(scope="module")
def con() -> duckdb.DuckDBPyConnection:
    return data.connect(FIXTURE)


@pytest.fixture(scope="module")
def analysis(con: duckdb.DuckDBPyConnection) -> course4.Analysis:
    return course4.analyse(con)


def test_each_demo_lesson_is_exactly_one_cell() -> None:
    lessons = [c.lesson for c in nbcells.parse(NOTEBOOK.read_text())]
    assert {lesson: lessons.count(lesson) for lesson in CELLS} == dict.fromkeys(CELLS, 1)


def test_output_on_the_fixture_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FIXTURE)
    assert run.text() == (REPO / "expected" / "course4_fixture.txt").read_text()


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not built (run `make data`)")
def test_output_on_the_full_database_is_the_committed_output(capsys: pytest.CaptureFixture[str]) -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FULL)
    assert run.text() == (REPO / "expected" / "course4_full.txt").read_text()
    assert cli.main(["parity", "--data-dir", str(FULL)]) == 0
    assert capsys.readouterr().out == (REPO / "expected" / "course4_parity_full.txt").read_text()


@pytest.mark.parametrize("lesson", sorted(COMMANDS))
def test_terminal_demo_shows_the_committed_test_names(lesson: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST", "COV"))}
    cmd = [sys.executable, "-m", "pytest", COMMANDS[lesson], "-v", "-p", "no:cacheprovider"]
    out = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True, check=True).stdout
    names = "\n".join(re.findall(r"^(\S+::.* PASSED)", out, re.M)) + "\n"
    assert names == (REPO / "expected" / f"course4_{lesson}.txt").read_text()


@pytest.mark.rust
def test_rust_demo_shows_the_committed_steps() -> None:
    shown = subprocess.run(RUST["1.3.6"].split(), cwd=REPO, capture_output=True, text=True, check=True).stdout
    assert shown == (REPO / "expected" / "course4_1.3.6.txt").read_text()


def test_parity_command_on_the_fixture(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["parity", "--data-dir", str(FIXTURE)]) == 0
    assert capsys.readouterr().out == (REPO / "expected" / "course4_parity_fixture.txt").read_text()


def test_parity_sees_a_duplicate_and_a_row_missing_on_either_side() -> None:
    assert queries.compare("x", [(1,), (2,)], [(1,), (1,), (2,)]) == ("x", 2, 3, 1)
    assert queries.compare("x", [(1,), (2,)], [(1,)]) == ("x", 2, 1, 1)
    assert queries.compare("x", [(1,)], [(1,), (2,)]) == ("x", 1, 2, 1)


def test_parity_reads_the_sql_files_and_fails_loudly(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A wrong SQL side must show up as different rows and as a non-zero exit."""
    monkeypatch.setattr(queries, "sql_mvp", lambda con: queries.python_mvp(con)[1:])
    with pytest.raises(SystemExit) as stop:
        cli.main(["parity", "--data-dir", str(FIXTURE)])
    assert stop.value.code == 1
    assert [line.split()[-1] for line in capsys.readouterr().out.splitlines()[-2:]] == ["0", "1"]
    monkeypatch.undo()
    monkeypatch.setattr(queries, "python_elo", lambda con: [])
    with pytest.raises(SystemExit) as stop:
        cli.main(["parity", "--data-dir", str(FIXTURE)])
    assert stop.value.code == 1
    assert [line.split()[-1] for line in capsys.readouterr().out.splitlines()[-2:]] == ["40", "0"]


def test_parity_counts_a_planted_difference(con: duckdb.DuckDBPyConnection) -> None:
    rows = queries.python_elo(con)
    season, team, rating = rows[0]
    line = queries.compare("Elo", rows, [(season, team, rating + 1.0), *rows[1:-1]])
    assert line == ("Elo", len(rows), len(rows) - 1, 2)


def test_full_output_carries_the_numbers_of_the_lessons() -> None:
    sections = nbcells.sections((REPO / "expected" / "course4_full.txt").read_text())
    for lesson, numbers in {
        "1.1.5": ["0.64", "7.2", "1507.2", "1492.8", "-2.8", "-12.8"],
        "1.2.2": ["25979", "2008-07-18", "BSC Young Boys", "FC Basel", "1-2", "True"],
        "1.3.2": ["1481", "299", "1868.8", "1846.2", "1826.1", "1825.4", "1825.1"],
        "1.3.3": ["11917", "6596", "7466", "45.9", "1.545", "1.161", "0.1577", "0.1591", "0.1651"],
        "2.1.3": ["Rating", "Win share"],
        "2.1.5": ["3003", "89.35", "88.88", "88.85", "88.43", "87.51"],
        "2.2.2": ["2199", "3003", "2015/2016"],
        "2.2.3": ["1824.4", "188", "FC Barcelona"],
        "2.3.3": ["17", "27", "37", "38", "43", "56", "62", "145", "-11"],
        "2.3.5": ["96.7", "93.9", "78.6"],
        "3.1.4": ["Lionel Messi", "89.35", "94", "31"],
    }.items():
        for number in numbers:
            assert number in sections[lesson], (lesson, number)
    assert "22248" in (REPO / "expected" / "course4_parity_full.txt").read_text()


def test_two_team_example_conserves_points() -> None:
    rows = allleague.two_team_example()
    assert [r[0] for r in rows] == ["home win", "draw", "home loss"]
    assert all(home + away == pytest.approx(2 * elo.INITIAL_RATING) for *_, home, away in rows)


def test_shuffled_matches_give_the_same_ratings(analysis: course4.Analysis) -> None:
    results = [g.result for g in analysis.games]
    shuffled, same = allleague.shuffled_replay(results)
    assert same and shuffled != results and sorted(shuffled, key=repr) == sorted(results, key=repr)


def test_club_is_the_team_a_player_started_for_most(con: duckdb.DuckDBPyConnection, analysis: course4.Analysis) -> None:
    slots = " UNION ALL ".join(
        f"SELECT {side}_player_{i} AS player, {side}_team_api_id AS team FROM Match WHERE season = '{SEASON}'"
        for side in ("home", "away")
        for i in range(1, 12)
    )
    rows = con.execute(
        f"SELECT player, arg_min(team, (-n, team)), count(*) FROM (SELECT player, team, count(*) AS n FROM ({slots}) "
        "WHERE player IS NOT NULL GROUP BY player, team) GROUP BY player"
    ).fetchall()
    assert allleague.clubs(analysis.games, SEASON) == {player: team for player, team, _ in rows}
    assert sum(clubs > 1 for *_, clubs in rows) == 5  # five players started for two clubs


def test_elo_places_rank_every_team_of_the_season(analysis: course4.Analysis) -> None:
    places = allleague.elo_places(analysis.ratings, SEASON)
    assert sorted(places.values()) == list(range(1, 21))
    best = min(places, key=lambda t: places[t])
    assert analysis.ratings[(SEASON, best)] == max(r for (s, _), r in analysis.ratings.items() if s == SEASON)


def test_shortlist_is_the_flagged_players_in_score_order(analysis: course4.Analysis) -> None:
    rows = allleague.adjacent(analysis.field, SEASON)
    assert rows and all(r.is_adjacent for r in rows)
    assert [r.score_rank for r in rows] == sorted(r.score_rank for r in rows)


def test_report_has_a_table_a_name_a_list_and_the_limits(
    con: duckdb.DuckDBPyConnection, analysis: course4.Analysis
) -> None:
    text = "\n".join(allleague.report_lines(analysis, course4.league_id(con), SEASON))
    winner = next(p for p in analysis.field if p.season == SEASON and p.is_mvp)
    for part in (
        "Elo table, England Premier League, 2015/2016",
        f"MVP: {winner.player_name}",
        "MVP-adjacent",
        "Limits",
    ):
        assert part in text
    assert isinstance(winner, mvp.PlayerScore)


def test_guide_covers_every_demo_and_says_where_it_ran() -> None:
    text = GUIDE.read_text()
    assert "Run on Databricks Free Edition on 31 December 2026" in text
    for lesson in [*CELLS, *COMMANDS]:
        assert f"### {lesson} " in text, lesson
