# Course 4: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database: every cell ran, and every notebook
lesson gave the numbers in the expected file. Lessons 1.2.5, 1.3.6 and 3.1.3 are terminal commands and were not run there. The catalog there is called `workspace`, not `main`. The tests check the cells on DuckDB.

Notebook: `notebooks/course4_sports_analytics_python.py`. Works with Databricks Free Edition. The first cell installs `duckdb`,
so the notebook needs internet access to the Python package index.

## Set up once

1. Upload the Parquet files to a Volume (Course 1, lesson 2.1.5).
2. Add this repo as a Git folder and open the notebook from there. It imports `src/dbx_ds`.
3. Tell it where the data is: add `os.environ["DBX_DS_DATA"] = "/Volumes/main/default/soccer"` as the first line after the
   imports in the first Python cell. Without it the notebook uses the small sample, and the cell that loads the data says so. If your catalog is not called `main`, change
   the path.
4. Run the notebook from top to bottom once. Later cells use names set by earlier ones.

## Which numbers you will see

| Data | Compare with |
|---|---|
| Full database | `expected/course4_full.txt` |
| Small sample (`data/fixture/`) | `expected/course4_fixture.txt` |

The recordings use the full database. **Ratings in the small sample are made up**: never present them as real players'
ratings.

Before any recording: the browser shows no email address, workspace address or token.

## Demos

Ratings and scores rank the players of all leagues together. The season is 2015/2016.

### 1.1.5 A two-team example
Forecast 0.64. Home win +7.2, draw -2.8, home loss -12.8.

### 1.2.2 Sort matches by date
25,979 matches. The first is BSC Young Boys 1-2 FC Basel on 2008-07-18. Shuffled, the ratings stay the same.

### 1.2.5 Test it
Terminal, not the notebook. In the repo folder, after `make install`: `python -m pytest tests/test_elo.py -v`. Eleven tests pass.
Names: `expected/course4_1.2.5.txt`.

### 1.3.2 Run all leagues
1,481 ratings, 299 teams. SL Benfica 1868.8 is first. No team plays in two leagues, so ratings compare best inside a league.

### 1.3.3 Home advantage
Home 45.9 percent. Error by home bonus: 0.1651, 0.1577, 0.1591, 0.1677.

### 1.3.6 Why some code slows down
Terminal, not the notebook. Needs Rust 1.100.1 (another version can count different sort steps). In the repo folder:
`cargo run --release --manifest-path crates/valencia-big-o/Cargo.toml -- scaling`. The first run builds the program; after that it takes some seconds.
Five functions count their steps for 10 to 100,000 records of daylight. At 100,000: 1, 17, 100,000, 1,724,663 and 4,999,950,000.
Output: `expected/course4_1.3.6.txt`. More about the program: `crates/valencia-big-o/README.md`.

### 2.1.3 Standardize by position
The lesson keeps its title, but the score does not use position. Both inputs run from 0 to 100.

### 2.1.5 Rank the field
3,003 players. Lionel Messi 89.35 is first.

### 2.2.2 Season windows
Two dates in one season. 2,199 qualified players in the first season, 3,003 in the last.

### 2.2.3 Team strength from Elo
The top players' clubs hold places 6, 2, 5, 4 and 2 of 188.

### 2.3.3 Residuals as a signal
Nine names. Gaps from -11 (Arjen Robben) to 145 (Sami Khedira).

### 2.3.5 Explain each name
Rating, starts, win share and club for the same nine names.

### 3.1.3 Test the numbers
Terminal. `python -m pytest tests/test_parity.py -v`, then, after `make data`, on the full database
`dbx-ds parity --data-dir data/parquet`: 1,481 and 22,248 rows, 0 different. The second takes about 15 seconds.
Expected: `expected/course4_3.1.3.txt` and `expected/course4_parity_full.txt`.

### 3.1.4 Write the report
Elo table of the English league, Lionel Messi 89.35, five names, and the limits.
