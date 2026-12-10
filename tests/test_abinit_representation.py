"""Tests for the ABINIT plane-wave / PAW DFT representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai.dft_ground_state.representation.abinit import (
    ABINIT_BAND_GAP,
    ABINIT_FORCES,
    ABINIT_STRESS,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "GPa",
    "BandGap": "ev",
}


def test_abinit_representation_reuses_five_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "abinit" in codes
    ab = codes["abinit"]
    assert set(ab) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert ab[node_id]["unit"] == expected_unit, node_id


def test_abinit_credits_are_gpl3_only_and_cite_verstraete_2025():
    cr = CODE_CREDITS["abinit"]
    assert cr["name"] == "ABINIT"
    assert cr["license"].startswith("GPL-3.0-only")
    assert "Apache-2.0" in cr["license"]
    assert cr["doi"] == "10.1063/5.0288278"
    assert "Verstraete" in cr["citation"]


def test_abinit_api_pins_verified_upstream_anchors():
    sigma_api = ABINIT_STRESS.code_api["sigma"]
    assert "m_gstate.F90:2425-2439" in sigma_api
    assert "tensile-positive" in sigma_api
    assert "negated" in sigma_api
    assert "29421.01576" in sigma_api
    assert "29421.026" not in sigma_api

    forces_api = ABINIT_FORCES.code_api["F"]
    assert "cartesian forces (hartree/bohr) at end:" in forces_api
    assert "m_gstate.F90:2184" in forces_api

    gap_api = ABINIT_BAND_GAP.code_api["E_gap"]
    assert "abinit log (stdout)" in gap_api
    assert "=== Gap info ===" in gap_api
    assert "m_ebands.F90:3019-3021" in gap_api
    assert "abinit.abo" not in gap_api
    assert "prteig" not in gap_api


def test_abinit_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "abinit.json").read_text(encoding="utf-8"))
    assert scan["code"] == "abinit"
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
