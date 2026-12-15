"""Quantum ESPRESSO (projwfc.x and pwcond.x) adapter specs for electronic transport.

Extends the Quantum ESPRESSO representation (`qe`) to electronic density of
states (projwfc.x) and zero-bias coherent Landauer-Buttiker ballistic
conductance (pwcond.x, Smogunov, Dal Corso & Tosatti, Phys. Rev. B 70, 045417
(2004), doi:10.1103/PhysRevB.70.045417):

  operator Space        QE artifact                                            unit
  --------------------  -----------------------------------------------------  -------
  ElectronicDOS         projwfc.x <filpdos>.pdos_tot total & projected DOS     per_ev
  BallisticConductance  pwcond.x scattering-matrix transmission at E_F * e^2/h siemens

Conventions and mandatory constraints pinned down by this module:

  * ElectronicDOS (projwfc.x): reads the total electronic density of states
    dos(E) (and projected PDOS breakdown) from <filpdos>.pdos_tot in states/eV
    per cell on the electron energy axis E (eV), matching the canonical
    ElectronicDOS axis (E_dos in ev, values in per_ev). Collinear spin-polarized
    runs write dosup(E) and dosdw(E) separately; total DOS is their sum.
  * BallisticConductance (pwcond.x):
      - Pseudopotential restriction (MANDATORY): pwcond.x supports ONLY
        norm-conserving (NC) and ultrasoft (USPP) pseudopotentials; PAW
        pseudopotentials are unsupported and must be excluded.
      - Geometry and periodicity: transport axis along z orthogonal to the
        transverse periodic cell vectors (a_1 . z_hat = a_2 . z_hat = 0),
        first atomic layer of the left lead and scattering region anchored at
        z = 0 (z=0 first-layer convention), and strict lead periodicity along
        z matching the semi-infinite left/right lead unit cells (bdl, bds, bdr).
      - MPI parallelization: single-pool execution (-npool 1) with a
        power-of-two MPI rank count for stable complex-band scattering solves.
      - Spin-unambiguous trace convention: G_bal = (e^2 / h) * sum_{k_||}
        w_{k_||} Tr[t^dagger(k_||, E_F) t(k_||, E_F)] with sum w_{k_||} = 1.
        For spin-degenerate (nspin=1) pwcond.x reports single-spin T, so
        Tr[t^dagger t] = 2 * T_single; for collinear (nspin=2) Tr[t^dagger t] =
        T_up + T_dn; for noncollinear / spin-orbit (noncolin=.true.,
        lspinorb=.true.) pwcond.x already sums over spinors, so
        Tr[t^dagger t] = T_spinor with NO extra factor of 2.
      - Homogeneous bulk-lead mode-counting verification: for a defect-free
        periodic bulk lead (scattering region identical to the lead),
        |T_k(E) - N_k(E)| < 1e-3 at every k_|| and energy E.
"""

from __future__ import annotations

from omai.electronic_transport.operator.edges import (
    compute_ballistic_conductance,
    compute_electronic_dos,
)
from omai.electronic_transport.operator.nodes import (
    BALLISTIC_CONDUCTANCE,
    ELECTRONIC_DOS,
)
from omai.representation.adapter import (
    CanonicalAxis,
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)

QE_ELECTRONIC_DOS = SpaceRepresentationSpec(
    space=ELECTRONIC_DOS,
    representation_name="qe",
    observable_units={"g_E": "per_ev"},
    canonical_axis=CanonicalAxis(name="E_dos", unit="ev", value_unit="per_ev"),
    code_api={
        "g_E": (
            "projwfc.x <filpdos>.pdos_tot (columns E(eV), dos(E), pdos(E) in "
            "states/eV per cell; dosup(E)+dosdw(E) for collinear nspin=2)"
        ),
    },
    notes=(
        "Total and orbital-projected Kohn-Sham electronic density of states "
        "g(E) in states/eV per cell from Quantum ESPRESSO projwfc.x "
        "(<filpdos>.pdos_tot, canonical axis E_dos in eV, values in per_ev). "
        "For collinear spin-polarized runs (nspin=2), projwfc.x writes "
        "separate dosup(E) and dosdw(E) columns whose sum is the total DOS; "
        "for noncollinear / spin-orbit runs (noncolin=.true., lspinorb=.true.), "
        "dos(E) is already summed over spinor states. Distinct from PhononDOS "
        "g(omega) by dimension (inverse_energy vs inverse_frequency) and axis "
        "(eV vs THz). Record Fermi energy E_F, k-mesh, ngauss/degauss or "
        "tetrahedron method, XC functional, UPFs, and cutoffs in instance "
        "conditions."
    ),
)

QE_BALLISTIC_CONDUCTANCE = SpaceRepresentationSpec(
    space=BALLISTIC_CONDUCTANCE,
    representation_name="qe",
    observable_units={"G_bal": "siemens"},
    code_api={
        "G_bal": (
            "pwcond.x coherent scattering-matrix transmission at E_F: "
            "G_bal = (e^2 / h) * sum_{k_||} w_{k_||} Tr[t^dagger(k_||, E_F) t(k_||, E_F)], "
            "siemens (per transverse supercell)"
        ),
    },
    notes=(
        "Zero-bias coherent Landauer-Buttiker ballistic conductance per "
        "transverse supercell in siemens from Quantum ESPRESSO pwcond.x "
        "(Smogunov, Dal Corso & Tosatti, Phys. Rev. B 70, 045417 (2004), "
        "doi:10.1103/PhysRevB.70.045417). MANDATORY CONSTRAINTS: (1) NC or "
        "USPP pseudopotentials ONLY (PAW pseudopotentials are not supported "
        "by pwcond.x and must be excluded); (2) transport axis along z "
        "orthogonal to transverse cell vectors with the z=0 first-layer "
        "anchoring convention and strict semi-infinite lead periodicity "
        "(bdl, bds, bdr); (3) single-pool execution (-npool 1) with a "
        "power-of-two MPI rank count; (4) spin-unambiguous trace convention "
        "G_bal = (e^2 / h) sum_{k_||} w_{k_||} Tr[t^dagger t] with sum w_{k_||} "
        "= 1 (2 * T_single for nspin=1, T_up + T_dn for nspin=2, and 1 * "
        "T_spinor for noncolin/SOC, preventing factor-of-2 SOC double-counting); "
        "(5) verified by the homogeneous bulk-lead mode-counting gate "
        "|T_k(E) - N_k(E)| < 1e-3. Record UPF family (NC/USPP), spin mode, "
        "k_|| mesh, ewind, epsproj, nz1, cutoffs, and lead/junction geometry "
        "in instance conditions."
    ),
)

QE_COMPUTE_ELECTRONIC_DOS = OperatorRepresentationSpec(
    operator=compute_electronic_dos,
    representation_name="qe",
    discretization_choices={
        "k_mesh": "dense NSCF K_POINTS automatic grid for projwfc.x projection onto atomic orbitals",
        "broadening": "ngauss and degauss (Ry) or tetrahedron occupations, DeltaE energy grid spacing (eV)",
        "spin_and_potential": "nspin / noncolin / lspinorb, UPF pseudopotentials, XC functional, ecutwfc/ecutrho",
    },
    notes=(
        "projwfc.x projects converged pw.x Kohn-Sham states onto orthogonalized "
        "atomic wavefunctions to produce total and projected electronic DOS "
        "in states/eV per cell."
    ),
)

QE_COMPUTE_BALLISTIC_CONDUCTANCE = OperatorRepresentationSpec(
    operator=compute_ballistic_conductance,
    representation_name="qe",
    discretization_choices={
        "pseudopotentials": "norm-conserving (NC) or ultrasoft (USPP) UPFs only; PAW strictly excluded",
        "lead_and_scattering_geometry": "z transport axis orthogonal to transverse cell, z=0 first atomic layer, periodic left/right leads (bdl, bds, bdr)",
        "complex_band_and_kmesh": "transverse k_|| mesh (sum w_{k_||} = 1), ewind, epsproj, nz1, single-pool (-npool 1) power-of-two MPI ranks",
        "verification_and_spin": "spin-unambiguous G_0 = e^2/h trace (no factor-of-2 SOC double-counting) and bulk-lead mode-counting test |T_k(E) - N_k(E)| < 1e-3",
    },
    notes=(
        "pwcond.x complex-band-structure coherent scattering-matrix solver for "
        "zero-bias ballistic conductance (Smogunov, Dal Corso & Tosatti, "
        "Phys. Rev. B 70, 045417 (2004))."
    ),
)
