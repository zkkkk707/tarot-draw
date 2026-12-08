"""正式规格单帧计时：python3 tests/t_time.py -- WxH spp lod frames..."""
import sys, os, time; sys.path.insert(0, '.')
import bpy
import build as B
from jn import scene as SC
a = sys.argv[sys.argv.index('--') + 1:]
w, h = map(int, a[0].split('x')); spp = int(a[1]); lod = float(a[2]); frames = [int(x) for x in a[3:]]
OUT = '/tmp/claude-0/s/698974172694/scratchpad/look/'; os.makedirs(OUT, exist_ok=True)
sc, world, cam, path = B.make(lod, w, h, spp=spp, mb=True)
sc.render.image_settings.color_depth = '8'
tris = sum(len(o.data.polygons) for o in sc.objects if o.type == 'MESH')
print('polys(instanced count)', tris, flush=True)
for f in frames:
    t = time.time(); SC.render_still(sc, f'{OUT}f{f:04d}.png', f); print('frame', f, f'{f / SC.FPS:.2f}s', round(time.time() - t, 1), flush=True)
