#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Prints what the cache of OpenRS2 snapshot 430 holds for one id, read with the decoders of the add-on.

    uv run scripts/cache.py npc <id>
    uv run scripts/cache.py loc <id>
    uv run scripts/cache.py item <id>
    uv run scripts/cache.py sequence <id>
    uv run scripts/cache.py model <id>
    uv run scripts/cache.py region <x> <y> [--trace]
    uv run scripts/cache.py group <index> <group> [--files]

Each subcommand prints one line for each field. --json prints the same fields as JSON. --cache names the cache/
folder of the snapshot. Without --cache the script uses the cache that scripts/pinned_cache.py finds: the folder that
RSPS_SNAPSHOT_430_CACHE names, or the copy of scripts/fetch-cache.py.

npc, loc, item and sequence print the fields of the definition. loc also prints the loc that a placement of it shows.
model prints the counts, the flags and the faces that carry a sentinel: a face alpha of 254 or 255, or a face render
type above 1. group prints the compression, the sizes and the CRC32 check of one group, and with --files each file.

region prints the count of placements, the loc ids and the model ids of the level 0 placements, which are the
placements that the region import builds. --trace adds each step of the read: the map files with their group ids, the
key file, each loc with the loc it shows and its model ids for each loc type, the models that the cache lacks, and
each index and group that the read used. The trace covers the terrain, the landscape, the loc definitions and the
models. It does not cover the floors, the textures and the sprites.

The exit code is 0 when the id was printed, 1 when the cache lacks the id or the decoder refuses it, and 2 when
there is no cache.
"""

import argparse
import json
import sys
import zlib
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from pinned_cache import DAT2, find_cache, no_cache_message

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from rsps_toolkit.animation.clip import CacheClip, read_sequence  # noqa: E402
from rsps_toolkit.formats.cache_profile import (  # noqa: E402
    CONFIG_INDEX,
    ITEM_GROUP,
    MODEL_INDEX,
    CacheProfile,
    read_item_definitions,
)
from rsps_toolkit.formats.js5 import (  # noqa: E402
    REFERENCE_INDEX,
    DamagedGroupError,
    Js5Store,
    NotInCacheError,
    split,
    unpack,
)
from rsps_toolkit.formats.loc_definition import read_locs  # noqa: E402
from rsps_toolkit.formats.npc_definition import read_npc  # noqa: E402
from rsps_toolkit.formats.region import KEYS_FOLDER, MAP_INDEX, load_landscape, load_terrain, region_id  # noqa: E402
from rsps_toolkit.formats.region_loc import shown_loc_id  # noqa: E402
from rsps_toolkit.formats.region_placement import PlacedLoc, place_scenery  # noqa: E402

LACKS_OR_REFUSES = 1
NO_CACHE = 2
COMPRESSIONS = {0: "none", 1: "bzip2", 2: "gzip"}
SENTINEL_ALPHAS = (254, 255)
HIGHEST_DRAWN_RENDER_TYPE = 1
FIRST_BYTES_SHOWN = 16

type Fields = dict[str, Any]


class TracingStore(Js5Store):
    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self.reads: dict[tuple[int, int], bool] = {}

    def raw(self, index: int, group: int) -> bytes:
        self.reads.setdefault((index, group), False)
        data = super().raw(index, group)
        self.reads[(index, group)] = True
        return data


def npc_fields(store: Js5Store, npc_id: int) -> Fields:
    return {"id": npc_id} | asdict(read_npc(store, npc_id))


def loc_fields(store: Js5Store, loc_id: int) -> Fields:
    locs = read_locs(store, [loc_id])
    return {"id": loc_id} | asdict(locs[loc_id]) | {"shown_loc": shown_loc_id(loc_id, locs)}


def item_fields(store: Js5Store, item_id: int) -> Fields:
    items = read_item_definitions(store)
    if item_id not in items:
        raise NotInCacheError(f"Group {ITEM_GROUP} of index {CONFIG_INDEX} of the cache has no item {item_id}")
    return {"id": item_id} | asdict(items[item_id])


def sequence_fields(store: Js5Store, sequence_id: int) -> Fields:
    return {"id": sequence_id} | asdict(read_sequence(CacheClip(store, sequence_id)))


def model_fields(store: Js5Store, model_id: int) -> Fields:
    model = CacheProfile(store.folder).load_model(model_id)
    render_types = model.new_data.face_render_types if model.new_data is not None else ()
    return {
        "id": model_id,
        "encoding": model.encoding.value,
        "profile": model.profile,
        "vertices": len(model.vertices),
        "faces": len(model.faces),
        "textured_faces": sum(texture is not None for texture in model.face_textures),
        "texture_triangles": len(model.texture_triangles),
        "flat_shaded_faces": sum(model.flat_shaded),
        "render_priorities": sorted(set(model.render_priorities)),
        "has_face_skins": model.face_skins is not None,
        "has_vertex_skins": model.vertex_skins is not None,
        "section_flags": model.new_data.section_flags if model.new_data is not None else None,
        "face_render_types": dict(sorted(Counter(render_types).items())),
        "sentinel_faces": {
            **{
                f"face_alpha_{sentinel}": [face for face, alpha in enumerate(model.face_alphas) if alpha == sentinel]
                for sentinel in SENTINEL_ALPHAS
            },
            "face_render_type_above_1": [
                face for face, render_type in enumerate(render_types) if render_type > HIGHEST_DRAWN_RENDER_TYPE
            ],
        },
    }


def group_fields(store: Js5Store, index: int, group: int, each_file: bool) -> Fields:
    raw = store.raw(index, group)
    fields: Fields = {
        "index": index,
        "group": group,
        "compression": COMPRESSIONS.get(raw[0], f"unknown kind {raw[0]}"),
        "stored_bytes": len(raw),
    }
    if index != REFERENCE_INDEX:
        try:
            store.check(index, group)
            fields["crc32"] = "matches"
        except DamagedGroupError as error:
            fields["crc32"] = str(error)
    try:
        data = unpack(raw)
    except (OSError, EOFError, zlib.error, ValueError) as error:
        return fields | {"unpacked": f"no ({error}).{unpack_hint(index)}"}
    ids = (0,) if index == REFERENCE_INDEX else store.groups(index).get(group, (0,))
    files = split(data, ids)
    fields |= {"unpacked_bytes": len(data), "file_count": len(files), "first_file": ids[0], "last_file": ids[-1]}
    if each_file:
        fields["files"] = [
            {"file": file, "bytes": len(content), "starts": content[:FIRST_BYTES_SHOWN].hex()}
            for file, content in files.items()
        ]
    return fields


def region_fields(store: TracingStore, x: int, y: int, trace: bool) -> Fields:
    terrain = load_terrain(store, x, y)
    landscape = load_landscape(store, x, y)
    level_0 = [placement for placement in landscape.placements if placement.level == 0]
    locs = read_locs(store, {placement.loc for placement in level_0}) if level_0 else {}
    placed = place_scenery(level_0, locs, lambda _x, _y: 0)
    models = sorted({model for loc in placed for part in loc.parts for model in part.model.model_ids})
    fields: Fields = {
        "region": f"{x}_{y}",
        "region_id": region_id(x, y),
        "missing_terrain": [f"{region_x}_{region_y}" for region_x, region_y in terrain.missing],
        "key": "found" if landscape.has_key else "missing",
        "placements": len(landscape.placements),
        "level_0_placements": len(level_0),
        "locs": sorted({placement.loc for placement in level_0}),
        "models": models,
    }
    if trace:
        fields["trace"] = region_trace(store, x, y, placed, models)
    return fields


def region_trace(store: TracingStore, x: int, y: int, placed: list[PlacedLoc], models: list[int]) -> Fields:
    names = [f"m{region_x}_{region_y}" for region_x in range(x - 1, x + 2) for region_y in range(y - 1, y + 2)]
    missing_models = []
    for model in models:
        try:
            store.raw(MODEL_INDEX, model)
        except (NotInCacheError, FileNotFoundError):
            missing_models.append(model)
    return {
        "map_files": [map_file(store, name) for name in [*names, f"l{x}_{y}"]],
        "key_file": f"{KEYS_FOLDER}/{region_id(x, y)}.txt",
        "locs": loc_rows(placed),
        "missing_models": missing_models,
        "groups_read": [
            {"index": index, "group": group, "in_cache": found} for (index, group), found in sorted(store.reads.items())
        ],
    }


def map_file(store: Js5Store, name: str) -> Fields:
    try:
        group = store.group_named(MAP_INDEX, name)
        Js5Store(store.folder).raw(MAP_INDEX, group)
    except NotInCacheError:
        return {"name": name, "index": MAP_INDEX, "group": None, "in_cache": False}
    return {"name": name, "index": MAP_INDEX, "group": group, "in_cache": True}


def loc_rows(placed: list[PlacedLoc]) -> list[Fields]:
    rows: dict[int, Fields] = {}
    for loc in placed:
        row = rows.setdefault(
            loc.placement.loc,
            {"loc": loc.placement.loc, "shown_loc": loc.shown_id, "placements": 0, "models_by_loc_type": {}},
        )
        row["placements"] += 1
        models = row["models_by_loc_type"].setdefault(loc.placement.loc_type, [])
        for part in loc.parts:
            models += [model for model in part.model.model_ids if model not in models]
    for row in rows.values():
        row["models_by_loc_type"] = dict(sorted(row["models_by_loc_type"].items()))
    return [rows[loc] for loc in sorted(rows)]


def scalar_text(value: object) -> str:
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def is_scalar(value: object) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def value_text(value: object, separator: str) -> str:
    if is_scalar(value):
        return scalar_text(value)
    if not value:
        return "none"
    if isinstance(value, list) and all(is_scalar(item) for item in value):
        return separator.join(scalar_text(item) for item in value)
    return json.dumps(value, separators=(",", ":"))


def text_lines(fields: Fields, indent: str = "") -> list[str]:
    lines = []
    for name, value in fields.items():
        if isinstance(value, dict) and value:
            lines.append(f"{indent}{name}:")
            lines += text_lines(value, indent + "  ")
        elif isinstance(value, list) and value and all(isinstance(row, dict) for row in value):
            lines.append(f"{indent}{name}:")
            lines += [
                f"{indent}  - " + " ".join(f"{key}={value_text(item, ',')}" for key, item in row.items())
                for row in value
            ]
        else:
            lines.append(f"{indent}{name}: {value_text(value, ' ')}")
    return lines


def as_plain_json(fields: Fields) -> Fields:
    return json.loads(json.dumps(fields))


def unpack_hint(index: int) -> str:
    return " A landscape group unpacks only with its key." if index == MAP_INDEX else ""


def parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--cache", type=Path, help="the cache/ folder of snapshot 430 (default: the cache found)")
    shared.add_argument("--json", action="store_true", help="print the fields as JSON")
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = top.add_subparsers(dest="command", required=True)
    for name, read in (("npc", npc_fields), ("loc", loc_fields), ("item", item_fields), ("sequence", sequence_fields)):
        command = commands.add_parser(name, parents=[shared], help=f"the fields of one {name} definition")
        command.add_argument("id", type=int)
        command.set_defaults(read=lambda store, arguments, read=read: read(store, arguments.id))
    model = commands.add_parser("model", parents=[shared], help="the counts, flags and sentinel faces of one model")
    model.add_argument("id", type=int)
    model.set_defaults(read=lambda store, arguments: model_fields(store, arguments.id))
    region = commands.add_parser("region", parents=[shared], help="the placements of one region and their models")
    region.add_argument("x", type=int)
    region.add_argument("y", type=int)
    region.add_argument("--trace", action="store_true", help="print each step and each index and group read")
    region.set_defaults(read=lambda store, arguments: region_fields(store, arguments.x, arguments.y, arguments.trace))
    group = commands.add_parser("group", parents=[shared], help="the compression, sizes and CRC32 check of one group")
    group.add_argument("index", type=int)
    group.add_argument("group", type=int)
    group.add_argument("--files", action="store_true", help="print the size and the first bytes of each file")
    group.set_defaults(
        read=lambda store, arguments: group_fields(store, arguments.index, arguments.group, arguments.files)
    )
    return top


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    if arguments.cache is not None and not (arguments.cache / DAT2).is_file():
        print(f"no {DAT2} in the folder that --cache names", file=sys.stderr)
        return NO_CACHE
    folder = arguments.cache or find_cache()
    if folder is None:
        print(no_cache_message(), file=sys.stderr)
        return NO_CACHE
    for name in ("id", "x", "y", "index", "group"):
        if getattr(arguments, name, 0) < 0:
            print(f"error: {name} {getattr(arguments, name)} is below 0", file=sys.stderr)
            return LACKS_OR_REFUSES
    try:
        fields = as_plain_json(arguments.read(TracingStore(folder), arguments))
    except (LookupError, FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return LACKS_OR_REFUSES
    print(json.dumps(fields, indent=2) if arguments.json else "\n".join(text_lines(fields)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
