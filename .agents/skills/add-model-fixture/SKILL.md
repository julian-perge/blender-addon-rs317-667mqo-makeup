---
name: add-model-fixture
description: Add a real model to tests/fixtures/models and write its expected values with RuneLite, so that no expected value comes from the code under test.
---

# Add a model fixture

Read [Fixture provenance](../../../docs/agent-reference.md#fixture-provenance) for where each fixture set comes from.

## Steps

1. **Copy the model file** to `tests/fixtures/models/<set>/<id>.dat`, unchanged. `osrs` and `worn` hold models of the first Old School cache (revision 1), and `osrs149` holds models of snapshot 430.
2. **Write the reference** with [ModelReference.java](../../../tests/fixtures/ModelReference.java). It decodes each file with RuneLite's `ModelLoader` and writes `<id>.json` beside it. The class path needs RuneLite's cache library 1.13.6 and its dependencies.

   ```bash
   java -cp <path to RuneLite cache jar> tests/fixtures/ModelReference.java tests/fixtures/models/<set>/*.dat
   ```

3. **Check the diff.** Only the new `<id>.json` may change. A change in the reference of an existing model is a finding, not a fixture update.
4. **Write the test against the JSON file.** Never write an expected value from the decoder under test ([Coding standards](../../../CODING_STANDARDS.md)). A round-trip test compares decoded models, not bytes.

## Rules

- A model with faces that repeat a vertex can freeze Edit Mode ([ADR 0005](../../../docs/adr/0005-faces-that-repeat-a-vertex-stay-out-of-the-mesh.md)). A test that uses one needs `@pytest.mark.timeout(10, method="thread")`.
- Tests pin SHA-256 values of fixture files, and `.gitattributes` keeps LF line ends. Do not let a tool rewrite a fixture.
- The fixtures in `tests/fixtures/presets/`, `drops/` and `pmn/` come from the original exporter. Never regenerate them from the current exporter.
- A push that changes `tests/fixtures/` runs the whole Blender suite in the push hook ([run Blender tests](../run-blender-tests/SKILL.md)).
