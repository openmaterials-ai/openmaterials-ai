r"""CP2K (GPW and GAPW Kohn-Sham DFT) adapter specs.

Anchored in ``scans/cp2k.json`` (primary source: ``cp2k/cp2k`` release
``v2026.2``, commit ``67b5da876dd6a76b8b021d5a04d1c81ba79a4c50``,
GPL-2.0-or-later per ``LICENSE`` and ``src/start/cp2k.F`` line 5). Reuses six
existing map nodes across Sources and Ground state plus four ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   CP2K input / output anchor                                   native -> served
  ---------------  -----------------------------------------------------------  --------------------
  Structure        &SUBSYS &CELL + &COORD in cp2k.inp                           Angstrom (or Bohr)
  TotalEnergy      ENERGY| Total FORCE_EVAL (src/force_env_methods.F:390-399)   Hartree -> eV
  Forces           ATOMIC FORCES in [a.u.]                                      Hartree/Bohr -> eV/A
  Stress           STRESS| Analytical stress tensor [GPa] (virial_methods.F)    GPa (compressive +)
  BandGap          HOMO - LUMO gap [eV] (src/qs_scf_post_gpw.F:1047)            eV -> eV
  MagneticMoment   Mulliken Spin moment under UKS (population_analyses.F:572)   mu_B -> mu_B

Convention traps pinned by this module:
  * TotalEnergy is printed in Hartree (1 Ha = 27.211386245988 eV, CODATA 2018)
    and is extensive per simulation cell on a GTH pseudopotential plus Gaussian
    basis zero. Never subtract against VASP, Quantum ESPRESSO, or all-electron
    molecular energies.
  * Forces are printed in Hartree/Bohr (1 Ha/a0 = 51.42206747632595 eV/A).
  * Stress tensor in src/force_env_methods.F:929-931 and src/virial_methods.F:275-282
    defines pv_virial = -dE/d(strain) and scales by 1/V into GPa (or bar), so
    positive diagonal entries are compressive, matching the store's pressure
    convention with no sign flip.
  * BandGap from &MO_CUBES reports the Kohn-Sham HOMO-LUMO gap (eV) at the
    evaluated k-points or Gamma point, not the quasiparticle gap.
  * Per-atom MagneticMoment requires spin-polarized DFT (&DFT UKS .TRUE.) and
    population analysis (&PRINT &MULLIKEN ON or &HIRSHFELD ON).
"""

from __future__ import annotations

from omai.dft_ground_state.operator.edges import (
    compute_band_gap,
    compute_forces_hf,
    compute_stress_cell,
    solve_ground_state,
)
from omai.dft_ground_state.operator.nodes import (
    BAND_GAP,
    FORCES,
    MAGNETIC_MOMENT_STATE,
    STRESS,
    STRUCTURE,
    TOTAL_ENERGY,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


CP2K_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="cp2k",
    code_api={
        "structure": "&FORCE_EVAL &SUBSYS &CELL (ABC or A/B/C) + &COORD in cp2k.inp (Angstrom by default)",
    },
    notes=(
        "Periodic or non-periodic atomic structure supplied in &SUBSYS &CELL and "
        "&COORD blocks (Angstrom by default, or Bohr when UNIT bohr is set). "
        "Provenance records the cell vectors, fractional or Cartesian coordinates, "
        "and per-kind basis set and GTH pseudopotential assignments."
    ),
)


CP2K_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="cp2k",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "cp2k.psmp stdout 'ENERGY| Total FORCE_EVAL ( QS ) energy [hartree]' (src/force_env_methods.F:390-399), Hartree served in eV",
    },
    notes=(
        "Converged Quickstep Kohn-Sham total energy per simulation cell from "
        "src/force_env_methods.F:390-399. Native unit is Hartree "
        "(1 Ha = 27.211386245988 eV, CODATA 2018), served in eV. Extensive on "
        "the chosen GTH pseudopotential and Gaussian basis zero. Never subtract "
        "against plane-wave PAW or all-electron DFT total energies."
    ),
)


CP2K_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="cp2k",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "cp2k.psmp stdout 'ATOMIC FORCES in [a.u.]' (&FORCE_EVAL &PRINT &FORCES ON), Hartree/Bohr served in eV/A",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman plus Pulay forces printed under "
        "ATOMIC FORCES in [a.u.] (Hartree/Bohr, 1 Ha/a0 = 51.42206747632595 eV/A), "
        "served in eV/A. Requires RUN_TYPE ENERGY_FORCE (or GEO_OPT / MD) and "
        "&FORCE_EVAL &PRINT &FORCES ON."
    ),
)


CP2K_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="cp2k",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "cp2k.psmp stdout 'STRESS| Analytical stress tensor [GPa]' (src/virial_methods.F:275-282), compression-positive GPa",
    },
    notes=(
        "Cell-averaged Cauchy stress tensor printed by write_stress_tensor in "
        "src/virial_methods.F:260-295 in GPa (default unit_string). In "
        "src/force_env_methods.F:929-931, pv_virial = -dE/d(strain), so positive "
        "diagonal entries are compressive, matching the store's pressure "
        "convention with no sign flip. Requires STRESS_TENSOR ANALYTICAL (or "
        "NUMERICAL) under &FORCE_EVAL."
    ),
)


CP2K_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="cp2k",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "cp2k.psmp stdout 'HOMO - LUMO gap [eV] :' (src/qs_scf_post_gpw.F:1047) via &DFT &PRINT &MO_CUBES, eV",
    },
    notes=(
        "Kohn-Sham HOMO-LUMO eigenvalue gap printed in eV by "
        "src/qs_scf_post_gpw.F:1047 when &DFT &PRINT &MO_CUBES (with NHOMO >= 1 "
        "and NLUMO >= 1) is enabled. Zero for a metal. This is the Kohn-Sham "
        "gap for the chosen exchange-correlation functional and k-point mesh, "
        "not the quasiparticle gap."
    ),
)


CP2K_MAGNETIC_MOMENT = SpaceRepresentationSpec(
    space=MAGNETIC_MOMENT_STATE,
    representation_name="cp2k",
    observable_units={"m": "mu_B"},
    code_api={
        "m": "cp2k.psmp stdout 'Mulliken Population Analysis' Spin moment column (src/population_analyses.F:572) under &DFT UKS .TRUE., mu_B",
    },
    notes=(
        "Per-atom net spin magnetic moments (alpha minus beta electron population, "
        "in mu_B) printed by Mulliken population analysis in "
        "src/population_analyses.F:572 (or Hirshfeld analysis) when unrestricted "
        "Kohn-Sham spin polarization (&DFT UKS .TRUE.) is active. Record the "
        "population partition scheme (Mulliken or Hirshfeld) and initial "
        "multiplicity in provenance."
    ),
)


CP2K_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="cp2k",
    discretization_choices={
        "method_and_xc": "Quickstep GPW or GAPW method and exchange-correlation functional (&XC_FUNCTIONAL or Libxc).",
        "basis_and_pseudopotential": "Gaussian basis set family (for example DZVP-MOLOPT-SR-GTH) and GTH pseudopotential per atomic kind.",
        "mgrid_cutoffs": "finest plane-wave grid CUTOFF (Ry), REL_CUTOFF (Ry), and NGRIDS count.",
        "kpoints_and_scf": "Monkhorst-Pack k-point mesh (or Gamma-only), EPS_SCF (Ha), MAX_SCF, and OT or diagonalization solver.",
    },
    notes=(
        "Quickstep mixed Gaussian and plane waves (GPW/GAPW) Kohn-Sham SCF "
        "ground-state solve via cp2k.psmp on CPU or CUDA/HIP/OpenCL GPUs."
    ),
)


CP2K_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="cp2k",
    discretization_choices={
        "mgrid_cutoffs": "CUTOFF and REL_CUTOFF (Ry) controlling egg-box noise in GPW forces.",
        "eps_scf": "SCF convergence tolerance EPS_SCF (Ha) bounding force accuracy.",
    },
    notes="Analytical Hellmann-Feynman plus Pulay atomic forces in Quickstep (RUN_TYPE ENERGY_FORCE).",
)


CP2K_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="cp2k",
    discretization_choices={
        "stress_tensor_mode": "STRESS_TENSOR ANALYTICAL (or NUMERICAL) under &FORCE_EVAL.",
        "mgrid_cutoffs": "CUTOFF and REL_CUTOFF (Ry) controlling Pulay stress convergence.",
    },
    notes="Analytical (or finite-difference) Cauchy stress tensor in GPa from Quickstep virial (compression-positive).",
)


CP2K_COMPUTE_BAND_GAP = OperatorRepresentationSpec(
    operator=compute_band_gap,
    representation_name="cp2k",
    discretization_choices={
        "mo_cubes_and_kpoints": "&MO_CUBES (NHOMO, NLUMO) or &BAND_STRUCTURE k-point path with diagonalization.",
    },
    notes="Kohn-Sham HOMO-LUMO gap from converged Quickstep eigenvalues (src/qs_scf_post_gpw.F:1047).",
)
