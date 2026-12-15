"""TranSIESTA and TBtrans (SIESTA 5.4.2 open-boundary NEGF) adapter specs.

Anchored to SIESTA 5.4.2 (``gitlab.com/siesta-project/siesta`` tag ``5.4.2``,
commit ``e486d12067b96ff688179f0496d0ec21b6fae0ab``, GPL-3.0-only per
``COPYING``) and N. Papior, N. Lorente, T. Frederiksen, A. Garcia, and
M. Brandbyge, Comput. Phys. Commun. 212, 8-24 (2017),
doi:10.1016/j.cpc.2016.09.022:

  operator Space        TranSIESTA / TBtrans artifact                                  unit
  --------------------  -------------------------------------------------------------  -------
  BallisticConductance  tbtrans .TBT.AVTRANS / .TBT.nc T(E_F, V=0) * e^2/h             siemens
  JunctionCurrent       transiesta (TS.Voltage) + tbtrans TBT.Current / .TBT.nc I(V)   ampere

Conventions and numerical convergence gates pinned down by this module:

  * Basis convergence (localized PAOs): finite-support numerical pseudo-atomic
    orbitals (PAO.BasisSize DZP vs TZP, PAO.EnergyShift, diffuse/polarization
    shells, and real-space MeshCutoff) must be converged against transmission
    and current, especially across van der Waals or tunnel gaps where
    short-range PAOs decay exponentially.
  * Complex-contour and real-axis quadrature: equilibrium density uses the
    complex-plane contour (TS.Contours.Eq circle + Fermi-pole / continued
    fraction) and finite-bias non-equilibrium density uses fine real-axis
    quadrature across the bias window (TS.Contours.nEq) with converged
    imaginary broadening eta (TS.Elecs.Eta / TBT.Elecs.Eta) and transverse
    k-mesh (TBT.kgrid_Monkhorst_Pack, sum w_{k_||} = 1).
  * Electrode self-energies and screening: semi-infinite electrode Hamiltonians
    (.TSHS) computed with matched k_|| and sufficient buffer/screening layers
    (TS.Elecs.Bulk, TS.ChemPots) so the scattering-region Hartree potential
    matches the bulk electrode potential smoothly at both boundaries.
  * Spin-unambiguous trace convention: T(E, V) = sum_{k_||} w_{k_||}
    Tr[Gamma_L G^r Gamma_R G^a] over the full spin space, with G_0 = e^2/h
    (factor 2 for spin-degenerate non-polarized, sum of spin channels for
    collinear polarized, factor 1 for non-collinear / spin-orbit so SOC is
    never double-counted).
  * Symmetry and conservation checks: bipolar finite-bias runs verify
    electrode-reversal symmetry (reversing bias sign and swapping L/R
    electrodes flips I -> -I with unchanged |I|; for inversion-symmetric
    junctions I(-V) = -I(V)) and steady-state terminal current conservation
    |I_L - I_R| / max(|I_L|, |I_R|, 1 pA) < 1e-3, rejecting unconverged
    SCF runs (SCF.MustConverge true, no SCF_NOT_CONV).
"""

from __future__ import annotations

from omai.electronic_transport.operator.edges import (
    compute_ballistic_conductance,
    compute_junction_current,
)
from omai.electronic_transport.operator.nodes import (
    BALLISTIC_CONDUCTANCE,
    JUNCTION_CURRENT,
)
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)

CONDITIONS = (
    "Each served value comes from a completed self-consistent TranSIESTA "
    "(SolutionMethod transiesta, SCF.MustConverge true, no SCF_NOT_CONV) and "
    "TBtrans post-processing run. Record SIESTA/TranSIESTA version (e.g. "
    "5.4.2), XC.functional and XC.authors, norm-conserving pseudopotentials "
    "(.psf/.psml SHA-256), PAO basis (DZP vs TZP, PAO.EnergyShift, diffuse "
    "shells), MeshCutoff, Spin treatment (non-polarized, polarized, "
    "non-collinear, or spin-orbit), electrode .TSHS geometry and screening "
    "layers, transverse k_|| mesh (sum w_{k_||} = 1), equilibrium complex "
    "contour and non-equilibrium real-axis quadrature (TS.Contours.Eq, "
    "TS.Contours.nEq, TS.Elecs.Eta / TBT.Elecs.Eta), electrode temperatures "
    "T_L/T_R, bias voltage TS.Voltage (mu_L - mu_R = e V), and verification "
    "metrics (current conservation |I_L - I_R|/max(|I_L|,|I_R|,1 pA) < 1e-3 "
    "and electrode-reversal check)."
)

TRANSIESTA_BALLISTIC_CONDUCTANCE = SpaceRepresentationSpec(
    space=BALLISTIC_CONDUCTANCE,
    representation_name="transiesta",
    observable_units={"G_bal": "siemens"},
    code_api={
        "G_bal": (
            "tbtrans zero-bias (TS.Voltage 0 eV) k_||-averaged transmission "
            "at E_F from <SystemLabel>.TBT.AVTRANS / <SystemLabel>.TBT.nc "
            "multiplied by G_0 = e^2 / h (siemens per transverse supercell)"
        ),
    },
    notes=(
        "Zero-bias equilibrium coherent Landauer-Buttiker ballistic "
        "conductance per transverse supercell in siemens computed by "
        "TranSIESTA (SolutionMethod transiesta, TS.Voltage 0 eV) and TBtrans "
        "(N. Papior et al., Comput. Phys. Commun. 212, 8-24 (2017), "
        "doi:10.1016/j.cpc.2016.09.022). Evaluates G_bal = (e^2 / h) * "
        "sum_{k_||} w_{k_||} Tr[Gamma_L(k_||, E_F) G^r(k_||, E_F) "
        "Gamma_R(k_||, E_F) G^a(k_||, E_F)] under the spin-unambiguous trace "
        "convention (2x per spin-degenerate non-polarized channel, T_up + T_dn "
        "for collinear polarized, and 1x for non-collinear / spin-orbit "
        "spinors with no extra factor of 2). Requires DZP-vs-TZP localized "
        "PAO basis convergence, converged electrode self-energies and "
        "imaginary broadening eta, and flat Hartree boundary matching at the "
        "left and right electrodes. " + CONDITIONS
    ),
)

TRANSIESTA_JUNCTION_CURRENT = SpaceRepresentationSpec(
    space=JUNCTION_CURRENT,
    representation_name="transiesta",
    observable_units={"I_junc": "ampere"},
    code_api={
        "I_junc": (
            "transiesta (SolutionMethod transiesta, TS.Voltage) + tbtrans "
            "integrated finite-bias Landauer-Buttiker current TBT.Current / "
            "<SystemLabel>.TBT.nc in ampere per transverse supercell"
        ),
    },
    notes=(
        "Steady-state bipolar finite-bias open-boundary DFT-NEGF electrical "
        "current across a two-terminal junction per transverse supercell in "
        "ampere from TranSIESTA and TBtrans (N. Papior et al., Comput. Phys. "
        "Commun. 212, 8-24 (2017), doi:10.1016/j.cpc.2016.09.022): "
        "I_junc(V) = (e / h) integral T(E, V) [f_L(E) - f_R(E)] dE with "
        "self-consistent non-equilibrium density matrix and Hartree potential "
        "at bias voltage V (mu_L - mu_R = e V) and electrode temperatures "
        "T_L, T_R. Uses the spin-unambiguous full spin-space trace (no "
        "factor-of-2 SOC double-counting), complex-contour equilibrium plus "
        "fine real-axis non-equilibrium bias-window quadrature, and converged "
        "DZP/TZP PAO basis and electrode self-energies. Admissible values "
        "verify electrode-reversal symmetry and steady-state terminal current "
        "conservation |I_L - I_R| / max(|I_L|, |I_R|, 1 pA) < 1e-3, and "
        "recover dI_junc/dV|_{V->0, T->0} = BallisticConductance. "
        + CONDITIONS
    ),
)

TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE = OperatorRepresentationSpec(
    operator=compute_ballistic_conductance,
    representation_name="transiesta",
    discretization_choices={
        "basis_and_mesh": "localized PAO basis (PAO.BasisSize DZP vs TZP, PAO.EnergyShift, interface diffuse orbitals) and real-space MeshCutoff (Ry)",
        "electrodes_and_self_energies": "semi-infinite periodic electrode .TSHS Hamiltonians, screening/buffer layers, TS.Elecs.Bulk, TS.Elecs.Eta / TBT.Elecs.Eta",
        "contours_and_kmesh": "complex-plane equilibrium contour (TS.Contours.Eq) and dense transverse k_|| mesh (TBT.kgrid_Monkhorst_Pack, sum w_{k_||} = 1)",
        "spin_convention": "spin-unambiguous full spin-space trace with G_0 = e^2/h (no factor-of-2 SOC double-counting)",
    },
    notes=(
        "Zero-bias open-boundary Green's function ballistic conductance via "
        "TranSIESTA (SolutionMethod transiesta, TS.Voltage 0 eV) and TBtrans "
        "in SIESTA 5.4.2."
    ),
)

TRANSIESTA_COMPUTE_JUNCTION_CURRENT = OperatorRepresentationSpec(
    operator=compute_junction_current,
    representation_name="transiesta",
    discretization_choices={
        "basis_and_mesh": "localized PAO basis (DZP vs TZP convergence, PAO.EnergyShift) and real-space MeshCutoff (Ry)",
        "contours_and_quadrature": "complex-contour equilibrium integration (TS.Contours.Eq) plus fine real-axis bias-window quadrature (TS.Contours.nEq) and converged eta",
        "electrodes_and_bias": "semi-infinite electrode self-energies (Sigma_L, Sigma_R), bipolar TS.Voltage (mu_L - mu_R = e V), electrode temperatures T_L/T_R, and Hartree boundary matching",
        "conservation_and_symmetry": "terminal current conservation |I_L - I_R| / max(|I_L|, |I_R|, 1 pA) < 1e-3 and electrode-reversal symmetry verification",
    },
    notes=(
        "Self-consistent finite-bias open-boundary DFT-NEGF current via "
        "TranSIESTA and TBtrans in SIESTA 5.4.2 (Papior et al., Comput. Phys. "
        "Commun. 212, 8-24 (2017))."
    ),
)
