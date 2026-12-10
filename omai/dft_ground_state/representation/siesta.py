r"""SIESTA (numerical atomic-orbital Kohn-Sham DFT) adapter specs.

Anchored in ``scans/siesta.json`` (primary source:
``gitlab.com/siesta-project/siesta`` tag ``5.4.2``, commit
``e486d12067b96ff688179f0496d0ec21b6fae0ab``, GPL-3.0-only per ``COPYING`` and
``Src/siesta.F:3-5``). Reuses four existing map nodes across Sources and Ground
state plus three ground-state operator specs with zero new nodes and zero map
identity churn:

  operator Space   SIESTA input / output anchor                                   native -> served
  ---------------  -------------------------------------------------------------  --------------------
  Structure        .fdf LatticeConstant + LatticeVectors + AtomicCoordinates      Angstrom -> opaque
  TotalEnergy      stdout 'siesta: Total =' (Src/write_subs.F:627)                eV -> eV
  Forces           stdout 'siesta: Atomic forces (eV/Ang):' (write_subs.F:781)    eV/A -> eV/A
  Stress           stdout 'siesta: Stress tensor (static) (eV/Ang**3):' (:149)    tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Stress sign. Src/write_subs.F prints 'siesta: Stress tensor (static)
    (eV/Ang**3):' as stress * Ang**3 / eV and sets the pressure to
    Psol = -((stress(1,1) + stress(2,2) + stress(3,3))/3.0_dp)
    (lines 149-153 and 228-252). The printed stress is therefore
    tensile-positive, as in ASE and opposite to QE, VASP and DFTB+. The map's
    Stress is compression-positive, so the served value is the printed stress
    times -1.
  * Ionic kinetic energy. The printed 'Total', 'Etot' and 'FreeEng' all
    include Ekinion (write_subs.F:360-361,625-627). Ekinion is zero in a
    static or relaxation run. In molecular dynamics, subtract the printed
    'Ekinion' to get the potential energy.
  * Pseudopotentials and basis. Provenance records the norm-conserving
    pseudopotential files (.psf or .psml) with their SHA-256, the matching
    XC.functional and XC.authors, PAO.BasisSize (SZ, DZ, DZP) and
    MeshCutoff (Ry).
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


SIESTA_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="siesta",
    code_api={
        "structure": "input.fdf LatticeConstant, LatticeVectors, ChemicalSpeciesLabel, and AtomicCoordinatesAndAtomicSpecies",
    },
    notes=(
        "Periodic atomic structure specified in SIESTA Flexible Data Format "
        "(.fdf). Provenance records the norm-conserving pseudopotential files "
        "(.psf or .psml), SHA-256 checksums, XC.functional/XC.authors, and "
        "PAO.BasisSize."
    ),
)


SIESTA_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="siesta",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "stdout 'siesta: Total =' scalar ((Etot + Ekinion)/eV, Src/write_subs.F:627) minus 'siesta: Ekinion =' (write_subs.F:625), eV per cell",
    },
    notes=(
        "Converged Kohn-Sham total energy per simulation cell in eV. SIESTA "
        "prints 'siesta: Total =' as (Etot + Ekinion)/eV (Src/write_subs.F:627). "
        "Ekinion, the ionic kinetic energy, is zero in static and relaxation "
        "runs and is printed on line 625 for subtraction in MD. The value "
        "depends on the pseudopotentials and the numerical atomic orbital "
        "basis. Never subtract energies from different pseudopotentials or "
        "codes."
    ),
)


SIESTA_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="siesta",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "stdout 'siesta: Atomic forces (eV/Ang):' block (Src/write_subs.F:781,818), eV/A",
    },
    notes=(
        "Per-atom Cartesian forces printed directly in eV/Ang under "
        "'siesta: Atomic forces (eV/Ang):' (Src/write_subs.F:781,818)."
    ),
)


SIESTA_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="siesta",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "stdout 'siesta: Stress tensor (static) (eV/Ang**3):' 3x3 block (Src/write_subs.F:149-153,228-252, tensile-positive since Psol = -Tr(stress)/3 at lines 151,251, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3. Src/write_subs.F:149-153 "
        "and 228-252 print 'siesta: Stress tensor (static) (eV/Ang**3):' and "
        "compute static pressure as Psol = -((stress(1,1) + stress(2,2) + "
        "stress(3,3))/3.0_dp) (lines 151, 251). Therefore SIESTA's printed "
        "stress tensor is tensile-positive. The map's Stress is "
        "compression-positive, so the served value is the printed stress "
        "times -1."
    ),
)


SIESTA_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="siesta",
    discretization_choices={
        "basis_and_mesh": "PAO.BasisSize (e.g. DZP), PAO.EnergyShift, and real-space MeshCutoff (Ry).",
        "xc_and_pseudopotentials": "XC.functional, XC.authors, and matched norm-conserving .psf / .psml files.",
        "kpoints_and_scf": "kgrid_Monkhorst_Pack, ElectronicTemperature, and DM.Tolerance.",
    },
    notes="Numerical atomic-orbital Kohn-Sham ground-state SCF solve via standalone siesta.",
)


SIESTA_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="siesta",
    discretization_choices={
        "mesh_cutoff_and_dm_tol": "MeshCutoff (Ry) and DM.Tolerance controlling force accuracy.",
    },
    notes="Analytical Hellmann-Feynman plus Pulay Cartesian forces in siesta (eV/Ang).",
)


SIESTA_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="siesta",
    discretization_choices={
        "mesh_cutoff_and_kgrid": "MeshCutoff (Ry) and kgrid_Monkhorst_Pack controlling static stress convergence.",
    },
    notes="Analytical tensile-positive static stress tensor in siesta (negate for map compression-positive Stress).",
)
