"""Course 1: every demo lesson runs as written in the notebook and prints the committed output."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from dbx_ds import nbcells, sqldemo
from tests.conftest import FIXTURE, REPO

NOTEBOOK = REPO / "notebooks" / "course1_databricks_from_zero.py"
GUIDE = REPO / "docs" / "course1" / "RUN-ON-DATABRICKS.md"
FULL = Path(os.environ.get("DBX_DS_FULL", REPO / "data" / "parquet"))
DEMOS = "2.1.2 2.1.3 2.1.4 2.1.5 2.2.2 2.2.4 2.2.5 2.3.2 2.3.4 2.3.5 3.1.3 3.1.4 3.1.5".split()
PAGE_ONLY = {"2.1.2", "2.3.5", "3.1.5"}


def _run(data_dir: Path) -> nbcells.Run:
    return nbcells.run(nbcells.parse(NOTEBOOK.read_text()), data_dir)


def test_every_demo_lesson_has_a_cell_or_is_a_page_walk() -> None:
    lessons = {c.lesson for c in nbcells.parse(NOTEBOOK.read_text()) if c.kind in ("sql", "python")}
    assert set(DEMOS) - PAGE_ONLY <= lessons
    assert not PAGE_ONLY & lessons
    assert "" not in lessons, "a code cell has no lesson number"


def test_the_cells_lesson_has_a_sql_a_python_and_a_markdown_cell() -> None:
    """In the notebook too: nothing stands between the three cells."""
    cells = nbcells.parse(NOTEBOOK.read_text())
    first = [c.lesson for c in cells].index("2.1.4")
    assert [(c.lesson, c.kind) for c in cells[first : first + 3]] == [("2.1.4", k) for k in ("sql", "python", "md")]
    assert [c.lesson for c in cells].count("2.1.4") == 3
    assert cells[first + 2].source == "# 2.1.4 Two languages\nOne question, asked twice."


def test_output_on_the_fixture_is_the_committed_output() -> None:
    assert _run(FIXTURE).text() == (REPO / "expected" / "course1_fixture.txt").read_text()


@pytest.mark.full_data
@pytest.mark.skipif(not (FULL / "Match.parquet").exists(), reason="full database not built (run `make data`)")
def test_output_on_the_full_database_is_the_committed_output() -> None:
    assert _run(FULL).text() == (REPO / "expected" / "course1_full.txt").read_text()


def test_full_output_carries_the_numbers_of_the_lessons() -> None:
    text = (REPO / "expected" / "course1_full.txt").read_text()
    sections = nbcells.sections(text)
    for lesson, numbers in {
        "2.1.3": ["2"],
        "2.1.4": ["2", "hello"],
        "2.2.2": ["25 more columns"],
        "2.2.4": ["25979", "3326", "2010-05-05", "2015-12-20", "12"],
        "2.2.5": ["3326"],
        "2.3.2": ["25979", "183978", "299"],
        "2.3.4": ["2015/2016", "9162", "3032"],
        "3.1.3": ["25979", "183978", "299", "11060", "11"],
        "3.1.4": ["3.08", "9162", "11917", "6596", "7466", "505", "495", "94", "93"],
    }.items():
        for number in numbers:
            assert number in sections[lesson], (lesson, number)


def test_python_answers_equal_the_sql_answers() -> None:
    """Each question prints a SQL table and then the Python rows: same values, same order, on both data sets."""
    for name in ("course1_fixture.txt", "course1_full.txt"):
        blocks = nbcells.sections((REPO / "expected" / name).read_text())["3.1.4"].split("\n\n")
        assert len(blocks) == 10
        for sql_table, python_rows in zip(blocks[::2], blocks[1::2], strict=True):
            assert [line.split() for line in sql_table.splitlines()[2:]] == [
                line.split() for line in python_rows.splitlines()
            ]


def test_notebook_carries_every_statement_of_the_sql_file() -> None:
    def plain(sql: str) -> str:
        return sqldemo.normalise("\n".join(sqldemo.strip_comments(line) for line in sql.splitlines())).rstrip(";")

    cells = {(c.lesson, plain(c.source)) for c in nbcells.parse(NOTEBOOK.read_text()) if c.kind == "sql"}
    for label, sql in sqldemo.load("demo_course1.sql"):
        assert (label.split()[0], plain(sql)) in cells, label


def test_guide_covers_every_demo_and_says_where_it_ran() -> None:
    text = GUIDE.read_text()
    assert "Run on Databricks Free Edition on 31 December 2026" in text
    assert "The markdown cell of lesson 2.1.4 was added on 1 January 2027 and has not been run there" in text
    for lesson in DEMOS:
        assert f"### {lesson} " in text, lesson
    for lesson in PAGE_ONLY | {"2.1.3", "2.1.5"}:
        section = text.split(f"### {lesson} ")[1].split("\n### ")[0]
        assert "**Reset:**" in section and "**Check:**" in section, lesson


def test_every_cell_reads_the_same_volume_without_an_extra_column() -> None:
    """`read_files` adds `_rescued_data` to every table on Databricks; a direct Parquet read does not."""
    text = NOTEBOOK.read_text()
    assert "read_files" not in text
    assert set(re.findall(r"parquet\.`(.*?)/\w+\.parquet`", text)) == {"/Volumes/main/default/soccer"}
