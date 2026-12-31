"""Exact packed-mask alternative to the existing full mask stack; lab only."""
import numpy as np

def packed_metrics(C, raw, n):
    root=C.xml(raw)
    top=int(root.get("viewBox").split()[1])
    rows=int((352-top)/2)
    packed=[]; areas=[]; total=None
    for i in range(n):
        mask=C.mask(C.isolate(root,i))[:rows,:]
        if total is None:
            total=np.zeros(mask.shape,dtype=np.uint16)
        total+=mask
        areas.append(int(mask.sum()))
        packed.append(np.packbits(mask,axis=None))
    C.need(all(a>0 for a in areas),"empty plant")
    exclusive=total==1
    excl=np.array([int((np.unpackbits(p,count=total.size).reshape(total.shape).astype(bool)&exclusive).sum()) for p in packed])
    areas=np.array(areas)
    return {"overlap_pct":round(100*(total>=2).sum()/(total>0).sum(),2),
            "mean_exclusive_pct":round(100*float(np.mean(excl/areas)),2),
            "min_exclusive_pct":round(100*float(np.min(excl/areas)),2),
            "areas_px":areas.tolist(),"exclusive_pct":np.round(100*excl/areas,2).tolist()}
