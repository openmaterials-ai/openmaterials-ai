# DFTB+ Representation Scan (`scans/dftbplus.md`)

Upstream source is `dftbplus/dftbplus` tag `26.1` at commit `edc91a06bcd72eec31e0e4eefe375d02f7f0c546` (2026-11-20, https://github.com/dftbplus/dftbplus/commit/edc91a06bcd72eec31e0e4eefe375d02f7f0c546).

License is `LGPL-3.0-or-later` per `LICENSE:4-7` (version 3 or any later version), `CITATION.cff:15`, `COPYING.LESSER`, and `README.rst:149-153`.

Primary citation per `CITATION.cff:113-219` is B. Hourahine et al., *J. Phys. Chem. A* 129, 5373-5390 (2025), `doi:10.1021/acs.jpca.5c01146` (earlier overview: B. Hourahine et al., *J. Chem. Phys.* 152, 124101 (2020), `doi:10.1063/1.5143190`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | DFTB+ Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `dftb_in.hsd` `Geometry = GenFormat` (`S` or `F` periodic Angstrom) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `detailed.out` `'Total energy'` (`src/dftbp/dftbplus/mainio.F90:3534,6193`, printed in H and eV) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `detailed.out` `'Total Forces'` (`mainio.F90:3704-3708`, `-derivs` in Hartree/bohr) |
| `Stress` | `183e66d4e443...` | `GPa` | `detailed.out` `'Total stress tensor'` (`mainio.F90:3711-3714`, compression-positive per `main.F90:7753-7754,7801`, converted to GPa via `au__pascal * 1e-9` without negation) |
