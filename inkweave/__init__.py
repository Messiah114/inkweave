"""Local glyph-based handwriting typesetting."""

__version__ = "0.3.0"

from .cli import parse_ink, render
from .glyphs import Cycle, index, load
from .layout import Box, Page, notebook, positioned
from .strokes import normalize, pen_width

__all__ = [
    "__version__",
    "Box",
    "Cycle",
    "Page",
    "index",
    "load",
    "normalize",
    "notebook",
    "parse_ink",
    "pen_width",
    "positioned",
    "render",
]
