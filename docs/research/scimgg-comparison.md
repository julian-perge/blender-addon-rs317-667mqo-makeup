# Comparison with Scim.GG: what to change in this repo

Research of 2026-12-04. It compares this repo at commit `56d36b3` with Scim.GG (`scimgg/scimgg`, MIT, a browser combat simulator for Old School RuneScape) at commit `5615505`. It recommends changes and proposes a docs layout. It changes no code, and every recommendation is a choice for the owner. Since 2026-12-05 the pull request of this report also adds five task guides in `.agents/skills/`, moves the hand-made motion runbook there, and replaces `docs/agents/workflow.md` and `issue-tracker.md` with a `## Process` section in `AGENTS.md` and four process guides.

Paths that end in `.ts` name files of Scim.GG, and so do paths that a sentence gives as Scim.GG's. All other paths name files of this repo.

## Summary

The rendering rules of the two repos already agree. Both use the same client light values, the same face sentinels and the same loc light formula, and this repo's sources are stricter. Scim.GG is fast in the browser because of a trimmed cache held in memory, IndexedDB and geometry that stays on the GPU. None of that applies to a Blender extension.

What does apply is how Scim.GG makes the work repeatable. The cache is pinned and fetched by one command, the docs describe each subsystem as it is now, the agent file states the rules of each area, and tests enforce the doc rules. Those four things are what this repo lacks, and each one costs sessions time here.

Recommendations, in the order of what they save:

| # | Change | What it saves | Evidence | Size |
| --- | --- | --- | --- | --- |
| 1 | Pin snapshot 430 in the repo and fetch it with one script. One function finds the cache, and one test marker skips without it. | 173 tests that skip in every checkout without a local cache, and every session that cannot read real data | [Cache](#1-a-pinned-cache-that-one-command-fetches) | Small |
| 2 | Rewrite `AGENTS.md` as the rules of each area, with one reference file behind it. | About 80 KB of reading before a feature session, against 15 to 20 KB | [Layout](#the-layout) | Medium, docs only |
| 3 | One current-state doc per subsystem in `docs/architecture/`. | Reading a chain of seven ADRs to learn what region import does today | [Layout](#the-layout) | Medium, in steps |
| 4 | One command that prints a definition, a model or a group by id. | A new probe script in each session that needs to look at cache data | [Inspection](#2-one-command-to-look-at-cache-data) | Small |
| 5 | Remember the terrain noise, and stop checking a model again on each internal copy. | The Python part of one region import falls from 2.9 s to between 1.1 and 2.2 s. In Blender the whole import of region 48_50 falls from 4.7 s to 3.3 s | [Speed](#3-three-measured-hot-spots) | Small, and one design choice |
| 6 | A `.ignore` file for search tools. | Search hits inside 200 fixture files that each hold a line over 5,000 characters | [Search](#4-keep-searches-out-of-fixtures) | Tiny |
| 7 | Task guides in `.agents/skills/`, and the workflow of this repo as skills of its own. | Procedures that each session works out again, and 17 KB of workflow rules that were written for a tool that serves every repo | [Layout](#task-guides) | Small each |
| 8 | Tests that enforce the doc rules. | Docs that drift: 7 dead links, a module map that names 10 of 97 Python files | [Guards](#5-tests-that-keep-the-docs-true) | Small |
| 9 | A register of open questions. | About 110 lines that mark a claim as unverified, spread over code, research, ADRs and specs | [Layout](#facts-and-open-questions) | Medium |
| 10 | Build the seam normal merge of touching locs, with Scim.GG as a second reading. | A visible lighting seam that ADR 0027 left for a follow-up issue | [Rendering](#6-rendering-gaps) | Medium |

## What was compared, and the limits

- Both repos were read in full where they overlap: cache reading, definition decoders, models, colour and light, regions, animation, tests, tooling and agent docs.
- The measurements ran in a Linux cloud container, with snapshot 430 downloaded from OpenRS2. The scripts were scratch files and are not in the repo.
- Blender is not installed there. No Blender test ran, and no time inside Blender was measured. The region timings below cover the Python that runs before Blender builds objects, with `bpy` replaced by a stand-in. A later run in headless Blender on the owner's machine measured the whole import (see [Speed](#3-three-measured-hot-spots)).
- Both clones are shallow. The history of Scim.GG's agent docs is not visible, so this report describes its layout as it stands and does not say how it got there.
- The source of the `agent-skills` commands was not readable. The first version of the layout therefore left every file that those commands may read where it was. The source of agent-skills 0.20.0 now settles what they read: the `agent-skills` CLI reads `docs/agents/workflow.md` and the `## Workflow` block of `AGENTS.md` or `CLAUDE.md`, and it names the first of `CODING_STANDARDS.md`, `AGENTS.md` and `CLAUDE.md` as the standard. It reads no other file of `docs/agents/`. The `/agent-skills:setup-workflow` command also checks and rewrites `docs/agents/issue-tracker.md`.
- The first versions of this report were reviewed under the rules of `docs/agents/workflow.md` on `main`: one task issue for each pull request, and a review decision comment, without which `agent-skills land` refuses to merge.
- On 2026-12-05 the owner decided that this repo moves from the `agent-skills` workflow to skills of its own in `.agents/skills/`. The layout and the order below follow that decision. The pull request of this report makes the move, as [The workflow file](#the-workflow-file) describes.

## Why Scim.GG loads fast and draws right

| What it does | Where | Does it apply here |
| --- | --- | --- |
| Ships a trimmed cache: it runs its own loaders over the ids the app uses, records each group read, and writes a smaller cache that is still a valid dat2 and idx set | `scripts/trim-cache.ts`, `src/rs/cache/store/TracingStore.ts` | The trim does not. The trace does, as a way to build fixtures (see [Inspection](#2-one-command-to-look-at-cache-data)) |
| Holds the whole cache in memory and keeps it in IndexedDB between visits | `src/cache/CacheStorage.ts` | No. Reads of the cache cost tens of milliseconds here |
| Keeps each decoded definition in a map by id | `src/rs/config/TypeLoader.ts:37` | Partly. `CacheProfile` already keeps catalogs. See [Speed](#3-three-measured-hot-spots) |
| Lights a player with ambient 64, contrast 850 and the direction (-30, -50, -30) | `src/rs/model/PlayerModelLoader.ts:140-142` | Already equal: `formats/lighting.py:19` |
| Lights a loc with its own ambient plus 64, its own contrast plus 768 and the direction (-50, -10, -50) | `src/rs/config/loctype/LocModelLoader.ts:378-384` | Already equal: `formats/region_loc_light.py` |
| Merges the normals of touching locs before it lights them | `src/rs/model/ModelData.ts:280-390`, `src/render/environment/staticLocNormals.ts:169-241` | Not built here. See [Rendering](#6-rendering-gaps) |
| Reads the definition formats of build 242 behind revision checks | `src/rs/config/loctype/LocType.ts:341-377` and others | Only when this repo reads a newer cache than snapshot 430 |

Scim.GG's decoders are a port of rs-map-viewer and RuneLite, as its `THIRD_PARTY_NOTICES.md` says. This repo reads the client itself and checks each decoder against a second reader, which is the stronger position. Two things in Scim.GG are weaker and must not be copied: its NPC, loc and spot effect decoders log an unknown opcode and go on, and its type loader keeps a definition that failed halfway through its decode.

## Where sessions lose time here

### A checkout cannot run the tests that read the cache

Tests that read snapshot 430 skip unless `RSPS_SNAPSHOT_430_CACHE` names a local folder. The repo names OpenRS2 as the source and holds no command that fetches the cache. The same skip rule is written again in 11 test files.

- 23 unit test cases skip without the cache. With it, the unit suite goes from `2153 passed, 35 skipped` to `2176 passed, 12 skipped`. The other 12 skips have other causes.
- 105 of the 844 Blender test functions need the cache, and they collect as 150 of the 1,296 Blender tests: all 51 of `test_npc.py`, 27 of 85 in `test_region_import.py`, 23 of 77 in `test_scripting.py`, 3 of 97 in `test_appearance_clip.py` and 1 of 12 in `test_region_files.py`. These were counted later, by collecting the tests in Blender with `RSPS_SNAPSHOT_430_CACHE` unset. The region fixtures hold the loc definitions and not the models of those locs, so a test that builds scenery needs the cache.
- A cloud session, a new worktree and a new contributor all start in that state, and none of them can look at real data.

The download takes 11 seconds, and the `main_file_cache.dat2` it gives has the SHA-256 that the files in `src/rsps_toolkit/data/` already record.

### The docs are ordered by issue and by decision, not by subsystem

- A feature session is told to read `AGENTS.md` (3 KB), the workflow (17 KB), the architecture doc (3.5 KB), the coding standards (2.9 KB), the glossary (22 KB), the testing doc (4.7 KB), the model format findings (24 KB) and the ADRs of its area. That is about 80 KB before it opens a source file. A Scim.GG session reads `AGENTS.md` (9.7 KB), one section of a 24 KB reference and one task guide of 3 to 9 KB.
- No doc says what a subsystem does today. To learn the current region import, a session reads ADR 0017, then 0022, 0023, 0024, 0027, 0033 and 0034, several of which amend earlier ones, and then the specs.
- `docs/agents/architecture.md` describes the modules "as the modules stand on 2026-11-09" and names 10 of the 97 Python files under `src/rsps_toolkit/`. It says nothing about the cache reader, cache profiles, NPCs, animation, scripting or the glTF export.
- Rules that every area needs have no single home. The axis rule is in `blender/axes.py` and in `docs/animation-workflow.md`. The index and group numbers of the cache are constants in many modules, and `CONFIG_INDEX = 2` is defined in four of them.
- Research files are named partly by issue (`82-gltf-export.md`, 135 KB) and partly by topic, so a search by subject misses some.

### Nothing prints cache data by id

The repo has generators and one round-trip script, and no command that answers "what does NPC 3127 hold" or "which groups does this region read". A session that needs the answer writes a probe. The region measurements of `docs/research/region-48-50.md` came from such a probe, and that doc says it is not in the repo.

### Docs point outside the repo

- 204 references name a `<scratch folder ...>`, 182 of them (on 98 lines) in `82-gltf-export.md`. 19 of the 204 name one of 15 dated folders, and 185 name no folder. 26 live docs name material that exists only on the owner's machine.
- 29 pointers have the form `git show <sha>:<path>` and name two commits, 17 of them outside `spec/old/` and `tasks/old/`. A shallow clone, which is what a cloud session gets, holds neither.
- 7 of 451 relative links are dead, all of them in `tasks/old/`.

A session cannot tell from such a pointer that its target is absent until it has tried.

### What the repo already measured

`docs/ideas/named-client-source.md` counted about 300 read calls on the client jar and about 1,950 on the add-on's own Python and tests between 2026-11-04 and 2026-11-18. The named client source dealt with the first number. The second number is the larger one, and it is the cost of finding where things are in this repo, which is what the layout below is for.

## Recommendations

### 1. A pinned cache that one command fetches

Scim.GG's pattern has four parts, and all four are small:

- **A pin in the repo.** `scripts/pinnedCache.ts:39-50` holds the OpenRS2 id, the build, the size and the SHA-256 of `disk.zip`. For this repo: id 430, build 149, `disk.zip` of 39,546,930 bytes with SHA-256 `5dfd3dc88b49b5e0269267c88b68bbb8d57c5a7539e49a97c564daa8e40ae7d8`, and `keys.zip` of 210,296 bytes with SHA-256 `cbcdaa63ad8a8fdf125835b93894cc52056471849b316f6cf797cdea3792e796`. Both come from `https://archive.openrs2.org/caches/runescape/430/`.
- **A fetch script.** `scripts/setup.ts`, with `scripts/fetch-cache.ts`, downloads, checks the size and then the hash, deletes a download that fails the check but never a file that was already in place, and moves the result into place in one rename. `--check` uses no network, lists what is missing and exits 1. Here a `scripts/fetch-cache.py` would unpack `cache/` and `keys/` side by side into a git-ignored folder, which is the layout `formats/region.py` already expects.
- **One function that finds the cache.** `src/test/helpers/real-cache.ts` looks at an environment variable, then at the nearest cache folder at or above the working folder, then at the main checkout through `git rev-parse --git-common-dir`. The last step lets every worktree share one copy, and this repo's workflow uses worktrees.
- **One skip rule.** A skip prints one line that names the command that fixes it. `SCIM_REQUIRE_REAL_CACHE=1` turns each skip into a failure, so a run that claims cache coverage cannot pass by skipping. Here that is one marker in `tests/conftest.py` in place of 11 copies, and a variable such as `RSPS_REQUIRE_CACHE=1` for the push hook.

The game cache stays out of the repo, as it does in Scim.GG (`docs/legal/data-provenance.md`). The script only fetches what OpenRS2 publishes.

### 2. One command to look at cache data

A `scripts/cache.py` with a few subcommands would replace most probe scripts: `npc <id>`, `loc <id>`, `item <id>`, `sequence <id>`, `model <id>` (counts, flags and the faces that carry a sentinel), `region <x> <y>` (the placements and the models they need) and `group <index> <group>`. Each prints the decoded fields with the decoder that the add-on uses.

Scim.GG's version of this idea is a set of drivers that print a verdict and exit with a status, such as `scripts/verify-equipment-params.ts`. Its `TracingStore` adds one more use: wrap the store, run a real operation, and get the exact list of groups that the operation read. Here a `--trace` option on the `region` subcommand would list the groups to copy into a fixture, so that a scenery test no longer needs the whole cache. `scripts/extract-config-fixtures.py` does this today for a fixed list of kits, enums and NPCs.

### 3. Three measured hot spots

The Python part of a real region import, best of three runs:

| Variant | Region 48_50 | Region 50_53 |
| --- | --- | --- |
| As committed | 2,886 ms | 4,988 ms |
| Terrain noise remembered | 2,176 ms | 4,362 ms |
| Model check skipped on internal copies (upper bound) | 1,664 ms | 2,340 ms |
| Both | 1,062 ms | 1,815 ms |

A staged run of region 48_50 (1,874 placements, 201 distinct models) put the time in `load_terrain` (34%), `loc_light` (27%), the decode, join and recolour of loc models (21%) and the move of each model to its tile (7%). All cache reads together took under 5%.

- **Terrain noise.** `formats/region.py` computes `noise(x, y)` 1,084,860 times for one region, on 26,251 distinct points. With the function remembered, `load_terrain(48, 50)` falls from about 1,100 ms to about 430 ms and returns the same terrain. A table that lives for one `load_terrain` call gives the same gain without a cache that grows.
- **The model check.** `Model.__post_init__` runs `check` on each construction, so each `dataclasses.replace` checks the whole model again. On a model of 2,097 faces the check takes about as long as the decode (15 ms). The staged run called it 3,254 times, for 28% of the time. The fix is a choice with a cost: a construction path that skips the check is only safe for changes that cannot break what the check guards, such as a recolour or a move. That is a decision for an ADR, not a quiet change.
- **Terrain loaded twice.** `blender/scripting.py:319-320` loads the terrain of every region to check that it exists, and `blender/region_import.py:154-155` then loads it again for the import. The first load also runs when a saved region is used and no import follows.

Measured and not worth a change:

- An "open once" cache object. One definition read costs 18 to 39 ms because the whole config group is unpacked each time, and a new store costs nothing until its first read, which unpacks the reference table of an index in 0.1 to 28 ms. That adds up only in loops. `CacheClip.sequence_bytes()` unpacks the whole sequence group on each call (21 ms), and both `read_sequence` and `pose_vertices` call it. The 14 places that build a `Js5Store` are a clarity problem, not a speed problem.
- A shared fixture for the synthetic cache of the Blender tests. 420 tests build it, and one build takes 5 ms.
- The lighting pass (21%) has no cheap fix that was found.

A later run measured the whole import in headless Blender on the owner's machine. It timed `region_import.import_region`, and each value is the best of three runs in milliseconds:

| Variant | Region 48_50 | Region 50_53 | Region 51_49 |
| --- | --- | --- | --- |
| As committed | 4,722 | 10,173 | 2,641 |
| Terrain noise remembered | 4,418 | 9,938 | 2,189 |
| Model check skipped on every construction (upper bound) | 3,553 | 7,573 | 2,136 |
| Both | 3,296 | 6,906 | 1,698 |

In Blender the model check is the larger gain: 0.5 to 2.6 s for a region, against 0.2 to 0.5 s for the noise. Both changes together save 30 to 36% of the import, against 63% of the Python part alone. The two numbers are not the same variant: the Python table skips the check on internal copies only, and this table skips it on every construction. A profile of region 48_50 (1,498 objects) put 22% of the time in `check` (4,752 calls), 21% in `model_to_object`, 19% in `load_terrain` and 18% in `loc_light`. All cache reads together took under 5%.

ADR 0033 gives 6 to 9 seconds for region 51_49 on the owner's machine, and this run took 2.6 s. The cause of the difference was not measured.

### 4. Keep searches out of fixtures

Scim.GG has a `.ignore` file at the root, which `rg` and `fd` read. This repo has none. 200 tracked fixture files hold a line longer than 5,000 characters, and one hit in such a file puts that whole line into the session. A search for `contrast` finds 76 lines in `src/` and 318 in `tests/fixtures/`.

A `.ignore` with `tests/fixtures/`, `tasks/old/`, `spec/old/`, `uv.lock` and `pyrefly-baseline.json` fixes that. A search that wants fixtures passes `--no-ignore` or names the folder.

### 5. Tests that keep the docs true

Scim.GG enforces its doc rules with tests: `src/__tests__/designMd.test.ts` checks the headings of a doc, `src/test/capture/__tests__/importBoundary.test.ts` fails when production code imports test code, `src/encounters/inferno/__tests__/captureFixtures.test.ts` checks committed fixtures for account data, and `scripts/__tests__/cacheRoots.test.ts` fails when code names a cache id that the trim does not reach. This repo has one such test, `test_package_imports_without_bpy`.

Tests of that kind that would pay here:

- Every relative link in a tracked Markdown file leads to a file. Scim.GG has no such test and keeps 767 links alive by hand.
- Every module under `src/rsps_toolkit/` appears in the module map of `docs/architecture/README.md`.
- No tracked text file holds a home folder path or a user name, which the public repo rule of `AGENTS.md` asks for today without a check.
- Every "ADR 00nn" in a doc or a comment names a file in `docs/adr/`.

Two lines of Scim.GG are also worth taking as they are: "Documentation-only changes need link and content checks, not a build or test run" (its `docs/agent-reference.md`) and "Avoid repeating green checks without a relevant change" (its `AGENTS.md`). `AGENTS.md` here asks for `prek run --all-files` for every change, which runs the type check and the unit suite (32 seconds) for a change to one doc.

### 6. Rendering gaps

The shared rules agree, so this list is short.

- **Seam normals.** The client merges the normals of touching locs that are not flat shaded before it lights them. When this note was written, `formats/region_loc_light.py` left the merge out and ADR 0027 named a follow-up issue. Issue 138 built it in `formats/region_seam_merge.py` from the client lines ([spec 138](../../spec/138-seam-normal-merge.md)), and did not read the Scim.GG code. Scim.GG builds it in `ModelData.mergeNormals` and `mergeStagedLocNormals`, and lights after the merge in `src/render/environment/staticLocFinalizer.ts:128-295`. That code is a second reading to compare with the client's `Region.applyLighting`, as RuneLite is for the decoders. The client stays the authority.
- **Texture animation.** `formats/texture.py` reads the direction and speed of an animated texture and drops them. Scim.GG turns them into a UV scroll (`src/rs/texture/SpriteTextureLoader.ts:85-91`). This is a feature gap, and only matters if scrolling water or lava is wanted in Blender.
- **Levels above 0.** Region import reads level 0 only. Scim.GG reads every level (`src/rs/map/MapLoader.ts:76`). The same holds: a feature, not a fault.
- **Newer caches.** If the repo reads build 242 one day, Scim.GG's revision checks show which opcodes changed and at which build: `LocType.ts:341-377`, `SeqType.ts:285-319`, `NpcType.ts:230-254` and `MapLoader.ts:111`.

Scim.GG documents one fault of its own in `docs/architecture/rendering.md`: it does not read the face depth offsets of model format 3. The section is headed "Known limitation". That heading is the part to copy.

## The layout

### What Scim.GG's layout is

| Part | File | What it holds |
| --- | --- | --- |
| Agent file | `AGENTS.md`, 9.7 KB | The rules of each area as sentences that can be broken, such as "Never flip or negate axes between them". Each area ends in "Before changing X, read" and a link to one section of the reference. No `CLAUDE.md` and no tool folder. |
| Reference | `docs/agent-reference.md`, 24 KB | One file. Its sections have the names of the areas in `AGENTS.md`, so a link from a rule lands on its detail. |
| Task guides | `.agents/skills/<task>/SKILL.md`, six files | One procedure each, with a `name` and a `description` at the top, written as steps, and naming the tests that enforce each step. |
| Evidence standard | `CONTRIBUTING.md` | Which sources count, in which order, and how to cite them. |
| Architecture | `docs/architecture/README.md` and one file per subsystem | The README has three parts: the direction of dependencies, "Where changes belong" and an index. Each subsystem file says what the code does now and ends with its known limitations. |
| Facts, questions, policy | `docs/encounters/<x>-facts-spec.md`, `-open-questions.md`, `-policy.md` | Facts with a source beside each. Open questions, each with what the code does meanwhile and what would settle it. Policy for the choices made where the facts stop. |
| Research | `docs/research/<topic>.md` | Named by topic. |
| Search | `.ignore` | Keeps `rg` and `fd` out of generated trees. |
| Commands | `./dev` | One wrapper: `setup`, `test`, `check`, `build`. |

The agent file states rules, and the reader follows a link only when the work touches that area. This repo's `AGENTS.md` does the opposite: it is a list of docs to read, and the rules are inside them.

### What each part is here

| Scim.GG | This repo today | Gap |
| --- | --- | --- |
| `AGENTS.md` with rules by area | `AGENTS.md` with process rules and a reading list | The rules of each area are not in it |
| `docs/agent-reference.md` | `docs/agents/architecture.md`, `testing.md` and `blender.md` | Three files with no tie to sections of `AGENTS.md` |
| `.agents/skills/` | Six task guides since the pull request of this report. Before it: `docs/hand-made-motion.md`, `scripts/named-client/README.md` and parts of `testing.md` | The process rules were in `docs/agents/workflow.md`, and are now four process guides and a section of `AGENTS.md` |
| `CONTRIBUTING.md` evidence standard | `CODING_STANDARDS.md`, with the source table at the top of `docs/research/model-formats.md` | The standard is strong. The order of sources sits in a research file |
| `docs/architecture/` | 39 ADRs, plus one module list with a date | No description of the current state |
| Facts spec | `docs/research/model-formats.md` and other research files | Present, under mixed names |
| Open questions | Lines that mark a claim as unverified: 20 in `src/`, 45 in research, 14 in ADRs, 30 in specs, 1 in the glossary | No register |
| Policy | ADRs and the Decisions blocks of issues | Present, and better than Scim.GG's: each ADR records the options that lost |
| Glossary | `GLOSSARY.md` with an "Avoid" line per term | Scim.GG has none. Keep it |

### The target tree

```text
AGENTS.md                     the rules of each area, each with "before changing X, read <section>"
CLAUDE.md                     @AGENTS.md, as today
CODING_STANDARDS.md           as today, plus the source table and the order of sources
GLOSSARY.md                   as today
.ignore                       new
.agents/skills/<task>/SKILL.md   task guides, and the workflow of this repo
docs/
  agent-reference.md          new: one section per area of AGENTS.md
  architecture/
    README.md                 the layer rule, where changes belong, the module map, the index
    cache.md                  js5 store, cache profiles, definition decoders, keys
    models.md                 formats, the model check, colour, light, materials
    regions.md                terrain, scenery, loc light, saved regions
    players.md                appearance, kits, items, wear positions
    npcs-and-effects.md       NPCs, chatheads, spot effects
    animation.md              frames, frame maps, clips, shape keys
    export.md                 game formats and glTF
    scripting.md              today's docs/scripted-use.md
  open-questions.md           one register, one section per subsystem
  adr/                        as today: the log of decisions
  research/                   as today, with every file named by topic
  guides/                     animation-workflow.md, osrs-cache-workflow.md
  ideas/                      as today
spec/                         as today
scripts/
  fetch-cache.py              new
  cache.py                    new
```

Three choices in this tree differ from Scim.GG on purpose:

- **No code maps inside `src/`.** Scim.GG keeps a `README.md` beside the code of 4 of the 9 encounter folders in `src/encounters/`. Blender ships everything under `src/rsps_toolkit/`, so the maps go in `docs/architecture/`.
- **One open questions file, not one per subject.** Scim.GG has one per encounter because each encounter has many. Here most subsystems have a handful.
- **ADRs stay.** Scim.GG has no decision log, and its policy files hold only the current choice. The ADRs here hold the options that lost and why, which stops a session from proposing them again. The subsystem docs link the ADRs in force and remove the need to read them in order.

### Where each file goes

| Today | Becomes | Note |
| --- | --- | --- |
| `AGENTS.md` | Rewritten, see the draft below | Keep the `## Process` section that the pull request of this report adds |
| `docs/agents/architecture.md`, sections 1 to 3 | `docs/agent-reference.md` | Extension boundary, types and Blender data access, saved-file compatibility |
| `docs/agents/architecture.md`, Module design | `docs/architecture/README.md` | Rewritten as the current state, with no dates, and with every Python file |
| `docs/agents/testing.md` | `docs/agent-reference.md`, sections Tests and Reference data | The fixture recipes become a task guide |
| `docs/agents/blender.md` | `docs/agent-reference.md`, section Blender | |
| `docs/agents/workflow.md`, `issue-tracker.md` | The `## Process` section of `AGENTS.md` and four process guides | Done in the pull request of this report, see [The workflow file](#the-workflow-file) |
| `CODING_STANDARDS.md` | Stays, and gains the source table | The review names it as the standard |
| `docs/research/model-formats.md` | Stays as the facts file for models | Its source table moves to `CODING_STANDARDS.md` |
| `docs/research/13-npc-rigs.md`, `160-npc-clips.md`, `67-shared-scenery-materials.md`, `82-gltf-export.md` | The same files without the issue number | The findings of `82-gltf-export.md` go into `docs/architecture/export.md`, and the 135 KB log stays as research |
| `docs/scripted-use.md` | `docs/architecture/scripting.md` | |
| `docs/hand-made-motion.md` | `.agents/skills/hand-made-motion/SKILL.md` | Done in the pull request of this report |
| `scripts/named-client/README.md` | Stays, with a task guide that points to it | |
| `docs/animation-workflow.md`, `docs/osrs-cache-workflow.md` | `docs/guides/` | They are written for a user of the add-on |
| `docs/adr/`, `docs/ideas/`, `spec/`, `tasks/old/` | Stay | `tasks/old/` and `spec/old/` go into `.ignore` |

### A subsystem doc

Each file in `docs/architecture/` has the same five parts, so a session knows where to look:

1. **What it does now.** Half a page, in the present tense, with no history.
2. **Where the code is.** A table of file and role, for every module of the subsystem.
3. **Rules.** The game rules that the code follows, each with its source: a client class and line, or a research file and section.
4. **Decisions in force.** Links to the ADRs that still hold, one line each. An ADR that a later one replaced is not listed.
5. **Known limitations.** What the code does not do, and what the user sees as a result. For regions that is level 0 only, no seam normal merge and no texture animation.

A change that alters behaviour updates the subsystem doc in the same pull request. Scim.GG's pull request template asks the same of its facts files with a tick box.

### Facts and open questions

`CODING_STANDARDS.md` already says that an unverified claim stays marked. About 110 lines carry such a mark. An `open-questions.md` gives each one three lines, as Scim.GG's files do: what is unknown, what the code does meanwhile, and what would settle it. A mark in the code then becomes a pointer to its entry. The first entry could be the one in `formats/model.py`: only kind-zero texture records are read as naming vertices, and that is not checked against the client.

Scim.GG labels each entry as a policy, an inference, an observation or unverified. The labels fit here as well, since `CODING_STANDARDS.md` already separates a source from a decision of the owner.

### Task guides

A task guide is for a procedure that a session would otherwise work out from several docs. Each holds the steps and the tests that check them:

| Guide | Steps it holds | State |
| --- | --- | --- |
| `add-config-decoder` | Find the opcode table in the named client, refuse unknown opcodes and trailing bytes, record a fixture with a second reader, run `scripts/extract-config-fixtures.py` | Written |
| `add-model-fixture` | Copy the model, write the RuneLite reference with `ModelReference.java`, never write an expected value from the code under test | Written |
| `run-blender-tests` | Profile isolation, one test file with `scripts/test-blender.sh`, the shard variable, what the push hook covers | Written |
| `inspect-cache` | The commands of `scripts/cache.py`, and when to trace a fixture | Written |
| `change-region-import` | The fixture region, which tests need the cache, how to measure with `scripts/measure-region-materials.py` | Written |
| `name-client-symbol` | `scripts/lookup-client.py`, then a row in `docs/research/client-names.tsv` | Written |
| `hand-made-motion` | The runbook that was `docs/hand-made-motion.md` | Moved |

Scim.GG puts them in `.agents/skills/` so that no tool owns them, and lists them in the second paragraph of `AGENTS.md`. This repo now does the same: `AGENTS.md` links each guide, and `CLAUDE.md` holds only `@AGENTS.md`, so every agent finds them through one file.

### The workflow file

The owner decided on 2026-12-05 that this repo leaves the `agent-skills` workflow, because one workflow for every repo is too broad for this one. Three files tied the repo to that tool: the `## Workflow` block of `AGENTS.md`, `docs/agents/workflow.md` (17 KB, 13 sections) and `docs/agents/issue-tracker.md`.

A task guide replaces none of them. A guide says how to do one kind of step, and the workflow file held the rules of the process. The pull request of this report gives each section a home and removes the three:

| Section of `workflow.md` | Home |
| --- | --- |
| Helpers | Removed with the CLI. A `gh` command that stays is in the guide that uses it |
| Stages | Removed. `AGENTS.md` says: one issue, one branch, one pull request |
| Labels | `track-issues`, with the `gh` commands of `issue-tracker.md` |
| Design | `AGENTS.md`, section Process |
| Spec | `AGENTS.md`, section Process |
| Plan | `track-issues`: sub-issues, native blockers and the task body |
| Build | `AGENTS.md`, section Process: the branch and commit names, the verify command and the closing keyword. The Blender test rules are in `run-blender-tests` |
| Commit review, Review | `review-pull-request`: a reviewer that did not write the code, and the review decision on the task issue |
| Earlier layout | `docs/research/earlier-layout.md`, as history |
| Checks | `merge-pull-request`: the gate that `agent-skills land` checked, as a list, and `gh pr merge` |
| Unattended run | `unattended-run` |
| Reports and output decisions | `AGENTS.md`, section Process, and `track-issues` |

Four things changed with the move, and each is a guess for the owner to confirm. The gate is a list that the session checks, and no program refuses a merge. The plan file `tasks/plan.md`, the whole-plan build on one branch and the paste line at the end of a stage are gone, because they served the stages. The check for screenshots of an evidence path is gone with `agent-skills evidence`, and so is the rule for the last line of an unattended run, which served a hook of one machine.

### Draft of `AGENTS.md`

Each rule below is in the repo today, in the place named in brackets. The lines marked "new" depend on a recommendation above.

```markdown
# RSPS Toolkit

An extension for Blender 5.2 or later that imports, edits and exports RuneScape client models. When you work in an area below, read its section of [the reference](docs/agent-reference.md) and the subsystem doc that [the architecture index](docs/architecture/README.md) names. Terms follow [GLOSSARY.md](GLOSSARY.md).

Task guides: [add a config decoder](.agents/skills/add-config-decoder/SKILL.md), [add a model fixture](.agents/skills/add-model-fixture/SKILL.md), [run Blender tests](.agents/skills/run-blender-tests/SKILL.md), [inspect the cache](.agents/skills/inspect-cache/SKILL.md) (new), [change region import](.agents/skills/change-region-import/SKILL.md), [name a client symbol](.agents/skills/name-client-symbol/SKILL.md) and [key a motion by hand](.agents/skills/hand-made-motion/SKILL.md). Start with the guide for the task.

Process guides: [track issues](.agents/skills/track-issues/SKILL.md), [review a pull request](.agents/skills/review-pull-request/SKILL.md), [merge a pull request](.agents/skills/merge-pull-request/SKILL.md) and [run unattended](.agents/skills/unattended-run/SKILL.md).

## Every task

- Use uv and Python 3.13.
- Run `prek run --all-files` to verify a change to code. A change to docs only needs the link check. (new)
- One issue, one branch, one pull request. Read Process below before planning, implementing, committing or reporting. [AGENTS.md]
- Use placeholders in place of local paths and personal details.
- Build only when requested, with the commands in the Blender section of the reference.

## Layers

- `formats/`, `animation/` and `presets.py` never import `bpy`. `blender/` holds everything that does. [architecture.md for `formats/` and `presets.py`; the code only for `animation/`]
- The package `__init__.py` imports the Blender layer inside `register()`. `test_package_imports_without_bpy` checks it.
- A script of another repo enters through `blender/scripting.py` only. [ADR 0031]
- Before you add a module, read "Where changes belong" in the architecture index.

## Coordinates and units

- Game y points down. The game point (x, y, z) is the Blender point (x, z, -y). Only `blender/axes.py` converts. [axes.py]
- A tile is 128 game units. A region is 64 by 64 tiles.
- Before you change placement, rotation or a transform, read Coordinates in the reference.

## Cache

- Snapshot 430 (revision 149) is the cache. `scripts/fetch-cache.py` fetches it. (new)
- A decoder refuses an unknown opcode and bytes after the definition. Never relax that. [the decoders' docstrings]
- The index and group numbers are in one module. (new)
- Look at cache data with `scripts/cache.py`, not with a new probe. (new)

## Models, colour and light

- Each light of the client is one named constant, such as `PLAYER_LIGHTING` and `WIDGET_LIGHTING`. Use the constant, never the numbers. [formats/lighting.py, formats/chathead.py]
- Keep the layer names `RSPRI`, `RSTSKIN` and `VSKIN1:` to `VSKIN3:`. Saved files read them. [architecture.md]
- Data that names vertices or faces by index needs tests for the user's edits. [CODING_STANDARDS.md]

## Evidence

- Every expected value of a test has a source outside our code. [CODING_STANDARDS.md]
- Where RuneLite and a client disagree, the client wins. [model-formats.md]
- A claim that is not checked goes into the open questions with what would settle it. (new)
- A choice that the inputs do not decide is the owner's. Report it, do not fill it in. [CODING_STANDARDS.md]
- Before you read `gamepack-149.jar` with `javap`, follow the guide to name a client symbol. [AGENTS.md]

## Tests

- Start with one test file, then the unit suite. Run only the Blender test files of the area you changed. The push hook runs the whole Blender suite. [testing.md]
- A test that needs the cache uses the one marker. `RSPS_REQUIRE_CACHE=1` makes a skip a failure. (new)
- Do not repeat a green check when nothing relevant changed. (new)

## Process

As in `AGENTS.md` today.
```

That draft is about 3 KB without its Process section. Today's file is about 6 KB with it. The draft replaces the reading list with rules, which is the change that matters.

## What to keep that Scim.GG lacks

- `GLOSSARY.md` and its "Avoid" lines. Scim.GG has no glossary.
- ADRs that record the options that lost.
- Fixtures written by a second reader, and the rule that no expected value comes from the code under test (`CODING_STANDARDS.md`, and ADR 0022 for regions).
- The source, command and hash in every generated data file.
- Decoders that refuse what they do not know.
- `scripts/lookup-client.py` with `docs/research/client-names.tsv`.
- `blender/scripting.py` as the one entry for other repos (ADR 0031).
- `CacheProfile` and `shared_profile`, the saved-region key, and shared meshes and materials.

## What not to copy

- **The ban on decompiled clients.** Scim.GG forbids reading a decompiled Jagex client, and code under a copyleft licence, for its own licence reasons. This repo's method is to read the client. Its source rules are a model for how to write such rules, not for what they say.
- **`./dev-sandbox`.** It is a Docker sandbox for running the code of a pull request from a stranger. It is not for agents.
- **The trimmed cache, IndexedDB and the WebGL pipeline.** They solve browser problems.
- **Decoders that log an unknown opcode and go on.**
- **A type loader that keeps a half-decoded definition.**

## A possible order

Each step is one issue and is useful without the next. The task guides and the workflow file are not steps: the pull request of this report adds six of the seven guides and replaces the workflow file.

1. `.ignore`, and the link fixes.
2. The cache pin, `scripts/fetch-cache.py`, one finder and one marker.
3. `scripts/cache.py`, with the `inspect-cache` guide.
4. An ADR on the model check, then the change. In Blender it saves more than the terrain noise.
5. The terrain noise, and the terrain that is loaded twice.
6. `docs/agent-reference.md` from the three agent docs, and the new `AGENTS.md`.
7. `docs/architecture/README.md` with the module map and "Where changes belong", and the test that keeps the map complete.
8. One subsystem doc per pull request, regions first because its ADR chain is the longest.
9. `open-questions.md`, filled from the marks of one subsystem at a time.
10. The seam normal merge.

## Not verified

- The Blender suite as a whole. The first measurement ran without Blender. The later run covers the time of an import inside Blender and the count of the tests that skip.
- Why ADR 0033 gives 6 to 9 seconds for region 51_49 and the later headless run took 2.6 s.
- Whether the two commits behind the `git show` pointers exist in a full clone. They are missing from a shallow one.
- Scim.GG's rendering was compared by reading its code, not by drawing the same model in both.
