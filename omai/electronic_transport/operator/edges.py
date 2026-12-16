r"""Operators (edges) of the electronic-transport domain.

Eight edges, all implicit (is_executable_in_sympy_override=False): the static
dielectric assembly, the Kohn-Sham electronic DOS, the four ab-initio
scattering transport tensors, coherent zero-bias ballistic conductance, and
isothermal finite-bias open-boundary NEGF junction current, each an opaque
applied function of its inputs with the method / scattering / regime selection
recorded as schemes, exactly like the thermochemistry Gibbs edges and the
materials Nernst-Einstein edge.

  compute_static_dielectric            : (DielectricTensor, BornCharges, Frequency, Eigenvectors)
                                             -> StaticDielectricTensor
  compute_electronic_dos               : (Structure, Potential) -> ElectronicDOS
  compute_electronic_conductivity      : (Structure, StaticDielectricTensor,
                                          ElasticConstants, Frequency)
                                             -> ElectricalConductivity[carrier=electronic]
  compute_seebeck                      : (Structure, StaticDielectricTensor,
                                          ElasticConstants, Frequency)
                                             -> SeebeckCoefficient
  compute_electronic_thermal_conductivity : (Structure, StaticDielectricTensor,
                                          ElasticConstants, Frequency)
                                             -> ElectronicThermalConductivity
  compute_carrier_mobility             : (Structure, StaticDielectricTensor,
                                          ElasticConstants, Frequency)
                                             -> CarrierMobility
  compute_ballistic_conductance        : (Structure, Potential)
                                             -> BallisticConductance
  compute_junction_current             : (Structure, Potential, Temperature) + V_{bias}
                                             -> JunctionCurrent

Connectivity. The four transport edges share the same four inputs; three of them
(Structure, ElasticConstants, Frequency) are pre-existing store nodes and the
fourth (StaticDielectricTensor) is produced within this contribution by
compute_static_dielectric, which itself consumes the pre-existing DielectricTensor,
BornCharges, and Frequency. So the five added nodes plus five edges form ONE
weakly connected component that chains through compute_static_dielectric and
touches several pre-existing Sources leaves, satisfying the connectivity gate.

The elastic input is the FULL rank-4 ElasticConstants tensor (the review
correction): amset's cast_elastic_tensor expands any input to the full
(3,3,3,3) C_ijkl and derives the longitudinal modulus per q-direction at run
time via the Christoffel construction (elastic.py); atomate2's VaspAmsetMaker
wires elastic.output.elastic_tensor.raw, the full tensor. Two amset inputs are
NOT map nodes and stay deferred source parameters recorded in the notes: the
dense uniform band structure / wavefunction amset interpolates (BoltzTraP2
fite / sphere) and the deformation potentials (the strained-band ADP input);
the piezoelectric constant is likewise deferred (PIE is not auto-wired by
VaspAmsetMaker). BornCharges feed compute_static_dielectric (and, upstream
through the phonon calc, the effective POP frequency); the map carries them as
the phonon-side provenance, not as a direct transport-edge argument.

Symbols. The output field symbols (\varepsilon_0, \sigma_{el}, S, \kappa_e,
\mu_e) are new and collision-checked (\sigma_{el} is distinct from the materials
\sigma_{ion}); the input arguments \varepsilon_\infty (DielectricTensor), Z^*
(BornCharges), \omega (Frequency), \mathcal{S} (Structure), C (ElasticConstants)
are the existing registered source / phonon / mechanics symbols reused as the
opaque-function arguments. The opaque solver functions (\varepsilon_0^{stat},
\sigma^{bte}, S^{bte}, \kappa_e^{bte}, \mu^{bte}) are applied functions,
invisible to the free-symbol check, so they need no vocabulary entries.
"""
from __future__ import annotations

import sympy as sp

from omai.electronic_transport.operator.nodes import (
    BALLISTIC_CONDUCTANCE,
    CARRIER_MOBILITY,
    ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    ELECTRONIC_DOS,
    ELECTRONIC_THERMAL_CONDUCTIVITY,
    JUNCTION_CURRENT,
    SEEBECK_COEFFICIENT,
    STATIC_DIELECTRIC_TENSOR,
)
from omai.materials.operator.shared_primitives import STRUCTURE
from omai.mechanics.operator.nodes import ELASTIC_CONSTANTS
from omai.operator.dimensions import VOLTAGE
from omai.operator.operator import Operator, Parameter
from omai.thermal_transport.operator.nodes import (
    BORN_CHARGES,
    DIELECTRIC_TENSOR,
    EIGENVECTORS,
    FREQUENCY_STATE,
    POTENTIAL,
    TEMPERATURE_STATE,
)

# ---------------------------------------------------------------------------
# Symbols used by the formulas below.
# ---------------------------------------------------------------------------

# Output field symbols (new, registered in this domain's vocabulary).
_eps0 = sp.Symbol(r"\varepsilon_0")
_sigma_el = sp.Symbol(r"\sigma_{el}")
_S_see = sp.Symbol("S")
_kappa_e = sp.Symbol(r"\kappa_e")
_mu_e = sp.Symbol(r"\mu_e")
# Input arguments (existing registered source / phonon / mechanics symbols).
_eps_inf = sp.Symbol(r"\varepsilon_\infty")   # DielectricTensor
_Zstar = sp.Symbol(r"Z^*")                     # BornCharges
_omega = sp.Symbol(r"\omega")                  # Frequency
_e_modes = sp.Symbol("e")                      # Eigenvectors
_S_struct = sp.Symbol(r"\mathcal{S}")          # Structure
_C = sp.Symbol("C")                            # ElasticConstants
# Opaque solver functions (applied functions, not free symbols).
_eps0_stat = sp.Function(r"\varepsilon_0^{stat}")
_sigma_bte = sp.Function(r"\sigma^{bte}")
_S_bte = sp.Function("S^{bte}")
_kappa_bte = sp.Function(r"\kappa_e^{bte}")
_mu_bte = sp.Function(r"\mu^{bte}")


# ---------------------------------------------------------------------------
# Operators.
# ---------------------------------------------------------------------------

compute_static_dielectric = Operator(
    name="compute_static_dielectric",
    inputs=(DIELECTRIC_TENSOR, BORN_CHARGES, FREQUENCY_STATE, EIGENVECTORS),
    outputs=(STATIC_DIELECTRIC_TENSOR,),
    schemes={"method": "ionic_contribution"},
    formula=sp.Eq(_eps0, _eps0_stat(_eps_inf, _Zstar, _omega, _e_modes)),
    is_executable_in_sympy_override=False,
    description=(
        "Static dielectric tensor eps_0 = eps_0^{stat}[eps_inf, Z*, omega, e]: "
        "the high-frequency electronic dielectric tensor eps_inf plus the ionic "
        "(lattice-polarization) contribution built from the Born effective "
        "charges Z*, the Gamma-point phonon frequencies omega and eigenvectors "
        "e (the mode-oscillator-strength sum over the polar modes, with the "
        "mode strength Z^T e_m / sqrt(M) of each eigenvector). eps_0^{stat} is "
        "an opaque function over the four phonon/dielectric inputs; the method "
        "scheme records the "
        "ionic_contribution assembly (eps_0 = eps_inf + ionic). VASP's DFPT run "
        "evaluates the mode-strength sum as epsilon_ionic; atomate2's "
        "VaspAmsetMaker adds it to epsilon_static (vasp/flows/amset.py:261-266) "
        "and passes the Born charges and normal modes to the POP-frequency step. "
        "Implicit (a mode-strength sum over the "
        "polar phonons), so not sympy-executable."
    ),
)

_TRANSPORT_SCHEMES = {
    "method": "bte_mrta",
    "scattering": "adp_imp_pop",
    "interpolation": "boltztrap2",
}

compute_electronic_conductivity = Operator(
    name="compute_electronic_conductivity",
    inputs=(STRUCTURE, STATIC_DIELECTRIC_TENSOR, ELASTIC_CONSTANTS, FREQUENCY_STATE),
    outputs=(ELECTRICAL_CONDUCTIVITY_ELECTRONIC,),
    schemes=dict(_TRANSPORT_SCHEMES),
    formula=sp.Eq(_sigma_el, _sigma_bte(_S_struct, _eps0, _C, _omega)),
    is_executable_in_sympy_override=False,
    description=(
        "Electronic conductivity sigma = sigma^{bte}[Structure, eps_0, C, "
        "omega]: the BoltzTraP2 Onsager conductivity over the amset-interpolated "
        "dense band structure with momentum-relaxation-time scattering "
        "(ADP + IMP + PIE + POP) replacing the constant relaxation time. "
        "sigma^{bte} is opaque over the Structure, the static dielectric eps_0 "
        "(POP / PIE / IMP screening), the FULL rank-4 elastic tensor C (the ADP "
        "and PIE longitudinal modulus, derived per q via the Christoffel "
        "construction), and the phonon frequencies omega (the effective POP "
        "frequency). The dense band structure / wavefunction amset interpolates "
        "and the ADP deformation potentials are amset inputs that are not map "
        "nodes (deferred source parameters). The schemes record the "
        "momentum-relaxation-time BTE method, the adp_imp_pop scattering, and the boltztrap2 "
        "interpolation. Implicit (an interpolated-BTE solve over a scattering "
        "model), so not sympy-executable."
    ),
)

compute_seebeck = Operator(
    name="compute_seebeck",
    inputs=(STRUCTURE, STATIC_DIELECTRIC_TENSOR, ELASTIC_CONSTANTS, FREQUENCY_STATE),
    outputs=(SEEBECK_COEFFICIENT,),
    schemes=dict(_TRANSPORT_SCHEMES),
    formula=sp.Eq(_S_see, _S_bte(_S_struct, _eps0, _C, _omega)),
    is_executable_in_sympy_override=False,
    description=(
        "Seebeck coefficient S = S^{bte}[Structure, eps_0, C, omega]: the "
        "BoltzTraP2 Onsager thermopower over the amset-interpolated band "
        "structure with the same momentum-relaxation-time scattering. S^{bte} "
        "is opaque over the same four inputs as the conductivity edge (the "
        "static dielectric, the full rank-4 elastic tensor, and the phonon "
        "frequencies feed the identical scattering model; the deformation "
        "potentials and the dense bands are the deferred non-node inputs). The "
        "SIGN of S carries the carrier type. The schemes record the "
        "momentum-relaxation-time BTE method, the adp_imp_pop scattering, and the boltztrap2 "
        "interpolation. Implicit, so not sympy-executable."
    ),
)

compute_electronic_thermal_conductivity = Operator(
    name="compute_electronic_thermal_conductivity",
    inputs=(STRUCTURE, STATIC_DIELECTRIC_TENSOR, ELASTIC_CONSTANTS, FREQUENCY_STATE),
    outputs=(ELECTRONIC_THERMAL_CONDUCTIVITY,),
    schemes=dict(_TRANSPORT_SCHEMES),
    formula=sp.Eq(_kappa_e, _kappa_bte(_S_struct, _eps0, _C, _omega)),
    is_executable_in_sympy_override=False,
    description=(
        "Electronic thermal conductivity kappa_e = kappa_e^{bte}[Structure, "
        "eps_0, C, omega]: the BoltzTraP2 Onsager electronic thermal "
        "conductivity over the amset-interpolated band structure with the same "
        "scattering model, the electronic partner of the lattice thermal "
        "conductivity (kappa_total = lattice + electronic). kappa_e^{bte} is "
        "opaque over the same four inputs (static dielectric, full rank-4 "
        "elastic tensor, phonon frequencies; deformation potentials and dense "
        "bands deferred). amset's header unit for kappa is '?' (data.py:483-484). "
        "BoltzTraP2's calc_Onsager_coefficients puts it in W/(m K) whenever "
        "sigma is in S/m (bandlib.py:516-528 at 25.3.1). The "
        "schemes record the momentum-relaxation-time BTE method, the adp_imp_pop scattering, "
        "and the boltztrap2 interpolation. Implicit, so not sympy-executable."
    ),
)

compute_carrier_mobility = Operator(
    name="compute_carrier_mobility",
    inputs=(STRUCTURE, STATIC_DIELECTRIC_TENSOR, ELASTIC_CONSTANTS, FREQUENCY_STATE),
    outputs=(CARRIER_MOBILITY,),
    schemes=dict(_TRANSPORT_SCHEMES),
    formula=sp.Eq(_mu_e, _mu_bte(_S_struct, _eps0, _C, _omega)),
    is_executable_in_sympy_override=False,
    description=(
        "Carrier mobility mu = mu^{bte}[Structure, eps_0, C, omega]: the "
        "mobility sigma / (n e) over the amset-interpolated band structure with "
        "the same momentum-relaxation-time scattering, COMPUTED FOR NON-METALS "
        "ONLY. mu^{bte} is opaque over the same four inputs (static dielectric, "
        "full rank-4 elastic tensor, phonon frequencies; deformation potentials "
        "and dense bands deferred); with separate_mobility amset also reports a "
        "per-mechanism breakdown (a resolved-spectrum layer deferred here). The "
        "schemes record the momentum-relaxation-time BTE method, the adp_imp_pop scattering, "
        "and the boltztrap2 interpolation. Implicit, so not sympy-executable."
    ),
)

# compute_electronic_dos: g(E) = sum_nk delta(E - E_nk[Structure, Potential]),
# the electronic density of states from a Kohn-Sham calculation (the band
# eigenvalues, tetrahedron/smearing-binned). Implicit (opaque KS solver +
# BZ integration), like solve_ground_state and compute_band_gap.
_g_E = sp.Symbol("g_E")
_E_dos = sp.Symbol("E")
_ELECTRONIC_DOS_FORMULA = sp.Eq(
    _g_E,
    sp.Function("g_el")(_E_dos, sp.Symbol(r"\mathcal{S}"), sp.Symbol("V")),
)
compute_electronic_dos = Operator(
    name="compute_electronic_dos",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(ELECTRONIC_DOS,),
    formula=_ELECTRONIC_DOS_FORMULA,
    schemes={"method": "ks_dos", "integration": "tetrahedron_or_smearing"},
    is_executable_in_sympy_override=False,
    description=(
        "The electronic density of states g(E) from a Kohn-Sham ground-state "
        "calculation: the band eigenvalues E_nk over the Brillouin zone, "
        "binned in energy by tetrahedron integration or Gaussian smearing. "
        "Implicit (opaque KS eigenvalue solver plus BZ integration), like "
        "solve_ground_state and compute_band_gap. Produces ElectronicDOS, "
        "distinct from the phonon PhononDOS by dimension and axis."
    ),
)


_G_bal = sp.Symbol(r"G_{bal}")
_I_junc = sp.Symbol(r"I_{junc}")
_V_pot = sp.Symbol("V")
_T_elec = sp.Symbol("T")
_V_bias = sp.Symbol(r"V_{bias}")
_G_bal_lb = sp.Function(r"G_{bal}^{LB}")
_I_negf = sp.Function(r"I_{junc}^{NEGF}")

compute_ballistic_conductance = Operator(
    name="compute_ballistic_conductance",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(BALLISTIC_CONDUCTANCE,),
    schemes={"method": "landauer_buttiker", "regime": "zero_bias_coherent"},
    formula=sp.Eq(_G_bal, _G_bal_lb(_S_struct, _V_pot)),
    auxiliary_formulas=(
        r"G_{bal} = \frac{e^2}{h} \sum_{\mathbf{k}_\parallel} w_{\mathbf{k}_\parallel}"
        r"\,\mathrm{Tr}\!\left[t^\dagger(\mathbf{k}_\parallel, E_F)\,t(\mathbf{k}_\parallel, E_F)\right]",
    ),
    is_executable_in_sympy_override=False,
    description=(
        "Zero-bias coherent Landauer-Buttiker ballistic conductance per repeated "
        "transverse supercell G_{bal} = G_{bal}^{LB}[Structure, Potential]: "
        "computed from the open-boundary scattering matrix or equilibrium "
        "Green's function between two semi-infinite periodic leads at the Fermi "
        "level E_F, G_{bal} = (e^2 / h) sum_{k_||} w_{k_||} "
        "Tr[t^dagger(k_||, E_F) t(k_||, E_F)] with sum_{k_||} w_{k_||} = 1 and "
        "the transport axis orthogonal to the transverse cell vectors. Uses the "
        "spin-unambiguous full spin-space trace convention (conductance quantum "
        "G_0 = e^2 / h, preventing factor-of-2 double-counting under spin-orbit "
        "coupling). Implicit (open-boundary quantum scattering / Green's "
        "function solve), so not sympy-executable."
    ),
)

compute_junction_current = Operator(
    name="compute_junction_current",
    inputs=(STRUCTURE, POTENTIAL, TEMPERATURE_STATE),
    outputs=(JUNCTION_CURRENT,),
    parameters=(Parameter(r"V_{bias}", VOLTAGE),),
    schemes={"method": "negf_landauer", "regime": "finite_bias_steady_state"},
    formula=sp.Eq(_I_junc, _I_negf(_S_struct, _V_pot, _T_elec, _V_bias)),
    auxiliary_formulas=(
        r"I_{junc}(V_{bias}) = \frac{e}{h} \int_{-\infty}^{\infty} "
        r"T(E, V_{bias}) \left[f_L(E) - f_R(E)\right] dE",
    ),
    is_executable_in_sympy_override=False,
    description=(
        "Isothermal steady-state finite-bias open-boundary NEGF "
        "Landauer-Buttiker current across a two-terminal junction per "
        "repeated transverse supercell, "
        "I_{junc} = I_{junc}^{NEGF}[Structure, Potential, T, V_{bias}]: "
        "I_{junc}(V_{bias}) = (e / h) integral T(E, V_{bias}) "
        "[f_L(E) - f_R(E)] dE for energy E in joules (equivalently "
        "(e^2 / h) integral T(E, V_{bias}) [f_L(E) - f_R(E)] dE_{eV} for "
        "energy in eV) with self-consistent Hartree and Kohn-Sham potential "
        "under chemical-potential bias V_{bias} = (mu_L - mu_R) / e (in "
        "volts, with positive I_{junc} denoting net electron flow L -> R) "
        "and a single common electrode temperature T_L = T_R = T (excluding "
        "thermoelectric T_L != T_R gradients, which can reverse sign at "
        "positive chemical bias). T(E, V_{bias}) uses the spin-unambiguous "
        "full spin-space trace sum_{k_||} w_{k_||} Tr[Gamma_L G^r Gamma_R G^a] "
        "with sum_{k_||} w_{k_||} = 1. Admissible outputs require "
        "independently evaluated terminal current conservation "
        "|I_L^(in) + I_R^(in)| / max(|I_L^(in)|, |I_R^(in)|, 1 pA) < 1e-3 "
        "(equivalently |I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, "
        "1 pA) < 1e-3 for opposed directed fluxes). Implicit (self-consistent "
        "open-boundary NEGF solve), so not sympy-executable."
    ),
)


EDGES: tuple[Operator, ...] = (
    compute_static_dielectric,
    compute_electronic_dos,
    compute_electronic_conductivity,
    compute_seebeck,
    compute_electronic_thermal_conductivity,
    compute_carrier_mobility,
    compute_ballistic_conductance,
    compute_junction_current,
)
