# SevenNet Representation Scan (`scans/sevennet.md`)

Upstream source is `MDIL-SNU/SevenNet` tag `v0.13.0` at commit `3a7552c28b95cacd63040122128671cdf8f1cda8` (2026-06-19, https://github.com/MDIL-SNU/SevenNet/commit/3a7552c28b95cacd63040122128671cdf8f1cda8).

License is `MIT` per `LICENSE` lines 1-21 (Copyright 2024 Yutack Park) and `pyproject.toml:13,17`.

Primary citation is Y. Park et al., *J. Chem. Theory Comput.* 20, 4857-4868 (2024), `doi:10.1021/acs.jctc.4c00190` (multi-fidelity paper: J. Kim et al., *J. Am. Chem. Soc.* 147, 1042-1054 (2025), `doi:10.1021/jacs.4c14455`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SevenNet Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `sevenn.calculator.SevenNetCalculator(model=..., modal=...)` (`sevenn/calculator.py:20-181`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `SevenNetCalculator` (`sevenn/calculator.py:194,205-206`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`sevenn/nn/force_output.py:50,100`, conservative `-dE/dr`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`sevenn/calculator.py:198-202` negates `KEY.PRED_STRESS` and permutes `[[0,1,2,4,5,3]]` to tensile-positive ASE Voigt, negate by `-1` for map compression-positive `Stress`) |

## Energy reference

The model is fitted to the DFT energies of its training data, so `E_tot` carries that reference: code, functional and pseudopotentials. A multi-fidelity modal selects one data set. Never subtract energies from different checkpoints or modals.

Stress is served only for a periodic cell. A non-periodic structure has zero cell volume, and `ForceStressOutput` and `ForceStressOutputFromEdge` clamp it to 1e-3 A^3 (`sevenn/nn/force_output.py:103-108,228-234`) instead of raising, so the stress returned has no physical meaning. Provenance records the SHA-256 of the checkpoint file actually loaded.
