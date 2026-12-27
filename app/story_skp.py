"""Native SketchUp A–A′ section over a verified Flowline Analysis.skp copy.

Run in the existing, isolated skp worker. Distances and elevations are metres
until the C API boundary. No scene, view or source model settings are edited.
"""
from collections import Counter
from ctypes import c_int
from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfileobj
import hashlib
import json
import math
import os
import re

from skp import API, Bool, P, Ref, Size, T, identity, multiply, ptr, world
import skp_return as bridge
from paint_skp import _attributes, _surface

TAG='FL_SECTION'
SCHEMA='Flowline-Section/1'
LIFT=.04
PAPER=(255,251,233)
BLUE=(40,74,122)
ORANGE=(236,101,45)
TEAL=(0,101,92)
MAX_BYTES=16*1024*1024
MAX_PARTS=6000
MAX_FACES=120000


def _need(ok,msg):
    if not ok:
        raise ValueError('FL_SECTION · '+msg)


def _unique(pairs):
    obj=dict(pairs)
    _need(len(obj)==len(pairs),'Duplicate JSON key')
    return obj


def _num(q,low=-1.e8,high=1.e8):
    _need(type(q) in (float,int) and low<=q<=high and math.isfinite(q),'Invalid numeric value')
    return float(q)


def _near(q,x,tol=1.e-5):
    return math.isclose(_num(q,-1.e16,1.e16),x,abs_tol=tol,rel_tol=1.e-10)


def _key(tri):
    return tuple(sorted(tuple(round(t,8) for t in p)for p in tri))


def _id(value):
    _need(isinstance(value,str) and 0<len(value)<=256 and value==value.strip()
          and not any(ord(c)<32 for c in value),'Invalid catchment ID')
    return value


def _point(values):
    _need(isinstance(values,list) and len(values)==2,'Expected XY')
    return tuple(map(_num,values))


def _clock(text):
    _need(isinstance(text,str) and len(text)<=32,'Invalid report timestamp')
    return datetime.fromisoformat(text)


def _source(zones,attrs,doc):
    side=doc['side']
    ids=doc['inputs']
    _need(side in ('A','B') and isinstance(ids,list) and len(ids)==2 and
          all(isinstance(x,str) and re.fullmatch('[a-f0-9]{10}',x)for x in ids),'Model IDs or side')
    model_id=ids[side=='B']
    _need(len(zones)==len(attrs)>0,'Unexpected source hierarchy')
    by_id={}
    for z in zones:
        _need(len(z['path'])==1,'Select an original Analysis.skp')
        meta=attrs[z['path'][0]]
        name=_id(meta['id'])
        _need(meta['model_id']==model_id and name==meta['swmm_id'] and
              name not in by_id and meta['name']==z['label'],'底图与剖面不符 / Wrong analysis source')
        by_id[name]=(z,meta)
    return model_id,by_id


def _route(doc,model_id,source):
    sec=doc['section']
    m=doc['measures']
    side=doc['side']
    name=_id(sec['zone_id'])
    _need(sec['units']=='m' and name in source and m['zone']==name,'Wrong section or selected zone')
    current=m['zone_values'][side.lower()]
    system=m['system'][side.lower()]
    source_meta=source[name][1]
    _need(m['flow']==source_meta['unit'] and _near(current['peak'],source_meta['peak'],.0005),
          '报告与原始分析不符 / Report does not match source model')
    unit=_id(m['unit'])
    stamp=_clock(m['time'])
    step=_num(m['step_s'],1,1.e9)
    idx=m['index']
    _need(type(idx) is int and 0<=idx<m['samples'] and m['report']==idx+1 and
          stamp==_clock(m['start'])+timedelta(seconds=idx*step) and
          _clock(m['last'])==_clock(m['start'])+timedelta(seconds=(m['samples']-1)*step),
          '报告时刻不匹配 / Inconsistent report time')
    local_value=_num(current['value'],-1.e16,1.e16)
    sys_value=_num(system['value'],-1.e16,1.e16)
    _need(local_value<=_num(current['peak'],0,1.e16)+.0005 and
          sys_value<=_num(system['peak'],0,1.e16)+.0005,'Runoff exceeds its recorded peak')
    a,b=_point(sec['a']),_point(sec['b'])
    length=math.dist(a,b)
    _need(length>0. and _near(sec['length_m'],length),'Invalid section length')
    u,v=(b[0]-a[0])/length,(b[1]-a[1])/length
    def xy(d,n=0.):
        return a[0]+u*d-v*n,a[1]+v*d+u*n
    def local(pt):
        x,y,z=pt
        dx,dy=x-a[0],y-a[1]
        return u*dx+v*dy,-v*dx+u*dy,z
    target=_num(sec['target_d'],0,length)
    target_z=_num(sec['target_z'])
    _need(math.dist(_point(sec['target']),xy(target))<1.e-5,'Misregistered selected point')
    parts=sec['segments']
    _need(isinstance(parts,list) and 0<len(parts)<=MAX_PARTS,'Too many or no section segments')
    gaps=[]
    last=0.
    found=False
    terrain={}
    count=0
    for j,row in enumerate(parts):
        key=_id(row['id'])
        s,e,h,k=(_num(row[q])for q in ('d0','d1','z0','z1'))
        opacity=row['alpha']
        _need(key in source and type(opacity) is int and 0<=opacity<=255 and e>s>=last-1.e-8,
              'Invalid zone, opacity or station order')
        if s-last>1.e-7:
            gaps.append((last,s))
        _need(j or abs(s)<1.e-6,'First station must be A')
        if key not in terrain:
            terrain[key]=[]
            for raw in source[key][0]['tris']:
                valid=_surface(raw)
                if valid:
                    terrain[key].append((tuple(local(p)for p in raw),valid))
        count+=len(terrain[key])
        _need(count<=8_000_000,'Simplify the section or the terrain')
        endpoints=((*xy(s),h),(*xy(e),k))
        # A segment from the section solver belongs to one original TIN
        # triangle. Checking both ends in that same triangle also rejects
        # interpolation over an unmodelled gap or a creased surface.
        _need(any(test(endpoints[0]) and test(endpoints[1])for _,test in terrain[key]),
              '剖切高程或范围不符 / Section off terrain: '+key)
        if key==name and opacity and s-1.e-8<=target<=e+1.e-8:
            found=found or abs(h+(k-h)*(target-s)/(e-s)-target_z)<.0002
        last=e
    _need(found and abs(length-last)<1.e-5,'Selected point must lie on painted terrain')
    _need(len(gaps)==len(sec['gaps']) and all(math.dist(pair,_point(r))<1.e-5
            for pair,r in zip(gaps,sec['gaps'])),'Missing or inconsistent terrain gaps')
    def total(painted=False,weighted=False,selected=False):
        return math.fsum((r['d1']-r['d0'])*(r['alpha']/255 if weighted else 1)
                         for r in parts if (not painted or r['alpha'])and(not selected or r['id']==name))
    measurements=dict(covered_m=total(),painted_m=total(True),weighted_m=total(True,True),
                      selected_m=total(True,False,True),selected_weighted_m=total(True,True,True))
    _need(all(_near(sec[k],val)for k,val in measurements.items()),'Section length totals disagree')
    width=max(.10,min(8.,length*.0045))
    info=dict(role=bridge.ROLE,schema=SCHEMA,metric='section',units='m',side=side,model_id=model_id,
              source_sha256=doc['source_sha256'],study_sha256=doc['study_sha256'],zone_id=name,
              time=m['time'],report=idx+1,flow=m['flow'],unit=unit,local_value=local_value,
              system_value=sys_value,segments=len(parts),gaps=len(gaps),length_m=length,
              lift_m=LIFT,display_width_m=width,target_d=target,target_z=target_z,
              ax=a[0],ay=a[1],bx=b[0],by=b[1],**measurements)
    zh=doc['lang']=='zh'
    date=stamp.isoformat(sep=' ',timespec='seconds' if stamp.second else 'minutes')
    title=(('原稿 A' if side=='A' else '改稿 B') if zh else ('Reference A' if side=='A' else 'Revision B'))
    label=f'{title}   /   {name}\n{date}   ·   #{idx+1}\n'
    label+=('选区 ' if zh else 'Zone ')+f'{local_value:,.2f} {unit}\n'
    label+=('全场 ' if zh else 'System ')+f'{sys_value:,.2f} {unit}'
    offset=width*10
    labels=[
        ('A',(*a,parts[0]['z0']+LIFT),(-u*offset,-v*offset,offset*.60),BLUE),
        ('A′',(*b,parts[-1]['z1']+LIFT),(u*offset,v*offset,offset*.60),BLUE),
        (label,(*xy(target),target_z+LIFT),(-v*offset*1.45,u*offset*1.45,offset*1.25),TEAL)]
    return parts,info,labels,xy,terrain


def _clip(points,axis,bound,sign):
    if not points:
        return []
    result=[]
    a=points[-1]
    ha=(a[axis]-bound)*sign
    for b in points:
        hb=(b[axis]-bound)*sign
        if ha*hb<0:
            f=ha/(ha-hb)
            result.append(tuple(x+(y-x)*f for x,y in zip(a,b)))
        if hb>=0:
            result.append(b)
        a,ha=b,hb
    return result


def _triangulate(tri,s,e,lo,hi,xy):
    region=tri
    for axis,bound,sign in ((0,s,1),(0,e,-1),(1,lo,1),(1,hi,-1)):
        region=_clip(region,axis,bound,sign)
    if len(region)<3:
        return
    ring=[]
    for d,n,z in region:
        q=tuple(round(t,9)for t in (*xy(d,n),z+LIFT))
        if not ring or math.dist(q,ring[-1])>1.e-7:
            ring.append(q)
    if len(ring)>2 and math.dist(ring[0],ring[-1])<=1.e-7:
        ring.pop()
    for j in range(2,len(ring)):
        a,b,c=ring[0],ring[j-1],ring[j]
        area=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(area)>1.e-11:
            yield (a,b,c) if area>0 else (a,c,b)


def _items(parts,info,xy,terrain):
    items=[]
    total=0
    colours={'Margin':PAPER,'Terrain':BLUE}
    for i,row in enumerate(parts,1):
        s,e,key,level=(row[x]for x in ('d0','d1','id','alpha'))
        focus=key==info['zone_id'] and level>0
        colour='Terrain'
        if level:
            colour=f'Paint_{level:03d}'
            colours[colour]=tuple(round(a+(b-a)*level/255) for a,b in zip((255,205,135),ORANGE))
        # A white casing separates the route from either model's runoff tint.
        # The selected painted run is wider, without changing its stations.
        half=info['display_width_m']*(.95 if focus else .75 if level else .50)
        border=half+info['display_width_m']*.24
        faces={}
        for tri,_ in terrain[key]:
            ss,nn,_=zip(*tri)
            if max(ss)<=s or min(ss)>=e or max(nn)<=-border or min(nn)>=border:
                continue
            # Clip in station/offset coordinates, separately for each source
            # triangle. A gap has no strip, cap or connecting line.
            for low,high,mat in ((-border,-half,'Margin'),(-half,half,colour),(half,border,'Margin')):
                for face in _triangulate(tri,s,e,low,high,xy):
                    token=_key(face)
                    _need(token not in faces,'Duplicate ribbon surface')
                    faces[token]=(face,mat)
        _need(faces and any(mat==colour for _,mat in faces.values()),'Section segment too small for SKP')
        total+=len(faces)
        _need(total<=MAX_FACES,'Too many section faces')
        attr=dict(role=bridge.ROLE,schema=SCHEMA,sequence=i,id=key,swmm_id=key,
                  source_mesh_id=key,kind='paint' if level else 'terrain',
                  alpha=level,d0=s,d1=e,z0=row['z0'],z1=row['z1'],triangles=len(faces))
        items.append((attr,faces))
    return items,colours


def _assign(api,kind,obj,tag):
    element=bridge._cast(api,kind+'ToDrawingElement',obj)
    api.call('DrawingElementSetLayer',element,tag)


def _text(api,entities,tag,font,label):
    value,point,vector,color=label
    text=api.ref('TextCreate')
    try:
        # New annotations require a font owned by this exact model. Otherwise
        # the 2022 SDK accepts the annotation but cannot serialize the file.
        api.call('TextSetFont',text,font)
        api.call('TextSetString',text,value.encode('utf8'))
        api.call('TextSetPoint',text,ptr(P(*(v/.0254 for v in point))),Ref())
        api.call('TextSetLeaderType',text,c_int(1))
        api.call('TextSetLeaderVector',text,ptr(P(*(v/.0254 for v in vector))))
        api.call('TextSetColor',text,ptr(bridge.Color(*color,255)))
        api.call('EntitiesAddTexts',entities,Size(1),ptr(text))
    except Exception:
        api.call('TextRelease',ptr(text))
        raise
    _assign(api,'Text',text,tag)


def _mat(key):
    return TAG+'_'+key


def _append(api,before,items,info,labels,colours):
    _need(TAG.casefold() not in {k.casefold()for k in before['tags']},'The source already has FL_SECTION')
    _need(not {_mat(q).casefold()for q in colours}&{k.casefold()for k in before['materials']},
          'Reserved material already exists')
    tag=api.ref('LayerCreate')
    api.call('LayerSetName',tag,TAG.encode('utf8'))
    api.call('ModelAddLayers',api.model,Size(1),ptr(tag))
    api.call('LayerSetVisibility',tag,Bool(True))
    palette={k:bridge._new_material(api,_mat(k),rgb)for k,rgb in colours.items()}
    group=bridge._group(api,api.ref('ModelGetEntities',api.model),TAG+' · A—A′ · '+info['zone_id'])
    _assign(api,'Group',group,tag)
    bridge._put(api,group,info)
    parent=api.ref('GroupGetEntities',group)
    for attr,tris in items:
        title='{:03d} · {} · {:.2f}–{:.2f} m'.format(attr['sequence'],attr['id'],attr['d0'],attr['d1'])
        obj=bridge._group(api,parent,title)
        _assign(api,'Group',obj,tag)
        bridge._put(api,obj,attr)
        ent=api.ref('GroupGetEntities',obj)
        default=Counter(mat for _,mat in tris.values()).most_common(1)[0][0]
        bridge._mesh(api,ent,(tri for tri,_ in tris.values()),palette[default])
        for edge in bridge._entities(api,ent,'Edges'):
            api.call('DrawingElementSetHidden',bridge._cast(api,'EdgeToDrawingElement',edge),Bool(True))
        for face in bridge._entities(api,ent,'Faces'):
            tri,=bridge._triangles(api,face,identity)
            mat=tris[_key(tri)][1]
            if mat!=default:
                api.call('FaceSetFrontMaterial',face,palette[mat])
                api.call('FaceSetBackMaterial',face,palette[mat])
    fonts=bridge._entities(api,api.model,'Fonts','Model')
    _need(fonts,'The source model has no annotation font')
    for label in labels:
        _text(api,parent,tag,fonts[0],label)


def _location(api,obj):
    tag,shown,hidden=bridge._layer(api,bridge._cast(api,'GroupToDrawingElement',obj))
    _need(tag==TAG and shown and not hidden,'Missing or hidden FL_SECTION tag')
    t=T()
    api.call('GroupGetTransform',obj,ptr(t))
    _need(tuple(t)==tuple(identity),'Misplaced section group')
    return t


def _verify_text(api,parent,labels):
    remaining={q[0]:q[1:]for q in labels}
    for obj in bridge._entities(api,parent,'Texts'):
        tag,shown,_=bridge._layer(api,bridge._cast(api,'TextToDrawingElement',obj))
        label=api.string('TextGetString',obj,False).replace('\r\n','\n')
        _need(tag==TAG and shown and label in remaining,'Missing or damaged native annotation')
        point,vector,color=remaining.pop(label)
        actual,leader,path=P(),P(),Ref()
        try:
            api.call('TextGetPoint',obj,ptr(actual),ptr(path))
        finally:
            if path:
                api.call('InstancePathRelease',ptr(path))
        api.call('TextGetLeaderVector',obj,ptr(leader))
        rgb=bridge.Color()
        api.call('TextGetColor',obj,ptr(rgb))
        _need(math.dist(world(actual,identity),point)<.000001 and
              math.dist(world(leader,identity),vector)<.000001 and
              tuple(rgb[:3])==color,'Damaged section label position, colour or leader')
    _need(not remaining,'Missing native annotation')


def _verify(api,path,before,attrs,items,info,labels,colours):
    _,overlays,after=bridge._open(api,path)
    for key in ('signature','objects','triangles','scenes','definitions'):
        _need(before[key]==after[key],'Changed source geometry, IDs or hierarchy: '+key)
    for key in ('tags','materials'):
        _need(all(after[key].get(k)==v for k,v in before[key].items()),'Changed source '+key)
    _need(_attributes(api)==attrs,'Analysis attributes changed')
    _need(len(overlays)==1 and after['tags'].get(TAG),'Expected one visible FL_SECTION group')
    for key,rgb in colours.items():
        _need(after['materials'][_mat(key)][:3]==rgb,'Damaged section material')
    root=overlays[0]
    transform=_location(api,root)
    bridge._verify_dict(api,root,info)
    parent=api.ref('GroupGetEntities',root)
    _verify_text(api,parent,labels)
    _need(not bridge._entities(api,parent,'Faces'),'Unexpected loose geometry')
    remaining={v[0]['sequence']:v for v in items}
    group_ids=[]
    for obj in bridge._entities(api,parent,'Groups'):
        number=bridge._get(api,bridge._dict(api,obj),'sequence',True)
        _need(number in remaining,'Unexpected or duplicate section segment')
        attr,tris=remaining.pop(number)
        bridge._verify_dict(api,obj,attr)
        group_ids.append(bridge._pid(api,'Group',obj))
        xf=multiply(transform,_location(api,obj))
        ent=api.ref('GroupGetEntities',obj)
        for edge in bridge._entities(api,ent,'Edges'):
            element=bridge._cast(api,'EdgeToDrawingElement',edge)
            hidden=Bool()
            api.call('DrawingElementGetHidden',element,ptr(hidden))
            _need(hidden.value,'Construction edge visible')
        expected=set(tris)
        for face in bridge._entities(api,ent,'Faces'):
            _need(bridge._layer_state(api,bridge._cast(api,'FaceToDrawingElement',face))[1],
                  'Hidden section face')
            tri,=bridge._triangles(api,face,xf)
            k=_key(tri)
            _need(k in expected,'Saved geometry differs from clipped section')
            expected.remove(k)
            _need(all(bridge._material(api,'FaceGet'+side+'Material',face)==_mat(tris[k][1])
                      for side in ('Front','Back')),'Saved section face colour changed')
        _need(not expected,'Missing strip geometry')
    _need(not remaining and len(set(group_ids))==len(items),'Missing section segments')
    api.zones,api.faces,api.names=[],0,set()
    api.traverse(api.ref('ModelGetEntities',api.model),identity,[])
    _need(api.faces==before['triangles'] and len(api.zones)==before['objects'],
          'Analysis overlay would enter rainfall geometry')
    return bridge._pid(api,'Group',root)


def generate(api,source,data_path,dest):
    """Write a new verified SKP. Pass an unused skp.API owned by the caller."""
    src=Path(source).resolve(strict=True)
    data=Path(data_path).resolve(strict=True)
    dst=Path(dest).absolute()
    if os.path.lexists(dst) or dst.resolve() in (src,data):
        raise FileExistsError('选择新的输出文件 / Choose an unused destination')
    _need(src.is_file() and data.is_file() and dst.parent.is_dir() and
          src.suffix.lower()==dst.suffix.lower()=='.skp' and ':' not in dst.name,'Invalid source or destination')
    _need(not api.model,'Use a fresh SketchUp API worker')
    with data.open('rb') as f:
        raw=f.read(MAX_BYTES+1)
    _need(len(raw)<=MAX_BYTES,'Route file too large')
    doc=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_unique)
    _need(doc['schema']=='Flowline.route/1' and doc['units']=='m' and doc['lang'] in ('zh','en')
          and re.fullmatch(r'[0-9a-f]{64}',doc['study_sha256']),'Expected metric Flowline.route/1')
    route_hash=hashlib.sha256(raw).hexdigest()
    del raw
    # A relative working copy keeps the original filename and local directory
    # out of the saved model; the isolated worker owns its sandbox directory.
    with TemporaryDirectory(prefix='FL-',dir=Path.cwd()) as work, \
         TemporaryDirectory(prefix='FL-',dir=dst.parent) as drafts:
        snapshot=Path(work).relative_to(Path.cwd())/'Analysis.skp'
        stage=Path(drafts)/'Section.skp'
        with src.open('rb') as source_stream,snapshot.open('xb') as target:
            copyfileobj(source_stream,target,length=1024**2)
        digest=bridge._sha(snapshot)
        _need(doc['source_sha256']==digest,'请选择对应方案的 Analysis.skp / Wrong source model')
        try:
            zones,overlays,before=bridge._open(api,snapshot)
            _need(not overlays,'Use the original source without overlays')
            attrs=_attributes(api)
            model_id,table=_source(zones,attrs,doc)
            rows,info,labels,xy,terrain=_route(doc,model_id,table)
            items,colours=_items(rows,info,xy,terrain)
            _append(api,before,items,info,labels,colours)
            api.call('ModelSaveToFile',api.model,str(stage).encode('utf8'))
            bridge._release(api)
            pid=_verify(api,stage,before,attrs,items,info,labels,colours)
        finally:
            bridge._release(api)
        _need(bridge._sha(src)==digest and bridge._sha(data)==route_hash,'Source changed during export')
        result=dict(schema=SCHEMA,side=doc['side'],segments=len(rows),layer=TAG,visible=True,
                    labels=len(labels),groups=len(items),sourceHash=digest,copyHash=bridge._sha(stage),
                    overlay_pid=pid,model_id=model_id,source_groups=before['objects'],
                    source_triangles=before['triangles'],triangles=sum(len(x[1]) for x in items),
                    painted_segments=sum(1 for r in rows if r['alpha']),gaps=info['gaps'],
                    lift_m=LIFT,report=info['report'],verified=True)
        if os.name=='nt':
            os.rename(stage,dst)
        else:
            os.link(stage,dst)
        return result

