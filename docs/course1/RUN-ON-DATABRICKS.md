# Course 1: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database: every cell ran but one, and every
lesson gave the numbers in the expected file. The markdown cell of lesson 2.1.4 was added on 1 January 2027 and has not been run there. The catalog there is called `workspace`, not `main`. The tests check the cells on DuckDB.

Notebook: `notebooks/course1_databricks_from_zero.py`. Works with Databricks Free Edition; nothing to install.

## Which numbers you will see

| Data you upload | Compare with |
|---|---|
| Full database (`make data`, then `data/parquet/`) | `expected/course1_full.txt` |
| Small sample (`data/fixture/`) | `expected/course1_fixture.txt` |

The recordings use the full database. **Ratings in the small sample are made up**: never present them as real players'
ratings. Keep `NOTICE.txt` with any copy of the sample.

Both files are made by the notebook itself:

```bash
dbx-ds notebook notebooks/course1_databricks_from_zero.py --data-dir data/parquet
```

Three differences from the screen are normal: Databricks shows every column, may write numbers with separators, and may
return other rows when a query has `LIMIT` but no `ORDER BY` (lesson 2.2.2).

## Order

Import the notebook first: Workspace, your folder, Import, then the file above.

Run the lessons in the order below. 2.1.5 makes the tables, so everything after it needs 2.1.5. If your catalog is not
called `main` (it may be `workspace`), replace `main` in the `/Volumes/main/...` paths first.

Before any recording: the browser shows no email address, workspace address or token, and sign-in is never recorded.

### 2.1.2 Sign up and find your way

Page walk, no cell.

1. Start signed in, on the home page.
2. In the left sidebar open Workspace, then Catalog, then Compute.
3. Return to the home page.

**Reset:** go back to the home page.
**Check:** all three names are readable; no account menu is open.

### 2.1.3 Create a notebook and run it

1. New, Notebook. Rename it `Soccer Data Book`. Set the language to SQL.
2. Type the 2.1.3 cell and press Shift+Enter. The answer is 2.
3. Change the cell, run it again, then use Run all.
4. Start a run and press Stop.

**Reset:** delete the notebook.
**Check:** the first answer is 2; the stopped run says it was cancelled. A short query can finish before you press Stop,
so press it while the compute is still starting.

### 2.1.4 Cells in SQL and Python

Three cells. The SQL cell answers 2, the Python cell prints `hello`, and the markdown cell turns into a heading and a sentence.

### 2.1.5 Upload files and create tables

1. Catalog, `workspace` (or `main`), `default`, Create, Volume. Name it `soccer`.
2. Upload the six files: Country, League, Match, Player, Player_Attributes, Team (`.parquet`).
3. Run the two 2.1.5 cells.
4. Refresh the catalog.

**Reset:** only to record this lesson again: drop the six tables and delete the `soccer` volume. Later lessons need them.
**Check:** six files in the volume and six tables in the schema.

### 2.2.2 SELECT and LIMIT

Two cells: ten rows with every column (33), then ten rows with three.

### 2.2.4 Sort and count

Three cells: all matches, one season, then the five matches with the most goals.

### 2.2.5 The same question in Python

One Python cell. It prints the same number as the second cell of 2.2.4.

### 2.3.2 Join and check the join

Six cells. The counts before and after each join are equal, no match is without a team, and Team has one row per id.

### 2.3.4 Make a chart

One cell, eight rows on the full database. Then, beside the result: plus sign, Visualization, Bar. X is `season`, Y is
`goals`. The tallest bar is 2015/2016.

### 2.3.5 Save and share a notebook

Page walk, no cell.

1. Rename the notebook, add a markdown title, and use Run all.
2. Save a named version from the version history.
3. Open Share, look at the choices, and close it without adding anyone.

**Reset:** delete the added title.
**Check:** the saved version is in the list; no person's name or address is visible in the Share box.

### 3.1.3 Build the tables

Four cells: make the six tables again, count their rows, look at five matches, and count ratings with no player (0).

### 3.1.4 Answer and chart

Five questions, each in SQL and then in Python. The two answers are the same rows. For questions 1 and 2, add a bar chart
from the SQL result.

### 3.1.5 Package and share the book

Page walk, no cell.

1. Use Run all, from the top.
2. Scroll once from the first cell to the last.
3. Save a named version, then open Share and close it.

**Reset:** none.
**Check:** every cell finished without an error; the five answers match the expected file.
