"""Native botanical routines extracted and pruned from original Study 25.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from dataclasses import replace
from . import primitives as core, crowns as s21, geometry as s23
import math

CROWN_GROWTH=1.45


PETIOLE_WIDTH=1.20


TITLE_SAFE_Y=76.0


BLOOM_CLEARANCE=12.0


def crown25(p):
    old=s23.crown23(p)
    return replace(old,half_width=old.half_width*CROWN_GROWTH,
                   height=old.height*CROWN_GROWTH,
                   root_spread=old.root_spread*CROWN_GROWTH)


def spathe_local_top(p):
    """Sample real procedural spathe cubic outline after rotation, no raster guess."""
    v=p.vigor()
    L=(40+30*v)*(.85+.2*core.rand('flowerH',p.pid))
    W=L*(.32+.09*core.rand('flowerW',p.pid))
    angle=math.radians(core.jitter(25,'flowerAngle',p.pid))
    first=((0.,0.),(-W*1.15,-L*.33),(-W*.95,-L*.85),(W*.02,-L))
    second=((W*.02,-L),(W*.90,-L*.78),(W*1.25,-L*.32),(0.,0.))
    ys=[]
    for seg in (first,second):
        for j in range(121):
            t=j/120;x,y=core.bezier_point(seg,t)
            ys.append(x*math.sin(angle)+y*math.cos(angle))
    return min(ys)


def flower25(layers,p,records,c,leaf_tops):
    if p.age<1.0:return
    s21.native_flower(layers,p,records,c)
    flower=records['flowers'][-1]
    grp=layers['native-spathes'][-1]
    ped=layers['native-peduncles'][-1]
    x,old_y=flower['tip'];base=flower['peduncle_anchor']
    local_y=spathe_local_top(p)
    leaf_top=min(leaf_tops)
    # The spathe becomes higher than any leaf on its nucleus. A global title
    # clearance prevents the artistic fixture from overwriting the heading.
    target_top=max(TITLE_SAFE_Y,leaf_top-(BLOOM_CLEARANCE+4*core.rand('25apex',p.pid)))
    previous_top=old_y+local_y
    target_top=min(previous_top,target_top)
    new_y=target_top-local_y
    angle=core.jitter(25,'flowerAngle',p.pid)
    grp.set('transform',f'translate({core.fmt(x)} {core.fmt(new_y)}) rotate({core.fmt(angle)})')
    # An integrated curved peduncle, never a detached arbitrary line.
    delta_y=new_y-base[1]
    curve=(base,
       (base[0]+core.jitter(11,'25pedbase',p.pid),base[1]+delta_y*.31),
       (x+core.jitter(11,'25pedtip',p.pid),new_y-delta_y*.16),
       (x,new_y))
    ped.set('d',core.path_cubic(curve))
    ped.set('data-peduncle-start',f'{core.fmt(base[0])},{core.fmt(base[1])}')
    ped.set('data-peduncle-end',f'{core.fmt(x)},{core.fmt(new_y)}')
    ped.set('stroke-width',core.fmt((1.35+1.35*c.vigor)*1.16))
    ped.set('data-flower-hierarchy','above-own-leaves')
    flower['tip']=(x,new_y)
    flower['visual_top']=new_y+local_y
    flower['nucleus_leaf_top']=leaf_top
    flower['above_own_leaves_by']=leaf_top-flower['visual_top']
