import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pypdfium2 as pdf
from PIL import Image
from reportlab.pdfgen import canvas

from examples.samples import make_samples
from inkweave.cli import main, missing, parse_ink, render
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

    def test_case_insensitive_png_extension(self):
        img = Image.new("L", (20, 20), 255)
        img.putpixel((10, 10), 0)
        img.save(self.root / "U+0041.PNG")
        table = index(self.root)
        self.assertIn("A", table)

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

    def test_paper_styles_and_ink_color(self):
        self.assertEqual(parse_ink("#1a2b5c"), (0x1A, 0x2B, 0x5C))
        self.assertEqual(parse_ink("00ff88"), (0x00, 0xFF, 0x88))
        with self.assertRaises(ValueError):
            parse_ink("#12345")

        pages = notebook("A")
        outputs = {}
        for paper in ("blank", "ruled", "grid"):
            out_path = self.root / f"{paper}.pdf"
            render(pages, {}, out_path, seed=7, paper=paper, ink=parse_ink("#1a2b5c"))
            with pdf.PdfDocument(out_path) as doc:
                outputs[paper] = doc[0].render(scale=1).to_pil().tobytes()
        self.assertNotEqual(outputs["blank"], outputs["ruled"])
        self.assertNotEqual(outputs["ruled"], outputs["grid"])

    def test_cli_check_and_force(self):
        make_samples(self.root / "glyphs")
        src = self.root / "note.txt"
        src.write_text("[12] ok\n", encoding="utf-8")
        out = self.root / "out.pdf"

        buf = io.StringIO()
        with redirect_stdout(buf):
            main([str(src), "--glyphs", str(self.root / "glyphs"), "--check"])
        self.assertIn("Coverage OK", buf.getvalue())

        main([str(src), str(out), "--glyphs", str(self.root / "glyphs"), "--paper", "grid"])
        self.assertTrue(out.exists())
        # Refuses overwrite without --force
        with self.assertRaises(SystemExit):
            main([str(src), str(out), "--glyphs", str(self.root / "glyphs")])
        # Allows overwrite with --force
        main([str(src), str(out), "--glyphs", str(self.root / "glyphs"), "--force"])

    def test_text_layer_and_no_text_layer(self):
        pages = notebook("你好 abc")
        out = self.root / "text.pdf"
        render(pages, {}, out)
        with pdf.PdfDocument(out) as doc:
            extracted = doc[0].get_textpage().get_text_range()
        self.assertIn("你好", extracted)
        self.assertIn("abc", extracted)

        bare = self.root / "bare.pdf"
        render(pages, {}, bare, text_layer=False)
        with pdf.PdfDocument(bare) as doc:
            self.assertEqual(doc[0].get_textpage().get_text_range().strip(), "")

    def test_text_layer_separate_documents(self):
        cases = ("你好", "café", "世界")
        for i, text in enumerate(cases):
            out = self.root / f"text-{i}.pdf"
            render(notebook(text), {}, out)
            with pdf.PdfDocument(out) as doc:
                extracted = doc[0].get_textpage().get_text_range()
            self.assertIn(text, extracted)

    def test_rejects_invalid_glyph_code_point(self):
        (self.root / "U+110000.png").write_bytes(b"not a png")
        with self.assertRaises(ValueError):
            index(self.root)

    def test_refuses_in_place_output(self):
        src = self.root / "input.pdf"
        doc = canvas.Canvas(str(src))
        doc.drawString(30, 600, "X")
        doc.save()
        with self.assertRaises(SystemExit):
            main([str(src), str(src), "--force"])


if __name__ == "__main__":
    unittest.main()
