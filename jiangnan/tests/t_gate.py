import sys, math; sys.path.insert(0, '.')
import bpy, numpy as np
from mathutils import Vector
import build as B
from jn import scene as SC
sc, world, cam, path = B.make(0.3, 384, 216, spp=4, mb=False, verbose=False)
for f in range(60, 92, 3):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    o = cam.matrix_world.translation.copy(); R = cam.matrix_world.to_3x3()
    out = []
    for (dx, dy) in ((0, 0), (-0.3, -0.2), (0.3, -0.2), (-0.3, 0.2), (0.3, 0.2), (0, -0.25), (0, 0.25)):
        d = (R @ Vector((dx, dy, -1))).normalized()
        hit, loc, nor, idx, ob, mat = sc.ray_cast(dg, o, d, distance=40)
        out.append(f'{ob.name if hit else "-"}:{(loc - o).length if hit else 0:.1f}')
    g = world.h['gate_rings']
    zs = {k: [round(v, 1) for v in (e.matrix_world.to_3x3() @ Vector((1, 0, 0)))] for k, e in g.items()}
    print(f, f'{f/30:.2f}', [round(v, 2) for v in o], ' '.join(out))
sc.frame_set(80)
for k, e in world.h['gate_rings'].items():
    M = e.matrix_world.to_3x3()
    print('G', k, 'normal', [round(v, 2) for v in (M @ Vector((0, 0, 1)))])
