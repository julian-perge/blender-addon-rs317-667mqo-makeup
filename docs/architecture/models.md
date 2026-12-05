# Models

This file is the subsystem doc of models in the [architecture index](README.md): the model formats, decode and encode, the model check, set-aside faces, face colours, textures and texture triangles, the model light and the model import. Task guide: [Add a model fixture](../../.agents/skills/add-model-fixture/SKILL.md). The export of a model belongs to the subsystem export (`docs/architecture/export.md`).

## What it does now

`Model` of `formats/model.py` is one model as plain data, in game coordinates where y points down. Each face has a face colour or a texture ID, a face alpha, a render priority, a flat shading flag and, optionally, a texture triangle. Face skins and vertex skins are optional.

`formats.decode` reads two model encodings. Data that ends in `FF FF` is the new model format of revision 149, and `decode` reads it only when the caller passes the profile `osrs-149`. Data that ends in `FF FD` or `FF FE` is refused. All other data is read as the old model format. `formats.encode` writes a model in the encoding that the model names. No code converts a model from one encoding to the other. A new-format model keeps its source fields in `NewFormatData`: the face render types, the colour of each textured face, the texture render type and the parameter bytes of each texture record, the tail and the footer flags.

The model check (`check`) runs when a `Model` is constructed and again in both encoders. It raises `InvalidModelError`, a `ValueError`. A trusted copy (`trusted_copy`) is a copy that runs only `check_counts`: the encoding and the profile, the maximum counts and the length of each list. Only the callers in the table of ADR 0040 make one. In this subsystem that is `set_aside_faces`.

The model import is the operator File > Import > RS Model (.dat). The user picks the format in the import options, and the old format is the default. The operator decodes each file and calls `model_to_object`, which:

- takes the faces that repeat a vertex out of the model (the set-aside faces) and stores them as JSON in the mesh property `rs_set_aside_faces`;
- puts a game vertex `(x, y, z)` at the Blender point `(x, z, -y)`;
- gives each material key of the mesh one Principled BSDF material. It shows the face colour at the Brightness preference, or the PNG file of the texture ID from the texture folders, or magenta when no PNG file is found. It stores the game values in `rs_face_colour`, `rs_texture_id` and `rs_alpha`;
- stores the texture triangles and a UV preview of them (`UVMap`), the render priorities and face skins in the colour layers `RSPRI` and `RSTSKIN`, the vertex skins in three vertex groups, the flat shading in the smooth flag of each polygon, the source fields of a new-format model, and an import marker with the model encoding.

`object_to_model` reads these values back into a checked `Model` and puts the set-aside faces back. The model export calls it.

The model import applies no client light. `light` computes the light of the client for a model, and other subsystems call it for players, NPCs, items, spot effects, chatheads and region scenery.

The tools edit the stored values of a mesh: the texture tool, the two painters, the weighter and Upgrade RS Materials. The Aether panel tints materials for preview only.

## Where the code is

| File | Role |
| --- | --- |
| `formats/__init__.py` | Holds `decode` and `encode`, which pick the model encoding. |
| `formats/model.py` | Defines `Model` and `NewFormatData`, and holds `check`, `check_counts`, `trusted_copy` and `own_corner_triangles`. |
| `formats/old_format.py` | Decodes and encodes the old model format. |
| `formats/new_format.py` | Decodes and encodes the new model format of revision 149. |
| `formats/set_aside.py` | Holds `set_aside_faces` and `restore_faces`. |
| `formats/colour.py` | Converts a face colour to RGB at a brightness, and holds the colour conversion of the original exporter. |
| `formats/texture_uvs.py` | Gives the UVs of a textured face from its texture triangle, and fits a texture triangle to UVs. |
| `formats/lighting.py` | Holds `light`, `vertex_normals`, the player light values and `joined_render_types`. |
| `formats/face_order.py` | Holds `visible_faces` and `paint_levels`. |
| `blender/import_model.py` | Holds the model import operator. |
| `blender/mesh.py` | Holds `model_to_object`, `object_to_model` and `matching_set_aside_faces`. |
| `blender/face_materials.py` | Makes the material of a material key, stores and reads its game values, and makes an image from decoded texture pixels. |
| `blender/rs_layers.py` | Reads and writes the values that a mesh stores. |
| `blender/model_source.py` | Stores the source fields of a new-format model and the import marker, and tells when the mesh no longer fits them. |
| `blender/texture_triangles.py` | Adds, fits and prunes texture triangles in a BMesh, rebuilds the UV preview, and counts edited UVs and moved texture triangles. |
| `blender/pmn_texturing.py` | Holds the texture tool: it gives faces a texture and a texture triangle, and fits a texture triangle to edited UVs. |
| `blender/painter.py` | Holds the painters of render priorities and face skins. |
| `blender/materials.py` | Holds `MATERIALS`, the colour list of the painter overlays. |
| `blender/weighter.py` | Holds the weighter: it gives vertices a vertex skin label and mirrors a half model. |
| `blender/upgrade_materials.py` | Holds Upgrade RS Materials, which stores game values on materials of the PMN tool. |
| `blender/aether_materials.py` | Holds the Aether Material Engine panel and its operators. |
| `blender/axes.py` | Holds the matrix from game coordinates to Blender coordinates. Only modules of players and animation import it. |

Models lean on modules of other subsystems, among them `formats/_stream.py` (cache) for the smart values and the vertex and face sections, `formats/texture.py` (cache) for the textures of `blender/face_materials.py`, `blender/preferences.py` (package) for the texture folders and the brightness, `presets.py` (export) for the body-part labels of the weighter, `blender/animation.py` (animation) for `is_presentation` in the weighter, and `blender/region_scenery.py` (regions), which Apply Texture of `blender/pmn_texturing.py` reads to refuse region scenery.

## Rules

Each rule names its function and then its source. The clients are those of "Reference sources" in [Model format references](../research/model-formats.md). A line number with no client name is a line of the 2018 Old School client.

1. A model that ends in `FF FF` goes to the new-format decoder, and any other model to the old-format decoder (`formats.decode`; `ModelData.java` 334). The explicit profile and the refusal of `FF FD` and `FF FE` are rules of the add-on.
2. The old model format ends in an 18-byte footer. A priority byte of 255 means one render priority for each face, and any other value is the render priority of every face. A model with no alpha section has face alpha 0 on every face (`old_format.decode`; 317 client, `ZKARKDQW.java` 130, about 168, 357, 360 and 4272).
3. An old-format face type byte holds the flat shading flag in bit 0, the textured flag in bit 1 and the texture triangle index in the upper 6 bits, so a face names texture triangle 0 to 63 (`old_format.decode`, `MAX_TEXTURE_TRIANGLE_INDEX`). The code names no client line for it. The decoder of the client is `decodeOldFormat`, from `ModelData.java` 779.
4. The client ignores a texture triangle that has the corners of its face, and the face then has own-face mapping. The old format cannot mark a face as textured without a texture triangle, so the encoder gives such a face a texture triangle of its own corners (`own_corner_triangles`, `texture_uvs`; `ModelData.java` 1032).
5. A texture triangle puts P at UV (0, 0), M at (1, 0) and N at (0, 1), and a face corner gets the UV of its projection onto that plane (`projected_uvs`; RuneLite 1.13.6 `ModelDefinition.computeTextureUVCoordinates`, line 155). A texture triangle whose corners are on one line gives (0, 0) at every corner (`Graphics3D.rasterTextureAffineLine`, from line 2050). The UV preview holds `1 - v`.
6. In the new model format, a priority byte below 255 is the one render priority of all faces, a render type or alpha section with footer flag 0 reads as zeros, and one byte holds the texture triangle index plus 1 (`new_format.decode`; rules 1 to 3 of [the codec rules of the revision 149 client](../research/osrs-149-codec-client-rules.md), read from bytecode). The add-on refuses a tail with a nonzero first byte and fewer than 11 bytes, a texture render type above 3, and a footer flag other than 0 or 1. The client refuses none of these (rules 4 to 6 there).
7. Only a texture record of texture render type 0 names three vertices. A face that uses another record gets own-face mapping (`texture_uvs`, `model_source.names_vertices`). The code marks this as unverified for revision 149: [models-texture-record-kinds](../open-questions.md#models-texture-record-kinds).
8. A new-format face has flat shading when its face render type is 1 or 3 (`new_format.decode`, `check`, `mesh._check_shading`). The code marks this as unverified: [models-render-type-shading](../open-questions.md#models-render-type-shading).
9. A face colour becomes RGB through the HSL conversion and the brightness curve of the 317 client, and pure black becomes `0, 0, 1` (`face_colour_to_rgb`; `OPPOFIOL.java` 470 to 700 and 744). The default brightness is 0.8 (`DEFAULT_BRIGHTNESS`; `client.java` 15624 of the 317 client).
10. A material with a face alpha above 0 gets the Blended render method and the Alpha value `(256 - alpha) / 256` (`face_materials._show_alpha`; the blend of the 317 rasteriser, `OPPOFIOL.java` 1429 to 1476).
11. A texture image is drawn one texel for each pixel, with no filter (`face_materials._show_texture`; `Graphics3D.rasterTextureAffineLine`). In an image from decoded pixels, a pixel of value 0 of a texture that is not opaque is see-through (`texture_image`; `Graphics3D.java` 2182 to 2190).
12. `light` follows `ModelData.light` and `computeNormals` (`ModelData.java` 1408 to 1480 and 1538 to 1718; `dv.ae` and `dv.z` of gamepack 149 in [textured-light.md](../research/textured-light.md)). A new-format model keeps the face render types of its file. Any other model has type 1 on a flat face and 0 on any other face. A face of type 0 adds its normal to its three vertices, and a face of type 1 keeps its own. A face alpha of 254 then makes the type 3, and 255 makes it 2. For a face colour, the value is the colour with its lightness times the intensity, shifted right by 7 bits and kept from 2 to 126. For a textured face, it is the intensity kept from 2 to 126. An untextured face of type 3 gets 128. A face of any type other than 0, 1 and 3, and a textured face of type 3, is hidden: its third value is -2. A caller can pass the merged normals and the hidden faces of a seam normal merge, and `light` then reads those normals and hides those faces ([regions](regions.md), rule 16).
13. The player light is `(64, 850, -30, -50, -30)` (`PLAYER_LIGHTING`; `hu.l` of gamepack 149, offsets 279 to 292, in "The player body" of textured-light.md).
14. The client paints render priorities 0 to 9 in rising order, far to near inside one priority, and places priorities 10 and 11 by their view depth (`paint_levels`; `ej.ae`, steps 4 to 7 of "Draw order inside one model" in [render-priority.md](../research/render-priority.md)). Of faces with the same corner positions in the same winding, the face with the highest render priority, and then the highest face index, is painted last (`visible_faces`; the same section).

## Decisions in force

- [ADR 0001](../adr/0001-preserve-model-encodings-with-standalone-python.md): a model keeps its model encoding and every decoded field. The export tool that it names is no longer in the repo.
- [ADR 0004](../adr/0004-a-model-checks-only-what-the-old-format-can-hold.md): the model check tests what the file can hold, and no game limit. ADR 0040 amends it.
- [ADR 0005](../adr/0005-faces-that-repeat-a-vertex-stay-out-of-the-mesh.md): set-aside faces stay out of the mesh.
- [ADR 0006](../adr/0006-export-writes-the-game-values-stored-at-import.md): a material stores its game values, and what Blender shows is separate. ADR 0017 amends it: Upgrade RS Materials reads only `PMN_` names.
- [ADR 0008](../adr/0008-texture-triangles-are-what-export-writes.md): texture triangles are the source of truth, and the UV layer previews them.
- [ADR 0009](../adr/0009-export-warns-about-moved-texture-triangles.md): the mesh records the positions of each texture triangle, and no vertex has a stable ID.
- [ADR 0011](../adr/0011-stacked-textured-faces-blend-and-cull.md): a material with stacked faces draws blended and culled.
- [ADR 0012](../adr/0012-newer-models-refuse-unestablished-edits.md): a new-format model refuses edits whose effect in the client is not established.
- [ADR 0016](../adr/0016-painters-and-the-weighter-write-layers-through-rs-layers.md): the painters and the weighter write only through `rs_layers`.
- [ADR 0017](../adr/0017-read-caches-directly-without-317-and-667-code.md): the importers of the 317 and 667 revisions are gone. It replaces ADR 0003.
- [ADR 0021](../adr/0021-a-model-with-no-faces-stores-priority-0.md): a model with no faces stores priority 0.
- [ADR 0024](../adr/0024-model-to-object-shares-materials-through-a-dict-that-the-caller-owns.md): the material key, and the dict of materials that a caller of `model_to_object` owns.
- [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md): `light` is the one light for every model. Its rules for what a player shows belong to `docs/architecture/players.md`.
- [ADR 0040](../adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md): the trusted copy and its table of callers.

## Known limitations

- **Two encodings.** The import reads no other model encoding, and an `FF FF` file needs the Old School revision 149 option. A refused file gives a warning with its name and no object.
- **Texture records of texture render type 1 to 3.** The code keeps their words and parameter bytes and does not interpret them. Their faces preview with own-face mapping, and the texture tool refuses to change them ([models-texture-record-kinds](../open-questions.md#models-texture-record-kinds)). Whether the client changes the raw fields of a new-format model before it draws is also open ([models-new-format-field-changes](../open-questions.md#models-new-format-field-changes)).
- **Edits of a new-format model.** `object_to_model` refuses a face whose flat or smooth shading changed and a face that was added ([models-render-type-shading](../open-questions.md#models-render-type-shading)). The mirror of the weighter refuses a mesh with source fields, and `texture_triangles.delete_vertices` refuses one that also has texture triangles.
- **No client light and no client alpha rules in the model import.** The lights of the scene light the materials. Rule 10 holds for every face alpha above 0, also 254 and 255, and for a textured face. On a textured material with a found image, the Alpha input is linked to the alpha channel of the image, and which texels of a PNG file the client draws see-through is not checked ([models-texture-png-transparency](../open-questions.md#models-texture-png-transparency)). The client ignores the face alpha of a textured face and never draws a face of alpha 255 (ADR 0036), so such a face looks different in the game.
- **Stacked faces.** The test runs only in `model_to_object` and sets the whole material. Faces of that material that are not stacked also blend and cull, and the state never clears (ADR 0011).
- **No game limits.** The model check accepts a render priority up to 255, and the painter paints 0 to 255. The client sorts faces into 12 priorities (`Model.java` 189). Such a model saves, and what the client does with it is not checked.
- **Values that name vertices by number.** Texture triangles and set-aside faces name vertices by index, so a delete or a merge of vertices in Blender leaves them on other vertices. Edit Mode Undo does not restore the mesh properties, and the texture tool panel says so. The mirror of the weighter drops the set-aside faces and reports the count.
- **`light`.** It does not model the 32-bit overflow of a face normal. A model with no new-format data, such as a joined model, is lit from its flat shading alone unless the caller passes `render_types`, so a stored face render type 2 or 3 of a part is lost.
- **`face_order`.** `visible_faces` handles only faces with the same corner positions in the same winding. `paint_levels` compares floats where the client compares whole depth buckets.
- **Upgrade RS Materials.** It reads the face alpha of a blended PMN material as `255 - Alpha * 255`, which no source confirms ([models-pmn-material-alpha](../open-questions.md#models-pmn-material-alpha)).
- **Preview only.** The texture drivers and the Aether panel change only what Blender shows. Apply Texture refuses a mesh of region scenery.
