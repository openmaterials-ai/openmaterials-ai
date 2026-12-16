"""Tests for BallisticConductance, JunctionCurrent, and open-source transport/device specs.

Covers the coherent Landauer-Buttiker and open-boundary NEGF transport extension
(append-only store records 418-424) together with the open-source code
representations and attribution entries for Quantum ESPRESSO (neb.x, pp.x
plot_num=11, projwfc.x, pwcond.x), TranSIESTA/TBtrans (SIESTA 5.4.2), and
ngspice (.tran ProgrammingPulseEnergy):

  * ISQ dimensional algebra (CURRENT, CONDUCTANCE, VOLTAGE; AMPERE canonical unit)
  * Node/edge identities, DAG integrity, append-only store records 418-424,
    P4 contribution validation, catalog, semantics, and ISQ-Lean bridge
  * Native output fixtures & declarative-spec mutation-killing gates:
      - QE 7.5 pwcond.x native outputs (Al wire nspin=1 T(x2 spins) / T_tot,
        collinear nspin=2 T_up + T_dn, Pt wire noncolin/SOC spinor T) preventing
        both double-doubling of nspin=1 and double-counting of SOC
      - QE 7.5 projwfc.x .pdos_tot vs separate .pdos_atm#..._wfc#... files
      - SIESTA/TBtrans 5.4.2 native outputs (.TBT[_UP|_DN].AVTRANS_<El1>-<El2>,
        per-spin stdout current, 2x nspin=1 / UP+DN nspin=2, rejection of
        unsupported non-collinear / spin-orbit modes in 5.4.2, and reoriented
        opposed-flux conservation |I_{L->R} + I_{R->L}|)
      - Consistent JunctionCurrent bias/temperature contract (V_{bias} in volts
        via declared_parameter_unit, joule vs eV integration equivalence,
        isothermal positive-slope / reversal symmetry, and thermoelectric
        T_L != T_R sign-reversal counterexample)
      - QE 7.5 neb.x sawtooth eamp vs ESM bc2-only esm_efield magnitude ratio
        and opposite explicit ionic-force sign along +z
      - ngspice 47 passive sign convention (Vsense drive core 0 -> +i(vsense) vs
        Vsense core drive 0 -> -i(vsense)), exact crossing-aware piecewise-linear
        polynomial/Simpson integrator for E_diss and E_excess (including within-
        step reversals, threshold equality, passive-core bound, and refinement)
  * NumPy 1.26+ floor compatibility (no bare np.trapezoid dependency)
  * Public-commons governance, registry membership, and policy-driven hygiene
    checks using synthetic placeholder tokens (no sensitive literals).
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

# NumPy 1.26+ / 2.x compatible trapezoid routine for smooth-grid quadrature.
_TRAPZ = getattr(np, "trapezoid", None) or np.trapz

# Exact 2019 SI / CODATA physical constants.
_E_CHARGE = 1.602176634e-19       # C (exact)
_H_PLANCK = 6.62607015e-34        # J s (exact)
_KB_J_PER_K = 1.380649e-23        # J / K (exact)
_KB_EV_PER_K = _KB_J_PER_K / _E_CHARGE
_G0_QUANTUM = (_E_CHARGE ** 2) / _H_PLANCK  # e^2 / h (S), single spin channel
_HARTREE_EV = 27.211386245988     # eV (CODATA 2018)
_RYDBERG_EV = _HARTREE_EV / 2.0   # 13.605693122994 eV
_BOHR_ANGSTROM = 0.529177210903   # A (CODATA 2018)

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
# 1. Dimensions, units, nodes, operators, append-only store records 418-424.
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
    assert UNITS["volt"].dimension == VOLTAGE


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


def test_store_append_only_records_418_to_424_and_p4_contribution_gate(tmp_path):
    """Records 418-421 land as the initial gated contribution and records 422-424
    refine metadata strictly via append-only edit_meta without mutating history."""
    from omai.gates import validate_contribution

    lines = (_REPO / "map" / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 424
    recs_add = [json.loads(line) for line in lines[417:421]]
    assert [r["seq"] for r in recs_add] == [418, 419, 420, 421]
    assert [r["op"] for r in recs_add] == ["add_node", "add_node", "add_edge", "add_edge"]
    assert [r["payload"]["uid"] for r in recs_add] == [
        _UID_BALLISTIC_CONDUCTANCE,
        _UID_JUNCTION_CURRENT,
        _UID_COMPUTE_BALLISTIC,
        _UID_COMPUTE_JUNCTION,
    ]

    recs_edit = [json.loads(line) for line in lines[421:424]]
    assert [r["seq"] for r in recs_edit] == [422, 423, 424]
    assert [r["op"] for r in recs_edit] == ["edit_meta", "edit_meta", "edit_meta"]
    assert {r["payload"]["uid"] for r in recs_edit} == {
        _UID_BALLISTIC_CONDUCTANCE,
        _UID_JUNCTION_CURRENT,
        _UID_COMPUTE_JUNCTION,
    }

    # Replay pre-418 prefix and verify P4 gate on 418..421 and on 422..424.
    pre_store_dir = tmp_path / "pre_map"
    pre_store_dir.mkdir()
    (pre_store_dir / "log.jsonl").write_text("\n".join(lines[:417]) + "\n", encoding="utf-8")
    pre_state = Store(pre_store_dir).read()
    assert _UID_BALLISTIC_CONDUCTANCE not in pre_state["nodes"]
    assert _UID_JUNCTION_CURRENT not in pre_state["nodes"]
    assert validate_contribution(recs_add, pre_state) == []

    mid_store_dir = tmp_path / "mid_map"
    mid_store_dir.mkdir()
    (mid_store_dir / "log.jsonl").write_text("\n".join(lines[:421]) + "\n", encoding="utf-8")
    mid_state = Store(mid_store_dir).read()
    assert validate_contribution(recs_edit, mid_state) == []

    store = Store(_REPO / "map")
    assert store.verify() == []
    live = store.read()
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

    evidence = json.loads((_REPO / "lean" / "bridge" / "build-evidence.json").read_text(encoding="utf-8"))
    decls = evidence["axiom_audit"]["declarations"]
    assert "OMAI.PhyslibBridge.ISQ.dimension_BallisticConductance_field_G_bal" in decls
    assert "OMAI.PhyslibBridge.ISQ.dimension_BallisticConductance_field_G_bal._proof_1" in decls
    assert "OMAI.PhyslibBridge.ISQ.dimension_JunctionCurrent_field_I_junc" in decls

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
# 2. Declarative spec validators (mutation-killing) & native output fixtures.
# --------------------------------------------------------------------------

def _validate_qe_pwcond_spec(notes: str, code_api: str) -> None:
    """Assert exact QE 7.5 pwcond.x physical contracts and reject spin-factor bugs."""
    combined = f"{code_api}\n{notes}"
    for required in (
        "NC",
        "USPP",
        "PAW",
        "z=0",
        "-npool 1",
        "e^2 / h",
        "T(x2 spins)",
        "T_tot",
        "T_up + T_dn",
        "1e-3",
    ):
        assert required in combined, f"missing required QE pwcond contract token: {required}"
    # Must explicitly state direct 1x consumption of QE 7.5 nspin=1 T(x2 spins) / T_tot.
    assert re.search(r"ALREADY multiplies .* by 2", notes), "missing QE 7.5 transmit.f90 x2 notice"
    assert re.search(r"NEVER double\s+T\(x2 spins\)", notes), "missing no-double-doubling rule"
    assert re.search(r"NEVER re-average", notes), "missing no-re-averaging rule"
    assert re.search(r"spinor\s+T\s*/\s*T_tot\s+directly\s+with\s+factor\s+1", notes), (
        "missing 1x spinor SOC rule"
    )
    # Reject classic double-counting or double-doubling mutations.
    for forbidden_pat in (
        r"2\s*\*\s*T_single\s+for\s+nspin=1",
        r"2\s*\*\s*T_spinor",
        r"2\s*\*\s*T\(x2 spins\)",
        r"2\s*\*\s*T_tot\b",
        r"2\s*e\^2\s*/\s*h\s*\*\s*T_spinor",
    ):
        assert not re.search(forbidden_pat, combined, re.IGNORECASE), (
            f"forbidden QE pwcond spin-factor bug matched: {forbidden_pat}"
        )


def _validate_qe_neb_spec(notes: str, electric_field_choice: str) -> None:
    """Assert QE 7.5 sawtooth eamp vs ESM bc2-only esm_efield magnitude and sign rules."""
    combined = f"{notes}\n{electric_field_choice}"
    assert "51.4220674763" in combined
    assert "25.7110337382" in combined
    assert "0.009723451906" in notes and "0.019446903811" in notes
    assert "esm_bc='bc2'" in combined
    assert re.search(r"bc3.*does NOT apply.*uniform.*esm_efield", combined, re.IGNORECASE), (
        "must explicitly state esm_bc='bc3' does not apply uniform esm_efield"
    )
    assert re.search(r"esm_bc='bc2'\s*/\s*'bc3'", combined) is None, (
        "unsafe association of esm_efield with bc2/bc3"
    )
    assert "-Z_v * esm_efield" in combined and "+2 * Z_v * eamp" in combined
    assert re.search(r"OPPOSITE.*ionic force sign", notes)


def _validate_transiesta_spec(
    bc_notes: str,
    jc_notes: str,
    jc_api: str,
    brief_text: str,
) -> None:
    """Assert SIESTA/TBtrans 5.4.2 spin limits, file naming, orientation, and conservation."""
    all_text = f"{bc_notes}\n{jc_notes}\n{jc_api}\n{brief_text}"
    # Fermi window MUST be [f_L(E) - f_R(E)], NEVER reversed [f_R(E) - f_L(E)].
    assert "[f_L(E) - f_R(E)]" in jc_notes
    assert not re.search(r"\[\s*f_R\s*\(E\)\s*-\s*f_L\s*\(E\)\s*\]", all_text), (
        "reversed Fermi window [f_R(E) - f_L(E)] detected"
    )
    # Must explicitly reject non-collinear and spin-orbit transport in 5.4.2.
    assert re.search(
        r"non-collinear and spin-orbit transport are (?:NOT supported|unsupported) in (?:TranSIESTA / TBtrans |SIESTA/)?5\.4\.2",
        bc_notes,
        re.IGNORECASE,
    )
    assert re.search(
        r"non-collinear and spin-orbit transport are (?:NOT supported|unsupported) in (?:TranSIESTA / TBtrans |SIESTA/)?5\.4\.2",
        jc_notes,
        re.IGNORECASE,
    )
    assert re.search(
        r"non-collinear and spin-orbit transport are unsupported in 5\.4\.2",
        brief_text,
        re.IGNORECASE,
    )
    for forbidden_soc in (
        r"1x\s+for\s+non-collinear\s*/\s*spin-orbit",
        r"Spin treatment\s*\(non-polarized,\s*polarized,\s*non-collinear,\s*or\s*spin-orbit\)",
        r"so spin-orbit runs never double-count",
    ):
        assert not re.search(forbidden_soc, all_text, re.IGNORECASE), (
            f"unsupported SIESTA 5.4.2 spinor claim matched: {forbidden_soc}"
        )
    # Exact 5.4.2 native file names and stdout current normalization.
    assert ".TBT.AVTRANS_<El1>-<El2>" in bc_notes or ".TBT.AVTRANS_<El1>-<El2>" in all_text
    assert ".TBT_UP." in bc_notes and ".TBT_DN." in bc_notes
    assert "multiply by 2 for unpolarized" in jc_notes
    assert "not a scalar integrated TBT.Current" in jc_notes
    assert "TBT.T.All true" in jc_notes
    assert ".TSDE" in jc_notes
    # Conservation gate must reorient opposed fluxes (|I_{L->R} + I_{R->L}|), never raw |I_L - I_R|.
    assert "|I_{L->R} + I_{R->L}|" in jc_notes
    assert "|I_L - I_R|" not in all_text
    # Isothermal single-temperature contract.
    assert "T_L = T_R = T" in jc_notes
    assert "V_bias = (mu_L - mu_R) / e" in jc_notes


def _validate_ngspice_pulse_spec(notes: str, code_api: str) -> None:
    """Assert concrete ngspice probe node order matching passive sign convention."""
    combined = f"{code_api}\n{notes}"
    assert "Vsense drive core 0" in combined
    assert "I_cell(t) = +i(vsense)" in notes or "I_cell = +i(vsense)" in code_api
    assert "Vsense core drive 0" in combined
    assert "I_cell(t) = -i(vsense)" in notes or "I_cell = -i(vsense)" in code_api
    assert "V(core, 0)" in combined
    assert "Delta E_cap = 0.5 * C * (V(t1)^2 - V(t0)^2)" in notes
    # Reject contradictory pairing: Vsense drive core 0 paired with -i(vsense).
    assert not re.search(r"Vsense drive core 0[^;\n]{0,120}-i\(vsense\)", combined), (
        "Vsense drive core 0 paired with inverted -i(vsense)"
    )
    # Reject bare unconditional -i(vsense) without node-order context in code_api.
    assert "resistive core branch (I_cell = -i(vsense))" not in code_api


def test_qe_representations_and_pwcond_per_node_credit():
    from omai.analog_device_metrology.representation.qe import QE_WORK_FUNCTION
    from omai.electronic_transport.representation.qe import (
        QE_BALLISTIC_CONDUCTANCE,
        QE_COMPUTE_BALLISTIC_CONDUCTANCE,
        QE_ELECTRONIC_DOS,
    )
    from omai.molecular.representation.qe import (
        QE_COMPUTE_REACTION_BARRIER,
        QE_REACTION_BARRIER,
    )

    codes = build_codes(DOMAINS)
    qe = codes["qe"]
    assert len(qe) == 18

    # ReactionBarrier[construction=neb_mep] via neb.x (P1-05).
    rb = qe["ReactionBarrier[construction=neb_mep]"]
    assert rb["unit"] == "ev"
    assert "neb.x" in rb["api"]
    _validate_qe_neb_spec(
        QE_REACTION_BARRIER.notes,
        QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
    )
    # Mutation-killing checks on QE NEB spec:
    with pytest.raises(AssertionError):
        _validate_qe_neb_spec(
            QE_REACTION_BARRIER.notes.replace("esm_bc='bc2'", "esm_bc='bc2'/'bc3'"),
            QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
        )
    with pytest.raises(AssertionError):
        _validate_qe_neb_spec(
            QE_REACTION_BARRIER.notes.replace("OPPOSITE", "identical"),
            QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
        )

    # WorkFunction via pp.x plot_num=11 + average.x.
    wf = qe["WorkFunction"]
    assert wf["unit"] == "ev"
    assert "plot_num=11" in wf["api"]
    assert "13.605693122994" in QE_WORK_FUNCTION.notes
    assert "plateau" in QE_WORK_FUNCTION.notes
    assert "punch_plot.f90" in QE_WORK_FUNCTION.notes

    # ElectronicDOS via projwfc.x (P2 projected DOS precision).
    edos = qe["ElectronicDOS"]
    assert edos["unit"] == "per_ev"
    assert "projwfc.x" in edos["api"]
    assert QE_ELECTRONIC_DOS.canonical_axis == CanonicalAxis(name="E_dos", unit="ev", value_unit="per_ev")
    assert ".pdos_tot" in QE_ELECTRONIC_DOS.notes
    assert ".pdos_atm#N(X)_wfc#M(l)" in QE_ELECTRONIC_DOS.notes
    assert "lspinorb=.false." in QE_ELECTRONIC_DOS.notes

    # BallisticConductance via pwcond.x + PER_NODE_CREDITS override (P1-01).
    bc = qe["BallisticConductance"]
    assert bc["unit"] == "siemens"
    assert "pwcond.x" in bc["api"]
    _validate_qe_pwcond_spec(QE_BALLISTIC_CONDUCTANCE.notes, QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"])
    assert "1x already-doubled nspin=1" in QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices["verification_and_spin"]
    # Mutation-killing checks on QE pwcond spec:
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_spec(
            QE_BALLISTIC_CONDUCTANCE.notes + " Use 2 * T_spinor for SOC.",
            QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
        )
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_spec(
            QE_BALLISTIC_CONDUCTANCE.notes + " Multiply 2 * T(x2 spins).",
            QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
        )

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

    # P1-04: V_{bias} parameter unit MUST be declared in volts (never KeyError!).
    assert TRANSIESTA_COMPUTE_JUNCTION_CURRENT.declared_parameter_unit(r"V_{bias}") == "volt"

    brief = briefs.load("transiesta")
    assert brief is not None and briefs.validate(brief) == []
    brief_text = json.dumps(brief)

    _validate_transiesta_spec(
        TRANSIESTA_BALLISTIC_CONDUCTANCE.notes,
        TRANSIESTA_JUNCTION_CURRENT.notes,
        TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"],
        brief_text,
    )

    # Mutation-killing checks on TranSIESTA declarative specs (P1-09):
    # (1) Reversed Fermi window MUST fail independently.
    with pytest.raises(AssertionError):
        _validate_transiesta_spec(
            TRANSIESTA_BALLISTIC_CONDUCTANCE.notes,
            TRANSIESTA_JUNCTION_CURRENT.notes.replace("[f_L(E) - f_R(E)]", "[f_R(E) - f_L(E)]"),
            TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"],
            brief_text,
        )
    # (2) Advertising spin-orbit transport in SIESTA 5.4.2 MUST fail independently.
    with pytest.raises(AssertionError):
        _validate_transiesta_spec(
            TRANSIESTA_BALLISTIC_CONDUCTANCE.notes + " 1x for non-collinear / spin-orbit",
            TRANSIESTA_JUNCTION_CURRENT.notes,
            TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"],
            brief_text,
        )
    # (3) Reverting to raw opposed subtraction |I_L - I_R| MUST fail independently.
    with pytest.raises(AssertionError):
        _validate_transiesta_spec(
            TRANSIESTA_BALLISTIC_CONDUCTANCE.notes,
            TRANSIESTA_JUNCTION_CURRENT.notes.replace("|I_{L->R} + I_{R->L}|", "|I_L - I_R|"),
            TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"],
            brief_text,
        )

    credit = CODE_CREDITS["transiesta"]
    assert credit["name"] == "TranSIESTA"
    assert credit["doi"] == "10.1016/j.cpc.2016.09.022"
    assert credit["license"] == "GPL-3.0-only"
    assert "Papior" in credit["citation"] and "Brandbyge" in credit["citation"]
    assert "e486d12067b96ff688179f0496d0ec21b6fae0ab" in credit["license_source"]
    assert "5.4.2" in credit["license_source"] and "COPYING" in credit["license_source"]

    # Social-card license value stays compact so it never overlaps its label (P1-10).
    assert len(brief["facts"][0]["value"]) <= 6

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
    _validate_ngspice_pulse_spec(
        NGSPICE_PROGRAMMING_PULSE_ENERGY.notes,
        NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
    )
    # Mutation-killing check: pairing Vsense drive core 0 with -i(vsense) MUST fail!
    with pytest.raises(AssertionError):
        _validate_ngspice_pulse_spec(
            NGSPICE_PROGRAMMING_PULSE_ENERGY.notes.replace(
                "I_cell(t) = +i(vsense)", "I_cell(t) = -i(vsense)"
            ),
            NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
        )


# --------------------------------------------------------------------------
# 3. Quantitative physics invariants, native output fixtures & mutant gates.
# --------------------------------------------------------------------------

def _ballistic_conductance_siemens(
    k_weights: np.ndarray,
    transmission_per_k: np.ndarray,
    spin_mode: str,
) -> float:
    """Spin-unambiguous Landauer conductance G = (e^2 / h) sum w_k Tr[t^dagger t].

    Rejects non-finite values, negative weights, negative transmissions, and
    unnormalized k_|| weights (P2 trace validation).
    """
    w = np.asarray(k_weights, dtype=float)
    t_k = np.asarray(transmission_per_k, dtype=float)
    if w.ndim != 1 or w.size == 0:
        raise ValueError("k_|| weights must be a non-empty 1-D array")
    if not (np.all(np.isfinite(w)) and np.all(np.isfinite(t_k))):
        raise ValueError("weights and transmission data must be finite")
    if np.any(w < 0.0):
        raise ValueError("k_|| weights must be non-negative")
    if not np.isclose(w.sum(), 1.0, rtol=0.0, atol=1e-12):
        raise ValueError(f"k_|| weights must sum to 1.0, got {w.sum()}")
    if np.any(t_k < 0.0):
        raise ValueError("transmission values must be non-negative")
    if t_k.shape[0] != w.shape[0]:
        raise ValueError("k_|| weight count must match transmission k-point count")

    if spin_mode == "per_spin_unpolarized":
        # Verified single-spin channel sum (e.g. TBtrans nspin=1 or QE raw sum_j T_j).
        if t_k.ndim != 1:
            raise ValueError("per_spin_unpolarized requires 1-D transmission per k")
        tr_t = 2.0 * t_k
    elif spin_mode == "already_spin_summed":
        # Already includes full spin trace (e.g. QE 7.5 pwcond.x nspin=1 T(x2 spins)
        # or noncolin/SOC spinor T).
        if t_k.ndim != 1:
            raise ValueError("already_spin_summed requires 1-D transmission per k")
        tr_t = t_k
    elif spin_mode == "collinear":
        # Separate collinear spin channels (T_up, T_dn); sum once.
        if t_k.ndim != 2 or t_k.shape[1] != 2:
            raise ValueError("collinear mode requires shape (n_k, 2)")
        tr_t = t_k.sum(axis=1)
    else:
        raise ValueError(f"unknown spin_mode {spin_mode!r}")
    return float(_G0_QUANTUM * np.dot(w, tr_t))


def _parse_qe_pwcond_stdout(stdout_text: str) -> dict:
    """Parse native QE 7.5 pwcond.x stdout (AlwireAl.cond.out / pt.cond_t.out format)."""
    nchan_m = re.search(r"Nchannels of the left tip\s*=\s*(\d+)", stdout_text)
    band_totals = [float(x) for x in re.findall(r"Total T_j, R_j\s*=\s*([0-9.Ee+-]+)", stdout_text)]
    x2_m = re.search(r"E-Ef\(ev\), T\(x2 spins\)\s*=\s*([0-9.Ee+-]+)\s+([0-9.Ee+-]+)", stdout_text)
    t_m = re.search(r"E-Ef\(ev\), T\s*=\s*([0-9.Ee+-]+)\s+([0-9.Ee+-]+)", stdout_text)
    tot_m = re.search(r"T_tot\s+([0-9.Ee+-]+)\s+([0-9.Ee+-]+)", stdout_text)
    return {
        "nchannels": int(nchan_m.group(1)) if nchan_m else None,
        "raw_band_sum": sum(band_totals) if band_totals else None,
        "has_x2_spins_label": x2_m is not None,
        "tk_printed": float(x2_m.group(2)) if x2_m else (float(t_m.group(2)) if t_m else None),
        "t_tot": float(tot_m.group(2)) if tot_m else None,
    }


def _qe_pwcond_conductance_from_native(parsed: dict, *, nspin: int, noncolin: bool = False) -> float:
    """Convert native QE 7.5 pwcond.x T_tot / T_k directly to canonical G_bal [S].

    QE 7.5 PWCOND/src/transmit.f90:330-335 multiplies by 2 before printing
    T(x2 spins) and accumulating T_tot for nspin=1, so T_tot is consumed ONCE.
    """
    if nspin == 1 and not noncolin:
        assert parsed["has_x2_spins_label"] or parsed["t_tot"] is not None
        t_full = parsed["t_tot"] if parsed["t_tot"] is not None else parsed["tk_printed"]
        return _ballistic_conductance_siemens(np.array([1.0]), np.array([t_full]), "already_spin_summed")
    if noncolin:
        assert not parsed["has_x2_spins_label"]
        t_full = parsed["t_tot"] if parsed["t_tot"] is not None else parsed["tk_printed"]
        return _ballistic_conductance_siemens(np.array([1.0]), np.array([t_full]), "already_spin_summed")
    raise ValueError("collinear nspin=2 requires summing separate spin-up and spin-down runs")


def test_qe_pwcond_native_outputs_prevent_double_doubling_and_validate_trace():
    # Exact von Klitzing resistance R_K = h / e^2 = 25812.807459304513 Ohm.
    r_klitzing = _H_PLANCK / (_E_CHARGE ** 2)
    assert math.isclose(1.0 / _G0_QUANTUM, r_klitzing, rel_tol=1e-14)
    assert math.isclose(1.0 / (2.0 * _G0_QUANTUM), 12906.403729652257, rel_tol=1e-13)

    # Native QE 7.5 Al wire unpolarized (nspin=1) excerpt (AlwireAl.cond.out:178-220):
    # 4 orbital modes -> raw band sum = 4.0 -> QE prints T(x2 spins) = 8.0000000!
    qe_alwire_nspin1 = """
     Nchannels of the left tip =            4
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
    E-Ef(ev), T(x2 spins) =    2.9500000   8.0000000
       T_tot     2.95000      0.80000E+01
    """
    al = _parse_qe_pwcond_stdout(qe_alwire_nspin1)
    assert al["nchannels"] == 4
    assert math.isclose(al["raw_band_sum"], 4.0, rel_tol=1e-12)
    assert al["has_x2_spins_label"] is True
    assert math.isclose(al["tk_printed"], 8.0, rel_tol=1e-12)
    # Bulk mode-counting matched to nspin=1 convention: |T(x2 spins) - 2*N_orb| < 1e-3!
    assert abs(al["tk_printed"] - 2.0 * al["nchannels"]) < 1e-3
    assert abs(al["raw_band_sum"] - al["nchannels"]) < 1e-3

    # Native T(x2 spins) / T_tot gives 8 * G_0 (exact match to 2 * raw_band_sum * G_0).
    g_al_native = _qe_pwcond_conductance_from_native(al, nspin=1)
    g_al_raw = _ballistic_conductance_siemens(
        np.array([1.0]), np.array([al["raw_band_sum"]]), "per_spin_unpolarized"
    )
    assert math.isclose(g_al_native, 8.0 * _G0_QUANTUM, rel_tol=1e-14)
    assert math.isclose(g_al_native, g_al_raw, rel_tol=1e-14)
    # Mutant check: doubling QE's already-doubled T(x2 spins) gives 16 * G_0 and fails bulk gate!
    buggy_doubled_t = 2.0 * al["tk_printed"]
    assert abs(buggy_doubled_t - 2.0 * al["nchannels"]) > 1.0

    # Native QE 7.5 Pt wire noncollinear SOC excerpt (pt.cond_t.out:331-438):
    # 8 spinor modes -> QE prints T = 7.9999966, T_tot = 0.80000E+01!
    qe_pt_soc = """
     Nchannels of the left tip =            8
              E-Ef(ev), T =    0.0000000   7.9999966
       T_tot     0.00000      0.80000E+01
    """
    pt = _parse_qe_pwcond_stdout(qe_pt_soc)
    assert pt["nchannels"] == 8
    assert pt["has_x2_spins_label"] is False
    assert abs(pt["tk_printed"] - pt["nchannels"]) < 1e-3
    g_pt = _qe_pwcond_conductance_from_native(pt, nspin=1, noncolin=True)
    assert math.isclose(g_pt, 8.0 * _G0_QUANTUM, rel_tol=1e-5)

    # Collinear nspin=2: sum separate T_up and T_dn once.
    w = np.array([0.25, 0.75])
    g_col = _ballistic_conductance_siemens(w, np.array([[0.3, 0.7], [0.75, 0.75]]), "collinear")
    # Also verify general complex spin-mixing matrix with singular values sqrt(0.3), sqrt(0.7):
    # Tr(t^dagger t) = 0.3 + 0.7 = 1.0 at k1 (w=0.25), 1.5 at k2 (w=0.75) -> 1.375 * G_0 = 53.26813064 uS.
    g_spinmix = _ballistic_conductance_siemens(w, np.array([1.0, 1.5]), "already_spin_summed")
    assert math.isclose(g_col, g_spinmix, rel_tol=1e-14)
    assert math.isclose(g_spinmix * 1e6, 53.26813064281259, rel_tol=1e-10)

    # P2 trace validation: reject negative weights, NaN/Inf, negative transmission, bad sums.
    with pytest.raises(ValueError, match="non-negative"):
        _ballistic_conductance_siemens(np.array([-1.0, 2.0]), np.array([1.0, 0.0]), "already_spin_summed")
    with pytest.raises(ValueError, match="finite"):
        _ballistic_conductance_siemens(np.array([0.5, 0.5]), np.array([np.nan, 1.0]), "already_spin_summed")
    with pytest.raises(ValueError, match="finite"):
        _ballistic_conductance_siemens(np.array([0.5, 0.5]), np.array([np.inf, 1.0]), "already_spin_summed")
    with pytest.raises(ValueError, match="non-negative"):
        _ballistic_conductance_siemens(np.array([0.5, 0.5]), np.array([-0.1, 1.0]), "already_spin_summed")
    with pytest.raises(ValueError, match="sum to 1.0"):
        _ballistic_conductance_siemens(np.array([1.0, 1.0]), np.array([1.0, 1.0]), "already_spin_summed")


def _fermi_dirac(energy_ev: np.ndarray, mu_ev: float, temp_k: float) -> np.ndarray:
    x = np.clip((energy_ev - mu_ev) / (_KB_EV_PER_K * temp_k), -500.0, 500.0)
    return 1.0 / (np.exp(x) + 1.0)


def _landauer_current_ampere(
    transmission_fn,
    v_bias: float,
    temp_l_k: float,
    temp_r_k: float | None = None,
    e_fermi_ev: float = 0.0,
    *,
    domain: str = "ev",
) -> float:
    """I(V) = (e / h) integral T(E, V) [f_L(E) - f_R(E)] dE_J
            = (e^2 / h) integral T(E, V) [f_L(E) - f_R(E)] dE_eV."""
    t_r = temp_l_k if temp_r_k is None else temp_r_k
    t_max = max(temp_l_k, t_r)
    half_span = max(0.5 * abs(v_bias), 0.15) + 32.0 * _KB_EV_PER_K * t_max
    e_grid_ev = np.linspace(e_fermi_ev - half_span, e_fermi_ev + half_span, 40001)
    mu_l = e_fermi_ev + 0.5 * v_bias
    mu_r = e_fermi_ev - 0.5 * v_bias
    integrand = transmission_fn(e_grid_ev, v_bias) * (
        _fermi_dirac(e_grid_ev, mu_l, temp_l_k) - _fermi_dirac(e_grid_ev, mu_r, t_r)
    )
    if domain == "ev":
        return float(_G0_QUANTUM * _TRAPZ(integrand, e_grid_ev))
    if domain == "joule":
        e_grid_j = e_grid_ev * _E_CHARGE
        return float((_E_CHARGE / _H_PLANCK) * _TRAPZ(integrand, e_grid_j))
    raise ValueError(f"unknown integration domain {domain!r}")


def _check_current_conservation_opposed(i_l_to_r: float, i_r_to_l: float, tol: float = 1e-3) -> bool:
    """Check steady-state conservation for independently evaluated opposed directed fluxes
    (equivalently inward terminal fluxes I_L^(in) + I_R^(in) = 0)."""
    denom = max(abs(i_l_to_r), abs(i_r_to_l), 1e-12)
    return abs(i_l_to_r + i_r_to_l) / denom < tol


def _parse_tbtrans_stdout_currents(stdout_text: str) -> dict[tuple[str, str], tuple[float, float]]:
    """Parse native SIESTA/TBtrans 5.4.2 directed per-spin stdout current lines."""
    pat = re.compile(
        r"(\S+)\s*->\s*(\S+),\s*V \[V\] / I \[A\]:\s*([0-9.Ee+-]+)\s*V\s*/\s*([0-9.Ee+-]+)\s*A"
    )
    out: dict[tuple[str, str], tuple[float, float]] = {}
    for el1, el2, v_str, i_str in pat.findall(stdout_text):
        out[(el1, el2)] = (float(v_str), float(i_str))
    return out


def _transiesta_542_total_current(
    per_spin_currents_l_to_r: list[float],
    spin_mode: str,
) -> float:
    """Apply SIESTA/TBtrans 5.4.2 spin capability and normalization rules."""
    if spin_mode == "non-polarized":
        if len(per_spin_currents_l_to_r) != 1:
            raise ValueError("non-polarized expects 1 per-spin TBtrans current")
        return 2.0 * per_spin_currents_l_to_r[0]
    if spin_mode == "polarized":
        if len(per_spin_currents_l_to_r) != 2:
            raise ValueError("collinear polarized expects 2 spin currents (_UP, _DN)")
        return per_spin_currents_l_to_r[0] + per_spin_currents_l_to_r[1]
    if spin_mode in ("non-collinear", "spin-orbit"):
        raise NotImplementedError(
            "TranSIESTA/TBtrans 5.4.2 does not support non-collinear or spin-orbit transport"
        )
    raise ValueError(f"unknown spin_mode {spin_mode!r}")


def test_tbtrans_542_native_outputs_spin_limits_and_conservation():
    # Native SIESTA/TBtrans 5.4.2 stdout fixture (unpolarized, +0.1 V, TBT.T.All true):
    tbt_stdout_pos = """
    high -> low, V [V] / I [A]:    0.100000     V /  0.141497E-08 A
    low -> high, V [V] / I [A]:   -0.100000     V / -0.141497E-08 A
    """
    parsed = _parse_tbtrans_stdout_currents(tbt_stdout_pos)
    v_hl, i_hl_1spin = parsed[("high", "low")]
    v_lh, i_lh_1spin = parsed[("low", "high")]
    assert math.isclose(v_hl, +0.1, rel_tol=1e-12)
    assert math.isclose(v_lh, -0.1, rel_tol=1e-12)

    # Full spin-trace current for unpolarized nspin=1 multiplies per-spin TBtrans output by 2!
    i_total_unpol = _transiesta_542_total_current([i_hl_1spin], "non-polarized")
    assert math.isclose(i_total_unpol * 1e9, 2.82994, rel_tol=1e-5)

    # Collinear polarized sums _UP and _DN once (no extra factor of 2).
    i_total_col = _transiesta_542_total_current([0.8e-9, 0.61497e-9], "polarized")
    assert math.isclose(i_total_col * 1e9, 1.41497, rel_tol=1e-6)

    # Unsupported non-collinear / spin-orbit modes MUST be rejected for SIESTA 5.4.2 (P1-02).
    for unsupported in ("non-collinear", "spin-orbit"):
        with pytest.raises(NotImplementedError, match="5.4.2"):
            _transiesta_542_total_current([i_hl_1spin], unsupported)

    # Reoriented conservation check passes for opposed directed fluxes (+1.41497 nA vs -1.41497 nA).
    assert _check_current_conservation_opposed(i_hl_1spin, i_lh_1spin) is True
    assert _check_current_conservation_opposed(0.0, 1.0e-16) is True  # 1 pA floor
    # Strict threshold rejects 1 fA imbalance against 1 pA floor (1e-15 / 1e-12 = 1e-3, not < 1e-3).
    assert _check_current_conservation_opposed(1.0e-15, 0.0) is False
    # Negative test: 0.5% leakage imbalance must fail.
    assert _check_current_conservation_opposed(+1.0e-6, -1.005e-6) is False
    # Mutant check: naive subtraction |I_{L->R} - I_{R->L}| gives relative error 2.0 (WRONG!).
    naive_diff_rel = abs(i_hl_1spin - i_lh_1spin) / max(abs(i_hl_1spin), abs(i_lh_1spin), 1e-12)
    assert math.isclose(naive_diff_rel, 2.0, rel_tol=1e-12)


def test_negf_landauer_current_contract_units_isothermal_and_thermoelectric():
    # 1. Exact joule-domain vs eV-domain integration equivalence (P1-04).
    t0 = 1.0
    for v_bias in (-0.1, 0.0, +0.1):
        i_ev = _landauer_current_ampere(lambda e, v: np.full_like(e, t0), v_bias, 300.0, domain="ev")
        i_j = _landauer_current_ampere(lambda e, v: np.full_like(e, t0), v_bias, 300.0, domain="joule")
        assert math.isclose(i_ev, i_j, rel_tol=1e-13, abs_tol=1e-22)
        assert math.isclose(i_j, _G0_QUANTUM * t0 * v_bias, rel_tol=1e-10, abs_tol=1e-20)

    # 2. Energy-dependent Breit-Wigner resonance: dI/dV|_{V->0} -> G_bal as T -> 0.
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

    # 3. Isothermal electrode-reversal symmetry:
    #    I(-V) == -I(V) for inversion-symmetric junction; L/R swap flips sign for asymmetric Stark shift.
    def asym_lr(e, v):
        return 2.0 * (gamma ** 2) / ((e - (e0 + 0.15 * v)) ** 2 + gamma ** 2)

    def asym_rl(e, v):
        return 2.0 * (gamma ** 2) / ((e - (e0 - 0.15 * v)) ** 2 + gamma ** 2)

    assert math.isclose(
        _landauer_current_ampere(bw, -0.25, 300.0),
        -_landauer_current_ampere(bw, +0.25, 300.0),
        rel_tol=1e-12,
    )
    assert math.isclose(
        _landauer_current_ampere(asym_lr, +0.25, 300.0),
        -_landauer_current_ampere(asym_rl, -0.25, 300.0),
        rel_tol=1e-12,
    )

    # 4. Thermoelectric counterexample (P1-04): hot left reservoir (600 K vs 100 K)
    #    reverses sign even at positive chemical bias V_bias = +0.01 V (mu_L=+0.005, mu_R=-0.005 eV)
    #    for a unit-height Lorentzian centered at -0.05 eV with 0.005 eV half-width.
    def lorentz_neg(e, v):
        return (0.005 ** 2) / ((e + 0.05) ** 2 + 0.005 ** 2)

    i_thermo_pos_v = _landauer_current_ampere(lorentz_neg, +0.01, 600.0, 100.0)
    i_thermo_zero_v = _landauer_current_ampere(lorentz_neg, 0.0, 600.0, 100.0)
    assert i_thermo_pos_v < 0.0 and math.isclose(i_thermo_pos_v * 1e9, -135.19, rel_tol=5e-3)
    assert i_thermo_zero_v < 0.0 and math.isclose(i_thermo_zero_v * 1e9, -150.44, rel_tol=5e-3)
    # Reservoir interchange under T_L != T_R MUST swap both bias sign AND (T_L <-> T_R)!
    i_thermo_swapped = _landauer_current_ampere(lorentz_neg, -0.01, 100.0, 600.0)
    assert math.isclose(i_thermo_swapped, -i_thermo_pos_v, rel_tol=1e-12)


def test_qe_electric_field_eamp_vs_esm_bc2_magnitude_and_sign():
    eamp_v_per_a = _HARTREE_EV / _BOHR_ANGSTROM       # 1 Ha / (e * a_0)
    esm_v_per_a = _RYDBERG_EV / _BOHR_ANGSTROM        # 1 Ry / (e * a_0)

    assert math.isclose(eamp_v_per_a, 51.4220674763, rel_tol=1e-11)
    assert math.isclose(esm_v_per_a, 25.7110337382, rel_tol=1e-11)
    assert math.isclose(eamp_v_per_a / esm_v_per_a, 2.0, rel_tol=1e-15)

    # Exact CODATA 2018 magnitudes for |E| = 0.5 V/A (P1-05).
    e_target_v_per_a = 0.5
    eamp_mag = e_target_v_per_a / eamp_v_per_a
    esm_mag = e_target_v_per_a / esm_v_per_a
    assert math.isclose(eamp_mag, 0.009723451906, rel_tol=1e-9)
    assert math.isclose(esm_mag, 0.019446903811, rel_tol=1e-9)
    assert math.isclose(esm_mag / eamp_mag, 2.0, rel_tol=1e-15)

    # Opposite explicit bare ionic force sign along +z between add_efield.f90 (+2*Z_v*eamp)
    # and esm_force_mod.f90 bc2 (-Z_v*esm_efield) in Ry/bohr:
    z_val = 4.0
    f_sawtooth_ry_per_bohr = +2.0 * z_val * eamp_mag
    # Matching the SAME +z ionic force under ESM bc2 requires esm_efield = -2 * eamp!
    f_esm_matched = -z_val * (-2.0 * eamp_mag)
    assert math.isclose(f_esm_matched, f_sawtooth_ry_per_bohr, rel_tol=1e-15)
    # Mutant check: blindly keeping the same sign reverses the ionic force direction!
    f_esm_wrong_sign = -z_val * (+2.0 * eamp_mag)
    assert math.isclose(f_esm_wrong_sign, -f_sawtooth_ry_per_bohr, rel_tol=1e-15)


def _pulse_energy_exact_piecewise_linear(
    t: np.ndarray,
    v_cell: np.ndarray,
    i_cell: np.ndarray,
    i_comp: float,
) -> tuple[float, float]:
    """Exact (E_diss, E_excess) [J] for signed piecewise-linear V(t), I(t).

    Splits every time step at both compliance thresholds I = +/- I_comp AND all
    zero crossings I = 0, V = 0, then integrates both I(t)*V(t) and
    (|I(t)| - I_comp)*|V(t)| consistently with exact polynomial / Simpson
    quadrature on every subinterval (P1-07, P1-11).
    """
    if i_comp < 0.0:
        raise ValueError("compliance current i_comp must be non-negative")
    e_diss = 0.0
    e_excess = 0.0
    for k in range(len(t) - 1):
        t0, t1 = float(t[k]), float(t[k + 1])
        dt_full = t1 - t0
        if dt_full < 0.0:
            raise ValueError("time grid must be non-decreasing")
        if dt_full == 0.0:
            continue
        v0, v1 = float(v_cell[k]), float(v_cell[k + 1])
        i0, i1 = float(i_cell[k]), float(i_cell[k + 1])
        dv, di = v1 - v0, i1 - i0

        knots = [0.0, 1.0]
        if di != 0.0:
            for target in (0.0, i_comp, -i_comp):
                s = (target - i0) / di
                if 0.0 < s < 1.0:
                    knots.append(s)
        if dv != 0.0:
            s = -v0 / dv
            if 0.0 < s < 1.0:
                knots.append(s)
        knots = sorted(set(knots))

        for sa, sb in zip(knots[:-1], knots[1:], strict=True):
            dt = (sb - sa) * dt_full
            if dt <= 0.0:
                continue
            va, vb = v0 + sa * dv, v0 + sb * dv
            ia, ib = i0 + sa * di, i0 + sb * di
            vm, im = 0.5 * (va + vb), 0.5 * (ia + ib)
            # Exact integral of quadratic I(t)*V(t) over [ta, tb].
            e_diss += (dt / 6.0) * (ia * va + 4.0 * im * vm + ib * vb)
            # On each subinterval, sign(I), sign(V), and (|I| > I_comp) are constant.
            if abs(im) > i_comp:
                da = abs(ia) - i_comp
                db = abs(ib) - i_comp
                dm = abs(im) - i_comp
                e_excess += (dt / 6.0) * (da * abs(va) + 4.0 * dm * abs(vm) + db * abs(vb))
    return float(e_diss), float(e_excess)


def test_ngspice_exact_crossing_overshoot_probe_sign_and_refinement():
    # 1. Exact analytical checks on single 1 ns linear segments with 0.1 mA clamp (P1-07):
    t1 = np.array([0.0, 1.0e-9])
    # (a) Within-step bipolar reversal: V from -1 -> +1 V, I from -1 -> +1 mA
    #     Exact: E_diss = 1/3 pJ, E_excess = 0.2835 pJ!
    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([-1.0, +1.0]), np.array([-1.0e-3, +1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 3.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.2835e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    # (b) Simultaneous ramp: V: 0 -> 1 V, I: 0 -> 1 mA -> E_diss = 1/3 pJ, E_excess = 0.2835 pJ.
    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([0.0, 1.0]), np.array([0.0, 1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 3.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.2835e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    # (c) Opposing linear ramp (nonnegative instantaneous power everywhere!):
    #     V: 1 -> 0 V, I: 0 -> 1 mA -> E_diss = 1/6 pJ, E_excess = 0.1215 pJ (bound holds!).
    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([1.0, 0.0]), np.array([0.0, 1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 6.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.1215e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    # (d) Exact threshold equality |I(t)| == I_comp gives E_excess == 0.0.
    ed_eq, ex_eq = _pulse_energy_exact_piecewise_linear(
        t1, np.array([1.0, 1.0]), np.array([0.1e-3, 0.1e-3]), 0.1e-3
    )
    assert math.isclose(ed_eq, 0.1e-12, rel_tol=1e-14)
    assert ex_eq == 0.0

    # (e) Within-step asymmetric zero crossings (V crosses 0 at s=0.25, I crosses 0 at s=0.75)
    #     -> non-passive subinterval where I*V < 0; verify exact analytical value vs dense quadrature!
    v_asym = np.array([-1.0, +3.0])
    i_asym = np.array([-3.0e-3, +1.0e-3])
    ed_asym, ex_asym = _pulse_energy_exact_piecewise_linear(t1, v_asym, i_asym, 0.5e-3)
    t_dense = np.linspace(0.0, 1.0e-9, 20001)
    s_dense = t_dense / 1.0e-9
    vd = -1.0 + 4.0 * s_dense
    id_ = (-3.0 + 4.0 * s_dense) * 1e-3
    ed_ref = float(_TRAPZ(id_ * vd, t_dense))
    ex_ref = float(_TRAPZ(np.maximum(np.abs(id_) - 0.5e-3, 0.0) * np.abs(vd), t_dense))
    assert math.isclose(ed_asym, ed_ref, rel_tol=1e-6)
    assert math.isclose(ex_asym, ex_ref, rel_tol=1e-6)

    # 2. Exact ngspice 47 trapezoid-pulse probe check (P1-06):
    #    1 V magnitude, 1 ns rise, 8 ns flat top, 1 ns fall across 1 kOhm core (1 mA peak).
    #    Exact: E_diss = 1e-3 * (1/3 + 8 + 1/3) nJ = 8.666666... pJ;
    #    At I_comp = 0.5 mA: E_excess = 4.208333... pJ.
    t_trap = np.array([0.0, 1.0, 9.0, 10.0]) * 1e-9
    v_trap = np.array([0.0, 1.0, 1.0, 0.0])
    i_vsense_drive_to_core = v_trap / 1000.0  # Vsense drive core 0 -> I_cell = +i(vsense)
    ed_pos, ex_pos = _pulse_energy_exact_piecewise_linear(
        t_trap, v_trap, +i_vsense_drive_to_core, 0.5e-3
    )
    assert math.isclose(ed_pos * 1e12, 26.0 / 3.0, rel_tol=1e-13)  # +8.66667 pJ
    assert math.isclose(ex_pos * 1e12, 101.0 / 24.0, rel_tol=1e-13)  # 4.20833 pJ
    assert 0.0 <= ex_pos <= ed_pos

    # Bipolar RESET symmetry (-V, -I) gives identical positive E_diss and E_excess.
    ed_neg_pol, ex_neg_pol = _pulse_energy_exact_piecewise_linear(
        t_trap, -v_trap, -i_vsense_drive_to_core, 0.5e-3
    )
    assert math.isclose(ed_neg_pol, ed_pos, rel_tol=1e-14)
    assert math.isclose(ex_neg_pol, ex_pos, rel_tol=1e-14)

    # Mutant check: applying wrong sign (-i(vsense)) on Vsense drive core 0 gives NEGATIVE energy!
    ed_wrong_sign, _ = _pulse_energy_exact_piecewise_linear(
        t_trap, v_trap, -i_vsense_drive_to_core, 0.5e-3
    )
    assert ed_wrong_sign < 0.0 and math.isclose(ed_wrong_sign, -ed_pos, rel_tol=1e-14)

    # 3. Time-step refinement invariance (piecewise-linear exact, smooth O(dt^2) convergence).
    t_ref = np.linspace(0.0, 10.0e-9, 101)
    v_ref = np.interp(t_ref, t_trap, v_trap)
    i_ref = v_ref / 1000.0
    ed_refined, ex_refined = _pulse_energy_exact_piecewise_linear(t_ref, v_ref, i_ref, 0.5e-3)
    assert math.isclose(ed_refined, ed_pos, rel_tol=1e-12)
    assert math.isclose(ex_refined, ex_pos, rel_tol=1e-12)

    # Smooth pulse convergence under grid refinement: V(t) = sin(pi t / T), I(t) = V(t) / 1k.
    t_dur = 10e-9
    e_diss_exact_sin = 0.5 * (1.0 / 1000.0) * t_dur  # 5 pJ
    errs_sin = []
    for n_pts in (21, 81, 321):
        tg = np.linspace(0.0, t_dur, n_pts)
        vg = np.sin(math.pi * tg / t_dur)
        ig = vg / 1000.0
        ed_s, ex_s = _pulse_energy_exact_piecewise_linear(tg, vg, ig, 0.5e-3)
        assert 0.0 <= ex_s <= ed_s
        errs_sin.append(abs(ed_s - e_diss_exact_sin) / e_diss_exact_sin)
    assert errs_sin[2] < errs_sin[1] < errs_sin[0]

    # 4. Capacitive stored-energy separation: Delta E_cap = 0.5 C (V1^2 - V0^2), zero over closed cycle.
    c_shunt = 1.0e-12
    t_cap = np.linspace(0.0, 20e-9, 2001)
    v_ramp = np.where(t_cap <= 10e-9, t_cap / 10e-9, 2.0 - t_cap / 10e-9)
    i_cap = c_shunt * np.gradient(v_ramp, t_cap)
    e_cap_charge = float(_TRAPZ((i_cap * v_ramp)[t_cap <= 10e-9], t_cap[t_cap <= 10e-9]))
    e_cap_cycle = float(_TRAPZ(i_cap * v_ramp, t_cap))
    assert math.isclose(e_cap_charge, 0.5 * c_shunt * (1.0 ** 2 - 0.0 ** 2), rel_tol=1e-3)
    assert abs(e_cap_cycle) < 1e-15


# --------------------------------------------------------------------------
# 4. Public-commons governance & policy-parameterized hygiene checks.
# --------------------------------------------------------------------------

def _scan_text_against_policy(
    text: str,
    *,
    forbidden_tokens: tuple[str, ...] = (),
) -> list[str]:
    """Generic hygiene scanner (takes policy tokens as caller inputs; zero sensitive
    literals stored in this public module)."""
    email_re = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    trailer_re = re.compile(r"(?im)^[a-z-]+-authored-by\s*:")
    hits: list[str] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if email_re.search(line):
            hits.append(f"line {line_no}: email")
        if trailer_re.search(line):
            hits.append(f"line {line_no}: attribution trailer")
        for token in forbidden_tokens:
            pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])", re.IGNORECASE)
            if pat.search(line):
                hits.append(f"line {line_no}: forbidden token {token!r}")
    return hits


def test_public_commons_governance_and_hygiene():
    for key, entry in CODE_CREDITS.items():
        for field in ("name", "citation", "license", "license_source", "url"):
            assert entry.get(field), (key, field)
    for (rep, node), entry in PER_NODE_CREDITS.items():
        for field in ("name", "citation", "license", "license_source", "url"):
            assert entry.get(field), (rep, node, field)

    # P1-09: registry entry MUST exist AND must not have private visibility.
    reg_codes = json.loads((_REPO / "docs" / "data" / "registry.json").read_text(encoding="utf-8"))["code"]
    for key in ("qe", "transiesta", "ngspice"):
        assert key in reg_codes, f"{key!r} missing from docs/data/registry.json"
        assert reg_codes[key].get("visibility") != "private", key

    # Check ALL added/modified source, credit, semantics, and brief files (including credits.py!).
    checked_files = [
        _REPO / "omai" / "electronic_transport" / "domain.py",
        _REPO / "omai" / "electronic_transport" / "operator" / "nodes.py",
        _REPO / "omai" / "electronic_transport" / "operator" / "edges.py",
        _REPO / "omai" / "electronic_transport" / "operator" / "vocabulary.py",
        _REPO / "omai" / "electronic_transport" / "operator" / "dimensions_registry.py",
        _REPO / "omai" / "electronic_transport" / "representation" / "qe.py",
        _REPO / "omai" / "electronic_transport" / "representation" / "transiesta.py",
        _REPO / "omai" / "molecular" / "representation" / "qe.py",
        _REPO / "omai" / "analog_device_metrology" / "representation" / "qe.py",
        _REPO / "omai" / "analog_device_metrology" / "representation" / "ngspice.py",
        _REPO / "omai" / "representation" / "credits.py",
        _REPO / "omai" / "semantics.py",
        _REPO / "docs" / "data" / "briefs" / "transiesta.json",
        _REPO / "docs" / "data" / "code_pages.json",
    ]
    for path in checked_files:
        hits = _scan_text_against_policy(path.read_text(encoding="utf-8"))
        assert hits == [], f"hygiene violation in {path}: {hits}"

    for site_path in (
        _REPO / "docs" / "data" / "briefs" / "transiesta.json",
        _REPO / "docs" / "codes" / "transiesta" / "index.html",
        _REPO / "docs" / "codes" / "qe" / "index.html",
        _REPO / "docs" / "codes" / "ngspice" / "index.html",
    ):
        assert "\u2014" not in site_path.read_text(encoding="utf-8"), site_path

    # Mutation-killing self-test of the policy scanner with synthetic placeholders only
    # (constructed at runtime so no literal trailer or address appears in source).
    synthetic_policy = ("SYNTHETIC_RESTRICTED_MATERIAL", "SYNTHETIC_PRIVATE_ADAPTER")
    assert _scan_text_against_policy(
        "note referencing SYNTHETIC_RESTRICTED_MATERIAL", forbidden_tokens=synthetic_policy
    )
    synthetic_trailer = "-".join(("Synthetic", "authored", "by")) + ": Helper <" + "helper" + chr(64) + "example.invalid>"
    trailer_hits = _scan_text_against_policy(synthetic_trailer, forbidden_tokens=synthetic_policy)
    assert any("email" in h for h in trailer_hits) and any("trailer" in h for h in trailer_hits)
    assert _scan_text_against_policy(
        "clean crossing-aware quadrature note", forbidden_tokens=synthetic_policy
    ) == []
