# RSPS Toolkit

An extension for Blender 5.2 or later that imports, edits and exports RuneScape client models. When you work in an area below, read its section of [the agent reference](docs/agent-reference.md) and the subsystem doc that [the architecture index](docs/architecture/README.md) names. Terms follow [GLOSSARY.md](GLOSSARY.md). Each rule names its source in brackets.

Task guides: [add a config decoder](.agents/skills/add-config-decoder/SKILL.md), [add a model fixture](.agents/skills/add-model-fixture/SKILL.md), [run Blender tests](.agents/skills/run-blender-tests/SKILL.md), [inspect the cache](.agents/skills/inspect-cache/SKILL.md), [change region import](.agents/skills/change-region-import/SKILL.md), [name a client symbol](.agents/skills/name-client-symbol/SKILL.md) and [key a motion by hand](.agents/skills/hand-made-motion/SKILL.md). Start with the guide for the task.

Process guides: [track issues](.agents/skills/track-issues/SKILL.md), [review a pull request](.agents/skills/review-pull-request/SKILL.md), [merge a pull request](.agents/skills/merge-pull-request/SKILL.md) and [run unattended](.agents/skills/unattended-run/SKILL.md).

## Every task

- Use **uv** and **Python 3.13**. [`pyproject.toml`]
- Run `prek run --all-files` to verify a change. It runs ruff, pyrefly, the unit tests, the doc tests and file hygiene, and runs again at commit time. [`prek.toml`]
- One issue, one branch, one pull request. Read [Process](#process) before planning, implementing, committing or reporting.
- Use placeholders such as `<path to cache>` instead of local paths and personal details in commits, issues, comments and docs, because the repo is public.
- Build only when requested, with the commands in [Every task](docs/agent-reference.md#every-task) of the reference.

## Layers

- `formats/`, `animation/` and `presets.py` never import `bpy`, `bmesh` or `mathutils`. `blender/` holds everything that does. [[Layers](docs/agent-reference.md#layers)]
- The package `__init__.py` imports the Blender layer inside `register()`. [`test_package_imports_without_bpy` in `tests/unit/test_package.py`]
- A script of another repo enters through `blender/scripting.py` only. Read [the scripting doc](docs/architecture/scripting.md) before such a script builds a region, a player, a clip or an item, or before you change `blender/scripting.py`. [[ADR 0031](docs/adr/0031-scripts-call-one-module-that-reads-no-preference.md)]
- Before you add a module, read "Where changes belong" in [the architecture index](docs/architecture/README.md). Each Python file under `src/rsps_toolkit/` has a row in its module map. [`tests/unit/test_docs_architecture.py`]

## Coordinates and units

- Game y points down. The game point (x, y, z) is the Blender point (x, z, -y). [`blender/axes.py`]
- `blender/axes.py` is not the only place that changes axes. Other modules do it inline, among them `blender/mesh.py`, `blender/animation.py`, `blender/region_terrain.py` and `blender/region_scenery.py`. [[Coordinates and units](docs/agent-reference.md#coordinates-and-units)]
- One game unit is one Blender unit. A tile is 128 game units, and a region is 64 by 64 tiles. [`GLOSSARY.md`, Tile and Region]

## Cache

- Snapshot 430 (revision 149) is the pinned snapshot. `uv run scripts/fetch-cache.py` fetches it, and `find_cache` of `scripts/pinned_cache.py` finds it. [[cache subsystem doc](docs/architecture/cache.md)]
- Never write into the folder that `RSPS_SNAPSHOT_430_CACHE` names. [`scripts/fetch-cache.py`]
- A config decoder refuses an unknown opcode and bytes after the definition. The texture decoder reads a fixed layout and refuses bytes after it. Never relax that. [the docstrings of `formats/loc_definition.py`, `npc_definition.py`, `item_definition.py`, `kit_definition.py`, `enum_definition.py`, `floor_definition.py`, `spot_effect.py` and `texture.py`]
- The index and group numbers live in the module of each decoder, not in one module. Look them up in the "Rules" of the cache subsystem doc. [[cache subsystem doc](docs/architecture/cache.md)]
- Look at cache data with `scripts/cache.py`, not with a new probe script. Its output is not a second reader. [[inspect the cache](.agents/skills/inspect-cache/SKILL.md)]

## Models, colour and light

- A fixed light of the client is a named constant, such as `PLAYER_LIGHTING` and `WIDGET_LIGHTING`. Older code writes some lights as numbers, among them the loc light of `formats/region_loc_light.py` and the terrain light of `formats/region_colours.py`. New code uses a constant, never the numbers. [[Lights of the client](docs/agent-reference.md#lights-of-the-client)]
- Keep the layer names `RSPRI`, `RSTSKIN` and `VSKIN1:` to `VSKIN3:` stable. Saved files and the exporter read them. [[Saved-file compatibility](docs/agent-reference.md#saved-file-compatibility)]
- Data that names vertices or faces by index needs tests for the user's edits. [[Coding standards](CODING_STANDARDS.md), "Stored data survives the user's edits"]
- Only the callers that ADR 0040 lists copy a model without the model check. [[ADR 0040](docs/adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md), `tests/unit/test_model_trusted_copy.py`]

## Evidence

- Every expected value of a test has a source outside our code. [[Coding standards](CODING_STANDARDS.md), "Every expected value has an outside source"]
- Where RuneLite and a client disagree, the client wins. Read the model format references before you decide how a model field behaves. [[Model format references](docs/research/model-formats.md), "Reference sources"]
- A claim that is not checked is marked in the code and has an entry in [the open questions](docs/open-questions.md) with what would settle it. [`tests/unit/test_docs_open_questions.py`]
- A choice that the inputs do not decide is the owner's. Report it, do not fill it in. [[Coding standards](CODING_STANDARDS.md), "Choices the inputs do not decide are the user's"]
- Before you read `gamepack-149.jar` with `javap`, run `uv run scripts/lookup-client.py <name>` and follow [name a client symbol](.agents/skills/name-client-symbol/SKILL.md). For each placeholder that a session names, add a row with a link to its evidence in [client-names.tsv](docs/research/client-names.tsv). The source folder comes from `scripts/named-client/build.sh`. [[Named client source](scripts/named-client/README.md)]

## Tests

- Start with one test file, then the unit suite. Run only the Blender test files of the area you changed. The push hook runs the whole Blender suite when the push changes a file that the tests read. [[Tests](docs/agent-reference.md#tests), `prek.toml`]
- A test that needs the cache carries the marker `needs_snapshot_430`. `RSPS_REQUIRE_CACHE=1` makes its skip a failure. [`tests/conftest.py`, `scripts/pinned_cache.py`]
- Do not repeat a green check when nothing that it reads has changed. [[the Scim.GG comparison](docs/research/scimgg-comparison.md), "Where sessions lose time here"]

## Process

- Tasks are GitHub issues of julian-perge/blender-addon-rs317-667mqo-makeup, written with the `gh` CLI ([track issues](.agents/skills/track-issues/SKILL.md)). `tasks/` is git-ignored scratch, except `tasks/old/`.
- Before design work, read `GLOSSARY.md`, `CODING_STANDARDS.md` and the records in `docs/adr/`, and report any conflict with an ADR. Use the terms of the glossary in specs, issues, hypotheses and test names, and follow its lines on synonyms to avoid. A concept that is not in the glossary is either language that the project does not use, so reconsider it, or a real gap, so note it. Record each settled decision as an ADR in `docs/adr/` with the next number, and add each settled term to `GLOSSARY.md`.
- Specs are files at `spec/<issue>-<slug>.md`, with a link to the source issue on the first line. For commands, structure and code style, a spec links `AGENTS.md`. Comment the path of the spec on the source issue. Evidence files go in `docs/research/`. Specs and plans from before 2026-11-12 are in `spec/old/` and `tasks/old/` ([Earlier layout](docs/research/earlier-layout.md)).
- Branch: `<type>/<issue>-<slug>`. Commit subject: `<type>: <summary> (#<issue>)`, with a conventional-commit type (`feat`, `fix`, `chore`, `docs`). Pull request title: a plain sentence.
- Open the pull request ready for review, with `Closes #<issue>` in its body. When the task is the last open sub-issue of its source issue, also put `Closes #<source issue>` there, because GitHub does not close a parent when its last sub-issue closes. Write a closing keyword only before an issue that the merge must close, because GitHub closes the issue after the keyword wherever it stands. Name any other issue as `Refs #<n>`.
- The session that builds a task implements it itself, unless the user chooses delegation.
- Write the failing test first: one behavior per cycle, at a public seam that the spec names. A bug task starts with a test that fails because of the bug.
- Run `prek run --all-files` before each commit. Do not run the whole Blender suite before a commit ([run Blender tests](.agents/skills/run-blender-tests/SKILL.md)).
- Before you commit a choice that changes what the user sees, put it to the user with the recommended option first. A choice marked "needs the user's decision" ([Coding standards](CODING_STANDARDS.md)) is such a choice. Also report every rule that you inferred. Installing the extension needs its own authorization.
- Post each decision of the user, and each guess that you accepted, as one comment on the task issue.
- A reviewer that did not write the code reviews each pull request ([review a pull request](.agents/skills/review-pull-request/SKILL.md)). Merge only through the gate ([merge a pull request](.agents/skills/merge-pull-request/SKILL.md)).
