r"""The mean_window reduction of full electronic transport tensors to one scalar triple.

Each Cartesian direction a has a transport window w_aa(E) >= 0: the diagonal
entry of the transport distribution times the Fermi window -df/dE. Their mean
w = (w_xx + w_yy + w_zz)/3 is also nonnegative. Its Onsager moments are the
means of the diagonal moments, tr(L_k)/3, and its scalar triple is

    sigma   = tr(sigma)/3
    S       = tr(sigma S)/tr(sigma)
    kappa_e = tr(K)/3 - T sigma S^2

with K = L_2/T the zero-field tensor. The off-diagonal windows never enter,
because tr(Sigma)/3 = sum_k |v_k|^2 tau_k delta(E - E_k)/(3 N_k V) uses only
the diagonal. The triple satisfies the identities of the
boltzmann-electronic-transport binding for every crystal symmetry. The map
records it as the condition component=mean_window.

It equals (tr(sigma)/3, tr(S)/3, tr(kappa_e)/3) only when S is isotropic,
which includes every nonmagnetic cubic crystal. S alone equals tr(S)/3 also
when sigma is isotropic, since tr(sigma S)/tr(sigma) = tr(S)/3 is one scalar
condition. S is a general matrix, not a symmetric one. The trace is cyclic, so tr(sigma S) = tr(S sigma) and the
convention S = sigma^-1 L_12 or S = L_12 sigma^-1 does not change the result.

Three producers write the full tensors.

* amset 0.5.1 stores BoltzTraP2's calc_Onsager_coefficients output in its JSON
  transport file (core/data.py:412-420, written at data.py:515-519). In
  BoltzTraP2 25.3.1 that output is sigma = L11, S = pinv(L11) L12 and
  kappa_e = L22 - T L11 S S (bandlib.py:516-547), so the zero-field tensor is
  K = kappa_e + T sigma S S. amset multiplies S by 1e6 (core/transport.py:191),
  so S is converted back to V/K first. The txt and csv output keeps only the
  upper triangle of each tensor (data.py:464-473), which loses the lower half
  of a nonsymmetric S. It is refused.
* Wannier90 v4.0.4 BoltzWann writes sigma to _elcond.dat, X = -sigma S to
  _sigmas.dat and K to _kappa.dat (boltzwann.F90:635-683). tr(sigma S) is
  -tr(X). Where det sigma = 0 the code writes the placeholder S = 0
  (boltzwann.F90:459-464), but X stays valid, so S is never read back.
  A run with boltz_2d_dir set is refused. Its tensors are divided by a cell
  volume that includes the vacuum (boltzwann.F90:1088-1092), and its
  out-of-plane conductivity has no physical meaning, so neither a
  three-direction nor an in-plane mean is a bulk value.

* BoltzTraP2 v26.11.5 btp2 integrate and btp2 dope write the same
  calc_Onsager_coefficients output (bandlib.py:771-844) to <base>.condtens and
  <base>.dope.condtens (interface.py:655-665,909-919, io.py:2012-2067). Each row is
  Ef[Ry], T[K], N[e/uc] and then sigma, S and kappa_e as nine numbers each,
  flattened column by column (ravel(order="F"), io.py:2060-2064). Counted from
  0, sigma is columns 3-11, S 12-20 and kappa_e 21-29. The header names the
  scattering model (io.py:2033-2046), and the model is read from it. Under
  uniform_tau, the default, the sigma and kappa_e columns are per tau0, in
  1/(ohm m s) and W/(m K s). Under uniform_lambda they are per lambda0, in
  1/(ohm m^2) and W/(m^2 K). The custom_tau header comes only from a Python
  call with a lifetime array per electron mode (band and k point, shaped like
  eband, bandlib.py:315-331). Its columns carry a factor 1e-9 (io.py:2046)
  whose lifetime unit is not documented, so it is refused. The .trace file
  holds trace/3 of S and of kappa_e (io.py:1997-2004), which is not the
  triple, so it is refused. A slab is refused as well. BoltzTraP2 divides by
  the full cell volume (interface.py:376,630,787) and accepts 2D systems
  (fermisurface_2d.py:52-73), so a slab's sigma and kappa_e depend on the
  vacuum thickness, as for a 2D BoltzWann run.

Units are SI inside: sigma in S/m, S in V/K, K and kappa_e in W/(m K), T in K.
The served triple carries S in muV/K, the serving unit of every producer.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

__all__ = [
    "COMPONENT",
    "amset_mean_window",
    "amset_zero_field_k",
    "boltztrap2_condtens_model",
    "boltztrap2_condtens_row",
    "boltztrap2_mean_window",
    "check_boltztrap2_output_file",
    "boltzwann_mean_window",
    "boltzwann_seebeck",
    "boltzwann_symmetric",
    "check_amset_transport_file",
    "mean_window_triple",
]

COMPONENT = "mean_window"

_UV_PER_V = 1e6


def mean_window_triple(sigma, sigma_s_trace: float, k_zero_field, temperature: float
                       ) -> tuple[float, float, float]:
    """The SI triple (sigma, S, kappa_e) of the direction-mean transport window.

    sigma and k_zero_field are 3x3 tensors in S/m and W/(m K). sigma_s_trace is
    tr(sigma S) in A/(m K). temperature is in K.
    """
    sigma = np.asarray(sigma, dtype=float)
    k_zero_field = np.asarray(k_zero_field, dtype=float)
    if sigma.shape != (3, 3) or k_zero_field.shape != (3, 3):
        raise ValueError("sigma and K must be 3x3 tensors")
    if not temperature > 0:
        raise ValueError(f"temperature must be positive, got {temperature} K")
    trace_sigma = float(np.trace(sigma))
    if not trace_sigma > 0:
        raise ValueError(f"tr(sigma) must be positive, got {trace_sigma} S/m")
    sigma_bar = trace_sigma / 3.0
    seebeck_bar = float(sigma_s_trace) / trace_sigma
    kappa_bar = float(np.trace(k_zero_field)) / 3.0 - temperature * sigma_bar * seebeck_bar**2
    return sigma_bar, seebeck_bar, kappa_bar


def amset_zero_field_k(sigma, seebeck_v_per_k, kappa_e, temperature: float) -> np.ndarray:
    """K = kappa_e + T sigma S S, the inverse of BoltzTraP2 bandlib.py:541-547.

    S is in V/K. K equals kappa_e + T S^T sigma S as well, because sigma S = L12
    is symmetric.
    """
    sigma = np.asarray(sigma, dtype=float)
    seebeck = np.asarray(seebeck_v_per_k, dtype=float)
    return np.asarray(kappa_e, dtype=float) + temperature * sigma @ seebeck @ seebeck


def check_amset_transport_file(path: str | Path) -> Path:
    """Return path if it is an amset transport file with full tensors, else raise ValueError.

    amset writes to_dict, the full tensors, for file_format json (the default,
    defaults.yaml:58) or yaml (core/data.py:514-519). For txt and csv it writes
    to_data rows, the upper triangle of each tensor (data.py:464-473, 521-525).
    That loses the lower half of a nonsymmetric S. On the monoclinic test case
    K rebuilt from it is off by more than 10 percent.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".txt", ".csv"):
        raise ValueError(
            f"{path.name}: amset {suffix} output keeps only the upper triangle of each "
            "tensor (core/data.py:464-473). Use the JSON transport file.")
    if suffix not in (".json", ".yaml"):
        raise ValueError(f"{path.name}: expected amset's JSON or YAML transport file")
    return path


def amset_mean_window(transport: Mapping, doping_index: int, temperature_index: int
                      ) -> tuple[float, float, float]:
    """The served triple (S/m, muV/K, W/(m K)) at one (doping, T) of amset's JSON output.

    transport is the loaded to_dict payload (core/data.py:412-420). Its
    conductivity, seebeck and electronic_thermal_conductivity arrays have shape
    (n_doping, n_temperature, 3, 3). seebeck is in muV/K (core/transport.py:191).
    """
    temperature = float(transport["temperatures"][temperature_index])
    at = (doping_index, temperature_index)
    sigma = np.asarray(transport["conductivity"], dtype=float)[at]
    seebeck = np.asarray(transport["seebeck"], dtype=float)[at] / _UV_PER_V
    kappa_e = np.asarray(transport["electronic_thermal_conductivity"], dtype=float)[at]
    k_zero_field = amset_zero_field_k(sigma, seebeck, kappa_e, temperature)
    sigma_bar, seebeck_bar, kappa_bar = mean_window_triple(
        sigma, float(np.trace(sigma @ seebeck)), k_zero_field, temperature)
    return sigma_bar, seebeck_bar * _UV_PER_V, kappa_bar


def boltzwann_symmetric(columns: Sequence[float]) -> np.ndarray:
    """The 3x3 tensor from the six BoltzWann columns (xx, xy, yy, xz, yz, zz).

    _elcond.dat, _sigmas.dat and _kappa.dat use this packed order
    (boltzwann.F90:408-413,480-486, column headers at 638,651,680). It is not
    Voigt order.
    """
    xx, xy, yy, xz, yz, zz = (float(c) for c in columns)
    return np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])


def boltzwann_seebeck(columns: Sequence[float]) -> np.ndarray:
    """The 3x3 Seebeck matrix from the nine _seebeck.dat columns, row by row.

    The order is xx, xy, xz, yx, yy, yz, zx, zy, zz (boltzwann.F90:497-503,665).
    """
    return np.asarray([float(c) for c in columns]).reshape(3, 3)


def boltzwann_mean_window(elcond: Sequence[float], sigmas: Sequence[float],
                          kappa: Sequence[float], temperature: float, *,
                          boltz_2d_dir: str) -> tuple[float, float, float]:
    """The served triple (S/m, muV/K, W/(m K)) from one (mu, T) row of BoltzWann output.

    elcond, sigmas and kappa are the six tensor columns of _elcond.dat,
    _sigmas.dat and _kappa.dat, without the Mu and Temp columns.
    tr(sigma S) = -tr(X) with X from _sigmas.dat (boltzwann.F90:496).
    boltz_2d_dir is the run's input value and has no default here: no (the
    Wannier90 default) for a bulk run, x, y or z for a 2D run
    (postw90params.md:1549-1562). Any value other than no raises ValueError,
    so a caller that does not know the flag gets no number.
    """
    if not isinstance(boltz_2d_dir, str) or boltz_2d_dir.strip().lower() != "no":
        raise ValueError(
            f"boltz_2d_dir = {boltz_2d_dir!r}: a 2D BoltzWann run is not served. Its "
            "tensors are per cell volume including the vacuum (boltzwann.F90:1088-1092), "
            "and its out-of-plane conductivity has no physical meaning.")
    sigma = boltzwann_symmetric(elcond)
    x = boltzwann_symmetric(sigmas)
    k_zero_field = boltzwann_symmetric(kappa)
    sigma_bar, seebeck_bar, kappa_bar = mean_window_triple(
        sigma, -float(np.trace(x)), k_zero_field, temperature)
    return sigma_bar, seebeck_bar * _UV_PER_V, kappa_bar


_BOLTZTRAP2_SCALES = {
    "uniform_tau": "tau0 in s",
    "uniform_lambda": "lambda0 in m",
}

# Column 3 and column 21 labels of a .condtens header (io.py:2033-2046).
_BOLTZTRAP2_HEADER_MODELS = {
    "sigma/tau0[1/(ohm*m*s)]": "uniform_tau",
    "kappae/tau0[W/(m*K*s)]": "uniform_tau",
    "sigma/lambda0[1/(ohm*m**2)]": "uniform_lambda",
    "kappae/lambda0[W/(m*2*K)]": "uniform_lambda",
    "sigma[1/(ohm*m)]": "custom_tau",
    "kappae[W/(m*K)]": "custom_tau",
}


def check_boltztrap2_output_file(path: str | Path) -> Path:
    """Return path if it is a BoltzTraP2 .condtens file, else raise ValueError.

    The .trace file holds trace/3 of S and of kappa_e (io.py:1997-2004), not
    the full tensors, so it is refused. The spin-resolved channel files
    <base>.up.condtens and <base>.dn.condtens (interface.py:407,472,487-488) hold
    one spin channel each and are refused too, as are their btp2 dope
    versions <base>.up.dope.condtens and <base>.dn.dope.condtens
    (interface.py:927-929).
    """
    path = Path(path)
    name = path.name.lower()
    if name.endswith(".trace"):
        raise ValueError(
            f"{path.name}: the BoltzTraP2 .trace file holds trace/3 of S and kappa_e "
            "(io.py:1997-2004). Use the .condtens file.")
    if not name.endswith(".condtens"):
        raise ValueError(f"{path.name}: expected a BoltzTraP2 .condtens file")
    if name.endswith((".up.condtens", ".dn.condtens", ".up.dope.condtens", ".dn.dope.condtens")):
        raise ValueError(
            f"{path.name}: a single spin channel of a spin-resolved run is not served")
    return path


def boltztrap2_condtens_row(columns: Sequence[float]
                            ) -> tuple[float, float, float, np.ndarray, np.ndarray, np.ndarray]:
    """Split one .condtens row into Ef[Ry], T[K], N and the sigma, S, kappa_e tensors.

    save_condtens writes each 3x3 tensor with ravel(order="F"), column by
    column (io.py:2060-2064), so entry (i, j) is at position i + 3 j.
    """
    values = [float(c) for c in columns]
    if len(values) != 30:
        raise ValueError(f"a .condtens row has 30 columns, got {len(values)}")
    ef_ry, temperature, n_elec = values[:3]
    sigma, seebeck, kappa = (
        np.asarray(values[3 + 9 * i:12 + 9 * i]).reshape(3, 3, order="F") for i in range(3))
    return ef_ry, temperature, n_elec, sigma, seebeck, kappa


def boltztrap2_condtens_model(header: str) -> str:
    """The scattering model named by a .condtens header line, uniform_tau or uniform_lambda.

    save_condtens labels column 3 and column 21 by the model (io.py:2033-2046).
    The custom_tau header is refused: its columns carry a factor 1e-9
    (io.py:2046) whose lifetime unit is not documented, and sigma and kappa_e
    scale with the lifetime.
    """
    found = {_BOLTZTRAP2_HEADER_MODELS[token] for token in header.split()
             if token in _BOLTZTRAP2_HEADER_MODELS}
    if len(found) != 1:
        raise ValueError(f"not a BoltzTraP2 .condtens header with one scattering model: {header!r}")
    model = found.pop()
    if model == "custom_tau":
        raise ValueError(
            "a custom_tau .condtens file is not served: its columns carry a factor 1e-9 "
            "(io.py:2046) whose lifetime unit is not documented")
    return model


def boltztrap2_mean_window(sigma, seebeck_v_per_k, kappa_e, temperature: float, *,
                           header: str, scale: float, periodic_directions: int
                           ) -> tuple[float, float, float]:
    """The served triple (S/m, muV/K, W/(m K)) from BoltzTraP2 tensors at one (mu, T).

    sigma, seebeck_v_per_k and kappa_e are the matching columns of one .condtens
    row, the calc_Onsager_coefficients tensors (bandlib.py:771-844). header is
    the file's first line, and the scattering model is read from it. scale
    multiplies sigma and kappa_e: tau0 in s under uniform_tau, lambda0 in m
    under uniform_lambda. S does not scale. periodic_directions is the number
    of periodic directions of the DFT cell and has no default here. Any value
    other than 3 raises ValueError, because BoltzTraP2 divides by the full cell
    volume (interface.py:376,630,787), vacuum included.
    K = kappa_e + T sigma S S inverts kappa = L22 - T L11 S S (bandlib.py:832-838).
    """
    if isinstance(periodic_directions, bool) or periodic_directions != 3:
        raise ValueError(
            f"periodic_directions = {periodic_directions!r}: a slab is not served. "
            "BoltzTraP2 divides by the full cell volume including the vacuum "
            "(interface.py:376,630,787).")
    scattering_model = boltztrap2_condtens_model(header)
    if not scale > 0:
        raise ValueError(
            f"scale must be {_BOLTZTRAP2_SCALES[scattering_model]} and positive, got {scale}")
    sigma = np.asarray(sigma, dtype=float) * scale
    seebeck = np.asarray(seebeck_v_per_k, dtype=float)
    kappa_e = np.asarray(kappa_e, dtype=float) * scale
    k_zero_field = amset_zero_field_k(sigma, seebeck, kappa_e, temperature)
    sigma_bar, seebeck_bar, kappa_bar = mean_window_triple(
        sigma, float(np.trace(sigma @ seebeck)), k_zero_field, temperature)
    return sigma_bar, seebeck_bar * _UV_PER_V, kappa_bar

