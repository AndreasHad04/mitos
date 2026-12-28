"""mitos: follows papyrus fibres that run round a rolled scroll, on any flat sheet (tifxyz).

    python mitos.py lines SEGMENT SCAN OUT          every fibre of the sheet
    python mitos.py follow SEGMENT SCAN Z Y X       the fibre at one place, both ways

SEGMENT is a folder with x.tif, y.tif and z.tif, or a folder of such folders, one a turn. Then a fibre goes on over the
end of a turn into the next. SCAN is a zarr on this disk or its address in the public bucket (https:// or s3://).
Places are voxels of level 0 of the scan."""
import argparse
import os
import re
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fibres import net as N, sheet as S, store, surface     # noqa: E402
from fibres.flat import Flat                                # noqa: E402
from fibres.follow import Strip                             # noqa: E402
from fibres.scan import Scan                                # noqa: E402


def device(name):
    if name:
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device('cuda')
    return torch.device('mps' if torch.backends.mps.is_available() else 'cpu')


def ready(a):
    """Net, scan, sheets and joins"""
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    dev = device(a.device)
    if dev.type == 'cuda':
        torch.backends.cuda.matmul.allow_tf32 = True
    scan = Scan(a.scan, a.um or surface.voxel(a.segment), a.level, a.cache)
    net, sheets = N.load(a.weights, dev), surface.load(a.segment, scan.um, scan.middle)
    print(f'{len(sheets)} sheet{"s" * (len(sheets) > 1)}, {sum(s.cm2 for s in sheets.values()):.1f} cm2, scan at '
          f'{scan.um * scan.f:.2f} um, on {dev}', flush=True)
    for s in sheets.values():
        if not s.sure_side:
            print(f'{s.name}: a small piece, which side is the outside is taken from the way it bends', flush=True)
    joins = surface.Joins(sheets) if len(sheets) > 1 else None
    found = re.search(r'(20\d{12})', a.scan)
    return dev, scan, net, sheets, joins, a.volume or (found[1] if found else 'scan')


def lines(a):
    t0 = time.time()
    dev, scan, net, sheets, joins, volume = ready(a)
    work, keep = a.work or a.out + '.work', {}
    os.makedirs(work, exist_ok=True)

    def load(t):
        """The profiles of a sheet, laid flat once and kept on the disk when there are several."""
        if t not in sheets:
            return None
        if t not in keep:
            f = f'{work}/flat_{t:03d}.npz'
            if os.path.exists(f):
                z = np.load(f)
                keep[t] = tuple(torch.from_numpy(z[k]).to(dev) for k in 'ASD')
            else:
                s = Flat(sheets[t], scan, dev).whole()
                keep[t] = s.A, s.S, s.D
                if len(sheets) > 1:
                    np.savez(f[:-4] + '.part.npz', **{k: v.cpu().numpy() for k, v in zip('ASD', keep[t])})
                    os.replace(f[:-4] + '.part.npz', f)
            while len(keep) > 4:
                keep.pop(next(iter(keep)))
        return keep[t]

    L = {}
    for t, s in sheets.items():
        f, t1 = f'{work}/lines_{t:03d}.npz', time.time()
        if os.path.exists(f):
            L[t] = dict(np.load(f))
            continue
        L[t] = S.lines(Strip(t, load, joins), net)
        np.savez(f[:-4] + '.part.npz', **L[t])
        os.replace(f[:-4] + '.part.npz', f)
        print(f'{s.name}: {len(L[t]["first"]) - 1} pieces, {len(L[t]["k"]) * S.MM / 1000:.2f} m, {time.time() - t1:.0f} s', flush=True)
    F = S.join(L, sheets, joins, a.sure, a.least)
    if not F:
        raise SystemExit('No fibre was found. Is the piece 10 mm or more along the turn, does it lie on papyrus, and are its places voxels of '
                         'level 0 of this scan?')
    files, mm = store.write(a.out, F, volume, scan.um), np.array([f['mm'] for f in F])
    print(f'{len(F)} fibres of {a.least:g} mm and more, {mm.sum() / 1000:.2f} m, middle {np.median(mm):.1f} mm, longest '
          f'{mm.max():.1f} mm, over two turns or more {sum(len(set(f["turn"])) > 1 for f in F)}, {time.time() - t0:.0f} s')
    print('written', *files)


def follow(a):
    t0 = time.time()
    dev, scan, net, sheets, joins, volume = ready(a)
    f = S.one(sheets, joins, scan, net, dev, np.array([a.x, a.y, a.z], float), a.mm, a.sure)
    print(f'sheet {sheets[f["start"]].name}, {abs(f["depth"]):.0f} um from the place. ' + (
        f'The nearest fibre runs {f["off"]:.0f} um beside it.' if f['found'] else 'No clear fibre here, the way starts at the place itself.'))
    for arm, p in zip(f['arms'], (f['P'][0], f['P'][-1])):
        end = ' '.join(f'{v:.0f}' for v in p[::-1])
        print(f'{arm["mm"]:5.1f} mm to z y x {end}: ' + (
            f'stops there, the chance falls to {arm["at"]:.2f}' if arm['lost'] else 'could go on' if arm['mm'] > a.mm - 1 else 'the sheet ends'))
    if f['mm'] < 1:
        raise SystemExit('No fibre can be followed from here.')
    print(f'{f["mm"]:.1f} mm in all, lowest chance over 1.5 mm {f["low"]:.2f}, mean {f["mean"]:.2f}, '
          f'{scan.read / 1e6:.0f} MB read, {time.time() - t0:.0f} s')
    if a.out:
        print('written', *store.write(a.out, [f], volume, scan.um))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    for name, go in (('lines', lines), ('follow', follow)):
        q = sub.add_parser(name)
        q.set_defaults(go=go)
        q.add_argument('segment')
        q.add_argument('scan')
        if name == 'lines':
            q.add_argument('out', help='name of the files without ending')
            q.add_argument('--least', type=float, default=5., help='shortest line in mm')
            q.add_argument('--work', help='folder for what is laid flat already, so that a stopped run goes on (OUT.work)')
        else:
            for c in 'zyx':
                q.add_argument(c, type=float)
            q.add_argument('--mm', type=float, default=40., help='how far, each way')
            q.add_argument('--out', help='name of the files without ending')
        q.add_argument('--sure', type=float, default=.85, help='lines end where the mean chance over 1.5 mm falls under this')
        q.add_argument('--um', type=float, help='size of a voxel of level 0 in micrometres')
        q.add_argument('--level', type=int, help='level of the scan to read')
        q.add_argument('--cache', help='folder that keeps the pieces read from the bucket')
        q.add_argument('--volume', help='name of the scan in the store, else taken from SCAN')
        q.add_argument('--device', help='cuda, mps or cpu')
        q.add_argument('--weights', default=os.path.join(HERE, 'weights', 'mitos.safetensors'))
    a = p.parse_args()
    a.go(a)


if __name__ == '__main__':
    main()
