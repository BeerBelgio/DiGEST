"""FC08 code-only extraction of R4c/Portable pure geometry and planner seams.

The historical CLI, private archives and lifecycle are deliberately excluded.
R4c cost/thresholds unchanged; stateless genesis is one centre nucleus.
Local slots are ordered by stable project identity, never historical PID.
"""
import math,hashlib,copy,re
import numpy as np
from lxml import etree as ET
from . import portable_geometry as PG
NS='{http://www.w3.org/2000/svg}'
X0,Y0=-400,-200; AW,AH=2200,900; WATER=352
POLICY='spatophillium-centric-l4-l3/0.2-experiment'

def need(ok,msg):
    if not ok: raise ValueError(msg)
def xml(b):return ET.fromstring(b,parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
def serial(e):return ET.tostring(e,encoding='utf-8',xml_declaration=True)
def origins(r):return [e for e in r.xpath('.//*[@data-origin]') if not any(a.get('data-origin') is not None for a in e.iterancestors())]
def mask(raw):return PG.mask(raw)

def isolate(root,pid,expanded=False):
    r=ET.Element(root.tag,nsmap=root.nsmap,attrib={k:root.get(k) for k in ('width','height','viewBox')});d=ET.SubElement(r,NS+'defs');frame=root[1];f=ET.SubElement(r,NS+'g',attrib=dict(frame.attrib))
    if expanded:
        r.set('width',str(AW));r.set('height',str(AH));r.set('viewBox',f'{X0} {Y0} {AW} {AH}');f.attrib.pop('clip-path',None)
    for layer in frame:
        if not layer.get('id','').startswith('native-'):continue
        l=ET.SubElement(f,layer.tag,attrib=dict(layer.attrib))
        if expanded:l.attrib.pop('clip-path',None)
        for e in layer:
            if e.get('data-origin')==str(pid):l.append(copy.deepcopy(e))
    rx=re.compile(r'url\(#([^)]*)\)')
    def refs(node):return {m for e in node.iter() for v in e.attrib.values() for m in rx.findall(v)}
    byid={e.get('id'):e for e in root[0] if e.get('id')};todo=refs(f);done=set()
    while todo-done:
        k=sorted(todo-done)[0];need(k in byid,'missing ref');e=copy.deepcopy(byid[k]);d.append(e);done.add(k);todo|=refs(e)
    return serial(r)

def templates(root,anchors):
    ret={}
    for pid,(x,y) in anchors.items():
        a=mask(isolate(root,pid,True));ys,xs=np.where(a);need(len(xs)>0,'empty plant');need(xs.min()>0 and xs.max()<a.shape[1]-1 and ys.min()>0 and ys.max()<a.shape[0]-1,'analysis clipping')
        c=a[:(WATER-Y0)//2];cy,cx=np.where(c);need(len(cx)>0,'empty canopy');l,r=int(cx.min()),int(cx.max()+1);t,b=int(cy.min()),int(cy.max()+1)
        ret[pid]={'mask':c[t:b,l:r],'left':l+X0//2,'top':t,'bounds':[int(xs.min()*2+X0),int(ys.min()*2+Y0),int((xs.max()+1)*2+X0),int((ys.max()+1)*2+Y0)],'anchor':(x,y)}
    return ret

def plan(ts,pinned=None,min_pad=0):
    pinned={} if pinned is None else {int(k):tuple(v) for k,v in pinned.items()}
    need(set(ts)==set(range(len(ts))) and len(ts)>0,'invalid stateless slots')
    need(set(pinned)==set(range(len(pinned))) and set(pinned)<=set(ts),'invalid prior prefix')
    grid=np.zeros(((WATER-Y0)//2,8000),dtype=np.uint8);offset=3500;dxs={};pos={};log=[];pad=min_pad
    def box(pid,dx):
        z=ts[pid];m=z['mask'];x=z['left']+dx//2+offset;y=z['top'];return grid[y:y+m.shape[0],x:x+m.shape[1]],m
    for pid,z in sorted(ts.items()):
        x,y=z['anchor'];side='core';score=ov=near=None
        if pid<1:
            dx=0;need(pid not in pinned or pinned[pid]==(x,y),'genesis anchor changed')
        else:
            lo=min(v[0] for v in pos.values());hi=max(v[0] for v in pos.values());center=ts[0]['anchor'][0]
            if pid in pinned:
                px,py=pinned[pid];d=px-x;need(py==y and d==int(d) and int(d)%2==0,'invalid prior coordinate');dx=int(d);side='left' if px<lo else 'right';need(px<lo or px>hi,'prior not outward frontier')
            else:
                options=[];lc=sum(v['side']=='left' for v in log);rc=sum(v['side']=='right' for v in log)
                for side0,front,sign in [('left',lo,-1),('right',hi,1)]:
                    low,high=sorted([front+sign*40,front+sign*240])
                    for d in range(math.ceil((low-x)/2)*2,math.floor((high-x)/2)*2+1,4):
                        px=x+d;dist=abs(px-front);a,m=box(pid,d)
                        if a.shape!=m.shape:continue
                        overlap=float((m&(a>0)).sum()/m.sum());pressure=0.;mx=z['left']+d//2;my=z['top']
                        for j,od in dxs.items():
                            q=ts[j];qm=q['mask'];qx=q['left']+od//2;qy=q['top'];l,r=max(qx,mx),min(qx+qm.shape[1],mx+m.shape[1]);t,b=max(qy,my),min(qy+qm.shape[0],my+m.shape[0])
                            if l<r and t<b:pressure=max(pressure,float((qm[t-qy:b-qy,l-qx:r-qx]&m[t-my:b-my,l-mx:r-mx]).sum()/qm.sum()))
                        if overlap>.36 or pressure>.30:continue
                        b=z['bounds'];p=max(pad,math.ceil(max(0,405-b[0]-d,b[2]+d+35-1200)/20)*20)
                        imbalance=abs((center-min(lo,px))-(max(hi,px)-center));cnt=abs((lc+(sign<0))-(rc+(sign>0)))
                        jitter=int(hashlib.sha256(f'{POLICY}|{pid}|{d}'.encode()).hexdigest()[:8],16)/0xffffffff
                        sidej=int(hashlib.sha256(f'{POLICY}|{pid}|{side0}'.encode()).hexdigest()[:8],16)/0xffffffff
                        cost=3*max(0,overlap-.10)**2+.16*overlap+2*pressure**2+.0020*(p-pad)+.00007*(dist-72)**2+.0012*imbalance+.012*cnt+.045*jitter+.20*sidej
                        options.append((cost,d,side0,overlap,dist))
                need(options,'no feasible insertion slot '+str(pid));score,dx,side,ov,near=min(options)
        a,m=box(pid,dx);need(a.shape==m.shape,'packing overflow');a+=m;dxs[pid]=dx;pos[pid]=(x+dx,y);b=z['bounds'];pad=max(pad,math.ceil(max(0,405-b[0]-dx,b[2]+dx+35-1200)/20)*20)
        log.append({'pid':pid,'anchor':list(pos[pid]),'dx':dx,'side':side,'pad':pad,'cost':score,'overlap_on_insert_pct':None if ov is None else round(ov*100,2),'nearest_x':near})
    return dxs,pos,log

def extents(ts,n,log,previous=None):
    l,t,r,b=previous or (0,0,1200,530);pad=max(-l,r-1200,log[n-1]['pad']);return (-pad,min(t,0,math.floor((min(ts[i]['bounds'][1] for i in range(n))-16)/20)*20),1200+pad,max(b,530,math.ceil((max(ts[i]['bounds'][3] for i in range(n))+16)/20)*20))

def compose(source,n,dxs,ext):
    l,t,r,b=ext;w=r-l;h=b-t;root=xml(source);f=root[1];defs=root[0]
    for el in origins(root):
        dx=dxs[int(el.get('data-origin'))]
        if dx:el.set('transform',f'translate({dx} 0)'+(' '+el.get('transform') if el.get('transform') else ''))
    root.set('width',str(w));root.set('height',str(h));root.set('viewBox',f'{l} {t} {w} {h}');root.set('aria-label','FC08 SYNTHETIC CENTRIC EXPANSION')
    corner=defs.xpath('./*[@id="corner-clip"]/*')[0];corner.set('x',str(l));corner.set('y',str(t));corner.set('width',str(w));corner.set('height',str(h))
    clip=defs.xpath('./*[@id="native-water-clip"]/*')[0];clip.set('x',str(l+370));clip.set('width',str(w-380));clip.set('height',str(b-348))
    rects=f.findall(NS+'rect');need(len(rects)==3,'unexpected frame rects')
    for el in rects:el.set('x',str(l));el.set('width',str(w))
    rects[0].set('y',str(t));rects[0].set('height',str(h));rects[1].set('height',str(b-WATER));rects[2].set('y',str(b-54))
    cap=f.xpath('./*[@id="study30-water-surface-cap"]')[0];line=f.xpath('./*[@data-water-profile]')[0];d=line.get('d');need(d.startswith('M 0 352.29') and d.endswith('L 1200 350.65'),'unexpected water path')
    if l<0:
        left=' '.join(f'{"M" if x==l else "L"} {x} {352+1.1*math.sin(x/39)+.29*math.exp(x/35):.2f}' for x in range(l,0,10));d=left+' L'+d[1:]
    if r>1200:d+=' '+' '.join(f'L {x} {352+1.1*math.sin((x-1200)/39)-1.35*math.exp(-(x-1200)/35):.2f}' for x in range(1210,r+1,10))
    line.set('d',d);cap.set('d',d+f' L {r} 352 L {l} 352 Z')
    panel=[el for el in f if el.tag==NS+'g' and (el.get('aria-label','').startswith('FUN IS A SERIOUS THING') or any(t.text=='RELEASES' for t in el.findall(NS+'text')))];need(len(panel)==2,'panel shape changed')
    if l:
        for el in panel:el.set('transform',f'translate({l} 0)'+(' '+el.get('transform') if el.get('transform') else ''))
    return serial(root)

def validate_bounds(ts,dxs,n,e):
    l,t,r,b=e
    need(all(ts[i]['bounds'][0]+dxs[i]>=l+370 and ts[i]['bounds'][2]+dxs[i]<=r-10 and ts[i]['bounds'][1]>=t and ts[i]['bounds'][3]<=b for i in range(n)),'geometry outside protected field')

def check_geometry(old,new,n,dxs):
    a=origins(xml(old));b=origins(xml(new));need(len(a)==len(b) and {int(e.get('data-origin')) for e in b}==set(range(n)),'roster changed')
    for x,y in zip(a,b):
        pid=int(x.get('data-origin'));dx=dxs[pid];need(x.get('data-origin')==y.get('data-origin'),'PID order changed')
        if dx:
            p=f'translate({dx} 0)';tr=y.get('transform','');need(tr.startswith(p),'wrong translation');tail=tr[len(p):].lstrip()
            if tail:y.set('transform',tail)
            else:y.attrib.pop('transform',None)
        need(ET.tostring(x,method='c14n')==ET.tostring(y,method='c14n'),'botanical geometry changed')

def metrics(raw,n):
    r=xml(raw);top=int(r.get('viewBox').split()[1]);M=np.stack([mask(isolate(r,i)) for i in range(n)]);m=M[:,:int((352-top)/2),:];total=m.sum(0);areas=m.sum((1,2));excl=(m&(total==1)).sum((1,2));need(np.all(areas>0),'empty plant');return {'overlap_pct':round(100*(total>=2).sum()/(total>0).sum(),2),'mean_exclusive_pct':round(100*float(np.mean(excl/areas)),2),'min_exclusive_pct':round(100*float(np.min(excl/areas)),2),'areas_px':areas.tolist(),'exclusive_pct':np.round(100*excl/areas,2).tolist()}
