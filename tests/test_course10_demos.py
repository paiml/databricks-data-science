"""Machine Learning demos: every lesson has its cells, a check and a reset, and the numbers it promises."""

import ast
import builtins
import re
import statistics
from pathlib import Path
from typing import Any

import pytest

from dbx_ds import nbcells

REPO = Path(__file__).parent.parent
NOTEBOOK = REPO / "notebooks" / "course10_ml_associate.py"
GUIDE = REPO / "docs" / "course10" / "RUN-ON-DATABRICKS.md"
DEMOS = ["1.1.1", "2.2.2", "2.5.2", "3.2.2", "3.2.3", "3.2.4", "3.3.1"]
DEMOS += ["3.4.2", "3.4.3", "3.4.4", "4.2.1", "4.3.1"]
PAGE_ONLY = {"3.2.4"}  # clicks in the MLflow pages, no cell
IN_CELLS = [lesson for lesson in DEMOS if lesson not in PAGE_ONLY]
FIRST = {  # lesson: what must run before it, as the guide says
    "3.4.2": ["Setup for 3.4"],
    "3.4.3": ["Setup for 3.4", "3.4.2"],
    "3.4.4": ["Setup for 3.4", "3.4.2", "3.4.3"],
    "4.2.1": ["3.3.1", "Setup for 4.2.1"],
    "4.3.1": ["Setup for 4.2.1"],
}
CELLS = nbcells.parse(NOTEBOOK.read_text())
SHOWN = nbcells.sections((REPO / "expected" / "course10_databricks.txt").read_text())


def source(lesson: str) -> str:
    return "\n".join(cell.source for cell in CELLS if cell.lesson == lesson)


def guide() -> dict[str, str]:
    parts = re.split(r"^### (\S+) .*$", GUIDE.read_text(), flags=re.M)[1:]
    return dict(zip(parts[::2], parts[1::2], strict=True))


@pytest.fixture(scope="module")
def people() -> list[tuple[Any, ...]]:
    """The customers, made by the notebook's own function."""
    (setup,) = [cell.source for cell in CELLS if "def customers" in cell.source]
    (function,) = [n for n in ast.parse(setup).body if isinstance(n, ast.FunctionDef)]
    names: dict[str, Any] = {}
    exec("import random\n" + ast.unparse(function), names)  # noqa: S102
    rows: list[tuple[Any, ...]] = names["customers"]()
    return rows


def test_every_lesson_has_cells_output_and_a_guide_entry_in_the_same_order() -> None:
    assert list(dict.fromkeys(cell.lesson for cell in CELLS if cell.lesson)) == IN_CELLS
    assert list(SHOWN) == ["setup", *IN_CELLS]
    assert list(guide()) == DEMOS
    for lesson, body in guide().items():
        assert "**Check:**" in body and "**Reset:**" in body, lesson


def test_python_cells_parse() -> None:
    code = [cell for cell in CELLS if cell.kind == "python"]
    assert len(code) > len(DEMOS)
    for cell in code:
        ast.parse(cell.source)


def test_only_the_demo_schema_is_used_and_dropped() -> None:
    text = "\n".join(cell.source for cell in CELLS)
    assert '\nSCHEMA = "workspace.ml_exam_demo"\n' in text and '\nFEATURES = f"{SCHEMA}.customer_features"\n' in text
    assert set(re.findall(r"\bworkspace\.(\w+)", text)) == {"ml_exam_demo"}
    assert re.findall(r"DROP \w+ (?:IF EXISTS )?([^\s\"]+)", text) == ["{SCHEMA}", "{FEATURES}"]


def test_no_cell_shows_who_runs_it() -> None:
    assert not re.search(r"current_user|/Users/|@\w+\.\w+", NOTEBOOK.read_text())


def test_the_summary_follows_from_the_data(people: list[tuple[Any, ...]]) -> None:
    assert SHOWN["setup"] == f"{len(people)} customers, {sum(row[4] for row in people)} left"
    full, short = SHOWN["1.1.1"].split("\n\n")
    table = {line.split()[0]: line.split()[1:] for line in full.splitlines()}
    assert (table["min"][3], table["max"][3]) == ("basic", "plus") == tuple(sorted({row[3] for row in people}))
    for column in (0, 1, 2, 4):
        place = column
        values = [row[column] for row in people]
        assert float(table["mean"][place]) == pytest.approx(statistics.fmean(values))
        assert float(table["stddev"][place]) == pytest.approx(statistics.stdev(values))
        assert (float(table["min"][place]), float(table["max"][place])) == (min(values), max(values))
        assert [float(table[part][place]) for part in ("25%", "50%", "75%")] == [
            sorted(values)[i] for i in (99, 199, 299)
        ]
    for line in short.splitlines()[2:]:
        name, *numbers = line.split()
        assert numbers == table[name][1:3]


def test_the_study_tells_optuna_every_trial() -> None:
    text = source("2.5.2")
    assert "for _ in range(3)" in text and "for _ in range(4)" in text
    assert "study.tell(row.trial, row.accuracy)" in text and "n_startup_trials=4" in text
    assert SHOWN["2.5.2"].startswith("12 trials")


def test_each_trial_gets_a_spark_task_of_its_own() -> None:
    """`repartition(4)` can put three of four rows in one task; a range on the trial number cannot."""
    text = source("2.5.2")
    assert '.repartitionByRange(4, "trial")' in text and ".repartition(" not in text
    assert SHOWN["2.5.2"].endswith("Spark tasks in each round: [4, 4, 4]")


def test_the_pipeline_learns_on_300_customers_and_is_judged_on_the_other_100() -> None:
    text = source("2.2.2")
    assert 'pipeline.fit(people.where("id < 300"))' in text
    assert 'fitted.transform(people.where("id >= 300")).where("prediction = churned")' in text


def test_every_name_comes_from_setup_1_the_lesson_or_what_runs_before_it() -> None:
    """No test runs these cells, so a misspelt name must be found here."""
    (setup,) = [cell.source for cell in CELLS if cell.source.startswith("# Setup 1")]
    known = {"spark", "display", "dbutils", *dir(builtins)} | _names(setup, ast.Store)
    for lesson in dict.fromkeys(cell.lesson for cell in CELLS if cell.lesson):
        made = known | _names(source(lesson), ast.Store)
        for first in FIRST.get(lesson, []):
            assert first in guide()[lesson].partition("**Check:**")[0], lesson
            made |= _names(
                "\n".join(c.source for c in CELLS if c.lesson == first or c.source.startswith(f"# {first}")), ast.Store
            )
        assert _names(source(lesson), ast.Load) <= made, (lesson, _names(source(lesson), ast.Load) - made)
    for cell in CELLS:
        if cell.kind == "python" and not cell.lesson:
            assert _names(cell.source, ast.Load) <= known | _names(cell.source, ast.Store), cell.source


def _names(text: str, kind: type) -> set[str]:
    nodes = list(ast.walk(ast.parse(text)))
    found = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, kind)}
    if kind is ast.Store:
        found |= {
            (a.asname or a.name).split(".")[0]
            for n in nodes
            if isinstance(n, ast.Import | ast.ImportFrom)
            for a in n.names
        }
        found |= {n.name for n in nodes if isinstance(n, ast.FunctionDef | ast.ClassDef)}
        found |= {n.arg for n in nodes if isinstance(n, ast.arg)}
    return found


@pytest.mark.parametrize(
    ("lesson", "said", "shown"),
    [
        ("1.1.1", "mean 28.43 months and 48.14 spend", "mean     28.43   48.14"),
        ("setup", "124 of 400 left (mean 0.31)", "400 customers, 124 left"),
        ("2.2.2", "78 of 100 right", "78 of 100 right"),
        ("2.5.2", "accuracy 0.857", "'max_depth': 3, 'criterion': 'entropy'} 0.857"),
        ("3.2.2", "14 settings, `max_depth` 3", "14 settings, max_depth = 3"),
        ("3.2.3", "tree 0.88, line 0.82", "tree 0.88\nline 0.82"),
        ("3.4.2", "300 rows, then 400 rows", "300 rows\n400 rows"),
        ("3.4.4", "100 scored, 20 expected to leave", "100 scored, 20 expected to leave"),
        ("4.2.1", "READY NOT_UPDATING", "NOT_READY\nREADY NOT_UPDATING"),
        ("4.3.1", "`champion 90` and `challenger 10`", "[1, 0]\nIN_PROGRESS\nchampion 90\nchallenger 10"),
        ("3.3.1", "workspace.ml_exam_demo.churn version 1 READY", "workspace.ml_exam_demo.churn version 1 READY"),
    ],
)
def test_the_guide_promises_what_was_shown(lesson: str, said: str, shown: str) -> None:
    assert said in guide()["1.1.1" if lesson == "setup" else lesson] and shown in SHOWN[lesson]


def test_the_page_demo_shows_the_same_two_accuracies() -> None:
    page = guide()["3.2.4"]
    for line in SHOWN["3.2.3"].splitlines():
        name, accuracy = line.split()
        assert f"{accuracy} for `{name}`" in page


def test_models_learn_on_300_customers_and_are_judged_on_the_other_100() -> None:
    text = source("3.2.2")
    assert "model.fit(X[:300], y[:300])" in text and "model.score(X[300:], y[300:])" in text
    assert "tree.fit" not in source("3.3.1") and ".fit(X[:300], y[:300])" in source("3.3.1")


def test_the_mlflow_cells_do_what_the_guide_says() -> None:
    log, best, register = source("3.2.2"), source("3.2.3"), source("3.3.1")
    assert log.index("mlflow.sklearn.autolog(log_models=False") < log.index("model.fit(") < log.index("disable=True")
    assert 'mlflow.log_metric("test_accuracy"' in log and '"metrics.test_accuracy > 0", max_results=2' in best
    assert 'key=lambda r: -r.data.metrics["test_accuracy"]' in best  # best first
    assert 'registry_uri="databricks-uc"' in register and "signature=infer_signature(" in register
    assert register.index("create_registered_model(MODEL)") < register.index("create_model_version(MODEL")


def test_the_model_never_sees_the_customers_it_scores() -> None:
    assert 'people.where("id < 300")' in source(
        "3.4.3"
    ) and 'people.where("id >= 300").select("id", "spend")' in source("3.4.4")


def test_known_customers_are_updated_and_nine_requests_in_ten_go_to_the_champion() -> None:
    assert 'mode="merge"' in source("3.4.2")
    assert 'routes = [("champion", 90), ("challenger", 10)]' in source("4.3.1")


def test_the_endpoint_is_made_once_and_deleted_at_the_end() -> None:
    (setup,) = [cell.source for cell in CELLS if cell.source.startswith("# Setup for 4.2.1")]
    assert "create_endpoint" not in setup  # safe to run again in a new session
    assert sum("create_endpoint(" in cell.source for cell in CELLS) == 1
    last = CELLS[-1].source
    assert last.startswith("# Reset for 4.2.1 and 4.3.1") and "delete_endpoint(ENDPOINT)" in last


def test_an_answer_that_names_its_maker_is_not_left_on_the_last_line() -> None:
    """A notebook shows the value of a last line. The endpoint's answer holds the email address of its maker."""
    asks = [cell.source for cell in CELLS if re.search(r"serving\.(create|update|get)_endpoint", cell.source)]
    assert len(asks) == 4
    for text in asks:
        last = ast.parse(text).body[-1]
        assert not isinstance(last, ast.Expr) or ast.unparse(last).startswith("print("), text
        assert not re.search(r"print\((made|changed)\)", text), text
