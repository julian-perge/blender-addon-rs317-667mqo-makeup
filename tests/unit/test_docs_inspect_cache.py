from pathlib import Path

REPO = Path(__file__).parents[2]
GUIDE = REPO / ".agents/skills/inspect-cache/SKILL.md"
# Issue 207 names these seven subcommands of scripts/cache.py.
SUBCOMMANDS = ("npc", "loc", "item", "sequence", "model", "region", "group")


def test_the_task_guides_line_of_agents_md_links_the_guide() -> None:
    line = next(line for line in (REPO / "AGENTS.md").read_text().splitlines() if line.startswith("Task guides:"))

    assert "(.agents/skills/inspect-cache/SKILL.md)" in line


def test_the_guide_shows_a_command_for_each_subcommand() -> None:
    text = GUIDE.read_text()

    missing = [name for name in SUBCOMMANDS if f"uv run scripts/cache.py {name} " not in text]
    assert missing == []
