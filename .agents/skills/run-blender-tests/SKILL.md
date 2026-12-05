---
name: run-blender-tests
description: Run the tests of tests/blender in headless Blender, with one file during a change, the whole suite in the push hook, and the tests that need the snapshot 430 cache.
---

# Run Blender tests

[test-blender.sh](../../../scripts/test-blender.sh) runs `tests/blender/` in headless Blender. It imports the extension from `src/` and needs no installed extension.

## During a change

Run only the test files of the area you changed. Set the throwaway profile first, so that the run leaves the real preferences alone.

```bash
export BLENDER_USER_RESOURCES="$PWD/.blender-test-profile"
scripts/test-blender.sh tests/blender/<file>
scripts/test-blender.sh tests/blender/<file> -k <part of a test name>
```

With arguments, one Blender runs pytest with them. `BLENDER` names another Blender binary. On Windows, run the script in Git Bash with `BLENDER` set to `blender.exe`.

## The whole suite

Do not run it before a commit. The pre-push hook runs it once, when the push changes a file that the tests read. The `files` pattern of the `blender-tests` hook in [prek.toml](../../../prek.toml) lists those files. A Blender test that starts to read a file outside `src/` and `tests/` must add that file to the pattern.

With no arguments, the script starts one Blender per CPU core (`BLENDER_TEST_JOBS=<n>` sets another number). Each runs its own share of the tests. The script prints one result line per share, then the full output of each share that failed. When the push hook fails, fix the failure, commit and push again.

## Tests that need the cache

Tests in `test_npc.py`, `test_region_import.py`, `test_scripting.py`, `test_appearance_clip.py` and `test_region_files.py` read snapshot 430. They skip when `RSPS_SNAPSHOT_430_CACHE` does not name the `cache/` folder of that snapshot. A run without the variable is therefore not a full run: say so in the report of the change.

```bash
RSPS_SNAPSHOT_430_CACHE=<path to cache> scripts/test-blender.sh tests/blender/test_region_import.py
```

## A run that hangs

A test with a model whose faces repeat a vertex carries `@pytest.mark.timeout(10, method="thread")`. The thread method ends the whole Blender run with exit code 1. No timeout stops a hang inside a bmesh call: stop that Blender by hand.

For installed-extension checks and cache round trips, read [Blender execution and packaging](../../../docs/agents/blender.md).
