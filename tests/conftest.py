"""Shared temporary animation bundles use the independently recorded cache payloads."""

import json
import shutil
from pathlib import Path

import pytest
from pinned_cache import cache_is_required, find_cache, no_cache_message

FIXTURE = Path(__file__).parent / "fixtures/animations/2013"


@pytest.fixture
def bundle_root(tmp_path):
    manifest = json.loads((FIXTURE / "bundle-manifest.json").read_text())
    (tmp_path / "animations").mkdir()
    (tmp_path / "animations/manifest.json").write_text(json.dumps(manifest))
    for model_id, resource in manifest["models"].items():
        path = tmp_path / resource["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / f"raw/7/{model_id}/0.dat", path)
    for texture_id, resource in manifest["textures"].items():
        path = tmp_path / resource["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / f"textures/{texture_id}.png", path)
    return tmp_path


def pytest_configure(config):
    config.addinivalue_line("markers", "needs_snapshot_430: the test reads the cache of OpenRS2 snapshot 430")


def pytest_report_header(config):
    return f"snapshot 430 cache: {find_cache() or 'absent'}"


def pytest_runtest_setup(item):
    if item.get_closest_marker("needs_snapshot_430") is None or find_cache() is not None:
        return
    if cache_is_required():
        pytest.fail(no_cache_message(), pytrace=False)
    pytest.skip(no_cache_message())
