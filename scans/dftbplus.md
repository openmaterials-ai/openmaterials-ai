# DFTB+ Representation Scan (`scans/dftbplus.md`)

Upstream source is `dftbplus/dftbplus` tag `26.1` at commit `edc91a06bcd72eec31e0e4eefe375d02f7f0c546` (2026-11-20, https://github.com/dftbplus/dftbplus/commit/edc91a06bcd72eec31e0e4eefe375d02f7f0c546).

License is `LGPL-3.0-or-later` per `LICENSE:4-7` (version 3 or any later version), `CITATION.cff:15`, `COPYING.LESSER`, and `README.rst:149-153`.

Primary citation per `CITATION.cff:113-219` is B. Hourahine et al., *J. Phys. Chem. A* 129, 5373-5390 (2025), `doi:10.1021/acs.jpca.5c01146` (earlier overview: B. Hourahine et al., *J. Chem. Phys.* 152, 124101 (2020), `doi:10.1063/1.5143190`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | DFTB+ Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `dftb_in.hsd` `Geometry = GenFormat` (type `C` cluster, `S` periodic Cartesian or `F` periodic fractional, lattice vectors in Angstrom) |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `detailed.out` `'Total energy'` (`src/dftbp/dftbplus/mainio.F90:3534,6193`, printed in H and eV, Etotal only) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `detailed.out` `'Total Forces'` (`mainio.F90:3703-3708`, `-derivs` in Hartree/bohr, needs `Analysis { PrintForces = Yes }`, equal to `-dEMermin/dR`) |
| `Stress` | `183e66d4e443...` | `GPa` | `detailed.out` `'Total stress tensor'` (`mainio.F90:3709-3714`, static runs only, compression-positive per `main.F90:7753-7754`, periodic runs with `PrintForces` only, converted to GPa via `au__pascal * 1e-9` without negation) |

## Energy variant, printed blocks, stress scope and Hamiltonian

`detailed.out` prints up to five energies (`mainio.F90:3534-3546`): `Total energy` (Etotal), `Extrapolated to 0` (Ezero), `Total Mermin free energy` (EMermin), `Force related energy` (EForceRelated) and, for a periodic run under external pressure, `Gibbs free energy`. `Etotal = Eelec + Erep + eDisp + eHalogenX`, `EMermin = Etotal - TS`, `Ezero = Etotal - TS/2`, `EGibbs = EMermin + pV` and `EForceRelated = EGibbs - N*Ef` (`src/dftbp/dftb/getenergies.F90:377-385`). TotalEnergy serves Etotal. The others are different quantities and are not this node. The pV and N*Ef terms do not depend on the atomic positions, so the forces are `-dEMermin/dR` and match Etotal when the electronic temperature is zero. Etotal is the internal energy at the smeared occupations, a third convention on the node after the smeared free energy (QE, CP2K, ABINIT) and the zero-smearing extrapolation (VASP, GPAW).

`detailed.out` prints `Total Forces` and `Total stress tensor` only with `Analysis { PrintForces = Yes }` (`parser.F90:5700`, `initprogram.F90:2060`, `mainio.F90:3703,3709`). The keyword was `CalculateForces` before release 24.1. A 26.1 input that still uses it halts unless it sets an old `ParserVersion` (`oldcompat.F90:915-919`). A geometry optimisation computes forces but does not print these blocks.

DFTB+ computes stress only for a periodic run with forces, and not with NEGF transport, a hybrid functional or external point charges (`src/dftbp/dftbplus/initprogram.F90:1532,1840,2178-2179`). Stress is served only from a static run (`writeDetailedOut4`, `mainio.F90:3709-3714`). In MD, `detailed.out` prints a tensor that includes the ionic kinetic stress (`main.F90:8156`, `writeDetailedOut5` at `mainio.F90:3793-3797`). That tensor is not this node.

26.1 runs DFTB with a Slater-Koster set or xTB with `Method` GFN1-xTB, GFN2-xTB or IPEA1-xTB (`parser.F90:1191-1205,1824-1829`). SCC defaults to No for DFTB and Yes for xTB (`parser.F90:1407,1852`). The electronic temperature defaults to 0 for DFTB and 300 K for xTB (`parser.F90:6002-6007`). The ground-state conditions record the Hamiltonian and method, SCC, the Filling method (Fermi, Gaussian or MethfesselPaxton, `parser.F90:2673`) and temperature, and the dispersion model (SlaterKirkwood, LennardJones, DftD3, SimpleDftD3, DftD4, TS or MBD, `parser.F90:4345-4368`). By default the derivatives of the Slater-Koster integrals are finite differences (`Differentiation = FiniteDiff`, `parser.F90:3663-3670`).

Slater-Koster sets are not part of DFTB+. They are downloaded from dftb.org, and DFTB+ asks users to cite each set's reference publication (`README.rst:96-100,127-128`).
