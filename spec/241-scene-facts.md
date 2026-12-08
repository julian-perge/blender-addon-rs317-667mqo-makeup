Source: [issue 241](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/241) (scene facts). Refs [ADR 0031](../docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md), [ADR 0039](../docs/adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md) and [ADR 0042](../docs/adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md).

# Spec: Scene facts, V1

Status: approved by the package prompt of the calling repo. The run was unattended, so the choices of the Spec stage are guesses, listed on the issue.

Commands, structure and code style are in [AGENTS.md](../AGENTS.md) and [CODING_STANDARDS.md](../CODING_STANDARDS.md). The issue is one task with acceptance criteria, so it went straight to Build.

## Objective

A script of another repo learns, for one frame of the open scene and with no render, how much of an actor the camera sees, where the actor is in the frame, and whether the camera is inside a mesh. The calling repo turns these numbers into a check of a shot before it renders. The functions give numbers and no verdict: each threshold belongs to the calling repo.

## Public seams

In `blender/scripting.py`:

- `visible_share(actor, frame, *, joint="head", samples=24) -> Visibility`
- `frame_box(actor, frame, *, joint=None, band=None) -> FrameBox | None`
- `camera_enclosures(frame) -> tuple[Enclosure, ...]`

`actor` is a `Player`, an `Npc` or a collection that holds one rig and mesh objects. The code is in `blender/scene_facts.py`.

## Behaviour

1. Each function sets the scene to `frame` and reads the evaluated scene, so a clip, travel, a keyed camera and the paint order modifier (ADR 0039) count.
2. The faces of a joint are the faces whose vertices all have their heaviest vertex group on the joint bone or on a label bone directly under it. `joint=None` takes every face of the mesh objects of the actor.
3. `visible_share` lays `samples` by `samples` rays over the box of the joint's faces in the picture. `samples` counts the rays that meet such a face. `in_frame` counts those inside the frame. `visible` counts those inside the frame whose first drawn face of the scene is a face of the joint, or is not nearer than the joint's face. `share` is `visible / samples`, and 0 with no sample. `covered_by` gives, for each object that covers a sample, its name and the number of samples, most first.
4. A face is drawn when its object is not hidden in renders, when it is at or behind the clip start of the camera, and when the camera sees its front or its material has no backface culling. A face of the joint that is not drawn gives no sample.
5. `frame_box` gives `left`, `top`, `right` and `bottom` of the box of the faces, as fractions of the frame width from its left edge and of the frame height from its top edge. A value below 0 or above 1 is outside the frame. `in_frame` is the share of the box area inside the frame. `band` is a pair of fractions of the frame height from the top, and `in_band` is the share of the box area inside the frame and between them. With no band it is None. The part of a face nearer than the clip start is cut off first. With no face in front of the clip start the result is None.
6. `camera_enclosures` casts 26 rays from the camera place: the directions whose x, y and z are each -1, 0 or 1, without the zero vector. For each mesh object whose back face is the first face of an object not hidden in renders on at least one ray, it gives the name and the share of the 26 rays, largest first.
7. A perspective and an orthographic camera both work.

## Refusals

Before any change: a scene with no camera, a joint that the rig lacks (the message lists the joints), an actor with no rig or two rigs when a joint is named, fewer than 1 sample, and a band that ends above its start. A ray that passes 256 faces that are not drawn is refused too, because its answer would be a guess. After the scene is set to the frame: an actor with a mesh object that is not in the evaluated scene (hidden in the viewport, or in a collection that is excluded from the view layer), because its data would be read with no animation.

## Out of scope

Face alpha, textures with transparent texels and fade materials: such a face covers as an opaque face. Covering objects hidden in the viewport, and collections hidden in renders. The clip end of the camera. The depth of field. A verdict or a threshold.

## Tests

In `tests/blender/test_scene_facts.py`, on scenes built by hand whose answers follow from their geometry: a wall that ends on the view axis, the frame edge through the head, a part of the same actor, a hidden object, back faces with and without backface culling, the clip start, an orthographic camera, a keyed frame, the box against `world_to_camera_view`, the band, a face that reaches behind the camera, a closed room, a box with an open top. One test builds a player of the fixture cache with the paint order and puts a wall between the posed depth of the body and the depth that ADR 0039 moves every face to.
