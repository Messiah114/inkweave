import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.samples import make_samples
from inkweave.editor import build


class EditorTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Requires Node.js")
    def test_math_layout(self):
        template = Path("inkweave/editor.html").read_text(encoding="utf-8")
        js = template.split("<script>")[1].split("</script>")[0].replace("/*DATA*/", '["",{}]')
        subprocess.run(["node", "--check"], input=js.encode(), check=True)
        code = js[js.index("function formula("):js.index("function paint(")]
        checks = r"""
const assert=require('assert');
const f=formula(String.raw`\frac{a_1}{\sqrt{b^2}}`,0);
assert.equal(f.parts.filter(b=>b.path).length,2);
assert(f.parts.every(b=>b.x>=0 && b.x<=f.w && b.y>=-f.up && b.y<=f.down));
assert.throws(()=>formula(String.raw`\frac{x}`,0),SyntaxError);
assert.throws(()=>formula(String.raw`\unknown`,0),SyntaxError);
const src={value:('$x_1^2$\n').repeat(50)}, cfg={size:41,gap:5,jitter:0,tilt:0,line:66};
const W=1120,H=1584,noise=()=>0,glyphs=new Map(),picks={},ready=true,seed=1;
let pages,missing,page=0;
const $=()=>({previousElementSibling:{}});
layout();
assert(pages.length>1);
assert.equal(pages.flat().length,150);
assert(pages.every(pg=>pg.length%3===0 && pg.every(b=>b.y>=64 && b.y<=H-60)));
"""
        subprocess.run(["node"], input=(code+checks).encode(), check=True)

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
            payload = html.split("const [initial,data,model] = ")[1]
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
