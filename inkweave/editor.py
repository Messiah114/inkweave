"""Build a portable offline handwriting editor from local PNG samples."""
import argparse
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from .glyphs import index, load
from .strokes import normalize


def encode(path):
    mask = load(path)
    scale = 92 / max(mask.size)
    mask = mask.resize(tuple(max(1, round(n * scale)) for n in mask.size), Image.Resampling.LANCZOS)
    mask = normalize(mask, 5.4)
    ink = Image.new("RGBA", mask.size, "black")
    ink.putalpha(mask)
    stream = BytesIO()
    ink.save(stream, format="PNG")
    return b64encode(stream.getvalue()).decode("ascii")


def build(folder, text, output, style_font=None):
    table = index(folder)
    if not table:
        raise ValueError("No glyphs found")
    if output.suffix.lower() != ".html":
        raise ValueError("Use an .html output file")
    data = {c: [encode(p) for p in paths] for c, paths in table.items()}
    content = [text, data]
    if style_font:
        from .style import train
        content.append(train(table, style_font))
    payload = json.dumps(content, ensure_ascii=True).replace("<", r"\u003c")
    template = Path(__file__).with_name("editor.html").read_text(encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as dest:
        dest.write(template.replace("/*DATA*/", payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glyphs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--text", type=Path, help="Initial UTF-8 text")
    parser.add_argument("--style-font", type=Path, help="Learn corrections for a local Chinese font")
    args = parser.parse_args()
    try:
        text = args.text.read_text(encoding="utf-8-sig") if args.text else ""
        build(args.glyphs, text, args.output, args.style_font)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
