import sys, time, math; sys.path.insert(0,'.')
import bpy, numpy as np
from jn import scene as SC, mats as M, arch as A
from jn.core import *
from jn.core import S
sc=SC.reset(); SC.setup_render(sc, 960, 540, spp=16, mb=False)
which=sys.argv[-1]
AM=SC.arch_mats()
g=MB(); g.box((0,0,-0.05),(200,200,0.1)); g.build('ground',[M.stone('JN_Pave',color='#70746f',brick=(0.6,0.3),axis='xy')])
SC.add_sun(sc, energy=1.2)
if which=='a':
    mb,_=A.hall(7,5,2,roof='gable',seed=1); mb.build('h1',AM,M=T(-9,0,0))
    mb,_=A.hall(8,6,2,roof='hip',seed=2); mb.build('h2',AM,M=T(1,0,0))
    mb,_=A.hall(5,4.5,1,roof='gable',seed=3); mb.build('h3',AM,M=T(10,0,0)@RZ(math.pi/2))
    A.pavilion().build('pav',AM,M=T(17,-2,0))
    cam=SC.add_camera(sc,(4,-24,7),(3,0,3.2),lens=32)
elif which=='b':
    A.stone_pagoda().build('sp',[M.stone('JN_StonePag',color='#8a8d86',brick=None,wet=0.7,moss=0.5),M.glow('JN_Candle','#ffb060',14.0),AM[5]],M=T(-5,-6,1.2))
    mb,_=A.leifeng(); mb.build('lf',AM,M=T(8,8,0))
    A.baochu().build('bc',AM,M=T(-8,6,0))
    A.arch_bridge().build('br',SC.bridge_mats(),M=T(-2,-3,-1.0)@RZ(0.5))
    cam=SC.add_camera(sc,(-6,-22,5),(0,0,4),lens=28)
elif which=='c':
    A.wall(10,3.0,windows=3).build('w',AM,M=T(-4,3,0))
    A.moon_gate_wall().build('mg',AM,M=T(7,3,0))
    A.boat().build('bt',[M.wood('JN_Boat','#2a1c12','#4a3420',scale=3),M.simple('JN_Peng','#14110f',0.8),M.simple('JN_Cloth','#3c4a52',0.8)],M=T(-3,-3,0.2))
    A.figure().build('fg',[M.simple('JN_Robe','#39505a',0.85),M.simple('JN_Skin','#c9a182',0.6),M.simple('JN_Umb','#a8742c',0.6)],M=T(2,-2,0))
    mb,_,_=A.tea_set(); mb.build('tea',[M.celadon(),M.tea_liquid(),M.wood('JN_Tray','#1c100a','#3a2216',scale=8)],M=T(4.5,-4,0.0)@S(4))
    w=MB(); A.lattice_rect(w,1.3,2.4,T(0,0,1.3),pattern='fret',cell=0.2); w.build('lat',AM,M=T(7.5,-3,0))
    cam=SC.add_camera(sc,(2,-15,3.2),(2,0,1.4),lens=32)
t=time.time(); SC.render_still(sc, f'/tmp/claude-0/s/698974172694/scratchpad/work/t_arch_{which}.png'); print('render',time.time()-t)
