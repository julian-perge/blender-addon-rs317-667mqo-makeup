import hashlib
import importlib.util
import zipfile
from pathlib import Path

import pytest
from pinned_cache import CACHE_VARIABLE, Archive, Pin

SCRIPT = Path(__file__).parents[2] / "scripts/fetch-cache.py"
SPEC = importlib.util.spec_from_file_location("fetch_cache", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
fetch_cache = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch_cache)

# The rules that these tests check are the acceptance criteria of issue 206, which the owner set: the size is checked
# and then the hash, a download that fails is deleted, no file that was in place is deleted, the result moves into
# place in one rename, and --check uses no network, lists what is missing and exits 1.
DAT2 = b"the dat2 file of a small snapshot"
INDEX = b"index"
KEY = b"1 2 3 4"


def archive_of(folder: Path, name: str, members: dict[str, bytes]) -> Archive:
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(folder / name, "w") as archive:
        for member, data in members.items():
            archive.writestr(member, data)
    data = (folder / name).read_bytes()
    return Archive(name, len(data), hashlib.sha256(data).hexdigest())


@pytest.fixture
def server(tmp_path: Path) -> Path:
    return tmp_path / "server"


@pytest.fixture
def pin(server: Path) -> Pin:
    disk = archive_of(server, "disk.zip", {"cache/main_file_cache.dat2": DAT2, "cache/main_file_cache.idx255": INDEX})
    keys = archive_of(server, "keys.zip", {"keys/12338.txt": KEY})
    return Pin(
        openrs2_id=430,
        revision=149,
        url="https://example.org/",
        archives=(disk, keys),
        cache_files={"main_file_cache.dat2": len(DAT2), "main_file_cache.idx255": len(INDEX)},
        dat2_sha256=hashlib.sha256(DAT2).hexdigest(),
        key_files=1,
    )


class Downloads:
    def __init__(self, server: Path) -> None:
        self.server = server
        self.urls: list[str] = []

    def __call__(self, url: str, file: Path) -> None:
        self.urls.append(url)
        file.write_bytes((self.server / url.rsplit("/", 1)[1]).read_bytes())


def no_network(url: str, file: Path) -> None:
    raise AssertionError(f"the script asked the network for {url}")


def run(pin: Pin, download, *arguments: str, environ: dict[str, str] | None = None, checkout: Path | None = None):
    return fetch_cache.main(
        list(arguments), pin=pin, download_file=download, environ=environ or {}, checkout=checkout or Path("absent")
    )


def test_a_fetch_puts_cache_and_keys_side_by_side_and_leaves_no_partial_folder(tmp_path, server, pin) -> None:
    downloads = Downloads(server)
    snapshot = tmp_path / "new/430"

    assert run(pin, downloads, "--dest", str(snapshot)) == 0

    assert downloads.urls == ["https://example.org/disk.zip", "https://example.org/keys.zip"]
    assert (snapshot / "cache/main_file_cache.dat2").read_bytes() == DAT2
    assert (snapshot / "keys/12338.txt").read_bytes() == KEY
    assert [path.name for path in snapshot.parent.iterdir()] == ["430"]


def test_the_result_moves_into_place_in_one_rename(tmp_path, server, pin, monkeypatch) -> None:
    renames = []
    real_rename = fetch_cache.os.rename

    def rename(source, target):
        renames.append((Path(source).name, Path(target)))
        assert not Path(target).exists()
        real_rename(source, target)

    monkeypatch.setattr(fetch_cache.os, "rename", rename)
    snapshot = tmp_path / "430"

    assert run(pin, Downloads(server), "--dest", str(snapshot)) == 0
    assert renames == [("unpacked", snapshot)]


def test_a_download_of_the_wrong_size_is_deleted_and_nothing_is_put_in_place(tmp_path, server, pin, capsys) -> None:
    (server / "disk.zip").write_bytes(b"short")
    snapshot = tmp_path / "430"

    assert run(pin, Downloads(server), "--dest", str(snapshot)) == 1

    assert "disk.zip has 5 bytes, and the pin says" in capsys.readouterr().out
    assert list(tmp_path.glob("*430*")) == []


def test_a_download_of_the_right_size_and_the_wrong_hash_is_deleted(tmp_path, server, pin, capsys) -> None:
    (server / "keys.zip").write_bytes(bytes(pin.archives[1].size))
    snapshot = tmp_path / "430"

    assert run(pin, Downloads(server), "--dest", str(snapshot)) == 1

    assert "keys.zip does not have the SHA-256 of the pin" in capsys.readouterr().out
    assert list(tmp_path.glob("*430*")) == []


def test_the_size_is_checked_before_the_hash(tmp_path, server, pin, monkeypatch) -> None:
    hashed = []
    monkeypatch.setattr(fetch_cache, "sha256_of", lambda file: hashed.append(file.name) or "")
    (server / "disk.zip").write_bytes(b"short")

    assert run(pin, Downloads(server), "--dest", str(tmp_path / "430")) == 1
    assert hashed == []


def test_a_file_that_was_in_place_is_kept_and_stops_the_fetch(tmp_path, pin, capsys) -> None:
    snapshot = tmp_path / "430"
    (snapshot / "cache").mkdir(parents=True)
    (snapshot / "cache/main_file_cache.dat2").write_bytes(b"mine")

    assert run(pin, no_network, "--dest", str(snapshot)) == 1

    assert (snapshot / "cache/main_file_cache.dat2").read_bytes() == b"mine"
    assert "deletes no file that is already in place" in capsys.readouterr().out


def test_a_complete_snapshot_is_not_fetched_again(tmp_path, server, pin, capsys) -> None:
    snapshot = tmp_path / "430"
    assert run(pin, Downloads(server), "--dest", str(snapshot)) == 0

    assert run(pin, no_network, "--dest", str(snapshot)) == 0
    assert f"snapshot 430 is complete in {snapshot}" in capsys.readouterr().out


def test_check_uses_no_network_lists_what_is_missing_and_exits_1(tmp_path, pin, capsys) -> None:
    snapshot = tmp_path / "430"
    (snapshot / "cache").mkdir(parents=True)
    (snapshot / "cache/main_file_cache.dat2").write_bytes(DAT2)

    assert run(pin, no_network, "--check", "--dest", str(snapshot)) == 1

    out = capsys.readouterr().out
    assert "cache/main_file_cache.idx255 is missing" in out
    assert "keys/ holds 0 key files, and the pin says 1" in out
    assert "main_file_cache.dat2 is missing" not in out


def test_check_names_a_dat2_file_with_the_wrong_content(tmp_path, pin, capsys) -> None:
    snapshot = tmp_path / "430"
    (snapshot / "cache").mkdir(parents=True)
    (snapshot / "keys").mkdir()
    (snapshot / "cache/main_file_cache.dat2").write_bytes(bytes(len(DAT2)))
    (snapshot / "cache/main_file_cache.idx255").write_bytes(INDEX)
    (snapshot / "keys/12338.txt").write_bytes(KEY)

    assert run(pin, no_network, "--check", "--dest", str(snapshot)) == 1
    assert "cache/main_file_cache.dat2 does not have the SHA-256 of the pin" in capsys.readouterr().out


def test_check_exits_0_on_a_complete_snapshot(tmp_path, server, pin) -> None:
    snapshot = tmp_path / "430"
    assert run(pin, Downloads(server), "--dest", str(snapshot)) == 0

    assert run(pin, no_network, "--check", "--dest", str(snapshot)) == 0


def test_the_default_destination_is_the_git_ignored_folder_of_the_checkout(tmp_path, server, pin) -> None:
    assert run(pin, Downloads(server), checkout=tmp_path) == 0

    assert (tmp_path / ".openrs2/430/cache/main_file_cache.dat2").read_bytes() == DAT2


def test_a_worktree_fetches_into_the_main_checkout(tmp_path, server, pin) -> None:
    git_dir = tmp_path / "main/.git/worktrees/tree"
    git_dir.mkdir(parents=True)
    (git_dir / "commondir").write_text("../..\n")
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (worktree / ".git").write_text(f"gitdir: {git_dir}\n")

    assert run(pin, Downloads(server), checkout=worktree) == 0

    assert (tmp_path / "main/.openrs2/430/keys/12338.txt").read_bytes() == KEY
    assert not (worktree / ".openrs2").exists()


def test_the_variable_wins_and_the_script_writes_nothing_into_the_folder_it_names(tmp_path, pin, capsys) -> None:
    named = tmp_path / "named/cache"
    named.mkdir(parents=True)

    assert run(pin, no_network, environ={CACHE_VARIABLE: str(named)}, checkout=tmp_path / "checkout") == 1

    assert list(named.iterdir()) == []
    assert not (tmp_path / "checkout").exists()
    assert "writes nothing into a folder that the variable names" in capsys.readouterr().out


def test_an_archive_with_a_member_outside_cache_and_keys_is_refused(tmp_path, server, pin, capsys) -> None:
    bad = archive_of(server, "disk.zip", {"cache/main_file_cache.dat2": DAT2, "../outside.txt": b"x"})
    bad_pin = Pin(pin.openrs2_id, pin.revision, pin.url, (bad, pin.archives[1]), pin.cache_files, pin.dat2_sha256, 1)

    assert run(bad_pin, Downloads(server), "--dest", str(tmp_path / "430")) == 1

    assert "outside cache/ and keys/" in capsys.readouterr().out
    assert not (tmp_path / "outside.txt").exists()
    assert list(tmp_path.glob("*430*")) == []
