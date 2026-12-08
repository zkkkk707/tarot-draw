"""逐帧同步开销对照实验 4：哪类物体的 color 动画代价高。"""
import sys, os, time; sys.path.insert(0, '.')
import bpy, numpy as np
import build as B
from jn import scene as SC, timeline as TL, atmos as AT
OUT = '/tmp/claude-0/s/698974172694/scratchpad/work/'
sc, world, cam, path = B.make(0.5, 384, 216, spp=4, mb=False)
def seq(tag, frames, save=None):
    for f in frames:
        t = time.time(); SC.render_still(sc, OUT + (save or 'ov') + f'_{f}.png', f); print(tag, f, round(time.time() - t, 2), flush=True)
objs = [ob for ob in sc.objects if ob.type == 'MESH' and TL.uses_time(ob)]
for ob in objs: ob.animation_data_clear()
seq('none', [150, 151, 152])
def key(pred, tag):
    n = 0
    for ob in objs:
        if pred(ob.name):
            for f in (0, SC.N_FRAMES - 1):
                ob.color = (1, 1, 1, (f / SC.FPS) / AT.TIME_SCALE); ob.keyframe_insert('color', index=3, frame=f)
            TL._linearize(ob); n += 1
    print(tag, 'objects', n, flush=True)
key(lambda n: n in ('Water', 'PondWater'), 'water'); seq('+water', [153, 154, 155])
key(lambda n: n.startswith(('Mist', 'Cloud', 'Fall')), 'sheets'); seq('+sheets', [156, 157, 158])
key(lambda n: n.startswith('Steam'), 'steam'); seq('+steam', [159, 160, 161])
key(lambda n: n.startswith('Ring'), 'rings'); seq('+rings', [162, 163, 164])
print([o.name for o in objs if not o.name.startswith(('Mist', 'Cloud', 'Fall', 'Steam', 'Ring', 'Water', 'PondWater'))])
