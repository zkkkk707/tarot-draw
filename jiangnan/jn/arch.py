"""江南十二境 · 宋式建筑生成器（全部真实几何）。

约定：建筑局部坐标 X=面阔，Y=进深（正面朝 -Y），Z=高，原点在地面中心。
材质槽统一为 ARCH_MATS 顺序。
"""
import math
import numpy as np
from scipy.spatial import Voronoi
from .core import MB, T, S, RZ, RX, RY, TAU, xf

# 材质槽索引
TILE, RIDGE, WOOD, COLUMN, PLASTER, STONE, PAPER, LATT, GOLD, DARK = range(10)


def _prof(t, a=0.45, p=2.0):
    """举折曲线：檐口缓、近脊陡。"""
    return a * t + (1 - a) * t ** p


# ----------------------------------------------------------------- 屋顶
TILE_PITCH = 0.27; TILE_R = 0.06


def _tile_row(mb, pts, out_dir, r=TILE_R):
    """一垄筒瓦 + 檐口瓦当。pts 自檐口向上。"""
    mb.tube(pts, r, n=6, mat=TILE, caps=False)
    e = np.asarray(pts[0]); o = np.asarray(out_dir, float)
    mb.cyl(e + o * 0.035, e - o * 0.02, r * 1.3, n=8, mat=RIDGE)
    mb.cyl(e + o * 0.05, e + o * 0.03, r * 0.8, n=8, mat=GOLD)


def tiles_hip(mb, zf, A, B, clamp_t=None, pitch=TILE_PITCH, r=TILE_R):
    m = min(A, B); tmax = (clamp_t or 1.0) * m
    for sy in (-1, 1):
        n = max(2, int(2 * A / pitch))
        for x in np.linspace(-A + pitch * 0.7, A - pitch * 0.7, n):
            run = min(A - abs(x), B, tmax)
            if run < 0.3: continue
            sv = np.linspace(0, run, max(4, int(run / 0.3) + 2)); y = sy * (B - sv); xx = np.full_like(sv, x)
            _tile_row(mb, np.c_[xx, y, zf(xx, y) + r * 0.5], (0, sy, 0), r)
    for sx in (-1, 1):
        n = max(2, int(2 * B / pitch))
        for y in np.linspace(-B + pitch * 0.7, B - pitch * 0.7, n):
            run = min(B - abs(y), A, tmax)
            if run < 0.3: continue
            sv = np.linspace(0, run, max(4, int(run / 0.3) + 2)); x = sx * (A - sv); yy = np.full_like(sv, y)
            _tile_row(mb, np.c_[x, yy, zf(x, yy) + r * 0.5], (sx, 0, 0), r)


def roof_hip(W, D, H, over=1.0, lift=0.45, res=0.16, thick=0.12, clamp_t=None, rafters=True, tiles=True):
    """庑殿顶（四坡，翼角起翘）。"""
    mb = MB()
    A = W / 2 + over; B = D / 2 + over; m = min(A, B)
    nx = max(9, int(round(2 * A / res)) | 1); ny = max(9, int(round(2 * B / res)) | 1)
    x = np.linspace(-A, A, nx); y = np.linspace(-B, B, ny)
    X, Y = np.meshgrid(x, y, indexing='ij')

    def zf(X, Y):
        t = np.clip(np.minimum(A - np.abs(X), B - np.abs(Y)) / m, 0, 1)
        if clamp_t: t = np.minimum(t, clamp_t)
        return H * _prof(t) + lift * (np.abs(X) / A) ** 7 * (np.abs(Y) / B) ** 7

    Z = zf(X, Y)
    mb.grid(np.stack([X, Y, Z], -1), mat=TILE)
    mb.grid(np.stack([X, Y, Z - thick], -1), mat=WOOD, flip=True)
    if tiles: tiles_hip(mb, zf, A, B, clamp_t)
    # 檐口封边
    for (xs, ys) in ((x, np.full(nx, -B)), (x[::-1], np.full(nx, B)), (np.full(ny, A), y), (np.full(ny, -A), y[::-1])):
        zz = zf(xs, ys)
        mb.quadstrip(np.c_[xs, ys, zz - thick], np.c_[xs, ys, zz + 0.03], mat=RIDGE, smooth=False)
    # 正脊 + 垂脊
    L = max(A - B, 0.0)
    top = H * _prof(min(1.0, clamp_t or 1.0))
    if not clamp_t:
        if L > 0.05:
            xs = np.linspace(-L - 0.25, L + 0.25, 16)
            zz = top + 0.1 + 0.28 * (np.abs(xs) / (L + 0.25)) ** 4
            mb.tube(np.c_[xs, np.zeros(16), zz], np.where(np.abs(xs) > L - 0.1, 0.17, 0.13), n=8, mat=RIDGE)
        else:
            mb.lathe([(0.0, top + 0.75), (0.1, top + 0.6), (0.22, top + 0.38), (0.12, top + 0.22), (0.3, top + 0.05), (0.34, top - 0.05)][::-1], n=12, mat=RIDGE)
        for sx in (-1, 1):
            for sy in (-1, 1):
                s = np.linspace(0, 1, 14)
                px = sx * (L + (A - L) * s); py = sy * (B * s)
                pz = zf(px, py) + 0.07 + 0.12 * s ** 6
                mb.tube(np.c_[px, py, pz], 0.1 + 0.03 * (1 - s), n=6, mat=RIDGE)
    if rafters:
        sl = math.atan2(H * 0.45, m)
        for sy in (-1, 1):
            for xx in np.arange(-A + 0.7, A - 0.69, 0.32):
                mb.box((0, 0, 0), (0.07, 0.9, 0.07), M=T(xx, sy * (B - 0.42), zf(xx, sy * (B - 0.42)) - thick - 0.04) @ RX(sy * -sl * 0.8), mat=WOOD)
        for sx in (-1, 1):
            for yy in np.arange(-B + 0.7, B - 0.69, 0.32):
                mb.box((0, 0, 0), (0.9, 0.07, 0.07), M=T(sx * (A - 0.42), yy, zf(sx * (A - 0.42), yy) - thick - 0.04) @ RY(sx * sl * 0.8), mat=WOOD)
    return mb


def roof_gable(W, D, H, over_x=0.45, over_y=0.9, res=0.18, thick=0.12, sag=0.1, wall_top=0.0, rafters=True, tiles=True, pitch=TILE_PITCH, tile_r=TILE_R):
    """悬山顶：脊沿 X，两坡沿 Y。包含山花墙与博风板。"""
    mb = MB()
    A = W / 2 + over_x; B = D / 2 + over_y
    nx = max(5, int(round(2 * A / (res * 3)))); ny = max(9, int(round(2 * B / res)) | 1)
    x = np.linspace(-A, A, nx); y = np.linspace(-B, B, ny)
    X, Y = np.meshgrid(x, y, indexing='ij')

    def zf(X, Y):
        s = np.clip(1 - np.abs(Y) / B, 0, 1)
        return H * _prof(s, 0.5) + sag * (np.abs(X) / A) ** 2

    Z = zf(X, Y)
    mb.grid(np.stack([X, Y, Z], -1), mat=TILE)
    mb.grid(np.stack([X, Y, Z - thick], -1), mat=WOOD, flip=True)
    if tiles:
        for sy in (-1, 1):
            for xr in np.linspace(-A + pitch * 0.7, A - pitch * 0.7, max(2, int(2 * A / pitch))):
                sv = np.linspace(0, B - 0.05, max(4, int(B / 0.3) + 2)); yy = sy * (B - sv); xx = np.full_like(sv, xr)
                _tile_row(mb, np.c_[xx, yy, zf(xx, yy) + tile_r * 0.5], (0, sy, 0), tile_r)
    for (xs, ys) in ((x, np.full(nx, -B)), (x[::-1], np.full(nx, B))):
        zz = zf(xs, ys); mb.quadstrip(np.c_[xs, ys, zz - thick], np.c_[xs, ys, zz + 0.03], mat=RIDGE, smooth=False)
    # 博风板
    for sx in (-1, 1):
        zz = zf(np.full(ny, sx * A), y)
        for dx in (0.0, sx * 0.05):
            a = np.c_[np.full(ny, sx * A + dx), y, zz - 0.32]; b = np.c_[np.full(ny, sx * A + dx), y, zz + 0.04]
            mb.quadstrip(a, b, mat=WOOD, smooth=False, flip=(sx * (1 if dx else -1)) > 0)
        # 山花墙
        ys = np.linspace(-D / 2, D / 2, 17); zt = zf(np.full(17, sx * W / 2), ys) - thick
        mb.quadstrip(np.c_[np.full(17, sx * W / 2), ys, np.full(17, wall_top - 0.02)], np.c_[np.full(17, sx * W / 2), ys, zt], mat=PLASTER, smooth=False, flip=sx > 0)
    xs = np.linspace(-A - 0.05, A + 0.05, 14)
    mb.tube(np.c_[xs, np.zeros(14), H + 0.1 + sag * (np.abs(xs) / A) ** 2 + 0.12 * (np.abs(xs) / A) ** 6], 0.13, n=8, mat=RIDGE)
    if rafters:
        sl = math.atan2(H * 0.5, B)
        for sy in (-1, 1):
            for xx in np.arange(-A + 0.2, A - 0.19, 0.32):
                mb.box((0, 0, 0), (0.07, 0.9, 0.07), M=T(xx, sy * (B - 0.42), zf(xx, sy * (B - 0.42)) - thick - 0.04) @ RX(sy * -sl), mat=WOOD)
    return mb


def roof_poly(n, Rc, Rin, H, lift=0.35, nt=10, seg=8, thick=0.09, rot=0.0, finial=False, fin_h=1.2, tiles=True):
    """多边形攒尖/围脊屋檐（塔、亭）。Rc 外角半径，Rin 内角半径。"""
    mb = MB()
    k = n * seg
    th = rot + TAU * np.arange(k) / k
    phi = np.mod(th - rot, TAU / n); phi = np.minimum(phi, TAU / n - phi)
    shape = math.cos(math.pi / n) / np.cos(math.pi / n - phi)
    corner = (1 - phi / (math.pi / n)) ** 4
    t = np.linspace(0, 1, nt)
    r = (Rc * (1 - t)[None, :] + Rin * t[None, :]) * shape[:, None]
    z = H * _prof(t)[None, :] + lift * corner[:, None] * ((1 - t) ** 3)[None, :]
    P = np.stack([r * np.cos(th)[:, None], r * np.sin(th)[:, None], z], -1)
    mb.grid(P, mat=TILE, wrap_u=True)
    Pu = P.copy(); Pu[..., 2] -= thick
    mb.grid(Pu, mat=WOOD, wrap_u=True, flip=True)
    a = P[:, 0, :].copy(); a[:, 2] += 0.03; b = Pu[:, 0, :]
    mb.quadstrip(np.vstack([b, b[:1]]), np.vstack([a, a[:1]]), mat=RIDGE, smooth=False)
    for c in range(n):
        i = c * seg
        pts = P[i].copy(); pts[:, 2] += 0.05
        mb.tube(pts, 0.07 + 0.02 * (1 - t), n=6, mat=RIDGE)
    if tiles:
        side = 2 * Rc * math.sin(math.pi / n); nrow = max(3, int(side / TILE_PITCH))
        for c in range(n):
            a0 = rot + TAU * c / n; a1 = rot + TAU * (c + 1) / n
            p0 = np.array([math.cos(a0), math.sin(a0)]); p1 = np.array([math.cos(a1), math.sin(a1)])
            out = (p0 + p1); out /= np.linalg.norm(out)
            for k in range(nrow):
                f = (k + 0.5) / nrow
                tmax = 0.96 if Rin > 0.05 else min(0.96, 1 - abs(f - 0.5) * 1.7)
                if tmax < 0.15: continue
                tv = np.linspace(0, tmax, 6)
                e = (p0 * (1 - f) + p1 * f)
                ang = math.atan2(e[1], e[0]); ph_ = min((ang - rot) % (TAU / n), TAU / n - (ang - rot) % (TAU / n))
                corner_k = (1 - ph_ / (math.pi / n)) ** 4
                rr = (Rc * (1 - tv) + Rin * tv)
                pts = np.c_[e[0] * rr, e[1] * rr, H * _prof(tv) + lift * corner_k * (1 - tv) ** 3 + TILE_R * 0.5]
                _tile_row(mb, pts, (out[0], out[1], 0), TILE_R * 0.85)
    if finial:
        zt = H
        mb.lathe([(0.0, zt + fin_h), (0.05 * fin_h, zt + fin_h * 0.85), (0.16 * fin_h, zt + fin_h * 0.6), (0.07 * fin_h, zt + fin_h * 0.42),
                  (0.22 * fin_h, zt + fin_h * 0.22), (0.1 * fin_h, zt + fin_h * 0.08), (0.28 * fin_h, zt - 0.03)][::-1], n=12, mat=GOLD)
    return mb


# ----------------------------------------------------------------- 构件
def lattice_rect(mb, w, h, M, pattern='grid', cell=0.16, bar=0.028, depth=0.035, frame=0.07, mat=LATT, seed=0):
    """矩形花窗格心（XZ 平面，中心原点），真实木条几何。"""
    # 边框
    for (c, s) in (((0, 0, h / 2 - frame / 2), (w, depth * 1.6, frame)), ((0, 0, -h / 2 + frame / 2), (w, depth * 1.6, frame)),
                   ((w / 2 - frame / 2, 0, 0), (frame, depth * 1.6, h)), ((-w / 2 + frame / 2, 0, 0), (frame, depth * 1.6, h))):
        mb.box(c, s, M=M, mat=mat)
    iw = w - 2 * frame; ih = h - 2 * frame
    segs = []
    if pattern == 'grid':
        nx = max(2, round(iw / cell)); nz = max(2, round(ih / cell))
        for i in range(1, nx): segs.append(((-iw / 2 + iw * i / nx, -ih / 2), (-iw / 2 + iw * i / nx, ih / 2)))
        for j in range(1, nz): segs.append(((-iw / 2, -ih / 2 + ih * j / nz), (iw / 2, -ih / 2 + ih * j / nz)))
    elif pattern == 'fret':  # 步步锦意象：外格疏、内框套方
        nx = max(3, round(iw / cell)); nz = max(3, round(ih / cell))
        for i in range(1, nx):
            xx = -iw / 2 + iw * i / nx
            if i in (1, nx - 1): segs.append(((xx, -ih / 2), (xx, ih / 2)))
            else:
                segs.append(((xx, -ih / 2), (xx, -ih / 2 + ih / nz))); segs.append(((xx, ih / 2 - ih / nz), (xx, ih / 2)))
        for j in range(1, nz):
            zz = -ih / 2 + ih * j / nz
            if j in (1, nz - 1): segs.append(((-iw / 2, zz), (iw / 2, zz)))
            else:
                segs.append(((-iw / 2, zz), (-iw / 2 + iw / nx, zz))); segs.append(((iw / 2 - iw / nx, zz), (iw / 2, zz)))
        a, b = iw * 0.22, ih * 0.22
        for (p, q) in (((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b)),
                       ((-a, -b), (-iw / 2 + iw / nx, -ih / 2 + ih / nz)), ((a, -b), (iw / 2 - iw / nx, -ih / 2 + ih / nz)),
                       ((a, b), (iw / 2 - iw / nx, ih / 2 - ih / nz)), ((-a, b), (-iw / 2 + iw / nx, ih / 2 - ih / nz))):
            segs.append((p, q))
        a2, b2 = a * 0.5, b * 0.5
        for (p, q) in (((0, -b), (a, 0)), ((a, 0), (0, b)), ((0, b), (-a, 0)), ((-a, 0), (0, -b))):
            segs.append((p, q))
    elif pattern == 'ice':  # 冰裂纹
        rng = np.random.default_rng(seed)
        npt = max(8, int(iw * ih / (cell * cell * 2.2)))
        pts = rng.uniform((-iw / 2, -ih / 2), (iw / 2, ih / 2), (npt, 2))
        mir = np.vstack([pts, pts * (-1, 1) + (-iw, 0), pts * (-1, 1) + (iw, 0), pts * (1, -1) + (0, -ih), pts * (1, -1) + (0, ih)])
        vor = Voronoi(mir)
        for (i, j) in vor.ridge_vertices:
            if i < 0 or j < 0: continue
            p, q = vor.vertices[i], vor.vertices[j]
            if max(abs(p[0]), abs(q[0])) > iw / 2 + 1e-3 or max(abs(p[1]), abs(q[1])) > ih / 2 + 1e-3: continue
            segs.append((tuple(p), tuple(q)))
    for (p, q) in segs:
        p = np.asarray(p); q = np.asarray(q); L = np.linalg.norm(q - p)
        if L < 1e-3: continue
        ang = math.atan2(q[1] - p[1], q[0] - p[0]); c = (p + q) / 2
        mb.box((0, 0, 0), (L + bar * 0.5, depth, bar), M=M @ T(c[0], 0, c[1]) @ RY(-ang), mat=mat)
    return mb


def railing(mb, p0, p1, h=0.85, post=0.11, mat=WOOD, panel=True, n_posts=None):
    """栏杆：望柱 + 寻杖 + 华板。"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0; L = np.linalg.norm(d)
    ang = math.atan2(d[1], d[0]); n = n_posts or max(2, int(round(L / 1.3)) + 1)
    for i in range(n):
        c = p0 + d * i / (n - 1)
        mb.box((c[0], c[1], c[2] + h / 2 + 0.05), (post, post, h + 0.1), mat=mat)
    mid = (p0 + p1) / 2
    for (zz, th) in ((h, 0.06), (h * 0.55, 0.04), (0.12, 0.05)):
        mb.box((0, 0, 0), (L, 0.05, th), M=T(mid[0], mid[1], mid[2] + zz) @ RZ(ang), mat=mat)
    if panel:
        nb = max(2, int(L / 0.13))
        for i in range(nb):
            c = p0 + d * (i + 0.5) / nb
            mb.box((c[0], c[1], c[2] + h * 0.335), (0.024, 0.024, h * 0.43), mat=mat)
    return mb


def geshan(mb, w, h, M, pattern='grid', sill=False, seed=0):
    """隔扇/槛窗：边梃 + 格心真实木棂 + 裙板，背衬暖纸。中心原点，XZ 平面，正面 -Y。"""
    st = 0.045
    if sill:
        lattice_rect(mb, w, h, M, pattern=pattern, cell=0.105, bar=0.018, depth=0.028, frame=st, mat=LATT, seed=seed)
        mb.box((0, 0.03, 0), (w - 2 * st, 0.012, h - 2 * st), M=M, mat=PAPER)
    else:
        hl = h * 0.6; hp = h - hl
        lattice_rect(mb, w, hl, M @ T(0, 0, h / 2 - hl / 2), pattern=pattern, cell=0.105, bar=0.018, depth=0.028, frame=st, mat=LATT, seed=seed)
        mb.box((0, 0.03, h / 2 - hl / 2), (w - 2 * st, 0.012, hl - 2 * st), M=M, mat=PAPER)
        zc = -h / 2 + hp / 2
        for (c, sz) in (((-w / 2 + st / 2, 0, zc), (st, 0.045, hp)), ((w / 2 - st / 2, 0, zc), (st, 0.045, hp)),
                        ((0, 0, -h / 2 + st / 2), (w, 0.045, st)), ((0, 0, zc + hp * 0.12), (w, 0.045, st * 0.8))):
            mb.box(c, sz, M=M, mat=LATT)
        mb.box((0, 0.008, zc), (w - 2 * st, 0.02, hp - st), M=M, mat=WOOD)
        for (zz, hh) in ((-h / 2 + hp * 0.3, hp * 0.38), (zc + hp * 0.32, hp * 0.2)):
            mb.box((0, -0.006, zz), (w - 4.2 * st, 0.02, hh), M=M, mat=LATT)
            mb.box((0, -0.018, zz), (w - 6.5 * st, 0.012, hh - 2.2 * st), M=M, mat=WOOD)
    return mb


def dougong_row(mb, p0, p1, z, n, size=0.26, mat=WOOD):
    """简化斗栱：两跳三层出挑块。"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0
    nrm = np.array([d[1], -d[0]]); nrm /= np.linalg.norm(nrm)
    ang = math.atan2(d[1], d[0])
    for i in range(n):
        c = p0 + d * (i + 0.5) / n
        for k, (out, wd) in enumerate(((0.0, 1.0), (0.14, 1.5), (0.3, 2.1))):
            M = T(c[0] + nrm[0] * out, c[1] + nrm[1] * out, z + k * size * 0.42) @ RZ(ang)
            mb.box((0, 0, 0), (size * wd, size * 0.75, size * 0.36), M=M, mat=mat)
            mb.box((0, 0, 0), (size * 0.5, size * (1.2 + k * 0.5), size * 0.3), M=M, mat=mat)
    return mb


def lantern(scale=1.0):
    """灯笼：腹鼓收口 + 木盖 + 穗。材质槽 [PAPER发光, WOOD]。"""
    mb = MB(); s = scale
    mb.lathe([(0.06 * s, -0.2 * s), (0.14 * s, -0.17 * s), (0.2 * s, -0.06 * s), (0.215 * s, 0.03 * s), (0.2 * s, 0.12 * s), (0.14 * s, 0.2 * s), (0.07 * s, 0.22 * s)], n=14, mat=0)
    mb.cyl((0, 0, 0.2 * s), (0, 0, 0.27 * s), 0.09 * s, n=10, mat=1); mb.cyl((0, 0, -0.26 * s), (0, 0, -0.19 * s), 0.08 * s, n=10, mat=1)
    mb.cyl((0, 0, 0.27 * s), (0, 0, 0.75 * s), 0.008 * s, n=4, mat=1, caps=False)
    mb.cyl((0, 0, -0.5 * s), (0, 0, -0.26 * s), 0.02 * s, 0.012 * s, n=5, mat=1)
    return mb


# ----------------------------------------------------------------- 殿屋
def hall(W=7.0, D=5.0, floors=2, fh=3.1, roof='gable', seed=0, base=0.45, balcony=True, skirt=True, bays=None, open_front=False, roof_h=None):
    """商铺/茶楼/民居通用体量。正面朝 -Y。"""
    rng = np.random.default_rng(seed)
    mb = MB()
    bays = bays or max(2, int(round(W / 2.4)))
    bw = W / bays
    mb.box((0, 0, base / 2), (W + 0.7, D + 0.7, base), mat=STONE)
    mb.box((0, -D / 2 - 0.55, base * 0.3), (min(W * 0.5, 2.4), 0.5, base * 0.6), mat=STONE)
    z = base
    for f in range(floors):
        top = z + fh
        cx = [-W / 2 + i * bw for i in range(bays + 1)]
        for xx in cx:
            for yy in (-D / 2, D / 2):
                mb.cyl((xx, yy, z), (xx, yy, top), 0.14, 0.125, n=10, mat=COLUMN)
                mb.cyl((xx, yy, z), (xx, yy, z + 0.12), 0.2, 0.17, n=10, mat=STONE)
        # 额枋
        for yy in (-D / 2, D / 2): mb.box((0, yy, top - 0.16), (W + 0.3, 0.16, 0.3), mat=WOOD)
        for xx in (-W / 2, W / 2): mb.box((xx, 0, top - 0.16), (0.16, D + 0.3, 0.3), mat=WOOD)
        # 墙：两山与后檐粉墙
        for xx in (-W / 2, W / 2): mb.box((xx, 0, (z + top - 0.3) / 2), (0.14, D - 0.2, fh - 0.3), mat=PLASTER)
        mb.box((0, D / 2, (z + top - 0.3) / 2), (W - 0.2, 0.14, fh - 0.3), mat=PLASTER)
        # 正面：槛墙 + 格扇
        for i in range(bays):
            xc = -W / 2 + (i + 0.5) * bw
            door = (f == 0 and (i == bays // 2 or rng.random() < 0.3))
            sill = 0.0 if door else 0.75
            if open_front and f == 0: continue
            if sill: mb.box((xc, -D / 2, z + sill / 2), (bw - 0.3, 0.12, sill), mat=PLASTER if f == 0 else WOOD)
            hh = fh - 0.36 - sill - 0.34
            nl = max(2, int(round((bw - 0.3) / 0.62))); lw = (bw - 0.3) / nl
            pat = ('grid', 'fret')[int(rng.integers(0, 2))] if not door else 'fret'
            for k in range(nl):
                geshan(mb, lw - 0.012, hh, T(xc - (bw - 0.3) / 2 + (k + 0.5) * lw, -D / 2 - 0.005, z + sill + hh / 2), pattern=pat, sill=bool(sill), seed=seed * 7 + i)
            # 横披窗 + 挂落
            lattice_rect(mb, bw - 0.3, 0.3, T(xc, -D / 2, z + sill + hh + 0.17), pattern='grid', cell=0.1, bar=0.016, depth=0.026, frame=0.035, mat=LATT)
            mb.box((xc, -D / 2 + 0.03, z + sill + hh + 0.17), (bw - 0.36, 0.012, 0.24), mat=PAPER)
        # 后檐小窗
        for i in range(bays):
            if rng.random() < 0.6:
                xc = -W / 2 + (i + 0.5) * bw
                geshan(mb, bw * 0.45, fh * 0.32, T(xc, D / 2 + 0.08, z + fh * 0.55) @ RZ(math.pi), pattern='grid', sill=True)
        if f < floors - 1:
            # 平坐 + 腰檐
            mb.box((0, 0, top + 0.08), (W + 0.5, D + 0.5, 0.16), mat=WOOD)
            if skirt:
                sk = roof_hip(W, D, 1.9, over=1.25, lift=0.3, clamp_t=0.42, rafters=True)
                mb.merge(sk, T(0, 0, top - 0.5))
                dougong_row(mb, (-W / 2, -D / 2 - 0.12), (W / 2, -D / 2 - 0.12), top - 0.32, bays * 2, size=0.2)
            if balcony:
                zb = top + 0.62 if skirt else top + 0.16
                mb.box((0, -D / 2 - 0.45, zb - 0.06), (W + 0.6, 1.0, 0.12), mat=WOOD)
                railing(mb, (-W / 2 - 0.25, -D / 2 - 0.9, zb), (W / 2 + 0.25, -D / 2 - 0.9, zb), h=0.8)
                railing(mb, (-W / 2 - 0.25, -D / 2 - 0.9, zb), (-W / 2 - 0.25, -D / 2 + 0.05, zb), h=0.8, n_posts=2)
                railing(mb, (W / 2 + 0.25, -D / 2 - 0.9, zb), (W / 2 + 0.25, -D / 2 + 0.05, zb), h=0.8, n_posts=2)
            z = top + (0.62 if skirt else 0.16)
        else:
            z = top
    dougong_row(mb, (-W / 2, -D / 2 - 0.1), (W / 2, -D / 2 - 0.1), z - 0.05, bays * 2, size=0.24)
    dougong_row(mb, (W / 2, D / 2 + 0.1), (-W / 2, D / 2 + 0.1), z - 0.05, bays * 2, size=0.24)
    rh = roof_h or (D * 0.34 + 0.5)
    if roof == 'gable':
        mb.merge(roof_gable(W, D, rh, wall_top=0.0), T(0, 0, z + 0.25))
    else:
        mb.merge(roof_hip(W, D, rh, over=1.15, lift=0.5), T(0, 0, z + 0.25))
    return mb, z + 0.25 + rh


def pavilion(n=6, R=2.3, h=3.0, roof_h=2.0, base=0.45):
    """攒尖亭。"""
    mb = MB()
    poly = [(R * 1.25 * math.cos(TAU * i / n), R * 1.25 * math.sin(TAU * i / n)) for i in range(n)]
    mb.prism(poly, 0, base, mat=STONE)
    for i in range(n):
        a = TAU * i / n; x, y = R * math.cos(a), R * math.sin(a)
        mb.cyl((x, y, base), (x, y, base + h), 0.12, 0.105, n=10, mat=COLUMN)
        a2 = TAU * (i + 1) / n; x2, y2 = R * math.cos(a2), R * math.sin(a2)
        mid = ((x + x2) / 2, (y + y2) / 2); L = math.hypot(x2 - x, y2 - y); ang = math.atan2(y2 - y, x2 - x)
        mb.box((0, 0, 0), (L, 0.12, 0.24), M=T(mid[0], mid[1], base + h - 0.14) @ RZ(ang), mat=WOOD)
        lattice_rect(mb, L - 0.24, 0.34, T(mid[0], mid[1], base + h - 0.46) @ RZ(ang), pattern='grid', cell=0.11, bar=0.018, depth=0.03, frame=0.035, mat=LATT)
        if i not in (0, n // 2):
            mb.box((0, 0, 0), (L - 0.2, 0.32, 0.07), M=T(mid[0], mid[1], base + 0.48) @ RZ(ang), mat=WOOD)
            for q_ in np.linspace(-(L - 0.3) / 2, (L - 0.3) / 2, max(3, int(L / 0.14))):
                mb.box((q_, 0, 0), (0.024, 0.024, 0.34), M=T(mid[0] * 1.04, mid[1] * 1.04, base + 0.68) @ RZ(ang), mat=LATT)
            mb.box((0, 0, 0.18), (L - 0.2, 0.05, 0.04), M=T(mid[0] * 1.04, mid[1] * 1.04, base + 0.68) @ RZ(ang), mat=WOOD)
        dougong_row(mb, (x2, y2), (x, y), base + h, 1, size=0.2)
    mb.merge(roof_poly(n, R * 1.75, 0.0, roof_h, lift=0.55, finial=True, fin_h=0.9), T(0, 0, base + h + 0.18))
    return mb


def stone_pagoda():
    """三潭印月石塔：球形塔身五圆孔，葫芦顶。材质槽 [STONE, 烛光, 苔]。高约 2.6。"""
    mb = MB()
    mb.lathe([(0.0, -1.2), (0.34, -1.2), (0.34, 0.1), (0.5, 0.16), (0.55, 0.3), (0.42, 0.42), (0.36, 0.5)], n=20, mat=0)
    R = 0.62; cz = 1.02
    nu, nv = 56, 28
    th = TAU * np.arange(nu) / nu; ph = np.linspace(-math.pi / 2 + 0.25, math.pi / 2 - 0.28, nv)
    P = np.stack([R * np.outer(np.cos(th), np.cos(ph)), R * np.outer(np.sin(th), np.cos(ph)), cz + R * np.outer(np.ones(nu), np.sin(ph)) * 0.92], -1)
    idx = np.arange(nu * nv).reshape(nu, nv)
    holes = [np.array([math.cos(TAU * k / 5 + 0.3), math.sin(TAU * k / 5 + 0.3), 0.0]) for k in range(5)]
    hr = 0.3
    quads = []
    for i in range(nu):
        for j in range(nv - 1):
            c = (P[i, j] + P[(i + 1) % nu, j + 1]) / 2 - (0, 0, cz); c = c / np.linalg.norm(c)
            if any(np.linalg.norm(c * R - h * R) < hr * 0.93 for h in holes): continue
            quads.append((idx[i, j], idx[(i + 1) % nu, j], idx[(i + 1) % nu, j + 1], idx[i, j + 1]))
    mb.add(P.reshape(-1, 3), quads, mat=0)
    Pi = P.copy(); Pi[..., :2] *= 0.9; Pi[..., 2] = cz + (Pi[..., 2] - cz) * 0.9
    mb.add(Pi.reshape(-1, 3), [q[::-1] for q in quads], mat=0)
    for h in holes:
        u = np.array([0, 0, 1.0]); w = np.cross(h, u)
        a = TAU * np.arange(20) / 20
        ring = (h * math.sqrt(R * R - hr * hr) * 0.98)[None, :] + hr * (np.outer(np.cos(a), w) + np.outer(np.sin(a), u) * 0.92)
        ring[:, 2] += cz
        mb.tube(ring, 0.04, n=6, mat=0, closed=True)
    mb.lathe([(0.3, cz + 0.5), (0.8, cz + 0.56), (0.84, cz + 0.63), (0.5, cz + 0.72), (0.2, cz + 0.76)], n=24, mat=0)
    mb.lathe([(0.2, cz + 0.76), (0.3, cz + 0.86), (0.18, cz + 0.95), (0.26, cz + 1.04), (0.15, cz + 1.12), (0.2, cz + 1.2),
              (0.1, cz + 1.3), (0.17, cz + 1.42), (0.07, cz + 1.56), (0.0, cz + 1.66)], n=16, mat=0)
    mb.lathe([(0.0, cz - 0.14), (0.1, cz - 0.1), (0.12, cz), (0.07, cz + 0.12), (0.0, cz + 0.16)], n=10, mat=1)
    return mb


def leifeng(stories=5, R0=4.6, sh=2.7, taper=0.87):
    """雷峰塔：八角五层楼阁式塔 + 金色塔刹。"""
    mb = MB(); n = 8
    mb.prism([(R0 * 1.45 * math.cos(TAU * i / n + TAU / 16), R0 * 1.45 * math.sin(TAU * i / n + TAU / 16)) for i in range(n)], 0, 1.3, mat=STONE)
    mb.prism([(R0 * 1.2 * math.cos(TAU * i / n + TAU / 16), R0 * 1.2 * math.sin(TAU * i / n + TAU / 16)) for i in range(n)], 1.3, 1.8, mat=STONE)
    z = 1.8
    for s in range(stories):
        R = R0 * taper ** s; rb = R * 0.66
        poly = [(rb * math.cos(TAU * i / n + TAU / 16), rb * math.sin(TAU * i / n + TAU / 16)) for i in range(n)]
        mb.prism(poly, z, z + sh, mat=COLUMN)
        for i in range(n):
            a = TAU * i / n + TAU / 16; x, y = rb * math.cos(a), rb * math.sin(a)
            mb.cyl((x, y, z), (x, y, z + sh * 0.8), 0.13, n=8, mat=WOOD)
            am = a + TAU / 16 * 1.0; ap = math.cos(math.pi / n) * rb
            M = T(ap * math.cos(am) * 1.005, ap * math.sin(am) * 1.005, z + sh * 0.36) @ RZ(am + math.pi / 2)
            mb.box((0, 0, 0), (rb * 0.3, 0.05, sh * 0.42), M=M, mat=PAPER if i % 2 == 0 else DARK)
            mb.box((0, 0, sh * 0.23), (rb * 0.36, 0.07, 0.07), M=M, mat=WOOD)
        # 平坐栏杆
        rr = R * 0.86
        pb = [(rr * math.cos(TAU * i / n + TAU / 16), rr * math.sin(TAU * i / n + TAU / 16)) for i in range(n)]
        mb.prism(pb, z - 0.12, z, mat=WOOD)
        for i in range(n):
            p, q = pb[i], pb[(i + 1) % n]
            railing(mb, (p[0], p[1], z), (q[0], q[1], z), h=0.55, post=0.07, n_posts=3)
        mb.merge(roof_poly(n, R * 1.16, rb * 0.92, 0.95, lift=0.38, rot=TAU / 16, thick=0.08), T(0, 0, z + sh * 0.78))
        z += sh
    Rt = R0 * taper ** stories
    mb.merge(roof_poly(n, Rt * 1.2, 0.0, 2.2, lift=0.4, rot=TAU / 16), T(0, 0, z - sh * 0.22 + 0.2))
    zt = z - sh * 0.22 + 2.3
    prof = [(0.5, zt - 0.2), (0.62, zt), (0.3, zt + 0.25)]
    for k in range(7): prof += [(0.42 - k * 0.035, zt + 0.45 + k * 0.42), (0.16, zt + 0.62 + k * 0.42)]
    prof += [(0.3, zt + 3.5), (0.12, zt + 3.8), (0.2, zt + 4.05), (0.0, zt + 4.6)]
    mb.lathe(prof, n=12, mat=GOLD)
    return mb, zt + 4.6


def baochu():
    """保俶塔：清瘦的砖石实心塔。"""
    mb = MB()
    prof = [(1.5, 0), (1.5, 1.0), (1.15, 1.2)]
    z = 1.2; r = 1.1
    for k in range(7):
        prof += [(r, z), (r * 0.96, z + 1.1), (r * 1.22, z + 1.2), (r * 1.24, z + 1.3), (r * 0.94, z + 1.42)]
        z += 1.42; r *= 0.9
    prof += [(r, z), (r * 0.5, z + 0.6)]
    mb.lathe(prof, n=8, mat=STONE, smooth=False)
    sp = [(0.28, z + 0.5)]
    for k in range(5): sp += [(0.3 - k * 0.04, z + 0.8 + k * 0.5), (0.1, z + 1.0 + k * 0.5)]
    sp += [(0.0, z + 4.0)]
    mb.lathe(sp, n=10, mat=DARK)
    return mb


def _hexa(mb, v, mat=0):
    q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return mb.add(np.asarray(v, float), q, mat=mat, smooth=False)


def _shear(mb, x, t, y0, z0, y1, z1, lo, hi, mat):
    """沿坡度剪切的条块（栏板、地栿、仰天石）：竖边保持铅垂。"""
    v = [(x + ((i & 1) - 0.5) * t, (y0, y1)[i >> 1 & 1], (z0, z1)[i >> 1 & 1] + (lo, hi)[i >> 2 & 1]) for i in range(8)]
    return _hexa(mb, v, mat)


def _wedge(mb, x0, x1, r0, r1, a0, a1, mat, seg=2):
    """拱券楔形石：YZ 面内的环扇形，沿 X 挤出。"""
    aa = np.linspace(a1, a0, seg + 1)
    for k in range(seg):
        v = []
        for i in range(8):
            x = (x0, x1)[i & 1]; a = (aa[k], aa[k + 1])[i >> 1 & 1]; r = (r0, r1)[i >> 2 & 1]
            v.append((x, r * math.cos(a), r * math.sin(a)))
        _hexa(mb, v, mat)


def stone_rail(mb, x, ys, zs, mat=RIDGE, drum=True):
    """石栏：望柱（莲苞柱头）+ 栏板（起线框、如意心）+ 净瓶 + 寻杖。沿 Y 走向、随坡剪切。"""
    bud = [(0.1, 0.0), (0.135, 0.03), (0.135, 0.07), (0.085, 0.1), (0.07, 0.14), (0.115, 0.2), (0.122, 0.27), (0.09, 0.34), (0.04, 0.385), (0.0, 0.39)]
    vase = [(0.03, 0.0), (0.058, 0.05), (0.034, 0.11), (0.05, 0.17), (0.05, 0.185)]
    n = len(ys)
    for i in range(n):
        y0, z0 = ys[i], zs[i]
        mb.box((x, y0, z0 + 0.5), (0.2, 0.2, 1.1), mat=mat)
        mb.box((x, y0, z0 + 1.0), (0.235, 0.235, 0.05), mat=mat)
        mb.lathe([(r_, z0 + 1.05 + h_) for r_, h_ in bud], n=10, mat=mat, M=T(x, y0, 0))
        if i == n - 1: break
        y1, z1 = ys[i + 1], zs[i + 1]
        f = 0.1 / (y1 - y0)
        ya, za = y0 + 0.1, z0 + (z1 - z0) * f; yb, zb_ = y1 - 0.1, z1 - (z1 - z0) * f
        _shear(mb, x, 0.17, ya, za, yb, zb_, -0.04, 0.13, mat)       # 地栿
        _shear(mb, x, 0.065, ya, za, yb, zb_, 0.13, 0.62, mat)       # 栏板心
        _shear(mb, x, 0.115, ya, za, yb, zb_, 0.545, 0.635, mat)     # 上起线
        _shear(mb, x, 0.115, ya, za, yb, zb_, 0.13, 0.2, mat)        # 下起线
        sl = (zb_ - za) / (yb - ya)
        for (u0, u1, lo, hi, tk) in ((0.0, 0.07, 0.2, 0.545, 0.115), (yb - ya - 0.07, yb - ya, 0.2, 0.545, 0.115)):
            _shear(mb, x, tk, ya + u0, za + sl * u0, ya + u1, za + sl * u1, lo, hi, mat)
        ym = (yb - ya) / 2; hw_ = min(0.26, (yb - ya) * 0.24)
        for (du, lo, hi, tk) in ((hw_, 0.3, 0.45, 0.095), (hw_ * 0.6, 0.265, 0.485, 0.095), (hw_ * 0.3, 0.33, 0.42, 0.115)):
            _shear(mb, x, tk, ya + ym - du, za + sl * (ym - du), ya + ym + du, za + sl * (ym + du), lo, hi, mat)
        mb.cyl((x, ya - 0.02, za + 0.86), (x, yb + 0.02, zb_ + 0.86), 0.055, n=8, mat=mat)
        for u in (0.28, 0.72):
            yy = ya + (yb - ya) * u; zz = za + (zb_ - za) * u
            mb.lathe([(r_, zz + 0.63 + h_) for r_, h_ in vase], n=8, mat=mat, M=T(x, yy, 0))
    if drum:  # 抱鼓石
        for (yy, zz, s) in ((ys[0], zs[0], -1), (ys[-1], zs[-1], 1)):
            yc = yy + s * 0.48
            mb.box((x, yc, zz + 0.07), (0.2, 0.86, 0.14), mat=mat)
            mb.cyl((x - 0.075, yc - s * 0.05, zz + 0.47), (x + 0.075, yc - s * 0.05, zz + 0.47), 0.34, n=20, mat=mat)
            for sx_ in (-1, 1):
                mb.cyl((x + sx_ * 0.075, yc - s * 0.05, zz + 0.47), (x + sx_ * 0.1, yc - s * 0.05, zz + 0.47), 0.2, 0.15, n=16, mat=mat)
            _hexa(mb, [(x + ((i & 1) - 0.5) * 0.15, yc + s * (0.1 + 0.33 * (i >> 1 & 1)), zz + 0.14 + (0.0, (0.3, 0.02)[i >> 1 & 1])[i >> 2 & 1]) for i in range(8)], mat)


def arch_bridge(r=3.0, width=4.2, length=17.0, ground=1.0, crown=0.75, rail=True, seed=0):
    """石拱桥：桥身沿 Y，拱洞轴线沿 X（水流方向），水面 z=0。

    拱券逐块楔石、龙门石圆雕、踏跺逐级、仰天石、望柱栏板与抱鼓石均为真实几何。"""
    rng = np.random.default_rng(seed + 77)
    mb = MB()
    ztop = r + crown; hl = length / 2; hw = width / 2
    y = np.linspace(-hl, hl, 97)

    def zt(y): return ground + (ztop - ground) * np.cos(np.clip(np.asarray(y, float) / hl, -1, 1) * math.pi / 2) ** 1.6

    def zb(y): return np.where(np.abs(y) < r, np.sqrt(np.maximum(r * r - y * y, 0)), -1.5)

    T_ = zt(y); B_ = zb(y)
    nv = 2 * int(round(math.pi * r / 0.5 / 2)) + 1; da = math.pi / nv
    for sx in (-1, 1):
        mb.quadstrip(np.c_[np.full_like(y, sx * hw), y, B_], np.c_[np.full_like(y, sx * hw), y, T_], mat=STONE, smooth=False, flip=sx > 0)
        for i in range(nv):
            key = i == nv // 2
            out = 0.16 if key else 0.09 + rng.uniform(-0.012, 0.014)
            xa, xb = sorted((sx * (hw - 0.06), sx * (hw + out)))
            _wedge(mb, xa, xb, r - 0.012, r + (0.6 if key else 0.45 + rng.uniform(-0.012, 0.012)), i * da + 0.0065, (i + 1) * da - 0.0065, RIDGE)
        mb.lathe([(0.0, 0.055), (0.07, 0.055), (0.1, 0.035), (0.135, 0.05), (0.17, 0.05), (0.2, 0.02), (0.2, 0.0)], n=20, mat=RIDGE, M=T(sx * (hw + 0.16), 0, r + 0.3) @ RY(sx * math.pi / 2))
        for i in range(len(y) - 1):   # 仰天石
            _shear(mb, sx * (hw + 0.05), 0.34, y[i], T_[i], y[i + 1], T_[i + 1], -0.2, 0.0, RIDGE)
    # 拱腹
    a = np.linspace(0, math.pi, 49); xs2 = np.linspace(-hw - 0.02, hw + 0.02, 7)
    Aa, Xx = np.meshgrid(a, xs2, indexing='ij')
    mb.grid(np.stack([Xx, r * np.cos(Aa), r * np.sin(Aa)], -1), mat=STONE, flip=True)
    # 踏跺：逐级石阶
    rise = 0.15; yf = np.linspace(-hl, hl, 1201); q = ground + np.floor((zt(yf) - ground) / rise + 1e-6) * rise
    cut = np.flatnonzero(np.abs(np.diff(q)) > 1e-6); st = np.r_[0, cut + 1]; en = np.r_[cut + 1, len(yf) - 1]
    th = min(0.5, crown * 0.62)
    for s_, e_ in zip(st, en):
        ya, yb = yf[s_], yf[e_]
        if yb - ya < 1e-4: continue
        mb.box((0, (ya + yb) / 2, q[s_] - th / 2 - 0.01), (2 * hw - 0.1, yb - ya + 0.012, th), mat=RIDGE)
    if rail:
        n = int(round((length - 0.7) / 1.22)); n += (n % 2)   # 偶数段 → 桥心立望柱
        ys = np.linspace(-hl + 0.35, hl - 0.35, n + 1)
        for sx in (-1, 1):
            stone_rail(mb, sx * (hw + 0.02), ys, zt(ys) - 0.02, RIDGE)
    return mb


def wall(L, h=3.0, thick=0.32, cap=True, windows=0, seed=0):
    """粉墙黛瓦：沿 X 的院墙，带瓦顶与漏窗。"""
    mb = MB()
    mb.box((0, 0, 0.25), (L, thick + 0.08, 0.5), mat=STONE)
    if windows:
        ww = 1.3; wh = 1.3; zc = h * 0.55
        xs = [(-L / 2 + L * (i + 0.5) / windows) for i in range(windows)]
        edges = [-L / 2] + sum([[x - ww / 2, x + ww / 2] for x in xs], []) + [L / 2]
        for i in range(0, len(edges), 2):
            a, b = edges[i], edges[i + 1]
            mb.box(((a + b) / 2, 0, (0.5 + h) / 2), (b - a, thick, h - 0.5), mat=PLASTER)
        for i, x in enumerate(xs):
            mb.box((x, 0, (0.5 + zc - wh / 2) / 2), (ww, thick, zc - wh / 2 - 0.5), mat=PLASTER)
            mb.box((x, 0, (zc + wh / 2 + h) / 2), (ww, thick, h - zc - wh / 2), mat=PLASTER)
            lattice_rect(mb, ww, wh, T(x, 0, zc), pattern='ice', cell=0.2, bar=0.035, depth=0.08, frame=0.07, mat=RIDGE, seed=seed * 31 + i)
    else:
        mb.box((0, 0, (0.5 + h) / 2), (L, thick, h - 0.5), mat=PLASTER)
    if cap:
        cp = roof_gable(L, thick, 0.32, over_x=0.0, over_y=0.3, res=0.08, thick=0.06, sag=0.0, rafters=False, pitch=0.2, tile_r=0.04)
        mb.merge(cp, T(0, 0, h))
    return mb


def moon_gate_wall(L=8.0, h=3.6, r=1.25, thick=0.36):
    """月洞门墙段（沿 X，门洞中心离地 r+0.25）。"""
    mb = MB()
    zc = r + 0.3
    n = 48
    # 墙面由极坐标网格绕洞口拼出
    for sy in (-1, 1):
        a = TAU * np.arange(n + 1) / n
        ring = np.c_[r * np.cos(a), np.full(n + 1, sy * thick / 2), zc + r * np.sin(a)]
        outer = ring.copy()
        cx = np.cos(a); sz = np.sin(a)
        k = np.minimum((L / 2) / np.maximum(np.abs(cx), 1e-6), np.where(sz > 0, (h - zc) / np.maximum(sz, 1e-6), (zc) / np.maximum(-sz, 1e-6)))
        outer[:, 0] = k * cx; outer[:, 2] = zc + k * sz
        mb.quadstrip(ring, outer, mat=PLASTER, smooth=False, flip=sy < 0)
    a = TAU * np.arange(n + 1) / n
    for (rr, yy, mt) in ((r, thick / 2 + 0.03, STONE),):
        i_ = np.c_[rr * np.cos(a), np.full(n + 1, -yy), zc + rr * np.sin(a)]
        o_ = np.c_[rr * np.cos(a), np.full(n + 1, yy), zc + rr * np.sin(a)]
        mb.quadstrip(i_, o_, mat=mt, smooth=True)
        for sy in (-1, 1):
            p = np.c_[rr * np.cos(a), np.full(n + 1, sy * yy), zc + rr * np.sin(a)]
            q = np.c_[(rr + 0.16) * np.cos(a), np.full(n + 1, sy * yy), zc + (rr + 0.16) * np.sin(a)]
            mb.quadstrip(p, q, mat=mt, smooth=False, flip=sy > 0)
    mb.merge(roof_gable(L, thick, 0.34, over_x=0.0, over_y=0.32, res=0.08, thick=0.06, sag=0.0, rafters=False, pitch=0.2, tile_r=0.04), T(0, 0, h))
    return mb


def boat(L=5.2, canopy=True):
    """乌篷船。材质槽 [船木, 乌篷, 布]。"""
    mb = MB()
    n = 21; s = np.linspace(-1, 1, n)
    hw = 0.62 * (1 - np.abs(s) ** 2.6) + 0.02
    sheer = 0.22 + 0.42 * np.abs(s) ** 2.4
    sec = np.linspace(0, math.pi, 9)
    P = np.zeros((n, 9, 3))
    for i in range(n):
        P[i, :, 0] = s[i] * L / 2
        P[i, :, 1] = -hw[i] * np.cos(sec)
        P[i, :, 2] = sheer[i] - (sheer[i] + 0.16) * np.sin(sec) ** 0.7
    mb.grid(P, mat=0)
    Pi = P.copy(); Pi[..., 1] *= 0.9; Pi[..., 2] = np.maximum(Pi[..., 2] + 0.05, -0.08)
    mb.grid(Pi, mat=0, flip=True)
    mb.quadstrip(P[:, 0], Pi[:, 0], mat=0, smooth=False, flip=True); mb.quadstrip(P[:, -1], Pi[:, -1], mat=0, smooth=False)
    for xx in (-0.9, 0.0, 0.9): mb.box((xx, 0, 0.08), (0.16, 1.0, 0.04), mat=0)
    if canopy:
        a = np.linspace(0, math.pi, 13); xs = np.linspace(-0.95, 0.95, 9)
        Aa, Xx = np.meshgrid(a, xs, indexing='ij')
        C = np.stack([Xx, -0.58 * np.cos(Aa), 0.22 + 0.62 * np.sin(Aa) ** 0.85], -1)
        mb.grid(C, mat=1); C2 = C.copy(); C2[..., 1] *= 0.94; C2[..., 2] -= 0.03; mb.grid(C2, mat=1, flip=True)
        for xx in xs[::2]:
            mb.tube(np.c_[np.full(13, xx), -0.6 * np.cos(a), 0.22 + 0.64 * np.sin(a) ** 0.85], 0.02, n=5, mat=0)
    # 橹
    mb.cyl((L / 2 - 0.5, 0.2, 0.55), (L / 2 + 1.5, 0.9, -0.3), 0.028, n=6, mat=0)
    return mb


def figure(umbrella=True, seed=0, hat=False):
    """写意人物：长袍 + 伞/斗笠。材质槽 [袍, 肤, 伞]。"""
    rng = np.random.default_rng(seed); mb = MB()
    mb.lathe([(0.2, 0.0), (0.22, 0.05), (0.17, 0.7), (0.19, 1.05), (0.17, 1.32), (0.07, 1.42), (0.06, 1.47)], n=12, mat=0)
    mb.lathe([(0.0, 1.44), (0.085, 1.5), (0.1, 1.58), (0.08, 1.67), (0.0, 1.71)], n=10, mat=1)
    for sx in (-1, 1):
        mb.tube(np.array([(sx * 0.17, 0, 1.33), (sx * 0.25, 0.05, 1.08), (sx * 0.2, 0.16, 0.92)]), [0.07, 0.065, 0.05], n=6, mat=0)
    if umbrella:
        mb.cyl((0.2, 0.16, 0.9), (0.14, 0.05, 2.12), 0.012, n=5, mat=2)
        prof = [(0.0, 2.15), (0.3, 2.07), (0.62, 1.93), (0.64, 1.9)]
        mb.lathe(prof, n=16, mat=2, M=T(0.14, 0.05, 0), smooth=False)
    if hat:
        mb.lathe([(0.0, 1.86), (0.2, 1.74), (0.36, 1.68), (0.37, 1.66), (0.0, 1.66)], n=14, mat=2)
    return mb


def tea_set():
    """青瓷茶具：壶、三盏、托盘。材质槽 [青瓷, 茶汤, 托盘木]。返回 (MB, 主茶盏中心xy, 杯口z)。"""
    mb = MB()
    mb.box((0, 0, 0.012), (0.62, 0.36, 0.024), mat=2)
    for (c, s) in (((0, 0.17, 0.035), (0.62, 0.02, 0.03)), ((0, -0.17, 0.035), (0.62, 0.02, 0.03)), ((0.3, 0, 0.035), (0.02, 0.36, 0.03)), ((-0.3, 0, 0.035), (0.02, 0.36, 0.03))):
        mb.box(c, s, mat=2)

    def cup(x, y, r=0.045, h=0.05):
        prof = [(r * 0.5, 0.024), (r * 0.56, 0.03), (r * 0.6, 0.036), (r * 0.9, 0.036 + h * 0.5), (r, 0.03 + h), (r * 1.03, 0.034 + h),
                (r * 0.96, 0.03 + h), (r * 0.84, 0.036 + h * 0.5), (r * 0.5, 0.042), (0.0, 0.04)]
        mb.lathe(prof, n=28, mat=0, M=T(x, y, 0))
        mb.lathe([(0.0, 0.03 + h * 0.8), (r * 0.9, 0.03 + h * 0.8)], n=20, mat=1, M=T(x, y, 0))
        mb.lathe([(0.0, 0.024), (r * 0.5, 0.024)][::-1], n=12, mat=0, M=T(x, y, 0))

    cup(-0.16, -0.05); cup(-0.04, 0.07, 0.04, 0.045); cup(-0.2, 0.09, 0.04, 0.045)
    # 壶
    px, py = 0.14, 0.0
    body = [(0.0, 0.026), (0.05, 0.026), (0.062, 0.035), (0.085, 0.075), (0.088, 0.11), (0.07, 0.145), (0.045, 0.158), (0.04, 0.163)]
    mb.lathe(body, n=32, mat=0, M=T(px, py, 0))
    mb.lathe([(0.046, 0.16), (0.04, 0.168), (0.02, 0.176), (0.012, 0.184), (0.018, 0.196), (0.0, 0.204)], n=20, mat=0, M=T(px, py, 0))
    sp = np.array([(px - 0.078, py, 0.085), (px - 0.12, py, 0.1), (px - 0.145, py, 0.135), (px - 0.16, py, 0.165)])
    mb.tube(sp, [0.02, 0.016, 0.012, 0.009], n=8, mat=0)
    a = np.linspace(-1.2, 1.2, 12)
    hd = np.c_[px + 0.085 + 0.05 * np.cos(a), np.full(12, py), 0.1 + 0.045 * np.sin(a)]
    mb.tube(hd, 0.008, n=6, mat=0)
    return mb, (-0.16, -0.05), 0.03 + 0.05
