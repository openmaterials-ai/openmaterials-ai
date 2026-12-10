"""Tests for the GPAW PAW electronic structure representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.gpaw import (
    GPAW_BAND_GAP,
    GPAW_FORCES,
    GPAW_STRESS,
    GPAW_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
    "BandGap": "ev",
    "MagneticMoment": "mu_B",
}


def test_gpaw_representation_reuses_six_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "gpaw" in codes
    gp = codes["gpaw"]
    assert set(gp) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert gp[node_id]["unit"] == expected_unit, node_id


def test_gpaw_credits_brief_and_anchors():
    cr = CODE_CREDITS["gpaw"]
    assert cr["name"] == "GPAW"
    assert cr["license"] == "GPL-3.0-or-later"
    assert cr["doi"] == "10.1063/5.0182685"
    assert briefs.validate(briefs.load("gpaw")) == []
    assert "pw/stress.py:20-69" in GPAW_STRESS.code_api["sigma"]
    assert "tensile-positive" in GPAW_STRESS.code_api["sigma"]
    assert "ase_interface.py:300-301,367" in GPAW_FORCES.code_api["F"]
    assert "ase_interface.py:292-297,366" in GPAW_TOTAL_ENERGY.code_api["E_tot"]
    assert "get_reference_energy()" in GPAW_TOTAL_ENERGY.notes
    assert "ase_interface.py:470,399-400,501,713" in GPAW_BAND_GAP.code_api["E_gap"]
    assert "409-410" not in GPAW_BAND_GAP.code_api["E_gap"]


def test_gpaw_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "gpaw.json").read_text(encoding="utf-8"))
    assert scan["code"] == "gpaw"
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


def test_gpaw_stress_is_plane_wave_only():
    from omai.dft_ground_state.representation.gpaw import GPAW_STRESS

    assert "pw/pot_calc.py:227" in GPAW_STRESS.notes
    assert "PW mode only" in GPAW_STRESS.notes


def test_gpaw_mortensen_application_follows_the_abstract():
    brief = briefs.load("gpaw")
    (app,) = [a for a in brief["applications"] if a["source"] == "Mortensen 2024"]
    # the 2024 review abstract names GPU support via CuPy, not plane-wave stress
    assert "stress" not in app["text"]
    assert "CuPy" in app["text"]


def test_gpaw_total_energy_declares_one_variant():
    from omai.dft_ground_state.representation.gpaw import GPAW_FORCES, GPAW_TOTAL_ENERGY

    assert "force_consistent=False" in GPAW_TOTAL_ENERGY.notes
    assert "is not this node" in GPAW_TOTAL_ENERGY.notes
    assert "frozen-core" in GPAW_TOTAL_ENERGY.notes
    assert "free energy" in GPAW_FORCES.notes
    brief = briefs.load("gpaw")
    assert not any("force_consistent" in w["text"] for w in brief["workflow"])


def test_gpaw_band_gap_uses_one_route():
    from omai.dft_ground_state.representation.gpaw import GPAW_BAND_GAP

    api = GPAW_BAND_GAP.code_api["E_gap"]
    assert api.startswith("ase.dft.bandgap.bandgap(calc)")
    assert " or " not in api
    assert "ibzwfs.py:599-634" in GPAW_BAND_GAP.notes
    assert "upper bound" in GPAW_BAND_GAP.notes
    assert "nbands must exceed" in GPAW_BAND_GAP.notes
