import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CACHE_VARIABLE = "RSPS_SNAPSHOT_430_CACHE"
REQUIRE_VARIABLE = "RSPS_REQUIRE_CACHE"
FETCH_FOLDER = Path(".openrs2/430")
FETCH_COMMAND = "uv run scripts/fetch-cache.py"
DAT2 = "main_file_cache.dat2"


@dataclass(frozen=True)
class Archive:
    name: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Pin:
    openrs2_id: int
    revision: int
    url: str
    archives: tuple[Archive, ...]
    cache_files: Mapping[str, int]
    dat2_sha256: str
    key_files: int


PIN = Pin(
    openrs2_id=430,
    revision=149,
    url="https://archive.openrs2.org/caches/runescape/430/",
    archives=(
        Archive("disk.zip", 39_546_930, "5dfd3dc88b49b5e0269267c88b68bbb8d57c5a7539e49a97c564daa8e40ae7d8"),
        Archive("keys.zip", 210_296, "cbcdaa63ad8a8fdf125835b93894cc52056471849b316f6cf797cdea3792e796"),
    ),
    cache_files={
        "main_file_cache.dat2": 54_526_200,
        "main_file_cache.idx0": 11_514,
        "main_file_cache.idx1": 10_218,
        "main_file_cache.idx2": 216,
        "main_file_cache.idx3": 3_588,
        "main_file_cache.idx4": 23_652,
        "main_file_cache.idx5": 18_156,
        "main_file_cache.idx6": 3_882,
        "main_file_cache.idx7": 199_176,
        "main_file_cache.idx8": 9_252,
        "main_file_cache.idx9": 6,
        "main_file_cache.idx10": 12,
        "main_file_cache.idx11": 1_638,
        "main_file_cache.idx12": 11_640,
        "main_file_cache.idx13": 8_688,
        "main_file_cache.idx14": 2_262,
        "main_file_cache.idx15": 1_536,
        "main_file_cache.idx16": 198,
        "main_file_cache.idx255": 102,
    },
    dat2_sha256="3c48913fa884d2d33f03af71cf4be05e6915263f939c545e1fefa6953bc7fedd",
    key_files=1138,
)


def main_checkout(checkout: Path) -> Path | None:
    dot_git = checkout / ".git"
    if not dot_git.is_file():
        return None
    git_dir = (checkout / dot_git.read_text().removeprefix("gitdir:").strip()).resolve()
    common = git_dir / "commondir"
    if not common.is_file():
        return None
    return (git_dir / common.read_text().strip()).resolve().parent


def fetch_folders(checkout: Path = REPO) -> list[Path]:
    folders = [checkout / FETCH_FOLDER]
    main = main_checkout(checkout)
    if main is not None:
        folders.append(main / FETCH_FOLDER)
    return folders


def find_cache(environ: Mapping[str, str] | None = None, checkout: Path = REPO) -> Path | None:
    environ = os.environ if environ is None else environ
    named = environ.get(CACHE_VARIABLE)
    folders = [Path(named).expanduser()] if named else [folder / "cache" for folder in fetch_folders(checkout)]
    return next((folder for folder in folders if (folder / DAT2).is_file()), None)


def no_cache_message(environ: Mapping[str, str] | None = None) -> str:
    environ = os.environ if environ is None else environ
    if environ.get(CACHE_VARIABLE):
        return f"{CACHE_VARIABLE} names a folder with no {DAT2}: point it at the cache/ folder of snapshot 430, or unset it and run `{FETCH_COMMAND}`"
    return f"no snapshot 430 cache: run `{FETCH_COMMAND}`, or set {CACHE_VARIABLE} to its cache/ folder"


def cache_is_required(environ: Mapping[str, str] | None = None) -> bool:
    environ = os.environ if environ is None else environ
    return environ.get(REQUIRE_VARIABLE) == "1"
