#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Checks that a region import in headless Blender is faster than at a baseline commit.

    uv run scripts/check-region-import-time.py [--tree <checkout>] [--baseline <commit>] [--cache <path to cache>]

The check unpacks src/ of the baseline commit into a temporary folder. It starts four headless Blenders, in the order
baseline, checkout, checkout, baseline, so that a machine that slows down or speeds up during the run favours neither
tree. Each Blender imports each region with region_import.import_region into an empty file, --runs times. The time of
a region is the best of all its runs in both Blenders of its tree. The check prints one row per region and exits 1
when a region is less than the required percentage faster than the baseline. It exits 2 when it cannot measure.

The cache is the cache/ folder of OpenRS2 snapshot 430. --cache names it. Without --cache the check uses the cache
that scripts/pinned_cache.py finds: the folder that RSPS_SNAPSHOT_430_CACHE names, or the copy of scripts/fetch-cache.py.
BLENDER names another Blender binary. Both trees are timed in the same run on the same machine, so the result does not
depend on a stored time.
"""

import argparse
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASELINE = "f51532e"
REGIONS = ("48_50", "50_53", "51_49")
REQUIRED_PERCENT = 15.0
RUNS = 3
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
RESULT_MARK = "REGION_IMPORT_MS "
CANNOT_MEASURE = 2
ORDER = ("baseline", "checkout", "checkout", "baseline")


def percent_faster(baseline_ms: float, current_ms: float) -> float:
    return (baseline_ms - current_ms) / baseline_ms * 100


def slow_regions(baseline: dict[str, float], current: dict[str, float], required_percent: float) -> list[str]:
    return [region for region in baseline if percent_faster(baseline[region], current[region]) < required_percent]


def report(
    baseline: dict[str, float], current: dict[str, float], required_percent: float, baseline_name: str, tree_name: str
) -> str:
    lines = [
        f"baseline: {baseline_name}",
        f"checkout: {tree_name}",
        f"{'region':<8}{'baseline ms':>12}{'checkout ms':>13}{'faster':>9}{'required':>10}  result",
    ]
    slow = slow_regions(baseline, current, required_percent)
    for region in baseline:
        faster = percent_faster(baseline[region], current[region])
        result = "FAIL" if region in slow else "ok"
        lines.append(
            f"{region:<8}{baseline[region]:>12,.0f}{current[region]:>13,.0f}{faster:>8.1f}%{required_percent:>9.0f}%  {result}"
        )
    if slow:
        lines.append(f"FAIL: {', '.join(slow)} less than {required_percent:.0f}% faster than {baseline_name}")
    else:
        lines.append(f"PASS: every region is at least {required_percent:.0f}% faster than {baseline_name}")
    return "\n".join(lines)


def best_times(passes: list[dict[str, float]]) -> dict[str, float]:
    return {region: min(times[region] for times in passes) for region in passes[0]}


def time_in_blender(source: Path, cache: Path, runs: int, regions: list[str]) -> None:
    sys.path.insert(0, str(source))
    import bpy

    from rsps_toolkit.blender import face_materials, region_import

    best = {}
    for region in regions:
        x, y = (int(part) for part in region.split("_"))
        times = []
        for _ in range(runs):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            start = time.perf_counter()
            region_import.import_region(bpy.context.scene.collection, cache, x, y, face_materials.DEFAULT_BRIGHTNESS)
            times.append((time.perf_counter() - start) * 1000)
        best[region] = min(times)
    print(RESULT_MARK + json.dumps(best))


def measure(blender: str, source: Path, cache: Path, runs: int, regions: list[str]) -> dict[str, float]:
    command = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(Path(__file__).resolve())]
    command += ["--", "time-in-blender", str(source), str(cache), str(runs), *regions]
    done = subprocess.run(command, capture_output=True, text=True, env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
    for line in done.stdout.splitlines():
        if line.startswith(RESULT_MARK):
            return json.loads(line.removeprefix(RESULT_MARK))
    raise RuntimeError(f"Blender printed no times.\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}")


def git(tree: Path, *arguments: str) -> bytes:
    return subprocess.run(["git", "-C", str(tree), *arguments], capture_output=True, check=True).stdout


def tree_name(tree: Path) -> str:
    commit = git(tree, "rev-parse", "--short", "HEAD").decode().strip()
    branch = git(tree, "rev-parse", "--abbrev-ref", "HEAD").decode().strip()
    changed = " with uncommitted changes in src/" if git(tree, "status", "--porcelain", "--", "src").strip() else ""
    return f"{commit} ({branch}){changed}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", type=Path, default=REPO, help="the checkout to time (default: this checkout)")
    parser.add_argument("--baseline", default=BASELINE, help=f"the commit to compare with (default: {BASELINE})")
    parser.add_argument("--cache", type=Path, help="the cache/ folder of snapshot 430 (default: the cache found)")
    parser.add_argument("--regions", nargs="+", default=list(REGIONS), help="regions as <x>_<y>")
    parser.add_argument("--runs", type=int, default=RUNS, help=f"imports per region (default: {RUNS})")
    parser.add_argument("--required-percent", type=float, default=REQUIRED_PERCENT)
    arguments = parser.parse_args()

    from pinned_cache import DAT2, find_cache, no_cache_message

    if arguments.cache is not None and not (arguments.cache / DAT2).is_file():
        print("cannot measure: no snapshot 430 cache in the folder that --cache names")
        return CANNOT_MEASURE
    cache = arguments.cache or find_cache()
    if cache is None:
        print(f"cannot measure: {no_cache_message()}")
        return CANNOT_MEASURE
    blender = os.environ.get("BLENDER", BLENDER)
    if not Path(blender).is_file():
        print(f"cannot measure: no Blender at {blender}. Set BLENDER.")
        return CANNOT_MEASURE

    passes: dict[str, list[dict[str, float]]] = {"baseline": [], "checkout": []}
    try:
        with tempfile.TemporaryDirectory() as folder:
            with tarfile.open(fileobj=BytesIO(git(arguments.tree, "archive", arguments.baseline, "src"))) as archive:
                archive.extractall(folder, filter="data")
            sources = {"baseline": Path(folder) / "src", "checkout": arguments.tree / "src"}
            for name in ORDER:
                passes[name].append(measure(blender, sources[name], cache, arguments.runs, arguments.regions))
    except subprocess.CalledProcessError as error:
        print(f"cannot measure: {' '.join(error.cmd)} failed. {error.stderr.decode().strip()}")
        return CANNOT_MEASURE
    except RuntimeError as error:
        print(f"cannot measure: {error}")
        return CANNOT_MEASURE
    baseline, current = best_times(passes["baseline"]), best_times(passes["checkout"])

    print(f"Region import in headless Blender, best of {arguments.runs} runs in each of 2 Blenders per tree")
    print(report(baseline, current, arguments.required_percent, arguments.baseline, tree_name(arguments.tree)))
    return 1 if slow_regions(baseline, current, arguments.required_percent) else 0


if __name__ == "__main__":
    if "time-in-blender" in sys.argv:
        source, cache, runs, *regions = sys.argv[sys.argv.index("time-in-blender") + 1 :]
        time_in_blender(Path(source), Path(cache), int(runs), regions)
    else:
        sys.exit(main())
