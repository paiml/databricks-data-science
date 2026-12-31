"""Data Engineer demos: every lesson has its cells, a check and a reset, and the numbers it promises."""

import ast
import re
import shutil
from pathlib import Path

import pytest

from dbx_ds import nbcells
from tests import spark_nb

REPO = Path(__file__).parent.parent
NOTEBOOK = REPO / "notebooks" / "course9_data_engineer.py"
GUIDE = REPO / "docs" / "course9" / "RUN-ON-DATABRICKS.md"
EXPECTED = REPO / "expected" / "course9_spark.txt"
DEMOS = ["1.2.2", "1.2.5", "1.2.7"]
CELLS = nbcells.parse(NOTEBOOK.read_text())


def source(lesson: str) -> str:
    return "\n".join(cell.source for cell in CELLS if cell.lesson == lesson)


def test_every_lesson_has_cells_in_order_and_python_cells_parse() -> None:
    assert list(dict.fromkeys(cell.lesson for cell in CELLS if cell.lesson)) == DEMOS
    for cell in CELLS:
        if cell.kind == "python":
            ast.parse(cell.source)


def test_the_guide_has_a_check_and_a_reset_for_every_lesson() -> None:
    text = GUIDE.read_text()
    assert "Not run on Databricks yet" in text
    parts = re.split(r"^### (\S+) .*$", text, flags=re.M)[1:]
    assert parts[::2] == DEMOS
    for lesson, body in zip(parts[::2], parts[1::2], strict=True):
        assert "**Check:**" in body and "**Reset:**" in body, lesson


def test_copy_into_runs_the_same_statement_three_times() -> None:
    copies = [cell.source for cell in CELLS if "COPY INTO" in cell.source and cell.kind == "sql"]
    assert len(copies) == 3
    assert len({text.partition("\n")[2] for text in copies}) == 1


def test_only_the_demo_schema_is_dropped() -> None:
    drops = re.findall(r"DROP \w+ (?:IF EXISTS )?(\S+)", NOTEBOOK.read_text())
    assert drops == ["workspace.de_exam_demo"]


def test_setup_names_the_catalog_and_the_guide_names_the_right_cells() -> None:
    text = NOTEBOOK.read_text()
    assert not re.findall(r"(?<!workspace\.)(?<!/workspace/)(?<!`)\bde_exam_demo\b", text)
    code = [cell for cell in CELLS if cell.kind == "python"]
    assert "DROP SCHEMA" in code[0].source and "RAW =" in code[1].source and "def write_orders" in code[1].source
    guide = GUIDE.read_text()
    assert "Run the first code cell" in guide and "Run the second code cell" in guide
    assert "first two cells" not in guide


def test_expected_output_shows_two_orders_as_three_items() -> None:
    shown = nbcells.sections(EXPECTED.read_text())
    assert list(shown) == ["1.2.7"]
    assert re.findall(r"^(\d)\s+(\w+)\s+([A-Z]\d)\s+(\d)$", shown["1.2.7"], re.M) == [
        ("1", "Ada", "A1", "2"),
        ("1", "Ada", "B2", "1"),
        ("2", "Ben", "A1", "5"),
    ]


@pytest.mark.skipif(shutil.which("java") is None, reason="Spark needs Java")
def test_output_on_real_spark_is_the_committed_output(tmp_path: Path) -> None:
    sql = pytest.importorskip("pyspark.sql", reason="pyspark is not installed: run by hand, see docs/course9")
    build = sql.SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false")
    spark = build.config("spark.sql.warehouse.dir", str(tmp_path / "warehouse")).getOrCreate()
    assert spark_nb.run(NOTEBOOK, spark, tmp_path / "raw") == EXPECTED.read_text()
