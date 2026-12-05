"""MACE relaxations on the map (T170, 2026-12-05).

Five store records after the CubicLatticeParameter pair: the cubic relaxation
edge re-minted without "KS" in its formula and its supersede, VolumePerAtom,
its relaxation edge, and evaluate_potential_energy, the fitted-potential
counterpart of the Kohn-Sham solve. The MACE, MatGL and FAIRChem operator
specs move to that edge. The MACE-MPA-0 medium model record and the mace-torch
v0.3.17 release row register the evidence a MACE lineage cites.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.dft_ground_state.operator.edges import (
    EDGES,
    evaluate_potential_energy,
    relax_cubic_lattice_parameter,
    relax_volume_per_atom,
    solve_ground_state,
)
from omai.dft_ground_state.operator.nodes import (
    CUBIC_LATTICE_PARAMETER,
    NODES,
    TOTAL_ENERGY,
    VOLUME_PER_ATOM,
)
from omai.dft_ground_state.representation import fairchem, mace, matgl
from omai.evidence import CITATION_KEYS, check, model_uid
from omai.map_data import DOMAINS, build_registry
from omai.materials.operator.shared_primitives import POTENTIAL, STRUCTURE
from omai.operator.dimcheck import SYMBOL_DIMENSIONS
from omai.operator.dimensions import VOLUME
from omai.operator.identity import edge_id, node_id
from omai.operator.registry import QUANTITY_TAGS, quantity_tag_for
from omai.representation.adapter import OperatorRepresentationSpec
from omai.semantics import ALIASES
from omai.store import Store

import pytest

_ROOT = Path(__file__).resolve().parents[1]

NODE_UID = "71cc8579d8972cd4f05e9a0da469010c047918ac7aa063815328d3d29c9a21b3"
RELAX_VOLUME_UID = "fe91e888d37ebf22d9d873684b171f603ca31861ba07091b25a99bada4770eb9"
EVALUATE_UID = "ea4db70685673d342f126b40ad4a761a6e70b582f8c96e455947e13d79863c83"
CUBIC_EDGE_UID = "c596b8896445a051d242a72d6699986203969966b2e70ecdb601f3fc6ae8c33e"
CUBIC_EDGE_UID_V1 = "87e9751ce081b5e0946062840a2316664290c7942bcdf8e05415e94cf9e2e3f7"
CUBIC_NODE_UID = "34444dc03b4b725e45b32fd46add68944be9111c6cc51a1d5ee4b2382c695962"
MODEL_SHA256 = "75428afe3a1d7d8062e19bcaabd5c433623cabf308242ec9fb493e38604fb638"


# --------------------------------------------------------------------------
# Identity
# --------------------------------------------------------------------------

def test_the_new_uids_are_pinned_and_the_cubic_node_does_not_move():
    assert node_id(VOLUME_PER_ATOM) == NODE_UID
    assert edge_id(relax_volume_per_atom, node_id) == RELAX_VOLUME_UID
    assert edge_id(evaluate_potential_energy, node_id) == EVALUATE_UID
    assert edge_id(relax_cubic_lattice_parameter, node_id) == CUBIC_EDGE_UID
    assert node_id(CUBIC_LATTICE_PARAMETER) == CUBIC_NODE_UID


def test_volume_per_atom_is_one_unlabeled_volume_with_its_own_tag():
    assert VOLUME_PER_ATOM in NODES
    assert dict(VOLUME_PER_ATOM.labels) == {}
    assert VOLUME_PER_ATOM.tier == "Ground state"
    (field,) = VOLUME_PER_ATOM.fields
    assert field.name == "v_at" and field.dimension == VOLUME and tuple(field.indices) == ()
    assert quantity_tag_for("VolumePerAtom") == "volume_per_atom"
    assert "volume_per_atom" in QUANTITY_TAGS
    assert SYMBOL_DIMENSIONS[r"v_{\mathrm{at}}"] == VOLUME
    # MolarVolume keeps its per-primitive-cell basis; the description says so.
    assert "MolarVolume" in VOLUME_PER_ATOM.description
    assert "phonopy primitive or unit cell" in VOLUME_PER_ATOM.description


def test_the_relaxation_edges_name_no_electronic_method():
    for op in (relax_cubic_lattice_parameter, relax_volume_per_atom):
        assert op in EDGES
        assert tuple(op.inputs) == (STRUCTURE, POTENTIAL)
        assert dict(op.schemes) == {"method": "variable_cell_relaxation"}
        assert op.is_executable_in_sympy is False
        assert "KS" not in str(op.formula)
        assert "zero-point" in op.description and "need not be a minimum" in op.description
    assert tuple(relax_volume_per_atom.outputs) == (VOLUME_PER_ATOM,)
    # A fixed-cell relaxation records no volume.
    assert "fixed cell" in relax_volume_per_atom.description
    # The cubic edge takes the conventional cell from the symmetry analysis.
    assert "N_conv" in relax_cubic_lattice_parameter.description
    assert "supercell" in relax_cubic_lattice_parameter.description


def test_the_fitted_potential_energy_has_its_own_edge():
    op = evaluate_potential_energy
    assert op in EDGES
    assert tuple(op.inputs) == (STRUCTURE, POTENTIAL)
    assert tuple(op.outputs) == (TOTAL_ENERGY,)
    assert dict(op.schemes) == {"method": "mlip_inference"}
    assert dict(solve_ground_state.schemes) == {"method": "kohn_sham_scf"}
    assert "never claims a Kohn-Sham SCF" in op.description
    assert edge_id(op, node_id) != edge_id(solve_ground_state, node_id)


def test_aliases_point_at_the_new_node_and_edges():
    assert ALIASES["volume-per-atom"] == ("VolumePerAtom", "relax_volume_per_atom")
    assert ALIASES["mlip-energy"] == ("evaluate_potential_energy",)
    # A structure relaxation is a relaxation edge, not the Kohn-Sham solve.
    assert "solve_ground_state" not in ALIASES["structure-relaxation"]


def test_energy_and_force_texts_cover_both_realizations():
    from omai.dft_ground_state.operator.edges import compute_forces_hf
    from omai.dft_ground_state.operator.nodes import FORCES

    # TotalEnergy is fed by both edges, so its text names both and claims no
    # Kohn-Sham SCF for every value.
    for text in (TOTAL_ENERGY.description, QUANTITY_TAGS["total_energy"]):
        assert "Kohn-Sham" in text and "fitted potential" in text
        assert "only under one Potential" in text
    assert not TOTAL_ENERGY.description.startswith("DFT")
    for text in (FORCES.description, compute_forces_hf.description, QUANTITY_TAGS["forces"]):
        assert "Hellmann-Feynman" in text and "fitted" in text


# --------------------------------------------------------------------------
# Store records
# --------------------------------------------------------------------------

def test_store_records_395_to_399_supersede_the_cubic_edge_and_add_three():
    lines = (_ROOT / "map" / "log.jsonl").read_text().splitlines()
    recs = [json.loads(line) for line in lines[394:399]]
    assert [(r["seq"], r["op"]) for r in recs] == [
        (395, "add_edge"), (396, "supersede"), (397, "add_node"),
        (398, "add_edge"), (399, "add_edge")]
    assert recs[0]["payload"]["uid"] == CUBIC_EDGE_UID
    assert recs[1]["payload"]["old_uids"] == [CUBIC_EDGE_UID_V1]
    assert recs[1]["payload"]["new_uids"] == [CUBIC_EDGE_UID]
    assert [r["payload"]["uid"] for r in recs[2:]] == [NODE_UID, RELAX_VOLUME_UID, EVALUATE_UID]
    for r in recs:
        assert r["reason"] != "sync from the Python operator layer"


def test_the_store_retires_the_v1_cubic_edge_and_verifies():
    store = Store(_ROOT / "map")
    assert store.verify() == []
    edges = store.read()["edges"]
    assert edges[CUBIC_EDGE_UID_V1]["superseded_by"] == [CUBIC_EDGE_UID]
    for uid in (CUBIC_EDGE_UID, RELAX_VOLUME_UID, EVALUATE_UID):
        assert uid in edges
    assert NODE_UID in store.read()["nodes"]


# --------------------------------------------------------------------------
# Representations
# --------------------------------------------------------------------------

def _operator_specs():
    for d in DOMAINS:
        pkg = d.representation_package
        if pkg is None:
            continue
        for name in getattr(pkg, "__all__", ()):
            spec = getattr(pkg, name)
            if isinstance(spec, OperatorRepresentationSpec):
                yield spec


def test_fitted_potentials_realize_the_mlip_edge_and_only_dft_codes_the_scf():
    assert mace.MACE_EVALUATE_POTENTIAL_ENERGY.operator is evaluate_potential_energy
    assert matgl.MATGL_EVALUATE_POTENTIAL_ENERGY.operator is evaluate_potential_energy
    assert fairchem.FAIRCHEM_EVALUATE_POTENTIAL_ENERGY.operator is evaluate_potential_energy
    on_scf = {s.representation_name for s in _operator_specs() if s.operator is solve_ground_state}
    assert not on_scf & {"mace", "matgl", "fairchem"}
    assert {"qe", "vasp"} <= on_scf


def test_mace_relaxation_specs_name_the_run_settings_and_units():
    for spec in (mace.MACE_RELAX_CUBIC_LATTICE_PARAMETER, mace.MACE_RELAX_VOLUME_PER_ATOM):
        keys = set(spec.discretization_choices)
        assert {"potential_sha256", "precision", "optimizer", "fmax_eV_per_A",
                "max_steps", "pressure_GPa", "cell_filter", "exp_cell_factor",
                "keep_symmetry", "symprec"} <= keys
        # fmax bounds the residual stress times the volume per atom (the cell
        # force is divided by exp_cell_factor, default N), not times V_cell.
        assert "volume per atom" in spec.discretization_choices["fmax_eV_per_A"]
        assert "model_paths" in spec.notes and "mace_mp()" in spec.notes
        assert MODEL_SHA256 in spec.discretization_choices["potential_sha256"]
    assert mace.MACE_RELAX_CUBIC_LATTICE_PARAMETER.operator is relax_cubic_lattice_parameter
    assert mace.MACE_RELAX_VOLUME_PER_ATOM.operator is relax_volume_per_atom
    assert mace.MACE_CUBIC_LATTICE_PARAMETER.observable_units == {"a_lat": "angstrom"}
    assert mace.MACE_VOLUME_PER_ATOM.observable_units == {"v_at": "angstrom_cubed"}
    # The conventional cell comes from spglib, not from the relaxed metric.
    assert "2x2x2 supercell" in mace.MACE_CUBIC_LATTICE_PARAMETER.notes


def _a_lat(lattice, positions, numbers):
    """The rule the MACE notes state: a_lat = (V_cell N_conv / N_cell)^(1/3),
    N_conv from spglib's standardized conventional cell."""
    import numpy as np
    import spglib

    cell = (np.asarray(lattice, float), np.asarray(positions, float), list(numbers))
    _, _, conv_numbers = spglib.standardize_cell(cell, to_primitive=False, no_idealize=False)
    v_cell = abs(np.linalg.det(cell[0]))
    return (v_cell * len(conv_numbers) / len(numbers)) ** (1 / 3)


def test_the_conventional_cell_rule_holds_for_supercells():
    import numpy as np
    pytest.importorskip("spglib")

    a = 4.0352  # fcc Al, A
    prim = 0.5 * a * np.array([[0, 1, 1], [1, 0, 1], [1, 1, 0]])
    conv = a * np.eye(3)
    conv_pos = [[0, 0, 0], [0, 0.5, 0.5], [0.5, 0, 0.5], [0.5, 0.5, 0]]
    sc_pos = [[i / 2, j / 2, k / 2] for i in range(2) for j in range(2) for k in range(2)]
    cases = [
        (prim, [[0, 0, 0]], [13]),
        (conv, conv_pos, [13] * 4),
        (2 * prim, sc_pos, [13] * 8),  # 2x2x2 primitive supercell, fcc metric
    ]
    for lattice, pos, numbers in cases:
        assert abs(_a_lat(lattice, pos, numbers) - a) < 1e-6
    # The metric rule (4 V)^(1/3) returns 2 a on the supercell.
    assert abs((4 * abs(np.linalg.det(2 * prim))) ** (1 / 3) - 2 * a) < 1e-9
    # Diamond Si, 2x1x1 supercell of the primitive cell (4 atoms).
    a_si = 5.431
    prim_si = 0.5 * a_si * np.array([[0, 1, 1], [1, 0, 1], [1, 1, 0]])
    lat = prim_si * np.array([[2], [1], [1]])
    pos = [[0, 0, 0], [0.125, 0.25, 0.25], [0.5, 0, 0], [0.625, 0.25, 0.25]]
    assert abs(_a_lat(lat, pos, [14] * 4) - a_si) < 1e-6


# --------------------------------------------------------------------------
# Model record and release row
# --------------------------------------------------------------------------

def test_the_mpa0_model_record_checks_and_is_registered():
    path = _ROOT / "docs" / "data" / "models" / "mace-mpa-0-medium.json"
    record = json.loads(path.read_text())
    assert check("model", record, where=str(path)) == MODEL_SHA256
    assert model_uid([f["sha256"] for f in record["files"] if f["role"] == "model"]) == MODEL_SHA256
    assert record["license"]["spdx"] == "MIT"
    assert record["node"] == "Potential"
    # Z 1 to 83 and 89 to 94, read from the file's atomic_numbers buffer.
    assert len(record["elements"]) == 89
    assert {"Pu", "Ac", "Bi"} <= set(record["elements"])
    assert not {"Po", "At", "Rn", "Fr", "Ra"} & set(record["elements"])
    registry = build_registry()
    assert registry["model"][MODEL_SHA256] == "models/mace-mpa-0-medium.json"
    assert registry["model_labels"]["mace-mpa-0-medium"] == MODEL_SHA256
    # A lineage cites the checkpoint under the Potential's citation key.
    assert "potential_sha256" in CITATION_KEYS["Potential"]


def test_the_mace_release_row_is_v0_3_17():
    (row,) = build_registry()["code"]["mace"]["releases"]
    assert row["tag"] == "v0.3.17" and row["version"] == "0.3.17"
    assert row["commit"] == "e37c8583a8b1b586e5888fa6dca86e8f591e2606"
    assert row["spdx"] == "MIT" and row["released"] == "2026-10-27"


def test_the_packaged_registry_matches_the_built_one():
    built = json.dumps(build_registry(), indent=1, sort_keys=True) + "\n"
    assert (_ROOT / "omai" / "data" / "registry.json").read_text() == built
    assert (_ROOT / "docs" / "data" / "registry.json").read_text() == built
