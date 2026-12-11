# SIESTA Representation Scan (`scans/siesta.md`)

Upstream source is `gitlab.com/siesta-project/siesta` tag `5.4.2` at commit `e486d12067b96ff688179f0496d0ec21b6fae0ab` (2025-12-16, https://gitlab.com/siesta-project/siesta/-/commit/e486d12067b96ff688179f0496d0ec21b6fae0ab).

License: SIESTA 5.4.2: GPL-3.0-only (source headers refer to COPYING, the GNU GPL version 3). The evidence is `COPYING` (GNU GPL Version 3) and the headers at `Src/siesta.F:3-5` and `Src/write_subs.F:3-5`.

The primary citation is J. M. Soler et al., *J. Phys.: Condens. Matter* 14, 2745 (2002), `doi:10.1088/0953-8984/14/11/302`, which siesta adds at run time (`Src/siesta_init.F:272`). `README.md:12-13` lists it as the original paper and A. Garcia et al., *J. Chem. Phys.* 152, 204108 (2020), `doi:10.1063/5.0005077`, as the latest paper.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SIESTA Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `input.fdf` `LatticeConstant` with `LatticeVectors` or `LatticeParameters` (`Src/redcel.F:51-53`), `AtomicCoordinatesFormat` (default Bohr, `Src/coor.F:74-75`), `AtomicCoordinatesAndAtomicSpecies` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | `siesta: FreeEng =` line of the final decomposition (`Src/write_subs.F:337-361`) minus `siesta: Ekinion =` (`Src/write_subs.F:358`), read only after `siesta: Final energy (eV):` (`Src/write_subs.F:611`) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `<SystemLabel>.FA`, written by `iofa` (`Src/write_subs.F:786`, `Src/iofa.f90:43-51`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | final `siesta: Stress tensor (static) (eV/Ang**3):` block (`Src/write_subs.F:229-231`), tensile-positive since `Psol = -Tr(stress)/3` (`Src/write_subs.F:251`), served times -1 |

## Single-point, completed runs

MD.TypeOfRun CG, Broyden or FIRE (the default CG) sets idyn = 0 (`Src/read_options.F90:1281-1296`). With MD.Steps 0, the default (`Src/read_options.F90:1334-1335`), the step loop runs from 0 to 0 and one geometry is computed (`Src/siesta_init.F:687-689`). Relaxations, MD and FC runs compute values at other geometries and are not served. MD.UseSaveXV, MD.UseSaveZM and UseSaveData replace the .fdf coordinates (`Src/struct_init.F:84-86,131-132`) and are not served. The energy decomposition also prints at the first SCF iteration (`Src/write_subs.F:337`), so values are read only when stdout holds the `siesta: Final energy (eV):` block (`Src/write_subs.F:611`). SCF.MustConverge defaults to true (`Src/read_options.F90:474`), and then an unconverged SCF stops the run. With SCF.MustConverge false, siesta prints `SCF_NOT_CONV: SCF did not converge` to stdout and MESSAGES and still reaches the final block (`Src/siesta_forces.F90:605-623`, `Src/siesta_handlers_m.F90:156-161`). Such runs are not served.

Coordinates are in the unit named by AtomicCoordinatesFormat, Bohr by default (`Src/coor.F:74-75`). The cell is LatticeConstant times LatticeVectors or a LatticeParameters block (`Src/redcel.F:51-53`), and SIESTA builds a molecule cell when neither is given (`Src/redcel.F:99-101`).

The k-mesh comes from the kgrid.MonkhorstPack block, else kgrid.Cutoff, else kgrid.File, and is Gamma only when none is given (`Src/kpoint_t.F90:132-153,264-286`). The condition set hashes the .fdf, every file pulled in with `%include`, a keyword redirection such as `KgridCutoff < file` or a block redirection `%block ... < file` (`Docs/tex/sections/FDF.tex:68-74`), the kgrid.File, the pseudopotentials and, with User.Basis (`Src/initatom.f:80`), the .ion files. Hashing the expanded fdf log covers the .fdf and its included files.

ASE's SIESTA reader maps `siesta: Etot` to `energy` and FreeEng to `free_energy`, so its `get_potential_energy()` is not the served value.

## Energy and license notes

The final energy decomposition prints `siesta: Etot =` as Etot + Ekinion and `siesta: FreeEng =` as FreeE + Ekinion (`Src/write_subs.F:337-361`), and the `Final energy` block prints `siesta: Total =` as Etot + Ekinion (`Src/write_subs.F:627`). FreeE = Etot - kB*T*Entropy + E_bulk_bias (`Src/m_energies.F90:167`). ElectronicTemperature defaults to 300 K (`Src/read_options.F90:1020`) with Fermi-Dirac occupations (`Src/fermid.F:426`), so Etot and FreeE differ in a default run. The manual states that the forces are derivatives of the free energy (`Docs/tex/sections/Options/Electronic_structure.tex:531-534`). TotalEnergy therefore serves FreeEng minus Ekinion, the QE, CP2K and ABINIT convention on the node. Ekinion is set only by the MD integrators (`Src/siesta_move.F:230-315`). E_bulk_bias is nonzero only with BulkBias.V (`Src/velocity_shift.F90:87-88`), and such runs are not served.

Etot sums the kinetic, pseudopotential, spin-orbit, Hartree, exchange-correlation, external-field, DFT+U, DFT-D3 and other correction terms (`Src/m_energies.F90:150-152`). An EggBoxRemove block subtracts a fitted grid correction from Etot and the forces (`Src/eggbox.F:95`, `Src/state_analysis.F:99-104,121-122`).

The stdout force rows print only with Write.Forces, which defaults to LongOutput (`Src/read_options.F90:1858`, `Src/write_subs.F:781-784`). The final `siesta: Atomic forces` block prints only when the largest force exceeds MD.MaxForceTol (`write_subs.F:817-822`). The served forces come from `<SystemLabel>.FA`, which `iofa` writes in eV/Ang with nine significant digits (`write_subs.F:786`, `Src/iofa.f90:43-51`).

The final block prints the static stress unconditionally (`Src/write_subs.F:229-231`). It excludes the ionic kinetic stress, which only `Stress tensor (total)` adds (`Src/state_analysis.F:160-171`). Stress is served only for structures periodic in three dimensions. TranSiesta runs print `ts:` energies and forces from the NEGF density (`write_subs.F:362-371,917-963`) and are not served.

All nodes record one condition set: the hashes above, AtomicCoordinatesFormat, XC.functional and XC.authors (default LDA and PZ, `Src/read_xc_info.F:104-105`), PAO.BasisSize (default DZP, `Src/basis_specs.f:206,1508`) and PAO.EnergyShift (default 0.01 Ry, `Src/atom.F:57`) or a PAO.Basis block, MeshCutoff (default 300 Ry) and DM.Tolerance (default 1e-4) (`Src/read_options.F90:449,685`), the k-mesh keys, ElectronicTemperature and OccupationFunction, Spin, SolutionMethod (default diagon, `read_options.F90:851`), the DFTD3 switch (`read_options.F90:795`) and any EggBoxRemove block.

The Garcia 2020 application follows its arXiv abstract (2006.01270: spin-orbit coupling, ballistic transport, DFT+U and hybrid functionals, TDDFT, reduced-scaling solvers, DFPT). The Soler 2002 application follows its arXiv abstract (cond-mat/0111138: numerical LCAO basis, real-space grid, order-N cost, forces and stresses for relaxation and MD).

`COPYING` is the GNU GPL version 3 text. The source headers (`Src/siesta.F:3-5`) name the GNU General Public License and point to `COPYING` with no version number and no or-later clause. 2b-revenue-legal settled the SPDX id as `GPL-3.0-only` on 2026-12-10. The GitLab project API reports `gpl-3.0` (GNU General Public License v3.0 only), and the conda-forge siesta-feedstock recipe gives `license: GPL-3.0-only`. Bundled components keep their own terms per `NOTICE.txt`: ELPA routines, the fdf library, fdict (MPL-2.0, `Src/fdict/LICENSE`), ncdf (LGPL-3.0, `Src/ncdf/LICENSE`), and the BSD-style `Src/Libs` and `MatrixSwitch`. Pseudopotential sets such as PseudoDojo carry their own terms.
