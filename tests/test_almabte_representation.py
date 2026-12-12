"""Tests for the almaBTE phonon thermal transport representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS
from omai.thermal_transport.representation.almabte import (
    ALMABTE_THERMAL_CONDUCTIVITY_DIRECT,
    ALMABTE_THERMAL_CONDUCTIVITY_RTA,
    ALMABTE_VOLUMETRIC_HEAT_CAPACITY,
)

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "VolumetricHeatCapacity": "J_per_m3_per_K",
    "ThermalConductivity[bte_solver=rta]": "W_per_m_per_K",
    "ThermalConductivity[bte_solver=direct_inverse]": "W_per_m_per_K",
}


def test_almabte_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "almabte" in codes
    ab = codes["almabte"]
    assert set(ab) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert ab[node_id]["unit"] == expected_unit, node_id


def test_almabte_credits_brief_and_anchors():
    cr = CODE_CREDITS["almabte"]
    assert cr["name"] == "almaBTE"
    assert cr["license"] == "Apache-2.0"
    assert cr["doi"] == "10.1016/j.cpc.2017.06.023"
    assert briefs.validate(briefs.load("almabte")) == []
    assert "kappa_Tsweep.cpp:416-417,505-506" in ALMABTE_VOLUMETRIC_HEAT_CAPACITY.code_api["C_V_vol"]
    assert "kappa_Tsweep.cpp:453" in ALMABTE_THERMAL_CONDUCTIVITY_RTA.code_api["kappa"]
    assert "beyondRTA::calc_kappa" in ALMABTE_THERMAL_CONDUCTIVITY_DIRECT.code_api["kappa"]


def test_almabte_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "almabte.json").read_text(encoding="utf-8"))
    assert scan["code"] == "almabte"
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


def test_almabte_full_bte_solver_and_unstable_runs():
    from omai.thermal_transport.representation.almabte import (
        ALMABTE_THERMAL_CONDUCTIVITY_DIRECT,
    )

    notes = ALMABTE_THERMAL_CONDUCTIVITY_DIRECT.notes
    # BiCGSTAB or partial-pivot LU (beyondRTA.cpp:412-431), and a residual
    # above 1e-3 only warns (435-439)
    assert "beyondRTA.cpp:412-431" in notes
    assert "beyondRTA.cpp:435-439" in notes and "is not served" in notes


def test_almabte_specs_share_one_condition_set_and_skip_projection():
    import omai.thermal_transport.representation.almabte as ab
    from omai.representation.adapter import OperatorRepresentationSpec

    # no operator spec borrowed from another code
    assert not [v for v in vars(ab).values() if isinstance(v, OperatorRepresentationSpec)]
    for spec in (
        ab.ALMABTE_VOLUMETRIC_HEAT_CAPACITY,
        ab.ALMABTE_THERMAL_CONDUCTIVITY_RTA,
        ab.ALMABTE_THERMAL_CONDUCTIVITY_DIRECT,
    ):
        assert spec.notes.endswith(ab.CONDITIONS), spec.space.name
    for spec in (ab.ALMABTE_THERMAL_CONDUCTIVITY_RTA, ab.ALMABTE_THERMAL_CONDUCTIVITY_DIRECT):
        assert "transportAxis" in spec.notes and "not served" in spec.notes
    for key in ("gridA", "FORCE_CONSTANTS_3RD", "_metadata", "BORN", "mix fractions",
                "SHA-256 of the .h5", "scalebroad 0.1", "no boundary", "stdout log",
                "superlattice", "iterative"):
        assert key in ab.CONDITIONS, key


def test_almabte_brief_names_the_real_input_files():
    brief = briefs.load("almabte")
    build = next(w for w in brief["workflow"] if w["title"].startswith("Build"))
    # VCAbuilder reads FORCE_CONSTANTS and FORCE_CONSTANTS_3RD (VCAbuilder.cpp:294-304)
    assert "FORCE_CONSTANTS_2ND" not in build["text"]
    assert "_3RD" in build["text"] and "_metadata" in build["text"] and "BORN" in build["text"]
    titles = " ".join(f["title"] for f in brief["features"])
    assert "defect" not in titles
    assert "arbitrary" not in " ".join(a["text"] for a in brief["applications"])


def test_almabte_cbulk_drops_the_gamma_acoustic_excess():
    from omai.thermal_transport.representation.almabte import (
        ALMABTE_VOLUMETRIC_HEAT_CAPACITY,
    )

    # enforce_asr zeroes the 3 Gamma acoustic modes (qpoint_grid.hpp:70-72) and
    # bose_einstein_kernel returns 1 for them (utilities.hpp:330-331)
    assert "3 kB / (N_q V_cell)" in ALMABTE_VOLUMETRIC_HEAT_CAPACITY.code_api["C_V_vol"]
    k_b, n_q, v_cell = 1.380649e-23, 24**3, 0.0400e-27  # Si on 24^3, m^3
    excess = 3 * k_b / (n_q * v_cell)
    assert round(excess) == 75
    assert "75 J/(m^3*K)" in ALMABTE_VOLUMETRIC_HEAT_CAPACITY.notes


def test_almabte_serves_bulk_runs_only():
    from omai.thermal_transport.representation.almabte import (
        ALMABTE_THERMAL_CONDUCTIVITY_DIRECT,
        ALMABTE_THERMAL_CONDUCTIVITY_RTA,
    )

    for spec in (ALMABTE_THERMAL_CONDUCTIVITY_RTA, ALMABTE_THERMAL_CONDUCTIVITY_DIRECT):
        assert "uperlattice runs are not served" in spec.notes
        assert "lower triangle is filled by symmetry" in spec.notes
        assert "six significant digits" in spec.notes
    # kappa_Tsweep detects superlattices from HDF5 subgroups (277-293)
    assert "beyondRTA.cpp:105-108,128-140" in ALMABTE_THERMAL_CONDUCTIVITY_DIRECT.notes


def test_almabte_rendered_text_has_no_internal_wording():
    import re

    brief = briefs.load("almabte")
    text = " ".join(d["text"] for d in brief["detail"]) + " ".join(
        f["text"] for f in brief["features"]
    )
    assert "map identit" not in text
    # every mention of line 412 names its file
    assert not re.search(r"(?<!kappa_Tsweep\.cpp )line 412", text)
