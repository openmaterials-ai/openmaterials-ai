# PySCF and GPU4PySCF representation scan

Primary-source scan of `pyscf/pyscf` (commit `dc78c7b13b4384c5c862c443c99311a6164a26f0`, `Apache-2.0`) and `pyscf/gpu4pyscf` (commit `24902ae62e8512a43b944c344f82f2c1e279292e`, `Apache-2.0`). Companion machine-readable file: `scans/pyscf.json`.

## Summary

PySCF, with its GPU backend GPU4PySCF, is an Apache-2.0 quantum chemistry package. It maps onto ORCA's five molecular nodes and adds BondDissociationEnergy and ReactionEnergy. Following the non-duplication rule, this contribution adds zero new map nodes and zero new map edges, reusing seven existing nodes across the Ground state, Molecular, and Stability tiers:

| Map node | Native PySCF / GPU4PySCF API | Native -> served |
|---|---|---|
| `TotalEnergy` | `mf.e_tot` (`pyscf.dft.RKS` / `gpu4pyscf.dft.rks.RKS`) | Hartree -> `ev` |
| `Forces` | `-mf.nuc_grad_method().kernel()` | Hartree/bohr -> `eV_per_A` |
| `HOMOLUMOGap` | `mf.mo_energy[lumo] - mf.mo_energy[homo]` | Hartree -> `ev` |
| `BondDissociationEnergy` | `E(A) + E(B) - E(AB)` | Hartree -> `ev` |
| `MolecularFrequency` | `harmonic_analysis(mol, mf.Hessian().kernel(), imaginary_freq=False)["freq_wavenumber"]` | `cm^-1` -> `inverse_cm` |
| `ReactionBarrier[construction=neb_mep]` | `ase.mep` NEB with `pyscf.pbc.tools.pyscf_ase.PySCF` as the ASE calculator (PySCF has no NEB of its own) | eV from the calculator |
| `ReactionEnergy` | `sum(nu_p E_p) - sum(nu_r E_r)` | Hartree -> `ev` |

## Convention guards

- All-electron Gaussian-basis energy zero (`basis=per_molecule`, `electron_treatment=all_electron`): never subtract a PySCF total energy against a periodic pseudopotential (QE/VASP) or MLIP total energy.
- Analytic gradients return `dE/dR` in Hartree/bohr. Forces require the `-1` sign flip (`F = -dE/dR`) and CODATA conversion to `eV/A`.
- Molecular harmonic frequencies are spectroscopic wavenumbers in `cm^-1` (`inverse_cm`), with imaginary modes negative (`harmonic_analysis(..., imaginary_freq=False)`), counted by `freq_error`.
- Functional, basis set, density-fitting auxiliary basis, grid level, charge, and `mol.spin` (`2S = N_alpha - N_beta`, the multiplicity minus one) are required provenance.

## Deferred quantities

- Molecular polarizability (`mf.Polarizability().polarizability()`) and dipole moment (`mf.dip_moment()`) stay deferred until molecular optical/electrostatic nodes land on the map.
