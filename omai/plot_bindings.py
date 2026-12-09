"""Plots bound to map operators, kept outside map identities.

A binding names the axes of one plot as map quantities with a unit and a
scale, and the operators whose output or input that plot shows. Every code
mapped to those operators can draw it. Node and operator uids are pinned, so a
re-minted identity fails the check instead of moving a plot silently.

Regenerate: ``python -m omai.plot_bindings``. Check: ``--check``.
"""
from __future__ import annotations

import argparse
import copy
import json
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


def _read_resource(name: str) -> dict:
    return json.loads(_DATA.joinpath(name).read_text(encoding="utf-8"))


def _quantities() -> dict[str, dict]:
    """Node name -> {fields: {name: (dimension, indices)}, dimension} from the live map."""
    from omai.map_data import _domains

    out: dict[str, dict] = {}
    for domain in _domains():
        for space in domain.nodes:
            out[space.name] = {"fields": {f.name: (f.dimension, f.indices) for f in space.fields}}
        for promo in domain.param_promotions:
            if len(promo) >= 4 and promo[3]:
                out.setdefault(promo[0], {"fields": {}, "dimension": promo[3]})
    return out


def _resolve_axis(axis: dict, plot_id: str, quantities: dict, uids: dict) -> tuple[dict, tuple[str, ...]]:
    """Pin the axis to the map; return it and the indices it leaves free."""
    from omai.operator.registry import INDEX_KINDS
    from omai.representation.units import UNITS

    where = f"{plot_id}: {axis['node']}"
    if axis["node"] not in uids:
        raise ValueError(f"{where} is not a map node")
    unit = UNITS.get(axis["unit"])
    if unit is None:
        raise ValueError(f"{where}: unit {axis['unit']!r} is not registered")
    quantity = quantities[axis["node"]]
    out = {**axis, "node_uid": uids[axis["node"]]}

    if "index" in axis:
        kind = INDEX_KINDS.get(axis["index"])
        if kind not in AXIS_KINDS:
            raise ValueError(f"{where}: index {axis['index']!r} is not a continuous axis")
        if not any(axis["index"] in indices for _, indices in quantity["fields"].values()):
            raise ValueError(f"{where} carries no index {axis['index']!r}")
        dimension, free = AXIS_KINDS[kind], ()
        out["index_kind"] = kind
    elif quantity["fields"]:
        fields = quantity["fields"]
        name = axis.get("field") or (next(iter(fields)) if len(fields) == 1 else None)
        if name not in fields:
            raise ValueError(f"{where}: name one field of {sorted(fields)}")
        dimension, indices = fields[name]
        out["field"] = name
        reduced = tuple(axis.get("reduce", {}).get("indices", ()))
        if not set(reduced) <= set(indices):
            raise ValueError(f"{where}: reduces indices it does not carry")
        if axis.get("reduce", {}).get("rule") == "mean_diagonal" and (
                len(reduced) != 2 or {INDEX_KINDS[i] for i in reduced} != {"cartesian"}):
            raise ValueError(f"{where}: mean_diagonal takes two cartesian indices")
        free = tuple(i for i in indices if i not in reduced)
    else:
        if "field" in axis or "reduce" in axis:
            raise ValueError(f"{where} is a scalar parameter with no fields")
        dimension, free = None, ()
        if unit.dimension.name != quantity["dimension"]:
            raise ValueError(f"{where}: unit {unit.name} is not {quantity['dimension']}")
    if dimension is not None and unit.dimension != dimension:
        raise ValueError(f"{where}: unit {unit.name} is {unit.dimension.name}, not {dimension.name}")
    out["dimension"] = unit.dimension.name
    return out, free


def build_plot_bindings(seeds: dict | None = None) -> dict:
    """Resolve authored seeds against the live map."""
    from omai.formula_bindings import catalog_inventory

    seeds = _read_resource("plot_binding_seeds.json") if seeds is None else seeds
    if seeds.get("schema_version") != 1:
        raise ValueError("unsupported plot seed schema_version")
    inventory = catalog_inventory()
    node_uids = {row["id"]: row["uid"] for row in inventory["nodes"]}
    operators = {row["id"]: row for row in inventory["operators"]}
    quantities = _quantities()

    plots = []
    for seed in seeds["plots"]:
        x, x_free = _resolve_axis(seed["x"], seed["id"], quantities, node_uids)
        y, y_free = _resolve_axis(seed["y"], seed["id"], quantities, node_uids)
        if seed["relation"] == "field":
            if "index" not in x or x["node"] != y["node"] or y_free != (x["index"],):
                raise ValueError(f"{seed['id']}: a field plot draws one node along its one free index")
        elif "index" in x or x_free or y_free:
            raise ValueError(f"{seed['id']}: a sweep plot draws scalars of separate instances")
        bound = []
        for name in seed["operators"]:
            row = operators.get(name)
            if row is None:
                raise ValueError(f"{seed['id']}: {name} is not an operator")
            if y["node"] not in row["inputs"] + row["outputs"]:
                raise ValueError(f"{seed['id']}: {name} neither reads nor writes {y['node']}")
            bound.append({"id": name, "uid": row["uid"]})
        plots.append({**seed, "operators": bound, "x": x, "y": y})
    if len({p["id"] for p in plots}) != len(plots):
        raise ValueError("duplicate plot id")
    return {"schema_version": 1, "plots": sorted(plots, key=lambda p: p["id"])}


def validate_plot_bindings(payload: dict) -> None:
    jsonschema.Draft202012Validator(_read_resource("plot_bindings.schema.json")).validate(payload)


@lru_cache(maxsize=1)
def _packaged_bindings() -> dict:
    payload = _read_resource("plot_bindings.json")
    validate_plot_bindings(payload)
    return payload


def plot_bindings_for(element_id: str, *, kind: str | None = None) -> list[dict]:
    """Plots of a node (on either axis) or of an operator; a copy, safe to mutate."""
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
    parser.add_argument("--check", action="store_true", help="check committed files without writing")
    args = parser.parse_args()
    payload = build_plot_bindings()
    validate_plot_bindings(payload)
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
