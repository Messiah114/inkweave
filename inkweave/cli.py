"""Command-line entry point. Only local files are used."""
import argparse
from functools import lru_cache
import io
from pathlib import Path
import random
import re
import struct

from PIL import Image, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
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


def _checksum(data):
    if len(data) % 4:
        data += b"\0" * (4 - len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def _ttf_stream(tables):
    num = len(tables)
    search_range = 1
    entry_selector = 0
    while search_range * 2 <= num:
        search_range *= 2
        entry_selector += 1
    search_range *= 16
    header = struct.pack(">IHHHH", 0x00010000, num, search_range,
                         entry_selector, num * 16 - search_range)
    offset = 12 + num * 16
    records, data = [], []
    head_offset = 0
    for tag, table in sorted(tables.items()):
        if tag == "head":
            head_offset = offset
        padded = table + b"\0" * ((4 - len(table) % 4) % 4)
        records.append(struct.pack(">4sIII", tag.encode("ascii"), _checksum(table), offset, len(table)))
        data.append(padded)
        offset += len(padded)
    body = header + b"".join(records) + b"".join(data)
    adjustment = (0xB1B0AFBA - _checksum(body)) & 0xFFFFFFFF
    body = body[:head_offset + 8] + struct.pack(">I", adjustment) + body[head_offset + 12:]
    return body


_TEXT_FONT_COUNTER = 0


def _build_text_ttf(chars, ps_name="InkweaveText"):
    """Build a tiny embedded TrueType font with identical box glyphs.

    Embedded Unicode fonts make invisible text extractable on every platform
    without depending on system CJK fonts, and uniform glyph boxes keep
    PDFium's text-line grouping consistent.
    """
    chars = sorted({c for c in chars if 0 < ord(c) <= 0x10FFFF
                    and not 0xD800 <= ord(c) <= 0xDFFF})
    num_glyphs = len(chars) + 1
    units = 1000
    # A square contour (clockwise) with 16-bit delta coordinates.
    glyph = struct.pack(">hhhhhHH", 1, 100, 100, 900, 900, 3, 0)
    glyph += bytes([0x01] * 4)
    glyph += struct.pack(">4h", 100, 0, 800, 0)
    glyph += struct.pack(">4h", 100, 800, 0, -800)
    glyf = glyph * num_glyphs
    loca = struct.pack(f">{num_glyphs + 1}L", *[i * len(glyph) for i in range(num_glyphs + 1)])
    hmtx = struct.pack(">Hh", units, 0) * num_glyphs
    hhea = struct.pack(">IhhhH" + "h" * 11 + "H", 0x00010000, 800, -200, 0, units,
                       0, 0, 900, 1, 0, 0, 0, 0, 0, 0, 0, num_glyphs)
    maxp = struct.pack(">I" + "H" * 14, 0x00010000, num_glyphs, 4, 1,
                       0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0)
    os2 = struct.pack(">HhHHH", 0, 500, 400, 5, 0) + b"\0" * 58
    os2 += struct.pack(">hhhHH", 800, -200, 200, 900, 200)
    post = struct.pack(">IIhhIIIII", 0x00030000, 0, 0, 0, 1, 0, 0, 0, 0)
    ps_bytes = ps_name.encode("ascii")
    name = struct.pack(">HHH", 0, 1, 18)
    name += struct.pack(">HHHHHH", 1, 0, 0, 6, len(ps_bytes), 0) + ps_bytes
    head = struct.pack(">IIIIHHqqhhhhHHhhh", 0x00010000, 0x00010000, 0,
                       0x5F0F3CF5, 0, units, 0, 0, 100, 100, 900, 900,
                       0, 8, 2, 1, 0)
    groups = []
    for i, ch in enumerate(chars, 1):
        code = ord(ch)
        if groups and groups[-1][1] + 1 == code and groups[-1][2] + (code - groups[-1][0]) == i:
            groups[-1] = (groups[-1][0], code, groups[-1][2])
        else:
            groups.append((code, code, i))
    cmap_sub = struct.pack(">HHIII", 12, 0, 16 + 12 * len(groups), 0, len(groups))
    for start, end, gid in groups:
        cmap_sub += struct.pack(">III", start, end, gid)
    cmap = struct.pack(">HHHHI", 0, 1, 3, 10, 12) + cmap_sub
    tables = {
        "head": head, "hhea": hhea, "maxp": maxp, "OS/2": os2,
        "post": post, "name": name, "cmap": cmap, "hmtx": hmtx,
        "loca": loca, "glyf": glyf,
    }
    return _ttf_stream(tables)


def _make_text_font(chars):
    global _TEXT_FONT_COUNTER
    _TEXT_FONT_COUNTER += 1
    name = f"InkweaveText{_TEXT_FONT_COUNTER}"
    font = TTFont(name, io.BytesIO(_build_text_ttf(chars, name)))
    pdfmetrics.registerFont(font)
    return font


def _draw_text_layer(doc, boxes, text_font_name=None, uniform_size=False):
    """Draw an invisible text layer so the PDF can be searched and copied."""
    page_size = max((b.h for b in boxes), default=10.0)
    for box in boxes:
        size = max(1.0, page_size if uniform_size else box.h)
        text = doc.beginText(box.x, box.y)
        text.setTextRenderMode(3)
        if ord(box.char) < 128:
            font_name = "Helvetica"
            text.setFont(font_name, size)
            width = pdfmetrics.stringWidth(box.char, font_name, size)
            scale = 100.0 * box.w / width if width > 0 else 100.0
        else:
            font_name = text_font_name
            text.setFont(font_name, size)
            scale = 100.0 * box.w / size
        text.setHorizScale(min(1000.0, max(10.0, scale)))
        text.textOut(box.char)
        doc.drawText(text)


def render(pages, table, output, seed=7, exact=False, paper="auto", ink=DEFAULT_INK,
           text_layer=True):
    rng = random.Random(seed)
    cycle = Cycle(table)
    text_font = None
    if text_layer:
        non_ascii = {b.char for p in pages for b in p.boxes if ord(b.char) >= 128}
        if non_ascii:
            text_font = _make_text_font(non_ascii)
    doc = canvas.Canvas(str(output), invariant=1)
    doc.setTitle("Inkweave | simulated handwriting")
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
            _draw_text_layer(doc, page.boxes, text_font.fontName if text_font else None,
                             uniform_size=bool(page.rules))
        doc.showPage()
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
