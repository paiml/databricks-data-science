"""Course 2: every demo lesson is a cell of the notebook and prints the committed output."""

from __future__ import annotations

import os
import re
from pathlib import Path

import duckdb
import pytest

from dbx_ds import course2, data, nbcells
from tests.conftest import FIXTURE, REPO

NOTEBOOK = REPO / "notebooks" / "course2_statistics_from_zero.py"
GUIDE = REPO / "docs" / "course2" / "RUN-ON-DATABRICKS.md"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))
DEMOS = "1.1.3 1.1.4 1.2.2 1.2.4 1.2.5 1.3.4 1.3.5 2.1.3 2.1.4 2.1.5 2.2.4 2.3.3 2.3.4".split()


@pytest.fixture(scope="module")
def con() -> duckdb.DuckDBPyConnection:
    return data.connect(FIXTURE)


def test_each_demo_lesson_is_exactly_one_cell() -> None:
    lessons = [c.lesson for c in nbcells.parse(NOTEBOOK.read_text())]
    assert {lesson: lessons.count(lesson) for lesson in DEMOS} == dict.fromkeys(DEMOS, 1)


def test_output_on_the_fixture_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FIXTURE)
    assert run.text() == (REPO / "expected" / "course2_fixture.txt").read_text()


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not built (run `make data`)")
def test_output_on_the_full_database_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FULL)
    assert run.text() == (REPO / "expected" / "course2_full.txt").read_text()


def test_full_output_carries_the_numbers_of_the_lessons() -> None:
    sections = nbcells.sections((REPO / "expected" / "course2_full.txt").read_text())
    for lesson, numbers in {
        "1.1.3": ["1.545"],
        "1.2.2": ["33", "94", "50419"],
        "1.2.4": ["10", "1.545"],
        "1.2.5": ["33", "94", "836"],
        "1.3.4": ["64", "69", "73", "Netherlands Eredivisie", "Poland Ekstraklasa"],
        "1.3.5": ["0.1576", "0.02556", "0.003092"],
        "2.1.3": ["0.227", "0.3344", "0.07589", "0.07614", "-0.0641"],
        "2.1.4": ["0.4587", "0.773", "0.5934"],
        "2.1.5": ["2.18", "3.939", "3.48"],
        "2.2.4": ["0.227", "0.2134", "1.683", "1.545"],
        "2.3.3": ["68.6", "73.46"],
        "2.3.4": ["7.041", "2.187", "-0.6533", "1.77", "-1.3"],
    }.items():
        for number in numbers:
            assert re.search(rf"(?<![\d.-]){re.escape(number)}(?![\d.-])", sections[lesson]), (lesson, number)


def test_mean_moves_and_median_does_not() -> None:
    assert course2.one_wild_match() == [("1 1 2 2 4", 2.0, 2.0), ("1 1 2 2 9", 3.0, 2.0)]


def test_two_strikers_average_the_squares() -> None:
    """The lesson divides by the count: 0 0 4 4 has variance 4, not the 5.33 of n - 1."""
    assert course2.two_strikers() == [("2 2 2 2", 2.0, 0.0, 0.0), ("0 0 4 4", 2.0, 4.0, 2.0)]


def test_three_bin_widths_count_the_same_ratings(con: duckdb.DuckDBPyConnection) -> None:
    totals = {sum(v for _, v in course2.rating_distribution(con, width).bars) for width in (2, 5, 10)}
    assert len(totals) == 1


def test_body_units_are_possible(con: duckdb.DuckDBPyConnection) -> None:
    rows = course2.unit_ranges(con)
    assert [name for name, _, _ in rows] == ["height, cm", "weight, lb"]
    assert 140 < rows[0][1] <= rows[0][2] < 220
    assert 100 < rows[1][1] <= rows[1][2] < 300


def test_box_is_five_numbers_and_the_points_past_the_whiskers() -> None:
    assert course2.box("x", [0.0, 1.0, 2.0, 3.0, 4.0, 8.0]).outliers == [
        8.0
    ]  # 2.5 box heights out: 1.5 cuts it, 3 does not
    box = course2.box("x", [1.0, 2.0, 3.0, 4.0, 5.0, 100.0])
    assert (box.low, box.q1, box.median, box.q3, box.high, box.outliers) == (1.0, 2.25, 3.5, 4.75, 5.0, [100.0])
    assert (
        course2.box("x", [-90.0, 2.0, 3.0, 4.0, 5.0]).low,
        course2.box("x", [-90.0, 2.0, 3.0, 4.0, 5.0]).outliers,
    ) == (
        2.0,
        [-90.0],
    )


def test_a_league_box_holds_only_the_players_who_started_there() -> None:
    con = duckdb.connect()
    con.execute("CREATE TABLE League AS SELECT * FROM (VALUES (1, 'A'), (2, 'B')) t(id, name)")
    slots = [f"{side}_player_{i}" for side in ("home", "away") for i in range(1, 12)]
    con.execute(f"CREATE TABLE Match (league_id BIGINT, {', '.join(f'{s} BIGINT' for s in slots)})")
    con.execute(
        "INSERT INTO Match (league_id, home_player_1, away_player_11) VALUES "
        "(1, 10, 11), (1, 10, NULL), (1, NULL, 10), (2, 12, NULL)"
    )
    con.execute(
        "CREATE TABLE Player_Attributes AS SELECT * FROM (VALUES (10, 60), (11, 70), (12, 90), (13, 40)) "
        "t(player_api_id, overall_rating)"
    )
    assert [(b.name, b.median) for b in course2.rating_boxes(con)] == [("all ratings", 65.0), ("A", 65.0), ("B", 90.0)]


def test_boxes_start_with_all_ratings_then_one_per_league(con: duckdb.DuckDBPyConnection) -> None:
    boxes = course2.rating_boxes(con)
    p = course2.rating_percentiles(con)
    assert [b.name for b in boxes] == ["all ratings", "England Premier League"]
    assert (boxes[0].q1, boxes[0].median, boxes[0].q3) == (p["p25"], p["p50"], p["p75"])


def test_guide_covers_every_demo_and_says_where_it_ran() -> None:
    text = GUIDE.read_text()
    assert "Run on Databricks Free Edition on 31 December 2026" in text
    for lesson in DEMOS:
        assert f"### {lesson} " in text, lesson
