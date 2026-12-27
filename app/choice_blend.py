"""Offline Blender bridge for the Flowline.choice-site/1 interchange.

generate(blender, source, data_path, dest, selected=None) -> reopened audit
extract(blender, source, data_path, edited, selected=None) -> Flowline.choice-edit/1

A selected ID is always a score.id. The only editable authority is a single
planar Blender face per part. TIN meshes illustrate the issued layout only.
Rechecking land-use geometry, spatial feasibility and hydrology belongs to
the host and must precede adoption. Original models are opened read-only.
"""
from __future__ import annotations
from array import array
from pathlib import Path
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import uuid

COLLECTION='FL_CHOICES'
PREFIX='FLOWLINE_CHOICE_RESULT '
COLORS=('#087d70','#335e87','#d66a2b')
MIXED_COLORS={'deseal':'#cf612d','rg':'#087969'}
METHOD_NAMES={'deseal':'去硬化 / Depave','rg':'雨水花园 / Garden'}
LIFT=.03
PLANE_CLEARANCE=.12
TOLERANCE=.002
MAX_PARTS=4096
MAX_FACES=250000
MAX_BYTES=96*1024**2
SCHEMA='Flowline.choice-site/1'
EDIT='Flowline.choice-edit/1'
AUTH='XY'
SHOW='TIN'
ROLES={'peak':'削峰 / Peak','volume':'减量 / Volume','least_area':'少占地 / Compact','balanced':'综合平衡 / Balanced',
       'alternative':'备选 / Alternative'}


def _need(ok,zh,en,detail=''):
    if not ok:
        raise ValueError(f'{zh} / {en}'+(' · '+str(detail) if detail else ''))


def _sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while chunk:=f.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def _json(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)


def _files(blender,source,data_path,edited=None):
    exe,src,packet=map(Path,(blender,source,data_path))
    if not exe.is_file():raise FileNotFoundError('请选择 Blender / Locate Blender')
    files=[src,packet]+([Path(edited)] if edited is not None else [])
    for path,suffix in zip(files,['.blend','.json','.blend']):
        _need(path.suffix.lower()==suffix and not path.is_symlink() and path.is_file(),
              '请检查模型与数据文件','Check the model and interchange files',path.name)
    _need(0<packet.stat().st_size<=MAX_BYTES,'方案文件大小超限','Proposal packet size limit exceeded')
    return exe.resolve(),[p.resolve() for p in files]


def _call(exe,files,mode,selected,stage=None):
    script=Path(__file__).resolve().with_name('choice_blend.py')
    _need(script.is_file(),'找不到 Blender 脚本','Missing Blender worker')
    _need(selected is None or isinstance(selected,str) and re.fullmatch('[a-f0-9]{16}',selected),
          '请选择有效的入选方案','Select a valid finalist ID')
    fingerprints=[_sha(p) for p in files]
    work=stage.parent if stage is not None else Path(tempfile.gettempdir()).resolve()
    cmd=[str(exe),'--background','--offline-mode','--factory-startup','--disable-autoexec',
         '--python-exit-code','3','--python',str(script),'--','FLOWLINE_CHOICES',mode,
         str(files[0]),str(files[1]),str(stage if stage else files[2]),selected or '-',*fingerprints]
    env=dict(os.environ,TEMP=str(work),TMP=str(work),TMPDIR=str(work),PYTHONDONTWRITEBYTECODE='1')
    try:
        cp=subprocess.run(cmd,cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL,timeout=600,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired:
        raise ValueError('Blender 超时 / Blender timed out') from None
    raw=cp.stdout.decode('utf8',errors='replace')
    lines=[line[len(PREFIX):] for line in raw.splitlines() if line.startswith(PREFIX)]
    _need(len(lines)==1,'Blender 未返回检查结果','No Blender verification result',raw[-450:])
    output=json.loads(lines[0])
    if 'error' in output:raise ValueError(output['error'])
    _need(not cp.returncode and fingerprints==[_sha(p) for p in files],
          'Blender 执行失败或读取时源文件已变化','Blender failed or inputs changed while processing')
    return output['result']


def generate(blender,source,data_path,dest,selected=None):
    """Write a new verified standalone copy. Existing paths are never overwritten."""
    exe,paths=_files(blender,source,data_path)
    target=Path(dest)
    _need(target.suffix.lower()=='.blend' and target.parent.is_dir() and
          not target.is_symlink() and not target.exists(),
          '请另存为新的 .blend 文件','Choose an unused .blend path')
    target=target.resolve()
    stage=target.parent/('FL-verify-'+uuid.uuid4().hex+'.blend')
    result=_call(exe,paths,'create',selected,stage)
    _need(result['reopened'] and result['output_sha256']==_sha(stage) and
          not target.is_symlink() and not target.exists(),'输出核验失败或目标已存在','Output check failed or destination exists')
    if os.name=='nt':
        # Windows rename fails if another application has used the destination.
        os.rename(stage,target)
    else:
        with stage.open('rb') as src,target.open('xb') as dst:
            shutil.copyfileobj(src,dst,1048576)
    return result


def extract(blender,source,data_path,edited,selected=None):
    """Read the selected proposal in world XY metres. Never modify the BLEND."""
    exe,paths=_files(blender,source,data_path,edited)
    _need(paths[0]!=paths[2],'应选择编辑后的候选副本','Select an edited proposal copy')
    result=_call(exe,paths,'read',selected)
    _need(result.get('schema')==EDIT and result.get('units')=='m' and
          (not selected or result['id']==selected) and result['rows'],
          '读取结果不完整','Incomplete proposal result')
    return result


def _ok(v):
    return type(v) in (float,int) and abs(v)<=1.e12 and math.isfinite(v)


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _area(ring):
    return .5*math.fsum(_cross(ring[0],ring[i-1],ring[i]) for i in range(2,len(ring)))


def _ring(raw,editable=False):
    _need(3<=len(raw)<=256 and all(len(p)==2 and all(_ok(v) for v in p) for p in raw),
          '每个轮廓需要 3 到 256 个有限坐标','Each outline needs 3 to 256 finite vertices')
    xy=[list(p) for p in raw]
    if editable and _area(xy)<0:xy.reverse()
    _need(_area(xy)>1.e-8 and len(set(map(tuple,xy)))==len(xy),
          '轮廓退化或顶点重复','Degenerate outline or duplicate vertices')
    for a,b in zip(xy,xy[1:]+xy[:1]):
        length=math.dist(a,b)
        _need(length>1.e-7 and all(_cross(a,b,c)>=-1.e-8*length for c in xy),
              '只接受不自交、无孔的简单凸面','Use a simple convex outline without holes or crossings')
    return xy


def _components(data):
    for o in data['options']:
        for row in o['rows']:
            for part in row['parts']:
                yield o,row,part


def _method(o,row):
    # A legacy single-measure row inherits the option. Never infer a mixed
    # row's identity from its colour, part count, order or unit count.
    method=row.get('method',o['kind'])
    _need(method in ('rg','deseal') and (o['kind']=='mixed' or method==o['kind']),
          '分区措施缺失或与方案冲突','Missing or inconsistent row method',row.get('id'))
    return method


def _mixed_rules(o):
    methods={_method(o,r) for r in o['rows']}
    if o['kind']!='mixed':return
    _need(methods==set(MIXED_COLORS),'组合方案需要不同分区的两类措施',
          'Mixed options require both measures in separate catchments')
    for row in o['rows']:
        units=[part.get('units') for part in row['parts']]
        rg=row['method']=='rg'
        _need(type(row.get('units')) is int and
              all(type(n) is int and (1<=n<=10_000_000 if rg else n==0) for n in units) and
              sum(units)==row['units'],'分区与分块的单元数不符合措施类型',
              'Part and zone unit counts conflict with the method',row['id'])
        _need(_ok(row['before']) and _ok(row['after']) and 0<=row['after']<=row['before']<=100,
              '分区不透水率无效','Invalid reference or design imperviousness',row['id'])


def _packet(path,fingerprints,selected):
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    _need(data.get('schema')==SCHEMA and data.get('units')=='m' and
          data['files']['Landscape.blend']==fingerprints[0] and
          all(isinstance(data.get(k),str) and re.fullmatch('[a-f0-9]{64}',data[k])
              for k in ['source_sha256','choices_sha256','link_sha256']) and
          data['source']==data['source_sha256'][:10],
          '场地、工程或候选数据不匹配','Mismatched design, project or candidate packet')
    opts=data['options']
    _need(1<=len(opts)<=3 and len({o['id'] for o in opts})==len(opts),
          '需要 1 至 3 个唯一方案','Expected 1 to 3 distinct options')
    for i,o in enumerate(opts,1):
        _need(o['index']==i and re.fullmatch('[a-f0-9]{16}',o['id']) and o['kind'] in ('deseal','rg','mixed')
              and o['role'] in ROLES and o['rows'] and len({r['id'] for r in o['rows']})==len(o['rows']),
              '候选行或序号不符合约定','Invalid option or row identifiers')
        _mixed_rules(o)
        for row in o['rows']:
            _need(isinstance(row['id'],str) and row['id'] and isinstance(row['model'],str)
                  and row['parts'] and _ok(row['area_m2']) and 0<row['area_m2']
                  and [p['index'] for p in row['parts']]==list(range(1,len(row['parts'])+1)),
                  '分区或轮廓编号无效','Invalid zone or part index')
            _need(math.isclose(row['area_m2'],math.fsum(p['area_m2'] for p in row['parts']),
                  abs_tol=1.e-4,rel_tol=1.e-6),'分区面积不符','Wrong zone area',row['id'])
        _need(math.isclose(o['area_m2'],math.fsum(r['area_m2'] for r in o['rows']),
               abs_tol=1.e-4,rel_tol=1.e-6),'方案面积不符','Wrong option area')
    count=faces=0
    for o,row,part in _components(data):
        count+=1
        faces+=len(part['pieces'])
        _need(count<=MAX_PARTS and faces<=MAX_FACES,'超过显示网格上限','Too many outline parts or projected triangles')
        ring=_ring(part['xy'])
        total=0.
        for piece in part['pieces']:
            xyz=piece['xyz']
            _need(piece['alpha']==255 and len(xyz)==3 and all(len(p)==3 and all(_ok(t) for t in p) for p in xyz)
                  and _area(xyz)>0 and all(_cross(a,b,p)>=-1.e-6*math.dist(a,b)
                  for a,b in zip(ring,ring[1:]+ring[:1]) for p in xyz),
                  '三维显示面与平面轮廓不符','Projected triangle does not fit its outline',row['id'])
            total+=_area(xyz)
        _need(part['pieces'] and math.isclose(total,_area(ring),abs_tol=1.e-5,rel_tol=1.e-7)
              and math.isclose(total,part['area_m2'],abs_tol=1.e-4,rel_tol=1.e-6),
              '投影面积不一致','The projected area differs',row['id'])
    selected=opts[0]['id'] if selected is None else selected
    _need(selected in [o['id'] for o in opts],'方案未入选','Unknown finalist')
    return data,selected


def _f32(v):
    return struct.unpack('<f',struct.pack('<f',v))[0]


def _point(p):
    return tuple(map(_f32,p))


def _origin(part):
    # Quantize the centre first, then subtract it in double precision. This
    # retains small outlines even on projected grids with million-metre offsets.
    ring=part['xy']
    return _point((math.fsum(p[0] for p in ring)/len(ring),
                   math.fsum(p[1] for p in ring)/len(ring),0.))


def _mesh_data(part,role):
    x,y,_=_origin(part)
    if role==AUTH:
        origin=(x,y,part['_plane_m'])
        verts=[_point((p[0]-x,p[1]-y,0.)) for p in part['xy']]
        faces=[tuple(range(len(verts)))]
    else:
        origin=(x,y,_f32(LIFT))
        verts=[_point((a-x,b-y,c)) for s in part['pieces'] for a,b,c in s['xyz']]
        faces=[(i,i+1,i+2) for i in range(0,len(verts),3)]
    return origin,verts,faces


def _open(bpy,path):
    status=bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=True,use_scripts=False)
    _need('FINISHED' in status and Path(bpy.data.filepath).resolve()==path,
          'Blender 无法打开场景','Could not open design')
    ctx=bpy.context
    s=ctx.scene
    _need('FLOWLINE_GUIDE' in s and s.get('SOURCE_UNITS')=='metres' and
          s.unit_settings.system=='METRIC' and s.unit_settings.scale_length==1 and
          len(bpy.data.scenes)==1 and len(s.view_layers)==1 and not bpy.data.libraries
          and not bpy.utils.blend_paths(absolute=False) and
          all(o.instance_type=='NONE' and not o.is_instancer for o in s.objects),
          '需要独立米制场景，不能有库、外链或实例','Use a standalone metric scene with no libraries, links or instances')
    ctx.view_layer.update()
    return ctx


def _static(obj):
    def animated(item):
        a=getattr(item,'animation_data',None)
        return a and (a.action or a.drivers or a.nla_tracks)
    _need(obj.type=='MESH' and obj.mode=='OBJECT' and not obj.library and
          not obj.data.library and not obj.parent and not obj.constraints and not obj.modifiers
          and not obj.data.shape_keys and not animated(obj) and not animated(obj.data)
          and all(math.isfinite(v) for row in obj.matrix_world for v in row),
          '请在对象模式保存独立静态网格，不支持父对象、约束或修改器',
          'Save independent static meshes in Object Mode without parenting, constraints or modifiers',obj.name)


def _props(obj):
    def value(v):
        return v.to_list() if hasattr(v,'to_list') else v
    return {k:value(v) for k,v in obj.items() if k.lower().startswith('swmm_') or
            k in {'SWMM_ID','SOURCE_NAME','OUTLET','PEAK_RUNOFF','FLOW_UNITS','AREA_M2','RUNOFF_SERIES'}}


def _terrain(scene):
    signatures={}
    objects={}
    for obj in scene.objects:
        if not obj.get('swmm_zone'):continue
        _static(obj)
        zone=obj.get('SWMM_ID')
        _need(zone and zone not in signatures and obj.get('SOURCE_NAME') and
              all(obj.matrix_world[i][j]==float(i==j) for i in range(3) for j in range(3)),
              '原始地形变换或编号无效','Invalid source terrain transform or ID')
        h=hashlib.sha256(_json([list(map(list,obj.matrix_world)),_props(obj)]).encode('utf8'))
        mesh=obj.data
        for group,key,size,kind in [(mesh.vertices,'co',3,'f'),(mesh.edges,'vertices',2,'i'),
                                    (mesh.loops,'vertex_index',1,'i'),
                                    (mesh.polygons,'loop_total',1,'i')]:
            buf=array(kind,[0])*(len(group)*size)
            group.foreach_get(key,buf)
            h.update(buf.tobytes())
        signatures[zone]=h.hexdigest()
        objects[zone]=obj
    _need(signatures,'场景未保留原始分区','Source catchment surfaces are missing')
    return signatures,objects


def _compare_surface(objects,data):
    from mathutils.bvhtree import BVHTree
    from collections import defaultdict
    by_zone=defaultdict(list)
    for opt,row,part in _components(data):
        obj=objects.get(row['id'])
        _need(obj and obj['SOURCE_NAME']==row['model'] and obj.visible_get() and
              _ok(obj.get('swmm_imperv')) and abs(float(obj['swmm_imperv'])-row['before'])<=.0001,
              '场地分区名或原不透水率不符','Wrong terrain ID or reference imperviousness',row['id'])
        by_zone[row['id']].append(part)
    maximum=0.
    tested=0
    for zone,parts in by_zone.items():
        obj=objects[zone]
        offset=tuple(obj.matrix_world.translation)
        tree=BVHTree.FromPolygons([q.co[:] for q in obj.data.vertices],[list(f.vertices) for f in obj.data.polygons])
        for part in parts:
            for piece in part['pieces']:
                xyz=piece['xyz']
                points=xyz+[tuple(math.fsum(c)/3 for c in zip(*xyz))]+[
                    tuple((u+v)/2 for u,v in zip(a,b)) for a,b in zip(xyz,xyz[1:]+xyz[:1])]
                for p in points:
                    _,_,idx,err=tree.find_nearest(tuple(a-b for a,b in zip(p,offset)))
                    _need(idx is not None and err<=TOLERANCE,'彩面偏离场地三角网',
                          'Projected triangle misses the source surface',zone)
                    tested+=1
                    maximum=max(maximum,err)
    return maximum,tested


def _tag(o,row,part,role):
    attrs=dict(FL_CHOICE_ID=o['id'],FL_PART=part['index'],FL_ZONE=row['id'],FL_MODEL=row['model'],
                FL_KIND=o['kind'],FL_ROLE=role,FL_OPTION=o['index'],FL_UNITS='m',
                FL_KEY=_json([o['id'],row['id'],part['index'],role]),swmm_role='analysis_overlay')
    if o['kind']=='mixed':
        attrs.update(FL_METHOD=row['method'],FL_ISSUED_COUNT=part['units'])
    return attrs


def _group(parent,name,role,option=None):
    import bpy
    c=bpy.data.collections.new(name)
    parent.children.link(c)
    c['FL_ROLE']=role
    if option:
        c['FL_CHOICE_ID']=option['id']
        c['FL_OPTION']=option['index']
        c['FL_KIND']=option['kind']
        c.color_tag=['COLOR_04','COLOR_05','COLOR_02'][option['index']-1]
    return c


def _rgba(option,method=None):
    s=MIXED_COLORS[method] if method else COLORS[option['index']-1]
    srgb=[int(s[i:i+2],16)/255 for i in [1,3,5]]
    return tuple(q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4 for q in srgb)+(1.,)


def _material(bpy,option,method=None):
    label=METHOD_NAMES[method] if method else option['kind']
    material=bpy.data.materials.new(f'FL {option["index"]:02d} · {label}')
    if method:material['FL_METHOD']=method
    material.diffuse_color=_rgba(option,method)
    material.roughness=.72
    material.use_nodes=True
    shader=next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=_rgba(option,method)
    shader.inputs['Roughness'].default_value=.72
    if 'Specular IOR Level' in shader.inputs:shader.inputs['Specular IOR Level'].default_value=.18
    return material


def _object(bpy,parent,o,row,part,role,material):
    loc,verts,faces=_mesh_data(part,role)
    method=row['method'] if o['kind']=='mixed' else None
    prefix=f'{role} · {o["index"]:02d} · '
    if method:prefix+=METHOD_NAMES[method]+' · '
    label=prefix+f'{row["id"]} · {part["index"]:02d}'
    mesh=bpy.data.meshes.new(label)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    _need(len(mesh.polygons)==len(faces) and not mesh.validate(),
          '候选三角网无效','Invalid overlay mesh',label)
    obj=bpy.data.objects.new(label,mesh)
    parent.objects.link(obj)
    obj.location=loc
    for key,value in _tag(o,row,part,role).items():obj[key]=value
    obj['FL_ISSUED_AREA_M2']=part['area_m2']
    obj['FL_ISSUED_COUNT']=part.get('units',0)
    obj.color=_rgba(o,method)
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False
    obj.visible_transmission=False
    if role==AUTH:
        if method:mesh.materials.append(material)
        obj['FL_NOTE']='Edit the single XY face only / 只编辑单一平面轮廓'
        obj['FL_ISSUED_XY']=_json(part['xy'])
        obj.display_type='WIRE'
        obj.show_in_front=True
        obj.hide_render=True
        obj.lock_location=(False,False,True)
        obj.lock_rotation=(True,True,False)
        obj.lock_scale=(False,False,True)
    else:
        obj['FL_NOTE']='Issued TIN preview only / 初始地形彩面，仅展示'
        obj['FL_LIFT_M']=LIFT
        mesh.materials.append(material)
        obj.hide_select=True
        obj.lock_location=obj.lock_rotation=obj.lock_scale=(True,True,True)
    return obj


def _view(bpy,ctx,objects):
    from mathutils import Quaternion
    corners=[tuple(a+b for a,b in zip(p,o.matrix_world.translation)) for o in objects.values() for p in o.bound_box]
    centre=[];span=[]
    for axis in zip(*corners):
        lo,hi=min(axis),max(axis)
        centre.append((lo+hi)/2);span.append(hi-lo)
    size=max(span[0],span[1],1.)
    ctx.view_layer.objects.active=None
    for o in list(ctx.selected_objects):o.select_set(False)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            sp=area.spaces.active
            sp.shading.type='SOLID'
            sp.shading.color_type='MATERIAL'
            sp.overlay.show_overlays=True
            sp.overlay.show_floor=False
            sp.overlay.show_ortho_grid=False
            sp.overlay.show_axis_x=False
            sp.overlay.show_axis_y=False
            sp.overlay.show_cursor=False
            sp.overlay.show_extras=False
            sp.overlay.show_relationship_lines=False
            sp.clip_end=max(sp.clip_end,size*20)
            r=sp.region_3d
            if r is not None:
                r.view_perspective='ORTHO'
                r.view_rotation=Quaternion((1.,0.,0.,0.))
                r.view_location=centre
                r.view_distance=size*1.12


def _neutral(bpy):
    # Same generated-file convention as story_blend.neutral_browser_defaults.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type!='FILE_BROWSER' or not space.params:continue
                for n in range(1281,1,-1):space.params.directory=b'/'*n
                for n in range(255,-1,-1):space.params.filename='.'*n


def _create(bpy,ctx,data,selected,digest,objects):
    scene=ctx.scene
    _need(COLLECTION not in bpy.data.collections and COLLECTION not in scene and
          not any('FL_KEY' in o for o in scene.objects),
          '请从原始场地生成副本','Start from the unmodified original design')
    for link in ctx.view_layer.layer_collection.children:
        c=link.collection
        # Freeze existing engineering data and show neutral terrain, not a
        # hydraulic result, planting design, previous LID or camera lettering.
        visible=c.name.split()[0] in ('01','02','09','10','11')
        link.hide_viewport=not visible
        c.hide_render=not visible
        c.hide_select=True
    root=_group(scene.collection,COLLECTION,'CHOICES')
    root['FL_PACKET_SHA256']=digest
    root['FL_SOURCE_SHA256']=data['files']['Landscape.blend']
    root['FL_SELECTED']=selected
    root['FL_PROJECT']=data['source']
    root['FL_SCHEMA']=SCHEMA
    scene[COLLECTION]=digest
    for o in data['options']:
        idx=o['index']
        suffix={'rg':'RG','deseal':'Deseal','mixed':'组合 / Mixed'}[o['kind']]
        label=f'{idx:02d} · {ROLES[o["role"]]} · '+suffix
        option=_group(root,label,'OPTION',o)
        option['FL_ISSUED_AREA_M2']=o['area_m2']
        option['FL_ROLE_AT_ISSUE']=o['role']
        xy=_group(option,f'{idx:02d} · XY · 修改轮廓 / Edit','OUTLINES',o)
        show=_group(option,f'{idx:02d} · TIN · 原位彩面 / Issued','DISPLAY',o)
        show.hide_select=True
        xy.hide_render=True
        materials={m:_material(bpy,o,m) for m in MIXED_COLORS} if o['kind']=='mixed' else {None:_material(bpy,o)}
        for row in o['rows']:
            material=materials[row['method'] if o['kind']=='mixed' else None]
            for part in row['parts']:
                _object(bpy,xy,o,row,part,AUTH,material)
                _object(bpy,show,o,row,part,SHOW,material)
    ctx.view_layer.update()
    links=ctx.view_layer.layer_collection.children[root.name]
    for link in links.children:
        inactive=link.collection['FL_CHOICE_ID']!=selected
        link.hide_viewport=inactive
        link.collection.hide_render=inactive
    guide=bpy.data.texts.new('FL_CHOICES · 操作 / Read me')
    guide.write(GUIDE+'\n'+'\n'.join(f'{o["index"]:02d}   {o["id"]}   {o["kind"]}   {o["area_m2"]:.3f} m²'
                                    for o in data['options']))
    if any(o['kind']=='mixed' for o in data['options']):
        guide.write('\n\n组合方案 / Mixed options\n'
                    '橘色去硬化 · Orange depaving  #cf612d    |    蓝绿色雨水花园 · Teal rain gardens  #087969\n'
                    '每个分区一种措施，改绘时保留 FL_METHOD。单措施方案沿用各自编号色。\n'
                    'One method per zone. Keep FL_METHOD unchanged. Single-method options use their option colors.\n')
    scene.render.filepath='//Flowline_'
    ctx.view_layer.update()
    _view(bpy,ctx,objects)
    _neutral(bpy)
    ctx.view_layer.update()


GUIDE="""FL_CHOICES    ·    初步选址 / Concept footprints
眼睛切换视口，摄影机切换渲染。一次只打开一个方案。底图只保留中性地形，原版结果层未参与选案。
XY 是回读依据。顶视图按 G、Shift Z 平移，或编辑原对象中的面。每块只保留单个无洞凸面，不拆并、不改分区和标签。
XY 轮廓位于全场最高点上方 0.12 m。TIN 为初始方案的地形彩面，垂直抬高 0.03 m 防止闪烁。彩面不会跟着轮廓移动。改绘时可关闭该层。
新轮廓需另存并回到 Flowline 核查范围、退界、面积和水文效果。设施图形为合计占地，未核实管线、铺装或可建性。

Use the eye for the viewport and the camera for renders. Show one option at a time.
Only XY is read back. In top view use G then Shift Z or edit the original single convex face.
Keep each object, its tags and its zone. Do not split, join or add holes.
XY is 0.12 m above the highest terrain point. TIN shows the issued placement 0.03 m above the surface.
TIN does not follow edits. Hide it when revising.
Save a new copy and recheck setback, area and runoff in Flowline. Footprints do not demonstrate buildability.
"""


def _colour(obj,method):
    mesh=obj.data
    _need(len(mesh.materials)==1 and mesh.materials[0] is not None,
          '显示面材质缺失','Issued surface material missing',obj.name)
    mat=mesh.materials[0]
    shader=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if mat.node_tree else None
    rgba=_rgba({'index':obj['FL_OPTION']},method)
    _need(shader and math.dist(mat.diffuse_color,rgba)<1.e-5 and
          math.dist(shader.inputs['Base Color'].default_value,rgba)<1.e-5 and
          (not method or (mat.get('FL_METHOD')==method and obj.material_slots[0].material==mat and
                          not shader.inputs['Base Color'].is_linked)),
          '显示面色标或分区措施已改变','Issued color or row method changed',obj.name)


def _fixed(obj,part,role,method=None):
    _static(obj)
    origin,verts,faces=_mesh_data(part,role)
    mesh=obj.data
    _need(len(mesh.vertices)==len(verts) and len(mesh.edges)==len(verts) and len(mesh.polygons)==len(faces) and
          all(tuple(v.co)==p for v,p in zip(mesh.vertices,verts)) and
          all(tuple(f.vertices)==p for f,p in zip(mesh.polygons,faces)) and
          tuple(obj.matrix_world.translation)==origin and
          all(obj.matrix_world[i][j]==float(i==j) for i in range(3) for j in range(3)),
          '原始显示面或坐标被改动','Issued display geometry or placement changed',obj.name)
    if role==SHOW:
        _need(len(mesh.materials)==1 and mesh.materials[0] is not None and obj.hide_select and
              math.isclose(obj.get('FL_LIFT_M',-1),LIFT,abs_tol=1.e-6),
              '显示面标记不完整','Issued surface markers are incomplete',obj.name)
        _colour(obj,method)
        errors=(math.dist((u+origin[0],v+origin[1],z),p)
                for (u,v,z),p in zip(verts,(p for s in part['pieces'] for p in s['xyz'])))
        error=max(errors)
        _need(error<=TOLERANCE,'显示面精度不足','Insufficient display precision',obj.name)
        return error
    return 0.


def _outline(obj,part):
    _static(obj)
    mesh=obj.data
    _need(len(mesh.polygons)==1 and 3<=len(mesh.vertices)<=256 and
          len(mesh.vertices)==len(mesh.edges)==len(mesh.polygons[0].vertices) and
          not mesh.polygons[0].hide and len(set(mesh.polygons[0].vertices))==len(mesh.vertices),
          '每块只保留一个可见凸面，无孔洞或多余边点','Keep one visible convex face with no holes or loose vertices',obj.name)
    matrix=[tuple(r) for r in obj.matrix_world]
    origin,verts,_=_mesh_data(part,AUTH)
    original={p[:2]:q for p,q in zip(verts,part['xy'])}
    translation=all(matrix[i][j]==float(i==j) for i in range(3) for j in range(3))
    _need(len(original)==len(verts),'地块尺度超出编辑精度','Outline precision exhausted')
    xy=[]
    for index in mesh.polygons[0].vertices:
        x,y,z=mesh.vertices[index].co
        # Unchanged local XY retains the exact issue coordinates even after a
        # rigid move. The Blender matrix is evaluated in double precision.
        issued=original.get((x,y))
        if issued is not None and translation:
            # (issued - origin) + origin can lose a bit near the world axes.
            # Preserve the exact packet XY, then apply only the observed offset.
            wx=issued[0]+(matrix[0][3]-origin[0])
            wy=issued[1]+(matrix[1][3]-origin[1])
            wz=z+matrix[2][3]
        else:
            if issued is not None:
                x,y=issued[0]-origin[0],issued[1]-origin[1]
            wx,wy,wz=[r[0]*x+r[1]*y+r[2]*z+r[3] for r in matrix[:3]]
        _need(all(_ok(v) for v in (wx,wy,wz)) and abs(wz-origin[2])<=.0001,
              '仅可在原水平面内编辑，不可倾斜或升降','Keep the outline in its original XY plane',obj.name)
        xy.append([wx,wy])
    return _ring(xy,True)


def _review(ctx,data,selected,digest,baseline,*,fresh=False):
    scene=ctx.scene
    signature,objects=_terrain(scene)
    _need(baseline==signature,'原地形、属性或 SWMM 标识已改变','Original terrain, attributes or SWMM IDs changed')
    roots=[c for c in scene.collection.children if c.get('FL_ROLE')=='CHOICES']
    _need(len(roots)==1 and scene.get(COLLECTION)==digest,
          '联动场景标记丢失或数据包已更换','Scene identity missing or packet changed')
    root=roots[0]
    _need(root.get('FL_PACKET_SHA256')==digest and root.get('FL_SCHEMA')==SCHEMA and
          root.get('FL_SOURCE_SHA256')==data['files']['Landscape.blend'] and
          root.get('FL_PROJECT')==data['source'] and len(root.children)==len(data['options'])
          and not root.objects,'方案集与场地不符','Candidate collection does not match the design')
    layers={c.get('FL_CHOICE_ID'):c for c in root.children}
    visible=[]
    results=[]
    maximum=0.
    found=set()
    for o in data['options']:
        group=layers.get(o['id'])
        _need(group and group.get('FL_ROLE')=='OPTION' and group.get('FL_OPTION')==o['index'] and
              group.get('FL_KIND')==o['kind'] and len(group.children)==2 and not group.objects,
              '入选方案组缺失或被更换','Option group is missing or changed',o['id'])
        subs={child.get('FL_ROLE'):child for child in group.children}
        outline={}
        for role,label in ((AUTH,'OUTLINES'),(SHOW,'DISPLAY')):
            c=subs.get(label)
            _need(c and c.get('FL_CHOICE_ID')==o['id'] and not c.children and
                  len(c.objects)==sum(len(r['parts']) for r in o['rows']),
                  '轮廓层或显示层结构不完整','Missing or unexpected outline/display objects',o['id'])
            bykey={obj.get('FL_KEY'):obj for obj in c.objects}
            for row in o['rows']:
                for part in row['parts']:
                    tag=_tag(o,row,part,role)
                    obj=bykey.get(tag['FL_KEY'])
                    _need(obj and len(obj.users_collection)==1 and obj.type=='MESH' and obj.data.users==1 and
                          all(obj.get(k)==v for k,v in tag.items()) and not obj.get('swmm_zone'),
                          '对象关联标记与原件不符','Mismatched proposal object tags',row['id'])
                    found.add(obj.as_pointer())
                    method=row['method'] if o['kind']=='mixed' else None
                    if role==SHOW or fresh:
                        maximum=max(maximum,_fixed(obj,part,role,method))
                    if role==AUTH and (fresh or o['id']==selected):
                        if method and (fresh or obj.data.materials):_colour(obj,method)
                        xy=_outline(obj,part)
                        if fresh:_need(xy==part['xy'],'轮廓坐标未能精确复原','Initial XY does not round-trip')
                        outline[row['id'],part['index']]=xy
                    if fresh:
                        _need(obj.visible_get()==(o['id']==selected) and group.hide_render==(o['id']!=selected),
                              '默认可见方案与选择不符','Initial visibility does not match selection',obj.name)
                        if role==SHOW and obj.visible_get():visible.append(o['id'])
        if o['id']==selected:
            results=[dict(id=r['id'],model=r['model'],
                          parts=[dict(index=p['index'],xy=outline[r['id'],p['index']]) for p in r['parts']])
                     for r in o['rows']]
            if o['kind']=='mixed':
                for record,row in zip(results,o['rows']):
                    record['method']=row['method']
    _need(results and {obj.as_pointer() for obj in scene.objects if 'FL_KEY' in obj or 'FL_CHOICE_ID' in obj}==found,
          '有重复、缺失或游离的方案对象','Duplicate, missing or detached proposal objects')
    if fresh:
        _need(set(visible)=={selected} and all(not obj.visible_get() for obj in scene.objects if obj.get('DISPLAY_COPY_OF')),
              '请检查原场地结果图层与选中方案','Check reference results and option visibility')
    payload={key:data[key] for key in ('source','source_sha256','choices_sha256','link_sha256')}
    return dict(payload,schema=EDIT,units='m',id=selected,rows=results),maximum


def _worker(mode,source,packet,target,selected,fingerprints):
    import bpy
    _need(bpy.app.background and not bpy.app.online_access and mode in ('create','read'),
          '请用离线后台 Blender 运行','Offline background Blender required')
    paths=[source,packet]+([target] if mode=='read' else [])
    _need([_sha(p) for p in paths]==fingerprints,'输入文件已变化','Inputs changed')
    data,selected=_packet(packet,fingerprints,selected)
    ctx=_open(bpy,source)
    signature,objects=_terrain(ctx.scene)
    maximum,tested=_compare_surface(objects,data)
    plane=_f32(max(max(p[2] for p in o.bound_box)+o.matrix_world.translation.z
                   for o in objects.values())+PLANE_CLEARANCE)
    for _,_,part in _components(data):part['_plane_m']=plane
    if mode=='read':
        ctx=_open(bpy,target)
        payload,_=_review(ctx,data,selected,fingerprints[1],signature)
        return payload
    _create(bpy,ctx,data,selected,fingerprints[1],objects)
    _need(not target.exists() and not target.is_symlink() and not bpy.utils.blend_paths(absolute=False),
          '不能覆盖已有文件或包含外部资源','Cannot overwrite files or include external assets')
    result=bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True,compress=True,relative_remap=False)
    _need('FINISHED' in result and target.is_file(),'无法另存场景','Could not save proposal copy')
    ctx=_open(bpy,target)
    _,precision=_review(ctx,data,selected,fingerprints[1],signature,fresh=True)
    return dict(schema='Flowline.choice-blender/1',blender=bpy.app.version_string,
                online=bool(bpy.app.online_access),collection=COLLECTION,source=data['source'],
                sha256=fingerprints[0],source_sha256=data['source_sha256'],choices_sha256=data['choices_sha256'],
                packet_sha256=fingerprints[1],output_sha256=_sha(target),options=len(data['options']),
                selected=selected,ids=[o['id'] for o in data['options']],terrain_zones=len(signature),
                terrain_probes=tested,max_terrain_distance_m=maximum,max_display_quantization_m=precision,
                parts=sum(1 for _ in _components(data)),triangles=sum(len(p['pieces']) for o,r,p in _components(data)),
                display_lift_m=LIFT,edit_plane_m=plane,reopened=True)


if __name__=='__main__' and '--' in sys.argv:
    args=sys.argv[sys.argv.index('--')+1:]
    if args and args[0]=='FLOWLINE_CHOICES':
        try:
            _,mode,s,p,t,selected,*fingerprints=args
            result=_worker(mode,Path(s),Path(p),Path(t),None if selected=='-' else selected,fingerprints)
        except Exception as exc:
            print(PREFIX+json.dumps(dict(error=str(exc))),flush=True)
            raise
        print(PREFIX+json.dumps(dict(result=result),allow_nan=False),flush=True)
