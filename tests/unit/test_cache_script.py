import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cache
import pytest
from js5_builder import CONFIG_INDEX, REGION_FIXTURES, build_cache, build_region_cache, container, table, write_store
from pinned_cache import find_cache

from rsps_toolkit.animation.clip import SEQUENCE_GROUP
from rsps_toolkit.formats import Model, encode
from rsps_toolkit.formats.js5 import REFERENCE_INDEX

FIXTURES = Path(__file__).parents[1] / "fixtures"
SCRIPT = Path(__file__).parents[2] / "scripts/cache.py"
SNAPSHOT_430 = find_cache() or Path()
# RuneLite's cache library wrote these four files from the files of snapshot 430 (NpcReference.java,
# RegionReference.java and the ItemDefinitions dump of tests/fixtures/inventory).
RUNELITE_NPCS = {npc["id"]: npc for npc in json.loads((FIXTURES / "npc/npcs.json").read_text())}
RUNELITE_LOCS = {loc["id"]: loc for loc in json.loads((REGION_FIXTURES / "locs.json").read_text())}
RUNELITE_ITEMS = {item["id"]: item for item in json.loads((FIXTURES / "inventory/ItemDefinitions.json").read_text())}
RUNELITE_PLACEMENTS = json.loads((REGION_FIXTURES / "landscape.json").read_text())
# The unchanged revision 149 client decoded these two files (SequenceReference.java and Osrs149Reference.java).
CLIENT_SEQUENCES = json.loads((FIXTURES / "animation149/sequences.json").read_text())["sequences"]
CLIENT_MODEL_0 = json.loads((FIXTURES / "models/osrs149/0.json").read_text())
LANDSCAPE_GROUP_OF_THE_BUILT_CACHE = 617


def run(capsys, *arguments: object) -> tuple[int, str, str]:
    code = cache.main([str(argument) for argument in arguments])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def fields_of(capsys, folder: Path, *arguments: object) -> dict:
    code, out, _err = run(capsys, *arguments, "--cache", folder, "--json")
    assert code == 0
    return json.loads(out)


@pytest.fixture
def npc_cache(tmp_path) -> Path:
    build_cache(tmp_path, npcs={npc: (FIXTURES / f"npc/{npc}.dat").read_bytes() for npc in (260, 2477)})
    return tmp_path


@pytest.fixture
def region_download(tmp_path) -> Path:
    build_region_cache(tmp_path / "cache", definitions=True)
    (tmp_path / "keys").mkdir()
    shutil.copyfile(REGION_FIXTURES / "keys/12338.txt", tmp_path / "keys/12338.txt")
    return tmp_path


def test_npc_prints_the_fields_that_runelite_reads(capsys, npc_cache) -> None:
    fields = fields_of(capsys, npc_cache, "npc", 260)

    assert fields["name"] == RUNELITE_NPCS[260]["name"]
    assert fields["models"] == RUNELITE_NPCS[260]["models"]
    assert fields["stand"] == RUNELITE_NPCS[260]["standingAnimation"]


def test_the_text_output_has_one_line_for_each_field(capsys, npc_cache) -> None:
    code, out, _err = run(capsys, "npc", 260, "--cache", npc_cache)

    assert code == 0
    assert f"name: {RUNELITE_NPCS[260]['name']}" in out.splitlines()
    assert "models: " + " ".join(str(model) for model in RUNELITE_NPCS[260]["models"]) in out.splitlines()


def test_loc_prints_the_fields_that_runelite_reads_and_the_shown_loc(capsys, region_download) -> None:
    fields = fields_of(capsys, region_download / "cache", "loc", 83)

    assert fields["models"] == RUNELITE_LOCS[83]["objectModels"]
    assert fields["loc_types"] == RUNELITE_LOCS[83]["objectTypes"]
    # RuneLite gives loc 83 no configChangeDest, so the loc shows itself.
    assert RUNELITE_LOCS[83]["configChangeDest"] is None
    assert fields["shown_loc"] == 83


def test_item_prints_the_fields_that_runelite_reads(capsys, tmp_path) -> None:
    build_cache(tmp_path, items={1935: (FIXTURES / "inventory/items/1935.dat").read_bytes()})

    fields = fields_of(capsys, tmp_path, "item", 1935)

    assert fields["inventory_model"] == RUNELITE_ITEMS[1935]["inventoryModel"]
    assert fields["worn"]["name"] == RUNELITE_ITEMS[1935]["name"]


def test_sequence_prints_the_durations_that_the_client_reads(capsys, tmp_path) -> None:
    sequence = (FIXTURES / "animation149/sequences/808.dat").read_bytes()
    write_store(
        tmp_path,
        {
            (REFERENCE_INDEX, CONFIG_INDEX): container(table({SEQUENCE_GROUP: (808,)})),
            (CONFIG_INDEX, SEQUENCE_GROUP): container(sequence, kind=2),
        },
    )

    fields = fields_of(capsys, tmp_path, "sequence", 808)

    assert fields["durations"] == CLIENT_SEQUENCES["808"]["durations"]
    assert fields["loop_offset"] == CLIENT_SEQUENCES["808"]["loop_offset"]


def test_model_prints_the_counts_that_the_client_reads(capsys, tmp_path) -> None:
    build_cache(tmp_path, models={0: (FIXTURES / "models/osrs149/0.dat").read_bytes()})

    fields = fields_of(capsys, tmp_path, "model", 0)

    assert fields["vertices"] == len(CLIENT_MODEL_0["vertices"])
    assert fields["faces"] == len(CLIENT_MODEL_0["faces"])
    assert fields["encoding"] == CLIENT_MODEL_0["encoding"]


def test_model_names_the_faces_with_a_face_alpha_of_254_or_255(capsys, tmp_path) -> None:
    model = Model(
        vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
        faces=[(0, 1, 2)] * 4,
        face_colours=[1, 2, 3, 4],
        face_textures=[None] * 4,
        render_priorities=[0] * 4,
        face_alphas=[0, 255, 254, 255],
        face_texture_triangles=[None] * 4,
        flat_shaded=[False] * 4,
    )
    build_cache(tmp_path, models={5: encode(model)})

    fields = fields_of(capsys, tmp_path, "model", 5)

    assert fields["sentinel_faces"]["face_alpha_254"] == [2]
    assert fields["sentinel_faces"]["face_alpha_255"] == [1, 3]


def test_group_prints_the_files_of_the_group_that_the_test_built(capsys, npc_cache) -> None:
    fields = fields_of(capsys, npc_cache, "group", 2, 9, "--files")

    assert fields["compression"] == "gzip"
    assert fields["crc32"] == "matches"
    assert fields["file_count"] == 2
    assert [(file["file"], file["bytes"]) for file in fields["files"]] == [
        (npc, (FIXTURES / f"npc/{npc}.dat").stat().st_size) for npc in (260, 2477)
    ]


def test_region_prints_the_placements_that_runelite_reads_and_the_models_they_need(capsys, region_download) -> None:
    fields = fields_of(capsys, region_download / "cache", "region", 48, 50)

    assert fields["region_id"] == 12338
    assert fields["key"] == "found"
    assert fields["placements"] == len(RUNELITE_PLACEMENTS)
    level_0 = [placement for placement in RUNELITE_PLACEMENTS if placement["level"] == 0]
    assert fields["level_0_placements"] == len(level_0)
    assert fields["locs"] == sorted({placement["id"] for placement in level_0})
    # Loc 83 stands on level 0 with loc type 0, and RuneLite gives it model 2214 for that type.
    assert 2214 in fields["models"]
    assert "trace" not in fields


def test_region_trace_lists_each_step_and_each_group_that_the_read_used(capsys, region_download) -> None:
    fields = fields_of(capsys, region_download / "cache", "region", 48, 50, "--trace")
    trace = fields["trace"]

    assert [file["name"] for file in trace["map_files"]] == [
        *(f"m{x}_{y}" for x in (47, 48, 49) for y in (49, 50, 51)),
        "l48_50",
    ]
    assert trace["map_files"][-1] == {
        "name": "l48_50",
        "index": 5,
        "group": LANDSCAPE_GROUP_OF_THE_BUILT_CACHE,
        "in_cache": True,
    }
    assert trace["key_file"] == "keys/12338.txt"
    loc_83 = next(loc for loc in trace["locs"] if loc["loc"] == 83)
    placements_of_83 = [placement for placement in RUNELITE_PLACEMENTS if placement["id"] == 83]
    assert {placement["type"] for placement in placements_of_83} == {0}
    model_of_type_0 = RUNELITE_LOCS[83]["objectModels"][RUNELITE_LOCS[83]["objectTypes"].index(0)]
    assert loc_83 == {
        "loc": 83,
        "shown_loc": 83,
        "placements": len(placements_of_83),
        "models_by_loc_type": {"0": [model_of_type_0]},
    }
    # A wall of loc type 2 shows the same model twice, and the trace names it once.
    loc_84 = next(loc for loc in trace["locs"] if loc["loc"] == 84)
    model_of_type_2 = RUNELITE_LOCS[84]["objectModels"][RUNELITE_LOCS[84]["objectTypes"].index(2)]
    assert loc_84["models_by_loc_type"] == {"2": [model_of_type_2]}
    read = {(group["index"], group["group"]): group["in_cache"] for group in trace["groups_read"]}
    assert read[(REFERENCE_INDEX, 5)]
    assert read[(5, LANDSCAPE_GROUP_OF_THE_BUILT_CACHE)]
    assert read[(REFERENCE_INDEX, CONFIG_INDEX)]
    assert read[(CONFIG_INDEX, 6)]
    # The built cache holds no model, so the trace names each model group as read and not in the cache.
    assert read[(7, model_of_type_0)] is False
    assert model_of_type_0 in trace["missing_models"]


def test_region_trace_prints_one_text_line_for_each_group_read(capsys, region_download) -> None:
    code, out, _err = run(capsys, "region", 48, 50, "--trace", "--cache", region_download / "cache")

    assert code == 0
    assert f"    - index=5 group={LANDSCAPE_GROUP_OF_THE_BUILT_CACHE} in_cache=yes" in out.splitlines()


def test_a_region_with_no_key_file_reports_the_missing_key_and_no_placements(capsys, region_download) -> None:
    (region_download / "keys/12338.txt").unlink()

    fields = fields_of(capsys, region_download / "cache", "region", 48, 50)

    assert fields["key"] == "missing"
    assert fields["placements"] == 0
    assert fields["models"] == []


def test_an_id_that_the_cache_lacks_exits_1_and_names_the_id(capsys, npc_cache) -> None:
    code, out, err = run(capsys, "npc", 261, "--cache", npc_cache)

    assert code == 1
    assert out == ""
    assert "NPC 261" in err


@pytest.mark.parametrize(
    "arguments", [("model", -1), ("group", 2, -1), ("group", -1, 0), ("npc", -1), ("region", -1, 50)], ids=str
)
def test_a_number_below_0_exits_1_with_one_line_and_no_traceback(capsys, npc_cache, arguments) -> None:
    code, out, err = run(capsys, *arguments, "--cache", npc_cache)

    assert code == 1
    assert out == ""
    assert len(err.splitlines()) == 1
    assert "below 0" in err


def test_a_group_of_another_index_that_does_not_unpack_gets_no_landscape_hint(capsys, npc_cache) -> None:
    assert "landscape" not in cache.unpack_hint(2)
    assert "landscape" in cache.unpack_hint(cache.MAP_INDEX)


def test_a_cache_folder_with_no_data_file_exits_2(capsys, tmp_path) -> None:
    code, out, err = run(capsys, "npc", 260, "--cache", tmp_path)

    assert code == 2
    assert out == ""
    assert "main_file_cache.dat2" in err


def test_no_cache_exits_2_with_the_message_of_the_finder(capsys, monkeypatch) -> None:
    monkeypatch.setattr(cache, "find_cache", lambda: None)
    monkeypatch.setattr(cache, "no_cache_message", lambda: "the message of the finder")

    code, _out, err = run(capsys, "npc", 260)

    assert code == 2
    assert err.strip() == "the message of the finder"


def test_the_script_runs_from_the_command_line_without_the_test_paths(npc_cache) -> None:
    environ = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}

    done = subprocess.run(
        [sys.executable, str(SCRIPT), "npc", "260", "--cache", str(npc_cache), "--json"],
        capture_output=True,
        text=True,
        env=environ,
        cwd=npc_cache,
    )

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["name"] == RUNELITE_NPCS[260]["name"]


@pytest.mark.needs_snapshot_430
def test_npc_and_loc_of_the_snapshot_equal_runelite(capsys) -> None:
    npc = fields_of(capsys, SNAPSHOT_430, "npc", 260)
    loc = fields_of(capsys, SNAPSHOT_430, "loc", 83)

    assert npc["name"] == RUNELITE_NPCS[260]["name"]
    assert loc["models"] == RUNELITE_LOCS[83]["objectModels"]


@pytest.mark.needs_snapshot_430
def test_region_trace_of_the_snapshot_reads_the_landscape_and_the_models(capsys) -> None:
    fields = fields_of(capsys, SNAPSHOT_430, "region", 48, 50, "--trace")

    assert fields["placements"] == len(RUNELITE_PLACEMENTS)
    model_of_type_0 = RUNELITE_LOCS[83]["objectModels"][RUNELITE_LOCS[83]["objectTypes"].index(0)]
    read = {(group["index"], group["group"]): group["in_cache"] for group in fields["trace"]["groups_read"]}
    assert read[(7, model_of_type_0)]
