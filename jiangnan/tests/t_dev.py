import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, device as D
from jn.core import *
sc=SC.reset(); SC.setup_render(sc, 1280, 720, spp=24, mb=False)
dm=[M.wood('JN_DevWood','#22130b','#50301c',scale=1.0,polar=True,wear=0.55,dev=1.0,rough=0.42), M.bronze('JN_DevBronze',dev=1.0), M.simple('JN_DevGold','#c9a45c',0.3,1.0,dev=1.0), M.simple('JN_DevDark','#060606',0.8,dev=1.0)]
t0=time.time()
D.gate_frame().build('G0',dm)
D.door_leaf(1).build('doorR',dm,M=T(D.GATE_R,0,0)); D.door_leaf(-1).build('doorL',dm,M=T(-D.GATE_R,0,0))
D.lattice_ring(1,'fret').build('G1',dm)
D.relief_ring(2,'landscape',3).build('G2',dm)
D.lattice_ring(3,'ice',5).build('G3',dm)
D.relief_ring(4,'waves',7).build('G4',dm)
for i in range(5): D.pivots(i, (i%2)*math.pi/2).build(f'piv{i}',dm)
D.yoke().build('yoke',dm)
print('build',time.time()-t0, sum(len(o.data.polygons) for o in bpy.data.objects if o.type=='MESH'))
# lights
import bpy
def area(name,loc,target,energy,size,color):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy; l.size=size; l.color=color
    o=bpy.data.objects.new(name,l); sc.collection.objects.link(o); SC.look_at(o,loc,target); return o
area('key',(-9,-7,5),(2,1,0),9000,5,(1,0.72,0.42)); area('rim',(12,10,3),(0,0,0),2500,8,(0.55,0.75,0.9))
w=sc.world.node_tree.nodes; w['light_strength'].outputs[0].default_value=0.03
w['sky_h'].outputs[0].default_value=(0,0,0,1); w['sky_z'].outputs[0].default_value=(0,0,0,1)
which=sys.argv[-1]
if which=='wide': cam=SC.add_camera(sc,(0,-16,20),(0,0,0),lens=35)
else:
    cam=SC.add_camera(sc,(-8.5,-6.5,3.2),(-3.5,-1.0,0.2),lens=60); cam.data.dof.use_dof=True; cam.data.dof.focus_distance=7.0; cam.data.dof.aperture_fstop=0.6
t=time.time(); SC.render_still(sc, f'/tmp/claude-0/s/698974172694/scratchpad/work/t_dev_{which}.png'); print('render',time.time()-t)
