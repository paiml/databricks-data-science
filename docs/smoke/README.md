# Databricks smoke test

Eleven short checks that answer what a local run cannot. **Run on Databricks Free Edition on
31 December 2026:** checks 1 to 6 gave the expected result. Check 7 had not finished after 8 minutes and 40 seconds and was
stopped. Checks 8 to 11 were not run.

1. Run `make data`, then upload `data/parquet/Match.parquet` and `data/parquet/Team.parquet` to a Volume, for example
   `/Volumes/main/default/soccer/`.
2. Import `smoke_test.sql` as a notebook. If your catalog is not called `main` (it may be `workspace`), change the two paths.
3. Run the cells one at a time. Write down the result of each, and the time of checks 7 and 9.
   If the session restarts, run check 1 again first: it picks the schema.

| Check | Expected with the full database |
|---|---|
| 1 | your catalog name, and `dbx_ds_smoke` |
| 2, 3 | no error |
| 4 | 25979 matches, 1694 dates, 33 columns |
| 5 | 2.43 |
| 6 | null, no error |
| 7 | no error; **note the time** |
| 8 | Manchester United 1656.4, Liverpool 1649.9 |
| 9 | no error; **note the time** |
| 10 | SL Benfica 1868.8, FC Bayern Munich 1846.2 |
| 11 | an error that says `negative goals` |

**Check 9 can be slow.** The Elo query takes one recursion step per match date. On a busy local Apache Spark each step took
about a third of a second on the small sample and more on the full database. Free Edition has a daily compute quota, so run
check 7 first, and skip checks 9 and 10 if it took more than two minutes. The time of check 7 decides how the SQL course is recorded.

The notebook works in a schema of its own, `dbx_ds_smoke`. Clean up: `DROP SCHEMA dbx_ds_smoke CASCADE`.
