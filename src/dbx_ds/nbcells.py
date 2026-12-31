"""Run a Databricks notebook file on DuckDB: the same cells, the output each lesson should show.

`%sql` cells run as SQL, Python cells run with a small stand-in for `spark`, and ``parquet.`/Volumes/...` ``
reads the Parquet file of that name from a local folder. A run starts with no tables, like a new workspace.
This checks the cells, not Databricks.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
from collections import namedtuple
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from dbx_ds import dbxapi, report

MAX_ROWS = 20
MAX_COLUMNS = 8
ROOT = Path(__file__).resolve().parents[2]
_CHART = re.compile(r"^(chart .*) sha256:[0-9a-f]{12}$", re.M)  # the hash moves with the matplotlib version
_LESSON = re.compile(r"^(?:#|--)\s*(\d+\.\d+\.\d+)\b")
_VOLUME = re.compile(r"parquet\.`/Volumes/[^`]*/(\w+\.parquet)`")
# Databricks rounds halves up (2.425 to 2.43); DuckDB's own round works on the binary value and gives 2.42.
_ROUND = (
    "CREATE MACRO round(x) AS sign(x) * floor(abs(x) + 0.5), "
    "(x, n) AS sign(x) * floor(abs(x) * power(10, n) + 0.5 + 1e-9) / power(10, n)"
)
_NO_ROWS = "(no rows to show)\n"
_COMMENT = re.compile(r"\s*(?:--[^\n]*(?:\n|$)\s*)*")
_CHANGE = re.compile(
    r"(?:ALTER|CREATE|DELETE|DROP|INSERT|SET|UPDATE|USE)\b", re.I
)  # a statement with no result to show


@dataclass(frozen=True)
class Cell:
    kind: str
    lesson: str
    source: str


@dataclass(frozen=True)
class Run:
    outputs: list[tuple[str, str]]
    namespace: dict[str, Any]

    def text(self) -> str:
        """One `== lesson` section per lesson, its cell outputs in order."""
        lessons = dict.fromkeys(lesson for lesson, _ in self.outputs)
        return "\n".join(
            f"== {lesson}\n" + "\n".join(out for name, out in self.outputs if name == lesson) for lesson in lessons
        )


class Frame:
    """The few DataFrame calls the notebooks use, over a DuckDB relation."""

    def __init__(self, relation: duckdb.DuckDBPyRelation) -> None:
        self._relation = relation

    def filter(self, condition: str) -> Frame:
        return Frame(self._relation.filter(condition))

    def select(self, *columns: str) -> Frame:
        return Frame(self._relation.project(", ".join(columns)))

    def count(self) -> int:
        return len(self._relation)

    def collect(self) -> list[Any]:
        row: Any = namedtuple("Row", self._relation.columns)  # type: ignore[misc]
        return [row(*values) for values in self._relation.fetchall()]


class Spark:
    def __init__(self, con: duckdb.DuckDBPyConnection) -> None:
        self._con = con

    def table(self, name: str) -> Frame:
        return Frame(self._con.table(name))


def parse(text: str) -> list[Cell]:
    """Cells of a `# Databricks notebook source` Python file, with their lesson number."""
    cells = []
    for chunk in text.removeprefix("# Databricks notebook source\n").split("# COMMAND ----------"):
        lines = chunk.strip().splitlines()
        kind = "python"
        if lines and lines[0].startswith("# MAGIC %"):
            kind, *rest = lines[0].removeprefix("# MAGIC %").split(maxsplit=1)
            lines = rest + [line.removeprefix("# MAGIC").removeprefix(" ") for line in lines[1:]]
        match = _LESSON.match(lines[0]) if lines else None
        cells.append(Cell(kind, match.group(1) if match else "", "\n".join(lines)))
    return cells


def _sql_output(con: duckdb.DuckDBPyConnection, source: str, data_dir: Path) -> str:
    """Run every statement; like Databricks, show the result of the last one."""
    folder = str(data_dir).replace("'", "''")
    shown = _NO_ROWS
    for stmt in dbxapi.split_statements(_VOLUME.sub(lambda m: f"read_parquet('{folder}/{m[1]}')", source)):
        result = con.execute(stmt)
        change = _CHANGE.match(_COMMENT.sub("", stmt, count=1))
        shown = _NO_ROWS if change else _table([d[0] for d in result.description], result.fetchall())
    return shown


def _table(columns: list[str], rows: list[tuple[Any, ...]]) -> str:
    lines = report.table_lines(columns[:MAX_COLUMNS], [row[:MAX_COLUMNS] for row in rows[:MAX_ROWS]])
    lines += [f"... {len(columns) - MAX_COLUMNS} more columns"] * (len(columns) > MAX_COLUMNS)
    lines += [f"... {len(rows) - MAX_ROWS} more rows"] * (len(rows) > MAX_ROWS)
    return "\n".join(lines) + "\n"


@contextlib.contextmanager
def _settings(data_dir: Path) -> Iterator[None]:
    """The two variables the package notebooks read, put back afterwards."""
    before = dict(os.environ)
    os.environ.update(DBX_DS_ROOT=str(ROOT), DBX_DS_DATA=str(data_dir))
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(before)


def _python_output(source: str, name: str, namespace: dict[str, Any], data_dir: Path) -> str:
    """What the cell prints, with chart lines cut to their title and today's date masked."""
    with _settings(data_dir), contextlib.redirect_stdout(io.StringIO()) as buffer:
        exec(compile(source, name, "exec"), namespace)  # noqa: S102
    return _CHART.sub(r"\1", buffer.getvalue()).replace(date.today().isoformat(), "YYYY-MM-DD")


def run(cells: list[Cell], data_dir: Path) -> Run:
    """Run the code cells in order, top to bottom, in one session. Setup cells (no lesson number) print nothing."""
    con = duckdb.connect()
    con.execute(_ROUND)
    namespace: dict[str, Any] = {"spark": Spark(con)}
    runners: dict[str, Callable[[Cell], str]] = {
        "sql": lambda cell: _sql_output(con, cell.source, data_dir),
        "python": lambda cell: _python_output(cell.source, f"lesson {cell.lesson}", namespace, data_dir),
    }
    outputs = [(cell.lesson, _run_cell(cell, runners[cell.kind])) for cell in cells if cell.kind in runners]
    return Run([(lesson, out) for lesson, out in outputs if lesson], namespace)


def _run_cell(cell: Cell, runner: Callable[[Cell], str]) -> str:
    try:
        return runner(cell)
    except Exception as exc:
        raise RuntimeError(f"lesson {cell.lesson}: {exc}") from exc


def sections(text: str) -> dict[str, str]:
    """Lesson number to output, from the text of a run."""
    parts = re.split(r"^== (\S+)\n", text, flags=re.M)[1:]
    return {lesson: body.strip() for lesson, body in zip(parts[::2], parts[1::2], strict=True)}
