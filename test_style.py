import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from inkweave.style import estimate, features, predict, train


class StyleTests(unittest.TestCase):
    def test_identity(self):
        im = Image.new("L", (80, 80))
        ImageDraw.Draw(im).line([(0, 0), (40, 79), (79, 0)], fill=255, width=6)
        np.testing.assert_allclose(estimate(im, im), 0, atol=.001)

    @patch("inkweave.style.ImageFont.truetype")
    def test_too_few(self, font):
        with self.assertRaisesRegex(ValueError, "12 distinct"):
            train({"x": ["unused"]}, "fake")

    @patch("inkweave.style.ImageFont.truetype")
    def test_predict(self, font):
        font.return_value.getname.return_value = ("Test", "Regular")
        with TemporaryDirectory() as folder:
            table = {}
            samples = {}
            for i in range(12):
                c = chr(0x4e00+i)
                im = Image.new("L", (60+i, 80))
                ImageDraw.Draw(im).line([(0, 0), (59+i, 79)], fill=255, width=7)
                samples[c] = im
                p = Path(folder) / f"{i}.png"
                im.point(lambda x: 255-x).save(p)
                table[c] = [p]
            with patch("inkweave.style.template", side_effect=lambda f, c: samples[c]):
                model = train(table, "fake")
            self.assertEqual(model["count"], 12)
            model["bias"] = [.01, .02, .03, .4]
            model["coef"][0][0] = .05
            expected = predict(model, im)
            self.assertTrue(np.isfinite(expected).all())
            if shutil.which("node"):
                html = Path("inkweave/editor.html").read_text(encoding="utf-8")
                js = html[html.index("function correction("):html.index("function tile(")]
                js += "console.log(JSON.stringify(correction(..."+json.dumps([model, features(im)])+")));"
                got = subprocess.check_output(["node"], input=js.encode())
                np.testing.assert_allclose(json.loads(got), expected)
