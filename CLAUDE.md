# databricks-data-science

Demo repo for the Data Science on Databricks specialization (5 courses). One dataset, the European Soccer Database
(ODbL 1.0); one through-line: MVP and MVP-adjacent players plus an Elo team ranking.

- Python lives only in `src/dbx_ds`, `tests`, `notebooks`. Typed, ruff-clean, 100% line and branch coverage.
- Rust lives only in `crates/`, with its own tests, 100% line coverage and a CI job. `make gate` leaves it out and says so: after a change in `crates/`, in `contracts/valencia-big-o-v1.yaml` or in `expected/course4_1.3.6.txt`, run `make gate-rust`, which needs cargo.
- `sql/elo.sql` and `sql/mvp.sql` must equal the Python (tests/test_parity.py). Change one, change both.
- `make gate` before every push. Main is protected; work on a branch and open a PR.
- Never commit `data/raw` or `data/parquet` (full database). The fixture in `data/fixture` is the only data committed.
- Contract-first: the contracts are the tests and the SQL/Python parity. Write the failing test (tests/) before the code (src/dbx_ds, sql/); a change with no contract (test) does not merge. Contracts: tests/test_parity.py (SQL equals Python), the 100% coverage gate, and the fixture in `data/fixture`.
- A new or changed demo also changes its entry in `contracts/demos/`: cell or guide section, tests, kind of evidence (`contracts/demo-evidence-v1.yaml`). Call output tested only when a test runs the cell and compares what it shows; the checks stop mistakes, not a test written to deceive. Then run `pv extract contracts` and `make contracts`.
