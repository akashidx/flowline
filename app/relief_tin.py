"""Metric ground contours for one verified catchment. No raster interpolation."""
from __future__ import annotations
import math
from collections import defaultdict
import opt_spatial as geom

MAX_FACES=100_000
MAX_PIECES=75_000
MAX_CONTOURS=1_600
MAX_POINTS=16_000
MAX_RING=10_000
FLAT_M=1.e-7
RING_M=1.e-6

_DATA='请检查分区三角网的米制坐标和地面高程 / Check metric XY coordinates and finite ground elevations on this TIN'
_BOUNDS='原地面边界与分区不一致，不能直接套合 / The ground footprint does not match the catchment'
_MESH='地形有缺面、重叠、断缝或未成对的共边，请检查原地面 / Check the TIN for holes, overlaps, seams or unpaired edges'
_WALL='三角面垂直或退化，请检查原地面 / Vertical or degenerate ground face'
_PRECISION='当前坐标精度不足以分离等高线，请检查地形单位和坐标 / The coordinate precision cannot separate ground contours. Check units and coordinates'
_DENSE='等高线过密，请缩小分析范围或简化原地形 / Too many contour segments. Reduce the study area or simplify the source terrain'
_LIMIT='请使用单个分区，最多十万个三角面和一万个边界点 / Use one catchment with at most 100,000 triangles and 10,000 boundary points'


def _require(ok,reason):
    if not ok:raise ValueError(reason)


def _point(raw,n):
    _require(isinstance(raw,(list,tuple)) and len(raw)==n and
             all(type(x)in (int,float) and abs(x)<=1.e9 and math.isfinite(x) for x in raw),_DATA)
    return tuple(map(float,raw))


def _simple(poly):
    if poly and poly[0]==poly[-1]:poly=poly[:-1]
    _require(3<=len(poly)<=MAX_RING,_LIMIT if len(poly)>MAX_RING else _BOUNDS)
    _require(len(set(poly))==len(poly),_BOUNDS)
    # Bound the pair checks performed by the application's simple-ring sweep.
    # Rotating axes here only changes sweep order, never the actual registration.
    def count(k):
        events=[]
        for a,b in geom._edges(poly):
            events.extend(((min(a[k],b[k]),-1),(max(a[k],b[k]),1)))
        active=total=0
        for _,kind in sorted(events):
            if kind<0:total+=active
            active-=kind
        return total
    normal=count(0)
    swap=normal>2_000_000 and count(1)<normal
    _require((count(1)if swap else normal)<=2_000_000,_LIMIT)
    try:
        if swap:
            rotated=geom._ring([(y,-x)for x,y in poly])
            return [(-y,x)for x,y in rotated]
        return geom._ring(poly)
    except ValueError:raise ValueError(_BOUNDS)from None


def _match(a,b):
    """Match the directed cycles, allowing redundant boundary subdivisions only."""
    if len(a)>len(b):a,b=b,a
    # A corner, not an arbitrary additional point on a long straight edge.
    i=max(range(len(a)),key=lambda k:abs(geom._cross(a[k-1],a[k],a[(k+1)%len(a)])))
    j=min(range(len(b)),key=lambda k:math.dist(a[i],b[k]))
    _require(math.dist(a[i],b[j])<=RING_M,_BOUNDS)
    a=a[i:]+a[:i+1];b=b[j:]+b[:j+1]
    i=j=0
    while i+1<len(a)and j+1<len(b):
        x,y=a[i+1],b[j+1]
        if math.dist(x,y)<=RING_M:i+=1;j+=1
        elif geom._distance(x,b[j],y)<=RING_M:i+=1
        elif geom._distance(y,a[i],x)<=RING_M:j+=1
        else:raise ValueError(_BOUNDS)
    _require(i==len(a)-1 and j==len(b)-1,_BOUNDS)


def _mesh(triangles,ring):
    """Every interior edge must cancel after CCW orientation.

    With positive projected faces and one simple outer cycle, their summed
    winding count is one inside the cycle and zero outside. An unmatched
    interior edge, T-junction, hole or separate component fails closed.
    """
    _require(isinstance(triangles,(list,tuple))and triangles,_DATA)
    _require(len(triangles)<=MAX_FACES,_LIMIT)
    _require(isinstance(ring,(tuple,list))and 3<=len(ring)<=MAX_RING+1,_BOUNDS)
    zone=_simple([_point(p,2)for p in ring])
    xyz=[];seen={};faces=[];opposite={}
    def index(raw):
        p=_point(raw,3)
        xy=p[:2]
        i=seen.get(xy)
        if i is None:
            i=len(xyz);xyz.append(p);seen[xy]=i
        else:_require(xyz[i][2]==p[2],_MESH)
        return i
    for face in triangles:
        _require(isinstance(face,(tuple,list))and len(face)==3,_DATA)
        a,b,c=map(index,face)
        area=geom._cross(xyz[a],xyz[b],xyz[c])
        _require(abs(area)>1.e-12,_WALL)
        if area<0:b,c=c,b
        faces.append((a,b,c))
        for u,v,w in ((a,b,c),(b,c,a),(c,a,b)):
            _require((u,v)not in opposite,_MESH)
            opposite[u,v]=w
    boundary={}
    for a,b in opposite:
        if (b,a)not in opposite:
            _require(a not in boundary,_MESH)
            boundary[a]=b
    _require(boundary and set(boundary)==set(boundary.values()),_MESH)
    _require(len(boundary)<=MAX_RING,_LIMIT)
    _require(2*len(xyz)-len(boundary)-len(faces)==2,_MESH)
    start=now=min(boundary);outer=[]
    while now in boundary:
        outer.append(xyz[now][:2])
        now=boundary.pop(now)
    _require(now==start and not boundary and geom._area(outer)>0,_MESH)
    outer=_simple(outer)
    _match(zone,outer)
    area=math.fsum(abs(geom._cross(xyz[i],xyz[j],xyz[k]))/2 for i,j,k in faces)
    _require(math.isclose(area,geom._area(outer),rel_tol=1.e-8,abs_tol=1.e-6),_MESH)
    _require(math.isclose(area,geom._area(zone),rel_tol=1.e-8,abs_tol=1.e-6),_BOUNDS)
    return xyz,faces,opposite


def _scale(low,high):
    span=high-low
    base=math.floor(math.log10(span/12))
    eps=max(4*math.ulp(max(abs(low),abs(high))),span*1.e-15)
    candidates=[]
    for exp in range(base-1,base+2):
        for m in (1,2,5):
            step=float(f'{m}e{exp}')
            if not 6<=span/step<=22 or step<=4*eps:continue
            lo=math.floor(low/step)-1;hi=math.ceil(high/step)+1
            # Build each decimal level independently. Repeated float addition
            # can create a spurious crossing on a horizontal edge.
            levels=[float(f'{i*m}e{exp}')for i in range(lo,hi+1)]
            levels=[v for v in levels if v-low>eps and high-v>eps]
            n=len(levels)
            if 6<=n<=18:
                score=(max(8-n,0,n-16),abs(n-12),n)
                candidates.append((score,step,levels))
    _require(candidates,_PRECISION)
    _,step,levels=min(candidates)
    return step,levels,eps


def _simplify(path):
    """Collapse straight runs only. Keep endpoints, junctions and ring closure.

    Use a fixed first direction per run, avoiding cumulative corner drift.
    """
    if len(path)<=2:return path
    anchor=path[0];second=last=path[1];out=[anchor]
    eps=max(1.e-11,8*math.ulp(max(abs(v)for p in path for v in p)))
    for p in path[2:]:
        forward=(second[0]-anchor[0])*(p[0]-last[0])+(second[1]-anchor[1])*(p[1]-last[1])
        if forward<=0 or abs(geom._cross(anchor,second,p))>eps*math.dist(anchor,second):
            out.append(last)
            anchor=last;second=p
        last=p
    out.append(last)
    if path[0]==path[-1] and len(out)<4:return path
    return out


def _chains(graph):
    # Stop at a saddle rather than guessing which two branches are paired.
    junctions={p for p,nbr in graph.items()if len(nbr)!=2}
    for first in sorted(junctions)+sorted(graph.keys()-junctions):
        while graph[first]:
            current=first;path=[first]
            while graph[current]:
                nxt=min(graph[current])
                graph[current].remove(nxt);graph[nxt].remove(current)
                path.append(nxt)
                if nxt==first or nxt in junctions:break
                current=nxt
            yield _simplify(path)


def _slice(xyz,faces,opposite,z,eps,available):
    sign=[1 if h-z>eps else -1 if z-h>eps else 0 for _,_,h in xyz]
    graph=defaultdict(set)
    at={};owner={}
    def node(a,b):
        if sign[a]>sign[b]:a,b=b,a
        key=(a,b)
        if key not in at:
            x,y,h=xyz[a]
            if a==b:p=x,y
            else:
                X,Y,H=xyz[b];f=(z-h)/(H-h)
                p=x+f*(X-x),y+f*(Y-y)
            # Never collapse unrelated nearby crossings by grid rounding.
            _require(p not in owner,_PRECISION)
            at[key]=p;owner[p]=key
        return at[key]
    count=0
    for a,b,c in faces:
        u,v,w=sign[a],sign[b],sign[c]
        if u==v==w:continue
        if u*v*w!=0:
            # Rotate until the unique vertex is first.
            if u==v:a,b,c=c,a,b
            elif u==w:a,b,c=b,c,a
            p=node(a,b);q=node(a,c)
        else:
            if u!=0:
                if v==0:a,b,c=b,c,a
                else:a,b,c=c,a,b
            # a is on this level.
            if sign[b] and sign[c]:
                if sign[b]==sign[c]:continue  # isolated point contact
                p=node(a,a);q=node(b,c)
            else:
                if sign[b]:a,b,c=c,a,b
                d=opposite.get((b,a))
                # Level edge. Suppress the map border, all internal flat
                # diagonals, and same-side ridge/valley tangencies. For a
                # transversely crossed edge keep the high face only. A flat
                # bench contributes only its border next to a sloping face.
                if d is None or sign[d]==sign[c] or (sign[d]!=0 and sign[c]<0):continue
                p=node(a,a);q=node(b,b)
        _require(p!=q,_PRECISION)
        _require(q not in graph[p],_MESH)
        graph[p].add(q);graph[q].add(p)
        count+=1
        _require(count<=available,_DENSE)
    _require(count>0,_PRECISION)
    return graph,count


def build(triangles,ring):
    """Return plain JSON data for one metric, continuous catchment TIN.

    A closed xy path repeats its first point. All level values are absolute Z
    in the source datum. No interpolation between catchments or across gaps.
    """
    xyz,faces,opposite=_mesh(triangles,ring)
    low=min(p[2]for p in xyz);high=max(p[2]for p in xyz)
    flat=high-low<=FLAT_M
    result=dict(min_z=low,max_z=high,interval_m=0.,levels=[],contours=[],flat=flat)
    if flat:return result
    step,levels,eps=_scale(low,high)
    result.update(interval_m=step,levels=levels)
    total=pieces=0
    contours=result['contours']
    for z in levels:
        graph,n=_slice(xyz,faces,opposite,z,eps,MAX_PIECES-pieces)
        pieces+=n
        for path in _chains(graph):
            total+=len(path)
            _require(total<=MAX_POINTS and len(contours)<MAX_CONTOURS,_DENSE)
            contours.append(dict(z=z,xy=[list(p)for p in path]))
    return result
