"""低清预演：每隔 N 帧渲染一张，拼成联系表；并做摄影机净空检查。
    python3 tests/animatic.py -- --step 12 --res 480x270 --spp 8 --t0 0 --t1 27.2 --lod 0.5 --tag a
"""
import sys, os, time, math, argparse; sys.path.insert(0, '.')
import bpy, numpy as np
from mathutils import Vector
import build as B
from jn import scene as SC
ap = argparse.ArgumentParser()
ap.add_argument('--step', type=int, default=12); ap.add_argument('--res', default='480x270'); ap.add_argument('--spp', type=int, default=8)
ap.add_argument('--t0', type=float, default=0); ap.add_argument('--t1', type=float, default=27.2); ap.add_argument('--lod', type=float, default=0.5)
ap.add_argument('--tag', default='a'); ap.add_argument('--mb', type=int, default=0); ap.add_argument('--clear', type=int, default=1); ap.add_argument('--render', type=int, default=1)
ap.add_argument('--cols', type=int, default=6)
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
OUT = '/tmp/claude-0/s/698974172694/scratchpad/anim/'; os.makedirs(OUT, exist_ok=True)
w, h = map(int, a.res.split('x'))
sc, world, cam, path = B.make(a.lod, w, h, spp=a.spp, mb=bool(a.mb))
SKIP = ('Mist', 'Cloud', 'Fall', 'Steam', 'Drop')
if a.clear:
    dirs = [Vector(d).normalized() for d in [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]]
    worst = []
    for f in range(int(a.t0 * SC.FPS), min(int(a.t1 * SC.FPS), SC.N_FRAMES)):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); o = cam.matrix_world.translation.copy()
        best = (9e9, '')
        for d in dirs:
            p = o.copy(); acc = 0.0
            for _ in range(4):
                hit, loc, nor, idx, ob, mat = sc.ray_cast(dg, p, d, distance=3.0 - acc)
                if not hit: break
                acc += (loc - p).length
                if ob.name.startswith(SKIP): p = loc + d * 0.01; acc += 0.01; continue
                if acc < best[0]: best = (acc, ob.name)
                break
        worst.append((f, best[0], best[1]))
    bad = [x for x in worst if x[1] < 0.3]
    print('[clearance] frames<0.30m:', len(bad))
    last = None
    for f, d, n in bad:
        if last is None or f - last > 3 or True: print(f'   f{f} t={f / SC.FPS:.2f} d={d:.2f} {n}')
        last = f
if a.render:
    from PIL import Image
    frames = list(range(int(a.t0 * SC.FPS), min(int(a.t1 * SC.FPS), SC.N_FRAMES), a.step))
    sc.render.image_settings.color_depth = '8'
    t0 = time.time(); ims = []
    for f in frames:
        fp = f'{OUT}{a.tag}_{f:04d}.png'; SC.render_still(sc, fp, f); ims.append((f, fp))
    print(f'[animatic] {len(frames)} frames in {time.time() - t0:.0f}s ({(time.time() - t0) / len(frames):.1f}s/frame)')
    cols = a.cols; rows = math.ceil(len(ims) / cols); per = cols * 5
    for s0 in range(0, len(ims), per):
        sub = ims[s0:s0 + per]; r = math.ceil(len(sub) / cols)
        sheet = Image.new('RGB', (cols * w, r * h))
        for i, (f, fp) in enumerate(sub):
            im = Image.open(fp).convert('RGB'); sheet.paste(im, ((i % cols) * w, (i // cols) * h))
        from PIL import ImageDraw
        d = ImageDraw.Draw(sheet)
        for i, (f, fp) in enumerate(sub): d.text(((i % cols) * w + 6, (i // cols) * h + 4), f'{f / SC.FPS:.2f}s', fill=(255, 255, 0))
        sheet.save(f'{OUT}{a.tag}_sheet{s0 // per}.jpg', quality=88); print('sheet', f'{OUT}{a.tag}_sheet{s0 // per}.jpg')
