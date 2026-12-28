"""Checks of `merge`, no scan needed: python tests/test_merge.py, or pytest."""
import csv
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fibres import store        # noqa: E402
from fibres.merge import merge  # noqa: E402

UM = 2.4


def line(name, start, length, height=0., out=0., turn=5):
    """A straight fibre, all in mm: where it starts, how long it is, how high it lies and how far outside"""
    x = np.arange(start, start + length + .01, .08)
    P = np.stack([x, np.full(len(x), 5 + out), np.full(len(x), 9 + height)], 1) * 1000 / UM
    return dict(P=P, turn=np.full(len(x), turn), mm=float(x[-1] - x[0]), name=name, low=.9, mean=.95)


def names(A, B):
    return sorted(f['name'] for f in merge(A, B, UM)[0])


def test_the_longer_one_stays():
    assert names([line('a', 0, 20)], [line('b', 5, 12, .1)]) == ['a']
    assert names([line('a', 5, 12)], [line('b', 0, 20, .1)]) == ['b']


def test_other_fibres_stay():
    assert names([line('a', 0, 20)], [line('b', 0, 12, .3)]) == ['a', 'b']                  # .3 mm beside
    assert names([line('a', 0, 20)], [line('b', 14, 15, .1)]) == ['a', 'b']                 # beside it on 6 of 15 mm
    assert names([line('a', 0, 20)], [line('b', 0, 12, 0, .15, turn=6)]) == ['a', 'b']      # on the next turn
    assert names([line('a', 0, 20), line('c', 0, 12, .1)], []) == ['a', 'c']                # both of one set


def test_left_out_only_beside_a_kept_one():
    A, B = [line('a', 0, 30), line('c', 28, 15)], [line('b', 12, 29, .1)]
    assert names(A, B) == ['a', 'c']        # b goes because of a, so c, that lies beside b, has to stay


def test_a_line_over_two_turns():
    long = line('a', 0, 20)
    long['turn'][120:] = 6
    assert names([long], [line('b', 2, 6, .1), line('c', 12, 6, .1, turn=6), line('d', 12, 6, .1)]) == ['a', 'd']


def test_through_the_files():
    with tempfile.TemporaryDirectory() as d:
        long = line('t5_1', 0, 20)
        long['turn'][120:] = 6
        other = line('t5_atlas2D_1', 3, 9, .4)
        other = {k: v for k, v in other.items() if k not in ('low', 'mean')} | dict(source=dict(made_with='net by somebody', score=.7, links=2))
        for name, f in (('one', long), ('two', other)):
            store.write(f'{d}/{name}', [f], '20250101000000', UM)
        (A, scan), (B, _) = store.read(f'{d}/one.vcobj'), store.read(f'{d}/two')
        assert scan == '20250101000000' and np.allclose(A[0]['P'][[0, -1]], long['P'][[0, -1]]) and abs(A[0]['mm'] - long['mm']) < 1e-4
        assert set(A[0]['turn'][:240].tolist()) == {5} and set(A[0]['turn'][256:].tolist()) == {6}
        store.write(f'{d}/both', merge(A, B, UM)[0], scan, UM)
        rows = {r['id']: r for n in ('one', 'two', 'both') for r in csv.DictReader(open(f'{d}/{n}.csv'))}
        both = list(csv.DictReader(open(f'{d}/both.csv')))
        assert [r['source'] for r in both] == ['MITOS, https://github.com/AndreasHad04/mitos', 'net by somebody'] and rows[both[1]['id']] == both[1]
        assert (both[0]['turn_from'], both[0]['turn_to'], both[0]['score'], both[1]['score'], both[1]['lowest_chance']) == ('5', '6', '', '0.7', '')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name[5:].replace('_', ' '))
