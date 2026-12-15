"""Tests for BallisticConductance, JunctionCurrent, and open-source transport/device specs.

Covers the coherent Landauer-Buttiker and open-boundary NEGF transport extension
(store records 418-421) together with the open-source code representations and
attribution entries added for Quantum ESPRESSO (neb.x, pp.x plot_num=11,
projwfc.x, pwcond.x), TranSIESTA/TBtrans (SIESTA 5.4.2), and ngspice (.tran
ProgrammingPulseEnergy):

  * ISQ dimensional algebra (CURRENT, CONDUCTANCE, VOLTAGE; AMPERE canonical unit)
  * Node/edge identities, DAG integrity, store records 418-421, P4 contribution
    validation against the pre-418 snapshot, catalog, semantics, and ISQ-Lean bridge
  * Code representations, PER_NODE_CREDITS[('qe', 'BallisticConductance')],
    CODE_CREDITS['transiesta'], and generated site/brief/card artifacts
  * Quantitative physics & negative/mutant gates:
      - spin-unambiguous Landauer quantum G_0 = e^2 / h (no SOC 2x double-counting)
      - finite-bias Landauer-Buttiker integral I(V), zero-bias dI/dV -> G_bal,
        electrode-reversal symmetry, and terminal current conservation (< 1e-3)
      - QE sawtooth eamp (Ha/(e a_0)) vs ESM esm_efield (Ry/(e a_0)) exact 2x ratio
      - homogeneous bulk-lead mode-counting gate |T_k(E) - N_k(E)| < 1e-3
      - ngspice transient dissipative pulse energy, capacitive separation, and
        crossing-aware bipolar compliance-overshoot excess energy 0 <= E_excess <= E_diss
  * Public-commons governance hygiene checks (SPDX licenses, attribution sources,
    material-agnostic node definitions, no emails or attribution banners).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from omai import briefs
from omai.map_data import DOMAINS, build_codes, build_graph_dict
from omai.operator.dimcheck import dimensional_report
from omai.operator.dimensions import (
    CONDUCTANCE,
    CURRENT,
    DIMENSIONS,
    ELECTRICAL_CONDUCTIVITY,
    VOLTAGE,
)
from omai.operator.identity import edge_id, node_id, node_identity
from omai.operator.registry import QUANTITY_TAGS
from omai.operator.validate import validate_dag
from omai.paper_parser import catalog
from omai.representation.adapter import CanonicalAxis, SpaceRepresentationSpec
from omai.representation.credits import CODE_CREDITS, PER_NODE_CREDITS
from omai.representation.units import AMPERE, JOULE, SIEMENS, UNITS, dimension_si_scale
from omai.semantics import resolve
from omai.store import Store

_REPO = Path(__file__).resolve().parents[1]

# Exact 2019 SI / CODATA physical constants.
_E_CHARGE = 1.602176634e-19       # C (exact)
_H_PLANCK = 6.62607015e-34        # J s (exact)
_KB_J_PER_K = 1.380649e-23        # J / K (exact)
_KB_EV_PER_K = _KB_J_PER_K / _E_CHARGE
_G0_QUANTUM = (_E_CHARGE ** 2) / _H_PLANCK  # e^2 / h (S), single spin channel
_HARTREE_EV = 27.211386245988     # eV (CODATA)
_RYDBERG_EV = _HARTREE_EV / 2.0   # 13.605693122994 eV
_BOHR_ANGSTROM = 0.529177210903   # A (CODATA)

_UID_BALLISTIC_CONDUCTANCE = "ae4fdcf135a16c49ccc05f827efce343786c7847c84cbef5a48806c3663409eb"
_UID_JUNCTION_CURRENT = "092680a86c28a62b42c30217b3da662fa754992339131ba4d402032eddf8a75a"
_UID_COMPUTE_BALLISTIC = "42bf85b7c7a561dc1b4427b1cdb844fde8f844e50fd1205e942d257211e1a5a1"
_UID_COMPUTE_JUNCTION = "94acf69a3609d39ced405e3645f002861173ca6594bea23f727f012aa5e76dd0"


def _all_nodes_edges():
    nodes, edges, seen_n, seen_e = [], [], set(), set()
    for d in DOMAINS:
        for s in d.nodes:
            if s.name not in seen_n:
                seen_n.add(s.name)
                nodes.append(s)
        for op in d.edges:
            if op.name not in seen_e:
                seen_e.add(op.name)
                edges.append(op)
    return nodes, edges


# --------------------------------------------------------------------------
# 1. Dimensions, units, nodes, operators, store records 418-421, catalog.
# --------------------------------------------------------------------------

def test_current_dimension_and_ampere_unit_algebra():
    assert CURRENT.name == "current"
    assert CURRENT.exponents == (0, 0, 0, 0, 0, 1, 0)
    assert CURRENT.canonical() == "I^1"
    assert DIMENSIONS["current"] == CURRENT
    assert sum(d.exponents == CURRENT.exponents for d in DIMENSIONS.values()) == 1

    # Ohm's law dimensional identities: I = G * V and G = I / V.
    assert (CONDUCTANCE * VOLTAGE).exponents == CURRENT.exponents
    assert (CURRENT / VOLTAGE).exponents == CONDUCTANCE.exponents

    assert UNITS["ampere"] == AMPERE
    assert AMPERE.dimension == CURRENT
    assert AMPERE.to_operator == 1.0
    assert dimension_si_scale(CURRENT) == 1.0
    assert UNITS["siemens"] == SIEMENS
    assert UNITS["joule"] == JOULE


def test_ballistic_conductance_and_junction_current_identities_and_separation():
    import omai.electronic_transport.operator.dimensions_registry  # noqa: F401
    import omai.electronic_transport.operator.vocabulary  # noqa: F401
    from omai.analog_device_metrology.operator.nodes import CONDUCTANCE_STATE
    from omai.electronic_transport.domain import SYMBOLS
    from omai.electronic_transport.operator.nodes import (
        BALLISTIC_CONDUCTANCE,
        ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
        JUNCTION_CURRENT,
    )
    from omai.operator.dimcheck import SYMBOL_DIMENSIONS
    from omai.operator.vocabulary import SPACE_SYMBOLS
    from omai.thermal_transport.operator.nodes import THERMAL_CONDUCTANCE_LANDAUER

    assert BALLISTIC_CONDUCTANCE.tier == "Electronic transport"
    assert BALLISTIC_CONDUCTANCE.field("G_bal").dimension == CONDUCTANCE
    assert BALLISTIC_CONDUCTANCE.field("G_bal").indices == ()
    assert node_identity(BALLISTIC_CONDUCTANCE)["quantity"] == "ballistic_conductance"
    assert node_identity(BALLISTIC_CONDUCTANCE)["labels"] == {}
    assert node_id(BALLISTIC_CONDUCTANCE) == _UID_BALLISTIC_CONDUCTANCE

    assert JUNCTION_CURRENT.tier == "Electronic transport"
    assert JUNCTION_CURRENT.field("I_junc").dimension == CURRENT
    assert JUNCTION_CURRENT.field("I_junc").indices == ()
    assert node_identity(JUNCTION_CURRENT)["quantity"] == "junction_current"
    assert node_identity(JUNCTION_CURRENT)["labels"] == {}
    assert node_id(JUNCTION_CURRENT) == _UID_JUNCTION_CURRENT

    # Structural separation from existing conductance/conductivity nodes.
    for other in (CONDUCTANCE_STATE, ELECTRICAL_CONDUCTIVITY_ELECTRONIC, THERMAL_CONDUCTANCE_LANDAUER):
        assert node_id(BALLISTIC_CONDUCTANCE) != node_id(other)
        assert node_id(JUNCTION_CURRENT) != node_id(other)
    assert BALLISTIC_CONDUCTANCE.field("G_bal").dimension != ELECTRICAL_CONDUCTIVITY

    # Vocabulary, symbol, dimension, and tag registration.
    assert QUANTITY_TAGS["ballistic_conductance"]
    assert QUANTITY_TAGS["junction_current"]
    assert SYMBOLS["BallisticConductance"] == r"G_{bal}"
    assert SYMBOLS["JunctionCurrent"] == r"I_{junc}"
    assert r"G_{bal}" in SPACE_SYMBOLS["BallisticConductance"]
    assert r"I_{junc}" in SPACE_SYMBOLS["JunctionCurrent"]
    assert SYMBOL_DIMENSIONS[r"G_{bal}"] == CONDUCTANCE
    assert SYMBOL_DIMENSIONS[r"I_{junc}"] == CURRENT


def test_operators_wiring_dag_and_dimensional_gate():
    from omai.electronic_transport.operator.edges import (
        compute_ballistic_conductance,
        compute_junction_current,
    )

    assert [s.name for s in compute_ballistic_conductance.inputs] == ["Structure", "Potential"]
    assert [s.name for s in compute_ballistic_conductance.outputs] == ["BallisticConductance"]
    assert compute_ballistic_conductance.schemes == {
        "method": "landauer_buttiker",
        "regime": "zero_bias_coherent",
    }
    assert compute_ballistic_conductance.is_executable_in_sympy_override is False
    assert len(compute_ballistic_conductance.auxiliary_formulas) == 1
    assert edge_id(compute_ballistic_conductance, node_id) == _UID_COMPUTE_BALLISTIC

    assert [s.name for s in compute_junction_current.inputs] == ["Structure", "Potential", "Temperature"]
    assert [s.name for s in compute_junction_current.outputs] == ["JunctionCurrent"]
    assert [(p.name, p.dimension) for p in compute_junction_current.parameters] == [(r"V_{bias}", VOLTAGE)]
    assert compute_junction_current.schemes == {
        "method": "negf_landauer",
        "regime": "finite_bias_steady_state",
    }
    assert compute_junction_current.is_executable_in_sympy_override is False
    assert len(compute_junction_current.auxiliary_formulas) == 1
    assert edge_id(compute_junction_current, node_id) == _UID_COMPUTE_JUNCTION

    nodes, edges = _all_nodes_edges()
    assert validate_dag(nodes, edges) == []
    report = dimensional_report(nodes, edges)
    assert "compute_ballistic_conductance" in report["skipped"]
    assert "compute_junction_current" in report["skipped"]
    assert report["violation"] == []


def test_store_records_418_to_421_and_p4_contribution_gate(tmp_path):
    """Records 418-421 land as one gated contribution with pinned UIDs and pass
    validate_contribution against the exact pre-418 store snapshot."""
    from omai.gates import validate_contribution

    lines = (_REPO / "map" / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 421
    recs = [json.loads(line) for line in lines[417:421]]
    assert [r["seq"] for r in recs] == [418, 419, 420, 421]
    assert [r["op"] for r in recs] == ["add_node", "add_node", "add_edge", "add_edge"]
    assert [r["payload"]["uid"] for r in recs] == [
        _UID_BALLISTIC_CONDUCTANCE,
        _UID_JUNCTION_CURRENT,
        _UID_COMPUTE_BALLISTIC,
        _UID_COMPUTE_JUNCTION,
    ]

    # Replay records 1..417 into a clean temporary store and run the P4 gate.
    pre_store_dir = tmp_path / "pre_map"
    pre_store_dir.mkdir()
    (pre_store_dir / "log.jsonl").write_text("\n".join(lines[:417]) + "\n", encoding="utf-8")
    pre_state = Store(pre_store_dir).read()
    assert _UID_BALLISTIC_CONDUCTANCE not in pre_state["nodes"]
    assert _UID_JUNCTION_CURRENT not in pre_state["nodes"]
    assert validate_contribution(recs, pre_state) == []

    live = Store(_REPO / "map").read()
    assert not live["nodes"][_UID_BALLISTIC_CONDUCTANCE].get("superseded_by")
    assert not live["nodes"][_UID_JUNCTION_CURRENT].get("superseded_by")
    assert not live["edges"][_UID_COMPUTE_BALLISTIC].get("superseded_by")
    assert not live["edges"][_UID_COMPUTE_JUNCTION].get("superseded_by")


def test_catalog_graph_lean_isq_and_semantics_cover_new_nodes():
    rows = {r["id"]: r for r in catalog.build_node_catalog()}
    assert rows["BallisticConductance"]["dimension"] == "conductance"
    assert rows["BallisticConductance"]["symbol"] == r"G_{bal}"
    assert rows["JunctionCurrent"]["dimension"] == "current"
    assert rows["JunctionCurrent"]["symbol"] == r"I_{junc}"

    graph = build_graph_dict(DOMAINS)
    node_map = {n["id"]: n for n in graph["nodes"]}
    assert node_map["BallisticConductance"]["tier"] == "Electronic transport"
    assert node_map["JunctionCurrent"]["tier"] == "Electronic transport"

    pdims = json.loads((_REPO / "docs" / "data" / "physlib_dimensions.json").read_text(encoding="utf-8"))
    by_id = {r["node"]: r for r in pdims["records"]}
    assert by_id["BallisticConductance"]["exponents"] == [-1, -2, 3, 0, 0, 2, 0]
    assert by_id["BallisticConductance"]["status"] == "encoded"
    assert by_id["JunctionCurrent"]["exponents"] == [0, 0, 0, 0, 0, 1, 0]
    assert by_id["JunctionCurrent"]["status"] == "encoded"

    lean_src = (_REPO / "lean" / "bridge" / "OMAIPhyslibDimensions.lean").read_text(encoding="utf-8")
    assert "dimension_BallisticConductance_field_G_bal" in lean_src
    assert "dimension_JunctionCurrent_field_I_junc" in lean_src

    sem = json.loads((_REPO / "docs" / "data" / "semantics.json").read_text(encoding="utf-8"))
    for phrase, expected_node in {
        "ballistic conductance": "BallisticConductance",
        "landauer conductance": "BallisticConductance",
        "quantum conductance": "BallisticConductance",
        "junction current": "JunctionCurrent",
        "negf current": "JunctionCurrent",
        "ballistic transport": "BallisticConductance",
        "negf transport": "JunctionCurrent",
    }.items():
        hits = resolve(phrase, sem, limit=3)
        assert any(h["id"] == expected_node for h in hits), (phrase, hits)


# --------------------------------------------------------------------------
# 2. Code representations, CODE_CREDITS, PER_NODE_CREDITS, and site artifacts.
# --------------------------------------------------------------------------

def test_qe_representations_and_pwcond_per_node_credit():
    from omai.analog_device_metrology.representation.qe import QE_WORK_FUNCTION
    from omai.electronic_transport.representation.qe import (
        QE_BALLISTIC_CONDUCTANCE,
        QE_ELECTRONIC_DOS,
    )
    from omai.molecular.representation.qe import QE_REACTION_BARRIER

    codes = build_codes(DOMAINS)
    qe = codes["qe"]
    assert len(qe) == 18

    # ReactionBarrier[construction=neb_mep] via neb.x.
    rb = qe["ReactionBarrier[construction=neb_mep]"]
    assert rb["unit"] == "ev"
    assert "neb.x" in rb["api"]
    assert "eamp" in QE_REACTION_BARRIER.notes and "esm_efield" in QE_REACTION_BARRIER.notes
    assert "51.4220674763" in QE_REACTION_BARRIER.notes
    assert "25.7110337382" in QE_REACTION_BARRIER.notes
    assert "max_force" in QE_REACTION_BARRIER.notes
    assert "imaginary" in QE_REACTION_BARRIER.notes

    # WorkFunction via pp.x plot_num=11 + average.x.
    wf = qe["WorkFunction"]
    assert wf["unit"] == "ev"
    assert "plot_num=11" in wf["api"]
    assert "13.605693122994" in QE_WORK_FUNCTION.notes
    assert "plateau" in QE_WORK_FUNCTION.notes

    # ElectronicDOS via projwfc.x with canonical axis.
    edos = qe["ElectronicDOS"]
    assert edos["unit"] == "per_ev"
    assert "projwfc.x" in edos["api"]
    assert QE_ELECTRONIC_DOS.canonical_axis == CanonicalAxis(name="E_dos", unit="ev", value_unit="per_ev")

    # BallisticConductance via pwcond.x + PER_NODE_CREDITS override.
    bc = qe["BallisticConductance"]
    assert bc["unit"] == "siemens"
    assert "pwcond.x" in bc["api"]
    for kw in ("NC", "USPP", "PAW", "z=0", "-npool 1", "e^2 / h", "1e-3"):
        assert kw in QE_BALLISTIC_CONDUCTANCE.notes, kw

    override = PER_NODE_CREDITS[("qe", "BallisticConductance")]
    assert override["doi"] == "10.1103/PhysRevB.70.045417"
    assert override["license"] == "GPL-2.0-or-later"
    assert "Smogunov" in override["citation"] and "Dal Corso" in override["citation"] and "Tosatti" in override["citation"]

    # Override propagates strictly to BallisticConductance, leaving other QE nodes on Giannozzi 2009.
    assert bc["doi"] == "10.1103/PhysRevB.70.045417"
    assert "Smogunov" in bc["citation"]
    assert qe["TotalEnergy"]["doi"] == "10.1088/0953-8984/21/39/395502"
    assert qe["WorkFunction"]["doi"] == "10.1088/0953-8984/21/39/395502"
    assert qe["ElectronicDOS"]["doi"] == "10.1088/0953-8984/21/39/395502"
    assert qe["ReactionBarrier[construction=neb_mep]"]["doi"] == "10.1088/0953-8984/21/39/395502"

    # Both primary and per-node citations appear on the generated QE landing page.
    qe_page = (_REPO / "docs" / "codes" / "qe" / "index.html").read_text(encoding="utf-8")
    assert "10.1103/PhysRevB.70.045417" in qe_page
    assert "Smogunov" in qe_page
    assert "10.1088/0953-8984/21/39/395502" in qe_page


def test_transiesta_representation_credits_brief_and_site_pages():
    from omai.electronic_transport.representation.transiesta import (
        TRANSIESTA_BALLISTIC_CONDUCTANCE,
        TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE,
        TRANSIESTA_COMPUTE_JUNCTION_CURRENT,
        TRANSIESTA_JUNCTION_CURRENT,
    )

    codes = build_codes(DOMAINS)
    ts = codes["transiesta"]
    assert set(ts) == {"BallisticConductance", "JunctionCurrent"}
    assert ts["BallisticConductance"]["unit"] == "siemens"
    assert ts["JunctionCurrent"]["unit"] == "ampere"
    assert TRANSIESTA_BALLISTIC_CONDUCTANCE.representation_name == "transiesta"
    assert TRANSIESTA_JUNCTION_CURRENT.representation_name == "transiesta"
    assert TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE.operator.name == "compute_ballistic_conductance"
    assert TRANSIESTA_COMPUTE_JUNCTION_CURRENT.operator.name == "compute_junction_current"

    for kw in ("DZP", "TZP", "e^2 / h", "eta", "TS.Voltage"):
        assert kw in TRANSIESTA_BALLISTIC_CONDUCTANCE.notes, kw
    for kw in ("TS.Contours.Eq", "TS.Contours.nEq", "1e-3", "electrode-reversal", "mu_L - mu_R = e V"):
        assert kw in TRANSIESTA_JUNCTION_CURRENT.notes, kw

    credit = CODE_CREDITS["transiesta"]
    assert credit["name"] == "TranSIESTA"
    assert credit["doi"] == "10.1016/j.cpc.2016.09.022"
    assert credit["license"] == "GPL-3.0-only"
    assert "Papior" in credit["citation"] and "Brandbyge" in credit["citation"]
    assert "e486d12067b96ff688179f0496d0ec21b6fae0ab" in credit["license_source"]
    assert "5.4.2" in credit["license_source"] and "COPYING" in credit["license_source"]

    brief = briefs.load("transiesta")
    assert brief is not None and briefs.validate(brief) == []
    page = (_REPO / "docs" / "codes" / "transiesta" / "index.html").read_text(encoding="utf-8")
    assert "10.1016/j.cpc.2016.09.022" in page
    assert "GPL-3.0-only" in page
    assert "BallisticConductance" in page and "JunctionCurrent" in page
    assert (_REPO / "docs" / "codes" / "transiesta" / "infographic" / "index.html").is_file()
    assert (_REPO / "docs" / "assets" / "og" / "codes" / "transiesta.svg").is_file()
    assert (_REPO / "docs" / "assets" / "og" / "codes" / "transiesta.png").is_file()
    assert (_REPO / "docs" / "assets" / "infographics" / "transiesta.png").is_file()


def test_ngspice_programming_pulse_energy_extends_without_breaking_discovery():
    import omai.analog_device_metrology.representation as adm_rep
    from omai.analog_device_metrology.representation.ngspice import (
        NGSPICE_CONDUCTANCE_STATE,
        NGSPICE_DOT_PRODUCT_ERROR,
        NGSPICE_PROGRAMMING_PULSE_ENERGY,
    )

    # Package __init__ still exports no SpaceRepresentationSpec instances directly.
    assert not any(isinstance(v, SpaceRepresentationSpec) for v in vars(adm_rep).values())

    codes = build_codes(DOMAINS)
    ng = codes["ngspice"]
    assert set(ng) == {"ConductanceState", "DotProductError", "ProgrammingPulseEnergy"}
    assert ng["ConductanceState"]["unit"] == "siemens"
    assert ng["DotProductError"]["unit"] == "dimensionless"
    assert ng["ProgrammingPulseEnergy"]["unit"] == "joule"

    assert NGSPICE_CONDUCTANCE_STATE.observable_units == {"G_c": "siemens"}
    assert NGSPICE_DOT_PRODUCT_ERROR.observable_units == {"eps_dot": "dimensionless"}
    assert NGSPICE_PROGRAMMING_PULSE_ENERGY.observable_units == {"E_pulse": "joule"}
    for kw in (".tran", "I_cell", "0.5 * C * V^2", "I_comp", "E_excess", "E_diss"):
        assert kw in NGSPICE_PROGRAMMING_PULSE_ENERGY.notes, kw


# --------------------------------------------------------------------------
# 3. Quantitative physics invariants & adversarial negative/mutant gates.
# --------------------------------------------------------------------------

def _ballistic_conductance_siemens(
    k_weights: np.ndarray,
    transmission_per_k: np.ndarray,
    spin_mode: str,
) -> float:
    """Spin-unambiguous Landauer conductance G = (e^2 / h) sum w_k Tr[t^dagger t]."""
    w = np.asarray(k_weights, dtype=float)
    t_k = np.asarray(transmission_per_k, dtype=float)
    if not np.isclose(w.sum(), 1.0, rtol=0.0, atol=1e-12):
        raise ValueError(f"k_|| weights must sum to 1.0, got {w.sum()}")
    if spin_mode == "non_polarized":
        # Code reports per-spin T; full spin-space trace multiplies by 2.
        tr_t = 2.0 * t_k
    elif spin_mode == "collinear":
        # Caller provides shape (n_k, 2) = (T_up, T_dn); sum spin channels.
        if t_k.ndim != 2 or t_k.shape[1] != 2:
            raise ValueError("collinear mode requires shape (n_k, 2)")
        tr_t = t_k.sum(axis=1)
    elif spin_mode == "noncollinear_soc":
        # Spinor scattering matrix already spans both spin components (factor 1).
        tr_t = t_k
    else:
        raise ValueError(f"unknown spin_mode {spin_mode!r}")
    return float(_G0_QUANTUM * np.dot(w, tr_t))


def test_landauer_spin_unambiguous_trace_prevents_soc_double_counting():
    # Exact von Klitzing resistance R_K = h / e^2 = 25812.807459304513 Ohm.
    r_klitzing = _H_PLANCK / (_E_CHARGE ** 2)
    assert math.isclose(1.0 / _G0_QUANTUM, r_klitzing, rel_tol=1e-14)
    assert math.isclose(1.0 / (2.0 * _G0_QUANTUM), 12906.403729652257, rel_tol=1e-13)

    w = np.array([0.25, 0.5, 0.25])
    # Single ideal spin-degenerate channel: G = 2 e^2 / h across non_polarized,
    # collinear (T_up=1, T_dn=1), and spinor SOC (Tr=2) representations.
    g_unpol = _ballistic_conductance_siemens(w, np.ones(3), "non_polarized")
    g_col = _ballistic_conductance_siemens(w, np.ones((3, 2)), "collinear")
    g_soc_deg = _ballistic_conductance_siemens(w, np.full(3, 2.0), "noncollinear_soc")
    assert math.isclose(g_unpol, 2.0 * _G0_QUANTUM, rel_tol=1e-14)
    assert math.isclose(g_col, g_unpol, rel_tol=1e-14)
    assert math.isclose(g_soc_deg, g_unpol, rel_tol=1e-14)

    # Single spin-split / spinor channel (Tr = 1) yields e^2 / h, NOT 2 e^2 / h.
    g_spinor_one = _ballistic_conductance_siemens(w, np.ones(3), "noncollinear_soc")
    assert math.isclose(g_spinor_one, _G0_QUANTUM, rel_tol=1e-14)

    # Negative/mutant test: multiplying a spinor trace by 2 e^2 / h double-counts by 2x.
    naive_buggy_soc = float((2.0 * _G0_QUANTUM) * np.dot(w, np.ones(3)))
    assert math.isclose(naive_buggy_soc / g_spinor_one, 2.0, rel_tol=1e-14)

    # Negative test: unnormalized k_|| weights are rejected.
    with pytest.raises(ValueError, match="sum to 1.0"):
        _ballistic_conductance_siemens(np.array([1.0, 1.0, 1.0]), np.ones(3), "noncollinear_soc")


def _fermi_dirac(energy_ev: np.ndarray, mu_ev: float, temp_k: float) -> np.ndarray:
    x = np.clip((energy_ev - mu_ev) / (_KB_EV_PER_K * temp_k), -500.0, 500.0)
    return 1.0 / (np.exp(x) + 1.0)


def _landauer_current_ampere(
    transmission_fn,
    v_bias: float,
    temp_k: float,
    e_fermi_ev: float = 0.0,
) -> float:
    """I(V) = (e / h) integral T(E, V) [f_L(E) - f_R(E)] dE with mu_L - mu_R = e V."""
    # Convert dE from eV to J: (e / h) * dE[J] = (e^2 / h) * dE[eV] = G_0 * dE[eV].
    half_span = max(0.5 * abs(v_bias), 0.05) + 32.0 * _KB_EV_PER_K * temp_k
    e_grid = np.linspace(e_fermi_ev - half_span, e_fermi_ev + half_span, 40001)
    mu_l = e_fermi_ev + 0.5 * v_bias
    mu_r = e_fermi_ev - 0.5 * v_bias
    integrand = transmission_fn(e_grid, v_bias) * (
        _fermi_dirac(e_grid, mu_l, temp_k) - _fermi_dirac(e_grid, mu_r, temp_k)
    )
    return float(_G0_QUANTUM * np.trapezoid(integrand, e_grid))


def _check_current_conservation(i_left: float, i_right: float, tol: float = 1e-3) -> bool:
    denom = max(abs(i_left), abs(i_right), 1e-12)
    return abs(i_left - i_right) / denom < tol


def test_negf_landauer_current_linear_response_symmetry_and_conservation():
    # 1. Exact constant transmission: I(V) = G_bal * V at ANY finite T and V.
    t0 = 1.75
    g_bal_exact = _G0_QUANTUM * t0
    for v_bias in (-0.4, -0.05, 0.05, 0.4):
        i_val = _landauer_current_ampere(lambda e, v: np.full_like(e, t0), v_bias, temp_k=300.0)
        assert math.isclose(i_val, g_bal_exact * v_bias, rel_tol=1e-10)

    # 2. Energy-dependent Breit-Wigner resonance: dI/dV|_{V->0} converges to G_bal = G_0 * T(E_F) as T -> 0.
    e0, gamma = 0.08, 0.12

    def bw(e, v):
        return 2.0 * (gamma ** 2) / ((e - e0) ** 2 + gamma ** 2)

    g_bal_ef = _G0_QUANTUM * float(bw(0.0, 0.0))
    dv = 1e-5
    errs = []
    for temp_k in (300.0, 50.0, 5.0):
        didv = (
            _landauer_current_ampere(bw, +dv, temp_k) - _landauer_current_ampere(bw, -dv, temp_k)
        ) / (2.0 * dv)
        errs.append(abs(didv - g_bal_ef) / g_bal_ef)
    assert errs[2] < errs[1] < errs[0]
    assert errs[2] < 5e-4

    # 3. Electrode-reversal symmetry: I(-V) == -I(V) for inversion-symmetric T(E, -V) == T(E, V),
    # and L/R swap invariance I_{L->R}(+V) == -I_{R->L}(-V) for an asymmetric Stark-shifted resonance.
    def asym_lr(e, v):
        return 2.0 * (gamma ** 2) / ((e - (e0 + 0.15 * v)) ** 2 + gamma ** 2)

    def asym_rl(e, v):
        return 2.0 * (gamma ** 2) / ((e - (e0 - 0.15 * v)) ** 2 + gamma ** 2)
    i_sym_pos = _landauer_current_ampere(bw, +0.25, 300.0)
    i_sym_neg = _landauer_current_ampere(bw, -0.25, 300.0)
    assert math.isclose(i_sym_neg, -i_sym_pos, rel_tol=1e-12)
    assert math.isclose(
        _landauer_current_ampere(asym_lr, +0.25, 300.0),
        -_landauer_current_ampere(asym_rl, -0.25, 300.0),
        rel_tol=1e-12,
    )

    # 4. Terminal current conservation gate |I_L - I_R| / max(|I_L|, |I_R|, 1 pA) < 1e-3.
    assert _check_current_conservation(1.0e-6, 1.0005e-6) is True
    assert _check_current_conservation(0.0, 1.0e-16) is True  # 1 pA floor prevents zero-bias blowup
    # Negative test: 0.5% terminal current imbalance must fail.
    assert _check_current_conservation(1.0e-6, 1.005e-6) is False


def test_qe_electric_field_eamp_vs_esm_efield_factor_of_two():
    eamp_v_per_a = _HARTREE_EV / _BOHR_ANGSTROM       # 1 Ha / (e * a_0)
    esm_v_per_a = _RYDBERG_EV / _BOHR_ANGSTROM        # 1 Ry / (e * a_0)

    assert math.isclose(eamp_v_per_a, 51.4220674763, rel_tol=1e-11)
    assert math.isclose(esm_v_per_a, 25.7110337382, rel_tol=1e-11)
    assert math.isclose(eamp_v_per_a / esm_v_per_a, 2.0, rel_tol=1e-15)

    # Target physical field E = 0.5 V/A: ESM parameter is exactly 2x the sawtooth parameter.
    e_target_v_per_a = 0.5
    eamp_val = e_target_v_per_a / eamp_v_per_a
    esm_val = e_target_v_per_a / esm_v_per_a
    assert math.isclose(esm_val / eamp_val, 2.0, rel_tol=1e-15)

    # Negative/mutant test: pasting eamp into esm_efield applies half the intended field.
    wrong_applied_field = eamp_val * esm_v_per_a
    assert math.isclose(wrong_applied_field / e_target_v_per_a, 0.5, rel_tol=1e-15)


def test_pwcond_bulk_lead_mode_counting_gate():
    n_modes = np.array([2, 4, 4, 2, 6], dtype=float)
    t_converged = n_modes + np.array([1e-5, -2e-4, 3e-4, -1e-4, 4e-4])
    assert float(np.max(np.abs(t_converged - n_modes))) < 1e-3

    # Negative/mutant test: lead mismatch or invalid pseudopotential defect fails the gate.
    t_broken = n_modes + np.array([0.0, 0.05, 0.0, 0.0, 0.0])
    assert not (float(np.max(np.abs(t_broken - n_modes))) < 1e-3)


def _pulse_energy_crossing_aware(
    t: np.ndarray,
    v_cell: np.ndarray,
    i_cell: np.ndarray,
    i_comp: float,
) -> tuple[float, float]:
    """Return (E_diss, E_excess) in joules with exact linear threshold-crossing insertion."""
    e_diss = float(np.trapezoid(i_cell * v_cell, t))
    abs_i = np.abs(i_cell)
    abs_v = np.abs(v_cell)
    e_excess = 0.0
    for k in range(len(t) - 1):
        t0, t1 = float(t[k]), float(t[k + 1])
        i0, i1 = float(abs_i[k]), float(abs_i[k + 1])
        v0, v1 = float(abs_v[k]), float(abs_v[k + 1])
        if i0 <= i_comp and i1 <= i_comp:
            continue
        if i0 >= i_comp and i1 >= i_comp:
            ta, ia, va = t0, i0, v0
            tb, ib, vb = t1, i1, v1
        else:
            # Linear interpolation of exact crossing instant t_cross where |I(t_cross)| = I_comp.
            alpha = (i_comp - i0) / (i1 - i0)
            t_cross = t0 + alpha * (t1 - t0)
            v_cross = v0 + alpha * (v1 - v0)
            if i0 < i_comp:
                ta, ia, va = t_cross, i_comp, v_cross
                tb, ib, vb = t1, i1, v1
            else:
                ta, ia, va = t0, i0, v0
                tb, ib, vb = t_cross, i_comp, v_cross
        # Exact integral of (|I(t)| - I_comp) * |V(t)| over [ta, tb] for linear I(t), V(t):
        # Simpson's rule is exact for quadratic integrands!
        da, db = ia - i_comp, ib - i_comp
        dm = 0.5 * (da + db)
        vm = 0.5 * (va + vb)
        e_excess += ((tb - ta) / 6.0) * (da * va + 4.0 * dm * vm + db * vb)
    return e_diss, float(e_excess)


def test_ngspice_dissipative_pulse_energy_capacitive_separation_and_overshoot():
    # Constant-amplitude pulse V_cell = +1.0 V over [0, 10 ns] with triangular current peak
    # rising linearly from 0 to 200 uA at t=5 ns and falling to 0 at t=10 ns; I_comp = 100 uA.
    # Exact analytics:
    #   E_diss   = 1.0 V * (0.5 * 10 ns * 200 uA) = 1.0e-12 J (1 pJ)
    #   Excess triangle sits on [2.5 ns, 7.5 ns] (width 5 ns, height 100 uA):
    #   E_excess = 1.0 V * (0.5 * 5 ns * 100 uA) = 0.25e-12 J (0.25 pJ)
    # Coarse grid deliberately misses t=2.5 ns and t=7.5 ns (steps of 2.0 ns -> 0,2,4,6,8,10 ns)!
    t_coarse = np.array([0.0, 2.0, 4.0, 5.0, 6.0, 8.0, 10.0]) * 1e-9
    i_peak = 200e-6
    i_comp = 100e-6
    v_amp = 1.0
    i_pos = i_peak * (1.0 - np.abs(t_coarse - 5e-9) / 5e-9)
    v_pos = np.full_like(t_coarse, v_amp)

    e_diss_pos, e_exc_pos = _pulse_energy_crossing_aware(t_coarse, v_pos, i_pos, i_comp)
    assert math.isclose(e_diss_pos, 1.0e-12, rel_tol=1e-12)
    assert math.isclose(e_exc_pos, 0.25e-12, rel_tol=1e-12)
    assert 0.0 <= e_exc_pos <= e_diss_pos

    # Bipolar RESET symmetry: (-V, -I) gives identical positive E_diss and E_excess.
    e_diss_neg, e_exc_neg = _pulse_energy_crossing_aware(t_coarse, -v_pos, -i_pos, i_comp)
    assert math.isclose(e_diss_neg, e_diss_pos, rel_tol=1e-14)
    assert math.isclose(e_exc_neg, e_exc_pos, rel_tol=1e-14)

    # Negative/mutant test: naive coarse-grid boolean masking smears the crossing and fails accuracy.
    naive_integrand = np.where(np.abs(i_pos) > i_comp, (np.abs(i_pos) - i_comp) * np.abs(v_pos), 0.0)
    e_exc_naive = float(np.trapezoid(naive_integrand, t_coarse))
    assert abs(e_exc_naive - 0.25e-12) / 0.25e-12 > 0.05

    # Capacitive separation: a shunt capacitor C = 1 pF charged from 0 -> 1 V and discharged back to 0 V
    # stores 0.5 C V^2 = 0.5 pJ at peak, and its net reversible energy integral over a full cycle is 0.
    c_shunt = 1.0e-12
    t_cap = np.linspace(0.0, 20e-9, 2001)
    v_ramp = np.where(t_cap <= 10e-9, v_amp * (t_cap / 10e-9), v_amp * (2.0 - t_cap / 10e-9))
    dv_dt = np.gradient(v_ramp, t_cap)
    i_cap = c_shunt * dv_dt
    e_cap_charge = float(np.trapezoid((i_cap * v_ramp)[t_cap <= 10e-9], t_cap[t_cap <= 10e-9]))
    e_cap_cycle = float(np.trapezoid(i_cap * v_ramp, t_cap))
    assert math.isclose(e_cap_charge, 0.5 * c_shunt * v_amp ** 2, rel_tol=1e-3)
    assert abs(e_cap_cycle) < 1e-15


# --------------------------------------------------------------------------
# 4. Public-commons governance & attribution hygiene invariants.
# --------------------------------------------------------------------------

def test_public_commons_governance_and_hygiene():
    # Every credit entry carries required public-commons provenance fields.
    for key, entry in CODE_CREDITS.items():
        for field in ("name", "citation", "license", "license_source", "url"):
            assert entry.get(field), (key, field)
    for (rep, node), entry in PER_NODE_CREDITS.items():
        for field in ("name", "citation", "license", "license_source", "url"):
            assert entry.get(field), (rep, node, field)

    # No private-visibility code enters public CODE_CREDITS or transport/metrology representations.
    reg_codes = json.loads((_REPO / "docs" / "data" / "registry.json").read_text(encoding="utf-8"))["code"]
    for key in ("qe", "transiesta", "ngspice"):
        assert (reg_codes.get(key) or {}).get("visibility") != "private", key

    # Added/modified source and brief files carry no email addresses,
    # no trailer attribution lines, and no em-dashes in site briefs/pages.
    email_re = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    trailer_re = re.compile(r"(?im)^[a-z]+-authored-by:")
    checked_files = [
        _REPO / "omai" / "electronic_transport" / "operator" / "nodes.py",
        _REPO / "omai" / "electronic_transport" / "operator" / "edges.py",
        _REPO / "omai" / "electronic_transport" / "representation" / "qe.py",
        _REPO / "omai" / "electronic_transport" / "representation" / "transiesta.py",
        _REPO / "omai" / "molecular" / "representation" / "qe.py",
        _REPO / "omai" / "analog_device_metrology" / "representation" / "qe.py",
        _REPO / "omai" / "analog_device_metrology" / "representation" / "ngspice.py",
        _REPO / "docs" / "data" / "briefs" / "transiesta.json",
    ]
    for path in checked_files:
        text = path.read_text(encoding="utf-8")
        assert not email_re.search(text), f"email found in {path}"
        assert not trailer_re.search(text), f"attribution trailer found in {path}"
    for site_path in (
        _REPO / "docs" / "data" / "briefs" / "transiesta.json",
        _REPO / "docs" / "codes" / "transiesta" / "index.html",
        _REPO / "docs" / "codes" / "qe" / "index.html",
        _REPO / "docs" / "codes" / "ngspice" / "index.html",
    ):
        assert "\u2014" not in site_path.read_text(encoding="utf-8"), site_path
