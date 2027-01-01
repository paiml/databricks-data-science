-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Course 5: Sports Analytics on Databricks in SQL
-- MAGIC The Elo ranking and the MVP of Course 4, in SQL. The queries are sql/elo_dbx.sql, run by DuckDB, and sql/mvp.sql.
-- MAGIC
-- MAGIC Data: European Soccer Database (ODbL 1.0). See the repo README. If your catalog is not `main`, change the paths.

-- COMMAND ----------

-- MAGIC %python
-- MAGIC %pip install duckdb

-- COMMAND ----------

-- MAGIC %python
-- MAGIC # DuckDB, for the recursive Elo query: it reads the same files. Databricks needs many minutes for that query
-- MAGIC import os
-- MAGIC import sys
-- MAGIC from pathlib import Path
-- MAGIC
-- MAGIC sys.path.insert(0, str(Path(os.environ.get("DBX_DS_ROOT", Path.cwd().parent)) / "src"))
-- MAGIC from dbx_ds import data
-- MAGIC
-- MAGIC duck = data.connect(Path(os.environ.get("DBX_DS_DATA", "/Volumes/main/default/soccer")))
-- MAGIC duck.execute("SET enable_progress_bar = false")
-- MAGIC ELO_COLUMNS = "season STRING, team_api_id BIGINT, rating DOUBLE"

-- COMMAND ----------

CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;
CREATE OR REPLACE TABLE Player AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player.parquet`;
CREATE OR REPLACE TABLE Player_Attributes AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Player_Attributes.parquet`;
CREATE OR REPLACE TABLE Team AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Team.parquet`;
CREATE OR REPLACE TABLE League AS SELECT * FROM parquet.`/Volumes/main/default/soccer/League.parquet`;

-- COMMAND ----------

-- are the player ratings real, or the made-up ones of the small sample?
SELECT CASE WHEN count(*) = 0 THEN 'Small sample: every player rating here is made up.'
            ELSE 'Player ratings: from the database.' END AS player_ratings
FROM Player_Attributes
WHERE overall_rating IS DISTINCT FROM 50 + ((id * 7919 + 104729) % 41);

-- COMMAND ----------

-- 1.1.5 a two-team example: both teams at 1500, the home side gets 100 points for the forecast
WITH results(result, actual) AS (VALUES ('home win', 1.0), ('draw', 0.5), ('home loss', 0.0)),
forecast AS (SELECT 1.0 / (1.0 + power(10.0, (1500.0 - (1500.0 + 100.0)) / 400.0)) AS expected)
SELECT result, round(expected, 2) AS home_forecast,
       round(20.0 * (actual - expected), 1) AS home_change,
       round(1500.0 + 20.0 * (actual - expected), 1) AS home_rating,
       round(1500.0 - 20.0 * (actual - expected), 1) AS away_rating
FROM results CROSS JOIN forecast
ORDER BY actual DESC;

-- COMMAND ----------

-- MAGIC %python
-- MAGIC # 1.2.4 replay a season: the first one in the data, one step per match date. DuckDB runs the recursion
-- MAGIC one_season = """
-- MAGIC WITH RECURSIVE
-- MAGIC params(pid, k_factor, home_advantage, scale, initial_rating) AS (
-- MAGIC   VALUES (1, CAST(20.0 AS DOUBLE), CAST(100.0 AS DOUBLE), CAST(400.0 AS DOUBLE), CAST(1500.0 AS DOUBLE))
-- MAGIC ),
-- MAGIC raw AS (
-- MAGIC   SELECT
-- MAGIC     match_api_id, season, date,
-- MAGIC     home_team_api_id AS home, away_team_api_id AS away,
-- MAGIC     CASE WHEN home_team_goal > away_team_goal THEN 1.0
-- MAGIC          WHEN home_team_goal = away_team_goal THEN 0.5
-- MAGIC          ELSE 0.0 END AS actual_home
-- MAGIC   FROM Match
-- MAGIC   WHERE home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL AND season = (SELECT min(season) FROM Match)
-- MAGIC ),
-- MAGIC repeat_dates AS (
-- MAGIC   SELECT DISTINCT date FROM (
-- MAGIC     SELECT date, home AS team FROM raw UNION ALL SELECT date, away FROM raw
-- MAGIC   ) t
-- MAGIC   GROUP BY date, team
-- MAGIC   HAVING count(*) > 1
-- MAGIC ),
-- MAGIC played AS (
-- MAGIC   SELECT
-- MAGIC     match_api_id, season, home, away, actual_home,
-- MAGIC     dense_rank() OVER (ORDER BY raw.date, CASE WHEN r.date IS NOT NULL THEN match_api_id ELSE 0 END) AS day
-- MAGIC   FROM raw
-- MAGIC   LEFT JOIN repeat_dates r ON r.date = raw.date
-- MAGIC ),
-- MAGIC sides AS (
-- MAGIC   SELECT match_api_id, season, day, home AS team, away AS opponent, 1 AS is_home, actual_home AS actual FROM played
-- MAGIC   UNION ALL
-- MAGIC   SELECT match_api_id, season, day, away AS team, home AS opponent, 0 AS is_home, actual_home AS actual FROM played
-- MAGIC ),
-- MAGIC schedule AS (
-- MAGIC   SELECT d.day, t.team, coalesce(sd.opponent, t.team) AS opponent,
-- MAGIC          coalesce(sd.is_home, 1) AS is_home, coalesce(sd.actual, 0.0) AS actual,
-- MAGIC          CASE WHEN sd.team IS NULL THEN 0.0 ELSE 1.0 END AS plays
-- MAGIC   FROM (SELECT DISTINCT day FROM sides) d
-- MAGIC   CROSS JOIN (SELECT DISTINCT team FROM sides) t
-- MAGIC   LEFT JOIN sides sd ON sd.day = d.day AND sd.team = t.team
-- MAGIC ),
-- MAGIC state(day, pid, team, rating) AS (
-- MAGIC   SELECT 0, p.pid, t.team, p.initial_rating
-- MAGIC   FROM (SELECT DISTINCT team FROM sides) t CROSS JOIN params p
-- MAGIC   UNION ALL
-- MAGIC   SELECT
-- MAGIC     c.day, s.pid, s.team,
-- MAGIC     s.rating + c.plays * p.k_factor * CASE
-- MAGIC       WHEN c.is_home = 1 THEN c.actual - 1.0 / (1.0 + power(10.0, (o.rating - (s.rating + p.home_advantage)) / p.scale))
-- MAGIC       ELSE 1.0 / (1.0 + power(10.0, (s.rating - (o.rating + p.home_advantage)) / p.scale)) - c.actual
-- MAGIC     END
-- MAGIC   FROM state s
-- MAGIC   JOIN schedule c ON c.day = s.day + 1 AND c.team = s.team
-- MAGIC   JOIN state o ON o.day = s.day AND o.pid = s.pid AND o.team = c.opponent
-- MAGIC   JOIN params p ON p.pid = s.pid
-- MAGIC ),
-- MAGIC season_last AS (
-- MAGIC   SELECT season, team, max(day) AS day FROM sides GROUP BY season, team
-- MAGIC )
-- MAGIC SELECT l.season, l.team AS team_api_id, st.rating
-- MAGIC FROM season_last l
-- MAGIC JOIN state st ON st.team = l.team AND st.day = l.day
-- MAGIC ORDER BY l.season, l.team
-- MAGIC """
-- MAGIC rows = duck.execute(one_season).fetchall()
-- MAGIC spark.createDataFrame(rows, ELO_COLUMNS).write.mode("overwrite").saveAsTable("first_season")
-- MAGIC print(len(rows), "teams rated")

-- COMMAND ----------

-- 1.2.4 the table at the end of that season
SELECT t.team_long_name, round(e.rating, 1) AS rating
FROM first_season e JOIN Team t ON t.team_api_id = e.team_api_id
ORDER BY e.rating DESC, e.team_api_id LIMIT 5;

-- COMMAND ----------

-- MAGIC %python
-- MAGIC # 1.3.2 run all leagues: every season, in DuckDB again
-- MAGIC every_season = """
-- MAGIC WITH RECURSIVE
-- MAGIC params(pid, k_factor, home_advantage, scale, initial_rating) AS (
-- MAGIC   VALUES (1, CAST(20.0 AS DOUBLE), CAST(100.0 AS DOUBLE), CAST(400.0 AS DOUBLE), CAST(1500.0 AS DOUBLE))
-- MAGIC ),
-- MAGIC raw AS (
-- MAGIC   SELECT
-- MAGIC     match_api_id, season, date,
-- MAGIC     home_team_api_id AS home, away_team_api_id AS away,
-- MAGIC     CASE WHEN home_team_goal > away_team_goal THEN 1.0
-- MAGIC          WHEN home_team_goal = away_team_goal THEN 0.5
-- MAGIC          ELSE 0.0 END AS actual_home
-- MAGIC   FROM Match
-- MAGIC   WHERE home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
-- MAGIC ),
-- MAGIC repeat_dates AS (
-- MAGIC   SELECT DISTINCT date FROM (
-- MAGIC     SELECT date, home AS team FROM raw UNION ALL SELECT date, away FROM raw
-- MAGIC   ) t
-- MAGIC   GROUP BY date, team
-- MAGIC   HAVING count(*) > 1
-- MAGIC ),
-- MAGIC played AS (
-- MAGIC   SELECT
-- MAGIC     match_api_id, season, home, away, actual_home,
-- MAGIC     dense_rank() OVER (ORDER BY raw.date, CASE WHEN r.date IS NOT NULL THEN match_api_id ELSE 0 END) AS day
-- MAGIC   FROM raw
-- MAGIC   LEFT JOIN repeat_dates r ON r.date = raw.date
-- MAGIC ),
-- MAGIC sides AS (
-- MAGIC   SELECT match_api_id, season, day, home AS team, away AS opponent, 1 AS is_home, actual_home AS actual FROM played
-- MAGIC   UNION ALL
-- MAGIC   SELECT match_api_id, season, day, away AS team, home AS opponent, 0 AS is_home, actual_home AS actual FROM played
-- MAGIC ),
-- MAGIC schedule AS (
-- MAGIC   SELECT d.day, t.team, coalesce(sd.opponent, t.team) AS opponent,
-- MAGIC          coalesce(sd.is_home, 1) AS is_home, coalesce(sd.actual, 0.0) AS actual,
-- MAGIC          CASE WHEN sd.team IS NULL THEN 0.0 ELSE 1.0 END AS plays
-- MAGIC   FROM (SELECT DISTINCT day FROM sides) d
-- MAGIC   CROSS JOIN (SELECT DISTINCT team FROM sides) t
-- MAGIC   LEFT JOIN sides sd ON sd.day = d.day AND sd.team = t.team
-- MAGIC ),
-- MAGIC state(day, pid, team, rating) AS (
-- MAGIC   SELECT 0, p.pid, t.team, p.initial_rating
-- MAGIC   FROM (SELECT DISTINCT team FROM sides) t CROSS JOIN params p
-- MAGIC   UNION ALL
-- MAGIC   SELECT
-- MAGIC     c.day, s.pid, s.team,
-- MAGIC     s.rating + c.plays * p.k_factor * CASE
-- MAGIC       WHEN c.is_home = 1 THEN c.actual - 1.0 / (1.0 + power(10.0, (o.rating - (s.rating + p.home_advantage)) / p.scale))
-- MAGIC       ELSE 1.0 / (1.0 + power(10.0, (s.rating - (o.rating + p.home_advantage)) / p.scale)) - c.actual
-- MAGIC     END
-- MAGIC   FROM state s
-- MAGIC   JOIN schedule c ON c.day = s.day + 1 AND c.team = s.team
-- MAGIC   JOIN state o ON o.day = s.day AND o.pid = s.pid AND o.team = c.opponent
-- MAGIC   JOIN params p ON p.pid = s.pid
-- MAGIC ),
-- MAGIC season_last AS (
-- MAGIC   SELECT season, team, max(day) AS day FROM sides GROUP BY season, team
-- MAGIC )
-- MAGIC SELECT l.season, l.team AS team_api_id, st.rating
-- MAGIC FROM season_last l
-- MAGIC JOIN state st ON st.team = l.team AND st.day = l.day
-- MAGIC ORDER BY l.season, l.team
-- MAGIC """
-- MAGIC rows = duck.execute(every_season).fetchall()
-- MAGIC spark.createDataFrame(rows, ELO_COLUMNS).write.mode("overwrite").saveAsTable("elo_table")
-- MAGIC print(len(rows), "team-seasons rated")

-- COMMAND ----------

-- 1.3.2 the latest rating of each team
SELECT t.team_long_name, round(e.rating, 1) AS rating,
       (SELECT count(*) FROM elo_table) AS team_seasons, (SELECT count(DISTINCT team_api_id) FROM elo_table) AS teams
FROM (SELECT *, row_number() OVER (PARTITION BY team_api_id ORDER BY season DESC) AS recency FROM elo_table) e
JOIN Team t ON t.team_api_id = e.team_api_id
WHERE e.recency = 1
ORDER BY e.rating DESC, e.team_api_id LIMIT 5;

-- COMMAND ----------

-- 1.3.3 home advantage: count the results
SELECT count_if(home_team_goal > away_team_goal) AS home_wins,
       count_if(home_team_goal = away_team_goal) AS draws,
       count_if(home_team_goal < away_team_goal) AS away_wins,
       round(100.0 * count_if(home_team_goal > away_team_goal) / count(*), 1) AS home_percent,
       round(100.0 * count_if(home_team_goal = away_team_goal) / count(*), 1) AS draw_percent,
       round(100.0 * count_if(home_team_goal < away_team_goal) / count(*), 1) AS away_percent,
       round(avg(home_team_goal), 3) AS home_goals, round(avg(away_team_goal), 3) AS away_goals
FROM Match WHERE home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL;

-- COMMAND ----------

-- 1.3.5 check against standings: points rank beside Elo rank, England
CREATE OR REPLACE TABLE standings AS
WITH played AS (
  SELECT league_id, home_team_api_id AS team_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS points,
         home_team_goal - away_team_goal AS goal_difference, home_team_goal AS goals
  FROM Match WHERE season = '2015/2016' AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT league_id, away_team_api_id AS team_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS points,
         away_team_goal - home_team_goal AS goal_difference, away_team_goal AS goals
  FROM Match WHERE season = '2015/2016' AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
),
totals AS (
  SELECT league_id, team_api_id, sum(points) AS points, sum(goal_difference) AS goal_difference, sum(goals) AS goals
  FROM played GROUP BY league_id, team_api_id
)
SELECT x.league_id, x.team_api_id, x.points, e.rating,
       row_number() OVER (PARTITION BY x.league_id ORDER BY x.points DESC, x.goal_difference DESC, x.goals DESC, x.team_api_id) AS points_rank,
       row_number() OVER (PARTITION BY x.league_id ORDER BY e.rating DESC, x.team_api_id) AS elo_rank
FROM totals x JOIN elo_table e ON e.team_api_id = x.team_api_id AND e.season = '2015/2016';
SELECT t.team_long_name, s.points, round(s.rating, 1) AS elo, s.points_rank, s.elo_rank
FROM standings s JOIN Team t ON t.team_api_id = s.team_api_id JOIN League l ON l.id = s.league_id
WHERE l.name = 'England Premier League'
ORDER BY s.points_rank LIMIT 5;

-- COMMAND ----------

-- 1.3.5 the rank correlation of every league: 1 means the two orders are the same
SELECT l.name, count(*) AS teams,
       round(1.0 - 6.0 * sum(power(s.points_rank - s.elo_rank, 2)) / (count(*) * (count(*) * count(*) - 1)), 3) AS rank_correlation
FROM standings s JOIN League l ON l.id = s.league_id
GROUP BY l.name ORDER BY l.name;

-- COMMAND ----------

-- 2.1.3 standardize by position: the query does not. Everyone keeps the raw rating, 0 to 100
CREATE OR REPLACE TABLE player_table AS
WITH
params AS (
  SELECT CAST(0.7 AS DOUBLE) AS quality_weight, CAST(0.3 AS DOUBLE) AS impact_weight, 10 AS min_appearances,
         15 AS few_appearances, 20 AS top_score_rank, 10 AS rank_gap,
         8 AS season_start_month, CAST(1000000.0 AS DOUBLE) AS score_scale
),
attrs AS (
  SELECT
    player_api_id, id, date, overall_rating,
    CASE WHEN CAST(substr(date, 6, 2) AS INTEGER) >= p.season_start_month
         THEN substr(date, 1, 4) || '/' || CAST(CAST(substr(date, 1, 4) AS INTEGER) + 1 AS STRING)
         ELSE CAST(CAST(substr(date, 1, 4) AS INTEGER) - 1 AS STRING) || '/' || substr(date, 1, 4)
    END AS season
  FROM Player_Attributes
  CROSS JOIN params p
  WHERE overall_rating IS NOT NULL AND date IS NOT NULL
),
latest AS (
  SELECT season, player_api_id, overall_rating AS rating
  FROM (
    SELECT *, row_number() OVER (PARTITION BY season, player_api_id ORDER BY date DESC, id DESC) AS rn
    FROM attrs
  )
  WHERE rn = 1
),
starts AS (
  SELECT season, home_player_1 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_1 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_2 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_2 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_3 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_3 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_4 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_4 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_5 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_5 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_6 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_6 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_7 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_7 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_8 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_8 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_9 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_9 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_10 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_10 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, home_player_11 AS player_api_id, CASE WHEN home_team_goal > away_team_goal THEN 3 WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE home_player_11 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_1 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_1 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_2 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_2 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_3 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_3 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_4 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_4 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_5 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_5 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_6 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_6 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_7 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_7 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_8 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_8 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_9 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_9 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_10 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_10 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
  UNION ALL
  SELECT season, away_player_11 AS player_api_id, CASE WHEN away_team_goal > home_team_goal THEN 3 WHEN away_team_goal = home_team_goal THEN 1 ELSE 0 END AS pts FROM Match WHERE away_player_11 IS NOT NULL AND home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
),
involvement AS (
  SELECT season, player_api_id, count(*) AS appearances, sum(pts) AS pts
  FROM starts
  GROUP BY season, player_api_id
),
scored AS (
  SELECT
    l.season, l.player_api_id, pl.player_name, l.rating, i.appearances,
    CAST(100.0 AS DOUBLE) * i.pts / (CAST(3.0 AS DOUBLE) * i.appearances) AS win_share,
    floor((p.quality_weight * l.rating + p.impact_weight * (CAST(100.0 AS DOUBLE) * i.pts / (CAST(3.0 AS DOUBLE) * i.appearances))) * p.score_scale + 0.5) / p.score_scale AS score
  FROM latest l
  JOIN involvement i ON i.season = l.season AND i.player_api_id = l.player_api_id
  JOIN Player pl ON pl.player_api_id = l.player_api_id
  CROSS JOIN params p
  WHERE i.appearances >= p.min_appearances
),
ranked AS (
  SELECT *,
    row_number() OVER (PARTITION BY season ORDER BY score DESC, player_api_id) AS score_rank,
    rank() OVER (PARTITION BY season ORDER BY rating DESC) AS rating_rank
  FROM scored
)
SELECT
  season, player_api_id, player_name,
  CAST(rating AS DOUBLE) AS overall_rating,
  CAST(appearances AS BIGINT) AS appearances,
  win_share, score, score_rank, rating_rank,
  score_rank = 1 AS is_mvp,
  (score_rank <> 1 AND score_rank <= p.top_score_rank
     AND (rating_rank - score_rank >= p.rank_gap OR appearances <= p.few_appearances)) AS is_adjacent
FROM ranked
CROSS JOIN params p
ORDER BY season, score_rank;
SELECT player_name, overall_rating, round(win_share, 1) AS win_share
FROM player_table WHERE season = '2015/2016' ORDER BY score_rank LIMIT 5;

-- COMMAND ----------

-- 2.1.5 rank the field: row_number gives one MVP, rank lets equal ratings share a place
SELECT player_name, round(score, 2) AS score,
       row_number() OVER (ORDER BY score DESC, player_api_id) AS score_rank,
       rank() OVER (ORDER BY overall_rating DESC) AS rating_rank,
       count(*) OVER () AS qualified_players
FROM player_table WHERE season = '2015/2016' ORDER BY score_rank LIMIT 5;

-- COMMAND ----------

-- 2.2.2 season windows: August to December belong to the year, January to July to the year before
SELECT day, CASE WHEN CAST(substr(day, 6, 2) AS INT) >= 8
                 THEN concat(substr(day, 1, 4), '/', CAST(CAST(substr(day, 1, 4) AS INT) + 1 AS STRING))
                 ELSE concat(CAST(CAST(substr(day, 1, 4) AS INT) - 1 AS STRING), '/', substr(day, 1, 4)) END AS season
FROM (VALUES ('2015-09-21'), ('2016-05-25')) AS days(day) ORDER BY day;

-- COMMAND ----------

-- 2.2.2 qualified players, season by season
SELECT season, count(*) AS qualified_players FROM player_table GROUP BY season ORDER BY season;

-- COMMAND ----------

-- 2.2.4 the MVP of every season: score rank 1
SELECT season, player_name, round(score, 2) AS score FROM player_table WHERE score_rank = 1 ORDER BY season;

-- COMMAND ----------

-- 2.2.4 the top ten of 2015/2016
SELECT score_rank, player_name, round(score, 2) AS score
FROM player_table WHERE season = '2015/2016' AND score_rank <= 10 ORDER BY score_rank;

-- COMMAND ----------

-- 2.3.3 residuals as a signal: rating rank minus score rank
SELECT player_name, score_rank, rating_rank, rating_rank - score_rank AS gap, appearances AS starts
FROM player_table WHERE season = '2015/2016' AND is_adjacent ORDER BY gap DESC, score_rank;

-- COMMAND ----------

-- 2.3.4 shortlist the under-rated: one flag, in score order. Flagged: score rank at most 20, not the MVP, and either
-- 10 or more places better on score than on rating, or at most 15 starts
SELECT player_name, round(score, 2) AS score, overall_rating, appearances AS starts, round(win_share, 1) AS win_share, rating_rank
FROM player_table WHERE season = '2015/2016' AND is_adjacent ORDER BY score_rank;

-- COMMAND ----------

-- MAGIC %python
-- MAGIC # 3.1.3 check against Python, step 1: run the Course 4 code and save its two tables
-- MAGIC from dataclasses import astuple
-- MAGIC
-- MAGIC from dbx_ds import queries
-- MAGIC
-- MAGIC elo_rows = queries.python_elo(duck)
-- MAGIC player_rows = [astuple(p) for p in queries.python_mvp(duck)]
-- MAGIC player_schema = (
-- MAGIC     "season STRING, player_api_id BIGINT, player_name STRING, overall_rating DOUBLE, appearances BIGINT, "
-- MAGIC     "win_share DOUBLE, score DOUBLE, score_rank BIGINT, rating_rank BIGINT, is_mvp BOOLEAN, is_adjacent BOOLEAN"
-- MAGIC )
-- MAGIC spark.createDataFrame(elo_rows, ELO_COLUMNS).write.mode("overwrite").saveAsTable("py_elo")
-- MAGIC spark.createDataFrame(player_rows, player_schema).write.mode("overwrite").saveAsTable("py_players")
-- MAGIC print("Python rows:", len(elo_rows), "and", len(player_rows))

-- COMMAND ----------

-- 3.1.3 check against Python, step 2: full join, then count the rows where anything differs
SELECT 'Elo' AS result, count(*) AS row_count,
       count_if(p.rating IS NULL OR s.rating IS NULL OR abs(p.rating - s.rating) > 0.000000001) AS differing_rows,
       max(abs(p.rating - s.rating)) AS largest_difference
FROM py_elo p FULL JOIN elo_table s ON s.season = p.season AND s.team_api_id = p.team_api_id
UNION ALL
SELECT 'Players', count(*),
       count_if(p.score IS NULL OR s.score IS NULL OR abs(p.score - s.score) > 0.000000001
                OR p.player_name <> s.player_name OR p.overall_rating <> s.overall_rating OR p.appearances <> s.appearances OR abs(p.win_share - s.win_share) > 0.000000001
                OR p.score_rank <> s.score_rank OR p.rating_rank <> s.rating_rank
                OR p.is_mvp <> s.is_mvp OR p.is_adjacent <> s.is_adjacent),
       max(abs(p.score - s.score))
FROM py_players p FULL JOIN player_table s ON s.season = p.season AND s.player_api_id = p.player_api_id
ORDER BY result;

-- COMMAND ----------

-- 3.1.4 write the report: a table, a name, a short list
WITH elo_top AS (
  SELECT 1 AS part, 'Elo, England' AS section, s.elo_rank AS place, t.team_long_name AS name, round(s.rating, 1) AS value
  FROM standings s JOIN Team t ON t.team_api_id = s.team_api_id JOIN League l ON l.id = s.league_id
  WHERE l.name = 'England Premier League' AND s.elo_rank <= 5
),
people AS (
  SELECT *, rating_rank - score_rank AS gap,
         row_number() OVER (PARTITION BY is_mvp, is_adjacent ORDER BY rating_rank - score_rank DESC, score_rank) AS place
  FROM player_table WHERE season = '2015/2016'
)
SELECT section, place, name, value, rating, starts, gap FROM (
  SELECT part, section, place, name, value, CAST(NULL AS DOUBLE) AS rating, CAST(NULL AS BIGINT) AS starts, CAST(NULL AS BIGINT) AS gap FROM elo_top
  UNION ALL
  SELECT 2, 'MVP', 1, player_name, round(score, 2), overall_rating, appearances, gap FROM people WHERE is_mvp
  UNION ALL
  SELECT 3, 'MVP-adjacent', place, player_name, round(score, 2), overall_rating, appearances, gap FROM people WHERE is_adjacent AND place <= 5
) report
ORDER BY part, place;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC Limits of the report: no position adjustment; win share favours strong teams; ratings compare inside a league.
