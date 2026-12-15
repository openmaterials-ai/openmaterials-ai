"""Device-thermal domain: the peak steady temperature rise of a device under Fourier conduction.

The fenicsx_fem engine (mapengine, adapters/fenicsx-fem) pins the labeled node's
uid, so the uids are fixed here. The neutral DevicePeakTemperatureRise is left
for its first producer: a node uid hashes only its own tag, fields, gauge and
labels, so adding it later changes nothing below.
"""
from __future__ import annotations

import json
from pathlib import Path

from omai.device_thermal.operator import EDGES, NODES
from omai.gates import validate_contribution
from omai.map_data import DOMAINS, build_graph_dict
from omai.operator.dimensions import POWER_DENSITY, TEMPERATURE
from omai.operator.identity import edge_id, node_id
from omai.operator.registry import LABEL_KEYS, QUANTITY_TAGS
from omai.representation.units import UNITS
from omai.semantics import build_semantics, resolve
from omai.store import Store

_EDGES = {op.name: op for op in EDGES}
_NODES = {n.name: n for n in NODES}
_MAP = Path(__file__).resolve().parents[1] / "map"
_RISE = "DevicePeakTemperatureRise[transport_model=fourier]"
_SOLVE = "solve_steady_heat_conduction[transport_model=fourier]"

_UIDS = {
    "VolumetricHeatSource": "c9c9df8fac23b91ad926b9d8403516e605b3b1092f1e23ce26943831928412ab",
    _RISE: "d0db43f5eb0a8ab605568f743ab1fa79347e016ff1f2fc548e020d044d662d64",
    "provide_volumetric_heat_source": "50c9044ebfee8faba2b8d3b61da41ad4d50cd4f5ab4f7477d0b73f25625c26d3",
    _SOLVE: "034dad0ba2918486bf6e7fec9952669846dd9f0ad64553296d86e33f62132991",
}
# The inputs the solve reads keep the uids they had before this domain.
_INPUT_UIDS = {
    "ThermalConductivity": "a03324d4def54619f16ee80ccf176b95a59808141651debabbf1611b7e3a12d5",
    "InterfaceConductance": "2995dc3d963a6d387aa5b62d35a7248391ce3ce8047c0dc381cfc1cc99ef08f9",
}


def test_uids_are_pinned():
    got = {n.name: node_id(n) for n in NODES}
    got.update({op.name: edge_id(op, node_id) for op in EDGES})
    assert got == _UIDS
    solve = _EDGES[_SOLVE]
    assert {i.name: node_id(i) for i in solve.inputs if i.name in _INPUT_UIDS} == _INPUT_UIDS


def test_nodes_tags_dimensions_and_label():
    heat, rise = _NODES["VolumetricHeatSource"], _NODES[_RISE]
    assert heat.fields[0].dimension == POWER_DENSITY
    assert POWER_DENSITY.exponents == (1, -1, -3, 0, 0, 0, 0)
    assert rise.fields[0].dimension == TEMPERATURE
    assert heat.labels == {} and rise.labels == {"transport_model": "fourier"}
    assert "fourier" in LABEL_KEYS["transport_model"]
    assert {"volumetric_heat_source", "device_peak_temperature_rise"} <= set(QUANTITY_TAGS)
    assert (heat.tier, rise.tier) == ("Sources", "Device thermal")
    assert UNITS["W_per_m3"].dimension == POWER_DENSITY


def test_solve_reads_no_temperature_and_is_an_external_solve():
    # Linear in T with constant conductivities: the rise does not depend on T_sink.
    solve = _EDGES[_SOLVE]
    assert [i.name for i in solve.inputs] == [
        "ThermalConductivity", "InterfaceConductance", "VolumetricHeatSource"]
    assert [o.name for o in solve.outputs] == [_RISE]
    assert solve.schemes == {"transport_model": "fourier"}
    assert solve.is_executable_in_sympy is False
    assert "Temperature" not in {i.name for i in solve.inputs}


def test_tier_is_last_and_graph_carries_the_domain():
    g = build_graph_dict(DOMAINS)
    assert [t["name"] for t in g["tiers"]][-1] == "Device thermal"
    ids = {n["id"] for n in g["nodes"]}
    assert {"VolumetricHeatSource", _RISE} <= ids


def test_aliases_resolve():
    sem = build_semantics(build_graph_dict(DOMAINS))
    assert resolve("device-temperature-rise", sem)[0]["id"] == _RISE
    # Source edges are not map elements, so the alias names the solve only.
    assert {h["id"] for h in resolve("device-thermal", sem)} == set(_UIDS) - {
        "provide_volumetric_heat_source"}


def test_the_device_thermal_records_pass_the_gates_on_the_store_before_them():
    log = [json.loads(line) for line in (_MAP / "log.jsonl").read_text().splitlines()]
    uids = [_UIDS["VolumetricHeatSource"], _UIDS[_RISE],
            _UIDS["provide_volumetric_heat_source"], _UIDS[_SOLVE]]
    first = next(i for i, r in enumerate(log) if r["payload"].get("uid") == uids[0])
    new = log[first:first + len(uids)]
    assert [r["payload"]["uid"] for r in new] == uids
    assert [r["op"] for r in new] == ["add_node"] * 2 + ["add_edge"] * 2
    before = Store(_MAP).read(log[first - 1]["version"])
    records = [{"op": r["op"], "payload": r["payload"]} for r in new]
    assert validate_contribution(records, before) == []
    # The fifth record generalizes InterfaceConductance's description only.
    edit = log[first + len(uids)]
    assert edit["op"] == "edit_meta"
    assert edit["payload"]["uid"] == _INPUT_UIDS["InterfaceConductance"]
