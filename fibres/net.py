"""The net that says how a fibre goes on.

It sees 96 profiles along the way (48 behind, 48 ahead, 77 um apart) by 96 rows (9.6 um), straightened on the way so far
and on its slope ahead: eight depths, the grey of three depths, the share of papyrus, and where the way is known already.
For every profile it gives how likely the fibre runs at each row, and its depth."""
import json
import os

import torch
import torch.nn as nn
import torch.nn.functional as F

V = 96


class Block(nn.Module):
    def __init__(s, a, b, drop=0.):
        super().__init__()
        s.a, s.b = nn.Conv2d(a, b, 3, padding=1), nn.Conv2d(b, b, 3, padding=1)
        s.n1, s.n2 = nn.GroupNorm(8, b), nn.GroupNorm(8, b)
        s.r = nn.Conv2d(a, b, 1) if a != b else nn.Identity()
        s.d = nn.Dropout2d(drop)

    def forward(s, x):
        h = F.silu(s.n1(s.a(x)))
        return F.silu(s.r(x) + s.n2(s.b(s.d(h))))


class Attention(nn.Module):
    def __init__(s, c, n=12, heads=8):
        super().__init__()
        s.p = nn.Parameter(torch.zeros(1, n * n, c))
        s.l = nn.ModuleList([nn.TransformerEncoderLayer(c, heads, 2 * c, .1, 'gelu', batch_first=True, norm_first=True)
                             for _ in range(2)])

    def forward(s, x):
        b, c, h, w = x.shape
        y = x.flatten(2).transpose(1, 2) + s.p
        for l in s.l:
            y = l(y)
        return x + y.transpose(1, 2).reshape(b, c, h, w)


class Net(nn.Module):
    def __init__(s, inputs=14, w=(48, 96, 160, 224), drop=.1):
        super().__init__()
        s.i = Block(inputs, w[0])
        s.d = nn.ModuleList([Block(w[i], w[i + 1], drop) for i in range(3)])
        s.m = Attention(w[3])
        s.u = nn.ModuleList([Block(w[i + 1] + w[i], w[i], drop) for i in (2, 1, 0)])
        s.o = nn.Conv2d(w[0], 2, 1)

    def forward(s, x):
        h = [s.i(x)]
        for d in s.d:
            h.append(d(F.max_pool2d(h[-1], 2)))
        y = s.m(h[-1])
        for k, u in enumerate(s.u):
            y = u(torch.cat([F.interpolate(y, scale_factor=2, mode='nearest'), h[2 - k]], 1))
        o = s.o(y)
        return o[:, 0], o[:, 1]


def load(path, dev):
    if not os.path.exists(path):
        raise SystemExit(f'There are no weights at {path}.')
    from safetensors import safe_open
    with safe_open(path, framework='pt', device='cpu') as f:
        w = json.loads((f.metadata() or {}).get('widths', '[48, 96, 160, 224]'))
        weights = {k: f.get_tensor(k) for k in f.keys()}
    net = Net(w=tuple(w)).to(dev).to(memory_format=torch.channels_last)
    net.load_state_dict(weights)
    return net.eval()


def crops(A, S, D, H, k, base, known, shift):
    """What the net sees. A, S: 12 depths x profiles x rows, D: profiles x rows. k: profile numbers (lines x 96, -1 for
    none), base: row of the way at each, known: where the way is given, shift: which eight of the twelve depths."""
    n, dev = A.shape[1] * H, base.device
    v = torch.arange(V, device=dev).float() - V // 2
    y = base[:, :, None] + v[None, None]
    i = torch.floor(y)
    f = y - i
    i = i.long()
    g = (k[:, :, None] >= 0) & (i >= 0) & (i < H - 1)
    q = torch.where(g, k[:, :, None] * H + i, 0)
    A, S, D = A.reshape(-1), S.reshape(-1), D.reshape(-1)
    first = (2 + shift)[:, None, None] * n
    get = lambda P, w: torch.where(g, P[w].float() * (1 - f) + P[w + 1].float() * f, 0)
    out = [get(A, q + first + c * n) / 32 for c in range(8)]
    out += [sum(get(S, q + first + c * n) for c in cc) / len(cc) / 100 for cc in ((0, 1, 2), (3, 4), (5, 6, 7))]
    out.append(get(D, q) / 255)
    here = known[:, :, None].float().expand(-1, -1, V)
    return torch.stack(out + [here, here * torch.exp(-(v / 2.5) ** 2 / 2)[None, None]], 1)
