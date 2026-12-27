"""Collision-aware plan symbols. Coordinates are the existing landscape sheet transform."""
from __future__ import annotations

import math
from collections import defaultdict
from functools import lru_cache

@lru_cache(maxsize=1)
def _font():
    try:
        from PIL import ImageFont
        from sheet import FONTS
        return ImageFont.truetype(str(FONTS/'msyhbd.ttc'),128)
    except (ImportError,OSError):
        return None


@lru_cache(maxsize=4096)
def _width(s,size):
    f=_font()
    if f:
        return math.ceil(f.getlength(s)*size/128+2)
    return math.ceil(size*sum(1.1 if ord(c)>127 or c in 'WM' else .8 for c in s)+2)


def _bounds(points):
    xx,yy=zip(*points)
    return min(xx),min(yy),max(xx),max(yy)


def _pad(rect,p):
    x,y,r,b=rect
    return x-p,y-p,r+p,b+p


def _hit(a,b):
    return min(a[2],b[2])>=max(a[0],b[0]) and min(a[3],b[3])>=max(a[1],b[1])


def _contains(a,b):
    return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]


def _cuts(segment,box):
    """Closed segment vs closed rectangle, including tangency."""
    (x,y),(u,v)=segment
    lo,hi=0.,1.
    for start,delta,low,high in ((x,u-x,box[0],box[2]),(y,v-y,box[1],box[3])):
        if abs(delta)<1e-10:
            if start<low or start>high:return False
        else:
            a=(low-start)/delta
            b=(high-start)/delta
            lo=max(lo,min(a,b))
            hi=min(hi,max(a,b))
            if lo>hi:return False
    return True


class _Index:
    """Small spatial hash. Identical bounds still represent separate objects."""
    def __init__(self):
        self.cells=defaultdict(list)
        self.count=0

    @staticmethod
    def cells_of(rect):
        x,y,r,b=(math.floor(v/56) for v in rect)
        for i in range(x,r+1):
            for j in range(y,b+1):
                yield i,j

    def add(self,rect,value=None):
        self.count+=1
        entry=self.count,rect,value
        for cell in self.cells_of(rect):
            self.cells[cell].append(entry)

    def near(self,rect):
        seen=set()
        for cell in self.cells_of(rect):
            for i,bounds,value in self.cells.get(cell,()):
                if i not in seen and _hit(bounds,rect):
                    seen.add(i)
                    yield bounds,value


def _rows(ring,y,transpose=False):
    hits=[]
    x0,y0=ring[-1][::-1] if transpose else ring[-1]
    for v in ring:
        x1,y1=v[::-1] if transpose else v
        if (y0>y)!=(y1>y):
            hits.append(x0+(y-y0)*(x1-x0)/(y1-y0))
        x0,y0=x1,y1
    hits.sort()
    return list(zip(hits[::2],hits[1::2]))


def _inside(ring,x,y):
    return any(a<x<b for a,b in _rows(ring,y))


def _edges(ring):
    return zip(ring,ring[1:]+ring[:1])


def _intrudes(ring,rect):
    return _inside(ring,(rect[0]+rect[2])/2,(rect[1]+rect[3])/2) or any(
        _cuts(edge,rect) for edge in _edges(ring))


def _inner_boxes(ring,bounds,w,h):
    """Candidate centres come from actual filled spans, including disconnected scanline intervals."""
    x0,y0,x1,y1=bounds
    if x1-x0<w+3 or y1-y0<h+3:return
    avail=y1-y0-h-4
    for f in (.5,.33,.67,.2,.8,.09,.91,0.,1.,.42,.58):
        y=y0+2+avail*f
        for lo,hi in sorted(_rows(ring,y+h/2),key=lambda r:r[0]-r[1]):
            extra=hi-lo-w-4
            if extra<0:continue
            for t in (.5,.26,.74,0.,1.):
                x=lo+2+t*extra
                yield (x,y,x+w,y+h)


def _outer_boxes(ring,bounds,w,h):
    """Keep callouts orthogonal, with a dot in the named owner and the card in free space."""
    for swap in (False,True):
        start,end=(bounds[0],bounds[2]) if swap else (bounds[1],bounds[3])
        for f in (.5,.33,.67,.16,.84,.07,.93):
            y=start+(end-start)*f
            for a,b in _rows(ring,y,swap):
                if b-a<6:continue
                inset=min(10.,(b-a)/2)
                for left in (True,False):
                    start_x=a+inset if left else b-inset
                    anchor=(y,start_x) if swap else (start_x,y)
                    for gap in (12,28,58,90):
                        end_x=a-gap if left else b+gap
                        if swap:
                            x0=y-w/2
                            y0=end_x-h if left else end_x
                            pin=(y,end_x)
                        else:
                            x0=end_x-w if left else end_x
                            y0=y-h/2
                            pin=(end_x,y)
                        yield (x0,y0,x0+w,y0+h),anchor,pin


def paint(a,p,bounds,poly,xy,scale,palette,marker,*,section=(),accent=None):
    """Draw the network and annotations, leaving the polygon registration layer untouched."""
    ink,sea,coral,white,paper=palette
    x0,y0,x1,y1=bounds
    safe=_pad(bounds,-3)
    labels=bool(a.opt.get('labels',True))
    cards=_Index()
    edges=_Index()
    areas=_Index()
    node_index=_Index()
    placed=[]
    missing=[]
    skipped=[]
    no_outfall=[]
    close=set()
    keys={k.casefold():k for k in a.sub}
    known=set()
    candidates=[]
    for key,ring in poly.items():
        rect=_bounds(ring)
        areas.add(rect,(key,ring))
        k=keys.get(key.casefold())
        if k is None or rect[2]-rect[0]<1e-6 or rect[3]-rect[1]<1e-6:continue
        twice=math.fsum(x*v-u*y for (x,y),(u,v) in _edges(ring))
        if abs(twice)<1e-6:continue
        known.add(k)
        candidates.append((key,k,ring,rect))
    missing=[k for k in a.sub if k not in known]
    # Reserve the orientation mark and the scale bar. A one-line omission note is conditional.
    cards.add((x1-39,y0,x1,y0+70))
    cards.add((x0,y0,x1-40,y0+24))
    if a.mapunit in ('METERS','FEET'):
        cards.add((x0,y1-27,x0+255,y1))
    nodes=[]
    for name,q in a.xy.items():
        x,y=xy(q)
        outlet=a.nodes.get(name)=='OUTFALLS'
        target=9 if outlet else 4.6
        size=target+1.05
        obj=[name,x,y,outlet,size]
        # Preserve every node centre. Adapt only the ink footprint in crowded neighbourhoods.
        for _,other in node_index.near((x-23,y-23,x+23,y+23)):
            distance=math.hypot(x-other[1],y-other[2])
            other_size=10.05 if other[3] else 5.65
            ratio=max(0.,(distance-1.)/(size+other_size))
            if ratio<1:
                obj[4]=min(obj[4],max(1.25,ratio*size))
                other[4]=min(other[4],max(1.25,ratio*other_size))
            if distance<3.2:
                close.update((name,other[0]))
                dot=max(.32,distance*.37)
                obj[4]=min(obj[4],dot)
                other[4]=min(other[4],dot)
        node_index.add((x,y,x,y),obj)
        nodes.append(obj)
    for name,x,y,outlet,r in nodes:
        cards.add((x-r,y-r,x+r,y+r),('node',name))
    network=[]
    selected={link for _,_,link,_,_ in section}
    # Draw the chosen route last at a crossing. Keep its 9-unit halo and exact vertices.
    for name,raw in sorted(a.pipes.items(),key=lambda item:item[0] in selected):
        path=[xy(v) for v in raw]
        p.line(path,white,9,4)
        p.line(path,accent if name in selected else sea,6.4 if name in selected else 3.5,4)
        network.append((name,path))
        for e in zip(path,path[1:]):
            edges.add(_pad(_bounds(e),4.5),(name,e))

    def busy(rect,extra=1.5,ignore=None):
        room=_pad(rect,extra)
        if next(cards.near(room),None):return True
        for _,(name,e) in edges.near(room):
            if name!=ignore and _cuts(e,_pad(room,4.5)):return True
        return False

    def touches(rect,owner=None):
        return any(k!=owner and _intrudes(ps,rect) for _,(k,ps) in areas.near(rect))

    for name,path in network:
        pairs=sorted(zip(path,path[1:]),key=lambda q:-math.dist(*q))
        done=False
        for (u,v),(r,b) in pairs:
            if math.hypot(u-r,v-b)<=30:break
            for t in (.5,.67,.37,.78):
                x,y=u+(r-u)*t,v+(b-v)*t
                if busy((x-11,y-11,x+11,y+11),1,name):continue
                if name in selected:
                    marker(p,(u,v),(x,y),12,accent)
                    marker(p,(u,v),(x,y),8,white)
                else:marker(p,(u,v),(x,y),10,sea)
                cards.add((x-11,y-11,x+11,y+11))
                done=True
                break
            if done:break
    for name,x,y,outlet,r in sorted(nodes,key=lambda obj:obj[3]):
        stroke=min(2.1,r*.5)
        fill=coral if outlet else white if r>=2.9 or r<1.25 else sea
        outline=white if outlet or 1.25<=r<2.9 else sea
        p.circle(x,y,r-stroke/2,fill,outline,stroke,4)

    def write(name,kind,rect,size,marked=False,dot=None,pin=None):
        x,y,r,b=rect
        outlet=kind=='outfall'
        compact=size<13
        badge=marked and (r-x)>=_width(name,size)+18
        text_colour=coral if outlet else ink if compact and not marked else white
        base=paper if outlet else coral if marked else white if compact else ink
        if dot is not None:
            p.line([dot,pin],white,3.6,5)
            p.line([dot,pin],coral if outlet else ink,1.32,5)
            if not outlet:
                p.circle(*dot,2.3,ink,white,.85,5)
            cards.add(_pad(_bounds((dot,pin)),2))
        p.r(x,y,r-x,b-y,base,coral if outlet else None,1,g=5)
        p.text((x+r)/2-(9 if badge else 0),(y+b)/2+size*.35,name,size,text_colour,True,'middle',5)
        if badge:
            u,v=r-11,(b+y)/2
            p.circle(u,v,7,white,g=5)
            p.line([(u-3.5,v),(u+3.5,v)],coral,1.72,5)
            p.line([(u,v-3.5),(u,v+3.5)],coral,1.72,5)
        cards.add(_pad(rect,.7),('label',name))
        placed.append(dict(id=name,kind=kind,box=rect,dot=dot,pin=pin,marked=marked))

    if labels:
        for name,x,y,outlet,r in nodes:
            if not outlet:continue
            placed_outlet=False
            w,h=_width(name,13)+12,22
            for gap in (9,19,34):
                d=r+gap
                for i,j in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)):
                    cx=x+i*(d+w/2)
                    cy=y+j*(d+h/2)
                    rect=(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
                    if not _contains(safe,rect) or busy(rect,2):continue
                    norm=math.hypot(i,j)
                    start=x+i*r/norm,y+j*r/norm
                    end=x+i*d,y+j*d
                    lead=_pad(_bounds((start,end)),1.)
                    if any(value!=('node',name) for _,value in cards.near(lead)):continue
                    # Only the last approach to the actual outlet may touch its incident link.
                    if any(_cuts(e,_pad(lead,1.2)) and all(math.dist(q,(x,y))>1.e-5 for q in e)
                           for _,(_,e) in edges.near(lead)):continue
                    write(name,'outfall',rect,13,dot=start,pin=end)
                    placed_outlet=True
                    break
                if placed_outlet:break
            if not placed_outlet:no_outfall.append(name)

        pending=[]
        for key,k,ring,outer in sorted(candidates,key=lambda obj:(-a.lid.get(obj[1],0),-(a.area.get(obj[1]) or 0),obj[1])):
            marked=bool(a.lid.get(k))
            done=False
            for size,padding,h in ((15,15,26),(13,9,23),(11.5,2,17)):
                w=_width(k,size)+padding+(18 if marked and size>=13 else 0)
                w=max(38 if size>=13 else 22,w)
                for rect in _inner_boxes(ring,outer,w,h):
                    if not _contains(safe,rect) or busy(rect,2):continue
                    guard=_pad(rect,1.55)
                    if any(_cuts(e,guard)for e in _edges(ring)) or touches(guard,key):continue
                    write(k,'zone',rect,size,marked)
                    done=True
                    break
                if done:break
            if not done:
                w=max(38,_width(k,13)+10+(18 if marked else 0))
                pending.append((key,k,ring,outer,w,23,marked))

        # A leader may cross its owner's edge only. Never put a zone name on a neighbour.
        for key,k,ring,outer,w,h,marked in pending:
            done=False
            for rect,dot,pin in _outer_boxes(ring,outer,w,h):
                if not _contains(safe,rect) or busy(rect,1.7):continue
                if touches(_pad(rect,1.2)):continue
                lead=_pad(_bounds((dot,pin)),2.1)
                if busy(lead,.9) or touches(lead,key):continue
                if any(_cuts(e,_pad((*dot,*dot),2.4)) for e in _edges(ring)):continue
                write(k,'zone',rect,13,marked,dot,pin)
                done=True
                break
            if not done:skipped.append(k)
    # The section index must never displace the existing outlet or catchment labels.
    flags={}
    if section and labels:
        ends={section[0][0]:'A',section[-1][1]:'B'}
        for name,x,y,outlet,r in nodes:
            if name not in ends or name in close:continue
            letter=ends[name]
            for d in (r+19,r+29,r+41):
                for i,j in ((0,-1),(0,1),(-1,0),(1,0),(-1,-1),(1,-1),(-1,1),(1,1)):
                    m=math.hypot(i,j)
                    u,v=i/m,j/m
                    cx,cy=x+d*u,y+d*v
                    card=_pad((cx,cy,cx,cy),11.8)
                    if not _contains(safe,card) or busy(card,1.5):continue
                    start=(x+r*u,y+r*v)
                    end=(cx-10*u,cy-10*v)
                    lead=_pad(_bounds((start,end)),1.8)
                    if any(obj!=('node',name) for _,obj in cards.near(lead)):continue
                    if any(_cuts(e,_pad(lead,4.5)) and all(math.dist(q,(x,y))>1e-5 for q in e)
                           for _,(_,e) in edges.near(_pad(lead,4.5))):continue
                    p.line([start,end],white,3.6,5)
                    p.line([start,end],accent,1.5,5)
                    p.circle(cx,cy,10.6,accent,white,1.6,5)
                    p.text(cx,cy+4.5,letter,13,white,True,'middle',5)
                    flags[letter]=dict(node=name,box=card,point=(x,y))
                    cards.add(card)
                    cards.add(lead)
                    break
                if letter in flags:break
    p.section_marks=flags
    notes=[]
    for zh,en,items in [('无轮廓','No outline',missing),('未标区名','Unlabelled zones',skipped),
                        ('未标排口','Unlabelled outfalls',no_outfall),('近重合节点','Near-coincident nodes',sorted(close))]:
        if items:
            title=a.t(zh,en)+' '+str(len(items))
            detail=' ('+', '.join(items)+')' if len(items)<=5 else ''
            notes.append((title,detail))
    if labels and notes:
        line=' · '.join(u+v for u,v in notes)
        if _width(line,13)>x1-x0-50:
            line=' · '.join(u for u,v in notes)
        p.text(x0+6,y0+17,line,13,ink,True,g=5)
    p.plan_labels=dict(placed=placed,missing=missing,skipped=skipped,outfalls=no_outfall,
                       close_nodes=sorted(close),enabled=labels)

