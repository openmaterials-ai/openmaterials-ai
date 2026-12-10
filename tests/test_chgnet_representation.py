"""Tests for the CHGNet universal graph neural network potential representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.chgnet import (
    CHGNET_FORCES,
    CHGNET_POTENTIAL,
    CHGNET_SOLVE_GROUND_STATE,
    CHGNET_STRESS,
    CHGNET_TOTAL_ENERGY,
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


def test_chgnet_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "chgnet" in codes
    ch = codes["chgnet"]
    assert set(ch) == set(EXPECTED_UNITS)
    # CHGNet emits |m| (torch.abs), while MagneticMoment is the signed site moment.
    assert "MagneticMoment" not in ch
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert ch[node_id]["unit"] == expected_unit, node_id


def test_chgnet_credits_brief_and_anchors():
    cr = CODE_CREDITS["chgnet"]
    assert cr["name"] == "CHGNet"
    assert cr["license"] == "BSD-3-Clause-LBNL"
    assert cr["doi"] == "10.1038/s42256-023-00716-3"
    assert "5, 1031-1041 (2023)" in cr["citation"]
    assert "8d04abc467630b30cd8349c2fe12eeab10f62171" in cr["license_source"]
    assert "2025-09-22" in cr["license_source"]

    brief = briefs.load("chgnet")
    assert briefs.validate(brief) == []

    for needle in ("atom_graph_cutoff", "bond_graph_cutoff", "composition_model", "on_isolated_atoms", "mlp_out_bias"):
        assert needle in CHGNET_POTENTIAL.notes, needle

    assert "dynamics.py:166-178" in CHGNET_TOTAL_ENERGY.code_api["E_tot"]
    assert "AtomRef" in CHGNET_TOTAL_ENERGY.notes
    assert "model.py:521-524" in CHGNET_FORCES.code_api["F"]
    assert "tensile-positive" in CHGNET_STRESS.code_api["sigma"]
    assert "ase.units.GPa" in CHGNET_STRESS.code_api["sigma"]
    assert "160.21766208" in CHGNET_STRESS.notes
    assert "CODATA 2014" in CHGNET_STRESS.notes
    assert "MaterialsProject2020Compatibility" in CHGNET_TOTAL_ENERGY.notes
    assert "not a raw Kohn-Sham total energy" in CHGNET_TOTAL_ENERGY.notes
    assert "energy zero" not in CHGNET_TOTAL_ENERGY.notes.replace("not a constant energy zero", "")
    assert "10.1038/s41524-025-01796-y" in CHGNET_POTENTIAL.notes
    detail = " ".join(d["text"] for d in brief["detail"])
    assert "(Deng 2023; CHGNet README). Version 0.4.2 ships" in detail
    assert "cutoffs_and_composition_model" in CHGNET_SOLVE_GROUND_STATE.discretization_choices


def test_chgnet_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "chgnet.json").read_text(encoding="utf-8"))
    assert scan["code"] == "chgnet"
    assert scan["upstream_sources"][0]["tag"] == "v0.4.2"
    assert scan["upstream_sources"][0]["commit"] == "8d04abc467630b30cd8349c2fe12eeab10f62171"
    assert scan["upstream_sources"][0]["commit_date"] == "2025-09-22"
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
