"""Command-line entry point. Only local files are used."""
import argparse
from functools import lru_cache
from pathlib import Path
import random

from PIL import Image, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .glyphs import Cycle, index, load
from .layout import notebook, positioned
from .strokes import normalize


@lru_cache(maxsize=512)
def stamp(path, char, w, h):
    if path is None:
        # A convenient ASCII fallback, not a sample of anyone's handwriting.
        font = ImageFont.load_default(size=96)
        mask = font.getmask(char, mode="L")
        image = Image.frombytes("L", mask.size, bytes(mask))
    else:
        image = load(path)
    image.thumbnail((w, h), Image.Resampling.LANCZOS)
    scale = min(w / image.width, h / image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    ink = normalize(image.resize(size, Image.Resampling.LANCZOS), min(5.8, h * 0.2))
    rgba = Image.new("RGBA", ink.size, (30, 27, 27, 255))
    rgba.putalpha(ink)
    return ImageReader(rgba), ink.width / 9, ink.height / 9


def missing(pages, table, strict):
    return sorted({b.char for p in pages for b in p.boxes
                   if b.char not in table and (strict or not "!" <= b.char <= "~")})


def render(pages, table, output, seed=7, exact=False):
    rng = random.Random(seed)
    cycle = Cycle(table)
    doc = canvas.Canvas(str(output), invariant=1)
    doc.setTitle("Inkweave | simulated handwriting")
    for page in pages:
        doc.setPageSize((page.width, page.height))
        doc.setFillColorRGB(248/255, 247/255, 233/255)
        doc.rect(0, 0, page.width, page.height, fill=1, stroke=0)
        doc.setFillColorRGB(208/255, 210/255, 211/255)
        for y in page.rules:
            doc.rect(0, y-0.25, page.width, 0.5, fill=1, stroke=0)
        for box in page.boxes:
            w, h = (max(1, min(2048, round(v*9))) for v in (box.w, box.h))
            image, iw, ih = stamp(cycle.pick(box.char), box.char, w, h)
            # Small glyphs such as superscripts must stay close to their source.
            drift = 0 if exact else min(1, box.w / 6, box.h / 8)
            dx = 0.65 if box.char in "[]" else 0.27
            doc.saveState()
            doc.translate(box.x + box.w/2 + rng.uniform(-dx, dx)*drift,
                          box.y + box.h/2 + rng.uniform(-0.3, 0.3)*drift)
            doc.rotate(rng.uniform(-2.7, 2.7)*drift)
            doc.drawImage(image, -iw/2, -ih/2, iw, ih, mask="auto")
            doc.restoreState()
        doc.showPage()
    doc.save()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 .txt or text-based .pdf")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--glyphs", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--strict", action="store_true", help="disable ASCII fallback")
    parser.add_argument("--check", action="store_true", help="report missing samples only")
    parser.add_argument("--exact", action="store_true", help="disable random movement")
    args = parser.parse_args(argv)
    if not args.check:
        if not args.output or args.output.suffix.lower() != ".pdf":
            parser.error("Specify an output PDF or use --check")
        if args.output.exists():
            parser.error("Output already exists. Choose a new filename.")
    try:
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
            print("Coverage OK")
            return
        args.output.parent.mkdir(parents=True, exist_ok=True)
        render(pages, table, args.output, args.seed, args.exact)
        print(f"Wrote {len(pages)} page(s) to {args.output}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
