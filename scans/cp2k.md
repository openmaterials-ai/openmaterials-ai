# CP2K Representation Scan (`scans/cp2k.md`)

Upstream source is `cp2k/cp2k` tag `v2026.2` at commit `67b5da876dd6a76b8b021d5a04d1c81ba79a4c50`.

License is `GPL-2.0-or-later` per `LICENSE` and `src/start/cp2k.F` line 5 (`SPDX-License-Identifier: GPL-2.0-or-later`).

Primary citation is T. D. Kuhne et al., *J. Chem. Phys.* 152, 194103 (2020), `doi:10.1063/5.0007045` (overview: J. Hutter et al., *WIREs Comput. Mol. Sci.* 4, 15-25 (2014), `doi:10.1002/wcms.1159`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | CP2K Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `&SUBSYS &CELL` + `&COORD` in `cp2k.inp` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `ENERGY\| Total FORCE_EVAL` (`src/force_env_methods.F:390-399`, Hartree -> eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `ATOMIC FORCES in [a.u.]` (Hartree/Bohr -> eV/A) |
| `Stress` | `183e66d4e443...` | `GPa` | `STRESS\| Analytical stress tensor [GPa]` (`src/virial_methods.F:275-282`, compressive +) |
| `BandGap` | `7164425d1695...` | `ev` | `HOMO - LUMO gap [eV]` (`src/qs_scf_post_gpw.F:1047`) |
| `MagneticMoment` | `1423a9b16e18...` | `mu_B` | Mulliken `Spin moment` under `UKS` (`src/population_analyses.F:572`) |
