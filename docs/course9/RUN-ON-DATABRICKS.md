# Data Engineer Associate: run the demos on Databricks

**Run on Databricks Free Edition on 31 December 2026**, by the author: the demos gave the results under "Check".
**Not run on Databricks yet:** the push in 3.5.1, which needs a linked Git account. The demo stops before it.

The tests do not run cells marked "Databricks only". The others gave the output in `expected/course9_spark.txt` on a local
Apache Spark 4.2.1, with local folders in place of volumes and Spark's own file query in place of `read_files`.

Notebook: `notebooks/course9_data_engineer.py`. All data is made up and written by the notebook.

## Set up once

1. Import the notebook. If your catalog is not called `workspace`, replace that name everywhere.
2. Run the first code cell, below the title. **It deletes the schema `de_exam_demo` and everything in it**, then makes it again, empty.
3. Run the second code cell. It holds the folder name and one helper.

Before any recording: the browser shows no email address, workspace address or token. Job pages, the notebook picker and the
Workspace page all show your email address.

## Demos

### 1.2.2 COPY INTO incremental loads
Two CSV files with 50 orders each. The same COPY INTO statement runs three times; a third file with 50 orders arrives before
the last run.
**Check:** the three counts are 100, 100 and 150.
**Reset:** run the first two code cells of the notebook.

### 1.2.5 JDBC, ODBC and REST ingestion
A web request, then the reply lands as a file in the volume and as a table. The address is a public page of the Python package
index and needs no key. Free Edition allows only some web addresses; this one worked.
**Check:** status 200, then two rows: `six-1.16.0-py2.py3-none-any.whl` with 11053 and `six-1.16.0.tar.gz` with 34041.
**Reset:** none; both writes replace what is there.

### 1.2.7 Semi-structured and nested data
Run the setup cell first. Then: orders with nested items, one row for each item, the same data in a VARIANT column, and the file
as bytes.
**Check:** 2 orders, then 3 items. The VARIANT query shows Oslo and Lima, and A1 twice.
**Reset:** none; every cell replaces what it wrote.

### 2.3.1 Cleaning bronze into silver
Run the setup cell first. Read bronze, clean it in SQL, write silver, verify.
**Check:** 4 rows become 3. The missing amount and the text `abc` are both 0. No row is without an id.
**Reset:** run the setup cell of this lesson.

### 2.3.3 Reshaping columns, rows and tables
Run the setup cell first. Total, new name, first and last name; then explode, explode_outer and a filter.
**Check:** explode gives 4 rows, explode_outer gives 5 with one null, the filter leaves Ada Berg with 10.
**Reset:** none; nothing is written.

### 2.3.4 Deduplication
Run the setup cell first.
**Check:** 1,000 rows, 880 different orders. Both ways give 880. With row_number, 120 are `paid`: the later row won.
**Reset:** none; nothing is written.

### 2.3.5 Aggregations and summaries
Run the setup cell first.
**Check:** north has 5,000 sales and 4,000 with an amount. mean and avg are both 2.9994. 5,000 exact customers. The summary has
eight rows. The approximate count is not printed, because it can differ between versions.
**Reset:** none; nothing is written.

### 2.3.8 Data quality checks and validation rules
One cell must fail, so run these cells one at a time and not with Run all.
**Check:** the good row goes in, the negative price is refused with an error that names the rule, and the table still has two rows.
**Reset:** run the first cell of this lesson; it makes the table again, without rules.

### 3.4.1 Task types and the DAG
Page demo. The job made here is used by 3.4.4, 3.4.5, 4.6.1 and 4.6.2, so keep it until the end.
1. Make a small notebook called `step` with one Python cell: `print("ok")`.
2. Jobs, Create job. Name it `exam-demo`. Task `ingest`: type Notebook, notebook `step`.
3. Add task `clean`: Notebook, `step`, Depends on `ingest`. Add task `report`: Notebook, `step`, Depends on `clean`.
4. Open the task type list and point at SQL, Dashboard and Pipeline. Do not save a new type.
5. Run now, then open the run in Graph view.

**Check:** three boxes, two arrows, no loop; all three succeed.
**Hide:** Job details, on the right, shows your name and your email address.
**Reset:** none yet. The last take of 4.6.2 deletes the job.

### 3.4.4 Scheduled and file arrival triggers
Page demo with one cell.
1. Run the first two code cells of the notebook, then the setup cell for the job lessons.
2. In the job, Add trigger, Scheduled. Show the choices and cancel.
3. Add trigger, File arrival. Location: `/Volumes/workspace/de_exam_demo/raw/incoming/`. Save.
4. Wait until the trigger says "Last evaluated". Then run the 3.4.4 cell and wait on the Runs tab. It took about a minute.

**Check:** a new run starts without a click, and its Launched column says "By file arrival". Cut the wait in the edit.
**Hide:** Job details, on the right, shows your name and your email address.
**Reset:** delete the trigger.

### 3.4.5 Table update triggers
Page demo with one cell.
1. If the table `watched` is not there, run the first two code cells of the notebook, then the setup cell for the job lessons.
2. In the job, Add trigger, Table update. Table: `workspace.de_exam_demo.watched`. Save.
3. Wait until the trigger says "Last evaluated". Then run the 3.4.5 cell and wait on the Runs tab.

**Check:** a new run starts without a click, and its Launched column says "By table update".
**Hide:** Job details, on the right, shows your name and your email address.
**Reset:** delete the trigger.

### 3.5.1 Git folders and pull requests
Page demo. It needs no Git account and stops before the push. Before recording: in the workspace, Create, Git folder, with the
address of this public repository. Beside that folder, not inside it, make a notebook with this cell:

```
%sh
cd databricks-data-science
git switch main
git switch -c demo-change
```

1. Run the cell. Its last line is `Switched to a new branch 'demo-change'`. If it says that the branch exists, run the reset first.
2. In the Git folder open `README.md`. The branch button above the text says `demo-change`. Add a few words to the first line.
3. Click the branch button. The Git dialog shows one changed file, the old line in red and the new line in green.
4. Point at Commit & Push, but do not click it.

**Check:** the dialog says `Branch: demo-change` and `1 changed file`, and only the first line of `README.md` differs.
**Say so:** Commit & Push sends the branch to the Git provider and needs a linked account. The pull request is then opened on the
provider's site, not here. The button Create Branch needs the account too; without one it stops with "No Git credential configured".
**Hide:** the page of the Git folder shows your email address in its path, and so does the Web Terminal.
**Reset:** a second cell in the same notebook:

```
%sh
cd databricks-data-science
git restore README.md
git switch main
git branch -D demo-change
```

### 4.6.1 Job run history and baselines
Page demo. Before recording, run the job from 3.4.1 at least five times. For one longer bar, change `step` to
`import time; time.sleep(60)`, run once, and change it back. All three tasks run `step`, so that run takes about three and a half
minutes; ours normally take 10 to 20 seconds.
1. Open the job, Runs tab. In the matrix each column is a run: the bar is its total time, the squares below are its tasks.
2. Point at the longer bar. Read its duration in the list below the matrix.

**Check:** one bar is clearly longer than the others, and the list shows start time, duration and status.
**Hide:** Job details, on the right, shows your name and your email address.
**Reset:** none.

### 4.6.2 Monitoring pipeline health in the Jobs UI
Page demo. Before recording, make a second notebook `broken` with the cell `raise ValueError("planted")`, set it on task `clean`,
run the job once, and set `clean` back to `step`.
1. Runs tab: count the failed runs and all runs.
2. Open the failed run, Graph view. Follow the arrows back from `report` to `clean`.
3. Click `clean` and read the error. Then open the Timeline view.

**Check:** `ingest` succeeded, `clean` failed with "planted", `report` says "Upstream failed". Serverless compute tries `clean`
again by itself, so it shows two attempts and the run takes about a minute and a half.
**Hide:** Job details, on the right, shows your name and your email address.
**Reset:** delete the job and both notebooks after the last take.

### 4.7.2 GRANT, REVOKE and DENY
`account users` is the group of everyone in the account. DENY has no cell: in Unity Catalog the statement does not apply, so the lesson explains it.
SELECT alone does not let the group read: it also needs USE CATALOG and USE SCHEMA.

**Check:** the group holds SELECT in the first list and is not in the second. The list can show an email address: hide it.
**Reset:** run the first cell of this lesson, then the REVOKE cell.

### 4.7.3 Column masking and row-level security
Run the first cell of 4.7.2 first. The rules name a group, `demo_admins`, that must not contain you.
**Check:** before, two rows and two addresses. After, only the north row, and `***` in place of the address.
**Reset:** run the last cell of this lesson.

## Check it on a local Spark

Needs Java 17 and `pip install pyspark==4.2.1`. The test is skipped when they are missing, so CI does not run it:

```bash
python -m pytest tests/test_course9_demos.py
```
