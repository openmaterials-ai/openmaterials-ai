"""Tests for the CP2K GPW/GAPW DFT representation.

Verifies zero map identity churn (no new nodes or edges), exact reuse of six
existing Ground state / Sources nodes, primary-source GPL-2.0-or-later credits,
and scans/cp2k.json consistency.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "GPa",
    "BandGap": "ev",
    "MagneticMoment": "mu_B",
}


def test_cp2k_representation_reuses_six_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "cp2k" in codes
    cp2k = codes["cp2k"]
    assert set(cp2k) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert cp2k[node_id]["unit"] == expected_unit, node_id


def test_cp2k_credits_are_gpl2_or_later_and_cited():
    cr = CODE_CREDITS["cp2k"]
    assert cr["name"] == "CP2K"
    assert cr["license"] == "GPL-2.0-or-later"
    assert cr["doi"] == "10.1063/5.0007045"
    assert "Kuhne" in cr["citation"]
    assert cr["url"] == "https://www.cp2k.org"


def test_cp2k_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "cp2k.json").read_text(encoding="utf-8"))
    assert scan["code"] == "cp2k"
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
