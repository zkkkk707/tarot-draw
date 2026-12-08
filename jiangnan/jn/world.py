"""江南十二境 · 世界装配。

空间结构（单位：米，Z 向上，西湖水面 z=0）：
  中央木雕托盘(R=150)：西湖(三潭印月/苏堤/雷峰/保俶/曲院风荷) → 东岸石拱桥 → 临安水巷 → 楼阁花窗 → 宋韵庭院(竹林) → 龙井茶山
  天心：月洞门万向环(z=75)，由南北提梁托举
  外围：三重环形世界 —— 茶山竹海(R185) / 九溪烟树(R225) / 西溪湿地(R270)，以万向节相互嵌套
"""
import bpy
import math
import numpy as np
from . import mats as M, arch as A, nature as N, device as D, scene as SC, atmos as AT
from .core import (MB, T, S, RZ, RX, RY, TAU, xf, smooth, lerp, perlin2, fbm2, srgb, new_coll, empty, instance, to_bl, set_vis)

LAKE_R = 52.0; GROUND = 1.0; GATE_Z = 75.0
PAG = [(29.3, -18.2), (24.2, -12.2), (34.5, -12.6)]   # 三潭印月：位于湖东南，低空航线从三塔之间穿过
XIAOYING = (-2.0, 10.5); LEIFENG = (6.0, -61.0); BAOCHU = (-14.0, 64.0); GUSHAN = (-12.0, 31.0)
SU_X = -33.0; SU_GAPS = (-21.0, 0.0, 21.0)
BRIDGE_X = 52.0; CANAL_HW = 3.2; CANAL_X1 = 91.0; BASIN = (91.0, 98.8, 6.6)
COVER_X = 80.0; SMALL_BRIDGE_X = 65.0
TOWER_X = 103.0; TOWER_W = 11.0; TOWER_D = 7.4
WIN_Z = GROUND + 0.8 + 4.5 + 0.45 + 1.25  # 花窗中心世界高度
GARDEN = (107.2, 134.0, -14.0, 14.0)
POND = (120.5, 0.8, 7.6, 5.6); POND_Z = 0.62
TEA = (127.3, -7.6); TABLE_H = 0.42; TERRACE_Z = GROUND + 0.22
RING_R = [185.0, 225.0, 270.0]; RING_W = [36.0, 42.0, 48.0]
RING_THEME = ['tea', 'forest', 'wetland']
RING_AXIS = [math.radians(180), math.radians(180), math.radians(0)]  # 各环相对父环的枢轴方位


def L(c):  # sRGB hex → 线性 rgb ndarray
    return np.array(srgb(c)[:3])


def wy_of(x):
    return 23.0 + 0.1 * np.clip(x - 50.0, 0, 100)


def disc_fields(x, y):
    """中央托盘地形高度与分区掩码。"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    r = np.hypot(x, y); ang = np.arctan2(y, x)
    ca, sa = np.cos(ang), np.sin(ang)
    lake_r = LAKE_R + 2.2 * perlin2(ca * 2.2 + 7, sa * 2.2, 11) + 1.2 * perlin2(ca * 6, sa * 6 + 3, 12)
    wy = wy_of(x); ay = np.abs(y)
    eastgate = smooth(50.0, 50.5, x) * (ay < wy + 16)
    shore = np.maximum(smooth(-3.5, 2.5, r - lake_r), eastgate)
    base = -2.4 + 3.2 * shore
    amp = smooth(2.0, 40.0, r - lake_r) * (1 - 0.5 * smooth(120, 146, r))
    rid = fbm2(x / 52 + 3.1, y / 52 - 1.7, 21, octaves=5, ridged=True)
    hills = np.maximum(amp * (46 * np.clip(0.5 + 0.5 * rid, 0, 1) ** 1.5 + 6 * fbm2(x / 15, y / 15, 22, octaves=4)), 0)
    zone_city = smooth(wy + 16, wy, ay) * smooth(48.5, 50.5, x) * smooth(111, 106, x)
    zone_gard = smooth(19.5, 15.5, ay) * smooth(103, 106.5, x) * smooth(139, 135, x)
    zone = np.maximum(zone_city, zone_gard)
    east = smooth(98, 108, x) * smooth(0.78, 0.55, np.abs(ang))
    dg = np.sqrt(np.maximum(ay - 15.0, 0) ** 2 + np.maximum(x - 134.5, 0) ** 2 + np.maximum(106 - x, 0) ** 2)
    tea_h = (4 + 25 * np.clip(0.55 + 0.5 * fbm2(x / 34 + 9, y / 34 + 4, 31, octaves=4), 0, 1) ** 1.3) * smooth(0, 26, dg)
    h = base + (1 - zone) * ((1 - east) * hills + east * tea_h)
    h = lerp(h, GROUND, zone)
    tea = east * (1 - zone) * smooth(1.5, 4.0, h) * smooth(149, 140, r)
    # 水道
    canal = ((x > 50.2) & (x < CANAL_X1 + 0.2) & (ay < CANAL_HW + 0.05)) | ((x >= BASIN[0]) & (x < BASIN[1]) & (ay < BASIN[2]))
    h = np.where(canal, -1.5, h)
    px, py, ax, ayy = POND
    pa = np.arctan2(y - py, x - px)
    e = np.hypot((x - px) / ax, (y - py) / ayy) + 0.1 * np.sin(pa * 3 + 1.0) + 0.06 * np.sin(pa * 5 + 2.0)
    pond = e < 1.1
    h = np.where(pond, lerp(-0.5, GROUND, smooth(0.86, 1.1, e)), h)
    # 名胜山体与岛
    d = np.hypot(x - LEIFENG[0], y - LEIFENG[1]); h = np.maximum(h, np.where(d < 30, 0.6 + np.minimum(9.5 * np.exp(-(d / 9.5) ** 2), 6.8), -9))
    d = np.hypot(x - BAOCHU[0], y - BAOCHU[1]); h = np.maximum(h, np.where(d < 32, 0.6 + np.minimum(16 * np.exp(-(d / 10.0) ** 2), 14.0), -9))
    e2 = np.hypot((x - GUSHAN[0]) / 9.0, (y - GUSHAN[1]) / 5.0); h = np.maximum(h, -2.4 + 6.4 * smooth(1.25, 0.3, e2))
    d = np.hypot(x - XIAOYING[0], y - XIAOYING[1]); h = np.maximum(h, -2.4 + 3.0 * smooth(6.4, 4.8, d))
    gap = np.zeros_like(x)
    for g in SU_GAPS: gap = np.maximum(gap, (np.abs(y - g) < 2.3).astype(float))
    su = smooth(2.1, 1.4, np.abs(x - SU_X)) * (ay < 40.5) * (1 - gap)
    h = np.maximum(h, -2.4 + 3.0 * su)
    h = lerp(h, 1.2, smooth(141.0, 149.3, r))
    return dict(h=h, r=r, zone=zone, tea=tea, canal=canal, pond=pond, lake_r=lake_r, shore=shore, east=east, su=su, amp=amp)


def ramp(v, stops):
    v = np.asarray(v, float); out = np.zeros(v.shape + (3,))
    xs = [s[0] for s in stops]; cs = [L(s[1]) if isinstance(s[1], str) else np.asarray(s[1]) for s in stops]
    for k in range(3):
        out[..., k] = np.interp(v, xs, [c[k] for c in cs])
    return out


def qinglu(h, slope, n1, base=1.0, hmax=42.0):
    """青绿设色：赭石山脚 → 石绿山腰 → 石青峰顶，陡处见墨。"""
    hn = np.clip((h - base) / hmax + 0.08 * n1, 0, 1)
    col = ramp(hn, [(0.0, '#8a8f58'), (0.1, '#5f8a4c'), (0.3, '#3f9068'), (0.55, '#3d9c86'), (0.75, '#3a7fa6'), (1.0, '#6aa8c6')])
    rock = smooth(0.75, 1.5, slope)[..., None]
    col = col * (1 - rock * 0.6) + L('#2f3d3c') * rock * 0.6
    return col


def set_colors(ob, cols):
    me = ob.data
    ca = me.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='POINT')
    rgba = np.ones((len(me.vertices), 4), np.float32); rgba[:, :3] = cols.reshape(-1, 3)
    ca.data.foreach_set('color', rgba.ravel())


def set_face_mats(ob, idx):
    ob.data.polygons.foreach_set('material_index', np.asarray(idx, np.int32).ravel()); ob.data.update()


class World:
    def __init__(self, sc, lod=1.0):
        self.sc = sc; self.lod = lod; self.h = {}
        self.rng = np.random.default_rng(2026)
        self.protos = new_coll('Protos'); self.protos.hide_render = True; self.protos.hide_viewport = True
        self.AM = SC.arch_mats(); self.BM = SC.bridge_mats()
        self.bark = M.wood('JN_Bark', '#1d1611', '#3b2f24', scale=3, rough=0.8, stretch=(6, 6, 0.6))
        self.lights = {}

    # ------------------------------------------------------------- 原型
    def proto(self, name, mb, mats):
        return mb.build('P_' + name, mats, coll=self.protos)

    def make_protos(self):
        P = {}
        lf = [self.bark, M.foliage('JN_LeafD', '#1f4a2c'), M.foliage('JN_LeafL', '#4a8448', tip='#8fb35a')]
        lf2 = [self.bark, M.foliage('JN_LeafD2', '#245038'), M.foliage('JN_LeafL2', '#5f9050', tip='#b0bf5c')]
        au = [self.bark, M.foliage('JN_LeafD3', '#3a2a1c'), M.foliage('JN_LeafA', '#a8662c', tip='#d7a04a', var=0.25)]
        pn = [self.bark, M.foliage('JN_PineD', '#173a2c'), M.foliage('JN_PineL', '#2f6a50')]
        wl = [self.bark, M.foliage('JN_WillowS', '#5d7a3a'), M.foliage('JN_WillowL', '#7fa046', tip='#b3c768')]
        pc = [self.bark, M.foliage('JN_Peach', '#e59ab0', var=0.08, tip='#f6d5dc'), M.foliage('JN_PeachLeaf', '#5f8a3c')]
        bm = [M.simple('JN_Culm', '#4f7436', 0.35, var=0.12), M.simple('JN_Node', '#a8a56a', 0.5), M.foliage('JN_BLeaf', '#3a652c', tip='#7f9c46')]
        P['bl'] = [self.proto(f'bl{i}', N.tree_broadleaf(i, h=6 + i % 3, spread=2.8 + 0.3 * (i % 3), clumps=5 + i % 3, n_cards=90), lf if i % 2 else lf2) for i in range(4)]
        P['bl_lo'] = [self.proto(f'bllo{i}', N.tree_broadleaf(20 + i, h=6.5, spread=3.2, clumps=4, n_cards=36, card=0.7), lf if i % 2 else lf2) for i in range(3)]
        P['au_lo'] = [self.proto(f'aulo{i}', N.tree_broadleaf(30 + i, h=6.0, spread=3.0, clumps=4, n_cards=36, card=0.7), au) for i in range(2)]
        P['pine'] = [self.proto(f'pine{i}', N.tree_pine(40 + i, h=8 + i), pn) for i in range(3)]
        P['willow'] = [self.proto(f'willow{i}', N.tree_willow(50 + i, h=7 + 0.6 * i, strands=110), wl) for i in range(3)]
        P['peach'] = [self.proto(f'peach{i}', N.tree_peach(60 + i), pc) for i in range(2)]
        P['bamboo'] = [self.proto(f'bamboo{i}', N.bamboo(70 + i, h=7.5 + 0.7 * i), bm) for i in range(5)]
        P['bamboo_lo'] = [self.proto(f'bamboolo{i}', N.bamboo(80 + i, h=8.0, leaves=0.5), bm) for i in range(2)]
        rk = M.stone('JN_Rock', color='#6a706c', brick=None, wet=0.55, moss=0.75)
        P['rock'] = [self.proto(f'rock{i}', N.rock(90 + i, 1.0, sub=3, taihu=i >= 3), [rk]) for i in range(5)]
        lo = [M.foliage('JN_Lotus', '#4b8660', rough=0.4, tip='#8fb37a'), M.simple('JN_Stem', '#3f6a3a'), M.simple('JN_Petal', '#f0b7c4', 0.5)]
        P['lotus'] = [self.proto(f'lotus{i}', N.lotus_patch(100 + i, 46, 4.2, 8), lo) for i in range(3)]
        P['reeds'] = [self.proto('reeds', N.reeds(1, 70, 2.2), [M.foliage('JN_Reed', '#8a8a4a')])]
        bt = [M.wood('JN_Boat', '#241810', '#43301e', scale=3), M.simple('JN_Peng', '#14110f', 0.8), M.simple('JN_Cloth', '#3c4a52', 0.8)]
        P['boat'] = [self.proto('boat', A.boat(), bt), self.proto('boat2', A.boat(canopy=False), bt)]
        fg = lambda robe, umb: [M.simple('JN_Robe' + robe, robe, 0.85), M.simple('JN_Skin', '#c9a182', 0.6), M.simple('JN_Umb' + umb, umb, 0.55)]
        P['fig'] = [self.proto('fig0', A.figure(True, 0), fg('#39505a', '#a8742c')), self.proto('fig1', A.figure(True, 1), fg('#5a4a42', '#8c2f24')),
                    self.proto('fig2', A.figure(True, 2), fg('#6b7468', '#c9b27a')), self.proto('fig3', A.figure(False, 3, hat=True), fg('#4a4f45', '#b89a5a'))]
        lm = [M.lantern_paper('JN_Lantern'), self.AM[A.WOOD]]
        P['lantern'] = [self.proto('lantern', A.lantern(1.0), lm)]
        # 城市建筑原型
        specs = [dict(W=7.0, D=5.0, floors=2, roof='gable', seed=1), dict(W=8.4, D=5.6, floors=2, roof='hip', seed=2),
                 dict(W=5.2, D=4.6, floors=1, roof='gable', seed=3), dict(W=6.2, D=5.0, floors=2, roof='gable', seed=4, skirt=False),
                 dict(W=9.6, D=6.0, floors=2, roof='hip', seed=5), dict(W=5.6, D=5.0, floors=1, roof='hip', seed=6),
                 dict(W=6.6, D=4.8, floors=2, roof='gable', seed=7), dict(W=4.6, D=4.4, floors=1, roof='gable', seed=8, balcony=False)]
        P['hall'] = []
        for i, sp in enumerate(specs):
            mb, top = A.hall(**sp); ob = self.proto(f'hall{i}', mb, SC.arch_mats(i)); ob['W'] = sp['W']; ob['D'] = sp['D']; ob['top'] = top
            P['hall'].append(ob)
        P['pav6'] = [self.proto('pav6', A.pavilion(6), self.AM)]; P['pav4'] = [self.proto('pav4', A.pavilion(4, R=2.0, h=2.8, roof_h=1.8), self.AM)]
        self.P = P

    def place(self, key, mats, name, coll, parent=None, idx=None):
        """按矩阵列表实例化原型（循环取用变体）。"""
        protos = self.P[key]; out = []
        for i, Mx in enumerate(mats):
            p = protos[(idx[i] if idx is not None else i) % len(protos)]
            out += instance(p, [Mx], f'{name}{i}', coll, parent)
        return out

    def hgt(self, x, y):
        return float(disc_fields(np.array([x]), np.array([y]))['h'][0])

    # ------------------------------------------------------------- 中央托盘地形
    def build_disc(self):
        coll = new_coll('Disc'); self.c_disc = coll
        nr = int(300 * self.lod); nth = int(1440 * self.lod); nth -= nth % 8
        r = np.linspace(0.6, 149.6, nr); th = TAU * np.arange(nth) / nth
        TH, R = np.meshgrid(th, r, indexing='ij')
        X = R * np.cos(TH); Y = R * np.sin(TH)
        F = disc_fields(X, Y); H = F['h']
        e = 0.5
        hx = (disc_fields(X + e, Y)['h'] - H) / e; hy = (disc_fields(X, Y + e)['h'] - H) / e
        slope = np.hypot(hx, hy)
        n1 = fbm2(X / 9, Y / 9, 77, octaves=3)
        col = qinglu(H, slope, n1)
        # 低地草色 / 湖底 / 岸线 / 城市铺地 / 茶山底色
        low = smooth(6.0, 1.0, H)[..., None]
        col = col * (1 - low) + ramp(n1, [(-1, '#4c5a34'), (1, '#6a7044')]) * low
        wet = smooth(0.9, 0.1, H)[..., None]; col = col * (1 - wet) + L('#3c4234') * wet
        bed = smooth(0.0, -0.8, H)[..., None]; col = col * (1 - bed) + L('#10201c') * bed
        z = F['zone'][..., None]; col = col * (1 - z) + L('#565a55') * z
        gz = (smooth(103, 107, X) * z[..., 0])[..., None]; col = col * (1 - gz) + ramp(n1, [(-1, '#3d4a30'), (1, '#55603c')]) * gz
        mb = MB(); mb.grid(np.stack([X, Y, H], -1), mat=0, wrap_u=True)
        ob = mb.build('DiscTerrain', [M.terrain('JN_Terrain'), self.tea_mat()], coll)
        set_colors(ob, col)
        teaf = (F['tea'][:, :-1] > 0.5)
        set_face_mats(ob, teaf.astype(np.int32))
        # 水面
        wm = MB(); wm.lathe([(57.0, 0.0), (0.0, 0.0)], n=96, mat=0, smooth=False)
        wm.box(((50 + BASIN[1]) / 2 + 2, 0, -0.05), (BASIN[1] - 50 + 6, 2 * BASIN[2] + 2, 0.1), mat=0)
        wob = wm.build('Water', [M.water('JN_Water')], coll)
        pm = MB(); pm.box((POND[0], POND[1], POND_Z - 0.05), (POND[2] * 2 + 3, POND[3] * 2 + 3, 0.1), mat=0)
        pm.build('PondWater', [M.water('JN_PondWater', deep='#122a22', shallow='#2f4f3c', ripple=0.35, rain=1.6, rain_scale=2.6)], coll)
        # 托盘
        D.tray().build('Tray', self.dev_mats(), coll)

    def tea_mat(self, radial=False, R=0.0, name='JN_TeaHill', dev=0.0):
        key = ('tea', name)
        if key in M._cache: return M._cache[key]
        m, t = M._new(name)
        tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']; x, y, z = t.sep(p)
        if radial:
            hgt = t.math('SUBTRACT', R, t.math('SQRT', t.math('ADD', t.math('MULTIPLY', x, x), t.math('MULTIPLY', y, y))))
        else:
            hgt = z
        wob = t.noise(p, 0.35, 2.0, 0.5)
        ph = t.math('FRACT', t.math('ADD', t.math('DIVIDE', hgt, 0.62), t.math('MULTIPLY', wob, 0.5)))
        row = t.math('MULTIPLY', t.maprange(ph, 0.05, 0.3, 0.0, 1.0, 'SMOOTHSTEP'), t.maprange(ph, 0.62, 0.86, 1.0, 0.0, 'SMOOTHSTEP'))
        n2 = t.noise(p, 3.2, 3.0, 0.6); n3 = t.noise(p, 0.12, 3.0, 0.5)
        bush = t.mix(t.maprange(n2, 0.3, 0.7), M.srgb('#1f4a25'), M.srgb('#4f8232'))
        bush = t.mix(t.maprange(n3, 0.35, 0.7, 0.0, 0.5), bush, M.srgb('#2c5a4a'))
        col = t.mix(row, M.srgb('#4d452c'), bush)
        hh = t.math('ADD', t.math('MULTIPLY', row, 0.5), t.math('MULTIPLY', n2, 0.12))
        b = M._pbsdf(t, **{'Base Color': col, 'Roughness': 0.7, 'Normal': t.bump(hh, 0.9, 0.6)})
        M._cache[key] = M._finish(m, t, b.outputs[0], dev)
        return M._cache[key]

    def dev_mats(self):
        return [M.wood('JN_DevWood', '#1c0f08', '#44291a', scale=1.0, polar=True, wear=0.4, dev=1.0, rough=0.42),
                M.bronze('JN_DevBronze', dev=1.0), M.simple('JN_DevGold', '#c9a45c', 0.3, 1.0, dev=1.0),
                M.wood('JN_DevWoodPlain', '#1a0e08', '#3a2214', scale=1.0, polar=True, wear=0.0, dev=1.0, rough=0.4)]

    # ------------------------------------------------------------- 植被
    def scatter_trees(self):
        coll = new_coll('Trees'); rng = self.rng
        n = int(60000 * self.lod)
        a = rng.uniform(0, TAU, n); rr = 149 * np.sqrt(rng.uniform(0.1, 1, n))
        x = rr * np.cos(a); y = rr * np.sin(a)
        F = disc_fields(x, y); h = F['h']
        e = 0.8; sl = np.hypot(disc_fields(x + e, y)['h'] - h, disc_fields(x, y + e)['h'] - h) / e
        dens = fbm2(x / 22, y / 22, 5, octaves=3)
        ok = (h > 2.2) & (F['zone'] < 0.02) & (F['tea'] < 0.3) & (sl < 1.25) & (rr < 147) & (dens > -0.15)
        ok &= rng.random(n) < np.clip(1.1 - h / 46.0, 0.12, 1.0) * 0.55
        idx = np.nonzero(ok)[0][: int(5200 * self.lod)]
        mats = []; kinds = []
        for i in idx:
            pine = rng.random() < (0.18 + 0.5 * smooth(18, 38, h[i]))
            s = rng.uniform(0.75, 1.3) * (1.0 if not pine else 0.9)
            mats.append(T(x[i], y[i], h[i] - 0.15) @ RZ(rng.uniform(0, TAU)) @ S(s, s, s * rng.uniform(0.9, 1.25)))
            kinds.append('pine' if pine else ('au_lo' if rng.random() < 0.07 else 'bl_lo'))
        for k in ('pine', 'bl_lo', 'au_lo'):
            ms = [m for m, kk in zip(mats, kinds) if kk == k]
            self.place(k, ms, 'T_' + k, coll, idx=rng.integers(0, 9, len(ms)))
        # 茶山间的竹丛与孤树
        ms = []
        for _ in range(int(260 * self.lod)):
            xx = rng.uniform(100, 148); yy = rng.uniform(-60, 60)
            f = disc_fields(np.array([xx]), np.array([yy]))
            if f['tea'][0] > 0.5 and fbm2(np.array([xx / 9]), np.array([yy / 9]), 9)[0] > 0.28:
                ms.append(T(xx, yy, f['h'][0] - 0.1) @ RZ(rng.uniform(0, TAU)) @ S(rng.uniform(0.7, 1.1)))
        self.place('bl_lo', ms, 'T_tea', coll, idx=rng.integers(0, 9, len(ms)))

    # ------------------------------------------------------------- 西湖
    def build_lake(self):
        coll = new_coll('Lake'); rng = self.rng; AM = self.AM
        sp = [M.stone('JN_StonePag', color='#8a8d86', brick=None, wet=0.7, moss=0.55), M.glow('JN_Candle', '#ffb060', 16.0), AM[A.STONE]]
        pg = self.proto('stonepag', A.stone_pagoda(), sp)
        instance(pg, [T(x, y, 0.3) @ RZ(0.4 * i) for i, (x, y) in enumerate(PAG)], 'SanTan', coll)
        # 小瀛洲
        x0, y0 = XIAOYING
        em = MB(); em.lathe([(5.3, -1.0), (5.3, 0.62), (4.9, 0.62), (4.9, 0.5)], n=48, mat=0); em.build('XY_bank', [self.BM[A.STONE]], coll, M=T(x0, y0, 0))
        self.place('pav6', [T(x0, y0, 0.55) @ RZ(0.3)], 'XY_pav', coll)
        self.place('willow', [T(x0 + 3.6 * math.cos(a), y0 + 3.6 * math.sin(a), 0.5) @ RZ(a) @ S(0.8) for a in (0.6, 2.3, 3.6, 5.2)], 'XY_wil', coll)
        self.place('rock', [T(x0 + 4.6 * math.cos(a), y0 + 4.6 * math.sin(a), 0.2) @ RZ(a * 3) @ S(0.6) for a in (1.4, 2.9, 4.4, 5.9)], 'XY_rock', coll)
        # 孤山
        self.place('pav4', [T(GUSHAN[0] + 1, GUSHAN[1], self.hgt(GUSHAN[0] + 1, GUSHAN[1]) - 0.1)], 'GS_pav', coll)
        ms = []
        for _ in range(16):
            xx = GUSHAN[0] + rng.uniform(-8, 8); yy = GUSHAN[1] + rng.uniform(-4, 4); hh = self.hgt(xx, yy)
            if hh > 0.4 and abs(xx - GUSHAN[0] - 1) > 3: ms.append(T(xx, yy, hh - 0.1) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.6, 0.9)))
        self.place('bl', ms, 'GS_tree', coll)
        # 苏堤：一株杨柳一株桃 + 三座小拱桥
        wm = []; pm = []
        for i, yy in enumerate(np.arange(-38.5, 38.6, 2.6)):
            if min(abs(yy - g) for g in SU_GAPS) < 4.2: continue
            side = 1 if i % 2 else -1
            (wm if i % 2 else pm).append(T(SU_X + side * 0.9, yy, 0.55) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.62, 0.8) if i % 2 else rng.uniform(0.8, 1.1)))
        self.place('willow', wm, 'SU_wil', coll); self.place('peach', pm, 'SU_peach', coll)
        sb = self.proto('subridge', A.arch_bridge(r=1.9, width=2.8, length=7.4, ground=0.6, crown=0.5), self.BM)
        instance(sb, [T(SU_X, g, 0) for g in SU_GAPS], 'SU_bridge', coll)
        # 雷峰塔 / 保俶塔
        mb, _ = A.leifeng(); lf = mb.build('Leifeng', AM, coll, M=T(LEIFENG[0], LEIFENG[1], self.hgt(*LEIFENG) - 0.2) @ S(1.2))
        A.baochu().build('Baochu', [AM[0], AM[1], AM[2], AM[3], AM[4], M.stone('JN_Brick', color='#8f8774', brick=(0.5, 0.2), wet=0.4, axis='xz'), AM[6], AM[7], AM[8], AM[9]],
                         coll, M=T(BAOCHU[0], BAOCHU[1], self.hgt(*BAOCHU) - 0.3))
        # 东岸堤：驳岸石、垂柳、湖亭
        q = MB()
        for sgn in (-1, 1):
            q.box((50.15, sgn * (CANAL_HW + 0.2 + 13.5), -0.2), (0.7, 27.0, 2.5), mat=0)
        q.build('EastQuay', [self.BM[A.STONE]], coll)
        ms = [T(51.6, sgn * yy, GROUND - 0.05) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.8, 1.0)) for sgn in (-1, 1) for yy in (10.5, 16.5, 22.5)]
        self.place('willow', ms, 'E_wil', coll)
        self.place('pav6', [T(46.5, -15.5, -0.1) @ RZ(0.5) @ S(0.95)], 'E_pav', coll)
        pe = MB(); pe.lathe([(3.4, -1.6), (3.4, 0.4), (0, 0.4)], n=6, mat=0, smooth=False); pe.build('E_pier', [self.BM[A.STONE]], coll, M=T(46.5, -15.5, 0) @ RZ(0.5))
        # 环湖岸柳
        ms = []
        for a in np.arange(0.5, TAU - 0.5, 0.085):
            rr = LAKE_R + 2.2 * perlin2(np.array([math.cos(a) * 2.2 + 7]), np.array([math.sin(a) * 2.2]), 11)[0] + 1.6
            xx, yy = rr * math.cos(a), rr * math.sin(a)
            hh = self.hgt(xx, yy)
            if 0.2 < hh < 2.5 and rng.random() < 0.75: ms.append(T(xx, yy, hh - 0.1) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.7, 1.05)))
        self.place('willow', ms, 'Shore_wil', coll, idx=rng.integers(0, 3, len(ms)))
        # 曲院风荷 + 近岸荷
        ms = [T(-27 + dx, 35 + dy, 0.03) @ RZ(rng.uniform(0, 6)) for dx, dy in ((0, 0), (6.5, -3), (-5, -5.5), (2, -8), (9, 3))]
        ms += [T(40.5, -11.5, 0.03), T(41, 9.0, 0.03) @ RZ(1.0), T(18, -34, 0.03) @ RZ(2.0), T(3.5, 13.5, 0.03) @ S(0.7), T(-17, -15.5, 0.03) @ S(0.6)]
        self.place('lotus', ms, 'Lotus', coll)
        self.place('pav4', [T(-31.5, 41.5, self.hgt(-31.5, 41.5) - 0.1)], 'QY_pav', coll)
        self.place('reeds', [T(LAKE_R * math.cos(a) * 0.985, LAKE_R * math.sin(a) * 0.985, 0.0) @ RZ(a) for a in np.arange(1.2, 5.2, 0.16) if rng.random() < 0.6], 'Reeds', coll)
        # 小舟
        b1 = self.place('boat', [T(27.0, -5.2, 0.05) @ RZ(0.35)], 'Boat_a', coll)[0]
        f1 = self.place('fig', [T(28.8, -4.6, 0.18) @ RZ(0.35) @ S(1.0)], 'Boat_a_fig', coll, idx=[3])[0]
        b2 = self.place('boat', [T(27, 11, 0.05) @ RZ(2.6), T(-24, 12, 0.05) @ RZ(1.2), T(14.5, -36, 0.05) @ RZ(-0.5)], 'Boat_b', coll, idx=[1, 0, 1])
        self.h['boats'] = [(b1, (0.5, 0.18, 0)), (f1, (0.5, 0.18, 0)), (b2[0], (-0.35, 0.2, 0)), (b2[1], (0.12, 0.3, 0))]
        # 大石拱桥（湖—城的水门）
        A.arch_bridge(r=3.0, width=4.2, length=17.0, ground=GROUND).build('GateBridge', self.BM, coll, M=T(BRIDGE_X, 0, 0))
        self.place('fig', [T(BRIDGE_X + 0.5, -1.2, 3.72) @ RZ(1.2), T(BRIDGE_X - 0.6, 4.2, 3.0) @ RZ(-1.9)], 'Bridge_fig', coll, idx=[1, 2])
        # 暖光
        self.add_point('LeifengGlow', (LEIFENG[0] - 8, LEIFENG[1] + 12, 20), 5200, (1.0, 0.62, 0.3), 3.0)

    def add_point(self, name, loc, energy, color, radius=0.2, kind='POINT', key=None):
        l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = color
        if kind == 'POINT': l.shadow_soft_size = radius
        o = bpy.data.objects.new(name, l); self.sc.collection.objects.link(o); o.location = loc
        o.visible_glossy = False; o.visible_camera = False
        self.lights[name] = o
        return o

    # ------------------------------------------------------------- 临安水巷
    def build_city(self):
        coll = new_coll('City'); rng = self.rng; AM = self.AM; BM = self.BM
        halls = self.P['hall']
        # 驳岸与街面
        q = MB()
        L0 = 54.4; L1 = CANAL_X1
        for sgn in (-1, 1):
            q.box(((L0 + L1) / 2, sgn * (CANAL_HW + 0.3), -0.25), (L1 - L0, 0.6, 2.56), mat=0)
            q.box((BASIN[0] + 0.3, sgn * (CANAL_HW + (BASIN[2] - CANAL_HW) / 2 + 0.3), -0.25), (0.6, BASIN[2] - CANAL_HW, 2.56), mat=0)
            q.box(((BASIN[0] + BASIN[1]) / 2, sgn * (BASIN[2] + 0.3), -0.25), (BASIN[1] - BASIN[0] + 1.2, 0.6, 2.56), mat=0)
            # 河埠头
            for sx in ((58.5, 73.5, 86.5) if sgn < 0 else (61.0, 76.0)):
                for k in range(5):
                    q.box((sx, sgn * (CANAL_HW - 0.2 - 0.26 * k), 0.92 - 0.24 * k - 0.4), (2.2, 0.3, 0.8), mat=0)
        q.box((BASIN[1] + 0.3, 0, -0.25), (0.6, 2 * BASIN[2] + 1.2, 2.56), mat=0)
        q.build('Quay', [BM[A.STONE]], coll)
        pv = MB()
        pv.box(((50.5 + 99) / 2, -(CANAL_HW + 0.6 + 1.9), GROUND - 0.03), (48.5, 3.8, 0.1), mat=0)
        pv.box(((50.5 + 99) / 2, (CANAL_HW + 0.6 + 0.5), GROUND - 0.03), (48.5, 1.0, 0.1), mat=0)
        for sgn in (-1, 1): pv.box((52.0, sgn * 13.3, GROUND - 0.035), (5.0, 19.4, 0.1), mat=0)
        pv.build('Paving', [M.stone('JN_Pave', color='#676b66', brick=(0.62, 0.31), wet=0.75, axis='xy', moss=0.25)], coll)
        # 北岸：枕水人家（正面朝南=局部-Y）；南岸：沿街店铺（旋转180°）
        lan = []
        for (sgn, y_front, x_start) in ((1, CANAL_HW + 1.25, 56.0), (-1, -(CANAL_HW + 4.6), 56.4)):
            x = x_start; i = 0
            while x < 97.0:
                p = halls[rng.integers(0, len(halls))] if not (sgn > 0 and i == 0) else halls[1]
                W = p['W']; Dp = p['D']
                if x + W > 98.5: break
                cx = x + W / 2
                if abs(cx - COVER_X) < W / 2 + 2.2 and sgn < 0: x += 2.0; continue
                Mx = T(cx, y_front + sgn * (Dp / 2), GROUND) @ (RZ(math.pi) if sgn < 0 else np.eye(4))
                instance(p, [Mx], f'House_{"N" if sgn > 0 else "S"}{i}', coll)
                for lx in np.arange(x + 1.1, x + W - 0.6, 2.3):
                    lan.append((lx, y_front - sgn * 1.05, GROUND + 0.45 + 2.55))
                x += W + rng.uniform(0.9, 1.6); i += 1
            # 后排
            x = x_start + 1.5; i = 0
            while x < 100:
                p = halls[rng.integers(0, len(halls))]; W = p['W']; Dp = p['D']
                Mx = T(x + W / 2, y_front + sgn * (9.5 + Dp / 2 + rng.uniform(0, 2)), GROUND) @ RZ(rng.choice([0, math.pi, math.pi / 2]))
                instance(p, [Mx], f'House2_{"N" if sgn > 0 else "S"}{i}', coll)
                x += W + rng.uniform(1.6, 3.2); i += 1
        # 灯笼
        lan = [l for l in lan if rng.random() < 0.8]
        self.place('lantern', [T(*l) for l in lan], 'Lantern', coll)
        k = 0
        for l in lan[::3]:
            self.add_point(f'LanL{k}', (l[0], l[1] - 0.2 * np.sign(l[1]), l[2] - 0.35), 240, (1.0, 0.5, 0.2), 0.25); k += 1
        # 小石拱桥
        A.arch_bridge(r=2.9, width=2.8, length=12.5, ground=GROUND, crown=0.55).build('SmallBridge', BM, coll, M=T(SMALL_BRIDGE_X, 0, 0))
        # 廊桥
        cb = MB(); zd = 3.5; hwb = 1.6
        cb.box((0, 0, zd - 0.15), (2 * hwb + 0.3, 2 * (CANAL_HW + 1.4), 0.3), mat=A.WOOD)
        for sy in (-1, 1):
            cb.box((0, sy * (CANAL_HW + 0.9), (zd - 0.3 - 1.0) / 2 + 0.2), (2 * hwb, 1.4, zd - 0.3 + 0.6), mat=A.STONE)
            for k in range(6):
                cb.box((0, sy * (CANAL_HW + 1.7 + 0.32 * k), GROUND + (zd - GROUND) * (1 - (k + 0.5) / 6) / 1 - 0.2), (2 * hwb - 0.3, 0.34, 0.4), mat=A.STONE)
        ys = np.linspace(-(CANAL_HW + 1.2), CANAL_HW + 1.2, 5)
        for yy in ys:
            for sx in (-1, 1):
                cb.cyl((sx * hwb, yy, zd), (sx * hwb, yy, zd + 2.6), 0.11, n=8, mat=A.COLUMN)
        for sx in (-1, 1):
            cb.box((sx * hwb, 0, zd + 2.5), (0.14, 2 * (CANAL_HW + 1.3), 0.22), mat=A.WOOD)
            for a, b in zip(ys[:-1], ys[1:]):
                A.railing(cb, (sx * hwb, a, zd), (sx * hwb, b, zd), h=0.8, n_posts=2)
        cb.merge(A.roof_gable(2 * (CANAL_HW + 1.3), 2 * hwb, 1.3, over_x=0.5, over_y=0.85, res=0.14), T(0, 0, zd + 2.62) @ RZ(math.pi / 2))
        cb.build('CoverBridge', AM, coll, M=T(COVER_X, 0, 0))
        lz = zd + 2.05
        cl = [(COVER_X + sx * (hwb + 0.3), yy, lz) for sx in (-1, 1) for yy in ys]
        self.place('lantern', [T(*l) @ S(0.85) for l in cl], 'CB_Lantern', coll)
        self.add_point('CB_L0', (COVER_X, -1.6, zd + 1.9), 300, (1.0, 0.55, 0.25), 0.3); self.add_point('CB_L1', (COVER_X, 1.6, zd + 1.9), 300, (1.0, 0.55, 0.25), 0.3)
        # 行人、乌篷船、岸柳
        yq = -(CANAL_HW + 2.2)
        figs = [T(57.5, yq, GROUND + 0.02) @ RZ(0.3), T(62.3, yq - 0.6, GROUND + 0.02) @ RZ(2.9), T(70.2, yq + 0.3, GROUND + 0.02) @ RZ(0.1), T(77.0, yq - 0.4, GROUND + 0.02) @ RZ(3.3),
                T(87.4, yq, GROUND + 0.02) @ RZ(-0.2), T(SMALL_BRIDGE_X + 0.2, 0.6, 3.42) @ RZ(1.4), T(COVER_X - 0.3, -0.9, zd + 0.02) @ RZ(1.7), T(93.5, yq - 0.2, GROUND + 0.02) @ RZ(1.0)]
        fo = self.place('fig', figs, 'Citizen', coll, idx=[0, 1, 2, 0, 1, 2, 0, 2])
        self.h['walkers'] = [(fo[0], (0.7, 0, 0)), (fo[1], (-0.6, 0, 0)), (fo[2], (0.55, 0, 0)), (fo[3], (-0.7, 0, 0)), (fo[4], (0.6, 0, 0))]
        bo = self.place('boat', [T(59.5, 2.0, 0.05) @ RZ(0.05), T(74.5, -2.1, 0.05) @ RZ(math.pi - 0.06), T(87.0, 1.2, 0.05) @ RZ(0.12), T(95.2, -4.2, 0.05) @ RZ(0.9)], 'Wupeng', coll)
        self.h['boats'] += [(bo[2], (-0.4, 0, 0))]
        self.place('willow', [T(69.0, yq + 1.5, GROUND) @ S(0.7), T(84.5, yq + 1.6, GROUND) @ RZ(2) @ S(0.75), T(96.5, -8.6, GROUND) @ RZ(1) @ S(0.85), T(96.0, 8.8, GROUND) @ RZ(4) @ S(0.8)], 'City_wil', coll)

    # ------------------------------------------------------------- 楼阁（花窗转场）
    def build_tower(self):
        coll = new_coll('Tower'); AM = self.AM
        W, Dp = TOWER_W, TOWER_D  # 局部：X=面阔(世界Y)，正面 -Y(世界 -X，朝运河)
        mb = MB(); base = 0.8; f1 = 4.5; f2 = 3.7
        mb.box((0, 0, base / 2), (W + 1.6, Dp + 1.6, base), mat=A.STONE)
        for k in range(4): mb.box((0, -Dp / 2 - 1.0 - 0.3 * k, base - 0.2 * (k + 1) + 0.1 - 0.4), (4.0, 0.32, 0.8), mat=A.STONE)
        for k in range(3): mb.box((0, Dp / 2 + 0.95 + 0.3 * k, base - 0.2 * (k + 1) + 0.1 - 0.3), (5.0, 0.32, 0.6), mat=A.STONE)
        bays = [-W / 2, -W / 2 + 2.6, -1.45, 1.45, W / 2 - 2.6, W / 2]
        zs = [(base, base + f1), (base + f1 + 0.45, base + f1 + 0.45 + f2)]
        for fi, (z0, z1) in enumerate(zs):
            for xx in bays:
                for yy in (-Dp / 2, Dp / 2):
                    mb.cyl((xx, yy, z0), (xx, yy, z1), 0.17, 0.15, n=12, mat=A.COLUMN)
                    mb.cyl((xx, yy, z0), (xx, yy, z0 + 0.14), 0.25, 0.2, n=12, mat=A.STONE)
            for yy in (-Dp / 2, Dp / 2): mb.box((0, yy, z1 - 0.18), (W + 0.4, 0.2, 0.36), mat=A.WOOD)
            for xx in (-W / 2, W / 2): mb.box((xx, 0, z1 - 0.18), (0.2, Dp + 0.4, 0.36), mat=A.WOOD)
            for xx in (-W / 2, W / 2): mb.box((xx, 0, (z0 + z1 - 0.36) / 2), (0.16, Dp - 0.3, z1 - z0 - 0.36), mat=A.PLASTER)
            for xx in (-1.45, 1.45): mb.box((xx, 0, z1 - 0.5), (0.18, Dp, 0.28), mat=A.WOOD)  # 室内梁
            if fi == 0:
                mb.box((0, Dp / 2, (z0 + z1 - 0.36) / 2), (W - 0.3, 0.16, z1 - z0 - 0.36), mat=A.PLASTER)
                for i in range(5):
                    xa, xb = bays[i], bays[i + 1]; xc = (xa + xb) / 2; bw = xb - xa - 0.34
                    sill = 0.0 if i == 2 else 0.9
                    if sill: mb.box((xc, -Dp / 2, z0 + sill / 2), (bw, 0.14, sill), mat=A.PLASTER)
                    hh = z1 - z0 - 0.4 - sill
                    mb.box((xc, -Dp / 2 + 0.03, z0 + sill + hh / 2), (bw, 0.05, hh), mat=A.PAPER)
                    A.lattice_rect(mb, bw, hh, T(xc, -Dp / 2 - 0.02, z0 + sill + hh / 2), pattern='fret' if i != 2 else 'grid', cell=0.26, bar=0.035, depth=0.05, frame=0.09, mat=A.WOOD)
            else:
                # 二层：正面中间为可开启花窗（独立物体），两侧固定花窗；背面敞轩
                for i in (0, 1, 3, 4):
                    xa, xb = bays[i], bays[i + 1]; xc = (xa + xb) / 2; bw = xb - xa - 0.34
                    mb.box((xc, -Dp / 2, z0 + 0.225), (bw, 0.12, 0.45), mat=A.WOOD)
                    hh = z1 - z0 - 0.4 - 0.45
                    A.lattice_rect(mb, bw, hh, T(xc, -Dp / 2, z0 + 0.45 + hh / 2), pattern='fret', cell=0.22, bar=0.03, depth=0.045, frame=0.08, mat=A.WOOD)
                    mb.box((xc, -Dp / 2 + 0.06, z0 + 0.45 + hh / 2), (bw, 0.015, hh), mat=A.PAPER)
                mb.box((0, -Dp / 2, z0 + 0.225), (2.56, 0.12, 0.45), mat=A.WOOD)
                mb.box((0, -Dp / 2, z0 + 0.45 + 2.5 + 0.2), (2.56, 0.12, z1 - z0 - 0.36 - 0.45 - 2.5 - 0.2 + 0.4), mat=A.WOOD)
                for i in range(5):
                    A.railing(mb, (bays[i], Dp / 2 + 0.02, z0), (bays[i + 1], Dp / 2 + 0.02, z0), h=0.7, n_posts=2)
                mb.box((0, 0, z0 - 0.1), (W + 0.6, Dp + 0.6, 0.2), mat=A.WOOD)  # 楼板
                mb.box((0, 0, z1 + 0.02), (W + 0.2, Dp + 0.2, 0.08), mat=A.WOOD)  # 天花
        zt = zs[0][1]
        mb.merge(A.roof_hip(W, Dp, 2.2, over=1.5, lift=0.4, clamp_t=0.44), T(0, 0, zt - 0.55))
        A.dougong_row(mb, (-W / 2, -Dp / 2 - 0.14), (W / 2, -Dp / 2 - 0.14), zt - 0.38, 10, size=0.24)
        zb = zs[1][0]
        mb.box((0, -Dp / 2 - 0.55, zb - 0.07), (W + 0.9, 1.2, 0.14), mat=A.WOOD)
        A.railing(mb, (-W / 2 - 0.4, -Dp / 2 - 1.1, zb), (-1.6, -Dp / 2 - 1.1, zb), h=0.8)
        A.railing(mb, (1.6, -Dp / 2 - 1.1, zb), (W / 2 + 0.4, -Dp / 2 - 1.1, zb), h=0.8)
        z2 = zs[1][1]
        A.dougong_row(mb, (-W / 2, -Dp / 2 - 0.12), (W / 2, -Dp / 2 - 0.12), z2 - 0.02, 10, size=0.28)
        A.dougong_row(mb, (W / 2, Dp / 2 + 0.12), (-W / 2, Dp / 2 + 0.12), z2 - 0.02, 10, size=0.28)
        mb.merge(A.roof_hip(W, Dp, 3.6, over=1.7, lift=0.7, res=0.14), T(0, 0, z2 + 0.3))
        Mt = T(TOWER_X, 0, GROUND) @ RZ(-math.pi / 2)
        mb.build('Tower', AM, coll, M=Mt)
        # 可开启花窗扇（铰链在外侧竖边）
        wz = zs[1][0] + 0.45 + 1.25; self.h['win_z'] = GROUND + wz
        leaves = []
        for s in (-1, 1):
            lf = MB(); A.lattice_rect(lf, 1.27, 2.5, T(-s * 0.635, 0, 0), pattern='fret', cell=0.2, bar=0.03, depth=0.045, frame=0.085, mat=A.WOOD)
            ob = lf.build(f'WinLeaf{"L" if s < 0 else "R"}', AM, coll, M=Mt @ T(s * 1.27, -Dp / 2, wz))
            leaves.append((ob, s))
        self.h['win_leaves'] = leaves; self.h['tower_M'] = Mt
        self.place('lantern', [Mt @ T(xx, -Dp / 2 - 1.3, zs[0][1] - 0.9) @ S(1.25) for xx in (-4.2, -1.7, 1.7, 4.2)], 'TowerLan', coll)
        self.add_point('TowerL0', (TOWER_X - Dp / 2 - 1.6, -3.0, GROUND + 4.2), 420, (1.0, 0.55, 0.25), 0.3)
        self.add_point('TowerL1', (TOWER_X - Dp / 2 - 1.6, 3.0, GROUND + 4.2), 420, (1.0, 0.55, 0.25), 0.3)
        self.add_point('TowerIn', (TOWER_X, 0, GROUND + wz + 0.6), 160, (1.0, 0.7, 0.45), 0.5)

    # ------------------------------------------------------------- 宋韵庭院
    def build_garden(self):
        coll = new_coll('Garden'); rng = self.rng; AM = self.AM
        x0, x1, y0, y1 = GARDEN; cx = (x0 + x1) / 2
        w = self.proto('wallN', A.wall(x1 - x0 + 0.4, 3.2, windows=6, seed=3), AM)
        instance(w, [T(cx, y1, GROUND - 0.05), T(cx, y0, GROUND - 0.05) @ RZ(math.pi)], 'GWall', coll)
        A.moon_gate_wall(8.0, 3.6, 1.3).build('MoonGate', AM, coll, M=T(x1, 3.0, GROUND - 0.05) @ RZ(math.pi / 2))
        A.wall(11.0, 3.2, windows=2, seed=5).build('GWallE1', AM, coll, M=T(x1, -8.5, GROUND - 0.05) @ RZ(math.pi / 2))
        A.wall(7.0, 3.2, windows=1, seed=6).build('GWallE2', AM, coll, M=T(x1, 10.5, GROUND - 0.05) @ RZ(math.pi / 2))
        for sy, Lw in ((-1, 8.6), (1, 8.6)):
            A.wall(Lw, 3.2, windows=0).build(f'GWallW{sy}', AM, coll, M=T(x0 - 0.2, sy * (TOWER_W / 2 + 0.6 + Lw / 2), GROUND - 0.05) @ RZ(math.pi / 2))
        # 铺地：轩前月台、环池小径、茶台
        pv = MB(); st = M.stone('JN_GardenPave', color='#6d706a', brick=(0.5, 0.25), wet=0.8, axis='xy', moss=0.5)
        pv.box((x0 + 2.4, 0, GROUND + 0.02), (5.0, 12.0, 0.1), mat=0)
        pv.box((TEA[0], TEA[1], TERRACE_Z - 0.11), (5.2, 4.2, 0.22), mat=0)
        pv.box((TEA[0] - 3.0, TEA[1] + 0.4, GROUND + 0.02), (1.2, 2.0, 0.1), mat=0)
        for a in np.linspace(0.25, TAU - 0.25, 34):
            rr = 1.32; px, py, ax, ay = POND
            pv.box((0, 0, 0), (1.5, 0.95, 0.07), M=T(px + ax * rr * math.cos(a), py + ay * rr * math.sin(a), GROUND + 0.03) @ RZ(a + math.pi / 2 + rng.uniform(-0.1, 0.1)), mat=0)
        pv.build('GardenPave', [st], coll)
        # 池岸叠石
        px, py, ax, ay = POND; ms = []; ids = []
        for a in np.arange(0, TAU, 0.17):
            e = 1.04 - (0.1 * math.sin(a * 3 + 1.0) + 0.06 * math.sin(a * 5 + 2.0))
            xx = px + ax * e * math.cos(a) + rng.normal(0, 0.15); yy = py + ay * e * math.sin(a) + rng.normal(0, 0.15)
            if math.hypot(xx - (TEA[0] - 2.6), yy - TEA[1]) < 1.6: continue
            s = rng.uniform(0.32, 0.7); ms.append(T(xx, yy, POND_Z - 0.15) @ RZ(rng.uniform(0, 6)) @ S(s, s, s * rng.uniform(0.7, 1.4))); ids.append(rng.integers(0, 5))
        ms += [T(128.5, 8.6, GROUND - 0.1) @ RZ(1.0) @ S(1.5, 1.2, 2.6), T(129.8, 7.4, GROUND - 0.1) @ RZ(2.0) @ S(0.9, 0.9, 1.5), T(127.2, 9.6, GROUND - 0.1) @ S(0.8),
               T(111.5, -10.6, GROUND - 0.1) @ S(1.1, 0.9, 1.3), T(118.0, 6.9, POND_Z - 0.2) @ S(0.9, 0.7, 1.2)]
        ids += [4, 3, 1, 3, 4]
        self.place('rock', ms, 'GRock', coll, idx=ids)
        # 竹林（北墙下 + 东北角）、松、垂柳
        ms = []
        for _ in range(int(64 * max(self.lod, 0.6))):
            xx = rng.uniform(x0 + 3.5, x1 - 1.2); yy = rng.uniform(9.3, 13.2)
            if math.hypot(xx - 128.5, yy - 8.6) < 1.8: continue
            ms.append(T(xx, yy, GROUND - 0.1) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.8, 1.15)))
        for _ in range(14):
            ms.append(T(rng.uniform(130.2, 133.0), rng.uniform(-3.0, 0.6), GROUND - 0.1) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.75, 1.0)))
        for _ in range(10):
            ms.append(T(rng.uniform(123.0, 132.5), rng.uniform(-13.2, -11.6), GROUND - 0.1) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.8, 1.05)))
        self.place('bamboo', ms, 'Bamboo', coll, idx=rng.integers(0, 5, len(ms)))
        mo = []
        for _ in range(40):
            mo.append(T(rng.uniform(x1 + 1.0, x1 + 7), rng.uniform(-15, 15), GROUND) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.9, 1.25)))
            mo.append(T(rng.uniform(x0 + 2, x1), rng.choice([-1, 1]) * rng.uniform(15.2, 18.5), GROUND) @ RZ(rng.uniform(0, 6)) @ S(rng.uniform(0.9, 1.25)))
        mo = [m for m in mo if self.hgt(m[0, 3], m[1, 3]) < 9]
        for m in mo: m[2, 3] = self.hgt(m[0, 3], m[1, 3]) - 0.1
        self.place('bamboo_lo', mo, 'BambooOut', coll)
        self.place('pine', [T(111.2, -9.6, GROUND - 0.1) @ RZ(1.0) @ S(0.8), T(130.8, -11.0, GROUND - 0.1) @ RZ(2.5) @ S(0.7)], 'GPine', coll)
        self.place('willow', [T(113.0, 8.6, GROUND - 0.1) @ RZ(3.0) @ S(0.75)], 'GWillow', coll)
        self.place('lotus', [T(px + 2.2, py + 2.2, POND_Z + 0.02) @ S(0.62), T(px - 3.4, py - 1.8, POND_Z + 0.02) @ RZ(2) @ S(0.5)], 'GLotus', coll)
        # 水榭（临水亭）
        self.place('pav6', [T(115.2, -6.6, GROUND - 0.25) @ RZ(0.52) @ S(0.92)], 'GPav', coll)
        self.h['drip_src'] = [(115.2 + 3.55 * math.cos(a), -6.6 + 3.55 * math.sin(a), GROUND + 3.35) for a in np.arange(0.2, TAU, 0.52)]
        dm_ = M.simple('JN_Drop', '#cfe0dc', rough=0.05, spec=1.0); dp = MB()
        dp.lathe([(0.0, -0.05), (0.011, -0.03), (0.012, 0.0), (0.006, 0.05), (0.0, 0.12)], n=6, mat=0)
        dpo = self.proto('drop', dp, [dm_])
        self.h['drops'] = instance(dpo, [T(x, y, z) for (x, y, z) in self.h['drip_src']], 'Drop', coll)
        # 茶席
        tb = MB(); tx, ty = TEA; zt = TERRACE_Z
        tb.box((0, 0, TABLE_H - 0.03), (1.5, 0.78, 0.06), mat=0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                tb.box((sx * 0.66, sy * 0.3, (TABLE_H - 0.06) / 2), (0.07, 0.07, TABLE_H - 0.06), mat=0)
            tb.box((sx * 0.66, 0, 0.1), (0.05, 0.6, 0.04), mat=0)
        tb.box((0, 0.3, TABLE_H - 0.1), (1.3, 0.03, 0.08), mat=0); tb.box((0, -0.3, TABLE_H - 0.1), (1.3, 0.03, 0.08), mat=0)
        lac = M.wood('JN_Lacquer', '#140b07', '#2e1a10', scale=6, rough=0.28, stretch=(0.5, 6, 6))
        tb.build('TeaTable', [lac], coll, M=T(tx, ty, zt))
        ts, cup_xy, cup_z = A.tea_set()
        Mts = T(tx - 0.12, ty, zt + TABLE_H) @ RZ(0.25)
        ts.build('TeaSet', [M.celadon(), M.tea_liquid(), M.wood('JN_Tray', '#1c100a', '#3a2216', scale=8)], coll, M=Mts)
        cw = xf(np.array([[cup_xy[0], cup_xy[1], cup_z]]), Mts)[0]; self.h['cup'] = cw
        # 茶席烛台（暖色主光）
        cd = MB(); cx_, cy_ = tx - 0.62, ty + 0.2; zc = zt + TABLE_H
        cd.lathe([(0.0, 0.0), (0.07, 0.0), (0.075, 0.012), (0.02, 0.03), (0.016, 0.15), (0.045, 0.165), (0.05, 0.18), (0.0, 0.18)], n=16, mat=0)
        cd.cyl((0, 0, 0.18), (0, 0, 0.26), 0.012, n=8, mat=1)
        cd.lathe([(0.0, 0.262), (0.007, 0.272), (0.009, 0.285), (0.005, 0.305), (0.0, 0.325)], n=8, mat=2)
        cd.build('TeaCandle', [M.bronze('JN_BronzeLamp'), M.simple('JN_Wax', '#e8dcc0', rough=0.5), M.glow('JN_Flame', '#ffc070', 60.0)], coll, M=T(cx_, cy_, zc))
        self.add_point('TeaKey', (cx_, cy_, zc + 0.33), 9.0, (1.0, 0.66, 0.34), 0.02)
        self.add_point('TeaFill', (tx + 1.6, ty + 1.9, zt + 2.3), 46, (1.0, 0.74, 0.5), 0.6)
        self.place('lantern', [T(115.2 + 2.6 * math.cos(a), -6.6 + 2.6 * math.sin(a), GROUND + 2.75) for a in (0.9, 2.99, 5.08)], 'GPavLan', coll)
        self.add_point('GPavL', (115.2, -6.6, GROUND + 2.5), 190, (1.0, 0.56, 0.26), 0.3)
        self.add_point('GMoonL', (x1 - 1.2, 3.0, GROUND + 2.6), 140, (1.0, 0.6, 0.3), 0.4)
        # 鼓凳
        sd = MB(); sd.lathe([(0.0, 0.0), (0.15, 0.0), (0.19, 0.08), (0.2, 0.2), (0.19, 0.32), (0.15, 0.4), (0.0, 0.4)], n=20, mat=0)
        so = self.proto('stool', sd, [M.celadon('JN_Celadon2', '#7fa893')])
        instance(so, [T(tx - 0.1, ty - 0.85, zt), T(tx + 0.5, ty + 0.9, zt)], 'Stool', coll)
        # 茶烟：三片交叉的半透明薄片（比体积便宜得多，且不触发逐帧重同步）
        wm_ = M.wisp('JN_Steam')
        for k in range(3):
            sm = MB(); sm.add([(-0.085, 0, 0), (0.085, 0, 0), (0.085, 0, 0.62), (-0.085, 0, 0.62)], [(0, 1, 2, 3)], smooth=False)
            so_ = sm.build(f'Steam{k}', [wm_], coll, M=T(cw[0], cw[1], cw[2] + 0.015) @ RZ(0.5 + k * math.pi / 3))
            set_vis(so_, shadow=False, diffuse=False, glossy=False)
        # 石灯
        sl = MB()
        sl.lathe([(0.22, 0), (0.2, 0.1), (0.09, 0.16), (0.08, 0.7), (0.2, 0.78), (0.2, 0.84)], n=6, mat=0, smooth=False)
        sl.lathe([(0.16, 0.84), (0.16, 1.1)], n=6, mat=1, smooth=False)
        sl.merge(A.roof_poly(6, 0.42, 0.0, 0.26, lift=0.08, nt=6, seg=4, thick=0.04), T(0, 0, 1.1), mat_map=[0] * 10)
        sl.build('StoneLamp', [self.BM[A.STONE], M.glow('JN_LampGlow', '#ffb060', 7.0)], coll, M=T(123.6, -8.6, GROUND))
        self.add_point('GLamp', (123.6, -8.6, GROUND + 0.97), 26, (1.0, 0.62, 0.3), 0.12)
        # 池面薄雾
        self.h['garden_mist'] = None

    # ------------------------------------------------------------- 月洞门装置
    def build_gate(self):
        coll = new_coll('Gate'); dm = self.dev_mats()
        g = empty('GateRoot', coll, M=T(0, 0, GATE_Z)); self.h['gate'] = g
        D.yoke().build('Yoke', dm, coll, parent=g)
        rings = []
        builders = [lambda: D.gate_frame(), lambda: D.lattice_ring(1, 'fret'), lambda: D.relief_ring(2, 'landscape', 3),
                    lambda: D.lattice_ring(3, 'ice', 5), lambda: D.relief_ring(4, 'waves', 7)]
        # 自外向内的万向嵌套：G4→G3→G2→G1→G0，各环绕与外环相连的枢轴转动。
        # 枢轴方位 G4:X  G3/G2/G1:Y  G0:X —— 外环开合时，月洞门以反向补偿保持水平（见 timeline.mech_at）
        parent = g; WAX = {4: 0.0, 3: math.pi / 2, 2: math.pi / 2, 1: math.pi / 2, 0: 0.0}; prev = 0.0
        for i in (4, 3, 2, 1, 0):
            ax = WAX[i] - prev; prev = WAX[i]
            e = empty(f'G{i}_pivot', coll, parent=parent, M=RZ(ax))
            ob = builders[i]().build(f'G{i}', dm, coll, parent=e, M=RZ(-WAX[i]))
            D.pivots(i, 0.0).build(f'G{i}_pins', dm, coll, parent=parent, M=RZ(ax))
            rings.append((i, e)); parent = e
        self.h['gate_rings'] = dict(rings)
        g0 = self.h['gate_rings'][0]
        doors = []
        for s in (1, -1):
            # G0 的枢轴系绕 Z 转了 0，门铰链沿局部 Y
            ob = D.door_leaf(s).build(f'Door{"R" if s > 0 else "L"}', dm, coll, parent=g0, M=T(s * D.GATE_R, 0, 0))
            doors.append((ob, s))
        self.h['doors'] = doors
        for s in (-1, 1):
            D.handle_arm(s, z_top=GATE_Z).build(f'Handle{s}', dm, coll)
        # 第一幕灯光
        def area(name, loc, target, energy, size, color):
            l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.size = size; l.color = color
            o = bpy.data.objects.new(name, l); self.sc.collection.objects.link(o); SC.look_at(o, loc, target); self.lights[name] = o
            return o
        area('GateKey', (-15, -9, GATE_Z + 5.5), (1, 1, GATE_Z), 9000, 6, (1.0, 0.66, 0.36))
        ki = area('GateKeyIn', (-7.5, -11.5, GATE_Z + 9.0), (0.3, 0.2, GATE_Z), 5200, 2.2, (1.0, 0.74, 0.46))
        ki.data.spread = math.radians(70); self.h['key_in_base'] = ki.data.energy
        area('GateRim', (13, 12, GATE_Z + 4), (0, 0, GATE_Z), 1500, 9, (0.5, 0.72, 0.9))
        area('GateUnder', (0, 0, GATE_Z - 16), (0, 0, GATE_Z), 1500, 12, (0.72, 0.86, 0.84))

    # ------------------------------------------------------------- 环形世界
    def build_rings(self):
        coll = new_coll('Rings'); rng = self.rng; dm = self.dev_mats()
        parent = None; piv = []
        for k in (2, 1, 0):
            R, Wd, theme = RING_R[k], RING_W[k], RING_THEME[k]
            e = empty(f'Ring{k}_pivot', coll, parent=parent, M=RZ(RING_AXIS[k]) if parent is None else RZ(RING_AXIS[k] - RING_AXIS[k + 1]))
            root = empty(f'Ring{k}', coll, parent=e)
            P, h, water, TH, Aa, f1, fr = D.ring_terrain(R, Wd, 100 + k, theme)
            hx = np.gradient(h, axis=0) / 0.8; hy = np.gradient(h, axis=1) / 0.8; slope = np.hypot(hx, hy)
            if theme == 'tea':
                col = qinglu(h, slope, f1, base=2.0, hmax=22.0); col = col * 0.5 + L('#2f5a2c') * 0.5
            elif theme == 'forest':
                col = qinglu(h, slope, f1, base=2.0, hmax=28.0)
            else:
                col = qinglu(h, slope, f1, base=0.5, hmax=18.0)
                col = np.where((h < 3.2)[..., None], ramp(f1, [(-1, '#59693d'), (1, '#8a8a4c')]), col)
            col = np.where(water[..., None], L('#16312f'), col)
            mb = MB(); mb.grid(P, mat=0, wrap_u=True, flip=True)
            ob = mb.build(f'Ring{k}_terrain', [M.terrain(f'JN_RingTerrain', dev=0.0), self.tea_mat(True, R, f'JN_TeaRing{k}'), M.water('JN_RingWater', rough=0.06, ripple=0.4, rain=0.0, static=True)], coll, parent=root)
            set_colors(ob, col)
            fm = np.zeros((P.shape[0], P.shape[1] - 1), np.int32)
            if theme == 'tea': fm[(fbm2(TH[:, :-1] * R / 30, Aa[:, :-1] / 30, 55 + k, octaves=3, px=int(TAU * R / 30)) > -0.12) & (h[:, :-1] > 3.0)] = 1
            fm[water[:, :-1]] = 2
            set_face_mats(ob, fm)
            D.ring_shell(R, Wd).build(f'Ring{k}_shell', dm, coll, parent=root)
            if parent is not None:
                D.ring_pivot(R, RING_R[k + 1], 0.0).build(f'Ring{k}_pins', dm, coll, parent=e)
            else:
                D.ring_pivot(R, R + 14, 0.0).build(f'Ring{k}_pins', dm, coll, parent=e)
            # 植被与屋舍（局部：上 = 指向环心）
            n = int((2400 if theme != 'wetland' else 1300) * self.lod)
            ii = rng.integers(0, P.shape[0], n * 3); jj = rng.integers(3, P.shape[1] - 3, n * 3)
            ms = {'bl_lo': [], 'au_lo': [], 'pine': [], 'bamboo_lo': [], 'hall': []}
            cnt = 0
            for i, j in zip(ii, jj):
                if cnt >= n: break
                if water[i, j] or slope[i, j] > 1.3: continue
                is_tea = theme == 'tea' and fm[i, min(j, fm.shape[1] - 1)] == 1
                th = TH[i, j]
                up = np.array([-math.cos(th), -math.sin(th), 0.0]); tg = np.array([-math.sin(th), math.cos(th), 0.0]); ax = np.array([0.0, 0.0, -1.0])
                Mx = np.eye(4); a = rng.uniform(0, TAU)
                Mx[:3, 0] = tg * math.cos(a) + ax * math.sin(a); Mx[:3, 1] = -tg * math.sin(a) + ax * math.cos(a); Mx[:3, 2] = up; Mx[:3, 3] = P[i, j] - up * 0.2
                s = rng.uniform(0.9, 1.5)
                if is_tea:
                    if rng.random() < 0.06: ms['bamboo_lo'].append(Mx @ S(s))
                    elif rng.random() < 0.012: ms['hall'].append(Mx @ S(1.3))
                    else: continue
                elif theme == 'wetland':
                    r_ = rng.random()
                    if h[i, j] < 3.0 and r_ < 0.07: ms['hall'].append(Mx @ S(1.3))
                    elif r_ < 0.5: ms['au_lo' if rng.random() < 0.35 else 'bl_lo'].append(Mx @ S(s))
                    else: continue
                else:
                    r_ = rng.random()
                    ms['pine' if r_ < 0.3 else ('au_lo' if r_ < 0.45 else 'bl_lo')].append(Mx @ S(s * 1.15))
                cnt += 1
            for key, lst in ms.items():
                if key == 'hall': self.place('hall', lst, f'R{k}_house', coll, parent=root, idx=[2, 5, 7, 2, 5, 7] * (len(lst) // 6 + 1))
                else: self.place(key, lst, f'R{k}_{key}', coll, parent=root, idx=rng.integers(0, 9, len(lst)))
            piv.append((k, e)); parent = e
        self.h['rings'] = dict(piv)

    # ------------------------------------------------------------- 云雾 / 瀑布
    def sheet(self, name, coll, x, y, z, sx, sy, rot, mat):
        mb = MB(); mb.add([(-sx, -sy, 0), (sx, -sy, 0), (sx, sy, 0), (-sx, sy, 0)], [(0, 1, 2, 3)], smooth=False)
        o = mb.build(name, [mat], coll, M=T(x, y, z) @ RZ(rot)); set_vis(o, shadow=False)
        return o

    def build_atmos(self):
        coll = new_coll('Atmos'); rng = self.rng
        m1 = M.mist('JN_MistWaist', density=0.75, speed=0.015, far=(170.0, 300.0))
        i = 0
        for a in np.arange(0, TAU, 0.26):
            if abs(math.atan2(math.sin(a), math.cos(a))) < 0.5: continue
            rr = rng.uniform(70, 108)
            for k in range(2):
                self.sheet(f'MistW{i}', coll, rr * math.cos(a), rr * math.sin(a), rng.uniform(6, 20) + k * 1.2, rng.uniform(24, 40), rng.uniform(12, 18), a + math.pi / 2 + rng.uniform(-0.3, 0.3), m1); i += 1
        for j, (x, y, z, sx, sy, r) in enumerate(((118, 26, 12, 26, 13, 0.3), (140, -6, 17, 22, 13, 1.4), (126, -30, 10, 24, 12, -0.4), (146, 30, 22, 20, 11, 0.9), (112, -22, 6.5, 16, 9, 0.1), (136, 14, 8, 15, 9, 0.6))):
            self.sheet(f'MistT{j}', coll, x, y, z, sx, sy, r, m1)
        # 终幕云海：托盘之下铺开的云层 + 环间流云
        m2 = M.mist('JN_CloudSea', density=0.62, speed=0.02, blobs=3.4, soft=0.22, ragged=0.75)
        for j in range(64):
            a = rng.uniform(0, TAU); rr = 40 + 520 * rng.random() ** 0.8
            self.sheet(f'CloudLo{j}', coll, rr * math.cos(a), rr * math.sin(a), rng.uniform(-95, -22) - rr * 0.05, rng.uniform(70, 150), rng.uniform(45, 90), rng.uniform(0, 3.1), m2)
        m3 = M.mist('JN_CloudHi', density=0.45, speed=0.03, blobs=4.0, soft=0.2, ragged=0.9)
        for j in range(18):
            a = rng.uniform(0, TAU); rr = rng.uniform(170, 330)
            self.sheet(f'CloudHi{j}', coll, rr * math.cos(a), rr * math.sin(a), rng.uniform(10, 95), rng.uniform(34, 70), rng.uniform(16, 30), rng.uniform(0, 3.1), m3)
        # 门后烟雨：月洞门正下方的几层薄云，开门时先见流云，穿门而下如破云入境
        m4 = M.mist('JN_GateVeil', density=0.42, speed=0.05, blobs=3.2, soft=0.26, ragged=0.85, emit=0.1)
        for j, (x, y, z, sx, sy, r) in enumerate(((3, -5, 66.5, 26, 19, 0.4), (-5, -9, 61.5, 30, 20, 1.9))):
            self.sheet(f'GateVeil{j}', coll, x, y, z, sx, sy, r, m4)
        # 托盘边缘瀑布
        fm = M.waterfall('JN_Fall', dev=0.0)
        for i, (az, wd, ln) in enumerate(((205, 7, 85), (255, 5, 70), (140, 6, 80), (98, 4.5, 60), (318, 5.5, 75), (30, 4, 55))):
            s = np.linspace(0, 1, 24)
            yy = 0.4 + 5.0 * s ** 0.8; zz = 2.2 - ln * s ** 1.7 + 0.5 * np.sin(s * 3.14)
            wv = wd * (1 + 0.6 * s)
            A_ = np.c_[-wv / 2, yy, zz]; B_ = np.c_[wv / 2, yy, zz]
            m2 = MB(); m2.quadstrip(A_, B_, mat=0)
            a = math.radians(az)
            o = m2.build(f'Fall{i}', [fm], coll, M=T(151.5 * math.cos(a), 151.5 * math.sin(a), 0) @ RZ(a - math.pi / 2)); set_vis(o, shadow=False)


def build(sc, lod=1.0, parts=('disc', 'trees', 'lake', 'city', 'tower', 'garden', 'gate', 'rings', 'atmos')):
    w = World(sc, lod); w.h['boats'] = []
    w.make_protos()
    if 'disc' in parts: w.build_disc()
    if 'trees' in parts: w.scatter_trees()
    if 'lake' in parts: w.build_lake()
    if 'city' in parts: w.build_city()
    if 'tower' in parts: w.build_tower()
    if 'garden' in parts: w.build_garden()
    if 'gate' in parts: w.build_gate()
    if 'rings' in parts: w.build_rings()
    if 'atmos' in parts: w.build_atmos()
    w.sun = SC.add_sun(sc, energy=3.2, elev=math.degrees(AT.SUN_EL), azim=math.degrees(AT.SUN_AZ), angle=9, color=(1.0, 0.72, 0.42))
    return w
