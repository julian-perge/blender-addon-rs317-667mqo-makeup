# Regions

This file is the subsystem doc of regions in the [architecture index](README.md): terrain, scenery, the loc light and saved regions. Before you change this code, read [Change region import](../../.agents/skills/change-region-import/SKILL.md). It names the fixture region, the tests and the timing check.

## What it does now

The region import reads one region of the cache and makes the collection `Region <x>_<y>`, with the object `Terrain <x>_<y>` and the child collection `Scenery <x>_<y>`. One game unit is one Blender unit.

There are two entries. The operator File > Import > RS Region (from cache) imports one region with the Cache folder and Brightness preferences, with its south-west corner at the Blender origin. `import_regions` of `blender/scripting.py` takes the same values as arguments. It also puts several regions side by side, applies a region origin and a turn, passes a wall decoration clearance and uses saved regions.

The import reads everything before it makes Blender data: the terrain of the region and its 8 neighbours, the landscape, the underlays and overlays, the locs and models of the level 0 placements, and the textures, which it decodes from the cache. The landscape keys come from `keys/<region id>.txt` in the folder beside the cache folder. A region with no key file gets its terrain and no scenery. The import refuses a missing keys folder, a region whose own terrain the cache lacks, and a definition, model or texture that the cache lacks. A failure while building removes what the import made.

The terrain is one mesh of the level 0 tiles of the region. Each face corner holds the colour that the client draws, with the terrain light and the loc shadows, in the attribute `rs_terrain_colour`. Emission materials show it. The mesh stores no game values.

The scenery has one object for each model that a level 0 placement shows. `model_to_object` makes the meshes, and the meshes of one import share materials. Before the light, the import does the seam normal merge of the level 0 placements: it adds the vertex normals of touching non-flat-shading locs to the vertices that they share, and it hides the faces inside a seam. Placements share a mesh when every input of the loc light is the same, the seam included. The object then holds the location, the rotation and the scale. A contoured loc on uneven ground has a mesh of its own, and so has a diagonal wall decoration whose x and z scales differ. The import bakes the loc light into the corner colour attribute `rs_lit`, and the scenery materials emit it.

A saved region is a .blend with the region collection and the key of its import. With `saved_folder`, `import_regions` appends `region-<x>_<y>.blend` when its key fits. Otherwise it imports the region and writes the file. `import_regions` loads the terrain of a region once: when it imports the region, or when the region origin or `tile_point` first needs a height. An appended saved region loads no terrain until then.

## Where the code is

| File | Role |
| --- | --- |
| `formats/region.py` | Decodes the terrain and the landscape, reads the landscape keys, and gives the ground height and the bridge tiles. |
| `formats/region_shapes.py` | Gives the triangles of one tile for its overlay shape and rotation. |
| `formats/region_colours.py` | Gives the lit corner colours of a tile. |
| `formats/region_light.py` | Gives the loc shadow at each tile corner. |
| `formats/region_loc.py` | Picks the loc that a placement shows and its model, and applies recolours and retextures. |
| `formats/region_placement.py` | Gives each placement its parts and the transform of each part. |
| `formats/region_contour.py` | Gives the vertices of a part that needs a mesh of its own, and the contour heights. |
| `formats/region_loc_light.py` | Gives the loc light of one part, and refuses a wall decoration that the client never draws. |
| `formats/region_seam_merge.py` | Does the seam normal merge of the level 0 placements, and gives the seam of each part that it touched. |
| `blender/region_import.py` | Holds `import_region`, the report and the operator. |
| `blender/region_terrain.py` | Builds the terrain mesh and its materials, and gives the Blender point of a tile. |
| `blender/region_scenery.py` | Builds the scenery objects, meshes and materials, writes `rs_lit`, and applies the wall decoration clearance. |
| `blender/region_files.py` | Makes the key of an import, and saves and appends a saved region. |

Regions lean on modules of other subsystems: `blender/scripting.py` (scripting), the decoders `formats/js5.py`, `formats/floor_definition.py`, `formats/loc_definition.py` and `formats/texture.py` (cache), and `light` of `formats/lighting.py` and `model_to_object` of `blender/mesh.py` (models).

## Rules

Each rule names its function and then its lines in the 2018 Old School client of [Model format references](../research/model-formats.md), "Reference sources". The full tables are "Client rules" in [spec 35](../../spec/35-draynor-region-import.md), "Rules" in [spec 105](../../spec/105-baked-loc-light.md) and "Client rules" in [spec 138](../../spec/138-seam-normal-merge.md). Tests check the decoders (`decode_terrain`, `decode_landscape`, and the underlay, overlay, loc and texture definitions) against RuneLite. Spec 35 names one more second reader: RuneLite `MapImageDumper` agrees with the client on the underlay blend (rule 2). No other rule has a second reader. The docstrings of `region_light.py`, `region_loc.py`, `region_placement.py`, `region_contour.py` and `region_loc_light.py` mark their rules as not checked against revision 149. Rule 16 is the exception: spec 138 read it in the named source of the revision 149 client too, and the two clients agree.

1. A terrain record is a list of opcode bytes for each tile, by level, then x, then y. A level 0 tile with no stored height takes the terrain noise of the client times -8. One tile is 128 game units (`decode_terrain`, `ground_height`; `SoundTaskDataProvider.java` 57 to 115, `class83.java` 107 to 117, `class264.java` 96 to 108).
2. The underlay colour of a tile blends the underlays of 10 by 10 tiles, from 4 tiles west and south of it to 5 tiles east and north (`blended_underlay`; `class24.java` 127 to 180 and 202 to 206).
3. The terrain light at a corner comes from the heights of the 4 corners next to it and the direction `-50, -10, -50`. It loses half the loc shadow at the corner, and smaller shares of the shadows at the 4 corners next to it (`corner_light`; `class24.java` 100 to 115).
4. The light scales the lightness of a colour: lightness times light over 128, kept from 2 to 126. A textured overlay holds the light alone, kept from 2 to 126. The overlay with colour 0xFF00FF is not drawn. A tile with no underlay and no overlay has no faces (`tile_colours`; `class16.java` 165 to 178, `KeyFocusListener.java` 245 to 252, `class24.java` 189 and 249 to 255).
5. A tile with no overlay is two triangles. A tile with an overlay takes the triangles of shape `overlay_shape + 1`, turned by the overlay rotation (`tile_triangles`; `Region.java` 321 to 355 and from 1790, `SceneTileModel.java` 76 to 77 and 112 to 259).
6. Only a loc that casts a shadow writes a loc shadow. A wall of loc type 0, 1 or 3 writes 50. An object of loc type 10 or 11 writes its largest horizontal vertex distance over 4, at most 30, or 15 when it is non-flat-shading, animated or has impostors (`loc_shadows`; `PacketBuffer.java` 252 to 493, `Model.java` 620 to 626).
7. The landscape steps the loc id with an extended smart and the position with a smart. The position packs y, x and the level, and the attribute byte packs the loc type and the rotation (`decode_landscape`; `Buffer.java` 550 to 570, `Client.java` 1761 to 1801).
8. A wall decoration asks for the model of loc type 4, and loc type 11 for the model of loc type 10. Loc types 2 and 8 show two models, each as one object. A loc with no loc types shows only for loc type 10. A loc with loc types is mirrored when its mirror flag and "rotation above 3" differ (`_models`; `PacketBuffer.java` 211 to 503, and `pick_model`; `ObjectComposition.java` 689 to 760).
9. A loc with impostors shows the impostor for value 0 of its varbit or varp. With neither, it shows its last impostor. An impostor id of -1 shows nothing (`shown_loc_id`; `ObjectComposition.java` 830 to 845).
10. The client changes a model vertex in this order: the mirror, the diagonal turn of 256 units with the move `45, 0, -45` (a type 4 model at a rotation above 3), the quarter turns, the scale, the offset. It turns an object of loc type 11 by 256 units when it draws it (`client_vertex`, `_transform`; `ObjectComposition.java` 786 to 819, `PacketBuffer.java` 478).
11. Loc types 10 and 11 stand at the middle of their footprint, and every other loc type at the middle of its tile. The height is the mean of 4 corner heights under the footprint (`_position`, `_tile_height`; `PacketBuffer.java` 169 to 200).
12. The offset of a wall decoration depends on the wall of its tile and on the order of the landscape file (`place_scenery`, `_decoration_offset`, `_rescale_decoration`; `PacketBuffer.java` 413 to 467, `Region.java` 656 to 665).
13. The client moves each vertex of a contoured loc to the terrain height under it. It returns the model unchanged on level ground (`contour_heights`; `ObjectComposition.java` 600 to 606, `ModelData.java` from 1141).
14. The lighting of a loc is `ambient + 64`, `contrast + 768` and the direction `-50, -10, -50`. The model is lit after the steps of rule 10 and before the draw turn of loc type 11. A non-flat-shading loc that is not animated and has no impostors is lit after the contour. Every other loc is lit before it (`loc_light`; `ObjectComposition.java` 585 to 606, `Region.java` 846 to 865).
15. The client never lights or draws a non-flat-shading wall decoration that is not animated and has no impostors. The import refuses it, which the owner chose in issue 128 (`refuse_undrawn_decoration`; `Region.java` 831 to 865, `Renderable.java` 38 to 44).
16. The seam normal merge. Before the client lights a non-flat-shading loc that is not animated and has no impostors, it walks the tiles by x and then z, and on each tile it handles the wall, the objects and the ground decoration. A wall or an object merges with the walls and objects of the tiles next to it that the walk has not handled. A ground decoration merges with the ground decorations to the east, north, north-east and south-east. A merge adds the vertex normal of each model to the merged normal of the vertices of the other model at the same position. After each model of a wall has merged with its neighbours, the two models merge with each other at offset 0, and that merge hides no face. When one merge with a neighbour on its own level, or with a ground decoration, pairs 3 or more vertices, a face whose three vertices are all paired is not drawn. The light reads the merged normals (`merge_scene`, `merge_normals`, `scenery_seams`; `Region.java` 831 to 969, `ModelData.java` 1640 to 1692 and 1733 to 1815).

## Decisions in force

- [ADR 0017](../adr/0017-read-caches-directly-without-317-and-667-code.md): the add-on reads an OpenRS2 download directly. ADR 0022 replaces its sentence on textures for the region import.
- [ADR 0022](../adr/0022-the-region-import-checks-each-value-against-a-second-reader.md): a second reader checks each decoded value, and the import decodes textures from the cache. ADR 0023 corrects the name of the key file. ADR 0027 replaces its sentences on the scenery light and the mesh key.
- [ADR 0023](../adr/0023-the-region-import-reads-neighbour-terrain-and-gives-contoured-locs-their-own-mesh.md): neighbour terrain but no neighbour scenery, loc shadows, own meshes for contoured locs, impostors for value 0, and bridges left for later.
- [ADR 0024](../adr/0024-model-to-object-shares-materials-through-a-dict-that-the-caller-owns.md): the meshes of one import share materials through one dict of material keys ([spec 67](../../spec/67-shared-scenery-materials.md)).
- [ADR 0027](../adr/0027-the-region-import-bakes-the-loc-light.md): the import bakes the loc light into `rs_lit`, and the mesh key holds every input of the light. ADR 0041 replaces its line on the normal merge.
- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): a script imports regions only through `blender/scripting.py`.
- [ADR 0033](../adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md): a saved region carries a key, and a stale file is imported again.
- [ADR 0034](../adr/0034-the-wall-decoration-clearance-moves-objects-along-their-mean-face-normal.md): the wall decoration clearance. It is 0 for the operator, and it is not what the client does.
- [ADR 0041](../adr/0041-the-region-import-merges-the-normals-of-touching-non-flat-shading-locs.md): the import does the seam normal merge on level 0, and the mesh key gains the seam.

[Region 48_50 of snapshot 430](../research/region-48-50.md) has the counts of the fixture region.

## Known limitations

- **Level 0 only.** The import makes no tile and no placement of a level above 0, so the user sees nothing of those levels.
- **Bridge tiles.** The import makes the level 0 tile under a bridge and not the bridge. The user sees the ground under the bridge, and the report names the bridge tiles.
- **The seam normal merge stops at level 0 and at the edge of the region.** The client also merges a non-flat-shading loc with the locs of the level above (`Region.java` 926 to 965) and with the locs of the next region. The import has neither. The top of a wall under an upper floor, and a loc at the edge of the region, keep the shade of their own normals there. In region 48_50 the merge with the level above would change 477 vertices of 173 level 0 parts. The level 0 merge changes 3,286 vertices of 348 parts.
- **A replaced wall or ground decoration.** The client keeps one wall and one ground decoration on a tile, the last of the landscape file, and draws no other. The import draws each of them. A replaced one takes no part in the seam normal merge.
- **No texture animation.** `formats/texture.py` reads the direction and the speed of an animated texture and does not keep them. A texture that moves in the client stands still.
- **No loc animation, one impostor state.** An animated loc shows its model with no animation. A loc with impostors shows only the state of value 0.
- **No neighbour scenery.** Only the placements of the region write loc shadows, also when one call imports several regions. A terrain corner at the edge of a region is lighter than in the client where a loc of the neighbour stands next to it.
- **A neighbour with no terrain.** It gets empty tiles (`assemble_terrain`). The docstring of `Terrain.missing` says that the client gives its corners the loc shadow 127. No code applies that shadow.
- **Tiles with 5 or more objects.** `loc_shadows` leaves out the client test that stops an object on such a tile, so it can write a shadow that the client does not write. The seam normal merge leaves the test out too, so such an object can merge where the client has no object.
- **Refused data.** A retexture to 65535, a recolour of 127 on an old-format model with a textured face (a part that joins several models is old-format), a contoured ground above 0 on a model with no height, and the wall decoration of rule 15 each stop the import. The user gets an error and no region.
- **Saved regions.** The key holds the size and the modified time of the cache data file and of the key file, not their content. A file that changes with the same size and time gives the old region.
