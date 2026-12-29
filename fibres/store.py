"""Writes fibres: .vcobj (the object store of VC3D), .csv and .obj."""
import csv
import hashlib
import json
import os
import sqlite3
import time
import urllib.parse
import uuid

import numpy as np
from scipy.interpolate import PchipInterpolator

from .rows import Seam, rows

TABLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vcobj_tables.json')
MITOS = 'MITOS, https://github.com/AndreasHad04/mitos'
BOUNDS = 'spatial_regions_insert', 'object_bounds_insert'
# what VC3D keeps between two control points, in the words of the team's own fibre follower
SPAN = dict(
    config=dict(beam_lookahead_steps=2, beam_prune_distance_voxels=1., beam_width=8, cone_angle_degrees=25.,
                cone_angle_step_degrees=5., cone_grid_size=25, cumulative_smoothness_steps=4,
                cumulative_smoothness_tangent_weight=2., endpoint_accept_threshold_base_voxels=20.,
                initial_free_angle_degrees=0., max_step_factor=3., meeting_accept_max_error_ratio=.1,
                smoothness_free_angle_degrees=0., smoothness_normal_weight=.1, smoothness_tangent_weight=10.,
                smoothness_weight=2., step_voxels=4.),
    failure_code='', failure_detail='', fiber_manifest='', interp_goal='cspline', interp_mode='cspline',
    lasagna_failure_code='', lasagna_failure_detail='', meeting_error_base_voxels=None, meeting_error_ratio=None,
    meeting_source='', metadata_version=3, metric=None, msg='mitos', normal_manifest='',
    optimizer='native_fiber_trace3d', tracer_version=2, trace_to_base_scale=1.)
compact = lambda v: json.dumps(v, separators=(',', ':'), sort_keys=True)


def extent(p):
    return dict(zip([f'{m}_{a}' for m in ('min', 'max') for a in 'xyz'], map(float, np.r_[p.min(0), p.max(0)])))


def even(p, every):
    """Points EVERY voxels apart along a line, and its end."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = np.r_[True, np.diff(s) > 1e-3]
    s, p = s[q], p[q]
    return PchipInterpolator(s, p, axis=0)(np.r_[np.arange(0, s[-1] - every / 100, every), s[-1]]) if len(p) > 3 else p


def origin(f, um):
    """What is known of a line: who made it and how, how sure it is, its length, and at how many mm which turn begins"""
    own = dict(model_only=True, made_with=MITOS, method='followed on a flat sheet by a net',
               lowest_chance=round(f['low'], 3), mean_chance=round(f['mean'], 3)) if 'low' in f else {}
    T, s = np.asarray(f['turn']), np.r_[0, np.cumsum(np.linalg.norm(np.diff(f['P'].astype(float), axis=0), axis=1))] * um / 1000
    begins = [[int(T[k]), round(float(s[k]), 3)] for k in np.flatnonzero(np.r_[True, np.diff(T) != 0])]
    # a line that comes out of a store keeps its places
    return dict(dict(own, length_mm=round(f['mm'], 5), turns=begins, voxel_um=um) | f.get('source', {}))


def vcobj(path, fibres, volume, um, counts=()):
    """The tables, indexes and triggers are those of the team's store (version 22), kept in vcobj_tables.json."""
    if os.path.exists(path):
        os.remove(path)
    with open(TABLES) as f:
        T = json.load(f)
    raw = lambda v: bytes.fromhex(v['hex']) if isinstance(v, dict) else v
    c = sqlite3.connect(path)
    virtual = {n for kind, n, sql, _ in T['schema'] if kind == 'table' and 'VIRTUAL' in sql.upper()}
    for kind, n, sql, _ in T['schema']:
        if kind != 'trigger' and not (kind == 'table' and any(n.startswith(v + '_') for v in virtual)):
            c.execute(sql)

    def put(table, row, how='insert'):
        c.execute(f"{how} into {table} ({','.join(row)}) values ({','.join('?' * len(row))})", list(row.values()))

    rows = lambda t: [dict(zip(T['rows'][t][0], map(raw, r))) for r in T['rows'][t][1]]
    for kind, n, sql, _ in T['schema']:
        if n in BOUNDS:         # these two fill the index of places, the others would only write a history
            c.execute(sql)
    now, born, own = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), uuid.uuid4().bytes, uuid.uuid4().bytes
    put('store_identity', dict(singleton=1, uuid=own))
    put('database_identity', dict(singleton=1, uuid=uuid.uuid4().bytes, schema_version=T['user_version']))
    put('store_manifest', dict(rows('store_manifest')[0], commit_sequence=1, generation=born, initial_generation=born,
                               feed_start=0, history_enabled=0))
    for t in ('store_required_features', 'store_write_state', 'table_directory', 'table_key_columns'):
        for r in rows(t):
            put(t, r, 'insert or ignore')
    put('key_allocators', dict(rows('key_allocators')[0], namespace_uuid=own, next_id=len(fibres) + len(counts) + 1))
    columns = {x[1] for x in c.execute("pragma table_info('objects')")}

    def chunk(data):
        h = hashlib.sha256(data).digest()
        put('geometry_chunks', dict(hash=h, data=data), 'insert or ignore')
        return h.hex()

    def book(entries):
        """A table of control points the way the store keeps it: pages of 128, here never more than one."""
        return chunk(compact({'0': chunk(compact(entries).encode())}).encode())

    def thing(i, kind, name, parts, sequences, source, tag, p, author, version):
        """The rows that every object has"""
        u = uuid.uuid4()
        geometry = compact(dict(arrays=parts, attributes={}, coordinate_system='source_xyz', format_version=1, kind=kind, sequences=sequences))
        about = dict(coordinates=dict(scale_factor=1.0, volume_uuid=volume), source=source)
        row = dict(id=i, uuid=u.bytes, state=0, lifecycle_epoch='', kind=kind, name=name, commit_sequence=1,
                   version=1, created_by=author, created_at=now, created_host='',
                   changed_by=author, changed_at=now, changed_host='', approval_state='pending', format_version=version,
                   storage_kind='sqlite', storage_ref=str(u), data_checksum=hashlib.sha256(geometry.encode()).hexdigest(),
                   geometry_manifest=geometry, meta=json.dumps(about, separators=(',', ':')))
        put('objects', {k: v for k, v in row.items() if k in columns})
        put('object_tags', dict(object_id=i, tag=tag))
        put('object_bounds', dict(object_id=i, revision_uuid=u.bytes, **extent(p)))

    def whole(v):
        data = np.ascontiguousarray(v).tobytes()
        return dict(byte_length=len(data), chunks=[chunk(data)], dtype=v.dtype.str, shape=list(v.shape))

    for i, f in enumerate(fibres, 1):
        # to a sixteenth of a voxel, so that the file packs to half the size
        p = (f['P'] if f.get('even') else np.round(16 * even(f['P'].astype(float), 38.4 / um)) / 16).astype('<f8')
        step = max(64, -(-len(p) // 120))
        ends = p[np.unique(np.r_[np.arange(0, len(p), step), len(p) - 1])]
        n, parts = len(ends), {}
        for k, v in (('control_point_ids', np.arange(n).astype('<i8')), ('control_points', ends), ('line_points', p)):
            parts[k] = whole(v)
        spans = {str(j): dict(annotation=dict(inline=dict(segment_to_next=SPAN) if j < n - 1 else {}), row=j) for j in range(n)}
        points = dict(allocated=book({str(j): True for j in range(n)}), identities=book(spans))
        source = origin(f, um)
        thing(i, 'fiber', f['name'], parts, dict(control_points=points, line_points=dict(annotations=None)), source, 'fibers', p,
              source['made_with'].split(',')[0].split(' by ')[0], 4)
        box = {f'bbox_{k}': v for k, v in extent(p).items()}
        put('fibers', dict(object_id=i, family=f.get('family', 'H'), manual_family=0, control_point_count=len(ends),
                           line_point_count=len(p), length=float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()),
                           width=0., width_gap_fraction=.2, optimization_mode='native_fiber_trace3d', **box))
        for part, v, step in (('control_points', ends, len(ends)), ('line_points', p, 256)):
            for a in range(0, max(len(v) - 1, 1), step):
                b = v[a:a + step + 1]
                put('spatial_regions', dict(object_id=i, array_name=part, row_start=a, row_count=len(b), **extent(b)))
    for i, (p, turns, begin) in enumerate(counts, len(fibres) + 1):
        p, n = (np.round(16 * p) / 16).astype('<f8'), len(p)
        said = {str(j): dict(annotation=dict(inline=dict(wind_a=float(v))), row=j) for j, v in enumerate(turns)}
        points = dict(allocated=book({str(j): True for j in range(n)}), identities=book(said))
        thing(i, 'point_collection', f'turns {turns[0]} to {turns[-1]} at plane {p[:, 2].mean():.0f}',
              dict(point_ids=whole(np.arange(n).astype('<i8')), points=whole(p)), dict(points=points),
              dict(winding_is_absolute=False, made_with=MITOS, **begin), 'turns', p, 'MITOS', 0)
        put('spatial_regions', dict(object_id=i, array_name='points', row_start=0, row_count=n, **extent(p)))
    for kind, n, sql, _ in T['schema']:
        if kind == 'trigger' and n not in BOUNDS:
            c.execute(sql)
    c.execute(f"pragma user_version={T['user_version']}")
    c.execute(f"pragma application_id={T['application_id']}")
    c.commit()
    good = c.execute('pragma integrity_check').fetchone()[0]
    c.close()
    if good != 'ok':
        raise SystemExit(f'{path}: {good}')


def read(path, near=None, most=None):
    """The lines of a store that this program has written, and the name of their scan. NEAR tells from the boxes of the lines
    (two corners each, x y z) which of them are wanted."""
    path = path if path.endswith('.vcobj') else path + '.vcobj'
    if not os.path.exists(path):
        raise SystemExit(f'There is no file {path}.')
    c = sqlite3.connect(f'file:{urllib.parse.quote(os.path.abspath(path))}?mode=ro', uri=True)
    chunk = lambda h: c.execute('select data from geometry_chunks where hash=?', (bytes.fromhex(h),)).fetchone()[0]
    out, scans = [], set()
    try:
        B = np.array(c.execute('select object_id, bbox_min_x, bbox_min_y, bbox_min_z, bbox_max_x, bbox_max_y, bbox_max_z '
                               'from fibers order by object_id').fetchall(), float).reshape(-1, 7)
        if near is not None and len(B):
            B = B[near(B[:, 1:4], B[:, 4:])]
        for i in B[:most, 0].astype(int).tolist():
            name, meta, shape, family = c.execute(
                'select o.name, o.meta, o.geometry_manifest, b.family from objects o join fibers b on b.object_id = o.id where o.id = ?',
                (i,)).fetchone()
            a, meta = json.loads(shape)['arrays']['line_points'], json.loads(meta)
            P, q = np.frombuffer(b''.join(map(chunk, a['chunks'])), a['dtype']).reshape(a['shape']), meta['source']
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))] * q['voxel_um'] / 1000
            turns, at = np.array(q['turns']).T
            out.append(dict(P=P, turn=turns.astype(int)[np.searchsorted(at, s + 1e-6, side='right') - 1], mm=q['length_mm'], name=name,
                            family=family, source=q, even=True))
            scans.add(meta['coordinates']['volume_uuid'])
    except (sqlite3.DatabaseError, KeyError, TypeError):
        raise SystemExit(f'{path} is not a store of this version of MITOS, it lacks the turns of its lines.')
    finally:
        c.close()
    if not out and near is None:
        raise SystemExit(f'{path} holds no line.')
    return out, scans.pop() if scans else ''


def seam(path):
    """Where the turns of a set begin, as the rows of its store know it, None when they don't"""
    c = sqlite3.connect(f'file:{urllib.parse.quote(os.path.abspath(path if path.endswith(".vcobj") else path + ".vcobj"))}?mode=ro', uri=True)
    said = [json.loads(m)['source'] for m, in c.execute("select meta from objects where kind = 'point_collection'")]
    c.close()
    said = [s for s in said if 'seam' in s]
    return Seam({tuple(s['seam']) for s in said}, said[0]['seam_step']) if said else None


def table(path, fibres, um):
    """One row a line. Places are z y x in voxels of level 0 of the scan."""
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow('id turn_from turn_to length_mm lowest_chance mean_chance z1 y1 x1 z2 y2 x2'.split())
        for l in fibres:
            a, b = (np.round(l['P'][e][::-1].astype(float), 1).tolist() for e in (0, -1))
            q = origin(l, um)
            w.writerow([l['name'], l['turn'][0], l['turn'][-1], round(l['mm'], 2), q['lowest_chance'], q['mean_chance'], *a, *b])


def obj(path, fibres, um):
    """Lines as text, x y z in voxels of level 0."""
    n = 1
    with open(path, 'w') as f:
        f.write(f'# {MITOS}\n')
        for l in fibres:
            p = even(l['P'].astype(float), 154 / um)
            f.write(f"o {l['name']}\n")
            f.write(''.join('v %.1f %.1f %.1f\n' % tuple(q) for q in p))
            f.write('l ' + ' '.join(map(str, range(n, n + len(p)))) + '\n')
            n += len(p)


def once(fibres):
    """Gives every fibre a name of its own: a second one with the same name gets a b behind it, a third one a c."""
    seen = {}
    for f in fibres:
        name = f['name']
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            f['name'] = name + chr(96 + seen[name])


def write(out, fibres, volume, um):
    out = out[:-6] if out.endswith('.vcobj') else out
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fibres = sorted(fibres, key=lambda f: (f['turn'][0], f['name']))
    once(fibres)
    vcobj(out + '.vcobj', fibres, volume, um, rows(fibres, um))
    table(out + '.csv', fibres, um)
    obj(out + '.obj', fibres, um)
    return [out + e for e in ('.vcobj', '.csv', '.obj')]
