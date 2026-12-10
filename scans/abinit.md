# ABINIT Representation Scan (`scans/abinit.md`)

Upstream source is `abinit/abinit` tag `10.8.3` at commit `edbeb6602f0856ff3d74d9b7c6cec29eb01fff99`.

License is `GPL-3.0-or-later` per `COPYING` (a small subset of NOMAD CoE routines is under `Apache-2.0`).

Primary citation is X. Gonze et al., *Comput. Phys. Commun.* 248, 107042 (2020), `doi:10.1016/j.cpc.2019.107042` (companion overview: A. H. Romero et al., *J. Chem. Phys.* 152, 124102 (2020), `doi:10.1063/1.5144261`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (5)

| Node | UID | Served Unit | ABINIT Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `acell`, `rprim`, `znucl`, `typat`, `xred` in `abinit.abi` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `etotal` in `abinit.abo` (Hartree -> eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `Cartesian forces (hartree/bohr)` `fcart` (Hartree/Bohr -> eV/A) |
| `Stress` | `183e66d4e443...` | `GPa` | `-Cartesian components of stress tensor (GPa)` (`doc/tutorial/elastic.md:621`; negated from `m_stress.F90:73,718`) |
| `BandGap` | `7164425d1695...` | `ev` | Kohn-Sham fundamental gap in eV (`prteig 1`, insulating periodic cell) |
