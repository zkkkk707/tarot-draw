import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, arch as A, nature as N
from jn.core import *
sc=SC.reset(); SC.setup_render(sc, 960, 540, spp=16, mb=False)
g=MB(); g.box((0,0,-0.05),(200,200,0.1)); g.build('ground',[M.stone('JN_Pave',color='#70746f',brick=(0.6,0.3),axis='xy')])
SC.add_sun(sc, energy=1.2)
bark=M.wood('JN_Bark','#1d1611','#3b2f24',scale=3,rough=0.8,stretch=(6,6,0.6))
N.tree_broadleaf(1).build('t1',[bark,M.foliage('JN_LeafD','#1c3a26'),M.foliage('JN_LeafL','#3f6b3a',tip='#7a9a4a')],M=T(-12,2,0))
N.tree_pine(2).build('t2',[bark,M.foliage('JN_PineD','#14281f'),M.foliage('JN_PineL','#2b4f38')],M=T(-6,3,0))
N.tree_willow(3).build('t3',[bark,M.foliage('JN_WillowS','#5d7a3a'),M.foliage('JN_WillowL','#86a548',tip='#b7c96a')],M=T(0,2,0))
N.tree_peach(4).build('t4',[bark,M.foliage('JN_Peach','#e8a0b4',var=0.08,tip='#f6d5dc'),M.foliage('JN_PeachLeaf','#5f8a3c')],M=T(5,0,0))
bm=[M.simple('JN_Culm','#557a3a',0.35,var=0.12),M.simple('JN_Node','#a8a56a',0.5),M.foliage('JN_BLeaf','#3f6a2f',tip='#7f9c46')]
for i in range(5): N.bamboo(10+i,h=7+i*0.5).build(f'b{i}',bm,M=T(9+i*0.7,1+(i%2)*0.8,0))
rk=M.stone('JN_Rock',color='#6f7470',brick=None,wet=0.5,moss=0.7)
N.rock(1,1.0).build('r1',[rk],M=T(-3,-3,0)); N.rock(2,1.3,taihu=True).build('r2',[rk],M=T(14,-2,0))
N.lotus_patch(1,30,2.5).build('lo',[M.foliage('JN_Lotus','#4f8a62',rough=0.4,tip='#8fb37a'),M.simple('JN_Stem','#3f6a3a'),M.simple('JN_Petal','#f0b7c4',0.5)],M=T(2,-5,0.02))
N.reeds(1).build('re',[M.foliage('JN_Reed','#8a8a4a')],M=T(-8,-4,0))
cam=SC.add_camera(sc,(1,-22,5),(1,0,3.5),lens=30)
t=time.time(); SC.render_still(sc, '/tmp/claude-0/s/698974172694/scratchpad/work/t_nat.png'); print('render',time.time()-t)
