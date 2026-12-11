# SIESTA Representation Scan (`scans/siesta.md`)

Upstream source is `gitlab.com/siesta-project/siesta` tag `5.4.2` at commit `e486d12067b96ff688179f0496d0ec21b6fae0ab` (2025-12-16, https://gitlab.com/siesta-project/siesta/-/commit/e486d12067b96ff688179f0496d0ec21b6fae0ab).

License: SIESTA 5.4.2: GPL-3.0-only (source headers refer to COPYING, the GNU GPL version 3). The evidence is `COPYING` (GNU GPL Version 3) and the headers at `Src/siesta.F:3-5` and `Src/write_subs.F:3-5`.

Primary citation per `README.md:12-13` is A. Garcia et al., *J. Chem. Phys.* 152, 204108 (2020), `doi:10.1063/5.0005077` (original paper: J. M. Soler et al., *J. Phys.: Condens. Matter* 14, 2745 (2002), `doi:10.1088/0953-8984/14/11/302`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (4)

| Node | UID | Served Unit | SIESTA Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `input.fdf` `LatticeConstant`, `LatticeVectors`, `AtomicCoordinatesAndAtomicSpecies` |
| `TotalEnergy` | `cf5a36298543...` | `ev` | last `siesta: FreeEng =` line (`Src/write_subs.F:337-361`) minus `siesta: Ekinion =` (line 358) |
| `Forces` | `9c5a2fdedab6...` | `eV_per_A` | `<SystemLabel>.FA`, rewritten by `iofa` at every geometry step (`Src/write_subs.F:786`, `Src/iofa.f90:43-51`) |
| `Stress` | `183e66d4e443...` | `eV_per_A3` | final `siesta: Stress tensor (static) (eV/Ang**3):` block (`Src/write_subs.F:229-231`), tensile-positive since `Psol = -Tr(stress)/3` (line 251), served times -1 |

## Energy and license notes

The final energy decomposition prints `siesta: Etot =` as Etot + Ekinion and `siesta: FreeEng =` as FreeE + Ekinion (`Src/write_subs.F:337-361`), and the `Final energy` block prints `siesta: Total =` as Etot + Ekinion (line 627). FreeE = Etot - kB*T*Entropy + E_bulk_bias (`Src/m_energies.F90:167`). ElectronicTemperature defaults to 300 K (`Src/read_options.F90:1020`) with Fermi-Dirac occupations (`Src/fermid.F:426`), so Etot and FreeE differ in a default run. The manual states that the forces are derivatives of the free energy (`Docs/tex/sections/Options/Electronic_structure.tex:531-534`). TotalEnergy therefore serves FreeEng minus Ekinion, the QE, CP2K and ABINIT convention on the node. Ekinion is set only by the MD integrators (`Src/siesta_move.F:230-315`). E_bulk_bias is nonzero only with BulkBias.V (`Src/velocity_shift.F90:87-88`), and such runs are not served.

Etot sums the kinetic, pseudopotential, Hartree, exchange-correlation, DFT+U and DFT-D3 terms (`Src/m_energies.F90:150-152`). An EggBoxRemove block subtracts a fitted grid correction from Etot and the forces (`Src/eggbox.F:95`, `Src/state_analysis.F:99-104,121-122`).

The stdout force rows print only with Write.Forces, which defaults to LongOutput (`Src/read_options.F90:1858`, `Src/write_subs.F:781-784`). The final `siesta: Atomic forces` block prints only when the largest force exceeds MD.MaxForceTol (`write_subs.F:817-822`). The served forces come from `<SystemLabel>.FA`, which `iofa` rewrites at every geometry step in eV/Ang with nine significant digits (`write_subs.F:786`, `Src/iofa.f90:43-51`).

The final block prints the static stress unconditionally (`Src/write_subs.F:229-231`). It excludes the ionic kinetic stress, which only `Stress tensor (total)` adds (`Src/state_analysis.F:160-171`). Stress is served only for structures periodic in three dimensions. TranSiesta runs print `ts:` energies and forces from the NEGF density (`write_subs.F:362-371,917-963`) and are not served.

All nodes record one condition set: the SHA-256 of the .fdf and of every pseudopotential file, XC.functional and XC.authors (default LDA and PZ, `Src/read_xc_info.F:104-105`), PAO.BasisSize (default DZP, `Src/basis_specs.f:206,1508`) and PAO.EnergyShift (default 0.01 Ry, `Src/atom.F:57`) or a PAO.Basis block, MeshCutoff (default 300 Ry) and DM.Tolerance (default 1e-4) (`Src/read_options.F90:449,685`), the kgrid.MonkhorstPack block, ElectronicTemperature and OccupationFunction, Spin, SolutionMethod (default diagon, `read_options.F90:851`), the DFTD3 switch (`read_options.F90:795`) and any EggBoxRemove block.

The Garcia 2020 application follows its abstract (spin-orbit coupling, ballistic transport, DFT+U and hybrid functionals, TDDFT, reduced-scaling solvers, DFPT). The Soler 2002 application follows its arXiv abstract (cond-mat/0111138: numerical LCAO basis, real-space grid, order-N cost, forces and stresses for relaxation and MD).

`COPYING` is the GNU GPL version 3 text. The source headers (`Src/siesta.F:3-5`) name the GNU General Public License and point to `COPYING` with no version number and no or-later clause. 2b-revenue-legal settled the SPDX id as `GPL-3.0-only` on 2026-12-10. Upstream GitLab and conda-forge give the same id.
