"""Native SketchUp choice layers for a verified same-project ChoiceSite.json.

Generate into a new file in a dedicated SketchUp worker. Extract reads one
explicit candidate's world-XY outlines only. The original routing results and
the draped display mesh are never used as a post-edit simulation.
"""
from pathlib import Path
from contextlib import contextmanager
import hashlib
import json
import math
import os
import re
import secrets

import skp
import skp_return as bridge
import paint_skp as paint
import return_skp as baseline
from skp import Bool, Size, Ref, P, T, ptr, identity, multiply, world

PLAN = 'FL PLAN · 改绘平面 / Edit XY'
DRAPE = 'FL VIEW · 贴地预览 / Drape'
LAYERS = {'plan': PLAN, 'drape': DRAPE}
SCHEMA = 'Flowline-Choice/1'
COLOURS = [(18, 156, 122), (32, 131, 197), (232, 138, 44)]
TITLES = {'peak': '削峰 / Peak', 'volume': '减量 / Volume', 'least_area': '少占地 / Compact',
          'alternative': '备选 / Alternative', 'balanced': '综合平衡 / Balanced'}
MEASURES = {'deseal': '去硬化 / Depave', 'rg': '雨水花园 / Garden', 'mixed':'组合 / Mixed'}
METHOD_RGB = {'deseal':(207,97,45),'rg':(8,121,105)}
H = ('source', 'source_sha256', 'choices_sha256', 'link_sha256')
MAX_TRIS = 100_000
MAX_PARTS = 5_000
MAX_VERTICES = 256
MAX_SKP = 512*1024*1024
MAX_JSON = 64*1024*1024
PLAN_LIFT = .12


class InvalidChoice(ValueError):
    pass


def _need(ok, zh, en):
    if not ok:
        raise InvalidChoice(zh + ' / ' + en)


def _digest(obj):
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode('utf8')).hexdigest()


def _number(v, low=0., high=1.e15):
    _need(type(v) in (int,float) and low <= v <= high and math.isfinite(v),
          '方案数字超出范围', 'Invalid choice value')
    return float(v)


def _equal(x, y, tol=.0001):
    _need(math.isclose(_number(x), y, abs_tol=tol, rel_tol=1.e-6),
          '方案轮廓、贴地面或面积不一致', 'Footprint, surface or area mismatch')


def _file(p, limit=MAX_SKP):
    p = Path(p).resolve(strict=True)
    _need(p.is_file() and 0 < p.stat().st_size <= limit and
          (limit != MAX_SKP or p.suffix.casefold() == '.skp'),
          '请选择大小符合限制的有效文件', 'Invalid or oversized choice file')
    return p


def _document(source, data_path, selected):
    raw = data_path.read_bytes()
    doc = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=paint._fields)
    _need(doc['schema']=='Flowline.choice-site/1' and doc['units']=='m' and
          isinstance(doc['options'],list) and 1 <= len(doc['options']) <= 3,
          '需要以米为单位的 1 至 3 套有效方案', 'Expected one to three site choices in metres')
    _need(all(re.fullmatch('[0-9a-f]{64}',doc[k]) for k in H[1:]) and
          doc['source'] == doc['source_sha256'][:10] and
          doc['files']['Analysis.skp'] == bridge._sha(source),
          '方案、原工程或 Analysis.skp 摘要不一致', 'Choice, project or Analysis.skp does not match')
    ids = [o['id'] for o in doc['options']]
    if selected is None:
        selected = ids[0]
    _need(selected in ids and len(set(ids))==len(ids) and
          all(re.fullmatch('[0-9a-f]{16}',key) for key in ids),
          '所选方案不存在或编号重复', 'Missing or repeated choice ID')
    return doc, selected, hashlib.sha256(raw).hexdigest()


def _polygon(points, input_ring=False):
    _need(isinstance(points,list) and 3 <= len(points) <= MAX_VERTICES and
          all(isinstance(p,(tuple,list)) and len(p)==2 for p in points),
          '每块保留一个 3 至 256 点的凸面', 'Use one convex face with 3 to 256 vertices per part')
    xy = [tuple(_number(v,-1.e8,1.e8) for v in p) for p in points]
    _need(len(set(xy))==len(xy),'轮廓含重复顶点','Repeated outline vertices')
    signed = math.fsum(paint._cross(xy[0],xy[i-1],xy[i])*.5 for i in range(2,len(xy)))
    if signed < 0 and not input_ring:
        xy.reverse()
        signed = -signed
    _need(signed > 1.e-8 and
          all(paint._cross(xy[i-1],p,q) >= -1.e-8 for i,p in enumerate(xy) for q in xy),
          '平面投影必须为正面积、无自交的凸多边形', 'Expected a simple convex world-XY outline')
    return xy, signed


def _coincident(xy, original):
    if len(xy) != len(original):
        return False
    n = len(xy)
    return any(all(math.dist(xy[(i+j)%n],p) < 2.e-8 for j,p in enumerate(original))
               for i in range(n))


def _no_overlap(triangles):
    # Projected CCW triangles must not overlap. Their vertices must be inside
    # the convex footprint, and their total projected area must fill it.
    ordered = sorted((min(x[0] for x in t), max(x[0] for x in t), t) for t in triangles)
    active = []
    budget = 2_000_000
    for start,end,tri in ordered:
        active = [(limit,t) for limit,t in active if limit > start+1.e-9]
        budget -= len(active)
        _need(budget >= 0, '单块贴地面过密，请简化后再试', 'Simplify the dense drape mesh')
        for _,t in active:
            apart = any(all(paint._cross(a[i-1],p,q) <= 1.e-8 for q in b)
                        for a,b in ((tri,t),(t,tri)) for i,p in enumerate(a))
            _need(apart,'贴地面重复覆盖','Overlapping drape triangles')
        active.append((end,tri))


def _part(part, row, zone, position, plane_z):
    _need(type(part['index']) is int and part['index']==position and
          type(part['units']) is int and 0 <= part['units'] <= 10_000_000,
          '分块序号或单元数无效', 'Invalid part index or unit count')
    xy, area = _polygon(part['xy'],True)
    _equal(part['area_m2'],area)
    pieces = part['pieces']
    _need(isinstance(pieces,list) and 0 < len(pieces) <= MAX_TRIS and
          all(t['alpha']==255 and len(t['xyz'])==3 for t in pieces),
          '贴地面必须为完整的三角片', 'Expected complete drape triangles')
    try:
        tris, projected, _ = paint._make_tris(dict(id=row['id'],pieces=pieces),zone)
    except ValueError as exc:
        raise InvalidChoice('贴地片与原地形不符或存在重复片 / Drape differs from terrain or contains duplicate triangles') from exc
    _equal(part['area_m2'],projected)
    raw = [t['xyz'] for t in pieces]
    _need(all(paint._cross(xy[i-1],a,p) >= -max(1.e-8,math.dist(xy[i-1],a)*1.e-7)
              for t in raw for p in t for i,a in enumerate(xy)),
          '贴地面越出方案轮廓', 'Drape outside the footprint')
    _no_overlap(raw)
    heights = [p[2] for t in raw for p in t]
    for k, value in (('min_z', min(heights)),('max_z', max(heights))):
        _need(abs(_number(part[k],-1.e8,1.e8)-value)<1.e-5, '贴地标高不符', 'Drape elevation mismatch')
    return dict(zone=row['id'],model=row['model'],index=position,units=part['units'],
                area_m2=part['area_m2'],xy=xy,z=plane_z,tris=tris)


def _method(option,row):
    method=row.get('method',option['kind'])
    _need(method in ('deseal','rg') and (option['kind']=='mixed' or option['kind']==method),
          '分区措施缺失或与方案冲突','Missing or inconsistent row method')
    return method


def _palette(number,kind):
    key=f'FL_OPTION_{number:02d}'
    if kind=='mixed':
        return {m:(key+'_'+m.upper(),rgb) for m,rgb in METHOD_RGB.items()}
    return {kind:(key,COLOURS[number-1])}


def _site(api, source, doc):
    zones, overlays, summary = bridge._open(api, source)
    _need(not overlays,'请选择尚未叠加方案的原始 Analysis.skp', 'Use the original Analysis.skp without overlays')
    attrs = paint._attributes(api)
    project,index = baseline._validate_source(zones,attrs)
    _need(project==doc['source'], '三维场地与方案基准工程不同', 'Site and baseline project IDs differ')
    by_id = {attrs[z['path'][0]]['swmm_id']:z for z in zones}
    plane_z = max(p[2] for zone in zones for t in zone['tris'] for p in t)+PLAN_LIFT
    common = dict(role=bridge.ROLE,schema=SCHEMA,units='m',model_id=project,
                  model_sha256=doc['files']['Analysis.skp'],data_sha256=_digest(doc),
                  **{k:doc[k] for k in H})
    ntri = nparts = 0
    options = []
    for number,o in enumerate(doc['options'],1):
        _need(type(o['index']) is int and o['index']==number and o['kind'] in MEASURES and
              o['role'] in TITLES and isinstance(o['rows'],list) and 0 < len(o['rows']) <= len(index),
              '候选方案类型、次序或分区数量不正确', 'Invalid choice type, order or row count')
        parts={}
        seen=set()
        for row in o['rows']:
            rid = row['id']
            method = _method(o,row)
            _need(rid in index and rid not in seen and index[rid][0]==row['model'],
                  '方案分区与底模名称不符或重复', 'Unmatched or repeated source zone')
            seen.add(rid)
            zone = by_id[rid]
            attr = attrs[zone['path'][0]]
            _need(abs(_number(row['before'],0.,100.)-attr['imperv'])<=1.e-5,
                  '原场地分区不透水率与基准方案不符', 'Original imperviousness differs from the reference')
            _number(row['after'],0,row['before'])
            _need(type(row['units']) is int and (row['units']>0 if method=='rg' else row['units']==0)
                  and isinstance(row['parts'],list) and row['parts'],
                  '措施单元或分块缺失', 'Missing units or parts')
            units = 0
            areas = []
            for i,part in enumerate(row['parts'],1):
                ntri += len(part['pieces'])
                nparts += 1
                _need(ntri <= MAX_TRIS and nparts <= MAX_PARTS,
                      '最多 10 万片贴地三角形和 5000 个分块', 'Limit 100,000 triangles and 5,000 parts')
                q = _part(part,row,zone,i,plane_z)
                _need((q['units']>0 if method=='rg' else q['units']==0),
                      '每块的设施数量与措施不符','Unit count conflicts with the measure')
                key = f'{rid}#{i}'
                q['attrs'] = dict(zone=rid,model=row['model'],part=key,index=i,
                                  original_m2=q['area_m2'],original_units=q['units'],
                                  source_mesh=zone['signature'])
                q['method']=method
                if o['kind']=='mixed':q['attrs']['method']=method
                parts[key] = q
                units += q['units']
                areas.append(q['area_m2'])
            _equal(row['area_m2'],math.fsum(areas))
            _need(units==row['units'],'措施单元总数不一致', 'Unit total mismatch')
        _equal(o['area_m2'],math.fsum(r['area_m2'] for r in o['rows']))
        palette=_palette(number,o['kind'])
        _need({p['method'] for p in parts.values()}==set(palette),
              '组合方案需要不同分区的两类措施','Mixed options require both measures in separate catchments')
        tag = f'FL {number:02d} · {TITLES[o["role"]]} · {MEASURES[o["kind"]]}'
        info = dict(common,id=o['id'],kind=o['kind'],priority=o['role'],index=number,original_m2=o['area_m2'])
        options.append(dict(info=info,tag=tag,parts=parts,palette=palette,rows=o['rows']))
    return dict(zones=zones,attrs=attrs,before=summary,options=options,triangles=ntri,parts=nparts,plane_z=plane_z)


def _layer(api,label,visible):
    layer = api.ref('LayerCreate')
    api.call('LayerSetName',layer,label.encode('utf8'))
    api.call('ModelAddLayers',api.model,Size(1),ptr(layer))
    api.call('LayerSetVisibility',layer,Bool(visible))
    return layer


def _group(api,parent,name,attrs,tag=None):
    group = bridge._group(api,parent,name)
    if tag:
        paint._layer(api,group,tag)
    bridge._put(api,group,attrs)
    return api.ref('GroupGetEntities',group)


def _profile(api,entities,xyz,mat):
    points=(P*len(xyz))(*(P(*(v/.0254 for v in p)) for p in xyz))
    face=Ref()
    api.call('FaceCreateSimple',ptr(face),points,Size(len(points)))
    if mat:
        api.call('FaceSetFrontMaterial',face,mat)
        api.call('FaceSetBackMaterial',face,mat)
    api.call('EntitiesAddFaces',entities,Size(1),ptr(face))


def _append(api,site,selected):
    before=site['before']
    labels=list(LAYERS.values())+[o['tag'] for o in site['options']]
    palette_names={name.casefold() for o in site['options'] for name,rgb in o['palette'].values()}
    _need(not {q.casefold() for q in before['tags']} & {q.casefold() for q in labels}
          and not {q.casefold() for q in before['materials']} & palette_names,
          '原始文件中已有同名方案标签或材质', 'Existing option tag or material in source model')
    toggles={k:_layer(api,v,k=='drape') for k,v in LAYERS.items()}
    model=api.ref('ModelGetEntities',api.model)
    for o in site['options']:
        info = o['info']
        option_tag = _layer(api,o['tag'],info['id']==selected)
        materials={k:bridge._new_material(api,name,rgb) for k,(name,rgb) in o['palette'].items()}
        group = _group(api,model,o['tag'],info,option_tag)
        for mode,tag in toggles.items():
            attrs = dict(role=bridge.ROLE,schema=SCHEMA,id=info['id'],mode=mode)
            scope = _group(api,group,LAYERS[mode],attrs,tag)
            for part in o['parts'].values():
                suffix = '改绘 / Edit' if mode=='plan' else '预览 / Preview'
                mat=materials[part['method']]
                if info['kind']=='mixed':suffix=MEASURES[part['method']]+' · '+suffix
                title = '{} · {:02d} · {}'.format(part['zone'], part['index'],suffix)
                pack = _group(api,scope,title,dict(attrs,**part['attrs']))
                if mode=='plan':
                    _profile(api,pack,[(x,y,part['z']) for x,y in part['xy']],mat)
                else:
                    bridge._mesh(api,pack,[t for t,_ in part['tris'].values()],mat)
                    # Keep only the exterior outline, never fan diagonals.
                    for edge in bridge._entities(api,pack,'Edges'):
                        size=Size()
                        api.call('EdgeGetNumFaces',edge,ptr(size))
                        if size.value > 1:
                            api.call('DrawingElementSetHidden',bridge._cast(api,'EdgeToDrawingElement',edge),Bool(True))


def _container(api,obj,parent,attrs,label,leaf=False):
    try:
        bridge._verify_dict(api,obj,attrs)
    except ValueError as e:
        raise InvalidChoice('分组编号、层级或来源不一致 / Choice group or source mismatch') from e
    draw=bridge._cast(api,'GroupToDrawingElement',obj)
    tag,_,hidden=bridge._layer(api,draw)
    _need((tag==label if label else tag in ('Layer0','Untagged')) and not hidden,
          '请保留原有标签并使用标签切换显示，勿单独隐藏分组',
          'Keep original tags and use tag visibility instead of hiding groups')
    transform=T()
    api.call('GroupGetTransform',obj,ptr(transform))
    _need(all(math.isfinite(x) for x in transform) and
          not (transform[3] or transform[7] or transform[11]) and transform[15]!=0,
          '分组变换无效', 'Invalid group transform')
    entities=api.ref('GroupGetEntities',obj)
    for kind in ('Instances','Images','SectionPlanes') + (('Groups',) if leaf else ('Faces','Edges')):
        size=Size()
        extra=(Bool(False),) if kind=='Edges' else ()
        api.call('EntitiesGetNum'+kind,entities,*extra,ptr(size))
        _need(not size.value,'请保留原始分组层级，勿添加额外面或组件',
              'Keep the original group structure, without extra geometry or components')
    return entities,multiply(parent,transform)


def _outline(api,entities,matrix):
    faces=bridge._entities(api,entities,'Faces')
    _need(len(faces)==1,'每个改绘分块仅保留一个面','Keep exactly one face in each editable part')
    face=faces[0]
    tag,shown,hidden=bridge._layer(api,bridge._cast(api,'FaceToDrawingElement',face))
    _need(tag in ('Layer0','Untagged') and shown and not hidden,
          '改绘面需使用默认标签且不能单独隐藏', 'Keep editable faces visible on the default tag')
    n=Size()
    api.call('FaceGetNumInnerLoops',face,ptr(n))
    _need(n.value==0,'改绘面不能包含内洞', 'Openings in an editable face are not supported')
    loop=api.ref('FaceGetOuterLoop',face)
    api.call('LoopGetNumVertices',loop,ptr(n))
    _need(3 <= n.value <= MAX_VERTICES and len(bridge._entities(api,entities,'Edges'))==n.value,
          '请移除悬空边线并保留 3 至 256 个轮廓顶点', 'Remove loose edges and keep 3 to 256 vertices')
    buf=(Ref*n.value)()
    count=Size()
    api.call('LoopGetVertices',loop,n,buf,ptr(count))
    _need(count.value==n.value,'读取边界不完整','Incomplete outline')
    coords=[]
    for v in buf:
        p=P()
        api.call('VertexGetPosition',Ref(v),ptr(p))
        coords.append(world(p,matrix))
    xy,_=_polygon([q[:2] for q in coords])
    return xy,coords


def _drape(api,entities,matrix,part,material):
    expected=set(part['tris'])
    faces=bridge._entities(api,entities,'Faces')
    _need(len(faces)==len(expected),'贴地预览的三角片数已变，请改绘平面层', 'Drape face count changed. Edit XY only')
    for face in faces:
        draw=bridge._cast(api,'FaceToDrawingElement',face)
        tag,shown,hidden=bridge._layer(api,draw)
        _need(tag in ('Layer0','Untagged') and shown and not hidden and all(
                bridge._material(api,'FaceGet'+side+'Material',face)==material for side in ('Front','Back')),
              '贴地预览面被隐藏或重新着色', 'Drape faces were hidden or recoloured')
        tris=bridge._triangles(api,face,matrix)
        _need(len(tris)==1 and paint._key(tris[0]) in expected,
              '贴地预览几何已变，请仅修改平面轮廓', 'Drape mesh changed. Edit XY only')
        expected.remove(paint._key(tris[0]))
    _need(not expected,'贴地预览不完整','Incomplete preview')
    for edge in bridge._entities(api,entities,'Edges'):
        n=Size()
        api.call('EdgeGetNumFaces',edge,ptr(n))
        _need(1<=n.value<=2,'请移除预览层的额外线条','Remove stray edges from the drape')


def _groups(api,scope,key):
    result={}
    for group in bridge._entities(api,scope,'Groups'):
        name=bridge._get(api,bridge._dict(api,group),key)
        _need(name and name not in result,'缺少分组标记或存在重复拷贝','Missing marker or duplicated choice group')
        result[name]=group
    return result


def _verify(api,path,site,selected,strict):
    zones,roots,after=bridge._open(api,path)
    try:
        baseline._same_site(site['zones'],site['attrs'],site['before'],zones,paint._attributes(api),after)
    except ValueError as exc:
        raise InvalidChoice('原场地、材质或参数已变，请仅编辑 FL PLAN 轮廓 / Original site, materials or parameters changed. Edit FL PLAN only') from exc
    expected={o['info']['id']:o for o in site['options']}
    _need(len(roots)==len(expected),'方案组缺失或已重复导入', 'Missing or duplicated proposal overlay')
    _need(set(LAYERS.values())<=set(after['tags']), '方案标签缺失','Missing choice tags')
    if strict:
        _need(after['tags'][DRAPE] and not after['tags'][PLAN], '初始显示标签错误', 'Incorrect initial view')
    edited={}
    for obj in roots:
        key=bridge._get(api,bridge._dict(api,obj),'id')
        _need(key in expected,'未知或重复的方案组','Unknown or repeated option group')
        o=expected.pop(key)
        _need(o['tag'] in after['tags'] and (not strict or after['tags'][o['tag']]==(key==selected))
              and all(after['materials'].get(name,())[:3]==rgb for name,rgb in o['palette'].values()),
              '原方案标签或材质发生变化', 'Option tags or materials changed')
        container,parent=_container(api,obj,identity,o['info'],o['tag'])
        groups=_groups(api,container,'mode')
        _need(groups.keys()==LAYERS.keys(),'平面或贴地组不完整','Missing or extra plan or drape groups')
        for mode,group in groups.items():
            attrs=dict(role=bridge.ROLE,schema=SCHEMA,id=key,mode=mode)
            scope,matrix=_container(api,group,parent,attrs,LAYERS[mode])
            parts=_groups(api,scope,'part')
            _need(parts.keys()==o['parts'].keys(),'原分块已增删或重复','Missing, added or duplicated parts')
            for name,child in parts.items():
                part=o['parts'][name]
                ent,t=_container(api,child,matrix,dict(attrs,**part['attrs']),None,True)
                material=o['palette'][part['method']][0]
                if mode=='drape':
                    _drape(api,ent,t,part,material)
                elif strict or key==selected:
                    xy,xyz=_outline(api,ent,t)
                    if o['info']['kind']=='mixed':
                        # A redrawn planar face can be unpainted. Its owning
                        # group must retain the method and the TIN its material.
                        face,=bridge._entities(api,ent,'Faces')
                        actual=[bridge._material(api,'FaceGet'+side+'Material',face) for side in ('Front','Back')]
                        _need(all(v==material or (not strict and v is None) for v in actual),
                              '改绘平面材质与分区措施不同','Editable face material conflicts with the measure')
                    same=_coincident(xy,part['xy'])
                    if strict:
                        _need(same and all(abs(q[2]-part['z'])<1.e-6 for q in xyz),
                              '平面轮廓回读不一致', 'Saved footprint failed verification')
                    if key==selected:
                        # Preserve exact unedited input numbers when the
                        # stored geometry round-trips within SDK precision.
                        edited[name]=[list(q) for q in (part['xy'] if same else xy)]
    _need(not expected and edited,'未找到选中方案的轮廓','Selected choice not found')
    if strict:
        api.zones=[];api.names=set();api.faces=0
        api.traverse(api.ref('ModelGetEntities',api.model),identity,[])
        _need(len(api.zones)==site['before']['objects'] and api.faces==site['before']['triangles'],
              '导入检查未能排除附加图层', 'Choice layers were not excluded by the site importer')
    return edited


def _answer(doc,selected,edited):
    option=next(q for q in doc['options'] if q['id']==selected)
    rows=[]
    for row in option['rows']:
        parts=[dict(index=p['index'],xy=edited[f'{row["id"]}#{p["index"]}']) for p in row['parts']]
        result=dict(id=row['id'],model=row['model'],parts=parts)
        if option['kind']=='mixed':result['method']=row['method']
        rows.append(result)
    return dict(schema='Flowline.choice-edit/1',units='m',id=selected,
                rows=rows,**{k:doc[k] for k in H})


@contextmanager
def _session(dll):
    owned=not (hasattr(dll,'model') and callable(getattr(dll,'call',None)))
    api=skp.API(Path(dll).resolve(strict=True)) if owned else dll
    _need(not api.model,'请使用独立的 SketchUp 工作进程','Use a fresh SketchUp worker')
    try:
        yield api
    finally:
        bridge._release(api)
        if owned:
            api.close()


def _check_files(source, path, digest, doc):
    _need(bridge._sha(source)==doc['files']['Analysis.skp'] and bridge._sha(path)==digest,
          '读取过程中源文件发生变化，请重试', 'The source changed during conversion. Retry')


def generate(api, source, data_path, dest, selected=None):
    """New native SKP copy. 'selected' is a score ID, default first candidate."""
    try:
        source=_file(source)
        path=_file(data_path,MAX_JSON)
        dest=Path(dest).absolute()
        _need(dest.suffix.casefold()=='.skp' and dest.parent.is_dir() and not os.path.lexists(dest),
              '请选择未使用的新 SKP 文件名', 'Choose a new, unused SKP path')
        doc,selected,digest=_document(source,path,selected)
        stage=dest.with_name('FL_check_'+secrets.token_hex(12)+'.skp')
        _need(not os.path.lexists(stage),'请重试','Retry with a new name')
        # Like the section and paint writers, avoid putting the original
        # directory into SKP metadata. Buffer imports retain a previous path.
        from tempfile import TemporaryDirectory
        from shutil import copyfileobj
        with TemporaryDirectory(prefix='FL-',dir=Path.cwd()) as scratch, _session(api) as sdk:
            snapshot=Path(scratch).relative_to(Path.cwd())/'Analysis.skp'
            with source.open('rb') as src,snapshot.open('xb') as dst:
                copyfileobj(src,dst,length=1024**2)
            _need(bridge._sha(snapshot)==doc['files']['Analysis.skp'],
                  '底模已变更，请重新读取','The source model changed. Reload it.')
            site=_site(sdk,snapshot,doc)
            _append(sdk,site,selected)
            sdk.call('ModelSaveToFile',sdk.model,str(stage).encode('utf8'))
            bridge._release(sdk)
            _verify(sdk,stage,site,selected,True)
        _check_files(source,path,digest,doc)
        _need(not os.path.lexists(dest),'目标路径已被占用','Destination already exists')
        if os.name=='nt':
            os.rename(stage,dest)
        else:
            os.link(stage,dest)
        return dict(schema='Flowline.choice-skp/1',id=selected,units='m',source=doc['source'],
                    source_sha256=doc['source_sha256'],choices_sha256=doc['choices_sha256'],
                    model_sha256=doc['files']['Analysis.skp'],sha256=bridge._sha(dest),
                    parts=site['parts'],triangles=site['triangles'],surface_triangles=site['before']['triangles'],
                    plan_tag=PLAN,preview_tag=DRAPE,lift_m=paint.LIFT,plane_z_m=site['plane_z'],
                    options=[dict(id=q['info']['id'],index=q['info']['index'],tag=q['tag'],
                                  visible=q['info']['id']==selected,parts=len(q['parts'])) for q in site['options']])
    except InvalidChoice:
        raise
    except Exception as exc:
        raise InvalidChoice('方案、底模或贴地面不一致，无法生成 SKP / Check source model, choices and drape mesh') from exc


def extract(api, source, data_path, edited, selected=None):
    """Read only the selected candidate from the copy and return XY rings."""
    try:
        source=_file(source)
        path=_file(data_path,MAX_JSON)
        edited=_file(edited)
        _need(not source.samefile(edited),'请选择修改后的副本','Choose an edited copy')
        doc,selected,digest=_document(source,path,selected)
        revision=bridge._sha(edited)
        with _session(api) as sdk:
            site=_site(sdk,source,doc)
            bridge._release(sdk)
            xy=_verify(sdk,edited,site,selected,False)
        _check_files(source,path,digest,doc)
        _need(bridge._sha(edited)==revision,'读取期间副本发生变化','Edited copy changed during import')
        return _answer(doc,selected,xy)
    except InvalidChoice:
        raise
    except Exception as exc:
        raise InvalidChoice('分组、底模或编辑面无效，请仅改绘原平面组 / Invalid source or groups. Edit XY only') from exc
