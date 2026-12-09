"""Plot bindings resolve against the live map and stay outside its identities."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import jsonschema
import pytest

from omai.plot_bindings import build_plot_bindings, plot_bindings_for, validate_plot_bindings

_ROOT = Path(__file__).resolve().parents[1]
_SEEDS = json.loads((_ROOT / "omai/data/plot_binding_seeds.json").read_text())


@pytest.fixture(scope="module")
def built() -> dict:
    return build_plot_bindings()


@pytest.mark.parametrize("rel", ["omai/data/plot_bindings.json", "docs/data/plot_bindings.json"])
def test_committed_files_match_the_live_map(built, rel):
    # A re-minted node or operator uid makes the committed file stale.
    assert json.loads((_ROOT / rel).read_text()) == built


def test_schema_accepts_built_and_rejects_unknown_keys(built):
    validate_plot_bindings(built)
    bad = copy.deepcopy(built)
    bad["plots"][0]["x"]["colour"] = "red"
    with pytest.raises(jsonschema.ValidationError):
        validate_plot_bindings(bad)


def _seed(plot_id: str, **edits) -> dict:
    seeds = copy.deepcopy(_SEEDS)
    plot = next(p for p in seeds["plots"] if p["id"] == plot_id)
    for path, value in edits.items():
        target = plot
        *head, last = path.split("__")
        for key in head:
            target = target[key]
        if value is None:
            target.pop(last)
        else:
            target[last] = value
    seeds["plots"] = [plot]
    return seeds


@pytest.mark.parametrize("plot_id, edits, message", [
    ("phonon.dos", {"operators": ["compute_phonon_dos"]}, "is not an operator"),
    ("phonon.dos", {"operators": ["solve_ground_state"]}, "neither reads nor writes"),
    ("phonon.dos", {"x__node": "PhononDensity", "y__node": "PhononDensity"}, "is not a map node"),
    ("phonon.dos", {"y__unit": "linear_THz"}, "not inverse_frequency"),
    ("phonon.dos", {"x__unit": "states/THz"}, "is not registered"),
    ("phonon.cumulative-kappa-mfp", {"x__index": "mfp"}, "not a continuous axis"),
    ("phonon.cumulative-kappa-mfp", {"x__index": "omega"}, "carries no index"),
    ("phonon.cumulative-kappa-mfp", {"y__reduce": None}, "one free index"),
    ("phonon.cumulative-kappa-mfp", {"y__reduce": {"rule": "mean_diagonal", "indices": ["alpha", "mfp_bin"]}},
     "two cartesian indices"),
    ("dft.energy-volume", {"relation": "field"}, "one free index"),
    ("dft.energy-volume", {"x__unit": "angstrom"}, "is not volume"),
    ("dft.energy-volume", {"operators": ["compute_dos"]}, "neither reads nor writes"),
])
def test_seed_errors_name_the_fault(plot_id, edits, message):
    with pytest.raises(ValueError, match=message):
        build_plot_bindings(_seed(plot_id, **edits))


def test_no_identity_code_reads_plot_bindings():
    # The map's hashes cannot move with a plot when no other module imports it.
    readers = [p.relative_to(_ROOT).as_posix() for p in (_ROOT / "omai").rglob("*.py")
               if p.name != "plot_bindings.py" and "plot_bindings" in p.read_text(encoding="utf-8")]
    assert readers == []


def test_lookup_by_node_and_operator():
    assert [p["id"] for p in plot_bindings_for("PhononDOS", kind="node")] == ["phonon.dos"]
    assert [p["id"] for p in plot_bindings_for("fourier_to_dos", kind="operator")] == ["phonon.dos"]
    assert [p["id"] for p in plot_bindings_for("CellVolume")] == ["dft.energy-volume"]
    assert plot_bindings_for("PhononDOS", kind="operator") == []
    rows = plot_bindings_for("TotalEnergy")
    rows[0]["x"]["unit"] = "changed"
    assert plot_bindings_for("TotalEnergy")[0]["x"]["unit"] == "angstrom_cubed"
