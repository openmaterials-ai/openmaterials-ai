"""Quantum ESPRESSO (neb.x) adapter specs for the molecular domain.

neb.x computes climbing-image nudged elastic band (CI-NEB) minimum-energy paths
and activation barriers between relaxed initial and final endpoints using the
pw.x plane-wave Kohn-Sham DFT engine:

  operator Space                         QE artifact                                     unit
  -------------------------------------  ----------------------------------------------  ----
  ReactionBarrier[construction=neb_mep]  neb.x stdout 'activation energy (->) = ... eV'  ev

Conventions and traps this module pins down:

  * Unit split: neb.x prints activation energies directly in eV, whereas pw.x
    prints total energies in Ry and the neb.x .path file stores image energies
    in Hartree (Ha). Never mix .path Hartree numbers with stdout eV barriers
    or pw.x Ry endpoint totals without CODATA unit conversion.
  * Convergence and saddle verification: every served barrier requires
    max_force <= path_thr on all intermediate and climbing images, equilibrium
    energy closure (E_forward - E_reverse = E_final - E_initial matching
    independent converged pw.x endpoint relaxations at identical ecutwfc,
    ecutrho, k-mesh, pseudopotentials, smearing and field boundary condition),
    and first-order transition-state verification (one imaginary vibrational
    mode along the reaction coordinate at the climbing image).
  * External electric-field magnitude, boundary, and sign convention (QE 7.5):
    Quantum ESPRESSO uses two distinct atomic-unit conventions and opposite
    explicit ionic-force signs along +z for applied electrostatic fields:
      - Sawtooth dipole-corrected field (tefield=.true., dipfield=.true.,
        edir=3 with b_3 parallel to +z): eamp is in Hartree atomic units,
        1 Ha / (e * a_0) = 51.4220674763 V/A (2 Ry / (e * a_0)), and in
        PW/src/add_efield.f90 the bare ionic force term is positive along +z
        (+2 * Z_v * eamp in Ry/bohr before the dipole response).
      - Effective Screening Medium (assume_isolated='esm', STRICTLY
        esm_bc='bc2' metal-slab-metal; esm_bc='bc3' does NOT apply a uniform
        esm_efield): esm_efield is in Rydberg atomic units, 1 Ry / (e * a_0) =
        25.7110337382 V/A (exactly HALF of the Hartree atomic-unit scale; for
        |E| = 0.5 V/A, |eamp| = 0.009723451906 Ha/(e a_0) and |esm_efield| =
        0.019446903811 Ry/(e a_0)). In PW/src/esm_force_mod.f90 (bc2), the
        explicit ionic force term along +z is NEGATIVE (-Z_v * esm_efield in
        Ry/bohr) for positive esm_efield, opposite in sign to sawtooth eamp.
    Always record the field scheme (sawtooth vs ESM bc2), reference axis, and
    signed potential slope or ionic force rather than magnitude alone.
"""

from __future__ import annotations

from types import MappingProxyType

from omai.molecular.operator.edges import compute_reaction_barrier
from omai.molecular.operator.nodes import REACTION_BARRIER
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)

# Structured source of truth for QE 7.5 applied electric-field conventions.
QE_EFIELD_CONVENTIONS = MappingProxyType({
    "qe_release": "7.5",
    "sawtooth_unit_v_per_a": 51.4220674763,
    "esm_bc2_unit_v_per_a": 25.7110337382,
    "uniform_esm_bc_allowed": ("bc2",),
    "uniform_esm_bc_excluded": ("bc3",),
    "sawtooth_bare_ionic_force_sign_plus_z": +1,
    "esm_bc2_bare_ionic_force_sign_plus_z": -1,
    "equivalent_esm_efield_over_eamp": -2.0,
})

QE_REACTION_BARRIER = SpaceRepresentationSpec(
    space=REACTION_BARRIER,
    representation_name="qe",
    observable_units={"E_barrier": "ev"},
    code_api={
        "E_barrier": (
            "neb.x stdout 'activation energy (->) = ... eV' (and reverse '<-') "
            "from climbing-image NEB (CI_scheme='auto' or 'manual'), served in eV; "
            "image energies in <prefix>.path are in Hartree"
        ),
    },
    notes=(
        "Climbing-image nudged elastic band (CI-NEB) minimum-energy-path barrier "
        "in eV from Quantum ESPRESSO neb.x ('activation energy (->) = ... eV'). "
        "The .path file stores per-image total energies in Hartree atomic units "
        "(unlike pw.x stdout in Ry and neb.x barrier lines in eV). Admissible "
        "barriers require max_force convergence (<= path_thr in eV/A) on every "
        "intermediate and climbing image, verification of a single imaginary "
        "vibrational mode at the climbing-image saddle along the reaction "
        "coordinate, and equilibrium energy closure E_forward - E_reverse = "
        "E_final - E_initial matching independently converged pw.x endpoint "
        "relaxations at identical cutoffs, k-mesh, pseudopotentials, smearing, "
        "and electrostatic boundary conditions. ELECTRIC-FIELD MAGNITUDE, "
        "BOUNDARY, AND SIGN CONVENTION (QE 7.5): under sawtooth dipole "
        "correction (tefield=.true., dipfield=.true., edir=3 along +z), eamp "
        "is in Hartree atomic units (1 Ha/(e a_0) = 51.4220674763 V/A) with "
        "positive bare ionic force (+2 * Z_v * eamp along +z before dipole "
        "response in add_efield.f90); under Effective Screening Medium "
        "(assume_isolated='esm'), uniform esm_efield applies ONLY to "
        "esm_bc='bc2' (esm_bc='bc3' does NOT apply a uniform esm_efield), is "
        "in Rydberg atomic units (1 Ry/(e a_0) = 25.7110337382 V/A, half of "
        "eamp; 0.5 V/A corresponds to magnitudes 0.009723451906 and "
        "0.019446903811), and has OPPOSITE explicit ionic force sign along +z "
        "(-Z_v * esm_efield in esm_force_mod.f90). Always record the field "
        "scheme, reference axis, and verified signed potential slope or ionic "
        "force alongside image count, CI_scheme, path_thr, max_force, saddle "
        "imaginary frequency, XC functional, UPFs, cutoffs, and k-mesh in "
        "instance conditions."
    ),
)

QE_COMPUTE_REACTION_BARRIER = OperatorRepresentationSpec(
    operator=compute_reaction_barrier,
    representation_name="qe",
    discretization_choices={
        "neb_path": "num_of_images, CI_scheme ('auto' or 'manual'), opt_scheme ('broyden' or 'quick-min'), path_thr (eV/A), k_min/k_max spring constants",
        "dft_engine": "pw.x ecutwfc, ecutrho, K_POINTS mesh, UPF pseudopotentials, XC functional, smearing/degauss, conv_thr",
        "electric_field": "sawtooth eamp in Ha/(e a_0) = 51.4220674763 V/A (+2*Z_v*eamp bare ionic force along +z) vs ESM bc2-only esm_efield in Ry/(e a_0) = 25.7110337382 V/A (-Z_v*esm_efield ionic force along +z; bc3 does not apply uniform esm_efield); verify signed slope/force",
        "saddle_and_closure": "max_force <= path_thr, single imaginary mode at the climbing-image saddle, and endpoint equilibrium energy closure E_f - E_r = E_final - E_initial",
    },
    notes=(
        "neb.x climbing-image NEB minimum-energy-path optimization driven by "
        "plane-wave pseudopotential Kohn-Sham forces from pw.x, enforcing "
        "max_force convergence, single-imaginary-mode saddle verification, "
        "endpoint energy closure, and explicit sawtooth-eamp vs ESM bc2-only "
        "esm_efield magnitude and sign bookkeeping."
    ),
)
