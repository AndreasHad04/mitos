"""mitos: follows papyrus fibres that run round a rolled scroll, on any flat sheet (tifxyz).

    python mitos.py lines SEGMENT SCAN OUT                  every fibre of the sheet
    python mitos.py follow SEGMENT SCAN Z Y X               the fibre at one place, both ways
    python mitos.py place FIBERS.json SEGMENT SCAN OUT      lines that atlas-fiber-2D traced on a flat picture of the sheet
    python mitos.py flat SEGMENT SCAN OUT                   the flat picture for it, 9.6 um a pixel
    python mitos.py merge ONE.vcobj OTHER.vcobj OUT         the lines of both, a fibre that both have is kept once

SEGMENT is a folder with x.tif, y.tif and z.tif, or a folder of such folders, one a turn. Then a fibre goes on over the
end of a turn into the next. SCAN is a zarr on this disk or its address in the public bucket (https:// or s3://).
Places are voxels of level 0 of the scan."""
import argparse
import os
import re
import sys
import time

import numpy as np
import tifffile
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fibres import net as N, place as P, sheet as S, store, surface     # noqa: E402
from fibres.flat import Flat, picture                       # noqa: E402
from fibres.follow import Strip                             # noqa: E402
from fibres.merge import merge                              # noqa: E402
from fibres.scan import Scan                                # noqa: E402


def device(name):
    """An Apple GPU only when asked for, it's hardly tested"""
    return torch.device(name or ('cuda' if torch.cuda.is_available() else 'cpu'))


def volume(a):
    """The name of the scan as a store knows it"""
    found = re.search(r'(20\d{12})', a.scan)
    return a.volume or (found[1] if found else 'scan')


def unsure(sheets, depth=1.):
    for s in sheets.values():
        if depth and not s.sure_side:
            print(f'{s.name}: a small piece, which side is the outside is taken from the way it bends', flush=True)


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
    unsure(sheets)
    joins = surface.Joins(sheets) if len(sheets) > 1 else None
    return dev, scan, net, sheets, joins


def lines(a):
    t0 = time.time()
    dev, scan, net, sheets, joins = ready(a)
    if a.picture:
        pictures(a.out, sheets, scan, dev)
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
    files, mm = store.write(a.out, F, volume(a), scan.um), np.array([f['mm'] for f in F])
    print(f'{len(F)} fibres of {a.least:g} mm and more, {mm.sum() / 1000:.2f} m, middle {np.median(mm):.1f} mm, longest '
          f'{mm.max():.1f} mm, over two turns or more {sum(len(set(f["turn"])) > 1 for f in F)}, {time.time() - t0:.0f} s')
    print('written', *files)


def follow(a):
    t0 = time.time()
    dev, scan, net, sheets, joins = ready(a)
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
        print('written', *store.write(a.out, [f], volume(a), scan.um))


def pictures(out, sheets, scan, dev, depth=0.):
    """The flat picture of every sheet: OUT.tif, or OUT/NAME.tif when there are several. 0 is where nothing is."""
    out = out[:-4] if out.endswith('.tif') else out
    for s in sheets.values():
        f, (rows, cols) = f'{out}.tif' if len(sheets) == 1 else f'{out}/{s.name}.tif', s.ok.shape
        os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
        A = picture(s, scan, 0, rows - 1, 0, cols - 1, dev, [[depth / 9.6]])[0].cpu().numpy()
        tifffile.imwrite(f, A, photometric='minisblack', metadata=None)
        print(f'written {f}, {A.shape[1]} x {A.shape[0]} pixels of 9.6 um', flush=True)


def flat(a):
    dev, scan = device(a.device), Scan(a.scan, a.um or surface.voxel(a.segment), a.level, a.cache)
    sheets = surface.load(a.segment, scan.um, scan.middle)
    unsure(sheets, a.depth)
    pictures(a.out, sheets, scan, dev, a.depth)


def place(a):
    scan = Scan(a.scan, a.um or surface.voxel(a.segment), a.level, a.cache)
    sheets, F, lost, name = surface.load(a.segment, scan.um, scan.middle, fine=False), [], dict(P.NOTHING), volume(a)
    files, traced = P.files(a.fibers, sheets), 0
    if a.picture and len(files) > 1:
        raise SystemExit('--picture is for one segment.')
    unsure(sheets, a.depth)
    for s in sheets.values():
        if re.fullmatch(r'20\d{12}', s.volume) and re.fullmatch(r'20\d{12}', name) and s.volume != name:
            raise SystemExit(f'{s.name} was made on the scan {s.volume}, this is {name}.')
    for t, f in files.items():
        s, doc = sheets[t], P.read(f)
        l = P.layout(doc, s, a.made_by, a.px_per_node, a.offset, a.rotate, a.flip)
        G, L = P.lines(doc, s, l, a.depth, a.least, not a.no_links, a.family)
        many, lost = len(doc['lines']), {k: v + L[k] for k, v in lost.items()}
        traced += many
        print(f'{s.name}: {many} line{"s" * (many > 1)} on a picture of {doc["size"][0]} x {doc["size"][1]} pixels, taken as made by '
              f'{P.MAKERS[l.by]}, {l.p[0]:g}' + (f' x {l.p[1]:g}' if l.p[0] != l.p[1] else '') + f' pixels a node, {l.um:.1f} um a pixel',
              flush=True)
        top = np.array(scan.shape[::-1]) * scan.f
        if G and (np.concatenate([g['P'][[0, -1]] for g in G]) > top).any():
            raise SystemExit(f'{s.name} lies outside of this scan ({" x ".join(str(v) for v in top[::-1])} voxels, z y x). Is it another '
                             'scan, or are its places not voxels of level 0?')
        beside = os.path.join(os.path.dirname(os.path.abspath(f)), 'flatten.tif')
        if a.picture or len(files) == 1 and os.path.exists(beside):
            tell(P.compare(P.load_picture(a.picture or beside, doc), s, l, scan, G, a.depth), l, a) if G else None
        F += G
    if len(files) < len(sheets):
        print(f'no fibers.json for {len(sheets) - len(files)} of {len(sheets)} segments')
    if not F:
        raise SystemExit(f'None of the {traced} lines is {a.least:g} mm or longer on the segment. --least takes a shorter length.')
    out, mm = store.write(a.out, F, name, scan.um), np.array([f['mm'] for f in F])
    around, over = sum(f['family'] == 'H' for f in F), [f['source']['linked_mm'] for f in F if f['source']['links']]
    print(f'{len(F)} line{"s" * (len(F) > 1)}, {mm.sum() / 1000:.2f} m, middle {np.median(mm):.1f} mm, longest {mm.max():.1f} mm. Round '
          f'the scroll (H) {around}, up (V) {len(F) - around}. With gaps that were linked and are run over straight: {len(over)}, '
          f'{sum(over) / 1000:.2f} m in all')
    print(f'left out: {lost["short"]} short of {a.least:g} mm ({lost["short_mm"] / 1000:.2f} m)' + (
        f', {lost["other"]} that are not {a.family}' if lost['other'] else '') + (
        f', {lost["mm"]:.1f} mm of {lost["lines"]} lines where the segment has no nodes, they are cut there' if lost['lines'] else
        '. No line runs over missing nodes'))
    print('written', *out)


def both(a):
    (A, scan), (B, other) = store.read(a.first), store.read(a.second)
    if scan != other:
        raise SystemExit(f'{a.first} lies in the scan {scan}, {a.second} in {other}.')
    um = A[0]['source']['voxel_um']
    F, (one, two) = merge(A, B, um, a.near)
    files, mm, by = store.write(a.out, F, scan, um), np.array([f['mm'] for f in F]), [f['source']['made_with'].split(',')[0] for f in F]
    print(f'{len(A)} and {len(B)} lines. {one} of the first and {two} of the second ran within {a.near:g} mm of a longer one of the '
          'other set over more than half of their length, they are left out')
    print(f'{len(F)} lines, {mm.sum() / 1000:.2f} m, middle {np.median(mm):.1f} mm, longest {mm.max():.1f} mm. '
          + ', '.join(f'{by.count(n)} by {n}' for n in sorted(set(by))))
    print('written', *files)


def tell(c, l, a):
    """What the comparison of picture and scan says. A picture that lies elsewhere ends the program."""
    dx, dy = np.round(c['shift'], 1) + 0.
    near = max(abs(dx), abs(dy)) * l.um < 25
    layer = f'{abs(c["depth"]):.0f} um {"outside" if c["depth"] > 0 else "inside"} of the segment\'s surface'
    if c['depth_best'] > c['best'] + .1 and c['depth_best'] > .3:
        raise SystemExit(f'The picture shows the layer {layer}, there it agrees with the scan by {c["depth_best"]:.2f} of 1, at the '
                         f'depth given by {c["here"]:.2f}. Say --depth {c["depth"]:.0f}')
    if c['best'] < .3 or not near and c['best'] < c['here'] + .1:
        raise SystemExit(f'The picture does not show this segment in this scan, they agree by {c["best"]:.2f} of 1 at best. Is it another '
                         'segment, turned or mirrored (--rotate, --flip), or another layer (--depth)?')
    if not near:
        x, y = (np.array(a.offset or (0, 0)) if a.px_per_node else l.off) + (dx, dy)
        raise SystemExit(f'The picture does not lie where it was put. Moved {abs(dx):g} pixels to the {"right" if dx > 0 else "left"} and '
                         f'{abs(dy):g} {"down" if dy > 0 else "up"} on the segment it agrees with the scan by {c["best"]:.2f} of 1, as given '
                         f'by {c["here"]:.2f}. Try --px-per-node {" ".join(f"{v:g}" for v in l.p)} --offset {x:g} {y:g}')
    print(f'picture and scan agree by {c["here"]:.2f} of 1 at {c["n"]} places on the lines')
    if abs(c['depth'] - a.depth) > 15 and c['depth_best'] > c['here'] + .05:
        print(f'they agree better {layer} ({c["depth_best"]:.2f}): is the picture another layer? Then say --depth {c["depth"]:.0f}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    for name, go in (('lines', lines), ('follow', follow), ('place', place), ('flat', flat)):
        q = sub.add_parser(name)
        q.set_defaults(go=go)
        if name == 'place':
            q.add_argument('fibers', metavar='FIBERS.json', help='from atlas-fiber-2D, or a folder with NAME/fibers.json for a folder of segments')
        q.add_argument('segment')
        q.add_argument('scan')
        if name != 'follow':
            q.add_argument('out', help='name of the files without ending')
        if name in ('lines', 'place'):
            q.add_argument('--least', type=float, default=5., help='shortest line in mm')
        if name == 'lines':
            q.add_argument('--work', help='folder for what is laid flat already, so that a stopped run goes on (OUT.work)')
            q.add_argument('--picture', action='store_true', help='also writes the flat picture, as the command flat does')
        elif name == 'follow':
            for c in 'zyx':
                q.add_argument(c, type=float)
            q.add_argument('--mm', type=float, default=40., help='how far, each way')
            q.add_argument('--out', help='name of the files without ending')
        else:
            q.add_argument('--depth', type=float, default=0., help='um the picture lies outside of the segment, inwards minus')
        if name == 'place':
            q.add_argument('--picture', help='the picture itself, then the command looks up in the scan whether it lies right')
            q.add_argument('--made-by', default='auto', choices=['auto', 'vc3d', 'mitos', 'atlas'], help='else the size of the picture tells')
            q.add_argument('--px-per-node', type=float, nargs='+', metavar='P', help='pixels from node to node of the tifxyz (x y)')
            q.add_argument('--offset', type=float, nargs=2, metavar=('X', 'Y'), help='pixels cut off at the left and at the top')
            q.add_argument('--rotate', type=int, default=0, choices=[0, 90, 180, 270], help='as given to vc_render_tifxyz')
            q.add_argument('--flip', type=int, default=-1, choices=[-1, 0, 1, 2], help='as given to vc_render_tifxyz')
            q.add_argument('--no-links', action='store_true', help='cuts lines at the gaps that atlas-fiber-2D links')
            q.add_argument('--family', default='both', choices=['both', 'H', 'V'], help='only lines that run round the scroll (H) or up (V)')
        if name in ('lines', 'follow'):
            q.add_argument('--sure', type=float, default=.85, help='lines end where the mean chance over 1.5 mm falls under this')
            q.add_argument('--weights', default=os.path.join(HERE, 'weights', 'mitos.safetensors'))
        q.add_argument('--um', type=float, help='size of a voxel of level 0 in micrometres')
        q.add_argument('--level', type=int, help='level of the scan to read')
        q.add_argument('--cache', help='folder that keeps the pieces read from the bucket')
        if name != 'flat':
            q.add_argument('--volume', help='name of the scan in the store, else taken from SCAN')
        if name != 'place':
            q.add_argument('--device', help='cuda, cpu or mps (Apple, hardly tested), else cuda if there is one')
    q = sub.add_parser('merge')
    q.set_defaults(go=both)
    q.add_argument('first', metavar='ONE.vcobj', help='store that lines or place wrote')
    q.add_argument('second', metavar='OTHER.vcobj', help='another one for the same turns')
    q.add_argument('out', help='name of the files without ending')
    q.add_argument('--near', type=float, default=.25, help='mm within which two lines are the same fibre')
    a = p.parse_args()
    a.go(a)


if __name__ == '__main__':
    main()
