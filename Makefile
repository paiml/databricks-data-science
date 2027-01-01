# Makefile for databricks-data-science
.PHONY: all install data fixture lint format typecheck test coverage gate clean help contracts video-gate-selftest json-check comply test-ci-checks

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
# the third, `test-ci-checks`, it starts without make. None of them is in `make gate`, which needs no pv, node or pmat.
# Every tracked JSON file is one strict JSON document. Needs node.
json-check:
	sh scripts/json_check.sh

# Needs pmat and a signed-in gh: CB-2100 reads on GitHub which checks are required.
comply:
	pmat comply check

# Plants faults in a copy of the repo; json-check, contracts and comply must refuse them. Needs node, pv and pmat.
test-ci-checks:
	sh scripts/test_ci_checks.sh

gate: lint typecheck coverage video-gate-selftest

clean:
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache build dist *.egg-info
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +

help:
	@echo "install data fixture lint format typecheck test coverage gate clean"
