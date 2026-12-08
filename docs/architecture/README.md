# Architecture index

This file is the entry to the architecture docs of the extension. It states the layer rule, says where each kind of change belongs, and names every Python file under `src/rsps_toolkit/` with its subsystem and its role. Find the module in the module map, then read the doc of its subsystem.

## Layers

- `formats/`, `animation/` and `presets.py` never import `bpy`, `bmesh`, `gpu` or `mathutils`. Source: the code. The unit tests run with no `bpy` installed, so a module of these that a unit test imports fails there when it starts to import `bpy`. No test checks every module of the three.
- `blender/` holds every module that imports `bpy`, `bmesh`, `gpu` or `mathutils`. Source: the code.
- A module of `blender/` imports from `formats/`, `animation/` and `presets.py`. None of those three imports from `blender/`. `animation/` and `presets.py` import from `formats/`. `formats/` imports from `animation/` in one place, a type of `formats/appearance_rig.py` that only the type checker reads. Source: the code.
- The package `__init__.py` imports the Blender layer inside `register()`, so the package imports without `bpy`. Source: `test_package_imports_without_bpy` in [tests/unit/test_package.py](../../tests/unit/test_package.py).
- A script of another repo calls the functions of `blender/scripting.py` only. That module reads no preference and no panel state, and it works with the add-on not enabled. The script builds a look with `Look` of `formats/appearance_look.py`. Source: [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md).
- `blender/` is one flat folder. The modules of one feature share a name prefix: `appearance_` for the player, `region_` for regions and `npc_` for NPCs. Source: the code.
- The painters and the weighter read and write the stored game values of a mesh only through `blender/rs_layers.py`. Source: [ADR 0016](../adr/0016-painters-and-the-weighter-write-layers-through-rs-layers.md).
- Every operator, panel and property group reaches Blender through the `classes` tuple of its module, which `blender/__init__.py` registers. `blender/__init__.py` also registers the scene properties, the handlers, the menu entries and five viewport draw handlers. The draw handler of the texture triangle overlay is the exception: `blender/pmn_texturing.py` adds it when the user turns the overlay on, and `blender/__init__.py` only removes it. Source: the code.

## Where changes belong

| Change | Where it goes | Read first |
| --- | --- | --- |
| A new config decoder | A new module of `formats/` with `decode_<type>` and `read_<type>`, as `formats/spot_effect.py` has | [Add a config decoder](../../.agents/skills/add-config-decoder/SKILL.md) |
| How a group or a file is read from the cache | `formats/js5.py`. The kits, items, enums and models of a player go through `formats/cache_profile.py` | [ADR 0017](../adr/0017-read-caches-directly-without-317-and-667-code.md) |
| A field of a model, or the model check | `formats/model.py`, with the codec in `formats/old_format.py` or `formats/new_format.py` | [Model format references](../research/model-formats.md), [Add a model fixture](../../.agents/skills/add-model-fixture/SKILL.md) |
| How a model becomes a mesh, and a mesh a model | `blender/mesh.py` | [ADR 0005](../adr/0005-faces-that-repeat-a-vertex-stay-out-of-the-mesh.md), [ADR 0024](../adr/0024-model-to-object-shares-materials-through-a-dict-that-the-caller-owns.md) |
| How a game value is stored on a mesh | `blender/rs_layers.py`, and `blender/model_source.py` for the source fields of a new format model | [ADR 0016](../adr/0016-painters-and-the-weighter-write-layers-through-rs-layers.md), "Stored data survives the user's edits" in [Coding standards](../../CODING_STANDARDS.md) |
| How a face colour, a texture or a face alpha shows | `blender/face_materials.py` | [ADR 0036](../adr/0036-textured-faces-and-face-alpha-show-as-the-client-draws-them.md) |
| A texture triangle or the texture tool | `blender/texture_triangles.py` for the triangles, `blender/pmn_texturing.py` for the operators and the panel | [ADR 0008](../adr/0008-texture-triangles-are-what-export-writes.md) |
| A value of the client light | The light function and the player light: `formats/lighting.py`. The NPC light: `npc_lighting` in `formats/npc_definition.py`. The item light: `item_lighting` in `formats/item_model.py`. The widget light: `formats/chathead.py`. The spot effect light: `spot_effect_lighting` in `formats/spot_effect.py`. The terrain light: `formats/region_colours.py`. The loc light: `formats/region_loc_light.py` | [ADR 0027](../adr/0027-the-region-import-bakes-the-loc-light.md), [ADR 0032](../adr/0032-an-item-is-lit-with-the-item-light-of-the-client.md), [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md) |
| How a region is read | `formats/region.py` and the other `formats/region_*.py` modules | [Change region import](../../.agents/skills/change-region-import/SKILL.md) |
| How a region becomes objects, or a saved region | `blender/region_import.py`, `blender/region_terrain.py`, `blender/region_scenery.py` and `blender/region_files.py` | [Change region import](../../.agents/skills/change-region-import/SKILL.md), [ADR 0033](../adr/0033-a-saved-region-carries-a-key-and-a-stale-file-is-imported-again.md) |
| A kit, a colour, an item or a wear position of a player | The rule in `formats/appearance*.py`, `formats/item_wear.py` or `formats/kit_names.py`. The scene properties in `blender/appearance_props.py` | [ADR 0013](../adr/0013-wear-positions-come-from-cache-2757.md) |
| How a player is built or updated | `blender/appearance_preview.py` for the meshes, `blender/appearance_collection.py` for the collection and its operators | [ADR 0015](../adr/0015-a-player-collection-is-its-source-of-truth.md) |
| How a frame, a frame map or a sequence is read or posed | `animation/frames.py`, `animation/clip.py` and `animation/poses.py` | [Revision 149 animation](../research/osrs-149-animation.md) |
| How a clip is baked | `blender/appearance_clip.py`, with `blender/appearance_shape_keys.py` for shape keys and `blender/appearance_bone_action.py` for bone keys | [Run Blender tests](../../.agents/skills/run-blender-tests/SKILL.md) |
| An NPC, a chathead or a spot effect | The model and its light in `formats/npc_definition.py`, `formats/chathead.py` or `formats/spot_effect.py`. The collection in `blender/npc_collection.py`. The scripted entry in `blender/scripting.py` | [ADR 0025](../adr/0025-an-npc-is-created-and-baked-only.md), [ADR 0037](../adr/0037-a-spot-effect-is-an-npc-collection-that-plays-its-sequence-once.md), [ADR 0038](../adr/0038-a-chathead-is-an-npc-collection-lit-with-the-widget-light.md) |
| The export of a model file | `blender/export_model.py`. An export preset goes in `presets.py`. The drop transforms stay in `DROP_PARAMS` of the export operator | [ADR 0006](../adr/0006-export-writes-the-game-values-stored-at-import.md), [ADR 0007](../adr/0007-export-presets-stay-the-original-exporters.md), [ADR 0010](../adr/0010-export-writes-the-whole-selection-or-nothing.md) |
| The glTF export | `blender/export_gltf.py`, with its checks that need no Blender in `formats/attribute_list.py` and `formats/repeated_faces.py` | [ADR 0026](../adr/0026-the-gltf-page-draws-the-baked-client-light.md), [ADR 0028](../adr/0028-the-gltf-export-draws-a-named-colour-attribute.md) |
| A new operator or panel | A module of `blender/` with the prefix of its feature. Add the class to the `classes` tuple of the module, and a new module to `classes` in `blender/__init__.py` | [Run Blender tests](../../.agents/skills/run-blender-tests/SKILL.md) |
| A preference | `blender/preferences.py`. A function of `blender/scripting.py` takes the same value as an argument | [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md) |
| What a script of another repo may call | `blender/scripting.py` | [Scripting](scripting.md), [ADR 0031](../adr/0031-scripts-call-one-module-that-reads-no-preference.md) |
| What a scene fact measures | `blender/scene_facts.py`, with the function that a script calls in `blender/scripting.py` | [Scripting](scripting.md), [ADR 0042](../adr/0042-scene-facts-cast-rays-at-the-evaluated-scene-and-give-numbers.md) |
| A table that ships with the extension | A JSON file in `data/`, loaded by one module of `formats/` or `animation/`. A `scripts/generate-*.py` script writes it. The palette `data/revision149-palette.json` is the exception: `docs/research/osrs-focus/extract_palette.py` writes `revision149-palette.json` beside itself, and the file in `data/` is a copy of that file. `tests/unit/test_cache_profile.py` holds the copy in `data/` equal to the copy in `tests/fixtures/appearance/` | The docstring of the module that loads it |
| A game value that a painter or the weighter edits | `blender/painter.py` for render priorities and face skins, `blender/weighter.py` for vertex skins | [ADR 0016](../adr/0016-painters-and-the-weighter-write-layers-through-rs-layers.md) |

## Module map

Each row is one Python file under `src/rsps_toolkit/`. The subsystem is one of the eight below, or `package` for a file that belongs to no subsystem. A table of clips for one kind of actor belongs to the subsystem of that actor. Code that reads, poses or bakes a clip belongs to `animation`. A test compares this table with the files on disk, so a new, renamed or deleted module needs a change of its row in the same pull request.

| Module | Subsystem | Role |
| --- | --- | --- |
| `__init__.py` | package | Imports the Blender layer inside `register()` and drops the cached submodules first, so that the package imports without `bpy` and Reload Scripts loads edited code. |
| `animation/__init__.py` | animation | Holds only the docstring of the folder: game animation data and pose evaluation without Blender. |
| `animation/bundle.py` | animation | Loads and checks a version 1 animation bundle from a folder, and defines `Frame`, `FrameMap`, `Sequence` and the recipe types. |
| `animation/clip.py` | animation | Reads one revision 149 sequence from a clip folder or from the js5 cache, poses the vertices of a model at each frame, and loads the clip names. |
| `animation/frames.py` | animation | Decodes the revision 149 frame map, frame and sequence files, and gives the frame schedule of a sequence from the per-tick frame counter of the client. |
| `animation/label_fit.py` | animation | Fits one rotation, one uniform scale and one translation for each skin label of a posed frame, for a clip that plays on label bones. |
| `animation/poses.py` | animation | Compiles the parts of a bundle recipe into one asset and applies the transforms of a frame to its vertices in the integer arithmetic of the client. |
| `blender/__init__.py` | package | Registers every class, scene property, handler and menu entry of the extension and five viewport draw handlers, and removes them again. It also removes the draw handler that `blender/pmn_texturing.py` adds. |
| `blender/aether_materials.py` | models | Holds the Aether Material Engine panel and its operators, which tint and reset the material colours of the selected objects and warn of materials with no Principled BSDF. |
| `blender/animation.py` | animation | Builds the playback objects of an animation bundle, marks them as a presentation, and refuses a model export of a presentation. |
| `blender/appearance_bone_action.py` | animation | Writes a posed clip into an action that keys the joint bones and label bones of a rig, with the fade properties of the clip. |
| `blender/appearance_clip.py` | animation | Bakes a clip onto a player or an NPC as shape keys or as an NLA strip of bone keys, records the bake for Update Player, and holds the clip and weapon clip operators. |
| `blender/appearance_clip_cache.py` | animation | Gives a player clip of the cache by its sequence id, with its name and whether it holds items. |
| `blender/appearance_collection.py` | players | Builds, updates, duplicates and removes a player collection (the lit meshes, the rig and the stored preset), and holds the Create Player and Update Player operators. |
| `blender/appearance_contact_sheet.py` | animation | Renders the contact sheet of a player: one PNG with one column for each frame and one row for each view. |
| `blender/appearance_extras.py` | players | Finds what the user put into a player collection and carries it to the rebuilt player when Update Player runs. |
| `blender/appearance_fades.py` | animation | Groups the faces of a baked clip that fade alike and gives each group a material whose opacity follows a keyed property. |
| `blender/appearance_files.py` | players | Holds the operators that save and load an appearance preset file and that save a whole player to its own .blend. |
| `blender/appearance_held.py` | animation | Adds the objects and label bones for the items that a clip holds, and keys which hand objects each frame shows. |
| `blender/appearance_items.py` | players | Holds the operators that put an item into an equipment slot through a search popup and that clear a slot. |
| `blender/appearance_paint_order.py` | players | Builds the Geometry Nodes modifier that moves each face of a player along its view ray, so that a depth test shows the paint order of the client. |
| `blender/appearance_panel.py` | players | Draws the Player Appearance sidebar panel: the kits, the colours, the items, the actions and the weapon clip buttons. |
| `blender/appearance_pose.py` | animation | Reads the worn model back from the objects of a player, or assembles the held variant, and poses it through the frames of a clip. |
| `blender/appearance_preview.py` | players | Assembles the lit parts of a player from an appearance preset and the cache, and builds their meshes and materials. |
| `blender/appearance_props.py` | players | Defines the appearance properties of a scene with their kit, colour and item choices, and converts them to and from an `AppearancePreset`. |
| `blender/appearance_shape_keys.py` | animation | Writes a posed clip onto the mesh objects of a player as one shape key for each frame, and removes those keys again. |
| `blender/appearance_swatches.py` | players | Makes the square colour icons of the colour dropdowns at the Brightness preference. |
| `blender/axes.py` | models | Holds the matrix that changes game coordinates into Blender coordinates. Five modules of the player preview, the player collection, the held items and the baked clips import it. |
| `blender/export_gltf.py` | export | Holds the RS Scene (.glb) export operator: it copies the selected meshes and rigs, prepares the copies for an unlit page, and writes one clip for each action. |
| `blender/export_model.py` | export | Holds the model export operator: it checks the whole selection, applies an export preset or a drop transform (`DROP_PARAMS`), and writes the model files. |
| `blender/face_materials.py` | models | Creates one material for each face colour or texture ID with its face alpha, stores the game values on the material, and reads them back. |
| `blender/import_animation.py` | animation | Holds the operators and the sidebar panel that load an animation bundle and create its playback, with their scene properties. |
| `blender/import_item.py` | players | Holds the File > Import operators that import the worn models of one item from the cache. |
| `blender/import_model.py` | models | Holds the File > Import operator that decodes model files and makes an object from each. |
| `blender/materials.py` | models | Holds `MATERIALS`, the fixed list of material colours that the painters take their overlay colours from. |
| `blender/mesh.py` | models | Converts a `Model` to a Blender mesh object (`model_to_object`) and an object back to a `Model` (`object_to_model`). |
| `blender/model_source.py` | models | Stores the source fields of a new format model on the mesh, and refuses or warns when an edit breaks what export can preserve. |
| `blender/npc_collection.py` | npcs-and-effects | Builds an NPC collection (the lit mesh and its rig) from an NPC definition, and holds the Create NPC and Make Rig operators. |
| `blender/npc_panel.py` | npcs-and-effects | Draws the NPC sidebar panel and holds the operator behind its bake buttons. |
| `blender/painter.py` | models | Holds the render priority painter and the face skin painter: their operators, panels and viewport overlays, written through `rs_layers`. |
| `blender/pmn_texturing.py` | models | Holds the texture tool: its operators give faces a texture and a texture triangle, fit triangles to UV edits, add texture drivers, and draw the triangles in the viewport through a draw handler that the module adds itself. |
| `blender/preferences.py` | package | Defines the add-on preferences (the texture folder, the cache folder and the brightness) and finds texture PNG files in the texture folders. |
| `blender/region_files.py` | regions | Saves one imported region to its own .blend with the key of its import, and appends a saved region whose key still matches. |
| `blender/region_import.py` | regions | Imports one region of the cache into a collection (the level 0 terrain and scenery), reports the tiles, the scenery and the bridge tiles, and holds the File > Import operator. |
| `blender/region_scenery.py` | regions | Makes one object for each model that a level 0 placement shows, shares a mesh between placements with the same loc light inputs, and writes the loc light. |
| `blender/region_terrain.py` | regions | Builds the terrain mesh of a region with the lit colour at each face corner, and gives the Blender point of a tile. |
| `blender/render_style.py` | package | Holds the Make Render RS Style operator, which sets the render engine, a sun light, a sky world, Freestyle and the viewport shading of the scene. |
| `blender/rs_layers.py` | models | Reads and writes the game values that a mesh stores: render priorities, face skins, vertex skins, texture triangles, set-aside faces and the item import note. |
| `blender/scene_facts.py` | scripting | Computes the scene facts of one frame with rays against the evaluated scene: the visible share of a joint of an actor, the frame box of an actor and the enclosures of the camera. |
| `blender/scripting.py` | scripting | Holds the functions that a script of another repo calls to build regions, players, NPCs, items, spot effects, chatheads, clips and travel, and to read the scene facts. It reads no preference. |
| `blender/texture_triangles.py` | models | Adds, assigns, fits, prunes and checks the texture triangles of a mesh in a BMesh, and rebuilds the UV preview from them. |
| `blender/ui.py` | package | Draws the Model Exporter and Model Importer sidebar panel, and the notices for a presentation and for an object that an item import made. |
| `blender/upgrade_materials.py` | models | Holds the Upgrade RS Materials operator, which stores the game values on materials that the PMN tool made and gives their faces texture triangles. |
| `blender/weighter.py` | models | Holds the weighter: its operators give the selected vertices a body-part vertex skin label and mirror a half model, and it draws the labels in the viewport. |
| `formats/__init__.py` | models | Exports `decode` and `encode`, which pick the old or the new model format, with `Model`, the set-aside functions, `face_colour_to_rgb` and `texture_uvs`. |
| `formats/_stream.py` | cache | Reads big-endian values and smart values from cache data (`Reader`), and writes the vertex and face sections that both model formats share. |
| `formats/appearance.py` | players | Defines kits, worn items and the body palette, and assembles, recolours and merges the models of the twelve equipment slots into a player body. |
| `formats/appearance_colours.py` | players | Names the choices of the five player colours in the order that the panel lists them. |
| `formats/appearance_look.py` | players | Defines `Look`, the plain data that a script names to get a player, and turns it into an appearance preset with the rules of the panel. |
| `formats/appearance_preset.py` | players | Defines the versioned appearance preset (twelve equipment values, five colours and the cache identity) and reads and writes it as JSON. |
| `formats/appearance_rig.py` | animation | Derives a rest pose rig from the vertex skin labels of a model and the joints of its frame map. |
| `formats/attribute_list.py` | export | Parses the attribute fields of the RS Scene export and reports names that the export cannot write. |
| `formats/cache_profile.py` | cache | Finds the kits, the items, the style enums and the models of one revision 149 cache, assembles a preset into models, and keeps one shared profile for each cache folder. |
| `formats/chathead.py` | npcs-and-effects | Builds the chathead model of a player and of an NPC as the client builds it for a dialogue box, and holds the widget light. |
| `formats/colour.py` | models | Converts a 16-bit face colour to RGB at a brightness, and holds the conversion of the original exporter from RGB back to a face colour. |
| `formats/enum_definition.py` | cache | Decodes an enum definition and refuses an unknown opcode. |
| `formats/face_order.py` | models | Gives the faces of a model that an exactly stacked face does not paint over, and the paint level of each face. |
| `formats/floor_definition.py` | cache | Decodes and reads the underlay and overlay definitions, with the HSL values that the client derives from their colours. |
| `formats/item_definition.py` | cache | Decodes an item definition and refuses an unknown opcode. |
| `formats/item_model.py` | players | Builds the inventory model of an item as the client builds it, and gives the item light. |
| `formats/item_wear.py` | players | Loads `data/item_wear.json`: the equipment slot of each worn item and the equipment slots that it hides. |
| `formats/js5.py` | cache | Reads groups and files from a js5 disk cache: the sectors, the container, the XTEA decryption, the reference table and the name hash. |
| `formats/kit_definition.py` | cache | Decodes an identity kit definition and refuses an unknown opcode. |
| `formats/kit_names.py` | players | Gives each identity kit the name of the style that uses its model in the style enums of the cache. |
| `formats/lighting.py` | models | Computes the per-vertex model light of the client (`light`), holds the player light values, and joins the face render types of merged models. |
| `formats/loc_definition.py` | cache | Decodes and reads a loc definition and refuses an unknown opcode. |
| `formats/model.py` | models | Defines `Model`, its vertices, faces and encodings, and the model check that raises `InvalidModelError`. |
| `formats/new_format.py` | models | Decodes and encodes the new model format of revision 149 with its raw source fields. |
| `formats/npc_clips.py` | npcs-and-effects | Loads `data/npc_clips.json`: the attack, flinch and death clips of each NPC id, in the order of the panel buttons. |
| `formats/npc_definition.py` | npcs-and-effects | Decodes and reads an NPC definition, and gives the model, the light values and the scale of the NPC. |
| `formats/old_format.py` | models | Decodes and encodes the old model format. |
| `formats/region.py` | regions | Reads one region of the cache: the terrain of the region and its eight neighbours, the landscape placements with their keys, and the ground height. |
| `formats/region_colours.py` | regions | Computes the lit colours at the corners of a level 0 terrain tile from the underlays, the overlays, the scene light and the loc shadows. |
| `formats/region_contour.py` | regions | Decides whether a placement shares the mesh of its loc model, and gives the vertices of a placement that needs its own. |
| `formats/region_light.py` | regions | Computes the loc shadows that the level 0 placements take away from the terrain light. |
| `formats/region_loc.py` | regions | Picks the model that a loc placement shows, and applies the recolours and retextures of a definition to a model. |
| `formats/region_loc_light.py` | regions | Computes the loc light of one part of a placement: the lit corner colours that the client draws it with. |
| `formats/region_placement.py` | regions | Places each level 0 placement of a region: its slot, its parts, its position and the transform that its object needs. |
| `formats/region_seam_merge.py` | regions | Does the seam normal merge: adds the vertex normals of touching non-flat-shading locs to their common vertices, in the order of the client's scene walk. |
| `formats/region_shapes.py` | regions | Gives the triangles of one terrain tile for its shape and rotation. |
| `formats/repeated_faces.py` | export | Finds the faces that use the same vertices as an earlier face, which the RS Scene export gives vertices of their own. |
| `formats/set_aside.py` | models | Takes the faces that repeat a vertex out of a model and puts them back at export. |
| `formats/spot_effect.py` | npcs-and-effects | Decodes and reads a spot effect, and gives its model, its light values and its scale. |
| `formats/sprite.py` | cache | Decodes the frames of a sprite group and gives the pixels of a frame on its canvas. |
| `formats/texture.py` | cache | Decodes and reads the texture definitions and makes the pixels of a texture from its sprites. |
| `formats/texture_uvs.py` | models | Computes the texture coordinates that a texture triangle gives a face, and fits a texture triangle to given coordinates. |
| `formats/travel.py` | animation | Gives the frame at which an actor that walks or runs from point to point is at each point. |
| `formats/weapon_clips.py` | players | Loads `data/weapon_clips.json`: the stand, walk, run and attack clips of each weapon. |
| `presets.py` | export | Holds the export presets, `detect_model_type` and the body-part label table `BODY_PARTS`, from which `MIRRORED_LABELS` is derived. |

## Subsystem docs

A test reads this table: a row whose doc is a link must lead to a file with the five headings "What it does now", "Where the code is", "Rules", "Decisions in force" and "Known limitations".

| Subsystem | Covers | Doc |
| --- | --- | --- |
| cache | The js5 store, cache profiles, definition decoders and keys | [`docs/architecture/cache.md`](cache.md) |
| models | The model formats, the model check, colour, light and materials | [`docs/architecture/models.md`](models.md) |
| regions | Terrain, scenery, the loc light and saved regions | [`docs/architecture/regions.md`](regions.md) |
| players | Appearance, kits, items and wear positions | [`docs/architecture/players.md`](players.md) |
| npcs-and-effects | NPCs, chatheads and spot effects | [`docs/architecture/npcs-and-effects.md`](npcs-and-effects.md) |
| animation | Frames, frame maps, clips and shape keys | [`docs/architecture/animation.md`](animation.md) |
| export | The game formats and glTF | [`docs/architecture/export.md`](export.md) |
| scripting | `blender/scripting.py`, the one entry for scripts of other repos | [`docs/architecture/scripting.md`](scripting.md) |
