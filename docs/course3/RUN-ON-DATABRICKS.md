# Course 3: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author, with the full database: every cell ran, and every lesson
gave the numbers in the expected file. The catalog there is called `workspace`, not `main`. The tests check the cells on DuckDB.

Notebook: `notebooks/course3_data_science_from_zero.py`. Works with Databricks Free Edition. The first cell installs `duckdb`
and `matplotlib`, so the notebook needs internet access to the Python package index.

## Set up once

1. Upload the Parquet files to a Volume (Course 1, lesson 2.1.5).
2. Add this repo as a Git folder and open the notebook from there. It imports `src/dbx_ds`.
3. Tell it where the data is: add `os.environ["DBX_DS_DATA"] = "/Volumes/main/default/soccer"` as the first line after the
   imports in the first Python cell. Without it the notebook uses the small sample, and the cell that loads the data says so. If your catalog is not called `main`, change
   the path.
4. Run the notebook from top to bottom once. Lessons 2.3.3 to 2.3.5 and 3.1.4 use the model fitted just before them.

## Which numbers you will see

| Data | Compare with |
|---|---|
| Full database | `expected/course3_full.txt` |
| Small sample (`data/fixture/`) | `expected/course3_fixture.txt` |

The recordings use the full database. **Ratings in the small sample are made up**: never present them as real players'
ratings. Where the expected file says `chart <title>`, Databricks draws the chart.

Before any recording: the browser shows no email address, workspace address or token.

Where the expected file says `YYYY-MM-DD`, the notebook prints today's date.

## Demos, one cell each

### 1.1.3 Pick the target
11,917 of 25,979 matches are home wins: 0.459.

### 1.2.4 Check the ranges
Goals 0 to 10, ratings 33 to 94, eight seasons. Home win, draw and away win add up to 1.

### 1.2.5 Log every change
One line: 836 rows dropped, why, and today's date.

### 1.3.3 Home and away splits
1.545 goals at home, 1.161 away. Then, for the last eight matches, what the home side scores at home and what the away side
concedes away, from earlier matches only.

### 2.1.4 The dumb baseline
"Home will not win" is right 0.541 of the time.

### 2.1.5 Why 100 percent is a warning
`goal_diff` is far ahead of every honest input. It is the final score.

### 2.2.3 Read the coefficients
Inputs as z-scores: potential 3.52, reactions 2.85.

### 2.2.5 Under-rated players are residuals
Ten players whose rating is far below what the model says.

### 2.3.2 Logistic regression
Score 0 gives 0.5. Then the weights, and five test matches with score, probability and call. The fit takes some seconds.

### 2.3.3 Accuracy and log loss
A wrong 0.99 costs 4.6; a wrong 0.51 costs 0.71. The plain rates score 1.071. The fit takes some seconds.

### 2.3.5 Compare with the baseline
On 6,651 test matches: the baseline 0.444, model 0.507. The baseline picks home every time; its
log loss is of the plain training rates (2.3.3). Gain 6.3 points, typical error 0.6.

### 3.1.2 Frame the question
The plan, with a bar of two points and today's date.

### 3.1.3 Build features
Blanks per column. 1,538 matches have at least one. None is dropped: a blank counts as 0 points for that side.
