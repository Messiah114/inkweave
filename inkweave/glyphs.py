"""Read private glyphs from U+XXXX[-variant].png files."""
from collections import defaultdict
from pathlib import Path
import re

from PIL import Image, ImageOps

NAME = re.compile(r"U\+([0-9a-f]{4,6})(?:-[\w-]+)?\.png", re.I)


def index(folder):
    table = defaultdict(list)
    if folder is not None:
        root = Path(folder)
        if not root.is_dir():
            raise ValueError(f"Missing glyph folder: {folder}")
        for path in sorted(root.iterdir(), key=lambda p: p.name):
            if not path.is_file():
                continue
            match = NAME.fullmatch(path.name)
            if match:
                code = int(match[1], 16)
                if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
                    raise ValueError(f"Invalid Unicode code point in glyph name: {path.name}")
                table[chr(code)].append(path)
    return dict(table)


def load(path):
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        if alpha.getextrema() == (255, 255):
            mask = ImageOps.invert(rgba.convert("L"))
        else:
            mask = alpha
        bounds = mask.point(lambda v: 255 if v > 64 else 0).getbbox()
        if not bounds:
            raise ValueError(f"Empty glyph: {path}")
        return mask.crop(bounds)


class Cycle:
    def __init__(self, table):
        self.table = table
        self.counts = defaultdict(int)

    def pick(self, ch):
        choices = self.table.get(ch)
        if not choices:
            return None
        i = self.counts[ch]
        self.counts[ch] += 1
        return choices[i % len(choices)]
