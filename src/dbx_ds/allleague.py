"""Course 4 demos over all leagues together: small tables the notebook cells print."""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Sequence
from typing import TYPE_CHECKING

from dbx_ds import elo, eloplus, mvp

if TYPE_CHECKING:
    from dbx_ds.course4 import Analysis

Field = Sequence[mvp.PlayerScore]
LIMITS = "Limits: no position adjustment; win share favours strong teams; ratings compare inside a league."


def two_team_example() -> list[tuple[str, float, float, float, float]]:
    """1.1.5: (result, home forecast, home change, home rating, away rating) for two teams that start level."""
    forecast = elo.expected_home(elo.INITIAL_RATING, elo.INITIAL_RATING)
    rows = []
    for name, actual in (("home win", 1.0), ("draw", 0.5), ("home loss", 0.0)):
        change = elo.K_FACTOR * (actual - forecast)
        rows.append((name, forecast, change, elo.INITIAL_RATING + change, elo.INITIAL_RATING - change))
    return rows


def shuffled_replay(results: Sequence[elo.Result], seed: int = 0) -> tuple[list[elo.Result], bool]:
    """1.2.2: the matches in random order, and whether they still give the same ratings."""
    shuffled = list(results)
    random.Random(seed).shuffle(shuffled)
    return shuffled, elo.season_ratings(shuffled) == elo.season_ratings(results)


def season_rows(field: Field, season: str) -> list[mvp.PlayerScore]:
    """Every scored player of one season, best score first."""
    return sorted((p for p in field if p.season == season), key=lambda p: p.score_rank)


def adjacent(field: Field, season: str) -> list[mvp.PlayerScore]:
    """2.3.3: the MVP-adjacent players of one season, best score first."""
    return [p for p in season_rows(field, season) if p.is_adjacent]


def gap(player: mvp.PlayerScore) -> int:
    """2.3.3: rating rank minus score rank. A big gap means the rating under-sells the player."""
    return player.rating_rank - player.score_rank


def _starters(game: eloplus.Game) -> list[tuple[int, int]]:
    """(player, team) for everyone who started the match."""
    sides = ((game.result.home, game.home_xi), (game.result.away, game.away_xi))
    return [(player, team) for team, eleven in sides for player in eleven if player]


def clubs(games: Sequence[eloplus.Game], season: str) -> dict[int, int]:
    """Player to the team they started most matches for in one season (ties: lower team id)."""
    starts: dict[int, Counter[int]] = {}
    for player, team in (pair for g in games if g.result.season == season for pair in _starters(g)):
        starts.setdefault(player, Counter())[team] += 1
    return {player: min(c, key=lambda t: (-c[t], t)) for player, c in starts.items()}


def elo_places(ratings: dict[tuple[str, int], float], season: str) -> dict[int, int]:
    """2.2.3: team to its place in the season-end Elo table of all leagues."""
    table = sorted((-rating, team) for (s, team), rating in ratings.items() if s == season)
    return {team: place for place, (_, team) in enumerate(table, start=1)}


def with_club(a: Analysis, players: Field, season: str) -> list[tuple[mvp.PlayerScore, str, float, int]]:
    """2.2.3 and 2.3.5: (player, club, club Elo, club place) for each player."""
    club, place = clubs(a.games, season), elo_places(a.ratings, season)
    teams = [club[p.player_api_id] for p in players]
    return [(p, a.teams[t], a.ratings[(season, t)], place[t]) for p, t in zip(players, teams, strict=True)]


Table = list[tuple[object, ...]]


def shown_score(player: mvp.PlayerScore) -> float:
    """The score with two decimals, halves up as Databricks SQL rounds: 86.225 is 86.23."""
    return math.floor(player.score * 100 + 0.5 + 1e-9) / 100


def example_table() -> Table:
    """1.1.5 as the cell shows it."""
    return [
        (name, round(f, 2), round(c, 1), f"{home:.1f}", f"{away:.1f}") for name, f, c, home, away in two_team_example()
    ]


def match_line(a: Analysis, r: elo.Result) -> str:
    """1.2.2: one match as text."""
    return f"{r.date[:10]} {a.teams[r.home]} {r.home_goals}-{r.away_goals} {a.teams[r.away]}"


def result_table(results: Sequence[elo.Result]) -> Table:
    """1.3.3: (result, matches, percent)."""
    s = eloplus.home_stats(results)
    shares = (("home win", s.home_pct), ("draw", s.draw_pct), ("away win", s.away_pct))
    return [(name, round(len(results) * pct / 100), round(pct, 1)) for name, pct in shares]


def bonus_table(results: Sequence[elo.Result], bonuses: Sequence[float]) -> Table:
    """1.3.3: (home bonus, squared forecast error)."""
    return [(t.home_advantage, round(t.mse, 4)) for t in eloplus.tune(results, (elo.K_FACTOR,), bonuses)]


def standings_table(a: Analysis, rows: Sequence[eloplus.StandingRow]) -> Table:
    """1.3.5: points and Elo side by side."""
    return [(a.teams[r.team_api_id], r.points, f"{r.elo:.1f}", r.points_rank, r.elo_rank) for r in rows]


def input_ranges(players: Field) -> Table:
    """2.1.3: lowest and highest value of the two inputs of the score."""
    rating, share = [p.overall_rating for p in players], [p.win_share for p in players]
    return [
        ("Rating", min(rating), max(rating)),
        ("Win share, percent", round(min(share), 1), round(max(share), 1)),
    ]


def input_table(players: Field) -> Table:
    """2.1.3: the two inputs of each player."""
    return [(p.player_name, p.overall_rating, round(p.win_share, 1)) for p in players]


def rank_table(players: Field) -> Table:
    """2.1.5: the score and both ranks of each player."""
    return [(p.player_name, shown_score(p), p.score_rank, p.rating_rank) for p in players]


def qualified_table(field: Field) -> Table:
    """2.2.2: (season, qualified players)."""
    return sorted(Counter(p.season for p in field).items())


def club_table(a: Analysis, players: Field, season: str) -> Table:
    """2.2.3: each player's club with its Elo and place."""
    return [(p.player_name, club, f"{r:.1f}", place) for p, club, r, place in with_club(a, players, season)]


def winners_table(field: Field) -> Table:
    """2.2.4: the MVP of every season."""
    return [(p.season, p.player_name, shown_score(p)) for p in field if p.is_mvp]


def gap_table(players: Field) -> Table:
    """2.3.3: both ranks, the gap and the starts of each player."""
    return [(p.player_name, p.score_rank, p.rating_rank, gap(p), p.appearances) for p in players]


def reason_table(a: Analysis, players: Field, season: str) -> Table:
    """2.3.5: three facts and the club of each player."""
    return [
        (p.player_name, p.overall_rating, p.appearances, round(p.win_share, 1), club, place)
        for p, club, _, place in with_club(a, players, season)
    ]


def report_lines(a: Analysis, league: int, season: str, n: int = 5) -> list[str]:
    """3.1.4: the Elo table of one league, the MVP of all leagues, n MVP-adjacent names by gap, and the limits."""
    winner = season_rows(a.field, season)[0]
    table = eloplus.elo_table(a.games, a.ratings, league, season)[:n]
    names = sorted(adjacent(a.field, season), key=lambda p: (-gap(p), p.score_rank))[:n]
    return [
        f"Elo table, {a.leagues[league]}, {season}",
        *(f"{i}. {a.teams[team]}  {rating:.1f}" for i, (_, _, team, rating) in enumerate(table, start=1)),
        "",
        f"MVP: {winner.player_name}, {season}, score {shown_score(winner):.2f}",
        f"rating {winner.overall_rating:.0f}, {winner.appearances} starts, win share {winner.win_share:.2f}",
        "",
        "MVP-adjacent, biggest gap first",
        *(f"{p.player_name}: score {shown_score(p):.2f}, rating {p.overall_rating:.0f}, gap {gap(p)}" for p in names),
        "",
        LIMITS,
    ]
