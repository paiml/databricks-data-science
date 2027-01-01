# Machine Learning Associate: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author: the cells gave the output in
`expected/course10_databricks.txt`. The tests recompute the summary table in plain Python. They do not run Spark, MLflow or
Optuna, so the other numbers rest on that run.

Notebook: `notebooks/course10_ml_associate.py`. All customers are made up and written by the notebook.

## Set up once

1. Import the notebook and attach serverless compute. If your catalog is not called `workspace`, replace that name everywhere.
2. Run the cells above lesson 1.1.1 from top to bottom. The install takes about half a minute and restarts Python.
   **Setup 2 deletes the schema `ml_exam_demo` and everything in it**, then makes it again, empty. The MLflow experiment
   `/Shared/ml_exam_demo` stays.
3. In a new session, run the install, the restart and Setup 1 again. Leave out Setup 2 to keep your models.

Before any recording: the browser shows no email address, workspace address or token. MLflow pages and links show them.

## Demos

### 1.1.1 Summary statistics on a Spark DataFrame
Two cells: all statistics, then only the ones you name.
**Check:** 400 customers, mean 28.43 months and 48.14 spend, 124 of 400 left (mean 0.31).
**Say so:** `dbutils.data.summarize()` stops on Free Edition: it is not supported on serverless compute. Do not run it.
**Reset:** none; the cells only read.

### 2.2.2 Develop a training pipeline
Two cells: build the pipeline, then fit and check it.
**Check:** four fitted stages, 78 of 100 right.
**Reset:** none; nothing is saved.

### 2.5.2 Distributed tuning with Optuna
Two cells: the function that Spark workers run, then the study. Optuna asks for four trials at a time and Spark runs each in its
own task. The first four trials are random; after that Optuna uses the scores it has heard.
**Check:** 12 trials, best `max_depth` 3 with `entropy`, accuracy 0.857. Four Spark tasks in each of the three rounds.
**Say so:** depth 3 is what matters. `gini` at depth 3 scores exactly the same; which one is shown
depends on the order of the trials.
**Say so:** MLflow has a ready-made class for this, `MlflowSparkStudy`. On Free Edition it stopped with an `end_time` error (MLflow
3.19.0, Optuna 4.9.0 and 5.1.0).
**Reset:** none; every run starts a new study.

### 3.2.2 Autologging
Two cells: fit two models with autologging on, then read what it wrote for the tree. Only `test_accuracy` is logged by hand.
**Check:** 14 settings, `max_depth` 3, and a list of metric names. The list can differ with another MLflow version.
**Reset:** none; each run of the cell adds two runs, and the lessons read the newest.

### 3.2.3 Identify the best run with the MLflow Client API
Run 3.2.2 first. One cell: the two newest runs that have a `test_accuracy`, best first.
**Check:** tree 0.88, line 0.82.
**Reset:** none; the cell only reads.

### 3.2.4 Compare two MLflow runs to select a production model
Run 3.2.2 first. No cell: this demo is in the MLflow pages.
1. Open Experiments, then `ml_exam_demo`.
2. Tick the runs `tree` and `line`, then click Compare.
3. Scroll past the plot to the tables Parameters and Metrics. The plot needs WebGL in the browser; the tables do not.

**Check:** `test_accuracy` is 0.88 for `tree` and 0.82 for `line`, as in 3.2.3.
**Reset:** none; close the page.

### 3.3.1 Register a model with the MLflow Client API in Unity Catalog
One cell: log a tree, make the name in Unity Catalog, make version 1 from the logged model.
**Check:** `workspace.ml_exam_demo.churn version 1 READY`.
**Reset:** run Setup 2. A second run without it stops, because the name exists.
