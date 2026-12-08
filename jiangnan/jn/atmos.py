"""江南十二境 · 大气模型（随摄影机所在“境”而变）。

雾的浓度、层高、色彩等不做逐帧 K 帧，而是摄影机世界坐标 c=(cx,cy,cz) 的函数：
  · 材质内（mats.build_globals）用节点实时求值 —— 逐帧不改动任何着色器，Cycles 无须重编译/重同步几何；
  · 天空色用本文件的 numpy 版本求值后 K 到 World 节点，保证天空与远雾无缝衔接。
两处公式必须保持一致。
"""
import math
import numpy as np
from .core import srgb

GATE_Z = 75.0
TIME_SCALE = 30.0          # 物体 color.alpha = t / TIME_SCALE，经 Object Info 传入着色器
C_LAKE = '#4a6466'; C_CANAL = '#2f4449'; C_GARDEN = '#3d5556'; C_MIST = '#6f8a86'; C_FAR = '#1d2b2f'; C_GATE = '#5a787a'
C_SUN = '#cf9558'
RHO0 = 0.0054; RHO_GATE = 0.005; RHO_MIST = 0.065
SUN_AZ = math.radians(214); SUN_EL = math.radians(17)
SUN_DIR = (math.cos(SUN_EL) * math.cos(SUN_AZ), math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL))


def sm(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def params(c):
    cx, cy, cz = (float(v) for v in c); rc = math.hypot(cx, cy)
    near0 = 1 - sm(rc, 40, 100)
    void = sm(cz, GATE_Z - 4, GATE_Z + 1.8) * near0        # 虚空遮罩：摄影机在月洞门之上
    devm = sm(cz, 41, GATE_Z) * near0                       # 机关本体不受雾
    m = sm(cz, 3.5, 9) * sm(rc, 112, 124)                   # 茶席上方破雾段
    hi = math.exp(-max(cz - 20.0, 0.0) / 45.0)
    up = sm(cz, 60, 280); far = sm(rc, 170, 520); out = sm(rc, 135, 165)
    L = lambda h: np.array(srgb(h)[:3])
    a = sm(cx, 48, 58) * (1 - out); b = max(sm(cx, 100, 108), out)
    col = (L(C_LAKE) * (1 - a) + L(C_CANAL) * a) * (1 - b) + L(C_GARDEN) * b
    km = m * min(1.0, 1.2 * hi); col = col * (1 - km) + L(C_MIST) * km
    col = col * (1 - far) + L(C_FAR) * far
    col = col * (1 - devm) + L(C_GATE) * devm
    return dict(void=float(void), dev_mute=float(devm), m=float(m),
                fog_density=RHO0 + RHO_GATE * devm + RHO_MIST * m * hi,
                fog_h0=60 - 37 * m - 17 * m * up, fog_H=25 - 20.5 * m + 2 * m * up,
                fog_uniform=0.00036 * sm(rc, 250, 500),
                fog_sun_amount=float((0.75 + 0.15 * m * hi - 0.2 * far) * (1 - devm)),
                fog_color=col)
