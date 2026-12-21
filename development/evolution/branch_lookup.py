"""Exact branch lookup acceleration, scoped to one isolated stage32 invocation.
Original branch_path still calculates and writes all geometry.
"""
from collections import defaultdict
from copy import deepcopy
import time
from lxml import etree as ET

QUERY='.//*[local-name()="path" and @data-branch=$x]'
class Lookup:
    def __init__(self,root):
        self.root=root
        self.by_id=defaultdict(list)
        for e in root.xpath('.//*[local-name()="path" and @data-branch]'):
            self.by_id[e.get("data-branch")].append(e)
    def xpath(self,query,**kw):
        if query!=QUERY or set(kw)!={"x"}:raise ValueError("Unexpected branch query")
        return self.by_id.get(kw["x"],[])
    def verify(self):
        actual=defaultdict(list)
        for e in self.root.xpath('.//*[local-name()="path" and @data-branch]'):
            actual[e.get("data-branch")].append(e)
        if actual!=self.by_id:raise ValueError("Branch index invalidated")

def compare(stage, growth, *args, **kwargs):
    # Both runs have detached inputs and no retained renderer state.
    t=time.monotonic();base=stage(*deepcopy(args),**deepcopy(kwargs));old=time.monotonic()-t
    candidate,proof=render(stage,growth,*deepcopy(args),**deepcopy(kwargs))
    new=proof['indexed_seconds']
    calls=proof['branch_lookups'];keys=proof['indexed_keys']
    if ET.tostring(base['root'])!=ET.tostring(candidate['root']):
        raise ValueError('Indexed stage32 SVG bytes changed')
    for k in ('records','rootlets','leafstats','mature_ids','reshaped_secondaries','old_roots','flower_borders','source_collars','source_water','flower_transforms','base_sha','n'):
        if base[k]!=candidate[k]:raise ValueError('Indexed stage32 record changed: '+k)
    return candidate,{'baseline_seconds':round(old,3),'indexed_seconds':new,'branch_lookups':calls,'indexed_keys':keys,'stage_svg_and_records_equal':True}

def render(stage,growth,*args,**kwargs):
    """Single optimized render in the isolated worker; restore on every exit."""
    original=growth.branch_path
    cache=None;calls=0
    def indexed(root,branch):
        nonlocal cache,calls
        if cache is None:cache=Lookup(root)
        elif root is not cache.root:raise ValueError("Unexpected root changed during stage")
        calls+=1
        return original(cache,branch)
    try:
        growth.branch_path=indexed
        t=time.monotonic();candidate=stage(*args,**kwargs)
        if cache is None:raise ValueError("Branch lookup not exercised")
        cache.verify();new=time.monotonic()-t
    finally:
        growth.branch_path=original
    return candidate,{"indexed_seconds":round(new,3),"branch_lookups":calls,"indexed_keys":len(cache.by_id)}
