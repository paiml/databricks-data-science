"""Course 3: every demo lesson is a cell of the notebook and prints the committed output."""

from __future__ import annotations

import math
import os
from dataclasses import replace
from datetime import date
from pathlib import Path

import duckdb
import pytest

from dbx_ds import course2, course3, features, load, nbcells
from tests.conftest import FIXTURE, REPO
from tests.synth import synth_connection

NOTEBOOK = REPO / "notebooks" / "course3_data_science_from_zero.py"
GUIDE = REPO / "docs" / "course3" / "RUN-ON-DATABRICKS.md"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))
DEMOS = "1.1.3 1.2.4 1.2.5 1.3.3 2.1.4 2.1.5 2.2.3 2.2.5 2.3.2 2.3.3 2.3.5 3.1.2 3.1.3".split()


@pytest.fixture(scope="module")
def matches() -> list[load.MatchRow]:
    return load.load_matches(synth_connection())


@pytest.fixture(scope="module")
def feats(matches: list[load.MatchRow]) -> list[features.Features]:
    return features.build_features(matches)


def test_each_demo_lesson_is_exactly_one_cell() -> None:
    lessons = [c.lesson for c in nbcells.parse(NOTEBOOK.read_text())]
    assert {lesson: lessons.count(lesson) for lesson in DEMOS} == dict.fromkeys(DEMOS, 1)


def test_output_on_the_fixture_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FIXTURE)
    assert run.text() == (REPO / "expected" / "course3_fixture.txt").read_text()


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not built (run `make data`)")
def test_output_on_the_full_database_is_the_committed_output() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK.read_text()), FULL)
    assert run.text() == (REPO / "expected" / "course3_full.txt").read_text()


def test_full_output_carries_the_numbers_of_the_lessons() -> None:
    sections = nbcells.sections((REPO / "expected" / "course3_full.txt").read_text())
    for lesson, numbers in {
        "1.1.3": ["11917", "0.4587"],
        "1.2.4": ["10", "33", "94", "8", "0.4587", "0.2539", "0.2874"],
        "1.2.5": ["836", "YYYY-MM-DD"],
        "1.3.3": ["1.545", "1.161"],
        "2.1.4": ["0.5413"],
        "2.1.5": ["goal_diff"],
        "2.3.3": ["1.071"],
        "2.3.5": ["6651", "1.071", "0.6131"],
        "3.1.2": ["two points", "2013/2014"],
        "3.1.3": ["home form", "home split"],
    }.items():
        for number in numbers:
            assert number in sections[lesson], (lesson, number)


def test_change_log_has_a_date_only_when_it_was_given_one() -> None:
    con = synth_connection()
    _, log = course2.clean_ratings(con, "2026-01-02")
    assert log.columns()[-1] == "date" and {row[-1] for row in log.rows()} == {"2026-01-02"}
    _, log = course2.clean_ratings(con)
    assert log.columns()[-1] == "reason" and len(log.rows()[0]) == len(log.columns())


def test_todays_date_is_masked_in_the_output(tmp_path: Path) -> None:
    cell = nbcells.Cell("python", "1.1.1", f'print("{date.today().isoformat()} 2016-05-25")')
    assert nbcells.run([cell], tmp_path).outputs == [("1.1.1", "YYYY-MM-DD 2016-05-25\n")]


def test_venue_goals_use_only_earlier_matches_at_that_venue(matches: list[load.MatchRow]) -> None:
    rows = features.venue_goals(matches)
    order = sorted(matches, key=lambda m: (m.date, m.match_api_id))
    assert [r[0] for r in rows] == [m.match_api_id for m in order]
    i = max(i for i, r in enumerate(rows) if r[1] is not None and r[2] is not None)
    m = order[i]
    scored = [p.home_goals for p in order[:i] if p.season == m.season and p.home == m.home][-5:]
    conceded = [p.home_goals for p in order[:i] if p.season == m.season and p.away == m.away][-5:]
    assert rows[i][1:] == (sum(scored) / len(scored), sum(conceded) / len(conceded))
    assert rows[0][1:] == (None, None)


def test_dumb_baseline_adds_to_one(matches: list[load.MatchRow]) -> None:
    guesses = dict(course3.dumb_baseline(matches))
    assert guesses["home will not win"] == 1 - guesses["home will win"]
    assert guesses["home will win"] == course2.result_shares(matches)[0]


def test_s_curve_is_one_half_at_zero_and_flat_at_the_ends() -> None:
    curve = dict(course3.s_curve([-6, 0, 6]))
    assert curve[0] == 0.5 and curve[-6] < 0.01 and curve[6] > 0.99


def test_yes_no_model_turns_a_score_into_a_probability_and_a_call(feats: list[features.Features]) -> None:
    model = course3.home_win_model(feats, steps=20)
    assert [name for name, _ in model.weights] == ["bias", *course3.INPUT_NAMES]
    assert len(model.examples) == 5
    for _, score, p, call in model.examples:
        assert p == pytest.approx(1 / (1 + math.exp(-score)))
        assert call == ("home win" if p > 0.5 else "no")
    assert 0 < model.accuracy < 1 and 0 < model.baseline_accuracy < 1


def test_log_loss_punishes_a_confident_mistake() -> None:
    rows = {p: (right, wrong) for p, right, wrong in course3.how_sure()}
    assert rows[0.99][1] > 6 * rows[0.51][1]
    assert rows[0.99][0] < rows[0.51][0]


def test_verdict_states_the_gain_and_the_typical_error(feats: list[features.Features]) -> None:
    result = course3.capstone(feats, steps=20)
    verdict = dict(course3.verdict(result))
    assert verdict["gain, points"] == pytest.approx(100 * (result.accuracy - result.baseline_accuracy))
    assert verdict["typical error, points"] == pytest.approx(50 / math.sqrt(result.n_test))


def test_no_expected_output_holds_rounding_noise() -> None:
    """A number like 8.73e-16 is noise and differs from one machine to the next."""
    for path in sorted((REPO / "expected").glob("*.txt")):
        assert "e-1" not in path.read_text(), path.name


def test_blank_counts_match_the_rows(feats: list[features.Features]) -> None:
    blanks = dict(features.blank_counts(feats))
    assert blanks["home form"] == sum(f.home_form is None for f in feats) > 0
    assert blanks["matches with any blank"] == sum(
        None in (f.home_form, f.away_form, f.home_split, f.away_split) for f in feats
    )
    one_side_each = [replace(feats[-1], home_form=None), replace(feats[-1], away_form=None)]
    assert features.blank_counts(one_side_each)[-1] == ("matches with any blank", 2)


def test_venue_blanks_count_a_match_with_either_side_new() -> None:
    assert features.no_venue_history([(1, None, 2.0), (2, 1.0, None), (3, None, None), (4, 1.0, 1.0)]) == 3


def test_a_planted_duplicate_is_counted() -> None:
    con = duckdb.connect()
    con.execute("CREATE TABLE Match AS SELECT * FROM (VALUES (1), (2), (2), (2), (3), (3)) t(id)")
    assert course3.duplicate_check(con) == (3, 2)


def test_the_screen_says_how_a_blank_and_the_baseline_count(feats: list[features.Features]) -> None:
    """A blank is 0 points for that side only. The log loss of the baseline is that of the plain rates."""
    assert features.model_row(replace(feats[-1], home_form=3.0, away_form=None))[1] == 3.0
    sections = nbcells.sections((REPO / "expected" / "course3_full.txt").read_text())
    assert "A blank counts as 0 points for that side." in sections["3.1.3"]
    assert "baseline: picks home, plain rates" in sections["2.3.5"]
    assert "train up to 2013/2014, test on the seasons after it" in sections["3.1.2"]
    small = nbcells.sections((REPO / "expected" / "course3_fixture.txt").read_text())
    assert "train up to 2014/2015, test on the seasons after it" in small["3.1.2"]


def test_guide_covers_every_demo_and_says_where_it_ran() -> None:
    text = GUIDE.read_text()
    assert "Run on Databricks Free Edition on 31 December 2026" in text
    for lesson in DEMOS:
        assert f"### {lesson} " in text, lesson
