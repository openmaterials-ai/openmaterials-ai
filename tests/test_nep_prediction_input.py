"""The nep.in and zbl.in written from a nep.txt for GPUMD v4.7's prediction
route (omai/tools/nep_prediction_input.py): one case per header form that
fitness.cu:315-405 writes, and the refusals."""
from __future__ import annotations

import pytest

from omai.tools.nep_prediction_input import NepInputError, main, translate

_HEADER = """cutoff 6 4 {cutoff_extra}47 21
n_max 2 1
basis_size 3 2
l_max {l_max}
ANN 5 0
"""


def _nep(first, zbl=None, cutoff_extra="", values=0, l_max="4 2 1"):
    """A nep.txt with this header and ``values`` value lines after it."""
    zbl_line = f"{zbl}\n" if zbl else ""
    body = "".join(f"  {k * 1e-3:.7e}\n" for k in range(values))
    return (f"{first}\n{zbl_line}"
            + _HEADER.format(cutoff_extra=cutoff_extra, l_max=l_max) + body)


_REST = "n_max 2 1\nbasis_size 3 2\nl_max 4 2 1\nneuron 5\nprediction 1\n"

# The value counts for the header above, worked by hand from
# parameters.cu:201-235 with n_max 2 1, basis_size 3 2, l_max 4 2 1, ANN 5 0.
# dim = 3 + 2*4 + 2 (L4 = 2) + 2 (L5 = 1) = 15, 16 with temperature.
# Descriptor weights per type pair: 3*4 + 2*3 = 18.
# nep3, n = 1: (15+2)*5 + 1 + 18 + 15 = 119.
# nep4, n = 2: (15+2)*5*2 + 1 + 4*18 + 15 = 258. Charge adds 5*2 + 1: 269.
# Temperature, n = 1: (16+2)*5 + 1 + 18 + 16 = 125 for nep3 and nep4.
# Flexible ZBL, n = 2, adds 10*2*3/2 = 30: 288.


@pytest.mark.parametrize("first, zbl, extra, values, want", [
    ("nep3 1 Si", None, "", 119, "version 3\nmodel_type 0\ntype 1 Si\ncutoff 6 4\n"),
    ("nep4 2 Ga P", None, "", 258, "version 4\nmodel_type 0\ntype 2 Ga P\ncutoff 6 4\n"),
    ("nep4 2 Ga P", None, "5 3.5 ", 258,
     "version 4\nmodel_type 0\ntype 2 Ga P\ncutoff 6 4 5 3.5\n"),
    ("nep4_zbl 2 Ga P", "zbl 1 2", "", 258,
     "version 4\nmodel_type 0\ntype 2 Ga P\nzbl 2\ncutoff 6 4\n"),
    ("nep4_zbl 2 Ga P", "zbl 1.05 2.1 0.6", "", 258,
     "version 4\nmodel_type 0\ntype 2 Ga P\nzbl 2.1\nuse_typewise_cutoff_zbl 0.6\n"
     "cutoff 6 4\n"),
    ("nep4_temperature 1 Si", None, "", 125,
     "version 4\nmodel_type 3\ntype 1 Si\ncutoff 6 4\n"),
    ("nep3_zbl_temperature 1 Si", "zbl 0.75 1.5", "", 125,
     "version 3\nmodel_type 3\ntype 1 Si\nzbl 1.5\ncutoff 6 4\n"),
    ("nep4_charge2 2 Na Cl", None, "", 269,
     "version 4\nmodel_type 0\ncharge_mode 2\ntype 2 Na Cl\ncutoff 6 4\n"),
    ("nep4_zbl_charge1 2 Na Cl", "zbl 1 2", "", 269,
     "version 4\nmodel_type 0\ncharge_mode 1\ntype 2 Na Cl\nzbl 2\ncutoff 6 4\n"),
], ids=["nep3", "nep4", "per-type cutoffs", "zbl", "typewise zbl", "temperature",
        "nep3 zbl temperature", "charge", "zbl charge"])
def test_each_header_form_translates_in_order(first, zbl, extra, values, want):
    nep_in, zbl_in = translate(_nep(first, zbl, extra, values))
    assert nep_in == want + _REST
    assert zbl_in is None
    # One value line too many or too few is refused.
    for wrong in (values - 1, values + 1):
        with pytest.raises(NepInputError, match=f"holds {wrong} values.*needs {values}"):
            translate(_nep(first, zbl, extra, wrong))
    # type precedes cutoff, as parse_cutoff requires (parameters.cu:806-808).
    keys = [line.split()[0] for line in nep_in.splitlines()]
    assert keys.index("type") < keys.index("cutoff")


def test_a_two_type_cutoff_drops_the_neighbour_counts():
    # The header line "cutoff 6 4 47 21" read whole would be 4 values, which
    # parse_cutoff takes as per-type cutoffs of a two-type model.
    nep_in, _ = translate(_nep("nep4 2 Ga P", values=258))
    assert "cutoff 6 4\n" in nep_in and "47" not in nep_in


def test_flexible_zbl_writes_the_tail_as_zbl_in():
    # The tail is the last 30 of 288 value lines, after 258 weights and
    # q-scalers, at the computed offset.
    text = _nep("nep4_zbl 2 Ga P", "zbl 0 0", values=288)
    nep_in, zbl_in = translate(text)
    assert "zbl 2\n" in nep_in and "use_typewise" not in nep_in
    assert zbl_in.split() == [f"{k * 1e-3:.7e}" for k in range(258, 288)]
    for wrong in (287, 289, 258):
        with pytest.raises(NepInputError, match="needs 288"):
            translate(_nep("nep4_zbl 2 Ga P", "zbl 0 0", values=wrong))


@pytest.mark.parametrize("l_max, values", [("4 0 0", 95), ("4 2 0", 107), ("2 0 0", 71)])
def test_the_four_and_five_body_terms_enter_dim(l_max, values):
    # n_max 2 1, ANN 5 0, nep4, n = 1. dim = 3 + 2 L, plus 2 for L4 = 2:
    # 11, 13 and 7. Weights (dim+2)*5 + 1 + 18, then dim q-scalers.
    assert translate(_nep("nep4 1 Si", values=values, l_max=l_max))[0].endswith(
        "prediction 1\n")


@pytest.mark.parametrize("text, match", [
    (_nep("nep4_dipole 1 Si", values=119), "not a nep3 or nep4 potential"),
    (_nep("nep4_polarizability 1 Si", values=119), "not a nep3 or nep4 potential"),
    (_nep("nep4_charge4 2 Na Cl", values=269), "1 to 3"),
    (_nep("nep3_charge1 2 Na Cl", values=269), "1 to 3"),
    (_nep("nep4 2 Ga", values=258), "names 1 elements"),
    (_nep("nep4", values=119), "number of types"),
    (_nep("nep4 x Si", values=119), "number of types"),
    (_nep("nep4_zbl 1 Si", values=119), "zbl line"),
    (_nep("nep4_zbl 1 Si", "zbl", values=119), "zbl line"),
    (_nep("nep4_zbl 1 Si", "zbl a b", values=119), "must be numbers"),
    (_nep("nep4_zbl 1 Si", values=119).replace("Si\n", "Si\n\n", 1), "blank"),
    (_nep("nep4 2 Ga P", None, "5 ", values=258), "2 or 2n cutoffs"),
    (_nep("nep4 1 Si", values=119).replace("ANN 5 0", "ANN 5 1"), "ANN m 0"),
    (_nep("nep4 1 Si", values=119).replace("n_max 2 1", "n_max 2"), "n_max"),
    (_nep("nep4 1 Si", values=119).replace("l_max 4 2 1", "l_max 4 2 x"), "integers"),
    (_nep("nep4 1 Si"), "no weights"),
    (_nep("nep4 1 Si", values=119).replace("ANN 5 0\n", "ANN 5 0\n\n"), "blank"),
    (_nep("nep4 1 Si", values=119) + "1 2\n", "one value"),
    ("nep4 1 Si\n", "cutoff, n_max"),
    ("", "blank"),
], ids=["dipole", "polarizability", "charge 4", "nep3 charge", "element count",
        "no type count", "type count not a number", "missing zbl line", "bare zbl",
        "zbl not numbers", "empty zbl line", "odd cutoffs", "ANN", "short n_max",
        "l_max not integers", "no weights", "blank line", "two values on a line",
        "header only first line", "empty file"])
def test_a_header_outside_the_translation_is_refused(text, match):
    with pytest.raises(NepInputError, match=match):
        translate(text)


def test_a_non_ascii_type_count_is_refused():
    # str.isdigit accepts superscript digits, which int() refuses.
    with pytest.raises(NepInputError, match="number of types"):
        translate("nep4 \u00b2 Si\n")


@pytest.mark.parametrize("zbl, ok", [
    ("zbl 1 2", True), ("zbl 1.25 2.5", True), ("zbl 0.5 1", True),
    # %g of rout/2 is not half the printed rout: parse_zbl would use
    # 1.055555 where MD reads 1.05556 (force/nep.cu:170-171).
    ("zbl 1.05556 2.11111", False),
    ("zbl 0.9 2", False),
])
def test_a_zbl_inner_cutoff_must_be_half_the_outer(zbl, ok):
    text = _nep("nep4_zbl 1 Si", zbl, values=119)
    if ok:
        assert translate(text)[0].count("zbl ") == 1
    else:
        with pytest.raises(NepInputError, match="inner cutoff"):
            translate(text)


def test_the_script_writes_the_run_inputs(tmp_path):
    (tmp_path / "nep.txt").write_text(_nep("nep4_zbl 1 Si", "zbl 0 0", values=129))
    main([str(tmp_path / "nep.txt"), "--out", str(tmp_path / "run")])
    assert (tmp_path / "run" / "nep.in").read_text().endswith("prediction 1\n")
    assert len((tmp_path / "run" / "zbl.in").read_text().split()) == 10
    (tmp_path / "plain.txt").write_text(_nep("nep4 1 Si", values=119))
    main([str(tmp_path / "plain.txt"), "--out", str(tmp_path / "plain")])
    assert not (tmp_path / "plain" / "zbl.in").exists()
