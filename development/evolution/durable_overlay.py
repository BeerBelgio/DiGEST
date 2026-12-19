"""Add explicit Centric branches to an already verified TEMPORARY F4 copy.
Never modify the frozen application tree. Fail on any unmatched source anchor.
DurableWork, Store IO, origin, receipt and recovery primitives remain original.
"""
from pathlib import Path
def edit(path,changes):
    s=path.read_text()
    for before,after in changes:
        if s.count(before)!=1:raise ValueError("Core overlay anchor mismatch: "+path.name+" / "+before[:100])
        s=s.replace(before,after)
    compile(s,str(path),"exec")
    path.write_text(s)
def apply(core):
    core=Path(core)
    edit(core/"digest_session.py",[
        ("def engine(renderer):\n","def engine(renderer):\n    if renderer=='centric-evolution-b':\n        import centric_session as c\n        return c.engine()\n"),
        ("def make_anchor(doc, state):\n","def make_anchor(doc, state):\n    if type(doc) is dict and doc.get('kind')=='DERIVED_TEST_NOT_LIVE':\n        import centric_session as c\n        return c.make_anchor(doc,state)\n"),
        ("        resolve_input(s,a)\n        doc = {'schema':SCHEMA","        if s['preset']['renderer']=='centric-evolution-b':\n            import centric_session as c\n            return c.build(s,a)\n        resolve_input(s,a)\n        doc = {'schema':SCHEMA"),
        ("        renderer = s['preset']['renderer']\n        if doc['schema']","        renderer = s['preset']['renderer']\n        if renderer=='centric-evolution-b':\n            import centric_session as c\n            return c.load(data,doc)\n        if doc['schema']"),
        ("    a = doc['anchor']\n    if doc['engine']['renderer'] != 'studio37':","    a = doc['anchor']\n    if doc['engine']['renderer']=='centric-evolution-b':\n        import centric_session as c\n        return c.plan(doc,data)\n    if doc['engine']['renderer'] != 'studio37':"),
        ("    renderer = doc['engine']['renderer']\n    if renderer == 'signal-bars':","    renderer = doc['engine']['renderer']\n    if renderer=='centric-evolution-b':\n        import centric_session as c\n        return c.preview(doc,data)\n    if renderer == 'signal-bars':")
    ])
    edit(core/"digest_live.py",[
        ("    if live is None:\n        return\n    p = live.preview","    if live is None:\n        if doc['engine']['renderer']=='centric-evolution-b' and doc['anchor']!={'kind':'none'}:\n            raise Conflict('Centric genesis requires no anchor; historical fork deferred')\n        return\n    p = live.preview"),
        ("    if p.draft.renderer == 'studio37':\n        expected = d.make_anchor","    if p.draft.renderer in ('studio37','centric-evolution-b'):\n        expected = d.make_anchor"),
        ("            if draft.renderer == 'studio37':\n                plan = d.plan","            if draft.renderer == 'centric-evolution-b':\n                import centric_session as c\n                plan=d.plan(draft.session,expected_sha256=draft.sha256)\n                target=d.canonical(plan['input'])\n                c.check_result(doc,r['state'])\n                expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})\n            elif draft.renderer == 'studio37':\n                plan = d.plan")
    ])
    edit(core/"digest_store.py",[
        ("    if renderer=='studio37':\n        plan=d.plan","    if renderer=='centric-evolution-b':\n        import centric_session as ext\n        plan=d.plan(session,expected_sha256=sh)\n        require(d.canonical(r['input'])==d.canonical(plan['input']),'Centric input mismatch')\n        ext.check_result(doc,r['state'])\n        require(r['state']['revision']==n,'Centric revision mismatch')\n        expected.update({k:plan['receipt'][k] for k in ('anchor_sha256','input_sha256','previous_state_sha256')})\n        require('e1_binding' not in p,'Centric E2b not qualified')\n    elif renderer=='studio37':\n        plan=d.plan"),
        ("    if old['engine']['renderer']=='studio37':\n        require(d.canonical(new['anchor'])","    if old['engine']['renderer'] in ('studio37','centric-evolution-b'):\n        require(d.canonical(new['anchor'])")
    ])
