# Export

This file is the subsystem doc of export in the [architecture index](README.md): the model export from a Blender mesh, what it refuses, the glTF export and its page, and what a round trip keeps. The model formats, the model check and `object_to_model` belong to the subsystem models (`docs/architecture/models.md`).

## What it does now

There are two exports. The model export writes the selected meshes as model files. The glTF export writes the selected meshes and rigs as one `.glb` file for a web page.

**The model export** is the operator `export.rsps_model`. The Model Exporter and Model Importer panel of `blender/ui.py` shows its three buttons in Object Mode, and the files go to the output folder of the scene. For each selected mesh, `model_files` copies the Edit Mode edits to the mesh, evaluates the modifiers, splits each face with more than 3 corners into triangles, applies the world matrix and calls `object_to_model`. A mirroring matrix reverses the corner order of each face. `formats.encode` then writes the model in the model encoding that the mesh stores. The model check runs when `object_to_model` constructs the model and again in `encode`.

The export preset decides what the file holds:

- `PRESERVE_SOURCE` writes the model as it was imported, with every texture record. It writes no drop model.
- `DEFAULT` gives every face render priority 1 and no face skins. With auto-detect, `detect_model_type` reads the vertex skin labels, and a detected kind of equipment replaces `DEFAULT` by its preset.
- `CUSTOM_PRIORITY` writes the painted render priorities and face skins.
- A name of `presets.PRESETS` gives each face the render priority and the face skin of its tables (`apply_preset`). No button passes a name: it comes from auto-detect or from a call of the operator.

Every preset but `PRESERVE_SOURCE` deletes the texture triangles that no face uses, on an old-format mesh. When the kind of equipment is in `DROP_PARAMS`, the export also writes `<name>_drop.dat`: the model with the drop transform, and with no face skins and no vertex skins.

The export writes all files or none. It first prepares every file, and it stops with one error that names each object that failed and each file name that two objects share. Before it writes, it warns of edited UVs that the texture triangles do not hold, of moved texture triangles, of set-aside faces that it left out, and of faces that it could not split cleanly.

**The glTF export** is the operator File > Export > RS Scene (.glb). It exports copies and leaves the scene, the selection, the mode and the frame as they were. A mesh copy keeps only the named colour attribute (default `rs_lit`) and the listed extra attributes. Its materials are new, unlit and double-sided, and they draw the colour attribute. Each face that uses the vertices of an earlier face gets vertices of its own. A rig copy gets one NLA track for each action of the rig, with a copy of the action that has no custom properties. Blender's stock glTF exporter then writes the file with fixed settings: binary, extras on, Draco off, one clip for each action, `STEP` as the fallback interpolation, and each clip from 0 seconds.

The page is the profile page of another repo. It draws `COLOR_0` with no lights of its own, so the light is the light that Blender baked: the client light in `rs_lit`, or a scene light that the user names.

**A round trip** is an import and a `PRESERVE_SOURCE` export. It keeps every field of the model: the exported file must decode to a model equal to the model of the source file. `scripts/round-trip-cache.py` runs it for every model of a revision 149 cache and reports each model that differs. The bytes can differ.

## Where the code is

| File | Role |
| --- | --- |
| `blender/export_model.py` | Holds the model export operator, `prepare_exports`, `model_files`, `evaluated_model`, the triangle split and `DROP_PARAMS`. |
| `presets.py` | Holds the export preset tables, `apply_preset`, `detect_model_type` and the body-part label table `BODY_PARTS`. |
| `blender/export_gltf.py` | Holds the RS Scene (.glb) operator, the copies, the unlit materials, the tracks of the rig copies and the call of the stock exporter. |
| `formats/attribute_list.py` | Parses the attribute fields of the glTF export and reports names that one file cannot hold. |
| `formats/repeated_faces.py` | Finds the faces that use the same vertices as an earlier face. |

Export leans on modules of other subsystems:

| File | What export uses |
| --- | --- |
| `blender/mesh.py` (models) | `object_to_model`, which also puts the set-aside faces back with `restore_faces`, and `matching_set_aside_faces`. |
| `blender/model_source.py` (models) | `assert_preservable` and `assert_source_exportable`, the two tests of `PRESERVE_SOURCE`. |
| `blender/texture_triangles.py` (models) | `prune`, `unfitted_faces` and `moved_triangles`. |
| `blender/face_materials.py` (models) | `material_values`, which reads the game values of a material. |
| `formats/__init__.py` (models) | `encode`. |
| `blender/animation.py` (animation) | `assert_static_exportable`, which refuses presentations and players. |
| `blender/appearance_preview.py` (players) | The names of the face attributes `rs_face`, `rs_face_colour` and `rs_face_alpha`. |
| `blender/ui.py` (package) | The Model Exporter and Model Importer panel with the three export buttons. |
| `blender/rs_layers.py` (models) | The texture triangle property, and the read and the write of the set-aside faces. |
| `blender/preferences.py` (package) | `folder_in_setting`. |

## Rules

Most rules of the model export are rules of the original exporter, which ADR 0007 pins, and not rules of the client. Each rule names its function and then its source.

1. A preset gives a face the render priority of the first rule that holds the vertex skin label of its first vertex, or 1. It gives the face skin from the labels of its three vertices (`presets.apply_preset`; the tables of the original exporter, held by the reference files of `tests/fixtures/presets/`, [ADR 0007](../adr/0007-export-presets-stay-the-original-exporters.md)). The tables are rules of thumb. On 865 Old School worn models they give the render priority of the game for 9% to 89% of the faces, by kind (the same ADR).
2. A drop model is the worn model turned about the mean of its vertices and then moved, by kind of equipment (`_drop_matrix`, `DROP_PARAMS`; the original exporter, as the comment of `DROP_PARAMS` says. The code names no file or line).
3. A preset leaves the face skins out when every face skin is 0, and a mesh with no painted render priorities gets 1 on every face (`_with_preset`, `mesh.DEFAULT_PRIORITY`; the original exporter, as the comments say).
4. The old model format cannot mark a face as textured without a texture triangle, so `encode` gives such a face a texture triangle of its own corners. The client ignores such a texture triangle (`formats.model.own_corner_triangles`; `ModelData.java` 1032 of the 2018 client).
5. A vertex is at most 16,383 game units after, and 16,384 before, the vertex before it on each axis, because the file stores the difference in a two-byte smart value (`formats.model.check`; [ADR 0004](../adr/0004-a-model-checks-only-what-the-old-format-can-hold.md)). A scenery model that the region import moved is tested here and not at import ([ADR 0040](../adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md)).
6. A plain face with a face alpha above 0 is drawn at the opacity `(256 - alpha) / 256`, and the file has `alphaMode` `BLEND` (`export_gltf._draw_unlit`; the rule of `face_materials._show_alpha`, from the blend of the 317 rasteriser, `OPPOFIOL.java` 1429 to 1476 in [Model format references](../research/model-formats.md)).
7. A textured face has no face alpha in the file, because the client's rasteriser blends by the face alpha only when it draws a face with no texture (`rasterGouraudLine` and `rasterFlatLine`). A face alpha of 254 or 255 still hides a textured face, through the light ([ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md)) (`export_gltf._source_key`; its docstring names `region_scenery.show_loc_light`, which cites `Graphics3D.java` 794 to 859 and 1348 to 1372 of the 2018 client).
8. A texture is read one texel for each pixel. A texture with a texel that is not opaque is written as `alphaMode` `MASK`, so the page leaves out the texels that the client does not draw (`export_gltf._draw_textured`; `face_materials.texture_image`, which cites `Graphics3D.java` 2182 to 2190). This holds for an image that `texture_image` makes. For a PNG of the texture folder it is an open question ([open question](../open-questions.md#models-texture-png-transparency)).
9. A clip does not blend between frames, because the client shows one frame on each tick (`write_glb`; "Row 6: Stepped playback" in [the glTF note](../research/82-gltf-export.md)). That note marks as an inference that no other path of the client blends two frames.
10. The stock exporter validates each mesh that it exports, and the validation removes a face that uses the vertices of another face (`formats.repeated_faces`, `_separate_repeated_faces`; "Row 7: Face order" in the glTF note, `io_scene_gltf2/blender/exp/nodes.py` 307).
11. The stock exporter writes a material as `KHR_materials_unlit` with the colour attribute as `COLOR_0` when a Color Attribute node feeds the Material Output (`_draw_unlit`; [ADR 0026](../adr/0026-the-gltf-page-draws-the-baked-client-light.md), which marks as an inference that `COLOR_0` holds `rs_lit`).
12. The client draws a face from its front only, and the page draws both sides (`_new_material`; `ZKARKDQW.java` 4455 of the 317 client, as [ADR 0029](../adr/0029-the-gltf-page-draws-both-sides-of-each-face.md) cites it). Here the export does not follow the client, by a decision of the owner.

## Decisions in force

- [ADR 0001](../adr/0001-preserve-model-encodings-with-standalone-python.md): the export keeps the model encoding and every decoded field, and it refuses an edit that could invalidate them. Equal bytes are not required.
- [ADR 0004](../adr/0004-a-model-checks-only-what-the-old-format-can-hold.md): `encode` runs the model check again. ADR 0040 amends it for copies, and not for the export.
- [ADR 0005](../adr/0005-faces-that-repeat-a-vertex-stay-out-of-the-mesh.md): the export puts the set-aside faces back, and leaves out with a warning those whose vertices moved.
- [ADR 0006](../adr/0006-export-writes-the-game-values-stored-at-import.md): the export reads only the game values that a material stores, and a material with none stops it.
- [ADR 0007](../adr/0007-export-presets-stay-the-original-exporters.md): the presets and the drop models stay those of the original exporter.
- [ADR 0008](../adr/0008-texture-triangles-are-what-export-writes.md): the export writes the texture triangles, ignores UV edits and warns of them.
- [ADR 0009](../adr/0009-export-warns-about-moved-texture-triangles.md): the export warns of moved texture triangles and still writes the file.
- [ADR 0010](../adr/0010-export-writes-the-whole-selection-or-nothing.md): the export includes the Edit Mode edits, and it writes the whole selection or nothing.
- [ADR 0012](../adr/0012-newer-models-refuse-unestablished-edits.md): the rules of `PRESERVE_SOURCE` for a new-format mesh, and the import marker.
- [ADR 0021](../adr/0021-a-model-with-no-faces-stores-priority-0.md): a model with no faces stores priority 0.
- [ADR 0026](../adr/0026-the-gltf-page-draws-the-baked-client-light.md): the page draws baked light through unlit materials, and the game values travel as extras. ADR 0028 replaces its sentence "The page draws the client light".
- [ADR 0028](../adr/0028-the-gltf-export-draws-a-named-colour-attribute.md): the export draws a named colour attribute, writes extra attributes as `COLOR_1` and up, and writes one `STEP` clip for each action.
- [ADR 0029](../adr/0029-the-gltf-page-draws-both-sides-of-each-face.md): every material of the file is double-sided.
- [ADR 0040](../adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md): the export and `restore_faces` stay checked.

[Spec 140](../../spec/140-campfire-glb-export.md) has the rules of the glTF export, and [the glTF note](../research/82-gltf-export.md) has the measurements on the page.

## Known limitations

`docs/open-questions.md` has no entry for export. Two entries of other subsystems bear on it: [models-render-type-shading](../open-questions.md#models-render-type-shading) for the shading refusal, and [animation-client-tick-length](../open-questions.md#animation-client-tick-length) for the length of a tick in a clip.

- **No conversion.** The export writes a model in the model encoding of its import. A mesh that was not imported is written in the old model format.
- **What the model export refuses.** A presentation or a player. A material with no game values. A mesh where some vertices have a vertex skin label and others have none. A model that fails the model check. A modifier that changes the vertex count of a mesh with texture triangles or set-aside faces. On a new-format mesh, a face whose flat or smooth shading changed and a face that was added. Two objects that give one file name. The user gets one error and no file.
- **`PRESERVE_SOURCE`.** It refuses a mesh with no import marker, a new-format mesh whose vertices or faces differ from the import (also through a modifier or the object transform), and set-aside faces whose vertices moved. It cannot be combined with auto-detect. [Issue 8](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/8) covers a finer test.
- **Whole game units.** The export rounds each vertex to a whole game unit, so a smaller move is lost.
- **Bytes.** 17 of 5,398 `FF FF` models encode with other face index bytes than their source. The decoded models are equal ("Old School revision 149 in this add-on" in the model format references).
- **Presets.** The tables are rules of thumb (rule 1). `CAPE` has a drop transform and no table, so with `DEFAULT` a detected cape gets render priority 1 on every face and no face skins.
- **Warnings count.** A warning gives a number of faces or texture triangles and names none of them.
- **Faces with more than 3 corners.** The export splits them. A face that crosses itself, has no area or repeats a vertex can give triangles that overlap, and the export warns.
- **Textured faces of a player or an NPC.** The glTF export refuses a mesh with `rs_face` that has a textured face. It also refuses such a mesh that lacks `rs_face_colour` or `rs_face_alpha`.
- **No interleave list.** A clip carries no extras, so the page cannot play an action sequence over a pose sequence as the client does (ADR 0028).
- **Not covered.** The visibility of a held item, a clip that changes face alpha, a joined region and Draco ("Form of the exporter" in the glTF note, and "Out of scope" in ADR 0028).
- **Both sides.** The page shows the back of a face that the client does not draw. Two faces on the same positions that look opposite ways can flicker when their colours differ. ADR 0029 marks the flicker as a guess.
- **Objects.** The glTF export writes only meshes and rigs, and warns of the other selected objects. No function of `blender/scripting.py` runs an export.
