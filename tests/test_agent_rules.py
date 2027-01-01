"""Every coding agent reads the same rules: AGENTS.md is a copy of CLAUDE.md."""

from tests.conftest import REPO


def test_agents_md_is_a_plain_file_equal_to_claude_md() -> None:
    """Not a symlink: a Databricks Git folder may not support one."""
    copy = REPO / "AGENTS.md"
    assert copy.is_file() and not copy.is_symlink()
    assert copy.read_bytes() == (REPO / "CLAUDE.md").read_bytes(), "run: cp CLAUDE.md AGENTS.md"
