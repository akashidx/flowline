"""Design exchange. An immutable run must be linked to its matching project."""
from pathlib import Path
import json,math,csv,re,hashlib,tempfile
from collections import Counter
import terrain,skp
from atlas import rgb
from exporter import safe
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def geometry(src,scale,dll,blender,wd):
    dest=wd/'surfaces.json'
    if src.suffix.lower()=='.skp':
        skp.convert(src,dest,'read',dll);v=json.loads(dest.read_text('utf8'))
    elif src.suffix.lower()=='.blend':
        v=terrain._read_blend(src,blender)
    elif src.suffix.lower()=='.json':
        v=json.loads(src.read_text('utf-8-sig'))
    else:raise ValueError('请选择 SKP、BLEND 或场地 JSON / Choose a SKP, BLEND or site JSON')
    if v.get('format')!='SWMM-Site/1' or v.get('units')!='m':raise ValueError('需要米制场地文件 / Metric site file required')
    if not math.isfinite(scale) or scale<=0:raise ValueError('倍率无效 / Invalid scale')
    for z in v['zones']:
        z['vertices']=[[float(u)*scale for u in pt] for pt in z['vertices']]
        z.pop('matrix',None)
    return v
# Geometry proof for design exports. Use the same projected coordinates and
# one-millimetre point comparison as parameter sync. Here one source mesh can
# represent a union of catchments, including disconnected parts and holes.
from sync_site import _aligned, _cross, _MAP, _number, _ring, _surface_area, _XY


def _shape_error(detail='边界拓扑有歧义 / Ambiguous boundary topology'):
    raise ValueError(detail)


def _edge(edges, a, b):
    if a == b or (a,b) in edges:
        _shape_error('重复边或重叠投影 / Repeated edge or overlapping projections')
    if (b,a) in edges:
        edges.remove((b,a))
    else:
        edges.add((a,b))


def _split_seams(edges):
    # A neighbour can use two shorter sides in place of one shared side.
    # Split only residual edges at existing collinear vertices, never snap to
    # nearby coordinates or close gaps. Search the narrower interval by count.
    from bisect import bisect_left, bisect_right
    points = {p for edge in edges for p in edge}
    order = [sorted(points, key=lambda p:p[axis]) for axis in (0,1)]
    coords = [[p[i] for p in order[i]] for i in (0,1)]
    result = set()
    eps = 1e-7
    for a,b in edges:
        ranges = []
        for axis in (0,1):
            lo = bisect_left(coords[axis], min(a[axis],b[axis])-eps)
            hi = bisect_right(coords[axis], max(a[axis],b[axis])+eps)
            ranges.append((hi-lo,axis,lo,hi))
        _,axis,lo,hi = min(ranges)
        length = math.dist(a,b)
        inner = []
        for p in order[axis][lo:hi]:
            if p == a or p == b or abs(_cross(a,b,p)) > eps*length:
                continue
            t = (b[0]-a[0])*(p[0]-a[0]) + (b[1]-a[1])*(p[1]-a[1])
            if 0 < t < length**2:
                inner.append((t,p))
        previous = a
        for _,p in sorted(inner):
            _edge(result,previous,p)
            previous = p
        _edge(result,previous,b)
    return result


def _check_intersections(edges):
    # Reject boundary crossings or overlapping runs, including non-adjacent
    # touches. Opposite edges on legitimate internal seams already cancelled.
    spans = sorted((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),a,b)
                   for a,b in edges)
    active = []
    for left,right,bottom,top,a,b in spans:
        active = [s for s in active if s[0] >= left]
        for _,low,high,c,d in active:
            if top < low or bottom > high:
                continue
            if a == d or b == c:
                p,q,r = (c,a,b) if a==d else (a,b,d)
                if (_cross(p,q,r) == 0 and
                        (p[0]-q[0])*(r[0]-q[0]) + (p[1]-q[1])*(r[1]-q[1]) > 0):
                    _shape_error()
                continue
            if _cross(a,b,c)*_cross(a,b,d) <= 0 and _cross(c,d,a)*_cross(c,d,b) <= 0:
                _shape_error('平面边界自交或相交 / Plan boundaries cross or touch')
        active.append((right,bottom,top,a,b))


def _twice(ring):
    return math.fsum(_cross(ring[0],ring[i-1],ring[i]) for i in range(2,len(ring)))


def _inside(p, ring):
    x,y = p
    odd = False
    for i,b in enumerate(ring):
        a = ring[i-1]
        if (a[1] > y) != (b[1] > y) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1]) + a[0]:
            odd = not odd
    return odd


def _boundaries(parts):
    edges = set()
    for ring in parts:
        sign = _twice(ring)
        if not sign or not math.isfinite(sign):
            _shape_error()
        for i,b in enumerate(ring):
            a = ring[i-1]
            _edge(edges,a,b) if sign > 0 else _edge(edges,b,a)
    if len({a for a,b in edges}) != len(edges):
        edges = _split_seams(edges)
    nxt = dict(edges)
    if not edges or len(nxt) != len(edges) or set(nxt) != set(nxt.values()):
        _shape_error()
    _check_intersections(edges)
    rings = []
    while nxt:
        start = next(iter(nxt))
        ring, pt = [], start
        while True:
            ring.append(pt)
            pt = nxt.pop(pt)
            if pt == start:
                break
        _surface_area(ring)
        x,y = zip(*ring)
        rings.append((ring, _twice(ring)>0, (min(x),min(y),max(x),max(y))))
    # Counter-clockwise exteriors alternate with clockwise holes. Two nested
    # exteriors count an area twice and cannot certify a one-to-one overlay.
    if len(rings)>1:
        for ring,exterior,_ in rings:
            x,y = ring[0]
            depth = sum(_inside(ring[0],other) for other,_,box in rings
                        if ring is not other and box[0]<=x<=box[2] and box[1]<=y<=box[3])
            if exterior != (depth%2 == 0):
                _shape_error('投影重叠或孔洞方向异常 / Overlapping footprints or invalid hole orientation')
    return rings


def _same_boundaries(model, site):
    if len(model) != len(site):
        return False
    remaining = set(range(len(site)))
    for ring,exterior,box in model:
        matches = [i for i in remaining if site[i][1] == exterior
                   and all(abs(a-b)<=_XY for a,b in zip(box,site[i][2]))
                   and _aligned(ring,site[i][0])]
        if len(matches)!=1:
            return False
        remaining.remove(matches[0])
    return True


def _check_projection(zone, outlines):
    # Use the terrain importer's upper-face rule for closed shells and its
    # full-resolution triangles. A display convex hull is never proof.
    vertices = zone['vertices']
    faces = zone['faces']
    if not vertices or not faces or any(len(p)!=3 for p in vertices):
        _shape_error('缺少三维网格 / Missing 3D mesh')
    if any(len(f)!=3 or any(type(i) is not int or not 0<=i<len(vertices) for i in f) for f in faces):
        _shape_error('无效三角面 / Invalid triangle')
    points = [tuple(_number(v) for v in p) for p in vertices]
    triangles = [tuple(points[i] for i in face) for face in faces]
    surface = terrain._geometry(zone['name'], triangles, lambda *_:None)
    if not surface or not math.isclose(surface['area'],_number(zone['area']),abs_tol=1e-6,rel_tol=1e-7):
        _shape_error('网格与记录面积不一致 / Mesh and recorded area differ')
    plan = _boundaries(outlines)
    actual = _boundaries(tuple(p[:2] for p in tri) for tri in surface['triangles'])
    if not _same_boundaries(plan,actual):
        _shape_error('平面边界位置或形状不一致 / Plan boundary position or shape differs')


def validate(book,site):
    if not book.out:
        raise ValueError('请先运行当前模型 / Run the current model first')
    if book.mapunit not in _MAP:
        raise ValueError('请先确认 MAP 的坐标单位 / Confirm MAP units')
    if not isinstance(site,dict) or not site.get('zones'):
        raise ValueError('未找到可核对的场地 / No site surfaces to verify')
    factor = _MAP[book.mapunit]
    bad, warnings, seen, area = [], [], set(), 0.
    for z in site['zones']:
        title = str(z.get('name') or '?')[:70] if isinstance(z,dict) else '?'
        try:
            keys = z.get('keys') if isinstance(z,dict) else None
            if (not keys or not isinstance(keys,(list,tuple)) or len(set(keys))!=len(keys)
                    or seen.intersection(keys) or any(k not in book.sub for k in keys)
                    or z.get('peak') is None or not math.isfinite(float(z['peak']))):
                _shape_error('没有唯一结果匹配 / Unmatched or duplicate')
            expected = 0.
            outlines = []
            for k in keys:
                if not book.poly.get(k):
                    _shape_error(f'{k} INP 缺边界 / No INP geometry')
                if not book.area.get(k) or _number(book.area[k])<=0:
                    _shape_error(f'{k} 缺少有效分区面积 / Missing catchment area')
                declared = _number(book.area[k])*(10000 if book.si else 4046.8564224)
                outline = _ring(book.poly[k],factor)
                # Retain the historical allowance for rounded, declared areas.
                # It does not relax the independent boundary comparison.
                if abs(_surface_area(outline)-declared)>max(.01,declared*.02):
                    _shape_error(f'{k} 地图与分区面积不一致 / Map and catchment areas differ')
                outlines.append(outline)
                expected += declared
            measured = _number(z['area'])
            if measured<=0 or abs(measured-expected)>max(.01,expected*.02):
                _shape_error(f'{measured:.2f} m² ≠ {expected:.2f} m²')
            _check_projection(z,outlines)
            seen.update(keys)
            area += measured
        except ValueError as err:
            bad.append(title+' / '+str(err)[:180])
        except (TypeError,KeyError,IndexError,ArithmeticError):
            bad.append(title+' / 缺少有效网格或工程数据 · Invalid mesh or model data')
    if bad:
        raise ValueError('模型与工程不对应 / Site check failed\n'+'\n'.join(bad[:5]))
    if len(seen)<len(book.sub):
        warnings.append(f'{len(seen)} / {len(book.sub)} 个汇水区匹配，仅渲染场地范围。Partial project coverage.')
    return dict(count=len(site['zones']),catchments=len(seen),area_m2=area,ids=sorted(seen),warnings=warnings)


def prepare(book,src,scale,dll,blender,temp):
    import design3
    src=Path(src)
    checksum=digest(src)
    v=geometry(src,scale,dll,blender,temp)
    if digest(src)!=checksum:raise ValueError('读取期间文件被修改 / File changed while reading')
    scene=design3.prepare(v,book.source,book.out,1.,book.name)
    ok=validate(book,scene)
    ok.update(file=src.name,sha256=checksum,scale=scale,inp=book.key,units='m',flow=book.flow)
    return ok,v,scene
def parameters(book,surface,scene,folder):
    """Record input and simulated parameters separately. Never flatten a split zone into one percentage."""
    raw={z['name']:z for z in surface['zones']}
    items=[];models=[];groups=0
    for z in scene['zones']:
        source=raw[z['name']]
        single=len(z['keys'])==1
        if not single:groups+=1
        active=source.get('imperv')
        if active is not None:
            if isinstance(active,bool) or not 0<=float(active)<=100:
                raise ValueError('场地不透水率无效 / Invalid surface percentage')
            active=round(float(active),10)
        if single:
            key=z['keys'][0]
            adopted=float(book.imp[key])
            if not 0<=adopted<=100:raise ValueError('模型不透水率无效 / Invalid model percentage')
            models.append(dict(name=key,vertices=z['vertices'],faces=z['faces'],imperv=adopted))
        for key in z['keys']:
            value=float(book.imp[key])
            if not single:mode='group'
            elif active is None:mode='model'
            elif math.isclose(active,value,abs_tol=1e-6):mode='same'
            else:mode='different'
            items.append(dict(name=z['name'],id=key,raw=active if single else None,
                              model=value,delta=round(value-active,6) if single and active is not None else None,
                              mode=mode,source_count=len(z['keys'])))
    if not items:raise ValueError('无场地对应项 / No linked parameters')
    natural=lambda s:tuple((0,int(x)) if x.isdigit() and len(x)<16 else (1,x.casefold()) for x in re.split(r'([0-9]+)',s))
    items.sort(key=lambda r:natural(r['id']))
    with (folder/'Parameters.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['model_key','source_name','catchment','source_impervious_pct','simulated_impervious_pct',
                        'difference_percentage_points','match','zones_per_object'])
        for r in items:writer.writerow([book.key,safe(r['name']),safe(r['id']),r['raw'],r['model'],r['delta'],r['mode'],r['source_count']])
    if not groups:
        data=dict(format='SWMM-Site/1',units='m',source='model',flowline=dict(project=book.key,coordinates='model XY; Z from source',values='simulated impervious %'),zones=models)
        (folder/'ModelSite.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')),'utf8')
    return dict(total=len(items),groups=groups,changed=sum(r['mode']=='different' for r in items),
                inherited=sum(r['mode']=='model' for r in items),
                preview=sorted(items,key=lambda r:r['mode']!='different')[:200],site_copy=not groups)



def write(book,source,dest,config,dll,blender,status):
    import design3
    dest=Path(dest);status('01 / 04     读取与匹配  ·  Matching')
    with tempfile.TemporaryDirectory(prefix='site-check-') as td:
        ok,v,scene=prepare(book,source[0],source[1],dll,blender,Path(td))
    folder=dest/'Design'
    folder.mkdir()
    ok['parameters']=parameters(book,v,scene,folder)
    path=folder/'Surfaces.json'
    path.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False),'utf8')
    peaks=[z['peak'] for z in scene['zones']];high=max(peaks) or 1.
    with (folder/('SWMM-peaks-'+book.flow+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        rows=csv.writer(f);rows.writerow(['id','name','value'])
        for z in scene['zones']:rows.writerow([safe(z['id']),safe(z['name']),z['peak']])
    with (folder/'Locations.csv').open('w',encoding='utf-8-sig',newline='') as f:
        rows=csv.writer(f);rows.writerow(['name','catchments','area_m2','z_min_m','z_max_m','peak_'+book.flow])
        for z in scene['zones']:
            zz=[pt[2] for pt in z['vertices']];rows.writerow([safe(z['name']),safe(z['id']),z['area'],min(zz),max(zz),z['peak']])
    palette=['#d8e4d2','#bbd6bb','#96bfa4','#729f8c','#457e71','#245951']
    if dll and config.get('solid',True):
        try:
            status('02 / 04     SketchUp')
            with tempfile.TemporaryDirectory(prefix='skp-view-') as td:
                q=Path(td)/'shapes.json'
                zones=[]
                for z in scene['zones']:
                    colour=palette[max(0,min(5,int(6*z['peak']/high)))]
                    zones.append(dict(name=z['name'],vertices=z['vertices'],faces=z['faces'],rgb=rgb(colour),
                                      imperv=book.imp[z['keys'][0]] if len(z['keys'])==1 else None,
                                      peak=z['peak'],unit=book.flow,swmm_id=z['id'],model_id=book.key))
                q.write_text(json.dumps(dict(zones=zones)),'utf8')
                skp.convert(q,folder/'Analysis.skp','create',dll)
        except Exception as ex:ok['warnings'].append('SKP · '+str(ex)[:260])
        if Path(source[0]).suffix.lower()=='.skp' and source[1]==1.:
            try:
                status('SketchUp · 原模型分析副本 / Analysis copy')
                with tempfile.TemporaryDirectory(prefix='skp-return-') as td:
                    rep=Path(td)/'request.json'
                    vals=[dict(id=z['id'],name=z['name'],value=z['peak']) for z in scene['zones']]
                    payload=dict(model=str(Path(source[0]).resolve()),site=v,sourceSha256=ok['sha256'],rows=vals,units=book.flow)
                    rep.write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),'utf8')
                    skp.convert(rep,folder/'Overlay.skp','return',dll)
                    check=Path(td)/'check.json'
                    skp.convert(folder/'Overlay.skp',check,'read',dll)
                    if len(json.loads(check.read_text('utf8'))['zones'])!=len(v['zones']):
                        raise ValueError('分析图层未能分离 / Unexpected source groups')
            except Exception as ex:ok['warnings'].append('Overlay · '+str(ex)[:350])
    if config.get('placement_skp_only'):
        # A SketchUp placement can issue its native model and the editable plan
        # without requiring Blender. No synthetic Blender preview is substituted.
        style=config.get('style','landscape')
        result={'notes':['SketchUp placement. Use Plans/Choices.psd for the layered plan.']}
        if not (folder/'Analysis.skp').is_file():
            raise ValueError('未能生成 SketchUp 底模。 / SketchUp base model unavailable.')
    else:
        status('03 / 04     Blender   +   Photoshop')
        style=config.get('style','landscape')
        artwork=folder/'Artwork' if config.get('poster') else None
        result=design3.convert(path,folder/'Landscape.blend',blender,dll,book.source,book.out,preview=folder/'Landscape.png',psd=folder/'Landscape.psd',title=book.name,scale=1,style=style,lang='en' if book.en else 'zh',editable=True,width=int(config.get('pixels',2400)),progress=status,artwork=artwork)
        if artwork:
            try:
                if result.get('artwork_error'):raise ValueError(result['artwork_error'])
                status('A1 · 景观展板 / Exhibition sheet')
                import exhibit
                dpi=int(config.get('posterDpi',100))
                if dpi not in (100,150,200,300):raise ValueError('A1 dpi')
                exhibit_sheet=exhibit.make(book,scene,artwork,style)
                stats=exhibit_sheet.save(folder,'Flowline-A1',dpi=dpi)
                ok['poster']={k:v for k,v in stats.items() if k!='files'}
            except Exception as ex:
                ok['warnings'].append('A1 · '+str(ex)[:360])
    status('04 / 04     清单  ·  Inventory')
    ok.update(style=style,notes=result.get('notes',[]),method='Synchronous source sum, then maximum over saved intervals. Vegetation and LID positions are illustrative. Verify geometric correspondence and project units.')
    from handoff import project_key
    from link_audit import stamp
    ok['input_sha256']=project_key(book.source,full=True)
    ok['input_audit']=stamp(book.source)
    from pair_data import context
    ok['pair_context']=context(book.source)
    from pair_traces import write as save_traces
    ok['runoff']=save_traces(book,folder)
    if not ok['runoff']['ok']:
        ok['warnings'].append('Runoff.json · '+ok['runoff']['en' if book.en else 'zh'])
    ok['files']={p.relative_to(folder).as_posix():digest(p) for p in folder.rglob('*') if p.is_file()}
    (folder/'Link.json').write_text(json.dumps(ok,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
    return ok
