"""The scene facts of scripted use: what the camera sees of an actor on one frame, read from the evaluated scene with
rays and with no render (spec 241, ADR 0042). `scripting` holds the functions that a script calls."""

from collections.abc import Sequence
from dataclasses import dataclass

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from .appearance_collection import BONE_PREFIX

ENCLOSURE_DIRECTIONS = tuple(
    Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)
)
MAX_SKIPS = 256
FLOAT_STEPS = 8 * 2.0**-23


@dataclass(frozen=True)
class Visibility:
    """How much of the faces of a joint, or of a whole actor, the camera sees on one frame (`scripting.visible_share`)."""

    samples: int
    """The rays that meet a drawn face of the joint."""
    in_frame: int
    """Those of them inside the frame."""
    visible: int
    """Those inside the frame on which no drawn face of the scene is nearer than the face of the joint."""
    share: float
    """`visible / samples`, and 0 with no sample."""
    covered_by: tuple[tuple[str, int], ...]
    """The name of each object that covers a sample inside the frame, with the number of samples, most first."""


@dataclass(frozen=True)
class FrameBox:
    """The box of the faces of an actor in the frame (`scripting.frame_box`). `left` and `right` are fractions of the
    frame width from its left edge, and `top` and `bottom` of the frame height from its top edge, so a value below 0
    or above 1 is outside the frame."""

    left: float
    top: float
    right: float
    bottom: float
    in_frame: float
    """The share of the box area inside the frame."""
    in_band: float | None
    """The share of the box area inside the frame and inside the band of the call. None with no band."""


@dataclass(frozen=True)
class Enclosure:
    """A mesh object that the camera place is inside of, as far as `share` says (`scripting.camera_enclosures`)."""

    name: str
    share: float
    """The share of the 26 directions from the camera place whose first face is a back face of the object."""


class _View:
    def __init__(self, scene: bpy.types.Scene) -> None:
        camera = _camera(scene)
        assert isinstance(camera.data, bpy.types.Camera)
        corners = camera.data.view_frame(scene=scene)
        self.left = min(c.x for c in corners)
        self.right = max(c.x for c in corners)
        self.bottom = min(c.y for c in corners)
        self.top = max(c.y for c in corners)
        self.depth = -corners[0].z
        self.orthographic = camera.data.type == "ORTHO"
        self.near = camera.data.clip_start
        location, rotation, _ = camera.matrix_world.decompose()
        self.matrix = Matrix.Translation((location.x, location.y, location.z)) @ rotation.to_matrix().to_4x4()
        self.inverse = self.matrix.inverted()
        self.place = location
        self.forward = (rotation @ Vector((0.0, 0.0, -1.0))).normalized()

    def picture(self, point: Vector) -> tuple[float, float]:
        scale = 1.0 if self.orthographic else self.depth / -point.z
        return (
            (point.x * scale - self.left) / (self.right - self.left),
            (self.top - point.y * scale) / (self.top - self.bottom),
        )

    def ray(self, u: float, v: float) -> tuple[Vector, Vector]:
        x = self.left + u * (self.right - self.left)
        y = self.top - v * (self.top - self.bottom)
        if self.orthographic:
            return self.matrix @ Vector((x, y, -self.near)), self.forward
        direction = Vector((x, y, -self.depth))
        start = direction * (self.near / self.depth)
        return self.matrix @ start, (self.matrix.to_3x3() @ direction).normalized()

    def faces_camera(self, corners: Sequence[Vector]) -> bool:
        pairs = list(zip(corners, [*corners[1:], corners[0]], strict=True))
        normal = Vector(
            (
                sum(a.y * b.z - a.z * b.y for a, b in pairs),
                sum(a.z * b.x - a.x * b.z for a, b in pairs),
                sum(a.x * b.y - a.y * b.x for a, b in pairs),
            )
        )
        centre = sum(corners, Vector()) / len(corners)
        ray = self.forward if self.orthographic else centre - self.place
        return normal.dot(ray) < 0

    def clipped(self, corners: Sequence[Vector]) -> list[Vector]:
        points = [self.inverse @ corner for corner in corners]
        kept: list[Vector] = []
        for a, b in zip(points, [*points[1:], points[0]], strict=True):
            a_in, b_in = -a.z >= self.near, -b.z >= self.near
            if a_in:
                kept.append(a)
            if a_in != b_in:
                kept.append(a.lerp(b, (-self.near - a.z) / (b.z - a.z)))
        return kept


def _scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def _camera(scene: bpy.types.Scene) -> bpy.types.Object:
    camera = scene.camera
    if camera is None or not isinstance(camera.data, bpy.types.Camera):
        raise ValueError(f"The scene {scene.name} has no camera, so nothing sees it")
    return camera


def _at_frame(scene: bpy.types.Scene, frame: int) -> bpy.types.Depsgraph:
    scene.frame_set(frame)
    return bpy.context.evaluated_depsgraph_get()


def _joint_bones(collection: bpy.types.Collection, joint: str | None) -> set[str] | None:
    if joint is None:
        return None
    rig = _rig(collection)
    armature = rig.data
    assert isinstance(armature, bpy.types.Armature)
    joints = [bone.name for bone in armature.bones if not bone.name.startswith(BONE_PREFIX)]
    if joint not in joints:
        raise ValueError(f"{rig.name} has no joint {joint!r}. Its joints are {', '.join(joints)}")
    labels = (child.name for child in armature.bones[joint].children if child.name.startswith(BONE_PREFIX))
    return {joint, *labels}


def _meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.all_objects if obj.type == "MESH"]


def _rig(collection: bpy.types.Collection) -> bpy.types.Object:
    rigs = [obj for obj in collection.all_objects if obj.type == "ARMATURE"]
    if len(rigs) != 1:
        raise ValueError(f"The collection {collection.name} should hold one rig, it holds {len(rigs)}")
    return rigs[0]


@dataclass(frozen=True)
class _Face:
    name: str
    index: int
    corners: list[Vector]
    culled: bool


def _faces(collection: bpy.types.Collection, depsgraph: bpy.types.Depsgraph, bones: set[str] | None) -> list[_Face]:
    faces: list[_Face] = []
    for obj in _meshes(collection):
        evaluated = obj.evaluated_get(depsgraph)
        if not evaluated.is_evaluated:
            raise ValueError(
                f"{obj.name} of {collection.name} is not in the scene that the camera sees: it is hidden in the "
                "viewport, or its collection is excluded from the view layer"
            )
        if evaluated.hide_render:
            continue
        mesh = evaluated.data
        assert isinstance(mesh, bpy.types.Mesh)
        matrix = evaluated.matrix_world
        flipped = matrix.determinant() < 0
        points = [matrix @ vertex.co for vertex in mesh.vertices]
        on_joint = None
        if bones is not None:
            groups = {group.index for group in obj.vertex_groups if group.name in bones}
            on_joint = [
                bool(vertex.groups) and max(vertex.groups, key=lambda g: g.weight).group in groups
                for vertex in mesh.vertices
            ]
        culls = [material is not None and material.use_backface_culling for material in mesh.materials]
        for polygon in mesh.polygons:
            indices = [mesh.loops[polygon.loop_start + corner].vertex_index for corner in range(polygon.loop_total)]
            if on_joint is not None and not all(on_joint[index] for index in indices):
                continue
            corners = [points[index] for index in indices]
            if flipped:
                corners.reverse()
            culled = polygon.material_index < len(culls) and culls[polygon.material_index]
            faces.append(_Face(obj.name, polygon.index, corners, culled))
    return faces


def _is_drawn(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph, index: int, back: bool) -> bool:
    evaluated = obj.evaluated_get(depsgraph)
    if evaluated.hide_render:
        return False
    if not back:
        return True
    mesh = evaluated.data
    if not isinstance(mesh, bpy.types.Mesh) or not 0 <= index < len(mesh.polygons):
        return True
    slot = mesh.polygons[index].material_index
    material = mesh.materials[slot] if slot < len(mesh.materials) else None
    return material is None or not material.use_backface_culling


def _first_hit(
    scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph, start: Vector, direction: Vector, culling: bool
) -> tuple[str, float, bool, int] | None:
    travelled = 0.0
    skipped: tuple[str, int] | None = None
    step = 0.0
    for _ in range(MAX_SKIPS):
        hit, location, normal, index, obj, _matrix = scene.ray_cast(depsgraph, start, direction)
        if not hit:
            return None
        distance = travelled + (location - start).length
        back = normal.dot(direction) > 0
        if _is_drawn(obj, depsgraph, index, back and culling):
            return obj.name, distance, back, index
        if skipped == (obj.name, index):
            step *= 2
        else:
            step = max(1e-4, distance * 1e-5, max(abs(location.x), abs(location.y), abs(location.z)) * FLOAT_STEPS)
        skipped = (obj.name, index)
        travelled = distance + step
        start = location + direction * step
    raise ValueError(f"A ray passed {MAX_SKIPS} faces that are not drawn and met no end")


def visible_share(collection: bpy.types.Collection, frame: int, joint: str | None, samples: int) -> Visibility:
    scene = _scene()
    _camera(scene)
    bones = _joint_bones(collection, joint)
    if samples < 1:
        raise ValueError(f"{samples} samples for each axis cannot measure a share. Give at least 1")
    depsgraph = _at_frame(scene, frame)
    view = _View(scene)
    faces = [
        face for face in _faces(collection, depsgraph, bones) if not face.culled or view.faces_camera(face.corners)
    ]
    own = {(face.name, face.index) for face in faces}
    drawn = [face.corners for face in faces]
    places = [view.picture(point) for corners in drawn for point in view.clipped(corners)]
    if not places:
        return Visibility(0, 0, 0, 0.0, ())
    left, right = min(u for u, _ in places), max(u for u, _ in places)
    top, bottom = min(v for _, v in places), max(v for _, v in places)
    vertices = [corner for corners in drawn for corner in corners]
    polygons, start = [], 0
    for corners in drawn:
        polygons.append(list(range(start, start + len(corners))))
        start += len(corners)
    tree = BVHTree.FromPolygons([(vertex.x, vertex.y, vertex.z) for vertex in vertices], polygons)
    met = in_frame = visible = 0
    covered: dict[str, int] = {}
    for row in range(samples):
        for column in range(samples):
            u = left + (column + 0.5) / samples * (right - left)
            v = top + (row + 0.5) / samples * (bottom - top)
            origin, direction = view.ray(u, v)
            _location, _normal, _index, distance = tree.ray_cast(origin, direction)
            if distance is None:
                continue
            met += 1
            if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
                continue
            in_frame += 1
            first = _first_hit(scene, depsgraph, origin, direction, culling=True)
            if first is None or (first[0], first[3]) in own or first[1] >= distance - _margin(origin, distance):
                visible += 1
            else:
                covered[first[0]] = covered.get(first[0], 0) + 1
    by_count = tuple(sorted(covered.items(), key=lambda item: (-item[1], item[0])))
    return Visibility(met, in_frame, visible, visible / met if met else 0.0, by_count)


def _margin(origin: Vector, distance: float) -> float:
    reach = max(abs(origin.x), abs(origin.y), abs(origin.z)) + distance
    return max(1e-5, distance * 1e-5, reach * FLOAT_STEPS)


def _overlap(low: float, high: float, start: float, end: float) -> float:
    return max(0.0, min(high, end) - max(low, start))


def frame_box(
    collection: bpy.types.Collection, frame: int, joint: str | None, band: tuple[float, float] | None
) -> FrameBox | None:
    scene = _scene()
    _camera(scene)
    bones = _joint_bones(collection, joint)
    if band is not None and not band[0] <= band[1]:
        raise ValueError(f"The band {band} ends above its start. Give its top, then its bottom")
    depsgraph = _at_frame(scene, frame)
    view = _View(scene)
    places = [
        view.picture(point) for face in _faces(collection, depsgraph, bones) for point in view.clipped(face.corners)
    ]
    if not places:
        return None
    left, right = min(u for u, _ in places), max(u for u, _ in places)
    top, bottom = min(v for _, v in places), max(v for _, v in places)
    area = (right - left) * (bottom - top)
    wide = _overlap(left, right, 0.0, 1.0)
    in_frame = wide * _overlap(top, bottom, 0.0, 1.0) / area if area else 0.0
    in_band = None
    if band is not None:
        in_band = wide * _overlap(top, bottom, max(band[0], 0.0), min(band[1], 1.0)) / area if area else 0.0
    return FrameBox(left, top, right, bottom, in_frame, in_band)


def camera_enclosures(frame: int) -> tuple[Enclosure, ...]:
    scene = _scene()
    _camera(scene)
    depsgraph = _at_frame(scene, frame)
    view = _View(scene)
    backs: dict[str, int] = {}
    for direction in ENCLOSURE_DIRECTIONS:
        first = _first_hit(scene, depsgraph, view.place, direction, culling=False)
        if first is not None and first[2]:
            backs[first[0]] = backs.get(first[0], 0) + 1
    ordered = sorted(backs.items(), key=lambda item: (-item[1], item[0]))
    return tuple(Enclosure(name, count / len(ENCLOSURE_DIRECTIONS)) for name, count in ordered)
