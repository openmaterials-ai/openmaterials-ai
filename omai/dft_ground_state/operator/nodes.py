"""Operator nodes of the DFT ground-state domain.

The first-principles ground state a DFT engine computes for a Structure under a
chosen Potential: the total energy, the per-atom forces, and the cell stress.
All three are ObservableSpaces (gauge-invariant, cross-code-comparable after
unit conversion); Structure enters here from the shared primitives (it keeps
its Sources tier as an input, joining Potential).

Node table:

  Node           quantity tag     dimension                  indices        notes
  -------------  ---------------  -------------------------  -------------  -----
  Structure      structure        opaque                     ()             shared input
  TotalEnergy    total_energy     ENERGY                     ()             extensive, per cell
  Forces         force            FORCE (M L T^-2)           (i, alpha)     per-atom Cartesian
  Stress         stress           ENERGY_PER_LENGTH_CUBED    (alpha, beta)  cell-averaged Cauchy
  MagneticMoment magnetic_moment  MAGNETIC_MOMENT (L^2 I)    (i,)           per-site, mu_B
  BandGap        band_gap         ENERGY                     ()             KS eigenvalue gap, eV

PotentialEnergyFitError (ENERGY, eV/atom), PotentialForceFitError (FORCE, eV/A)
and PotentialVirialFitError (ENERGY, eV/atom), each its own quantity tag and
scalar: the held-out RMSE of a fitted Potential against TotalEnergy, Forces and
Stress respectively.

CubicLatticeParameter (quantity tag cubic_lattice_parameter, LENGTH in A,
scalar) is the edge of the conventional cubic cell of a cubic crystal. A
lattice that is not cubic needs up to six cell parameters (three lengths,
three angles) in a standard setting. That is a different quantity, deferred
until a workflow records it, and it would join as its own node rather than as
labels on this one.

VolumePerAtom (quantity tag volume_per_atom, VOLUME in A^3 per atom, scalar)
is the cell volume over the atom count, defined for any cell: a crystal of any
symmetry, a supercell, a defect cell or an amorphous cell. It is the general
relaxed-cell quantity a variable-cell relaxation records beside the cubic one.

Deferred v1 candidates (from the QE scan's seven new-node set), each with why:

  * ChargeDensity: an observable in principle (Hohenberg-Kohn), but needs a
    real-space grid index kind and a density dimension, and nothing downstream
    consumes it yet. Add when a workflow reads it.
  * Wavefunctions: a HiddenSpace with U(N) gauge freedom; the right showcase
    for gauge discipline in a later slice, not needed for energy/forces/stress.
  * dvscf (the self-consistent potential response): EPW territory, with the
    normalization left open in the scan; defer until the EPW chain lands.

Deferred candidates from the atomate2/VASP scan (arXiv 2605.24002), each with
why (BandGap being the ONE node that scan lands here):

  * charged defect formation energy (FormationEnergyMaker): a new node that
    depends on elemental chemical potentials, the charge state, the Fermi
    reference, and Freysoldt/Kumagai finite-size corrections. It needs the
    chemical-potential machinery the map does not yet carry; defer to a
    dedicated defect slice. (The stability domain's neutral MLIP formation
    energy is a different, per-atom quantity.)
  * frequency-dependent dielectric function eps(omega) and Raman / XRD
    intensities (OpticsMaker LOPTICS): function-valued spectra over a photon
    energy / scattering axis. They need a spectrum-valued space type the map
    does not yet have; defer until that type lands. Distinct from the static
    clamped-ion DielectricTensor already on the map.
  * the electronic transport trio (electrical conductivity, Seebeck
    coefficient, electronic thermal conductivity; VaspAmsetMaker): a new
    thermoelectrics domain hanging off a Boltzmann-transport scattering model.
    Queued for the amset parse. The electronic kappa is physically distinct
    from the map's lattice ThermalConductivity.
  * spontaneous polarization P_s (FerroelectricMaker, LCALCPOL Berry phase):
    defined only modulo a polarization quantum resolved by branch continuity
    along a distortion path, a genuine lattice-gauge structure. It deserves
    its own slice as the gauge-quantum showcase, not a hurried add here.

Follow-up edges beyond the v1 leaves:

  * Forces -> ForceConstants[order=2] by finite displacements: built
    2026-07-08 as compute_fc2_finite_displacement, a Pattern C alternative
    producer of FC2 alongside the direct potential-derivative route. This
    knits the ground-state tier into the thermal-transport chain.
  * Stress -> equation-of-state (fit E(V) / sigma(V) across strained cells):
    still deferred; a new observable downstream of Stress, waiting for an
    EOS workflow to ground it.
"""
from __future__ import annotations

from omai.operator.dimensions import (
    ENERGY,
    ENERGY_PER_LENGTH_CUBED,
    FORCE,
    LENGTH,
    MAGNETIC_MOMENT,
    VOLUME,
)
from omai.operator.space import Field, ObservableSpace, Space

# Structure enters NODES from the shared primitives (same node the materials
# graph references), staying in the Sources tier as an input.
from omai.materials.operator.shared_primitives import STRUCTURE

TOTAL_ENERGY = ObservableSpace(
    name="TotalEnergy",
    fields=(Field("E_tot", ENERGY, indices=()),),
    tier="Ground state",
    description=(
        "Total energy E_tot of a Structure under a chosen Potential. Under a "
        "DFT setup it is the energy of the converged Kohn-Sham self-consistent "
        "ground state (solve_ground_state). Under a fitted potential it is one "
        "evaluation of that potential (evaluate_potential_energy), with no "
        "electronic self-consistency. The energy zero belongs to the "
        "Potential, so two values compare only under one Potential, as a "
        "difference. Extensive: one scalar per simulation cell, the "
        "conditions carrying the cell. The pw.x '!' stdout line and the XML "
        "total_energy element are the QE artifacts."
    ),
)

FORCES = ObservableSpace(
    name="Forces",
    fields=(Field("F", FORCE, indices=("i", "alpha")),),
    tier="Ground state",
    description=(
        "Per-atom Cartesian force F_{i,alpha} = -dE_tot/dR on the nuclei, the "
        "derivative of the total energy with respect to atomic positions. In "
        "a DFT code it is the Hellmann-Feynman force of the ground state (plus "
        "Pulay / core corrections in a pseudopotential code). Under a fitted "
        "potential it is the gradient of the fitted energy, by analytic or "
        "automatic differentiation. "
        "Vanishes at a relaxed "
        "equilibrium; the finite-displacement route to force constants "
        "differentiates these."
    ),
)

STRESS = ObservableSpace(
    name="Stress",
    fields=(Field("sigma", ENERGY_PER_LENGTH_CUBED, indices=("alpha", "beta")),),
    tier="Ground state",
    description=(
        "Cell-averaged macroscopic (Cauchy) stress tensor sigma_{alpha,beta} "
        "= -(1/V_cell) dE_tot/d(strain). Same physical dimension as an energy "
        "density (M L^-1 T^-2), typed ENERGY_PER_LENGTH_CUBED. QE prints it in "
        "Ry/bohr^3 and kbar side by side; a positive value is compressive "
        "(pressure convention) rather than tensile."
    ),
)

MAGNETIC_MOMENT_STATE = ObservableSpace(
    name="MagneticMoment",
    fields=(Field("m", MAGNETIC_MOMENT, indices=("i",)),),
    tier="Ground state",
    description=(
        "Per-site magnetic moment m_i of the spin-polarized ground state, in "
        "Bohr magnetons: the projection of the spin density onto site i that "
        "a spin-polarized SCF reports next to the energy, forces, and "
        "stress (VASP MAGMOM/magnetization, QE site moments; MP serves the "
        "cell total as total_magnetization). Dimension MAGNETIC_MOMENT "
        "(L^2 I, the map's first magnetic use of the current axis); the "
        "collinear FM/AFM/FiM/NM ordering classification is a downstream "
        "label over these moments (pymatgen Ordering), not part of the node."
    ),
)

BAND_GAP = ObservableSpace(
    name="BandGap",
    fields=(Field("E_gap", ENERGY, indices=()),),
    tier="Ground state",
    description=(
        "Electronic band gap E_gap of the ground state: the Kohn-Sham "
        "eigenvalue gap between the valence-band maximum and the "
        "conduction-band minimum a band-structure run reports (zero for a "
        "metal), a single scalar in eV alongside the energy, forces, and "
        "stress. It is the KS gap, NOT the fundamental (quasiparticle) gap: "
        "the two differ by the derivative discontinuity, and semilocal "
        "functionals underestimate the gap, so the value is strongly "
        "exchange-correlation-functional dependent and rides with the "
        "Potential provenance. The direct/indirect character and the Fermi "
        "level are downstream labels over the same band structure, not part "
        "of this scalar node."
    ),
)

CUBIC_LATTICE_PARAMETER = ObservableSpace(
    name="CubicLatticeParameter",
    fields=(Field("a_lat", LENGTH, indices=()),),
    tier="Ground state",
    description=(
        "Lattice parameter a_lat of a cubic crystal (space groups 195 to "
        "230): the edge length of its conventional cubic cell, one scalar in "
        "A, at the temperature and pressure the conditions carry. The "
        "conventional cell is the cubic cell of the Bravais lattice, which "
        "holds 1, 2 or 4 lattice points for the P, I and F lattices, so a "
        "primitive cell of volume V_prim gives a_lat = (n V_prim)^(1/3) with n "
        "that count. A static-lattice relaxation "
        "(relax_cubic_lattice_parameter) gives the value with the nuclei at "
        "rest: no zero-point motion and no thermal expansion. A measured "
        "lattice constant includes both, so its difference from a static "
        "value holds them as well as the error of the Potential. Undefined "
        "for a crystal that is not cubic: "
        "its lattice needs up to six parameters in a standard setting, a "
        "different quantity."
    ),
)

VOLUME_PER_ATOM = ObservableSpace(
    name="VolumePerAtom",
    fields=(Field("v_at", VOLUME, indices=()),),
    tier="Ground state",
    description=(
        "Volume per atom v_at = V_cell / N: the volume of the cell divided by "
        "the number of atoms in it, one scalar in A^3 per atom, at the "
        "temperature and pressure the conditions carry. Defined for any cell: "
        "a crystal of any symmetry, a supercell, a defect cell or an "
        "amorphous cell, and the same for any choice of cell of one crystal. "
        "A static-lattice relaxation (relax_volume_per_atom) gives the value "
        "with the nuclei at rest: no zero-point motion and no thermal "
        "expansion, which a measured value includes. Two related nodes keep "
        "their own basis: MolarVolume is per mole of the phonopy primitive or "
        "unit cell, V_m = N_A v_at n with n the atoms in that cell, a basis its "
        "heat-capacity identity relies on, and CellVolume is a parameter of "
        "one Structure value, never standalone evidence. For a cubic crystal "
        "CubicLatticeParameter gives a_lat^3 = v_at N_conv, with N_conv the "
        "atoms in the conventional cubic cell."
    ),
)

# Held-out errors of a fitted potential against the three reference labels
# above, one node per label (one dimension and one value per node).
_FIT_SCOPE = (
    "It is the error on the held-out labels' distribution: how close the "
    "potential's values are to the reference method's on held-out "
    "structures from the same dataset, not a measure of accuracy on "
    "configurations or properties outside that distribution. Conditions: "
    "the model form and sha256, the base model it was fine-tuned from (if "
    "any), the training-set and held-out-set sha256, and the reference "
    "method's settings hash."
)

POTENTIAL_ENERGY_FIT_ERROR = ObservableSpace(
    name="PotentialEnergyFitError",
    fields=(Field("rmse_E", ENERGY, indices=()),),
    tier="Ground state",
    description=(
        "Energy error of a fitted interatomic potential on held-out "
        "reference labels: the root-mean-square over the held-out structures "
        "of (E_V - E_tot)/N in eV/atom, the per-atom difference between the "
        "energy evaluated with the Potential V and the reference TotalEnergy. "
        "Raw RMSE: no per-atom offset is removed, so a constant shift between "
        "the model and the labels counts as error (GPUMD's test-set "
        "convention; its training-set energy RMSE removes the mean offset and "
        "is not this node). "
        + _FIT_SCOPE
    ),
)

POTENTIAL_FORCE_FIT_ERROR = ObservableSpace(
    name="PotentialForceFitError",
    fields=(Field("rmse_F", FORCE, indices=()),),
    tier="Ground state",
    description=(
        "Force error of a fitted interatomic potential on held-out reference "
        "labels: the root-mean-square over every Cartesian component of every "
        "atom of the held-out structures of F_V - F in eV/A, the difference "
        "between the force evaluated with the Potential V and the reference "
        "Forces. Raw RMSE on held-out labels. "
        + _FIT_SCOPE
    ),
)

POTENTIAL_VIRIAL_FIT_ERROR = ObservableSpace(
    name="PotentialVirialFitError",
    fields=(Field("rmse_W", ENERGY, indices=()),),
    tier="Ground state",
    description=(
        "Virial error of a fitted interatomic potential on held-out reference "
        "labels: the root-mean-square over the six independent components of "
        "each held-out structure that carries a reference stress of "
        "(W_V - W)/N in eV/atom, the per-atom difference between the virial "
        "evaluated with the Potential V and the reference virial "
        "W = V_cell sigma, with sigma the reference Stress in its pressure "
        "convention. Structures without a reference stress are left out. Raw "
        "RMSE on held-out labels. "
        + _FIT_SCOPE
    ),
)

NODES: tuple[Space, ...] = (
    STRUCTURE,
    TOTAL_ENERGY,
    FORCES,
    STRESS,
    MAGNETIC_MOMENT_STATE,
    BAND_GAP,
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
    CUBIC_LATTICE_PARAMETER,
    VOLUME_PER_ATOM,
)
