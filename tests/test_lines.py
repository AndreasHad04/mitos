"""A scroll of two turns that this file rolls by itself, with fibres where it says so. Nothing is read from the net.

    python tests/test_lines.py

Asked: is there a line on every fibre and none beside them, do lines go on over the end of the turn, is the fibre's depth
right, does the store hold what the table says, does a stopped run go on, does a scroll without fibres give no line, and
is a segment that jumps from one turn to the other found out. And do the rows that count the turns count right."""
import csv
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
import tifffile
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from fibres import store, turns                             # noqa: E402
from fibres.rows import rows, seam                          # noqa: E402
from fibres.surface import NODE, Sheet                      # noqa: E402

UM, F = 2.4, 4                                              # level 0, and a voxel of the level that is read
STEP, INNER, HIGH, MIDDLE = 64, 300., 640, 420              # voxels: node to node (level 0), radius, height, middle (level 2)
ROWS = [90, 170, 250, 330, 410, 490, 560]                   # where fibres run, voxels of level 2 up the scroll


def radius(turn):
    return INNER + 34 * turn


def way(a, row):
    """Height of a fibre along the turns, it wanders a little"""
    return row + 9 * np.sin(1.3 * a + row)


def build(folder, fibres=True, deep=0.):
    """A scan with a sheet of two turns. The fibres lie DEEP voxels outside of the surface."""
    size = 2 * MIDDLE
    y, x = np.mgrid[:size, :size].astype(np.float32) - MIDDLE
    r, a = np.hypot(x, y), np.mod(np.arctan2(y, x), 2 * np.pi)
    turn = np.round((r - INNER - 34 * a / (2 * np.pi)) / 34)
    off = r - radius(turn + a / (2 * np.pi))
    on = (turn >= 0) & (turn <= 1)
    rng = np.random.default_rng(7)
    V = np.zeros((HIGH, size, size), np.float32)
    sheet = np.where(on, np.exp(-(off / 15) ** 4), 0)
    for z in range(HIGH):
        v = 95 * sheet
        for row in ROWS if fibres else ():
            up = z - way(a + 2 * np.pi * turn, row)
            v = v + 70 * np.where(on, np.exp(-(up / 8) ** 2 - ((off - deep) / 3) ** 2), 0)
        V[z] = v
    V += np.where(V > 5, gaussian_filter(rng.normal(size=V.shape).astype(np.float32), 1.2) * 45, 0)
    V = V.clip(0, 255).astype(np.uint8)
    os.makedirs(f'{folder}/scan.zarr/2')
    with open(f'{folder}/scan.zarr/2/.zarray', 'w') as f:
        json.dump(dict(zarr_format=2, shape=V.shape, chunks=[128] * 3, dtype='|u1', compressor=None, fill_value=0, order='C', filters=None), f)
    for k in np.ndindex(*(-(-n // 128) for n in V.shape)):
        piece = np.zeros((128,) * 3, np.uint8)
        part = V[tuple(slice(i * 128, i * 128 + 128) for i in k)]
        piece[tuple(slice(0, n) for n in part.shape)] = part
        piece.tofile(f'{folder}/scan.zarr/2/' + '.'.join(map(str, k)))
    for t in (0, 1):
        n = int(np.ceil(2 * np.pi * radius(t) * F / STEP))
        a, z = np.meshgrid(np.linspace(0, 2 * np.pi, n + 1), np.arange(2, HIGH - 2, STEP / F))
        R = radius(t + a / (2 * np.pi))
        os.makedirs(f'{folder}/turns/made_t{t:03d}')
        for c, v in zip('xyz', (MIDDLE + R * np.cos(a), MIDDLE + R * np.sin(a), z)):
            tifffile.imwrite(f'{folder}/turns/made_t{t:03d}/{c}.tif', ((v + .5) * F - .5).astype(np.float32))
        with open(f'{folder}/turns/made_t{t:03d}/meta.json', 'w') as f:
            json.dump(dict(format='tifxyz', name=f'made_t{t:03d}', turn=t, voxel_um=UM), f)


def jump(folder, name, across):
    """A segment that lies on turn 0 and goes over to turn 1, along the way (ACROSS) or from one row to the next"""
    n = int(np.ceil(2 * np.pi * radius(0) * F / STEP))
    a, z = np.meshgrid(np.linspace(0, 2 * np.pi, n + 1), np.arange(2, HIGH - 2, STEP / F))
    R = INNER + 34 * (a / (2 * np.pi) + (((a - 3) * 300 / 260 if across else (z - 290) / 180) + 0).clip(0, 1))
    os.makedirs(f'{folder}/{name}')
    for c, v in zip('xyz', (MIDDLE + R * np.cos(a), MIDDLE + R * np.sin(a), z)):
        tifffile.imwrite(f'{folder}/{name}/{c}.tif', ((v + .5) * F - .5).astype(np.float32))


def run(folder, out, *more):
    return subprocess.run([sys.executable, f'{HERE}/mitos.py', 'lines', f'{folder}/turns', f'{folder}/scan.zarr', f'{folder}/{out}',
                           '--device', 'cpu', '--volume', 'made', *more], capture_output=True, text=True)


def judge(folder, out, deep=0.):
    """Share of every fibre with a line within 20 um, share of the lines' way that lies on a fibre, depth, and the lines"""
    lines, scan = store.read(f'{folder}/{out}')
    assert scan == 'made'
    P = np.concatenate([(l['P'] + .5) / F - .5 for l in lines])
    r, a = np.hypot(P[:, 0] - MIDDLE, P[:, 1] - MIDDLE), np.mod(np.arctan2(P[:, 1] - MIDDLE, P[:, 0] - MIDDLE), 2 * np.pi)
    a = a + 2 * np.pi * np.round((r - INNER - 34 * a / (2 * np.pi)) / 34)
    miss = np.stack([P[:, 2] - way(a, row) for row in ROWS])
    near, on = np.abs(miss).argmin(0), np.abs(miss).min(0) * UM * F < 20
    bins = np.linspace(.1, 4 * np.pi - .1, 200)
    have = [np.histogram(a[on & (near == i)], bins)[0] > 0 for i in range(len(ROWS))]
    off = (r - radius(a / (2 * np.pi)))[on]
    return np.array([h.mean() for h in have]), on.mean(), float(np.median(off)) * UM * F, lines


def counts():
    """Lines on a scroll of 14 turns that begin at 70 degrees: do the rows that go outward count every sheet between two points?"""
    rng, F, gap = np.random.default_rng(3), [], 30.
    for turn in range(3, 17):
        for z in np.arange(100, 5000, 42):
            a0 = rng.uniform(0, 360)
            a = np.radians(np.arange(a0, a0 + 45, .5))
            whole = turn + a / (2 * np.pi)                      # a goes from where the turn begins
            r, way = 400 + gap * 4 * whole, a + np.radians(70)
            P, n = np.stack([3000 + r * np.cos(way), 2500 + r * np.sin(way), np.full(len(a), z)], 1), np.floor(whole).astype(int)
            F += [dict(P=P[n == k], turn=n[n == k]) for k in np.unique(n) if (n == k).sum() > 5]      # a fibre ends where the turn does
    begin = seam(F, UM)
    assert begin.step == 1 and np.abs(begin.table[:, 3] - 70).max() < 3, (begin.step, begin.table[:, 3])
    print(f'the turns begin at {np.median(begin.table[:, 3]):.0f} degrees, there a sheet goes on under the next larger number')
    found = rows(F, UM, begin)
    for p, t, _ in found:
        r, a = np.hypot(p[:, 0] - 3000, p[:, 1] - 2500), np.mod(np.arctan2(p[:, 1] - 2500, p[:, 0] - 3000) - np.radians(70), 2 * np.pi)
        true = np.round((r - 400) / gap / 4 - a / (2 * np.pi))
        assert (np.diff(t) > 0).all() and np.array_equal(np.diff(true), np.diff(t)), (t, true)
    print(f'{len(found)} rows outward, {sum(len(t) for _, t, _ in found)} points, every step counts the sheets between them')
    assert len(found) > 50

    def sheet(first, jump):
        """Almost two turns, they begin 200 degrees after their number does. JUMP: goes over to the sheet outside from there on"""
        a, z = np.meshgrid(np.radians(np.arange(200, 900, 1.1)), np.arange(200, 4900, NODE / UM))
        r = 400 + gap * 4 * (first + a / (2 * np.pi)) + gap * 4 * (np.degrees(a) > jump)
        X = np.stack([3000 + r * np.cos(a + np.radians(70)), 2500 + r * np.sin(a + np.radians(70)), z], -1).astype(np.float32)
        return Sheet(X, np.ones(X.shape[:2], bool), UM, 'made', None)

    share, jumps = turns.ask(F, sheet(9, 1e9), begin)
    assert set(share) == {9, 10, 11} and not jumps, (share, jumps)
    for at, two in ((300, (9, 10)), (500, (10, 11))):
        share, jumps = turns.ask(F, sheet(9, at), begin)
        assert jumps and {j[2:4] for j in jumps} == {two} and all(abs(np.median(j[1]) - (at - 200) / 1.1) < 40 for j in jumps), (at, jumps)
    print('a segment that goes past that place stays on its fibres, one that jumps before or behind it is found out')


def main():
    counts()
    with tempfile.TemporaryDirectory() as d:
        build(d + '/one')
        p = run(d + '/one', 'lines')
        assert p.returncode == 0, p.stdout + p.stderr
        found, right, depth, lines = judge(d + '/one', 'lines')
        print(f'{len(lines)} lines. Of each fibre {" ".join(f"{v:.2f}" for v in found)} has a line, {right:.2f} of the way of the lines '
              f'lies on a fibre, {depth:+.0f} um from the depth of the fibres')
        assert found.min() > .8 and right > .95 and abs(depth) < 10
        over = sum(len(set(l['turn'])) > 1 for l in lines)
        print(f'{over} lines go on over the end of the first turn')
        assert over >= len(ROWS) - 2
        with open(d + '/one/lines.csv') as f:
            table = {r['id']: float(r['length_mm']) for r in csv.DictReader(f)}
        assert len(table) == len(lines) and all(abs(table[l['name']] - l['mm']) < .01 for l in lines)

        # a run that was stopped behind the first turn gives the same lines, another setting may not go on in the same folder
        first = [l['P'] for l in lines]
        os.remove(d + '/one/lines.work/lines_001.npz')
        assert run(d + '/one', 'lines').returncode == 0
        again = [l['P'] for l in store.read(d + '/one/lines')[0]]
        assert len(first) == len(again) and all(np.array_equal(x, y) for x, y in zip(first, again))
        p = run(d + '/one', 'lines', '--least', '7')
        assert p.returncode and 'another run' in p.stderr
        print('a stopped run goes on, a folder of another run is refused')

        ask = lambda s: subprocess.run([sys.executable, f'{HERE}/mitos.py', 'turns', f'{d}/one/{s}', f'{d}/one/lines.vcobj'],
                                       capture_output=True, text=True).stdout
        jump(d + '/one', 'across', True)
        jump(d + '/one', 'up', False)
        says = ask('across')
        print(says.strip())
        at = [int(v) for v in re.search(r'from turn 0 to turn 1 at rows \d+ to \d+, columns (\d+) to (\d+)', says).groups()]
        n = 3 / (2 * np.pi) * np.ceil(2 * np.pi * radius(0) * F / STEP)
        assert says.count('goes from') == 1 and n - 5 < at[0] <= at[1] < n + 30
        says = ask('up')
        print(says.strip())
        assert says.count('goes from') == 1 and 'from turn 0 to turn 1' in says
        says = ask('turns')
        assert 'goes from' not in says and says.count('stays on its fibres') == 2, says
        print('both turns as they are stay on their fibres')

        build(d + '/deep', deep=4.)
        assert run(d + '/deep', 'lines').returncode == 0
        found, right, depth, _ = judge(d + '/deep', 'lines')
        print(f'fibres 38 um outside of the surface: {found.mean():.2f} of them has a line, {right:.2f} on a fibre, depth {depth:+.0f} um')
        assert found.mean() > .8 and right > .95 and 24 < depth < 52

        build(d + '/none', fibres=False)
        p = run(d + '/none', 'lines')
        length = 0. if p.returncode else sum(l['mm'] for l in store.read(d + '/none/lines')[0])
        print(f'the same scroll without fibres: {length:.0f} mm of line, with them {sum(l["mm"] for l in lines):.0f} mm')
        assert length < .05 * sum(l['mm'] for l in lines)
    print('all right')


if __name__ == '__main__':
    main()
