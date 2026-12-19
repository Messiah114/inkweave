"""Build a local glyph collection from the text layer of handwritten PDFs."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import unicodedata

import numpy as np
import pypdfium2 as pdf
from PIL import Image

from .review import write_review


@dataclass
class Sample:
    char: str
    image: Image.Image
    source: int
    page: int
    penalty: float
    clipped: bool


def _cut(projection, anchor, radius):
    """Find a low-ink seam near a predicted edge. Prefer close gaps."""
    lo = max(0, anchor - radius)
    hi = min(len(projection), anchor + radius + 1)
    if hi <= lo:
        return max(0, min(anchor, len(projection)))
    distance = np.abs(np.arange(lo, hi) - anchor) / max(radius, 1)
    return int(lo + np.argmin(projection[lo:hi] + 0.065 * distance))


def isolate(gray, bounds, threshold=175):
    """Refine a PDF character box against dark ink on a light page."""
    x, y, right, bottom = bounds
    w, h = right - x, bottom - y
    if min(w, h) < 3 or max(w, h) > 1200:
        return None
    dx, dy = max(2, round(w * .22)), max(2, round(h * .2))
    ox, oy = max(0, x - dx), max(0, y - dy)
    if ox >= gray.shape[1] or y >= gray.shape[0] or right <= 0 or bottom <= 0:
        return None
    crop = gray[oy:bottom + dy + 1, ox:right + dx + 1]
    ink = crop < threshold
    if not ink.any():
        return None
    cols = ink[max(0, y-oy):bottom-oy].mean(axis=0)
    left = _cut(cols, x-ox, dx)
    end = _cut(cols, right-ox, dx)
    if end <= left:
        return None
    lines = ink[:, left:end].mean(axis=1)
    top = _cut(lines, y-oy, dy)
    stop = _cut(lines, bottom-oy, dy)
    pixels = crop[top:stop, left:end]
    dark = pixels < threshold
    if dark.sum() < max(8, w*h*.009) or dark.mean() > .96:
        return None
    # Ignore isolated flecks on a border without splitting disconnected strokes.
    yy, xx = np.nonzero(dark)
    a, b, c, d = xx.min(), yy.min(), xx.max()+1, yy.max()+1
    if min(c-a, d-b) < 2:
        return None
    edge = max(dark[0].mean(), dark[-1].mean(), dark[:, 0].mean(), dark[:, -1].mean())
    fill = dark[b:d, a:c].mean()
    drift = abs((a+c)/2 + left + ox - (x+right)/2) / w
    drift += abs((b+d)/2 + top + oy - (y+bottom)/2) / h
    penalty = drift + edge * 2 + abs(fill - .25) * .5
    alpha = np.clip((threshold-pixels[b:d, a:c].astype(float)) * 2.5, 0, 255)
    image = Image.new("RGBA", (c-a, d-b), (0, 0, 0, 0))
    image.putalpha(Image.fromarray(alpha.astype("uint8")))
    image.thumbnail((180, 180), Image.Resampling.LANCZOS)
    return image, float(penalty), bool(edge > .06 or drift > .38 or fill > .72)


def _wanted(ch, targets):
    if targets is not None:
        return ch in targets
    return unicodedata.category(ch)[0] in "LN" and ch != "\ufffd"


def extract(paths, targets=None, variants=3, threshold=175):
    """Keep a bounded number of unique candidates per label, best first."""
    if not 1 <= variants <= 20 or not 1 <= threshold <= 255:
        raise ValueError("Expected 1–20 variants and a threshold of 1–255")
    groups = defaultdict(dict)
    stats = Counter()
    for source, path in enumerate(paths, 1):
        with pdf.PdfDocument(path) as doc:
            for number, page in enumerate(doc, 1):
                if page.get_rotation() or any(abs(x) > .01 for x in page.get_bbox()[:2]):
                    raise ValueError(f"Unsupported rotation or offset: PDF {source}, page {number}")
                text = page.get_textpage()
                boxes = []
                for i in range(text.count_chars()):
                    code = pdf.raw.FPDFText_GetUnicode(text, i)
                    if code and _wanted(chr(code), targets):
                        boxes.append((chr(code), text.get_charbox(i)))
                text.close()
                if boxes:
                    width, height = page.get_size()
                    scale = min(7, 4200 / max(width, height))
                    bitmap = page.render(scale=scale, grayscale=True)
                    gray = np.asarray(bitmap.to_pil().convert("L"))
                    bitmap.close()
                    for ch, (l, b, r, t) in boxes:
                        bounds = tuple(round(v*scale) for v in (l, height-t, r, height-b))
                        result = isolate(gray, bounds, threshold)
                        if result is None:
                            stats["empty"] += 1
                            continue
                        im, score, clipped = result
                        digest = sha256(im.getchannel("A").resize((24, 24)).tobytes()).digest()
                        pool = groups[ch]
                        sample = Sample(ch, im, source, number, score, clipped)
                        if digest not in pool or pool[digest].penalty > score:
                            pool[digest] = sample
                        if len(pool) > variants:
                            del pool[max(pool, key=lambda key: pool[key].penalty)]
                else:
                    stats["skipped_pages"] += 1
                page.close()
    samples = [s for ch in sorted(groups)
               for s in sorted(groups[ch].values(), key=lambda v: v.penalty)]
    return samples, stats


def build(paths, out, targets=None, variants=3, threshold=175):
    if out.exists():
        raise ValueError("Output already exists. Choose a new directory.")
    samples, stats = extract(paths, targets, variants, threshold)
    if not samples:
        raise ValueError("No matching ink. Check the text layer, requested characters and threshold.")
    out.mkdir(parents=True, exist_ok=False)
    folder = out / "glyphs"
    folder.mkdir()
    counts = Counter()
    cards = []
    for s in samples:
        counts[s.char] += 1
        path = folder / f"U+{ord(s.char):04X}-{counts[s.char]:02d}.png"
        s.image.save(path)
        cards.append((s, path))
    missing = "".join(sorted(set(targets or ()) - counts.keys()))
    (out / "missing.txt").write_text(missing, encoding="utf-8")
    write_review(out / "review.html", cards, missing)
    stats.update(labels=len(counts), samples=len(samples), missing=len(missing),
                 flagged=sum(s.clipped for s in samples))
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdfs", type=Path, nargs="+")
    parser.add_argument("-o", "--out", type=Path, required=True)
    choose = parser.add_mutually_exclusive_group()
    choose.add_argument("--chars")
    choose.add_argument("--chars-file", type=Path)
    parser.add_argument("--variants", type=int, default=3)
    parser.add_argument("--threshold", type=int, default=175)
    args = parser.parse_args(argv)
    try:
        chars = args.chars
        if args.chars_file:
            chars = args.chars_file.read_text(encoding="utf-8-sig")
        targets = None if chars is None else {c for c in chars if not c.isspace()}
        stats = build(args.pdfs, args.out, targets, args.variants, args.threshold)
    except (OSError, ValueError, pdf.PdfiumError) as exc:
        parser.error(str(exc))
    print("  ".join(f"{k}={v}" for k, v in sorted(stats.items())))
    print("Review:", args.out / "review.html")


if __name__ == "__main__":
    main()
