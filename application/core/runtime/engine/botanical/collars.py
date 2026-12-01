"""Native botanical routines extracted and pruned from original Study 29.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from shapely.geometry import Point,Polygon,LineString
from shapely.ops import unary_union
from . import primitives as core, geometry as s23, foliage as s26, roots as s28
from ..parameters import DEFAULT
import math

def f(n): return core.fmt(n)


def collar_profile(pid: int, variation: float = 0.0):
    """Identity profile at zero; deterministic per-origin shape variation at one.

    Crucial: the zero setting must preserve the Studio 32 SVG byte-for-byte.
    No SVG assets or raster intermediate files are used.
    """
    if variation == 0:
        return dict(width=1.0,height=1.0,offset=0.0,flare=1.0,sleeve=1.0)
    def blend(old, new):
        return old + (new-old)*variation
    return {
        'width': blend(1.0, 0.92 + 0.16 * core.rand('33collarWidth', pid)),
        'height': blend(1.0, 0.90 + 0.18 * core.rand('33collarHeight', pid)),
        'offset': blend(0.0, core.jitter(0.045, '33collarOffset', pid)),
        'flare': blend(1.0, 0.88 + 0.22 * core.rand('33collarFlare', pid)),
        'sleeve': blend(1.0, 0.90 + 0.18 * core.rand('33collarSleeve', pid)),
    }


def curve(a,b,c,d,steps=11):
    return [core.bezier_point((a,b,c,d),i/steps) for i in range(steps+1)]


def source_body_polygon(p,c,style=DEFAULT):
    """Continuous off-centre rhizome silhouette with non-horizontal lower contour."""
    profile=collar_profile(p.pid,style.collar_variation)
    x,y=p.x,p.y;w,h=c.half_width*profile['width'],c.height*profile['height']
    x=x+w*profile['offset']
    q=lambda v: core.jitter(v,'29body',p.pid)
    top=(x-w*(.12+q(.025)),y-h*(1.00+.04*core.rand('29top',p.pid)))
    l=(x-w*(.47+.035*core.rand('29l',p.pid)),y+h*.08)
    mid=(x+w*.065,y+h*(.41+.045*core.rand('29mid',p.pid)))
    r=(x+w*(.41+.04*core.rand('29r',p.pid)),y+h*.045)
    points=[]
    for a,b,c2,d in [
        (top,(x-w*.42,y-h*.88),(x-w*.77,y-h*.35),l),
        (l,(x-w*.53,y+h*.31),(x-w*.14,y+h*.37),mid),
        (mid,(x+w*.25,y+h*.38),(x+w*.44,y+h*.22),r),
        (r,(x+w*.73,y-h*.27),(x+w*.20,y-h*.88),top),
    ]:
        points+=curve(a,b,c2,d,13)[:-1]
    return Polygon(points).buffer(0)


def sleeve_polygon(p,c,start,segments,k,style=DEFAULT):
    """Root neck follows actual primary geometry, not an independently guessed path."""
    profile=collar_profile(p.pid,style.collar_variation)
    x,y=p.x,p.y;w,h=c.half_width*profile['width'],c.height*profile['height']
    x=x+w*profile['offset']
    above=(x+(start[0]-x)*(.56+.08*core.rand('29above',p.pid,k)), y-h*(.29+.11*core.rand('29ay',p.pid,k)))
    mid=((above[0]+start[0])*.5+core.jitter(w*.06,'29neck',p.pid,k), y-h*.035)
    samples=[above,mid,start]
    fraction=.125 if p.age>1.5 else .16
    samples += [s23.point_on(segments,fraction*j/11) for j in range(1,12)]
    # Smooth connected variable-radius spline whose root-side width closes down
    # to the *actual* primary root thickness, not to a decorative flat cap.
    pts=[]; left=[]; right=[]
    for i,(px,py) in enumerate(samples):
        t=i/(len(samples)-1)
        bef=samples[max(0,i-1)]; aft=samples[min(len(samples)-1,i+1)]
        vx,vy=aft[0]-bef[0],aft[1]-bef[1]; mag=math.hypot(vx,vy) or 1.
        nx,ny=-vy/mag,vx/mag
        primary_w=c.root_width*(.89+.19*core.rand('23thick',p.pid,k))
        # Starts inside the central body's wider region and tapers gradually.
        radius=(w*(.185+.04*core.rand('29radius',p.pid,k))*profile['sleeve'])*(1-t)**1.25 + (primary_w*.44)*t
        radius*=1+.075*math.sin(math.pi*t*(1.13+k*.18))
        left.append((px+nx*radius,py+ny*radius)); right.append((px-nx*radius,py-ny*radius))
    poly=Polygon(left+right[::-1]).buffer(0)
    return poly,samples[-1]


def svg_polygon(poly):
    """Smooth SVG path from the outline of a *single merged* polygon."""
    if poly.geom_type!='Polygon':
        poly=max(poly.geoms,key=lambda g:g.area)
    poly=poly.simplify(.35,preserve_topology=True)
    pts=list(poly.exterior.coords)[:-1]
    # Quadratic midpoint smoothing is locally bounded and avoids jagged joined buffers.
    if len(pts)<5:
        return 'M '+' L '.join(f'{f(x)} {f(y)}' for x,y in pts)+' Z'
    starts=[((pts[i][0]+pts[(i+1)%len(pts)][0])/2,(pts[i][1]+pts[(i+1)%len(pts)][1])/2) for i in range(len(pts))]
    chunks=[f'M {f(starts[-1][0])} {f(starts[-1][1])}']
    for pt,m in zip(pts,starts): chunks.append(f'Q {f(pt[0])} {f(pt[1])} {f(m[0])} {f(m[1])}')
    return ' '.join(chunks)+' Z'


def sheath_facet(layers,p,c,parent,k,n,style=DEFAULT):
    """Irregular sheath folds, not n duplicated spear-shaped blades."""
    profile=collar_profile(p.pid,style.collar_variation)
    x,y=p.x,p.y;w,h=c.half_width*profile['width'],c.height*profile['height']
    x=x+w*profile['offset']
    # Different functional roles: broad internal face, asymmetric side wrap,
    # only occasional rear ridge. Per-nucleus deterministic variations.
    role_sets=(
        [(-.23,.40,.88),(.16,.43,.73),(-.51,.24,.55),(.53,.21,.62)],
        [(-.27,.36,.92),(.22,.46,.70),(-.46,.27,.58),(.48,.24,.64)],
        [(-.18,.44,.84),(.12,.40,.77),(-.56,.21,.51),(.58,.20,.60)],
    )
    roles=role_sets[p.pid % len(role_sets)] if style.collar_variation else role_sets[0]
    offset,spread,height=roles[k]
    spread*=profile['flare']
    angle=core.jitter(.16,'29angle',p.pid,k)
    cx=x+w*(offset+angle*.22)
    top=(cx+core.jitter(w*.13,'29tpx',p.pid,k), y-h*(height+.11*core.rand('29height',p.pid,k)))
    base=(cx+core.jitter(w*.08,'29base',p.pid,k),y+h*(.08+.24*core.rand('29bheight',p.pid,k)))
    width=w*(spread+core.jitter(.045,'29width',p.pid,k))
    l=(base[0]-width*(.62+.17*core.rand('29ll',p.pid,k)),base[1]-h*.05)
    r=(base[0]+width*(.68+.16*core.rand('29rr',p.pid,k)),base[1]+h*.065)
    path=(f'M {f(l[0])} {f(l[1])} '
          f'C {f(cx-width*1.15)} {f(y-h*.33)} {f(top[0]-width*.62)} {f(top[1]+h*.20)} {f(top[0])} {f(top[1])} '
          f'C {f(top[0]+width*.70)} {f(top[1]+h*.17)} {f(cx+width*1.06)} {f(y-h*.19)} {f(r[0])} {f(r[1])} '
          f'Q {f(base[0]+width*.13)} {f(base[1]+h*.13)} {f(l[0])} {f(l[1])} Z')
    palette=[s26.BROWN_LIGHT,s26.BROWN_MAIN,s26.BROWN_SOFT,s26.BROWN_DARK]
    fill=palette[(k+p.pid%3)%len(palette)] if p.age>=1.1 else (core.MID,s26.BROWN_MAIN,core.DARK)[k%3]
    core.make('path',parent,d=path,fill=fill,stroke=s26.BROWN_DARK,stroke_width='.24',
              opacity='.93',data_origin=p.pid,data_crown_role='asymmetric-sheath-facet',
              data_facet_role=('wide-center','side-wrap','back-ridge','outer-wrap')[k])
    # Sparse curved internal longitudinal fibre. No repeated symmetrical strokes.
    if k<2 or core.rand('29fiber',p.pid,k)>.6:
        fiber=(f'M {f(top[0])} {f(top[1]+h*.11)} C {f(top[0]+width*.18)} {f(y-h*.42)} '
               f'{f(base[0]-width*.14)} {f(y-h*.06)} {f(base[0])} {f(y+h*.06)}')
        core.make('path',parent,d=fiber,fill='none',stroke=s26.BROWN_DARK,stroke_width='.34',
                  opacity='.34',data_origin=p.pid,data_crown_role='nonperiodic-fiber')


def unified_collar29(layers,p,c,records,style=DEFAULT):
    """One merged anatomical volume + uneven broad sheath faces.

    Critically, the united contour is constructed from the *actual* source root
    curves. Its root flares and collar are one filled silhouette, not three
    bolted-on triangular extensions.
    """
    rs=[q for q in records['roots'] if q['origin']==p.pid and q['level']==0]
    assert len(rs)==3
    back=core.make('g',layers['native-collar-back'],id=f'n29-collar-back-{p.pid}',data_origin=p.pid,
                  data_role='unified-basal-rhizome')
    front=core.make('g',layers['native-collar-front'],id=f'n29-collar-front-{p.pid}',data_origin=p.pid,
                   data_role='overlapping-living-sheaths')
    body=source_body_polygon(p,c,style)
    sleeves=[sleeve_polygon(p,c,r['start'],r['segments'],k,style) for k,r in enumerate(rs)]
    merged=unary_union([body]+[v[0] for v in sleeves]).buffer(.38,quad_segs=6).buffer(-.24,quad_segs=6).buffer(0)
    if merged.geom_type!='Polygon':
        raise RuntimeError(f'Unconnected collar of nucleus {p.pid}: {merged.geom_type}')
    core.make('path',back,d=svg_polygon(merged),fill=s26.BROWN_MAIN if p.age>1.1 else s26.BROWN_LIGHT,
              opacity='.97',stroke='none',data_origin=p.pid,data_crown_role='merged-collar-root-volume',
              data_unified_geometry='true')
    # Transition root tissue is drawn from the same primary centerlines; green
    # begins inside collar, not at an invented join underneath waterline.
    for k,(r,(_,last)) in enumerate(zip(rs,sleeves)):
        start=r['start']; upper=(start[0]+(p.x-start[0])*.32,p.y-c.height*.13)
        lower=s23.point_on(r['segments'],.105 if p.age>1.5 else .11)
        cpath=(upper,
             (upper[0]*.55+start[0]*.45,upper[1]+c.height*.10),
             (start[0]*.68+lower[0]*.32,start[1]+c.height*.02),lower)
        width=c.root_width*(1.06+.14*core.rand('29veinwidth',p.pid,k))
        core.make('path',back,d=s23.tapered_outline((cpath,),width,steps=16,profile='root'),
                  fill=core.DARK,opacity='.64',data_origin=p.pid,data_crown_role='embedded-root-flare',
                  data_root_branch=r['id'],data_root_attachment=f'{f(start[0])},{f(start[1])}')
    # Number/placement chosen by morphology, not 3 or 5 identical blades.
    n=2+(p.age>1.5)+(p.age>4.5 and core.rand('29facets',p.pid)>.36)
    n=int(n)
    for k in range(n):sheath_facet(layers,p,c,front,k,n,style)
    records['crowns'].append(dict(pid=p.pid,age=p.age,center=(p.x,p.y),vigor=c.vigor,
        half_width=c.half_width,height=c.height,petiole_width=c.petiole_width,root_width=c.root_width,
        merged_area=merged.area,main_body_area=body.area,merged_component_count=1,
        exposed_root_flares=3,sheath_facets=n,unified_polygon=merged,
        attachment_enclosure=[merged.buffer(1.0).covers(Point(r['start'])) for r in rs],
        flared_continuity=[merged.buffer(.5).covers(Point(last)) for _,last in sleeves]))
