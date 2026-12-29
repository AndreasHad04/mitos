"""mitos: finds the papyrus fibres that run round a rolled scroll, on any flat sheet (tifxyz).

    python mitos.py lines SEGMENT SCAN OUT                  every fibre of the sheet
    python mitos.py turns SEGMENT LINES.vcobj               which turn it lies on, and where it jumps to another
    python mitos.py follow SEGMENT SCAN Z Y X               the fibre at one place, both ways

SEGMENT is a folder with x.tif, y.tif and z.tif, or a folder of such folders, one a turn. Then a fibre goes on over the
end of a turn into the next. SCAN is a zarr on this disk or its address in the public bucket (https:// or s3://).
Places are voxels of level 0 of the scan."""
import argparse
import hashlib
import json
import os
import re
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flatnet                                              # noqa: E402
from fibres import net as N, sheet as S, store, surface, turns as TURNS     # noqa: E402
from fibres.flat import picture                             # noqa: E402
from fibres.scan import Scan                                # noqa: E402


def volume(a):
    """The name of the scan as a store knows it"""
    found = re.search(r'(20\d{12})', a.scan)
    return a.volume or (found[1] if found else 'scan')


def ready(a):
    """Device, scan, sheets and how the turns follow each other"""
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if a.threads:
        torch.set_num_threads(a.threads)
    dev = torch.device(a.device or ('cuda' if torch.cuda.is_available() else 'cpu'))
    if dev.type == 'cuda':
        torch.backends.cuda.matmul.allow_tf32 = True
    scan = Scan(a.scan, a.um or surface.voxel(a.segment), a.level, a.cache)
    sheets = surface.load(a.segment, scan.um, scan.middle)
    print(f'{len(sheets)} sheet{"s" * (len(sheets) > 1)}, {sum(s.cm2 for s in sheets.values()):.1f} cm2, scan at '
          f'{scan.um * scan.f:.2f} um, on {dev}', flush=True)
    for s in sheets.values():
        if not s.sure_side:
            print(f'{s.name}: a small piece, which side is the outside is taken from the way it bends', flush=True)
    return dev, scan, sheets, surface.Joins(sheets) if len(sheets) > 1 else None


def same_run(a, work):
    """The lines of every turn are kept in WORK. It has to belong to this segment, scan, net and setting."""
    with open(a.weights, 'rb') as f:
        net = hashlib.sha256(f.read()).hexdigest()[:16]
    this = dict(segment=os.path.abspath(a.segment), scan=a.scan.rstrip('/'), net=net, least=a.least, depth=a.depth)
    note = f'{work}/run.json'
    if os.path.exists(note):
        with open(note) as f:
            if json.load(f) != this:
                raise SystemExit(f'{work} holds the lines of another run. Take another OUT, or another folder with --work.')
    else:
        os.makedirs(work, exist_ok=True)
        with open(note, 'w') as f:
            json.dump(this, f, indent=1)


def lines(a):
    t0 = time.time()
    net = flatnet.load(a.weights, torch.device('cpu'))
    dev, scan, sheets, joins = ready(a)
    net, found, work = net.to(dev), {}, a.work or a.out + '.work'
    if joins:
        same_run(a, work)
    for t, s in sheets.items():
        f, t1 = f'{work}/lines_{t:03d}.npz', time.time()
        if joins and os.path.exists(f):
            found[t] = flatnet.saved(f)
            continue
        maps, _ = flatnet.maps(net, s, scan, picture, dev, a.depth, a.tile)
        found[t] = flatnet.draw(maps, s, net.settings, a.depth, a.least)
        if joins:
            flatnet.save(f, found[t])
            print(f'{s.name}: {len(found[t])} lines, {time.time() - t1:.0f} s', flush=True)
    F = flatnet.join(found, sheets, joins, a.least)
    if not F:
        raise SystemExit('No fibre was found. Does the segment lie on papyrus, does its inner face look to the middle of the scroll, and are '
                         'its places voxels of level 0 of this scan?')
    files, mm = store.write(a.out, F, volume(a), scan.um), np.array([f['mm'] for f in F])
    print(f'{len(F)} fibres of {a.least:g} mm and more, {mm.sum() / 1000:.2f} m, middle {np.median(mm):.1f} mm, longest '
          f'{mm.max():.1f} mm, over the end of a turn {sum(len(set(f["turn"])) > 1 for f in F)}, {time.time() - t0:.0f} s')
    print('written', *files)


def turns(a):
    F, scan = store.read(a.lines, most=1)
    um, folders = F[0]['source']['voxel_um'], surface.folders(a.segment)
    F, _ = store.read(a.lines, TURNS.beside(surface.read(folders[0], um)) if len(folders) == 1 else None)
    begin = store.seam(a.lines)
    for d in folders:
        print(*TURNS.tell(F, d, um, scan, begin), sep='\n', flush=True)


def follow(a):
    t0 = time.time()
    net = N.load(a.weights, torch.device('cpu'))
    dev, scan, sheets, joins = ready(a)
    f = S.one(sheets, joins, scan, net.to(dev), dev, np.array([a.x, a.y, a.z], float), a.mm, a.sure)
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
        print('written', *store.write(a.out, [f], volume(a), scan.um))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    q = sub.add_parser('turns')
    q.set_defaults(go=turns)
    q.add_argument('segment')
    q.add_argument('lines', help='the store of a scroll, .vcobj')
    for name, go in (('lines', lines), ('follow', follow)):
        q = sub.add_parser(name)
        q.set_defaults(go=go)
        q.add_argument('segment')
        q.add_argument('scan')
        if name == 'lines':
            q.add_argument('out', help='name of the files without ending')
            q.add_argument('--least', type=float, default=5., help='shortest line in mm')
            q.add_argument('--depth', type=float, default=0., help='um the net looks outside of the segment, inwards minus')
            q.add_argument('--tile', type=int, default=768, help='pixels the net sees at once, 512 is slower and needs less memory')
            q.add_argument('--work', help='folder that keeps the lines of every turn, so that a stopped run goes on (OUT.work)')
        else:
            for c in 'zyx':
                q.add_argument(c, type=float)
            q.add_argument('--mm', type=float, default=40., help='how far, each way')
            q.add_argument('--sure', type=float, default=.85, help='the line ends where the mean chance over 1.5 mm falls under this')
            q.add_argument('--out', help='name of the files without ending')
        q.add_argument('--weights', default=os.path.join(HERE, 'weights', ('flatnet' if name == 'lines' else 'follow') + '.safetensors'))
        q.add_argument('--um', type=float, help='size of a voxel of level 0 in micrometres')
        q.add_argument('--level', type=int, help='level of the scan to read')
        q.add_argument('--cache', help='folder that keeps the pieces read from the bucket')
        q.add_argument('--volume', help='name of the scan in the store, else taken from SCAN')
        q.add_argument('--device', help='cuda or cpu, else cuda if there is one')
        q.add_argument('--threads', type=int, default=0, help='for the processor')
    a = p.parse_args()
    a.go(a)


if __name__ == '__main__':
    main()
