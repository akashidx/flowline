"""Add the registered PSD de-sealing layer to a copy of a Flowline design.

The host imports generate(). The same, stand-alone source is run by a fresh
offline Blender process. Include this .py as a data file when freezing the app.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

COLLECTION='FL_DESEAL'
LIMIT=40_000
MAX_BYTES=128*1024*1024
LIFT=.03
OPACITY=.82


def _check(test,zh,en,detail=''):
    if not test:
        raise ValueError(zh+' / '+en+(' · '+str(detail) if detail else ''))


def _sha(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def _digest(value):
    return isinstance(value,str) and re.fullmatch(r'[a-fA-F0-9]{64}',value) is not None


def _number(x):
    return type(x) in (float,int) and abs(x)<=1.e12 and math.isfinite(x)


def _packet(path,source):
    def unique(items):
        out={}
        for key,value in items:
            _check(key not in out,'笔触文件含重复键','Duplicate paint key',key)
            out[key]=value
        return out
    _check(0<path.stat().st_size<=MAX_BYTES,'笔触文件大小超限','Invalid paint file size')
    with path.open('r',encoding='utf-8-sig') as stream:
        data=json.load(stream,object_pairs_hook=unique)
    _check(isinstance(data,dict) and data.get('schema')=='Flowline.paint/1' and
           data.get('units')=='m' and isinstance(data.get('files'),dict) and
           isinstance(data.get('source'),str) and data['source'].strip() and _digest(data.get('digest')),
           '不支持的笔触文件或单位','Invalid paint format or units')
    fingerprint=data['files'].get('Landscape.blend')
    _check(_digest(fingerprint) and _sha(source)==fingerprint.lower(),
           '请使用同一场地未改动的 Landscape.blend','Choose the original Landscape.blend for this design')
    zones=data.get('zones')
    _check(isinstance(zones,list) and 1<=len(zones)<=LIMIT,'没有可绘制的分区','No drawable zones')
    names=set()
    identifiers=set()
    count=0
    for zone in zones:
        _check(isinstance(zone,dict) and all(isinstance(zone.get(k),str) and zone[k].strip()
               and zone[k].strip()==zone[k] for k in ('id','model')),
               '笔触分区缺少标识','Missing paint zone identifier')
        key=zone['id']
        _check(key.casefold() not in identifiers and zone['model'] not in names,
               '笔触分区重复','Duplicate paint zone',key)
        identifiers.add(key.casefold())
        names.add(zone['model'])
        _check(all(_number(zone.get(k)) and zone[k]>=0 for k in
                   ('area_m2','weighted_m2','removed_m2','before','after')) and
               zone['area_m2']>0 and 0<=zone['after']<=zone['before']<=100,
               '无效的面积或不透水率','Invalid area or imperviousness',key)
        pieces=zone.get('pieces')
        _check(isinstance(pieces,list) and pieces,'分区没有笔触','Zone has no paint',key)
        count+=len(pieces)
        _check(count<=LIMIT,'笔触超过 4 万块','Over 40,000 paint fragments')
    return data


def generate(blender,source,path_json,dest):
    """Use the supplied Blender executable to produce a new, standalone .blend.

    Never saves over an existing path. Return a JSON-serializable audit.
    """
    if not blender:
        raise FileNotFoundError('请选择 Blender / Locate Blender')
    exe,src,paint,target=map(Path,(blender,source,path_json,dest))
    worker=Path(__file__).resolve().with_name('paint_blend.py')
    for path in (exe,src,paint,worker):
        if not path.is_file():
            raise FileNotFoundError(path)
    _check(src.suffix.lower()=='.blend' and paint.suffix.lower()=='.json' and
           not src.is_symlink() and not paint.is_symlink(),
           '请选择原始 BLEND 和笔触 JSON','Choose the original BLEND and paint JSON')
    _check(target.suffix.lower()=='.blend' and not target.exists() and not target.is_symlink()
           and target.parent.is_dir(),'请另存到未使用的 .blend 路径','Choose a new .blend path',target)
    _check(0<paint.stat().st_size<=MAX_BYTES,'笔触文件大小超限','Invalid paint file size')
    src=src.resolve()
    paint=paint.resolve()
    fingerprints=[_sha(src),_sha(paint)]
    with tempfile.TemporaryDirectory(prefix='flowline-paint-') as work:
        tmp=Path(work)
        cmd=[str(exe.resolve()),'--background','--offline-mode','--factory-startup','--disable-autoexec',
             '--python-exit-code','3','--python',str(worker),'--','FLOWLINE_PAINT',str(src),str(paint),str(tmp)]
        env=dict(os.environ,TEMP=work,TMP=work,TMPDIR=work,PYTHONDONTWRITEBYTECODE='1')
        log=tmp/'run.log'
        with log.open('wb') as f:
            run=subprocess.run(cmd,cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=600,env=env,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if (tmp/'error.json').is_file():
            raise ValueError(json.loads((tmp/'error.json').read_text('utf8')))
        if run.returncode or not (tmp/'audit.json').is_file() or not (tmp/'Paint.blend').is_file():
            raise RuntimeError('Blender 笔触生成失败 / Blender paint failed · '+
                               log.read_text('utf8',errors='replace')[-1200:])
        audit=json.loads((tmp/'audit.json').read_text('utf8'))
        _check(fingerprints==[_sha(src),_sha(paint)] and audit['sha256']==fingerprints[0],
               '读取期间场地或笔触已变动','Source or paint changed while reading')
        with (tmp/'Paint.blend').open('rb') as f,target.open('xb') as result:
            shutil.copyfileobj(f,result,1024*1024)
    return audit


def _turn(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _area(poly):
    return .5*math.fsum(_turn(poly[0],a,b) for a,b in zip(poly[1:],poly[2:]))


def _surface(original,display):
    """Build a BVH in the mesh's local frame. Avoid large float32 world coordinates."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    world=original.matrix_world
    _check(not original.modifiers and all(world[i][j]==float(i==j) for i in range(3) for j in range(3)),
           '场地含不支持的变换或修改器，请重新导出','Re-export transformed or modified terrain',original.name)
    origin=tuple(world.translation)
    height=0.
    if display:
        dw=display.matrix_world
        _check(original.data==display.data and not display.modifiers and
               all(dw[i][j]==world[i][j] for i in range(3) for j in range(4) if (i,j)!=(2,3)),
               '结果展示面已移动','Misaligned runoff display',original.name)
        height=max(0.,dw[2][3]-origin[2])
    mesh=original.data
    mesh.calc_loop_triangles()
    points=[tuple(v.co) for v in mesh.vertices]
    _check(points and len(mesh.loop_triangles),'来源面为空','Empty terrain',original.name)
    # Keep each overlay near its own local origin. Use Blender's actual
    # representable XY translation, including for projected coordinates.
    centre=tuple(Vector([origin[i]+round((min(p[i] for p in points)+max(p[i] for p in points))/2)
                         for i in (0,1)]+[origin[2]]))
    dx,dy=centre[0]-origin[0],centre[1]-origin[1]
    points=[(x-dx,y-dy,z) for x,y,z in points]
    origin=centre
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,triangles,all_triangles=True)
    # The rendered mesh is float32. Measure in local metres using an allowance
    # for its own quantisation and the proximity query's arithmetic.
    extent=max(max(map(abs,p)) for p in points)
    tolerance=max(2.e-5,extent*4.e-7)
    lift=height+LIFT
    # This XY origin is represented exactly in the Blender object location.
    # Keeping geometry near it preserves resolution for projected site grids.
    location=tuple(Vector((origin[0],origin[1],origin[2]+lift)))
    def residual(p):
        _,_,face,error=tree.find_nearest(p)
        if face is None:return None
        # Blender's float32 nearest-point routine may lose precision on a
        # very slender triangle. Evaluate its XY interpolation in float64.
        a,b,c=(points[i] for i in triangles[face])
        den=_turn(a,b,c)
        if den:
            u=_turn(b,c,p)/den
            v=_turn(c,a,p)/den
            w=_turn(a,b,p)/den
            if min(u,v,w)>=-1.e-12:
                error=min(error,abs(math.fsum((u*a[2],v*b[2],w*c[2],-p[2]))))
        return error
    return origin,location,residual,tolerance


def _fragments(zone,original,display):
    from mathutils import Vector
    origin,location,residual,tol=_surface(original,display)
    key=zone['id']
    vertices=[]
    lookup={}
    faces=[]
    alphas=[]
    areas=[]
    realised=[]
    max_error=0.
    def point(p):
        nonlocal max_error
        local=tuple(Vector(tuple(p[i]-origin[i] for i in range(3))))
        error=residual(local)
        _check(error is not None and error<=tol,'笔触偏离原始地形','Paint is off the source terrain',key)
        max_error=max(max_error,error)
        return local
    for fragment in zone['pieces']:
        _check(isinstance(fragment,dict) and type(fragment.get('alpha')) is int and 1<=fragment['alpha']<=255,
               '笔触透明度必须为 1–255 的整数','Expected alpha from 1 to 255',key)
        xyz=fragment.get('xyz')
        _check(isinstance(xyz,list) and 3<=len(xyz)<=7 and
               all(isinstance(p,list) and len(p)==3 and all(map(_number,p)) for p in xyz) and
               len({tuple(p[:2]) for p in xyz})==len(xyz),
               '笔触多边形坐标无效','Invalid fragment coordinates',key)
        area=_area(xyz)
        _check(area>0 and all(_turn(a,b,p)>=-max(1.e-10,area*1.e-8)
               for a,b in zip(xyz,xyz[1:]+xyz[:1]) for p in xyz),
               '笔触须为逆时针凸多边形','Expected a counterclockwise convex fragment',key)
        point([math.fsum(p[i] for p in xyz)/len(xyz) for i in range(3)])
        face=[]
        for p in xyz:
            v=point(p)
            if v not in lookup:
                lookup[v]=len(vertices)
                vertices.append(v)
            index=lookup[v]
            if not face or face[-1]!=index:face.append(index)
        if len(face)>1 and face[0]==face[-1]:face.pop()
        actual=_area([vertices[i] for i in face])
        _check(len(set(face))==len(face) and actual>0,
               '笔触过细，超过网格精度','Fragment below mesh precision',key)
        faces.append(face)
        areas.append(area)
        alphas.append(fragment['alpha'])
        realised.append(actual)
    total=math.fsum(areas)
    weighted=math.fsum(a*alpha/255 for a,alpha in zip(areas,alphas))
    _check(all(math.isclose(value,zone[k],abs_tol=1.e-5,rel_tol=1.e-7) for value,k in
               [(total,'area_m2'),(weighted,'weighted_m2')]),
           '笔触投影面积与记录不符','Paint plan area mismatch',key)
    detail=dict(id=key,model=zone['model'],pieces=len(faces),vertices=len(vertices),
                area_m2=total,weighted_m2=weighted,mesh_area_m2=math.fsum(realised),
                lift_m=location[2]-origin[2],max_error_m=max_error,alpha_range=[min(alphas),max(alphas)])
    return vertices,faces,alphas,location,detail


def _material(bpy,zone):
    """Cycles uses the exact face alpha, scaled once for a translucent overlay."""
    material=bpy.data.materials.new('FL_DESEAL · '+zone['id'])
    color=(.94,.142,.026,1.)
    material.diffuse_color=color
    material.use_nodes=True
    tree=material.node_tree
    shader=tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=color
    shader.inputs['Roughness'].default_value=.84
    if shader.inputs.get('Specular IOR Level'):
        shader.inputs['Specular IOR Level'].default_value=.14
    attr=tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='FL_ALPHA'
    attr.label='PSD alpha / 255'
    attr.location=(-740,-120)
    factor=tree.nodes.new('ShaderNodeMath')
    factor.operation='MULTIPLY'
    factor.inputs[1].default_value=OPACITY
    factor.label='Opacity / 不透明度'
    factor.location=(-470,-120)
    tree.links.new(attr.outputs['Fac'],factor.inputs[0])
    tree.links.new(factor.outputs[0],shader.inputs['Alpha'])
    if hasattr(material,'surface_render_method'):material.surface_render_method='DITHERED'
    return material


def _run(source,paint,tmp):
    import bpy
    _check(bpy.app.background and not getattr(bpy.app,'online_access',False),
           '请以离线后台模式运行','Offline background Blender required')
    data=_packet(paint,source)
    status=bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=True,use_scripts=False)
    _check('FINISHED' in status and Path(bpy.data.filepath).resolve()==source,
           '未能打开场地模型','Could not load the original design')
    ctx=bpy.context
    scene=ctx.scene
    _check('FLOWLINE_GUIDE' in scene and scene.get('SOURCE_UNITS')=='metres' and
           scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1. and
           COLLECTION not in bpy.data.collections,
           '需要米制、未叠加笔触的原始场地','Choose an original metre-based Flowline design')
    sources={}
    displays={}
    for obj in scene.objects:
        if obj.type!='MESH':continue
        name=obj.get('SOURCE_NAME')
        if obj.get('swmm_zone'):
            _check(name and name not in sources,'来源面缺失或重复','Missing or duplicate source mesh',obj.name)
            sources[name]=obj
        display=obj.get('DISPLAY_COPY_OF')
        if display:
            _check(display not in displays,'展示面重复','Duplicate display surface',display)
            displays[display]=obj
    group=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(group)
    group.color_tag='COLOR_02'
    group['SOURCE_PROJECT']=data['source']
    group['SOURCE_SHA256']=data['files']['Landscape.blend']
    group['PSD_SHA256']=data['digest']
    group['FL_OPACITY']=OPACITY
    group['FL_ROLE']='Display only / 仅展示'
    details=[]
    for zone in data['zones']:
        key=zone['id']
        name=zone['model']
        original=sources.get(name)
        _check(original and original.get('SWMM_ID')==key and original.visible_get() and
               _number(original.get('swmm_imperv')) and abs(original['swmm_imperv']-zone['before'])<=1.e-5,
               '笔触分区与场地不匹配','Paint zone does not match the design',key)
        v,f,alpha,location,detail=_fragments(zone,original,displays.get(name))
        mesh=bpy.data.meshes.new('FL_DESEAL · '+key)
        mesh.from_pydata(v,[],f)
        mesh.update()
        _check(len(mesh.polygons)==len(f) and not mesh.validate(),
               '笔触网格含无效面','Invalid Blender paint mesh',key)
        attr=mesh.attributes.new('FL_ALPHA_255','INT','FACE')
        attr.data.foreach_set('value',alpha)
        norm=mesh.attributes.new('FL_ALPHA','FLOAT','FACE')
        norm.data.foreach_set('value',[x/255 for x in alpha])
        material=_material(bpy,zone)
        mesh.materials.append(material)
        obj=bpy.data.objects.new('FL_DESEAL · '+key,mesh)
        group.objects.link(obj)
        obj.location=location
        obj.color=material.diffuse_color
        obj.visible_shadow=False
        obj['swmm_role']='analysis_overlay'
        obj['FL_ZONE']=key
        obj['FL_MODEL']=name
        obj['FL_LIFT_M']=detail['lift_m']
        obj['FL_SOURCE_Z_M']=original.matrix_world[2][3]
        for k in ('before','after','area_m2','weighted_m2','removed_m2','zone_m2'):
            if k in zone and _number(zone[k]):obj['FL_'+k.upper()]=zone[k]
        detail['object']=obj.name
        details.append(detail)
    guide=bpy.data.texts.new('FL_DESEAL · 笔触说明 / Painted areas')
    guide.write("""FL_DESEAL
在大纲视图切换集合可见性。每个涂画分区是一个独立、可编辑的暖橙色网格。
01 原场地、参数和结果仍为原方案。笔触仅供展示，不会作为汇水面导入。
笔触沿世界 Z 轴高出 03 结果层 0.03 米。隐藏 03 并将笔触对象的 Z 位置改为
FL_SOURCE_Z_M 可还原原始高程。FL_LIFT_M 记录总显示偏移量。面积按水平投影计算。
实体模式显示纯色轮廓。材质预览和渲染中，不透明度为 PSD 原始 alpha / 255 × 0.82。
面属性 FL_ALPHA_255 保留原值，FL_ALPHA 为归一化值。可在各区材质的乘法节点调节显示。

Toggle FL_DESEAL in the Outliner. Orange meshes are independently editable by zone.
The source terrain, model parameters and results remain unchanged. This display layer
is excluded from catchment export. Its vertices follow the original terrain. For display,
each object is 0.03 m above layer 03. Hide 03 and set the object Z location to
FL_SOURCE_Z_M for the original elevation. FL_LIFT_M stores the total visual offset.
Areas are horizontal projections. Solid view shows opaque footprints. Material preview
and rendering use PSD alpha / 255 × 0.82. The FL_ALPHA_255 face attribute preserves
the original samples. FL_ALPHA holds their normalized values. Adjust the multiplier
in each material to change opacity without editing the source samples.
""")
    ctx.view_layer.update()
    target=tmp/'Paint.blend'
    _check(not target.exists(),'目标文件已存在','Output exists')
    def neutral_browser_defaults(bpy):
        count=0
        for screen in bpy.data.screens:
            for area in screen.areas:
                for space in area.spaces:
                    if space.type!='FILE_BROWSER':continue
                    params=space.params
                    if params is None:continue
                    # RNA terminates strings but does not clear unused bytes. A
                    # single short assignment leaves the rest of the old path
                    # inside the saved DNA block. Move the terminator downward
                    # over both buffers in generated Blender 5.3 scenes.
                    for n in range(1281,1,-1):params.directory=b'/'*n
                    for n in range(255,-1,-1):params.filename='.'*n
                    if params.directory!=b'//' or params.filename!='':
                        raise RuntimeError('File browser default was not neutralized')
                    count+=1
        return count
    
    neutral_browser_defaults(bpy)
    status=bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True,relative_remap=False,compress=True)
    _check('FINISHED' in status and target.is_file(),'无法另存场景','Could not save the new scene')
    audit=dict(blender=bpy.app.version_string,online=bpy.app.online_access,collection=COLLECTION,
               sha256=data['files']['Landscape.blend'].lower(),zones=len(details),opacity=OPACITY,
               pieces=sum(s['pieces'] for s in details),area_m2=math.fsum(s['area_m2'] for s in details),
               weighted_m2=math.fsum(s['weighted_m2'] for s in details),details=details)
    (tmp/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,allow_nan=False),'utf8')


if __name__=='__main__' and sys.argv[-5:-3]==['--','FLOWLINE_PAINT']:
    source,paint,tmp=map(Path,sys.argv[-3:])
    try:
        _run(source,paint,tmp)
    except Exception as exc:
        (tmp/'error.json').write_text(json.dumps(str(exc),ensure_ascii=False),'utf8')
        raise
