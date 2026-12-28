"""Puts two sets of lines on the same turns together. A fibre that both have is kept once."""
import numpy as np
from scipy.spatial import cKDTree

EVERY = 77.         # um between the places at which a line is compared with the others


def places(fibres, um, every=EVERY):
    """Places along all lines, EVERY um: x y z, turn, number of the line"""
    P, T, I = [np.zeros((0, 3))], [np.zeros(0, int)], [np.zeros(0, int)]
    for i, f in enumerate(fibres):
        p = f['P'].astype(float)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))] * um
        q = np.linspace(0, s[-1], max(int(np.ceil(s[-1] / every)), 1) + 1)
        P.append(np.stack([np.interp(q, s, p[:, a]) for a in range(3)], 1))
        T.append(np.asarray(f['turn'])[np.minimum(np.searchsorted(s, q), len(s) - 1)])
        I.append(np.full(len(q), i))
    return np.concatenate(P), np.concatenate(T), np.concatenate(I)


def beside(A, B, near):
    """{(line of A, line of B): share of the first one that runs within NEAR (voxels) of the second one on the same turn}"""
    (P, T, I), (Q, U, J) = A, B
    size, out = np.bincount(I), {}
    for t in np.intersect1d(T, U):
        a, b = np.flatnonzero(T == t), np.flatnonzero(U == t)
        found = cKDTree(Q[b]).query_ball_point(P[a], near, return_sorted=False)
        many = np.array([len(v) for v in found])
        if not many.sum():
            continue
        place, line = np.repeat(a, many), J[b[np.concatenate([v for v in found if len(v)]).astype(int)]]
        once = np.unique(np.stack([place, line], 1), axis=0)
        for (i, j), n in zip(*np.unique(np.stack([I[once[:, 0]], once[:, 1]], 1), axis=0, return_counts=True)):
            out[int(i), int(j)] = out.get((int(i), int(j)), 0) + n / size[i]
    return out


def merge(A, B, um, near=.25):
    """Both sets as one, longest line first: a line that runs within NEAR mm of a kept line of the other set over more than
    half of its length is left out. Nothing is cut and nothing is joined. -> lines, and how many of A and B were left out"""
    a, b, r = places(A, um), places(B, um), near * 1000 / um
    fine = [places(X, um, EVERY / 2) for X in (A, B)]
    partner = {}
    for w, share in ((0, beside(a, fine[1], r)), (1, beside(b, fine[0], r))):
        for (i, j), v in share.items():
            if v > .5:
                partner.setdefault((w, i), []).append((1 - w, j))
    both, kept, out = (A, B), set(), []
    for w, i in sorted([(0, i) for i in range(len(A))] + [(1, i) for i in range(len(B))], key=lambda k: (-both[k[0]][k[1]]['mm'], k)):
        if not any(p in kept for p in partner.get((w, i), ())):
            kept.add((w, i))
            out.append(both[w][i])
    n = [sum(w == s for w, _ in kept) for s in (0, 1)]
    return out, (len(A) - n[0], len(B) - n[1])
