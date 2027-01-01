"""Protocol registries: the controlled vocabularies that enter content hashes.

Kernel P2 makes a node's identity a content hash over its quantity tag, field
signatures (dimension + index-kind signature), gauge class, and labels; an
edge's identity adds the formula fingerprint and the schemes. Every *string*
that enters such a hash must be drawn from a controlled, versioned registry
rather than a free-form value, so that two contributors converge by mapping to
the same registered token and cross-domain identity is meaningful (a `qpoint`
means the same kind in every domain). This module holds the four registries:

  INDEX_KINDS   index NAME -> index KIND (atom, cartesian, qpoint, ...).
  QUANTITY_TAGS curated quantity tag -> one-line description.
  GAUGE_GROUPS  gauge-group identifier -> description (ascii, six in use).
  LABEL_KEYS    semantic label key -> frozenset of allowed values.

See docs/superpowers/specs/2026-07-06-map-kernel-design.md, "Resolved
decisions" #1 and #3.
"""
from __future__ import annotations

import re


# --------------------------------------------------------------------------
# Index kinds
# --------------------------------------------------------------------------
# Every index NAME used by any Field on the map maps to its KIND. Kinds carry
# the gauge / symmetry semantics the product assigns to indices; the tuple of
# kinds (not names) is what enters node identity, so a `q` in one domain and a
# `q` in another share identity iff they share the kind `qpoint`.
INDEX_KINDS: dict[str, str] = {
    "i": "atom",
    "j": "atom",
    "k": "atom",
    "alpha": "cartesian",
    "beta": "cartesian",
    # gamma, delta: the third and fourth Cartesian legs of the rank-4 elastic
    # stiffness tensor C_{alpha,beta,gamma,delta}. Same kind as alpha/beta.
    "gamma": "cartesian",
    "delta": "cartesian",
    "q": "qpoint",
    "nu": "branch",
    "R": "lattice_vector",
    "R'": "lattice_vector",
    "t": "timestep",
    "tau": "lag",
    "omega": "omega_bin",
    "E_dos": "energy_bin",
    "omega_bin": "omega_bin",
    "mfp_bin": "mfp_bin",
    # CALPHAD (thermochemistry) axes. `c` is the species/component axis of the
    # chemical potentials (one MU per non-vacancy component); `p` is the phase
    # axis of the equilibrium assemblage (one NP per stable phase). New kinds:
    # neither the atom, cartesian, qpoint, nor branch axes carry the
    # component / phase semantics of a Gibbs-minimization output.
    "c": "component",
    "p": "phase",
    # The molecular normal-mode axis: the 3N-6 (or 3N-5) discrete vibrational
    # modes of a finite molecule, indexed by mode number. The map's FIRST
    # non-periodic frequency axis: a molecule has NO qpoint and NO phonon branch
    # (no Brillouin zone, only the gamma point), so the (q, nu) = (qpoint, branch)
    # signature of the periodic Frequency node does not fit. A distinct kind so a
    # molecular normal-mode index never aliases a phonon (q, nu) axis. Registered
    # for the ORCA / sella molecular vibrational frequencies; the MolecularFrequency
    # node that will carry it is deferred this slice (minting it means deciding the
    # imaginary-mode convention), so no field uses `m` yet.
    "m": "mode",
}


def index_kind_signature(indices: tuple[str, ...]) -> tuple[str, ...]:
    """Map a Field's index names to their registered kinds.

    Raises KeyError naming the offending index if a name is unregistered.
    """
    out = []
    for name in indices:
        try:
            out.append(INDEX_KINDS[name])
        except KeyError:
            raise KeyError(f"unregistered index name {name!r}") from None
    return tuple(out)


# --------------------------------------------------------------------------
# Quantity tags
# --------------------------------------------------------------------------
# The curated identifier that carries a quantity's semantic distinction. Pure
# type-content identity false-merges seven real pairs on today's map
# (Entropy=HeatCapacity, Potential=Structure, BareDM=DM, Gruneisen=PhaseSpace,
# and the free-energy / molar pairs); the tag is what keeps same-typed distinct
# quantities apart. Derived from a node's name by `quantity_tag_for`; every
# derived tag must be a registered key here, each with a real one-line
# description (written from the node descriptions in nodes.py).
QUANTITY_TAGS: dict[str, str] = {
    "potential": "Born-Oppenheimer potential of the material (opaque in Phase 1).",
    "structure": "Atomic structure: cell, species, and positions (opaque in Phase 1).",
    "total_energy": "DFT total energy of the converged Kohn-Sham ground state, per simulation cell.",
    "forces": "Per-atom Hellmann-Feynman forces on the nuclei in the ground state.",
    "stress": "Cell-averaged macroscopic stress tensor of the ground state (pressure convention).",
    "elastic_constants": "Rank-4 Cartesian elastic stiffness tensor C_{alpha,beta,gamma,delta}, the second strain derivative of the energy density (Voigt 6x6 is a representation packing).",
    "bulk_modulus": "Isotropic bulk modulus K, the Voigt average resistance to uniform (hydrostatic) compression from the elastic tensor.",
    "shear_modulus": "Isotropic shear modulus G, the Voigt average resistance to shape-changing (shear) deformation from the elastic tensor.",
    "youngs_modulus": "Isotropic Young's modulus E_Y = 9KG/(3K+G), the uniaxial stiffness contracted from the bulk and shear moduli.",
    "poisson_ratio": "Isotropic Poisson ratio nu = (3K-2G)/(2(3K+G)), the dimensionless transverse-contraction ratio from the bulk and shear moduli.",
    "formation_energy": "Formation energy per atom relative to elemental reference phases (intensive, eV/atom; distinct from the per-cell total energy).",
    "energy_above_hull": "Per-atom distance above the convex hull of formation energies; zero means thermodynamically stable.",
    "surface_energy": "Surface energy per unit area of a crystal facet, from the slab-bulk energy difference over twice the slab area.",
    "grain_boundary_energy": "Excess energy per unit boundary area of a crystalline grain boundary (gamma_GB), from the CSL-slab-minus-bulk energy difference over twice the boundary area; the sibling of surface_energy, same energy-per-area dimension, the boundary configuration (Sigma, tilt, axis, GB plane) in conditions.",
    "adsorption_energy": "Adsorption energy of an adsorbate on a surface, the adslab-minus-slab-minus-adsorbate energy difference per configuration (eV).",
    "voltage": "Average intercalation (open-circuit) voltage: the Nernst energy difference over the transferred charge.",
    "magnetic_moment": "Per-site magnetic moment of the spin-polarized ground state, in Bohr magnetons.",
    "band_gap": "Electronic band gap of the ground state, the Kohn-Sham eigenvalue gap (eV).",
    "electronic_dos": "Electronic density of states g(E) = sum_nk delta(E - E_nk): a 1-D array of states per unit energy, binned in electron energy E. EMPHATICALLY NOT the PhononDOS g(omega): different physics, different axis (electron energy E in eV vs phonon frequency omega in THz), and a different dimension (inverse energy vs inverse frequency); kept apart by the electronic_dos quantity tag and the distinct dimension. Gauge-invariant (a spectral density over Kohn-Sham eigenvalues).",
    "pressure": "Mechanical pressure P = trace(stress)/3, positive under compression (the stress pressure convention).",
    "temperature": "Thermodynamic temperature at which the calculation is evaluated.",
    "force_constants": "Real-space interatomic force constants (harmonic or higher order).",
    "born_charges": "Per-atom Born effective-charge tensors driving the LO-TO splitting.",
    "dielectric_tensor": "Macroscopic electronic dielectric tensor at infinite frequency.",
    "bare_dynamical_matrix": "Analytic Bloch sum of the force constants, before any non-analytic correction.",
    "dynamical_matrix": "Dynamical matrix D(q) whose eigenvalues are the squared phonon frequencies.",
    "frequency": "Per-mode phonon angular frequencies omega_qnu.",
    "eigenvectors": "Per-mode eigenvectors of the dynamical matrix (phase / degenerate-subspace gauge).",
    "group_velocity": "Per-mode phonon group velocities from the dispersion gradient.",
    "heat_capacity": "Per-mode harmonic mode heat capacity c_qnu(T).",
    "volumetric_heat_capacity": "Total harmonic heat capacity per unit volume at temperature T.",
    "molar_heat_capacity": "Harmonic heat capacity per mole of primitive unit cells at temperature T.",
    "helmholtz_free_energy": "Per-mode Helmholtz free energy including the zero-point term.",
    "entropy": "Per-mode harmonic vibrational entropy s_qnu(T).",
    "internal_energy": "Per-mode internal energy (zero-point plus thermal occupation).",
    "molar_helmholtz_free_energy": "Helmholtz free energy per mole of primitive unit cells at temperature T.",
    "molar_entropy": "Vibrational entropy per mole of primitive unit cells at temperature T.",
    "molar_internal_energy": "Internal energy per mole of primitive unit cells at temperature T.",
    "linewidth": "Per-mode phonon linewidth Gamma_qnu for a given scattering channel.",
    "isotope_abundances": "Per-atom isotopic mass-variance factor g_i (Tamura model input).",
    "phonon_dos": "Phonon density of states g(omega) binned over frequency.",
    "gruneisen": "Mode Grueneisen parameters quantifying anharmonic volume dependence.",
    "phase_space3_phonon": "Three-phonon kinematic phase space available for scattering per mode.",
    "mean_free_displacement": "Per-mode mean free displacement F entering the BTE conductivity.",
    "thermal_conductivity": "Lattice thermal conductivity tensor kappa (BTE, Wigner, QHGK, or MD route).",
    "phonon_transmission": "Per-frequency transmission function T(nu) of a lead/junction system, the dimensionless probability a phonon transmits through a device between two semi-infinite periodic leads; the observable every coherent-transport (Landauer) method shares, the coherent-transport analogue of the BTE Linewidth.",
    "thermal_conductance": "Landauer thermal conductance G(T) of a lead/junction system, the ballistic coherent heat conductance from the phonon transmission; power per temperature (W/K), a conductance NOT the per-length thermal_conductivity, kept apart by this own tag and dimension.",
    "cumulative_kappa": "Cumulative thermal conductivity distributed over frequency or mean free path.",
    "trajectory": "Per-atom MD positions and velocities sampled at each timestep.",
    "heat_current": "Instantaneous MD heat-current vector J(t).",
    "heat_current_acf": "Time-correlation tensor of the MD heat current (Green-Kubo integrand).",
    "velocity_autocorrelation": "Atom-and-time-averaged velocity autocorrelation function.",
    "mean_squared_displacement": "Atom-and-time-averaged mean squared displacement (diffusion probe).",
    "diffusivity": "Self-diffusion coefficient from the Einstein relation.",
    "participation_ratio": "Per-mode Bell/Dean inverse participation ratio PR_qnu = 1/(N_atoms sum_i a_i^2) with a_i the cartesian-summed squared eigenvector amplitude on atom i; dimensionless, range 1/N (localized) to 1 (extended); the harmonic-side localization diagnostic of the amorphous/QHGK branch (Phys. Rev. B 53, 11469).",
    "modal_diffusivity": "Per-mode heat-mode diffusivity D_qnu of the QHGK / Allen-Feldman picture (mm^2/s, L^2 T^-1), the mode-resolved decomposition of kappa_QHGK from the flux-operator overlap. Shares the L^2 T^-1 dimension with the mass-transport diffusivity but is a DIFFERENT quantity (per-mode heat vs scalar Einstein mass diffusion), kept apart by this own tag and name.",
    "electrical_conductivity": "Electrical conductivity from a carrier flux; the ionic (Nernst-Einstein) carrier is a tracer-diffusivity conductivity, the electronic carrier the amset sibling (kept apart by the carrier label).",
    "configurational_energy": "Lattice-model (cluster-expansion) energy of a configuration on a fixed lattice; a fitted-Hamiltonian energy, distinct from a relaxed-structure DFT/MLIP total energy.",
    "reaction_energy": "Stoichiometric reaction energy of a balanced solid-state reaction, combined from the per-atom formation energies of reactants and products.",
    "activation_energy": "Arrhenius activation energy from the temperature dependence of diffusivity.",
    "carrier_density": "Mobile-carrier number density n_c (mobile species count over cell volume); the L^-3 Nernst-Einstein input that makes the ionic conductivity executable (sigma = n_c z^2 e^2 D / (k_B T)).",
    "cell_volume": "Volume of the primitive unit cell (promoted parameter).",
    "atomic_mass": "Per-atom masses (promoted parameter).",
    "atom_count": "Number of atoms in the cell (promoted parameter).",
    "assessed_database": "The CALPHAD TDB: the frozen human-assessed Gibbs-energy model set (lattice stabilities plus excess parameters); the thermochemistry input artifact, the CALPHAD analog of Potential.",
    "molar_gibbs_energy": "Assessed molar Gibbs energy of a phase or equilibrium assemblage, per mole of atoms at constant pressure, SER reference (distinct from the phonon-side per-cell Helmholtz molar node).",
    "molar_enthalpy": "Assessed molar enthalpy H_m = G - T dG/dT, per mole of atoms at constant pressure, SER reference.",
    "chemical_potential": "Equilibrium partial molar Gibbs energy per component: the common-tangent hyperplane of the Gibbs minimization.",
    "phase_fraction": "Equilibrium molar amount (fraction) of each stable phase in the assemblage (the lever rule), dimensionless.",
    "transition_temperature": "Computed phase-transition temperature (liquidus / solidus / solvus / invariant point), an equilibrium output distinct from the input Temperature.",
    "calphad_molar_entropy": "Assessed constant-P molar entropy S_m = -dG_m/dT of a phase, per mole of atoms, SER reference (the entropy factor of the executable Gibbs identity G_m = H_m - T S_m); distinct from the phonon-side molar_entropy (constant-V, per mole of primitive cells).",
    "seebeck_coefficient": "Seebeck (thermopower) coefficient S from the ab-initio scattering transport tensor; V/K, sign carries the carrier type.",
    "electronic_thermal_conductivity": "Electronic contribution to the thermal conductivity kappa_e from carrier transport; W/(m K), the additive electronic partner of the lattice thermal_conductivity (kappa_total = lattice + electronic), kept apart by an own tag.",
    "carrier_mobility": "Charge-carrier mobility mu from the ab-initio scattering transport; m^2/(V s), computed for non-metals only.",
    "ballistic_conductance": "Zero-bias coherent Landauer-Buttiker ballistic electrical conductance per repeated transverse supercell G = (e^2 / h) sum_{k_||} w_{k_||} Tr[t^dagger(k_||, E_F) t(k_||, E_F)] under the spin-unambiguous trace convention; CONDUCTANCE (siemens). Distinct from bulk electrical_conductivity (S/m), device-level conductance_state, and phonon thermal_conductance (W/K).",
    "junction_current": "Steady-state finite-bias open-boundary NEGF Landauer-Buttiker electrical current across a two-terminal junction I(V) = (e / h) integral T(E, V) [f_L(E) - f_R(E)] dE at explicit electrode bias V (mu_L - mu_R = eV) and temperatures, requiring terminal current conservation |I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3 (equivalently |I_L^(in) + I_R^(in)| / max(|I_L^(in)|, |I_R^(in)|, 1 pA) < 1e-3 for inward fluxes, or |I_L - I_R| / max(|I_L|, |I_R|, 1 pA) < 1e-3 only when I_L and I_R are co-oriented along L -> R, with the 1 pA floor applied after spin normalization); CURRENT (ampere).",
    "static_dielectric_tensor": "Static (zero-frequency) macroscopic dielectric tensor eps_0 = eps_inf + ionic contribution; distinct from the high-frequency electronic dielectric_tensor eps_inf.",
    "qha_gibbs_energy": "Quasi-harmonic Gibbs energy G(V,T) at constant pressure from the QHA F(V,T) surface minimized over volume plus pV, per mole of the phonopy cell (phonon-gas + EOS producer); distinct from the CALPHAD molar_gibbs_energy (per mole of atoms, assessed) and the constant-volume molar_helmholtz_free_energy.",
    "thermal_expansion": "Volumetric thermal expansion coefficient alpha(T) = (1/V)(dV/dT)_P from the temperature dependence of the QHA equilibrium volume; 1/K.",
    "heat_capacity_constant_p": "Constant-pressure molar heat capacity C_P(T) along the QHA equilibrium path, per mole of the phonopy cell; the constant-pressure partner of the harmonic constant-volume molar_heat_capacity (C_P - C_V = alpha^2 B V T).",
    "thermal_gruneisen": "Macroscopic (thermal) Gruneisen parameter gamma(T), a single scalar per temperature: the heat-capacity-weighted contraction of the mode gruneisen, distinct from the (q,nu)-indexed mode node.",
    "mass_density": "Mass density rho = total cell mass over cell volume, the LAMMPS metal-unit MD thermo output; g/cm^3.",
    "homolumo_gap": "Kohn-Sham HOMO-LUMO gap of a MOLECULE: the eV difference between the two discrete frontier molecular orbitals (highest occupied, lowest unoccupied) of a finite system with no bands; a cousin of the periodic band_gap (same ENERGY dimension, same KS-eigenvalue-gap family and caveats) but never equated (a molecule has no Brillouin zone, so no VBM/CBM). Tag derived from the node name HOMOLUMOGap (the HOMOLUMO acronym stays one token, exactly as PhononDOS -> phonon_dos).",
    "reaction_barrier": "Energy barrier of a molecular reaction or conformational change: the peak-minus-reactant energy along a path (NEB minimum-energy path) or from a static saddle point (sella / ORCA transition state); one construction per label {neb_mep, static_ts_mlip, static_ts_dft}, cross-construction subtraction forbidden. Distinct from the Arrhenius activation_energy (a diffusivity-slope, not a PES barrier). Defect and ion migration in solids is migration_barrier.",
    "bond_dissociation_energy": "Energy to cleave one chemical bond of a molecule: a difference of relaxed fragment total energies (homolytic radicals, or heterolytic charged fragments) on the per-molecule basis; a labeled sibling of the solid-state reaction_energy, kcal/mol native in the chemist's convention.",
    "molecular_frequency": "Molecular normal-mode vibrational frequencies of a finite molecule (3N-6 discrete modes from the mass-weighted Hessian), cm^-1 native, imaginary modes serialized negative and n_imaginary the saddle-order diagnostic; NOT the periodic phonon (q,nu) frequency (a molecule has no Brillouin zone), kept apart by the tag and the mode-index signature.",
    "molar_volume": "Molar volume V_m = N_A V_cell, the volume per mole of PRIMITIVE CELLS (the phonon molar basis, matching the per-mole-of-cells Molar* thermodynamics, NOT per mole of atoms); m^3/mol. A promoted-parameter-style contraction of CellVolume by Avogadro's number, the one node that makes the molar Gruneisen and C_P - C_V identities executable (whole-map physics review 2026-07-10).",
    "power_factor": "Thermoelectric power factor PF = sigma_e S^2, the electronic electrical conductivity times the Seebeck coefficient squared; W/(m K^2). The first fruit of the thermoelectric slice, one input to the figure of merit ZT.",
    "zt": "Dimensionless thermoelectric figure of merit ZT = PF T / kappa_total = sigma_e S^2 T / (kappa_lattice + kappa_electronic); the single relation that stitches the lattice and electronic thermal-transport halves of the map into one thermoelectrics story. Tag derived from the node name ZT (the ZT acronym stays one token, as HOMOLUMOGap -> homolumo_gap and PhononDOS -> phonon_dos).",
    "interface_conductance": "Kapitza (interfacial) thermal boundary conductance G across an interface, power per unit area per kelvin (W/(m^2 K)); the reciprocal interface resistance R = 1/G whose Kapitza radius a_K = km/G is a length. Two kinds share the tag: the lumped parameter of the composite effective-medium (Nan) formulas at a filler/matrix interface, which folds in interface chemistry and dispersion quality and is calibrated against one measured composite point, and a computed conductance of one solid-solid interface (e.g. non-equilibrium MD), which can stand in for it.",
    "filler_volume_fraction": "Volume fraction f of the dispersed filler phase in a two-phase composite, dimensionless; the loading knob of the Nan / Hasselman-Johnson effective conductivity, which treats the inclusions as non-interacting (dilute loading). No upper bound on f is proved or cited.",
    "depolarization_factor": "Spheroid depolarization (Eshelby) factors (L11, L33) with 2 L11 + L33 = 1, dimensionless geometry of an axially-symmetric inclusion (polar axis 3): sphere (1/3, 1/3), long fiber (1/2, 0), thin disk (0, 1); the shape input to the Nan effective-medium mixing formulas, a closed form in the aspect ratio d3/d1.",
    "quantum_kinetic_energy": "Nuclear quantum kinetic energy from path-integral MD, estimated by the centroid-virial (or thermodynamic) estimator over the ring-polymer beads; ENERGY, the quantum-nuclear KE that exceeds the classical 3/2 N k_B T equipartition value and vanishes into it in the classical (nbeads=1) limit. Distinct from the per-mode internal_energy (a harmonic Bose-Einstein occupation energy) and from any classical MD kinetic energy: a PIMD ensemble estimator of nuclear KE, kept apart by its own tag.",
    "potential_of_mean_force": "Free energy along ONE collective variable, the potential of mean force F(s) = -k_B T ln P(s), reconstructed from enhanced sampling (metadynamics sum_hills, or umbrella sampling + WHAM); ENERGY. A scalar-valued FUNCTION of one collective variable: on the map a single node (like phonon_dos), the function-valuedness living in the spectrum layer where each record carries the CV as its axis. Explicitly distinct by tag from the molar Gibbs / Helmholtz family (molar_gibbs_energy, molar_helmholtz_free_energy, qha_gibbs_energy): those are SCALAR state functions per mole of cells at a state point (harmonic-vibrational A(T), CALPHAD G(T,x), quasi-harmonic G(T,p)); this is a profile along a reaction coordinate, per system, function-valued over a configurational order parameter. Same ENERGY dimension, different argument structure: dimension-equal, family-distinct, must not merge. The multi-CV free-energy surface (a scalar field over CV-space) is deferred to the field-evidence kernel.",
    # Analog resistive-device metrology: the conductance family of memristors
    # and memtransistors. CONDUCTANCE (the siemens) keeps conductance_state apart
    # from the per-length electrical conductivity by dimension as well as tag.
    "conductance_state": "Conductance state G = I/V of a two-terminal resistive device or a memtransistor channel, the analog state a multilevel cell stores; CONDUCTANCE (the siemens). Read bias, gate bias, temperature, state and time since programming ride in instance conditions. NOT the per-length electrical conductivity (S/m).",
    "conductance_window": "Conductance window W = G_max/G_min of one device under a stated protocol, both read at the same read bias, gate bias and temperature; DIMENSIONLESS. Full SET/RESET switching gives the on/off ratio; incremental programming gives the analog (LTP, LTD) window. A ratio across gate voltages is transistor modulation, not this window.",
    "conductance_drift_exponent": "Drift exponent nu of the power-law relaxation G(t) = G(t0) (t/t0)^(-nu) of a programmed conductance, for t >= t0 > 0 in the fitted range; DIMENSIONLESS.",
    "schottky_barrier_height": "Schottky barrier height: the barrier for carrier injection from a metal contact into a semiconductor, from the metal Fermi level to the injected carrier's band edge at the interface; ENERGY. The injected carrier is the band_carrier label (electron and hole barriers sum to the quasiparticle gap); materials, state, gate voltage, flat-band or zero-bias effective value, and extraction method ride in instance conditions.",
    "work_function": "Work function Phi_W of a surface: the minimum energy to move an electron from the Fermi level to the vacuum level just outside it; ENERGY. The surface (contact metal, or semiconductor with its doping, thickness or treatment), termination and method ride in instance conditions.",
    "electron_affinity": "Electron affinity chi: the energy released when an electron moves from the vacuum level into the lowest unoccupied state (E_vac - E_CBM for a surface, E(N) - E(N+1) for a molecule); ENERGY. The system, surface or termination, thickness and method ride in instance conditions.",
    "programming_pulse_energy": "Electrical energy dissipated in a device by one programming voltage pulse, not an optical pulse energy; ENERGY. Terminal, pulse amplitude, width and shape, states before and after, and whether capacitive charging is included ride in instance conditions.",
    "migration_barrier": "Migration barrier of one defect or ion hop in a solid: initial minimum to saddle along the hop path, the activation energy of its transition-state-theory rate; ENERGY. Species and charge state, path and direction, site, and source (NEB, rate fit, calibrated model) ride in instance conditions. Molecular reaction barriers are reaction_barrier.",
    "set_voltage": "Set voltage: the applied voltage at which a monotonically rising drive switches a formed resistive device to the low-resistance state, as the mean over devices or cycles; VOLTAGE. Drive (ramp rate or pulse width, step and rest), terminals and biases, compliance, criterion, temperature, and the spread with its count ride in instance conditions.",
    "retention_time": "Retention time: the 1/e time of a programmed state's survival at zero bias; TIME. State, storage bias and temperature, loss criterion and decay law ride in instance conditions; a reported bound is not a 1/e time.",
    "conductance_relaxation_time": "Protocol-qualified characteristic time of programmed conductance decay; TIME. Read biases, programming, temperature, baseline, tangent/crossing/fit criterion and decay law are required conditions. Not zero-bias survival or a trap-occupation time.",
    "interface_trap_relaxation_time": "Relaxation time of a specified interface-trap occupation departure from equilibrium at fixed bias and temperature; TIME. A single first-order mode differs from a distribution or interval-dependent effective fit, and from its conductance transduction.",
    "classification_accuracy": "Top-1 correct-classification fraction on a named dataset and evaluation protocol; DIMENSIONLESS in [0,1]. Encoding, training/evaluation construction, readout, feature scaling, noise and aggregation are conditions. A system benchmark, not an intrinsic material property.",
    "dot_product_error": "Error of an analog dot product computed by an array of programmed conductances: the root mean square over the input distribution and programmed arrays of the output error in weight units, over the range of the ideal outputs; DIMENSIONLESS. The architecture, kernel, inputs, read conditions and error sources ride in instance conditions.",
    "state_coefficient_of_variation": "Coefficient of variation c = sigma_G/mu_G of a programmed conductance level across cells or cycles, stated in instance conditions with the target level and protocol; DIMENSIONLESS.",
    "cure_conversion": "Degree of cure alpha of a thermosetting resin, the reacted fraction of its reactive groups (in DSC practice, the released fraction of the total reaction heat), 0 (uncured) to 1 (fully cured); DIMENSIONLESS.",
    "glass_transition_temperature": "Glass transition temperature T_g, where an amorphous material, or the amorphous fraction of a semicrystalline one, passes between the glassy and the rubbery or liquid state; TEMPERATURE. A kinetic, rate-dependent transition, distinct from the equilibrium transition_temperature.",
    "potential_energy_fit_error": "Raw RMSE of the per-atom energy of a fitted interatomic potential against held-out reference energies, no per-atom offset removed; ENERGY (eV/atom). The error on the held-out labels' distribution, not a measure of accuracy outside it.",
    "potential_force_fit_error": "Raw RMSE of the Cartesian force components of a fitted interatomic potential against held-out reference forces; FORCE (eV/A). The error on the held-out labels' distribution, not a measure of accuracy outside it.",
    "potential_virial_fit_error": "Raw RMSE of the per-atom virial components of a fitted interatomic potential against held-out reference virials (from the reference stress); ENERGY (eV/atom). The error on the held-out labels' distribution, not a measure of accuracy outside it.",
    "potential_uncertainty_exceedance": "Fraction of one molecular dynamics run's uncertainty checks at which the largest per-atom force spread of a committee of machine-learned potentials exceeds a threshold sigma; DIMENSIONLESS, in [0, 1]. Size dependent (a maximum over atoms). An active-learning stopping criterion for a fitted potential at the run's conditions: a low value means a small spread among the members' forces on the sampled configurations, not that the potential is accurate there. Not a property of the material.",
    "mean_potential_energy": "Ensemble average of the potential energy of an atomistic cell per atom, <U>/N, sampled by classical molecular dynamics; ENERGY (eV/atom). Excludes the kinetic energy. Classical nuclei, so no zero-point energy. The zero of energy is the potential's own. Distinct from the per-mode harmonic internal_energy, the total_energy of one static structure and the lattice-model configurational_energy.",
    "ideal_gas_molar_heat_capacity_p": "Constant-pressure heat capacity C_p(T) of one isolated molecule treated as an ideal gas, per mole of molecules; J/(K mol). The normal modes contribute their quantum harmonic (or quasi-rigid-rotor) Cv, and the external terms add 5R/2 for an atom, 7R/2 for a linear molecule and 4R for a nonlinear one. Distinct from the per-mole-of-cells harmonic molar_heat_capacity (a crystal's Cv) and the QHA heat_capacity_constant_p.",
    "infrared_intensity": "Integrated infrared absorption intensity of one molecular normal mode, indexed like molecular_frequency by the mode index m; km/mol native. Proportional to the squared derivative of the molecular dipole along the mode.",
    "molecular_reaction_enthalpy": "Standard reaction enthalpy Delta_r H(T) of a balanced gas-phase reaction of molecules, per mole of reaction as written: the stoichiometric sum of the product enthalpies minus the reactant enthalpies, each the electronic energy plus the zero-point and thermal enthalpy of its normal modes and the ideal-gas external terms; kJ/mol. Distinct from the solid-state reaction_energy, which combines per-atom formation energies of crystals, and from the CALPHAD molar_enthalpy of a phase.",
    "device_peak_temperature_rise": "Steady-state peak temperature rise of a device over its heat sink: the maximum of T over the device minus the sink temperature, with every heat source on and one face held at the sink temperature; TEMPERATURE (K). A property of one device design (its geometry, materials, interfaces and heat sources), not of a material. A transient rise is a function of time and a different quantity.",
    "volumetric_heat_source": "Heat generated per unit volume in a region of a device or body, the source term q_V of the heat equation; POWER_DENSITY (W/m^3). Given as an input here. A Joule-heating or absorption edge may produce it.",
    "cure_rate": "Instantaneous degree-of-cure rate d alpha / dt of a thermosetting resin; FREQUENCY (s^-1).",
    "specific_cure_enthalpy": "Mass-specific reaction heat released during thermoset curing (residual or total on a declared mass basis); SPECIFIC_ENERGY (J/kg).",
    "specific_heat_capacity_constant_p": "Constant-pressure mass-specific heat capacity c_p of a condensed-phase material on a declared mass basis; SPECIFIC_HEAT_CAPACITY (J/(kg K)).",
    "dynamic_viscosity": "Steady apparent rotational dynamic viscosity eta at a stated shear rate, temperature, and cure state; DYNAMIC_VISCOSITY (Pa s).",
    "complex_viscosity_magnitude": "Magnitude |eta*| of oscillatory complex viscosity at stated angular frequency, strain amplitude, temperature, and cure state; DYNAMIC_VISCOSITY (Pa s).",
    "storage_modulus": "Dynamic mechanical storage modulus (elastic in-phase component) in a declared deformation mode (tensile E', shear G', flexural E'_flex); ENERGY_PER_LENGTH_CUBED (Pa).",
    "loss_modulus": "Dynamic mechanical loss modulus (viscous out-of-phase component) in a declared deformation mode (tensile E'', shear G'', flexural E''_flex); ENERGY_PER_LENGTH_CUBED (Pa).",
    "loss_factor": "Dynamic mechanical loss tangent tan(delta) = M'' / M' in a declared deformation mode for paired compatible storage and loss moduli; DIMENSIONLESS.",
    "gelation_time": "Elapsed isothermal time to reach gelation at a stated temperature and criterion (critical frequency-independent tan(delta) or operational G'=G''); TIME (s).",
    "process_outlife": "Cumulative ambient-exposure time a neat resin, resin film, prepreg, or towpreg remains processable within declared tack, flow, and cure limits; TIME (s).",
    "linear_thermal_expansion": "Directional linear coefficient of thermal expansion alpha_L along a declared axis and temperature interval; THERMAL_EXPANSIVITY (K^-1).",
    "flexural_modulus": "Chord or tangent flexural modulus in bending (ASTM D7264 / ISO 14125); ENERGY_PER_LENGTH_CUBED (Pa).",
    "lamina_thermal_stress": "Local transverse ply thermal stress sigma_22 (tensile-positive) in a laminated composite at declared ply, face coordinate, temperature, and restraint state; ENERGY_PER_LENGTH_CUBED (Pa).",
    "thermal_diffusivity": "Macroscopic directional thermal diffusivity a_th = k / (rho c_p) measured by laser flash (ASTM E1461); DIFFUSIVITY (m^2/s).",
}


def quantity_tag_for(name: str) -> str:
    """Derive a quantity tag from a node / parameter name.

    Rule: strip a trailing ``[...]`` label block, then convert CamelCase to
    snake_case. ``ThermalConductivity[bte_solver=rta] -> thermal_conductivity``,
    ``PhononDOS -> phonon_dos``, ``MeanSquaredDisplacement ->
    mean_squared_displacement``.
    """
    base = re.sub(r"\[.*\]$", "", name)
    s = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", base)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower()


def validate_quantity_tag(tag: str) -> str:
    """Return the tag if it is registered; raise KeyError otherwise."""
    if tag not in QUANTITY_TAGS:
        raise KeyError(f"unregistered quantity tag {tag!r}")
    return tag


# --------------------------------------------------------------------------
# Gauge groups
# --------------------------------------------------------------------------
# The named gauge equivalence acting on a HiddenSpace. Free-form strings (one
# with a unicode multiplication sign) are normalized into these six ascii
# identifiers before they enter any hash.
GAUGE_GROUPS: dict[str, str] = {
    "u1_phase_and_ud_degenerate_subspace": (
        "U(1) phase freedom per mode plus U(d) rotation within each degenerate "
        "eigenvector subspace."
    ),
    "ud_degenerate_subspace_on_eigenvectors": (
        "U(d) rotation freedom within degenerate eigenvector subspaces, "
        "inherited by quantities built from the eigenvectors."
    ),
    "bz_summation_permutation": (
        "Permutation gauge of the Brillouin-zone summation: weight redistributes "
        "between modes but the total is conserved."
    ),
    "bz_summation_permutation_via_1_over_gamma": (
        "BZ-summation permutation gauge propagated through the non-linear 1/Gamma "
        "weighting of the relaxation-time approximation."
    ),
    "bz_summation_permutation_via_lorentzian": (
        "BZ-summation permutation gauge propagated through Lorentzian mode "
        "broadening (QHGK)."
    ),
    "md_ensemble_noise": (
        "Stochastic MD ensemble noise: integrator, ensemble, thermostat, and "
        "initial-condition dependence of the realised trajectory."
    ),
}


# --------------------------------------------------------------------------
# Label keys and values
# --------------------------------------------------------------------------
# The semantic type parameters that carry the disambiguation work. Same-typed
# variants that must stay distinct (wigner_populations vs wigner_coherences;
# cumulative kappa wrt omega vs mfp) are distinct only by these labels, so the
# keys and values are part of the protocol. Values compare as strings (labels
# dicts may hold ints, e.g. order=2; callers normalize to str at hash time).
LABEL_KEYS: dict[str, frozenset[str]] = {
    "order": frozenset({"2", "3"}),
    "bte_solver": frozenset({"rta", "direct_inverse"}),
    "transport_model": frozenset(
        {"wigner", "wigner_populations", "wigner_coherences", "qhgk",
         "green_kubo", "nemd", "hnemd", "landauer", "fourier"}
    ),
    "channel": frozenset({"anharmonic_3ph", "isotope", "boundary", "total"}),
    "wrt": frozenset({"omega", "mfp"}),
    # The charge carrier of an electrical conductivity: ionic (Nernst-Einstein
    # from a tracer diffusivity, this contribution) vs electronic (the amset
    # sibling that joins the same ElectricalConductivity family). Same
    # electrical_conductivity tag and ELECTRICAL_CONDUCTIVITY dimension, kept
    # apart as distinct nodes only by this carrier label. Collision-free
    # against the other label keys (order, bte_solver, transport_model,
    # channel, wrt): no value or key overlaps.
    "carrier": frozenset({"ionic", "electronic"}),
    # The band carrier a quantity refers to: electron (conduction band) for the
    # electron Schottky barrier, SchottkyBarrierHeight[band_carrier=electron]; a
    # hole barrier adds "hole" when a value needs it. Kept apart from carrier,
    # which separates ionic from electronic (band) conduction.
    "band_carrier": frozenset({"electron"}),
    # The construction of a reaction barrier: neb_mep (a CI-NEB minimum-energy-path
    # barrier, chem-neb-barrier via ase.mep, eV, MLIP), static_ts_mlip (a static
    # saddle-point barrier from an MLIP transition state, chem-ts-optimization via
    # sella, eV), static_ts_dft (a static saddle from molecular DFT, chem-dft-orca,
    # Hartree->eV, all-electron zero). Same reaction_barrier tag and ENERGY
    # dimension, kept apart as distinct nodes ONLY by this construction label, so
    # the sella and ORCA routes join the ReactionBarrier family later WITHOUT a
    # re-mint (the carrier-label pattern). Cross-construction numeric comparison is
    # forbidden by the energy-zero split (MLIP eV vs all-electron Hartree->eV).
    # Collision-free against the other label keys (order, bte_solver,
    # transport_model, channel, wrt, carrier): no value or key overlaps.
    "construction": frozenset({"neb_mep", "static_ts_mlip", "static_ts_dft"}),
    # The contribution of a thermal conductivity: total (the additive sum of the
    # lattice and electronic heat channels, kappa_total = kappa_lattice +
    # kappa_electronic). Carried by the ThermalConductivity[contribution=total]
    # node, which joins the thermal_conductivity family (same tag, same
    # THERMAL_CONDUCTIVITY dimension) and is kept a distinct node ONLY by this
    # contribution label. Deliberately a SEPARATE label key from transport_model
    # (which distinguishes the lattice SOLVER routes: wigner, green_kubo, ...):
    # the total is a different axis (which heat channels are summed), not a
    # lattice-solver choice, so it must not collide with the transport_model
    # value set. Collision-free against every other label key (order, bte_solver,
    # transport_model, channel, wrt, carrier, construction): no value ('total' is
    # not a key of any other, and while 'total' is also a channel value for
    # linewidths, the KEY contribution is fresh and identity keys on key+value,
    # so no node aliases). The lattice-only and electronic-only members are the
    # existing distinctly-tagged nodes; only the summed total needs this label.
    "contribution": frozenset({"total"}),
    # The estimation METHOD of an otherwise-shared quantity: pimd (the
    # path-integral molecular-dynamics fluctuation estimator, valid for
    # liquids and anharmonic systems). Carried by HeatCapacity[method=pimd],
    # the i-PI PIMD scaled-coordinates (double-virial) estimator of the
    # constant-volume heat capacity C_V; it joins the one heat_capacity family
    # (SAME heat_capacity tag, SAME ENERGY_PER_TEMPERATURE dimension as the
    # existing harmonic HeatCapacity) and is kept a distinct node ONLY by this
    # method label, so the quantum estimator lands WITHOUT a re-mint (the
    # carrier-label pattern). Deliberately a SEPARATE label key from
    # transport_model / bte_solver (which pick lattice-conductivity SOLVER
    # routes): 'method' picks how a quantity is ESTIMATED (the harmonic
    # mode-sum vs the PIMD fluctuation), a different axis. Collision-free
    # against every other label key (order, bte_solver, transport_model,
    # channel, wrt, carrier, construction, contribution): no key or value
    # overlaps ('pimd' appears in no other value set). Also
    # committee_force_spread: PotentialUncertaintyExceedance[method=
    # committee_force_spread], the fraction of an MD run's checks at which the
    # force spread of a committee of potentials exceeds a threshold (no other
    # value set holds it).
    "method": frozenset({"pimd", "committee_force_spread"}),
    # The ROLE a thermal conductivity plays as an INPUT to a composite
    # effective-medium calculation: matrix (the continuous host phase km) vs
    # filler (the dispersed inclusion phase, anisotropic k11/k33). Both join the
    # one thermal_conductivity family (SAME tag, SAME THERMAL_CONDUCTIVITY
    # dimension as the neutral ThermalConductivity observable and its route
    # siblings) and are kept DISTINCT nodes ONLY by this role label, so an edge
    # can consume "the matrix kappa" and "the filler kappa" as two nodes without
    # self-looping on the neutral kappa node (edges cannot self-loop). The
    # per-material value rides in instance conditions (identity is per quantity,
    # not per material). Collision-free against every other label key (order,
    # bte_solver, transport_model, channel, wrt, carrier, construction,
    # contribution, method): no key or value overlaps.
    "role": frozenset({"matrix", "filler"}),
    # The effective-medium THEORY that produced a composite effective
    # conductivity: nan (the Nan et al. 1997 spheroidal EMT with a per-direction
    # interfacial series film). Carried by the composite effective-kappa output
    # nodes, which join the thermal_conductivity family (same tag, same
    # dimension) and resolve into the neutral ThermalConductivity observable (the
    # measured composite kappa is evidence of THAT node). A SEPARATE axis from
    # transport_model (which picks a lattice SOLVER for a single-phase kappa):
    # effective_medium names a two-phase homogenization theory, not a lattice
    # route. Collision-free against every other label key: no key or value
    # overlaps ('nan' appears in no other value set).
    "effective_medium": frozenset({"nan"}),
    # The filler ORIENTATION distribution of a composite effective conductivity:
    # random (isotropic, randomly-oriented inclusions, the scalar effective
    # kappa) vs aligned (perfectly aligned inclusions, the anisotropic
    # in-plane/through-plane tensor). The two are genuinely DIFFERENT Nan mixing
    # formulas producing DISTINCT output nodes, kept apart by this orientation
    # label (alongside effective_medium=nan). Collision-free against every other
    # label key: no key or value overlaps.
    "orientation": frozenset({"random", "aligned"}),
    # The soft-mode treatment of an ideal-gas heat capacity: qrrho (the
    # quasi-RRHO interpolation of each mode toward the free-rotor R/2). Carried
    # by IdealGasMolarHeatCapacityP[approximation=qrrho], which shares the
    # ideal_gas_molar_heat_capacity_p tag and dimension with the harmonic node
    # and is kept a distinct node only by this label, as the BTE solutions are
    # by bte_solver. The harmonic node carries no label. A fresh key, so no
    # value collides with another key's.
    "approximation": frozenset({"qrrho"}),
    # Deformation mode of dynamic mechanical analysis (DMA) moduli and loss tangent.
    "dma_mode": frozenset({"tensile", "shear", "flexural"}),
}
