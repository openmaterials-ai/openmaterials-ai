"""Figure captions in a paper's text, and checks of a caption's opening words.

A plot reference names a figure and quotes the opening words of its caption.
The quote must follow that figure's caption marker in the PDF's extracted text,
with the parser's quote normalization. Axis labels are not read.

Limits. A body sentence that ends in "Fig. 2." and wraps to the start of a
line reads as a caption, so every candidate is printed for a person to judge.
Captions with no punctuation after the number ("Fig. 2 Title") and Extended
Data figures are not found.

CLI: ``python -m omai.paper_parser.figures <pdf> --figure 3 --quote "..."``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Sequence

from .validate import normalize_quote

MIN_QUOTE_WORDS = 5
MAX_QUOTE_WORDS = 25  # captions are copyrighted, so the commons keeps a short quote

# A marker opens a line: "FIG. 2." (APS), "Fig. 2 |" (Nature), "Figure 2:", "FIG. S2."
# The separator must not start a decimal label such as "Figure 1.2:".
_CAPTION = re.compile(
    r"(?m)^[ \t ]*(?:FIG\.?|Fig\.?|FIGURE|Figure)[ \t ]*(S?)0*(\d+)[ \t ]*"
    r"[.:|│｜](?!\d)")
_LABEL = re.compile(r"^(S?)0*(\d+)$")


def quote_words(quote: str) -> int:
    """Word tokens in a quote; punctuation does not count."""
    return len(re.findall(r"\w+", quote))


@dataclass(frozen=True)
class Caption:
    figure: str
    pdf_page: int  # 1-indexed page of the PDF file, not the journal's printed number
    text: str      # after the marker, up to the next marker or the page end


@dataclass(frozen=True)
class FigureCheck:
    verified: bool
    figure: str
    pdf_page: int | None
    reason: str
    candidates: list[dict] = field(default_factory=list)  # every caption of the figure


def find_captions(pages: Sequence[str]) -> list[Caption]:
    """Every caption marker in reading order. A caption does not run across a page break."""
    out = []
    for number, text in enumerate(pages, start=1):
        starts = list(_CAPTION.finditer(text))
        for i, match in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            out.append(Caption(match.group(1) + match.group(2), number,
                               text[match.end():end].strip()))
    return out


def _opens_with(text: str, quote: str) -> bool:
    head, needle = normalize_quote(text), normalize_quote(quote)
    return head.startswith(needle) or head.replace(" ", "").startswith(needle.replace(" ", ""))


def check_figure_quote(pages: Sequence[str], figure: str | int, quote: str) -> FigureCheck:
    """Verified when a caption of the figure opens with the quote."""
    label = _LABEL.match(str(figure).strip())
    if label is None:
        raise ValueError(f"figure label {figure!r} is not N or SN")
    figure = label.group(1) + label.group(2)
    words = quote_words(quote)
    if not MIN_QUOTE_WORDS <= words <= MAX_QUOTE_WORDS:
        return FigureCheck(False, figure, None, f"the quote needs {MIN_QUOTE_WORDS} to "
                           f"{MAX_QUOTE_WORDS} words, it has {words}")
    captions = [c for c in find_captions(pages) if c.figure == figure]
    candidates = [{"pdf_page": c.pdf_page, "opening": c.text[:160]} for c in captions]
    if not captions:
        return FigureCheck(False, figure, None, f"no caption of figure {figure} in the text")
    for caption in captions:
        if _opens_with(caption.text, quote):
            return FigureCheck(True, figure, caption.pdf_page,
                               "a caption of the figure opens with the quote", candidates)
    return FigureCheck(False, figure, None,
                       f"no caption of figure {figure} opens with the quote", candidates)


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when verified, 1 when not, 2 on a bad label or a PDF that cannot be read."""
    parser = argparse.ArgumentParser(prog="python -m omai.paper_parser.figures",
                                     description=__doc__.splitlines()[0])
    parser.add_argument("pdf")
    parser.add_argument("--figure", required=True)
    parser.add_argument("--quote", required=True)
    args = parser.parse_args(argv)
    try:
        from .ingest import read_pdf

        pages = read_pdf(args.pdf).pages
        check = check_figure_quote(pages, args.figure, args.quote)
    except Exception as exc:  # pypdf's read errors share no narrower base with OSError
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(check), indent=2, ensure_ascii=False))
    return 0 if check.verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
