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
  * External electric-field factor-of-2 convention trap: Quantum ESPRESSO uses
    two different atomic-unit conventions for applied electrostatic fields:
      - Sawtooth dipole-corrected field (tefield=.true., dipfield=.true.):
        eamp is in Hartree atomic units, 1 Ha / (e * a_0) = 51.4220674763 V/A
        (2 Ry / (e * a_0)).
      - Effective Screening Medium (assume_isolated='esm', esm_bc='bc2'/'bc3'):
        esm_efield is in Rydberg atomic units, 1 Ry / (e * a_0) =
        25.7110337382 V/A (exactly HALF of the Hartree atomic-unit field).
    Confusing eamp and esm_efield introduces a factor-of-2 error in the
    applied electric field and barrier field coupling.
"""

from __future__ import annotations

from omai.molecular.operator.edges import compute_reaction_barrier
from omai.molecular.operator.nodes import REACTION_BARRIER
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)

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
        "and electrostatic boundary conditions. ELECTRIC-FIELD FACTOR-OF-2 "
        "CONVENTION: under sawtooth dipole correction (tefield=.true., "
        "dipfield=.true.), eamp is in Hartree atomic units (1 Ha/(e a_0) = "
        "51.4220674763 V/A), whereas under Effective Screening Medium "
        "(assume_isolated='esm'), esm_efield is in Rydberg atomic units "
        "(1 Ry/(e a_0) = 25.7110337382 V/A, half of eamp). Record image count, "
        "CI_scheme, path_thr, max_force, saddle imaginary frequency, field "
        "scheme and value, XC functional, UPFs, cutoffs, and k-mesh in "
        "instance conditions."
    ),
)

QE_COMPUTE_REACTION_BARRIER = OperatorRepresentationSpec(
    operator=compute_reaction_barrier,
    representation_name="qe",
    discretization_choices={
        "neb_path": "num_of_images, CI_scheme ('auto' or 'manual'), opt_scheme ('broyden' or 'quick-min'), path_thr (eV/A), k_min/k_max spring constants",
        "dft_engine": "pw.x ecutwfc, ecutrho, K_POINTS mesh, UPF pseudopotentials, XC functional, smearing/degauss, conv_thr",
        "electric_field": "sawtooth eamp in Ha/(e a_0) = 51.4220674763 V/A vs ESM esm_efield in Ry/(e a_0) = 25.7110337382 V/A (exact factor-of-2 convention distinction)",
        "saddle_and_closure": "max_force <= path_thr, single imaginary mode at the climbing-image saddle, and endpoint equilibrium energy closure E_f - E_r = E_final - E_initial",
    },
    notes=(
        "neb.x climbing-image NEB minimum-energy-path optimization driven by "
        "plane-wave pseudopotential Kohn-Sham forces from pw.x, enforcing "
        "max_force convergence, single-imaginary-mode saddle verification, "
        "endpoint energy closure, and explicit sawtooth-eamp vs ESM-esm_efield "
        "electric-field unit bookkeeping."
    ),
)
