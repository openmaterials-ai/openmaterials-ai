"""Tests for the BAMBOO liquid-electrolyte MLFF representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.map_data import DOMAINS, build_codes
from omai.molecular.representation.bamboo import (
    BAMBOO_DIFFUSIVITY,
    BAMBOO_MASS_DENSITY,
    BAMBOO_MEAN_POTENTIAL_ENERGY,
    BAMBOO_POTENTIAL,
    BAMBOO_STRUCTURE,
)
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Potential": None,
    "Structure": None,
    "MassDensity": "gram_per_cm3",
    "MeanPotentialEnergy": "ev_per_atom",
    "Diffusivity": "cm^2/s",
}


def test_bamboo_representation_reuses_five_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "bamboo" in codes
    bm = codes["bamboo"]
    assert set(bm) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert bm[node_id]["unit"] == expected_unit, node_id


def test_bamboo_credits_are_gpl2_and_cited():
    cr = CODE_CREDITS["bamboo"]
    assert cr["name"] == "BAMBOO"
    assert cr["license"] == "GPL-2.0-or-later"
    assert cr["doi"] == "10.1038/s42256-025-01009-7"
    assert "X. Han" in cr["citation"]
    assert "7, 543-552 (2025)" in cr["citation"]
    assert "386ac0f256eb" in cr["license_source"]
    assert "2026-03-24" in cr["license_source"]


def test_bamboo_brief_and_anchors_are_pinned():
    brief = briefs.load("bamboo")
    assert briefs.validate(brief) == []
    assert "at inference" in brief["hero"]["text"]
    assert "386ac0f (2026-03-24)" in brief["features"][2]["text"]
    assert brief["facts"][0]["label"] == "license in the source headers"

    assert "pair/src/pair_bamboo.cpp:146-243" in BAMBOO_POTENTIAL.code_api["potential"]
    for needle in ("Kokkos", "rcut_net", "rcut_coul", "rcut_disp", "edge_mode", "kspace_style", "a4 = 7.75"):
        assert needle in BAMBOO_POTENTIAL.notes, needle

    assert "molecule IDs" in BAMBOO_STRUCTURE.notes
    assert "0 atm" in BAMBOO_MASS_DENSITY.notes

    assert "0.043364104241800934" in BAMBOO_MEAN_POTENTIAL_ENERGY.code_api["U_bar"]
    assert "NVT production rows" in BAMBOO_MEAN_POTENTIAL_ENERGY.code_api["U_bar"]
    for needle in ("electronegativity", "PPPM", "qsum_qsq", "qeq_force"):
        assert needle in BAMBOO_MEAN_POTENTIAL_ENERGY.notes, needle

    assert "dump_nvt.lammpstrj" in BAMBOO_DIFFUSIVITY.code_api["D"]
    assert "compute msd com yes" in BAMBOO_DIFFUSIVITY.notes


def test_bamboo_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "bamboo.json").read_text(encoding="utf-8"))
    assert scan["code"] == "bamboo"
    assert "2026-03-24" in scan["upstream_sources"][0]["release"]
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
