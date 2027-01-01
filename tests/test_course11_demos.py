"""Generative AI demos: every lesson has its cells, a check and a reset, and the texts it promises."""

import ast
import builtins
import re
from pathlib import Path
from typing import Any

import pytest

from dbx_ds import nbcells
from tests.test_course10_demos import _names

REPO = Path(__file__).parent.parent
NOTEBOOK = REPO / "notebooks" / "course11_genai_associate.py"
GUIDE = REPO / "docs" / "course11" / "RUN-ON-DATABRICKS.md"
DEMOS = ["1.2.1", "1.2.4", "2.3.9", "2.3.10"]
CELLS = nbcells.parse(NOTEBOOK.read_text())
SHOWN = nbcells.sections((REPO / "expected" / "course11_databricks.txt").read_text())
NEEDS = {"1.2.4": ["1.2.1"], "2.3.9": ["Setup for 2.3"], "2.3.10": ["Setup for 2.3"]}  # as the guide says


def source(lesson: str) -> str:
    return "\n".join(cell.source for cell in CELLS if cell.lesson == lesson)


def starting(text: str) -> str:
    (cell,) = [cell.source for cell in CELLS if cell.source.lstrip().startswith(f"# {text}")]
    return cell


def guide() -> dict[str, str]:
    parts = re.split(r"^### (\S+) .*$", GUIDE.read_text(), flags=re.M)[1:]
    return dict(zip(parts[::2], parts[1::2], strict=True))


@pytest.fixture(scope="module")
def shop() -> dict[str, Any]:
    """The five texts and the agent's tool, taken from the notebook."""
    names: dict[str, Any] = {}
    for text, wanted in (("Setup 1", {"TEXTS"}), ("Setup for 2.3", {"STOP", "find_text", "QUESTIONS"})):
        for node in ast.parse(starting(text)).body:
            made = {node.name} if isinstance(node, ast.FunctionDef) else _names(ast.unparse(node), ast.Store)
            if made & wanted:
                if isinstance(node, ast.FunctionDef):
                    node.decorator_list = []
                exec(ast.unparse(node), names)  # noqa: S102
    return names


def test_every_lesson_has_cells_output_and_a_guide_entry_in_the_same_order() -> None:
    assert list(dict.fromkeys(cell.lesson for cell in CELLS if cell.lesson)) == DEMOS
    assert list(SHOWN) == list(guide()) == DEMOS
    for lesson, body in guide().items():
        assert "**Check:**" in body and "**Reset:**" in body, lesson


def test_every_name_comes_from_setup_1_the_lesson_or_what_the_guide_says_to_run_first() -> None:
    """No test runs these cells, so a misspelt name must be found here."""
    known = {"spark", "display", "dbutils", *dir(builtins)} | _names(starting("Setup 1"), ast.Store)
    for lesson in DEMOS:
        made = known | _names(source(lesson), ast.Store)
        for first in NEEDS.get(lesson, []):
            assert f"Run {first} first" in guide()[lesson] or f'Run the cell "{first}' in guide()[lesson], (
                lesson,
                first,
            )
            made |= _names(source(first) or starting(first), ast.Store)
        assert _names(source(lesson), ast.Load) <= made, (lesson, _names(source(lesson), ast.Load) - made)
    for cell in CELLS:
        if cell.kind == "python" and not cell.lesson:
            assert _names(cell.source, ast.Load) <= known | _names(cell.source, ast.Store), cell.source


def test_only_the_demo_schema_is_used_and_dropped() -> None:
    text = "\n".join(cell.source for cell in CELLS)
    assert set(re.findall(r"\bworkspace[./](\w+)", text)) == {"genai_exam_demo"}
    assert re.findall(r"DROP \w+ (?:IF EXISTS )?([^\s\"]+)", text) == ["{SCHEMA}"]


def test_no_cell_shows_who_runs_it() -> None:
    text = NOTEBOOK.read_text()
    assert not re.search(r"current_user|/Users/", text)
    assert set(re.findall(r"@([\w.]+\.com)", text)) <= {"example.com"}


def test_the_extracted_texts_are_the_five_the_setup_wrote(shop: dict[str, Any]) -> None:
    assert SHOWN["1.2.1"].replace("\n\n", "\n").splitlines() == shop["TEXTS"]
    table = [re.split(r"\s{2,}", line) for line in SHOWN["1.2.4"].splitlines()[2:]]
    sources = ["policy.pdf"] * 3 + ["help.html"] * 2
    assert table == [[str(i), s, t] for i, (s, t) in enumerate(zip(sources, shop["TEXTS"], strict=True), start=1)]


def test_the_tool_finds_the_text_that_holds_the_right_answer(shop: dict[str, Any]) -> None:
    for asked in shop["QUESTIONS"]:
        (fact,) = asked["expectations"]["expected_facts"]
        assert fact in shop["find_text"](asked["inputs"]["question"])


def test_the_guide_names_the_model_scores_that_were_shown() -> None:
    llama, gemma = SHOWN["2.3.9"].splitlines()
    assert "'correctness/mean': 1.0" in llama and "'correctness/mean': 1.0" in gemma
    assert "'words/mean': 4.67" in llama and "'words/mean': 5.33" in gemma
    assert "Llama used 4.67 words on average and Gemma 5.33" in guide()["2.3.9"]
    assert "30 days" in SHOWN["2.3.10"] and "says 30 days" in guide()["2.3.10"]
