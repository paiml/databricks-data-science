# Expected output

One section for each lesson. `dbx-ds notebook` makes the first two kinds.

- `*_full.txt`: the full database.
- `*_fixture.txt`: the small sample in `data/fixture/`. **Its ratings are made up.** The player names are real, so never show these
  ratings as theirs. The files exist only so that the tests can run without the full database.
- `*_spark.txt`: run by hand on a local Apache Spark.
- `*_databricks.txt`: copied from a run on Databricks, without log lines.
