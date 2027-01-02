"""Plant a fault in a contract, a course test, a notebook or a guide: test_demo_contracts.py must name it."""

import json
import re
import sys
import time
import zlib
from functools import partial
from pathlib import Path
from typing import Any

import duckdb
import pytest

from tests import observe, test_course4_demos
from tests import test_demo_contracts as rules
from tests.conftest import REPO

FIXTURE_TEST = "test_output_on_the_fixture_is_the_committed_output"
GUIDE_TEST = "test_guide_covers_every_demo_and_says_where_it_ran"
COURSE_1, COURSE_2 = "tests/test_course1.py", "tests/test_course2_demos.py"
COURSE_9_CHECKS = "tests/test_course9_demos.py::test_the_guide_has_a_check_and_a_reset_for_every_lesson"


def demos(number: int) -> dict[str, tuple[str, rules.Demo]]:
    """Lesson: its kind and its entry."""
    return {d["lesson"]: (kind, d) for kind, all_ in rules.listed(number).items() if kind != "course" for d in all_}


# A wrong entry

ENTRIES: list[tuple[int, str, dict[str, Any], str]] = [  # course, lesson, the change, what is said
    (1, "2.1.3", {"junk": "x"}, "the fields of output_tested are"),
    (1, "2.1.3", {"tests": []}, "the fields of output_tested are"),
    (1, "2.1.3", {"cell": "notebooks/course1_databricks_from_zero.py#2.1.4"}, "its place is"),
    (1, "2.1.3", {"cell": "notebooks/course2_statistics_from_zero.py#2.1.3"}, "its place is"),
    (1, "2.1.2", {"section": "docs/course1/RUN-ON-DATABRICKS.md#9.9.9"}, "its place is"),
    (1, "2.1.3", {"output": "expected/course1_fixture.txt#2.1.4"}, "its output is"),
    (1, "2.1.3", {"output": "expected/course2_fixture.txt#2.1.3"}, "its output is"),
    (1, "2.1.3", {"tests": [f"{COURSE_2}::{FIXTURE_TEST}"]}, "is not a test of this course"),
    (1, "2.1.3", {"tests": [f"{COURSE_1}::{FIXTURE_TEST}", f"{COURSE_2}::{FIXTURE_TEST}"]}, "is not a test of this"),
    (1, "2.1.3", {"tests": [f"{COURSE_1}::test_that_is_not_there"]}, "is not a test of this course"),
    (1, "2.1.3", {"tests": [f"{COURSE_1}::_run"]}, "is not a test of this course"),
    (1, "2.1.3", {"tests": [f"{COURSE_1}::{rules.FULL_TEST}"]}, "can be skipped or does not pass"),
    (
        1,
        "2.1.3",
        {"tests": [f"{COURSE_1}::{GUIDE_TEST}"]},
        "no cited test was seen",
    ),
    (
        1,
        "2.2.2",
        {"tests": [f"{COURSE_1}::test_python_answers_equal_the_sql_answers"]},
        "does not notice when the demo",
    ),
    (4, "1.2.5", {"output": "expected/course4_3.1.3.txt"}, "its output is"),
    (9, "2.3.1", {"output": "expected/course9_spark.txt#2.3.3"}, "its output is"),
    (9, "3.4.4", {"tests": [COURSE_9_CHECKS]}, "does not notice when the demo"),
    (10, "2.2.2", {"ran_on": "2026-12-30"}, "the run was on 2026-12-31"),
    (10, "2.2.2", {"tests": [f"{COURSE_2}::{FIXTURE_TEST}"]}, "is not a test of this course"),
]


@pytest.mark.parametrize(("number", "lesson", "change", "said"), ENTRIES)
def test_a_wrong_entry_is_refused(
    copy: observe.Copy, number: int, lesson: str, change: dict[str, Any], said: str
) -> None:
    kind, demo = demos(number)[lesson]
    course = rules.Course(copy, number)
    assert rules.demo_problems(course, kind, demo) == []
    assert any(said in problem for problem in rules.demo_problems(course, kind, {**demo, **change}))


def test_a_wrong_list_is_refused(copy: observe.Copy) -> None:
    def said(change: Any) -> list[str]:
        entry = rules.listed(1)
        change(entry)
        return rules.problems(copy, 1, entry)

    assert said(lambda e: e["output_tested"].pop(0)) == ["2.1.3: missing"]
    assert said(lambda e: e["page_steps"].append(e["page_steps"][0])) == ["2.1.2: listed 2 times"]
    assert "9.9.9: not a demo" in said(lambda e: e["page_steps"].append({**e["page_steps"][0], "lesson": "9.9.9"}))
    assert said(lambda e: e.update(course=2)) == ["course 2 in the list of course 1"]
    assert said(lambda e: e.update(trust_me=[])) == ["trust_me: not a kind of evidence"]
    with pytest.raises(AssertionError, match="a key is given twice"):
        json.loads('{"course": 1, "course": 1}', object_pairs_hook=rules.no_repeats)


# A demo called another kind than it is


def relabelled(course: rules.Course, demo: rules.Demo, kind: str, tests: list[str]) -> rules.Demo:
    """The best entry of another kind that one could write for a demo."""
    cells = course.cells(demo["lesson"])
    values = {
        "cell": f"{course.notebook}#{demo['lesson']}",
        "section": f"{course.guide}#{demo['lesson']}",
        "output": course.output(demo["lesson"], kind),
        "ran_on": "2026-12-31",
    }
    fields = rules.KINDS[kind][1] - {"cell", "section"} | {"cell" if cells else "section"}
    return {"lesson": demo["lesson"], "tests": tests, **{name: values[name] for name in fields}}


@pytest.mark.parametrize("number", rules.DEMOS)
def test_no_demo_passes_as_another_kind(copy: observe.Copy, number: int) -> None:
    """With its own tests, with a test that does give the other kind, and with none."""
    strong = {kind: d["tests"] for n in rules.DEMOS for kind, d in demos(n).values()}
    course = rules.Course(copy, number)
    for lesson, (kind, demo) in demos(number).items():
        for other in rules.KINDS:
            own = rules.demo_problems(course, other, relabelled(course, demo, other, demo["tests"]))
            assert (f"{lesson}: is {kind}, not {other}" in own) == (other != kind)
            if other in rules.TESTED and other != kind:  # seen from the tests too, not only from the files
                assert f"{lesson}: no cited test was seen to give {other}" in own
            for tests in ([], strong.get(other, [])) if other != kind else ():
                entry = relabelled(course, demo, other, tests)
                assert f"{lesson}: is {kind}, not {other}" in rules.demo_problems(course, other, entry)


# A course test that proves less than the contract says


def body(text: str, name: str, lines: str) -> str:
    """The test file with another body for one test."""
    old = re.compile(rf"(^def {name}\(.*\) -> None:\n)(?:(?:    .*)?\n)+", re.M)
    made, n = old.subn(lambda m: f"{m[1]}{lines}\n\n\n", text)
    assert n == 1
    return made


COMPARES = '    assert _run(FIXTURE).text() == (REPO / "expected" / "course1_fixture.txt").read_text()\n'
KEPT = """    import zlib

    kept = (REPO / "expected" / "course1_fixture.txt").read_text()
    code = NOTEBOOK.read_text()
"""
RUNS = f"{KEPT}    shown = _run(FIXTURE).text()\n"
SAME_LENGTH = "    assert shown.count('\\n') == kept.count('\\n')"
CRC = zlib.crc32((REPO / "expected" / "course1_fixture.txt").read_bytes())
CODE = zlib.crc32((REPO / "notebooks" / "course1_databricks_from_zero.py").read_bytes())


def part(lines: str) -> str:
    """Run the cells; compare the number of lines and these lines of lesson 2.3.4."""
    return f"""{RUNS}    some, right = (nbcells.sections(text)["2.3.4"].splitlines()[{lines}] for text in (shown, kept))
{SAME_LENGTH} and some == right"""


TOO_LITTLE = {
    "2.3.4": [
        # runs nothing, and looks for the lines that a check adds: as they are, in the code without comments, every one
        f"""{KEPT}    assert 'print("added")' not in code and "SELECT 'added' AS added" not in code
    assert "added" not in kept""",
        KEPT
        + r"""    code = re.sub(r"(?m)^(?:# MAGIC )?--.*$|^#(?! MAGIC).*$", "", code)
    assert "added" not in kept and "added" not in code""",
        f"""{KEPT}    assert not re.search("print..added|SELECT .added|another value|the middle", code)
    assert zlib.crc32(kept.encode()) == {CRC}""",
        # runs the cells and compares their number of lines; the same, and knows one of the two texts
        RUNS + SAME_LENGTH,
        f"{RUNS}{SAME_LENGTH} and zlib.crc32(kept.encode()) == {CRC}",
        f"{RUNS}{SAME_LENGTH} and zlib.crc32(shown.encode()) == {CRC}",
        # the same three, and compares the last line of the lesson, or every line but the last
        part("-1:"),
        f"{part('-1:')} and zlib.crc32(kept.encode()) == {CRC}",
        f"{part('-1:')} and zlib.crc32(shown.encode()) == {CRC}",
        f"{part(':-1')} and zlib.crc32(kept.encode()) == {CRC}",
        f"{part(':-1')} and zlib.crc32(shown.encode()) == {CRC}",
        # misses a line that only the expected file has
        f"{RUNS}    assert set(shown.splitlines()) <= set(kept.splitlines())",
        # runs the cells and compares their code
        f"{RUNS}    assert shown and zlib.crc32(code.encode()) == {CODE} and zlib.crc32(kept.encode()) == {CRC}",
    ],
    # misses a line that only the cells show
    "3.1.4": [f"{RUNS}    assert set(kept.splitlines()) <= set(shown.splitlines())"],
}
WEAK_TESTS = [  # the lesson asked about, the change to the test file of course 1, what is said
    ("2.1.3", lambda t: t.replace(f"def {FIXTURE_TEST}", f"@pytest.mark.skip\ndef {FIXTURE_TEST}"), "can be skipped"),
    ("2.1.3", lambda t: t.replace(f"def {FIXTURE_TEST}", f"@pytest.mark.xfail\ndef {FIXTURE_TEST}"), "can be skipped"),
    ("2.1.3", lambda t: t + '\npytestmark = pytest.mark.skip(reason="later")\n', "can be skipped"),
    ("2.1.3", lambda t: t + '\npytestmark = pytest.mark.skipif(False, reason="not here")\n', "can be skipped"),
    ("2.1.3", lambda t: body(t, FIXTURE_TEST, '    pytest.skip("later")'), "can be skipped"),
    (
        "2.1.3",
        lambda t: body(t, FIXTURE_TEST, '    if not REPO:\n        pytest.skip("x")\n' + COMPARES),
        "can be skipped",
    ),
    ("2.1.3", lambda t: body(t, FIXTURE_TEST, "    assert False"), "does not pass"),
    # runs the cells and compares nothing
    ("2.1.3", lambda t: body(t, FIXTURE_TEST, "    assert _run(FIXTURE).text()"), "no cited test was seen to give"),
    # looks at what the cells show and not at the expected file
    (
        "2.1.3",
        lambda t: body(t, FIXTURE_TEST, '    assert "added" not in _run(FIXTURE).text()'),
        "no cited test was seen to give",
    ),
    # compares every lesson but one
    (
        "2.1.3",
        lambda t: body(
            t,
            FIXTURE_TEST,
            "    made, kept = (nbcells.sections(x) for x in (_run(FIXTURE).text(), "
            '(REPO / "expected" / "course1_fixture.txt").read_text()))\n'
            '    assert made.pop("2.1.3") and kept.pop("2.1.3") and made == kept',
        ),
        "no cited test was seen to give",
    ),
    # sees the last cell of the lesson only
    (
        "2.2.2",
        lambda t: body(
            t,
            FIXTURE_TEST,
            '    kept = (REPO / "expected" / "course1_fixture.txt").read_text()\n'
            '    assert dict(_run(FIXTURE).outputs)["2.2.2"] in kept and "added" not in kept',
        ),
        "no cited test was seen to give",
    ),
    # reads the cells and the expected file, runs nothing
    (
        "2.1.3",
        lambda t: body(
            t,
            FIXTURE_TEST,
            '    kept = (REPO / "expected" / "course1_fixture.txt").read_text()\n'
            '    assert "added" not in kept and "added" not in NOTEBOOK.read_text()',
        ),
        "no cited test was seen to give",
    ),
    *(
        (lesson, partial(body, name=FIXTURE_TEST, lines=lines), "no cited test was seen to give")
        for lesson, all_ in TOO_LITTLE.items()
        for lines in all_
    ),
]


@pytest.mark.parametrize(("lesson", "change", "said"), WEAK_TESTS)
def test_a_weak_course_test_is_refused(copy: observe.Copy, lesson: str, change: Any, said: str) -> None:
    course = rules.Course(copy, 1)
    with copy.planted((COURSE_1, change(course.text(COURSE_1)))):
        found = rules.demo_problems(course, *demos(1)[lesson])
    assert any(said in problem for problem in found)
    assert ("does not pass" in said or "skip" in said) == any("does not pass" in problem for problem in found)


FILE = '(REPO / "expected" / f"course4_{lesson}.txt").read_text()'
NAMES = f"assert names == {FILE}"
LISTED = (REPO / "expected" / "course4_1.2.5.txt").read_text()
ON_SPARK = 'assert spark_nb.run(NOTEBOOK, spark, tmp_path / "raw") == EXPECTED.read_text()'


def lines_only(line: str) -> str:
    """Compare the number of lines and nothing else."""
    return line.replace(" == ", '.count("\\n") == ') + '.count("\\n")'


def some_names(lines: str) -> str:
    """Compare the number of lines and these lines."""
    return f"{lines_only(NAMES)} and names.splitlines()[{lines}] == {FILE}.splitlines()[{lines}]"


@pytest.mark.parametrize(
    ("number", "lesson", "old", "new", "said"),
    [
        (4, "1.2.5", "assert names == ", 'assert "added" not in ', "seen to give command_tested"),
        (4, "1.2.5", "assert names == ", "assert len(names) > 1 or names == ", "seen to give command_tested"),
        (4, "1.2.5", NAMES, NAMES.replace("==", "in"), "seen to give command_tested"),
        (4, "1.3.6", "assert shown == ", "assert len(shown) > 1 or shown == ", "seen to give command_tested"),
        (4, "1.2.5", NAMES, lines_only(NAMES), "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{lines_only(NAMES)} and names == {LISTED!r}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{lines_only(NAMES)} and {FILE} == {LISTED!r}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"if names.strip():\n        {NAMES}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"assert {FILE} in names", "seen to give command_tested"),
        (4, "1.2.5", NAMES, some_names("-1:"), "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{some_names('-1:')} and {FILE} == {LISTED!r}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{some_names(':-1')} and {FILE} == {LISTED!r}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{some_names(':1')} and names == {LISTED!r}", "seen to give command_tested"),
        (4, "1.2.5", NAMES, f"{some_names('1:')} and names == {LISTED!r}", "seen to give command_tested"),
        (9, "2.3.1", ON_SPARK, lines_only(ON_SPARK), "seen to give local_spark_run"),
        (9, "2.3.1", "assert spark_nb.run(NOTEBOOK, spark, ", "assert spark_nb.run(NOTEBOOK, spark, ", ""),
        (9, "2.3.1", ' / "raw") == EXPECTED.read_text()', ' / "raw")', "seen to give local_spark_run"),
    ],
)
def test_a_weak_command_or_spark_test_is_refused(
    copy: observe.Copy, number: int, lesson: str, old: str, new: str, said: str
) -> None:
    course = rules.Course(copy, number)
    text = course.text(course.tests)
    assert text.count(old) == 1
    with copy.planted((course.tests, text.replace(old, new))):
        found = rules.demo_problems(course, *demos(number)[lesson])
    assert any(said in problem for problem in found) if said else found == []
    assert not any("does not pass" in problem for problem in found)


def test_a_test_that_only_parses_the_cells_gives_no_output(copy: observe.Copy) -> None:
    """A hand run stays a hand run when a new test counts the prints of its cell and the lines of its record."""
    course = rules.Course(copy, 10)
    new = """

def test_the_record_has_a_line_for_every_print() -> None:
    calls = [node for node in ast.walk(ast.parse(source("3.3.1"))) if isinstance(node, ast.Call)]
    assert sum(getattr(call.func, "id", "") == "print" for call in calls) == len(SHOWN["3.3.1"].splitlines())
"""
    cited = [f"{course.tests}::test_the_record_has_a_line_for_every_print"]
    with copy.planted((course.tests, course.text(course.tests) + new)):
        assert copy.look((cited[0],)).outcomes == {cited[0].partition("::")[2]: "passed"}
        entry = relabelled(course, demos(10)["3.3.1"][1], "output_tested", cited)
        assert rules.demo_problems(course, "output_tested", entry) == [
            "3.3.1: is hand_run, not output_tested",
            "3.3.1: no cited test was seen to give output_tested",
        ]


# A demo that the contract does not know


def test_a_new_cell_or_output_needs_an_entry(copy: observe.Copy, monkeypatch: pytest.MonkeyPatch) -> None:
    course = rules.Course(copy, 1)
    cell = (course.notebook, course.text(course.notebook) + "\n# COMMAND ----------\n\n# 3.1.6 new\nprint(1)\n")
    output = (course.expected("fixture"), course.text(course.expected("fixture")) + "\n== 3.1.6\n1\n")
    said = ["3.1.6: has a cell or an output and is no demo"]
    for edits in ([cell], [output]):
        with copy.planted(*edits):
            assert rules.cell_problems(course) == said
    with copy.planted(cell, output):  # in the list of problems of the course, too
        assert said[0] in rules.problems(copy, 1, rules.listed(1))
    monkeypatch.setitem(rules.NO_DEMO, 1, ["2.1.3", "9.9.9"])
    assert rules.cell_problems(course) == [f"{lesson}: does not belong in NO_DEMO" for lesson in ("2.1.3", "9.9.9")]


@pytest.mark.parametrize(
    ("new", "said"),
    [
        (
            "python -m pytest tests/test_mvp.py -v",
            ["1.2.5: no cited test starts `python -m pytest tests/test_mvp.py -v`"],
        ),
        ("make test", ["1.2.5: the guide shows no command"]),
    ],
)
def test_a_guide_with_another_command_is_refused(copy: observe.Copy, new: str, said: list[str]) -> None:
    course = rules.Course(copy, 4)
    text = course.text(course.guide)
    with copy.planted((course.guide, text.replace("python -m pytest tests/test_elo.py -v", new))):
        assert rules.demo_problems(course, *demos(4)["1.2.5"]) == said


def test_a_guide_with_another_rust_command_is_refused(copy: observe.Copy) -> None:
    course = rules.Course(copy, 4)
    shown = test_course4_demos.RUST["1.3.6"]
    other = shown.replace("scaling", "year")
    with copy.planted((course.guide, course.text(course.guide).replace(shown, other))):
        assert rules.demo_problems(course, *demos(4)["1.3.6"]) == [f"1.3.6: no cited test starts `{other}`"]


@pytest.mark.parametrize(
    ("number", "lesson", "what"),
    [
        (1, "2.1.3", "fixture"),
        (4, "1.2.5", "1.2.5"),
        (10, "3.4.3", "databricks"),
    ],
)
def test_an_output_that_is_gone_is_refused(copy: observe.Copy, number: int, lesson: str, what: str) -> None:
    course = rules.Course(copy, number)
    kind, demo = demos(number)[lesson]
    left = observe.drop_section(course.text(course.expected(what)), lesson) if what != lesson else ""
    with copy.planted((course.expected(what), left)):
        assert f"{lesson}: no such output: {demo['output']}" in rules.demo_problems(course, kind, demo)


# A contract file that says something else than its list


@pytest.mark.parametrize(
    ("old", "new", "said"),
    [
        ("13 demos: 10 whose", "13 demos: 11 whose", "the description counts"),
        ("demos/course1.json}", "demos/course2.json}", "not there: entity"),
        ('"ont:PageStepsDemo"', '"ont:HandRunDemo"', "not there: vocabulary"),
        ('"ont:PageStepsDemo"', '"ont:PageStepsDemo", hand_run: "ont:HandRunDemo"', "not there: vocabulary"),
    ],
)
def test_a_wrong_contract_is_refused(old: str, new: str, said: str) -> None:
    text = (rules.CONTRACTS / "course1-demos-v1.yaml").read_text()
    assert old in text
    assert any(said in p for p in rules.contract_problems(1, text.replace(old, new), rules.listed(1)))


RUST_TEST = "cargo test --manifest-path crates/valencia-big-o/Cargo.toml --test {} -- --exact {}"
GOOD_RUST = RUST_TEST.format("complexity", "counts_grow_as_their_classes_say")


@pytest.mark.parametrize(
    ("test", "said"),
    [
        (GOOD_RUST, ""),
        (RUST_TEST.format("complexity", "a_test_that_is_not_there"), "no such test"),
        (RUST_TEST.format("complexity", "counts_grow"), "no such test"),
        (RUST_TEST.format("complexity", "records"), "no such test"),  # a function, and no test
        (RUST_TEST.format("nothing", "counts_grow_as_their_classes_say"), "no such test"),
        (RUST_TEST.format("browser", "every_control_works_with_the_mouse"), "no such test"),
        (
            GOOD_RUST.replace("big-o/", "other/"),
            "no such test",
        ),
        ("cargo test --test complexity", "not understood"),
        (GOOD_RUST + " --ignored", "not understood"),
    ],
)
def test_a_rust_falsification_test_exists_and_is_not_ignored(test: str, said: str) -> None:
    text = f'falsification_tests:\n  - id: F-1\n    rule: "r"\n    test: "{test}"\n'
    found = rules.falsification_problems(text)
    assert any(said in problem for problem in found) if said else found == []


GHOST = "#[test]\nfn ghost() {\n    assert_eq!(1, 1);\n}\n"
HIDDEN = {  # ways in which a Rust test is written down and does not run
    "ignored": f"#[ignore]\n{GHOST}",
    "ignored_above_a_comment": f"#[ignore]\n/// what it checks\n{GHOST}",
    "ignored_above_a_blank_line": f"#[ignore]\n\n{GHOST}",
    "left_out": f"#[cfg(any())]\n/// what it checks\n{GHOST}",
    "ignored_by_a_condition": f"#[cfg_attr(all(), ignore)]\n/// what it checks\n{GHOST}",
    "file_left_out": f"#![cfg(any())]\n\n{GHOST}",
    "commented_out": f"/*\n\n{GHOST}*/\n",
}


def ghost_repo(root: Path, crate: str = "valencia-big-o") -> None:
    """A repo with the real Makefile and one small crate, with a test file for each way above and a plain one."""
    (root / "Makefile").write_text((REPO / "Makefile").read_text())
    (root / "crates" / crate / "tests").mkdir(parents=True)
    (root / "crates" / crate / "Cargo.toml").write_text(
        '[package]\nname = "ghost"\nversion = "0.1.0"\nedition = "2021"\n'
    )
    for name, text in {"plain": GHOST, **HIDDEN}.items():
        (root / "crates" / crate / "tests" / f"{name}.rs").write_text(text)


@pytest.mark.parametrize("file", ["plain", *HIDDEN])
def test_a_rust_test_that_does_not_run_cannot_be_cited(
    file: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ghost_repo(tmp_path)
    monkeypatch.setattr(rules, "REPO", tmp_path)
    assert rules.solid(RUST_TEST.format(file, "ghost")) == (file == "plain")


def test_a_rust_test_of_a_crate_that_is_not_built_cannot_be_cited(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ghost_repo(tmp_path, "other")
    monkeypatch.setattr(rules, "REPO", tmp_path)
    assert not rules.solid(RUST_TEST.format("plain", "ghost").replace("valencia-big-o", "other"))


@pytest.mark.rust
def test_cargo_shows_that_a_hidden_test_did_not_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ghost_repo(tmp_path)
    (tmp_path / "crates" / "valencia-big-o" / "tests" / "broken.rs").write_text(GHOST.replace("(1, 1)", "(1, 2)"))
    monkeypatch.setattr(rules, "REPO", tmp_path)
    ran = [file for file in ("plain", "broken", *HIDDEN) if rules.ran_once(RUST_TEST.format(file, "ghost"))]
    assert ran == ["plain"]
    assert not rules.ran_once(RUST_TEST.format("plain", "gho"))


def test_a_kind_without_a_closed_shape_is_refused() -> None:
    evidence, ontology = ((rules.CONTRACTS / n).read_text() for n in ("demo-evidence-v1.yaml", "ontology.yaml"))
    opened = evidence.replace("targetClass: ont:PageStepsDemo\n    closed: true", "targetClass: ont:PageStepsDemo")
    assert [p.partition(":")[0] for p in rules.shape_problems(opened, ontology)] == ["closed shapes"]
    assert rules.shape_problems(evidence.replace("page_steps; each", "trust_me; each"), ontology) != []
    assert rules.shape_problems(evidence, ontology.replace("  PageStepsDemo:", "  Page:")) != []


GOOD = "tests/test_elo.py::test_rating_points_are_conserved"


@pytest.mark.parametrize(
    ("line", "said"),
    [
        ("test: pytest tests/test_nothing.py::test_that_is_not_there", "not understood"),
        ("test: 'pytest tests/test_nothing.py::test_that_is_not_there'", "not understood"),
        ('tests: "pytest tests/test_nothing.py::test_that_is_not_there"', "not understood"),
        ('if_fails: "no test here"', "an entry without one test"),
        ('test: "pytest tests/test_nothing.py::test_that_is_not_there"', "no such test"),
        ('test: "pytest tests/test_elo.py::test_that_is_not_there"', "no such test"),
        (f'test: "pytest {COURSE_1}::{rules.FULL_TEST}"', "it can be skipped"),
        ('test: "pytest tests/test_demo_contracts.py::test_the_run_guide_has_the_same_demos[7]"', "no such test"),
        (f'test: "pytest {GOOD}[1]"', "no such test"),
    ],
)
def test_a_falsification_test_that_is_not_there_is_refused(line: str, said: str) -> None:
    text = f'falsification_tests:\n  - id: F-1\n    rule: "r"\n    test: "pytest {GOOD}"\n'
    assert rules.falsification_problems(text) == []
    assert any(said in p for p in rules.falsification_problems(text.replace(f'test: "pytest {GOOD}"', line)))
    later = text + "# added later\n" + text.partition("\n")[2].replace(GOOD, "tests/test_nothing.py::test_x")
    assert "no such test, or it can be skipped: tests/test_nothing.py::test_x" in rules.falsification_problems(later)
    for comment in ("  # a comment", "    # - id: F-0", "# - id: F-0"):
        assert rules.falsification_problems(text.replace("    rule", f"{comment}\n    rule")) == []
    assert rules.falsification_problems(text + "\nnotes:\n  any: thing\n") == []
    assert rules.falsification_problems("equations:\n") == ["no falsification tests"]
    assert rules.falsification_problems(text.replace("  - id", "- id")) != []


@pytest.mark.parametrize(
    ("top", "line"),
    [
        ('pytest.importorskip("not_there")', "assert True"),
        ('spark = pytest.importorskip("not_there")', "assert True"),
        ('if not shutil.which("java"):\n    pytest.skip("no java", allow_module_level=True)', "assert True"),
        ("from pytest import skip", 'skip("later")'),
        ("", 'from pytest import skip as later\n    later("x")'),
        ('from pytest import importorskip\n\nimportorskip("not_there")', "assert True"),
        ("", 'pytest.xfail("later")'),
    ],
)
def test_a_falsification_test_that_never_runs_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, top: str, line: str
) -> None:
    (tmp_path / "test_x.py").write_text(f"import pytest\n\n{top}\n\n\ndef test_x() -> None:\n    {line}\n")
    words = '"""Do not write pytest.skip, or: from pytest import skip."""'
    (tmp_path / "test_y.py").write_text(f"TEXT = {words}\n\n\ndef test_x() -> None:\n    {words}\n    assert TEXT\n")
    monkeypatch.setattr(rules, "REPO", tmp_path)
    assert rules.solid("test_y.py::test_x") and not rules.solid("test_x.py::test_x")


def threads_now(wanted: int) -> int:
    """A thread of a closed connection can take a moment to end: wait for that, one second at most."""
    for _ in range(100):
        n = len(list(Path("/proc/self/task").iterdir()))
        if n <= wanted:
            break
        time.sleep(0.01)
    return n


@pytest.mark.skipif(not Path("/proc/self/task").exists(), reason="counts threads the Linux way")
def test_a_look_leaves_no_connection_and_no_thread_behind(copy: observe.Copy) -> None:
    """Each look at Course 2 opens three connections. Left open, they gave thousands of threads in one run."""
    course = rules.Course(copy, 2)
    text, threads = course.text(COURSE_2), []
    one = "con.execute(\"SELECT current_setting('threads')\").fetchone() == (1,)"
    for i in range(6):
        ends = "    assert False" if i % 2 else f"    assert {one}"
        new = f"\n\ndef test_opens(con: duckdb.DuckDBPyConnection) -> None:\n    data.connect(FIXTURE)  # {i}\n{ends}\n"
        with copy.planted((COURSE_2, text + new)):
            assert copy.look((COURSE_2,)).outcomes["test_opens"] == ("failed" if i % 2 else "passed")
        threads.append(threads_now(threads[0] if threads else 0))
        assert len(copy.opened) >= 3
        for con in copy.opened:
            with pytest.raises(duckdb.ConnectionException):
                con.execute("SELECT 1")
    assert max(threads) <= threads[0], threads
    with duckdb.connect(config=observe.fewest_threads()):
        assert threads_now(threads[0] + 2) <= threads[0] + 2


def test_a_look_never_sees_the_full_database(copy: observe.Copy, monkeypatch: pytest.MonkeyPatch) -> None:
    """CI has none, so a test that needs it must not pass here on a machine that has it."""
    monkeypatch.setenv("DBX_DS_FULL", str(REPO / "data" / "fixture"))
    with copy.planted((COURSE_1, copy.root.joinpath(COURSE_1).read_text())):
        assert copy.look((COURSE_1,)).outcomes[rules.FULL_TEST] == "skipped"


def test_code_that_runs_in_the_names_of_the_test_is_seen(copy: observe.Copy) -> None:
    text = copy.root.joinpath(COURSE_1).read_text()
    with copy.planted((COURSE_1, body(text, FIXTURE_TEST, '    exec("assert FIXTURE")'))):
        seen = copy.look((f"{COURSE_1}::{FIXTURE_TEST}",))
    assert seen.outcomes[FIXTURE_TEST] == "passed" and "assert FIXTURE" in seen.cells


@pytest.mark.parametrize("text", ["", "\n", "---\n", "a_b\n---\n", "1\n2\n3\n", "x\n"])
def test_another_value_has_the_same_number_of_lines(text: str) -> None:
    for middle in (False, True):
        new = observe.another_value(text, middle)
        assert (
            new != text
            and new.count("\n") == text.count("\n")
            and len(new.splitlines()) == len(text.splitlines() or [1])
        )


def test_another_value_is_shown_as_it_is_in_a_command_and_only_when_a_cell_ends_with_the_line(
    copy: observe.Copy,
) -> None:
    line = r"C:\temp\1"
    told = (re.escape(line), observe.another_value(line))
    command = copy._in_terminal(observe.Seen(), told)
    assert command([sys.executable, "-c", f"print({line!r})"], capture_output=True, text=True).stdout == "C:\\temp\\2\n"
    for source, shown in {
        "# 1.1.1 a\n# another value\nprint(1)": "1\n",
        "# 1.1.1 a\n# the middle value\nprint(1)": "1\n",
        "# 1.1.1 a\nprint(1)\n# another value": "2\n",
        "# 1.1.1 a\nprint(1)\n# another value\n# 1.1.1 b\nprint()": "2\n",  # a test can join the cells of a lesson
    }.items():
        assert observe._changed("1\n", source, "python") == shown


def test_a_change_of_the_same_length_is_seen(copy: observe.Copy) -> None:
    """Python keeps the compiled file when its size and its time, in seconds, are the same."""
    text, seen = copy.root.joinpath(COURSE_1).read_text(), []
    for line in ("    assert 1 == 1", "    assert 1 == 2", "    assert 2 == 2"):
        with copy.planted((COURSE_1, body(text, FIXTURE_TEST, line))):
            seen.append(copy.look((f"{COURSE_1}::{FIXTURE_TEST}",)).outcomes[FIXTURE_TEST])
    assert seen == ["passed", "failed", "passed"]


def test_the_copy_is_put_back(copy: observe.Copy) -> None:
    """A change that stayed in the copy would spoil what is seen after it."""
    for name in ("notebooks", "docs", "expected", "tests"):
        for path in (REPO / name).rglob("*.*"):
            if path.is_file() and path.suffix != ".pyc":
                assert (copy.root / path.relative_to(REPO)).read_bytes() == path.read_bytes(), path
