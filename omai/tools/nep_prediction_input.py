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

Refused: a dipole or polarizability nep.txt, a charge mode outside 1 to 3,
and a plain ZBL header whose inner cutoff is not half its outer one in float32.
nep.in cannot state the inner cutoff: parse_zbl sets it to rout/2
(parameters.cu:778), while MD reads the printed value, and the two differ when
%g rounds rout/2 apart from half the printed rout.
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


def translate(nep_txt: str) -> tuple[str, str | None]:
    """``(nep_in, zbl_in)`` for the text of a nep.txt. ``zbl_in`` is None
    unless the model uses flexible ZBL."""
    lines = [line.split() for line in nep_txt.split("\n")]
    head = lines[0]
    match = _FIRST.fullmatch(head[0]) if head else None
    if match is None:
        raise NepInputError(f"first token {head[:1]} is not a nep3 or nep4 potential "
                            f"(dipole and polarizability models are refused)")
    version, zbl, temperature, charge = match.groups()
    if charge is not None and (version != "4" or not 1 <= int(charge) <= 3):
        raise NepInputError(f"{head[0]}: charge_mode must be 1 to 3 on a nep4 model")
    n = int(head[1])
    elements = head[2:]
    if len(elements) != n:
        raise NepInputError(f"the header names {len(elements)} elements, not {n}")
    out = [f"version {version}", f"model_type {3 if temperature else 0}"]
    if charge is not None:
        out.append(f"charge_mode {charge}")
    out.append(f"type {n} {' '.join(elements)}")
    row, zbl_in = 1, None
    if zbl:
        words = lines[row]
        row += 1
        if words[0] != "zbl" or len(words) not in (3, 4):
            raise NepInputError("a _zbl model needs a zbl line after the first line")
        if words[1:] == ["0", "0"]:
            k = 10 * n * (n + 1) // 2
            tail = [w for w in lines if w][-k:]
            if len(tail) != k or any(len(w) != 1 for w in tail):
                raise NepInputError(f"flexible ZBL needs {k} values at the end of nep.txt")
            out.append("zbl 2")
            zbl_in = "".join(w[0] + "\n" for w in tail)
        elif len(words) == 4:
            out += [f"zbl {words[2]}", f"use_typewise_cutoff_zbl {words[3]}"]
        else:
            if _f32(words[1]) * 2 != _f32(words[2]):
                raise NepInputError(
                    f"zbl {words[1]} {words[2]}: nep.in cannot state an inner cutoff "
                    f"that is not half the outer one in float32")
            out.append(f"zbl {words[2]}")
    expected = ("cutoff", "n_max", "basis_size", "l_max", "ANN")
    found = [w[0] if w else "" for w in lines[row:row + 5]]
    if found != list(expected):
        raise NepInputError(f"header lines {found}, expected {list(expected)}")
    cutoff, n_max, basis, l_max, ann = lines[row:row + 5]
    if len(cutoff) - 3 not in (2, 2 * n):
        raise NepInputError("the cutoff line needs 2 or 2n cutoffs and 2 neighbour counts")
    if len(ann) != 3 or ann[2] != "0":
        raise NepInputError("the ANN line must be ANN m 0")
    out += [" ".join(cutoff[:-2]), " ".join(n_max), " ".join(basis), " ".join(l_max),
            f"neuron {ann[1]}", "prediction 1"]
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
