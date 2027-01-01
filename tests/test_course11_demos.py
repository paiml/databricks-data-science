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
DEMOS = ["1.2.1", "1.2.4", "2.3.9", "2.3.10", "3.4.3", "3.4.4", "3.4.6", "3.4.7", "3.4.8"]
DEMOS += ["3.5.1", "4.6.1", "4.6.4"]
CELLS = nbcells.parse(NOTEBOOK.read_text())
SHOWN = nbcells.sections((REPO / "expected" / "course11_databricks.txt").read_text())
NEEDS = {  # lesson: what must run before it, as the guide says
    "1.2.4": ["1.2.1"],
    "2.3.9": ["Setup for 2.3"],
    "2.3.10": ["Setup for 2.3"],
    "3.4.4": ["1.2.1", "1.2.4", "Setup for 3.4.4"],
    "3.4.6": ["1.2.1", "1.2.4"],
    "3.4.7": ["3.4.4"],
    "3.4.8": ["Setup for 2.3", "3.4.4"],
    "4.6.1": ["Setup for 2.3"],
    "4.6.4": ["3.4.3", "Setup for 4.6.4"],
}


def source(lesson: str) -> str:
    return "\n".join(cell.source for cell in CELLS if cell.lesson == lesson and cell.kind == "python")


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
        said = re.split(r"\.\s", guide()[lesson].partition("**Check:**")[0].replace("\n", " "))
        orders = [text for text in said if text.strip().startswith("Run ") or " needs " in text]
        for first in NEEDS.get(lesson, []):
            assert any(first in text for text in orders), (lesson, first)
            old, body = lesson in ("1.2.4", "2.3.9", "2.3.10"), guide()[lesson]
            assert not old or f"Run {first} first" in body or f'Run the cell "{first}' in body, (lesson, first)
            made |= _names(source(first) or starting(first), ast.Store)
        assert _names(source(lesson), ast.Load) <= made, (lesson, _names(source(lesson), ast.Load) - made)
    for cell in CELLS:
        if cell.kind == "python" and not cell.lesson:
            assert _names(cell.source, ast.Load) <= known | _names(cell.source, ast.Store), cell.source


def test_only_the_demo_schema_is_used_and_dropped() -> None:
    text = "\n".join(cell.source for cell in CELLS)
    assert set(re.findall(r"\bworkspace[./](\w+)", text)) == {"genai_exam_demo"}
    assert '\nSCHEMA = "workspace.genai_exam_demo"\n' in text
    assert re.findall(r"DROP \w+ (?:IF EXISTS )?([^\s\"]+)", text) == ["{SCHEMA}"]


def test_no_cell_shows_who_runs_it() -> None:
    text = NOTEBOOK.read_text()
    assert not re.search(r"current_user|/Users/", text)
    assert set(re.findall(r"@([\w.]+\.com)", text)) <= {"example.com"}
    assert set(re.findall(r"\w@([\w-]+(?:\.[\w-]+)+)", text)) <= {"example.com"}
    assert not re.search(r"cloud\.databricks|https?://", text)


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


def test_the_index_follows_the_table_and_the_search_finds_the_right_text(shop: dict[str, Any]) -> None:
    first, second = SHOWN["3.4.4"].splitlines()[2:]
    assert first.startswith(f"1 {shop['TEXTS'][0]}") and float(first.split()[-1]) > float(second.split()[-1])
    question = {"can", "i", "send", "a", "product", "back"}
    assert not question & set(shop["TEXTS"][0].lower().strip(".").split())  # found by meaning, not by a shared word
    assert 'query_text="Can I send a product back?"' in source("3.4.4")
    assert SHOWN["3.4.8"].endswith("5 rows before, 6 rows in the index now")
    assert "VALUES ({before + 1}, " in source("3.4.8")  # a second run needs a new id
    assert 'option("delta.enableChangeDataFeed", "true")' in source("1.2.4")  # the index needs it


def test_memory_returns_only_what_that_customer_said() -> None:
    text = source("3.4.7")
    assert (
        "WHERE customer = :customer ORDER BY at" in text and "VALUES (:customer, :said" in text
    )  # never pasted into the SQL
    assert SHOWN["3.4.7"].splitlines()[0] == "['My order is a blue lamp.']"


def test_the_checks_of_the_tool_pass_and_a_prompt_is_checked_before_it_is_promoted(shop: dict[str, Any]) -> None:
    cells = [cell.source for cell in CELLS if cell.lesson == "3.4.8"]
    assert cells[0].count("assert find_text(") == 2
    exec(cells[0], dict(shop))  # noqa: S102
    assert cells[1].index("assert TEXTS[0] in filled") < cells[1].index("set_prompt_alias(")


def test_every_cell_asks_the_same_model() -> None:
    (sql,) = [cell.source for cell in CELLS if cell.kind == "sql"]
    (model,) = re.findall(r'^LLM = "(.+)"$', starting("Setup 1"), re.M)
    assert re.findall(r"ai_query\('([^']+)'", sql) == [model] and "change the name in the SQL cell" in guide()["3.4.6"]
    assert "FROM workspace.genai_exam_demo.chunks ORDER BY id" in sql


def test_the_mask_prints_what_the_expected_file_shows(capsys: pytest.CaptureFixture[str]) -> None:
    exec(source("3.5.1"), {})  # noqa: S102
    assert capsys.readouterr().out.strip() == SHOWN["3.5.1"]
    assert (SHOWN["3.5.1"].count("True |"), SHOWN["3.5.1"].count("False |")) == (5, 1)
    assert "Five of six" in guide()["3.5.1"]


def test_four_judges_give_four_scores() -> None:
    names = ["correctness/mean", "relevance_to_query/mean", "safety/mean", "short_answer/mean"]
    assert SHOWN["4.6.1"].splitlines() == [f"{name} 1.0" for name in names] and "all 1.0" in guide()["4.6.1"]
    assert "len(outputs.split()) < 25" in source("4.6.1")
    assert "scorers=[RelevanceToQuery(), Safety(), Correctness(), short_answer]" in source("4.6.1")


def test_the_endpoint_serves_the_newest_version() -> None:
    setup = starting("Setup for 4.6.4")
    assert '"name": ENDPOINT' in setup and '"entity_version": str(newest)' in setup and "newest = max(int(" in setup
    assert "30 days" in SHOWN["4.6.4"] and "30 days" in guide()["4.6.4"]


def test_the_endpoint_is_made_once_and_the_last_cell_deletes_it() -> None:
    assert sum('client("databricks").create_endpoint(' in cell.source for cell in CELLS) == 1
    last = CELLS[-1].source
    assert last.startswith("# Reset for 4.6.4") and "delete_endpoint(ENDPOINT)" in last
    assert "hide it in a recording" in guide()["4.6.4"] and "for _ in range(5)" in source("4.6.4")


def test_two_models_are_compared_and_every_step_of_the_agent_is_traced() -> None:
    assert "for name in (LLM, OTHER_LLM):" in source("2.3.9") and "run_name=name" in source("2.3.9")
    agent = starting("Setup for 2.3")
    assert '@mlflow.trace(span_type="TOOL")\ndef find_text' in agent
    assert '@mlflow.trace(span_type="AGENT")\ndef shop_agent' in agent and "mlflow.openai.autolog()" in agent
