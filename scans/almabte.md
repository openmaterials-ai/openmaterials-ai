# almaBTE Representation Scan (`scans/almabte.md`)

Upstream source is official release `almabte-v1.3.2.tar.gz` (`https://almabte.bitbucket.io/downloads/almabte-v1.3.2.tar.gz`, SHA-256 `06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d`, newest file dated 2018-10-19).

License is `Apache-2.0` per `LICENSE`, `NOTICE` (`Copyright 2015-2018 The ALMA Project Developers`) and the header of each source file. The bundled code in `external/` is Eigen (primarily MPL-2.0, with some BSD and LGPL-2.1 files per `COPYING.README`), base-n and randutils (MIT), and spglib 1.9.4 and gmock 1.7.0 (BSD-3-Clause).

Primary citation is J. Carrete et al., *Comput. Phys. Commun.* 220, 351-362 (2017), `doi:10.1016/j.cpc.2017.06.023`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | almaBTE Anchor |
|---|---|---|---|
| `VolumetricHeatCapacity` | `29e324b97f31...` | `J_per_m3_per_K` | `kappa_Tsweep` CSV `Cbulk[J/m^3-K]` (`1e27 * alma::calc_cv`, `src/kappa_Tsweep.cpp:416-417,505-506`) minus `3 kB / (N_q V_cell)` for the zero-frequency Gamma acoustic modes |
| `ThermalConductivity[bte_solver=rta]` | `d79d88d53266...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaRTA_*[W/m-K]` (`alma::calc_kappa`, `src/kappa_Tsweep.cpp:453`), columns 2-7 in RTA-only mode (`400-404`, `482-487`) or 2, 4, ..., 12 in full-BTE mode (`405-412`, `490-501`) |
| `ThermalConductivity[bte_solver=direct_inverse]` | `a369d33e9643...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaBTE_*[W/m-K]` (`alma::beyondRTA::calc_kappa`, `src/kappa_Tsweep.cpp:457`), columns 3, 5, ..., 13 in full-BTE mode (`405-412`, `490-501`). `kappa_Tsweep.cpp` line 412 writes the `kappaRTA_zz` and `kappaBTE_zz` labels with no comma between them. |

## Solver, scattering and conditions checked in the v1.3.2 tarball

`<fullBTE iterative="true"/>` solves the linearised BTE with Eigen BiCGSTAB from the RTA guess, and `iterative="false"` with a partial-pivot LU factorisation (`src/beyondRTA.cpp:412-431`). Both map to `ThermalConductivity[bte_solver=direct_inverse]`, the direct or iterative LBTE node. When the relative residual exceeds 1e-3 the code prints `solution of linear system might be unstable` and still writes the tensor (`src/beyondRTA.cpp:435-439`). Such a run is not served.

With `<transportAxis/>` kappa_Tsweep writes the scalar u.kappa.u along the normalised axis, not the tensor (`src/kappa_Tsweep.cpp:390-399,468-481`). The tensor nodes are not served from projected output.

The scattering rates are three-phonon plus temperature-independent elastic two-phonon scattering from the isotope or mass-disorder g-factors, or the superlattice barrier and disorder terms (`src/kappa_Tsweep.cpp:428-451`). No boundary scattering enters kappa_Tsweep. VCAbuilder fixes the adaptive Gaussian broadening scale of the three-phonon processes at 0.1 (`src/VCAbuilder.cpp:335,794`, `src/processes.cpp:83`). VCAbuilder reads `POSCAR`, `FORCE_CONSTANTS` and `FORCE_CONSTANTS_3RD` (`src/VCAbuilder.cpp:294-304`).

`alma::calc_cv` is a sum over all q-points that gives each zero-frequency Gamma acoustic mode its classical kB (`include/bulk_properties.hpp:39-44`). `enforce_asr` sets the three Gamma acoustic frequencies to zero (`include/qpoint_grid.hpp:70-72`, `src/VCAbuilder.cpp:331`), and `bose_einstein_kernel` returns 1 for them (`include/utilities.hpp:330-331`). Cbulk therefore exceeds the harmonic heat capacity by `3 kB / (N_q V_cell)`, 75 J/(m^3 K) for Si on a 24^3 grid and about 12 percent of a Debye estimate at 10 K. The served value subtracts it. `calc_kappa` and the full BTE skip these modes (`src/bulk_properties.cpp:36-37`, `src/beyondRTA.cpp:450-456`).

All three nodes record one condition set: T, the q-grid (gridA, gridB, gridC), the SHA-256 of the .h5, and for each compound the SHA-256 of its POSCAR, FORCE_CONSTANTS, FORCE_CONSTANTS_3RD and `_metadata` and of BORN or the statement that none was used. An alloy records each constituent and the mix fractions (`src/VCAbuilder.cpp:63-64`). The fixed settings are stated with the value: natural-abundance isotope scattering always on (`include/structures.hpp:83-85`, `src/periodic_table.cpp:243-252`), no boundary scattering, and adaptive Gaussian broadening with scalebroad 0.1 and nsigma 2.83 (`include/constants.hpp:56`), against ShengBTE's default scalebroad of 1.0. For the full BTE the iterative flag and the stdout log are kept, because the residual warning goes to stdout only (`src/beyondRTA.cpp:436-439`).

VCAbuilder reads `_metadata`, which gives the 2nd-order supercell and aborts the build when missing (`src/VCAbuilder.cpp:238-263`), and `BORN` when present, which switches the grid to the polar dispersion (`src/VCAbuilder.cpp:265-277,316-324`). The manual lists BORN for polar compounds only (`doc/manual_1.3.md:225-232`).

Only bulk runs are served. kappa_Tsweep detects a superlattice from the HDF5 scattering subgroups, not from the XML (`src/kappa_Tsweep.cpp:277-293`), and then replaces the elastic rate by the superlattice terms (lines 301-370 and 431-433). The full BTE keeps the cell's isotope in-scattering terms, so the diagonal and off-diagonal elastic terms then differ (`src/beyondRTA.cpp:105-108,128-140`). The manual describes kappa_Tsweep as computing quantities of bulk media (`doc/manual_1.3.md:287`).

The CSV holds the upper triangle, and the lower triangle is filled by symmetry. kappa_Tsweep sets no stream precision, so every value carries six significant digits.

Carrete 2017 (arXiv:1704.04142 abstract) covers bulk crystals and alloys, thin films, superlattices and nm to um structures. It is not credited with v1.3.2 features.

