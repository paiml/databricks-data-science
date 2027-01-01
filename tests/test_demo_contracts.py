"""The contracts list every lesson demo once, and the cell, section, tests and output of each are really there.

The demos come from the course tests and from the run guides. `pv lint contracts --gate shapes` checks the form of each
entry; it cannot see the repo, so this file checks that the evidence exists and is of the kind it says.
"""

import ast
import json
import re
from collections import Counter
from functools import cache
from typing import Any

import pytest

from dbx_ds import nbcells
from tests import (
    test_course1,
    test_course2_demos,
    test_course3_demos,
    test_course4_demos,
    test_course5_demos,
    test_course9_demos,
    test_course10_demos,
    test_course11_demos,
)
from tests.conftest import REPO

DEMOS = {
    1: test_course1.DEMOS,
    2: test_course2_demos.DEMOS,
    3: test_course3_demos.DEMOS,
    4: [*test_course4_demos.CELLS, *test_course4_demos.COMMANDS],
    5: test_course5_demos.DEMOS,
    9: test_course9_demos.DEMOS,
    10: test_course10_demos.DEMOS,
    11: test_course11_demos.DEMOS,
}
KINDS = ("output_tested", "command_tested", "local_spark_run", "hand_run", "page_steps")
CONTRACTS = REPO / "contracts"
FULL_TEST = "test_output_on_the_full_database_is_the_committed_output"


def guide(course: int) -> dict[str, str]:
    text = (REPO / f"docs/course{course}/RUN-ON-DATABRICKS.md").read_text()
    parts = re.split(r"^### (\d+\.\d+\.\d+) .*$", text, flags=re.M)[1:]
    return dict(zip(parts[::2], parts[1::2], strict=True))


def listed(course: int) -> dict[str, Any]:
    made: dict[str, Any] = json.loads((CONTRACTS / f"demos/course{course}.json").read_text())
    return made


@cache
def places(name: str) -> set[str]:
    """The lessons that a notebook has a code cell for, or that an expected file or a run guide has a section for."""
    path = REPO / name
    if not path.is_file():
        return set()
    text = path.read_text()
    if name.startswith("notebooks/"):
        return {c.lesson for c in nbcells.parse(text) if c.kind in ("sql", "python") and c.lesson}
    return set(re.findall(r"^(?:==|###) (\d+\.\d+\.\d+)\b", text, flags=re.M))


@cache
def functions(name: str) -> dict[str, str]:
    """Each function of a test file, decorators included."""
    path = REPO / name
    nodes = ast.parse(path.read_text()).body if path.is_file() else []
    return {n.name: ast.unparse(n) for n in nodes if isinstance(n, ast.FunctionDef)}


def reach(test: str) -> str:
    """The text of a test and of the helpers and fixtures it names in its file; empty when there is no such test."""
    name, _, function = test.partition("::")
    found = functions(name)
    if not function.startswith("test_") or function not in found:
        return ""
    own = found[function]
    return "\n".join([own, *(text for other, text in found.items() if re.search(rf"\b{other}\b", own))])


def runs(text: str, lesson: str) -> str:
    """The kind of evidence a test gives for a lesson: it runs the cells, a command, real Spark, or nothing."""
    if "spark_nb.run(" in text:
        return "local_spark_run"
    if "nbcells.run(" in text or f"exec(source('{lesson}')" in text:
        return "output_tested"
    return "command_tested" if "subprocess.run(" in text and "COMMANDS[lesson]" in text else ""


def lesson_problems(course: int, lessons: list[str]) -> list[str]:
    found = [f"{lesson}: missing" for lesson in DEMOS[course] if lesson not in lessons]
    found += [f"{lesson}: not a demo" for lesson in lessons if lesson not in DEMOS[course]]
    return found + [f"{lesson}: listed {n} times" for lesson, n in Counter(lessons).items() if n > 1]


def place_problems(course: int, demo: dict[str, Any]) -> list[str]:
    lesson, found = demo["lesson"], []
    (notebook,) = (str(p.relative_to(REPO)) for p in (REPO / "notebooks").glob(f"course{course}_*"))
    file = notebook if "cell" in demo else f"docs/course{course}/RUN-ON-DATABRICKS.md"
    if demo.get("cell", demo.get("section")) != f"{file}#{lesson}" or lesson not in places(file):
        found.append(f"{lesson}: no such cell or section")
    if "cell" not in demo and lesson in places(notebook):
        found.append(f"{lesson}: has a cell that the contract does not name")
    if not output_exists(demo):
        found.append(f"{lesson}: no such output")
    return found


def output_exists(demo: dict[str, Any]) -> bool:
    """A page demo has none to name. `file#lesson` is a section of the file; a command has a file of its own."""
    if "output" not in demo:
        return True
    name, _, part = demo["output"].partition("#")
    return (part == demo["lesson"] and part in places(name)) if part else (REPO / name).is_file()


def evidence_problems(kind: str, demo: dict[str, Any]) -> list[str]:
    lesson, texts = demo["lesson"], {test: reach(test) for test in demo["tests"]}
    found = [f"{lesson}: no test {test}" for test, text in texts.items() if not text]
    if kind != "local_spark_run" and any("skipif" in text for text in texts.values()):
        found.append(f"{lesson}: a test that can be skipped is not evidence")
    wanted = {kind} if kind in KINDS[:3] else set()
    if {runs(text, lesson) for text in texts.values()} - {""} != wanted:
        found.append(f"{lesson}: the tests do not give {kind}")
    return found


def problems(course: int, entry: dict[str, Any]) -> list[str]:
    """What is wrong with the list of one course."""
    demos = [(kind, demo) for kind in KINDS for demo in entry.get(kind, [])]
    found = lesson_problems(course, [demo["lesson"] for _, demo in demos])
    for kind, demo in demos:
        found += place_problems(course, demo) + evidence_problems(kind, demo)
    return found


@pytest.mark.parametrize("course", DEMOS)
def test_every_demo_is_in_the_contract_once_with_evidence_that_exists(course: int) -> None:
    entry = listed(course)
    assert entry["course"] == course
    assert set(entry) <= {"course", *KINDS}
    assert problems(course, entry) == []


@pytest.mark.parametrize("course", DEMOS)
def test_the_run_guide_has_the_same_demos(course: int) -> None:
    assert sorted(guide(course)) == sorted(DEMOS[course])


def test_every_course_with_a_run_guide_has_a_contract() -> None:
    guides = {path.parent.name for path in (REPO / "docs").glob("course*/RUN-ON-DATABRICKS.md")}
    assert guides == {f"course{course}" for course in DEMOS}
    assert {path.stem for path in (CONTRACTS / "demos").iterdir()} == guides


@pytest.mark.parametrize("course", DEMOS)
def test_the_contract_names_its_list_and_gives_its_counts(course: int) -> None:
    text = (CONTRACTS / f"course{course}-demos-v1.yaml").read_text()
    assert f"ref: contracts/demos/course{course}.json}}" in text
    (told,) = re.findall(r'^  description: "(.+)"$', text, re.M)
    sizes = [len(demos) for kind, demos in listed(course).items() if kind in KINDS]
    assert re.findall(r"(?:^|; |: )(\d+) ", told) == [str(n) for n in (sum(sizes), *sizes)]


def test_every_falsification_test_of_every_contract_exists() -> None:
    for path in CONTRACTS.glob("*-v1.yaml"):
        named = re.findall(r'^ +test: "pytest (\S+?)(?:\[\w+\])?"$', path.read_text(), re.M)
        assert named and all(map(reach, named)), path.name


PLANTED: dict[str, tuple[str, dict[str, Any]]] = {  # what to change in the first demo of a kind
    "other lesson": ("output_tested", {"lesson": "9.9.9"}),
    "test": ("output_tested", {"tests": ["tests/test_course1.py::test_that_is_not_there"]}),
    "helper": ("output_tested", {"tests": ["tests/test_course1.py::_run"]}),
    "cell": ("output_tested", {"cell": "notebooks/course1_databricks_from_zero.py#2.1.4"}),
    "section": ("page_steps", {"section": "docs/course1/RUN-ON-DATABRICKS.md#9.9.9"}),
    "output": ("output_tested", {"output": "expected/course1_fixture.txt#2.1.2"}),
    "skipped": ("output_tested", {"tests": [f"tests/test_course1.py::{FULL_TEST}"]}),
    "overstated": (
        "output_tested",
        {"tests": ["tests/test_course1.py::test_guide_covers_every_demo_and_says_where_it_ran"]},
    ),
    "hidden cell": ("page_steps", {"lesson": "2.1.3"}),
}


def _planted(change: str) -> list[str]:
    """Course 1 with one thing wrong."""
    entry = listed(1)
    if change == "missing":
        del entry["output_tested"][0]
    elif change == "twice":
        entry["page_steps"].append(entry["page_steps"][0])
    else:
        kind, wrong = PLANTED[change]
        entry[kind][0].update(wrong)
    return problems(1, entry)


def test_a_hand_run_demo_cannot_be_called_tested() -> None:
    for course in (9, 10, 11):
        entry = listed(course)
        moved = [demo["lesson"] for demo in entry.pop("hand_run")]
        entry["output_tested"] = [*entry.get("output_tested", []), *listed(course)["hand_run"]]
        assert problems(course, entry) == [f"{lesson}: the tests do not give output_tested" for lesson in moved]


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ("missing", ["2.1.3: missing"]),
        ("twice", ["2.1.2: listed 2 times"]),
        ("other lesson", ["2.1.3: missing", "9.9.9: not a demo", "9.9.9: no such cell or section"]),
        ("test", ["2.1.3: no test tests/test_course1.py::test_that_is_not_there"]),
        ("helper", ["2.1.3: no test tests/test_course1.py::_run"]),
        ("cell", ["2.1.3: no such cell or section"]),
        ("section", ["2.1.2: no such cell or section"]),
        ("output", ["2.1.3: no such output"]),
        ("skipped", ["2.1.3: a test that can be skipped is not evidence"]),
        ("overstated", ["2.1.3: the tests do not give output_tested"]),
        ("hidden cell", ["2.1.3: has a cell that the contract does not name"]),
    ],
)
def test_a_planted_mistake_is_found(change: str, said: list[str]) -> None:
    assert set(said) <= set(_planted(change))
