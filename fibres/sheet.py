"""One fibre from one place, for tracing by hand."""
import numpy as np
import torch
from scipy.ndimage import gaussian_filter1d

from .flat import Flat
from .follow import GAP, MM, Follower, Strip, contrast
from .surface import PX, at, project, unit

SEED = .6      # chance of a start


def starts(fo, k, rows=None):
    """Where fibres run at profile K: rows and how sure. Asked at every sixth row, answers that agree count once."""
    s, dev = fo.strip, fo.dev
    y = torch.arange(6, s.H - 6, 6, device=dev).float() if rows is None else rows
    y = y[s.D[k][y.long()] > 100]
    if not len(y):
        return np.zeros(0), np.zeros(0)
    n, J = len(y), torch.arange(-48, 48, device=dev)
    alone = torch.zeros((n, 96), dtype=torch.bool, device=dev)
    alone[:, 48] = True
    sl, fo.shift = torch.zeros(n, device=dev), torch.zeros(n, dtype=torch.long, device=dev)
    near, mid, j = torch.arange(-3, 4, device=dev), slice(42, 55), J[42:55].float()
    for _ in range(3):
        lp, dp = fo.look(k + J[None].expand(n, -1), y[:, None] + sl[:, None] * J[None], alone)
        p = lp.exp()
        a = p.argmax(2)
        w = p.gather(2, (a[:, :, None] + near).clamp(0, 95)).sum(2)[:, mid]
        m, W = a[:, mid].float() - 48, w.sum(1).clamp(min=1e-3)
        jm, ym = (w * j).sum(1) / W, (w * m).sum(1) / W
        b = (w * (j - jm[:, None]) * (m - ym[:, None])).sum(1) / (w * (j - jm[:, None]) ** 2).sum(1).clamp(min=1e-3)
        off = ym - b * jm
        y, sl = y + off.clamp(-12, 12), (sl + b).clamp(-1.5, 1.5)
        z = (dp.gather(2, a[:, :, None])[:, mid, 0] * w).sum(1) / W
        fo.shift = torch.round(z / 3).clamp(-2, 2).long()
    jj = torch.arange(-20, 21, device=dev)
    kk = (k + jj).clamp(0, s.n - 1)[None, :, None]
    con = contrast(lambda r, z: s.value(kk, r, z), y[:, None] + sl[:, None] * jj[None], fo.shift[:, None])[:, 20]
    rough = (m - off[:, None] - b[:, None] * j).abs().mean(1)
    y, q, rough, con = (v.cpu().numpy() for v in (y, w.mean(1), rough, con))
    out = []
    for i in np.argsort(-q):
        if q[i] >= SEED and rough[i] <= 2.5 and con[i] >= .15 and 8 < y[i] < s.H - 8:
            if all(abs(y[i] - e[0]) > 7 for e in out):
                out.append((y[i], q[i]))
    out.sort()
    return np.array([e[0] for e in out]), np.array([e[1] for e in out])



def in_scan(s, y, k, z):
    """Rows and profiles of a sheet, and depths in layers, as places in the scan."""
    r, c = np.clip(y / PX, 0, s.G.shape[0] - 1.001), np.clip(k, 0, s.G.shape[1] - 1.001)
    p, good = at(s.G, s.ok, r, c)
    n = unit(at(s.n, s.ok, r, c)[0])
    return p + n * (gaussian_filter1d(z.astype(np.float64), 4, mode='nearest') * 9.6 / s.um)[:, None], good



def fibre(P, T, q, um, name):
    low = np.convolve(q, np.ones(min(GAP, len(q))) / min(GAP, len(q)), 'valid').min()
    return dict(P=P.astype(np.float32), turn=T, q=q, name=name, low=float(low), mean=float(q.mean()),
                mm=float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum() * um / 1000))


def nearest(sheets, place):
    """The sheet a place lies on: (um away, turn, pixel row, profile, um along the normal)"""
    found = []
    for t, s in sheets.items():
        q, r, c, d, side = project(place[None], s, 600.)
        if len(q):
            found.append((abs(d[0]) + side[0], t, r[0] * PX, c[0], d[0]))
    return min(found) if found else None


def one(sheets, joins, scan, net, dev, place, mm=40., sure=.85):
    """The fibre at one place, followed MM both ways. Only what the net has to see is read from the scan."""
    best = nearest(sheets, place)
    if best is None:
        raise SystemExit('The place lies more than .6 mm away from the segment.' + (
            ' Read as x y z it lies on it, so type it the other way round (z y x).' if nearest(sheets, place[::-1]) else ''))
    _, t, row, k, depth = best
    s, far = sheets[t], int(mm / MM) + 16
    ext = far + 60 if joins and (k < far + 60 or k > s.ok.shape[1] - far - 60) else 0
    flat, done = {}, set()

    def load(v):
        if v not in sheets:
            return None
        if v not in flat:
            flat[v] = Flat(sheets[v], scan, dev, edge=12)
        return flat[v].A, flat[v].S, flat[v].D

    def lay(ks, ys, parts):
        """Lays flat what is not yet there round a way, in tiles of 16 x 32 nodes. -> was anything missing"""
        new = {}
        for v, X, Y in parts:
            rows = np.arange(len(X))
            c = ks - np.interp(ys / PX, rows, np.asarray(X))
            r = ys + np.interp(ys / PX, rows, np.asarray(Y)) * PX
            n, H = sheets[v].ok.shape[1] - 1, (sheets[v].ok.shape[0] - 1) * PX
            for d in (-80, 0, 80):
                g = (c >= 0) & (c < n) & (r + d >= 0) & (r + d < H)
                for i, j in {*zip((r[g] + d).astype(int) // 128, c[g].astype(int) // 32)}:
                    if (v, i, j) not in done:
                        done.add((v, i, j))
                        new.setdefault((v, j), []).append(i)
        for (v, j), i in sorted(new.items()):
            load(v)
            flat[v].fill(min(i) * 16, max(i) * 16 + 16, j * 32, j * 32 + 32)
        return bool(new)

    ways, y0, found = {w: (np.arange(0, 60), np.full(60, row)) for w in (1, -1)}, row, True
    parts, size = [(t, np.zeros(2), np.zeros(2))], 32
    while True:
        missing = [lay(k + w * a, y, parts) for w, (a, y) in ways.items()]
        if size == 32 and not flat[t].A.any():
            raise SystemExit('The scan is empty at this place. Is it the scan the segment was made on?')
        strip = Strip(t, load, joins, ext)
        parts, fo = strip.parts, Follower(strip, net)
        k0 = int(round(k)) + ext
        if size == 32:
            near = starts(fo, k0, torch.arange(max(row - 30, 6), min(row + 31, strip.H - 7), 3, device=dev).float())[0]
            found = len(near) > 0
            y0 = float(near[np.abs(near - row).argmin()]) if found else row
        got = {}
        for w in (1, -1):
            room = (strip.n - 1 - k0) if w > 0 else k0
            Y, Q, G, Z = (v[0].cpu().numpy() for v in fo.follow(
                torch.tensor([k0], device=dev), torch.tensor([y0], device=dev).float(), torch.tensor([w], device=dev),
                max(min(size, room) // 16 * 16, 16)))
            q = np.where(G > .15, Q, 0)[:min(room, int(mm / MM)) + 1]
            c = np.r_[0, np.cumsum(q)]
            low = np.flatnonzero((c[GAP:] - c[:-GAP]) / GAP < sure)
            end = int(low[0]) if len(low) else len(q) - 1
            while end > 0 and q[end] < sure:
                end -= 1
            got[w] = dict(Y=Y[:end + 1], Q=Q[:end + 1], Z=Z[:end + 1], end=end, lost=bool(len(low)),
                          at=float((c[GAP:] - c[:-GAP])[low[0]] / GAP) if len(low) else None)
            a = np.arange(0, min(len(Y) + 60, far))
            slope = (Y[-1] - Y[max(len(Y) - 14, 0)]) / min(len(Y) - 1, 13)
            ways[w] = (a, np.r_[Y, Y[-1] + slope * np.arange(1, 61)][:len(a)])
        if size >= far or all(g['lost'] for g in got.values()):
            break
        size += 48
    # both arms in one, in the scan
    ks = np.r_[k0 - np.arange(got[-1]['end'], 0, -1), k0 + np.arange(got[1]['end'] + 1)] - ext
    Y, Q, Z = (np.r_[got[-1][c][:0:-1], got[1][c]] for c in 'YQZ')
    turn = strip.turn[torch.from_numpy(ks + ext).to(dev), torch.from_numpy(np.round(Y)).long().clamp(0, strip.H - 1).to(dev)].cpu().numpy()
    P, good = np.zeros((len(ks), 3)), np.zeros(len(ks), bool)
    for v, X, U in parts:
        m, rows = turn == v, np.arange(len(X))
        if m.any():
            c = ks[m] - np.interp(Y[m] / PX, rows, np.asarray(X))
            r = Y[m] + np.interp(Y[m] / PX, rows, np.asarray(U)) * PX
            P[m], good[m] = in_scan(sheets[v], r, c, Z[m])
    f = fibre(P[good], turn[good], Q[good], s.um, f'{s.name}_fibre')
    f.update(found=found, off=abs(y0 - row) * 9.6, depth=float(depth), start=t,
             arms=[dict(mm=got[w]['end'] * MM, lost=got[w]['lost'], at=got[w]['at']) for w in (-1, 1)])
    return f
