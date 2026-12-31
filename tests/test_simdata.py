"""The numbers behind the simulations: seeded, repeatable, and equal to the demos."""

import json
import os
import statistics
from pathlib import Path

import pytest

from dbx_ds import data, simdata
from dbx_ds.cli import main

REPO = Path(__file__).parent.parent
FIXTURE = REPO / "data" / "fixture"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))


def stored(name: str, size: str) -> str:
    return (REPO / "sims" / f"{name}_{size}.json").read_text()


@pytest.mark.parametrize("name", sorted(simdata.SIMS))
def test_the_stored_file_is_what_the_code_makes(name: str, tmp_path: Path) -> None:
    assert main(["sim-data", name, "--data-dir", str(FIXTURE), "--out", str(tmp_path / "a.json")]) == 0
    assert (tmp_path / "a.json").read_text() == stored(name, "fixture")


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not downloaded (make data)")
@pytest.mark.parametrize("name", sorted(simdata.SIMS))
def test_the_stored_full_file_is_what_the_full_database_makes(name: str) -> None:
    assert simdata.render(name, data.connect(FULL)) == stored(name, "full")


def test_another_seed_makes_another_season() -> None:
    con = data.connect(FIXTURE)
    assert simdata.season_cloud(con, seed=1)["matches"] != simdata.season_cloud(con)["matches"]


def test_season_counts_add_up_and_match_the_lesson() -> None:
    sim = json.loads(stored("course2_2.2.5", "full"))
    assert sim["counts"] == [175, 96, 109]
    goals = sim["matches"]
    assert [sum(h > a for h, a in goals), sum(h == a for h, a in goals), sum(h < a for h, a in goals)] == sim["counts"]
    assert sim["cloud"][0] == sim["counts"] and len(sim["cloud"]) == 1000
    assert {sum(season) for season in sim["cloud"]} == {380}
    assert statistics.stdev(season[0] for season in sim["cloud"]) == pytest.approx(10, abs=1)


def test_elo_path_ends_at_the_ratings_the_course_shows() -> None:
    sim = json.loads(stored("course4_1.1.2", "full"))
    last = {team["name"]: team["path"][-1] for team in sim["teams"]}
    assert (last["Arsenal"], last["Leicester City"]) == (1695.8, 1665.9)
    points = {team["name"]: team["points"] for team in sim["teams"]}
    assert (points["Leicester City"], points["Arsenal"]) == (81, 71)
    assert {len(team["path"]) for team in sim["teams"]} == {39}
