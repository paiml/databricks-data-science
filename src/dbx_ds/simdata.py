"""The numbers behind the lesson simulations, as JSON that is the same on every run.

A simulation draws these numbers and computes none of its own. A file holds rates or ratings worked out from
the match table, and for a simulated season also its seed and matches. It holds no row of the source database.
"database_matches" is 25,979 for the full database. Clubs with equal points are in name order, not in league order.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any

import duckdb

from dbx_ds import course2, elo, queries, stats
from dbx_ds.load import load_matches

SOURCE = "European Soccer Database, ODbL 1.0. Ratings and rates are worked out from its Match table."
SEASONS = 1000
ELO_LEAGUE = "England Premier League"
ELO_SEASON = "2015/2016"


def season_cloud(con: duckdb.DuckDBPyConnection, seed: int = course2.SIMULATION_SEED) -> dict[str, Any]:
    """Course 2, 2.2.5: one season match by match, then the counts of 1,000 seasons (seed, seed + 1, ...)."""
    matches = load_matches(con)
    home, away = course2.mean_goals(matches)
    goals, counts = stats.simulate_season(home, away, course2.SEASON_LENGTH, seed)
    cloud = [stats.simulate_season(home, away, course2.SEASON_LENGTH, seed + i)[1] for i in range(SEASONS)]
    return {
        "seed": seed,
        "mean_goals": [round(home, 4), round(away, 4)],
        "matches": goals,
        "counts": counts,
        "simulated_shares": [round(n / course2.SEASON_LENGTH, 4) for n in counts],
        "real_shares": [round(share, 4) for share in course2.result_shares(matches)],
        "cloud": cloud,
    }


def _points(goals_for: int, goals_against: int) -> int:
    return 3 if goals_for > goals_against else int(goals_for == goals_against)


def _sides(match: elo.Result, home: float, away: float) -> Iterator[tuple[int, float, int]]:
    """Each club of a match with its new rating and its league points."""
    yield match.home, home, _points(match.home_goals, match.away_goals)
    yield match.away, away, _points(match.away_goals, match.home_goals)


def elo_paths(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Course 4, 1.1.2: each club's rating before the season and after every match, beside its league points."""
    clubs = dict(
        con.execute(
            "SELECT DISTINCT t.team_api_id, t.team_long_name FROM Match m JOIN League l ON m.league_id = l.id "
            "JOIN Team t ON t.team_api_id = m.home_team_api_id WHERE l.name = ? AND m.season = ?",
            [ELO_LEAGUE, ELO_SEASON],
        ).fetchall()
    )
    paths = {club: [elo.INITIAL_RATING] for club in clubs}
    points = dict.fromkeys(clubs, 0)
    for match, home, away in elo.replay(queries.load_results(con)):
        for club, rating, won in _sides(match, home, away):
            if club not in clubs or match.season > ELO_SEASON:
                continue
            if match.season < ELO_SEASON:
                paths[club] = [rating]
                continue
            paths[club].append(rating)
            points[club] += won
    teams = [{"name": clubs[c], "points": points[c], "path": [round(r, 1) for r in paths[c]]} for c in clubs]
    return {"league": ELO_LEAGUE, "season": ELO_SEASON, "teams": sorted(teams, key=lambda t: (-t["points"], t["name"]))}


SIMS: dict[str, Callable[[duckdb.DuckDBPyConnection], dict[str, Any]]] = {
    "course2_2.2.5": season_cloud,
    "course4_1.1.2": elo_paths,
}


def render(name: str, con: duckdb.DuckDBPyConnection) -> str:
    """One simulation as JSON text, one top-level key to a line."""
    matches = con.execute("SELECT count(*) FROM Match").fetchall()[0][0]  # 25,979 in the full database
    sim = {"id": name, "source": SOURCE, "database_matches": matches, **SIMS[name](con)}
    lines = [f"  {json.dumps(key)}: {json.dumps(sim[key], sort_keys=True)}" for key in sorted(sim)]
    return "{\n" + ",\n".join(lines) + "\n}\n"
