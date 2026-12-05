Source: [issue 138](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/138) (The region import merges the normals of touching sharelight locs before it lights them). Parent: [issue 82](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/82).

# Spec: The region import merges the normals of touching non-flat-shading locs - V1

Status: written in an unattended run on 2026-12-05. The owner has not read it. The triage comment on issue 138 holds the decisions that were settled before this spec. "Guesses" lists what this stage chose.

This spec follows [ADR 0041](../docs/adr/0041-the-region-import-merges-the-normals-of-touching-non-flat-shading-locs.md), which changes [ADR 0027](../docs/adr/0027-the-region-import-bakes-the-loc-light.md). It takes up decision 4 and the first line of "Out of scope" of [spec 105](105-baked-loc-light.md). Terms follow [GLOSSARY.md](../GLOSSARY.md). Commands, structure and code style are in [AGENTS.md](../AGENTS.md).

## Decisions of the triage comment

1. **The import does the seam normal merge**, for walls, objects and ground decorations, as `Region.applyLighting` does.
2. **Level 0 only.** The client also merges a loc with the locs of the level above. The import has no level 1, so it leaves that part out. "Counts" says how many vertices this changes in region 48_50.
3. **One region only.** A loc at the edge of the region does not merge with a loc of the next region. This is the limit "No neighbour scenery" of [Regions](../docs/architecture/regions.md).
4. **Shared meshes.** Two placements share a mesh only when their light is the same after the merge. The mesh key of ADR 0027 gains what the merge changed.
5. **Sources.** The lines of the 2018 client, checked against the named revision 149 client. No second reader does this merge, so each expected value of a test comes from a client line ([ADR 0022](../docs/adr/0022-the-region-import-checks-each-value-against-a-second-reader.md)).
6. **Speed.** The import still passes `scripts/check-region-import-time.py`.

## Client rules

The 2018 lines are in `<RuneLite May 2018 tree>/runescape-client/src/main/java/`. The revision 149 lines are in the named source that `scripts/named-client/build.sh` makes ([Named client source](../scripts/named-client/README.md)). A name such as `method2416` is a placeholder of the mapper. [client-names.tsv](../docs/research/client-names.tsv) names three of them with this spec as the evidence: `mergeNormals` (`dv.ai`, `method2660` in 2018 and `method2416` in revision 149), `mergeNeighbourNormals` (`em.ax`, `method3061` and `method2699`) and `mergeGroundDecorationNormals` (`em.aj`, `method2978` and `method2845`). The merged normals are the field `normalsOverride` (`dv.aw`, `field1514` in 2018 and `field1817` in revision 149).

| Rule | 2018 client | Revision 149 client |
| --- | --- | --- |
| 1. `getModel` does not light a non-flat-shading loc. It stores `ambient + 64` and `contrast + 768` on the model, computes the vertex normals and keeps the model as a `ModelData`. | `ObjectComposition.java` 586 to 590 | `ObjectComposition.java` 463 to 468 |
| 2. Each placement of such a loc gets a copy. The copy shares the vertex normals, has its own face render types and has no merged normals. A contoured copy on uneven ground has new heights and no vertex normals, so the first merge or the light computes them on the bent model. | `ObjectComposition.java` 595 to 606, `ModelData.method2624` 1090 to 1135, `ModelData.method2625` from 1141 | `ObjectComposition.java` 473 to 483, `ModelData.method2401` 1040 to 1085, `ModelData.method2411` 1089 to 1174 |
| 3. An animated loc and a loc with impostors is a `DynamicObject`, not a `ModelData`. No merge reads it. | `PacketBuffer.java` 214 to 218 and the same test in each branch | `class60.java` 105 to 109 and the same test in each branch |
| 4. `applyLighting` walks the levels, then x, then z. On each tile it handles the wall, then the objects in the order of the tile, then the ground decoration. It never handles a wall decoration. | `Region.java` 831 to 872 | `Region.java` 785 to 826 |
| 5. A wall: the first model merges with its neighbours (rule 8). With a second model, the second model merges with its neighbours, then the two models merge at the offset 0 with no face hiding, and the second model is lit. Then the first model is lit. | `Region.java` 839 to 851 | `Region.java` 793 to 805 |
| 6. An object: its model merges with its neighbours (rule 8) with the width and length of its footprint, and is lit. The client holds one object in every tile of its footprint and lights it at the first tile of the walk. | `Region.java` 853 to 860, `Region.addEntityMarker` 538 to 590 | `Region.java` 807 to 814 |
| 7. A ground decoration merges with the ground decoration of the tile to the east at the offset (128, 0, 0), to the north at (0, 0, 128), to the north-east at (128, 0, 128) and to the south-east at (128, 0, -128), with face hiding, and is lit. | `Region.java` 862 to 867 and `method2978` 878 to 913 | `Region.java` 816 to 821 and `method2845` 828 to 862 |
| 8. The neighbours of a wall or an object at tile (x, z) with the footprint (width, length), on its own level: the tiles with x from x to x + width and z from z - 1 to z + length for which `tile x >= x + width`, or `tile z >= z + length`, or `tile z < z and tile x != x`. These are the tiles that the walk has not handled yet. On each such tile the model merges with the first model of the wall, the second model of the wall and each object of the tile in order, with face hiding. An object that covers several of these tiles merges once for each. | `Region.method3061` 919 to 969 | `Region.method2699` 864 to 934 |
| 9. The level above: the tiles with x from x - 1 to x + width and z from z - 1 to z + length, all of them, with no face hiding. | `Region.java` 926 to 965 (`--var8`, `var7 = false`) | `Region.java` 872 to 931 |
| 10. The offset of a merge. For a wall on tile (tx, tz): x is `(1 - width) * 64 + (tx - x) * 128`, and z is `(tz - z) * 128 + (1 - length) * 64`. For an object with the footprint (w, l) whose south-west tile is (ox, oz): x is `(w - width) * 64 + (ox - x) * 128`, and z is `(oz - z) * 128 + (l - length) * 64`. The height is the mean corner height of the tile where the neighbour was found minus the mean corner height of tile (x, z). Each mean is the sum of four corners divided by 4 with the division of Java. | `Region.java` 935 to 955 | `Region.java` 880 to 925 |
| 11. `method2660` merges two models at an offset. For each vertex of the first model whose normal has a magnitude, and each vertex of the second model whose normal has a magnitude and whose position equals the position of the first minus the offset: the merged normal of each of the two gains the vertex normal of the other. A merged normal starts as a copy of the vertex normal. The merge reads only the vertex normals and writes only the merged normals, so the order of the merges does not change a sum. | `ModelData.java` 1733 to 1788 | `ModelData.java` 1657 to 1711 (`method2416`) |
| 12. The tests of `method2660` against the box of the second model come before the comparison of the vertices. A vertex that fails one equals no vertex of the second model, so the tests change no result. | `ModelData.java` 1747 to 1753, `method2637` 1491 to 1530 | `ModelData.java` 1670 to 1676, `method2415` 1428 to 1468 |
| 13. Face hiding. When one call of `method2660` found 3 or more pairs and its flag is true, each face of either model whose three vertices are all in a pair of this call gets the render type 2. The vertex normals stay, because they were computed before. | `ModelData.java` 1791 to 1813 | `ModelData.java` 1715 to 1739 |
| 14. `light` reads the merged normal of a vertex where it exists, and the vertex normal elsewhere. It draws no face of render type 2. An alpha of 254 or 255 still replaces the render type. | `ModelData.java` 1614 to 1620, 1635 to 1636, 1640 to 1692 and 1671 to 1672 | `ModelData.java` 1536 to 1542, 1559 to 1613, 1592 and 1626 |
| 15. The light direction of `applyLighting` is `-50, -10, -50`. The call comes before the client moves the levels of a bridge tile down (`setBridge`), so a level 1 placement of a bridge tile is on the level above when the merge runs. | `class24.java` 316 and 318 to 324 | `PendingSpawn.java` 429 |

**Revision 149 against 2018.** Each method of the table has the same statements in the same order in both clients. Only the placeholder names differ. So no rule of this spec differs between the two. Where a later reading finds a difference, revision 149 wins, because it is the revision of snapshot 430.

## What the import does

1. **Who takes part.** A part of a level 0 placement takes part when its loc is non-flat-shading, is not animated and has no impostors (rules 1 and 3), and its slot is the wall, the object or the ground decoration.
2. **The scene.** The wall slot and the ground decoration slot of a tile hold the last placement of the landscape file that the client adds there (`Region.addBoundary` lines 420 to 441, `Region.groundObjectSpawned` lines 362 to 377). The object slot holds every object in the order of the landscape file, on every tile of its footprint (`Region.addEntityMarker`).
3. **The walk.** Rules 4 to 8, 10 and 11 on level 0. A part that the walk lit takes no part in a later merge.
4. **The light.** A part that a merge touched is lit with its merged normals, and its hidden faces are not drawn (rules 13 and 14). In `rs_lit` a hidden face has the alpha 0, as a face with alpha 255 has today (issue 129). Every other part is lit as before.
5. **Shared meshes.** The mesh key gains the merged normals and the hidden faces of the part. A part that no merge touched has neither, so it shares as before.

## Out of scope

- **The level above** (rule 9). The import has no level 1.
- **Neighbour regions.** A loc at the edge of the region does not merge with a loc of the next region.
- **The client limit of 5 objects on a tile.** `Region.addEntityMarker` (lines 540 to 551) adds no object to a tile that holds 5. The merge leaves this test out, as `loc_shadows` does.
- **A RuneLite reference file.** No second reader does the merge.
- **A change of the terrain, the loc shadows, model import or the player.**

## Public seams and tests

| Seam | Behaviour | Source of each expected value |
| --- | --- | --- |
| `formats/region_seam_merge.py`, `merge_normals` | Two models that share vertices at an offset gain each other's vertex normals. A vertex with no magnitude is skipped. Two vertices of the second model at one position both merge. | Rule 11 |
| the same | With 3 pairs and the flag, a face with three paired vertices is hidden. With 2 pairs, or without the flag, no face is hidden. | Rule 13 |
| `formats/region_seam_merge.py`, `merge_scene` | Which tiles a wall and an object read, in which order, with which offsets. An object on several tiles merges once for each. A lit part is not read again. | Rules 4 to 8 and 10 |
| the same | A ground decoration reads only the four tiles of rule 7, and only ground decorations. | Rule 7 |
| `formats/lighting.py`, `light` | With merged normals, a corner is lit from the merged normal. A hidden face gives `0, 0, -2`. | Rule 14 |
| `formats/region_loc_light.py`, `loc_light` | A non-flat-shading part with a seam is lit with it. A part without one is lit as before. | Rules 13 and 14 |
| `formats/region_seam_merge.py`, `scenery_seams` | Placements become the scene of "What the import does", 1 and 2. A loc without `nonFlatShading`, an animated loc and a wall decoration take no part. | Rules 1, 3 and 4 |
| `blender/region_scenery.py`, `scenery_objects` | Two touching non-flat-shading placements get the merged light in `rs_lit`. Two placements share a mesh only when their seams are equal. | Rule 14, ADR 0041 |
| `blender/region_import.py`, `import_region` | The fixture region and region 48_50 of snapshot 430 import with the merge. A placement that no merge touched has the same `rs_lit` as `loc_light` gives without a seam. | ADR 0041 |

The tests are in `tests/unit/test_region_seam_merge.py`, `tests/unit/test_lighting.py`, `tests/unit/test_region_loc_light.py` and `tests/blender/test_region_import.py`. Each expected value is worked out by hand from the named rule on a small made-up model.

## Counts

Region 48_50 of snapshot 430, counted on 2026-12-05 with the code of this issue.

- 412 parts of the 1,874 level 0 placements take part in the merge. The merge gives 348 of them a seam: 3,286 changed vertices and 1,248 hidden faces.
- Against the import before this issue, the `rs_lit` of 343 objects changes, at 9,520 face corners.
- The import makes 411 shared meshes, 67 more than before. The own meshes stay at 1,154.
- The merge with the level above (rule 9), which the import leaves out, would change 477 level 0 vertices of 173 parts. 106 of these vertices have no level 0 seam. Region 48_50 has 389 level 1 placements, and 310 of their parts take part.

## Guesses

Each line is a choice of this stage that the owner has not confirmed.

1. **Face hiding is built** (rule 13). It is part of `method2660`, and `rs_lit` already holds a face that the client does not draw. Leaving it out would draw the faces inside a seam, which the client hides.
2. **A wall or ground decoration that a later placement replaces on its tile takes no part.** The client does not draw it at all. The import still draws it, with its own normals, as before.
3. **The 5 object limit is left out**, as `loc_shadows` leaves it out.
4. **The scene has no edge.** The client tests each tile against its 104 by 104 scene. The merge tests no edge, because a region is not a scene and no placement stands outside the region.
5. **The seam is in the mesh key as its values**: the merged normal of each changed vertex and the hidden faces. Two placements with equal seams share a mesh, also when different neighbours made the seams.
6. **The Scim.GG code is not read.** [The Scim.GG comparison](../docs/research/scimgg-comparison.md) names it as a second reading. This stage read only the two clients.
