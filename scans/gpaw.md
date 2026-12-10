# GPAW Representation Scan (`scans/gpaw.md`)

Upstream source is `gitlab.com/gpaw/gpaw` tag `26.11.0` at commit `f32716db9aa83a2c433e150dfadf19a114a7a832` (2026-11-30, https://gitlab.com/gpaw/gpaw/-/commit/f32716db9aa83a2c433e150dfadf19a114a7a832).

License is `GPL-3.0-or-later` per `LICENSE:1-4` and `pyproject.toml:10`.

Primary citation per `doc/faq.rst:15-24` is J. J. Mortensen et al., *J. Chem. Phys.* 160, 092503 (2024), `doi:10.1063/5.0182685`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | GPAW Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `ase.Atoms` attached to `gpaw.GPAW` (`gpaw/new/ase_interface.py`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` (`ase_interface.py:292,366`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`ase_interface.py:300,367`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` in PW mode (`ase_interface.py:304,367`, `pw/stress.py:20-69`, tensile-positive ASE Voigt, negate by `-1` for map compression-positive `Stress`) |
| `BandGap` | `7164425d1695...` | `ev` | `ase.dft.bandgap.bandgap(calc)[0]`, 0 for a metal, over the IBZ k-points of the run (eigenvalues and Fermi level from `get_eigenvalues`, `get_fermi_level`, `get_ibz_k_points` and `get_number_of_spins`, `ase_interface.py:470,399-400,501,713`) |
| `MagneticMoment` | `1423a9b16e18...` | `mu_B` | `atoms.get_magnetic_moments()` (`ase_interface.py:313,368`) |

## Energy reference

GPAW reports energies relative to the reference atoms of its PAW setups. `calc.get_reference_energy()` returns `setups.Eref` in eV (`gpaw/new/ase_interface.py:492-493`), the sum of the all-electron energies of the isolated setup atoms (`gpaw/setup.py:942,1337-1341`). The frozen-core all-electron total energy is `atoms.get_potential_energy()` plus that reference. Energy differences at fixed composition and setups do not depend on it. TotalEnergy serves the default `atoms.get_potential_energy()` (`force_consistent=False`), `results['energy']`, the energy extrapolated to zero smearing width (`gpaw/new/energies.py:47-48`, `gpaw/new/calculation.py:291-294`). The free energy returned with `force_consistent=True`, `results['free_energy']`, is a different quantity and is not this node. Forces and stress follow the free energy, and the two energies agree as the smearing width goes to zero. Provenance records the smearing width, the setups source and version (`gpaw-data` or `gpaw-setups`), the `setups` argument with any per-element choice, and spin polarization.

Only the plane-wave potential calculator defines stress (`gpaw/new/pw/pot_calc.py:227`). The base and FD potential calculators do not, so Stress is served for PW mode only.

## Band gap

`E_gap` is `ase.dft.bandgap.bandgap(calc)[0]`, which is 0 for a metal. `calc.get_homo_lumo()` has no metal check (`gpaw/new/ibzwfs.py:599-634`) and gives the same value only for an insulating ground state with fixed occupations or a smearing width well below the gap. The gap is the minimum over the IBZ k-points of the run, so it is an upper bound on the Kohn-Sham gap when the band edges lie off the mesh. `nbands` must exceed the number of occupied bands, or `get_homo_lumo` returns LUMO = inf (`ibzwfs.py:627-632`). For two spin channels the gap is the minimum LUMO over spins minus the maximum HOMO (`ibzwfs.py:604-608`).

## Scope

The anchors are for the new `ASECalculator`. `gpaw.GPAW` routes `background_charge`, `external`, xc names starting with GLLB, TB09, LCY or CAMY, and FD mode with EXX, PBE0 or B3LYP to the legacy `gpaw.old.calculator.GPAW` (`gpaw/dft.py:1180-1209,1242-1258`). Runs on that route are outside this spec.
