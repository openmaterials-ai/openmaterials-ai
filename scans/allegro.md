# Allegro Representation Scan (`scans/allegro.md`)

Upstream sources are `mir-group/allegro` tag `v0.8.3` (`8bd074c87645b3f0c3c0cd45c73db3fea4eb270f`, `MIT`) and `mir-group/nequip` tag `v0.19.2` (`627ea6cea84836117e20f15731ac841e176667c0`, `MIT`).

Primary method citation is A. Musaelian et al., *Nat. Commun.* 14, 579 (2023), `doi:10.1038/s41467-023-36329-y`. Framework citation is C. W. Tan et al., *Digital Discovery* (2026), `doi:10.1039/D5DD00423C` (DOI in `mir-group/nequip` `CITATION.cff`). The `mir-group/allegro` `README.md` cites the `arXiv:2504.16068` preprint.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | Allegro / NequIP API |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `nequip.integrations.ase.NequIPCalculator.from_compiled_model()` (`--mode aotinductor --target ase`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` |
| `PotentialEnergyFitError` | `d3f969394ab7...` | `ev_per_atom` | `EnergyForceMetrics` / `EnergyForceStressMetrics` `test0_epoch/per_atom_energy_rmse` |
| `PotentialForceFitError` | `833c3db3fbd1...` | `eV_per_A` | `EnergyForceMetrics` / `EnergyForceStressMetrics` `test0_epoch/forces_rmse` |
