# Course 5: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database. The catalog there is called
`workspace`, not `main`. The lessons gave the numbers in the expected file, **but not with the two recursive Elo cells, 1.2.4 and
1.3.2, which are too slow there**: see below. For that run a different Databricks SQL query, not in this repo yet, built their
tables. So the 0 differing Elo rows of 3.1.3 compare Python with that query.

Notebook: `notebooks/course5_sports_analytics_sql.sql`. Works with Databricks Free Edition. It needs Databricks Runtime 17.0
or later for `WITH RECURSIVE`. Attach serverless compute, not a SQL warehouse, because lesson 3.1.3 has a Python cell.

## Before anything else: how long does the Elo take?

**Too long on Databricks.** The Elo queries take one recursion step per match date: 203 for lesson 1.2.4 and 1,694 for
lesson 1.3.2. On Free Edition the first, run as check 7 of `docs/smoke/`, had not finished after 8 minutes and 40 seconds and was stopped.
The second has more than eight times the steps and was not tried.
The same two queries on DuckDB, inside a Python cell of a Databricks notebook, took 0.2 and 7.1 seconds with the same ratings.
Which way the lesson shows is not decided yet. **Until then, skip 1.2.4 and 1.3.2 on Databricks, and also 1.3.5, 3.1.3 and
3.1.4, which need the table of 1.3.2.**

**The recursion limit.** Databricks stops a recursion after 100 steps. The queries say `MAX RECURSION LEVEL 2000`. It must be
at least the number of steps. Databricks also stops a recursion at 1,000,000 rows; this one makes about 507,000.

## Set up once

1. Upload the Parquet files to a Volume (Course 1, lesson 2.1.5). If your catalog is not called `main`, change the paths in
   the first cell and in lesson 3.1.3.
2. Add this repo as a Git folder and open the notebook from there. Lesson 3.1.3 imports `src/dbx_ds`.
3. Add a new cell at the top with a schema of your own: `CREATE SCHEMA IF NOT EXISTS soccer_course5; USE soccer_course5;`. The
   cell after it replaces any table called `Match`, `Player`, `Player_Attributes`, `Team` or `League` in the current schema.
   **`USE` lasts for one session.** Run that cell again each time you come back. The
   install in lesson 3.1.3 kept it when we tried.
   `SELECT current_schema()` shows where you are.
4. Run the cells from top to bottom once, without the ones named above. Three cells build tables that later cells read: 1.3.2 (`elo_table`),
   1.3.5 (`standings`) and 2.1.3 (`player_table`).

## Which numbers you will see

| Data | Compare with |
|---|---|
| Full database | `expected/course5_full.txt` |
| Small sample (`data/fixture/`) | `expected/course5_fixture.txt` |

The recordings use the full database. **Ratings in the small sample are made up**: never present them as real players'
ratings.

Before any recording: the browser shows no email address, workspace address or token.

## Demos

### 1.1.5 A two-team example
Forecast 0.64. Home win +7.2, draw -2.8, home loss -12.8.

### 1.2.4 Replay a season
The first season in the data. Manchester United 1656.4, Liverpool 1649.9.

### 1.3.2 Run all leagues
SL Benfica 1868.8. 1,481 team-seasons, 299 teams.

### 1.3.3 Home advantage
11,917 home wins, 6,596 draws, 7,466 away wins. 45.9, 25.4 and 28.7 percent.

### 1.3.5 Check against standings
Two cells. Leicester City is first on points and third on Elo. Rank correlation: England 0.958, Spain 0.923, Italy 0.962.

### 2.1.3 Standardize by position
The raw rating beside the win share. Nothing is adjusted for position.

### 2.1.5 Rank the field
Two ranks side by side. Lionel Messi 89.35. 3,003 players.

### 2.2.2 Season windows
Two cells: two dates in one season, then 2,199 players in the first season and 3,003 in the last.

### 2.2.4 Top ten and a winner
Two cells: the MVP of each season, then the top ten.

### 2.3.3 Residuals as a signal
Nine names, from Sami Khedira 145 to Arjen Robben -11.

### 2.3.4 Shortlist the under-rated
The same nine in score order. Flagged: in the top 20 on score, not the MVP, and
either a gap of 10 or more places or at most 15 starts (Arjen Robben). Matuidi and Marchisio are equal in every input.

### 3.1.3 Check against Python
Install `duckdb`, run the Python cell, then the SQL cell. 1,481 and 22,248 rows, 0 differing.

### 3.1.4 Write the report
England's top five by Elo, Lionel Messi 89.35, and five names with the biggest gap.
