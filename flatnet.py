"""The net that sees 17 layers of the scan at once (the sheet itself and eight layers of 9.6 um on either side), its maps of
a whole sheet, and the lines drawn from them, joined over the ends of turns.

The body of the net and the line drawer (splines.py) are those of atlas-fiber-2D by Qual, MIT licence, see
LICENSE_atlas-fiber-2D."""
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.ndimage import map_coordinates, uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import splines                                              # noqa: E402

PX = 8          # pixels of 9.6 um from node to node of a sheet
LAYER = 9.6     # um from layer to layer
MADE = 'MITOS flat net, https://github.com/AndreasHad04/mitos'


def conv(a, b, k=3, stride=1, act=True, groups=1):
    m = [nn.Conv2d(a, b, k, stride, k // 2, bias=False, groups=groups), nn.BatchNorm2d(b, eps=1e-4)]
    return nn.Sequential(*m, nn.SiLU(inplace=True)) if act else nn.Sequential(*m)


class Residual(nn.Module):
    def __init__(self, c, k=3):
        super().__init__()
        if k == 3:
            self.block = nn.Sequential(conv(c, c), conv(c, c, act=False))
        else:
            self.block = nn.Sequential(conv(c, c, k, groups=c), conv(c, 2 * c, 1), conv(2 * c, c, 1, act=False))
        self.act = nn.SiLU(inplace=True)

    def forward(self, x):
        return self.act(x + self.block(x))


class Decoder(nn.Module):
    def __init__(self, a, c):
        super().__init__()
        self.proj = conv(a, c, 1)
        self.fuse = nn.Sequential(conv(2 * c, c), Residual(c))

    def forward(self, x, skip):
        up = F.interpolate(self.proj(x), size=skip.shape[-2:], mode='bilinear', align_corners=False)
        return self.fuse(torch.cat([up, skip], 1))


class Net(nn.Module):
    """Many layers in, nine maps out: middle of a fibre, its band, width, direction (2), way to the middle (2), gap, and
    how many layers outside of the sheet the fibre lies."""

    def __init__(self, layers=17, base=40):
        super().__init__()
        w = [base * k for k in (1, 2, 3, 5, 7)]
        self.layers = layers
        self.stem = nn.Sequential(conv(layers, 2 * base, 5, 2), conv(2 * base, base), Residual(base))
        self.down = nn.ModuleList()
        for i in range(4):
            more = [Residual(w[i + 1], 7), Residual(w[i + 1], 7)] if i else []
            self.down.append(nn.Sequential(conv(w[i], w[i + 1], 3, 2), Residual(w[i + 1]), *more))
        self.up = nn.ModuleList(Decoder(w[i + 1], w[i]) for i in (3, 2, 1, 0))
        self.head = nn.Sequential(conv(base, base), nn.Conv2d(base, 36, 1), nn.PixelShuffle(2))

    def forward(self, x):
        h = [self.stem(x)]
        for d in self.down:
            h.append(d(h[-1]))
        y = h.pop()
        for u, skip in zip(self.up, reversed(h)):
            y = u(y, skip)
        return self.head(y)[:, :, :x.shape[-2], :x.shape[-1]].float()


def load(path, dev):
    if not os.path.exists(path):
        raise SystemExit(f'There are no weights at {path}.')
    from safetensors import safe_open
    with safe_open(path, framework='pt', device='cpu') as f:
        meta = f.metadata()
        weights = {k: f.get_tensor(k) for k in f.keys()}
    net = Net(**json.loads(meta['config']))
    net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in weights.items()})
    info = json.loads(meta['info'])
    net.settings, net.many = info['settings'], info['many']
    return net.eval().to(dev, memory_format=torch.channels_last)


def contrast(A, win=448, step=224):
    """The 2nd and the 98th percentile of the grey round every pixel, from windows of 4.3 mm, straight lines between them.
    A: some layers x rows x columns, 0 where nothing is. Empty windows take the mean of those beside them."""
    h, w = A.shape[1:]
    s, dev = 4, A.device
    X = A[:, ::s, ::s].float()
    k, t = win // s, step // s
    tall, wide = max(k, X.shape[1]), max(k, X.shape[2])
    nh, nw = -(-(tall - k) // t) + 1, -(-(wide - k) // t) + 1
    X = F.pad(X, (0, (nw - 1) * t + k - X.shape[2], 0, (nh - 1) * t + k - X.shape[1]))
    O, W = torch.zeros((2, nh, nw), device=dev), torch.zeros((nh, nw), device=dev)
    for i in range(nh):
        u = X[:, i * t:i * t + k].unfold(2, k, t).permute(2, 0, 1, 3).reshape(nw, -1)[:, ::3]
        u = torch.where(u > 0, u, torch.nan)
        O[:, i] = torch.nanquantile(u, torch.tensor([.02, .98], device=dev), dim=1).nan_to_num()
        W[i] = ((~u.isnan()).sum(1) > 300).float()
    O, W = (O * W)[None], W[None, None]
    for _ in range(60):
        if (W > 0).all():
            break
        a, b = (F.avg_pool2d(F.pad(v, (1,) * 4), 3, 1) for v in (O, W))
        new = (W == 0) & (b > 0)
        O, W = torch.where(new, a / b.clamp(min=1e-6), O), torch.where(new, 1., W)

    def between(n, size):
        x = ((torch.arange(n, device=dev).float() - win / 2) / step).clamp(0, size - 1)
        i = x.long().clamp(max=max(size - 2, 0))
        return i, (i + 1).clamp(max=size - 1), x - i

    r0, r1, fr = between(h, nh)
    c0, c1, fc = between(w, nw)
    fr, fc = fr[:, None], fc[None]
    return [(P[r0][:, c0] * (1 - fr) + P[r1][:, c0] * fr) * (1 - fc) + (P[r0][:, c1] * (1 - fr) + P[r1][:, c1] * fr) * fc
            for P in O[0]]


@torch.no_grad()
def look(net, A, tile=768, halo=128, rows=None):
    """A: layers x rows x columns of grey, 0 where nothing is -> the nine maps as numbers from 0 to 255, the last one says
    where papyrus is. ROWS: only from here to there."""
    L, h, w = A.shape
    first, last = rows or (0, h)
    dev, here = A.device, A[L // 2] > 0
    low, high = contrast(A[max(L // 2 - 3, 0):L // 2 + 4:2])
    middle, gain = (high + low) / 2, 2 / (high - low).clamp(min=18.)
    out = torch.zeros((9, last - first, w), dtype=torch.uint8, device=dev)
    tall, wide = (-(-n // -(-n // (tile - 2 * halo))) for n in (last - first, w))
    for y in range(first, last, tall):
        for x in range(0, w, wide):
            y1, x1 = min(y + tall, last), min(x + wide, w)
            if not here[y:y1, x:x1].any():
                continue
            top, left = max(y - halo, 0), max(x - halo, 0)
            box = slice(top, min(y1 + halo, h)), slice(left, min(x1 + halo, w))
            X = ((A[:, box[0], box[1]].float() - middle[box]) * gain[box]).clamp(-1.48, 1.48)
            X = torch.where(here[box][None], X, -1.5)[None]
            more = -X.shape[3] % 32, -X.shape[2] % 32
            X = F.pad(X, (0, more[0], 0, more[1]), mode='reflect' if max(more) < min(X.shape[2:]) else 'replicate')
            with torch.autocast(dev.type, torch.float16, enabled=dev.type == 'cuda'):
                p = net(X.contiguous(memory_format=torch.channels_last))[0]
            p = p[:, y - top:y1 - top, x - left:x1 - left]
            angle = torch.remainder(torch.atan2(p[4], p[3]) * .5, np.pi)
            q = torch.stack([p[0].sigmoid() * 255, p[1].sigmoid() * 255, 60. * p[2].clamp(-1.6, 1.3).exp(),
                             angle * (255 / np.pi), p[5] * 60 + 128, p[6] * 60 + 128, p[7].sigmoid() * 255,
                             p[8] * 32 + 128, here[y:y1, x:x1] * 255.]).round().clamp(0, 255).to(torch.uint8)
            q[:6] *= here[y:y1, x:x1]
            out[:, y - first:y1 - first, x:x1] = q
    return out


def maps(net, sheet, scan, picture, dev, depth=0., tile=768, step=252, halo=56):
    """The maps of a whole sheet. Its flat picture is made and looked at in bands of STEP rows of nodes with HALO more on
    both sides, so that the memory doesn't grow with the sheet."""
    R, C = (n - 1 for n in sheet.ok.shape)
    depths = [[k - net.layers // 2 + depth / LAYER] for k in range(net.layers)]
    out = np.zeros((9, R * PX, C * PX), np.uint8)
    A, top, end, spent = None, 0, 0, 0.
    for r in range(0, R, step):
        lo, hi = max(r - halo, 0), min(r + step + halo, R)
        parts = [] if A is None else [A[:, (lo - top) * PX:]]
        if hi > end:
            parts.append(picture(sheet, scan, end, hi, 0, C, dev, depths))
        A, top, end = torch.cat(parts, 1), lo, hi
        t = time.time()
        stop = min(r + step, R)
        out[:, r * PX:stop * PX] = look(net, A, tile, rows=((r - lo) * PX, (stop - lo) * PX)).cpu().numpy()
        spent += time.time() - t
    return out, spent


def unpack(q):
    """What the line drawer wants, and where papyrus is"""
    q, here = q.astype(np.float32), q[8] > 0
    f = dict(center=q[0] / 255, ribbon=q[1] / 255, width=q[2] / 2.5, angle=q[3] * np.float32(np.pi / 255),
             dx=(q[4] - 128) / 60 * here, dy=(q[5] - 128) / 60 * here, gap=q[6] / 255, depth=(q[7] - 128) / 8)
    return f, here


def ends(line, n=16):
    """Column, row and slope at both ends of a line (rows and columns in pixels), from the last 1.2 mm"""
    out = []
    for part, k in ((line[:n], line[0, 1]), (line[-n:], line[-1, 1])):
        slope, row = np.polyfit(part[:, 1] - k, part[:, 0], 1)
        out += [k, row, slope]
    return out


def bridge(L, middle, far):
    """Two lines become one where the first points at the second over a gap of up to FAR pixels and the net sees a little of
    a fibre on the smooth way between them, more than beside it. MIDDLE is the net's first map."""
    if len(L) < 2:
        return L
    x0, y0, s0, x1, y1, s1 = np.array([ends(l) for l in L]).T
    order, found = np.argsort(x0), []

    def seen(rows, columns):
        return map_coordinates(middle, [rows, columns], order=1, mode='nearest')

    for i in range(len(L)):
        a, b = np.searchsorted(x0[order], x1[i] - 40), np.searchsorted(x0[order], x1[i] + far, side='right')
        for j in order[a:b]:
            if j == i or x1[j] <= x1[i]:
                continue
            gap = max(x0[j] - x1[i], 8.)
            on, back, turn = y1[i] + s1[i] * gap - y0[j], y0[j] - s0[j] * gap - y1[i], s0[j] - s1[i]
            free = 3. + .035 * gap
            if abs(on + back) / 2 > free or min(abs(on), abs(back)) > free * 1.5 or abs(turn) > .3:
                continue
            u = np.arange(0, gap + 1, 4.) / gap
            rows = ((2 * u ** 3 - 3 * u ** 2 + 1) * y1[i] + (u ** 3 - 2 * u ** 2 + u) * gap * s1[i]
                    + (3 * u ** 2 - 2 * u ** 3) * y0[j] + (u ** 3 - u ** 2) * gap * s0[j])
            columns = x1[i] + u * gap
            there = np.max([seen(rows + q, columns) for q in (-2, 0, 2)], 0).mean()
            beside = np.mean([seen(rows + q, columns).mean() for q in (-16, -13, 13, 16)])
            if there < .10 * min(gap / 100, 1.) or there - beside < .03 * min(gap / 100, 1.):
                continue
            fit = np.exp(-.5 * ((on + back) / 2 / free) ** 2 - .5 * (turn / .10) ** 2)
            found.append((fit * (.25 + there) * np.exp(-gap / 500), i, int(j), np.stack([rows, columns], 1)))
    found.sort(key=lambda f: -f[0])
    from_i, to_j, after, before = {}, {}, {}, set()
    for score, i, j, _ in found:
        from_i.setdefault(i, []).append(score)
        to_j.setdefault(j, []).append(score)
    for score, i, j, way in found:
        rival = any(len(v) > 1 and v[0] == score and v[1] > .8 * score for v in (from_i[i], to_j[j]))
        if i not in after and j not in before and not rival:
            after[i] = j, way
            before.add(j)
    out = []
    for i in range(len(L)):
        if i in before:
            continue
        parts = [L[i]]
        while i in after:
            i, way = after[i]
            last = parts[-1][-1, 1]
            rest = L[i][L[i][:, 1] > last]
            if len(rest):
                k = np.arange(last + PX, rest[0, 1], PX)
                parts += [np.stack([np.interp(k, way[:, 1], way[:, 0]), k], 1), rest]
        out.append(np.concatenate(parts))
    return out


def draw(maps, sheet, settings, depth=0., least=5., core=1024, halo=384):
    """The lines of a sheet that run round the scroll, a point every 77 um. A line ends where the net's answer, mean over
    1.5 mm, falls under SURE. Large sheets in bands of CORE rows, a line belongs to the band its middle lies in."""
    from fibres import surface
    far, sure = settings.get('bridge', 0.), settings.get('sure', 0.)
    settings = {k: v for k, v in settings.items() if k not in ('bridge', 'sure')}
    out, h = [], maps.shape[1]
    for top in range(0, h, core):
        lo, hi = max(top - halo, 0), min(top + core + halo, h)
        f, here = unpack(maps[:, lo:hi])
        L = []
        for x in splines.trace(f, here, **settings):
            p = np.concatenate([np.array(s['points'], float) for s in x['spans']])
            way = np.abs(p[-1] - p[0])
            if len(p) < 3 or way[0] < way[1]:
                continue
            c, r, _ = p[np.argsort(p[:, 0], kind='stable')].T
            k = np.arange(np.ceil(c[0] / PX), np.floor(c[-1] / PX) + 1) * PX
            if len(k) >= 4:
                L.append(np.stack([np.interp(k, c, r), k], 1))
        answer = .68 * f['center'] + .32 * f['ribbon']
        for r, c in (l.T for l in (bridge(L, f['center'], far) if far else L)):
            if len(r) < 8 or not top <= np.median(r) + lo < top + core:
                continue
            fine = np.arange(int(c[0]), int(c[-1]) + 1)
            at = [np.interp(fine, c, r), fine]
            q, d = (map_coordinates(f_, at, order=1, mode='nearest') for f_ in (answer, f['depth']))
            good = q > .3
            d = np.where(good, d, np.median(d[good]) if good.any() else 0.)
            q, d = (uniform_filter1d(v, 160, mode='nearest')[::PX] for v in (q, d))
            r, k = r + lo, c / PX
            on = np.clip(r / PX, 0, sheet.G.shape[0] - 1.001), np.clip(k, 0, sheet.G.shape[1] - 1.001)
            X, stands = surface.at(sheet.G, sheet.ok, *on)
            N = surface.unit(surface.at(sheet.n, sheet.ok, *on)[0])
            X = X + N * ((d + depth / LAYER) * LAYER / sheet.um)[:, None]
            step = np.flatnonzero(np.diff(np.r_[False, stands & (q >= sure), False].astype(int)))
            for a, b in zip(step[::2], step[1::2]):
                if b - a >= 8 and np.linalg.norm(np.diff(X[a:b], axis=0), axis=1).sum() * sheet.um / 1000 >= least:
                    out.append(dict(P=X[a:b].astype(np.float32), rc=np.stack([r, k], 1)[a:b], q=q[a:b]))
    return out


def tip(line, last):
    """Column and row of an end of a line, and its slope there, from the last 2 mm"""
    r, k = (line['rc'][-26:] if last else line['rc'][:26]).T
    slope, row = np.polyfit(k - k.mean(), r, 1)
    end = k[-1] if last else k[0]
    return end, row + slope * (end - k.mean()), slope


def join(found, sheets, joins, least=5., reach=14, off=5.):
    """Lines of all turns to fibres for the store. A line that ends within REACH nodes (1.1 mm) of the end of its turn goes
    on in one that begins as near on the next turn, where both, drawn on, meet within OFF rows."""
    L = [(t, l) for t, v in found.items() for l in v]
    on, meet = {}, []
    for i, (t, _) in enumerate(L):
        on.setdefault(t, []).append(i)
    for t in on:
        v = t + joins.way if joins else None
        if v not in on or t not in joins.J:
            continue
        X, Y = joins.J[t]
        starts = np.array([tip(L[i][1], False) for i in on[v]])
        for i in on[t]:
            k, y, s = tip(L[i][1], True)
            c = k - np.interp(y / PX, np.arange(len(X)), X)
            if c < -reach - 1:
                continue
            y = y + np.interp(y / PX, np.arange(len(Y)), Y) * PX
            gap = starts[:, 0] - c
            miss = np.abs(y + (s + starts[:, 2]) * gap / 2 - starts[:, 1])
            fits = (starts[:, 0] <= reach) & (np.abs(gap) <= 2 * reach) & (miss <= off) & (np.abs(starts[:, 2] - s) < 1.2)
            meet += [(miss[q] + .1 * abs(gap[q]), i, on[v][q]) for q in np.flatnonzero(fits)]
    after, before = {}, {}
    for _, i, q in sorted(meet):
        if i not in after and q not in before:
            after[i], before[q] = q, i
    um, out = next(iter(sheets.values())).um, []
    for i in range(len(L)):
        if i in before:
            continue
        chain = [[i]]
        while chain[-1][-1] in after:
            a = chain[-1][-1]
            far = np.linalg.norm(L[a][1]['P'][-1] - L[after[a]][1]['P'][0]) * um > 1700
            chain.append([after[a]]) if far else chain[-1].append(after[a])
        for part in chain:
            P, q, rc = (np.concatenate([L[a][1][v] for a in part]) for v in ('P', 'q', 'rc'))
            mm = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum() * um / 1000)
            if mm < least:
                continue
            t, low = L[part[0]][0], float(uniform_filter1d(q, min(20, len(q)), mode='nearest').min())
            out.append(dict(P=P, rc=rc, turn=np.concatenate([np.full(len(L[a][1]['P']), L[a][0]) for a in part]), mm=mm,
                            name=f'{sheets[t].name}_flat_{part[0] - on[t][0]:05d}', family='H', low=low,
                            mean=float(q.mean()), score=float(q.mean()),
                            source=dict(model_only=True, made_with=MADE, method='drawn on the flat sheet by a net',
                                        lowest_chance=round(low, 3), mean_chance=round(float(q.mean()), 3))))
    return out


def save(path, found):
    """The lines of one turn, so that a run that was stopped goes on behind it"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    first = np.r_[0, np.cumsum([len(l['q']) for l in found])].astype(int)
    parts = {k: np.concatenate([l[k] for l in found]) for k in ('P', 'rc', 'q')} if found else {}
    np.savez(path[:-4] + '.part.npz', first=first, **parts)
    os.replace(path[:-4] + '.part.npz', path)


def saved(path):
    with np.load(path) as z:
        first, parts = z['first'], {k: z[k] for k in z.files if k != 'first'}
    return [{k: v[a:b] for k, v in parts.items()} for a, b in zip(first[:-1], first[1:])]
