"""Native botanical routines extracted and pruned from original Study 20.
Not a raster or SVG-template dependency. Internal engine module.
"""
from __future__ import annotations
from dataclasses import dataclass
from lxml import etree as ET
import copy,hashlib,math

NS='{http://www.w3.org/2000/svg}'


BG='#F5F2EB'


WATER='#D8EEF7'


INK='#1C1713'


DARK='#3F7446'


MID='#6A9E5D'


LIGHT='#88B774'


BONE='#E8DDC8'


ORANGE='#EC6B2D'


LAYERS=('native-roots','native-stems-back','native-leaves-back','native-stems-mid','native-leaves-mid','native-peduncles','native-stems-front','native-leaves-front','native-spathes')


PLANE=('back','mid','front')


@dataclass(frozen=True)
class Plant:
    pid:int
    x:float
    y:float
    age:float
    def vigor(self):return 1.-math.exp(-self.age/3.8)
    def nleaves(self):return 3+round(2.4*(1-math.exp(-self.age/3.0)))


FIXED=[Plant(i,x,y,age) for i,x,y,age in [
    (0,692,354,9.), (1,622,342,4.), (2,760,351,1.1), (3,541,359,6.7),
    (4,832,343,.35), (5,463,345,2.2), (6,931,359,5.5), (7,1048,350,1.5)]]


def rand(*keys):
    raw='|'.join(map(str,keys)).encode()
    return int.from_bytes(hashlib.blake2s(raw,digest_size=8).digest(),'big') / (2**64-1)


def jitter(scale,*keys):return scale*(2*rand(*keys)-1)


def clamp(v,a,b):return max(a,min(b,v))


def fmt(a):return f'{a:.2f}'.rstrip('0').rstrip('.') if isinstance(a,float) else str(a)


def make(tag,parent,**attrs):
    v=ET.SubElement(parent,NS+tag)
    for k,val in attrs.items():v.set(k.replace('_','-'),fmt(val) if isinstance(val,(int,float)) else str(val))
    return v


def cx(p,t):return (1-t)**3*p[0][0]+3*(1-t)**2*t*p[1][0]+3*(1-t)*t*t*p[2][0]+t**3*p[3][0]


def cy(p,t):return (1-t)**3*p[0][1]+3*(1-t)**2*t*p[1][1]+3*(1-t)*t*t*p[2][1]+t**3*p[3][1]


def cubic_tangent(p,t):
    x=3*(1-t)**2*(p[1][0]-p[0][0])+6*(1-t)*t*(p[2][0]-p[1][0])+3*t*t*(p[3][0]-p[2][0])
    y=3*(1-t)**2*(p[1][1]-p[0][1])+6*(1-t)*t*(p[2][1]-p[1][1])+3*t*t*(p[3][1]-p[2][1])
    return x,y


def path_cubic(p):return (f'M {fmt(p[0][0])} {fmt(p[0][1])} C '+ ' '.join(f'{fmt(q[0])} {fmt(q[1])}' for q in p[1:]))


def smooth_closed(pts):
    # Catmull-Rom closed contour -> smooth cubic, no copied curves.
    n=len(pts); segments=[f'M {fmt(pts[0][0])} {fmt(pts[0][1])}']
    for i in range(n):
        p0,p1,p2,p3=pts[(i-1)%n],pts[i],pts[(i+1)%n],pts[(i+2)%n]
        c1=(p1[0]+(p2[0]-p0[0])/6,p1[1]+(p2[1]-p0[1])/6)
        c2=(p2[0]-(p3[0]-p1[0])/6,p2[1]-(p3[1]-p1[1])/6)
        segments.append(f'C {fmt(c1[0])} {fmt(c1[1])} {fmt(c2[0])} {fmt(c2[1])} {fmt(p2[0])} {fmt(p2[1])}')
    return ' '.join(segments)+' Z'


def root_nodes(n):
    if n==1:return [Plant(0,805,353,9.0)]
    if n==5:
        # Reflow only for the sparse isolated fixtures, not a claim of project stability.
        keep=[5,3,0,6,7];xs=(500,590,745,880,1050);ys=(350,358,352,356,348)
        return [Plant(i,xs[i],ys[i],FIXED[d].age) for i,d in enumerate(keep)]
    if n==8:return FIXED[:]
    if n==12:
        nodes=FIXED[:]
        # Append low-vigor shoots into measured inter-node spaces, WITHOUT moving the first 8.
        for i,x,y,a in [(8,994,347,.7),(9,882,349,.95),(10,503,351,.5),(11,1097,346,.75)]:
            nodes.append(Plant(i,x,y,a))
        return nodes
    raise ValueError(n)


def leaf_morph(plant,leafidx,plane):
    v=plant.vigor()
    count=plant.nleaves()
    ratio=(leafidx+.5)/count
    # Native trait values depend on index, not on n or currently discovered group count.
    corelen=55+74*v
    L=(corelen*(.72+.44*rand('leafL',plant.pid,leafidx))) * (.96 if plane=='back' else 1.04 if plane=='front' else 1.)
    ratio_w=.31+.065*rand('wide',plant.pid,leafidx)
    W=L*ratio_w*(.68+.42*rand('width',plant.pid,leafidx))
    # Leaf scale governed by root maturity. Young roots never support dominant leaves.
    if plant.age<1.5: L=min(L,72); W=min(W,16.8)
    angle=clamp(jitter(49,'leafdir',plant.pid,leafidx)+ (ratio-.5)*29, -61,61)
    if plane=='back': angle+=jitter(10,'far',plant.pid,leafidx)
    ff=[1.,.80,.58][int(rand('side',plant.pid,leafidx)*3)]
    W*=ff  # foreshortening native in geometry, not a clone transform
    camber=jitter(.19,'bend',plant.pid,leafidx)*L
    asym=.7+rand('asym',plant.pid,leafidx)*.55
    mid_x=camber; tip_x=camber + jitter(8,'tip',plant.pid,leafidx)
    # base positions all attach to own nucleus via a newly calculated petiole
    spread=(-1+2*ratio)*(34+15*v)
    bx=clamp(plant.x+spread+jitter(21,'baseX',plant.pid,leafidx),425,1150)
    by=plant.y-(57+72*v) + jitter(32,'baseY',plant.pid,leafidx) + (10 if plane=='back' else -8 if plane=='front' else 0)
    by=clamp(by,190,316)
    return dict(L=L,W=W,angle=angle,asym=asym,camber=camber,tipx=tip_x,bx=bx,by=by,ff=ff)


def generate_leaf(root,defs,layers,plant,idx,plane,traits,records):
    L=traits['L']; W=traits['W']; tipx=traits['tipx']; camber=traits['camber']; theta=math.radians(traits['angle'])
    bx,by=traits['bx'],traits['by']
    # Local silhouette: 33 stations, asymmetric tapered leaf with nonlinear arc/width.
    station=[]
    for k in range(33):
        t=k/32
        central=camber*(3*t*t-2*t*t*t)+(tipx-camber)*t*t
        sweep=math.sin(math.pi*t)**.81 * (.85+.27*t)
        variation=(1+.055*math.sin(2.5*math.pi*t+3*rand('ruffle',plant.pid,idx)))
        width=W*sweep*variation
        station.append((t,central,width))
    left=[(c-w*(.87+.20*traits['asym']),-t*L) for t,c,w in station]
    right=[(c+w*(1.25-.24*traits['asym']),-t*L) for t,c,w in reversed(station)]
    contour=smooth_closed(left+right)
    key=f'n20-leaf-{plant.pid}-{idx}'
    clip=make('clipPath',defs,id='clip-'+key,clipPathUnits='userSpaceOnUse')
    make('path',clip,d=contour)
    # Petiole tangent steered toward leaf midrib normal at its origin; single anchored Bezier.
    bend=jitter(15,'petiole',plant.pid,idx)
    start=(plant.x,plant.y); end=(bx,by)
    delta=end[1]-start[1]
    pet=((start), (start[0]+bend*.3,start[1]+delta*.32), (end[0]+bend*.3,end[1]+(start[1]-end[1])*.32), end)
    stem=make('path',layers['native-stems-'+plane],d=path_cubic(pet),fill='none',stroke=DARK if plane!='back' else MID,
              stroke_width=2.1 if plane=='front' else 1.65,stroke_linecap='round',
              data_origin=plant.pid,data_leaf_attachment=key,data_start=f'{fmt(start[0])},{fmt(start[1])}',data_end=f'{fmt(bx)},{fmt(by)}')
    leaf=make('g',layers['native-leaves-'+plane],id=key,data_origin=plant.pid,data_leaf=key,data_depth=plane,
              transform=f'translate({fmt(bx)} {fmt(by)}) rotate({fmt(traits["angle"])})')
    palette={'front':[DARK,MID],'mid':[MID,DARK,LIGHT],'back':[LIGHT,MID]}
    fill=palette[plane][int(rand('palette',plant.pid,idx)*len(palette[plane]))]
    make('path',leaf,d=contour,fill=fill,stroke=INK,stroke_width=.85 if plane!='back' else .63)
    interior=make('g',leaf,clip_path='url(#clip-'+key+')')
    # Midrib is genuinely contained in the exact lamina boundary.
    d=f'M 0 0 C {fmt(camber*.07)} {fmt(-L*.28)} {fmt(camber*.8)} {fmt(-L*.70)} {fmt(tipx)} {fmt(-L*.97)}'
    make('path',interior,d=d,fill='none',stroke=LIGHT if fill==DARK else DARK,stroke_width=.95,opacity=.72)
    # Native pinnate side veins: originate along curved midrib and stop inside actual envelope.
    for m in range(1,8):
        t=.16+.103*m
        c=camber*(3*t*t-2*t*t*t)+(tipx-camber)*t*t
        width=W*math.sin(math.pi*t)**.81*(.85+.27*t)
        for side in (-1,1):
            endx=c+side*width*(.70+.12*rand('v_end',plant.pid,idx,m,side))
            yy=-t*L; endy=-(min(.97,t+.085))*L
            vein=f'M {fmt(c)} {fmt(yy)} Q {fmt(c+side*width*.45)} {fmt(yy-L*.018)} {fmt(endx)} {fmt(endy)}'
            make('path',interior,d=vein,fill='none',stroke=LIGHT if fill==DARK else DARK,stroke_width=.48,opacity=.55)
    # Fold: front/back face internal (not a photographic gradient).
    if traits['ff']<.7:
        folded=[(c+(w*.18 if traits['ff']<.6 else w*.28),-t*L) for t,c,w in station[3:-2]]
        if len(folded)>1:
            vals=' '.join(f'{fmt(x)},{fmt(y)}' for x,y in folded)
            make('polyline',interior,points=vals,fill='none',stroke=BONE,stroke_width=.85,opacity=.65)
    records['leaves'].append(dict(pid=plant.pid,idx=idx,plane=plane,key=key,base=(bx,by),root=(plant.x,plant.y),len=round(L,2),width=round(W,2),angle=round(traits['angle'],2)))


def bezier_point(curve,t):return (cx(curve,t),cy(curve,t))


def taper_polygon(curve,width,steps=14):
    center=[bezier_point(curve,k/steps) for k in range(steps+1)]
    left=[];right=[]
    for k,p in enumerate(center):
        t=k/steps
        xx,yy=cubic_tangent(curve,t)
        r=math.hypot(xx,yy) or 1
        nx,ny=-yy/r,xx/r
        half=max(.07, width*(1-t)**.82*.5)
        left.append((p[0]+nx*half,p[1]+ny*half));right.append((p[0]-nx*half,p[1]-ny*half))
    return 'M '+' L '.join(f'{fmt(x)} {fmt(y)}' for x,y in left+list(reversed(right)))+' Z'


def root_primitive(parent,plant,curve,level,k,parent_id,records,attachment_t=None):
    rid=f'root-{plant.pid}-{level}-{k}'
    thick=(3.15 if level==0 else 1.45 if level==1 else .78)*(0.72+.28*plant.vigor())
    col=DARK if level<=1 else MID
    make('path',parent,d=taper_polygon(curve,thick),fill=col,opacity='.90' if level==0 else '.73' if level==1 else '.57',
         data_origin=plant.pid,data_branch=rid,data_parent_branch=parent_id or 'nucleus',
         data_branch_start=f'{fmt(curve[0][0])},{fmt(curve[0][1])}')
    records['roots'].append(dict(origin=plant.pid,id=rid,parent=parent_id,level=level,start=curve[0],end=curve[3],curve=curve,attachment_t=attachment_t))
    return rid


def generate_flower(layers,plant,records):
    # Never create detached spathes: every flower is rooted to a mature node.
    if plant.age<1.0:return
    v=plant.vigor(); fid=f'n20-flower-{plant.pid}'
    x=clamp(plant.x+jitter(28,'flowerBaseX',plant.pid),416,1134)
    y=plant.y-(97+62*v)+jitter(17,'flowerBaseY',plant.pid)
    y=clamp(y,155,242)
    curve=((plant.x,plant.y),(plant.x+jitter(15,'flowerStem',plant.pid),plant.y-55),
           (x+jitter(17,'flowerStemb',plant.pid),y+24),(x,y))
    make('path',layers['native-peduncles'],d=path_cubic(curve),fill='none',stroke=DARK,stroke_width=2.0,
         data_origin=plant.pid,data_flower=fid,data_peduncle_start=f'{fmt(plant.x)},{fmt(plant.y)}',data_peduncle_end=f'{fmt(x)},{fmt(y)}')
    L=(40+30*v)*(0.85+.2*rand('flowerH',plant.pid));W=L*(.32+.09*rand('flowerW',plant.pid))
    angle=jitter(25,'flowerAngle',plant.pid)
    grp=make('g',layers['native-spathes'],data_origin=plant.pid,data_flower=fid,transform=f'translate({fmt(x)} {fmt(y)}) rotate({fmt(angle)})')
    # Whorled single spathe outline with asymmetry, not a multi-petal flower.
    d=(f'M 0 0 C {fmt(-W*1.15)} {fmt(-L*.33)} {fmt(-W*.95)} {fmt(-L*.85)} '
       f'{fmt(W*.02)} {fmt(-L)} C {fmt(W*.90)} {fmt(-L*.78)} '
       f'{fmt(W*1.25)} {fmt(-L*.32)} 0 0 Z')
    make('path',grp,d=d,fill=BG,stroke=INK,stroke_width=1.25)
    make('path',grp,d=f'M 0 -3 Q {fmt(W*.02)} {fmt(-L*.47)} {fmt(W*.04)} {fmt(-L*.84)}',
         fill='none',stroke=DARK,opacity=.55,stroke_width=.6)
    make('path',grp,d=f'M 0 {fmt(-L*.18)} Q {fmt(-W*.03)} {fmt(-L*.46)} {fmt(W*.06)} {fmt(-L*.67)}',
         fill='none',stroke=ORANGE,stroke_width=4.2,stroke_linecap='round')
    records['flowers'].append(dict(pid=plant.pid,flower=fid,root=(plant.x,plant.y),tip=(x,y),age=plant.age))
