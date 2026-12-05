# The region import merges the normals of touching non-flat-shading locs

[ADR 0027](0027-the-region-import-bakes-the-loc-light.md) bakes the loc light of each placement into `rs_lit`. It left one client step out: before `Region.applyLighting` lights a non-flat-shading loc (`nonFlatShading`, opcode 22), it adds the vertex normals of the touching locs to the vertices that they share. Two such locs that touch then show one smooth shade. The import gave each its own shade. [Issue 138](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/138) asked whether the import does the merge and how shared meshes work with it. The triage comment of the unattended run of 2026-12-05 settled both. [Spec 138](../../spec/138-seam-normal-merge.md) has the client lines.

## Decision

- **The import does the seam normal merge** for walls, objects and ground decorations, with the tiles, the offsets and the order of `Region.applyLighting`. This replaces the first line of "Out of scope" in ADR 0027.
- **Level 0 only, one region only.** The merge with the level above and with the locs of a neighbour region is left out, because the import has neither.
- **The mesh key gains the seam.** The seam of a part is what the merge changed: the merged normal of each changed vertex and the faces that the merge hid. Two placements share a mesh only when every input of ADR 0027 and the seam are the same. A part that no merge touched has an empty seam and shares as before.
- **The merge hides the faces inside a seam**, as `ModelData.method2660` does: when one merge of two models pairs 3 or more vertices, a face whose three vertices are all paired is not drawn. `rs_lit` holds such a face with the alpha 0.
- **A pure module does the merge.** `formats/region_seam_merge.py` imports no `bpy`. `formats/lighting.light` takes the merged normals and the hidden faces beside the model.
- **The sources are the 2018 Old School client and the named revision 149 client.** The two agree on every rule of the spec. No second reader does the merge, so each expected value of a test comes from a client line ([ADR 0022](0022-the-region-import-checks-each-value-against-a-second-reader.md)).

The first three points and the last are decisions of the triage comment. The face hiding and the form of the seam in the mesh key are guesses of the Spec stage. The owner has not confirmed them.

## Rejected options

- **One mesh for each non-flat-shading placement.** Simple, but placements with equal seams, such as the pieces in the middle of a straight wall, would each get a mesh. With the seam in the key, region 48_50 has 348 parts with a seam and makes 67 more shared meshes than before.
- **The neighbours of a placement in the mesh key.** Two placements with equal seams from different neighbours would not share, for no gain.
- **The merge without the face hiding.** The import would draw faces that the client hides.
- **Taking a copy of the model for the merged light.** [ADR 0040](0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md) allows no new caller of the trusted copy, and a checked copy costs time. The normals go beside the model.

## Out of scope

- The merge with the level above, which needs the placements of level 1.
- The merge across the edge of a region, which needs the scenery of the neighbour regions.
