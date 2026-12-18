"""Non-live dual-reader adapter; retains the original renderer and publisher."""
import json
from .snapshot_garden import _render_doc, E
from projection import LABELS, read
from .patrimony_cycle import compact_loc

def review(raw, pin):
    doc=read(raw,pin)
    legacy=json.loads(doc['legacy'])
    metrics=doc['metrics']
    display={k:('N/A' if metrics[k]['value'] is None else str(metrics[k]['value'])+
                (' F' if metrics[k]['mode']=='BASELINE_ONLY' else '')) for k in LABELS}
    display["LOC"] = compact_loc(metrics["LOC"]["value"])
    # Native geometry is unchanged; replace only the panel before strict outlining.
    return _render_doc(legacy, centric=True, profile=E._ReviewProfile.REAL_INFORMATIONAL,
                       patrimony_display=display)
