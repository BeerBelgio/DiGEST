"""Native botanical routines extracted and pruned from original Study 28.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from . import primitives as core, crowns as s21, geometry as s23, foliage as s26
import math

def fmt(x): return core.fmt(x)


def root_start28(p,c,k):
    """Stable uneven root primordia within the same 3D-ish basal sheath envelope.

    Mature roots originate at slightly different depths and lateral offsets;
    young systems keep the proven Study27 root anchors unchanged.
    """
    if p.age<=1.5:
        return s21.basal_point(p,c,'root',k,3)
    u=(-1.0,0.0,1.0)[k]
    x=p.x+c.root_spread*u*(.82+.17*core.rand('28spread',p.pid,k)) \
      +core.jitter(c.half_width*.115,'28attachmentx',p.pid,k)
    y=p.y+c.height*(.11+.20*core.rand('28attachmenty',p.pid,k))
    return (x,y)


def mature_root28(layers,p,records,c):
    """Three softly undulating connected cubic segments per mature primary.

    Branches are re-generated on the *actual* parent centerline. Young roots
    are inherited from Study23 without geometric rework.
    """
    if p.age<=1.5:
        s23.root23(layers,p,records,c)
        return
    parent=core.make('g',layers['native-roots'],data_origin=p.pid,
       data_root_age_synthetic=p.age,
       data_world_anchor=f'{fmt(p.x)},{fmt(p.y)}',
       data_crown_half_width=fmt(c.half_width),
       data_primary_geometry='three-connected-organic-beziers')
    depth=28+129*(1-math.exp(-p.age/5.0))
    for k in range(3):
        start=root_start28(p,c,k)
        direction=(-1,0,1)[k]
        full_sweep=direction*(.30+.13*core.rand('27sweep',p.pid,k))*depth + .11*depth*core.jitter(1,'27drift',p.pid,k)
        ey=min(518,start[1]+depth*(.73+.19*core.rand('23endlen',p.pid,k)))
        end=(core.clamp(start[0]+full_sweep+core.jitter(11,'27endx',p.pid,k),399,1176),ey)
        span=ey-start[1]
        # Irregular internal bends, unlike straight sectors; one may reverse
        # lateral direction. Smooth tangents avoid mechanical kinks.
        b1=(core.clamp(start[0]+full_sweep*.25+core.jitter(12+7*p.vigor(),'27bend1',p.pid,k),393,1180),start[1]+span*.31)
        b2=(core.clamp(start[0]+full_sweep*.66+core.jitter(16+8*p.vigor(),'27bend2',p.pid,k),393,1180),start[1]+span*.68)
        v1=(full_sweep*.13+core.jitter(6,'27v1',p.pid,k),span*.115)
        v2=(full_sweep*.09+core.jitter(7,'27v2',p.pid,k),span*.11)
        a=(start,
           (start[0]+(-1,0,1)[k]*span*.072+core.jitter(5,'28firstbend',p.pid,k),start[1]+span*(.075+.043*core.rand('28forward',p.pid,k))),
           (b1[0]-v1[0],b1[1]-v1[1]),b1)
        b=(b1,(b1[0]+v1[0],b1[1]+v1[1]),(b2[0]-v2[0],b2[1]-v2[1]),b2)
        c3=(b2,(b2[0]+v2[0],b2[1]+v2[1]),
            (end[0]+core.jitter(11,'27endctrl',p.pid,k),end[1]-span*.15),end)
        segs=(a,b,c3)
        width=c.root_width*(.89+.19*core.rand('23thick',p.pid,k))
        parent_id,_=s23.root_branch(parent,p,segs,0,k,None,records,width)
        count=3+round(4.8*p.vigor())
        ts=sorted(core.clamp(.15+.71*(j+.48+core.jitter(.23,'23ts',p.pid,k,j))/count,.15,.88) for j in range(count))
        for j,t in enumerate(ts):
            q0=s23.point_on(segs,t)
            tx,ty=s23.tangent_on(segs,t);mag=math.hypot(tx,ty) or 1;tx/=mag;ty/=mag
            nx,ny=-ty,tx
            sign=(-1 if (j+k)%2 else 1)*(-1 if core.rand('23flip',p.pid,k,j)<.3 else 1)
            length=(11+36*p.vigor())*(.56+.67*core.rand('23sl',p.pid,k,j))
            cross=sign*length*(.36+.46*core.rand('23cross',p.pid,k,j))
            ahead=length*(.38+.28*core.rand('23forward',p.pid,k,j))
            q1=(core.clamp(q0[0]+tx*ahead+nx*cross,393,1180),
                core.clamp(q0[1]+max(4,ty*ahead+ny*cross)+core.jitter(5,'23yd',p.pid,k,j),353,519))
            sc=(q0,(q0[0]+tx*length*.18+nx*cross*.19,q0[1]+max(2,length*.15)),
                (q1[0]-tx*length*.17+nx*cross*.10,q1[1]-length*.15),q1)
            child_id,_=s23.root_branch(parent,p,(sc,),1,k*100+j,parent_id,records,
                 width=max(.75,width*.40*(.85+.25*core.rand('23w1',p.pid,k,j))),attach_t=t)
            num=1+round(2.7*p.vigor())
            for z in range(num):
                u=core.clamp(.27+.61*(z+.4+core.jitter(.16,'23ut',p.pid,k,j,z))/num,.23,.91)
                r0=s23.point_on((sc,),u)
                dx,dy=s23.tangent_on((sc,),u);nm=math.hypot(dx,dy) or 1;dx/=nm;dy/=nm
                side2=(-1 if (z+j+k)%2 else 1)
                ll=(6+17*p.vigor())*(.6+.54*core.rand('23ll',p.pid,k,j,z))
                ox,oy=-dy*side2,dx*side2
                dest=(core.clamp(r0[0]+ox*ll*.67+dx*ll*.34,392,1181),
                      core.clamp(r0[1]+max(3,abs(dy)*ll*.5)+oy*ll*.16,353,519))
                tc=(r0,(r0[0]+dx*ll*.18+ox*ll*.17,r0[1]+ll*.14),
                    (dest[0]-dx*ll*.18+ox*ll*.04,dest[1]-ll*.17),dest)
                s23.root_branch(parent,p,(tc,),2,k*1000+j*10+z,child_id,records,
                   width=max(.36,width*.16*(.8+.26*core.rand('23w2',p.pid,k,j,z))),attach_t=u)
    anchors=[r['start'] for r in records['roots'] if r['origin']==p.pid and r['level']==0]
    records['root_anchors'].append(dict(pid=p.pid,roots=anchors))
    # Slim root/leaf-sheath connecting contours, not a disconnected horizontal plug.
    for k,root_start in enumerate(anchors):
        upper=(root_start[0]+core.jitter(c.half_width*.07,'28cont',p.pid,k),root_start[1]-c.height*.23)
        drift=core.jitter(c.half_width*.13,'27rootup',p.pid,k)
        conn=(upper,(upper[0]+drift*.2,upper[1]+c.height*.12),
              (root_start[0]+drift,root_start[1]-c.height*.04),root_start)
        core.make('path',parent,d=s23.tapered_outline((conn,),c.root_width*1.20,steps=12,profile='root'),
                  fill=core.DARK,opacity='.91',data_origin=p.pid,
                  data_role='root-collar-continuation-organic')
