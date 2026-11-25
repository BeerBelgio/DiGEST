"""Native botanical routines extracted and pruned from original Study 30.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from lxml import etree as ET
from . import primitives as core, geometry as s23, flower_form as s25, foliage as s26, collars as s29
import math

FLOWER_SCALE=1.105


FLOWER_SAFE_Y=78.0


WATER_Y=352.0


def stem_curve(a,b,pid,index,plane):
    """Two tangent-continuous cubics with age-independent curvature identity.

    Horizontal displacement is a curved flow, never a random detached kink.
    Endpoints remain exactly the original crown and lamina locations.
    """
    dx=b[0]-a[0];dy=b[1]-a[1]
    span=math.hypot(dx,dy)
    sign=1 if core.rand('30stemdir',pid,index)>.5 else -1
    side=sign*(5.0 + min(13.0,span*.080))
    depth={'back':.78,'mid':1.,'front':1.10}[plane]
    side*=depth
    middle=(a[0]+dx*.54+side*.38,a[1]+dy*.53)
    # Tangent vector at the internal knot: forward in canopy direction.
    vt=(dx*.20-side*.10,dy*.20)
    c2=(middle[0]-vt[0]*.5,middle[1]-vt[1]*.5)
    c3=(middle[0]+vt[0]*.5,middle[1]+vt[1]*.5)
    c1=(a[0]+dx*.16+side*.84,a[1]+dy*.24)
    c4=(b[0]-dx*.16-side*.52,b[1]-dy*.22)
    return ((a,c1,c2,middle),(middle,c3,c4,b))


def peduncle_curve(a,b,pid):
    dx=b[0]-a[0];dy=b[1]-a[1]
    span=math.hypot(dx,dy)
    sign=1 if core.rand('30peddir',pid)>.5 else -1
    sway=sign*(8+min(8,span*.06))
    mid=(a[0]+dx*.55+sway*.22,a[1]+dy*.54)
    vt=(dx*.18-sway*.16,dy*.22)
    return ((a,(a[0]+dx*.20+sway*.56,a[1]+dy*.25),
             (mid[0]-vt[0]*.5,mid[1]-vt[1]*.5),mid),
            (mid,(mid[0]+vt[0]*.5,mid[1]+vt[1]*.5),
             (b[0]-dx*.18-sway*.52,b[1]-dy*.22),b))


def path_multi(cubics):
    s=core.path_cubic(cubics[0])
    for curve in cubics[1:]:
        s+=' C '+' '.join(f'{core.fmt(p[0])} {core.fmt(p[1])}' for p in curve[1:])
    return s


def water_y(x):
    """Low-amplitude, non-periodic ripples; pure and deterministic."""
    # Different slow harmonics avoid a repeating sine-wave 'cartoon' effect.
    return WATER_Y + 1.15*math.sin((x+19)/54) + .55*math.sin((x+73)/21) + .28*math.sin((x+29)/113)


def water_ripple_path():
    xvalues=list(range(0,1201,10))
    coords=[(x,water_y(x)) for x in xvalues]
    # Q curves smooth the transitions through midpoints; no external images.
    parts=[f'M 0 {core.fmt(coords[0][1])}']
    for i in range(1,len(coords)-1):
        x,y=coords[i];mx=(x+coords[i+1][0])/2;my=(y+coords[i+1][1])/2
        parts.append(f'Q {core.fmt(x)} {core.fmt(y)} {core.fmt(mx)} {core.fmt(my)}')
    parts.append(f'L 1200 {core.fmt(coords[-1][1])}')
    return ' '.join(parts),coords


def add_water(frame):
    # The water-body rect remains unchanged; a < 2 px surface cap creates
    # subtle displacement without introducing a dark/wide horizontal stripe.
    rect=[e for e in frame if ET.QName(e).localname=='rect' and e.get('fill')==core.WATER]
    assert len(rect)==1 and rect[0].get('y')=='352'
    line=[e for e in frame if ET.QName(e).localname=='path' and e.get('d')=='M0 352 H1200']
    assert len(line)==1
    line=line[0]
    d,coords=water_ripple_path()
    # Gentle light-blue ribbon above the flat rect upper edge, clipped by frame.
    cap=ET.Element(core.NS+'path', id='study30-water-surface-cap')
    cap.set('d',d+' L 1200 352 L 0 352 Z')
    cap.set('fill',core.WATER)
    frame.insert(list(frame).index(rect[0])+1,cap)
    line.set('d',d)
    line.set('stroke','#7FB9D6')
    line.set('stroke-width','1.05')
    line.set('opacity','.58')
    line.set('data-water-profile','subtle-nonperiodic-30')
    return coords
