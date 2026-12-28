"""Puts lines that were traced on a flat picture of a segment into the scan. They come from the fibers.json of atlas-fiber-2D."""
import hashlib
import json
import os

import numpy as np
import tifffile
import torch
from scipy.ndimage import uniform_filter
from scipy.signal import fftconvolve

from .flat import sample
from .surface import PX, steps, unit

ATLAS = 'atlas-fiber-2D by Qual, https://github.com/Qualzz/atlas-fiber-2D, MIT'
MAKERS = dict(vc3d='vc_render_tifxyz', mitos='mitos.py flat', atlas='predict.py --tifxyz', stated='the pixels a node you gave')
EVERY = 38.4        # um between two points of a line
TEAR = 5            # a step in the scan so many times longer than in the picture is a tear of the grid


def read(path):
    """fibers.json: size of the picture, the lines as (number, score, spans of x y), who traced them, settings."""
    wrong = f'{path} is not a fibers.json of atlas-fiber-2D'
    try:
        with open(path) as f:
            d = json.load(f)
    except FileNotFoundError:
        raise SystemExit(f'There is no file {path}.')
    except (ValueError, OSError):
        raise SystemExit(f'{wrong}, it can not be read as JSON.')
    try:
        size = tuple(int(v) for v in d['flatten_size_px'])
        F = [(int(f['id']), float(f['score']), [np.array([p[:2] for p in s['points']], float) for s in f['spans']]) for f in d['fibers']]
        w, h = size
    except (KeyError, TypeError, ValueError, IndexError):
        raise SystemExit(f'{wrong}, that has flatten_size_px and fibers with a score and spans of points.')
    F = [(n, q, [s for s in spans if s.ndim == 2 and len(s)]) for n, q, spans in F]
    F = [f for f in F if f[2]]
    if not F:
        raise SystemExit(f'{path} holds no line.')
    P = np.concatenate([s for f in F for s in f[2]])
    if not np.isfinite(P).all() or (P < -1).any() or (P > np.array(size)).any():
        raise SystemExit(f'{path} has points outside of its own picture of {w} x {h} pixels.')
    who = str(d.get('model') or 'unknown')
    return dict(size=size, lines=F, by=ATLAS if 'atlas-fiber-2d' in who.lower() else who, settings=d.get('settings') or {}, path=path)


class Layout:
    """Where the pixels of a picture lie on the grid of a tifxyz: column = (x + X) / P, for the rows the same.
    SWAP: the picture has the columns of the tifxyz as its rows. ROTATE and FLIP as vc_render_tifxyz takes them."""

    def __init__(self, by, p, off, size, swap=False, rotate=0, flip=-1):
        self.by, self.p, self.off, self.size = by, np.array(p, float), np.array(off, float), size
        self.swap, self.rotate, self.flip = swap, rotate, flip

    def upright(self, x, y):
        """Pixels of the picture before it was turned and mirrored"""
        w, h = self.size
        if self.flip in (1, 2):
            x = w - 1 - x
        if self.flip in (0, 2):
            y = h - 1 - y
        if self.rotate == 90:
            x, y = h - 1 - y, x
        elif self.rotate == 180:
            x, y = w - 1 - x, h - 1 - y
        elif self.rotate == 270:
            x, y = y, w - 1 - x
        return x, y

    def nodes(self, xy):
        """Rows and columns of the grid at the places XY of the picture"""
        x, y = self.upright(xy[..., 0], xy[..., 1])
        c, r = (x + self.off[0]) / self.p[0], (y + self.off[1]) / self.p[1]
        return (c, r) if self.swap else (r, c)


def middle_out(p, n, size):
    """The offset of VC3D: the middle of the picture lies on the middle of the grid, which has N / 2 nodes on each side."""
    return .5 + (n * p - size) / 2


def ways(size, s, settings):
    """All ways in which a picture of this size can show the whole grid: [(layout, whether the scale is a usual one)]"""
    (w, h), (R, C) = size, s.ok.shape
    sx, sy = s.scale if s.scale and len(s.scale) == 2 and min(s.scale) > 0 else (1., 1.)
    out = []

    def add(by, lo, hi, off):
        """LO .. HI: how many pixels a voxel of level 0 can have"""
        if lo > hi:
            return
        near = 2. ** np.round(np.log2((lo + hi) / 2))
        usual = lo <= near <= hi
        p = (near if usual else (lo + hi) / 2) / np.array([sx, sy])
        out.append((Layout(by, p, off(p), size), usual))

    # vc_render_tifxyz: nodes x P pixels, rounded, its smaller copies rounded up
    e = 1e-6
    add('vc3d', max((w - 1 - e) * sx / C, (h - 1 - e) * sy / R), min((w + .5 + e) * sx / C, (h + .5 + e) * sy / R),
        lambda p: (middle_out(p[0], C, w), middle_out(p[1], R, h)))
    if 'level' in settings:         # its own renderer: 1 + (nodes - 1) x P pixels, rounded down
        p = np.array([settings['step_override']] * 2 if settings.get('step_override') else
                     [1 / (v * 2 ** settings['level']) for v in (sx, sy)], float)
        if tuple(1 + np.floor((np.array([C, R]) - 1) * p + e).astype(int)) == size:
            return [(Layout('atlas', p, (0, 0), size), True)]
    elif min(R, C) > 1:
        add('atlas', max((w - 1 - e) * sx / (C - 1), (h - 1 - e) * sy / (R - 1)),
            min((w - 2 * e) * sx / (C - 1), (h - 2 * e) * sy / (R - 1)), lambda p: (0, 0))
    up, (fr, fc) = steps(s.G, s.ok, s.um)
    n = [len(np.arange(0, v - 1 + 1e-6, f)) - 1 for v, f in zip((C, R) if up else (R, C), (fr, fc))]
    if (n[1] * PX, n[0] * PX) == size:
        out.append((Layout('mitos', (PX / fc, PX / fr), (0, 0), size, swap=up), True))
    return out


def layout(doc, s, by='auto', p=None, off=None, rotate=0, flip=-1):
    """How the picture of a fibers.json lies on the segment S, from its size or as it is told"""
    size, (R, C) = doc['size'], s.ok.shape
    upright = size[::-1] if rotate in (90, 270) else size
    usual = 1 / np.array(s.scale) if s.scale and len(s.scale) == 2 and min(s.scale) > 0 else None
    tell = '' if usual is None else f' (vc_render_tifxyz --scale 1 gives {usual[0]:g} at -g 0 and {usual[0] / 4:g} at -g 2)'
    help_ = f'Say how it was made with --px-per-node{tell}, and with --offset for a cropped one.'
    near = [np.take(s.ok, range(1, n), a) & np.take(s.ok, range(n - 1), a) for a, n in ((1, C), (0, R))]
    if min(R, C) < 2 or not (near[0].any() and near[1].any()):
        raise SystemExit(f'{s.name} is too small, it has no nodes beside each other.')
    if p is not None:
        if len(p) > 2 or not (np.isfinite(p).all() and min(p) > 0 and np.isfinite(off or 0).all()):
            raise SystemExit('--px-per-node takes one number over 0, or two of them for x and y.')
        p, off = np.array([p[0], p[-1]], float), np.array(off or (0, 0), float)
        if by == 'vc3d':
            off = off + [middle_out(q, n, round(n * q)) for q, n in zip(p, (C, R))]
        l = Layout('stated' if by == 'auto' else by, p, off, upright)
        lo, hi = off / p, (np.array(upright) - 1 + off) / p
        if (lo < -1).any() or (hi > np.array([C, R])).any():
            raise SystemExit(f'With {p[0]:g} pixels a node the picture of {size[0]} x {size[1]} pixels lies on columns {lo[0]:.0f} to '
                             f'{hi[0]:.0f} and rows {lo[1]:.0f} to {hi[1]:.0f}, the segment has {C} x {R} nodes.')
    else:
        if off is not None:
            raise SystemExit(f'--offset is for a cropped picture and needs --px-per-node as well{tell}.')
        found = [(l, u) for l, u in ways(upright, s, doc['settings']) if by in ('auto', l.by)]
        found = [l for l, u in found if u] or [l for l, u in found]
        if not found:
            turned = '' if rotate in (90, 270) or not ways(size[::-1], s, {}) else ' It would fit turned by 90 degrees (--rotate).'
            raise SystemExit(f'A picture of {size[0]} x {size[1]} pixels does not show the whole segment {s.name} with its {C} x {R} '
                             f'nodes.{turned} {help_}')
        if len(found) > 1:
            raise SystemExit(f'The size of the picture fits {" and ".join(MAKERS[l.by] for l in found)}. Say which with --made-by.')
        l = found[0]
    l.size, l.rotate, l.flip = size, rotate, flip
    gap = np.array([np.median(np.linalg.norm(np.diff(s.G, axis=a)[k], axis=1)) for a, k in zip((1, 0), near)]) * s.um
    l.um = float((gap / (l.p[::-1] if l.swap else l.p)).mean())
    return l


def scan_places(s, r, c, depth=0.):
    """Places in the scan at rows R and columns C of the grid, DEPTH um outside of the sheet, and a mark where the sheet is."""
    (R, C), inside = s.ok.shape, (r >= -1e-6) & (r <= s.ok.shape[0] - 1 + 1e-6) & (c >= -1e-6) & (c <= s.ok.shape[1] - 1 + 1e-6)
    i, j = np.clip(np.floor(r).astype(int), 0, R - 2), np.clip(np.floor(c).astype(int), 0, C - 2)
    a, b = np.clip(r - i, 0, 1), np.clip(c - j, 0, 1)
    X, N, good = 0., 0., inside
    for w, di, dj in (((1 - a) * (1 - b), 0, 0), ((1 - a) * b, 0, 1), (a * (1 - b), 1, 0), (a * b, 1, 1)):
        ok = s.ok[i + di, j + dj]
        good = good & (ok | (w < 1e-6))
        X = X + np.where(ok[..., None], s.G[i + di, j + dj], 0) * w[..., None]
        N = N + s.n[i + di, j + dj] * w[..., None]
    return X + unit(N) * (depth / s.um), good


NOTHING = dict(mm=0., lines=0, short=0, short_mm=0., other=0)


def lines(doc, s, l, depth=0., least=5., join=True, family='both'):
    """The lines of a fibers.json in the scan, cut where the segment has no node or tears and, if not JOIN, at the links.
    -> fibres for the store, and what was left out: mm over missing nodes, lines cut there, short pieces, their mm, and
    lines of the other family"""
    out, lost = [], dict(NOTHING)
    for no, score, spans in doc['lines']:
        p, last = np.concatenate(spans), np.cumsum([len(q) for q in spans])[:-1]
        d = np.linalg.norm(np.diff(p, axis=0), axis=1)
        a = np.r_[0, np.cumsum(d)]
        if a[-1] <= 0:
            continue
        q = np.linspace(0, a[-1], int(np.ceil(a[-1] * l.um / EVERY)) + 1)
        one = np.r_[True, d > 0]        # np.interp needs places that differ
        xy = np.stack([np.interp(q, a[one], p[one, k]) for k in (0, 1)], -1)
        X, good = scan_places(s, *l.nodes(xy), depth)
        step = (q[1] - q[0]) * l.um / 1000
        way = np.linalg.norm(np.diff(X, axis=0), axis=1) * s.um / 1000
        cut = ~good[1:] | ~good[:-1] | (way > TEAR * step)
        gaps = np.array([(a[k - 1], a[k]) for k in last]).reshape(-1, 2)
        over = ((q[:-1, None] + 1e-9 >= gaps[:, 0]) & (q[1:, None] - 1e-9 <= gaps[:, 1])).any(1) if len(gaps) else np.zeros(len(way), bool)
        if not join:
            cut |= over
        missing = int((cut & ~over).sum()) if not join else int(cut.sum())
        lost['mm'] += missing * step
        lost['lines'] += missing > 0
        k = np.flatnonzero(~cut)
        for m, run in enumerate(np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else []):
            seen = np.flatnonzero(~over[run])
            if not len(seen):
                continue
            run = run[seen[0]:seen[-1] + 1]         # a piece doesn't begin or end in the middle of a link
            e, mm = np.r_[run, run[-1] + 1], float(way[run].sum())
            if mm < least:
                lost['short'] += 1
                lost['short_mm'] += mm
                continue
            P, on = X[e], over[run]
            kind = 'V' if abs(P[-1, 2] - P[0, 2]) * s.um / 1000 >= mm / 2 else 'H'      # as VC3D tells them apart
            if family not in ('both', kind):
                lost['other'] += 1
                continue
            source = dict(model_only=True, made_with=doc['by'], method='traced on a flat picture, put into the scan by mitos',
                          segment=s.name, line=no, score=round(score, 4), links=int(np.diff(np.r_[False, on]).sum() + 1) // 2,
                          linked_mm=round(float(way[run][on].sum()), 2), depth_um=float(depth))
            name = f'{s.name}_{"atlas2D" if doc["by"] == ATLAS else "line"}_{no:05d}' + (f'_{m + 1}' if m else '')
            out.append(dict(P=P.astype(np.float32), turn=np.full(len(P), s.turn if s.turn is not None else 0), mm=mm, score=score,
                            name=name, family=kind, source=source, xy=xy[e]))
    return out, lost


def files(path, sheets):
    """{turn: fibers.json}: the file itself for one segment, for a folder of turns NAME/fibers.json or NAME.json in the folder PATH"""
    if len(sheets) == 1:
        t = next(iter(sheets))
        inside = [f'{path}/fibers.json'] if os.path.isdir(path) else []
        if not inside or os.path.exists(inside[0]):
            return {t: (inside or [path])[0]}
    elif not os.path.isdir(path):
        raise SystemExit(f'There are {len(sheets)} segments but one fibers.json. Give the segment it was made from, or a folder with '
                         'NAME/fibers.json for every one of them.')
    out = {}
    for t, s in sheets.items():
        for name in (os.path.basename(os.path.abspath(s.folder)), s.name):
            for f in (f'{path}/{name}/fibers.json', f'{path}/{name}.json'):
                if t not in out and os.path.exists(f):
                    out[t] = f
    if not out:
        raise SystemExit(f'{path} has no NAME/fibers.json or NAME.json for {next(iter(sheets.values())).name}' + (
            ' or any other segment.' if len(sheets) > 1 else '.'))
    return out


def load_picture(path, doc):
    """The picture itself. Its hash stands in fibers.json, so another one is noticed."""
    try:
        if path.lower().endswith(('.tif', '.tiff')):
            A = tifffile.imread(path)
        else:
            from PIL import Image
            A = np.asarray(Image.open(path))
    except Exception as e:
        raise SystemExit(f'{path} can not be read as a picture ({e}).')
    if A.shape != doc['size'][::-1]:
        raise SystemExit(f'{path} has {" x ".join(map(str, A.shape[::-1]))} pixels, {doc["path"]} was made from a grey picture of '
                         f'{doc["size"][0]} x {doc["size"][1]}.')
    told = doc['settings'].get('image_sha256')
    if told and hashlib.sha256(A.astype(A.dtype.newbyteorder('='), copy=False).tobytes()).hexdigest() != told:
        raise SystemExit(f'{path} is not the picture {doc["path"]} was made from.')
    return A


def between(A, x, y, size=1):
    """Values of a picture between its pixels, 0 outside. SIZE: pixels that are taken together, for a finer picture than needed"""
    top, left = max(int(y.min()) - size - 1, 0), max(int(x.min()) - size - 1, 0)
    A = np.pad(A[top:max(int(y.max()) + size + 2, 0), left:max(int(x.max()) + size + 2, 0)].astype(np.float32), 1)
    A = uniform_filter(A, size) if size > 1 else A
    x, y = np.clip(x - left + 1, 0, A.shape[1] - 1.001), np.clip(y - top + 1, 0, A.shape[0] - 1.001)
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    a, b = y - i, x - j
    return (1 - a) * ((1 - b) * A[i, j] + b * A[i, j + 1]) + a * ((1 - b) * A[i + 1, j] + b * A[i + 1, j + 1])


def alike(T, S):
    """How well the small picture T agrees with S (1 is the same) at every place where it fits into it, 0 is nothing there"""
    m = (T > 0).astype(np.float64)
    n = max(m.sum(), 1)
    t = (T - (T * m).sum() / n) * m
    over = lambda a, b: fftconvolve(a, b[::-1, ::-1], mode='valid')
    spread = np.maximum(over(S * S, m) - over(S, m) ** 2 / n, 0) * (t * t).sum()
    return over(S, t) / np.sqrt(np.maximum(spread, 1e-3 * n * n))


def compare(A, s, l, scan, fibres, depth=0., n=12, half=40, reach=64):
    """Lays the picture A over the scan at N places on the lines. -> how well they agree there (1 is the same), the shift
    in pixels (before turning and mirroring) at which they agree best and how well, and the same for the depth in um"""
    f = 9.6 / l.um                      # pixels of the picture in one step of 9.6 um
    lot, mm, maps, deep = np.random.default_rng(0), np.array([v['mm'] for v in fibres]), [], []
    layers, mid = np.arange(-6, 7), (slice(reach, -reach),) * 2
    u = np.arange(-half - reach, half + reach + 1) * f
    for i in lot.choice(len(fibres), n, p=mm / mm.sum()):
        x0, y0 = fibres[i]['xy'][lot.integers(len(fibres[i]['xy']))]
        x, y = np.meshgrid(x0 + u, y0 + u)
        r, c = l.nodes(np.stack([x, y], -1))
        P, good = scan_places(s, r, c, depth)
        q, out = scan.place(P), (scan_places(s, r, c, depth + 9.6)[0] - P) / scan.f
        near = np.concatenate([(q + out * k)[good] for k in (-7, 0, 7)])
        T = np.where(good[mid], between(A, x[mid], y[mid], max(round(f), 1)), 0)
        if (T > 0).mean() < .3:
            continue
        lo, hi = np.floor(near.min(0)[::-1]).astype(int) - 1, np.ceil(near.max(0)[::-1]).astype(int) + 2
        box = torch.from_numpy(scan.box(lo, hi, scan.touched(near, 2)))
        value = lambda p, ok: np.where(ok, sample(box, torch.from_numpy(np.where(ok[..., None], p - lo[::-1], 0))).numpy(), 0)
        maps.append(alike(T, value(q, good)))
        deep.append([alike(T, value(q[mid] + out[mid] * k, good[mid]))[0, 0] for k in layers])
    if not maps:
        raise SystemExit('The picture is empty where its lines are.')
    M, D = np.mean(maps, 0), np.mean(deep, 0)
    y, x = (np.array(np.unravel_index(M.argmax(), M.shape)) - reach) * f
    a, b = l.upright(0., 0.), l.upright(x, y)
    return dict(n=len(maps), here=float(M[reach, reach]), best=float(M.max()), shift=(b[0] - a[0], b[1] - a[1]),
                depth=float(depth + 9.6 * layers[D.argmax()]), depth_best=float(D.max()))
