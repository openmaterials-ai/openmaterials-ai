# CP2K Representation Scan (`scans/cp2k.md`)

Upstream source is `cp2k/cp2k` tag `v2026.2` at commit `67b5da876dd6a76b8b021d5a04d1c81ba79a4c50`.

License is `GPL-2.0-or-later` per `LICENSE` (lines 298-299) and `src/start/cp2k.F` line 5 (`SPDX-License-Identifier: GPL-2.0-or-later`).

Primary citation is T. D. Kuhne et al., *J. Chem. Phys.* 152, 194103 (2020), `doi:10.1063/5.0007045` (overview: J. Hutter et al., *WIREs Comput. Mol. Sci.* 4, 15-25 (2014), `doi:10.1002/wcms.1159`). The `cp2k.org` front page lists three reviews (Kuhne 2020, 2026 *J. Phys. Chem. B* `doi:10.1021/acs.jpcb.5c05851`, and 2026 `arXiv:2607.22916`) and asks users to cite the per-run `REFERENCES` output section.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | CP2K Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `&SUBSYS &CELL` (periodic) + `&COORD` in `cp2k.inp` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `ENERGY\| Total FORCE_EVAL` (`src/force_env_methods.F:390-399`, Hartree -> eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `FORCES\| Atomic forces [hartree/bohr]` on stdout (`src/force_env_utils.F:453-538`, Hartree/Bohr -> eV/A) |
| `Stress` | `183e66d4e443...` | `GPa` | `STRESS\| Analytical stress tensor [bar\|GPa]` (`src/virial_methods.F:275-282`, `src/input_cp2k_force_eval.F:395-399`, default `bar`, compressive +) |
| `BandGap` | `7164425d1695...` | `ev` | `HOMO - LUMO gap [eV] :` periodic Gamma-point without smearing (`src/qs_scf_post_gpw.F:1043-1049`, combined across spins under UKS) |
| `MagneticMoment` | `1423a9b16e18...` | `mu_B` | Mulliken `Spin moment` under `UKS` (`src/population_analyses.F:572`) |
