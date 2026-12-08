"""江南十二境 · 东方立体装置：
  · 天心月洞门（多层木雕万向环 + 两扇半月花窗门）
  · 盛放西湖与临安的巨型木雕托盘 + 提梁
  · 三重"环形世界"（内壁承载山水的万向环）
材质槽：[木, 铜, 金, 暗]
"""
import math
import numpy as np
from scipy.spatial import Voronoi
from .core import MB, T, S, RZ, RX, RY, TAU, xf, fbm2, perlin2, smooth

WOODM, BRZ, GOLDM, DARKM = range(4)

# 月洞门各环定义：(内半径, 外半径, 厚度)
GATE_R = 2.4
RINGS = [(2.4, 3.35, 0.9), (3.6, 5.45, 0.36), (5.7, 7.65, 0.5), (7.9, 9.95, 0.36), (10.2, 12.8, 0.62)]
YOKE = (13.05, 13.7, 0.8)


def _annulus_solid(mb, ri, ro, th, mat=WOODM, n=128, top=True, bottom=True):
    h = th / 2
    mb.lathe([(ro, -h), (ro, h)], n=n, mat=mat)
    P = np.array([(ri, h), (ri, -h)]); mb.lathe(P, n=n, mat=mat)
    if top: mb.lathe([(ro, h), (ri, h)], n=n, mat=mat, smooth=False)
    if bottom: mb.lathe([(ri, -h), (ro, -h)], n=n, mat=mat, smooth=False)


def _polar_bar(mb, p, q, width, depth, mat=DARKM, z=0.0):
    """极坐标(θ,r)两点间的木条；长弧自动细分。"""
    (a0, r0), (a1, r1) = p, q
    n = max(1, int(abs(a1 - a0) * max(r0, r1) / 0.5))
    for i in range(n):
        ta, tb = i / n, (i + 1) / n
        A = np.array([(r0 + (r1 - r0) * ta) * math.cos(a0 + (a1 - a0) * ta), (r0 + (r1 - r0) * ta) * math.sin(a0 + (a1 - a0) * ta)])
        B = np.array([(r0 + (r1 - r0) * tb) * math.cos(a0 + (a1 - a0) * tb), (r0 + (r1 - r0) * tb) * math.sin(a0 + (a1 - a0) * tb)])
        L = np.linalg.norm(B - A); ang = math.atan2(B[1] - A[1], B[0] - A[0]); c = (A + B) / 2
        mb.box((0, 0, 0), (L + width * 0.6, width, depth), M=T(c[0], c[1], z) @ RZ(ang), mat=mat)


def gate_frame():
    """G0：月洞门门框（线脚 + 铜嵌环 + 铜钉）。"""
    ri, ro, th = RINGS[0]; h = th / 2; mb = MB()
    prof = [(ri, -h), (ro, -h), (ro, h * 0.45), (ro - 0.12, h * 0.75), (ro - 0.3, h * 0.75), (ro - 0.36, h * 0.6),
            (ri + 0.42, h * 0.6), (ri + 0.36, h), (ri + 0.12, h), (ri, h * 0.8), (ri, -h)]
    mb.lathe(prof, n=160, mat=WOODM)
    mb.lathe([(ri + 0.5, h * 0.6), (ri + 0.53, h * 0.72), (ri + 0.6, h * 0.72), (ri + 0.63, h * 0.6)], n=160, mat=BRZ)
    mb.lathe([(ri - 0.02, -h * 0.4), (ri - 0.05, -h * 0.2), (ri - 0.05, h * 0.3), (ri - 0.02, h * 0.5)][::-1], n=160, mat=BRZ)
    for k in range(36):
        a = TAU * k / 36
        mb.lathe([(0.0, h * 0.6 + 0.07), (0.045, h * 0.6 + 0.045), (0.07, h * 0.6)][::-1], n=10, mat=BRZ, M=T((ro - 0.2) * math.cos(a), (ro - 0.2) * math.sin(a), 0))
    return mb


def door_leaf(side=1):
    """半月花窗门扇。局部原点 = 铰链（门洞边缘 side*GATE_R 处），铰链轴沿 Y。"""
    mb = MB(); R = GATE_R - 0.06; d = 0.07; s = side
    a = np.linspace(-math.pi / 2, math.pi / 2, 41) if s > 0 else np.linspace(math.pi / 2, 3 * math.pi / 2, 41)
    mb.tube(np.c_[R * np.cos(a), R * np.sin(a), np.zeros(41)], 0.07, n=8, mat=WOODM)
    mb.box((s * 0.06, 0, 0), (0.1, 2 * R, 0.12), mat=WOODM)
    cell = 0.36

    def inside(x, y):
        return (s * x > 0.08) and (x * x + y * y < (R - 0.06) ** 2)

    segs = []
    for sgn in (1, -1):
        for k in np.arange(-2 * R, 2 * R + 1e-6, cell):
            run = []
            for t in np.linspace(-R, R, 161):
                x = k + sgn * t
                if inside(x, t): run.append((x, t))
                else:
                    if len(run) > 1: segs.append((run[0], run[-1]))
                    run = []
            if len(run) > 1: segs.append((run[0], run[-1]))
    for (p, q) in segs:
        p = np.array(p); q = np.array(q); L = np.linalg.norm(q - p)
        if L < 0.1: continue
        c = (p + q) / 2; ang = math.atan2(q[1] - p[1], q[0] - p[0])
        mb.box((0, 0, 0), (L + 0.03, 0.034, d), M=T(c[0], c[1], 0) @ RZ(ang), mat=DARKM)
    mb.lathe([(0.0, 0.1), (0.1, 0.08), (0.16, 0.045), (0.17, 0.0)][::-1], n=16, mat=BRZ, M=T(s * 0.42, 0, 0))
    for yy in (-0.55, 0.55):
        mb.cyl((s * (R + 0.02), yy - 0.14, 0), (s * (R + 0.02), yy + 0.14, 0), 0.07, n=8, mat=BRZ)
    mb.transform(T(-s * GATE_R, 0, 0))
    return mb


def lattice_ring(idx, pattern='fret', seed=0):
    ri, ro, th = RINGS[idx]; mb = MB(); rim = 0.2
    _annulus_solid(mb, ri, ri + rim, th); _annulus_solid(mb, ro - rim, ro, th)
    a_in, a_out = ri + rim, ro - rim; d = 0.15; w = 0.06
    if pattern == 'fret':
        n = 36; r1 = a_in + (a_out - a_in) * 0.33; r2 = a_in + (a_out - a_in) * 0.67
        for k in range(n):
            a0 = TAU * k / n; a1 = TAU * (k + 1) / n; am = (a0 + a1) / 2; q = (a1 - a0) / 4
            _polar_bar(mb, (a0, a_in), (a0, a_out), w, d)
            if k % 2 == 0:
                _polar_bar(mb, (a0, r1), (a0 + 3 * q, r1), w, d); _polar_bar(mb, (a0 + 3 * q, r1), (a0 + 3 * q, r2), w, d)
                _polar_bar(mb, (a0 + q, r2), (a0 + 3 * q, r2), w, d); _polar_bar(mb, (a0 + q, r2), (a0 + q, a_out), w, d)
            else:
                _polar_bar(mb, (a1, r2), (a1 - 3 * q, r2), w, d); _polar_bar(mb, (a1 - 3 * q, r2), (a1 - 3 * q, r1), w, d)
                _polar_bar(mb, (a1 - q, r1), (a1 - 3 * q, r1), w, d); _polar_bar(mb, (a1 - q, r1), (a1 - q, a_in), w, d)
    else:  # 冰裂纹（极坐标 Voronoi，θ 向周期）
        rng = np.random.default_rng(seed)
        rm = (a_in + a_out) / 2; Lc = TAU * rm; Wd = a_out - a_in
        npt = int(Lc * Wd / 0.42)
        pts = np.c_[rng.uniform(0, Lc, npt), rng.uniform(0, Wd, npt)]
        allp = np.vstack([pts, pts + (Lc, 0), pts - (Lc, 0), pts * (1, -1), pts * (1, -1) + (0, 2 * Wd),
                          pts * (1, -1) + (Lc, 0), pts * (1, -1) - (Lc, 0), pts * (1, -1) + (Lc, 2 * Wd), pts * (1, -1) + (-Lc, 2 * Wd)])
        vor = Voronoi(allp)
        for (i, j) in vor.ridge_vertices:
            if i < 0 or j < 0: continue
            p, q = vor.vertices[i], vor.vertices[j]
            if not (-1e-3 <= p[1] <= Wd + 1e-3 and -1e-3 <= q[1] <= Wd + 1e-3): continue
            if not (0 <= (p[0] + q[0]) / 2 < Lc): continue
            _polar_bar(mb, (p[0] / rm, a_in + p[1]), (q[0] / rm, a_in + q[1]), w * 0.8, d)
    # 铜钉
    for k in range(24):
        a = TAU * (k + 0.5) / 24
        for rr in (ri + rim / 2, ro - rim / 2):
            mb.lathe([(0.0, th / 2 + 0.05), (0.04, th / 2 + 0.03), (0.055, th / 2)][::-1], n=8, mat=BRZ, M=T(rr * math.cos(a), rr * math.sin(a), 0))
    return mb


def _relief_landscape(U, V, seed):
    """山水浮雕高度场：层峦 + 如意云。U∈[0,2π) V∈[0,1]（内→外）。"""
    h = np.zeros_like(U)
    per = 24
    for k, (base, amp, fr, lvl) in enumerate(((0.62, 0.2, 1.0, 0.07), (0.46, 0.2, 1.7, 0.14), (0.3, 0.16, 2.6, 0.2))):
        u = U / TAU * per * fr
        ridge = base + amp * fbm2(u, np.full_like(u, k * 3.7), seed + k, octaves=4, px=int(per * fr), ridged=True) * 0.9
        inside = smooth(0.0, 0.035, ridge - V)
        # 山体皴纹
        tex = 0.02 * fbm2(u * 6, V * 30, seed + 9 + k, octaves=3, px=int(per * fr * 6))
        slope = 0.05 * np.clip((ridge - V) / 0.3, 0, 1)
        h = np.maximum(h, inside * (lvl + tex + slope))
    # 如意云（上部）
    rng = np.random.default_rng(seed + 3)
    nc = 16
    for c in range(nc):
        u0 = TAU * (c + rng.uniform(-0.25, 0.25)) / nc; v0 = rng.uniform(0.74, 0.86)
        du = np.angle(np.exp(1j * (U - u0))) * 6.6 / 2.0; dv = (V - v0) * 2.0 / 0.4 * 0.5
        d = np.full_like(U, 9.0)
        for (ox, oy, rr) in ((0, 0, 0.3), (-0.34, -0.05, 0.2), (0.34, -0.05, 0.2), (0.0, 0.12, 0.22), (-0.62, -0.1, 0.12), (0.62, -0.1, 0.12)):
            d = np.minimum(d, np.hypot(du - ox, dv - oy) - rr)
        cl = smooth(0.0, -0.05, d) * 0.13
        groove = 0.5 + 0.5 * np.cos(np.clip(-d, 0, 0.3) * 60.0)
        h = np.maximum(h, cl * (0.75 + 0.25 * groove))
    return h


def _relief_waves(U, V, r_mid, width, seed):
    """海水江崖纹：层叠鳞状波 + 起伏山石。"""
    s = 0.62
    x = U * r_mid / s; y = V * width / (s * 0.5)
    h = np.zeros_like(U)
    for row in range(-1, int(width / (s * 0.5)) + 2):
        off = 0.5 if row % 2 else 0.0
        cx = np.round(x - off) + off
        d = np.hypot((x - cx) * 1.0, (y - row) * 0.5)
        rings = 0.5 + 0.5 * np.cos(d * 22.0)
        m = (d < 0.5) & (y >= row - 0.02)
        h = np.where(m, 0.05 + 0.07 * rings * (1 - d * 1.6), h)
    edge = smooth(0.0, 0.07, V) * smooth(1.0, 0.93, V)
    return h * edge


def relief_ring(idx, kind='landscape', seed=0):
    ri, ro, th = RINGS[idx]; mb = MB(); hh = th / 2
    nth = int(TAU * ro / 0.028); nth -= nth % 8
    nr = int((ro - ri) / 0.028)
    u = TAU * np.arange(nth) / nth; v = np.linspace(0, 1, nr)
    U, V = np.meshgrid(u, v, indexing='ij')
    if kind == 'landscape': H = _relief_landscape(U, V, seed)
    else: H = _relief_waves(U, V, (ri + ro) / 2, ro - ri, seed)
    border = np.maximum(smooth(0.05, 0.03, V), smooth(0.95, 0.97, V))
    H = np.where(border > 0, np.maximum(H * (1 - border), border * 0.12), H)
    H -= 0.018 * (smooth(0.06, 0.07, V) * smooth(0.94, 0.93, V)) * (1 - np.clip(H * 60, 0, 1))
    Rr = ri + (ro - ri) * V
    P = np.stack([Rr * np.cos(U), Rr * np.sin(U), hh + H], -1)
    mb.grid(P, mat=WOODM, wrap_u=True)
    mb.lathe([(ro, -hh), (ro, hh + 0.12)], n=nth // 4, mat=WOODM)
    mb.lathe([(ri, hh + 0.12), (ri, -hh)], n=nth // 4, mat=WOODM)
    mb.lathe([(ri, -hh), (ro, -hh)], n=nth // 4, mat=WOODM, smooth=False)
    # 铜包边
    mb.lathe([(ro - 0.01, -hh * 0.5), (ro + 0.035, -hh * 0.3), (ro + 0.035, hh * 0.3), (ro - 0.01, hh * 0.5)], n=nth // 4, mat=BRZ)
    if idx == 4:
        for k in range(96):
            a = TAU * k / 96
            mb.box((0, 0, 0), (0.22, 0.3, th * 0.7), M=RZ(a) @ T(ro + 0.09, 0, 0), mat=WOODM)
        for k in range(12):
            a = TAU * (k + 0.5) / 12; rr = (ri + ro) / 2
            mb.lathe([(0.0, hh + 0.2), (0.12, hh + 0.17), (0.22, hh + 0.1), (0.3, hh + 0.09), (0.33, hh + 0.02)][::-1], n=20, mat=BRZ, M=T(rr * math.cos(a), rr * math.sin(a), 0))
    return mb


def pivots(idx, axis_angle):
    """连接第 idx 环与外侧一环的铜轴销（沿 axis_angle 方向的直径两端）。"""
    mb = MB(); ro = RINGS[idx][1]; nxt = RINGS[idx + 1][0] if idx + 1 < len(RINGS) else YOKE[0]
    for s in (0, math.pi):
        a = axis_angle + s; d = np.array([math.cos(a), math.sin(a), 0])
        mb.cyl(d * (ro - 0.12), d * (nxt + 0.12), 0.085, n=12, mat=BRZ)
        mb.cyl(d * (ro - 0.02), d * (ro + 0.05), 0.15, n=12, mat=BRZ); mb.cyl(d * (nxt - 0.05), d * (nxt + 0.02), 0.15, n=12, mat=BRZ)
    return mb


def yoke():
    ri, ro, th = YOKE; mb = MB(); h = th / 2
    mb.lathe([(ri, -h), (ro, -h), (ro, h * 0.5), (ro - 0.15, h), (ri + 0.15, h), (ri, h * 0.5), (ri, -h)], n=180, mat=BRZ)
    return mb


def handle_arm(side=1, R_tray=151.0, z_tray=2.0, r_top=YOKE[1], z_top=75.0):
    """提梁的一臂（YZ 平面内的四分之一椭圆梁）。"""
    mb = MB()
    a = np.linspace(0, math.pi / 2, 90)
    y = side * (r_top + (R_tray - r_top) * np.cos(a)); z = z_tray + (z_top - z_tray) * np.sin(a)
    pts = np.c_[np.zeros_like(a), y, z]
    tan = np.gradient(pts, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nrm = np.c_[np.zeros_like(a), -tan[:, 2], tan[:, 1]]
    wx = 1.5 - 0.6 * np.sin(a); wn = 1.0 - 0.35 * np.sin(a)
    sec = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    P = np.zeros((len(a), 4, 3))
    for j, (sx, sn) in enumerate(sec):
        P[:, j] = pts + np.c_[sx * wx, np.zeros_like(a), np.zeros_like(a)] + nrm * (sn * wn)[:, None]
    mb.grid(P, mat=WOODM, wrap_v=True, smooth=False)
    for i in range(4, len(a) - 2, 9):
        M = np.eye(4); M[:3, 0] = (1, 0, 0); M[:3, 1] = nrm[i]; M[:3, 2] = tan[i]; M[:3, 3] = pts[i]
        mb.box((0, 0, 0), (2 * wx[i] + 0.25, 2 * wn[i] + 0.25, 0.9), M=M, mat=BRZ)
    return mb


def tray(R=150.0):
    """承托西湖世界的木雕巨盘。"""
    mb = MB()
    prof = [(0.0, -34), (45, -33), (95, -27), (128, -17), (146, -7), (151.6, -1.0), (152.8, 1.6), (152.8, 3.0), (151.0, 3.0), (150.2, 2.2), (149.6, 0.6)]
    mb.lathe(prof, n=360, mat=WOODM)
    mb.lathe([(152.7, 1.5), (153.2, 1.7), (153.2, 2.9), (152.7, 3.1)], n=360, mat=BRZ)
    mb.lathe([(146.2, -7.2), (147.0, -7.0), (148.2, -5.0), (147.6, -4.6)], n=360, mat=BRZ)
    # 盘壁回纹雕饰
    for k in range(120):
        a = TAU * k / 120
        M = RZ(a) @ T(150.0, 0, -3.2) @ RY(-0.62)
        mb.box((0, 0, 0), (0.5, 5.2, 2.6), M=M, mat=WOODM)
        mb.box((0.2, 0, 0), (0.4, 3.6, 1.5), M=M, mat=WOODM)
    return mb


# ----------------------------------------------------------------- 环形世界
def ring_shell(R, width, thick=1.6):
    """环形世界外壳：木箍 + 铜边 + 雕板。"""
    mb = MB(); hw = width / 2 + 1.0
    n = int(TAU * R / 1.2)
    mb.lathe([(R, -hw), (R + thick, -hw), (R + thick, hw), (R, hw)], n=n, mat=WOODM)
    mb.lathe([(R - 2.2, hw - 0.6), (R - 2.2, hw), (R, hw)][::-1], n=n, mat=WOODM)
    mb.lathe([(R, -hw), (R - 2.2, -hw), (R - 2.2, -hw + 0.6)][::-1], n=n, mat=WOODM)
    for s in (-1, 1):
        mb.lathe([(R + thick - 0.05, s * hw - 0.9), (R + thick + 0.35, s * hw - 0.7), (R + thick + 0.35, s * hw + 0.3), (R - 2.3, s * hw + 0.3), (R - 2.3, s * hw - 0.2)] if s > 0 else
                 [(R - 2.3, s * hw + 0.2), (R - 2.3, s * hw - 0.3), (R + thick + 0.35, s * hw - 0.3), (R + thick + 0.35, s * hw + 0.7), (R + thick - 0.05, s * hw + 0.9)], n=n, mat=BRZ)
    npan = int(TAU * R / 9.0)
    for k in range(npan):
        a = TAU * k / npan
        M = RZ(a) @ T(R + thick, 0, 0)
        mb.box((0.12, 0, 0), (0.3, 6.6, width * 0.62), M=M, mat=WOODM)
        mb.box((0.26, 0, 0), (0.3, 4.6, width * 0.4), M=M, mat=WOODM)
        mb.lathe([(0.0, 0.65), (0.5, 0.55), (0.85, 0.3), (0.95, 0.0)][::-1], n=12, mat=BRZ, M=RZ(a + math.pi / npan) @ T(R + thick, 0, 0) @ RY(math.pi / 2))
    return mb


def ring_pivot(R_in, R_out, axis_angle, thick=1.6):
    mb = MB()
    for s in (0, math.pi):
        a = axis_angle + s; d = np.array([math.cos(a), math.sin(a), 0])
        mb.cyl(d * (R_in + thick - 0.3), d * (R_out - 1.5), 0.9, n=16, mat=BRZ)
        mb.cyl(d * (R_in + thick), d * (R_in + thick + 1.2), 2.2, 1.6, n=20, mat=BRZ)
        mb.cyl(d * (R_out - 3.4), d * (R_out - 2.2), 1.6, 2.2, n=20, mat=BRZ)
    return mb


def ring_terrain(R, width, seed, theme):
    """环形世界内壁地形。返回 (P 网格[nθ,na,3], 颜色[nθ,na,3], 高度, 掩码字典, θ, a)。"""
    nth = int(TAU * R / 0.8); nth -= nth % 4
    na = int(width / 0.8) | 1
    th = TAU * np.arange(nth) / nth; a = np.linspace(-width / 2, width / 2, na)
    TH, A = np.meshgrid(th, a, indexing='ij')
    per = max(4, int(round(TAU * R / 38.0)))
    u = TH / TAU * per; v = A / 38.0
    edge = smooth(0.0, 0.16, 0.5 - np.abs(A) / width)
    f1 = fbm2(u, v, seed, octaves=5, px=per)
    fr = fbm2(u * 1.7, v * 1.7, seed + 40, octaves=5, px=int(per * 1.7) or 1, ridged=True)
    water = np.zeros_like(TH, bool)
    if theme == 'tea':
        h = 3.0 + 13.0 * smooth(-0.5, 0.7, f1) + 5.0 * np.clip(fr, 0, 1) ** 2
    elif theme == 'forest':
        h = 4.0 + 20.0 * np.clip(0.5 + 0.5 * fr, 0, 1) ** 1.7 + 6.0 * f1
        cre = np.abs(A - width * 0.22 * np.sin(TH * 7 + seed))
        cut = smooth(4.5, 0.5, cre)
        h = h * (1 - cut) + 1.3 * cut
        water = cre < 1.4
    else:  # wetland
        land = smooth(0.0, 0.25, f1 + 0.25 * fbm2(u * 4, v * 4, seed + 7, octaves=3, px=per * 4))
        h = 0.6 + 2.4 * land + 14.0 * smooth(0.35, 0.8, fr) * smooth(0.2, 0.5, f1)
        water = h < 1.25
        h = np.where(water, 1.0, h)
    h = h * edge + 0.8 * (1 - edge)
    h = np.maximum(h, 0.4)
    P = np.stack([(R - h) * np.cos(TH), (R - h) * np.sin(TH), A], -1)
    return P, h, water, TH, A, f1, fr
