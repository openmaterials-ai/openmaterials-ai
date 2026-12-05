r"""Operators (edges) of the DFT ground-state domain.

Twelve edges, all implicit (is_executable_in_sympy_override=False): the
Kohn-Sham SCF solve, the two response derivatives (Hellmann-Feynman forces,
cell stress) a DFT engine reports alongside the energy, the
finite-displacement route from Forces to the second-order force constants
(Pattern C alternative producer, knitting the ground-state tier into the
thermal-transport chain), the spin-polarized per-site magnetic moments
(added 2026-07-09 from the pymatgen scan, the same (Structure, Potential)
signature as the SCF solve), and the electronic band gap (added 2026-07-09
from the atomate2/VASP scan, the same (Structure, Potential) signature: one
more response read off a band-structure run), and the three held-out errors
of a fitted potential against the reference labels TotalEnergy, Forces and
Stress (compute_potential_{energy,force,virial}_fit_error, one label each),
and the static-lattice cubic lattice parameter a variable-cell relaxation
reaches (relax_cubic_lattice_parameter, added 2026-11-20, the same
(Structure, Potential) signature as the SCF solve). Added 2026-12-05: the
energy of a fitted potential evaluated at a structure
(evaluate_potential_energy, method mlip_inference, the machine-learned
counterpart of the SCF solve, so a fitted-potential energy never claims a
Kohn-Sham SCF), and the static-lattice volume per atom of a variable-cell
relaxation (relax_volume_per_atom). The relaxation edges name no electronic
method: a^{relax} and v^{relax}_{at} hold for any Potential, DFT or fitted.

Symbol choices are deliberately distinct from the thermal domain's globals to
avoid collisions in the shared dimension / vocabulary registries: E_{tot} and
E_{KS} for the energy, \mathcal{S} for the structure, V for the potential
argument, F^{at} / R^{at} for the atomic forces and positions, \sigma /
\varepsilon^{str} for the stress and strain. V_{cell} is the existing global
cell-volume symbol (already VOLUME in the dimension registry).
"""
from __future__ import annotations

import sympy as sp

from omai.operator.operator import Operator
from omai.dft_ground_state.operator.nodes import (
    BAND_GAP,
    CUBIC_LATTICE_PARAMETER,
    FORCES,
    MAGNETIC_MOMENT_STATE,
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
    STRESS,
    STRUCTURE,
    TOTAL_ENERGY,
    VOLUME_PER_ATOM,
)
from omai.thermal_transport.operator.nodes import FORCE_CONSTANTS_2, POTENTIAL


# ---------------------------------------------------------------------------
# Symbols used by the formulas below.
# ---------------------------------------------------------------------------

_E_tot = sp.Symbol("E_{tot}")
_E_KS = sp.Function("E_{KS}")
_S = sp.Symbol(r"\mathcal{S}")
_V_sym = sp.Symbol("V")
_F_at = sp.IndexedBase(r"F^{at}")
_R_at = sp.IndexedBase(r"R^{at}")
_sigma = sp.IndexedBase(r"\sigma")
_eps_str = sp.IndexedBase(r"\varepsilon^{str}")
_V_cell = sp.Symbol("V_{cell}", positive=True)
_i, _alpha, _beta = sp.symbols(r"i \alpha \beta", integer=True)
_j = sp.Symbol("j", integer=True)
_R = sp.Symbol(r"\mathbf{R}")
_Phi2 = sp.IndexedBase(r"\Phi^{(2)}")
# Displacement / displaced-force labels, matching the thermal FC2 formula's
# schematic convention (u_i(0) is a registered global constant there).
_F_jR = sp.Symbol("F_j(R)")
_u_i0 = sp.Symbol("u_i(0)")
# Per-site magnetic moment (m^{spin}, NOT bare m: that is the thermal
# domain's registered atomic mass) and the opaque spin-polarized ground-state
# functional producing it.
_m_spin = sp.IndexedBase(r"m^{spin}")
_m_KS = sp.Function(r"m^{KS}")
# Electronic band gap (E_{gap}) and the opaque band-structure functional that
# produces it, the same (S, V) signature as the SCF solve.
_E_gap = sp.Symbol("E_{gap}")
_E_gap_KS = sp.Function(r"E^{gap}_{KS}")
# Held-out RMSEs of a fitted potential (energy, force, virial) and the opaque
# RMSE functional over the held-out set. N is the atom count (the thermal
# domain's AtomCount symbol, a registered constant), so the per-atom energy and
# virial edges draw the AtomCount link and the virial edge the CellVolume link.
_eps_E = sp.Symbol(r"\epsilon_E")
_eps_F = sp.Symbol(r"\epsilon_F")
_eps_W = sp.Symbol(r"\epsilon_W")
_rmse = sp.Function(r"\epsilon^{rmse}")
_N = sp.Symbol("N", positive=True, integer=True)
# Cubic lattice parameter (a_{\mathrm{lat}}: bare a is the thermal domain's
# registered dimensionless symbol, and a_0 reads as the Bohr radius) and the
# opaque variable-cell relaxation producing it.
_a_lat = sp.Symbol(r"a_{\mathrm{lat}}")
_a_relax = sp.Function(r"a^{relax}")
# Energy of a fitted (machine-learned) potential at a structure, and the
# static-lattice volume per atom (v_{\mathrm{at}}: bare V is the potential
# argument and V_{cell} the global cell volume) with its opaque relaxation.
_E_MLIP = sp.Function(r"E_{MLIP}")
_v_at = sp.Symbol(r"v_{\mathrm{at}}")
_v_relax = sp.Function(r"v^{relax}_{\mathrm{at}}")


# ---------------------------------------------------------------------------
# Operators.
# ---------------------------------------------------------------------------

solve_ground_state = Operator(
    name="solve_ground_state",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(TOTAL_ENERGY,),
    schemes={"method": "kohn_sham_scf"},
    formula=sp.Eq(_E_tot, _E_KS(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Kohn-Sham self-consistent minimization: E_tot = E_KS[S, V], the "
        "converged SCF total energy of the Structure S under the Potential V. "
        "Implicit (an external SCF solve), so not sympy-executable. The "
        "Potential is the existing source node; for a DFT run its provenance "
        "is the pseudopotential + XC functional + plane-wave cutoffs, exactly "
        "as the QE representation records."
    ),
)

compute_forces_hf = Operator(
    name="compute_forces_hf",
    inputs=(TOTAL_ENERGY, STRUCTURE),
    outputs=(FORCES,),
    formula=sp.Eq(_F_at[_i, _alpha], -sp.Derivative(_E_tot, _R_at[_i, _alpha])),
    is_executable_in_sympy_override=False,
    description=(
        "Forces F^{at}_{i,alpha} = -dE_tot/dR^{at}_{i,alpha}: the derivative "
        "of the total energy with respect to atomic positions. In a Kohn-Sham "
        "code it is the Hellmann-Feynman force on the SCF functional, and in a "
        "pseudopotential plane-wave code the bare Hellmann-Feynman term "
        "carries Pulay / non-local corrections; QE reports the corrected "
        "total. Under a fitted potential it is the gradient of the fitted "
        "energy (evaluate_potential_energy), by analytic or automatic "
        "differentiation. "
        "Implicit, so not sympy-executable."
    ),
)

compute_stress_cell = Operator(
    name="compute_stress_cell",
    inputs=(TOTAL_ENERGY, STRUCTURE),
    outputs=(STRESS,),
    formula=sp.Eq(
        _sigma[_alpha, _beta],
        -(1 / _V_cell) * sp.Derivative(_E_tot, _eps_str[_alpha, _beta]),
    ),
    is_executable_in_sympy_override=False,
    description=(
        "Cell stress sigma_{alpha,beta} = -(1/V_cell) dE_tot/d(strain)_"
        "{alpha,beta}: the derivative of the ground-state total energy with "
        "respect to a homogeneous strain, normalized by the cell volume. QE "
        "prints it in Ry/bohr^3 and kbar; a positive value is compressive "
        "(pressure convention). Implicit, so not sympy-executable."
    ),
)

compute_fc2_finite_displacement = Operator(
    name="compute_fc2_finite_displacement",
    inputs=(FORCES, STRUCTURE),
    outputs=(FORCE_CONSTANTS_2,),
    schemes={"fc_method": "finite_displacement"},
    formula=sp.Eq(_Phi2[_i, _j, _R], -sp.Derivative(_F_jR, _u_i0)),
    is_executable_in_sympy_override=False,
    description=(
        "Second-order force constants from finite displacements of the "
        "forces: Phi2_{ij}(R) = -dF_j(R)/du_i(0), evaluated by displacing "
        "atom i and reading the force response on atom j (the "
        "phonopy-consuming-pw.x-forces workflow the Si cross-check "
        "exercised). The Forces input stands for the family of displaced-"
        "configuration force evaluations, the same family-of-values "
        "convention fit_arrhenius uses for D(T). Pattern C: an alternative "
        "producer of ForceConstants[order=2] alongside "
        "compute_force_constants[order=2] (the direct potential-derivative "
        "route); downstream consumers are unaware which route fired. "
        "Implicit (a finite-difference estimator), so not sympy-executable."
    ),
)

compute_magnetic_moments = Operator(
    name="compute_magnetic_moments",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(MAGNETIC_MOMENT_STATE,),
    schemes={"method": "spin_polarized_scf"},
    formula=sp.Eq(_m_spin[_i], _m_KS(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Per-site magnetic moments m^{spin}_i = m^{KS}[S, V]: the "
        "site-projected spin density of the converged spin-polarized "
        "Kohn-Sham ground state of Structure S under Potential V, a "
        "ground-state output alongside the energy, forces, and stress (the "
        "same (S, V) signature as solve_ground_state, one more response of "
        "the same solve). Implicit (an external spin-polarized SCF), so not "
        "sympy-executable. In Bohr magnetons; the site-projection scheme "
        "(integration sphere / Wigner-Seitz cell) is a representation-level "
        "discretization, and the FM/AFM/FiM/NM ordering label is a "
        "downstream classification over these moments, not part of the node."
    ),
)

compute_band_gap = Operator(
    name="compute_band_gap",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(BAND_GAP,),
    schemes={"quantity": "ks_gap"},
    formula=sp.Eq(_E_gap, _E_gap_KS(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Electronic band gap E_gap = E^gap_KS[S, V]: the Kohn-Sham "
        "eigenvalue gap (valence-band maximum to conduction-band minimum) of "
        "the Structure S under the Potential V, read from a band-structure "
        "run. The scheme records quantity=ks_gap: this is the KS gap, opaque "
        "like solve_ground_state (an external band-structure solve reading "
        "the eigenvalues), so not sympy-executable. It is NOT the fundamental "
        "quasiparticle gap (they differ by the derivative discontinuity), and "
        "it is strongly exchange-correlation-functional dependent, so two "
        "runs differing in the functional realize different Potentials and "
        "different gaps, exactly as for the energy."
    ),
)

relax_cubic_lattice_parameter = Operator(
    name="relax_cubic_lattice_parameter",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(CUBIC_LATTICE_PARAMETER,),
    schemes={"method": "variable_cell_relaxation"},
    formula=sp.Eq(_a_lat, _a_relax(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Static-lattice cubic lattice parameter a_lat = a^relax[S, V]: "
        "the conventional cubic edge of the cell at which a variable-cell "
        "relaxation of the Structure S under the Potential V stops, with the "
        "forces and the stress relaxed to the run's thresholds at the target "
        "pressure P the conditions carry (0 unless stated). The nuclei are at "
        "rest, so no zero-point motion and no thermal expansion enter. A "
        "code that symmetrizes forces and stress keeps the symmetry "
        "operations it uses, so the result is a stationary point of the "
        "enthalpy E_tot + P V within that symmetry and need not be a "
        "minimum: a cubic cell that a lower symmetry would lower in enthalpy "
        "still stops cubic. A value is recorded only when the relaxation "
        "converged and the final structure is cubic by a symmetry analysis "
        "at a stated tolerance. The conventional cell is taken from that "
        "analysis, a_lat = (V_cell N_conv / N_cell)^(1/3) with N_conv and "
        "N_cell the atom counts of the conventional and the relaxed cell, so a "
        "supercell gives the same a_lat as its primitive cell. The Potential "
        "may be a DFT setup or a fitted potential: the relaxation names no "
        "electronic method. The same (S, V) signature as "
        "solve_ground_state. Opaque (an external relaxation), so not "
        "sympy-executable, and the dimensional gate skips it."
    ),
)

relax_volume_per_atom = Operator(
    name="relax_volume_per_atom",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(VOLUME_PER_ATOM,),
    schemes={"method": "variable_cell_relaxation"},
    formula=sp.Eq(_v_at, _v_relax(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Static-lattice volume per atom v_at = v^relax_at[S, V]: the volume "
        "of the cell at which a variable-cell relaxation of the Structure S "
        "under the Potential V stops, over its atom count, with the forces "
        "and the stress relaxed to the run's thresholds at the target "
        "pressure P the conditions carry (0 unless stated). The nuclei are at "
        "rest, so no zero-point motion and no thermal expansion enter. The "
        "result is a stationary point of the enthalpy E_tot + P V within the "
        "symmetry the run keeps, and need not be a minimum. A value is "
        "recorded only when the relaxation converged, and only when the cell "
        "was free to change: a relaxation of the atoms at fixed cell returns "
        "the staged volume and records none. Any crystal symmetry, any cell. "
        "The Potential may be a DFT setup or a fitted potential. The same "
        "(S, V) signature as relax_cubic_lattice_parameter. Opaque (an "
        "external relaxation), so not sympy-executable, and the dimensional "
        "gate skips it."
    ),
)

evaluate_potential_energy = Operator(
    name="evaluate_potential_energy",
    inputs=(STRUCTURE, POTENTIAL),
    outputs=(TOTAL_ENERGY,),
    schemes={"method": "mlip_inference"},
    formula=sp.Eq(_E_tot, _E_MLIP(_S, _V_sym)),
    is_executable_in_sympy_override=False,
    description=(
        "Energy of a fitted potential E_tot = E_MLIP[S, V]: one evaluation of "
        "a machine-learned interatomic potential V at the Structure S, with no "
        "electronic self-consistency. It is the fitted counterpart of "
        "solve_ground_state, kept on its own edge so that a fitted-potential "
        "energy never claims a Kohn-Sham SCF. The energy zero is set by the "
        "model's training references (the functional, the code and any "
        "corrections of its training labels), so values on this edge compare "
        "only between runs of one model, as energy differences, and never "
        "with solve_ground_state energies or with corrected database "
        "energies. Forces and stress follow from the same evaluation through "
        "compute_forces_hf and compute_stress_cell. Opaque (a trained "
        "network), so not sympy-executable, and the dimensional gate skips "
        "it."
    ),
)

_FIT_EDGE_NOTE = (
    "stands for the family of reference labels over the held-out structures "
    "(the family-of-values convention of compute_fc2_finite_displacement), "
    "each value carrying its structure in its conditions; the Potential input "
    "is the fitted model, evaluated on the same structures. Held-out means "
    "not in the training set; the training-set error is a different "
    "quantity and is not this edge. An "
    "opaque functional over the held-out set, so not sympy-executable; the "
    "dimensional gate skips it."
)

compute_potential_energy_fit_error = Operator(
    name="compute_potential_energy_fit_error",
    inputs=(POTENTIAL, TOTAL_ENERGY),
    outputs=(POTENTIAL_ENERGY_FIT_ERROR,),
    formula=sp.Eq(_eps_E, _rmse(_V_sym, _E_tot, _N)),
    is_executable_in_sympy_override=False,
    description=(
        "Energy RMSE of a fitted potential on held-out labels: epsilon_E = "
        "epsilon^{rmse}[V, E_tot, N], the root-mean-square over the held-out "
        "structures of (E_V - E_tot)/N, with E_V the energy evaluated with "
        "the Potential V, E_tot the reference TotalEnergy and N the atom "
        "count. Raw RMSE: no per-atom offset is removed. TotalEnergy "
        + _FIT_EDGE_NOTE
    ),
)

compute_potential_force_fit_error = Operator(
    name="compute_potential_force_fit_error",
    inputs=(POTENTIAL, FORCES),
    outputs=(POTENTIAL_FORCE_FIT_ERROR,),
    formula=sp.Eq(_eps_F, _rmse(_V_sym, _F_at[_i, _alpha])),
    is_executable_in_sympy_override=False,
    description=(
        "Force RMSE of a fitted potential on held-out labels: epsilon_F = "
        "epsilon^{rmse}[V, F^{at}], the root-mean-square over every Cartesian "
        "component of every atom of the held-out structures of the difference "
        "between the force evaluated with the Potential V and the reference "
        "Forces F^{at}. Raw RMSE on held-out labels. Forces " + _FIT_EDGE_NOTE
    ),
)

compute_potential_virial_fit_error = Operator(
    name="compute_potential_virial_fit_error",
    inputs=(POTENTIAL, STRESS),
    outputs=(POTENTIAL_VIRIAL_FIT_ERROR,),
    formula=sp.Eq(_eps_W, _rmse(_V_sym, _sigma[_alpha, _beta], _V_cell, _N)),
    is_executable_in_sympy_override=False,
    description=(
        "Virial RMSE of a fitted potential on held-out labels: epsilon_W = "
        "epsilon^{rmse}[V, sigma, V_cell, N], the root-mean-square over the "
        "six independent components of the held-out structures that carry a "
        "reference stress of (W_V - W)/N, with W_V the virial evaluated with "
        "the Potential V, W = V_cell sigma the reference virial from the "
        "reference Stress sigma (pressure convention), V_cell the cell volume "
        "and N the atom count. Raw RMSE on held-out labels. Stress "
        + _FIT_EDGE_NOTE
    ),
)

EDGES: tuple[Operator, ...] = (
    solve_ground_state,
    compute_forces_hf,
    compute_stress_cell,
    compute_fc2_finite_displacement,
    compute_magnetic_moments,
    compute_band_gap,
    compute_potential_energy_fit_error,
    compute_potential_force_fit_error,
    compute_potential_virial_fit_error,
    relax_cubic_lattice_parameter,
    relax_volume_per_atom,
    evaluate_potential_energy,
)
