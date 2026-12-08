"""江南十二境 · 分段、可断点续渲的逐帧渲染。

    python3 render.py -- --res 1280x720 --spp 12 --lod 1.0 --out output/frames [--start 0 --end 650] [--mod 2 --rem 0] [--threads 2] [--budget 6600]

· 已存在的帧自动跳过；每帧先写临时文件再改名，随时中断都不会留下半张图。
· --mod/--rem 用于多进程并行（帧号 % mod == rem）；--budget 为本次运行的时间上限（秒）。
"""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import build as B
from jn import scene as SC

ap = argparse.ArgumentParser()
ap.add_argument('--res', default='1280x720'); ap.add_argument('--spp', type=int, default=12); ap.add_argument('--lod', type=float, default=1.0)
ap.add_argument('--out', default='output/frames'); ap.add_argument('--start', type=int, default=0); ap.add_argument('--end', type=int, default=SC.N_FRAMES - 1)
ap.add_argument('--mod', type=int, default=1); ap.add_argument('--rem', type=int, default=0); ap.add_argument('--threads', type=int, default=0)
ap.add_argument('--budget', type=float, default=1e9); ap.add_argument('--order', default='fwd')
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
w, h = map(int, a.res.split('x'))
out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
todo = [f for f in range(a.start, a.end + 1) if f % a.mod == a.rem and not os.path.exists(f'{out}/f{f:04d}.png')]
if a.order == 'rev': todo = todo[::-1]
print(f'[render] {len(todo)} frames to do ({a.res}, {a.spp} spp, lod {a.lod})', flush=True)
if not todo: sys.exit(0)
t0 = time.time()
sc, world, cam, path = B.make(a.lod, w, h, spp=a.spp, mb=True)
if a.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = a.threads
done = 0; tr = time.time()
for f in todo:
    if time.time() - t0 > a.budget: print('[render] budget reached', flush=True); break
    if os.path.exists(f'{out}/f{f:04d}.png'): continue
    tf = time.time(); tmp = f'{out}/.tmp_{a.rem}_{f:04d}.png'
    sc.frame_set(f); sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, f'{out}/f{f:04d}.png'); done += 1
    el = time.time() - tr; left = len(todo) - done
    print(f'[render] f{f:04d} t={f / SC.FPS:6.2f}s  {time.time() - tf:5.1f}s  avg {el / done:5.1f}s  left {left}  eta {el / done * left / 60:6.1f} min', flush=True)
print(f'[render] done {done} frames in {(time.time() - t0) / 60:.1f} min', flush=True)
