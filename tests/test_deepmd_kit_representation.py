"""Tests for the DeePMD-kit multi-backend interatomic potential representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.deepmd_kit import (
    DEEPMD_KIT_FORCES,
    DEEPMD_KIT_STRESS,
    DEEPMD_KIT_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
}


def test_deepmd_kit_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "deepmd-kit" in codes
    dp = codes["deepmd-kit"]
    assert set(dp) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert dp[node_id]["unit"] == expected_unit, node_id


def test_deepmd_kit_credits_brief_and_anchors():
    cr = CODE_CREDITS["deepmd-kit"]
    assert cr["name"] == "DeePMD-kit"
    assert cr["license"] == "LGPL-3.0-or-later"
    assert cr["doi"] == "10.1021/acs.jctc.5c00340"
    assert briefs.validate(briefs.load("deepmd-kit")) == []
    assert "calculator.py:356-364" in DEEPMD_KIT_STRESS.code_api["sigma"]
    assert "tensile-positive" in DEEPMD_KIT_STRESS.code_api["sigma"]
    assert "calculator.py:351" in DEEPMD_KIT_FORCES.code_api["F"]
    assert "calculator.py:348-350" in DEEPMD_KIT_TOTAL_ENERGY.code_api["E_tot"]
    assert "energy zero" not in DEEPMD_KIT_TOTAL_ENERGY.notes
    assert "direct_force" in DEEPMD_KIT_FORCES.notes
    assert "ener_model.py:98-99" in DEEPMD_KIT_FORCES.notes
    brief = briefs.load("deepmd-kit")
    zeng = [f["text"] for f in brief["features"] + brief["applications"] if "Zeng 2025" in f["text"] or f.get("source") == "Zeng 2025"]
    assert zeng and not any("Paddle" in t.split("Zeng 2025")[0] for t in zeng)


def test_deepmd_kit_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "deepmd-kit.json").read_text(encoding="utf-8"))
    assert scan["code"] == "deepmd-kit"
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
