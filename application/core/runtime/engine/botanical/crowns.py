"""Native botanical routines extracted and pruned from original Study 21.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from dataclasses import dataclass
from . import primitives as core
import math

@dataclass(frozen=True)
class Crown:
    pid:int; age:float; cx:float; cy:float; vigor:float
    half_width:float; height:float; root_spread:float
    petiole_width:float; root_width:float


def crown_for(p:core.Plant):
    # Two different growth constants prevent a sudden spurt at the 3-month boundary.
    mature=1-math.exp(-p.age/3.8)
    width=3.6+10.7*(1-math.exp(-p.age/4.2))
    height=5.4+13.2*(1-math.exp(-p.age/4.7))
    return Crown(p.pid,p.age,p.x,p.y,mature,width,height,width*.76,
                 1.0+1.35*mature,1.8+1.65*mature)


def basal_point(p,c,role,index,count):
    # Every module begins within its *real* common nucleus envelope, not at a
    # detached geometric coordinate. Distinct attachments are biologically more
    # plausible for a tuft-forming Spathiphyllum than a wooden central trunk.
    if role=='petiole':
        u=(-1+2*(index+.5)/count)
        dx=c.half_width*(.67*u)+core.jitter(c.half_width*.12,'21pet',p.pid,index)
        y=p.y-c.height*(.43+.19*core.rand('21py',p.pid,index))
    elif role=='root':
        u=(-1,0,1)[index]
        dx=c.root_spread*u + core.jitter(c.root_spread*.14,'21rx',p.pid,index)
        y=p.y + c.height*(.12+.06*core.rand('21ry',p.pid,index))
    elif role=='flower':
        dx=core.jitter(c.half_width*.28,'21fl',p.pid)
        y=p.y-c.height*.68
    else:raise ValueError(role)
    return (p.x+dx,y)


def native_flower(layers,p,records,crown):
    if p.age<1.0:return
    core.generate_flower(layers,p,records)
    # New peduncle start is within basal sheath, using same real origin geometry.
    ped=layers['native-peduncles'][-1]
    start=basal_point(p,crown,'flower',0,1)
    end=records['flowers'][-1]['tip']
    curve=(start,(start[0]+core.jitter(12,'21fbend',p.pid),start[1]-48),
                 (end[0]+core.jitter(15,'21fupper',p.pid),end[1]+22),end)
    ped.set('d',core.path_cubic(curve))
    ped.set('data-peduncle-start',f'{core.fmt(start[0])},{core.fmt(start[1])}')
    ped.set('data-origin-attachment',f'n21-collar-{p.pid}')
    ped.set('stroke-width',core.fmt(1.35+1.35*crown.vigor))
    records['flowers'][-1]['peduncle_anchor']=start
