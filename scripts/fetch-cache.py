#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Fetches the cache of OpenRS2 snapshot 430 (revision 149), which the tests and the scripts of this repo read.

    uv run scripts/fetch-cache.py [--dest <folder>] [--check]

The script downloads disk.zip and keys.zip from the OpenRS2 Archive. It checks the size and then the SHA-256 of each
download against the pin in scripts/pinned_cache.py, and deletes a download that fails. It unpacks cache/ and keys/
side by side into a partial folder next to the destination, checks the result, and moves it into place in one rename.
It deletes no file that was already in place: a destination that is not empty and not complete stops the script.

Without --dest the destination is .openrs2/430/ in the main checkout, which git ignores, so every worktree shares
one copy. When RSPS_SNAPSHOT_430_CACHE is set, it wins: the script checks the folder that it names and writes
nothing there.

--check uses no network. It lists what is missing from the destination and exits 1, or exits 0 when the snapshot
is complete.
"""

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path, PurePosixPath

from pinned_cache import CACHE_VARIABLE, DAT2, FETCH_COMMAND, PIN, REPO, Archive, Pin, fetch_folders

UNPACKED_FOLDERS = ("cache", "keys")
DOWNLOAD_TIMEOUT_SECONDS = 60


class FetchError(Exception):
    pass


def sha256_of(file: Path) -> str:
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def missing_parts(snapshot: Path, pin: Pin) -> list[str]:
    problems = []
    for name, size in pin.cache_files.items():
        file = snapshot / "cache" / name
        if not file.is_file():
            problems.append(f"cache/{name} is missing")
        elif file.stat().st_size != size:
            problems.append(f"cache/{name} has {file.stat().st_size:,} bytes, and the pin says {size:,}")
    if not problems and sha256_of(snapshot / "cache" / DAT2) != pin.dat2_sha256:
        problems.append(f"cache/{DAT2} does not have the SHA-256 of the pin")
    key_files = len(list((snapshot / "keys").glob("*.txt")))
    if key_files != pin.key_files:
        problems.append(f"keys/ holds {key_files:,} key files, and the pin says {pin.key_files:,}")
    return problems


def download(url: str, file: Path) -> None:
    with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response, file.open("wb") as out:
        shutil.copyfileobj(response, out)


def check_download(file: Path, archive: Archive) -> None:
    size = file.stat().st_size
    if size != archive.size:
        file.unlink()
        raise FetchError(f"{archive.name} has {size:,} bytes, and the pin says {archive.size:,}")
    if sha256_of(file) != archive.sha256:
        file.unlink()
        raise FetchError(f"{archive.name} does not have the SHA-256 of the pin")


def unpack(file: Path, folder: Path) -> None:
    with zipfile.ZipFile(file) as archive:
        for member in archive.infolist():
            parts = PurePosixPath(member.filename).parts
            if not parts or parts[0] not in UNPACKED_FOLDERS or ".." in parts:
                raise FetchError(f"{file.name} holds {member.filename}, which is outside cache/ and keys/")
        archive.extractall(folder)


def fetch(snapshot: Path, pin: Pin, download_file: Callable[[str, Path], None]) -> None:
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=snapshot.parent, prefix=f".{snapshot.name}.partial-") as work:
        unpacked = Path(work) / "unpacked"
        for archive in pin.archives:
            file = Path(work) / archive.name
            try:
                download_file(pin.url + archive.name, file)
            except OSError as error:
                raise FetchError(f"the download of {archive.name} failed: {error}") from error
            check_download(file, archive)
            unpack(file, unpacked)
        problems = missing_parts(unpacked, pin)
        if problems:
            raise FetchError("the archives do not hold the snapshot of the pin: " + "; ".join(problems))
        if snapshot.is_dir():
            snapshot.rmdir()
        os.rename(unpacked, snapshot)


def main(
    arguments: list[str] | None = None,
    pin: Pin = PIN,
    download_file: Callable[[str, Path], None] = download,
    environ: Mapping[str, str] | None = None,
    checkout: Path = REPO,
) -> int:
    environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dest", type=Path, help="the folder that gets cache/ and keys/")
    parser.add_argument("--check", action="store_true", help="use no network, list what is missing and exit 1")
    options = parser.parse_args(arguments)

    named = environ.get(CACHE_VARIABLE) if options.dest is None else None
    if options.dest is not None:
        snapshot = options.dest
    elif named:
        snapshot = Path(named).expanduser().parent
    else:
        folders = fetch_folders(checkout)
        snapshot = next((folder for folder in folders if not missing_parts(folder, pin)), folders[-1])

    problems = missing_parts(snapshot, pin)
    if not problems:
        print(f"snapshot {pin.openrs2_id} is complete in {snapshot}")
        return 0
    if options.check:
        print(f"snapshot {pin.openrs2_id} is not complete in {snapshot}:")
        for problem in problems:
            print(f"  {problem}")
        print(f"Run `{FETCH_COMMAND}` to fetch it.")
        return 1
    if named:
        print(f"{CACHE_VARIABLE} names a cache folder whose snapshot is not complete in {snapshot}:")
        for problem in problems:
            print(f"  {problem}")
        print("The script writes nothing into a folder that the variable names. Unset the variable, or pass --dest.")
        return 1
    if snapshot.exists() and (not snapshot.is_dir() or any(snapshot.iterdir())):
        print(f"{snapshot} is in place and is not a complete snapshot.")
        print("The script deletes no file that is already in place. Move it away, or pass another --dest.")
        return 1
    try:
        fetch(snapshot, pin, download_file)
    except FetchError as error:
        print(f"the fetch failed: {error}")
        return 1
    print(f"snapshot {pin.openrs2_id} is in place in {snapshot}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
