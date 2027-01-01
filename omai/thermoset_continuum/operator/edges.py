r"""Edges of the thermoset-continuum domain (chemo-rheology, DMA, CLT, LFA metrology)."""
from __future__ import annotations

import sympy as sp

from omai.cure_kinetics.operator.nodes import CURE_CONVERSION, GLASS_TRANSITION_TEMPERATURE
from omai.mechanics.operator.nodes import MASS_DENSITY_STATE, SHEAR_MODULUS, YOUNGS_MODULUS
from omai.operator.dimensions import (
    DIMENSIONLESS,
    DYNAMIC_VISCOSITY,
    ENERGY_PER_LENGTH_CUBED,
    ENERGY_PER_MOLE,
    FREQUENCY,
    SPECIFIC_ENERGY,
    TEMPERATURE,
    THERMAL_EXPANSIVITY,
)
from omai.operator.operator import Operator, Parameter
from omai.quasiharmonic.operator.nodes import THERMAL_EXPANSION
from omai.thermal_transport.operator.nodes import (
    TEMPERATURE_STATE,
    THERMAL_CONDUCTIVITY as THERMAL_CONDUCTIVITY_NODE,
)
from omai.thermoset_continuum.operator.nodes import (
    COMPLEX_VISCOSITY_MAGNITUDE,
    CURE_RATE,
    DYNAMIC_VISCOSITY_NODE,
    FLEXURAL_MODULUS,
    GELATION_TIME,
    LAMINA_THERMAL_STRESS,
    LINEAR_THERMAL_EXPANSION,
    LOSS_FACTOR_FLEXURAL,
    LOSS_FACTOR_SHEAR,
    LOSS_FACTOR_TENSILE,
    LOSS_MODULUS_FLEXURAL,
    LOSS_MODULUS_SHEAR,
    LOSS_MODULUS_TENSILE,
    PROCESS_OUTLIFE,
    SPECIFIC_CURE_ENTHALPY,
    SPECIFIC_HEAT_CAPACITY_CONSTANT_P,
    STORAGE_MODULUS_FLEXURAL,
    STORAGE_MODULUS_SHEAR,
    STORAGE_MODULUS_TENSILE,
    THERMAL_DIFFUSIVITY,
)

_T = sp.Symbol("T", positive=True)
_N_A = sp.Symbol("N_A", positive=True)
_kB = sp.Symbol("k_B", positive=True)
_E_Y = sp.Symbol("E_Y")
_G_mech = sp.Symbol("G")
_rho = sp.Symbol(r"\rho", positive=True)
_alpha_V = sp.Symbol(r"\alpha_V")
_kappa_obs = sp.IndexedBase(r"\kappa")
_idx_a, _idx_b = sp.symbols(r"\alpha \beta", integer=True)

_alpha = sp.Symbol(r"\alpha_{cure}", nonnegative=True)
_alpha0 = sp.Symbol(r"\alpha_{0,cure}", nonnegative=True)
_alpha_p = sp.Symbol(r"\alpha'", nonnegative=True)
_A1 = sp.Symbol("A_{1,cure}", nonnegative=True)
_A2 = sp.Symbol("A_{2,cure}", nonnegative=True)
_E1 = sp.Symbol("E_{1,cure}", nonnegative=True)
_E2 = sp.Symbol("E_{2,cure}", nonnegative=True)
_m_c = sp.Symbol("m_{cure}", nonnegative=True)
_n_c = sp.Symbol("n_{cure}", nonnegative=True)
_r_cure = sp.Symbol("r_{cure}", nonnegative=True)
_C_diff = sp.Symbol("C_{diff}", positive=True)
_alpha_c = sp.Symbol(r"\alpha_{c,cure}", nonnegative=True)
_dH_res = sp.Symbol(r"\Delta H_{res}", nonnegative=True)
_dH_tot = sp.Symbol(r"\Delta H_{tot}", positive=True)

_eta_dyn = sp.Symbol(r"\eta_{dyn}", positive=True)
_eta_star = sp.Symbol(r"\eta^*_{mag}", positive=True)
_eta_ref = sp.Symbol(r"\eta_{ref}", positive=True)
_T_ref = sp.Symbol("T_{ref}", positive=True)
_E_eta = sp.Symbol(r"E_{\eta}", nonnegative=True)
_alpha_gel = sp.Symbol(r"\alpha_{gel}", positive=True)
_alpha_out = sp.Symbol(r"\alpha_{out}", positive=True)
_A_cm = sp.Symbol("A_{cm}")
_B_cm = sp.Symbol("B_{cm}")
_C1_wlf = sp.Symbol("C_{1,wlf}", positive=True)
_C2_wlf = sp.Symbol("C_{2,wlf}", positive=True)
_bT_wlf = sp.Symbol("b_{T,wlf}", positive=True)
_Tg = sp.Symbol("T_g", positive=True)
_t_gel = sp.Symbol("t_{gel}", nonnegative=True)
_t_outlife = sp.Symbol("t_{outlife}", nonnegative=True)

_Ep_t = sp.Symbol("E'_{dma}", positive=True)
_Epp_t = sp.Symbol("E''_{dma}", nonnegative=True)
_tan_d_t = sp.Symbol(r"\tan\delta_{tensile}", nonnegative=True)
_Ep_f = sp.Symbol("E'_{flex}", positive=True)
_Epp_f = sp.Symbol("E''_{flex}", nonnegative=True)
_tan_d_f = sp.Symbol(r"\tan\delta_{flexural}", nonnegative=True)
_Gp_s = sp.Symbol("G'_{dma}", positive=True)
_Gpp_s = sp.Symbol("G''_{dma}", nonnegative=True)
_tan_d_s = sp.Symbol(r"\tan\delta_{shear}", nonnegative=True)
_E_flex = sp.Symbol("E_{flex}", positive=True)
_L_span = sp.Symbol("L_{span}", positive=True)
_b_spec = sp.Symbol("b_{spec}", positive=True)
_h_spec = sp.Symbol("h_{spec}", positive=True)
_m_slope = sp.Symbol("m_{slope}", positive=True)

_alpha_L = sp.Symbol(r"\alpha_{L,cte}")
_alpha_1_ply = sp.Symbol(r"\alpha_{1,ply}")
_E2_ply = sp.Symbol("E_{2,ply}", positive=True)
_nu12_ply = sp.Symbol(r"\nu_{12,ply}")
_nu21_ply = sp.Symbol(r"\nu_{21,ply}")
_eps1_lam = sp.Symbol(r"\varepsilon_{1,lam}")
_eps2_lam = sp.Symbol(r"\varepsilon_{2,lam}")
_T_sf = sp.Symbol("T_{sf}", positive=True)
_sigma22_lam = sp.Symbol(r"\sigma_{22,lam}")
_k_ply = sp.Symbol("k_{ply}", integer=True, positive=True)
_N_ply = sp.Symbol("N_{ply}", integer=True, positive=True)
_i_clt, _j_clt = sp.symbols("i_{clt} j_{clt}", integer=True, positive=True)
_z_ply = sp.Symbol("z_{ply}")
_z_lo = sp.IndexedBase("z_{lo}")
_z_hi = sp.IndexedBase("z_{hi}")
_Qbar_k = sp.IndexedBase(r"\bar{Q}")
_q_th_k = sp.IndexedBase("q_{th}")
_eps_free_glob_k = sp.IndexedBase(r"\varepsilon_{free,glob}")
_A_clt = sp.IndexedBase("A_{clt}")
_B_clt = sp.IndexedBase("B_{clt}")
_D_clt = sp.IndexedBase("D_{clt}")
_N_th = sp.IndexedBase("N_{th}")
_M_th = sp.IndexedBase("M_{th}")

_a_th = sp.Symbol("a_{th}", positive=True)
_cp_mass = sp.Symbol("c_{p,mass}", positive=True)

_CURE_PARAMS = (
    Parameter("A_{1,cure}", FREQUENCY),
    Parameter("E_{1,cure}", ENERGY_PER_MOLE),
    Parameter("A_{2,cure}", FREQUENCY),
    Parameter("E_{2,cure}", ENERGY_PER_MOLE),
    Parameter("m_{cure}", DIMENSIONLESS),
    Parameter("n_{cure}", DIMENSIONLESS),
    Parameter("C_{diff}", DIMENSIONLESS),
    Parameter(r"\alpha_{c,cure}", DIMENSIONLESS),
)

_k1 = _A1 * sp.exp(-_E1 / (_N_A * _kB * _T))
_k2 = _A2 * sp.exp(-_E2 / (_N_A * _kB * _T))
_f_diff_alpha = 1 / (1 + sp.exp(_C_diff * (_alpha - _alpha_c)))
_f_diff_ap = 1 / (1 + sp.exp(_C_diff * (_alpha_p - _alpha_c)))
_rate_ap = _f_diff_ap * (_k1 + _k2 * _alpha_p**_m_c) * (1 - _alpha_p)**_n_c

kamal_sourour_rabinowitch_cure_rate = Operator(
    name="kamal_sourour_rabinowitch_cure_rate",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION),
    outputs=(CURE_RATE,),
    parameters=_CURE_PARAMS,
    schemes={"method": "kamal_sourour_chern_poehlein"},
    formula=sp.Eq(_r_cure, _f_diff_alpha * (_k1 + _k2 * _alpha**_m_c) * (1 - _alpha)**_n_c),
    is_executable_in_sympy_override=False,
    description=(
        "Diffusion-controlled autocatalytic cure rate combining Kamal-Sourour "
        "kinetics (admitting A_2 = 0 for n-th order laws) with Rabinowitch / "
        "Chern-Poehlein mobility slowdown f_d = 1 / (1 + exp(C_diff (alpha - alpha_c)))."
    ),
)

dsc_conversion_from_residual_enthalpy = Operator(
    name="dsc_conversion_from_residual_enthalpy",
    inputs=(SPECIFIC_CURE_ENTHALPY,),
    outputs=(CURE_CONVERSION,),
    parameters=(Parameter(r"\Delta H_{tot}", SPECIFIC_ENERGY),),
    schemes={"method": "dsc_residual_enthalpy"},
    formula=sp.Eq(_alpha, (_dH_tot - _dH_res) / _dH_tot),
    is_executable_in_sympy_override=False,
    description=(
        "Degree of cure from residual specific cure enthalpy delta_H_res and "
        "total specific cure enthalpy parameter delta_H_tot > 0 on identical mass basis "
        "for 0 <= dH_res <= dH_tot."
    ),
)

castro_macosko_arrhenius_viscosity = Operator(
    name="castro_macosko_arrhenius_viscosity",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION),
    outputs=(DYNAMIC_VISCOSITY_NODE,),
    parameters=(
        Parameter(r"\eta_{ref}", DYNAMIC_VISCOSITY),
        Parameter("T_{ref}", TEMPERATURE),
        Parameter(r"E_{\eta}", ENERGY_PER_MOLE),
        Parameter(r"\alpha_{gel}", DIMENSIONLESS),
        Parameter("A_{cm}", DIMENSIONLESS),
        Parameter("B_{cm}", DIMENSIONLESS),
    ),
    schemes={"method": "castro_macosko_arrhenius"},
    formula=sp.Eq(
        _eta_dyn,
        _eta_ref
        * sp.exp((_E_eta / (_N_A * _kB)) * (1 / _T - 1 / _T_ref))
        * (_alpha_gel / (_alpha_gel - _alpha)) ** (_A_cm + _B_cm * _alpha),
    ),
    is_executable_in_sympy_override=False,
    description="Pre-gel Castro-Macosko chemo-rheology with Arrhenius temperature baseline on 0 <= alpha < alpha_gel <= 1.",
)

castro_macosko_wlf_fixed_ref = Operator(
    name="castro_macosko_wlf_fixed_ref",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION),
    outputs=(DYNAMIC_VISCOSITY_NODE,),
    parameters=(
        Parameter(r"\eta_{ref}", DYNAMIC_VISCOSITY),
        Parameter("T_{ref}", TEMPERATURE),
        Parameter("C_{1,wlf}", DIMENSIONLESS),
        Parameter("C_{2,wlf}", TEMPERATURE),
        Parameter("b_{T,wlf}", DIMENSIONLESS),
        Parameter(r"\alpha_{gel}", DIMENSIONLESS),
        Parameter("A_{cm}", DIMENSIONLESS),
        Parameter("B_{cm}", DIMENSIONLESS),
    ),
    schemes={"method": "castro_macosko_wlf_fixed_ref"},
    formula=sp.Eq(
        _eta_dyn,
        _eta_ref
        * _bT_wlf
        * sp.exp(-sp.log(10) * _C1_wlf * (_T - _T_ref) / (_C2_wlf + (_T - _T_ref)))
        * (_alpha_gel / (_alpha_gel - _alpha)) ** (_A_cm + _B_cm * _alpha),
    ),
    is_executable_in_sympy_override=False,
    description="Pre-gel Castro-Macosko chemo-rheology with fixed-T_ref WLF baseline (away from pole T_ref - C_2).",
)

castro_macosko_wlf_moving_tg = Operator(
    name="castro_macosko_wlf_moving_tg",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION, GLASS_TRANSITION_TEMPERATURE),
    outputs=(DYNAMIC_VISCOSITY_NODE,),
    parameters=(
        Parameter(r"\eta_{ref}", DYNAMIC_VISCOSITY),
        Parameter("C_{1,wlf}", DIMENSIONLESS),
        Parameter("C_{2,wlf}", TEMPERATURE),
        Parameter("b_{T,wlf}", DIMENSIONLESS),
        Parameter(r"\alpha_{gel}", DIMENSIONLESS),
        Parameter("A_{cm}", DIMENSIONLESS),
        Parameter("B_{cm}", DIMENSIONLESS),
    ),
    schemes={"method": "castro_macosko_wlf_moving_tg"},
    formula=sp.Eq(
        _eta_dyn,
        _eta_ref
        * _bT_wlf
        * sp.exp(-sp.log(10) * _C1_wlf * (_T - _Tg) / (_C2_wlf + (_T - _Tg)))
        * (_alpha_gel / (_alpha_gel - _alpha)) ** (_A_cm + _B_cm * _alpha),
    ),
    is_executable_in_sympy_override=False,
    description="Pre-gel Castro-Macosko chemo-rheology with WLF baseline referenced to evolving Tg(alpha).",
)

cox_merz_steady_oscillatory_limit = Operator(
    name="cox_merz_steady_oscillatory_limit",
    inputs=(DYNAMIC_VISCOSITY_NODE,),
    outputs=(COMPLEX_VISCOSITY_MAGNITUDE,),
    schemes={"validity": "unfilled_homogeneous_melt_limit_only"},
    formula=sp.Eq(_eta_star, _eta_dyn),
    is_executable_in_sympy_override=True,
    description="Empirical Cox-Merz limit |eta*(omega)| = eta(gamma_dot = omega) for unfilled homogeneous polymer melts only.",
)

isothermal_gelation_time = Operator(
    name="isothermal_gelation_time",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION),
    outputs=(GELATION_TIME,),
    parameters=_CURE_PARAMS + (Parameter(r"\alpha_{gel}", DIMENSIONLESS),),
    schemes={"method": "isothermal_cure_integral_to_gel"},
    formula=sp.Eq(_t_gel, sp.Integral(1 / _rate_ap, (_alpha_p, _alpha0, _alpha_gel))),
    is_executable_in_sympy_override=False,
    description="Isothermal gelation time integrating 1 / r_cure(alpha', T) from alpha_0 to alpha_gel.",
)

ambient_process_outlife = Operator(
    name="ambient_process_outlife",
    inputs=(TEMPERATURE_STATE, CURE_CONVERSION),
    outputs=(PROCESS_OUTLIFE,),
    parameters=_CURE_PARAMS + (Parameter(r"\alpha_{out}", DIMENSIONLESS),),
    schemes={"method": "ambient_staging_conversion_proxy"},
    formula=sp.Eq(_t_outlife, sp.Integral(1 / _rate_ap, (_alpha_p, _alpha0, _alpha_out))),
    is_executable_in_sympy_override=False,
    description="Kinetic staging proxy estimating ambient outlife as isothermal time from alpha_0 to alpha_out.",
)

isotropic_volumetric_from_linear_cte = Operator(
    name="isotropic_volumetric_from_linear_cte",
    inputs=(LINEAR_THERMAL_EXPANSION,),
    outputs=(THERMAL_EXPANSION,),
    schemes={"validity": "stress_free_isotropic_differential_limit"},
    formula=sp.Eq(_alpha_V, 3 * _alpha_L),
    is_executable_in_sympy_override=True,
    description="Exact small-strain differential isotropic relation alpha_V = 3 alpha_L for stress-free isotropic media.",
)

clt_lamina_thermal_stress = Operator(
    name="clt_lamina_thermal_stress",
    inputs=(LINEAR_THERMAL_EXPANSION, TEMPERATURE_STATE),
    outputs=(LAMINA_THERMAL_STRESS,),
    parameters=(
        Parameter("E_{2,ply}", ENERGY_PER_LENGTH_CUBED),
        Parameter(r"\nu_{12,ply}", DIMENSIONLESS),
        Parameter(r"\nu_{21,ply}", DIMENSIONLESS),
        Parameter(r"\alpha_{1,ply}", THERMAL_EXPANSIVITY),
        Parameter(r"\varepsilon_{1,lam}", DIMENSIONLESS),
        Parameter(r"\varepsilon_{2,lam}", DIMENSIONLESS),
        Parameter("T_{sf}", TEMPERATURE),
    ),
    schemes={"method": "reversible_6dof_clt_thermal_only", "cte_input_role": "transverse_ply_alpha2"},
    formula=sp.Eq(
        _sigma22_lam,
        (_E2_ply / (1 - _nu12_ply * _nu21_ply))
        * (_nu12_ply * (_eps1_lam - _alpha_1_ply * (_T - _T_sf)) + (_eps2_lam - _alpha_L * (_T - _T_sf))),
    ),
    auxiliary_formulas=(
        sp.Eq(_q_th_k[_i_clt, _k_ply], sp.Sum(_Qbar_k[_i_clt, _j_clt, _k_ply] * _eps_free_glob_k[_j_clt, _k_ply], (_j_clt, 1, 3))),
        sp.Eq(_A_clt[_i_clt, _j_clt], sp.Sum(sp.Integral(_Qbar_k[_i_clt, _j_clt, _k_ply], (_z_ply, _z_lo[_k_ply], _z_hi[_k_ply])), (_k_ply, 1, _N_ply))),
        sp.Eq(_B_clt[_i_clt, _j_clt], sp.Sum(sp.Integral(_z_ply * _Qbar_k[_i_clt, _j_clt, _k_ply], (_z_ply, _z_lo[_k_ply], _z_hi[_k_ply])), (_k_ply, 1, _N_ply))),
        sp.Eq(_D_clt[_i_clt, _j_clt], sp.Sum(sp.Integral(_z_ply**2 * _Qbar_k[_i_clt, _j_clt, _k_ply], (_z_ply, _z_lo[_k_ply], _z_hi[_k_ply])), (_k_ply, 1, _N_ply))),
        sp.Eq(_N_th[_i_clt], sp.Sum(sp.Integral(_q_th_k[_i_clt, _k_ply], (_z_ply, _z_lo[_k_ply], _z_hi[_k_ply])), (_k_ply, 1, _N_ply))),
        sp.Eq(_M_th[_i_clt], sp.Sum(sp.Integral(_z_ply * _q_th_k[_i_clt, _k_ply], (_z_ply, _z_lo[_k_ply], _z_hi[_k_ply])), (_k_ply, 1, _N_ply))),
    ),
    is_executable_in_sympy_override=False,
    description=(
        "Local transverse ply thermal stress sigma_22 from 6-DOF reversible Classical Laminate Theory "
        "(thermal-only load case), with auxiliary Voigt contraction and A/B/D/N_th/M_th laminate sums."
    ),
)

elastic_storage_modulus_quasi_static_limit = Operator(
    name="elastic_storage_modulus_quasi_static_limit",
    inputs=(YOUNGS_MODULUS,),
    outputs=(STORAGE_MODULUS_TENSILE,),
    schemes={"validity": "low_loss_glassy_elastic_plateau_limit"},
    formula=sp.Eq(_Ep_t, _E_Y),
    is_executable_in_sympy_override=False,
    description="Glassy elastic-plateau limit equating tensile DMA storage modulus E' to quasi-static Young's modulus E_Y.",
)

astm_d7264_flexural_modulus = Operator(
    name="astm_d7264_flexural_modulus",
    inputs=(YOUNGS_MODULUS,),
    outputs=(FLEXURAL_MODULUS,),
    schemes={"method": "astm_d7264_homogeneous_slender_beam_limit"},
    formula=sp.Eq(_E_flex, _E_Y),
    auxiliary_formulas=(sp.Eq(_E_flex, _L_span**3 * _m_slope / (4 * _b_spec * _h_spec**3)),),
    is_executable_in_sympy_override=False,
    description="Homogeneous slender-beam Euler-Bernoulli limit E_flex = E_Y with auxiliary ASTM D7264 three-point bending reduction.",
)

flexural_storage_modulus_quasi_static_limit = Operator(
    name="flexural_storage_modulus_quasi_static_limit",
    inputs=(FLEXURAL_MODULUS,),
    outputs=(STORAGE_MODULUS_FLEXURAL,),
    schemes={"validity": "low_loss_glassy_elastic_plateau_limit"},
    formula=sp.Eq(_Ep_f, _E_flex),
    is_executable_in_sympy_override=False,
    description="Glassy elastic-plateau limit equating flexural DMA storage modulus E'_flex to static flexural modulus E_flex.",
)

dma_loss_factor_tensile = Operator(
    name="dma_loss_factor_tensile",
    inputs=(STORAGE_MODULUS_TENSILE, LOSS_MODULUS_TENSILE),
    outputs=(LOSS_FACTOR_TENSILE,),
    schemes={"dma_mode": "tensile"},
    formula=sp.Eq(_tan_d_t, _Epp_t / _Ep_t),
    is_executable_in_sympy_override=True,
    description="Tensile DMA loss tangent tan(delta) = E'' / E' for paired finite measurements with E' > 0 and E'' >= 0.",
)

dma_loss_factor_flexural = Operator(
    name="dma_loss_factor_flexural",
    inputs=(STORAGE_MODULUS_FLEXURAL, LOSS_MODULUS_FLEXURAL),
    outputs=(LOSS_FACTOR_FLEXURAL,),
    schemes={"dma_mode": "flexural"},
    formula=sp.Eq(_tan_d_f, _Epp_f / _Ep_f),
    is_executable_in_sympy_override=True,
    description="Flexural DMA loss tangent tan(delta) = E''_flex / E'_flex for paired finite measurements with E'_flex > 0 and E''_flex >= 0.",
)

shear_storage_modulus_quasi_static_limit = Operator(
    name="shear_storage_modulus_quasi_static_limit",
    inputs=(SHEAR_MODULUS,),
    outputs=(STORAGE_MODULUS_SHEAR,),
    schemes={"validity": "low_loss_glassy_elastic_plateau_limit"},
    formula=sp.Eq(_Gp_s, _G_mech),
    is_executable_in_sympy_override=False,
    description="Glassy elastic-plateau limit equating shear DMA storage modulus G' to static shear modulus G.",
)

dma_loss_factor_shear = Operator(
    name="dma_loss_factor_shear",
    inputs=(STORAGE_MODULUS_SHEAR, LOSS_MODULUS_SHEAR),
    outputs=(LOSS_FACTOR_SHEAR,),
    schemes={"dma_mode": "shear"},
    formula=sp.Eq(_tan_d_s, _Gpp_s / _Gp_s),
    is_executable_in_sympy_override=True,
    description="Shear DMA / oscillatory rheometer loss tangent tan(delta) = G'' / G' for paired finite measurements with G' > 0 and G'' >= 0.",
)

astm_e1461_thermal_conductivity = Operator(
    name="astm_e1461_thermal_conductivity",
    inputs=(THERMAL_DIFFUSIVITY, MASS_DENSITY_STATE, SPECIFIC_HEAT_CAPACITY_CONSTANT_P),
    outputs=(THERMAL_CONDUCTIVITY_NODE,),
    schemes={"method": "laser_flash_astm_e1461", "symmetry": "isotropic_only"},
    formula=sp.Eq(_kappa_obs[_idx_a, _idx_b], _a_th * _rho * _cp_mass * sp.KroneckerDelta(_idx_a, _idx_b)),
    is_executable_in_sympy_override=False,
    description=(
        "Isotropic macroscopic thermal conductivity tensor from ASTM E1461 laser flash "
        "diffusivity, bulk mass density, and matched mass-specific heat capacity."
    ),
)

EDGES: tuple[Operator, ...] = (
    kamal_sourour_rabinowitch_cure_rate,
    dsc_conversion_from_residual_enthalpy,
    castro_macosko_arrhenius_viscosity,
    castro_macosko_wlf_fixed_ref,
    castro_macosko_wlf_moving_tg,
    cox_merz_steady_oscillatory_limit,
    isothermal_gelation_time,
    ambient_process_outlife,
    isotropic_volumetric_from_linear_cte,
    clt_lamina_thermal_stress,
    elastic_storage_modulus_quasi_static_limit,
    astm_d7264_flexural_modulus,
    flexural_storage_modulus_quasi_static_limit,
    dma_loss_factor_tensile,
    dma_loss_factor_flexural,
    shear_storage_modulus_quasi_static_limit,
    dma_loss_factor_shear,
    astm_e1461_thermal_conductivity,
)
