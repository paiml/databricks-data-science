# Course 5: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database: every lesson gave the numbers in
the expected file. The catalog there is called `workspace`, not `main`. The tests check the cells on DuckDB.

Notebook: `notebooks/course5_sports_analytics_sql.sql`. Works with Databricks Free Edition. Attach serverless compute, not a SQL
warehouse, because some cells are Python. The first cell installs `duckdb`, so the notebook needs the Python package index.

## Who runs the Elo query

**DuckDB does, inside the notebook.** The recursion takes one step for each match date: 203 in lesson 1.2.4 and 1,694 in lesson
1.3.2. On Free Edition the two cells took 3 and 10 seconds. Databricks' own engine had not finished the first after 8 minutes and
40 seconds (check 7 of `docs/smoke/`), and we stopped it. The cells save the ratings as Databricks tables, and Databricks SQL does
the rest. Say on screen that DuckDB runs this query.

`sql/elo_dbx.sql` is the same query with `MAX RECURSION LEVEL 2000`, which Databricks needs because it stops a recursion after 100
steps.

## Set up once

1. Upload the Parquet files to a Volume (Course 1, lesson 2.1.5). If your catalog is not called `main`, change the paths in
   the DuckDB cell and in the cell that makes the tables.
2. Add this repo as a Git folder and open the notebook from there. The DuckDB cell imports `src/dbx_ds`.
3. Add a new cell at the top with a schema of your own: `CREATE SCHEMA IF NOT EXISTS soccer_course5; USE soccer_course5;`. The
   cell that makes the tables replaces any table called `Match`, `Player`, `Player_Attributes`, `Team` or `League` in the current schema.
   **`USE` and the DuckDB cells last for one session.** Run them again each time you come back.
   `SELECT current_schema()` shows where you are.
4. Run the cells from top to bottom once. Four lessons build tables that later cells read: 1.2.4 (`first_season`),
   1.3.2 (`elo_table`), 1.3.5 (`standings`) and 2.1.3 (`player_table`). Lesson 3.1.3 makes tables too, in its Python cell, for its own SQL cell.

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
Two cells: DuckDB makes the ratings, then SQL shows them. The first season in the data. 188 teams rated. Manchester United 1656.4, Liverpool 1649.9.

### 1.3.2 Run all leagues
Two cells: DuckDB makes the ratings, then SQL shows them. SL Benfica 1868.8. 1,481 team-seasons, 299 teams.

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
Run the Python cell, then the SQL cell. 1,481 and 22,248 rows, 0 differing. For Elo this compares Python with the query DuckDB ran.

### 3.1.4 Write the report
England's top five by Elo, Lionel Messi 89.35, and five names with the biggest gap.
