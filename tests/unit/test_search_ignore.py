from pathlib import Path

REPO = Path(__file__).parents[2]

# docs/research/scimgg-comparison.md, section "4. Keep searches out of fixtures", lists what rg and fd must skip.
SKIPPED_BY_SEARCH = ["tests/fixtures/", "tasks/old/", "spec/old/", "uv.lock", "pyrefly-baseline.json"]


def test_the_search_ignore_file_lists_the_fixtures_the_old_plans_and_the_generated_files() -> None:
    entries = (REPO / ".ignore").read_text().split()

    assert [entry for entry in SKIPPED_BY_SEARCH if entry not in entries] == []


def test_every_entry_of_the_search_ignore_file_names_a_path_of_the_repo() -> None:
    entries = (REPO / ".ignore").read_text().split()

    assert [entry for entry in entries if not (REPO / entry).exists()] == []
