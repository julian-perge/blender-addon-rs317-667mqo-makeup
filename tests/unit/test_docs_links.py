import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

REPO = Path(__file__).parents[2]
INLINE_LINK = re.compile(r"\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+(<[^>]*>|\S+)")
CODE_SPAN = re.compile(r"`[^`]*`")
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FENCE = ("```", "~~~")


def tracked_markdown(root: Path) -> list[Path]:
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.md"], capture_output=True, text=True, check=True
    ).stdout
    return [root / name for name in listed.split("\0") if name]


def link_targets(line: str) -> list[str]:
    reference = REFERENCE_LINK.match(line)
    found = [reference.group(1)] if reference else []
    found += INLINE_LINK.findall(CODE_SPAN.sub("", line))
    return [target.strip("<>") for target in found]


def dead_links(root: Path, files: list[Path]) -> list[str]:
    dead = []
    for file in files:
        fenced = False
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith(FENCE):
                fenced = not fenced
                continue
            if fenced:
                continue
            for target in link_targets(line):
                path = unquote(target.split("#")[0].split("?")[0])
                if not path or URL_SCHEME.match(target):
                    continue
                folder = root if path.startswith("/") else file.parent
                if not (folder / path.lstrip("/")).exists():
                    dead.append(f"{file.relative_to(root).as_posix()}:{number}: {target}")
    return dead


def test_every_relative_link_in_a_tracked_markdown_file_leads_to_a_file() -> None:
    files = tracked_markdown(REPO)

    assert files
    assert dead_links(REPO, files) == []


def test_a_link_to_no_file_is_reported_with_its_file_and_line(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("# Title\n\n[guide](docs/guide.md) and [gone](docs/gone.md#part)\n")
    (tmp_path / "docs/guide.md").write_text("[up](../README.md)\n\n[other]: ./absent.md\n")

    dead = dead_links(tmp_path, [tmp_path / "README.md", tmp_path / "docs/guide.md"])

    assert dead == ["README.md:3: docs/gone.md#part", "docs/guide.md:3: ./absent.md"]


def test_a_url_an_anchor_a_code_span_and_a_fenced_block_are_not_file_links(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "[site](https://example.org/a.md) [mail](mailto:a@example.org) [part](#part) `[code](absent.md)`\n"
        "```markdown\n[draft](absent.md)\n```\n"
    )

    assert dead_links(tmp_path, [tmp_path / "README.md"]) == []


def test_a_link_from_the_root_and_a_link_with_an_escaped_space_are_followed(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/a b.md").write_text("[root](/README.md) [gone](/absent.md)\n")
    (tmp_path / "README.md").write_text("[spaced](docs/a%20b.md)\n")

    dead = dead_links(tmp_path, [tmp_path / "README.md", tmp_path / "docs/a b.md"])

    assert dead == ["docs/a b.md:1: /absent.md"]
