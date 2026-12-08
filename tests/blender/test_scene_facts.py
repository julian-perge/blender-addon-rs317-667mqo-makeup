"""Tests of the scene facts of scripted use (spec 241, ADR 0042): what the camera sees of an actor, with no render."""

import math
from pathlib import Path

import bmesh
import bpy
import pytest
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from rsps_toolkit.blender import appearance_clip, scripting
from rsps_toolkit.formats.appearance_look import Look

FIXTURES = Path(__file__).parent.parent / "fixtures"
WALK_CLIP = FIXTURES / "animation149" / "walk"
BRIGHTNESS = 0.6
PAINTED_LOOK = Look(kits={"torso": 18}, colours=(0, 6, 0, 0, 0), items=(1149, 2653, 4087, 1333, 1201))
# The camera of the hand-made scenes is 10 units in front of the origin and looks along +y. Its lens is half its
# sensor, so the frame is as wide as twice the distance: at the origin it reaches from -10 to 10 on x and on z.
CAMERA_PLACE = (0.0, -10.0, 0.0)
SAMPLES = 24


@pytest.fixture(autouse=True)
def empty_file_and_no_add_on():
    """Scripted use runs with the add-on not enabled, so no test here registers it."""
    bpy.ops.wm.read_homefile(use_empty=True)
    preferences = bpy.context.preferences
    assert preferences is not None
    assert "rsps_toolkit" not in preferences.addons


def the_scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def add_camera(
    place=CAMERA_PLACE, *, orthographic: bool = False, width: int = 100, height: int = 100
) -> bpy.types.Object:
    scene = the_scene()
    data = bpy.data.cameras.new("Camera")
    data.sensor_width = 36.0
    data.lens = 18.0
    if orthographic:
        data.type = "ORTHO"
        data.ortho_scale = 20.0
    camera = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(camera)
    camera.location = place
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = width, height
    return camera


def rectangle(
    name: str,
    x: tuple[float, float],
    z: tuple[float, float],
    y: float = 0.0,
    *,
    collection: bpy.types.Collection | None = None,
    group: str | None = None,
    away: bool = False,
) -> bpy.types.Object:
    """One face in a plane of constant y. It faces the camera of the hand-made scenes, or away from it."""
    corners = [(x[0], y, z[0]), (x[1], y, z[0]), (x[1], y, z[1]), (x[0], y, z[1])]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners[::-1] if away else corners, [], [(0, 1, 2, 3)])
    obj = bpy.data.objects.new(name, mesh)
    (the_scene().collection if collection is None else collection).objects.link(obj)
    if group is not None:
        obj.vertex_groups.new(name=group).add([0, 1, 2, 3], 1.0, "REPLACE")
    return obj


def hand_made_actor(
    head_x: tuple[float, float] = (-1.0, 1.0), head_z: tuple[float, float] = (-1.0, 1.0), y: float = 0.0
) -> bpy.types.Collection:
    """An actor whose rig has the joints spine and head, with a label bone under the head. Its head is one square
    face on that label bone."""
    collection = bpy.data.collections.new("Actor")
    the_scene().collection.children.link(collection)
    armature = bpy.data.armatures.new("Actor_armature")
    rig = bpy.data.objects.new("Actor_rig", armature)
    collection.objects.link(rig)
    layer = bpy.context.view_layer
    assert layer is not None
    layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    parent = None
    for bone_name, height in (("spine", 0.0), ("head", 1.0), ("label_1", 2.0)):
        bone = armature.edit_bones.new(bone_name)
        bone.head, bone.tail = (0.0, 0.0, height), (0.0, 0.0, height + 1.0)
        bone.parent = parent
        parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")
    rectangle("Actor head", head_x, head_z, y, collection=collection, group="label_1")
    return collection


def add_body(collection: bpy.types.Collection, x: tuple[float, float], z: tuple[float, float], y: float = 0.0):
    return rectangle("Actor body", x, z, y, collection=collection, group="spine")


def test_a_wall_in_front_of_the_half_of_the_head_right_of_the_view_axis_leaves_half_of_it_visible():
    actor = hand_made_actor()
    add_camera()
    rectangle("Wall", (0.0, 50.0), (-50.0, 50.0), y=-1.0)

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # The edge of the wall is on the view axis, so it is at the middle of the picture at every depth, and the head is
    # as wide to the left of the axis as to the right.
    assert (seen.samples, seen.in_frame, seen.visible) == (SAMPLES * SAMPLES, SAMPLES * SAMPLES, SAMPLES * SAMPLES // 2)
    assert seen.share == 0.5
    assert seen.covered_by == (("Wall", SAMPLES * SAMPLES // 2),)


def test_a_head_with_nothing_in_front_of_it_is_wholly_visible_and_the_default_joint_is_the_head():
    actor = hand_made_actor()
    add_body(actor, (-1.0, 1.0), (-3.0, -1.0))
    add_camera()

    seen = scripting.visible_share(actor, 1)

    # The default is 24 samples for each axis, and the square head fills its own box in the picture.
    assert (seen.samples, seen.in_frame, seen.visible, seen.share, seen.covered_by) == (576, 576, 576, 1.0, ())


def test_the_left_frame_edge_through_the_middle_of_the_head_leaves_half_of_it_visible():
    # The frame reaches to x = -10 at the depth of the head, and the head reaches from -11 to -9.
    actor = hand_made_actor(head_x=(-11.0, -9.0))
    add_camera()

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    assert (seen.samples, seen.in_frame, seen.visible) == (
        SAMPLES * SAMPLES,
        SAMPLES * SAMPLES // 2,
        SAMPLES * SAMPLES // 2,
    )
    assert seen.share == 0.5
    assert seen.covered_by == ()


def test_another_part_of_the_same_actor_in_front_of_the_head_covers_it_and_is_named():
    actor = hand_made_actor()
    add_body(actor, (-50.0, 0.0), (-50.0, 50.0), y=-1.0)
    add_camera()

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # The body ends on the view axis and covers the half of the head left of it.
    assert seen.share == 0.5
    assert seen.covered_by == (("Actor body", SAMPLES * SAMPLES // 2),)


def test_with_no_joint_the_share_is_of_the_whole_actor():
    actor = hand_made_actor(head_z=(0.0, 2.0))
    add_body(actor, (-1.0, 1.0), (-2.0, 0.0))
    add_camera()
    rectangle("Wall", (-50.0, 50.0), (-50.0, 0.0), y=-1.0)

    whole = scripting.visible_share(actor, 1, joint=None, samples=SAMPLES)
    head = scripting.visible_share(actor, 1, joint="head", samples=SAMPLES)
    spine = scripting.visible_share(actor, 1, joint="spine", samples=SAMPLES)

    # The wall ends on the view axis and covers all that is below it: the body, which is half of the actor. The
    # faces of the joint spine are those of the body only, though the joint head is under it in the rig.
    assert (whole.samples, whole.share) == (SAMPLES * SAMPLES, 0.5)
    assert (head.samples, head.share) == (SAMPLES * SAMPLES, 1.0)
    assert (spine.samples, spine.share) == (SAMPLES * SAMPLES, 0.0)


def test_an_object_that_is_hidden_in_renders_covers_nothing_and_a_hidden_part_has_no_samples():
    actor = hand_made_actor()
    add_camera()
    wall = rectangle("Wall", (0.0, 50.0), (-50.0, 50.0), y=-1.0)
    wall.hide_render = True

    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 1.0

    actor.objects["Actor head"].hide_render = True
    hidden = scripting.visible_share(actor, 1, samples=SAMPLES)
    assert (hidden.samples, hidden.in_frame, hidden.visible, hidden.share, hidden.covered_by) == (0, 0, 0, 0.0, ())
    assert scripting.frame_box(actor, 1) is None


def test_an_object_that_is_hidden_in_the_viewport_covers_nothing_and_a_collection_hidden_in_renders_still_covers():
    actor = hand_made_actor()
    add_camera()
    wall = rectangle("Wall", (0.0, 50.0), (-50.0, 50.0), y=-1.0)
    wall.hide_viewport = True

    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 1.0

    wall.hide_viewport = False
    scenery = bpy.data.collections.new("Scenery")
    the_scene().collection.children.link(scenery)
    the_scene().collection.objects.unlink(wall)
    scenery.objects.link(wall)
    scenery.hide_render = True

    # Limits of ADR 0042: the rays meet the scene of the viewport, and only the flag of the object is read.
    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 0.5


def material(name: str, culling: bool) -> bpy.types.Material:
    made = bpy.data.materials.new(name)
    made.use_backface_culling = culling
    return made


def test_a_back_face_covers_only_when_its_material_draws_back_faces():
    actor = hand_made_actor()
    add_camera()
    # Two faces that the camera sees from behind: the one above the view axis has backface culling, the one below
    # has none. Both end on the view axis at the right of it.
    mesh = bpy.data.meshes.new("Wall")
    mesh.from_pydata(
        [(0, -1, 0), (0, -1, 50), (50, -1, 50), (50, -1, 0), (0, -1, -50), (50, -1, -50)],
        [],
        [(0, 1, 2, 3), (4, 0, 3, 5)],
    )
    mesh.materials.append(material("culled", True))
    mesh.materials.append(material("two sided", False))
    mesh.polygons[1].material_index = 1
    wall = bpy.data.objects.new("Wall", mesh)
    the_scene().collection.objects.link(wall)

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # Only the lower right quarter of the head is behind a face that is drawn.
    assert seen.share == 0.75
    assert seen.covered_by == (("Wall", SAMPLES * SAMPLES // 4),)


def test_a_face_of_the_joint_that_is_culled_from_behind_gives_no_samples():
    actor = hand_made_actor()
    head = actor.objects["Actor head"]
    assert isinstance(head.data, bpy.types.Mesh)
    head.data.materials.append(material("culled", True))
    add_camera((0.0, 10.0, 0.0)).rotation_euler = (math.pi / 2, 0.0, math.pi)

    assert scripting.visible_share(actor, 1, samples=SAMPLES).samples == 0


def test_a_face_nearer_than_the_clip_start_of_the_camera_covers_nothing():
    actor = hand_made_actor()
    camera = add_camera()
    assert isinstance(camera.data, bpy.types.Camera)
    camera.data.clip_start = 0.5
    rectangle("Wall", (0.0, 50.0), (-50.0, 50.0), y=-9.75)

    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 1.0

    camera.data.clip_start = 0.125
    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 0.5


def test_under_an_orthographic_camera_a_wall_covers_what_is_behind_it_along_the_view_direction():
    actor = hand_made_actor()
    add_camera(orthographic=True)
    rectangle("Wall", (0.5, 50.0), (-50.0, 50.0), y=-5.0)

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # The head reaches from -1 to 1 on x, and the wall starts at 0.5: a quarter of the head is behind it.
    assert seen.share == 0.75
    assert seen.covered_by == (("Wall", SAMPLES * SAMPLES // 4),)


def test_the_facts_are_of_the_frame_that_the_call_names():
    actor = hand_made_actor()
    add_camera()
    wall = rectangle("Wall", (0.0, 50.0), (-50.0, 50.0), y=-1.0)
    wall.keyframe_insert("location", frame=1)
    wall.location.x = 100.0
    wall.keyframe_insert("location", frame=2)
    head = actor.objects["Actor head"]
    head.keyframe_insert("location", frame=1)
    head.location.x = 10.0
    head.keyframe_insert("location", frame=3)

    # On frame 2 the wall is 100 units to the right, out of the way of the head.
    assert scripting.visible_share(actor, 1, samples=SAMPLES).share == 0.5
    assert scripting.visible_share(actor, 2, samples=SAMPLES).share == 1.0
    # On frame 3 the head is 10 units to the right, with its middle on the right frame edge.
    box = scripting.frame_box(actor, 3)
    assert box is not None
    assert (box.left, box.right) == pytest.approx((0.95, 1.05), abs=1e-6)
    assert the_scene().frame_current == 3


def test_the_facts_refuse_a_scene_with_no_camera_a_joint_that_the_rig_lacks_and_no_samples_before_any_change():
    actor = hand_made_actor()
    the_scene().frame_set(5)
    with pytest.raises(ValueError, match="no camera"):
        scripting.visible_share(actor, 1)
    with pytest.raises(ValueError, match="no camera"):
        scripting.frame_box(actor, 1)
    with pytest.raises(ValueError, match="no camera"):
        scripting.camera_enclosures(1)
    add_camera()
    with pytest.raises(ValueError, match="no joint 'neck'.*spine, head"):
        scripting.visible_share(actor, 1, joint="neck")
    with pytest.raises(ValueError, match="no joint 'label_1'"):
        scripting.frame_box(actor, 1, joint="label_1")
    with pytest.raises(ValueError, match="samples"):
        scripting.visible_share(actor, 1, samples=0)
    with pytest.raises(ValueError, match="band"):
        scripting.frame_box(actor, 1, band=(1.0, 0.7))
    assert the_scene().frame_current == 5


def sphere_head_actor(place: tuple[float, float, float], scale: float) -> bpy.types.Collection:
    """An actor whose head is a sphere of radius 12 on the joint head, under a rig at a place with a scale."""
    collection = hand_made_actor()
    old = collection.objects["Actor head"]
    bpy.data.objects.remove(old)
    mesh = bpy.data.meshes.new("Actor head")
    made = bmesh.new()
    bmesh.ops.create_uvsphere(made, u_segments=16, v_segments=8, radius=12.0)
    made.to_mesh(mesh)
    made.free()
    head = bpy.data.objects.new("Actor head", mesh)
    collection.objects.link(head)
    head.vertex_groups.new(name="head").add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    rig = collection.objects["Actor_rig"]
    head.parent = rig
    rig.location = place
    rig.scale = (scale, scale, scale)
    return collection


@pytest.mark.parametrize(
    ("place", "scale", "distance"),
    [
        ((30000.0, 20000.0, 55.0), 1.0, 300.0),
        ((80000.0, 60000.0, 55.0), 1.0, 400.0),
        ((300.0, 200.0, 0.55), 0.01, 4.0),
        ((3000.0, 2000.0, 0.55), 0.01, 6.0),
    ],
)
def test_a_head_far_from_the_world_origin_or_under_a_scaled_rig_does_not_cover_itself(place, scale, distance):
    actor = sphere_head_actor(place, scale)
    add_camera((place[0], place[1] - distance, place[2]))

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # Nothing else is in the scene, so every ray that meets the head sees it. The outline of the sphere has 16
    # sides, so it fills 8 sin(pi / 8) / 4 = 0.765 of its box: about 441 of the 576 rays.
    assert seen.samples > 400
    assert (seen.in_frame, seen.visible, seen.share, seen.covered_by) == (seen.samples, seen.samples, 1.0, ())


def test_a_wall_in_front_of_a_head_far_from_the_world_origin_still_covers_it():
    actor = sphere_head_actor((30000.0, 20000.0, 55.0), 1.0)
    add_camera((30000.0, 19700.0, 55.0))
    rectangle("Wall", (30000.0, 30500.0), (-500.0, 500.0), y=19950.0)

    seen = scripting.visible_share(actor, 1, samples=SAMPLES)

    # The wall ends on the view axis, and the sphere is as wide to the left of the axis as to the right.
    assert seen.share == 0.5
    assert seen.covered_by == (("Wall", seen.samples // 2),)


def test_a_keyed_camera_is_read_at_the_frame_of_the_call():
    actor = hand_made_actor()
    camera = add_camera()
    camera.keyframe_insert("location", frame=1)
    camera.location.x = 10.0
    camera.keyframe_insert("location", frame=2)

    first = scripting.frame_box(actor, 1)
    second = scripting.frame_box(actor, 2)

    # On frame 2 the camera is 10 units to the right, so the middle of the head is on the left frame edge.
    assert first is not None and second is not None
    assert (first.left, first.right) == pytest.approx((0.45, 0.55), abs=1e-6)
    assert (second.left, second.right, second.in_frame) == pytest.approx((-0.05, 0.05, 0.5), abs=1e-6)
    assert scripting.visible_share(actor, 2, samples=SAMPLES).share == 0.5


def test_an_actor_with_a_mesh_object_that_is_not_in_the_evaluated_scene_is_refused():
    actor = hand_made_actor()
    add_camera()
    head = actor.objects["Actor head"]
    head.hide_viewport = True
    with pytest.raises(ValueError, match="Actor head.*not in the scene"):
        scripting.visible_share(actor, 1)
    with pytest.raises(ValueError, match="Actor head.*not in the scene"):
        scripting.frame_box(actor, 1)
    head.hide_viewport = False
    layer = bpy.context.view_layer
    assert layer is not None
    layer.layer_collection.children["Actor"].exclude = True
    with pytest.raises(ValueError, match="not in the scene"):
        scripting.visible_share(actor, 1)
    with pytest.raises(ValueError, match="not in the scene"):
        scripting.frame_box(actor, 1, joint="head")


def corners_in_the_picture(camera: bpy.types.Object, obj: bpy.types.Object) -> list[tuple[float, float]]:
    """The corners of a mesh object as fractions of the frame from its left and top edges, from Blender's own
    world_to_camera_view, which counts y from the bottom edge."""
    assert isinstance(obj.data, bpy.types.Mesh)
    places = [world_to_camera_view(the_scene(), camera, obj.matrix_world @ v.co) for v in obj.data.vertices]
    return [(place.x, 1.0 - place.y) for place in places]


def test_frame_box_gives_the_box_of_the_actor_as_fractions_of_the_frame_from_its_left_and_top_edges():
    actor = hand_made_actor()
    add_camera()

    box = scripting.frame_box(actor, 1)

    # The frame is 20 wide and 20 high at the head, which is 2 wide and 2 high in its middle.
    assert box is not None
    assert (box.left, box.top, box.right, box.bottom) == pytest.approx((0.45, 0.45, 0.55, 0.55), abs=1e-6)
    assert box.in_frame == pytest.approx(1.0)
    assert box.in_band is None


def test_frame_box_agrees_with_world_to_camera_view_in_a_portrait_frame():
    actor = hand_made_actor(head_x=(2.0, 3.0), head_z=(-6.0, -4.0), y=3.0)
    body = add_body(actor, (1.0, 4.0), (-9.0, -6.0), y=5.0)
    camera = add_camera(width=270, height=480)
    layer = bpy.context.view_layer
    assert layer is not None
    layer.update()

    whole = scripting.frame_box(actor, 1)
    head = scripting.frame_box(actor, 1, joint="head")

    places = corners_in_the_picture(camera, actor.objects["Actor head"])
    assert head is not None
    assert (head.left, head.top) == pytest.approx((min(u for u, _ in places), min(v for _, v in places)), abs=1e-6)
    assert (head.right, head.bottom) == pytest.approx((max(u for u, _ in places), max(v for _, v in places)), abs=1e-6)
    places += corners_in_the_picture(camera, body)
    assert whole is not None
    assert (whole.left, whole.top) == pytest.approx((min(u for u, _ in places), min(v for _, v in places)), abs=1e-6)
    assert (whole.right, whole.bottom) == pytest.approx(
        (max(u for u, _ in places), max(v for _, v in places)), abs=1e-6
    )


def test_frame_box_gives_the_share_of_the_box_inside_the_frame_and_inside_the_band():
    actor = hand_made_actor(head_x=(-11.0, -9.0), head_z=(-4.0, 0.0))
    add_camera()

    box = scripting.frame_box(actor, 1, band=(0.6, 1.0))

    # The left frame edge is at x = -10, through the middle of the box. The band starts at 0.6 of the height, which
    # is z = -2 at the head, so half of the height of the box is in the band, and a quarter of the box is in the band
    # and in the frame.
    assert box is not None
    assert (box.left, box.top, box.right, box.bottom) == pytest.approx((-0.05, 0.5, 0.05, 0.7), abs=1e-6)
    assert box.in_frame == pytest.approx(0.5, abs=1e-6)
    assert box.in_band == pytest.approx(0.25, abs=1e-6)


def test_an_actor_behind_the_camera_has_no_box_and_no_samples():
    actor = hand_made_actor(y=-20.0)
    add_camera()

    assert scripting.frame_box(actor, 1) is None
    assert scripting.visible_share(actor, 1).samples == 0


def test_a_face_that_reaches_behind_the_camera_is_boxed_from_the_clip_start_on():
    actor = hand_made_actor()
    assert isinstance(actor.objects["Actor head"].data, bpy.types.Mesh)
    # A floor one unit below the view axis, from 10 units behind the camera to the origin.
    floor = actor.objects["Actor head"].data
    for vertex, place in zip(floor.vertices, [(-1, -20, -1), (1, -20, -1), (1, 0, -1), (-1, 0, -1)], strict=True):
        vertex.co = place
    camera = add_camera()
    assert isinstance(camera.data, bpy.types.Camera)
    camera.data.clip_start = 0.125

    box = scripting.frame_box(actor, 1)

    # At the clip start, 0.125 units from the camera, the frame is 0.25 wide and high, and the floor is 2 wide and 1
    # below the axis: 8 frame widths wide, and 4 frame heights below the middle. At the origin it is 0.1 of the frame
    # wide and 0.05 below the middle.
    assert box is not None
    assert (box.left, box.top, box.right, box.bottom) == pytest.approx((-3.5, 0.55, 4.5, 4.5), abs=1e-4)


def cube(name: str, size: float, place=(0.0, 0.0, 0.0), *, open_top: bool = False) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    made = bmesh.new()
    bmesh.ops.create_cube(made, size=size)
    if open_top:
        top: list[bmesh.types.BMVert | bmesh.types.BMEdge | bmesh.types.BMFace] = [
            face for face in made.faces if all(vertex.co.z > 0 for vertex in face.verts)
        ]
        bmesh.ops.delete(made, geom=top, context="FACES")
    made.to_mesh(mesh)
    made.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = place
    the_scene().collection.objects.link(obj)
    return obj


def test_a_closed_mesh_around_the_camera_is_named_with_the_share_1_and_a_mesh_beside_it_is_not():
    add_camera()
    # The room is not centred on the camera, so that no direction meets an edge of it.
    cube("Room", 4.0, (0.25, -10.5, 0.125))
    cube("Hall", 40.0, (0.25, -10.5, 0.125))
    cube("Crate", 2.0)

    # Every direction from the camera meets a wall of the room from behind first.
    assert scripting.camera_enclosures(1) == (scripting.Enclosure("Room", 1.0),)


def test_a_camera_outside_every_mesh_has_no_enclosure():
    add_camera()
    cube("Crate", 2.0)
    rectangle("Wall", (-50.0, 50.0), (-50.0, 50.0), y=5.0)

    assert scripting.camera_enclosures(1) == ()


def test_a_box_with_an_open_top_encloses_the_camera_in_25_of_the_26_directions():
    # The box is 4 wide and high, and the camera is 1 above its floor, so the opening is 3 above the camera and
    # reaches at most 2.5 to a side of it. Of the 26 directions, whose parts are -1, 0 or 1, only straight up leaves
    # through it: a direction that goes up and to a side is 3 to that side at the height of the opening.
    add_camera((0.25, 0.5, -1.0))
    cube("Pit", 4.0, open_top=True)

    assert scripting.camera_enclosures(1) == (scripting.Enclosure("Pit", 25 / 26),)


def test_a_mesh_that_is_hidden_in_renders_does_not_enclose_the_camera():
    add_camera()
    cube("Room", 4.0, (0.25, -10.5, 0.125)).hide_render = True
    cube("Hall", 40.0, (0.25, -10.5, 0.125))

    assert scripting.camera_enclosures(1) == (scripting.Enclosure("Hall", 1.0),)


def painted_player(folder: Path) -> scripting.Player:
    player = scripting.create_player(folder, PAINTED_LOOK, brightness=BRIGHTNESS)
    player.rig.scale = (0.01, 0.01, 0.01)
    appearance_clip.bake_clip_to_rig(player.collection, WALK_CLIP, start=0)
    return player


def nearest_body_depth(player: scripting.Player, camera: bpy.types.Object) -> float:
    """The view depth of the nearest vertex of the posed body, with no paint order modifier."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body = player.parts[0].evaluated_get(depsgraph)
    assert isinstance(body.data, bpy.types.Mesh)
    eye = camera.matrix_world.to_translation()
    forward = camera.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
    return min((body.matrix_world @ vertex.co - eye).dot(forward) for vertex in body.data.vertices)


@pytest.mark.parametrize("paint_order", [False, True])
def test_a_player_far_from_the_world_origin_is_not_refused_for_faces_that_a_ray_cannot_leave(armed_cache, paint_order):
    player = painted_player(armed_cache)
    place = Vector((3000.0, 2000.0, 0.0))
    player.rig.location = place
    if paint_order:
        scripting.paint_in_client_order(player)
    camera = add_camera()

    for turn in range(8):
        angle = turn * math.pi / 4
        camera.location = place + Vector((5.0 * math.sin(angle), -5.0 * math.cos(angle), 1.2))
        camera.rotation_euler = (math.pi / 2, 0.0, angle)
        for frame in (0, 20):
            for joint in ("head", None):
                seen = scripting.visible_share(player, frame, joint=joint)
                # The player is 5 units in front of the camera and under 2 units high, so it is inside the frame.
                assert seen.samples > 0
                assert seen.in_frame == seen.samples


def test_visible_share_follows_the_faces_that_the_paint_order_moved_along_the_view_ray(armed_cache):
    player = painted_player(armed_cache)
    camera = add_camera((0.0, -6.0, 1.2))
    the_scene().frame_set(20)
    # ADR 0039: with D the depth of the nearest vertex of the body and L = min(0.015, 0.5 D / 18) world units, a face
    # of level n moves to a depth of at most D - L (n + 1) + 0.8 L, which is at most D - 0.2 L = D - 0.003 here. The
    # wall is at D - 0.0015: in front of every vertex of the body where it is posed, and behind every face that the
    # paint order moved.
    nearest = nearest_body_depth(player, camera)
    assert 0.5 * nearest / 18 > 0.015
    rectangle("Wall", (-50.0, 50.0), (-50.0, 50.0), y=-6.0 + nearest - 0.0015)

    without = scripting.visible_share(player, 20)
    scripting.paint_in_client_order(player)
    with_paint_order = scripting.visible_share(player, 20)
    bpy.data.objects["Wall"].hide_render = True
    no_wall = scripting.visible_share(player, 20)
    bpy.data.objects["Wall"].hide_render = False
    # ADR 0039: with a reach, no vertex moves more than the reach, so every face stays behind the wall.
    scripting.paint_in_client_order(player, reach=0.0001)
    short_reach = scripting.visible_share(player, 20)

    assert without.samples > 0 and without.in_frame == without.samples
    assert (without.visible, without.share) == (0, 0.0)
    assert without.covered_by == (("Wall", without.samples),)
    assert "Wall" not in dict(with_paint_order.covered_by)
    assert with_paint_order == no_wall
    # Every face of the player is a face of the joint None, so with no wall in front nothing covers a ray.
    assert with_paint_order.share == 1.0
    assert (short_reach.visible, short_reach.share) == (0, 0.0)
