"""Coordinates are in PDF points, measured from the bottom left."""
from dataclasses import dataclass
import unicodedata

import pypdfium2 as pdf


@dataclass(frozen=True)
class Box:
    char: str
    x: float
    y: float
    w: float
    h: float


@dataclass
class Page:
    width: float
    height: float
    boxes: list[Box]
    rules: list[float]


def notebook(text):
    """Wrap by character, with a small amount of punctuation-specific spacing."""
    lines = [538.2 - i * 17.5 for i in range(30)]
    pages = [Page(455.04, 588.45, [], lines)]
    row, x = 0, 18
    for ch in text.expandtabs(4):
        if ch == "\n":
            row += 1
            x = 18
            continue
        wide = unicodedata.east_asian_width(ch) in ("W", "F")
        advance = 13 if wide else 8
        if ch in "il.,:;!|":
            advance = 4.8
        elif ch in "[]()":
            advance = 6
        if x + advance > 437:
            row += 1
            x = 18
        while row >= len(lines):
            pages.append(Page(455.04, 588.45, [], lines))
            row -= len(lines)
        if not ch.isspace():
            h = 11.5 if wide else 10
            if ch in "aceimnorsuvwxz":
                h = 7.2
            if ch in ".,，。、":
                h = 3
            y = lines[row] + (0.5 if ch in "gjpqy," else 2.3)
            pages[-1].boxes.append(Box(ch, x, y, advance - 1, h))
        x += advance
    return pages


def positioned(path):
    """Read the selectable glyphs only. Never copy input annotations or metadata."""
    pages = []
    with pdf.PdfDocument(path) as doc:
        for number, page in enumerate(doc, 1):
            if page.get_rotation() or any(abs(v) > 0.01 for v in page.get_bbox()[:2]):
                raise ValueError(f"Unsupported PDF rotation or offset on page {number}")
            boxes = []
            text = page.get_textpage()
            for i in range(text.count_chars()):
                code = pdf.raw.FPDFText_GetUnicode(text, i)
                if not code or chr(code).isspace():
                    continue
                left, bottom, right, top = text.get_charbox(i)
                if right > left and top > bottom:
                    boxes.append(Box(chr(code), left, bottom, right-left, top-bottom))
            if not boxes:
                raise ValueError(f"No usable text on page {number}")
            pages.append(Page(*page.get_size(), boxes, []))
    return pages
