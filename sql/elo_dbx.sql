-- Elo season-end ratings, Databricks-runnable form of sql/elo.sql (no MAP, no LATERAL, no DuckDB-only calls).
-- Idea: the rating of a team only changes on a day it plays. Replay the calendar one DAY per recursion step,
-- carrying one row per (parameter set, team), so the recursion is about 1,700 steps (plus, on each date where a team plays twice, one step per match that day instead of one) instead of 26,000 matches.
-- Same rules as src/dbx_ds/elo.py (date, then match_api_id): a date on which no team plays twice is one step; a date
-- on which some team does is replayed one match per step in match_api_id order (tests/test_same_day.py checks it).
-- Spark refuses window functions and aggregates over the recursive table, so each step joins the table to itself for the
-- opponent's rating. MAX RECURSION LEVEL is Databricks and Spark syntax (the default stops at 100 steps); DuckDB has no
-- such clause, so the local runs drop it (sqldemo.for_duckdb). Same result on DuckDB and Apache Spark; on Databricks one
-- season had not finished after 8 minutes 40 seconds (docs/course5/).
-- Keep params at one (k_factor, home_advantage) pair here: on the full database one pair is about 507,000 rows, and Spark stops a
-- recursion at 1,000,000. The view elo_state in sql/c5_views.sql takes many pairs, because it ends in LIMIT ALL.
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
