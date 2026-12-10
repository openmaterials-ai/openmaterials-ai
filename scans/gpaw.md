# GPAW Representation Scan (`scans/gpaw.md`)

Upstream source is `gitlab.com/gpaw/gpaw` tag `26.11.0` at commit `f32716db9aa83a2c433e150dfadf19a114a7a832`.

License is `GPL-3.0-or-later` per `LICENSE:1-4` and `pyproject.toml:10`.

Primary citation per `doc/index.rst:74-75` is J. J. Mortensen et al., *J. Chem. Phys.* 160, 092503 (2024), `doi:10.1063/5.0182685`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | GPAW Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `ase.Atoms` attached to `gpaw.GPAW` (`gpaw/new/ase_interface.py`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` (`ase_interface.py:292,366`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`ase_interface.py:300,367`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` in PW mode (`ase_interface.py:304,367`, `pw/stress.py:20-69`, tensile-positive ASE Voigt; negate by `-1` for map compression-positive `Stress`) |
| `BandGap` | `7164425d1695...` | `ev` | `calc.get_homo_lumo()` (`ase_interface.py:409-410`) or `ase.dft.bandgap.bandgap(calc)` |
| `MagneticMoment` | `1423a9b16e18...` | `mu_B` | `atoms.get_magnetic_moments()` (`ase_interface.py:313,368`) |
