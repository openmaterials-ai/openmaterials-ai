"""Tests for the Wannier90 / BoltzWann electronic transport representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.electronic_transport.representation.wannier90 import (
    WANNIER90_ELECTRICAL_CONDUCTIVITY,
    WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY,
    WANNIER90_SEEBECK_COEFFICIENT,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "ElectricalConductivity[carrier=electronic]": "s_per_m",
    "SeebeckCoefficient": "muv_per_k",
    "ElectronicThermalConductivity": "W_per_m_per_K",
}


def test_wannier90_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "wannier90" in codes
    w90 = codes["wannier90"]
    assert set(w90) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert w90[node_id]["unit"] == expected_unit, node_id


def test_wannier90_credits_brief_and_anchors():
    cr = CODE_CREDITS["wannier90"]
    assert cr["name"] == "Wannier90"
    assert cr["license"] == "LGPL-2.1-or-later"
    assert cr["doi"] == "10.1088/1361-648X/ab51ff"
    assert briefs.validate(briefs.load("wannier90")) == []
    assert "boltzwann.F90:635-641" in WANNIER90_ELECTRICAL_CONDUCTIVITY.code_api["sigma"]
    assert "boltzwann.F90:621,661-668" in WANNIER90_SEEBECK_COEFFICIENT.code_api["S_seebeck"]
    assert "K - S * sigma * S * T" in WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY.code_api["kappa_e"]


def test_wannier90_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "wannier90.json").read_text(encoding="utf-8"))
    assert scan["code"] == "wannier90"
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
