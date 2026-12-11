# almaBTE Representation Scan (`scans/almabte.md`)

Upstream source is official release `almabte-v1.3.2.tar.gz` (`https://almabte.bitbucket.io/downloads/almabte-v1.3.2.tar.gz`, SHA-256 `06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d`, newest file dated 2018-10-19).

License is `Apache-2.0` per `LICENSE`, `NOTICE` (`Copyright 2015-2018 The ALMA Project Developers`) and the header of each source file. The bundled code in `external/` is Eigen (primarily MPL-2.0, with some BSD and LGPL-2.1 files per `COPYING.README`), base-n and randutils (MIT), and spglib 1.9.4 and gmock 1.7.0 (BSD-3-Clause).

Primary citation is J. Carrete et al., *Comput. Phys. Commun.* 220, 351-362 (2017), `doi:10.1016/j.cpc.2017.06.023`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | almaBTE Anchor |
|---|---|---|---|
| `VolumetricHeatCapacity` | `29e324b97f31...` | `J_per_m3_per_K` | `kappa_Tsweep` CSV `Cbulk[J/m^3-K]` (`1e27 * alma::calc_cv`, `src/kappa_Tsweep.cpp:417,506`) |
| `ThermalConductivity[bte_solver=rta]` | `d79d88d53266...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaRTA_*[W/m-K]` (`alma::calc_kappa`, `src/kappa_Tsweep.cpp:402,453`) |
| `ThermalConductivity[bte_solver=direct_inverse]` | `a369d33e9643...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaBTE_*[W/m-K]` (`alma::beyondRTA::calc_kappa`, `src/kappa_Tsweep.cpp:407-412,457`; note line-412 missing-comma header bug between `kappaRTA_zz` and `kappaBTE_zz`) |

## Solver, scattering and conditions checked in the v1.3.2 tarball

`<fullBTE iterative="true"/>` solves the linearised BTE with Eigen BiCGSTAB from the RTA guess, and `iterative="false"` with a partial-pivot LU factorisation (`src/beyondRTA.cpp:412-431`). Both map to `ThermalConductivity[bte_solver=direct_inverse]`, the direct or iterative LBTE node. When the relative residual exceeds 1e-3 the code prints `solution of linear system might be unstable` and still writes the tensor (`src/beyondRTA.cpp:435-439`). Such a run is not served.

With `<transportAxis/>` kappa_Tsweep writes the scalar u.kappa.u along the normalised axis, not the tensor (`src/kappa_Tsweep.cpp:390-399,468-481`). The tensor nodes are not served from projected output.

The scattering rates are three-phonon plus temperature-independent elastic two-phonon scattering from the isotope or mass-disorder g-factors, or the superlattice barrier and disorder terms (`src/kappa_Tsweep.cpp:428-451`). No boundary scattering enters kappa_Tsweep. VCAbuilder fixes the adaptive Gaussian broadening scale of the three-phonon processes at 0.1 (`src/VCAbuilder.cpp:335,794`, `src/processes.cpp:83`). VCAbuilder reads `POSCAR`, `FORCE_CONSTANTS` and `FORCE_CONSTANTS_3RD` (`src/VCAbuilder.cpp:294-304`).

`alma::calc_cv` is the harmonic constant-volume heat capacity, a Bose-Einstein sum over the q-grid divided by the cell volume in nm^3 (`include/bulk_properties.hpp:32-48`).

All three nodes record one condition set: T, the q-grid (gridA, gridB, gridC), the compound or alloy with the SHA-256 of its POSCAR and force-constant files, the superlattice UID if any, and for the full BTE the iterative flag.

Carrete 2017 (arXiv:1704.04142 abstract) covers bulk crystals and alloys, thin films, superlattices and nm to um structures. It is not credited with v1.3.2 features.

