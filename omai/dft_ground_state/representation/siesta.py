r"""SIESTA (numerical atomic-orbital Kohn-Sham DFT) adapter specs.

Anchored in ``scans/siesta.json`` (primary source:
``gitlab.com/siesta-project/siesta`` tag ``5.4.2``, commit
``e486d12067b96ff688179f0496d0ec21b6fae0ab``, GPL-3.0-only per ``COPYING`` and
``Src/siesta.F:3-5``). Reuses four existing map nodes across Sources and Ground
state plus three ground-state operator specs, and adds no node or edge:

  operator Space   SIESTA input / output anchor                                   native -> served
  ---------------  -------------------------------------------------------------  --------------------
  Structure        .fdf LatticeConstant + LatticeVectors + AtomicCoordinates      Angstrom -> opaque
  TotalEnergy      stdout 'siesta: FreeEng =' (Src/write_subs.F:361) - Ekinion    eV -> eV
  Forces           <SystemLabel>.FA (Src/write_subs.F:786, Src/iofa.f90:43-51)    eV/A -> eV/A
  Stress           stdout 'siesta: Stress tensor (static)' (write_subs.F:229-231)  tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Energy variant. The final 'Program's energy decomposition' block
    (Src/write_subs.F:337-361) prints 'siesta: Etot =' as Etot + Ekinion and
    'siesta: FreeEng =' as FreeE + Ekinion, and the 'Final energy' block
    prints 'siesta: Total =' as Etot + Ekinion (line 627).
    FreeE = Etot - kB*T*Entropy + E_bulk_bias (Src/m_energies.F90:167).
    ElectronicTemperature defaults to 300 K (Src/read_options.F90:1020) with
    Fermi-Dirac occupations (OccupationFunction FD, Src/fermid.F:426), so Etot
    and FreeE differ in a default run. The manual states that the atomic
    forces are derivatives of the free energy, not the Kohn-Sham energy
    (Docs/tex/sections/Options/Electronic_structure.tex:531-534).
    TotalEnergy serves FreeEng minus the printed Ekinion, the smeared free
    energy that the forces and stress differentiate. This is the convention
    QE, CP2K and ABINIT use on the node. 'Total' and 'Etot' are the internal
    energy at the smeared occupations and are not served. E_bulk_bias is
    nonzero only with BulkBias.V (Src/velocity_shift.F90:87-88,324,401), and
    such runs are not served.
  * Ionic kinetic energy. Ekinion is set only by the MD integrators
    (Src/siesta_move.F:230-315) and is zero in a static or relaxation run.
  * Etot contents. Etot sums the kinetic, pseudopotential, Hartree,
    exchange-correlation, DFT+U and DFT-D3 terms (Src/m_energies.F90:150-152).
    An EggBoxRemove block subtracts a fitted grid correction from Etot and
    the forces (Src/eggbox.F:95, Src/state_analysis.F:99-104,121-122). The
    conditions record both.
  * Forces. The stdout force rows print only with Write.Forces, which
    defaults to LongOutput (Src/read_options.F90:1858, write_subs.F:781-784),
    and the final 'siesta: Atomic forces' block prints only when the largest
    force exceeds MD.MaxForceTol (write_subs.F:817-822). The served forces
    come from <SystemLabel>.FA, which iofa rewrites at every geometry step in
    eV/Ang with nine significant digits (write_subs.F:786,
    Src/iofa.f90:43-51). They are the unconstrained forces of the last
    geometry. <SystemLabel>.FAC holds the constrained ones and is not served.
  * Stress sign and scope. The final block prints 'siesta: Stress tensor
    (static) (eV/Ang**3):' unconditionally as stress * Ang**3 / eV and sets
    Psol = -((stress(1,1) + stress(2,2) + stress(3,3))/3.0_dp)
    (Src/write_subs.F:229-231,251). The printed stress is therefore
    tensile-positive, opposite to QE, VASP and DFTB+. The map's Stress is
    compression-positive, so the served value is the printed stress times
    -1. The static tensor excludes the ionic kinetic stress, which only the
    'Stress tensor (total)' line adds (Src/state_analysis.F:160-171,
    write_subs.F:167-170). Stress is served only for a structure periodic
    in three dimensions. For a molecule or slab in a vacuum box it depends
    on the box.
  * Not served. TranSiesta runs (SolutionMethod transiesta) print 'ts:'
    energies and forces from the NEGF density (write_subs.F:362-371,
    917-963) and are not served.
  * Pseudopotentials and basis. SIESTA reads norm-conserving .vps, .psf or
    .psml files (Src/ncps/src/m_ncps_reader.f:53). The defaults are
    XC.functional LDA and XC.authors PZ (Src/read_xc_info.F:104-105),
    PAO.BasisSize DZP (Src/basis_specs.f:206,1508), PAO.EnergyShift 0.01 Ry
    (Src/atom.F:57), MeshCutoff 300 Ry and DM.Tolerance 1e-4
    (Src/read_options.F90:449,685), and SolutionMethod diagon
    (read_options.F90:851).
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


# One condition set for every node, so two different runs never group
# together in cross-code comparison.
CONDITIONS = (
    "Each served value records the SHA-256 of the .fdf input and of every "
    "pseudopotential file (.vps, .psf or .psml), XC.functional and "
    "XC.authors, the basis (PAO.BasisSize and PAO.EnergyShift or the "
    "PAO.Basis block), MeshCutoff, the kgrid.MonkhorstPack block (Gamma only "
    "when absent), ElectronicTemperature and OccupationFunction, Spin, "
    "DM.Tolerance, SolutionMethod, the DFTD3 switch and any EggBoxRemove "
    "block. TranSiesta and BulkBias runs are not served."
)


SIESTA_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="siesta",
    code_api={
        "structure": "input.fdf LatticeConstant, LatticeVectors, ChemicalSpeciesLabel, and AtomicCoordinatesAndAtomicSpecies",
    },
    notes=(
        "Periodic atomic structure specified in SIESTA Flexible Data Format "
        "(.fdf), with the norm-conserving pseudopotential files (.vps, .psf "
        "or .psml, Src/ncps/src/m_ncps_reader.f:53) named by "
        "ChemicalSpeciesLabel. " + CONDITIONS
    ),
)


SIESTA_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="siesta",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "last stdout 'siesta: FreeEng =' line ((FreeE + Ekinion)/eV, Src/write_subs.F:361) minus 'siesta: Ekinion =' (write_subs.F:358), eV per cell",
    },
    notes=(
        "Converged Kohn-Sham free energy per simulation cell in eV, the last "
        "'siesta: FreeEng =' line of the final energy decomposition "
        "(Src/write_subs.F:337-361) minus the printed Ekinion. FreeE = Etot "
        "- kB*T*Entropy (Src/m_energies.F90:167). The default "
        "ElectronicTemperature is 300 K with Fermi-Dirac occupations "
        "(Src/read_options.F90:1020, Src/fermid.F:426), and the forces are "
        "derivatives of this free energy "
        "(Docs/tex/sections/Options/Electronic_structure.tex:531-534). "
        "'siesta: Total =' (write_subs.F:627) and 'siesta: Etot =' print the "
        "internal energy at the smeared occupations and are not this node. "
        "Ekinion is nonzero only in MD (Src/siesta_move.F:230-315). The value "
        "depends on the pseudopotentials and the numerical atomic-orbital "
        "basis. Never subtract energies from different pseudopotentials, "
        "bases or codes. " + CONDITIONS
    ),
)


SIESTA_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="siesta",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "<SystemLabel>.FA file, one row per atom in eV/Ang written by iofa at every geometry step (Src/write_subs.F:786, Src/iofa.f90:43-51)",
    },
    notes=(
        "Per-atom Cartesian forces in eV/Ang from <SystemLabel>.FA, which "
        "iofa rewrites at every geometry step with nine significant digits "
        "(Src/write_subs.F:786, Src/iofa.f90:43-51), so the file holds the "
        "forces of the last geometry. The stdout rows print only with "
        "Write.Forces (default LongOutput, Src/read_options.F90:1858), and "
        "the final 'siesta: Atomic forces' block prints only when the "
        "largest force exceeds MD.MaxForceTol (write_subs.F:817-822), so "
        "stdout is not the source. <SystemLabel>.FAC, the constrained "
        "forces, is not served. The forces are derivatives of the free "
        "energy served on TotalEnergy "
        "(Docs/tex/sections/Options/Electronic_structure.tex:531-534). "
        + CONDITIONS
    ),
)


SIESTA_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="siesta",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "final stdout 'siesta: Stress tensor (static) (eV/Ang**3):' 3x3 block with 'siesta: ' row prefixes (Src/write_subs.F:229-231), tensile-positive since Psol = -Tr(stress)/3 (line 251), served times -1",
    },
    notes=(
        "Cell-averaged static stress in eV/A^3, compression-positive. The "
        "final block prints 'siesta: Stress tensor (static) (eV/Ang**3):' "
        "unconditionally (Src/write_subs.F:229-231) and sets Psol = "
        "-((stress(1,1) + stress(2,2) + stress(3,3))/3.0_dp) (line 251), so "
        "the printed tensor is tensile-positive and the served value is the "
        "printed tensor times -1. The static tensor excludes the ionic "
        "kinetic stress, which only 'Stress tensor (total)' adds "
        "(Src/state_analysis.F:160-171). 'Constrained stress tensor' is not "
        "served. Stress is served only for a structure periodic in three "
        "dimensions. " + CONDITIONS
    ),
)


SIESTA_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="siesta",
    discretization_choices={
        "basis_and_mesh": (
            "PAO.BasisSize (default DZP, Src/basis_specs.f:206,1508) and "
            "PAO.EnergyShift (default 0.01 Ry, Src/atom.F:57) or a PAO.Basis "
            "block, and the real-space MeshCutoff (default 300 Ry, "
            "Src/read_options.F90:449)."
        ),
        "xc_and_pseudopotentials": (
            "XC.functional and XC.authors (default LDA and PZ, "
            "Src/read_xc_info.F:104-105) with matched norm-conserving .vps, "
            ".psf or .psml files."
        ),
        "kpoints_and_occupations": (
            "kgrid.MonkhorstPack block (Gamma only when absent), "
            "ElectronicTemperature (default 300 K) and OccupationFunction "
            "(FD, MP or Cold, Src/fermid.F:426)."
        ),
        "scf_and_solver": (
            "DM.Tolerance (default 1e-4, Src/read_options.F90:685) and "
            "SolutionMethod (default diagon, read_options.F90:851)."
        ),
    },
    notes="Numerical atomic-orbital Kohn-Sham ground-state SCF solve via standalone siesta, served as the smeared free energy.",
)


SIESTA_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="siesta",
    discretization_choices={
        "mesh_cutoff_and_dm_tol": "MeshCutoff (Ry) and DM.Tolerance, which set the force accuracy.",
    },
    notes="Analytic Cartesian forces in siesta, the derivatives of the free energy, read from <SystemLabel>.FA in eV/Ang.",
)


SIESTA_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="siesta",
    discretization_choices={
        "mesh_cutoff_and_kgrid": "MeshCutoff (Ry) and the kgrid.MonkhorstPack block, which set the static stress convergence.",
    },
    notes="Analytic tensile-positive static stress tensor in siesta, negated for the map's compression-positive Stress, periodic structures only.",
)
