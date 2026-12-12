# GROMACS Representation Scan (`scans/gromacs.md`)

Upstream source is `gromacs/gromacs` tag `v2026.4` at commit `6c69f720aa7378fddfee67f99d51aff21ccfb0a2` (canonical repository `https://gitlab.com/gromacs/gromacs`).

License is `LGPL-2.1-or-later` per `CITATION.cff`, `COPYING`, and the `src/programs/gmx.cpp` source header.

Primary software citation is M. Abraham, A. Alekseenko, et al., GROMACS 2026.4 source code, Zenodo (2026), `doi:10.5281/zenodo.23102386`. Research paper citation is M. J. Abraham et al., *SoftwareX* 1-2, 19-25 (2015), `doi:10.1016/j.softx.2015.06.001`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (8)

| Node | UID | Served Unit | GROMACS API |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `gmx grompp` (`.top`/`.itp` + `.mdp` -> `.tpr`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `gmx energy` (`'Potential'`, `kJ/mol` -> `eV`) |
| `Temperature` | `63f9bd32d94d...` | `kelvin` | `gmx energy` (`'Temperature'`, `K`) |
| `Pressure` | `4ca6efdb874d...` | `GPa` | `gmx energy` (`'Pressure'`, `bar` -> `GPa`) |
| `MassDensity` | `24749d8ecb8f...` | `kg_per_m3` | `gmx energy` (`'Density'`, `kg/m^3`, dynamic box) |
| `Trajectory` | `12cde23e9a33...` | hidden | `gmx mdrun` (`.xtc`/`.trr`, `nm`, `ps`) |
| `MeanSquaredDisplacement` | `28ebe96bc049...` | none (as lammps, gpumd) | `gmx msd -sel <group>` (`nm^2`, ObservableSpace) |
| `VelocityAutocorrelation` | `f8b092359048...` | none (as lammps, gpumd) | `gmx velacc` (normalized `C(t)/C(0)`, `-nonormalize` for `nm^2/ps^2`, ObservableSpace) |
