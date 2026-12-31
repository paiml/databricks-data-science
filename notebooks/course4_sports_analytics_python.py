# Databricks notebook source
# MAGIC %md
# MAGIC # Course 4: Sports Analytics on Databricks in Python
# MAGIC Elo team ranking and the MVP over all leagues, in Python (src/dbx_ds).
# MAGIC
# MAGIC Data: European Soccer Database (ODbL 1.0). See the repo README.

# COMMAND ----------

# MAGIC %pip install duckdb

# COMMAND ----------

import os
import sys
from pathlib import Path

# Repo root: DBX_DS_ROOT if set, else the folder above this notebook (a Databricks Git folder).
ROOT = Path(os.environ.get("DBX_DS_ROOT", Path.cwd().parent))
sys.path.insert(0, str(ROOT / "src"))
# On Databricks Free Edition point DBX_DS_DATA at your Volume, e.g. /Volumes/main/default/soccer
DATA_DIR = Path(os.environ.get("DBX_DS_DATA", ROOT / "data" / "fixture"))

# COMMAND ----------

from dbx_ds import data

con = data.connect(DATA_DIR)
print(data.ratings_note(con))

# COMMAND ----------

from dbx_ds import allleague, course4, eloplus, mvp, mvpplus

a = course4.analyse(con)
results = [g.result for g in a.games]
league = course4.league_id(con)  # England Premier League; the full database has 11 leagues
SEASON = "2015/2016"

# COMMAND ----------

# 1.1.5 a two-team example: both start at 1500, one plays at home
course4.print_table(["result", "home forecast", "home change", "home rating", "away rating"], allleague.example_table())

# COMMAND ----------

# 1.2.2 sort matches by date
first = min(results, key=lambda r: (r.date, r.match_api_id))
print(len(results), "finished matches. The first:")
print(allleague.match_line(a, first))
shuffled, same = allleague.shuffled_replay(results)
print("shuffled, the first is:")
print(allleague.match_line(a, shuffled[0]))
print("same ratings after the shuffle:", same)

# COMMAND ----------

# 1.3.2 run all leagues: every team's rating in every season, then the latest rating of each team
print(len(a.ratings), "team-season ratings for", len({team for _, team in a.ratings}), "teams")
print("\n".join(course4.current_lines(a)))

# COMMAND ----------

# 1.3.3 home advantage: how often the home side wins, and which home bonus forecasts best
course4.print_table(["result", "matches", "percent"], allleague.result_table(results))
stats = eloplus.home_stats(results)
print(f"goals per match: home {stats.home_goals:.3f}, away {stats.away_goals:.3f}")
course4.print_table(["home bonus", "squared error"], allleague.bonus_table(results, course4.GRID_BONUSES))

# COMMAND ----------

# 1.3.4 tuning: mean squared forecast error for each K and home bonus (K outer, bonus inner)
grid = eloplus.tune(results, course4.GRID_KS, course4.GRID_BONUSES)
course4.print_table(["K", "bonus", "mse"], [(t.k_factor, t.home_advantage, round(t.mse, 5)) for t in grid])
best = eloplus.best(grid)
print("best:", best.k_factor, best.home_advantage, round(best.mse, 5))

# COMMAND ----------

# 1.3.5 standings check: points table against Elo in one league, and the Spearman rank correlation
print(a.leagues[league], SEASON)
rows, rho = eloplus.standings_check(a.games, a.ratings, league, SEASON)
course4.print_table(["team", "points", "elo", "points rank", "elo rank"], allleague.standings_table(a, rows[:6]))
print("Spearman rho:", round(rho, 3))

# COMMAND ----------

# 2.1.3 one scale: both inputs run from 0 to 100, and nothing is adjusted for position
season = allleague.season_rows(a.field, SEASON)
course4.print_table(["input", "lowest", "highest"], allleague.input_ranges(season))
course4.print_table(["player", "rating", "win share"], allleague.input_table(season[:5]))

# COMMAND ----------

# 2.1.5 rank the field: every qualified player of every league, by score
print(len(season), "players qualify in", SEASON)
course4.print_table(["player", "score", "score rank", "rating rank"], allleague.rank_table(season[:5]))

# COMMAND ----------

# 2.2.2 season windows: 1 August to 31 July for player ratings; a match keeps the season label of its league
print("2015-09-21 is in season", mvp.season_of("2015-09-21"))
print("2016-05-25 is in season", mvp.season_of("2016-05-25"))
print("matches from", first.date[:10], "to", max(r.date for r in results)[:10])
course4.print_table(["season", "qualified players"], allleague.qualified_table(a.field))

# COMMAND ----------

# 2.2.3 team strength from Elo: the clubs of the top players, among all teams of that season
print(len(allleague.elo_places(a.ratings, SEASON)), "teams in", SEASON)
course4.print_table(["player", "club", "club Elo", "club place"], allleague.club_table(a, season[:5], SEASON))

# COMMAND ----------

# 2.2.4 top ten and a winner: the MVP of every season
course4.print_table(["season", "MVP", "score"], allleague.winners_table(a.field))
course4.print_table(["player", "score", "score rank", "rating rank"], allleague.rank_table(season[:10]))

# COMMAND ----------

# 2.3.3 residuals as a signal: rating rank minus score rank
adjacent = allleague.adjacent(a.field, SEASON)
course4.print_table(["player", "score rank", "rating rank", "gap", "starts"], allleague.gap_table(adjacent))

# COMMAND ----------

# 2.3.5 explain each name: three facts, and the club
course4.print_table(
    ["player", "rating", "starts", "win share", "club", "club place"], allleague.reason_table(a, adjacent, SEASON)
)

# COMMAND ----------

# 3.1.4 the report: Elo table, MVP, five MVP-adjacent names and the limits
course4.print_report(a, league, SEASON)

# COMMAND ----------

# going further, one league at a time: position z-score, Elo-adjusted win share, and other weights
top = sorted((s for s in a.scores if s.league_id == league and s.season == SEASON), key=lambda s: s.score_rank)[:6]
course4.print_table(
    ["player", "pos", "score", "adj score", "z score"],
    [(s.player_name, s.position, round(s.score, 2), round(s.score_adj, 2), round(s.score_z, 2)) for s in top],
)
for setting in mvpplus.sweep(a.games, a.player_ratings, a.names, league, course4.SWEEP_WEIGHTS, course4.SWEEP_STARTS):
    print(setting.quality_weight, setting.min_starts, "seasons changed:", setting.changed)
