import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.samples import make_samples
from inkweave.editor import build


class EditorTests(unittest.TestCase):
    def test_portable_editor(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            make_samples(root / "samples")
            output = root / "notes.html"
            text = "</script><script>alert(1)</script> 字\n[12]"
            build(root / "samples", text, output)
            html = output.read_text(encoding="utf-8")
            self.assertNotIn(str(root), html)
            self.assertNotIn(text, html)
            self.assertEqual(html.count("</script>"), 1)
            payload = html.split("const [initial,data] = ")[1]
            (original, data), _ = json.JSONDecoder().raw_decode(payload)
            self.assertEqual(original, text)
            self.assertEqual(len(data["1"]), 2)
            self.assertEqual(len(data), 4)
            with self.assertRaises(FileExistsError):
                build(root / "samples", "", output)

    def test_empty_library(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "No glyphs"):
                build(root, "", root / "notes.html")
