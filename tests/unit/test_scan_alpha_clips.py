import subprocess
import sys
from pathlib import Path

import pytest
from pinned_cache import find_cache

SNAPSHOT_430 = find_cache() or Path()
SCRIPT = Path(__file__).parents[2] / "scripts/scan-alpha-clips.py"


@pytest.mark.needs_snapshot_430
def test_scan_of_snapshot_430_finds_only_sequence_3364() -> None:
    # The two label groups of 3364 are the groups that the client's face alphas (`o`) form in the alpha-3364
    # recordings, for both bodies. The clip count of 217, and that no other clip is printed, come from this scan
    # alone: the fixture README records them, and no outside source checks them.
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--cache", str(SNAPSHOT_430)], capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == ["3364: 0 1 2 4 9 10 11 12 13 14 15 16 17 22 27 | 18 19 20 21 23 24 25 26"]
    assert result.stderr.strip() == "217 player clips have a face alpha transform"
