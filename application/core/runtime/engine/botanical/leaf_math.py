"""Native botanical routines extracted and pruned from original Study 24.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from . import primitives as core
import math

def leaf_global_min_y(trait):
    """Min projected y of actual procedural lamina stations, no raster guess."""
    L,W=trait['L'],trait['W']
    ang=math.radians(trait['angle'])
    ss,cc=math.sin(ang),math.cos(ang)
    ys=[]
    for k in range(129):
        t=k/128
        center=trait['camber']*(3*t*t-2*t*t*t)+(trait['tipx']-trait['camber'])*t*t
        sweep=math.sin(math.pi*t)**.81*(.85+.27*t)
        v=1+.055*math.sin(2.5*math.pi*t+3*core.rand('ruffle',-1,-1))
        # maximal envelope across phase, more conservative than actual ruffle.
        w=W*sweep*1.055
        for x in (center-w*(.87+.20*trait['asym']),center+w*(1.25-.24*trait['asym'])):
            ys.append(trait['by']+x*ss-t*L*cc)
    return min(ys)
