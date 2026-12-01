"""Native botanical routines extracted and pruned from original Study 32.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from lxml import etree as ET
from . import primitives as core, geometry as s23, leaf_math as s24, foliage as s26, gestures as s31
import copy, math
from ..parameters import DEFAULT

LEAF_SHRINK = 0.90


SPATHE_OUTLINE = '#7B6D5E'


SPATHE_OUTLINE_WIDTH = 1.05


FAMILIES = ('front', 'threequarter', 'lateral')
CENTER_X = 780.0


ROOT_ARCHETYPES = (
    {'outer_push': 1.00, 'inner_push': 0.30, 'vertical_pull': 0.15, 'bend': 1.00},
    {'outer_push': 0.82, 'inner_push': 0.62, 'vertical_pull': 0.35, 'bend': 1.16},
    {'outer_push': 1.18, 'inner_push': -0.08, 'vertical_pull': 0.08, 'bend': 0.88},
    {'outer_push': 0.92, 'inner_push': 0.52, 'vertical_pull': -0.10, 'bend': 1.28},
)




def center_relief_weight(x, center=CENTER_X, radius=220.0):
    return max(0.0, 1.0 - abs(x - center) / radius)


def canopy_bias(p, idx, fam, style=DEFAULT):
    away = -1 if p.x < CENTER_X else 1
    if style.canopy_outward_bias == 0 and style.canopy_center_relief == 0:
        return 0.0, 0.0, 0.0, away
    family_factor = {'front': 1.0, 'threequarter': 1.12, 'lateral': 0.92}[fam]
    outer = style.canopy_outward_bias * family_factor * (0.75 + 0.35 * core.rand('33outer', p.pid, idx))
    relief = style.canopy_center_relief * center_relief_weight(p.x) * (0.82 + 0.26 * core.rand('33relief', p.pid, idx))
    jitter = core.jitter(1.35 * style.canopy_spread, '33baseFineX', p.pid, idx)
    dx = away * (4.4 * outer + 5.8 * relief) + jitter
    dy = abs(dx) * 0.11 + max(0.0, style.canopy_center_relief - 0.45) * 0.35 * center_relief_weight(p.x)
    angle = away * (2.2 * outer + 3.1 * relief)
    return dx, dy, angle, away


def petiole_curve33(a, b, pid, idx, plane, angle, style=DEFAULT, away=1):
    if style.basal_divergence == 0:
        return s31.triple_curve(a, b, pid, idx, plane, angle, 'petiole')
    dx, dy = b[0] - a[0], b[1] - a[1]
    span = math.hypot(dx, dy)
    orient = math.sin(math.radians(angle))
    sign = 1 if core.rand('33petiole', 'sign', pid, idx) > .5 else -1
    role = {'back': .78, 'mid': 1.0, 'front': 1.12}.get(plane, 1.0)
    base_sway = role * (4.8 + min(9.5, span * .056))
    divergence = style.basal_divergence * (1.0 + .35 * core.rand('33petiole', 'div', pid, idx))
    first_bias = away * divergence * (2.7 + 1.5 * core.rand('33petiole', 'first', pid, idx))
    second_bias = away * divergence * (4.6 + 2.8 * core.rand('33petiole', 'second', pid, idx))
    first = (a[0] + dx * .31 + base_sway * (.46 * sign + .42 * orient) + first_bias,
             a[1] + dy * .34)
    second = (a[0] + dx * .70 + base_sway * (-.39 * sign + .66 * orient) + second_bias,
              a[1] + dy * .69 + divergence * .22)
    v0 = (dx * .125 + base_sway * .20 * sign + away * divergence * .28, dy * .17)
    v1 = (dx * .105 - base_sway * .13 * sign + away * divergence * .20, dy * .12)
    v2 = (dx * .11 + base_sway * .18 * sign + away * divergence * .24, dy * .13)
    v3 = (dx * .12 + base_sway * .11 * orient, dy * .145)
    return (
        (a, add(a, v0), sub(first, v1), first),
        (first, add(first, v1), sub(second, v2), second),
        (second, add(second, v2), sub(b, v3), b),
    )

def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def translate_segments(segs, dx, dy):
    return tuple(tuple((point[0] + dx, point[1] + dy) for point in segment)
                 for segment in segs)


def projection(p, idx, plane, style=DEFAULT):
    """Identity-stable families; depth variation without project-count re-seeding."""
    family = FAMILIES[(p.pid * 7 + idx * 5) % 3]
    sign = -1 if core.rand('32projSign', p.pid, idx) < .5 else 1
    # Height is held at 90% Study 31 irrespective of viewing direction.
    height = style.leaf_shrink
    if family == 'front':
        width_factor = style.leaf_shrink * (0.96 + 0.04 * core.rand('32width', p.pid, idx))
        skew = sign * (0.5 + 2.5 * core.rand('32skew', p.pid, idx))
        extra_rot = core.jitter(2.2, '32rotation', p.pid, idx)
    elif family == 'threequarter':
        width_factor = style.leaf_shrink * (0.81 + 0.07 * core.rand('32width', p.pid, idx))
        skew = sign * (4.0 + 4.5 * core.rand('32skew', p.pid, idx))
        extra_rot = sign * (1.5 + 2.7 * core.rand('32rotation', p.pid, idx))
    else:
        width_factor = style.leaf_shrink * (0.68 + 0.09 * core.rand('32width', p.pid, idx))
        skew = sign * (7.5 + 4.5 * core.rand('32skew', p.pid, idx))
        extra_rot = sign * (2.8 + 3.1 * core.rand('32rotation', p.pid, idx))
    # Depth role affects small pose detail, not magnitude of approved shrink.
    if plane == 'back':
        extra_rot *= .86
    return family, width_factor, height, skew, extra_rot


def root32_primaries(old, p, rank=1, style=DEFAULT):
    """Subtle irregularity on actual three-segment C1 roots from Study 31.

    The basal start/tangent, endpoint, segment count and nearby crown volume
    are preserved. Knots are perturbed, then C1-continuous handles rebuilt.
    Branch children are moved to their parent attachments in rebuild_tree().
    """
    segs = old['segments']
    if len(segs) != 3:
        raise ValueError(f"Expected three original Bezier segments: {old['id']} has {len(segs)}")
    a = segs[0][0]
    j1 = segs[0][-1]
    j2 = segs[1][-1]
    end = segs[-1][-1]
    rid = old['id']
    side = -1 if a[0] < p.x - 0.8 else (1 if a[0] > p.x + 0.8 else 0)
    arch = ROOT_ARCHETYPES[(p.pid + rank) % len(ROOT_ARCHETYPES)]
    profile = style.basal_root_variation * (0.85 + 0.30 * core.rand('33rootProfile', p.pid, rank))
    rank_bias = (-0.9, 0.0, 0.9)[min(2, max(0, rank))]
    # Keep every pre-existing tip; controlled non-periodic knot displacement.
    lateral1 = side * profile * arch['outer_push'] * (3.8 + 1.6 * core.rand('33rootL1', p.pid, rank)) + rank_bias * profile * 1.4
    lateral2 = side * profile * arch['outer_push'] * (8.0 + 2.6 * core.rand('33rootL2', p.pid, rank)) + rank_bias * profile * 2.8
    inner1 = side * profile * arch['inner_push'] * (1.2 + 1.0 * core.rand('33rootI1', p.pid, rank))
    inner2 = side * profile * arch['inner_push'] * (2.0 + 1.6 * core.rand('33rootI2', p.pid, rank))
    drop1 = profile * arch['vertical_pull'] * core.jitter(1.8, '33rootDrop1', p.pid, rank)
    drop2 = profile * arch['vertical_pull'] * core.jitter(2.4, '33rootDrop2', p.pid, rank)
    m1 = (j1[0] + core.jitter(7.0*style.root_irregularity, '32knot1x', rid) + lateral1 + inner1,
          j1[1] + core.jitter(3.8*style.root_irregularity, '32knot1y', rid) + drop1)
    m2 = (j2[0] + core.jitter(10.0*style.root_irregularity, '32knot2x', rid) + lateral2 + inner2,
          j2[1] + core.jitter(4.5*style.root_irregularity, '32knot2y', rid) + drop2)
    # Preserve exactly the embedded collar root-flare contact at t=.105
    # across the 3-segment polycurve (= local t=.315 on segment zero).
    # With P0 and C1 unchanged, solve the 3rd Bezier control point to
    # preserve the original point when the first knot is moved.
    local_t = .105 * len(segs)
    compensation = local_t / (3 * (1 - local_t))
    first_in = (segs[0][2][0] + (j1[0]-m1[0])*compensation,
                segs[0][2][1] + (j1[1]-m1[1])*compensation)
    t1 = sub(m1, first_in)
    t2 = (sub(j2, segs[1][2])[0] + core.jitter(4.8*style.root_irregularity, '32tan2x', rid) + side * profile * arch['bend'] * 1.4,
          max(2.5, sub(j2, segs[1][2])[1] + core.jitter(2.0*style.root_irregularity, '32tan2y', rid) + profile * arch['vertical_pull'] * 0.6))
    # Basal first handle is *unchanged*, so sheath-to-root transition remains.
    c01 = segs[0][1]
    # Final handle remains near the original root tip tangent.
    c32 = (segs[2][2][0] + core.jitter(4.2*style.root_irregularity, '32endTanx', rid) + side * profile * arch['bend'] * 1.1,
           segs[2][2][1] + core.jitter(1.6*style.root_irregularity, '32endTany', rid) + profile * arch['vertical_pull'] * 0.35)
    # Mild extra bend between joints prevents near-linear middle 'sticks'.
    middle_width = core.jitter(3.5*style.root_irregularity, '32midBend', rid) + side * profile * arch['bend'] * 0.85
    return (
        (a, c01, first_in, m1),
        (m1, add(m1, t1), (m2[0] - t2[0] + middle_width, m2[1] - t2[1]), m2),
        (m2, add(m2, (t2[0] - middle_width, t2[1])), c32, end),
    )


def branch_path(root, branch):
    items = root.xpath('.//*[local-name()="path" and @data-branch=$x]', x=branch['id'])
    if len(items) != 1:
        raise ValueError(f"Expected one SVG root path for {branch['id']}, found {len(items)}")
    el = items[0]
    # Retain Study 23 root width/profile while changing the centerline only.
    phase = core.rand('32rootphase', branch['id']) * 2 * math.pi
    el.set('d', s23.tapered_outline(branch['segments'], branch['width'],
                                   steps=21 if branch['level'] == 0 else 12,
                                   profile='root', phase=phase))
    el.set('data-branch-start', f'{core.fmt(branch["start"][0])},{core.fmt(branch["start"][1])}')
    el.set('data-root-segments', str(len(branch['segments'])))


def rebuild_tree(root, roots, parent):
    """For each descendant re-anchor at its parent's exact new Bezier point."""
    for child in roots:
        if child['parent'] != parent['id']:
            continue
        new_at = s23.point_on(parent['segments'], child['attachment_t'])
        old_at = child['segments'][0][0]
        dx, dy = sub(new_at, old_at)
        child['segments'] = translate_segments(child['segments'], dx, dy)
        child['start'] = child['segments'][0][0]
        child['end'] = child['segments'][-1][-1]
        branch_path(root, child)
        rebuild_tree(root, roots, child)


def rebuild_hairlets(root, rootlets, root_by_id):
    for hair in rootlets:
        parent = root_by_id[hair['parent']]
        old_at = hair['start']
        new_at = s23.point_on(parent['segments'], hair['attachment_t'])
        dx, dy = sub(new_at, old_at)
        # Same original local morphology, translated to the CURRENT mother root.
        curve = tuple(add(pt, (dx, dy)) for pt in hair['curve'])
        hair['start'] = new_at
        hair['curve'] = curve
        el = root.xpath('.//*[local-name()="path" and @id=$x]', x=hair['id'])
        if len(el) != 1:
            raise ValueError(f"Missing fine rootlet {hair['id']}")
        el[0].set('d', s23.tapered_outline((curve,), .56, steps=9, profile='root',
                                          phase=core.rand('31phase', hair['id']) * 2 * math.pi))
        el[0].set('data-study32-reattached', 'true')


def leaf_joint34(anchor, current, p, idx, family, style, youth=0.0):
    """Move the lamina insertion closer to its own collar, not other nuclei.

    The stem remains connected to its original basal anchor. Rotation belongs
    to the leaf g transform and does not introduce an abrupt bend in its stem.
    When enabled, shorter / younger leaves receive an extra shortening so they
    emerge visibly lower than older leaves instead of crowding the same ring.
    """
    if not (style.petiole_shortening or style.lamina_turn or style.juvenile_petiole_bias):
        return current, 0.0
    # Do not pull leaves toward a generic canvas center: this preserves the
    # outward expansion of the prior Study 33D design.
    factor = 1.0 - style.petiole_shortening * (0.91 + 0.16 * core.rand('34compact',p.pid,idx))
    if style.juvenile_petiole_bias:
        youth = core.clamp(youth, 0.0, 1.0)
        factor -= style.juvenile_petiole_bias * youth * (0.84 + 0.20 * core.rand('35compact', p.pid, idx))
    factor = core.clamp(factor, 0.46, 0.98)
    newbase=(anchor[0]+(current[0]-anchor[0])*factor,
             anchor[1]+(current[1]-anchor[1])*factor)
    if style.juvenile_petiole_bias:
        extra_drop = style.juvenile_petiole_bias * youth * (7.5 + 4.5 * core.rand('35drop', p.pid, idx))
        newbase=(newbase[0], min(anchor[1]-8.0, newbase[1] + extra_drop))
    direction = (-1 if core.rand('34turnSide',p.pid,idx)<.5 else 1)
    family_turn={'front':0.75, 'threequarter':1.0, 'lateral':1.22}[family]
    turn=direction * style.lamina_turn * family_turn * (0.73 + 0.24*core.rand('34turn',p.pid,idx))
    return newbase, turn


def petiole_curve34(anchor, base, pid, idx, plane, angle, style, away=1):
    """Near-axis continuous three-Bezier stalk with a very small lateral bow.

    The first derivative follows the collar-to-tip chord. The lamina turns in
    its own transform rather than the petiole using a strong serpentine path.
    """
    if style.petiole_straightening == 0:
        return petiole_curve33(anchor,base,pid,idx,plane,angle,style,away)
    original = petiole_curve33(anchor,base,pid,idx,plane,angle,style,away)
    a,b=anchor,base
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=max(1.0,math.hypot(dx,dy))
    nx,ny= -dy/length,dx/length
    # The scalar signed bow is capped independently of chord length.
    bow=(1.45+0.65*core.rand('34bow',pid,idx))*(1 if core.rand('34bowsign',pid,idx)>.5 else -1)
    t=style.petiole_straightening
    def mid(frac, factor):
        return (a[0]+dx*frac+nx*bow*factor,
                a[1]+dy*frac+ny*bow*factor)
    k1=mid(.33,.68);k2=mid(.68,.91)
    # Use exactly the same slope vector on both sides of each join (C1).
    v1=(dx*.11+nx*bow*.08,dy*.11+ny*bow*.08)
    v2=(dx*.11-nx*bow*.08,dy*.11-ny*bow*.08)
    straight=(
        (a, (a[0]+dx*.11,a[1]+dy*.11),sub(k1,v1),k1),
        (k1,add(k1,v1),sub(k2,v2),k2),
        (k2,add(k2,v2),(b[0]-dx*.11,b[1]-dy*.11),b),
    )
    # Continuous interpolation keeps all existing connections exactly.
    def mix(p,q):return (p[0]*(1-t)+q[0]*t, p[1]*(1-t)+q[1]*t)
    return tuple(tuple(mix(x,y) for x,y in zip(o,z)) for o,z in zip(original,straight))


def heavy_secondary34(branch,parent,style):
    """Retune robust first-order roots with parent-aligned emergence.

    Endpoint and origin stay inside the existing drawing; level-2 branches and
    fine hairlets are subsequently reattached by their *actual* mother curves.
    This changes only mature, stronger secondaries, not fine tertiary hairs.
    """
    if style.secondary_root_flow == 0 or branch['level']!=1 or 'width' not in branch:
        return None
    if branch['width'] < 1.14 or not parent or len(branch['segments'])!=1:
        return None
    s=branch['segments'][0][0]
    old=branch['segments'][0]
    old_end=old[-1]
    ux,uy=s23.tangent_on(parent['segments'],branch['attachment_t'])
    pnorm=math.hypot(ux,uy)
    if pnorm<1e-7:return None
    ux,uy=ux/pnorm,uy/pnorm
    dx,dy=old_end[0]-s[0],old_end[1]-s[1]
    span=max(1.0,math.hypot(dx,dy))
    vx,vy=dx/span,dy/span
    ratio=style.secondary_root_flow
    # Large root branches inherit a smooth initial orientation from their
    # mother but retain their independently seeded lateral direction.
    blend=.54
    vx0,vy0=(1-blend)*vx+blend*ux,(1-blend)*vy+blend*uy
    vn=math.hypot(vx0,vy0)
    if vn<.15:return None
    vx0,vy0=vx0/vn,vy0/vn
    seed=branch['id']
    # Different lengths/tips for robust secondary roots without detaching.
    jx=core.jitter(4.0*ratio,'34root-tip-x',seed)
    jy=core.jitter(3.0*ratio,'34root-tip-y',seed)
    end=(core.clamp(old_end[0]+jx,392,1180),core.clamp(old_end[1]+jy,353,519))
    outx,outy=end[0]-s[0],end[1]-s[1]
    ln=max(1.0, math.hypot(outx,outy))
    fin=(outx/ln,outy/ln)
    # Seeded but bounded shoulder/bend; no repeating comb of identical ribs.
    dev=core.jitter(0.10,'34root-shoulder',seed)
    c1=(s[0]+ln*.26*(vx0-dev*uy)*ratio + (old[1][0]-s[0])*(1-ratio),
        s[1]+ln*.26*(vy0+dev*ux)*ratio + (old[1][1]-s[1])*(1-ratio))
    bend=core.jitter(4.2*ratio,'34root-bend',seed)
    n=(-fin[1],fin[0])
    proposed_c2=(end[0]-ln*.24*fin[0]+n[0]*bend,
                 end[1]-ln*.24*fin[1]+n[1]*bend)
    c2=(old[2][0]*(1-ratio)+proposed_c2[0]*ratio,
        old[2][1]*(1-ratio)+proposed_c2[1]*ratio)
    # For ratio <= 1 : controlled blend; avoid an excessive tangent at water.
    return ((s,c1,c2,end),)
