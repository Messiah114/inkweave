"""Create a few synthetic pen samples locally. No font download required."""
from pathlib import Path

from PIL import Image, ImageDraw


def make_samples(root):
    root.mkdir(parents=True, exist_ok=True)
    shapes = {
        "1": [[(12, 29), (36, 7), (31, 90)],
              [(22, 18), (34, 8), (29, 91), (40, 89)]],
        "2": [[(6, 25), (15, 10), (33, 7), (49, 17), (44, 36),
               (27, 59), (6, 86), (55, 82)],
              [(7, 21), (20, 8), (38, 11), (48, 25), (43, 42),
               (9, 85), (31, 81), (54, 85)]],
        "[": [[(36, 7), (16, 9), (10, 90), (32, 88)]],
        "]": [[(12, 9), (31, 7), (28, 91), (8, 89)]],
    }
    for char, variants in shapes.items():
        for i, points in enumerate(variants):
            path = root / f"U+{ord(char):04X}-{i}.png"
            image = Image.new("L", (64, 100), 255)
            ImageDraw.Draw(image).line(points, fill=0, width=5+i*4, joint="curve")
            with path.open("xb") as handle:
                image.save(handle, format="PNG")


if __name__ == "__main__":
    make_samples(Path("output/samples"))
