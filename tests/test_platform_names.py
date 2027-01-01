"""The courses run on more than one platform, so no file here names one."""

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLATFORM = re.compile(r"\b(coursera|edx|udemy|udacity|datacamp|pluralsight|linkedin\s+learning)\b", re.I)


def test_no_file_names_a_course_platform() -> None:
    names = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    files = [REPO / name for name in names.split("\0") if name and name != "tests/test_platform_names.py"]
    assert REPO / "README.md" in files
    found = [str(f.relative_to(REPO)) for f in files if f.is_file() and PLATFORM.search(f.read_text("utf-8", "ignore"))]
    assert found == []


def test_the_pattern_finds_platform_names() -> None:
    assert all(PLATFORM.search(text) for text in ("on Coursera.", "an edX course", "LinkedIn\nLearning"))
    assert not any(PLATFORM.search(word) for word in ("audacity", "speedxyz"))
