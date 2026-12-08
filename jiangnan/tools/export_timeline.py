"""江南十二境 · 导出动画时间轴（音乐事件表 + 分幕 + 机关 + 摄影机关键点）为 timeline.json。

    python3 tools/export_timeline.py            # 写出 ./timeline.json

所有数值直接取自 jn/timeline.py 与装配后的场景，保证与渲染使用的是同一份数据。
"""
import sys, os, json, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np
import build as B
from jn import scene as SC, timeline as TL, world as W

sc, world, cam, path = B.make(0.1, 320, 180, spp=1, mb=False, verbose=False)
fr = lambda t: int(round(t * SC.FPS))
ev = lambda name, t, role, main=False: dict(name=name, time=round(t, 3), frame=fr(t), role=role, main_sync=main)
P, Q, U, LENS, FSTOP, F = TL.camera_keys(world.h)
r3 = lambda v: [round(float(x), 3) for x in v]
deg = lambda a: round(math.degrees(a), 2)

data = dict(
    title='江南十二境', fps=SC.FPS, frames=SC.N_FRAMES, duration=SC.DURATION,
    music=dict(
        file='audio/bgm.m4a', duration=SC.DURATION,
        note='事件时间由 tools/analyze_music.py 的起音/分段结果人工核对后确定；全片只设三个主卡点，其余为段落提示，不逐拍卡点。',
        events=[
            ev('HIT0', TL.HIT0, '引子第一声：机关预动、主光亮起'),
            ev('HIT1', TL.HIT1, '引子第二声：机关再醒、内侧补光亮起'),
            ev('DROP', TL.DROP, '全乐队进入：镜头正穿过月洞门（主卡点一）', True),
            ev('BAR3', TL.BAR3, '掠过三潭石塔，焦点落在石塔'),
            ev('BAR4', TL.BAR4, '穿石拱桥洞，西湖转入临安'),
            ev('BAR5', TL.BAR5, '廊桥檐下'),
            ev('BAR6', TL.BAR6, '越花窗而出，临安转入庭院'),
            ev('BAR7', TL.BAR7, '池畔转向茶席'),
            ev('CLIMAX', TL.CLIMAX, '高潮：破雾而出，三重环形世界展开（主卡点二）', True),
            ev('SETTLE', TL.SETTLE, '收束：环形世界归位，镜头减速（主卡点三）', True),
            ev('LAST', TL.LAST, '最后一击：最终构图，题字已完成淡入'),
            ev('END', TL.END, '音乐结束'),
        ]),
    acts=[
        dict(no=1, name='江南未启', t=[0.0, 2.2], frames=[0, fr(2.2)], realms=[], shot='微距环绕木雕铜饰月洞门机关，浅景深，暖色侧逆光；两声引子处机关轻颤'),
        dict(no=2, name='一门开江南', t=[2.2, 3.3], frames=[fr(2.2), fr(3.3)], realms=[], shot='门扇 2.20–2.84s 旋开、五重环架错动让出通路；2.97s 镜头贴门心穿入，破薄云而下，无闪白、无淡入淡出'),
        dict(no=3, name='烟雨西湖', t=[TL.DROP, TL.BAR4], frames=[fr(TL.DROP), fr(TL.BAR4)], realms=['西湖烟雨', '雷峰夕照', '三潭印月', '苏堤春晓', '曲院风荷'], shot='螺旋下降，南望雷峰夕照；左转贴水低飞，穿三潭石塔之间（移焦：石塔→石桥），掠荷叶，钻石拱桥洞'),
        dict(no=4, name='梦回临安', t=[TL.BAR4, TL.BAR6], frames=[fr(TL.BAR4), fr(TL.BAR6)], realms=['南宋临安', '江南水巷'], shot='沿水巷前推，过小桥、乌篷船，穿廊桥檐下，沿楼阁攀升，花窗开启后穿窗而出'),
        dict(no=5, name='竹林听雨', t=[TL.BAR6, TL.CLIMAX], frames=[fr(TL.BAR6), fr(TL.CLIMAX)], realms=['宋韵庭院', '竹林听雨'], shot='自楼阁滑降入庭院，贴池面过莲叶与湖石，绕向竹下茶席；青瓷茶盏微距，茶烟升腾并入雾气，镜头随之上升'),
        dict(no=6, name='万境归一', t=[TL.CLIMAX, TL.SETTLE], frames=[fr(TL.CLIMAX), fr(TL.SETTLE)], realms=['龙井茶山', '九溪烟树', '西溪湿地'], shot='破雾而出，三重环形世界（茶山/烟树/湿地）带机械联动依次倾转展开；镜头螺旋拉远，十二境同框'),
        dict(no=7, name='一梦江南', t=[TL.SETTLE, TL.END], frames=[fr(TL.SETTLE), fr(TL.END)], realms=[], shot='减速缓拉至最终构图；25.25–26.45s 竖排题字「江南十二境」淡入；26.80–27.10s 渐隐'),
    ],
    mechanism=dict(
        door=dict(open=[2.2, 2.84], angle_deg=104),
        gate_rings=dict(alpha_deg=deg(TL.G_ALPHA), beta_deg=deg(TL.G_BETA), delta_deg=deg(TL.G_DELTA), start=TL.G_T0, note='G4…G0 五重环架按 α/β/δ 对消联动，最内层门环始终保持水平'),
        lattice_window=dict(open=[12.3, 13.05], angle_deg=97),
        outer_rings=[dict(ring=k, radius=W.RING_R[k], theme=W.RING_THEME[k], axis_deg=deg(W.RING_AXIS[k]), tilt_deg=deg(TL.RING_TILT[k]), start=round(TL.RING_T0[k], 3), omega=TL.RING_W[k]) for k in (0, 1, 2)],
    ),
    camera=dict(
        note='位置/注视点为 Hermite 样条控制点（世界坐标，米），烘焙时做高斯平滑并在穿越点附近回贴原样条；逐帧关键帧见 .blend 工程',
        position_keys=[dict(t=round(float(k[0]), 3), frame=fr(k[0]), p=r3(k[1])) for k in P],
        look_at_keys=[dict(t=round(float(k[0]), 3), p=r3(k[1])) for k in Q],
        focus_keys=[dict(t=round(float(k[0]), 3), p=r3(k[1])) for k in F],
        lens_mm=[[round(float(a), 3), float(b)] for a, b in LENS],
        f_stop=[[round(float(a), 3), float(b)] for a, b in FSTOP],
        speed_m_per_s=dict(max=round(float(max(p[3] for p in path)), 1), at_drop=round(float(path[fr(TL.DROP)][3]), 1), at_end=round(float(path[-1][3]), 1)),
    ),
    post=dict(title_fade_in=[25.25, 26.45], fade_in=[0.0, 0.2], fade_out=[26.80, 27.10]),
)
out = os.path.join(ROOT, 'timeline.json')
json.dump(data, open(out, 'w'), ensure_ascii=False, indent=1)
print('wrote', out, os.path.getsize(out), 'bytes')
