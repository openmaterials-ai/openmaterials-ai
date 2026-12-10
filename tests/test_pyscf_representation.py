"""Tests for the PySCF / GPU4PySCF molecular quantum chemistry representation.

Verifies zero map identity churn (no new nodes or edges), exact reuse of the
seven existing Ground state / Molecular / Stability nodes, primary-source
Apache-2.0 credits, and scans/pyscf.json consistency.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "HOMOLUMOGap": "ev",
    "BondDissociationEnergy": "ev",
    "MolecularFrequency": "inverse_cm",
    "ReactionBarrier[construction=neb_mep]": "ev",
    "ReactionEnergy": "ev",
}


def test_pyscf_representation_reuses_seven_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "pyscf" in codes
    pyscf = codes["pyscf"]
    assert set(pyscf) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert pyscf[node_id]["unit"] == expected_unit, node_id


def test_pyscf_credits_are_apache2_and_cited():
    cr = CODE_CREDITS["pyscf"]
    assert cr["name"] == "PySCF"
    assert cr["license"] == "Apache-2.0"
    assert cr["doi"] == "10.1063/5.0006074"
    assert "Sun" in cr["citation"]
    assert cr["url"] == "https://pyscf.org"
    assert "gpu4pyscf" in cr["license_source"]


def test_pyscf_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "pyscf.json").read_text(encoding="utf-8"))
    assert scan["code"] == "pyscf"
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
