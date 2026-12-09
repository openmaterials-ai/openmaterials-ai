"""Caption finding and caption-quote checks on extracted page text."""
from __future__ import annotations

import pytest

from omai.paper_parser.figures import (
    CAPTION_WINDOW, MAX_QUOTE_WORDS, check_figure_quote, find_captions,
)

APS = (
    "The DOS in Fig. 2 shows no imaginary weight.\n"
    "FIG. 2. Phonon density of states of graphene com-\n"
    "puted with the harmonic force constants.\n"
)
NATURE = (
    "Fig. 2 | Discrepancy between the all-electron results.\n"
    "body text continues here.\n"
    "Fig. 3 | Effect of different choices of smearing on the EOS of erbium.\n"
)


def test_markers_of_three_journals_and_no_body_reference():
    pages = [APS, NATURE, "Fig. 4 shows it.\nFigure 4: Cumulative conductivity.\nFig. 5. Sketch."]
    found = [(c.figure, c.page) for c in find_captions(pages)]
    assert found == [("2", 1), ("2", 2), ("3", 2), ("4", 3), ("5", 3)]


def test_a_caption_ends_at_the_next_caption():
    two, three = [c for c in find_captions([NATURE])]
    assert "erbium" not in two.text and three.text.startswith("Fig. 3 |")


def test_quote_in_caption_verifies_with_its_page():
    check = check_figure_quote(["intro", APS], 2, "Phonon density of states of graphene computed")
    assert check.verified and check.page == 2  # hyphenation across the line break is joined


@pytest.mark.parametrize("figure, quote, reason", [
    (2, "The DOS in Fig. 2 shows no imaginary weight", "not in the caption"),  # body, not caption
    (3, "Effect of different choices of smearing", "no caption of figure 3"),
    (2, "", "empty quote"),
    (2, "word " * (MAX_QUOTE_WORDS + 1), "more than"),
])
def test_quotes_that_fail(figure, quote, reason):
    check = check_figure_quote([APS], figure, quote)
    assert not check.verified and check.page is None and reason in check.reason


def test_the_figure_number_must_match():
    assert check_figure_quote([NATURE], 3, "Effect of different choices of smearing").verified
    assert not check_figure_quote([NATURE], 2, "Effect of different choices of smearing").verified


def test_body_text_past_the_window_does_not_verify():
    page = "Fig. 1. A short caption.\n" + "x " * CAPTION_WINDOW + "\nfar body sentence here."
    assert check_figure_quote([page], 1, "A short caption").verified
    assert not check_figure_quote([page], 1, "far body sentence here").verified
