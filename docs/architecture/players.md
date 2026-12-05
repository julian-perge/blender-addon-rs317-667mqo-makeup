# Players

This file is the subsystem doc of players in the [architecture index](README.md): appearance, identity kits, worn items, equipment slots, the player collection and its rig, and paint order. The scripted calls `create_player`, `import_item`, `attach_to_joint` and `paint_in_client_order` are in [Scripted use](scripting.md).

## What it does now

A player is a collection with a lit body mesh, a mesh for a worn weapon and one for a worn shield, and one armature, the rig. The collection stores its appearance preset as JSON in `rs_appearance_preset` and an edit fingerprint in `rs_rig_hash`.

An appearance preset holds the body type, the twelve equipment values and the five colour choices. An equipment value is 0 for an empty slot, `kit id + 256` for an identity kit and `item id + 512` for a worn item. The Player Appearance panel edits the preset of the scene in `scene.rs_appearance`: a kit dropdown for each of the seven body parts, a Search button for an item in each slot, the covers toggles, five colour dropdowns and a Raw slots subpanel. A script gives a look (`formats/appearance_look.py`), and `look_preset` turns it into a preset with the rules of the panel.

Create Player reads the kits, the items and the models from the cache folder of the preferences, assembles the body, lights it with the player light, and builds the meshes and the rig. Create puts the rig 32 units to the right of every player mesh in the file. Update Player rebuilds an unedited player in place and keeps an edited player, with the update as a copy beside it. Duplicate Player rebuilds a copy from the stored preset and refuses an edited player. Selecting an object of a player loads its preset into the panel, unless the panel holds changes not applied to its player or settings tied to no player. Save Preset and Load Preset write and read a preset file, and Save Player writes a player to its own .blend.

Each mesh stores the lit colour of each face corner in `rs_lit`, which emission materials show. It also stores the index of each vertex and face in the joined model (`rs_vertex`, `rs_face`), and the render priority, face alpha, face colour, material slot and, when the model has them, the face skin of each face. The clip bakes, the fades and the RS Scene export read some of these attributes.

File > Import > RS Item (from cache) imports each worn model of one item as a model file. `scripting.import_item` builds the inventory model of an item, lit with the item light, with `build_mesh`.

## Where the code is

| File | Role |
| --- | --- |
| `formats/appearance.py` | Defines `Kit`, `WornItem`, `Palette`, the slots and the cover pairs. Gives the default look, the kit and worn models, the join (`merge`), the held equipment and the assembled body. |
| `formats/appearance_colours.py` | Names the choices of the five colour dropdowns in the order of the panel. |
| `formats/appearance_look.py` | Defines `Look` and turns it into an appearance preset (`look_preset`). |
| `formats/appearance_preset.py` | Defines `AppearancePreset` and reads and writes it as JSON, schema version 1. |
| `formats/item_model.py` | Builds the inventory model of an item and gives the item light. |
| `formats/item_wear.py` | Loads `data/item_wear.json`: the slot of each item, the slots that it hides and whether its worn models changed. |
| `formats/kit_names.py` | Names each identity kit from the style enums of the cache, and the hands and feet kits from `WIKI_NAMES`. |
| `formats/weapon_clips.py` | Loads `data/weapon_clips.json`: the stance and attack clips of each weapon. |
| `blender/appearance_preview.py` | Assembles and lights a preset, reads its textures, and builds a player mesh with its attributes and materials (`build_mesh`). |
| `blender/appearance_collection.py` | Builds, fingerprints, replaces, duplicates and removes a player collection, follows the selection, and holds the Create, Update, Duplicate and Load Player Settings operators. |
| `blender/appearance_extras.py` | Lifts what the user put into a player out of the old collection and links it into the rebuilt one. |
| `blender/appearance_files.py` | Holds Save Preset, Load Preset and Save Player. |
| `blender/appearance_items.py` | Holds the Search and Take Off operators of a slot. |
| `blender/appearance_paint_order.py` | Builds the Geometry Nodes modifier of paint order. |
| `blender/appearance_panel.py` | Draws the Player Appearance panel and its Raw slots subpanel. |
| `blender/appearance_props.py` | Defines `scene.rs_appearance`, its kit, cover and colour properties, and its conversion to and from a preset. |
| `blender/appearance_swatches.py` | Draws the colour icons of the colour dropdowns at the Brightness preference. |
| `blender/import_item.py` | Holds the File > Import operators of the worn models of one item. |

Players lean on modules of other subsystems, among them: `formats/cache_profile.py` and the kit and item decoders (`cache`, see [cache](cache.md)), `formats/lighting.py`, `formats/face_order.py`, `blender/face_materials.py` and `blender/mesh.py` ([models](models.md)), `formats/appearance_rig.py`, `blender/appearance_clip.py` and `blender/appearance_fades.py` (`animation`), `formats/chathead.py` (`npcs-and-effects`) and `blender/scripting.py` (`scripting`).

## Rules

Client sources are bytecode offsets in gamepack 149, from the research file named. "Section 8" is "Revision-149 worn item confirmation" in [charactercreator-cache430.md](../research/osrs-focus/charactercreator-cache430.md).

1. An equipment value of 256 to 511 is a kit and 512 or more is an item. The seven body part categories fill slots 8, 11, 4, 6, 9, 7 and 10. A female kit has the category of its body part plus 7 (`BODY_PART_SLOTS`, `FEMALE_CATEGORY_OFFSET`; `hu.l` and `hu.a`, section 8, "Player-composition call and female kits").
2. The default look takes, for each category, the selectable kit with the lowest id. A category with no selectable kit leaves its slot empty, so the female default has no jaw (`default_equipment`; `hu.a`, section 8). `tests/fixtures/appearance/reference.json` checks it against the client.
3. A kit model is its models joined, then its recolours, then its retextures (`kit_model`, `dressed_model`; `it.e` of gamepack 149: join at offsets 125 to 135, recolours at 104 to 119, retextures at 250 to 265, in [charactercreator-cache430.md](../research/osrs-focus/charactercreator-cache430.md), "2. Identity kits").
4. A worn model joins its first and second model, and the third only when the second exists. It moves down by the offset of the body type (y plus the offset), then takes the recolours and then the retextures (`item_model`; `iz.k`, section 8, "Worn-model assembly and readiness").
5. The body joins the parts of slots 0 to 11 in order. Then each of the five colour slots runs its primary pass and then its secondary pass. A choice past the end of a row changes nothing (`assemble_slots`; `hu.l`, section 8, "Player-composition call and female kits", and section 4 of the same file).
6. The join copies a vertex when a face first uses it and shares it with an earlier vertex at the same position (`merge`; `ModelData.java` 1059 to 1083 of the 2018 client, in [charactercreator-cache430.md](../research/osrs-focus/charactercreator-cache430.md), "3. PlayerComposition slots and assembly", not replayed for revision 149). Each face keeps its render priority ([render-priority.md](../research/render-priority.md), "Merged player models").
7. While a clip with held items plays, slot 5 takes the shield-hand value and slot 3 the weapon-hand value, when each is 0 or more (`held_equipment`; `hu.l` offsets 93 to 398 and 573 to 583).
8. The player light is `(64, 850, -30, -50, -30)`, applied once to the joined and recoloured body (`PLAYER_LIGHTING`, `assemble_lit`; `hu.l` offsets 279 to 292, [textured-light.md](../research/textured-light.md), "The player body").
9. A face whose third lit value is -2 (alpha 255, or a textured face of alpha 254) is not in the mesh. A face of an exact stack that the client paints over is not in the mesh. A face with third lit value -1 has its first lit value at all three corners (`build_mesh`; `ej.ae`, textured-light.md, "Drawing a face"; for the exact stack, [render-priority.md](../research/render-priority.md), "Draw order inside one model").
10. A plain face covers (256 - alpha) / 256 of its pixels, and a plain face of alpha 254 covers nothing. A textured face shows its texels times the light value over 128, with the texel alpha as its cover, and its face alpha does not count (`_alpha_material`, `_texture_material`; `ep.g`, `ep.m`, `ep.k` and `ep.c`, textured-light.md, "Drawing a face"). The three materials of `build_mesh` cull back faces (render-priority.md, "Skip and cull").
11. The paint order modifier gives each face a paint level from 0 to 17 by `formats.face_order.paint_levels` and moves it along its view ray to a depth that keeps that order (render-priority.md, "Draw order inside one model", steps 4 to 7, [ADR 0039](../adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md)).
12. The item light is `(ambient + 64, contrast + 768, -50, -10, -50)`. The inventory model is scaled by its resize over 128, rounded toward zero, when one of the three values is not 128, then recoloured and retextured (`item_lighting`, `inventory_model`; `iz.p` offsets 185 to 542, [item-light.md](../research/item-light.md)).
13. The slot of an item and the slots that it hides are `wearPos1`, `wearPos2` and `wearPos3` of cache 2757 of 2026, not of the client ([cache-2757-wear-positions.md](../research/cache-2757-wear-positions.md), sections 2 and 3). An item in slot 4 can empty slots 6 and 9, in slot 0 slots 8 and 11, and in slot 3 slots 9 and 5 (`COVER_PAIRS`).
14. The client cycles the skin colour only through choices 0 to 7 (`hu.n`, section 4 of charactercreator-cache430.md). The panel lists the eight normal tones from lightest to darkest, then choices 8 to 10 as Green, Black and White (`colour_choices`).
15. No cache holds a weapon to clip table. The client reads the stance clips from the appearance block of the server ([weapon-stance-sets.md](../research/weapon-stance-sets.md), sections 1 and 3).
16. Players have no chathead module. `WornItem` holds the head models of an item, opcodes 90 to 93 ([chatheads.md](../research/chatheads.md), "`iz.o` builds the item head"), and `Kit` the chathead models of a kit. `formats/chathead.py` (`npcs-and-effects`) builds the player chathead.

## Decisions in force

- [ADR 0013](../adr/0013-wear-positions-come-from-cache-2757.md): item slots and covers come from the wear positions of cache 2757. A hidden slot locks its toggle unless the worn models of the item changed.
- [ADR 0014](../adr/0014-weapon-clips-come-from-alter-then-the-plugin.md): weapon clips come from Alter's table, and the plugin fills only the weapons that Alter lacks.
- [ADR 0015](../adr/0015-a-player-collection-is-its-source-of-truth.md): the collection and its stored preset are the source of truth, and the fingerprint decides between a rebuild in place and a copy.
- [ADR 0017](../adr/0017-read-caches-directly-without-317-and-667-code.md): kits, items and models come straight from an OpenRS2 cache.
- [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md): a script gets a player from a look through `blender/scripting.py`, with the rules of the panel.
- [ADR 0032](../adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md): an item is lit with the item light. ADR 0036 replaces its point that a textured face or a face alpha of 254 or 255 is refused.
- [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md): textured faces and face alpha show as the client draws them.
- [ADR 0039](../adr/0039-a-scripted-player-paints-in-the-client-order-by-moving-each-face-along-its-view-ray.md): a scripted player paints in the client order through a modifier that moves each face along its view ray.

## Known limitations

- **Wear positions of 2026.** Whether each item had the same slot and hid the same slots in July 2017 is not verified. A toggle of an item whose worn models changed stays free, and the panel shows "Remodelled since 2017: check covers".
- **Weapon clips of 2024 and 2026.** A weapon that neither table lists gets the unarmed clips. See [players-weapon-clips-2017](../open-questions.md#players-weapon-clips-2017) and [players-weapon-attack-clip-order](../open-questions.md#players-weapon-attack-clip-order).
- **Kit names.** Some kit names come from a pairing order that is not checked against the client, and the hands and feet names are assigned in kit id order. A dropdown can show the wrong name for a kit. See [players-kit-name-order](../open-questions.md#players-kit-name-order) and [players-kit-wiki-names](../open-questions.md#players-kit-wiki-names).
- **Render types of joined parts.** `merge` keeps no stored render type, so a part with render type 2 or 3 is lit from its flat shading alone.
- **An item with no worn model.** The client skips such a slot. `item_model` refuses it, so Create Player or `create_player` fails with an error.
- **Paint order is for scripts only.** The panel adds no paint order modifier, so EEVEE shows a panel player with a depth test, and close faces of different priorities can fight. Update and Duplicate rebuild a player without the modifier.
- **Solid mode culling.** In Solid mode, Create, Update and Duplicate Player turn on back-face culling of the view, so the back faces of other objects in that view are hidden too.
- **Edited players.** Update keeps an edited player and builds a copy. Duplicate refuses it. No operator carries mesh edits to a rebuilt player.
- **Presets of another snapshot.** `from_preset` checks the client revision and the colour limits, not the snapshot. A kit or item id that the cache lacks fails only at Create or Update.
- **File > Import RS Item.** It refuses an item with retextures, imports every worn model id that is not -1 as its own object, and does not move it by the offset of the body type.
- **Not built.** Texture animation, and the stack model of an item (`countObj`).
