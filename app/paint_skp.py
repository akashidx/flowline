"""Native SKP copy for a clipped PSD de-sealing mask. Run in an isolated
skp.worker. Geometry in Paint.json is already in world metres before the lift.
"""
from pathlib import Path
from collections import defaultdict
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import math
import re

import skp
from skp import Bool, D, Size, T, identity, multiply, ptr
import skp_return as bridge

TAG='FL_DESEAL'
RGB=(247,108,38)
LIFT=0.03
MAX_TRIS=150000
MAX_BYTES=48*1024*1024


def _require(ok,msg):
    if not ok:
        raise ValueError('Paint.skp · '+msg)


def _fields(obj):
    fields=dict(obj)
    _require(len(fields)==len(obj),'JSON key collision')
    return fields


def _num(value,lo=-1e8,hi=1e8):
    _require(type(value) in (int,float) and lo<=value<=hi and math.isfinite(value),'Invalid number')
    return float(value)


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _surface(tri):
    a,b,c=tri
    det=_cross(a,b,c)
    if abs(det)<1e-12:
        return None
    def contains(q):
        u=_cross(a,q,c)/det
        v=_cross(a,b,q)/det
        w=1-u-v
        return min(u,v,w)>=-1e-6 and abs(q[2]-(w*a[2]+u*b[2]+v*c[2]))<=0.0002
    return contains


def _key(tri):
    return tuple(sorted(tuple(round(v,8) for v in p) for p in tri))


def _make_tris(row,source):
    # Input polygons are footprints clipped to a single source triangle.
    # The angular order, support plane and elevation are verified before lift.
    planes=list(filter(None,map(_surface,source['tris'])))
    parts=row['pieces']
    _require(planes and isinstance(parts,list) and 0<len(parts)<=MAX_TRIS,'Empty or oversize zone')
    _require(len(planes)*len(parts)<=50_000_000,'Simplify source mesh or split the mask')
    tris={}
    areas=[]
    weights=[]
    for piece in parts:
        alpha=piece['alpha']
        _require(type(alpha) is int and 1<=alpha<=255,'Alpha must be 1..255')
        coords=piece['xyz']
        _require(isinstance(coords,list) and 3<=len(coords)<=32 and all(
            isinstance(p,list) and len(p)==3 for p in coords),'Invalid polygon')
        points=[tuple(_num(x) for x in p) for p in coords]
        _require(len(set(points))==len(points),'Repeated polygon vertex')
        _require(any(all(contains(p) for p in points) for contains in planes),
                 '改造面与场地高程或边界不匹配 / Off surface: '+row['id'])
        # Eliminate redundant points along straight edges. A non-convex or
        # self-crossing sequence must never be interpreted as a fan.
        for i,p in enumerate(points):
            q=points[i-1]
            _require(all(_cross(q,p,x)>=-1e-10 for x in points),'Expected counter-clockwise convex polygon')
        points=[p for i,p in enumerate(points) if _cross(points[i-1],p,points[(i+1)%len(points)])>1e-11]
        _require(len(points)>=3,'Degenerate piece')
        pts=[(round(x,9),round(y,9),round(z+LIFT,9)) for x,y,z in points]
        for j in range(2,len(pts)):
            tri=(pts[0],pts[j-1],pts[j])
            footprint=_cross(*tri)/2
            key=_key(tri)
            _require(footprint>1e-11 and len(set(key))==3 and key not in tris,'Degenerate or duplicate triangle')
            tris[key]=(tri,alpha)
            areas.append(footprint)
            weights.append(footprint*alpha/255)
            _require(len(tris)<=MAX_TRIS,'Too many triangles')
    return tris,math.fsum(areas),math.fsum(weights)


def _attributes(api):
    attrs={}
    root=api.ref('ModelGetEntities',api.model)
    for group in bridge._entities(api,root,'Groups'):
        ref=bridge._dict(api,group)
        if bridge._get(api,ref,'role')==bridge.ROLE:
            continue
        record={}
        for name in ('role','schema','copy_index','name','id','swmm_id','model_id',
                     'unit','units','metric','imperv','peak','value'):
            v=bridge._get(api,ref,name,name in ('imperv','peak','value'))
            if v is not None:
                record[name]=v
        _require(record.get('role')=='analysis_copy' and record.get('schema')=='Flowline-Analysis/1',
                 '请选择原设计包中的 Analysis.skp / Expected an analysis copy')
        key=bridge._pid(api,'Group',group)
        attrs[key]=record
    return attrs


def _bind(doc,zones,attrs):
    _require(len(zones)==len(attrs) and all(len(z['path'])==1 for z in zones),'Unexpected source hierarchy')
    table={z['label']:z for z in zones}
    _require(len(table)==len(zones),'Duplicate source group names')
    rows=doc['zones']
    _require(isinstance(rows,list) and 0<len(rows)<=len(table),'No painted catchments or too many groups')
    selected=set()
    items=[]
    total=0
    for row in rows:
        rid,name=row['id'],row['model']
        _require(isinstance(rid,str) and rid.strip() and rid not in selected and name in table,'Unmatched or repeated catchment')
        selected.add(rid)
        zone=table[name]
        attr=attrs[zone['path'][0]]
        _require(attr.get('name')==name and attr.get('model_id')==doc['source'] and
                 attr.get('id')==attr.get('swmm_id')==rid,'模型及分区不一致 / Model or ID mismatch: '+rid)
        before,after=_num(row['before'],0,100),_num(row['after'],0,100)
        _require(after<=before and abs(before-_num(attr.get('imperv'),0,100))<=1e-5,
                 '原始不透水率不符 / Source imperviousness mismatch: '+rid)
        tris,area,weighted=_make_tris(row,zone)
        total+=len(tris)
        _require(total<=MAX_TRIS,'Too many painted triangles')
        for label,measured in (('area_m2',area),('weighted_m2',weighted)):
            _require(math.isclose(_num(row[label],0,1e16),measured,rel_tol=1e-6,abs_tol=0.001),
                     '面积核验失败 / Area check failed: '+rid+' '+label)
        removed=_num(row['removed_m2'],0,1e16)
        if 'nonlid_m2' in row:
            nonlid=_num(row['nonlid_m2'],0,1e16)
            _require(math.isclose((before-after)*nonlid/100,removed,rel_tol=1e-8,abs_tol=1e-6),
                     '不透水面积变化不符 / Inconsistent reduction: '+rid)
        target=dict(role=bridge.ROLE,schema='Flowline-Paint/1',metric='deseal',id=rid,name=name,
                    before=before,after=after,area_m2=area,weighted_m2=weighted,
                    removed_m2=removed,pieces=len(row['pieces']),
                    triangles=len(tris),source_mesh=zone['signature'],lift_m=LIFT)
        items.append((target,tris))
    return items


def _mat_name(alpha):
    return f'FL_DESEAL_{alpha:03d}'


def _palette(api,before,alphas):
    old={name.casefold() for name in before['materials']}
    mats={}
    for alpha in sorted(alphas):
        label=_mat_name(alpha)
        _require(label.casefold() not in old,'Reserved material name already exists')
        mat=bridge._new_material(api,label,RGB)
        api.call('MaterialSetUseOpacity',mat,Bool(True))
        api.call('MaterialSetOpacity',mat,D(0.84*alpha/255))
        mats[alpha]=mat
    return mats


def _layer(api,obj,layer):
    api.call('DrawingElementSetLayer',bridge._cast(api,'GroupToDrawingElement',obj),layer)


def _append(api,before,items,info,alphas):
    _require(TAG.casefold() not in {x.casefold() for x in before['tags']},'Reserved tag already exists')
    layer=api.ref('LayerCreate')
    api.call('LayerSetName',layer,TAG.encode())
    api.call('ModelAddLayers',api.model,Size(1),ptr(layer))
    api.call('LayerSetVisibility',layer,Bool(True))
    palette=_palette(api,before,alphas)
    main=bridge._group(api,api.ref('ModelGetEntities',api.model),TAG+' · 改造范围 / De-sealing')
    _layer(api,main,layer)
    bridge._put(api,main,info)
    parent=api.ref('GroupGetEntities',main)
    for attr,tris in items:
        obj=bridge._group(api,parent,'{} · {:.2f} m²'.format(attr['id'],attr['area_m2']))
        _layer(api,obj,layer)
        bridge._put(api,obj,attr)
        entities=api.ref('GroupGetEntities',obj)
        by_alpha=defaultdict(int)
        for _,alpha in tris.values():
            by_alpha[alpha]+=1
        default=max(by_alpha,key=by_alpha.get)
        bridge._mesh(api,entities,(tri for tri,_ in tris.values()),palette[default])
        # Raster runs can meet at T junctions, where Auto-Softening alone
        # leaves scan lines. Hide only new construction edges, never faces.
        for edge in bridge._entities(api,entities,'Edges'):
            api.call('DrawingElementSetHidden',bridge._cast(api,'EdgeToDrawingElement',edge),Bool(True))
        if len(by_alpha)>1:
            for face in bridge._entities(api,entities,'Faces'):
                tri,=bridge._triangles(api,face,identity)
                alpha=tris[_key(tri)][1]
                if alpha!=default:
                    api.call('FaceSetFrontMaterial',face,palette[alpha])
                    api.call('FaceSetBackMaterial',face,palette[alpha])


def _position(api,group):
    t=T()
    api.call('GroupGetTransform',group,ptr(t))
    tag,shown,hidden=bridge._layer(api,bridge._cast(api,'GroupToDrawingElement',group))
    _require(tag==TAG and shown and not hidden,'Saved tag is hidden or missing')
    return t


def _verify(api,path,before,attrs,items,info,alphas):
    _,overlays,after=bridge._open(api,path)
    for key in ('signature','objects','triangles','scenes','definitions'):
        _require(before[key]==after[key],'Source geometry or hierarchy changed: '+key)
    for key in ('tags','materials'):
        _require(all(after[key].get(k)==v for k,v in before[key].items()),'Original '+key+' changed')
    _require(_attributes(api)==attrs,'Analysis parameters changed')
    _require(len(overlays)==1 and after['tags'].get(TAG),'Missing overlay')
    root=overlays[0]
    parent=_position(api,root)
    bridge._verify_dict(api,root,info)
    palette={_mat_name(a):a for a in alphas}
    for mat in bridge._entities(api,api.model,'Materials','Model'):
        name=api.string('MaterialGetName',mat)
        if name not in palette:
            continue
        a=palette.pop(name)
        used,opacity=Bool(),D()
        api.call('MaterialGetUseOpacity',mat,ptr(used))
        api.call('MaterialGetOpacity',mat,ptr(opacity))
        _require(after['materials'][name][:3]==RGB and used.value and
                 abs(opacity.value-0.84*a/255)<=1.0/255+1e-9,'Incorrect paint colour or opacity')
    _require(not palette,'Missing paint materials')
    expected={item[0]['id']:item for item in items}
    for obj in bridge._entities(api,api.ref('GroupGetEntities',root),'Groups'):
        rid=bridge._get(api,bridge._dict(api,obj),'id')
        _require(rid in expected,'Unknown painted catchment')
        attr,tris=expected.pop(rid)
        bridge._verify_dict(api,obj,attr)
        world=multiply(parent,_position(api,obj))
        remaining=set(tris)
        entities=api.ref('GroupGetEntities',obj)
        for edge in bridge._entities(api,entities,'Edges'):
            hidden=Bool()
            api.call('DrawingElementGetHidden',bridge._cast(api,'EdgeToDrawingElement',edge),ptr(hidden))
            _require(hidden.value,'Visible construction edge')
        for face in bridge._entities(api,entities,'Faces'):
            _require(bridge._layer_state(api,bridge._cast(api,'FaceToDrawingElement',face))[1],
                     'Hidden paint face')
            tri,=bridge._triangles(api,face,world)
            key=_key(tri)
            _require(key in remaining,'Saved geometry differs from clipped polygon')
            remaining.remove(key)
            name=_mat_name(tris[key][1])
            for side in ('Front','Back'):
                _require(bridge._material(api,'FaceGet'+side+'Material',face)==name,'Material mismatch')
        _require(not remaining,'Missing paint faces')
    _require(not expected,'Missing paint groups')
    # Use the production importer as well. A visible overlay must never add
    # run-off area to the model in either SketchUp or Flowline.
    api.zones=[]
    api.names=set()
    api.faces=0
    api.traverse(api.ref('ModelGetEntities',api.model),identity,[])
    _require(len(api.zones)==before['objects'] and api.faces==before['triangles'],'Overlay imported as site')


def _output(api,snapshot,dst,doc,digest,source,mask):
    _require(not api.model,'Use a fresh SketchUp worker')
    with TemporaryDirectory(prefix='FL-',dir=dst.parent) as folder:
        stage=Path(folder)/'Paint.skp'
        try:
            zones,overlay,before=bridge._open(api,snapshot)
            _require(not overlay,'This model already has an overlay')
            attrs=_attributes(api)
            items=_bind(doc,zones,attrs)
            alphas={alpha for _,tris in items for _,alpha in tris.values()}
            totals={field:sum(a[field] for a,_ in items)
                    for field in ('pieces','triangles','area_m2','weighted_m2','removed_m2')}
            info=dict(role=bridge.ROLE,schema='Flowline-Paint/1',source_sha256=digest,
                      model_id=doc['source'],psd_sha256=doc['digest'],metric='deseal',units='m',
                      lift_m=LIFT,groups=len(items),**totals)
            _append(api,before,items,info,alphas)
            api.call('ModelSaveToFile',api.model,str(stage).encode('utf8'))
            bridge._release(api)
            _verify(api,stage,before,attrs,items,info,alphas)
        finally:
            bridge._release(api)
        _require(bridge._sha(source)==digest and bridge._sha(mask[0])==mask[1],'Source changed during generation')
        result=dict(schema=info['schema'],sourceHash=digest,copyHash=bridge._sha(stage),layer=TAG,
                    visible=True,lift_m=LIFT,groups=len(items),materials=len(alphas),verified=True,
                    source_groups=before['objects'],source_triangles=before['triangles'],**totals)
        if os.name=='nt':
            os.rename(stage,dst)
        else:
            os.link(stage,dst)
        return result


def generate(dll,source,path_json,dest):
    """Create a fresh copy of Analysis.skp with verified FL_DESEAL marks.

    dll is a SketchUpAPI.dll Path or an unused skp.API instance. The caller
    owns an API instance it passes in. All paths are local and explicit.
    """
    from shutil import copyfileobj
    src=Path(source).resolve(strict=True)
    mask=Path(path_json).resolve(strict=True)
    dst=Path(dest).absolute()
    if os.path.lexists(dst) or dst.resolve() in (src,mask):
        raise FileExistsError('选择新的目标文件 / Choose a new destination')
    _require(src.is_file() and mask.is_file() and dst.parent.is_dir() and
             src.suffix.lower()==dst.suffix.lower()=='.skp','Invalid source or destination')
    with mask.open('rb') as f:
        raw=f.read(MAX_BYTES+1)
    _require(len(raw)<=MAX_BYTES,'Paint.json too large')
    doc=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_fields)
    _require(doc['schema']=='Flowline.paint/1' and doc['units']=='m' and
             isinstance(doc['source'],str) and doc['source'] and
             re.fullmatch('[a-fA-F0-9]{64}',doc['digest']),'Invalid mask metadata')
    stamp=(mask,hashlib.sha256(raw).hexdigest())
    del raw
    # Relative snapshot avoids writing an absolute source path into the SKP.
    with TemporaryDirectory(prefix='FL-',dir=Path.cwd()) as wd:
        snap=Path(wd).relative_to(Path.cwd())/'Analysis.skp'
        with src.open('rb') as f,snap.open('xb') as out:
            copyfileobj(f,out,length=1024*1024)
        digest=bridge._sha(snap)
        _require(doc['files']['Analysis.skp']==digest,'请使用对应原版 / Analysis.skp digest mismatch')
        # skp.py can run directly as __main__ during development. Its API
        # class and imported skp.API then have different Python identities.
        if hasattr(dll,'model') and callable(getattr(dll,'call',None)):
            return _output(dll,snap,dst,doc,digest,src,stamp)
        api=skp.API(Path(dll).resolve(strict=True))
        try:
            return _output(api,snap,dst,doc,digest,src,stamp)
        finally:
            api.close()
