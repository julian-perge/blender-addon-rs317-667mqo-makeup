---
name: inspect-cache
description: Look at what the snapshot 430 cache holds for one id with scripts/cache.py, in place of a new probe script, and trace the groups that a region read uses.
---

# Inspect the cache

Use [scripts/cache.py](../../../scripts/cache.py) when a task needs the value of a field, the models of a definition or the bytes of a group. Do not write a new probe script for that. The script reads with the decoders of the add-on, so it shows what the add-on sees. It is not a second reader: never take an expected value of a test from its output ([Coding standards](../../../CODING_STANDARDS.md)).

The script finds the cache with `find_cache` of [scripts/pinned_cache.py](../../../scripts/pinned_cache.py). `--cache <path to cache>` names another cache folder. When it finds no cache, it prints the command that fetches one and exits 2. When the folder that `--cache` names holds no cache, it says so and exits 2.

## Which subcommand

| Question | Command |
| --- | --- |
| Which models, clips and colours does an NPC have? | `uv run scripts/cache.py npc <id>` |
| Which models does a loc have for each loc type, and which loc does a placement of it show? | `uv run scripts/cache.py loc <id>` |
| Which worn models, wear positions and inventory model does an item have? | `uv run scripts/cache.py item <id>` |
| Which frames, durations and held items does a sequence have? | `uv run scripts/cache.py sequence <id>` |
| How many vertices and faces does a model have, which sections does it store, and which faces carry a face alpha of 254 or 255 or a face render type above 1? | `uv run scripts/cache.py model <id>` |
| How many placements does a region have, and which locs and models do its level 0 placements need? | `uv run scripts/cache.py region <x> <y>` |
| Why does a region show a wrong model or no model? Which groups does a region fixture need? | `uv run scripts/cache.py region <x> <y> --trace` |
| Is a group in the cache, how is it stored, does its CRC32 match, and which files does it hold? | `uv run scripts/cache.py group <index> <group> --files` |

Each subcommand prints one line for each field. Add `--json` when a program reads the output.

## Follow an id

Start at the definition and follow the ids that it prints:

```bash
uv run scripts/cache.py npc 3127        # models, stand and walk
uv run scripts/cache.py model 9319      # one id of the models line
uv run scripts/cache.py sequence 2650   # the id of the stand line
```

An id that the cache lacks, or bytes that the decoder refuses, give one line on stderr and the exit code 1.

## Trace a region

`region <x> <y> --trace` prints each step from the region to its models:

1. `map_files`: the terrain groups of the region and its 8 neighbours and the landscape group, each with its group id in index 5 and whether the cache holds it.
2. `key` and `key_file`: whether `keys/<region id>.txt` is there. With no key file the region has no placements.
3. `placements` and `level_0_placements`: the count in the landscape, and the count that the region import builds.
4. `locs`: each loc id with the loc that it shows, the count of its placements and its model ids for each loc type of those placements. A `shown_loc` of `none` is an impostor of -1, which shows nothing.
5. `missing_models`: the model ids that the cache lacks.
6. `groups_read`: each index and group that the read used. Index 255 holds the reference tables.

Use `groups_read` to choose the groups of a fixture, so that a scenery test does not need the whole cache. The trace covers the terrain, the landscape, the loc definitions and the models. It does not cover the floors, the textures and the sprites, which [tests/js5_builder.py](../../../tests/js5_builder.py) copies from `tests/fixtures/region/`.

## Limits

- `region` lists locs and models for level 0 only, because the region import builds only level 0.
- `group` does not decrypt. For a landscape group it prints the stored size and the CRC32 check, and says that the group does not unpack.

## Verify a change of the script

```bash
uv run pytest tests/unit/test_cache_script.py tests/unit/test_docs_inspect_cache.py
prek run --all-files
```
