"""Map registered PSD alpha runs to original triangulated, metre-based site surfaces."""
import math,re
from collections import defaultdict,Counter

LIMIT=40000
def check(ok,zh='请重新核对图纸与交接包',en='Check sheet and design package'):
    if not ok:raise ValueError(zh+' / '+en)

def runs(box,mask):
    # No squaring of alpha and no thresholding. Combine identical horizontal runs only.
    x,y,right,bottom=box
    check(mask.size==(right-x,bottom-y) and mask.mode=='L')
    raw=mask.tobytes()
    width=mask.width
    opened={}
    count=0
    pattern=re.compile(rb'([^\0])\1*')
    for row in range(mask.height+1):
        current={}
        for hit in pattern.finditer(raw[row*width:(row+1)*width]):
            key=(hit[0][0],x+hit.start(),x+hit.end())
            current[key]=opened.pop(key,y+row)
        for (alpha,left,end),top in opened.items():
            count+=1
            check(count<=LIMIT,'笔触分块超过 4 万，请简化笔触或分批导出','Over 40,000 runs. Simplify the painted layer or split the sheet.')
            yield left,top,end,y+row,alpha
        opened=current

def capture(rings,box,mask):
    return dict(rings=rings,runs=list(runs(box,mask)))

def cross(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(p[0]-a[0])*(b[1]-a[1])

def signed(points):
    return .5*math.fsum(cross(points[0],a,b)for a,b in zip(points[1:],points[2:]))

def trim(points,axis,k,direction):
    out=[]
    if not points:return out
    p=points[-1];s=direction*(p[axis]-k)
    for q in points:
        t=direction*(q[axis]-k)
        if s*t<0:
            f=s/(s-t)
            u=p[1-axis]+f*(q[1-axis]-p[1-axis])
            out.append((u,k) if axis else (k,u))
        if t>=0:out.append(q)
        p=q;s=t
    return out

def clip(tri,rect):
    l,t,r,b,_=rect
    poly=trim(tri,0,l,1)
    poly=trim(poly,0,r,-1)
    poly=trim(poly,1,t,1)
    return trim(poly,1,b,-1)

def project(q,tri,xyz,den):
    u=cross(tri[1],tri[2],q)/den
    v=cross(tri[2],tri[0],q)/den
    return [math.fsum((u*a,v*b,(1-u-v)*c)) for a,b,c in zip(*xyz)]

def finite(x):
    return type(x) in (int,float) and math.isfinite(x) and abs(x)<1e10

def mesh(name,ring,px,zone):
    # Bind each SWMM boundary vertex to the corresponding exact pixel vertex. Interior
    # vertices use the fitted axis scales. Reject folds, holes and unpaired seams.
    mismatch=(name+' 的投影或三角网与图纸不一致',name+' has a different boundary or a folded mesh')
    points=zone['vertices'];faces=zone['faces']
    check(3<=len(points)<=20000 and 0<len(faces)<=30000 and len(ring)==len(px),*mismatch)
    check(all(len(p)==3 and all(map(finite,p)) for p in points),*mismatch)
    check(len(set((x,y) for x,y,z in points))==len(points),*mismatch)
    check(len(points)*len(ring)<=3000000,'三角网过密，请简化边界','Mesh boundary too complex')
    ids=[min(range(len(points)),key=lambda j:math.dist(p,points[j][:2])) for p in ring]
    check(len(set(ids))==len(ring) and all(math.dist(p,points[j][:2])<.001 for p,j in zip(ring,ids)),*mismatch)
    boundaries={tuple(sorted((j,k)))for j,k in zip(ids,ids[1:]+ids[:1])}
    fixed=dict(zip(ids,px))
    def transform(axis):
        low,high=(fn(p[axis]for p in ring)for fn in (min,max))
        a,b=(fn(p[axis]for p in px)for fn in ((max,min)if axis else(min,max)))
        return lambda t:a+(b-a)*(t-low)/(high-low)
    tx,ty=transform(0),transform(1)
    uv=[fixed[j]if j in fixed else (tx(x),ty(y)) for j,(x,y,_)in enumerate(points)]
    edges=Counter()
    triangles=[]
    for f in faces:
        check(len(f)==3 and all(type(j)is int and 0<=j<len(points)for j in f),*mismatch)
        a,b,c=f
        if cross(points[a],points[b],points[c])<0:b,c=c,b
        coords=[points[j] for j in (a,b,c)]
        tri=[uv[j] for j in (a,b,c)]
        den=cross(*tri)
        check(cross(*coords)>1.e-10 and den< -1.e-10,*mismatch)
        edges.update(((a,b),(b,c),(c,a)))
        triangles.append((tri,coords,den))
    check(all(n==1 for n in edges.values()),*mismatch)
    check(boundaries=={tuple(sorted((a,b))) for a,b in edges if (b,a) not in edges},*mismatch)
    check(math.isclose(abs(signed(ring)),math.fsum(signed(t[1])for t in triangles),rel_tol=.0001,abs_tol=.002),*mismatch)
    return triangles

def build(book,info,drawing,site,mapping,files):
    from ps_feedback import _ring,MAP_FACTORS
    check(site['format']=='SWMM-Site/1' and site['units']=='m' and site['flowline']['project']==book.key==info['source'])
    check(book.mapunit in MAP_FACTORS,'图纸地图单位须为米或英尺','Set the map units to metres or feet')
    scale=math.sqrt(MAP_FACTORS[book.mapunit])
    objects={z['name']:z for z in site['zones']}
    check(len(objects)==len(site['zones'])==len(mapping)==len(set(mapping.values())) and set(objects)==set(mapping))
    check(set(mapping)==set(book.poly) and len(mapping)<=1000,'交接包必须逐区匹配全场地','Match all catchments one to one')
    plan={k:[(x*scale,y*scale) for x,y in _ring(ring)]for k,ring in book.poly.items()}
    rows={r['id']:r for r in info['rows']}
    zones=[]
    terrain={}
    count=bound=faces_total=0
    for key,model in mapping.items():
        obj=objects[key]
        check(abs(obj['imperv']-book.imp[key])<1e-6)
        faces_total+=len(obj['faces'])
        check(faces_total<=100000,'全场最多 10 万三角面','Limit terrain to 100,000 triangles')
        triangles=mesh(key,plan[key],drawing['rings'][key],obj)
        terrain[key]=dict(vertices=obj['vertices'],faces=obj['faces'])
        if key not in rows:continue
        r=rows[key]
        pieces=[]
        bound+=len(triangles)*len(drawing['runs'])
        check(bound<=12000000,'三角面与笔触组合过多，请分区导出','Too many face / paint intersections. Export a smaller selection.')
        for tri,xyz,den in triangles:
            xx,yy=zip(*tri)
            xmin,xmax,ymin,ymax=min(xx),max(xx),min(yy),max(yy)
            for rect in drawing['runs']:
                l,t,u,b,alpha=rect
                if xmin>=u or xmax<=l or ymin>=b or ymax<=t:continue
                poly=clip(tri,rect)
                if len(poly)<3:continue
                coords=[project(p,tri,xyz,den)for p in poly]
                if signed(coords)<=1e-10:continue
                count+=1
                check(count<=LIMIT,'裁切面超过 4 万，请简化笔触','Over 40,000 clipped faces. Simplify the paint.')
                pieces.append(dict(alpha=alpha,xyz=coords))
        area=math.fsum(signed(p['xyz'])for p in pieces)
        weighted=math.fsum(signed(p['xyz'])*p['alpha']/255 for p in pieces)
        reference=r['map_painted_m2']
        check(pieces and math.isclose(weighted,reference,abs_tol=.015,rel_tol=.002),
              key+' 的几何面积与图面覆盖不符，请提高出图分辨率',key+' mask area mismatch. Use a higher sheet resolution.')
        zones.append(dict(id=key,model=model,area_m2=area,weighted_m2=weighted,model_paint_m2=r['area_m2'],
                          pieces=pieces,**{k:r[k] for k in ('before','after','zone_m2','lid_m2','nonlid_m2','coverage_pct','removed_m2')}))
    check(len(zones)==len(rows)>0)
    return dict(schema='Flowline.paint/1',units='m',source=book.key,digest=info['digest'],
                page=info['page_id'],dpi=info['dpi'],files=files,assumption=info['assumption'],strength=info['strength'],
                plan=plan,terrain=terrain,zones=zones,totals=dict(info['totals'],pieces=count,projected_m2=math.fsum(z['area_m2']for z in zones),
                                             weighted_m2=math.fsum(z['weighted_m2']for z in zones)))
