"""Tests for BallisticConductance, JunctionCurrent, and open-source transport/device specs.

Covers the coherent Landauer-Buttiker and open-boundary NEGF transport extension
(append-only store records 418-424) together with the open-source code
representations and attribution entries for Quantum ESPRESSO (neb.x, pp.x
plot_num=11, projwfc.x, pwcond.x), TranSIESTA/TBtrans (SIESTA 5.4.2), and
ngspice (.tran ProgrammingPulseEnergy):

  * ISQ dimensional algebra (CURRENT, CONDUCTANCE, VOLTAGE; AMPERE canonical unit)
  * Node/edge identities, DAG integrity, append-only store records 418-424,
    P4 contribution validation, catalog, semantics, and ISQ-Lean bridge
  * Per-field declarative-spec mutation-killing gates tied to structured
    convention declarations (no cross-field string masking):
      - QE 7.5 pwcond.x (code_api, notes, and operator discretization_choices
        checked individually; separate AlwireAl.cond.out stdout vs trans.alwire
        tran_file fixtures and Pt wire SOC fixture)
      - QE 7.5 projwfc.x .pdos_tot vs separate .pdos_atm#..._wfc#... files
      - SIESTA/TBtrans 5.4.2 (module docstring, frozen TRANSIESTA_CONVENTIONS,
        code_api, node-specific notes body, CONDITIONS, both operator
        discretization_choices & notes, node/edge descriptions, registry tag,
        and brief checked individually; genuine 25-point native TBtrans 5.4.2
        NetCDF Ry vs ASCII AVTRANS eV vs g12.6 stdout equivalence with
        separate synthetic unequal-k weight discrimination)
      - Consistent JunctionCurrent bias/temperature contract (V_{bias} in volts
        via declared_parameter_unit, joule vs eV integration equivalence,
        isothermal positive-slope / reversal symmetry, and thermoelectric
        T_L != T_R sign-reversal counterexample)
      - QE 7.5 neb.x sawtooth eamp vs ESM bc2-only esm_efield magnitude ratio
        and opposite explicit ionic-force sign along +z
      - ngspice 47 passive sign convention (both forward Vsense drive core 0 ->
        +i(vsense) and reversed Vsense core drive 0 -> -i(vsense) pinned
        individually in code_api and notes; overshoot subtraction pinned),
        exact crossing-aware piecewise-linear polynomial/Simpson integrator for
        E_diss and E_excess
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
# 2. Per-field declarative spec validators (no cross-field masking!).
# --------------------------------------------------------------------------

def _validate_qe_pwcond_fields(
    *,
    module_doc: str,
    conventions: dict,
    code_api: str,
    notes: str,
    op_choices: dict[str, str],
) -> None:
    """Validate EVERY QE 7.5 pwcond.x physics-bearing field independently."""
    # Structured declaration: pin EVERY key and value!
    assert set(conventions.keys()) == {
        "qe_release",
        "allowed_pseudopotentials",
        "excluded_pseudopotentials",
        "native_nspin1_t_tot_factor",
        "raw_nspin1_single_spin_factor",
        "collinear_nspin2_per_spin_factor",
        "noncolin_soc_spinor_factor",
        "bulk_mode_count_tol",
        "transport_axis",
        "first_layer_anchor",
        "mpi_pools",
    }
    assert conventions["qe_release"] == "7.5"
    assert conventions["allowed_pseudopotentials"] == ("NC", "USPP")
    assert conventions["excluded_pseudopotentials"] == ("PAW",)
    assert conventions["native_nspin1_t_tot_factor"] == 1.0
    assert conventions["raw_nspin1_single_spin_factor"] == 2.0
    assert conventions["collinear_nspin2_per_spin_factor"] == 1.0
    assert conventions["noncolin_soc_spinor_factor"] == 1.0
    assert conventions["bulk_mode_count_tol"] == 1e-3
    assert conventions["transport_axis"] == "z"
    assert conventions["first_layer_anchor"] == "z=0"
    assert conventions["mpi_pools"] == 1

    # Field 0: Module docstring independently.
    assert module_doc
    doc_norm = _collapse_ws(module_doc)
    assert "PAW pseudopotentials are unsupported and must be excluded" in doc_norm
    assert "DIRECTLY with factor 1: G_bal = (e^2 / h) * T_tot" in doc_norm
    assert "Tr[t^dagger t] = T_up + T_dn and G_bal = (e^2 / h) * (T_tot_up + T_tot_dn)" in doc_norm
    assert "Consume directly with factor 1: G_bal = (e^2 / h) * T_tot (NO extra factor of 2)" in doc_norm
    assert "(extra factor of 2)" not in doc_norm
    assert not re.search(r"T_up\s*-\s*T_dn|T_tot_up\s*-\s*T_tot_dn", doc_norm)

    # Field 1: SpaceRepresentationSpec.code_api["G_bal"] independently.
    assert "pwcond.x" in code_api
    assert "e^2 / h" in code_api
    assert "1 * T_tot for nspin=1 'T(x2 spins)' and for noncolin/SOC spinors" in code_api
    assert "T_tot_up + T_tot_dn once for collinear nspin=2" in code_api
    for bad in (r"2\s*\*\s*T_tot\b", r"2\s*\*\s*T_spinor", r"2\s*\*\s*T\(x2 spins\)"):
        assert not re.search(bad, code_api, re.IGNORECASE), (bad, code_api)

    # Field 2: SpaceRepresentationSpec.notes independently.
    for req in ("NC", "USPP", "PAW", "z=0", "-npool 1", "e^2 / h", "T(x2 spins)", "T_tot", "T_up + T_dn"):
        assert req in notes, f"missing {req!r} in QE pwcond notes"
    assert re.search(r"ALREADY multiplies .* by 2", notes)
    # Pin unpolarized direct consumption factor == 1 (catches factor 1 -> factor 2 mutation!).
    assert "consume T(x2 spins) or T_tot directly with factor 1" in notes
    assert "NEVER double T(x2 spins) or T_tot a second time" in notes
    assert "NEVER re-average an already k-weighted T_tot / tran_file" in notes
    assert "multiply by 2 ONLY if starting from a verified single-spin orbital channel sum" in notes
    # Pin SOC 1x AND explicit "NO extra factor of 2" (catches removing "NO "!).
    assert "consume spinor T / T_tot directly with factor 1 (NO extra factor of 2)" in notes
    assert "|T_k(x2 spins) - 2 * N_orb| < 1e-3" in notes
    assert "|T_k - N_spinor| < 1e-3" in notes
    for bad in (
        r"consume\s+T\(x2 spins\)\s+or\s+T_tot\s+directly\s+with\s+factor\s+2",
        r"\(extra factor of 2\)",
        r"with\s+extra\s+factor\s+of\s+2",
        r"2\s*\*\s*T_single\s+for\s+nspin=1",
        r"2\s*\*\s*T_spinor",
        r"2\s*\*\s*T\(x2 spins\)",
        r"2\s*\*\s*T_tot\b",
        r"2\s*e\^2\s*/\s*h\s*\*\s*T_spinor",
    ):
        assert not re.search(bad, notes, re.IGNORECASE), f"forbidden QE pwcond pattern: {bad}"

    # Field 3: OperatorRepresentationSpec.discretization_choices individually.
    assert "NC" in op_choices["pseudopotentials"] and "USPP" in op_choices["pseudopotentials"]
    assert "PAW strictly excluded" in op_choices["pseudopotentials"]
    assert "z=0" in op_choices["lead_and_scattering_geometry"]
    assert "-npool 1" in op_choices["complex_band_and_kmesh"]
    assert "do not re-average already k-weighted T_tot" in op_choices["complex_band_and_kmesh"]
    vspin = op_choices["verification_and_spin"]
    assert "1x already-doubled nspin=1 T(x2 spins)/T_tot" in vspin
    assert "2x only on verified single-spin channel sum" in vspin
    assert "T_up+T_dn once for nspin=2" in vspin
    assert "1x spinor T/T_tot for SOC" in vspin
    assert "< 1e-3" in vspin
    assert not re.search(r"2x\s+spinor|2x\s+already-doubled", vspin, re.IGNORECASE)


def _validate_qe_neb_fields(
    *,
    module_doc: str,
    conventions: dict,
    notes: str,
    electric_field_choice: str,
) -> None:
    """Validate QE 7.5 sawtooth eamp vs ESM bc2-only esm_efield fields independently."""
    assert set(conventions.keys()) == {
        "qe_release",
        "sawtooth_unit_v_per_a",
        "esm_bc2_unit_v_per_a",
        "uniform_esm_bc_allowed",
        "uniform_esm_bc_excluded",
        "sawtooth_bare_ionic_force_sign_plus_z",
        "esm_bc2_bare_ionic_force_sign_plus_z",
        "equivalent_esm_efield_over_eamp",
    }
    assert conventions["qe_release"] == "7.5"
    assert conventions["uniform_esm_bc_allowed"] == ("bc2",)
    assert conventions["uniform_esm_bc_excluded"] == ("bc3",)
    assert conventions["sawtooth_bare_ionic_force_sign_plus_z"] == +1
    assert conventions["esm_bc2_bare_ionic_force_sign_plus_z"] == -1
    assert conventions["equivalent_esm_efield_over_eamp"] == -2.0
    assert math.isclose(conventions["sawtooth_unit_v_per_a"], 51.4220674763, rel_tol=1e-12)
    assert math.isclose(conventions["esm_bc2_unit_v_per_a"], 25.7110337382, rel_tol=1e-12)

    # Check module docstring independently.
    assert module_doc
    doc_norm = _collapse_ws(module_doc)
    assert "51.4220674763 V/A" in doc_norm and "25.7110337382 V/A" in doc_norm
    assert "STRICTLY esm_bc='bc2'" in doc_norm
    assert "esm_bc='bc3' does NOT apply a uniform esm_efield" in doc_norm
    assert "+2 * Z_v * eamp" in doc_norm and "-Z_v * esm_efield" in doc_norm

    # Check notes independently.
    assert "51.4220674763" in notes and "25.7110337382" in notes
    assert "0.009723451906" in notes and "0.019446903811" in notes
    assert "uniform esm_efield applies ONLY to esm_bc='bc2'" in notes
    assert "esm_bc='bc3' does NOT apply a uniform esm_efield" in notes
    assert "+2 * Z_v * eamp" in notes and "-Z_v * esm_efield" in notes
    assert "OPPOSITE explicit ionic force sign along +z" in notes
    assert re.search(r"esm_bc='bc2'\s*/\s*'bc3'", notes) is None

    # Check operator discretization choice independently.
    assert "51.4220674763" in electric_field_choice and "25.7110337382" in electric_field_choice
    assert "ESM bc2-only esm_efield" in electric_field_choice
    assert "bc3 does not apply uniform esm_efield" in electric_field_choice
    assert "+2*Z_v*eamp" in electric_field_choice and "-Z_v*esm_efield" in electric_field_choice
    assert re.search(r"bc2\s*/\s*bc3", electric_field_choice, re.IGNORECASE) is None


def _strip_conditions(notes: str, conditions: str) -> str:
    assert notes.endswith(conditions), "notes must end with module CONDITIONS suffix"
    return notes[: -len(conditions)]


def _assert_no_opposed_subtraction(text: str, label: str) -> None:
    """Reject raw opposed-flux subtraction in any TranSIESTA/NEGF surface."""
    assert "|I_{L->R} - I_{R->L}|" not in text, f"raw opposed subtraction in {label}"
    assert "|I_L^(in) - I_R^(in)|" not in text, f"raw inward subtraction in {label}"


def _assert_no_unsupported_542_soc(text: str, label: str) -> None:
    for forbidden_soc in (
        r"1x\s+for\s+non-collinear\s*/\s*spin-orbit",
        r"Spin treatment\s*\(non-polarized,\s*polarized,\s*non-collinear,\s*or\s*spin-orbit\)",
        r"so spin-orbit runs never double-count",
        r"supports\s+(?:unpolarized,\s*collinear,\s*)?(?:and\s+)?(?:non-collinear|spin-orbit)",
        r"non-collinear\s+and\s+spin-orbit\s+transport\s+are\s+supported",
    ):
        assert not re.search(forbidden_soc, text, re.IGNORECASE), (
            f"unsupported SIESTA 5.4.2 spinor claim in {label}: {forbidden_soc}"
        )


_EXPECTED_TRANSIESTA_CONVENTION_KEYS = frozenset({
    "siesta_release",
    "supported_spin_modes",
    "unsupported_spin_modes",
    "spin_factor_nspin1",
    "spin_factor_nspin2_per_channel",
    "avtrans_energy_unit",
    "avtrans_already_k_averaged",
    "netcdf_energy_unit",
    "netcdf_mu_unit",
    "netcdf_kt_unit",
    "netcdf_k_resolved",
    "netcdf_has_scalar_current",
    "rydberg_ev",
    "fermi_window_sign",
    "isothermal_common_temperature",
    "voltage_parameter",
    "voltage_unit",
    "conservation_opposed_flux_op",
    "conservation_rel_tol",
    "conservation_floor_ampere",
    "conservation_floor_after_spin_normalization",
    "require_tbt_t_all",
})


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _validate_transiesta_fields(
    *,
    module_doc: str,
    conventions: dict,
    conditions: str,
    bc_api: str,
    bc_notes: str,
    jc_api: str,
    jc_notes: str,
    op_bc_choices: dict[str, str],
    op_bc_notes: str,
    op_jc_choices: dict[str, str],
    op_jc_notes: str,
    op_jc_param_units: dict[str, str],
    edge_jc_description: str,
    node_jc_description: str,
    registry_tag_desc: str,
    brief: dict,
) -> None:
    """Validate EVERY TranSIESTA / TBtrans 5.4.2 physics-bearing field independently
    and cross-bind ALL fields of TRANSIESTA_CONVENTIONS against prose, APIs, and specs."""
    # Structured declaration: pin EVERY key and value (zero omitted fields!).
    assert set(conventions.keys()) == _EXPECTED_TRANSIESTA_CONVENTION_KEYS
    assert conventions["siesta_release"] == "5.4.2"
    assert conventions["supported_spin_modes"] == ("non-polarized", "polarized")
    assert conventions["unsupported_spin_modes"] == ("non-collinear", "spin-orbit")
    assert conventions["spin_factor_nspin1"] == 2.0
    assert conventions["spin_factor_nspin2_per_channel"] == 1.0
    assert conventions["avtrans_energy_unit"] == "eV"
    assert conventions["avtrans_already_k_averaged"] is True
    assert conventions["netcdf_energy_unit"] == "Ry"
    assert conventions["netcdf_mu_unit"] == "Ry"
    assert conventions["netcdf_kt_unit"] == "Ry"
    assert conventions["netcdf_k_resolved"] is True
    assert conventions["netcdf_has_scalar_current"] is False
    assert math.isclose(conventions["rydberg_ev"], _RYDBERG_EV, rel_tol=1e-12)
    assert conventions["fermi_window_sign"] == "f_L(E) - f_R(E)"
    assert conventions["isothermal_common_temperature"] is True
    assert conventions["voltage_parameter"] == r"V_{bias}"
    assert conventions["voltage_unit"] == "volt"
    assert conventions["conservation_opposed_flux_op"] == "add"
    assert math.isclose(conventions["conservation_rel_tol"], 1e-3, rel_tol=0.0, abs_tol=0.0)
    assert math.isclose(conventions["conservation_floor_ampere"], 1e-12, rel_tol=0.0, abs_tol=0.0)
    assert conventions["conservation_floor_after_spin_normalization"] is True
    assert conventions["require_tbt_t_all"] is True

    # Derived canonical strings bound directly to TRANSIESTA_CONVENTIONS.
    nc_unit = conventions["netcdf_energy_unit"]
    av_unit = conventions["avtrans_energy_unit"]
    v_param = conventions["voltage_parameter"]
    v_unit = conventions["voltage_unit"]
    tbt_t_all_str = "TBT.T.All true" if conventions["require_tbt_t_all"] else "TBT.T.All false"
    cons_floor_label = "1 pA" if math.isclose(conventions["conservation_floor_ampere"], 1e-12, rel_tol=0.0) else "WRONG"
    cons_tol_label = "1e-3" if math.isclose(conventions["conservation_rel_tol"], 1e-3, rel_tol=0.0) else "WRONG"
    cons_expr = f"|I_{{L->R}} + I_{{R->L}}| / max(|I_{{L->R}}|, |I_{{R->L}}|, {cons_floor_label}) < {cons_tol_label}"

    # Field 0: Module docstring independently (catches transiesta.py:58 NetCDF unit Ry -> eV!).
    assert module_doc, "transiesta module docstring must be non-empty"
    doc_norm = _collapse_ws(module_doc)
    assert f'(E/mu/kT in {nc_unit}, k-resolved with wkpt)' in doc_norm
    assert f'({nc_unit} -> {av_unit}/J, k-weight by wkpt once)' in doc_norm
    assert f'stored in RYDBERGS (unit="{nc_unit}", NOT {av_unit}; 1 {nc_unit} = {conventions["rydberg_ev"]} {av_unit})' in doc_norm
    assert 'unit="eV"' not in doc_norm
    assert f'energy column E is in {av_unit}' in doc_norm
    assert "do NOT re-weight" in doc_norm
    assert "weight k-resolved transmission by wkpt ONCE" in doc_norm
    assert "does NOT store a scalar integrated TBT.Current" in doc_norm
    assert "G_bal = 2 * (e^2 / h) * T_1(E_F, V=0)" in doc_norm
    assert "I_junc = 2 * I_stdout(L -> R)" in doc_norm
    assert "G_bal = (e^2 / h) * (T_up(E_F, V=0) + T_dn(E_F, V=0))" in doc_norm
    assert "I_junc = I_up(L -> R) + I_dn(L -> R)" in doc_norm
    assert not re.search(r"T_up\([^)]*\)\s*-\s*T_dn|I_up\([^)]*\)\s*-\s*I_dn", doc_norm)
    assert "Non-collinear and spin-orbit transport are NOT implemented in TranSIESTA / TBtrans 5.4.2" in doc_norm
    assert f"{v_param} is declared in {v_unit}s" in doc_norm
    assert f'[{conventions["fermi_window_sign"]}]' in doc_norm
    assert "T_L = T_R = T" in doc_norm
    assert "contour.eq inside each TS.ChemPot.<name>" in doc_norm
    assert "TS.Contours.Eq" not in doc_norm
    assert f"enable {tbt_t_all_str}" in doc_norm
    assert cons_expr in doc_norm
    assert f"{cons_floor_label} floor applied AFTER spin normalization" in doc_norm
    doc_without_caution = re.sub(
        r"NEVER subtract raw opposed fluxes\s*\|I_\{L->R\} - I_\{R->L\}\|",
        "",
        doc_norm,
    )
    _assert_no_opposed_subtraction(doc_without_caution, "module_doc")
    _assert_no_unsupported_542_soc(doc_norm, "module_doc")

    # Field 1: TRANSIESTA_BALLISTIC_CONDUCTANCE.code_api["G_bal"] independently.
    assert "2 * (e^2/h) * T_1 for nspin=1" in bc_api
    assert "(e^2/h) * (T_up + T_dn) for collinear nspin=2" in bc_api
    assert not re.search(r"T_up\s*-\s*T_dn", bc_api)
    assert f"<SystemLabel>.TBT.AVTRANS_<El1>-<El2> (E in {av_unit})" in bc_api
    assert f"<SystemLabel>.TBT.nc (E/mu/kT in {nc_unit}, weighted once by wkpt" in bc_api
    assert "TBT.nc (E in eV" not in bc_api
    _assert_no_unsupported_542_soc(bc_api, "bc_api")

    # Field 2: TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"] independently.
    assert "2 * I_1 for nspin=1" in jc_api
    assert "I_up + I_dn for collinear nspin=2" in jc_api
    assert not re.search(r"I_up\s*-\s*I_dn", jc_api)
    assert f"<SystemLabel>.TBT[_UP|_DN].AVTRANS_<El1>-<El2> (E in {av_unit}, already k-averaged)" in jc_api
    assert f"<SystemLabel>.TBT[_UP|_DN].nc (E, mu, kT in {nc_unit} with unit='{nc_unit}'" in jc_api
    assert f"{conventions['rydberg_ev']} {av_unit}/{nc_unit}" in jc_api
    assert "weight k-resolved T by wkpt once" in jc_api
    assert ".TBT.nc stores no scalar integrated TBT.Current" in jc_api
    assert "eV-grid Landauer integral of directional T from <SystemLabel>.TBT[_UP|_DN].AVTRANS_<El1>-<El2> / <SystemLabel>.TBT[_UP|_DN].nc" not in jc_api
    _assert_no_unsupported_542_soc(jc_api, "jc_api")

    # Field 3: TRANSIESTA_BALLISTIC_CONDUCTANCE.notes body (excluding CONDITIONS).
    bc_body = _strip_conditions(bc_notes, conditions)
    assert "2 * (e^2 / h) * T_1(E_F)" in bc_body
    assert "(e^2 / h) * (T_up(E_F) + T_dn(E_F))" in bc_body
    assert not re.search(r"T_up\(E_F\)\s*-\s*T_dn\(E_F\)", bc_body)
    assert f"<SystemLabel>.TBT.AVTRANS_<El1>-<El2> (E in {av_unit}, already k_||-averaged)" in bc_body
    assert f"<SystemLabel>.TBT.nc (E, mu, kT in {nc_unit} with unit='{nc_unit}'" in bc_body
    assert f"{conventions['rydberg_ev']} {av_unit}/{nc_unit}" in bc_body
    assert "weight k-resolved T by wkpt once" in bc_body
    assert "Non-collinear and spin-orbit transport are NOT supported in TranSIESTA / TBtrans 5.4.2" in bc_body
    _assert_no_unsupported_542_soc(bc_body, "bc_body")

    # Field 4: TRANSIESTA_JUNCTION_CURRENT.notes body (excluding CONDITIONS).
    jc_body = _strip_conditions(jc_notes, conditions)
    assert f'[{conventions["fermi_window_sign"]}]' in jc_body
    assert not re.search(r"\[\s*f_R\s*\(E\)\s*-\s*f_L\s*\(E\)\s*\]", jc_body)
    assert f"V_bias = (mu_L - mu_R) / e (in {v_unit}s" in jc_body
    assert "T_L = T_R = T" in jc_body
    assert "local overrides of global ElectronicTemperature" in jc_body
    assert "I_junc = 2 * I_stdout(L -> R)" in jc_body
    assert "I_junc = I_up(L -> R) + I_dn(L -> R)" in jc_body
    assert not re.search(r"I_up\(L -> R\)\s*-\s*I_dn\(L -> R\)", jc_body)
    assert f"ASCII .TBT[_UP|_DN].AVTRANS_<El1>-<El2> (energy column E in {av_unit}, already k_||-averaged)" in jc_body
    assert "NetCDF .TBT[_UP|_DN].nc" in jc_body
    assert f"E, mu, and kT in {nc_unit} with unit='{nc_unit}'" in jc_body
    assert "no scalar integrated TBT.Current" in jc_body
    assert "read and validate unit attributes" in jc_body
    assert f"{conventions['rydberg_ev']} {av_unit}/{nc_unit}" in jc_body
    assert "weight k-resolved data by wkpt once" in jc_body
    # Precision wording: reject "match identically" overclaim; require g12.6 + near-zero wording.
    assert "match identically" not in jc_body
    assert (
        "full-precision NetCDF and AVTRANS integrations agree tightly and match printed "
        "stdout within TBtrans g12.6 output precision plus a small absolute allowance near zero"
    ) in jc_body
    assert "Non-collinear and spin-orbit transport are NOT supported in TranSIESTA / TBtrans 5.4.2" in jc_body
    assert ".TSDE" in jc_body
    assert "contour.eq" in jc_body and "TS.ChemPot.<name>" in jc_body and "TS.Contour.<segment>" in jc_body
    assert "TS.Contours.Eq" not in jc_body
    assert tbt_t_all_str in jc_body
    assert cons_expr in jc_body
    assert f"{cons_floor_label} floor applied after spin normalization" in jc_body
    _assert_no_opposed_subtraction(jc_body, "jc_body")
    assert "|I_L - I_R|" not in jc_body
    _assert_no_unsupported_542_soc(jc_body, "jc_body")

    # Field 5: Module CONDITIONS independently.
    assert "multiply per-spin TBtrans outputs by 2" in conditions
    assert "sum _UP and _DN channels once" in conditions
    assert "non-collinear and spin-orbit transport are unsupported in SIESTA/TranSIESTA/TBtrans 5.4.2" in conditions
    assert f"unit='{nc_unit}', 1 {nc_unit} = {conventions['rydberg_ev']} {av_unit}" in conditions
    assert "weight by wkpt once" in conditions
    assert "contour.eq inside each TS.ChemPot.<name> and named TS.Contour.<segment> blocks" in conditions
    assert "TS.Contours.Eq" not in conditions
    assert "T_L = T_R = T" in conditions
    assert f"{v_param} in {v_unit}s" in conditions
    assert tbt_t_all_str in conditions
    assert cons_expr in conditions
    assert f"{cons_floor_label} floor applied after spin normalization" in conditions
    _assert_no_opposed_subtraction(conditions, "conditions")
    assert "|I_L - I_R|" not in conditions
    _assert_no_unsupported_542_soc(conditions, "conditions")

    # Field 6: Operator discretization choices & notes individually (BOTH operators!).
    # Pins exact arithmetic for T_up + T_dn (line 308), I_up + I_dn (line 327),
    # and "weight k once" (line 325) plus exact parameter_units == {V_{bias}: volt}!
    bc_spin = op_bc_choices["spin_support_and_normalization"]
    assert "unpolarized nspin=1 (2x TBtrans per-spin T_1)" in bc_spin
    assert "collinear polarized nspin=2 (T_up + T_dn)" in bc_spin
    assert not re.search(r"T_up\s*-\s*T_dn", bc_spin)
    assert "non-collinear and spin-orbit transport are unsupported in 5.4.2" in bc_spin
    _assert_no_unsupported_542_soc(bc_spin, "compute_ballistic_conductance.spin_support_and_normalization")

    jc_spin = op_jc_choices["spin_support_and_normalization"]
    assert "unpolarized nspin=1 (2x TBtrans per-spin stdout/transmission)" in jc_spin
    assert "collinear polarized nspin=2 (I_up + I_dn)" in jc_spin
    assert not re.search(r"I_up\s*-\s*I_dn", jc_spin)
    assert "non-collinear and spin-orbit transport are unsupported in 5.4.2" in jc_spin
    _assert_no_unsupported_542_soc(jc_spin, "compute_junction_current.spin_support_and_normalization")

    bc_units = op_bc_choices["units_and_storage"]
    assert f"ASCII .AVTRANS_<El1>-<El2> uses E in {av_unit} (already k-averaged)" in bc_units
    assert f"NetCDF .TBT[_UP|_DN].nc uses E, mu, kT in {nc_unit} (unit='{nc_unit}', {conventions['rydberg_ev']} {av_unit}/{nc_unit})" in bc_units
    assert "validate unit attributes" in bc_units

    jc_units = op_jc_choices["units_and_storage"]
    assert f"ASCII .AVTRANS_<El1>-<El2> uses E in {av_unit} (already k-averaged)" in jc_units
    assert f"NetCDF .TBT[_UP|_DN].nc stores E, mu, and kT in {nc_unit} (unit='{nc_unit}', {conventions['rydberg_ev']} {av_unit}/{nc_unit}) and k-resolved T with wkpt (no scalar TBT.Current)" in jc_units
    assert "validate unit attributes, convert E/mu/kT/dE consistently, weight k once, and cross-check NetCDF vs AVTRANS vs stdout" in jc_units
    assert "weight k twice" not in jc_units.lower()

    assert "contour.eq inside TS.ChemPot.<name>" in op_bc_choices["contours_and_kmesh"]
    assert "weight k-resolved .TBT.nc once by wkpt, do not re-weight k-averaged AVTRANS" in op_bc_choices["contours_and_kmesh"]
    assert "twice" not in op_bc_choices["contours_and_kmesh"].lower()
    assert "TS.Contours.Eq" not in op_bc_choices["contours_and_kmesh"]
    assert "contour.eq inside TS.ChemPot.<name>" in op_jc_choices["contours_and_quadrature"]
    assert "TS.Contours.Eq" not in op_jc_choices["contours_and_quadrature"]
    assert "T_L = T_R = T" in op_jc_choices["electrodes_bias_and_temperature"]
    assert f"{v_param} in {v_unit}s" in op_jc_choices["electrodes_bias_and_temperature"]
    assert tbt_t_all_str in op_jc_choices["conservation_and_symmetry"]
    assert cons_expr in op_jc_choices["conservation_and_symmetry"]
    assert f"{cons_floor_label} floor after spin normalization" in op_jc_choices["conservation_and_symmetry"]
    _assert_no_opposed_subtraction(op_jc_choices["conservation_and_symmetry"], "op_jc.conservation_and_symmetry")
    assert op_jc_param_units == {v_param: v_unit}

    assert "unpolarized and collinear polarized only" in op_bc_notes
    assert f"ASCII AVTRANS in {av_unit} vs NetCDF .TBT.nc in {nc_unit}" in op_bc_notes
    assert "unpolarized and collinear polarized only" in op_jc_notes
    assert f"{v_param} in {v_unit}s" in op_jc_notes
    assert f"ASCII AVTRANS in {av_unit} vs NetCDF .TBT.nc in {nc_unit}" in op_jc_notes

    # Field 7: Node & Edge descriptions individually (catches unequal-T edge mutation!).
    assert "single common electrode temperature T_L = T_R = T" in edge_jc_description
    assert "excluding thermoelectric T_L != T_R gradients" in edge_jc_description
    assert f'[{conventions["fermi_window_sign"]}]' in edge_jc_description
    assert not re.search(r"\[\s*f_R\s*\(E\)\s*-\s*f_L\s*\(E\)\s*\]", edge_jc_description)
    assert cons_expr in edge_jc_description
    _assert_no_opposed_subtraction(edge_jc_description, "edge_jc_description")
    assert "at equal electrode temperatures T_L = T_R = T" in node_jc_description
    assert f'[{conventions["fermi_window_sign"]}]' in node_jc_description
    assert cons_expr in node_jc_description

    # Field 8: Registry tag description & brief detail sections individually.
    assert cons_expr in registry_tag_desc
    assert "only when I_L and I_R are co-oriented" in registry_tag_desc
    assert f"{cons_floor_label} floor applied after spin normalization" in registry_tag_desc
    _assert_no_opposed_subtraction(registry_tag_desc, "registry_tag_desc")

    d0 = brief["detail"][0]["text"]
    d1 = brief["detail"][1]["text"]
    assert "contour.eq inside TS.ChemPot.<name>" in d0
    assert f"E, mu, and kT in {nc_unit} ({conventions['rydberg_ev']} {av_unit}/{nc_unit})" in d0
    assert "non-collinear and spin-orbit transport are unsupported in 5.4.2" in d1
    assert cons_expr in d1
    assert f"{cons_floor_label} floor after spin normalization" in d1
    assert tbt_t_all_str in d1
    assert "within 1e-3" not in d1
    _assert_no_opposed_subtraction(d1, "brief.detail[1]")
    _assert_no_unsupported_542_soc(json.dumps(brief), "brief")


def _validate_ngspice_pulse_fields(
    *,
    conventions: dict,
    code_api: str,
    notes: str,
) -> None:
    """Validate EVERY ngspice pulse-energy physics-bearing field independently."""
    assert set(conventions.keys()) == {
        "ngspice_release",
        "core_voltage_expr",
        "forward_probe",
        "forward_probe_current_sign",
        "reversed_probe",
        "reversed_probe_current_sign",
        "overshoot_excess_expr",
        "capacitive_energy_expr",
    }
    assert conventions["ngspice_release"] == "47"
    assert conventions["core_voltage_expr"] == "V(core, 0)"
    assert conventions["forward_probe"] == "Vsense drive core 0"
    assert conventions["forward_probe_current_sign"] == +1
    assert conventions["reversed_probe"] == "Vsense core drive 0"
    assert conventions["reversed_probe_current_sign"] == -1
    assert conventions["overshoot_excess_expr"] == "(|I_cell(t)| - I_comp) * |V_cell(t)|"
    assert conventions["capacitive_energy_expr"] == "Delta E_cap = 0.5 * C * (V(t1)^2 - V(t0)^2)"

    # Field 1: code_api["E_pulse"] independently.
    assert "for Vsense drive core 0 with core between core and 0, V_cell = V(core, 0) and I_cell = +i(vsense)" in code_api
    assert "for reversed Vsense core drive 0, I_cell = -i(vsense)" in code_api
    assert not re.search(r"Vsense drive core 0[^;\n]{0,120}-i\(vsense\)", code_api)
    assert not re.search(r"Vsense core drive 0[^;\n]{0,80}\+i\(vsense\)", code_api)
    assert "resistive core branch (I_cell = -i(vsense))" not in code_api

    # Field 2: notes independently (forward probe, reversed probe, capacitive, overshoot!).
    assert "V_cell(t) = V(core, 0)" in notes
    assert "'Vsense drive core 0' carries core-entering current I_cell(t) = +i(vsense)" in notes
    assert "V(core, 0) * i(vsense) >= 0" in notes
    # Pin reversed probe -> -i(vsense) independently (catches inverting ngspice.py:139!).
    assert "('Vsense core drive 0', first node on the core side) is core-entering current I_cell(t) = -i(vsense)" in notes
    assert not re.search(r"Vsense drive core 0[^.;\n]{0,120}-i\(vsense\)", notes)
    assert not re.search(r"Vsense core drive 0[^.;\n]{0,120}\+i\(vsense\)", notes)
    assert "Delta E_cap = 0.5 * C * (V(t1)^2 - V(t0)^2)" in notes
    # Pin overshoot subtraction (|I_cell(t)| - I_comp) * |V_cell(t)| (catches + I_comp at ngspice.py:151!).
    assert "E_excess = integral_{|I_cell(t)| > I_comp} (|I_cell(t)| - I_comp) * |V_cell(t)| dt" in notes
    assert "(|I_cell(t)| + I_comp)" not in notes
    assert "0 <= E_excess <= E_diss" in notes


def test_qe_representations_and_pwcond_per_node_credit():
    import omai.electronic_transport.representation.qe as qe_et_mod
    import omai.molecular.representation.qe as qe_mol_mod
    from omai.analog_device_metrology.representation.qe import QE_WORK_FUNCTION
    from omai.electronic_transport.representation.qe import (
        QE_BALLISTIC_CONDUCTANCE,
        QE_COMPUTE_BALLISTIC_CONDUCTANCE,
        QE_ELECTRONIC_DOS,
        QE_PWCOND_CONVENTIONS,
    )
    from omai.molecular.representation.qe import (
        QE_COMPUTE_REACTION_BARRIER,
        QE_EFIELD_CONVENTIONS,
        QE_REACTION_BARRIER,
    )

    codes = build_codes(DOMAINS)
    qe = codes["qe"]
    assert len(qe) == 18

    # ReactionBarrier[construction=neb_mep] via neb.x (P1-05).
    rb = qe["ReactionBarrier[construction=neb_mep]"]
    assert rb["unit"] == "ev"
    assert "neb.x" in rb["api"]
    _validate_qe_neb_fields(
        module_doc=qe_mol_mod.__doc__,
        conventions=QE_EFIELD_CONVENTIONS,
        notes=QE_REACTION_BARRIER.notes,
        electric_field_choice=QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
    )
    # Negative mutation tests on QE NEB spec:
    with pytest.raises(AssertionError):
        _validate_qe_neb_fields(
            module_doc=qe_mol_mod.__doc__,
            conventions=QE_EFIELD_CONVENTIONS,
            notes=QE_REACTION_BARRIER.notes.replace("esm_bc='bc2'", "esm_bc='bc2'/'bc3'"),
            electric_field_choice=QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
        )
    with pytest.raises(AssertionError):
        _validate_qe_neb_fields(
            module_doc=qe_mol_mod.__doc__,
            conventions=QE_EFIELD_CONVENTIONS,
            notes=QE_REACTION_BARRIER.notes.replace("OPPOSITE", "identical"),
            electric_field_choice=QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"],
        )
    with pytest.raises(AssertionError):
        _validate_qe_neb_fields(
            module_doc=qe_mol_mod.__doc__,
            conventions=QE_EFIELD_CONVENTIONS,
            notes=QE_REACTION_BARRIER.notes,
            electric_field_choice=QE_COMPUTE_REACTION_BARRIER.discretization_choices["electric_field"].replace(
                "bc2-only", "bc2/bc3"
            ),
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

    # BallisticConductance via pwcond.x + PER_NODE_CREDITS override (P1-01, P1-09a).
    bc = qe["BallisticConductance"]
    assert bc["unit"] == "siemens"
    assert "pwcond.x" in bc["api"]
    _validate_qe_pwcond_fields(
        module_doc=qe_et_mod.__doc__,
        conventions=QE_PWCOND_CONVENTIONS,
        code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
        notes=QE_BALLISTIC_CONDUCTANCE.notes,
        op_choices=QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
    )
    # Negative mutation tests killing ALL QE pwcond mutations:
    # (1) Change unpolarized direct factor to 2 in notes (qe.py:171).
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_fields(
            module_doc=qe_et_mod.__doc__,
            conventions=QE_PWCOND_CONVENTIONS,
            code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
            notes=QE_BALLISTIC_CONDUCTANCE.notes.replace(
                "consume T(x2 spins) or T_tot directly with factor 1",
                "consume T(x2 spins) or T_tot directly with factor 2",
            ),
            op_choices=QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
        )
    # (2) Recommend an extra factor of 2 for SOC in notes (qe.py:178) or docstring (qe.py:65).
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_fields(
            module_doc=qe_et_mod.__doc__,
            conventions=QE_PWCOND_CONVENTIONS,
            code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
            notes=QE_BALLISTIC_CONDUCTANCE.notes.replace("(NO extra factor of 2)", "(extra factor of 2)"),
            op_choices=QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
        )
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_fields(
            module_doc=qe_et_mod.__doc__.replace("(NO extra factor of 2)", "(extra factor of 2)"),
            conventions=QE_PWCOND_CONVENTIONS,
            code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
            notes=QE_BALLISTIC_CONDUCTANCE.notes,
            op_choices=QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
        )
    # (3) Change SOC operator discretization choice to 2x (qe.py:212).
    with pytest.raises(AssertionError):
        bad_choices = dict(QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices)
        bad_choices["verification_and_spin"] = bad_choices["verification_and_spin"].replace(
            "1x spinor T/T_tot for SOC", "2x spinor T/T_tot for SOC"
        )
        _validate_qe_pwcond_fields(
            module_doc=qe_et_mod.__doc__,
            conventions=QE_PWCOND_CONVENTIONS,
            code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
            notes=QE_BALLISTIC_CONDUCTANCE.notes,
            op_choices=bad_choices,
        )
    # (4) Replace API multiplier with 2 * T_tot.
    with pytest.raises(AssertionError):
        _validate_qe_pwcond_fields(
            module_doc=qe_et_mod.__doc__,
            conventions=QE_PWCOND_CONVENTIONS,
            code_api=QE_BALLISTIC_CONDUCTANCE.code_api["G_bal"].replace("1 * T_tot", "2 * T_tot"),
            notes=QE_BALLISTIC_CONDUCTANCE.notes,
            op_choices=QE_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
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
    import omai.electronic_transport.representation.transiesta as ts_mod
    from omai.electronic_transport.operator.edges import compute_junction_current
    from omai.electronic_transport.operator.nodes import JUNCTION_CURRENT
    from omai.electronic_transport.representation.transiesta import (
        CONDITIONS,
        TRANSIESTA_BALLISTIC_CONDUCTANCE,
        TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE,
        TRANSIESTA_COMPUTE_JUNCTION_CURRENT,
        TRANSIESTA_CONVENTIONS,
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

    # P1-04: V_{bias} parameter unit MUST be declared in volts (bound to TRANSIESTA_CONVENTIONS!).
    assert (
        TRANSIESTA_COMPUTE_JUNCTION_CURRENT.declared_parameter_unit(
            TRANSIESTA_CONVENTIONS["voltage_parameter"]
        )
        == TRANSIESTA_CONVENTIONS["voltage_unit"]
        == "volt"
    )

    brief = briefs.load("transiesta")
    assert brief is not None and briefs.validate(brief) == []

    base_kwargs = {
        "module_doc": ts_mod.__doc__,
        "conventions": TRANSIESTA_CONVENTIONS,
        "conditions": CONDITIONS,
        "bc_api": TRANSIESTA_BALLISTIC_CONDUCTANCE.code_api["G_bal"],
        "bc_notes": TRANSIESTA_BALLISTIC_CONDUCTANCE.notes,
        "jc_api": TRANSIESTA_JUNCTION_CURRENT.code_api["I_junc"],
        "jc_notes": TRANSIESTA_JUNCTION_CURRENT.notes,
        "op_bc_choices": TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE.discretization_choices,
        "op_bc_notes": TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE.notes,
        "op_jc_choices": TRANSIESTA_COMPUTE_JUNCTION_CURRENT.discretization_choices,
        "op_jc_notes": TRANSIESTA_COMPUTE_JUNCTION_CURRENT.notes,
        "op_jc_param_units": TRANSIESTA_COMPUTE_JUNCTION_CURRENT.parameter_units,
        "edge_jc_description": compute_junction_current.description,
        "node_jc_description": JUNCTION_CURRENT.description,
        "registry_tag_desc": QUANTITY_TAGS["junction_current"],
        "brief": brief,
    }
    _validate_transiesta_fields(**base_kwargs)

    # Negative mutation tests killing EVERY TranSIESTA / TBtrans single-field mutation
    # (covering all 13 Round 2/3 mutations PLUS all 8 Round 3 surviving mutations = 21+ total):
    mutations = [
        # (1) Remove factor of 2 in conductance API (transiesta.py:202).
        {"bc_api": base_kwargs["bc_api"].replace("2 * (e^2/h) * T_1", "(e^2/h) * T_1")},
        # (2) Remove factor of 2 in current API (transiesta.py:241).
        {"jc_api": base_kwargs["jc_api"].replace("2 * I_1 for nspin=1", "I_1 for nspin=1")},
        # (3) Remove factor of 2 in explicit stdout equation in jc_notes (transiesta.py:269).
        {"jc_notes": base_kwargs["jc_notes"].replace("I_junc = 2 * I_stdout(L -> R)", "I_junc = I_stdout(L -> R)")},
        # (4) Subtract raw opposed fluxes |I_{L->R} - I_{R->L}| in jc_notes body only (transiesta.py:290).
        {
            "jc_notes": base_kwargs["jc_notes"].replace(
                "|I_{L->R} + I_{R->L}|", "|I_{L->R} - I_{R->L}|", 1
            )
        },
        # (5) Reverse Fermi window [f_R(E) - f_L(E)].
        {"jc_notes": base_kwargs["jc_notes"].replace("[f_L(E) - f_R(E)]", "[f_R(E) - f_L(E)]")},
        # (6) Disable all-direction output TBT.T.All.
        {"jc_notes": base_kwargs["jc_notes"].replace("TBT.T.All true", "TBT.T.All false", 1)},
        # (7) Advertise SOC in operator discretization_choices (transiesta.py:327 / 308).
        {
            "op_jc_choices": {
                **base_kwargs["op_jc_choices"],
                "spin_support_and_normalization": "SIESTA 5.4.2 supports unpolarized, collinear, and spin-orbit transport",
            }
        },
        {
            "op_bc_choices": {
                **base_kwargs["op_bc_choices"],
                "spin_support_and_normalization": "non-collinear and spin-orbit transport are supported in 5.4.2",
            }
        },
        # (8) Substitute unequal temperatures in the edge description (edges.py:322).
        {
            "edge_jc_description": base_kwargs["edge_jc_description"].replace(
                "single common electrode temperature T_L = T_R = T",
                "distinct electrode temperatures T_L and T_R",
            )
        },
        # (9) Label NetCDF .TBT.nc energy grid as eV instead of Ry in current API or notes (transiesta.py:246).
        {
            "jc_api": base_kwargs["jc_api"].replace(
                "E, mu, kT in Ry with unit='Ry'", "E, mu, kT in eV"
            )
        },
        {
            "jc_notes": base_kwargs["jc_notes"].replace(
                "E, mu, and kT in Ry with unit='Ry'", "E, mu, and kT in eV", 1
            )
        },
        # (10) Omit conservation denominator in brief detail (briefs/transiesta.json:105).
        {
            "brief": {
                **brief,
                "detail": [
                    brief["detail"][0],
                    {
                        **brief["detail"][1],
                        "text": brief["detail"][1]["text"].replace(
                            "|I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3",
                            "|I_{L->R} + I_{R->L}| within 1e-3",
                        ),
                    },
                ],
            }
        },
        # --- All 8 additional Round 3 surviving single-field mutations ---
        # (R3-1) transiesta.py:308: T_up + T_dn -> T_up - T_dn in compute_ballistic_conductance.
        {
            "op_bc_choices": {
                **base_kwargs["op_bc_choices"],
                "spin_support_and_normalization": base_kwargs["op_bc_choices"][
                    "spin_support_and_normalization"
                ].replace("T_up + T_dn", "T_up - T_dn"),
            }
        },
        # (R3-2) transiesta.py:327: I_up + I_dn -> I_up - I_dn in compute_junction_current.
        {
            "op_jc_choices": {
                **base_kwargs["op_jc_choices"],
                "spin_support_and_normalization": base_kwargs["op_jc_choices"][
                    "spin_support_and_normalization"
                ].replace("I_up + I_dn", "I_up - I_dn"),
            }
        },
        # (R3-3) transiesta.py:325: "weight k once" -> "weight k twice" in units_and_storage.
        {
            "op_jc_choices": {
                **base_kwargs["op_jc_choices"],
                "units_and_storage": base_kwargs["op_jc_choices"]["units_and_storage"].replace(
                    "weight k once", "weight k twice"
                ),
            }
        },
        # (R3-4) transiesta.py:58: module docstring NetCDF unit="Ry" -> unit="eV".
        {
            "module_doc": base_kwargs["module_doc"].replace('unit="Ry"', 'unit="eV"'),
        },
        # (R3-5) transiesta.py:151: TRANSIESTA_CONVENTIONS voltage_unit "volt" -> "millivolt".
        {
            "conventions": {**TRANSIESTA_CONVENTIONS, "voltage_unit": "millivolt"},
        },
        # (R3-6) transiesta.py:153: TRANSIESTA_CONVENTIONS conservation_rel_tol 1e-3 -> 0.1.
        {
            "conventions": {**TRANSIESTA_CONVENTIONS, "conservation_rel_tol": 0.1},
        },
        # (R3-7) transiesta.py:154: TRANSIESTA_CONVENTIONS conservation_floor_ampere 1e-12 -> 1e-6 (1 uA).
        {
            "conventions": {**TRANSIESTA_CONVENTIONS, "conservation_floor_ampere": 1e-6},
        },
        # (R3-8) transiesta.py:156: TRANSIESTA_CONVENTIONS require_tbt_t_all True -> False.
        {
            "conventions": {**TRANSIESTA_CONVENTIONS, "require_tbt_t_all": False},
        },
        # Bonus guards: "match identically" precision overclaim & double k-weighting in bc operator.
        {
            "jc_notes": base_kwargs["jc_notes"].replace(
                "full-precision NetCDF and AVTRANS integrations agree tightly and match printed "
                "stdout within TBtrans g12.6 output precision plus a small absolute allowance near zero",
                "NetCDF, AVTRANS, and stdout currents match identically",
            )
        },
        {
            "op_bc_choices": {
                **base_kwargs["op_bc_choices"],
                "contours_and_kmesh": base_kwargs["op_bc_choices"]["contours_and_kmesh"].replace(
                    "once by wkpt", "twice by wkpt"
                ),
            }
        },
        {
            "op_jc_notes": base_kwargs["op_jc_notes"].replace("NetCDF .TBT.nc in Ry", "NetCDF .TBT.nc in eV"),
        },
    ]
    for patch in mutations:
        with pytest.raises(AssertionError):
            _validate_transiesta_fields(**{**base_kwargs, **patch})

    credit = CODE_CREDITS["transiesta"]
    assert credit["name"] == "TranSIESTA"
    assert credit["doi"] == "10.1016/j.cpc.2016.09.022"
    assert credit["license"] == "GPL-3.0-only"
    assert "Papior" in credit["citation"] and "Brandbyge" in credit["citation"]
    assert "e486d12067b96ff688179f0496d0ec21b6fae0ab" in credit["license_source"]
    assert "5.4.2" in credit["license_source"] and "COPYING" in credit["license_source"]
    assert "metadata" in credit["license_source"] and "GPL-3.0-only" in credit["license_source"]

    # Social-card license value stays compact so it never overlaps its label (P1-10).
    assert len(brief["facts"][0]["value"]) <= 6

    # Published index/codes/transiesta.json carries the updated NetCDF Ry vs AVTRANS eV APIs.
    idx_ts = json.loads((_REPO / "index" / "codes" / "transiesta.json").read_text(encoding="utf-8"))
    by_node = {r["node"]: r for r in idx_ts["covers"]}
    assert "unit='Ry'" in by_node["JunctionCurrent"]["api"]
    assert "13.605693122994 eV/Ry" in by_node["JunctionCurrent"]["api"]
    assert "E/mu/kT in Ry" in by_node["BallisticConductance"]["api"]

    page = (_REPO / "docs" / "codes" / "transiesta" / "index.html").read_text(encoding="utf-8")
    assert "10.1016/j.cpc.2016.09.022" in page
    assert "GPL-3.0-only" in page
    assert "BallisticConductance" in page and "JunctionCurrent" in page
    assert "13.605693122994 eV/Ry" in page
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
        NGSPICE_PULSE_CONVENTIONS,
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
    _validate_ngspice_pulse_fields(
        conventions=NGSPICE_PULSE_CONVENTIONS,
        code_api=NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
        notes=NGSPICE_PROGRAMMING_PULSE_ENERGY.notes,
    )

    # Negative mutation tests killing ALL ngspice pulse mutations:
    # (1) Invert forward probe in notes (Vsense drive core 0 -> -i(vsense)).
    with pytest.raises(AssertionError):
        _validate_ngspice_pulse_fields(
            conventions=NGSPICE_PULSE_CONVENTIONS,
            code_api=NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
            notes=NGSPICE_PROGRAMMING_PULSE_ENERGY.notes.replace(
                "I_cell(t) = +i(vsense)", "I_cell(t) = -i(vsense)"
            ),
        )
    # (2) Invert reversed probe in notes (Vsense core drive 0 -> +i(vsense), ngspice.py:139).
    with pytest.raises(AssertionError):
        _validate_ngspice_pulse_fields(
            conventions=NGSPICE_PULSE_CONVENTIONS,
            code_api=NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
            notes=NGSPICE_PROGRAMMING_PULSE_ENERGY.notes.replace(
                "I_cell(t) = -i(vsense)", "I_cell(t) = +i(vsense)"
            ),
        )
    # (3) Replace overshoot subtraction with addition (ngspice.py:151).
    with pytest.raises(AssertionError):
        _validate_ngspice_pulse_fields(
            conventions=NGSPICE_PULSE_CONVENTIONS,
            code_api=NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"],
            notes=NGSPICE_PROGRAMMING_PULSE_ENERGY.notes.replace(
                "(|I_cell(t)| - I_comp)", "(|I_cell(t)| + I_comp)"
            ),
        )
    # (4) Invert reversed probe in code_api independently.
    with pytest.raises(AssertionError):
        _validate_ngspice_pulse_fields(
            conventions=NGSPICE_PULSE_CONVENTIONS,
            code_api=NGSPICE_PROGRAMMING_PULSE_ENERGY.code_api["E_pulse"].replace(
                "I_cell = -i(vsense)", "I_cell = +i(vsense)"
            ),
            notes=NGSPICE_PROGRAMMING_PULSE_ENERGY.notes,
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
        if t_k.ndim != 1:
            raise ValueError("per_spin_unpolarized requires 1-D transmission per k")
        tr_t = 2.0 * t_k
    elif spin_mode == "already_spin_summed":
        if t_k.ndim != 1:
            raise ValueError("already_spin_summed requires 1-D transmission per k")
        tr_t = t_k
    elif spin_mode == "collinear":
        if t_k.ndim != 2 or t_k.shape[1] != 2:
            raise ValueError("collinear mode requires shape (n_k, 2)")
        tr_t = t_k.sum(axis=1)
    else:
        raise ValueError(f"unknown spin_mode {spin_mode!r}")
    return float(_G0_QUANTUM * np.dot(w, tr_t))


def _parse_qe_pwcond_stdout(stdout_text: str) -> dict:
    """Parse native QE 7.5 pwcond.x stdout (AlwireAl.cond.out / pt.cond_t.out)."""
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


def _parse_qe_tran_file(tran_file_text: str) -> list[tuple[float, float]]:
    """Parse QE 7.5 pwcond.x tran_file (two-column E-Ef[eV], T_tot table)."""
    rows: list[tuple[float, float]] = []
    for line in tran_file_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        rows.append((float(parts[0]), float(parts[1])))
    return rows


def _qe_pwcond_conductance_from_native(parsed: dict, *, nspin: int, noncolin: bool = False) -> float:
    """Convert native QE 7.5 pwcond.x T_tot / T_k directly to canonical G_bal [S]."""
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
    r_klitzing = _H_PLANCK / (_E_CHARGE ** 2)
    assert math.isclose(1.0 / _G0_QUANTUM, r_klitzing, rel_tol=1e-14)
    assert math.isclose(1.0 / (2.0 * _G0_QUANTUM), 12906.403729652257, rel_tol=1e-13)

    # Separate real QE 7.5 Al wire stdout (AlwireAl.cond.out has NO literal T_tot line)
    # and separate tran_file (trans.alwire) reference table!
    qe_alwire_stdout = """
     Nchannels of the left tip =            4
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
       Total T_j, R_j =    1.00000  0.00000
    E-Ef(ev), T(x2 spins) =    2.9500000   8.0000000
    """
    qe_alwire_tran_file = """
    # E-Ef(eV)   T_tot
      2.95000    0.80000E+01
    """
    al = _parse_qe_pwcond_stdout(qe_alwire_stdout)
    tran_rows = _parse_qe_tran_file(qe_alwire_tran_file)
    assert al["nchannels"] == 4
    assert al["t_tot"] is None  # Shipped AlwireAl.cond.out has no T_tot line.
    assert math.isclose(al["raw_band_sum"], 4.0, rel_tol=1e-12)
    assert al["has_x2_spins_label"] is True
    assert math.isclose(al["tk_printed"], 8.0, rel_tol=1e-12)
    assert len(tran_rows) == 1 and math.isclose(tran_rows[0][1], 8.0, rel_tol=1e-12)
    assert abs(al["tk_printed"] - 2.0 * al["nchannels"]) < 1e-3
    assert abs(al["raw_band_sum"] - al["nchannels"]) < 1e-3

    # Native stdout T(x2 spins), tran_file T_tot, and 2 * raw single-spin sum all match 8 * G_0.
    g_al_stdout = _qe_pwcond_conductance_from_native(al, nspin=1)
    g_al_tran_file = _ballistic_conductance_siemens(
        np.array([1.0]), np.array([tran_rows[0][1]]), "already_spin_summed"
    )
    g_al_raw = _ballistic_conductance_siemens(
        np.array([1.0]), np.array([al["raw_band_sum"]]), "per_spin_unpolarized"
    )
    assert math.isclose(g_al_stdout, 8.0 * _G0_QUANTUM, rel_tol=1e-14)
    assert math.isclose(g_al_tran_file, g_al_stdout, rel_tol=1e-14)
    assert math.isclose(g_al_raw, g_al_stdout, rel_tol=1e-14)
    # Mutant check: doubling QE's already-doubled T(x2 spins) gives 16 * G_0 and fails bulk gate!
    assert abs(2.0 * al["tk_printed"] - 2.0 * al["nchannels"]) > 1.0

    # Native QE 7.5 Pt wire noncollinear SOC excerpt (pt.cond_t.out:331-438):
    qe_pt_soc = """
     Nchannels of the left tip =            8
              E-Ef(ev), T =    0.0000000   7.9999966
    """
    pt = _parse_qe_pwcond_stdout(qe_pt_soc)
    assert pt["nchannels"] == 8
    assert pt["has_x2_spins_label"] is False
    assert abs(pt["tk_printed"] - pt["nchannels"]) < 1e-3
    g_pt = _qe_pwcond_conductance_from_native(pt, nspin=1, noncolin=True)
    assert math.isclose(g_pt, 7.9999966 * _G0_QUANTUM, rel_tol=1e-12)

    # Collinear nspin=2 & general spin-mixing complex trace.
    w = np.array([0.25, 0.75])
    g_col = _ballistic_conductance_siemens(w, np.array([[0.3, 0.7], [0.75, 0.75]]), "collinear")
    g_spinmix = _ballistic_conductance_siemens(w, np.array([1.0, 1.5]), "already_spin_summed")
    assert math.isclose(g_col, g_spinmix, rel_tol=1e-14)
    assert math.isclose(g_spinmix * 1e6, 53.26813064281259, rel_tol=1e-10)

    # Trace validation rejects invalid weights/transmissions.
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


def _check_current_conservation_opposed(
    i_l_to_r: float,
    i_r_to_l: float,
    tol: float | None = None,
    floor_ampere: float | None = None,
    conventions: dict | None = None,
) -> bool:
    """Check steady-state conservation for independently evaluated opposed directed fluxes
    after spin normalization (bound directly to TRANSIESTA_CONVENTIONS)."""
    from omai.electronic_transport.representation.transiesta import TRANSIESTA_CONVENTIONS

    conv = TRANSIESTA_CONVENTIONS if conventions is None else conventions
    assert conv["conservation_opposed_flux_op"] == "add"
    eff_tol = float(conv["conservation_rel_tol"] if tol is None else tol)
    eff_floor = float(conv["conservation_floor_ampere"] if floor_ampere is None else floor_ampere)
    denom = max(abs(i_l_to_r), abs(i_r_to_l), eff_floor)
    return abs(i_l_to_r + i_r_to_l) / denom < eff_tol


def _parse_tbtrans_stdout_currents(stdout_text: str) -> dict[tuple[str, str], list[tuple[float, float]]]:
    """Parse native SIESTA/TBtrans 5.4.2 directed per-spin stdout current lines
    (handling both '0.140503E-08' and Fortran g12.6 negative '-.140503E-08'),
    preserving per-pair spin multiplicity (never overwriting UP with DN!)."""
    pat = re.compile(
        r"(\S+)\s*->\s*(\S+),\s*V \[V\] / I \[A\]:\s*([0-9.Ee+-]+)\s*V\s*/\s*([0-9.Ee+-]+)\s*A"
    )
    out: dict[tuple[str, str], list[tuple[float, float]]] = {}
    for el1, el2, v_str, i_str in pat.findall(stdout_text):
        out.setdefault((el1, el2), []).append((float(v_str), float(i_str)))
    return out


def _energy_unit_to_ev(unit: str | None, conventions: dict | None = None) -> float:
    """Validate an explicit energy unit attribute against TRANSIESTA_CONVENTIONS."""
    from omai.electronic_transport.representation.transiesta import TRANSIESTA_CONVENTIONS

    conv = TRANSIESTA_CONVENTIONS if conventions is None else conventions
    if unit == conv["netcdf_energy_unit"] and unit == "Ry":
        return float(conv["rydberg_ev"])
    if unit == conv["avtrans_energy_unit"] and unit == "eV":
        return 1.0
    raise ValueError(f"missing or unsupported energy unit attribute: {unit!r}")


def _tbtrans_netcdf_channel_current_ampere(
    nc_payload: dict,
    *,
    require_isothermal: bool = True,
) -> float:
    """Integrate one per-spin TBtrans 5.4.2 NetCDF (.TBT[_UP|_DN].nc) channel.

    Validates explicit unit attributes on E, mu_L, mu_R, kT_L, kT_R (all 'Ry' in
    SIESTA 5.4.2 m_tbt_save.F90), converts ALL energies and quadrature widths dE
    consistently to eV, weights k-resolved T(k, E) by wkpt ONCE, and integrates
    with (e^2 / h) dE_eV.
    """
    e_scale = _energy_unit_to_ev(nc_payload.get("E_unit"))
    mu_l_scale = _energy_unit_to_ev(nc_payload.get("mu_L_unit"))
    mu_r_scale = _energy_unit_to_ev(nc_payload.get("mu_R_unit"))
    kt_l_scale = _energy_unit_to_ev(nc_payload.get("kT_L_unit"))
    kt_r_scale = _energy_unit_to_ev(nc_payload.get("kT_R_unit"))

    e_ev = np.asarray(nc_payload["E"], dtype=float) * e_scale
    dE_ev = np.asarray(nc_payload["dE"], dtype=float) * e_scale
    mu_l_ev = float(nc_payload["mu_L"]) * mu_l_scale
    mu_r_ev = float(nc_payload["mu_R"]) * mu_r_scale
    kt_l_ev = float(nc_payload["kT_L"]) * kt_l_scale
    kt_r_ev = float(nc_payload["kT_R"]) * kt_r_scale

    if kt_l_ev <= 0.0 or kt_r_ev <= 0.0:
        raise ValueError("electrode thermal energies kT must be strictly positive")
    if require_isothermal and not math.isclose(kt_l_ev, kt_r_ev, rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError(f"non-isothermal electrode temperatures detected: kT_L={kt_l_ev}, kT_R={kt_r_ev} eV")

    wkpt = np.asarray(nc_payload["wkpt"], dtype=float)
    t_k_e = np.asarray(nc_payload["T_k_E"], dtype=float)
    if wkpt.ndim != 1 or wkpt.size == 0 or np.any(wkpt < 0.0) or not np.isclose(wkpt.sum(), 1.0, atol=1e-12):
        raise ValueError("wkpt must be non-negative and sum to 1.0")
    if t_k_e.ndim != 2 or t_k_e.shape != (wkpt.size, e_ev.size) or np.any(t_k_e < 0.0):
        raise ValueError("T_k_E must be non-negative with shape (nkpt, nE)")
    if dE_ev.shape != e_ev.shape or np.any(dE_ev <= 0.0):
        raise ValueError("quadrature widths dE must be positive with shape (nE,)")

    t_avg_e = np.tensordot(wkpt, t_k_e, axes=(0, 0))
    f_l = 1.0 / (np.exp(np.clip((e_ev - mu_l_ev) / kt_l_ev, -500.0, 500.0)) + 1.0)
    f_r = 1.0 / (np.exp(np.clip((e_ev - mu_r_ev) / kt_r_ev, -500.0, 500.0)) + 1.0)
    return float(_G0_QUANTUM * np.sum(t_avg_e * (f_l - f_r) * dE_ev))


def _tbtrans_avtrans_channel_current_ampere(
    avtrans_payload: dict,
    *,
    require_isothermal: bool = True,
) -> float:
    """Integrate one per-spin TBtrans 5.4.2 ASCII AVTRANS (.AVTRANS_<El1>-<El2>)
    channel (E in eV, transmission already k_||-averaged)."""
    from omai.electronic_transport.representation.transiesta import TRANSIESTA_CONVENTIONS

    assert avtrans_payload.get("E_unit") == TRANSIESTA_CONVENTIONS["avtrans_energy_unit"] == "eV"
    e_scale = _energy_unit_to_ev(avtrans_payload.get("E_unit"))
    e_ev = np.asarray(avtrans_payload["E"], dtype=float) * e_scale
    dE_ev = np.asarray(avtrans_payload["dE"], dtype=float) * e_scale
    t_avg_e = np.asarray(avtrans_payload["T_avg_E"], dtype=float)
    mu_l_ev = float(avtrans_payload["mu_L"]) * _energy_unit_to_ev(avtrans_payload.get("mu_L_unit"))
    mu_r_ev = float(avtrans_payload["mu_R"]) * _energy_unit_to_ev(avtrans_payload.get("mu_R_unit"))
    kt_l_ev = float(avtrans_payload["kT_L"]) * _energy_unit_to_ev(avtrans_payload.get("kT_L_unit"))
    kt_r_ev = float(avtrans_payload["kT_R"]) * _energy_unit_to_ev(avtrans_payload.get("kT_R_unit"))
    if require_isothermal and not math.isclose(kt_l_ev, kt_r_ev, rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError("non-isothermal electrode temperatures detected")
    f_l = 1.0 / (np.exp(np.clip((e_ev - mu_l_ev) / kt_l_ev, -500.0, 500.0)) + 1.0)
    f_r = 1.0 / (np.exp(np.clip((e_ev - mu_r_ev) / kt_r_ev, -500.0, 500.0)) + 1.0)
    return float(_G0_QUANTUM * np.sum(t_avg_e * (f_l - f_r) * dE_ev))


def _transiesta_542_total_current(
    per_spin_currents_l_to_r: list[float],
    spin_mode: str,
    conventions: dict | None = None,
) -> float:
    """Apply SIESTA/TBtrans 5.4.2 spin capability and normalization rules
    (bound directly to TRANSIESTA_CONVENTIONS)."""
    from omai.electronic_transport.representation.transiesta import TRANSIESTA_CONVENTIONS

    conv = TRANSIESTA_CONVENTIONS if conventions is None else conventions
    if spin_mode == "non-polarized":
        assert spin_mode in conv["supported_spin_modes"]
        if len(per_spin_currents_l_to_r) != 1:
            raise ValueError("non-polarized expects 1 per-spin TBtrans current")
        return float(conv["spin_factor_nspin1"]) * per_spin_currents_l_to_r[0]
    if spin_mode == "polarized":
        assert spin_mode in conv["supported_spin_modes"]
        if len(per_spin_currents_l_to_r) != 2:
            raise ValueError("collinear polarized expects 2 spin currents (_UP, _DN)")
        fac = float(conv["spin_factor_nspin2_per_channel"])
        return fac * per_spin_currents_l_to_r[0] + fac * per_spin_currents_l_to_r[1]
    if spin_mode in conv["unsupported_spin_modes"]:
        raise NotImplementedError(
            f"TranSIESTA/TBtrans {conv['siesta_release']} does not support "
            "non-collinear or spin-orbit transport"
        )
    raise ValueError(f"unknown spin_mode {spin_mode!r}")


def _tbtrans_stdout_agrees_with_full_precision(
    i_full_ampere: float,
    i_stdout_ampere: float,
    *,
    rel_tol: float = 1e-5,
    abs_tol: float = 1e-15,
) -> bool:
    """Compare full-precision NetCDF/AVTRANS current against TBtrans Fortran g12.6
    6-significant-digit printed stdout (with a small absolute allowance near zero)."""
    return math.isclose(i_full_ampere, i_stdout_ampere, rel_tol=rel_tol, abs_tol=abs_tol)


# Independently recorded native SIESTA 5.4.2 / TBtrans 5.4.2 outputs on the public
# Tests/16.TranSiesta/ts_chain.fdf 1D carbon chain (300 K, 25 midpoint energies over
# [-0.25, +0.25] eV, uniform quadrature width dE = 0.02 eV, Gamma k-point wkpt=[1.0],
# TBT.T.All true, zero synthetic rescaling).
_TS_CHAIN_E_RY = np.array([
    -0.0176396746443148, -0.0161697017572885, -0.0146997288702623,
    -0.0132297559832361, -0.0117597830962099, -0.0102898102091836,
    -0.0088198373221574, -0.0073498644351312, -0.0058798915481049,
    -0.0044099186610787, -0.0029399457740525, -0.0014699728870262,
    0.0, 0.0014699728870262, 0.0029399457740525,
    0.0044099186610787, 0.0058798915481049, 0.0073498644351312,
    0.0088198373221574, 0.0102898102091836, 0.0117597830962099,
    0.0132297559832361, 0.0146997288702623, 0.0161697017572885,
    0.0176396746443148,
])
_TS_CHAIN_E_EV = np.array([
    -0.24, -0.22, -0.20, -0.18, -0.16, -0.14, -0.12, -0.10, -0.08,
    -0.06, -0.04, -0.02, 0.00, 0.02, 0.04, 0.06, 0.08, 0.10,
    0.12, 0.14, 0.16, 0.18, 0.20, 0.22, 0.24,
])
_TS_CHAIN_DE_EV = np.full(25, 0.02)
_TS_CHAIN_DE_RY = _TS_CHAIN_DE_EV / _RYDBERG_EV
_TS_CHAIN_MU_POS_RY = 0.00734986443513116   # +0.1 eV in Ry (from ts_chain.TBT.nc)
_TS_CHAIN_KT_300_RY = 0.00190008693807341   # 300 K in Ry (from ts_chain.TBT.nc)

# Native unpolarized +0.1 V (ts_chain.TBT.nc float low.T vs ts_chain.TBT.AVTRANS_high-low).
_TS_UNPOL_POS_T_NC = np.array([[
    0.0003380677, 0.0003398877, 0.0003416899, 0.0003434745, 0.0003452416,
    0.0003469915, 0.0003487247, 0.0003504427, 0.0003521488, 0.0003538555,
    0.0003556394, 0.0003612880, 0.0003591948, 0.0003604064, 0.0003619450,
    0.0003635015, 0.0003650497, 0.0003665841, 0.0003681031, 0.0003696060,
    0.0003710927, 0.0003725631, 0.0003740173, 0.0003754553, 0.0003768773,
]])
_TS_UNPOL_POS_T_AV = np.array([
    0.00033806774, 0.00033988769, 0.00034168991, 0.00034347450, 0.00034524157,
    0.00034699147, 0.00034872474, 0.00035044269, 0.00035214881, 0.00035385546,
    0.00035563944, 0.00036128797, 0.00035919479, 0.00036040641, 0.00036194496,
    0.00036350146, 0.00036504969, 0.00036658414, 0.00036810309, 0.00036960602,
    0.00037109267, 0.00037256308, 0.00037401725, 0.00037545530, 0.00037687735,
])

# Native unpolarized 0.0 V (ts_chain.TBT.nc float low.T vs ts_chain.TBT.AVTRANS_high-low).
_TS_UNPOL_ZERO_T_NC = np.array([[
    0.0003395109, 0.0003412862, 0.0003430441, 0.0003447844, 0.0003465076,
    0.0003482141, 0.0003499050, 0.0003515827, 0.0003532556, 0.0003549647,
    0.0003573725, 0.0003594534, 0.0003597576, 0.0003612387, 0.0003627643,
    0.0003642859, 0.0003657950, 0.0003672891, 0.0003687677, 0.0003702302,
    0.0003716768, 0.0003731074, 0.0003745221, 0.0003759210, 0.0003773042,
]])
_TS_UNPOL_ZERO_T_AV = np.array([
    0.00033951085, 0.00034128624, 0.00034304406, 0.00034478444, 0.00034650762,
    0.00034821412, 0.00034990496, 0.00035158271, 0.00035325560, 0.00035496469,
    0.00035737248, 0.00035945341, 0.00035975757, 0.00036123866, 0.00036276426,
    0.00036428586, 0.00036579496, 0.00036728915, 0.00036876768, 0.00037023023,
    0.00037167681, 0.00037310738, 0.00037452206, 0.00037592096, 0.00037730424,
])

# Native collinear polarized +0.1 V (strictly unequal UP and DN spin channels!).
_TS_POL_POS_UP_T_NC = np.array([[
    0.0004262097, 0.0004278547, 0.0004294771, 0.0004310773, 0.0004326552,
    0.0004342110, 0.0004357450, 0.0004372572, 0.0004387478, 0.0004402169,
    0.0004416649, 0.0004430917, 0.0004444977, 0.0004458830, 0.0004472478,
    0.0004485924, 0.0004499168, 0.0004512213, 0.0004525061, 0.0004537715,
    0.0004550176, 0.0004562446, 0.0004574528, 0.0004586424, 0.0004598136,
]])
_TS_POL_POS_UP_T_AV = np.array([
    0.00042620968, 0.00042785465, 0.00042947714, 0.00043107729, 0.00043265519,
    0.00043421105, 0.00043574499, 0.00043725717, 0.00043874775, 0.00044021694,
    0.00044166486, 0.00044309173, 0.00044449774, 0.00044588302, 0.00044724785,
    0.00044859236, 0.00044991676, 0.00045122128, 0.00045250612, 0.00045377147,
    0.00045501755, 0.00045624460, 0.00045745278, 0.00045864237, 0.00045981360,
])
_TS_POL_POS_DN_T_NC = np.array([[
    0.0003185265, 0.0003203299, 0.0003221209, 0.0003238994, 0.0003256654,
    0.0003274190, 0.0003291603, 0.0003308896, 0.0003326072, 0.0003343140,
    0.0003360123, 0.0003377083, 0.0003394310, 0.0003414970, 0.0003475514,
    0.0003444239, 0.0003459158, 0.0003474915, 0.0003490725, 0.0003506470,
    0.0003522118, 0.0003537657, 0.0003553085, 0.0003568400, 0.0003583601,
]])
_TS_POL_POS_DN_T_AV = np.array([
    0.00031852652, 0.00032032994, 0.00032212090, 0.00032389938, 0.00032566540,
    0.00032741902, 0.00032916034, 0.00033088960, 0.00033260722, 0.00033431404,
    0.00033601225, 0.00033770828, 0.00033943099, 0.00034149704, 0.00034755139,
    0.00034442393, 0.00034591576, 0.00034749147, 0.00034907254, 0.00035064699,
    0.00035221176, 0.00035376573, 0.00035530853, 0.00035684000, 0.00035836009,
])

# Native collinear polarized -0.1 V (negative-bias Fortran g12.6 output!).
_TS_POL_NEG_UP_T_NC = np.array([[
    0.0004193710, 0.0004209531, 0.0004225138, 0.0004240532, 0.0004255716,
    0.0004270690, 0.0004285457, 0.0004300017, 0.0004314373, 0.0004328527,
    0.0004342480, 0.0004356234, 0.0004369791, 0.0004383152, 0.0004396321,
    0.0004409299, 0.0004422088, 0.0004434689, 0.0004447106, 0.0004459340,
    0.0004471393, 0.0004483268, 0.0004494966, 0.0004506491, 0.0004517843,
]])
_TS_POL_NEG_UP_T_AV = np.array([
    0.00041937098, 0.00042095306, 0.00042251378, 0.00042405323, 0.00042557160,
    0.00042706903, 0.00042854570, 0.00043000173, 0.00043143734, 0.00043285268,
    0.00043424798, 0.00043562337, 0.00043697905, 0.00043831524, 0.00043963213,
    0.00044092990, 0.00044220875, 0.00044346892, 0.00044471057, 0.00044593398,
    0.00044713932, 0.00044832678, 0.00044949664, 0.00045064907, 0.00045178432,
])
_TS_POL_NEG_DN_T_NC = np.array([[
    0.0003230397, 0.0003247561, 0.0003264596, 0.0003281502, 0.0003298280,
    0.0003314932, 0.0003331462, 0.0003347874, 0.0003364182, 0.0003380416,
    0.0003396685, 0.0003413580, 0.0003445928, 0.0003451460, 0.0003459895,
    0.0003474578, 0.0003489631, 0.0003504676, 0.0003519641, 0.0003534504,
    0.0003549257, 0.0003563897, 0.0003578424, 0.0003592837, 0.0003607138,
]])
_TS_POL_NEG_DN_T_AV = np.array([
    0.00032303971, 0.00032475611, 0.00032645959, 0.00032815017, 0.00032982801,
    0.00033149324, 0.00033314616, 0.00033478742, 0.00033641816, 0.00033804163,
    0.00033966848, 0.00034135795, 0.00034459276, 0.00034514599, 0.00034598951,
    0.00034745780, 0.00034896308, 0.00035046763, 0.00035196412, 0.00035345036,
    0.00035492567, 0.00035638968, 0.00035784236, 0.00035928373, 0.00036071381,
])


def _make_native_ts_chain_channel(mu_high_ev: float, t_nc: np.ndarray, t_av: np.ndarray):
    mu_high_ry = mu_high_ev / _RYDBERG_EV
    kt_ev = _TS_CHAIN_KT_300_RY * _RYDBERG_EV
    nc_hl = {
        "E": _TS_CHAIN_E_RY, "dE": _TS_CHAIN_DE_RY, "E_unit": "Ry",
        "mu_L": mu_high_ry, "mu_L_unit": "Ry",
        "mu_R": 0.0, "mu_R_unit": "Ry",
        "kT_L": _TS_CHAIN_KT_300_RY, "kT_L_unit": "Ry",
        "kT_R": _TS_CHAIN_KT_300_RY, "kT_R_unit": "Ry",
        "wkpt": np.array([1.0]), "T_k_E": t_nc,
    }
    nc_lh = {**nc_hl, "mu_L": 0.0, "mu_R": mu_high_ry}
    av_hl = {
        "E": _TS_CHAIN_E_EV, "dE": _TS_CHAIN_DE_EV, "E_unit": "eV",
        "mu_L": mu_high_ev, "mu_L_unit": "eV",
        "mu_R": 0.0, "mu_R_unit": "eV",
        "kT_L": kt_ev, "kT_L_unit": "eV",
        "kT_R": kt_ev, "kT_R_unit": "eV",
        "T_avg_E": t_av,
    }
    return nc_hl, nc_lh, av_hl


def test_tbtrans_542_native_netcdf_ry_vs_avtrans_ev_vs_stdout_and_spin_preservation():
    """Verify P1-03 + P1-09a on independently recorded native SIESTA 5.4.2 /
    TBtrans 5.4.2 channel data (Rydberg NetCDF, eV ASCII AVTRANS, and realistic
    Fortran g12.6 6-significant-digit stdout) across unpolarized (+0.1 V, 0 V)
    and unequal-channel collinear polarized (+0.1 V, -0.1 V) runs."""
    from omai.electronic_transport.representation.transiesta import TRANSIESTA_CONVENTIONS

    # Exact native NetCDF Rydberg metadata values from SIESTA 5.4.2 m_tbt_save.F90.
    assert math.isclose(_TS_CHAIN_MU_POS_RY, 0.1 / _RYDBERG_EV, rel_tol=1e-12)
    assert math.isclose(_TS_CHAIN_KT_300_RY, (_KB_EV_PER_K * 300.0) / _RYDBERG_EV, rel_tol=1e-5)

    # --- Case A: Native unpolarized (nspin=1, +0.1 V) with genuine g12.6 stdout ---
    nc_u_hl, nc_u_lh, av_u_hl = _make_native_ts_chain_channel(+0.1, _TS_UNPOL_POS_T_NC, _TS_UNPOL_POS_T_AV)
    tbt_stdout_unpol = """
    high -> low, V [V] / I [A]: 0.100000     V / 0.140503E-08 A
    low -> high, V [V] / I [A]: -.100000     V / -.140503E-08 A
    """
    parsed_u = _parse_tbtrans_stdout_currents(tbt_stdout_unpol)
    assert len(parsed_u[("high", "low")]) == 1
    assert len(parsed_u[("low", "high")]) == 1
    v_hl, i_u_stdout_hl = parsed_u[("high", "low")][0]
    v_lh, i_u_stdout_lh = parsed_u[("low", "high")][0]
    assert math.isclose(v_hl, +0.1, rel_tol=1e-12) and math.isclose(v_lh, -0.1, rel_tol=1e-12)

    i_u_nc = _transiesta_542_total_current([_tbtrans_netcdf_channel_current_ampere(nc_u_hl)], "non-polarized")
    i_u_av = _transiesta_542_total_current([_tbtrans_avtrans_channel_current_ampere(av_u_hl)], "non-polarized")
    i_u_std = _transiesta_542_total_current([i_u_stdout_hl], "non-polarized")
    i_u_nc_rev = _transiesta_542_total_current([_tbtrans_netcdf_channel_current_ampere(nc_u_lh)], "non-polarized")
    # Tight comparison between full-precision NetCDF (float32 T) and AVTRANS (< 1e-6).
    assert math.isclose(i_u_nc, i_u_av, rel_tol=1e-6)
    assert math.isclose(i_u_nc * 1e9, 2.81006904, rel_tol=1e-6)
    # Realistic g12.6 stdout comparison (~3.22 ppm rounding from 6-digit Fortran format!).
    rel_diff_u = abs(i_u_nc - i_u_std) / abs(i_u_nc)
    assert 1e-6 < rel_diff_u < 1e-5
    assert _tbtrans_stdout_agrees_with_full_precision(i_u_nc, i_u_std) is True
    assert _check_current_conservation_opposed(i_u_nc, i_u_nc_rev) is True
    assert _check_current_conservation_opposed(i_u_std, 2.0 * i_u_stdout_lh) is True

    # Also verify realistic 6-digit g12.6 500-point live stdout precision (0.141573E-08 A ->
    # 2.83146 nA vs 2.83146978 nA full-precision NetCDF, ~3.45 ppm rounding).
    tbt_stdout_500pt_unpol = """
    high -> low, V [V] / I [A]: 0.100000     V / 0.141573E-08 A
    low -> high, V [V] / I [A]: -.100000     V / -.141573E-08 A
    """
    parsed_500 = _parse_tbtrans_stdout_currents(tbt_stdout_500pt_unpol)
    i_500_std = _transiesta_542_total_current([parsed_500[("high", "low")][0][1]], "non-polarized")
    assert _tbtrans_stdout_agrees_with_full_precision(2.83146978e-9, i_500_std) is True
    assert not math.isclose(2.83146978e-9, i_500_std, rel_tol=1e-6)  # Proves g12.6 > 1 ppm!

    # --- Case B: Native zero-bias (0.0 V) testing absolute allowance near zero ---
    nc_z_hl, nc_z_lh, av_z_hl = _make_native_ts_chain_channel(0.0, _TS_UNPOL_ZERO_T_NC, _TS_UNPOL_ZERO_T_AV)
    tbt_stdout_zero = """
    high -> low, V [V] / I [A]:  0.00000     V /  0.00000     A
    low -> high, V [V] / I [A]:  0.00000     V /  0.00000     A
    """
    parsed_z = _parse_tbtrans_stdout_currents(tbt_stdout_zero)
    i_z_nc = _transiesta_542_total_current([_tbtrans_netcdf_channel_current_ampere(nc_z_hl)], "non-polarized")
    i_z_av = _transiesta_542_total_current([_tbtrans_avtrans_channel_current_ampere(av_z_hl)], "non-polarized")
    i_z_std = _transiesta_542_total_current([parsed_z[("high", "low")][0][1]], "non-polarized")
    assert i_z_nc == 0.0 and i_z_av == 0.0 and i_z_std == 0.0
    assert _tbtrans_stdout_agrees_with_full_precision(i_z_nc, i_z_std) is True
    assert _tbtrans_stdout_agrees_with_full_precision(1e-16, i_z_std) is True   # Within near-zero abs_tol
    assert _tbtrans_stdout_agrees_with_full_precision(1e-12, i_z_std) is False  # Above near-zero abs_tol
    assert _check_current_conservation_opposed(i_z_nc, _tbtrans_netcdf_channel_current_ampere(nc_z_lh)) is True

    # Mutant proof (P1-03): treating raw NetCDF Ry as eV underestimates BOTH opposed
    # currents by 13.605693x AND STILL PASSES directional conservation!
    buggy_nc_hl = {**nc_u_hl, "E_unit": "eV", "mu_L_unit": "eV", "mu_R_unit": "eV", "kT_L_unit": "eV", "kT_R_unit": "eV"}
    buggy_nc_lh = {**nc_u_lh, "E_unit": "eV", "mu_L_unit": "eV", "mu_R_unit": "eV", "kT_L_unit": "eV", "kT_R_unit": "eV"}
    i_buggy_hl = _transiesta_542_total_current([_tbtrans_netcdf_channel_current_ampere(buggy_nc_hl)], "non-polarized")
    i_buggy_lh = _transiesta_542_total_current([_tbtrans_netcdf_channel_current_ampere(buggy_nc_lh)], "non-polarized")
    assert math.isclose(i_u_nc / i_buggy_hl, _RYDBERG_EV, rel_tol=1e-11)
    assert not _tbtrans_stdout_agrees_with_full_precision(i_buggy_hl, i_u_std)
    assert _check_current_conservation_opposed(i_buggy_hl, i_buggy_lh) is True  # Conservation alone cannot catch Ry-as-eV!

    # Unit attribute validation & isothermal override rejection:
    with pytest.raises(ValueError, match="unit"):
        _tbtrans_netcdf_channel_current_ampere({**nc_u_hl, "E_unit": None})
    with pytest.raises(ValueError, match="unit"):
        _tbtrans_netcdf_channel_current_ampere({**nc_u_hl, "mu_L_unit": "Ha"})
    with pytest.raises(ValueError, match="non-isothermal"):
        _tbtrans_netcdf_channel_current_ampere({**nc_u_hl, "kT_R": _TS_CHAIN_KT_300_RY * 1.5})

    # --- Case C: Native collinear spin-polarized (nspin=2, +0.1 V and -0.1 V, unequal spins!) ---
    nc_up_pos, nc_up_pos_rev, av_up_pos = _make_native_ts_chain_channel(+0.1, _TS_POL_POS_UP_T_NC, _TS_POL_POS_UP_T_AV)
    nc_dn_pos, nc_dn_pos_rev, av_dn_pos = _make_native_ts_chain_channel(+0.1, _TS_POL_POS_DN_T_NC, _TS_POL_POS_DN_T_AV)
    tbt_stdout_pol_pos = """
    high -> low, V [V] / I [A]: 0.100000     V / 0.173362E-08 A
    low -> high, V [V] / I [A]: -.100000     V / -.173362E-08 A
    high -> low, V [V] / I [A]: 0.100000     V / 0.133251E-08 A
    low -> high, V [V] / I [A]: -.100000     V / -.133251E-08 A
    """
    parsed_pol = _parse_tbtrans_stdout_currents(tbt_stdout_pol_pos)
    # Parser MUST preserve BOTH spin channels for ("high", "low") — never overwrite UP with DN!
    assert len(parsed_pol[("high", "low")]) == 2
    assert len(parsed_pol[("low", "high")]) == 2
    pol_hl_currents = [i_val for _, i_val in parsed_pol[("high", "low")]]
    pol_lh_currents = [i_val for _, i_val in parsed_pol[("low", "high")]]
    assert math.isclose(pol_hl_currents[0] * 1e9, 1.73362, rel_tol=1e-6)
    assert math.isclose(pol_hl_currents[1] * 1e9, 1.33251, rel_tol=1e-6)
    assert not math.isclose(pol_hl_currents[0], pol_hl_currents[1], rel_tol=1e-2)  # Strictly unequal!

    i_pol_std = _transiesta_542_total_current(pol_hl_currents, "polarized")
    i_pol_std_rev = _transiesta_542_total_current(pol_lh_currents, "polarized")
    i_pol_nc = _transiesta_542_total_current(
        [
            _tbtrans_netcdf_channel_current_ampere(nc_up_pos),
            _tbtrans_netcdf_channel_current_ampere(nc_dn_pos),
        ],
        "polarized",
    )
    i_pol_nc_rev = _transiesta_542_total_current(
        [
            _tbtrans_netcdf_channel_current_ampere(nc_up_pos_rev),
            _tbtrans_netcdf_channel_current_ampere(nc_dn_pos_rev),
        ],
        "polarized",
    )
    i_pol_av = _transiesta_542_total_current(
        [
            _tbtrans_avtrans_channel_current_ampere(av_up_pos),
            _tbtrans_avtrans_channel_current_ampere(av_dn_pos),
        ],
        "polarized",
    )
    assert math.isclose(i_pol_nc, i_pol_av, rel_tol=1e-6)
    assert math.isclose(i_pol_nc * 1e9, 3.06612308, rel_tol=1e-6)
    assert _tbtrans_stdout_agrees_with_full_precision(i_pol_nc, i_pol_std) is True
    assert _check_current_conservation_opposed(i_pol_nc, i_pol_nc_rev) is True
    assert _check_current_conservation_opposed(i_pol_std, i_pol_std_rev) is True
    # Subtracting spins (I_up - I_dn) fails decisively against full-precision total!
    assert not _tbtrans_stdout_agrees_with_full_precision(i_pol_nc, pol_hl_currents[0] - pol_hl_currents[1])

    # Negative-bias collinear polarized (-0.1 V) with genuine Fortran '-.xxxxxxE-08' formatting.
    nc_up_neg, _, av_up_neg = _make_native_ts_chain_channel(-0.1, _TS_POL_NEG_UP_T_NC, _TS_POL_NEG_UP_T_AV)
    nc_dn_neg, _, av_dn_neg = _make_native_ts_chain_channel(-0.1, _TS_POL_NEG_DN_T_NC, _TS_POL_NEG_DN_T_AV)
    tbt_stdout_pol_neg = """
    high -> low, V [V] / I [A]: -.100000     V / -.167808E-08 A
    low -> high, V [V] / I [A]: 0.100000     V / 0.167808E-08 A
    high -> low, V [V] / I [A]: -.100000     V / -.131248E-08 A
    low -> high, V [V] / I [A]: 0.100000     V / 0.131248E-08 A
    """
    parsed_pol_neg = _parse_tbtrans_stdout_currents(tbt_stdout_pol_neg)
    i_pol_neg_std = _transiesta_542_total_current(
        [i_val for _, i_val in parsed_pol_neg[("high", "low")]], "polarized"
    )
    i_pol_neg_nc = _transiesta_542_total_current(
        [
            _tbtrans_netcdf_channel_current_ampere(nc_up_neg),
            _tbtrans_netcdf_channel_current_ampere(nc_dn_neg),
        ],
        "polarized",
    )
    i_pol_neg_av = _transiesta_542_total_current(
        [
            _tbtrans_avtrans_channel_current_ampere(av_up_neg),
            _tbtrans_avtrans_channel_current_ampere(av_dn_neg),
        ],
        "polarized",
    )
    assert i_pol_neg_nc < 0.0 and math.isclose(i_pol_neg_nc, i_pol_neg_av, rel_tol=1e-6)
    assert _tbtrans_stdout_agrees_with_full_precision(i_pol_neg_nc, i_pol_neg_std) is True

    # Unsupported non-collinear / spin-orbit modes MUST be rejected for SIESTA 5.4.2 (P1-02).
    for unsupported in TRANSIESTA_CONVENTIONS["unsupported_spin_modes"]:
        with pytest.raises(NotImplementedError, match="5.4.2"):
            _transiesta_542_total_current([i_u_stdout_hl], unsupported)

    # Conservation floor & failure gates (bound to TRANSIESTA_CONVENTIONS tol=1e-3, floor=1e-12 A!).
    assert _check_current_conservation_opposed(0.0, 1.0e-16) is True
    assert _check_current_conservation_opposed(1.0e-15, 0.0) is False  # 1 fA / 1 pA = 1e-3, not < 1e-3
    assert _check_current_conservation_opposed(+1.0e-6, -1.005e-6) is False
    # Prove mutated conventions (tol=0.1 or floor=1 uA) would falsely accept failing residuals:
    assert _check_current_conservation_opposed(
        +1.0e-6, -1.005e-6, conventions={**TRANSIESTA_CONVENTIONS, "conservation_rel_tol": 0.1}
    ) is True
    assert _check_current_conservation_opposed(
        1.0e-15, 0.0, conventions={**TRANSIESTA_CONVENTIONS, "conservation_floor_ampere": 1e-6}
    ) is True
    naive_diff_rel = abs(i_u_std - (2.0 * i_u_stdout_lh)) / max(abs(i_u_std), abs(2.0 * i_u_stdout_lh), 1e-12)
    assert math.isclose(naive_diff_rel, 2.0, rel_tol=1e-12)


def test_tbtrans_542_synthetic_unequal_k_weight_discrimination():
    """Explicitly separated synthetic unequal-k-weight test (1x3x1 TBtrans weights
    wkpt = [1/3, 2/3] with strongly dispersive k-resolved spectra) proving that
    NetCDF must be weighted ONCE by wkpt while pre-averaged AVTRANS is NOT re-weighted."""
    wkpt = np.array([1.0 / 3.0, 2.0 / 3.0])
    e_ev = _TS_CHAIN_E_EV
    de_ev = _TS_CHAIN_DE_EV
    e_ry = _TS_CHAIN_E_RY
    de_ry = _TS_CHAIN_DE_RY
    kt_ev = _TS_CHAIN_KT_300_RY * _RYDBERG_EV

    # Strongly dispersive synthetic k-resolved channels so arithmetic mean != wkpt average!
    t_k_e = np.vstack([
        0.20 + 0.10 * e_ev,
        0.80 - 0.10 * e_ev,
    ])
    t_avg_exact = np.tensordot(wkpt, t_k_e, axes=(0, 0))

    nc_payload = {
        "E": e_ry, "dE": de_ry, "E_unit": "Ry",
        "mu_L": _TS_CHAIN_MU_POS_RY, "mu_L_unit": "Ry",
        "mu_R": 0.0, "mu_R_unit": "Ry",
        "kT_L": _TS_CHAIN_KT_300_RY, "kT_L_unit": "Ry",
        "kT_R": _TS_CHAIN_KT_300_RY, "kT_R_unit": "Ry",
        "wkpt": wkpt, "T_k_E": t_k_e,
    }
    av_payload = {
        "E": e_ev, "dE": de_ev, "E_unit": "eV",
        "mu_L": 0.1, "mu_L_unit": "eV",
        "mu_R": 0.0, "mu_R_unit": "eV",
        "kT_L": kt_ev, "kT_L_unit": "eV",
        "kT_R": kt_ev, "kT_R_unit": "eV",
        "T_avg_E": t_avg_exact,
    }

    i_nc_once = _tbtrans_netcdf_channel_current_ampere(nc_payload)
    i_av = _tbtrans_avtrans_channel_current_ampere(av_payload)
    # Full-precision synthetic NetCDF (weighted once by wkpt) matches AVTRANS to machine precision.
    assert math.isclose(i_nc_once, i_av, rel_tol=1e-12)

    # Mutant 1: unweighted arithmetic mean over k-points diverges decisively (>15% error).
    i_unweighted = _tbtrans_avtrans_channel_current_ampere({**av_payload, "T_avg_E": np.mean(t_k_e, axis=0)})
    assert abs(i_unweighted - i_av) / abs(i_av) > 0.15

    # Mutant 2: weighting k twice (applying wkpt a second time) diverges decisively (>35% error).
    t_weighted_twice = np.tensordot(wkpt, wkpt[:, None] * t_k_e, axes=(0, 0))
    i_twice = _tbtrans_avtrans_channel_current_ampere({**av_payload, "T_avg_E": t_weighted_twice})
    assert abs(i_twice - i_av) / abs(i_av) > 0.35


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

    # 3. Isothermal electrode-reversal symmetry.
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

    # 4. Thermoelectric counterexample (P1-04): hot left reservoir (600 K vs 100 K).
    def lorentz_neg(e, v):
        return (0.005 ** 2) / ((e + 0.05) ** 2 + 0.005 ** 2)

    i_thermo_pos_v = _landauer_current_ampere(lorentz_neg, +0.01, 600.0, 100.0)
    i_thermo_zero_v = _landauer_current_ampere(lorentz_neg, 0.0, 600.0, 100.0)
    assert i_thermo_pos_v < 0.0 and math.isclose(i_thermo_pos_v * 1e9, -135.19, rel_tol=5e-3)
    assert i_thermo_zero_v < 0.0 and math.isclose(i_thermo_zero_v * 1e9, -150.44, rel_tol=5e-3)
    i_thermo_swapped = _landauer_current_ampere(lorentz_neg, -0.01, 100.0, 600.0)
    assert math.isclose(i_thermo_swapped, -i_thermo_pos_v, rel_tol=1e-12)


def test_qe_electric_field_eamp_vs_esm_bc2_magnitude_and_sign():
    eamp_v_per_a = _HARTREE_EV / _BOHR_ANGSTROM       # 1 Ha / (e * a_0)
    esm_v_per_a = _RYDBERG_EV / _BOHR_ANGSTROM        # 1 Ry / (e * a_0)

    assert math.isclose(eamp_v_per_a, 51.4220674763, rel_tol=1e-11)
    assert math.isclose(esm_v_per_a, 25.7110337382, rel_tol=1e-11)
    assert math.isclose(eamp_v_per_a / esm_v_per_a, 2.0, rel_tol=1e-15)

    e_target_v_per_a = 0.5
    eamp_mag = e_target_v_per_a / eamp_v_per_a
    esm_mag = e_target_v_per_a / esm_v_per_a
    assert math.isclose(eamp_mag, 0.009723451906, rel_tol=1e-9)
    assert math.isclose(esm_mag, 0.019446903811, rel_tol=1e-9)
    assert math.isclose(esm_mag / eamp_mag, 2.0, rel_tol=1e-15)

    z_val = 4.0
    f_sawtooth_ry_per_bohr = +2.0 * z_val * eamp_mag
    f_esm_matched = -z_val * (-2.0 * eamp_mag)
    assert math.isclose(f_esm_matched, f_sawtooth_ry_per_bohr, rel_tol=1e-15)
    f_esm_wrong_sign = -z_val * (+2.0 * eamp_mag)
    assert math.isclose(f_esm_wrong_sign, -f_sawtooth_ry_per_bohr, rel_tol=1e-15)


def _pulse_energy_exact_piecewise_linear(
    t: np.ndarray,
    v_cell: np.ndarray,
    i_cell: np.ndarray,
    i_comp: float,
) -> tuple[float, float]:
    """Exact (E_diss, E_excess) [J] for signed piecewise-linear V(t), I(t)."""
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
            e_diss += (dt / 6.0) * (ia * va + 4.0 * im * vm + ib * vb)
            if abs(im) > i_comp:
                da = abs(ia) - i_comp
                db = abs(ib) - i_comp
                dm = abs(im) - i_comp
                e_excess += (dt / 6.0) * (da * abs(va) + 4.0 * dm * abs(vm) + db * abs(vb))
    return float(e_diss), float(e_excess)


def test_ngspice_exact_crossing_overshoot_probe_sign_and_refinement():
    t1 = np.array([0.0, 1.0e-9])
    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([-1.0, +1.0]), np.array([-1.0e-3, +1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 3.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.2835e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([0.0, 1.0]), np.array([0.0, 1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 3.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.2835e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    ed, ex = _pulse_energy_exact_piecewise_linear(
        t1, np.array([1.0, 0.0]), np.array([0.0, 1.0e-3]), 0.1e-3
    )
    assert math.isclose(ed, (1.0 / 6.0) * 1e-12, rel_tol=1e-13)
    assert math.isclose(ex, 0.1215e-12, rel_tol=1e-13)
    assert 0.0 <= ex <= ed

    ed_eq, ex_eq = _pulse_energy_exact_piecewise_linear(
        t1, np.array([1.0, 1.0]), np.array([0.1e-3, 0.1e-3]), 0.1e-3
    )
    assert math.isclose(ed_eq, 0.1e-12, rel_tol=1e-14)
    assert ex_eq == 0.0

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

    t_trap = np.array([0.0, 1.0, 9.0, 10.0]) * 1e-9
    v_trap = np.array([0.0, 1.0, 1.0, 0.0])
    i_vsense_drive_to_core = v_trap / 1000.0
    ed_pos, ex_pos = _pulse_energy_exact_piecewise_linear(
        t_trap, v_trap, +i_vsense_drive_to_core, 0.5e-3
    )
    assert math.isclose(ed_pos * 1e12, 26.0 / 3.0, rel_tol=1e-13)
    assert math.isclose(ex_pos * 1e12, 101.0 / 24.0, rel_tol=1e-13)
    assert 0.0 <= ex_pos <= ed_pos

    ed_neg_pol, ex_neg_pol = _pulse_energy_exact_piecewise_linear(
        t_trap, -v_trap, -i_vsense_drive_to_core, 0.5e-3
    )
    assert math.isclose(ed_neg_pol, ed_pos, rel_tol=1e-14)
    assert math.isclose(ex_neg_pol, ex_pos, rel_tol=1e-14)

    ed_wrong_sign, _ = _pulse_energy_exact_piecewise_linear(
        t_trap, v_trap, -i_vsense_drive_to_core, 0.5e-3
    )
    assert ed_wrong_sign < 0.0 and math.isclose(ed_wrong_sign, -ed_pos, rel_tol=1e-14)

    t_ref = np.linspace(0.0, 10.0e-9, 101)
    v_ref = np.interp(t_ref, t_trap, v_trap)
    i_ref = v_ref / 1000.0
    ed_refined, ex_refined = _pulse_energy_exact_piecewise_linear(t_ref, v_ref, i_ref, 0.5e-3)
    assert math.isclose(ed_refined, ed_pos, rel_tol=1e-12)
    assert math.isclose(ex_refined, ex_pos, rel_tol=1e-12)

    t_dur = 10e-9
    e_diss_exact_sin = 0.5 * (1.0 / 1000.0) * t_dur
    errs_sin = []
    for n_pts in (21, 81, 321):
        tg = np.linspace(0.0, t_dur, n_pts)
        vg = np.sin(math.pi * tg / t_dur)
        ig = vg / 1000.0
        ed_s, ex_s = _pulse_energy_exact_piecewise_linear(tg, vg, ig, 0.5e-3)
        assert 0.0 <= ex_s <= ed_s
        errs_sin.append(abs(ed_s - e_diss_exact_sin) / e_diss_exact_sin)
    assert errs_sin[2] < errs_sin[1] < errs_sin[0]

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
            escaped = re.escape(token).replace("_", r"[\s_.-]?")
            pat = re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", re.IGNORECASE)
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

    reg_codes = json.loads((_REPO / "docs" / "data" / "registry.json").read_text(encoding="utf-8"))["code"]
    for key in ("qe", "transiesta", "ngspice"):
        assert key in reg_codes, f"{key!r} missing from docs/data/registry.json"
        assert reg_codes[key].get("visibility") != "private", key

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
        _REPO / "omai" / "operator" / "registry.py",
        _REPO / "omai" / "representation" / "credits.py",
        _REPO / "omai" / "code_pages.py",
        _REPO / "omai" / "semantics.py",
        _REPO / "docs" / "data" / "briefs" / "transiesta.json",
        _REPO / "docs" / "data" / "code_pages.json",
        _REPO / "index" / "codes" / "transiesta.json",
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

    # Mutation-killing self-test of the policy scanner with synthetic placeholders only.
    synthetic_policy = ("SYNTHETIC_RESTRICTED_MATERIAL", "SYNTHETIC_PRIVATE_ADAPTER")
    assert _scan_text_against_policy(
        "note referencing SYNTHETIC_RESTRICTED_MATERIAL", forbidden_tokens=synthetic_policy
    )
    assert _scan_text_against_policy(
        "note referencing synthetic-private-adapter", forbidden_tokens=synthetic_policy
    )
    synthetic_trailer = "-".join(("Synthetic", "authored", "by")) + ": Helper <" + "helper" + chr(64) + "example.invalid>"
    trailer_hits = _scan_text_against_policy(synthetic_trailer, forbidden_tokens=synthetic_policy)
    assert any("email" in h for h in trailer_hits) and any("trailer" in h for h in trailer_hits)
    assert _scan_text_against_policy(
        "clean crossing-aware quadrature note", forbidden_tokens=synthetic_policy
    ) == []
