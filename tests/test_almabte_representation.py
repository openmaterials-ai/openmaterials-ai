"""Tests for the almaBTE phonon thermal transport representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS
from omai.thermal_transport.representation.almabte import (
    ALMABTE_THERMAL_CONDUCTIVITY_DIRECT,
    ALMABTE_THERMAL_CONDUCTIVITY_RTA,
    ALMABTE_VOLUMETRIC_HEAT_CAPACITY,
)

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "VolumetricHeatCapacity": "J_per_m3_per_K",
    "ThermalConductivity[bte_solver=rta]": "W_per_m_per_K",
    "ThermalConductivity[bte_solver=direct_inverse]": "W_per_m_per_K",
}


def test_almabte_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "almabte" in codes
    ab = codes["almabte"]
    assert set(ab) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert ab[node_id]["unit"] == expected_unit, node_id


def test_almabte_credits_brief_and_anchors():
    cr = CODE_CREDITS["almabte"]
    assert cr["name"] == "almaBTE"
    assert cr["license"] == "Apache-2.0"
    assert cr["doi"] == "10.1016/j.cpc.2017.06.023"
    assert briefs.validate(briefs.load("almabte")) == []
    assert "kappa_Tsweep.cpp:417,506" in ALMABTE_VOLUMETRIC_HEAT_CAPACITY.code_api["C_V_vol"]
    assert "kappa_Tsweep.cpp:391-412" in ALMABTE_THERMAL_CONDUCTIVITY_RTA.code_api["kappa"]
    assert "beyondRTA::calc_kappa" in ALMABTE_THERMAL_CONDUCTIVITY_DIRECT.code_api["kappa"]


def test_almabte_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "almabte.json").read_text(encoding="utf-8"))
    assert scan["code"] == "almabte"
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
