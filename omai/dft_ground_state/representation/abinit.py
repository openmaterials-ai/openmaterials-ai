r"""ABINIT (plane-wave and PAW Kohn-Sham DFT) adapter specs.

Anchored in ``scans/abinit.json`` (primary source: ``abinit/abinit`` release
``10.8.3``, commit ``edbeb6602f0856ff3d74d9b7c6cec29eb01fff99``,
GPL-3.0-or-later per ``COPYING`` with a small subset of Apache-2.0 routines).
Reuses five existing map nodes across Sources and Ground state plus four
ground-state operator specs with zero new nodes and zero map identity churn:

  operator Space   ABINIT input / output anchor                                           native -> served
  ---------------  ---------------------------------------------------------------------  --------------------
  Structure        acell + rprim + xred/xcart in abinit.abi (periodic)                    Bohr -> opaque
  TotalEnergy      etotal in abinit.abo (src/98_main/abinit.F90)                          Hartree -> eV
  Forces           Cartesian forces (hartree/bohr) fcart in abinit.abo                    Hartree/Bohr -> eV/A
  Stress           Cartesian components of stress tensor (m_stress.F90:73,718)            -Ha/Bohr^3 -> GPa
  BandGap          Minimum / Fundamental gap in abinit.abo (prteig 1, insulating k-mesh)  eV -> eV

Convention traps pinned by this module:
  * TotalEnergy is printed as etotal in Hartree (1 Ha = 27.211386245988 eV,
    CODATA 2018) and is extensive per primitive cell on the chosen
    pseudopotential or PAW dataset zero. With metallic smearing (occopt >= 3),
    etotal is the smeared free energy including the entropic term.
  * Forces are printed under Cartesian forces (hartree/bohr) (1 Ha/a0 =
    51.42206747632595 eV/A).
  * Stress tensor in src/67_common/m_stress.F90:73,718 defines
    strten(i,j) = +(1/ucvol) d(Etot)/d(eps(i,j)) in hartree/bohr^3 (positive
    diagonal entries are tensile). Negating strten and multiplying by
    29421.02648438959 GPa/(Ha/Bohr^3) yields ABINIT's compression-positive
    '-Cartesian components of stress tensor (GPa)' printout
    (doc/tutorial/elastic.md:621), matching the map's Stress sign.
  * BandGap maps insulating periodic Kohn-Sham eigenvalue gaps reported in eV
    for the evaluated k-point mesh and exchange-correlation functional, not
    quasiparticle GW gaps.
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
        "E_tot": "abinit.abo 'etotal' scalar (Hartree, 1 Ha = 27.211386245988 eV), served in eV",
    },
    notes=(
        "Converged Kohn-Sham total energy per simulation cell printed as etotal "
        "in abinit.abo (Hartree, served in eV). Extensive on the chosen "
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
        "F": "abinit.abo 'Cartesian forces (hartree/bohr)' (fcart, 1 Ha/a0 = 51.42206747632595 eV/A), served in eV/A",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman forces printed in Hartree/Bohr "
        "under 'Cartesian forces (hartree/bohr)' in abinit.abo, served in eV/A."
    ),
)


ABINIT_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="abinit",
    observable_units={"sigma": "GPa"},
    code_api={
        "sigma": "abinit.abo '-Cartesian components of stress tensor (GPa)' (doc/tutorial/elastic.md:621), equal to -strten * 29421.02648438959 from src/67_common/m_stress.F90:73,718, compression-positive GPa",
    },
    notes=(
        "Cell-averaged stress in the pressure convention (minus the Cauchy "
        "stress). In src/67_common/m_stress.F90:73,718, raw strten(i,j) = "
        "+(1/ucvol) d(Etot)/d(eps(i,j)) is tensile-positive in Hartree/Bohr^3. "
        "Negating strten and multiplying by 29421.02648438959 GPa/(Ha/Bohr^3) "
        "gives ABINIT's '-Cartesian components of stress tensor (GPa)' printout, "
        "where positive diagonal entries are compressive."
    ),
)


ABINIT_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="abinit",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "abinit.abo Kohn-Sham fundamental gap in eV (prteig 1, insulating periodic cell on evaluated ngkpt mesh)",
    },
    notes=(
        "Periodic Kohn-Sham fundamental eigenvalue gap in eV reported for an "
        "insulating crystal on the evaluated k-point mesh and exchange-correlation "
        "functional. This is the Kohn-Sham gap, not the quasiparticle GW gap."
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
    notes="Analytical stress in the pressure convention (negated from raw strten in m_stress.F90:73,718).",
)


ABINIT_COMPUTE_BAND_GAP = OperatorRepresentationSpec(
    operator=compute_band_gap,
    representation_name="abinit",
    discretization_choices={
        "kpoints_and_nband": "k-point mesh ngkpt (or kptbounds path) and number of bands nband with prteig 1.",
    },
    notes="Kohn-Sham eigenvalue gap from converged periodic ABINIT eigenvalues.",
)
