"""Rows of points that go outward from line to line and count the turns, for a spiral fit. They need lines that know their turns.

The turns of a set all begin and end on one side of the scroll, its seam. There a sheet goes on under the next number. The seam is
found from the lines themselves: a wall from the middle outward that no line goes through with one number."""
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

HIGH, ROUND, NEAR, SEAM = 3., 15, 2., 10.       # mm from row to row, degrees, mm a point may lie off, degrees kept free where a turn begins


def middle(P, turn, z, half):
    """Where the scroll's middle lies at the height Z: inside the innermost turns that are there"""
    k = np.abs(P[:, 2] - z) < half
    if not k.any():
        return None
    p, t = P[k, :2], turn[k]
    c = p[t <= np.unique(t)[:3].max()].mean(0)
    for _ in range(3):                          # the mean of the directions, so that a turn with holes doesn't pull it away
        q = p[t <= np.unique(t)[:6].max()] - c
        a = np.floor(np.degrees(np.arctan2(q[:, 1], q[:, 0])) / 20)
        c = c + np.mean([q[a == v].mean(0) for v in np.unique(a)], 0)
    return c


def apart(a, b=0.):
    """From one direction to another, -180 to 180 degrees"""
    return (np.asarray(a) - b + 180) % 360 - 180


def open_at(u, own, turn, mm, w):
    """Lines that pass a wall seen from above, U is how far beside it (voxels). Where can the wall stand, at most W tenths of a mm from
    here, so that no line goes through it with one number? The place, and how many pass there, as a share of the usual number"""
    if len(u) < 50:
        return 0., 1.
    first = np.r_[0, np.flatnonzero((np.diff(own) != 0) | (np.diff(turn) != 0) | (np.abs(np.diff(u)) > mm)) + 1]
    lo, hi = np.minimum.reduceat(u, first), np.maximum.reduceat(u, first)
    lo, hi = (np.clip(np.round((v / mm + 6) * 10).astype(int), 0, 120) for v in (lo + .2 * mm, hi - .2 * mm))
    k, n = hi > lo, np.zeros(122)
    np.add.at(n, lo[k], 1)
    np.add.at(n, hi[k], -1)
    n = np.cumsum(n)[:120]
    usual = np.median(n[60 - w // 2:60 + w // 2])
    if usual < 5:
        return 0., 1.
    n = n[60 - w:60 + w]
    low = np.r_[0, (n <= max(n.min(), .03 * usual)).astype(int), 0]
    runs = np.flatnonzero(np.diff(low)).reshape(-1, 2)
    a, b = runs[np.argmax(runs[:, 1] - runs[:, 0])]
    return ((a + b) / 2 - w) / 10 * mm, n.min() / usual


class Seam:
    """TABLE: height, a place x y in the middle, direction from it in which the turns begin. STEP: what the number does there on the
    way of growing angles."""

    def __init__(self, table, step):
        self.table, self.step = np.array(sorted(table), float).reshape(-1, 4), int(step)

    def past(self, X):
        """How far round a place lies from where the turns begin, 0 to 360 degrees, and its distance from the middle"""
        t = self.table
        x, y, u, v = (np.interp(X[:, 2], t[:, 0], w) for w in (t[:, 1], t[:, 2], *(f(np.radians(t[:, 3])) for f in (np.cos, np.sin))))
        a, x, y = np.degrees(np.arctan2(v, u)), X[:, 0] - x, X[:, 1] - y
        return (np.degrees(np.arctan2(y, x)) - a) % 360, np.hypot(x, y)


def seam(F, um):
    """The Seam of the lines of a whole set, None when they show none"""
    P, turn = np.concatenate([f['P'][::3] for f in F]), np.concatenate([f['turn'][::3] for f in F])      # a point every .1 mm
    own, mm = np.repeat(np.arange(len(F)), [len(f['P'][::3]) for f in F]), 1000 / um
    if len(np.unique(turn)) < 3:
        return None
    order = np.argsort(P[:, 2], kind='stable')
    z, C = P[order, 2], []
    band = lambda h: np.sort(order[slice(*np.searchsorted(z, (h - 2 * mm, h + 2 * mm)))])
    for h in np.arange(P[:, 2].min() + 1.5 * mm, P[:, 2].max(), HIGH * mm):
        k = band(h)
        c = middle(P[k], turn[k], h, 2 * mm) if len(k) > 50 else None
        if c is not None:
            C.append((h, *c))
    if len(C) < 3:
        return None
    C = np.array(C)
    for i in (1, 2):                            # a scroll can lean by half of its height, so the middle is taken at the height of each point
        C[:, i] = gaussian_filter1d(median_filter(C[:, i], 5, mode='nearest'), 1, mode='nearest')

    def wall(k, a, off=0.):
        """The points of K on the side A of the middle: which, how far beside the wall, how far out"""
        q, a = P[k, :2] - np.stack([np.interp(P[k, 2], C[:, 0], C[:, i]) for i in (1, 2)], 1), np.radians(a)
        out, beside = q @ (np.cos(a), np.sin(a)), q @ (-np.sin(a), np.cos(a)) - off
        g = (out > .5 * mm) & (np.abs(beside) < 8 * mm)
        return k[g], beside[g], out[g]

    some = [band(h) for h in C[len(C) // 16::max(len(C) // 8, 1), 0]]
    k = np.concatenate(some)
    size = np.percentile(np.hypot(*(P[k, i] - np.interp(P[k, 2], C[:, 0], C[:, i + 1]) for i in (0, 1))), 90) / mm
    w = int(np.clip(4 * size, 10, 50))          # the middle isn't further off than that

    def pass_by(a):
        return np.median([open_at(u, own[k], turn[k], mm, w)[1] for k, u, _ in (wall(k, a) for k in some)])
    share = {a: pass_by(a) for a in range(0, 360, 6)}
    best = min(share, key=share.get)
    share.update({a: pass_by(a) for a in range(best - 12, best + 13) if a not in share})
    low = [a for a in range(best - 12, best + 13) if share[a % 360 if a % 360 in share else a] <= share[best] + .02]
    side = float(np.mean(low))
    if share[best] > .05 or min(v for a, v in share.items() if abs(apart(a, best)) > 15) < .05:
        return None                             # too few lines, or not all turns begin on one side

    at, sides = [], []
    for h in C[:, 0]:
        k, u, out = wall(band(h), side)
        at.append(open_at(u, own[k], turn[k], mm, w))
    at, good = np.array(at)[:, 0], np.array(at)[:, 1] < .1
    if good.sum() < 3:
        return None
    at = np.interp(C[:, 0], C[good, 0], at[good])
    at = np.where(np.abs(at - median_filter(at, 9, mode='nearest')) > .7 * mm, median_filter(at, 9, mode='nearest'), at)
    e = np.radians(side)
    T = [(h, x - np.sin(e) * u, y + np.cos(e) * u, side) for (h, x, y), u in zip(C, at)]
    # the same number on both sides of the wall: further out behind it means that the sheet goes on under a smaller one
    for h, off in zip(C[::2, 0], at[::2]):
        k, u, out = wall(band(h), side, off)
        for t in np.unique(turn[k]):
            i, j = (np.flatnonzero((turn[k] == t) & (u * e > .3 * mm) & (u * e < 5 * mm)) for e in (-1, 1))
            if min(len(i), len(j)) > 20 and min(np.ptp(u[i]), np.ptp(u[j])) > 2 * mm:
                sides.append(np.polyfit(u[j], out[j], 1)[1] - np.polyfit(u[i], out[i], 1)[1])
    return Seam(T, -1 if np.median(sides) > 0 else 1) if len(sides) > 2 else None


def rows(F, um, begin=None):
    """[(places x y z, turn numbers, the line of the Seam's table and its step)], every 3 mm of height and every 15 degrees"""
    P, turn = np.concatenate([f['P'] for f in F]).astype(float), np.concatenate([f['turn'] for f in F])
    mm, out = 1000 / um, []
    begin = begin or seam(F, um)
    if begin is None:
        return out
    for h, x, y, s in begin.table.tolist():
        k = np.abs(P[:, 2] - h) < NEAR * mm
        p, t = P[k], turn[k]
        a, r = begin.past(p)
        for g in range(0, 360, ROUND):
            g = (g - s) % 360
            if not SEAM <= g <= 360 - SEAM:
                continue
            # no wrap here: what lies on the other side of the seam has other numbers. Close to the middle 2 mm go far round
            d = np.where((a > 2) & (a < 358) & (np.abs(a - g) < 45), np.hypot(p[:, 2] - h, np.radians(a - g) * r), np.inf)
            row = {}
            for i in np.flatnonzero(d < NEAR * mm)[np.argsort(d[d < NEAR * mm], kind='stable')]:
                row.setdefault(int(t[i]), i)
            i = np.array([row[n] for n in sorted(row)], int)
            while len(i) > 1 and (np.diff(r[i]) <= 0).any():        # a turn that isn't further out than the one before is left out
                b = np.flatnonzero(np.diff(r[i]) <= 0)[0]
                i = np.delete(i, b if d[i[b]] > d[i[b + 1]] else b + 1)
            for part in np.array_split(i, -(-len(i) // 120)) if len(i) else ():
                if len(part) >= 5:
                    out.append((p[part], t[part], dict(seam=[round(v, 2) for v in (h, x, y, s)], seam_step=begin.step)))
    return out
