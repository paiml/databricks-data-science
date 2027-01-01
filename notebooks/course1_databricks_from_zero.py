# Databricks notebook source
# MAGIC %md
# MAGIC # Course 1: Databricks From Zero
# MAGIC Soccer Data Book. Every cell carries the number of the lesson that runs it.
# MAGIC
# MAGIC Before you start: upload the six Parquet files to a Volume (lesson 2.1.5). The paths below use
# MAGIC `/Volumes/main/default/soccer/`. If your catalog has another name, change `main` in the path.
# MAGIC
# MAGIC Data: European Soccer Database (ODbL 1.0). See the repo README.

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.1.3 your first cell
# MAGIC SELECT 1 + 1 AS answer;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.1.4 a SQL cell
# MAGIC SELECT 1 + 1 AS answer;

# COMMAND ----------

# 2.1.4 a Python cell
print("hello")

# COMMAND ----------

# MAGIC %md
# MAGIC # 2.1.4 Two languages
# MAGIC One question, asked twice.

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.1.5 one table from one file
# MAGIC CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.1.5 the other five
# MAGIC CREATE OR REPLACE TABLE Country AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Country.parquet`;
# MAGIC CREATE OR REPLACE TABLE League AS SELECT * FROM parquet.`/Volumes/main/default/soccer/League.parquet`;
# MAGIC CREATE OR REPLACE TABLE Player AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player.parquet`;
# MAGIC CREATE OR REPLACE TABLE Player_Attributes AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player_Attributes.parquet`;
# MAGIC CREATE OR REPLACE TABLE Team AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Team.parquet`;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.2.2 every column
# MAGIC SELECT * FROM Match LIMIT 10;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.2.2 three columns
# MAGIC SELECT date, home_team_goal, away_team_goal FROM Match LIMIT 10;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.2.4 how many matches
# MAGIC SELECT count(*) AS matches FROM Match;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.2.4 how many in one season
# MAGIC SELECT count(*) AS matches FROM Match WHERE season = '2015/2016';

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.2.4 the matches with the most goals
# MAGIC SELECT date, home_team_goal, away_team_goal,
# MAGIC        home_team_goal + away_team_goal AS total_goals
# MAGIC FROM Match ORDER BY total_goals DESC, date LIMIT 5;

# COMMAND ----------

# 2.2.5 the same question in Python
matches = spark.table("Match")
last_season = matches.filter("season = '2015/2016'")
print(last_season.count())

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 rows before the join
# MAGIC SELECT count(*) AS matches FROM Match;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 rows after the join
# MAGIC SELECT count(*) AS matches_joined
# MAGIC FROM Match m JOIN Team t ON m.home_team_api_id = t.team_api_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 matches that found no team
# MAGIC SELECT count(*) AS matches_without_a_team
# MAGIC FROM Match m LEFT JOIN Team t ON m.home_team_api_id = t.team_api_id
# MAGIC WHERE t.team_api_id IS NULL;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 ratings before the join
# MAGIC SELECT count(*) AS ratings FROM Player_Attributes;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 ratings after the join
# MAGIC SELECT count(*) AS ratings_joined
# MAGIC FROM Player_Attributes pa JOIN Player p ON pa.player_api_id = p.player_api_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.2 the key is unique: one row for each team id
# MAGIC SELECT count(*) AS teams, count(DISTINCT team_api_id) AS different_ids FROM Team;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 2.3.4 goals per season; add a bar chart from the result
# MAGIC SELECT season, count(*) AS matches, sum(home_team_goal + away_team_goal) AS goals
# MAGIC FROM Match GROUP BY season ORDER BY season;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.3 build the six tables
# MAGIC CREATE OR REPLACE TABLE Country AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Country.parquet`;
# MAGIC CREATE OR REPLACE TABLE League AS SELECT * FROM parquet.`/Volumes/main/default/soccer/League.parquet`;
# MAGIC CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;
# MAGIC CREATE OR REPLACE TABLE Player AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player.parquet`;
# MAGIC CREATE OR REPLACE TABLE Player_Attributes AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player_Attributes.parquet`;
# MAGIC CREATE OR REPLACE TABLE Team AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Team.parquet`;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.3 how many rows in each table
# MAGIC SELECT 'Country' AS table_name, count(*) AS table_rows FROM Country
# MAGIC UNION ALL SELECT 'League', count(*) FROM League
# MAGIC UNION ALL SELECT 'Match', count(*) FROM Match
# MAGIC UNION ALL SELECT 'Player', count(*) FROM Player
# MAGIC UNION ALL SELECT 'Player_Attributes', count(*) FROM Player_Attributes
# MAGIC UNION ALL SELECT 'Team', count(*) FROM Team
# MAGIC ORDER BY table_name;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.3 a look at five matches
# MAGIC SELECT season, date, home_team_api_id, away_team_api_id, home_team_goal, away_team_goal
# MAGIC FROM Match ORDER BY date, match_api_id LIMIT 5;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.3 ratings that belong to no player
# MAGIC SELECT count(*) AS ratings_without_a_player
# MAGIC FROM Player_Attributes pa LEFT JOIN Player p ON pa.player_api_id = p.player_api_id
# MAGIC WHERE p.player_api_id IS NULL;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.4 question 1: goals per match in each league
# MAGIC SELECT l.name AS league, count(*) AS matches, sum(m.home_team_goal + m.away_team_goal) AS goals,
# MAGIC        round(avg(m.home_team_goal + m.away_team_goal), 2) AS goals_per_match
# MAGIC FROM Match m JOIN League l ON m.league_id = l.id
# MAGIC GROUP BY l.name ORDER BY goals_per_match DESC, l.name;

# COMMAND ----------

# 3.1.4 question 1 again, in Python
from collections import Counter

league_names = {row.id: row.name for row in spark.table("League").select("id", "name").collect()}
games, goals = Counter(), Counter()
for m in spark.table("Match").select("league_id", "home_team_goal", "away_team_goal").collect():
    league = league_names[m.league_id]
    games[league] += 1
    goals[league] += m.home_team_goal + m.away_team_goal
HALF_UP = 1e-9  # SQL rounds 2.425 up to 2.43; this makes Python do the same
answer_1 = [(name, games[name], goals[name], round(goals[name] / games[name] + HALF_UP, 2)) for name in games]
answer_1.sort(key=lambda row: (-row[3], row[0]))
for row in answer_1:
    print(*row)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.4 question 2: goals in each season
# MAGIC SELECT season, sum(home_team_goal + away_team_goal) AS goals
# MAGIC FROM Match GROUP BY season ORDER BY goals DESC;

# COMMAND ----------

# 3.1.4 question 2 again, in Python
goals = Counter()
for m in spark.table("Match").select("season", "home_team_goal", "away_team_goal").collect():
    goals[m.season] += m.home_team_goal + m.away_team_goal
answer_2 = goals.most_common()
for row in answer_2:
    print(*row)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.4 question 3: home wins, draws, away wins
# MAGIC SELECT sum(CASE WHEN home_team_goal > away_team_goal THEN 1 ELSE 0 END) AS home_wins,
# MAGIC        sum(CASE WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END) AS draws,
# MAGIC        sum(CASE WHEN home_team_goal < away_team_goal THEN 1 ELSE 0 END) AS away_wins
# MAGIC FROM Match;

# COMMAND ----------

# 3.1.4 question 3 again, in Python
home_wins = draws = away_wins = 0
for m in spark.table("Match").select("home_team_goal", "away_team_goal").collect():
    home_wins += m.home_team_goal > m.away_team_goal
    draws += m.home_team_goal == m.away_team_goal
    away_wins += m.home_team_goal < m.away_team_goal
answer_3 = [(home_wins, draws, away_wins)]
print(home_wins, draws, away_wins)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.4 question 4: most goals at home
# MAGIC SELECT t.team_long_name AS team, sum(m.home_team_goal) AS home_goals
# MAGIC FROM Match m JOIN Team t ON m.home_team_api_id = t.team_api_id
# MAGIC GROUP BY t.team_long_name ORDER BY home_goals DESC, t.team_long_name LIMIT 5;

# COMMAND ----------

# 3.1.4 question 4 again, in Python
team_names = {row.team_api_id: row.team_long_name for row in spark.table("Team").collect()}
home_goals = Counter()
for m in spark.table("Match").select("home_team_api_id", "home_team_goal").collect():
    home_goals[team_names[m.home_team_api_id]] += m.home_team_goal
answer_4 = sorted(home_goals.items(), key=lambda row: (-row[1], row[0]))[:5]
for row in answer_4:
    print(*row)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 3.1.4 question 5: best rating per player
# MAGIC SELECT p.player_name AS player, max(pa.overall_rating) AS best_rating
# MAGIC FROM Player p JOIN Player_Attributes pa ON pa.player_api_id = p.player_api_id
# MAGIC GROUP BY p.player_name ORDER BY best_rating DESC, p.player_name LIMIT 5;

# COMMAND ----------

# 3.1.4 question 5 again, in Python
player_names = {row.player_api_id: row.player_name for row in spark.table("Player").collect()}
best = {}
for r in spark.table("Player_Attributes").select("player_api_id", "overall_rating").collect():
    if r.overall_rating is not None:
        name = player_names[r.player_api_id]
        best[name] = max(best.get(name, 0), r.overall_rating)
answer_5 = sorted(best.items(), key=lambda row: (-row[1], row[0]))[:5]
for row in answer_5:
    print(*row)
