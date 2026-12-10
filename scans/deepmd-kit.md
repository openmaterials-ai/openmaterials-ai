# DeePMD-kit Representation Scan (`scans/deepmd-kit.md`)

Upstream source is `deepmodeling/deepmd-kit` tag `v3.2.1` at commit `0df487b8fe5be2328edb57756d0575df280e554b` (2026-12-09, https://github.com/deepmodeling/deepmd-kit/commit/0df487b8fe5be2328edb57756d0575df280e554b).

License is `LGPL-3.0-or-later` per `LICENSE`, `pyproject.toml:19`, `README.md:286-287`, and `SPDX-License-Identifier: LGPL-3.0-or-later` in `deepmd/calculator.py:1`.

Primary citation for v3 is J. Zeng et al., *J. Chem. Theory Comput.* 21, 4375-4385 (2025), `doi:10.1021/acs.jctc.5c00340`. The README says it covers features until v3.0, and the published abstract names the TensorFlow, PyTorch, JAX and PaddlePaddle backends. Release v3.0.0 shipped TensorFlow, PyTorch, JAX and DP, and the Paddle backend came in v3.1.0a0 (2025-03-30). The separate `charge_spin` input came in v3.2.0b0 (2026-06-06), after the paper, so the release notes are cited for it. Earlier releases are J. Zeng et al., *J. Chem. Phys.* 159, 054801 (2023), `doi:10.1063/5.0155600`, and H. Wang et al., *Comput. Phys. Commun.* 228, 178-184 (2018), `doi:10.1016/j.cpc.2018.03.016`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | DeePMD-kit Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `deepmd.calculator.DP(model=..., head=...)` (`deepmd/calculator.py:138-214`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `DP` (`deepmd/calculator.py:348-350`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` via `DP` (`deepmd/calculator.py:351`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`deepmd/calculator.py:356-364` computes tensile-positive `-0.5*(virial+virial.T)/V` in ASE Voigt `[0,4,8,5,2,1]`, negate by `-1` for map compression-positive `Stress`) |

## Energy reference and forces

The model is fitted to the DFT energies of its training data, so `E_tot` carries that reference: the DFT code, functional, pseudopotentials and any shift applied to the labels. It compares directly only with energies computed the same way. A multi-task head selects one data set. Never subtract energies from different checkpoints or heads.

With fitting type `ener`, `EnergyModel` takes the force as the coordinate derivative of the energy and the virial as its cell derivative (`deepmd/pt/model/model/ener_model.py:92-97`). The only other fitting that builds an `EnergyModel` is `direct_force_ener` (`deepmd/pt/model/model/__init__.py:442-443`). A bare `direct_force` raises `RuntimeError` (line 451). With `direct_force_ener` the force is the predicted `dforce` (`ener_model.py:98-99`), not `-dE/dr`, and no virial is formed. `DeepPot` still requests the virial, and the PyTorch `DeepEval` fills the missing output with NaN (`deepmd/pt/infer/deep_eval.py:819-827`), so no Stress is served for such a model. `DP` forms stress only when `atoms.pbc` has a periodic direction (`calculator.py:316-319,365-366`), so Stress is served only for a periodic cell. Provenance records the fitting type.

`DP(..., freeze=True)` on a `.pt` checkpoint exports `<stem>-ase_single.pt2` and evaluates that file (`calculator.py:244-275`). Provenance hashes the file actually evaluated, together with the source checkpoint. It also records the descriptor type, `rcut`, the `type_map` and any `type_dict` override (`calculator.py:284-289`), and the training data and functional. Runs cite the descriptor paper listed in `CITATIONS.bib` for the model used, as `README.md:264-266` asks.
