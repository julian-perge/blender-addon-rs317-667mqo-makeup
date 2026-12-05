import re
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).parents[2]
REGISTER = "docs/open-questions.md"
SUBSYSTEMS = ("cache", "models", "regions", "players", "npcs-and-effects", "animation", "export", "scripting")
ENTRY_LINE_STARTS = ("Unknown:", "Meanwhile:", "Settles:")
NO_ENTRY = "No open question."
MARK_PHRASES = (
    "unverified",
    "not verified",
    "not been verified",
    "never verified",
    "not checked",
    "not been checked",
    "never checked",
    "not confirmed",
    "not been confirmed",
    "never confirmed",
    "an inference",
)
WRAP = r"\s+(?:#\s*)?"
MARK = re.compile(
    r"\b(?:" + "|".join(WRAP.join(re.escape(word) for word in phrase.split()) for phrase in MARK_PHRASES) + r")\b",
    re.IGNORECASE,
)
POINTER = re.compile(re.escape(REGISTER) + r"#([a-z0-9]+(?:-[a-z0-9]+)*)")
POINTER_REACH = 3
ENTRY_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MARKED_SUFFIXES = (".py", ".json")


@dataclass(frozen=True)
class Entry:
    section: str
    id: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Register:
    sections: tuple[str, ...]
    entries: tuple[Entry, ...]
    section_notes: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class Mark:
    line: int
    ids: tuple[str, ...]


def parse_register(text: str) -> Register:
    sections: list[str] = []
    entries: list[tuple[str, str, list[str]]] = []
    notes: dict[str, list[str]] = {}
    in_entry = False
    for line in text.splitlines():
        if line.startswith("## "):
            sections.append(line[3:].strip())
            notes[sections[-1]] = []
            in_entry = False
        elif line.startswith("### ") and sections:
            entries.append((sections[-1], line[4:].strip(), []))
            in_entry = True
        elif line.strip() and sections:
            (entries[-1][2] if in_entry else notes[sections[-1]]).append(line.strip())
    return Register(
        tuple(sections),
        tuple(Entry(section, entry_id, tuple(lines)) for section, entry_id, lines in entries),
        {section: tuple(lines) for section, lines in notes.items()},
    )


def register_faults(text: str) -> list[str]:
    register = parse_register(text)
    faults = []
    if register.sections != SUBSYSTEMS:
        faults.append(f"the sections are {list(register.sections)}, not {list(SUBSYSTEMS)}")
    seen: set[str] = set()
    for entry in register.entries:
        if not ENTRY_ID.fullmatch(entry.id):
            faults.append(f"{entry.id}: the id is not lower-case words joined by hyphens")
        if not entry.id.startswith(entry.section + "-"):
            faults.append(f"{entry.id}: the id does not start with its section, {entry.section}-")
        if entry.id in seen:
            faults.append(f"{entry.id}: the id is used twice")
        seen.add(entry.id)
        whole = len(entry.lines) == len(ENTRY_LINE_STARTS) and all(
            line.startswith(start) and line[len(start) :].strip()
            for line, start in zip(entry.lines, ENTRY_LINE_STARTS, strict=True)
        )
        if not whole:
            faults.append(f"{entry.id}: the entry is not the three lines {', '.join(ENTRY_LINE_STARTS)} in this order")
    for section in register.sections:
        has_entry = any(entry.section == section for entry in register.entries)
        says_none = register.section_notes[section] == (NO_ENTRY,)
        if not has_entry and not says_none:
            faults.append(f"{section}: the section has no entry and does not say only '{NO_ENTRY}'")
        if has_entry and register.section_notes[section]:
            faults.append(f"{section}: the section has text before its first entry")
    return faults


def source_marks(text: str) -> list[Mark]:
    lines = text.splitlines()
    marks: dict[int, Mark] = {}
    for found in MARK.finditer(text):
        line = text.count("\n", 0, found.start()) + 1
        reach = "\n".join(lines[line - 1 : line + POINTER_REACH])
        marks[line] = Mark(line, tuple(POINTER.findall(reach)))
    return list(marks.values())


def source_faults(sources: dict[str, str], register_text: str) -> list[str]:
    entries = {entry.id: entry for entry in parse_register(register_text).entries}
    faults = []
    named: set[str] = set()
    for path, text in sources.items():
        for mark in source_marks(text):
            if not mark.ids:
                faults.append(
                    f"{path}:{mark.line}: the unverified mark names no entry as {REGISTER}#<id> on its line or the "
                    f"next {POINTER_REACH} lines"
                )
            for entry_id in mark.ids:
                named.add(entry_id)
                if entry_id in entries and not any(path in line for line in entries[entry_id].lines):
                    faults.append(f"{REGISTER}: the entry {entry_id} does not name {path}, which points to it")
        for number, line in enumerate(text.splitlines(), 1):
            faults += [
                f"{path}:{number}: {REGISTER}#{entry_id} is not an entry of the register"
                for entry_id in POINTER.findall(line)
                if entry_id not in entries
            ]
    faults += [
        f"{REGISTER}: the entry {entry_id} is named by no unverified mark in src/"
        for entry_id in entries
        if entry_id not in named
    ]
    return faults


def marked_sources(root: Path) -> dict[str, str]:
    return {
        file.relative_to(root).as_posix(): file.read_text(encoding="utf-8")
        for file in sorted((root / "src").rglob("*"))
        if file.suffix in MARKED_SUFFIXES
    }


MADE_UP_REGISTER = (
    "# Open questions\n\nAn intro.\n\n"
    "## cache\n\nNo open question.\n\n"
    "## models\n\n"
    "### models-skin-order\n\n"
    "Unknown: the order of the skins.\n\n"
    "Meanwhile: src/a.py keeps the file order.\n\n"
    "Settles: the client class that reads them.\n\n"
    + "".join(f"## {name}\n\nNo open question.\n\n" for name in SUBSYSTEMS[2:])
)
MADE_UP_JSON_REGISTER = MADE_UP_REGISTER.replace("src/a.py", "src/data/a.json")
MADE_UP_ROWS = ",".join(f'"{number}":{{"name":"row {number}"}}' for number in range(2000))
MADE_UP_SOURCE = "# The order is unverified against the client (docs/open-questions.md#models-skin-order).\nORDER = 1\n"


def test_the_register_has_the_eight_sections_and_every_entry_is_whole() -> None:
    assert register_faults((REPO / REGISTER).read_text(encoding="utf-8")) == []


def test_every_unverified_mark_in_src_names_an_entry_and_every_entry_is_named_by_one() -> None:
    sources = marked_sources(REPO)

    assert any(source_marks(text) for path, text in sources.items() if path.endswith(".py"))
    assert any(source_marks(text) for path, text in sources.items() if path.endswith(".json"))
    assert source_faults(sources, (REPO / REGISTER).read_text(encoding="utf-8")) == []


def test_the_register_lists_every_phrase_that_marks_an_unverified_claim() -> None:
    register = (REPO / REGISTER).read_text(encoding="utf-8")

    assert [phrase for phrase in MARK_PHRASES if f"`{phrase}`" not in register] == []


def test_a_made_up_register_and_a_mark_that_points_to_its_entry_have_no_fault() -> None:
    assert register_faults(MADE_UP_REGISTER) == []
    assert source_faults({"src/a.py": MADE_UP_SOURCE}, MADE_UP_REGISTER) == []


def test_the_scan_reads_the_python_files_and_the_json_files_under_src(tmp_path: Path) -> None:
    (tmp_path / "src" / "data").mkdir(parents=True)
    (tmp_path / "src" / "a.py").write_text("ORDER = 1\n", encoding="utf-8")
    (tmp_path / "src" / "data" / "a.json").write_text('{"note":"A note."}\n', encoding="utf-8")
    (tmp_path / "src" / "data" / "a.bin").write_bytes(b"\xff\xfe")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "b.py").write_text("ORDER = 2\n", encoding="utf-8")

    assert marked_sources(tmp_path) == {"src/a.py": "ORDER = 1\n", "src/data/a.json": '{"note":"A note."}\n'}


def test_a_note_of_a_json_file_that_points_to_its_entry_on_the_same_long_line_has_no_fault() -> None:
    note = "The order is unverified against the client (docs/open-questions.md#models-skin-order). 0 means none."
    source = f'{{\n"source":"A table",\n"note":"{note}","rows":{{{MADE_UP_ROWS}}}\n}}\n'

    assert [(mark.line, mark.ids) for mark in source_marks(source)] == [(3, ("models-skin-order",))]
    assert source_faults({"src/data/a.json": source}, MADE_UP_JSON_REGISTER) == []


def test_a_note_of_a_json_file_without_a_pointer_is_reported_with_its_file_and_line() -> None:
    source = (
        f'{{\n"source":"A table",\n"note":"The order is an inference from two rows.","rows":{{{MADE_UP_ROWS}}}\n}}\n'
    )

    assert source_faults({"src/data/a.json": source}, MADE_UP_JSON_REGISTER) == [
        "src/data/a.json:3: the unverified mark names no entry as docs/open-questions.md#<id> on its line or the "
        "next 3 lines",
        "docs/open-questions.md: the entry models-skin-order is named by no unverified mark in src/",
    ]


def test_a_mark_without_a_pointer_is_reported_with_its_file_and_line() -> None:
    source = "X = 1\n\n\n# The tick length has not been checked in the client.\nTICK = 20\n\n\n\n" + MADE_UP_SOURCE

    faults = source_faults({"src/a.py": source}, MADE_UP_REGISTER)

    assert faults == [
        "src/a.py:4: the unverified mark names no entry as docs/open-questions.md#<id> on its line or the next 3 lines"
    ]


def test_each_phrase_marks_a_line_and_a_phrase_that_wraps_marks_its_first_line() -> None:
    for phrase in MARK_PHRASES:
        assert [mark.line for mark in source_marks(f"A = 1\n# The rule is {phrase} here.\n")] == [2], phrase
    wrapped_comment = "# Whether the rule holds is not\n# verified.\n"
    wrapped_docstring = '"""Whether the rule holds has not been\n    checked."""\n'

    assert [mark.line for mark in source_marks(wrapped_comment)] == [1]
    assert [mark.line for mark in source_marks(wrapped_docstring)] == [1]


def test_a_checked_value_and_an_unknown_opcode_are_not_marks() -> None:
    source = (
        "# The value was checked against the client, and a kit with an unknown opcode is refused.\n"
        "# The panel never replaces an edit on a guess.\n"
    )

    assert source_marks(source) == []


def test_a_pointer_reaches_three_lines_past_its_mark_and_no_further() -> None:
    pointer = "# See docs/open-questions.md#models-skin-order.\n"
    near = "# The order is unverified.\n#\n#\n" + pointer
    far = "# The order is unverified.\n#\n#\n#\n" + pointer

    assert source_faults({"src/a.py": near}, MADE_UP_REGISTER) == []
    assert [fault.split(": ")[0] for fault in source_faults({"src/a.py": far}, MADE_UP_REGISTER)] == [
        "src/a.py:1",
        "docs/open-questions.md",
    ]


def test_a_pointer_to_an_id_that_the_register_lacks_is_reported() -> None:
    source = "# The order is unverified (docs/open-questions.md#models-gone).\n" + MADE_UP_SOURCE

    assert source_faults({"src/a.py": source}, MADE_UP_REGISTER) == [
        "src/a.py:1: docs/open-questions.md#models-gone is not an entry of the register"
    ]


def test_an_entry_that_no_mark_names_is_reported() -> None:
    assert source_faults({"src/a.py": "ORDER = 1\n"}, MADE_UP_REGISTER) == [
        "docs/open-questions.md: the entry models-skin-order is named by no unverified mark in src/"
    ]


def test_an_entry_that_does_not_name_the_file_of_its_mark_is_reported() -> None:
    assert source_faults({"src/b.py": MADE_UP_SOURCE}, MADE_UP_REGISTER) == [
        "docs/open-questions.md: the entry models-skin-order does not name src/b.py, which points to it"
    ]


def test_an_entry_without_one_of_its_three_lines_is_reported() -> None:
    for start in ENTRY_LINE_STARTS:
        lacking = "\n".join(line for line in MADE_UP_REGISTER.splitlines() if not line.startswith(start))

        assert register_faults(lacking) == [
            "models-skin-order: the entry is not the three lines Unknown:, Meanwhile:, Settles: in this order"
        ], start


def test_an_entry_with_a_fourth_line_or_an_empty_line_is_reported() -> None:
    fourth = MADE_UP_REGISTER.replace("Settles: the", "Lead: a note.\n\nSettles: the")
    empty = MADE_UP_REGISTER.replace("Unknown: the order of the skins.", "Unknown:")

    assert len(register_faults(fourth)) == 1
    assert len(register_faults(empty)) == 1


def test_an_id_that_does_not_start_with_its_section_is_reported() -> None:
    moved = MADE_UP_REGISTER.replace("### models-skin-order", "### players-skin-order")

    assert register_faults(moved) == ["players-skin-order: the id does not start with its section, models-"]


def test_a_missing_section_and_an_empty_section_without_its_line_are_reported() -> None:
    missing = MADE_UP_REGISTER.replace("## export\n\nNo open question.\n\n", "")
    silent = MADE_UP_REGISTER.replace("## cache\n\nNo open question.\n\n", "## cache\n\n")

    assert len(register_faults(missing)) == 1
    assert register_faults(missing)[0].startswith("the sections are ")
    assert register_faults(silent) == ["cache: the section has no entry and does not say only 'No open question.'"]
