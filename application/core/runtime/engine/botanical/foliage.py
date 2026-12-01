"""Native botanical routines extracted and pruned from original Study 26.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from dataclasses import replace
from . import primitives as core, crowns as s21, geometry as s23, flower_form as s25, leaf_math as s24
import math

TITLE="BeerBelgio's Digital EcoSystem — Spathiphyllum"


BROWN_DARK='#76583F'


BROWN_MAIN='#987354'


BROWN_LIGHT='#B18D6C'


BROWN_SOFT='#C3A084'


CROWN_HEIGHT=1.30


CROWN_WIDTH=.94


PETIOLE_FACTOR=1.17


LEAF_DROP=18.0


TITLE_SAFE=77.0


FLOWER_GAP=14.0


TITLE_FONT_SIZE=46.0


def crown26(p):
    c=s25.crown25(p)
    return replace(c,height=c.height*CROWN_HEIGHT,half_width=c.half_width*CROWN_WIDTH,
                   root_spread=c.root_spread*CROWN_WIDTH)


def trait26(p,idx,plane):
    trait=core.leaf_morph(p,idx,plane)
    if p.age>1.4 and idx%3==1:
        steer=1 if p.x<760 else -1
        trait['bx']=core.clamp(trait['bx']+steer*(8+8*p.vigor()),415,1153)
        trait['angle']=core.clamp(trait['angle']+steer*7,-67,67)
    # A moderate lower canopy that does not shift age/leaf-size mapping.
    drop=LEAF_DROP*(.79+.28*core.rand('26drop',p.pid,idx))
    trait['by']=min(332.,trait['by']+drop)
    return trait


def leaf26(root,defs,layers,p,idx,plane,records,c):
    trait=trait26(p,idx,plane)
    core.generate_leaf(root,defs,layers,p,idx,plane,trait,records)
    leaf=records['leaves'][-1]
    stem=layers['native-stems-'+plane][-1]
    a=s21.basal_point(p,c,'petiole',idx,p.nleaves())
    b=leaf['base'];dx=b[0]-a[0];dy=b[1]-a[1]
    angle=math.radians(trait['angle']);role={'back':-.33,'mid':0.,'front':.38}[plane]
    weight=(trait['W']/20.)*(.6+.6*p.vigor())
    splay=core.jitter(8,'22splay',p.pid,idx)+math.sin(angle)*9
    c1=(a[0]+dx*.14+splay*.24,a[1]+dy*.26)
    side=core.jitter(6,'22side',p.pid,idx)+math.sin(angle)*12*weight+role*7
    mid=(a[0]+dx*.54+side,a[1]+dy*.54+max(-3.,3.5*weight))
    mv=(dx*.24+math.sin(angle)*4,dy*.26)
    c2=(mid[0]-mv[0]*.5,mid[1]-mv[1]*.5)
    c3=(mid[0]+mv[0]*.5,mid[1]+mv[1]*.5)
    tip_vec=(math.sin(angle),-math.cos(angle))
    endlen=core.clamp(math.hypot(dx,dy)*.19,10,34)
    c4=(b[0]-tip_vec[0]*endlen,b[1]-tip_vec[1]*endlen)
    curves=((a,c1,c2,mid),(mid,c3,c4,b))
    factor={'back':.80,'mid':.94,'front':1.08}[plane]
    width=c.petiole_width*factor*(.84+.22*core.rand('22stem',p.pid,idx))*s25.PETIOLE_WIDTH*PETIOLE_FACTOR
    stem.set('d',s23.tapered_outline(curves,width,steps=21,profile='petiole'))
    stem.set('fill',core.DARK if plane!='back' else core.MID)
    stem.set('stroke','none')
    stem.attrib.pop('stroke-width',None);stem.attrib.pop('stroke-linecap',None)
    stem.set('data-start',f'{core.fmt(a[0])},{core.fmt(a[1])}')
    stem.set('data-end',f'{core.fmt(b[0])},{core.fmt(b[1])}')
    stem.set('data-attachment',f'n26-collar-{p.pid}')
    stem.set('data-petiole-width',core.fmt(width))
    stem.set('data-petiole-profile','study26-thicker-unchanged-taper')
    leaf.update(petiole_anchor=a,petiole_width=width,petiole_cubics=curves,
        petiole_effective_base_width=width*.97,petiole_effective_tip_width=width*.74,
        global_top=global_top_of_leaf(trait))
    records['petiole_anchors'].append(dict(pid=p.pid,idx=idx,at=a,base=b,width=width,cubics=curves,
        effective_base_width=width*.97,effective_tip_width=width*.74,plane=plane))


def global_top_of_leaf(trait):
    # Study24 already handles the asymmetrical, rotated leaf silhouette.
    return s24.leaf_global_min_y(trait)


def bloom26(layers,p,records,c,own_tops):
    if p.age<1:return
    s25.flower25(layers,p,records,c,own_tops)
    flower=records['flowers'][-1]
    assert flower['visual_top']>=s25.TITLE_SAFE_Y-1e-4
    # Slightly stronger flowering stem for balance with thicker petioles.
    layers['native-peduncles'][-1].set('stroke-width',core.fmt((1.35+1.35*c.vigor)*1.32))


def retitle26(root,n):
    s23.full_title(root,n)
    elems=root.xpath('.//*[local-name()="text" and @data-title-layout="single-line-full-width"]')
    assert len(elems)==1
    h=elems[0];h.text=TITLE;h.set('font-size',core.fmt(TITLE_FONT_SIZE))
    h.set('letter-spacing','0.12');h.set('x','38');h.set('y','53')
    for el in root.xpath('.//*[local-name()="text"]'):
        if el.text and el.text.startswith('STUDY 23 /'):
            el.text=el.text.replace('STUDY 23 /','STUDY 26 /')
        if el.text and el.text.startswith('23 / N='):
            el.text=el.text.replace('23 / N=','26 / N=')
