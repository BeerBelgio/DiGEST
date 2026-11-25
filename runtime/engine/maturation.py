"""Study 36: monotone, non-senescent, code-only plant maturation.

This is a *synthetic rendering control*, not a mapping from project age or
DES events. The existing Studio 35 renderer remains the canonical full-grown
geometry; all visible growth is applied procedurally to its SVG tree.
"""
from __future__ import annotations
from math import isfinite
from .botanical import primitives as core

def validate_maturity(plants, values):
    """Require a full per-nucleus map; reject missing, extra and non-finite data."""
    if not isinstance(values, dict):
        raise ValueError('Maturity must be a per-nucleus dictionary')
    ids = {p.pid for p in plants}
    if set(values) != ids:
        raise ValueError('Maturity must provide exactly the scenario nucleus IDs')
    for pid, value in values.items():
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise ValueError('Maturity keys must be integer nucleus IDs')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Maturity must be finite and between 0 and 1')
    return values

def stage_name(m):
    if m < .20: return 'sprout'
    if m < .50: return 'juvenile'
    if m < .80: return 'growing'
    return 'adult'

def smoothstep(t):
    t = core.clamp(t, 0., 1.)
    return t*t*(3-2*t)

def visible_leaves(count, maturity):
    # Monotone thresholds; the first lamina is always present.
    return 1 + sum(maturity >= threshold for threshold in
                   tuple(.14 + .72*i/max(1, count-1) for i in range(count-1)))

def apply_maturation(result, values):
    """Mutate only the newly created in-memory SVG; never parse an SVG file.

    Scale each nucleus about its own source anchor. Only highest matching
    data-origin ancestor is transformed, avoiding double transforms of nested
    roots/collars. Record geometry remains the original Studio 35 reference.
    """
    plants = result['plants']
    validate_maturity(plants, values)
    root = result['root']
    counts = {p.pid: p.nleaves() for p in plants}
    stages = {}
    for p in plants:
        pid, m = p.pid, float(values[p.pid])
        stages[pid] = stage_name(m)
        # A persistent adult never shrinks. Roots start small and increase.
        canopy = .26 + .74*smoothstep(m)
        roots = .30 + .70*smoothstep(m)
        flower = smoothstep((m-.78)/.18)
        active = visible_leaves(counts[pid], m)
        for el in root.xpath('.//*[@data-origin=$pid]', pid=str(pid)):
            if any(a.get('data-origin') == str(pid) for a in el.iterancestors()):
                continue
            local = el.get('data-leaf')
            stem = el.get('data-leaf-attachment')
            if local is not None or stem is not None:
                key = local if local is not None else stem
                try: idx = int(key.rsplit('-', 1)[-1])
                except (ValueError, IndexError) as err:
                    raise ValueError('Unrecognized leaf attachment identifier') from err
                if idx >= active:
                    el.set('display', 'none')
            # Flower identity is provided on both spathe and peduncle.
            if el.get('data-flower') is not None:
                el.set('opacity', core.fmt(flower))
                if flower == 0: el.set('display', 'none')
            ancestors = [a.get('id', '') for a in el.iterancestors()]
            ownid = el.get('id', '')
            is_root = ('native-roots' in ancestors or ownid.startswith('n29-collar-') or
                       'native-collar-back' in ancestors or 'native-collar-front' in ancestors)
            scale = roots if is_root else canopy
            transform = (f'translate({core.fmt(p.x)} {core.fmt(p.y)}) '
                         f'scale({core.fmt(scale)}) '
                         f'translate({core.fmt(-p.x)} {core.fmt(-p.y)})')
            prior = el.get('transform')
            el.set('transform', transform + (' ' + prior if prior else ''))
            el.set('data-study36-maturity', core.fmt(m))
            el.set('data-study36-stage', stages[pid])
        # For synthetic inspection; never treat this as DES event-derived age.
    root.set('data-art-study', '36-monotone-vegetative-maturation')
    root.set('data-maturity-contract', 'SYNTHETIC_MANUAL_ONLY')
    root.set('aria-label', root.get('aria-label', '').replace('Study 35', 'Study 36'))
    for node in root.xpath('.//*[local-name()="text"]'):
        if node.text:
            node.text = node.text.replace('STUDY 35 /', 'STUDY 36 /').replace('35 / N=', '36 / N=')
    result['maturity_stages'] = stages
    result['visible_leaves'] = {pid:visible_leaves(counts[pid],values[pid]) for pid in counts}
    return result
