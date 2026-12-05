# RSPS Toolkit

An extension for Blender 5.2 or later that imports, edits and exports RuneScape client models.

Task guides: [add a config decoder](.agents/skills/add-config-decoder/SKILL.md), [add a model fixture](.agents/skills/add-model-fixture/SKILL.md), [run Blender tests](.agents/skills/run-blender-tests/SKILL.md), [inspect the cache](.agents/skills/inspect-cache/SKILL.md), [change region import](.agents/skills/change-region-import/SKILL.md), [name a client symbol](.agents/skills/name-client-symbol/SKILL.md) and [key a motion by hand](.agents/skills/hand-made-motion/SKILL.md). Start with the guide for the task.

Process guides: [track issues](.agents/skills/track-issues/SKILL.md), [review a pull request](.agents/skills/review-pull-request/SKILL.md), [merge a pull request](.agents/skills/merge-pull-request/SKILL.md) and [run unattended](.agents/skills/unattended-run/SKILL.md).

## Every task

- Use **uv** and **Python 3.13**.
- Run `prek run --all-files` to verify a change. It runs ruff, pyrefly, unit tests and file hygiene, and runs again at commit time.
- One issue, one branch, one pull request. Read [Process](#process) before planning, implementing, committing or reporting.
- Use placeholders such as `<path to cache>` instead of local paths and personal details in commits, issues and comments, because the repo is public.

## Build commands

Build only when requested.

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B --command extension validate src/rsps_toolkit
mkdir -p dist
$B --command extension build --source-dir src/rsps_toolkit --output-dir dist
```

## Read the doc that matches the task

- [Architecture and compatibility](docs/agents/architecture.md) and [Coding standards](CODING_STANDARDS.md): before changing code.
- [GLOSSARY.md](GLOSSARY.md), with the decision records in [docs/adr/](docs/adr/) that touch the area: before exploring an area or naming a model concept.
- [Model format references](docs/research/model-formats.md): before deciding how a model field behaves.
- [Tests and reference data](docs/agents/testing.md): before writing or running tests, or working with fixtures.
- [Blender execution and packaging](docs/agents/blender.md): before running Blender or packaging, or working with the manifest or how tests reach Blender.
- [Scripting](docs/architecture/scripting.md): before a script of another repo builds a region, a player, a clip or an item, or before changing `blender/scripting.py`.
- [Hand-made motion runbook](.agents/skills/hand-made-motion/SKILL.md): before keying a motion on the joints of a player through the Blender MCP.
- [Named client source](scripts/named-client/README.md): before you read `gamepack-149.jar` with `javap`. Run `uv run scripts/lookup-client.py <name>` first. For each placeholder that a session names, add a row with a link to its evidence in [client-names.tsv](docs/research/client-names.tsv). The source folder comes from `scripts/named-client/build.sh`.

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
