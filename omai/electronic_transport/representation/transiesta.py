"""TranSIESTA and TBtrans (SIESTA 5.4.2 open-boundary NEGF) adapter specs.

Anchored to SIESTA 5.4.2 (``gitlab.com/siesta-project/siesta`` tag ``5.4.2``,
commit ``e486d12067b96ff688179f0496d0ec21b6fae0ab``, GPL-3.0-only per
``COPYING`` and release metadata) and N. Papior, N. Lorente, T. Frederiksen,
A. Garcia, and M. Brandbyge, Comput. Phys. Commun. 212, 8-24 (2017),
doi:10.1016/j.cpc.2016.09.022:

  operator Space        TranSIESTA / TBtrans 5.4.2 native artifact                         unit
  --------------------  -----------------------------------------------------------------  -------
  BallisticConductance  tbtrans <SystemLabel>.TBT[_UP|_DN].AVTRANS_<El1>-<El2> (E in eV,   siemens
                        k_||-averaged) or <SystemLabel>.TBT[_UP|_DN].nc (E/mu/kT in Ry,
                        k-resolved with wkpt) at E_F (2x nspin=1; UP+DN nspin=2)
  JunctionCurrent       transiesta (TS.Voltage, TS.ChemPots) + tbtrans stdout directed     ampere
                        per-spin current '<El1> -> <El2>, V [V] / I [A]: ...' (2x
                        nspin=1; UP+DN nspin=2), or Landauer integral of ASCII AVTRANS
                        (eV, k-averaged) or NetCDF .TBT[_UP|_DN].nc (Ry -> eV/J, k-weight
                        by wkpt once)

Conventions, release capabilities, and numerical gates pinned down by this module:

  * Supported spin modes in SIESTA / TranSIESTA / TBtrans 5.4.2 (MANDATORY):
    TranSIESTA 5.4.2 (Src/read_options.F90, Src/ts_energies.F90) and TBtrans
    5.4.2 (Util/TS/TBtrans/m_tbt_hs.F90) support ONLY:
      - Unpolarized (Spin non-polarized, nspin=1): TBtrans outputs single-spin
        transmission in <SystemLabel>.TBT.AVTRANS_<El1>-<El2> /
        <SystemLabel>.TBT.nc and prints a directed per-spin current to stdout
        (m_tbt_save.F90 integrates with G_0 = e^2 / h and no spin factor).
        Mapping to the canonical full spin-space trace therefore multiplies
        TBtrans unpolarized outputs by 2:
          G_bal  = 2 * (e^2 / h) * T_1(E_F, V=0)
          I_junc = 2 * I_stdout(L -> R)
                 = 2 * (e^2 / h) * integral T_1(E, V) [f_L(E) - f_R(E)] dE_eV
      - Collinear spin-polarized (Spin polarized, nspin=2): TBtrans writes
        spin-suffixed files <SystemLabel>.TBT_UP.AVTRANS_<El1>-<El2>,
        <SystemLabel>.TBT_DN.AVTRANS_<El1>-<El2>, <SystemLabel>.TBT_UP.nc,
        and <SystemLabel>.TBT_DN.nc and prints separate per-spin currents to
        stdout (preserving both spin channels per electrode pair). Sum the two
        spin components ONCE (factor 1 each, no extra 2x):
          G_bal  = (e^2 / h) * (T_up(E_F, V=0) + T_dn(E_F, V=0))
          I_junc = I_up(L -> R) + I_dn(L -> R)
    Non-collinear and spin-orbit transport are NOT implemented in TranSIESTA /
    TBtrans 5.4.2 (both binaries abort for nspin > 2 / non-collinear /
    spin-orbit); unsupported spin configurations must be rejected rather than
    presented as supported TranSIESTA 5.4.2 results.
  * Distinct storage formats and energy units (Util/TS/TBtrans/m_tbt_save.F90):
    File naming always includes the electrode pair '_<El1>-<El2>' and, for
    nspin=2, the '_UP' / '_DN' spin suffix. The two storage formats use
    DIFFERENT energy units and k-averaging states and must NEVER be conflated:
      - ASCII AVTRANS (<SystemLabel>.TBT[_UP|_DN].AVTRANS_<El1>-<El2>): energy
        column E is in eV and transmission is already k_||-averaged over
        transverse k-points (sum w_{k_||} = 1; do NOT re-weight). Integrating
        directly on the eV grid uses (e^2 / h) * integral T(E, V)
        [f_L(E) - f_R(E)] dE_eV = (e / h) * integral T(E, V)
        [f_L(E) - f_R(E)] dE_J (e^2 / h = 3.8740458649318244e-5 S per spin).
      - NetCDF (<SystemLabel>.TBT[_UP|_DN].nc, m_tbt_save.F90:880-890,987-1001):
        the energy grid E AND each electrode's chemical potential mu and
        thermal energy kT are stored in RYDBERGS (unit="Ry", NOT eV;
        1 Ry = 13.605693122994 eV). NetCDF stores k-resolved directional
        transmission with k-weights wkpt (sum wkpt = 1) and does NOT store a
        scalar integrated TBT.Current variable (TBT.Current.Orb controls
        orbital-resolved currents). Consumers MUST read and validate the NetCDF
        unit attributes on E, mu, and kT, convert E, mu, kT, and quadrature
        widths dE consistently from Ry to eV (* 13.605693122994 eV/Ry) or
        joules before multiplying by (e^2 / h) or (e / h), weight k-resolved
        transmission by wkpt ONCE, and verify agreement with AVTRANS and
        stdout. Treating raw NetCDF Ry differentials as eV silently scales both
        opposed currents down by 13.605693x while still passing directional
        conservation checks.
  * Bias, orientation, and isothermal temperature contract:
    External voltage parameter V_{bias} is declared in volts (V_{bias} =
    (mu_L - mu_R) / e) and encoded in TranSIESTA via TS.Voltage <V_{bias}> eV
    and the two TS.ChemPots blocks (e.g. mu_L = +V/2, mu_R = -V/2 or mu_L = V,
    mu_R = 0 in eV with mu_L - mu_R = e V_{bias}). Positive I_{junc} denotes
    net electron flow L -> R (matching TBtrans '<L> -> <R>' stdout sign for
    mu_L > mu_R at equal electrode temperatures). The compute_junction_current
    edge enforces a common isothermal electrode temperature T_L = T_R = T
    (check actual per-electrode temperatures in TS.ChemPot.<name> /
    TS.Elec.<name> for local overrides of global ElectronicTemperature);
    unequal electrode temperatures (T_L != T_R, thermoelectric regime) can
    reverse the sign of I_{junc} even at V_{bias} >= 0 and require swapping
    T_L <-> T_R under reservoir interchange.
  * Basis convergence (localized PAOs): finite-support numerical pseudo-atomic
    orbitals (PAO.BasisSize DZP vs TZP, PAO.EnergyShift, diffuse/polarization
    shells, and real-space MeshCutoff) must be converged against transmission
    and current, especially across van der Waals or tunnel gaps where
    short-range PAOs decay exponentially.
  * Zero-bias initialization, runnable contour blocks, and self-energies:
    Finite-bias TranSIESTA 5.4.2 requires a converged zero-bias .TSDE density-
    matrix restart by default (Src/m_new_dm.F90) together with fresh/consistent
    electrode Green-function files (.TSGF / .TBTGF), semi-infinite periodic
    electrode Hamiltonians (.TSHS) with matched k_|| and screening layers
    (TS.Elecs.Bulk), runnable electrode equilibrium contours declared via
    contour.eq inside each TS.ChemPot.<name> and named TS.Contour.<segment>
    blocks (Src/m_ts_chem_pot.F90), fine real-axis non-equilibrium bias-window
    quadrature (TS.Contours.nEq), converged imaginary broadening eta
    (TS.Elecs.Eta / TBT.Elecs.Eta), and dense transverse k-mesh
    (TBT.kgrid_Monkhorst_Pack, sum w_{k_||} = 1).
  * Directional conservation and symmetry checks:
    TBtrans defaults to one electrode direction; enable TBT.T.All true to
    evaluate both opposed directed fluxes I_{L->R} and I_{R->L} independently
    (a copied reciprocal value cannot independently verify conservation).
    Because I_{R->L} has opposite orientation to I_{L->R} (equivalently both
    terminal fluxes defined inward into the scattering region satisfy
    I_L^(in) + I_R^(in) = 0), reorient the second directed flux (-I_{R->L})
    before comparing, requiring |I_{L->R} + I_{R->L}| /
    max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3 with the 1 pA floor applied
    AFTER spin normalization (NEVER subtract raw opposed fluxes
    |I_{L->R} - I_{R->L}|). Under isothermal conditions T_L = T_R = T, verify
    electrode-reversal symmetry (reversing V_{bias} and swapping L <-> R flips
    I -> -I; inversion-symmetric junctions satisfy I(-V) = -I(V)), and reject
    unconverged SCF runs (SCF.MustConverge true, no SCF_NOT_CONV).
"""

from __future__ import annotations

from types import MappingProxyType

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

# Single structured source of truth for SIESTA / TranSIESTA / TBtrans 5.4.2
# conventions (checked against prose, API strings, and native output fixtures).
TRANSIESTA_CONVENTIONS = MappingProxyType({
    "siesta_release": "5.4.2",
    "supported_spin_modes": ("non-polarized", "polarized"),
    "unsupported_spin_modes": ("non-collinear", "spin-orbit"),
    "spin_factor_nspin1": 2.0,
    "spin_factor_nspin2_per_channel": 1.0,
    "avtrans_energy_unit": "eV",
    "avtrans_already_k_averaged": True,
    "netcdf_energy_unit": "Ry",
    "netcdf_mu_unit": "Ry",
    "netcdf_kt_unit": "Ry",
    "netcdf_k_resolved": True,
    "netcdf_has_scalar_current": False,
    "rydberg_ev": 13.605693122994,
    "fermi_window_sign": "f_L(E) - f_R(E)",
    "isothermal_common_temperature": True,
    "voltage_parameter": r"V_{bias}",
    "voltage_unit": "volt",
    "conservation_opposed_flux_op": "add",
    "conservation_rel_tol": 1e-3,
    "conservation_floor_ampere": 1e-12,
    "conservation_floor_after_spin_normalization": True,
    "require_tbt_t_all": True,
})

CONDITIONS = (
    "Each served value comes from a completed self-consistent TranSIESTA 5.4.2 "
    "(SolutionMethod transiesta, SCF.MustConverge true, no SCF_NOT_CONV; "
    "finite-bias runs initialized from a converged zero-bias .TSDE restart "
    "with fresh electrode Green-function files) and TBtrans 5.4.2 post-"
    "processing run. Supported spin modes in 5.4.2 are strictly unpolarized "
    "(Spin non-polarized, nspin=1; multiply per-spin TBtrans outputs by 2) "
    "and collinear spin-polarized (Spin polarized, nspin=2; sum _UP and _DN "
    "channels once); non-collinear and spin-orbit transport are unsupported in "
    "SIESTA/TranSIESTA/TBtrans 5.4.2 and must be rejected. Distinguish the "
    "two TBtrans storage formats: ASCII .AVTRANS_<El1>-<El2> stores "
    "k_||-averaged transmission on an eV energy grid, whereas NetCDF "
    ".TBT[_UP|_DN].nc stores k-resolved transmission with wkpt and E, mu, and "
    "kT in Ry (unit='Ry', 1 Ry = 13.605693122994 eV; read and validate unit "
    "attributes, convert E, mu, kT, and dE consistently before integrating, "
    "and weight by wkpt once). Record SIESTA version (5.4.2), XC.functional "
    "and XC.authors, norm-conserving pseudopotentials (.psf/.psml SHA-256), "
    "PAO basis (DZP vs TZP, PAO.EnergyShift, diffuse shells), MeshCutoff, "
    "Spin treatment (non-polarized or polarized), electrode .TSHS geometry "
    "and screening layers, transverse k_|| mesh (sum w_{k_||} = 1), runnable "
    "equilibrium contours (contour.eq inside each TS.ChemPot.<name> and named "
    "TS.Contour.<segment> blocks) and non-equilibrium real-axis quadrature "
    "(TS.Contours.nEq, TS.Elecs.Eta / TBT.Elecs.Eta), common isothermal "
    "electrode temperature T_L = T_R = T (verifying actual per-electrode "
    "temperatures for local overrides of ElectronicTemperature), bias voltage "
    "V_{bias} in volts encoded via TS.Voltage and TS.ChemPots (mu_L - mu_R = "
    "e V_{bias}, positive I_{junc} = net electron flow L -> R), and "
    "verification metrics (TBT.T.All true independent terminal flux "
    "conservation |I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) "
    "< 1e-3 with the 1 pA floor applied after spin normalization, and "
    "isothermal electrode-reversal check)."
)

TRANSIESTA_BALLISTIC_CONDUCTANCE = SpaceRepresentationSpec(
    space=BALLISTIC_CONDUCTANCE,
    representation_name="transiesta",
    observable_units={"G_bal": "siemens"},
    code_api={
        "G_bal": (
            "tbtrans 5.4.2 zero-bias (TS.Voltage 0 eV) per-spin transmission "
            "at E_F from k_||-averaged ASCII "
            "<SystemLabel>.TBT.AVTRANS_<El1>-<El2> (E in eV) or k-resolved "
            "NetCDF <SystemLabel>.TBT.nc (E/mu/kT in Ry, weighted once by "
            "wkpt; 2 * (e^2/h) * T_1 for nspin=1), or from "
            "<SystemLabel>.TBT_{UP,DN}.AVTRANS_<El1>-<El2> / "
            "<SystemLabel>.TBT_{UP,DN}.nc ((e^2/h) * (T_up + T_dn) for "
            "collinear nspin=2), siemens per transverse supercell"
        ),
    },
    notes=(
        "Zero-bias equilibrium coherent Landauer-Buttiker ballistic "
        "conductance per transverse supercell in siemens computed by "
        "TranSIESTA 5.4.2 (SolutionMethod transiesta, TS.Voltage 0 eV) and "
        "TBtrans 5.4.2 (N. Papior et al., Comput. Phys. Commun. 212, 8-24 "
        "(2017), doi:10.1016/j.cpc.2016.09.022). Evaluates G_bal = (e^2 / h) "
        "* sum_{k_||} w_{k_||} Tr[Gamma_L(k_||, E_F) G^r(k_||, E_F) "
        "Gamma_R(k_||, E_F) G^a(k_||, E_F)] from TBtrans per-spin "
        "transmission files: 2 * (e^2 / h) * T_1(E_F) from "
        "<SystemLabel>.TBT.AVTRANS_<El1>-<El2> (E in eV, already k_||-"
        "averaged) or <SystemLabel>.TBT.nc (E, mu, kT in Ry with unit='Ry'; "
        "validate unit attributes, convert Ry to eV via 13.605693122994 "
        "eV/Ry, and weight k-resolved T by wkpt once) for unpolarized "
        "nspin=1, and (e^2 / h) * (T_up(E_F) + T_dn(E_F)) from "
        ".TBT_UP.* + .TBT_DN.* for collinear spin-polarized nspin=2. "
        "Non-collinear and spin-orbit transport are NOT supported in "
        "TranSIESTA / TBtrans 5.4.2 (read_options.F90, ts_energies.F90, and "
        "m_tbt_hs.F90 abort for nspin > 2). Requires DZP-vs-TZP localized "
        "PAO basis convergence, converged electrode self-energies and "
        "imaginary broadening eta, and flat Hartree boundary matching at the "
        "left and right electrodes. "
        + CONDITIONS
    ),
)

TRANSIESTA_JUNCTION_CURRENT = SpaceRepresentationSpec(
    space=JUNCTION_CURRENT,
    representation_name="transiesta",
    observable_units={"I_junc": "ampere"},
    code_api={
        "I_junc": (
            "transiesta 5.4.2 (TS.Voltage, TS.ChemPots, zero-bias .TSDE "
            "restart) + tbtrans 5.4.2 stdout directed per-spin current "
            "'<El1> -> <El2>, V [V] / I [A]: ...' (2 * I_1 for nspin=1; "
            "I_up + I_dn for collinear nspin=2), or Landauer integral of "
            "directional T from ASCII "
            "<SystemLabel>.TBT[_UP|_DN].AVTRANS_<El1>-<El2> (E in eV, "
            "already k-averaged) or NetCDF <SystemLabel>.TBT[_UP|_DN].nc "
            "(E, mu, kT in Ry with unit='Ry': validate unit attributes, "
            "convert E/mu/kT/dE from Ry to eV via 13.605693122994 eV/Ry, "
            "weight k-resolved T by wkpt once; .TBT.nc stores no scalar "
            "integrated TBT.Current), ampere per transverse supercell"
        ),
    },
    notes=(
        "Isothermal steady-state bipolar finite-bias open-boundary DFT-NEGF "
        "electrical current across a two-terminal junction per transverse "
        "supercell in ampere from TranSIESTA 5.4.2 and TBtrans 5.4.2 "
        "(N. Papior et al., Comput. Phys. Commun. 212, 8-24 (2017), "
        "doi:10.1016/j.cpc.2016.09.022): "
        "I_junc(V_bias) = (e / h) integral T(E, V_bias) [f_L(E) - f_R(E)] "
        "dE_J = (e^2 / h) integral T(E, V_bias) [f_L(E) - f_R(E)] dE_eV "
        "(e^2 / h = 3.8740458649318244e-5 S) with self-consistent "
        "non-equilibrium density matrix and Hartree potential at bias "
        "voltage V_bias = (mu_L - mu_R) / e (in volts, encoded via "
        "TS.Voltage and TS.ChemPots; positive I_junc = net electron flow "
        "L -> R) and common electrode temperature T_L = T_R = T (verify "
        "actual electrode temperatures for local overrides of global "
        "ElectronicTemperature). TBtrans 5.4.2 integrates and prints directed "
        "currents per spin to stdout ('<El1> -> <El2>, V [V] / I [A]: ...') "
        "without a spin degeneracy factor: multiply by 2 for unpolarized "
        "nspin=1 (I_junc = 2 * I_stdout(L -> R)), or sum _UP and _DN once "
        "for collinear polarized nspin=2 (I_junc = I_up(L -> R) + "
        "I_dn(L -> R)). Distinguish ASCII .TBT[_UP|_DN].AVTRANS_<El1>-<El2> "
        "(energy column E in eV, already k_||-averaged) from NetCDF "
        ".TBT[_UP|_DN].nc (which stores k-resolved directional transmission "
        "with wkpt, no scalar integrated TBT.Current, and E, mu, and kT in "
        "Ry with unit='Ry' per m_tbt_save.F90): when integrating from "
        ".TBT[_UP|_DN].nc, read and validate unit attributes, convert E, mu, "
        "kT, and quadrature widths dE consistently by 13.605693122994 eV/Ry "
        "(or to joules) and weight k-resolved data by wkpt once so full-precision "
        "NetCDF and AVTRANS integrations agree tightly and match printed "
        "stdout within TBtrans g12.6 output precision plus a small absolute "
        "allowance near zero (treating raw Ry as "
        "eV scales both opposed currents down by 13.605693x while still "
        "passing directional conservation checks). Non-collinear and "
        "spin-orbit transport are NOT supported in TranSIESTA / TBtrans "
        "5.4.2. Finite-bias runs start from a converged zero-bias .TSDE "
        "restart with runnable contour.eq blocks inside each "
        "TS.ChemPot.<name> and named TS.Contour.<segment> blocks plus fine "
        "real-axis TS.Contours.nEq quadrature. Admissible values enable "
        "TBT.T.All true to obtain both opposed directed fluxes independently "
        "(a copied reciprocal value cannot verify conservation), reorient "
        "the opposite flux (-I_{R->L}) so terminal conservation checks "
        "|I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3 "
        "with the 1 pA floor applied after spin normalization (equivalently "
        "inward Kirchhoff sum |I_L^(in) + I_R^(in)| / max(|I_L^(in)|, "
        "|I_R^(in)|, 1 pA) < 1e-3), verify isothermal electrode-reversal "
        "symmetry, and recover "
        "dI_junc/dV_bias|_{V_bias->0, T->0} = BallisticConductance. "
        + CONDITIONS
    ),
)

TRANSIESTA_COMPUTE_BALLISTIC_CONDUCTANCE = OperatorRepresentationSpec(
    operator=compute_ballistic_conductance,
    representation_name="transiesta",
    discretization_choices={
        "basis_and_mesh": "localized PAO basis (PAO.BasisSize DZP vs TZP, PAO.EnergyShift, interface diffuse orbitals) and real-space MeshCutoff (Ry)",
        "electrodes_and_self_energies": "semi-infinite periodic electrode .TSHS Hamiltonians, screening/buffer layers, TS.Elecs.Bulk, TS.Elecs.Eta / TBT.Elecs.Eta",
        "contours_and_kmesh": "runnable electrode equilibrium contours (contour.eq inside TS.ChemPot.<name> and named TS.Contour.<segment> blocks) and dense transverse k_|| mesh (TBT.kgrid_Monkhorst_Pack, sum w_{k_||} = 1; weight k-resolved .TBT.nc once by wkpt, do not re-weight k-averaged AVTRANS)",
        "units_and_storage": "ASCII .AVTRANS_<El1>-<El2> uses E in eV (already k-averaged); NetCDF .TBT[_UP|_DN].nc uses E, mu, kT in Ry (unit='Ry', 13.605693122994 eV/Ry); validate unit attributes and convert consistently",
        "spin_support_and_normalization": "SIESTA 5.4.2 supports only unpolarized nspin=1 (2x TBtrans per-spin T_1) and collinear polarized nspin=2 (T_up + T_dn); non-collinear and spin-orbit transport are unsupported in 5.4.2",
    },
    notes=(
        "Zero-bias open-boundary Green's function ballistic conductance via "
        "TranSIESTA (SolutionMethod transiesta, TS.Voltage 0 eV) and TBtrans "
        "in SIESTA 5.4.2 (unpolarized and collinear polarized only; ASCII "
        "AVTRANS in eV vs NetCDF .TBT.nc in Ry)."
    ),
)

TRANSIESTA_COMPUTE_JUNCTION_CURRENT = OperatorRepresentationSpec(
    operator=compute_junction_current,
    representation_name="transiesta",
    parameter_units={r"V_{bias}": "volt"},
    discretization_choices={
        "basis_and_mesh": "localized PAO basis (DZP vs TZP convergence, PAO.EnergyShift) and real-space MeshCutoff (Ry)",
        "contours_and_quadrature": "zero-bias .TSDE restart, runnable equilibrium contours (contour.eq inside TS.ChemPot.<name> and named TS.Contour.<segment> blocks), fine real-axis bias-window quadrature (TS.Contours.nEq), and converged eta",
        "units_and_storage": "ASCII .AVTRANS_<El1>-<El2> uses E in eV (already k-averaged); NetCDF .TBT[_UP|_DN].nc stores E, mu, and kT in Ry (unit='Ry', 13.605693122994 eV/Ry) and k-resolved T with wkpt (no scalar TBT.Current); validate unit attributes, convert E/mu/kT/dE consistently, weight k once, and cross-check NetCDF vs AVTRANS vs stdout",
        "electrodes_bias_and_temperature": "semi-infinite electrode self-energies (Sigma_L, Sigma_R), bipolar V_{bias} in volts encoded via TS.Voltage and TS.ChemPots (mu_L - mu_R = e V_{bias}, positive I = electron flow L -> R), common isothermal temperature T_L = T_R = T (verify local per-electrode overrides of ElectronicTemperature), and Hartree boundary matching",
        "spin_support_and_normalization": "SIESTA 5.4.2 supports only unpolarized nspin=1 (2x TBtrans per-spin stdout/transmission) and collinear polarized nspin=2 (I_up + I_dn); non-collinear and spin-orbit transport are unsupported in 5.4.2",
        "conservation_and_symmetry": "TBT.T.All true independent opposed fluxes checked via reoriented sum |I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3 (1 pA floor after spin normalization) and isothermal electrode-reversal symmetry verification",
    },
    notes=(
        "Isothermal self-consistent finite-bias open-boundary DFT-NEGF current "
        "via TranSIESTA and TBtrans in SIESTA 5.4.2 (Papior et al., Comput. "
        "Phys. Commun. 212, 8-24 (2017); unpolarized and collinear polarized "
        "only, V_{bias} in volts, ASCII AVTRANS in eV vs NetCDF .TBT.nc in Ry)."
    ),
)
