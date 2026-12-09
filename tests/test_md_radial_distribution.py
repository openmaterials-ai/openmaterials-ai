"""The radial distribution function of an MD run (2026-12-09): one
contribution, records 404-405, passing the gates on the store before it.
Positions are history and never move.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.gates import validate_contribution
from omai.map_data import DOMAINS, build_graph_dict
from omai.operator.dimcheck import dimensional_report
from omai.operator.identity import edge_id, node_id, node_identity
from omai.operator.registry import INDEX_KINDS
from omai.semantics import build_semantics, resolve
from omai.store import Store
from omai.thermal_transport.operator.edges import compute_rdf
from omai.thermal_transport.operator.nodes import RADIAL_DISTRIBUTION_FUNCTION
from omai.thermal_transport.representation.lammps import LAMMPS_RADIAL_DISTRIBUTION_FUNCTION

_MAP = Path(__file__).resolve().parents[1] / "map"
_SEQ_403 = "bf3fc2a2044cb93230df18db88f0194e19555fee7f60dbdb97e5f84906934ab3"
_SEQ_405 = "5342f17e538861b45c471faea19c7f76059615c2bbbfec44afe738960977fc5a"
_NODE_UID = "6235271039243a85df643740765e022464b8e928a915a5721b4c1501c9e020b8"
_EDGE_UID = "4acdd5f39587b60da2ca4d470f65e66b6ddf6491a1a1e35f070ac1bfc33a6bb2"


def _records(first: int, last: int) -> list[dict]:
    lines = (_MAP / "log.jsonl").read_text().splitlines()
    assert len(lines) >= last, "the contribution has not landed"
    return [json.loads(line) for line in lines[first - 1:last]]


def test_contribution_is_records_404_to_405():
    recs = _records(404, 405)
    assert [r["op"] for r in recs] == ["add_node", "add_edge"]
    assert [r["payload"]["uid"] for r in recs] == [
        node_id(RADIAL_DISTRIBUTION_FUNCTION), edge_id(compute_rdf, node_id)]
    assert [r["payload"]["uid"] for r in recs] == [_NODE_UID, _EDGE_UID]
    assert recs[0]["prev"] == _SEQ_403
    assert recs[-1]["version"] == _SEQ_405
    contribution = [{"op": r["op"], "payload": r["payload"]} for r in recs]
    assert validate_contribution(contribution, Store(_MAP).read(_SEQ_403)) == []


def test_node_is_dimensionless_over_a_pair_distance_axis():
    assert node_identity(RADIAL_DISTRIBUTION_FUNCTION) == {
        "quantity": "radial_distribution_function",
        "fields": [{"dimension": "1", "indices": ["pair_distance_bin"]}],
        "gauge": "observable", "labels": {}}
    assert INDEX_KINDS["r_bin"] == "pair_distance_bin"
    assert RADIAL_DISTRIBUTION_FUNCTION.tier == "Molecular dynamics"


def test_edge_reads_the_trajectory_with_cell_volume_and_atom_count():
    op = compute_rdf
    assert [s.name for s in op.inputs] == ["Trajectory"]
    assert op.outputs == (RADIAL_DISTRIBUTION_FUNCTION,)
    assert op.schemes == {}
    assert not op.is_executable_in_sympy
    g = build_graph_dict(DOMAINS)
    into = {(link["source"], link["op"]) for link in g["links"]
            if link["target"] == RADIAL_DISTRIBUTION_FUNCTION.name}
    assert into == {("Trajectory", op.name), ("AtomCount", "provide_AtomCount"),
                    ("CellVolume", "provide_CellVolume")}
    assert dimensional_report((), (op,))["skipped"] == [op.name]


def test_lammps_reads_compute_rdf():
    assert "compute <id> all rdf" in LAMMPS_RADIAL_DISTRIBUTION_FUNCTION.code_api["g"]


def test_aliases_resolve():
    sem = build_semantics(build_graph_dict(DOMAINS))
    for q in ("radial distribution function", "rdf"):
        assert resolve(q, sem)[0]["id"] == RADIAL_DISTRIBUTION_FUNCTION.name
