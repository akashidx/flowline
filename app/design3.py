"""SketchUp -> Flowline -> Blender. No bpy imports in the desktop process.

The companion design3_blender.py is a DATA file in frozen desktop builds.
Blender is launched in background, with networking and automatic scripts disabled.
"""
from collections import defaultdict, OrderedDict
from pathlib import Path
import datetime as dt
import json, math, os, re, shutil, subprocess, tempfile
from urllib.parse import unquote


def _num(value, fallback=0.):
    try:
        x=float(value)
        if math.isfinite(x):
            return x
    except (TypeError, ValueError, OverflowError):
        pass
    return fallback


def _sections(text):
    rows=defaultdict(list)
    key=''
    names=defaultdict(list)
    for line in text.splitlines():
        body,_,comment=line.partition(';')
        body=body.strip()
        if not body:
            continue
        if body.startswith('['):
            key=body[1:].split(']',1)[0].upper()
            continue
        tokens=body.split()
        rows[key].append(tokens)
        if key=='SUBCATCHMENTS':
            label=re.search(r'\bSWMM_SOURCE=(\S+)',comment,re.I) or re.search(r'\bSWMM_ZONE=(\S+)',comment,re.I)
            if label:
                names[unquote(label[1])].append(tokens[0])
    return rows,names


def _real_network(rows, flow, out, notes):
    """Build centreline paths from INP XY, elevations, link offsets and sections."""
    munit=next((r[1].upper() for r in rows['MAP'] if len(r)>1 and r[0].upper()=='UNITS'),'')
    if rows['COORDINATES'] and munit not in ('METERS','FEET'):
        notes.append('Map units unknown. Network overlay omitted. / 地图单位未知，未叠加管网。')
        return [],[]
    xy=.3048 if munit=='FEET' else 1.
    z=.3048 if flow in ('CFS','GPM','MGD') else 1.
    coords={r[0].upper():[_num(p)*xy for p in r[1:3]] for r in rows['COORDINATES'] if len(r)>=3}
    offsets=next((r[1].upper() for r in rows['OPTIONS'] if len(r)>1 and r[0].upper()=='LINK_OFFSETS'),'DEPTH')
    sections={r[0].upper():r for r in rows['XSECTIONS'] if len(r)>=3}
    bends=defaultdict(list)
    for r in rows['VERTICES']:
        if len(r)>=3:
            bends[r[0].upper()].append([_num(p)*xy for p in r[1:3]])
    nodes={}
    links=[]
    def peak(kind,key,field):
        if not out or key not in out.meta['ids'][kind]:
            return None
        return max((v for v in out.series(kind,key,field) if v is not None),default=None)
    for typ in ('JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'):
        for r in rows[typ]:
            if len(r)<2 or r[0].upper() not in coords:
                continue
            key=r[0]
            nodes[key.upper()]=dict(id=key,kind=typ,xyz=[*coords[key.upper()],_num(r[1])*z],
                depth=_num(r[2])*z if typ in ('JUNCTIONS','STORAGE') and len(r)>2 else 0.,
                peak_depth=peak('node',key,0),peak_flood=peak('node',key,5))
    for typ in ('CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'):
        for r in rows[typ]:
            if len(r)<3:
                continue
            a,b=nodes.get(r[1].upper()),nodes.get(r[2].upper())
            if not a or not b:
                notes.append('Missing link coordinates / 管线缺坐标 · '+r[0])
                continue
            sec=sections.get(r[0].upper(),[])
            shape=sec[1].upper() if sec else ''
            diam=_num(sec[2])*z if sec and shape in ('CIRCULAR','FORCE_MAIN') else 0.
            def center(node,ix):
                if typ!='CONDUITS':
                    return node['xyz'][2]
                off=_num(r[ix],None) if len(r)>ix else None
                elev=node['xyz'][2] if off is None else (0 if offsets=='ELEVATION' else node['xyz'][2])+off*z
                return elev+diam/2
            z0,z1=center(a,5),center(b,6)
            path=[a['xyz'][:2],*bends[r[0].upper()],b['xyz'][:2]]
            dist=[0.]
            for p,q in zip(path,path[1:]):
                dist.append(dist[-1]+math.dist(p,q))
            xyz=[[*p,z0+(z1-z0)*(d/(dist[-1] or 1))] for p,d in zip(path,dist)]
            links.append(dict(id=r[0],kind=typ,start=a['id'],end=b['id'],xyz=xyz,diameter=diam,
                              section=shape,design_length=_num(r[3])*z if typ=='CONDUITS' and len(r)>3 else None,
                              peak_flow=peak('link',r[0],0)))
    return list(nodes.values()),links


def _xyz_area(pts,faces,name,notes):
    """Match Flowline's horizontal projection rule, including closed shells.

    Raw meshes are always preserved. Down-facing triangles only drop out of the
    reported footprint when the topology is closed and has both orientations.
    """
    def area(t):
        a,b,c=(pts[i] for i in t)
        return ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))*.5
    up=math.fsum(max(0., area(t)) for t in faces)
    down=math.fsum(max(0.,-area(t)) for t in faces)
    if up>1e-12 and down>1e-12:
        boundary=set()
        points=[tuple(q) for q in pts]
        for f in faces:
            for i,j in zip(f,f[1:]+f[:1]):
                a,b=points[i],points[j]
                key=(a,b) if a<b else (b,a)
                if key in boundary:boundary.remove(key)
                else:boundary.add(key)
        if not boundary:
            notes.append('Closed mesh. Only upward faces count towards the area. / 封闭体仅计朝上的面，请核对屋顶 · '+name)
            return up
        notes.append('Mixed normals. Check for overlap. / 法线混杂，请核对重叠面 · '+name)
    if up+down<1e-12:
        notes.append('No horizontal footprint. / 无水平投影 · '+name)
    return up+down


def zone_point(points,faces):
    """Place an illustration on an actual triangle, including split or hollow sites.

    Prefer the plan centroid on the highest surface. If it falls inside a void,
    use an interior point in a broad, nearby triangle. Work in local XY.
    """
    ox,oy=points[0][:2]
    sx=sy=total=0.
    for i,j,k in faces:
        (x,y,_),(u,v,_),(p,q,_)=points[i],points[j],points[k]
        w=abs((u-x)*(q-y)-(v-y)*(p-x))
        sx+=w*((x-ox)+(u-ox)+(p-ox))
        sy+=w*((y-oy)+(v-oy)+(q-oy))
        total+=w
    if total<=1e-12:return points[0]
    cx,cy=ox+sx/(3*total),oy+sy/(3*total)
    top=None
    fallback=None
    span=math.sqrt(total)
    for i,j,k in faces:
        (x,y,z),(u,v,h),(p,q,g)=points[i],points[j],points[k]
        det=(u-x)*(q-y)-(v-y)*(p-x)
        if abs(det)<=1.e-14:continue
        a=((cx-x)*(q-y)-(cy-y)*(p-x))/det
        b=((cy-y)*(u-x)-(cx-x)*(v-y))/det
        if min(a,b,1-a-b)>=-1.e-11:
            height=z+a*(h-z)+b*(g-z)
            if top is None or top<height:top=height
        if top is not None:continue
        l=math.hypot(p-u,q-v)
        m=math.hypot(p-x,q-y)
        n=math.hypot(u-x,v-y)
        d=l+m+n
        tx=x+((u-x)*m+(p-x)*n)/d
        ty=y+((v-y)*m+(q-y)*n)/d
        tz=z+((h-z)*m+(g-z)*n)/d
        score=(abs(det)/d)/(1+math.hypot(tx-cx,ty-cy)/span)
        # Tie-break independent of face order and elevation roundoff.
        candidate=(round(score,10),tx,ty,tz)
        if fallback is None or candidate>fallback:fallback=candidate
    if top is not None:return [cx,cy,top]
    return list(fallback[1:]) if fallback else points[0]


def prepare(data, inp_text='', out=None, scale=1., title=''):
    """Normalise SWMM-Site/1 JSON and enrich it with optional INP and binary results."""
    if data.get('format')!='SWMM-Site/1' or data.get('units')!='m' or not data.get('zones'):
        raise ValueError('需要含网格的 SWMM-Site/1 米制场地 / Expected a metric SWMM-Site/1 surface')
    scale=float(scale)
    if not math.isfinite(scale) or scale<=0:
        raise ValueError('Scale must be positive / 导入倍率应为正值')
    if isinstance(out,(str,Path)):
        from results import Out
        out=Out(out)
    rows,by_name=_sections(inp_text or '')
    sub={a[0]:a for a in rows['SUBCATCHMENTS'] if len(a)>=7}
    subids={k.upper():k for k in sub}
    notes=[]
    flow=next((a[1].upper() for a in rows['OPTIONS'] if len(a)>1 and a[0].upper()=='FLOW_UNITS'),'')
    if out and flow and out.meta['flow']!=flow:
        raise ValueError('INP 与 OUT 流量单位不符 / INP and OUT flow units do not match')
    flow=flow or (out.meta['flow'] if out else 'CFS')
    timing=[]
    available={}
    if out:
        meta=out.meta
        available={k.upper():k for k in meta['ids']['sub']}
        periods=meta['n']
        if periods<=0:
            raise ValueError('No report periods')
        # Preserve true per-zone peak values independently of the animation sample.
        take=sorted(set(round(i*(periods-1)/max(1,min(periods,240)-1)) for i in range(min(periods,240))))
        start=dt.datetime.fromisoformat(meta['start'])
        timing=[(start+dt.timedelta(seconds=meta['step']*i)).isoformat() for i in take]
        if periods>240:
            notes.append('Animation sampled to 240 frames. Peaks use all report times. / 动画抽样至 240 帧，峰值取全部报告时刻。')
    lid=defaultdict(list)
    kinds={r[0].upper():r[1].upper() for r in rows['LID_CONTROLS'] if len(r)==2}
    for r in rows['LID_USAGE']:
        if len(r)>=4:
            factor=.3048 if flow in ('CFS','GPM','MGD') else 1.
            lid[r[0].upper()].append(dict(name=r[1].upper(),kind=kinds.get(r[1].upper(),''),count=int(_num(r[2])),
                                  area=_num(r[3])*factor**2,width=(_num(r[4]) if len(r)>4 else 0.)*factor))
    # A revised SU3 token may only follow a stable project / instance pair
    # after the plan geometry matches and no explicit percentage is pending.
    rebound={}
    candidates=[z for z in data['zones'] if ' ~SU3.' in str(z['name']) and str(z['name']) not in by_name]
    if candidates and by_name and inp_text:
        import sync_site
        scaled=[dict(z,vertices=[[float(c)*scale for c in pt] for pt in z['vertices']]) for z in candidates]
        review=sync_site.preview(inp_text,dict(data,zones=scaled))
        for row in review['rows']:
            if row['status']=='unchanged' and row['match']=='SketchUp':
                rebound[row['name']]=[row['id']]
    zones=[]
    for raw in data['zones']:
        name=str(raw['name'])
        prefix=name.split(' | ',1)[0].upper()
        keys=list(by_name.get(name,rebound.get(name,[])))
        if not keys and prefix in subids and not (' ~SU3.' in name and by_name):
            keys=[subids[prefix]]
        if not keys and not subids and prefix in available:
            keys=[available[prefix]]
        points=[[float(x)*scale for x in p] for p in raw['vertices']]
        faces=raw['faces']
        if not points or not faces:
            notes.append('Empty mesh / 空网格 · '+name)
            continue
        if any(len(p)!=3 or not all(math.isfinite(v) for v in p) for p in points):
            raise ValueError('Invalid vertex / 场地顶点无效 · '+name)
        if any(len(f)!=3 or any(type(i) is not int or not 0<=i<len(points) for i in f) for f in faces):
            raise ValueError('Invalid face / 三角面无效 · '+name)
        peak=None
        samples=[]
        if keys and out and all(k.upper() in available for k in keys):
            sums=[0.] * periods
            for k in keys:
                for i,value in enumerate(out.series('sub',available[k.upper()],4)):
                    if value is None:
                        raise ValueError('Incomplete runoff data / 径流数据不完整 · '+k)
                    sums[i]+=value
            peak=max(sums)
            samples=[sums[i] for i in take]
        elif out:
            notes.append('No complete result match / 缺少完整匹配结果 · '+name)
        modelrows=[sub[k] for k in keys if k in sub]
        weight=sum(_num(row[3]) for row in modelrows)
        imp=sum(_num(row[3])*_num(row[4]) for row in modelrows)/weight if weight else _num(raw.get('imperv'),None)
        slope=sum(_num(row[3])*_num(row[6]) for row in modelrows)/weight if weight else None
        zone=dict(name=name,keys=keys,id='+'.join(keys) or name,vertices=points,faces=faces,
                  area=_xyz_area(points,faces,name,notes),peak=peak,samples=samples,
                  imperv=imp,slope=slope,drain='+'.join(sorted({r[2] for r in modelrows})),
                  facilities=[f for k in keys for f in lid.get(k.upper(),[])])
        zone['label_point']=zone_point(points,faces)
        zones.append(zone)
    if not zones:
        raise ValueError('No valid meshes / 无有效网格')
    nodes,links=_real_network(rows,flow,out,notes)
    if nodes:
        # Protect camera framing if an unrelated project is the current model.
        lo=[min(p[i] for s in zones for p in s['vertices']) for i in range(2)]
        hi=[max(p[i] for s in zones for p in s['vertices']) for i in range(2)]
        pad=max(hi[j]-lo[j] for j in range(2))*.25
        if not any(all(lo[j]-pad<=n['xyz'][j]<=hi[j]+pad for j in range(2)) for n in nodes):
            notes.append('Network and surface extents do not overlap. Review coordinates. / 管网与场地范围不重合，请核验坐标系。')
    lids={}
    for row in rows['LID_CONTROLS']:
        if len(row)>2 and row[1].upper() in ('SOIL','SURFACE'):
            lids.setdefault(row[0].upper(),{})[row[1].upper()]=_num(row[2])*(25.4 if flow in ('CFS','GPM','MGD') else 1.)
    return dict(format='Flowline-3D/1',units='m',title=title or 'Catchment study',zones=zones,lid_defs=lids,
                nodes=nodes,links=links,timing=timing,flow=flow,notes=notes)


def _save_psd(tmp, summary, lettering, editable):
    """Adapt the fixed 2000 x 1310 design space to the existing Sheet API."""
    from PIL import Image
    if editable:
        import native_psd
        from sheet import W,H
        class SceneSheet:
            def __init__(self):
                self.images={p['name']:tmp/p['file'] for p in summary['layers']}
                self.groups=OrderedDict((name,[True]) for name in self.images)
                self.groups['07 Type']=[('text',(x*W/2000,y*H/1310,label,size*W/2000,bold,align),'#'+color,None,1)
                                        for x,y,label,size,bold,align,color in lettering]
            def pixels(self,dpi,name):
                with Image.open(self.images[name]) as im:
                    if name=='07 Type' and hasattr(native_psd,'_stripes'):
                        # Rasterize the editable text a second time in its native
                        # font coordinates. Reusing Blender's slightly different
                        # glyph widths can clip a type layer's antialiased edges.
                        canvas=Image.new('RGBA',im.size,(0,0,0,0))
                        for layer in native_psd._stripes(self.groups[name],im.size):
                            canvas.alpha_composite(layer.tile,layer.origin)
                        return canvas
                    return im.convert('RGBA')
        return native_psd.save_editable_psd(tmp/'model.psd',SceneSheet(),300,groups=['07 Type'])
    import layered
    stack=[]
    for layer in summary['layers']:
        with Image.open(tmp/layer['file']) as im:
            stack.append((layer['name'],im.convert('RGBA')))
    layered.save_psd(tmp/'model.psd',stack,dpi=300)
    return 0


def convert(source_skp, target_blend, blender_exe=None, sketchup_dll=None, inp_text='', out=None,
            preview=None, scale=1., progress=None, psd=None, title='', width=2200, samples=20,
            style='engineering',lang='zh',editable=True,artwork=None):
    """Convert SKP or SWMM-Site/1 JSON. A new BLEND path is required.

    Optional preview and PSD paths must also be new. Return JSON-safe audit data.
    """
    import terrain
    src=Path(source_skp).resolve()
    if not src.is_file():
        raise FileNotFoundError(src)
    target=Path(target_blend).resolve()
    paths=[(target,'blend')]
    if preview:
        paths.append((Path(preview).resolve(),'png'))
    if psd:
        paths.append((Path(psd).resolve(),'psd'))
    if style not in ('engineering','landscape'):
        raise ValueError('Unknown 3D style / 未知的三维风格')
    for p,ext in paths:
        if p.suffix.lower()!='.'+ext or p.exists():
            raise ValueError('请指定新的文件名 / Choose a new file · '+str(p))
        if not p.parent.is_dir():
            raise FileNotFoundError(p.parent)
    exe=blender_exe or terrain.find_blender()
    if not exe or not Path(exe).is_file():
        raise FileNotFoundError('未找到 Blender / Locate Blender')
    worker=Path(__file__).resolve().with_name('design3_blender.py')
    if not worker.exists():
        raise FileNotFoundError(worker)
    status=progress or (lambda x:None)
    with tempfile.TemporaryDirectory(prefix='flowline3d-') as folder:
        tmp=Path(folder)
        if src.suffix.lower()=='.skp':
            import skp
            status('SketchUp · 读取几何 / Reading geometry')
            raw=tmp/'surface.json'
            skp.convert(src,raw,'read',sketchup_dll)
        elif src.suffix.lower()=='.json':
            raw=src
        else:
            raise ValueError('支持 .skp 或场地 JSON / Expected .skp or site JSON')
        site=prepare(json.loads(raw.read_text('utf-8-sig')),inp_text,out,scale,title or src.stem)
        site.update(preview=bool(preview),layers=bool(psd or artwork),exhibit=bool(artwork),resolution=max(640,min(int(width),7680)),
                    samples=max(1,min(int(samples),256)),style=style,lang=lang)
        (tmp/'scene.json').write_text(json.dumps(site,ensure_ascii=False,allow_nan=False),'utf8')
        status('Blender · 构建场景 / Building scene')
        args=[str(Path(exe).resolve()),'--background','--offline-mode','--factory-startup','--disable-autoexec',
              '--python-exit-code','3','--python',str(worker),'--',str(tmp)]
        with (tmp/'run.log').open('wb') as log:
            run=subprocess.run(args,cwd=folder,stdout=log,stderr=subprocess.STDOUT,timeout=1800,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if run.returncode or not (tmp/'audit.json').exists():
            details=(tmp/'run.log').read_text('utf8',errors='replace')
            raise RuntimeError('Blender 生成失败 / Blender failed · '+details[-1200:])
        summary=json.loads((tmp/'audit.json').read_text('utf8'))
        # Only the distribution copies, before their hashes and references are built.
        if preview:
            from png_privacy import without_paths
            composite=tmp/'model.png'
            composite.write_bytes(without_paths(composite.read_bytes()))
        lettering=summary.pop('type_rows')
        if psd:
            status('Photoshop · 分层合成 / Assembling layers')
            summary['editable_labels']=_save_psd(tmp,summary,lettering,editable)
        if artwork:
            try:
                from axon_assets import from_plates
                status('A1 · 透明图层 / Isolating illustrations')
                from_plates(tmp,summary,lettering,artwork,keep_layers=False,native_psd=tmp/'model.psd' if psd and editable else None)
            except Exception as ex:
                summary['artwork_error']=str(ex)
        for p,ext in paths:
            with (tmp/('model.'+ext)).open('rb') as inf,p.open('xb') as outf:
                shutil.copyfileobj(inf,outf)
        summary['files']=[str(p) for p,_ in paths]
        summary['notes']=site['notes']
        return summary
