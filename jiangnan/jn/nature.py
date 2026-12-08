"""江南十二境 · 自然元素：树木、竹、石、荷、云片。全部为真实几何（枝干 + 叶片面片）。"""
import math
import numpy as np
from .core import MB, T, S, RZ, RX, RY, TAU, xf, noise3

_ico = {}


def icosphere(sub=2):
    if sub in _ico: return _ico[sub]
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    v = [np.array(p, float) / np.linalg.norm(p) for p in v]
    for _ in range(sub):
        cache = {}; nf = []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                p = v[a] + v[b]; v.append(p / np.linalg.norm(p)); cache[k] = len(v) - 1
            return cache[k]

        for (a, b, c) in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    _ico[sub] = (np.array(v), np.array(f))
    return _ico[sub]


def blob(mb, c, r, seed=0, sub=2, squash=(1, 1, 0.8), rough=0.28, freq=1.6, mat=0, flat_bottom=None):
    V, F = icosphere(sub)
    d = 1 + rough * noise3(V, seed, freq) + rough * 0.4 * noise3(V, seed + 5, freq * 2.7)
    P = V * d[:, None] * r * np.asarray(squash)
    if flat_bottom is not None: P[:, 2] = np.maximum(P[:, 2], flat_bottom)
    mb.add(P + np.asarray(c), tris=F, mat=mat)
    return mb


def cards(mb, centers, size, rng, mat=0, aspect=1.0, normal=None, tilt=0.6):
    """随机朝向的小面片（树叶/花瓣）。normal 给定时大致垂直于 normal。"""
    n = len(centers)
    if n == 0: return mb
    size = np.broadcast_to(np.asarray(size, float), (n,))
    if normal is None:
        nrm = rng.normal(size=(n, 3))
    else:
        nrm = np.asarray(normal, float) + rng.normal(size=(n, 3)) * tilt
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    u = np.cross(nrm, rng.normal(size=(n, 3))); u /= np.linalg.norm(u, axis=1, keepdims=True)
    w = np.cross(nrm, u)
    u = u * (size * 0.5)[:, None]; w = w * (size * 0.5 * aspect)[:, None]
    c = np.asarray(centers, float)
    V = np.stack([c - u, c - w * 0.9, c + u, c + w * 0.9], 1)  # 菱形叶
    mb.add(V.reshape(-1, 3), np.arange(4 * n).reshape(n, 4), mat=mat, smooth=False)
    return mb


def _blob_surface(c, r, squash, rng, n, seed, rough=0.28, freq=1.6, out=1.03):
    d = rng.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    k = 1 + rough * noise3(d, seed, freq)
    return np.asarray(c) + d * (k * r * out)[:, None] * np.asarray(squash), d


def _curve(p0, p1, bend, n=6):
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    s = np.linspace(0, 1, n)[:, None]
    return p0 + (p1 - p0) * s + np.asarray(bend, float) * (4 * s * (1 - s))


def tree_broadleaf(seed=0, h=7.0, spread=3.2, clumps=7, n_cards=200, card=0.44):
    """阔叶树：材质槽 [树皮, 深叶, 浅叶]。"""
    rng = np.random.default_rng(seed); mb = MB()
    lean = rng.normal(0, 0.06 * h, 2)
    top = np.array([lean[0], lean[1], h * 0.6])
    trunk = _curve((0, 0, -0.3), top, (rng.normal(0, 0.05 * h), rng.normal(0, 0.05 * h), 0), 7)
    mb.tube(trunk, np.linspace(0.045 * h, 0.018 * h, 7), n=8, mat=0)
    for k in range(clumps):
        if k == 0:
            c = top + (0, 0, h * 0.28); r = spread * 0.5
        else:
            a = TAU * k / (clumps - 1) + rng.uniform(-0.4, 0.4); rad = spread * rng.uniform(0.45, 0.85)
            c = np.array([lean[0] * 0.6 + rad * math.cos(a), lean[1] * 0.6 + rad * math.sin(a), h * rng.uniform(0.5, 0.82)])
            r = spread * rng.uniform(0.34, 0.5)
        sq = (1, 1, rng.uniform(0.6, 0.8))
        st = trunk[rng.integers(3, 6)]
        mb.tube(_curve(st, c - (0, 0, r * 0.3), (0, 0, rng.uniform(0.1, 0.5)), 5), np.linspace(0.016 * h, 0.006 * h, 5), n=5, mat=0)
        blob(mb, c, r * 0.86, seed * 13 + k, sub=2, squash=sq, mat=1)
        P, d = _blob_surface(c, r, sq, rng, n_cards, seed * 13 + k)
        cards(mb, P, card * rng.uniform(0.7, 1.3, n_cards), rng, mat=2, aspect=0.6, normal=d, tilt=0.8)
    return mb


def tree_pine(seed=0, h=9.0):
    """宋画意趣的层叠松。材质槽 [树皮, 深针, 浅针]。"""
    rng = np.random.default_rng(seed); mb = MB()
    bend = (rng.normal(0, 0.08 * h), rng.normal(0, 0.08 * h), 0)
    top = np.array([rng.normal(0, 0.05 * h), rng.normal(0, 0.05 * h), h])
    trunk = _curve((0, 0, -0.3), top, bend, 12)
    mb.tube(trunk, np.linspace(0.035 * h, 0.01 * h, 12), n=8, mat=0)
    levels = rng.integers(5, 8)
    for k in range(levels):
        f = 0.42 + 0.58 * k / (levels - 1)
        base = trunk[min(11, int(f * 11))]
        a = k * 2.4 + rng.uniform(-0.5, 0.5); rad = h * (0.3 - 0.2 * f) * rng.uniform(0.8, 1.2)
        c = base + np.array([rad * math.cos(a), rad * math.sin(a), rng.uniform(-0.1, 0.25)])
        if k == levels - 1: c = top + (0, 0, 0.1)
        r = h * (0.24 - 0.1 * f) * rng.uniform(0.85, 1.2)
        mb.tube(_curve(base, c, (0, 0, 0.25), 4), np.linspace(0.012 * h, 0.005 * h, 4), n=5, mat=0)
        sq = (1, 1, 0.42)
        blob(mb, c, r * 0.9, seed * 7 + k, sub=2, squash=sq, mat=1, rough=0.35)
        P, d = _blob_surface(c, r, sq, rng, 240, seed * 7 + k, rough=0.35)
        P[:, 2] += rng.uniform(0, 0.12, len(P))
        cards(mb, P, 0.55, rng, mat=2, aspect=0.3, normal=d * (1, 1, 0.2) + (0, 0, 0.9), tilt=0.5)
    return mb


def tree_willow(seed=0, h=7.5, strands=120):
    """垂柳：弯曲主枝 + 垂丝 + 细叶。材质槽 [树皮, 柳丝, 柳叶]。"""
    rng = np.random.default_rng(seed); mb = MB()
    lean = np.array([rng.normal(0, 0.5), rng.normal(0, 0.5), 0])
    fork = np.array([lean[0], lean[1], h * 0.45])
    mb.tube(_curve((0, 0, -0.3), fork, lean * 0.5, 6), np.linspace(0.05 * h, 0.03 * h, 6), n=8, mat=0)
    tips = []
    nb = 6
    for k in range(nb):
        a = TAU * k / nb + rng.uniform(-0.3, 0.3); rad = h * rng.uniform(0.32, 0.5)
        end = fork + np.array([rad * math.cos(a), rad * math.sin(a), h * rng.uniform(0.3, 0.5)])
        br = _curve(fork, end, (0, 0, h * 0.18), 9)
        mb.tube(br, np.linspace(0.026 * h, 0.006 * h, 9), n=6, mat=0)
        tips.append(br)
        # 次级枝
        for j in (4, 6):
            a2 = a + rng.uniform(-1.0, 1.0); e2 = br[j] + np.array([math.cos(a2), math.sin(a2), 0.25]) * h * 0.2
            b2 = _curve(br[j], e2, (0, 0, h * 0.05), 5); mb.tube(b2, np.linspace(0.01 * h, 0.004 * h, 5), n=4, mat=0); tips.append(b2)
    lp = []; ln = []
    for s in range(strands):
        br = tips[rng.integers(len(tips))]
        f = rng.uniform(0.35, 1.0); i = f * (len(br) - 1); i0 = int(i); i1 = min(i0 + 1, len(br) - 1)
        p = br[i0] + (br[i1] - br[i0]) * (i - i0)
        L = min(rng.uniform(0.35, 0.62) * h, p[2] - 0.5)
        if L < 0.6: continue
        dr = rng.normal(0, 0.12, 2)
        m = 9; t = np.linspace(0, 1, m)
        pts = np.c_[p[0] + dr[0] * t + 0.12 * np.sin(t * 5 + s), p[1] + dr[1] * t + 0.12 * np.cos(t * 4 + s), p[2] - L * t ** 0.85]
        w = np.array([0.012, 0.0, 0.0])
        mb.quadstrip(pts - w, pts + w, mat=1, smooth=False)
        k = int(L * 14)
        tt = rng.uniform(0.05, 1.0, k); idx = tt * (m - 1); a0 = idx.astype(int); a1 = np.minimum(a0 + 1, m - 1)
        q = pts[a0] + (pts[a1] - pts[a0]) * (idx - a0)[:, None]
        q[:, :2] += rng.normal(0, 0.05, (k, 2))
        lp.append(q)
    if lp:
        lp = np.vstack(lp)
        cards(mb, lp, rng.uniform(0.16, 0.26, len(lp)), rng, mat=2, aspect=0.2, normal=np.tile((0.0, 0.0, 1.0), (len(lp), 1)) * 0 + rng.normal(size=(len(lp), 3)) * (1, 1, 0.15), tilt=0.2)
    return mb


def tree_peach(seed=0, h=3.4):
    """桃花树。材质槽 [树皮, 花, 叶]。"""
    rng = np.random.default_rng(seed); mb = MB()
    ends = []

    def grow(p, d, L, r, depth):
        e = p + d * L
        mb.tube(_curve(p, e, rng.normal(0, 0.1 * L, 3), 4), np.linspace(r, r * 0.6, 4), n=5, mat=0)
        if depth == 0: ends.append(e); return
        for _ in range(rng.integers(2, 4)):
            nd = d + rng.normal(0, 0.55, 3); nd[2] = abs(nd[2]) * 0.7 + 0.2; nd /= np.linalg.norm(nd)
            grow(e, nd, L * 0.68, r * 0.6, depth - 1)

    grow(np.array([0, 0, -0.2]), np.array([rng.normal(0, 0.1), rng.normal(0, 0.1), 1.0]), h * 0.36, 0.045 * h, 3)
    pts = []
    for e in ends:
        pts.append(e + rng.normal(0, 0.3, (60, 3)))
    pts = np.vstack(pts)
    cards(mb, pts, rng.uniform(0.12, 0.2, len(pts)), rng, mat=1, aspect=0.9)
    sel = pts[rng.random(len(pts)) < 0.25] + rng.normal(0, 0.05, (0, 3)).sum()
    cards(mb, sel + rng.normal(0, 0.1, sel.shape), 0.16, rng, mat=2, aspect=0.4)
    return mb


def bamboo(seed=0, h=8.0, leaves=1.0):
    """竹：带节竹竿 + 侧枝 + 披针形竹叶。材质槽 [竹竿, 竹节, 竹叶]。"""
    rng = np.random.default_rng(seed); mb = MB()
    lean = rng.uniform(0.02, 0.1) * h; la = rng.uniform(0, TAU)
    nseg = int(h / 0.36)
    r0 = rng.uniform(0.035, 0.05)
    pts = []; rad = []
    for i in range(nseg + 1):
        f = i / nseg
        c = np.array([lean * f ** 2.2 * math.cos(la), lean * f ** 2.2 * math.sin(la), f * h])
        pts.append(c); rad.append(r0 * (1 - 0.72 * f ** 1.5))
    pts = np.array(pts); rad = np.array(rad)
    # 每节：竹竿段 + 竹节环
    P2 = []; R2 = []
    for i in range(nseg):
        P2 += [pts[i], pts[i] * 0.94 + pts[i + 1] * 0.06, pts[i] * 0.06 + pts[i + 1] * 0.94]
        R2 += [rad[i] * 1.16, rad[i], rad[i + 1]]
    P2.append(pts[-1]); R2.append(rad[-1])
    mb.tube(np.array(P2), np.array(R2), n=7, mat=0)
    for i in range(1, nseg, 1):
        mb.cyl(pts[i] - (0, 0, 0.012), pts[i] + (0, 0, 0.012), rad[i] * 1.22, n=7, mat=1, caps=False)
    lp = []; ld = []
    for i in range(int(nseg * 0.38), nseg + 1):
        nb = 2 if i < nseg else 3
        for b in range(nb):
            a = rng.uniform(0, TAU); L = rng.uniform(0.5, 1.25) * (1.15 - 0.5 * i / nseg)
            d = np.array([math.cos(a), math.sin(a), rng.uniform(0.25, 0.7)]); d /= np.linalg.norm(d)
            br = _curve(pts[i], pts[i] + d * L, (0, 0, -0.18 * L), 5)
            mb.tube(br, np.linspace(0.007, 0.003, 5), n=4, mat=0, caps=False)
            k = int(rng.integers(7, 13) * leaves)
            tt = rng.uniform(0.3, 1.0, k); idx = tt * 4; a0 = idx.astype(int); a1 = np.minimum(a0 + 1, 4)
            q = br[a0] + (br[a1] - br[a0]) * (idx - a0)[:, None]
            dd = np.tile(d, (k, 1)) + rng.normal(0, 0.5, (k, 3)); dd[:, 2] -= 0.5
            dd /= np.linalg.norm(dd, axis=1, keepdims=True)
            lp.append(q + dd * 0.13); ld.append(dd)
    lp = np.vstack(lp); ld = np.vstack(ld); n = len(lp)
    L = rng.uniform(0.24, 0.36, n); wd = L * 0.14
    side = np.cross(ld, rng.normal(size=(n, 3)) * 0.3 + (0, 0, 1)); side /= np.linalg.norm(side, axis=1, keepdims=True)
    V = np.stack([lp - ld * (L / 2)[:, None], lp - ld * (L * 0.1)[:, None] - side * wd[:, None], lp + ld * (L / 2)[:, None], lp - ld * (L * 0.1)[:, None] + side * wd[:, None]], 1)
    mb.add(V.reshape(-1, 3), np.arange(4 * n).reshape(n, 4), mat=2, smooth=False)
    return mb


def rock(seed=0, size=1.0, sub=3, taihu=False):
    rng = np.random.default_rng(seed); mb = MB()
    sq = (rng.uniform(0.8, 1.3), rng.uniform(0.7, 1.1), rng.uniform(0.6, 1.5) if taihu else rng.uniform(0.5, 0.9))
    blob(mb, (0, 0, size * sq[2] * 0.6), size, seed, sub=sub, squash=sq, rough=0.5 if taihu else 0.32, freq=2.6 if taihu else 1.5, flat_bottom=-0.2)
    return mb


def lotus_patch(seed=0, n=40, radius=4.0, flowers=6):
    """荷叶丛：波状叶盘 + 叶柄 + 花苞/莲花。材质槽 [荷叶, 茎, 花瓣]。"""
    rng = np.random.default_rng(seed); mb = MB()
    for i in range(n):
        a = rng.uniform(0, TAU); rr = radius * math.sqrt(rng.uniform(0, 1))
        x, y = rr * math.cos(a), rr * math.sin(a)
        R = rng.uniform(0.32, 0.62); hz = rng.choice([0.02, 0.02, rng.uniform(0.25, 0.75)])
        nr, nth = 5, 18
        rs = np.linspace(0.0, 1, nr)[:, None]; th = (TAU * np.arange(nth) / nth)[None, :]
        wave = 0.09 * R * np.sin(th * rng.integers(4, 7) + rng.uniform(0, 6)) * rs ** 2
        cup = (0.22 if hz > 0.1 else 0.02) * R * rs ** 2
        tilt = rng.uniform(-0.25, 0.25) if hz > 0.1 else 0.0
        P = np.stack([x + R * rs * np.cos(th), y + R * rs * np.sin(th), hz + cup + wave + tilt * R * rs * np.cos(th)], -1)
        mb.grid(P, mat=0, wrap_v=True)
        if hz > 0.1: mb.cyl((x, y, -0.3), (x, y, hz), 0.014, n=5, mat=1, caps=False)
    for i in range(flowers):
        a = rng.uniform(0, TAU); rr = radius * math.sqrt(rng.uniform(0, 1)) * 0.9
        x, y = rr * math.cos(a), rr * math.sin(a); hz = rng.uniform(0.5, 0.95)
        mb.cyl((x, y, -0.3), (x, y, hz), 0.012, n=5, mat=1, caps=False)
        if rng.random() < 0.5:
            mb.lathe([(0.0, hz - 0.02), (0.06, hz + 0.04), (0.07, hz + 0.1), (0.04, hz + 0.19), (0.0, hz + 0.24)], n=8, mat=2, M=T(x, y, 0))
        else:
            for ring, (k, op, ln) in enumerate(((7, 0.9, 0.16), (6, 0.5, 0.15))):
                for j in range(k):
                    b = TAU * j / k + ring * 0.4
                    d = np.array([math.cos(b) * op, math.sin(b) * op, 1.0]); d /= np.linalg.norm(d)
                    side = np.array([-math.sin(b), math.cos(b), 0]) * 0.045
                    c = np.array([x, y, hz])
                    mb.add([c, c + d * ln * 0.55 - side, c + d * ln, c + d * ln * 0.55 + side], [(0, 1, 2, 3)], mat=2, smooth=False)
    return mb


def reeds(seed=0, n=60, radius=2.0, h=1.6):
    """芦苇丛。材质槽 [叶]。"""
    rng = np.random.default_rng(seed); mb = MB()
    for i in range(n):
        a = rng.uniform(0, TAU); rr = radius * math.sqrt(rng.uniform(0, 1))
        p = np.array([rr * math.cos(a), rr * math.sin(a), -0.1])
        d = np.array([rng.normal(0, 0.25), rng.normal(0, 0.25), 1.0]); L = h * rng.uniform(0.6, 1.2)
        pts = _curve(p, p + d * L, (rng.normal(0, 0.15), rng.normal(0, 0.15), 0), 5)
        w = np.array([math.cos(a + 1.3), math.sin(a + 1.3), 0]) * 0.02
        mb.quadstrip(pts - w * np.linspace(1, 0.1, 5)[:, None], pts + w * np.linspace(1, 0.1, 5)[:, None], mat=0, smooth=False)
    return mb


def cloud_sheet(mb, cx, cy, z, sx, sy, rot=0.0, mat=0):
    c, s = math.cos(rot), math.sin(rot)
    v = [(cx + (-sx * c - -sy * s), cy + (-sx * s + -sy * c), z), (cx + (sx * c - -sy * s), cy + (sx * s + -sy * c), z),
         (cx + (sx * c - sy * s), cy + (sx * s + sy * c), z), (cx + (-sx * c - sy * s), cy + (-sx * s + sy * c), z)]
    mb.add(v, [(0, 1, 2, 3)], mat=mat, smooth=False)
    return mb
