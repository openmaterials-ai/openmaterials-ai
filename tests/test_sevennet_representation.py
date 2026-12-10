"""Tests for the SevenNet E(3)-equivariant interatomic potential representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.sevennet import (
    SEVENNET_FORCES,
    SEVENNET_STRESS,
    SEVENNET_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
}


def test_sevennet_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "sevennet" in codes
    sn = codes["sevennet"]
    assert set(sn) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert sn[node_id]["unit"] == expected_unit, node_id


def test_sevennet_credits_brief_and_anchors():
    cr = CODE_CREDITS["sevennet"]
    assert cr["name"] == "SevenNet"
    assert cr["license"] == "MIT"
    assert cr["doi"] == "10.1021/acs.jctc.4c00190"
    assert briefs.validate(briefs.load("sevennet")) == []
    assert "calculator.py:198-202" in SEVENNET_STRESS.code_api["sigma"]
    assert "energy zero" not in SEVENNET_TOTAL_ENERGY.notes
    assert "ForceStressOutputFromEdge" in SEVENNET_FORCES.notes
    assert "(2025), doi:10.1021/jacs.4c14455" in CODE_CREDITS["sevennet"]["citation"]
    assert "[0,1,2,4,5,3]" in SEVENNET_STRESS.code_api["sigma"]
    assert "tensile-positive" in SEVENNET_STRESS.code_api["sigma"]
    assert "force_output.py:50,100" in SEVENNET_FORCES.code_api["F"]
    assert "calculator.py:194,205-206" in SEVENNET_TOTAL_ENERGY.code_api["E_tot"]


def test_sevennet_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "sevennet.json").read_text(encoding="utf-8"))
    assert scan["code"] == "sevennet"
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


def test_sevennet_stress_needs_a_periodic_cell():
    from omai.dft_ground_state.representation.sevennet import SEVENNET_STRESS

    assert "periodic cell" in SEVENNET_STRESS.notes
    assert "force_output.py:103-108" in SEVENNET_STRESS.notes
