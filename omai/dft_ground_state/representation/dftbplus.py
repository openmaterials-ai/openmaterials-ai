r"""DFTB+ (Density Functional Based Tight Binding) adapter specs.

Anchored in ``scans/dftbplus.json`` (primary source: ``dftbplus/dftbplus``
release ``26.1``, commit ``edc91a06bcd72eec31e0e4eefe375d02f7f0c546``,
LGPL-3.0-or-later per ``LICENSE:4-7``, ``CITATION.cff:15`` and ``COPYING.LESSER``). Reuses four
existing map nodes across Sources and Ground state plus three ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   DFTB+ input / output anchor                                     native -> served
  ---------------  --------------------------------------------------------------  --------------------
  Structure        dftb_in.hsd Geometry = GenFormat (C cluster, S or F periodic)   Angstrom -> opaque
  TotalEnergy      detailed.out 'Total energy' line (mainio.F90:3534,6193)         H and eV -> eV
  Forces           detailed.out 'Total Forces' block (mainio.F90:3703-3708)        Ha/bohr -> eV/A
  Stress           detailed.out 'Total stress tensor' (mainio.F90:3709-3714)       Ha/bohr^3 -> GPa

Conventions pinned by this module:
  * Printed blocks. detailed.out prints 'Total Forces' and 'Total stress
    tensor' only with Analysis { PrintForces = Yes } (parser.F90:5700,
    initprogram.F90:2060, mainio.F90:3703,3709). The keyword was
    CalculateForces before release 24.1. A 26.1 input that still uses it
    halts unless it sets an old ParserVersion (oldcompat.F90:915-919). A
    geometry optimisation computes forces without printing them.
  * Stress sign. getStress (src/dftbp/dftbplus/main.F90:7567-7756) ends with
    intPressure = Tr(totalStress)/3 and totalLatDeriv = -cellVol *
    matmul(totalStress, invLatVec) (lines 7753-7754). A positive pressure
    under compression makes totalStress compression-positive, the sign of the
    map's Stress, so no negation is needed. Atomic units (Hartree/bohr^3)
    convert to GPa with au__pascal * 1e-9 (constants.F90:115-119).
  * Stress scope. DFTB+ computes stress only for a periodic run with forces,
    and not with NEGF transport, a hybrid functional or external point
    charges (src/dftbp/dftbplus/initprogram.F90:1532,1840,2178-2179). Stress
    is served only from a static run (writeDetailedOut4, mainio.F90:3709-3714).
    In MD, detailed.out prints a tensor that includes the ionic kinetic
    stress (main.F90:8156, writeDetailedOut5 at mainio.F90:3793-3797). That
    tensor is not served on this node.
  * Energy variant. detailed.out prints up to five energies
    (mainio.F90:3534-3546): 'Total energy' (Etotal), 'Extrapolated to 0'
    (Ezero), 'Total Mermin free energy' (EMermin), 'Force related energy'
    (EForceRelated) and, for a periodic run under external pressure, 'Gibbs
    free energy'. Etotal = Eelec + Erep + eDisp + eHalogenX, EMermin =
    Etotal - TS, Ezero = Etotal - TS/2, EGibbs = EMermin + pV and
    EForceRelated = EGibbs - N*Ef (src/dftbp/dftb/getenergies.F90:377-385).
    TotalEnergy serves Etotal. The others are different quantities and are
    not this node. The pV and N*Ef terms do not depend on the atomic
    positions, so the forces are -dEMermin/dR and match Etotal when the
    electronic temperature is zero. This is a third convention on the node:
    QE, CP2K and ABINIT serve the smeared free energy, VASP and GPAW the
    zero-smearing extrapolation, and DFTB+ the internal energy at the smeared
    occupations. The conversions are Hartree__eV = 27.2113845 and Bohr__AA =
    0.529177249 (src/dftbp/common/constants.F90:28,34).
  * Hamiltonian. 26.1 runs DFTB with a Slater-Koster set or xTB with Method
    GFN1-xTB, GFN2-xTB or IPEA1-xTB (parser.F90:1191-1205,1824-1829). The
    defaults differ: SCC is No for DFTB and Yes for xTB (parser.F90:1407,1852),
    and the electronic temperature is 0 for DFTB and 300 K for xTB
    (parser.F90:6002-6007). The conditions record the Hamiltonian, SCC and
    the Filling method and temperature.
  * Energy reference. The DFTB energy is a tight-binding model energy whose
    reference is fixed by the Slater-Koster set, for example pbc-0-3 or
    3ob-3-1. Slater-Koster sets are not part of DFTB+. They are
    downloaded from dftb.org, and DFTB+ asks users to cite each set's
    reference publication (README.rst:96-100,127-128). Provenance records the
    set name and version, per-species MaxAngularMomentum and the SHA-256 of
    the SK files.
  * Derivatives. The force and stress expressions are analytic, but by
    default the derivatives of the tabulated Slater-Koster integrals are
    finite differences (Differentiation = FiniteDiff, parser.F90:3663-3670).
"""

from __future__ import annotations

from omai.dft_ground_state.operator.edges import (
    compute_forces_hf,
    compute_stress_cell,
    solve_ground_state,
)
from omai.dft_ground_state.operator.nodes import (
    FORCES,
    STRESS,
    STRUCTURE,
    TOTAL_ENERGY,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


_PRINT_FORCES = (
    "detailed.out prints this block only with Analysis { PrintForces = Yes } "
    "(parser.F90:5700, initprogram.F90:2060), CalculateForces before 24.1."
)


DFTBPLUS_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="dftbplus",
    code_api={
        "structure": "dftb_in.hsd Geometry = GenFormat type C (cluster, Cartesian Angstrom), S (periodic, Cartesian Angstrom) or F (periodic, fractional coordinates), with lattice vectors in Angstrom",
    },
    notes=(
        "Periodic or molecular atomic structure in DFTB+ HSD GenFormat. Type "
        "C is a cluster, S and F are periodic with Cartesian Angstrom or "
        "fractional coordinates, and lattice vectors are in Angstrom. "
        "Provenance records the Slater-Koster set name, version and SHA-256 "
        "checksums."
    ),
)


DFTBPLUS_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="dftbplus",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "detailed.out 'Total energy' line in H and eV (src/dftbp/dftbplus/mainio.F90:3534,6193, Hartree__eV = 27.2113845 in constants.F90:34)",
    },
    notes=(
        "Converged DFTB or xTB total energy per simulation cell, the 'Total "
        "energy' line (Etotal) printed in Hartree and eV in detailed.out "
        "(mainio.F90:3534,6193). detailed.out can also print 'Extrapolated to "
        "0', 'Total Mermin free energy', 'Force related energy' and 'Gibbs "
        "free energy' (mainio.F90:3535-3546). Those are different quantities "
        "and are not this node. Etotal = Eelec + Erep + eDisp + eHalogenX "
        "(src/dftbp/dftb/getenergies.F90:377), so record the Filling "
        "temperature and the Dispersion model. Etotal is the internal energy "
        "at the smeared occupations, a different convention from the smeared "
        "free energy (QE, CP2K, ABINIT) and the zero-smearing extrapolation "
        "(VASP, GPAW). It is a tight-binding model energy whose reference is "
        "fixed by the Slater-Koster set or xTB method, not a DFT total energy. "
        "Never subtract energies computed with different parameter sets, "
        "Hamiltonians or codes."
    ),
)


DFTBPLUS_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="dftbplus",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "detailed.out 'Total Forces' block (-derivs in Hartree/bohr, src/dftbp/dftbplus/mainio.F90:3703-3708, needs Analysis { PrintForces = Yes }), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian forces printed as -derivs(:, iAt) under 'Total "
        "Forces' in detailed.out in Hartree/bohr only (mainio.F90:3703-3708, "
        "constants.F90:28,34), served in eV/A. " + _PRINT_FORCES + " They "
        "are the derivatives of the 'Force related energy' "
        "(src/dftbp/dftb/energytypes.F90:126-128), which equal -dEMermin/dR "
        "because the pV and N*Ef terms do not depend on the atomic positions "
        "(getenergies.F90:381-385). They match the served Etotal when the "
        "electronic temperature is zero. The force expression is analytic, "
        "with finite-difference derivatives of the Slater-Koster integrals by "
        "default (Differentiation = FiniteDiff, parser.F90:3663-3670)."
    ),
)


DFTBPLUS_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="dftbplus",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "detailed.out 'Total stress tensor' 3x3 block in Hartree/bohr^3 from a static run (src/dftbp/dftbplus/mainio.F90:3709-3714, compression-positive per main.F90:7753-7754), converted to GPa without negation",
    },
    notes=(
        "Cell-averaged stress in the pressure convention (compression-positive). "
        "src/dftbp/dftbplus/main.F90:7753-7754 defines "
        "intPressure = Tr(totalStress)/3 and totalLatDeriv = -cellVol * "
        "matmul(totalStress, invLatVec), so DFTB+ totalStress matches the map's "
        "compression-positive Stress sign directly without negation. Convert "
        "from atomic units (Hartree/bohr^3) to GPa via au__pascal * 1e-9 "
        "(src/dftbp/common/constants.F90:115-119). DFTB+ computes stress only "
        "for a periodic run with forces, and not with NEGF, a hybrid "
        "functional or external point charges "
        "(src/dftbp/dftbplus/initprogram.F90:1532,1840,2178-2179). "
        + _PRINT_FORCES
        + " Stress is served only from a static run. In MD, detailed.out "
        "prints a tensor that includes the ionic kinetic stress "
        "(main.F90:8156, mainio.F90:3793-3797), which is not this node."
    ),
)


DFTBPLUS_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="dftbplus",
    discretization_choices={
        "hamiltonian_and_method": (
            "Hamiltonian = DFTB with the Slater-Koster set name and version "
            "(e.g. pbc-0-3, 3ob-3-1) and per-species MaxAngularMomentum, or "
            "Hamiltonian = xTB with Method GFN1-xTB, GFN2-xTB or IPEA1-xTB "
            "(parser.F90:1191-1205,1824-1829)."
        ),
        "scc_and_kpoints": (
            "SCC Yes or No (default No for DFTB, Yes for xTB, parser.F90:1407,1852) "
            "with SCCTolerance, and the KPointsAndWeights mesh."
        ),
        "filling_and_temperature": (
            "Filling method (Fermi, Gaussian or MethfesselPaxton, parser.F90:2673) "
            "and Temperature, "
            "default 0 for DFTB and 300 K for xTB (parser.F90:6002-6007)."
        ),
        "dispersion_and_third_order": (
            "Dispersion model if any (SlaterKirkwood, LennardJones, DftD3, "
            "SimpleDftD3, DftD4, TS or MBD, parser.F90:4345-4368) and "
            "ThirdOrderFull Hubbard derivatives."
        ),
    },
    notes="DFTB or xTB ground-state solve via standalone dftb+, for periodic or molecular structures.",
)


DFTBPLUS_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="dftbplus",
    discretization_choices={
        "scc_tolerance": "SCCTolerance with Analysis { PrintForces = Yes }, and Differentiation (FiniteDiff by default or Richardson).",
    },
    notes="DFTB+ Cartesian forces printed under 'Total Forces' in detailed.out, from the analytic expression with finite-difference Slater-Koster integral derivatives by default.",
)


DFTBPLUS_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="dftbplus",
    discretization_choices={
        "slater_koster_and_kpoints": "Slater-Koster set or xTB method and k-point mesh in periodic stress evaluation.",
    },
    notes="Compression-positive stress tensor in detailed.out (main.F90:7753-7754), periodic static runs with PrintForces only.",
)
