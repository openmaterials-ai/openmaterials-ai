r"""PySCF and GPU4PySCF (open-source molecular quantum chemistry) adapter specs.

Anchored in ``scans/pyscf.json`` (primary sources: ``pyscf/pyscf`` commit
``dc78c7b13b43`` and ``pyscf/gpu4pyscf`` commit ``24902ae62e85``, both
Apache-2.0). Reuses seven existing map nodes across Ground state, Molecular,
and Stability with zero new nodes and zero map identity churn:

  operator Space                         PySCF / GPU4PySCF API                      native -> served
  -------------------------------------  -----------------------------------------  ----------------
  TotalEnergy                            mf.e_tot (RKS/UKS/RHF/UHF, density_fit)    Hartree -> eV
  Forces                                 -mf.nuc_grad_method().kernel()             Hartree/bohr -> eV/A
  HOMOLUMOGap                            mo_energy[lumo] - mo_energy[homo]          Hartree -> eV
  BondDissociationEnergy                 E(A) + E(B) - E(AB)                        Hartree -> eV
  MolecularFrequency                     harmonic_analysis(mol, Hessian)['freq...'] cm^-1 -> inverse_cm
  ReactionBarrier[construction=neb_mep]  E(TS_mep) - E(reactant) on PySCF PES       Hartree -> eV
  ReactionEnergy                         sum(nu_p E_p) - sum(nu_r E_r)              Hartree -> eV
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import FORCES, TOTAL_ENERGY
from omai.molecular.operator.edges import (
    compute_bond_dissociation,
    compute_homo_lumo_gap,
    compute_molecular_frequencies,
    compute_reaction_barrier,
)
from omai.molecular.operator.nodes import (
    BOND_DISSOCIATION_ENERGY,
    HOMO_LUMO_GAP,
    MOLECULAR_FREQUENCY,
    REACTION_BARRIER,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)
from omai.stability.operator.edges import compute_reaction_energy
from omai.stability.operator.nodes import REACTION_ENERGY


PYSCF_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="pyscf",
    observable_units={"E_tot": "ev"},
    code_api={"E_tot": "mf.e_tot from pyscf.dft.RKS/UKS or gpu4pyscf.dft.rks.RKS, Hartree (served in eV)"},
    notes=(
        "Converged molecular SCF total energy mf.e_tot in Hartree (Eh), served "
        "in eV (CODATA Hartree-to-eV conversion). All-electron Gaussian-basis "
        "per-molecule energy zero (basis=per_molecule, electron_treatment="
        "all_electron; or ECP when an effective core potential is named). "
        "FORBIDDEN cross-substrate subtraction against periodic pseudopotential "
        "(QE/VASP) or MLIP totals. Required provenance: xc functional, basis, "
        "auxbasis (density fitting), grid_level, charge, spin (2S), and CPU vs "
        "gpu4pyscf CUDA backend."
    ),
)


PYSCF_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="pyscf",
    observable_units={"F": "eV_per_A"},
    code_api={"F": "-mf.nuc_grad_method().kernel(), Hartree/bohr (served in eV/A)"},
    notes=(
        "Analytic nuclear forces F = -dE/dR from mf.nuc_grad_method().kernel() "
        "(CPU PySCF or CUDA GPU4PySCF). Native gradient is dE/dR in "
        "Hartree/bohr; the -1 sign flip and Hartree/bohr -> eV/A conversion are "
        "representation-layer."
    ),
)


PYSCF_HOMO_LUMO_GAP = SpaceRepresentationSpec(
    space=HOMO_LUMO_GAP,
    representation_name="pyscf",
    observable_units={"E_gap_mol": "ev"},
    code_api={"E_gap_mol": "mf.mo_energy[lumo] - mf.mo_energy[homo] from converged MO eigenvalues, Hartree (served in eV)"},
    notes=(
        "Frontier molecular orbital gap lumo - homo from mf.mo_energy and "
        "mf.mo_occ (for UKS, report alpha/beta or overall spin-resolved frontier "
        "gap in provenance). Native Hartree, served eV. Distinct from periodic "
        "BandGap; strongly dependent on xc functional and basis."
    ),
)


PYSCF_BOND_DISSOCIATION_ENERGY = SpaceRepresentationSpec(
    space=BOND_DISSOCIATION_ENERGY,
    representation_name="pyscf",
    observable_units={"BDE": "ev"},
    code_api={"BDE": "E(A) + E(B) - E(AB) from converged PySCF / GPU4PySCF SCF energies, Hartree (served in eV)"},
    notes=(
        "Electronic homolytic bond dissociation energy from separate converged "
        "fragment and parent calculations at identical (xc, basis, auxbasis, "
        "grid_level); record open-shell spin multiplicity (UKS) for radical "
        "fragments and whether BSSE or ZPE corrections are included."
    ),
)


PYSCF_MOLECULAR_FREQUENCY = SpaceRepresentationSpec(
    space=MOLECULAR_FREQUENCY,
    representation_name="pyscf",
    observable_units={"nu_mol": "inverse_cm"},
    code_api={"nu_mol": "pyscf.hessian.thermo.harmonic_analysis(mol, mf.Hessian().kernel())['freq_wavenumber'], cm^-1"},
    notes=(
        "Harmonic normal-mode wavenumbers in cm^-1 (canonical inverse_cm) from "
        "analytic Hessian diagonalization (CPU PySCF or CUDA GPU4PySCF). "
        "Imaginary modes (complex entries in PySCF harmonic_analysis) are "
        "serialized negative cm^-1 so n_imaginary gives saddle order (0 minimum, "
        "1 first-order TS). Spectroscopic wavenumber nu-tilde = nu/c, distinct "
        "from periodic phonon Frequency."
    ),
)


PYSCF_REACTION_BARRIER = SpaceRepresentationSpec(
    space=REACTION_BARRIER,
    representation_name="pyscf",
    observable_units={"E_barrier": "ev"},
    code_api={"E_barrier": "E(TS_mep) - E(reactant) along a NEB/MEP evaluated with PySCF / GPU4PySCF, Hartree (served in eV)"},
    notes=(
        "Reaction barrier along a minimum-energy path evaluated on a PySCF / "
        "GPU4PySCF potential energy surface (consistent xc, basis, auxbasis, "
        "grid_level across reactant and saddle images). Never mix with periodic "
        "or MLIP energies."
    ),
)


PYSCF_REACTION_ENERGY = SpaceRepresentationSpec(
    space=REACTION_ENERGY,
    representation_name="pyscf",
    observable_units={"dE_rxn": "ev"},
    code_api={"dE_rxn": "sum(nu_p E_p) - sum(nu_r E_r) from converged PySCF / GPU4PySCF total energies, Hartree (served in eV)"},
    notes=(
        "Stoichiometric reaction energy across molecules computed at one common "
        "(xc, basis, auxbasis, grid_level) level of theory in PySCF / GPU4PySCF. "
        "All-electron per-molecule basis; never mix across codes or basis sets."
    ),
)


_PYSCF_METHOD_CHOICES = {
    "functional_basis": (
        "xc functional (via Libxc/XCFun, e.g. PBE, B3LYP, PBE0, wB97X-D, r2SCAN) "
        "and Gaussian basis set (e.g. def2-SVP, def2-TZVP, cc-pVTZ) plus "
        "density-fitting auxiliary basis (def2-universal-jkfit)."
    ),
    "grid_and_scf": (
        "numerical quadrature grid level (mf.grids.level), SCF convergence "
        "threshold (conv_tol), charge, and spin multiplicity (2S)."
    ),
    "execution_backend": (
        "CPU PySCF or native CUDA GPU4PySCF (float64 SCF, gradients, and "
        "analytic Hessians via CuPy/cuTENSOR)."
    ),
}


PYSCF_COMPUTE_HOMO_LUMO_GAP = OperatorRepresentationSpec(
    operator=compute_homo_lumo_gap,
    representation_name="pyscf",
    discretization_choices=_PYSCF_METHOD_CHOICES,
    notes="Converged RKS/UKS orbital eigenvalues in PySCF / GPU4PySCF reduced to LUMO - HOMO in eV.",
)

PYSCF_COMPUTE_MOLECULAR_FREQUENCIES = OperatorRepresentationSpec(
    operator=compute_molecular_frequencies,
    representation_name="pyscf",
    discretization_choices=_PYSCF_METHOD_CHOICES,
    notes="Analytic Hessian diagonalization via pyscf.hessian.thermo.harmonic_analysis (CPU or GPU4PySCF).",
)

PYSCF_COMPUTE_BOND_DISSOCIATION = OperatorRepresentationSpec(
    operator=compute_bond_dissociation,
    representation_name="pyscf",
    discretization_choices=_PYSCF_METHOD_CHOICES,
    notes="Matched-level molecular DFT fragment difference E(A) + E(B) - E(AB) in PySCF / GPU4PySCF.",
)

PYSCF_COMPUTE_REACTION_BARRIER = OperatorRepresentationSpec(
    operator=compute_reaction_barrier,
    representation_name="pyscf",
    discretization_choices=_PYSCF_METHOD_CHOICES,
    notes="NEB/MEP saddle-minus-reactant barrier evaluated on a PySCF / GPU4PySCF PES.",
)

PYSCF_COMPUTE_REACTION_ENERGY = OperatorRepresentationSpec(
    operator=compute_reaction_energy,
    representation_name="pyscf",
    discretization_choices=_PYSCF_METHOD_CHOICES,
    notes="Matched-level stoichiometric reaction energy difference in PySCF / GPU4PySCF.",
)
