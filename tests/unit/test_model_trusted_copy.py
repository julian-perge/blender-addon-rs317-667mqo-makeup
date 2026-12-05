import ast
from dataclasses import replace
from pathlib import Path

import pytest
from runelite_json import load_locs

from rsps_toolkit.formats import decode, encode, region_loc_light, restore_faces, set_aside_faces
from rsps_toolkit.formats import model as model_module
from rsps_toolkit.formats.model import InvalidModelError, Model, ModelEncoding, check, trusted_copy
from rsps_toolkit.formats.region import Placement
from rsps_toolkit.formats.region_loc import recolour_model
from rsps_toolkit.formats.region_placement import place_scenery

REPO = Path(__file__).parents[2]
SOURCE = REPO / "src/rsps_toolkit"
FIXTURES = REPO / "tests/fixtures"
ADR = REPO / "docs/adr/0040-a-trusted-copy-of-a-model-skips-the-per-element-checks.md"

# The owner decided on 2026-12-05 which copies of a model skip the check, and ADR 0040 records the decision: the
# table "Trusted callers" lists these four functions, and every other construction still checks.
TRUSTED_CALLERS = {
    ("formats/region_loc.py", "recolour_model"),
    ("formats/region_loc_light.py", "loc_light"),
    ("blender/region_scenery.py", "_moved"),
    ("formats/set_aside.py", "set_aside_faces"),
}


def old_format_model() -> Model:
    model = decode((FIXTURES / "models/worn/6658.dat").read_bytes())
    assert model.encoding is ModelEncoding.OLD and model.face_skins is not None
    assert any(len(set(face)) < 3 for face in model.faces)
    return model


def new_format_model() -> Model:
    decoded = [
        decode(path.read_bytes(), profile="osrs-149") for path in sorted((FIXTURES / "models/osrs149").glob("*.dat"))
    ]
    textured = [
        model
        for model in decoded
        if model.new_data is not None and any(texture is not None for texture in model.face_textures)
    ]
    mixed = [model for model in textured if any(colour is not None for colour in model.face_colours)]
    model = (mixed or textured)[0]
    first, second, _ = model.faces[0]
    return replace(model, faces=[(first, first, second), *model.faces[1:]])


def shown_colours(model: Model) -> list[int | None]:
    kept = model.new_data.textured_face_colours if model.new_data is not None else ()
    return [*model.face_colours, *kept]


def without_face_skins() -> Model:
    return replace(old_format_model(), face_skins=None)


@pytest.fixture
def checks(monkeypatch: pytest.MonkeyPatch) -> list[Model]:
    checked: list[Model] = []

    def counted(model: Model) -> None:
        checked.append(model)
        check(model)

    monkeypatch.setattr(model_module, "check", counted)
    return checked


def test_a_trusted_copy_equals_the_checked_copy_and_runs_no_check(checks: list[Model]) -> None:
    model = old_format_model()
    alphas = [255 - alpha for alpha in model.face_alphas]
    checked_copy = replace(model, face_alphas=alphas)
    checks.clear()

    copied = trusted_copy(model, face_alphas=alphas)

    assert copied == checked_copy
    assert copied is not model
    assert checks == []


def test_a_trusted_copy_leaves_the_source_model_as_it_was() -> None:
    model = old_format_model()
    alphas = list(model.face_alphas)

    trusted_copy(model, face_alphas=[0] * len(alphas))

    assert model.face_alphas == alphas


def test_a_trusted_copy_that_changes_a_count_is_refused() -> None:
    model = old_format_model()

    with pytest.raises(InvalidModelError, match="face_colours has"):
        trusted_copy(model, face_colours=model.face_colours[1:])
    with pytest.raises(InvalidModelError, match="vertex_skins has"):
        trusted_copy(model, vertices=model.vertices[1:], vertex_skins=[0] * len(model.vertices))


def test_a_trusted_copy_of_a_new_format_model_checks_the_counts_of_its_source_data() -> None:
    model = new_format_model()
    assert model.new_data is not None
    short = replace(model.new_data, face_render_types=model.new_data.face_render_types[1:])

    with pytest.raises(InvalidModelError, match="Face render type count mismatch"):
        trusted_copy(model, new_data=short)


def test_a_trusted_copy_refuses_a_field_that_a_model_does_not_have() -> None:
    with pytest.raises(TypeError, match="colours"):
        trusted_copy(old_format_model(), colours=[])


def test_a_plain_copy_a_decode_and_restore_faces_still_check(checks: list[Model]) -> None:
    model = old_format_model()
    kept, aside = set_aside_faces(model)
    checks.clear()

    replace(model)
    assert len(checks) == 1
    restore_faces(kept, aside)
    assert len(checks) == 2
    decode((FIXTURES / "models/worn/6658.dat").read_bytes())
    assert len(checks) > 2


def test_a_copy_and_the_exporter_still_refuse_a_model_that_was_broken_in_place() -> None:
    model = old_format_model()
    model.face_alphas[0] = 256

    with pytest.raises(InvalidModelError):
        replace(model)
    with pytest.raises(InvalidModelError):
        encode(model)


@pytest.mark.parametrize("build", [old_format_model, new_format_model], ids=["old-format", "new-format"])
def test_a_recoloured_and_retextured_model_passes_the_check_and_is_copied_without_one(build, checks) -> None:
    model = build()
    colour = next(colour for colour in shown_colours(model) if colour is not None)
    textures = [texture for texture in model.face_textures if texture is not None]
    checks.clear()

    result = recolour_model(model, [(colour, 1234)], [(texture, 7) for texture in textures[:1]])

    assert checks == []
    check(result)
    assert 1234 in shown_colours(result) and colour not in shown_colours(result)
    assert [value is None for value in result.face_colours] == [value is None for value in model.face_colours]
    assert [value is None for value in result.face_textures] == [value is None for value in model.face_textures]
    assert textures[:1] == [] or (7 in result.face_textures and textures[0] not in result.face_textures)


def test_the_model_that_the_loc_light_lights_passes_the_check_and_is_copied_without_one(checks, monkeypatch) -> None:
    lit: list[Model] = []
    real_light = region_loc_light.light

    def recorded_light(model: Model, *rest):
        lit.append(model)
        return real_light(model, *rest)

    monkeypatch.setattr(region_loc_light, "light", recorded_light)
    model = old_format_model()
    definition = replace(
        load_locs(FIXTURES / "region/locs.json")[83],
        models=(11,),
        loc_types=None,
        mirrored=True,
        scale=(256, 128, 64),
        offset=(4, 0, -4),
        contoured_ground=-1,
        animation=-1,
        impostors=None,
    )
    locs = {1: definition}
    placement = Placement(loc=1, level=0, x=5, y=7, loc_type=10, rotation=1)
    (part,) = place_scenery([placement], locs, lambda _x, _y: -40)[0].parts
    checks.clear()

    region_loc_light.loc_light(placement, part, locs, model, lambda _x, _y: -40)

    assert checks == []
    (moved,) = lit
    check(moved)
    assert part.model.mirrored
    assert moved.faces == [(c, b, a) for a, b, c in model.faces]
    assert moved.vertices != model.vertices and len(moved.vertices) == len(model.vertices)


@pytest.mark.parametrize(
    "build",
    [old_format_model, without_face_skins, new_format_model],
    ids=["old-format-with-face-skins", "old-format-without-face-skins", "new-format"],
)
def test_the_model_without_its_set_aside_faces_passes_the_check_and_is_copied_without_one(build, checks) -> None:
    model = build()
    repeating = [index for index, face in enumerate(model.faces) if len(set(face)) < 3]
    checks.clear()

    kept, aside = set_aside_faces(model)

    assert checks == []
    check(kept)
    assert repeating
    assert [face.index for face in aside] == repeating
    assert len(kept.faces) == len(model.faces) - len(repeating)
    assert restore_faces(kept, aside) == model


def trusted_copy_users(source: str) -> set[str]:
    users: set[str] = set()

    def visit(node: ast.AST, function: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            function = node.name
        named = isinstance(node, ast.Name) and node.id == "trusted_copy"
        attribute = isinstance(node, ast.Attribute) and node.attr == "trusted_copy"
        if (named or attribute) and function != "trusted_copy":
            users.add(function)
        if isinstance(node, ast.alias) and node.name == "trusted_copy" and node.asname is not None:
            users.add(f"imported as {node.asname}")
        for child in ast.iter_child_nodes(node):
            visit(child, function)

    visit(ast.parse(source), "the module")
    return users


def trusted_copy_callers() -> set[tuple[str, str]]:
    return {
        (path.relative_to(SOURCE).as_posix(), user)
        for path in sorted(SOURCE.rglob("*.py"))
        for user in trusted_copy_users(path.read_text(encoding="utf-8"))
    }


@pytest.mark.parametrize(
    ("source", "users"),
    [
        ("def caller(model):\n    return trusted_copy(model)\n", {"caller"}),
        ("async def caller(model):\n    return model_module.trusted_copy(model)\n", {"caller"}),
        ("fast = model.trusted_copy\n", {"the module"}),
        ("from .model import trusted_copy as fast\n", {"imported as fast"}),
        ("from .model import trusted_copy\n", set()),
        ("def trusted_copy(model):\n    return trusted_copy\n", set()),
    ],
    ids=["call", "attribute-in-async", "module-level", "alias", "plain-import", "the-function-itself"],
)
def test_every_form_of_use_of_the_trusted_copy_is_found(source: str, users: set[str]) -> None:
    assert trusted_copy_users(source) == users


def test_only_the_callers_that_the_decision_record_lists_make_a_trusted_copy() -> None:
    assert trusted_copy_callers() == TRUSTED_CALLERS


def test_the_decision_record_names_each_trusted_caller() -> None:
    record = ADR.read_text(encoding="utf-8")
    tick = chr(96)
    named = [f"{tick}{function}{tick} in {tick}{file}{tick}" for file, function in sorted(TRUSTED_CALLERS)]

    assert [name for name in named if name not in record] == []
