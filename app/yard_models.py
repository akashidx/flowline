"""A self-contained plan exercise with a sloping metric base and one editable rectangle.

No instructions, executables or Python paths are taken from a student's file.
Blender imports only its own bpy and stdlib. SketchUp runs in its own process.
"""
from pathlib import Path
import hashlib,json,math,mmap,os,re,secrets,stat,subprocess,sys

SCHEMA='Flowline.yard/1'
GARDEN='SWMM_YARD'
GREEN='BASE_GREEN'
PAVED='BASE_PAVING'
GUIDE='YARD_GUIDES'
AREAS=(10,20,40,60,80)
LIFT=.12
EPS=.00005
SIZE=16384
LIMIT=32*1024**2
PREFIX='FLYARD::'
MISSING='需要本机 Blender 或 SketchUp 桌面版 / Local Blender or SketchUp Desktop is required'
STRUCTURE='请保留两块原地表和一个可见的 SWMM_YARD 面 / Keep both site surfaces and one visible SWMM_YARD face'
BASE='场地范围、高程或坡向已改动，请只编辑 SWMM_YARD / Base extent, elevation or slope changed. Edit SWMM_YARD only'
FORM='花园须为东西向宽、南北向长的四角矩形，不能旋转或剪切 / Keep one axis-aligned four-corner rectangle without rotation or shear'
WIDTH='宽度须为 1、2、4、6 或 8 m，对应 10、20、40、60 或 80 m² / Choose width 1, 2, 4, 6 or 8 m for 10, 20, 40, 60 or 80 m²'
INSIDE='请将整个雨水花园置于铺装内，X 为 5–25 m，Y 为 0–20 m / Keep the garden inside the paving at X 5–25 m and Y 0–20 m'
SOURCE='请选择本课另存的院子模型 / Choose a copy of this lesson’s original yard model'
NOTRANSFORM='不支持镜像、实例、父子关系、动画或修改器 / Mirrors, instances, parenting, animation and modifiers are unsupported'
VERSION='模型格式不受支持或比本机版本更新 / Unsupported or newer model format'
PALETTE={
    'Planting':'a3bc90','Paving':'e6dfcf','Rain garden':'238e83',
    'Ink':'34545a','Copper':'d07239','Mortar':'c6bda9','Paper':'fffcf1',
    'Moss':'79a072','Pine':'426d54','Pear':'b8c87f','Sage':'608d64',
    'Shade':'819f78','Water':'3989a8','Edge':'9c9b83'
}

class Invalid(ValueError):
    pass

def _check(ok,msg):
    if not ok:raise Invalid(msg)

def _sha(path):
    with path.open('rb')as fp:
        h=hashlib.sha256()
        for chunk in iter(lambda:fp.read(1048576),b''):h.update(chunk)
        return h.hexdigest()

def _number(v):
    return type(v) in (int,float) and abs(v)<100000 and math.isfinite(v)

def _data(d):
    _check(isinstance(d,dict),SOURCE)
    a,x,y=d.get('area'),d.get('x',6),d.get('y',2)
    _check(_number(a) and a in AREAS,WIDTH)
    _check(_number(x) and _number(y) and 5<=x<=25-a/10 and 0<=y<=10,INSIDE)
    return dict(area=int(a),x=round(float(x),5),y=round(float(y),5),width=int(a)//10,length=10)

def _loop(x,y,w,h,z=0):
    return [(a,b,z+.01*b) for a,b in ((x,y),(x+w,y),(x+w,y+h),(x,y+h))]

def _parts(d):
    return {GREEN:(_loop(0,0,5,20),'Planting'),PAVED:(_loop(5,0,20,20),'Paving'),
            GARDEN:(_loop(d['x'],d['y'],d['width'],10,LIFT),'Rain garden')}

def _attrs(part):
    return dict(schema=SCHEMA,part=part,units='m',role='analysis_overlay'if part in (GARDEN,GUIDE)else'yard_base')

def _measure(parts):
    """Reconstruct from world coordinates, never from a saved area or material name."""
    _check(set(parts)=={GREEN,PAVED,GARDEN},STRUCTURE)
    for name,pts in parts.items():
        _check(len(pts)==4 and all(len(v)==3 and all(_number(n)for n in v) for v in pts),STRUCTURE)
        if name!=GARDEN:
            expected=_parts(_data({'area':10}))[name][0]
            _check(any(all(math.dist(q,expected[(j+i)%4])<=EPS for i,q in enumerate(pts))for j in range(4)),BASE)
    pts=parts[GARDEN]
    x=min(p[0]for p in pts);y=min(p[1]for p in pts)
    w=max(p[0]for p in pts)-x;h=max(p[1]for p in pts)-y
    corners=_loop(x,y,w,h)
    _check(w>EPS and h>EPS and any(all(math.dist(v[:2],corners[(i+j)%4][:2])<=EPS
           for i,v in enumerate(pts)) for j in range(4)),FORM)
    _check(abs(h-10)<=EPS,'南北长度须为 10 m，只调整东西宽度 / Keep the north–south length at 10 m. Change the east–west width only')
    area=min(AREAS,key=lambda a:abs(a/10-w))
    _check(abs(area/10-w)<=EPS,WIDTH)
    _check(x>=5-EPS and y>=-EPS and x+w<=25+EPS and y+h<=20+EPS,INSIDE)
    heights=[p[2]-.01*p[1] for p in pts]
    _check(max(heights)-min(heights)<=EPS,
           '请保留花园的 1% 南向坡面 / Keep the 1% south-facing slope of the garden face')
    return _data(dict(area=area,x=max(5,min(x,25-area/10)),y=max(0,min(y,10))))

def _rgb(name):
    return tuple(bytes.fromhex(PALETTE[name]))

def _guides():
    """A removable graphic group. Never measured, never a second garden footprint."""
    result=[]
    def face(shade,points,z=.018):
        result.append((shade,[(x,y,.01*y+z)for x,y in points]))
    def line(a,b,shade='Ink',w=.044,z=.04):
        dx=b[0]-a[0];dy=b[1]-a[1]
        factor=w/(2*math.hypot(dx,dy))
        u,v=-dy*factor,dx*factor
        face(shade,[(a[0]-u,a[1]-v),(b[0]-u,b[1]-v),(b[0]+u,b[1]+v),(a[0]+u,a[1]+v)],z)
    def disc(x,y,size,shade,h,steps=9):
        face(shade,[(x+size*math.cos(2*math.pi*i/steps),y+size*math.sin(2*math.pi*i/steps))
                    for i in range(steps)],h)
    # Fine paving joints. The garden face is raised enough to remain visible even after a full northward move.
    for x in range(6,25):line((x,0),(x,20),'Mortar',.014,.005)
    for y in range(1,20):line((5,y),(25,y),'Mortar',.014,.006)
    line((5,0),(5,20),'Edge',.09,.012)
    # A planted western edge. No canopy crosses the edge of the editable region.
    for i,(x,y,size)in enumerate([(2.2,2.3,1.49),(3.45,5.1,.94),(1.82,8.1,1.54),
                                    (3.1,11.8,1.55),(1.52,15.3,.97),(2.92,17.75,1.58)]):
        disc(x+.09,y-.17,size*1.08,'Shade',.024,13)
        disc(x,y,size,'Pine',.14,11)
        for k in range(7):
            t=k*math.pi*2/7+i*.8
            disc(x+.52*size*math.cos(t),y+.52*size*math.sin(t),.48*size,
                 ['Moss','Sage','Pear','Sage'][((k+i)%7)%4],.15+k*.012)
        disc(x-.16*size,y+.03*size,size*.49,'Moss',.25,11)
        for k in range(5):
            t=k*math.pi*2/5+i
            line((x,y),(x+.7*size*math.cos(t),y+.7*size*math.sin(t)),'Pine',.03,.265+k*.005)
        disc(x,y,.09,'Paper',.30)
    for i in range(21):
        x=.44 if i%2 else 4.62
        y=.48+i*.95
        disc(x,y,.24,'Sage',.032,8)
        disc(x-.08,y+.04,.14,'Pear',.043,7)
    # Dimension lines, north arrow, 1% slope arrow and the southern outlet. Vector lettering needs no font.
    line((0,20.85),(25,20.85),'Ink',.034)
    line((-1,0),(-1,20),'Ink',.034)
    for x in (0,5,25):line((x,20.4),(x,21.2),'Ink',.05,.048)
    for y in (0,20):line((-1.38,y),(-.46,y),'Ink',.05,.048)
    line((26.18,16.5),(26.18,18.9),'Ink',.065)
    face('Ink',[(25.75,17.85),(26.18,19.38),(26.18,18.46)],.06)
    face('Copper',[(26.18,18.46),(26.18,19.38),(26.61,17.85)],.06)
    line((26.18,11.45),(26.18,8.8),'Water',.08)
    face('Water',[(25.83,9.03),(26.18,8.33),(26.53,9.03)],.06)
    disc(12.5,0,.33,'Ink',.043,16)
    disc(12.5,0,.21,'Copper',.052,16)
    face('Water',[(12.1,-.56),(12.5,-1.28),(12.9,-.56)],.06)
    letters={'2':[(0,.86),(.13,1),(.52,1),(.65,.86),(.65,.65),(0,0),(.65,0)],
             '0':[(0,.14),(0,.86),(.14,1),(.5,1),(.65,.86),(.65,.14),(.51,0),(.14,0),(0,.14)],
             '5':[(.65,1),(0,1),(0,.55),(.52,.55),(.65,.44),(.65,.12),(.54,0),(0,0)],
             '1':[(0,.78),(.29,1),(.29,0)],'N':[(0,0),(0,1),(.66,0),(.66,1)],
             'm':[(0,0),(0,.63),(.28,.63),(.32,.57),(.32,0),(.32,.55),(.41,.63),(.63,.63),(.69,.54),(.69,0)]}
    def text(x,y,s,vertical=False):
        for i,c in enumerate(s):
            coords=[(x-b*.69,y+(i*.97+a)*.69)if vertical else(x+(i*.97+a)*.69,y+b*.69)for a,b in letters[c]]
            for j,(a,b)in enumerate(zip(coords,coords[1:])):line(a,b,'Ink',.075,.055+j*.002)
    text(11.6,21.24,'25m');text(-1.38,9.13,'20m',True);text(25.96,19.85,'N')
    text(25.55,11.81,'1')
    disc(26.22,12.34,.09,'Ink',.064,8);disc(26.65,11.91,.09,'Ink',.064,8)
    line((26.17,11.8),(26.72,12.49),'Ink',.066,.061)
    return result

def _blend_create(bpy,path,d):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx=bpy.context;scene=ctx.scene
    scene.name='Flowline Yard'
    scene['FL_YARD']=SCHEMA
    scene['Instructions']='Only edit SWMM_YARD. Move XY or resize X to 1/2/4/6/8 m. Do not rotate or resize Y.'
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='METERS'
    scene.unit_settings.scale_length=1
    scene.render.filepath='//'
    scene.render.use_stamp_filename=False
    scene.view_settings.view_transform='Standard'
    mats={}
    for key in PALETTE:
        mat=bpy.data.materials.new(key)
        rgb=[n/255 for n in _rgb(key)]
        mat.diffuse_color=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]+[1]
        mat.roughness=.81
        mats[key]=mat
    def mesh(name,items):
        vs=[];fs=[];ids=[]
        ox,oy,oz=(d['x'],d['y'],.01*d['y']+LIFT)if name==GARDEN else(0,0,0)
        for color,poly in items:
            ids.append(list(mats).index(color))
            fs.append(tuple(range(len(vs),len(vs)+len(poly))))
            vs.extend((x-ox,y-oy,z-oz)for x,y,z in poly)
        data=bpy.data.meshes.new(name);data.from_pydata(vs,[],fs);data.update()
        obj=bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        obj.location=(ox,oy,oz)
        for mat in mats.values():data.materials.append(mat)
        for poly,idx in zip(data.polygons,ids):poly.material_index=idx
        for k,v in _attrs(name).items():obj[k]=v
        obj.hide_select=name!=GARDEN
        if name in (GREEN,PAVED):
            obj['swmm_zone']=True
            obj['swmm_imperv']=0. if name==GREEN else 100.
        if name==GARDEN:
            obj.show_wire=True;obj.lock_rotation[0]=obj.lock_rotation[1]=obj.lock_rotation[2]=True
            obj.lock_scale[1]=obj.lock_scale[2]=True
            obj['Guide']='Origin at SW corner. Set Dimensions X, or move X/Y. No rotation.'
            obj.select_set(True)
            ctx.view_layer.objects.active=obj
    for name,(points,mat)in _parts(d).items():mesh(name,[(mat,points)])
    mesh(GUIDE,_guides())
    for screen in bpy.data.screens:
        for area in screen.areas:
            for sp in area.spaces:
                if sp.type=='FILE_BROWSER'and sp.params:
                    # Also clear the unused tail of the FileSelectParams buffers.
                    for n in range(1281,1,-1):sp.params.directory=b'/'*n
                    for n in range(255,-1,-1):sp.params.filename='.'*n
                if sp.type=='VIEW_3D':
                    sp.shading.type='SOLID';sp.shading.light='FLAT';sp.shading.color_type='MATERIAL'
                    sp.shading.background_type='VIEWPORT';sp.shading.background_color=(.81,.85,.81)
                    sp.overlay.show_overlays=True
                    for flag in ('show_floor','show_ortho_grid','show_axis_x','show_axis_y','show_cursor','show_extras'):
                        setattr(sp.overlay,flag,False)
                    sp.overlay.show_outline_selected=True
                    sp.show_region_ui=True
                    r=sp.region_3d
                    if r:
                        r.view_perspective='ORTHO'
                        r.view_rotation=(1.,0.,0.,0.)
                        r.view_location=(12.5,10.3,0.)
                        r.view_distance=27.7
    ctx.view_layer.update()
    ctx.preferences.filepaths.save_version=0
    _check(not os.path.lexists(path),'另存至空目录 / Choose a fresh folder')
    status=bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,compress=True,relative_remap=False)
    _check('FINISHED'in status,'Blender 另存失败 / Blender save failed')

def _blend_read(bpy,path):
    status=bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    _check('FINISHED'in status and Path(bpy.data.filepath).resolve()==path,VERSION)
    ctx=bpy.context;s=ctx.scene
    _check(s.get('FL_YARD')==SCHEMA and len(bpy.data.scenes)==len(s.view_layers)==1 and
           not s.animation_data and not s.collection.children and
           s.unit_settings.system=='METRIC' and s.unit_settings.scale_length==1 and
           not bpy.data.libraries and not bpy.data.texts and not bpy.utils.blend_paths(absolute=False),
           '仅接受本课独立米制院子副本，不支持外链和脚本 / Use a standalone metric yard copy without links or scripts')
    ctx.view_layer.update()
    parts={}
    for o in s.objects:
        name=o.name
        _check(name in (PAVED,GREEN,GARDEN,GUIDE) and all(o.get(k)==v for k,v in _attrs(name).items()),SOURCE)
        _check(o.type=='MESH'and not o.library and not o.data.library and o.instance_type=='NONE'and
               not o.is_instancer and not o.parent and not o.modifiers and not o.animation_data and
               not o.data.animation_data and not o.constraints and not o.data.shape_keys and o.data.users==1 and
               o.matrix_world.to_3x3().determinant()>0,NOTRANSFORM)
        if name==GUIDE:continue
        mesh=o.data
        _check(o.mode=='OBJECT'and o.visible_get() and not o.hide_render and len(mesh.polygons)==1 and
               len(mesh.vertices)==len(mesh.edges)==len(mesh.polygons[0].vertices)==4 and
               not any(item.hide for items in (mesh.polygons,mesh.edges,mesh.vertices)for item in items),
               '回读前请退出编辑模式并保留可见四角单面 / Exit Edit Mode and keep each visible four-corner face intact')
        parts[name]=[tuple(o.matrix_world@mesh.vertices[i].co)for i in mesh.polygons[0].vertices]
    return _measure(parts)

def _blend_worker(op,path,raw):
    import bpy
    _check(bpy.app.background and not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute,
           '需要离线后台并禁止自动脚本 / Use offline background mode with script execution disabled')
    _check(path.suffix.lower()=='.blend'and op in ('read','create'),SOURCE)
    if op=='create':_blend_create(bpy,path,_data(json.loads(raw)))
    else:_check(_sha(path)==raw,SOURCE)
    return _blend_read(bpy,path)

def _skp_setup(api):
    from skp import P,Ref,Bool,D,ptr
    import ctypes as ct
    # An orthographic plan looking down the global Z axis. SketchUp stores inches.
    camera=api.ref('ModelGetCamera',api.model)
    api.call('CameraSetOrientation',camera,ptr(P(12.5/.0254,10.3/.0254,45/.0254)),
             ptr(P(12.5/.0254,10.3/.0254,0)),ptr(P(0,1,0)))
    api.call('CameraSetPerspective',camera,Bool(False))
    api.call('CameraSetOrthographicFrustumHeight',camera,D(27/.0254))
    manager=api.ref('ModelGetOptionsManager',api.model)
    provider=api.ref('OptionsManagerGetOptionsProviderByName',manager,b'UnitsOptions')
    value=api.ref('TypedValueCreate')
    try:
        for field,val in [(b'LengthFormat',0),(b'LengthUnit',4),(b'LengthPrecision',3)]:
            api.call('TypedValueSetInt32',value,ct.c_int32(val))
            api.call('OptionsProviderSetValue',provider,field,value)
    finally:api.call('TypedValueRelease',ptr(value))

def _skp_create(api,path,d):
    import skp_return as su
    from skp import P,Ref,Size,Bool,ptr,T
    api.call('ModelCreate',ptr(api.model))
    _skp_setup(api)
    scope=api.ref('ModelGetEntities',api.model)
    mats={k:su._new_material(api,k,_rgb(k))for k in PALETTE}
    def group(name,items):
        obj=su._group(api,scope,name)
        su._put(api,obj,_attrs(name))
        entities=api.ref('GroupGetEntities',obj)
        ox,oy,oz=(d['x'],d['y'],.01*d['y']+LIFT)if name==GARDEN else(0,0,0)
        if name==GARDEN:
            t=T(1,0,0,0,0,1,0,0,0,0,1,0,ox/.0254,oy/.0254,oz/.0254,1)
            api.call('GroupSetTransform',obj,ptr(t))
        faces=[]
        for key,pts in items:
            vv=(P*len(pts))(*(P((x-ox)/.0254,(y-oy)/.0254,(z-oz)/.0254)for x,y,z in pts))
            face=Ref()
            api.call('FaceCreateSimple',ptr(face),vv,Size(len(vv)))
            for side in ('Front','Back'):api.call('FaceSet'+side+'Material',face,mats[key])
            faces.append(face)
        api.call('EntitiesAddFaces',entities,Size(len(faces)),(Ref*len(faces))(*faces))
        if name==GUIDE:
            for edge in su._entities(api,entities,'Edges'):
                api.call('DrawingElementSetHidden',su._cast(api,'EdgeToDrawingElement',edge),Bool(True))
        if name!=GARDEN:
            inst=su._cast(api,'GroupToComponentInstance',obj)
            api.call('ComponentInstanceSetLocked',inst,Bool(True))
    for name,(points,mat)in _parts(d).items():group(name,[(mat,points)])
    group(GUIDE,_guides())
    _check(not os.path.lexists(path),'另存至空目录 / Choose a fresh folder')
    api.call('ModelSaveToFile',api.model,str(path).encode('utf8'))
    su._release(api)

def _skp_read(api,path):
    import skp_return as su
    from skp import Ref,P,Size,ptr,T,Bool,world
    import ctypes as ct
    data=path.read_bytes()
    status=ct.c_int()
    _check(hasattr(api.lib,'SUModelCreateFromBufferWithStatus'),VERSION)
    api.call('ModelCreateFromBufferWithStatus',ptr(api.model),data,Size(len(data)),ptr(status))
    _check(status.value==0,VERSION)
    root=api.ref('ModelGetEntities',api.model)
    def empty(scope,kinds):
        for k in kinds:
            n=Size()
            api.call('EntitiesGetNum'+k,scope,*((Bool(False),)if k=='Edges'else()),ptr(n))
            _check(n.value==0,STRUCTURE)
    empty(root,('Faces','Edges','Instances','Images','SectionPlanes'))
    items=su._entities(api,root,'Groups');parts={};seen=set()
    _check(len(items)in (3,4),STRUCTURE)
    for group in items:
        name=api.string('GroupGetName',group)
        _check(name in (GREEN,PAVED,GARDEN,GUIDE)and name not in seen,SOURCE)
        seen.add(name)
        dictionary=api._instance_dictionary(group,'Group')
        _check(dictionary and all(su._get(api,dictionary,k)==v for k,v in _attrs(name).items()),SOURCE)
        t=T();api.call('GroupGetTransform',group,ptr(t))
        _check(all(math.isfinite(v)for v in t)and not(t[3]or t[7]or t[11])and t[15]>0 and not su._mirrored(t),NOTRANSFORM)
        det=t[0]*(t[5]*t[10]-t[9]*t[6])-t[4]*(t[1]*t[10]-t[9]*t[2])+t[8]*(t[1]*t[6]-t[5]*t[2])
        _check(math.isfinite(det) and det>0,NOTRANSFORM)
        entities=api.ref('GroupGetEntities',group)
        empty(entities,('Groups','Instances','Images','SectionPlanes'))
        if name==GUIDE:continue
        faces=su._entities(api,entities,'Faces')
        _check(len(faces)==1 and len(su._entities(api,entities,'Edges'))==4,STRUCTURE)
        face=faces[0]
        _check(all(su._layer_state(api,su._cast(api,k+'ToDrawingElement',v))[1]
                   for k,v in [('Group',group),('Face',face)]),STRUCTURE)
        n=Size();api.call('FaceGetNumInnerLoops',face,ptr(n))
        _check(not n.value,STRUCTURE)
        loop=api.ref('FaceGetOuterLoop',face)
        api.call('LoopGetNumVertices',loop,ptr(n))
        _check(n.value==4,FORM)
        buf=(Ref*4)()
        api.call('LoopGetVertices',loop,Size(4),buf,ptr(n))
        _check(n.value==4,FORM)
        coords=[]
        for v in buf:
            pt=P();api.call('VertexGetPosition',Ref(v),ptr(pt))
            coords.append(world(pt,t))
        parts[name]=coords
    return _measure(parts)

def _tool(value,kind):
    is_skp=kind=='.skp'
    missing=('没有找到本机 SketchUp 桌面安装，请选择其安装目录下的 SketchUp.exe / Locate a local SketchUp Desktop installation'
             if is_skp else '请先指定本机 Blender 的 blender.exe / Locate local blender.exe')
    _check(isinstance(value,(Path,str))and value,missing)
    p=Path(value)
    _check(p.is_absolute()and not str(p).startswith(('\\\\','//'))and p.is_file()and not p.is_symlink(),missing)
    p=p.resolve(strict=True)
    _check(p.name.casefold()==('sketchupapi.dll'if is_skp else 'blender.exe') and
           not str(p).startswith(('\\\\','//')),missing)
    if os.name=='nt':
        import ctypes
        _check(ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor))==3,missing)
    if is_skp:
        for name in ('SketchUp.exe','LayOutAPI.dll'):
            item=p.with_name(name)
            _check(item.is_file() and not item.is_symlink()and item.resolve().parent==p.parent,missing)
    return p

def _safe_path(path,op,kind):
    _check(path.is_absolute() and path.suffix.lower()==kind and not path.is_symlink() and
           path.parent.is_dir() and path.parent.resolve()==path.parent,SOURCE)
    if op=='create':
        _check(path.name.lower()=='yard'+kind and not os.path.lexists(path),
               '该目录已有院子模型，请选择新目录 / Yard model already exists. Use a new folder')
    else:
        _check(op=='read'and path.is_file() and not (getattr(path.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT)
               and 0<path.stat().st_size<=LIMIT,'请选择小于 32 MiB 的院子模型副本 / Choose a yard copy up to 32 MiB')

def _run_skp(dll,path,op,payload):
    import skp
    api=skp.API(_tool(dll,'.skp'))
    try:
        _safe_path(path,op,'.skp')
        if op=='create':_skp_create(api,path,_data(payload))
        else:_check(_sha(path)==payload,SOURCE)
        return _skp_read(api,path)
    finally:api.close()

FAIL='未能打开或核验院子模型。请保留原图层和单一 SWMM_YARD 矩形 / Cannot verify yard. Keep its original groups and one SWMM_YARD rectangle'

def worker(args):
    """--yard-skp op dll target channel. Named shared memory works with a windowless Python host."""
    op,dll,target,channel=args
    if os.name!='nt'or not re.fullmatch('FlowYard_[0-9a-f]{48}',channel):return 2
    with mmap.mmap(-1,SIZE,tagname=channel)as mm:
        try:
            request=json.loads(mm[:].split(b'\0',1)[0])
            _check(request['op']==op and request['path']==target and request['dll']==dll,SOURCE)
            answer={'data':_run_skp(dll,Path(target),op,request['payload'])}
        except Invalid as e:answer={'error':str(e)}
        except Exception:answer={'error':FAIL}
        data=json.dumps(answer,allow_nan=False).encode('ascii')
        mm[:len(data)+1]=data+b'\0'
    return 0

def _subprocess(cmd,cwd,env):
    try:
        result=subprocess.run(cmd,cwd=str(cwd),stdin=subprocess.DEVNULL,env=env,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except (subprocess.SubprocessError,OSError):
        raise Invalid('三维程序启动失败或超过时限 / Local modelling tool unavailable or timed out')from None
    _check(result.returncode==0,FAIL)
    return result.stdout.decode('utf8','replace')

def _invoke(kind,tool,path,op,data=None):
    exe=_tool(tool,kind)
    _safe_path(path,op,kind)
    payload=_sha(path)if op=='read'else _data(data)
    script=Path(__file__).resolve().with_name('yard_models.py')
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    if kind=='.blend':
        _check(script.is_file(),'缺少院子脚本 / Missing yard worker')
        raw=payload if op=='read'else json.dumps(payload,separators=(',',':'))
        cmd=[str(exe),'--background','--offline-mode','--factory-startup','--disable-autoexec','--python-exit-code','3',
             '--python',str(script),'--','FLOWLINE_YARD',op,str(path),raw]
        lines=[s[len(PREFIX):]for s in _subprocess(cmd,exe.parent,env).splitlines()if s.startswith(PREFIX)]
        _check(len(lines)==1,FAIL)
        result=json.loads(lines[0])
    else:
        _check(os.name=='nt',MISSING)
        channel='FlowYard_'+secrets.token_hex(24)
        cmd=[sys.executable]
        if not getattr(sys,'frozen',False):
            import skp
            env['PYTHONPATH']=str(Path(skp.__file__).resolve().parent)
            cmd.extend(['-B',str(script)])
        cmd.extend(['--yard-skp',op,str(exe),str(path),channel])
        with mmap.mmap(-1,SIZE,tagname=channel)as mm:
            req=json.dumps(dict(op=op,path=str(path),dll=str(exe),payload=payload),allow_nan=False).encode('ascii')
            _check(len(req)<SIZE,SOURCE)
            mm[:len(req)+1]=req+b'\0'
            _subprocess(cmd,exe.parent,env)
            result=json.loads(mm[:].split(b'\0',1)[0])
    if 'error'in result:raise Invalid(result['error'])
    _check('data'in result and result['data']==_data(result['data']),FAIL)
    if op=='read':_check(_sha(path)==payload,'读取时文件已变动 / File changed during read')
    else:
        d=result['data']
        _check(payload['area']==d['area']and abs(payload['x']-d['x'])<=EPS and abs(payload['y']-d['y'])<=EPS,FAIL)
    return result['data']

def create(root:Path,data:dict,blender=None,skp=None)->dict:
    """Use only explicitly configured desktop tools. Do not overwrite any existing model."""
    _check(blender or skp,MISSING)
    d=_data(data)
    folder=Path(root).resolve()
    pairs=[(ext,tool,folder/('Yard'+ext))for ext,tool in (('.blend',blender),('.skp',skp))if tool]
    for ext,tool,path in pairs:
        _tool(tool,ext);_safe_path(path,'create',ext)
    files={}
    for ext,tool,path in pairs:
        _invoke(ext,tool,path,'create',d)
        files[path.name]=_sha(path)
    return dict(d,files=files)

def read(path:Path,blender=None,skp=None)->dict:
    """Recover metric XY, not a new hydrological result. No project, script or SDK paths come from the file."""
    p=Path(path).absolute();kind=p.suffix.lower()
    _check(kind in ('.skp','.blend'),SOURCE)
    engine=skp if kind=='.skp'else blender
    return dict(_invoke(kind,engine,p,'read'),format=kind[1:])

if __name__=='__main__':
    if len(sys.argv)==6 and sys.argv[1]=='--yard-skp':
        sys.exit(worker(sys.argv[2:]))
    if '--'in sys.argv:
        marker,op,target,raw=sys.argv[sys.argv.index('--')+1:]
        if marker=='FLOWLINE_YARD':
            try:
                path=Path(target)
                _safe_path(path,op,'.blend')
                answer=dict(data=_blend_worker(op,path,raw))
            except Invalid as e:answer=dict(error=str(e))
            except Exception:answer=dict(error=FAIL)
            print(PREFIX+json.dumps(answer,allow_nan=False),flush=True)
