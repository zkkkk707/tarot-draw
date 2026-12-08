"""终幕外环姿态搜索：让三重环在拉远镜头里不长时间遮挡中央托盘。python3 tests/t_ringopt.py"""
import sys, math, itertools; sys.path.insert(0, '.')
import numpy as np
import build as B
from jn import scene as SC, timeline as TL, world as W

sc, world, cam, path = B.make(0.12, 320, 180, spp=1, mb=False, verbose=False)
ts = np.array([p[0] for p in path]); Ps = np.array([np.array(p[1]) for p in path])
sel = np.where((ts >= 20.0) & (ts <= TL.END))[0][::6]
C = Ps[sel]; tt = ts[sel]
rng = np.random.default_rng(3)
rr = 118 * np.sqrt(rng.random(48)); aa = rng.random(48) * 2 * np.pi
D = np.stack([rr * np.cos(aa), rr * np.sin(aa), np.full(48, 4.0)], 1)
RR = W.RING_R; HW = [w / 2 + 1.0 for w in W.RING_W]

def RZ(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
def RX(a): c, s = math.cos(a), math.sin(a); return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])

def rots(ax, th):
    R2 = RZ(ax[2]) @ RX(th[2]); R1 = R2 @ RZ(ax[1] - ax[2]) @ RX(th[1]); R0 = R1 @ RZ(ax[0] - ax[1]) @ RX(th[0])
    return {2: R2, 1: R1, 0: R0}

def occl(ax, th):
    """每个时刻被环带挡住的托盘采样点比例。"""
    Rm = rots(ax, th); occ = np.zeros((len(C), len(D)), bool)
    for k in (0, 1, 2):
        c = C @ Rm[k]; d = D @ Rm[k]                      # 转到环局部系（行向量 × R = R^T · v）
        o = c[:, None, :]; v = d[None, :, :] - o
        A = v[..., 0] ** 2 + v[..., 1] ** 2; Bq = 2 * (o[..., 0] * v[..., 0] + o[..., 1] * v[..., 1]); Cq = o[..., 0] ** 2 + o[..., 1] ** 2 - RR[k] ** 2
        disc = Bq ** 2 - 4 * A * Cq; ok = disc > 0; sq = np.sqrt(np.where(ok, disc, 0))
        for sgn in (-1, 1):
            s = (-Bq + sgn * sq) / (2 * A); z = o[..., 2] + s * v[..., 2]
            occ |= ok & (s > 0.0) & (s < 1.0) & (np.abs(z) < HW[k] + 2.0)
    return occ.mean(1)

cur_ax = list(W.RING_AXIS); cur_th = [TL.RING_TILT[0], TL.RING_TILT[1], TL.RING_TILT[2]]
o = occl(cur_ax, cur_th)
print('current  mean %.3f max %.3f' % (o.mean(), o.max()), ' '.join(f'{t:.1f}:{x:.2f}' for t, x in zip(tt[::3], o[::3])))
best = []
mags = [13, 33, 52]
for perm in itertools.permutations(mags):
    for sg in itertools.product((1, -1), repeat=3):
        th = [math.radians(m * s) for m, s in zip(perm, sg)]
        for a2 in range(0, 180, 20):
            for a1 in range(0, 360, 20):
                for a0 in range(0, 360, 20):
                    ax = [math.radians(a0), math.radians(a1), math.radians(a2)]
                    o = occl(ax, th)
                    # 末段（定格前后）权重更高
                    score = o.mean() + 0.5 * o.max() + 1.5 * o[tt > 23.3].mean()
                    Rm = rots(ax, th); n = [Rm[k][:, 2] for k in (0, 1, 2)]
                    spread = sum(math.degrees(math.acos(min(1, abs(float(n[i] @ n[j]))))) for i, j in ((0, 1), (1, 2), (0, 2)))
                    best.append((score, -spread, [a0, a1, a2], [m * s for m, s in zip(perm, sg)], float(o.mean()), float(o.max())))
best.sort(key=lambda b: (round(b[0], 2), b[1]))
for b in best[:14]: print('score %.3f spread %.0f axis(k0,k1,k2)=%s tilt(k0,k1,k2)=%s mean %.3f max %.3f' % (b[0], -b[1], b[2], b[3], b[4], b[5]))
