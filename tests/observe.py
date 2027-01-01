"""Watch what a course test notices: change one file in a copy of the repo, run the test there, see whether it fails.

Two things are not run again for each change, because that would take minutes. Both keep their real results:
- `nbcells.run`: a notebook runs once as it is and once with a line added to every cell. A changed copy gets the
  outputs of its changed cells from the second run and the rest from the first.
- a command started with this Python: it runs once; `told` replaces a part of its output.
A cell that ends with a line of VALUES or MIDDLES shows its real output with one value changed, the last one or one in
the middle, so its number of lines stays.
The session of a notebook is closed with everything else a look opened, so a run has no `namespace` here: a test that
needs it fails, and cannot be cited.
Spark is not installed in CI, so `spark_nb.run` gives the committed text, changed where a cell was changed. That shows
that the test compares the output of the cells, not that Spark gives this output.
A command of cargo is not run here either, because `make gate` needs no cargo: it gives the committed text. `make
gate-rust` runs the test for real.
"""

import builtins
import contextlib
import importlib
import io
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import duckdb
import pytest

from dbx_ds import nbcells

REPO = Path(__file__).resolve().parents[1]
CODE = ("sql", "python")
PRINTS = {"sql": "\n;\nSELECT 'added' AS added", "python": '\nprint("added")'}  # a line that changes what a cell shows
VALUES = {"sql": "\n-- another value", "python": "\n# another value"}  # a line that makes `observe` change a value
MIDDLES = {"sql": "\n-- the middle value", "python": "\n# the middle value"}
COMMENTS = {"sql": "\n-- added", "python": "\n# added"}  # a line that changes only its text
SPARK_OUTPUT = "expected/course9_spark.txt"
RUST_OUTPUT = "expected/course4_1.3.6.txt"
Edits = tuple[tuple[str, str], ...]  # file, new text
Told = tuple[str, str] | None  # a pattern for a part of what a command prints, and what it prints instead


@dataclass
class Seen:
    """Outcome of each test (its worst), what it ran, the code of the cells it ran, and the commands it started."""

    outcomes: dict[str, str] = field(default_factory=dict)
    ran: set[str] = field(default_factory=set)
    cells: list[str] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)


class _Reporter:
    def __init__(self, seen: Seen, lesson: str) -> None:
        self.seen, self.lesson = seen, lesson

    def pytest_collection_modifyitems(self, items: list[Any]) -> None:
        """A test with a case for each lesson is asked about this lesson only."""
        cases = {item.originalname: [] for item in items if hasattr(item, "callspec")}
        for item in items:
            if hasattr(item, "callspec") and self.lesson in item.callspec.params.values():
                cases[item.originalname].append(item)
        items[:] = [i for i in items if not cases.get(i.originalname) or i in cases[i.originalname]]

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        name = report.nodeid.partition("::")[2].partition("[")[0]
        if report.outcome != "passed" or hasattr(report, "wasxfail"):
            self.seen.outcomes[name] = "skipped" if report.outcome == "skipped" else "failed"
        self.seen.outcomes.setdefault(name, "passed")


class Copy:
    """A copy of the repo in `root`, and everything seen there so far."""

    def __init__(self, root: Path) -> None:
        self.root = root
        for name in ("tests", "notebooks", "docs", "expected", "sql", "sims", "contracts"):
            shutil.copytree(REPO / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("pyproject.toml", "README.md", "CLAUDE.md", "AGENTS.md", "CHANGELOG.md"):
            shutil.copy(REPO / name, root / name)
        (root / "src").symlink_to(REPO / "src")
        (root / "data").symlink_to(REPO / "data")
        self._seen: dict[Any, Seen] = {}
        self._runs: dict[Any, nbcells.Run] = {}
        self._commands: dict[Any, Any] = {}
        self.opened: list[duckdb.DuckDBPyConnection] = []  # by the last look
        self._run, self._start = nbcells.run, subprocess.run

    def look(self, tests: tuple[str, ...], lesson: str = "", edits: Edits = (), told: Told = None) -> Seen:
        key = (tests, lesson, edits, told)
        if key not in self._seen:
            self._seen[key] = self._look(*key)
        return self._seen[key]

    def _look(self, tests: tuple[str, ...], lesson: str, edits: Edits, told: Told) -> Seen:
        seen, self.opened = Seen(), []
        args = ["--rootdir", str(self.root), "-c", str(self.root / "pyproject.toml")]
        args += ["-m", ""]  # also the tests that need cargo
        args += [f"-pno:{name}" for name in ("cacheprovider", "pytest_cov", "xdist", "faulthandler")]
        with self._edited(edits), _fresh_tests(self.root), pytest.MonkeyPatch.context() as patch:
            for name in ("PYTEST_ADDOPTS", "PYTEST_XDIST_WORKER", "PYTEST_XDIST_WORKER_COUNT"):
                patch.delenv(name, raising=False)
            patch.setenv("DBX_DS_FULL", str(self.root / "no-full-database"))  # as in CI
            self._stand_ins(patch, seen, told)
            with contextlib.redirect_stdout(io.StringIO()), self._one_thread_each(patch):
                pytest.main([*args, *(str(self.root / test) for test in tests)], plugins=[_Reporter(seen, lesson)])
        return seen

    @contextlib.contextmanager
    def _one_thread_each(self, patch: pytest.MonkeyPatch) -> Iterator[None]:
        """DuckDB starts threads for each core and keeps them while a connection is open: one is enough, then close."""
        connect, config = duckdb.connect, fewest_threads()

        def small(*args: Any, **kwargs: Any) -> duckdb.DuckDBPyConnection:
            self.opened.append(connect(*args, **kwargs, config=config))
            return self.opened[-1]

        patch.setattr(duckdb, "connect", small)
        patch.setattr(duckdb, "sql", lambda query: small().sql(query))  # else one shared connection, never closed
        try:
            yield
        finally:
            for con in self.opened:
                con.close()

    @contextlib.contextmanager
    def planted(self, *edits: tuple[str, str]) -> Iterator[None]:
        """Keep a change in the copy for a while. What was seen without it does not count."""
        before, self._seen = self._seen, {}
        try:
            with self._edited(edits):
                yield
        finally:
            self._seen = before

    @contextlib.contextmanager
    def _edited(self, edits: Edits) -> Iterator[None]:
        before = {name: (self.root / name).read_text() for name, _ in edits}
        try:
            self._write(dict(edits))
            yield
        finally:
            self._write(before)

    def _write(self, texts: dict[str, str]) -> None:
        for name, text in texts.items():
            (self.root / name).write_text(text)
            if name.endswith(".py"):  # a compiled file of the same size and second would be used again
                shutil.rmtree((self.root / name).parent / "__pycache__", ignore_errors=True)

    def _stand_ins(self, patch: pytest.MonkeyPatch, seen: Seen, told: Told) -> None:
        which = shutil.which
        spark = MagicMock()
        patch.setattr(shutil, "which", lambda name, *a, **k: "/bin/java" if name == "java" else which(name, *a, **k))
        patch.setitem(sys.modules, "pyspark", spark)
        patch.setitem(sys.modules, "pyspark.sql", spark.sql)
        runner = importlib.import_module("tests.spark_nb")
        patch.setattr(runner, "run", self._on_spark(seen, runner.ONLY))
        patch.setattr(nbcells, "run", self._on_duckdb(seen))
        patch.setattr(builtins, "exec", self._in_python(seen))
        patch.setattr(subprocess, "run", self._in_terminal(seen, told))

    def _on_duckdb(self, seen: Seen) -> Callable[[list[nbcells.Cell], Path], nbcells.Run]:
        def run(cells: list[nbcells.Cell], folder: Path) -> nbcells.Run:
            seen.cells += [c.source for c in cells]
            plain = [nbcells.Cell(c.kind, c.lesson, _plain(c)) for c in cells]
            loud = [nbcells.Cell(c.kind, c.lesson, c.source + PRINTS.get(c.kind, "")) for c in plain]
            first, second = self._once(plain, folder), self._once(loud, folder)
            outputs = []
            asked = [c for c in cells if c.kind in CODE and c.lesson]
            for cell, (lesson, usual), (_, more) in zip(asked, first.outputs, second.outputs, strict=True):
                shown = more if _ends(cell, PRINTS) else usual
                outputs.append((lesson, _changed(shown, cell.source, cell.kind)))
            return nbcells.Run(outputs, {})

        return run

    def _once(self, cells: list[nbcells.Cell], folder: Path) -> nbcells.Run:
        key = (tuple(cells), folder)
        if key not in self._runs:
            self._runs[key] = nbcells.Run(self._run(cells, folder).outputs, {})
        return self._runs[key]

    def _on_spark(self, seen: Seen, only: str) -> Callable[[Path, Any, Path], str]:
        def run(notebook: Path, spark: Any, folder: Path) -> str:
            seen.ran.add("spark")
            text = (REPO / SPARK_OUTPUT).read_text()
            for cell in nbcells.parse(notebook.read_text()):
                if cell.kind in CODE and only not in cell.source.partition("\n")[0]:
                    seen.cells.append(cell.source)
                    text = add_to_section(text, cell.lesson) if _ends(cell, PRINTS) else text
                    for lines, middle in ((VALUES, False), (MIDDLES, True)):
                        text = change_section(text, cell.lesson, middle) if _ends(cell, lines) else text
            return text

        return run

    def _in_python(self, seen: Seen) -> Callable[..., None]:
        """A test can run a cell of plain Python with `exec`. Give it the text: `exec(compile(...))` is not recorded."""
        real = builtins.exec

        def run(code: Any, *spaces: Any, **kwargs: Any) -> None:
            if not spaces and not kwargs:  # without names of its own, it needs those of its caller
                frame = sys._getframe(1)
                spaces = frame.f_globals, frame.f_locals
            if not isinstance(code, str):
                return real(code, *spaces, **kwargs)
            seen.cells.append(code)
            with contextlib.redirect_stdout(io.StringIO()) as shown:
                real(code, *spaces, **kwargs)
            print(_changed(shown.getvalue(), code, "python"), end="")

        return run

    def _in_terminal(self, seen: Seen, told: Told) -> Callable[..., Any]:
        def run(cmd: list[str], *args: Any, **kwargs: Any) -> Any:
            if cmd[0] not in (sys.executable, "cargo"):
                return self._start(cmd, *args, **kwargs)
            seen.ran.add("command")
            seen.commands.append(" ".join(["cargo" if cmd[0] == "cargo" else "python", *cmd[1:]]))
            if cmd[0] == "cargo":
                self._commands[tuple(cmd)] = subprocess.CompletedProcess(cmd, 0, (REPO / RUST_OUTPUT).read_text())
            if tuple(cmd) not in self._commands:
                self._commands[tuple(cmd)] = self._start(cmd, *args, **kwargs)
            done = self._commands[tuple(cmd)]
            return (
                subprocess.CompletedProcess(cmd, done.returncode, re.sub(told[0], lambda _: told[1], done.stdout))
                if told
                else done
            )

        return run


@cache
def fewest_threads() -> dict[str, int]:
    """DuckDB 2 also has `async_threads`, four for each core; older versions refuse the name."""
    wanted = {"threads": 1, "async_threads": 1}
    try:
        duckdb.connect(config=wanted).close()
    except duckdb.Error:
        return {"threads": 1}
    return wanted


@contextlib.contextmanager
def _fresh_tests(root: Path) -> Iterator[None]:
    """Import the tests from the copy, then put this run's own modules back."""
    mine = {name: module for name, module in sys.modules.items() if name.partition(".")[0] == "tests"}
    path = list(sys.path)
    for name in mine:
        del sys.modules[name]
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    try:
        yield
    finally:
        for name in [name for name in sys.modules if name.partition(".")[0] == "tests"]:
            del sys.modules[name]
        sys.modules.update(mine)
        sys.path[:] = path


def _ends(cell: nbcells.Cell, lines: dict[str, str]) -> bool:
    return cell.source.endswith(lines[cell.kind])


def _changed(shown: str, source: str, kind: str) -> str:
    """What the code shows when it, or one of the cells that a test joined in it, ends with a line for another value."""
    for lines, middle in ((VALUES, False), (MIDDLES, True)):
        if re.search(re.escape(lines[kind]) + r"(?=\Z|\n(?:#|--) \d+\.\d+\.\d+ )", source):
            shown = another_value(shown, middle)
    return shown


def _plain(cell: nbcells.Cell) -> str:
    source = cell.source
    for lines in (PRINTS, VALUES, MIDDLES, COMMENTS):
        source = source.removesuffix(lines.get(cell.kind, ""))
    return source


# Changes to a text


@cache
def parsed(text: str) -> list[nbcells.Cell]:
    return nbcells.parse(text)


def chunks(text: str) -> tuple[str, list[str]]:
    """The separator of a notebook and its raw cells, in the order of `nbcells.parse`."""
    mark = f"{'--' if text.startswith('--') else '#'} COMMAND ----------"
    return mark, text.split(mark)


def add_to_cells(text: str, lines: dict[str, str], wanted: Callable[[int, nbcells.Cell], bool]) -> str:
    """Add a line at the end of every wanted code cell."""
    mark, raw = chunks(text)
    for i, cell in enumerate(parsed(text)):
        if cell.kind in CODE and wanted(i, cell):
            magic = f"{mark.split()[0]} MAGIC "
            added = lines[cell.kind].replace("\n", f"\n{magic}" if f"{magic}%" in raw[i] else "\n")
            raw[i] = raw[i].rstrip() + added + "\n\n"
    return mark.join(raw)


@cache
def hollow_cells(text: str, lesson: str) -> str:
    """Cut the cells of a lesson, and its setup cell, right after its number."""
    mark, raw = chunks(text)
    number = re.compile(rf"(?<![\d.]){re.escape(lesson)}(?![\d.])")
    for i, cell in enumerate(parsed(text)):
        first = cell.source.lstrip().partition("\n")[0]
        if cell.lesson == lesson or (first.startswith("# Setup for ") and number.search(first)):
            raw[i] = raw[i][: next(number.finditer(raw[i])).end()] + "\n\n"
    return mark.join(raw)


@cache
def rename_cells(text: str, lesson: str) -> str:
    """Take the cells of a lesson away from it: they get a number that no lesson has."""
    return re.sub(rf"^((?:# MAGIC )?(?:#|--) ){re.escape(lesson)}(?![\d.])", r"\g<1>99.9.9", text, flags=re.M)


def _section(lesson: str) -> re.Pattern[str]:
    return re.compile(rf"^((?:==|###) {re.escape(lesson)}(?![\d.]).*\n)((?:(?!== |##).*\n)*)", re.M)


def another_value(text: str, middle: bool = False) -> str:
    """Change the last digit, or else the first letter or sign; or one in the middle, above the last line if it can.
    The number of lines stays."""
    above = text.rstrip().rpartition("\n")[0]
    part = above if middle and re.search(r"[^\W_]", above) else text
    digits, letters, signs = (list(re.finditer(kind, part)) for kind in (r"\d", r"[^\W\d_]", r"\S"))
    found = digits or letters or signs
    if not found:
        return f"x{text}"
    at = found[len(found) // 2] if middle else digits[-1] if digits else found[0]
    new = str((int(at[0]) + 1) % 10) if digits else "x" if at[0] != "x" else "y"
    return text[: at.start()] + new + text[at.end() :]


@cache
def change_section(text: str, lesson: str, middle: bool = False) -> str:
    return _section(lesson).sub(lambda m: m[1] + another_value(m[2], middle), text)


@cache
def add_to_section(text: str, lesson: str) -> str:
    return _section(lesson).sub(r"\g<1>added\n\g<2>", text)


@cache
def hollow_section(text: str, lesson: str) -> str:
    return _section(lesson).sub(r"\g<1>\n", text)


@cache
def drop_section(text: str, lesson: str) -> str:
    return _section(lesson).sub("", text)
