"""Read a verified Route.json and save an independent FL_SECTION scene.
The same source doubles as an offline Blender worker. Freeze it as a .py data file.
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

from datetime import datetime, timedelta
import struct

COLLECTION='FL_SECTION'
MAX_BYTES=96*1024*1024
LIMIT=200000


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


def generate(blender,source,data_path,dest):
    """Use the supplied Blender executable to produce a new, standalone .blend.

    Never saves over an existing path. Return a JSON-serializable audit.
    """
    if not blender:
        raise FileNotFoundError('请选择 Blender / Locate Blender')
    exe,src,route,target=map(Path,(blender,source,data_path,dest))
    worker=Path(__file__).resolve().with_name('story_blend.py')
    for path in (exe,src,route,worker):
        if not path.is_file():
            raise FileNotFoundError(path)
    _check(src.suffix.lower()=='.blend' and route.suffix.lower()=='.json' and
           not src.is_symlink() and not route.is_symlink(),
           '请选择原始 BLEND 和剖面 JSON','Choose the original BLEND and route JSON')
    _check(target.suffix.lower()=='.blend' and not target.exists() and not target.is_symlink()
           and target.parent.is_dir(),'请另存到未使用的 .blend 路径','Choose a new .blend path',target)
    _check(0<route.stat().st_size<=MAX_BYTES,'剖面文件大小超限','Invalid route file size')
    src=src.resolve()
    route=route.resolve()
    fingerprints=[_sha(src),_sha(route)]
    with tempfile.TemporaryDirectory(prefix='flowline-section-') as work:
        tmp=Path(work)
        cmd=[str(exe.resolve()),'--background','--offline-mode','--factory-startup','--disable-autoexec',
             '--python-exit-code','3','--python',str(worker),'--','FLOWLINE_ROUTE',str(src),str(route),str(tmp)]
        env=dict(os.environ,TEMP=work,TMP=work,TMPDIR=work,PYTHONDONTWRITEBYTECODE='1')
        log=tmp/'run.log'
        with log.open('wb') as f:
            run=subprocess.run(cmd,cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=600,env=env,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if (tmp/'error.json').is_file():
            raise ValueError(json.loads((tmp/'error.json').read_text('utf8')))
        if run.returncode or not (tmp/'audit.json').is_file() or not (tmp/'Section.blend').is_file():
            raise RuntimeError('Blender 剖面生成失败 / Blender route failed · '+
                               log.read_text('utf8',errors='replace')[-1200:])
        audit=json.loads((tmp/'audit.json').read_text('utf8'))
        _check(fingerprints==[_sha(src),_sha(route)] and audit['sha256']==fingerprints[0],
               '读取期间场地或剖面已变动','Source or route changed while reading')
        with (tmp/'Section.blend').open('rb') as f,target.open('xb') as result:
            shutil.copyfileobj(f,result,1024*1024)
    return audit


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


def _packet(path,source):
    def unique(seq):
        result={}
        for k,v in seq:
            _check(k not in result,'数据含重复键','Duplicate JSON key',k)
            result[k]=v
        return result
    _check(0<path.stat().st_size<=MAX_BYTES,'剖面文件过大','Oversize route file')
    data=json.loads(path.read_text('utf-8-sig'),object_pairs_hook=unique)
    _check(data.get('schema')=='Flowline.route/1' and data['units']=='m'
           and data['side'] in ('A','B') and data['lang'] in ('en','zh') and _digest(data['study_sha256'])
           and isinstance(data['inputs'],list) and len(data['inputs'])==2,
           '剖线参数或单位不正确','Invalid section format or units')
    _check(_digest(data['source_sha256']) and data['source_sha256']==_sha(source),
           '源模型已更改或版本不符','Source model changed or incorrect version')
    s,m=data['section'],data['measures']
    _check(s['units']=='m' and s['zone_id']==m['zone'] and 0<len(s['segments'])<=LIMIT and
           all(isinstance(s[k],list) and len(s[k])==2 and all(map(_number,s[k])) for k in ('a','b','target'))
           and all(_number(s[k]) for k in ('length_m','target_d','target_z','min_z','max_z','selected_weighted_m'))
           and 0<s['length_m'] and abs(math.dist(s['a'],s['b'])-s['length_m'])<=1.e-5,
           '剖线坐标无效','Invalid section geometry')
    gaps=[]
    end=weighted=0.
    hit=False
    for r in s['segments']:
        _check(all(_number(r[k]) for k in ('d0','d1','z0','z1')) and end<=r['d0']<r['d1']
               and type(r['alpha']) is int and 0<=r['alpha']<=255 and isinstance(r['id'],str),
               '剖线段混叠或参数无效','Overlapping or invalid section segments')
        if end<r['d0']:gaps.append([end,r['d0']])
        end=r['d1']
        if r['id']==s['zone_id'] and r['alpha']:
            span=end-r['d0']
            weighted+=span*r['alpha']/255
            if r['d0']<=s['target_d']<=end:
                z=r['z0']+(r['z1']-r['z0'])*((s['target_d']-r['d0'])/span)
                hit|=abs(z-s['target_z'])<1.e-6
    _check(s['segments'][0]['d0']==0 and end==s['length_m'] and s['gaps']==gaps and hit and
           math.dist(_xyz(s,s['target_d'],s['target_z'])[:2],s['target'])<=1.e-5 and
           abs(s['selected_weighted_m']-weighted)<=1.e-6 and
           min(min(r['z0'],r['z1']) for r in s['segments'])==s['min_z'] and
           max(max(r['z0'],r['z1']) for r in s['segments'])==s['max_z'],
           '剖线与标注不一致','Section labels disagree with geometry')
    _check(type(m['report']) is int and m['report']==m['index']+1 and 1<=m['report']<=m['samples']
           and type(m['step_s']) is int and m['step_s']>0 and
           datetime.fromisoformat(m['start'])+timedelta(seconds=m['step_s']*m['index'])==datetime.fromisoformat(m['time']),
           '报告时刻与编号不符','Report and timestamp disagree')
    for k in ('zone_values','system'):
        row=m[k]
        a,b=row['a']['value'],row['b']['value']
        _check(_number(a) and _number(b) and _number(row['difference']) and
               abs(b-a-row['difference'])<=1.e-6,'流量数据无效','Invalid flow data')
    return data


def _xyz(s,d,z):
    return tuple(a+(b-a)*(d/s['length_m']) for a,b in zip(s['a'],s['b']))+(z,)


def _verify(scene,data):
    """Test the registered XYZ against the same source triangles used for export."""
    from mathutils.bvhtree import BVHTree
    s,m=data['section'],data['measures']
    src={}
    for obj in scene.objects:
        if obj.type!='MESH' or not obj.get('swmm_zone'):continue
        name=obj.get('SWMM_ID')
        _check(name and name not in src and obj.visible_get() and not obj.modifiers and
               all(obj.matrix_world[i][j]==float(i==j) for i in range(3) for j in range(3)),
               '地形有重复、隐藏或无效变换','Check terrain IDs, visibility or transforms',obj.name)
        src[name]=obj
    _check(all(r['id'] in src for r in s['segments']) and scene['FLOW_UNITS']==m['flow'],
           '地形分区或流量单位不对应','Mismatched terrain IDs or flow units')
    selected=src[s['zone_id']]
    side=data['side'].lower()
    value=m['zone_values'][side]['value']
    pct=m['subtotal']['before' if side=='a' else 'after']
    _check(_number(selected.get('swmm_imperv')) and abs(selected['swmm_imperv']-pct)<1.e-5,
           '选区不透水率与方案不符','Imperviousness does not match this scenario')
    times=json.loads(scene['SWMM_TIME'])
    frame=0
    if m['time'] in times:
        index=times.index(m['time'])
        frame=index+2
        values=selected.get('RUNOFF_SERIES',())
        _check(times.count(m['time'])==1 and len(values)==len(times) and frame<=scene.frame_end
               and math.isclose(values[index],value,rel_tol=2.e-6,abs_tol=1.e-6),
               '模型报告时刻或选区流量不匹配','Mismatch in model time or catchment runoff')
    else:
        _check(len(times)<m['samples'] and all(m['start']<=t<=m['last'] for t in times),
               '模型报告时刻不匹配','Report timestamp absent from this model')
    vertices=[]
    groups={}
    for i,r in enumerate(s['segments']):
        v=[_xyz(s,r['d'+j],r['z'+j]) for j in '01']
        vertices.append(v)
        groups.setdefault(r['id'],[]).append((i,r,v))
    maximum=0.
    for key,rows in groups.items():
        obj=src[key]
        pos=tuple(obj.matrix_world.translation)
        mesh=obj.data
        mesh.calc_loop_triangles()
        pts=[tuple(v.co) for v in mesh.vertices]
        faces=[tuple(t.vertices) for t in mesh.loop_triangles]
        tree=BVHTree.FromPolygons(pts,faces,all_triangles=True)
        tolerance=max(2.e-5,max(max(map(abs,p)) for p in pts)*4.e-7)
        for i,r,(a,b) in rows:
            for t in (0.,.25,.5,.75,1.):
                p=tuple((u-o)*(1-t)+(v-o)*t for u,v,o in zip(a,b,pos))
                _,_,face,error=tree.find_nearest(p)
                _check(face is not None and error<=tolerance,'剖线偏离地形','Section off terrain',key)
                maximum=max(maximum,error)
    return src,groups,vertices,frame,maximum


def _link(bpy,group,name,mesh):
    obj=bpy.data.objects.new(name,mesh)
    group.objects.link(obj)
    obj['swmm_role']='analysis_overlay'
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False
    obj.visible_transmission=False
    return obj


def _survey(bpy,group,src,groups):
    """Independent measured edge per interval; no bridging or visual offsets."""
    for key,rows in groups.items():
        origin=tuple(src[key].matrix_world.translation)
        mesh=bpy.data.meshes.new('XYZ · '+key)
        pts=[tuple(v-o for v,o in zip(p,origin)) for _,r,ends in rows for p in ends]
        mesh.from_pydata(pts,[(i,i+1) for i in range(0,len(pts),2)],[])
        mesh.update()
        for field,kind,values in [
            ('FL_SEQUENCE','INT',[i+1 for i,_,_ in rows]),
            ('FL_ALPHA_255','INT',[r['alpha'] for _,r,_ in rows]),
            ('FL_D0_M','FLOAT',[r['d0'] for _,r,_ in rows]),
            ('FL_D1_M','FLOAT',[r['d1'] for _,r,_ in rows])]:
            mesh.attributes.new(field,kind,'EDGE').data.foreach_set('value',values)
        obj=_link(bpy,group,'FL · XYZ · '+key,mesh)
        obj.location=origin
        obj['FL_ZONE']=key
        obj['FL_ROLE']='SURVEY'
        obj['FL_XYZ_M']=json.dumps([[i+1,a,b,r['alpha']] for i,r,(a,b) in rows],separators=(',',':'))
        obj.hide_render=True
        obj.color=(.04,.12,.27,1)
        obj.show_in_front=True


def _compose(bpy,scene,data,root,src,segments,frame):
    """A parallel projection and a separate scaled profile for the same transect."""
    from mathutils import Vector
    s,m=data['section'],data['measures']
    side=data['side']
    key=s['zone_id']
    def collection(label):
        group=bpy.data.collections.new('FL · '+label)
        root.children.link(group)
        return group
    ribbons=collection('01b  On-site strokes')
    artwork=collection('02  Transect')
    chart=collection('03  Profile')
    typegroup=collection('04  Lettering')
    studio=collection('05  Section camera')
    old=scene.camera
    _check(old and old.data.type=='ORTHO','需要原始轴测相机','Expected an axonometric camera')
    # Keep the original camera, detail vignette and its titles intact but hidden.
    for c in scene.collection.children:
        if c.name[:2] in ('07','08','12','14') or c.name[:2]=='03' and not frame:
            c.hide_viewport=c.hide_render=True
        # The detail vignette includes sedges and roots linked to the
        # planting layer but parented to its section controller.
        if c.name[:2]=='14':
            for controller in c.objects:
                if controller.type=='EMPTY':
                    for child in controller.children_recursive:
                        child.hide_viewport=child.hide_render=True
    camera=_link(bpy,studio,'FL · Section camera',old.data.copy())
    camera.rotation_mode='QUATERNION'
    q=old.matrix_world.to_quaternion()
    camera.rotation_quaternion=q
    inv=q.inverted()
    # Reframe from true surface extents, including metre grids far from the origin.
    pivot=tuple(src[key].matrix_world.translation)
    def local(p):
        return inv@Vector(tuple(a-b for a,b in zip(p,pivot)))
    bounds=[local(tuple(x+y for x,y in zip(v.co,o.matrix_world.translation)))
            for o in src.values() for v in o.data.vertices]
    lo,hi=[Vector([fn(p[i] for p in bounds) for i in range(3)]) for fn in (min,max)]
    px=max((hi.x-lo.x)/1210,(hi.y-lo.y)/806,(hi.z-lo.z)/1200)
    width=px*2000
    focus=(hi+lo)*.5+Vector((289*px,0,0))
    camera.location=Vector(pivot)+q@(focus+Vector((0,0,width*2)))
    camera.data.ortho_scale=width
    camera.data.clip_start=width*.00005
    camera.data.clip_end=width*15
    scene.camera=camera
    scene.render.resolution_y=round(scene.render.resolution_x*.655)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                if space.use_local_camera:space.camera=camera
                space.overlay.show_overlays=False
                space.shading.type='SOLID'
                space.shading.color_type='MATERIAL'
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_camera_zoom=10.
    def xy(p):
        v=local(p)-focus
        return 1000+v.x/px,655-v.y/px
    fonts=Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'
    loaded=[bpy.data.fonts.load(str(font),check_existing=False) for font in
            (fonts/'msyh.ttc',fonts/'msyhbd.ttc') if font.is_file()]
    zh=bool(loaded) and data['lang']=='zh'
    def t(a,b):return a if zh else b
    palette={}
    def material(code):
        if code not in palette:
            col=[int(code[j:j+2],16)/255 for j in (0,2,4)]
            col=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in col]+[1.]
            mt=bpy.data.materials.new('FL · '+code)
            mt.diffuse_color=col
            mt.use_nodes=True
            tree=mt.node_tree
            node=tree.nodes.new('ShaderNodeEmission')
            node.inputs[0].default_value=col
            tree.links.new(node.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
            palette[code]=mt
        return palette[code]
    ink,mid,line,navy,copper,green,white,sky,peach=(
        '163B38','48645F','B4C6BE','284A7A','B64A21','09766B','FFFFFA','DAE8E1','EFD6C4')
    def front(o,x,y,depth,col):
        o.parent=camera
        o.location=((x-1000)*px,(655-y)*px,-width*.42+depth*px)
        o.data.materials.append(material(col))
        o.color=material(col).diffuse_color
        o['FL_ROLE']='ANNOTATION'
        return o
    def shape(name,pts,c,level=1,g=chart):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(x*px,-y*px,0) for x,y in pts],[],[list(reversed(range(len(pts))))])
        mesh.update()
        return front(_link(bpy,g,'FL · '+name,mesh),0,0,level,c)
    def rect(x,y,w,h,c,depth=1):shape('Rule',[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],c,depth)
    def circle(x,y,r,c,depth=5):
        shape('Locator',[(x+r*math.cos(a*math.pi/20),y+r*math.sin(a*math.pi/20)) for a in range(40)],c,depth,artwork)
    def label(body,x,y,size,c=ink,bold=False,align='LEFT',maxw=0):
        body=' '.join(str(body).split())
        f=bpy.data.curves.new('Section lettering','FONT')
        f.body=body
        f.align_x=align
        f.align_y='CENTER'
        if loaded:f.font=loaded[-1 if bold else 0]
        f.size=size*px*1.05
        o=front(_link(bpy,typegroup,'FL · '+body[:24],f),x,y,13,c)
        o['FL_TEXT']=body
        if maxw:o['FL_WIDTH']=maxw
    # Group strips by colour rather than making an object per face.
    strips={}
    def band(first,second,w,c,depth,g):
        x,y=first
        dx,dy=second[0]-x,second[1]-y
        distance=math.hypot(dx,dy)
        if distance<1.e-6:return
        u,v=-dy*w/(2*distance),dx*w/(2*distance)
        pts,faces=strips.setdefault((c,depth,g),([],[]))
        faces.append(tuple(range(len(pts)+3,len(pts)-1,-1)))
        pts.extend((a*px,-b*px,0) for a,b in [(x-u,y-v),(x+dx-u,y+dy-v),(x+dx+u,y+dy+v),(x+u,y+v)])
    def paint(alpha):
        if not alpha:return navy
        orange='EC652D'
        return ''.join(f'{round(int(peach[i:i+2],16)*(1-alpha/255)+int(orange[i:i+2],16)*alpha/255):02X}' for i in (0,2,4))
    # Ground-level strokes remain legible when orbiting outside the camera.
    # Use a finite visual width with no extension at the ends of an interval.
    # The exact XYZ centre lines live in the separate measured edge collection.
    dx,dy=[(b-a)/s['length_m'] for a,b in zip(s['a'],s['b'])]
    displays={o.get('SWMM_ID'):o for o in scene.objects if o.get('DISPLAY_COPY_OF')}
    ribbon_parts={}
    for (a,b),r in zip(segments,s['segments']):
        points,faces,alpha=ribbon_parts.setdefault(r['id'],([],[],[]))
        faces.append(tuple(range(len(points),len(points)+4)))
        alpha.append(r['alpha'])
        radius=(4. if r['alpha'] else 1.7)*px
        origin=src[r['id']].matrix_world.translation
        for p,k in ((a,-1),(b,-1),(b,1),(a,1)):
            points.append(((p[0]-origin.x)-k*radius*dy,(p[1]-origin.y)+k*radius*dx,p[2]-origin.z))
    for zone,(points,faces,alpha) in ribbon_parts.items():
        mesh=bpy.data.meshes.new('Ground strokes')
        mesh.from_pydata(points,[],faces)
        mesh.update()
        slots={}
        for face,a in zip(mesh.polygons,alpha):
            if a not in slots:
                slots[a]=len(slots)
                mesh.materials.append(material(paint(a)))
            face.material_index=slots[a]
        mesh.attributes.new('FL_ALPHA_255','INT','FACE').data.foreach_set('value',alpha)
        o=_link(bpy,ribbons,'FL · On-site · '+zone,mesh)
        o['FL_ZONE']=zone
        o['FL_ROLE']='STROKE'
        o.location=src[zone].matrix_world.translation
        lift=.04+max(0.,displays.get(zone,src[zone]).matrix_world.translation.z-o.location.z)
        o.location.z+=lift
        o['FL_LIFT_M']=lift
    # End labels point outwards from the cut. All distances are from A.
    start,end=xy(segments[0][0]),xy(segments[-1][1])
    tx,ty=xy((*s['target'],s['target_z']))
    dist=max(.001,math.dist(start,end))
    ux,uy=(end[0]-start[0])/dist,(end[1]-start[1])/dist
    for (a,b),r in zip(segments,s['segments']):
        a,b=xy(a),xy(b)
        w=14 if r['alpha'] else 6.
        band(a,b,w+5,white,2,artwork)
        band(a,b,w,paint(r['alpha']),3,artwork)
    for (x,y),sign,title in [(start,-1,'A'),(end,1,'A′' if loaded else "A'")]:
        xx,yy=x+ux*sign*46,y+uy*sign*46
        band((x,y),(xx,yy),2.6,navy,4,artwork)
        circle(x,y,8,white,5)
        circle(x,y,5,navy,6)
        circle(xx,yy,26,white,6)
        circle(xx,yy,23,navy,7)
        label(title,xx,yy-1,28,white,True,'CENTER')
    nx,ny=uy,-ux
    if ny>0 or ty<340:nx,ny=-nx,-ny
    xx,yy=tx+nx*75,ty+ny*75
    if not 108<xx<1310 or not 204<yy<1110:xx,yy=tx-nx*75,ty-ny*75
    band((tx,ty),(xx,yy),5,white,5,artwork)
    band((tx,ty),(xx,yy),2.6,copper,6,artwork)
    circle(tx,ty,13,white,7)
    circle(tx,ty,9,copper,8)
    circle(tx,ty,3,white,9)
    circle(xx,yy,35,white,9)
    circle(xx,yy,32,copper,10)
    label(key,xx,yy-1,29,white,True,'CENTER',51)
    # Header, date and report bookmark.
    accent=navy if side=='A' else green
    rect(70,56,91,91,accent)
    label(side,115,99,61,white,True,'CENTER')
    label(t('地形剖切与径流定位','Terrain transect and runoff'),192,78,47,ink,True,maxw=1040)
    baseline=t('原方案','Reference') if side=='A' else t('改造方案','Revision')
    label(baseline+'    /    '+key+'    /    '+t('模型坐标，单位为米','Model coordinates in metres'),193,131,23,mid,maxw=1060)
    label(t('保存时刻','SAVED REPORT')+f"    {m['report']:02d} / {m['samples']}",1925,72,23,mid,False,'RIGHT')
    label(m['time'].replace('T','   '),1925,121,35,ink,True,'RIGHT')
    rect(70,181,1855,1.5,line)
    rect(1404,224,1.5,865,line)
    # Actual station / elevation profile, visibly broken at every missing interval.
    x0,x1=1450,1924
    length=s['length_m']
    relief=s['max_z']-s['min_z']
    sx=(x1-x0)/length
    ve=float(f'{152/(relief*sx):.2g}') if relief else 1.
    label(t('地形剖面','Terrain profile'),x0,248,32,ink,True)
    label(f'{length:,.1f} m',x1,248,27,navy,True,'RIGHT',180)
    label(t('高程','Z')+f"    {s['min_z']:.2f} – {s['max_z']:.2f} m",x0,301,20,mid,maxw=304)
    label(t('竖向 ','Vertical ')+f'×{ve:g}',x1,301,20,mid,False,'RIGHT',157)
    def profile(d,z):return x0+d*sx,444-(z-(s['min_z']+s['max_z'])/2)*ve*sx
    fills,faces=[],[]
    for r in s['segments']:
        a,b=[profile(r['d'+k],r['z'+k]) for k in '01']
        faces.append(tuple(range(len(fills)+3,len(fills)-1,-1)))
        fills.extend((x*px,-y*px,0) for x,y in [a,b,(b[0],550),(a[0],550)])
        band(a,b,11 if r['alpha'] else 4,paint(r['alpha']),3,chart)
    mesh=bpy.data.meshes.new('Profile')
    mesh.from_pydata(fills,[],faces)
    mesh.update()
    front(_link(bpy,chart,'FL · Profile',mesh),0,0,1,sky)
    px0,py0=profile(s['target_d'],s['target_z'])
    circle(px0,py0,10,white,5)
    circle(px0,py0,6,copper,6)
    rect(x0,549,x1-x0,1.5,line,2)
    label('A',x0,576,22,navy,True)
    label('A′' if loaded else "A'",x1,576,22,navy,True,'RIGHT')
    label(key+f"    /    Z  {s['target_z']:.2f} m",(x0+x1)/2,576,22,copper,True,'CENTER',365)
    label(t('选区笔触加权长度','Weighted length in zone'),x0,630,22,mid)
    label(f"{s['selected_weighted_m']:,.2f} m",x1,630,25,copper,True,'RIGHT',185)
    rect(x0,682,x1-x0,1.5,line)
    label(t('同刻径流','Runoff at report'),x0,737,32,ink,True)
    label(m['unit'],x1,737,24,mid,False,'RIGHT')
    for i,(field,caption) in enumerate([('zone_values',key),('system',t('系统','System'))]):
        y=831+i*133
        row=m[field]
        label(caption,x0,y,28,ink,True,maxw=178)
        label(f"{row[side.lower()]['value']:,.2f}",x1,y,46,accent,True,'RIGHT',273)
        label(t('方案差值','Change')+'    B − A',x0,y+48,21,mid)
        label(f"{row['difference']:+,.2f}",x1,y+48,24,ink,True,'RIGHT',219)
    label(t('流量与剖面标注固定在所选时刻。','Labels refer to the saved report.'),x0,1085,20,mid,maxw=474)
    rect(70,1146,1855,1.5,line)
    rect(72,1202,56,6,navy)
    label(t('剖线','Transect'),146,1204,24,ink)
    rect(328,1198,56,13,paint(255))
    label(t('笔触权重','Paint weight'),403,1204,24,ink)
    if frame:
        stops=(['E5E4CD','C6D5B8','99BEA1','6D9F8D','457D76','23594F'] if
               scene.get('PRESENTATION')=='landscape' else
               ['DEF1DF','A1DDC7','52B5AD','1E838E','17607A','12425D'])
        maximum=max(float(o.get('swmm_result') or 0) for o in src.values())
        label(t('本方案径流','Runoff scale')+'    0',747,1204,22,ink,False,'RIGHT',173)
        for i,color in enumerate(stops):rect(765+47*i,1198,47,14,color)
        label(f"{maximum:,.2f} {m['unit']}",1063,1204,22,ink,maxw=191)
    label(t('剖面留白为地形缺口。植被与设施位置仅供示意。','Profile gaps indicate missing terrain. Planting and facilities are illustrative.'),72,1252,19,mid,maxw=1030)
    status=(t('地表颜色随时间轴切换','Surface colours follow the timeline') if frame else
            t('此时刻未存入动画，已隐藏结果着色','No matching frame. Result colours hidden.'))
    label(status,1925,1204,24,ink,True,'RIGHT')
    label(('FRAME   '+str(frame)+'    /    ' if frame else '')+m['time'].replace('T','   '),1925,1251,21,mid,False,'RIGHT')
    for (col,depth,g),(points,faces) in strips.items():
        mesh=bpy.data.meshes.new('Section')
        mesh.from_pydata(points,[],faces)
        mesh.update()
        front(_link(bpy,g,'FL · Section · '+col,mesh),0,0,depth,col)
    # Convert the lettering to self-contained outlines. No font dependency
    # survives into the saved file and no system font is distributed.
    ctx=bpy.context
    ctx.view_layer.update()
    selected=list(ctx.selected_objects)
    active=ctx.view_layer.objects.active
    for o in selected:o.select_set(False)
    for o in typegroup.objects:
        if o.get('FL_WIDTH') and o.dimensions.x>o['FL_WIDTH']*px:
            o.scale.x=o['FL_WIDTH']*px/o.dimensions.x
        o.select_set(True)
    ctx.view_layer.objects.active=typegroup.objects[0]
    bpy.ops.object.convert(target='MESH',keep_original=False)
    for font in loaded:bpy.data.fonts.remove(font,do_unlink=True)
    for o in list(ctx.selected_objects):o.select_set(False)
    for o in selected:o.select_set(True)
    ctx.view_layer.objects.active=active
    return camera


def _run(source,route,tmp):
    import bpy
    _check(bpy.app.background and not bpy.app.online_access,
           '请以离线后台模式运行','Offline background required')
    data=_packet(route,source)
    status=bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=True,use_scripts=False)
    _check('FINISHED' in status and Path(bpy.data.filepath).resolve()==source,
           '打开场地失败','Could not open source model')
    ctx=bpy.context
    scene=ctx.scene
    _check('FLOWLINE_GUIDE' in scene and scene.get('SOURCE_UNITS')=='metres' and
           scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1. and
           COLLECTION not in bpy.data.collections and not bpy.data.libraries and
           'FL_DESEAL' not in bpy.data.collections and not bpy.utils.blend_paths(absolute=False),
           '仅支持独立的原始米制场景','Use a standalone original design in metres')
    src,groups,segments,frame,error=_verify(scene,data)
    m=data['measures']
    if frame:scene.frame_set(frame)
    root=bpy.data.collections.new(COLLECTION)
    root.color_tag='COLOR_05'
    scene.collection.children.link(root)
    survey=bpy.data.collections.new('FL · 01  XYZ / metres')
    root.children.link(survey)
    _survey(bpy,survey,src,groups)
    camera=_compose(bpy,scene,data,root,src,segments,frame)
    side=data['side']
    audit=dict(blender=bpy.app.version_string,online=bpy.app.online_access,collection=COLLECTION,
               sha256=data['source_sha256'],study_sha256=data['study_sha256'],camera=camera.name,
               side=side,zone=m['zone'],report=m['report'],time=m['time'],unit=m['unit'],
               zone_flow=m['zone_values'][side.lower()]['value'],system_flow=m['system'][side.lower()]['value'],
               frame=frame,segments=len(segments),gaps=len(data['section']['gaps']),max_error_m=error)
    for field,v in audit.items():root['FL_'+field.upper()]=v
    scene['FL_SECTION']=json.dumps(audit,ensure_ascii=False,allow_nan=False)
    guide=bpy.data.texts.new('FL_SECTION · 剖线 / Transect')
    guide.write("""FL_SECTION
01  每条边是有地形数据的一段，世界坐标以米为单位，无高程偏移。每条边的 FL_ALPHA_255 保存笔触权重，
    FL_SEQUENCE 保存剖线顺序。对象的 FL_XYZ_M 属性记录未量化的 XYZ，FL_ZONE 是所属分区。
01b  可环绕查看的地面线带，显示时比结果面高 0.04 米。真实测线在 01 中。
02–05  相机注记、图例、剖面和相机。白边与宽度仅供识别，橙色标示笔触，空白段缺少地形。
角标为固定的报告时刻和流量。切换时间轴只更新地表着色。报告时刻未存入原始动画时隐藏着色。
场地着色沿用本方案色标。原版式、植被和设施完整保存在源 Landscape.blend。

01  One edge per measured interval at true world XYZ in metres. Edge attributes store paint alpha and
    sequence. FL_XYZ_M preserves the unrounded coordinates. FL_ZONE identifies the catchment.
01b  Orbitable ground strokes are 0.04 m above the display. For measurements use 01.
02–05  Camera annotations, chart and view. The outline is graphical. Orange marks paint.
The callouts are fixed to the saved report. Only surface colour follows playback. Colours are
hidden if the exact report was not retained. Surface colours use this scenario's scale.
Open the original Landscape.blend for its initial layout, planting and detail vignette.
""")
    scene.render.filepath='//Flowline_'
    neutral_browser_defaults(bpy)
    ctx.view_layer.update()
    target=tmp/'Section.blend'
    _check(not target.exists() and not bpy.utils.blend_paths(absolute=False),
           '检测到外部路径或重复文件','External paths or duplicate file')
    status=bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True,relative_remap=False,compress=True)
    _check('FINISHED' in status and target.is_file(),'无法另存场景','Could not save new scene')
    (tmp/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,allow_nan=False),'utf8')


if __name__=='__main__' and sys.argv[-5:-3]==['--','FLOWLINE_ROUTE']:
    source,route,tmp=map(Path,sys.argv[-3:])
    try:
        _run(source,route,tmp)
    except Exception as exc:
        (tmp/'error.json').write_text(json.dumps(str(exc),ensure_ascii=False),'utf8')
        raise



