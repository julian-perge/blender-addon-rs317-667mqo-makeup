import json
import os
import subprocess
import sys
from pathlib import Path

from pinned_cache import (
    CACHE_VARIABLE,
    DAT2,
    FETCH_COMMAND,
    PIN,
    REQUIRE_VARIABLE,
    cache_is_required,
    find_cache,
    no_cache_message,
)

REPO = Path(__file__).parents[2]
DATA = REPO / "src/rsps_toolkit/data"


def cache_in(folder: Path) -> Path:
    cache = folder / "cache"
    cache.mkdir(parents=True)
    (cache / DAT2).write_bytes(b"dat2")
    return cache


def worktree_of(main: Path, folder: Path) -> Path:
    git_dir = main / ".git/worktrees/tree"
    git_dir.mkdir(parents=True)
    (git_dir / "commondir").write_text("../..\n")
    folder.mkdir()
    (folder / ".git").write_text(f"gitdir: {git_dir}\n")
    return folder


def test_the_pin_names_the_snapshot_and_the_revision_that_the_data_files_record() -> None:
    # src/rsps_toolkit/data/item_wear.json records the snapshot that its generator read, with the SHA-256 of its
    # main_file_cache.dat2.
    recorded = json.loads((DATA / "item_wear.json").read_text())["snapshot"]

    assert PIN.openrs2_id == recorded["openrs2_id"]
    assert PIN.revision == recorded["build"]
    assert PIN.dat2_sha256 == recorded["dat2_sha256"]


def test_the_pin_holds_the_size_and_the_hash_of_both_archives() -> None:
    # docs/research/scimgg-comparison.md, section "1. A pinned cache that one command fetches", gives the size and
    # the SHA-256 of disk.zip and keys.zip as OpenRS2 serves them.
    assert [(archive.name, archive.size, archive.sha256) for archive in PIN.archives] == [
        ("disk.zip", 39_546_930, "5dfd3dc88b49b5e0269267c88b68bbb8d57c5a7539e49a97c564daa8e40ae7d8"),
        ("keys.zip", 210_296, "cbcdaa63ad8a8fdf125835b93894cc52056471849b316f6cf797cdea3792e796"),
    ]
    assert PIN.url == "https://archive.openrs2.org/caches/runescape/430/"


def test_the_variable_wins_over_the_folder_of_the_fetch_script(tmp_path: Path) -> None:
    named = cache_in(tmp_path / "named")
    cache_in(tmp_path / "checkout/.openrs2/430")

    assert find_cache({CACHE_VARIABLE: str(named)}, tmp_path / "checkout") == named


def test_a_variable_that_names_no_cache_finds_nothing_and_does_not_fall_back(tmp_path: Path) -> None:
    cache_in(tmp_path / "checkout/.openrs2/430")

    assert find_cache({CACHE_VARIABLE: str(tmp_path / "absent")}, tmp_path / "checkout") is None


def test_the_folder_of_the_fetch_script_in_the_checkout_is_found(tmp_path: Path) -> None:
    fetched = cache_in(tmp_path / ".openrs2/430")

    assert find_cache({}, tmp_path) == fetched


def test_a_worktree_finds_the_copy_of_the_main_checkout(tmp_path: Path) -> None:
    fetched = cache_in(tmp_path / "main/.openrs2/430")
    worktree = worktree_of(tmp_path / "main", tmp_path / "worktree")

    assert find_cache({}, worktree) == fetched.resolve()


def test_a_checkout_with_no_cache_finds_nothing(tmp_path: Path) -> None:
    assert find_cache({}, tmp_path) is None


def test_the_message_names_the_command_that_fetches_the_cache() -> None:
    assert FETCH_COMMAND in no_cache_message({})
    assert CACHE_VARIABLE in no_cache_message({CACHE_VARIABLE: "somewhere"})


def test_only_the_value_1_requires_the_cache() -> None:
    assert cache_is_required({REQUIRE_VARIABLE: "1"})
    assert not cache_is_required({})
    assert not cache_is_required({REQUIRE_VARIABLE: "0"})


def test_no_test_file_reads_the_cache_variable_itself() -> None:
    readers = [
        path.relative_to(REPO).as_posix()
        for path in sorted((REPO / "tests").rglob("*.py"))
        if CACHE_VARIABLE in path.read_text(encoding="utf-8")
    ]

    assert readers == []


def run_a_test_that_needs_the_cache(tmp_path: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rs", "tests/unit/test_scan_alpha_clips.py"],
        capture_output=True,
        text=True,
        cwd=REPO,
        env=os.environ | {CACHE_VARIABLE: str(tmp_path / "absent")} | variables,
    )


def test_a_test_that_needs_the_cache_skips_without_it_and_names_the_fetch_command(tmp_path: Path) -> None:
    done = run_a_test_that_needs_the_cache(tmp_path, **{REQUIRE_VARIABLE: ""})

    assert done.returncode == 0
    assert "1 skipped" in done.stdout
    assert FETCH_COMMAND in done.stdout


def test_a_required_cache_makes_the_skip_a_failure_of_the_run(tmp_path: Path) -> None:
    done = run_a_test_that_needs_the_cache(tmp_path, **{REQUIRE_VARIABLE: "1"})

    assert done.returncode == 1
    assert "1 error" in done.stdout
    assert "skipped" not in done.stdout
    assert FETCH_COMMAND in done.stdout
