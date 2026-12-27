"""Concept-only SWMM intervention footprints in horizontal metres.

The search uses conservative continuous strips, not a pixel occupancy test.
Strip endpoints are candidate positions only. Every returned polygon is checked
against each boundary in world coordinates and its actual plan area is reported.
No changes are made to the input model, site, or optimization plan.
"""
import math
import re
import hashlib
from collections import defaultdict

NOTICE = ('概念选址。图形仅按面积与退界安排，未核实真实铺装、既有设施、管线、坡度、用地权属或施工条件。'
          '雨水花园以单元合计占地表示。需现场复核。 / '
          'Concept only. Area and setback constraints do not establish paving, existing facilities, '
          'utilities, grade, ownership or buildability. Rain gardens show aggregate footprints. Verify on site.')


def _require(ok, label):
    if not ok:
        raise ValueError(label)


def _number(v):
    _require(not isinstance(v, bool), '数值无效 / Invalid number')
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('数值无效 / Invalid number') from None
    _require(math.isfinite(f) and abs(f) < 1.e12, '数值超出范围 / Numeric limit exceeded')
    return f


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _area(p):
    return .5 * math.fsum(_cross(p[0],p[i-1],p[i]) for i in range(2,len(p)))


def _edges(p):
    return zip(p,p[1:]+p[:1])


def _bounds(p):
    x,y = zip(*p)
    return min(x),min(y),max(x),max(y)


def _near(a,b,r):
    return a[0]<=b[2]+r and b[0]<=a[2]+r and a[1]<=b[3]+r and b[1]<=a[3]+r


def _intersects(a,b,c,d):
    return (max(a[0],b[0])>=min(c[0],d[0]) and max(c[0],d[0])>=min(a[0],b[0])
            and max(a[1],b[1])>=min(c[1],d[1]) and max(c[1],d[1])>=min(a[1],b[1])
            and _cross(a,b,c)*_cross(a,b,d)<=0 and _cross(c,d,a)*_cross(c,d,b)<=0)


def _distance(p,a,b):
    dx,dy = b[0]-a[0],b[1]-a[1]
    t = max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot((p[0]-a[0])-t*dx,(p[1]-a[1])-t*dy)


def _inside(p,ring):
    x,y = p
    return sum(1 for (x1,y1),(x2,y2) in _edges(ring)
               if (y1>y)!=(y2>y) and x<x1+(y-y1)*(x2-x1)/(y2-y1))%2 == 1


def _clearance(p,outer,avoid):
    """Full segment test, including the case of enclosing an entire exclusion."""
    if not _inside(p[0],outer):
        return 0.
    dist = math.inf
    for j,q in enumerate([outer,*avoid]):
        if j and (_inside(p[0],q) or _inside(q[0],p)):
            return 0.
        for a,b in _edges(p):
            for c,d in _edges(q):
                if _intersects(a,b,c,d):
                    return 0.
                dist = min(dist,_distance(a,c,d),_distance(b,c,d),_distance(c,a,b),_distance(d,a,b))
    return dist


def _ring(raw, scale=1.):
    issue='边界退化、自交或点数超限 / Degenerate, self-intersecting or oversized boundary'
    _require(isinstance(raw,(list,tuple)) and 3<=len(raw)<=10001,issue)
    pts=[]
    for xy in raw:
        _require(isinstance(xy,(list,tuple)) and len(xy)==2,issue)
        p=tuple(_number(t)*scale for t in xy)
        if not pts or p!=pts[-1]:
            pts.append(p)
    if len(pts)>1 and pts[0]==pts[-1]:
        pts.pop()
    n=len(pts)
    _require(3<=n<=10000 and n==len(set(pts)) and abs(_area(pts))>1.e-8,issue)
    active=[]
    edges=[]
    for i,(a,b) in enumerate(_edges(pts)):
        c=pts[i-1]
        if _cross(c,a,b)==0:
            _require((b[0]-a[0])*(c[0]-a[0])+(b[1]-a[1])*(c[1]-a[1])<0,issue)
        edges.append((min(a[0],b[0]),max(a[0],b[0]),i,a,b))
    for r in sorted(edges):
        start,stop,i,a,b=r
        active=[z for z in active if z[1]>=start]
        for _,_,j,c,d in active:
            if abs(i-j) not in (1,n-1):
                _require(not _intersects(a,b,c,d),issue)
        active.append(r)
    return pts if _area(pts)>0 else pts[::-1]


def _intervals(edges,lo,hi,margin):
    """Interior spans at mid-height and edge shadows over the *whole* strip.

    Removing the projection of every nearby edge enlarged by margin along
    both axes is conservative for Euclidean setback. A concavity or narrow
    exclusion contained between scanlines cannot vanish between samples.
    """
    mid=(lo+hi)*.5
    crossings=[]
    shadow=[]
    low,high=lo-margin,hi+margin
    for x,y,u,v in edges:  # ascending Y
        if y>high or v<low:
            continue
        if y==v:
            a,b=x,u
        else:
            slope=(u-x)/(v-y)
            if y<=mid<v:
                crossings.append(x+slope*(mid-y))
            a=x+slope*(max(low,y)-y)
            b=x+slope*(min(high,v)-y)
        shadow.append((min(a,b)-margin,max(a,b)+margin))
    crossings.sort()
    return list(zip(crossings[::2],crossings[1::2])),shadow


def _row(all_edges,lo,hi,margin):
    inside,blocked=_intervals(all_edges[0],lo,hi,margin)
    if not inside:
        return []
    for edges in all_edges[1:]:
        spans,shadow=_intervals(edges,lo,hi,margin)
        blocked.extend(spans)
        blocked.extend(shadow)
    blocked.sort()
    free=[]
    for left,right in inside:
        for a,b in blocked:
            if a>=right or left>=right:
                break
            if b<=left:
                continue
            if a>left:
                free.append((left,a))
            left=max(left,b)
        if right>left:
            free.append((left,right))
    return free


def _intersection(a,b):
    i=j=0
    out=[]
    while i<len(a) and j<len(b):
        l=max(a[i][0],b[j][0])
        r=min(a[i][1],b[j][1])
        if r>l:
            out.append((l,r))
        if a[i][1]<b[j][1]:
            i+=1
        else:
            j+=1
    return out


def _angles(ring):
    """Parcel edges, not geographic compass labels. All angles are axial."""
    lengths=defaultdict(float)
    for a,b in _edges(ring):
        theta=math.atan2(b[1]-a[1],b[0]-a[0])%(math.pi/2)
        lengths[round(theta,9)]+=math.dist(a,b)
    angles=[0.]
    for a in sorted(lengths,key=lambda q:(-lengths[q],q)):
        if all(min(abs(a-b),math.pi/2-abs(a-b))>math.radians(2) for b in angles):
            angles.append(a)
        if len(angles)>=5:
            break
    return angles


def _shape(w,h,area):
    """Fit the most compact octagon that uses exactly the required area."""
    short=min(w,h,math.sqrt(area/.92))
    long=min(max(w,h),area/short+.08*short)
    bevel=math.sqrt(max(0., (short*long-area)/2))
    if bevel<short*1.e-6:
        bevel=0.
        long=area/short
    return (long,short,bevel) if w>h else (short,long,bevel)


def _search(outer,avoid,remaining,margin,unit_area,bands):
    bounds=_bounds(outer)
    ox,oy=(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2
    guards=margin+max(1.e-7,math.ulp(max(map(abs,bounds)))*16)
    angles=_angles(outer)
    best=None
    for angle in angles:
        c,s=math.cos(angle),math.sin(angle)
        rings=[[(c*(x-ox)+s*(y-oy),c*(y-oy)-s*(x-ox)) for x,y in poly]
               for poly in [outer,*avoid]]
        edges=[[(x,y,u,v) if y<=v else (u,v,x,y) for (x,y),(u,v) in _edges(p)] for p in rings]
        l,b,r,t=_bounds(rings[0])
        b+=guards*1.0001
        t-=guards*1.0001
        if t<=b or r-l<=2*guards:
            continue
        levels=[b+(t-b)*i/bands for i in range(bands+1)]
        spans=[_row(edges,y0,y1,guards) for y0,y1 in zip(levels,levels[1:])]
        for j0 in range(bands):
            current=spans[j0]
            y0=levels[j0]
            for j1 in range(j0,bands):
                if j1>j0:
                    current=_intersection(current,spans[j1])
                if not current:
                    break
                y1=levels[j1+1]
                h=y1-y0
                for x0,x1 in current:
                    w=x1-x0
                    capacity=w*h
                    if unit_area:
                        capacity=math.floor(capacity/unit_area)*unit_area
                    a=min(remaining,capacity)
                    if a<=0 or (best and a<best[0][0]):
                        continue
                    u,v,cut=_shape(w,h,a)
                    perimeter=2*(u+v)-4*(2-math.sqrt(2))*cut
                    compact=4*math.pi*a/(perimeter*perimeter)
                    slack=min(w-u,h-v)/math.sqrt(a)
                    score=(a,round(compact,8),round(slack,6),w*h)
                    if best is None or score>best[0]:
                        best=(score,x0+.5*(w-u),y0+.5*(h-v),u,v,cut,c,s)
    if not best:
        return None
    (a,compact,_,_),x,y,w,h,k,c,s=best
    o=[(k,0),(w-k,0),(w,k),(w,h-k),(w-k,h),(k,h),(0,h-k),(0,k)]
    if not k:
        o=[(0,0),(w,0),(w,h),(0,h)]
    xy=[[ox+c*(x+u)-s*(y+v),oy+s*(x+u)+c*(y+v)] for u,v in o]
    _ring(xy)
    actual=_area(xy)
    clearance=_clearance(xy,outer,avoid)
    _require(clearance>0 and clearance>=margin,'退界校核未通过 / Setback check failed')
    _require(math.isclose(actual,a,rel_tol=1.e-8,abs_tol=1.e-6),'面积校核未通过 / Area check failed')
    part=dict(xy=xy,area_m2=actual,clearance_m=clearance,compactness=compact)
    if unit_area:
        part.update(units=round(a/unit_area))
    return part,a


def _arrange(outer,blocked,goal,margin,unit,bands,max_parts):
    first=_search(outer,blocked,goal,margin,unit,bands)
    if not first:
        return []
    if first[1]>=goal-1.e-8:
        return [first[0]]
    # Try roughly equal blocks first. A greedy first footprint near capacity
    # often leaves just a few square metres stranded in a separate parcel.
    n=max(2,math.ceil(goal/first[1]-1.e-10))
    for count in ([n] if n<=max_parts else [])+[0]:
        parts=[]
        used=0.
        for index in range(count or max_parts):
            request=goal-used
            if count:
                remaining=count-index
                if unit:
                    request=math.ceil(round(request/unit)/remaining)*unit
                else:
                    request/=remaining
            hit=(first if not index and not count else
                 _search(outer,blocked+[q['xy'] for q in parts],request,margin,unit,bands))
            if not hit:break
            p,q=hit
            parts.append(p)
            used+=q
            if used>=goal-1.e-8:
                return parts
    return []


def _inp(text):
    maps,flows=[],[]
    rows={}
    rings=defaultdict(list)
    section=''
    for line in text.lstrip('\ufeff').splitlines():
        body=line.partition(';')[0].strip()
        if not body:continue
        if body.startswith('['):
            section=body.strip('[] ').upper()
            continue
        if section not in ('OPTIONS','MAP','SUBCATCHMENTS','POLYGONS'):
            continue
        token=[q.strip('"') for q in re.findall(r'"[^"]*"|\S+',body)]
        key=token[0]
        if section=='OPTIONS' and key.upper()=='FLOW_UNITS':
            flows.append(token[1].upper() if len(token)>1 else '')
        if section=='MAP' and key.upper()=='UNITS':
            maps.append(token[1].upper() if len(token)>1 else '')
        if section=='SUBCATCHMENTS':
            _require(len(token)>=4 and key not in rows,'分区缺项或重复 / Missing or duplicate catchment')
            rows[key]=_number(token[3])
        if section=='POLYGONS':
            rings[key].append(token[1:3])
    _require(len(maps)==1 and maps[0] in ('METERS','FEET'),
             '须明确 MAP 单位为米或英尺 / Set MAP units to Meters or Feet')
    _require(len(flows)==1 and flows[0] in ('LPS','CMS','MLD','GPM','CFS','MGD'),
             '须明确流量单位 / Specify FLOW_UNITS')
    scale=.3048 if maps[0]=='FEET' else 1.
    area_factor=4046.8564224 if flows[0] in ('GPM','CFS','MGD') else 10000.
    ids={k.casefold():k for k in rows}
    _require(len(ids)==len(rows),'分区编号大小写冲突 / Duplicate catchment name ignoring case')
    normalized={}
    for key,pts in rings.items():
        name=ids.get(key.casefold())
        _require(name and name not in normalized,'边界编号未知或混用大小写 / Unknown or ambiguous polygon identifier')
        normalized[name]=_ring(pts,scale)
    return normalized,{k:q*area_factor for k,q in rows.items()},scale


def _place(rings,areas,scale,rows,setback_m,avoid,max_parts,models=None):
    margin=_number(setback_m)
    _require(margin>=0 and type(max_parts) is int and 1<=max_parts<=16,
             '退界或分块数无效 / Invalid setback or part limit')
    plan=rows if isinstance(rows,dict) else {'rows':rows}
    rows=plan['rows']
    _require(isinstance(rows,list) and 0<len(rows)<=1000,'措施行数无效 / Invalid proposal row count')
    protected={str(k).casefold() for k in plan.get('protected',())}
    _require(protected<={key.casefold() for key in rings},'禁改区缺少边界 / Protected zone boundary missing')
    caps={str(k).casefold():_number(v) for k,v in plan.get('caps_m2',{}).items()}
    seen=set()
    parcels={k:_bounds(v) for k,v in rings.items()}
    exclusions=[_ring(q) for q in (avoid or [])]
    existing=[(_bounds(q),q) for q in exclusions]
    output=[]
    bands=52 if len(rows)<=20 else 28 if len(rows)<=100 else 16
    for row in rows:
        key=row['id']
        _require(isinstance(key,str) and key and key not in seen,'分区缺失或重复 / Empty or duplicate zone ID')
        seen.add(key)
        _require(not row.get('protected') and key.casefold() not in protected,
                 '所选分区已受保护 / Protected zone selected')
        goal=_number(row['area_m2'])
        _require(goal>0,'措施面积应大于零 / Expected positive plan area')
        _require(goal<=caps.get(key.casefold(),math.inf)+1.e-6,
                 '措施面积超出本区限制 / Zone cap exceeded')
        kind=plan.get('kind') or ('rg' if 'unit_area_m2' in row else 'deseal')
        unit=0.
        if kind=='mixed':
            kind=row.get('method')
            _require(kind in ('deseal','rg') and (kind=='rg')==('unit_area_m2' in row),
                     '分区措施不符 / Mixed method mismatch')
        if kind=='rg':
            unit=_number(row.get('unit_area_m2'))
            count=row.get('units')
            _require(unit>0 and type(count) is int and count>0 and
                     math.isclose(count*unit,goal,rel_tol=1.e-8,abs_tol=1.e-6),
                     '雨水花园面积与单元数不一致 / Rain garden unit area mismatch')
        info=dict(id=key,area_m2=goal,placed_m2=0.,parts=[],status='unplaced',reason='',kind=kind)
        output.append(info)
        if key not in rings or key not in areas:
            info['reason']='缺少分区边界 / Missing catchment boundary'
            continue
        outer=rings[key]
        actual=_area(outer)
        if models:
            actual-=math.fsum(_area(q) for q in models[key]['holes'])
        info.update(boundary_m2=actual,model_m2=areas[key])
        if (not math.isclose(actual,areas[key],abs_tol=.5,rel_tol=.01)
                or not math.isclose(actual,_number(row.get('model_m2',areas[key])),abs_tol=.5,rel_tol=.01)):
            info['reason']='图示面积与模型面积不符 / Boundary does not match model area'
            continue
        if goal>=actual:
            info['reason']='目标面积不留退界 / No room for boundary clearance'
            continue
        # Treat other mapped catchments as excluded, including protected zones.
        box=parcels[key]
        blocked=[p for b,p in existing if _near(b,box,margin)]
        blocked.extend(p for k,p in rings.items() if k!=key and _near(parcels[k],box,margin))
        if models:blocked.extend(models[key]['holes'])
        parts=_arrange(outer,blocked,goal,margin,unit,bands,max_parts)
        if not parts:
            info['reason']='未找到满足退界和面积的组合 / No verified fit within the search limits'
            continue
        placed=math.fsum(i['area_m2'] for i in parts)
        _require(math.isclose(placed,goal,abs_tol=1.e-6,rel_tol=1.e-8),
                 '合计面积校核未通过 / Area total mismatch')
        if unit:
            _require(sum(p['units'] for p in parts)==count,'单元数校核未通过 / Unit count mismatch')
        if models:
            for p in parts:p['pieces']=_project(p,models[key]['triangles'])
        info.update(placed_m2=placed,parts=parts,status='placed')
        existing.extend((_bounds(p['xy']),p['xy']) for p in parts)
    return dict(schema='Flowline.concept/1',units='m',map_scale=scale,setback_m=margin,
                rows=output,complete=all(row['status']=='placed' for row in output),
                placed_m2=math.fsum(row['placed_m2'] for row in output),
                requested_m2=math.fsum(row['area_m2'] for row in output),warning=NOTICE)


def place(inp,rows,*,setback_m=1.,avoid=None,max_parts=4):
    """INP text plus a plan or its rows. Input exclusions and all returned XY
    are in metres. Multiply original map coordinates by map_scale to obtain m.
    No approximate overlay is emitted for a schematic or unverified map.
    """
    if isinstance(rows,dict) and rows.get('source_sha256'):
        _require(hashlib.sha256(inp.encode('utf8')).hexdigest()==rows['source_sha256'],
                 '请使用生成优化方案时的原始模型 / Use the original plan input')
    return _place(*_inp(inp),rows,setback_m,avoid,max_parts)


def _surface(zone):
    """Extract actual TIN boundary cycles rather than a simplified map hull."""
    msg='三角网有折叠、断开或未配对边界 / Folded, disconnected or unpaired surface'
    verts=[]
    _require(3<=len(zone['vertices'])<=100000 and 1<=len(zone['faces'])<=100000,msg)
    for q in zone['vertices']:
        _require(len(q)==3,msg)
        verts.append(tuple(_number(v) for v in q))
    _require(len({q[:2] for q in verts})==len(verts),msg)
    pairs=set()
    tris=[]
    for face in zone['faces']:
        _require(len(face)==3 and all(type(i) is int and 0<=i<len(verts) for i in face),msg)
        a,b,c=face
        t=_cross(verts[a],verts[b],verts[c])
        _require(abs(t)>1.e-12,msg)
        if t<0:b,c=c,b
        for edge in ((a,b),(b,c),(c,a)):
            _require(edge not in pairs,msg)
            pairs.add(edge)
        tris.append((verts[a],verts[b],verts[c]))
    unpaired={(a,b) for a,b in pairs if (b,a) not in pairs}
    nxt=dict(unpaired)
    _require(nxt and len(nxt)==len(unpaired) and set(nxt)==set(nxt.values()),msg)
    positive,holes=[],[]
    while nxt:
        first=min(nxt)
        index=first
        points=[]
        while True:
            points.append(verts[index][:2])
            index=nxt.pop(index)
            if index==first:break
        (positive if _area(points)>0 else holes).append(_ring(points))
    _require(len(positive)==1 and all(_inside(h[0],positive[0]) for h in holes),msg)
    area=_area(positive[0])-math.fsum(map(_area,holes))
    _require(math.isclose(area,math.fsum(map(_area,tris)),rel_tol=1.e-8,abs_tol=1.e-6),msg)
    return positive[0],area,dict(holes=holes,triangles=tris)


def _project(part,tris):
    """Clip triangles against the convex outline with linear XYZ interpolation."""
    polygon=part['xy']
    bb=_bounds(polygon)
    pieces=[]
    for tri in tris:
        if not _near(bb,_bounds([p[:2] for p in tri]),0.):
            continue
        pts=list(tri)
        for a,b in _edges(polygon):
            if not pts:break
            poly=[]
            start=pts[-1]
            u=_cross(a,b,start)
            for end in pts:
                v=_cross(a,b,end)
                if u*v<0:
                    fraction=u/(u-v)
                    poly.append(tuple(s+(e-s)*fraction for s,e in zip(start,end)))
                if v>=0:
                    poly.append(end)
                start,u=end,v
            pts=poly
        for i in range(2,len(pts)):
            xyz=[pts[0],pts[i-1],pts[i]]
            if _area(xyz)>1.e-10:
                pieces.append(dict(alpha=255,xyz=[list(v) for v in xyz]))
    measured=math.fsum(_area(p['xyz']) for p in pieces)
    _require(pieces and math.isclose(measured,part['area_m2'],abs_tol=1.e-6,rel_tol=1.e-8),
             '三角网投影与措施面积不符 / Surface projection mismatch')
    return pieces


def place_site(site,rows,*,setback_m=1.,avoid=None,max_parts=4):
    """World-metre ModelSite.json or Paint.json. IDs are matched by key, never
    by list position. A triangulated hole is an automatic exclusion. Returns
    each part's XYZ fragments with alpha 255 as geometric coverage only.
    """
    _require(isinstance(site,dict) and site.get('units')=='m','请提供米制地形 / Metric terrain required')
    if site.get('schema')=='Flowline.paint/1':
        zones=list(site['terrain'].items())
    else:
        _require(site.get('format')=='SWMM-Site/1','需要 SWMM 场地数据 / SWMM site data required')
        zones=[(z.get('id') or z['name'],z) for z in site['zones']]
    rings,areas,models={},{},{}
    for key,zone in zones:
        _require(key and key not in models,'场地编号重复 / Duplicate site key')
        rings[key],areas[key],models[key]=_surface(zone)
    return _place(rings,areas,1.,rows,setback_m,avoid,max_parts,models)
