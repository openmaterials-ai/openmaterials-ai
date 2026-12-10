# SIESTA Representation Scan (`scans/siesta.md`)

Upstream source is `gitlab.com/siesta-project/siesta` tag `5.4.2` at commit `e486d12067b96ff688179f0496d0ec21b6fae0ab` (2025-12-16, https://gitlab.com/siesta-project/siesta/-/commit/e486d12067b96ff688179f0496d0ec21b6fae0ab).

License: SIESTA 5.4.2: GPL-3.0-only (source headers refer to COPYING, the GNU GPL version 3). The evidence is `COPYING` (GNU GPL Version 3) and the headers at `Src/siesta.F:3-5` and `Src/write_subs.F:3-5`.

Primary citation per `README.md:12-13` is A. Garcia et al., *J. Chem. Phys.* 152, 204108 (2020), `doi:10.1063/5.0005077` (original paper: J. M. Soler et al., *J. Phys.: Condens. Matter* 14, 2745 (2002), `doi:10.1088/0953-8984/14/11/302`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SIESTA Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `input.fdf` `LatticeConstant`, `LatticeVectors`, `AtomicCoordinatesAndAtomicSpecies` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `siesta: Total =` (`Src/write_subs.F:627`, printed directly in eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `siesta: Atomic forces (eV/Ang):` (`Src/write_subs.F:781,818`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `siesta: Stress tensor (static) (eV/Ang**3):` (`Src/write_subs.F:149-153,230-252`, tensile-positive since `Psol = -Tr(stress)/3`, negate by `-1` for map compression-positive `Stress`) |

## Energy and license notes

`siesta: Total =`, `siesta: Etot =` and `siesta: FreeEng =` all include the ionic kinetic energy Ekinion (`Src/write_subs.F:360-361,625-627`). Ekinion is zero in static and relaxation runs. In MD the potential energy is the printed Total minus the printed Ekinion.

`COPYING` is the GNU GPL version 3 text. The source headers (`Src/siesta.F:3-5`) name the GNU General Public License and point to `COPYING` with no version number and no or-later clause. 2b-revenue-legal settled the SPDX id as `GPL-3.0-only` on 2026-12-10. Upstream GitLab and conda-forge give the same id.
