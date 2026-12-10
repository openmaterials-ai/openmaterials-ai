# BAMBOO Representation Scan (`scans/bamboo.md`)

Upstream source is `bytedance/bamboo` master at commit `386ac0f256ebd7fea2af83d04e0cf8a48e8ce1a9` (2026-03-24), which carries the 2025.05 release and adds its two checkpoints (`benchmark/paper.pt` and `benchmark/paper_new_disp.pt`). Upstream has no `2025.05` tag (its only tag is `paper-V1`).

License is `GPL-2.0-or-later` per source headers in `models/bamboo_get.py:4-7` and `pair/src/pair_bamboo.cpp:5-8` (granting GNU GPL version 2 or any later version). `LICENSE` carries GPL v2, `Notice.txt` holds copyright, and `README.md:320` states GPL v2 for the project (in-repo checkpoints under `benchmark/` carry no per-file notice).

Primary citation is S. Gong et al., *Nature Machine Intelligence* 7, 543-552 (2025), `doi:10.1038/s42256-025-01009-7`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (5)

| Node | UID | Served Unit | BAMBOO Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | LAMMPS `pair_style bamboo <rcut_net> <rcut_coul> <rcut_disp> [edge_mode]` + `pair_coeff <ckpt.pt> <elements...>` in Kokkos CUDA mode (`pair/src/pair_bamboo.cpp:59-77,146-243,291-294`) |
| `Structure` | `db1df71467f5...` | opaque | LAMMPS `read_data` (`atom_style full`, `units real`, molecule IDs and initial charges, `benchmark/in.data`) |
| `MassDensity` | `24749d8ecb8f...` | `gram_per_cm3` | LAMMPS NPT thermo `density` column (`benchmark/in.lammps`) |
| `MeanPotentialEnergy` | `31af780e2dae...` | `ev_per_atom` | Mean of LAMMPS thermo `pe` over NVT production rows / N (`units real` kcal/mol * `0.043364104241800934` -> eV/atom, CODATA 2018) |
| `Diffusivity` | `37eb727e4cf5...` | `cm^2/s` | NVT Einstein slope of MSD from unwrapped `xu yu zu` in `dump_nvt.lammpstrj` (`benchmark/in.lammps`) or LAMMPS `compute msd` (`A^2/fs` -> `cm^2/s`) |
