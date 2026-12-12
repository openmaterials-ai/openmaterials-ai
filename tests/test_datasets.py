"""The dataset evidence kind: a labelled structure set, registered by the sha256
of its file and cited by a lineage under omai.evidence.DATASET_KEYS, a table
apart from the model keys (CITATION_KEYS).

Covers the record check, the registration script's reading of a GPUMD extended
XYZ file, the lineage validators' resolution of a dataset key, the private
reasons it gives, and that the model keys and every existing vector stay as
they were."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from omai import lineages as lin
from omai.evidence import (
    CITATION_KEYS,
    DATASET_KEYS,
    EvidenceError,
    check,
    model_citations,
    private_reasons,
    resolve,
)
from omai.schema import validate_record
from omai.tools.register_dataset import RegistrationError, build_record, main

_REPO = Path(__file__).resolve().parents[1]
_GRAPH = json.loads((_REPO / "docs" / "data" / "graph.json").read_text())
_NAME_TO_UID = {n["id"]: n["uid"] for n in _GRAPH["nodes"]}
PRIVATE = "8" * 64

_FRAME = """2
Energy=-10.5 Lattice="5 0 0 0 5 0 0 0 5" Properties=species:S:1:pos:R:3:force:R:3
Si 0.0 0.0 0.0 0.1 0.2 0.3
Si 1.3 1.3 1.3 -0.1 -0.2 -0.3
"""
_FRAME_O = """3
Energy=-12.0 Lattice="6 0 0 0 6 0 0 0 6" Properties=species:S:1:pos:R:3:force:R:3
Si 0.0 0.0 0.0 0.1 0.0 0.0
O 1.6 0.0 0.0 -0.05 0.0 0.0
O -1.6 0.0 0.0 -0.05 0.0 0.0
"""
_META = {
    "name": "fixture set",
    "citation": "A fixture, not a published dataset.",
    "license": {"spdx": "CC0-1.0", "license_source": "written for this test"},
    "provenance": [{"kind": "reference_method", "ref": "none",
                    "detail": "synthetic labels, no reference calculation"}],
    "labels": {"energy": "Energy", "forces": "force"},
}
_VIRIAL = 'virial="1 0 0 0 1 0 0 0 1"'


def _xyz(tmp_path, text=_FRAME + _FRAME_O, name="train.xyz"):
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    return path


def _registered(tmp_path):
    """A data root holding one dataset record, and that record."""
    record = build_record(_xyz(tmp_path), _META)
    (tmp_path / "root" / "datasets").mkdir(parents=True)
    (tmp_path / "root" / "datasets" / "fixture.json").write_text(json.dumps(record))
    return tmp_path / "root", record


# --- the record ---------------------------------------------------------------

def test_a_registered_file_gives_a_valid_record(tmp_path):
    path = _xyz(tmp_path)
    record = build_record(path, _META)
    assert record["uid"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (record["frames"], record["atoms"], record["elements"]) == (2, 5, ["O", "Si"])
    assert record["files"] == [{"path": "train.xyz", "role": "structure_set",
                                "sha256": record["uid"], "bytes": path.stat().st_size}]
    assert record["labels"] == {"reader": "gpumd", "energy": "Energy", "forces": "force"}
    assert record["provenance"][-1]["kind"] == "registration"
    assert check("dataset", record, where="fixture") == record["uid"]


def test_the_script_writes_the_record(tmp_path):
    meta = tmp_path / "meta.json"
    meta.write_text(json.dumps({**_META, "frames": 2, "atoms": 5}))
    out = tmp_path / "out" / "fixture.json"
    main([str(_xyz(tmp_path)), "--meta", str(meta), "--out", str(out)])
    assert json.loads(out.read_text()) == build_record(_xyz(tmp_path), _META)


@pytest.mark.parametrize("uid", ["0" * 64, "A" * 64, "sha256:" + "0" * 64])
def test_a_bad_uid_is_refused(tmp_path, uid):
    record = build_record(_xyz(tmp_path), _META)
    with pytest.raises(EvidenceError):
        check("dataset", {**record, "uid": uid}, where="fixture")


@pytest.mark.parametrize("change", [
    lambda r: r["labels"].pop("forces"),
    lambda r: r["labels"].pop("energy"),
    lambda r: r["labels"].update(forces={"key": "force", "unit": "eV_per_A"}),
    lambda r: r["labels"].update(forces="REF_forces"),
    lambda r: r["labels"].update(stress="\u017ftre\u017f\u017f"),
    lambda r: r["labels"].update(forces="force\u017f"),
    lambda r: r["labels"].update(unique=True),
    lambda r: r["labels"].update(reader="ase"),
    lambda r: r["labels"].update(reader=["gpumd"]),
    lambda r: r["labels"].update(reader={"gpumd": 1}),
    lambda r: r["labels"].update(dipole="dipole"),
    lambda r: r.update(aliases=["0" * 64]),
    lambda r: r.update(provenance=[{"kind": "repository", "ref": "x"}]),
    lambda r: r.update(frames=0),
    lambda r: r.update(atoms=1),
    lambda r: r["files"][0].update(role="model"),
    lambda r: r.update(files=r["files"] * 2),
    lambda r: r.pop("citation"),
], ids=["no forces", "no energy", "label an object", "key outside the rule",
        "long s stress", "long s forces", "unique field", "unknown reader",
        "reader a list", "reader an object", "unknown label", "aliases",
        "no reference method", "no frames", "fewer atoms than frames",
        "wrong role", "two files", "no citation"])
def test_a_malformed_label_block_or_record_is_refused(tmp_path, change):
    record = json.loads(json.dumps(build_record(_xyz(tmp_path), _META)))
    change(record)
    with pytest.raises(EvidenceError):
        check("dataset", record, where="fixture")


_FRAME_V = _FRAME.replace("Energy=-10.5", "Energy=-10.5 " + _VIRIAL)
_BOTH = _FRAME.replace("force:R:3", "force:R:3:FORCES:R:3").replace(
    "0.1 0.2 0.3", "0.1 0.2 0.3 0 0 0").replace("-0.1 -0.2 -0.3", "-0.1 -0.2 -0.3 0 0 0")


@pytest.mark.parametrize("text, match", [
    (_BOTH, "exactly one per-atom force"),
    (_FRAME.replace("force:R:3", "forces:R:3"), "exactly one per-atom force"),
    (_FRAME.replace("Energy=-10.5", "Energy=-10.5 energy=-11.0"), "exactly one energy="),
    (_FRAME.replace("Energy=-10.5", "energy=-10.5"), "exactly one energy="),
    (_FRAME.replace("Energy=-10.5 ", ""), "exactly one energy="),
    (_FRAME.replace("Energy=-10.5", "Energy=-10.5 " + _VIRIAL),
     "only as the record declares it"),
    (_FRAME.replace("2\n", "3\n", 1), "atom 3 has 0 tokens"),
    (_FRAME.replace("2\n", "3\n", 1).rstrip("\n"), "fewer lines"),
    (_FRAME.replace("Si 1.3 1.3 1.3 -0.1 -0.2 -0.3", "Si 1.3 1.3"), "tokens"),
    (_FRAME.replace("Si 1.3 1.3 1.3 -0.1 -0.2 -0.3", "Si 1.3 1.3 1.3 -0.1 -0.2 -0.3 9"),
     "tokens"),
    (_FRAME.replace("species:S:1:pos:R:3:force:R:3", "species:S:1:xyz:R:3:force:R:3"),
     "species and pos"),
    (_FRAME.replace('Lattice="5 0 0 0 5 0 0 0 5" ', ""), "lattice="),
    (_FRAME.replace("Energy=-10.5", "Energy=-10.5\u00a0" + _VIRIAL), "exactly one energy="),
    (_FRAME.replace("2\n", "\uff12\n", 1), "one integer"),
    (_FRAME.replace("0.1 0.2 0.3", "0.1 0.2 \uff13"), "ASCII decimal"),
    (_FRAME.replace("Si 0.0", "S\u00ed 0.0"), "not ASCII"),
    (_FRAME + "\n" + _FRAME_O, "never read"),
    (_FRAME + "\n\n" + _FRAME_O, "never read"),
], ids=["force and FORCES", "forces for force", "two energy=", "energy= for Energy=",
        "no energy", "undeclared virial", "short frame", "short file", "short row", "long row",
        "no pos", "no lattice", "nbsp joins virial to energy", "full-width count",
        "full-width digit", "non-ASCII species", "blank line between frames",
        "two blank lines between frames"])
def test_an_ambiguous_or_mismatched_file_is_refused(tmp_path, text, match):
    with pytest.raises(RegistrationError, match=match):
        build_record(_xyz(tmp_path, text), _META)


def test_a_blank_line_ends_the_file_as_gpumd_reads_it(tmp_path):
    # GPUMD's read_exyz stops at the first line with no tokens where a count is
    # expected (structure.cu:528-531): two 2-atom frames with a blank line
    # between them are one frame to GPUMD. The script refuses the file rather
    # than count two.
    text = _FRAME + "\n" + _FRAME
    with pytest.raises(RegistrationError, match="blank line 5"):
        build_record(_xyz(tmp_path, text), _META)
    # Trailing blank lines end the file and are read.
    record = build_record(_xyz(tmp_path, _FRAME + _FRAME + "\n  \n\t\n"), _META)
    assert (record["frames"], record["atoms"]) == (2, 4)


def test_a_non_utf8_file_is_refused_cleanly(tmp_path):
    text = _FRAME.replace("Energy=-10.5", "Energy=-10.5 note=caf\u00e9").encode("latin-1")
    with pytest.raises(RegistrationError, match="UTF-8"):
        build_record(_xyz(tmp_path, text), _META)


def test_gpumd_reading_quirks_are_accepted(tmp_path):
    # A trailing colon in Properties: get_tokens drops the empty field and the
    # triple count uses integer division (structure.cu:431, 437).
    text = _FRAME.replace("force:R:3", "force:R:3:")
    assert build_record(_xyz(tmp_path, text), _META)["atoms"] == 2
    # Spaces around = are removed before tokenizing (remove_spaces, error.cu).
    text = _FRAME.replace("Energy=-10.5", "Energy = -10.5")
    assert build_record(_xyz(tmp_path, text), _META)["atoms"] == 2
    # A form feed is not a GPUMD token separator, so it stays in its token.
    text = _FRAME.replace("Energy=-10.5", "Energy=-10.5 note=a\x0cb")
    assert build_record(_xyz(tmp_path, text), _META)["atoms"] == 2


def test_a_declared_virial_must_appear_in_a_frame(tmp_path):
    meta = {**_META, "labels": {**_META["labels"], "virial": "virial"}}
    with pytest.raises(RegistrationError, match="no frame carries it"):
        build_record(_xyz(tmp_path), meta)
    # One frame with a virial suffices. GPUMD writes -1e6 for the others.
    record = build_record(_xyz(tmp_path, _FRAME_V + _FRAME_O), meta)
    assert record["labels"]["virial"] == "virial"


def test_gpumd_lowercase_keys_read_as_the_declared_ones(tmp_path):
    # GPUMD lowercases the comment line, so lowercase properties= and lattice=
    # are valid input. The declared keys still name the same columns.
    text = _FRAME.replace("Properties=", "properties=").replace("Lattice=", "lattice=")
    assert build_record(_xyz(tmp_path, text), _META)["atoms"] == 2


def test_stated_counts_must_match_the_file(tmp_path):
    with pytest.raises(RegistrationError, match="frames"):
        build_record(_xyz(tmp_path), {**_META, "frames": 3})
    with pytest.raises(RegistrationError, match="elements"):
        build_record(_xyz(tmp_path), {**_META, "elements": ["Si"]})


# --- the citation keys --------------------------------------------------------

def test_the_dataset_keys_are_a_table_apart_from_the_model_keys():
    assert DATASET_KEYS == {"Forces": ("structure_set_sha256",),
                            "PotentialForceFitError": ("heldout_set_sha256",)}
    # The bound table a deployed site predicate checks byte for byte.
    assert CITATION_KEYS == {"Potential": ("potential_sha256", "base_potential_sha256"),
                             "SetVoltage": ("calibration_sha256",)}
    model = {k for ks in CITATION_KEYS.values() for k in ks}
    assert model.isdisjoint(k for ks in DATASET_KEYS.values() for k in ks)
    registry = json.loads((_REPO / "docs" / "data" / "registry.json").read_text())
    assert registry["citation_keys"] == {n: list(k) for n, k in CITATION_KEYS.items()}
    assert registry["dataset_keys"] == {n: list(k) for n, k in DATASET_KEYS.items()}
    assert registry["dataset"] == {}


def _lineage(node, conditions):
    return {"node": node, "node_uid": _NAME_TO_UID[node], "material": {"name": "Si"},
            "conditions": conditions}


def _check(lineage, roots, **top):
    record = {"id": lin.lineage_id(lineage), "lineage": lineage, **top}
    return lin.validate_light(record, name_to_uid=_NAME_TO_UID, roots=roots)


@pytest.mark.parametrize("node, key", [("Forces", "structure_set_sha256"),
                                       ("PotentialForceFitError", "heldout_set_sha256")])
def test_a_dataset_key_resolves_as_a_dataset(tmp_path, node, key):
    root, record = _registered(tmp_path)
    uid = record["uid"]
    assert resolve("dataset", uid, [root]) == "datasets/fixture.json"
    assert resolve("model", uid, [root]) is None
    _check(_lineage(node, {key: uid}), [root])
    assert lin.unregistered_for(_lineage(node, {key: uid}), [root]) == []
    assert model_citations(_lineage(node, {key: uid}), [root]) == []
    # Unregistered: refused unless listed, and listed as a dataset, not a model.
    lineage = _lineage(node, {key: PRIVATE})
    with pytest.raises(lin.LineageError, match=f"conditions.{key} cites dataset"):
        _check(lineage, [root])
    with pytest.raises(lin.LineageError, match="cites dataset"):
        _check(lineage, [root], unregistered=[{"kind": "model", "uid": PRIVATE}])
    assert lin.unregistered_for(lineage, [root]) == [{"kind": "dataset", "uid": PRIVATE}]
    _check(lineage, [root], unregistered=[{"kind": "dataset", "uid": PRIVATE}])


@pytest.mark.parametrize("value", ["sha256:" + "7" * 64, "7" * 63, None, 7, "7" * 64 + "\n"])
def test_a_dataset_citation_is_a_bare_uid(tmp_path, value):
    lineage = _lineage("Forces", {"structure_set_sha256": value})
    with pytest.raises(lin.LineageError, match="bare 64-hex dataset uid"):
        _check(lineage, [tmp_path])
    assert validate_record({"id": "x", "lineage": lineage})


def test_an_unlisted_unregistered_dataset_makes_the_record_private():
    lineage = _lineage("Forces", {"structure_set_sha256": PRIVATE})
    assert private_reasons({"lineage": lineage}) == [
        {"field": "conditions.structure_set_sha256", "kind": "dataset"}]
    listed = {"lineage": lineage, "unregistered": [{"kind": "dataset", "uid": PRIVATE}]}
    assert private_reasons(listed) == [
        {"field": "unregistered", "kind": "dataset"},
        {"field": "conditions.structure_set_sha256", "kind": "dataset"}]
    # The schema admits the listing with kind dataset.
    assert validate_record({"id": lin.lineage_id(lineage), **listed}) == []


# --- the model record's training set -----------------------------------------

def test_a_model_names_its_training_set_by_a_registered_dataset(tmp_path):
    from omai.map_data import build_registry

    root, dataset = _registered(tmp_path)
    (root / "codes.json").write_text("{}")
    model = json.loads((_REPO / "docs" / "data" / "models" / "si-tersoff.json").read_text())
    (root / "models").mkdir()
    with_set = {**model, "training_set_sha256": dataset["uid"]}
    (root / "models" / "m.json").write_text(json.dumps(with_set))
    registry = build_registry(root)
    assert registry["dataset"] == {dataset["uid"]: "datasets/fixture.json"}
    (root / "models" / "m.json").write_text(json.dumps({**model, "training_set_sha256": PRIVATE}))
    with pytest.raises(ValueError, match="names no dataset record"):
        build_registry(root)
    with pytest.raises(EvidenceError, match="training_set_sha256"):
        check("model", {**model, "training_set_sha256": "sha256:" + PRIVATE}, where="m")


# --- the vectors --------------------------------------------------------------

_PRIVATE = json.loads((_REPO / "omai" / "vectors" / "private.json").read_text())


def _cites_a_dataset(member):
    keys = {k for ks in DATASET_KEYS.values() for k in ks}
    text = json.dumps(member)
    return any(k in text for k in keys) or '"dataset"' in text


def test_a_case_without_dataset_evidence_ignores_the_dataset_table():
    # The reasons of every case that names no dataset key and lists no dataset
    # are the same whatever the dataset table holds, so the dataset tables
    # change no reason a record without dataset keys gets.
    emptied = {**_PRIVATE["registry"], "dataset": {}}
    cases = [c for c in _PRIVATE["cases"] if not _cites_a_dataset(c["member"])]
    assert len(cases) >= 42
    for case in cases:
        assert private_reasons(case["member"], emptied) == case["reasons"], case["name"]


def test_the_vectors_cover_the_dataset_rules():
    by = {c["name"]: c["reasons"] for c in _PRIVATE["cases"]}
    assert by["structure_set_registered"] == by["heldout_set_registered"] == []
    assert by["unregistered_dataset"] == [{"field": "unregistered", "kind": "dataset"}]
    # A dataset uid under a model key is a model no registry holds, and the
    # other way round: the two tables never resolve each other's uids.
    assert by["potential_a_dataset_uid"] == [
        {"field": "conditions.potential_sha256", "kind": "model"}]
    assert by["structure_set_a_model_uid"] == [
        {"field": "conditions.structure_set_sha256", "kind": "dataset"}]
    assert by["training_set_not_a_dataset_key"] == []
    assert by["structure_set_array_of_registered"] == [
        {"field": "conditions.structure_set_sha256", "kind": "dataset"}]
    # Both predicates read a legacy record's recipe as its lineage, so a dataset
    # key there is a citation like one under lineage.
    assert by["legacy_recipe_structure_set"] == [
        {"field": "conditions.structure_set_sha256", "kind": "dataset"}]
    refused = {r["name"] for r in _PRIVATE["refused_registries"]}
    assert {"dataset_missing", "dataset_not_an_object", "dataset_keys_missing",
            "dataset_keys_missing_a_node", "dataset_keys_value_a_string",
            "dataset_keys_extra_node"} <= refused


def test_a_registry_with_reordered_nodes_is_accepted():
    # The vectors are written with sorted keys, so a reordered table cannot be
    # stored there. Both predicates walk the registry's node order, so the
    # reasons are the same up to order.
    for table, nodes in (("dataset_keys", DATASET_KEYS), ("citation_keys", CITATION_KEYS)):
        reordered = {**_PRIVATE["registry"],
                     table: {n: list(nodes[n]) for n in reversed(list(nodes))}}
        assert list(reordered[table]) != list(_PRIVATE["registry"][table])
        for case in _PRIVATE["cases"]:
            got = private_reasons(case["member"], reordered)
            assert sorted(map(json.dumps, got)) == sorted(map(json.dumps, case["reasons"]))
