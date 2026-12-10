r"""ABINIT (plane-wave and PAW Kohn-Sham DFT) adapter specs.

Anchored in ``scans/abinit.json`` (primary source: ``abinit/abinit`` release
``10.8.3``, commit ``edbeb6602f0856ff3d74d9b7c6cec29eb01fff99``,
GPL-3.0-only per ``COPYING`` lines 1-4, with a small number of routines such as
NOMAD CoE low-scaling GW and RPA under Apache-2.0).
Reuses five existing map nodes across Sources and Ground state plus four
ground-state operator specs with zero new nodes and zero map identity churn:

  operator Space   ABINIT input / output anchor                                           native -> served
  ---------------  ---------------------------------------------------------------------  --------------------
  Structure        acell + rprim + xred/xcart in abinit.abi (periodic)                    Bohr -> opaque
  TotalEnergy      etotal in abinit.abo (outvars echo and ResultsGS YAML)                 Hartree -> eV
  Forces           'cartesian forces (hartree/bohr) at end:' (m_gstate.F90:2184)          Hartree/bohr -> eV/A
  Stress           '- sigma(i j)' under '-Cartesian components of stress tensor (GPa)'    tensile GPa -> negated GPa
  BandGap          abinit log (stdout) '=== Gap info ===' / 'Fundamental gap' (per spin)  eV -> eV

Convention traps pinned by this module:
  * TotalEnergy is printed as etotal in Hartree (1 Ha = 27.211386245988 eV,
    CODATA 2018; ABINIT 10.8.3 uses CODATA 2022 Ha_eV = 27.211386245981 in
    shared/common/src/10_defs/defs_basis.F90:245 for its own eV printouts) and
    is extensive per simulation cell on the chosen pseudopotential or PAW
    dataset zero. With metallic smearing (occopt >= 3), etotal is the smeared
    free energy including the entropic term.
  * Forces are printed under 'cartesian forces (hartree/bohr) at end:' in
    abinit.abo (src/95_drive/m_gstate.F90:2184), also in the fcart outvars echo
    and ResultsGS cartesian_forces YAML (1 Ha/bohr = 51.42206747632595 eV/A,
    CODATA 2018).
  * Stress tensor in src/67_common/m_stress.F90:73,718 defines
    strten(i,j) = +(1/ucvol) d(Etot)/d(eps(i,j)) in hartree/bohr^3 (positive
    diagonal entries are tensile). src/95_drive/m_gstate.F90:2425-2439 prints
    '- sigma(i j)=' under '-Cartesian components of stress tensor (GPa)' as
    +strten * HaBohr3_GPa (tensile-positive; the leading '-' is a line prefix
    and only the bracketed Pressure = -Tr(strten)*HaBohr3_GPa/3 is
    compression-positive), with HaBohr3_GPa = 29421.01576 GPa/(Ha/bohr^3)
    (shared/common/src/10_defs/defs_basis.F90:283, CODATA 2022). The map's
    Stress is compression-positive, so the adapter negates the printed sigma
    components.
  * BandGap is printed only to the abinit log (stdout) in the '=== Gap info ==='
    block via ebands%report_gap (src/95_drive/m_gstate.F90:1470,
    src/61_occeig/m_ebands.F90:3019-3021), per spin channel, and skipped for
    metals and occopt 9. For nsppol = 2, the material gap is min over spins of
    the CBM minus max over spins of the VBM from _EIG or GSR.nc eigenvalues
    (Ha). It is the Kohn-Sham gap on the SCF k-point mesh, not a quasiparticle
    GW gap.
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
    STRESS,
    STRUCTURE,
    TOTAL_ENERGY,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


ABINIT_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="abinit",
    code_api={
        "structure": "abinit.abi periodic cell (acell in Bohr, rprim, ntypat, znucl, typat, xred/xcart)",
    },
    notes=(
        "Periodic atomic structure defined in abinit.abi by lattice scaling "
        "acell (Bohr by default), dimensionless primitive vectors rprim, "
        "atomic numbers znucl, and reduced coordinates xred (or Cartesian xcart). "
        "Provenance records the pseudopotential or PAW dataset files and SHA-256 "
        "checksums."
    ),
)


ABINIT_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="abinit",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "abinit.abo 'etotal' scalar (outvars echo and ResultsGS YAML; Hartree, 1 Ha = 27.211386245988 eV CODATA 2018), served in eV",
    },
    notes=(
        "Converged Kohn-Sham total energy per simulation cell printed as etotal "
        "in abinit.abo (Hartree, served in eV using CODATA 2018; ABINIT 10.8.3 "
        "uses CODATA 2022 Ha_eV = 27.211386245981 in defs_basis.F90:245 for "
        "its own total_energy_eV printout). Extensive on the chosen "
        "norm-conserving pseudopotential or PAW dataset zero. Under metallic "
        "smearing (occopt >= 3), etotal includes the entropic free-energy term. "
        "Never subtract against energies computed with a different pseudopotential "
        "or all-electron code."
    ),
)


ABINIT_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="abinit",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "abinit.abo 'cartesian forces (hartree/bohr) at end:' block (src/95_drive/m_gstate.F90:2184), also the fcart outvars echo and the ResultsGS cartesian_forces YAML (hartree/bohr; 1 Ha/bohr = 51.42206747632595 eV/A, CODATA 2018), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman forces printed in Hartree/bohr "
        "under 'cartesian forces (hartree/bohr) at end:' in abinit.abo "
        "(src/95_drive/m_gstate.F90:2184), also in the fcart outvars echo and "
        "ResultsGS cartesian_forces YAML, served in eV/A."
    ),
)


ABINIT_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="abinit",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "abinit.abo '- sigma(i j)' rows under '-Cartesian components of stress tensor (GPa)' (src/95_drive/m_gstate.F90:2425-2439), printed as +strten * HaBohr3_GPa (29421.01576 GPa/(Ha/bohr^3), defs_basis.F90:283, CODATA 2022) and tensile-positive; the map's sigma is the negated printed value (compression-positive GPa); the bracketed Pressure is -Tr/3",
    },
    notes=(
        "Cell-averaged stress in the pressure convention (minus the Cauchy "
        "stress). In src/67_common/m_stress.F90:73,718, raw strten(i,j) = "
        "+(1/ucvol) d(Etot)/d(eps(i,j)) is tensile-positive in Hartree/bohr^3. "
        "In src/95_drive/m_gstate.F90:2425-2439, ABINIT prints '- sigma(i j)=' "
        "under '-Cartesian components of stress tensor (GPa)' as +strten * "
        "HaBohr3_GPa (tensile-positive; the leading '-' is a line prefix, "
        "HaBohr3_GPa = 29421.01576 GPa/(Ha/bohr^3) per "
        "shared/common/src/10_defs/defs_basis.F90:283, CODATA 2022), and only "
        "the bracketed Pressure = -Tr(strten)*HaBohr3_GPa/3 is "
        "compression-positive. Negate the printed sigma tensor to match the "
        "map's compression-positive Stress."
    ),
)


ABINIT_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="abinit",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "abinit log (stdout) '=== Gap info ===' block, 'Fundamental gap    = X [eV]' per spin (src/61_occeig/m_ebands.F90:3019-3021, called from src/95_drive/m_gstate.F90:1470); for nsppol = 2 the gap is min over spins of the CBM minus max over spins of the VBM, from the _EIG file or GSR.nc eigenvalues (Ha); absent for metals and occopt 9; only k-points of the SCF mesh",
    },
    notes=(
        "Periodic Kohn-Sham fundamental eigenvalue gap in eV printed to the "
        "abinit log (stdout) per spin channel for insulating runs and absent "
        "for metals and occopt 9 (not written to abinit.abo). For nsppol = 2, "
        "compute min_spin(CBM) - max_spin(VBM) from _EIG or GSR.nc eigenvalues "
        "(Ha). Evaluated on the SCF k-point mesh and chosen exchange-correlation "
        "functional, not a quasiparticle GW gap."
    ),
)


ABINIT_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="abinit",
    discretization_choices={
        "ecut_and_pawecutdg": "Plane-wave kinetic energy cutoff ecut (Ha) and PAW fine-grid cutoff pawecutdg (Ha) when PAW is used.",
        "xc_and_pseudopotentials": "Exchange-correlation functional (ixc or Libxc) and norm-conserving or PAW pseudopotentials.",
        "kpoints_and_scf": "Monkhorst-Pack ngkpt mesh, shiftk, occopt/tsmear occupation scheme, and tolvrs/toldfe convergence tolerance.",
    },
    notes="Plane-wave / PAW Kohn-Sham ground-state SCF solve via standalone abinit.",
)


ABINIT_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="abinit",
    discretization_choices={
        "ecut": "Plane-wave cutoff ecut (Ha).",
        "tolvrs": "SCF potential residual tolerance tolvrs controlling force convergence.",
    },
    notes="Analytical Hellmann-Feynman Cartesian forces in abinit (fcart).",
)


ABINIT_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="abinit",
    discretization_choices={
        "ecut_and_optstress": "Plane-wave cutoff ecut (Ha) and optstress = 1.",
    },
    notes="Analytical stress in the pressure convention (negated from tensile-positive strten and '- sigma(i j)' GPa printout in m_stress.F90:73,718 and m_gstate.F90:2425-2439).",
)


ABINIT_COMPUTE_BAND_GAP = OperatorRepresentationSpec(
    operator=compute_band_gap,
    representation_name="abinit",
    discretization_choices={
        "kpoints_and_nband": "k-point mesh ngkpt (or kptbounds path) and number of bands nband (with _EIG or GSR.nc eigenvalues needed for nsppol = 2).",
    },
    notes="Kohn-Sham eigenvalue gap from converged periodic ABINIT eigenvalues.",
)
