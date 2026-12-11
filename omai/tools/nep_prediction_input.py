"""Write the nep.in, and for flexible ZBL the zbl.in, that make GPUMD v4.7's
``nep`` evaluate a trained nep.txt as the model it states (``prediction 1``).

The prediction branch skips the nep.txt header and takes the type order, the
cutoffs and the descriptor sizes from nep.in (src/main_nep/snes.cu:376-406),
so these two files are the only ones the GPUMD fit-error and Forces specs
(omai/dft_ground_state/representation/gpumd.py) admit. The header is read line
by line as fitness.cu:315-405 writes it, and the nep.in lines are written in
this order, since parse_cutoff refuses a cutoff before the type line
(parameters.cu:806-808):

- ``version 3`` or ``version 4`` from the first token, ``nep3*`` or ``nep4*``.
- ``model_type 3`` for a ``_temperature`` model, ``model_type 0`` otherwise.
- ``charge_mode k`` for ``nep4_charge<k>`` or ``nep4_zbl_charge<k>``, k from 1
  to 3, the values parse_charge_mode admits (parameters.cu:1293).
- ``type n el_1 ... el_n`` with the elements in header order.
- From the zbl line: ``zbl rin rout`` gives ``zbl rout``, ``zbl rin rout f``
  gives ``zbl rout`` and ``use_typewise_cutoff_zbl f``, and ``zbl 0 0``
  (flexible) gives ``zbl 2`` and a zbl.in holding the 10 n(n+1)/2 values at
  the end of nep.txt (fitness.cu:402-405), one per line, in file order.
- ``cutoff`` with the header's values but the two trailing neighbour counts.
- ``n_max``, ``basis_size`` and ``l_max`` copied, ``neuron m`` from ``ANN m 0``.
- ``prediction 1``.

After the header nep.txt holds one value per line: the weights
(fitness.cu:394-396), then ``dim`` q-scalers (fitness.cu:399-401, sized at
parameters.cu:255), then for flexible ZBL the tail. The prediction branch
reads exactly the counts calculate_parameters derives from nep.in
(parameters.cu:201-234, snes.cu:400-407), so the file must hold exactly that
many lines. With n types, the header's n_max nr na, basis_size br ba,
l_max L L4 L5 and ANN m 0:

- ``dim = (nr + 1) + (na + 1) L``, plus ``na + 1`` when L4 is 2, plus
  ``na + 1`` when L5 is 1, plus 1 for a temperature model
  (parameters.cu:201-212). L is the header's first l_max value, written from
  L_max (fitness.cu:391) and read back as L_max (parameters.cu:937).
- ANN weights: ``(dim + 2) m + 1`` for nep3, ``(dim + 2) m n + 1`` for nep4,
  plus ``m n + 1`` for a charge model (parameters.cu:214-228). The
  charge_mode >= 4 term (parameters.cu:223) is unreachable, since k is at
  most 3.
- Descriptor weights, the same for nep3 and nep4:
  ``n^2 ((nr + 1)(br + 1) + (na + 1)(ba + 1))`` (parameters.cu:230-232).
- The flexible-ZBL tail: ``10 n(n + 1) / 2`` values (fitness.cu:402-405).

Refused: a dipole or polarizability nep.txt, a charge mode outside 1 to 3, a
malformed header line, a blank line before the end of the file, a value line
with more than one token, a file with no weights or with a line count other
than the computed one, and a plain ZBL header whose inner cutoff is not half
its outer one in float32. nep.in cannot state the inner cutoff: parse_zbl sets
it to rout/2 (parameters.cu:778), while MD reads the printed value, and the
two differ when %g rounds rout/2 apart from half the printed rout.
"""
from __future__ import annotations

import argparse
import re
import struct
from pathlib import Path

_FIRST = re.compile(r"nep([34])(_zbl)?(?:_(temperature)|_charge([0-9]+))?")


class NepInputError(ValueError):
    """The nep.txt is not a potential this translation reproduces."""


def _f32(text: str) -> float:
    return struct.unpack("f", struct.pack("f", float(text)))[0]


def _ints(words: list[str], keyword: str, count: int) -> list[int]:
    if len(words) != count + 1 or words[0] != keyword:
        raise NepInputError(f"expected the header line {keyword!r} with {count} "
                            f"values, found {' '.join(words)!r}")
    try:
        return [int(w) for w in words[1:]]
    except ValueError:
        raise NepInputError(f"{keyword}: values must be integers") from None


def value_count(n: int, version: int, temperature: bool, charge: bool, flexible: bool,
                n_max: list[int], basis: list[int], l_max: list[int], neurons: int) -> int:
    """The number of value lines after the header (see the module docstring)."""
    nr, na = n_max
    br, ba = basis
    big_l, l4, l5 = l_max
    dim = (nr + 1) + (na + 1) * big_l
    dim += (na + 1) * (l4 == 2) + (na + 1) * (l5 == 1) + int(temperature)
    ann = (dim + 2) * neurons * (n if version == 4 else 1) + 1
    if charge:
        ann += neurons * n + 1
    descriptor = n * n * ((nr + 1) * (br + 1) + (na + 1) * (ba + 1))
    return ann + descriptor + dim + (10 * n * (n + 1) // 2 if flexible else 0)


def translate(nep_txt: str) -> tuple[str, str | None]:
    """``(nep_in, zbl_in)`` for the text of a nep.txt. ``zbl_in`` is None
    unless the model uses flexible ZBL."""
    lines = [line.split() for line in nep_txt.rstrip().split("\n")]
    blank = next((k for k, words in enumerate(lines) if not words), None)
    if blank is not None:
        raise NepInputError(f"line {blank + 1} is blank, and GPUMD reads no blank line")
    head = lines[0]
    match = _FIRST.fullmatch(head[0])
    if match is None:
        raise NepInputError(f"first token {head[0]!r} is not a nep3 or nep4 potential "
                            f"(dipole and polarizability models are refused)")
    version, zbl, temperature, charge = match.groups()
    if charge is not None and (version != "4" or not 1 <= int(charge) <= 3):
        raise NepInputError(f"{head[0]}: charge_mode must be 1 to 3 on a nep4 model")
    if len(head) < 2 or not (head[1].isascii() and head[1].isdigit()) or int(head[1]) < 1:
        raise NepInputError("the first line needs the number of types after the model")
    n = int(head[1])
    elements = head[2:]
    if len(elements) != n:
        raise NepInputError(f"the header names {len(elements)} elements, not {n}")
    out = [f"version {version}", f"model_type {3 if temperature else 0}"]
    if charge is not None:
        out.append(f"charge_mode {charge}")
    out.append(f"type {n} {' '.join(elements)}")
    row, flexible = 1, False
    if zbl:
        words = lines[row] if row < len(lines) else []
        row += 1
        if words[:1] != ["zbl"] or len(words) not in (3, 4):
            raise NepInputError("a _zbl model needs a zbl line after the first line")
        try:
            values = [float(w) for w in words[1:]]
        except ValueError:
            raise NepInputError("zbl: values must be numbers") from None
        if words[1:] == ["0", "0"]:
            flexible = True
            out.append("zbl 2")
        elif len(words) == 4:
            out += [f"zbl {words[2]}", f"use_typewise_cutoff_zbl {words[3]}"]
        else:
            if _f32(words[1]) * 2 != _f32(words[2]) or not values[1] > 0:
                raise NepInputError(
                    f"zbl {words[1]} {words[2]}: nep.in cannot state an inner cutoff "
                    f"that is not half the outer one in float32")
            out.append(f"zbl {words[2]}")
    header = lines[row:row + 5]
    if len(header) < 5 or [w[0] for w in header] != ["cutoff", "n_max", "basis_size",
                                                      "l_max", "ANN"]:
        raise NepInputError("expected the header lines cutoff, n_max, basis_size, "
                            "l_max and ANN")
    cutoff, *rest = header
    if len(cutoff) - 3 not in (2, 2 * n):
        raise NepInputError("the cutoff line needs 2 or 2n cutoffs and 2 neighbour counts")
    n_max = _ints(rest[0], "n_max", 2)
    basis = _ints(rest[1], "basis_size", 2)
    l_max = _ints(rest[2], "l_max", 3)
    neurons, zero = _ints(rest[3], "ANN", 2)
    if zero != 0 or neurons < 1:
        raise NepInputError("the ANN line must be ANN m 0 with m >= 1")
    body = lines[row + 5:]
    if not body:
        raise NepInputError("nep.txt holds a header and no weights")
    if any(len(words) != 1 for words in body):
        raise NepInputError("each line after the header must hold one value")
    want = value_count(n, int(version), bool(temperature), charge is not None, flexible,
                       n_max, basis, l_max, neurons)
    if len(body) != want:
        raise NepInputError(f"nep.txt holds {len(body)} values after the header, and "
                            f"this header needs {want}")
    out += [" ".join(cutoff[:-2]), *(" ".join(w) for w in rest[:3]), f"neuron {neurons}",
            "prediction 1"]
    zbl_in = None
    if flexible:
        k = 10 * n * (n + 1) // 2
        zbl_in = "".join(w[0] + "\n" for w in body[want - k:])
    return "".join(line + "\n" for line in out), zbl_in


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("nep_txt", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="the run directory")
    args = parser.parse_args(argv)
    nep_in, zbl_in = translate(args.nep_txt.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "nep.in").write_text(nep_in)
    if zbl_in is not None:
        (args.out / "zbl.in").write_text(zbl_in)
    print(f"wrote {args.out / 'nep.in'}" + (" and zbl.in" if zbl_in else ""))


if __name__ == "__main__":
    main()
