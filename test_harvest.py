import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

import numpy as np
from PIL import Image
from reportlab.pdfgen import canvas

from inkweave.glyphs import index, load
from inkweave.harvest import Sample, build, extract, isolate
from inkweave.review import FOOTER, write_review


class HarvestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.pdf"
        doc = canvas.Canvas(str(self.source), pagesize=(200, 160))
        doc.showPage()  # Notebook cover without selectable text
        doc.setFont("Helvetica", 24)
        doc.drawString(20, 105, "A B")
        doc.setFont("Courier", 24)
        doc.drawString(20, 55, "A")
        doc.save()

    def test_seam_keeps_disconnected_strokes_and_drops_neighbor(self):
        sheet = np.full((80, 90), 250, dtype=np.uint8)
        sheet[41:43, :] = 210
        sheet[14:58, 18:22] = 20
        sheet[14:58, 47:52] = 20
        sheet[14:58, 56:75] = 20
        im, _, _ = isolate(sheet, (13, 11, 58, 62))
        self.assertEqual(im.size, (34, 44))
        self.assertEqual(im.getpixel((14, 27))[-1], 0)

    def test_blank_or_outside(self):
        sheet = np.full((32, 32), 255, dtype=np.uint8)
        for box in [(0, 0, 30, 30), (0, 32, 20, 45), (-8, 2, 0, 15)]:
            self.assertIsNone(isolate(sheet, box))

    def test_real_pdf_and_round_trip(self):
        out = self.root / "library"
        stats = build([self.source], out, set("AZ"))
        self.assertEqual(stats["skipped_pages"], 1)
        self.assertEqual(stats["samples"], 2)
        self.assertEqual((out / "missing.txt").read_text(encoding="utf-8"), "Z")
        table = index(out / "glyphs")
        self.assertEqual(list(table), ["A"])
        self.assertGreater(load(table["A"][0]).height, 10)
        html = (out / "review.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("<article "), 2)
        self.assertNotIn(str(self.root), html)
        with self.assertRaisesRegex(ValueError, "already exists"):
            build([self.source], out)

    def test_limit_and_dedup(self):
        samples, _ = extract([self.source, self.source])
        self.assertEqual(len(samples), 3)
        samples, _ = extract([self.source], variants=1)
        self.assertEqual([s.char for s in samples], ["A", "B"])
        with self.assertRaises(ValueError):
            extract([self.source], variants=0)

    def test_empty_selection(self):
        with self.assertRaisesRegex(ValueError, "No matching ink"):
            build([self.source], self.root / "result", {"X"})
        self.assertFalse((self.root / "result").exists())

    def test_untrusted_labels_escaped(self):
        png = self.root / "sample.png"
        Image.new("L", (8, 8)).save(png)
        page = self.root / "sheet.html"
        write_review(page, [(Sample('"', None, 1, 1, 0, True), png)], "<b>")
        html = page.read_text(encoding="utf-8")
        self.assertIn("&lt;b&gt;", html)
        self.assertIn('value="&quot;"', html)

    @unittest.skipUnless(shutil.which("node"), "Node is optional for ZIP test")
    def test_offline_zip(self):
        js = FOOTER[FOOTER.index("function archive"):FOOTER.index("document.getElementById('save')")]
        js += """
const files = [1, 2].map(n => ({
  name: 'U+5C71-0' + n + '.png', data: Uint8Array.of(12, 255, n)
}));
archive(files).arrayBuffer().then(b => process.stdout.write(Buffer.from(b)));
"""
        output = subprocess.check_output(["node", "-"], input=js.encode())
        with zipfile.ZipFile(io.BytesIO(output)) as data:
            self.assertIsNone(data.testzip())
            self.assertEqual(data.read("U+5C71-02.png"), bytes([12, 255, 2]))
