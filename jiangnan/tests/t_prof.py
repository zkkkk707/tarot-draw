import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, world as W
from jn.core import *
sc=SC.reset(); SC.setup_render(sc, 640, 360, spp=24, mb=False)
t0=time.time(); w=W.build(sc, 0.5); print('build',round(time.time()-t0,1),flush=True)
fg=bpy.data.node_groups['JN_Fog'].nodes; wn=sc.world.node_tree.nodes
for k in ('GateKey','GateRim','GateUnder'): w.lights[k].data.energy=0
fg['fog_density'].outputs[0].default_value=0.0066; fg['fog_color'].outputs[0].default_value=srgb('#3f5557')
wn['sky_h'].outputs[0].default_value=srgb('#3f5557'); wn['sky_z'].outputs[0].default_value=srgb('#1b2a30'); wn['light_strength'].outputs[0].default_value=0.42
cam=SC.add_camera(sc); SC.look_at(cam,(58,0.5,1.8),(80,0,3.0)); cam.data.lens=26
c=sc.cycles
def run(tag):
    t=time.time(); SC.render_still(sc,'/tmp/claude-0/s/698974172694/scratchpad/work/prof.png'); print(tag, round(time.time()-t,1), flush=True)
run('first(build+render)'); run('base 24spp')
cam.data.dof.use_dof=True; cam.data.dof.focus_distance=22; cam.data.dof.aperture_fstop=0.9; run('+dof')
cam.data.dof.use_dof=False
c.use_denoising=False; run('no denoise'); c.use_denoising=True
c.use_fast_gi=False; run('no fastgi'); c.use_fast_gi=True
for o in bpy.data.objects:
    if o.type=='LIGHT' and o.data.type=='POINT': o.hide_render=True
run('no point lights')
for m in bpy.data.materials:
    if m.name.startswith(('JN_PaperWin','JN_Lantern','JN_Candle','JN_LampGlow')):
        for n in m.node_tree.nodes:
            if n.bl_idname=='ShaderNodeBsdfPrincipled': 
                for l in list(n.inputs['Emission Strength'].links): m.node_tree.links.remove(l)
                n.inputs['Emission Strength'].default_value=0
run('no emissive')
for o in bpy.data.objects:
    if o.name.startswith(('Mist','Cloud','Fall')): o.hide_render=True
run('no mist sheets')
c.samples=1; c.adaptive_min_samples=1; run('1spp (overhead)')
c.use_denoising=False; run('1spp no denoise')
