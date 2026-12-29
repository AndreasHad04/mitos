"""Flat sheets (tifxyz): reading, spacing, normals, places on them, and where one turn goes on in the next."""
import json
import os
import re

import numpy as np
import tifffile
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial import cKDTree

NODE = 76.8     # um between two nodes
PX = 8          # pixels between two nodes


def unit(v):
    length = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(length > 0, length, 1)


class Sheet:
    """G: rows x columns x (x y z) in voxels of level 0. ok: where the sheet is. n: unit normals that point out of the scroll."""

    def __init__(self, G, ok, um, name, turn):
        self.G, self.ok, self.um, self.name, self.turn = G, ok, um, name, turn
        self.n, self.sure_side = normals(G, ok)

    def crop(self, r0, r1, c0, c1):
        s = object.__new__(Sheet)
        s.G, s.ok, s.n = (v[r0:r1, c0:c1] for v in (self.G, self.ok, self.n))
        s.um, s.name, s.turn, s.sure_side = self.um, self.name, self.turn, self.sure_side
        return s

    @property
    def cm2(self):
        whole = self.ok[:-1, :-1] & self.ok[1:, :-1] & self.ok[:-1, 1:] & self.ok[1:, 1:]
        a, b = self.G[1:, :-1] - self.G[:-1, :-1], self.G[:-1, 1:] - self.G[:-1, :-1]
        return float(np.linalg.norm(np.cross(a[whole], b[whole]), axis=1).sum()) * self.um ** 2 / 1e8


def normals(G, ok):
    """Normals from the neighbours of every node, one sided at a border. For a sheet that goes round the scroll they are
    turned outwards, for a small piece the side has to be found otherwise (second value False)."""
    X = np.where(ok[..., None], G, np.nan)
    d = []
    for ax in (0, 1):
        p = np.pad(X, [(1, 1) if a == ax else (0, 0) for a in range(3)], constant_values=np.nan)
        q = np.moveaxis(p, ax, 0)
        u, v = np.moveaxis(q[2:], 0, ax), np.moveaxis(q[:-2], 0, ax)
        d.append(np.where(np.isfinite(u), u, X) - np.where(np.isfinite(v), v, X))
    n = np.nan_to_num(unit(np.cross(*d))).astype(np.float32)
    rows = np.flatnonzero(ok.any(1))
    middle = np.stack([np.nanmedian(X[rows, :, a], axis=1) for a in (0, 1)], 1)
    middle = np.stack([np.interp(np.arange(len(G)), rows, middle[:, a]) for a in (0, 1)], 1)
    away = G[..., :2] - middle[:, None]
    n *= np.float32(np.sign((away * n[..., :2])[ok].sum()) or 1)
    facing = (unit(away[ok]) * n[ok][:, :2]).sum(1).mean()      # near 0 on a small piece, its own middle tells nothing
    return n, bool(facing > .5)


def regrid(G, ok, fr, fc):
    """The grid with a node every FR rows and FC columns of the old one."""
    r, c = np.arange(0, G.shape[0] - 1 + 1e-6, fr), np.arange(0, G.shape[1] - 1 + 1e-6, fc)
    i, j = (np.minimum(np.floor(v).astype(int), n - 2) for v, n in zip((r, c), G.shape))
    a, b = (r - i)[:, None], (c - j)[None]
    out, good, G0 = 0, True, np.where(ok[..., None], G, 0)
    for w, di, dj in (((1 - a) * (1 - b), 0, 0), ((1 - a) * b, 0, 1), (a * (1 - b), 1, 0), (a * b, 1, 1)):
        at_ = np.ix_(i + di, j + dj)
        good = good & (ok[at_] | (w < 1e-4))
        out = out + G0[at_] * w[..., None]
    return out.astype(np.float32), good


def raw(folder):
    """A tifxyz as it stands: places of the nodes, where there is one, and what meta.json says."""
    meta = {}
    if os.path.exists(f'{folder}/meta.json'):
        with open(f'{folder}/meta.json') as f:
            meta = json.load(f)
    try:
        G = np.stack([tifffile.imread(f'{folder}/{c}.tif') for c in 'xyz'], -1).astype(np.float32)
    except Exception as e:
        raise SystemExit(f'{folder}: x.tif, y.tif and z.tif can not be read ({e}).')
    ok = np.isfinite(G).all(-1) & (G > 0).all(-1)
    if os.path.exists(f'{folder}/mask.tif'):        # may be finer than the grid, VC3D sometimes keeps a picture on a second page
        mask, (rows, cols) = np.squeeze(tifffile.imread(f'{folder}/mask.tif', key=0)), ok.shape
        if mask.ndim == 2 and mask.shape[0] % rows == 0 and mask.shape[1] % cols == 0 and mask.size:
            full = mask >= (255 if mask.max() >= 255 else 1)
            ok &= full.reshape(rows, mask.shape[0] // rows, cols, mask.shape[1] // cols).all((1, 3))
    if not ok.any():
        raise SystemExit(f'{folder} has no node with a place.')
    return G, ok, meta


def steps(G, ok, um):
    """Whether the columns of a tifxyz run up the scroll, and the way from node to node of ours (rows, columns) in nodes of
    the tifxyz, rows being what runs up the scroll."""
    gap = []
    for ax in (0, 1):
        d = np.diff(G, axis=ax)
        both = np.take(ok, range(1, ok.shape[ax]), ax) & np.take(ok, range(ok.shape[ax] - 1), ax)
        gap.append((np.median(np.linalg.norm(d[both], axis=1)) * um, np.median(np.abs(unit(d[both])[:, 2]))))
    up = bool(gap[1][1] > gap[0][1])
    step = [NODE / g[0] for g in (gap[::-1] if up else gap)]
    # 64 voxels: exactly halved
    return up, [v if abs(s / v - 1) < .04 else s for s, v in ((s, 2. ** round(np.log2(s))) for s in step)]


def read(folder, um, turn=None, fine=True):
    """A tifxyz as a sheet with a node every 76.8 um, columns running round the scroll. Not FINE: with its own nodes."""
    G, ok, meta = raw(folder)
    if fine:
        up, step = steps(G, ok, um)
        if up:
            G, ok = G.swapaxes(0, 1), ok.T
        if step != [1., 1.]:
            G, ok = regrid(G, ok, *step)
    if turn is None:
        found = re.search(r'_t(\d+)', os.path.basename(folder.rstrip('/')))
        turn = meta.get('turn', int(found[1]) if found else None)
    name = str(meta.get('name') or meta.get('uuid') or '')
    own = os.path.basename(os.path.abspath(folder))
    if name in ('', 'out', 'output_tifxyz') or re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', name):
        name = own
    on = re.search(r'-on-(\d{14})-', own)                # the team's meshes say so in the name of the folder
    s = Sheet(G, ok, um, re.sub(r'[^\w.-]', '_', name), turn)
    s.folder, s.scale, s.volume = folder, meta.get('scale'), str(meta.get('volume') or (on[1] if on else ''))
    return s


def folders(path):
    """The folder itself when it is a tifxyz, else all tifxyz in it."""
    if not os.path.isdir(path):
        raise SystemExit(f'There is no folder {path}.')
    if os.path.exists(f'{path}/x.tif'):
        return [path]
    found = sorted(f'{path}/{d}' for d in os.listdir(path) if os.path.exists(f'{path}/{d}/x.tif'))
    if not found:
        raise SystemExit(f'No tifxyz (x.tif, y.tif, z.tif) in {path}.')
    return found


def voxel(path):
    """Size of a voxel of level 0 as the segment gives it, None when it does not."""
    f = f'{folders(path)[0]}/meta.json'
    if not os.path.exists(f):
        return None
    with open(f) as f:
        return json.load(f).get('voxel_um')


def load(path, um, middle=None, fine=True):
    """{number of the turn: sheet}. middle: x y of the middle of the scan."""
    found, out = folders(path), {}
    for i, d in enumerate(found):
        s = read(d, um, None, fine)
        t = s.turn if s.turn is not None and s.turn not in out else i
        out[t] = s
    sides(list(out.values()), middle)
    return dict(sorted(out.items()))


def sides(sheets, scan=None):
    """Turns that can't tell their outside by themselves (shreds of the outermost ones) take the middle of the scroll from the
    others. Small pieces alone take the middle of the scan. Where a piece doesn't face it, the way it bends has to do."""
    known = [s for s in sheets if s.sure_side]
    if len(known) == len(sheets) or not known and scan is None:
        return
    if known:
        rows = np.concatenate([[np.median(s.G[r][s.ok[r]], axis=0) for r in np.flatnonzero(s.ok.sum(1) > 20)] for s in known])
        edge = np.linspace(rows[:, 2].min(), rows[:, 2].max(), 41)
        k = np.clip(np.digitize(rows[:, 2], edge) - 1, 0, 39)
        middle = np.array([np.median(rows[k == i], axis=0) for i in range(40) if (k == i).any()])
    else:
        middle = np.array([[*scan, 0.]])
    least = .3 if known else .5
    for s in sheets:
        if not s.sure_side:
            p, n = s.G[s.ok], s.n[s.ok]
            away = np.stack([p[:, a] - np.interp(p[:, 2], middle[:, 2], middle[:, a]) for a in (0, 1)], 1)
            facing = (unit(away) * n[:, :2]).sum(1).mean()
            s.sure_side = bool(abs(facing) > least)
            if known or s.sure_side:
                s.n = s.n * np.float32(np.sign(facing) or 1)


def at(A, ok, r, c):
    """Values of the node grid A between nodes, and a mark where all four corners stand."""
    i = np.clip(np.floor(r).astype(int), 0, A.shape[0] - 2)
    j = np.clip(np.floor(c).astype(int), 0, A.shape[1] - 2)
    a, b = (r - i)[:, None], (c - j)[:, None]
    v = ((1 - a) * (1 - b) * A[i, j] + (1 - a) * b * A[i, j + 1]
         + a * (1 - b) * A[i + 1, j] + a * b * A[i + 1, j + 1])
    return v, ok[i, j] & ok[i, j + 1] & ok[i + 1, j] & ok[i + 1, j + 1]


def project(P, s, reach, tree=None, rc=None):
    """Points P onto a sheet, REACH in um: which of them, row and column (nodes), way along the normal and to the side in um."""
    if tree is None:
        rc = np.argwhere(s.ok)
        tree = cKDTree(s.G[s.ok])
    G, ok = s.G, s.ok
    dist, k = tree.query(P, distance_upper_bound=reach / s.um)
    q = np.flatnonzero(np.isfinite(dist))
    if not len(q):
        return q, *(np.zeros(0),) * 4
    r, c, X = rc[k[q], 0].astype(float), rc[k[q], 1].astype(float), P[q]
    top, right = G.shape[0] - 1.001, G.shape[1] - 1.001
    for _ in range(6):
        x = at(G, ok, r, c)[0]
        u = at(G, ok, np.minimum(r + .5, top), c)[0] - at(G, ok, np.maximum(r - .5, 0), c)[0]
        v = at(G, ok, r, np.minimum(c + .5, right))[0] - at(G, ok, r, np.maximum(c - .5, 0))[0]
        w = X - x
        a, b, e = (u * u).sum(1), (v * v).sum(1), (u * v).sum(1)
        f, h = (w * u).sum(1), (w * v).sum(1)
        det = np.maximum(a * b - e * e, 1e-3)
        r = np.clip(r + np.clip((f * b - h * e) / det, -1, 1), 0, top)
        c = np.clip(c + np.clip((h * a - f * e) / det, -1, 1), 0, right)
    x, good = at(G, ok, r, c)
    N, w = unit(at(s.n, ok, r, c)[0]), X - x
    d = (w * N).sum(1)
    side = np.linalg.norm(w - d[:, None] * N, axis=1)
    return q[good], r[good], c[good], d[good] * s.um, side[good] * s.um


class Joins:
    """Where the end of every turn lies on the turn that follows. J[t]: by row the offset in columns and rows."""

    def __init__(self, sheets):
        self.J, self.way, T, seen = {}, 1, sorted(sheets), {}
        found = {(t, e): self.meet(sheets[t], sheets[e], seen) for t in T for e in (t - 1, t + 1) if e in sheets}
        if not found:
            return
        near = lambda v: np.mean(np.abs(np.nan_to_num(v[:, 3], nan=1e3)) < 40)
        back, on = (np.mean([near(v) for (t, e), v in found.items() if e == t + w] or [0]) for w in (-1, 1))
        self.way = -1 if back > on else 1
        for (t, e), v in found.items():
            if e == t + self.way:
                j = self.smooth(v)
                if j is not None:
                    self.J[t] = j

    @staticmethod
    def meet(a, b, seen):
        """The last node of every row of A on the first columns of B."""
        if id(b) not in seen:
            first = np.where(b.ok.any(1), b.ok.argmax(1), 10 ** 6)
            rc = np.argwhere(b.ok)
            m = rc[:, 1] < first[rc[:, 0]] + 60
            seen[id(b)] = (cKDTree(b.G[b.ok][m]), rc[m], first)
        tree, rc, first = seen[id(b)]
        last = np.where(a.ok.any(1), a.ok.shape[1] - 1 - a.ok[:, ::-1].argmax(1), -1)
        out = np.full((len(last), 6), np.nan, np.float32)
        out[:, 0] = last
        i = np.flatnonzero(last >= 0)
        q, r, c, d, side = project(a.G[i, last[i]], b, 480., tree, rc)
        k = side < 144
        q, r, c, d, side = (v[k] for v in (q, r, c, d, side))
        out[i[q], 1:] = np.stack([r, c, d, side, first[np.clip(np.round(r).astype(int), 0, len(first) - 1)]], 1)
        return out

    @staticmethod
    def smooth(v):
        """Column on the next turn = column - X, row there = row + Y."""
        i = np.arange(len(v))
        ok = np.isfinite(v[:, 1]) & (np.abs(np.nan_to_num(v[:, 3], nan=1e3)) < 60)
        if ok.sum() < 30:
            return None
        edge = v[:, 2] <= v[:, 5] + .01
        out = []
        for q in (v[:, 0] + np.where(edge, v[:, 4] / NODE, 0) - v[:, 2], v[:, 1] - i):
            j, w = i[ok], q[ok]
            g = np.abs(w - median_filter(w, 41, mode='nearest')) < 3
            e = median_filter(np.interp(i, j[g], w[g]), 21, mode='nearest')
            out.append(gaussian_filter1d(e, 6, mode='nearest').astype(np.float32))
        return out
