"""江南十二境 · 动画时间轴：音乐事件表、摄影机样条、机关联动、光雾调度。

所有动画先在 Python 中按时间函数求值，再逐帧烘焙为关键帧（保证运动模糊与可编辑性）。
"""
import bpy
import math
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from . import world as W, device as D, atmos as AT
from .core import smooth, srgb, TAU
from .scene import FPS, N_FRAMES

# ----------------------------------------------------------------- 音乐事件（秒）——来自 analysis/music_events.json
HIT0 = 0.34      # 引子第一声
HIT1 = 1.63      # 引子第二声
DROP = 2.97      # 全乐队进入：月洞门开，穿门入江南（第一卡点）
BAR3 = 5.61      # 掠过三潭石塔
BAR4 = 8.26      # 段落转换：穿石拱桥入临安
BAR5 = 10.90     # 廊桥檐下
BAR6 = 13.55     # 段落转换：越花窗见庭院
BAR7 = 16.20     # 池畔转向茶席
CLIMAX = 18.85   # 高潮段：破雾而出，万境展开（第二卡点）
SETTLE = 24.10   # 收束段：环形世界归位，镜头减速
LAST = 26.78     # 最后一击：最终构图 / 题字
END = 27.13


def lin(t, keys):
    """分段线性/平滑插值：keys=[(t, v, 'smooth'|'lin')...]"""
    ts = [k[0] for k in keys]
    if t <= ts[0]: return np.asarray(keys[0][1], float)
    if t >= ts[-1]: return np.asarray(keys[-1][1], float)
    i = int(np.searchsorted(ts, t, side='right')) - 1
    a, b = keys[i], keys[i + 1]
    f = (t - a[0]) / (b[0] - a[0])
    if len(b) < 3 or b[2] == 'smooth': f = f * f * (3 - 2 * f)
    return np.asarray(a[1], float) * (1 - f) + np.asarray(b[1], float) * f


def spring(t, t0, w=6.0, zeta=0.62):
    """欠阻尼阶跃响应（0→1，带轻微过冲与回稳）——木质机关的重量感。"""
    x = np.maximum(np.asarray(t, float) - t0, 0.0)
    wd = w * math.sqrt(1 - zeta * zeta)
    return 1 - np.exp(-zeta * w * x) * (np.cos(wd * x) + zeta * w / wd * np.sin(wd * x))


def hermite(keys, ts):
    """非均匀 Catmull-Rom（Hermite）样条。keys=[(t, vec)...]"""
    kt = np.array([k[0] for k in keys], float); kp = np.array([k[1] for k in keys], float)
    n = len(kt); m = np.zeros_like(kp)
    for i in range(n):
        a = max(i - 1, 0); b = min(i + 1, n - 1)
        m[i] = (kp[b] - kp[a]) / (kt[b] - kt[a])
    ts = np.clip(np.asarray(ts, float), kt[0], kt[-1])
    idx = np.clip(np.searchsorted(kt, ts, side='right') - 1, 0, n - 2)
    h = (kt[idx + 1] - kt[idx]); u = ((ts - kt[idx]) / h)[:, None]; h = h[:, None]
    p0, p1, m0, m1 = kp[idx], kp[idx + 1], m[idx], m[idx + 1]
    return (2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * h * m0 + (-2 * u ** 3 + 3 * u ** 2) * p1 + (u ** 3 - u ** 2) * h * m1


def gauss_smooth(X, sigma_frames):
    if sigma_frames <= 0: return X
    r = int(sigma_frames * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_frames) ** 2); k /= k.sum()
    Xp = np.vstack([np.repeat(X[:1], r, 0), X, np.repeat(X[-1:], r, 0)])
    return np.stack([np.convolve(Xp[:, c], k, mode='valid') for c in range(X.shape[1])], 1)


def cyl(r, az_deg, z):
    a = math.radians(az_deg); return (r * math.cos(a), r * math.sin(a), z)


# ----------------------------------------------------------------- 摄影机路径
def camera_keys(h):
    GZ = W.GATE_Z; WZ = h['win_z']; cup = np.asarray(h['cup'], float)
    P = [  # (t, 位置)
        # 第一幕 江南未启：贴着木雕环面的微距环绕，最后对准月洞门
        (0.00, (-11.2, -8.2, GZ + 3.3)),
        (0.90, (-9.6, -9.9, GZ + 4.0)),
        (1.70, (-6.0, -10.6, GZ + 5.6)),
        (2.30, (-2.6, -7.6, GZ + 7.6)),
        (2.68, (-0.5, -3.4, GZ + 6.4)),
        (DROP, (0.25, -0.95, GZ)),            # 穿越门洞平面（第一卡点）
        # 第二幕 烟雨西湖：俯冲南望雷峰夕照 → 左转贴水 → 自三潭印月之间掠过 → 穿石拱桥
        (3.28, (0.8, -4.0, 58.0)),
        (3.62, (2.0, -9.5, 42.5)),
        (3.98, (4.2, -16.5, 28.5)),
        (4.34, (7.6, -23.5, 17.5)),
        (4.68, (12.2, -28.2, 9.8)),
        (4.98, (17.2, -28.6, 5.6)),
        (5.28, (22.0, -24.6, 3.2)),
        (BAR3, (26.0, -18.6, 2.0)),
        (6.00, (29.6, -13.2, 1.6)),
        (6.42, (33.6, -8.6, 1.45)),
        (6.90, (38.6, -4.6, 1.35)),
        (7.36, (43.6, -1.8, 1.3)),
        (7.82, (48.0, -0.4, 1.3)),
        (BAR4, (W.BRIDGE_X, 0.0, 1.3)),       # 穿石拱桥
        # 第三幕 梦回临安：水巷 → 小桥 → 廊桥檐下 → 沿楼阁上升 → 越花窗
        (8.70, (59.8, -0.95, 1.5)),
        (9.08, (W.SMALL_BRIDGE_X, -0.5, 1.55)),
        (9.62, (71.5, 0.55, 2.05)),
        (10.02, (75.6, 1.0, 3.5)),
        (10.36, (78.4, 1.1, 4.9)),
        (10.58, (W.COVER_X, 1.1, 5.0)),       # 廊桥檐下穿廊
        (10.80, (81.7, 1.0, 5.05)),
        (11.20, (85.6, 0.3, 5.7)),
        (11.70, (90.0, -1.4, 6.9)),
        (12.30, (93.6, -1.5, WZ - 0.2)),
        (12.85, (96.2, -0.6, WZ - 0.05)),
        (13.24, (98.9, 0.0, WZ)),             # 越花窗
        (BAR6, (103.4, 0.05, WZ - 0.05)),
        # 第四幕 竹林听雨：出后轩 → 掠池面荷叶 → 越池岸叠石 → 茶席
        (13.84, (107.0, 0.3, 7.85)),
        (14.20, (110.6, 0.6, 5.6)),
        (14.60, (114.0, 0.8, 3.1)),
        (15.10, (118.2, 1.4, 1.72)),
        (15.65, (122.4, 0.9, 1.68)),
        (BAR7, (125.6, -1.2, 1.72)),
        (16.65, (126.9, -4.0, 2.25)),
        (17.15, (127.55, -6.4, 2.12)),
        (17.62, tuple(cup + (0.30, 0.40, 0.17))),
        (17.95, tuple(cup + (0.22, 0.30, 0.22))),
        (18.30, tuple(cup + (0.12, 0.10, 2.2))),
        (18.58, (127.3, -7.2, 11.0)),
        # 第五幕 万境归一：破雾而出，螺旋后拉
        (CLIMAX, (127.8, -6.4, 27.5)),
        (19.60, cyl(160, 12, 58)),
        (20.50, cyl(236, 34, 104)),
        (21.50, cyl(330, 66, 160)),
        (22.50, cyl(428, 100, 210)),
        (23.50, cyl(508, 130, 250)),
        (SETTLE, cyl(544, 145, 268)),
        (25.50, cyl(580, 158, 284)),
        (END, cyl(594, 164, 290)),
    ]
    Q = [  # (t, 注视点)
        (0.00, (-6.2, -3.6, GZ + 0.2)),
        (0.90, (-4.6, -3.2, GZ + 0.2)),
        (1.70, (-2.2, -2.0, GZ + 0.1)),
        (2.30, (-0.6, -0.9, GZ)),
        (2.68, (0.0, -0.2, GZ - 3.0)),
        (DROP, (0.6, -3.5, 40.0)),
        (3.22, (3.0, -40.0, 10.0)),
        (3.62, (5.0, -56.0, 12.0)),
        (3.98, (6.0, -60.0, 15.0)),
        (4.34, (10.0, -58.0, 13.0)),
        (4.68, (22.0, -40.0, 6.0)),
        (4.98, (30.0, -24.0, 2.5)),
        (5.28, (30.5, -17.0, 2.0)),
        (BAR3, (33.0, -11.5, 1.8)),
        (6.00, (38.0, -6.5, 1.7)),
        (6.42, (44.0, -2.8, 1.7)),
        (6.90, (52.0, -0.5, 1.9)),
        (7.36, (58.0, 0.0, 2.1)),
        (7.82, (64.0, 0.0, 2.0)),
        (BAR4, (72.0, -0.2, 2.0)),
        (8.70, (80.0, 0.3, 2.6)),
        (9.08, (84.0, 1.0, 3.6)),
        (9.62, (90.0, 1.0, 5.0)),
        (10.02, (94.0, 0.9, 6.0)),
        (10.36, (97.0, 0.6, 6.9)),
        (10.58, (99.0, 0.3, 7.4)),
        (10.80, (100.0, 0.1, WZ - 0.4)),
        (11.20, (102.0, 0.0, WZ - 0.1)),
        (11.70, (103.0, 0.0, WZ)),
        (12.30, (103.0, 0.0, WZ)),
        (12.85, (106.0, 0.0, WZ)),
        (13.24, (115.0, 0.3, WZ - 2.6)),
        (BAR6, (121.0, 0.9, 1.2)),
        (13.84, (122.0, 1.0, 0.9)),
        (14.20, (123.0, 1.0, 0.8)),
        (14.60, (124.5, 0.6, 0.8)),
        (15.10, (127.0, -1.0, 1.3)),
        (15.65, (128.0, -4.0, 1.6)),
        (BAR7, (127.8, -6.6, 1.7)),
        (16.65, (127.4, -7.4, 1.7)),
        (17.15, tuple(cup + (0, 0, 0.02))),
        (17.62, tuple(cup + (0, 0, 0.03))),
        (17.95, tuple(cup + (0, 0, 0.10))),
        (18.30, tuple(cup + (0.6, 0.9, 6.0))),
        (18.58, (118.0, 6.0, 20.0)),
        (CLIMAX, (96.0, 8.0, 14.0)),
        (19.60, (70.0, 8.0, 6.0)),
        (20.50, (30.0, 6.0, 2.0)),
        (21.50, (6.0, 2.0, 0.0)),
        (22.50, (0.0, 0.0, -4.0)),
        (SETTLE, (0.0, 0.0, -8.0)),
        (END, (0.0, 0.0, -10.0)),
    ]
    U = [(0.0, (0, 0, 1)), (1.7, (0, 0, 1)), (2.3, (0.15, 0.8, 0.6)), (2.68, (0.15, 1, 0.15)), (3.3, (0.1, -0.5, 0.85), 'smooth'), (3.8, (0, 0, 1)), (END, (0, 0, 1))]
    LENS = [(0.0, 58), (2.3, 46), (DROP, 22), (4.4, 24), (5.0, 28), (5.7, 30), (6.6, 30), (7.4, 28), (BAR4, 24), (10.4, 26), (12.2, 38), (13.0, 30), (BAR6, 24),
            (15.0, 27), (16.6, 32), (17.3, 55), (18.0, 60), (18.5, 26), (CLIMAX, 22), (21.5, 26), (SETTLE, 30), (END, 32)]
    FSTOP = [(0.0, 0.42), (2.3, 0.6), (DROP, 2.5), (4.3, 2.5), (5.0, 1.4), (5.8, 1.4), (6.6, 1.2), (7.6, 1.6), (BAR4, 2.0), (10.9, 1.6), (12.0, 0.8), (13.0, 1.2), (BAR6, 1.6),
             (14.6, 1.0), (16.6, 0.9), (17.3, 2.0), (18.0, 2.4), (18.5, 4.0), (CLIMAX, 8.0), (END, 8.0)]
    # 对焦点：默认跟随注视点；掠过三潭时先落在近处石塔，再移焦到石拱桥
    A3 = (W.PAG[0][0], W.PAG[0][1], 1.9)
    F = [k for k in Q if not (4.9 < k[0] < 6.3)] + [(4.98, A3), (5.28, A3), (5.61, A3), (5.82, A3), (6.2, (48.0, -1.0, 2.0))]
    F.sort(key=lambda k: k[0])
    return P, Q, U, LENS, FSTOP, F


def bake_camera(sc, cam, h, over=4, sigma=0.10):
    P, Q, U, LENS, FSTOP, F = camera_keys(h)
    n = N_FRAMES * over
    ts = np.arange(n) / (FPS * over)
    Ps = gauss_smooth(hermite(P, ts), sigma * FPS * over)
    Qs = gauss_smooth(hermite(Q, ts), sigma * 1.6 * FPS * over)
    # 关键穿越点不被平滑削角：在其附近混回原样条
    raw = hermite(P, ts)
    for tk, wd in ((DROP, 0.10), (BAR4, 0.10), (9.08, 0.08), (10.36, 0.07), (10.58, 0.07), (10.80, 0.07), (13.24, 0.10), (13.84, 0.08)):
        wgt = np.exp(-0.5 * ((ts - tk) / wd) ** 2)[:, None]
        Ps = Ps * (1 - wgt) + raw * wgt
    Fs = gauss_smooth(hermite(F, ts), sigma * FPS * over)[::over]
    Ps = Ps[::over]; Qs = Qs[::over]; tf = ts[::over]
    # 自动侧倾：按横向加速度轻微压坡
    v = np.gradient(Ps, 1 / FPS, axis=0); a = np.gradient(v, 1 / FPS, axis=0)
    cam.rotation_mode = 'QUATERNION'
    prev = None; out = []
    for f in range(N_FRAMES):
        t = tf[f]; p = Ps[f]; q = Qs[f]
        fw = q - p; dist = np.linalg.norm(fw); fw = fw / dist
        up = lin(t, U); up = up / np.linalg.norm(up)
        r = np.cross(fw, up); r /= np.linalg.norm(r); u = np.cross(r, fw)
        sp = np.linalg.norm(v[f]) + 1e-6
        alat = float(np.dot(a[f], r))
        bank = float(np.clip(-math.atan2(alat, 9.8) * 0.16, -0.13, 0.13)) * float(smooth(3.6, 4.4, t) * smooth(18.4, 17.6, t))
        cb, sb = math.cos(bank), math.sin(bank)
        r2 = r * cb + u * sb; u2 = -r * sb + u * cb
        Mx = Matrix(((r2[0], u2[0], -fw[0]), (r2[1], u2[1], -fw[1]), (r2[2], u2[2], -fw[2])))
        qt = Mx.to_quaternion()
        if prev is not None and qt.dot(prev) < 0: qt.negate()
        prev = qt.copy()
        cam.location = p.tolist(); cam.rotation_quaternion = qt
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_quaternion', frame=f)
        cam.data.lens = float(lin(t, LENS)); cam.data.keyframe_insert('lens', frame=f)
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = float(max(np.linalg.norm(Fs[f] - p), 0.2)); cam.data.dof.keyframe_insert('focus_distance', frame=f)
        cam.data.dof.aperture_fstop = float(lin(t, FSTOP)); cam.data.dof.keyframe_insert('aperture_fstop', frame=f)
        out.append((t, p.copy(), q.copy(), sp))
    _linearize(cam); _linearize(cam.data)
    return out


def _fcurves(idb):
    ad = idb.animation_data
    if not ad or not ad.action: return []
    act = ad.action
    if hasattr(act, 'fcurves') and len(getattr(act, 'fcurves', [])):
        return list(act.fcurves)
    out = []
    for layer in getattr(act, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out += list(bag.fcurves)
    return out


def _linearize(idb, interp='LINEAR'):
    for fc in _fcurves(idb):
        for kp in fc.keyframe_points: kp.interpolation = interp


def key_value(node, v, f):
    node.outputs[0].default_value = v
    node.outputs[0].keyframe_insert('default_value', frame=f)


# ----------------------------------------------------------------- 光雾调度
C = lambda hx: np.array(srgb(hx))


def atmos_at(t):
    """仅含按时间调度的灯光/天顶色/曝光；雾与地平线天色由摄影机位置决定（atmos.params）。"""
    d = {}
    d['sky_z'] = lin(t, [(0, C('#000000')), (2.9, C('#000000')), (3.1, C('#1c2b31')), (17.9, C('#1c2b31')), (18.4, C('#56706e')), (19.3, C('#1c2b31')), (21.5, C('#070b0d')), (END, C('#04070a'))])
    d['light_strength'] = float(lin(t, [(0, 0.025), (2.9, 0.025), (3.5, 0.5), (8.0, 0.5), (9.2, 0.34), (13.2, 0.34), (14.2, 0.62), (18.5, 0.62), (20.0, 0.5), (END, 0.42)]))
    d['light_color'] = lin(t, [(0, C('#7fa0b0')), (END, C('#7fa0b0'))])
    d['sun_energy'] = float(lin(t, [(0, 0.0), (2.9, 0.0), (3.7, 3.4), (8.0, 3.4), (9.2, 2.4), (13.2, 2.4), (14.2, 2.8), (18.5, 2.8), (20.0, 4.4), (END, 4.6)]))
    d['gate_key_out'] = float(lin(t, [(0, 0.0), (0.2, 0.0), (HIT0 + 0.1, 1.0), (2.9, 1.0), (3.15, 0.0)]))
    d['gate_key_in'] = float(lin(t, [(0, 0.0), (HIT1 - 0.15, 0.0), (HIT1 + 0.12, 1.0), (2.9, 1.0), (3.15, 0.0)]))
    d['gate_under'] = float(lin(t, [(0, 0.05), (HIT1, 0.12), (2.3, 0.4), (DROP, 0.8), (3.2, 0.0)]))
    d['gate_rim'] = float(lin(t, [(0, 0.5), (HIT0, 1.0), (2.9, 1.0), (3.15, 0.0)]))
    # 曝光（档）：暮色湖面与庭院提亮，保证细节可读
    d['exposure'] = float(lin(t, [(0, 0.0), (2.9, 0.0), (3.6, 0.55), (8.0, 0.55), (9.2, 0.15), (13.0, 0.15), (14.2, 0.9), (17.2, 0.9), (17.8, 0.6), (18.6, 0.2), (20.5, 0.4), (23.0, 0.5), (END, 0.6)]))
    return d


# ----------------------------------------------------------------- 机关联动
# 月洞门万向环：G4 绕 X 倾 α；G3、G2 绕 Y 分别摆到 β、δ；G1、G0 反向补偿 —— 门洞始终水平，环在它四周开合
G_ALPHA = math.radians(17); G_BETA = math.radians(-58); G_DELTA = math.radians(-30)
G_T0 = {'a': 2.44, 'b': 2.26, 'd': 2.36}
RING_TILT = {2: math.radians(13), 1: math.radians(52), 0: math.radians(-33)}   # 外→内，相对父环
RING_T0 = {0: CLIMAX - 0.30, 1: CLIMAX - 0.05, 2: CLIMAX + 0.25}
RING_W = {0: 1.55, 1: 1.3, 2: 1.15}


def mech_at(t):
    m = {}
    m['door'] = float(smooth(2.2, 2.84, t)) * math.radians(104) + 0.03 * math.sin(max(t - 2.84, 0) * 7) * math.exp(-max(t - 2.84, 0) * 3)
    # 引子两声重音时，机关先"醒"一下（极小幅度的预动），随后在第一卡点前展开
    pre = 0.035 * (float(spring(t, HIT0, 9.0, 0.45)) + float(spring(t, HIT1, 9.0, 0.45)))
    sa = float(spring(t, G_T0['a'], 5.2, 0.6)) + pre * 0.5; sb = float(spring(t, G_T0['b'], 6.4, 0.58)) + pre; sd = float(spring(t, G_T0['d'], 5.8, 0.6)) + pre
    m['g4'] = G_ALPHA * sa
    m['g3'] = G_BETA * sb
    m['g2'] = -G_BETA * sb + G_DELTA * sd
    m['g1'] = -G_DELTA * sd
    m['g0'] = -G_ALPHA * sa
    for k in (0, 1, 2):
        drift = math.radians(0.5) * max(t - SETTLE, 0) * (1 if k != 1 else -1)
        m[f'r{k}'] = RING_TILT[k] * float(spring(t, RING_T0[k], RING_W[k], 0.66)) + drift
    m['win'] = float(smooth(12.3, 13.05, t)) * math.radians(97)
    return m


def uses_time(ob):
    for sl in getattr(ob, 'material_slots', []):
        m = sl.material
        if m and m.node_tree and any(n.bl_idname == 'ShaderNodeGroup' and n.node_tree and n.node_tree.name == 'JN_Time' for n in m.node_tree.nodes):
            return True
    return False


def bake_all(sc, world, cam):
    h = world.h
    path = bake_camera(sc, cam, h)
    wn = sc.world.node_tree.nodes
    L = world.lights
    base = {k: L[k].data.energy for k in ('GateKey', 'GateRim', 'GateUnder') if k in L}
    nd = wn['sun_dir']; nd.inputs[0].default_value, nd.inputs[1].default_value, nd.inputs[2].default_value = AT.SUN_DIR
    wn['fog_sun_color'].outputs[0].default_value = srgb(AT.C_SUN); wn['halo_strength'].outputs[0].default_value = 0.0
    for o in [d[0] for d in h.get('doors', [])] + list(h.get('gate_rings', {}).values()) + list(h.get('rings', {}).values()) + [l[0] for l in h.get('win_leaves', [])]:
        o.rotation_mode = 'XYZ'
    win_rz0 = {ob.name: ob.rotation_euler[2] for (ob, s) in h.get('win_leaves', [])}
    for f in range(N_FRAMES):
        t = f / FPS
        a = atmos_at(t); fp = AT.params(path[f][1]); vis = 1.0 - fp['void']
        # World：地平线天色 = 雾色（与材质内的雾无缝衔接）；门外为墨色虚空
        key_value(wn['sky_h'], (*(fp['fog_color'] * vis), 1.0), f); key_value(wn['sky_z'], (*(a['sky_z'][:3] * vis), 1.0), f)
        key_value(wn['fog_sun_amount'], fp['fog_sun_amount'] * vis, f)
        key_value(wn['light_color'], tuple(a['light_color']), f); key_value(wn['light_strength'], a['light_strength'], f)
        sc.view_settings.exposure = a['exposure']; sc.view_settings.keyframe_insert('exposure', frame=f)
        world.sun.data.energy = a['sun_energy']; world.sun.data.keyframe_insert('energy', frame=f)
        if 'GateKey' in L:
            L['GateKey'].data.energy = base['GateKey'] * a['gate_key_out']; L['GateKey'].data.keyframe_insert('energy', frame=f)
            L['GateKeyIn'].data.energy = world.h['key_in_base'] * a['gate_key_in']; L['GateKeyIn'].data.keyframe_insert('energy', frame=f)
            L['GateRim'].data.energy = base['GateRim'] * a['gate_rim']; L['GateRim'].data.keyframe_insert('energy', frame=f)
            L['GateUnder'].data.energy = base['GateUnder'] * a['gate_under']; L['GateUnder'].data.keyframe_insert('energy', frame=f)
        m = mech_at(t)
        for (ob, s) in h.get('doors', []):
            ob.rotation_euler = (0, -s * m['door'], 0); ob.keyframe_insert('rotation_euler', frame=f)
        for k, e in h.get('gate_rings', {}).items():
            e.rotation_euler = (m[f'g{k}'], 0, e.rotation_euler[2]); e.keyframe_insert('rotation_euler', frame=f)
        for k, e in h.get('rings', {}).items():
            e.rotation_euler = (m[f'r{k}'], 0, e.rotation_euler[2]); e.keyframe_insert('rotation_euler', frame=f)
        for (ob, s) in h.get('win_leaves', []):
            ob.rotation_euler = (0, 0, win_rz0[ob.name] + s * m['win']); ob.keyframe_insert('rotation_euler', frame=f)
    # 着色器时间：物体 color.alpha = t / TIME_SCALE（水面涟漪、雨圈、雾片漂移、瀑布、茶烟）
    nt = 0
    for ob in sc.objects:
        if ob.type == 'MESH' and uses_time(ob):
            for f in (0, N_FRAMES - 1):
                ob.color = (1.0, 1.0, 1.0, (f / FPS) / AT.TIME_SCALE); ob.keyframe_insert('color', index=3, frame=f)
            _linearize(ob); nt += 1
    # 匀速漂移：舟、行人
    for (ob, vel) in h.get('boats', []) + h.get('walkers', []):
        p0 = np.array(ob.location)
        for f in (0, N_FRAMES - 1):
            ob.location = (p0 + np.array(vel) * (f / FPS - 6.0)).tolist(); ob.keyframe_insert('location', frame=f)
        _linearize(ob)
    # 檐滴
    for i, ob in enumerate(h.get('drops', [])):
        src = h['drip_src'][i % len(h['drip_src'])]
        per = 0.85 + 0.37 * ((i * 7) % 5) / 5; ph = (i * 0.37) % per
        for f in range(int(13.0 * FPS), int(18.6 * FPS)):
            t = f / FPS; u = ((t + ph) % per)
            fall = 0.5 * 9.8 * u * u
            z = src[2] - fall
            ob.location = (src[0], src[1], z if z > W.GROUND - 0.4 else -30.0); ob.keyframe_insert('location', frame=f)
        _linearize(ob)
    for idb in [d[0] for d in h.get('doors', [])] + list(h.get('gate_rings', {}).values()) + list(h.get('rings', {}).values()) + [l[0] for l in h.get('win_leaves', [])] \
            + list(bpy.data.lights) + [sc.world.node_tree, sc]:
        _linearize(idb)
    return path
