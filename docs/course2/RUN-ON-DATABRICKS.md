# Course 2: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database: every cell ran, and every lesson
gave the numbers in the expected file. The catalog there is called `workspace`, not `main`. The tests check the cells on DuckDB.

Notebook: `notebooks/course2_statistics_from_zero.py`. Works with Databricks Free Edition. The first cell installs `duckdb`
and `matplotlib`, so the notebook needs internet access to the Python package index.

## Set up once

1. Upload the Parquet files to a Volume (Course 1, lesson 2.1.5).
2. Add this repo as a Git folder and open the notebook from there. It imports `src/dbx_ds`.
3. Tell it where the data is: add `os.environ["DBX_DS_DATA"] = "/Volumes/main/default/soccer"` as the first line after the
   imports in the first Python cell. Without it the notebook uses the small sample, and the cell that loads the data says so. If your catalog is not called `main`, change
   the path.
4. Run the cells up to the first lesson, then the lesson you want. Lessons do not depend on each other.

## Which numbers you will see

| Data | Compare with |
|---|---|
| Full database | `expected/course2_full.txt` |
| Small sample (`data/fixture/`) | `expected/course2_fixture.txt` |

The recordings use the full database. **Ratings in the small sample are made up**: never present them as real players'
ratings. Where the expected file says `chart <title>`, Databricks draws the chart.

Before any recording: the browser shows no email address, workspace address or token.

## Demos, one cell each

### 1.1.3 Mean and median
Mean 2 and median 2; one wild match moves the mean to 3 and leaves the median. Home goals: 1.545 and 1.

### 1.1.4 Variance and standard deviation
Two players average 2. Variance 0 and 4, standard deviation 0 and 2. The cell divides by the count, as the lesson does.

### 1.2.2 Histograms of ratings
Ratings from 33 to 94 in bins of 10, 5 and 2, then a chart. One hump each time.

### 1.2.4 Outliers you should keep
Two matches with ten home goals. The mean hardly moves without them.

### 1.2.5 Outliers you should fix
836 rows have no rating. Height is in centimetres and weight in pounds. The change log has one line.

### 1.3.4 Box plots
All ratings: 64, 69, 73. Then one box for each league: every rating, from any date, of every
player who started a match there. `low` and `high` are the ends of the whiskers. Each value past them is a dot in the chart, down
to 33 and up to 94.

### 1.3.5 Beware of small samples
The typical error at 10, 380 and 25,979 matches: 0.158, 0.026, 0.003.

### 2.1.3 Independent events
0.227 times 0.3344 is 0.0759; the counted share is 0.0761.

### 2.1.4 Conditional probability
0.459 in all matches, 0.593 when the home side scored.

### 2.1.5 Odds and fair odds
Fair odds 2.18, 3.94 and 3.48.

### 2.2.4 Check the fit
Home goals: real shares beside Poisson shares, then a chart. Variance 1.683, mean 1.545.

### 2.3.3 Rating and value
Mean rating 68.6, mean potential 73.46.

### 2.3.4 The z-score
A rating of 84 is 2.19 above; 64 is 0.65 below. Netherlands 1.77, France -1.3.
