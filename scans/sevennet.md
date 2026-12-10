# SevenNet Representation Scan (`scans/sevennet.md`)

Upstream source is `MDIL-SNU/SevenNet` tag `v0.13.0` at commit `3a7552c28b95cacd63040122128671cdf8f1cda8` (2026-06-19, https://github.com/MDIL-SNU/SevenNet/commit/3a7552c28b95cacd63040122128671cdf8f1cda8).

License is `MIT` per `LICENSE` lines 1-21 (Copyright 2024 Yutack Park) and `pyproject.toml:13,17`.

Primary citation is Y. Park et al., *J. Chem. Theory Comput.* 20, 4857-4868 (2024), `doi:10.1021/acs.jctc.4c00190` (multi-fidelity paper: J. Kim et al., *J. Am. Chem. Soc.* 147, 1042-1054 (2025), `doi:10.1021/jacs.4c14455`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SevenNet Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `sevenn.calculator.SevenNetCalculator(model=..., modal=...)` (`sevenn/calculator.py:20-233`), or `SevenNetD3Calculator` (`calculator.py:236-314`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `SevenNetCalculator` (`sevenn/calculator.py:194,205-206`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`ForceStressOutputFromEdge`, `sevenn/nn/force_output.py:177-195`, conservative `F_i = -dE/dr_i`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`sevenn/calculator.py:198-202` negates `KEY.PRED_STRESS` and permutes `[[0,1,2,4,5,3]]` to tensile-positive ASE Voigt, negate by `-1` for map compression-positive `Stress`) |

## Energy reference

The model is fitted to the DFT energies of its training data, so `E_tot` carries that reference: code, functional, Hubbard U and pseudopotentials. SevenNet applies no MP2020 correction to its output. The modal of a multi-task model selects the training data set, and so its DFT settings. It does not always change the functional: the `7net-mf-ompa` modals `mpa` and `omat24` are both PBE(+U) (`docs/source/user_guide/pretrained.md`). `SevenNetCalculator` returns energies without dispersion. `SevenNetD3Calculator` (`calculator.py:236-314`) adds Grimme D3, by default BJ damping with PBE parameters, and the `odac23` task of `7net-omni` is already PBE-D3. Never subtract energies from different checkpoints, modals or calculator classes.

With no model argument the calculator loads `7net-0` (`calculator.py:31`), resolved to `SevenNet_0__11Jul2024` (`sevenn/util.py:270-275`). Inference runs in float32, fixed by `sevenn/util.py:174-176`.

Stress uses the box volume `atoms.cell.volume` whatever `atoms.pbc` says (`sevenn/train/dataload.py:121`). With no cell the zero volume is clamped to 1e-3 A^3 (`sevenn/nn/force_output.py:227-234`). With a cell and any non-periodic direction, such as a molecule in a box or a slab, the virial is divided by the full box volume and has no bulk meaning. Stress is served only when `atoms.pbc` is True in all three directions. Provenance records the SHA-256 of the checkpoint file actually loaded.
