"""Learn a regularized glyph deformation from paired CJK samples, locally."""
from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .glyphs import load
from .strokes import pen_width


def han(c):
    return "\u4e00" <= c <= "\u9fff"


def crop(im):
    box = im.point(lambda p: 255 if p > 64 else 0).getbbox()
    if not box:
        raise ValueError("Empty glyph")
    return im.crop(box)


def template(font, char):
    im = Image.new("L", (192, 192))
    ImageDraw.Draw(im).text((96, 96), char, font=font, anchor="mm", fill=255)
    return crop(im)


def fit(im, size=96):
    scale = size / max(im.size)
    return im.resize(tuple(max(1, round(n * scale)) for n in im.size), Image.Resampling.LANCZOS)


def square(im):
    out = Image.new("L", (48, 48))
    im = fit(im, 36)
    out.paste(im, ((48-im.width)//2, (48-im.height)//2))
    return out


def features(im):
    a = np.asarray(im, dtype=float) / 255
    h, w = a.shape
    # Low-frequency layout and density, reproducible by the offline canvas.
    cells = []
    for y in range(3):
        for x in range(3):
            cells.append(a[int(y*h/3):max(int(y*h/3)+1,int((y+1)*h/3)),
                           int(x*w/3):max(int(x*w/3)+1,int((x+1)*w/3))].mean())
    return [np.log(w/h), a.mean(), *cells]


def smooth(im):
    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.65)), dtype=float) / 255


def cosine(a, b):
    return float((a*b).sum() / max(1e-9, np.linalg.norm(a)*np.linalg.norm(b)))


def warp(im, params):
    # Forward matrix [[1 + r, s], [t, 1]], centered, with a bounded aspect change.
    r, s, t = params[:3]
    det = 1 + r - s*t
    a, b, d, e = 1/det, -s/det, -t/det, (1+r)/det
    center = im.width / 2
    return im.transform(im.size, Image.Transform.AFFINE,
                        (a, b, center*(1-a-b), d, e, center*(1-d-e)),
                        Image.Resampling.BILINEAR)


def estimate(base, sample):
    src, target = square(base), smooth(square(sample))
    p = np.zeros(3)
    for step in (.12, .06, .03):
        for axis in (2, 1, 0):
            def score(q):
                return cosine(smooth(warp(src, q)), target) - .15*(q*q).sum()
            delta = np.eye(3)[axis]*step
            p = max((p, p-delta, p+delta), key=score)
    width = pen_width(fit(sample)) - pen_width(fit(base))
    return np.r_[p, np.clip(width, -3, 4)]


def train(table, font_path):
    font = ImageFont.truetype(str(font_path), 104)
    pairs = defaultdict(list)
    xs = []
    for c, paths in table.items():
        if not han(c) or not paths:
            continue
        base = template(font, c)
        xs.append(features(base))
        for path in paths:
            pairs[c].append(estimate(base, load(path)))
    if len(xs) < 12:
        raise ValueError("Style training requires at least 12 distinct Han characters")
    x = np.array(xs)
    y = np.array([np.median(v, axis=0) for v in pairs.values()])
    mean, scale = x.mean(0), np.maximum(x.std(0), .035)
    x = np.clip((x-mean)/scale, -3, 3)
    bias = y.mean(0)
    coef = np.linalg.solve(x.T@x + np.eye(x.shape[1])*len(x)*.7, x.T@(y-bias))
    return dict(family=font.getname()[0], count=len(xs), mean=mean.tolist(),
                scale=scale.tolist(), bias=bias.tolist(), coef=coef.tolist())


def predict(model, im):
    z = np.clip((np.array(features(im))-model["mean"])/model["scale"], -3, 3)
    return np.clip(z@model["coef"]+model["bias"], [-.2,-.2,-.2,-3], [.2,.2,.2,4])
