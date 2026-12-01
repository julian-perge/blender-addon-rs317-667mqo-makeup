# A scripted player paints in the client's order by moving each face along its view ray

The client paints the faces of a model by render priority and view depth, with no depth test ([render-priority.md](../research/render-priority.md)). EEVEE has only the depth test. In a short of the calling repo, the owner found three faults on a player in rune armour: the visor slits of the Rune full helm 1163 (priority 7, almost on the helm faces of priority 6) changed from frame to frame, the Amulet of strength 1725 (priorities 5 and 6) was hidden inside the Rune platebody 1127 (priority 3), and the body showed odd overlaps ([issue 196](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/196), the first task of issue 10). The exact-stack rule of `face_order.visible_faces` does not touch these faces. A prototype on a saved shot fixed all three, and the slits stayed stable over 12 frames of a walk.

## Decision

- **`scripting.paint_in_client_order(player, *, attached=())` gives each mesh part of a player one Geometry Nodes modifier after its Armature modifier.** It is not on by default, and the panel does not use it. The stored meshes do not change, so `is_edited` stays false and a later bake works.
- **Each player mesh stores the render priority of each polygon in the face attribute `rs_priority`,** where `appearance_preview.build_mesh` builds it, so the held items of a later bake have it too. A player built before this is refused with a request to rebuild it.
- **The modifier gives each face its paint level, 0 to 17,** as `formats.face_order.paint_levels` gives it from steps 4 to 7 of the research note. It reads the active camera of the scene on each frame. Priorities 10 and 11 move by the means of the front faces of priorities 1 and 2, 3 and 4, and 6 and 8, and a priority 11 face waits for the stage of the nearest front face of priority 10.
- **Each vertex moves along its view ray, which keeps its place in the picture, to a depth that makes its face flat to the view.** With D the depth of the nearest vertex of the body's faces and L = min(0.015, 0.5 D / 18) world units, a face of level n moves to the depth `D - L (n + 1) + 0.8 L clamp((d - D + 1) / 4, 0, 1)`, where d is its own depth. The 1 in that formula lets a face of the weapon, the shield or an attached item that is up to 1 world unit nearer than the body still get a nearer depth than the faces behind it. So a higher level is always nearer than a lower one, inside a level the nearer face stays nearer, and the player sits within 0.27 world units in front of its nearest vertex. A vertex never moves away from the camera. Split Edges gives each face its own vertices first. Depths are in world units, so a player under a scaled parent gets the same result.
- **The view ray follows the camera type on each frame,** read with a Camera Info node. For a perspective camera it goes through the camera place, and a vertex scales towards that place. For an orthographic camera it is parallel to the view direction, a vertex moves along that direction, and a face faces the camera when its normal points against the view direction. The contact sheet and the hand-made motion runbook use orthographic cameras.
- **The body computes the means and the nearest depths from its own faces. The weapon, the shield and the held items read them from the body**, through an Object Info node, from attributes that the body stores before its vertices move. A part also counts its own front faces of priority 10.
- **`attached` objects, such as an item put on a joint with `attach_to_joint`, get the modifier of a part with every face at priority 10.** Without it, the hand, which moves towards the camera, covers the item.
- **With no camera, nothing moves.** Nothing moves either when the body has no front face or its nearest vertex is behind the camera.
- **A second call adds no second modifier.** It gives the modifier to parts made since, such as the held items of a later bake.
- **Removing a player removes the node groups that no modifier uses any more.** An attached object keeps its group, which then names no body, so nothing on it moves.

The view-ray move, the constants and the four properties that they keep come from the prototype and the design in issue 196. The nearest vertex in place of the nearest front-face centre is a guess of the Build stage: with the centre, a large face near the camera had vertices nearer than the target and stayed bent.

## Limits

- **Shadows come from the moved player.** The modifier changes the geometry that every render pass sees, so with a light that casts shadows, the shadow is cast by the flattened player, not by the true one. Turn off shadow casting on the player's parts (`visible_shadow`) in that case.
- **The player covers scenery near it.** The player moves up to 0.27 world units towards the camera from its nearest vertex. Scenery that stands in that space in front of the player, or between its near and far parts (such as a fence post between the shield and the body), is now covered by the player.
- **Duplicate Player and Update rebuild the player without the modifier.** A script calls `paint_in_client_order` again on the rebuilt player.

- **The body does not see the weapon and the shield.** A part that reads a part that reads it is a dependency cycle in Blender. So the 10 before 11 rule of a shield face counts the body and the shield, not the weapon. The means are not changed by this for a weapon or shield of priorities 10 and 11 only, which the measured rune items are.
- **Inside one level, every face more than 3 world units behind the nearest vertex moves to one depth,** so two such faces of one level can still fight. A player in game units is about 200 world units tall, so a script that wants the order inside a level scales the player to about 2 world units with a parent. The levels themselves stay apart at any scale.
- **A vertex of another part that is nearer than the body stays where it is,** so that face is not flat and keeps its true depth against the others.
- **NPCs, chatheads, spot effects and regions do not get the modifier.** An NPC body has the same need, and issue 10 keeps it, with the Solid-mode preview.
- **The modifier is not what the client does with the model.** An export of the evaluated mesh, such as a glTF export with modifiers applied, writes moved vertices.

## Rejected options

- **An offset along the face normal by priority** (option A of the research note). It does not place priorities 10 and 11 by view depth, and it cannot put a face that lies behind another face of a lower priority in front of it, as the amulet inside the platebody needs.
- **Modifier inputs for the body object and the kind of part.** Blender 5.3 refuses `modifier[identifier] = value` and moves the inputs to `modifier.properties`. One node group for the bodies and two for the other parts of each player, with the body named in an Object Info node, need nothing that changed in 5.3.
