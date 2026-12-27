"""World XY in metres to an editable proposal mask on a registered SWMM sheet."""
import math
from PIL import Image
from paint_mesh import check, finite, cross
from ps_feedback import _polygons, _ring, MAP_FACTORS, _validate_input

SCHEMA='Flowline.proposal/1'
SAMPLES=8
MAX_TRIANGLES=100000
PAGES=('02-Impervious','09-Landscape')

def layout(book,page,dpi):
    check(page in PAGES and dpi in (150,300))
    check(book.mapunit in MAP_FACTORS,'请指定米或英尺地图单位','Set map units to metres or feet')
    _validate_input(book)
    sheet=book.page(page)
    size={150:(2480,1754),300:(4961,3509)}[dpi]
    rings=_polygons(book,sheet,size)
    scale=math.sqrt(MAP_FACTORS[book.mapunit])
    model=[];pixels=[]
    for k,poly in book.poly.items():
        model.extend((x*scale,y*scale)for x,y in _ring(poly))
        pixels.extend(rings[k])
    check(len(pixels)==len(model))
    xs,ys=zip(*model);u,v=zip(*pixels)
    x0=min(xs);y0=max(ys);u0=min(u);v0=min(v)
    sx=(max(u)-u0)/(max(xs)-x0);sy=(max(v)-v0)/(y0-min(ys))
    def xy(x,y):return u0+(x-x0)*sx,v0+(y0-y)*sy
    check(max(math.dist(xy(*p),q)for p,q in zip(model,pixels))<.02,
          '地表与底图配准超差','Sheet registration exceeds tolerance')
    return dict(size=size,project=xy,cell_m2=1/(sx*sy),map_box=(u0,v0,max(u),max(v)))

def _merge(hits):
    """Return disjoint horizontal spans using the largest opacity at each point."""
    from heapq import heappop,heappush
    running=[]
    start=None
    for x,r,opacity in sorted(hits):
        while running and running[0][1]<=x:
            a,stop=heappop(running)
            if stop>start:
                yield start,stop,-a
                start=stop
        if running and x>start:yield start,x,-running[0][0]
        start=x
        heappush(running,(-opacity,r))
    while running:
        a,stop=heappop(running)
        if stop>start:
            yield start,stop,-a
            start=stop

def _draw(size,triangles,*,factor=SAMPLES):
    # Integrate spans instead of expanding the entire mask by the sample factor.
    # Split at every vertex Y and strip boundary. Within each strip a triangle's
    # width is affine, so midpoint integration preserves its area before rounding.
    width,height=size
    lo=min(x for _,t in triangles for x,_ in t)
    hi=max(x for _,t in triangles for x,_ in t)
    start=min(y for _,t in triangles for _,y in t)
    stop=max(y for _,t in triangles for _,y in t)
    check(0<=lo<hi<=width and 0<=start<stop<=height,
          '笔触超出图纸，请检查模型的单位与位置','Proposal falls off the sheet. Check coordinates and units.')
    left=math.floor(lo);right=math.ceil(hi)
    changes={}
    for i,(alpha,tri) in enumerate(triangles):
        (x0,y0),(x1,y1),(x2,y2)=sorted(tri,key=lambda p:p[1])
        if y0>=y2:continue
        for xa,ya,xb,yb in ((x0,y0,x1,y1),(x1,y1,x2,y2)):
            if ya>=yb:continue
            changes.setdefault(ya,[]).append((i,(alpha,x0-left,y0,(x2-x0)/(y2-y0),xa-left,ya,(xb-xa)/(yb-ya))))
        changes.setdefault(y2,[]).append((i,None))
    top=math.floor(start);floor=math.ceil(stop)
    ticks=sorted(set(changes).union(k/factor for k in range(top*factor,floor*factor+1)))
    span=right-left
    result=bytearray(span*(floor-top))
    active={};cost=0
    for a,b in zip(ticks,ticks[1:]):
        for key,record in changes.get(a,()):
            if record:active[key]=record
            else:active.pop(key,None)
        if a==int(a):diff=[0.]*(span+2)
        if active:
            cost+=len(active)
            check(cost<=3500000,'笔触过于密集，请简化面或降低分辨率','Too many overlapping edges. Simplify or use a lower resolution.')
            hits=[]
            y=(b+a)*.5
            for alpha,x0,y0,k0,x1,y1,k1 in active.values():
                x=x0+(y-y0)*k0;u=x1+(y-y1)*k1
                if x>u:x,u=u,x
                if u-x>1e-12:hits.append((max(0.,x),min(span,u),alpha))
            for x,u,alpha in _merge(hits):
                # Fractional coverage at both horizontal endpoints; a difference
                # array holds the interior so large filled faces stay inexpensive.
                ink=(b-a)*alpha
                i=int(x);j=int(u)
                diff[i]+=(1-(x-i))*ink
                diff[i+1]+=(x-i)*ink
                diff[j]-=(1-(u-j))*ink
                diff[j+1]-=(u-j)*ink
        if b==int(b):
            pos=(int(b)-1-top)*span
            c=0.
            for col in range(span):
                c+=diff[col]
                result[pos+col]=min(255,max(0,int(c+.5000000001)))
    mask=Image.new('L',size)
    mask.paste(Image.frombytes('L',(span,floor-top),bytes(result)),(left,top))
    return mask

def paint(book,doc,page,dpi):
    check(doc.get('schema')==SCHEMA and doc.get('units')=='m')
    rows=doc['triangles']
    check(type(rows)is list and 0<len(rows)<=MAX_TRIANGLES,'需要 1 至 100,000 个有效笔触三角面','Use 1 to 100,000 painted triangles')
    fmt=layout(book,page,dpi)
    triangles=[];raw=[];weighted=[]
    x0,y0,x1,y1=fmt['map_box']
    margin=max(12,(x1-x0)*.08,(y1-y0)*.08)
    for row in rows:
        t=row['xy'];alpha=row['alpha']
        check(type(alpha)is int and 1<=alpha<=255)
        check(len(t)==3 and all(len(p)==2 and all(map(finite,p)) for p in t))
        area=abs(cross(*t))*.5
        check(area>1e-12,'存在无投影面积的笔触面','A face projects to zero area')
        pts=[fmt['project'](*p)for p in t]
        check(all(x0-margin<=x<=x1+margin and y0-margin<=y<=y1+margin for x,y in pts),
              '笔触离场地太远，请检查单位、原点和模型的水平位置',
              'Paint extends too far from the site. Check units, origin and horizontal placement.')
        triangles.append((alpha,pts))
        raw.append(area);weighted.append(area*alpha/255)
    mask=_draw(fmt['size'],triangles)
    hist=mask.histogram()
    pixels=sum(i*n for i,n in enumerate(hist))/255
    check(pixels>0,'笔触细于当前网格，请提高图纸分辨率','No pixels resolved. Increase sheet resolution.')
    stats=dict(triangles=len(rows),projected_m2=math.fsum(raw),weighted_m2=math.fsum(weighted),
               cell_m2=fmt['cell_m2'],ink_m2=pixels*fmt['cell_m2'],samples=SAMPLES,
               alpha_levels=sum(bool(x) for x in hist[1:]))
    return mask,stats
