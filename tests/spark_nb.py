"""Run a notebook's cells on a real local Spark, for demos that DuckDB cannot run.

Three things differ from Databricks and are swapped here: the Volume folder is a local folder, table names lose
their catalog and schema, and `read_files(path, format => 'x')` becomes Spark's own "x.`path`". A cell marked
"Databricks only" is not run.
"""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path
from typing import Any

from dbx_ds import nbcells, report

VOLUME = "/Volumes/workspace/de_exam_demo/raw"
CATALOG = "workspace.de_exam_demo."
ONLY = "Databricks only"
_READ_FILES = re.compile(r"read_files\('([^']+)', format => '(\w+)'\)")


def show(frame: Any) -> None:
    if not frame.columns:  # CREATE and the like
        return
    rows = [["null" if v is None else str(v) for v in row] for row in frame.collect()]
    print("\n".join(report.table_lines(frame.columns, rows)))


def run(notebook: Path, spark: Any, folder: Path) -> str:
    namespace: dict[str, Any] = {"spark": spark, "display": show}
    outputs = []
    for cell in nbcells.parse(notebook.read_text()):
        if cell.kind not in ("python", "sql") or ONLY in cell.source.partition("\n")[0]:
            continue
        source = _READ_FILES.sub(r"\2.`\1`", cell.source).replace(VOLUME, str(folder)).replace(CATALOG, "")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            if cell.kind == "python":
                exec(compile(source, f"lesson {cell.lesson}", "exec"), namespace)  # noqa: S102
            else:
                show(spark.sql(source.strip().rstrip(";")))
        if cell.lesson:
            outputs.append((cell.lesson, out.getvalue()))
    return nbcells.Run(outputs, namespace).text()
