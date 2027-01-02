# Makefile for databricks-data-science
.PHONY: all install data fixture lint format typecheck test coverage gate clean help contracts video-gate-selftest json-check comply test-ci-checks gate-rust browser-rust

PYTHON ?= python3
SRC := src tests notebooks

all: gate

install:
	$(PYTHON) -m pip install -e ".[dev]"

# Download the full database (sha256 pinned, about 300 MB, never committed) and export Parquet.
data:
	$(PYTHON) -c "import sys; from dbx_ds.cli import main; sys.exit(main(['data']))"

# Rebuild the small committed fixture from the downloaded file.
fixture:
	$(PYTHON) -c "import sys; from dbx_ds.cli import main; sys.exit(main(['fixture']))"

lint:
	$(PYTHON) -m ruff check $(SRC)
	$(PYTHON) -m ruff format --check $(SRC)

format:
	$(PYTHON) -m ruff format $(SRC)
	$(PYTHON) -m ruff check $(SRC) --fix

typecheck:
	$(PYTHON) -m mypy src

test:
	$(PYTHON) -m pytest -q

# 100% line and branch coverage or it fails (fail_under = 100 in pyproject.toml).
coverage:
	$(PYTHON) -m pytest -q --cov --cov-report=term-missing

video-gate-selftest:
	bash scripts/video_gate.sh --selftest

# pv ontology over contracts/: sigma and shapes (SHACL) must pass, and the extracted
# graph (contracts.nt, shapes.ttl) must equal the tracked copy. Needs pv >= 0.68.2.
PV ?= pv
contracts:
	bash scripts/contracts_check.sh "$(PV)"

# The CI job `contracts` runs `contracts` and, of the three targets below, `json-check` and `comply`. The script of
# the third, `test-ci-checks`, it starts without make. None of them is in `make gate`, which needs no pv, node, pmat or cargo.
# Every tracked JSON file is one strict JSON document. Needs node.
json-check:
	sh scripts/json_check.sh

# Needs pmat and a signed-in gh: CB-2100 reads on GitHub which checks are required.
comply:
	pmat comply check

# Plants faults in a copy of the repo; json-check, contracts and comply must refuse them. Needs node, pv and pmat.
test-ci-checks:
	sh scripts/test_ci_checks.sh

# No cargo needed: the test that runs the Rust program is left out of `pytest` (marker `rust`), and the last line says so.
gate: lint typecheck coverage video-gate-selftest
	@echo "make gate: the Rust part was NOT checked. To check it, run: make gate-rust (needs cargo)"

# The Rust program in crates/ and the demo that runs it. Needs cargo 1.100.1 with clippy, rustfmt, llvm-tools and the
# target wasm32-unknown-unknown, and cargo-deny and cargo-llvm-cov. Not counted as lines: the browser code, which
# browser-rust runs, and build.rs, which runs before the tests. scripts/test_ci_checks.sh holds a copy of both rules.
# CARGO_INCREMENTAL=1: without it (the Rust action of CI sets 0) the compiler copies small functions into each test
# program, and the report can show the unused original as never run, though a test calls the function.
gate-rust:
	cargo fmt --manifest-path crates/valencia-big-o/Cargo.toml --check
	cargo clippy --locked --manifest-path crates/valencia-big-o/Cargo.toml --all-targets -- -D warnings
	cargo clippy --locked --manifest-path crates/valencia-big-o/Cargo.toml --lib --target wasm32-unknown-unknown -- -D warnings
	cargo deny --manifest-path crates/valencia-big-o/Cargo.toml check
	CARGO_INCREMENTAL=1 cargo llvm-cov --locked --manifest-path crates/valencia-big-o/Cargo.toml --fail-under-lines 100 --ignore-filename-regex '(src/bin/capture|src/browser|build)\.rs$$'
	$(PYTHON) -m pytest -q -m rust

# The page of the Rust program in a real browser. Needs wasm-bindgen 0.2.118 and Chrome (its name or path in CHROME).
browser-rust:
	cargo build --locked --release --lib --target wasm32-unknown-unknown --target-dir crates/valencia-big-o/target --manifest-path crates/valencia-big-o/Cargo.toml
	wasm-bindgen --target web --no-typescript --out-dir crates/valencia-big-o/target/page crates/valencia-big-o/target/wasm32-unknown-unknown/release/valencia_big_o.wasm
	cp crates/valencia-big-o/web/index.html crates/valencia-big-o/target/page/
	PAGE_DIR=$(CURDIR)/crates/valencia-big-o/target/page cargo test --locked --manifest-path crates/valencia-big-o/Cargo.toml --test browser -- --ignored --test-threads 2

clean:
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache build dist *.egg-info
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +

help:
	@echo "install data fixture lint format typecheck test coverage gate gate-rust browser-rust clean"
