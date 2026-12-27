"""Nearest direct line on a single metric TIN. No assumptions about flow or obstacles."""
from __future__ import annotations
import math
import opt_spatial as geom

MAX_TRIANGLES=100000
MIN_LENGTH=.001
Z_EPS=1.e-7
_BAD='请检查米制 XY 坐标和三角面 XYZ 高程，不能缺失或无效 / Check metric XY coordinates and finite XYZ elevations on every triangle'
_RING='请提供单一、完整、无自交的分区边界 / Supply a single simple catchment boundary'
_GARDEN='请使用本分区内的单块凸多边形花园 / Use one convex garden footprint within this catchment'
_POINT='请点在本分区内部且在花园外 / Select a point inside this catchment and outside the garden'
_EXIT='到最近花园边缘的直线越过或触及分区外界，请重选起点 / The direct line crosses or touches the catchment boundary. Pick another point'
_SHORT='直线路径不足 1 mm，请把起点选得更远 / Move the start farther away. The line is shorter than 1 mm'
_DEGEN='地形存在垂直或退化的三角面，无法取得唯一剖面 / Vertical or degenerate TIN face. No reliable profile'
_LIMIT='请提供本区地形，最多十万个三角面 / Supply this catchment’s TIN with at most 100,000 faces'
_GAP='直线上的地形覆盖不完整，请避开孔洞或补齐三角网 / The line crosses a gap or an open TIN edge. Repair the surface or choose another point'
_SEAM='交界处高程不连续，不能跨断缝连线 / Inconsistent elevations at a TIN seam. Cannot bridge the break'
_OVER='沿线有相互覆盖的三角面，无法确定单一地表 / Overlapping TIN faces on the line. A unique surface is required'

def _require(ok,reason):
    if not ok:raise ValueError(reason)

def _point(p,n):
    _require(isinstance(p,(list,tuple)) and len(p)==n and
             all(type(v) in (int,float) and abs(v)<=1.e9 and math.isfinite(v) for v in p),_BAD)
    return tuple(map(float,p))

def _polygon(raw,limit,reason):
    _require(isinstance(raw,(list,tuple)) and 3<=len(raw)<=limit+1,reason)
    pts=[_point(p,2) for p in raw]
    if pts[-1]==pts[0]:pts.pop()
    _require(len(pts)<=limit and len(set(pts))==len(pts),reason)
    try:return geom._ring(pts)
    except ValueError:raise ValueError(reason)from None

def _inside_garden(garden,boundary,eps):
    """Allow external boundary contact away from the probe, but no overlap with the exterior."""
    guards=[]
    for a,b in geom._edges(garden):
        scale=math.dist(a,b)
        _require(scale>eps and all(geom._cross(a,b,p)>=-eps*scale for p in garden),_GARDEN)
        guards.append((a,b,eps*scale))
    middle=tuple(math.fsum(x)/len(garden) for x in zip(*garden))
    _require(geom._inside(middle,boundary),_GARDEN)
    x0=min(p[0]for p in garden);x1=max(p[0]for p in garden)
    y0=min(p[1]for p in garden);y1=max(p[1]for p in garden)
    for a,b in geom._edges(boundary):
        if max(a[0],b[0])<=x0 or min(a[0],b[0])>=x1 or max(a[1],b[1])<=y0 or min(a[1],b[1])>=y1:
            continue
        # A concave notch can enter a convex garden without excluding any garden vertex.
        lo,hi=0.,1.
        for u,v,e in guards:
            p=geom._cross(u,v,a)-e;q=geom._cross(u,v,b)-e
            if p<=0 and q<=0:break
            if p<=0:lo=max(lo,p/(p-q))
            if q<=0:hi=min(hi,p/(p-q))
            if hi<=lo:break
        else:raise ValueError(_GARDEN)

def _foot(p,a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    f=((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y)
    if f<=0:return a
    if f>=1:return b
    return (a[0]+f*x,a[1]+f*y)

def _line(ring,garden,p):
    eps=max(1.e-9,16*math.ulp(max(abs(q)for xy in ring for q in xy)))
    _inside_garden(garden,ring,eps)
    _require(geom._inside(p,ring)and not geom._inside(p,garden),_POINT)
    q=min((_foot(p,a,b) for a,b in geom._edges(garden)),key=lambda t:math.dist(t,p))
    length=math.dist(p,q)
    _require(length>eps,_POINT)
    _require(length>=MIN_LENGTH-eps,_SHORT)
    for a,b in geom._edges(ring):
        _require(geom._distance(p,a,b)>eps,_POINT)
        _require(not geom._intersects(p,q,a,b) and geom._distance(q,a,b)>eps and
                 geom._distance(a,p,q)>eps,_EXIT)
    return q,length,((q[0]-p[0])/length,(q[1]-p[1])/length),eps

def _chord(face,p,u,length,eps):
    """Return the exact line intersection in station/elevation coordinates.

    A transverse triangle occupies both sides. A collinear edge occupies only
    one, so matching opposite edges are not mistaken for a duplicated face.
    """
    _require(isinstance(face,(tuple,list)) and len(face)==3,_BAD)
    a,b,c=(_point(vertex,3)for vertex in face)
    span=max(math.dist(a[:2],b[:2]),math.dist(b[:2],c[:2]),math.dist(c[:2],a[:2]))
    _require(span>eps and abs(geom._cross(a,b,c))>eps*span,_DEGEN)
    local=[];sides=0
    for x,y,z in (a,b,c):
        x-=p[0];y-=p[1]
        s=x*u[0]+y*u[1];r=y*u[0]-x*u[1]
        if abs(r)<=eps:r=0.
        elif r>0:sides|=1
        else:sides|=2
        local.append((s,r,z))
    _require(sides,_DEGEN)
    hit=[(s,z)for s,r,z in local if r==0]
    if sides==3:
        for i,w in enumerate(local):
            v=local[i-1]
            if v[1]*w[1]>=0:continue
            neg,pos=(v,w)if v[1]<0 else(w,v)
            t=-neg[1]/(pos[1]-neg[1])
            hit.append((neg[0]+t*(pos[0]-neg[0]),neg[2]+t*(pos[2]-neg[2])))
    if not hit:return
    s0,z0=min(hit);s1,z1=max(hit)
    if s1< -eps or s0>length+eps:return
    if s1-s0<=eps:
        _require(abs(z1-z0)<=Z_EPS,_DEGEN)
        s=min(length,max(0.,s0))
        return s,z0,s,z0,0
    def at(t):
        if t<=s0:return z0
        if t>=s1:return z1
        return z0+(t-s0)/(s1-s0)*(z1-z0)
    left=min(length,max(0.,s0));right=min(length,max(0.,s1))
    return left,at(left),right,at(right),sides

def _z(chord,s):
    a,za,b,zb,_=chord
    if s<=a:return za
    if s>=b:return zb
    return za+(s-a)/(b-a)*(zb-za)

def _profile(triangles,start,end,length,u,eps):
    events=[(0.,0,-1,None),(length,0,-1,None)]
    spans=[]
    for face in triangles:
        cut=_chord(face,start,u,length,eps)
        if cut is None:continue
        a,za,b,zb,side=cut
        if b-a<=eps:
            # A tangency is also a height observation, never a span across a gap.
            _require(abs(za-zb)<=Z_EPS,_SEAM)
            events.append((a,0,-1,za))
            continue
        i=len(spans);spans.append(cut)
        events.append((a,1,i,za));events.append((b,-1,i,zb))
    events.sort(key=lambda event:event[0])
    i=0;active=set();out=[]
    while i<len(events):
        s=events[i][0];j=i+1
        while j<len(events)and events[j][0]-s<=eps:j+=1
        if j==len(events):s=length
        values=[_z(spans[k],s) for k in active]
        for _,effect,k,z in events[i:j]:
            if z is not None:values.append(z)
            if effect==1:active.add(k)
            if effect==-1:active.remove(k)
        if j<len(events):
            sides=0
            for k in active:
                mask=spans[k][4]
                _require(not sides&mask,_OVER)
                sides|=mask
            _require(sides==3,_GAP)
        _require(values,_GAP)
        _require(max(values)-min(values)<=Z_EPS,_SEAM)
        xy=start if not i else end if j==len(events) else (start[0]+u[0]*s,start[1]+u[1]*s)
        out.append([s,min(values),*xy])
        i=j
    return out

def trace(triangles,ring,garden,point):
    """Profile in metres, from point to nearest garden edge in plan.

    Output points are [horizontal station, ground Z, X, Y]. Positive fall and
    grade indicate a lower destination. Rise is the largest later elevation
    minus an earlier minimum. It is not a measured ponding depth or flow path.
    """
    _require(isinstance(triangles,(list,tuple)) and 1<=len(triangles)<=MAX_TRIANGLES,_LIMIT)
    boundary=_polygon(ring,10000,_RING)
    footprint=_polygon(garden,256,_GARDEN)
    start=_point(point,2)
    end,length,u,eps=_line(boundary,footprint,start)
    points=_profile(triangles,start,end,length,u,eps)
    fall=points[0][1]-points[-1][1]
    low=points[0];rise=0.;begin=finish=0.
    for sample in points[1:]:
        dz=sample[1]-low[1]
        if dz>rise:rise=dz;begin=low[0];finish=sample[0]
        if dz<0:low=sample
    if rise<=Z_EPS:rise=begin=finish=0.
    kind='uphill' if rise else 'downhill' if fall>Z_EPS else 'flat'
    return dict(points=points,start=list(start),end=list(end),length_m=length,fall_m=fall,
                rise_m=rise,rise_from_m=begin,rise_to_m=finish,grade_pct=100*fall/length,kind=kind)
