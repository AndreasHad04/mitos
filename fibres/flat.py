"""Lays a sheet flat out of the scan and makes the profiles the net looks at: every 8 pixels along the sheet a line of
pixels up the scroll, at twelve depths round the surface."""
import functools

import numpy as np
import torch
import torch.nn.functional as F

from .surface import PX

DEPTHS = [range(a, a + 3) for a in range(-18, 18, 3)]       # layers of 9.6 um, three together, outwards plus
SIDE = 32                                                   # pixels and nodes are done in tiles of 32 x 32 nodes


def blur(X, s, axis):
    r = max(int(np.ceil(3 * s)), 1)
    x = torch.arange(-r, r + 1, device=X.device).float()
    k = torch.exp(-x * x / (2 * s * s))
    k = (k / k.sum())[None, None]
    Y = X if axis == 1 else X.T
    out = torch.empty_like(Y)
    for a in range(0, len(Y), 2048):
        out[a:a + 2048] = F.conv1d(Y[a:a + 2048, None], k, padding=r)[:, 0]
    return out if axis == 1 else out.T.contiguous()


def wide(X, s):
    """A slow blur both ways, on a picture eight times smaller."""
    Y = F.avg_pool2d(X[None, None], PX, ceil_mode=True, count_include_pad=False)[0, 0]
    Y = blur(blur(Y, s / PX, 0), s / PX, 1)
    return F.interpolate(Y[None, None], size=X.shape, mode='bilinear', align_corners=False)[0, 0]


def finer(A, dev):
    """Nodes to pixels, straight between them."""
    A = torch.from_numpy(A).to(dev).float()
    f = torch.arange(PX, device=dev) / PX
    R = (A[:-1, None] * (1 - f)[None, :, None, None] + A[1:, None] * f[None, :, None, None]).flatten(0, 1)
    return (R[:, :-1, None] * (1 - f)[None, None, :, None] + R[:, 1:, None] * f[None, None, :, None]).flatten(1, 2)


def sample(box, p):
    """Values of the box z y x at the places p (x y z, inside it)."""
    q = torch.floor(p)
    f = p - q
    q = q.long()
    (d, h, w), V = box.shape, box.reshape(-1)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    i = (z * h + y) * w + x
    a, b, c = f[..., 0], f[..., 1], f[..., 2]
    out = 0
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                weight = (a if dx else 1 - a) * (b if dy else 1 - b) * (c if dz else 1 - c)
                out = out + V[i + (dz * h + dy) * w + dx].float() * weight
    return out


def picture(sheet, scan, r0, r1, c0, c1, dev, depths=DEPTHS):
    """The flat sheet between nodes r0 .. r1 and c0 .. c1: depths x rows x columns of pixels, 0 where nothing is."""
    x = scan.place(sheet.G[r0:r1 + 1, c0:c1 + 1])
    n, ok = sheet.n[r0:r1 + 1, c0:c1 + 1], sheet.ok[r0:r1 + 1, c0:c1 + 1]
    out = torch.zeros((len(depths), (r1 - r0) * PX, (c1 - c0) * PX), dtype=torch.uint8, device=dev)
    off = torch.tensor([l for d in depths for l in d], device=dev).float() * scan.pixel
    far = float(off.abs().max()) + 2
    todo = []
    for i in range(0, r1 - r0, SIDE):
        for j in range(0, c1 - c0, SIDE):
            here = slice(i, min(i + SIDE, r1 - r0) + 1), slice(j, min(j + SIDE, c1 - c0) + 1)
            o = ok[here]
            whole = o[:-1, :-1] & o[1:, :-1] & o[:-1, 1:] & o[1:, 1:]
            if whole.any():
                q, v = x[here][o], n[here][o]
                need = scan.touched(np.concatenate([q + v * l for l in np.linspace(-far, far, 7)]), PX * scan.pixel)
                todo.append((here, whole, np.floor(q.min(0) - far)[::-1].astype(int), np.ceil(q.max(0) + far)[::-1].astype(int) + 1, need))
    for m, (here, whole, lo, hi, need) in enumerate(todo):
        for later in todo[m + 1:m + 6]:
            scan.ask(later[4])
        box = torch.from_numpy(scan.box(lo, hi, need)).to(dev)
        o = torch.from_numpy(whole).to(dev).repeat_interleave(PX, 0).repeat_interleave(PX, 1)
        p = finer(x[here] - lo[::-1].astype(np.float32), dev)[o]
        v = finer(n[here], dev)[o]
        v = v / v.norm(dim=1, keepdim=True).clamp(min=1e-6)
        g = sample(box, p[:, None] + v[:, None] * off[None, :, None]).reshape(len(p), len(depths), -1).mean(2)
        a, b = torch.nonzero(o, as_tuple=True)
        out[:, a + here[0].start * PX, b + here[1].start * PX] = g.round().clamp(1, 255).to(torch.uint8).T
    return out


def profiles(P):
    """From the picture: A (slow changes up the scroll taken away, in units of the common spread / 32), S (grey, a little
    smoothed), both depths x profiles x rows, and D (share of papyrus, profiles x rows)."""
    M = (P[len(P) // 2] > 0).float()
    m = blur(M, 8., 1)[:, ::PX]
    under, near = blur(M, 12., 0).clamp(min=.05), wide(M, 60.).clamp(min=.02)

    def flat(h):
        x = P[h].float()
        return (x - blur(x * M, 12., 0) / under) * M

    spread = sum(wide(flat(h) ** 2, 60.) / near for h in range(2, 10))
    spread = (spread / 8).sqrt().clamp(min=2.)
    A, S = [], []
    for h in range(len(P)):
        y = blur((flat(h) / spread).clamp(-4, 4), 8., 1)[:, ::PX] / m.clamp(min=.3)
        A.append((y * 32).round().clamp(-127, 127).to(torch.int8).T)
        g = blur(blur(P[h].float() * M, 8., 1)[:, ::PX] / m.clamp(min=.3), 2., 0)
        S.append(g.round().clamp(0, 255).to(torch.uint8).T)
    return torch.stack(A), torch.stack(S), (m.T * 255).round().to(torch.uint8)


@functools.lru_cache(None)
def room(dev):
    """GB that were free on the card at the start, more than enough for everything else."""
    return torch.cuda.mem_get_info(dev)[0] / 2 ** 30 if dev.type == 'cuda' else 1e9


class Flat:
    """The profiles of one sheet, filled in where they are needed."""

    def __init__(self, sheet, scan, dev, edge=32):
        self.sheet, self.scan, self.dev, self.edge = sheet, scan, dev, edge
        rows, cols = sheet.ok.shape
        self.H, self.n = (rows - 1) * PX, cols - 1
        self.A = torch.zeros((12, self.n, self.H), dtype=torch.int8, device=dev)
        self.S = torch.zeros((12, self.n, self.H), dtype=torch.uint8, device=dev)
        self.D = torch.zeros((self.n, self.H), dtype=torch.uint8, device=dev)

    def fill(self, r0, r1, c0, c1):
        """Nodes r0 .. r1, c0 .. c1. The spread is taken from a border of EDGE nodes round it as well."""
        (rows, cols), e = self.sheet.ok.shape, self.edge
        r0, r1, c0, c1 = max(r0, 0), min(r1, rows - 1), max(c0, 0), min(c1, cols - 1)
        if r1 <= r0 or c1 <= c0:
            return
        a, b, c, d = max(r0 - e, 0), min(r1 + e, rows - 1), max(c0 - e, 0), min(c1 + e, cols - 1)
        A, S, D = profiles(picture(self.sheet, self.scan, a, b, c, d, self.dev))
        k, y = slice(c0 - c, c1 - c), slice((r0 - a) * PX, (r1 - a) * PX)
        to = slice(c0, c1), slice(r0 * PX, r1 * PX)
        self.A[:, to[0], to[1]], self.S[:, to[0], to[1]], self.D[to] = A[:, k, y], S[:, k, y], D[k, y]

    def whole(self, step=None):
        """All of it, in strips of STEP nodes along the sheet. A small card gets them in pieces."""
        step = step or max(min(512, 4000000 // max(self.H * PX, 1)), 64)
        high = self.H if room(self.dev) > 13 else 256
        for c in range(0, self.n, step):
            for r in range(0, self.H // PX, high):
                self.fill(r, r + high, c, c + step)
        return self
