"""Tests for the BoltzTraP2 electronic transport representation.

The served triple is read from the full tensors of a .condtens row, written
here the way BoltzTraP2 v26.11.5 save_condtens writes it (io.py:2012-2067).
On one transport-window case per crystal system the served sigma, S and
kappa_e must equal the Onsager triple of the mean diagonal moments, and the
power factor and zT built from them must obey the PF identity and the
Mahan-Sofo bound of the formula bindings.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from omai import briefs
from omai.electronic_transport.mean_window import (
    boltztrap2_condtens_model,
    boltztrap2_condtens_row,
    boltztrap2_mean_window,
    check_boltztrap2_output_file,
)
from omai.electronic_transport.representation import boltztrap2
from omai.electronic_transport.representation.boltztrap2 import (
    BOLTZTRAP2_ELECTRICAL_CONDUCTIVITY,
    BOLTZTRAP2_ELECTRONIC_THERMAL_CONDUCTIVITY,
    BOLTZTRAP2_SEEBECK_COEFFICIENT,
    CONDITIONS,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.adapter import OperatorRepresentationSpec
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "ElectricalConductivity[carrier=electronic]": "s_per_m",
    "SeebeckCoefficient": "muv_per_k",
    "ElectronicThermalConductivity": "W_per_m_per_K",
}

SPECS = (BOLTZTRAP2_ELECTRICAL_CONDUCTIVITY, BOLTZTRAP2_SEEBECK_COEFFICIENT,
         BOLTZTRAP2_ELECTRONIC_THERMAL_CONDUCTIVITY)

E_CHARGE = 1.602176634e-19  # C
K_B = 1.380649e-23  # J/K
T = 300.0  # K
TAU0 = 1e-14  # s
ENERGY = np.linspace(-1.0, 1.0, 8001) * E_CHARGE  # J, mu = 0
_X = ENERGY / (K_B * T)
_MINUS_DF = np.exp(-np.abs(_X)) / (K_B * T * (1 + np.exp(-np.abs(_X))) ** 2)  # 1/J
_DE = ENERGY[1] - ENERGY[0]


def _window(amplitude, edge_ev, power, sign=1.0):
    """w(E) = Sigma(E) (-df/dE) dE, Sigma = A |E - E_c|^r on one side of the edge."""
    above = np.clip(sign * (ENERGY - edge_ev * E_CHARGE) / E_CHARGE, 0, None)
    sigma_e = np.where(above > 0, amplitude / E_CHARGE**2 * above**power, 0.0)
    return sigma_e * _MINUS_DF * _DE


def _moments(w):
    return np.array([np.sum(w * ENERGY**k) for k in range(3)])


def _rotation(a, b, c):
    """Z(a) Y(b) Z(c), a general rotation for a nonzero triple."""
    def z(t):
        return np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])

    def y(t):
        return np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
    return z(a) @ y(b) @ z(c)


# Each band is three windows (one per principal axis of its frame) and a rotation.
# The windows differ in shape, so S is anisotropic wherever symmetry allows.
_WA = _window(2e5, 0.02, 0.5)
_WB = _window(6e4, 0.02, 1.5)
_WC = _window(1e4, 0.06, 2.5)
_WD = _window(8e4, 0.04, 1.0)
_WH = _window(5e4, -0.03, 1.0, sign=-1.0)  # a hole band below mu

CRYSTAL_SYSTEMS = {
    "cubic": [((_WA, _WA, _WA), np.eye(3)), ((_WH, _WH, _WH), np.eye(3))],
    "tetragonal": [((_WA, _WA, _WC), np.eye(3)), ((_WD, _WD, _WB), np.eye(3))],
    "hexagonal": [((_WB, _WB, _WA), np.eye(3)), ((_WH, _WH, _WD), np.eye(3))],
    "orthorhombic": [((_WA, _WB, _WC), np.eye(3)), ((_WD, _WH, _WB), np.eye(3))],
    "monoclinic": [((_WA, _WB, _WC), np.eye(3)), ((_WD, _WB, _WH), _rotation(0, 0.7, 0))],
    "triclinic": [((_WA, _WB, _WC), _rotation(0.3, 0.5, -0.2)),
                  ((_WD, _WH, _WB), _rotation(-0.9, 1.1, 0.4))],
}


def _tensor_moments(bands):
    """Full symmetric L_0, L_1, L_2 in S/(m C^2) J^k."""
    out = [np.zeros((3, 3)) for _ in range(3)]
    for windows, rot in bands:
        m = np.array([_moments(w) for w in windows])  # (axis, k)
        for k in range(3):
            out[k] += rot @ np.diag(m[:, k]) @ rot.T
    return out


def _onsager_triple(l0, l1, l2):
    """The scalar definitions of the boltzmann-electronic-transport binding."""
    return E_CHARGE**2 * l0, -(l1 / l0) / (E_CHARGE * T), (l2 - l1**2 / l0) / T


# save_condtens formats and column labels (io.py:2030-2049)
_HEADERFMT = "#{:>9s} {:>9s}" + " ".join(28 * ["{:>25s}"])
_ROWFMT = "{:>10g} {:>9g}" + " ".join(28 * ["{:>25.15g}"])
_LABELS = {
    "uniform_tau": ("sigma/tau0[1/(ohm*m*s)]", "kappae/tau0[W/(m*K*s)]"),
    "uniform_lambda": ("sigma/lambda0[1/(ohm*m**2)]", "kappae/lambda0[W/(m*2*K)]"),
    "custom_tau": ("sigma[1/(ohm*m)]", "kappae[W/(m*K)]"),
}


def _header(model):
    header = [""] * 30
    header[0], header[1], header[2], header[12] = "Ef[Ry]", "T[K]", "N[e/uc]", "S[V/K]"
    header[3], header[21] = _LABELS[model]
    return _HEADERFMT.format(*header).strip()


TAU_HEADER = _header("uniform_tau")
LAMBDA_HEADER = _header("uniform_lambda")


def _condtens_row(bands):
    """One .condtens row as save_condtens prints it under uniform_tau, per tau0.

    calc_Onsager_coefficients (bandlib.py:807-838): L11 = sigma, S = pinv(L11) L12,
    kappa = L22 - T L11 S S. Each tensor is flattened with ravel(order="F") and
    printed with the row format of io.py:2049.
    """
    l0, l1, l2 = _tensor_moments(bands)
    l11 = E_CHARGE**2 * l0
    l12 = -E_CHARGE * l1 / T
    l22 = l2 / T
    seebeck = np.linalg.pinv(l11) @ l12
    kappa = l22 - T * l11 @ seebeck @ seebeck
    values = [0.0, T, 8.0, *(l11 / TAU0).ravel(order="F"), *seebeck.ravel(order="F"),
              *(kappa / TAU0).ravel(order="F")]
    return _ROWFMT.format(*values).split(), (l11, seebeck, kappa)


def _served(bands):
    columns, _ = _condtens_row(bands)
    _, temperature, _, sigma, seebeck, kappa = boltztrap2_condtens_row(columns)
    assert temperature == T
    return boltztrap2_mean_window(sigma, seebeck, kappa, temperature, header=TAU_HEADER,
                                  scale=TAU0, periodic_directions=3)


@pytest.mark.parametrize("system", sorted(CRYSTAL_SYSTEMS))
def test_served_triple_is_the_onsager_triple_of_the_mean_window(system):
    bands = CRYSTAL_SYSTEMS[system]
    sigma_bar, seebeck_uv, kappa_bar = _served(bands)
    mean = [np.trace(m) / 3 for m in _tensor_moments(bands)]
    expected = _onsager_triple(*mean)
    np.testing.assert_allclose((sigma_bar, seebeck_uv * 1e-6, kappa_bar), expected,
                               rtol=1e-9, atol=0)
    # kappa_e >= 0, strict since the window has more than one energy
    assert kappa_bar > 0


@pytest.mark.parametrize("system", sorted(CRYSTAL_SYSTEMS))
def test_power_factor_and_zt_obey_their_identities(system):
    bands = CRYSTAL_SYSTEMS[system]
    sigma_bar, seebeck_uv, kappa_bar = _served(bands)
    l0, l1, l2 = (np.trace(m) / 3 for m in _tensor_moments(bands))
    seebeck = seebeck_uv * 1e-6
    # PF = sigma S^2 = L_1^2/(L_0 T^2), with sigma and S of one component value
    pf = sigma_bar * seebeck**2
    assert pf == pytest.approx(l1**2 / (l0 * T**2), rel=1e-9)
    # zT = PF T/(kappa_l + kappa_e) stays below the Mahan-Sofo bound and approaches it
    bound = l1**2 / (l0 * l2 - l1**2)
    for kappa_l in (1.0, 1e-3, 1e-9):
        zt = pf * T / (kappa_l + kappa_bar)
        assert 0 < zt < bound
    assert pf * T / kappa_bar == pytest.approx(bound, rel=1e-8)


def test_trace_file_values_break_the_identities_on_low_symmetry():
    """trace/3 of S and kappa_e, the .trace columns, is not the triple."""
    bands = CRYSTAL_SYSTEMS["triclinic"]
    _, (sigma, seebeck, kappa) = _condtens_row(bands)
    assert np.linalg.norm(seebeck - seebeck.T) / np.linalg.norm(seebeck) > 0.05
    served = _served(bands)
    trace_s = np.trace(seebeck) / 3 * 1e6
    trace_kappa = np.trace(kappa) / 3
    assert abs(trace_s / served[1] - 1) > 1e-3
    assert abs(trace_kappa / served[2] - 1) > 1e-4


def test_cubic_triple_equals_trace_over_three():
    bands = CRYSTAL_SYSTEMS["cubic"]
    _, (sigma, seebeck, kappa) = _condtens_row(bands)
    served = _served(bands)
    np.testing.assert_allclose(
        served, (np.trace(sigma) / 3, np.trace(seebeck) / 3 * 1e6, np.trace(kappa) / 3),
        rtol=1e-9)


def test_flattening_order_does_not_change_the_triple():
    """sigma is symmetric, so tr(sigma S^T) = tr(sigma S) and tr(sigma S^T S^T) = tr(sigma S S)."""
    _, (sigma, seebeck, kappa) = _condtens_row(CRYSTAL_SYSTEMS["triclinic"])
    a = boltztrap2_mean_window(sigma, seebeck, kappa, T, header=TAU_HEADER, scale=1,
                               periodic_directions=3)
    b = boltztrap2_mean_window(sigma, seebeck.T, kappa, T, header=TAU_HEADER, scale=1,
                               periodic_directions=3)
    np.testing.assert_allclose(a, b, rtol=1e-12)


def test_condtens_row_is_column_major():
    columns = [0, T, 0] + list(range(27))
    _, _, _, sigma, seebeck, kappa = boltztrap2_condtens_row(columns)
    assert sigma[1, 0] == 1 and sigma[0, 1] == 3
    assert seebeck[0, 0] == 9 and kappa[2, 2] == 26
    with pytest.raises(ValueError, match="30 columns"):
        boltztrap2_condtens_row(columns[:-1])


def test_scattering_model_is_read_from_the_header():
    assert boltztrap2_condtens_model(TAU_HEADER) == "uniform_tau"
    assert boltztrap2_condtens_model(LAMBDA_HEADER) == "uniform_lambda"
    _, (sigma, seebeck, kappa) = _condtens_row(CRYSTAL_SYSTEMS["orthorhombic"])
    per_tau = boltztrap2_mean_window(sigma, seebeck, kappa, T, header=TAU_HEADER, scale=1,
                                     periodic_directions=3)
    per_lambda = boltztrap2_mean_window(sigma / 2e-9, seebeck, kappa / 2e-9, T,
                                        header=LAMBDA_HEADER, scale=2e-9,
                                        periodic_directions=3)
    np.testing.assert_allclose(per_lambda, per_tau, rtol=1e-12)
    with pytest.raises(ValueError, match="tau0 in s"):
        boltztrap2_mean_window(sigma, seebeck, kappa, T, header=TAU_HEADER, scale=0,
                               periodic_directions=3)
    # a header that names no model, or two, is refused
    with pytest.raises(ValueError, match="one scattering model"):
        boltztrap2_condtens_model("#    Ef[Ry]      T[K]")
    mixed = TAU_HEADER.replace("kappae/tau0[W/(m*K*s)]", "kappae/lambda0[W/(m*2*K)]")
    with pytest.raises(ValueError, match="one scattering model"):
        boltztrap2_condtens_model(mixed)
    # the caller cannot name the model: header, scale and periodicity have no defaults
    with pytest.raises(TypeError):
        boltztrap2_mean_window(sigma, seebeck, kappa, T, scattering_model="uniform_tau",
                               scale=TAU0, periodic_directions=3)
    with pytest.raises(TypeError):
        boltztrap2_mean_window(sigma, seebeck, kappa, T, header=TAU_HEADER, scale=TAU0)


def test_custom_tau_files_are_refused():
    """The 1e-9 factor of io.py:2046 has no documented lifetime unit."""
    _, (sigma, seebeck, kappa) = _condtens_row(CRYSTAL_SYSTEMS["cubic"])
    with pytest.raises(ValueError, match="custom_tau .condtens file is not served"):
        boltztrap2_mean_window(sigma, seebeck, kappa, T, header=_header("custom_tau"),
                               scale=1, periodic_directions=3)


def test_slabs_are_refused():
    """BoltzTraP2 divides by the full cell volume (interface.py:376,630,787)."""
    _, (sigma, seebeck, kappa) = _condtens_row(CRYSTAL_SYSTEMS["hexagonal"])
    for periodic in (2, 1, 0, True, None):
        with pytest.raises(ValueError, match="a slab is not served"):
            boltztrap2_mean_window(sigma, seebeck, kappa, T, header=TAU_HEADER, scale=TAU0,
                                   periodic_directions=periodic)


def test_trace_and_single_spin_channel_files_are_refused():
    with pytest.raises(ValueError, match="trace/3"):
        check_boltztrap2_output_file("Si.trace")
    for name in ("Si.up.condtens", "Si.dn.condtens", "Si.up.dope.condtens",
                 "Si.dn.dope.condtens"):
        with pytest.raises(ValueError, match="single spin channel"):
            check_boltztrap2_output_file(name)
    with pytest.raises(ValueError, match="condtens"):
        check_boltztrap2_output_file("Si.halltens")
    for name in ("Si.condtens", "Si.dope.condtens"):
        assert check_boltztrap2_output_file(name).name == name


def test_boltztrap2_representation_reuses_three_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "boltztrap2" in codes
    bt = codes["boltztrap2"]
    assert set(bt) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert bt[node_id]["unit"] == expected_unit, node_id


def test_no_operator_spec_and_one_condition_set():
    assert not [v for v in vars(boltztrap2).values() if isinstance(v, OperatorRepresentationSpec)]
    assert "component=mean_window" in CONDITIONS
    assert "never .trace or a single spin channel" in CONDITIONS
    assert "a 3D-periodic cell (a slab with vacuum is refused)" in CONDITIONS
    assert "custom_tau is refused" in CONDITIONS
    assert "multiplier or kpoints" in CONDITIONS and "spin treatment" in CONDITIONS
    assert "is refused and not served" in boltztrap2.__doc__
    assert "per-band" not in boltztrap2.__doc__ and "band and k point" in boltztrap2.__doc__
    for spec in SPECS:
        assert spec.notes.endswith(CONDITIONS), spec.space.name
        assert "mean_window" in next(iter(spec.code_api.values())), spec.space.name
    assert BOLTZTRAP2_SEEBECK_COEFFICIENT.code_api["S_seebeck"].startswith("tr(sigma S)/tr(sigma)")
    assert BOLTZTRAP2_ELECTRONIC_THERMAL_CONDUCTIVITY.code_api["kappa_e"].startswith(
        "tr(K)/3 - T * sigma * S^2")
    assert "bandlib.py:832-838" in BOLTZTRAP2_ELECTRONIC_THERMAL_CONDUCTIVITY.code_api["kappa_e"]


def test_boltztrap2_credits_and_brief():
    cr = CODE_CREDITS["boltztrap2"]
    assert cr["name"] == "BoltzTraP2"
    assert cr["license"] == "GPL-3.0-or-later"
    assert cr["doi"] == "10.1016/j.cpc.2018.05.010"
    brief = briefs.load("boltztrap2")
    assert briefs.validate(brief) == []
    text = json.dumps(brief)
    assert "direction-mean triple" in text and ".condtens" in text


def test_boltztrap2_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "boltztrap2.json").read_text(encoding="utf-8"))
    assert scan["code"] == "boltztrap2"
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
        assert "condtens" in row["api"], nid
    assert scanned_ids == set(EXPECTED_UNITS)
