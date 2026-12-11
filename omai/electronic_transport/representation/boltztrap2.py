r"""BoltzTraP2 (Fourier band interpolation, Boltzmann transport) adapter specs.

Anchored in ``scans/boltztrap2.json`` (primary source:
``gitlab.com/sousaw/BoltzTraP2`` tag ``v26.11.5``, commit
``c3144856a136b707ec7e3949273ab2482af23b7f``, GPL-3.0-or-later per
``pyproject.toml:17``, ``LICENSE.txt`` and the source headers, for example
``BoltzTraP2/bandlib.py:15-18``). Reuses three existing electronic-transport
map nodes as space specs only, with zero new nodes, zero new edges and zero
map identity churn:

  Space                                       BoltzTraP2 file / anchor                          native -> served
  ------------------------------------------  ------------------------------------------------  ----------------------------
  ElectricalConductivity[carrier=electronic]  <base>.condtens sigma columns (io.py:2060-2061)   1/(ohm m s) * tau0 -> s_per_m
  SeebeckCoefficient                          <base>.condtens S columns (io.py:2062)            V/K * 1e6 -> muv_per_k
  ElectronicThermalConductivity               <base>.condtens kappae columns (io.py:2063-2064)  W/(m K s) * tau0 -> W_per_m_per_K

No operator spec is declared. The map's compute_electronic_conductivity,
compute_seebeck and compute_electronic_thermal_conductivity edges are amset's
momentum-relaxation-time solvers, with the dielectric tensor, elastic
constants and phonon frequencies as inputs
(omai/electronic_transport/operator/edges.py:132-205). btp2 integrate and
btp2 dope use none of these. They apply one uniform relaxation time or one
uniform mean free path to the interpolated bands (interface.py:1572-1591,
1637-1660, bandlib.py:284-345).

Conventions pinned by this module:
  * Served scalar. Each node is a scalar. The three nodes serve the
    mean_window triple of omai/electronic_transport/mean_window.py:
    sigma = tr(sigma)/3, S = tr(sigma S)/tr(sigma) and
    kappa_e = tr(K)/3 - T sigma S^2, recorded as the condition
    component=mean_window. It equals trace/3 of sigma, S and kappa_e only
    when S is isotropic, as in every nonmagnetic cubic crystal. amset and
    Wannier90 BoltzWann serve the same triple.
  * Input file. The triple is read from <base>.condtens (btp2 integrate,
    interface.py:653-665) or <base>.dope.condtens (btp2 dope,
    interface.py:907-919). Each row holds Ef[Ry], T[K], N[e/uc] and then the
    full sigma, S and kappa_e tensors, nine numbers each, flattened column by
    column with ravel(order="F") (io.py:2057-2064). Columns count from 0:
    sigma is 3-11, S 12-20 and kappa_e 21-29. The .trace file holds
    trace/3 of S and of kappa_e (io.py:2001-2004), which is not the triple
    unless S is isotropic. It is refused.
  * Open-circuit kappa_e. calc_Onsager_coefficients returns sigma = L11,
    S = pinv(L11) L12 and kappa = L22 - T L11 S S (bandlib.py:807-838), so
    the kappae columns are already the open-circuit tensor. The zero-field
    tensor needed by the triple is K = kappa_e + T sigma S S. S is a general
    matrix, and only tr(sigma S) enters the served S.
  * Units. L11, L12 and L22 are divided by the SI units of S/(m s), V S/(m s)
    and V J S/(m s C) (bandlib.py:807-819), so sigma is per tau0 in S/(m s)
    and kappa per tau0 in W/(m K s). S is in V/K and is served times 1e6 in
    muv_per_k.
  * Scattering model. btp2 integrate and btp2 dope offer --tau (uniform_tau,
    the default) and --lambda (uniform_lambda) only (interface.py:1572-1591,
    1637-1660). The model is read from the .condtens header, which labels
    column 3 and column 21 by it (io.py:2033-2046), not taken from the
    caller. Under uniform_tau the sigma and kappae columns are per tau0,
    in 1/(ohm m s) and W/(m K s), and are multiplied by tau0 in s. Under
    uniform_lambda they are per lambda0, in 1/(ohm m^2) and W/(m^2 K), and
    are multiplied by lambda0 in m (io.py:2039-2042). The .condtens kappae
    header there reads W/(m*2*K), a misprint of the W/(m**2*K) that the
    .trace header carries. S does not depend on tau0 or lambda0. The
    custom_tau header (io.py:2043-2046) is written only by a Python call
    after BTPDOS received a lifetime array per electron mode, one value per
    band and k point with the shape of eband (bandlib.py:315-331). Its sigma
    and kappae columns carry a factor 1e-9 (io.py:2046) whose lifetime unit
    is not documented, and both scale with the lifetime, so a custom_tau
    file is refused.
  * Volume and 2D cells. BoltzTraP2 divides the Onsager coefficients by the
    full cell volume, vuc = data.atoms.get_volume() (interface.py:376,630,787),
    and accepts 2D systems with the third lattice vector along OZ
    (fermisurface_2d.py:52-73, brillouin.py:113-117). For a slab with vacuum,
    sigma and kappa_e depend on the vacuum thickness, and the out-of-plane
    conductivity enters tr(sigma)/3. A slab is refused and not served, as a
    2D BoltzWann run is.
  * Chemical potential. Column 0 is Ef[Ry], twice the chemical potential in
    hartree (io.py:2057). btp2 integrate takes temperatures and spans the
    chemical potential. btp2 dope takes temperatures and doping levels
    (interface.py:1606-1620) and solves for the chemical potential at each.
  * Spin. The DFT readers set dosweight to 2 for a non-spin-polarised run and
    to 1 for a collinear spin-polarised or noncollinear run (for example
    dft.py:123-128). A collinear spin-polarised run is integrated over both
    channels in <base>.condtens (interface.py:318-325). With --spin-resolved, btp2 also writes one channel per
    file, <base>.up.condtens and <base>.dn.condtens, and their .dope
    versions (interface.py:407,472,487-488,927-929). A single channel is not
    the physical tensor and is not served.
  * Not served. The Hall tensor (.halltens, io.py:2070), the carrier count,
    the DOS, the heat capacity and the susceptibility of the .trace file.
    BoltzTraP2 writes no power factor or zT. The map's PowerFactor and ZT
    nodes take the served sigma and S, which carry the same component value.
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
    "chemical potential (Ef in Ry, or the doping level in cm^-3 of a btp2 dope run), "
    "the temperature T (K), the scattering model with tau0 (s) for "
    "uniform_tau or lambda0 (m) for uniform_lambda, read from the .condtens "
    "header (custom_tau is refused), the file (.condtens or .dope.condtens, "
    "never .trace or a single spin channel), a 3D-periodic cell (a slab with "
    "vacuum is refused), the BoltzTraP2 version, the interpolate options "
    "(multiplier or kpoints, emin, emax, absolute, derivatives), bins, "
    "scissor, the spin treatment of the DFT run (non-spin-polarised, "
    "collinear spin-polarised or noncollinear), and the DFT code, version, "
    "functional and k-mesh."
)


BOLTZTRAP2_ELECTRICAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    representation_name="boltztrap2",
    observable_units={"sigma": "s_per_m"},
    code_api={
        "sigma": "tr(sigma)/3 of the btp2 integrate <base>.condtens sigma tensor (BoltzTraP2/io.py:2012-2067, columns 3-11 counted from 0 in ravel order F, sigma/tau0 in 1/(ohm*m*s) times tau0 in s under the default uniform_tau), the sigma of the mean_window triple",
    },
    notes=(
        "Electronic electrical conductivity in S/m from the full sigma tensor "
        "that btp2 integrate or btp2 dope writes to <base>.condtens "
        "(BoltzTraP2/io.py:2012-2067). The served scalar is tr(sigma)/3, the "
        "sigma of the mean_window triple. Under the default uniform_tau the "
        "column is sigma/tau0 in 1/(ohm*m*s) and is multiplied by tau0 in s. "
        "Under uniform_lambda it is per lambda0 and is multiplied by lambda0 "
        "in m (io.py:2039-2042). The .trace file is not read. A single spin "
        "channel of a spin-resolved run is not served. " + CONDITIONS
    ),
)


BOLTZTRAP2_SEEBECK_COEFFICIENT = SpaceRepresentationSpec(
    space=SEEBECK_COEFFICIENT,
    representation_name="boltztrap2",
    observable_units={"S_seebeck": "muv_per_k"},
    code_api={
        "S_seebeck": "tr(sigma S)/tr(sigma) with sigma and S from the btp2 integrate <base>.condtens columns 3-11 and 12-20 counted from 0 (BoltzTraP2/io.py:2060-2062, S = pinv(L11) L12 in V/K per bandlib.py:830-831, times 1e6 -> uV/K), the S of the mean_window triple",
    },
    notes=(
        "Seebeck coefficient from the full tensors of <base>.condtens. "
        "BoltzTraP2 computes S = pinv(L11) L12 (BoltzTraP2/bandlib.py:830-831), "
        "a general 3x3 matrix in V/K. The served scalar is the S of the "
        "mean_window triple, tr(sigma S)/tr(sigma), multiplied by 1e6 when "
        "served in muv_per_k. It equals tr(S)/3, the .trace column, when S or "
        "sigma is isotropic and in general differs from it when S is "
        "anisotropic. S does not depend on tau0 or lambda0. A single spin "
        "channel of a spin-resolved run is not served. " + CONDITIONS
    ),
)


BOLTZTRAP2_ELECTRONIC_THERMAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRONIC_THERMAL_CONDUCTIVITY,
    representation_name="boltztrap2",
    observable_units={"kappa_e": "W_per_m_per_K"},
    code_api={
        "kappa_e": "tr(K)/3 - T * sigma * S^2 with K = kappa_e + T * sigma * S * S rebuilt from the btp2 integrate <base>.condtens tensors (BoltzTraP2/io.py:2060-2064, kappa = L22 - T * L11 * S * S per bandlib.py:832-838, kappae/tau0 in W/(m*K*s) times tau0 in s under uniform_tau), the kappa_e of the mean_window triple",
    },
    notes=(
        "Open-circuit (J = 0) electronic thermal conductivity in W/(m*K). "
        "BoltzTraP2 writes the open-circuit tensor kappa = L22 - T L11 S S "
        "(BoltzTraP2/bandlib.py:832-838) to <base>.condtens. The zero-field "
        "tensor is K = kappa_e + T sigma S S. The served scalar is the kappa_e "
        "of the mean_window triple, tr(K)/3 - T sigma S^2, with sigma and S "
        "the mean_window values. It is the open-circuit conductivity of the "
        "direction-mean transport window and equals tr(kappa_e)/3, the .trace "
        "column, only when S is isotropic. Under the default uniform_tau the "
        "column is kappae/tau0 in W/(m*K*s) and is multiplied by tau0 in s. "
        "A single spin channel of a spin-resolved run is not served. "
        + CONDITIONS
    ),
)
