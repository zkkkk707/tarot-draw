import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, world as W
from jn.core import *
args=sys.argv[sys.argv.index('--')+1:]
lod=float(args[0]); views=args[1].split(',')
sc=SC.reset(); SC.setup_render(sc, 1280, 720, spp=24, mb=False)
t0=time.time(); w=W.build(sc, lod); print('build',round(time.time()-t0,1),'objs',len(bpy.data.objects),'tris~',sum(len(m.polygons) for m in bpy.data.meshes))
fg=bpy.data.node_groups['JN_Fog'].nodes; wn=sc.world.node_tree.nodes
def fog(d,h0=60,H=25,u=0.0): fg['fog_density'].outputs[0].default_value=d; fg['fog_h0'].outputs[0].default_value=h0; fg['fog_H'].outputs[0].default_value=H; fg['fog_uniform'].outputs[0].default_value=u
for k in ('GateKey','GateRim','GateUnder'): w.lights[k].data.energy=0
# 定妆：暮色烟雨 + 夕照
import math as _m
az=_m.radians(214); el=_m.radians(17); sd=(_m.cos(el)*_m.cos(az), _m.cos(el)*_m.sin(az), _m.sin(el))
for nodes in (fg, wn):
    n=nodes['sun_dir']; n.inputs[0].default_value=sd[0]; n.inputs[1].default_value=sd[1]; n.inputs[2].default_value=sd[2]
    nodes['fog_sun_amount'].outputs[0].default_value=0.85; nodes['fog_sun_color'].outputs[0].default_value=srgb('#c98f52')
fg['fog_color'].outputs[0].default_value=srgb('#3f5557')
wn['sky_h'].outputs[0].default_value=srgb('#3f5557'); wn['sky_z'].outputs[0].default_value=srgb('#1b2a30')
wn['light_color'].outputs[0].default_value=srgb('#7fa0b0'); wn['light_strength'].outputs[0].default_value=0.42
cam_dof=True
V={'top':((0,-1,520),(0,0,0),30,0.0004),'far':((-250,-520,300),(0,0,10),30,0.0005),'lake':((-32,-16,3.0),(-8,-5,1.6),28,0.012),'lake2':((-20,-9,1.4),(-10,-4,1.3),35,0.012),
   'bridge':((36,1.5,1.5),(52,0,1.6),30,0.012),'canal':((58,0.5,1.8),(80,0,3.0),26,0.012),'canal2':((74,-1.5,3.2),(100,0,7.5),30,0.012),'tower':((92,0,7.6),(103,0,W.WIN_Z),35,0.012),
   'garden':((108.5,-3,7.5),(124,0,1.0),24,0.012),'garden2':((118,6.5,2.0),(127,-7,1.6),28,0.012),'tea':((126.2,-6.4,2.05),(127.0,-7.6,1.72),50,0.012),'teahill':((128,-6,34),(150,25,16),28,0.004),
   'gate':((-10,-8,GZ:=W.GATE_Z+6),(0,0,W.GATE_Z),40,0.012)}
cam=SC.add_camera(sc)
for v in views:
    loc,tg,lens,d=V[v]; fog(d*0.55); SC.look_at(cam,loc,tg); cam.data.lens=lens
    import numpy as _np; cam.data.dof.use_dof=True; cam.data.dof.focus_distance=float(_np.linalg.norm(_np.array(loc)-_np.array(tg))); cam.data.dof.aperture_fstop=0.9 if cam.data.dof.focus_distance<60 else 8
    t=time.time(); SC.render_still(sc, f'/tmp/claude-0/s/698974172694/scratchpad/work/w_{v}.png'); print(v,'render',round(time.time()-t,1),flush=True)
