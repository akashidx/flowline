"""Standalone background worker for a new Flowline ground study, in metres.

blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 3
        -P relief_blend.py -- Relief.json NEW.blend zh
"""
from __future__ import annotations
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import os
import re
import sys


def require(ok,message):
    if not ok:raise ValueError('Flowline Relief | '+message)


def check(data):
    require(data['schema']=='Flowline.ground/1' and data['units']=='m','Expected metre ground study')
    def point(p,dim):
        return len(p)==dim and all(type(v)in(float,int) and math.isfinite(v) and abs(v)<1.e10 for v in p)
    faces=data['triangles']
    require(0<len(faces)<=250000,'Missing or oversized TIN')
    for f in faces:
        require(len(f)==3 and all(point(q,3)for q in f),'Bad XYZ')
        (x,y,_),(u,v,_),(r,s,_)=f
        require((u-x)*(s-y)!=(r-x)*(v-y),'Degenerate terrain')
    m=data['relief']
    require(m['levels']==sorted(set(m['levels'])) and len(m['levels'])<=120 and
            point(m['levels'],len(m['levels'])),'Invalid contour levels')
    require(all(re.fullmatch(r'#[A-Fa-f0-9]{6}',a)for a in m['colors']),'Invalid palette')
    require(sum(len(c['xy'])for c in m['contours'])<=1000000,'Oversized contours')
    for c in m['contours']:
        require(len(c['xy'])>=2 and point([c['z']],1)and all(point(p,2)for p in c['xy']),'Invalid contour')
    def profile(p):
        require(2<=len(p)<=250000 and all(point(q,4)for q in p)and
                all(a[0]<=b[0]for a,b in zip(p,p[1:])),'Invalid station sequence')
    line=data['line']['points']
    profile(line)
    rim=data.get('rim')
    if rim:
        p=rim['points']
        profile(p)
        require(len(rim['signs'])==len(p)-1 and all(s in (-1,0,1)for s in rim['signs']),
                'Rim range flags do not match')
        require(math.dist(p[0][1:],p[-1][1:])<1.e-5 and math.dist(p[0][1:],line[-1][1:])<1.e-5,
                'Expected a closed rim starting at B')
        for a,b,s in zip(p,p[1:],rim['signs']):
            dz=(a[1]+b[1])/2-line[0][1]
            require(abs(dz)<1.e-5 or s*dz>0,'Rim level relative to A disagrees with sign')
    zz=[p[2]for f in faces for p in f]
    require(abs(min(zz)-m['min_z'])<1.e-5 and abs(max(zz)-m['max_z'])<1.e-5,
            'Terrain and key refer to different levels')


def swatch(s):
    def channel(x):
        t=int(x,16)/255.
        return t/12.92 if t<.04045 else ((t+.055)/1.055)**2.4
    return tuple(channel(s[i:i+2])for i in (1,3,5))+(1.,)


def clip(face,z,above):
    result=[]
    for a,b in zip(face,face[1:]+face[:1]):
        if (a[2]>=z if above else a[2]<=z):result.append(a)
        if min(a[2],b[2])<z<max(a[2],b[2]):
            t=(z-a[2])/(b[2]-a[2])
            result.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]),z))
    return result


def banded(faces,levels):
    # Cut on the original 3D triangles, not on a planar substitute.
    for face in faces:
        zs=[v[2]for v in face]
        for k in range(bisect_right(levels,min(zs)),bisect_right(levels,max(zs))+1):
            poly=clip(face,levels[k-1],True)if k else face
            if k<len(levels):poly=clip(poly,levels[k],False)
            if len(poly)>2:yield poly,k


def terrain_palette(m):
    n=len(m['levels'])+1
    if len(m['colors'])==n:return m['colors']
    if n==1:return ['#d7e2ca']
    stops=[(100,153,157),(151,187,174),(185,205,172),(222,222,176),(245,224,171),(233,181,127)]
    def interpolate(i):
        a=i/(n-1)*(len(stops)-1)
        k=min(len(stops)-2,int(a))
        return '#'+''.join('%02x'%round(u+(v-u)*(a-k))for u,v in zip(stops[k],stops[k+1]))
    return [interpolate(i)for i in range(n)]


def setup(data,lang,sha):
    import bpy
    from mathutils import Vector
    require(bpy.app.background,'Run only in a new Blender background process')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    regular=fonts/'msyh.ttc'
    heavy=fonts/'msyhbd.ttc'
    zh=lang=='zh' and regular.is_file()
    def tr(zh_text,en_text):return zh_text if zh else en_text
    face=bpy.data.fonts.load(str(regular)) if regular.is_file()else None
    bold=bpy.data.fonts.load(str(heavy))if heavy.is_file()else face
    scene=bpy.context.scene
    scene.name='Flowline · '+tr('原地形与接水探查','Ground study')
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1.
    scene.unit_settings.length_unit='METERS'
    scene.render.engine='CYCLES'
    scene.render.resolution_x=2160
    scene.render.resolution_y=1440
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath='//Relief-View.png'
    scene.render.use_overwrite=False
    scene.render.film_transparent=False
    scene.render.dither_intensity=0.
    scene.cycles.samples=24
    scene.cycles.max_bounces=2
    scene.cycles.use_denoising=False
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None'
    scene.world=bpy.data.worlds.new('Paper | neutral daylight')
    if bpy.app.version<(5,0,0):scene.world.use_nodes=True
    sky=scene.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=swatch('#f9f8f2')
    sky.inputs[1].default_value=1.
    scene['fl_schema']='Flowline.relief-blend/1'
    scene['fl_source_sha256']=sha
    scene['fl_zone']=str(data['zone'])
    scene['fl_units']='m'
    scene['fl_slope_exaggeration']=1.
    scene['fl_scope']='Original terrain only. Not a routing decision or constructed section.'
    scene['fl_is_illustration']=True
    def group(n,label,tag):
        col=bpy.data.collections.new(n+'  '+label)
        scene.collection.children.link(col)
        col.color_tag='COLOR_'+tag
        col['fl_reference_only']=True
        return col
    raw=group('01',tr('原始坐标 · 量测','Survey geometry · metres'),'05')
    land=group('02',tr('高程色带 · 原地形','Ground elevation bands'),'04')
    relief=group('03',tr('等高线与边界','Contours and extent'),'04')
    probe=group('04',tr('花园周界与探查','Rim and transect'),'03')
    labels=group('05',tr('标记 A / B','Survey markers A / B'),'05')
    caption=group('06',tr('相机图例','Camera legend'),'02')
    rig=group('07',tr('相机与照明','Camera and lighting'),'07')
    mats={}
    def mat(title,color,shade=False):
        key=title,color,shade
        if key in mats:return mats[key]
        m=bpy.data.materials.new(title)
        m.diffuse_color=swatch(color)
        if bpy.app.version<(5,0,0):m.use_nodes=True
        ns=m.node_tree.nodes
        out=ns.get('Material Output')
        if shade:
            # Blend diffuse light with a neutral albedo so hue tracks the plate.
            lit=ns.new('ShaderNodeBsdfDiffuse')
            lit.inputs[0].default_value=swatch(color)
            lit.inputs[1].default_value=.85
            t=ns.new('ShaderNodeMixShader')
            t.inputs[0].default_value=.22
            em=ns.new('ShaderNodeEmission')
            em.inputs[0].default_value=swatch(color)
            m.node_tree.links.new(em.outputs[0],t.inputs[1])
            m.node_tree.links.new(lit.outputs[0],t.inputs[2])
        else:
            t=ns.new('ShaderNodeEmission')
            t.inputs[0].default_value=swatch(color)
        m.node_tree.links.new(t.outputs[0],out.inputs[0])
        mats[key]=m
        return m
    ink=mat('Ink','#153d3d');teal=mat('B | garden','#00765e')
    red=mat('Higher than A','#b74b25');blue=mat('Lower than A','#255d84')
    muted=mat('Equal to A','#436362')
    white=mat('White','#fffffc');mist=mat('Rules','#b1c8bf')
    navy=mat('Probe line','#1e435c')
    minor=mat('Contours','#668880');major=mat('Index contour','#4c756b')
    def add(col,name,data,material=None,role='display'):
        o=bpy.data.objects.new(name,data)
        col.objects.link(o)
        if material:
            data.materials.append(material)
            o.color=material.diffuse_color
        o['fl_role']=role
        o['fl_reference_only']=True
        o['swmm_zone']=False  # Never let the site bridge import annotation faces.
        if col not in (land,rig):o.visible_shadow=False
        if col==raw:
            o.hide_render=True
            o.display_type='WIRE'
        return o
    def mesh(col,name,vs,fs,material=None,es=(),role='display'):
        me=bpy.data.meshes.new(name)
        me.from_pydata(vs,es,fs)
        me.update()
        return add(col,name,me,material,role)
    def strokes(col,name,paths,radius,material):
        if not paths:return None
        curve=bpy.data.curves.new(name,'CURVE')
        curve.dimensions='3D'
        curve.bevel_depth=radius
        curve.bevel_resolution=1
        curve.use_fill_caps=True
        for path in paths:
            if len(path)<2:continue
            spline=curve.splines.new('POLY')
            spline.points.add(len(path)-1)
            spline.points.foreach_set('co',[v for p in path for v in (*p,1.)])
        return add(col,name,curve,material)
    t=data['triangles']
    xyz=list(dict.fromkeys(tuple(p)for f in t for p in f))
    index={p:i for i,p in enumerate(xyz)}
    faces=[tuple(index[tuple(v)]for v in f)for f in t]
    mid=[(min(v)+max(v))*.5 for v in zip(*xyz)]
    span=max(max(v)-min(v)for v in zip(*xyz))
    require(span>1.e-6,'Insufficient terrain extent')
    # A world offset is explicit, only when native float precision would degrade.
    offset=tuple(round(q,3) if abs(q)>max(8192,span*1000)else 0. for q in mid)
    scene['fl_xyz_offset_m']=list(offset)
    def local(p):return tuple(q-u for q,u in zip(p,offset))
    def station(p):return local((p[2],p[3],p[1]))
    base=[local(p) for p in xyz]
    tin=mesh(raw,'FL_TIN',base,faces,role='survey_tin')
    tin['fl_offset_m']=list(offset)
    def reference(name,nodes,role,close=False):
        vs=nodes[:-1]if close else nodes
        edges=[(i,i+1)for i in range(len(vs)-1)]
        if close:edges.append((len(vs)-1,0))
        return mesh(raw,name,vs,[],es=edges,role=role)
    line=data['line']
    ab=[station(p)for p in line['points']]
    reference('FL_AB',ab,'survey_ab')
    rim=data.get('rim')
    if rim:
        rim_pts=[station(p)for p in rim['points']]
        ring=reference('FL_RIM',rim_pts,'survey_rim',True)
        ring['fl_signs']=rim['signs']
    m=data['relief']
    palette=[mat('Z %02d'%i,h,True)for i,h in enumerate(terrain_palette(m))]
    band_vs=[];band_fs=[];bands=[]
    for poly,k in banded(t,m['levels']):
        start=len(band_vs)
        band_vs.extend(local(p)for p in poly)
        band_fs.append(tuple(range(start,start+len(poly))))
        bands.append(k)
        require(len(bands)<=800000,'Display mesh exceeds 800000 polygons')
    bands_obj=mesh(land,'FL_BANDS · '+tr('原高程','Ground'),band_vs,band_fs)
    for material in palette:bands_obj.data.materials.append(material)
    bands_obj.data.polygons.foreach_set('material_index',bands)
    # A single aggregate boundary uses only exposed edges of the true mesh.
    counts=defaultdict(int)
    for f in faces:
        for a,b in zip(f,f[1:]+f[:1]):counts[tuple(sorted((a,b)))]+=1
    outline=[[base[i],base[j]]for (i,j),n in counts.items()if n==1]
    if outline:strokes(relief,'Boundary',outline,span*.00115,ink)
    contour_groups=[[],[]]
    contour_vs=[];contour_edges=[]
    for record in m['contours']:
        z=record['z']
        path=[local((p[0],p[1],z))for p in record['xy']]
        idx=round(z/m['interval_m'])if m.get('interval_m')else 0
        contour_groups[int(idx%5==0)].append(path)
        start=len(contour_vs)
        contour_vs.extend(path)
        contour_edges.extend((start+i,start+i+1)for i in range(len(path)-1))
    if contour_vs:mesh(raw,'FL_CONTOURS',contour_vs,[],es=contour_edges,role='survey_contours')
    for i,paths in enumerate(contour_groups):
        strokes(relief,'Index contours' if i else 'Contours',paths,span*(.00075 if i else .00044),
                major if i else minor)
    if rim:
        for flag,name,color in [(-1,'Below A',blue),(1,'Above A',red),(0,'Level with A',muted)]:
            paths=[[a,b]for a,b,s in zip(rim_pts,rim_pts[1:],rim['signs'])if s==flag]
            if paths:
                obj=strokes(probe,name,paths,span*.0039,color)
                obj['fl_sign']=flag
    strokes(probe,'A-B · ground',[ab],span*.0023,navy)
    # Bevels above remain centered on the survey lines. Annotation graphics
    # are separate camera-facing objects and do not change any survey vertex.
    view=Vector((.53,-.84,1.20)).normalized()
    rot=view.to_track_quat('Z','Y')
    inv=rot.inverted()
    anchor=Vector(local(mid))
    projected=[inv@(Vector(p)-anchor)for p in base]
    x0,x1=min(v.x for v in projected),max(v.x for v in projected)
    y0,y1=min(v.y for v in projected),max(v.y for v in projected)
    px=max((x1-x0)/1305,(y1-y0)/1174,span/2600)
    width=2160*px
    center=anchor+rot@Vector(((x0+x1)*.5+px*314,(y0+y1)*.5+px*14,0))
    def camera(name,focal,q,scale):
        dat=bpy.data.cameras.new(name)
        dat.type='ORTHO'
        dat.ortho_scale=scale
        dat.clip_start=scale*.0001
        dat.clip_end=scale*12
        dat.passepartout_alpha=1.
        cam=add(rig,name,dat)
        cam.rotation_mode='QUATERNION'
        cam.rotation_quaternion=q
        cam.location=focal+q@Vector((0,0,scale*2))
        return cam
    cam=camera('01 | '+tr('地形与接水','Ground study'),center,rot,width)
    scene.camera=cam
    up=Vector((0,0,1)).to_track_quat('Z','Y')
    camera('02 | '+tr('垂直俯视 · 隐藏 05 和 06','Plan · hide 05 and 06'),anchor,up,span*1.73)
    sun=bpy.data.lights.new('Soft sun','SUN')
    sun.energy=.64
    sun.angle=.24
    lamp=add(rig,'Soft sun',sun)
    lamp.rotation_euler=Vector((.5,-.65,-1.4)).to_track_quat('-Z','Y').to_euler()
    lamp.location=center+Vector((0,0,width))
    def project(v):
        rel=inv@(Vector(v)-center)
        return (1080+rel.x/px,720-rel.y/px)
    def front(o,x,y,level):
        o.parent=cam
        o.location=((x-1080)*px,(720-y)*px,-width*1.14+level*px)
        o.visible_diffuse=False
        o.visible_glossy=False
        o.visible_transmission=False
        return o
    def flat(name,pts,color,col=caption,level=1):
        o=mesh(col,name,[(x*px,-y*px,0)for x,y in pts],[list(reversed(range(len(pts))))],color)
        return front(o,0,0,level)
    def rect(name,x,y,w,h,color):
        flat(name,[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],color)
    def disk(name,x,y,r,color,level,col=labels):
        flat(name,[(x+r*math.cos(math.tau*i/48),y+r*math.sin(math.tau*i/48))
                   for i in range(48)],color,col,level)
    lettering=[]
    def label(s,x,y,h,color=ink,strong=False,align='LEFT',col=caption,limit=None):
        s=str(s)
        data=bpy.data.curves.new('Label','FONT')
        data.body=s
        data.size=px*h
        data.align_x=align
        data.align_y='CENTER'
        data.resolution_u=5
        if face:data.font=bold if strong else face
        ob=add(col,'Label | '+s[:22],data,color)
        ob['text']=s
        front(ob,x,y,9)
        lettering.append((ob,limit))
    rect('Separator',1507,96,2,1248,mist)
    rect('Heading key',1572,100,12,33,teal)
    label('FLOWLINE    /    01',1607,116,34,teal,True)
    label(tr('原地面探查','Ground study'),1571,216,69,ink,True,limit=503)
    label(tr('分区','Parcel')+'  '+str(data['zone'])+'    /    '+tr('分块','Part')+f"  {data['part']:02d}",
          1573,297,36,muted,limit=495)
    rect('Rule',1571,351,502,2,mist)
    label(tr('地形高程   /   m','Ground elevation   /   m'),1571,414,35,ink,True)
    for n,material in enumerate(palette):
        rect('Elevation key',1571+n*502/len(palette),463,502/len(palette)+.01,29,material)
    label(f"{m['min_z']:.3f}",1571,538,34,ink,True)
    label(f"{m['max_z']:.3f}",2073,538,34,ink,True,'RIGHT')
    caption_step=tr('等高距 ','Interval ')+f"{m.get('interval_m') or 0:g} m"
    if not m['contours']:caption_step=tr('未绘等高线','No contours')
    label(caption_step,1571,597,31,muted)
    rect('Rule',1571,654,502,2,mist)
    label(tr('地面直线   /   A 至 B','Transect   /   A to B'),1571,721,36,ink,True)
    label(tr('水平距离','Plan length'),1571,790,32,muted)
    label(f"{line['length_m']:.2f} m",2073,790,35,ink,True,'RIGHT',limit=224)
    label(tr('高差  A - B','Drop  A - B'),1571,850,32,muted)
    label(f"{line['fall_m']:+.3f} m",2073,850,35,ink,True,'RIGHT',limit=224)
    rect('Rule',1571,913,502,2,mist)
    label(tr('花园周界   /   水平长度','Rim   /   plan length'),1571,974,35,ink,True)
    if rim:
        for k,(txt,key,material)in enumerate([(tr('低于 A','Below A'),'lower_m',blue),
                                              (tr('高于 A','Above A'),'higher_m',red),
                                              (tr('等于 A','Level with A'),'equal_m',muted)]):
            y=1043+k*55
            rect('Rim key',1571,y-7,36,14,material)
            label(txt,1632,y,32,material,True)
            label(f"{rim[key]:.2f} m",2073,y,32,ink,False,'RIGHT',limit=241)
    else:
        label(tr('缺少周界高程','Rim levels unavailable'),1571,1056,33,muted,limit=495)
    rect('Rule',1571,1212,502,2,mist)
    label(tr('原高程，竖向未夸大。','True scale in X, Y and Z.'),1571,1271,29,muted,limit=496)
    label(tr('高差不代表实际来水路径。','No flow path is inferred.'),1571,1322,29,red,True,limit=496)
    pa,pb=map(project,(ab[0],ab[-1]))
    # Show site +Y as projected in this view. World +Y need not be north.
    up2=inv@Vector((0.,1.,0.))
    du,dv=up2.x,-up2.y
    norm=math.hypot(du,dv)
    du,dv=du/norm,dv/norm
    nx,ny=87,77
    arrow=[(nx+du*u-dv*v,ny+dv*u+du*v) for u,v in
           ((32,0),(-15,13),(-7,0),(-15,-13))]
    flat('Axis +Y',arrow,ink,labels,3)
    label('+Y',nx+41,ny,36,ink,True,col=labels)
    label(tr('正交视图','Orthographic'),nx+125,ny,31,muted,col=labels)
    scenario=next((v for v in data.get('runs',[])if v.get('key')=='trial'),None)
    if scenario is not None:
        title=tr('硬地径流接入假设','Assumed routing share')+f"   {scenario['pct']:.3f}%"
        label(title,75,1365,35,ink,True,col=labels,limit=860)
    if line.get('excluded'):
        label(tr('探查线与禁改区重叠','Transect crosses an exclusion'),1455,1365,32,red,True,'RIGHT',labels,484)
    # Find an unobstructed side for both leaders. Dot centres are precisely
    # orthographic projections of the measured endpoints.
    corners=[project(p)for p in (rim_pts if rim else [])]
    reserved=[(15,14,457,122),(28,1319,1487,1432)]
    for tag,point,other,color,z in [('A',pa,pb,blue,line['points'][0][1]),
                                   ('B',pb,pa,teal,line['points'][-1][1])]:
        x,y=point
        disk(tag+' halo',x,y,12,white,6)
        disk(tag+' centre',x,y,8,color,7)
        cand=[]
        for dx in (100,-100,48,-48):
            for dy in (-98,98,-148,148):
                u=min(1250,max(60,x+dx if dx>0 else x+dx-171))
                v=min(1350,max(69,y+dy))
                r=(u-29,v-32,u+205,v+32)
                def inside(p):return r[0]<p[0]<r[2] and r[1]<p[1]<r[3]
                penalty=2000*sum(inside(p) for p in [point,other,*corners])
                penalty+=2000*sum(inside((pa[0]+i*(pb[0]-pa[0])/20,pa[1]+i*(pb[1]-pa[1])/20))
                                  for i in range(1,20))
                for left,top,right,bottom in reserved:
                    if u-29<right and u+205>left and v-32<bottom and v+32>top:penalty+=1.e5
                tx=u if x<u+86 else u+167
                cost=math.hypot(tx-x,v-y)+penalty+(.2 if dy>0 else 0)
                cand.append((cost,r,u,v,tx))
        _,box,u,v,tx=min(cand)
        reserved.append(box)
        leader=strokes(labels,'Leader '+tag,[[(x*px,-y*px,0),(tx*px,-v*px,0)]],px*1.6,color)
        front(leader,0,0,3)
        flat('Tag '+tag,[(u-24,v-25),(u+190,v-25),(u+190,v+25),(u-24,v+25)],white,labels,4)
        disk(tag,u,v,25,color,5)
        label(tag,u,v,37,white,True,'CENTER',labels)
        label(f'{z:.3f} m',u+38,v,32,color,True,'LEFT',labels,142)
    # Labels are attached to points on a few index lines only. They cannot
    # displace, resample or otherwise change the stored contour geometry.
    unit=m.get('interval_m') or 0
    stations=[project(v)for v in ab]
    avoid=[*corners,*stations]
    avoid.extend((pa[0]+i*(pb[0]-pa[0])/25,pa[1]+i*(pb[1]-pa[1])/25)for i in range(1,25))
    if unit:
        already=set()
        for record in m['contours']:
            z=record['z']
            if round(z/unit)%5 or z in already or len(already)>=5:continue
            track=[project(local((x,y,z)))for x,y in record['xy']]
            length=sum(math.dist(a,b)for a,b in zip(track,track[1:]))
            if length<270:continue
            for fraction in (.22,.78,.36,.64,.5):
                dist=fraction*length
                for a,b in zip(track,track[1:]):
                    d=math.dist(a,b)
                    if d>0 and d>=dist:break
                    dist-=d
                if d<=0:continue
                x=a[0]+dist/d*(b[0]-a[0]);y=a[1]+dist/d*(b[1]-a[1])
                if not 100<x<1380 or not 152<y<1270:continue
                if any(abs(x-u)<130 and abs(y-v)<90 for u,v in avoid):continue
                if any(x-89<r and x+89>l and y-44<bot and y+44>top
                       for l,top,r,bot in reserved):continue
                reserved.append((x-85,y-32,x+85,y+32))
                already.add(z)
                flat('Contour number',[(x-65,y-19),(x+65,y-19),(x+65,y+19),(x-65,y+19)],
                     white,labels,4)
                label(f'{z:.7g} m',x,y,29,ink,True,'CENTER',labels,115)
                break
    # Keep display labels portable without embedding or redistributing system
    # fonts. The original editable strings are stored in the text property.
    bpy.context.view_layer.update()
    for ob,limit in lettering:
        if limit and ob.dimensions.x>limit*px:
            ob.data.size*=limit*px/ob.dimensions.x
        ob.select_set(True)
    bpy.context.view_layer.objects.active=lettering[0][0]
    bpy.ops.object.convert(target='MESH',keep_original=False)
    for ob in bpy.context.selected_objects:ob.select_set(False)
    # Discard only transient generated font data in this new unsaved scene.
    for c in list(bpy.data.curves):
        if isinstance(c,bpy.types.TextCurve) and not c.users:bpy.data.curves.remove(c)
    for font in list(bpy.data.fonts):
        if font.filepath and font.filepath!='<builtin>':bpy.data.fonts.remove(font,do_unlink=True)
    raw.hide_render=True
    layer=bpy.context.view_layer.layer_collection.children[raw.name]
    layer.hide_viewport=True
    bpy.context.view_layer.objects.active=bands_obj
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.clip_start=width*.0001
                space.clip_end=width*20
                space.overlay.show_overlays=False
                space.shading.type='SOLID'
                space.shading.color_type='MATERIAL'
                space.shading.light='FLAT'
                space.shading.background_type='WORLD'
                space.region_3d.view_location=anchor
                space.region_3d.view_rotation=rot
                space.region_3d.view_distance=width*.86
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_camera_zoom=15.
            for space in area.spaces:
                if space.type!='FILE_BROWSER' or space.params is None:continue
                for k in range(1281,1,-1):space.params.directory=b'/'*k
                for k in range(255,-1,-1):space.params.filename='.'*k
    scene.world.color=swatch('#f9f8f2')[:3]
    memo=bpy.data.texts.new('01_README')
    memo.write(tr('01 量测组默认隐藏。启用后单独显示原始三角网、地面探查线、等高线和可用的花园周界。\n'
                  '02-04 是显示层。05 和 06 为相机注记，旋转视图或切换至俯视相机时可隐藏。\n'
                  '场地坐标 = 模型坐标 + fl_xyz_offset_m，单位米。高差不确定实际接水。\n',
                  'Enable collection 01 separately to measure the TIN and survey edges.\n'
                  '02-04 are display layers. Hide 05 and 06 when orbiting or using the plan camera.\n'
                  'Site XYZ = model XYZ + fl_xyz_offset_m (m). Levels do not establish a drainage connection.\n'))
    memo.write('XYZ offset / m: '+str(offset)+'\n')
    memo.write('Relief.json SHA-256: '+sha+'\n')
    source=bpy.data.texts.new('Survey.json')
    source.write(json.dumps({k:data.get(k)for k in ('zone','part','units','garden','line','rim','triangles')},
                            ensure_ascii=False,separators=(',',':')))
    return {'zone':data['zone'],'triangles':len(t),'bands':len(bands),'contours':len(m['contours']),
            'rim_segments':len(rim['signs'])if rim else 0,'offset':offset,'language':'zh'if zh else'en'}


def main():
    import bpy
    a=sys.argv[sys.argv.index('--')+1:]
    require(len(a)==3 and a[2]in('zh','en'),'Expected Relief.json, new .blend and zh/en')
    src,dest=map(Path,a[:2])
    require(src.is_file()and src.suffix.lower()=='.json' and 0<src.stat().st_size<=128*1024*1024,
            'Invalid source')
    require(dest.suffix.lower()=='.blend'and not dest.exists()and not dest.is_symlink()
            and dest.parent.is_dir(),'Use an unused .blend filename')
    raw=src.read_bytes()
    data=json.loads(raw)
    check(data)
    result=setup(data,a[2],hashlib.sha256(raw).hexdigest())
    require(not dest.exists() and not dest.is_symlink(),'Destination already exists')
    bpy.context.preferences.filepaths.save_version=0
    outcome=bpy.ops.wm.save_as_mainfile(filepath=str(dest.resolve()),compress=True,
                                      relative_remap=False,copy=True)
    require('FINISHED'in outcome and dest.is_file(),'Unable to save Relief.blend')
    print('FLOWLINE_RELIEF '+json.dumps(result,ensure_ascii=True))


if __name__=='__main__':
    main()
