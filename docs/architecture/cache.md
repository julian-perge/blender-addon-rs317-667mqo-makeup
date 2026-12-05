# Cache

This file is the subsystem doc of cache in the [architecture index](README.md): the js5 store, the cache profile, the definition decoders, the pinned snapshot and how the code finds a cache. Task guides: [Inspect the cache](../../.agents/skills/inspect-cache/SKILL.md) and [Add a config decoder](../../.agents/skills/add-config-decoder/SKILL.md).

## What it does now

The extension reads a cache in place, as an OpenRS2 download unpacks it: a folder with `main_file_cache.dat2` and the `main_file_cache.idx<n>` files. No code of `src/` writes a cache file.

Every read goes through `Js5Store` of `formats/js5.py`. `raw` gathers the stored bytes of one group. `container` decompresses them, and decrypts them first when the caller passes four XTEA keys. `files` splits a group into its files. `group_named` finds a group by the hash of its name. `check` compares the CRC32 of a group with the reference table of its index. A store keeps each reference table that it has read for as long as the store lives.

The store checks no client revision and no OpenRS2 snapshot ID. The decoders tie the code to the pinned snapshot, which is snapshot 430 with a revision 149 cache. The kit, enum, item, underlay, overlay and loc decoders each refuse an opcode that they do not know and bytes after the closing opcode 0. The texture and sprite decoders read a fixed layout and refuse bytes that it leaves unread.

`CacheProfile` of `formats/cache_profile.py` serves the player code. NPCs, items, spot effects and chatheads take their models from its `load_model`. It holds four catalogs: the kits, the kit names, the item definitions and the worn items. It parses a catalog again when the modified time of the data file, of `idx2` or of `idx255` changes. A missing file, group or definition is a `MissingResourceError`, and a config group whose CRC32 does not match is a `DamagedCacheError`. `shared_profile` keeps one profile for each cache folder until the add-on is unregistered.

The code finds a cache in three ways:

- **The add-on.** The Cache folder preference names the `cache/` folder of an OpenRS2 download. `cache_folder` of `blender/preferences.py` returns it, or None when it is unset or the add-on is not enabled.
- **A script of another repo.** Each function of `blender/scripting.py` that reads the cache takes the cache folder as an argument.
- **Tests and repo scripts.** `find_cache` of `scripts/pinned_cache.py` returns the folder that `RSPS_SNAPSHOT_430_CACHE` names, when that folder holds `main_file_cache.dat2`, and None when it does not. When the variable is not set, it returns `.openrs2/430/cache` of the checkout, or of the main checkout when the checkout is a worktree that has none. `scripts/fetch-cache.py` downloads the pinned snapshot and checks it against `PIN`. With `--dest` it downloads into that folder. With the variable set and no `--dest`, it only checks the snapshot beside the named folder and writes nothing there. With neither, it takes the first complete `.openrs2/430/` of the checkout and of the main checkout, and when none is complete it downloads into the one of the main checkout. A test with the marker `needs_snapshot_430` skips when `find_cache` finds no cache, and fails when `RSPS_REQUIRE_CACHE` is 1. No code of `src/` calls `find_cache`.

The landscape keys are not in the cache folder. `load_landscape` of `formats/region.py` reads `keys/<region id>.txt` from the folder beside the cache folder and passes the keys to the store.

## Where the code is

| File | Role |
| --- | --- |
| `formats/js5.py` | Holds `Js5Store`, `unpack`, `xtea_decrypt`, `reference_table`, `split`, `name_hash` and the errors of a read. |
| `formats/cache_profile.py` | Holds `CacheProfile`, `shared_profile`, the read functions of kits, items and style enums, and `REVISION` and `SNAPSHOT_ID`, which an appearance preset stores. |
| `formats/_stream.py` | Holds `Reader`, which every decoder of this subsystem reads with, and `smart`, `encode_vertices` and `encode_faces`, which write sections of a model file. |
| `formats/kit_definition.py` | `decode_kit` returns a `Kit` of `formats/appearance.py`. |
| `formats/enum_definition.py` | `decode_enum` returns the keys and the integer or text values of an enum. |
| `formats/item_definition.py` | `decode_item` returns the worn models, the wear positions, the inventory model and the light values of an item. |
| `formats/floor_definition.py` | Decodes and reads underlays and overlays, with the HSL values that the client computes. The loc and NPC decoders import its `CONFIG_INDEX`. |
| `formats/loc_definition.py` | Decodes a loc, and reads the named locs with the locs that their impostors name. |
| `formats/sprite.py` | Decodes the frames of a sprite group and gives the palette indices of a frame on its canvas. |
| `formats/texture.py` | Decodes and reads texture definitions with their sprite groups, and makes the 128 by 128 pixels of a texture at a brightness. |

The subsystem leans on modules of other subsystems: `blender/preferences.py` (package) for the Cache folder preference, `formats/region.py` (regions) for the landscape keys, and `formats/appearance.py` and `formats/kit_names.py` (players) for `Kit`, `WornItem`, the body and the kit names of `CacheProfile`. A session finds, fetches and inspects the cache with these repo scripts: `scripts/pinned_cache.py` holds `PIN` and `find_cache`, `scripts/fetch-cache.py` downloads and checks the pinned snapshot, and `scripts/cache.py` prints what the cache holds for one id. Of the three, only `scripts/cache.py` reads through the subsystem. Other scripts under `scripts/` also read a cache with `Js5Store`, such as `scripts/generate-item-wear.py` and `scripts/round-trip-cache.py`. `tests/js5_builder.py` writes small caches for tests.

## Rules

No single module holds the index and group numbers. A reader defines the numbers that it reads. "Section 2" is section 2 of [RuneLite cache research](../research/runelite-cache.md).

| Data | Index and group | Module of the constant | Source of the number |
| --- | --- | --- | --- |
| Reference tables | index 255 | `formats/js5.py` | Section 2 |
| Frames, frame maps | index 0, index 1 | `animation/clip.py` (animation) | Section 2 |
| Config | index 2 | `formats/cache_profile.py`, `formats/floor_definition.py`, `formats/spot_effect.py` and `animation/clip.py`, each with its own `CONFIG_INDEX` | Section 2 |
| Kits, enums, items | groups 3, 8, 10 | `formats/cache_profile.py` | RuneLite `ConfigType`, named in the module docstring |
| Underlays, overlays, locs | groups 1, 4, 6 | `formats/floor_definition.py`, `formats/loc_definition.py` | The module docstrings name none |
| NPCs, spot effects | groups 9, 13 | `formats/npc_definition.py`, `formats/spot_effect.py` (npcs-and-effects) | The module docstrings name none |
| Sequences | group 12 | `animation/clip.py` (animation) | Section 2 |
| Terrain, landscape | index 5, groups named `m<x>_<y>` and `l<x>_<y>` | `formats/region.py` (regions) | "Region" in [GLOSSARY.md](../../GLOSSARY.md) |
| Models | index 7, file 0 of the group with the model id | `formats/cache_profile.py` | Section 2 |
| Sprites, textures | index 8, and group 0 of index 9 | `formats/texture.py` | `TextureProvider.java` 64 to 71 of the 2018 client |

Each rule names its function and then its source. Rules 1 to 5 name classes of the RuneLite cache library, from the docstrings of `formats/js5.py`. Rules 9 to 13 name lines of the 2018 Old School client ([Model format references](../research/model-formats.md), "Reference sources"), and their tests compare with RuneLite's loaders.

1. An index file holds 6 bytes for each group: 3 bytes of size and 3 bytes of first sector. A sector is 520 bytes. Its header is 8 bytes, or 10 for a group id above 65535, and holds the group, the part number, the next sector and the index (`Js5Store.raw`; `DiskStorage`, and `DataFile.java` 97 to 145 in section 2).
2. A container starts with a compression kind and a 4-byte length. Kind 0 is stored, kind 1 is bzip2 without its header, kind 2 is gzip. Kinds 1 and 2 hold 4 bytes of expanded length, which `unpack` checks (`unpack`; `Container`).
3. With keys, the bytes after the 5-byte header are decrypted with XTEA: 32 rounds on each block of 8 bytes, and the last bytes, fewer than 8, stay as they are (`xtea_decrypt`, `unpack`; `Xtea.decrypt`, `Container.decompress`).
4. The CRC32 of a group covers its container without the 2-byte version that can follow it (`Js5Store.check`; `Container`).
5. A reference table lists the group ids as differences, then the name hashes when flag 1 is set, then the CRC32 values, then the file ids of each group. Protocol 6 and above has a 4-byte version first. Protocol 7 reads the counts and ids as smart numbers (`reference_table`; `IndexData`). A name hash is a signed 32-bit number (`name_hash`; `Djb2.hash`).
6. A group of several files ends with a chunk count, and before it a table of size differences for each chunk and file (`split`). Its docstring names no class of the RuneLite cache library.
7. A kit follows RuneLite's `KitLoader` at commit bb0fa42b3, and an enum its `EnumLoader`. `decode_kit` refuses opcodes 5 and 65 to 74, and `decode_enum` opcodes 7 and 8. The docstrings say that no kit or enum of snapshot 430 uses opcodes 5, 70 to 74, 7 or 8.
8. An item follows RuneLite's `ItemLoader` and `EntityOpsLoader` at the same commit, and `decode_item` reads every opcode that they read. The contrast is the signed byte of opcode 114 times 5 (`iz.v` offsets 1576 to 1587 of gamepack 149, [the item light](../research/item-light.md), section "`iz.v(LBuffer;I)V` is the decoder").
9. An underlay has one opcode, the colour. Its hue is scaled by its hue multiplier, and the hue of an overlay by 256 (`decode_underlay`, `decode_overlay`; `FloorUnderlayDefinition.java` 61 to 170, `Overlay.java` 97 to 211).
10. A loc keeps its first list of models and skips a later one. Its offsets are signed, where RuneLite's `ObjectLoader` reads them unsigned. Its contrast is a signed byte times 25 (`decode_loc`; `ObjectComposition.java` 347 to 513).
11. A sprite group ends with its frame count, and its palette and frame sizes stand before that. A stored palette colour of 0 becomes 1. A frame with flag 0 stores rows, and with flag 1 columns (`decode_sprites`; `class171.java` 314 to 379).
12. A texture definition names 1 to 4 sprite groups, and only flag 1 makes it opaque. RuneLite reads any flag other than 0 as opaque. The docstring says that both agree on every texture of snapshot 430 (`decode_texture`; `Texture.java` 38 to 79).
13. The pixels of a texture come from frame 0 of each sprite group. A sprite after the first writes only when its operation is 0, and it then replaces all pixels. A colour with top byte 3 tints the grey palette entries. Each channel becomes `(c / 256) ** brightness * 256` (`texture_pixels`; `Texture.java` 85 to 179, `Graphics3D.java` 246 to 257).

## Decisions in force

- [ADR 0017](../adr/0017-read-caches-directly-without-317-and-667-code.md): the add-on reads an OpenRS2 download directly, and the Cache folder preference is the only cache setting. ADR 0022 replaces its sentence on textures for the region import. Its sentence on tests names only `RSPS_SNAPSHOT_430_CACHE`, and `find_cache` also finds the fetched copy.
- [ADR 0022](../adr/0022-the-region-import-checks-each-value-against-a-second-reader.md): the landscape keys sit beside the cache folder with no preference of their own, the region import decodes textures from index 9 and sprites from index 8, and a second reader checks each decoded value. ADR 0023 corrects the name of the key file.
- [ADR 0023](../adr/0023-the-region-import-reads-neighbour-terrain-and-gives-contoured-locs-their-own-mesh.md): the region id names a key file, as `keys/12338.txt` for `l48_50`.
- [ADR 0013](../adr/0013-wear-positions-come-from-cache-2757.md): the wear positions come from cache 2757, which `scripts/generate-item-wear.py` decodes with `decode_item`.
- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): a function of `blender/scripting.py` gets the cache folder as a `Path` and reads no preference.
- [ADR 0033](../adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md): the key of a saved region holds the size and the modified time of the cache data file and of the key file.

No ADR records the pinned snapshot. For the shared profile and the modified-time rule of the catalogs, the docstrings of `formats/cache_profile.py` name issue 29, decisions 2 and 3, and no ADR.

## Known limitations

[Open questions](../open-questions.md), section "cache", has no entry.

- **Read only.** The extension writes no group to a cache. The export writes model files, not a changed cache.
- **Snapshot 430 only.** A cache of another revision can hold opcodes or layouts that the decoders refuse. For a kit or an enum, the panel shows the decoder error and says that the cache is probably of another snapshot (`_decode_failure` in `blender/appearance_props.py`). Section 3 of the cache research lists what the decoders refuse in a newer cache.
- **No LZMA.** `unpack` refuses a compression kind other than 0, 1 and 2, so a read of such a group fails with "Unknown container compression".
- **The CRC32 is checked only after a catalog fails to load.** `raw`, `container` and `files` compare no CRC32. In `src/`, only `CacheProfile` calls `check`, for the config groups of the failed catalog. Damage in any other group shows in one of three ways, and none says that the cache is damaged: a broken sector chain is a `ValueError` of `Js5Store.raw`, damaged compressed bytes are an error of the decompressor or of a decoder, and damaged bytes of an uncompressed group (kind 0) that a decoder accepts give wrong data with no error.
- **A wrong key on a stored group.** `unpack` raises `DecryptionError` only when the decrypted bytes do not decompress. A wrong key on a group of kind 0 gives wrong bytes and no error from the store.
- **A kept store does not see a replaced cache.** `blender/appearance_clip_cache.py` keeps its stores in a dict that no code clears. After the cache files change in the same folder, clip reads use the old reference tables.
- **Decoders keep part of a definition.** `decode_enum` drops the key type, the value type and the defaults. `decode_loc` keeps the fields that the region scenery needs. `decode_texture` drops the average colour and the direction and speed of an animated texture, so a texture that moves in the client stands still.
- **A texture with no sprite.** `texture_pixels` refuses a texture whose sprite group is missing or has no frames, where the client draws the average colour. The user gets an error.
