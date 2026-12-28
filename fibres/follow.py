"""Follows many fibres at once with the net.

Every 1.2 mm the net looks at 3.7 mm behind (straightened) and 3.6 mm ahead. The way with the best sum of chances and a
price on every change of slope is taken, a smooth line is put through it, and its first 1.2 mm are kept."""
import torch
import torch.nn.functional as F

from . import net as N
from .flat import room
from .surface import NODE, PX

MM = NODE / 1000        # mm between two profiles
GAP = 20                # profiles, 1.5 mm: over this stretch the chance is averaged
BEHIND, AHEAD, KEEP, BAND = 48, 40, 16, 36
TURN_PRICE, SLOPE_PRICE, STIFF, FLOOR = .3, .02, 200., -7.
CROPS = dict(cuda=512, mps=128, cpu=48)      # looked at together


class Strip:
    """One sheet with the sheets that go on behind both of its ends, as profiles: depths x profiles x rows. Profile EXT is
    the first of the sheet itself."""

    def __init__(self, t, load, joins=None, ext=64):
        A, S, D = load(t)
        self.t, self.dev, self.ext = t, D.device, ext
        self.nw, self.H = D.shape
        self.n = n = self.nw + 2 * ext
        self.A = torch.zeros((12, n, self.H), dtype=torch.int8, device=self.dev)
        self.S = torch.zeros((12, n, self.H), dtype=torch.uint8, device=self.dev)
        self.D = torch.zeros((n, self.H), dtype=torch.uint8, device=self.dev)
        q = slice(ext, ext + self.nw)
        self.A[:, q], self.S[:, q], self.D[q] = A, S, D
        self.turn = torch.full((n, self.H), -1, dtype=torch.int16, device=self.dev)
        self.turn[q] = torch.where(D > 40, t, -1).to(torch.int16)
        zero = torch.zeros(self.H // PX + 1)
        self.parts = [(t, zero, zero)]
        if joins and ext:
            for side in (1, -1):
                self.go_on(load, joins, side)

    def go_on(self, load, joins, side):
        import numpy as np
        m = self.H // PX + 1
        u, X, Y, rows = self.t, np.zeros(m, np.float32), np.zeros(m, np.float32), np.arange(m, dtype=np.float32)
        for _ in range(8):
            v = u + joins.way * side
            j = joins.J.get(u if side > 0 else v)
            if j is None:
                return
            k, r = np.arange(len(j[1]), dtype=np.float32), rows + Y
            if side > 0:
                X, Y = X + np.interp(r, k, j[0]), Y + np.interp(r, k, j[1])
            else:
                f = k + j[1]
                o = np.argsort(f, kind='stable')
                there = np.interp(r, f[o], k[o])
                X, Y = X - np.interp(there, k, j[0]), there - rows
            Q = load(v)
            if Q is None:
                return
            self.lay(Q, X, Y, side, v)
            self.parts.append((v, torch.from_numpy(X.astype(np.float32)), torch.from_numpy(Y.astype(np.float32))))
            end, u = np.median(X) + (Q[2].shape[0] if side > 0 else 0), v
            if (side > 0 and end > self.nw + self.ext) or (side < 0 and end < -self.ext):
                return

    def lay(self, Q, X, Y, side, v):
        """The profiles Q of turn V on what is free beyond the end."""
        import numpy as np
        A, S, D = Q
        w, h = D.shape
        dev, mid = self.dev, self.ext + self.nw // 2
        a, b = (mid, self.n) if side > 0 else (0, mid)
        up = lambda q: torch.from_numpy(np.interp(np.arange(self.H) / PX, np.arange(len(q)), q).astype(np.float32)).to(dev)
        X, Y = up(X), up(Y) * PX
        z = self.turn[a:b] >= 0
        seen = torch.flip(torch.cumsum(torch.flip(z.int(), [0]), 0), [0]) if side > 0 else torch.cumsum(z.int(), 0)
        free = seen == 0
        for y0 in range(0, self.H, 1024):
            y = torch.arange(y0, min(y0 + 1024, self.H), device=dev).float()
            q = slice(y0, y0 + len(y))
            c = torch.arange(a, b, device=dev).float()[:, None] - self.ext - X[None, q]
            r = (y + Y[q])[None].expand_as(c)
            i, j = torch.floor(c), torch.floor(r)
            f, e = c - i, r - j
            i, j = i.long(), j.long()
            g = (i >= 0) & (i < w - 1) & (j >= 0) & (j < h - 1) & free[:, q]
            if not g.any():
                continue
            at, f, e = i[g] * h + j[g], f[g], e[g]
            W = (1 - f) * (1 - e), (1 - f) * e, f * (1 - e), f * e
            get = lambda P: sum(P.reshape(-1)[at + o].float() * u for o, u in zip((0, 1, h, h + 1), W))
            d = get(D)
            m = d > 40
            ii, jj = torch.nonzero(g, as_tuple=True)
            ii, jj = ii[m] + a, jj[m] + y0
            self.D[ii, jj], self.turn[ii, jj] = d[m].round().to(torch.uint8), v
            for k in range(12):
                self.A[k, ii, jj] = get(A[k])[m].round().to(torch.int8)
                self.S[k, ii, jj] = get(S[k])[m].round().to(torch.uint8)

    def value(self, k, y, z):
        """A at profiles K and rows Y, mean of four layers of three round the depth Z of the fibre."""
        i = y.round().long()
        g = (i >= 0) & (i < self.H)
        q = k * self.H + i.clamp(0, self.H - 1)
        A, m = self.A.reshape(-1), self.n * self.H
        return sum(torch.where(g, A[(5 + z + d)[..., None] * m + q].float() / 32, 0.) for d in (-1, 0, 1, 2)) / 4


def best_way(fit, most=4):
    """The best way through FIT (lines x profiles x rows) with a price on the change of slope, in half rows."""
    n, m, nb = fit.shape
    dev = fit.device
    C = torch.zeros((n, m, 2 * nb - 1), device=dev)
    C[:, :, ::2], C[:, :, 1::2] = fit, (fit[:, :, 1:] + fit[:, :, :-1]) / 2
    rows, middle = 2 * nb - 1, nb - 1
    d = torch.arange(-most, most + 1, device=dev)
    L, own = len(d), SLOPE_PRICE * d.float() ** 2
    price = TURN_PRICE * (d[:, None] - d[None]).abs().float()
    best = torch.full((n, rows, L), -1e4, device=dev)
    i = middle + d
    best[:, i, torch.arange(L, device=dev)] = C[:, 0, i] - TURN_PRICE * d.abs().float() - own
    g = torch.arange(rows, device=dev)[:, None] - d[None]
    ok, g, back = (g >= 0) & (g < rows), g.clamp(0, rows - 1), []
    slope = torch.arange(L, device=dev)[None].expand(rows, L)
    for k in range(1, m):
        w, a = (best[:, :, None, :] - price[None, None]).max(3)
        best = torch.where(ok[None], w[:, g, slope], -1e4) + C[:, k, :, None] - own
        back.append(a.to(torch.int8))
    b = best.reshape(n, -1).argmax(1)
    y, e, r = b // L, b % L, torch.arange(n, device=dev)
    path = [y]
    for a in reversed(back):
        y2 = (y - d[e]).clamp(0, rows - 1)
        e, y = a[r, y2, e].long(), y2
        path.append(y)
    return torch.stack(path[::-1], 1)


class Follower:
    def __init__(self, strip, net):
        self.strip, self.net, self.dev, self.shift = strip, net, strip.dev, None

    @torch.no_grad()
    def look(self, k, base, known):
        """log chance (lines x 96 profiles x 96 rows) and depth of the fibre in layers of 9.6 um"""
        s, chance, depth = self.strip, [], []
        k = torch.where((k >= 0) & (k < s.n), k, -1)
        many = CROPS[self.dev.type] // (1 if room(self.dev) > 13 else 4)
        for a in range(0, len(k), many):
            q = slice(a, a + many)
            x = N.crops(s.A, s.S, s.D, s.H, k[q], base[q], known[q], self.shift[q])
            x = x.contiguous(memory_format=torch.channels_last)
            if self.dev.type == 'cuda':
                with torch.autocast('cuda', torch.bfloat16):
                    o, d = self.net(x)
            else:
                o, d = self.net(x)
            chance.append(torch.log(F.softmax(o.float(), 2).clamp(min=1e-9)))
            depth.append(d.float() * 4 + 3. * self.shift[q][:, None, None])
        return torch.cat(chance), torch.cat(depth)

    def slope(self, k0, y0, way):
        """Slope and depth at the start, from what the net sees on both sides of the place."""
        n, dev = len(k0), self.dev
        J, alone = torch.arange(-48, 48, device=dev), torch.zeros((n, 96), dtype=torch.bool, device=dev)
        alone[:, 48] = True
        sl, z = torch.zeros(n, device=dev), torch.zeros(n, device=dev)
        self.shift = torch.zeros(n, dtype=torch.long, device=dev)
        for go in range(3):
            lp, dp = self.look(k0[:, None] + way[:, None] * J[None], y0[:, None] + sl[:, None] * J[None], alone)
            h = 12 if go else 24
            c = lp[:, :, 48 - h:49 + h].exp()
            v = torch.arange(2 * h + 1, device=dev).float() - h
            w = c.sum(2)
            m, j = (c * v).sum(2) / w.clamp(min=1e-6), J[38:59].float()
            w = w[:, 38:59]
            sl = sl + ((w * j * m[:, 38:59]).sum(1) / (w * j * j).sum(1).clamp(min=1e-3)).clamp(-1.5, 1.5)
            z = (dp[:, 42:55, 48] * w[:, 4:17]).sum(1) / w[:, 4:17].sum(1).clamp(min=1e-3)
            self.shift = torch.round(z / 3).clamp(-2, 2).long()
        return sl, z

    @torch.no_grad()
    def follow(self, k0, y0, way, steps, stop=None):
        """From profile K0 and row Y0 on, WAY is +1 or -1. -> rows, chance, papyrus and depth, lines x (STEPS + 1). A line
        whose mean chance falls under STOP is not followed any further."""
        dev, n, R, C, B = self.dev, len(k0), BEHIND, KEEP, BAND
        J = torch.arange(-48, 48, device=dev)
        sl, z = self.slope(k0, y0, way)
        shift = self.shift
        m = R + 1 + AHEAD
        D2 = torch.zeros((m - 2, m), device=dev)
        i = torch.arange(m - 2, device=dev)
        D2[i, i], D2[i, i + 1], D2[i, i + 2] = 1., -2., 1.
        bend = STIFF * D2.T @ D2
        size = steps + 1 + AHEAD + C
        Y, Q, Z, G = (torch.zeros((n, size), device=dev) for _ in range(4))
        Y[:, 0], Q[:, 0] = y0, 1
        # what was seen on the way, with 48 profiles of a straight piece of little weight before the start
        seen = torch.cat([y0[:, None] - sl[:, None] * torch.arange(R, 0, -1, device=dev)[None], Y], 1)
        weight = torch.cat([torch.full((n, R), .01, device=dev), torch.zeros_like(Y)], 1)
        weight[:, R] = 2.
        near = torch.arange(-3, 4, device=dev)
        go = torch.arange(n, device=dev)
        self.reach = torch.zeros(n, dtype=torch.long, device=dev)       # last profile of the way that was followed
        for e in range(0, steps, C):
            k = k0[go, None] + way[go, None] * (e + J)[None]
            known = ((J <= 0) & (J + e >= 0))[None].expand(len(go), -1)
            base = Y[go, e][:, None] + sl[go, None] * J[None]
            base = torch.where(known, Y[go][:, (J + e).clamp(0, e)], base)
            self.shift = shift[go]
            lp, dp = self.look(k, base, known)
            ahead = lp[:, 49:49 + AHEAD]
            half = best_way(ahead[:, :, 48 - B:49 + B].clamp(min=FLOOR) - FLOOR)
            row = (half.float() / 2).round().long().clamp(0, 2 * B)
            c = ahead.exp().gather(2, (row[:, :, None] + 48 - B + near).clamp(0, 95))
            sure = c.sum(2)
            fine = (c * near.float()).sum(2) / sure.clamp(min=1e-6) * (sure > .02)
            obs, w = base[:, 49:49 + AHEAD] + (row - B) + fine, sure ** 2 + 1e-3
            yy, gg = torch.cat([seen[go, e:e + R + 1], obs], 1), torch.cat([weight[go, e:e + R + 1], w], 1)
            o = yy[:, R:R + 1]
            line = solve(bend[None] + torch.diag_embed(gg), gg * (yy - o)) + o
            to = slice(e + 1, e + 1 + C)
            Y[go, to], Q[go, to] = line[:, R + 1:R + 1 + C], sure[:, :C]
            Z[go, to] = dp[:, 49:49 + C].gather(2, row[:, :C, None] + 48 - B)[:, :, 0]
            seen[go, R + e + 1:R + e + 1 + C], weight[go, R + e + 1:R + e + 1 + C] = obs[:, :C], w[:, :C]
            a, b = R + C + 3, R + C - 9
            sl[go] = (line[:, a] - line[:, b]) / (a - b)
            ww = sure[:, :C]
            now = (Z[go, to] * ww).sum(1) / ww.sum(1).clamp(min=1e-3)
            g = ww.mean(1).clamp(0, 1) * .6
            z[go] = z[go] * (1 - g) + now * g
            shift[go] = torch.round(z[go] / 3).clamp(-2, 2).long()
            G[go, to] = self.papyrus(k0[go], way[go], e + 1, Y[go, to])
            self.reach[go] = e + C
            if stop is not None and e + C >= GAP:
                q = torch.where(G[go, :e + C + 1] > .15, Q[go, :e + C + 1], 0.)
                t = torch.cumsum(q, 1)
                lost = ((t[:, GAP:] - t[:, :-GAP]) / GAP < stop - .02).any(1)
                go = go[~lost]
                if not len(go):
                    break
        G[:, :1] = self.papyrus(k0, way, 0, Y[:, :1])
        last = steps + 1
        return Y[:, :last], Q[:, :last], G[:, :last], Z[:, :last]

    def papyrus(self, k0, way, first, Y):
        s = self.strip
        k = k0[:, None] + way[:, None] * (first + torch.arange(Y.shape[1], device=self.dev))[None]
        r = Y.round().long().clamp(0, s.H - 1)
        v = s.D.reshape(-1)[k.clamp(0, s.n - 1) * s.H + r].float() / 255
        return torch.where((k >= 0) & (k < s.n), v, 0.)


def solve(A, b):
    if A.device.type == 'mps':
        return torch.linalg.solve(A.cpu(), b.cpu()[..., None])[..., 0].to(A.device)
    return torch.linalg.solve(A, b[..., None])[..., 0]


def contrast(get, y, z, half=10):
    """How much a fibre stands out along the lines: the picture is averaged along them over 1.6 mm, then the strip of 9
    rows to both sides less the strips 13 to 20 rows off. GET(rows, depth) -> values, y and z: lines x profiles."""
    v = torch.arange(-20, 21, device=y.device).float()
    X = get(y[:, :, None] + v[None, None], z)
    c, w = torch.cumsum(F.pad(X, (0, 0, 1, 0)), 1), X.shape[1]
    i = torch.arange(w, device=y.device)
    a, b = (i - half).clamp(min=0), (i + half + 1).clamp(max=w)
    M = (c[:, b] - c[:, a]) / (b - a)[None, :, None]
    up, down = M[:, :, v < -12.5].mean(2), M[:, :, v > 12.5].mean(2)
    return M[:, :, v.abs() <= 9].mean(2) - .5 * torch.maximum(up, down) - .25 * (up + down)
