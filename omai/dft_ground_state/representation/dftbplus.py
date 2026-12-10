r"""DFTB+ (Density Functional Based Tight Binding) adapter specs.

Anchored in ``scans/dftbplus.json`` (primary source: ``dftbplus/dftbplus``
release ``26.1``, commit ``edc91a06bcd72eec31e0e4eefe375d02f7f0c546``,
LGPL-3.0-or-later per ``CITATION.cff:15`` and ``COPYING.LESSER``). Reuses four
existing map nodes across Sources and Ground state plus three ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   DFTB+ input / output anchor                                     native -> served
  ---------------  --------------------------------------------------------------  --------------------
  Structure        dftb_in.hsd Geometry = GenFormat (S periodic / C Cartesian)     Angstrom -> opaque
  TotalEnergy      detailed.out 'Total energy' line (mainio.F90:3534,6193)         H and eV -> eV
  Forces           detailed.out 'Total Forces' block (mainio.F90:3704-3708)        Ha/bohr -> eV/A
  Stress           detailed.out 'Total stress tensor' (mainio.F90:3711-3714)       Ha/bohr^3 -> GPa

Convention traps pinned by this module:
  * Compression-positive Stress: src/dftbp/dftbplus/main.F90:7753-7754,7801
    defines intPressure = Tr(totalStress)/3 and totalLatDeriv = -cellVol *
    matmul(totalStress, invLatVec), so DFTB+ totalStress is compression-positive
    (matching the map's Stress sign directly without negation). Convert atomic
    units (Hartree/bohr^3) to GPa via au__pascal * 1e-9 (constants.F90:116-119).
  * Energy under electronic smearing: detailed.out prints both 'Total energy'
    and 'Total Mermin free energy' (Etotal - TS) plus 'Force related energy'
    (mainio.F90:3534-3542), using Hartree__eV = 27.2113845 and Bohr__AA =
    0.529177249 (src/dftbp/common/constants.F90:28,34).
  * Parameterization provenance: SCC-DFTB energies depend on the Slater-Koster
    set (for example pbc-0-3 or 3ob-3-1) and per-species MaxAngularMomentum,
    which must be recorded in provenance alongside the SK files' SHA-256 digests.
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
        "E_tot": "detailed.out 'Total energy' line in H and eV (src/dftbp/dftbplus/mainio.F90:3534,6193; Hartree__eV = 27.2113845 in constants.F90:34)",
    },
    notes=(
        "Converged SCC-DFTB total energy per simulation cell printed in both "
        "Hartree and eV in detailed.out (mainio.F90:3534,6193). Under finite "
        "electronic temperature, detailed.out also reports 'Total Mermin free "
        "energy' (Etotal - TS) and 'Force related energy' (lines 3538-3542). "
        "Never subtract energies computed with different Slater-Koster sets or "
        "DFT codes."
    ),
)


DFTBPLUS_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="dftbplus",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "detailed.out 'Total Forces' block (-derivs in Hartree/bohr, src/dftbp/dftbplus/mainio.F90:3704-3708), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian forces printed as -derivs(:, iAt) under 'Total "
        "Forces' in detailed.out in atomic units (Hartree/bohr, "
        "mainio.F90:3704-3708; constants.F90:28,34), served in eV/A."
    ),
)


DFTBPLUS_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="dftbplus",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "detailed.out 'Total stress tensor' 3x3 block in Hartree/bohr^3 (src/dftbp/dftbplus/mainio.F90:3711-3714,3794-3796; compression-positive per main.F90:7753-7754,7801), converted to GPa without negation",
    },
    notes=(
        "Cell-averaged stress in the pressure convention (compression-positive). "
        "SIGN VERIFIED: src/dftbp/dftbplus/main.F90:7753-7754,7801 defines "
        "intPressure = Tr(totalStress)/3 and totalLatDeriv = -cellVol * "
        "matmul(totalStress, invLatVec), so DFTB+ totalStress matches the map's "
        "compression-positive Stress sign directly without negation. Convert "
        "from atomic units (Hartree/bohr^3) to GPa via au__pascal * 1e-9 "
        "(src/dftbp/common/constants.F90:116-119)."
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
    notes="Analytical compression-positive stress tensor in detailed.out (main.F90:7753-7754).",
)
