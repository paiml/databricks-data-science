# Changelog

## Unreleased

- CI has a job `contracts`, and `gate` needs it: every tracked JSON file is one strict JSON document (`make json-check`), the contracts pass pv (`make contracts`), the repo passes the checks of pmat (`make comply`), and each of the three fails on a planted fault (`make test-ci-checks`). A third pmat check is off, CB-1700 (branch protection), because the token of a CI job may not read that setting; the owner checks it instead.
- Contracts for the demos of the three certification courses. They say which outputs come from a run by hand on Databricks on 31 December 2026 and which five need a local Spark to be tested again.
- Contracts for the demos of Courses 2 to 5. Two demos of Course 4 are terminal commands and have a kind of evidence of their own.
- `contracts/demo-evidence-v1.yaml` and `contracts/course1-demos-v1.yaml`: each demo of Course 1 is listed once with its cell or guide section, its tests and the kind of its evidence. SHACL shapes check the form. `tests/test_demo_contracts.py` changes each demo in a copy of the repo and requires its test to fail; for a demo with tested output, the test must also run the cell; `tests/test_demo_faults.py` plants faults that must be refused. This stops mistakes, not a test written to deceive.
- The README names no course platform, because the courses run on more than one. A test checks every file for platform names.
- `.pmat.yaml`: `pmat comply check` skips CB-1204 (a Rust build script) and CB-1701 (`cargo deny`), because the repo has no Rust. Nothing checks the Python dependencies for security holes or licences automatically. CB-1308 stays on and asks for L3, falsification tests.
- Course 1: the run guide says that the markdown cell of lesson 2.1.4 has not been run on Databricks yet, and the test checks that it sits right after the Python cell.
- `AGENTS.md` is a copy of `CLAUDE.md`, so every coding agent reads the same rules. A test keeps the two files equal.
- Course 1: lesson 2.1.4 has a markdown cell, a heading and a sentence, next to its SQL and Python cells.
- Data Engineer Associate: the run guide says what to hide on every job page, and the tests read the sales cell, every `%sql` table name and every filter and mask in the notebook. The README lists the certification demos.
- Course 5: DuckDB runs the two recursive Elo queries (1.2.4 and 1.3.2) inside the notebook and saves the ratings as Databricks tables. Databricks itself had not finished one season after 8 minutes 40 seconds.
- Fix: the install line of lesson 3.1.3 in the Course 5 notebook sits in a Python cell; Databricks read it as SQL and stopped. The run guides of courses 1 to 5 now carry the results from Databricks Free Edition.
- Generative AI Engineer Associate: demos for document extraction, chunks, comparing two models, a traced agent, a packaged model, vector search, `ai_query`, memory, an MCP tool, prompt versions, masking, judges and a live endpoint, in `notebooks/course11_genai_associate.py`, with the output from Databricks Free Edition.
- Machine Learning Associate: demos for summary statistics, a Spark ML pipeline, tuning with Optuna, MLflow runs, the model registry, the feature store and model serving, in `notebooks/course10_ml_associate.py`, with the output from Databricks Free Edition.
- Scaffold, ODbL fixture, Elo and MVP in Python and SQL with a parity test, five course notebooks, CI gate.
- Fix: `sql/elo_dbx.sql` and the Course 5 `elo_sides` view replay a date on which a team plays twice one match per step in `match_api_id` order, as `elo.py` does (`tests/test_same_day.py`).
- Course 1 uses the new lesson numbers and is a native Databricks notebook (`%sql` cells and `spark.table`, nothing to install). `dbx-ds notebook` runs it on local data; expected output is in `expected/`, the run guide in `docs/course1/`.
- `dbx-ds sim-data` writes the seeded numbers behind a simulation as JSON, the same bytes on every run. First two: a simulated season (course 2, 2.2.5) and Elo paths of one league season (course 4, 1.1.2), in `sims/`.
- Data Engineer Associate: ingestion demos (COPY INTO, a REST source, nested JSON) and transformation demos (cleaning, reshaping, deduplication, aggregates, constraints), and job, Git and access-control demos, in `notebooks/course9_data_engineer.py`. 1.2.7 and the transformation lessons except 2.3.8 have expected output from a local Apache Spark; the others have none. Run guide in `docs/course9/`.
- Course 5: the SQL notebook holds the demo lessons only and builds plain tables, so the Elo recursion runs twice and not once per query. The MVP is ranked over all leagues, as in Course 4. `sql/mvp.sql` casts to STRING, which Spark accepts. Scores round halves up in both courses. The deeper queries stay in `sql/demo_elo.sql` and `sql/demo_mvp.sql`. Run guide in `docs/course5/`.
- Course 4: one cell for each demo lesson, with the MVP ranked over all leagues together (`dbx_ds.allleague`); it was one league at a time. New: a two-team example (1.1.5), a shuffle check (1.2.2), clubs of the top players (2.2.3), reasons for each name (2.3.5), and `dbx-ds parity`. Run guide in `docs/course4/`.
- Course 3: one cell for each demo lesson. New: a constant-guess baseline (2.1.4), a yes/no model with its S curve (2.3.2), goals by venue (1.3.3), counted blanks (3.1.3), and a dated change log and plan. Run guide in `docs/course3/`.
- Course 2: one cell for each demo lesson. New: a worked mean and median (1.1.3), variance by hand (1.1.4), a histogram at three widths (1.2.2), a units check (1.2.5) and box plots by league (1.3.4). Run guide in `docs/course2/`.
- Fix: the recursive Elo SQL runs on Spark. Spark refuses window functions over a recursive table and stops at 100 steps; each step now joins the ratings to themselves and the query sets `MAX RECURSION LEVEL`. The ratings are unchanged.
- Fix: `elo_state` ends in `LIMIT ALL`, because several parameter pairs pass Spark's limit of 1,000,000 rows for a recursion; the views cast to `STRING`, as Spark refuses `VARCHAR` without a length.
- Chart cells (matplotlib, deterministic SVG, `dbx_ds.charts`) for c2 2.1.2, 2.2.4, 2.3.2 and c3 1.3.4, 2.3.4.
- Courses 4 and 5: all-league current Elo table in Python (`course4.current_top`) and SQL (`demo_elo.sql` 3.1.1), full-data test pinning SL Benfica 1868.8 at #1 in both, and report parity (MVP and shortlist) between the two languages.
- `make data` loads each table in one bulk read (seconds, not minutes); the exported tables are unchanged.
- Fix: the standalone-statement test no longer fails when a sum lands on -0.0 instead of 0.0.
