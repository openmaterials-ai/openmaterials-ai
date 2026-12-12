"""Caption finding and caption-opening checks on extracted page text."""
from __future__ import annotations

import json

import pytest

from omai.paper_parser import figures
from omai.paper_parser.figures import MAX_QUOTE_WORDS, check_figure_quote, find_captions

APS = (
    "The DOS in Fig. 2 shows no imaginary weight.\n"
    "FIG. 2. Phonon density of states of graphene com-\n"
    "puted with the harmonic force constants.\n"
    "TABLE I. Lattice constants of Si and Ge at zero pressure.\n"
    "Body text after the caption continues on this page.\n"
)
NATURE = (
    "Fig. 2 | Discrepancy between the all-electron results of two codes.\n"
    "Fig. 3 | Effect of different choices of smearing on the EOS of erbium.\n"
)


def test_markers_found_and_body_references_skipped():
    pages = [APS, NATURE, "Fig. 4 shows it.\nFigure 4: Cumulative conductivity.\nFIG. S2. Extra.\n"
             "Figure 1.2: A decimal label.\nExtended Data Fig. 5 | Not a main figure."]
    found = [(c.figure, c.pdf_page) for c in find_captions(pages)]
    assert found == [("2", 1), ("2", 2), ("3", 2), ("4", 3), ("S2", 3)]
    assert [c.figure for c in find_captions(["FIG. 02. Leading zero."])] == ["2"]


def test_opening_words_verify_with_their_page():
    check = check_figure_quote(["intro", APS], "02",
                               "Phonon density of states of graphene computed")
    assert check.verified and check.pdf_page == 2  # hyphenation across the break is joined
    assert check.candidates == [{"pdf_page": 2, "opening": find_captions([APS])[0].text[:160]}]


@pytest.mark.parametrize("figure, quote, reason", [
    (2, "of graphene computed with the harmonic", "opens with"),  # mid-caption
    (2, "Lattice constants of Si and Ge", "opens with"),         # a table caption after it
    (2, "Body text after the caption continues", "opens with"),  # body after it
    (2, "The DOS in Fig. 2 shows", "opens with"),                # body before it
    (3, "Effect of different choices of smearing", "no caption of figure 3"),
    (2, "Phonon density of", "it has 3"),
    (2, "( a ) , .", "it has 1"),
    (2, "word " * (MAX_QUOTE_WORDS + 1), "5 to 25 words"),
])
def test_quotes_that_fail(figure, quote, reason):
    check = check_figure_quote([APS], figure, quote)
    assert not check.verified and check.pdf_page is None and reason in check.reason


def test_the_figure_number_must_match():
    assert check_figure_quote([NATURE], 3, "Effect of different choices of smearing").verified
    assert not check_figure_quote([NATURE], 2, "Effect of different choices of smearing").verified


def test_a_wrapped_body_sentence_is_a_candidate_a_person_must_judge():
    # A documented limit: the marker is indistinguishable, so the opening is printed.
    page = "The dispersion is plotted in\nFig. 2. The gap closes at the zone boundary.\n"
    check = check_figure_quote([page], 2, "The gap closes at the zone boundary")
    assert check.verified and check.candidates[0]["opening"].startswith("The gap closes")


def test_a_bad_label_raises():
    with pytest.raises(ValueError, match="not N or SN"):
        check_figure_quote([APS], "2a", "Phonon density of states of graphene")


def test_cli_exit_codes(monkeypatch, capsys):
    monkeypatch.setattr("omai.paper_parser.ingest.read_pdf",
                        lambda path: type("I", (), {"pages": ("x", APS)})())
    assert figures.main(["p.pdf", "--figure", "2", "--quote",
                         "Phonon density of states of graphene"]) == 0
    assert json.loads(capsys.readouterr().out)["pdf_page"] == 2
    assert figures.main(["p.pdf", "--figure", "2", "--quote", "Lattice constants of Si and"]) == 1
    capsys.readouterr()
    monkeypatch.setattr("omai.paper_parser.ingest.read_pdf",
                        lambda path: (_ for _ in ()).throw(
                            FileNotFoundError("PDF not found: p.pdf")))
    assert figures.main(["p.pdf", "--figure", "2", "--quote", "a b c d e"]) == 2
    assert capsys.readouterr().err.startswith("error: PDF not found")

    class PdfStreamError(Exception):  # pypdf's read errors are not OSError
        pass

    monkeypatch.setattr("omai.paper_parser.ingest.read_pdf",
                        lambda path: (_ for _ in ()).throw(PdfStreamError("Stream has ended")))
    assert figures.main(["p.pdf", "--figure", "2", "--quote", "a b c d e"]) == 2
