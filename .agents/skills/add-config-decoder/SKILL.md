---
name: add-config-decoder
description: Add a decoder for a definition type of the snapshot 430 cache, with fixtures from the cache and expected values from a second reader.
---

# Add a config decoder

Use this for a new definition type of the cache (a config group of index 2, or another opcode list). [formats/spot_effect.py](../../../src/rsps_toolkit/formats/spot_effect.py) with [test_spot_effect.py](../../../tests/unit/test_spot_effect.py) is a short example of steps 1, 2 and 5. The NPC decoder ([formats/npc_definition.py](../../../src/rsps_toolkit/formats/npc_definition.py)) is the example of steps 3 and 4.

## Steps

1. **Find the opcode table in the client.** Follow [name a client symbol](../name-client-symbol/SKILL.md) to find the decode method. Write what you read to a file in `docs/research/`, with the class, the method and the offsets, as [spot-effects.md](../../../docs/research/spot-effects.md) does.
2. **Write the decoder** as a module of `src/rsps_toolkit/formats/`. It does not import `bpy`.
   - `decode_<type>(id, data)` reads opcodes until the closing opcode 0 and returns a frozen dataclass. A field that no opcode sets keeps the default of the client.
   - It raises `ValueError` for an opcode that it does not know, and for bytes after the closing opcode. Never relax either check: they stop a wrong parse from passing without notice.
   - `read_<type>(store, id)` reads the group from a `Js5Store` and raises `NotInCacheError` for an id that the cache lacks.
   - The docstring names the client method that the decoder follows.
3. **Copy the fixtures from the cache, unchanged.** [extract-config-fixtures.py](../../../scripts/extract-config-fixtures.py) copies the kits, the style enums and the test NPCs to `tests/fixtures/`. It has no call for another group, so add a `write(...)` call there. The script stops when an existing file differs from the cache.

   ```bash
   uv run scripts/extract-config-fixtures.py --cache <openrs2-430 folder>/cache
   ```

4. **Get the expected values from a second reader.** A reference program in `tests/fixtures/` writes them: RuneLite's cache library (such as [NpcReference.java](../../../tests/fixtures/NpcReference.java)) or the unchanged client (such as [record_npc.py](../../../tests/fixtures/record_npc.py)). Never write an expected value from the decoder under test ([Coding standards](../../../CODING_STANDARDS.md)). Where the client and RuneLite disagree, the client wins.
5. **Write the tests** in `tests/unit/`: each fixture against its reference, an unknown opcode refused, and bytes after the closing opcode refused.

## Verify

```bash
uv run pytest tests/unit/test_<type>.py
prek run --all-files
```

A field whose meaning you did not check against the client stays marked as unverified in its docstring.
