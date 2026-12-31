-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Smoke test
-- MAGIC Run the cells one at a time and write down what each shows. See `docs/smoke/README.md`.
-- MAGIC If your catalog is not called `main`, change the paths in checks 2 and 3 first.
-- MAGIC If the session restarts, run check 1 again before you go on: it picks the schema.

-- COMMAND ----------

-- check 1: a schema of its own, so no table of yours is replaced
CREATE SCHEMA IF NOT EXISTS dbx_ds_smoke;
USE dbx_ds_smoke;
SELECT current_catalog() AS catalog_name, current_schema() AS schema_name;

-- COMMAND ----------

-- check 2: the Volume files become tables
CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;

-- COMMAND ----------

-- check 3
CREATE OR REPLACE TABLE Team AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Team.parquet`;

-- COMMAND ----------

-- check 4: full database 25979, 1694 and 33
SELECT count(*) AS matches, count(DISTINCT date) AS match_dates,
       (SELECT count(*) FROM information_schema.columns
        WHERE table_schema = current_schema() AND lower(table_name) = 'match') AS match_columns
FROM Match;

-- COMMAND ----------

-- check 5: halves round up, so 2.43
SELECT round(CAST(4656 AS DOUBLE) / 1920, 2) AS rounded;

-- COMMAND ----------

-- check 6: a check that passes shows null and no error
SELECT assert_true(count(*) = 0, 'negative goals') AS clean_gate FROM Match WHERE home_team_goal < 0 OR away_team_goal < 0;

-- COMMAND ----------

-- check 7: Elo for one season, 203 steps. WRITE DOWN HOW LONG IT TAKES.
CREATE OR REPLACE TABLE smoke_elo_season AS
WITH RECURSIVE
params(pid, k_factor, home_advantage, scale, initial_rating) AS (
  VALUES (1, CAST(20.0 AS DOUBLE), CAST(100.0 AS DOUBLE), CAST(400.0 AS DOUBLE), CAST(1500.0 AS DOUBLE))
),
raw AS (
  SELECT
    match_api_id, season, date,
    home_team_api_id AS home, away_team_api_id AS away,
    CASE WHEN home_team_goal > away_team_goal THEN 1.0
         WHEN home_team_goal = away_team_goal THEN 0.5
         ELSE 0.0 END AS actual_home
  FROM Match
  WHERE home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL AND season = '2008/2009'
),
repeat_dates AS (
  SELECT DISTINCT date FROM (
    SELECT date, home AS team FROM raw UNION ALL SELECT date, away FROM raw
  ) t
  GROUP BY date, team
  HAVING count(*) > 1
),
played AS (
  SELECT
    match_api_id, season, home, away, actual_home,
    dense_rank() OVER (ORDER BY raw.date, CASE WHEN r.date IS NOT NULL THEN match_api_id ELSE 0 END) AS day
  FROM raw
  LEFT JOIN repeat_dates r ON r.date = raw.date
),
sides AS (
  SELECT match_api_id, season, day, home AS team, away AS opponent, 1 AS is_home, actual_home AS actual FROM played
  UNION ALL
  SELECT match_api_id, season, day, away AS team, home AS opponent, 0 AS is_home, actual_home AS actual FROM played
),
schedule AS (
  SELECT d.day, t.team, coalesce(sd.opponent, t.team) AS opponent,
         coalesce(sd.is_home, 1) AS is_home, coalesce(sd.actual, 0.0) AS actual,
         CASE WHEN sd.team IS NULL THEN 0.0 ELSE 1.0 END AS plays
  FROM (SELECT DISTINCT day FROM sides) d
  CROSS JOIN (SELECT DISTINCT team FROM sides) t
  LEFT JOIN sides sd ON sd.day = d.day AND sd.team = t.team
),
state(day, pid, team, rating) MAX RECURSION LEVEL 2000 AS (
  SELECT 0, p.pid, t.team, p.initial_rating
  FROM (SELECT DISTINCT team FROM sides) t CROSS JOIN params p
  UNION ALL
  SELECT
    c.day, s.pid, s.team,
    s.rating + c.plays * p.k_factor * CASE
      WHEN c.is_home = 1 THEN c.actual - 1.0 / (1.0 + power(10.0, (o.rating - (s.rating + p.home_advantage)) / p.scale))
      ELSE 1.0 / (1.0 + power(10.0, (s.rating - (o.rating + p.home_advantage)) / p.scale)) - c.actual
    END
  FROM state s
  JOIN schedule c ON c.day = s.day + 1 AND c.team = s.team
  JOIN state o ON o.day = s.day AND o.pid = s.pid AND o.team = c.opponent
  JOIN params p ON p.pid = s.pid
),
season_last AS (
  SELECT season, team, max(day) AS day FROM sides GROUP BY season, team
)
SELECT l.season, l.team AS team_api_id, st.rating
FROM season_last l
JOIN state st ON st.team = l.team AND st.day = l.day
ORDER BY l.season, l.team;

-- COMMAND ----------

-- check 8: full database: Manchester United 1656.4, then Liverpool 1649.9
SELECT t.team_long_name, round(e.rating, 1) AS rating
FROM smoke_elo_season e JOIN Team t ON t.team_api_id = e.team_api_id
ORDER BY e.rating DESC LIMIT 5;

-- COMMAND ----------

-- check 9: Elo for all seasons, 1,694 steps. Skip it if check 7 took more than two minutes. WRITE DOWN HOW LONG IT TAKES.
CREATE OR REPLACE TABLE smoke_elo AS
WITH RECURSIVE
params(pid, k_factor, home_advantage, scale, initial_rating) AS (
  VALUES (1, CAST(20.0 AS DOUBLE), CAST(100.0 AS DOUBLE), CAST(400.0 AS DOUBLE), CAST(1500.0 AS DOUBLE))
),
raw AS (
  SELECT
    match_api_id, season, date,
    home_team_api_id AS home, away_team_api_id AS away,
    CASE WHEN home_team_goal > away_team_goal THEN 1.0
         WHEN home_team_goal = away_team_goal THEN 0.5
         ELSE 0.0 END AS actual_home
  FROM Match
  WHERE home_team_goal IS NOT NULL AND away_team_goal IS NOT NULL
),
repeat_dates AS (
  SELECT DISTINCT date FROM (
    SELECT date, home AS team FROM raw UNION ALL SELECT date, away FROM raw
  ) t
  GROUP BY date, team
  HAVING count(*) > 1
),
played AS (
  SELECT
    match_api_id, season, home, away, actual_home,
    dense_rank() OVER (ORDER BY raw.date, CASE WHEN r.date IS NOT NULL THEN match_api_id ELSE 0 END) AS day
  FROM raw
  LEFT JOIN repeat_dates r ON r.date = raw.date
),
sides AS (
  SELECT match_api_id, season, day, home AS team, away AS opponent, 1 AS is_home, actual_home AS actual FROM played
  UNION ALL
  SELECT match_api_id, season, day, away AS team, home AS opponent, 0 AS is_home, actual_home AS actual FROM played
),
schedule AS (
  SELECT d.day, t.team, coalesce(sd.opponent, t.team) AS opponent,
         coalesce(sd.is_home, 1) AS is_home, coalesce(sd.actual, 0.0) AS actual,
         CASE WHEN sd.team IS NULL THEN 0.0 ELSE 1.0 END AS plays
  FROM (SELECT DISTINCT day FROM sides) d
  CROSS JOIN (SELECT DISTINCT team FROM sides) t
  LEFT JOIN sides sd ON sd.day = d.day AND sd.team = t.team
),
state(day, pid, team, rating) MAX RECURSION LEVEL 2000 AS (
  SELECT 0, p.pid, t.team, p.initial_rating
  FROM (SELECT DISTINCT team FROM sides) t CROSS JOIN params p
  UNION ALL
  SELECT
    c.day, s.pid, s.team,
    s.rating + c.plays * p.k_factor * CASE
      WHEN c.is_home = 1 THEN c.actual - 1.0 / (1.0 + power(10.0, (o.rating - (s.rating + p.home_advantage)) / p.scale))
      ELSE 1.0 / (1.0 + power(10.0, (s.rating - (o.rating + p.home_advantage)) / p.scale)) - c.actual
    END
  FROM state s
  JOIN schedule c ON c.day = s.day + 1 AND c.team = s.team
  JOIN state o ON o.day = s.day AND o.pid = s.pid AND o.team = c.opponent
  JOIN params p ON p.pid = s.pid
),
season_last AS (
  SELECT season, team, max(day) AS day FROM sides GROUP BY season, team
)
SELECT l.season, l.team AS team_api_id, st.rating
FROM season_last l
JOIN state st ON st.team = l.team AND st.day = l.day
ORDER BY l.season, l.team;

-- COMMAND ----------

-- check 10: full database: SL Benfica 1868.8 first, FC Bayern Munich 1846.2 second
SELECT t.team_long_name, round(e.rating, 1) AS rating
FROM smoke_elo e JOIN Team t ON t.team_api_id = e.team_api_id
WHERE e.season = '2015/2016' ORDER BY e.rating DESC LIMIT 5;

-- COMMAND ----------

-- check 11: this one must FAIL with the message: negative goals
SELECT assert_true(false, 'negative goals') AS planted_gate;
