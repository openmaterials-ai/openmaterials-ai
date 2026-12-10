"""Tests for the eOn saddle-point / AKMC representation.

Verifies zero map identity churn (no new nodes or edges), exact reuse of three
existing Sources / Diffusion / Molecular nodes, primary-source BSD-3-Clause
credits (citing CITATION.cff Zenodo DOI), and scans/eon.json consistency.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "MigrationBarrier": "ev",
    "ReactionBarrier[construction=neb_mep]": "ev",
}


def test_eon_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "eon" in codes
    eon = codes["eon"]
    assert set(eon) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert eon[node_id]["unit"] == expected_unit, node_id


def test_eon_credits_are_bsd3_and_cited():
    cr = CODE_CREDITS["eon"]
    assert cr["name"] == "eOn"
    assert cr["license"] == "BSD-3-Clause"
    assert cr["doi"] == "10.5281/zenodo.18529495"
    assert "Chill" in cr["citation"]
    assert cr["url"] == "https://github.com/TheochemUI/eOn"


def test_eon_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "eon.json").read_text(encoding="utf-8"))
    assert scan["code"] == "eon"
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
