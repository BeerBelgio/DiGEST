"""Native botanical routines extracted and pruned from original Study 31.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from lxml import etree as ET
from . import primitives as core, geometry as s23, leaf_math as s24, flower_form as s25, foliage as s26, stems as s30
import math

SHRINK=.865


def vecadd(a,b):return (a[0]+b[0],a[1]+b[1])


def vecsub(a,b):return (a[0]-b[0],a[1]-b[1])


def scale(a,v):return (a[0]*v,a[1]*v)


def triple_curve(a,b,pid,idx,plane,angle,kind):
    """Three cubic sections with exact C1 tangency through two offset knots."""
    dx,dy=b[0]-a[0],b[1]-a[1]
    span=math.hypot(dx,dy)
    orient=math.sin(math.radians(angle))
    seed='31peduncle' if kind=='peduncle' else '31petiole'
    sign=1 if core.rand(seed,'sign',pid,idx)>.5 else -1
    role={'back':.78,'mid':1.,'front':1.12}.get(plane,1.)
    sway=role*(4.8 + min(9.5,span*.056))
    first=(a[0]+dx*.32 + sway*(.52*sign +.45*orient),a[1]+dy*.34)
    second=(a[0]+dx*.70 + sway*(-.43*sign +.68*orient),a[1]+dy*.69)
    v0=(dx*.125 +sway*.20*sign,dy*.17)
    v1=(dx*.105 -sway*.13*sign,dy*.12)
    v2=(dx*.11 +sway*.18*sign,dy*.13)
    v3=(dx*.12 +sway*.11*orient,dy*.145)
    curves=(
      (a,vecadd(a,v0),vecsub(first,v1),first),
      (first,vecadd(first,v1),vecsub(second,v2),second),
      (second,vecadd(second,v2),vecsub(b,v3),b))
    return curves


def leaf_scale(p,idx):
    # Moderate average reduction; less abrupt on mature leaves.
    return SHRINK + core.jitter(.025,'31leafscale',p.pid,idx)


def leaf_rotate(p,idx,plane):
    # Per-leaf azimuth plus a gently outward canopy gesture.
    away= -1 if p.x<710 else 1
    return core.jitter(8.5,'31leafrotate',p.pid,idx)+away*(3.5 if plane!='back' else 1.3)


def flower_rotate(p):
    return core.jitter(9.,'31flowerrotate',p.pid)


def create_fine_roots(root,records,plants):
    """Sparse native hairlets anchored to the *real* source secondary roots.

    Conserves all parent curves and every pre-existing child attachment.
    Hairlets are not synthetic events and do not represent new metric units.
    """
    parent_group=root.xpath('.//*[local-name()="g" and @id="native-roots"]')
    assert len(parent_group)==1
    parent_group=parent_group[0]
    byid={p.pid:p for p in plants}
    new=[]
    for q in records['roots']:
        if q['level']!=1:continue
        p=byid[q['origin']]
        if p.age<=1.5:continue
        # Not a new evenly spaced comb: seeded sparse subset of existing secondaries.
        if core.rand('31hairgate',q['id'])>.24:continue
        t=.37+.35*core.rand('31hairpos',q['id'])
        a=s23.point_on(q['segments'],t)
        tx,ty=s23.tangent_on(q['segments'],t)
        mag=math.hypot(tx,ty) or 1.0;tx/=mag;ty/=mag
        side=1 if core.rand('31hairside',q['id'])>.5 else -1
        nx,ny=-ty*side,tx*side
        length=8+9.5*core.rand('31hairlength',q['id'])
        end=(core.clamp(a[0]+tx*length*.55+nx*length*.63,393,1180),
             core.clamp(a[1]+max(2.4,ty*length*.52)+ny*length*.12,353,522))
        curve=(a,(a[0]+tx*length*.12+nx*length*.18,a[1]+max(2,length*.16)),
                (end[0]-tx*length*.25+nx*length*.10,end[1]-length*.22),end)
        rid='s31-hair-'+q['id']
        core.make('path',parent_group,id=rid,d=s23.tapered_outline((curve,),.56,steps=9,profile='root',phase=core.rand('31phase',rid)*2*math.pi),
          fill=core.MID,opacity='.52',data_origin=p.pid,data_study31_hair=rid,
          data_parent_branch=q['id'],data_hair_attachment_t=core.fmt(t))
        new.append(dict(pid=p.pid,id=rid,parent=q['id'],attachment_t=t,start=a,curve=curve))
    return new
