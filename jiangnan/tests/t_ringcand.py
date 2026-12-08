"""终幕环姿态候选对比：python3 tests/t_ringcand.py"""
import sys, os, math; sys.path.insert(0, '.')
import bpy
import build as B
from jn import scene as SC, timeline as TL, world as W
OUT = '/tmp/claude-0/s/698974172694/scratchpad/anim/'
CANDS = {'B': ([160, 200, 120], [-33, 52, 13]), 'C': ([180, 180, 0], [-33, 52, 13]), 'D': ([200, 340, 160], [52, -33, -13])}
for tag, (ax, th) in CANDS.items():
    W.RING_AXIS[:] = [math.radians(a) for a in ax]
    for k in range(3): TL.RING_TILT[k] = math.radians(th[k])
    sc, world, cam, path = B.make(0.6, 640, 360, spp=4, mb=False, verbose=False)
    sc.render.image_settings.color_depth = '8'
    for f in (510, 552, 648):
        SC.render_still(sc, f'{OUT}cand{tag}_{f:04d}.png', f)
    print('done', tag, flush=True)
