"""Native botanical routines extracted and pruned from original Study 22.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from . import primitives as core, crowns as s21
import math

def root22(layers,p,records,c):
    parent=core.make('g',layers['native-roots'],data_origin=p.pid,
                     data_root_age_synthetic=p.age,data_world_anchor=f'{core.fmt(p.x)},{core.fmt(p.y)}',
                     data_crown_half_width=core.fmt(c.half_width))
    depth=28+129*(1-math.exp(-p.age/5))
    for k in range(3):
        start=s21.basal_point(p,c,'root',k,3)
        # Three diverging roots, with non-identical radial expansion and curvature.
        direction=(-1.,-.15,1.)[k]
        sweep=(direction*(.24+.13*core.rand('22sweep',p.pid,k))+.17*core.jitter(1,'22rad',p.pid,k))*depth
        x2=core.clamp(p.x+sweep,405,1168)
        y2=min(518,p.y+depth*(.76+.19*core.rand('22endlen',p.pid,k)))
        # End tangent remains mostly downward; first tangent emerges naturally
        # from the actual root collar at different oblique angles.
        curve=(start,
               (start[0]+sweep*.23+core.jitter(8,'22rctrl1',p.pid,k),start[1]+depth*(.16+.04*k)),
               (start[0]+sweep*(.71+.15*core.rand('22rctrl2',p.pid,k)),p.y+depth*.64),
               (x2,y2))
        parentid=core.root_primitive(parent,p,curve,0,k,None,records)
        primary=parent[-1]
        primary.set('data-crown-attachment',f'n22-collar-{p.pid}')
        root_width=c.root_width*(.83+.22*core.rand('22rthick',p.pid,k))
        primary.set('d',core.taper_polygon(curve,root_width,steps=28))
        records['roots'][-1]['width']=root_width
        # Branch points sampled on the true parent; unequal internodes avoid
        # repetitive symmetrical 'Romanesco' vectors or straight fans.
        count=3+round(4.8*p.vigor())
        ts=sorted(core.clamp(.12+.77*(j+.47+core.jitter(.23,'22ts',p.pid,k,j))/count,.12,.88) for j in range(count))
        for j,t in enumerate(ts):
            q0=core.bezier_point(curve,t)
            tx,ty=core.cubic_tangent(curve,t);n=math.hypot(tx,ty) or 1
            tx/=n;ty/=n;normx,normy=-ty,tx
            # Side reflects orientation but isn't a mechanically alternating rule.
            sign=(-1 if j%2 else 1)*(-1 if core.rand('22flip',p.pid,k,j)<.22 else 1)
            length=(10+41*p.vigor())*(.50+.68*core.rand('22secLen',p.pid,k,j))
            across=sign*length*(.40+.38*core.rand('22across',p.pid,k,j))
            ahead=length*(.35+.34*core.rand('22ahead',p.pid,k,j))
            q1=(core.clamp(q0[0]+tx*ahead+normx*across,396,1180),
                core.clamp(q0[1]+max(5,ty*ahead+normy*across)+core.jitter(4,'22down',p.pid,k,j),353,519))
            sc=(q0,
                (q0[0]+tx*length*.19+normx*across*.21,q0[1]+max(3,ty*length*.19)),
                (q1[0]-tx*length*.17+normx*across*.18,q1[1]-max(3,length*.18)),
                q1)
            childid=core.root_primitive(parent,p,sc,1,k*10+j,parentid,records,attachment_t=t)
            if p.age>.9:
                num=1+round(2.7*p.vigor())
                for z in range(num):
                    u=core.clamp(.30+.58*(z+.4+core.jitter(.18,'22tertu',p.pid,k,j,z))/num,.23,.9)
                    v0=core.bezier_point(sc,u)
                    dx,dy=core.cubic_tangent(sc,u);nn=math.hypot(dx,dy) or 1;dx/=nn;dy/=nn
                    side=(-1 if (z+j+k)%2 else 1)
                    ll=(6+17*p.vigor())*(.60+.52*core.rand('22tiny',p.pid,k,j,z))
                    ox,oy=-dy*side,dx*side
                    e=(core.clamp(v0[0]+ox*ll*.70+dx*ll*.35,393,1181),
                       core.clamp(v0[1]+max(3.,abs(dy)*ll*.52)+oy*ll*.21,353,519))
                    tc=(v0,
                        (v0[0]+dx*ll*.18+ox*ll*.29,v0[1]+ll*.15),
                        (e[0]-dx*ll*.19+ox*ll*.08,e[1]-ll*.19),e)
                    core.root_primitive(parent,p,tc,2,k*100+j*10+z,childid,records,attachment_t=u)
    anchors=[r['start'] for r in records['roots'] if r['origin']==p.pid and r['level']==0]
    records['root_anchors'].append(dict(pid=p.pid,roots=anchors))
    # Thin, tapered continuation of the sheathing basal tissue into the roots:
    # these are *subtle* biological junctions, not pots, rings or fake bridges.
    for k,start in enumerate(anchors):
        s=(start[0],start[1]-c.height*.12)
        bend=(start[0]+core.jitter(c.half_width*.14,'22flare',p.pid,k),start[1]-1.5)
        path=(s,(s[0]*.6+bend[0]*.4,s[1]+2),bend,start)
        core.make('path',parent,d=core.taper_polygon(path,c.root_width*1.22,steps=9),fill=core.DARK,
                  opacity=.91,data_origin=p.pid,data_role='root-collar-continuation')
