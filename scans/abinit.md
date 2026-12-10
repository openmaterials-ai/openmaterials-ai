# ABINIT Representation Scan (`scans/abinit.md`)

Upstream source is `abinit/abinit` tag `10.8.3` at commit `edbeb6602f0856ff3d74d9b7c6cec29eb01fff99`.

License is `GPL-3.0-only` per `COPYING` lines 1-4 (with a small number of routines, e.g. NOMAD CoE low-scaling GW and RPA, under `Apache-2.0`; `CITATION.cff` lists `GPL-3.0`; `README.md` still carries a legacy `GPL-2.0-or-later` notice).

Primary citation requested by `doc/theory/acknowledgments.md` is M. J. Verstraete et al., *J. Chem. Phys.* 163, 164126 (2025), `doi:10.1063/5.0288278` (companion overviews: X. Gonze et al., *Comput. Phys. Commun.* 248, 107042 (2020), `doi:10.1016/j.cpc.2019.107042`; A. H. Romero et al., *J. Chem. Phys.* 152, 124102 (2020), `doi:10.1063/1.5144261`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (5)

| Node | UID | Served Unit | ABINIT Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `acell`, `rprim`, `znucl`, `typat`, `xred` in `abinit.abi` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `etotal` in `abinit.abo` outvars echo and ResultsGS YAML (Hartree -> eV, CODATA 2018) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `cartesian forces (hartree/bohr) at end:` (`src/95_drive/m_gstate.F90:2184`), `fcart`, and ResultsGS `cartesian_forces` YAML |
| `Stress` | `183e66d4e443...` | `GPa` | `- sigma(i j)` rows under `-Cartesian components of stress tensor (GPa)` (`src/95_drive/m_gstate.F90:2425-2439`, printed tensile-positive as `+strten * 29421.01576`, `defs_basis.F90:283` CODATA 2022; negated for map compression-positive `Stress`; only `Pressure` is `-Tr/3`) |
| `BandGap` | `7164425d1695...` | `ev` | `abinit` log (stdout) `=== Gap info ===` block, `Fundamental gap    = X [eV]` per spin (`src/61_occeig/m_ebands.F90:3019-3021` via `m_gstate.F90:1470`); for `nsppol = 2`, compute `min_spin(CBM) - max_spin(VBM)` from `_EIG` or `GSR.nc` (Ha); absent for metals and `occopt 9` |
