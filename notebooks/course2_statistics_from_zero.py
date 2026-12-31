# Databricks notebook source
# MAGIC %md
# MAGIC # Course 2: Statistics From Zero
# MAGIC Mean, spread, probability, Poisson goals and z-scores on the European Soccer Database. One cell per lesson demo.
# MAGIC
# MAGIC Data: European Soccer Database (ODbL 1.0). See the repo README.

# COMMAND ----------

# MAGIC %pip install duckdb matplotlib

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

from dbx_ds import charts, course2, data, load, report, stats

con = data.connect(DATA_DIR)
matches = load.load_matches(con)
print(data.ratings_note(con))

# COMMAND ----------

# 1.1.3 mean and median
print("\n".join(report.table_lines(["goals", "mean", "median"], course2.one_wild_match())))
goals = course2.goal_distribution(matches)
report.pairs([("mean home goals", goals.mean), ("median home goals", goals.median)])

# COMMAND ----------

# 1.1.4 variance and standard deviation
print("\n".join(report.table_lines(["goals", "mean", "variance", "standard deviation"], course2.two_strikers())))

# COMMAND ----------

# 1.1.5 percentiles
p = course2.rating_percentiles(con)
report.pairs([(k, v) for k, v in p.items()])

# COMMAND ----------

# 1.2.2 histograms of ratings: three bin widths, one shape
report.pairs([(k, v) for k, v in course2.rating_quality(con).items() if k in ("min", "max")])
for width in (10, 5, 2):
    print("bins of", width)
    print("\n".join(stats.text_bars(course2.rating_distribution(con, width).bars)))
ratings = course2.rating_distribution(con).bars
charts.show(
    charts.bar_chart("Player ratings", "rating", "number of ratings", [b for b, _ in ratings], [n for _, n in ratings])
)

# COMMAND ----------

# 1.2.3 skew and tails: goals
d = course2.goal_distribution(matches)
print("\n".join(stats.text_bars(d.bars)))
report.pairs([("mean", d.mean), ("median", d.median)])

# COMMAND ----------

# 1.2.3 skew and tails: ratings
d = course2.rating_distribution(con)
print("\n".join(stats.text_bars(d.bars)))
report.pairs([("mean", d.mean), ("median", d.median)])

# COMMAND ----------

# 1.2.4 outliers you should keep
print("\n".join(report.table_lines(["date", "league", "home", "away"], course2.top_home_goal_matches(con))))
report.pairs(list(course2.outlier_effect(matches).items()))

# COMMAND ----------

# 1.2.5 outliers you should fix
report.pairs(list(course2.rating_quality(con).items()))
print("\n".join(report.table_lines(["column", "lowest", "highest"], course2.unit_ranges(con))))
kept, log = course2.clean_ratings(con)
print("\n".join(report.table_lines(log.columns(), log.rows())))

# COMMAND ----------

# 1.3.2 leagues side by side
leagues = course2.league_goals(con)
print("\n".join(report.table_lines(["league", "matches", "goals per match"], leagues)))
print("\n".join(stats.text_bars([(name, round(g, 2)) for name, _, g in leagues])))

# COMMAND ----------

# 1.3.3 home advantage
home, draw, away = course2.result_shares(matches)
report.pairs([("home win", home), ("draw", draw), ("away win", away)])
mean_home, mean_away = course2.mean_goals(matches)
report.pairs([("mean home goals", mean_home), ("mean away goals", mean_away), ("gap", mean_home - mean_away)])
print("\n".join(report.table_lines(["league", "home win rate"], course2.league_home_win_rates(matches))))

# COMMAND ----------

# 1.3.4 box plots: all ratings, then the players of each league
boxes = course2.rating_boxes(con)
rows = [(b.name, b.low, b.q1, b.median, b.q3, b.high) for b in boxes]
print("\n".join(report.table_lines(["ratings of", "low", "25th", "median", "75th", "high"], rows)))
print("all ratings, past the whiskers:", *(int(v) for v in boxes[0].outliers))
charts.show(charts.box_chart("Player ratings by league", "rating", rows, [b.outliers for b in boxes]))

# COMMAND ----------

# 1.3.5 beware of small samples
print(
    "\n".join(report.table_lines(["n", "formula error", "error in 1000 resamples"], course2.small_sample_demo(matches)))
)

# COMMAND ----------

# 2.1.2 win, draw, loss rates
home_wins, draws, away_wins = course2.result_counts(matches)
report.pairs([("home wins", home_wins), ("draws", draws), ("away wins", away_wins), ("matches", len(matches))])
running = course2.running_home_win_rate(matches)
print("\n".join(report.table_lines(["after n matches", "home win rate"], running)))
charts.show(charts.line_chart("Running home win rate", "matches seen", "home win rate", running))

# COMMAND ----------

# 2.1.3 independent events
report.pairs(list(course2.independence(matches).items()))

# COMMAND ----------

# 2.1.4 conditional probability
report.pairs(list(course2.conditional_home_win(matches).items()))

# COMMAND ----------

# 2.1.5 odds and fair odds
print(
    "\n".join(
        report.table_lines(["outcome", "rate", "fair odds", "odds with 5% margin"], course2.fair_odds_table(matches))
    )
)

# COMMAND ----------

# 2.2.3 fit a Poisson
for side, table in course2.poisson_tables(matches).items():
    print(side)
    print("\n".join(report.table_lines(["k", "probability"], table)))

# COMMAND ----------

# 2.2.4 check the fit
fit = course2.poisson_fit(matches)
print("\n".join(report.table_lines(["home goals", "real share", "Poisson share"], fit)))
variance, mean = course2.variance_vs_mean(matches)
report.pairs([("variance", variance), ("mean", mean)])
charts.show(
    charts.grouped_bars(
        "Home goals: real share against Poisson",
        "goals k",
        "share of matches",
        [str(k) for k, _, _ in fit],
        [("real", [r for _, r, _ in fit]), ("Poisson", [p for _, _, p in fit])],
    )
)

# COMMAND ----------

# 2.2.5 simulate a season
report.pairs(list(course2.simulate(matches).items()))

# COMMAND ----------

# 2.3.2 correlation is not cause
print("\n".join(report.table_lines(["x", "y", "correlation"], course2.attribute_correlations(con))))
points = course2.scatter_sample(con, "potential", "overall_rating")
print(len(points), "seeded points for the scatter chart; first three:", points[:3])
for x, y in (("potential", "overall_rating"), ("sprint_speed", "overall_rating"), ("finishing", "overall_rating")):
    charts.show(charts.scatter_chart(f"{y} against {x}", x, y, course2.scatter_sample(con, x, y)))
charts.show(
    charts.scatter_chart(
        "weight against height", "height", "weight", course2.scatter_sample(con, "height", "weight", table="Player")
    )
)

# COMMAND ----------

# 2.3.3 rating and value
mean_rating, mean_potential = course2.rating_potential_means(con)
report.pairs([("mean rating", mean_rating), ("mean potential", mean_potential)])

# COMMAND ----------

# 2.3.4 the z-score
report.pairs(list(course2.rating_z(con).items()))
print("\n".join(report.table_lines(["league", "goals per match", "z"], course2.league_goal_z(con))))

# COMMAND ----------

# 2.3.5 rank players on one scale
print(
    "\n".join(
        report.table_lines(["player", "rating", "potential", "z(rating) + z(potential)"], course2.rank_players(con))
    )
)

# COMMAND ----------

# 3.1.4 state your uncertainty
print("\n".join(report.table_lines(["matches", "home win rate", "low", "high"], course2.uncertainty(matches))))
