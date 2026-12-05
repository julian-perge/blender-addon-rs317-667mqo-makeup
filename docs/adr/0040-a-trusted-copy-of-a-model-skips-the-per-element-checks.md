# A trusted copy of a model skips the per-element checks

`Model.__post_init__` runs `check` on every construction ([ADR 0004](0004-a-model-checks-only-what-the-old-format-can-hold.md)). `dataclasses.replace` constructs, so each copy of a model checked the whole model again. A region import copies each model several times: for the recolour, for the light, for the move to its tile and for the faces that are set aside. In headless Blender 5.3.0 these four copies made 4,351 of the 4,752 `check` calls of region 48_50, and 5,768 of the 6,551 calls of region 50_53.

The owner decided on 2026-12-05: a copy that cannot change a count of the model skips the check, through one named function. Every other construction still checks.

## Decision

- **`formats.model.trusted_copy(model, **changes)` is the one function that copies a model without `check`.** No other code skips the check.
- **A trusted copy still checks the counts.** `check_counts` holds the tests of `check` that need no loop over the elements: the encoding and the profile, the maximum counts, the length of each per-face list, the length of `vertex_skins`, and the lengths of the lists of `new_data`. `check` runs `check_counts` first, and `trusted_copy` runs only `check_counts`. So a trusted caller that breaks a count is refused, at the cost of about 15 `len` calls.
- **A trusted copy skips the tests that loop over the elements:** the vertex indices of each face, the one-of-colour-or-texture rule, the 16-bit and 8-bit ranges, the texture records, the distance between consecutive vertices, and the texture triangle that each textured face of an old-format model needs.
- **Only the callers in the table below use `trusted_copy`.** A unit test reads every use of the identifier `trusted_copy` in `src/` (a call, an attribute, an import under another name, a use outside a function) and fails when a user is not in the table. It does not find a use through a string, such as `getattr`. A new caller needs a row here, with the reason why it is safe.
- **The rule covers the region import only.** The copies of the player and NPC paths stay checked (see the measurements).

## Trusted callers

| Caller | What the copy changes | Why the skipped tests cannot fail |
| --- | --- | --- |
| `recolour_model` in `formats/region_loc.py` | `face_colours`, `face_textures` and the colours of textured faces in `new_data` | Each new list is the old list with some values replaced, so no length changes. A value that was `None` stays `None`, because `None` equals no colour or texture to find. So each face keeps exactly one of a colour or a texture. A replacement value comes from a decoded definition, where it is an unsigned 16-bit value. The function refuses a retexture to 65535 before the copy. |
| `loc_light` in `formats/region_loc_light.py` | `vertices` and `faces` | Each vertex is moved, and each face keeps its three vertex indices, in the same or the reverse order. The copy goes to `lighting.light` and is dropped. The only test that a move can fail is the distance between consecutive vertices, which matters for encoding, and this copy is never encoded. |
| `_moved` in `blender/region_scenery.py` | `vertices` and `faces` | As for `loc_light`: one vertex in for one vertex out, and the same indices in each face. The copy becomes the stored data of an own mesh. A vertex that is too far from the one before it is no longer refused at import. The exporter builds a new model from the mesh and checks it, and `encode` checks again, so such a model is refused at export. |
| `set_aside_faces` in `formats/set_aside.py` | Every per-face list, and the two per-face lists of `new_data` | See the next section. |

`recolour_model` also serves `item_model.inventory_model` and `spot_effect.spot_effect_model`. The reason above does not depend on the caller, so those two calls are trusted with it.

### `set_aside_faces` removes faces

`set_aside_faces` builds one list, `keep`, of the indices of the faces that stay. It then builds each of these lists as `[values[i] for i in keep]`: `faces`, `face_colours`, `face_textures`, `face_alphas`, `render_priorities`, `face_texture_triangles`, `flat_shaded`, `face_skins` when the model has face skins, and `textured_face_colours` and `face_render_types` of `new_data` when the model has it. These are all the per-face lists of `Model` and `NewFormatData`: `check` names the same seven lists of `Model` and the same two of `NewFormatData`. So every per-face list has `len(keep)` entries, and entry `n` of each list belongs to the same source face. `check_counts` confirms the lengths on each call.

The vertices, the vertex skins, the texture triangles and the other fields of `new_data` are not changed. A face that stays keeps its vertex indices, its colour or texture, its texture triangle index and its render type, so each test on a face holds for the result when it held for the source. An old-format model needs a texture triangle for each textured face that names none, and the result has at most as many such faces as the source.

`set_aside_faces` has one caller, `model_to_object` in `blender/mesh.py`. The callers of `model_to_object` pass it these models:

- **The model import and the item import** pass a decoded model, which a construction has checked.
- **The scenery** passes a trusted copy of a checked model: the result of `recolour_model` for a shared mesh, and the result of `_moved` for an own mesh. The rows of those two callers in the table cover it.
- **Animation playback** passes every model of every part (`blender/animation.py`). `_part` in `animation/poses.py` decodes each model and then changes `face_colours` and `face_textures` in place, and no construction follows. Before this change, `set_aside_faces` was the check after those edits. The edits are safe without it: each new list is the old list with some values replaced, so every length stays and a `None` stays `None`, and `_pairs` in `animation/bundle.py` refuses a recolour or retexture value outside 0 to 65535.

The player and NPC builds do not reach `model_to_object`, so this change does not affect them.

Unit tests cover each path of `set_aside_faces`: an old-format model with face skins, one without, and a new-format model. Each test runs `check` on the result.

### `restore_faces` stays checked

`restore_faces` is the other copy in `formats/set_aside.py`. It is not trusted. Its faces come from data that is stored on the mesh, and the user can delete the vertices that such a face names. The check is what refuses that face. The function runs only on the export path, so the check costs a region import nothing.

## What still checks

Each decode, `appearance.merge`, the exporter, `encode`, `restore_faces` and every plain `dataclasses.replace` or `Model(...)`. That includes the copies that the measurements below left out.

## Measurements

Headless Blender 5.3.0 on the owner's machine, snapshot 430, on `main` before this change. The times of `check` are the sum over its calls, by the function that constructed the model.

| Caller | Region 48_50 | Region 50_53 |
| --- | --- | --- |
| `loc_light` | 1,498 calls, 336 ms | 2,056 calls, 744 ms |
| `set_aside_faces` | 1,498 calls, 328 ms | 2,056 calls, 733 ms |
| `_moved` | 1,154 calls, 187 ms | 1,294 calls, 262 ms |
| `recolour_model` | 201 calls, 100 ms | 362 calls, 261 ms |
| The four trusted callers together | 951 ms | 2,000 ms |
| Both constructions of a decode | 378 calls, 172 ms | 744 calls, 476 ms |
| `appearance.merge` | 20 calls, 28 ms | 36 calls, 62 ms |

The owner measured the whole import, best of three, for regions 48_50, 50_53 and 51_49: 4,532, 9,442 and 2,530 ms as committed, and 3,641, 7,425 and 2,163 ms with the four callers trusted. `scripts/check-region-import-time.py` repeats the comparison.

The player and NPC paths also copy a model: `dressed_model` and `item_model` in `formats/appearance.py` copy a single part, and `inventory_model` in `formats/item_model.py` copies for a resize.

| Scene | `check` in those copies | Whole build, best of three: checked, copies unchecked, checked again |
| --- | --- | --- |
| A player with six worn items | 7 calls, 2.4 ms | 54.5, 49.6 and 83.0 ms |
| A player with no items | 2 calls, 0.4 ms | 31.8, 24.2 and 17.7 ms |
| Five NPCs | 2 calls, 5.3 ms | 882, 768 and 791 ms |
| Six items | 0 calls (no item of the six has a resize) | 25.1, 31.2 and 31.5 ms |

The saving is 0.4 to 5.3 ms for a scene. Two runs of the same code differ by more than that, so the whole build shows no gain. A region import gains 0.4 to 2.0 seconds. The saving for a player or an NPC does not pay for another trusted caller, so those copies stay checked.

## Rejected options

- **No check on any construction.** It is the fastest (3,506, 6,882 and 2,062 ms), and a decode or an export of a wrong model would pass.
- **A flag on `Model` that turns the check off.** Every caller could set it, and nothing would list who does.
- **A copy with no check at all.** The count tests cost almost nothing, and they are the tests that a caller of this rule must not break.
- **Trust `restore_faces` too.** Its input is stored data that the user's edits can break.
- **Trust the second construction of a decode** (`formats.decode` sets the profile with `replace`). It would save 86 ms and 238 ms for the two regions. The owner's decision keeps each decode checked, so this needs the owner's decision.

## Consequences

- A model whose vertices are more than 16,383 game units apart after the move of `_moved` is refused at export, not at import.
- A new caller of `trusted_copy` fails `tests/unit/test_model_trusted_copy.py` until this record lists it.
