"""Tests for the SIESTA numerical atomic-orbital DFT representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.siesta import (
    SIESTA_FORCES,
    SIESTA_STRESS,
    SIESTA_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
}


def test_siesta_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "siesta" in codes
    si = codes["siesta"]
    assert set(si) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert si[node_id]["unit"] == expected_unit, node_id


def test_siesta_credits_brief_and_anchors():
    cr = CODE_CREDITS["siesta"]
    assert cr["name"] == "SIESTA"
    assert cr["license"] == "GPL-3.0-only"
    assert cr["doi"] == "10.1063/5.0005077"
    assert briefs.validate(briefs.load("siesta")) == []
    assert "write_subs.F:149-153" in SIESTA_STRESS.code_api["sigma"]
    assert "tensile-positive" in SIESTA_STRESS.code_api["sigma"]
    assert "write_subs.F:781,818" in SIESTA_FORCES.code_api["F"]
    assert "write_subs.F:627" in SIESTA_TOTAL_ENERGY.code_api["E_tot"]


def test_siesta_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "siesta.json").read_text(encoding="utf-8"))
    assert scan["code"] == "siesta"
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
