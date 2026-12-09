"""Plots bound to map operators, kept outside map identities.

A binding names the axes of one plot as map quantities with a unit and a
scale, and the operators whose output or input that plot shows. Every code
mapped to those operators can draw it. The authored seeds carry the reviewed
node and operator uids: a re-minted identity stops the build until a person
reviews the plot again.

A reference names a figure of a paper, the copy it was checked on with its
sha256, its PDF page and the opening words of its caption. A person runs
``python -m omai.paper_parser.figures`` on that copy before committing it.
The build checks only the quote's length.

Regenerate: ``python -m omai.plot_bindings``. Check: ``--check``.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from functools import lru_cache
from importlib import resources
from pathlib import Path

import jsonschema

from omai.operator.dimensions import ENERGY, FREQUENCY, LENGTH, TIME

_REPO = Path(__file__).resolve().parents[1]
_DATA = resources.files("omai").joinpath("data")
_OUTPUTS = ("omai/data/plot_bindings.json", "docs/data/plot_bindings.json")

# Index kinds that are a continuous axis, with the axis dimension.
AXIS_KINDS = {"omega_bin": FREQUENCY, "energy_bin": ENERGY, "mfp_bin": LENGTH,
              "timestep": TIME, "lag": TIME}
# Every promoted parameter is a view of a Structure value.
_PARAMETER_SOURCE = "Structure"


def _read_resource(name: str) -> dict:
    return json.loads(_DATA.joinpath(name).read_text(encoding="utf-8"))


def _quantities() -> dict[str, dict]:
    """Node name -> {fields: {name: (Dimension, indices)}, parameter: dimension name or None}."""
    from omai.map_data import _domains

    out: dict[str, dict] = {}
    for domain in _domains():
        for space in domain.nodes:
            out[space.name] = {"fields": {f.name: (f.dimension, f.indices) for f in space.fields},
                               "parameter": None}
        for promo in domain.param_promotions:
            out.setdefault(promo[0], {"fields": {}, "parameter": promo[3]})
    return out


def _resolve_axis(axis: dict, plot_id: str, quantities: dict, uids: dict):
    """Pin the axis to the map; return it, its Unit and the indices it leaves free."""
    from omai.operator.registry import INDEX_KINDS
    from omai.representation.units import UNITS

    where = f"{plot_id}: {axis['node']}"
    if axis["node"] not in uids or axis["node"] not in quantities:
        raise ValueError(f"{where} is not a map node")
    if axis["node_uid"] != uids[axis["node"]]:
        raise ValueError(f"{where}: reviewed node uid is stale; re-review required")
    unit = UNITS.get(axis["unit"])
    if unit is None:
        raise ValueError(f"{where}: unit {axis['unit']!r} is not registered")
    quantity = quantities[axis["node"]]
    out = copy.deepcopy(axis)

    if "index" in axis:
        kind = INDEX_KINDS.get(axis["index"])
        if kind not in AXIS_KINDS:
            raise ValueError(f"{where}: index {axis['index']!r} is not a continuous axis")
        if not any(axis["index"] in indices for _, indices in quantity["fields"].values()):
            raise ValueError(f"{where} carries no index {axis['index']!r}")
        dimension, free = AXIS_KINDS[kind], ()
        out["index_kind"] = kind
    elif quantity["parameter"] is None:
        fields = quantity["fields"]
        name = axis.get("field") or (next(iter(fields)) if len(fields) == 1 else None)
        if name not in fields:
            raise ValueError(f"{where}: name one field of {sorted(fields)}")
        dimension, indices = fields[name]
        out["field"] = name
        reduced = axis.get("reduce", {}).get("indices", [])
        if not set(reduced) <= set(indices):
            raise ValueError(f"{where}: reduces indices it does not carry")
        if reduced and (len(reduced) != 2 or {INDEX_KINDS[i] for i in reduced} != {"cartesian"}):
            raise ValueError(f"{where}: mean_diagonal takes two cartesian indices")
        free = tuple(i for i in indices if i not in reduced)
    else:
        if "field" in axis or "reduce" in axis:
            raise ValueError(f"{where} is a scalar parameter with no fields")
        if unit.dimension.name != quantity["parameter"]:
            raise ValueError(f"{where}: unit {unit.name} is not {quantity['parameter']}")
        dimension, free = unit.dimension, ()
    if unit.dimension != dimension:
        raise ValueError(f"{where}: unit {unit.name} is {unit.dimension.name}, "
                         f"not {dimension.name}")
    out["dimension"] = unit.dimension.name
    return out, unit, free


def _check_shape(seed: dict, x: dict, y: dict, x_free: tuple, y_free: tuple,
                 x_unit, y_unit) -> None:
    where = seed["id"]
    if seed["relation"] == "field":
        if "index" not in x or x["node"] != y["node"] or y_free != (x["index"],):
            raise ValueError(f"{where}: a field plot draws one node along its one free index")
        if x_unit.dimension.exponents and y_unit.dimension.exponents == tuple(
                -e for e in x_unit.dimension.exponents) and not math.isclose(
                x_unit.to_operator * y_unit.to_operator, 1.0):
            raise ValueError(f"{where}: a density per {x_unit.name} takes per_{x_unit.name}")
    elif "index" in x or x_free or y_free or x["node"] == y["node"]:
        raise ValueError(f"{where}: a sweep plot draws two scalars of each instance")


def _check_operators(seed: dict, nodes: set[str], operators: dict, quantities: dict) -> None:
    for op in seed["operators"]:
        row = operators.get(op["id"])
        if row is None:
            raise ValueError(f"{seed['id']}: {op['id']} is not an operator")
        if op["uid"] != row["uid"]:
            raise ValueError(f"{seed['id']}: reviewed operator uid of {op['id']} is stale; "
                             "re-review required")
        touched = set(row["inputs"]) | set(row["outputs"])
        for node in nodes:
            via = _PARAMETER_SOURCE if quantities[node]["parameter"] is not None else node
            if node not in touched and via not in touched:
                raise ValueError(f"{seed['id']}: {op['id']} neither reads nor writes {node}")


def _check_references(seed: dict) -> None:
    """Quote length only. Figure, page and quote were checked by hand on the copy."""
    if not seed.get("references"):
        return
    from omai.paper_parser.figures import MAX_QUOTE_WORDS, MIN_QUOTE_WORDS, quote_words

    for ref in seed["references"]:
        words = quote_words(ref["quote"])
        if not MIN_QUOTE_WORDS <= words <= MAX_QUOTE_WORDS:
            raise ValueError(f"{seed['id']}: quote of {ref['copy']} needs {MIN_QUOTE_WORDS} to "
                             f"{MAX_QUOTE_WORDS} words, it has {words}")


def build_plot_bindings(seeds: dict | None = None) -> dict:
    """Resolve authored seeds against the live map."""
    from omai.formula_bindings import catalog_inventory

    seeds = copy.deepcopy(_read_resource("plot_binding_seeds.json") if seeds is None else seeds)
    if seeds.get("schema_version") != 1:
        raise ValueError("unsupported plot seed schema_version")
    jsonschema.Draft202012Validator(_read_resource("plot_bindings.schema.json")).validate(seeds)
    inventory = catalog_inventory()
    node_uids = {row["id"]: row["uid"] for row in inventory["nodes"]}
    operators = {row["id"]: row for row in inventory["operators"]}
    quantities = _quantities()

    plots = []
    for seed in seeds["plots"]:
        x, x_unit, x_free = _resolve_axis(seed["x"], seed["id"], quantities, node_uids)
        y, y_unit, y_free = _resolve_axis(seed["y"], seed["id"], quantities, node_uids)
        if "reduce" in x:
            raise ValueError(f"{seed['id']}: reduce belongs on the y axis")
        _check_shape(seed, x, y, x_free, y_free, x_unit, y_unit)
        _check_operators(seed, {x["node"], y["node"]}, operators, quantities)
        _check_references(seed)
        plots.append({**seed, "x": x, "y": y})
    if len({p["id"] for p in plots}) != len(plots):
        raise ValueError("duplicate plot id")
    payload = {"schema_version": 1, "plots": sorted(plots, key=lambda p: p["id"])}
    validate_plot_bindings(payload)
    return payload


def validate_plot_bindings(payload: dict) -> None:
    """Schema, plus the keys a build adds and the seeds lack."""
    jsonschema.Draft202012Validator(_read_resource("plot_bindings.schema.json")).validate(payload)
    for plot in payload["plots"]:
        for axis in (plot["x"], plot["y"]):
            if "dimension" not in axis or ("index" in axis) != ("index_kind" in axis):
                raise ValueError(f"{plot['id']}: {axis['node']} is not a built axis")


@lru_cache(maxsize=1)
def _packaged_bindings() -> dict:
    payload = _read_resource("plot_bindings.json")
    validate_plot_bindings(payload)
    return payload


def plot_bindings_for(element_id: str, *, kind: str | None = None) -> list[dict]:
    """Plots of a node (on either axis) or of an operator; a copy, safe to mutate."""
    if kind == "edge":
        kind = "operator"
    if kind not in (None, "node", "operator"):
        raise ValueError("kind must be node or operator")
    return copy.deepcopy([
        plot for plot in _packaged_bindings()["plots"]
        if (kind != "operator" and element_id in (plot["x"]["node"], plot["y"]["node"]))
        or (kind != "node" and any(op["id"] == element_id for op in plot["operators"]))
    ])


def _text(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="check committed files without writing")
    args = parser.parse_args()
    payload = build_plot_bindings()
    for rel in _OUTPUTS:
        path = _REPO / rel
        if not args.check:
            path.write_text(_text(payload))
        elif path.read_text() != _text(payload):
            raise SystemExit(f"stale plot bindings: {rel}; run python -m omai.plot_bindings")
    _packaged_bindings.cache_clear()
    print(f"{len(payload['plots'])} plots")


if __name__ == "__main__":
    main()
