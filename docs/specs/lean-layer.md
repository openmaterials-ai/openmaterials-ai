# The Lean 4 verification layer

[![Physlib bridge check](https://github.com/openmaterials-ai/openmaterials-ai/actions/workflows/physlib-bridge.yml/badge.svg)](https://github.com/openmaterials-ai/openmaterials-ai/actions/workflows/physlib-bridge.yml)

The map's Lean layer is one lake package, `lean/bridge/`, pinned to one [Physlib](https://github.com/leanprover-community/physlib) revision on Lean 4.35.0. Every node with dimensional content (132 of 137 nodes) is declared as a Physlib seven-base ISQ `Dimension`, and the compiled formula bridges prove conditional theorems about the map's formulas (85 of 134 operators proved: 29 citing Physlib declarations and 56 local over Mathlib).

Reproduce the build locally with:

```bash
cd lean/bridge && lake exe cache get && lake build --wfail
```

CI rebuilds the package on every change to `lean/bridge/` or its generators. Closed-form formulas are not restated as trivial tautologies (concluding `Y*D = N` from `Y = N/D` certifies nothing), so the package holds no such statements.

- Coverage overview: [openmaterials.ai/lean/](https://openmaterials.ai/lean/)
- Formula bridge: [openmaterials.ai/lean/bridge/](https://openmaterials.ai/lean/bridge/)
- Formalization roadmap: [openmaterials.ai/lean/roadmap/](https://openmaterials.ai/lean/roadmap/)
- Hand-reviewed crosswalk: [physlib_crosswalk.json](https://openmaterials.ai/data/physlib_crosswalk.json) — 48 of 137 nodes cite at least one Physlib declaration at the pinned revision (11 with an exact concept match), and each of the remaining 89 carries a proposal for the upstream definition that would cover it. An `exact` label names a concept match, not a proof of model-specific equivalence; where a compiled binding exists, the binding is the proof.

## Compiled Physlib bridges

`omai.formula_bindings` exposes the reviewed bridge metadata from the installed package; `omai.semantics.resolve` attaches it without replacing existing fields. Each record states the scientific identity, formula fingerprint, pinned Physlib declarations, model, units, normalization, hypotheses, and remaining proof obligations, distinguishing source links from compiled bridge theorems.

Compiled bridges citing Physlib declarations cover:

- **Harmonic ensembles:** single-mode F/U/S/C formulas, finite uniform-q molar contractions, temperature representations, signed inviscid pressure, a heterogeneous joint-ensemble product proof for the four molar formulas, and single-mode-sum plus joint-ensemble volumetric heat capacity with positive primitive-cell volume.
- **Thermodynamic responses:** a static-plus-harmonic volume family proves the local constant-pressure identity `Cp - Cv = T V_m alpha_V^2 K_T` (with nonzero-expansion and zero-response compiled examples) and the local thermal Gruneisen identity `Gamma = alpha_V K_T / C_V_vol` (with `Gamma` independently defined as the heat-capacity-weighted mean of mode Gruneisen parameters `gamma_i = -v omega_i'(v) / omega_i(v)` and distinct-mode, negative-expansion, and zero controls).
- **Quasiharmonic producers:** the five QHA producers defined from the Gibbs surface `G(T, p) = inf_V [F + pV]` on a convex volume window (unique equilibrium minimizer, `C_P = -T G_TT` matching the enthalpy derivative and `C_V + T (dV/dT)_p (dS/dV)_T`, expansion, isothermal modulus, and Gruneisen contraction).
- **Crystal lattice dynamics and transport:** using Physlib's crystal structure for sites and translations, the catalog dynamical matrix is Hermitian, has at least three zero modes at Gamma under the acoustic sum rule, folds onto a Born-von Karman supercell whose stability gives `omega^2 >= 0` at commensurate wavevectors, and gives the group velocity `d omega/dq` on a differentiable eigenvector path away from Gamma; the relaxation-time conductivity is positive semidefinite; the phonon DOS obeys its count and second-moment sum rules; the Landauer weight is the Physlib oscillator heat capacity (conductance quantum `pi^2 k_B^2 T / (3h)` at unit transmission).
- **Electronic transport:** Boltzmann coefficients read as Onsager moments of a nonnegative transport window anchored to Physlib's thermoelectric material give nonnegative `kappa_e`, a figure of merit below the Mahan-Sofo bound, and the Sommerfeld Lorenz number for a flat transport distribution.

## Local Mathlib proofs

Formulas that Physlib has no model for carry local proofs over Mathlib, counted separately from Physlib-citing results:

- **Continuum, composites, and cure kinetics:** Voigt elastic moduli (positive for every stable stiffness, exact bulk modulus and shape-relaxed EOS curvature for cubic crystals), Nan and Hasselman-Johnson effective conductivities (reducing to Maxwell-Garnett for spheres), spheroid depolarization factor, participation ratio, and Kamal-Sourour and DiBenedetto cure relations.
- **Analog devices and transport:** drift-law uniqueness, thermionic barrier bias, retention relaxation, ramp set voltage, programming-error floor, pulse energy, series conductance, weighted Arrhenius fit, and Nernst-Einstein conduction.
- **Stability and CALPHAD:** interpreted definitions for energy above the hull (reference-independent), adsorption and intercalation energies (offset-invariant iff atom-balanced), average voltage as mean OCV, slab surface and grain-boundary energies (thickness-independent only with a consistent bulk reference), binary equilibrium Gibbs energy (convex envelope, concave in T), common tangent, lever rule, and unique unary/congruent transition temperature.
- **Atomistic and cell derivatives:** translation invariance implies zero net force and FC2/FC3 acoustic sum rules; planar rotation invariance implies zero torque (isolated molecules); central-difference FC error `M h^2 / 6`; cell-energy rotation invariance balances compressive-positive stress and yields major and minor elastic-constant symmetries at a stress-free reference (with a St Venant-Kirchhoff witness); local minimum with positive masses implies `n_imaginary = 0` and zero-mode translations. (The catalog's mode Gruneisen formula carries the Maradudin-Fein contraction; no theorem yet relates it to the derivative definition.)
- **Dielectric, mobility, MD, and phonon scattering:** carrier mobility bounded by Matthiessen combination; unique Fermi level of a finite level set; static dielectric tensor (PSD ionic term and generalized Lyddane-Sachs-Teller relation); MSD as Green-Kubo VACF sum; trapezoid Green-Kubo as Einstein-Helfand estimator; FFT heat-current autocorrelation; VACF spectrum as Lorentzians tending to the harmonic delta sum; isotope linewidth bounds; three-phonon linewidth nonnegativity for exchange-symmetric `|V_3|^2` and even monotone-decreasing smearing (and a counterexample for non-monotone kernels); boundary-limited mean free displacement bounded by `L`; direct linearized BTE Chaput collision matrix symmetry, RTA limit `F = v / (2 Gamma)`, and positive semidefinite conductivity under exact energy conservation.

## Catalog defects exposed by formalization

Formalization surfaced six catalog defects that have since been corrected:

- Non-analytic correction updated to the contracted Gonze-Lee form whose `q -> 0` limit matches Lyddane-Sachs-Teller.
- Linearized-BTE collision matrix corrected to Chaput's symmetric weighting with the right RTA limit.
- Cumulative conductivity description clarified as a distribution only for nonnegative modal contributions (a machine-checked three-mode counterexample shows LBTE partial sums are not necessarily monotone).
- Reaction-energy formula updated to weight each formula-unit coefficient by atoms per formula unit so balanced reactions are reference-independent.
- Mode Gruneisen formula updated to the Maradudin-Fein contraction.
- Molecular-dynamics heat-current formula updated to the per-atom virial form (origin-independent under periodic boundaries; no theorem covers it yet).

## Reverse lookup and scope limits

The map's Physlib navigator and the Python APIs `formula_bindings_for_physlib(declaration=..., module=...)` and `physlib_declaration_index()` expose bidirectional references between OMAI elements and upstream Physlib declarations. Coverage separates formula outputs, standalone quantity interpretations, and associated inputs; reverse lookup does not assert a mathematical inverse.

**Scope limit:** These proofs cover dimensions and mathematical model properties. They do **not** verify numerical implementations (phonopy, phono3py, kALDo, GPUMD, LAMMPS, BoltzTraP2, amset, pymatgen, pycalphad, or others) or justify converting arbitrary tensors to scalars.
