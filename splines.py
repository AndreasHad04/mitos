"""Follow the ridges of the center field. Join identities without ever filling a gap."""

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

_REMAP_LIMIT = np.iinfo(np.int16).max  # cv2.remap requires both dimensions below this value.


def nms(fields, mask):
    """Thin score field using maxima along the predicted local normal."""
    if max(mask.shape) >= _REMAP_LIMIT or mask.size > 4096**2:
        # Only the local peak test is tiled. Chains and gaps use the full surface.
        h, w = mask.shape
        step, halo = 2048, 3  # Gaussian radius 2 plus one normal sample.
        out = tuple(np.empty((h, w), "f4") for _ in range(3))
        for y in range(0, h, step):
            for x in range(0, w, step):
                i, j = max(0, y - halo), max(0, x - halo)
                tile = np.s_[i : y + step + halo, j : x + step + halo]
                peaks = _peaks(
                    fields["angle"][tile], fields["center"][tile], mask[tile], tiled=True
                )
                core = np.s_[y - i : y - i + step, x - j : x - j + step]
                for dst, src in zip(out, peaks):
                    dst[y : y + step, x : x + step] = src[core]
        return out

    return _peaks(fields["angle"], fields["center"], mask)


def _peaks(angle, center, mask, *, tiled=False):
    angle = np.nan_to_num(angle)
    z = cv2.GaussianBlur(center, (5, 5), 0.80)
    yy, xx = np.indices(angle.shape, dtype=np.float32)
    dx = -np.sin(angle)
    dy = np.cos(angle)
    scale = np.maximum(np.abs(dx), np.abs(dy))
    dx /= scale
    dy /= scale

    if tiled:
        # Round before adding the tile offset so interpolation is origin-independent.
        bins = cv2.INTER_TAB_SIZE
        sx, sy = np.rint(dx * bins) / bins, np.rint(dy * bins) / bins
    else:
        sx, sy = dx, dy

    def sample(s):
        return cv2.remap(z, xx + s * sx, yy + s * sy, cv2.INTER_LINEAR)

    left, right = sample(-1.0), sample(1.0)
    peak = (z > left) & (z >= right) & (z > 1.0e-5) & mask
    shift = np.clip(0.5 * (right - left) / np.maximum(2 * z - left - right, 1.0e-5), -0.5, 0.5)
    score = np.where(peak, z, 0).astype("f4")
    return score, dx * shift, dy * shift


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1.0e-6)


def _runs(ok):
    return np.flatnonzero(np.diff(np.r_[False, ok, False])).reshape(-1, 2)


def _at(a, xy):
    if max(a.shape) >= _REMAP_LIMIT:
        # A link only samples its short gap. Keep both interpolation neighbours.
        points = np.clip(np.asarray(xy, "f4"), 0, np.array(a.shape[::-1], "f4") - 1)
        x, y = points.min(0).astype(int)
        x1, y1 = points.max(0).astype(int) + 2
        a = a[y:y1, x:x1]
        xy = points - np.array([x, y], "f4")
    return cv2.remap(
        a,
        xy[:, 0].astype("f4")[:, None],
        xy[:, 1].astype("f4")[:, None],
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )[:, 0]


@dataclass
class Span:
    points: np.ndarray
    strength: float
    length: float
    peak: float


def _components(xy, direction):
    # Keep neighbouring ridge pixels with compatible tangents. The offsets are already subpixel.
    pairs = cKDTree(xy).query_pairs(2.42, output_type="ndarray")
    i, j = pairs.T
    t = _unit(xy[i] - xy[j])

    def cos(a, b):
        return np.abs((a * b).sum(1))

    keep = (cos(direction[i], direction[j]) > 0.82) & (
        (cos(t, direction[i]) + cos(t, direction[j]) > 1.18)
        | (np.linalg.norm(xy[i] - xy[j], axis=1) < 0.88)
    )
    mat = coo_matrix((np.ones(int(keep.sum()), "u1"), (i[keep], j[keep])), shape=(len(xy),) * 2)
    _, labels = connected_components(mat, directed=False)
    sizes = np.bincount(labels)
    order = np.argsort(labels)
    ends = sizes.cumsum()
    for k in np.flatnonzero(sizes >= 8):
        yield order[ends[k] - sizes[k] : ends[k]]


def _ordered(xy):
    centered = xy - xy.mean(0)
    axis = np.linalg.eigh(centered.T @ centered)[1][:, -1]
    if axis[np.argmax(abs(axis))] < 0:
        axis = -axis
    return axis, centered @ axis


def candidates(fields, valid, low=0.23, area=0.24, sigma=12.0, cut=0.62):
    """Follow line-like components, smooth against arc position, trim any unsupported material."""
    ridge, sx, sy = nms(fields, valid)
    keep = (ridge >= low) & (fields["ribbon"] >= area)
    if "gap" in fields:
        keep &= fields["gap"] < cut
    y, x = np.nonzero(keep)
    if len(x) < 8:
        return []
    xy = np.column_stack([x + sx[y, x], y + sy[y, x]])
    a = fields["angle"][y, x]
    t = np.column_stack((np.cos(a), np.sin(a)))
    if "dx" in fields:
        delta = (
            np.column_stack((fields["dx"][y, x], fields["dy"][y, x]))
            * fields["width"][y, x, None]
            * 0.5
        )
        xy += np.clip(np.column_stack([x, y]) + delta - xy, -2.0, 2.0) * 0.26
    xy = np.clip(xy, [0.0, 0.0], np.array(valid.shape[::-1]) - 1)
    w = fields["width"][y, x]
    score = ridge[y, x]
    area_score = fields["ribbon"][y, x]
    spans = []
    for ix in _components(xy, t):
        axis, s = _ordered(xy[ix])
        u = s - s.min()
        b = np.rint(u).astype(int)
        if b.max() < 8:
            continue
        trans = np.array([-axis[1], axis[0]])
        # Average in the normal direction, then interpolate skipped bins on a diagonal.
        bins = np.bincount(b)
        known = np.flatnonzero(bins)
        full = np.arange(len(bins))

        def curve(values, blur=0, full=full, known=known, b=b, bins=bins):
            a = np.interp(full, known, np.bincount(b, weights=values)[known] / bins[known])
            if blur:
                # Reflect the slope at both ends, keeping oblique fibres straight.
                off = min(len(a) - 1, int(np.ceil(blur * 3)))
                a = gaussian_filter1d(np.pad(a, off, mode="reflect", reflect_type="odd"), blur)[
                    off:-off
                ]
            return a

        start = xy[ix].mean(0) + s.min() * axis
        path = (
            start + axis * full[:, None] + curve((xy[ix] - start) @ trans, sigma)[:, None] * trans
        )
        path = path.clip(0.0, np.array(valid.shape[::-1]) - 1.0)
        width = curve(w[ix], sigma * 1.35).clip(5.0, 80.0)
        strength = curve(0.68 * score[ix] + 0.32 * area_score[ix])
        xi, yi = np.rint(path).astype(int).T
        use = valid[yi, xi].copy()
        # One-pixel changes of support may produce isolated nicks. Do not span real holes.
        for begin, end in _runs(~use):
            if end - begin == 1 and 0 < begin < end < len(use):
                use[begin] = True
        for begin, end in _runs(use):
            if end - begin < 9:
                continue
            p = path[begin:end]
            length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
            if length < 8 or length > 1.30 * len(p):
                continue
            inds = (
                np.linspace(begin, end - 1, 1 + max(2, int(np.ceil(length / 10.0))))
                .round()
                .astype(int)
            )
            line = np.column_stack((path[inds], width[inds]))
            z = strength[begin:end]
            spans.append(Span(line, float(z.mean()), float(length), float(z.max())))
    return spans


def _endpoint(span, end):
    p = span.points if end == 0 else span.points[::-1]
    # End direction over about one fibre width. Short ranges are too sensitive to pixel noise.
    q = p[min(3, len(p) - 1)]
    return p[0, :2], _unit(p[0, :2] - q[:2]), float(np.mean(p[:3, 2]))


def _link_candidates(spans, fields, max_gap):
    if len(spans) < 2:
        return []
    endpoints = [_endpoint(s, k) for s in spans for k in (0, 1)]
    pos, unit, width = map(np.asarray, zip(*endpoints))
    possible = cKDTree(pos).query_pairs(max_gap, output_type="ndarray")
    pairs = []
    for i, j in possible.tolist():
        if i // 2 == j // 2:
            continue
        a, b = pos[i], pos[j]
        d = b - a
        dist = np.linalg.norm(d)
        if dist < 0.25:
            continue
        u, v = unit[i], -unit[j]
        if u @ v < 0.87 or min(u @ d, v @ d) < dist * 0.57:
            continue
        w = min(width[i], width[j])
        ratio = w / max(width[i], width[j])
        if ratio < 0.57:
            continue
        f = _unit(u + v)
        lateral = abs(f[0] * d[1] - f[1] * d[0])
        if lateral > min(0.43 * w + 0.06 * dist, 0.65 * w):
            continue
        line = a + np.linspace(0.1, 0.9, max(5, int(dist * 0.6)))[:, None] * d
        gap = float(_at(fields["gap"], line).mean()) if "gap" in fields else 0.0
        occluded = float(_at(fields["center"], line).max())
        if dist > 22 and occluded > 0.75 and gap < 0.39:
            continue
        geom = np.exp(
            -0.5
            * (
                (lateral / (0.26 * w + 0.03 * dist)) ** 2
                + (np.arccos(np.clip(u @ v, -1.0, 1.0)) / 0.34) ** 2
                + (np.log(ratio) / 0.42) ** 2
            )
        )
        strength = geom * (0.47 * np.exp(-dist / 54.0) + 0.53 * gap)
        pairs.append((float(strength), i, j, float(dist), gap))
    return sorted(pairs, reverse=True)


def _chains(spans, pairs, min_link):
    # Both ends must prefer each other, with no credible second choice.
    choices = [[] for _ in range(2 * len(spans))]
    for pair in pairs:
        score, i, j, _, _ = pair
        choices[i].append(pair)
        choices[j].append(pair)

    def unique(k, pair):
        candidates = choices[k]
        return candidates[0] == pair and (len(candidates) == 1 or candidates[1][0] < pair[0] * 0.78)

    parent = list(range(len(spans)))

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    links = {}
    for pair in pairs:
        score, i, j, _, _ = pair
        if score < min_link:
            break
        if not unique(i, pair) or not unique(j, pair):
            continue
        a, b = root(i // 2), root(j // 2)
        if a == b:
            continue
        parent[a] = b
        links[i] = (j, pair)
        links[j] = (i, pair)
    visited = set()
    for start in range(2 * len(spans)):
        if start in links or start // 2 in visited:
            continue
        chain = []
        cuts = []
        point = start
        while True:
            k = point // 2
            visited.add(k)
            span = spans[k]
            chain.append(
                span
                if point % 2 == 0
                else Span(span.points[::-1], span.strength, span.length, span.peak)
            )
            if (point ^ 1) not in links:
                break
            point, (s, _, _, d, g) = links[point ^ 1]
            cuts.append(
                {"distance_px": round(d, 2), "score": round(s, 4), "gap_signal": round(g, 4)}
            )
        yield chain, cuts


def assemble(
    pool,
    fields,
    min_quality=0.57,
    min_peak=0.63,
    min_length=46.0,
    min_width=13.0,
    max_gap=122.0,
    min_link=0.21,
    extension=0.0,
):
    """IDs are local to the image. Each interruption is explicit and has no polygon."""
    spans = [
        s
        for s in pool
        if s.strength >= min_quality - extension
        and s.peak >= min_peak - extension
        and np.median(s.points[:, 2]) >= min_width
    ]

    def strong(span):
        return span.strength >= min_quality and span.peak >= min_peak

    pairs = _link_candidates(spans, fields, max_gap)
    if extension:
        # Only relax confidence on a connected end with independent evidence of a gap.
        pairs = [
            (score, i, j, d, g)
            for score, i, j, d, g in pairs
            if (strong(spans[i // 2]) and strong(spans[j // 2])) or (score >= 0.27 and g >= 0.5)
        ]
    fibers = []
    for chain, cuts in _chains(spans, pairs, min_link):
        length = sum(p.length for p in chain)
        if length < min_length:
            continue
        if extension and sum(p.length for p in chain if strong(p)) < 0.55 * length:
            continue
        quality = sum(s.strength * s.length for s in chain) / length
        fibers.append(
            {
                "length_px": round(length, 2),
                "score": round(quality, 4),
                "spans": [
                    {"score": round(s.strength, 4), "points": s.points.round(2).tolist()}
                    for s in chain
                ],
                "links": cuts,
            }
        )
    fibers.sort(key=lambda f: (f["spans"][0]["points"][0][1], f["spans"][0]["points"][0][0]))
    return [{"id": i, **f} for i, f in enumerate(fibers, 1)]


def trace(fields, valid, low=0.23, area=0.24, sigma=12.0, cut=0.62, **kwargs):
    if valid.shape != fields["center"].shape:
        raise ValueError("The valid mask must match the flatten dimensions")
    return assemble(candidates(fields, valid.astype(bool), low, area, sigma, cut), fields, **kwargs)
