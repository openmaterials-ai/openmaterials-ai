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

# 2 added the mode relation and the norm reduce. 3 added the band relation, with an
# axis series index and a requires record fact. 4 added the parity relation, with an
# axis source and a plot metric.
SCHEMA_VERSION = 4
# Index kinds that are a continuous axis, with the axis dimension.
AXIS_KINDS = {"omega_bin": FREQUENCY, "energy_bin": ENERGY, "mfp_bin": LENGTH,
              "timestep": TIME, "lag": TIME}
# The indices of one phonon mode: a mode plot draws one point per (q, nu).
_MODE_KINDS = {"qpoint", "branch"}
# Every promoted parameter is a view of a Structure value.
_PARAMETER_SOURCE = "Structure"
# A parity plot's operator compares the axis node with its value under this model.
_MODEL = "Potential"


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


def _resolve_axis(axis: dict, plot_id: str, quantities: dict, uids: dict, relation: str):
    """Pin the axis to the map. Return it, its Unit and the indices it leaves free.

    A band plot's x is the q index, drawn as a dimensionless path coordinate.
    """
    from omai.operator.registry import INDEX_KINDS
    from omai.representation.units import DIMENSIONLESS_UNIT, UNITS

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
        if relation == "band" and kind == "qpoint":
            dimension = DIMENSIONLESS_UNIT.dimension
        elif kind in AXIS_KINDS:
            dimension = AXIS_KINDS[kind]
        else:
            raise ValueError(f"{where}: index {axis['index']!r} is not a continuous axis")
        if not any(axis["index"] in indices for _, indices in quantity["fields"].values()):
            raise ValueError(f"{where} carries no index {axis['index']!r}")
        free = ()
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
        rule = axis.get("reduce", {}).get("rule")
        kinds = [INDEX_KINDS[i] for i in reduced]
        if rule == "mean_diagonal" and (len(reduced) != 2 or set(kinds) != {"cartesian"}):
            raise ValueError(f"{where}: mean_diagonal takes two cartesian indices")
        if rule == "norm" and kinds != ["cartesian"]:
            raise ValueError(f"{where}: norm takes one cartesian index")
        free = tuple(i for i in indices if i not in reduced)
        if "series" in axis and axis["series"] not in free:
            raise ValueError(f"{where}: series {axis['series']!r} is not a free index")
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


def _declared_units(node: str, field: str | None) -> set[str]:
    """The units every code that grounds ``node`` declares for ``field``."""
    from omai.map_data import _domains, space_specs

    return {spec.observable_units[field] for spec in space_specs(_domains())
            if spec.space.name == node and field in spec.observable_units}


def _functional_arity(op_id: str) -> int | None:
    """Argument count of the functional on the right of an operator's formula, else None."""
    from sympy.core.function import AppliedUndef

    from omai.map_data import _domains

    op = next(op for domain in _domains() for op in domain.edges if op.name == op_id)
    rhs = getattr(op.formula, "rhs", None)
    return len(rhs.args) if isinstance(rhs, AppliedUndef) else None


def _check_metric_unit(metric: dict, plot_id: str, axis: dict) -> None:
    """The metric's unit is the axes' unit by name and the unit every code that
    grounds it declares."""
    where = f"{plot_id}: metric {metric['node']}"
    if metric["unit"] != axis["unit"]:
        raise ValueError(f"{where}: unit {metric['unit']} is not the axes' unit {axis['unit']}")
    declared = _declared_units(metric["node"], metric["field"])
    if declared != {metric["unit"]}:
        raise ValueError(f"{where}: codes declare {sorted(declared)} for {metric['field']}, "
                         f"not {metric['unit']}")


def _check_shape(seed: dict, x: dict, y: dict, x_free: tuple, y_free: tuple,
                 x_unit, y_unit) -> None:
    where = seed["id"]
    if seed["relation"] == "parity":
        if ("index" in x or "index" in y or "reduce" in y or x["node"] != y["node"]
                or x.get("field") != y.get("field") or x["unit"] != y["unit"]):
            raise ValueError(f"{where}: a parity plot draws one field of one node in one unit "
                             "on both axes, with no reduce")
        if x["scale"] != "linear" or y["scale"] != "linear":
            raise ValueError(f"{where}: a parity plot's axes are linear")
        if (x.get("source"), y.get("source")) != ("reference", "model"):
            raise ValueError(f"{where}: a parity plot draws the reference on x and the model on y")
        if "metric" not in seed:
            raise ValueError(f"{where}: a parity plot quotes a metric")
        if y.get("requires") != {"structure_set": "sha256"}:
            raise ValueError(f"{where}: a parity plot requires the structure set's sha256 on "
                             "its y records")
        declared = _declared_units(x["node"], x.get("field"))
        if x["unit"] not in declared:
            raise ValueError(f"{where}: no code that grounds {x['node']} declares {x['unit']}, "
                             f"they declare {sorted(declared)}")
    elif seed["relation"] == "field":
        if "index" not in x or x["node"] != y["node"] or y_free != (x["index"],):
            raise ValueError(f"{where}: a field plot draws one node along its one free index")
        if x_unit.dimension.exponents and y_unit.dimension.exponents == tuple(
                -e for e in x_unit.dimension.exponents) and not math.isclose(
                x_unit.to_operator * y_unit.to_operator, 1.0):
            raise ValueError(f"{where}: a density per {x_unit.name} takes per_{x_unit.name}")
    elif seed["relation"] == "mode":
        from omai.operator.registry import INDEX_KINDS

        if ("index" in x or x["node"] == y["node"] or set(x_free) != set(y_free)
                or {INDEX_KINDS[i] for i in x_free} != _MODE_KINDS):
            raise ValueError(f"{where}: a mode plot draws two per-mode fields over the same "
                             "q point and branch")
    elif seed["relation"] == "band":
        from omai.operator.registry import INDEX_KINDS

        if (x.get("index_kind") != "qpoint" or x["node"] != y["node"] or "series" not in y
                or set(y_free) != {x["index"], y["series"]}
                or INDEX_KINDS[y["series"]] != "branch"):
            raise ValueError(f"{where}: a band plot draws one node along a q path, one line "
                             "per branch")
        if x["scale"] != "linear":
            raise ValueError(f"{where}: a band plot's path coordinate is linear")
        if y.get("requires") != {"q_layout": "path"}:
            raise ValueError(f"{where}: a band plot requires a q path on its y node")
    elif "index" in x or x_free or y_free or x["node"] == y["node"]:
        raise ValueError(f"{where}: a sweep plot draws two scalars of each instance")
    if seed["relation"] != "band" and ("series" in x or "series" in y):
        raise ValueError(f"{where}: series belongs to a band plot")
    if seed["relation"] not in ("band", "parity") and ("requires" in x or "requires" in y):
        raise ValueError(f"{where}: requires belongs to a band or parity plot")
    if seed["relation"] != "parity" and ("metric" in seed or "source" in x or "source" in y):
        raise ValueError(f"{where}: source and metric belong to a parity plot")
    if "series" in x or "requires" in x:
        raise ValueError(f"{where}: series and requires belong on the y axis")
    if "conditions" in y or (seed["relation"] != "sweep" and "conditions" in x):
        raise ValueError(f"{where}: conditions belong on the x axis of a sweep plot")


def _upstream(start: set[str], operators: dict) -> set[str]:
    """Every node some chain of operators feeds into a node of ``start``."""
    producers: dict[str, list[dict]] = {}
    for row in operators.values():
        for out in row["outputs"]:
            producers.setdefault(out, []).append(row)
    seen: set[str] = set()
    frontier = list(start)
    while frontier:
        for row in producers.get(frontier.pop(), ()):
            for node in row["inputs"]:
                if node not in seen:
                    seen.add(node)
                    frontier.append(node)
    return seen


def _producers(operators: dict) -> dict[str, list[dict]]:
    made: dict[str, list[dict]] = {}
    for row in operators.values():
        for out in row["outputs"]:
            made.setdefault(out, []).append(row)
    return made


def _sources(operators: dict) -> set[str]:
    """Conditions a run is given: nodes no operator derives, or that only provide_* supplies.

    Temperature, FillerVolumeFraction and MigrationBarrier are sources. MolarVolume,
    which a zero-input contraction derives from the cell, is not.
    """
    made = _producers(operators)
    nodes = {node for row in operators.values() for node in row["inputs"] + row["outputs"]}
    return {node for node in nodes
            if all(row["id"].startswith("provide_") and not row["inputs"]
                   for row in made.get(node, ()))}


def _on_every_route(x: str, node: str, made: dict, seen: frozenset = frozenset()) -> bool:
    """True when every chain of operators that derives ``node`` reads ``x``."""
    if node == x:
        return True
    rows = made.get(node, ())
    if not rows or node in seen:
        return False
    return all(any(_on_every_route(x, up, made, seen | {node}) for up in row["inputs"])
               for row in rows)


def _check_operators(seed: dict, x_node: str, y_node: str, operators: dict,
                     quantities: dict) -> None:
    """Each operator reads or writes both axes, with two exceptions. A mode or band
    plot's operator writes y. A parity plot's operator reads exactly the Potential
    and the axis node, writes the metric node, and its formula's error functional
    takes two arguments, the potential and the reference value of the axis node.

    A mode plot's operator writes y, and x is an input of it, on every route to
    one of its inputs, or made with one of them: Frequency for the total linewidth
    summed from channels, and for the participation ratio of the eigenvectors.

    The x of a sweep may instead be a source node that every route to one of the
    operator's inputs reads: kappa(T) is written by an operator that reads no
    Temperature, which enters through the heat capacity and the BTE.
    """
    made = _producers(operators)

    def row_reach(row: dict) -> set[str]:
        """Nodes on every route to one of the operator's inputs, or made alongside one."""
        out = set()
        for up in row["inputs"]:
            out |= {n for n in made if _on_every_route(n, up, made)}
            rows = made.get(up, ())
            if rows:
                out |= set.intersection(*(set(r["outputs"]) for r in rows))
        return out

    for op in seed["operators"]:
        row = operators.get(op["id"])
        if row is None:
            raise ValueError(f"{seed['id']}: {op['id']} is not an operator")
        if op["uid"] != row["uid"]:
            raise ValueError(f"{seed['id']}: reviewed operator uid of {op['id']} is stale; "
                             "re-review required")
        if seed["relation"] == "parity":
            metric = seed["metric"]["node"]
            if set(row["inputs"]) != {_MODEL, x_node} or metric not in row["outputs"]:
                raise ValueError(f"{seed['id']}: {op['id']} does not read exactly {_MODEL} "
                                 f"and {x_node} and write {metric}")
            arity = _functional_arity(op["id"])
            if arity != 2:
                raise ValueError(f"{seed['id']}: the error functional of {op['id']} takes "
                                 f"{arity} arguments, not the potential and the reference "
                                 f"{x_node} alone")
            continue
        if seed["relation"] in ("mode", "band") and y_node not in row["outputs"]:
            raise ValueError(f"{seed['id']}: {op['id']} does not write {y_node}")
        touched = set(row["inputs"]) | set(row["outputs"])
        for node in (x_node, y_node):
            via = _PARAMETER_SOURCE if quantities[node]["parameter"] is not None else node
            if node in touched or via in touched:
                continue
            if seed["relation"] == "mode" and node == x_node and node in row_reach(row):
                continue
            if (seed["relation"] == "sweep" and node == x_node and node in _sources(operators)
                    and any(_on_every_route(node, up, _producers(operators))
                            for up in row["inputs"])):
                continue
            hint = ""
            if node == x_node and seed["relation"] == "sweep":
                hint = ", nor has it upstream as a source"
            elif node == x_node and seed["relation"] == "mode":
                hint = ", nor is it on every route to an input or made with one"
            raise ValueError(f"{seed['id']}: {op['id']} neither reads nor writes {node}{hint}")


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
    if seeds.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported plot seed schema_version")
    jsonschema.Draft202012Validator(_read_resource("plot_bindings.schema.json")).validate(seeds)
    inventory = catalog_inventory()
    node_uids = {row["id"]: row["uid"] for row in inventory["nodes"]}
    operators = {row["id"]: row for row in inventory["operators"]}
    quantities = _quantities()

    plots = []
    for seed in seeds["plots"]:
        x, x_unit, x_free = _resolve_axis(seed["x"], seed["id"], quantities, node_uids,
                                          seed["relation"])
        y, y_unit, y_free = _resolve_axis(seed["y"], seed["id"], quantities, node_uids,
                                          seed["relation"])
        if "reduce" in x:
            raise ValueError(f"{seed['id']}: reduce belongs on the y axis")
        _check_shape(seed, x, y, x_free, y_free, x_unit, y_unit)
        plot = {**seed, "x": x, "y": y}
        if "metric" in seed:
            metric, _, free = _resolve_axis({**seed["metric"], "scale": "linear"}, seed["id"],
                                            quantities, node_uids, seed["relation"])
            if free:
                raise ValueError(f"{seed['id']}: metric {metric['node']} carries indices "
                                 f"{list(free)}, not one scalar")
            metric.pop("scale")
            plot["metric"] = metric
        _check_operators(seed, x["node"], y["node"], operators, quantities)
        if "metric" in seed:
            _check_metric_unit(seed["metric"], seed["id"], x)
        _check_references(seed)
        plots.append(plot)
    if len({p["id"] for p in plots}) != len(plots):
        raise ValueError("duplicate plot id")
    payload = {"schema_version": SCHEMA_VERSION, "plots": sorted(plots, key=lambda p: p["id"])}
    validate_plot_bindings(payload)
    return payload


def validate_plot_bindings(payload: dict) -> None:
    """Schema, plus the keys a build adds and the seeds lack."""
    jsonschema.Draft202012Validator(_read_resource("plot_bindings.schema.json")).validate(payload)
    for plot in payload["plots"]:
        for axis in (plot["x"], plot["y"]):
            if "dimension" not in axis or ("index" in axis) != ("index_kind" in axis):
                raise ValueError(f"{plot['id']}: {axis['node']} is not a built axis")
        if (plot["relation"] == "parity") != ("dimension" in plot.get("metric", {})):
            raise ValueError(f"{plot['id']}: a parity plot and only a parity plot has a built "
                             "metric")
        if plot["relation"] != "parity" and ("source" in plot["x"] or "source" in plot["y"]):
            raise ValueError(f"{plot['id']}: source belongs to a parity plot")
        if "conditions" in plot["y"] or (plot["relation"] != "sweep") == ("conditions" in plot["x"]):
            raise ValueError(f"{plot['id']}: a sweep plot, and only a sweep plot, names the "
                             "conditions that set x")
        if plot["relation"] == "sweep":
            _x_conditions(plot)


@lru_cache(maxsize=1)
def _packaged_bindings() -> dict:
    payload = _read_resource("plot_bindings.json")
    validate_plot_bindings(payload)
    return payload


def plot_bindings_for(element_id: str, *, kind: str | None = None) -> list[dict]:
    """Plots of a node (on either axis or as a metric) or of an operator, as copies."""
    if kind == "edge":
        kind = "operator"
    if kind not in (None, "node", "operator"):
        raise ValueError("kind must be node or operator")
    return copy.deepcopy([
        plot for plot in _packaged_bindings()["plots"]
        if (kind != "operator" and element_id in (
            plot["x"]["node"], plot["y"]["node"], plot.get("metric", {}).get("node")))
        or (kind != "node" and any(op["id"] == element_id for op in plot["operators"]))
    ])


ROLES = ("primary_result", "derived_physics")


@lru_cache(maxsize=1)
def _live_map() -> tuple[dict, dict, dict, frozenset, frozenset]:
    """Operators by id, node and operator uid or id -> id, sources and promoted parameters."""
    from omai.formula_bindings import catalog_inventory

    inventory = catalog_inventory()
    operators = {row["id"]: row for row in inventory["operators"]}
    node_ids = {row["uid"]: row["id"] for row in inventory["nodes"]}
    node_ids.update({row["id"]: row["id"] for row in inventory["nodes"]})
    op_ids = {row["uid"]: row["id"] for row in inventory["operators"]}
    op_ids.update({row["id"]: row["id"] for row in inventory["operators"]})
    parameters = frozenset(name for name, q in _quantities().items() if q["parameter"] is not None)
    return operators, node_ids, op_ids, frozenset(_sources(operators)), parameters


def plot_bindings_for_path(nodes, targets=None, operators=None) -> dict[str, list[dict]]:
    """The bound plots of a run, from the map nodes it recorded. Returns copies.

    ``nodes`` (ids or uids) are the quantities one run recorded, which fixes its
    formula path. ``operators`` (ids or uids), when the run states them, are the
    operators it ran. A plot belongs to the run when the run recorded its y node,
    recorded its x node or has x as a source node (a condition such as
    Temperature) or a promoted Structure parameter (such as CellVolume), and ran
    one of the plot's operators. A parity plot also needs its metric node
    recorded, whether or not the run states its operators. Without
    ``operators``, an operator counts as run when it writes a recorded node whose
    every producer the plot lists, or when the run recorded one of its outputs
    and all of its inputs (the Structure every run has aside) and no other
    producer of that output is fed as well. Where two
    routes are both fed, as an equation of state and elastic constants both give
    BulkModulus, the plot is left out unless ``operators`` names the route. A
    route whose inputs include the other's wins: Nan's model with its
    depolarization factors over Hasselman and Johnson's. The function cannot
    tell whether x varies across a run's instances, so a run at one temperature
    still gets kappa(T). A band plot's y carries requires {"q_layout": "path"}, a
    record fact the map cannot see: the caller drops it when that node's record
    holds a q mesh, not a path. A parity plot's y carries requires
    {"structure_set": "sha256"}: the caller drops it unless that node's record
    cites structure_set_sha256, the dataset it was evaluated on. The role is
    primary_result when the y node is a target or a plot operator writes one,
    derived_physics otherwise. The default targets are
    the recorded nodes that lie upstream of no other recorded node. Plots are
    ordered by how far upstream of a target their y node lies, then by id. No code
    or engine name enters.
    """
    live, node_ids, op_ids, sources, parameters = _live_map()
    nodes, targets, operators = (
        (arg,) if isinstance(arg, str) else arg for arg in (nodes, targets, operators))
    try:
        recorded = {node_ids[n] for n in nodes}
        wanted = None if targets is None else {node_ids[t] for t in targets}
    except KeyError as err:
        raise ValueError(f"{err.args[0]!r} is not a map node") from None
    try:
        ran = None if operators is None else {op_ids[o] for o in operators}
    except KeyError as err:
        raise ValueError(f"{err.args[0]!r} is not an operator") from None
    if not recorded:
        raise ValueError("a run records at least one node")
    if wanted is None:
        feeds = set().union(*(_upstream({node}, live) for node in recorded))
        wanted = recorded - feeds
    elif not wanted:
        raise ValueError("name at least one target, or leave targets out")
    elif not wanted <= recorded:
        raise ValueError(f"targets {sorted(wanted - recorded)} were not recorded")
    made = _producers(live)

    def fed(row: dict) -> bool:
        return all(n in recorded or n == _PARAMETER_SOURCE for n in row["inputs"])

    def did_run(name: str, names: set[str]) -> bool:
        row = live.get(name)
        if row is None:
            raise ValueError(f"packaged plot bindings name {name!r}, which this map lacks")
        if ran is not None:
            return name in ran
        outs = [out for out in row["outputs"] if out in recorded]
        if any(made[out] == [row] for out in outs):
            return True
        if any(names >= {r["id"] for r in made[out]} for out in outs):
            return True
        if not outs or not fed(row):
            return False
        # Another producer of the same node that the records also feed, and whose
        # inputs are not a strict subset of these, leaves the route undecided.
        mine = set(row["inputs"])
        return not any(other is not row and fed(other) and not set(other["inputs"]) < mine
                       for out in outs for other in made[out])

    depth = dict.fromkeys(wanted, 0)
    frontier = sorted(wanted)
    while frontier:
        later = []
        for node in frontier:
            for row in made.get(node, ()):
                for up in row["inputs"]:
                    if up not in depth:
                        depth[up] = depth[node] + 1
                        later.append(up)
        frontier = sorted(later)

    out: dict[str, list[dict]] = {role: [] for role in ROLES}
    for plot in _packaged_bindings()["plots"]:
        x, y = plot["x"]["node"], plot["y"]["node"]
        if y not in recorded or not (x in recorded or x in sources or x in parameters):
            continue
        if "metric" in plot and plot["metric"]["node"] not in recorded:
            continue
        bound = {op["id"] for op in plot["operators"]}
        names = [name for name in sorted(bound) if did_run(name, bound)]
        if not names:
            continue
        writes_target = any(set(live[name]["outputs"]) & wanted for name in names)
        out["primary_result" if y in wanted or writes_target else "derived_physics"].append(plot)
    for role, plots in out.items():
        plots.sort(key=lambda p: (depth.get(p["y"]["node"], len(depth) + 1), p["id"]))
        out[role] = copy.deepcopy(plots)
    return out


# A sweep line needs this many distinct x. One distinct x is drawn as a marker
# with its replica spread and no line.
MIN_LINE_POINTS = 2


def _x_conditions(plot: dict) -> list[str]:
    """The conditions that set a sweep's x, as its binding names them in
    ``x.conditions``: a list of distinct non-empty keys, [] for none. A
    Temperature x is set by exactly omai.derived.TEMPERATURE_KEYS."""
    from omai.derived import TEMPERATURE_KEYS

    conditions = plot["x"].get("conditions")
    if (not isinstance(conditions, list) or len(set(conditions)) != len(conditions)
            or not all(isinstance(k, str) and k for k in conditions)):
        raise ValueError(f"{plot.get('id')}: a sweep plot names the conditions that set x in "
                         "x.conditions, distinct keys, [] for none")
    if plot["x"]["node"] == "Temperature" and conditions != list(TEMPERATURE_KEYS):
        raise ValueError(f"{plot.get('id')}: the conditions that set Temperature are exactly "
                         f"{list(TEMPERATURE_KEYS)}")
    return conditions


def _utf16(s: str) -> bytes:
    """s as UTF-16 code units, big-endian, so bytes compare as JavaScript's
    default string compare and Array.prototype.sort() order strings."""
    return s.encode("utf-16-be", "surrogatepass")


def _canonical_json(v) -> str:
    """The canonical JSON of a condition value: object keys sorted by UTF-16
    code units, no spaces, non-ASCII kept, and every number at every depth
    written as JavaScript's String(number) writes it (omai.map_data.js_number),
    so 300 and 300.0 give one string. A boolean is not a number. Raises
    ValueError, whose text is the reason a run is not placed, on NaN, an
    infinity, an integer no double can hold, an object key that is not a
    string, or a value JSON has no form for."""
    from omai.map_data import js_number

    if isinstance(v, bool) or v is None or isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, int) and _number(v) is None:
        raise ValueError("a condition holds a number no double can hold")
    if isinstance(v, (int, float)):
        if _number(v) is None:
            raise ValueError(f"a condition is not JSON: {v!r} is not a finite number")
        return js_number(v)
    if isinstance(v, dict):
        bad = next((k for k in v if not isinstance(k, str)), None)
        if bad is not None:
            raise ValueError(f"a condition object has the key {bad!r:.40}, which is not a string")
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _canonical_json(v[k])
                              for k in sorted(v, key=_utf16)) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_canonical_json(x) for x in v) + "]"
    raise ValueError(f"a condition is not JSON: {type(v).__name__} has no JSON form")


def _number(v) -> float | None:
    """v as a finite float, else None. A boolean is not a number."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        x = float(v)
    except OverflowError:
        return None
    return x if math.isfinite(x) else None


def _mean(ys: list[float]) -> float:
    """The replicas' mean, summed left to right in run order as JavaScript adds.
    Python 3.12 compensates sum() over floats and 3.11 does not, so sum() would
    give different bits on the two."""
    t = 0.0
    for y in ys:
        t += y
    return t / len(ys)


def sweep_curves(runs, plot: dict) -> dict:
    """Join the runs of a sweep binding into curves, one point per run.

    Each run is a mapping with ``material``, ``code`` (the name of the code
    that made it, its version being a condition), ``conditions`` and
    ``values`` ({map node id: number}, the nodes it recorded). y is
    ``values[y node]``. x is ``values[x node]`` when the run recorded it, and
    a recorded Temperature must be above 0 K.
    Otherwise, only for a source or a Structure parameter, x is a condition
    the binding names in ``x.conditions``: Temperature as
    omai.derived.temperature_k reads ``temperature_K`` and ``T``, any other x
    from the first key of the list the run states. A derived x, such as
    CureConversion, is never read from a condition. The caller cannot add a
    key: the list is the binding's.

    The join key is the material, the code and the conditions less the keys
    in ``x.conditions`` and, under a mean_diagonal y, less a ``component`` of
    mean_diagonal.
    Runs share a curve when the canonical JSON of their keys is equal (see
    _canonical_json), so numbers compare by value at every depth. Runs at one
    x on one curve are replicas of one point, never joined by a line: the
    point keeps every y and their mean, summed left to right in run order. A curve is drawable as a line with
    MIN_LINE_POINTS distinct x or more. A run with no material, no code, no
    finite number for y or x, conditions with no canonical JSON (a non-finite
    number, an integer no double can hold, a key that is not a string), or,
    under a mean_diagonal y, a ``component`` other than mean_diagonal, is
    returned under ``unplaced`` with the reason. Returns {"curves":
    [{material, code, conditions, points, drawable}], "unplaced": [{run,
    reason}]}, curves ordered by the canonical JSON of their key compared as
    UTF-16 code units, points by x.
    """
    from omai.derived import TEMPERATURE_KEYS, temperature_k

    if plot.get("relation") != "sweep":
        raise ValueError(f"{plot.get('id')} is a {plot.get('relation')} plot, not a sweep")
    _, _, _, sources, parameters = _live_map()
    x_node, y_node = plot["x"]["node"], plot["y"]["node"]
    given = x_node in sources or x_node in parameters
    x_conditions = _x_conditions(plot)
    dropped = set(x_conditions)
    whole = plot["y"].get("reduce", {}).get("rule") == "mean_diagonal"

    def x_of(values: dict, conditions: dict) -> float | None:
        x = _number(values.get(x_node))
        if x is not None or not given:
            return x
        if x_node == "Temperature" and any(k in conditions for k in TEMPERATURE_KEYS):
            return temperature_k(conditions)
        key = next((k for k in x_conditions if k in conditions), None)
        return None if key is None else _number(conditions[key])

    curves: dict = {}
    unplaced = []
    for i, run in enumerate(runs):
        conditions = run.get("conditions") or {}
        values = run.get("values") or {}
        material, code = run.get("material"), run.get("code")
        y = _number(values.get(y_node))
        x = None
        if not isinstance(material, str) or not material:
            reason = "no material"
        elif not isinstance(code, str) or not code:
            reason = "no code"
        elif y is None:
            reason = f"no number for {y_node}"
        elif whole and conditions.get("component", "mean_diagonal") != "mean_diagonal":
            reason = f"component {conditions['component']!r} is one element, not the mean"
        elif x_node in values and _number(values[x_node]) is None:
            # a recorded x slot that holds no finite number never falls back to a condition
            reason = f"the recorded {x_node} is not a finite number"
        elif x_node == "Temperature" and (t := _number(values.get(x_node))) is not None and t <= 0:
            # temperature_k refuses a condition at or below 0 K, and a record the same
            reason = "Temperature at or below 0 K"
        elif (x := x_of(values, conditions)) is None:
            reason = f"no number for {x_node}"
        else:
            reason = None
        if reason is not None:
            unplaced.append({"run": i, "reason": reason})
            continue
        kept = {k: v for k, v in conditions.items() if k not in dropped
                and not (whole and k == "component" and v == "mean_diagonal")}
        try:
            key = _canonical_json({"code": code, "conditions": kept, "material": material})
        except ValueError as err:
            unplaced.append({"run": i, "reason": str(err)})
            continue
        curve = curves.setdefault(key, {
            "material": material, "code": code, "conditions": kept, "points": {}})
        point = curve["points"].setdefault(x, {"x": x, "y": [], "runs": []})
        point["y"].append(y)
        point["runs"].append(i)

    out = []
    for key in sorted(curves, key=_utf16):
        curve = curves[key]
        points = [{**p, "y_mean": _mean(p["y"])} for _, p in sorted(curve["points"].items())]
        out.append({**curve, "points": points, "drawable": len(points) >= MIN_LINE_POINTS})
    return {"curves": out, "unplaced": unplaced}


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
    _live_map.cache_clear()
    print(f"{len(payload['plots'])} plots")


if __name__ == "__main__":
    main()
