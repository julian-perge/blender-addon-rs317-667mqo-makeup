# RSPS Toolkit

Vocabulary for editing RuneScape client models in Blender: reading them from a game cache, painting their game-specific data, and writing them back in the game's binary format.

## Formats and versions

**Revision**:
The build number of a RuneScape client and its cache, such as 317 (RuneScape 2, 2005) or 667 (2011). Old School RuneScape restarted the count at 1 in February 2013.
_Avoid_: version, build

**Model**:
One mesh as the game client stores it: vertices, triangle faces and per-face and per-vertex game data, with no skeleton and no UVs.
_Avoid_: mesh (reserve for the Blender object), object, .dat

**Trusted copy**:
A copy of a model that `formats.model.trusted_copy` makes without the per-element tests of the model check. It still tests the counts. Only the callers that [ADR 0040](docs/adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md) lists make one.
_Avoid_: unchecked copy, fast copy

**Model encoding**:
The binary layout used to store one model. A cache snapshot can contain models using different encodings, so a model encoding is distinct from the client revision.
_Avoid_: cache format, client revision

**Old model format**:
The model encoding used by revision 317 and early Old School, identified by an 18-byte footer of counts and section flags at the end of the file.
_Avoid_: 317 format, OSRS format, decode1

**New model format**:
A family of later model encodings whose footer ends in `FF FF`, used in both RuneScape 2 and OSRS. A shared marker does not establish that different client revisions interpret every field the same way.
_Avoid_: 667 format, versioned format

**Cache**:
The client's packed game data store, holding models, textures, animations and maps as numbered files in numbered indexes.
_Avoid_: dump, archive

**Cache snapshot**:
A particular archived copy of a game's cache. An OpenRS2 snapshot ID identifies the archived copy, while a client revision identifies the game build.
_Avoid_: revision (when referring to the archived copy)

**Pinned snapshot**:
The cache snapshot that the repo names by OpenRS2 snapshot ID, size and SHA-256 in `scripts/pinned_cache.py`: snapshot 430. `scripts/fetch-cache.py` fetches it, and the tests that carry the marker `needs_snapshot_430` read it.
_Avoid_: test cache, real cache

**OpenRS2 snapshot ID**:
The catalog identifier of a cache snapshot in the OpenRS2 Archive. Snapshot 430 contains an OSRS revision 149 cache; the two numbers identify different things.
_Avoid_: client revision, JS5 archive ID

**Texture dump**:
A folder of texture images extracted from a cache, one file per texture ID.
_Avoid_: texture cache, texture pack

## Faces

**Face**:
One triangular surface element of a model. Its stored data can include a face colour, texture reference, alpha, render priority and face skin.
_Avoid_: triangle, polygon, tri

**Face colour**:
A 16-bit packed colour value with 6 bits of hue, 3 bits of saturation and 7 bits of lightness, used to colour untextured faces.
_Avoid_: HSL16, RGB, colour value

**Texture ID**:
The number of a texture in the cache. The old model encoding uses a textured face's colour slot for this ID; newer encodings can store the colour and texture ID separately.
_Avoid_: texture index, material ID

**Flat shading**:
A per-face flag that lights the face with one colour instead of blending across its vertices.
_Avoid_: face type, draw type

**Face render type**:
The byte per face that the client lights a model by. 0 is a smooth face, 1 is a flat face, 3 draws the face in the colour 128, and any other value hides it. A model of the new format stores it, and the client stores 1 or 0 for an old-format face by its flat shading. A face alpha of 254 makes it 3 and 255 makes it 2 for the light (2018 client, `ModelData.java` lines 638, 932 to 938, 1444 to 1476 and 1614 to 1673).
_Avoid_: face type, draw type

**Sentinel**:
A value of a per-face byte that changes how the client draws the face, where the other values give an amount: a face alpha of 254 or 255, and a face render type above 1. `scripts/cache.py model` lists the faces that carry one.
_Avoid_: magic value, special face

**Face alpha**:
A byte of transparency per face, where 0 is opaque and 255 is fully transparent. A plain face covers (256 - alpha) / 256 of its pixels, a plain face of alpha 254 covers none, and the client never draws a face of alpha 255. A textured face ignores it, except that alpha 254 and 255 hide it ([ADR 0036](docs/adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md)).
_Avoid_: opacity, transparency

**Fade group**:
The faces of a player that every baked clip fades alike on every frame, starting from the same face alpha, so one opacity serves them all.
_Avoid_: fade label, alpha group

**Render priority**:
A number from 0 to 11 per face that decides which faces of one model are drawn over which, : the client sorts faces into depth buckets, then draws priorities 0 to 9 in ascending order, so a higher priority paints over a lower one whatever their depth (see docs/research/render-priority.md). A model either carries a priority per face or one priority for all faces.
_Avoid_: RSPRI, priority layer, draw order, z-index

**Paint order**:
The order in which the client paints the faces of one model, with no depth test: by render priority, with priorities 10 and 11 placed by their view depth, and far to near inside one priority (`ej.ae`, docs/research/render-priority.md). `scripting.paint_in_client_order` makes a renderer with a depth test show it ([ADR 0039](docs/adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md)).
_Avoid_: draw order (a synonym of render priority in older notes), sort order

**Paint level**:
The place of a face in the paint order, 0 to 17: priorities 0 to 9 each have one level, and priorities 10 and 11 each have four, one for each place where the client paints them. A face of a higher level shows over a face of a lower level (`formats.face_order.paint_levels`).
_Avoid_: rank, layer

**Stacked faces**:
Two or more textured faces whose corners are at the same three positions, in any order and whichever vertices they name. A material with any such face draws blended and culled.
_Avoid_: overlapping faces, coplanar faces, z-fighting

**Material key**:
The values that decide which material a face gets: face colour, texture ID, face alpha, the shown colour when it differs from the face colour, and whether the mesh has stacked faces with those values. Faces with the same key share one material ([ADR 0024](docs/adr/0024-model-to-object-shares-materials-through-a-dict-that-the-caller-owns.md)).
_Avoid_: material signature, material hash

## Texturing

**Texture triangle**:
Three vertices of the model, named P, M and N, that define the plane and orientation a texture is projected from onto every face that references it.
_Avoid_: PMN triangle, texture coordinates, UV triangle

**PMN**:
The point P (texture origin), M (end of the U axis) and N (end of the V axis) of a texture triangle.
_Avoid_: UV, texture space

**Texture render type**:
The kind of texture record stored in a model: type 0 names a texture triangle, while other types carry additional data. Its effect on the rendered mapping depends on the client; the numeric value alone does not establish a projection shape.
_Avoid_: texture mode, mapping type

**Own-face mapping**:
A texture mapping whose reference points are the face's own three corners, rather than a separately retained texture triangle.
_Avoid_: cylindrical fallback, cube fallback

**Sprite**:
One image of cache index 8, stored as palette indices on a canvas. A sprite group is one group of index 8. It holds one or more sprites, called its frames, which share one palette and one canvas size. The pixels of a texture come from frame 0 of each of its sprite groups.
_Avoid_: bitmap, texture image

## Regions and scenery

**Region**:
A square of 64 by 64 tiles that the cache stores as one unit, named by its x and y numbers. Region `48_50` covers tiles x 3072 to 3135 and y 3200 to 3263. The cache names its groups `m<x>_<y>` (terrain) and `l<x>_<y>` (landscape) in index 5. Its region id is `x * 256 + y`, such as 12338 for `48_50`.
_Avoid_: map square, chunk, area

**Tile**:
One square of the ground, 128 game units wide. The 2018 client's `getTileHeight` splits a position into a tile and an offset by 128 (`class264.java` lines 96 to 108).
_Avoid_: cell

**Bridge tile**:
A tile whose level 1 the client draws at level 0, marked by bit 2 of the tile's level 1 settings (`class24.java` lines 318 to 324). The region import does not handle bridge tiles yet.
_Avoid_: bridge level

**Level**:
One floor of a region, counted from 0 at the ground. The region import reads level 0 only.
_Avoid_: plane, floor

**Terrain**:
The ground of a region: the height of each tile corner, and the underlay and overlay of each tile. It is read from the group `m<x>_<y>`.
_Avoid_: map, landscape

**Underlay**:
The base ground colour of a tile (config group 1, 91 definitions in snapshot 430).
_Avoid_: floor colour

**Overlay**:
A ground type with its own colour or texture and shape, drawn over the underlay of a tile (config group 4, 137 definitions in snapshot 430).
_Avoid_: floor type

**Hidden overlay**:
An overlay with colour 0xFF00FF. The client does not draw the overlay part of a tile that uses it: `class24.java` lines 252 to 253 give that part colour -2, `KeyFocusListener.java` lines 243 to 244 turn -2 into 12345678, and `Region.java` lines 1852, 1879 and 1967 skip faces of that colour. The overlay flag that opcode 5 clears (the client's `isHidden`, RuneLite's `hideUnderlay`) does not decide this.
_Avoid_: `isHidden` overlay

**Loc**:
A fixed thing in the game world, such as a tree, a wall or a door. A loc definition (config group 6, 30,386 in snapshot 430) names its model and can carry recolours and retextures.
_Avoid_: object (reserve for Blender), game object

**Placement**:
One loc put on one tile, with a loc type and a rotation. A placement becomes one Blender object. Placements share one mesh when every input of their loc light is the same: the models, recolours, retextures, rotation, mirror, scale, diagonal turn, ambient, contrast and `nonFlatShading` (ADR 0027), and the seam that the seam normal merge gave them (ADR 0041). A contoured loc on uneven ground has a mesh of its own.
_Avoid_: spawn, instance

**Loc type**:
The number from 0 to 22 of a placement that decides which model of the loc the client uses and where the client puts it. Types 0 to 3 go to the wall slot of the tile, 4 to 8 to the wall decoration slot, 9 to 21 to the object slot, and 22 to the ground decoration slot (`PacketBuffer.java` lines 160 to 503).
_Avoid_: object type, shape

**Contoured loc**:
A loc whose model the client bends to the terrain under each placement, by moving each vertex to the terrain height under it (`contouredGround`, `ObjectComposition.java` lines 600 to 606).
_Avoid_: ground-hugging loc, terrain-following loc

**Impostor**:
A loc that the client shows in place of another loc, picked by the value of a varbit or varp (`ObjectComposition.java` lines 830 to 846). The region import shows the impostor for value 0.
_Avoid_: transform, morph

**Loc shadow**:
The darkness that a placement adds to the terrain light at the tile corners it covers. Walls write 50, and objects write up to 30 (`PacketBuffer.java` lines 252 to 493).
_Avoid_: ambient occlusion, shade

**Loc light**:
The light that the client gives the face corners of a loc model, from the loc's ambient and contrast and the direction `-50, -10, -50` (`ObjectComposition.java` line 585). The region import bakes it into `rs_lit` (ADR 0027).
_Avoid_: scenery shading, loc lighting

**Non-flat-shading loc**:
A loc with `nonFlatShading` (opcode 22). The client does not light its model in `getModel`. It keeps the model until `Region.applyLighting`, which does the seam normal merge and then lights it (`ObjectComposition.java` lines 586 to 590, `Region.java` lines 831 to 872). An animated loc and a loc with impostors is lit at once, whatever its `nonFlatShading` is. RuneLite names the field `mergeNormals`, and other sources name it sharelight.
_Avoid_: sharelight loc, smooth loc, merge-normals loc

**Seam normal merge**:
The step of the client that adds the vertex normals of touching non-flat-shading locs to the vertices that they share, before it lights them, so that the locs show one shade across the seam. It also hides a face whose three vertices are all shared, when the two models share 3 or more vertices (`ModelData.method2660`, `ModelData.java` lines 1733 to 1815). The region import does it on level 0 inside one region ([ADR 0041](docs/adr/0041-the-region-import-merges-the-normals-of-touching-non-flat-shading-locs.md)). The seam of a part is what the merge changed for it: the merged normal of each changed vertex and the hidden faces.
_Avoid_: sharelight merge, normal smoothing, normal welding

**Scene light**:
Light that a Blender renderer bakes into a corner colour attribute of the meshes of one scene, such as the fire light of a night scene. The add-on does not make it. The glTF export draws it when the user names its attribute in place of `rs_lit` (ADR 0028).
_Avoid_: baked light (the client light in `rs_lit` is baked too), Cycles light

**Region origin**:
The world tile whose centre a scripted import puts at the Blender origin, at its ground height, with a turn around it in degrees. Regions of one import stand side by side around it, as in the game ([ADR 0031](docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md)).
_Avoid_: anchor tile, pivot

**Wall decoration clearance**:
The game units that a region import moves each object of a wall decoration (loc types 4 to 8) along the mean of its face normals, so that a renderer with only a depth test draws it in front of its wall. It is 0 unless a script asks ([ADR 0034](docs/adr/0034-the-wall-decoration-clearance-moves-objects-along-their-mean-face-normal.md)).
_Avoid_: z-fight fix, decal offset

**Saved region**:
A .blend that holds one imported region and the key of its import. A scripted import appends it when the key fits, and imports the region again when it does not ([ADR 0033](docs/adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md)).
_Avoid_: region cache (the cache is the game's data store), baked region

**Landscape**:
The group `l<x>_<y>` of a region. It lists the placements of the region and is encrypted with landscape keys.
_Avoid_: scenery file, loc file

**Landscape keys**:
The four XTEA numbers that decrypt one landscape. An OpenRS2 download holds them as `keys/<region id>.txt` next to its `cache/` folder, such as `keys/12338.txt` for `l48_50`. A region with no key is inferred to be empty.
_Avoid_: map keys, region keys

**Scenery**:
The placements of a region as the importer shows them in Blender.
_Avoid_: props, decorations

## Animation labels

**Spot effect**:
A game effect definition (config group 13) that selects a model, an optional animation sequence and display settings, such as scale and recoloring, such as the smoke puff 86. The client lights it with its own ambient and contrast, plays its sequence once on an actor and then removes it ([ADR 0037](docs/adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md)). The client calls it a spotanim or a graphic.
_Avoid_: animation file, keyframes, item animation, spotanim (except for client names)

**Chathead**:
The head that the client shows in a dialogue box: the chathead models of the kits and the head models of the worn items of a player, or the chathead models of an NPC, lit with the widget light ([ADR 0038](docs/adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md)).
_Avoid_: dialogue head, face model, head model (an item's head model is one part of a chathead)

**Widget light**:
The light `(64, 768, -50, -10, -50)` that the client gives a chathead, whatever the ambient and contrast of the NPC (`hy.u` of gamepack 149, [docs/research/chatheads.md](docs/research/chatheads.md)).
_Avoid_: chathead lighting

**Chat clip**:
An animation sequence that a chathead plays, such as chathap1 (567) or chatneu1 (588). For each step the client applies its frame and then its chat frame to the head (`jg.p`). The names come from `seq.sym` of the osrs-dumps repo.
_Avoid_: emote (a player body plays an emote), face animation

**Chat frames**:
The second frame list of a sequence (opcode 12), which the client applies after the frame of the same step, only to a chathead.
_Avoid_: chat frame ids (the client's name), face frames

**Animation sequence**:
An ordered set of game animation frames and their durations, with playback settings.
_Avoid_: spot effect, model animation

**Stance clips**:
The seven animation sequences a player's appearance block names: stand, turn, walk, walk back, walk left, walk right and run. The game server picks them for the worn weapon; the revision 149 client has no defaults.
_Avoid_: render animations, base animation set, BAS

**Weapon clips**:
A weapon's stance clips plus the attack clip for each of its combat style buttons and its block clip, as an open table gives them (`data/weapon_clips.json`).
_Avoid_: stance set, which leaves out the attack and block clips

**NPC clips**:
The animation sequences of an NPC that its NPC definition does not name, such as its attack, flinch and death, as the models mod of the AnotherScape modpack gives them for that NPC id (`data/npc_clips.json`). The Combat row of the NPC panel has one button for each. The clips are unverified for July 2017, except those of the green dragon 260 and the giant spider 2477 ([ADR 0030](docs/adr/0030-npc-clips-come-from-the-anotherscape-models-mod.md)).
_Avoid_: combat animations, extra clips

**Play as**:
How a bake advances a clip's frames. A Pose starts at frame 0 and ignores the loop offset. An Action plays once, or loops by its loop offset. Picking a clip by name sets Pose for a stance clip in the weapon clips table and Action for any other clip. The Stance and Attack buttons set it for their own clips, and the animator can change it after.
_Avoid_: play mode, loop mode

**Interleave list**:
The list of frame map entries that a sequence stores under opcode 3 (`animation/frames.py`). When an action sequence plays over a pose sequence, the client applies the pose's frame to the entries in the action's list, the action's frame to the other entries, and both frames to every pivot entry (`Model.java` lines 709 to 734 of the 2018 client, `jg.w` in revision 149, spec 140). An action sequence with no list replaces the whole pose. The glTF export does not write it yet (ADR 0028).
_Avoid_: mask, blend list

**Frame map**:
In legacy game animation, a set of transform types and the skin labels each transform affects.
_Avoid_: bone hierarchy, armature

**Vertex skin**:
An integer label per vertex naming the body part or animation group that vertex belongs to. Animation frames move, rotate and scale all vertices sharing a label together.
_Avoid_: VSKIN, weight, vertex group, bone

**Face skin**:
An integer label per face naming the group whose alpha an animation can change together. In the 2018 client, animation transform type 5 changes the alpha of the listed face skins (`Model.java` line 869), and no transform that changes colour was found ([Model format references](docs/research/model-formats.md)).
_Avoid_: TSKIN, RSTSKIN, triangle skin

**Body-part label**:
A conventional vertex skin value for a part of the player body, such as 8 for torso or 28 for gloves, which worn equipment must match to animate with the player.
_Avoid_: preset weight, weight value

**Joint**:
A bone of a rig that the user animates. It comes from a rotate transform of a frame map with its pivot, and moves the vertices of the vertex skin labels under it rigidly. A player has 15 joints with names such as `spine` or `hand`, from frame map 0 (`data/player_joints.json`). An NPC on another frame map gets one joint for each set of labels that a rotate transform moves, from the earliest such transform, with a generic name such as `joint_22.L` ([ADR 0025](docs/adr/0025-an-npc-is-created-and-baked-only.md)).
_Avoid_: bone (the rig also has hidden label bones), control

**NPC**:
A character of the game that is not a player, such as a gnome or a cow. An NPC definition (config group 9) names its models, recolours, retextures and scale, and its stand, walk and turn sequences. In Blender an NPC is its own kind of collection, made by Create NPC by id, by `scripting.create_npc` or by Make rig on a model with vertex skins, and then only baked, not updated ([ADR 0025](docs/adr/0025-an-npc-is-created-and-baked-only.md)).
_Avoid_: monster, mob

**Your motion**:
The NLA track of a rig that holds the user's own keys on the joints, layered over the baked clips on the "RS clips" track.
_Avoid_: user track, custom animation

**Contact sheet**:
One image of one player on several frames of a motion, with one column per frame and one row per view. Each row has one camera for all its frames, so a change between two cells is a pose change.
_Avoid_: storyboard, sprite sheet, thumbnail grid

**Export preset**:
A named mapping, per kind of equipment, from body-part labels to the render priorities and face skins that faces carrying those labels receive on export.
_Avoid_: model type, template

**Identity kit**:
A body part model set from the game cache (config group 3) that a player wears as skin, hair, torso, arms, hands, legs or feet. A kit has a body part category, one or more models and optional recolours. Equipment stores a kit as `kit id + 256`.
_Avoid_: body kit, appearance model

**Equipment slot**:
One of the twelve entries of a player's equipment array. A value of 0 is empty, 256 to 511 is an identity kit, and 512 or more is a worn item.
_Avoid_: kit slot

**Body palette**:
The client's tables mapping a player's five colour choices to the colours that replace each kit colour. Revision 149 has its own tables.
_Avoid_: skin colours, preset

**Worn model**:
The model files an item shows on a player's body, up to three per body type, separate from its inventory model. Several items can share one worn model.
_Avoid_: equip model, wear model

**Inventory model**:
The model that the client shows for an item on the ground and in its icon, named by opcode 1 of the item definition. The client scales it by the item's resize, recolours and retextures it, and lights it with the item light (`iz.p` of gamepack 149, [docs/research/item-light.md](docs/research/item-light.md)).
_Avoid_: ground model, prop model, drop model (an export preset uses that word)

**Item light**:
The light that the client gives the face corners of an inventory model, from the item's ambient plus 64, its contrast plus 768 and the direction `-50, -10, -50` ([ADR 0032](docs/adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md)).
_Avoid_: item shading, icon light

**Look**:
What a script names to get a player: the body type, the identity kits by body part, the five colour choices and the worn items by item id. The add-on turns it into the twelve equipment values with the rules of the panel ([ADR 0031](docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md)).
_Avoid_: outfit, loadout, appearance (the panel's word for its own state)

**Travel**:
The keys on the location of a rig object that move an actor from tile to tile, at 30 frames for one tile for a walk and 15 for a run. A clip does not move the place of an actor ([ADR 0035](docs/adr/0035-travel-keys-one-tile-in-30-frames.md)).
_Avoid_: root motion, path

**Scripted use**:
A Python script that builds a scene through `rsps_toolkit.blender.scripting`, with the add-on not enabled and every input as an argument ([ADR 0031](docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md)).
_Avoid_: headless mode, API mode

**Actor**:
A player or an NPC in a scene: one collection with a rig and its mesh objects. Travel moves an actor, and a scene fact measures one.
_Avoid_: character (the game's word for both), person

**Scene fact**:
A number that a script reads from the open scene for one frame, with no render: the visible share of a joint of an actor, the frame box of an actor, or an enclosure of the camera. A scene fact is never a verdict ([ADR 0042](docs/adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md)).
_Avoid_: lint, check, verdict (the calling repo decides what fails)

**Visible share**:
The share of the faces of a joint, or of a whole actor, that the camera sees on one frame: the rays inside the frame with no drawn face in front, over the rays that meet the faces ([ADR 0042](docs/adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md)).
_Avoid_: visibility score, occlusion

**Frame box**:
The box of the faces of an actor in the frame of the camera, as fractions of the frame width from its left edge and of the frame height from its top edge.
_Avoid_: bounding box (which is in space), screen rectangle

**Enclosure**:
A mesh object with the share of 26 fixed directions from the camera place whose first face is a back face of it. A closed mesh around the camera has the share 1.
_Avoid_: inside test, containment

**Recolour**:
A pair of face colours, one to find and one to show in its place, that an item or identity kit applies to its models. The model file keeps the colour that is found.
_Avoid_: colour swap, tint
