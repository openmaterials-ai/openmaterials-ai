"""Distance-suite conftest: skip cleanly when optional distance extras are absent."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

# The distance layer's tests need its optional dependencies; under a base
# `pip install -e ".[dev]"` this whole directory skips cleanly without crashing
# pytest during initial conftest loading.
_REQUIRED_PACKAGES = ("pymatgen", "ase", "scipy", "ot", "pyarrow")
_DISTANCE_DIR = Path(__file__).resolve().parent
_SKIP_SENTINEL = "test_distance_registry.py"


def _missing_extras() -> list[str]:
    return [pkg for pkg in _REQUIRED_PACKAGES if importlib.util.find_spec(pkg) is None]


class _SkippedDistanceItem(pytest.Item):
    def __init__(self, *, missing: str, **kwargs):
        super().__init__(**kwargs)
        self._missing = missing

    def runtest(self):
        pytest.skip(f"distance extra not installed (missing: {self._missing})")


class _SkippedDistanceFile(pytest.File):
    def collect(self):
        missing = ", ".join(_missing_extras())
        yield _SkippedDistanceItem.from_parent(
            self, name="distance_extras_required", missing=missing
        )


def pytest_ignore_collect(collection_path: Path, config):
    if not _missing_extras():
        return None
    path = Path(collection_path)
    if (
        path.parent == _DISTANCE_DIR
        and path.name.startswith("test_")
        and path.suffix == ".py"
        and path.name != _SKIP_SENTINEL
    ):
        return True
    return None


def pytest_pycollect_makemodule(module_path: Path, parent):
    if not _missing_extras():
        return None
    if module_path.parent == _DISTANCE_DIR and module_path.name == _SKIP_SENTINEL:
        return _SkippedDistanceFile.from_parent(parent, path=module_path)
    return None


@pytest.fixture
def diamond():
    from fixtures_distance import diamond_si

    return diamond_si()
