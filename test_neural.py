import importlib.util
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw


@unittest.skipUnless(importlib.util.find_spec("torch"), "Optional PyTorch experiment")
class NeuralTests(unittest.TestCase):
    def test_models(self):
        from inkweave.neural import generate, pretrain, torch, train_net

        def glyph(font, char):
            im = Image.new("L", (60, 60))
            ImageDraw.Draw(im).line((5, ord(char) % 24, 55, 52), fill=255, width=5)
            return im

        torch.set_num_threads(1)
        tr = {chr(0x4e00+i): [chr(0x4e00+i)] for i in range(8)}
        with patch("inkweave.neural.template", side_effect=glyph), patch(
                "inkweave.neural.load", side_effect=lambda c: glyph(None, c)):
            direct = train_net(tr, None, steps=2)
            ref = pretrain(None, [None], list("abcdefghijklmnopqrstuvwxyz"), steps=2)
            ref.adapt(tr, None)
            for net in (direct, ref):
                output = generate(net, glyph(None, "新"))
                self.assertIsNotNone(output.getbbox())
                self.assertFalse(net.training)
