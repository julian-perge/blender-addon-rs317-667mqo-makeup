"""A Geometry Nodes modifier that makes a renderer with a depth test show a player's faces in the client's paint order.

The client paints the faces of a model by render priority and view depth, with no depth test
(docs/research/render-priority.md). EEVEE has only the depth test, so a face that the client paints on top of a nearer
face, or almost on it, is hidden or flickers. The modifier moves every vertex along its view ray, so its place in the
picture stays, to a depth that puts each face in front of every face that the client paints before it (ADR 0039).
"""

from collections.abc import Sequence

import bpy

from ..formats.face_order import PAINT_LEVELS
from . import appearance_collection, appearance_preview

MODIFIER_NAME = "RS Paint Order"
# On each node group of this module: which kind of mesh it serves, BODY_GROUP, PART_GROUP or ATTACHED_GROUP.
GROUP_KEY = "rs_paint_order"
BODY_GROUP, PART_GROUP, ATTACHED_GROUP = "body", "part", "attached"
# On each node group of this module: the body of the player that it serves. Each player has its own groups, because
# they hold its reach.
BODY_KEY = "rs_paint_body"
# The name of the Value node that holds the reach of the player in each of its groups.
REACH_NODE = "Reach"
# Face attributes that the modifier writes: the view depth of the face in world units, larger is farther, whether it
# faces the camera, and its paint level (formats.face_order.paint_levels). The other parts read the first two from the
# body, and the tests read all three.
DEPTH_ATTRIBUTE = "rs_paint_depth"
FRONT_ATTRIBUTE = "rs_paint_front"
LEVEL_ATTRIBUTE = "rs_paint_level"
# The depth that the face moves to, in world units.
TARGET_ATTRIBUTE = "rs_paint_target"
# A point attribute: the view depth of each vertex in world units before it moves, which gives the body's nearest
# point to the other parts.
VERTEX_DEPTH_ATTRIBUTE = "rs_paint_vertex_depth"
# The largest depth step between two paint levels, in world units (ADR 0039).
LEVEL_STEP = 0.015
# A step is at most this share of the nearest depth over the 18 levels, so a close camera keeps the player in front of
# it.
STEP_SHARE = 0.5 / 18
# Inside one level, a face moves to a depth that grows with its true depth over DEPTH_RANGE world units, by at most
# DEPTH_SPREAD of a step, so the nearer face stays nearer (ADR 0039). The range starts DEPTH_OFFSET world units in
# front of the body's nearest vertex, because a face of the weapon, the shield or an attached item can be nearer than
# the body, and it still needs a nearer depth than the faces behind it.
DEPTH_RANGE, DEPTH_SPREAD, DEPTH_OFFSET = 4.0, 0.8, 1.0
# A threshold that every depth passes, for a group of priorities with no front face.
_NO_THRESHOLD = -1.0e30
# A depth that no face has, for a missing nearest face of priority 10.
_NO_DEPTH = 1.0e30
# The reach of a player with no reach, larger than any move.
_NO_REACH = 1.0e30


def paint_in_client_order(
    collection: bpy.types.Collection, attached: Sequence[bpy.types.Object] = (), reach: float | None = None
) -> list[bpy.types.Object]:
    """Give each mesh part of the player and each attached object the paint order modifier after its other
    modifiers, unless it has it, point every such modifier, new or old, at the player's node groups with this reach,
    and return the objects that got a new modifier.

    Every call sets the reach of the player, in world units, which all its parts and attached objects use: a face of
    paint level n moves at most `reach * (n + 1) / 18` towards the camera (ADR 0039). None is no limit. A modifier of an
    earlier call gets the groups of this player, so it uses the reach too.

    It refuses a part built before parts stored their render priority, an attached object that is not a mesh, an
    attached object that is a part of the player, and a reach that is not a number above 0, before any change."""
    if reach is not None and (isinstance(reach, bool) or not reach > 0):
        raise ValueError(f"A reach is above 0 world units, not {reach}")
    parts = appearance_collection.parts(collection)
    for obj in parts:
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        if appearance_preview.PRIORITY_ATTRIBUTE not in mesh.attributes:
            raise ValueError(
                f"{obj.name} was built before players stored the render priority. Update Player rebuilds it"
            )
    for obj in attached:
        if obj.type != "MESH":
            raise ValueError(f"{obj.name} is not a mesh object")
        if obj in parts:
            raise ValueError(f"{obj.name} is a part of {collection.name}, so it gets the modifier as a part")
    body = parts[0]
    added = []
    for obj, kind in (
        [(body, BODY_GROUP)] + [(obj, PART_GROUP) for obj in parts[1:]] + [(obj, ATTACHED_GROUP) for obj in attached]
    ):
        modifier = obj.modifiers.get(MODIFIER_NAME)
        if modifier is None:
            modifier = obj.modifiers.new(MODIFIER_NAME, "NODES")
            added.append(obj)
        assert isinstance(modifier, bpy.types.NodesModifier)
        group = _group(kind, body)
        group.nodes[REACH_NODE].outputs[0].default_value = _NO_REACH if reach is None else reach  # pyrefly: ignore[missing-attribute]
        modifier.node_group = group
    remove_unused_groups()
    return added


def remove_unused_groups() -> None:
    """Remove the node groups of this module that no modifier uses any more, such as those of a removed player.

    An attached object of a removed player keeps its group, whose Object Info node then names no body, so nothing
    on it moves."""
    for group in [g for g in bpy.data.node_groups if GROUP_KEY in g and g.users == 0]:
        bpy.data.node_groups.remove(group)


def _group(kind: str, body: bpy.types.Object) -> bpy.types.NodeTree:
    """The node group of the kind for the player of the body, made when it has none. A group of a file from before
    reaches names no body, so it is not found, and the modifier gets a new group."""
    for group in bpy.data.node_groups:
        if group.get(GROUP_KEY) == kind and group.get(BODY_KEY) == body:
            return group
    group = _build(f"{MODIFIER_NAME} {kind} of {body.name}", kind, None if kind == BODY_GROUP else body)
    group[GROUP_KEY] = kind
    group[BODY_KEY] = body
    return group


def _build(name: str, kind: str, body: bpy.types.Object | None) -> bpy.types.NodeTree:
    """The node tree. Every depth is in world units, so that the body and an object of another scale agree.

    1. The view depth and the front flag of each face, from the face centre and the face normal, and the view depth of
       each vertex are stored before any vertex moves.
    2. The means of the front faces of priorities 1 and 2, 3 and 4, and 6 and 8, the nearest vertex of a face and the
       nearest front face of priority 10 come from the body: from this geometry for the body, and from the body's
       evaluated geometry for another part, which still holds the attributes of step 1. A part also counts its own
       front faces of priority 10. An attached object counts every face as priority 10.
    3. The paint level of each face, as `formats.face_order.paint_levels` gives it, and the depth it moves to.
    4. Split Edges gives each face its own vertices, and each vertex moves along its view ray to the depth of its face,
       or stays when it is nearer already. The view ray of a perspective camera goes through the camera place, and that
       of an orthographic camera is parallel to the view direction, so the vertex keeps its place in the picture. Nothing moves with no active camera, with no front face in the body, or with
       the body's nearest vertex behind the camera.
    """
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    build = _Builder(tree)
    group_in, group_out = build.node("NodeGroupInput"), build.node("NodeGroupOutput")

    camera = build.node("GeometryNodeObjectInfo", transform_space="RELATIVE")
    build.link(build.node("GeometryNodeInputActiveCamera").outputs[0], camera.inputs["Object"])
    camera_place = camera.outputs["Location"]
    has_camera = build.math("GREATER_THAN", build.vector("LENGTH", camera.outputs["Scale"], value=True), 0.0)
    # Camera Info reads the camera data on each frame, so a script can switch the camera between perspective and
    # orthographic.
    camera_data = build.node("GeometryNodeCameraInfo")
    build.link(build.node("GeometryNodeInputActiveCamera").outputs[0], camera_data.inputs["Camera"])
    orthographic = camera_data.outputs["Is Orthographic"]
    forward = build.node("FunctionNodeRotateVector")
    forward.inputs["Vector"].default_value = (0.0, 0.0, -1.0)
    build.link(camera.outputs["Rotation"], forward.inputs["Rotation"])
    own = build.node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
    build.link(build.node("GeometryNodeSelfObject").outputs[0], own.inputs["Object"])
    # World units in one unit of this object. A player is scaled the same on each axis.
    world_scale = build.separate(own.outputs["Scale"])[0]

    position = build.node("GeometryNodeInputPosition").outputs[0]
    from_camera = build.vector("SUBTRACT", position, camera_place).outputs[0]
    depth = build.math(
        "MULTIPLY", build.vector("DOT_PRODUCT", from_camera, forward.outputs[0], value=True), world_scale
    )
    # The ray to a point: from the camera place for a perspective camera, and along the view direction for an
    # orthographic one.
    view_ray = build.switch(orthographic, from_camera, forward.outputs[0], "VECTOR")
    normal = build.node("GeometryNodeInputNormal").outputs[0]
    facing = build.math("LESS_THAN", build.vector("DOT_PRODUCT", normal, view_ray, value=True), 0.0)

    geometry = build.store(group_in.outputs[0], DEPTH_ATTRIBUTE, "FLOAT", depth)
    geometry = build.store(geometry, FRONT_ATTRIBUTE, "BOOLEAN", facing)
    geometry = build.store(geometry, VERTEX_DEPTH_ATTRIBUTE, "FLOAT", depth, domain="POINT")

    face_depth = build.named(DEPTH_ATTRIBUTE, "FLOAT")
    face_front = build.named(FRONT_ATTRIBUTE, "BOOLEAN")
    priority_attribute = build.named(appearance_preview.PRIORITY_ATTRIBUTE, "INT")
    if kind == BODY_GROUP:
        reference = geometry
    else:
        body_info = build.node("GeometryNodeObjectInfo", transform_space="RELATIVE")
        body_info.name = "Body"
        body_info.inputs["Object"].default_value = body
        reference = body_info.outputs["Geometry"]
    own_priority = build.value(10.0) if kind == ATTACHED_GROUP else priority_attribute

    def is_priority(priority_socket, value: int):
        # The third input of Compare, the epsilon, keeps its default of 0.5, so a priority matches its whole number.
        return build.math("COMPARE", priority_socket, float(value))

    def statistic(geometry_socket, selection, value):
        node = build.node("GeometryNodeAttributeStatistic", data_type="FLOAT", domain="FACE")
        build.link(geometry_socket, node.inputs["Geometry"])
        build.link(selection, node.inputs["Selection"])
        build.link(value, node.inputs["Attribute"])
        return node

    def front_of(priority_socket, *values: int):
        chosen = is_priority(priority_socket, values[0])
        for value in values[1:]:
            chosen = build.math("MAXIMUM", chosen, is_priority(priority_socket, value))
        return build.math("MULTIPLY", face_front, chosen)

    thresholds = []
    for pair in ((1, 2), (3, 4), (6, 8)):
        selection = front_of(priority_attribute, *pair)
        found = statistic(reference, selection, face_depth)
        has_any = build.math("GREATER_THAN", _count(build, reference, selection), 0.5)
        thresholds.append(build.switch(has_any, _NO_THRESHOLD, found.outputs["Mean"]))
    # The nearest vertex of a face, so that every face of the body moves in front of all of the body.
    faces_of_vertex = build.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    vertices = build.node("GeometryNodeAttributeStatistic", data_type="FLOAT", domain="POINT")
    build.link(reference, vertices.inputs["Geometry"])
    build.link(build.math("GREATER_THAN", faces_of_vertex, 0.5), vertices.inputs["Selection"])
    build.link(build.named(VERTEX_DEPTH_ATTRIBUTE, "FLOAT"), vertices.inputs["Attribute"])
    nearest = vertices.outputs["Min"]
    front_count = _count(build, reference, face_front)

    def nearest_ten(geometry_socket, priority_socket):
        selection = front_of(priority_socket, 10)
        found = statistic(geometry_socket, selection, face_depth)
        return build.switch(
            build.math("GREATER_THAN", _count(build, geometry_socket, selection), 0.5), _NO_DEPTH, found.outputs["Min"]
        )

    last_ten = nearest_ten(reference, priority_attribute)
    if kind != BODY_GROUP:
        last_ten = build.math("MINIMUM", last_ten, nearest_ten(geometry, own_priority))

    def stage_of(depth_socket):
        return build.switch(
            build.math("GREATER_THAN", depth_socket, thresholds[0]),
            build.switch(
                build.math("GREATER_THAN", depth_socket, thresholds[1]),
                build.switch(build.math("GREATER_THAN", depth_socket, thresholds[2]), 3.0, 2.0),
                1.0,
            ),
            0.0,
        )

    last_ten_stage = build.switch(build.math("LESS_THAN", last_ten, _NO_DEPTH * 0.5), 0.0, stage_of(last_ten))
    is_eleven = is_priority(own_priority, 11)
    stage = build.math("MAXIMUM", stage_of(face_depth), build.math("MULTIPLY", is_eleven, last_ten_stage))
    # The level of a priority 10 face at stages 0 to 3 is 0, 5, 9 and 16 (formats.face_order._STAGE_LEVELS).
    stage_level = build.switch(
        build.math("GREATER_THAN", stage, 2.5),
        build.switch(
            build.math("GREATER_THAN", stage, 1.5), build.switch(build.math("GREATER_THAN", stage, 0.5), 0.0, 5.0), 9.0
        ),
        16.0,
    )
    floating_level = build.math("ADD", stage_level, is_eleven)
    # Priorities 0 to 9 have the levels 2 to 4, 7 and 8, and 11 to 15 (formats.face_order.paint_levels).
    fixed_level = build.math(
        "ADD",
        build.math("ADD", own_priority, 2.0),
        build.math(
            "MULTIPLY",
            build.math(
                "ADD", build.math("GREATER_THAN", own_priority, 2.5), build.math("GREATER_THAN", own_priority, 4.5)
            ),
            2.0,
        ),
    )
    level = build.switch(build.math("GREATER_THAN", own_priority, 9.5), fixed_level, floating_level)
    geometry = build.store(geometry, LEVEL_ATTRIBUTE, "INT", level)

    step = build.math("MINIMUM", LEVEL_STEP, build.math("MULTIPLY", nearest, STEP_SHARE))
    spread = build.clamp(
        build.math("DIVIDE", build.math("ADD", build.math("SUBTRACT", face_depth, nearest), DEPTH_OFFSET), DEPTH_RANGE)
    )
    target = build.math(
        "ADD",
        build.math("SUBTRACT", nearest, build.math("MULTIPLY", step, build.math("ADD", level, 1.0))),
        build.math("MULTIPLY", build.math("MULTIPLY", step, DEPTH_SPREAD), spread),
    )
    geometry = build.store(geometry, TARGET_ATTRIBUTE, "FLOAT", target)

    split = build.node("GeometryNodeSplitEdges")
    build.link(geometry, split.inputs["Mesh"])
    vertex_target = build.named(TARGET_ATTRIBUTE, "FLOAT")
    # A face of level n moves at most reach * (n + 1) / 18, so two faces whose levels differ by k keep the client's
    # order while the farther one is less than reach * k / 18 behind the nearer one (ADR 0039).
    reach_node = build.node("ShaderNodeValue")
    reach_node.name = REACH_NODE
    reach_node.outputs[0].default_value = _NO_REACH
    level_share = build.math("DIVIDE", build.math("ADD", build.named(LEVEL_ATTRIBUTE, "INT"), 1.0), float(PAINT_LEVELS))
    farthest = build.math("SUBTRACT", depth, build.math("MULTIPLY", reach_node.outputs[0], level_share))
    new_depth = build.math("MINIMUM", build.math("MAXIMUM", vertex_target, farthest), depth)
    scale = build.math("DIVIDE", new_depth, build.math("MAXIMUM", depth, 1.0e-6))
    toward_place = build.vector("ADD", camera_place, build.vector_scale(from_camera, scale)).outputs[0]
    shift = build.math("DIVIDE", build.math("SUBTRACT", new_depth, depth), world_scale)
    along_view = build.vector("ADD", position, build.vector_scale(forward.outputs[0], shift)).outputs[0]
    moved = build.switch(orthographic, toward_place, along_view, "VECTOR")
    selection = has_camera
    for condition in (
        build.math("GREATER_THAN", front_count, 0.5),
        build.math("GREATER_THAN", nearest, 0.0),
        build.math("GREATER_THAN", depth, 0.0),
        build.math("GREATER_THAN", faces_of_vertex, 0.5),
    ):
        selection = build.math("MULTIPLY", selection, condition)
    set_position = build.node("GeometryNodeSetPosition")
    build.link(split.outputs["Mesh"], set_position.inputs["Geometry"])
    build.link(build.math("GREATER_THAN", selection, 0.5), set_position.inputs["Selection"])
    build.link(moved, set_position.inputs["Position"])
    build.link(set_position.outputs["Geometry"], group_out.inputs[0])
    return tree


def _count(build: "_Builder", geometry_socket, selection):
    node = build.node("GeometryNodeAttributeStatistic", data_type="FLOAT", domain="FACE")
    build.link(geometry_socket, node.inputs["Geometry"])
    build.link(selection, node.inputs["Selection"])
    node.inputs["Attribute"].default_value = 1.0  # pyrefly: ignore[missing-attribute]
    return node.outputs["Sum"]


class _Builder:
    """Small helpers that add a node to the tree and link its inputs. A number for an input sets its default value."""

    def __init__(self, tree: bpy.types.NodeTree) -> None:
        self.tree = tree

    def node(self, kind: str, **settings):
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        return node

    def link(self, source, target) -> None:
        self.tree.links.new(source, target)

    def _set(self, socket, value) -> None:
        if isinstance(value, (int, float, tuple)):
            socket.default_value = value
        else:
            self.link(value, socket)

    def value(self, number: float):
        node = self.node("ShaderNodeValue")
        node.outputs[0].default_value = number
        return node.outputs[0]

    def math(self, operation: str, a, b=None):
        node = self.node("ShaderNodeMath", operation=operation)
        self._set(node.inputs[0], a)
        if b is not None:
            self._set(node.inputs[1], b)
        return node.outputs[0]

    def clamp(self, a):
        node = self.node("ShaderNodeClamp")
        self._set(node.inputs["Value"], a)
        return node.outputs[0]

    def vector(self, operation: str, a, b=None, value: bool = False):
        node = self.node("ShaderNodeVectorMath", operation=operation)
        self._set(node.inputs[0], a)
        if b is not None:
            self._set(node.inputs[1], b)
        return node.outputs["Value"] if value else node

    def vector_scale(self, a, scale):
        node = self.node("ShaderNodeVectorMath", operation="SCALE")
        self._set(node.inputs[0], a)
        self._set(node.inputs["Scale"], scale)
        return node.outputs[0]

    def separate(self, vector):
        node = self.node("ShaderNodeSeparateXYZ")
        self.link(vector, node.inputs[0])
        return node.outputs

    def switch(self, condition, false, true, input_type: str = "FLOAT"):
        node = self.node("GeometryNodeSwitch", input_type=input_type)
        self.link(condition, node.inputs[0])
        self._set(node.inputs[1], false)
        self._set(node.inputs[2], true)
        return node.outputs[0]

    def named(self, name: str, data_type: str):
        node = self.node("GeometryNodeInputNamedAttribute", data_type=data_type)
        node.inputs["Name"].default_value = name
        return node.outputs["Attribute"]

    def store(self, geometry, name: str, data_type: str, value, domain: str = "FACE"):
        node = self.node("GeometryNodeStoreNamedAttribute", data_type=data_type, domain=domain)
        self.link(geometry, node.inputs["Geometry"])
        node.inputs["Name"].default_value = name
        self.link(value, node.inputs["Value"])
        return node.outputs["Geometry"]
