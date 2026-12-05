from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Self

from .lighting import Normal, vertex_normals
from .loc_definition import LocDefinition
from .model import Face, Model, Vertex
from .region_loc import LocModel
from .region_loc_light import client_frame, contoured_frame, is_dynamic
from .region_placement import PlacedLoc, PlacedPart, Slot, slot_of

type Tile = tuple[int, int]


@dataclass(frozen=True)
class Seam:
    normals: tuple[tuple[int, Normal], ...]
    hidden_faces: frozenset[int]


@dataclass
class _Lookup:
    positions: dict[Vertex, list[int]] | None = None
    box: tuple[int, int, int, int, int, int] | None = None


@dataclass(eq=False)
class SeamModel:
    vertices: Sequence[Vertex]
    faces: Sequence[Face]
    normals: Sequence[Normal]
    merged: dict[int, list[int]] = field(default_factory=dict)
    hidden_faces: set[int] = field(default_factory=set)
    lit: bool = False
    _lookup: _Lookup = field(default_factory=lambda: _Lookup())

    def positions(self) -> dict[Vertex, list[int]]:
        if self._lookup.positions is None:
            positions: dict[Vertex, list[int]] = {}
            for index, vertex in enumerate(self.vertices):
                if self.normals[index][3] != 0:
                    positions.setdefault(vertex, []).append(index)
            self._lookup.positions = positions
        return self._lookup.positions

    def box(self) -> tuple[int, int, int, int, int, int]:
        if self._lookup.box is None:
            xs, ys, zs = zip(*self.vertices, strict=True) if self.vertices else ((0,), (0,), (0,))
            self._lookup.box = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
        return self._lookup.box

    def with_the_same_geometry(self) -> Self:
        return type(self)(self.vertices, self.faces, self.normals, _lookup=self._lookup)

    def seam(self) -> Seam | None:
        if not self.merged and not self.hidden_faces:
            return None
        normals = tuple((vertex, (x, y, z, magnitude)) for vertex, (x, y, z, magnitude) in sorted(self.merged.items()))
        return Seam(normals, frozenset(self.hidden_faces))


@dataclass(frozen=True)
class SceneWall:
    first: SeamModel | None
    second: SeamModel | None


@dataclass(frozen=True)
class SceneObject:
    model: SeamModel
    x: int
    y: int
    width: int
    length: int


@dataclass
class SeamScene:
    walls: dict[Tile, SceneWall] = field(default_factory=dict)
    objects: dict[Tile, list[SceneObject]] = field(default_factory=dict)
    ground_decorations: dict[Tile, SeamModel] = field(default_factory=dict)


def merge_normals(first: SeamModel, second: SeamModel, offset: Vertex, hide_faces: bool) -> None:
    offset_x, offset_y, offset_z = offset
    west, east, low, high, south, north = first.box()
    other_west, other_east, other_low, other_high, other_south, other_north = second.box()
    if (
        east - offset_x < other_west
        or west - offset_x > other_east
        or high - offset_y < other_low
        or low - offset_y > other_high
        or north - offset_z < other_south
        or south - offset_z > other_north
    ):
        return
    # ModelData.method2660 (ModelData.java lines 1741 to 1788) pairs each vertex of the first model that has a magnitude
    # with every vertex of the second model that has one and stands at its position minus the offset.
    positions = second.positions()
    normals, other_normals = first.normals, second.normals
    merged, other_merged = first.merged, second.merged
    paired: list[int] = []
    other_paired: list[int] = []
    pairs = 0
    for index, (x, y, z) in enumerate(first.vertices):
        matches = positions.get((x - offset_x, y - offset_y, z - offset_z))
        if matches is None:
            continue
        normal = normals[index]
        if normal[3] == 0:
            continue
        total = merged.get(index)
        if total is None:
            total = merged[index] = list(normal)
        # ModelData.java lines 1764 to 1781 read the vertex normals and write the merged normals (field1514).
        for other_index in matches:
            other_normal = other_normals[other_index]
            other_total = other_merged.get(other_index)
            if other_total is None:
                other_total = other_merged[other_index] = list(other_normal)
            for axis in range(4):
                total[axis] += other_normal[axis]
                other_total[axis] += normal[axis]
            other_paired.append(other_index)
        pairs += len(matches)
        paired.append(index)
    # ModelData.java lines 1791 to 1813 give a face the render type 2 when its three vertices are in pairs of this call.
    if pairs >= 3 and hide_faces:
        _hide_paired_faces(first, set(paired))
        _hide_paired_faces(second, set(other_paired))


def _hide_paired_faces(model: SeamModel, paired: set[int]) -> None:
    for index, (a, b, c) in enumerate(model.faces):
        if a in paired and b in paired and c in paired:
            model.hidden_faces.add(index)


def merge_scene(scene: SeamScene, height: Callable[[int, int], int]) -> None:
    means: dict[Tile, int] = {}

    def mean(x: int, z: int) -> int:
        if (x, z) not in means:
            # Region.java line 935 divides the sum of the four corner heights by 4 with the division of Java.
            total = height(x + 1, z) + height(x + 1, z + 1) + height(x, z) + height(x, z + 1)
            means[x, z] = _divide(total, 4)
        return means[x, z]

    def merge_neighbours(model: SeamModel, x: int, z: int, width: int, length: int) -> None:
        # Region.method3061 (Region.java lines 924 to 957) reads the tiles that the walk has not handled yet, with the
        # offset from the middle of the footprint of the model to the middle of the wall tile or of the other footprint.
        for tile_x in range(x, x + width + 1):
            for tile_z in range(z - 1, z + length + 1):
                if not (tile_x >= x + width or tile_z >= z + length or (tile_z < z and tile_x != x)):
                    continue
                wall = scene.walls.get((tile_x, tile_z))
                objects = scene.objects.get((tile_x, tile_z))
                if wall is None and objects is None:
                    continue
                rise = mean(tile_x, tile_z) - mean(x, z)
                if wall is not None:
                    offset = ((1 - width) * 64 + (tile_x - x) * 128, rise, (tile_z - z) * 128 + (1 - length) * 64)
                    for wall_model in (wall.first, wall.second):
                        if wall_model is not None and not wall_model.lit:
                            merge_normals(model, wall_model, offset, True)
                for other in objects or ():
                    if other.model.lit:
                        continue
                    offset = (
                        (other.width - width) * 64 + (other.x - x) * 128,
                        rise,
                        (other.y - z) * 128 + (other.length - length) * 64,
                    )
                    merge_normals(model, other.model, offset, True)

    def merge_ground_decorations(model: SeamModel, x: int, z: int) -> None:
        # Region.method2978 (Region.java lines 878 to 913) reads the ground decorations to the east, the north, the
        # north-east and the south-east.
        for step_x, step_z in ((1, 0), (0, 1), (1, 1), (1, -1)):
            other = scene.ground_decorations.get((x + step_x, z + step_z))
            if other is not None and not other.lit:
                merge_normals(model, other, (128 * step_x, 0, 128 * step_z), True)

    # Region.applyLighting (Region.java lines 832 to 868) walks x and then z, and handles the wall, the objects and the
    # ground decoration of a tile in this order.
    for x, z in sorted(scene.walls.keys() | scene.objects.keys() | scene.ground_decorations.keys()):
        wall = scene.walls.get((x, z))
        if wall is not None and wall.first is not None and not wall.first.lit:
            merge_neighbours(wall.first, x, z, 1, 1)
            if wall.second is not None and not wall.second.lit:
                merge_neighbours(wall.second, x, z, 1, 1)
                merge_normals(wall.first, wall.second, (0, 0, 0), False)
                wall.second.lit = True
            wall.first.lit = True
        for scene_object in scene.objects.get((x, z), ()):
            if not scene_object.model.lit:
                merge_neighbours(scene_object.model, x, z, scene_object.width, scene_object.length)
                scene_object.model.lit = True
        decoration = scene.ground_decorations.get((x, z))
        if decoration is not None and not decoration.lit:
            merge_ground_decorations(decoration, x, z)
            decoration.lit = True


def _divide(value: int, divisor: int) -> int:
    quotient = abs(value) // divisor
    return quotient if value >= 0 else -quotient


type PartKey = tuple[int, int]
type _FrameKey = tuple[tuple[int, ...], int, int, bool, tuple[int, int, int], tuple[int, int, int]]


def seam_scene(
    placed: Sequence[PlacedLoc],
    locs: Mapping[int, LocDefinition],
    model_of: Callable[[LocModel], Model],
    render_types: Mapping[tuple[int, ...], Sequence[int]],
    height: Callable[[int, int], int],
) -> tuple[SeamScene, dict[PartKey, SeamModel]]:
    scene = SeamScene()
    models: dict[PartKey, SeamModel] = {}
    frames: dict[_FrameKey, SeamModel] = {}

    def seam_model(placed_loc: PlacedLoc, part: PlacedPart, raw: LocDefinition, shown: LocDefinition) -> SeamModel:
        key = (
            part.model.model_ids,
            part.model_type,
            part.model_rotation,
            part.model.mirrored,
            shown.scale,
            shown.offset,
        )
        frame = frames.get(key)
        if frame is None:
            vertices, faces = client_frame(part, shown, model_of(part.model))
            normals = vertex_normals(vertices, faces, render_types[part.model.model_ids])
            frame = frames[key] = SeamModel(vertices, faces, normals)
        bent = contoured_frame(placed_loc.placement, part, raw, shown, frame.vertices, height)
        if bent is None:
            return frame.with_the_same_geometry()
        return SeamModel(bent, frame.faces, vertex_normals(bent, frame.faces, render_types[part.model.model_ids]))

    for index, placed_loc in enumerate(placed):
        placement = placed_loc.placement
        slot = slot_of(placement.loc_type)
        raw = locs[placement.loc]
        if slot is Slot.WALL_DECORATION or not (placed_loc.parts or is_dynamic(raw)):
            continue
        tile = (placement.x, placement.y)
        parts: list[SeamModel] = []
        # ObjectComposition.getModel (ObjectComposition.java lines 586 to 590) keeps only a non-flat-shading loc that is no
        # DynamicObject as a ModelData, which Region.applyLighting merges and lights.
        if placed_loc.shown_id is not None and not is_dynamic(raw) and locs[placed_loc.shown_id].non_flat_shading:
            shown = locs[placed_loc.shown_id]
            for part_index, part in enumerate(placed_loc.parts):
                parts.append(seam_model(placed_loc, part, raw, shown))
                models[index, part_index] = parts[-1]
        # Region.addBoundary (Region.java lines 420 to 441) and groundObjectSpawned (lines 362 to 377) write the one slot of
        # the tile, and addEntityMarker (lines 566 to 590) adds the object to each tile of its footprint.
        if slot is Slot.WALL:
            if parts:
                scene.walls[tile] = SceneWall(parts[0], parts[1] if len(parts) > 1 else None)
            else:
                scene.walls.pop(tile, None)
        elif slot is Slot.GROUND_DECORATION:
            if parts:
                scene.ground_decorations[tile] = parts[0]
            else:
                scene.ground_decorations.pop(tile, None)
        elif parts:
            width, length = 1, 1
            # PacketBuffer.addObject (PacketBuffer.java lines 169 to 177, 236, 393 and 482) gives only the types 10 and 11
            # their footprint, swapped at rotations 1 and 3.
            if placement.loc_type in (10, 11):
                width, length = (raw.length, raw.width) if placement.rotation in (1, 3) else (raw.width, raw.length)
            scene_object = SceneObject(parts[0], placement.x, placement.y, width, length)
            for x in range(placement.x, placement.x + width):
                for y in range(placement.y, placement.y + length):
                    scene.objects.setdefault((x, y), []).append(scene_object)
    return scene, models


def scenery_seams(
    placed: Sequence[PlacedLoc],
    locs: Mapping[int, LocDefinition],
    model_of: Callable[[LocModel], Model],
    render_types: Mapping[tuple[int, ...], Sequence[int]],
    height: Callable[[int, int], int],
) -> dict[PartKey, Seam]:
    scene, models = seam_scene(placed, locs, model_of, render_types, height)
    merge_scene(scene, height)
    return {key: seam for key, model in models.items() if (seam := model.seam()) is not None}
