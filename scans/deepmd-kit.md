# DeePMD-kit Representation Scan (`scans/deepmd-kit.md`)

Upstream source is `deepmodeling/deepmd-kit` tag `v3.2.1` at commit `0df487b8fe5be2328edb57756d0575df280e554b`.

License is `LGPL-3.0-or-later` per `LICENSE`, `pyproject.toml:19`, `README.md:286-287`, and `SPDX-License-Identifier: LGPL-3.0-or-later` in `deepmd/calculator.py:1`.

Primary citation for v3 is J. Zeng et al., *J. Chem. Theory Comput.* 21, 4375-4385 (2025), `doi:10.1021/acs.jctc.5c00340` (earlier releases: J. Zeng et al., *J. Chem. Phys.* 159, 054801 (2023), `doi:10.1063/5.0155600`; H. Wang et al., *Comput. Phys. Commun.* 228, 178-184 (2018), `doi:10.1016/j.cpc.2018.03.016`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | DeePMD-kit Anchor |
|---|---|---|---|
| `Potential` | `80a4273845e0...` | opaque | `deepmd.calculator.DP(model=..., head=...)` (`deepmd/calculator.py:138-214`) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `atoms.get_potential_energy()` via `DP` (`deepmd/calculator.py:348-350`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `atoms.get_forces()` via `DP` (`deepmd/calculator.py:351`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `atoms.get_stress()` (`deepmd/calculator.py:356-364` computes tensile-positive `-0.5*(virial+virial.T)/V` in ASE Voigt `[0,4,8,5,2,1]`; negate by `-1` for map compression-positive `Stress`) |
