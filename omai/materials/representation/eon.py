r"""eOn (saddle-point search, CI-NEB, and AKMC migration barrier) adapter specs.

Anchored in ``scans/eon.json`` (primary source: ``TheochemUI/eOn`` release
``v3.7.1``, commit ``74f19102dc215926e549d5a9cdd19b938c884744``, BSD-3-Clause
per ``LICENSE``). Reuses three existing map nodes across Sources, Diffusion,
and Molecular with zero new nodes and zero map identity churn:

  operator Space                         eOn CLI / output anchor                                           native -> served
  -------------------------------------  ----------------------------------------------------------------  ----------------
  Structure                              pos.con (input), reactant/saddle/product.con, neb.con             Angstrom (opaque)
  MigrationBarrier                       results.dat barrier_reactant_to_product or NEB image{i}_energy    eV -> eV
  ReactionBarrier[construction=neb_mep]  max image{i}_energy in results.dat / neb.dat (NEB)                eV -> eV

Convention traps pinned by this module:
  * For backends returning eV and Angstrom (default lj uses reduced units), eOn
    outputs energies and barriers in eV, atomic coordinates in Angstrom, forces
    in eV/A (docs/source/_extra/schema/saddle-search.json), and harmonic TST
    prefactors in s^-1 (converted in Prefactor.cpp:150). When
    [Prefactor] default_value is nonzero, results.dat holds that constant rather
    than an HTST value (ProcessSearchJob.cpp:474-476).
  * MigrationBarrier captures solid-state defect or surface hop barriers from
    ProcessSearchJob (E_saddle - E_min1 after verifying connectivity to the
    relaxed reactant minimum at ProcessSearchJob.cpp:400-435) or solid-state
    NudgedElasticBandJob (max over i = 1..images of image{i}_energy).
    SaddleSearchJob alone does not verify connectivity to a relaxed minimum.
  * NudgedElasticBandJob writes per-image relative energies as image{i}_energy
    in results.dat (NudgedElasticBandJob.cpp:279-289) and in neb.dat
    (NEBSplineExtrema.cpp:283), with no single barrier key in results.dat.
  * eOn evaluates forces through its configured potential backend (built-in
    EMT, Morse, LJ, or external calculators), so potential identity and force
    convergence tolerance must be recorded in provenance.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import STRUCTURE
from omai.materials.operator.nodes import MIGRATION_BARRIER
from omai.molecular.operator.nodes import REACTION_BARRIER
from omai.representation.adapter import SpaceRepresentationSpec


EON_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="eon",
    code_api={
        "structure": "eonclient .con geometry files: pos.con (input), reactant.con, saddle.con, product.con (ProcessSearchJob.cpp:509-529), neb.con (NudgedElasticBandJob.cpp:302) in Angstrom",
    },
    notes=(
        "Atomic coordinates, orthorhombic or triclinic box vectors, species "
        "masses, and per-atom fixed-constraint flags stored in eOn .con files "
        "(Angstrom, ConFileIO.cpp:332-357). pos.con is an input file read by "
        "eonclient, ProcessSearchJob.cpp:509-529 writes reactant.con, saddle.con, "
        "and product.con, and NudgedElasticBandJob.cpp:302-318 writes neb.con."
    ),
)


EON_MIGRATION_BARRIER = SpaceRepresentationSpec(
    space=MIGRATION_BARRIER,
    representation_name="eon",
    observable_units={"E_m": "ev"},
    code_api={
        "E_m": "eonclient results.dat 'barrier_reactant_to_product' (ProcessSearchJob.cpp:435,500) or max over i = 1..images of results.dat image{i}_energy for solid-state NEB hops (NudgedElasticBandJob.cpp:279-289), eV (for eV backends)",
    },
    notes=(
        "Forward solid-state defect or adatom migration barrier E_m = E_saddle - "
        "E_min1 in eV written to results.dat by ProcessSearchJob.cpp:435-507 "
        "after verifying connectivity to the relaxed reactant minimum "
        "(minimize_first = true, the default), or max "
        "over i = 1..images of image{i}_energy (relative to image 0) from a "
        "solid-state NudgedElasticBandJob (NudgedElasticBandJob.cpp:279-289). "
        "Standalone SaddleSearchJob differences do not map unless IRC verified "
        "connectivity to a relaxed minimum (irc_connects_reactant = 1). Only runs "
        "with termination_reason = 0 (STATUS_GOOD) and non-negative barriers map "
        "to this node. Record the potential backend, saddle-search or NEB method, "
        "and converged_force tolerance in provenance."
    ),
)


EON_REACTION_BARRIER = SpaceRepresentationSpec(
    space=REACTION_BARRIER,
    representation_name="eon",
    observable_units={"E_barrier": "ev"},
    code_api={
        "E_barrier": "max over i = 1..images of results.dat image{i}_energy (relative to image 0, NudgedElasticBandJob.cpp:279-289), equal to the neb.dat energy column maximum. The climbing image is on by default (climbing_image_method = true). Units eV.",
    },
    notes=(
        "Climbing-image nudged elastic band (CI-NEB) minimum-energy-path barrier "
        "in eV (for backends returning eV), taken as the maximum over i = 1..images "
        "of image{i}_energy in results.dat (NudgedElasticBandJob.cpp:279-289), "
        "matching the neb.dat relative energy column maximum (NEBSplineExtrema.cpp:283). "
        "Only runs with termination_reason = 0 (RunStatus GOOD) map. When "
        "minimize_endpoints is false the reference is the unrelaxed reactant.con "
        "energy. Record image count, spring constant, potential backend, and "
        "whether the barrier uses eOn's discrete image maximum or a spline maximum "
        "in provenance."
    ),
)
