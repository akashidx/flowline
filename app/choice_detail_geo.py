"""Metric placement details. No raster sampling, nearest-height filling or vertical display offsets."""
from collections import defaultdict
import json
import math
import choice_site as site
import opt_spatial as geo

__version__='5.7.0'
_DENSE='地形过密或改绘块过多，请分批或缩小范围 / Too many details or dense TIN. Reduce the scope.'
_PROOF='改绘、原包和地形的关联校验失败 / Placement, edit or terrain mismatch'
_MESH='地形高程不明确或局部覆盖不足 / Ambiguous or incomplete terrain'
_LIMIT=12000
_TOTAL=48000
_EPS=1.e-8
_edges=geo._edges
_area=geo._area
_need=site._need


def _bounds(poly):
    return geo._bounds([p[:2] for p in poly])


def _centroid(ring):
    a=ring[0]
    cells=[(geo._cross(a,b,c),b,c) for b,c in _edges(ring)]
    total=3*math.fsum(v for v,_,_ in cells)
    _need(total>0,_MESH)
    return [a[i]+math.fsum(v*((b[i]-a[i])+(c[i]-a[i])) for v,b,c in cells)/total
            for i in (0,1)]


def _direction(part):
    # Each numerator is twice the plan area times the negative gradient.
    # Summing directly avoids dividing by tiny clipped triangle areas.
    gx=[]
    gy=[]
    for item in part['pieces']:
        a,b,c=item['xyz']
        x,y,z=[q-p for p,q in zip(a,b)]
        X,Y,Z=[q-p for p,q in zip(a,c)]
        gx.append(y*Z-z*Y)
        gy.append(z*X-x*Z)
    x,y=math.fsum(gx),math.fsum(gy)
    norm=math.hypot(x,y)
    grade=50*norm/part['area_m2']
    return ([x/norm,y/norm],grade) if grade>1.e-8 else (None,0.)


def _project(p,a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    k=((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y)
    if k<=0:return list(a)
    if k>=1:return list(b)
    return [a[0]+k*x,a[1]+k*y]


def _nearest(key,part,parts,rings,bans):
    # Binding has already rejected intersections, touching and containment.
    # In 2D at least one endpoint of a shortest connector is a segment vertex.
    xy=part['xy']
    bb=_bounds(xy)
    gap=part['clearance_m']
    best=None
    labels=[('boundary',key,rings[key])]
    labels.extend(('exclusion',str(i),ring) for i,ring in enumerate(bans,1))
    labels.extend(('zone',k,ring) for k,ring in rings.items() if k!=key)
    labels.extend(('part',f"{k}:{p['index']}",p['xy']) for (k,i),p in parts.items() if p is not part)
    target=gap+1.e-6
    for kind,ident,ring in labels:
        if not geo._near(bb,_bounds(ring),target):continue
        for c,d in _edges(ring):
            if not geo._near(bb,_bounds([c,d]),target):continue
            for a,b in _edges(xy):
                for u,v in ((a,_project(a,c,d)),(b,_project(b,c,d)),
                            (_project(c,a,b),c),(_project(d,a,b),d)):
                    distance=math.dist(u,v)
                    if best is None or distance<best[0]:
                        best=distance,dict(a=list(u),b=list(v),kind=kind,id=ident,edge=[list(c),list(d)])
    _need(best and math.isclose(best[0],gap,abs_tol=1.e-6,rel_tol=1.e-9),_PROOF)
    return best[1]


def _measure(key,part,parts,rings,bans):
    values={k:part[k] for k in ('xy','area_m2','surface_m2','min_z','max_z','slope_pct',
                                'max_slope_pct','clearance_m')}
    values['center']=_centroid(part['xy'])
    values['nearest']=_nearest(key,part,parts,rings,bans)
    values['down'],values['grade_pct']=_direction(part)
    return values


def _frame(old,new):
    xmin,ymin,xmax,ymax=_bounds(old['xy']+new['xy']+[old['nearest']['b'],new['nearest']['b']])
    w,h=xmax-xmin,ymax-ymin
    span=max(w,h)
    extra=max(.12*span,.05)
    padx=max(extra,(.74*span-w)*.5+extra)
    pady=max(extra,(.74*span-h)*.5+extra)
    return [xmin-padx,ymin-pady,xmax+padx,ymax+pady]


def _between(a,b,axis,t):
    # A canonical edge direction makes shared vertices numerically identical.
    if a[axis]>b[axis]:a,b=b,a
    if t==a[axis]:return list(a)
    if t==b[axis]:return list(b)
    f=(t-a[axis])/(b[axis]-a[axis])
    return [t if i==axis else p+(q-p)*f for i,(p,q) in enumerate(zip(a,b))]


def _clip(tri,box):
    pts=[list(p) for p in tri]
    for axis,t,sign in ((0,box[0],1),(1,box[1],1),(0,box[2],-1),(1,box[3],-1)):
        if not pts:return []
        out=[]
        a=pts[-1]
        u=(a[axis]-t)*sign
        for b in pts:
            v=(b[axis]-t)*sign
            if u*v<0:out.append(_between(a,b,axis,t))
            if v>=0:out.append(b)
            a,u=b,v
        pts=out
    return [[pts[0],pts[j-1],pts[j]] for j in range(2,len(pts))
            if geo._cross(pts[0],pts[j-1],pts[j])>1.e-12]


def _local(terrain,box,limit):
    owners=[]
    triangles=[]
    for bounds,key,tri in terrain:
        if geo._near(bounds,box,0):
            clipped=_clip(tri,box)
            _need(len(triangles)+len(clipped)<=limit,_DENSE)
            triangles.extend(clipped)
            owners.extend([key]*len(clipped))
    _need(triangles,_MESH)
    return owners,triangles


def _nice(x):
    # Decimal contour spacing, with no more than about ten levels per detail.
    scale=10**math.floor(math.log10(x))
    return next(n*scale for n in (1.,2.,2.5,5.,10.) if n*scale>=x*(1-1.e-12))


def _isoline(tri,z):
    points=set()
    if all(p[2]==z for p in tri):return None
    for a,b in _edges(tri):
        if a[2]==z:points.add(tuple(a[:2]))
        if min(a[2],b[2])<z<max(a[2],b[2]):points.add(tuple(_between(a,b,2,z)[:2]))
    if len(points)==2:return tuple(sorted(points))
    return None


def _paths(lines):
    graph=defaultdict(set)
    for a,b in lines:
        graph[a].add(b)
        graph[b].add(a)
    # Do not invent which branches meet at a saddle. Never merge across zones.
    junctions={p for p,v in graph.items() if len(v)!=2}
    for p in sorted(junctions)+sorted(graph.keys()-junctions):
        while graph[p]:
            chain=[p]
            a=p
            while graph[a]:
                b=min(graph[a])
                graph[a].remove(b)
                graph[b].remove(a)
                chain.append(b)
                if b==p or b in junctions:break
                a=b
            yield [list(p) for p in chain]


def _contours(owners,triangles):
    low=min(v[2] for tri in triangles for v in tri)
    high=max(v[2] for tri in triangles for v in tri)
    if high-low<1.e-8:return low,high,0.,[]
    step=_nice((high-low)/10)
    lo,hi=math.ceil(low/step),math.floor(high/step)
    _need(hi-lo<20,_DENSE)
    paths=[]
    count=0
    for i in range(lo,hi+1):
        z=i*step
        lines=defaultdict(set)
        for key,tri in zip(owners,triangles):
            edge=_isoline(tri,z)
            if edge:lines[key].add(edge)
        for name,edges in sorted(lines.items()):
            count+=len(edges)
            _need(count<=36000,_DENSE)
            paths.extend(dict(id=name,z=z,xy=xy) for xy in _paths(edges))
    return low,high,step,paths


def _chord(poly,center,u):
    """Convex polygon intersected by a line. Signed distances referenced to center."""
    x,y=center
    dx,dy=u
    def side(p):return dx*(p[1]-y)-dy*(p[0]-x)
    def value(p):return (dx*(p[0]-x)+dy*(p[1]-y),p[2] if len(p)==3 else 0.)
    pts=[]
    for a,b in _edges(poly):
        r,s=side(a),side(b)
        if abs(r)<=1.e-10:
            pts.append(value(a))
        elif abs(s)>1.e-10 and r*s<0:
            if r>s:a,b,r,s=b,a,s,r
            m,v=value(a)
            n,w=value(b)
            t=r/(r-s)
            pts.append((m+t*(n-m),v+t*(w-v)))
    if len(pts)<2:return None
    a,b=min(pts),max(pts)
    if b[0]-a[0]>1.e-10:return a[0],b[0],a[1],b[1]


def _height(s,t):
    if t==s[0]:return s[2]
    if t==s[1]:return s[3]
    return s[2]+(s[3]-s[2])*((t-s[0])/(s[1]-s[0]))


def _merge(chords):
    # A cut exactly along a common edge sees the same interval on both TIN
    # faces. Count it only once. Refuse distinct elevations on the same span.
    spans=[]
    for s in sorted(chords,key=lambda c:(c[0],-c[1],c[4])):
        if spans and s[0]<spans[-1][1]:
            last=spans[-1]
            end=min(s[1],last[1])
            if end-s[0]>_EPS:
                _need(all(abs(_height(last,x)-_height(s,x))<=1.e-6 for x in (s[0],end)),_MESH)
            if s[1]<=last[1]:continue
            s=(end,s[1],_height(s,end),s[3],s[4])
        spans.append(s)
    return spans


def _section(old,new,owners,triangles,box,key):
    center=new['center']
    unit=new['down'] or [1.,0.]
    chords=[]
    for name,tri in zip(owners,triangles):
        hit=_chord(tri,center,unit)
        if hit:chords.append((*hit,name))
    spans=_merge(chords)
    _need(spans,_MESH)
    start,stop=spans[0][0],spans[-1][1]
    def point(t):
        return [min(box[i+2],max(box[i],center[i]+unit[i]*t)) for i in range(2)]
    def overlaps(what):
        chord=_chord(what['xy'],center,unit)
        result=[]
        if chord:
            for a,b,_,_,owner in spans:
                if owner!=key:continue
                lo=max(a,chord[0])-start
                hi=min(b,chord[1])-start
                if hi<=lo:continue
                if result and lo<=result[-1][1]:result[-1][1]=hi
                else:result.append([lo,hi])
            _need(abs(math.fsum(b-a for a,b in result)-(chord[1]-chord[0]))<=1.e-6,_MESH)
        return result
    heights=[z for s in spans for z in s[2:4]]
    segments=[dict(d0=a-start,d1=b-start,z0=p,z1=q,id=name) for a,b,p,q,name in spans]
    return dict(a=point(start),b=point(stop),length_m=stop-start,
                min_z=min(heights),max_z=max(heights),segments=segments,
                method='mean_gradient' if new['down'] else 'level',
                old=overlaps(old),new=overlaps(new))


def _parts(option):
    return {(row['id'],p['index']):p for row in option['rows'] for p in row['parts']}


def _detail(key,index,name,kind,oldparts,newparts,rings,bans,terrain,limit):
    old=_measure(key,oldparts[(key,index)],oldparts,rings,bans)
    new=_measure(key,newparts[(key,index)],newparts,rings,bans)
    dx,dy=[b-a for a,b in zip(old['center'],new['center'])]
    box=_frame(old,new)
    owners,triangles=_local(terrain,box,limit)
    low,high,step,contours=_contours(owners,triangles)
    section=_section(old,new,owners,triangles,box,key)
    return dict(id=key,model=name,index=index,kind=kind,units=newparts[(key,index)]['units'],
                box=box,old=old,new=new,dx=dx,dy=dy,shift_m=math.hypot(dx,dy),
                triangles=triangles,triangle_ids=owners,contours=contours,interval_m=step,
                min_z=low,max_z=high,section=section)


def _build(plans,design,original,revised,option_id):
    # Replay the same proof as bind() and review(). No native files are opened
    # in a host program and no source path is inferred from older documents.
    _need(revised['review']['id']==option_id and
          type(revised['review']['changed']) is int and revised['review']['changed']>=0,_PROOF)
    _need(revised['review']['changed']<=64,_DENSE)
    a=site._Bundle(plans,'Choices.json')
    b=site._Bundle(design,'Link.json')
    doc=a.doc
    text,rings,areas=site._verify_choices(a)
    names,models=site._verify_site(b,text,doc['capacity'],rings,areas)
    site._clearances(doc,rings)
    baseline=site._assemble(doc,b.doc,names,models,a.digest,b.digest)
    _need(site._equal(original,baseline),_PROOF)
    ident={key:baseline[key] for key in ('source','source_sha256','choices_sha256','link_sha256')}
    changed=next((o for o in revised['options'] if o['id']==option_id),None)
    _need(changed,_PROOF)
    reference=next((o for o in baseline['options'] if o['id']==option_id),None)
    _need(reference and changed['kind']==reference['kind'],_PROOF)
    methods={r['id']:site._method(reference,r) for r in reference['rows']}
    edit=dict(ident,schema='Flowline.choice-edit/1',units='m',id=option_id,rows=[])
    for row in changed['rows']:
        key=row['id']
        _need(key in methods and site._method(changed,row)==methods[key],_PROOF)
        record=dict(id=key,model=row['model'],
                    parts=[dict(index=p['index'],xy=p['xy']) for p in row['parts']])
        if reference['kind']=='mixed':record['method']=row['method']
        edit['rows'].append(record)
    review=site._edit(doc,names,edit,ident)
    site._clearances(doc,rings)
    rebuilt=site._assemble(doc,b.doc,names,models,a.digest,b.digest)
    rebuilt['review']=review
    _need(site._equal(revised,rebuilt),_PROOF)
    details=measure_change(doc,rings,names,models,reference,changed,review)
    a.confirm()
    b.confirm()
    return details


def measure_change(doc,rings,names,models,reference,changed,review):
    """Inputs are two verified TIN packets produced in the same binding."""
    _need(reference['id']==changed['id']==review['id'] and reference['kind']==changed['kind'] and
          type(review['changed']) is int and review['changed']>=0,_PROOF)
    _need(review['changed']<=64,_DENSE)
    methods={r['id']:site._method(reference,r) for r in reference['rows']}
    oldparts,newparts=_parts(reference),_parts(changed)
    _need(oldparts.keys()==newparts.keys(),_PROOF)
    bans=[geo._ring(r) for r in doc['map']['exclusions']]
    terrain=[(_bounds(tri),key,tri) for key,m in models.items() for tri in m['triangles']]
    details=[]
    count=size=0
    for key,index in oldparts:
        shape=oldparts[key,index]['xy']
        moved=newparts[key,index]['xy']
        if site._shift(shape,moved)<=1.e-7:continue
        item=_detail(key,index,names[key],methods[key],oldparts,newparts,rings,bans,
                     terrain,min(_LIMIT,_TOTAL-count))
        count+=len(item['triangles'])
        size+=len(json.dumps(item,allow_nan=False,ensure_ascii=False).encode('utf8'))
        _need(size<=32*1024**2,_DENSE)
        details.append(item)
    _need(len(details)==review['changed'],_PROOF)
    return details


def build(plans,design,original_packet,revised_packet,option_id):
    """One local metric detail per changed part, using the verified source TIN."""
    try:
        return _build(plans,design,original_packet,revised_packet,option_id)
    except (KeyError,IndexError,TypeError,AttributeError,ArithmeticError,UnicodeError,
            RecursionError,AssertionError,OSError,json.JSONDecodeError):
        raise ValueError(_PROOF) from None
