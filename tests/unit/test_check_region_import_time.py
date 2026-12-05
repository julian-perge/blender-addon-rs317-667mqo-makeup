import importlib.util
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts/check-region-import-time.py"
SPEC = importlib.util.spec_from_file_location("check_region_import_time", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)

# The owner set the threshold in the task of issue 204: the check fails when the import of a region is less than
# 15% faster than at commit f51532e.
REQUIRED_PERCENT = 15.0
BASELINE_COMMIT = "f51532e"
REGIONS = ("48_50", "50_53", "51_49")


def test_the_defaults_are_the_baseline_the_regions_and_the_threshold_of_the_task() -> None:
    assert check.BASELINE == BASELINE_COMMIT
    assert check.REGIONS == REGIONS
    assert check.REQUIRED_PERCENT == REQUIRED_PERCENT


def test_a_region_that_is_less_than_15_percent_faster_fails() -> None:
    baseline = {"48_50": 1000.0, "50_53": 1000.0, "51_49": 1000.0}
    current = {"48_50": 851.0, "50_53": 850.0, "51_49": 400.0}

    assert check.slow_regions(baseline, current, REQUIRED_PERCENT) == ["48_50"]


def test_a_region_that_became_slower_fails() -> None:
    assert check.slow_regions({"48_50": 1000.0}, {"48_50": 1100.0}, REQUIRED_PERCENT) == ["48_50"]


def test_the_report_names_each_slow_region_and_the_baseline() -> None:
    text = check.report({"48_50": 1000.0, "50_53": 2000.0}, {"48_50": 990.0, "50_53": 1000.0}, 15.0, "f51532e", "abc")

    assert text.splitlines()[-1] == "FAIL: 48_50 less than 15% faster than f51532e"
    assert "50_53" in text and "50.0%" in text


def test_the_report_passes_when_every_region_is_fast_enough() -> None:
    text = check.report({"48_50": 1000.0}, {"48_50": 850.0}, 15.0, "f51532e", "abc")

    assert text.splitlines()[-1] == "PASS: every region is at least 15% faster than f51532e"


def test_the_check_exits_2_and_names_the_cause_without_a_cache(tmp_path: Path) -> None:
    done = subprocess.run([sys.executable, str(SCRIPT), "--cache", str(tmp_path)], capture_output=True, text=True)

    assert done.returncode == 2
    assert done.stdout.startswith("cannot measure: no snapshot 430 cache")


def test_the_check_exits_2_and_names_the_cause_when_the_baseline_commit_is_unknown(tmp_path: Path) -> None:
    (tmp_path / "main_file_cache.dat2").write_bytes(b"")
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--cache", str(tmp_path), "--baseline", "no-such-commit"],
        capture_output=True,
        text=True,
        env=os.environ | {"BLENDER": sys.executable},
    )

    assert done.returncode == 2
    assert done.stdout.startswith("cannot measure: git ")
    assert "no-such-commit" in done.stdout


def test_the_time_of_a_region_is_the_best_of_both_blenders_of_its_tree() -> None:
    passes = [{"48_50": 1010.0, "50_53": 2000.0}, {"48_50": 1000.0, "50_53": 2100.0}]

    assert check.best_times(passes) == {"48_50": 1000.0, "50_53": 2000.0}


def test_the_trees_are_timed_in_an_order_that_favours_neither() -> None:
    assert check.ORDER == ("baseline", "checkout", "checkout", "baseline")
