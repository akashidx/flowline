"""Read revised FL_DESEAL footprints from an isolated Blender 5.3 worker.

The original BLEND is the Landscape exported by Flowline. The second file is
the painted design, optionally edited. This script is both the Python module and
the --python worker. Include the source file alongside other packaged workers.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

GROUP='FL_DESEAL'
MAX_TRIANGLES=100_000
MAX_FACE_VERTICES=1024
MAX_SOURCE_TRIANGLES=750_000
SCHEMA='Flowline.proposal/1'


def _check(condition,zh,en,name=''):
    if not condition:
        raise ValueError(zh+' / '+en+(' · '+str(name)[:110] if name else ''))


def _sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()


def extract(blender,source,edited):
    """Return world XY triangles, in metres. All overlaps remain for the host."""
    _check(blender,'请选择 Blender','Locate Blender')
    exe=Path(blender)
    worker=Path(__file__).resolve().with_name('return_blend.py')
    _check(exe.is_file() and worker.is_file(),'缺少 Blender 或读取脚本','Missing Blender executable or worker')
    files=[Path(source),Path(edited)]
    _check(all(p.suffix.casefold()=='.blend' and p.is_file() and not p.is_symlink() for p in files),
           '请提供原始场地和笔触模型文件','Choose the original design and painted BLEND')
    original,revision=[p.resolve() for p in files]
    a,b=_sha(original),_sha(revision)
    _check(a!=b,'第二个文件应为笔触副本','The second file must be a painted copy')
    with tempfile.TemporaryDirectory(prefix='flowline-read-paint-') as work:
        tmp=Path(work).resolve()
        env=dict(os.environ,TEMP=work,TMP=work,TMPDIR=work,PYTHONDONTWRITEBYTECODE='1')
        cmd=[str(exe.resolve()),'--background','--offline-mode','--factory-startup','--disable-autoexec',
             '--python-exit-code','3','--python',str(worker),'--','FLOWLINE_READ_PAINT',
             str(original),str(revision),str(tmp),a,b]
        with (tmp/'worker.log').open('wb') as log:
            try:
                run=subprocess.run(cmd,cwd=tmp,stdout=log,stderr=subprocess.STDOUT,timeout=600,env=env,
                                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except subprocess.TimeoutExpired:
                raise ValueError('Blender 读取超时 / Blender read timed out') from None
        if (tmp/'error.json').is_file():
            raise ValueError(json.loads((tmp/'error.json').read_text('utf8')))
        output=tmp/'proposal.json'
        _check(not run.returncode and output.is_file(),'Blender 未能读取笔触模型','Could not read the painted BLEND')
        _check(a==_sha(original) and b==_sha(revision),'读取时模型已变更','A model changed during extraction')
        with output.open('r',encoding='utf8') as f:
            result=json.load(f)
        _check(result.get('schema')==SCHEMA and result.get('units')=='m' and
               result.get('source_sha256')==a and len(result.get('triangles',()))==result['summary']['triangles'],
               '笔触读取结果不完整','Incomplete Blender result')
        return result


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _signed(ring):
    return .5*math.fsum(_cross(ring[0],p,q) for p,q in zip(ring[1:],ring[2:]))


def _intersects(a,b,c,d):
    if max(min(a[0],b[0]),min(c[0],d[0]))>min(max(a[0],b[0]),max(c[0],d[0])) or \
       max(min(a[1],b[1]),min(c[1],d[1]))>min(max(a[1],b[1]),max(c[1],d[1])):
        return False
    return _cross(a,b,c)*_cross(a,b,d)<=0 and _cross(c,d,a)*_cross(c,d,b)<=0


def _triangulate(ring,name):
    """Ear clipping strictly in XY, independent of Z and viewport triangulation."""
    n=len(ring)
    def valid(test):
        _check(test,'笔触面投影自交、重复或退化，请修复后重试',
               'Overlapping, repeated or degenerate vertices in a footprint',name)
    valid(n>=3 and len(set(map(tuple,ring)))==n)
    signed=_signed(ring)
    valid(abs(signed)>1.e-10)
    poly=list(ring) if signed>0 else list(reversed(ring))
    if n==3:return [poly]
    for i in range(n):
        a,b=poly[i],poly[(i+1)%n]
        for j in range(i+2,n):
            if i==0 and j==n-1:continue
            valid(not _intersects(a,b,poly[j],poly[(j+1)%n]))
    tris=[]
    while len(poly)>3:
        for i,b in enumerate(poly):
            a,c=poly[i-1],poly[(i+1)%len(poly)]
            area=_cross(a,b,c)
            if area==0.:
                valid((b[0]-a[0])*(b[0]-c[0])+(b[1]-a[1])*(b[1]-c[1])<=0.)
                poly.pop(i)
                break
            if area<0:continue
            if any(_cross(a,b,p)>=0 and _cross(b,c,p)>=0 and _cross(c,a,p)>=0
                   for p in poly if p!=a and p!=b and p!=c):
                continue
            tris.append([a,b,c])
            poly.pop(i)
            break
        else:valid(False)
    valid(_cross(*poly)>0.)
    tris.append(poly)
    valid(math.isclose(math.fsum(_cross(*tri)*.5 for tri in tris),abs(signed),rel_tol=1.e-10,abs_tol=1.e-10))
    return tris


def _open(bpy,path):
    _check('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=True,use_scripts=False)
           and Path(bpy.data.filepath).resolve()==path,
           '无法打开场地模型','Failed to open the design')
    ctx=bpy.context
    scene=ctx.scene
    _check(len(bpy.data.scenes)==1 and len(scene.view_layers)==1 and not bpy.data.libraries,
           '请只保留单个场景和视图层，并使用本地网格','Use a single scene and view layer with local meshes')
    _check(scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1. and
           scene.get('SOURCE_UNITS')=='metres' and 'FLOWLINE_GUIDE' in scene,
           '请使用米制 Flowline 原场地','Expected a metre-based Flowline design')
    _check(not any(o.instance_type!='NONE' or o.is_instancer for o in scene.objects),
           '不支持集合实例或复制实例，请先转换为独立网格','Convert instances to independent meshes')
    ctx.view_layer.update()
    return ctx


def _static(obj):
    def dynamic(value):
        anim=getattr(value,'animation_data',None)
        return anim and (anim.action or anim.drivers or anim.nla_tracks)
    node=obj
    while node:
        _check(node.instance_type=='NONE' and not node.constraints and not node.library
               and not dynamic(node) and (not node.parent or node.parent_type=='OBJECT'),
               '不支持动画、约束或实例变换','Unsupported animated, constrained or instanced transform',obj.name)
        node=node.parent
    _check(obj.type=='MESH' and obj.mode=='OBJECT' and not obj.modifiers
           and not obj.data.library and not obj.data.shape_keys and not dynamic(obj.data),
           '请在对象模式保存独立静态网格，并先应用修改器','Save static meshes in Object Mode and apply modifiers',obj.name)
    _check(obj.visible_get() and not obj.hide_render and not obj.hide_viewport and not obj.hide_get()
           and not any(f.hide for f in obj.data.polygons),
           '有隐藏面或对象，请全部显示后再导入','Unhide all proposal and terrain objects and faces',obj.name)


def _matrix(obj):
    matrix=[tuple(row) for row in obj.matrix_world]
    _check(all(math.isfinite(x) for row in matrix for x in row),'坐标变换无效','Invalid world transform',obj.name)
    return matrix


def _world(matrix,vertex):
    # A mathutils matrix @ vector product loses local precision on projected
    # grids. Do the multiplication and addition in Python double precision.
    x,y,z=vertex.co
    result=[a*x+b*y+c*z+d for a,b,c,d in matrix]
    _check(all(math.isfinite(v) and abs(v)<=1.e12 for v in result),
           '坐标无效或超出范围','Invalid or out-of-range coordinates')
    return result


def _identity(obj):
    values={}
    for k,v in obj.items():
        if k.lower().startswith('swmm_') or k in ('SWMM_ID','SOURCE_NAME','OUTLET','PEAK_RUNOFF',
                                                  'FLOW_UNITS','AREA_M2','RUNOFF_SERIES'):
            values[k]=v.to_list() if hasattr(v,'to_list') else v
    return json.dumps(values,sort_keys=True,allow_nan=False,ensure_ascii=False)


def _terrain(ctx):
    """Hash all original source data directly. Never trust stored shape tags alone."""
    scene=ctx.scene
    groups=[g for g in scene.collection.children if g.name.startswith('01   Source surfaces')]
    _check(len(groups)==1 and groups[0].objects and not groups[0].children and
           not groups[0].hide_viewport and not groups[0].hide_render,
           '缺少原始 01 场地集合或集合已隐藏','Original source collection 01 missing or hidden')
    group=groups[0]
    _check(set(group.objects)=={o for o in scene.objects if 'swmm_zone' in o},
           '原始地表标记已变更','Source surface flags changed')
    records={}
    total=0
    for obj in group.objects:
        _static(obj)
        sid=obj.get('SWMM_ID')
        _check(isinstance(sid,str) and sid and obj.get('swmm_id')==sid and sid not in records
               and obj.get('swmm_zone') in (True,1) and obj.get('SOURCE_NAME') and obj.get('swmm_shape_key')
               and len(obj.users_collection)==1,'原始地表编号或标记异常','Invalid source ID or markers',obj.name)
        matrix=_matrix(obj)
        mesh=obj.data
        total+=sum(len(f.vertices)-2 for f in mesh.polygons)
        _check(mesh.polygons and total<=MAX_SOURCE_TRIANGLES,'原地形网格为空或过大','Empty or oversized source terrain')
        h=hashlib.sha256()
        for v in mesh.vertices:h.update(struct.pack('<3d',*_world(matrix[:3],v)))
        for e in mesh.edges:h.update(struct.pack('<2I',*e.vertices))
        for f in mesh.polygons:
            h.update(struct.pack('<I',len(f.vertices)))
            h.update(struct.pack('<%dI'%len(f.vertices),*f.vertices))
        records[sid]=(obj.name,mesh.name,_identity(obj),matrix,h.hexdigest(),len(mesh.vertices),
                      len(mesh.edges),len(mesh.polygons),obj.parent.name if obj.parent else None)
    scene_identity=(group.name,scene.get('SOURCE_UNITS'),scene.get('FLOW_UNITS'),scene.get('SWMM_TIME'),
                    scene.get('PRESENTATION'),scene.get('FLOWLINE_GUIDE'),
                    tuple(scene.get('SWMM_VERTEX_ORIGIN_M',())))
    return records,scene_identity


def _collect(bpy,ctx,fingerprint,records):
    scene=ctx.scene
    group=bpy.data.collections.get(GROUP)
    _check(group and group in scene.collection.children[:] and not group.children and group.objects
           and not group.hide_viewport and not group.hide_render and not group.library,
           '请显示唯一的 FL_DESEAL 集合，网格应直接置于该集合内',
           'Show the top-level FL_DESEAL collection with its meshes directly inside')
    _check(group.get('SOURCE_SHA256')==fingerprint and
           isinstance(group.get('SOURCE_PROJECT'),str) and bool(group['SOURCE_PROJECT']) and
           re.fullmatch('[0-9A-Fa-f]{64}',str(group.get('PSD_SHA256',''))),
           '笔触与所选原始模型不匹配','The paint collection does not belong to the original design')
    _check(not any(g!=group and (g.name.startswith(GROUP+'.') or 'PSD_SHA256' in g)
                   for g in bpy.data.collections),'发现重复笔触集合','Duplicate paint collection')
    members=set(group.objects)
    _check(not any(o not in members and ('FL_ZONE' in o or o.get('swmm_role')=='analysis_overlay'
                    or 'FL_ALPHA_255' in getattr(o.data,'attributes',())) for o in scene.objects),
           '有笔触网格位于 FL_DESEAL 之外','Paint mesh found outside FL_DESEAL')
    triangles=[]
    zero=default=faces=budget=0
    for o in sorted(members,key=lambda obj:obj.name):
        _static(o)
        mesh=o.data
        _check(len(o.users_collection)==1 and mesh.users==1 and 'swmm_zone' not in o
               and 'SWMM_ID' not in o and 'DISPLAY_COPY_OF' not in o,
               '笔触面共享网格或带有地表标记','Use independent paint meshes without source tags',o.name)
        _check(mesh.polygons and len(mesh.vertices)<=3*MAX_TRIANGLES and not any(e.is_loose for e in mesh.edges),
               '请移除笔触中的空网格和孤立边','Remove empty meshes and loose edges from the paint layer',o.name)
        coverage=mesh.attributes.get('FL_ALPHA_255')
        _check(coverage is None or (coverage.domain=='FACE' and coverage.data_type=='INT' and
               len(coverage.data)==len(mesh.polygons)),
               'FL_ALPHA_255 必须为面域整数属性','FL_ALPHA_255 must be an integer face attribute',o.name)
        matrix=_matrix(o)
        xy=[_world(matrix[:2],v) for v in mesh.vertices]
        for f in mesh.polygons:
            faces+=1
            _check(faces<=MAX_TRIANGLES,'笔触面过多','Too many paint faces')
            alpha=255 if coverage is None else coverage.data[f.index].value
            _check(type(alpha) is int and 0<=alpha<=255,'笔触透明度超出 0–255','Paint alpha outside 0–255',o.name)
            if not alpha:
                zero+=1
                continue
            if coverage is None:default+=1
            size=len(f.vertices)
            budget+=size*size
            _check(size<=MAX_FACE_VERTICES and budget<=12_000_000 and
                   len(triangles)+size-2<=MAX_TRIANGLES,
                   '笔触网格过于复杂，请先简化','Simplify the painted surface before importing')
            for tri in _triangulate([xy[i] for i in f.vertices],o.name):
                triangles.append(dict(alpha=alpha,xy=tri))
    _check(triangles,'没有可用的非透明笔触','No nontransparent paint triangles')
    areas=[_cross(*t['xy'])*.5 for t in triangles]
    bounds=[fn(p[axis] for t in triangles for p in t['xy']) for fn in (min,max) for axis in (0,1)]
    summary=dict(objects=len(members),faces=faces,triangles=len(triangles),zero_faces=zero,
                 default_faces=default,source_zones=len(records),bounds=bounds,projected_m2=math.fsum(areas),
                 weighted_m2=math.fsum(a*t['alpha']/255 for a,t in zip(areas,triangles)),
                 source_project=group['SOURCE_PROJECT'],psd_sha256=group['PSD_SHA256'])
    return dict(schema=SCHEMA,units='m',source_sha256=fingerprint,summary=summary,triangles=triangles)


def _run(original,revision,folder,a,b):
    import bpy
    _check(bpy.app.background and not getattr(bpy.app,'online_access',False),
           '请使用离线后台模式','Offline background mode required')
    _check(a==_sha(original) and b==_sha(revision),'文件已变动','Models changed while loading')
    ctx=_open(bpy,original)
    _check(GROUP not in bpy.data.collections,'请选择原始 Landscape.blend','Select the original Landscape.blend')
    records,scene_identity=_terrain(ctx)
    ctx=_open(bpy,revision)
    current,identity=_terrain(ctx)
    _check(identity==scene_identity and current.keys()==records.keys(),
           '原场地标识、结果或分区已变更','Design identity, results or source zones changed')
    for key,entry in records.items():
        _check(current[key]==entry,'请还原 01 集合中的原始地表、属性与编号',
               'Restore original terrain, attributes and IDs in collection 01',key)
    data=_collect(bpy,ctx,a,records)
    with (folder/'proposal.json').open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))


if __name__=='__main__' and sys.argv[-7:-5]==['--','FLOWLINE_READ_PAINT']:
    original,revision,folder=map(Path,sys.argv[-5:-2])
    try:
        _run(original,revision,folder,*sys.argv[-2:])
    except ValueError as exc:
        with (folder/'error.json').open('x',encoding='utf8') as error:
            json.dump(str(exc),error,ensure_ascii=False)
        raise
