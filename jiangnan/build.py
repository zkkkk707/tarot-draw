"""江南十二境 · 场景装配入口。

    python3 build.py [--lod 1.0] [--blend output/jiangnan.blend]

生成完整场景（建模、材质、灯光、摄影机样条、全部关键帧），可另存为可编辑的 .blend 工程。
其他脚本通过 make() 取得同一场景。
"""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from jn import scene as SC, world as W, timeline as TL


def make(lod=1.0, w=1280, h=720, spp=20, mb=True, verbose=True):
    t0 = time.time()
    sc = SC.reset(); SC.setup_render(sc, w, h, spp=spp, mb=mb)
    world = W.build(sc, lod)
    cam = SC.add_camera(sc)
    path = TL.bake_all(sc, world, cam)
    sc.frame_set(0)
    if verbose: print(f'[build] lod={lod} objects={len(bpy.data.objects)} time={time.time() - t0:.1f}s', flush=True)
    return sc, world, cam, path


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--lod', type=float, default=1.0)
    ap.add_argument('--blend', default='output/jiangnan.blend')
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    sc, world, cam, path = make(a.lod)
    os.makedirs(os.path.dirname(os.path.abspath(a.blend)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend), compress=True)
    print('[build] saved', a.blend, f'{os.path.getsize(a.blend) / 1e6:.1f} MB')
