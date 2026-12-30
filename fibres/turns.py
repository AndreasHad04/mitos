"""Which turn a segment lies on, and where it leaves its fibres for another turn. The lines have to know their turns."""
import numpy as np
from scipy.ndimage import distance_transform_edt, uniform_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components
from scipy.spatial import cKDTree

from . import surface
from .rows import apart

ON, OFF, REACH = 40., 80., 600.                 # um from the sheet: on it, beside it, and as far as is looked
MM = 1000 / surface.NODE                        # nodes


def beside(s):
    """For store.read: which boxes (two corners each) can hold something within REACH of the sheet"""
    def near(lo, hi):
        half = np.linalg.norm(hi - lo, axis=1) / 2 + REACH / s.um + 1
        return cKDTree(s.G[s.ok]).query((lo + hi) / 2, distance_upper_bound=half.max())[0] < half
    return near


class Round:
    """Where a segment goes past the place where the turns of the set begin, the lines on it change their number and it's still the
    same sheet. This tells how often it has done so at each place."""
    B = 8                                       # nodes in a block, .6 mm

    def __init__(self, s, begin):
        self.begin, B = begin, self.B
        size = [-(-n // B) for n in s.ok.shape]
        rc = np.argwhere(s.ok) // B
        k, G = rc[:, 0] * size[1] + rc[:, 1], s.G[s.ok].astype(float)
        n = np.bincount(k, minlength=size[0] * size[1])
        ok = n > 0
        a, _ = begin.past(np.stack([np.bincount(k, G[:, i], len(n))[ok] / n[ok] for i in range(3)], 1))
        at = np.full(len(n), -1)
        at[ok] = np.arange(len(a))
        at = at.reshape(size)
        e = np.concatenate([np.stack([u.ravel(), v.ravel()], 1) for u, v in ((at[:, :-1], at[:, 1:]), (at[:-1], at[1:]))])
        e = e[(e >= 0).all(1)]
        net = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(a),) * 2).tocsr()
        part, own = connected_components(net, directed=False)
        whole, place, size_of = np.zeros(len(a)), np.argwhere(at >= 0), np.bincount(own)
        main = np.flatnonzero(own == size_of.argmax())      # the largest piece first, the others go by the nearest place of it
        tree = cKDTree(place[main])
        for i in np.argsort(-size_of):
            if i != size_of.argmax() and size_of[i] < 100:
                break
            mine = np.flatnonzero(own == i)
            order, before = breadth_first_order(net, mine[0], directed=False)
            for j in order[1:]:
                whole[j] = whole[before[j]] + round((a[before[j]] - a[j]) / 360)
            if i != size_of.argmax():
                d, q = tree.query(place[mine])
                m, q = mine[d.argmin()], main[q[d.argmin()]]
                whole[mine] += round((a[q] + 360 * whole[q] - a[m] - 360 * whole[m]) / 360)
        small = np.flatnonzero((size_of[own] < 100) & (own != size_of.argmax()))
        if len(small):
            q = main[tree.query(place[small])[1]]
            whole[small] = np.round((a[q] + 360 * whole[q] - a[small]) / 360)
        full = np.full(size, np.nan)
        full[at >= 0] = a + 360 * whole
        self.angle = full[tuple(distance_transform_edt(at < 0, return_distances=False, return_indices=True))]

    def times(self, r, c):
        """How often at the places R, C"""
        v = self.angle[(np.asarray(r) / self.B).astype(int), (np.asarray(c) / self.B).astype(int)]
        return np.floor(v / 360).astype(int)


def near(F, s, past=None):
    """All points of the lines that lie over the sheet: line, place along it (mm), row, column, um beside the sheet, turn, and the
    number the turn has where the segment begins. A segment that goes round more than once is taken lap by lap, a line that lies
    between two laps counts for both."""
    rc, tree, edge = np.argwhere(s.ok), cKDTree(s.G[s.ok]), REACH / s.um
    lo, hi = s.G[s.ok].min(0) - edge, s.G[s.ok].max(0) + edge
    ends = [f.setdefault('box', (f['P'].min(0), f['P'].max(0))) for f in F]
    L = [i for i, (a, b) in enumerate(ends) if (b > lo).all() and (a < hi).all()]
    if L:                                           # every 16th point first, most lines are nowhere near
        far = np.array([15 * np.linalg.norm(np.diff(F[i]['P'], axis=0), axis=1).max() for i in L]) + edge + 1
        n = [len(F[i]['P'][::16]) for i in L]
        d, _ = tree.query(np.concatenate([F[i]['P'][::16] for i in L]), distance_upper_bound=far.max())
        L = [i for i, k in zip(L, np.logical_or.reduceat(d < np.repeat(far, n), np.r_[0, np.cumsum(n)[:-1]])) if k]
    if not L:
        return [np.zeros(0)] * 7
    P, n = np.concatenate([F[i]['P'] for i in L]), [len(F[i]['P']) for i in L]
    own, turn = np.repeat(L, n), np.concatenate([F[i]['turn'] for i in L])
    way = np.concatenate([np.r_[0, np.cumsum(np.linalg.norm(np.diff(F[i]['P'], axis=0), axis=1))] for i in L]) * s.um / 1000
    q = np.flatnonzero(((P > lo) & (P < hi)).all(1))
    lap = np.zeros(len(rc), int) if past is None else past.times(rc[:, 0], rc[:, 1])
    if past is not None:                        # right where the turns begin a number can be the one before
        a, out = past.begin.past(P[q])
        q = q[np.abs(np.radians(apart(a)) * out) * s.um > 1000]
    found = []
    for n in np.unique(lap):
        on = lap == n
        i, r, c, d, side = surface.project(P[q], s, REACH, cKDTree(s.G[s.ok][on]) if (~on).any() else tree, rc[on])
        k = side < ON
        i = q[i[k]]
        found.append((own[i] * 64 + n - lap.min(), way[i], r[k], c[k], np.abs(d[k]), turn[i], turn[i] - (n * past.begin.step if past else 0)))
    return [np.concatenate(v) for v in zip(*found)]


def lying(own, way, d):
    """Where a line lies on the sheet for 2 mm and more, not where it only goes through it"""
    on, k = d < ON, np.zeros(len(d), bool)
    cut = np.flatnonzero(np.r_[True, (on[1:] != on[:-1]) | (np.diff(own) != 0) | (np.diff(way) > .3)])
    for a, b in zip(cut, np.r_[cut[1:], len(d)]):
        k[a:b] = on[a] and way[b - 1] - way[a] >= 2
    return k


def most(v):
    n, k = np.unique(v, return_counts=True)
    return int(n[k.argmax()])


def left(own, way, r, c, d, turn, lies):
    """Where a fibre goes on and the segment doesn't, or a fibre comes in from beside it: row, column, and the turns the segment
    has before and behind that column. Three of four fibres near it have to say so, on both sides, over 8 mm."""
    out, on = [], np.flatnonzero(lies)
    tree = cKDTree(np.stack([r[on], c[on]], 1))

    def says(k, at):
        """The turn of the segment along the places k of a line, seen from the line: 0 the same, 1 the next one out"""
        k = k[np.abs(way[k] - way[at]) < 8]
        k = k[np.linspace(0, len(k) - 1, min(len(k), 9)).astype(int)]
        near = [turn[on[m]] - turn[i] for i, m in zip(k, tree.query_ball_point(np.stack([r[k], c[k]], 1), 2.5 * MM)) if m]
        v = np.concatenate(near) if near else np.zeros(0, int)
        return most(v) if len(v) and (v == most(v)).mean() > .75 else None

    for a, b in zip(*(lambda e: (e[:-1], e[1:]))(np.r_[0, np.flatnonzero(np.diff(own)) + 1, len(own)])):
        if b - a < 8 or way[b - 1] - way[a] < 2:
            continue
        n = max(3, round((b - a) / (way[b - 1] - way[a])))         # points in a mm
        yes, no = (uniform_filter1d(v[a:b].astype(float), n, mode='nearest') > .8 for v in (d < ON, d > OFF))
        say = np.where(yes, 1, np.where(no, -1, 0))
        k = np.flatnonzero(say)
        for i, j in zip(k[:-1], k[1:]):
            far = way[a + j] - way[a + i]
            if say[i] == say[j] or far > 3 or np.hypot(r[a + j] - r[a + i], c[a + j] - c[a + i]) > (far + 1) * MM:
                continue                        # the last one: beside the next lap of a segment that goes round twice
            here, off = (a + i, a + j) if say[j] < 0 else (a + j, a + i)        # last place on the segment, first beside it
            more = says(a + k[say[k] < 0], off)
            if more and says(a + k[say[k] > 0], here) == 0:
                sides = turn[here], turn[off] + more
                if sides[0] != sides[1]:
                    out.append((r[off], c[off], *(sides if c[off] > c[here] else sides[::-1])))
    return np.array(out, float).reshape(-1, 4)


def groups(p, reach, least):
    """Places with the same two turns that lie together, as many as LEAST"""
    out = []
    for two in np.unique(p[:, 2:], axis=0) if len(p) else ():
        q = p[(p[:, 2:] == two).all(1)]
        k = cKDTree(q[:, :2]).query_pairs(reach, output_type='ndarray')
        n, g = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), shape=(len(q),) * 2))
        out += [q[g == i] for i in range(n) if (g == i).sum() >= least]
    return out


def ask(F, s, begin=None):
    """{turn: share of the part with lines}, and the jumps: rows, columns, from which turn to which, how many fibres say so.
    BEGIN: the Seam of the set"""
    past = Round(s, begin) if begin and s.ok.any() else None
    own, way, r, c, d, turn, same = near(F, s, past)
    if not len(own):                            # no line anywhere near
        return {}, []
    on = lying(own, way, d)
    if on.sum() < 10:
        return {}, []
    cell, size = lambda v: (v / MM).astype(int), [int(n / MM) + 2 for n in s.ok.shape]
    N = -10 ** 6
    T, U = np.full(size, N), np.full(size, N)
    where = cell(r[on]) * size[1] + cell(c[on])
    o = np.argsort(where, kind='stable')
    for v in np.split(o, np.flatnonzero(np.diff(where[o])) + 1):
        T.flat[where[v[0]]], U.flat[where[v[0]]] = most(same[on][v]), most(turn[on][v])
    share = {int(t): float((U == t).sum() / (U > N).sum()) for t in np.unique(U[U > N])}

    jumps = []

    def call(g, n):
        """With the numbers the lines have at this place"""
        m = np.argmin(np.hypot(g[:, 0] - np.median(g[:, 0]), g[:, 1] - np.median(g[:, 1])))
        more = begin.step * int(past.times(g[m, 0], g[m, 1])) if past else 0
        jumps.append((g[:, 0], g[:, 1], int(g[0, 2]) + more, int(g[0, 3]) + more, n))

    for g in groups(left(own, way, r, c, d, same, on), 2.5 * MM, 3):
        call(g, len(g))

    # a jump with a front that runs round the scroll, no fibre crosses it: another turn above than below
    up = []
    for i, j in np.argwhere(T > N):
        below = T[i + 1:i + 11, j]                              # a tear or a hole may lie between them
        k = np.flatnonzero(below > N)
        if len(k) and below[k[0]] != T[i, j]:
            e, lo, hi = i + 1 + k[0], max(j - 4, 0), j + 5
            if T[e, j] not in T[i, lo:hi] and T[i, j] not in T[e, lo:hi]:       # not the end of a turn that runs aslant
                up.append(((i + e + 1) / 2 * MM, (j + .5) * MM, T[i, j], T[e, j]))
    for g in groups(np.array(up), 3.5 * MM, 6):
        call(g, 0)
    return share, jumps


def tell(F, folder, um, scan='', begin=None):
    """What the lines say about a segment, in words. Rows and columns are those of its tif files."""
    s = surface.read(folder, um)
    if scan and s.volume and s.volume != scan:
        return [f'{s.name} lies in the scan {s.volume}, these lines in {scan}']
    G, ok, _ = surface.raw(folder)
    up, step = surface.steps(G, ok, um)
    share, jumps = ask(F, s, begin)
    if not share:
        return [f'{s.name}: no line lies on it']
    out = [f'{s.name}: ' + ', '.join(f'turn {t} on {100 * v:.0f}%' for t, v in sorted(share.items(), key=lambda x: -x[1]) if v >= .005)]
    for r, c, a, b, n in sorted(jumps, key=lambda j: np.median(j[1])):
        rows, cols = (tuple(int(round(f(v) * k)) for f in (np.min, np.max)) for v, k in zip((r, c), step))
        if up:
            rows, cols = cols, rows
        m = np.argmin(np.hypot(r - np.median(r), c - np.median(c)))
        x = s.G[s.ok][np.argmin(np.hypot(*(np.argwhere(s.ok) - (r[m], c[m])).T))]        # the nearest node that is there
        out.append(f'  goes from turn {a} to turn {b} at rows {rows[0]} to {rows[1]}, columns {cols[0]} to {cols[1]}, z y x '
                   f'{" ".join(f"{v:.0f}" for v in x[::-1])}' + (f', {n} fibres go on without it' if n else ', on the way up the scroll'))
    if not jumps:
        on = [t for t, v in share.items() if v >= .03]
        out.append('  stays on its fibres' + (f', from turn {min(on)} to turn {max(on)}' if len(on) > 1 else ''))
    return out
