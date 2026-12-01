Source: [issue 196](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/196) (a scripted player paints its faces in the client's order). Refs [issue 10](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/10).

# Spec: The client's paint order for a scripted player, V1

Status: approved

Commands, structure and code style are in [AGENTS.md](../AGENTS.md) and [CODING_STANDARDS.md](../CODING_STANDARDS.md). Terms follow [GLOSSARY.md](../GLOSSARY.md). The rule is in [docs/research/render-priority.md](../docs/research/render-priority.md), and the decision in [ADR 0039](../docs/adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md). Scripted use follows [ADR 0031](../docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md).

The issue is one task with acceptance criteria, so it went straight to Build.

## Objective

A script that renders a player in EEVEE gets the faces that the client paints on top: the visor slits of a full helm stay put, an amulet shows over a platebody, and priorities 10 and 11 go where the client puts them for the camera of each frame.

## Public seams

- `formats.face_order.paint_levels(priorities, depths, front) -> list[int]`: the paint level, 0 to 17, of each face of one model, from steps 4 to 7 of the research note. It refuses a priority outside 0 to 11 and inputs of other lengths.
- `scripting.paint_in_client_order(player, *, attached=()) -> list[Object]`: the objects that got the modifier.
- The face attribute `rs_priority` on every mesh of `appearance_preview.build_mesh`.
- The face attribute `rs_paint_level` on the evaluated meshes, which the tests read.

## Behaviour

1. Each mesh part gets one Geometry Nodes modifier, `RS Paint Order`, after its Armature modifier. The node tree is the one of ADR 0039.
2. Each vertex moves along its view ray to the depth of its face, or stays when it is nearer already. Each face of the body becomes flat to the view, and a face of a higher level is nearer than every face of a lower level.
3. `attached` objects get the modifier of a part with every face at priority 10.
4. A second call adds nothing twice and gives the modifier to parts made since.
5. With no camera nothing moves.

## Refusals

Before any change: a part with no `rs_priority`, an attached object that is not a mesh, and an attached object that is a part of the player.

## Tests

- `tests/unit/test_face_order.py`: each threshold, a depth equal to the mean, an empty group, back faces left out of the means, 11 after 10, a refused priority.
- `tests/blender/test_scripting.py`: a fixture player with sword and shield and a baked walk, a perspective camera at three places, at rig scale 1 and 0.01, and an orthographic camera at two of them: the levels equal the reference, the place of each vertex in the picture stays, the corners of a face of the body have one depth, a higher level is nearer, and no vertex is farther. Also `is_edited` and a later bake, a second call, no camera, a camera inside the player, a body with no front face, a saved and opened file, the node groups after a removal, an attached item, the refusals, the stored priority, and with the snapshot 430 cache a held item of a later bake.

## Not here

NPCs, chatheads, spot effects, regions and the Solid-mode preview (issue 10).
