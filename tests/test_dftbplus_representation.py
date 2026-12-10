"""Tests for the DFTB+ tight-binding electronic structure representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.dftbplus import (
    DFTBPLUS_FORCES,
    DFTBPLUS_STRESS,
    DFTBPLUS_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "GPa",
}


def test_dftbplus_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "dftbplus" in codes
    df = codes["dftbplus"]
    assert set(df) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert df[node_id]["unit"] == expected_unit, node_id


def test_dftbplus_credits_brief_and_anchors():
    cr = CODE_CREDITS["dftbplus"]
    assert cr["name"] == "DFTB+"
    assert cr["license"] == "LGPL-3.0-or-later"
    assert cr["doi"] == "10.1021/acs.jpca.5c01146"
    assert briefs.validate(briefs.load("dftbplus")) == []
    assert "main.F90:7753-7754" in DFTBPLUS_STRESS.code_api["sigma"]
    assert "compression-positive" in DFTBPLUS_STRESS.code_api["sigma"]
    assert "mainio.F90:3704-3708" in DFTBPLUS_FORCES.code_api["F"]
    assert "mainio.F90:3534,6193" in DFTBPLUS_TOTAL_ENERGY.code_api["E_tot"]


def test_dftbplus_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "dftbplus.json").read_text(encoding="utf-8"))
    assert scan["code"] == "dftbplus"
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
