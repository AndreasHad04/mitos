"""Rows of points that go outward from line to line and count the turns, for a spiral fit. They need lines that know their turns."""
import numpy as np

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


def rows(F, um):
    """[(places x y z, turn numbers)], every 3 mm of height and every 15 degrees"""
    P, turn = np.concatenate([f['P'] for f in F]).astype(float), np.concatenate([f['turn'] for f in F])
    own = np.repeat(np.arange(len(F)), [len(f['P']) for f in F])
    ends = P[np.flatnonzero((np.diff(turn) != 0) & (np.diff(own) == 0))]            # here a line goes over into the next turn
    mm, out = 1000 / um, []
    if len(np.unique(turn)) < 3:
        return out
    for h in np.arange(P[:, 2].min() + 1.5 * mm, P[:, 2].max(), HIGH * mm):
        k = np.abs(P[:, 2] - h) < NEAR * mm
        c = middle(P, turn, h, 2 * mm) if k.sum() > 50 else None
        if c is None:
            continue
        p, t = P[k], turn[k]
        x, y = (p[:, :2] - c).T
        a, r = np.degrees(np.arctan2(y, x)), np.hypot(x, y)
        e = ends[np.argsort(np.abs(ends[:, 2] - h))[:15], :2] - c if len(ends) else np.zeros((0, 2))
        seam = np.degrees(np.angle(np.exp(1j * np.arctan2(e[:, 1], e[:, 0])).mean())) if len(e) else None
        for g in range(0, 360, ROUND):
            if seam is not None and abs((g - seam + 180) % 360 - 180) < SEAM:
                continue
            d = np.hypot(p[:, 2] - h, np.radians((a - g + 180) % 360 - 180) * r)
            row = {}
            for i in np.flatnonzero(d < NEAR * mm)[np.argsort(d[d < NEAR * mm], kind='stable')]:
                row.setdefault(int(t[i]), i)
            i = np.array([row[n] for n in sorted(row)], int)
            while len(i) > 1 and (np.diff(r[i]) <= 0).any():        # a turn that isn't further out than the one before is left out
                b = np.flatnonzero(np.diff(r[i]) <= 0)[0]
                i = np.delete(i, b if d[i[b]] > d[i[b + 1]] else b + 1)
            for part in np.array_split(i, -(-len(i) // 120)) if len(i) else ():
                if len(part) >= 5:
                    out.append((p[part], t[part]))
    return out
