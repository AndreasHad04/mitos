"""Writes fibres: .vcobj (the object store of VC3D), .csv and .obj."""
import csv
import hashlib
import json
import os
import sqlite3
import time
import uuid

import numpy as np
from scipy.interpolate import PchipInterpolator

TABLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vcobj_tables.json')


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
    """Points EVERY voxels apart along a line."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = np.r_[True, np.diff(s) > 1e-3]
    s, p = s[q], p[q]
    return PchipInterpolator(s, p, axis=0)(np.arange(0, s[-1], every)) if len(p) > 3 else p


def vcobj(path, fibres, volume, um, author='mitos'):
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
    put('key_allocators', dict(rows('key_allocators')[0], namespace_uuid=own, next_id=len(fibres) + 1))
    columns = {x[1] for x in c.execute("pragma table_info('objects')")}

    def chunk(data):
        h = hashlib.sha256(data).digest()
        put('geometry_chunks', dict(hash=h, data=data), 'insert or ignore')
        return h.hex()

    def book(entries):
        """A table of control points the way the store keeps it: pages of 128, here never more than one."""
        return chunk(compact({'0': chunk(compact(entries).encode())}).encode())

    for i, f in enumerate(fibres, 1):
        p = even(f['P'].astype(float), 38.4 / um).astype('<f8')
        step = max(64, -(-len(p) // 120))
        ends = p[np.unique(np.r_[np.arange(0, len(p), step), len(p) - 1])]
        n, parts = len(ends), {}
        for k, v in (('control_point_ids', np.arange(n).astype('<i8')), ('control_points', ends), ('line_points', p)):
            data = np.ascontiguousarray(v).tobytes()
            parts[k] = dict(byte_length=len(data), chunks=[chunk(data)], dtype=v.dtype.str, shape=list(v.shape))
        spans = {str(j): dict(annotation=dict(inline=dict(segment_to_next=SPAN) if j < n - 1 else {}), row=j) for j in range(n)}
        points = dict(allocated=book({str(j): True for j in range(n)}), identities=book(spans))
        geometry = compact(dict(arrays=parts, attributes={}, coordinate_system='source_xyz', format_version=1, kind='fiber',
                                sequences=dict(control_points=points, line_points=dict(annotations=None))))
        about = dict(coordinates=dict(scale_factor=1.0, volume_uuid=volume),
                     source=f.get('source') or dict(model_only=True, method='followed on a flat sheet by a net',
                                                    lowest_chance=round(f['low'], 3), mean_chance=round(f['mean'], 3)))
        u = uuid.uuid4()
        row = dict(id=i, uuid=u.bytes, state=0, lifecycle_epoch='', kind='fiber', name=f['name'], commit_sequence=1,
                   version=1, created_by=author, created_at=now, created_host='',
                   changed_by=author, changed_at=now, changed_host='', approval_state='pending', format_version=4,
                   storage_kind='sqlite', storage_ref=str(u), data_checksum=hashlib.sha256(geometry.encode()).hexdigest(),
                   geometry_manifest=geometry, meta=json.dumps(about, separators=(',', ':')))
        put('objects', {k: v for k, v in row.items() if k in columns})
        box = {f'bbox_{k}': v for k, v in extent(p).items()}
        put('fibers', dict(object_id=i, family=f.get('family', 'H'), manual_family=0, control_point_count=len(ends),
                           line_point_count=len(p), length=float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()),
                           width=0., width_gap_fraction=.2, optimization_mode='native_fiber_trace3d', **box))
        put('object_tags', dict(object_id=i, tag='fibers'))
        put('object_bounds', dict(object_id=i, revision_uuid=u.bytes, **extent(p)))
        for part, v, step in (('control_points', ends, len(ends)), ('line_points', p, 256)):
            for a in range(0, max(len(v) - 1, 1), step):
                b = v[a:a + step + 1]
                put('spatial_regions', dict(object_id=i, array_name=part, row_start=a, row_count=len(b), **extent(b)))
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


def table(path, fibres):
    """One row a line. Places are z y x in voxels of level 0 of the scan. Lines of another program name it."""
    placed = 'source' in fibres[0]
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(('id turn length_mm family score links linked_mm source' if placed else
                    'id turn_from turn_to length_mm lowest_chance mean_chance').split() + 'z1 y1 x1 z2 y2 x2'.split())
        for l in fibres:
            a, b = (np.round(l['P'][e][::-1].astype(float), 1).tolist() for e in (0, -1))
            q = l.get('source')
            w.writerow([l['name'], l['turn'][0], *(
                (round(l['mm'], 2), l['family'], round(l['score'], 3), q['links'], q['linked_mm'], q['made_with']) if placed else
                (l['turn'][-1], round(l['mm'], 2), round(l['low'], 3), round(l['mean'], 3))), *a, *b])


def obj(path, fibres, um):
    """Lines as text, x y z in voxels of level 0."""
    n = 1
    with open(path, 'w') as f:
        for l in fibres:
            p = even(l['P'].astype(float), 154 / um)
            f.write((f"# {l['source']['made_with']}\n" if 'source' in l else '') + f"o {l['name']}\n")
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


def write(out, fibres, volume, um, author='mitos'):
    out = out[:-6] if out.endswith('.vcobj') else out
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fibres = sorted(fibres, key=lambda f: (f['turn'][0], f['name']))
    once(fibres)
    vcobj(out + '.vcobj', fibres, volume, um, author)
    table(out + '.csv', fibres)
    obj(out + '.obj', fibres, um)
    return [out + e for e in ('.vcobj', '.csv', '.obj')]
