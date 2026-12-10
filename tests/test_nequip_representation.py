"""Tests for the NequIP E(3)-equivariant interatomic potential representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.nequip import (
    NEQUIP_FORCES,
    NEQUIP_STRESS,
    NEQUIP_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
    "PotentialEnergyFitError": "ev_per_atom",
    "PotentialForceFitError": "eV_per_A",
}


def test_nequip_representation_reuses_six_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "nequip" in codes
    nq = codes["nequip"]
    assert set(nq) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert nq[node_id]["unit"] == expected_unit, node_id


def test_nequip_credits_brief_and_anchors():
    cr = CODE_CREDITS["nequip"]
    assert cr["name"] == "NequIP"
    assert cr["license"] == "MIT"
    assert cr["doi"] == "10.1039/D5DD00423C"
    assert briefs.validate(briefs.load("nequip")) == []
    assert "grad_output.py:238-268,275" in NEQUIP_STRESS.code_api["sigma"]
    assert "tensile-positive" in NEQUIP_STRESS.code_api["sigma"]
    assert "grad_output.py:217-229" in NEQUIP_FORCES.code_api["F"]
    assert "ase.py:111-120" in NEQUIP_TOTAL_ENERGY.code_api["E_tot"]


def test_nequip_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "nequip.json").read_text(encoding="utf-8"))
    assert scan["code"] == "nequip"
    assert scan["non_duplication_audit"]["new_nodes_added"] == 0
    assert scan["non_duplication_audit"]["new_edges_added"] == 0
    graph = json.loads((ROOT / "docs" / "data" / "graph.json").read_text(encoding="utf-8"))
    uid_by_id = {n["id"]: n["uid"] for n in graph["nodes"]}
    scanned_ids = set()
    for row in scan["non_duplication_audit"]["reused_nodes"]:
        nid = row["node_id"]
        scanned_ids.add(nid)
        assert uid_by_id[nid] == row["node_uid"], nid
        assert EXPECTED_UNITS[nid] == row["unit"], nid
    assert scanned_ids == set(EXPECTED_UNITS)


def test_nequip_stress_needs_a_fully_periodic_cell():
    from omai.dft_ground_state.representation.nequip import NEQUIP_STRESS

    assert "all three" in NEQUIP_STRESS.notes
    assert "grad_output.py:251-264" in NEQUIP_STRESS.notes
    assert "data/ase.py:146-165" in NEQUIP_STRESS.notes


def test_nequip_hashes_the_compiled_file_loaded():
    from omai.dft_ground_state.representation.nequip import NEQUIP_POTENTIAL

    assert "compiled file actually loaded" in NEQUIP_POTENTIAL.notes
    assert "mixins.py:25-78" in NEQUIP_POTENTIAL.code_api["potential"]
    assert "float32 vs float64" not in NEQUIP_POTENTIAL.notes


def test_nequip_tan_application_follows_the_abstract():
    brief = briefs.load("nequip")
    (app,) = [a for a in brief["applications"] if a["source"] == "Tan 2026"]
    # the abstract credits the 5-18x speed-up to AOT Inductor and Allegro kernels together
    assert "first" not in app["text"]
    assert "Allegro kernels" in app["text"]


def test_nequip_fit_error_conditions_match_the_node():
    from omai.dft_ground_state.representation.nequip import (
        NEQUIP_POTENTIAL_ENERGY_FIT_ERROR,
    )

    notes = NEQUIP_POTENTIAL_ENERGY_FIT_ERROR.notes
    assert "model form" in notes
    assert "base model" in notes
    assert "test_metrics" in notes
    assert "best checkpoint" in notes


def test_nequip_tan_benchmark_names_its_baseline():
    brief = briefs.load("nequip")
    (app,) = [a for a in brief["applications"] if a["source"] == "Tan 2026"]
    # the paper benchmarks Allegro models in LAMMPS against TorchScript builds
    assert "Allegro models" in app["text"]
    assert "TorchScript" in app["text"]
