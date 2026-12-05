---
name: change-region-import
description: Change how a region is read or imported, with the decisions in force, the fixture region and its second reader, the tests that need the cache, and how to measure the import.
---

# Change region import

## Read first

- The decisions in force: ADR [0022](../../../docs/adr/0022-the-region-import-checks-each-value-against-a-second-reader.md) (each value is checked against a second reader), [0023](../../../docs/adr/0023-the-region-import-reads-neighbour-terrain-and-gives-contoured-locs-their-own-mesh.md) (neighbour terrain, contoured locs), [0024](../../../docs/adr/0024-model-to-object-shares-materials-through-a-dict-that-the-caller-owns.md) (shared materials), [0027](../../../docs/adr/0027-the-region-import-bakes-the-loc-light.md) (the loc light), [0033](../../../docs/adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md) (the key of a saved region) and [0034](../../../docs/adr/0034-the-wall-decoration-clearance-moves-objects-along-their-mean-face-normal.md) (wall decorations).
- The code: [formats/region.py](../../../src/rsps_toolkit/formats/region.py) and [formats/region_loc.py](../../../src/rsps_toolkit/formats/region_loc.py) read the cache and import no `bpy`. [blender/region_import.py](../../../src/rsps_toolkit/blender/region_import.py) builds the objects. A script of another repo enters through [blender/scripting.py](../../../src/rsps_toolkit/blender/scripting.py).

## The fixture region

`tests/fixtures/region/` holds region 48_50: its landscape group and keys, the terrain of the region and its eight neighbours, and the loc, floor and texture definitions it needs. The expected values come from [RegionReference.java](../../../tests/fixtures/RegionReference.java), which reads the same files with RuneLite's cache library. It has one mode per reference file: `landscape`, `terrain`, `floors` and `locs`. Its header gives the class path of each mode. The terrain mode needs cache library 1.9.0. With 1.13.6 it reads past the end of the group, because that version reads each terrain opcode as 16 bits and snapshot 430 stores 8 bits.

A change that reads a new value adds a mode or a field to the reference first, and then the test. Never write an expected value from the code under test.

## Tests

```bash
uv run pytest tests/unit -k region
scripts/test-blender.sh tests/blender/test_region_import.py tests/blender/test_region_files.py
```

The tests marked `needs_snapshot_430` import real regions and skip without the cache. Run them with `RSPS_SNAPSHOT_430_CACHE` set before you report a change of the import as checked ([run Blender tests](../run-blender-tests/SKILL.md)).

## Measure

[measure-region-materials.py](../../../scripts/measure-region-materials.py) imports a region under cProfile and prints the import time. Its docstring lists the other subcommands.

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup --python-exit-code 1 --python scripts/measure-region-materials.py -- \
    build <path to cache> <new-empty-dir> --region 48_50
```

[check-region-import-time.py](../../../scripts/check-region-import-time.py) compares the import time of regions 48_50, 50_53 and 51_49 with the time at commit `f51532e`. It times both in the same run, best of three, and exits 1 when a region is less than 15% faster. Run it when no other Blender runs on the machine, because a second Blender changes the times.

```bash
RSPS_SNAPSHOT_430_CACHE=<path to cache> uv run scripts/check-region-import-time.py
```

Give a time as the best of three runs, with the region and the machine. The known hot spots are in [the Scim.GG comparison](../../../docs/research/scimgg-comparison.md#3-three-measured-hot-spots).
