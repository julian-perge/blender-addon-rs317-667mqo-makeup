# Agent reference

This file holds the details behind the rules of [AGENTS.md](../AGENTS.md). It has one section for each area of `AGENTS.md`, in the same order. The current module map is in [the architecture index](architecture/README.md).

## Every task

### Build

Build only when requested.

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B --command extension validate src/rsps_toolkit
mkdir -p dist
$B --command extension build --source-dir src/rsps_toolkit --output-dir dist
```

For packaging decisions, read the [Blender extension packaging research](research/blender-extension-packaging.md).

### Profile isolation

Use the throwaway profile so Blender runs leave the user's real preferences untouched:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
export BLENDER_USER_RESOURCES="$PWD/.blender-test-profile"
```

### Source-based runs and cache round trips

Source-based runs load `src/` directly and do not require an installed extension. `--factory-startup` is allowed here; `scripts/test-blender.sh` already supplies it.

```bash
scripts/test-blender.sh
$B -b --factory-startup --python-exit-code 1 --python scripts/round-trip-cache.py -- <path to cache> \
  --export-root <new-empty-dir> --report <new-report.json> [--ids <first>-<last>]
```

The round-trip script imports and exports every model of the cache with the OSRS149 profile, or only the models in the `--ids` range. Its docstring describes the report.

### Installed-extension checks

Use the build and validation commands under "Build" above. Textures never ship inside the build, for the licence reasons in [the fork comparison](research/fork-or-own-copy.md); `texture_dump.zip` stays in the repo for setup.

Installed-extension checks need the extension enabled, so omit `--factory-startup` for these runs. After setting the throwaway profile above:

```bash
$B --command extension repo-add test_repo --directory "$PWD/.blender-test-profile/repo"
$B --command extension install-file -r test_repo -e dist/rsps_toolkit-VERSION.zip
$B -b --python-exit-code 1 --python <script.py>
```

Add `test_repo` only once. Replace `VERSION` with the version in `src/rsps_toolkit/blender_manifest.toml`. The installed package is `bl_ext.test_repo.rsps_toolkit`.

### Trying the panel by hand

The local scripts `<scratch folder 2026-11-07-blender-ui>/start.py`, which loads `src/` into a running Blender and sets the dump folder, and `reload.py`, which reloads after code changes, try the panel without installing the extension. Use `reload.py` in place of Blender's Reload Scripts. Both live outside the repo.

## Layers

### Extension boundary

Blender builds and loads exactly `src/rsps_toolkit/`. The manifest lives inside that folder; nothing outside it ships.

- Keep `bpy` imports out of the package's `__init__.py`. It imports the Blender layer lazily inside `register()` so plain pytest can import the package.
- Put code that touches `bpy`, `bmesh`, `gpu` or `mathutils` in `blender/`.
- Keep `formats/` and `presets.py` pure: they never import `bpy`, directly or through a sibling.

`tests/unit/test_package.py` (`test_package_imports_without_bpy`) imports the package without `bpy`. `animation/` imports no `bpy` either, which no test checks.

### Types and Blender data access

Pyrefly records legacy type errors in `pyrefly-baseline.json`. When rewriting a module, fix its baseline entries and run:

```bash
uv run pyrefly check --prune-baseline
```

Add new code without adding baseline entries.

The bpy stubs do not support indexing or iterating array properties such as `polygon.vertices` and `material.diffuse_color`. Read arrays with `foreach_get`; read polygon corners through `mesh.loops[polygon.loop_start + i].vertex_index`.

Do not narrow the result of `nodes.new(...)` with `isinstance` before using its sockets. The stubs type `inputs` and `outputs` of the ShaderNode classes as optional, so pyrefly then reports "`None` is not subscriptable". The plain `Node` that `nodes.new` returns has them non-optional, as in `region_terrain.py`.

## Coordinates and units

- Game y points down. The game point (x, y, z) is the Blender point (x, z, -y) (`blender/axes.py`).
- `blender/axes.py` holds `GAME_TO_BLENDER` and `game_to_blender`. The player modules use it. Other modules write the same change of axes inline, among them `blender/mesh.py` (`model_to_object`), `blender/animation.py`, `blender/region_terrain.py` and `blender/region_scenery.py` (`_moved`, the way back to game axes). Before you change the axes, search the Blender layer for each place that writes them.
- One game unit is one Blender unit. A tile is 128 game units (`TILE_SIZE` in `blender/region_terrain.py` and `formats/travel.py`), and a region is 64 by 64 tiles (`REGION_SIZE` in `formats/region.py`).
- The subsystem docs of [regions](architecture/regions.md) and [scripting](architecture/scripting.md) say where a region and a scripted scene put their origin.

## Cache

The local data workspace `<data workspace>/` separates source caches, generated exports, source references and legacy RS2 material. Its index is `README.md` there.

- `caches/osrs/` holds the OpenRS2 caches: `openrs2-430/` (snapshot 430, revision 149; the add-on's Cache folder preference points at its `cache/` folder, and the tests that read it find it through `RSPS_SNAPSHOT_430_CACHE`, or through the copy that `scripts/fetch-cache.py` fetches; they skip when neither is there), `openrs2-34/` (revision 170) and `openrs2-2757/` (build 242). `scripts/generate-item-wear.py` reads items from caches 2757 and 430 with the add-on's item decoder.
- The first Old School cache (OpenRS2 archive 241, revision 1, 22 Feb 2013) is the source of the 2013 animation bundle and of the `osrs` and `worn` fixtures. In it, the Abyssal whip 4151 uses inventory model 5412 and male worn model 5409.
- Textures 0 to 49 that a local export tool (not in this repo) wrote from the 2013 cache show the same pictures as `texture_dump.zip`, but none is pixel-identical: colours differ by 4 to 9 of 255 on average. The cause, read from the code but not recomputed: that tool draws them through RuneLite's `TextureDefinition.method2680` at `JagexColor.BRIGHTNESS_MIN`, while `texture_dump.zip` holds the stored palette.

The pinned snapshot, `find_cache` and `scripts/fetch-cache.py` are described in the [cache subsystem doc](architecture/cache.md). `scripts/cache.py` prints what the cache holds for one id ([inspect the cache](../.agents/skills/inspect-cache/SKILL.md)).

## Models, colour and light

### Saved-file compatibility

Keep Blender layer names `RSPRI`, `RSTSKIN` and `VSKIN1:` to `VSKIN3:` stable. Saved `.blend` files and the exporter read them.

`origin` is the owner's fork and nothing goes upstream, so a refactor can rename, move and delete freely.

### Lights of the client

Most fixed lights are named constants: `PLAYER_LIGHTING` in `formats/lighting.py`, `WIDGET_LIGHTING` in `formats/chathead.py`, `MADE_RIG_LIGHTING` in `blender/npc_collection.py`, and the `LIGHT_DIRECTION` of `formats/item_model.py`, `formats/npc_definition.py` and `formats/spot_effect.py`. Older code writes some lights as numbers, among them the loc light in `loc_light` of `formats/region_loc_light.py`, with the direction (-50, -10, -50), and the terrain light in `corner_light` of `formats/region_colours.py`. The ambient and the contrast of an item, an NPC, a spot effect and a loc come from its definition.

## Evidence

### Fixture provenance

Real models in `tests/fixtures/models/` come from Old School caches: `osrs` and `worn` from the first Old School cache (revision 1, 22 Feb 2013), and `osrs149` from snapshot 430. Each model's neighboring `<id>.json` is RuneLite's decoding and supplies its expected values. After adding a model, regenerate those references with the command in [ModelReference.java](../tests/fixtures/ModelReference.java).

Apply [Coding standards](../CODING_STANDARDS.md) when choosing expected values. Round-trip tests compare decoded models, not bytes.

Preset, drop model and PMN expectations in `tests/fixtures/presets/`, `tests/fixtures/drops/` and `tests/fixtures/pmn/` come from the original exporter. Their recording procedures are in [preset_reference.py](../tests/fixtures/preset_reference.py), [drop_reference.py](../tests/fixtures/drop_reference.py) and [pmn_reference.py](../tests/fixtures/pmn_reference.py). Never regenerate them from the current exporter.

## Tests

### Commands

```bash
uv run pytest
BLENDER_USER_RESOURCES="$PWD/.blender-test-profile" scripts/test-blender.sh
prek run --all-files --hook-stage pre-push
PYTHONPATH=src uv run python3 <script.py>
```

- `uv run pytest` runs unit tests without Blender.
- `scripts/test-blender.sh` runs `tests/blender/` in headless Blender, importing the extension from `src/` without installing it. With no arguments, one Blender per CPU core runs at the same time (`BLENDER_TEST_JOBS=<n>` sets another number), and each runs its own share of the tests. It prints one result line per share, then the full output of each share that failed. With arguments, one Blender runs pytest with them, on all of `tests/blender/` unless an argument names a path in `tests/`.
- The pre-push hook runs the Blender tests when the push changes a file that they read. The `files` pattern of the `blender-tests` hook in `prek.toml` lists those files. A push of only docs or other scripts skips them. This hook is the only run of the whole suite, so a session runs only the Blender test files of the area it changed.
- Ad-hoc scripts need `PYTHONPATH=src` because uv does not install the package.

On Windows, run the commands in Git Bash and set `BLENDER` to `blender.exe`, such as `BLENDER="<path to blender.exe>" scripts/test-blender.sh`. The script gives Blender Windows paths. `.gitattributes` keeps LF line ends in every checkout, because tests pin SHA-256 values of fixture files. `uv run` makes `.venv/` in the repo, which git ignores.

For cache round trips and installed-extension checks, read [Every task](#every-task).

### Freeze-prone models

Tests using fixtures with faces that repeat a vertex (`osrs` 0, 49 and 3153; `worn` 3443 and 6658) need:

```python
@pytest.mark.timeout(10, method="thread")
```

These faces can freeze Edit Mode when they are in the mesh. Import sets them aside ([ADR 0005](adr/0005-faces-that-repeat-a-vertex-stay-out-of-the-mesh.md)), and the timeout stops a test that lets one through. The thread method terminates the entire Blender run with exit code 1: it stopped a measured Edit Mode freeze within a second of the limit, while the signal method did not.

Neither timeout method stopped `bmesh.ops.triangulate` on model 6658. A hang inside a bmesh call still needs killing by hand.
