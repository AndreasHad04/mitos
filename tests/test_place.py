"""Checks of `place` that need no scan: python tests/test_place.py, or pytest.

The segment is a piece of a cylinder. Lines are laid through known places of its grid, turned into pixels with the formula
of each renderer, and have to come back at the same places."""
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fibres import place as P, surface      # noqa: E402

UM, ROWS, COLS, P16 = 2.4, 100, 200, 16


def segment():
    r, c = np.mgrid[0:ROWS, 0:COLS].astype(float)
    a = c * 64 * UM / 10000                 # radius 10 mm, a node every 64 voxels
    G = np.stack([8000 + 10000 / UM * np.cos(a), 8000 + 10000 / UM * np.sin(a), 3000 + 64 * r], -1).astype(np.float32)
    ok = np.ones((ROWS, COLS), bool)
    ok[40:44, 100:104] = False              # a hole
    s = surface.Sheet(G, ok, UM, 'made_t007', 7)
    s.scale, s.folder = [1 / 64] * 2, ''
    return s


def document(size, *fibres):
    """A fibers.json with these lines, every one a list of spans of (x, y)"""
    F = [dict(id=i, score=.8, spans=[dict(points=[[float(x), float(y), 15.] for x, y in s]) for s in f],
              links=[dict(score=.5)] * (len(f) - 1)) for i, f in enumerate(fibres, 1)]
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(dict(model='Qualzz20/atlas-fiber-2D', flatten_size_px=list(size), settings={}, fibers=F), f)
    try:
        return P.read(f.name)
    finally:
        os.remove(f.name)


# size of the picture and pixel of a node (column, row) as the renderers have them
VC3D = (COLS * P16, ROWS * P16), lambda c, r: (c * P16 - .5, r * P16 - .5)
ATLAS = ((COLS - 1) * P16 + 1, (ROWS - 1) * P16 + 1), lambda c, r: (c * P16, r * P16)
MITOS = ((COLS - 1) * P16, (ROWS - 1) * P16), lambda c, r: (c * P16, r * P16)


def row(to, r, c0, c1, slope=0.):
    return [to(c, r + slope * (c - c0)) for c in np.linspace(c0, c1, 40)]


def off(s, line, r, c0, slope=0.):
    """um between a line in the scan and the place it was laid through"""
    P_, _ = P.scan_places(s, np.array([float(r)]), np.array([float(c0)]))
    return np.linalg.norm(line['P'][0] - P_[0]) * UM


def test_every_renderer():
    s = segment()
    for by, (size, to) in (('vc3d', VC3D), ('atlas', ATLAS), ('mitos', MITOS)):
        d = document(size, [row(to, 20, 10, 90, .05)])
        l = P.layout(d, s)
        F, _ = P.lines(d, s, l)
        assert l.by == by and len(F) == 1 and off(s, F[0], 20, 10) < .5


def test_cropped_turned_mirrored():
    s, (size, to) = segment(), VC3D
    w, h = size
    for how, (x, y), shape in ((dict(by='vc3d', p=[16], off=[100, 200]), (lambda x, y: x - 100, lambda x, y: y - 200), (1800, 900)),
                               (dict(rotate=90), (lambda x, y: y, lambda x, y: w - 1 - x), (h, w)),
                               (dict(flip=1), (lambda x, y: w - 1 - x, lambda x, y: y), size)):
        d = document(shape, [[(x(*q), y(*q)) for q in row(to, 20, 10, 90)]])
        F, _ = P.lines(d, s, P.layout(d, s, **how))
        assert off(s, F[0], 20, 10) < .5


def test_three_nodes_aside_show():
    s, (size, to) = segment(), VC3D
    d = document(size, [[(x + 3 * P16, y) for x, y in row(to, 20, 10, 90)]])
    F, _ = P.lines(d, s, P.layout(d, s))
    assert abs(off(s, F[0], 20, 10) - 3 * 64 * UM) < 1


def test_links_and_holes():
    s, (size, to), mm = segment(), VC3D, 64 * UM / 1000
    d = document(size, [row(to, 20, 10, 60), row(to, 20, 64, 110)], [row(to, 42, 60, 98), row(to, 42, 106, 150)])
    F, lost = P.lines(d, s, P.layout(d, s))
    assert [f['source']['links'] for f in F] == [1, 0, 0]       # over the gap in one line, cut at the hole of the segment
    assert np.allclose([f['mm'] for f in F], [100 * mm, 38 * mm, 44 * mm], atol=.08) and lost['lines'] == 1
    F, _ = P.lines(d, s, P.layout(d, s), join=False)
    assert len(F) == 4
    _, good = P.scan_places(s, np.array([42., 42., 42.]), np.array([98.9, 99.1, 104.]))
    assert good.tolist() == [True, False, True]                 # the hole begins behind node 99 and ends at node 104


def test_a_wrong_size_is_refused():
    s = segment()
    for size in ((3000, 1600), (3200, 1500), (1600, 3200)):
        try:
            P.layout(document(size, [[(10, 10), (900, 12)]]), s)
        except SystemExit as e:
            assert 'does not show the whole segment' in str(e)
        else:
            raise AssertionError(size)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name[5:].replace('_', ' '))
