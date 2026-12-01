"""Native botanical routines extracted and pruned from original Study 23.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from dataclasses import replace
from . import primitives as core, crowns as s21, juvenile_roots as s22
import math

TITLE="BeerBelgio's Digital EcoSystem Development Growth System"


def crown23(p):
    c=s21.crown_for(p)
    return replace(c,half_width=c.half_width*1.19+.55,
                   height=c.height*1.12+.25,root_spread=c.root_spread*1.17+.3,
                   petiole_width=c.petiole_width*1.43+.16,
                   root_width=c.root_width*1.08)


def tapered_outline(segments,width,steps=18,profile='petiole',phase=0.0):
    """Smooth centerline-based filled vector silhouette; no constant-width sticks."""
    pts=[];tans=[]
    for seg in segments:
        for i in range(steps+1):
            if pts and i==0:continue
            t=i/steps
            pts.append(core.bezier_point(seg,t));tans.append(core.cubic_tangent(seg,t))
    left=[];right=[]
    count=len(pts)
    for i,(pt,vel) in enumerate(zip(pts,tans)):
        t=i/(count-1)
        mod=(.97-.23*t+.035*math.sin(math.pi*t)) if profile=='petiole' else max(.055,(1-t)**.70)*(1+.075*math.sin(3.7*math.pi*t+phase))
        rad=max(.20 if profile=='petiole' else .06,width*mod*.5)
        mag=math.hypot(*vel) or 1.0;nx,ny=-vel[1]/mag,vel[0]/mag
        left.append((pt[0]+nx*rad,pt[1]+ny*rad));right.append((pt[0]-nx*rad,pt[1]-ny*rad))
    return ('M '+' L '.join(f'{core.fmt(x)} {core.fmt(y)}' for x,y in left+right[::-1])+' Z')


def point_on(segs,t):
    t=core.clamp(t,0,1)
    slot=min(len(segs)-1,int(t*len(segs)))
    tt=t*len(segs)-slot
    return core.bezier_point(segs[slot],tt)


def tangent_on(segs,t):
    t=core.clamp(t,0,1)
    slot=min(len(segs)-1,int(t*len(segs)))
    tt=t*len(segs)-slot
    return core.cubic_tangent(segs[slot],tt)


def root_branch(parent,p,segs,level,k,parent_id,records,width,attach_t=None):
    rid=f'root-{p.pid}-{level}-{k}'
    path=core.make('path',parent,d=tapered_outline(segs,width,steps=21 if level==0 else 12,
             profile='root',phase=core.rand('23phase',p.pid,level,k)*math.pi*2),
             fill=core.DARK if level<2 else core.MID,
             opacity='.92' if level==0 else '.73' if level==1 else '.58',
             data_origin=p.pid,data_branch=rid,
             data_parent_branch=parent_id or 'nucleus',
             data_branch_start=f'{core.fmt(segs[0][0][0])},{core.fmt(segs[0][0][1])}',
             data_root_segments=len(segs))
    records['roots'].append(dict(origin=p.pid,id=rid,parent=parent_id,level=level,
                    start=segs[0][0],end=segs[-1][-1],segments=segs,
                    attachment_t=attach_t,width=width))
    return rid,path


def root23(layers,p,records,c):
    # Young systems retain Study22's well-liked shorter, lighter root shapes.
    if p.age<=1.5:
        s22.root22(layers,p,records,c)
        for rec in records['roots']:
            if rec['origin']==p.pid:rec['segments']=(rec['curve'],)
        return
    parent=core.make('g',layers['native-roots'],data_origin=p.pid,
                data_root_age_synthetic=p.age,
                data_world_anchor=f'{core.fmt(p.x)},{core.fmt(p.y)}',
                data_crown_half_width=core.fmt(c.half_width),
                data_primary_geometry='two-connected-beziers')
    depth=28+129*(1-math.exp(-p.age/5.0))
    for k in range(3):
        start=s21.basal_point(p,c,'root',k,3)
        side=(-1,0,1)[k]
        sweep=side*(.29+.12*core.rand('23sweep',p.pid,k))*depth + .12*depth*core.jitter(1,'23drift',p.pid,k)
        end=(core.clamp(start[0]+sweep+core.jitter(11,'23e',p.pid,k),401,1174),
             min(518,start[1]+depth*(.73+.19*core.rand('23endlen',p.pid,k))))
        # First half wanders around the collar; the second bends back towards
        # the terminal tangent. Children are sampled on these same new curves.
        lateral=core.jitter(14+6*p.vigor(),'23lateral',p.pid,k)
        join=(start[0]+sweep*.43+lateral,start[1]+(end[1]-start[1])*(.44+.05*core.rand('23join',p.pid,k)))
        vec=(sweep*.11+core.jitter(5,'23v',p.pid,k),(end[1]-start[1])*.105)
        first=(start,(start[0]+sweep*.12+core.jitter(7,'23c1',p.pid,k),start[1]+depth*.13),
               (join[0]-vec[0],join[1]-vec[1]),join)
        second=(join,(join[0]+vec[0],join[1]+vec[1]),
                (end[0]+core.jitter(13,'23c2',p.pid,k),end[1]-depth*.14),end)
        segs=(first,second)
        root_width=c.root_width*(.89+.19*core.rand('23thick',p.pid,k))
        parent_id,_=root_branch(parent,p,segs,0,k,None,records,root_width)
        count=3+round(4.8*p.vigor())
        ts=sorted(core.clamp(.15+.71*(j+.48+core.jitter(.23,'23ts',p.pid,k,j))/count,.15,.88) for j in range(count))
        for j,t in enumerate(ts):
            q0=point_on(segs,t)
            tx,ty=tangent_on(segs,t);mag=math.hypot(tx,ty) or 1;tx/=mag;ty/=mag
            nx,ny=-ty,tx
            sign=(-1 if (j+k)%2 else 1)*(-1 if core.rand('23flip',p.pid,k,j)<.3 else 1)
            length=(11+36*p.vigor())*(.56+.67*core.rand('23sl',p.pid,k,j))
            cross=sign*length*(.36+.46*core.rand('23cross',p.pid,k,j))
            ahead=length*(.38+.28*core.rand('23forward',p.pid,k,j))
            q1=(core.clamp(q0[0]+tx*ahead+nx*cross,393,1180),
                core.clamp(q0[1]+max(4,ty*ahead+ny*cross)+core.jitter(5,'23yd',p.pid,k,j),353,519))
            # Secondary initial direction follows parent, then turns naturally.
            sc=(q0,(q0[0]+tx*length*.18+nx*cross*.19,q0[1]+max(2,length*.15)),
                   (q1[0]-tx*length*.17+nx*cross*.10,q1[1]-length*.15),q1)
            child_id,_=root_branch(parent,p,(sc,),1,k*100+j,parent_id,records,
                 width=max(.75,root_width*.40*(.85+.25*core.rand('23w1',p.pid,k,j))),attach_t=t)
            num=1+round(2.7*p.vigor())
            for z in range(num):
                u=core.clamp(.27+.61*(z+.4+core.jitter(.16,'23ut',p.pid,k,j,z))/num,.23,.91)
                r0=point_on((sc,),u)
                dx,dy=tangent_on((sc,),u);nm=math.hypot(dx,dy) or 1;dx/=nm;dy/=nm
                side2=(-1 if (z+j+k)%2 else 1)
                ll=(6+17*p.vigor())*(.6+.54*core.rand('23ll',p.pid,k,j,z))
                ox,oy=-dy*side2,dx*side2
                e=(core.clamp(r0[0]+ox*ll*.67+dx*ll*.34,392,1181),
                   core.clamp(r0[1]+max(3,abs(dy)*ll*.5)+oy*ll*.16,353,519))
                tc=(r0,(r0[0]+dx*ll*.18+ox*ll*.17,r0[1]+ll*.14),
                    (e[0]-dx*ll*.18+ox*ll*.04,e[1]-ll*.17),e)
                root_branch(parent,p,(tc,),2,k*1000+j*10+z,child_id,records,
                    width=max(.36,root_width*.16*(.8+.26*core.rand('23w2',p.pid,k,j,z))),attach_t=u)
    anchors=[r['start'] for r in records['roots'] if r['origin']==p.pid and r['level']==0]
    records['root_anchors'].append(dict(pid=p.pid,roots=anchors))
    for k,start in enumerate(anchors):
        upper=(start[0],start[1]-c.height*.13)
        bend=(start[0]+core.jitter(c.half_width*.12,'23flare',p.pid,k),start[1]-1.4)
        cont=(upper,(upper[0]*.6+bend[0]*.4,upper[1]+2),bend,start)
        core.make('path',parent,d=tapered_outline((cont,),c.root_width*1.15,steps=10,profile='root'),
              fill=core.DARK,opacity=.92,data_origin=p.pid,data_role='root-collar-continuation')


def full_title(root,n):
    labels=root.xpath('.//*[local-name()="text"]')
    matches=[e for e in labels if (e.text or '')=="BeerBelgio's Digital EcoSystem"]
    second=[e for e in labels if (e.text or '')=='Development Growth System']
    assert len(matches)==len(second)==1
    e=matches[0];e.text=TITLE
    e.set('font-size','37.3');e.set('font-weight','700');e.set('letter-spacing','0.15')
    e.set('x','38');e.set('y','53');e.set('data-title-layout','single-line-full-width')
    second[0].getparent().remove(second[0])
    for el in labels:
        if el.text and el.text.startswith('STUDY 20 /'):el.text=el.text.replace('STUDY 20 /','STUDY 23 /')
        if el.text and el.text.startswith('20 / N='):el.text=el.text.replace('20 / N=','23 / N=')
