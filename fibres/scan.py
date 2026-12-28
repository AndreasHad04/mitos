"""Reads boxes out of a scan: a zarr of version 2, on this disk or in the public bucket."""
import json
import os
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import numpy as np

PIXEL = 9.6     # um, what the net has learned on


class Files:
    """Files under one folder, or under one address."""

    def __init__(self, root, cache=None):
        if root.startswith('s3://'):
            bucket, _, key = root[5:].partition('/')
            root = f'https://{bucket}.s3.amazonaws.com/{key}'
        self.root, self.cache = root.rstrip('/'), cache
        self.far = root.startswith(('http://', 'https://'))
        self.own = threading.local()

    def get(self, name):
        """The bytes of a file, None when there is no such file."""
        path = f'{self.root}/{name}'
        if self.far and self.cache:
            path = os.path.join(self.cache, re.sub(r'^https?://', '', path))
        if not self.far or (self.cache and os.path.exists(path)):
            try:
                with open(path, 'rb') as f:
                    return f.read()
            except FileNotFoundError:
                return None
        data = self.fetch(f'{self.root}/{name}')
        if self.cache and data is not None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            part = f'{path}.{threading.get_ident()}.part'
            with open(part, 'wb') as f:
                f.write(data)
            os.replace(part, path)
        return data

    def fetch(self, url):
        import requests
        for go in range(7):
            try:
                if not hasattr(self.own, 'session'):
                    self.own.session = requests.Session()
                r = self.own.session.get(url, timeout=(10, 60))
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                return r.content
            except requests.RequestException:
                if go == 6:
                    raise
                time.sleep(.5 * 2 ** go)


class Scan:
    """One level of a scan. Places are given in voxels of level 0, x y z, as in tifxyz."""

    def __init__(self, path, um=None, level=None, cache=None, keep_gb=1., threads=16):
        found = re.search(r'(\d+\.\d+)um', path)
        self.um = um or (float(found[1]) if found else None)
        if not self.um:
            raise SystemExit('How large is a voxel of the scan? Give it with --um, in micrometres of level 0.')
        files = Files(path, cache)
        if level is None:
            last = files.root.rsplit('/', 1)[-1]
            level = int(last) if last.isdigit() else int(np.clip(round(np.log2(PIXEL / self.um)), 0, 9))
        meta = files.get('.zarray')
        if meta is None:
            files = Files(f'{path.rstrip("/")}/{level}', cache)
            meta = files.get('.zarray')
        if meta is None:
            raise SystemExit(f'No zarr of version 2 at {path}, level {level}.')
        z = json.loads(meta)
        self.files, self.level, self.f = files, level, 2 ** level
        self.shape, self.C, self.dtype = tuple(z['shape']), tuple(z['chunks']), np.dtype(z['dtype'])
        self.middle = [self.shape[k] * self.f / 2 for k in (2, 1)]      # x y, voxels of level 0
        self.sep, self.order = z.get('dimension_separator', '.'), z['order']
        self.codec = None
        if z['compressor']:
            import numcodecs
            self.codec = numcodecs.get_codec(z['compressor'])
        if self.dtype not in (np.uint8, np.uint16) or z.get('filters'):
            raise SystemExit(f'The scan holds {self.dtype}, only 8 and 16 bit scans can be read.')
        self.pixel = PIXEL / (self.um * self.f)     # a pixel of 9.6 um in voxels of this level
        self.pool, self.have, self.lock = ThreadPoolExecutor(threads), OrderedDict(), threading.Lock()
        self.most, self.read = max(int(keep_gb * 1e9 / np.prod(self.C)), 64), 0

    def place(self, p):
        """Voxels of level 0 to indexes of this level."""
        return (p + .5) / self.f - .5

    def load(self, k):
        data = self.files.get(self.sep.join(map(str, k)))
        if data is None:
            return None
        self.read += len(data)
        if self.codec:
            data = self.codec.decode(data)
        v = np.frombuffer(data, self.dtype).reshape(self.C, order=self.order)
        return v if v.dtype == np.uint8 else (v // 257).astype(np.uint8)

    def touched(self, p, reach):
        """The pieces within REACH voxels of the places p (x y z, indexes of this level)."""
        found = set()
        for d in np.ndindex(2, 2, 2):
            q = np.floor((p + (np.array(d) * 2 - 1) * reach)[:, ::-1] / self.C).astype(np.int64)
            q = q[((q >= 0) & (q * self.C < self.shape)).all(1)]
            code = np.unique((q[:, 0] << 40) + (q[:, 1] << 20) + q[:, 2])
            found.update(zip((code >> 40).tolist(), (code >> 20 & 0xfffff).tolist(), (code & 0xfffff).tolist()))
        return sorted(found)

    def ask(self, keys):
        """Starts to read pieces that are not here yet, forgets the oldest."""
        with self.lock:
            for k in keys:
                if k in self.have:
                    self.have.move_to_end(k)
                else:
                    self.have[k] = self.pool.submit(self.load, k)
            while len(self.have) > max(self.most, len(keys)):
                self.have.popitem(last=False)

    def box(self, lo, hi, keys):
        """The scan from LO to HI, z y x of this level, as far as it lies in the pieces KEYS, else 0."""
        out = np.zeros([int(h) - int(l) for l, h in zip(lo, hi)], np.uint8)
        self.ask(keys)
        with self.lock:
            jobs = [(k, self.have[k]) for k in keys]
        for k, job in jobs:
            v = job.result()
            if v is None:
                continue
            here, there = [], []
            for i, c, l, h in zip(k, self.C, lo, hi):
                a, b = max(i * c, int(l)), min(i * c + c, int(h))
                here.append(slice(max(a - int(l), 0), max(b - int(l), 0)))
                there.append(slice(a - i * c, max(b, a) - i * c))
            out[tuple(here)] = v[tuple(there)]
        return out
