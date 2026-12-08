import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, world as W
from jn.core import *
OUT='/tmp/claude-0/s/698974172694/scratchpad/work/'
sc=SC.reset(); SC.setup_render(sc, 640, 360, spp=24, mb=False)
t0=time.time(); w=W.build(sc, 0.5); print('build',round(time.time()-t0,1),flush=True)
fg=bpy.data.node_groups['JN_Fog'].nodes; wn=sc.world.node_tree.nodes
for k in ('GateKey','GateRim','GateUnder'): w.lights[k].data.energy=0
fg['fog_density'].outputs[0].default_value=0.0066; fg['fog_color'].outputs[0].default_value=srgb('#3f5557')
wn['sky_h'].outputs[0].default_value=srgb('#3f5557'); wn['sky_z'].outputs[0].default_value=srgb('#1b2a30'); wn['light_strength'].outputs[0].default_value=0.42
cam=SC.add_camera(sc); SC.look_at(cam,(58,0.5,1.8),(80,0,3.0)); cam.data.lens=26
c=sc.cycles
print('lights', sum(1 for o in bpy.data.objects if o.type=='LIGHT'), 'objs', len(bpy.data.objects), flush=True)
def run(tag, save=None):
    t=time.time(); SC.render_still(sc, OUT+(save or 'prof')+'.png'); print(tag, round(time.time()-t,1), flush=True)
run('first'); run('base 24spp', 'p_base')
ems=[m for m in bpy.data.materials if m.name.startswith(('JN_PaperWin','JN_Lantern','JN_Candle','JN_LampGlow'))]
print([m.name for m in ems])
for m in ems: m.cycles.emission_sampling='NONE'
run('emis NONE', 'p_emnone')
c.light_sampling_threshold=0.05; run('light thr .05', 'p_lthr')
c.use_light_tree=False; run('no light tree'); c.use_light_tree=True
c.diffuse_bounces=1; c.glossy_bounces=2; c.max_bounces=3; run('bounces 3/1/2', 'p_b3')
c.ao_bounces_render=1; run('ao bounces 1', 'p_ao1')
c.adaptive_threshold=0.06; run('adaptive .06', 'p_ad06')
c.samples=16; c.adaptive_min_samples=6; run('16spp', 'p_16')
ov=bpy.data.materials.new('OV'); sc.view_layers[0].material_override=ov
run('override diffuse (rebuild?)'); run('override diffuse')
