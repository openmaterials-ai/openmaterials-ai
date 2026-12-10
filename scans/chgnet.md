# CHGNet Representation Scan (`scans/chgnet.md`)

Upstream source is `CederGroupHub/chgnet` tag `v0.4.2` at commit `8d04abc467630b30cd8349c2fe12eeab10f62171` (2025-09-22, https://github.com/CederGroupHub/chgnet/commit/8d04abc467630b30cd8349c2fe12eeab10f62171).

License is `BSD-3-Clause-LBNL` per `LICENSE` lines 1-44 (University of California / Lawrence Berkeley National Laboratory Modified BSD 3-Clause) and `pyproject.toml:8` (`Modified BSD`). In-repo checkpoints under `chgnet/pretrained/` carry no per-file notice and ship under the repository `LICENSE`.

Primary citation is B. Deng et al., *Nature Machine Intelligence* 5, 1031-1041 (2023), `doi:10.1038/s42256-023-00716-3` (verified against `citation.cff` and Crossref).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (5)

| Node | UID | Served Unit | CHGNet Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `chgnet.model.CHGNet.load(model_name='0.3.0')` + `CHGNetCalculator` (`chgnet/model/model.py:690-744`, `chgnet/model/dynamics.py:58-117`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `CHGNetCalculator` (`dynamics.py:166-178`, extensive eV per cell including `AtomRef` shift) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`model.py:521-524`, `dynamics.py:169`, conservative `-dE/dr`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`model.py:528-534` GPa tensile-positive via CODATA 2014 `160.21766208`, scaled by `ase.units.GPa` in `dynamics.py:69,171`, negate by `-1` for map compression-positive `Stress`) |
| `MagneticMoment` | `1423a9b16e18...` | `mu_B` | `atoms.get_magnetic_moments()` (`model.py:482-487`, `dataset.py:175-180`, unsigned `torch.abs` magnitude `|m|` in `mu_B`) |
