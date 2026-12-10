# CHGNet Representation Scan (`scans/chgnet.md`)

Upstream source is `CederGroupHub/chgnet` tag `v0.4.2` at commit `8d04abc467630b30cd8349c2fe12eeab10f62171` (2025-09-22, https://github.com/CederGroupHub/chgnet/commit/8d04abc467630b30cd8349c2fe12eeab10f62171).

License is `BSD-3-Clause-LBNL` per `LICENSE` lines 1-44 (University of California / Lawrence Berkeley National Laboratory Modified BSD 3-Clause) and `pyproject.toml:8` (`Modified BSD`). In-repo checkpoints under `chgnet/pretrained/` carry no per-file notice and ship under the repository `LICENSE`.

Primary citation is B. Deng et al., *Nature Machine Intelligence* 5, 1031-1041 (2023), `doi:10.1038/s42256-023-00716-3` (verified against `citation.cff` and Crossref). That paper covers MPtrj pretraining and the 0.2.0 weights. The 0.3.0 weights date from 2023-10-22 (`chgnet/pretrained/0.3.0/README.md`). The `r2scan` weights date from 2025-09-21 and are described in X. Huang et al., *npj Computational Materials* 11, 313 (2025), `doi:10.1038/s41524-025-01796-y` (`chgnet/pretrained/r2scan/README.md`). `README.md:237` binds users of the MPtrj dataset to the Materials Project terms of use. That line concerns the dataset and sets no terms for the weights.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | CHGNet Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `chgnet.model.CHGNet.load(model_name='0.3.0')` + `CHGNetCalculator` (`chgnet/model/model.py:690-744`, `chgnet/model/dynamics.py:58-117`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `CHGNetCalculator` (`dynamics.py:166-178`, extensive eV per cell including `AtomRef` composition energy and the MP2020 corrections) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` (`model.py:521-524`, `dynamics.py:169`, conservative `-dE/dr`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`model.py:528-534` GPa tensile-positive via CODATA 2014 `160.21766208`, scaled by `ase.units.GPa` in `dynamics.py:69,171`, negate by `-1` for map compression-positive `Stress`) |

## Energy reference

The MPtrj checkpoints (0.3.0, 0.2.0) are trained on GGA/GGA+U energies corrected with `MaterialsProject2020Compatibility` (`README.md:220-223`). The corrections are per-atom anion terms and GGA+U terms that depend on composition, oxide type and the +U setting. They are not a constant energy zero. CHGNet `E_tot` includes them. `MaterialsProject2020Compatibility` puts a VASP energy computed with the MPRelaxSet PAW settings on the CHGNet scale, and only those absolute energies are comparable. Other codes, QE included, compare with CHGNet through energy differences. Never subtract energies from different checkpoints.

## Unmapped output

CHGNet's site magnetic moments are not mapped. The training labels (`dataset.py:175-180`) and the sitewise readout (`model.py:482-487`) both pass through `torch.abs()`, so CHGNet emits magnitudes `|m|` in mu_B. The `MagneticMoment` node is the signed site moment from which FM and AFM ordering is read. A magnitude on that node would make an antiferromagnet read as ferromagnetic. A magnitude node is a separate decision for 1b-openmaterials.
