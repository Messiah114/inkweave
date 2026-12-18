import tempfile
import unittest
from pathlib import Path

import numpy as np
import pypdfium2 as pdf
from PIL import Image
from reportlab.pdfgen import canvas

from examples.samples import make_samples
from inkweave.cli import missing, render
from inkweave.glyphs import Cycle, index, load
from inkweave.layout import notebook, positioned
from inkweave.strokes import normalize, pen_width


class InkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_width(self):
        for size in (2, 14):
            a = np.zeros((80, 40), dtype="uint8")
            a[5:75, 8:8+size] = 255
            mask = Image.fromarray(a)
            result = normalize(mask, 6)
            self.assertLess(abs(pen_width(result)-6), abs(pen_width(mask)-6))
            # Erosion also shortens both end caps. Check the full surviving span.
            rows = np.flatnonzero(np.asarray(result).max(axis=1) > 100)
            self.assertGreaterEqual(len(rows), 70 - max(0, size-6))
            self.assertTrue(np.all(np.diff(rows) == 1))

    def test_thin_branch_survives(self):
        a = np.zeros((80, 60), dtype="uint8")
        a[5:75, 8:24] = 255
        a[40, 24:54] = 255
        result = np.asarray(normalize(Image.fromarray(a)))
        self.assertTrue(np.all(result[49, 33:62] > 100))

    def test_cycle_and_alpha(self):
        make_samples(self.root)
        cycle = Cycle(index(self.root))
        first, second, third = [cycle.pick("2") for _ in range(3)]
        self.assertNotEqual(first, second)
        self.assertEqual(first, third)
        img = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
        img.putpixel((4, 5), (16, 16, 16, 255))
        img.save(self.root / "alpha.png")
        self.assertEqual(load(self.root / "alpha.png").size, (1, 1))

    def test_coverage(self):
        pages = notebook("青山 123")
        self.assertEqual(set(missing(pages, {}, False)), set("青山"))
        self.assertEqual(set(missing(pages, {}, True)), set("青山123"))

    def test_page_break(self):
        pages = notebook("A\n" * 31)
        self.assertEqual([len(p.boxes) for p in pages], [30, 1])
        self.assertEqual(pages[0].boxes[0].y, pages[1].boxes[0].y)

    def test_pdf_subscript(self):
        path = self.root / "input.pdf"
        doc = canvas.Canvas(str(path))
        doc.drawString(30, 600, "X")
        doc.setFont("Helvetica", 7)
        doc.drawString(39, 597, "2")
        doc.save()
        pages = positioned(path)
        x, sub = pages[0].boxes
        self.assertLess(sub.y, x.y)
        self.assertLess(sub.h, x.h)
        render(pages, {}, self.root / "typeset.pdf", exact=True)

    def test_deterministic_render(self):
        make_samples(self.root)
        pages = notebook("[12] [21] [12]")
        def pixels(seed):
            path = self.root / "test.pdf"
            render(pages, index(self.root), path, seed)
            with pdf.PdfDocument(path) as doc:
                image = doc[0].render(scale=2).to_pil().convert("L")
                self.assertLess(image.getextrema()[0], 100)
                return image.tobytes()

        self.assertEqual(pixels(3), pixels(3))
        self.assertNotEqual(pixels(3), pixels(4))


if __name__ == "__main__":
    unittest.main()
