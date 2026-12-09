"""Figure captions in a paper's text, and quote checks against them.

A plot reference names a figure, its page and a short quote of its caption.
The quote must appear in that figure's caption in the PDF's extracted text,
with the same normalization as every other parser quote. Axis labels are not
checked: a PDF text layer holds them for some figures and not others.

CLI: ``python -m omai.paper_parser.figures <pdf> --figure 3 --quote "..."``.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from typing import Sequence

from .validate import quote_verified

MAX_QUOTE_WORDS = 25  # a caption is copyrighted text; the commons keeps a short quote
# Extracted text does not mark where a caption ends, so a quote must fall within
# this many characters after the marker. Quote the caption's opening words.
CAPTION_WINDOW = 1500

# A caption opens a line with its marker and a number followed by punctuation:
# "FIG. 2." (APS), "Fig. 2 |" (Nature), "Figure 2:" or "Fig. 3." (Elsevier).
# A body reference ("Fig. 2 shows") has no punctuation after the number.
_CAPTION = re.compile(r"(?m)^[ \t]*(?:FIG\.|Fig\.|FIGURE|Figure)[ \t]*(\d+)[ \t]*[.:|]")


@dataclass(frozen=True)
class Caption:
    figure: str
    page: int  # 1-indexed
    text: str  # from the marker, at most CAPTION_WINDOW characters, to the next caption


@dataclass(frozen=True)
class FigureCheck:
    verified: bool
    figure: str
    page: int | None
    reason: str


def find_captions(pages: Sequence[str]) -> list[Caption]:
    """Every caption in reading order. A caption does not run across a page break."""
    out = []
    for number, text in enumerate(pages, start=1):
        starts = list(_CAPTION.finditer(text))
        for i, match in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            end = min(end, match.start() + CAPTION_WINDOW)
            out.append(Caption(match.group(1), number, text[match.start():end].strip()))
    return out


def check_figure_quote(pages: Sequence[str], figure: str | int, quote: str) -> FigureCheck:
    """Verified when the quote is in a caption of that figure; the page is that caption's."""
    figure = str(figure)
    words = len(quote.split())
    if not words:
        return FigureCheck(False, figure, None, "empty quote")
    if words > MAX_QUOTE_WORDS:
        return FigureCheck(False, figure, None,
                           f"quote has {words} words, more than {MAX_QUOTE_WORDS}")
    captions = [c for c in find_captions(pages) if c.figure == figure]
    if not captions:
        return FigureCheck(False, figure, None, f"no caption of figure {figure} in the text")
    for caption in captions:
        if quote_verified(quote, caption.text):
            return FigureCheck(True, figure, caption.page, "quote is in the caption")
    pages_seen = ", ".join(str(c.page) for c in captions)
    return FigureCheck(False, figure, None, f"quote is not in the caption of figure {figure} "
                                            f"(page {pages_seen})")


def main(argv: list[str] | None = None) -> int:
    from .ingest import read_pdf

    parser = argparse.ArgumentParser(prog="python -m omai.paper_parser.figures",
                                     description=__doc__.splitlines()[0])
    parser.add_argument("pdf")
    parser.add_argument("--figure", required=True)
    parser.add_argument("--quote", required=True)
    args = parser.parse_args(argv)
    check = check_figure_quote(read_pdf(args.pdf).pages, args.figure, args.quote)
    print(json.dumps(asdict(check)))
    return 0 if check.verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
