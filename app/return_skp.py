"""Read a user-edited Flowline Paint.skp in a dedicated SketchUp API worker.

The source file is the independently verified Analysis.skp from the original
design package. Returned triangles are uncut XY footprints in world metres.
Their old group labels, offsets and cached areas never allocate runoff.
"""
import math
from pathlib import Path
import re

import skp
import skp_return as api_util
from paint_skp import _attributes

TAG='FL_DESEAL'
MAX_TRIANGLES=100000
MAX_BYTES=512*1024*1024


class InvalidProposal(ValueError):
    """User-facing errors contain only fixed messages, never local paths."""


def _need(ok,zh,en):
    if not ok:
        raise InvalidProposal(zh+' / '+en)


def _validate_source(surfaces,attrs):
    _need(surfaces and len(surfaces)==len(attrs) and len(attrs)<=1000,
          '原场地需逐区对应','Expected one original surface per catchment')
    index={}
    projects=set()
    for zone in surfaces:
        _need(len(zone['path'])==1 and zone['path'][0] in attrs,
              '原始分析组层级不符','Unexpected source hierarchy')
        record=attrs[zone['path'][0]]
        rid=record.get('swmm_id')
        percent=record.get('imperv')
        _need(rid and rid==record.get('id') and rid not in index and
              record.get('name')==zone['label'] and isinstance(percent,float) and 0<=percent<=100,
              '原始分区编号或参数不完整','Missing or ambiguous original catchment attributes')
        projects.add(record.get('model_id'))
        index[rid]=(zone['label'],zone['signature'])
    _need(len(projects)==1 and re.fullmatch('[0-9a-f]{10}',next(iter(projects)) or ''),
          '无法确认原工程编号','Expected a single Flowline project')
    return projects.pop(),index


def _same_site(sources,attrs,summary,after,params,summary2):
    stable=('signature','objects','triangles')
    _need(attrs==params and all(summary[k]==summary2[k] for k in stable) and
          {tuple(s['path']):s['signature'] for s in sources}==
          {tuple(s['path']):s['signature'] for s in after},
          '原始地表、分区、层级或参数已变动，请仅编辑改造面',
          'Original site changed. Edit only the proposal faces')
    for key in ('tags','materials'):
        _need(all(summary2[key].get(k)==v for k,v in summary[key].items()),
              '原始图层或材质已改变','Original tag or material changed')


def _container(api,obj,parent):
    r=api_util
    draw=r._cast(api,'GroupToDrawingElement',obj)
    layer,shown,hidden=r._layer(api,draw)
    _need(layer==TAG and shown and not hidden,'请显示所有 FL_DESEAL 组及标签',
          'All FL_DESEAL groups and tags must be visible')
    _need(r._material(api,'DrawingElementGetMaterial',draw) is None,
          '请移除组材质并直接为改造面着色','Assign materials directly to faces and remove group materials')
    d=r._dict(api,obj)
    _need(d and r._get(api,d,'role')==r.ROLE and r._get(api,d,'schema')=='Flowline-Paint/1'
          and r._get(api,d,'metric')=='deseal',
          '改造面缺少原始分组标记','Unrecognised proposal group')
    t=skp.T()
    api.call('GroupGetTransform',obj,skp.ptr(t))
    _need(all(math.isfinite(x) for x in t) and not (t[3] or t[7] or t[11]) and t[15]!=0,
          '分组变换无效','Unsupported group transform')
    entities=api.ref('GroupGetEntities',obj)
    for family in ('Instances','Images','SectionPlanes'):
        count=skp.Size()
        api.call('EntitiesGetNum'+family,entities,skp.ptr(count))
        _need(not count.value,'改造层含组件、图片或剖切面，请保留原组与面',
              'Remove components, images and section planes from the proposal')
    return entities,skp.multiply(parent,t),d


def _opacity(api,face):
    values=set()
    for side in ('Front','Back'):
        material=api_util._material(api,'FaceGet'+side+'Material',face)
        if material is None:
            continue
        m=re.fullmatch('FL_DESEAL_([0-9]{3})',material)
        _need(m and 1<=int(m[1])<=255,
              '面材质限 FL_DESEAL_001 至 FL_DESEAL_255，或清除材质',
              'Use face materials FL_DESEAL_001 to FL_DESEAL_255, or clear the material')
        values.add(int(m[1]))
    _need(len(values)<=1,'同一面的正反材质不一致','Conflicting front and back mask values')
    return next(iter(values),255),not values


def _read_faces(api,entities,matrix,out,counts):
    for face in api_util._entities(api,entities,'Faces'):
        draw=api_util._cast(api,'FaceToDrawingElement',face)
        tag,shown,hidden=api_util._layer(api,draw)
        _need(shown and not hidden and tag in (TAG,'Layer0','Untagged'),
              '请显示改造面并使用默认标签或 FL_DESEAL',
              'Use visible faces on the default tag or FL_DESEAL')
        alpha,default=_opacity(api,face)
        tris=api_util._triangles(api,face,matrix)
        _need(tris and len(tris)+len(out)<=MAX_TRIANGLES,
              '面不可三角化或三角形超过 10 万','Invalid mesh or over 100,000 triangles')
        counts['faces']+=1
        counts['default_faces']+=int(default)
        for tri in tris:
            _need(all(math.isfinite(v) and abs(v)<=1e8 for point in tri for v in point[:2]),
                  '平面坐标无效','Invalid XY coordinates')
            xy=[list(pt[:2]) for pt in tri]
            p,q,s=xy
            signed=(q[0]-p[0])*(s[1]-p[1])-(q[1]-p[1])*(s[0]-p[0])
            _need(abs(signed)>2e-12,'改造面包含竖直面或平面投影退化',
                  'Remove vertical faces or degenerate XY triangles')
            if signed<0:
                xy[1],xy[2]=xy[2],xy[1]
            out.append(dict(alpha=alpha,xy=xy))


def _area(row):
    p,q,s=row['xy']
    return ((q[0]-p[0])*(s[1]-p[1])-(q[1]-p[1])*(s[0]-p[0]))*0.5


def _extract(api,source,edited):
    r=api_util
    _need(not api.model,'请使用独立的 SketchUp 工作进程','Expected a fresh SketchUp worker')
    sha,revision=r._sha(source),r._sha(edited)
    try:
        zones,overlay,before=r._open(api,source)
        _need(not overlay and TAG not in before['tags'],'请选择原始 Analysis.skp','Choose the original Analysis.skp')
        attrs=_attributes(api)
        project,index=_validate_source(zones,attrs)
        r._release(api)
        original,overlay,after=r._open(api,edited)
        _need(len(overlay)==1 and after['tags'].get(TAG) is True,
              '请保留唯一且可见的 FL_DESEAL 改造层','Keep one visible FL_DESEAL proposal layer')
        entities,matrix,d=_container(api,overlay[0],skp.identity)
        _need(r._get(api,d,'source_sha256')==sha and r._get(api,d,'model_id')==project
              and r._get(api,d,'units')=='m',
              '改造副本与原分析模型不匹配','Proposal and original Analysis.skp do not match')
        params=_attributes(api)
        _same_site(zones,attrs,before,original,params,after)
        out=[]
        counts={'faces':0,'default_faces':0}
        _read_faces(api,entities,matrix,out,counts)
        root_faces=counts['faces']
        seen=set()
        for group in r._entities(api,entities,'Groups'):
            children,world,meta=_container(api,group,matrix)
            rid=r._get(api,meta,'id')
            _need(rid in index and rid not in seen and
                  index[rid]==(r._get(api,meta,'name'),r._get(api,meta,'source_mesh')),
                  '改造子组来源无效或重复','Unknown or duplicate mask group')
            seen.add(rid)
            _need(not r._entities(api,children,'Groups'),'不支持新增嵌套组，请将面保留在原组中',
                  'Keep the proposal faces in their original group hierarchy')
            _read_faces(api,children,world,out,counts)
        _need(out,'未找到改造面','No proposal faces found')
        summary=dict(model_id=project,source_groups=len(zones),source_triangles=before['triangles'],
                     groups=len(seen),root_faces=root_faces,triangles=len(out),**counts,
                     alpha_levels=sorted({row['alpha'] for row in out}),
                     area_m2=math.fsum(_area(row) for row in out),
                     weighted_m2=math.fsum(_area(row)*row['alpha']/255 for row in out),
                     area_basis='raw_xy_before_overlap_and_clipping',edited_sha256=revision)
    finally:
        r._release(api)
    _need((sha,revision)==(r._sha(source),r._sha(edited)),'读取期间模型已被改动','Model changed during extraction')
    return dict(schema='Flowline.proposal/1',units='m',triangles=out,source_sha256=sha,summary=summary)


def extract(dll,source,edited):
    """No model edits or exports. dll may also be the worker's unused skp.API."""
    try:
        source=Path(source).resolve(strict=True)
        edited=Path(edited).resolve(strict=True)
        _need(not source.samefile(edited) and all(p.is_file() and p.suffix.lower()=='.skp' and
              0<p.stat().st_size<=MAX_BYTES for p in (source,edited)),
              '请选择两个独立且不超过 512 MiB 的 SKP 文件',
              'Choose two distinct SKP files no larger than 512 MiB')
        if hasattr(dll,'model') and callable(getattr(dll,'call',None)):
            return _extract(dll,source,edited)
        api=skp.API(Path(dll).resolve(strict=True))
        try:
            return _extract(api,source,edited)
        finally:
            api.close()
    except InvalidProposal:
        raise
    except OSError:
        raise InvalidProposal('无法访问 SKP 文件或本机组件 / Cannot access the model or local SDK') from None
    except Exception:
        raise InvalidProposal('SKP 版本、场地属性或模型结构无效 / Unsupported SKP version, parameters or hierarchy') from None
