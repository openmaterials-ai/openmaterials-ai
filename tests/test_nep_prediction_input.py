"""The nep.in and zbl.in written from a nep.txt for GPUMD v4.7's prediction
route (omai/tools/nep_prediction_input.py): one case per header form that
fitness.cu:315-405 writes, and the refusals."""
from __future__ import annotations

import pytest

from omai.tools.nep_prediction_input import NepInputError, main, translate

_BODY = """cutoff 6 4 {cutoff_extra}47 21
n_max 4 4
basis_size 8 8
l_max 4 2 0
ANN 30 0
  1.2345670e-01
 -2.0000000e+00
"""


def _nep(first, zbl=None, cutoff_extra="", tail=""):
    zbl_line = f"{zbl}\n" if zbl else ""
    return f"{first}\n{zbl_line}" + _BODY.format(cutoff_extra=cutoff_extra) + tail


_REST = "n_max 4 4\nbasis_size 8 8\nl_max 4 2 0\nneuron 30\nprediction 1\n"


@pytest.mark.parametrize("first, zbl, extra, want", [
    ("nep3 1 Si", None, "", "version 3\nmodel_type 0\ntype 1 Si\ncutoff 6 4\n"),
    ("nep4 2 Ga P", None, "", "version 4\nmodel_type 0\ntype 2 Ga P\ncutoff 6 4\n"),
    ("nep4 2 Ga P", None, "5 3.5 ",
     "version 4\nmodel_type 0\ntype 2 Ga P\ncutoff 6 4 5 3.5\n"),
    ("nep4_zbl 2 Ga P", "zbl 1 2", "",
     "version 4\nmodel_type 0\ntype 2 Ga P\nzbl 2\ncutoff 6 4\n"),
    ("nep4_zbl 2 Ga P", "zbl 1.05 2.1 0.6", "",
     "version 4\nmodel_type 0\ntype 2 Ga P\nzbl 2.1\nuse_typewise_cutoff_zbl 0.6\n"
     "cutoff 6 4\n"),
    ("nep4_temperature 1 Si", None, "", "version 4\nmodel_type 3\ntype 1 Si\ncutoff 6 4\n"),
    ("nep3_zbl_temperature 1 Si", "zbl 0.75 1.5", "",
     "version 3\nmodel_type 3\ntype 1 Si\nzbl 1.5\ncutoff 6 4\n"),
    ("nep4_charge2 2 Na Cl", None, "",
     "version 4\nmodel_type 0\ncharge_mode 2\ntype 2 Na Cl\ncutoff 6 4\n"),
    ("nep4_zbl_charge1 2 Na Cl", "zbl 1 2", "",
     "version 4\nmodel_type 0\ncharge_mode 1\ntype 2 Na Cl\nzbl 2\ncutoff 6 4\n"),
], ids=["nep3", "nep4", "per-type cutoffs", "zbl", "typewise zbl", "temperature",
        "nep3 zbl temperature", "charge", "zbl charge"])
def test_each_header_form_translates_in_order(first, zbl, extra, want):
    nep_in, zbl_in = translate(_nep(first, zbl, extra))
    assert nep_in == want + _REST
    assert zbl_in is None
    # type precedes cutoff, as parse_cutoff requires (parameters.cu:806-808).
    keys = [line.split()[0] for line in nep_in.splitlines()]
    assert keys.index("type") < keys.index("cutoff")


def test_a_two_type_cutoff_drops_the_neighbour_counts():
    # The header line "cutoff 6 4 47 21" read whole would be 4 values, which
    # parse_cutoff takes as per-type cutoffs of a two-type model.
    nep_in, _ = translate(_nep("nep4 2 Ga P"))
    assert "cutoff 6 4\n" in nep_in and "47" not in nep_in


def test_flexible_zbl_writes_the_tail_as_zbl_in():
    tail = "".join(f"  {k + 1:.7e}\n" for k in range(30))
    nep_in, zbl_in = translate(_nep("nep4_zbl 2 Ga P", "zbl 0 0", tail=tail))
    assert "zbl 2\n" in nep_in and "use_typewise" not in nep_in
    assert zbl_in.split() == [f"{k + 1:.7e}" for k in range(30)]


@pytest.mark.parametrize("text, match", [
    (_nep("nep4_dipole 1 Si"), "not a nep3 or nep4 potential"),
    (_nep("nep4_polarizability 1 Si"), "not a nep3 or nep4 potential"),
    (_nep("nep4_charge4 2 Na Cl"), "1 to 3"),
    (_nep("nep3_charge1 2 Na Cl"), "1 to 3"),
    (_nep("nep4 2 Ga"), "names 1 elements"),
    (_nep("nep4_zbl 1 Si"), "zbl line"),
    (_nep("nep4_zbl 1 Si", "zbl 0 0"), "flexible ZBL needs 10"),
    (_nep("nep4 2 Ga P", None, "5 "), "2 or 2n cutoffs"),
    (_nep("nep4 1 Si").replace("ANN 30 0", "ANN 30 1"), "ANN m 0"),
], ids=["dipole", "polarizability", "charge 4", "nep3 charge", "element count",
        "missing zbl line", "short flexible tail", "odd cutoffs", "ANN"])
def test_a_header_outside_the_translation_is_refused(text, match):
    with pytest.raises(NepInputError, match=match):
        translate(text)


@pytest.mark.parametrize("zbl, ok", [
    ("zbl 1 2", True), ("zbl 1.25 2.5", True), ("zbl 0.5 1", True),
    # %g of rout/2 is not half the printed rout: parse_zbl would use
    # 1.055555 where MD reads 1.05556 (force/nep.cu:170-171).
    ("zbl 1.05556 2.11111", False),
    ("zbl 0.9 2", False),
])
def test_a_zbl_inner_cutoff_must_be_half_the_outer(zbl, ok):
    text = _nep("nep4_zbl 1 Si", zbl)
    if ok:
        assert translate(text)[0].count("zbl ") == 1
    else:
        with pytest.raises(NepInputError, match="inner cutoff"):
            translate(text)


def test_the_script_writes_the_run_inputs(tmp_path):
    tail = "".join("  1.0000000e+00\n" for _ in range(10))
    (tmp_path / "nep.txt").write_text(_nep("nep4_zbl 1 Si", "zbl 0 0", tail=tail))
    main([str(tmp_path / "nep.txt"), "--out", str(tmp_path / "run")])
    assert (tmp_path / "run" / "nep.in").read_text().endswith("prediction 1\n")
    assert len((tmp_path / "run" / "zbl.in").read_text().split()) == 10
    (tmp_path / "plain.txt").write_text(_nep("nep4 1 Si"))
    main([str(tmp_path / "plain.txt"), "--out", str(tmp_path / "plain")])
    assert not (tmp_path / "plain" / "zbl.in").exists()
