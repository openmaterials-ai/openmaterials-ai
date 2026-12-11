"""Write a dataset record (:mod:`omai.evidence`, kind ``dataset``) from a GPUMD
extended XYZ file.

CI never reads dataset files, so the registrant runs this once on the file and
commits the record it writes. The script reads the file as bytes, the way
GPUMD v4.7 reads train.xyz and test.xyz (src/main_nep/structure.cu, with the
tokenizer of src/utilities/error.cu):

- The file is UTF-8. Lines end at ``\\n`` (std::getline). Tokens split on
  ASCII whitespace (std::istringstream), so a non-ASCII space joins its
  neighbours into one token as it does in GPUMD.
- On a comment line the spaces and tabs around ``=``, after an opening quote
  and before a closing quote are removed first (remove_spaces), and the line
  is lowercased byte by byte (structure.cu:195-197).
- Reading stops at the first line with no tokens where an atom count is
  expected (structure.cu:528-531). The script refuses a file in which a
  non-blank line follows that point, since GPUMD would never read it.

It checks, frame by frame:

- The count line is one ASCII integer, at least 1, and that many atom lines
  follow, each with exactly as many tokens as the properties declare
  (structure.cu:122-124).
- The comment line holds exactly one ``lattice=`` token (GPUMD requires one,
  structure.cu:283-285), exactly one ``energy=`` token named as the declared
  energy label, at most one ``virial=`` and one ``stress=``, each only when
  the record declares it and named as declared, and exactly one
  ``properties=`` token.
- The properties are ``name:type:columns`` triples with ASCII integer
  columns, a trailing colon allowed as GPUMD reads it (structure.cu:431,
  437). They hold ``species`` and ``pos`` (structure.cu:466-468) and exactly
  one per-atom name that matches ``force`` or ``forces`` case-insensitively,
  the declared force label, so GPUMD's last-match rule (structure.cu:444) and
  an exact-name reader read the same column.
- The species and every pos and force value are ASCII. The values are
  decimal numbers.

Over the file, a declared virial or stress label appears in at least one
frame (GPUMD writes -1e6 for a frame without one, structure.cu:345-349), and
the frame and atom counts and the elements equal those the metadata states,
when it states them. The script then fills the uid (the file's sha256), the
file pointer, the counts and the elements, appends a provenance entry of kind
``registration``, and runs :func:`omai.evidence.check` on the record.

Run: ``python -m omai.tools.register_dataset <file.xyz> --meta <meta.json>
--out <record.json>``. ``meta.json`` holds ``name``, ``citation``, ``license``,
``provenance`` (with an entry of kind ``reference_method``) and ``labels``
(``{energy, forces, virial?, stress?}``, each the name in the file), and
optionally ``format``, ``doi``, ``path``, ``url``, ``frames``, ``atoms`` and
``elements``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from omai.evidence import check

READER = "gpumd"
_INT = re.compile(rb"[+-]?[0-9]+")
_REAL = re.compile(rb"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")
_BLANKS = b" \t"


class RegistrationError(Exception):
    """The file does not match the label block, or its counts disagree."""


def _drop_blanks(line: bytes, runs) -> bytes:
    """``line`` without the spaces and tabs of each run: a run starts next to
    a marked byte and walks away from it (``step`` -1 or 1) until a byte that
    is neither."""
    drop = set()
    for start, step in runs:
        k = start
        while 0 <= k < len(line) and line[k] in _BLANKS:
            drop.add(k)
            k += step
    return bytes(c for n, c in enumerate(line) if n not in drop)


def _remove_spaces(line: bytes) -> bytes:
    """GPUMD's remove_spaces (error.cu): drop the spaces and tabs around each
    ``=``, then those after an opening quote (one following ``=``) and before
    a closing quote."""
    eq = ord("=")
    line = _drop_blanks(line, [r for n, c in enumerate(line) if c == eq
                               for r in ((n - 1, -1), (n + 1, 1))])
    return _drop_blanks(line, [(n + 1, 1) if line[n - 1] == eq else (n - 1, -1)
                               for n, c in enumerate(line) if c == ord('"') and n > 0])


def _named(tokens: list[bytes], name: bytes) -> list[bytes]:
    """The tokens whose lowercase starts with ``name=``, in original case."""
    return [t for t in tokens if t.lower().startswith(name + b"=")]


def _ascii(value: bytes, where: str, what: str) -> str:
    if not value.isascii():
        raise RegistrationError(f"{where}: {what} is not ASCII")
    return value.decode("ascii")


def scan(path: Path, labels: dict) -> dict:
    """``{sha256, bytes, frames, atoms, elements}`` of a GPUMD extended XYZ
    file, after the checks above. ``labels`` maps each declared label
    (energy, forces, virial, stress) to its name in the file."""
    path = Path(path)
    data = path.read_bytes()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RegistrationError(f"{path.name}: not UTF-8 (byte {exc.start})") from None
    lines = data.split(b"\n")
    declared = {k: labels[k].encode("ascii") for k in ("energy", "forces", "virial", "stress")
                if k in labels}
    seen = {"virial": False, "stress": False}
    frames = atoms = 0
    elements: set[str] = set()
    i = 0
    while i < len(lines):
        count = lines[i].split()
        if not count:
            rest = next((n for n in range(i + 1, len(lines)) if lines[n].split()), None)
            if rest is not None:
                raise RegistrationError(
                    f"{path.name}: GPUMD stops reading at the blank line {i + 1}, "
                    f"and line {rest + 1} after it is never read")
            break
        where = f"{path.name}, frame {frames + 1} (line {i + 1})"
        if len(count) != 1 or not _INT.fullmatch(count[0]) or int(count[0]) < 1:
            raise RegistrationError(f"{where}: the count line must be one integer >= 1")
        n = int(count[0])
        if i + 1 + n >= len(lines):
            raise RegistrationError(f"{where}: {n} atoms, but the file has fewer lines")
        if lines[i + 1].startswith(b'"'):
            raise RegistrationError(f"{where}: the comment line begins with a quote")
        tokens = _remove_spaces(lines[i + 1]).split()
        energy = _named(tokens, b"energy")
        if (len(energy) != 1 or energy[0].split(b"=", 1)[0] != declared["energy"]
                or not _REAL.fullmatch(energy[0].split(b"=", 1)[1])):
            raise RegistrationError(f"{where}: needs exactly one energy= token, named "
                                    f"{labels['energy']!r}, with a decimal value")
        if len(_named(tokens, b"lattice")) != 1:
            raise RegistrationError(f"{where}: needs exactly one lattice= token")
        for name in ("virial", "stress"):
            found = _named(tokens, name.encode())
            if len(found) > 1 or (found and name not in declared) or (
                    found and found[0].split(b"=", 1)[0] != declared[name]):
                raise RegistrationError(f"{where}: {name}= must appear at most once, "
                                        f"and only as the record declares it")
            seen[name] = seen[name] or bool(found)
        props = _named(tokens, b"properties")
        if len(props) != 1:
            raise RegistrationError(f"{where}: needs exactly one properties= token")
        fields = props[0].split(b"=", 1)[1].replace(b":", b" ").split()
        if len(fields) % 3 or not all(_INT.fullmatch(w) for w in fields[2::3]):
            raise RegistrationError(f"{where}: properties is not name:type:columns triples")
        columns, offsets, forces = 0, {}, []
        for name, _, width in zip(fields[::3], fields[1::3], fields[2::3], strict=True):
            low = name.lower()
            if low in (b"species", b"pos"):
                offsets[low] = columns
            if low in (b"force", b"forces"):
                forces.append(name)
                offsets[b"force"] = columns
            columns += int(width)
        if b"species" not in offsets or b"pos" not in offsets:
            raise RegistrationError(f"{where}: properties needs species and pos")
        if forces != [declared["forces"]]:
            raise RegistrationError(
                f"{where}: needs exactly one per-atom force property, named "
                f"{labels['forces']!r}, and found {[f.decode('latin-1') for f in forces]}")
        for k in range(n):
            row = lines[i + 2 + k].split()
            if len(row) != columns:
                raise RegistrationError(f"{where}: atom {k + 1} has {len(row)} tokens, "
                                        f"the properties declare {columns}")
            elements.add(_ascii(row[offsets[b"species"]], where, f"atom {k + 1}'s species"))
            for col in (*range(offsets[b"pos"], offsets[b"pos"] + 3),
                        *range(offsets[b"force"], offsets[b"force"] + 3)):
                if not _REAL.fullmatch(row[col]):
                    raise RegistrationError(f"{where}: atom {k + 1}, column {col + 1} is "
                                            f"not an ASCII decimal number")
        frames += 1
        atoms += n
        i += 2 + n
    if not frames:
        raise RegistrationError(f"{path.name}: no frames")
    for name, found in seen.items():
        if name in declared and not found:
            raise RegistrationError(f"{path.name}: the record declares {name}, and no "
                                    f"frame carries it")
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "frames": frames, "atoms": atoms, "elements": sorted(elements)}


def build_record(path: Path, meta: dict) -> dict:
    """The dataset record for the file at ``path`` and the registrant's
    ``meta``, checked by :func:`omai.evidence.check`."""
    labels = {"reader": READER, **{k: v for k, v in meta["labels"].items() if k != "reader"}}
    if not all(isinstance(v, str) and v.isascii() for k, v in labels.items()):
        raise RegistrationError("each label must be an ASCII name")
    found = scan(path, labels)
    for key in ("frames", "atoms", "elements"):
        if key in meta and meta[key] != found[key]:
            raise RegistrationError(f"{Path(path).name}: the metadata states {key} "
                                    f"{meta[key]!r}, the file has {found[key]!r}")
    pointer = {"path": meta.get("path", Path(path).name), "role": "structure_set",
               "sha256": found["sha256"], "bytes": found["bytes"]}
    if meta.get("url"):
        pointer["url"] = meta["url"]
    record = {
        "uid": found["sha256"], "name": meta["name"],
        "format": meta.get("format", "GPUMD extended XYZ"),
        "files": [pointer], "citation": meta["citation"], "doi": meta.get("doi"),
        "elements": found["elements"], "frames": found["frames"], "atoms": found["atoms"],
        "license": meta["license"], "labels": labels,
        "provenance": [*meta["provenance"], {
            "kind": "registration", "ref": "omai/tools/register_dataset.py",
            "detail": f"counts, labels and sha256 checked against the file as "
                      f"{READER} reads it"}],
    }
    check("dataset", record, where=str(path))
    return record


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("xyz", type=Path)
    parser.add_argument("--meta", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    record = build_record(args.xyz, json.loads(args.meta.read_text()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
    print(f"wrote {args.out} (uid {record['uid']})")


if __name__ == "__main__":
    main()
