"""Private SVG subset occupancy estimator. No Cairo/Pillow; not a visual SVG renderer.
Flatten absolute M/L/Q/C/Z curves, handle affine transforms and clipPaths;
sample geometric interiors at pixel centres. Alpha edges/antialiasing are approximate.
Fail closed for unsupported geometry. For synthetic DiGEST inputs only.
"""
import math,re
from functools import lru_cache
import numpy as np
import shapely
from shapely.geometry import Polygon,LineString,box,GeometryCollection
from shapely.affinity import affine_transform
from lxml import etree as ET
NS='{http://www.w3.org/2000/svg}'
NUM=r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?'
TOK=re.compile(r'[MLCQZ]|'+NUM)
IDENT=(1.,0.,0.,1.,0.,0.)
def require(c,m):
    if not c:raise ValueError('portable geometry: '+m)
def nums(s):
    require(not re.sub(NUM,'',s).strip(' ,\t\r\n'),'invalid numbers');return [float(x) for x in re.findall(NUM,s)]
def mul(a,b):
    A,B,C,D,E,F=a;g,h,i,j,k,l=b
    return (A*g+B*i,A*h+B*j,C*g+D*i,C*h+D*j,A*k+B*l+E,C*k+D*l+F)
@lru_cache(maxsize=4096)
def transform(s):
    m=IDENT;parts=re.findall(r'([A-Za-z]+)\(([^()]*)\)',s);require(not re.sub(r'[A-Za-z]+\([^()]*\)','',s).strip(' ,'),'invalid transform')
    for k,arg in parts:
        v=nums(arg)
        if k=='translate' and len(v) in (1,2):q=(1,0,0,1,v[0],v[1] if len(v)==2 else 0)
        elif k=='scale' and len(v) in (1,2):q=(v[0],0,0,v[-1],0,0)
        elif k=='rotate' and len(v) in (1,3):
            c=math.cos(math.radians(v[0]));t=math.sin(math.radians(v[0]));q=(c,-t,t,c,0,0)
            if len(v)==3:q=mul(mul((1,0,0,1,v[1],v[2]),q),(1,0,0,1,-v[1],-v[2]))
        elif k=='skewX' and len(v)==1:q=(1,math.tan(math.radians(v[0])),0,1,0,0)
        elif k=='matrix' and len(v)==6:q=(v[0],v[2],v[1],v[3],v[4],v[5])
        else:raise ValueError('unsupported transform '+k)
        m=mul(m,q)
    return m
@lru_cache(maxsize=8192)
def subpaths(d):
    require(not TOK.sub('',d).strip(' ,\t\r\n'),'unsupported path command');t=TOK.findall(d);i=0;cmd=None;p=None;pts=[];out=[]
    while i<len(t):
        if t[i] in ('M','L','Q','C','Z'):cmd=t[i];i+=1
        require(cmd is not None,'path command missing')
        if cmd=='Z':
            require(len(pts)>=2,'empty close');out.append((tuple(pts+[pts[0]]),True));p=pts[0];pts=[];cmd=None;continue
        n={'M':2,'L':2,'Q':4,'C':6}[cmd];require(i+n<=len(t),'truncated path');v=list(map(float,t[i:i+n]));i+=n;end=tuple(v[-2:]);
        if cmd=='M':
            if pts:out.append((tuple(pts),False))
            pts=[end];cmd='L'
        elif cmd=='L':require(p is not None,'line before move');pts.append(end)
        else:
            require(p is not None,'curve before move');c=[p]+[tuple(v[j:j+2]) for j in range(0,n,2)];length=sum(math.dist(a,b) for a,b in zip(c,c[1:]));steps=max(4,min(128,math.ceil(length/1.5)))
            for k in range(1,steps+1):
                u=k/steps;w=1-u
                co=(w*w,2*w*u,u*u) if cmd=='Q' else (w**3,3*w*w*u,3*w*u*u,u**3)
                pts.append(tuple(sum(a[j]*b for a,b in zip(c,co)) for j in (0,1)))
        p=end
    if pts:out.append((tuple(pts),False))
    return tuple(out)
def paths(e):
    tag=e.tag.split('}')[-1]
    if tag=='path':return subpaths(e.get('d',''))
    if tag in ('polyline','polygon'):
        v=nums(e.get('points',''));require(len(v)%2==0,'bad points');p=tuple(zip(v[::2],v[1::2]));return ((p+(p[:1] if tag=='polygon' else ()),tag=='polygon'),)
    if tag=='rect':
        x,y,w,h=[float(e.get(k,'0')) for k in ('x','y','width','height')];require(w>=0 and h>=0,'bad rect');return ((((x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)),True),)
    raise ValueError('unsupported shape '+tag)
def geom(e,m,style,clip=False):
    pp=paths(e);parts=[]
    if clip or style.get('fill','black')!='none':
        for p,c in pp:
            if len(p)>=3:
                g=Polygon(p)
                if not g.is_valid:g=shapely.make_valid(g)
                if not g.is_empty and g.area>0:parts.append((affine_transform(g,m),float(style.get('fill-opacity',1))))
    if not clip and style.get('stroke','none')!='none':
        w=float(style.get('stroke-width',1));require(w>=0,'negative stroke');cap={'butt':2,'round':1,'square':3}[style.get('stroke-linecap','butt')];join={'miter':2,'round':1,'bevel':3}[style.get('stroke-linejoin','miter')]
        if w>0:
            for p,c in pp:
                if len(p)>=2:parts.append((affine_transform(LineString(p).buffer(w/2,quad_segs=6,cap_style=cap,join_style=join,mitre_limit=4),m),float(style.get('stroke-opacity',1))))
    return parts

def mask(raw):
    r=ET.fromstring(raw,parser=ET.XMLParser(resolve_entities=False,no_network=True));x,y,w,h=nums(r.get('viewBox'));W,H=int(w)//2,int(h)//2;require(W>0 and H>0 and W*H<=4_000_000,'grid limit');stepx=w/W;stepy=h/H;X=x+(np.arange(W)+.5)*stepx;Y=y+(np.arange(H)+.5)*stepy;defs={e.get('id'):e for e in r[0] if e.get('id')};styles=('fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','fill-opacity','stroke-opacity');canvas=np.zeros((H,W),np.float32)
    def paint(dest,g,alpha):
        if g.is_empty or alpha<=0:return
        a,b,c,d=g.bounds;l=max(0,int(math.floor((a-x)/stepx)));rr=min(W,int(math.ceil((c-x)/stepx)));t=max(0,int(math.floor((b-y)/stepy)));bb=min(H,int(math.ceil((d-y)/stepy)))
        if l>=rr or t>=bb:return
        z=dest[t:bb,l:rr];inside=shapely.intersects_xy(g,X[l:rr][None,:],Y[t:bb,None]);z[inside]+= (1-z[inside])*alpha
    def walk(e,dest,parent,style):
        if e.get('display')=='none' or e.get('visibility')=='hidden':return
        require(e.get('filter') is None and e.get('mask') is None and e.get('style') is None,'unsupported effects');m=mul(parent,transform(e.get('transform','')));s=style|{k:e.get(k) for k in styles if e.get(k) is not None};o=float(e.get('opacity',1));require(0<=o<=1,'opacity');
        if o==0:return
        cp=e.get('clip-path');layer=dest if not cp and o==1 else np.zeros_like(dest);tag=e.tag.split('}')[-1]
        if tag=='g':
            for ch in e:walk(ch,layer,m,s)
        else:
            require(tag in ('path','polyline','polygon','rect'),'unexpected element '+tag)
            for g,a in geom(e,m,s):paint(layer,g,a)
        if cp:
            key=re.fullmatch(r'url\(#([^)]*)\)',cp);require(key is not None and key[1] in defs,'clip reference');cl=defs[key[1]];require(cl.get('clipPathUnits','userSpaceOnUse')=='userSpaceOnUse','unsupported clip units');cm=mul(m,transform(cl.get('transform','')));cmask=np.zeros_like(dest)
            for ch in cl:
                for g,a in geom(ch,mul(cm,transform(ch.get('transform',''))),{},True):paint(cmask,g,1)
            layer*=cmask
        if layer is not dest:dest+=(1-dest)*layer*o
    walk(r[1],canvas,IDENT,{})
    return canvas>=.5
