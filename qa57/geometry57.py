"""Geometry and drawings. No production imports; all distances in world metres."""
import math,csv,io
from collections import defaultdict
from raw57 import require, close, number

EPS=1e-8


def edges(p):return list(zip(p,p[1:]+p[:1]))


def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def signed(p):return math.fsum(cross(p[0],a,b) for a,b in edges(p))/2


def point_line(p,a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    t=min(1,max(0,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y)))
    return math.hypot((p[0]-a[0])-t*x,(p[1]-a[1])-t*y)


def gap(a,b,c,d):
    if cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0:return 0.
    return min(point_line(a,c,d),point_line(b,c,d),point_line(c,a,b),point_line(d,a,b))


def inside(p,r):
    x,y=p
    return bool(sum((a[1]>y)!=(b[1]>y) and x<a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]) for a,b in edges(r))%2)


def ring(r,convex=False):
    p=[(number(x),number(y)) for x,y in r]
    require(3<=len(p)<=1024 and len(set(p))==len(p),'ring must have unique vertices')
    require(max(max(abs(x),abs(y)) for x,y in p)<1e8,'invalid world coordinates')
    require(abs(signed(p))>1e-6,'collapsed boundary')
    e=edges(p)
    for i,(a,b) in enumerate(e):
        require(math.dist(a,b)>EPS,'zero edge')
        for j,(c,d) in enumerate(e[:i]):
            if j==i-1 or (i==len(e)-1 and j==0):continue
            require(gap(a,b,c,d)>EPS,'self intersection')
        if convex:
            require(all(cross(a,b,q)>=-EPS for q in p),'footprint is not convex and CCW')
    return p


def separation(p,r,containment=False):
    d=min(gap(a,b,c,f) for a,b in edges(p) for c,f in edges(r))
    require(d>EPS,'crossing or touching a forbidden edge')
    require(inside(p[0],r)==containment and not inside(r[0],p),'wrong zone or overlap')
    return d


def index(rows):
    out={r['id']:r for r in rows}
    require(len(out)==len(rows)==len({k.casefold() for k in out}),'duplicate id')
    return out


def same(p,q):
    return len(p)==len(q) and all(math.dist(a,b)<=EPS for a,b in zip(p,q))


def site(m,mp):
    require(mp['units']=='m' and set(mp['rings'])==set(m.rings),'world map coverage or units')
    close(mp['scale'],m.map_scale,'map scale',1e-12)
    rings={k:ring(v) for k,v in mp['rings'].items()}
    for k,r in rings.items():
        s=m.rings[k];s=s if signed(s)>0 else s[::-1]
        require(same(r,s),k+' original polygon does not match INP')
    return rings,[ring(x) for x in mp['exclusions']]


def check_layout(m,plan,layout,space,setback):
    rings,blocked=space
    require(layout['units']=='m' and layout['complete'] is True,'layout incomplete')
    close(layout['map_scale'],m.map_scale,'map_scale')
    close(layout['setback_m'],setback,'setback')
    require(setback>=0,'negative setback')
    parts=[];out={}
    edits=index(plan['rows']);zones=index(layout['rows'])
    require(set(edits)==set(zones),'layout coverage')
    for sid,r in zones.items():
        a=edits[sid];method=a.get('method',plan['kind'])
        require(r['kind']==method and r['status']=='placed' and r['parts'],sid+' wrong method or status')
        area=abs(signed(rings[sid]))
        close(r['boundary_m2'],area,sid+' boundary')
        close(r['model_m2'],m.area[sid],sid+' model area')
        close(r['area_m2'],a['area_m2'],sid+' allocation')
        out[sid]=dict(area_m2=0.,units=0,clearance_m=[],part_m2=[],boundary_m2=area)
        for item in r['parts']:
            p=ring(item['xy'],True)
            area=signed(p)
            close(item['area_m2'],area,sid+' part polygon area')
            if 'compactness' in item:
                perimeter=math.fsum(math.dist(*e) for e in edges(p))
                close(item['compactness'],4*math.pi*area/perimeter**2,'compactness')
            units=item.get('units',0)
            require(type(units) is int and units>=0 and (units>0)==(method=='rg'),sid+' bad RG count')
            if units:close(area,units*a['unit_area_m2'],sid+' fractional RG')
            out[sid]['units']+=units
            out[sid]['area_m2']+=area
            out[sid]['part_m2'].append(area)
            parts.append((sid,p,item['clearance_m']))
        require(out[sid]['units']==a.get('units',0),sid+' RG unit allocation')
        close(out[sid]['area_m2'],a['area_m2'],sid+' drawn area')
        close(out[sid]['area_m2'],r['placed_m2'],sid+' placed area')
    for i,(sid,p,v) in enumerate(parts):
        d=min(separation(p,r,k==sid) for k,r in rings.items())
        for r in blocked:d=min(d,separation(p,r))
        for j,(_,q,_) in enumerate(parts):
            if i!=j:d=min(d,separation(p,q))
        require(d>=setback-EPS,sid+' setback failure')
        close(d,v,sid+' stated min clearance')
        out[sid]['clearance_m'].append(d)
    total=math.fsum(v['area_m2'] for v in out.values())
    for k in ['requested_m2','placed_m2']:close(total,layout[k],'all '+k)
    close(total,plan['area_m2'],'layout vs total')
    return out


def readcsv(data):
    rows=csv.DictReader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True)
    require(rows.fieldnames and len(set(rows.fieldnames))==len(rows.fieldnames),'bad CSV header')
    result=list(rows)
    require(all(None not in r and None not in r.values() for r in result),'bad CSV columns')
    return result


def parse_dxf(data):
    raw=[s.strip() for s in data.decode('ascii').splitlines()]
    require(len(raw)%2==0 and raw[-2:]==['0','EOF'],'DXF truncated')
    pairs=list(zip(raw[::2],raw[1::2]))
    require(pairs.count(('9','$INSUNITS'))==1 and
            pairs[pairs.index(('9','$INSUNITS'))+1]==('70','6'),'DXF length units')
    p=pairs.index(('2','ENTITIES'))+1
    out=defaultdict(list)
    while pairs[p]!=('0','ENDSEC'):
        require(pairs[p]==('0','LWPOLYLINE'),'unexpected DXF entity')
        fields=defaultdict(list);p+=1
        while pairs[p][0]!='0':
            k,v=pairs[p];fields[k].append(v);p+=1
        require(set(fields)<={'8','90','70','100','10','20'} and fields['70']==['1']
                and len(fields['8'])==1 and fields['90']==[str(len(fields['10']))]
                and len(fields['10'])==len(fields['20']),'unclosed, curved or invalid DXF')
        out[fields['8'][0]].append(ring(zip(fields['10'],fields['20'])))
    return out


def check_tables(a,files,space):
    rows=readcsv(files['Measures.csv'])
    points=readcsv(files['Footprints.csv'])
    measures={(r['file'],r['catchment']):r for r in rows}
    pts={(int(r['option']),r['catchment'],int(r['part']),int(r['vertex'])):r for r in points}
    require(len(measures)==len(rows) and len(pts)==len(points),'duplicate CSV entries')
    dxf=parse_dxf(files['Footprints.dxf'])
    def match(layer,p):
        matches=[i for i,q in enumerate(dxf[layer]) if same(q,p)]
        require(len(matches)==1,layer+' missing or duplicate DXF path')
        dxf[layer].pop(matches[0])
    rings,obstacles=space
    for k,p in rings.items():match('FL_PROTECT' if k in a['capacity']['protected'] else 'FL_SITE',p)
    for p in obstacles:match('FL_AVOID',p)
    for i,o in enumerate(a['options'],1):
        s=o['score'];plan=s['plan'];items=index(o['layout']['rows'])
        file=f'{i:02}-{o["role"]}.inp'
        for v in plan['rows']:
            sid=v['id'];method=v.get('method',plan['kind'])
            require((file,sid) in measures,'missing measure')
            r=measures.pop((file,sid))
            require((r['selection'],r['measure'],r['flow_unit'])==(o['role'],method,s['design']['flow']),'measure CSV label')
            for k,val in [('area_m2',v['area_m2']),('impervious_before_pct',v['before']),
                          ('impervious_after_pct',v['after']),('system_peak_repeated',s['design']['peak']),
                          ('system_surface_rpt_m3_repeated',s['design']['volume_m3'])]:
                close(r[k],val,'CSV '+k,1e-8)
            for k,l in [('units','units'),('unit_area_m2','unit_area_m2'),('from_impervious_pct','from_imperv_pct')]:
                f=r['new_RG_'+k]
                if method=='rg':close(f,v[l],'CSV new RG '+k)
                else:require(f=='','RG data on deseal row')
            layer=f'FL_{i:02}_{method.upper()}'
            for j,p in enumerate(items[sid]['parts'],1):
                match(layer,p['xy'])
                for h,(x,y) in enumerate(p['xy'],1):
                    key=(i,sid,j,h);require(key in pts,'missing CSV vertex')
                    t=pts.pop(key)
                    require((t['type'],t['layer'])==(method,layer),'CSV method or layer mismatch')
                    close(t['part_area_m2_repeated'],p['area_m2'],'CSV polygon')
                    close(t['x_m'],x,'CSV X',EPS,0);close(t['y_m'],y,'CSV Y',EPS,0)
    require(not measures and not pts and not any(dxf.values()),'extra CSV data or DXF geometries')
    return dict(measures=len(rows),vertices=len(points),layers=sorted(dxf))
