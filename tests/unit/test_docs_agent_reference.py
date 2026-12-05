import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AREAS = ["Every task", "Layers", "Coordinates and units", "Cache", "Models, colour and light", "Evidence", "Tests"]
SOURCED_AREAS = AREAS[1:]


def sections(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            found[current] = []
        elif current is not None:
            found[current].append(line)
    return found


def unsourced_rules(text: str) -> list[str]:
    areas = sections(text)
    return [
        f"{area}: {line}"
        for area in SOURCED_AREAS
        for line in areas.get(area, [])
        if line.startswith("- ") and not line.rstrip().endswith("]")
    ]


def test_agents_md_has_one_section_per_area_and_keeps_process() -> None:
    assert list(sections((REPO / "AGENTS.md").read_text())) == [*AREAS, "Process"]


def test_the_agent_reference_has_one_section_per_area_of_agents_md() -> None:
    assert list(sections((REPO / "docs" / "agent-reference.md").read_text())) == AREAS


def test_every_rule_of_an_area_names_its_source() -> None:
    assert unsourced_rules((REPO / "AGENTS.md").read_text()) == []


def test_a_rule_without_a_source_is_found() -> None:
    assert unsourced_rules("## Layers\n\n- A rule.\n- Another rule. [`x.py`]\n") == ["Layers: - A rule."]


def test_agents_md_links_every_guide() -> None:
    text = (REPO / "AGENTS.md").read_text()
    guides = sorted(path.parent.name for path in (REPO / ".agents" / "skills").glob("*/SKILL.md"))
    assert guides
    assert [name for name in guides if f"(.agents/skills/{name}/SKILL.md)" not in text] == []


def test_the_old_agent_docs_are_gone() -> None:
    assert not (REPO / "docs" / "agents").exists()
    linked = re.compile(r"\]\([^)]*docs/agents/")
    assert [path.name for path in REPO.glob("*.md") if linked.search(path.read_text())] == []
