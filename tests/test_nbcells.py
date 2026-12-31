"""The notebook runner: cells are found, run and printed the way Databricks shows them."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbx_ds import cli, nbcells
from tests.conftest import FIXTURE

SQL_NOTEBOOK = """-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Title

-- COMMAND ----------

-- MAGIC %python
-- MAGIC # 1.1.1 save rows as a table
-- MAGIC spark.createDataFrame([(1, 2.5)], "n BIGINT, x DOUBLE").write.mode("overwrite").saveAsTable("t")

-- COMMAND ----------

-- 1.1.2 read them, all digits shown
SELECT n, x * 1000.13 AS y FROM t;
"""


def test_a_sql_notebook_runs_with_a_python_cell(tmp_path: Path) -> None:
    cells = nbcells.parse(SQL_NOTEBOOK)
    assert [c.kind for c in cells] == ["md", "python", "sql"]
    assert nbcells.run(cells, tmp_path).text().splitlines()[-1].split() == ["1", "2500.325"]


def test_saving_a_table_any_other_way_is_refused(tmp_path: Path) -> None:
    cell = nbcells.Cell("python", "1.1.1", "spark.createDataFrame([(1,)], 'n INT').write.mode('append')")
    with pytest.raises(RuntimeError, match="mode 'append'"):
        nbcells.run([cell], tmp_path)


CREATE = "CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;"

NOTEBOOK = """# Databricks notebook source
# MAGIC %md
# MAGIC # Title

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.1.1 two statements, the last one shows
# MAGIC CREATE OR REPLACE TABLE Match AS SELECT * FROM parquet.`/Volumes/main/default/soccer/Match.parquet`;
# MAGIC SELECT 2 AS b;

# COMMAND ----------

# 1.1.1 python in the same lesson
n = spark.table("Match").filter("season = '2015/2016'").count()
print(n)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- 1.1.2 a table from a Volume file
# MAGIC CREATE OR REPLACE TABLE League AS SELECT * FROM parquet.`/Volumes/main/default/soccer/League.parquet`;

# COMMAND ----------

# 1.1.3 rows from a select
print([row.name for row in spark.table("League").select("id", "name").collect()])
"""


def test_parse_reads_kind_lesson_and_source() -> None:
    cells = nbcells.parse(NOTEBOOK)
    assert [(c.kind, c.lesson) for c in cells] == [
        ("md", ""),
        ("sql", "1.1.1"),
        ("python", "1.1.1"),
        ("sql", "1.1.2"),
        ("python", "1.1.3"),
    ]
    assert cells[1].source.startswith("-- 1.1.1") and "MAGIC" not in cells[1].source


def test_run_prints_one_section_per_lesson() -> None:
    run = nbcells.run(nbcells.parse(NOTEBOOK), FIXTURE)
    assert run.text() == (
        "== 1.1.1\nb\n-\n2\n\n380\n\n== 1.1.2\n(no rows to show)\n\n== 1.1.3\n['England Premier League']\n"
    )
    assert run.namespace["n"] == 380
    assert nbcells.sections(run.text())["1.1.3"] == "['England Premier League']"


def test_wide_and_long_results_are_cut_and_say_so() -> None:
    wide = "# MAGIC %sql\n# MAGIC -- 1.1.1\n# MAGIC " + CREATE + "\n# MAGIC SELECT * FROM Match"
    text = nbcells.run(nbcells.parse(wide), FIXTURE).text()
    assert "... 25 more columns" in text and "... 740 more rows" in text


def test_sql_rounds_halves_up_like_databricks() -> None:
    query = "SELECT round(CAST(4656 AS DOUBLE) / 1920, 2) AS up, round(-0.125, 2) AS down"
    cell = f"# MAGIC %sql\n# MAGIC -- 1.1.1\n# MAGIC {query}"
    assert nbcells.run(nbcells.parse(cell), FIXTURE).text().split()[-2:] == ["2.43", "-0.13"]


def test_a_failing_cell_names_its_lesson() -> None:
    with pytest.raises(RuntimeError, match="lesson 1.1.9"):
        nbcells.run(nbcells.parse("# 1.1.9 breaks\nraise ValueError('no')"), FIXTURE)


def test_a_run_starts_with_no_tables() -> None:
    with pytest.raises(RuntimeError, match="lesson 1.1.1.*Match"):
        nbcells.run(nbcells.parse("# MAGIC %sql\n# MAGIC -- 1.1.1\n# MAGIC SELECT * FROM Match"), FIXTURE)


def test_cli_prints_the_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "nb.py"
    path.write_text(NOTEBOOK)
    assert cli.main(["notebook", str(path), "--data-dir", str(FIXTURE)]) == 0
    assert capsys.readouterr().out.startswith("== 1.1.1\n")


def sql(body: str, data_dir: Path = FIXTURE) -> str:
    return nbcells.run(nbcells.parse(f"# MAGIC %sql\n# MAGIC -- 1.1.1\n# MAGIC {body}"), data_dir).text()


@pytest.mark.parametrize("magic", ["%sql", "%sql\t", "%sql  "])
def test_blanks_after_the_magic_word_change_nothing(magic: str) -> None:
    cells = nbcells.parse(f"# MAGIC {magic}\n# MAGIC -- 1.1.1\n# MAGIC SELECT 7")
    assert cells == [nbcells.Cell("sql", "1.1.1", "-- 1.1.1\nSELECT 7")]


def test_the_lesson_number_may_stand_on_the_magic_line() -> None:
    assert nbcells.parse("# MAGIC %sql  -- 1.1.1\n# MAGIC SELECT 7")[0].lesson == "1.1.1"


def test_sql_on_the_magic_line_is_run_too() -> None:
    cells = nbcells.parse("# MAGIC %sql SELECT * FROM no_such_table\n# MAGIC -- 1.1.1\n")
    with pytest.raises(RuntimeError, match="no_such_table"):
        nbcells.run(cells, FIXTURE)


@pytest.mark.parametrize("query", ["VALUES (7), (8)", "(SELECT 7) UNION ALL (SELECT 8)", "FROM range(7, 9)"])
def test_every_kind_of_query_shows_its_rows(query: str) -> None:
    assert sql(query).splitlines()[-2:] == ["7", "8"]


def test_the_last_statement_decides_what_is_shown() -> None:
    assert sql("SELECT 7; CREATE TABLE t AS SELECT 8") == "== 1.1.1\n(no rows to show)\n"


def test_round_takes_one_argument_too() -> None:
    assert sql("SELECT round(2.5) AS r").splitlines()[-1] == "3"
    assert sql("SELECT round(2.4999999999) AS r").splitlines()[-1] == "2"
    assert sql("SELECT round(CAST(0.49999999999999994 AS DOUBLE)) = 0 AS r").splitlines()[-1] == "True"


def test_a_folder_name_may_hold_a_quote_or_a_backslash(tmp_path: Path) -> None:
    folder = tmp_path / "o'brien \\1"
    folder.symlink_to(FIXTURE.resolve(), target_is_directory=True)
    query = "SELECT count(*) AS n FROM parquet.`/Volumes/main/default/soccer/League.parquet`"
    assert sql(query, folder).splitlines()[-1] == "1"
