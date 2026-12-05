# NPCs and effects

This file is the subsystem doc of npcs-and-effects in the [architecture index](README.md): NPCs, their rigs and clips, chatheads and spot effects. The scripted calls `create_npc`, `create_spot_effect`, `create_player_chathead`, `create_npc_chathead` and `chat_clip` are in [Scripted use](scripting.md).

## What it does now

An NPC collection is a collection with one lit mesh, one rig and a record in `rs_npc`. The record is JSON: the NPC id or null, the name, the frame map of the rig and the sequences that the NPC definition names. An NPC collection is created and baked. It has no Update, it does not tie to a panel, and to change it the user deletes it and creates it again. It has an edit fingerprint, as a player has, and a bake refuses an edited NPC.

There are three kinds of NPC collection:

- **An NPC.** Create NPC (NPC panel) or `scripting.create_npc` reads the NPC definition from config group 9 of the cache, joins its models, applies its recolours and retextures, lights the model with the NPC light and rigs it for the frame map of its stand sequence. The rig object holds the scale of the NPC. Make Rig builds the same kind of collection from the active mesh object, which needs vertex skins, for the frame map of a typed sequence. It uses the model that model export would write, at a scale of 1, and the active object stays as it is.
- **A chathead.** `scripting.create_player_chathead` and `create_npc_chathead` build the head that a dialogue box shows, lit with the widget light, rigged for the frame map of chatneu1 (588) unless the script names another sequence. The bake poses a chathead with the chat frames of the clip too.
- **A spot effect.** `scripting.create_spot_effect` reads config group 13, lights the model with the spot effect light, rigs it for the frame map of its sequence, bakes the sequence once and keys the mesh hidden after the last tick. The rig holds the scale and the turn. A spot effect with no sequence is one mesh object in a plain collection, with no rig, shown on one frame.

Create NPC and Make Rig put the rig 32 units to the right of every player and NPC mesh in the file. The scripted calls put it where the script says. The NPC panel shows, for the active NPC collection, a Stance button for each sequence of its record, a Combat button for each NPC clip of its NPC id, and a sequence id field. A Stance button bakes as a Pose. A Combat button and the field bake as an Action. Chatheads and spot effects have no operator and no panel row of their own: the NPC panel shows their bake rows as for any NPC collection.

## Where the code is

| File | Role |
| --- | --- |
| `formats/npc_definition.py` | Decodes an NPC definition and gives the NPC model, the NPC light and the NPC scale. |
| `formats/npc_clips.py` | Loads `data/npc_clips.json` and orders the Combat buttons. |
| `formats/spot_effect.py` | Decodes a spot effect and gives its model, its light and its scale. |
| `formats/chathead.py` | Builds the chathead model of a player and of an NPC, and holds the widget light. |
| `blender/npc_collection.py` | Builds an NPC collection (`build`), reads the frame map of a sequence, and holds Create NPC, Make Rig and the scene properties of the panel. |
| `blender/npc_panel.py` | Draws the NPC panel and holds Bake NPC Clip. |

NPC collections lean on modules of other subsystems, among them: `blender/scripting.py` (`scripting`), the mesh, rig, binding and fingerprint code of `blender/appearance_preview.py` and `blender/appearance_collection.py` and the join of `formats/appearance.py` (`players`), `light` of `formats/lighting.py` ([models](models.md)), `recolour_model` of `formats/region_loc.py` ([regions](regions.md)), `evaluated_model` of `blender/export_model.py` ([export](export.md)), and `formats/appearance_rig.py`, `animation/clip.py` and `bake_npc_clip` of `blender/appearance_clip.py` (`animation`).

## Rules

The NPC rules name the 2018 Old School client of [Model format references](../research/model-formats.md), "Reference sources", and revision 149 `ip.v` where the docstring gives it. The other client sources are bytecode offsets of gamepack 149 in the research file named.

1. The NPC decoder reads every opcode of `NPCComposition.readNext` (`NPCComposition.java` lines 251 to 368). Opcode 17 sets the walk, walk back, walk left and walk right sequences. Opcode 60 holds the chathead models. A sequence is an unsigned short, and 65535 stays 65535 (`decode_npc`; [chatheads.md](../research/chatheads.md), "`ip.r` opcode 60 is the head model list").
2. The NPC model joins the models of opcode 1 in order, or uses a single model as it is, then applies the recolours and then the retextures (`npc_model`; `NPCComposition.java` lines 395 to 419, `ip.v` offsets 202 to 292, 333 to 404 and 592 to 646).
3. The NPC light is `(ambient + 64, contrast * 5 + 850, -30, -50, -30)`, with ambient and contrast as signed bytes (`npc_lighting`; `NPCComposition.java` line 421, `ip.v` offsets 418 to 442, `ip.r` offsets 896 to 906). Make Rig has no definition and lights with ambient and contrast 0, `(64, 850, -30, -50, -30)`, which the owner chose in issue 95 (`MADE_RIG_LIGHTING`).
4. The client scales the posed model by `widthScale / 128` in x and z and `heightScale / 128` in height. The code puts this scale on the rig object, so the clip poses the vertices first (`npc_scale`, `build`; `NPCComposition.java` lines 436 to 437, `ip.v` offsets 712 to 738, [13-npc-rigs.md](../research/13-npc-rigs.md), "How the client builds an NPC model").
5. A rig on frame map 0 gets the 15 joints of the player table. On any other frame map a rotate transform is a joint named `joint_<transform>` when it moves a label of the model and the nearest earlier pivot transform has a label of the model. Of the transforms that move the same labels, only the earliest is a joint (`frame_map_joint_specs`; [ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md)).
6. The chathead of a player takes, for each slot in order, the chathead models of its kit or the first and second head models of its item, each joined and recoloured and retextured. The parts are joined, then the five colour choices recolour them as for the body. Nothing is moved by the item offset (`player_head_model`; chatheads.md, "`hu.s` builds the player head", "`it.s` builds the kit head" and "`iz.o` builds the item head").
7. The chathead of an NPC joins its chathead models and applies the recolours and retextures of the NPC, with no scale (`npc_head_model`; chatheads.md, "`ip.e` builds the NPC head").
8. A chathead is lit with the widget light `(64, 768, -50, -10, -50)`, whatever the ambient and contrast of the NPC (`WIDGET_LIGHTING`; chatheads.md, "`hy.u` is `Widget.getModel`").
9. A chat clip applies, for each step, its frame and then its chat frame to the same model. A chat frame with the file id 65535 is skipped (`pose_vertices` of `animation/clip.py`; chatheads.md, "`jg.p` applies the sequence to a widget model").
10. A spot effect decodes its ambient and contrast as unsigned bytes with no factor (`decode_spot_effect`; [spot-effects.md](../research/spot-effects.md), "`ii.r(LBuffer;II)V` is the decoder").
11. A spot effect model is its model recoloured and then retextured, lit with `(64 + ambient, 850 + contrast, -30, -50, -30)`. Then the client animates it, scales it by `(resizeX, resizeY, resizeX) / 128` and turns it by `rotation / 90` quarter turns (`spot_effect_model`, `spot_effect_lighting`, `spot_effect_scale`; `ii.v` offsets 39 to 255 and 299 to 510, spot-effects.md, "`ii.v(IB)Lej;` is `Spotanim.getModel(frame)`").
12. A spot effect shows each frame for its frame length and stops after the last frame, with no loop. With no sequence, it ends on the tick after it starts. On an actor the client lifts it by its height (`create_spot_effect`; `ap.fb` and `be.n`, spot-effects.md, "`ap.fb(ca, int, int)` advances the frame" and "How the actor draws the spotanim").
13. An NPC clip of `data/npc_clips.json` is kept when the mod marks it `cache_same_rig_verified`, the NPC id has the same name in snapshot 430 with case ignored, and its first frame uses the frame map of the stand sequence. These are rules of the table, not of the client ([ADR 0030](../adr/0030-npc-clips-come-from-the-anotherscape-models-mod.md), [160-npc-clips.md](../research/160-npc-clips.md)).

## Decisions in force

- [ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md): an NPC is its own kind of collection, created and baked only, with joints from its own frame map. ADR 0015 holds for players only.
- [ADR 0030](../adr/0030-npc-clips-come-from-the-anotherscape-models-mod.md): NPC clips come from the AnotherScape models mod, for the NPC ids that it lists. It adds the Combat row to the buttons of ADR 0025.
- [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md): textured faces and face alpha show as the client draws them. NPC collections use the mesh of players, so this holds for them.
- [ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md): a spot effect is an NPC collection that plays its sequence once, with the scale and the turn on the rig.
- [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md): a chathead is an NPC collection lit with the widget light and posed with chat frames.
- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): scripts reach NPCs, chatheads and spot effects only through `blender/scripting.py`.

## Known limitations

- **No Update NPC.** To change an NPC, the user deletes it and creates it again. The joints of a frame map other than 0 have generic names.
- **Models with no vertex skins.** An NPC, a chathead or a spot effect with a sequence whose model has no vertex skins is refused, although the client draws it. [13-npc-rigs.md](../research/13-npc-rigs.md) counts 1,491 of 33,790 model references of NPCs with no vertex skins.
- **An NPC with no stand sequence** is refused by Create NPC, because it has no frame map.
- **Impostors and unknown opcodes.** The decoder skips the impostors of opcodes 106 and 118, so an NPC shows its own models. It refuses an opcode that it does not know, where the client reads on.
- **Bake distance.** The scale on the rig is a float scale, and the client divides with integers. On the five test NPCs the bone bake is up to 5.71 game units from the client, on the ent walk ([13-npc-rigs.md](../research/13-npc-rigs.md), "Bone bake").
- **NPC clips are unverified for July 2017.** An NPC id that the mod does not list has no Combat row, and an NPC from Make Rig, a chathead or a spot effect has none either. See [npcs-and-effects-npc-clips-2017](../open-questions.md#npcs-and-effects-npc-clips-2017).
- **No paint order.** NPC collections get no paint order modifier, so EEVEE shows them with a depth test ([ADR 0039](../adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md), "Limits").
- **Spot effects.** The client joins a spot effect into the model of its actor. Here it is a collection of its own, and the script gives its start frame, because the server sends the delay. A spot effect on a joint follows the joint, which the client does not do.
- **Chatheads.** The widget camera that turns and zooms the head is not built.
