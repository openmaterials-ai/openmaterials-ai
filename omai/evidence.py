"""Content-addressed evidence records: one resolver for every kind.

A kind is defined by its identity rule. Its records live one file per record
under ``<data root>/<directory>/`` and state their uid at a fixed path, with
any former uids beside it under ``aliases``:

- ``configuration``: an atomic structure (:mod:`omai.configurations`), uid at
  ``canonical.uid``, minted by ``canonical_uid``.
- ``model``: parameters a code reads, uid at ``uid``, minted by
  :func:`model_uid` over the files the evaluating code reads. A record names
  the map node it serves (``node``, default ``Potential``), so a CALPHAD
  database or a cluster-expansion coefficient file needs no new kind.
- ``dataset``: a labelled structure set a potential is trained or evaluated
  on, uid at ``uid``, the sha256 of the one file the reading code reads
  (GPUMD's train.xyz or test.xyz). :func:`check` reproduces it from the
  file pointer. CI never reads the labels themselves.

The table below holds where a kind's records live, not its identity function:
:func:`check` reproduces a model uid with :func:`model_uid`, and a
configuration uid needs spglib (``omai.configurations``).

A model record is ``{uid, node, name, release_label?, family, format, files,
elements, license, citation, doi, provenance, training_set_sha256?}``. ``files`` are pointers
``{path, role, sha256, bytes, url?}``: role ``model`` for a file the uid
covers, ``training_state`` for one it does not (a NEP restart file, a
training checkpoint). ``license`` is ``{spdx, license_source}``, ``spdx`` an
SPDX expression, a ``LicenseRef-*`` or ``NOASSERTION``. ``provenance`` is an
append-only list of ``{kind, ref, detail}``. The uid identifies parameters,
not an energy surface: a head or task selection, the evaluation dtype and a
dispersion term added at run time are lineage conditions.
``training_set_sha256``, when present, is the uid of the dataset the model
was trained on. The registry refuses one that no dataset record holds. A training
input file that does not enter the uid (GPUMD's training nep.in) is a
provenance entry ``{kind: "training_input", ref: <sha256>}``.

A dataset record is ``{uid, name, format, files, citation, doi?, elements,
frames, atoms, license, provenance, labels}``. ``files`` is one pointer of
role ``structure_set`` whose sha256 is the uid. ``frames`` and ``atoms``
count the structures and the atoms over all of them. ``provenance`` holds at
least one entry of kind ``reference_method``: the code and settings that
produced the labels, as the dataset states them. ``labels`` is ``{reader,
energy, forces, virial?, stress?}``: ``reader`` names a reading rule of
:data:`LABEL_RULES`, and each label is the exact per-frame or per-atom name
in the file, one the rule matches. A dataset carries no ``aliases``: its uid
is its file's bytes. Registering a dataset under a reader states that its
labels are in the units that reader assumes, since extended XYZ carries
none, and that no other name in any frame matches a declared label under the
reader's rule. ``omai/tools/register_dataset.py`` checks the counts, the
labels and the sha256 against the file as the reader reads it, and writes
the record. The bytes, the label names and the reader together fix the
reference values.

A lineage cites a model by bare uid under its node's fixed keys
(:data:`CITATION_KEYS`): ``conditions.potential_sha256`` for the model it
evaluates, ``conditions.base_potential_sha256`` for the model a training run
starts from, ``conditions.calibration_sha256`` for the calibration a
``SetVoltage`` device model reads. :func:`model_citations` finds and resolves
them.

A lineage cites a dataset by bare uid under the keys of
:data:`DATASET_KEYS`, a table apart from :data:`CITATION_KEYS`:
``conditions.heldout_set_sha256`` on a PotentialForceFitError lineage for
the set the error was measured on, ``conditions.structure_set_sha256`` on a
Forces lineage for the set the forces were evaluated on.

Registering a record publishes it; the commons holds metadata, hashes and
pointers, never the files. :func:`resolve` looks a uid or an alias up in a
list of roots, in order: a data directory (``docs/data/`` in a source tree) or
a registry file (``omai/data/registry.json``, written by ``omai.map_data`` and
shipped in the wheel, and published as ``docs/data/registry.json``). An
unregistered uid resolves to None; nothing is refused here. A record of either
kind may carry ``retracted: {date, reason}`` (removed on a rights holder's
request, GOVERNANCE.md): its uid still resolves, so no record citing it breaks,
and it is never served as current. The lineage
validators refuse a cited uid that resolves nowhere unless the record lists
it in its top-level ``unregistered`` marker, and :func:`private_reasons` says
why a record cites evidence that is not public.

Code releases are not content-addressed: a code's identity is its name and
release. They are authored in ``releases/<representation>.json`` under the
data root as ``{aliases, releases}``: ``aliases`` the registry row ids that
name the representation (``quantum-espresso`` for ``qe``), ``releases`` an
append-only list of :data:`RELEASE_KEYS` (an entry is never removed and its
version, tag, commit, released and spdx never change; its license_source text
may be corrected), the licence read at that release's
tag and ``released`` the tag date in UTC (the tagger date of an annotated tag,
else the date of the tagged commit). :func:`code_releases` reads them from the same roots and lists every
representation (``codes.json``), with empty lists where none is registered;
the registry file holds them under ``code``. A release file may also
carry ``visibility``: ``"private"`` for a code whose source is not public;
absent or ``"public"``, the code is public. :func:`private_reasons` reads it.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import NamedTuple

_PACKAGE = Path(__file__).resolve().parent
_DATA_DIR = _PACKAGE.parent / "docs" / "data"
REGISTRY = _PACKAGE / "data" / "registry.json"

MODEL_ROLES = ("model", "training_state")
_HEX64 = re.compile(r"[0-9a-f]{64}")

# The fixed keys under lineage.conditions that cite a model, one set per node a
# model serves, the same for every representation so a model compares across
# codes. Potential: the model a lineage evaluates, and the model a training run
# starts from. SetVoltage: the calibration file a set-voltage device model
# reads. A node's keys are normally fixed by its first registered record;
# SetVoltage's are fixed by ruling instead, because its calibration stays
# private to its owner and is never registered (a record lists it in
# `unregistered`). Each value is the bare uid, 64 lowercase hex, no "sha256:".
CITATION_KEYS = {"Potential": ("potential_sha256", "base_potential_sha256"),
                 "SetVoltage": ("calibration_sha256",)}
# The nodes whose keys are fixed by ruling: what they cite is never registered,
# so the commons accepts no model record for them.
RULED_NODES = ("SetVoltage",)

# The fixed keys under lineage.conditions that cite a dataset, one set per node
# of the citing lineage. A separate table from CITATION_KEYS, whose keys every
# reader resolves as a model, and whose copy in docs/assets/private-members.js
# a deployed site Worker checks byte for byte. Each value is the bare dataset
# uid, 64 lowercase hex. Nodes in sorted order, as registry.json writes them.
DATASET_KEYS = {"Forces": ("structure_set_sha256",),
                "PotentialForceFitError": ("heldout_set_sha256",)}

# How a reading code matches label names in a dataset file, and the unit it
# assumes for each label: {reader: {label: (names, unit id)}}. A name matches
# when it is ASCII and its ASCII lowercase is one of the names. GPUMD v4.7
# lowercases the whole comment line with tolower on bytes
# (structure.cu:195-197), takes a token starting with energy= (215), virial=
# (289) or stress= (308), the last one winning, and takes the last per-atom
# property named force or forces (structure.cu:444). It converts no unit:
# eV, eV/A, eV and eV/A^3, with a stress turned into a virial by -V/N
# (structure.cu:320).
LABEL_RULES = {
    "gpumd": {"energy": (("energy",), "ev"),
              "forces": (("force", "forces"), "eV_per_A"),
              "virial": (("virial",), "ev"),
              "stress": (("stress",), "eV_per_A3")},
}
DATASET_LABELS = ("energy", "forces", "virial", "stress")


class EvidenceError(Exception):
    """A record is malformed or does not reproduce its uid."""


def model_uid(digests: list[str]) -> str:
    """The uid of a model from the sha256 of each file of role ``model``.

    One file: its sha256, the bytes the evaluating code reads. Several (SNAP,
    GAP, MEAM): the sha256 of the canonical JSON ``{"files": [...]}``,
    digests sorted. ``training_state`` files never enter.
    """
    if not digests:
        raise EvidenceError("a model has at least one file of role 'model'")
    if len(digests) == 1:
        return digests[0]
    blob = json.dumps({"files": sorted(digests)}, sort_keys=True,
                      separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class Kind(NamedTuple):
    directory: str
    uid_path: tuple[str, ...]


KINDS = {
    "configuration": Kind("configurations", ("canonical", "uid")),
    "dataset": Kind("datasets", ("uid",)),
    "model": Kind("models", ("uid",)),
}


def record_uids(kind: str, record: dict) -> list:
    """``[uid, *aliases]``: the uid a record states at its kind's uid path,
    then the former uids it keeps beside it under ``aliases``."""
    *parents, key = KINDS[kind].uid_path
    for parent in parents:
        record = record.get(parent) if isinstance(record, dict) else None
    if not isinstance(record, dict):
        return [None]
    return [record.get(key), *(record.get("aliases") or [])]


def records(kind: str, data_dir: Path) -> list[tuple[str, dict]]:
    """``(path relative to data_dir, record)`` for every record of a kind;
    a hidden file (name starting with ".") is not a record."""
    directory = KINDS[kind].directory
    return [(f"{directory}/{f.name}", json.loads(f.read_text()))
            for f in sorted((Path(data_dir) / directory).glob("*.json"))
            if not f.name.startswith(".")]


def check(kind: str, record: dict, *, where: str) -> str:
    """A record's uid, after the checks its kind defines.

    Every kind: the uid and each alias are 64 lowercase hex, and
    ``retracted``, when present, is ``{date: YYYY-MM-DD, reason}``. A model
    additionally reproduces its uid from its files, and a dataset states its
    uid as its one file's sha256 (configurations reproduce theirs through
    ``omai.configurations``, which needs spglib).
    """
    uids = record_uids(kind, record)
    if not all(isinstance(u, str) and _HEX64.fullmatch(u) for u in uids):
        raise EvidenceError(f"{where}: uid and aliases must be 64 lowercase hex")
    gone = record.get("retracted")
    if "retracted" in record and not (
            isinstance(gone, dict) and set(gone) == {"date", "reason"}
            and _is_date(gone["date"])
            and isinstance(gone["reason"], str) and gone["reason"].strip()):
        raise EvidenceError(f"{where}: retracted must be {{date: YYYY-MM-DD, "
                            f"reason}}")
    uid = uids[0]
    if kind == "dataset" and "aliases" in record:
        raise EvidenceError(f"{where}: a dataset carries no aliases, since its "
                            f"uid is its file's sha256")
    if kind == "model":
        _check_model(record, uid, where=where)
    elif kind == "dataset":
        _check_dataset(record, uid, where=where)
    return uid


def _check_model(record: dict, uid: str, *, where: str) -> None:
    from omai.lineages import LineageError, _validate_manifest

    for key in ("name", "family", "format", "citation"):
        if not isinstance(record.get(key), str) or not record[key]:
            raise EvidenceError(f"{where}: {key} must be a non-empty string")
    # A node without fixed citation keys could not be cited by a lineage; a
    # node whose keys are fixed by ruling cites evidence that is never registered.
    nodes = sorted(set(CITATION_KEYS) - set(RULED_NODES))
    if record.get("node", "Potential") not in nodes:
        raise EvidenceError(f"{where}: node must be one of {nodes}")
    files = record.get("files")
    try:
        _validate_manifest(files, where=where)
    except LineageError as exc:
        raise EvidenceError(str(exc)) from None
    roles = {f["role"] for f in files}
    if not roles <= set(MODEL_ROLES):
        raise EvidenceError(f"{where}: file roles must be in {MODEL_ROLES}")
    digests = [f["sha256"] for f in files if f["role"] == "model"]
    if model_uid(digests) != uid:
        raise EvidenceError(
            f"{where}: uid {uid[:12]} is not the uid of its model files "
            f"{model_uid(digests)[:12]}")
    _check_shared(record, where=where)
    if "training_set_sha256" in record and not (
            isinstance(record["training_set_sha256"], str)
            and _HEX64.fullmatch(record["training_set_sha256"])):
        raise EvidenceError(f"{where}: training_set_sha256 must be a dataset "
                            f"uid, 64 lowercase hex")


def _check_shared(record: dict, *, where: str) -> None:
    """elements, license and provenance, as a model and a dataset state them."""
    elements = record.get("elements")
    if (not isinstance(elements, list) or not elements
            or elements != sorted(set(elements))):
        raise EvidenceError(f"{where}: elements must be a sorted, unique, "
                            f"non-empty list")
    lic = record.get("license")
    if (not isinstance(lic, dict) or set(lic) != {"spdx", "license_source"}
            or not all(isinstance(v, str) and v for v in lic.values())):
        raise EvidenceError(f"{where}: license must be {{spdx, license_source}}")
    prov = record.get("provenance")
    if (not isinstance(prov, list) or not prov
            or not all(isinstance(p, dict) and {"kind", "ref"} <= set(p)
                       for p in prov)):
        raise EvidenceError(f"{where}: provenance must be a non-empty list of "
                            f"{{kind, ref, detail}}")


def _check_dataset(record: dict, uid: str, *, where: str) -> None:
    """A dataset record's shape: its one file's sha256 is the uid, the counts
    are positive, the provenance names the reference method, and each label
    is a name the reader's rule matches (:data:`LABEL_RULES`)."""
    from omai.lineages import LineageError, _validate_manifest

    for key in ("name", "format", "citation"):
        if not isinstance(record.get(key), str) or not record[key]:
            raise EvidenceError(f"{where}: {key} must be a non-empty string")
    if record.get("doi") is not None and not (
            isinstance(record["doi"], str) and record["doi"]):
        raise EvidenceError(f"{where}: doi must be a non-empty string or null")
    files = record.get("files")
    try:
        _validate_manifest(files, where=where)
    except LineageError as exc:
        raise EvidenceError(str(exc)) from None
    if len(files) != 1 or files[0]["role"] != "structure_set":
        raise EvidenceError(f"{where}: files must be one pointer of role "
                            f"'structure_set'")
    if files[0]["sha256"] != uid:
        raise EvidenceError(f"{where}: uid {uid[:12]} is not the sha256 of its "
                            f"file {files[0]['sha256'][:12]}")
    counts = [record.get(k) for k in ("frames", "atoms")]
    if (not all(isinstance(n, int) and not isinstance(n, bool) and n > 0
                for n in counts) or counts[1] < counts[0]):
        raise EvidenceError(f"{where}: frames and atoms must be positive "
                            f"integers, atoms at least frames")
    _check_shared(record, where=where)
    if not any(p.get("kind") == "reference_method" for p in record["provenance"]):
        raise EvidenceError(f"{where}: provenance must name the reference "
                            f"method (an entry of kind 'reference_method')")
    labels = record.get("labels")
    reader = labels.get("reader") if isinstance(labels, dict) else None
    rule = LABEL_RULES.get(reader) if isinstance(reader, str) else None
    if (rule is None or not {"energy", "forces"} <= set(labels)
            or not set(labels) <= {"reader", *DATASET_LABELS}):
        raise EvidenceError(
            f"{where}: labels must be {{reader, energy, forces, virial?, "
            f"stress?}}, reader in {sorted(LABEL_RULES)}")
    for name in DATASET_LABELS:
        if name not in labels:
            continue
        key, (names, _) = labels[name], rule[name]
        if not (isinstance(key, str) and key.isascii() and key.lower() in names):
            raise EvidenceError(
                f"{where}: labels.{name} must be a name in the file that "
                f"{reader}'s ASCII case-insensitive match reads as one of "
                f"{list(names)}")


def default_roots() -> list[Path]:
    """``docs/data/`` in a source tree, else the registry the wheel ships."""
    return [_DATA_DIR] if _DATA_DIR.is_dir() else [REGISTRY]


def resolve(kind: str, uid: str, roots: list[Path] | None = None) -> str | None:
    """Where a registered uid or alias lives, as the record's path under its
    data root (``models/nep89-20250409.json``); None when no root registers
    it. A root that does not exist raises FileNotFoundError. Roots are
    trusted: a caller checks an overlay among them with
    :func:`omai.overlays.load` first, as the lineage functions do."""
    hit = _lookup(kind, uid, roots)
    return hit[0] if hit else None


def _lookup(kind: str, uid: str, roots: list[Path] | None) -> tuple | None:
    """``(path, retracted)`` for the first root registering a uid or alias,
    ``retracted`` the record's ``{date, reason}`` or None; None when no root
    registers it."""
    for root in default_roots() if roots is None else roots:
        root = Path(root)
        if root.is_dir():
            # ponytail: rescans the directory per call; index it once if a
            # validator resolves many uids in a loop.
            for path, record in records(kind, root):
                if uid in record_uids(kind, record):
                    return path, record.get("retracted")
        else:
            doc = json.loads(root.read_text())
            hit = doc.get(kind, {}).get(uid)
            if hit is not None:
                return hit, doc.get("retracted", {}).get(kind, {}).get(uid)
    return None


RELEASE_KEYS = ("version", "tag", "commit", "released", "spdx", "license_source")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _is_date(value) -> bool:
    """``value`` is a real calendar date written YYYY-MM-DD in ASCII digits."""
    if not (isinstance(value, str) and _DATE.fullmatch(value)):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def release_files(data_dir: Path) -> dict[str, dict]:
    """``{representation: {aliases, releases}}`` as authored under
    ``<data_dir>/releases/``: ``<rep>.json``, or ``<ns>/<code>.json`` for an
    overlay code named ``ns:code`` (no colon in any path)."""
    root = Path(data_dir) / "releases"
    return {":".join(f.relative_to(root).with_suffix("").parts): json.loads(f.read_text())
            for f in sorted([*root.glob("*.json"), *root.glob("*/*.json")])
            if not any(p.startswith(".") for p in f.relative_to(root).parts)}


def check_releases(files: dict[str, dict], representations) -> dict[str, dict]:
    """``{representation: {aliases, releases}}`` for every representation,
    after checking each release file: it names a representation; ``visibility``,
    when present, is ``"public"`` or ``"private"``; each alias
    is neither a representation nor another's alias; each release is exactly
    :data:`RELEASE_KEYS`, non-empty strings, ``commit`` 40 lowercase hex,
    ``released`` YYYY-MM-DD, its ``version`` unique within the file; no
    version or tag string names two commits."""
    owner: dict[str, str] = {}
    for rep, doc in files.items():
        where = f"releases/{rep.replace(':', '/')}.json"
        if rep not in representations:
            raise EvidenceError(f"{where}: {rep!r} is not a representation")
        if (not isinstance(doc, dict) or set(doc) - {"visibility"} != {"aliases", "releases"}
                or doc.get("visibility", "public") not in ("public", "private")
                or not isinstance(doc["aliases"], list)
                or not isinstance(doc["releases"], list) or not doc["releases"]):
            raise EvidenceError(f"{where}: must be {{aliases, releases, visibility?}} "
                                f"with at least one release")
        for alias in doc["aliases"]:
            if (not isinstance(alias, str) or not alias
                    or alias in representations or alias in owner):
                raise EvidenceError(f"{where}: alias {alias!r} names a "
                                    f"representation or is already an alias")
            owner[alias] = rep
        seen: dict[str, str] = {}
        for r in doc["releases"]:
            if (not isinstance(r, dict) or set(r) != set(RELEASE_KEYS)
                    or not all(isinstance(r[k], str) and r[k] for k in RELEASE_KEYS)
                    or not _COMMIT.fullmatch(r["commit"])
                    or not _DATE.fullmatch(r["released"])):
                raise EvidenceError(f"{where}: a release is {RELEASE_KEYS}, "
                                    f"commit 40 hex, released YYYY-MM-DD")
            for name in {r["version"], r["tag"]}:
                if seen.setdefault(name, r["commit"]) != r["commit"]:
                    raise EvidenceError(f"{where}: {name!r} names two commits")
        versions = [r["version"] for r in doc["releases"]]
        if len(set(versions)) != len(versions):
            raise EvidenceError(f"{where}: a version is registered twice")
    return {rep: files.get(rep) or {"aliases": [], "releases": []}
            for rep in representations}


def code_releases(roots: list[Path] | None = None) -> dict[str, dict]:
    """``{representation: {aliases, releases}}`` for every representation
    of the roots (a data directory's ``codes.json``, when it has one, and its
    release files; a registry file's ``code``), each root's aliases and
    releases appended in root order, so an overlay may add a release of a
    public code."""
    out: dict[str, dict] = {}
    for root in default_roots() if roots is None else roots:
        root = Path(root)
        if root.is_dir():
            files = release_files(root)
            listed = root / "codes.json"
            reps = json.loads(listed.read_text()) if listed.is_file() else {}
            codes = {rep: files.get(rep) or {"aliases": [], "releases": []}
                     for rep in {**reps, **files}}
        else:
            codes = json.loads(root.read_text()).get("code", {})
        for rep, entry in codes.items():
            have = out.setdefault(rep, {"aliases": [], "releases": []})
            for key in ("aliases", "releases"):
                have[key] = have[key] + [x for x in entry[key] if x not in have[key]]
    return out


def model_citations(lineage: dict, roots: list[Path] | None = None) -> list[dict]:
    """Every model a lineage cites, ``{key, uid, record}``, ``record`` being
    the resolved path or None. A report: an unregistered uid is not refused."""
    conditions = lineage.get("conditions") or {}
    return [{"key": key, "uid": conditions[key],
             "record": resolve("model", conditions[key], roots)}
            for keys in CITATION_KEYS.values() for key in keys
            if key in conditions]


def private_reasons(record, registry: dict | None = None) -> list[dict]:
    """Why a record cites evidence that is not public, ``[{field, kind}]``;
    ``[]`` when it cites none. Fail closed on shape:

    - ``unregistered`` present and not ``[]``: one reason per entry, ``kind``
      the entry's kind (``configuration``, ``dataset`` or ``model``, else
      None). A value that is not a list is one reason with kind None.
    - ``overlay_version`` present and not null: kind ``node``.
    - ``lineage.material.configuration`` (``sha256:`` stripped) absent from
      the registry: kind ``configuration``.
    - any key of ``registry["citation_keys"]`` present in
      ``lineage.conditions`` whose value is not a registered model uid:
      ``field`` ``conditions.<key>``, kind ``model``.
    - any key of ``registry["dataset_keys"]`` present in
      ``lineage.conditions`` whose value is not a registered dataset uid:
      ``field`` ``conditions.<key>``, kind ``dataset``.
    - ``execution.registry`` present: one reason per row whose ``id`` is no
      representation or alias of ``registry["code"]``, or whose code row has
      a ``visibility`` other than ``"public"`` (absent: public); a value that
      is not a list is one reason. Field ``execution.registry``, kind
      ``code``. The code is checked, never its release. A row whose
      ``version`` is a key of ``registry["model_labels"]`` names a model, not
      a code, and gives none (models are checked by their citation keys).
    - a record that is not an object: field ``record``, kind None.

    ``registry`` is a registry.json document (default: the one this package
    ships); one whose tables are missing, or whose ``citation_keys`` is not
    exactly :data:`CITATION_KEYS`, or whose ``dataset_keys`` is not exactly
    :data:`DATASET_KEYS` (same nodes, same keys in order), raises
    ValueError rather than checking fewer keys. A stale copy over-refuses a
    uid registered after it was built; a key bound later makes the copy and
    the library disagree, which raises, so a reader prefers the live
    registry.
    docs/assets/private-members.js is the same predicate for the site;
    ``omai/vectors/private.json`` holds the cases both must agree on.
    """
    if registry is None:
        registry = json.loads(REGISTRY.read_text())
    if not (isinstance(registry, dict)
            and all(isinstance(registry.get(t), dict)
                    for t in ("citation_keys", "code", "configuration", "dataset",
                              "dataset_keys", "model", "model_labels"))
            and registry["citation_keys"] == {
                node: list(keys) for node, keys in CITATION_KEYS.items()}
            and registry["dataset_keys"] == {
                node: list(keys) for node, keys in DATASET_KEYS.items()}):
        raise ValueError("registry lacks code, configuration, dataset, model or model_labels, "
                         "or its citation_keys is not CITATION_KEYS or its dataset_keys is "
                         "not DATASET_KEYS")
    if not isinstance(record, dict):
        return [{"field": "record", "kind": None}]
    out = []
    if "unregistered" in record:
        listed = record["unregistered"]
        if not isinstance(listed, list):
            out.append({"field": "unregistered", "kind": None})
        for entry in listed if isinstance(listed, list) else []:
            kind = entry.get("kind") if isinstance(entry, dict) else None
            kind = kind if isinstance(kind, str) and kind in KINDS else None
            out.append({"field": "unregistered", "kind": kind})
    if record.get("overlay_version") is not None:
        out.append({"field": "overlay_version", "kind": "node"})
    lineage = record.get("lineage")
    if lineage is None:
        lineage = record.get("recipe")
    lineage = lineage if isinstance(lineage, dict) else {}
    material = lineage.get("material")
    if isinstance(material, dict) and "configuration" in material:
        pin = material["configuration"]
        if isinstance(pin, str) and pin.startswith("sha256:"):
            pin = pin[len("sha256:"):]
        if not (isinstance(pin, str) and pin in registry["configuration"]):
            out.append({"field": "material.configuration", "kind": "configuration"})
    conditions = lineage.get("conditions")
    conditions = conditions if isinstance(conditions, dict) else {}
    for keys in registry["citation_keys"].values():
        for key in keys:
            uid = conditions.get(key)
            if key in conditions and not (isinstance(uid, str)
                                          and uid in registry["model"]):
                out.append({"field": f"conditions.{key}", "kind": "model"})
    for keys in registry["dataset_keys"].values():
        for key in keys:
            uid = conditions.get(key)
            if key in conditions and not (isinstance(uid, str)
                                          and uid in registry["dataset"]):
                out.append({"field": f"conditions.{key}", "kind": "dataset"})
    execution = record.get("execution")
    if isinstance(execution, dict) and "registry" in execution:
        codes = {name: entry for rep, entry in registry["code"].items()
                 if isinstance(entry, dict)
                 for name in (rep, *(entry["aliases"] if isinstance(
                     entry.get("aliases"), list) else []))}
        rows = execution["registry"]
        for row in rows if isinstance(rows, list) else [None]:
            row = row if isinstance(row, dict) else {}
            code, version = row.get("id"), row.get("version")
            if isinstance(version, str) and version in registry["model_labels"]:
                continue
            entry = codes.get(code) if isinstance(code, str) else None
            if entry is None or entry.get("visibility", "public") != "public":
                out.append({"field": "execution.registry", "kind": "code"})
    return out
