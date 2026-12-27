"""Read-only proof for a linked paint proposal and an aligned SWMM A/B pair.

The proof concerns the recorded inputs, geometry and saved report samples. It
does not run a simulation, infer actual paving or certify a PSD not supplied.
"""
import datetime as dt
import hashlib
import json
import math
import re
from collections import defaultdict

import pair_export
from handoff import _file, _unique
from paint_mesh import cross, mesh, signed
from ps_feedback import MAP_FACTORS, PAGES, _ring, _simple

__all__ = ['validate']

_ERRORS = {
    'bad': ('材料格式不完整，请重新导出两版设计和改造记录。',
            'Incomplete records. Export both designs and the paint review again.'),
    'link': ('设计清单或交接文件已变，请重新选择原始设计包。',
             'The design inventory or its files changed. Select the original packages again.'),
    'source': ('改造记录必须来自方案 A 的同一份工程和三维设计包，请检查 A、B 顺序。',
               'The paint review must belong to the exact project and Design package A. Check A/B order.'),
    'pair': ('两版场地、模拟输入或计算记录不匹配。请先核对双方案，仅调整不透水率。',
             'The site, simulation inputs or results differ. Check the design pair and change only impervious percentages.'),
    'meta': ('比较数据与这两份设计包不符，请按原顺序重新比较。',
             'The comparison does not match these packages. Compare them again in the original order.'),
    'time': ('缺少可对齐的完整系统与分区径流，请重新模拟并导出含报告时刻的交接包。',
             'Matching complete system and catchment runoff records are required. Rerun and export both time series.'),
    'map': ('两版报告需含相同的分区平面，地图单位和边界须与改造记录一致。',
            'Both runoff files need matching catchment plans, map units and boundaries consistent with the paint review.'),
    'terrain': ('改造底图的三维顶点、面或边界与原始场地不符。',
                'The terrain vertices, faces or boundaries in the review do not match the original site.'),
    'zone': ('笔触与分区编号或三维对象不一一对应。',
             'Painted catchment IDs or their model objects are missing, duplicated or mismatched.'),
    'surface': ('笔触未贴合所属原始三角面，或改造面相互重叠。请核对分区、位置和高程。',
                'A painted face is off its terrain triangle or overlaps another face. Check its zone, position and elevation.'),
    'size': ('几何过于复杂，无法可靠核对。请简化笔触或场地。',
             'Geometry is too complex to check reliably. Simplify the paint or site.'),
    'rate': ('改造前后不透水率与两版模拟不符，或未涂画分区也有变化。请用同一次改造重新计算方案 B。',
             'The before/after percentages disagree with the simulations, or an unpainted zone changed. Rerun B with this proposal.'),
    'area': ('模型面积、设施占地、笔触覆盖或折算结果不一致，请核对改造强度和计算模式。',
             'Model area, LID footprint, paint coverage or reduction disagrees. Check the treatment strength and assumption.'),
    'total': ('改造合计与逐区核对结果不符。','Paint totals do not match the checked catchments.'),
}


class _Mismatch(ValueError):
    pass


def _need(ok, key):
    if not ok:
        raise _Mismatch(' / '.join(_ERRORS[key]))


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _near(x, y, tol=1e-6):
    return _num(x) and _num(y) and math.isclose(x, y, rel_tol=1e-11, abs_tol=tol)


def _json(raw):
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique)


def _same(a, b):
    # JSON types matter: True is not a measured 1.0, nor False a zero.
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_same(v, b[k]) for k, v in a.items())
    if type(a) is list:
        return len(a) == len(b) and all(_same(x, y) for x,y in zip(a,b))
    return a == b


def _inventory(package):
    # Package.recheck() in compose verifies current disk files. Check its
    # mutable in-memory dictionaries and buffers against the very same seal.
    with _file(package.root, 'Link.json').open('rb') as f:
        data = f.read(8*1024**2 + 1)
    _need(len(data) <= 8*1024**2 and hashlib.sha256(data).hexdigest() == package.digest
          and _same(_json(data), package.manifest), 'link')
    records = package.manifest['files']
    _need(all(isinstance(raw,bytes) and k in records and hashlib.sha256(raw).hexdigest()==records[k].lower()
              for k,raw in package.files.items()), 'link')
    _need('Runoff.json' in package.files and package.manifest.get('runoff',{}).get('ok') is True, 'time')


def _pair(first, second, meta, paint):
    a,b=first.manifest,second.manifest
    _need(paint['schema']=='Flowline.paint/1' and paint['units']=='m' and
          paint['source']==a['inp'] and paint['input_sha256']==a['input_sha256'] and
          paint['link_sha256']==first.digest and a['input_sha256']!=b['input_sha256'] and
          re.fullmatch(r'[0-9a-f]{64}',paint['digest']), 'source')
    originals={key:a['files'][key] for key in ('Analysis.skp','Landscape.blend') if key in a['files']}
    _need(_same(paint['files'],originals), 'source')
    _need(meta.get('inputs')==[a['inp'],b['inp']] and meta.get('flow')==a['flow']==b['flow'], 'meta')
    _need(meta.get('series') and meta['series'].get('plan'), 'time')
    _inventory(first)
    _inventory(second)
    # Reuse the exact same guardrails for catchments, non-LID area, unchanged
    # weather/settings/other inputs, 3D mesh and label alignment. In particular
    # compose -> pair_traces.join reads independent SWMM system runoff and
    # checks model fingerprints, version, report clock, units and local peaks.
    try:
        canonical, pictures=pair_export.compose(first,second,width=meta['width'])
        del pictures
    except (ValueError,ArithmeticError,TypeError,KeyError,OSError):
        _need(False,'pair')
    _need(canonical.get('series') and canonical['series']['plan'] is not None,'time')
    _need(_same(canonical['series'],meta['series']),'time')
    _need(all(k in meta and _same(v,meta[k]) for k,v in canonical.items() if k!='series'),'meta')
    bookmark=meta.get('bookmark')
    if bookmark is not None:
        _need(bookmark['id'] in canonical['series']['zones'] and type(bookmark['report']) is int
              and 1<=bookmark['report']<=canonical['series']['n'] and type(bookmark['mode']) is int
              and 0<=bookmark['mode']<=2, 'time')
    return canonical


def _maps(first, series, paint):
    raw=_json(first.files['ModelSite.json'])
    objs={z['name']:z for z in raw['zones']}
    plan,terrain=paint['plan'],paint['terrain']
    _need(objs.keys()==plan.keys()==terrain.keys()==series['plan'].keys()==series['zones'].keys(),'map')
    unit=first.manifest['input_audit']['map_unit']
    factor=math.sqrt(MAP_FACTORS[unit])
    # Runoff.plan is origin-relative in INP units; Paint.plan uses absolute
    # metre coordinates. Only one common translation is allowed for the site.
    origin=[min(p[i] for pts in plan.values() for p in pts) for i in (0,1)]
    triangles={}
    budget=4_000_000
    for key,obj in objs.items():
        absolute=plan[key]
        relative=_ring(series['plan'][key])
        _need(len(absolute)==len(relative) and all(len(p)==2 and all(
              _num(p[i]) and abs((p[i]-origin[i])-q[i]*factor)<1e-5 for i in (0,1))
              for p,q in zip(absolute,relative)), 'map')
        expected={k:obj[k] for k in ('vertices','faces')}
        _need(_same(expected,terrain[key]),'terrain')
        try:
            budget=_simple([tuple(p) for p in absolute],key,budget)
            # Preserve paint_mesh's orientation and topology tests with a
            # synthetic Y-down image in the same metre scale.
            tris=mesh(key,absolute,[(x,-y) for x,y in absolute],obj)
        except (ValueError,ArithmeticError):
            _need(False,'terrain')
        triangles[key]=[v for _,v,_ in tris]
    return triangles,unit


def _bounds(poly):
    x,y=zip(*(v[:2] for v in poly))
    return min(x),max(x),min(y),max(y)


def _edges(poly,eps):
    for a,b in zip(poly,poly[1:]+poly[:1]):
        dist=math.hypot(a[0]-b[0],a[1]-b[1])
        if dist:
            yield a,b,eps*dist


def _on_face(points,face,eps):
    if any(cross(a,b,q)<-tol for a,b,tol in _edges(face,eps) for q in points):
        return False
    a,b,c=face
    den=cross(a,b,c)
    for q in points:
        z=a[2]+((b[2]-a[2])*cross(c,a,q)+(c[2]-a[2])*cross(a,b,q))/den
        if abs(z-q[2])>max(eps*8,1e-5):
            return False
    return True


def _separate(p,q,eps):
    # A separating edge in either CCW convex polygon allows touching seams.
    return any(all(cross(a,b,r)<=tol for r in other)
               for poly,other in ((p,q),(q,p)) for a,b,tol in _edges(poly,eps))


def _unique_paint(footprints):
    active=[]
    budget=12_000_000
    for bottom,top,left,right,i,poly,eps in sorted(footprints):
        budget-=len(active)
        _need(budget>=0,'size')
        active=[item for item in active if item[0]>bottom]
        for _,lo,hi,q,tol in active:
            if lo<right and hi>left:
                _need(_separate(poly,q,max(tol,eps)),'surface')
        active.append((top,left,right,poly,eps))


def _inspect(zone,faces,footprints,budget):
    # Index by a point inside each convex piece. Checking every vertex against
    # one supporting triangle excludes polygons that bridge folds or holes.
    pieces=zone['pieces']
    _need(0<len(pieces)<=40_000-len(footprints),'size')
    all_pts=[p for f in faces for p in f]
    x0,x1,y0,y1=_bounds(all_pts)
    eps=max(1e-7,16*math.ulp(max(abs(v) for p in all_pts for v in p)))
    n=min(128,math.isqrt(len(faces)))
    def cell(v,a,b):
        return min(n-1,max(0,int((v-a)*n/(b-a))))
    grid=defaultdict(list)
    for face in faces:
        l,r,b,t=_bounds(face)
        for x in range(cell(l-eps,x0,x1),cell(r+eps,x0,x1)+1):
            for y in range(cell(b-eps,y0,y1),cell(t+eps,y0,y1)+1):
                budget-=1
                _need(budget>=0,'size')
                grid[x,y].append(face)
    areas=[]
    for piece in pieces:
        alpha=piece['alpha']
        pts=piece['xyz']
        _need(type(alpha)is int and 1<=alpha<=255 and 3<=len(pts)<=7 and
              all(len(p)==3 and all(_num(v) and abs(v)<1e10 for v in p) for p in pts),'surface')
        area=signed(pts)
        _need(area>1e-10 and all(cross(a,b,q)>=-tol for a,b,tol in _edges(pts,eps) for q in pts),'surface')
        x,y=(math.fsum(p[j] for p in pts)/len(pts) for j in (0,1))
        candidates=grid.get((cell(x,x0,x1),cell(y,y0,y1)),())
        budget-=len(candidates)
        _need(budget>=0,'size')
        _need(any(_on_face(pts,tri,eps) for tri in candidates),'surface')
        l,r,b,t=_bounds(pts)
        footprints.append((b,t,l,r,len(footprints),pts,eps))
        areas.append((area,area*alpha/255))
    _need(_near(zone['area_m2'],math.fsum(x for x,y in areas)) and
          _near(zone['weighted_m2'],math.fsum(y for x,y in areas)),'area')
    return budget


def _parameters(zone,r,paint):
    before,after=zone['before'],zone['after']
    _need(_num(before) and _num(after) and 0<=after<=before<=100 and
          before==r['a'] and after==r['b'],'rate')
    total,net=r['model_m2'],r['nonlid_m2']
    _need(_near(zone['zone_m2'],total) and _near(zone['nonlid_m2'],net) and
          _near(zone['lid_m2'],total-net) and _near(zone['removed_m2'],r['removed']),'area')
    pct=zone['coverage_pct']
    _need(_num(pct) and 0<pct<=100,'area')
    coverage=pct/100
    # PSD subrow integration estimates coverage. The XY mesh is clipped
    # independently. Use exactly paint_mesh.build's existing tolerance here.
    reference=abs(signed(paint['plan'][r['id']]))*coverage
    _need(_near(zone['model_paint_m2'],total*coverage) and
          math.isclose(zone['weighted_m2'],reference,rel_tol=.002,abs_tol=.015),'area')
    available=net*before/100
    request=(zone['model_paint_m2'] if paint['assumption']=='targeted' else available*coverage)*paint['strength']
    reduced=min(request,available)
    raw=max(0.,before-100*reduced/net) if net else before
    expected=min(before,round(raw,6)) if reduced>0 else before
    # coverage_pct was stored as 100*coverage. Multiplication then division
    # can move an exact half-micro-percentage tie by one floating-point ULP.
    rounding_tie=(reduced>0 and after==round(after,6) and abs(abs(raw-after)-.5e-6)<1e-12)
    _need(after==expected or rounding_tie,'area')
    keys=('id','before','after','area_m2','weighted_m2','model_paint_m2','coverage_pct',
          'zone_m2','lid_m2','nonlid_m2','removed_m2')
    return dict({k:zone[k] for k in keys},pieces=len(zone['pieces']),changed=after<before)


def _summary(meta,paint,rows,changed,num_pieces):
    saved=paint['totals']
    totals=dict(projected_m2=math.fsum(z['area_m2'] for z in rows),
                weighted_m2=math.fsum(z['weighted_m2'] for z in rows),
                model_paint_m2=math.fsum(z['model_paint_m2'] for z in rows),
                removed_m2=math.fsum(z['removed_m2'] for z in rows),
                nonlid_m2=math.fsum(z['nonlid_m2'] for z in meta['rows']),
                touched=len(rows),changed=len(changed),pieces=num_pieces)
    for k in ('touched','changed','pieces'):
        _need(type(saved[k]) is int and saved[k]==totals[k],'total')
    for k in ('projected_m2','weighted_m2','removed_m2','model_paint_m2'):
        _need(_near(totals[k],saved['area_m2' if k=='model_paint_m2' else k]),'total')
    _need(totals['removed_m2']>0 and _near(totals['removed_m2'],meta['removed']),'total')
    ink,inside,outside=(saved[k] for k in ('mask_px','inside_px','outside_px'))
    _need(all(_num(v) and v>=0 for v in (ink,inside,outside)) and ink>0 and
          0<inside<=ink+1e-5 and _near(outside,max(0.,ink-inside)) and
          _near(saved['outside_fraction'],outside/ink,1e-10) and 0<=saved['outside_fraction']<=1 and
          _num(saved['partial_fraction']) and 0<=saved['partial_fraction']<=1,'total')
    return dict(totals,outside_fraction=saved['outside_fraction'])


def _validate(first,second,meta,paint):
    _need(paint['page'] in PAGES and type(paint['dpi']) is int and paint['dpi'] in (150,300) and
          paint['assumption'] in ('uniform','targeted') and
          _num(paint['strength']) and 0<paint['strength']<=1,'area')
    canonical=_pair(first,second,meta,paint)
    series=canonical['series']
    triangles,unit=_maps(first,series,paint)
    byid={z['id']:z for z in canonical['rows']}
    rows=[]
    seen=set()
    footprints=[]
    budget=12_000_000
    for z in paint['zones']:
        key=z['id']
        _need(key in byid and key not in seen and byid[key]['model']==z['model'],'zone')
        seen.add(key)
        rows.append(_parameters(z,byid[key],paint))
        budget=_inspect(z,triangles[key],footprints,budget)
    changed=[r['id'] for r in rows if r['changed']]
    _need(changed and set(changed)=={k for k,r in byid.items() if r['a']!=r['b']},'rate')
    _unique_paint(footprints)
    totals=_summary(canonical,paint,rows,changed,len(footprints))
    start=dt.datetime.fromisoformat(series['start'])
    def clock(i):
        return (start+dt.timedelta(seconds=i*series['step'])).isoformat()
    def peak(values):
        value=max(values)
        index=values.index(value)
        return dict(peak=value,report=index+1,ties=values.count(value),time=clock(index))
    return dict(schema='Flowline.story-proof/1',ok=True,
                zones=[r['id'] for r in rows],changed=changed,rows=rows,
                count=len(byid),flow=canonical['flow'],map_unit=unit,units='m',
                inputs=list(canonical['inputs']),input_sha256=[p.manifest['input_sha256'] for p in (first,second)],
                link_sha256=[first.digest,second.digest],psd_sha256=paint['digest'],
                start=series['start'],last=clock(series['n']-1),step=series['step'],n=series['n'],
                system=[peak(v) for v in series['system']],assumption=paint['assumption'],
                strength=paint['strength'],totals=totals)


def validate(first,second,meta,paint):
    """Validate pair_export.Package A/B, compose metadata, and open_paint data.

    All reports are 1-based model-clock samples. System maxima come directly
    from the two system series. No file paths or raw input text are returned.
    """
    try:
        proof=_validate(first,second,meta,paint)
        json.dumps(proof,ensure_ascii=False,allow_nan=False)
        return proof
    except _Mismatch:
        raise
    except (KeyError,TypeError,IndexError,ValueError,OSError,AttributeError,ArithmeticError,RecursionError):
        raise ValueError(' / '.join(_ERRORS['bad'])) from None
