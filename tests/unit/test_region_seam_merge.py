from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from runelite_json import load_locs

from rsps_toolkit.formats.lighting import Normal
from rsps_toolkit.formats.loc_definition import LocDefinition
from rsps_toolkit.formats.model import Face, Model, Vertex
from rsps_toolkit.formats.region import Placement
from rsps_toolkit.formats.region_loc import LocModel
from rsps_toolkit.formats.region_placement import place_scenery
from rsps_toolkit.formats.region_seam_merge import (
    SceneObject,
    SceneWall,
    Seam,
    SeamModel,
    SeamScene,
    merge_normals,
    merge_scene,
    scenery_seams,
    seam_scene,
)

FIXTURES = Path(__file__).parent.parent / "fixtures"
LOCS = load_locs(FIXTURES / "region/locs.json")

# Every client line below is in the 2018 Old School client, `runescape-client/src/main/java/`. The named revision 149
# client has the same statements (spec/138-seam-normal-merge.md, "Client rules"). Each expected value is worked out by
# hand from the lines that its test names.

A: Normal = (10, 20, 30, 1)
B: Normal = (1, 2, 3, 2)
C: Normal = (100, 200, 300, 4)
NONE: Normal = (7, 7, 7, 0)
TRIANGLE: list[Vertex] = [(0, 0, 0), (0, -128, 0), (0, 0, 128)]


def seam_model(vertices: Sequence[Vertex], normals: Sequence[Normal], faces: Sequence[Face] = ()) -> SeamModel:
    return SeamModel(vertices, faces, normals)


def seam_of(model: SeamModel) -> Seam:
    seam = model.seam()
    assert seam is not None
    return seam


def moved(vertices: Sequence[Vertex], x: int, y: int, z: int) -> list[Vertex]:
    return [(vx + x, vy + y, vz + z) for vx, vy, vz in vertices]


def test_two_vertices_at_one_position_gain_the_vertex_normal_of_each_other():
    first = seam_model([(64, -10, 5), (0, 0, 0)], [A, C])
    second = seam_model([(9, 9, 9), (-64, -40, 2)], [C, B])
    # ModelData.java lines 1747 to 1755: the vertex of the first model minus the offset (128, 30, 3) is (-64, -40, 2).
    merge_normals(first, second, (128, 30, 3), hide_faces=True)
    # Lines 1774 to 1781 add the vertex normal of each to the merged normal of the other, which starts as a copy of
    # its own vertex normal (lines 1764 to 1772).
    assert first.merged == {0: [11, 22, 33, 3]}
    assert second.merged == {1: [11, 22, 33, 3]}


def test_models_with_no_common_position_stay_as_they_are():
    first = seam_model([(64, -10, 5)], [A])
    second = seam_model([(64, -10, 5)], [B])
    # ModelData.java line 1756 compares the position of the first model minus the offset.
    merge_normals(first, second, (128, 0, 0), hide_faces=True)
    assert first.merged == {}
    assert second.merged == {}
    assert first.seam() is None


def test_a_vertex_whose_normal_has_no_magnitude_does_not_merge():
    with_none = seam_model([(0, 0, 0)], [NONE])
    plain = seam_model([(0, 0, 0)], [A])
    # ModelData.java line 1745 skips a vertex of the first model with the magnitude 0, and line 1756 one of the second.
    merge_normals(with_none, plain, (0, 0, 0), hide_faces=True)
    merge_normals(plain, with_none, (0, 0, 0), hide_faces=True)
    assert with_none.merged == {}
    assert plain.merged == {}


def test_each_vertex_of_the_second_model_at_the_position_merges():
    first = seam_model([(0, 0, 0)], [A])
    second = seam_model([(0, 0, 0), (0, 0, 0)], [B, C])
    # ModelData.java line 1754 loops over every vertex of the second model, so the first gains both: 10 + 1 + 100.
    merge_normals(first, second, (0, 0, 0), hide_faces=True)
    assert first.merged == {0: [111, 222, 333, 7]}
    assert second.merged == {0: [11, 22, 33, 3], 1: [110, 220, 330, 5]}


def test_a_second_merge_adds_the_vertex_normals_and_not_the_merged_normals():
    first = seam_model([(0, 0, 0)], [A])
    second = seam_model([(0, 0, 0)], [B])
    third = seam_model([(0, 0, 0)], [C])
    merge_normals(first, second, (0, 0, 0), hide_faces=True)
    merge_normals(first, third, (0, 0, 0), hide_faces=True)
    # ModelData.java lines 1774 to 1781 read `normals` (var10 and var15) and write `field1514` (var16 and var17), so
    # the third model gains 10 and not 10 + 1.
    assert first.merged == {0: [111, 222, 333, 7]}
    assert third.merged == {0: [110, 220, 330, 5]}
    assert seam_of(first).normals == ((0, (111, 222, 333, 7)),)


def test_three_pairs_hide_each_face_whose_three_vertices_are_paired():
    first = seam_model([*TRIANGLE, (50, 50, 50)], [A, A, A, A], [(0, 1, 2), (0, 1, 3)])
    second = seam_model([(-9, -9, -9), *TRIANGLE], [B, B, B, B], [(3, 2, 1), (0, 1, 2)])
    merge_normals(first, second, (0, 0, 0), hide_faces=True)
    # ModelData.java lines 1791 to 1813: the call found 3 pairs, so a face with three paired vertices gets the render
    # type 2. Face 1 of each model has a vertex that is in no pair.
    assert first.hidden_faces == {0}
    assert second.hidden_faces == {0}
    assert seam_of(first).hidden_faces == frozenset({0})


def test_two_pairs_hide_no_face():
    first = seam_model(TRIANGLE, [A, A, NONE], [(0, 1, 1)])
    second = seam_model(TRIANGLE, [B, B, B], [(0, 1, 1)])
    # ModelData.java line 1791 needs 3 pairs. The third vertex of the first model has no magnitude, so there are 2.
    merge_normals(first, second, (0, 0, 0), hide_faces=True)
    assert first.hidden_faces == set()
    assert second.hidden_faces == set()


def test_without_the_flag_three_pairs_hide_no_face():
    first = seam_model(TRIANGLE, [A, A, A], [(0, 1, 2)])
    second = seam_model(TRIANGLE, [B, B, B], [(0, 1, 2)])
    # ModelData.java line 1791 tests the flag (var5).
    merge_normals(first, second, (0, 0, 0), hide_faces=False)
    assert first.hidden_faces == set()
    assert second.hidden_faces == set()
    assert len(first.merged) == 3


def test_the_pairs_of_an_earlier_merge_do_not_count_for_the_faces_of_a_later_one():
    first = seam_model(TRIANGLE, [A, A, A], [(0, 1, 2)])
    second = seam_model(TRIANGLE[:2], [B, B])
    third = seam_model(TRIANGLE[1:], [C, C])
    # ModelData.java line 1737 gives each call a new stamp, and lines 1793 and 1803 test the stamp of this call. Each
    # call here finds 2 pairs.
    merge_normals(first, second, (0, 0, 0), hide_faces=True)
    merge_normals(first, third, (0, 0, 0), hide_faces=True)
    assert first.hidden_faces == set()


def flat(_x: int, _y: int) -> int:
    return -40


def one_vertex(bit: int, x: int = 0, y: int = 0, z: int = 0) -> SeamModel:
    return seam_model([(x, y, z)], [(1 << bit, 0, 0, 1)])


def gained(model: SeamModel) -> int:
    return model.merged[0][0] if model.merged else model.normals[0][0]


def scene_of_objects(objects: Sequence[SceneObject]) -> SeamScene:
    scene = SeamScene()
    for scene_object in objects:
        for x in range(scene_object.x, scene_object.x + scene_object.width):
            for y in range(scene_object.y, scene_object.y + scene_object.length):
                scene.objects.setdefault((x, y), []).append(scene_object)
    return scene


def nine_models() -> dict[tuple[int, int], SeamModel]:
    return {
        (x, y): one_vertex(3 * (x - 4) + (y - 4), (5 - x) * 128, 0, (5 - y) * 128)
        for x in range(4, 7)
        for y in range(4, 7)
    }


def bits_of_the_models_on_tiles_next_to(x: int, y: int) -> int:
    return sum(
        1 << (3 * (other_x - 4) + (other_y - 4))
        for other_x in range(4, 7)
        for other_y in range(4, 7)
        if abs(other_x - x) <= 1 and abs(other_y - y) <= 1
    )


def test_an_object_merges_once_with_the_object_on_each_tile_around_it():
    # Each of the nine models stands on one tile from (4, 4) to (6, 6), has one vertex at the middle of tile (5, 5)
    # and has its own bit as the x of its normal.
    models = nine_models()
    merge_scene(scene_of_objects([SceneObject(model, x, y, 1, 1) for (x, y), model in models.items()]), flat)
    # Region.java lines 924 to 930: an object of 1 by 1 reads the tiles to the north, the east, the north-east and the
    # south-east, which the walk of lines 832 to 834 has not reached. The walk reads each pair of touching tiles once
    # this way. The offset of lines 954 to 955 is the difference of the tile middles, so every vertex is at one place.
    for (x, y), model in models.items():
        assert gained(model) == bits_of_the_models_on_tiles_next_to(x, y), (x, y)


def test_two_objects_on_one_tile_do_not_merge():
    first, second = one_vertex(0), one_vertex(1)
    merge_scene(scene_of_objects([SceneObject(first, 5, 5, 1, 1), SceneObject(second, 5, 5, 1, 1)]), flat)
    # Region.java line 930 leaves out the tiles of the footprint: x below x + width and z from z to z + length - 1.
    assert first.merged == {}
    assert second.merged == {}


def test_an_object_merges_once_for_each_tile_of_a_neighbour_that_it_reads():
    small = one_vertex(0)
    # Region.java lines 954 to 955: the offset to an object of 1 by 2 at (6, 5) is (1 - 1) * 64 + (6 - 5) * 128 = 128
    # in x and (5 - 5) * 128 + (2 - 1) * 64 = 64 in z.
    tall = one_vertex(1, -128, 0, -64)
    merge_scene(scene_of_objects([SceneObject(small, 5, 5, 1, 1), SceneObject(tall, 6, 5, 1, 2)]), flat)
    # Lines 924 to 950 read the tiles (6, 5) and (6, 6), and the tall object is in the object list of both.
    assert small.merged == {0: [1 + 2 + 2, 0, 0, 3]}
    assert tall.merged == {0: [2 + 1 + 1, 0, 0, 3]}


def test_an_object_that_the_walk_lit_is_not_read_again():
    wide = one_vertex(0)
    # Region.java lines 954 to 955: the offset from the object of 2 by 1 at (5, 5) to the object at (6, 4) is
    # (1 - 2) * 64 + (6 - 5) * 128 = 64 in x and (4 - 5) * 128 + (1 - 1) * 64 = -128 in z.
    south = one_vertex(1, -64, 0, 128)
    merge_scene(scene_of_objects([SceneObject(wide, 5, 5, 2, 1), SceneObject(south, 6, 4, 1, 1)]), flat)
    # The walk handles tile (5, 5) first and reads tile (6, 4) (line 930: z below the z of the object and another x).
    # Line 857 then replaces the model by its lit model. At tile (6, 4) the walk reads tile (6, 5), and line 951 skips
    # the lit model. So the two merge once.
    assert wide.merged == {0: [3, 0, 0, 2]}
    assert south.merged == {0: [3, 0, 0, 2]}


def test_the_height_of_the_offset_is_the_difference_of_the_mean_tile_heights_with_the_division_of_java():
    def height(x: int, y: int) -> int:
        return {(5, 5): -1, (6, 5): -1, (5, 6): -1, (6, 6): -2, (7, 5): -8, (7, 6): -10}[(x, y)]

    first = one_vertex(0, 0, -50, 0)
    # Region.java line 935: the mean of tile (5, 5) is (-1 - 2 - 1 - 1) / 4 = -1 and not -2, because Java rounds toward
    # zero. The mean of tile (6, 5) is (-8 - 10 - 1 - 2) / 4 = -5. The offset in y is -5 - -1 = -4, so the vertex of
    # the second model is at -50 + 4.
    second = one_vertex(1, -128, -46, 0)
    merge_scene(scene_of_objects([SceneObject(first, 5, 5, 1, 1), SceneObject(second, 6, 5, 1, 1)]), height)
    assert first.merged == {0: [3, 0, 0, 2]}


def test_the_height_of_the_offset_comes_from_the_tile_where_the_neighbour_was_found():
    def height(_x: int, y: int) -> int:
        return -16 * y

    small = one_vertex(0, 0, -50, 0)
    # Region.java line 935 reads the heights of the tile of the loop (var13, var14), not of the first tile of the
    # neighbour. The mean of tile (5, 5) is -88, of (6, 5) -88 and of (6, 6) -104. So the offset in y is 0 for the
    # first tile of the tall object and -16 for its second tile, and its vertex at -50 + 16 pairs only there.
    tall = one_vertex(1, -128, -34, -64)
    merge_scene(scene_of_objects([SceneObject(small, 5, 5, 1, 1), SceneObject(tall, 6, 5, 1, 2)]), height)
    assert small.merged == {0: [3, 0, 0, 2]}


def test_a_wall_merges_with_the_next_tiles_and_not_with_an_object_of_its_own_tile():
    wall, own, east = one_vertex(0), one_vertex(1), one_vertex(2, -128, 0, 0)
    scene = scene_of_objects([SceneObject(own, 5, 5, 1, 1), SceneObject(east, 6, 5, 1, 1)])
    scene.walls[(5, 5)] = SceneWall(wall, None)
    merge_scene(scene, flat)
    # Region.java line 842 gives a wall the footprint 1 by 1, and line 930 leaves out its own tile. The object of the
    # own tile reads tile (6, 5) too, so the east object gains both.
    assert wall.merged == {0: [1 + 4, 0, 0, 2]}
    assert own.merged == {0: [2 + 4, 0, 0, 2]}
    assert east.merged == {0: [4 + 1 + 2, 0, 0, 3]}


def test_an_object_merges_with_both_models_of_a_wall_on_the_next_tile():
    reader, first, second = one_vertex(0), one_vertex(1, -128, 0, 0), one_vertex(2, -128, 0, 0)
    scene = scene_of_objects([SceneObject(reader, 5, 5, 1, 1)])
    scene.walls[(6, 5)] = SceneWall(first, second)
    merge_scene(scene, flat)
    # Region.java lines 938 to 947 merge with renderable1 and then renderable2 of the wall, at
    # (1 - 1) * 64 + (6 - 5) * 128 = 128 in x. Lines 845 to 848 later merge the two models of the wall at offset 0.
    assert reader.merged == {0: [1 + 2 + 4, 0, 0, 3]}
    assert first.merged == {0: [2 + 1 + 4, 0, 0, 3]}
    assert second.merged == {0: [4 + 1 + 2, 0, 0, 3]}


def test_the_two_models_of_a_wall_merge_at_offset_0_and_hide_no_face():
    first = seam_model(TRIANGLE, [A, A, A], [(0, 1, 2)])
    second = seam_model(TRIANGLE, [B, B, B], [(0, 2, 1)])
    scene = SeamScene()
    scene.walls[(5, 5)] = SceneWall(first, second)
    merge_scene(scene, flat)
    # Region.java line 847 passes the offset 0, 0, 0 and the flag false, so ModelData.java line 1791 hides no face.
    assert first.merged == {0: [11, 22, 33, 3], 1: [11, 22, 33, 3], 2: [11, 22, 33, 3]}
    assert second.merged == first.merged
    assert first.hidden_faces == set()
    assert second.hidden_faces == set()


def test_touching_objects_hide_the_faces_between_them():
    west = seam_model(moved(TRIANGLE, 64, 0, 0), [A, A, A], [(0, 1, 2)])
    east = seam_model(moved(TRIANGLE, -64, 0, 0), [B, B, B], [(0, 2, 1)])
    merge_scene(scene_of_objects([SceneObject(west, 5, 5, 1, 1), SceneObject(east, 6, 5, 1, 1)]), flat)
    # Region.java line 954 passes the flag true (var7) on the level of the object, so the 3 pairs hide the faces
    # (ModelData.java lines 1791 to 1813).
    assert west.hidden_faces == {0}
    assert east.hidden_faces == {0}


def ground_scene(models: dict[tuple[int, int], SeamModel]) -> SeamScene:
    scene = SeamScene()
    scene.ground_decorations.update(models)
    return scene


def test_a_ground_decoration_merges_once_with_the_ground_decoration_on_each_tile_around_it():
    models = nine_models()
    merge_scene(ground_scene(models), flat)
    # Region.java lines 878 to 913 read the tiles to the east, the north, the north-east and the south-east at
    # offsets of 128, which is each pair of touching tiles once.
    for (x, y), model in models.items():
        assert gained(model) == bits_of_the_models_on_tiles_next_to(x, y), (x, y)


def test_a_ground_decoration_merges_with_no_object_and_no_wall():
    decoration, east, wall = one_vertex(0), one_vertex(1, -128, 0, 0), one_vertex(2, -128, 0, 0)
    scene = scene_of_objects([SceneObject(east, 6, 5, 1, 1)])
    scene.ground_decorations[(5, 5)] = decoration
    scene.walls[(6, 5)] = SceneWall(wall, None)
    merge_scene(scene, flat)
    # Region.method2978 (lines 878 to 913) reads only `groundObject` of each tile.
    assert decoration.merged == {}


def test_a_ground_decoration_of_the_same_tile_as_an_object_does_not_merge_with_it():
    decoration, own = one_vertex(0), one_vertex(1)
    scene = scene_of_objects([SceneObject(own, 5, 5, 1, 1)])
    scene.ground_decorations[(5, 5)] = decoration
    merge_scene(scene, flat)
    # Region.method3061 (lines 936 to 957) reads only the wall and the objects of a tile.
    assert own.merged == {}
    assert decoration.merged == {}


def all_merged(models: Sequence[SeamModel]) -> list[dict[int, list[int]]]:
    return [model.merged for model in models]


def test_the_order_of_the_walk_is_x_then_z_and_the_wall_before_the_objects(monkeypatch):
    import rsps_toolkit.formats.region_seam_merge as module

    wall, own, north, east = one_vertex(0), one_vertex(1), one_vertex(2, 0, 0, -128), one_vertex(3, -128, 0, 0)
    scene = scene_of_objects(
        [SceneObject(east, 6, 5, 1, 1), SceneObject(north, 5, 6, 1, 1), SceneObject(own, 5, 5, 1, 1)]
    )
    scene.walls[(5, 5)] = SceneWall(wall, None)
    calls: list[tuple[SeamModel, SeamModel]] = []
    merge: Callable[..., None] = module.merge_normals

    def recorded(first: SeamModel, second: SeamModel, offset: Vertex, hide_faces: bool) -> None:
        calls.append((first, second))
        merge(first, second, offset, hide_faces)

    monkeypatch.setattr(module, "merge_normals", recorded)
    merge_scene(scene, flat)
    # Region.java lines 832 to 834 walk x and then z, lines 839 to 860 handle the wall before the objects, and lines
    # 927 to 929 read x and then z. So tile (5, 5) comes first, with its wall and then its object, each reading
    # (5, 6) before (6, 5). Tile (5, 6) reads (6, 5), which line 930 allows (z below, another x).
    assert calls == [(wall, north), (wall, east), (own, north), (own, east), (north, east)]


def loc(**changes: Any) -> LocDefinition:
    defaults: dict[str, Any] = {
        "models": (11,),
        "loc_types": None,
        "width": 1,
        "length": 1,
        "recolours": (),
        "retextures": (),
        "scale": (128, 128, 128),
        "offset": (0, 0, 0),
        "mirrored": False,
        "contoured_ground": -1,
        "non_flat_shading": True,
        "animation": -1,
        "decor_displacement": 16,
        "impostors": None,
        "impostor_varbit": -1,
        "impostor_varp": -1,
        "ambient": 16,
        "contrast": 50,
    }
    return replace(LOCS[83], **(defaults | changes))


# The corner model has a face on the east side of its tile and a face from that side to the middle. computeNormals
# (ModelData.java lines 1421 to 1443): the east face has the cross product (-16384, 0, 0), which line 1433 halves to
# (-8192, 0, 0), so its normal is (-256, 0, 0). The other face has the cross product (-8192, 0, -8192) with the length
# 11585, so its normal is (-181, 0, -181). Vertices 0 and 1 hold the sum (-437, 0, -181) with the magnitude 2, vertex 2
# holds (-256, 0, 0) and vertex 3 holds (-181, 0, -181).
CORNER = Model(
    vertices=[(64, 0, -64), (64, -128, -64), (64, 0, 64), (0, 0, 0)],
    faces=[(0, 1, 2), (0, 1, 3)],
    face_colours=[100, 100],
    face_textures=[None, None],
    render_priorities=[0, 0],
    face_alphas=[0, 0],
    face_texture_triangles=[None, None],
    flat_shaded=[False, False],
)
RENDER_TYPES: dict[tuple[int, ...], list[int]] = {(11,): [0, 0]}
# ObjectComposition.java lines 796 to 798 turn the model of rotation 2 by a half turn (ModelData.method2627, lines 1312
# to 1319), which negates x and z. Vertex 0 of the turned model is at (-64, 0, 64) and vertex 2 at (-64, 0, -64), and
# their normals are (437, 0, 181) with the magnitude 2 and (256, 0, 0). From tile (5, 7) to tile (6, 7) the offset is
# 128 in x (Region.java line 954), so vertex 0 of the west model pairs with vertex 2 of the turned east model, and
# vertex 2 with vertex 0. ModelData.java lines 1774 to 1781 then give (-437 + 256, 0, -181) with the magnitude 3 and
# (-256 + 437, 0, 181) with the magnitude 3.
WEST_SEAM = Seam(((0, (-181, 0, -181, 3)), (2, (181, 0, 181, 3))), frozenset())
EAST_SEAM = Seam(((0, (181, 0, 181, 3)), (2, (-181, 0, -181, 3))), frozenset())


def corner_model(_loc_model: LocModel) -> Model:
    return CORNER


def seams_of(placements: Sequence[Placement], locs: dict[int, LocDefinition]) -> dict[tuple[int, int], Seam]:
    placed = place_scenery(placements, locs, flat)
    return scenery_seams(placed, locs, corner_model, RENDER_TYPES, flat)


def placed_at(x: int, loc_type: int = 10, rotation: int = 0, loc_id: int = 1) -> Placement:
    return Placement(loc=loc_id, level=0, x=x, y=7, loc_type=loc_type, rotation=rotation)


def test_two_touching_non_flat_shading_objects_get_the_merged_normals_of_their_common_vertices():
    seams = seams_of([placed_at(5), placed_at(6, rotation=2)], {1: loc()})
    assert seams == {(0, 0): WEST_SEAM, (1, 0): EAST_SEAM}


def test_a_loc_without_non_flat_shading_takes_no_part():
    # ObjectComposition.java line 585 lights such a loc in getModel, so it is a Model and Region.java line 853 skips it.
    locs = {1: loc(), 2: loc(non_flat_shading=False)}
    assert seams_of([placed_at(5), placed_at(6, rotation=2, loc_id=2)], locs) == {}


def test_an_animated_loc_takes_no_part():
    # PacketBuffer.java lines 387 to 391 make a DynamicObject of an animated loc, which is no ModelData.
    locs = {1: loc(), 2: loc(animation=7)}
    assert seams_of([placed_at(5), placed_at(6, rotation=2, loc_id=2)], locs) == {}


def test_a_wall_and_an_object_merge():
    # PacketBuffer.java lines 245 to 251 put a placement of type 0 in the wall slot, and Region.java lines 938 to 942
    # merge an object with the wall of the next tile.
    locs = {1: loc(), 2: loc(loc_types=(0,))}
    seams = seams_of([placed_at(5), placed_at(6, loc_type=0, rotation=2, loc_id=2)], locs)
    assert seams == {(0, 0): WEST_SEAM, (1, 0): EAST_SEAM}


def test_a_ground_decoration_and_an_object_do_not_merge_and_two_ground_decorations_do():
    # PacketBuffer.java lines 212 to 220 put a placement of type 22 in the ground decoration slot. Region.method3061
    # reads no ground decoration, and Region.method2978 (lines 880 to 885) reads the one to the east at the offset 128.
    locs = {1: loc(), 2: loc(loc_types=(22,))}
    assert seams_of([placed_at(5), placed_at(6, loc_type=22, rotation=2, loc_id=2)], locs) == {}
    seams = seams_of([placed_at(5, loc_type=22, loc_id=2), placed_at(6, loc_type=22, rotation=2, loc_id=2)], locs)
    assert seams == {(0, 0): WEST_SEAM, (1, 0): EAST_SEAM}


def test_a_wall_that_a_later_wall_of_its_tile_replaces_takes_no_part():
    # Region.addBoundary (lines 420 to 441) writes the wall slot of the tile, so the second wall replaces the first.
    locs = {1: loc(), 2: loc(loc_types=(0,))}
    walls = [placed_at(6, loc_type=0, rotation=2, loc_id=2), placed_at(6, loc_type=0, rotation=2, loc_id=2)]
    assert seams_of([placed_at(5), *walls], locs) == {(0, 0): WEST_SEAM, (2, 0): EAST_SEAM}


def test_a_wall_that_is_not_non_flat_shading_replaces_the_wall_of_its_tile():
    # Region.addBoundary (lines 420 to 441) writes the slot for a lit Model too.
    locs = {1: loc(), 2: loc(loc_types=(0,)), 3: loc(loc_types=(0,), non_flat_shading=False)}
    walls = [placed_at(6, loc_type=0, rotation=2, loc_id=2), placed_at(6, loc_type=0, loc_id=3)]
    assert seams_of([placed_at(5), *walls], locs) == {}


def test_the_scene_holds_an_object_on_each_tile_of_its_footprint_which_the_rotation_swaps():
    # PacketBuffer.java lines 169 to 177 swap the width and the length at rotations 1 and 3, and Region.addEntityMarker
    # (lines 566 to 590) puts the object in the object list of each tile of the footprint.
    locs = {1: loc(width=3, length=2)}
    placed = place_scenery([placed_at(5, rotation=1)], locs, flat)
    scene, models = seam_scene(placed, locs, corner_model, RENDER_TYPES, flat)
    assert sorted(scene.objects) == [(5, 7), (5, 8), (5, 9), (6, 7), (6, 8), (6, 9)]
    assert {id(objects[0]) for objects in scene.objects.values()} == {id(scene.objects[5, 7][0])}
    scene_object = scene.objects[5, 7][0]
    assert (scene_object.x, scene_object.y, scene_object.width, scene_object.length) == (5, 7, 2, 3)
    assert scene_object.model is models[0, 0]


def test_an_object_that_is_not_of_type_10_or_11_has_the_footprint_1_by_1():
    # PacketBuffer.java lines 236 and 393 pass 1, 1 to Region.method2911 for the types 9 and 12 to 21.
    locs = {1: loc(width=3, length=2, loc_types=(12,))}
    placed = place_scenery([placed_at(5, loc_type=12)], locs, flat)
    scene, _ = seam_scene(placed, locs, corner_model, RENDER_TYPES, flat)
    assert sorted(scene.objects) == [(5, 7)]
    assert (scene.objects[5, 7][0].width, scene.objects[5, 7][0].length) == (1, 1)


def test_the_two_models_of_a_wall_of_type_2_are_the_two_models_of_the_wall_slot():
    # PacketBuffer.java lines 322 to 333 give a wall of type 2 two models, and Region.addBoundary keeps both.
    locs = {1: loc(loc_types=(2,))}
    placed = place_scenery([placed_at(5, loc_type=2)], locs, flat)
    scene, models = seam_scene(placed, locs, corner_model, RENDER_TYPES, flat)
    assert scene.walls[5, 7] == SceneWall(models[0, 0], models[0, 1])


def test_a_contoured_non_flat_shading_loc_on_uneven_ground_merges_with_its_bent_vertices():
    def slope(x: int, _y: int) -> int:
        return -128 * x

    # ObjectComposition.java lines 600 to 606 bend the model before Region.applyLighting merges it. With a contoured
    # ground of 0, ModelData.method2625 (from line 1141) gives a vertex the terrain height under it plus its own y
    # minus the height of the placement. On this slope the terrain height is -x in game units, and the placement at
    # tile (5, 7) has the height -704, so the vertex (64, -128, -64) at the game x 768 moves to -768 - 128 + 704.
    locs = {1: loc(contoured_ground=0)}
    placed = place_scenery([placed_at(5)], locs, slope)
    _, models = seam_scene(placed, locs, corner_model, RENDER_TYPES, slope)
    assert list(models[0, 0].vertices) == [(64, -64, -64), (64, -192, -64), (64, -64, 64), (0, 0, 0)]
