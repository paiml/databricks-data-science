-- Course 1 demo queries, by lesson. The notebook carries each one in a %sql cell (tests/test_course1.py).
-- Numbers in the comments were measured on the FULL database (sha256 4df85697...39a9). Plain ANSI SQL.

-- 2.2.2 every column, then the three we want
SELECT * FROM Match LIMIT 10;                                      -- 33 columns
SELECT date, home_team_goal, away_team_goal FROM Match LIMIT 10;

-- 2.2.4 count, filter, sort
SELECT count(*) AS matches FROM Match;                             -- 25979
SELECT count(*) AS matches FROM Match WHERE season = '2015/2016';  -- 3326
SELECT date, home_team_goal, away_team_goal,
       home_team_goal + away_team_goal AS total_goals
FROM Match ORDER BY total_goals DESC, date LIMIT 5;                -- 12, 12, 11, 10, 10

-- 2.3.2 join, and count before and after
SELECT count(*) AS matches FROM Match;                             -- 25979
SELECT count(*) AS matches_joined
FROM Match m JOIN Team t ON m.home_team_api_id = t.team_api_id;    -- 25979
SELECT count(*) AS matches_without_a_team
FROM Match m LEFT JOIN Team t ON m.home_team_api_id = t.team_api_id
WHERE t.team_api_id IS NULL;                                       -- 0
SELECT count(*) AS ratings FROM Player_Attributes;                 -- 183978
SELECT count(*) AS ratings_joined
FROM Player_Attributes pa JOIN Player p ON pa.player_api_id = p.player_api_id;  -- 183978
SELECT count(*) AS teams, count(DISTINCT team_api_id) AS different_ids FROM Team;  -- 299, 299

-- 2.3.4 goals per season: the rows behind the bar chart
SELECT season, count(*) AS matches, sum(home_team_goal + away_team_goal) AS goals
FROM Match GROUP BY season ORDER BY season;                        -- 2015/2016: 3326, 9162

-- 3.1.3 check the tables: rows, a look, and ids that do not match
SELECT 'Country' AS table_name, count(*) AS table_rows FROM Country
UNION ALL SELECT 'League', count(*) FROM League
UNION ALL SELECT 'Match', count(*) FROM Match
UNION ALL SELECT 'Player', count(*) FROM Player
UNION ALL SELECT 'Player_Attributes', count(*) FROM Player_Attributes
UNION ALL SELECT 'Team', count(*) FROM Team
ORDER BY table_name;                                               -- 11, 11, 25979, 11060, 183978, 299
SELECT season, date, home_team_api_id, away_team_api_id, home_team_goal, away_team_goal
FROM Match ORDER BY date, match_api_id LIMIT 5;
SELECT count(*) AS ratings_without_a_player
FROM Player_Attributes pa LEFT JOIN Player p ON pa.player_api_id = p.player_api_id
WHERE p.player_api_id IS NULL;                                     -- 0

-- 3.1.4 question 1: goals per match in each league
SELECT l.name AS league, count(*) AS matches, sum(m.home_team_goal + m.away_team_goal) AS goals,
       round(avg(m.home_team_goal + m.away_team_goal), 2) AS goals_per_match
FROM Match m JOIN League l ON m.league_id = l.id
GROUP BY l.name ORDER BY goals_per_match DESC, l.name;             -- 11 rows, Eredivisie 3.08 first

-- 3.1.4 question 2: goals in each season
SELECT season, sum(home_team_goal + away_team_goal) AS goals
FROM Match GROUP BY season ORDER BY goals DESC;                    -- 2015/2016 first, 9162

-- 3.1.4 question 3: home wins, draws, away wins
SELECT sum(CASE WHEN home_team_goal > away_team_goal THEN 1 ELSE 0 END) AS home_wins,   -- 11917
       sum(CASE WHEN home_team_goal = away_team_goal THEN 1 ELSE 0 END) AS draws,        -- 6596
       sum(CASE WHEN home_team_goal < away_team_goal THEN 1 ELSE 0 END) AS away_wins     -- 7466
FROM Match;

-- 3.1.4 question 4: most goals at home
SELECT t.team_long_name AS team, sum(m.home_team_goal) AS home_goals
FROM Match m JOIN Team t ON m.home_team_api_id = t.team_api_id
GROUP BY t.team_long_name ORDER BY home_goals DESC, t.team_long_name LIMIT 5;  -- Real Madrid CF 505, FC Barcelona 495, ...

-- 3.1.4 question 5: best rating per player
SELECT p.player_name AS player, max(pa.overall_rating) AS best_rating
FROM Player p JOIN Player_Attributes pa ON pa.player_api_id = p.player_api_id
GROUP BY p.player_name ORDER BY best_rating DESC, p.player_name LIMIT 5;  -- Messi 94, Ronaldo 93, Buffon 93, Rooney 93
