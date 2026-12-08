# Scene facts cast rays at the evaluated scene and give numbers, not verdicts

A script of another repo builds a shot with `blender/scripting.py` and renders it. In one short of the calling repo, 16 of the 21 shots that its review failed had one cause: something hid the player, or the frame cut the player. Each was found only in rendered frames. The calling repo asked for facts that a script can read from the built scene before any render ([issue 241](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/241)).

## Decision

- **Three functions of `blender/scripting.py` report scene facts for one frame of the open scene:** `visible_share`, `frame_box` and `camera_enclosures` ([spec 241](../../spec/241-scene-facts.md)). The code is in `blender/scene_facts.py`.
- **A fact is a number, never a verdict.** No function has a threshold or says that a shot fails. The calling repo owns each threshold, because what is acceptable is a choice of its review.
- **A ray sees the joint when its first drawn face is a face of the joint,** told by the object and the polygon index that `Scene.ray_cast` gives, or when that first face is not nearer than the joint's face.
- **The facts come from rays against the evaluated scene, with no render.** `Scene.ray_cast` meets the meshes after their modifiers, so a player with the paint order ([ADR 0039](0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md)) is measured where the depth test of the renderer finds it. A ray costs no GPU. In the prototype of the Spec stage, five facts of one player on one frame of a scene with a region took about 1 second together (9 frames in 9.7 s and in 12.5 s).
- **Each call names its frame and sets the scene to it.** A fact of "the current frame" would depend on what ran before.
- **A face is drawn when its object is not hidden in renders, when it is not nearer than the clip start of the camera, and when the camera sees its front or its material has no backface culling.** A ray goes on through a face that is not drawn.
- **The faces of a joint are the faces whose vertices are all on the joint bone or on a label bone directly under it.** The head of a player is the joint `head`. `joint=None` is the whole actor.
- **`visible_share` counts a sample outside the frame as not seen.** The share is the part of the joint that reaches the picture, so one number covers "something is in front" and "the frame cuts it". The counts `samples`, `in_frame` and `visible` keep the two apart, and `covered_by` names the objects in front.
- **`frame_box` counts from the left and the top edge of the frame,** as an image does, so a band of rows such as a subtitle band is a pair of fractions from the top.
- **`camera_enclosures` gives a share of 26 fixed directions, not "inside" or "outside".** The models of the game are not closed meshes, so a parity test has no answer for them. The share of directions whose first face is a back face is 1 for a closed mesh and lower for an open one.

The owner asked for the three facts and for numbers with no verdict in the package prompt of the calling repo. The function names, the arguments, the result fields, the 24 samples for each axis, the 26 directions and the rule for the faces of a joint are guesses of the Spec stage of an unattended run.

## Limits

- **Every drawn face is opaque to a ray.** A face with a face alpha, a texture with clear texels or a fade covers what is behind it.
- **The rays meet the scene of the viewport.** An object that is hidden in the viewport is not met. A collection that is hidden in renders is still met, because only the flag of the object is read.
- **A share is a count of rays.** A face thinner than the distance between two rays can be missed.
- **A face that is not of the joint covers only when it is nearer by more than a margin.** The margin is the largest of 0.00001 units, one part in 100000 of the distance, and 8 steps of a single float at the largest coordinate of the ray. The tree of the joint's faces holds world coordinates and `Scene.ray_cast` works in the space of each object, so the two depths differ by the rounding of single floats. Inside the margin the answer is "visible", also for a face of the same object that is not of the joint: at 30000 units from the origin the margin is about 0.03 units. Beyond about 15800 units from the origin in a scene with no scale, the margin is larger than the paint level step of ADR 0039 (0.015), so a shield one paint level in front of the head no longer covers it.
- **A ray steps past a face that is not drawn.** The step is the largest of 0.0001 units, one part in 100000 of the distance, and 8 steps of a single float at the largest coordinate of the hit. It doubles while `Scene.ray_cast` gives the same face again, which it does far from the world origin. A drawn face that lies inside the step is passed with the face that is not drawn.
- **Far from the world origin a share carries the noise of single floats.** At (3000, 2000) with a scale of 0.01, a body that ends on the view axis gave 312 of 576 visible rays where the geometry gives 288.
- **The clip end of the camera is not read.** A face beyond the clip end still covers and still gives samples.
- **An actor must be in the evaluated scene.** A mesh object of the actor that is hidden in the viewport, or whose collection is excluded from the view layer, is refused: its data would be read with no animation and no modifier, and the answer would be of another frame.
- **An object on a joint is not a part of the actor.** It is not in the collection, so it can cover the actor and it is not in the box.

## Rejected options

- **A render of an id pass.** It needs the GPU and a second set of materials, and the calling repo wants the facts before any render.
- **A depth buffer of its own in Python.** A region has too many faces for a rasteriser in Python, and Blender already holds a tree of each mesh for its rays.
- **Only the distances to tell the faces of the joint.** The first build compared the distance of the first face of the scene with the distance of the joint's face in a tree of world coordinates. Far from the world origin, or under a rig with a scale of 0.01, the rounding of single floats made a head cover itself (the review of pull request 242: 16 of 448 rays at 30000 units from the origin). So a ray is also visible when the object and the polygon index of its first face are those of a face of the joint.
- **A verdict with a default threshold.** The calling repo sets one threshold for all its shots and must be able to change it without a release of this add-on.
