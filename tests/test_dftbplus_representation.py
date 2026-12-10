"""Tests for the DFTB+ tight-binding electronic structure representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.dftbplus import (
    DFTBPLUS_FORCES,
    DFTBPLUS_STRESS,
    DFTBPLUS_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "GPa",
}


def test_dftbplus_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "dftbplus" in codes
    df = codes["dftbplus"]
    assert set(df) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert df[node_id]["unit"] == expected_unit, node_id


def test_dftbplus_credits_brief_and_anchors():
    cr = CODE_CREDITS["dftbplus"]
    assert cr["name"] == "DFTB+"
    assert cr["license"] == "LGPL-3.0-or-later"
    assert cr["doi"] == "10.1021/acs.jpca.5c01146"
    assert briefs.validate(briefs.load("dftbplus")) == []
    assert "main.F90:7753-7754" in DFTBPLUS_STRESS.code_api["sigma"]
    assert "compression-positive" in DFTBPLUS_STRESS.code_api["sigma"]
    assert "mainio.F90:3703-3708" in DFTBPLUS_FORCES.code_api["F"]
    assert "mainio.F90:3534,6193" in DFTBPLUS_TOTAL_ENERGY.code_api["E_tot"]


def test_dftbplus_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "dftbplus.json").read_text(encoding="utf-8"))
    assert scan["code"] == "dftbplus"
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


def test_dftbplus_total_energy_declares_one_variant():
    from omai.dft_ground_state.representation.dftbplus import (
        DFTBPLUS_FORCES,
        DFTBPLUS_TOTAL_ENERGY,
    )

    assert "are not this node" in DFTBPLUS_TOTAL_ENERGY.notes
    assert "getenergies.F90:377" in DFTBPLUS_TOTAL_ENERGY.notes
    assert "Force related energy" in DFTBPLUS_FORCES.notes


def test_dftbplus_stress_scope_and_sign_anchor():
    from omai.dft_ground_state.representation.dftbplus import DFTBPLUS_STRESS

    # main.F90:7801 is the external-field term, not the general stress
    assert "7801" not in DFTBPLUS_STRESS.code_api["sigma"]
    assert "initprogram.F90:1532,1840,2178-2179" in DFTBPLUS_STRESS.notes


def test_dftbplus_applications_follow_the_abstracts():
    brief = briefs.load("dftbplus")
    texts = {a["source"]: a["text"] for a in brief["applications"]}
    # neither abstract names stress tensors, and the 2025 review covers DFTB extensions
    assert "stress" not in texts["Hourahine 2020"]
    assert "xTB" not in texts["Hourahine 2025"]


def test_dftbplus_forces_need_print_forces_not_calculate_forces():
    from omai.dft_ground_state.representation.dftbplus import (
        DFTBPLUS_COMPUTE_FORCES_HF,
        DFTBPLUS_FORCES,
        DFTBPLUS_STRESS,
    )

    # 26.1 reads Analysis { PrintForces } (parser.F90:5700). CalculateForces
    # halts unless an old ParserVersion converts it (oldcompat.F90:915-919).
    brief = briefs.load("dftbplus")
    workflow = " ".join(w["text"] for w in brief["workflow"])
    assert "CalculateForces" not in workflow
    assert "PrintForces" in workflow
    assert "PrintForces" in DFTBPLUS_FORCES.notes
    assert "PrintForces" in DFTBPLUS_STRESS.notes
    choice = DFTBPLUS_COMPUTE_FORCES_HF.discretization_choices["scc_tolerance"]
    assert "CalculateForces" not in choice and "PrintForces" in choice


def test_dftbplus_stress_served_from_static_runs_only():
    from omai.dft_ground_state.representation.dftbplus import DFTBPLUS_STRESS

    # mainio.F90:3793-3797 is the MD writer, which adds the ionic kinetic
    # stress (main.F90:8156). It is not a source of the served Stress.
    assert "3793" not in DFTBPLUS_STRESS.code_api["sigma"]
    assert "3794" not in DFTBPLUS_STRESS.code_api["sigma"]
    assert "static run" in DFTBPLUS_STRESS.code_api["sigma"]
    assert "main.F90:8156" in DFTBPLUS_STRESS.notes
    assert "not during MD" not in DFTBPLUS_STRESS.notes


def test_dftbplus_ground_state_conditions_separate_xtb_and_defaults():
    from omai.dft_ground_state.representation.dftbplus import (
        DFTBPLUS_SOLVE_GROUND_STATE,
    )

    choices = DFTBPLUS_SOLVE_GROUND_STATE.discretization_choices
    assert "xTB" in choices["hamiltonian_and_method"]
    assert "version" in choices["hamiltonian_and_method"]
    assert "Yes or No" in choices["scc_and_kpoints"]
    assert "300 K" in choices["filling_and_temperature"]
    for model in ("SlaterKirkwood", "LennardJones", "DftD3", "SimpleDftD3", "DftD4", "TS", "MBD"):
        assert model in choices["dispersion_and_third_order"], model
    assert "periodic ground-state" not in DFTBPLUS_SOLVE_GROUND_STATE.notes


def test_dftbplus_brief_keeps_stress_to_periodic_cells_and_forces_to_one_unit():
    brief = briefs.load("dftbplus")
    assert "molecules (" not in brief["hero"]["text"]
    assert "periodic cells" in brief["hero"]["text"]
    assert "for periodic cells, stress" in brief["claim"]
    titles = [f["title"] for f in brief["features"]]
    assert not any(t.startswith("Dual-unit") for t in titles)
    # default Differentiation is FiniteDiff (parser.F90:3663-3670)
    rendered = brief["claim"] + brief["hero"]["text"]
    assert "nalytical" not in rendered
    licence = next(f for f in brief["features"] if f["title"].startswith("LGPL"))
    assert "dftb.org" in licence["text"]


def test_dftbplus_slater_koster_text_and_gaussian_filling():
    from omai.dft_ground_state.representation.dftbplus import (
        DFTBPLUS_SOLVE_GROUND_STATE,
    )

    licence = next(f for f in briefs.load("dftbplus")["features"] if f["title"].startswith("LGPL"))
    # README.rst:96-100 says where to download the sets, not their terms
    assert "own terms" not in licence["text"]
    assert "Gaussian" in DFTBPLUS_SOLVE_GROUND_STATE.discretization_choices["filling_and_temperature"]
