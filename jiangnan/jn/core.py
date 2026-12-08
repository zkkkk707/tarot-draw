"""江南十二境 · 核心工具库：网格构建器、噪声、矩阵、实例化。"""
import bpy
import math
import numpy as np
from mathutils import Matrix

TAU = math.tau


# ----------------------------------------------------------------- 颜色/矩阵
def srgb(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
    return (lin[0], lin[1], lin[2], a)


def T(x=0.0, y=0.0, z=0.0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m


def S(x=1.0, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    m = np.eye(4); m[0, 0], m[1, 1], m[2, 2] = x, y, z; return m


def RZ(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c; return m


def RX(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c; return m


def RY(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c; return m


def axis_rot(axis, a):
    """绕任意轴旋转(4x4)。"""
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s = math.cos(a), math.sin(a); C = 1 - c
    m = np.eye(4)
    m[:3, :3] = [[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                 [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                 [z * x * C - y * s, z * y * C + x * s, c + z * z * C]]
    return m


def xf(V, M):
    V = np.asarray(V, dtype=np.float64).reshape(-1, 3)
    return V @ M[:3, :3].T + M[:3, 3]


def to_bl(M):
    return Matrix(np.asarray(M).tolist())


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ----------------------------------------------------------------- 噪声
def _hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + int(seed) * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return h


def perlin2(x, y, seed=0, px=0, py=0):
    """二维梯度噪声，范围约[-1,1]；px/py 为整数周期(0=不周期)。"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    xi = np.floor(x).astype(np.int64); yi = np.floor(y).astype(np.int64)
    fx = x - xi; fy = y - yi
    u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)

    def g(ix, iy, dx, dy):
        if px: ix = np.mod(ix, px)
        if py: iy = np.mod(iy, py)
        a = _hash2(ix, iy, seed) * (TAU / 4294967296.0)
        return np.cos(a) * dx + np.sin(a) * dy

    n00 = g(xi, yi, fx, fy); n10 = g(xi + 1, yi, fx - 1, fy)
    n01 = g(xi, yi + 1, fx, fy - 1); n11 = g(xi + 1, yi + 1, fx - 1, fy - 1)
    return (n00 + u * (n10 - n00) + v * ((n01 + u * (n11 - n01)) - (n00 + u * (n10 - n00)))) * 1.41


def fbm2(x, y, seed=0, octaves=5, lac=2.0, gain=0.5, px=0, py=0, ridged=False):
    tot = 0.0; amp = 1.0; norm = 0.0; f = 1.0
    for o in range(octaves):
        n = perlin2(x * f, y * f, seed + o * 17, int(px * f) if px else 0, int(py * f) if py else 0)
        if ridged:
            n = 1.0 - np.abs(n); n = n * n * 2 - 1
        tot = tot + amp * n; norm += amp
        amp *= gain; f *= lac
    return tot / norm


def noise3(P, seed=0, freq=1.0):
    """便宜的三维伪噪声（随机方向正弦叠加），用于块面扰动。"""
    rng = np.random.default_rng(seed)
    P = np.asarray(P, float) * freq
    out = np.zeros(len(P))
    for k in range(6):
        d = rng.normal(size=3); d /= np.linalg.norm(d)
        f = 1.0 + k * 0.7; ph = rng.uniform(0, TAU)
        out += np.sin(P @ d * f * 2.2 + ph) / f
    return out / 2.0


# ----------------------------------------------------------------- 网格构建器
class MB:
    """累积式网格构建器（顶点/四边形/三角形/材质槽）。"""

    def __init__(self):
        self.V = []; self.Q = []; self.Tr = []
        self.Qm = []; self.Tm = []; self.Qs = []; self.Ts = []
        self.n = 0

    def add(self, verts, quads=None, tris=None, mat=0, smooth=True):
        verts = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
        if quads is not None and len(quads):
            q = np.asarray(quads, dtype=np.int64).reshape(-1, 4) + self.n
            self.Q.append(q); self.Qm.append(np.full(len(q), mat, np.int32)); self.Qs.append(np.full(len(q), smooth, bool))
        if tris is not None and len(tris):
            t = np.asarray(tris, dtype=np.int64).reshape(-1, 3) + self.n
            self.Tr.append(t); self.Tm.append(np.full(len(t), mat, np.int32)); self.Ts.append(np.full(len(t), smooth, bool))
        self.V.append(verts); self.n += len(verts)
        return self

    def arrays(self):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        Q = np.concatenate(self.Q) if self.Q else np.zeros((0, 4), np.int64)
        Tr = np.concatenate(self.Tr) if self.Tr else np.zeros((0, 3), np.int64)
        Qm = np.concatenate(self.Qm) if self.Qm else np.zeros(0, np.int32)
        Tm = np.concatenate(self.Tm) if self.Tm else np.zeros(0, np.int32)
        Qs = np.concatenate(self.Qs) if self.Qs else np.zeros(0, bool)
        Ts = np.concatenate(self.Ts) if self.Ts else np.zeros(0, bool)
        return V, Q, Tr, Qm, Tm, Qs, Ts

    def merge(self, other, M=None, mat_map=None):
        V, Q, Tr, Qm, Tm, Qs, Ts = other.arrays()
        if M is not None:
            V = xf(V, M)
            if np.linalg.det(M[:3, :3]) < 0:
                Q = Q[:, ::-1]; Tr = Tr[:, ::-1]
        if mat_map is not None:
            mm = np.asarray(mat_map, np.int32); Qm = mm[Qm]; Tm = mm[Tm]
        if len(Q):
            self.Q.append(Q + self.n); self.Qm.append(Qm); self.Qs.append(Qs)
        if len(Tr):
            self.Tr.append(Tr + self.n); self.Tm.append(Tm); self.Ts.append(Ts)
        self.V.append(V); self.n += len(V)
        return self

    def transform(self, M):
        V, Q, Tr, Qm, Tm, Qs, Ts = self.arrays()
        V = xf(V, M)
        if np.linalg.det(M[:3, :3]) < 0:
            Q = Q[:, ::-1]; Tr = Tr[:, ::-1]
        self.V = [V]; self.Q = [Q] if len(Q) else []; self.Tr = [Tr] if len(Tr) else []
        self.Qm = [Qm] if len(Q) else []; self.Tm = [Tm] if len(Tr) else []
        self.Qs = [Qs] if len(Q) else []; self.Ts = [Ts] if len(Tr) else []
        return self

    # ---- 基础体
    def box(self, c, s, M=None, mat=0, smooth=False):
        c = np.asarray(c, float); s = np.asarray(s, float) / 2
        v = np.array([[(i & 1) * 2 - 1, (i >> 1 & 1) * 2 - 1, (i >> 2 & 1) * 2 - 1] for i in range(8)], float) * s + c
        if M is not None: v = xf(v, M)
        q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        return self.add(v, q, mat=mat, smooth=smooth)

    def grid(self, P, mat=0, wrap_u=False, wrap_v=False, flip=False, smooth=True):
        P = np.asarray(P, float); nu, nv = P.shape[:2]
        idx = np.arange(nu * nv).reshape(nu, nv)
        iu = np.arange(nu) if wrap_u else np.arange(nu - 1)
        iv = np.arange(nv) if wrap_v else np.arange(nv - 1)
        I, J = np.meshgrid(iu, iv, indexing='ij')
        I1 = (I + 1) % nu; J1 = (J + 1) % nv
        q = np.stack([idx[I, J], idx[I1, J], idx[I1, J1], idx[I, J1]], -1).reshape(-1, 4)
        if flip: q = q[:, ::-1]
        return self.add(P.reshape(-1, 3), q, mat=mat, smooth=smooth)

    def lathe(self, prof, n=32, mat=0, M=None, smooth=True, a0=0.0, a1=TAU):
        """prof: [(r,z)...] 自下而上（外侧）。绕Z旋转。"""
        prof = np.asarray(prof, float)
        full = abs(a1 - a0 - TAU) < 1e-6
        k = n if full else n + 1
        th = a0 + (a1 - a0) * np.arange(k) / n
        P = np.stack([np.outer(prof[:, 0], np.cos(th)), np.outer(prof[:, 0], np.sin(th)),
                      np.repeat(prof[:, 1][:, None], k, 1)], -1)
        if M is not None: P = xf(P, M).reshape(P.shape)
        return self.grid(P, mat=mat, wrap_v=full, smooth=smooth)

    def cyl(self, p0, p1, r0, r1=None, n=12, caps=True, mat=0, smooth=True):
        p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
        r1 = r0 if r1 is None else r1
        d = p1 - p0; L = np.linalg.norm(d); d = d / max(L, 1e-9)
        a = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
        u = np.cross(a, d); u /= np.linalg.norm(u); w = np.cross(d, u)
        th = TAU * np.arange(n) / n
        ring = np.outer(np.cos(th), u) + np.outer(np.sin(th), w)
        P = np.stack([p0 + ring * r0, p1 + ring * r1], 1)  # (n,2,3)
        self.grid(P, mat=mat, wrap_u=True, smooth=smooth)
        if caps:
            for (c, r, fl) in ((p0, r0, True), (p1, r1, False)):
                if r <= 1e-6: continue
                v = np.vstack([c + ring * r, c])
                t = [(i, (i + 1) % n, n) for i in range(n)]
                if fl: t = [(b, a_, c_) for (a_, b, c_) in t]
                self.add(v, tris=t, mat=mat, smooth=False)
        return self

    def tube(self, pts, r, n=8, mat=0, caps=True, smooth=True, closed=False):
        pts = np.asarray(pts, float); m = len(pts)
        r = np.broadcast_to(np.asarray(r, float), (m,))
        tan = np.gradient(pts, axis=0)
        if closed:
            tan = (np.roll(pts, -1, 0) - np.roll(pts, 1, 0))
        tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
        a = np.array([0, 0, 1.0]) if abs(tan[0][2]) < 0.9 else np.array([1.0, 0, 0])
        u = np.cross(a, tan[0]); u /= np.linalg.norm(u)
        th = TAU * np.arange(n) / n
        P = np.zeros((m, n, 3))
        for i in range(m):
            if i:
                u = u - tan[i] * (u @ tan[i]); u /= max(np.linalg.norm(u), 1e-9)
            w = np.cross(tan[i], u)
            P[i] = pts[i] + (np.outer(np.cos(th), u) + np.outer(np.sin(th), w)) * r[i]
        self.grid(P, mat=mat, wrap_v=True, wrap_u=closed, smooth=smooth, flip=True)
        if caps and not closed:
            for (i, fl) in ((0, False), (m - 1, True)):
                if r[i] <= 1e-6: continue
                v = np.vstack([P[i], pts[i]])
                t = [(k, (k + 1) % n, n) for k in range(n)]
                if fl: t = [(b, a_, c_) for (a_, b, c_) in t]
                self.add(v, tris=t, mat=mat, smooth=False)
        return self

    def prism(self, poly, z0, z1, mat=0, M=None, smooth=False, cap=True):
        """凸多边形(逆时针)拉伸。"""
        poly = np.asarray(poly, float); n = len(poly)
        v = np.vstack([np.c_[poly, np.full(n, z0)], np.c_[poly, np.full(n, z1)]])
        if M is not None: v = xf(v, M)
        q = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(v, q, mat=mat, smooth=smooth)
        if cap:
            c0 = np.r_[poly.mean(0), z0]; c1 = np.r_[poly.mean(0), z1]
            if M is not None: c0 = xf(c0, M)[0]; c1 = xf(c1, M)[0]
            self.add(np.vstack([v[:n], c0]), tris=[((i + 1) % n, i, n) for i in range(n)], mat=mat, smooth=False)
            self.add(np.vstack([v[n:], c1]), tris=[(i, (i + 1) % n, n) for i in range(n)], mat=mat, smooth=False)
        return self

    def quadstrip(self, A, B, mat=0, smooth=True, flip=False):
        """两条等长折线之间的带状面。"""
        P = np.stack([np.asarray(A, float), np.asarray(B, float)], 1)
        return self.grid(P, mat=mat, smooth=smooth, flip=flip)

    # ---- 输出
    def build(self, name, mats=(), coll=None, parent=None, M=None, hide=False):
        V, Q, Tr, Qm, Tm, Qs, Ts = self.arrays()
        me = bpy.data.meshes.new(name)
        nq, nt = len(Q), len(Tr)
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
        me.loops.add(nq * 4 + nt * 3)
        me.loops.foreach_set('vertex_index', np.concatenate([Q.ravel(), Tr.ravel()]).astype(np.int32))
        me.polygons.add(nq + nt)
        ls = np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32)
        me.polygons.foreach_set('loop_start', ls)
        me.polygons.foreach_set('material_index', np.concatenate([Qm, Tm]).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.concatenate([Qs, Ts]))
        for m in mats: me.materials.append(m)
        me.update(calc_edges=True)
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        if parent is not None: ob.parent = parent
        if M is not None: ob.matrix_world = to_bl(M) if parent is None else ob.matrix_world;
        if M is not None and parent is not None: ob.matrix_local = to_bl(M)
        if hide: ob.hide_render = True; ob.hide_viewport = True
        return ob


# ----------------------------------------------------------------- 场景辅助
def new_coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def empty(name, coll=None, parent=None, M=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 2.0
    (coll or bpy.context.scene.collection).objects.link(e)
    if parent is not None: e.parent = parent
    if M is not None: e.matrix_local = to_bl(M)
    return e


def instance(proto, mats, name, coll, parent=None):
    """共享网格数据的实例；mats 为 4x4 列表（相对 parent 的局部矩阵）。"""
    out = []
    me = proto.data
    for i, M in enumerate(mats):
        o = bpy.data.objects.new(f"{name}.{i:04d}", me)
        coll.objects.link(o)
        if parent is not None: o.parent = parent
        o.matrix_local = to_bl(M)
        out.append(o)
    return out


def set_vis(ob, camera=True, diffuse=True, glossy=True, shadow=True, transmission=True, scatter=True):
    ob.visible_camera = camera; ob.visible_diffuse = diffuse; ob.visible_glossy = glossy
    ob.visible_shadow = shadow; ob.visible_transmission = transmission; ob.visible_volume_scatter = scatter
