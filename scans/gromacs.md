# GROMACS Representation Scan (`scans/gromacs.md`)

- **Upstream source:** `gromacs/gromacs` tag `v2026.4` (commit `6c69f720aa7378fddfee67f99d51aff21ccfb0a2`)
- **License:** `LGPL-2.1-or-later` (`COPYING` and `src/programs/gmx.cpp` source header)
- **Primary citation:** M. J. Abraham et al., *SoftwareX* **1-2**, 19-25 (2015), `doi:10.1016/j.softx.2015.06.001`
- **Map impact:** Zero new nodes, zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` unchanged).

## Reused Nodes (8)

| Node | UID | Served Unit | GROMACS API |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `gmx grompp` (`.top`/`.itp` + `.mdp` -> `.tpr`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `gmx energy` (`kJ/mol` -> `eV`) |
| `Temperature` | `63f9bd32d94d...` | `kelvin` | `gmx energy` (`K`) |
| `Pressure` | `4ca6efdb874d...` | `GPa` | `gmx energy` (`bar` -> `GPa`) |
| `MassDensity` | `24749d8ecb8f...` | `kg_per_m3` | `gmx energy` (`kg/m^3`) |
| `Trajectory` | `12cde23e9a33...` | hidden | `gmx mdrun` (`.xtc`/`.trr`, `nm`, `ps`) |
| `MeanSquaredDisplacement` | `28ebe96bc049...` | hidden | `gmx msd` (`nm^2`) |
| `VelocityAutocorrelation` | `f8b092359048...` | hidden | `gmx velacc` (`nm^2/ps^2`) |
