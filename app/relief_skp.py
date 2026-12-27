"""An isolated, native SketchUp relief model. No source file or model is opened.

Call write() with an application-selected SDK path. The frozen desktop host must
dispatch --relief-skp to worker() before constructing its main window.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import ctypes as ct
import hashlib
import json
import math
import mmap
import os
import re
import secrets
import struct
import subprocess
import sys

__all__=['write','worker']
MAX_FACES=50000
MAX_EDGES=30000
SIZE=32*1024*1024
SCHEMA='Flowline.relief-skp/1'
MISSING='请指定本机 SketchUp 桌面安装 / Locate the local SketchUp Desktop installation'
BAD='请核对原地面、等高线、花园边和 A–B 剖线的米制坐标 / Check the metric TIN, contour, rim and profile coordinates'
LIMIT='请简化地形，SKP 最多支持 5 万个三角面和 3 万个辅助线段 / SKP limit is 50,000 triangles and 30,000 line segments'
EXISTS='目录中已有 Relief.skp，请选择新目录 / Relief.skp already exists. Use a new folder'
FAIL='未能核实 SketchUp 文件，请检查地形、短线与本机 SDK / Could not verify the SketchUp model. Check the terrain, short segments and local SDK'
COLORS={'FL_GROUND':(222,232,214),'FL_CONTOURS':(133,106,69),'FL_PROBE':(30,67,92),
        'FL_RIM_LOW':(37,93,132),'FL_RIM_HIGH':(183,75,37),'FL_RIM_LEVEL':(67,99,98)}
NAMES={'FL_CONTOURS':('现状等高线','Ground contours'),'FL_PROBE':('A–B 地面探查线','A–B ground probe'),
       'FL_RIM_LOW':('花园边 · 低于 A','Garden rim · below A'),
       'FL_RIM_HIGH':('花园边 · 高于 A','Garden rim · above A'),
       'FL_RIM_LEVEL':('花园边 · 与 A 等高','Garden rim · level with A'),
       'FL_AB':('A、B 地面标高','A and B elevations')}


def _need(test,message=BAD):
    if not test:raise ValueError(message)


def _local(dll):
    _need(os.name=='nt' and isinstance(dll,(str,Path)) and dll,MISSING)
    p=Path(dll)
    _need(p.is_absolute() and p.name.lower()=='sketchupapi.dll' and not str(p).startswith('\\\\')
          and p.is_file() and not p.is_symlink(),MISSING)
    p=p.resolve(strict=True)
    _need(not str(p).startswith('\\\\') and ct.windll.kernel32.GetDriveTypeW(str(p.anchor))==3,MISSING)
    for name in ['SketchUp.exe','LayOutAPI.dll']:
        side=p.with_name(name)
        _need(side.is_file() and not side.is_symlink() and side.resolve().parent==p.parent,MISSING)
    return p


def _target(folder):
    path=Path(folder).resolve(strict=True)
    _need(path.is_dir() and not str(path).startswith('\\\\'),BAD)
    dest=path/'Relief.skp'
    if os.path.lexists(dest):raise FileExistsError(EXISTS)
    return dest


def _spec(doc,triangles,en):
    # Match the exact surface, not just an elevation range or a bounding box.
    import relief_tin, relief_data, intake_line
    _need(isinstance(triangles,(tuple,list)) and 0<len(triangles)<=MAX_FACES,LIMIT)
    _need(doc.get('units','m')=='m' and doc.get('coordinate_system','Site XYZ')=='Site XYZ')
    zone=doc['zone']
    _need(isinstance(zone,str) and zone and len(zone)<=64 and zone==zone.strip()
          and not any(ord(c)<32 for c in zone))
    span=relief_tin.build(triangles,doc['ring'])
    _need(all(doc['relief'][k]==span[k] for k in ('min_z','max_z','flat','interval_m','contours')))
    profile=intake_line.trace(triangles,doc['ring'],doc['garden'],doc['line']['start'])
    _need(all(doc['line'][k]==profile[k] for k in ['points','end','start','length_m']))
    lines={}
    def add(key,a,b):
        _need(a!=b)
        lines.setdefault(key,[]).append((a,b))
    for c in span['contours']:
        pts=[(x,y,c['z']) for x,y in c['xy']]
        for a,b in zip(pts,pts[1:]):add('FL_CONTOURS',a,b)
    probe=[(x,y,z) for s,z,x,y in profile['points']]
    for a,b in zip(probe,probe[1:]):add('FL_PROBE',a,b)
    if doc.get('rim') is not None:
        rim=relief_data.rim(relief_data.edge(triangles,doc['garden']),profile)
        _need(rim and all(doc['rim'][k]==rim[k]for k in ('points','signs')))
        pts=[(x,y,z) for s,z,x,y in rim['points']]
        for code,a,b in zip(rim['signs'],pts,pts[1:]):
            add({-1:'FL_RIM_LOW',0:'FL_RIM_LEVEL',1:'FL_RIM_HIGH'}[code],a,b)
    _need(sum(map(len,lines.values()))<=MAX_EDGES,LIMIT)
    faces=[]
    for a,b,c in triangles:
        area=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        faces.append((a,b,c) if area>0 else (a,c,b))
    return dict(zone=zone,lang=int(bool(en)),excluded=bool(doc['line'].get('excluded')),faces=faces,lines=lines,ends=[probe[0],probe[-1]])


def _options(api,setting):
    from skp import ptr
    manager=api.ref('ModelGetOptionsManager',api.model)
    units=api.ref('OptionsManagerGetOptionsProviderByName',manager,b'UnitsOptions')
    opts=api.ref('ModelGetRenderingOptions',api.model)
    v=api.ref('TypedValueCreate')
    try:
        for action,ref,settings in [
            ('OptionsProvider',units,dict(LengthFormat=0,LengthUnit=4,LengthPrecision=6,AreaUnit=4)),
            ('RenderingOptions',opts,dict(EdgeColorMode=0,EdgeDisplayMode=1,RenderMode=3))]:
            for key,val in settings.items():
                if setting:
                    api.call('TypedValueSetInt32',v,ct.c_int32(val))
                    api.call(action+'SetValue',ref,key.encode(),v)
                else:
                    api.call(action+'GetValue',ref,key.encode(),ptr(v))
                    n=ct.c_int32()
                    api.call('TypedValueGetInt32',v,ptr(n))
                    _need(n.value==val,FAIL)
    finally:api.call('TypedValueRelease',ptr(v))


def _camera(api,faces):
    from skp import P,ptr,Bool,D
    limits=[(min(p[i] for f in faces for p in f),max(p[i]for f in faces for p in f))for i in range(3)]
    x,y,z=((lo+hi)*.5/.0254 for lo,hi in limits)
    span=max(b-a for a,b in limits[:2])
    eye=max(span,limits[2][1]-limits[2][0])*2/.0254
    cam=api.ref('ModelGetCamera',api.model)
    api.call('CameraSetOrientation',cam,ptr(P(x,y,z+eye)),ptr(P(x,y,z)),ptr(P(0,1,0)))
    api.call('CameraSetPerspective',cam,Bool(False))
    api.call('CameraSetOrthographicFrustumHeight',cam,D(span*1.35/.0254))
    return span


def _edges(api,ent,segments,rgb):
    from skp import P,Size,ptr,Bool
    import skp_return as su
    # Shared vertices are merged by the geometry input API, never separate
    # SUEdgeCreate calls that leave coincident disconnected topology.
    verts={};pairs=[]
    for a,b in segments:
        pairs.append((verts.setdefault(tuple(a),len(verts)),verts.setdefault(tuple(b),len(verts))))
    points=(P*len(verts))(*(P(*(v/.0254 for v in pt))for pt in verts))
    geom=api.ref('GeometryInputCreate')
    try:
        api.call('GeometryInputSetVertices',geom,Size(len(points)),points)
        index=Size()
        for i,j in pairs:
            api.call('GeometryInputAddEdge',geom,Size(i),Size(j),ptr(index))
        api.call('EntitiesFill',ent,geom,Bool(True))
    finally:api.call('GeometryInputRelease',ptr(geom))
    refs=su._entities(api,ent,'Edges')
    _need(len(refs)==len(segments),FAIL)
    color=su.Color(*rgb,255)
    for edge in refs:api.call('EdgeSetColor',edge,ptr(color))


def _label_text(letter,point,data):
    warning=('   ·   AB 穿过禁改区','   ·   AB crosses exclusion')[data['lang']] if letter=='B' and data['excluded'] else ''
    return f'{letter}   Z={point[2]:.6f} m'+warning


def _labels(api,ent,tag,data,span):
    import skp_return as su
    from story_skp import _text
    fonts=su._entities(api,api.model,'Fonts','Model')
    _need(fonts,FAIL)
    for letter,p,side in zip('AB',data['ends'],(1,-1)):
        # Horizontal leaders point to exact measured endpoints. No vertical offset.
        _text(api,ent,tag,fonts[0],(_label_text(letter,p,data),p,
             (span*.07*side,span*.06*side,0.),COLORS['FL_PROBE']))


def _group_names(data):
    return {'FL_GROUND':data['zone'],**{k:NAMES[k][data['lang']]for k in [*data['lines'],'FL_AB']}}


def _attrs(key,data):
    warning=dict(crosses_exclusion=int(data['excluded'])) if key=='FL_PROBE' else {}
    return dict(schema=SCHEMA,units='m',zone=data['zone'],lift_m=0.,layer=key,**warning,
                role='relief_ground' if key=='FL_GROUND' else 'analysis_overlay')


def _create(api,data):
    from skp import Size,Bool,ptr
    import skp_return as su
    api.call('ModelCreate',ptr(api.model))
    _options(api,True)
    span=_camera(api,data['faces'])
    root=api.ref('ModelGetEntities',api.model)
    for key,name in _group_names(data).items():
        layer=api.ref('LayerCreate')
        api.call('LayerSetName',layer,key.encode())
        api.call('ModelAddLayers',api.model,Size(1),ptr(layer))
        api.call('LayerSetVisibility',layer,Bool(True))
        group=su._group(api,root,name)
        api.call('DrawingElementSetLayer',su._cast(api,'GroupToDrawingElement',group),layer)
        su._put(api,group,_attrs(key,data))
        ent=api.ref('GroupGetEntities',group)
        if key=='FL_GROUND':
            material=su._new_material(api,key,COLORS[key])
            su._mesh(api,ent,[tuple(map(tuple,f))for f in data['faces']],material)
            color=su.Color(48,86,74,255)
            for edge in su._entities(api,ent,'Edges'):
                api.call('EdgeSetColor',edge,ptr(color))
        elif key=='FL_AB':_labels(api,ent,layer,data,span)
        else:_edges(api,ent,data['lines'][key],COLORS[key])


def _key(points):
    return tuple(sorted(tuple(round(v,9) for v in pt)for pt in points))


def _same(actual,geometry):
    """Check every face/edge, keeping duplicate counts and site coordinates."""
    expected=Counter(_key(p) for p in geometry)
    if actual==expected:return True
    if sum(actual.values())!=sum(expected.values()):return False
    # Inch conversion can cross a decimal boundary. Match the few unmatched
    # tuples to original vertices within a micrometre, avoiding bucket edges.
    from itertools import product
    missing=expected-actual
    bins={}
    def bucket(pt):return tuple(math.floor(v*1.e6) for v in pt)
    for shape in missing:
        for p in shape:bins.setdefault(bucket(p),set()).add(p)
    for shape,count in (actual-expected).items():
        mapped=[]
        for p in shape:
            keys=product(*(range(t-1,t+2) for t in bucket(p)))
            candidates=(q for b in keys for q in bins.get(b,()))
            q=min(candidates,key=lambda v:math.dist(p,v),default=None)
            if q is None or math.dist(p,q)>1.e-6:return False
            mapped.append(q)
        source=tuple(sorted(mapped))
        if missing[source]<count:return False
        missing[source]-=count
    return not any(missing.values())


def _edge(api,edge):
    from skp import P,world,identity,ptr
    result=[]
    for label in ('Start','End'):
        p=P()
        api.call('VertexGetPosition',api.ref('EdgeGet'+label+'Vertex',edge),ptr(p))
        result.append(world(p,identity))
    return result


def _verify(api,path,data):
    import skp_return as su
    from skp import identity,world,T,Ref,P,ptr
    api.call('ModelCreateFromFile',ptr(api.model),str(path).encode('utf8'))
    _options(api,False)
    root=api.ref('ModelGetEntities',api.model)
    names=_group_names(data)
    counts={}
    for group in su._entities(api,root,'Groups'):
        key,visible,_=su._layer(api,su._cast(api,'GroupToDrawingElement',group))
        _need(visible and key in names and names.pop(key)==api.string('GroupGetName',group),FAIL)
        su._verify_dict(api,group,_attrs(key,data))
        xf=T()
        api.call('GroupGetTransform',group,ptr(xf))
        _need(tuple(xf)==tuple(identity),FAIL)
        ent=api.ref('GroupGetEntities',group)
        faces=su._entities(api,ent,'Faces')
        if key=='FL_GROUND':
            actual=Counter()
            for face in faces:
                for tri in su._triangles(api,face,identity):actual[_key(tri)]+=1
                _need(su._material(api,'FaceGetFrontMaterial',face)==key,FAIL)
            _need(_same(actual,data['faces']),FAIL)
            counts[key]=sum(actual.values())
            continue
        _need(not faces,FAIL)
        if key=='FL_AB':
            ends={_label_text(letter,p,data):p for letter,p in zip('AB',data['ends'])}
            for txt in su._entities(api,ent,'Texts'):
                expected=ends.pop(api.string('TextGetString',txt),None)
                point,ref=P(),Ref()
                try:api.call('TextGetPoint',txt,ptr(point),ptr(ref))
                finally:
                    if ref:api.call('InstancePathRelease',ptr(ref))
                _need(expected and math.dist(world(point,identity),expected)<1e-6,FAIL)
            _need(not ends,FAIL)
            counts[key]=2
            continue
        actual=Counter()
        for edge in su._entities(api,ent,'Edges'):
            actual[_key(_edge(api,edge))]+=1
            rgb=su.Color()
            api.call('EdgeGetColor',edge,ptr(rgb))
            _need(tuple(rgb[:3])==COLORS[key],FAIL)
        _need(_same(actual,data['lines'][key]),FAIL)
        counts[key]=sum(actual.values())
    _need(not names,FAIL)
    return dict(verified=True,zone=data['zone'],units='m',lift_m=0.,layers=counts,
                triangles=counts['FL_GROUND'],edges=sum(len(v) for v in data['lines'].values()),
                rim=any(k.startswith('FL_RIM_') for k in counts),sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def _generate(dll,dest,data):
    from skp import API
    import skp_return as su
    _need(dest==_target(dest.parent))
    _need(isinstance(data['faces'],list) and 0<len(data['faces'])<=MAX_FACES,LIMIT)
    _need(sum(map(len,data['lines'].values()))<=MAX_EDGES,LIMIT)
    stage=dest.with_name('.FL_'+secrets.token_hex(12)+'.pending')
    _need(not os.path.lexists(stage),EXISTS)
    api=API(str(_local(dll)))
    try:
        _create(api,data)
        api.call('ModelSaveToFile',api.model,str(stage).encode('utf8'))
        su._release(api)
        result=_verify(api,stage,data)
    finally:api.close()
    # Windows rename refuses an existing destination. Only publish a re-opened model.
    os.rename(stage,dest)
    return result


def _post(mm,record):
    raw=json.dumps(record,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
    _need(len(raw)+4<SIZE,LIMIT)
    mm[:4+len(raw)]=struct.pack('<I',len(raw))+raw


def _read(mm):
    n,=struct.unpack('<I',mm[:4])
    _need(0<n<SIZE-4)
    return json.loads(mm[4:4+n])


def worker(args):
    """Named shared memory also works in the packaged, windowless desktop host."""
    if os.name!='nt' or len(args)!=3:return 2
    dll,target,channel=args
    if not re.fullmatch(r'FlowRelief_[0-9a-f]{48}',channel):return 2
    with mmap.mmap(-1,SIZE,tagname=channel) as mm:
        try:
            req=_read(mm)
            _need(req['target']==target and req['dll']==dll)
            answer={'ok':_generate(dll,Path(target),req['data'])}
        except Exception as exc:
            msg=str(exc)
            answer={'error':msg if msg in (LIMIT,MISSING,EXISTS,BAD,FAIL) else FAIL}
        _post(mm,answer)
    return 0


def write(folder:Path, doc:dict, triangles, dll:Path, en=False) -> dict:
    """Save a new Relief.skp and return the read-back counts. Never alter the source."""
    tool=_local(dll)
    dest=_target(folder)
    try:data=_spec(doc,triangles,en)
    except (TypeError,KeyError,IndexError,ArithmeticError):
        raise ValueError(BAD) from None
    command=[sys.executable]
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    if not getattr(sys,'frozen',False):
        import skp
        command.extend(['-B',str(Path(__file__).resolve())])
        env['PYTHONPATH']=str(Path(skp.__file__).resolve().parent)
    channel='FlowRelief_'+secrets.token_hex(24)
    command.extend(['--relief-skp',str(tool),str(dest),channel])
    with mmap.mmap(-1,SIZE,tagname=channel) as mm:
        _post(mm,dict(dll=str(tool),target=str(dest),data=data))
        try:
            p=subprocess.run(command,cwd=tool.parent,env=env,stdout=subprocess.PIPE,
                             stdin=subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=180,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (subprocess.SubprocessError,OSError):
            raise ValueError(FAIL) from None
        _need(p.returncode==0,FAIL)
        answer=_read(mm)
    if 'error' in answer:raise ValueError(answer['error'])
    result=answer.get('ok')
    _need(result and result['verified'] and dest.is_file()
          and hashlib.sha256(dest.read_bytes()).hexdigest()==result['sha256'],FAIL)
    return result


if __name__=='__main__' and len(sys.argv)==5 and sys.argv[1]=='--relief-skp':
    sys.exit(worker(sys.argv[2:]))
