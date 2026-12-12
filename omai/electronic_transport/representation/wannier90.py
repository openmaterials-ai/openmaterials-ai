r"""Wannier90 / postw90 BoltzWann electronic transport adapter specs.

Anchored in ``scans/wannier90.json`` (primary source:
``wannier-developers/wannier90`` release ``v4.0.4``, commit
``3738c0cc953e177a495ea5001ff0f098097712fc``, LGPL-2.1-or-later per
``CITATION.cff:16``, ``LICENSE``, ``README.md:46,107``, and
``src/postw90/boltzwann.F90:5-9``). Reuses three existing electronic-transport
map nodes as space specs only, with zero new nodes, zero new edges and zero
map identity churn:

  Space                                       Wannier90 BoltzWann file / anchor                  native -> served
  ------------------------------------------  -------------------------------------------------  --------------------
  ElectricalConductivity[carrier=electronic]  seedname_elcond.dat (boltzwann.F90:635-641)        1/Ohm/m -> s_per_m
  SeebeckCoefficient                          seedname_sigmas.dat, _elcond.dat (F90:648-657)     V/K -> muv_per_k
  ElectronicThermalConductivity               seedname_kappa.dat, _sigmas.dat, _elcond.dat       W/(m*K) -> W_per_m_per_K

No operator spec is declared. The map's compute_electronic_conductivity,
compute_seebeck and compute_electronic_thermal_conductivity edges are amset's
momentum-relaxation-time solvers, with the dielectric tensor, elastic
constants and phonon frequencies as inputs and BoltzTraP2 interpolation
(omai/electronic_transport/operator/edges.py:132-205). BoltzWann uses none of
these. It applies one constant relaxation time to Wannier-interpolated bands
(boltzwann.F90:1493-1495).

Conventions pinned by this module:
  * Served scalar. Each node is a scalar. The three nodes serve the
    mean_window triple of omai/electronic_transport/mean_window.py:
    sigma = tr(sigma)/3, S = tr(sigma S)/tr(sigma) and
    kappa_e = tr(K)/3 - T sigma S^2. It is the Onsager triple of the
    direction-mean transport window, recorded as the condition
    component=mean_window. It equals trace/3 of sigma, S and the open-circuit
    kappa_e only when S is isotropic, as in every nonmagnetic cubic crystal.
    amset serves the same triple from its JSON tensors.
  * Inputs of the triple. sigma comes from _elcond.dat and K from
    _kappa.dat. tr(sigma S) is -tr(X), with X from _sigmas.dat. BoltzWann
    integrates X = int TDF (-df/dE) (E - mu) dE/T without the electron-charge
    sign (boltzwann.F90:479,555) and writes S = -sigma^-1 X
    (boltzwann.F90:495-496), so sigma S = -X wherever det sigma > 0. Where
    det sigma = 0 the code sets sigma^-1 to zero and writes S = 0
    (boltzwann.F90:459-464), while X stays valid. So _seebeck.dat is not
    read for the triple.
  * Open-circuit kappa_e. seedname_kappa.dat (boltzwann.F90:675-683) holds
    the zero-field tensor K in W/(m K). It is not the open-circuit (J = 0)
    electronic thermal conductivity. With J = sigma (E - S grad T) and
    J_Q = T sigma S E - K grad T (boltzwann.md:45-53), J = 0 gives the full
    tensor K - T sigma S S. It equals K - T S^T sigma S = K - T X sigma^-1 X,
    because sigma S = -X is symmetric. boltzwann.md:66-67 writes
    K - S sigma S T, which differs for a general S. The scalar
    kappa_e = tr(K)/3 - T sigma S^2 needs none of these products.
  * Component order. _elcond.dat and _kappa.dat write the 6 symmetric
    components as (xx, xy, yy, xz, yz, zz) (boltzwann.F90:638,680), which is
    not Voigt order. _seebeck.dat writes all 9 components of the general
    3x3 matrix row by row as (xx, xy, xz, yx, yy, yz, zx, zy, zz)
    (boltzwann.F90:497-503,665).
  * Seebeck units. _seebeck.dat is in V/K (boltzwann.F90:663) and
    _sigmas.dat in A/(m K) (boltzwann.F90:650). The served S is
    -tr(X)/tr(sigma) in V/K times 1e6 in muv_per_k, as for amset. Where det
    sigma = 0 the code writes S = 0 and issues a warning
    (boltzwann.md:220-223). That zero is a placeholder, not a result, and is
    not served.
  * Constant relaxation time. The transport distribution is multiplied by
    boltz_relax_time in fs (boltzwann.F90:1495, default 10 fs,
    postw90params.md:1564-1569). sigma, X, K and kappa_e scale linearly with
    tau, and S does not.
  * Spin. The transport distribution is multiplied by num_elec_per_state,
    2 when spinors = false and 1 when spinors = true (boltzwann.F90:1318-1319,
    1390,1446-1458). A collinear spin-polarised run is two separate spin
    channel Wannierisations, each with the factor 2. A value from one channel
    is not the physical tensor and is not served.
  * Volume and 2D cells. The transport distribution is divided by the cell
    volume (boltzwann.F90:1088-1092), so for a 2D system with vacuum sigma
    and K depend on the vacuum thickness. boltz_2d_dir names the
    non-periodic direction, and S then uses the in-plane 2x2 inverse of
    sigma (boltzwann.F90:416-458, boltzwann.md:17-24). A run with
    boltz_2d_dir set to x, y or z is refused and not served. Its
    out-of-plane conductivity has no physical meaning, and the per-volume
    normalisation includes the vacuum, so neither a three-direction nor an
    in-plane mean is a bulk value on these nodes.
  * TDF smearing. boltz_tdf_smr_fixed_en_width defaults to 0 eV, and a width
    below twice boltz_tdf_energy_step leaves the TDF unsmeared
    (postw90params.md:1619-1634).
  * Band shifts. boltz_bandshift applies a rigid shift to the conduction
    bands after interpolation, and scissors_shift applies one before
    (postw90params.md:1694-1702). Either changes every served value.
"""

from __future__ import annotations

from omai.electronic_transport.operator.nodes import (
    ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    ELECTRONIC_THERMAL_CONDUCTIVITY,
    SEEBECK_COEFFICIENT,
)
from omai.representation.adapter import SpaceRepresentationSpec


# One condition set for all three nodes. A key left out lets two different
# runs group together in cross-code comparison.
CONDITIONS = (
    "Each served value records the reduction (component=mean_window), the "
    "chemical potential mu (eV), the temperature T (K), boltz_relax_time (fs), "
    "boltz_kmesh or boltz_kmesh_spacing, boltz_tdf_energy_step, "
    "boltz_tdf_smr_type, boltz_tdf_smr_fixed_en_width, spinors, boltz_2d_dir "
    "(must be no: a run with x, y or z is refused), boltz_bandshift "
    "(firstband and energyshift) or scissors_shift with num_valence_bands, "
    "num_wann, the dis_win and dis_froz windows, and the DFT code, version, "
    "functional and k-mesh."
)


WANNIER90_ELECTRICAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    representation_name="wannier90",
    observable_units={"sigma": "s_per_m"},
    code_api={
        "sigma": "tr(sigma)/3 of the postw90 BoltzWann seedname_elcond.dat tensor (src/postw90/boltzwann.F90:635-641, SI 1/Ohm/m = S/m, 6 components xx, xy, yy, xz, yz, zz vs Mu(eV), Temp(K)), the sigma of the mean_window triple",
    },
    notes=(
        "Electronic electrical conductivity in SI units (1/(Ohm*m) = S/m) "
        "written to seedname_elcond.dat by postw90 BoltzWann "
        "(src/postw90/boltzwann.F90:635-641). The columns are "
        "(Mu(eV), Temp(K), xx, xy, yy, xz, yz, zz), which is not Voigt order. "
        "The served scalar is tr(sigma)/3, the sigma of the mean_window "
        "triple. sigma scales linearly "
        "with boltz_relax_time tau in fs (boltzwann.F90:1495). It is per cell "
        "volume (boltzwann.F90:1088-1092), so a 2D cell with vacuum gives a "
        "value that depends on the vacuum thickness. A 2D run (boltz_2d_dir "
        "x, y or z) is not served. The transport "
        "distribution carries a spin factor of 2 when spinors = false and 1 "
        "when spinors = true (boltzwann.F90:1318-1319,1390,1446-1458). A "
        "single spin channel of a collinear spin-polarised run is not served. "
        + CONDITIONS
    ),
)


WANNIER90_SEEBECK_COEFFICIENT = SpaceRepresentationSpec(
    space=SEEBECK_COEFFICIENT,
    representation_name="wannier90",
    observable_units={"S_seebeck": "muv_per_k"},
    code_api={
        "S_seebeck": "-tr(X)/tr(sigma) with X = -sigma S from postw90 BoltzWann seedname_sigmas.dat and sigma from seedname_elcond.dat (src/postw90/boltzwann.F90:479,495-496,635-657, SI V/K * 1e6 -> uV/K), the S of the mean_window triple",
    },
    notes=(
        "Seebeck tensor written in SI V/K to seedname_seebeck.dat "
        "(src/postw90/boltzwann.F90:661-668). It is a general 3x3 matrix, "
        "S = -sigma^-1 X (boltzwann.F90:490-496), written row by row "
        "(boltzwann.F90:497-503). The served scalar is the S of the "
        "mean_window triple, tr(sigma S)/tr(sigma) = -tr(X)/tr(sigma), with X "
        "from seedname_sigmas.dat (boltzwann.F90:648-657), multiplied by 1e6 "
        "when served in muv_per_k. It equals tr(S)/3 when S or sigma is "
        "isotropic and in general differs from it when S is anisotropic. "
        "Where det sigma = 0 the code writes S = 0 and issues a "
        "warning (boltzwann.md:220-223). That zero is a placeholder and is not "
        "served, and the triple does not read it. "
        "S does not depend on tau. For a 2D system S uses the in-plane 2x2 "
        "inverse of sigma selected by boltz_2d_dir (boltzwann.F90:416-458). "
        "A 2D run is not served. "
        "A single spin channel of a collinear spin-polarised run is not "
        "served. " + CONDITIONS
    ),
)


WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRONIC_THERMAL_CONDUCTIVITY,
    representation_name="wannier90",
    observable_units={"kappa_e": "W_per_m_per_K"},
    code_api={
        "kappa_e": "tr(K)/3 - T * sigma * S^2, the mean_window value of the open-circuit K - T * S^T * sigma * S, with K from postw90 seedname_kappa.dat and the mean_window sigma and S from seedname_elcond.dat and seedname_sigmas.dat (boltzwann.md:45-71, boltzwann.F90:635-657,675-683, W/(m*K))",
    },
    notes=(
        "Open-circuit (J = 0) electronic thermal conductivity in W/(m*K). "
        "seedname_kappa.dat (boltzwann.F90:675-683) writes the zero-field "
        "tensor K (columns xx, xy, yy, xz, yz, zz), which is not the "
        "open-circuit kappa_e. From J = sigma (E - S grad T) and J_Q = T sigma "
        "S E - K grad T (boltzwann.md:45-53), J = 0 gives kappa_e = K - T S^T "
        "sigma S as a full tensor. The served scalar is the kappa_e of the "
        "mean_window triple, tr(K)/3 - T sigma S^2, with sigma = tr(sigma)/3 "
        "and S = -tr(X)/tr(sigma) from _sigmas.dat (boltzwann.F90:479,496,555). "
        "It is the open-circuit conductivity of the direction-mean transport "
        "window. It is not trace/3 of the open-circuit tensor unless S is "
        "isotropic. K and kappa_e scale "
        "linearly with tau (boltzwann.F90:1495). A single spin channel of a "
        "collinear spin-polarised run is not served. " + CONDITIONS
    ),
)
