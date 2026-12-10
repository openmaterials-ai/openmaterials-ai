# NequIP Representation Scan (`scans/nequip.md`)

Upstream source is `mir-group/nequip` tag `v0.19.2` at commit `627ea6cea84836117e20f15731ac841e176667c0` (2026-11-16, https://github.com/mir-group/nequip/commit/627ea6cea84836117e20f15731ac841e176667c0).

License is `MIT` per `LICENSE` lines 1-22, `CITATION.cff:4`, and `pyproject.toml:11`.

Primary software citation per `CITATION.cff:25-60` and `README.md:63` is C. W. Tan et al., *Digital Discovery* 5, 1558-1567 (2026), `doi:10.1039/D5DD00423C` (architecture paper: S. Batzner et al., *Nat. Commun.* 13, 2453 (2022), `doi:10.1038/s41467-022-29939-5`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (6)

| Node | UID | Served Unit | NequIP Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `NequIPCalculator.from_compiled_model()` (`nequip/integrations/mixins.py:25-78`, calculator class `nequip/integrations/ase.py:13-101`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` (`ase.py:111-120`, scaled by `energy_units_to_eV`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`grad_output.py:217-229`, conservative `-dE/dr`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`grad_output.py:238-268,275`, `ase.py:134-141`, tensile-positive ASE Voigt, negate by `-1` for map compression-positive `Stress`) |
| `PotentialEnergyFitError` | `d3f969394ab7...` | `ev_per_atom` | `nequip-train` held-out test split `test0_epoch/per_atom_energy_rmse` |
| `PotentialForceFitError` | `833c3db3fbd1...` | `eV_per_A` | `nequip-train` held-out test split `test0_epoch/forces_rmse` |

## Stress and provenance

`from_ase` always passes the ASE cell, zeros when there is none (`nequip/data/ase.py:146-165`). A zero-volume cell gives NaN stress (`nequip/nn/grad_output.py:251-264`). With a cell and any non-periodic direction, such as a molecule in a box or a slab, the virial is divided by the full box volume and has no bulk meaning. Stress is served only when `atoms.pbc` is True in all three directions.

`from_compiled_model` loads the compiled artifact at `compile_path` (`nequip/integrations/mixins.py:52-54`), so provenance records the SHA-256 of that file and of the checkpoint it was compiled from, plus `model_dtype` (float32 or float64), `allow_tf32` (float32 only, `nequip/model/utils.py:164-165`) and `chemical_species_to_atom_type_map`. Users of the nequip.net foundation potentials also cite S. R. Kavanagh et al., arXiv:2607.28461 (2026), as `README.md:69-73` asks.

