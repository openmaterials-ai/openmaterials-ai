r"""DFTB+ (Density Functional Based Tight Binding) adapter specs.

Anchored in ``scans/dftbplus.json`` (primary source: ``dftbplus/dftbplus``
release ``26.1``, commit ``edc91a06bcd72eec31e0e4eefe375d02f7f0c546``,
LGPL-3.0-or-later per ``LICENSE:4-7``, ``CITATION.cff:15`` and ``COPYING.LESSER``). Reuses four
existing map nodes across Sources and Ground state plus three ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   DFTB+ input / output anchor                                     native -> served
  ---------------  --------------------------------------------------------------  --------------------
  Structure        dftb_in.hsd Geometry = GenFormat (S periodic / C Cartesian)     Angstrom -> opaque
  TotalEnergy      detailed.out 'Total energy' line (mainio.F90:3534,6193)         H and eV -> eV
  Forces           detailed.out 'Total Forces' block (mainio.F90:3703-3708)        Ha/bohr -> eV/A
  Stress           detailed.out 'Total stress tensor' (mainio.F90:3710-3714)       Ha/bohr^3 -> GPa

Conventions pinned by this module:
  * Stress sign. getStress (src/dftbp/dftbplus/main.F90:7567-7756) ends with
    intPressure = Tr(totalStress)/3 and totalLatDeriv = -cellVol *
    matmul(totalStress, invLatVec) (lines 7753-7754). A positive pressure
    under compression makes totalStress compression-positive, the sign of the
    map's Stress, so no negation is needed. Atomic units (Hartree/bohr^3)
    convert to GPa with au__pascal * 1e-9 (constants.F90:115-119).
  * Stress scope. DFTB+ computes stress only for a periodic run with forces,
    and not with NEGF transport, a hybrid functional or external point
    charges (src/dftbp/dftbplus/initprogram.F90:1532,1840,2178-2179).
    detailed.out prints 'Total stress tensor' only then, and not during MD
    (mainio.F90:3710-3714).
  * Energy variant. detailed.out prints four energies (mainio.F90:3534-3542):
    'Total energy' (Etotal), 'Extrapolated to 0' (Ezero), 'Total Mermin free
    energy' (Etotal - TS) and 'Force related energy' (EForceRelated, the
    Gibbs free energy, the one consistent with the forces,
    src/dftbp/dftb/energytypes.F90:126-128). TotalEnergy serves 'Total
    energy', Etotal = Eelec + Erep + eDisp + eHalogenX, with EMermin =
    Etotal - TS and Ezero = Etotal - TS/2 (src/dftbp/dftb/getenergies.F90:
    377-380). The other three are different quantities and are not
    this node. They agree with Etotal at zero electronic temperature and zero
    external pressure. The conversions are Hartree__eV = 27.2113845 and
    Bohr__AA = 0.529177249 (src/dftbp/common/constants.F90:28,34).
  * Energy reference. The SCC-DFTB energy is a tight-binding model energy
    whose reference is fixed by the Slater-Koster set, for example pbc-0-3
    or 3ob-3-1. Provenance records the set, per-species MaxAngularMomentum
    and the SHA-256 of the SK files.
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


DFTBPLUS_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="dftbplus",
    code_api={
        "structure": "dftb_in.hsd Geometry = GenFormat (periodic 'S' Cartesian or 'F' fractional Angstrom with lattice vectors)",
    },
    notes=(
        "Periodic or molecular atomic structure in DFTB+ HSD GenFormat "
        "(Angstrom coordinates and lattice vectors). Provenance records the "
        "Slater-Koster parameter set, commit SHA, and SHA-256 checksums."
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
        "Converged SCC-DFTB total energy per simulation cell, the 'Total "
        "energy' line (Etotal) printed in Hartree and eV in detailed.out "
        "(mainio.F90:3534,6193). Under finite electronic temperature "
        "detailed.out also prints 'Extrapolated to 0' (Ezero), 'Total Mermin "
        "free energy' (Etotal - TS) and 'Force related energy' (the Gibbs free "
        "energy, consistent with the forces) at mainio.F90:3535-3542. Those "
        "are different quantities and are not this node. Record the Filling "
        "temperature and any Dispersion block, since Etotal = Eelec + Erep + "
        "eDisp + eHalogenX (src/dftbp/dftb/getenergies.F90:377). "
        "It is a tight-binding model energy whose reference is fixed by the "
        "Slater-Koster set, not a DFT total energy. Never subtract energies "
        "computed with different Slater-Koster sets or codes."
    ),
)


DFTBPLUS_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="dftbplus",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "detailed.out 'Total Forces' block (-derivs in Hartree/bohr, src/dftbp/dftbplus/mainio.F90:3703-3708), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian forces printed as -derivs(:, iAt) under 'Total "
        "Forces' in detailed.out in atomic units (Hartree/bohr, "
        "mainio.F90:3703-3708, constants.F90:28,34), served in eV/A. They are "
        "the derivatives of the 'Force related energy' "
        "(src/dftbp/dftb/energytypes.F90:126-128), not of the served Etotal. "
        "The two agree at zero electronic temperature and zero external "
        "pressure."
    ),
)


DFTBPLUS_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="dftbplus",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "detailed.out 'Total stress tensor' 3x3 block in Hartree/bohr^3 (src/dftbp/dftbplus/mainio.F90:3710-3714,3794-3797, compression-positive per main.F90:7753-7754), converted to GPa without negation",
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
        "(src/dftbp/dftbplus/initprogram.F90:1532,1840,2178-2179)."
    ),
)


DFTBPLUS_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="dftbplus",
    discretization_choices={
        "slater_koster_and_max_l": (
            "Slater-Koster parameter set (e.g. pbc-0-3, 3ob-3-1) and "
            "per-species MaxAngularMomentum."
        ),
        "scc_and_kpoints": (
            "SCC = Yes with SCCTolerance, KPointsAndWeights SupercellFolding "
            "mesh, and Filling (Fermi / MethfesselPaxton) temperature."
        ),
        "dispersion_and_third_order": (
            "Optional Dispersion correction (D3/D4) and ThirdOrderFull Hubbard "
            "derivatives."
        ),
    },
    notes="SCC-DFTB periodic ground-state solve via standalone dftb+.",
)


DFTBPLUS_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="dftbplus",
    discretization_choices={
        "scc_tolerance": "SCCTolerance controlling force convergence in CalculateForces = Yes.",
    },
    notes="Analytical SCC-DFTB Cartesian forces printed under 'Total Forces' in detailed.out.",
)


DFTBPLUS_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="dftbplus",
    discretization_choices={
        "slater_koster_and_kpoints": "Slater-Koster set and k-point mesh in periodic stress evaluation.",
    },
    notes="Analytical compression-positive stress tensor in detailed.out (main.F90:7753-7754), periodic runs with forces only.",
)
