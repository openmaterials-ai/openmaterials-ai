"""The mean_window reduction of full electronic transport tensors.

A monoclinic two-band case gives full L_0, L_1 and L_2 tensors whose principal
frames differ by 0.7 rad in the xz plane, so S is not symmetric. The mean_window
triple from the served tensors must equal the Onsager triple of the mean
diagonal moments tr(L_k)/3, which is what the boltzmann-electronic-transport
binding covers. trace/3 of each tensor must not.
"""
from __future__ import annotations

import numpy as np
import pytest

from omai.electronic_transport.mean_window import (
    COMPONENT,
    amset_mean_window,
    amset_zero_field_k,
    boltzwann_mean_window,
    boltzwann_seebeck,
    boltzwann_symmetric,
    check_amset_transport_file,
    mean_window_triple,
)

E_CHARGE = 1.602176634e-19  # C
K_B = 1.380649e-23  # J/K
T = 300.0  # K
ENERGY = np.linspace(-1.0, 1.0, 8001) * E_CHARGE  # J, mu = 0
_X = ENERGY / (K_B * T)
_MINUS_DF = np.exp(-np.abs(_X)) / (K_B * T * (1 + np.exp(-np.abs(_X))) ** 2)  # -df/dE, 1/J
_DE = ENERGY[1] - ENERGY[0]


def _window(amplitude, edge_ev, power):
    """w(E) = Sigma(E) (-df/dE) dE for Sigma = A (E - E_c)^r above the edge, in S/(m C^2)."""
    above = np.clip((ENERGY - edge_ev * E_CHARGE) / E_CHARGE, 0, None)
    sigma_e = np.where(above > 0, amplitude / E_CHARGE**2 * above**power, 0.0)
    return sigma_e * _MINUS_DF * _DE


def _moments(w):
    return [float(np.sum(w * ENERGY**k)) for k in range(3)]


def _rot_y(angle):
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _monoclinic_moments():
    """Full symmetric L_0, L_1, L_2: two bands, each diagonal in its own frame."""
    band_a = [_window(2e5, 0.02, 0.5), _window(6e4, 0.02, 1.5), _window(1e4, 0.06, 2.5)]
    band_b = [_window(8e4, 0.04, 1.0), _window(6e4, 0.02, 1.5), _window(1.6e5, 0.00, 0.3)]
    r_a, r_b = _rot_y(0.0), _rot_y(0.7)
    moments = []
    for k in range(3):
        d_a = np.diag([_moments(w)[k] for w in band_a])
        d_b = np.diag([_moments(w)[k] for w in band_b])
        moments.append(r_a @ d_a @ r_a.T + r_b @ d_b @ r_b.T)
    return moments


def _onsager_triple(l0, l1, l2):
    """The binding's scalar definitions (formula_bindings.json, boltzmann-electronic-transport)."""
    return E_CHARGE**2 * l0, -(l1 / l0) / (E_CHARGE * T), (l2 - l1**2 / l0) / T


def _boltztrap2_tensors():
    """sigma, S and kappa_e as BoltzTraP2 25.3.1 calc_Onsager_coefficients returns them.

    bandlib.py:516-547: L11 = sigma, S = pinv(L11) L12, kappa = L22 - T L11 S S.
    """
    l0, l1, l2 = _monoclinic_moments()
    l11 = E_CHARGE**2 * l0
    l12 = -E_CHARGE * l1 / T
    l22 = l2 / T
    seebeck = np.linalg.pinv(l11) @ l12
    kappa = l22 - T * l11 @ seebeck @ seebeck
    return l11, seebeck, kappa, l22


def _mean_moment_triple():
    return _onsager_triple(*(np.trace(lk) / 3 for lk in _monoclinic_moments()))


def test_component_value_is_mean_window():
    assert COMPONENT == "mean_window"


def test_monoclinic_mean_window_equals_the_onsager_triple_of_mean_moments():
    sigma, seebeck, kappa, l22 = _boltztrap2_tensors()
    assert np.linalg.norm(seebeck - seebeck.T) / np.linalg.norm(seebeck) > 0.1
    served = mean_window_triple(sigma, np.trace(sigma @ seebeck), l22, T)
    expected = _mean_moment_triple()
    np.testing.assert_allclose(served, expected, rtol=1e-12, atol=0)
    # the trace is cyclic, so S sigma gives the same number
    assert np.trace(seebeck @ sigma) == pytest.approx(np.trace(sigma @ seebeck), rel=1e-12)
    # trace/3 of each tensor is a different triple
    trace_third = (np.trace(sigma) / 3, np.trace(seebeck) / 3, np.trace(kappa) / 3)
    assert abs(trace_third[1] / expected[1] - 1) > 0.1
    assert abs(trace_third[2] / expected[2] - 1) > 1e-3


def test_amset_json_tensors_give_back_k_and_the_mean_window_triple():
    sigma, seebeck, kappa, l22 = _boltztrap2_tensors()
    k_rebuilt = amset_zero_field_k(sigma, seebeck, kappa, T)
    assert np.max(np.abs(k_rebuilt - l22)) / np.max(np.abs(l22)) < 1e-12
    # K = kappa + T S^T sigma S as well, since sigma S = L12 is symmetric
    k_transpose = kappa + T * seebeck.T @ sigma @ seebeck
    assert np.max(np.abs(k_transpose - l22)) / np.max(np.abs(l22)) < 1e-12
    # amset's to_dict payload: (n_doping, n_T, 3, 3), S in muV/K (transport.py:191)
    transport = {
        "temperatures": [T],
        "conductivity": [[sigma.tolist()]],
        "seebeck": [[(seebeck * 1e6).tolist()]],
        "electronic_thermal_conductivity": [[kappa.tolist()]],
    }
    sigma_bar, seebeck_uv, kappa_bar = amset_mean_window(transport, 0, 0)
    expected = _mean_moment_triple()
    np.testing.assert_allclose(
        (sigma_bar, seebeck_uv * 1e-6, kappa_bar), expected, rtol=1e-12, atol=0)


def test_amset_upper_triangle_output_is_refused():
    sigma, seebeck, kappa, l22 = _boltztrap2_tensors()
    # to_data keeps np.triu_indices(3) (core/data.py:464-473). A reader can only mirror it.
    upper = np.triu(seebeck) + np.triu(seebeck, 1).T
    k_upper = amset_zero_field_k(sigma, upper, kappa, T)
    assert np.max(np.abs(k_upper - l22)) / np.max(np.abs(l22)) > 0.1
    for name in ("transport_45x45x45.txt", "transport_45x45x45.csv"):
        with pytest.raises(ValueError, match="upper triangle"):
            check_amset_transport_file(name)
    assert check_amset_transport_file("transport_45x45x45.json").name == "transport_45x45x45.json"


# BoltzWann. The rows below transcribe the boltzwann.F90 v4.0.4 integrals:
# ElCond = int TDF (-df/dE) dE (line 401), X = int TDF (-df/dE) (E - mu) dE / T
# (line 479), S = -ElCond^-1 X (line 496), K = int TDF (-df/dE) (E - mu)^2 dE / T
# (line 519), one SI conversion factor for all three (lines 548, 555, 568).
# No file is written. Tests built on these rows check consistency with the
# transcribed relations. The sign of X is pinned independently by the
# one-level test, whose expected S follows from the level energy alone.

def _pack6(m):
    return [m[0, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2], m[2, 2]]


def _boltzwann_rows(moments):
    """One (mu, T) row of _elcond.dat, _sigmas.dat, _seebeck.dat and _kappa.dat."""
    l0, l1, l2 = moments
    scale = E_CHARGE**2  # the moments carry S/(m C^2), so this gives sigma in S/m
    sigma = scale * l0
    x = scale * l1 / (E_CHARGE * T)  # A/(m K): (E - mu) in eV
    k = scale * l2 / (E_CHARGE**2 * T)  # W/(m K)
    if np.linalg.det(sigma) != 0:
        seebeck = -np.linalg.inv(sigma) @ x
    else:
        seebeck = np.zeros((3, 3))  # boltzwann.F90:459-464, the placeholder
    rows = {
        "elcond": ["0.0", f"{T}"] + [f"{v:.17e}" for v in _pack6(sigma)],
        "sigmas": ["0.0", f"{T}"] + [f"{v:.17e}" for v in _pack6(x)],
        "seebeck": ["0.0", f"{T}"] + [f"{v:.17e}" for v in seebeck.reshape(9)],
        "kappa": ["0.0", f"{T}"] + [f"{v:.17e}" for v in _pack6(k)],
    }
    return {name: [float(v) for v in row[2:]] for name, row in rows.items()}


def test_boltzwann_one_level_gives_the_seebeck_of_the_level_energy():
    """An independent pin of the sign of -tr(X).

    A transport distribution with weight at one energy E_0 gives S = -(E_0 - mu)/(e T)
    along every axis and kappa_e = 0, whatever the 3x3 weight tensor A is. Electrons
    0.1 eV above mu at 300 K give S = -333.3 uV/K, and holes 0.1 eV below give +333.3.
    The expected values use only E_0 - mu and T, not line 496.
    """
    rng = np.random.default_rng(3)
    m = rng.normal(size=(3, 3))
    weight = m @ m.T + 0.5 * np.eye(3)  # positive definite and anisotropic, in S/m
    for offset_ev, expected_uv in ((0.1, -1e5 / 300.0), (-0.1, 1e5 / 300.0)):
        # one TDF bin at E_0: lines 401, 479 and 519 with (E - mu) = offset_ev, in volts
        elcond = _pack6(weight)
        sigmas = _pack6(weight * offset_ev / T)
        kappa = _pack6(weight * offset_ev**2 / T)
        sigma_bar, seebeck_uv, kappa_bar = boltzwann_mean_window(
            elcond, sigmas, kappa, T, boltz_2d_dir="no")
        assert seebeck_uv == pytest.approx(expected_uv, rel=1e-12)
        assert sigma_bar == pytest.approx(np.trace(weight) / 3, rel=1e-12)
        # one level has no energy spread, so the open-circuit kappa_e vanishes
        assert abs(kappa_bar) < 1e-12 * np.trace(weight) * offset_ev**2 / T


def test_boltzwann_transcribed_relations_are_consistent_when_det_sigma_is_positive():
    """A consistency check of the transcribed F90 relations, not an independent pin.

    The _seebeck.dat row is built from X with line 496, so tr(sigma S) = -tr(X) holds
    by construction. What the test adds is that the served triple from _elcond.dat,
    _sigmas.dat and _kappa.dat equals the Onsager triple of the mean diagonal moments
    on a monoclinic case with det sigma > 0 and a nonsymmetric S.
    """
    rows = _boltzwann_rows(_monoclinic_moments())
    sigma = boltzwann_symmetric(rows["elcond"])
    x = boltzwann_symmetric(rows["sigmas"])
    seebeck = boltzwann_seebeck(rows["seebeck"])
    assert np.linalg.det(sigma) > 0
    assert np.linalg.norm(seebeck - seebeck.T) / np.linalg.norm(seebeck) > 0.1
    # tr(sigma S) from _seebeck.dat equals -tr(X) from _sigmas.dat
    assert np.trace(sigma @ seebeck) == pytest.approx(-np.trace(x), rel=1e-12)
    # the window lies above mu, so X > 0 and the Seebeck coefficient is negative (n-type)
    assert np.trace(x) > 0
    sigma_bar, seebeck_uv, kappa_bar = boltzwann_mean_window(
        rows["elcond"], rows["sigmas"], rows["kappa"], T, boltz_2d_dir="no")
    assert seebeck_uv < 0
    assert seebeck_uv * 1e-6 == pytest.approx(np.trace(sigma @ seebeck) / np.trace(sigma), rel=1e-12)
    np.testing.assert_allclose(
        (sigma_bar, seebeck_uv * 1e-6, kappa_bar), _mean_moment_triple(), rtol=1e-12, atol=0)


def test_boltzwann_mean_window_ignores_the_zero_det_placeholder():
    # no transport along z: det sigma = 0, so _seebeck.dat holds S = 0
    moments = [m.copy() for m in _monoclinic_moments()]
    for m in moments:
        m[2, :] = 0.0
        m[:, 2] = 0.0
    rows = _boltzwann_rows(moments)
    assert not any(rows["seebeck"])
    served = boltzwann_mean_window(rows["elcond"], rows["sigmas"], rows["kappa"], T,
                                   boltz_2d_dir="no")
    expected = _onsager_triple(*(np.trace(m) / 3 for m in moments))
    assert served[1] < 0
    np.testing.assert_allclose((served[0], served[1] * 1e-6, served[2]), expected, rtol=1e-12, atol=0)


def test_boltzwann_packed_order_is_not_voigt():
    m = boltzwann_symmetric([11, 12, 22, 13, 23, 33])
    assert m.tolist() == [[11, 12, 13], [12, 22, 23], [13, 23, 33]]
    s = boltzwann_seebeck([11, 12, 13, 21, 22, 23, 31, 32, 33])
    assert s.tolist() == [[11, 12, 13], [21, 22, 23], [31, 32, 33]]


def test_cubic_and_isotropic_seebeck_reduce_to_trace_over_three():
    # one window on every axis, and a uniaxial sigma with one shape of window (isotropic S)
    for scales in ((1.0, 1.0, 1.0), (1.0, 0.3, 0.05)):
        w = _window(2e5, 0.02, 1.0)
        moments = [np.diag([s * _moments(w)[k] for s in scales]) for k in range(3)]
        rows = _boltzwann_rows(moments)
        sigma, x, k = (boltzwann_symmetric(rows[name]) for name in ("elcond", "sigmas", "kappa"))
        seebeck = -np.linalg.inv(sigma) @ x
        kappa_e = k - T * seebeck.T @ sigma @ seebeck
        served = mean_window_triple(sigma, -np.trace(x), k, T)
        np.testing.assert_allclose(
            served, (np.trace(sigma) / 3, np.trace(seebeck) / 3, np.trace(kappa_e) / 3), rtol=1e-12)


def test_mean_window_rejects_nonpositive_inputs():
    with pytest.raises(ValueError, match="temperature"):
        mean_window_triple(np.eye(3), 0.0, np.eye(3), 0.0)
    with pytest.raises(ValueError, match="tr\\(sigma\\)"):
        mean_window_triple(np.zeros((3, 3)), 0.0, np.eye(3), T)


def test_amset_records_mean_window_json_input_and_the_boltztrap2_version():
    from omai.electronic_transport.representation import amset

    assert "component=mean_window" in amset.CONDITIONS
    assert "BoltzTraP2 version" in amset.CONDITIONS
    transport = (amset.AMSET_ELECTRICAL_CONDUCTIVITY, amset.AMSET_SEEBECK_COEFFICIENT,
                 amset.AMSET_ELECTRONIC_THERMAL_CONDUCTIVITY)
    for spec in transport + (amset.AMSET_CARRIER_MOBILITY,):
        assert spec.notes.endswith(amset.CONDITIONS), spec.space.name
    for spec in transport:
        assert "mean_window" in spec.notes and "txt and csv" in spec.notes, spec.space.name
        assert "data.py:412-420" in next(iter(spec.code_api.values())), spec.space.name
    seebeck = amset.AMSET_SEEBECK_COEFFICIENT
    assert seebeck.code_api["S_seebeck"].startswith("tr(sigma S)/tr(sigma)")
    assert "tensor_average" in seebeck.notes and "anisotropic" in seebeck.notes
    kappa = amset.AMSET_ELECTRONIC_THERMAL_CONDUCTIVITY
    assert kappa.code_api["kappa_e"].startswith("tr(K)/3 - T sigma S^2")
    # the kappa unit is closed by BoltzTraP2 bandlib.py:516-528
    assert "bandlib.py:516-528" in kappa.notes and "whenever sigma is in S/m" in kappa.notes
    assert "confirm before" not in kappa.notes and "BUT confirm" not in kappa.notes


def test_boltzwann_2d_runs_are_refused():
    rows = _boltzwann_rows(_monoclinic_moments())
    args = (rows["elcond"], rows["sigmas"], rows["kappa"], T)
    for direction in ("x", "y", "z", "Z", None, ""):
        with pytest.raises(ValueError, match="2D BoltzWann run is not served"):
            boltzwann_mean_window(*args, boltz_2d_dir=direction)
    # the flag is required: a caller that does not state it gets no number
    with pytest.raises(TypeError):
        boltzwann_mean_window(*args)
    # no is the bulk value (postw90params.md:1549-1562)
    assert boltzwann_mean_window(*args, boltz_2d_dir="no") == boltzwann_mean_window(
        *args, boltz_2d_dir=" NO ")


def test_wannier90_states_the_2d_refusal():
    from omai.electronic_transport.representation import wannier90

    assert "boltz_2d_dir (must be no: a run with x, y or z is refused)" in wannier90.CONDITIONS
    assert "A 2D run" in wannier90.WANNIER90_ELECTRICAL_CONDUCTIVITY.notes
    assert "A 2D run is not served" in wannier90.WANNIER90_SEEBECK_COEFFICIENT.notes
    assert "is refused and not served" in wannier90.__doc__
