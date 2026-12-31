# Data Engineer Associate: run the demos on Databricks

**Not run on Databricks yet.** Cells marked "Databricks only" are not in the tests. The others gave the output in
`expected/course9_spark.txt` on a local Apache Spark 4.2.1, with local folders in place of volumes. This line changes only after someone has followed this page
in a real workspace.

Notebook: `notebooks/course9_data_engineer.py`. All data is made up and written by the notebook.

## Set up once

1. Import the notebook. If your catalog is not called `workspace`, replace that name everywhere.
2. Run the first code cell, below the title. **It deletes the schema `de_exam_demo` and everything in it**, then makes it again, empty.
3. Run the second code cell. It holds the folder name and one helper.

Before any recording: the browser shows no email address, workspace address or token.

## Demos

### 1.2.2 COPY INTO incremental loads
Two CSV files with 50 orders each. The same COPY INTO statement runs three times; a third file with 50 orders arrives before
the last run.
**Check:** the three counts are 100, 100 and 150.
**Reset:** run the first two code cells of the notebook.

### 1.2.5 JDBC, ODBC and REST ingestion
A web request, then the reply lands as a file in the volume and as a table. The address is a public page of the Python package
index and needs no key. **Try this one early:** Free Edition allows only some web addresses, and we have not checked this one.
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

## Check it on a local Spark

Needs Java 17 and `pip install pyspark==4.2.1`. The test is skipped when they are missing, so CI does not run it:

```bash
python -m pytest tests/test_course9_demos.py
```
