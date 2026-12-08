# Scripting

This file is the subsystem doc of scripting in the [architecture index](README.md): the one module that a script of another repo calls to build a scene in headless Blender. Its spec is [spec 170](../../spec/170-scripted-use.md). The calls build regions, players, NPCs, items, spot effects, chatheads, clips and travel, and three calls report scene facts: what the camera sees of an actor on one frame ([spec 241](../../spec/241-scene-facts.md)). The other subsystem docs describe what each call builds.

## What it does now

A script runs in headless Blender, puts `src/` of this repo on `sys.path` and imports `rsps_toolkit.blender.scripting`. The add-on does not have to be enabled. Every input is an argument: the cache folder, the brightness and each choice of the scene. No function reads a preference or a property of the panel, and none registers a class.

A function that builds something returns what it made: `Regions`, `Player`, `Npc`, `SpotEffect`, `Chathead`, an item object or an NLA strip. The other functions return what they set up: `attach_to_joint` gives its Child Of constraint, `paint_in_client_order` the objects that it changed, `key_travel` the frame of the last point, and `chat_clip` the id of a sequence. The scene facts return numbers and no verdict: `visible_share` gives a `Visibility`, `frame_box` a `FrameBox` or None, and `camera_enclosures` a tuple of `Enclosure`. The script places, scales and renders the result itself. Everything is in game units, so one tile is 128 Blender units.

The functions call the same lower functions as the operators and the panel. A region import is `region_import.import_region`, a player is built from a plain `Look` with the rules of the panel, and a clip is baked as the Bake Clip button bakes it. The frame rate and the frame range of the scene stay as they are, unless the script asks.

## Where the code is

| File | Role |
| --- | --- |
| `blender/scripting.py` | Holds every function and result type that a script calls. It reads no preference. |
| `blender/scene_facts.py` | Computes the scene facts with rays against the evaluated scene, and defines their result types, which `blender/scripting.py` gives to the script. |

The module leans on modules of the other subsystems, among them `blender/region_import.py`, `blender/region_files.py` and `formats/region.py` (regions), `formats/appearance_look.py`, `blender/appearance_collection.py` and `blender/appearance_paint_order.py` (players), `blender/npc_collection.py`, `formats/chathead.py` and `formats/spot_effect.py` (npcs-and-effects), `blender/appearance_clip.py`, `animation/clip.py` and `formats/travel.py` (animation), and `formats/js5.py` (cache). The calls below show one example of each function.

### Start

```bash
<path to blender> --background --factory-startup --python-exit-code 1 --python <script.py>
```

```python
import sys

sys.dont_write_bytecode = True  # no __pycache__ in the add-on folder
sys.path.insert(0, "<path to this repo>/src")

from pathlib import Path

from rsps_toolkit.blender import scripting
from rsps_toolkit.formats.appearance_look import Look

CACHE = Path("<path to cache>")  # the cache/ folder of the OpenRS2 download of snapshot 430
BRIGHTNESS = 0.6  # the client brightness: 0.6 is the brightest and 0.8 is the client's default
```

An installed extension gives the same module as `bl_ext.<repo>.rsps_toolkit.blender.scripting`.

Everything is in game units: a tile is 128 units wide, and a player is about 200 units tall. Scale the scene with a parent object of your own.

### Regions

```python
regions = scripting.import_region(
    CACHE,
    51,
    49,
    brightness=BRIGHTNESS,
    origin_tile=(3284, 3154),  # the centre of this world tile goes to the Blender origin
    turn=90.0,  # degrees, counterclockwise seen from above
    decoration_clearance=2.0,  # wall decorations move 2 game units off their wall (ADR 0034)
    saved_folder=Path("<folder for saved regions>"),  # append the saved region when its key fits (ADR 0033)
)
point = regions.tile_point(3284, 3157)  # a Vector: the centre of a world tile at its ground height
```

- `scripting.import_regions(CACHE, [(51, 49), (52, 49)], brightness=BRIGHTNESS)` imports several regions side by side, with the same keywords.
- With no `origin_tile`, the south-west corner of the first region is at the origin.
- `regions.collections`, `regions.appended` and `regions.reports` have one entry for each region. A report is None for an appended region.
- The first call with `saved_folder` imports the region and writes `region-<x>_<y>.blend`. A later call appends that file. A file from another add-on version, cache, brightness or clearance is imported again and written again.
- Use `decoration_clearance` for a render with only a depth test, such as EEVEE. Leave it out for the RS Scene export.

### Players

```python
look = Look(
    female=False,
    kits={"torso": 18},  # by body part: head, jaw, torso, arms, hands, legs, feet
    colours=(0, 6, 0, 0, 0),  # hair, torso, legs, feet, skin
    items=(1155, 1117, 1189, 1075, 1059, 1061),  # item ids, put on in this order
)
player = scripting.create_player(CACHE, look, brightness=BRIGHTNESS, location=tuple(point), name="Hero")
player.collection, player.rig, player.parts
```

A look starts from the default look of the body type. An item goes to the slot that `data/item_wear.json` gives it, and it empties the slots that it hides, as the panel's Search does.

### NPCs

```python
cave = scripting.import_region(CACHE, 50, 154, brightness=BRIGHTNESS)
zombie = scripting.create_npc(CACHE, 30, brightness=BRIGHTNESS, location=tuple(cave.tile_point(3243, 9893)))
zombie.collection, zombie.rig, zombie.mesh
scripting.bake_clip(zombie, CACHE, 5565, start=0, repeat_until=90)  # stand 5565 of the Zombie 30
```

- The NPC body is lit with the light of its NPC definition, scaled as the definition says and rigged for the frame map of its stand sequence ([ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md)). The scale is on the rig.
- `name` defaults to the NPC's name, such as `Zombie`.
- A clip on another frame map is refused. The stand and walk sequences of the definition, and the NPC clips of `data/npc_clips.json`, fit the rig.

### Clips

```python
strip = scripting.bake_clip(player.collection, CACHE, 819, start=0, repeat_until=90)  # walk 819, again and again
scripting.bake_clip(player.collection, CACHE, 808, start=90)  # stand 808 from frame 90
```

- `start` can be below 0.
- `repeat_until` is for a clip that plays as a Pose. `action=True` plays a clip as an Action, with its own loop offset.
- A strip holds its last pose until the next strip starts. Two strips cannot overlap.
- The frame rate and the frame range of the scene stay as they are. A clip plays at its game speed at 50 frames in a second. `set_scene_timing=True` sets the rate and the range as the Bake Clip button does.

### Travel

```python
path = [regions.tile_point(3284, 3154 + step) for step in range(4)]
last_frame = scripting.key_travel(player.rig, path, start=0)  # a walk: 30 frames for a tile
scripting.key_travel(player.rig, path[::-1], start=last_frame, run=True)  # a run: 15 frames for a tile
```

The function keys the location of the rig object. It does not turn the player: set `player.rig.rotation_euler.z` yourself.

### Items

```python
waterskin = scripting.import_item(CACHE, 1823, brightness=BRIGHTNESS)  # the inventory model with the item light
scripting.attach_to_joint(waterskin, player.rig, "hand.R", offset=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0))
```

- An item is lit as the client lights it ([ADR 0032](../adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md)), in the `rs_lit` emission material of players.
- `offset` is in game units in the axes of the joint, and `rotation` is an XYZ Euler in radians.
- The joints of a player are `root`, `spine`, `head`, `upper_arm.L`, `forearm.L`, `hand.L`, `thigh.L`, `shin.L`, `foot.L` and the same with `.R`.
- The attached object takes the scale of its joint. A baked clip can scale a joint by a few parts in a thousand, because the bake fits each joint to the client's vertices.
- A textured face shows its texture times the light of the client, and a plain face with a face alpha covers (256 - alpha) / 256 of its pixels. A face that the client never draws is left out ([ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md)). The same holds for the worn items of a player, such as the Fire cape 6570.

```python
vial = scripting.import_item(CACHE, 227, brightness=BRIGHTNESS)  # Vial of water: glass faces with face alpha
```

### Paint order

```python
scripting.paint_in_client_order(player, attached=[waterskin])  # after the player and its attached items exist
```

- A renderer with a depth test, such as EEVEE, then shows the faces of the player in the order that the client paints them: the visor slits of a full helm stop flickering, and an amulet shows over a platebody ([ADR 0039](../adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md)).
- Each mesh part gets a Geometry Nodes modifier, `RS Paint Order`, that reads the active camera of the scene on each frame and moves each vertex along its view ray. The picture of the vertex stays where it was, for a perspective and for an orthographic camera. With no camera nothing moves.
- `attached` takes the items put on a joint with `attach_to_joint`. They are painted as render priority 10, so the hand does not cover them.
- Call it again after a bake whose clip holds an item: the held item gets the modifier. Pass the same `reach` again, because a call with no reach removes the limit.
- The whole player moves to within 0.27 world units in front of its nearest vertex. Inside one paint level, the order holds for faces within 3 world units of that vertex, so scale a player in game units to about 2 world units with a parent.
- The moved player casts the shadows. With a light that casts shadows, turn off shadow casting on the parts: `for part in player.parts: part.visible_shadow = False`.
- In a scene with scenery near the player, such as a tree or a fence that the player walks past, give a reach: `scripting.paint_in_client_order(player, reach=0.3)`. No vertex then moves more than 0.3 world units towards the camera, so scenery in front of a far part of the player stays in front. Faces that overlap by less than one eighteenth of the reach for each paint level between them still paint in the client's order. For a player 1.78 world units tall, 0.3 kept the amulet and the visor slits right, and 0.15 left one thin line on the amulet at three quarters (ADR 0039). Each call sets the reach of the player again. With no reach the player can cover scenery up to 0.27 world units in front of it, or between its near and far parts.
- Duplicate Player and Update rebuild a player without the modifier. Call the function again on the new player.
- NPCs, chatheads and spot effects do not get it yet.

### Scene facts

```python
seen = scripting.visible_share(player, 40)  # the head of the player on frame 40
seen.share, seen.samples, seen.in_frame, seen.visible  # the share is visible / samples
seen.covered_by  # the objects in front with their samples, such as (("Hero Shield", 115), ("Hero", 64))
whole = scripting.visible_share(player, 40, joint=None)  # every face of the player
box = scripting.frame_box(player, 40, band=(0.7, 1.0))  # the band is the lowest 30 % of the frame
box.left, box.top, box.right, box.bottom, box.in_frame, box.in_band
head = scripting.frame_box(player, 40, joint="head")
for enclosure in scripting.camera_enclosures(40):
    enclosure.name, enclosure.share  # a closed mesh around the camera has the share 1.0
```

- The three calls need the camera of the scene and no render, and each sets the scene to its frame ([ADR 0042](../adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md)). They give numbers. The script sets each threshold itself.
- `actor` is a `Player`, an `Npc` or a collection that holds the rig and the mesh objects, such as `bpy.data.collections["Hero"]` in a saved file. An object on a joint (`attach_to_joint`) is not in that collection, so it can cover the actor and is not a part of it.
- `visible_share` sends 24 by 24 rays through the box of the joint's faces in the picture. `samples` counts the rays that meet such a face, `in_frame` those inside the frame, and `visible` those inside the frame with no drawn face of the scene in front. `share` is `visible / samples`, so the part outside the frame counts as not seen. `covered_by` names each object in front, also another part of the same actor, such as a shield.
- The faces of a joint are those whose vertices are all on the joint bone or on a label bone directly under it. The joint of a worn weapon or shield is the hand that holds it.
- The rays meet the evaluated scene, so the faces that `paint_in_client_order` moved are where the renderer draws them. Call the facts after it.
- A face covers when its object is not hidden in renders, when it is not nearer than the clip start of the camera, and when the camera sees its front or its material has no backface culling.
- `frame_box` counts from the left and the top edge of the frame: `left` below 0 is left of the frame, and `bottom` above 1 is below it. `in_frame` is the share of the box area inside the frame, and `in_band` the share inside the frame and inside the band. The box holds covered faces too. It is None when no face is in front of the clip start.
- `camera_enclosures` sends 26 rays from the camera place, along the directions whose x, y and z are each -1, 0 or 1. It names each object whose back face is the first face on a ray, with the share of the rays. A wall with one side that the camera sees from behind gets a small share too.

### Spot effects

```python
smoke = scripting.create_spot_effect(CACHE, 86, brightness=BRIGHTNESS, start=0, joint=(player.rig, "head"))
smoke.start, smoke.end  # shown from frame 0, hidden from smoke.end on
puff = scripting.create_spot_effect(CACHE, 86, brightness=BRIGHTNESS, location=tuple(point), height=100.0)
```

- A spot effect is lit as the client lights it and plays its sequence once from `start` ([ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md)). The server gives the delay of a spot effect in the game, so the script picks `start`.
- At a point, `height` lifts it in game units, as the client lifts it on an actor. On a joint, `offset` is in the axes of the joint, as for `attach_to_joint`.
- The rig holds the scale and the turn of the spot effect. A spot effect with no sequence has no rig and shows on the frame `start` only, as the client ends it on the next tick.

### Chatheads

```python
head = scripting.create_player_chathead(CACHE, look, brightness=BRIGHTNESS, location=(0.0, 0.0, 0.0))
scripting.bake_clip(head, CACHE, scripting.chat_clip("chathap1"), start=0, repeat_until=150)
man = scripting.create_npc_chathead(CACHE, 3078, brightness=BRIGHTNESS, location=(300.0, 0.0, 0.0))
scripting.bake_clip(man, CACHE, scripting.chat_clip("chatneu1"), start=0)
```

- A chathead is lit with the widget light `(64, 768, -50, -10, -50)` of the client, and a chat clip plays with its chat frames ([ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md)).
- A player chathead takes the chathead models of the kits and the head models of the worn items of the look.
- The rig fits the human chat clips (frame map 82). For a goblin, ent or skull head, give `rig_sequence` a chat clip of that head, such as `scripting.chat_clip("chatgoblin1")`.
- `scripting.chat_clip(name)` gives the id of a chat clip by its name in `seq.sym`, such as chathap1 (567), chatneu1 (588), chatshock1, chatlaugh1, chatsad1 and chatang1.
- The script places its own camera: the client turns and zooms a chathead in the dialogue box.

## Rules

1. One tile is 128 game units, and a scene is in game units (`GLOSSARY.md`, Tile).
2. One Blender frame of a baked clip is one client tick, so a clip plays at its game speed at 50 frames in a second (`appearance_clip.CLIP_FPS`). The 20 ms tick is unverified for revision 149 ([open question](../open-questions.md#animation-client-tick-length)).
3. A walk moves one tile in 30 frames, and a run moves one tile in 15 frames. A step to a diagonal tile takes the time of a straight step (`formats/travel.py`, [ADR 0035](../adr/0035-travel-keys-one-tile-in-30-frames.md)). The walk speed is the owner's statement. The run speed and the diagonal step are general knowledge of the game and are not checked in the client: the run speed has an [open question](../open-questions.md#animation-run-speed), and the diagonal step is marked only in ADR 0035.
4. An item is lit as the client lights an inventory model: `64 + ambient`, `768 + contrast` and the direction `-50, -10, -50` (`item_model.item_lighting`, from `iz.p` of the revision 149 client; [ADR 0032](../adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md)).
5. A chathead is lit with the widget light `(64, 768, -50, -10, -50)` (`chathead.WIDGET_LIGHTING`, [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md)). By default the rig is for the frame map of chatneu1 (588), which the human chat clips share: frame map 82 ([ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md)). No client line or second reader in the repo shows the number 82.
6. A spot effect plays its sequence once from `start`. A spot effect with no sequence shows on the frame `start` only, as the client ends it on the next tick (`ap.fb` of the revision 149 client, [ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md)).
7. A scene fact reads the evaluated scene on the frame of the call with rays, and gives numbers with no verdict. A face covers when its object is not hidden in renders, when it is not nearer than the clip start, and when the camera sees its front or its material has no backface culling ([ADR 0042](../adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md)).

## Decisions in force

- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): scripts call one module, and it reads no preference.
- [ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md): an NPC is created and baked only.
- [ADR 0033](../adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md): a saved region carries a key, and a stale file is imported again.
- [ADR 0034](../adr/0034-the-wall-decoration-clearance-moves-objects-along-their-mean-face-normal.md): the wall decoration clearance moves objects along their mean face normal.
- [ADR 0035](../adr/0035-travel-keys-one-tile-in-30-frames.md): travel keys one tile in 30 frames.
- [ADR 0032](../adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md): an item is lit with the item light of the client.
- [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md): textured faces and face alpha show as the client draws them.
- [ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md): a spot effect is an NPC collection that plays its sequence once.
- [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md): a chathead is an NPC collection lit with the widget light.
- [ADR 0039](../adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md): a scripted player paints in the client order by moving each face along its view ray.
- [ADR 0042](../adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md): scene facts cast rays at the evaluated scene and give numbers.

## Known limitations

- **No scenery animation, no texture animation, no level above 0 and no bridges.** A region shows its level 0 as still scenery. Under a bridge the user sees the level 0 ground and not the bridge, and the report of the import names the bridge tiles.
- **No scenery of a neighbour region.** Each region of `import_regions` is imported on its own. Only the placements of a region write its loc shadows, so a terrain corner at the edge of a region is lighter than in the client where a loc of the next region stands next to it.
- **A scene fact reads every drawn face as opaque.** A face with a face alpha, a texture with clear texels or a fade covers what is behind it. An object that is hidden in the viewport is not in the scene that the rays meet, and a collection that is hidden in renders still covers.
- **A visible share is a count of rays.** With 24 rays for each axis it changes in steps of one ray, and a face thinner than the distance between two rays can be missed.
- **A scene fact does not read the clip end of the camera.** A face beyond it still covers and still gives samples.
- **A scene fact refuses an actor that is not in the evaluated scene.** A mesh object of the actor that is hidden in the viewport, or in a collection that is excluded from the view layer, raises a ValueError.
- **Travel does not turn the actor.** `key_travel` keys the location of the rig only, so the script sets `rotation_euler.z` itself.
- **Paint order is for players only.** NPCs, chatheads and spot effects get no `RS Paint Order` modifier, so their faces can flicker in a renderer with a depth test.
- **Duplicate Player and Update drop the paint order.** The script calls `paint_in_client_order` again on the new player.
- **A chathead has no camera of its own.** The client turns and zooms a chathead in the dialogue box. The script places its own camera.
- **`Regions.tile_point` can read the cache after the call.** A region that was appended from a saved file has no terrain loaded, and `tile_point` loads it when it first needs a height of that region. A cache folder that is moved or changed after the call makes that read fail or give other heights.
