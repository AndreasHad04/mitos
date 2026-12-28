"""All fibres of a sheet, and one fibre from one place."""
import numpy as np
import torch

from .flat import Flat
from .follow import GAP, MM, Follower, Strip, contrast
from .surface import PX, NODE, at, project, unit
from scipy.ndimage import gaussian_filter1d

STOP, SEED, EVERY = .35, .6, 192    # chance under which a line ends, chance of a start, profiles between starts
FAINT, CLEAR, SHORT = .05, .2, 3.   # contrast under which a line is cut, mean contrast of a line, mm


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


def arm(q, papyrus):
    """Last good profile of one arm: before the first 1.5 mm with a mean chance under STOP."""
    q = np.where(papyrus > .15, q, 0)
    c = np.r_[0, np.cumsum(q)]
    low = np.flatnonzero((c[GAP:] - c[:-GAP]) / GAP < STOP)
    e = low[0] if len(low) else len(q) - 1
    while e > 0 and q[e] < STOP:
        e -= 1
    return int(e)


def clear(c):
    """Stretches of a line on which a fibre stands out: (first, last + 1)"""
    n, bad, out, a, i = len(c), c < FAINT, [], 0, 0
    while i < n:
        if not bad[i]:
            i += 1
            continue
        j = i
        while j < n and bad[j]:
            j += 1
        if j - i > GAP or j == n:
            if i > a:
                out.append((a, i))
            a = j
        i = j
    if a < n:
        out.append((a, n))
    return [(x, y) for x, y in out if y - x >= int(SHORT / MM) and c[x:y].mean() >= CLEAR]


def runs(mask):
    k = np.flatnonzero(mask)
    return [r for r in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(r)]


def lines(strip, net):
    """Every fibre of one sheet: starts in columns 5 to 15 mm apart, followed both ways, cut where the chance or the
    contrast is lost, stretches that lie on a line that is there already are dropped. Lines may run on for up to 5 mm on
    the sheet that follows. -> dict of flat lists, line i is first[i] .. first[i + 1]"""
    fo, n, H, ext, dev = Follower(strip, net), strip.n, strip.H, strip.ext, strip.dev
    have, L = np.full((n, H), -1, np.int32), []
    far = list(range(ext + min(EVERY // 2, strip.nw // 2), ext + strip.nw, EVERY))
    rest = [k for k in range(ext + 16, ext + strip.nw, 64) if min(abs(k - e) for e in far) > 20]
    for columns in (far, rest):
        K0, Y0 = [], []
        for k in columns:
            y, _ = starts(fo, k)
            y = y[[bool((have[k, max(int(v) - 7, 0):int(v) + 8] < 0).all()) for v in y]] if len(y) else y
            K0.append(np.full(len(y), k)), Y0.append(y)
        K0, Y0 = np.concatenate(K0 or [[]]).astype(np.int64), np.concatenate(Y0 or [[]])
        if not len(K0):
            continue
        m, arms = len(K0), {}
        full = [np.full((m, n), np.nan, np.float32)] + [np.zeros((m, n), np.float32) for _ in range(3)]
        for way in (1, -1):
            room = (n - 1 - K0) if way > 0 else K0
            got = fo.follow(torch.from_numpy(K0).to(dev), torch.from_numpy(Y0).float().to(dev),
                            torch.full((m,), way, device=dev), max(int(room.max()) // 16 * 16, 16), stop=STOP)
            got, reach = [v.cpu().numpy() for v in got], fo.reach.cpu().numpy()
            arms[way] = np.zeros(m, int)
            for i, k in enumerate(K0):
                e = min(int(reach[i]), int(room[i])) + 1
                to = slice(k, k + e) if way > 0 else slice(k - e + 1, k + 1)
                for a, v in zip(full, got):
                    a[i, to] = v[i, :e][::way]
                arms[way][i] = arm(got[1][i, :e], got[2][i, :e])
        kk, found = torch.arange(n, device=dev)[None, :, None], []
        get = lambda r, z: strip.value(kk, r, z)
        con = np.concatenate([contrast(get, torch.from_numpy(np.nan_to_num(full[0][a:a + 200], nan=-1e3)).to(dev),
                                       torch.round(torch.from_numpy(full[3][a:a + 200]).to(dev) / 3).clamp(-2, 2).long()
                                       ).cpu().numpy() for a in range(0, m, 200)])
        for i, k in enumerate(K0):
            a, b = int(k) - arms[-1][i], min(int(k) + arms[1][i], n - 1)
            for x, y in clear(con[i, a:b + 1]):
                ks = np.arange(a + x, a + y)
                found.append((ks, *(v[i, ks] for v in full), con[i, ks]))
        for ks, y, q, pap, z, c in sorted(found, key=lambda f: -f[2].sum()):
            r = np.clip(np.round(y).astype(int), 4, H - 5)
            hit = np.stack([have[ks, r + d] for d in range(-3, 4)]).max(0) >= 0
            c0, taken = np.r_[0, np.cumsum(hit)], np.zeros(len(ks), bool)
            for b in np.flatnonzero(c0[10:] - c0[:-10] >= 9) if len(ks) >= 10 else ():
                taken[b:b + 10] = True      # on another line for more than .7 mm
            for run in runs(~taken):
                if len(run) * MM < SHORT:
                    continue
                s = slice(run[0], run[-1] + 1)
                L.append(dict(k=ks[s] - ext, y=y[s], q=q[s], z=z[s], c=c[s]))
                for d in range(-3, 4):
                    h = have[ks[s], r[s] + d]
                    have[ks[s], r[s] + d] = np.where(h < 0, len(L) - 1, h)
    out = {k: np.concatenate([l[k] for l in L]) if L else np.zeros(0) for k in 'kyqzc'}
    return dict(first=np.r_[0, np.cumsum([len(l['k']) for l in L])].astype(int), size=np.array([strip.nw, H, ext]), **out)


def cut_unsure(l, least, short=26):
    """Lines cut where the mean chance over 1.5 mm falls under LEAST, pieces of 2 mm stay."""
    f, q, keep = l['first'], l['q'].astype(np.float64), []
    for i in range(len(f) - 1):
        todo = [(int(f[i]), int(f[i + 1]))]
        while todo:
            a, b = todo.pop()
            if b - a < short:
                continue
            c = np.r_[0, np.cumsum(q[a:b])]
            m = (c[GAP:] - c[:-GAP]) / GAP
            if m.min() >= least:
                keep.append((a, b))
                continue
            j = int(m.argmin())
            low = np.flatnonzero(q[a + j:a + j + GAP] < least)
            todo += [(a, a + j + int(low[0])), (a + j + int(low[-1]) + 1, b)]
    keep.sort()
    k = np.concatenate([np.arange(a, b) for a, b in keep]) if keep else np.zeros(0, int)
    return dict(first=np.r_[0, np.cumsum([b - a for a, b in keep])].astype(int), size=l['size'], **{c: l[c][k] for c in 'kyqzc'})


def pairs(L, joins):
    """Lines that run on past the end of their turn along a line of the next one: {(t, i): (next turn, line)}"""
    on, back = {}, set()
    for t in L:
        v, j = t + joins.way, joins.J.get(t)
        if v not in L or j is None:
            continue
        nw = L[t]['size'][0]
        f, k, y = (L[t][c] for c in ('first', 'k', 'y'))
        own = np.repeat(np.arange(len(L[v]['first']) - 1), np.diff(L[v]['first']))
        o = np.argsort(L[v]['k'], kind='stable')
        ks, ys, own, found = L[v]['k'][o], L[v]['y'][o], own[o], []
        for i in range(len(f) - 1):
            kk, yy = k[f[i]:f[i + 1]], y[f[i]:f[i + 1]]
            X, Y = (np.interp(yy / PX, np.arange(len(j[a])), j[a]) for a in (0, 1))
            m = (kk - X >= 0) & (kk >= nw - 6)
            if kk[-1] < nw + 8 or m.sum() < 16:
                continue
            hit = {}
            for kq, yq in zip(np.round((kk - X)[m]).astype(int), (yy + Y * PX)[m]):
                a, b = np.searchsorted(ks, kq), np.searchsorted(ks, kq, side='right')
                if b > a:
                    d = np.abs(ys[a:b] - yq)
                    if d.min() < 5:
                        hit.setdefault(int(own[a + d.argmin()]), []).append(1)
            if hit:
                b = max(hit, key=lambda e: len(hit[e]))
                found.append((len(hit[b]) / m.sum(), len(hit[b]), i, b))
        for share, many, i, b in sorted(found, reverse=True):
            if share >= .6 and many >= 16 and (t, i) not in on and (v, b) not in back:
                on[t, i] = (v, b)
                back.add((v, b))
    return on, back


def in_scan(s, y, k, z):
    """Rows and profiles of a sheet, and depths in layers, as places in the scan."""
    r, c = np.clip(y / PX, 0, s.G.shape[0] - 1.001), np.clip(k, 0, s.G.shape[1] - 1.001)
    p, good = at(s.G, s.ok, r, c)
    n = unit(at(s.n, s.ok, r, c)[0])
    return p + n * (gaussian_filter1d(z.astype(np.float64), 4, mode='nearest') * 9.6 / s.um)[:, None], good


def join(L, sheets, joins, sure=.85, least=5.):
    """The lines of all sheets as fibres in the scan, over the ends of the turns where one goes on in the next."""
    L = {t: cut_unsure(l, sure) if sure else l for t, l in L.items()}
    on, back = pairs(L, joins) if joins else ({}, set())
    way, um = (joins.way if joins else 1), next(iter(sheets.values())).um
    chains = [(t, i) for t in sorted(L, reverse=way < 0) for i in range(len(L[t]['first']) - 1) if (t, i) not in back]
    out = []
    for start in chains:        # grows on the way: what lies behind a step of more than 1.7 mm is a fibre of its own
        at_, part, end = start, [], None
        while at_ is not None:
            t, i = at_
            l, s = L[t], sheets[t]
            q = np.arange(l['first'][i], l['first'][i + 1])
            p, good = in_scan(s, l['y'][q], l['k'][q].astype(float), l['z'][q])
            e = np.flatnonzero(good & (l['k'][q] >= 0) & (l['k'][q] <= l['size'][0] - .01))
            if len(e) and end is not None and np.linalg.norm(p[e[0]] - end) * um > 1680:
                chains.append(at_)
                break
            if len(e):
                end = p[e[-1]]
                part.append((p[e], np.full(len(e), t), l['y'][q][e], l['k'][q][e] * PX, l['z'][q][e], l['q'][q][e]))
            at_ = on.get(at_)
        if not part:
            continue
        P, T, r, c, z, q = (np.concatenate(v) for v in zip(*part))
        far = np.flatnonzero(np.linalg.norm(np.diff(P, axis=0), axis=1) * um > 1680) + 1
        for no, w in enumerate(np.split(np.arange(len(P)), far)):
            if len(w) < 8:
                continue
            f = fibre(P[w], T[w], q[w], um, f'{sheets[T[w[0]]].name}_{start[1]:05d}' + (f'_{no}' if no else ''))
            if f['mm'] >= least:
                f['rcz'] = np.stack([r[w], c[w], z[w]], 1)     # where it runs on the sheets, in pixels and layers
                out.append(f)
    return out


def fibre(P, T, q, um, name):
    low = np.convolve(q, np.ones(min(GAP, len(q))) / min(GAP, len(q)), 'valid').min()
    return dict(P=P.astype(np.float32), turn=T, q=q, name=name, low=float(low), mean=float(q.mean()),
                mm=float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum() * um / 1000))


def outside(s, scan, net, dev):
    """Turns the normals of a small piece to the side on which the net sees fibres better. -> chances (now, other way)"""
    r, c = (int(v) for v in np.median(np.argwhere(s.ok), axis=0))
    piece = s.crop(max(r - 32, 0), r + 33, max(c - 64, 0), c + 65)
    seen = []
    for _ in (0, 1):
        f = Flat(piece, scan, dev).whole()
        fo = Follower(Strip(0, lambda t: (f.A, f.S, f.D), ext=0), net)
        q = [starts(fo, k)[1] for k in range(16, max(f.n - 8, 17), 16)]
        seen.append(float(sum(v.sum() for v in q)))
        piece.n = -piece.n
    if seen[1] > seen[0]:
        s.n = -s.n
    return seen


def one(sheets, joins, scan, net, dev, place, mm=40., sure=.85):
    """The fibre at one place, followed MM both ways. Only what the net has to see is read from the scan."""
    best = None
    for t, s in sheets.items():
        q, r, c, d, side = project(place[None], s, 600.)
        if len(q) and (best is None or abs(d[0]) + side[0] < best[0]):
            best = (abs(d[0]) + side[0], t, r[0] * PX, c[0], d[0])
    if best is None:
        raise SystemExit('The place lies more than .6 mm away from the segment.')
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
