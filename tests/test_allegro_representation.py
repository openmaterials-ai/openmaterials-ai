"""Tests for the Allegro equivariant MLIP representation.

Verifies zero map identity churn (no new nodes or edges), exact reuse of six
existing Ground state / Sources nodes, primary-source MIT credits, and
scans/allegro.json consistency.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.dft_ground_state.representation.allegro import ALLEGRO_POTENTIAL
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
    "PotentialEnergyFitError": "ev_per_atom",
    "PotentialForceFitError": "eV_per_A",
}


def test_allegro_representation_reuses_six_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "allegro" in codes
    alg = codes["allegro"]
    assert set(alg) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert alg[node_id]["unit"] == expected_unit, node_id
    assert "nequip.integrations.ase.NequIPCalculator" in ALLEGRO_POTENTIAL.code_api["potential"]
    assert "--target ase" in ALLEGRO_POTENTIAL.code_api["potential"]


def test_allegro_credits_are_mit_and_cited():
    cr = CODE_CREDITS["allegro"]
    assert cr["name"] == "Allegro"
    assert cr["license"] == "MIT"
    assert cr["doi"] == "10.1038/s41467-023-36329-y"
    assert "Musaelian" in cr["citation"]
    assert "Tan" in cr["citation"]
    assert cr["url"] == "https://github.com/mir-group/allegro"


def test_allegro_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "allegro.json").read_text(encoding="utf-8"))
    assert scan["code"] == "allegro"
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
