"""Reproducible CPU benchmark. Use a new private output directory."""
import argparse
import csv
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageFilter, ImageFont
import torch

from .glyphs import index, load
from .neural import batch, generate, pretrain, train_net
from .style import cosine, crop, fit, han, predict, smooth, square, template, train, warp


def baseline(im, model):
    params = predict(model, im)
    canvas = Image.new("L", (156, 156))
    im = fit(im)
    canvas.paste(im, ((156-im.width)//2, (156-im.height)//2))
    result = warp(canvas, params)
    width = params[3]
    while abs(width) > .02:
        step = min(abs(width), 2)
        filt = ImageFilter.MaxFilter if width > 0 else ImageFilter.MinFilter
        result = Image.blend(result, result.filter(filt(3)), step/2)
        width -= np.sign(width)*step
    return crop(result)


def supported(fonts, exclude):
    blanks = [bytes(f.getmask(chr(0x10ffff))) for f in fonts]
    for code in range(0x4e00, 0x5000):
        c = chr(code)
        if c not in exclude and all(f.getmask(c).getbbox() and bytes(f.getmask(c)) != b
                                    for f, b in zip(fonts, blanks)):
            yield c


def benchmark(args):
    torch.set_num_threads(3)
    table = index(args.glyphs)
    chars = [c for c in table if han(c)]
    if len(chars) < 65:
        raise ValueError("Provide at least 65 distinct Han characters")
    random.Random(978).shuffle(chars)
    test, pool = chars[:32], chars[32:]
    font = ImageFont.truetype(str(args.base), 104)
    styles = [ImageFont.truetype(str(p), 104) for p in args.styles]
    extra = list(supported([font, *styles], set(chars)))
    if len(extra) < 24:
        raise ValueError("Insufficient shared font coverage")
    args.out.mkdir(parents=True, exist_ok=False)
    ref = pretrain(font, styles, extra)
    with (args.out/"scores.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["size", "seed", "method", "char", "cosine"])

        def score(k, seed, name, transform):
            dest = args.out/f"{k}-{seed}"/name
            dest.mkdir(parents=True)
            scores = []
            for c in test:
                generated = transform(template(font, c))
                generated.save(dest/f"U+{ord(c):04X}.png")
                a = smooth(square(generated))
                value = np.mean([cosine(a, smooth(square(load(p)))) for p in table[c]])
                scores.append(value)
                writer.writerow([k, seed, name, c, value])
            print(k, seed, name, round(float(np.mean(scores)), 5), flush=True)

        score(0, 0, "base", lambda im: im)
        score(0, 0, "thick", lambda im: Image.blend(
            fit(im), fit(im).filter(ImageFilter.MaxFilter(3)), .34))
        src = batch([template(font, c) for c in pool])
        with torch.no_grad():
            ref.code = ref.encode(src, src)
        score(len(pool), 42, "source-only", lambda im: generate(ref, im))
        for k in (8, 32, len(pool)):
            for seed in (42, 43, 44):
                names = pool.copy()
                if k < len(pool):
                    random.Random(seed).shuffle(names)
                tr = {c: table[c] for c in names[:k]}
                net = train_net(tr, font, seed=seed)
                score(k, seed, "direct", lambda im: generate(net, im))
                if k == len(pool) and seed != 42:
                    continue
                ref.adapt(tr, font)
                score(k, seed, "reference", lambda im: generate(ref, im))
                if k >= 12:
                    model = train(tr, args.base)
                    score(k, seed, "ridge", lambda im: baseline(im, model))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glyphs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("styles", type=Path, nargs="+")
    benchmark(parser.parse_args())
