"""Admissibility of derived instance records.

derived_from sits outside the lineage, so it changes no id. Its inputs follow
the order of the operator's entry in omai/data/derived_reductions.json. A
record without derived_from is never checked.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from omai.cross_code import _ESTIMATOR_COND_KEYS
from omai.lineages import _SHA256_RE

TABLE_PATH = Path(__file__).resolve().parent / "data" / "derived_reductions.json"
TEMPERATURE_KEYS = ("temperature_K", "T")
TEMPERATURE_TOLERANCE_K = 1e-6
DERIVED_FROM_KEYS = ("operator", "operator_uid", "inputs")
_KELVIN_RE = re.compile(r"^\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*K\s*$")


def load_table() -> dict:
    """The operators of derived_reductions.json, keyed by operator name."""
    return json.loads(TABLE_PATH.read_text())["operators"]


def _kelvin(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        t = float(value)
    elif isinstance(value, str) and (m := _KELVIN_RE.match(value)):
        t = float(m.group(1))
    else:
        return None
    return t if math.isfinite(t) and t > 0 else None


def temperature_k(conditions: dict) -> float | None:
    """temperature_K, else T, in kelvin, or None when the record is not usable as an input."""
    present = [k for k in TEMPERATURE_KEYS if k in conditions]
    if not present:
        return None
    values = [_kelvin(conditions[k]) for k in present]
    if any(v is None for v in values):
        return None
    if len(values) == 2 and abs(values[0] - values[1]) > TEMPERATURE_TOLERANCE_K:
        return None
    return values[0]


def check_shape(derived_from, table: dict, *, where: str) -> dict:
    """Validate the derived_from shape and return the operator's table entry."""
    if not isinstance(derived_from, dict) or set(derived_from) != set(DERIVED_FROM_KEYS):
        raise ValueError(f"{where}: derived_from must be an object with exactly "
                         f"the keys {', '.join(DERIVED_FROM_KEYS)}")
    op = derived_from["operator"]
    if op not in table:
        raise ValueError(f"{where}: derived_from operator {op!r} is not in "
                         f"derived_reductions.json")
    uid = derived_from["operator_uid"]
    if not isinstance(uid, str) or not _SHA256_RE.fullmatch(uid):
        raise ValueError(f"{where}: derived_from operator_uid must be a 64-hex sha256")
    entry = table[op]
    inputs = derived_from["inputs"]
    if (not isinstance(inputs, list) or len(inputs) != len(entry["inputs"])
            or not all(isinstance(i, str) and _SHA256_RE.fullmatch(i) for i in inputs)):
        raise ValueError(f"{where}: derived_from inputs must be {len(entry['inputs'])} "
                         f"64-hex instance ids in the order {entry['inputs']}")
    return entry


def check_derived(rec: dict, *, by_id: dict, operator_uids: dict, table: dict,
                  where: str) -> None:
    """Refuse a derived record whose inputs, components or conditions do not fit its entry."""
    derived_from = rec["derived_from"]
    entry = check_shape(derived_from, table, where=where)
    op = derived_from["operator"]
    lineage = rec["lineage"]
    if lineage.get("node") != entry["output"]:
        raise ValueError(f"{where}: {op} produces {entry['output']}, "
                         f"not {lineage.get('node')}")
    if operator_uids.get(op) != derived_from["operator_uid"]:
        raise ValueError(f"{where}: derived_from operator_uid "
                         f"{derived_from['operator_uid'][:12]} is not the live uid of {op}")
    inputs = []
    pairs = zip(derived_from["inputs"], entry["inputs"], strict=True)
    for slot, (input_id, node) in enumerate(pairs):
        source = by_id.get(input_id)
        if source is None:
            raise ValueError(f"{where}: derived_from input {input_id[:12]} matches "
                             f"no committed instance")
        if source["lineage"].get("node") != node:
            raise ValueError(f"{where}: derived_from input {slot} must be a {node} "
                             f"record, got {source['lineage'].get('node')}")
        inputs.append(source)

    conds = [s["lineage"].get("conditions") or {} for s in inputs]
    out_cond = lineage.get("conditions") or {}
    components = [c.get("component") for c in conds]
    row = next((r for r in entry["rows"] if r["inputs"] == components), None)
    if row is None:
        raise ValueError(f"{where}: {op} admits no row for input components {components}")
    if out_cond.get("component") != row["output"]:
        raise ValueError(f"{where}: the output component must be {row['output']}")

    temperatures = [temperature_k(c) for c in conds]
    if any(t is None for t in temperatures):
        raise ValueError(f"{where}: every input needs temperature_K or T as a number "
                         f"or '<number> K'")
    t_out = temperature_k(out_cond)
    if t_out is None or any(abs(t - t_out) > TEMPERATURE_TOLERANCE_K for t in temperatures):
        raise ValueError(f"{where}: the inputs and the output are not at one temperature")

    skip = ("component",) + TEMPERATURE_KEYS
    if not entry.get("same_run"):
        skip += _ESTIMATOR_COND_KEYS

    def kept(c):
        return {k: v for k, v in c.items() if k not in skip}

    if entry.get("same_run"):
        if any(kept(c) != kept(out_cond) for c in conds):
            raise ValueError(f"{where}: {op} needs inputs from one run, so the inputs "
                             f"and the output must carry equal conditions")
    for key in sorted({k for c in conds for k in kept(c)}):
        carried = [c[key] for c in conds if key in c]
        if any(v != carried[0] for v in carried) or out_cond.get(key) != carried[0]:
            raise ValueError(f"{where}: condition {key!r} differs between the "
                             f"inputs and the output")

    if any(s["lineage"].get("material") != lineage.get("material") for s in inputs):
        raise ValueError(f"{where}: the inputs and the output name different materials")
    configs = [s["configuration"] for s in inputs if s.get("configuration") is not None]
    if configs and any(c != rec.get("configuration") for c in configs):
        raise ValueError(f"{where}: the output must carry the inputs' configuration uid")
