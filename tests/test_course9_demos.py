"""Data Engineer demos: every lesson has its cells, a check and a reset, and the numbers it promises."""

import ast
import os
import re
import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from dbx_ds import nbcells
from tests import spark_nb

REPO = Path(__file__).parent.parent
NOTEBOOK = REPO / "notebooks" / "course9_data_engineer.py"
GUIDE = REPO / "docs" / "course9" / "RUN-ON-DATABRICKS.md"
EXPECTED = REPO / "expected" / "course9_spark.txt"
DEMOS = ["1.2.2", "1.2.5", "1.2.7", "2.3.1", "2.3.3", "2.3.4", "2.3.5", "2.3.8"]
DEMOS += ["3.4.1", "3.4.4", "3.4.5", "3.5.1", "4.6.1", "4.6.2", "4.7.2", "4.7.3"]
PAGE_ONLY = {"3.4.1", "3.5.1", "4.6.1", "4.6.2"}  # clicks in the Databricks pages; no cell of their own in the notebook
ON_SPARK = ["1.2.7", "2.3.1", "2.3.3", "2.3.4", "2.3.5"]
CELLS = nbcells.parse(NOTEBOOK.read_text())


def source(lesson: str) -> str:
    return "\n".join(cell.source for cell in CELLS if cell.lesson == lesson)


def test_every_lesson_has_cells_in_order_and_python_cells_parse() -> None:
    assert list(dict.fromkeys(cell.lesson for cell in CELLS if cell.lesson)) == [d for d in DEMOS if d not in PAGE_ONLY]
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
    drops = r"DROP (?!ROW FILTER\b|MASK\b)(?:MATERIALIZED )?\w+ (?:IF EXISTS )?(\S+)"
    assert re.findall(drops, NOTEBOOK.read_text()) == ["workspace.de_exam_demo"]
    assert re.findall(drops, "DROP DATABASE IF EXISTS a.b CASCADE; DROP MATERIALIZED VIEW c.d") == ["a.b", "c.d"]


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
    assert list(shown) == ON_SPARK
    assert re.findall(r"^(\d)\s+(\w+)\s+([A-Z]\d)\s+(\d)$", shown["1.2.7"], re.M) == [
        ("1", "Ada", "A1", "2"),
        ("1", "Ada", "B2", "1"),
        ("2", "Ben", "A1", "5"),
    ]


def test_expected_output_carries_what_the_lessons_promise() -> None:
    shown = {lesson: re.sub(r" +", " ", text) for lesson, text in nbcells.sections(EXPECTED.read_text()).items()}
    for lesson, lines in {
        "2.3.1": ["rows 3", "rows without an id 0", "2 0.0 2026-01-05 10:30:00", "4 0.0 2026-01-06 11:45:00"],
        "2.3.3": ["1 Ada Berg 10.0", "3 null"],
        "2.3.4": ["rows 1000", "different orders 880", "paid 120", "open 760"],
        "2.3.5": ["north 5000 4000 2.9993", "2.9994 2.9994", "exact 5000", "count 9000"],
    }.items():
        for line in lines:
            assert line in shown[lesson].splitlines(), (lesson, line)
    assert shown["2.3.4"].count("rows 880") == 2


def test_the_numbers_of_the_sales_follow_from_the_data() -> None:
    """The range and the columns of the setup cell of 2.3.5, in DuckDB. Sums: its versions round a tie differently."""
    setup = next(cell.source for cell in CELLS if cell.source.startswith("# Setup for 2.3.5"))
    calls = [node for node in ast.walk(ast.parse(setup)) if isinstance(node, ast.Call)]
    args = {c.func.attr: [ast.literal_eval(a) for a in c.args] for c in calls if isinstance(c.func, ast.Attribute)}
    sales = f"(SELECT {', '.join(args['selectExpr'])} FROM range({args['range'][0]}, {args['range'][1]}) AS ids(id))"
    numbers = "count(*), count(amount), sum(amount)"
    total = duckdb.sql(f"SELECT {numbers}, count(DISTINCT customer) FROM {sales}").fetchall()
    assert total == [(10000, 9000, 26995, 5000)]
    north = duckdb.sql(f"SELECT {numbers} FROM {sales} WHERE region = 'north'").fetchall()
    assert north == [(5000, 4000, 11997)]
    assert (26995 / 9000, 11997 / 4000) == (pytest.approx(2.9994, abs=1e-4), pytest.approx(2.9993, abs=1e-4))


def test_every_grant_rule_and_mask_is_taken_back() -> None:
    grant, revoke = (re.findall(rf"{verb} (.+?) (?:TO|FROM) `(.+?)`", source("4.7.2")) for verb in ("GRANT", "REVOKE"))
    assert grant == revoke and len(grant) == 1
    everywhere = "\n".join(cell.source for cell in CELLS if cell.kind in ("sql", "python"))
    for rules in (source("4.7.3"), everywhere):  # a rule in another lesson must come off too
        for put, take in (("SET ROW FILTER", "DROP ROW FILTER"), ("SET MASK", "DROP MASK")):
            on, off = (re.findall(rf"ALTER TABLE (.*?) ?{rule}", rules) for rule in (put, take))
            assert on == off and len(on) == 1
            assert rules.index(put) < rules.index(take)


def test_cells_that_need_databricks_say_so_and_use_only_the_demo_schema() -> None:
    for lesson in ("3.4.4", "3.4.5", "4.7.2", "4.7.3"):
        for cell in CELLS:
            if cell.lesson == lesson:
                assert "(Databricks only)" in cell.source, cell.source
                assert set(re.findall(r"workspace\.(\w+)", cell.source)) <= {"de_exam_demo"}


def test_the_table_with_addresses_uses_example_addresses() -> None:
    addresses = re.findall(r"[\w.]+@([\w.]+)", NOTEBOOK.read_text())
    assert addresses and set(addresses) == {"example.com"}


def test_each_lesson_runs_in_a_new_session() -> None:
    """Every name a lesson's Python cells use comes from its own setup, its own cells or the two setup cells."""
    known = {"spark", "display", "print", "abs", "range"}
    code = [cell for cell in CELLS if cell.kind == "python"]
    for cell in code[:2]:
        known |= _names(cell.source, ast.Store)
    for lesson in ("2.3.1", "2.3.3", "2.3.4", "2.3.5"):
        own = [c.source for c in code if c.lesson == lesson or c.source.lstrip().startswith(f"# Setup for {lesson}")]
        assert len(own) > 1, lesson
        made = set(known)
        for text in own:
            made |= _names(text, ast.Store)
            assert _names(text, ast.Load) <= made, (lesson, _names(text, ast.Load) - made)


def _names(source: str, kind: type) -> set[str]:
    nodes = list(ast.walk(ast.parse(source)))
    found = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, kind)}
    if kind is ast.Store:
        found |= {a.asname or a.name for n in nodes if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names}
        found |= {n.name for n in nodes if isinstance(n, ast.FunctionDef)}
    return found


def test_every_table_is_written_inside_the_demo_schema() -> None:
    text = NOTEBOOK.read_text()
    tables = re.findall(r"""(?:saveAsTable|spark\.table)\(["']([^"']+)""", text)
    assert [t for t in tables if t != "clean_orders" and not t.startswith("workspace.de_exam_demo.")] == []


def _short_names(sql: str) -> list[str]:
    """Tables and functions named without the demo schema; paths, subqueries and file readers do not count."""
    code = re.sub(r"--.*|FROM `account users`", "", sql)  # the second is a group in a REVOKE
    words = (
        r"(?:\bFROM|\bJOIN|\bINTO|\bUPDATE|\bTABLE(?: IF (?:NOT )?EXISTS)?|\bVIEW|\bFUNCTION|\bROW FILTER|\bSET MASK)"
    )
    names = re.findall(rf"{words}\s+([\w.`]+)", code, re.I)
    return [n for n in names if n != "read_files" and not n.startswith("workspace.de_exam_demo.")]


def test_every_sql_cell_names_the_demo_schema() -> None:
    short = "SELECT * FROM orders JOIN main.x.y; insert into\n`prices` VALUES (1)"
    assert _short_names(short) == ["orders", "main.x.y", "`prices`"]
    good = "SELECT 1 FROM read_files('/a'); COPY INTO workspace.de_exam_demo.orders FROM '/b' -- FROM c"
    assert _short_names(good) == []
    cells = [cell.source for cell in CELLS if cell.kind == "sql"]
    names = {name for text in cells for name in _short_names(text)}
    assert cells and names == {"clean_orders"}  # a view of the session


def test_every_lesson_on_the_job_page_says_what_to_hide() -> None:
    parts = re.split(r"^### (\S+) .*$", GUIDE.read_text(), flags=re.M)[1:]
    bodies = dict(zip(parts[::2], parts[1::2], strict=True))
    for lesson in ("3.4.1", "3.4.4", "3.4.5", "4.6.1", "4.6.2"):
        assert "**Hide:** Job details" in bodies[lesson], lesson


def test_a_cell_that_must_fail_says_so() -> None:
    failing = [cell.source for cell in CELLS if "-1.0" in cell.source]
    assert len(failing) == 1 and "THIS CELL MUST FAIL" in failing[0]


@pytest.mark.skipif(shutil.which("java") is None, reason="Spark needs Java")
def test_output_on_real_spark_is_the_committed_output(tmp_path: Path) -> None:
    sql = pytest.importorskip("pyspark.sql", reason="pyspark is not installed: run by hand, see docs/course9")
    build = sql.SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false")
    build = build.config("spark.sql.shuffle.partitions", "2")
    build = build.config(
        "spark.sql.parquet.compression.codec", "uncompressed"
    )  # snappy needs a temp folder it can run from
    spark = build.config("spark.sql.warehouse.dir", str(tmp_path / "warehouse")).getOrCreate()
    assert spark_nb.run(NOTEBOOK, spark, tmp_path / "raw") == EXPECTED.read_text()


def test_the_git_commands_make_a_branch_and_the_reset_removes_it(tmp_path: Path) -> None:
    body = GUIDE.read_text().partition("### 3.5.1")[2].partition("### 4.6.1")[0]
    cell, reset = body.split("```")[1::2]
    assert all(text.startswith("\n%sh\ncd databricks-data-science\ngit ") for text in (cell, reset))
    assert "git switch main\ngit switch -c demo-change" in cell  # a second take starts from main too
    cell, reset = cell.replace("%sh", ""), reset.replace("%sh", "")
    assert "push" not in cell + reset  # the demo needs no Git account
    repo = tmp_path / "databricks-data-science"
    repo.mkdir()
    readme = repo / "README.md"
    readme.write_text("title\n")

    def sh(script: str) -> str:
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"}
        run = subprocess.run(["sh", "-ec", script], cwd=tmp_path, env=env, capture_output=True, text=True, check=True)
        return run.stdout

    inside = "cd databricks-data-science\n"
    who = "-c user.name=demo -c user.email=demo@example.com"
    sh(f"{inside}git init -q -b main\ngit add .\ngit {who} commit -qm start")
    sh(cell)
    readme.write_text("title (my change)\n")
    assert sh(f"{inside}git status --short --branch").splitlines() == ["## demo-change", " M README.md"]
    sh(reset)
    assert sh(f"{inside}git status --short --branch\ngit branch").splitlines() == ["## main", "* main"]
