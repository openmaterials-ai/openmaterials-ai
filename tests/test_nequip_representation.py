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
    assert "grad_output.py:249-275" in NEQUIP_STRESS.code_api["sigma"]
    assert "tensile-positive" in NEQUIP_STRESS.code_api["sigma"]
    assert "grad_output.py:224-229" in NEQUIP_FORCES.code_api["F"]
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
