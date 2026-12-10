r"""Wannier90 / postw90 BoltzWann electronic transport adapter specs.

Anchored in ``scans/wannier90.json`` (primary source:
``wannier-developers/wannier90`` release ``v4.0.4``, commit
``3738c0cc953e177a495ea5001ff0f098097712fc``, LGPL-2.1-or-later per
``CITATION.cff:16``, ``LICENSE``, ``README.md:46,107``, and
``src/postw90/boltzwann.F90:7-8``). Reuses three existing electronic-transport
map nodes plus three operator specs with zero new nodes and zero map identity
churn:

  operator Space                              Wannier90 BoltzWann file / anchor             native -> served
  ------------------------------------------  --------------------------------------------  --------------------
  ElectricalConductivity[carrier=electronic]  seedname_elcond.dat (boltzwann.F90:635-641)   1/Ohm/m -> s_per_m
  SeebeckCoefficient                          seedname_seebeck.dat (boltzwann.F90:661-668)  V/K -> muv_per_k
  ElectronicThermalConductivity               kappa = K - S*sigma*S*T (boltzwann.md:60-71)  W/(m*K) -> W_per_m_per_K

Convention traps pinned by this module:
  * Onsager K vs open-circuit kappa_e: seedname_kappa.dat (boltzwann.F90:675-683)
    prints the zero-electric-field Onsager tensor K in W/(m*K), NOT the
    open-circuit (J = 0) electronic thermal conductivity. Per
    docs/docs/user_guide/postw90/boltzwann.md:60-71, kappa_e = K - S * sigma * S * T
    must be assembled from _kappa.dat, _seebeck.dat, and _elcond.dat (or
    _sigmas.dat, boltzwann.F90:650).
  * Component ordering trap: _elcond.dat and _kappa.dat write 6 symmetric
    components in order (xx, xy, yy, xz, yz, zz) (boltzwann.F90:638,680), which
    is NOT ASE/LAMMPS Voigt order. _seebeck.dat writes all 9 components of the
    generally asymmetric 3x3 matrix (xx, xy, xz, yx, yy, yz, zx, zy, zz)
    (boltzwann.F90:621,665).
  * Seebeck unit scale: _seebeck.dat writes SI V/K (boltzwann.F90:663),
    multiplied by 1e6 when served in muv_per_k (matching amset).
  * Constant relaxation time tau: BoltzWann uses boltz_relax_time (fs); record
    tau, boltz_kmesh, and chemical potential mu (eV) / temperature T (K).
"""

from __future__ import annotations

from omai.electronic_transport.operator.edges import (
    compute_electronic_conductivity,
    compute_electronic_thermal_conductivity,
    compute_seebeck,
)
from omai.electronic_transport.operator.nodes import (
    ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    ELECTRONIC_THERMAL_CONDUCTIVITY,
    SEEBECK_COEFFICIENT,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


WANNIER90_ELECTRICAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    representation_name="wannier90",
    observable_units={"sigma": "s_per_m"},
    code_api={
        "sigma": "postw90 BoltzWann seedname_elcond.dat (src/postw90/boltzwann.F90:635-641; SI 1/Ohm/m = S/m; 6 components xx, xy, yy, xz, yz, zz vs Mu(eV), Temp(K))",
    },
    notes=(
        "Electronic electrical conductivity tensor in SI units (1/(Ohm*m) = S/m) "
        "written to seedname_elcond.dat by postw90 BoltzWann "
        "(src/postw90/boltzwann.F90:635-641). ORDER TRAP: columns are "
        "(Mu(eV), Temp(K), xx, xy, yy, xz, yz, zz), not Voigt order. Scales "
        "linearly with boltz_relax_time tau; record tau, mu, T, and boltz_kmesh."
    ),
)


WANNIER90_SEEBECK_COEFFICIENT = SpaceRepresentationSpec(
    space=SEEBECK_COEFFICIENT,
    representation_name="wannier90",
    observable_units={"S_seebeck": "muv_per_k"},
    code_api={
        "S_seebeck": "postw90 BoltzWann seedname_seebeck.dat (src/postw90/boltzwann.F90:621,661-668; SI V/K * 1e6 -> uV/K; full 9 components xx, xy, xz, yx, yy, yz, zx, zy, zz)",
    },
    notes=(
        "Seebeck tensor written in SI V/K to seedname_seebeck.dat "
        "(src/postw90/boltzwann.F90:661-668), multiplied by 1e6 when served in "
        "muv_per_k. MATRIX TRAP: Seebeck is a full 9-component asymmetric "
        "matrix (xx, xy, xz, yx, yy, yz, zx, zy, zz; boltzwann.F90:621,665) and "
        "is set to zero when sigma is singular (boltzwann.md:220)."
    ),
)


WANNIER90_ELECTRONIC_THERMAL_CONDUCTIVITY = SpaceRepresentationSpec(
    space=ELECTRONIC_THERMAL_CONDUCTIVITY,
    representation_name="wannier90",
    observable_units={"kappa_e": "W_per_m_per_K"},
    code_api={
        "kappa_e": "kappa_e = K - S * sigma * S * T assembled from postw90 seedname_kappa.dat, seedname_seebeck.dat, and seedname_elcond.dat (or _sigmas.dat) per docs/docs/user_guide/postw90/boltzwann.md:60-71 and boltzwann.F90:675-683 (W/(m*K))",
    },
    notes=(
        "Open-circuit (J = 0) electronic thermal conductivity kappa_e in "
        "W/(m*K). ONSAGER TRAP: seedname_kappa.dat (boltzwann.F90:675-683) "
        "writes the zero-electric-field Onsager tensor K (columns xx, xy, yy, "
        "xz, yz, zz), NOT open-circuit kappa_e. Per "
        "docs/docs/user_guide/postw90/boltzwann.md:60-71, subtract S * sigma * "
        "S * T (using _seebeck.dat and _elcond.dat or _sigmas.dat) to obtain "
        "kappa_e."
    ),
)


WANNIER90_COMPUTE_ELECTRICAL_CONDUCTIVITY = OperatorRepresentationSpec(
    operator=compute_electronic_conductivity,
    representation_name="wannier90",
    discretization_choices={
        "wannier_basis": "Number of Wannier functions num_wann, disentanglement windows, and parent DFT k-mesh.",
        "boltz_kmesh_and_tau": "BoltzWann interpolation k-mesh boltz_kmesh, constant relaxation time boltz_relax_time (fs), and TDF energy step.",
    },
    notes="Boltzmann transport electrical conductivity over Wannier-interpolated bands via postw90.x BoltzWann.",
)


WANNIER90_COMPUTE_SEEBECK = OperatorRepresentationSpec(
    operator=compute_seebeck,
    representation_name="wannier90",
    discretization_choices={
        "wannier_basis": "num_wann, disentanglement windows, and parent DFT functional.",
        "boltz_kmesh_and_mu_T": "boltz_kmesh, chemical potential grid boltz_mu_min/max/step (eV), and temperature grid boltz_temp_min/max/step (K).",
    },
    notes="Boltzmann transport Seebeck tensor via postw90.x BoltzWann (tau cancels under constant-relaxation-time approximation).",
)


WANNIER90_COMPUTE_ELECTRONIC_THERMAL_CONDUCTIVITY = OperatorRepresentationSpec(
    operator=compute_electronic_thermal_conductivity,
    representation_name="wannier90",
    discretization_choices={
        "wannier_basis_and_tau": "num_wann, boltz_kmesh, and boltz_relax_time (fs).",
        "onsager_reduction": "Open-circuit reduction kappa_e = K - S * sigma * S * T per boltzwann.md:66.",
    },
    notes="Open-circuit electronic thermal conductivity derived from postw90.x BoltzWann K, sigma, and S tensors.",
)
