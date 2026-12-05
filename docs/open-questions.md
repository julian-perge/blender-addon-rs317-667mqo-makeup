# Open questions

This register lists each claim about the game, the client or a file format that the code in `src/` relies on and that no source confirms. [CODING_STANDARDS.md](../CODING_STANDARDS.md) says that such a claim stays marked as unverified. The register adds what the code does meanwhile and what would settle the claim.

An entry is a heading with an id, then three lines:

- `Unknown:` says what is not known.
- `Meanwhile:` says what the code does until it is known, and names each file that holds a mark.
- `Settles:` says which source would answer the question. A lead is a finding that is not yet proof.

An id starts with the name of its section. The sections are the eight subsystems. A section with no entry says so in one line.

A mark is text in `src/` that says a claim was not checked against a source. It is a comment or a docstring of a Python file, or a note of a shipped data file, which is a JSON file. A mark names its entry as `docs/open-questions.md#<id>`, on the line where the mark starts or on one of the next 3 lines. A note of a data file is one line, so its pointer is in the note itself. When a generator in `scripts/` writes the data file, the text of the generator has the same pointer.

A mark is found by one of these phrases, in any letter case: `unverified`, `not verified`, `not been verified`, `never verified`, `not checked`, `not been checked`, `never checked`, `not confirmed`, `not been confirmed`, `never confirmed` and `an inference`. A phrase can wrap onto the next line. Text in `src/` that means something else uses other words.

`tests/unit/test_docs_open_questions.py` reads each Python file and each JSON file under `src/` and checks both directions. Each mark names an entry. Each pointer names an entry that exists. Each entry has its three lines, is named by a mark, and names the file of each mark that points to it.

When a source settles a question, cite the source in the code, remove the mark and its pointer, and delete the entry.

## cache

No open question.

## models

### models-texture-record-kinds

Unknown: Whether the revision 149 client reads only the texture records of kind 0 (texture render type 0) as a texture triangle that names three vertices, and what the words of the other kinds mean.

Meanwhile: The code reads only a kind 0 record as vertex numbers. It keeps the words of the other kinds as the file gives them, and a face that uses such a record gets the UVs of its own corners. The marks are in `src/rsps_toolkit/formats/model.py`, `src/rsps_toolkit/formats/texture_uvs.py`, `src/rsps_toolkit/blender/model_source.py`, `src/rsps_toolkit/blender/rs_layers.py` and `src/rsps_toolkit/blender/texture_triangles.py`.

Settles: The method `ModelData.light` (`dv.ae`) of gamepack 149, read with `javap`, and the client code that reads the words of the other kinds. Lead: the revision 170 client copies only kind 0 records (`ModelData.java` lines 1559 to 1590), and the named source of revision 149 has the same two tests on `textureRenderTypes` in `ModelData.light` (read on 2026-12-05). The named source is not proof until `javap` confirms the field ([named client source](../scripts/named-client/README.md)).

### models-new-format-field-changes

Unknown: Whether the revision 149 client changes the raw fields of a new-format model (FF FF) before it draws the model.

Meanwhile: `src/rsps_toolkit/formats/new_format.py` reads the fields in the layout of `tests/fixtures/models/osrs149/README.md` and keeps them as the file gives them.

Settles: The model decoder of the class `ModelData` (`dv`) in gamepack 149, and each method that changes its fields before `ModelData.light` (`dv.ae`). Start with `uv run scripts/lookup-client.py ModelData`.

### models-render-type-shading

Unknown: What the revision 149 client does when the face render type of a face of a new-format model changes, and whether render types 1 and 3 are both flat.

Meanwhile: `src/rsps_toolkit/blender/mesh.py` takes render types 1 and 3 as flat. It refuses an export when the flat or smooth shading of a face no longer matches its source render type, and it never writes a render type from the shading ([ADR 0012](adr/0012-newer-models-refuse-unestablished-edits.md)).

Settles: The method `ModelData.light` (`dv.ae`) of gamepack 149, which lights each face by its render type. Lead: the entry "Face render type" of [GLOSSARY.md](../GLOSSARY.md) gives the reading of the 2018 client.

### models-pmn-material-alpha

Unknown: Whether the PMN tool stores a face alpha in the Alpha input of the shader of a blended material as `(255 - alpha) / 255`.

Meanwhile: `src/rsps_toolkit/blender/upgrade_materials.py` reads the face alpha of a blended material with this formula, which comes from the removed importers.

Settles: A model that the PMN tool exported with known face alphas ([issue 32](https://github.com/julian-perge/blender-addon-rs317-667mqo-makeup/issues/32)).

### models-texture-png-transparency

Unknown: Which texels of a texture PNG file the client draws see-through.

Meanwhile: `src/rsps_toolkit/blender/face_materials.py` links the alpha channel of every texture image to the material. Only the alpha of an image from `texture_image` follows the client.

Settles: The pixels of the same texture decoded from the cache (`formats.texture.texture_pixels`), compared with the alpha channel of the PNG file. The client draws no pixel of value 0 of a texture that is not opaque (`Graphics3D.java` lines 2182 to 2190 of the 2018 client).

## regions

### regions-revision-149-rules

Unknown: Whether the revision 149 client applies the rules of the 2018 Old School client (revision 170) for the model that a loc placement shows, its transform, its contour, its loc shadow and its loc light.

Meanwhile: The region import follows the 2018 client, as the specs of issues 35 and 105 list the rules, and the rules have no second reader. The marks are in `src/rsps_toolkit/formats/region_loc.py`, `src/rsps_toolkit/formats/region_placement.py`, `src/rsps_toolkit/formats/region_contour.py`, `src/rsps_toolkit/formats/region_light.py` and `src/rsps_toolkit/formats/region_loc_light.py`. The seam normal merge of `src/rsps_toolkit/formats/region_seam_merge.py` is not part of this question: [spec 138](../spec/138-seam-normal-merge.md) read its rules in the named source of revision 149 too, and the two clients agree. `javap` has not confirmed the named source for these methods.

Settles: The same methods in gamepack 149: the classes `ObjectComposition`, `ModelData`, `Model` and `Region`, and the method `PacketBuffer.addObject`. Find each with `uv run scripts/lookup-client.py <name>`, and confirm it with `javap`.

## players

### players-kit-name-order

Unknown: Whether the client pairs the identity kits and the styles of a body part category in ascending order, kit id against style key, where no model decides the pair.

Meanwhile: `load_kit_names` in `src/rsps_toolkit/formats/kit_names.py` pairs the leftover kits and styles in this order. Its only check is that the order agrees with the model rule for every kit that both rules name.

Settles: The client script of the makeover interface that reads the style enums of `STYLE_ENUMS`, or the makeover interface of the game with the kit id of each style noted.

### players-kit-wiki-names

Unknown: Which of the two selectable kits of each hands and feet category (4, 6, 11 and 13) has which name in the makeover interface.

Meanwhile: `WIKI_NAMES` in `src/rsps_toolkit/formats/kit_names.py` gives the two names from the makeover images of the OSRS wiki to the two kits in ascending kit id order. No style enum covers these categories.

Settles: The model of each of these kits, compared with the makeover images of the OSRS wiki or with the makeover interface of the game.

### players-weapon-clips-2017

Unknown: Whether the game gave each weapon the same stance clips and attack clips in July 2017 as the tables of 2024 and 2026 give it.

Meanwhile: `src/rsps_toolkit/formats/weapon_clips.py` reads `src/rsps_toolkit/data/weapon_clips.json`, which `scripts/generate-weapon-clips.py` writes from the two tables ([ADR 0014](adr/0014-weapon-clips-come-from-alter-then-the-plugin.md)). The note in the header of the data file has a mark for the items that the two tables give different clips, because nobody compared them with snapshot 430.

Settles: A record of the appearance blocks that a server of 2017 sent, or a weapon table of a server of 2017. The client cannot settle it, because no cache holds a weapon to clip table ([weapon stance sets](research/weapon-stance-sets.md), sections 1 and 3).

### players-weapon-attack-clip-order

Unknown: Whether the four attack clips of Alter's table are the clips of the four combat style buttons of the game, in the order of the buttons.

Meanwhile: `src/rsps_toolkit/formats/weapon_clips.py` numbers the four clips as the style buttons in order, then the block clip. The note in the header of `src/rsps_toolkit/data/weapon_clips.json` states the same order. The reading fits the whip and the 2h sword ([ADR 0014](adr/0014-weapon-clips-come-from-alter-then-the-plugin.md)).

Settles: The code of Alter that uses the four fields for the combat styles, or the combat options of more weapons in the game compared with their clips.

## npcs-and-effects

### npcs-and-effects-npc-clips-2017

Unknown: Whether each attack, flinch and death clip that the AnotherScape models mod gives an NPC id was the clip of that NPC in July 2017.

Meanwhile: `src/rsps_toolkit/formats/npc_clips.py` reads `src/rsps_toolkit/data/npc_clips.json`, which `scripts/generate-npc-clips.py` writes from the mod and snapshot 430. The note in the header of the data file has the mark for every clip. The mod reads a current cache ([ADR 0030](adr/0030-npc-clips-come-from-the-anotherscape-models-mod.md)).

Settles: A source of 2017 that names the sequences of each NPC, such as a server table, or a check of each clip by eye, as the owner did for the green dragon 260 and the giant spider 2477.

## animation

### animation-client-tick-length

Unknown: Whether one client tick of revision 149 lasts 20 ms, as the clock of revision 1 does.

Meanwhile: `src/rsps_toolkit/blender/appearance_clip.py` sets `CLIP_FPS` to 50, so one Blender frame is one client tick. The docstring of `bake_clip` in `src/rsps_toolkit/blender/scripting.py` states the same tick.

Settles: The main loop of the class `client` in gamepack 149, and the delay that it passes to its timer for each cycle. Lead: the 2018 source has a client cycle of 20 ms ([glTF export research](research/82-gltf-export.md)).

### animation-run-speed

Unknown: Whether a run moves an actor 2 tiles in 0.6 seconds.

Meanwhile: `src/rsps_toolkit/formats/travel.py` sets `RUN_FRAMES_PER_TILE` to 15 from general knowledge of the game.

Settles: A statement of the owner, as issue 170 has for the walk speed, or a run in the game timed over a known number of tiles. The movement code of the client does not settle it, because the client speeds an actor up when it is behind ([ADR 0035](adr/0035-travel-keys-one-tile-in-30-frames.md)).

## export

No open question.

## scripting

No open question.
