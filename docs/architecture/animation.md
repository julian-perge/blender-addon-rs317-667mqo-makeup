# Animation

This file is the subsystem doc of animation in the [architecture index](README.md). The subsystem reads the frames, frame maps and animation sequences of the cache, poses a model through them in the integer arithmetic of the client, and bakes the result onto a player, an NPC, a chathead or a spot effect in Blender. It also rigs a model from its vertex skin labels, keys travel, renders the contact sheet, and plays the version 1 animation bundle.

## What it does now

- **Read.** `animation/frames.py` decodes the frame map, frame and sequence files of revision 149, and gives the frame schedule of a sequence. `animation/clip.py` reads one sequence from the cache (`CacheClip`) or from a clip folder (`FolderClip`), and poses vertices that carry vertex skin labels at each of its frames.
- **Pose.** `animation/poses.py` applies the transforms of a frame to vertices (`evaluate_frame`). `blender/appearance_pose.py` reads the worn model back from the mesh objects of a player and poses it. For an action with held items it poses the held variant instead, which `blender/appearance_held.py` assembles and shows.
- **Bake.** `blender/appearance_clip.py` holds the three bakes. `bake_clip` writes one shape key for each frame (`blender/appearance_shape_keys.py`). `bake_clip_to_rig` and `bake_npc_clip` write an action of bone keys (`blender/appearance_bone_action.py`) and put it as a strip on the NLA track "RS clips". `blender/appearance_fades.py` turns the alpha transforms of a clip into fade groups. `bake_recorded` bakes a recorded clip again for Update and Duplicate Player.
- **Rig.** `formats/appearance_rig.py` derives one label bone for each skin label and the joints of the frame map. `animation/label_fit.py` fits the bone keys to the posed vertices.
- **Choose a clip.** The panel searches the player clips of the cache by RuneLite name (`blender/appearance_clip_cache.py`), or takes the clip that the weapon clips table gives the worn weapon.
- **Travel and review.** `formats/travel.py` gives the frames of travel, and `scripting.key_travel` keys them. `blender/appearance_contact_sheet.py` renders the contact sheet.
- **Bundle.** `animation/bundle.py` loads a version 1 animation bundle, `animation/poses.py` compiles its recipe, and `blender/animation.py` and `blender/import_animation.py` build its playback copies ([animation workflow](../animation-workflow.md)).

## Where the code is

| Module | What it holds |
| --- | --- |
| `animation/__init__.py` | The docstring of the folder only. |
| `animation/bundle.py` | `load_bundle`, which checks a whole version 1 bundle and its SHA-256 sums, and the types `Frame`, `FrameMap`, `Sequence` and `Recipe`. |
| `animation/clip.py` | `CacheClip`, `FolderClip`, `pose_vertices` and the clip names of `data/animation_names.json`. |
| `animation/frames.py` | `decode_frame_map`, `decode_frame`, `decode_sequence` and `frame_schedule`. |
| `animation/label_fit.py` | `fit_label` and `fit_frame`: one rotation, uniform scale and translation for each label. |
| `animation/poses.py` | `compile_asset`, `evaluate_frame`, `sample_pose` and `texture_offset`. |
| `blender/animation.py` | `create_playback` of a bundle, and `assert_static_exportable`, which refuses presentation copies and players. |
| `blender/appearance_bone_action.py` | `write`, which keys the joint and label bones, and the fade curves of earlier strips. |
| `blender/appearance_clip.py` | `bake_clip`, `bake_clip_to_rig`, `bake_npc_clip`, `bake_recorded`, `CLIP_FPS` and the clip operators. |
| `blender/appearance_clip_cache.py` | A player clip of the cache by its sequence id, and whether it holds items. |
| `blender/appearance_contact_sheet.py` | The operator `rsps.contact_sheet`. |
| `blender/appearance_fades.py` | `fade_groups`, `apply_fades` and the fade materials. |
| `blender/appearance_held.py` | The held variant, its objects and label bones, and the visibility keys of the hand objects. |
| `blender/appearance_pose.py` | `pose_player` and `pose_model`. |
| `blender/appearance_shape_keys.py` | `write` and `clear` of the clip shape keys. |
| `blender/import_animation.py` | The operators and the sidebar panel of a bundle. |
| `formats/appearance_rig.py` | `derive_rig`, `derive_joints` and `frame_map_joint_specs`. |
| `formats/travel.py` | `travel_frames` and the frames for each tile. |
| `blender/scripting.py`, among them | `bake_clip` and `key_travel` for scripts ([scripted use](scripting.md)). |
| `blender/npc_collection.py`, among them | The NPC record that holds the frame map that `bake_npc_clip` checks. |

## Rules

1. The sequence decoder reads the opcodes 1 to 13 as `jg.r` of gamepack 149 does, and refuses any other opcode. The client would read the operands of such an opcode as the next opcodes. Defaults are those of the constructor of `jg`: loop offset -1, forced priority 5 and max loops 99. A sequence with no opcode 9 or 10 gets 2 when it has an interleave list and 0 when not (`jg.v`). Source: `animation/frames.py`, lines 4 to 25 and 143 to 193.
2. Before each transform that is not a pivot, `decode_frame` inserts the nearest earlier pivot that the frame skipped, with zero offsets. A missing value of a scale is 128. Source: the docstring of `decode_frame`, which says "as the client does" and names no client class, so the class is unverified.
3. Frame 0 shows one tick longer than its duration. A pose sequence returns to frame 0 after its last frame and ignores its loop offset. An action sequence steps back by its loop offset and stops after max loops passes, or when the step leaves the frame list. Source: `ap.fb` of gamepack 149, offsets in the docstring of `_frames_per_tick`. A run of the unchanged client in `tests/fixtures/SequenceReference.java` checks both.
4. A frame applies its transforms in order: 0 sets the pivot to the mean of the current vertices of its labels plus the offset, 1 translates, 2 rotates about the pivot in the order z, x, y with the sine table of the client, 3 scales about the pivot by value / 128, and 5 adds 8 times the value to the face alpha and clamps it to 0 to 255. All values wrap as Java `int`, and division truncates toward zero. Any other type is refused. Source: `ej.g` of gamepack 149, [revision 149 animation](../research/osrs-149-animation.md), sections 1 and 2, checked against `evaluate_frame` in `animation/poses.py`.
5. The client poses the lit model and does not light it again, so a baked clip keeps the rest light. Source: [revision 149 animation](../research/osrs-149-animation.md), section 4, "Lighting stays at rest".
6. A clip poses the merged worn model as one, so a vertex that two parts share moves once. An action that sets held items poses the held variant that `hu.l` builds, and shows its held items in place of the worn weapon and shield while the strip plays. A pose never changes the hands. Source: the docstrings of `blender/appearance_pose.py` and `blender/appearance_held.py`.
7. A chathead takes the chat frame of each step after its frame. A chat frame with the file id 65535 is skipped. Source: `jg.p`, [chatheads](../research/chatheads.md), "`jg.p` applies the sequence to a widget model"; `pose_vertices` in `animation/clip.py`.
8. One Blender frame is one client tick, and a bake sets the scene to 50 fps (`CLIP_FPS`). Rest is on Blender frame 0, and frame 1 is the tick that the sequence starts on. Source: the 20 ms clock of revision 1; unverified for revision 149 ([open question](../open-questions.md#animation-client-tick-length)).
9. The shape-key bake gives each frame one constant key, equal to the posed vertices of the client. It refuses Edit Mode, a rig with an action or NLA strips, a shape key that no bake made, and an edited player. Source: `bake_clip` in `blender/appearance_clip.py`.
10. The bone bake keys each joint with the least-squares similarity of the labels it owns (Horn's closed form), and each label bone with what its joint leaves. The strip holds its last pose (Hold Forward). An empty track "Your motion" sits above "RS clips", and the rig blends with Combine. The bake refuses Edit Mode, a rig built before joints, a mesh with shape keys, an edited player and a strip that overlaps another. Source: `bake_clip_to_rig` and `animation/label_fit.py`; the distances in [revision 149 animation](../research/osrs-149-animation.md), "Bone rig clip".
11. A rig has one label bone for each skin label, at the centroid of its vertices, 8 game units long (the owner, issue 20). Frame map 0 takes its 15 joints from `data/player_joints.json`. Another frame map takes one joint for each set of labels that a rotate transform moves, from the earliest such transform with a pivot on the model (issue 91). A joint's parent moves the smallest set of labels that holds its own, and a pivot at game x above 0 gives the suffix `.L`. Source: `formats/appearance_rig.py`; `Model.java` lines 676 to 810 and `Frame.java` lines 69 to 80 of the 2018 client, as its docstring cites them.
12. Faces of one face skin label and one rest alpha fade alike. Groups with the same alpha on every frame of every clip on the rig join into one fade group, whose material covers (256 - alpha) / 256. Source: the docstring of `blender/appearance_fades.py`; `ep.g` and `ep.m` in [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md).
13. An NPC bake refuses a clip with a frame on another frame map than the record of the NPC, and poses the model with the sequence alone. Source: `NPCComposition.getModel` lines 426 to 434 of the 2018 client, [NPC rigs](../research/13-npc-rigs.md).
14. A clip repeats until a frame only when it plays as a Pose. Update and Duplicate Player bake each recorded clip again at its start frame, and leave the rate and range of the scene as they are (plan 14, decision 4). Source: `bake_recorded` and `recorded_clips`.
15. Search Clips sets Play As to Pose for a stance clip of the weapon clips table, and Action for any other clip (issue 21, decision 1). A Stance button sets Pose and an Attack button sets Action. Source: `RSPS_OT_pick_clip` and `button_clip`; [ADR 0014](../adr/0014-weapon-clips-come-from-alter-then-the-plugin.md).
16. Travel takes 30 frames for a tile at a walk and 15 at a run. The longer of the x and y distances counts, height takes no time, and the whole distance to a point is rounded. Source: the owner in issue 170 for the walk; the run and the diagonal are general knowledge of the game, unverified in the client ([ADR 0035](../adr/0035-travel-keys-one-tile-in-30-frames.md); the run speed has an [open question](../open-questions.md#animation-run-speed)).
17. A bundle plays the integer arithmetic of the pinned revision 1 client, and moves a texture by whole rows of its sampling size in each 20 ms tick. A model export refuses its playback copies. Source: [animation bundle contract](../research/game-animation-source-contract.md), "Timing and geometry evaluation" and "Texture evaluation"; `assert_static_exportable`.

## Decisions in force

- [ADR 0014](../adr/0014-weapon-clips-come-from-alter-then-the-plugin.md): the Stance and Attack buttons take their clips from Alter's table, then the plugin.
- [ADR 0015](../adr/0015-a-player-collection-is-its-source-of-truth.md): the edit fingerprint makes the bakes refuse an edited player.
- [ADR 0018](../adr/0018-a-claude-made-motion-is-tested-before-toolkit-code.md): a hand-made motion was tested before toolkit code. ADR 0019 settles what the test turned into.
- [ADR 0019](../adr/0019-the-contact-sheet-is-an-operator-and-the-pose-solver-is-a-reference-script.md): the contact sheet is an operator, and the pose solver is a reference script. ADR 0020 amends it.
- [ADR 0020](../adr/0020-the-contact-sheet-operator-is-hidden-from-the-operator-search.md): the contact sheet operator is `INTERNAL`. It replaces one sentence of ADR 0019.
- [ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md): an NPC is baked and not updated, and gets the joints of its own frame map.
- [ADR 0028](../adr/0028-the-gltf-export-draws-a-named-colour-attribute.md): the glTF export writes no interleave list yet.
- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): `scripting.bake_clip` takes the cache folder from the script.
- [ADR 0035](../adr/0035-travel-keys-one-tile-in-30-frames.md): travel keys one tile in 30 frames.
- [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md): a plain face covers (256 - alpha) / 256 at rest, and a face that the client never draws is not in the mesh, so no clip shows it.
- [ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md) and [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md): a spot effect plays its sequence once, and a chathead bake applies the chat frames.

## Known limitations

- The tick length of revision 149 is unverified, so the 50 fps of a bake can be wrong ([animation-client-tick-length](../open-questions.md#animation-client-tick-length)).
- The run speed is unverified ([animation-run-speed](../open-questions.md#animation-run-speed)). The actor does not turn toward its direction, and travel does not read the terrain.
- No bake plays an action over a pose. The decoder reads the interleave list, and only the priority default uses it. No entry in `docs/open-questions.md` covers this.
- The bone bake is up to 2.02 game units from the client on the recorded player clips, and up to 5.71 on the NPC clips measured ([NPC rigs](../research/13-npc-rigs.md), "Bone bake"). A bone has one uniform scale, so it cannot follow the scale transforms that scale one or two axes in the clips of the ent and the walk of the green dragon; that is the larger cause. The rest is the integer truncation of the client: an affine fit of each label is still up to 3.14 away. The owner chose to keep the similarity fit (issue 93). A player clip on another frame map is untested.
- A player has one clip method. A shape-key bake holds one clip, and the bone bake refuses a mesh with its keys.
- When a bone bake fails after its strip is in place, the fades and the visibility keys are not undone (issue 13, decisions 1 and 3).
- The repo cannot make a new bundle, and a bundle recipe supports no equipment override ([animation workflow](../animation-workflow.md), "The bundle").
- The text file that would feed a hand-made motion to the bakes (step 2 of issue 12) does not exist ([ADR 0018](../adr/0018-a-claude-made-motion-is-tested-before-toolkit-code.md); [hand-made motion](../../.agents/skills/hand-made-motion/SKILL.md)).
- The contact sheet tests run on the installed Blender only, and Blender 5.2 is not checked ([ADR 0019](../adr/0019-the-contact-sheet-is-an-operator-and-the-pose-solver-is-a-reference-script.md)).
- Other subsystem docs that touch this one: [models](models.md), [cache](cache.md), [players](players.md) and [npcs-and-effects](npcs-and-effects.md).
