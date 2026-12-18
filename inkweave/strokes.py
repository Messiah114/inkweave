"""Estimate pen width in final rendering units and protect stroke centers."""
import numpy as np
from PIL import Image, ImageOps


def _runs(mask):
    # Number of consecutive ink pixels between the two nearest background pixels.
    x = np.arange(mask.shape[1])
    left = np.maximum.accumulate(np.where(mask, -1, x), axis=1)
    right = np.minimum.accumulate(
        np.where(mask, mask.shape[1], x)[:, ::-1], axis=1
    )[:, ::-1]
    return np.maximum(1, right - left - 1)


def pen_width(image):
    mask = np.asarray(image) > 120
    if not mask.any():
        return 0.0
    horizontal = _runs(mask)
    vertical = _runs(mask.T).T
    widths = 1 / np.hypot(1 / horizontal, 1 / vertical)
    # Downweight junctions, where both run lengths tend to overestimate width.
    return float(np.quantile(widths[mask], 0.435))


def _neighbors(a):
    # Caller pads beyond the maximum filter radius.
    steps = [(-1, 0), (-1, 1), (0, 1), (1, 1),
             (1, 0), (1, -1), (0, -1), (-1, -1)]
    return [np.roll(a, step, (0, 1)) for step in steps]


def _skeleton(mask):
    """Zhang-Suen thinning, with a conservative iteration limit."""
    core = mask.copy()
    for _ in range(32):
        count = core.sum()
        for phase in (0, 1):
            z = _neighbors(core)
            degree = sum(z)
            transitions = sum(~a & b for a, b in zip(z, z[1:] + z[:1]))
            n, e, s, w = z[::2]
            if phase:
                safe = ~(n & e & w) & ~(n & s & w)
            else:
                safe = ~(n & e & s) & ~(e & s & w)
            core[(degree >= 2) & (degree <= 6) & (transitions == 1) & safe] = False
        if count == core.sum():
            break
    return core


def normalize(mask, target=5.8):
    """Return a white-on-black L mask with a 9 px transparent buffer per side."""
    padded = ImageOps.expand(mask.convert("L"), 9)
    delta = target - pen_width(padded)
    base = np.asarray(padded, dtype=float) / 255
    out = base.copy()
    operation = np.maximum if delta > 0 else np.minimum
    remaining = abs(delta)
    for _ in range(7):
        if remaining < 0.2:
            break
        z = _neighbors(out)
        cross = operation.reduce(z[::2] + [out])
        square = operation.reduce(z + [out])
        out += (0.55 * cross + 0.45 * square - out) * min(1, remaining / 2.15)
        remaining -= 2.15
    if delta < -0.2:
        core = _skeleton(base > 0.5)
        protected = np.logical_or.reduce(_neighbors(core) + [core])
        out = np.maximum(out, np.minimum(base, protected))
    return Image.fromarray(np.rint(out * 255).astype("uint8"))
