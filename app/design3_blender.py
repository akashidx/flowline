"""Blender 5.x background worker. Receives a local, validated JSON packet only."""
from pathlib import Path
from math import cos, sin, radians, pi, hypot, atan2
import os
import json
import math
import sys
import random

import bpy
import bmesh
from mathutils import Vector

assert bpy.app.background, 'Run in a dedicated Blender background process.'
if getattr(bpy.app, 'online_access', False):
    raise RuntimeError('Use --offline-mode for this worker.')
WORK=Path(sys.argv[-1]).resolve()
DATA=json.loads((WORK/'scene.json').read_text(encoding='utf8'))
zones=DATA['zones']
LAND=DATA.get('style')=='landscape'
bpy.ops.wm.read_factory_settings(use_empty=True)
fonts=Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'
regular=fonts/'msyh.ttc'
bold_file=fonts/'msyhbd.ttc'
zh=DATA.get('lang','zh')=='zh' and regular.is_file()
def local(chinese,english):
    return chinese if zh else english
body_face=bpy.data.fonts.load(str(regular)) if regular.is_file() else None
bold_face=bpy.data.fonts.load(str(bold_file)) if bold_file.is_file() else body_face
scene=bpy.context.scene
scene.name='Flowline | '+DATA['title']
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.
scene.unit_settings.length_unit='METERS'
scene.render.engine='CYCLES'
scene.render.resolution_x=DATA['resolution']
scene.render.resolution_y=int(DATA['resolution']*.655)
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.image_settings.color_depth='8'
scene.render.film_transparent=False
scene.render.dither_intensity=0.
scene.cycles.samples=DATA['samples']
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=1
scene.cycles.seed=27
scene.view_settings.view_transform='Standard'
scene.view_settings.look='None'
scene.world=bpy.data.worlds.new('Soft gallery light')
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.84,.917,1.,1.)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
if LAND:
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(1.,.97,.89,1.)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.54
scene.frame_start=1
scene.frame_end=1+len(DATA['timing'])
scene.render.fps=8
scene.timeline_markers.new('LOCAL PEAKS',frame=1)
for i,t in enumerate(DATA['timing'],2):
    scene.timeline_markers.new(t[11:19],frame=i)
scene['FLOW_UNITS']=DATA['flow']
scene['SWMM_TIME']=json.dumps(DATA['timing'])
scene['PRESENTATION']=DATA.get('style','engineering')
scene['SOURCE_UNITS']='metres'
scene['FLOWLINE_GUIDE']='Frame 1: local maximum. Frame 2+: report times. Terrain and true pipe inverts retain engineering coordinates.'
scene['SYMBOL_NOTE']='Rain-garden locations, planting, plinths and enlarged routing marks are graphic annotations.'
guide=bpy.data.texts.new('Flowline  ·  使用说明 READ ME')
guide.write('''FLOWLINE    /    3D

01    可编辑原始场地，世界坐标以米为单位。仅这些对象带 swmm_zone 标记。
03    结果色带。第 1 帧为各自峰值，第 2 帧起展示同时刻结果。标签固定为各分区峰值。
04    管道中心线含管底偏移；圆管采用真实直径。开启眼睛图标显示，再隐藏 01、02、03 和 05 检查高程。
05    放大的排水符号，仅供展示。箭头沿 INP 定义的起点至终点绘制。
06 / 13 / 14    雨水花园、植被和剖面为设计意向示意，无实测定位。
07 / 08 / 12    相机标记、图例与文字轮廓。双击同名 PSD 内的文字图层可编辑文字。
场地回传前请保留原始对象名，确认场地可见。修改几何后需重新计算并更新展示图层。

01    Source meshes, world coordinates in metres. Only these objects carry swmm_zone.
03    Runoff display. Frame 1 shows local maxima, later frames synchronized samples. Labels stay at the local peaks.
04    Physical pipe centre lines include invert offsets and circular radii. Enable the eye icon and hide 01, 02, 03 and 05 to inspect elevations.
05    Enlarged network symbols. Arrows indicate the declared INP start and end nodes.
06 / 13 / 14    Illustrative facilities, vegetation and section detail. Positions are not surveyed.
07 / 08 / 12    Camera badges, keys and outlined type. Edit type in the accompanying native-text PSD when exported.
Preserve source names and keep source meshes visible before re-import. Rerun calculations and rebuild display geometry after edits.
''')

def group(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

surface=group('01   Source surfaces   /   metres')
base=group('02   Cutaway edges   /   schematic')
results=group('03   Runoff colours   /   toggle')
engineering=group('04   SWMM pipes   /   actual inverts')
network=group('05   Network symbols   /   enlarged')
beds=group('06   Rain garden symbols   /   schematic')
tags=group('07   Catchment labels')
layout=group('08   Titles & key')
floor=group('09   Matte background')
studio=group('10   Camera & light')
relief=group('11   Topographic contours')
lettering=group('12   Camera lettering   /   outlines')
planting=group('13   Planting concept   /   unverified positions')
cutmodel=group('14   Rain garden section   /   schematic')
all_groups=[surface,base,results,engineering,network,beds,tags,layout,floor,relief,lettering,planting,cutmodel]
type_rows=[]

def rgb(hexcode):
    values=[int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
    return [q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4 for q in values]+[1.]

def mat(name, shade, emission=False):
    color=rgb(shade) if isinstance(shade,str) else shade
    value=bpy.data.materials.new(name)
    value.diffuse_color=color
    value.use_nodes=True
    tree=value.node_tree
    if emission:
        node=tree.nodes.new('ShaderNodeEmission')
        node.inputs[0].default_value=color
        tree.links.new(node.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
    else:
        shader=tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value=color
        shader.inputs['Roughness'].default_value=.84
        spec=shader.inputs.get('Specular IOR Level')
        if spec:
            spec.default_value=.18
    return value

paper=mat('Warm paper','EEECE5' if LAND else 'F8F8F3')
clay=mat('Uncoloured terrain','D6DECD' if LAND else 'E2E8E4')
edge=mat('Limestone','DDD1BB' if LAND else 'E7E6D9')
strata=mat('Cut section','BA8964' if LAND else 'BCC8B9')
deeper=mat('Subsoil','896B56' if LAND else 'A4B6AB')
ink=mat('Network · midnight','96502D' if LAND else '0F384D')
azure=mat('Network · water','137F9D')
chroma=mat('Overflow marker','F76D39')
white=mat('Porcelain','FCFFFA')
pool=mat('Bioretention','195D58')
brush=mat('Foliage · summer','3B9262')
lime=mat('Foliage · tips','93BA58')
leaf=mat('Foliage · canopy','337951')
trunk=mat('Branched stems','866D4E')
isowhite=mat('Relief contours','F2F2D8')
text_ink=mat('Letterpress · ink','163D37' if LAND else '0D3446',True)
text_mid=mat('Letterpress · muted','526454' if LAND else '46646B',True)
text_deep=mat('Letterpress · jade','A85533' if LAND else '08746C',True)
text_light=mat('Letterpress · white','FCFFFC',True)
text_line=mat('Letterpress · rules','A4B8B4',True)
text_green=mat('Letterpress · moss','56914B',True)
text_coral=mat('Letterpress · outfall','BB683E' if LAND else 'EF663B',True)

def texture(matvalue,scale,dist,strength,contrast=0.):
    """Physical paper and material grain in generated coordinates."""
    tree=matvalue.node_tree
    pin=tree.nodes['Principled BSDF']
    noise=tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=2.
    noise.inputs['Roughness'].default_value=.76
    bump=tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=strength
    bump.inputs['Distance'].default_value=dist
    tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'],pin.inputs['Normal'])
    if contrast>0:
        mixer=tree.nodes.new('ShaderNodeMixRGB')
        mixer.inputs[1].default_value=[v*(1-contrast) for v in matvalue.diffuse_color[:3]]+[1.]
        mixer.inputs[2].default_value=[min(1.,v*(1+contrast)) for v in matvalue.diffuse_color[:3]]+[1.]
        tree.links.new(noise.outputs[0],mixer.inputs[0])
        tree.links.new(mixer.outputs[0],pin.inputs['Base Color'])

def obj(name,data,c,material=None,position=(0,0,0)):
    ob=bpy.data.objects.new(name,data)
    c.objects.link(ob)
    ob.location=position
    if material:
        data.materials.append(material)
        ob.color=material.diffuse_color
    return ob

def mesh(name,vertices,faces,c,material,position=(0,0,0)):
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(vertices,[],faces)
    geo.update()
    return obj(name,geo,c,material,position)

def lines(name,segments,c,material,radius,detail=2):
    geo=bpy.data.curves.new(name,'CURVE')
    geo.dimensions='3D'
    geo.bevel_depth=radius
    geo.bevel_resolution=detail
    geo.use_fill_caps=True
    for points in segments:
        if len(points)<2:
            continue
        spline=geo.splines.new('POLY')
        spline.points.add(len(points)-1)
        for p,q in zip(spline.points,points):
            p.co=(*q,1.)
    return obj(name,geo,c,material)

def disk(name,p,r,h,c,material,r2=None,steps=24):
    bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=steps,radius1=r,radius2=r if r2 is None else r2,depth=h)
    geo=bpy.data.meshes.new(name)
    bm.to_mesh(geo)
    bm.free()
    return obj(name,geo,c,material,p)

def box(name,center,xyz,c,material,bevel=0):
    x,y,z=[a/2 for a in xyz]
    verts=[(i*x,j*y,k*z) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
    faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    item=mesh(name,verts,faces,c,material,center)
    if bevel:
        mod=item.modifiers.new('Soft cut edge','BEVEL')
        mod.width=bevel;mod.segments=3
    return item

def attach(ob,info):
    for key,value in info.items():
        if value is not None:
            ob[key]=value

def peak_material(zone):
    def ramp(v):
        a=min(1.,max(0.,v/(maximum or 1)))*(len(stops)-1)
        i=min(len(stops)-2,int(a))
        return [u+(w-u)*(a-i) for u,w in zip(stops[i],stops[i+1])]
    value=mat('Runoff · '+zone['id'],ramp(zone['peak']))
    if LAND:
        texture(value,54,.72*unit,.22)
    pin=value.node_tree.nodes['Principled BSDF'].inputs['Base Color']
    for frame,q in enumerate([zone['peak']]+zone['samples'],1):
        value.diffuse_color=ramp(q)
        pin.default_value=ramp(q)
        pin.keyframe_insert('default_value',frame=frame)
        value.keyframe_insert('diffuse_color',frame=frame)
    return value

def edges(faces):
    boundary={}
    for a,b,c in faces:
        for i,j in ((a,b),(b,c),(c,a)):
            key=(min(i,j),max(i,j))
            if key in boundary:
                del boundary[key]
            else:
                boundary[key]=(i,j)
    return list(boundary.values())

def cutaway(zone,perimeter):
    pts=zone['vertices']
    for lower,upper,m in [(0,.18,deeper),(.18,.23,edge),(.23,.38,strata),(.38,1.,edge)]:
        vs=[];fs=[]
        for i,j in perimeter:
            a,b=pts[i],pts[j]
            def at(p,t):
                return (p[0],p[1],bottom+(p[2]-bottom)*t)
            k=len(vs)
            vs.extend([at(a,lower),at(b,lower),at(b,upper),at(a,upper)])
            fs.append([k,k+1,k+2,k+3])
        if fs:
            wall=mesh('Cut · '+zone['id'],vs,fs,base,m)
            wall['GRAPHIC_ONLY']=True

def contours(zone,step):
    segments=[]
    for face in zone['faces']:
        tri=[zone['vertices'][i] for i in face]
        lo=min(a[2] for a in tri); hi=max(a[2] for a in tri)
        for k in range(math.ceil(lo/step),math.ceil(hi/step)):
            z=k*step
            points=[]
            for a,b in zip(tri,tri[1:]+tri[:1]):
                if min(a[2],b[2])<=z<max(a[2],b[2]):
                    q=(z-a[2])/(b[2]-a[2])
                    points.append((a[0]+(b[0]-a[0])*q,a[1]+(b[1]-a[1])*q,z+.22*unit))
            if len(points)==2 and math.dist(*points)>.04*unit:
                segments.append(points)
    if segments:
        mark=lines('Contours · '+zone['id'],segments,relief,isowhite,.16*unit,1)
        mark['INTERVAL_M']=step

def center(zone):
    parts=[]
    for f in zone['faces']:
        a,b,c=(Vector(zone['vertices'][i]) for i in f)
        area=abs((b-a).cross(c-a).z)
        parts.append((area,(a+b+c)/3))
    total=sum(a for a,_ in parts)
    return sum((a*v for a,v in parts),Vector())/total if total else sum((v for _,v in parts),Vector())/len(parts)

def sketch_garden(zone,pt):
    facilities=[f for f in zone['facilities'] if f['kind']=='RG']
    if not facilities:
        return
    count=sum(f['count'] for f in facilities)
    area=sum(f['area']*f['count'] for f in facilities)
    if count<=0 or area<=0:
        return
    graphic=min(count,16)
    columns=math.ceil(math.sqrt(graphic*1.55))
    rows=math.ceil(graphic/columns)
    x,y,z=pt
    z+=1.35*unit
    # This is a diagram rather than a surveyed planting plan. The true
    # installed count and total LID area are attached to the symbol.
    scale=min(1.22*unit,math.sqrt(zone['area'])/120)
    if scale<=0:
        return
    width=min(13.,max(8.,math.sqrt(area/count)))*scale
    height=width*1.6
    rand=random.Random('garden '+zone['id'])
    for i in range(graphic):
        cx=x+(i%columns-(columns-1)*.5)*(width+1.6*scale)
        cy=y+(i//columns-(rows-1)*.5)*(height+1.6*scale)
        name='RG · '+zone['id']+' / '+str(i+1)
        marker=box(name,(cx,cy,z),(width,height,1.7*scale),beds,white,.36*scale)
        attach(marker,{'SWMM_ID':zone['id'],'LID_TYPE':'RG','LID_COUNT':count,'LID_TOTAL_M2':area,'LOCATION':'diagram only'})
        box(name+' · swale',(cx,cy,z+1.1*scale),(width*.8,height*.88,.82*scale),beds,pool,.28*scale)
        for j in range(3):
            bx=cx+rand.uniform(-.14,.14)*width
            by=cy+(j-1)*height*.29
            h=rand.uniform(4.2,8.0)*scale
            disk('Stem',(bx,by,z+1.25*scale+.32*h),.28*scale,h*.64,planting if LAND else beds,trunk,steps=7)
            bm=bmesh.new()
            bmesh.ops.create_icosphere(bm,subdivisions=2,radius=rand.uniform(1.8,2.9)*scale)
            geo=bpy.data.meshes.new('Tree crown')
            bm.to_mesh(geo);bm.free()
            tree=obj('Planting · '+zone['id'],geo,planting if LAND else beds,rand.choice([leaf,lime,brush]),(bx,by,z+1.25*scale+.68*h))
            tree.scale.z=rand.uniform(1.1,1.7)
            tree.rotation_euler[2]=rand.uniform(0,pi)
    zone['garden_area']=area
    zone['garden_count']=count

lo=Vector([min(p[i] for z in zones for p in z['vertices']) for i in range(3)])
hi=Vector([max(p[i] for z in zones for p in z['vertices']) for i in range(3)])
unit=max((hi-lo).x,(hi-lo).y,(hi-lo).z,.01)/836.
bottom=lo.z-24*unit
mid=(lo+hi)*.5
maximum=max((z['peak'] for z in zones if z['peak'] is not None),default=0.)
stops=[rgb(q) for q in (['E5E4CD','C6D5B8','99BEA1','6D9F8D','457D76','23594F'] if LAND else ['DEF1DF','A1DDC7','52B5AD','1E838E','17607A','12425D'])]
rg=[f for z in zones for f in z['facilities'] if f['kind']=='RG' and f['count']>0]
section_mode=LAND and bool(rg)
if LAND:
    texture(paper,8500,.12*unit,.15,.065)
    texture(edge,38,.35*unit,.24,.24)
    texture(deeper,23,.5*unit,.23,.31)
limits=[(z['name'],z['id']) for z in zones]
# Store the shared XY translation exactly in Blender's object matrix. Only
# the local vertex buffers use this origin. Coordinates in DATA, project
# inverts and all existing source transforms remain in world metres.
# All zone meshes use the same origin so shared points round identically.
_anchor=[]
for _axis in (0,1):
    _low=min(p[_axis] for zone in zones for p in zone['vertices'])
    _high=max(p[_axis] for zone in zones for p in zone['vertices'])
    _anchor.append(round((_low+_high)/2) if max(abs(_low),abs(_high))>8192 else 0)
source_origin=tuple(Vector((*_anchor,0.)))  # exact float32 location, also above 2**24
shifted=any(source_origin)
if shifted:
    scene['SWMM_VERTEX_ORIGIN_M']=source_origin
def source_shape(ob):
    """Mirror swmm_bridge._signature on the actual float32 source object."""
    import struct,hashlib
    data=ob.data
    data.calc_loop_triangles()
    origin=tuple(ob.location)
    points=[tuple(round(v.co[i]+origin[i],6) or 0. for i in range(3)) for v in data.vertices]
    pack=struct.Struct('<9d').pack
    h=hashlib.sha256()
    def records():
        for face in data.loop_triangles:
            a,b,c=sorted(points[j] for j in face.vertices)
            yield pack(*a,*b,*c)
    for record in sorted(records()):h.update(record)
    return h.hexdigest()

true_objects=[]
for z in zones:
    # Reserve untouched source object names before creating any annotations.
    points=z['vertices']
    if shifted:
        points=[(x-source_origin[0],y-source_origin[1],z0) for x,y,z0 in points]
    o=mesh(z['name'],points,z['faces'],surface,clay,position=source_origin)
    if shifted:o['swmm_vertex_origin_m']=source_origin
    o['swmm_shape_key']=source_shape(o)
    attach(o,{'SWMM_ID':z['id'],'SOURCE_NAME':z['name'],'swmm_id':z['id'],'swmm_zone':True,
              'swmm_imperv':z['imperv'] if len(z.get('keys',()))<=1 else None,
              'swmm_result':z['peak'],'swmm_slope_pct':z['slope'] if len(z.get('keys',()))<=1 else None,
              'swmm_part_count':len(z.get('keys',())),
              'OUTLET':z['drain'],'PEAK_RUNOFF':z['peak'],'AREA_M2':z['area'],'FLOW_UNITS':DATA['flow']})
    if z['samples']:
        o['RUNOFF_SERIES']=z['samples']
    true_objects.append(o)
for z,original in zip(zones,true_objects):
    if z['peak'] is not None:
        # Linked display layer follows edits while retaining its own material.
        ob=obj('Peak · '+z['id'],original.data,results,position=(*source_origin[:2],.13*unit))
        ob.material_slots[0].link='OBJECT'
        ob.material_slots[0].material=peak_material(z)
        attach(ob,{'DISPLAY_COPY_OF':z['name'],'SWMM_ID':z['id'],'PEAK_RUNOFF':z['peak']})
    perimeter=edges(z['faces'])
    if len(z['faces'])<50000 and z['area']>0:
        cutaway(z,perimeter)
        if len(zones)<=150:
            step=max(0.5*unit,(hi.z-lo.z)/24)
            contours(z,step)
    z['center']=Vector(z['label_point']) if 'label_point' in z else center(z)
    sketch_garden(z,z['center'])

symbol_level=hi.z+4.6*unit
for n in DATA['nodes']:
    key=n['id']
    x,y,z=n['xyz']
    true_h=max(n['depth'],.08)
    actual=disk('Node · '+key,(x,y,z+true_h*.5),.55,true_h,engineering,ink)
    attach(actual,{'SWMM_ID':key,'INVERT_M':z,'NODE_TYPE':n['kind'],'MAX_DEPTH_M':n['depth'],
                   'PEAK_FLOOD':n['peak_flood'],'REPORT_PEAK_DEPTH':n['peak_depth']})
    if not (lo.x-100*unit<x<hi.x+100*unit and lo.y-100*unit<y<hi.y+100*unit):
        continue
    out=n['kind']=='OUTFALLS'
    disk('Node halo · '+key,(x,y,symbol_level+2.45*unit),(11.7 if out else 8.7)*unit,1.5*unit,network,white)
    disk('Node symbol · '+key,(x,y,symbol_level+3.65*unit),(9.9 if out else 6.7)*unit,1.0*unit,network,chroma if out else ink)
    disk('Node point · '+key,(x,y,symbol_level+4.25*unit),(3.9 if out else 3.25)*unit,.75*unit,network,white)
for link in DATA['links']:
    key=link['id']
    ob=lines('Pipe · '+key,[link['xyz']],engineering,azure,link['diameter']/2 if link['diameter']>0 else .015,3)
    attach(ob,{'SWMM_ID':key,'FROM':link['start'],'TO':link['end'],'DESIGN_LENGTH_M':link['design_length'],
               'DIAMETER_M':link['diameter'],'SECTION':link['section'],'PEAK_FLOW':link['peak_flow'],
               'FLOW_UNITS':DATA['flow'],'PIPE_TYPE':link['kind']})
    pts=[(q[0],q[1],symbol_level) for q in link['xyz']]
    if not any(lo.x-100*unit<x<hi.x+100*unit and lo.y-100*unit<y<hi.y+100*unit for x,y,_ in pts):
        continue
    radius=unit*(1.7+min(.9,link['diameter']*.45))
    lines('Casing · '+key,[[(x,y,z-1.68*unit) for x,y,z in pts]],network,white,radius+.94*unit)
    lines('Drainage · '+key,[pts],network,ink,radius)
    a,b=max(zip(pts,pts[1:]),key=lambda pair:math.dist(*pair))
    if math.dist(a,b)>48*unit:
        d=(Vector(b)-Vector(a)).normalized()
        p=Vector(a).lerp(Vector(b),.55)+Vector((0,0,2.7*unit))
        side=Vector((-d.y,d.x,0))
        mesh('Direction · '+key,[p+d*8*unit,p-d*5*unit+side*4.3*unit,p-d*5*unit-side*4.3*unit],[(0,1,2)],network,white)

# Network symbols sit above the ground as an explanatory overlay. Their shadow
# can be mistaken for a second network beyond the outfall. Engineering pipes
# in the separate survey collection keep their real elevations and shading.
for sign in network.objects:
    sign.visible_shadow=False
    sign.visible_diffuse=False
    sign.visible_glossy=False

# Geometric orthographic framing. Screen-space annotation planes remain editable
# children of the camera. No compositor plug-ins, fonts or network calls.
angle=radians(20 if section_mode else 23)
tilt=radians(48)
direction=Vector((sin(angle)*cos(tilt),-cos(angle)*cos(tilt),sin(tilt))).normalized()
rotation=(-direction).to_track_quat('-Z','Y')
inv=rotation.inverted()
def projected(p):
    return inv@(Vector(p)-mid)
locations=[projected(p) for z in zones for p in z['vertices']]
locations.extend(projected([*n['xyz'][:2],symbol_level]) for n in DATA['nodes'] if
                 lo.x-100*unit<n['xyz'][0]<hi.x+100*unit and lo.y-100*unit<n['xyz'][1]<hi.y+100*unit)
minx,maxx=min(v.x for v in locations),max(v.x for v in locations)
miny,maxy=min(v.y for v in locations)-26*unit,max(v.y for v in locations)+9*unit
width=max((maxx-minx)/(.656 if section_mode else .84),(maxy-miny)/.470,100*unit)
focus=mid+rotation@Vector(((minx+maxx)*.5+(.133*width if section_mode else 0),(miny+maxy)*.5+.002*width,0.))
camera_data=bpy.data.cameras.new('Axonometric')
camera_data.type='ORTHO'
camera_data.ortho_scale=width
camera_data.clip_start=max(.00005,width*.0001)
camera_data.clip_end=width*15
camera=obj('Gallery camera',camera_data,studio,position=focus+direction*width*2)
camera.rotation_mode='QUATERNION'
camera.rotation_quaternion=rotation
scene.camera=camera
day=bpy.data.lights.new('Northwest studio sun','SUN')
day.energy=1.87 if LAND else 2.05
day.angle=.18
sun=obj('Sun',day,studio)
sun.rotation_euler=Vector((.4,-.55,-1.3)).to_track_quat('-Z','Y').to_euler()
box('Background',(mid.x,mid.y,bottom-1.1*unit),(width*14,width*14,unit*2),floor,paper)

px=width/2000
def paper_pos(p):
    point=inv@(Vector(p)-focus)
    return 1000+point.x/px,655-point.y/px
def front(ob,x,y,level):
    ob.parent=camera
    ob.location=((x-1000)*px,(655-y)*px,-width*.43+level*px)
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_glossy=False
    ob.visible_transmission=False
    return ob
def poly2(name,points,m,c,level=1):
    vertices=[(x*px,-y*px,0) for x,y in points]
    o=mesh(name,vertices,[list(range(len(points)))],c,m)
    return front(o,0,0,level)
def rect(name,x,y,w,h,m,c=layout,level=1):
    return poly2(name,[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],m,c,level)
def pill(name,x,y,w,h,m,c,level):
    radius=min(h*.5,w*.5)
    pts=[]
    for i in range(16):
        ang=pi*(i/15-.5)
        pts.append((x+w*.5-radius+radius*cos(ang),y+radius*sin(ang)))
    for i in range(16):
        ang=pi*(i/15+.5)
        pts.append((x-w*.5+radius+radius*cos(ang),y+radius*sin(ang)))
    return poly2(name,pts,m,c,level)
def text(body,x,y,size,m=text_ink,c=layout,align='LEFT',level=3,name='Text',bold=False):
    # Blender's FreeType reader lacks the font fallback of a desktop text
    # editor. Keep spaces ordinary even when titles originate in page layouts.
    body=''.join(' ' if ch.isspace() else ch for ch in body)
    font=bpy.data.curves.new(name,'FONT')
    font.body=body
    font.align_x=align
    font.align_y='CENTER'
    if body_face:
        font.font=bold_face if bold else body_face
    font.size=size*px*(1.05 if body_face else 1.)
    ob=obj(name+' · '+body[:18],font,lettering,m)
    color=''.join('%02X'%int(round(255*(12.92*q if q<=.0031308 else 1.055*q**(1/2.4)-.055))) for q in m.diffuse_color[:3])
    type_rows.append([x,y+size*.33,body,size*.89,bold,{'LEFT':'start','CENTER':'middle','RIGHT':'end'}[align],color])
    ob['LABEL_TEXT']=body
    front(ob,x,y,level)
    return ob

def plain(s,default):
    return s if (body_face or s.isascii()) and s.strip() else default

def place_at(x,y,z):
    """Screen design coordinates to a horizontal model plane, using the ortho basis."""
    p=focus+rotation@Vector(((x-1000)*px,(655-y)*px,0))
    return p+direction*((z-p.z)/direction.z)

def tree_geo(variant):
    """Branching tree with irregular clusters of small leaf sprays."""
    rng=random.Random(300+variant)
    leaves=[['314E3B','4E7450','688F5D','93AC6E'],['455B4D','5A8874','75A486','A4BC96'],
            ['6B7548','9B9C55','BCAD5A','D5BA68'],['395548','517A5F','72A077','90B881']][variant%4]
    materials=[trunk]+[mat('Foliage '+s,s) for s in leaves]
    vs=[];fs=[];mi=[]
    def branch(a,b,r1,r2):
        a,b=Vector(a),Vector(b)
        vector=(b-a).normalized()
        u=vector.orthogonal().normalized()
        v=vector.cross(u)
        start=len(vs)
        for p,r in ((a,r1),(b,r2)):
            vs.extend([p+r*(u*cos(j*pi/3)+v*sin(j*pi/3)) for j in range(6)])
        for j in range(6):
            i=(j+1)%6
            fs.append((start+j,start+i,start+i+6,start+j+6));mi.append(0)
    def crown(p,r,colour):
        x,y,z=p
        start=len(vs)
        for k in range(4):
            alpha=pi*(.1+.8*k/3)
            for i in range(7):
                ang=(i+(k%2)*.5)*2*pi/7
                radius=r*sin(alpha)*rng.uniform(.82,1.2)
                vs.append((x+radius*cos(ang),y+radius*sin(ang),z-r*cos(alpha)*rng.uniform(.65,1.03)))
        for k in range(3):
            for i in range(7):
                a=start+i+k*7;b=start+(i+1)%7+k*7
                fs.extend([(a,b,b+7),(a,b+7,a+7)])
                tone=min(4,max(1,colour+rng.choice([-1,0,0,0,1])))
                mi.extend((tone,tone))
        fs.append(tuple(start+i for i in reversed(range(7))));mi.append(colour)
        fs.append(tuple(start+21+i for i in range(7)));mi.append(colour)
    branch((0,0,0),(.028,0,.83),.025,.008)
    for i in range(10):
        t=i/10
        bearing=i*2.39+rng.uniform(-.18,.18)
        reach=rng.uniform(.17,.32)*(1-.42*t)
        a=Vector((.02,0,.3+t*.36))
        b=Vector((reach*cos(bearing),reach*sin(bearing),.55+t*.39))
        middle=a.lerp(b,.53)+Vector((.03,-.02,.04))
        branch(a,middle,.013,.008)
        branch(middle,b,.008,.003)
        for j in range(4):
            v=b+Vector((rng.uniform(-.07,.07),rng.uniform(-.08,.08),rng.uniform(-.06,.11)))
            crown(v,rng.uniform(.072,.148),rng.choice([1,2,2,3] if i<5 else [2,3,3,4]))
    crown((0.,0.,1.),.115,4)
    geo=bpy.data.meshes.new('Botanical study · '+str(variant))
    geo.from_pydata(vs,[],fs)
    for m in materials:geo.materials.append(m)
    for polygon,idx in zip(geo.polygons,mi):
        polygon.material_index=idx
        polygon.use_smooth=idx!=0
    return geo

def reeds_geo(variant):
    rng=random.Random(60+variant)
    vs=[];fs=[]
    for i in range(33):
        a=rng.random()*pi*2
        reach=rng.uniform(.21,.82)
        high=rng.uniform(.5,1.22)
        side=Vector((-sin(a),cos(a),0))
        start=len(vs)
        for j in range(5):
            t=j*.25
            radius=(.24+t*t)*reach
            center=Vector((cos(a)*radius,sin(a)*radius,high*(1-(1-t)**2)))
            vs.extend([center+side*.045*(1.-.9*t),center-side*.045*(1.-.9*t)])
            if j:
                k=start+(j-1)*2
                fs.append((k,k+1,k+3,k+2))
    geo=bpy.data.meshes.new('Sedge fan')
    geo.from_pydata(vs,[],fs)
    for m in [leaf,lime,brush]:geo.materials.append(m)
    for p in geo.polygons:p.material_index=(p.index//4)%3
    return geo

def plant(name,geometry,p,size,yaw,parent=None):
    tree=obj(name,geometry,planting,position=p)
    tree.scale=(size,size,size)
    tree.rotation_euler.z=yaw
    tree.parent=parent
    tree['GRAPHIC_ONLY']=True
    tree['NOTE']='Illustrative planting, not surveyed.'
    return tree

def habitat(z):
    # Representative groves are kept away from labels and pipe axes.
    if z['area']<300*unit**2 or len(z['faces'])>35000:return
    rng=random.Random('sylvan-'+z['name'])
    centerpoint=z['center']
    priority=1.-(z['imperv'] if z['imperv'] is not None else 45.)*.01
    total=min(22,max(3,round(z['area']/(1450*unit**2)*(.28+priority))))
    outstanding=[]
    for f in z['faces']:
        a,b,c=(Vector(z['vertices'][i]) for i in f)
        if abs((b-a).cross(c-a).z)>.001:outstanding.append((a,b,c))
    if not outstanding:return
    used=[];axis_dist=13*unit
    for _ in range(40):
        if len(used)>=total:break
        a,b,c=rng.choice(outstanding)
        guide=a.lerp(b,rng.uniform(.1,.9))
        for j in range(6):
            u=rng.uniform(.1,.32)
            candidate=guide.lerp(rng.choice([a,b]),rng.uniform(.05,.27)).lerp(c,u)
            if (candidate-centerpoint).length<52*unit:continue
            if any((p-candidate).length<8*unit for p in used):continue
            if len(DATA['links'])<1000:
                overlaps=False
                for lk in DATA['links']:
                    for m,n in zip(lk['xyz'],lk['xyz'][1:]):
                        p,q=Vector(m[:2]),Vector(n[:2])
                        ab=q-p
                        fraction=max(0.,min(1.,(candidate.xy-p).dot(ab)/(ab.length_squared or 1)))
                        if (candidate.xy-p-ab*fraction).length<axis_dist:
                            overlaps=True;break
                    if overlaps:break
                if overlaps:continue
            used.append(candidate)
            kind=rng.choice([0,1,1,2,3,3,3,4,5])
            h=rng.uniform(8.5,19.5)*unit
            plant('Grove · '+z['id'],trees[kind],candidate+Vector((0,0,.13*unit)),h,rng.random()*pi*2)
            if len(used)>=total:break

if LAND:
    trees=[tree_geo(i) for i in range(6)]
    reeds=[reeds_geo(i) for i in range(3)]
    if len(zones)<=150:
        for z in zones:habitat(z)

def rain_section():
    # A separate design object, positioned outside the source plan. The
    # illustrated planting and vertical exaggeration carry no survey values.
    p=place_at(1691,605,bottom+85*px)
    controller=obj('Section   /   illustrative detail',None,cutmodel,position=p)
    controller.empty_display_size=1.
    controller.scale=(px,px,px)
    controller.rotation_euler.z=angle-radians(16)
    detail=DATA.get('lid_defs',{}).get(rg[0]['name'],{})
    store=detail.get('SURFACE',0.)
    soil=detail.get('SOIL',0.)
    attach(controller,{'LID_NAME':rg[0]['name'],'SOIL_MM':soil,'SURFACE_MM':store,'SYMBOLIC':True})
    rng=random.Random(7923)
    sand=mat('Fine soil','BE875D')
    wet=mat('Pond cap','62AB9F')
    pond=mat('Pond cut','317B78')
    cover=mat('Leaf litter','80603D')
    grain=mat('Soil grains','E6BC85')
    texture(sand,39,.45,.41,.38)
    texture(wet,18,.35,.21,.18)
    texture(cover,40,.48,.31,.33)
    profile=[(-171,6),(-131,8),(-113,6),(-99,0),(-79,-17),(-57,-18),(66,-18),(84,-15),(101,0),(118,6),(148,8),(171,6)]
    def strip(name,top,low,material,half=59):
        outline=top+list(reversed(low))
        vs=[(x,y,z) for y in (-half,half) for x,z in outline]
        size=len(outline)
        fs=[list(reversed(range(size))),list(range(size,2*size))]
        for k in range(size):
            j=(k+1)%size
            fs.append([k,j,j+size,k+size])
        shape=mesh(name,vs,fs,cutmodel,material)
        shape.parent=controller
    strip('Growing medium',[(x,z-2) for x,z in profile],[(-171,-74),(171,-74)],sand)
    strip('Mulch',profile,[(x,z-2) for x,z in profile],cover)
    strip('Section base',[(-171,-74),(171,-74)],[(-171,-85),(171,-85)],deeper)
    strip('Stored rainfall',[(-99,0),(101,0)],[(-79,-17),(-57,-18),(66,-18),(84,-15)],pond)
    cap=box('Pond surface',(1,0,.08),(200,118,.28),cutmodel,wet)
    cap.parent=controller
    highlights=[]
    for i in range(14):
        x=rng.uniform(-53,38);y=rng.uniform(-50,49)
        highlights.append([(x,y,.35),(x+rng.uniform(5,19),y,.35)])
    for x,y in [(-12,9),(10,-29),(32,21)]:
        for radius in (4,9,16):
            lo=rng.uniform(0,2*pi)
            arc=rng.uniform(.85,1.72)*pi
            highlights.append([(x+radius*cos(lo+i*arc/23),y+radius*sin(lo+i*arc/23),.39) for i in range(24)])
    lines('Water glints',highlights,cutmodel,white,.34,1).parent=controller
    pebble=[mat('Stone '+s,s) for s in ['A99D82','AFAA97','7E7D65','C5AF86','8B7965']]
    roots=mat('Fine roots','E8CB9C')
    root_lines=[]
    root_twigs=[]
    for sign in (-1,1):
        for k in range(6):
            x=rng.uniform(116,167)*sign
            path=[(x,-59.25,4.)]
            for j in range(rng.randint(4,8)):
                xx,_,zz=path[-1]
                xx=min(168.,max(-168.,xx+rng.uniform(-7.5,5)*sign))
                zz-=rng.uniform(4,8)
                path.append((xx,-59.25,zz))
                for d in (-1.,1.):
                    if rng.random()<.42:continue
                    dx=rng.uniform(1.4,5.1)*d
                    if abs(xx+dx*2)>168:continue
                    root_twigs.append([path[-1],(xx+dx,-59.29,zz-3.6),(xx+dx*1.6,-59.32,zz-rng.uniform(7.,13.))])
            root_lines.append(path)
        for j in range(4):
            y0=-40.+j*28+rng.uniform(-7.,7.)
            x0=79.+rng.uniform(-18,6.)
            for i in range(8):
                x=x0+rng.uniform(-9,19)
                y=y0+rng.uniform(-10,11)
                if abs(y)>49:continue
                r=rng.uniform(3.0,9.5)
                bm=bmesh.new()
                bmesh.ops.create_icosphere(bm,subdivisions=2,radius=r)
                for v in bm.verts:v.co*=rng.uniform(.86,1.15)
                geo=bpy.data.meshes.new('Weathered pebble')
                bm.to_mesh(geo);bm.free()
                ob=obj('Pebbles',geo,cutmodel,rng.choice(pebble),(sign*x,y,1.))
                ob.scale=(1.,.85,.48)
                ob.rotation_euler.z=rng.uniform(0.,2*pi)
                ob.parent=controller
            for i in range(9):
                x=x0+rng.uniform(-8,21)
                y=y0+rng.uniform(-9.,9.)
                if abs(y)<52:
                    plant('Emergent fringe',rng.choice(reeds),(sign*x,y,0.),rng.uniform(5.,17.),rng.random()*pi*2,controller)
    lines('Stem roots',root_lines,planting,roots,.65,1).parent=controller
    lines('Fine roots',root_twigs,planting,roots,.34,1).parent=controller
    vs=[];fs=[]
    for _ in range(295):
        x=rng.uniform(-169,169);z=rng.uniform(-72,-22)
        w=rng.uniform(.42,2.4);h=rng.uniform(.4,1.35)
        k=len(vs)
        vs.extend([(x-w,-59.1,z),(x,-59.1,z+h),(x+w,-59.1,z),(x,-59.1,z-h)])
        fs.append([k,k+1,k+2,k+3])
    grains=mesh('Section stipple',vs,fs,cutmodel,grain)
    grains.data.materials.append(cover)
    for f in grains.data.polygons:f.material_index=rng.randrange(2)
    grains.parent=controller
    for sign in (-1,1):
        for k in range(72):
            x=rng.uniform(106,168)*sign;y=rng.uniform(-57,57)
            plant('Sedge planting',rng.choice(reeds),(x,y,5.5),rng.uniform(6.,18.),rng.random()*pi*2,controller)
        for k in range(20):
            x=rng.uniform(86,107)*sign
            plant('Water-edge reeds',rng.choice(reeds),(x,rng.uniform(-58,58),0.),rng.uniform(7.,15.),rng.random()*pi*2,controller)
    for x,y,h,kind in [(-143,18,116,0),(-106,36,59,3),(-138,-29,49,2),(126,-25,60,4),(151,32,87,1)]:
        plant('Section canopy',trees[kind],(x,y,6),h,rng.random()*pi*2,controller)
    return store,soil

if section_mode:
    storage_mm,soil_mm=rain_section()
used=[]
map_paths=[]
if len(DATA['links'])<1000:
    for link in DATA['links']:
        xy=[Vector(paper_pos([*v[:2],symbol_level])) for v in link['xyz']]
        map_paths.extend(zip(xy,xy[1:]))
def badge_position(x,y):
    # Keep a narrow gap between each badge and the enlarged drainage strokes.
    if not map_paths:return x,y
    best=(1e12,x,y)
    for dx,dy in [(0,0),(0,-10),(0,10),(10,-14),(10,14),(-10,-14),(-10,14),(0,-22),(0,22)]:
        px_,py_=x+dx,y+dy
        cost=hypot(dx,dy)
        if cost>=best[0]:continue
        for a,b in map_paths:
            ab=b-a
            for k in (-52,-26,0,26,52):
                d=Vector((px_+k,py_))-a
                t=max(0.,min(1.,d.dot(ab)/(ab.length_squared or 1.)))
                gap=(d-ab*t).length
                cost+=max(0.,27-gap)*4.
                if cost>=best[0]:break
            if cost>=best[0]:break
        best=min(best,(cost,px_,py_))
        if cost==0:break
    return best[1:]
if len(zones)<=120:
    for i,z in enumerate(zones,1):
        x,y=paper_pos(z['center'])
        if z.get('garden_count'):
            y-=89
        else:
            x,y=badge_position(x,y)
        if any(abs(x-a)<125 and abs(y-b)<48 for a,b in used):
            continue
        used.append((x,y))
        title=plain(z['id'],'Z'+str(i))
        if len(title)>15:
            title='Z'+str(i)
        w=max(51,18+sum(14 if ch.isascii() else 20 for ch in title))
        has_value=z['peak'] is not None and len(zones)<=32
        offset=0.
        if has_value:
            peak_label=f"{z['peak']:.1f}" if z['peak']<10000 else f"{z['peak']:.2g}"
            extra=max(65.,11.*len(peak_label)+10)
            offset=(extra-5)*.5
            pill('Runoff badge',x,y,w+extra+5,33,text_light,tags,1)
            text(peak_label,x+w*.5+1.5,y-1,20.8,text_ink,tags,'CENTER',3,'Peak runoff')
        pill('Catchment badge',x-offset,y,w,33,text_ink,tags,1.3)
        text(title,x-offset,y-1,22.4,text_light,tags,'CENTER',3,'Zone ID')
        if z.get('garden_count'):
            count=z['garden_count']
            caption=local(f'{count} 组雨水花园',f'RG  /  {count} beds')
            pill('LID badge',x,y+34,122,25,text_green,tags,1)
            text(caption,x,y+33,16.5,text_light,tags,'CENTER',3,'Rain garden')
    for n in DATA['nodes']:
        if n['kind']!='OUTFALLS':
            continue
        x,y=paper_pos([*n['xyz'][:2],symbol_level+4*unit])
        if x<120 or x>1840 or y<175 or y>1130:
            continue
        left=190<x<(734 if section_mode else 1000)
        rect('Outfall leader',x-50 if left else x+8,y,42,2,text_coral,tags)
        text(local('排口','OUTFALL'),x-56 if left else x+56,y-1,21,text_ink,tags,'RIGHT' if left else 'LEFT',3,'Outfall',bold=True)

heading=plain(DATA['title'],local('场地研究','SITE STUDY'))[:34]
area=sum(z['area'] for z in zones)
lid_total=sum(z.get('garden_area',0) for z in zones)
rect('Title marker',78,63,12,71,text_deep)
text(heading,112,82,min(60.,1080/max(1,len(heading))),name='Study title',bold=True)
subtitle=local('雨洪景观设计意向' if LAND else '场地雨洪分析','STORMWATER LANDSCAPE' if LAND else 'STORMWATER')
subtitle+='    /    '+(local('分区径流峰值','RUNOFF BY CATCHMENT') if maximum else local('场地几何','SITE GEOMETRY'))
text(subtitle,114,137,23,text_mid,name='Subject')
text(f'{len(zones):02d}   '+(local('个汇水区','CATCHMENTS') if all(z['keys'] for z in zones) else local('个分区','SURFACES')),1540,79,24,text_ink,align='RIGHT')
text(f'{area/1e4:.2f}   ha',1540,118,30,text_deep,align='RIGHT')
rect('Title rule',1579,60,1.4,72,text_line)
text(local('雨水花园面积','RAIN GARDENS') if lid_total else local('地形高差','SITE RELIEF'),1817,79,20,text_mid,align='RIGHT')
text(f'{lid_total:,.0f}   m²' if lid_total else f'{hi.z-lo.z:.2f}   m',1817,118,30,text_deep,align='RIGHT')
arrow_angle=-angle
aa=Vector((sin(angle),-cos(angle)*sin(tilt))).normalized()
bb=Vector((-aa.y,aa.x))
ap=Vector((1901,104))
poly2('Model Y',[ap+aa*24,ap-aa*17+bb*8,ap-aa*9,ap-aa*17-bb*8],text_ink,layout)
text('+Y',1919,65,18,text_mid,align='CENTER')
if section_mode:
    rect('Section rule',1453,226,1.2,854,text_line)
    rect('Detail rule',1504,247,50,4,text_deep)
    text(local('设施剖面    /    竖向放大','DETAIL    /    VERTICAL EXAGGERATION'),1570,247,18,text_deep)
    text(local('雨水花园','Rain garden'),1502,308,43,text_ink,bold=True)
    text(local('下凹蓄水    ·    介质入渗    ·    植物净化','Capture    ·    Infiltrate    ·    Filter'),1504,361,22,text_mid)
    layers=[(local('蓄水深度','Ponding depth'),storage_mm,'50A39C'),(local('种植土层','Soil thickness'),soil_mm,'B77E4E')]
    for k,(label,v,col) in enumerate(layers):
        y=816+k*57
        rect('Layer key',1506,y-8,34,15,mat(label+' / key',col,True))
        text(label,1559,y,24,text_ink)
        text(f'{v:g}  mm' if v else '—',1918,y,24,text_ink,align='RIGHT',bold=True)
    rect('Section summary',1505,915,414,1.4,text_line)
    if len(rg)<=3:
        summary='    /    '.join(z['id'][:8]+'   '+str(f['count'])+' × '+f"{f['area']:g} m²"
                         for z in zones for f in z['facilities'] if f in rg)
    else:
        summary=local('雨水花园合计','Total beds')+'   '+str(sum(x['count'] for x in rg))+'    /    '+f'{lid_total:,.0f} m²'
    text(summary,1505,960,min(23.,790/max(1,len(summary))),text_deep,bold=True)
    text(local('植被与设施位置仅为设计意向示意，','Planting and facility positions are'),1505,1031,19.5,text_mid)
    text(local('无实测定位。','conceptual and have not been surveyed.'),1505,1063,19.5,text_mid)
elif LAND or lid_total:
    text(local('植被与设施位置仅为设计意向示意，无实测定位。','Planting and facility positions are conceptual and have not been surveyed.'),81,1128,18,text_mid)
rect('Lower rule',79,1169,1842,1.25,text_line)
if maximum:
    text(local('地表径流量','SURFACE RUNOFF')+'   /   '+DATA['flow'].replace('LPS','L/s'),80,1208,23,text_ink,name='Variable')
    for i,color in enumerate(stops):
        rect('Key '+str(i+1),80+i*77,1232,76,13,mat('Legend '+str(i+1),color,True))
    text('0',80,1264,17,text_mid)
    text(f'{maximum:.1f}',540,1264,17,text_mid,align='RIGHT')
else:
    text(local('原始场地    /    米','SOURCE SURFACES   /   METRES'),80,1226,23,text_ink)
if DATA['links']:
    rect('Network key',671,1210,57,6,text_deep if LAND else text_ink)
    pill('Node key',700,1213,16,16,text_deep if LAND else text_ink,layout,1.2)
    pill('Node key core',700,1213,7,7,text_light,layout,1.4)
    text(local('排水管网','Drainage network'),749,1212,23,text_ink)
if lid_total:
    rect('LID key',675,1246,49,13,text_green)
    text(local('雨水花园示意','Rain garden symbol'),749,1251,23,text_ink)
if DATA['timing']:
    text(local('数值为各区峰值    /    色阶随时间轴变化','LABELS    LOCAL PEAKS      /      COLOUR    TIMELINE'),1920,1211,21,text_ink,align='RIGHT')
    text(DATA['timing'][0][:10]+'      '+DATA['timing'][0][11:16]+' - '+DATA['timing'][-1][11:16]+'      /      '+str(len(DATA['timing']))+local(' 个时刻',' REPORTS'),1920,1251,19,text_mid,align='RIGHT')
else:
    text(local('米制几何    /    本地 XY 坐标','METRIC GEOMETRY    /    LOCAL XY'),1920,1231,20,text_mid,align='RIGHT')

if body_face and len(lettering.objects):
    # Keep the display independent of the workstation's font locations.
    for other in bpy.context.selected_objects:
        other.select_set(False)
    for letter in lettering.objects:
        letter.select_set(True)
    bpy.context.view_layer.objects.active=lettering.objects[0]
    bpy.ops.object.convert(target='MESH',keep_original=False)
    # Remove loaded font data from this isolated, generated scene after
    # conversion. Blender may hold one internal user until the next save.
    for curve in list(bpy.data.curves):
        if isinstance(curve,bpy.types.TextCurve) and not curve.users:
            bpy.data.curves.remove(curve)
    for font in list(bpy.data.fonts):
        if font.filepath and font.filepath!='<builtin>':
            bpy.data.fonts.remove(font,do_unlink=True)
for obj_ in bpy.context.selected_objects:
    obj_.select_set(False)
for original in true_objects:
    original.select_set(True)
bpy.context.view_layer.objects.active=true_objects[0]
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            space=a.spaces.active
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.color_type='MATERIAL'
            space.shading.light='FLAT'
            space.clip_end=width*15
            space.clip_start=max(width*.00001,.00001)
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=12.
            space.region_3d.view_distance=width
            space.region_3d.view_location=focus
            space.region_3d.view_rotation=rotation
scene.frame_set(1)
engineering.hide_render=True
bpy.context.view_layer.layer_collection.children[engineering.name].hide_viewport=True
scene.render.filepath='//Flowline_'
bpy.context.view_layer.update()
target=WORK/'model.blend'
if target.exists():
    raise FileExistsError(target)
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

scene.render.use_stamp_filename=False
neutral_browser_defaults(bpy)
bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=False,compress=True)
audit={'zones':len(zones),'matched':sum(bool(z['keys']) for z in zones),'peak_zones':sum(z['peak'] is not None for z in zones),
       'nodes':len(DATA['nodes']),'links':len(DATA['links']),'report_times':len(DATA['timing']),'plan_area':area,
       'height_range':[lo.z,hi.z],'gardens':sum(z.get('garden_count',0) for z in zones),'garden_area':lid_total,
       'blender':bpy.app.version_string,'online':bpy.app.online_access,'layers':[],'collections':[c.name for c in scene.collection.children],
       'type_rows':type_rows,'type_count':len(type_rows),
       'site_positions':[{'id':z['id'],'point':list(paper_pos(z['center']))} for z in zones]}

def render(filename,visible,transparent=False,samples=None,receivers=()):
    for layer in all_groups:
        layer.hide_render=layer not in visible and layer not in receivers
    for layer in receivers:
        for ob in layer.objects:
            if ob.type in ('MESH','CURVE'):ob.is_shadow_catcher=True
    scene.render.film_transparent=transparent
    scene.cycles.samples=samples or DATA['samples']
    scene.cycles.use_denoising=not transparent or (layout not in visible and lettering not in visible)
    scene.render.filepath=str(WORK/filename)
    bpy.ops.render.render(write_still=True)
    for layer in receivers:
        for ob in layer.objects:
            if ob.type in ('MESH','CURVE'):ob.is_shadow_catcher=False
if DATA['preview'] or DATA['layers']:
    try:
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        cards=[d for d in prefs.devices if d.type=='OPTIX']
        if cards:
            for card in prefs.devices:
                card.use=card.type=='OPTIX'
            scene.cycles.device='GPU'
            scene.cycles.denoiser='OPTIX'
            scene.cycles.denoising_use_gpu=True
    except Exception as e:
        print('Using CPU',e)
if DATA['preview']:
    render('model.png',[c for c in all_groups if c!=engineering])
if DATA['layers']:
    passes=[(local('01  场地基底与切边','01  Ground and cut sections'),[surface,base,floor],False),
            (local('02  分区径流峰值','02  Peak runoff'),[results],True),
            (local('03  地形等高线','03  Elevation lines'),[relief],True),
            (local('04  排水管网','04  Drainage network'),[network],True),
            (local('05  雨水花园符号','05  Rain gardens'),[beds],True),
            (local('05b  花园剖切示意','05b  Garden section'),[cutmodel],True),
            (local('05c  意向植被（无实测定位）','05c  Planting concept (not surveyed)'),[planting],True),
            (local('06  标记与图例','06  Labels and colour key'),[tags,layout],True),
            ('07 Type',[lettering],True)]
    for i,(name,visible,alpha) in enumerate(passes):
        if not any(c.objects for c in visible):
            continue
        filename=f'plate-{i+1}.png'
        shadow={beds:[surface],cutmodel:[floor],
                planting:[surface,base,beds,cutmodel,floor]}.get(visible[0],[])
        render(filename,visible,alpha,min(DATA['samples'],24),shadow)
        audit['layers'].append(dict(name=name,file=filename))
    if DATA.get('exhibit'):
        # Preserve the textured ground in the design PSD. Isolate the base for the exhibit.
        audit['transparent_ground']='base-trans.png'
        render('base-trans.png',[surface,base],True,min(DATA['samples'],24),[floor])
(WORK/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')
print('PASS: saved',target)
