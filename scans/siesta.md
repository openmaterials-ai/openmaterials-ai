# SIESTA Representation Scan (`scans/siesta.md`)

Upstream source is `gitlab.com/siesta-project/siesta` tag `5.4.2` at commit `e486d12067b96ff688179f0496d0ec21b6fae0ab`.

License is `GPL-3.0-only` per `COPYING` (GNU GPL Version 3) and `Src/siesta.F:3-5`.

Primary citation per `README.md:12-13` is A. Garcia et al., *J. Chem. Phys.* 152, 204108 (2020), `doi:10.1063/5.0005077` (original paper: J. M. Soler et al., *J. Phys.: Condens. Matter* 14, 2745 (2002), `doi:10.1088/0953-8984/14/11/302`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SIESTA Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `input.fdf` `LatticeConstant`, `LatticeVectors`, `AtomicCoordinatesAndAtomicSpecies` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `siesta: Total =` (`Src/write_subs.F:627`, printed directly in eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `siesta: Atomic forces (eV/Ang):` (`Src/write_subs.F:781,818`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | `siesta: Stress tensor (static) (eV/Ang**3):` (`Src/write_subs.F:149-153,230-252`, tensile-positive since `Psol = -Tr(stress)/3`; negate by `-1` for map compression-positive `Stress`) |
