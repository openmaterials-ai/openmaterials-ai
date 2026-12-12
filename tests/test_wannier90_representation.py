"""Tests for the Wannier90 / BoltzWann electronic transport representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.electronic_transport.representation.wannier90 import (
    WANNIER90_ELECTRICAL_CONDUCTIVITY,
    WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY,
    WANNIER90_SEEBECK_COEFFICIENT,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "ElectricalConductivity[carrier=electronic]": "s_per_m",
    "SeebeckCoefficient": "muv_per_k",
    "ElectronicThermalConductivity": "W_per_m_per_K",
}


def test_wannier90_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "wannier90" in codes
    w90 = codes["wannier90"]
    assert set(w90) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert w90[node_id]["unit"] == expected_unit, node_id


def test_wannier90_credits_brief_and_anchors():
    cr = CODE_CREDITS["wannier90"]
    assert cr["name"] == "Wannier90"
    assert cr["license"] == "LGPL-2.1-or-later"
    assert cr["doi"] == "10.1088/1361-648X/ab51ff"
    assert briefs.validate(briefs.load("wannier90")) == []
    assert "boltzwann.F90:635-641" in WANNIER90_ELECTRICAL_CONDUCTIVITY.code_api["sigma"]
    assert "boltzwann.F90:479,495-496,635-657" in WANNIER90_SEEBECK_COEFFICIENT.code_api["S_seebeck"]
    assert "K - T * S^T * sigma * S" in WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY.code_api["kappa_e"]


def test_wannier90_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "wannier90.json").read_text(encoding="utf-8"))
    assert scan["code"] == "wannier90"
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


def test_wannier90_records_tau_spin_and_2d_conventions():
    from omai.electronic_transport.representation.wannier90 import (
        CONDITIONS,
        WANNIER90_ELECTRICAL_CONDUCTIVITY,
        WANNIER90_SEEBECK_COEFFICIENT,
    )

    # TDF * relax_time (boltzwann.F90:1495), spin factor 2 or 1 (1318-1319),
    # divided by the cell volume (1088-1092)
    sigma = WANNIER90_ELECTRICAL_CONDUCTIVITY.notes
    assert "boltzwann.F90:1495" in sigma
    assert "boltzwann.F90:1318-1319,1390,1446-1458" in sigma
    assert "boltzwann.F90:1088-1092" in sigma
    for key in ("spinors", "boltz_2d_dir", "boltz_bandshift", "scissors_shift"):
        assert key in CONDITIONS, key
    # a zero Seebeck where det sigma = 0 is a placeholder (boltzwann.md:220-223)
    seebeck = WANNIER90_SEEBECK_COEFFICIENT.notes
    assert "boltzwann.md:220-223" in seebeck and "not served" in seebeck
    assert "asymmetric" not in seebeck


def test_wannier90_brief_credits_each_paper_with_its_own_content():
    brief = briefs.load("wannier90")
    apps = {a["source"]: a["text"] for a in brief["applications"]}
    # arXiv:1305.1587 tests on CoSb3 and CoGe3/2S3/2
    assert "CoGe3/2S3/2" in apps["Pizzi 2014"]
    # BoltzWann is Pizzi 2014, so the hero cites it for the transport tensors
    assert "Pizzi 2014" in brief["hero"]["text"]
    titles = " ".join(f["title"] for f in brief["features"])
    assert "Exact" not in titles and "Dense" not in titles


def test_wannier90_declares_no_amset_operator():
    import omai.electronic_transport.representation.wannier90 as w90
    from omai.representation.adapter import OperatorRepresentationSpec

    # edges.py:132-205 are amset's MRTA solvers with eps_0, C and omega inputs.
    # BoltzWann uses one constant tau on Wannier bands (boltzwann.F90:1495).
    ops = [v for v in vars(w90).values() if isinstance(v, OperatorRepresentationSpec)]
    assert ops == []


def test_wannier90_serves_the_mean_window_triple():
    from omai.electronic_transport.representation.wannier90 import (
        CONDITIONS,
        WANNIER90_ELECTRICAL_CONDUCTIVITY,
        WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY,
        WANNIER90_SEEBECK_COEFFICIENT,
    )

    kappa = WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY
    assert "S * sigma * S * T" not in kappa.code_api["kappa_e"]
    assert kappa.code_api["kappa_e"].startswith("tr(K)/3 - T * sigma * S^2")
    # tr(sigma S) = -tr(X) from _sigmas.dat (boltzwann.F90:479,496,555), never the S = 0 placeholder
    seebeck = WANNIER90_SEEBECK_COEFFICIENT
    assert seebeck.code_api["S_seebeck"].startswith("-tr(X)/tr(sigma)")
    assert "_sigmas.dat" in seebeck.code_api["S_seebeck"] and "_sigmas.dat" in kappa.code_api["kappa_e"]
    assert WANNIER90_ELECTRICAL_CONDUCTIVITY.code_api["sigma"].startswith("tr(sigma)/3")
    for spec, key in (
        (WANNIER90_ELECTRICAL_CONDUCTIVITY, "sigma"),
        (seebeck, "S_seebeck"),
        (kappa, "kappa_e"),
    ):
        assert "mean_window" in spec.code_api[key], key
        assert "trace/3" not in spec.code_api[key], key
        assert spec.notes.endswith(CONDITIONS), key
        assert "single spin channel" in spec.notes, key
    for key in ("boltz_tdf_smr_fixed_en_width", "boltz_kmesh_spacing", "DFT code", "component=mean_window"):
        assert key in CONDITIONS, key


def test_wannier90_kappa_e_formula_matches_the_open_circuit_tensor():
    import numpy as np

    rng = np.random.default_rng(0)
    a = rng.normal(size=(3, 3))
    sigma = a @ a.T + 3 * np.eye(3)
    x = rng.normal(size=(3, 3))
    x = x + x.T  # _sigmas.dat, symmetric
    s = -np.linalg.solve(sigma, x)  # boltzwann.F90:496
    k, t = 5 * np.eye(3), 300.0
    served = k - t * s.T @ sigma @ s
    assert np.allclose(served, k - t * x @ np.linalg.solve(sigma, x))
    assert np.allclose(served, served.T)
    # the docs' literal order K - S sigma S T differs for a general S
    assert not np.allclose(served, k - t * s @ sigma @ s)


def test_wannier90_brief_states_the_open_circuit_tensor():
    brief = briefs.load("wannier90")
    text = " ".join(
        [f["text"] for f in brief["features"]]
        + [w["text"] for w in brief["workflow"]]
        + [d["text"] for d in brief["detail"]]
    )
    assert "S * sigma * S" not in text
    assert "K - T S^T sigma S" in text
    assert "_tdf.dat" in text
