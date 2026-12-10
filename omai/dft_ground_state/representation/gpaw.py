r"""GPAW (PAW DFT in Python/ASE: plane-wave, LCAO, and finite-difference) adapter specs.

Anchored in ``scans/gpaw.json`` (primary source: ``gitlab.com/gpaw/gpaw`` tag
``26.11.0``, commit ``f32716db9aa83a2c433e150dfadf19a114a7a832``,
GPL-3.0-or-later per ``LICENSE:1-4`` and ``pyproject.toml:10``). Reuses six
existing map nodes across Sources and Ground state plus four ground-state
operator specs with zero new nodes and zero map identity churn:

  operator Space   GPAW ASE interface anchor                                      native -> served
  ---------------  -------------------------------------------------------------  --------------------
  Structure        ase.Atoms attached to gpaw.GPAW calculator                     Angstrom -> opaque
  TotalEnergy      atoms.get_potential_energy() (gpaw/new/ase_interface.py:292)   eV per cell -> eV
  Forces           atoms.get_forces() (gpaw/new/ase_interface.py:300)             eV/A -> eV/A
  Stress           atoms.get_stress() (ase_interface.py:304, pw/stress.py:20-69)  tensile eV/A^3 -> eV/A^3
  BandGap          calc.get_homo_lumo() / ase.dft.bandgap (ase_interface.py:409)  eV -> eV
  MagneticMoment   atoms.get_magnetic_moments() (gpaw/new/ase_interface.py:313)   mu_B -> mu_B

Conventions pinned by this module:
  * Energy reference. GPAW reports energies relative to the reference atoms
    of its PAW setups. calc.get_reference_energy() returns setups.Eref in eV
    (gpaw/new/ase_interface.py:492-493), the sum of the all-electron energies
    of the isolated setup atoms (gpaw/setup.py:942,1337-1341). The
    frozen-core all-electron total energy is atoms.get_potential_energy()
    plus that reference. Energy differences at fixed composition and setups do not
    depend on it.
  * Energy variant. TotalEnergy serves the default
    atoms.get_potential_energy() (force_consistent=False), results['energy'],
    the energy extrapolated to zero smearing width: the free energy plus
    the extrapolation term (gpaw/new/energies.py:47-48,
    gpaw/new/calculation.py:291-294). The free energy returned with
    force_consistent=True, results['free_energy'], is a different quantity
    and is not this node. Forces and stress follow the free energy. The two
    energies agree as the smearing width goes to zero.
  * Stress sign and mode. atoms.get_stress() returns ASE tensile-positive
    Voigt-6 stress in eV/A^3. The analytic stress is the plane-wave code in
    gpaw/new/pw/stress.py:20-69. The map's Stress is compression-positive, so
    the served value is atoms.get_stress() times -1. Only the plane-wave
    potential calculator defines stress (gpaw/new/pw/pot_calc.py:227), so
    Stress is served for PW mode only.
  * Magnetic moments. atoms.get_magnetic_moments() returns signed collinear
    site moments in mu_B (ase_interface.py:313-314). A non-collinear run
    returns vectors through get_non_collinear_magnetic_moments()
    (ase_interface.py:321-324), which this spec does not map.
  * Band gap. E_gap is ase.dft.bandgap.bandgap(calc)[0], which is 0 for a
    metal. calc.get_homo_lumo() has no metal check (gpaw/new/ibzwfs.py:599-634)
    and gives the same value only for an insulating ground state.
  * Scope. The anchors are for the new ASECalculator. gpaw.GPAW routes
    background_charge, external, xc names starting with GLLB, TB09, LCY or
    CAMY, and FD mode with EXX, PBE0 or B3LYP to the legacy
    gpaw.old.calculator.GPAW (gpaw/dft.py:1180-1209,1242-1258). Runs on that
    route are outside this spec.
  * Provenance records the setups source and version (gpaw-data or
    gpaw-setups), the setups argument with any per-element choice, the XC
    functional, spin polarization and the smearing width, because the
    reference energy depends on the setups.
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


GPAW_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="gpaw",
    code_api={
        "structure": "ase.Atoms periodic cell (Angstrom positions, cell vectors, pbc) attached to gpaw.GPAW",
    },
    notes=(
        "Periodic or molecular ase.Atoms structure passed to the GPAW ASE "
        "calculator (gpaw/new/ase_interface.py). Provenance records the "
        "setups source and version (gpaw-data or gpaw-setups), the setups "
        "argument with any per-element choice, the XC functional, spin "
        "polarization, and the basis mode (PW, FD, or LCAO)."
    ),
)


GPAW_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="gpaw",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via gpaw.GPAW (gpaw/new/ase_interface.py:292-297,366, eV per cell, relative to the PAW reference atoms)",
    },
    notes=(
        "Converged PAW Kohn-Sham energy in eV per simulation cell, relative "
        "to the reference atoms of the PAW setups "
        "(gpaw/new/ase_interface.py:292-297,366). The frozen-core "
        "all-electron total energy is this value plus "
        "calc.get_reference_energy() (ase_interface.py:492-493). E_tot is the "
        "default atoms.get_potential_energy() (force_consistent=False), "
        "results['energy'], the energy extrapolated to zero smearing width "
        "(gpaw/new/energies.py:47-48, gpaw/new/calculation.py:293-294). The "
        "free energy returned with force_consistent=True, "
        "results['free_energy'], is a different quantity and is not this "
        "node. Record the smearing width. Never subtract energies from "
        "different setups or DFT codes."
    ),
)


GPAW_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="gpaw",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via gpaw.GPAW (gpaw/new/ase_interface.py:300-301,367, eV/A)",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman plus PAW Pulay forces in eV/A "
        "returned by atoms.get_forces() (gpaw/new/ase_interface.py:300,367). "
        "The forces are consistent with the free energy "
        "(get_potential_energy(force_consistent=True)), not with the "
        "extrapolated E_tot. The two agree as the smearing width goes to zero."
    ),
)


GPAW_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="gpaw",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via gpaw.GPAW in plane-wave mode (gpaw/new/ase_interface.py:304,367 and gpaw/new/pw/stress.py:20-69, tensile-positive ASE Voigt 6-vector in eV/A^3, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy), computed in plane-wave mode by gpaw/new/pw/stress.py:20-69. "
        "ASE stress is tensile-positive. The map's Stress is "
        "compression-positive, so the served value is the GPAW value times -1. "
        "Only the plane-wave potential calculator defines stress "
        "(gpaw/new/pw/pot_calc.py:227), so Stress is served for PW mode only. "
        "FD and LCAO runs do not serve it."
    ),
)


GPAW_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="gpaw",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "ase.dft.bandgap.bandgap(calc)[0] in eV, 0 for a metal, over the IBZ k-points of the run (eigenvalues and Fermi level from get_eigenvalues, get_fermi_level, get_ibz_k_points and get_number_of_spins, gpaw/new/ase_interface.py:470,399-400,501,713)",
    },
    notes=(
        "Kohn-Sham eigenvalue band gap in eV from "
        "ase.dft.bandgap.bandgap(calc)[0], which is 0 for a metal. "
        "calc.get_homo_lumo() (LUMO - HOMO, scaled by Ha in "
        "gpaw/new/ase_interface.py:409-410) has no metal check "
        "(gpaw/new/ibzwfs.py:599-634) and gives the same value only for an "
        "insulating ground state with fixed occupations or a smearing width "
        "well below the gap. The gap is the minimum over the IBZ k-points of "
        "the run, so it is an upper bound on the KS gap when the band edges "
        "lie off the mesh. nbands must exceed the number of occupied bands, "
        "or get_homo_lumo returns LUMO = inf (ibzwfs.py:627-632). For two "
        "spin channels the gap is the minimum LUMO over spins minus the "
        "maximum HOMO (ibzwfs.py:604-608). This is the Kohn-Sham gap, not "
        "the quasiparticle GW gap."
    ),
)


GPAW_MAGNETIC_MOMENT = SpaceRepresentationSpec(
    space=MAGNETIC_MOMENT_STATE,
    representation_name="gpaw",
    observable_units={"m": "mu_B"},
    code_api={
        "m": "atoms.get_magnetic_moments() via gpaw.GPAW (gpaw/new/ase_interface.py:313-314,368, signed collinear PAW moments in mu_B)",
    },
    notes=(
        "Signed per-atom collinear magnetic moments in Bohr magnetons (mu_B) "
        "from spin-polarized GPAW calculations (gpaw/new/ase_interface.py:313-314,368). "
        "The sign carries the FM or AFM order. A non-collinear run gives "
        "vectors through get_non_collinear_magnetic_moments() "
        "(ase_interface.py:321-324), which this spec does not map."
    ),
)


GPAW_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="gpaw",
    discretization_choices={
        "mode_and_cutoff": "Basis mode PW(ecut) (eV), FD(h), or LCAO(basis), plus the setups source, version and per-element setups argument.",
        "xc_and_kpoints": "Exchange-correlation functional (xc, GPAW built-in or Libxc), Monkhorst-Pack kpts, spin polarization, and occupations smearing width.",
    },
    notes="PAW Kohn-Sham ground-state SCF solve via the new GPAW ASECalculator (CPU, or GPU with CUDA or ROCm through CuPy).",
)


GPAW_COMPUTE_FORCES_HF = OperatorRepresentationSpec(
    operator=compute_forces_hf,
    representation_name="gpaw",
    discretization_choices={
        "mode_and_convergence": "PW cutoff / grid spacing and SCF density/eigenstate convergence tolerances.",
    },
    notes="Analytical PAW Cartesian forces via atoms.get_forces() in GPAW.",
)


GPAW_COMPUTE_STRESS_CELL = OperatorRepresentationSpec(
    operator=compute_stress_cell,
    representation_name="gpaw",
    discretization_choices={
        "pw_ecut": "Plane-wave mode PW(ecut) required for analytical stress (gpaw/new/pw/stress.py).",
    },
    notes="Analytical plane-wave stress tensor via atoms.get_stress() in GPAW (negate for map compression-positive Stress).",
)


GPAW_COMPUTE_BAND_GAP = OperatorRepresentationSpec(
    operator=compute_band_gap,
    representation_name="gpaw",
    discretization_choices={
        "kpts_and_nbands": "SCF or NSCF k-point grid kpts and band count nbands, which must exceed the occupied count.",
    },
    notes="Kohn-Sham eigenvalue gap from ase.dft.bandgap.bandgap(calc) over the IBZ k-points of the run, 0 for a metal.",
)
