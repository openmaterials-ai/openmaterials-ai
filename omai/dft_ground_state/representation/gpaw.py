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

Convention traps pinned by this module:
  * Stress sign and mode restriction: atoms.get_stress() returns ASE
    tensile-positive Voigt-6 stress in eV/A^3 (implemented for plane-wave mode
    in gpaw/new/pw/stress.py:20-69), opposite to the map's compression-positive
    Stress (-1 factor).
  * Extrapolated vs free energy: atoms.get_potential_energy(force_consistent=False)
    returns the T -> 0 extrapolated energy, whereas force_consistent=True
    returns the free energy consistent with forces and stress under smearing.
  * PAW setups provenance: record the gpaw-setups release version (for example
    gpaw-setups-24.11.0, GPL-3.0-or-later) and XC functional, because absolute
    energies depend on the PAW dataset zero.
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
        "gpaw-setups version, XC functional, and basis mode (PW, FD, or LCAO)."
    ),
)


GPAW_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="gpaw",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via gpaw.GPAW (gpaw/new/ase_interface.py:292,366; eV per cell)",
    },
    notes=(
        "Converged PAW Kohn-Sham total energy in eV per simulation cell "
        "(gpaw/new/ase_interface.py:292,366). Under finite smearing, "
        "force_consistent=False extrapolates to T -> 0 whereas "
        "force_consistent=True returns the free energy consistent with forces. "
        "Never subtract energies across different PAW setup releases or DFT codes."
    ),
)


GPAW_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="gpaw",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via gpaw.GPAW (gpaw/new/ase_interface.py:300,367; eV/A)",
    },
    notes=(
        "Per-atom Cartesian Hellmann-Feynman plus PAW Pulay forces in eV/A "
        "returned by atoms.get_forces() (gpaw/new/ase_interface.py:300,367)."
    ),
)


GPAW_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="gpaw",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via gpaw.GPAW in plane-wave mode (gpaw/new/ase_interface.py:304,367 and gpaw/new/pw/stress.py:20-69; tensile-positive ASE Voigt 6-vector in eV/A^3; negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy), computed in plane-wave mode by gpaw/new/pw/stress.py:20-69. "
        "ASE stress is tensile-positive, opposite to the map's "
        "compression-positive Stress (-1 factor)."
    ),
)


GPAW_BAND_GAP = SpaceRepresentationSpec(
    space=BAND_GAP,
    representation_name="gpaw",
    observable_units={"E_gap": "ev"},
    code_api={
        "E_gap": "calc.get_homo_lumo() (LUMO - HOMO in eV, gpaw/new/ase_interface.py:409-410) or ase.dft.bandgap.bandgap(calc) on SCF k-mesh",
    },
    notes=(
        "Periodic Kohn-Sham eigenvalue band gap in eV derived from "
        "calc.get_homo_lumo() (scaled by Ha in gpaw/new/ase_interface.py:409-410) "
        "or ase.dft.bandgap.bandgap(calc) on the evaluated k-point mesh. This "
        "is the Kohn-Sham gap, not the quasiparticle GW gap."
    ),
)


GPAW_MAGNETIC_MOMENT = SpaceRepresentationSpec(
    space=MAGNETIC_MOMENT_STATE,
    representation_name="gpaw",
    observable_units={"m": "mu_B"},
    code_api={
        "m": "atoms.get_magnetic_moments() via gpaw.GPAW (gpaw/new/ase_interface.py:313,368; signed collinear PAW moments in mu_B)",
    },
    notes=(
        "Per-atom collinear magnetic moments in Bohr magnetons (mu_B) from "
        "spin-polarized GPAW calculations (gpaw/new/ase_interface.py:313,368)."
    ),
)


GPAW_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="gpaw",
    discretization_choices={
        "mode_and_cutoff": "Basis mode PW(ecut) (eV), FD(h), or LCAO(basis), plus PAW setups version.",
        "xc_and_kpoints": "LibXC exchange-correlation functional (xc), Monkhorst-Pack kpts, and occupations smearing.",
    },
    notes="PAW Kohn-Sham ground-state SCF solve via GPAW (CPU or CUDA GPU via CuPy).",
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
        "kpts_and_nbands": "SCF or NSCF k-point grid kpts and band count nbands.",
    },
    notes="Kohn-Sham eigenvalue gap from GPAW HOMO/LUMO eigenvalues.",
)
