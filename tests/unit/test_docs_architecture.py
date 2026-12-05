import re
from pathlib import Path

REPO = Path(__file__).parents[2]
README = REPO / "docs/architecture/README.md"
PACKAGE = REPO / "src/rsps_toolkit"
# The eight subsystems are the files of docs/architecture/ in the target tree of docs/research/scimgg-comparison.md.
SUBSYSTEMS = ("cache", "models", "regions", "players", "npcs-and-effects", "animation", "export", "scripting")
MODULE_SUBSYSTEMS = (*SUBSYSTEMS, "package")
# The five headings are the five parts in the section "A subsystem doc" of docs/research/scimgg-comparison.md.
SUBSYSTEM_DOC_HEADINGS = ["What it does now", "Where the code is", "Rules", "Decisions in force", "Known limitations"]
LINK_TARGET = re.compile(r"\]\(([^)\s]+)\)")
CODE_SPAN = re.compile(r"`([^`]+)`")


def table_rows(text: str, heading: str) -> list[list[str]]:
    lines = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == f"## {heading}"
        elif inside and line.startswith("|"):
            lines.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return lines[2:]


def module_subsystems(text: str) -> list[tuple[str, str]]:
    return [(row[0].strip("`"), row[1]) for row in table_rows(text, "Module map")]


def module_paths(text: str) -> list[str]:
    return [path for path, _subsystem in module_subsystems(text)]


def python_files(package: Path) -> list[str]:
    return sorted(
        file.relative_to(package).as_posix() for file in package.rglob("*.py") if "__pycache__" not in file.parts
    )


def module_map_problems(text: str, package: Path) -> list[str]:
    listed = module_paths(text)
    on_disk = python_files(package)
    problems = [f"missing from the module map: {path}" for path in on_disk if path not in listed]
    problems += [f"the module map names no file: {path}" for path in listed if path not in on_disk]
    problems += [f"the module map names twice: {path}" for path in sorted(set(listed)) if listed.count(path) > 1]
    return problems


def subsystem_doc_problems(text: str, folder: Path) -> list[str]:
    problems = []
    for name, _covers, doc in table_rows(text, "Subsystem docs"):
        link = LINK_TARGET.search(doc)
        if link is None:
            continue
        file = folder / link.group(1)
        if not file.is_file():
            problems.append(f"{name}: no file {link.group(1)}")
            continue
        headings = [
            line[3:].strip() for line in file.read_text(encoding="utf-8").splitlines() if line.startswith("## ")
        ]
        if headings != SUBSYSTEM_DOC_HEADINGS:
            problems.append(f"{name}: {link.group(1)} has the headings {headings}")
    return problems


def code_table_problems(text: str, folder: Path) -> list[str]:
    problems = []
    modules = module_subsystems(text)
    for name, _covers, doc in table_rows(text, "Subsystem docs"):
        link = LINK_TARGET.search(doc)
        if link is None or not (folder / link.group(1)).is_file():
            continue
        rows = table_rows((folder / link.group(1)).read_text(encoding="utf-8"), "Where the code is")
        named = {path for row in rows for path in CODE_SPAN.findall(row[0])}
        problems += [
            f"{name}: the code table of {link.group(1)} does not name {path}"
            for path, subsystem in modules
            if subsystem == name and path not in named
        ]
    return problems


def write_package(package: Path, paths: list[str]) -> None:
    for path in paths:
        (package / path).parent.mkdir(parents=True, exist_ok=True)
        (package / path).write_text("")


MADE_UP_README = """# Architecture

## Module map

| Module | Subsystem | Role |
| --- | --- | --- |
| `__init__.py` | package | Registers the extension. |
| `formats/js5.py` | cache | Reads a group. |
| `formats/region.py` | regions | Reads a region. |

## Subsystem docs

| Subsystem | Covers | Doc |
| --- | --- | --- |
| cache | The js5 store. | [`docs/architecture/cache.md`](cache.md) |
| regions | Terrain. | `docs/architecture/regions.md`, not written yet |
"""
MADE_UP_PACKAGE = ["__init__.py", "formats/js5.py", "formats/region.py"]


def test_the_module_map_names_every_python_file_of_the_package_and_no_other_file() -> None:
    text = README.read_text(encoding="utf-8")

    assert python_files(PACKAGE)
    assert module_map_problems(text, PACKAGE) == []


def test_the_module_map_is_sorted_by_path() -> None:
    paths = module_paths(README.read_text(encoding="utf-8"))

    assert paths == sorted(paths)


def test_every_module_belongs_to_one_of_the_nine_allowed_subsystems() -> None:
    rows = module_subsystems(README.read_text(encoding="utf-8"))

    assert rows
    assert [f"{path}: {subsystem}" for path, subsystem in rows if subsystem not in MODULE_SUBSYSTEMS] == []


def test_every_module_has_a_role() -> None:
    rows = table_rows(README.read_text(encoding="utf-8"), "Module map")

    assert [row[0] for row in rows if len(row) != 3 or not row[2]] == []


def test_the_subsystem_docs_table_names_the_eight_subsystems() -> None:
    rows = table_rows(README.read_text(encoding="utf-8"), "Subsystem docs")

    assert [row[0] for row in rows] == list(SUBSYSTEMS)


def test_every_linked_subsystem_doc_has_the_five_headings() -> None:
    assert subsystem_doc_problems(README.read_text(encoding="utf-8"), README.parent) == []


def test_a_complete_module_map_has_no_problem(tmp_path: Path) -> None:
    write_package(tmp_path, MADE_UP_PACKAGE)
    (tmp_path / "formats/__pycache__").mkdir()
    (tmp_path / "formats/__pycache__/js5.py").write_text("")

    assert module_map_problems(MADE_UP_README, tmp_path) == []


def test_a_removed_row_is_reported_with_the_path_of_its_module(tmp_path: Path) -> None:
    write_package(tmp_path, MADE_UP_PACKAGE)
    without_row = MADE_UP_README.replace("| `formats/js5.py` | cache | Reads a group. |\n", "")

    assert without_row != MADE_UP_README
    assert module_map_problems(without_row, tmp_path) == ["missing from the module map: formats/js5.py"]


def test_a_row_for_a_file_that_does_not_exist_is_reported(tmp_path: Path) -> None:
    write_package(tmp_path, MADE_UP_PACKAGE[:2])

    assert module_map_problems(MADE_UP_README, tmp_path) == ["the module map names no file: formats/region.py"]


def test_a_module_that_two_rows_name_is_reported(tmp_path: Path) -> None:
    write_package(tmp_path, MADE_UP_PACKAGE)
    twice = MADE_UP_README.replace(
        "| `formats/region.py`", "| `formats/js5.py` | cache | Again. |\n| `formats/region.py`"
    )

    assert module_map_problems(twice, tmp_path) == ["the module map names twice: formats/js5.py"]


def test_a_linked_subsystem_doc_without_the_five_headings_is_reported(tmp_path: Path) -> None:
    (tmp_path / "cache.md").write_text("# Cache\n\n## What it does now\n\n## Rules\n")

    assert subsystem_doc_problems(MADE_UP_README, tmp_path) == [
        "cache: cache.md has the headings ['What it does now', 'Rules']"
    ]


def test_a_linked_subsystem_doc_with_the_five_headings_and_a_row_without_a_link_have_no_problem(tmp_path: Path) -> None:
    (tmp_path / "cache.md").write_text(
        "# Cache\n\n" + "".join(f"## {heading}\n\n" for heading in SUBSYSTEM_DOC_HEADINGS)
    )

    assert subsystem_doc_problems(MADE_UP_README, tmp_path) == []


def test_a_link_to_a_subsystem_doc_that_does_not_exist_is_reported(tmp_path: Path) -> None:
    assert subsystem_doc_problems(MADE_UP_README, tmp_path) == ["cache: no file cache.md"]


def test_at_least_one_subsystem_doc_is_linked() -> None:
    rows = table_rows(README.read_text(encoding="utf-8"), "Subsystem docs")

    assert [row[0] for row in rows if LINK_TARGET.search(row[2])]


def test_the_code_table_of_every_linked_subsystem_doc_names_every_module_of_its_subsystem() -> None:
    assert code_table_problems(README.read_text(encoding="utf-8"), README.parent) == []


def test_a_module_missing_from_the_code_table_of_its_subsystem_doc_is_reported(tmp_path: Path) -> None:
    (tmp_path / "cache.md").write_text(
        "# Cache\n\n## Where the code is\n\n| File | Role |\n| --- | --- |\n| `formats/other.py` | Reads. |\n\n"
        "## Rules\n\n| Rule | Code |\n| --- | --- |\n| A rule. | `formats/js5.py` |\n"
    )

    assert code_table_problems(MADE_UP_README, tmp_path) == [
        "cache: the code table of cache.md does not name formats/js5.py"
    ]


def test_a_code_table_that_names_every_module_of_its_subsystem_has_no_problem(tmp_path: Path) -> None:
    (tmp_path / "cache.md").write_text(
        "# Cache\n\n## Where the code is\n\n| File | Role |\n| --- | --- |\n"
        "| [`formats/js5.py`](../../src/rsps_toolkit/formats/js5.py) | Reads a group. |\n"
    )

    assert code_table_problems(MADE_UP_README, tmp_path) == []


def test_a_subsystem_doc_that_is_not_linked_or_does_not_exist_has_no_code_table_problem(tmp_path: Path) -> None:
    assert code_table_problems(MADE_UP_README, tmp_path) == []
