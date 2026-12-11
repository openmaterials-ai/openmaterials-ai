"""Operators (edges) of the lattice thermal-transport DAG.

Each Operator declares its inputs, output(s), parameters, schemes, and a
sympy formula stating what it computes. The sympy symbols and IndexedBase
used by the formulas live in this module too. They are the substantive
content of "what is computed", and the indices they use match the index
signatures declared on the spaces in `nodes`.
"""

from __future__ import annotations

import sympy as sp

from omai.operator.dimensions import (
    DIMENSIONLESS,
    ENERGY,
    FREQUENCY,
    LENGTH,
    TEMPERATURE,
    TIME,
    VOLUME,
)
from omai.operator.operator import Operator, Parameter
from omai.thermal_transport.operator.nodes import (
    ANHARMONIC_LINEWIDTH,
    BARE_DYNAMICAL_MATRIX,
    BORN_CHARGES,
    BOUNDARY_LINEWIDTH,
    DIELECTRIC_TENSOR,
    DYNAMICAL_MATRIX,
    EIGENVECTORS,
    ENTROPY,
    FORCE_CONSTANTS_2,
    FORCE_CONSTANTS_3,
    FREQUENCY_STATE,
    GROUP_VELOCITY,
    HEAT_CAPACITY,
    HELMHOLTZ_FREE_ENERGY,
    GRUNEISEN,
    INTERNAL_ENERGY,
    ISOTOPE_ABUNDANCES,
    ISOTOPIC_LINEWIDTH,
    MEAN_FREE_DISPLACEMENT_DIRECT,
    MEAN_FREE_DISPLACEMENT_RTA,
    MOLAR_ENTROPY,
    MOLAR_HEAT_CAPACITY,
    MOLAR_HELMHOLTZ_FREE_ENERGY,
    MOLAR_INTERNAL_ENERGY,
    PHASE_SPACE_3PH,
    PHONON_DOS,
    POTENTIAL,
    TEMPERATURE_STATE,
    CUMULATIVE_KAPPA_MFP,
    CUMULATIVE_KAPPA_OMEGA,
    THERMAL_CONDUCTIVITY,
    THERMAL_CONDUCTIVITY_DIRECT,
    THERMAL_CONDUCTIVITY_QHGK,
    THERMAL_CONDUCTIVITY_RTA,
    THERMAL_CONDUCTIVITY_WIGNER,
    THERMAL_CONDUCTIVITY_WIGNER_COHERENCES,
    THERMAL_CONDUCTIVITY_WIGNER_POPULATIONS,
    TOTAL_LINEWIDTH,
    VOLUMETRIC_HEAT_CAPACITY,
    # MD primitives (phase 2 P2)
    TRAJECTORY,
    HEAT_CURRENT,
    HEAT_CURRENT_ACF,
    VELOCITY_AUTOCORRELATION,
    MEAN_SQUARED_DISPLACEMENT,
    # MD-based κ (phase 2 P3)
    THERMAL_CONDUCTIVITY_GREEN_KUBO,
    THERMAL_CONDUCTIVITY_NEMD,
    THERMAL_CONDUCTIVITY_HNEMD,
    # Amorphous / localization diagnostics (kaldo delta scan, records 208-211)
    PARTICIPATION_RATIO,
    MODAL_DIFFUSIVITY,
    # Coherent phonon transport (Landauer)
    PHONON_TRANSMISSION,
    THERMAL_CONDUCTANCE_LANDAUER,
    # Nuclear-quantum-effects layer (Cookbook Slice 1, i-PI, records 212-215)
    QUANTUM_KINETIC_ENERGY,
    HEAT_CAPACITY_PIMD,
    # Enhanced-sampling free energy (Cookbook Slice 2, PLUMED, record 216)
    POTENTIAL_OF_MEAN_FORCE,
    # Committee force-spread exceedance (NEP active learning)
    POTENTIAL_UNCERTAINTY_EXCEEDANCE,
    # Canonical mean potential energy of classical MD
    MEAN_POTENTIAL_ENERGY,
)


# ---------------------------------------------------------------------------
# Symbols and indexed bases used by the formulas below
# ---------------------------------------------------------------------------

_i, _j, _k = sp.symbols("i j k", integer=True)
_alpha, _beta = sp.symbols(r"\alpha \beta", integer=True)
_nu, _nu_p, _nu_pp = sp.symbols(r"\nu \nu' \nu''", integer=True)

_q, _qp = sp.symbols(r"\mathbf{q} \mathbf{q'}")
_R, _Rp = sp.symbols(r"\mathbf{R} \mathbf{R'}")

_T = sp.Symbol("T", positive=True)
_hbar = sp.Symbol(r"\hbar", positive=True)
_kB = sp.Symbol("k_B", positive=True)
_V_cell = sp.Symbol("V_{cell}", positive=True)
_N_atoms = sp.Symbol("N", positive=True, integer=True)
_N_q = sp.Symbol("N_q", positive=True, integer=True)
_N_modes = 3 * _N_atoms

_M = sp.IndexedBase("M")
_m_atom = sp.IndexedBase("m")
_r_pos = sp.IndexedBase("r")
_Phi2 = sp.IndexedBase(r"\Phi^{(2)}")
_Phi3 = sp.IndexedBase(r"\Phi^{(3)}")
_D = sp.IndexedBase("D")
_dDdq = sp.IndexedBase(r"\partial D/\partial q")
_omega = sp.IndexedBase(r"\omega")
_e = sp.IndexedBase("e")
_v = sp.IndexedBase("v")
_c = sp.IndexedBase("c")
_Gamma = sp.IndexedBase(r"\Gamma")
_F = sp.IndexedBase("F")
_kappa = sp.IndexedBase(r"\kappa")
_M_collision = sp.IndexedBase(r"\mathcal{M}")

_V_pot = sp.Function("V")
_u_set = sp.Symbol(r"\{u\}")
_u_i_0 = sp.Symbol("u_i(0)")
_u_j_R = sp.Symbol("u_j(R)")
_u_k_Rp = sp.Symbol("u_k(R')")
_n_BE = sp.Function("n_{BE}")
_delta = sp.Function(r"\delta")
_V3sq = sp.Function("|V_3|^2")
_V_provided = sp.Symbol(r"V_{\mathrm{provided}}")
_T_provided = sp.Symbol(r"T_{\mathrm{provided}}", positive=True)


# ---------------------------------------------------------------------------
# Formulas
# ---------------------------------------------------------------------------

# Φ²_{ij}(R) = ∂²V/(∂u_i(0) ∂u_j(R)) at u=0
_FC2_FORMULA = sp.Eq(
    _Phi2[_i, _j, _R],
    sp.Derivative(_V_pot(_u_set), _u_i_0, _u_j_R),
)

# Φ³_{ijk}(R, R') = ∂³V/(∂u_i(0) ∂u_j(R) ∂u_k(R')) at u=0
_FC3_FORMULA = sp.Eq(
    _Phi3[_i, _j, _k, _R, _Rp],
    sp.Derivative(_V_pot(_u_set), _u_i_0, _u_j_R, _u_k_Rp),
)

# D_bare_{ij}(q) = (1/√(M_i M_j)) Σ_R Φ²_{ij}(R) exp(i q·R)
_D_bare = sp.IndexedBase(r"D^{bare}")
_DM_BARE_FORMULA = sp.Eq(
    _D_bare[_i, _j, _q],
    sp.Sum(_Phi2[_i, _j, _R] * sp.exp(sp.I * _q * _R), (_R, -sp.oo, sp.oo))
    / sp.sqrt(_M[_i] * _M[_j]),
)

# Non-polar branch: D(q) = D_bare(q) (identity pass-through).
_DM_IDENTITY_FORMULA = sp.Eq(_D[_i, _j, _q], _D_bare[_i, _j, _q])

# Polar branch: D(q) = D_bare(q) + D_NAC(q, Z*, ε∞)
# where the NAC term diverges non-analytically as q→0:
#   D^NAC_{iα,jβ}(q) = (4π/V_cell √(M_i M_j))
#                      × (Σ_γ q_γ Z*_{i,γα}) (Σ_δ q_δ Z*_{j,δβ})
#                      / (Σ_γδ q_γ ε∞_{γδ} q_δ)
_Z_star = sp.IndexedBase(r"Z^*")
_eps_inf = sp.IndexedBase(r"\varepsilon_\infty")
_gamma_idx, _delta_idx = sp.symbols(r"\gamma \delta", integer=True)

# Gonze-Lee non-analytic term in the q -> 0 limit (Gonze and Lee, Phys. Rev. B 55, 10355
# (1997), eq. 79), Gaussian units (4 pi q_e^2 -> q_e^2/epsilon_vac in SI): for the atom pair
# (i, j) the 3x3 Cartesian block (alpha, beta) of D, as for D^{bare}, is the outer product of
# the contracted Born charges (q . Z*_i)_alpha = sum_gamma q_gamma Z*_{i, gamma alpha} and
# (q . Z*_j)_beta over the scalar q . eps_inf . q, divided by sqrt(M_i M_j). The direction of q
# is what survives the limit, which is the LO-TO splitting at Gamma. Finite-q Ewald forms
# (Gonze-Lee, Wang) are the representations' business.
_q_comp = sp.IndexedBase("q")
_q_e = sp.Symbol("q_e")

_DM_NAC_TERM = (
    (4 * sp.pi * _q_e**2 / (_V_cell * sp.sqrt(_M[_i] * _M[_j])))
    * sp.Sum(_q_comp[_gamma_idx] * _Z_star[_i, _gamma_idx, _alpha],
             (_gamma_idx, 1, 3))
    * sp.Sum(_q_comp[_delta_idx] * _Z_star[_j, _delta_idx, _beta],
             (_delta_idx, 1, 3))
    / sp.Sum(_q_comp[_gamma_idx] * _eps_inf[_gamma_idx, _delta_idx] * _q_comp[_delta_idx],
             (_gamma_idx, 1, 3), (_delta_idx, 1, 3))
)
_DM_NAC_FORMULA = sp.Eq(
    _D[_i, _j, _q],
    _D_bare[_i, _j, _q] + _DM_NAC_TERM,
)

# Σ_j D_{ij}(q) e_{j,q,ν} = ω²_{q,ν} e_{i,q,ν}  (free i)
_DISP_FORMULA = sp.Eq(
    sp.Sum(_D[_i, _j, _q] * _e[_j, _q, _nu], (_j, 1, _N_modes)),
    _omega[_q, _nu] ** 2 * _e[_i, _q, _nu],
)

# v^α_{q,ν} = (1/2ω_{q,ν}) Σ_{i,j} e*_{i,q,ν} (∂D_{ij}/∂q^α) e_{j,q,ν}
_GV_FORMULA = sp.Eq(
    _v[_alpha, _q, _nu],
    sp.Sum(
        sp.Sum(
            sp.conjugate(_e[_i, _q, _nu]) * _dDdq[_i, _j, _alpha, _q] * _e[_j, _q, _nu],
            (_j, 1, _N_modes),
        ),
        (_i, 1, _N_modes),
    )
    / (2 * _omega[_q, _nu]),
)

# c_{q,ν}(T) = (ℏω)² / (4 k_B T² sinh²(ℏω / 2 k_B T))
_HC_FORMULA = sp.Eq(
    _c[_q, _nu],
    (_hbar * _omega[_q, _nu]) ** 2
    / (4 * _kB * _T**2 * sp.sinh(_hbar * _omega[_q, _nu] / (2 * _kB * _T)) ** 2),
)


# Per-mode harmonic thermodynamics. _x = ℏω / (k_B T) is the standard
# dimensionless variable, and n_BE takes exactly this dimensionless
# argument (matching the sibling free-energy / heat-capacity forms, which
# already spell out ℏω/(k_B T) inside their log / sinh). The canonical
# forms below are then:
#   f_qν(T) = (ℏω/2) + k_B T ln(1 - e^{-x})
#   s_qν(T) = (ℏω/T) · n_BE(x) − k_B ln(1 - e^{-x})
#   e_qν(T) = ℏω · (1/2 + n_BE(x))
_f_mode = sp.IndexedBase("f")
_s_mode = sp.IndexedBase("s")
_e_mode = sp.IndexedBase("e")

_x_hw = _hbar * _omega[_q, _nu] / (_kB * _T)

_FREE_ENERGY_FORMULA = sp.Eq(
    _f_mode[_q, _nu],
    (_hbar * _omega[_q, _nu]) / 2
    + _kB * _T * sp.log(1 - sp.exp(-_x_hw)),
)

_ENTROPY_FORMULA = sp.Eq(
    _s_mode[_q, _nu],
    _hbar * _omega[_q, _nu] / _T * _n_BE(_x_hw)
    - _kB * sp.log(1 - sp.exp(-_x_hw)),
)

_INTERNAL_ENERGY_FORMULA = sp.Eq(
    _e_mode[_q, _nu],
    _hbar * _omega[_q, _nu] * (sp.Rational(1, 2) + _n_BE(_x_hw)),
)


# Molar contractions: (N_A / N_q) Σ_qν · per-mode form
_N_A = sp.Symbol("N_A", positive=True)
_F_mol_sym = sp.Symbol(r"F_{mol}")
_S_mol_sym = sp.Symbol(r"S_{mol}")
_E_mol_sym = sp.Symbol(r"E_{mol}")

_MOLAR_FREE_ENERGY_FORMULA = sp.Eq(
    _F_mol_sym,
    _N_A * sp.Sum(_f_mode[_q, _nu], (_q, 1, _N_q), (_nu, 1, _N_modes)) / _N_q,
)

_MOLAR_ENTROPY_FORMULA = sp.Eq(
    _S_mol_sym,
    _N_A * sp.Sum(_s_mode[_q, _nu], (_q, 1, _N_q), (_nu, 1, _N_modes)) / _N_q,
)

_MOLAR_INTERNAL_ENERGY_FORMULA = sp.Eq(
    _E_mol_sym,
    _N_A * sp.Sum(_e_mode[_q, _nu], (_q, 1, _N_q), (_nu, 1, _N_modes)) / _N_q,
)

# Γ_{q,ν} = (π / 2N_q ℏ²) Σ_{q', ν', ν''} |V_3|² × [
#     (1 + n' + n'') δ(ω - ω' - ω'')
#   + 2 (n' - n'') δ(ω + ω' - ω'')
# ]   (q'' = q - q' implicit by crystal momentum conservation)
# This is the linewidth Γ = Im Σ = 1/(2τ), the canonical convention of
# normalizations.py. With |V_3|² an energy squared (ℏ³ included below) it
# equals, in angular units, phono3py's imaginary self-energy (Togo, Chaput and Tanaka, PRB 91,
# 094306 (2015)) and half of ShengBTE's rate 1/τ (Li, Carrete, Katcho and
# Mingo, Comput. Phys. Commun. 185, 1747 (2014)). The 1/N_q makes the
# Brillouin-zone sum a mean, so Γ converges as the q-mesh refines.
_om = _omega[_q, _nu]
_om_p = _omega[_qp, _nu_p]
_om_pp = _omega[_q - _qp, _nu_pp]
# n_BE takes the dimensionless ℏω/(k_B T), same convention as the harmonic
# thermodynamics forms above.
_n_p = _n_BE(_hbar * _om_p / (_kB * _T))
_n_pp = _n_BE(_hbar * _om_pp / (_kB * _T))
_V3 = _V3sq(_q, _nu, _qp, _nu_p, _q - _qp, _nu_pp)
_combination = (1 + _n_p + _n_pp) * _delta(_om - _om_p - _om_pp)
_absorption = 2 * (_n_p - _n_pp) * _delta(_om + _om_p - _om_pp)

_LW_FORMULA = sp.Eq(
    _Gamma[_q, _nu],
    sp.pi / (2 * _N_q * _hbar**2)
    * sp.Sum(
        _V3 * (_combination + _absorption),
        (_qp, 1, _N_q),
        (_nu_p, 1, _N_modes),
        (_nu_pp, 1, _N_modes),
    ),
)


# Auxiliary structural definition of |V₃|² (Maradudin-Fein form), an energy
# squared. The main formula above uses |V₃|² as an opaque kernel; this
# auxiliary equation makes the eigenvector / FC3 / mass dependence explicit,
# so the same kernel can be reused verbatim in the LBTE collision matrix Ω~
# (see _M_DEFINITION below). As in the Gruneisen contraction, i, j, k run over
# the 3N (atom, Cartesian) coordinates of the cell, m_i is the mass of the
# atom carrying coordinate i, and R, R' over the cells of the second and third
# atoms with their Bloch phases. Written in the decay labeling q'' = q - q';
# the absorption term follows by q' -> -q' with e(-q') = e(q')*. The collision
# matrix evaluates it in the q + q' + q'' = G labeling, where
# |V₃|²(q, q', -q-q') is the decay-labeled kernel at (q, -q', q+q').
_e = sp.IndexedBase("e")
_m = sp.IndexedBase("m")
_V3sq_definition_rhs = (
    sp.Abs(
        sp.Sum(
            _Phi3[_i, _j, _k, _R, _Rp]
            * _e[_i, _q, _nu] * sp.conjugate(_e[_j, _qp, _nu_p])
            * sp.conjugate(_e[_k, _q - _qp, _nu_pp])
            * sp.exp(-sp.I * _qp * _R) * sp.exp(-sp.I * (_q - _qp) * _Rp)
            / sp.sqrt(_m[_i] * _m[_j] * _m[_k]),
            (_i, 1, _N_modes), (_j, 1, _N_modes), (_k, 1, _N_modes),
            (_R, -sp.oo, sp.oo), (_Rp, -sp.oo, sp.oo),
        )
    ) ** 2
    * _hbar**3
    / (8 * _omega[_q, _nu] * _omega[_qp, _nu_p] * _omega[_q - _qp, _nu_pp])
)
_V3SQ_DEFINITION = sp.Eq(_V3, _V3sq_definition_rhs)

# RTA closed form: F^α_{q,ν} = v^α_{q,ν} / (2 Γ_{q,ν})
_BTE_RTA_FORMULA = sp.Eq(
    _F[_alpha, _q, _nu],
    _v[_alpha, _q, _nu] / (2 * _Gamma[_q, _nu]),
)

# LBTE / direct-inverse: Σ_{q'ν'} M_{qν,q'ν'} F^α_{q'ν'} = c_{qν} v^α_{qν}
#
# M is the symmetric weighting M = C^(1/2) Ω~ C^(1/2) of Chaput's symmetric
# collision matrix Ω~ (Phys. Rev. Lett. 110, 265506 (2013)), C = diag(c). In
# the representation f = sinh(ħω/2k_BT) n^(1) the linearized three-phonon
# operator is symmetric: its diagonal is the scattering rate 1/τ = 2Γ (angular
# units, the same Γ as compute_linewidth) and its off-diagonal elements are
# built from the same |V₃|² with the constant of 2Γ (twice compute_linewidth's
# π/(2N_q ħ²)), weighted by 1/sinh(ħω''/2k_BT) = 2 sqrt(n''(n''+1))
# of the third mode, with momentum conservation q + q' + q'' = G and the three
# energy channels. With M F = c v the relaxation-time limit is F = v/(2Γ), and
# κ N_q V = Σ sqrt(c c') v (Ω~^-1) v is positive semidefinite whenever Ω~ is.
# The BZ-summation strategy for Σ_{ν''} and the outer Σ_{q'} stays a
# discretization choice (declared on per-code OperatorRepresentationSpecs).
_om = _omega[_q, _nu]
_om_p = _omega[_qp, _nu_p]
_om_pp = _omega[-_q - _qp, _nu_pp]
# n_BE takes the dimensionless ℏω/(k_B T), same convention as compute_linewidth.
_n_pp = _n_BE(_hbar * _om_pp / (_kB * _T))
_V3_sym = _V3sq(_q, _nu, _qp, _nu_p, -_q - _qp, _nu_pp)

_OMEGA_TILDE = (
    2 * _Gamma[_q, _nu] * sp.KroneckerDelta(_q, _qp) * sp.KroneckerDelta(_nu, _nu_p)
    + sp.pi / (_N_q * _hbar**2) * sp.Sum(
        _V3_sym * 2 * sp.sqrt(_n_pp * (1 + _n_pp))
        * (_delta(_om_p - _om + _om_pp) + _delta(_om_p - _om - _om_pp)
           + _delta(_om_p + _om - _om_pp)),
        (_nu_pp, 1, _N_modes),
    )
)

_M_DEFINITION = sp.Eq(
    _M_collision[_q, _nu, _qp, _nu_p],
    sp.sqrt(_c[_q, _nu] * _c[_qp, _nu_p]) * _OMEGA_TILDE,
)

_BTE_DIRECT_FORMULA_SYSTEM = sp.Eq(
    sp.Sum(
        _M_collision[_q, _nu, _qp, _nu_p] * _F[_alpha, _qp, _nu_p],
        (_qp, 1, _N_q),
        (_nu_p, 1, _N_modes),
    ),
    _c[_q, _nu] * _v[_alpha, _q, _nu],
)

# The Operator's formula carries the linear-system equation. The full
# definition of M is available as `_M_DEFINITION` for any consumer that
# wants to render or symbolically substitute it. Together they fully pin
# down the linearized BTE, modulo the BZ-summation strategy for the
# inner Σ_{ν''} and the outer Σ_{q'}, which remains a free
# discretization choice (declared on per-code OperatorRepresentationSpecs).
_BTE_DIRECT_FORMULA = _BTE_DIRECT_FORMULA_SYSTEM

# κ^{αβ} = (1 / V_cell N_q) Σ_{q,ν} c_{q,ν} v^α_{q,ν} F^β_{q,ν}
_KAPPA_FORMULA = sp.Eq(
    _kappa[_alpha, _beta],
    sp.Sum(
        _c[_q, _nu] * _v[_alpha, _q, _nu] * _F[_beta, _q, _nu],
        (_q, 1, _N_q),
        (_nu, 1, _N_modes),
    )
    / (_V_cell * _N_q),
)


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

provide_potential = Operator(
    name="provide_potential",
    inputs=(),
    outputs=(POTENTIAL,),
    formula=sp.Eq(_V_pot(_u_set), _V_provided),
    description="Source: an opaque label for the chosen potential (Tersoff, PBE, ...).",
)

provide_temperature = Operator(
    name="provide_temperature",
    inputs=(),
    outputs=(TEMPERATURE_STATE,),
    parameters=(Parameter("temperature", TEMPERATURE),),
    formula=sp.Eq(_T, _T_provided),
    description="Source: the temperature at which subsequent T-dependent observables are evaluated.",
)


_Z_star_provided = sp.Symbol(r"Z^*_{provided}")
_eps_provided = sp.Symbol(r"\varepsilon_{\infty,provided}")

provide_born_charges = Operator(
    name="provide_born_charges",
    inputs=(),
    outputs=(BORN_CHARGES,),
    formula=sp.Eq(_Z_star[_i, _gamma_idx, _alpha], _Z_star_provided),
    description=(
        "Source: per-atom Born effective-charge tensor Z*_{i,αβ}. Typically "
        "read from a BORN file produced by a DFT linear-response calculation. "
        "Required only for polar materials; non-polar runs do not consume "
        "BornCharges anywhere downstream."
    ),
)


provide_dielectric_tensor = Operator(
    name="provide_dielectric_tensor",
    inputs=(),
    outputs=(DIELECTRIC_TENSOR,),
    formula=sp.Eq(_eps_inf[_gamma_idx, _delta_idx], _eps_provided),
    description=(
        "Source: macroscopic (electronic) dielectric tensor ε∞. Usually read "
        "from the same BORN file alongside the Born charges. Used only by "
        "the polar branch of the DM construction."
    ),
)

compute_force_constants_2 = Operator(
    name="compute_force_constants[order=2]",
    inputs=(POTENTIAL,),
    outputs=(FORCE_CONSTANTS_2,),
    schemes={"symmetry_group": "C1"},
    formula=_FC2_FORMULA,
    description=(
        "Second derivative of the potential at equilibrium, after harmonic "
        "truncation. The space-group symmetry G of the crystal acts on the "
        "Cartesian indices and lattice vectors, Φ²_{ij}(R) = "
        "R(g)_{ii'} R(g)_{jj'} Φ²_{i'j'}(g·R); declaring symmetry_group=G "
        "asserts that the computed tensor is averaged over G, equivalent to "
        "evaluating only on the irreducible set of displacements. "
        "symmetry_group=C1 means no reduction (independent calculation on "
        "every Cartesian displacement)."
    ),
)

compute_force_constants_3 = Operator(
    name="compute_force_constants[order=3]",
    inputs=(POTENTIAL,),
    outputs=(FORCE_CONSTANTS_3,),
    schemes={"symmetry_group": "C1"},
    formula=_FC3_FORMULA,
    description=(
        "Third derivative of the potential at equilibrium, after cubic "
        "truncation. Space-group symmetry G enters analogously to the "
        "harmonic case, now reducing the set of inequivalent atomic "
        "triplets (i,j,k; R,R'). symmetry_group=C1 means the full "
        "non-symmetry-reduced triplet set is sampled."
    ),
)

compute_dynamical_matrix = Operator(
    name="compute_dynamical_matrix",
    inputs=(FORCE_CONSTANTS_2,),
    outputs=(BARE_DYNAMICAL_MATRIX,),
    formula=_DM_BARE_FORMULA,
    description=(
        "Bloch sum over lattice vectors, mass-weighted. Produces the "
        "analytic (bare) dynamical matrix; the downstream DynamicalMatrix "
        "is reached either via identity_dm (non-polar) or via "
        "apply_nac_correction (polar). The split is needed because the "
        "non-analytic correction adds a q-direction-dependent term at "
        "q→0 that cannot be expressed as a real-space Bloch sum."
    ),
)


identity_dm = Operator(
    name="identity_dm",
    inputs=(BARE_DYNAMICAL_MATRIX,),
    outputs=(DYNAMICAL_MATRIX,),
    formula=_DM_IDENTITY_FORMULA,
    # Closed-form pass-through; the heuristic flunks it on shared index
    # symbols (i, j, q), but the formula is literally LHS = RHS_other_base
    # and lambdifies trivially.
    is_executable_in_sympy_override=True,
    description=(
        "Non-polar branch: the downstream DynamicalMatrix is just the bare "
        "Bloch sum, unchanged. This edge exists to keep the DAG acyclic "
        "while letting compute_dispersion (and everything below) consume "
        "a single DynamicalMatrix node regardless of whether the run is "
        "polar or non-polar."
    ),
)


apply_nac_correction = Operator(
    name="apply_nac_correction",
    inputs=(BARE_DYNAMICAL_MATRIX, BORN_CHARGES, DIELECTRIC_TENSOR),
    outputs=(DYNAMICAL_MATRIX,),
    schemes={"nac_scheme": "gonze_lee"},
    formula=_DM_NAC_FORMULA,
    description=(
        "Polar branch: adds the non-analytic correction (LO-TO splitting) to "
        "the bare dynamical matrix from the Born effective charges Z* and the "
        "high-frequency dielectric tensor eps_inf. In the q -> 0 limit the "
        "Cartesian block (alpha, beta) of the atom pair (i, j) is "
        "4 pi q_e^2 (sum_gamma q_gamma Z*_{i,gamma alpha}) (sum_delta q_delta "
        "Z*_{j,delta beta}) / (V_cell sqrt(M_i M_j) q . eps_inf . q) (Gonze and "
        "Lee, Phys. Rev. B 55, 10355 (1997), eq. 79; Gaussian units, 4 pi q_e^2 "
        "-> q_e^2/epsilon_vac in SI): the wavevector enters contracted with the "
        "Born charges and with eps_inf, so only its direction survives and the "
        "term depends on the direction of approach to Gamma. Default nac_scheme "
        "is gonze_lee (the Gaussian-truncated reciprocal-space sum phonopy "
        "implements via Phonopy(nac_method='gonze')); the parry_brigham / Wang "
        "Ewald summation is an alternative. SUPERSEDES the schematic form that "
        "multiplied free components q^alpha and q^beta instead of contracting "
        "q_gamma, so that its q dependence cancelled, and that lacked q_e^2."
    ),
)

compute_dispersion = Operator(
    name="compute_dispersion",
    inputs=(DYNAMICAL_MATRIX,),
    outputs=(FREQUENCY_STATE, EIGENVECTORS),
    formula=_DISP_FORMULA,
    description=(
        "Eigendecomposition of D(q): produces ω_qν and orthonormal e_qν. "
        "Implicit equation; degenerate subspaces have rotation freedom on e."
    ),
)

compute_group_velocity = Operator(
    name="compute_group_velocity",
    inputs=(DYNAMICAL_MATRIX, FREQUENCY_STATE, EIGENVECTORS),
    outputs=(GROUP_VELOCITY,),
    schemes={"gv_method": "hellmann_feynman"},
    formula=_GV_FORMULA,
    description=(
        "Hellmann-Feynman applied to the eigenvalue equation. The alternative "
        "is finite-difference of ω(q); both converge but disagree at degenerate "
        "subspaces, where the analytic form requires diagonalising ∂D/∂q in the "
        "degenerate subspace and the finite-difference form silently picks an "
        "arbitrary basis."
    ),
)

compute_heat_capacity = Operator(
    name="compute_heat_capacity",
    inputs=(FREQUENCY_STATE, TEMPERATURE_STATE),
    outputs=(HEAT_CAPACITY,),
    formula=_HC_FORMULA,
    # Closed-form: c(ω,T) = (ℏω)² / (4 k_B T² sinh²(ℏω/2k_BT)).
    # Heuristic flunks on shared (q, ν) index symbols; formula lambdifies cleanly.
    is_executable_in_sympy_override=True,
    description="Quantum (Bose-Einstein) per-mode heat capacity at temperature T.",
)


compute_free_energy = Operator(
    name="compute_free_energy",
    inputs=(FREQUENCY_STATE, TEMPERATURE_STATE),
    outputs=(HELMHOLTZ_FREE_ENERGY,),
    formula=_FREE_ENERGY_FORMULA,
    # Closed-form: f(ω,T) = ℏω/2 + k_B T log(1 - exp(-ℏω/k_B T)).
    is_executable_in_sympy_override=True,
    description=(
        "Per-mode Helmholtz free energy at temperature T (sibling of "
        "compute_heat_capacity). Includes the zero-point ℏω/2 contribution "
        "plus the k_B T log term."
    ),
)


compute_entropy = Operator(
    name="compute_entropy",
    inputs=(FREQUENCY_STATE, TEMPERATURE_STATE),
    outputs=(ENTROPY,),
    formula=_ENTROPY_FORMULA,
    # Closed-form per-mode entropy. Uses an n_BE Function symbol that is
    # not directly lambdifiable to numpy; the executor must substitute the
    # explicit Bose-Einstein form before lambdifying.
    is_executable_in_sympy_override=True,
    description=(
        "Per-mode entropy at temperature T. Equivalent to -∂f/∂T; the "
        "explicit form uses n_BE(ℏω/(k_B T)) and the log of the partition "
        "factor."
    ),
)


compute_internal_energy = Operator(
    name="compute_internal_energy",
    inputs=(FREQUENCY_STATE, TEMPERATURE_STATE),
    outputs=(INTERNAL_ENERGY,),
    formula=_INTERNAL_ENERGY_FORMULA,
    # Closed-form per-mode internal energy: ℏω(1/2 + n_BE(ℏω/(k_B T))).
    # Same n_BE caveat as entropy.
    is_executable_in_sympy_override=True,
    description=(
        "Per-mode internal energy at temperature T, ℏω(1/2 + n_BE)."
    ),
)

compute_anharmonic_linewidth = Operator(
    name="compute_linewidth[channel=anharmonic_3ph]",
    inputs=(FREQUENCY_STATE, EIGENVECTORS, FORCE_CONSTANTS_3, TEMPERATURE_STATE),
    outputs=(ANHARMONIC_LINEWIDTH,),
    parameters=(Parameter("broadening_sigma", FREQUENCY),),
    schemes={
        "broadening_param": "stdev",
        "symmetry_group": "C1",
    },
    formula=_LW_FORMULA,
    auxiliary_formulas=(_V3SQ_DEFINITION,),
    description=(
        "Anharmonic 3-phonon linewidth Γ = Im Σ = 1/(2τ) from Fermi's "
        "golden rule, with the prefactor π/(2N_q ℏ²): in angular units "
        "phono3py's imaginary self-energy and half of ShengBTE's rate 1/τ. "
        "The kernel |V₃|² is "
        "the Maradudin-Fein matrix element (auxiliary_formulas[0]): Φ³ "
        "contracted with eigenvectors, mass factors and Bloch phases, scaled "
        "by ℏ³/(8 ω ω' ω''), an energy squared. The same kernel appears in "
        "the LBTE collision matrix Ω~ (solve_bte_direct.auxiliary_formulas[0]). "
        "Energy "
        "delta is replaced by a Gaussian of canonical width σ = stdev. "
        "n_BE(x) = (e^{x} - 1)^{-1} with x = ℏω/(k_B T). q'' is fixed by crystal "
        "momentum conservation: q'' = q - q' (mod a reciprocal lattice "
        "vector). Under crystal symmetry G ⊂ O(3), the BZ sum Σ_{q'} "
        "can be restricted to the irreducible wedge BZ/G with "
        "multiplicity weights |G·q'|; symmetry_group=G asserts this "
        "reduction. symmetry_group=C1 means the full ordered grid is "
        "summed."
    ),
)


# Tamura isotope-disorder scattering (Tamura, PRB 27, 858 (1983)). Tamura's
#   1/τ_iso(qν) = (π / 2N_q) ω_qν² Σ_{q'ν'} δ(ω_qν - ω_q'ν')
#                 × Σ_b g_b |Σ_α e*_{bα,qν} e_{bα,q'ν'}|²
# is the occupation relaxation rate, so the linewidth Γ = Im Σ = 1/(2τ)
# carries π / 4N_q (the canonical convention of normalizations.py, where the
# kaldo and ShengBTE isotopic arrays are 2Γ). b is the basis atom, α its
# Cartesian component (composite mode index 3(b-1) + α) and g_b its
# mass-variance factor. The 1/N_q makes the Brillouin-zone sum a mean, so
# Γ_iso converges as the q-mesh refines.
_b_atom = sp.Symbol("b", integer=True)
_iso_mode = 3 * (_b_atom - 1) + _alpha
_iso_overlap = sp.Sum(
    sp.conjugate(_e[_iso_mode, _q, _nu]) * _e[_iso_mode, _qp, _nu_p],
    (_alpha, 1, 3),
)
_iso_mass_sum = sp.Sum(
    sp.IndexedBase("g")[_b_atom] * sp.Abs(_iso_overlap) ** 2,
    (_b_atom, 1, _N_atoms),
)
_ISO_FORMULA = sp.Eq(
    sp.IndexedBase(r"\Gamma^{iso}")[_q, _nu],
    sp.pi / (4 * _N_q) * _omega[_q, _nu] ** 2 * sp.Sum(
        _delta(_omega[_q, _nu] - _omega[_qp, _nu_p]) * _iso_mass_sum,
        (_qp, 1, _N_q), (_nu_p, 1, _N_modes),
    ),
)

compute_isotope_scattering = Operator(
    name="compute_isotope_scattering",
    inputs=(FREQUENCY_STATE, EIGENVECTORS, ISOTOPE_ABUNDANCES),
    outputs=(ISOTOPIC_LINEWIDTH,),
    schemes={"delta_broadening": "gaussian"},
    formula=_ISO_FORMULA,
    description=(
        "Isotopic linewidth Γ_iso = 1/(2τ) per mode (Tamura, PRB 27, 858 "
        "(1983)): Γ_iso(qν) = (π/4N_q) ω² Σ_{q'ν'} δ(ω - ω') Σ_b g_b "
        "|e_b(qν)* · e_b(q'ν')|², half of Tamura's rate 1/τ, with b the "
        "basis atom and the overlap over its Cartesian components. Linear "
        "in the per-atom mass-variance "
        "factor g_b and quadratic in ω; couples mode (q,ν) to all (q',ν') "
        "with matching frequency. Gauge-dependent per-element "
        "(inherits eigenvector basis at degenerate ω); the BZ-summed "
        "total is the observable. delta_broadening records how the "
        "energy δ is realized at finite q-mesh."
    ),
)


# Casimir / boundary scattering (Matthiessen form). The Casimir rate is
# 1/τ = |v_qν| / L, so the linewidth Γ = Im Σ = 1/(2τ) is
#   Γ_boundary(qν) = |v_qν| / (2L)
# where L is a length parameter for the sample size / mean free path cap.
_L_boundary = sp.Symbol("L", positive=True)
_BOUNDARY_FORMULA = sp.Eq(
    sp.IndexedBase(r"\Gamma^{bnd}")[_q, _nu],
    sp.sqrt(sp.Sum(
        _v[_alpha, _q, _nu] ** 2, (_alpha, 1, 3),
    )) / (2 * _L_boundary),
)

compute_boundary_scattering = Operator(
    name="compute_boundary_scattering",
    inputs=(FREQUENCY_STATE, GROUP_VELOCITY),
    outputs=(BOUNDARY_LINEWIDTH,),
    parameters=(Parameter("boundary_length_scale", LENGTH),),
    formula=_BOUNDARY_FORMULA,
    description=(
        "Casimir boundary linewidth Γ = |v| / (2L), half the Casimir rate "
        "1/τ = |v| / L, with L a user-supplied sample / mean-free-path "
        "length scale. Linear in "
        "the group-velocity magnitude; independent of temperature. "
        "Inherits GroupVelocity's gauge-dependence at degenerate ω."
    ),
)


# Matthiessen sum: Γ_total = Γ_anharmonic + Γ_isotope + Γ_boundary
_GAMMA_total = sp.IndexedBase(r"\Gamma^{tot}")
_GAMMA_anh = sp.IndexedBase(r"\Gamma^{anh}")
_GAMMA_iso = sp.IndexedBase(r"\Gamma^{iso}")
_GAMMA_bnd = sp.IndexedBase(r"\Gamma^{bnd}")
_SUM_LINEWIDTHS_FORMULA = sp.Eq(
    _GAMMA_total[_q, _nu],
    _GAMMA_anh[_q, _nu] + _GAMMA_iso[_q, _nu] + _GAMMA_bnd[_q, _nu],
)

sum_linewidths = Operator(
    name="sum_linewidths",
    inputs=(ANHARMONIC_LINEWIDTH, ISOTOPIC_LINEWIDTH, BOUNDARY_LINEWIDTH),
    outputs=(TOTAL_LINEWIDTH,),
    formula=_SUM_LINEWIDTHS_FORMULA,
    # Closed-form Matthiessen sum Γ_tot = Γ_anh + Γ_iso + Γ_bnd; the
    # heuristic flunks on the shared (q, ν) index symbols.
    is_executable_in_sympy_override=True,
    description=(
        "Matthiessen sum of all scattering channels. The BTE solver "
        "consumes the total; runs that don't model a channel feed zero "
        "on that input."
    ),
)


provide_isotope_abundances = Operator(
    name="provide_isotope_abundances",
    inputs=(),
    outputs=(ISOTOPE_ABUNDANCES,),
    formula=sp.Eq(
        sp.IndexedBase("g")[_i],
        sp.Symbol("g_{provided}"),
    ),
    description=(
        "Source: per-atom isotopic mass-variance factor g_i. Either "
        "natural-abundance defaults (computed from a periodic-table "
        "lookup) or user-supplied values for isotopically enriched "
        "samples."
    ),
)

solve_bte_rta = Operator(
    name="solve_bte[bte_solver=rta]",
    inputs=(FREQUENCY_STATE, GROUP_VELOCITY, TOTAL_LINEWIDTH, TEMPERATURE_STATE),
    outputs=(MEAN_FREE_DISPLACEMENT_RTA,),
    schemes={"bte_solver": "rta"},
    formula=_BTE_RTA_FORMULA,
    description=(
        "Relaxation-time approximation: F = v / (2Γ). Closed-form per "
        "mode. Drops the off-diagonal terms of the collision matrix, so "
        "κ_RTA inherits Linewidth's gauge-dependence."
    ),
)

solve_bte_direct = Operator(
    name="solve_bte[bte_solver=direct_inverse]",
    inputs=(
        FREQUENCY_STATE, EIGENVECTORS, FORCE_CONSTANTS_3, GROUP_VELOCITY, HEAT_CAPACITY,
        TOTAL_LINEWIDTH, TEMPERATURE_STATE,
    ),
    outputs=(MEAN_FREE_DISPLACEMENT_DIRECT,),
    parameters=(Parameter("broadening_sigma", FREQUENCY),),
    schemes={
        "bte_solver": "direct_inverse",
        "broadening_param": "stdev",
        "isotope_scattering": "diagonal",
        "symmetry_group": "C1",
    },
    formula=_BTE_DIRECT_FORMULA,
    auxiliary_formulas=(_M_DEFINITION,),
    description=(
        "Full linearized BTE: solve M F = c v for the mean free displacement F. "
        "M = C^(1/2) Omega~ C^(1/2) weights Chaput's symmetric collision matrix "
        "Omega~ (Phys. Rev. Lett. 110, 265506 (2013)) by the per-mode heat "
        "capacities C = diag(c) (auxiliary_formulas[0]). The diagonal of Omega~ "
        "is the total scattering rate 2 Gamma, isotope and boundary scattering "
        "included. Off the diagonal only three-phonon scattering enters "
        "(isotope_scattering=diagonal), as in kaldo, phono3py and ShengBTE. The "
        "off-diagonal elements carry the kernel |V_3|^2, defined once on "
        "compute_linewidth[channel=anharmonic_3ph] from ForceConstants[order=3] "
        "and Eigenvectors and read in the labeling q + q' + q'' = G as the "
        "decay-labeled kernel at (q, -q', q + q'). They share that edge's smeared delta "
        "(broadening_sigma, broadening_param) and carry the constant "
        "pi/(N_q hbar^2), twice its prefactor, the weight 2 sqrt(n''(n''+1)) of "
        "the third mode and the three energy channels. The relaxation-time "
        "limit is F = v/(2 Gamma). kappa from this F is the quadratic form "
        "sqrt(c) v . Omega~^-1 . sqrt(c) v over N_q V_cell, positive "
        "semidefinite whenever Omega~ is, and gauge-invariant. This form "
        "supersedes (2 Gamma/hbar) delta - Xi, which had the relaxation-time "
        "limit F = hbar c v/(2 Gamma), was not symmetric and placed the "
        "absorption channel at q'' = q - q'. Under crystal symmetry G the matrix "
        "M block-diagonalizes on the irreducible q-set BZ/G, so the linear "
        "system can be solved on the reduced space and unfolded by G. "
        "symmetry_group=G asserts this, and symmetry_group=C1 means M is "
        "inverted on the full grid. At a finite q-grid the BZ-summation "
        "strategy (full or irreducible) leaks into kappa. A convergence study "
        "in supercell and q-mesh is the resolution."
    ),
)

contract_kappa_rta = Operator(
    name="contract_kappa[bte_solver=rta]",
    inputs=(HEAT_CAPACITY, GROUP_VELOCITY, MEAN_FREE_DISPLACEMENT_RTA),
    outputs=(THERMAL_CONDUCTIVITY_RTA,),
    formula=_KAPPA_FORMULA,
    description=(
        "Per-mode contraction with F from RTA. The 1/Γ non-linearity "
        "propagates Linewidth's gauge-dependence into κ_RTA."
    ),
)

contract_kappa_direct = Operator(
    name="contract_kappa[bte_solver=direct_inverse]",
    inputs=(HEAT_CAPACITY, GROUP_VELOCITY, MEAN_FREE_DISPLACEMENT_DIRECT),
    outputs=(THERMAL_CONDUCTIVITY_DIRECT,),
    parameters=(Parameter("V_{cell}", VOLUME),),
    formula=_KAPPA_FORMULA,
    description="Per-mode contraction with the LBTE F; result is gauge-invariant.",
    # κ[α,β] shares the α,β index symbols across LHS/RHS (those are dummy
    # contraction indices, not the unknown), so the default disjoint-free-
    # symbol heuristic false-negatives. The contraction is closed-form
    # (an einsum), evaluable by the general Sum evaluator.
    is_executable_in_sympy_override=True,
)


# The method-neutral observable. The direct/iterative LBTE is the converged,
# exact route (unlike the RTA and MD approximants), so within the map's
# abstraction the exact-solver estimate IS the physical thermal conductivity:
# this identity edge connects the neutral node to the map and gives measured
# and method-unspecified kappa a home the other routes point at by tag. Only
# this one edge is minted (not one per route): the remaining routes are
# approximants related by the shared thermal_conductivity tag, and a formal
# "kappa[route] approximates kappa within error" edge lands only if an
# explicit agreement claim ever earns it (YAGNI).
resolve_thermal_conductivity = Operator(
    name="resolve_thermal_conductivity",
    inputs=(THERMAL_CONDUCTIVITY_DIRECT,),
    outputs=(THERMAL_CONDUCTIVITY,),
    formula=sp.Eq(_kappa[_alpha, _beta], _kappa[_alpha, _beta]),
    is_executable_in_sympy_override=True,
    description=(
        "Identity: the converged direct/iterative LBTE thermal conductivity "
        "is the physical observable within the map's abstraction. This edge "
        "anchors the method-neutral ThermalConductivity node, the home for "
        "measured and method-unspecified kappa; the RTA, Wigner, QHGK, and "
        "MD routes are approximants of the same observable, related by the "
        "shared thermal_conductivity tag rather than by their own edges."
    ),
)


# Wigner κ. Populations channel is the LBTE-like piece (numerically close to
# κ_LBTE); coherences channel couples bands at the same q through a
# Lorentzian-weighted mode-overlap. Both depend on the per-mode linewidth as
# the broadening width.
_v_alpha_qν = _v[_alpha, _q, _nu]
_v_beta_qνp = _v[_beta, _q, _nu_p]

# κ_W^pop ≈ (1/(V N_q)) Σ_qν c_qν v^α_qν v^β_qν τ_qν, equivalent to κ_LBTE
# under the populations-only restriction. We use the same form here for
# uniformity; the cross-code comparison rests on identical sympy.
_KAPPA_WIGNER_POP_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^{W,pop}")[_alpha, _beta],
    sp.Sum(_c[_q, _nu] * _v[_alpha, _q, _nu] * _F[_beta, _q, _nu],
           (_q, 1, _N_q), (_nu, 1, _N_modes)) / (_V_cell * _N_q),
)

# κ_W^coh = (1/(V N_q)) Σ_qνν' (ω_qν + ω_qν')/2 · (c_qν/ω_qν + c_qν'/ω_qν')
#                              · v^α_qν,qν' v^β_qν',qν
#                              · Γ_qν + Γ_qν' / [(ω_qν - ω_qν')² + (Γ_qν + Γ_qν')²]
#
# The mode-pair specific-heat weighting is the frequency-weighted Simoncelli
# form (ω+ω')/2 · (c/ω + c'/ω'), transcribed from the vendored phono3py SMM19
# solver phono3py/phono3py/conductivity/ms_smm19/kappa_solvers.py:122-126
# (prefactor = 0.25·(ℏω_s+ℏω_s')·(C_s/ℏω_s + C_s'/ℏω_s')), cross-checked
# against kaldo's off-diagonal C_{ss'}/(4 ω_s ω_s') QHGK kernel
# (kaldo/kaldo/conductivity.py:44-45, observables/harmonic_with_q_temp.py:77-81).
# This carries one fewer power of frequency than the earlier (c+c')/2·(ω+ω')/2
# encoding, restoring κ_C to the thermal-conductivity dimension. The Lorentzian
# is kept in the (Γ+Γ')/[(Δω)²+(Γ+Γ')²] convention shared with the QHGK sibling.
_KAPPA_WIGNER_COH_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^{W,coh}")[_alpha, _beta],
    sp.Sum(
        (_omega[_q, _nu] + _omega[_q, _nu_p]) / 2
        * (_c[_q, _nu] / _omega[_q, _nu] + _c[_q, _nu_p] / _omega[_q, _nu_p])
        * _v_alpha_qν * _v_beta_qνp
        * (_GAMMA_anh[_q, _nu] + _GAMMA_anh[_q, _nu_p])
        / ((_omega[_q, _nu] - _omega[_q, _nu_p]) ** 2
           + (_GAMMA_anh[_q, _nu] + _GAMMA_anh[_q, _nu_p]) ** 2),
        (_q, 1, _N_q), (_nu, 1, _N_modes), (_nu_p, 1, _N_modes),
    ) / (_V_cell * _N_q),
)

_KAPPA_WIGNER_TOTAL_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^W")[_alpha, _beta],
    sp.IndexedBase(r"\kappa^{W,pop}")[_alpha, _beta]
    + sp.IndexedBase(r"\kappa^{W,coh}")[_alpha, _beta],
)


compute_kappa_wigner_populations = Operator(
    name="compute_kappa[transport_model=wigner_populations]",
    inputs=(HEAT_CAPACITY, GROUP_VELOCITY, MEAN_FREE_DISPLACEMENT_DIRECT),
    outputs=(THERMAL_CONDUCTIVITY_WIGNER_POPULATIONS,),
    schemes={"transport_model": "wigner_populations"},
    formula=_KAPPA_WIGNER_POP_FORMULA,
    description=(
        "Populations (particle-like) component of the Wigner κ. Uses the "
        "LBTE F (gauge-invariant); numerically close to κ_LBTE."
    ),
)


compute_kappa_wigner_coherences = Operator(
    name="compute_kappa[transport_model=wigner_coherences]",
    inputs=(HEAT_CAPACITY, FREQUENCY_STATE, GROUP_VELOCITY, TOTAL_LINEWIDTH),
    outputs=(THERMAL_CONDUCTIVITY_WIGNER_COHERENCES,),
    schemes={"transport_model": "wigner_coherences"},
    formula=_KAPPA_WIGNER_COH_FORMULA,
    description=(
        "Coherences (wave-like) component of the Wigner κ. Lorentzian-"
        "weighted band-overlap at fixed q; dominant when mode spacings "
        "approach Γ. The mode-pair specific-heat weighting is the "
        "frequency-weighted Simoncelli form (ω+ω')/2·(c/ω + c'/ω') "
        "transcribed from the vendored phono3py Wigner (SMM19) solver "
        "phono3py/phono3py/conductivity/ms_smm19/kappa_solvers.py:122-126 "
        "(prefactor 0.25·(ℏω_s+ℏω_s')·(C_s/ℏω_s + C_s'/ℏω_s')), "
        "cross-checked against kaldo's off-diagonal C_{ss'}/(4 ω_s ω_s') "
        "QHGK kernel (kaldo/kaldo/conductivity.py:44-45, "
        "observables/harmonic_with_q_temp.py:77-81). This is the "
        "Simoncelli, Marzari, Mauri, Nat. Phys. 15, 809 (2019) coherence "
        "conductivity κ_C."
    ),
)


combine_kappa_wigner = Operator(
    name="combine_kappa_wigner",
    inputs=(THERMAL_CONDUCTIVITY_WIGNER_POPULATIONS,
            THERMAL_CONDUCTIVITY_WIGNER_COHERENCES),
    outputs=(THERMAL_CONDUCTIVITY_WIGNER,),
    formula=_KAPPA_WIGNER_TOTAL_FORMULA,
    # Closed-form κ_W = κ_pop + κ_coh; heuristic flunks on shared (α, β).
    is_executable_in_sympy_override=True,
    description=(
        "Sum of populations + coherences channels into the unified "
        "Wigner κ."
    ),
)


# QHGK κ. Green-Kubo time integral with Lorentzian-broadened modes.
# κ_QHGK = (1/(V N_q)) Σ_qνν' c_qν v^α_qν,qν' v^β_qν',qν · Lorentzian(ω-ω', Γ).
_KAPPA_QHGK_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^{QHGK}")[_alpha, _beta],
    sp.Sum(
        _c[_q, _nu] * _v_alpha_qν * _v_beta_qνp
        * (_GAMMA_anh[_q, _nu] + _GAMMA_anh[_q, _nu_p])
        / ((_omega[_q, _nu] - _omega[_q, _nu_p]) ** 2
           + (_GAMMA_anh[_q, _nu] + _GAMMA_anh[_q, _nu_p]) ** 2),
        (_q, 1, _N_q), (_nu, 1, _N_modes), (_nu_p, 1, _N_modes),
    ) / (_V_cell * _N_q),
)


compute_kappa_qhgk = Operator(
    name="compute_kappa[transport_model=qhgk]",
    inputs=(HEAT_CAPACITY, FREQUENCY_STATE, GROUP_VELOCITY, TOTAL_LINEWIDTH, TEMPERATURE_STATE),
    outputs=(THERMAL_CONDUCTIVITY_QHGK,),
    schemes={"transport_model": "qhgk"},
    formula=_KAPPA_QHGK_FORMULA,
    description=(
        "Quasi-harmonic Green-Kubo κ: time-integrated heat-flux "
        "autocorrelation with Lorentzian mode broadening. Bypasses the "
        "BTE; uses Γ directly as the broadening width rather than as "
        "the inverse of a relaxation time. Used primarily for amorphous "
        "and complex-crystal systems."
    ),
)


# Coherent phonon transport (Landauer). PhononTransmission is a source-tier
# observable a coherent-transport code emits directly from its lead/junction
# S-matrix; like the other source nodes (Potential, Temperature,
# ForceConstants) it is produced by a nullary provide_ edge. The Landauer
# conductance then integrates it against the Bose-Einstein energy window.
_T_trans = sp.IndexedBase(r"\mathcal{T}")
_T_trans_provided = sp.Symbol(r"\mathcal{T}_{provided}")

provide_transmission = Operator(
    name="provide_transmission",
    inputs=(),
    outputs=(PHONON_TRANSMISSION,),
    formula=sp.Eq(_T_trans[_omega], _T_trans_provided),
    description=(
        "Source: the per-frequency phonon transmission T(omega) of a lead/junction "
        "system, emitted directly by a coherent-transport code from its "
        "mode-matching S-matrix. The coherent-transport analogue of the "
        "provided Linewidth / force constants the BTE chain reads."
    ),
)


# Landauer conductance. Coherent (ballistic) heat conductance from the phonon
# transmission integrated against the Bose-Einstein energy window:
#   G(T) = (1/(2π)) ∫ ℏΩ T(Ω) (dn/dT) dΩ,   n = n_BE(ℏΩ/(k_B T)).
# The integrand carries ℏΩ (energy) × T(Ω) (dimensionless) × ∂n/∂T (1/temperature)
# = energy/temperature, and the dΩ integration adds a frequency (1/time), landing
# on THERMAL_CONDUCTANCE (W/K), so the dimensional gate PROVES it. The transmission
# rides in via the PhononTransmission input as the indexed T(Ω).
_G_landauer = sp.Symbol(r"\mathcal{G}")
_Omega = sp.Symbol(r"\omega", positive=True)

_CONDUCTANCE_LANDAUER_FORMULA = sp.Eq(
    _G_landauer,
    sp.Integral(
        _hbar * _Omega * _T_trans[_Omega]
        * sp.Derivative(_n_BE(_hbar * _Omega / (_kB * _T)), _T),
        (_Omega, 0, sp.oo),
    ) / (2 * sp.pi),
)


compute_conductance_landauer = Operator(
    name="compute_conductance[transport_model=landauer]",
    inputs=(PHONON_TRANSMISSION, FREQUENCY_STATE, TEMPERATURE_STATE),
    outputs=(THERMAL_CONDUCTANCE_LANDAUER,),
    schemes={"transport_model": "landauer"},
    formula=_CONDUCTANCE_LANDAUER_FORMULA,
    description=(
        "Landauer thermal conductance G(T) = (1/(2π)) ∫ ℏΩ T(Ω) (dn/dT) dΩ: the "
        "ballistic (coherent) heat conductance of a lead/junction system from its "
        "phonon transmission T(Ω), integrated against the derivative of the "
        "Bose-Einstein occupation n. The coherent-transport terminal observable, "
        "the Landauer sibling of the BTE / Wigner / QHGK / MD κ routes. Frequency "
        "(Ω) enters both as the transmission's spectral argument and as the "
        "integration variable. The temperature dependence lives in ∂n/∂T. The "
        "transmission T(Ω) is dimensionless. G is in W/K."
    ),
)


# Cumulative κ distributions: thresholded sums over the per-mode κ
# integrand. wrt=omega bins by phonon frequency; wrt=mfp bins by mean
# free path magnitude.
_omega_c = sp.Symbol(r"\omega_c", positive=True)
_lambda_c = sp.Symbol(r"\Lambda_c", positive=True)
_heaviside = sp.Function(r"\theta")
_F_mag = sp.sqrt(sp.Sum(_F[_alpha, _q, _nu] ** 2, (_alpha, 1, 3)))

_CUMULATIVE_KAPPA_OMEGA_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^{cum}_\omega")[_alpha, _beta, _omega_c],
    sp.Sum(
        _c[_q, _nu] * _v[_alpha, _q, _nu] * _F[_beta, _q, _nu]
        * _heaviside(_omega_c - _omega[_q, _nu]),
        (_q, 1, _N_q), (_nu, 1, _N_modes),
    ) / (_V_cell * _N_q),
)

_CUMULATIVE_KAPPA_MFP_FORMULA = sp.Eq(
    sp.IndexedBase(r"\kappa^{cum}_\Lambda")[_alpha, _beta, _lambda_c],
    sp.Sum(
        _c[_q, _nu] * _v[_alpha, _q, _nu] * _F[_beta, _q, _nu]
        * _heaviside(_lambda_c - _F_mag),
        (_q, 1, _N_q), (_nu, 1, _N_modes),
    ) / (_V_cell * _N_q),
)


contract_cumulative_kappa_omega = Operator(
    name="contract_cumulative_kappa[wrt=omega]",
    inputs=(HEAT_CAPACITY, FREQUENCY_STATE, GROUP_VELOCITY, MEAN_FREE_DISPLACEMENT_DIRECT),
    outputs=(CUMULATIVE_KAPPA_OMEGA,),
    schemes={"binning": "linear"},
    formula=_CUMULATIVE_KAPPA_OMEGA_FORMULA,
    description=(
        "Cumulative kappa versus the frequency threshold omega_c: the partial "
        "sum of the modal terms c v F over the modes with omega <= omega_c, "
        "reaching kappa_LBTE at the highest frequency. It is a distribution "
        "(nondecreasing in omega_c) when every modal term is nonnegative, as for "
        "the diagonal components with the relaxation-time F = v/(2 Gamma); with "
        "the linearized-BTE F "
        "the modal terms are signed and the partial sum need not be monotone "
        "(OMAIPhyslibKappaContraction exhibits a three-mode counterexample). "
        "The binning convention captures how the frequency axis is "
        "discretized (linear / log)."
    ),
)


contract_cumulative_kappa_mfp = Operator(
    name="contract_cumulative_kappa[wrt=mfp]",
    inputs=(HEAT_CAPACITY, GROUP_VELOCITY, MEAN_FREE_DISPLACEMENT_DIRECT),
    outputs=(CUMULATIVE_KAPPA_MFP,),
    schemes={"binning": "log"},
    formula=_CUMULATIVE_KAPPA_MFP_FORMULA,
    description=(
        "Cumulative kappa versus the mean-free-path threshold Lambda_c: the "
        "partial sum of the modal terms c v F over the modes with |F| <= "
        "Lambda_c. The Lambda at which kappa_cum = kappa/2 is a characteristic "
        "transport length when every modal term is nonnegative, as for the "
        "diagonal components with the relaxation-time F; with the linearized-BTE "
        "F the terms are signed "
        "and the partial sum need not be monotone, so that median need not be "
        "unique. Conventionally on a log-Lambda axis since mode mean free paths "
        "span many orders of magnitude."
    ),
)


# C_V_vol(T) = (1/V_cell N_q) Σ_qν c_qν(T)
_C_V_vol = sp.Symbol(r"C_V^{vol}")
_C_V_mol = sp.Symbol(r"C_V^{mol}")
# _N_A already defined above with the harmonic-thermo molar formulas.

_CV_VOL_FORMULA = sp.Eq(
    _C_V_vol,
    sp.Sum(_c[_q, _nu], (_q, 1, _N_q), (_nu, 1, _N_modes)) / (_V_cell * _N_q),
)

# C_V_mol(T) = (N_A / N_q) Σ_qν c_qν(T)  (per mole of primitive cells)
_CV_MOL_FORMULA = sp.Eq(
    _C_V_mol,
    _N_A * sp.Sum(_c[_q, _nu], (_q, 1, _N_q), (_nu, 1, _N_modes)) / _N_q,
)


contract_volumetric_heat_capacity = Operator(
    name="contract_volumetric_heat_capacity",
    inputs=(HEAT_CAPACITY,),
    outputs=(VOLUMETRIC_HEAT_CAPACITY,),
    parameters=(Parameter("V_{cell}", VOLUME),),
    formula=_CV_VOL_FORMULA,
    description=(
        "BZ-and-mode sum of the per-mode heat capacity, divided by cell "
        "volume. Gauge-invariant (no Linewidth or eigenvector input). "
        "ShengBTE emits this directly; kaldo/phono3py reach it by "
        "contracting their per-mode arrays."
    ),
)


contract_molar_heat_capacity = Operator(
    name="contract_molar_heat_capacity",
    inputs=(HEAT_CAPACITY,),
    outputs=(MOLAR_HEAT_CAPACITY,),
    formula=_CV_MOL_FORMULA,
    description=(
        "BZ-and-mode sum of the per-mode heat capacity, multiplied by "
        "Avogadro's number and divided by N_q (so the result is C_V per "
        "mole of primitive unit cells). Phonopy emits this in its "
        "harmonic thermal_properties output (J/K/mol)."
    ),
)


contract_molar_free_energy = Operator(
    name="contract_molar_free_energy",
    inputs=(HELMHOLTZ_FREE_ENERGY,),
    outputs=(MOLAR_HELMHOLTZ_FREE_ENERGY,),
    formula=_MOLAR_FREE_ENERGY_FORMULA,
    description=(
        "BZ-and-mode sum of the per-mode Helmholtz free energy, N_A/N_q. "
        "Phonopy emits this as thermal_properties['free_energy'] in kJ/mol."
    ),
)


contract_molar_entropy = Operator(
    name="contract_molar_entropy",
    inputs=(ENTROPY,),
    outputs=(MOLAR_ENTROPY,),
    formula=_MOLAR_ENTROPY_FORMULA,
    description=(
        "BZ-and-mode sum of the per-mode entropy, N_A/N_q. Phonopy emits "
        "this as thermal_properties['entropy'] in J/(K·mol)."
    ),
)


contract_molar_internal_energy = Operator(
    name="contract_molar_internal_energy",
    inputs=(INTERNAL_ENERGY,),
    outputs=(MOLAR_INTERNAL_ENERGY,),
    formula=_MOLAR_INTERNAL_ENERGY_FORMULA,
    description=(
        "BZ-and-mode sum of the per-mode internal energy, N_A/N_q. "
        "Phonopy emits this as thermal_properties['internal_energy'] in "
        "kJ/mol."
    ),
)


# ---------------------------------------------------------------------------
# Additional derived observables: density of states, Grüneisen, phase space.
# ---------------------------------------------------------------------------


_omega_bin = sp.Symbol(r"\omega")
_g_DOS = sp.Symbol("g")
_gammaG = sp.IndexedBase(r"\gamma_G")
_P3_state = sp.IndexedBase(r"P_3")

# g(ω) = (1/N_q) Σ_qν δ(ω − ω_qν)
_DOS_FORMULA = sp.Eq(
    _g_DOS,
    sp.Sum(
        _delta(_omega_bin - _omega[_q, _nu]),
        (_q, 1, _N_q),
        (_nu, 1, _N_modes),
    ) / _N_q,
)

# Maradudin-Fein mode Gruneisen parameter: the third-order force constants
# contracted with the mode eigenvector on the first two (mass-weighted)
# coordinates, the Bloch phase of the second cell and the Cartesian position
# of the third atom. i, j, k run over the 3N (atom, Cartesian) coordinates of
# the cell, R and R' over the lattice vectors of the second and third atoms;
# m_i is the mass of the atom carrying coordinate i and r_k(R') the position
# component of the atom carrying coordinate k in cell R'.
_GRUNEISEN_FORMULA = sp.Eq(
    _gammaG[_q, _nu],
    -sp.Sum(
        _Phi3[_i, _j, _k, _R, _Rp]
        * sp.conjugate(_e[_i, _q, _nu]) * _e[_j, _q, _nu]
        * sp.exp(sp.I * _q * _R) * _r_pos[_k, _Rp]
        / sp.sqrt(_m_atom[_i] * _m_atom[_j]),
        (_i, 1, _N_modes), (_j, 1, _N_modes), (_k, 1, _N_modes),
        (_R, -sp.oo, sp.oo), (_Rp, -sp.oo, sp.oo),
    ) / (6 * _omega[_q, _nu] ** 2),
)

# P3_qν = (1/N) Σ_{q'ν'ν''} [δ(ω − ω' − ω'') + 2 δ(ω + ω' − ω'')]
_P3_FORMULA = sp.Eq(
    _P3_state[_q, _nu],
    sp.Sum(
        _delta(_omega[_q, _nu] - _omega[_qp, _nu_p] - _omega[_q - _qp, _nu_pp])
        + 2 * _delta(_omega[_q, _nu] + _omega[_qp, _nu_p] - _omega[_q - _qp, _nu_pp]),
        (_qp, 1, _N_q),
        (_nu_p, 1, _N_modes),
        (_nu_pp, 1, _N_modes),
    ) / _N_q,
)


compute_dos = Operator(
    name="compute_dos",
    inputs=(FREQUENCY_STATE,),
    outputs=(PHONON_DOS,),
    schemes={"dos_broadening": "gaussian"},
    formula=_DOS_FORMULA,
    description=(
        "Histogram / smeared sum of phonon frequencies into a 1-D density "
        "of states. The δ is usually replaced by a Gaussian or tetrahedron "
        "weight at finite q-mesh; dos_broadening records the choice. "
        "Independent of eigenvectors → gauge-invariant."
    ),
)


compute_gruneisen = Operator(
    name="compute_gruneisen",
    inputs=(FORCE_CONSTANTS_2, FORCE_CONSTANTS_3, FREQUENCY_STATE, EIGENVECTORS),
    outputs=(GRUNEISEN,),
    schemes={"gruneisen_method": "maradudin_fein"},
    formula=_GRUNEISEN_FORMULA,
    description=(
        "Mode Gruneisen parameter from the third-order force constants and the "
        "harmonic eigensystem in the Maradudin-Fein form: gamma_qnu = "
        "-(1/(6 omega_qnu^2)) sum_{ijk} sum_{R R'} Phi3_{ijk}(R, R') e*_{i,qnu} "
        "e_{j,qnu} exp(i q.R) r_k(R') / sqrt(m_i m_j), with i, j, k the (atom, "
        "Cartesian) coordinates of the primitive cell, e the eigenvector of "
        "mode (q, nu), m_i the mass of the atom carrying coordinate i and "
        "r_k(R') the Cartesian position of the atom carrying coordinate k in "
        "cell R', both read from the cell the force constants are defined on. The "
        "alternative is finite differences: rerun the harmonic problem at "
        "slightly deformed cells and difference omega(V). Both converge but "
        "with different noise and convergence at small q mesh, so "
        "gruneisen_method records which one a code emits. Per-mode gamma is "
        "invariant under the eigenvector phase because e enters as e* e. "
        "SUPERSEDES the schematic form -sum_{ij} Phi3_{ijk}(R, R')/(6 "
        "omega_qnu^2), which contracted Phi3 over two indices with no "
        "eigenvectors, masses, phases or positions and left k, R and R' free."
    ),
)


compute_phase_space_3phonon = Operator(
    name="compute_phase_space_3phonon",
    inputs=(FREQUENCY_STATE,),
    outputs=(PHASE_SPACE_3PH,),
    schemes={"delta_broadening": "gaussian"},
    formula=_P3_FORMULA,
    description=(
        "Three-phonon kinematic phase space: counts the (q',ν',ν'') channels "
        "satisfying energy + crystal-momentum conservation for the given "
        "(q, ν). |V₃|² is not included: this is purely a measure of "
        "scattering availability. delta_broadening records how the energy δ "
        "is realised at finite q-mesh (Gaussian, Lorentzian, tetrahedron)."
    ),
)


# ---------------------------------------------------------------------------
# MD primitives (phase 2 P2)
# ---------------------------------------------------------------------------

_t_idx = sp.Symbol("t", integer=True)
_tau = sp.Symbol(r"\tau", positive=True)
_dt = sp.Symbol(r"\Delta t", positive=True)
_n_lag = sp.Symbol(r"n_{lag}", positive=True, integer=True)
_n_atoms_md = sp.Symbol(r"N_{atoms}", positive=True, integer=True)
# IndexedBases for the MD primitives. Index signatures match the
# corresponding output State's first field declaration: Trajectory r/v
# carry (i, α, t); HeatCurrent J carries (α, t); HeatCurrentACF Jcorr
# carries (α, β, τ); VAF Cv and MSD M carry (τ,); PhononDOS g carries
# (ω,). These are schematic *forms*: production loops iterate time and
# correlate over origins, and the formulas are not sympy-executable:
# `is_executable_in_sympy_default` returns False for stateful / time-
# integrated recurrences, and the executor raises ExternalSolveRequired
# pointing at the LAMMPS or GPUMD adapter.
_r_traj = sp.IndexedBase("r")
_v_traj = sp.IndexedBase("v")
_F_md = sp.IndexedBase("F^{md}")
_E_per_atom = sp.IndexedBase("E")
_W_virial = sp.IndexedBase("W")
_J_heat = sp.IndexedBase("J")
_Jcorr = sp.IndexedBase("Jcorr")
_Cv_corr = sp.IndexedBase("Cv")
_MSD_sym = sp.IndexedBase("M")
_g_DOS_md = sp.IndexedBase("g")
_omega_bin_md = sp.Symbol(r"\omega")

# run_md: one Velocity-Verlet step (schematic: the production loop iterates
# n_steps times after equilibration; thermostat applied as auxiliary).
_RUN_MD_FORMULA = sp.Eq(
    _r_traj[_i, _alpha, _t_idx + 1],
    _r_traj[_i, _alpha, _t_idx]
    + _v_traj[_i, _alpha, _t_idx] * _dt
    + _F_md[_i, _alpha, _t_idx] * _dt**2 / 2,
)

# compute_heat_current: convective term plus the per-atom virial term,
# J_α(t) = Σ_i E_i(t) v_{iα}(t) + Σ_i Σ_β W_{iαβ}(t) v_{iβ}(t),
# the extensive current in energy times velocity (W m), with no 1/V, as LAMMPS
# compute heat/flux writes it. J over the volume of the atoms it sums is the
# heat flux. W_{iαβ} is the per-atom virial: (1/2) Σ_{j≠i} r_{ij,α} F_{ij,β} for a pair
# potential, the Fan et al. (2015) form for many-body potentials. The per-atom
# virial is declared, not expanded, so the formula is origin independent and
# well defined under periodic boundaries, and it keeps the (α, t) signature
# the validator checks against the output field.
_HEAT_CURRENT_FORMULA = sp.Eq(
    _J_heat[_alpha, _t_idx],
    (
        sp.Sum(
            _E_per_atom[_i, _t_idx] * _v_traj[_i, _alpha, _t_idx],
            (_i, 1, _n_atoms_md),
        )
        + sp.Sum(
            _W_virial[_i, _alpha, _beta, _t_idx] * _v_traj[_i, _beta, _t_idx],
            (_i, 1, _n_atoms_md),
            (_beta, 1, 3),
        )
    ),
)

# autocorrelate_heat_current: Jcorr_αβ(τ) = (1/n_lag) Σ_t J_α(t) J_β(t+τ).
_AUTOCORRELATE_HEAT_CURRENT_FORMULA = sp.Eq(
    _Jcorr[_alpha, _beta, _tau],
    sp.Sum(
        _J_heat[_alpha, _t_idx] * _J_heat[_beta, _t_idx + _tau],
        (_t_idx, 1, _n_lag),
    ) / _n_lag,
)

# compute_velocity_autocorrelation: Cv(τ) = (1/(N·n_lag)) Σ_i Σ_α Σ_t v_{iα}(t)·v_{iα}(t+τ).
_COMPUTE_VELOCITY_AUTOCORRELATION_FORMULA = sp.Eq(
    _Cv_corr[_tau],
    sp.Sum(
        sp.Sum(
            sp.Sum(
                _v_traj[_i, _alpha, _t_idx] * _v_traj[_i, _alpha, _t_idx + _tau],
                (_alpha, 1, 3),
            ),
            (_i, 1, _n_atoms_md),
        ),
        (_t_idx, 1, _n_lag),
    ) / (_n_atoms_md * _n_lag),
)

# compute_msd: M(τ) = (1/(N·n_lag)) Σ_i Σ_α Σ_t |r_{iα}(t+τ) − r_{iα}(t)|².
_COMPUTE_MSD_FORMULA = sp.Eq(
    _MSD_sym[_tau],
    sp.Sum(
        sp.Sum(
            sp.Sum(
                (_r_traj[_i, _alpha, _t_idx + _tau] - _r_traj[_i, _alpha, _t_idx]) ** 2,
                (_alpha, 1, 3),
            ),
            (_i, 1, _n_atoms_md),
        ),
        (_t_idx, 1, _n_lag),
    ) / (_n_atoms_md * _n_lag),
)

# fourier_to_dos: g(ω) = (6 / (π Cv(0))) ∫₀^∞ Cv(τ) cos(ωτ) dτ, the vibrational
# density of states per atom, normalized to the three degrees of freedom of
# one atom on ω > 0 (Wiener-Khinchin).
_FOURIER_TO_DOS_FORMULA = sp.Eq(
    _g_DOS_md[_omega_bin_md],
    6 * sp.Integral(
        _Cv_corr[_tau] * sp.cos(_omega_bin_md * _tau),
        (_tau, 0, sp.oo),
    ) / (sp.pi * _Cv_corr[0]),
)


run_md = Operator(
    name="run_md",
    inputs=(POTENTIAL, TEMPERATURE_STATE),
    outputs=(TRAJECTORY,),
    parameters=(
        Parameter("time_step", FREQUENCY),  # 1/τ-style scale; concrete unit declared by adapter
        Parameter("n_steps", FREQUENCY),    # placeholder dim; truly a count
    ),
    schemes={
        "ensemble": "NVE",
        "thermostat": "none",
        "integrator": "velocity_verlet",
    },
    formula=_RUN_MD_FORMULA,
    description=(
        "Integrate the classical equations of motion under the chosen "
        "ensemble + thermostat. The formula spells out one Velocity-Verlet "
        "step; the production loop iterates n_steps times after "
        "n_equilibration_steps of equilibration. ensemble ∈ {NVE, NVT, NPT, "
        "NEMD} controls boundary / driving-force conditions; thermostat ∈ "
        "{berendsen, langevin, nose_hoover, csvr, none} controls how T is "
        "imposed; integrator ∈ {velocity_verlet, leapfrog, …} is the "
        "time-stepping scheme."
    ),
)

compute_heat_current = Operator(
    name="compute_heat_current",
    inputs=(TRAJECTORY,),
    outputs=(HEAT_CURRENT,),
    schemes={"definition": "irving_kirkwood"},
    formula=_HEAT_CURRENT_FORMULA,
    description=(
        "Per-timestep extensive heat current J_alpha(t) from the MD trajectory: "
        "the convective term sum_i E_i v_{i,alpha} plus the virial term sum_i "
        "sum_beta W_{i,alpha beta} v_{i,beta}, in energy times velocity (W m) "
        "and not divided by any volume. LAMMPS compute heat/flux writes this "
        "current (it leaves out the volume normalization). GPUMD's compute_hac "
        "and compute_hnemd use its extensive potential (virial) part, without "
        "the convective term (Fan et al., Phys. Rev. B 99, 064308, 2019). J "
        "over the volume of the atoms it sums is the heat flux in W/m^2. E_i is "
        "the per-atom energy and W_{i,alpha beta} the per-atom virial: (1/2) "
        "sum_{j != i} r_{ij,alpha} F_{ij,beta} for a pair potential (r_ij = "
        "r_i - r_j under the minimum image, F_ij the force on i from j) and "
        "the Fan et al. form (Phys. Rev. B 92, 094301, 2015) for many-body "
        "potentials, which GPUMD evaluates in its force kernels (compute_hac "
        "correlates it). LAMMPS compute heat/flux gives the pair form with "
        "compute stress/atom and needs compute centroid/stress/atom for "
        "many-body potentials. Written with the per-atom virial the current is "
        "independent "
        "of the origin and well defined under periodic boundaries. "
        "Alternatives ('hardy', 'virial') differ in how E_i and W_i are "
        "decomposed for many-body potentials, and the scheme `definition` records "
        "the choice. SUPERSEDES the condensed form (1/2) sum_i r_{i,alpha} "
        "F_{i,alpha} v_{i,alpha}, which multiplied each atom's total force by "
        "its own absolute position (origin dependent, ill defined under "
        "periodic images, off-diagonal stress dropped). Stays a HiddenSpace "
        "per-element (MD noise). The gauge-invariant content is the time "
        "correlation."
    ),
)

autocorrelate_heat_current = Operator(
    name="autocorrelate_heat_current",
    inputs=(HEAT_CURRENT,),
    outputs=(HEAT_CURRENT_ACF,),
    formula=_AUTOCORRELATE_HEAT_CURRENT_FORMULA,
    description=(
        "Time-correlation tensor <J_alpha(0) J_beta(tau)> from a stationary "
        "segment of the heat-current trajectory, the Green-Kubo kappa "
        "integrand. The direct O(n_lag n_origins) double sum over origins is "
        "the linear correlation; an O(n log n) FFT via the Wiener-Khinchin "
        "theorem reproduces it when the record is zero-padded to twice its "
        "length, while an unpadded FFT gives the circular correlation of one "
        "period, which differs by the wrap-around terms at every nonzero lag. Both "
        "routes feed the same Green-Kubo integrand."
    ),
)

compute_velocity_autocorrelation = Operator(
    name="compute_velocity_autocorrelation",
    inputs=(TRAJECTORY,),
    outputs=(VELOCITY_AUTOCORRELATION,),
    formula=_COMPUTE_VELOCITY_AUTOCORRELATION_FORMULA,
    description=(
        "Velocity autocorrelation function ⟨v(0)·v(τ)⟩ averaged over atoms "
        "and time origins, summed over the three Cartesian components, per "
        "atom. The cosine transform of Cv(tau) yields the vibrational density "
        "of states; see the `fourier_to_dos` edge."
    ),
)

compute_msd = Operator(
    name="compute_msd",
    inputs=(TRAJECTORY,),
    outputs=(MEAN_SQUARED_DISPLACEMENT,),
    schemes={"unwrap_pbc": "true"},
    formula=_COMPUTE_MSD_FORMULA,
    description=(
        "Mean-squared displacement ⟨|r(t+τ) − r(t)|²⟩ averaged over atoms "
        "and origins. `unwrap_pbc` MUST be true for the M(τ) = 2·d·D·τ "
        "diffusion limit to be meaningful; with PBC-wrapped Δr, M(τ) "
        "saturates at L²/3 instead of growing linearly. Codes that emit a "
        "pre-unwrapped trajectory inherit the convention from the upstream "
        "MD run."
    ),
)

fourier_to_dos = Operator(
    name="fourier_to_dos",
    inputs=(VELOCITY_AUTOCORRELATION,),
    outputs=(PHONON_DOS,),
    schemes={"dos_broadening": "gaussian"},
    formula=_FOURIER_TO_DOS_FORMULA,
    description=(
        "Classical-MD route to the vibrational density of states via the "
        "Wiener-Khinchin theorem: g(omega) = (6/(pi Cv(0))) int_0^inf Cv(tau) "
        "cos(omega tau) dtau, with Cv the per-atom velocity autocorrelation "
        "summed over the three Cartesian components, so that g integrates to "
        "3 per atom on omega > 0 (Cv(0) = 3 k_B T/m in classical equipartition "
        "for one mass; uniform mode weights need one atomic mass or a "
        "mass-weighted Cv). Pattern-C "
        "alternative producer of PhononDOS alongside the harmonic-tier "
        "compute_dos edge, which is normalized per primitive cell (3 N "
        "states); which normalization an instance carries is a condition, as "
        "for ReactionEnergy. The MD route includes anharmonic lifetime "
        "broadening while compute_dos is the harmonic delta sum. SUPERSEDES "
        "the (1/pi) int Cv cos form, which had units of velocity squared times "
        "time and integrated to Cv(0)/2 over omega > 0, not to a count of states."
    ),
)


# ---------------------------------------------------------------------------
# MD-based κ paths (phase 2 P3). Three contraction edges, each producing a
# Pattern-A `transport_model` variant of ThermalConductivity.
# ---------------------------------------------------------------------------

_kappa_md = sp.IndexedBase(r"\kappa^{MD}")
_F_drive = sp.IndexedBase("F_e")
_tau_max = sp.Symbol(r"\tau_{max}", positive=True)
_grad_T = sp.IndexedBase(r"\nabla T")

# Classical Green-Kubo: κ_αβ = 1/(V k_B T²) ∫₀^{τ_max} ⟨J_α(0) J_β(τ)⟩ dτ,
# with J the extensive current of compute_heat_current.
# The lower limit is 0 by convention; in practice users introduce a
# `tau_min` to skip the first few uncorrelated steps where Jcorr is noisy.
_CONTRACT_KAPPA_GREEN_KUBO_FORMULA = sp.Eq(
    _kappa_md[_alpha, _beta],
    sp.Integral(_Jcorr[_alpha, _beta, _tau], (_tau, 0, _tau_max))
    / (_V_cell * _kB * _T**2),
)

# Direct NEMD (or Müller-Plathe): κ = −⟨J_α⟩ / (V_region ∂T/∂x_β). The
# negative sign follows Fourier's law sign convention. ⟨J⟩ is the time-averaged
# extensive HeatCurrent summed over the atoms of the region between source and
# sink, V_region that region's volume (not the cell volume: in a periodic box
# the two halves carry opposite flux and the whole-cell current averages to
# zero), and ∇T is read off the binned-temperature profile slope.
_V_region = sp.Symbol("V_{region}", positive=True)
_CONTRACT_KAPPA_NEMD_FORMULA = sp.Eq(
    _kappa_md[_alpha, _beta],
    -_J_heat[_alpha, _t_idx] / (_V_region * _grad_T[_beta]),
)

# HNEMD: κ_αβ = ⟨J_α⟩ / (T · V · F_e^β), in the linear-response limit, with J
# the extensive current of compute_heat_current. F_e (1/length) is the imposed
# driving force applied homogeneously to every atom.
_CONTRACT_KAPPA_HNEMD_FORMULA = sp.Eq(
    _kappa_md[_alpha, _beta],
    _J_heat[_alpha, _t_idx] / (_T * _V_cell * _F_drive[_beta]),
)

contract_kappa_green_kubo = Operator(
    name="contract_kappa[transport_model=green_kubo]",
    inputs=(HEAT_CURRENT_ACF, TEMPERATURE_STATE),
    outputs=(THERMAL_CONDUCTIVITY_GREEN_KUBO,),
    parameters=(
        Parameter("tau_max", FREQUENCY),
        Parameter("tau_min", FREQUENCY),
    ),
    schemes={"transport_model": "green_kubo"},
    formula=_CONTRACT_KAPPA_GREEN_KUBO_FORMULA,
    description=(
        "Classical Green-Kubo κ from the heat-current ACF: κ_αβ = "
        "1/(V k_B T²) ∫₀^{τ_max} ⟨J_α(0) J_β(τ)⟩ dτ, with J the extensive "
        "current of compute_heat_current (W m). The integration tail "
        "dominates the noise, so production runs use multiple ensemble "
        "repeats and a τ_max well past the ACF zero-crossing. `tau_min` "
        "is the lower bound (often 0). Set it to a few steps to skip the "
        "uncorrelated-noise spike at very short lag."
    ),
)

contract_kappa_nemd = Operator(
    name="contract_kappa[transport_model=nemd]",
    inputs=(HEAT_CURRENT, TEMPERATURE_STATE),
    outputs=(THERMAL_CONDUCTIVITY_NEMD,),
    parameters=(
        # K/m, and the flux in W/m^2: rate/(2S) for Müller-Plathe, Q/S for heat_lan.
        Parameter("imposed_gradient", TEMPERATURE / LENGTH),
        Parameter("imposed_flux", ENERGY / (TIME * LENGTH**2)),
    ),
    schemes={"nemd_method": "muller_plathe"},
    formula=_CONTRACT_KAPPA_NEMD_FORMULA,
    description=(
        "Direct NEMD κ = −⟨J_α⟩/(V_region ∂T/∂x_β) from the steady-state "
        "current and dT/dz. J is the extensive current of "
        "compute_heat_current summed over the atoms of the region between "
        "source and sink, and V_region is that region's volume, so "
        "⟨J⟩/V_region is the heat flux. The cell volume does not serve: in "
        "a periodic box the two halves carry opposite flux, so the "
        "whole-cell current averages to zero. The current LAMMPS compute "
        "heat/flux writes for the region's group is divided by that group's "
        "volume. Reservoir routes take the flux from the exchanged energy "
        "rate. For a periodic Müller-Plathe box (fix thermal/conductivity) "
        "it is the rate over twice the cross-section, because the heat "
        "flows out of the hot slab in both directions. For GPUMD heat_lan "
        "it is the rate over the cross-section, with the gradient "
        "ΔT/L between the thermostats. Three method variants: "
        "`direct_two_reservoir` imposes T_hot/T_cold and measures J, "
        "`muller_plathe` imposes the swap-rate flux and measures dT/dz, "
        "and `ehex` is an energy-conserving alternative to Müller-Plathe. "
        "Finite-size scaling (κ vs 1/L_z) is required to extract bulk κ "
        "and is left to user post-processing. `imposed_gradient` "
        "and `imposed_flux` are alternatives: direct uses the former, "
        "Müller-Plathe the latter."
    ),
)

contract_kappa_hnemd = Operator(
    name="contract_kappa[transport_model=hnemd]",
    inputs=(HEAT_CURRENT, TEMPERATURE_STATE),
    outputs=(THERMAL_CONDUCTIVITY_HNEMD,),
    parameters=(
        Parameter("driving_force_magnitude", LENGTH**-1),
        Parameter("driving_direction", DIMENSIONLESS),
    ),
    schemes={"transport_model": "hnemd"},
    formula=_CONTRACT_KAPPA_HNEMD_FORMULA,
    description=(
        "Homogeneous-NEMD κ: a uniform F_e applied to every atom biases "
        "the heat current. In the linear-response limit, "
        "κ_αβ = ⟨J_α⟩/(T · V · F_e^β). J is the extensive current of "
        "compute_heat_current (W m), the form of Fan et al., Phys. Rev. B 99, "
        "064308 (2019), and F_e is in 1/length. GPUMD implements it as "
        "compute_hnemd, which keeps only the potential (virial) part of J. "
        "The method avoids the boundary thermostats that introduce "
        "finite-size and reservoir artefacts in direct NEMD. "
        "`driving_force_magnitude` sets |F_e|, and `driving_direction` "
        "picks the Cartesian axis the heat current is read along."
    ),
)


# ---------------------------------------------------------------------------
# Amorphous / localization diagnostics (kaldo delta scan, records 208-211).
# ---------------------------------------------------------------------------

# ParticipationRatio: the Bell/Dean 1/N inverse participation ratio.
#   PR_qν = 1 / (N sum_i a_i²),   a_i = sum_cart |e_i,qν|²
# The main formula is written over the per-atom (cartesian-summed) squared
# amplitude a_i, a DIMENSIONLESS IndexedBase (eigenvectors are dimensionless,
# so a_i is too). This makes the dimensional gate PROVE the ratio dimensionless
# (N dimensionless, sum of dimensionless dimensionless, reciprocal dimensionless,
# LHS p dimensionless) rather than SKIP on the globally-unregistered eigenvector
# symbol e. The auxiliary formula records that a_i is the cartesian-summed
# squared eigenvector amplitude (uses e; auxiliary formulas are not gated).
_p_PR = sp.IndexedBase("p")
_a_amp = sp.IndexedBase("a")

_PARTICIPATION_RATIO_FORMULA = sp.Eq(
    _p_PR[_q, _nu],
    1 / (_N_atoms * sp.Sum(_a_amp[_i, _q, _nu] ** 2, (_i, 1, _N_atoms))),
)

# a_i,qν = sum_α |e_{i,α,qν}|²: the per-atom amplitude, summed over the three
# cartesian components of atom i (harmonic_with_q.py:341). Reuses the
# eigenvector IndexedBase e; α runs 1..3 over cartesian components.
_PARTICIPATION_RATIO_AMPLITUDE = sp.Eq(
    _a_amp[_i, _q, _nu],
    sp.Sum(sp.Abs(_e[_i, _q, _nu]) ** 2, (_alpha, 1, 3)),
)

compute_participation_ratio = Operator(
    name="compute_participation_ratio",
    inputs=(EIGENVECTORS,),
    outputs=(PARTICIPATION_RATIO,),
    schemes={"normalization": "bell_dean_1_over_N"},
    formula=_PARTICIPATION_RATIO_FORMULA,
    auxiliary_formulas=(_PARTICIPATION_RATIO_AMPLITUDE,),
    description=(
        "Per-mode Bell/Dean inverse participation ratio from the harmonic "
        "eigenvectors: PR_qν = 1 / (N sum_i a_i²) with a_i = sum_cart "
        "|e_i,qν|² the cartesian-summed squared amplitude on atom i "
        "(auxiliary_formulas[0]). The 1/N normalization (scheme "
        "normalization=bell_dean_1_over_N) makes PR range from 1/N "
        "(single-atom-localized) to 1 (uniformly extended). Dimensionless; the "
        "localization diagnostic of the amorphous / QHGK regime. kaldo "
        "calculate_participation_ratio (harmonic_with_q.py:335-344), "
        "Phys. Rev. B 53, 11469."
    ),
)


# ModalDiffusivity: the QHGK / Allen-Feldman per-mode heat diffusivity.
#   D_qν = D^{QHGK}[ω, e, Γ^{tot}]
# Implicit: the QHGK diffusivity kernel is an off-diagonal flux-operator
# overlap summed over mode pairs with a Lorentzian energy-conservation weight
# (kaldo conductivity.py:27-49), assembled from the frequencies, the
# eigenvector-projected flux S_ij (derived from the eigenvectors), and the
# total per-mode linewidth as the pair broadening. Opaque applied function, so
# not sympy-executable; the dimensional gate SKIPS it (the kaldo unit chain
# fixes it at mm^2/s, L^2 T^-1, on the representation).
_D_mode = sp.Symbol("D_{mode}")
_D_qhgk_fn = sp.Function("D^{QHGK}")
_omega_arg = sp.Symbol(r"\omega")
_e_arg = sp.Symbol("e")
_Gamma_tot_arg = sp.Symbol(r"\Gamma^{tot}")

_MODAL_DIFFUSIVITY_FORMULA = sp.Eq(
    _D_mode,
    _D_qhgk_fn(_omega_arg, _e_arg, _Gamma_tot_arg),
)

compute_modal_diffusivity = Operator(
    name="compute_modal_diffusivity",
    inputs=(FREQUENCY_STATE, EIGENVECTORS, TOTAL_LINEWIDTH),
    outputs=(MODAL_DIFFUSIVITY,),
    schemes={"method": "qhgk", "scope": "qhgk_only"},
    formula=_MODAL_DIFFUSIVITY_FORMULA,
    is_executable_in_sympy_override=False,
    description=(
        "Per-mode QHGK / Allen-Feldman heat-mode diffusivity D_qν = "
        "D^{QHGK}[ω, e, Γ^{tot}]: the mode-resolved decomposition of "
        "kappa_QHGK, D_qν = (1/3) trace_a sum_ν' S^a_qν,qν' S^a_qν',qν "
        "Lorentzian(ω_qν - ω_qν', 2(Γ_qν + Γ_qν')) / (4 ω_qν ω_qν') "
        "(kaldo conductivity.py:27-49,434). D^{QHGK} is opaque over the "
        "frequencies ω (the Lorentzian centres and the 1/(4 ωω') weight), the "
        "eigenvectors e (through the flux operator S_ij = e† (∂D/∂q) e, whose "
        "diagonal is the GroupVelocity), and the total linewidth Γ^{tot} (the "
        "mode-pair broadening 2(Γ+Γ') in the Lorentzian). Served in mm^2/s. "
        "SHARES the L^2 T^-1 dimension with the mass-transport Diffusivity node "
        "but is a DIFFERENT quantity, kept apart by name and tag, per-mode vs "
        "scalar. QHGK-scoped (scheme scope=qhgk_only): kaldo populates "
        ".diffusivity only in the method='qhgk' branch. Implicit (the QHGK "
        "kernel), so not sympy-executable."
    ),
)


# ---------------------------------------------------------------------------
# Nuclear-quantum-effects layer (Cookbook Slice 1, the i-PI / path-integral MD
# layer; records 212-215). Two sampling edges, both from the pre-existing MD
# tier (Trajectory, Temperature): the PIMD trajectory is the path-integral
# producer variant of the classical run_md Trajectory, and the quantum
# estimators are read off its ring-polymer beads. Both estimators are
# ensemble averages over the beads (opaque applied functions of the sampled
# trajectory and the temperature), so neither is sympy-executable and the
# dimensional gate SKIPS both (no false proof, no false violation), exactly
# like the QHGK compute_modal_diffusivity kernel.
# ---------------------------------------------------------------------------

# sample_quantum_kinetic_energy: <E_K> = E_K^{cv}[r(t), T] via the
# centroid-virial estimator over the ring-polymer beads,
#   <E_K> = (3/2) N k_B T + (1/(2P)) <sum_s sum_i (q_i^(s) - q_i^c) . dV/dq_i^(s)>,
# with P the bead count and q_i^c the centroid of atom i over the beads.
# Opaque estimator functional of the sampled
# Trajectory and the Temperature; not sympy-executable.
_E_K_qke = sp.Symbol("E_K")
_E_K_cv_fn = sp.Function("E_K^{cv}")
_r_traj_arg = sp.Symbol("r")  # the Trajectory positions (a PIMD ring-polymer sample)
_T_arg = sp.Symbol("T", positive=True)

_SAMPLE_QUANTUM_KINETIC_ENERGY_FORMULA = sp.Eq(
    _E_K_qke,
    _E_K_cv_fn(_r_traj_arg, _T_arg),
)

sample_quantum_kinetic_energy = Operator(
    name="sample_quantum_kinetic_energy",
    inputs=(TRAJECTORY, TEMPERATURE_STATE),
    outputs=(QUANTUM_KINETIC_ENERGY,),
    schemes={"method": "pimd", "estimator": "centroid_virial"},
    formula=_SAMPLE_QUANTUM_KINETIC_ENERGY_FORMULA,
    is_executable_in_sympy_override=False,
    description=(
        "Nuclear quantum kinetic energy from a PIMD Trajectory via the "
        "centroid-virial estimator (scheme estimator=centroid_virial): "
        "<E_K> = (3/2) N k_B T + (1/(2P)) <sum_s sum_i (q_i^(s) - q_i^c) . "
        "dV/dq_i^(s)>, with P the bead count and q_i^c the ring-polymer "
        "centroid of atom i. An ensemble average over the beads of "
        "the sampled trajectory, opaque as a closed form (E_K^{cv}[r(t), T]), so "
        "not sympy-executable; the dimensional gate SKIPS it (i-PI fixes the "
        "output at ENERGY on the representation). PIMD (method=pimd) is the path-integral "
        "producer variant of the classical run_md Trajectory: the same Trajectory "
        "node, sampled with ring-polymer beads instead of a single classical "
        "replica, from which the quantum estimator is read. Complementary to the "
        "classical 3/2 N k_B T equipartition kinetic energy it exceeds."
    ),
)


# sample_quantum_heat_capacity: C_V = C_V^{pimd}[r(t), T] via the PIMD
# scaled-coordinates (double-virial) estimator,
#   C_V = k_B beta^2 (<eps_v^2> - <eps_v>^2 - <eps_v'>),
# an ensemble average over the beads. Opaque; not sympy-executable.
_C_V_pimd = sp.Symbol("C_V")
_C_V_pimd_fn = sp.Function("C_V^{pimd}")

_SAMPLE_QUANTUM_HEAT_CAPACITY_FORMULA = sp.Eq(
    _C_V_pimd,
    _C_V_pimd_fn(_r_traj_arg, _T_arg),
)

sample_quantum_heat_capacity = Operator(
    name="sample_quantum_heat_capacity",
    inputs=(TRAJECTORY, TEMPERATURE_STATE),
    outputs=(HEAT_CAPACITY_PIMD,),
    schemes={"method": "pimd", "estimator": "double_virial"},
    formula=_SAMPLE_QUANTUM_HEAT_CAPACITY_FORMULA,
    is_executable_in_sympy_override=False,
    description=(
        "Constant-volume heat capacity C_V from a PIMD Trajectory via the "
        "scaled-coordinates (double-virial) estimator (scheme "
        "estimator=double_virial): C_V = k_B beta^2 (<eps_v^2> - <eps_v>^2 - "
        "<eps_v'>) (i-PI heat-capacity recipe), an ensemble average over the "
        "ring-polymer beads. Produces the method-tagged HeatCapacity[method=pimd] "
        "variant: SAME heat_capacity tag and ENERGY_PER_TEMPERATURE dimension as "
        "the harmonic HeatCapacity, the quantum fluctuation estimator valid for "
        "liquids / anharmonic systems (the harmonic mode-sum route is not). Opaque "
        "as a closed form (C_V^{pimd}[r(t), T]), so not sympy-executable; the "
        "dimensional gate SKIPS it (i-PI fixes the output at "
        "ENERGY_PER_TEMPERATURE on the representation)."
    ),
)


# ---------------------------------------------------------------------------
# Enhanced-sampling free energy (Cookbook Slice 2, the PLUMED / metadynamics
# layer; record 216). One sampling edge, from the pre-existing MD tier
# (Trajectory, Temperature): the biased Trajectory is a metadynamics run (an MD
# Trajectory riding a PLUMED bias potential along a chosen collective variable),
# and the free-energy profile is reconstructed off it (PLUMED sum_hills). The
# reconstruction is an opaque functional of the sampled biased trajectory and
# the temperature (F(s) = -k_B T ln P(s) via the deposited bias, or WHAM), so it
# is not sympy-executable and the dimensional gate SKIPS it, exactly like the
# two PIMD estimator edges of slice 1.
# ---------------------------------------------------------------------------

# sample_pmf: F(s) = F_pmf[r(t), T] the one-collective-variable potential of
# mean force reconstructed from a metadynamics (or umbrella + WHAM) Trajectory.
# Opaque estimator functional of the sampled biased Trajectory and the
# Temperature; not sympy-executable.
_F_pmf = sp.Symbol("F")
_F_pmf_fn = sp.Function("F_pmf")

_SAMPLE_PMF_FORMULA = sp.Eq(
    _F_pmf,
    _F_pmf_fn(_r_traj_arg, _T_arg),
)

sample_pmf = Operator(
    name="sample_pmf",
    inputs=(TRAJECTORY, TEMPERATURE_STATE),
    outputs=(POTENTIAL_OF_MEAN_FORCE,),
    schemes={"method": "metadynamics_or_umbrella", "cv_count": "1"},
    formula=_SAMPLE_PMF_FORMULA,
    is_executable_in_sympy_override=False,
    description=(
        "One-collective-variable potential of mean force F(s) = -k_B T ln P(s) "
        "reconstructed from an enhanced-sampling Trajectory (scheme "
        "method=metadynamics_or_umbrella, cv_count=1): a metadynamics run "
        "(PLUMED deposits a Gaussian bias along the chosen collective variable; "
        "sum_hills reconstructs F(s) from the accumulated hills) or umbrella "
        "sampling combined with WHAM. An opaque reconstruction functional of the "
        "sampled biased Trajectory and the Temperature (F_pmf[r(t), T]), so not "
        "sympy-executable; the dimensional gate SKIPS it (the PLUMED representation fixes "
        "the output at ENERGY). Produces PotentialOfMeanForce, the free-energy "
        "profile along one reaction coordinate, whose function-valuedness lives in "
        "the spectrum layer (the collective variable is the record's axis). The "
        "cv_count=1 scheme is deliberate: the multi-CV free-energy surface is a "
        "scalar field over CV-space, deferred to the field-evidence kernel."
    ),
)


# ---------------------------------------------------------------------------
# Committee force-spread exceedance (NEP active learning). One producing edge
# from the Potential (the committee is a set of Potentials) and the MD
# Trajectory it is evaluated on. An opaque functional of the committee and the
# sampled positions, so not sympy-executable; the dimensional gate skips it,
# as it does sample_pmf.
# ---------------------------------------------------------------------------

_f_sigma = sp.Symbol(r"f_{\sigma}")
_f_exc_fn = sp.Function("f^{exc}")

compute_potential_uncertainty_exceedance = Operator(
    name="compute_potential_uncertainty_exceedance",
    inputs=(POTENTIAL, TRAJECTORY),
    outputs=(POTENTIAL_UNCERTAINTY_EXCEEDANCE,),
    formula=sp.Eq(_f_sigma, _f_exc_fn(_V_pot(_u_set), _r_traj_arg)),
    is_executable_in_sympy_override=False,
    description=(
        "Fraction of one MD run's uncertainty checks at which the committee "
        "force spread exceeds a threshold sigma: f_sigma = f^{exc}[V, r(t)]. "
        "The Potential input stands for the committee of M members (the "
        "family-of-values convention: M and each member's sha256 ride in the "
        "value's conditions). The Trajectory is propagated by one member, the "
        "driving member (a condition); forces from every member are evaluated "
        "on its frames at each check. At each check the largest over atoms of "
        "the per-atom spread sqrt(sum over x, y, z of the committee variance "
        "of the force component), the population variance (divided by M) over "
        "all M members, is compared with sigma (eV/A); f_sigma is the "
        "fraction of checks above it. As a maximum over atoms the value grows "
        "with the atom count at a fixed per-atom error distribution; the "
        "starting structure (configuration uid, or the cell, composition and "
        "positions), the ensemble and time step, the random seed (initial "
        "velocities, thermostat noise), the steps run before the checked run, "
        "sigma, the check interval and the MD steps are conditions too. "
        "Opaque as a closed form, so not sympy-executable; the dimensional "
        "gate skips it (the output is DIMENSIONLESS, in [0, 1])."
    ),
)


# ---------------------------------------------------------------------------
# Canonical mean potential energy of classical MD. One sampling edge from the
# Potential and the Trajectory it propagated: the sample mean of V over N_s
# production frames, per atom. V is the opaque Potential, so not
# sympy-executable. The dimensional gate skips it.
# ---------------------------------------------------------------------------

_U_bar = sp.Symbol(r"\bar{U}")
# R[m]: the whole configuration of frame m, all atoms.
_R_frame = sp.IndexedBase("R")
_m_frame = sp.Symbol("m", integer=True)
_N_s = sp.Symbol("N_s", positive=True, integer=True)

sample_mean_potential_energy = Operator(
    name="sample_mean_potential_energy",
    inputs=(POTENTIAL, TRAJECTORY),
    outputs=(MEAN_POTENTIAL_ENERGY,),
    # N (not N_{atoms} as in compute_msd) so the edge draws the AtomCount link.
    formula=sp.Eq(
        _U_bar,
        sp.Sum(_V_pot(_R_frame[_m_frame]), (_m_frame, 1, _N_s)) / (_N_atoms * _N_s),
    ),
    is_executable_in_sympy_override=False,
    description=(
        "Mean potential energy per atom of an equilibrated canonical "
        "trajectory: U_bar = (1/(N N_s)) sum_{m=1}^{N_s} V(R_m), the "
        "Potential V evaluated on the N_s sampled configurations R_m of the "
        "N-atom cell (N the AtomCount) and averaged, so V(R_m) is the "
        "potential energy U(R_m). The estimator is the canonical average "
        "only if the Trajectory samples the canonical ensemble: run_md at a "
        "fixed cell with ensemble NVT and a thermostat that generates it, "
        "such as a Nose-Hoover chain, Bussi-Donadio-Parrinello or Langevin. "
        "An NVE run or a Berendsen weak coupling does not generate it. The "
        "temperature enters through the Trajectory. The Potential input is "
        "the one that propagated the Trajectory. Frames from equilibration "
        "are discarded. Successive frames are correlated, so the statistical "
        "error follows from block averages or the integrated autocorrelation "
        "time, not from 1/sqrt(N_s). V is the opaque Potential, so the "
        "formula is not sympy-executable and the dimensional gate skips it."
    ),
)


EDGES: tuple[Operator, ...] = (
    provide_potential,
    provide_temperature,
    provide_born_charges,
    provide_dielectric_tensor,
    compute_force_constants_2,
    compute_force_constants_3,
    compute_dynamical_matrix,
    identity_dm,
    apply_nac_correction,
    compute_dispersion,
    compute_group_velocity,
    compute_heat_capacity,
    compute_free_energy,
    compute_entropy,
    compute_internal_energy,
    compute_anharmonic_linewidth,
    compute_isotope_scattering,
    compute_boundary_scattering,
    sum_linewidths,
    provide_isotope_abundances,
    solve_bte_rta,
    solve_bte_direct,
    contract_kappa_rta,
    contract_kappa_direct,
    resolve_thermal_conductivity,
    compute_kappa_wigner_populations,
    compute_kappa_wigner_coherences,
    combine_kappa_wigner,
    compute_kappa_qhgk,
    contract_volumetric_heat_capacity,
    contract_molar_heat_capacity,
    contract_molar_free_energy,
    contract_molar_entropy,
    contract_molar_internal_energy,
    compute_dos,
    compute_gruneisen,
    compute_phase_space_3phonon,
    contract_cumulative_kappa_omega,
    contract_cumulative_kappa_mfp,
    # MD primitives (phase 2 P2)
    run_md,
    compute_heat_current,
    autocorrelate_heat_current,
    compute_velocity_autocorrelation,
    compute_msd,
    fourier_to_dos,
    # MD-based κ (phase 2 P3)
    contract_kappa_green_kubo,
    contract_kappa_nemd,
    contract_kappa_hnemd,
    # Amorphous / localization diagnostics (kaldo delta scan, records 208-211)
    compute_participation_ratio,
    compute_modal_diffusivity,
    # Coherent phonon transport (Landauer)
    provide_transmission,
    compute_conductance_landauer,
    # Nuclear-quantum-effects layer (Cookbook Slice 1, i-PI, records 212-215)
    sample_quantum_kinetic_energy,
    sample_quantum_heat_capacity,
    # Enhanced-sampling free energy (Cookbook Slice 2, PLUMED, record 217)
    sample_pmf,
    # Committee force-spread exceedance (NEP active learning)
    compute_potential_uncertainty_exceedance,
    # Canonical mean potential energy of classical MD
    sample_mean_potential_energy,
)
