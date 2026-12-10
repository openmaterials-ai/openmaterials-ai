r"""CP2K (GPW and GAPW Kohn-Sham DFT) adapter specs.

Anchored in ``scans/cp2k.json`` (primary source: ``cp2k/cp2k`` release
``v2026.2``, commit ``67b5da876dd6a76b8b021d5a04d1c81ba79a4c50``,
GPL-2.0-or-later per ``LICENSE`` and ``src/start/cp2k.F`` line 5). Reuses six
existing map nodes across Sources and Ground state plus four ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   CP2K input / output anchor                                           native -> served
  ---------------  -------------------------------------------------------------------  --------------------
  Structure        &SUBSYS &CELL + &COORD in cp2k.inp (periodic)                        Angstrom (or Bohr)
  TotalEnergy      ENERGY| Total FORCE_EVAL (src/force_env_methods.F:390-399)           Hartree -> eV
  Forces           FORCES| Atomic forces [hartree/bohr] (src/force_env_utils.F:453-538) Hartree/Bohr -> eV/A
  Stress           STRESS| Analytical stress tensor [bar|GPa] (virial_methods.F:275)    bar or GPa -> GPa
  BandGap          HOMO - LUMO gap [eV] (periodic Gamma, no smearing, qs_scf_post_gpw)  eV -> eV
  MagneticMoment   Mulliken Spin moment under UKS (population_analyses.F:572)           mu_B -> mu_B

Convention traps pinned by this module:
  * TotalEnergy is printed in Hartree (1 Ha = 27.211386245988 eV, CODATA 2018)
    and is extensive. The zero is set by the basis and the GTH pseudopotential,
    or by the all-electron GAPW setup. With smearing the ENERGY| value is the
    free energy including -TS (src/qs_ks_methods.F:1156), and a &VDW_POTENTIAL
    dispersion energy is included when set.
  * Forces on stdout (__STD_OUT__ default) are written by write_forces_to_screen
    (src/force_env_utils.F:453-538) under header 'FORCES| Atomic forces
    [hartree/bohr]' (FORCE_UNIT default hartree/bohr, 1 Ha/a0 = 51.42206747632595
    eV/A). 'ATOMIC FORCES in [a.u.]' is written only by write_forces_to_file
    (:552-620) when FILENAME points to a file.
  * Stress tensor defaults to STRESS_UNIT bar (src/input_cp2k_force_eval.F:395-399)
    and &FORCE_EVAL &PRINT &STRESS_TENSOR is off at default medium print level
    (:383-385). It prints only when forces are evaluated (force_env_methods.F:447).
    write_stress_tensor prints pv_virial/V where positive diagonal entries are
    compressive (the numerical path builds pv_virial = -dE/d(strain) at
    src/force_env_methods.F:924-934), matching the map's pressure convention
    with no sign flip.
  * BandGap from &MO_CUBES reports the Kohn-Sham HOMO-LUMO gap (eV) only for
    periodic Gamma-point runs without smearing (skipped with k-points at
    src/qs_scf_post_gpw.F:860-862,954-957 and skipped with smearing at
    :1044-1048). Under UKS it prints one gap line per spin channel (:1043-1049)
    plus the 'Lowest Eigenvalues of the unoccupied subspace spin N' block
    (make_lumo_gpw, :1269-1312), from which HOMO_s = LUMO_s - gap_s yields
    min(LUMO_a, LUMO_b) - max(HOMO_a, HOMO_b). A Gamma-point gap equals the
    BandGap node only for a supercell whose Gamma point folds both VBM and CBM
    k-points (a primitive Si cell overstates the indirect gap). Non-periodic
    (PERIODIC NONE) cells belong to HomoLumoGap rather than BandGap.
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
        "structure": "&FORCE_EVAL &SUBSYS &CELL (ABC or A/B/C, periodic) + &COORD in cp2k.inp (Angstrom by default)",
    },
    notes=(
        "Periodic atomic structure in the map's sense supplied in &SUBSYS &CELL "
        "and &COORD blocks (Angstrom by default, or Bohr when UNIT bohr is set). "
        "Runs with PERIODIC NONE are molecular rather than periodic structures. "
        "Provenance records the cell vectors, fractional or Cartesian coordinates, "
        "and per-kind basis set and GTH pseudopotential or GAPW all-electron setup."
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
        "(1 Ha = 27.211386245988 eV, CODATA 2018), served in eV. Extensive. "
        "The zero is set by the basis and the GTH pseudopotential, or by the "
        "all-electron GAPW setup. With smearing the ENERGY| value is the free "
        "energy including -TS (src/qs_ks_methods.F:1156), and a &VDW_POTENTIAL "
        "dispersion energy is included when set."
    ),
)


CP2K_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="cp2k",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "cp2k.psmp stdout 'FORCES| Atomic forces [hartree/bohr]' block (src/force_env_utils.F:453-538, write_forces_to_screen; &FORCE_EVAL &PRINT &FORCES ON, default FORCE_UNIT hartree/bohr), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman plus Pulay forces written to stdout "
        "by write_forces_to_screen (src/force_env_utils.F:453-538) under header "
        "'FORCES| Atomic forces [hartree/bohr]' when &FORCE_EVAL &PRINT &FORCES "
        "uses its default FILENAME __STD_OUT__ and FORCE_UNIT hartree/bohr "
        "(1 Ha/a0 = 51.42206747632595 eV/A). Setting FILENAME <name> routes "
        "output to write_forces_to_file (:552-620) with header 'ATOMIC FORCES "
        "in [a.u.]'. Requires RUN_TYPE ENERGY_FORCE (or GEO_OPT / MD)."
    ),
)


CP2K_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="cp2k",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "cp2k.psmp stdout 'STRESS| Analytical stress tensor [bar]' (or '[GPa]' with STRESS_UNIT GPa) via &FORCE_EVAL STRESS_TENSOR ANALYTICAL + &PRINT &STRESS_TENSOR ON + RUN_TYPE ENERGY_FORCE (src/virial_methods.F:275-282, src/input_cp2k_force_eval.F:395-399), bar * 1e-4 served in GPa",
    },
    notes=(
        "Cell-averaged stress in the pressure convention (minus the Cauchy "
        "stress) printed by write_stress_tensor (src/virial_methods.F:260-295). "
        "STRESS_UNIT defaults to bar (src/input_cp2k_force_eval.F:395-399, "
        "1 bar = 1e-4 GPa) unless STRESS_UNIT GPa is set. &FORCE_EVAL &PRINT "
        "&STRESS_TENSOR is at high print level (off by default at medium level, "
        ":383-385) and prints only when forces are computed (src/force_env_methods.F:447). "
        "Positive diagonal entries are compressive (the numerical route builds "
        "pv_virial = -dE/d(strain) at src/force_env_methods.F:924-934 and prints "
        "'STRESS| Numerical stress tensor [...]'), matching the map's Stress sign "
        "with no sign flip."
    ),
)


CP2K_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="cp2k",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "cp2k.psmp stdout 'HOMO - LUMO gap [eV] :' (src/qs_scf_post_gpw.F:1043-1049) via &DFT &PRINT &MO_CUBES (WRITE_CUBE .FALSE.) on periodic Gamma-point runs without smearing. Under UKS, pair each spin gap with 'Lowest Eigenvalues of the unoccupied subspace spin N' (src/qs_scf_post_gpw.F:1269-1312) so HOMO_s = LUMO_s - gap_s gives min(LUMO_a, LUMO_b) - max(HOMO_a, HOMO_b), or use &DFT &PRINT &MO EIGENVALUES with ADDED_MOS >= 1 (src/qs_mo_io.F:1540-1546). Units eV.",
    },
    notes=(
        "Kohn-Sham Gamma-point band gap in eV printed by src/qs_scf_post_gpw.F:1043-1049 "
        "for periodic cells without smearing when &DFT &PRINT &MO_CUBES (NHOMO >= 1, "
        "NLUMO >= 1, WRITE_CUBE .FALSE. to avoid cube I/O) is enabled. Skipped when "
        "k-points are active (:860-862, :954-957) and skipped when smearing is active "
        "(:1044-1048). Under spin-polarized UKS, each per-spin gap line reports only "
        "LUMO_s - HOMO_s, so computing min(LUMO_a, LUMO_b) - max(HOMO_a, HOMO_b) "
        "requires reading the 'Lowest Eigenvalues of the unoccupied subspace spin N' "
        "block (make_lumo_gpw, :1269-1312) and taking HOMO_s = LUMO_s - gap_s, or "
        "printing orbital energies with &DFT &PRINT &MO EIGENVALUES and SCF "
        "ADDED_MOS >= 1 (src/qs_mo_io.F:1540-1546). A Gamma-point gap equals the "
        "BandGap node only for a supercell whose Gamma point contains both the VBM "
        "and CBM k-points (a primitive Si cell overstates its indirect gap), and "
        "the supercell size rides with the provenance. Non-periodic (PERIODIC NONE) "
        "cells belong to HomoLumoGap rather than BandGap. This is the Kohn-Sham gap "
        "for the chosen functional, not the quasiparticle gap."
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
        "basis_and_pseudopotential": "Gaussian basis set family (for example DZVP-MOLOPT-SR-GTH) and GTH pseudopotential or GAPW all-electron setup per atomic kind.",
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
        "stress_tensor_mode": "STRESS_TENSOR ANALYTICAL (with &FORCE_EVAL &PRINT &STRESS_TENSOR ON and STRESS_UNIT bar or GPa).",
        "mgrid_cutoffs": "CUTOFF and REL_CUTOFF (Ry) controlling Pulay stress convergence.",
    },
    notes="Analytical stress in the pressure convention (minus the Cauchy stress) from Quickstep virial (bar default, configurable to GPa).",
)


CP2K_COMPUTE_BAND_GAP = OperatorRepresentationSpec(
    operator=compute_band_gap,
    representation_name="cp2k",
    discretization_choices={
        "mo_cubes_gamma": "Periodic Gamma-point &DFT &PRINT &MO_CUBES (NHOMO >= 1, NLUMO >= 1, WRITE_CUBE .FALSE.) without smearing, or &DFT &PRINT &MO EIGENVALUES with ADDED_MOS >= 1 for spin-resolved eigenvalues.",
    },
    notes=(
        "Kohn-Sham Gamma-point band gap from converged periodic Quickstep eigenvalues "
        "without smearing (src/qs_scf_post_gpw.F:1043-1049, :1269-1312). Equals the "
        "BandGap node only for a supercell whose Gamma point contains both the VBM "
        "and CBM k-points (a primitive Si cell overstates its indirect gap), with "
        "the supercell size recorded in provenance."
    ),
)
