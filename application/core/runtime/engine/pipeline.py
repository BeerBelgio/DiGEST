"""Pure in-memory composition: base crown -> stems/water -> gestures -> projection/root growth.
No source or intermediate SVG file is read or written. All stages mutate a single
in-memory XML tree. Provenance: original Study 29, 30, 31 and native Study 32.
"""
from __future__ import annotations
from collections import defaultdict
from lxml import etree as ET
import copy, hashlib, math
from . import composition
from .parameters import DEFAULT
from .botanical import primitives as core, crowns as s21, geometry as s23, foliage as s26
from .botanical import roots as s28, collars as s29, stems as s30, gestures as s31
from .botanical import leaf_math as s24, flower_form as s25, growth as s32



def stage29(n, counters=None, style=DEFAULT, plants_override=None):
    root,defs,layers=composition.initialize(n, counters)
    root.set('data-study','29-unified-organic-basal-root-volume-native')
    root.set('aria-label',f'ISOLATED Study 29 unified living collar and roots, {n} PROJECTS fixture, NOT LIVE')
    frame=root[1]
    cb=ET.Element(core.NS+'g',id='native-collar-back')
    cf=ET.Element(core.NS+'g',id='native-collar-front')
    frame.insert(list(frame).index(layers['native-stems-back']),cb)
    frame.insert(list(frame).index(layers['native-spathes']),cf)
    layers.update({'native-collar-back':cb,'native-collar-front':cf})
    plants=core.root_nodes(n) if plants_override is None else plants_override
    crowns={p.pid:s26.crown26(p) for p in plants}
    records=defaultdict(list)
    for p in plants:
        s28.mature_root28(layers,p,records,crowns[p.pid])
        s29.unified_collar29(layers,p,crowns[p.pid],records,style)
    for p in plants:
        tops=[]
        for idx in range(p.nleaves()):
            plane=core.PLANE[(idx+p.pid*2)%3]
            s26.leaf26(root,defs,layers,p,idx,plane,records,crowns[p.pid]);tops.append(records['leaves'][-1]['global_top'])
        s26.bloom26(layers,p,records,crowns[p.pid],tops)
    s26.retitle26(root,n)
    for el in root.xpath('.//*[local-name()="text"]'):
        if el.text and el.text.startswith('STUDY 26 /'):el.text=el.text.replace('STUDY 26 /','STUDY 29 /')
        if el.text and el.text.startswith('26 / N='):el.text=el.text.replace('26 / N=','29 / N=')
    return dict(root=root,records=records,plants=plants,crowns=crowns)



def stage30(n, counters=None, style=DEFAULT, plants_override=None):
    old=stage29(n,counters,style,plants_override)
    # New standalone output, generated from the Study29 source records.
    root=old['root'];records=old['records'];frame=root[1]
    preserved_groups={g:ET.tostring(root.xpath('.//*[local-name()="g" and @id=$key]',key=g)[0]) for g in
      ('native-roots','native-collar-back','native-collar-front','native-leaves-back','native-leaves-mid','native-leaves-front')}
    root.set('data-study','30-native-bloom-organic-stems-quiet-water')
    root.set('aria-label',f'ISOLATED Study 30 native bloom and living stems, {n} PROJECTS fixture, NOT LIVE')
    byid={p.pid:p for p in old['plants']}

    petioles={}
    for record in records['petiole_anchors']:
        pid,idx=record['pid'],record['idx']
        a,b=record['at'],record['base']
        curves=s30.stem_curve(a,b,pid,idx,record['plane'])
        key=f'n20-leaf-{pid}-{idx}'
        items=root.xpath('.//*[local-name()="path" and @data-leaf-attachment=$key]',key=key)
        assert len(items)==1,(pid,idx)
        stem=items[0]
        stem.set('d',s23.tapered_outline(curves,record['width'],steps=22,profile='petiole'))
        stem.set('data-stem-flow','two-tangent-continuous-cubics')
        record['cubics']=curves
        petioles[(pid,idx)]=curves
    for leaf in records['leaves']:
        leaf['petiole_cubics']=petioles[(leaf['pid'],leaf['idx'])]

    flowers=[]
    for record in records['flowers']:
        pid=record['pid'];p=byid[pid]
        grp=root.xpath('.//*[local-name()="g" and @data-flower=$key]',key=record['flower'])
        ped=root.xpath('.//*[local-name()="path" and @data-flower=$key]',key=record['flower'])
        assert len(grp)==len(ped)==1,(pid,len(grp),len(ped))
        grp,ped=grp[0],ped[0]
        x,old_y=record['tip'];old_local_top=s25.spathe_local_top(p)
        new_local_top=old_local_top*s30.FLOWER_SCALE
        new_y=max(old_y,s30.FLOWER_SAFE_Y-new_local_top)
        angle=core.jitter(25,'flowerAngle',pid)
        grp.set('transform',f'translate({core.fmt(x)} {core.fmt(new_y)}) rotate({core.fmt(angle)}) scale({core.fmt(s30.FLOWER_SCALE)})')
        grp.set('data-spathe-scale',core.fmt(s30.FLOWER_SCALE))
        # All parent/follower geometry derived from the same resized bloom tip.
        a=record['peduncle_anchor'];b=(x,new_y)
        curves=s30.peduncle_curve(a,b,pid)
        ped.set('d',s30.path_multi(curves))
        ped.set('data-peduncle-end',f'{core.fmt(x)},{core.fmt(new_y)}')
        ped.set('data-peduncle-flow','two-tangent-continuous-cubics')
        # Keep original stroke width. More plastic bends, not thinner poles.
        record['tip']=(x,new_y)
        record['visual_top']=new_y+new_local_top
        record['above_own_leaves_by']=record['nucleus_leaf_top']-record['visual_top']
        record['peduncle_cubics']=curves
        flowers.append((pid,record['visual_top'],record['above_own_leaves_by']))

    coords=s30.add_water(frame)
    for e in root.xpath('.//*[local-name()="text"]'):
        if e.text and e.text.startswith('STUDY 29 /'): e.text=e.text.replace('STUDY 29 /','STUDY 30 /')
        elif e.text and e.text.startswith('29 / N='):e.text=e.text.replace('29 / N=','30 / N=')
    return dict(root=root,records=records,plants=old["plants"],crowns=old["crowns"])



def stage31(n,counters=None,style=DEFAULT,plants_override=None):
    prior=stage30(n,counters,style,plants_override)
    root=prior['root'];q=prior['records'];plantbyid={p.pid:p for p in prior['plants']}
    root.set('data-study','31-organic-botanical-rhythm-smaller-leaves')
    root.set('aria-label',f'ISOLATED Study 31 smaller leaves and organic botanical gestures {n} PROJECTS fixture, NOT LIVE')
    original_groups={name:ET.tostring(root.xpath('.//*[local-name()="g" and @id=$name]',name=name)[0])
       for name in ('native-collar-back','native-collar-front')}
    old_root_records=copy.deepcopy(q['roots'])
    leaves=[]
    for rec in q['leaves']:
        p=plantbyid[rec['pid']];idx=rec['idx'];plane=rec['plane'];key=rec['key']
        node=root.xpath('.//*[local-name()="g" and @id=$key]',key=key)
        stem=root.xpath('.//*[local-name()="path" and @data-leaf-attachment=$key]',key=key)
        assert len(node)==len(stem)==1,key
        node=node[0];stem=stem[0]
        s=s31.leaf_scale(p,idx);shift=s31.leaf_rotate(p,idx,plane)
        a=rec['petiole_anchor'];b=rec['base']
        # A limited lateral offset adds depth without changing the collar's origin.
        newbase=(b[0]+core.jitter(6,'31baseX',p.pid,idx),b[1]+core.jitter(3.4,'31baseY',p.pid,idx))
        angle=rec['angle']+shift
        node.set('transform',f'translate({core.fmt(newbase[0])} {core.fmt(newbase[1])}) rotate({core.fmt(angle)}) scale({core.fmt(s)})')
        node.set('data-study31-lamina-scale',core.fmt(s))
        curves=s31.triple_curve(a,newbase,p.pid,idx,plane,angle,'petiole')
        # Preserve robust petiole thickness; the leaf shrink must not shrink its support.
        stem.set('d',s23.tapered_outline(curves,rec['petiole_width'],steps=18,profile='petiole'))
        stem.set('data-end',f'{core.fmt(newbase[0])},{core.fmt(newbase[1])}')
        stem.set('data-stem-flow','study31-three-curves-c1')
        tr=s26.trait26(p,idx,plane)
        tr['bx'],tr['by']=newbase
        tr['L']*=s;tr['W']*=s;tr['camber']*=s;tr['tipx']*=s;tr['angle']=angle
        old_len=rec['len'];old_width=rec['width'];old_top=rec['global_top']
        rec.update(base=newbase,petiole_cubics=curves,angle=angle,
                   len=round(old_len*s,3),width=round(old_width*s,3),global_top=s24.leaf_global_min_y(tr))
        stem_record=next(z for z in q['petiole_anchors'] if z['pid']==p.pid and z['idx']==idx)
        stem_record.update(base=newbase,cubics=curves)
        leaves.append(dict(pid=p.pid,idx=idx,scale=s,angle_shift=shift,old_len=old_len,new_len=rec['len'],
                           old_top=old_top,new_top=rec['global_top'],old_base=b,new_base=newbase,anchor=a))
    flowers=[]
    for rec in q['flowers']:
        p=plantbyid[rec['pid']];pid=p.pid;fid=rec['flower']
        g=root.xpath('.//*[local-name()="g" and @data-flower=$fid]',fid=fid)
        path=root.xpath('.//*[local-name()="path" and @data-flower=$fid]',fid=fid)
        assert len(g)==len(path)==1
        g,path=g[0],path[0]
        tilt=s31.flower_rotate(p);old_angle=core.jitter(25,'flowerAngle',pid)
        tip=rec['tip'];a=rec['peduncle_anchor']
        g.set('transform',f'translate({core.fmt(tip[0])} {core.fmt(tip[1])}) rotate({core.fmt(old_angle+tilt)}) scale({core.fmt(s30.FLOWER_SCALE)})')
        g.set('data-study31-spathe-tilt',core.fmt(tilt))
        curves=s31.triple_curve(a,tip,pid,0,'front',old_angle+tilt,'peduncle')
        path.set('d',s30.path_multi(curves))
        path.set('data-peduncle-flow','study31-three-curves-c1')
        rec['peduncle_cubics']=curves
        # Recompute conservative top of the rotated scaled spathe envelope.
        original_local=s25.spathe_local_top(p)*s30.FLOWER_SCALE
        rec['visual_top']=tip[1]+original_local-abs(tilt)*.11
        rec['nucleus_leaf_top']=min(z['global_top'] for z in q['leaves'] if z['pid']==pid)
        rec['above_own_leaves_by']=rec['nucleus_leaf_top']-rec['visual_top']
        flowers.append(dict(pid=pid,tilt=tilt,clearance=rec['above_own_leaves_by']))
    rootlets=s31.create_fine_roots(root,q,prior['plants'])
    for el in root.xpath('.//*[local-name()="text"]'):
        if el.text and el.text.startswith('STUDY 30 /'):el.text=el.text.replace('STUDY 30 /','STUDY 31 /')
        if el.text and el.text.startswith('30 / N='):el.text=el.text.replace('30 / N=','31 / N=')
    return dict(root=root,records=q,plants=prior["plants"],rootlets=rootlets,sha=hashlib.sha256(ET.tostring(root,encoding="utf-8",xml_declaration=True)).hexdigest())



def stage32(n,style=DEFAULT,counters=None,plants_override=None):
    style.validate()
    # Source-driven in-memory reference: DO NOT parse/modify a prior Studio 32 SVG.
    old = stage31(n,counters,style,plants_override)
    root, q = old['root'], old['records']
    plants = old['plants']
    bypid = {p.pid: p for p in plants}
    root.set('data-study', '32-native-growth-source-derived')
    root.set('aria-label', f'ISOLATED Study 32 native source-derived Spathiphyllum; {n} projects; NOT LIVE')

    # Basal volume and water are deliberately preserved byte-for-byte as SVG subtrees.
    invariants = {key: ET.tostring(root.xpath('.//*[local-name()="g" and @id=$key]', key=key)[0])
                  for key in ('native-collar-back', 'native-collar-front')}
    water = ET.tostring(root.xpath('.//*[local-name()="path" and @id="study30-water-surface-cap"]')[0])
    prior_flower_transforms = {
        f['flower']: root.xpath('.//*[local-name()="g" and @data-flower=$x]', x=f['flower'])[0].get('transform')
        for f in q['flowers']}
    leafstats = []
    petiole_records = {(s['pid'], s['idx']): s for s in q['petiole_anchors']}
    lengths_by_pid = {}
    for leaf in q['leaves']:
        lengths_by_pid.setdefault(leaf['pid'], []).append(leaf['len'])
    length_span_by_pid = {
        pid: (min(vals), max(vals), max(1e-6, max(vals) - min(vals)))
        for pid, vals in lengths_by_pid.items()
    }
    for rec in q['leaves']:
        p, idx, plane = bypid[rec['pid']], rec['idx'], rec['plane']
        leaf = root.xpath('.//*[local-name()="g" and @id=$x]', x=rec['key'])[0]
        stem = root.xpath('.//*[local-name()="path" and @data-leaf-attachment=$x]', x=rec['key'])[0]
        fam, wx, hy, skew, addrot = s32.projection(p, idx, plane, style)
        scale31 = s31.leaf_scale(p, idx)
        sx, sy = scale31 * wx, scale31 * hy
        base31 = rec['base']
        # Very small directional adjustment, keeping every basal anchor exactly.
        bias_dx, bias_dy, bias_angle, away = s32.canopy_bias(p, idx, fam, style)
        base = (base31[0] + core.jitter(3.2*style.canopy_spread, '32baseX', p.pid, idx) + bias_dx,
                base31[1] + core.jitter(2.3*style.canopy_spread, '32baseY', p.pid, idx) + bias_dy)
        min_len, max_len, span_len = length_span_by_pid[p.pid]
        youth = (max_len - rec['len']) / span_len if span_len > 1e-6 else 0.0
        base, leaf_turn = s32.leaf_joint34(rec['petiole_anchor'], base, p, idx, fam, style, youth=youth)
        angle = rec['angle'] + addrot + bias_angle + leaf_turn
        leaf.set('transform', f'translate({core.fmt(base[0])} {core.fmt(base[1])}) '
                              f'rotate({core.fmt(angle)}) skewX({core.fmt(skew)}) '
                              f'scale({core.fmt(sx)} {core.fmt(sy)})')
        leaf.set('data-study32-projection', fam)
        leaf.set('data-study32-lamina-sx', core.fmt(sx))
        leaf.set('data-study32-lamina-sy', core.fmt(sy))
        leaf.set('data-study32-leaf-height-ratio', core.fmt(style.leaf_shrink))
        curves = s32.petiole_curve34(rec['petiole_anchor'], base, p.pid, idx,
                                    plane, angle, style, away)
        stem.set('d', s23.tapered_outline(curves, rec['petiole_width'], steps=18, profile='petiole'))
        stem.set('data-end', f'{core.fmt(base[0])},{core.fmt(base[1])}')
        stem.set('data-stem-flow', 'study32-three-cubics-c1')
        rec['base'] = base
        rec['petiole_cubics'] = curves
        rec['angle'] = angle
        rec['len'] = round(rec['len'] * hy, 3)
        rec['width'] = round(rec['width'] * wx, 3)
        tr = s26.trait26(p, idx, plane)
        tr['bx'], tr['by'] = base
        tr['L'] *= sy
        tr['W'] *= sx
        tr['camber'] *= sx
        tr['tipx'] *= sx
        tr['angle'] = angle
        rec['global_top'] = s24.leaf_global_min_y(tr)
        petiole_records[(p.pid, idx)].update(base=base, cubics=curves)
        leafstats.append({'pid': p.pid, 'idx': idx, 'family': fam, 'height_ratio': hy,
                          'width_ratio': wx, 'sy': sy, 'sx': sx, 'angle': angle,
                          'base_shift_x': round(base[0] - base31[0], 3),
                          'base_shift_y': round(base[1] - base31[1], 3),
                          'away': away, 'youth': round(youth, 4)})

    # Do NOT mutate flower geometry: only warm/soften white spathe outline.
    flower_borders = 0
    for fl in q['flowers']:
        grp = root.xpath('.//*[local-name()="g" and @data-flower=$x]', x=fl['flower'])
        if len(grp) != 1:
            raise ValueError(f"Invalid spathe group {fl['flower']}")
        paths = [x for x in grp[0] if ET.QName(x).localname == 'path']
        if not paths or paths[0].get('stroke') != core.INK or paths[0].get('stroke-width') != '1.25':
            raise ValueError(f"Unexpected spathe outline {fl['flower']}")
        paths[0].set('stroke', style.spathe_outline)
        paths[0].set('stroke-width', core.fmt(style.spathe_outline_width))
        flower_borders += 1
        fl['nucleus_leaf_top'] = min(z['global_top'] for z in q['leaves'] if z['pid'] == fl['pid'])
        fl['above_own_leaves_by'] = fl['nucleus_leaf_top'] - fl['visual_top']

    # Mature primary curves: change in source records, propagate all attachments.
    old_roots = copy.deepcopy(q['roots'])
    roots_by_id = {z['id']: z for z in q['roots']}
    mature_ids = []
    mature_rank = {}
    for branch in q['roots']:
        if branch['level'] == 0 and bypid[branch['origin']].age > 1.5:
            rank = mature_rank.get(branch['origin'], 0)
            mature_rank[branch['origin']] = rank + 1
            branch['segments'] = s32.root32_primaries(branch, bypid[branch['origin']], rank, style)
            branch['start'] = branch['segments'][0][0]
            branch['end'] = branch['segments'][-1][-1]
            s32.branch_path(root, branch)
            s32.rebuild_tree(root, q['roots'], branch)
            mature_ids.append(branch['id'])
    # Smooth emergence of major secondaries; propagate every descendant.
    # Base and tip remain source-derived; no synthetic root count increase.
    reshaped_secondaries=[]
    for branch in q['roots']:
        if branch['level']!=1 or branch['origin'] not in bypid or bypid[branch['origin']].age<=1.5:
            continue
        parent=roots_by_id.get(branch['parent'])
        candidate=s32.heavy_secondary34(branch,parent,style)
        if candidate is None:continue
        branch['segments']=candidate
        branch['start']=candidate[0][0]
        branch['end']=candidate[-1][-1]
        s32.branch_path(root,branch)
        s32.rebuild_tree(root,q['roots'],branch)
        reshaped_secondaries.append(branch['id'])
    # Crucial: Study31 root hairs aren't in q['roots']; re-anchor them as well.
    rootlets = copy.deepcopy(old['rootlets'])
    s32.rebuild_hairlets(root, rootlets, roots_by_id)

    for el in root.xpath('.//*[local-name()="text"]'):
        if el.text:
            el.text = el.text.replace('STUDY 31 /', 'STUDY 32 /').replace('31 / N=', '32 / N=')
    return dict(root=root,records=q,plants=plants,rootlets=rootlets,leafstats=leafstats,mature_ids=mature_ids,reshaped_secondaries=reshaped_secondaries,old_roots=old_roots,flower_borders=flower_borders,source_collars=invariants,source_water=water,flower_transforms=prior_flower_transforms,base_sha=old["sha"],n=n)

