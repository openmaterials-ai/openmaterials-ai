"""Quantum ESPRESSO (projwfc.x and pwcond.x) adapter specs for electronic transport.

Extends the Quantum ESPRESSO representation (`qe`) to electronic density of
states (projwfc.x) and zero-bias coherent Landauer-Buttiker ballistic
conductance (pwcond.x, Smogunov, Dal Corso & Tosatti, Phys. Rev. B 70, 045417
(2004), doi:10.1103/PhysRevB.70.045417):

  operator Space        QE artifact                                            unit
  --------------------  -----------------------------------------------------  -------
  ElectronicDOS         projwfc.x <filpdos>.pdos_tot total DOS                 per_ev
  BallisticConductance  pwcond.x native T_tot / T_k at E_F * e^2/h             siemens

Conventions and mandatory constraints pinned down by this module:

  * ElectronicDOS (projwfc.x): the served ElectronicDOS observable g_E is the
    total electronic density of states in states/eV per cell on the electron
    energy axis E (eV) from <filpdos>.pdos_tot (matching CanonicalAxis E_dos
    in ev, value_unit per_ev). Per QE INPUT_PROJWFC, <filpdos>.pdos_tot stores
    the total DOS alongside the sum of atomic projections (NOT per-orbital
    components):
      - Collinear spin-unpolarized (nspin=1) and noncollinear spin-orbit
        (noncolin=.true., lspinorb=.true.): columns E, DOS(E), PDOS(E); served
        total DOS is DOS(E).
      - Collinear spin-polarized (nspin=2): columns E, DOSup(E), DOSdw(E),
        PDOSup(E), PDOSdw(E); served total DOS is DOSup(E) + DOSdw(E).
      - Noncollinear without spin-orbit (noncolin=.true., lspinorb=.false.):
        columns E, DOS(E), PDOSup(E), PDOSdw(E); served total DOS is DOS(E).
    Individual atom- and orbital-resolved projected DOS components live in
    separate files: <filpdos>.pdos_atm#N(X)_wfc#M(l) (collinear and
    noncollinear without SOC) or <filpdos>.pdos_atm#N(X)_wfc#M(l_j)
    (noncollinear with SOC).
  * BallisticConductance (pwcond.x, anchored to QE 7.5 PWCOND/src/transmit.f90
    and do_cond.f90):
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
      - Native QE 7.5 pwcond.x spin & k-averaging convention (NO double-doubling!):
        G_bal = (e^2 / h) * sum_{k_||} w_{k_||} Tr[t^dagger(k_||, E_F) t(k_||, E_F)]
        with sum w_{k_||} = 1:
          * Unpolarized (nspin=1): transmit.f90 multiplies the single-spin
            eigenchannel sum by 2 before printing 'E-Ef(ev), T(x2 spins) ='
            and before do_cond.f90 accumulates tran_tot(ien) += wkpt(ik)*tk
            into T_tot and tran_file. Consume T(x2 spins) (k-resolved) or
            T_tot / tran_file (already k-weighted and x2 spin-summed) DIRECTLY
            with factor 1: G_bal = (e^2 / h) * T_tot (NEVER multiply T(x2 spins)
            or T_tot by 2 a second time, and NEVER k-average an already
            k-averaged T_tot / tran_file a second time). Multiply by 2 ONLY if
            starting from a verified raw single-spin orbital channel sum
            (sum_j Total T_j or sum_n eigen(n) before QE's x2 step).
          * Collinear spin-polarized (nspin=2): pwcond.x evaluates one spin
            selection per run and prints 'E-Ef(ev), T =' and T_tot for that
            spin only. Sum the two separate collinear spin runs ONCE:
            Tr[t^dagger t] = T_up + T_dn and G_bal = (e^2 / h) * (T_tot_up +
            T_tot_dn).
          * Noncollinear / spin-orbit (noncolin=.true., lspinorb=.true.):
            pwcond.x prints 'E-Ef(ev), T =' and T_tot already summed over the
            spinor channels. Consume directly with factor 1:
            G_bal = (e^2 / h) * T_tot (NO extra factor of 2).
      - Homogeneous bulk-lead mode-counting verification: for a defect-free
        periodic bulk lead (scattering region identical to the lead), match
        the mode count N_k(E) to the exact same spin convention as T_k(E):
        |T_k(x2 spins) - 2 * N_orb(k, E)| < 1e-3 for nspin=1 (equivalently
        |sum_j T_j - N_orb(k, E)| < 1e-3 for the raw single-spin sum),
        |T_{k,sigma}(E) - N_{k,sigma}(E)| < 1e-3 per collinear spin for
        nspin=2, and |T_k(E) - N_spinor(k, E)| < 1e-3 for noncollinear/SOC.
"""

from __future__ import annotations

from types import MappingProxyType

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

# Structured source of truth for QE 7.5 pwcond.x transport conventions.
QE_PWCOND_CONVENTIONS = MappingProxyType({
    "qe_release": "7.5",
    "allowed_pseudopotentials": ("NC", "USPP"),
    "excluded_pseudopotentials": ("PAW",),
    "native_nspin1_t_tot_factor": 1.0,
    "raw_nspin1_single_spin_factor": 2.0,
    "collinear_nspin2_per_spin_factor": 1.0,
    "noncolin_soc_spinor_factor": 1.0,
    "bulk_mode_count_tol": 1e-3,
    "transport_axis": "z",
    "first_layer_anchor": "z=0",
    "mpi_pools": 1,
})

QE_ELECTRONIC_DOS = SpaceRepresentationSpec(
    space=ELECTRONIC_DOS,
    representation_name="qe",
    observable_units={"g_E": "per_ev"},
    canonical_axis=CanonicalAxis(name="E_dos", unit="ev", value_unit="per_ev"),
    code_api={
        "g_E": (
            "projwfc.x <filpdos>.pdos_tot total DOS column in states/eV per "
            "cell: DOS(E) for nspin=1, noncollinear-non-SOC, and noncollinear-"
            "SOC; DOSup(E)+DOSdw(E) for collinear nspin=2 (orbital PDOS "
            "breakdowns live in separate .pdos_atm#..._wfc#... files)"
        ),
    },
    notes=(
        "Total Kohn-Sham electronic density of states g(E) in states/eV per "
        "cell from Quantum ESPRESSO projwfc.x (<filpdos>.pdos_tot, canonical "
        "axis E_dos in eV, values in per_ev). Per QE INPUT_PROJWFC, "
        "<filpdos>.pdos_tot stores the total DOS and the projection sum "
        "(while individual atom- and orbital-resolved components live in "
        "separate <filpdos>.pdos_atm#N(X)_wfc#M(l) or _wfc#M(l_j) files). "
        "Column layout of <filpdos>.pdos_tot: E, DOS(E), PDOS(E) for "
        "collinear spin-unpolarized (nspin=1) and noncollinear spin-orbit "
        "(noncolin=.true., lspinorb=.true.); E, DOSup(E), DOSdw(E), "
        "PDOSup(E), PDOSdw(E) for collinear spin-polarized (nspin=2, served "
        "total DOS is DOSup(E) + DOSdw(E)); and E, DOS(E), PDOSup(E), "
        "PDOSdw(E) for noncollinear without spin-orbit (noncolin=.true., "
        "lspinorb=.false., served total DOS is DOS(E)). Distinct from "
        "PhononDOS g(omega) by dimension (inverse_energy vs "
        "inverse_frequency) and axis (eV vs THz). Record Fermi energy E_F, "
        "k-mesh, ngauss/degauss or tetrahedron method, XC functional, UPFs, "
        "and cutoffs in instance conditions."
    ),
)

QE_BALLISTIC_CONDUCTANCE = SpaceRepresentationSpec(
    space=BALLISTIC_CONDUCTANCE,
    representation_name="qe",
    observable_units={"G_bal": "siemens"},
    code_api={
        "G_bal": (
            "pwcond.x native scattering-matrix transmission at E_F multiplied "
            "by e^2 / h (siemens per transverse supercell): consume already "
            "k-weighted T_tot / tran_file directly (1 * T_tot for nspin=1 "
            "'T(x2 spins)' and for noncolin/SOC spinors; T_tot_up + T_tot_dn "
            "once for collinear nspin=2)"
        ),
    },
    notes=(
        "Zero-bias coherent Landauer-Buttiker ballistic conductance per "
        "transverse supercell in siemens from Quantum ESPRESSO pwcond.x "
        "(Smogunov, Dal Corso & Tosatti, Phys. Rev. B 70, 045417 (2004), "
        "doi:10.1103/PhysRevB.70.045417; native output conventions verified "
        "against QE 7.5 PWCOND/src/transmit.f90 and do_cond.f90). MANDATORY "
        "CONSTRAINTS: (1) NC or USPP pseudopotentials ONLY (PAW "
        "pseudopotentials are not supported by pwcond.x and must be "
        "excluded); (2) transport axis along z orthogonal to transverse cell "
        "vectors with the z=0 first-layer anchoring convention and strict "
        "semi-infinite lead periodicity (bdl, bds, bdr); (3) single-pool "
        "execution (-npool 1) with a power-of-two MPI rank count; (4) native "
        "spin and k-averaging convention with G_0 = e^2 / h (sum w_{k_||} = "
        "1): for unpolarized nspin=1, QE 7.5 transmit.f90 ALREADY multiplies "
        "the eigenchannel sum by 2 before printing 'E-Ef(ev), T(x2 spins) =' "
        "and accumulating into k-weighted T_tot / tran_file, so consume "
        "T(x2 spins) or T_tot directly with factor 1 (NEVER double "
        "T(x2 spins) or T_tot a second time, and NEVER re-average an already "
        "k-weighted T_tot / tran_file; multiply by 2 ONLY if starting from a "
        "verified single-spin orbital channel sum sum_j Total T_j before "
        "QE's x2 step); for collinear nspin=2, sum separate spin selections "
        "once (T_up + T_dn, G_bal = (e^2 / h) * (T_tot_up + T_tot_dn)); for "
        "noncollinear / spin-orbit (noncolin=.true., lspinorb=.true.), "
        "consume spinor T / T_tot directly with factor 1 (NO extra factor of "
        "2); (5) verified by the homogeneous bulk-lead mode-counting gate "
        "matched to the same spin convention (|T_k(x2 spins) - 2 * N_orb| < "
        "1e-3 for nspin=1, |T_{k,sigma} - N_{k,sigma}| < 1e-3 for nspin=2, "
        "|T_k - N_spinor| < 1e-3 for noncolin/SOC). Record UPF family "
        "(NC/USPP), spin mode, k_|| mesh, ewind, epsproj, nz1, cutoffs, and "
        "lead/junction geometry in instance conditions."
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
        "atomic wavefunctions; <filpdos>.pdos_tot provides the served total "
        "electronic DOS (and projection sum) in states/eV per cell, while "
        "orbital components are written to separate .pdos_atm#..._wfc#... "
        "files."
    ),
)

QE_COMPUTE_BALLISTIC_CONDUCTANCE = OperatorRepresentationSpec(
    operator=compute_ballistic_conductance,
    representation_name="qe",
    discretization_choices={
        "pseudopotentials": "norm-conserving (NC) or ultrasoft (USPP) UPFs only; PAW strictly excluded",
        "lead_and_scattering_geometry": "z transport axis orthogonal to transverse cell, z=0 first atomic layer, periodic left/right leads (bdl, bds, bdr)",
        "complex_band_and_kmesh": "transverse k_|| mesh (sum w_{k_||} = 1; do not re-average already k-weighted T_tot / tran_file), ewind, epsproj, nz1, single-pool (-npool 1) power-of-two MPI ranks",
        "verification_and_spin": "QE 7.5 native outputs with G_0 = e^2/h: 1x already-doubled nspin=1 T(x2 spins)/T_tot (2x only on verified single-spin channel sum), T_up+T_dn once for nspin=2, 1x spinor T/T_tot for SOC; spin-matched bulk-lead mode-counting test < 1e-3",
    },
    notes=(
        "pwcond.x complex-band-structure coherent scattering-matrix solver for "
        "zero-bias ballistic conductance (Smogunov, Dal Corso & Tosatti, "
        "Phys. Rev. B 70, 045417 (2004))."
    ),
)
