"""Command-line entry point. Only local files are used."""
import argparse
from functools import lru_cache
from pathlib import Path
import random
import re

from PIL import Image, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfdoc, pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

from .glyphs import Cycle, index, load
from .layout import notebook, positioned
from .strokes import normalize

VERSION = "0.3.0"
DEFAULT_INK = (30, 27, 27)
HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{6})$")


def parse_ink(value):
    """Parse a #RRGGBB hex string into an (R, G, B) tuple."""
    match = HEX_COLOR.fullmatch(value.strip())
    if not match:
        raise ValueError(f"Invalid ink hex color: {value!r} (expected #RRGGBB)")
    raw = match[1]
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


@lru_cache(maxsize=512)
def stamp(path, char, w, h, ink_rgb=DEFAULT_INK):
    if path is None:
        # A convenient ASCII fallback, not a sample of anyone's handwriting.
        font = ImageFont.load_default(size=96)
        mask = font.getmask(char, mode="L")
        image = Image.frombytes("L", mask.size, bytes(mask))
    else:
        image = load(path)
    scale = min(w / image.width, h / image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    ink = normalize(image.resize(size, Image.Resampling.LANCZOS), min(5.8, h * 0.2))
    rgba = Image.new("RGBA", ink.size, (*ink_rgb, 255))
    rgba.putalpha(ink)
    return ImageReader(rgba), ink.width / 9, ink.height / 9


def missing(pages, table, strict):
    return sorted({b.char for p in pages for b in p.boxes
                   if b.char not in table and (strict or not "!" <= b.char <= "~")})


def coverage_summary(pages, table):
    chars = [b.char for p in pages for b in p.boxes]
    unique = set(chars)
    custom = sum(1 for ch in unique if ch in table)
    fallback = len(unique) - custom
    return len(chars), len(unique), custom, fallback


def _draw_paper(doc, page, paper):
    doc.setFillColorRGB(248/255, 247/255, 233/255)
    doc.rect(0, 0, page.width, page.height, fill=1, stroke=0)
    mode = paper
    if mode == "auto":
        mode = "ruled" if page.rules else "blank"
    if mode == "blank":
        return
    rules = page.rules or [page.height - 50.25 - i * 17.5
                           for i in range(int((page.height - 80) // 17.5))]
    doc.setFillColorRGB(208/255, 210/255, 211/255)
    for y in rules:
        doc.rect(0, y - 0.25, page.width, 0.5, fill=1, stroke=0)
    if mode == "grid":
        step = 17.5
        x = step
        while x < page.width:
            doc.rect(x - 0.25, 0, 0.5, page.height, fill=1, stroke=0)
            x += step


_TEXT_FONT = "STSong-Light"
_TEXT_FONT_REGISTERED = False


def _ensure_text_font():
    global _TEXT_FONT_REGISTERED
    if not _TEXT_FONT_REGISTERED:
        pdfmetrics.registerFont(UnicodeCIDFont(_TEXT_FONT))
        _TEXT_FONT_REGISTERED = True


def _draw_text_layer(doc, boxes):
    """Draw an invisible text layer so the PDF can be searched and copied."""
    _ensure_text_font()
    used = set()
    for box in boxes:
        font = "Helvetica" if ord(box.char) < 128 else _TEXT_FONT
        size = max(1.0, box.h)
        text = doc.beginText(box.x, box.y)
        text.setFont(font, size)
        text.setTextRenderMode(3)
        if font == "Helvetica":
            width = pdfmetrics.stringWidth(box.char, font, size)
            if width > 0:
                text.setHorizScale(min(1000.0, max(10.0, 100.0 * box.w / width)))
        else:
            used.add(box.char)
        text.textOut(box.char)
        doc.drawText(text)
    return used


def _unicode_cmap(chars):
    """Build a ToUnicode CMap so CJK text extracts without system CMaps."""
    units = set()
    for ch in chars:
        raw = ch.encode("utf-16-be")
        for i in range(0, len(raw), 2):
            units.add(raw[i:i + 2].hex().upper())
    lines = [
        "/CIDInit /ProcSet findresource begin",
        "12 dict begin",
        "begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        "/CMapName /Adobe-Identity-UCS def",
        "/CMapType 2 def",
        "1 begincodespacerange",
        "<0000> <FFFF>",
        "endcodespacerange",
    ]
    units = sorted(units)
    for start in range(0, len(units), 100):
        chunk = units[start:start + 100]
        lines.append(f"{len(chunk)} beginbfchar")
        lines.extend(f"<{code}> <{code}>" for code in chunk)
        lines.append("endbfchar")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines).encode("ascii")


def _attach_tounicode(doc, chars):
    if not chars:
        return
    pdf = doc._doc
    internal = pdf.fontMapping.get(_TEXT_FONT)
    if not internal:
        return
    font = pdf.idToObject.get(internal.lstrip("/"))
    if font is None or "ToUnicode" in font:
        return
    stream = pdfdoc.PDFStream(pdfdoc.PDFDictionary({}), _unicode_cmap(chars))
    font["ToUnicode"] = pdf.Reference(stream)


def render(pages, table, output, seed=7, exact=False, paper="auto", ink=DEFAULT_INK,
           text_layer=True):
    rng = random.Random(seed)
    cycle = Cycle(table)
    doc = canvas.Canvas(str(output), invariant=1)
    doc.setTitle("Inkweave | simulated handwriting")
    used_cid_chars = set()
    for page in pages:
        doc.setPageSize((page.width, page.height))
        _draw_paper(doc, page, paper)
        for box in page.boxes:
            w, h = (max(1, min(2048, round(v*9))) for v in (box.w, box.h))
            image, iw, ih = stamp(cycle.pick(box.char), box.char, w, h, ink)
            # Small glyphs such as superscripts must stay close to their source.
            drift = 0 if exact else min(1, box.w / 6, box.h / 8)
            dx = 0.65 if box.char in "[]" else 0.27
            doc.saveState()
            doc.translate(box.x + box.w/2 + rng.uniform(-dx, dx)*drift,
                          box.y + box.h/2 + rng.uniform(-0.3, 0.3)*drift)
            doc.rotate(rng.uniform(-2.7, 2.7)*drift)
            doc.drawImage(image, -iw/2, -ih/2, iw, ih, mask="auto")
            doc.restoreState()
        if text_layer:
            used_cid_chars.update(_draw_text_layer(doc, page.boxes))
        doc.showPage()
    if text_layer:
        _attach_tounicode(doc, used_cid_chars)
    doc.save()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 .txt or text-based .pdf")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--glyphs", type=Path, help="directory of U+XXXX[-variant].png files")
    parser.add_argument("--seed", type=int, default=7, help="random seed for jitter (default: 7)")
    parser.add_argument("--paper", choices=("auto", "ruled", "grid", "blank"), default="auto",
                        help="paper style (default: auto)")
    parser.add_argument("--ink", default="#1e1b1b", help="ink color in #RRGGBB hex (default: #1e1b1b)")
    parser.add_argument("--strict", action="store_true", help="disable ASCII fallback")
    parser.add_argument("--check", action="store_true", help="report coverage and missing samples only")
    parser.add_argument("--exact", action="store_true", help="disable random movement")
    parser.add_argument("--no-text-layer", action="store_true",
                        help="omit the invisible searchable/copyable text layer")
    parser.add_argument("-f", "--force", action="store_true", help="overwrite output PDF if it exists")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args(argv)
    if not args.check:
        if not args.output or args.output.suffix.lower() != ".pdf":
            parser.error("Specify an output PDF or use --check")
        if args.output.resolve() == args.source.resolve():
            parser.error("Output must differ from the source file.")
        if args.output.exists() and not args.force:
            parser.error("Output already exists. Choose a new filename or pass --force.")
    try:
        ink_rgb = parse_ink(args.ink)
        suffix = args.source.suffix.lower()
        if suffix == ".txt":
            pages = notebook(args.source.read_text(encoding="utf-8-sig"))
        elif suffix == ".pdf":
            pages = positioned(args.source)
        else:
            parser.error("Expected a .txt or .pdf input")
        table = index(args.glyphs)
        absent = missing(pages, table, args.strict)
        if absent:
            parser.error("Missing glyphs: " + " ".join(
                f"{ch} (U+{ord(ch):04X})" for ch in absent))
        if args.check:
            total, unique, custom, fallback = coverage_summary(pages, table)
            print(f"Coverage OK: {total} chars ({unique} unique, {custom} custom, {fallback} ASCII fallback)")
            return
        args.output.parent.mkdir(parents=True, exist_ok=True)
        render(pages, table, args.output, args.seed, args.exact, args.paper, ink_rgb,
               text_layer=not args.no_text_layer)
        print(f"Wrote {len(pages)} page(s) to {args.output}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
