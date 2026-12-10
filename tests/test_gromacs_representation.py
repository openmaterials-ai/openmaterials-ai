"""Tests for the GROMACS classical MD representation.

Verifies zero map identity churn (no new nodes or edges), exact reuse of eight
existing map nodes, primary-source LGPL-2.1-or-later credits, and scans/gromacs.json
consistency.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "TotalEnergy": "ev",
    "Temperature": "kelvin",
    "Pressure": "GPa",
    "MassDensity": "kg_per_m3",
    "Trajectory": None,
    "MeanSquaredDisplacement": None,
    "VelocityAutocorrelation": None,
}


def test_gromacs_representation_reuses_eight_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "gromacs" in codes
    gmx = codes["gromacs"]
    assert set(gmx) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert gmx[node_id]["unit"] == expected_unit, node_id


def test_gromacs_credits_are_lgpl21_and_cited():
    cr = CODE_CREDITS["gromacs"]
    assert cr["name"] == "GROMACS"
    assert cr["license"] == "LGPL-2.1-or-later"
    assert cr["doi"] == "10.5281/zenodo.23102386"
    assert "GROMACS 2026.4" in cr["citation"]
    assert "Abraham" in cr["citation"]
    assert cr["url"] == "https://www.gromacs.org"


def test_gromacs_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "gromacs.json").read_text(encoding="utf-8"))
    assert scan["code"] == "gromacs"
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
