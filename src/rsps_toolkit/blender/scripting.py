"""The functions that a script calls to build a scene (spec 170, ADR 0031).

Every input is an argument. No function here reads the add-on preferences or a scene property of the panel, and none
registers a class, so a script uses them with the add-on not enabled. `folder` is the cache folder, and `brightness`
is the client brightness that colours are shown at, such as 0.6 or 0.8. docs/architecture/scripting.md has an example
of each call.
"""

import functools
import math
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from ..animation.clip import CacheClip, load_chat_clip_names, read_sequence
from ..animation.frames import frame_schedule
from ..formats.appearance_look import Look, look_preset
from ..formats.cache_profile import shared_profile
from ..formats.chathead import WIDGET_LIGHTING, npc_head_model, player_head_model
from ..formats.item_model import inventory_model, item_lighting
from ..formats.item_wear import ItemWear, load_item_wear
from ..formats.js5 import Js5Store
from ..formats.lighting import light
from ..formats.model import Model
from ..formats.npc_definition import read_npc
from ..formats.region import REGION_SIZE, Terrain, has_terrain, load_terrain
from ..formats.spot_effect import read_spot_effect, spot_effect_lighting, spot_effect_model, spot_effect_scale
from ..formats.travel import RUN_FRAMES_PER_TILE, WALK_FRAMES_PER_TILE, travel_frames
from . import (
    appearance_clip,
    appearance_collection,
    appearance_paint_order,
    appearance_preview,
    npc_collection,
    region_files,
    region_import,
    scene_facts,
)
from .region_import import RegionReport
from .region_terrain import TILE_SIZE, tile_position
from .scene_facts import Enclosure, FrameBox, Visibility


@dataclass(frozen=True)
class Player:
    collection: bpy.types.Collection
    """The player collection, which the bakes and `save_player` take."""
    rig: bpy.types.Object
    parts: tuple[bpy.types.Object, ...]
    """The mesh objects: the body, then a worn weapon and a worn shield."""


def create_player(
    folder: Path,
    look: Look,
    *,
    brightness: float,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: str = "Player",
) -> Player:
    """A new player of the look, with its rig at `location`, linked to the scene (ADR 0031). Blender adds `.001` to a
    name that is taken. Two calls with one location put two players on the same place.

    It refuses what `look_preset` refuses, and a kit, item or model that the cache lacks. A failure removes what was
    made. The collection keeps the brightness, which lights the items that a later clip holds."""
    appearance_collection.check_no_edit_mode("creating a player")
    preset = look_preset(look, shared_profile(folder).kits, _item_wear())
    body, shading, slots = appearance_preview.assemble_parts(preset, folder)
    textures = appearance_preview.texture_pixels(folder, body, brightness)
    collection = appearance_collection.build_collection(
        body, shading, preset, name, brightness, location, slots, textures
    )
    collection[appearance_collection.BRIGHTNESS_KEY] = brightness
    return Player(
        collection, appearance_collection.armature_of(collection), tuple(appearance_collection.parts(collection))
    )


@dataclass(frozen=True)
class Npc:
    """An NPC of `create_npc`."""

    collection: bpy.types.Collection
    """The NPC collection, which the bakes take."""
    rig: bpy.types.Object
    """The rig, which holds the scale of the NPC and its place."""
    mesh: bpy.types.Object


def create_npc(
    folder: Path,
    npc_id: int,
    *,
    brightness: float,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: str | None = None,
) -> Npc:
    """A new NPC body of the cache, with its rig at `location`, linked to the scene: its models recoloured and
    retextured as the NPC says, lit with its own light, scaled and rigged for the frame map of its stand sequence (ADR
    0025). `name` defaults to the NPC's name, such as `Zombie`. Blender adds `.001` to a name that is taken. Two
    calls with one location put two NPCs on the same place.

    It refuses an NPC that the cache lacks, an NPC with no models or with a model that has no vertex skins, and a
    stand sequence that the cache lacks, before any Blender data exists."""
    collection = npc_collection.create_npc(npc_id, folder, brightness, name)
    rig = appearance_collection.armature_of(collection)
    rig.location = location
    return Npc(collection, rig, appearance_collection.mesh_of(collection))


def attach_to_joint(
    obj: bpy.types.Object,
    rig: bpy.types.Object,
    joint: str,
    *,
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Constraint:
    """Put `obj` on a joint of a rig with a new Child Of constraint, so that it follows the joint through every clip
    and takes the scale of the rig. `offset` is the place of the object's origin from the head of the joint, in game
    units in the axes of the joint. `rotation` is an XYZ Euler in radians in those axes, and the object gets that
    rotation mode. It refuses a joint that the rig does not have, an object that is on a joint already and an object
    with a parent, before any change.

    Blender 5.3 gives a new Child Of constraint a pending inverse, which it sets at the next evaluation to cancel the
    target's transform at that moment. On a rig with a scale of 0.01, that made a held item 100 times too large
    (issue 170, gap e). So the inverse is the identity here, and nothing is pending."""
    joints = [] if rig.pose is None else [b.name for b in rig.pose.bones if not _is_label_bone(b.name)]
    if joint not in joints:
        raise ValueError(f"{rig.name} has no joint {joint!r}. Its joints are {', '.join(joints)}")
    if any(constraint.type == "CHILD_OF" for constraint in obj.constraints):
        raise ValueError(f"{obj.name} is on a joint already")
    if obj.parent is not None:
        raise ValueError(f"{obj.name} has the parent {obj.parent.name}, which would move it as well")
    constraint = obj.constraints.new("CHILD_OF")
    assert isinstance(constraint, bpy.types.ChildOfConstraint)
    constraint.target = rig
    constraint.subtarget = joint
    constraint.set_inverse_pending = False
    constraint.inverse_matrix = Matrix.Identity(4)
    obj.location = offset
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = rotation
    return constraint


def paint_in_client_order(
    player: "Player | bpy.types.Collection",
    *,
    attached: Sequence[bpy.types.Object] = (),
    reach: float | None = None,
) -> list[bpy.types.Object]:
    """Make a renderer with a depth test, such as EEVEE, show the faces of the player in the order that the client
    paints them, and return the objects that changed (ADR 0039).

    Each mesh part of the player gets a Geometry Nodes modifier after its Armature modifier. On each frame it reads the
    active camera of the scene and moves every vertex along its view ray, so the picture of the vertex stays, to a
    depth that puts each face in front of every face that the client paints before it. The view ray goes through the
    camera place for a perspective camera and along the view direction for an orthographic one. The whole player
    moves to within 0.27 world units in front of its nearest vertex. With no camera nothing moves.

    The moved player casts the shadows, so with a light that casts shadows, turn off shadow casting on the player's
    parts. Scenery that stands within those 0.27 units in front of the player, or between its near and far parts, is
    covered by the player. Duplicate Player and Update rebuild a player without the modifier, so call this again.

    `reach`, in world units, limits the move: a face of paint level n moves at most `reach * (n + 1) / 18` towards
    the camera, so no vertex moves more than `reach`. A face far behind the front of the player then keeps about its
    true depth, and scenery in front of it stays in front. Two faces whose paint levels differ by k still paint in the
    client's order while the farther one is less than `reach * k / 18` behind the nearer one. None is no limit. Each
    call sets the reach of the player, and its parts and attached objects all use it.

    `attached` holds other mesh objects that ride on the player, such as an item put on a joint with
    `attach_to_joint`. They get the modifier too, with every face painted as render priority 10, so that the hand
    does not cover them.

    A second call adds no second modifier. It gives the modifier to parts made since, such as the items that a later
    bake holds, and to new attached objects. The stored meshes do not change, so `is_edited` stays false. It refuses
    a player built before meshes stored the render priority, an attached object that is not a mesh, an attached
    object that is a part of the player and a reach that is not above 0, before any change."""
    collection = player if isinstance(player, bpy.types.Collection) else player.collection
    return appearance_paint_order.paint_in_client_order(collection, attached, reach)


def bake_clip(
    player: "Player | Npc | Chathead | SpotEffect | bpy.types.Collection",
    folder: Path,
    sequence: int,
    *,
    start: int = 0,
    repeat_until: int | None = None,
    action: bool = False,
    smooth: bool = False,
    set_scene_timing: bool = False,
) -> bpy.types.NlaStrip:
    """Bake a sequence of the cache onto the rig of a player, or of a player collection, as a strip that starts at Blender frame
    `start`, which can be below 0, and return the strip. `repeat_until`, `action` and `smooth` are those of
    `appearance_clip.bake_clip_to_rig`, which also names what is refused.

    The frame rate and the frame range of the scene stay as they are, unless `set_scene_timing` is set. Then the bake
    sets them as the Bake Clip button does. One Blender frame of a clip is one client tick, so a clip plays at its game
    speed only at 50 frames in a second. The 20 ms tick is unverified for revision 149
    (docs/open-questions.md#animation-client-tick-length).

    An NPC, a chathead, a spot effect or another NPC collection is baked with `appearance_clip.bake_npc_clip`, which
    poses a chathead with the chat frames of the clip (ADR 0038)."""
    if isinstance(player, SpotEffect) and player.rig is None:
        raise ValueError(f"{player.collection.name} has no sequence, so it has no rig to bake a clip on")
    collection = player if isinstance(player, bpy.types.Collection) else player.collection
    clip = CacheClip(Js5Store(folder), sequence)
    if npc_collection.NPC_KEY in collection:
        appearance_clip.bake_npc_clip(
            collection,
            clip,
            action=action,
            start=start,
            smooth=smooth,
            set_scene_timing=set_scene_timing,
            repeat_until=repeat_until,
        )
    else:
        appearance_clip.bake_clip_to_rig(
            collection,
            clip,
            action=action,
            start=start,
            smooth=smooth,
            cache_folder=str(folder),
            set_scene_timing=set_scene_timing,
            repeat_until=repeat_until,
        )
    animation = appearance_collection.armature_of(collection).animation_data
    assert animation is not None
    return next(s for s in animation.nla_tracks[appearance_clip.CLIP_TRACK].strips if round(s.frame_start) == start)


def key_travel(rig: bpy.types.Object, points: Sequence[Sequence[float]], *, start: int, run: bool = False) -> int:
    """Key the location of the rig object so that the actor is at the first point on frame `start` and goes from
    point to point at one speed: 30 frames for a tile at a walk and 15 at a run (ADR 0035). It returns the frame of
    the last point. Each point is x, y and z in the space of the rig object, such as a `Regions.tile_point`.

    The keys go to the action of the rig object, beside the clip strips of the bone bakes. The actor does not turn
    toward its direction. It refuses fewer than two points, a point without x, y and z, and two points in a row at
    the same x and y, which would get the same frame, before any key."""
    for number, point in enumerate(points, 1):
        if len(point) != 3:
            raise ValueError(f"Point {number} {tuple(point)} needs x, y and z")
    for number, (before, after) in enumerate(zip(points, points[1:], strict=False), 1):
        if (before[0], before[1]) == (after[0], after[1]):
            raise ValueError(f"Points {number} and {number + 1} are at the same x and y")
    frames = travel_frames(points, start, RUN_FRAMES_PER_TILE if run else WALK_FRAMES_PER_TILE)
    for point, frame in zip(points, frames, strict=True):
        rig.location = (point[0], point[1], point[2])
        rig.keyframe_insert("location", frame=frame)
    animation = rig.animation_data
    assert animation is not None and animation.action is not None
    for layer in animation.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:  # pyrefly: ignore[missing-attribute]
                for curve in bag.fcurves:
                    if curve.data_path == "location":
                        for key in curve.keyframe_points:
                            if start <= key.co.x <= frames[-1]:
                                key.interpolation = "LINEAR"
    return frames[-1]


@dataclass(frozen=True)
class Regions:
    """The regions of one `import_regions` call, in the order of the call."""

    collections: tuple[bpy.types.Collection, ...]
    appended: tuple[bool, ...]
    """For each region, whether it came from its saved region."""
    reports: tuple[RegionReport | None, ...]
    """The report of each import, or None for an appended region."""
    _terrains: "_Terrains"
    _origin: Vector
    _turn: Matrix

    def tile_point(self, x: int, y: int) -> Vector:
        """The Blender point of the centre of world tile (x, y) at its ground height, after the region origin and the
        turn. A script puts a player there. It refuses a tile outside the regions."""
        return self._turn @ (_unmoved_tile_point(self._terrains, x, y) - self._origin)


def import_regions(
    folder: Path,
    regions: Sequence[tuple[int, int]],
    *,
    brightness: float,
    origin_tile: tuple[int, int] | None = None,
    turn: float = 0.0,
    decoration_clearance: float = 0.0,
    saved_folder: Path | None = None,
    parent: bpy.types.Collection | None = None,
) -> Regions:
    """Import the regions, given by their x and y numbers, side by side as in the game, into `parent` or the scene
    collection (ADR 0031).

    `origin_tile` is the region origin: a world tile of one of the regions, whose centre goes to the Blender origin at
    its ground height. With None, the south-west corner of the first region is at the origin at height 0, as the
    operator puts one region. `turn` is in degrees, counterclockwise seen from above, around the origin. Both change
    only the location and the rotation of each object. `decoration_clearance` is the wall decoration clearance in
    game units (ADR 0034).

    With `saved_folder`, a region comes from its saved region `region-<x>_<y>.blend` there when the key of that file
    fits (ADR 0033). In every other case the region is imported and saved there.

    It refuses no region, a region named twice, a region that the cache lacks and a region origin outside the
    regions, before any change. The terrain of a region is loaded once, when the import or a tile point first needs
    it, so a saved region loads none until then. When `region_import.import_region` refuses a region for another cause, the regions
    before it stay in the file. A saved region that cannot be written gives a warning, and the import goes on."""
    regions = [(x, y) for x, y in regions]
    if not regions:
        raise ValueError("An import needs at least one region")
    for x, y in regions:
        if regions.count((x, y)) > 1:
            raise ValueError(f"Region {x}_{y} is named twice")
    store = Js5Store(folder)
    for x, y in regions:
        if not has_terrain(store, x, y):
            raise region_import.RefusalError(f"The cache has no terrain for region {x}_{y}")
    terrains = _Terrains(store, regions)
    origin = Vector() if origin_tile is None else _unmoved_tile_point(terrains, *origin_tile)
    turned = Matrix.Rotation(math.radians(turn), 3, "Z")
    parent = _scene_collection() if parent is None else parent
    collections: list[bpy.types.Collection] = []
    reports: list[RegionReport | None] = []
    for x, y in regions:
        collection = report = None
        path = None if saved_folder is None else saved_folder / f"region-{x}_{y}.blend"
        key = "" if path is None else region_files.region_key(folder, x, y, brightness, decoration_clearance)
        if path is not None:
            collection = region_files.append_region(parent, path, key)
        if collection is None:
            collection, report = region_import.import_region(
                parent, folder, x, y, brightness, decoration_clearance, terrains.of(x, y)
            )
            if path is not None:
                try:
                    region_files.save_region(collection, path, key)
                except OSError as error:
                    warnings.warn(f"Region {x}_{y} was not saved to {path}: {error}", stacklevel=2)
        offset = _region_offset(terrains, x, y) - origin
        # A list, because Blender 5.3 crashed on a change of objects during a loop over `all_objects`.
        for obj in list(collection.all_objects):
            obj.location = turned @ (obj.location + offset)
            obj.rotation_euler.z += math.radians(turn)
        collections.append(collection)
        reports.append(report)
    return Regions(
        tuple(collections), tuple(report is None for report in reports), tuple(reports), terrains, origin, turned
    )


def import_region(
    folder: Path,
    x: int,
    y: int,
    *,
    brightness: float,
    origin_tile: tuple[int, int] | None = None,
    turn: float = 0.0,
    decoration_clearance: float = 0.0,
    saved_folder: Path | None = None,
    parent: bpy.types.Collection | None = None,
) -> Regions:
    """`import_regions` for the one region (x, y)."""
    return import_regions(
        folder,
        [(x, y)],
        brightness=brightness,
        origin_tile=origin_tile,
        turn=turn,
        decoration_clearance=decoration_clearance,
        saved_folder=saved_folder,
        parent=parent,
    )


class _Terrains:
    def __init__(self, store: Js5Store, regions: Sequence[tuple[int, int]]) -> None:
        self.regions = tuple(regions)
        self._store = store
        self._loaded: dict[tuple[int, int], Terrain] = {}

    def of(self, x: int, y: int) -> Terrain:
        if (x, y) not in self._loaded:
            self._loaded[x, y] = load_terrain(self._store, x, y)
        return self._loaded[x, y]


def _region_offset(terrains: _Terrains, x: int, y: int) -> Vector:
    """Where the south-west corner of region (x, y) is from that of the first region, in game units."""
    first_x, first_y = terrains.regions[0]
    return Vector(((x - first_x) * REGION_SIZE * TILE_SIZE, (y - first_y) * REGION_SIZE * TILE_SIZE, 0.0))


def _unmoved_tile_point(terrains: _Terrains, x: int, y: int) -> Vector:
    """The centre of world tile (x, y) at its ground height, before the region origin and the turn."""
    region = (x // REGION_SIZE, y // REGION_SIZE)
    if region not in terrains.regions:
        names = ", ".join(f"{region_x}_{region_y}" for region_x, region_y in terrains.regions)
        raise ValueError(f"Tile ({x}, {y}) is in none of the regions {names}")
    point = tile_position(terrains.of(*region), x % REGION_SIZE, y % REGION_SIZE)
    return Vector(point) + _region_offset(terrains, *region)


def _is_label_bone(name: str) -> bool:
    return name.startswith(appearance_collection.BONE_PREFIX)


@functools.cache
def _item_wear() -> ItemWear:
    return load_item_wear()


def import_item(
    folder: Path,
    item_id: int,
    *,
    brightness: float,
    collection: bpy.types.Collection | None = None,
    name: str | None = None,
) -> bpy.types.Object:
    """A new mesh object of the inventory model of an item, lit with the item light (ADR 0032), in `collection` or the
    scene collection. The corner colours are in `rs_lit`, and the material is the emission material of players. The
    object is in game units with the origin of the model, so it has its true size beside a player. `name` defaults to
    the name and id of the item, such as `Waterskin(4) 1823`.

    A textured face shows its texture times its light value, and a face that the client never draws is left out (ADR
    0036). It refuses an item that the cache lacks, an item with no inventory model, and a texture that the cache
    lacks. Everything that can fail runs before any Blender data exists."""
    profile = shared_profile(folder)
    definition = profile.item_definitions.get(item_id)
    if definition is None:
        raise ValueError(f"The cache at {folder} has no item {item_id}")
    model = inventory_model(definition, profile.load_model)
    shading = light(model, item_lighting(definition))
    textures = appearance_preview.texture_pixels(folder, model, brightness)
    name = f"{definition.worn.name} {item_id}" if name is None else name
    mesh = appearance_preview.build_mesh(model, shading, name, brightness, loose=False, textures=textures)
    obj = bpy.data.objects.new(name, mesh)
    (_scene_collection() if collection is None else collection).objects.link(obj)
    return obj


def _scene_collection() -> bpy.types.Collection:
    scene = bpy.context.scene
    assert scene is not None
    return scene.collection


@dataclass(frozen=True)
class SpotEffect:
    """A spot effect of `create_spot_effect` (ADR 0037)."""

    collection: bpy.types.Collection
    rig: bpy.types.Object | None
    """The rig, which holds the scale, the turn and the place. None for a spot effect with no sequence."""
    mesh: bpy.types.Object
    start: int
    """The first frame that shows it."""
    end: int
    """The first frame that no longer shows it: the frame after its sequence, or the frame after `start` for a spot
    effect with no sequence, as `ap.fb` ends it."""


def create_spot_effect(
    folder: Path,
    spot_effect_id: int,
    *,
    brightness: float,
    start: int = 0,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    height: float = 0.0,
    joint: tuple[bpy.types.Object, str] | None = None,
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: str | None = None,
) -> SpotEffect:
    """A new spot effect of the cache, lit as the client lights it, that plays its sequence once from frame `start`
    and is hidden from the frame after its last tick (ADR 0037, docs/research/spot-effects.md).

    It is an NPC collection, rigged for the frame map of its sequence. The rig holds the scale and the turn of the
    spot effect. With no `joint`, the rig is at `location` and `height` game units higher, as the client lifts a spot
    effect on an actor by its height. With `joint=(rig, name)`, it is on that joint of the rig with `attach_to_joint`
    and `offset`. A spot effect with no sequence is one mesh object with the scale and the turn at its place, shown on
    the frame `start` only, as `ap.fb` ends it on the next tick. `name` defaults to `Spot effect <id>`.

    It refuses a spot effect that the cache lacks, a `location` or `height` with a `joint`, a joint that the rig
    lacks, and a model with no vertex skins for a spot effect with a sequence, before any Blender data exists."""
    if joint is not None and (tuple(location) != (0.0, 0.0, 0.0) or height != 0.0):
        raise ValueError("A spot effect on a joint takes its place from the joint, so it takes no location or height")
    if joint is not None:
        target, joint_name = joint
        joints = [] if target.pose is None else [b.name for b in target.pose.bones if not _is_label_bone(b.name)]
        if joint_name not in joints:
            raise ValueError(f"{target.name} has no joint {joint_name!r}. Its joints are {', '.join(joints)}")
    store = Js5Store(folder)
    effect = read_spot_effect(store, spot_effect_id)
    model = spot_effect_model(effect, shared_profile(folder).load_model)
    shading = light(model, spot_effect_lighting(effect))
    textures = appearance_preview.texture_pixels(folder, model, brightness)
    name = f"Spot effect {spot_effect_id}" if name is None else name
    place = (location[0], location[1], location[2] + height)
    # ej.c turns (x, z) to (z, -x), which is a quarter turn clockwise seen from above (spot-effects.md).
    turn = -math.radians(effect.rotation)
    width, height_scale, _ = spot_effect_scale(effect)
    if effect.sequence == -1:
        mesh = appearance_preview.build_mesh(model, shading, name, brightness, loose=False, textures=textures)
        collection = bpy.data.collections.new(name)
        _scene_collection().children.link(collection)
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        # Game (x, y, z) is Blender (x, z, -y), so the width scale goes on Blender x and y and the height on z.
        obj.scale = (width, width, height_scale)
        if joint is None:
            obj.location = place
            obj.rotation_euler.z = turn
        else:
            attach_to_joint(obj, joint[0], joint[1], offset=offset, rotation=(0.0, 0.0, turn))
        # ap.fb ends a graphic with no sequence on the tick after it starts (offset 2238, spot-effects.md).
        _key_shown(obj, start, start + 1)
        return SpotEffect(collection, None, obj, start, start + 1)
    if model.vertex_skins is None:
        raise ValueError(
            f"The model {effect.model} of spot effect {spot_effect_id} has no vertex skins for its sequence"
        )
    map_id, frame_map = npc_collection.sequence_frame_map(
        store, effect.sequence, f"The sequence {effect.sequence} of spot effect {spot_effect_id}"
    )
    clip = CacheClip(store, effect.sequence)
    # ap.fb ends the graphic when its frame passes the last one, so it plays one cycle with no loop (spot-effects.md).
    ticks = sum(count for _, count in frame_schedule(read_sequence(clip), action=False))
    record = {"npc": None, "name": name, "frame_map": map_id, "sequences": {}, "spot_effect": spot_effect_id}
    collection = npc_collection.build(
        model, shading, map_id, frame_map, spot_effect_scale(effect), name, record, brightness, textures
    )
    try:
        rig = appearance_collection.armature_of(collection)
        if joint is None:
            rig.location = place
            rig.rotation_euler.z = turn
        else:
            attach_to_joint(rig, joint[0], joint[1], offset=offset, rotation=(0.0, 0.0, turn))
        appearance_clip.bake_npc_clip(collection, clip, start=start, set_scene_timing=False)
        mesh_obj = appearance_collection.mesh_of(collection)
        _key_shown(mesh_obj, start, start + ticks)
    except Exception:
        appearance_collection.remove_collection(collection)
        raise
    return SpotEffect(collection, rig, mesh_obj, start, start + ticks)


def _key_shown(obj: bpy.types.Object, start: int, end: int | None) -> None:
    """Key the object hidden on the frame before `start`, shown on `start` and hidden again on `end`, in the viewport
    and in renders. Blender holds a key of a property that is true or false until the next key."""
    for frame, hidden in ((start - 1, True), (start, False), *(() if end is None else ((end, True),))):
        obj.hide_viewport = obj.hide_render = hidden
        obj.keyframe_insert("hide_viewport", frame=frame)
        obj.keyframe_insert("hide_render", frame=frame)
    obj.hide_viewport = obj.hide_render = False


@dataclass(frozen=True)
class Chathead:
    """A chathead of `create_player_chathead` or `create_npc_chathead` (ADR 0038)."""

    collection: bpy.types.Collection
    rig: bpy.types.Object
    mesh: bpy.types.Object


CHATNEU1 = 588
"""chatneu1, whose frame map 82 the human chat clips share (docs/research/chatheads.md)."""


def create_player_chathead(
    folder: Path,
    look: Look,
    *,
    brightness: float,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: str = "Chathead",
    rig_sequence: int = CHATNEU1,
) -> Chathead:
    """A new chathead of the look: the chathead models of its kits and the head models of its worn items, recoloured
    with its colour choices, lit with the widget light and rigged for the frame map of `rig_sequence`, with its rig at
    `location` (ADR 0038). It refuses what `look_preset` refuses, a look with no chathead model and a sequence that
    the cache lacks, before any Blender data exists."""
    profile = shared_profile(folder)
    preset = look_preset(look, profile.kits, _item_wear())
    model = player_head_model(
        preset.equipment,
        profile.kits,
        profile.items,
        profile.load_model,
        preset.colours,
        profile.palette,
        female=preset.female,
    )
    return _chathead(folder, model, name, brightness, location, rig_sequence, {"look": True})


def create_npc_chathead(
    folder: Path,
    npc_id: int,
    *,
    brightness: float,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: str | None = None,
    rig_sequence: int = CHATNEU1,
) -> Chathead:
    """A new chathead of the NPC: its chathead models, recoloured and retextured as the NPC says, lit with the widget
    light and rigged for the frame map of `rig_sequence`, with its rig at `location` (ADR 0038). `name` defaults to
    the NPC's name and `chathead`, such as `Man chathead`. It refuses an NPC that the cache lacks, an NPC with no
    chathead models and a sequence that the cache lacks, before any Blender data exists."""
    npc = read_npc(Js5Store(folder), npc_id)
    model = npc_head_model(npc, shared_profile(folder).load_model)
    name = f"{npc.name} chathead" if name is None else name
    return _chathead(folder, model, name, brightness, location, rig_sequence, {"npc": npc_id})


def _chathead(
    folder: Path,
    model: Model,
    name: str,
    brightness: float,
    location: tuple[float, float, float],
    rig_sequence: int,
    source: dict[str, object],
) -> Chathead:
    if model.vertex_skins is None:
        raise ValueError(f"The chathead {name} has no vertex skins, so it cannot have a rig")
    shading = light(model, WIDGET_LIGHTING)
    textures = appearance_preview.texture_pixels(folder, model, brightness)
    map_id, frame_map = npc_collection.sequence_frame_map(Js5Store(folder), rig_sequence, f"Sequence {rig_sequence}")
    # The NPC id stays null, so the NPC panel gives a chathead no Combat row (ADR 0038).
    record = {"npc": None, "name": name, "frame_map": map_id, "sequences": {}, "chathead": source}
    collection = npc_collection.build(
        model, shading, map_id, frame_map, (1.0, 1.0, 1.0), name, record, brightness, textures
    )
    rig = appearance_collection.armature_of(collection)
    rig.location = location
    return Chathead(collection, rig, appearance_collection.mesh_of(collection))


def chat_clip(name: str) -> int:
    """The sequence id of a chat clip by its name, such as `chathap1` (567), from `data/animation_names.json`. It refuses
    a name that is not a chat clip."""
    ids = {clip_name: sequence_id for sequence_id, clip_name in load_chat_clip_names().items()}
    if name not in ids:
        raise ValueError(f"{name!r} is not a chat clip. The chat clips include chathap1, chatneu1 and chatang1")
    return ids[name]


def visible_share(
    actor: "Player | Npc | bpy.types.Collection", frame: int, *, joint: str | None = "head", samples: int = 24
) -> Visibility:
    """How much of the faces of a joint of an actor the camera of the scene sees on a frame, such as the head of a
    player, with no render (ADR 0042). `joint=None` takes every face of the mesh objects of the actor. The call sets the
    scene to the frame.

    The faces of a joint are those whose vertices are all on the joint bone or on a label bone directly under it.
    `samples` by `samples` rays go through the box of those faces in the picture. A ray that meets such a face is
    a sample. It is visible when it is inside the frame and no drawn face of the scene is nearer on it. The result
    gives the counts, the share `visible / samples` and the objects that cover samples, and no verdict.

    The rays meet the evaluated scene, so the faces that `paint_in_client_order` moved are where the renderer draws
    them. A face is drawn when its object is not hidden in renders, when it is not nearer than the clip start of the
    camera, and when the camera sees its front or its material has no backface culling. A face with a face alpha, a
    texture with clear texels or a fade covers as an opaque face. An object that is hidden in the viewport is not in
    the scene that the rays meet.

    It refuses a scene with no camera, a joint that the rig lacks, an actor with no rig or two rigs when a joint is
    named, and fewer than 1 sample, before any change. After it set the frame, it refuses an actor with a mesh object
    that is not in the evaluated scene: one that is hidden in the viewport or in an excluded collection."""
    return scene_facts.visible_share(_actor_collection(actor), frame, joint, samples)


def frame_box(
    actor: "Player | Npc | bpy.types.Collection",
    frame: int,
    *,
    joint: str | None = None,
    band: tuple[float, float] | None = None,
) -> FrameBox | None:
    """The box of an actor in the frame of the camera of the scene on a frame, with no render (ADR 0042): its left
    and right edges as fractions of the frame width from the left edge, and its top and bottom edges as fractions of
    the frame height from the top edge. A value below 0 or above 1 is outside the frame. `joint` takes the faces
    of one joint, as `visible_share` does. The call sets the scene to the frame.

    `in_frame` is the share of the box area inside the frame. `band` is a band of rows, as two fractions of the
    frame height from the top, such as `(0.7, 1.0)` for the lowest 30 % of the frame, and `in_band` is the share of
    the box area inside the frame and inside the band.

    The box holds every face of the mesh objects that are not hidden in renders, also a face that something covers.
    The part of a face nearer than the clip start of the camera is cut off. It returns None when no face is in front
    of the clip start. It refuses a scene with no camera, a joint that the rig lacks, an actor with no rig or two rigs
    when a joint is named, and a band that ends above its start, before any change. After it set the frame, it refuses
    an actor with a mesh object that is not in the evaluated scene, as `visible_share` does."""
    return scene_facts.frame_box(_actor_collection(actor), frame, joint, band)


def camera_enclosures(frame: int) -> tuple[Enclosure, ...]:
    """The mesh objects that the camera of the scene is inside of on a frame, with no render (ADR 0042). The call sets
    the scene to the frame.

    26 rays leave the camera place: the directions whose x, y and z are each -1, 0 or 1. An object is named when
    the first face on a ray is a back face of it, with the share of the 26 rays for which that holds, largest first.
    A closed mesh around the camera has the share 1. An object that is hidden in renders is passed through. A wall
    with one side, seen from behind, also gets a share, so the caller sets the share that counts as inside.

    It refuses a scene with no camera, before any change."""
    return scene_facts.camera_enclosures(frame)


def _actor_collection(actor: "Player | Npc | bpy.types.Collection") -> bpy.types.Collection:
    return actor if isinstance(actor, bpy.types.Collection) else actor.collection
