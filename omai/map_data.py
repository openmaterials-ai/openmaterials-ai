"""Unified map data builders over one or more Domains."""
from __future__ import annotations

import html as _html
import importlib
import json
import math
import pkgutil
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import ModuleType
from urllib.parse import quote

import sympy as sp

from omai.operator.identity import edge_id, node_id, parameter_node_id
from omai.operator.operator import Operator
from omai.operator.space import ObservableSpace, Space

_DOCS = Path(__file__).resolve().parents[1] / "docs"


@dataclass(frozen=True)
class Domain:
    """One physics domain's contribution to the unified map."""
    name: str
    nodes: tuple[Space, ...]
    edges: tuple[Operator, ...]
    symbols: dict[str, str]
    # (node_id, latex_symbol, sympy_symbol_or_indexedbase[, dimension_name]) promoted to parameter nodes
    param_promotions: tuple[tuple[str, str, object], ...]
    representation_package: ModuleType
    # Ordered (tier_name, one_line_description) in domain order; drives the
    # map's band order. Default empty for domains that declare no tiers.
    tiers: tuple[tuple[str, str], ...] = ()


def _layers(domains: tuple[Domain, ...]) -> dict[str, int]:
    producer = {}
    for d in domains:
        for op in d.edges:
            for out in op.outputs:
                producer[out.name] = op
    cache: dict[str, int] = {}

    def layer_of(name: str) -> int:
        if name in cache:
            return cache[name]
        op = producer.get(name)
        if op is None or not getattr(op, "inputs", None):
            cache[name] = 0
            return 0
        cache[name] = 1 + max(layer_of(i.name) for i in op.inputs)
        return cache[name]

    for d in domains:
        for s in d.nodes:
            layer_of(s.name)
    return cache


def merged_symbols(domains) -> dict[str, str]:
    """Node name -> the LaTeX symbol the map draws, later domains winning."""
    symbols: dict[str, str] = {}
    for d in domains:
        symbols.update(d.symbols)
    return symbols


def operator_latex(op, symbols: dict[str, str]) -> str | None:
    """The LaTeX the map shows for an operator's formula, None when it has none.

    An identity written ``sp.Eq(x, x)`` evaluates to sympy's ``true``, which
    prints as \\text{True}. The map shows it as output = input instead, each
    node's symbol with its field's indices. The formula itself is untouched,
    because the edge id hashes its srepr. Display only: no id reads this."""
    formula = getattr(op, "formula", None)
    if formula is None:
        return None
    if formula is sp.false:
        raise ValueError(f"{op.name}: the formula evaluates to False")
    if formula is not sp.true:
        return sp.latex(formula)
    if len(op.inputs) != 1 or len(op.outputs) != 1:
        raise ValueError(f"{op.name}: an identity maps one input to one output")
    (src,), (dst,) = op.inputs, op.outputs
    if len(src.fields) != 1 or len(dst.fields) != 1:
        raise ValueError(f"{op.name}: an identity relates two single-field nodes")
    idx = [sp.Symbol(i) for i in dst.fields[0].indices]

    def term(space, indices):
        name = symbols.get(space.name, space.name)
        return sp.IndexedBase(name)[indices] if indices else sp.Symbol(name)

    lhs = term(dst, idx)
    if tuple(src.fields[0].indices) == tuple(dst.fields[0].indices):
        rhs = term(src, idx)
    elif not src.fields[0].indices and len(idx) == 2:
        # an isotropic scalar sits on the diagonal of the tensor
        rhs = term(src, []) * sp.KroneckerDelta(*idx)
    else:
        raise ValueError(f"{op.name}: no identity between the indices "
                         f"{src.fields[0].indices} and {dst.fields[0].indices}")
    return sp.latex(sp.Eq(lhs, rhs, evaluate=False))


def build_graph_dict(domains: tuple[Domain, ...]) -> dict:
    layers = _layers(domains)
    symbols = merged_symbols(domains)

    # All producing formulas per node (Pattern C nodes have several producers;
    # the site must show every branch, labeled by its operator). "formula"
    # stays the first producer's latex for back-compat consumers.
    target_formula: dict[str, str] = {}
    target_formulas: dict[str, list[dict]] = {}
    for d in domains:
        for op in d.edges:
            try:
                latex = operator_latex(op, symbols)
            except Exception:
                latex = None
            for o in op.outputs:
                if latex:
                    if o.name not in target_formula:
                        target_formula[o.name] = latex
                    target_formulas.setdefault(o.name, []).append(
                        {"op": op.name, "latex": latex})

    nodes, seen = [], set()
    for d in domains:
        for s in d.nodes:
            if s.name in seen:
                continue
            seen.add(s.name)
            nodes.append({
                "id": s.name,
                "type": "observable" if isinstance(s, ObservableSpace) else "hidden",
                "layer": layers.get(s.name, 0),
                "kind": "symbolic",
                "symbol": symbols.get(s.name, s.name),
                "formula": target_formula.get(s.name),
                "formulas": target_formulas.get(s.name, []),
                "tier": s.tier,
                "uid": node_id(s),
                # former uids of a re-minted node, only where there are any
                **({"aliases": list(s.aliases)} if s.aliases else {}),
                # former names (ns:Name from an overlay), only where there are any
                **({"names": list(s.names)} if s.names else {}),
            })

    # Content-addressed edge uid per operator name, per domain. Several links
    # can share an operator (a multi-input edge emits one link per input-output
    # pair); those links carry the same uid because the uid identifies the
    # OPERATOR, not the individual arrow.
    links: list[dict] = []
    seen_links: set[tuple] = set()
    for d in domains:
        edge_uid = {op.name: edge_id(op, node_id) for op in d.edges}
        for op in d.edges:
            for i in op.inputs:
                for o in op.outputs:
                    key = (i.name, o.name, op.name)
                    if key not in seen_links:
                        seen_links.add(key)
                        links.append({"source": i.name, "target": o.name,
                                      "op": op.name, "uid": edge_uid[op.name]})

    def _uses(formula, sym):
        if formula is None:
            return False
        if sym in formula.free_symbols:
            return True
        return isinstance(sym, sp.IndexedBase) and sym in formula.atoms(sp.IndexedBase)

    for d in domains:
        for pid, psym, sobj, *rest in d.param_promotions:
            if pid in seen:
                continue
            # Consumers are collected across EVERY domain's edges, not only the
            # promoting domain's: a promoted parameter (e.g. CellVolume) may be
            # read by a formula in another domain (e.g. the thermodynamic-identity
            # V_m = N_A V_cell), and its provide_ presentation link must still be
            # drawn to that cross-domain consumer.
            consumers, seen_c = [], set()
            for dd in domains:
                for op in dd.edges:
                    if _uses(getattr(op, "formula", None), sobj):
                        for o in op.outputs:
                            if o.name not in seen_c:
                                seen_c.add(o.name)
                                consumers.append(o.name)
            if not consumers:
                continue
            seen.add(pid)
            dim_name = rest[0] if rest else None
            nodes.append({"id": pid, "type": "parameter", "layer": 0,
                          "kind": "symbolic", "symbol": psym, "formula": None,
                          "tier": "Sources", "uid": parameter_node_id(pid, dim_name)})
            for c in consumers:
                param_key = (pid, c, "provide_" + pid)
                if param_key not in seen_links:
                    seen_links.add(param_key)
                    # Parameter links are presentation artifacts of promotion,
                    # not operators, so they carry no edge uid.
                    links.append({"source": pid, "target": c, "op": "provide_" + pid,
                                  "kind": "param", "uid": None})

    tiers, seen_tiers = [], set()
    for d in domains:
        for name, desc in d.tiers:
            if name in seen_tiers:
                continue
            seen_tiers.add(name)
            tiers.append({"name": name, "order": len(tiers), "description": desc})

    kept = [k for n in nodes for k in n.get("names", ())]
    if not all(":" in k for k in kept):
        raise ValueError("a kept node name is ns:Name")
    named = [n["id"] for n in nodes] + kept
    if len(named) != len(set(named)):
        raise ValueError("node names and kept names are unique")
    return {"nodes": nodes, "links": links, "tiers": tiers}


def space_specs(domains: tuple[Domain, ...]):
    """Every public SpaceRepresentationSpec of the domains' representation packages,
    in package, module and attribute order."""
    from omai.representation.adapter import SpaceRepresentationSpec

    for d in domains:
        pkg = d.representation_package
        for m in pkgutil.iter_modules(pkg.__path__):
            mod = importlib.import_module(f"{pkg.__name__}.{m.name}")
            for attr in dir(mod):
                if attr.startswith("_"):
                    continue
                obj = getattr(mod, attr)
                if isinstance(obj, SpaceRepresentationSpec):
                    yield obj


def build_codes(domains: tuple[Domain, ...]) -> dict:
    # Every code representation on the map must be cited (paper/DOI) and carry its
    # license (Giuseppe's rule). credits.CODE_CREDITS is the single source of
    # truth; a representation missing from it gets license "UNKNOWN" here AND the
    # enforcement test (tests/test_code_credits.py) fails, so no representation can land
    # uncredited. Credits attach to every per-space entry of the representation so the
    # site can read them from any of a representation's rows.
    from omai.representation.credits import CODE_CREDITS, PER_NODE_CREDITS
    codes: dict[str, dict[str, dict]] = {}
    for obj in space_specs(domains):
        api = next(iter(obj.code_api.values()), None) if obj.code_api else None
        unit = next(iter(obj.observable_units.values()), None) if obj.observable_units else None
        cr = PER_NODE_CREDITS.get(
            (obj.representation_name, obj.space.name),
            CODE_CREDITS.get(obj.representation_name))
        # The display name rides on every entry, as the credits do:
        # a sibling key beside the node entries would read as a node.
        name = (CODE_CREDITS.get(obj.representation_name) or {}).get("name")
        entry = {"name": name or obj.representation_name, "api": api, "unit": unit}
        if cr is not None:
            entry["citation"] = cr["citation"]
            entry["doi"] = cr.get("doi")
            entry["license"] = cr["license"]
            entry["url"] = cr.get("url")
        else:
            entry["citation"] = ""
            entry["doi"] = None
            entry["license"] = "UNKNOWN"
            entry["url"] = None
        codes.setdefault(obj.representation_name, {})[obj.space.name] = entry
    # Registered releases ride on every entry of their representation, as the
    # credits do, so a reader of codes.json finds them from any of its nodes.
    from omai.evidence import release_files
    for rep, doc in release_files(_DOCS / "data").items():
        for entry in codes.get(rep, {}).values():
            entry.update(doc)
    return codes


def _json_value_kind(v: object) -> str:
    """The JSON type of a loaded value: number, null, boolean, string, array or
    object. json.loads also yields NaN and the infinities, which JSON cannot
    hold, so they read as non-finite numbers."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        try:
            finite = math.isfinite(v)
        except OverflowError:
            # an integer too large for a double: JavaScript reads it as Infinity
            return "non-finite number"
        return "number" if finite else f"non-finite number {v!r}"
    return {str: "string", list: "array", dict: "object"}.get(type(v), type(v).__name__)


def build_instances(instances_dir: Path | None = None,
                    simulations_dir: Path | None = None) -> list[dict]:
    """Project the committed evidence, which since the Lineage refactor is
    stored as LINEAGE INSTANCES (one construct: {id, kind, lineage, source}),
    into the flat instances.json view the site and the derived layers read.
    The projection is ADDITIVE over the pre-refactor bundle: every legacy key
    (variable, material, conditions, value, units, uncertainty, source,
    node_uid) is unchanged, and the canonical ``id`` (the sha256 of the lineage,
    the value's own content-address) now rides alongside them so a value is
    addressable same-origin by its identity. That id is the share handle behind
    the playground's ``#id=<hash>`` permalink: unique per value, unlike node_uid
    which names a map node and repeats across every value on that node."""
    from omai.lineages import _SHA256_RE, committed_ids, lineage_id

    instances_dir = instances_dir or (_DOCS / "data" / "instances")
    # Name -> content-addressed uid over the unified map (spaces + promoted
    # parameters). The uid pin is injected AT BUILD TIME against the live map,
    # never stored in the hashed lineage, so a value follows its node through
    # supersede chains without stranding its identity.
    graph = build_graph_dict(_domains())
    name_to_uid = {n["id"]: n["uid"] for n in graph["nodes"]}
    sim_ids: set[str] | None = None
    out = []
    by_id: dict[str, dict] = {}
    names: dict[str, str] = {}
    derived: list[tuple[str, dict]] = []
    for f in sorted(instances_dir.glob("*.json")):
        rec = json.loads(f.read_text())
        lineage = rec.get("lineage")
        if not isinstance(lineage, dict):
            raise ValueError(f"{f.name}: an evidence record is a lineage "
                             f"instance and must carry a 'lineage' object")
        if rec.get("id") != lineage_id(lineage):
            raise ValueError(f"{f.name}: stated id does not recompute from "
                             f"the lineage (identity is the lineage alone)")
        if rec["id"] in names:
            raise ValueError(f"{f.name}: id {rec['id'][:12]} is already held by "
                             f"{names[rec['id']]}")
        if rec.get("kind") not in ("simulation", "measurement"):
            raise ValueError(f"{f.name}: kind must be simulation|measurement")
        node = lineage.get("node")
        if node not in name_to_uid:
            raise ValueError(f"{f.name}: unknown node {node!r}")
        values = lineage.get("values") or {}
        if "value" not in values or "units" not in values:
            raise ValueError(f"{f.name}: lineage.values must carry value and units")
        kind_of_value = _json_value_kind(values["value"])
        if kind_of_value not in ("number", "null"):
            raise ValueError(f"{f.name}: lineage.values.value must be a JSON number or "
                             f"null, got {kind_of_value}")
        kind_of_unc = _json_value_kind(values.get("uncertainty"))
        if kind_of_unc not in ("number", "null"):
            raise ValueError(f"{f.name}: lineage.values.uncertainty must be a JSON number "
                             f"or null, got {kind_of_unc}")
        legacy_source = rec.get("source")
        if not isinstance(legacy_source, dict) or "ref" not in legacy_source:
            raise ValueError(f"{f.name}: the verbatim source block "
                             f"{{kind, ref, detail}} is required on evidence")
        lin_src = lineage.get("source")
        if lin_src is not None and lin_src != legacy_source["ref"]:
            raise ValueError(f"{f.name}: lineage.source conflicts with source.ref")
        backref = rec.get("simulation")
        if backref is not None:
            # The optional backref to the run record that produced this value:
            # shape-checked here, membership-checked against the committed
            # records so a value never cites a run the commons does not hold.
            if not isinstance(backref, str) or not _SHA256_RE.fullmatch(backref):
                raise ValueError(
                    f"{f.name}: simulation backref must be a 64-hex sha256 "
                    f"record id")
            if sim_ids is None:
                sim_ids = committed_ids(simulations_dir)
            if backref not in sim_ids:
                raise ValueError(
                    f"{f.name}: simulation backref {backref[:12]} matches no "
                    f"committed simulation record")
        flat = {
            # The canonical id IS the share handle: the sha256 of the lineage,
            # already checked to recompute from the lineage above. Carried into
            # the projection so a value is addressable same-origin by its own
            # identity (docs/play/ #id=<hash>), never by a node uid (a node uid
            # names a MAP NODE and is shared across every value on that node; the
            # lineage id is unique per value). Additive to the legacy contract.
            "id": rec["id"],
            "variable": node,
            "material": lineage.get("material"),
            "conditions": lineage.get("conditions") or {},
            "value": values["value"],
            "units": values["units"],
            "uncertainty": values.get("uncertainty"),
            "source": legacy_source,
        }
        if rec.get("configuration") is not None:
            flat["configuration"] = rec["configuration"]
        if backref is not None:
            flat["simulation"] = backref
        if rec.get("derived_from") is not None:
            flat["derived_from"] = rec["derived_from"]
        flat["node_uid"] = name_to_uid[node]
        out.append(flat)
        by_id[rec["id"]] = rec
        names[rec["id"]] = f.name
        if rec.get("derived_from") is not None:
            derived.append((f.name, rec))
    if derived:
        from omai.derived import check_derived, load_table

        table = load_table()
        operator_uids = {link["op"]: link["uid"] for link in graph["links"]}
        for name, rec in derived:
            check_derived(rec, by_id=by_id, operator_uids=operator_uids,
                          table=table, where=name)
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _canonical_axis(domains: tuple[Domain, ...], variable: str):
    """The CanonicalAxis a node's representation declares, or None.

    Scans every domain's representation package for a SpaceRepresentationSpec
    whose space is `variable` and that carries a canonical_axis. This is the
    source of truth the spectrum bridge validates a record's axis and value
    units against. Returns the first declaration found (a node's canonical axis
    is a single physical convention; no two specs should disagree)."""
    for obj in space_specs(domains):
        if obj.space.name == variable and obj.canonical_axis is not None:
            return obj.canonical_axis
    return None


def _validate_spectrum(rec: dict, *, name_to_uid: dict, axis_by_var, where: str):
    """Shared spectrum validation for both the write bridge and the bundler.

    Enforces the spectrum contract: required keys present; source.kind in the
    instance vocabulary; variable resolves to a node; the node declares a
    canonical axis; the axis unit is registered and dimensionally consistent
    with that declaration; the value unit (when the declaration pins one, or the
    record supplies one) is registered and dimensionally consistent; the axis is
    strictly monotonic; the array lengths agree; and every axis and value entry
    is a real finite number (the same real-values-only bar as instances)."""
    from omai.representation.units import UNITS

    for key in ("variable", "material", "conditions", "axis", "values", "units", "source"):
        if key not in rec:
            raise ValueError(f"{where}: missing '{key}'")
    if rec["source"].get("kind") not in ("simulation", "measurement"):
        raise ValueError(f"{where}: source.kind must be simulation|measurement")
    variable = rec["variable"]
    if variable not in name_to_uid:
        raise ValueError(f"{where}: unknown variable {variable!r}")

    axis = rec["axis"]
    for key in ("name", "units", "values"):
        if key not in axis:
            raise ValueError(f"{where}: axis missing '{key}'")

    canon = axis_by_var(variable)
    if canon is None:
        raise ValueError(
            f"{where}: {variable!r} declares no canonical axis; it is not a "
            f"spectrum-capable node (add a CanonicalAxis to its representation)")

    # Axis unit: always registered. When the declaration PINS an axis unit
    # (canon.unit is not None, e.g. PhononDOS's linear_THz), the record's axis
    # unit must also share its dimension. When the declaration leaves the axis
    # OPEN (canon.unit is None, the first case being PotentialOfMeanForce over a
    # collective variable, whose unit is heterogeneous across records: a distance,
    # an angle, a coordination number), no canonical axis dimension is enforced -
    # the axis unit only has to be a registered unit. This is the axis analog of
    # the open value_unit below.
    if axis["units"] not in UNITS:
        raise ValueError(f"{where}: axis unit {axis['units']!r} is not registered")
    if canon.unit is not None and (
            UNITS[axis["units"]].dimension != UNITS[canon.unit].dimension):
        raise ValueError(
            f"{where}: axis unit {axis['units']!r} "
            f"({UNITS[axis['units']].dimension.name}) is dimensionally "
            f"inconsistent with the canonical axis unit {canon.unit!r} "
            f"({UNITS[canon.unit].dimension.name})")

    # Value unit: consistent with the declaration. When the declaration pins a
    # value_unit, the record's units must be registered and share its dimension.
    # When the declaration leaves it open (value_unit is None, e.g. a DOS
    # density), the record's units are a free string (the normalization rides in
    # conditions), but if it happens to name a registered unit that unit must
    # still match a pinned value_unit (there is none), so any string passes.
    if canon.value_unit is not None:
        if rec["units"] not in UNITS:
            raise ValueError(f"{where}: value unit {rec['units']!r} is not registered")
        if UNITS[rec["units"]].dimension != UNITS[canon.value_unit].dimension:
            raise ValueError(
                f"{where}: value unit {rec['units']!r} "
                f"({UNITS[rec['units']].dimension.name}) is dimensionally "
                f"inconsistent with the canonical value unit {canon.value_unit!r} "
                f"({UNITS[canon.value_unit].dimension.name})")

    axis_vals, vals = axis["values"], rec["values"]
    unc = rec.get("uncertainty")

    def _all_real(seq):
        import math as _math
        return all(isinstance(x, (int, float)) and not isinstance(x, bool)
                   and _math.isfinite(x) for x in seq)

    if not axis_vals or not vals:
        raise ValueError(f"{where}: axis and values must be non-empty")
    if not _all_real(axis_vals) or not _all_real(vals):
        raise ValueError(f"{where}: axis and values must be real finite numbers")
    if unc is not None and not _all_real(unc):
        raise ValueError(f"{where}: uncertainty must be real finite numbers or null")
    if len(axis_vals) != len(vals):
        raise ValueError(
            f"{where}: axis has {len(axis_vals)} points but values has {len(vals)}")
    if unc is not None and len(unc) != len(vals):
        raise ValueError(
            f"{where}: uncertainty has {len(unc)} points but values has {len(vals)}")

    strictly_up = all(b > a for a, b in zip(axis_vals, axis_vals[1:]))
    strictly_down = all(b < a for a, b in zip(axis_vals, axis_vals[1:]))
    if not (strictly_up or strictly_down):
        raise ValueError(f"{where}: axis must be strictly monotonic")


def record_instance(*, domains, variable, material, value, units, source_kind,
                    source_ref, conditions=None, uncertainty=None, detail=None,
                    configuration=None, simulation=None, derived_from=None,
                    instances_dir=None, slug_hint=None):
    known = {n["id"] for n in build_graph_dict(domains)["nodes"]}
    if variable not in known:
        raise ValueError(f"unknown variable {variable!r}")
    if source_kind not in ("simulation", "measurement"):
        raise ValueError("source_kind must be 'simulation' or 'measurement'")
    instances_dir = Path(instances_dir) if instances_dir else (_DOCS / "data" / "instances")
    instances_dir.mkdir(parents=True, exist_ok=True)
    # Evidence is written as a LINEAGE INSTANCE (the one construct): the claim
    # lives in the hashed lineage; the verbatim source block (kind, ref, the
    # quoted detail) rides outside the hash exactly as legacy records do. A
    # scheme:ref source additionally enters the hash, so equal claims from the
    # same source dedupe to the same id.
    from omai.lineages import lineage_id

    lineage = {"node": variable, "material": material,
               "conditions": conditions or {},
               "values": {"value": value, "units": units}}
    if uncertainty is not None:
        lineage["values"]["uncertainty"] = uncertainty
    if ":" in source_ref:
        lineage["source"] = source_ref
    rec = {"id": lineage_id(lineage), "kind": source_kind, "lineage": lineage,
           "source": {"kind": source_kind, "ref": source_ref, "detail": detail}}
    # Optional link to a configuration record (spec section 5). material stays
    # the display string; configuration is the canonical uid when known.
    if configuration is not None:
        rec["configuration"] = configuration
    # Optional backref to the SimulationRecord that produced this value: the
    # record id of the run. Written only when set, exactly like configuration,
    # so existing instances are untouched and the addition stays backward
    # compatible. The id shape is checked here (a record id is a sha256, so
    # anything else can never resolve); membership against the committed
    # records is the bundler's gate, since the record may land after this
    # instance does.
    if simulation is not None:
        from omai.lineages import _SHA256_RE

        if not isinstance(simulation, str) or not _SHA256_RE.fullmatch(simulation):
            raise ValueError(
                "simulation backref must be a 64-hex sha256 record id")
        rec["simulation"] = simulation
    # Input membership and the condition rules are build_instances' gate.
    if derived_from is not None:
        from omai.derived import check_shape, load_table

        entry = check_shape(derived_from, load_table(), where="derived_from")
        if variable != entry["output"]:
            raise ValueError(f"{derived_from['operator']} produces "
                             f"{entry['output']}, not {variable}")
        rec["derived_from"] = {"operator": derived_from["operator"],
                               "operator_uid": derived_from["operator_uid"],
                               "inputs": list(derived_from["inputs"])}
    # The slug is (material, variable, source_ref) plus an optional caller
    # hint (k-mesh, cell size...). One paper legitimately reports several
    # values on the same node for the same material, so an existing file with
    # DIFFERENT content must never be silently overwritten: identical
    # re-records stay idempotent (same path back); different records get a
    # numeric suffix.
    base = f"{material}-{variable}-{source_ref}" + (f"-{slug_hint}" if slug_hint else "")
    payload = json.dumps(rec)
    path = instances_dir / (_slug(base) + ".json")
    n = 1
    while path.exists() and path.read_text() != payload:
        n += 1
        path = instances_dir / (_slug(base) + f"-{n}.json")
    path.write_text(payload)
    return path


def build_spectra(spectra_dir: Path | None = None) -> list[dict]:
    """The uid-pinned spectrum index (docs/data/spectra.json).

    A spectrum is function-valued evidence: an array of ordinates against a
    strictly monotonic axis, attached to a spectrum-capable node. Each record is
    validated and pinned to the live node uid of its variable, exactly like an
    instance, so the function follows the element through supersede chains."""
    spectra_dir = spectra_dir or (_DOCS / "data" / "spectra")
    domains = _domains()
    name_to_uid = {n["id"]: n["uid"] for n in build_graph_dict(domains)["nodes"]}
    out = []
    if not spectra_dir.exists():
        return out
    for f in sorted(spectra_dir.glob("*.json")):
        rec = json.loads(f.read_text())
        _validate_spectrum(
            rec, name_to_uid=name_to_uid,
            axis_by_var=lambda v: _canonical_axis(domains, v), where=f.name)
        rec["node_uid"] = name_to_uid[rec["variable"]]
        # The record's own file, so the site can link the panel line to the raw
        # per-spectrum JSON under docs/data/spectra/.
        rec["file"] = f.name
        out.append(rec)
    return out


def record_spectrum(*, domains, variable, material, axis_name, axis_units,
                    axis_values, values, units, source_kind, source_ref,
                    conditions=None, uncertainty=None, detail=None,
                    spectra_dir=None):
    """Validate a function-valued record and write it under docs/data/spectra/.

    The sibling of record_instance: the scalar {value} is replaced by an axis +
    ordinate array. Validation (shared with the bundler) requires the variable
    to resolve to a spectrum-capable node, the axis and value units to be
    registered and dimensionally consistent with that node's canonical-axis
    declaration, the axis strictly monotonic, the arrays equal-length, and every
    number real and finite."""
    name_to_uid = {n["id"]: n["uid"] for n in build_graph_dict(domains)["nodes"]}
    rec = {"variable": variable, "material": material, "conditions": conditions or {},
           "axis": {"name": axis_name, "units": axis_units, "values": list(axis_values)},
           "values": list(values), "units": units, "uncertainty": uncertainty,
           "source": {"kind": source_kind, "ref": source_ref, "detail": detail}}
    _validate_spectrum(
        rec, name_to_uid=name_to_uid,
        axis_by_var=lambda v: _canonical_axis(domains, v), where=f"{material}/{variable}")
    spectra_dir = Path(spectra_dir) if spectra_dir else (_DOCS / "data" / "spectra")
    spectra_dir.mkdir(parents=True, exist_ok=True)
    path = spectra_dir / (_slug(f"{material}-{variable}-{source_ref}") + ".json")
    path.write_text(json.dumps(rec))
    return path


def build_simulations(simulations_dir: Path | None = None,
                      instances_dir: Path | None = None) -> list[dict]:
    """The validated simulation-record index (docs/data/simulations.json).

    A lineage record is a whole run as content-addressed evidence: its lineage
    (map identity + material + conditions + params), the execution that ran it,
    an artifact manifest (path, bytes, sha256, role: bytes stay in object
    storage, the map holds identity and checksums), and the run's results. Each
    record is re-validated at bundle time against the live map by the same gates
    the writer applied (lineage node resolves by id and uid pin, the execution
    block names the code that ran, a named configuration exists, the manifest
    is well-formed, bundled result stubs pass the instance checks and backref
    the record) and pinned to the live uid of its lineage node, so a record
    travels with its node through supersede chains exactly like an instance. At
    bundle time a result given as a backref SLUG must also resolve: the named
    file exists under ``instances_dir`` (docs/data/instances/ by default) and
    backrefs the record, so nothing enters simulations.json citing an instance
    the commons does not hold (build_instances closes the loop in the other
    direction). Identity excludes location: urls live in a ``mirrors`` resolver
    layer outside the hash, so moving bytes never re-mints the record
    (omai.lineages states the protocol commitment)."""
    from omai.lineages import _validate, record_lineage

    simulations_dir = simulations_dir or (_DOCS / "data" / "simulations")
    instances_dir = instances_dir or (_DOCS / "data" / "instances")
    domains = _domains()
    name_to_uid = {n["id"]: n["uid"] for n in build_graph_dict(domains)["nodes"]}
    out = []
    if not simulations_dir.exists():
        return out
    for f in sorted(simulations_dir.glob("*.json")):
        rec = json.loads(f.read_text())
        lineage = record_lineage(rec, where=f.name)
        if "recipe" in rec:
            rec = {
                ("lineage" if key == "recipe" else key): value
                for key, value in rec.items()
            }
        _validate(rec, name_to_uid=name_to_uid, where=f.name,
                  instances_dir=instances_dir)
        node = lineage["node"]
        # Pin the record to the live uid of its lineage node (the instance/
        # configuration node_uid discipline), and carry its own file so the site
        # can link the row to the raw per-record JSON.
        rec["node_uid"] = name_to_uid[node]
        rec["file"] = f.name
        out.append(rec)
    return out


_DOMAINS_CACHE: tuple[Domain, ...] | None = None


def _domains() -> tuple[Domain, ...]:
    """Return the cached tuple of all domains, building it on first call.

    Built lazily (not at module top level) because omai.thermal_transport.domain
    and omai.materials.domain both do `from omai.map_data import Domain` at import
    time; constructing the tuple eagerly here would import those modules before
    map_data finished initialising and cause a circular import.
    """
    global _DOMAINS_CACHE
    if _DOMAINS_CACHE is None:
        from omai.thermal_transport.domain import THERMAL_TRANSPORT
        from omai.dft_ground_state.domain import DFT_GROUND_STATE
        from omai.mechanics.domain import MECHANICS
        from omai.stability.domain import STABILITY
        from omai.thermochemistry.domain import THERMOCHEMISTRY
        from omai.quasiharmonic.domain import QUASIHARMONIC
        from omai.molecular.domain import MOLECULAR
        from omai.electronic_transport.domain import ELECTRONIC_TRANSPORT
        from omai.materials.domain import MATERIALS
        from omai.thermodynamic_identities.domain import THERMODYNAMIC_IDENTITIES
        from omai.composites.domain import COMPOSITES
        from omai.analog_device_metrology.domain import ANALOG_DEVICE_METROLOGY
        from omai.cure_kinetics.domain import CURE_KINETICS
        from omai.device_thermal.domain import DEVICE_THERMAL
        from omai.thermoset_continuum.domain import THERMOSET_CONTINUUM
        _DOMAINS_CACHE = (THERMAL_TRANSPORT, DFT_GROUND_STATE, MECHANICS,
                          STABILITY, THERMOCHEMISTRY, QUASIHARMONIC,
                          MOLECULAR, ELECTRONIC_TRANSPORT, MATERIALS,
                          THERMODYNAMIC_IDENTITIES, COMPOSITES,
                          ANALOG_DEVICE_METROLOGY, CURE_KINETICS,
                          DEVICE_THERMAL, THERMOSET_CONTINUUM)
    return _DOMAINS_CACHE


def __getattr__(name: str):  # noqa: N807  (module-level __getattr__)
    # PEP 562 module-level __getattr__: `DOMAINS` is exposed lazily via _domains()
    # for the circular-import reason documented there. Any other name is a real
    # AttributeError.
    if name == "DOMAINS":
        return _domains()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def write_graph(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "graph.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_graph_dict(_domains())))
    return path


def write_codes(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "codes.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_codes(_domains())))
    return path


def write_instances(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "instances.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_instances()))
    return path


# The unfurl surface for a shared value: /i/<id>/. The playground datasheet at
# /play/#id=<hash> is client-side (a crawler that pastes the link into Slack or
# a social card never runs the JS, so the permalink unfurls to nothing). These
# tiny static pages, one per committed value, carry the OG metadata a crawler
# reads and the value itself, with an ordinary link to the live datasheet: the
# SAME resolver the playground already speaks (#id=<hash>). The page holds no
# script, so a reader and a crawler see one document. Byte-consistent with the /l/<id> Worker
# route (infra/site): both name the value the same way, one at request time for
# the edge deployment, one at build time for any static host (GitHub Pages).
def _share_prop(variable: str) -> str:
    """A base node id -> a human property phrase, e.g.
    "ThermalConductivity[bte_solver=rta]" -> "Thermal conductivity". The route
    qualifier ([...]) is dropped: the title names the physical quantity a reader
    recognizes, method-neutral, matching the /l/ Worker's humanProperty."""
    base = re.sub(r"\[.*$", "", str(variable or ""))
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", base)
    # an all-caps token (ZT) keeps its case
    words = " ".join(t if t.isupper() else t.lower() for t in spaced.split(" "))
    return (words[:1].upper() + words[1:]) if words else "Property"


def _esc(s: object) -> str:
    """HTML-escape an interpolated field, quotes included, for the stub pages."""
    return _html.escape(str(s), quote=True)


def js_number(v: object) -> str:
    """A value as JavaScript's String(v) writes it (6.0 -> "6", 1.5e-05 ->
    "0.000015"). Two contracts rest on it. The stub, the /l/ Worker page and
    the datasheet print the same digits, and the sweep join (sweep_curves)
    joins runs on these strings, so a change here moves curves too.
    Non-numbers fall back to str()."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    x = float(v)
    if x == 0:
        return "0"
    _sign, digits, exp = Decimal(repr(abs(x))).normalize().as_tuple()
    d = "".join(map(str, digits))
    k, n = len(d), exp + len(d)  # value = 0.d * 10**n
    if k <= n <= 21:
        s = d + "0" * (n - k)
    elif 0 < n <= 21:
        s = d[:n] + "." + d[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * -n + d
    else:
        e = n - 1
        s = d[0] + ("." + d[1:] if k > 1 else "") + ("e+" if e > 0 else "e-") + str(abs(e))
    return ("-" if x < 0 else "") + s


def _card_number(v: object) -> str:
    """The datasheet's fmtSig, String(Number(v.toPrecision(6))): six
    significant digits, ties away from zero, printed as JavaScript prints the
    number. Zero and non-numbers go straight to js_number."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v == 0:
        return js_number(v)
    d = Decimal(v)
    return js_number(float(d.quantize(Decimal(1).scaleb(d.adjusted() - 5),
                                       rounding=ROUND_HALF_UP)))


# A canonical lineage id is a 64-hex sha256; only directories named like one are
# treated as our stubs (so the pruner never touches anything else under docs/i).
_SHARE_ID_RE = re.compile(r"^[0-9a-f]{64}$")


# The fixed text of every value page, its one home. "committed" follows the
# record grid. The MaterialsCodeGraph paragraph renders on simulation value
# pages only (never on measurements) and opens with its link.
VALUE_PAGE_TEXT = {
    "committed": ("This value is committed to the OpenMaterials map, a versioned map of "
                  "physical quantities and the formulas that connect them. The record names "
                  "its source and conditions. Map data is licensed CC BY 4.0."),
    "mcg_url": "https://materialscodegraph.com/?src=omai-value#hero-connect",
    "mcg_link": "MaterialsCodeGraph",
    "mcg_rest": (", a paid service from Da Vinci Labs (which also builds this site), runs "
                 "simulation codes for AI agents over MCP. Each run gets a binding quote "
                 "before it starts and a SHA-256 record of its input and output files after it."),
}


_COND_UNIT_SUFFIXES = (
    ("_MW_per_m2K", " MW/(m\u00b2 K)"),
    ("_kJ_per_mol", " kJ/mol"),
    ("_W_per_mK", " W/(m K)"),
    ("_angstrom", " \u00c5"),
    ("_A2", " \u00c5\u00b2"),
    ("_deg", "\u00b0"),
    ("_um", " \u03bcm"),
    ("_nm", " nm"),
    ("_K", " K"),
)


def _condition_text(v: object, key: str = "") -> str:
    """A condition value as the page prints it: a string as written (normalizing
    bare kelvin suffixes like '1000K'), a number with its physical unit when the
    key declares one (T -> K, *_angstrom -> Å, etc.), anything else as JSON."""
    if isinstance(v, str):
        if key == "T" and re.fullmatch(r"\d+(?:\.\d+)?K", v):
            return v[:-1] + " K"
        if key == "T_range" and re.fullmatch(r"\d+(?:\.\d+)?-\d+(?:\.\d+)?K", v):
            return v[:-1] + " K"
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        num = js_number(v)
        if key == "T":
            return f"{num} K"
        for suffix, unit in _COND_UNIT_SUFFIXES:
            if key.endswith(suffix):
                return f"{num}{unit}"
        return num
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def _source_parts(detail: object) -> dict[str, str]:
    """Parse bibliographic citation, DOI, and arXiv id from a record's source.detail
    using the same rules as docs/assets/sources.js:parts()."""
    d = re.sub(r" ?\[[A-Z]{2,}[^\]]*\]", "", re.sub(r"\s+", " ", str(detail or ""))).strip()
    m_doi = re.search(r"\bdoi:\s*(10\.[^\s;,]+[^\s;,.])", d, re.I)
    m_arx = re.search(r"\barXiv:\s*([^\s;,]+[^\s;,.])", d, re.I)
    doi = m_doi.group(1) if m_doi else ""
    arxiv = m_arx.group(1) if m_arx else ""
    cite = ""
    m = re.match(r"^(.+?) ?\(([^()]*\bp\. ?\d+[^()]*)\)\.? (.+)$", d)
    if m:
        cite = re.sub(r",? (?:doi|arXiv):.*$", "", m.group(3)).rstrip(".")
    else:
        d_no_doi = re.sub(r",? ?\bdoi:\s*10\.[^\s;,]+[^\s;,.]", "", d, flags=re.I) if doi else d
        m2 = re.match(r"^([^;()]*\(\d{4}\))(?:; (.*))?$", d_no_doi)
        if m2:
            cite = m2.group(1)
    return {"cite": cite, "doi": doi, "arxiv": arxiv}


def _source_citation(src: dict) -> tuple[str, str, str, str]:
    """Return ``(label, cite, doi, arxiv)`` for a record's source dict.

    When ``detail`` carries a bibliographic citation, ``label`` is the human
    citation (plus ``doi:...`` or ``arXiv:...`` if present). Otherwise ``label``
    falls back to ``ref`` without any internal ``paper:`` scheme prefix."""
    ref = str(src.get("ref") or "")
    parts = _source_parts(src.get("detail"))
    cite, doi, arxiv = parts["cite"], parts["doi"], parts["arxiv"]
    if cite:
        suffix = f", doi:{doi}" if doi else (f", arXiv:{arxiv}" if arxiv else "")
        return cite + suffix, cite, doi, arxiv
    clean_ref = ref[6:] if ref.startswith("paper:") else ref
    return clean_ref, "", doi, arxiv


def build_share_stubs(instances: list[dict] | None = None) -> dict[str, str]:
    """One static value page per committed value, keyed by canonical id.

    Projects the same flat instances the site serves into a styled static
    document each: standard site header and compact footer, theme-init script,
    a title naming the property, material and value (matching the /l/ Worker
    page), an ``og:description`` and ``meta[name=description]`` carrying the
    value with units, record kind, and human-readable source citation (no raw
    ``paper:`` slugs), a 3-column record presentation (Quantity, Conditions with
    units, Provenance with full content-hash stamp), the fixed committed note,
    an ordinary link to ``/play/#id=<id>``, and (on simulation records only)
    the MaterialsCodeGraph disclosure paragraph. No redirect or refresh. Every
    interpolated field is HTML-escaped. Pure: a function of the projection alone."""
    if instances is None:
        instances = build_instances()
    stubs: dict[str, str] = {}
    for e in instances:
        rid = e["id"]
        variable = e.get("variable")
        prop = _share_prop(variable)
        mat = e.get("material")
        mat_name = mat.get("name") if isinstance(mat, dict) else mat
        mat_name = str(mat_name) if mat_name else ""
        name = prop + (f" of {mat_name}" if mat_name else "")
        value = ""
        if e.get("value") is not None:
            value = _card_number(e["value"])
            unc = e.get("uncertainty")
            if isinstance(unc, (int, float)) and not isinstance(unc, bool):
                value += f" \u00b1 {_card_number(unc)}"
            if e.get("units"):
                value += f" {e['units']}"
        # Name and value together, so no two pages share a title.
        title = f"{name}: {value} | OpenMaterials" if value else f"{name} | OpenMaterials"
        # Human citation from source.detail when present; never leak raw paper: slugs.
        src = e.get("source") or {}
        kind = str(src.get("kind") or "")
        src_label, src_cite, src_doi, src_arxiv = _source_citation(src)
        src_fact = src_label if src_cite else (f"source {src_label}" if src_label else "")
        facts = ", ".join(x for x in (kind, src_fact) if x)
        said = (value or "This value") + (f" ({facts})" if facts else "")
        desc = f"{said} is a committed value on the OpenMaterials map."
        target = f"/play/#id={rid}"
        canonical = f"https://openmaterials.ai/i/{rid}/"

        node_href = ""
        qty_rows: list[tuple[str, str, str]] = []
        if variable:
            node_href = "/map/#node=" + quote(str(variable), safe="")
            # The base node id as link text, the full id in the anchor.
            base = re.sub(r"\[.*$", "", str(variable))
            qty_rows.append(("Property", f"<a href=\"{_esc(node_href)}\">{_esc(base)}</a>", ""))
        if mat_name:
            qty_rows.append(("Material", _esc(mat_name), ""))
        if value:
            qty_rows.append(("Value", _esc(value), " class=\"mono\""))

        conditions = [f"{_esc(k)} = {_esc(_condition_text(v, key=str(k)))}"
                      for k, v in (e.get("conditions") or {}).items()
                      if v is not None and v != ""]

        prov_rows: list[tuple[str, str, str]] = []
        if kind or src_label:
            if src_cite:
                src_parts_html = [x for x in (_esc(kind), _esc(src_cite)) if x]
                src_html = ", ".join(src_parts_html)
                if src_doi:
                    doi_href = "https://doi.org/" + quote(src_doi, safe="/")
                    src_html += f", <a href=\"{_esc(doi_href)}\" rel=\"noopener\">doi:{_esc(src_doi)}</a>"
                elif src_arxiv:
                    arx_href = "https://arxiv.org/abs/" + quote(src_arxiv, safe="/")
                    src_html += f", <a href=\"{_esc(arx_href)}\" rel=\"noopener\">arXiv:{_esc(src_arxiv)}</a>"
            else:
                src_html = _esc(", ".join(x for x in (kind, src_label) if x))
            prov_rows.append(("Source", src_html, ""))
        prov_rows.append(("Record", f"<code>{_esc(rid)}</code>", ""))

        cols = []
        if qty_rows:
            dl_qty = "".join(
                f"<div><dt>{label}</dt><dd{cls}>{dd}</dd></div>\n"
                for label, dd, cls in qty_rows
            )
            cols.append(f"<div class=\"value-col\">\n<h2>Quantity</h2>\n<dl class=\"ledger\">\n{dl_qty}</dl>\n</div>\n")
        if conditions:
            cond_items = "".join(f"<li>{item}</li>\n" for item in conditions)
            cols.append(f"<div class=\"value-col\">\n<h2>Conditions</h2>\n<ul class=\"value-conds\">\n{cond_items}</ul>\n</div>\n")
        dl_prov = "".join(
            f"<div><dt>{label}</dt><dd{cls}>{dd}</dd></div>\n"
            for label, dd, cls in prov_rows
        )
        cols.append(f"<div class=\"value-col\">\n<h2>Provenance</h2>\n<dl class=\"ledger\">\n{dl_prov}</dl>\n</div>\n")

        kind_cls = f" value-kind--{_esc(kind)}" if kind in ("simulation", "measurement") else ""
        kind_badge = f" \u00b7 <span class=\"value-kind{kind_cls}\">{_esc(kind)}</span>" if kind else ""
        fig_line = f"<p class=\"figure value-figure\">{_esc(value)}</p>\n" if value else ""
        map_btn = f"<a class=\"btn btn--secondary btn--sm\" href=\"{_esc(node_href)}\">View on the map</a>" if node_href else ""
        text = VALUE_PAGE_TEXT
        mcg_line = (
            f"<p class=\"value-mcg\"><a href=\"{_esc(text['mcg_url'])}\">{_esc(text['mcg_link'])}</a>"
            f"{_esc(text['mcg_rest'])}</p>\n"
        ) if kind == "simulation" else ""

        stubs[rid] = (
            "<!DOCTYPE html>\n"
            "<html lang=\"en\">\n"
            "<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{_esc(title)}</title>\n"
            "<meta name=\"theme-color\" content=\"#F4F1EA\" media=\"(prefers-color-scheme: light)\">\n"
            "<meta name=\"theme-color\" content=\"#0F0E0C\" media=\"(prefers-color-scheme: dark)\">\n"
            "<meta property=\"og:type\" content=\"website\">\n"
            "<meta property=\"og:site_name\" content=\"openmaterials.ai\">\n"
            f"<meta property=\"og:title\" content=\"{_esc(title)}\">\n"
            f"<meta name=\"description\" content=\"{_esc(desc)}\">\n"
            f"<meta property=\"og:description\" content=\"{_esc(desc)}\">\n"
            "<meta property=\"og:image\" "
            "content=\"https://openmaterials.ai/assets/og.png\">\n"
            "<meta property=\"og:image:width\" content=\"1200\">\n"
            "<meta property=\"og:image:height\" content=\"630\">\n"
            # the site's alt text, already HTML-escaped (a literal, not _esc'd)
            "<meta property=\"og:image:alt\" content=\"The openmaterials.ai "
            "mark and wordmark above the line &quot;A versioned map of "
            "physics.&quot; A smaller line gives the licenses: map data "
            "CC BY 4.0 and code Apache 2.0.\">\n"
            "<meta name=\"twitter:card\" content=\"summary_large_image\">\n"
            f"<link rel=\"canonical\" href=\"{_esc(canonical)}\">\n"
            "<link rel=\"icon\" href=\"/assets/favicon.svg\" type=\"image/svg+xml\">\n"
            "<link rel=\"apple-touch-icon\" href=\"/assets/apple-touch-icon.png\">\n"
            "<script>try{const t=localStorage.getItem('theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch{}</script>\n"
            "<link rel=\"preload\" href=\"/assets/fonts/newsreader-latin.woff2\" as=\"font\" type=\"font/woff2\" crossorigin>\n"
            "<link rel=\"preload\" href=\"/assets/fonts/jetbrains-mono-latin.woff2\" as=\"font\" type=\"font/woff2\" crossorigin>\n"
            "<link rel=\"stylesheet\" href=\"/assets/site.css\">\n"
            "</head>\n"
            "<body>\n"
            "<a class=\"skip-link\" href=\"#main\">Skip to content</a>\n"
            "<div data-site-header></div>\n"
            "<main class=\"frame\" id=\"main\">\n"
            "<header class=\"page-head value-head\">\n"
            f"<p class=\"crumb value-stamp\"><a href=\"/map/\">Map</a> / Value{kind_badge} \u00b7 <span class=\"value-hash\" title=\"{_esc(rid)}\">{_esc(rid[:12])}</span></p>\n"
            f"<h1>{_esc(name)}</h1>\n"
            f"{fig_line}"
            f"<p>{_esc(name)}: {_esc(said)}.</p>\n"
            f"<div class=\"cta-row\"><a class=\"btn btn--primary btn--sm\" href=\"{_esc(target)}\">Open the datasheet</a>{map_btn}</div>\n"
            "</header>\n"
            "<section class=\"value-body\">\n"
            "<div class=\"value-grid\">\n"
            f"{''.join(cols)}"
            "</div>\n"
            "<div class=\"value-foot\">\n"
            f"<p class=\"value-note\">{_esc(text['committed'])}</p>\n"
            f"{mcg_line}"
            "</div>\n"
            "</section>\n"
            "</main>\n"
            "<div data-site-footer data-variant=\"compact\"></div>\n"
            "<script src=\"/assets/site.js\"></script>\n"
            "</body>\n"
            "</html>\n"
        )
    return stubs


def write_share_stubs(out_dir: Path | None = None) -> Path:
    """Write docs/i/<id>/index.html for every committed value, and prune any
    stale stub so the served set is EXACTLY the instance set (a removed value
    leaves no orphan permalink behind). Deterministic: same instances in, same
    tree out, byte for byte."""
    out_dir = out_dir or (_DOCS / "i")
    stubs = build_share_stubs()
    out_dir.mkdir(parents=True, exist_ok=True)
    keep = set(stubs)
    for child in out_dir.iterdir():
        # only our own <64-hex>/ stub dirs are pruned; anything else stays put
        if child.is_dir() and _SHARE_ID_RE.fullmatch(child.name) and child.name not in keep:
            (child / "index.html").unlink(missing_ok=True)
            child.rmdir()
    for rid, doc in stubs.items():
        d = out_dir / rid
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(doc)
    return out_dir


# The fixed pages of the sitemap, before and after the dynamic code pages.
_SITEMAP_HEAD = (
    "", "map/", "map-3d/", "map-trace/", "play/", "guide/", "document/", "openmaterials.pdf",
    "codes/",
)
_SITEMAP_TAIL = (
    "lean/", "lean/roadmap/", "lean/bridge/",
    "agreement/", "lineage/", "plots/", "governance/",
)


def sitemap_paths(data_dir: Path | None = None) -> tuple[str, ...]:
    """Static sitemap paths: the fixed sections plus one ``codes/<slug>/`` per
    committed code in ``codes.json`` (falling back to ``registry.json``), sorted."""
    data_dir = data_dir or (_DOCS / "data")
    codes_path = data_dir / "codes.json"
    reg_path = data_dir / "registry.json"
    if codes_path.is_file():
        slugs = sorted(json.loads(codes_path.read_text()))
    elif reg_path.is_file():
        slugs = sorted(json.loads(reg_path.read_text()).get("code", {}))
    else:
        slugs = []
    return _SITEMAP_HEAD + tuple(f"codes/{s}/" for s in slugs) + _SITEMAP_TAIL


SITEMAP_PATHS = sitemap_paths()


def build_sitemap(instances: list[dict] | None = None, data_dir: Path | None = None) -> str:
    """docs/sitemap.xml: sitemap_paths(), then one /i/<id>/ value page per
    committed value in sorted id order. Pure."""
    if instances is None:
        instances = build_instances()
    paths = sitemap_paths(data_dir)
    urls = [f"https://openmaterials.ai/{path}" for path in paths]
    urls += [f"https://openmaterials.ai/i/{rid}/" for rid in sorted(e["id"] for e in instances)]
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
            + "".join(f"  <url><loc>{_esc(u)}</loc></url>\n" for u in urls)
            + "</urlset>\n")


def write_sitemap(path: Path | None = None) -> Path:
    """Write docs/sitemap.xml, so a new or removed value moves it in the same build."""
    path = path or (_DOCS / "sitemap.xml")
    path.write_text(build_sitemap())
    return path


def _fig1_points(instances: list[dict]) -> list[dict]:
    """The values in the home page's Fig. 1: crystalline silicon's thermal
    conductivity between 270 and 310 K, sorted by value. ``row`` is 0 for a
    measurement, 1 for a published calculation (a ``paper:`` source) and 2 for
    a recorded run."""
    def temp(c: dict) -> float:
        # like JavaScript's parseFloat: the leading number of "300 K" is 300
        m = re.match(r"\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", str(c.get("T", c.get("temperature_K"))))
        return float(m.group(0)) if m else float("nan")
    pts = []
    for x in instances:
        if not str(x.get("variable", "")).startswith("ThermalConductivity"):
            continue
        if x.get("material") not in ("Si", "Si (diamond)"):
            continue
        t, v = temp(x.get("conditions") or {}), float(x.get("value") or 0)
        if not (270 <= t <= 310) or v <= 0:
            continue
        src = x.get("source") or {}
        row = 0 if src.get("kind") == "measurement" else 1 if str(src.get("ref", "")).startswith("paper:") else 2
        pts.append({"id": x["id"], "value": v, "units": x.get("units"), "T": t, "ref": src.get("ref"), "row": row})
    return sorted(pts, key=lambda p: (p["value"], p["id"]))


def build_summary(data_dir: Path | None = None) -> dict:
    """docs/data/summary.json: the counts and the Fig. 1 points the home page
    prints, read from the files they summarize, so the home page fetches about
    1 KB instead of graph, instances, Lean and bindings files. Pure on its inputs."""
    d = data_dir or (_DOCS / "data")
    def load(name):
        return json.loads((d / name).read_text())
    g, codes, inst = load("graph.json"), load("codes.json"), load("instances.json")
    lean, roadmap, bindings, ver = load("lean.json"), load("lean_roadmap.json"), load("formula_bindings.json"), load("version.json")
    types = [n.get("type") for n in g["nodes"]]
    params = sum(1 for link in g["links"] if link.get("kind") == "param")
    kinds = [(i.get("source") or {}).get("kind") for i in inst]
    cov = bindings.get("coverage", {})
    return {
        "version": ver["version"],
        "nodes": len(types), "observable": types.count("observable"), "hidden": types.count("hidden"),
        "parameter": types.count("parameter"),
        "links": len(g["links"]), "formula_links": len(g["links"]) - params, "param_links": params,
        "tiers": len(g["tiers"]), "operators": len(roadmap["rows"]), "codes": len(codes),
        "values": len(inst), "simulations": kinds.count("simulation"), "measurements": kinds.count("measurement"),
        "lean_nodes": len(lean["nodes"]),
        "lean_operators": cov.get("operators_proved", cov.get("operators_compiled")),
        "fig1": _fig1_points(inst),
    }


def write_summary(path: Path | None = None) -> Path:
    """Write docs/data/summary.json from the data files written before it."""
    path = path or (_DOCS / "data" / "summary.json")
    path.write_text(json.dumps(build_summary(path.parent), separators=(",", ":")))
    return path


def write_spectra(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "spectra.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_spectra()))
    return path


def write_simulations(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "simulations.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_simulations()))
    return path


# Above this many atoms a configuration's full structure dict is dropped from
# the bundle (kept only in the per-record file): the bundle stays light so the
# site can load every configuration at once.
_BUNDLE_INLINE_ATOM_LIMIT = 100


def build_configurations(config_dir: Path | None = None) -> list[dict]:
    """The uid-pinned configuration index (docs/data/configurations.json).

    A configuration is structure-valued evidence: the atomic cell that a
    Structure value names. Each record is pinned to the live Structure node uid
    (so it follows the node through supersede chains, exactly like an instance)
    and carries its own content-addressed canonical uid. To keep the bundle
    light, the full pymatgen structure dict is dropped for cells above
    ``_BUNDLE_INLINE_ATOM_LIMIT`` atoms (the per-record file under
    docs/data/configurations/ keeps it); the canonical block, name, formula,
    provenance, and external ids always ride in the bundle so the site can
    search and label without opening a file.
    """
    config_dir = config_dir or (_DOCS / "data" / "configurations")
    structure_uid = {n["id"]: n["uid"]
                     for n in build_graph_dict(_domains())["nodes"]}.get("Structure")
    out = []
    if not config_dir.exists():
        return out
    for f in sorted(config_dir.glob("*.json")):
        rec = json.loads(f.read_text())
        # The as-given cell size decides whether the full dict rides along; fall
        # back to the primitive count for older records without natoms.
        natoms = rec.get("natoms")
        if natoms is None:
            natoms = rec.get("canonical", {}).get("natoms_primitive")
        bundle = {
            "name": rec.get("name"),
            "formula": rec.get("formula"),
            "natoms": rec.get("natoms"),
            "canonical": rec.get("canonical", {}),
            "external_ids": rec.get("external_ids", {}),
            "provenance": rec.get("provenance", []),
            "files": rec.get("files"),
            "node_uid": structure_uid,
            "file": f.name,
            # a retracted cell still resolves; the site marks it, never lists it
            **({"retracted": rec["retracted"]} if "retracted" in rec else {}),
        }
        payload = rec.get("structure")
        # Keep the full structure dict only for small ordered cells; larger cells
        # drop it from the bundle (the per-record file keeps it) so the bundle
        # stays light enough for the site to load every configuration at once.
        is_full = isinstance(payload, dict) and "@class" in payload
        if payload is not None and (
                not is_full or (natoms is not None
                                and natoms <= _BUNDLE_INLINE_ATOM_LIMIT)):
            bundle["structure"] = payload
        out.append(bundle)
    return out


def write_configurations(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "configurations.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_configurations()))
    return path


def build_registry(data_dir: Path | None = None) -> dict:
    """``{kind: {uid: record path under docs/data/}}`` for every configuration,
    dataset and model record, each alias mapped to its record's path too
    (omai/data/registry.json). The wheel ships no docs/data/, so an installed
    package resolves uids against this file. Each record is checked by its
    kind (omai.evidence.check); a uid or alias registered twice is refused.
    ``code`` holds ``{aliases, releases}`` for every representation in
    codes.json, checked by omai.evidence.check_releases. ``citation_keys``
    is ``{node: [condition keys]}``, omai.evidence.CITATION_KEYS: the keys
    under which a lineage cites a model, which the site reads to tell a record
    citing unregistered evidence. ``dataset_keys`` is the same for datasets,
    omai.evidence.DATASET_KEYS, and ``dataset`` maps each dataset uid to its
    record. A model's ``training_set_sha256`` must name one of them.
    ``retracted``, present when a record is,
    is ``{kind: {uid: {date, reason}}}`` over each uid and alias: those uids
    still resolve, and a reader never offers them as current. ``model_labels``
    is ``{release_label: uid}`` over the model records that state one: an
    ``execution.registry`` row whose version is a label names that model, not
    a code."""
    from omai.evidence import (
        CITATION_KEYS,
        DATASET_KEYS,
        KINDS,
        check,
        check_releases,
        record_uids,
        records,
        release_files,
    )

    data_dir = data_dir or (_DOCS / "data")
    codes = json.loads((data_dir / "codes.json").read_text())
    registry: dict[str, dict] = {
        "citation_keys": {node: list(keys) for node, keys in CITATION_KEYS.items()},
        "code": check_releases(release_files(data_dir), codes),
        "dataset_keys": {node: list(keys) for node, keys in DATASET_KEYS.items()}}
    for kind in KINDS:
        entries = registry.setdefault(kind, {})
        for path, record in records(kind, data_dir):
            check(kind, record, where=path)
            for uid in record_uids(kind, record):
                if uid in entries:
                    raise ValueError(f"{path}: uid {uid[:12]} is already {entries[uid]}")
                entries[uid] = path
                if "retracted" in record:
                    registry.setdefault("retracted", {}).setdefault(
                        kind, {})[uid] = record["retracted"]
    registry["model_labels"] = {r["release_label"]: r["uid"]
                                for _, r in records("model", data_dir) if r.get("release_label")}
    for path, r in records("model", data_dir):
        if "training_set_sha256" in r and r["training_set_sha256"] not in registry["dataset"]:
            raise ValueError(f"{path}: training_set_sha256 "
                             f"{r['training_set_sha256'][:12]} names no dataset record")
    return registry


def write_registry(path: Path | None = None) -> Path:
    """The registry the wheel ships (omai/data/registry.json) and the same
    bytes under docs/data/registry.json, where the site reads it."""
    from omai.evidence import REGISTRY

    text = json.dumps(build_registry(), indent=1, sort_keys=True) + "\n"
    for out in (path,) if path else (REGISTRY, _DOCS / "data" / "registry.json"):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
    return path or REGISTRY


# Source / parameter nodes that carry a value INTO a calculation rather than
# recording an evidence-worthy result of one. A claim landing on any of these is
# CONTEXT (a condition), never a minted value instance (spec section 6). Tier is
# not the discriminator (the Sources tier also holds measured evidence targets
# like BornCharges); this explicit set is, reviewable in one place. Structure is
# here because its evidence home is the configuration record, not a scalar
# instance.
_NON_EVIDENCE_NODES = frozenset({
    "Structure",
    "Temperature",
    "Potential",
    "CellVolume",
    "AtomicMass",
    "AtomCount",
    "IsotopeAbundances",
    "AssessedDatabase",
    "CarrierDensity",
})


def build_catalog(domains: tuple[Domain, ...]) -> list[dict]:
    g = build_graph_dict(domains)
    space_by_name = {}
    for d in domains:
        for s in d.nodes:
            space_by_name[s.name] = s

    # Build a map of promoted-parameter id -> dimension name (4-tuple entries only)
    # and -> one-line description (5-tuple entries carry it).
    param_dim: dict[str, str] = {}
    param_desc: dict[str, str] = {}
    for d in domains:
        for p in d.param_promotions:
            if len(p) >= 4 and p[3]:
                param_dim[p[0]] = p[3]
            if len(p) >= 5 and p[4]:
                param_desc[p[0]] = p[4]

    out = []
    for n in g["nodes"]:
        s = space_by_name.get(n["id"])
        # Collect all distinct field dimensions for this space
        dims: list[str] = []
        if s and s.fields:
            for f in s.fields:
                if f.dimension.name not in dims:
                    dims.append(f.dimension.name)
        dim = ", ".join(dims) if dims else None
        # Promoted-parameter dimensions override/fill in the space-derived value
        dim = param_dim.get(n["id"], dim)
        desc = (s.description if s else "") or ""
        # A promoted parameter carries its own one-liner (the space lookup does
        # not see it).
        desc = param_desc.get(n["id"], desc)
        out.append({
            "id": n["id"],
            "symbol": n["symbol"],
            "type": n["type"],
            "dimension": dim,
            "description": desc,
            "evidence_target": n["id"] not in _NON_EVIDENCE_NODES,
        })
    return out


def write_catalog(path: Path | None = None) -> Path:
    path = path or (_DOCS / "data" / "catalog.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_catalog(_domains())))
    return path


def _lineage_version(graph_version: str) -> str:
    """The rolling version of THE LINEAGE, the one schema artifact: a content
    hash over its two halves, the derivation graph (the store head) and the
    instance-format rules (the descriptor in omai.lineages). Either half
    changing advances it; nothing else can."""
    import hashlib

    from omai.lineages import format_rules_version

    payload = json.dumps(
        {"format_rules": format_rules_version(), "graph": graph_version},
        sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def write_version(path: Path | None = None) -> Path:
    """Write the provenance stamp the site reads. Since the Lineage refactor
    the stamped ``version`` is the unified lineage_version (graph + format
    rules); the raw store head rides alongside as ``graph_version`` and the
    frozen genesis stays what it always was."""
    from omai.lineages import format_rules_version
    from omai.store import Store

    path = path or (_DOCS / "data" / "version.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    store_root = Path(__file__).resolve().parents[1] / "map"
    graph_version = Store(store_root).head
    payload = {
        "version": _lineage_version(graph_version),
        "graph_version": graph_version,
        "format_rules_version": format_rules_version(),
        "genesis": (store_root / "GENESIS").read_text().strip(),
    }
    path.write_text(json.dumps(payload))
    return path


def write_conformance_index(out: Path | None = None):
    """Emit docs/data/conformance/index.json: a byte-stable projection of the
    committed conformance targets (one row per ``*-target.json``, filename
    order) so the site can list the pinned runs that reproduce a node without
    globbing. Derived data, like instances.json: the target files stay the
    source of truth, and the row carries only what a datasheet needs (the
    identity id, the node, the material, the code, the expected value, and
    the tolerance)."""
    cdir = _DOCS / "data" / "conformance"
    rows = []
    for f in sorted(cdir.glob("*-target.json")):
        t = json.loads(f.read_text())
        lin = t.get("lineage") or {}
        mat = lin.get("material")
        rows.append({
            "file": f.name,
            "id": t.get("id"),
            "node": lin.get("node"),
            "material": mat if isinstance(mat, str) else (mat or {}).get("name"),
            "code": t.get("code"),
            "expected": t.get("expected"),
            "tolerance": t.get("tolerance"),
            "evidence": t.get("evidence"),
        })
    out = out or cdir / "index.json"
    out.write_text(json.dumps({"targets": rows}))
    return out, len(rows)


def write_lineage(path: Path | None = None) -> Path:
    """Emit THE LINEAGE artifact, docs/data/lineage.json: the normative bundle
    of the schema. One object: the rolling ``lineage_version``, the machine
    readable instance-format descriptor (generated from the reference
    implementation, never hand-written), and the derivation graph. The site's
    other bundles are derived conveniences; this is the thing itself.

    Also maintains docs/data/versions.json, the append-only chain of the
    artifact's own history: each entry {version, parent, graph_version,
    format_rules_version}. No timestamps inside (builds must be byte
    deterministic); dates live in git history. The chain's first parent is the
    frozen genesis hash."""
    from omai.lineages import FORMAT_DESCRIPTOR, format_rules_version
    from omai.store import Store

    path = path or (_DOCS / "data" / "lineage.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    store_root = Path(__file__).resolve().parents[1] / "map"
    graph_version = Store(store_root).head
    version = _lineage_version(graph_version)
    graph = build_graph_dict(_domains())
    payload = {
        "lineage_version": version,
        "graph_version": graph_version,
        "format_rules_version": format_rules_version(),
        "format": FORMAT_DESCRIPTOR,
        "graph": graph,
        "counts": {"nodes": len(graph["nodes"]), "edges": len(graph["links"])},
    }
    path.write_text(json.dumps(payload))

    chain_path = path.parent / "versions.json"
    chain = json.loads(chain_path.read_text()) if chain_path.exists() else []
    head = chain[-1]["version"] if chain else None
    if head != version:
        parent = head or (store_root / "GENESIS").read_text().strip()
        chain.append({
            "version": version,
            "parent": parent,
            "graph_version": graph_version,
            "format_rules_version": format_rules_version(),
        })
        chain_path.write_text(json.dumps(chain))
    return path


if __name__ == "__main__":
    print("wrote", write_graph())
    print("wrote", write_instances())
    # The per-value share stubs (docs/i/<id>/) are projected from the same
    # instances, so they regenerate right after instances.json: one static
    # value page each, linking the #id= datasheet the playground speaks.
    print("wrote", write_share_stubs())
    print("wrote", write_spectra())
    print("wrote", write_simulations())
    print("wrote", write_configurations())
    print("wrote", write_codes())
    # After codes.json: the registry lists every representation's releases, and
    # the sitemap derives its codes/<slug>/ URLs from codes.json.
    print("wrote", write_registry())
    print("wrote", write_sitemap())
    print("wrote", write_catalog())
    # The version stamp is written BEFORE the exports that cite it (the lean
    # bundle stamps it), so every artifact of one build carries THIS build's
    # lineage_version, never the previous one.
    print("wrote", write_version())
    # the roadmap feeds the operators badge, so it is written before the badge
    from omai.lean_roadmap import write_roadmap as _write_roadmap
    try:
        _pr, _sr = _write_roadmap()
        print("wrote", _pr, "(" + str(_sr["rows"]) + " operators, " + str(_sr["proven"]) + " proven)")
    except Exception as _e:
        print("lean roadmap skipped:", _e)
    # the version badge re-renders whenever the stamp changes; embedders pin
    # their own hash through the Worker's /badge/<hash>.svg
    from omai.badge import pin_readme_badge as _pin_readme_badge
    from omai.badge import write_badge as _write_badge
    print("wrote", _write_badge())
    print("pinned", _pin_readme_badge())
    print("wrote", write_lineage())
    # The semantic layer regenerates with the map: labels are metadata over
    # live uids, so a stale semantics.json is a lie about identity.
    from omai.physlean_export import write_export as _write_lean_index
    try:
        _p, _st = _write_lean_index()
        print("wrote", _p, "(" + str(_st["nodes"]) + " nodes, " + str(_st["fields"]) + " fields)")
    except Exception as _e:
        print("lean index skipped:", _e)
    _pc, _sc = write_conformance_index()
    print("wrote", _pc, "(" + str(_sc) + " conformance targets)")
    try:
        from omai.distance_data import write_distances as _write_distances
        _pd, _sd = _write_distances()
        print("wrote", _pd, "(" + str(_sd["distances"]) + " metrics, " + str(_sd["zoo_rows"]) + " zoo rows)")
    except Exception as _e:
        print("distance data skipped:", _e)
    from omai.semantics import write_semantics as _write_semantics
    import json as _json
    print("wrote", _write_semantics(_json.loads((_DOCS / "data" / "graph.json").read_text())))
    # Cross-code agreement is derived from the instances (like instances.json
    # itself is derived), and its summary stamps the lineage version, so it runs
    # last, after write_version() has written docs/data/version.json.
    from omai.cross_code import build_agreement as _build_agreement
    print("wrote", _build_agreement())
    # The home page's counts, read from the files above, after version.json and the roadmap.
    print("wrote", write_summary())
    # Share links read a frozen snapshot of the files above, so it is taken after all of them.
    from omai.snapshots import write_snapshot as _write_snapshot
    print("wrote snapshot", _write_snapshot())
