"""Experimental paired handwriting adaptation. Requires optional PyTorch."""
import random

import numpy as np
from PIL import Image, ImageFilter
import torch
from torch import nn
import torch.nn.functional as F

from .glyphs import load
from .style import crop, fit, han, square, template


def grid(n):
    axis = torch.linspace(-1, 1, n)
    y, x = torch.meshgrid(axis, axis, indexing="ij")
    return torch.stack([x, y], 0).unsqueeze(0)


def batch(masks):
    return torch.from_numpy(np.stack([np.asarray(square(m)) for m in masks])).float()[:, None]/255


class LocalWarp(nn.Module):
    """Predict a smooth 2D displacement, keeping the source ink as a prior."""
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(3, 16, 5, 2, 2), nn.SiLU(),
            nn.Conv2d(16, 24, 3, 2, 1), nn.SiLU(),
            nn.Conv2d(24, 24, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(24, 16, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(16, 2, 3, 1, 1),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)

    def displacement(self, x, coords):
        return self.net(torch.cat([x, coords], 1))

    def forward(self, x, high=None):
        coords = grid(48).expand(x.size(0), -1, -1, -1)
        field = .19 * self.displacement(x, coords).tanh()
        ink = x if high is None else high
        size = ink.shape[-1]
        delta = F.interpolate(field, size=size, mode="bicubic", align_corners=True)
        pos = (grid(size)+delta).permute(0, 2, 3, 1)
        return F.grid_sample(ink, pos, align_corners=True), field


def similarity(x, y, k):
    def blurred(z):
        for _ in range(2):
            z = F.avg_pool2d(z, k, 1, k//2)
        return z.flatten(1)
    return F.cosine_similarity(blurred(x), blurred(y)).mean()


def train_net(table, font, steps=160, seed=42):
    torch.manual_seed(seed)
    net = LocalWarp()
    opt = torch.optim.AdamW(net.parameters(), lr=.003)
    chars = [c for c in table if han(c)]
    if not chars:
        raise ValueError("No Han glyphs")
    src = batch([template(font, c) for c in chars])
    targets = [batch([load(p) for p in table[c]]) for c in chars]
    rng = random.Random(seed)
    for step in range(steps):
        ids = rng.sample(range(len(chars)), min(16, len(chars)))
        goal = torch.stack([rng.choice(targets[i]) for i in ids])
        pred, flow = net(src[ids])
        loss = objective(pred, goal, flow)
        opt.zero_grad()
        loss.backward()
        opt.step()
    return net.eval()


@torch.no_grad()
def generate(net, base):
    canvas = Image.new("L", (128, 128))
    m = fit(base)
    canvas.paste(m, ((128-m.width)//2, (128-m.height)//2))
    high = torch.from_numpy(np.array(canvas)).float()[None, None]/255
    pred, _ = net(batch([base]), high)
    im = Image.fromarray((pred[0, 0]*255).round().byte().numpy())
    return crop(Image.blend(im, im.filter(ImageFilter.MaxFilter(3)), .34))


def objective(pred, goal, flow):
    rough = sum(flow.diff(dim=d).square().mean() for d in (2, 3))
    return (1 - .65*similarity(pred, goal, 5) - .35*similarity(pred, goal, 3)
            + .6*flow.square().mean() + 3*rough)


class ReferenceWarp(LocalWarp):
    """Estimate a spatial style code from aligned pairs, then warp unseen ink."""
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(4, 16, 5, 2, 2), nn.SiLU(),
            nn.Conv2d(16, 24, 3, 2, 1), nn.SiLU(),
            nn.Conv2d(24, 24, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(24, 8, 3, 1, 1),
        )
        self.net = nn.Sequential(
            nn.Conv2d(11, 32, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(32, 24, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(24, 16, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(16, 2, 3, 1, 1),
        )

    def encode(self, src, target):
        xy = grid(48).expand(len(src), -1, -1, -1)
        return self.encoder(torch.cat([src, target, xy], 1)).mean(0, keepdim=True)

    def displacement(self, x, coords):
        small = F.avg_pool2d(torch.cat([x, coords], 1), 4)
        return self.net(torch.cat([small, self.code.expand(len(x), -1, -1, -1)], 1))

    @torch.no_grad()
    def adapt(self, table, font):
        chars = [c for c in table if han(c)]
        src = batch([template(font, c) for c in chars])
        target = torch.stack([batch([load(p) for p in table[c]]).mean(0) for c in chars])
        self.code = self.encode(src, target)
        return self.eval()


def pretrain(font, styles, chars, steps=700, seed=42):
    torch.manual_seed(seed)
    rng = random.Random(seed)
    net = ReferenceWarp()
    opt = torch.optim.AdamW(net.parameters(), lr=.002)
    src = batch([template(font, c) for c in chars])
    banks = [batch([template(style, c) for c in chars]) for style in styles]
    for step in range(steps):
        ids = rng.sample(range(len(chars)), 24)
        source, target = src[ids], rng.choice(banks)[ids]
        # Shared augmentation for all references and queries in one episode.
        mat = torch.eye(2, 3)
        mat[:, :2] += torch.empty(2, 2).uniform_(-.16, .16)
        coords = F.affine_grid(mat[None].expand(len(ids), -1, -1), target.shape, align_corners=True)
        target = F.grid_sample(target, coords, align_corners=True)
        net.code = net.encode(source[:8], target[:8])
        pred, flow = net(source[8:])
        loss = objective(pred, target[8:], flow)
        opt.zero_grad()
        loss.backward()
        opt.step()
    return net.eval()
