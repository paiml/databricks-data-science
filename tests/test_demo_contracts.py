"""The contracts list every lesson demo once, with evidence that is there and is of the kind it says.

The demos come from the course tests and the run guides. What a cited test is worth is watched, not read: `observe`
changes the demo in a copy of the repo and the test must fail. That stops honest mistakes and easy overclaims, not a
test written on purpose to deceive. pv checks the form of an entry with the shapes of
demo-evidence-v1.yaml, in a CI job of its own. This file checks the form as well, so `make gate` needs no pv, but leaves
out the rules for `note`, which only pv checks: at most one, ending in a full stop.
"""

import ast
import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable
from functools import cache
from typing import Any

import pytest

from tests import (
    observe,
    test_course1,
    test_course2_demos,
    test_course3_demos,
    test_course4_demos,
    test_course5_demos,
    test_course9_demos,
    test_course10_demos,
    test_course11_demos,
)
from tests.conftest import REPO

DEMOS = {
    1: test_course1.DEMOS,
    2: test_course2_demos.DEMOS,
    3: test_course3_demos.DEMOS,
    4: [*test_course4_demos.CELLS, *test_course4_demos.COMMANDS, *test_course4_demos.RUST],
    5: test_course5_demos.DEMOS,
    9: test_course9_demos.DEMOS,
    10: test_course10_demos.DEMOS,
    11: test_course11_demos.DEMOS,
}
NO_DEMO = {  # lessons with a cell that are not filmed; a new cell is a demo or goes here
    2: "1.1.5 1.2.3 1.3.2 1.3.3 2.1.2 2.2.3 2.2.5 2.3.2 2.3.5 3.1.4".split(),
    3: "1.2.3 1.3.2 1.3.4 1.3.5 2.1.3 2.2.2 2.2.4 2.3.4 3.1.4".split(),
    4: "1.3.4 1.3.5 2.2.4".split(),
}
KINDS = {  # kind: its class in the ontology, and the fields of an entry beside `lesson`, `tests` and a `note`
    "output_tested": ("OutputTestedDemo", {"cell", "output"}),
    "command_tested": ("CommandTestedDemo", {"section", "output"}),
    "local_spark_run": ("LocalSparkDemo", {"cell", "output"}),
    "hand_run": ("HandRunDemo", {"cell", "output", "ran_on"}),
    "page_steps": ("PageStepsDemo", {"section"}),
}
TESTED = ("output_tested", "command_tested", "local_spark_run")
CONTRACTS = REPO / "contracts"
FULL_TEST = "test_output_on_the_full_database_is_the_committed_output"
Demo = dict[str, Any]


# What the repo says about a demo


def no_repeats(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A key given twice would hide the first list."""
    assert len(dict(pairs)) == len(pairs), "a key is given twice"
    return dict(pairs)


def listed(course: int) -> dict[str, Any]:
    text = (CONTRACTS / f"demos/course{course}.json").read_text()
    made: dict[str, Any] = json.loads(text, object_pairs_hook=no_repeats)
    return made


class Course:
    """The files of one course, in the copy."""

    def __init__(self, copy: observe.Copy, number: int) -> None:
        self.copy, self.number, self.root = copy, number, copy.root
        (path,) = (self.root / "notebooks").glob(f"course{number}_*")
        self.notebook = f"notebooks/{path.name}"
        self.guide = f"docs/course{number}/RUN-ON-DATABRICKS.md"
        self.tests = f"tests/test_course{number}{'' if number == 1 else '_demos'}.py"

    def text(self, name: str) -> str:
        path = self.root / name
        return path.read_text() if path.is_file() else ""

    def expected(self, what: str) -> str:
        return f"expected/course{self.number}_{what}.txt"

    def sections(self, name: str) -> list[str]:
        return re.findall(r"^(?:==|###) (\d+\.\d+\.\d+)(?![\d.])", self.text(name), flags=re.M)

    def cells(self, lesson: str) -> list[int]:
        cells = observe.parsed(self.text(self.notebook))
        return [i for i, c in enumerate(cells) if c.kind in observe.CODE and c.lesson == lesson]

    def lessons_with_cells(self) -> set[str]:
        cells = observe.parsed(self.text(self.notebook))
        return {c.lesson for c in cells if c.kind in observe.CODE and c.lesson}

    def output(self, lesson: str, kind: str) -> str | None:
        """Where the output of a demo of this kind is, for this course and lesson and no other."""
        recorded = self.expected("databricks")
        if kind == "command_tested":
            return self.expected(lesson)
        if kind == "local_spark_run":
            return f"{self.expected('spark')}#{lesson}"
        if kind == "output_tested":
            tested = self.expected("fixture")
            return f"{tested if self.text(tested) else recorded}#{lesson}"
        return f"{recorded if self.text(recorded) else self.guide}#{lesson}" if kind == "hand_run" else None

    def kind(self, lesson: str) -> str:
        """The kind a demo has, whatever its entry says and whichever tests it cites."""
        if not self.cells(lesson):
            return "command_tested" if self.text(self.expected(lesson)) else "page_steps"
        if lesson in self.sections(self.expected("spark")):
            return "local_spark_run"
        if lesson in self.sections(self.expected("fixture")):
            return "output_tested"
        found = re.findall(r"^def (test_\w+)", self.text(self.tests), re.M)
        seen = lesson in self.sections(self.expected("databricks")) and any(
            self.gives(lesson, name, (self.tests,)) for name in found
        )
        return "output_tested" if seen else "hand_run"

    def gives(self, lesson: str, name: str, tests: tuple[str, ...]) -> str:
        """The kind of evidence a test was seen to give for a lesson; empty when it gives none."""

        def fails(*edits: tuple[str, str], told: observe.Told = None) -> bool:
            return self.copy.look(tests, lesson, edits, told).outcomes.get(name) == "failed"

        seen = self.copy.look(tests, lesson)
        if self.cells(lesson):
            kind = "local_spark_run" if "spark" in seen.ran else "output_tested"
            return kind if self.compares(lesson, kind, fails, seen.cells) else ""
        output, text = self.expected(lesson), self.text(self.expected(lesson))
        lines = text.splitlines()
        told = [
            (re.escape(line), observe.another_value(line))
            for line in {*lines[-1:], *lines[(len(lines) - 1) // 2 :][:1]}
        ]
        told += [("(?s).+", ""), *((re.escape(line), f"{line}\n{observe.another_value(line)}") for line in lines[-1:])]
        heard = "command" in seen.ran and all(fails(told=new) for new in told)
        changed = (f"{text}added\n", observe.another_value(text), observe.another_value(text, middle=True))
        return "command_tested" if text and heard and all(fails((output, new)) for new in changed) else ""

    def compares(self, lesson: str, kind: str, fails: Callable[..., bool], ran: list[str]) -> bool:
        """The test ran the cells, and fails when they show something else or the expected output is changed."""
        output, text = str(self.output(lesson, kind)).partition("#")[0], self.text(self.notebook)
        kept = self.text(output)
        # A test that fails for a comment too reads the cell; it does not compare what the cell shows.
        if not kept or fails((self.notebook, observe.add_to_cells(text, observe.COMMENTS, lambda *_: True))):
            return False

        def watched(n: int) -> bool:
            lines = (observe.PRINTS, observe.VALUES, observe.MIDDLES)
            changed = [observe.add_to_cells(text, new, lambda i, _: i == n) for new in lines]
            source = observe.parsed(text)[n].source
            return any(source in code for code in ran) and all(fails((self.notebook, new)) for new in changed)

        needed = any if kind == "local_spark_run" else all  # its cells marked "Databricks only" do not run
        changed = [observe.change_section(kept, lesson, middle) for middle in (False, True)]
        changed.append(observe.add_to_section(kept, lesson))
        return needed(map(watched, self.cells(lesson))) and all(fails((output, new)) for new in changed)

    def notices(self, lesson: str, name: str, tests: tuple[str, ...]) -> bool:
        """The test fails when the demo is gone or empty: its cells and recorded output, or else its guide section."""
        recorded = [self.expected(what) for what in ("fixture", "spark", "databricks")]
        names = recorded if self.cells(lesson) else [self.guide]
        for cells, section in (
            (observe.hollow_cells, observe.hollow_section),
            (observe.rename_cells, observe.drop_section),
        ):
            edits = [(self.notebook, cells(self.text(self.notebook), lesson))]
            edits += [(n, section(self.text(n), lesson)) for n in names if self.text(n)]
            if self.copy.look(tests, lesson, tuple(edits)).outcomes.get(name) == "failed":
                return True
        return False


SKIPS = {"skip", "skipif", "xfail", "importorskip"}


def names_a_skip(node: ast.AST) -> bool:
    """The code uses or imports one of SKIPS; a text that holds the word does not count."""
    return any(SKIPS & {getattr(part, "attr", ""), getattr(part, "name", "")} for part in ast.walk(node))


@cache
def reach(text: str, name: str) -> str:
    """The text of a test, of the helpers and fixtures it names in its file, and of what skips the whole file."""
    nodes = ast.parse(text).body
    found = {n.name: ast.unparse(n) for n in nodes if isinstance(n, ast.FunctionDef)}
    if not name.startswith("test_") or name not in found:
        return ""
    marks = [ast.unparse(n) for n in nodes if not isinstance(n, ast.FunctionDef | ast.ClassDef) and names_a_skip(n)]
    helpers = [helper for other, helper in found.items() if re.search(rf"\b{other}\b", found[name])]
    return "\n".join([*marks, *helpers])


# What is wrong with an entry


def lesson_problems(course: int, lessons: list[str]) -> list[str]:
    found = [f"{lesson}: missing" for lesson in DEMOS[course] if lesson not in lessons]
    found += [f"{lesson}: not a demo" for lesson in lessons if lesson not in DEMOS[course]]
    return found + [f"{lesson}: listed {n} times" for lesson, n in Counter(lessons).items() if n > 1]


def form_problems(course: Course, kind: str, demo: Demo) -> list[str]:
    lesson, fields, found = demo["lesson"], KINDS[kind][1] | {"lesson", "tests"}, []
    if set(demo) - {"note"} != fields or not demo["tests"]:
        found.append(f"{lesson}: the fields of {kind} are {sorted(fields)}")
    place = f"{course.notebook if course.cells(lesson) else course.guide}#{lesson}"
    if demo.get("cell" if course.cells(lesson) else "section") != place or lesson not in course.sections(course.guide):
        found.append(f"{lesson}: its place is {place}")
    if demo.get("output") != course.output(lesson, kind):
        found.append(f"{lesson}: its output is {course.output(lesson, kind)}")
    if demo.get("ran_on", "2026-12-31") != "2026-12-31":
        found.append(f"{lesson}: the run was on 2026-12-31")
    return found


def output_problems(course: Course, demo: Demo) -> list[str]:
    file, _, section = str(demo.get("output", "")).partition("#")
    there = section in course.sections(file) if section else course.text(file) or not file
    return [] if there else [f"{demo['lesson']}: no such output: {demo['output']}"]


def evidence_problems(course: Course, kind: str, demo: Demo) -> list[str]:
    """What is wrong with the tests an entry cites."""
    lesson, found, given = demo["lesson"], [], set()
    for test in demo["tests"]:
        file, _, name = test.partition("::")
        text = reach(course.text(course.tests), name) if file == course.tests else ""
        if not text:
            found.append(f"{lesson}: {test} is not a test of this course")
            continue
        plain = course.copy.look((test,), lesson)
        if plain.outcomes.get(name) != "passed" or ("spark" not in plain.ran and re.search("skip|xfail", text)):
            found.append(f"{lesson}: {name} can be skipped or does not pass")
        gives = course.gives(lesson, name, (test,))
        given.add(gives)
        if not gives and not course.notices(lesson, name, (test,)):
            found.append(f"{lesson}: {name} does not notice when the demo is gone")
    if kind in TESTED and kind not in given:
        found.append(f"{lesson}: no cited test was seen to give {kind}")
    return found


def command_problems(course: Course, demo: Demo) -> list[str]:
    """Each `python -m` or `cargo run` command that the guide shows for a demo is one that a cited test starts."""
    lesson = demo["lesson"]
    (section,) = re.findall(rf"^### {re.escape(lesson)} .*\n((?:(?!##).*\n?)*)", course.text(course.guide), re.M) or [
        ""
    ]
    started = [c for test in demo["tests"] for c in course.copy.look((test,), lesson).commands]
    shown = re.findall(r"`((?:python -m|cargo run) [^`]+)`", section)
    found = [f"{lesson}: no cited test starts `{c}`" for c in shown if not any(s.startswith(c) for s in started)]
    return found if shown else [f"{lesson}: the guide shows no command"]


def cell_problems(course: Course) -> list[str]:
    """Every lesson with a cell or an expected output is a demo or is named in NO_DEMO, which names nothing else."""
    files = [course.expected(what) for what in ("fixture", "full", "spark", "databricks")]
    seen = course.lessons_with_cells().union(*(course.sections(name) for name in files))
    demos, others = set(DEMOS[course.number]), set(NO_DEMO.get(course.number, []))
    found = [f"{lesson}: has a cell or an output and is no demo" for lesson in sorted(seen - demos - others)]
    return found + [f"{lesson}: does not belong in NO_DEMO" for lesson in sorted(others - seen | others & demos)]


def demo_problems(course: Course, kind: str, demo: Demo) -> list[str]:
    real = course.kind(demo["lesson"])
    found = [f"{demo['lesson']}: is {real}, not {kind}"] * (real != kind)
    found += form_problems(course, kind, demo) + output_problems(course, demo) + evidence_problems(course, kind, demo)
    return found + (command_problems(course, demo) if kind == "command_tested" else [])


def problems(copy: observe.Copy, number: int, entry: dict[str, Any]) -> list[str]:
    """What is wrong with the list of one course."""
    course = Course(copy, number)
    found = [] if entry["course"] == number else [f"course {entry['course']} in the list of course {number}"]
    found += [f"{kind}: not a kind of evidence" for kind in entry if kind not in ("course", *KINDS)]
    demos = [(kind, demo) for kind in KINDS for demo in entry.get(kind, [])]
    found += lesson_problems(number, [demo["lesson"] for _, demo in demos]) + cell_problems(course)
    return found + [problem for kind, demo in demos for problem in demo_problems(course, kind, demo)]


@pytest.mark.parametrize("course", DEMOS)
def test_every_demo_is_in_the_contract_once_with_evidence_that_exists(copy: observe.Copy, course: int) -> None:
    assert problems(copy, course, listed(course)) == []


@pytest.mark.parametrize("course", DEMOS)
def test_the_run_guide_has_the_same_demos(copy: observe.Copy, course: int) -> None:
    files = Course(copy, course)
    assert sorted(files.sections(files.guide)) == sorted(DEMOS[course])


def test_every_course_with_a_run_guide_has_a_contract() -> None:
    guides = {path.parent.name for path in (REPO / "docs").glob("course*/RUN-ON-DATABRICKS.md")}
    notebooks = {path.name.partition("_")[0] for path in (REPO / "notebooks").glob("course*")}
    assert guides == notebooks == {f"course{course}" for course in DEMOS}
    assert {path.stem for path in (CONTRACTS / "demos").iterdir()} == guides


def contract_problems(course: int, text: str, entry: dict[str, Any]) -> list[str]:
    """The contract reads this list, counts it right, and maps each kind to its class."""
    kinds = {kind: demos for kind, demos in entry.items() if kind in KINDS}
    sizes = [len(demos) for demos in kinds.values()]
    told = re.findall(r"(?:^|; |: )(\d+) ", "".join(re.findall(r'^  description: "(.+)"$', text, re.M)))
    found = [] if told == [str(n) for n in (sum(sizes), *sizes)] else [f"the description counts {told}"]
    nested = ", ".join(f'{kind}: "ont:{KINDS[kind][0]}"' for kind in kinds)
    for line in (
        f"entity: {{type: json, ref: contracts/demos/course{course}.json}}",
        f'vocabulary: {{prefix: demo, root_class: "ont:DemoSet", nested: {{{nested}}}}}',
    ):
        found += [] if re.findall(rf"^{line.partition(':')[0]}:.*", text, re.M) == [line] else [f"not there: {line}"]
    return found


@pytest.mark.parametrize("course", DEMOS)
def test_the_contract_reads_its_list_and_counts_it(course: int) -> None:
    text = (CONTRACTS / f"course{course}-demos-v1.yaml").read_text()
    assert contract_problems(course, text, listed(course)) == []


def shape_problems(evidence: str, ontology: str) -> list[str]:
    """Each kind in use, and no other, is described, is a class of the ontology and has a closed shape."""
    used = [kind for kind in KINDS if any(kind in listed(course) for course in DEMOS)]
    wanted = sorted(KINDS[kind][0] for kind in used)
    told = re.findall(r"^  description: \".*: ([\w, ]+); each", evidence, re.M)
    shapes = re.findall(r"targetClass: ont:(\w+Demo)\n    closed: true\n", evidence)
    classes = re.findall(r"^  (\w+Demo): \{doc:", ontology, re.M)
    found = [] if told == [", ".join(used)] else [f"the description names {told}"]
    found += [] if sorted(shapes) == wanted else [f"closed shapes: {shapes}"]
    return found + ([] if sorted(classes) == wanted else [f"classes: {classes}"])


def test_every_kind_in_use_and_no_other_has_a_closed_shape_and_a_class() -> None:
    texts = [(CONTRACTS / name).read_text() for name in ("demo-evidence-v1.yaml", "ontology.yaml")]
    assert shape_problems(*texts) == []


# The tests that the contracts name as falsification tests


CARGO = r"cargo test --manifest-path (crates/[\w-]+)/Cargo\.toml --test (\w+) -- --exact (\w+)"
FORM = re.compile(rf'  (?:- id: \S+|  (?:rule|prediction|if_fails): ".+"|  test: "(?:pytest (\S+)|({CARGO}))")')


def falsification_problems(text: str) -> list[str]:
    """Strict on form: a line written in another way is refused, not passed over."""
    block = "".join(re.findall(r"^falsification_tests:\n(.*?)(?=^\w+:|\Z)", text, re.M | re.S))
    lines = [line for line in block.splitlines() if line.strip() and not line.strip().startswith("#")]
    named = [form[1] or form[2] for form in map(FORM.fullmatch, lines) if form and (form[1] or form[2])]
    found = [] if lines else ["no falsification tests"]
    found += [f"not understood: {line.strip()}" for line in lines if not FORM.fullmatch(line)]
    found += [] if len(named) == sum(line.startswith("  - id: ") for line in lines) else ["an entry without one test"]
    return found + [f"no such test, or it can be skipped: {test}" for test in named if not solid(test)]


def solid(test: str) -> bool:
    if test.startswith("cargo "):
        return solid_in_rust(test)
    name, _, rest = test.partition("::")
    function, _, case = rest.partition("[")
    text = reach((REPO / name).read_text(), function) if (REPO / name).is_file() else ""
    return (
        bool(text)
        and not names_a_skip(ast.parse(text))
        and (not case or (case.removesuffix("]") in map(str, DEMOS) and "parametrize('course', DEMOS)" in text))
    )


def solid_in_rust(test: str) -> bool:
    """One test of a crate that `make gate-rust` builds, by its whole name, in a file where nothing can hide a test."""
    ((crate, file, name),) = re.findall(CARGO, test)
    path = REPO / crate / "tests" / f"{file}.rs"
    text = path.read_text() if path.is_file() else ""
    built = f"cargo llvm-cov --locked --manifest-path {crate}/Cargo.toml " in (REPO / "Makefile").read_text()
    hidden = any(way in text for way in ("/*", "#[ignore", "#[cfg", "#![cfg"))
    return built and not hidden and bool(re.search(rf"(?:^|\n\n|///.*\n)#\[test\]\nfn {name}\(\) \{{", text))


def ran_once(test: str) -> bool:
    """Cargo ran exactly this one test, and it passed. A test that is hidden in any way gives `0 passed`."""
    done = subprocess.run(test.split(), cwd=REPO, capture_output=True, text=True)
    return done.returncode == 0 and "test result: ok. 1 passed; 0 failed; 0 ignored;" in done.stdout


@pytest.mark.rust
def test_every_rust_test_that_a_contract_names_runs_and_passes() -> None:
    texts = [path.read_text() for path in CONTRACTS.glob("*-v1.yaml")]
    cited = [found[1] for text in texts for found in re.finditer(rf'^    test: "({CARGO})"$', text, re.M)]
    assert cited and [test for test in cited if not ran_once(test)] == []


def test_every_falsification_test_of_every_contract_exists() -> None:
    for path in CONTRACTS.glob("*-v1.yaml"):
        assert falsification_problems(path.read_text()) == [], path.name
