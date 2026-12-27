"""Metric section comparison. Shared, pure geometry and a Blender background entry."""
from __future__ import annotations
from pathlib import Path
import base64, hashlib, json, math, os, random, re, sys

SCHEMA='Flowline.section-cut/1'
BLUE='#247999'
SOIL='#bf7f4d'
GREEN='#55875c'
INK='#164440'
PAPER='#faf9f3'
FADE='#4f6963'
RUST='#a0522d'
LINE='#bad0c3'
VIEW=(.155,-1,.343)


def need(ok,msg='请核对花园分区、面积和三档构造参数 / Check parcel, areas and section values'):
    if not ok:raise ValueError(msg)


def number(v,lo,hi):
    return type(v)in(int,float) and lo<=v<=hi and math.isfinite(v)


def packet(doc,en=False):
    """Keep only values that the illustration needs. Never send a file path or model code."""
    info=doc['info']
    zone=doc['zone']
    need(isinstance(zone,str)and 0<len(zone)<=64 and zone.strip()==zone and
         not re.search(r'[\x00-\x1f\ud800-\udfff]',zone))
    need(zone==info.get('zone',zone) and len(doc['runs'])==3)
    picks=doc.get('picks')
    if picks is None:picks=[r.get('index')for r in doc['runs']]
    index_error='请核对构造九格索引 / Check the nine-cell scenario indices'
    need(isinstance(picks,(list,tuple))and len(picks)==3 and
         all(type(k)is int and 0<=k<9 for k in picks)and len(set(picks))==3,index_error)
    fields=('unit_area_m2','unit_count','garden_m2','porosity','void_fraction','conductivity_mmh')
    p={k:info[k] for k in fields}
    n=p['unit_count']
    need(type(n)is int and 1<=n<=10000000 and number(p['unit_area_m2'],1.e-7,1.e10)and
         number(p['garden_m2'],1.e-7,1.e12)and
         math.isclose(n*p['unit_area_m2'],p['garden_m2'],abs_tol=n*5.1e-5,rel_tol=1.e-6))
    need(number(p['porosity'],0,1)and number(p['void_fraction'],0,1)and
         number(p['conductivity_mmh'],0,1.e8))
    out=[]
    for idx,row in zip(picks,doc['runs']):
        need('index'not in row or (type(row['index'])is int and row['index']==idx),index_error)
        need(number(row['height_mm'],10-1.e-7,1000+1.e-7)and
             number(row['soil_mm'],50-1.e-7,3000+1.e-7),
             '三维图支持表层 10–1000 mm 和土层 50–3000 mm / Input outside the model display range')
        need(number(row['peak_lps'],0,1.e12)and number(row['surface_m3'],0,1.e12))
        r={k:row[k]for k in ('height_mm','soil_mm','peak_lps','surface_m3')}
        r['index']=idx
        r['risk']=bool(row.get('risk')or row.get('worse')or row.get('risk_notes') or
                       row.get('unconverged_pct') or row.get('issues') or row.get('flooded'))
        out.append(r)
    return dict(schema=SCHEMA,zone=zone,en=bool(en),info=p,runs=out,picks=list(picks))


def names(doc,en):
    roles=('Baseline' if en else '基准','A','B')
    return [f'{role} {idx+1:02d}'for role,idx in zip(roles,doc['picks'])]


def prefix(doc,i):
    return 'FL_'+('BASE','A','B')[i]+f"_{doc['picks'][i]+1:02d}_"


def pretty(v):
    if not v:return '0'
    return f'{v:,.6f}'.rstrip('0').rstrip('.') if abs(v)>=1.e-6 else f'{v:.4g}'


def metric(v):
    return f'{v:,.3f}'if v==0 or 5e-4<=abs(v)<1.e7 else f'{v:.5g}'


def framing(doc):
    # Maintain the same metres-per-pixel in X, Y and Z and vary only the gap
    # between separate samples so each stays over its own legend.
    a,b,c=VIEW
    horiz=math.hypot(a,b)
    length=math.hypot(horiz,c)
    upper=max(.26,max(r['height_mm']for r in doc['runs'])*.001)
    lower=-max(r['soil_mm']for r in doc['runs'])*.001
    sx=(upper-lower)*horiz/length+c/length*(1.+1.55*a)/horiz
    width=max(5.27,sx*2250/(648-2*707*a*c/length))
    return width,width*(707/2250)*horiz,upper,lower


def center(i,doc):
    return (i-1)*framing(doc)[1]


def box(x0,x1,y0,y1,z0,z1):
    corners=[(x,y,z)for z in (z0,z1)for y in(y0,y1)for x in(x0,x1)]
    return [[corners[a],corners[b],corners[c]]for i,j,k,l in
            ((0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6))
            for a,b,c in ((i,j,k),(i,k,l))]


def shape(doc):
    """Each soil body is a closed 1 m² prism. The blue envelope has no faces."""
    en=doc['en']
    layers=[]
    def t(a,b):return b if en else a
    for i,row in enumerate(doc['runs']):
        x=center(i,doc)
        z=row['height_mm']*.001
        d=row['soil_mm']*.001
        label=names(doc,en)[i]
        def add(code,title,color,faces=(),edges=(),r=0.):
            layers.append(dict(key=prefix(doc,i)+code,title=label+'  /  '+title,
                               color=color,faces=faces,edges=edges,r=r,row=i))
        x0,x1=x-.5,x+.5
        add('SOIL',t('土层','Soil'),SOIL,faces=box(x0,x1,-.5,.5,-d,0.))
        # Centre lines are the measured geometry. No water surface or berm solid.
        corners=[(x0,-.5),(x1,-.5),(x1,.5),(x0,.5)]
        rim=[((a,b,z),(c,e,z))for (a,b),(c,e)in zip(corners,corners[1:]+corners[:1])]
        rim+=[((a,b,0.),(a,b,z))for a,b in corners]
        add('HEIGHT',t('可蓄高度示意','Height envelope'),BLUE,edges=rim,r=.0036)
        def witness(key,name,col,a,b):
            # Each witness consists of five simple segments with shared ends.
            xx=x1+.228
            edges=[((xx,-.50,a),(xx,-.50,b))]
            for zz in (a,b):
                for u in (-.043,.043):edges.append(((xx,-.50,zz),(xx+u,-.50,zz)))
            add(key,name,col,edges=edges,r=.0027)
        witness('DIM_H',t('高度引线','Height witness'),BLUE,0,z)
        witness('DIM_D',t('土厚引线','Soil witness'),RUST,-d,0)
        # An illustration of vegetation only, kept in its own switchable layers.
        # The same blades and grain pattern in all three views avoid confounding
        # a parameter comparison with a change to planting density or soil mix.
        rng=random.Random(58)
        leaves=[[],[]]
        for a,b,h in [(-.35,.19,.17),(-.21,.30,.14),(-.02,.23,.218),(.25,.29,.16),
                      (.34,.06,.145),(-.25,-.11,.11),(-.075,-.04,.14),(.105,.075,.125),
                      (-.35,-.29,.091),(-.16,-.30,.070),(.04,-.23,.139),(.22,-.31,.097),
                      (.345,-.18,.080),(.135,.37,.12)]:
            for j in range(14):
                angle=j*2.4+rng.uniform(-.2,.2)
                dx,dy=math.cos(angle),math.sin(angle)
                spread=rng.uniform(.055,.125)
                height=h*rng.uniform(.55,1.15)
                base=(x+a+dx*.02,b+dy*.02,.001)
                tip=(x+a+dx*spread,b+dy*spread,height)
                def middle(sign):
                    return (base[0]+dx*spread*.17-dy*.013*sign,
                            base[1]+dy*spread*.17+dx*.013*sign,height*.52)
                p,q=middle(-1),middle(1)
                leaves[j%2].extend([(base,p,q),(p,tip,q)])
        for k,color in enumerate((GREEN,'#88ac57')):
            add('LEAF'+str(k),t('植被示意 ','Leaf symbol ')+str(k+1),color,faces=leaves[k])
        # Ink on the cut face. No embedded stones, pipe, drains or extra layer.
        grains=[[],[]]
        for j in range(round(168*d)):
            u=x+rng.uniform(-.48,.48)
            v=-rng.uniform(.016,d-.016)
            a,b=rng.uniform(.005,.013),rng.uniform(.003,.006)
            y=-.50045
            grains[j%2].extend([((u-a,y,v),(u,y,v-b),(u+a,y,v)),
                                ((u+a,y,v),(u,y,v+b),(u-a,y,v))])
        for k,color in enumerate(('#d79b65','#995e39')):
            add('PATTERN'+str(k),t('剖面纹理 ','Hatching ')+str(k+1),color,faces=grains[k])
    return layers


def rgb(s):
    return tuple(int(s[i:i+2],16)for i in (1,3,5))


def linear(s):
    return tuple(t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4 for t in
                 (c/255. for c in rgb(s)))+(1.,)


def build(doc,dest):
    import bpy
    from mathutils import Vector
    need(bpy.app.background and not getattr(bpy.app,'online_access',False))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    en=doc['en']
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    font=bpy.data.fonts.load(str(fonts/'msyh.ttc'))if (fonts/'msyh.ttc').is_file()else None
    strong=bpy.data.fonts.load(str(fonts/'msyhbd.ttc'))if (fonts/'msyhbd.ttc').is_file()else font
    if not font:en=True
    def t(a,b):return b if en else a
    scene.name='Flowline / '+t('构造试算','Section study')
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1.
    scene.unit_settings.length_unit='METERS'
    scene.render.engine='CYCLES'
    scene.render.resolution_x=2250
    scene.render.resolution_y=1500
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath='//Section-View.png'
    scene.render.use_overwrite=False
    scene.render.dither_intensity=0.
    scene.cycles.samples=36
    scene.cycles.max_bounces=2
    scene.cycles.use_denoising=False
    scene.cycles.use_adaptive_sampling=False
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None'
    scene.world=bpy.data.worlds.new('Gallery light')
    if bpy.app.version<(5,0,0):scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=linear(PAPER)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=1.
    scene.world.color=linear(PAPER)[:3]
    scene['fl_schema']=SCHEMA
    scene['fl_zone']=doc['zone']
    scene['fl_slice_m']=[1.,1.]
    scene['fl_grid_ids']=[idx+1 for idx in doc['picks']]
    scene['fl_scope']='Section illustrations. No water level or excavation inferred.'
    scene['fl_aggregate']='surface_m3: all gardens in parcel. peak_lps: whole site at saved times.'
    def group(name,color):
        col=bpy.data.collections.new(name)
        col.color_tag='COLOR_'+color
        scene.collection.children.link(col)
        return col
    cells=[group(n,c)for n,c in zip(names(doc,en),('05','04','02'))]
    marks=group(t('尺寸线','Witnesses'),'05')
    decor=group(t('示意植被与纹理','Planting and grain symbols'),'04')
    notes=group(t('相机图注','Camera annotations'),'02')
    rig=group(t('正交相机与柔光','Ortho cameras and sun'),'07')
    materials={}
    def mat(color,lit):
        if (color,lit)in materials:return materials[color,lit]
        m=bpy.data.materials.new('FL '+color+(' / ground' if lit else ' / ink'))
        m.diffuse_color=linear(color)
        if bpy.app.version<(5,0,0):m.use_nodes=True
        nodes=m.node_tree.nodes
        node=nodes.new('ShaderNodeBsdfDiffuse'if lit else'ShaderNodeEmission')
        node.inputs[0].default_value=linear(color)
        if lit:
            node.inputs[1].default_value=.85
            mix=nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.56
            ambient=nodes.new('ShaderNodeEmission')
            ambient.inputs[0].default_value=linear(color)
            m.node_tree.links.new(ambient.outputs[0],mix.inputs[1])
            m.node_tree.links.new(node.outputs[0],mix.inputs[2])
            node=mix
        m.node_tree.links.new(node.outputs[0],nodes['Material Output'].inputs[0])
        materials[color,lit]=m
        return m
    def add(col,key,geo,color=None,lit=False):
        ob=bpy.data.objects.new(key,geo)
        col.objects.link(ob)
        ob['swmm_zone']=False
        ob['fl_reference_only']=True
        if color:
            geo.materials.append(mat(color,lit))
            ob.color=linear(color)
        if not lit or 'PATTERN' in key:
            ob.visible_shadow=False
            ob.visible_diffuse=False
            ob.visible_glossy=False
        return ob
    def mesh(col,key,faces,color,lit=True):
        lookup={}
        polys=[tuple(lookup.setdefault(p,len(lookup))for p in f)for f in faces]
        geo=bpy.data.meshes.new(key)
        geo.from_pydata(list(lookup),[],polys)
        geo.update()
        return add(col,key,geo,color,lit)
    for obj in shape(doc):
        k=obj['key']
        target=cells[obj['row']]
        if 'LEAF'in k or 'PATTERN'in k:target=decor
        if 'DIM'in k:target=marks
        if obj['faces']:
            o=mesh(target,k,obj['faces'],obj['color'])
        else:
            c=bpy.data.curves.new(k,'CURVE')
            c.dimensions='3D'
            c.bevel_depth=obj['r']
            c.bevel_resolution=1
            c.use_fill_caps=True
            for a,b in obj['edges']:
                spline=c.splines.new('POLY')
                spline.points.add(1)
                spline.points[0].co=(*a,1)
                spline.points[1].co=(*b,1)
            o=add(target,k,c,obj['color'])
        o['fl_title']=obj['title']
        o['fl_case']=doc['picks'][obj['row']]+1
        o['fl_case_label']=names(doc,en)[obj['row']]
        o['fl_zone']=doc['zone']
        for field in ('height_mm','soil_mm'):o['fl_'+field]=doc['runs'][obj['row']][field]
        if k.endswith('SOIL'):
            o['fl_parcel_surface_m3']=doc['runs'][obj['row']]['surface_m3']
            o['fl_site_peak_lps']=doc['runs'][obj['row']]['peak_lps']
    # Fixed metre coordinates, orthographic comparison and a straight elevation.
    rows=doc['runs']
    info=doc['info']
    span,spacing,z_max,z_min=framing(doc)
    mid=Vector((0,0,(z_min+z_max)*.5))
    q=Vector(VIEW).normalized().to_track_quat('Z','Y')
    px=span/2250
    focus=mid+q@Vector((0.,-px*46,0))
    def camera(key,focal,rot,scale):
        camera=bpy.data.cameras.new(key)
        camera.type='ORTHO'
        camera.ortho_scale=scale
        camera.clip_start=.0005
        camera.clip_end=scale*10
        camera.passepartout_alpha=1.
        ob=add(rig,key,camera)
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=rot
        ob.location=focal+rot@Vector((0,0,scale*2))
        return ob
    cam=camera(t('构造对照','Overview'),focus,q,span)
    scene.camera=cam
    camera(t('正立面 · 隐藏相机图注','Elevation · hide annotations'),mid,
           Vector((0,-1,0)).to_track_quat('Z','Y'),max(2*spacing+1.9,1.72*(z_max-z_min)))
    sun=bpy.data.lights.new('Sun','SUN')
    sun.energy=1.82
    sun.angle=.34
    lamp=add(rig,'Key sun',sun)
    lamp.rotation_euler=Vector((.75,.18,-1.16)).to_track_quat('-Z','Y').to_euler()
    lamp.location=focus+Vector((0,0,span))
    def front(o,x,y,z):
        o.parent=cam
        o.location=((x-1125)*px,(750-y)*px,-span*.75+z*px)
    def rect(x,y,w,h,col):
        o=mesh(notes,'Key',[[(0,0,0),(w*px,0,0),(w*px,-h*px,0),(0,-h*px,0)]],col,False)
        front(o,x,y,1)
    letters=[]
    def label(x,y,body,size=36,color=INK,b=False,limit=None,anchor='LEFT'):
        c=bpy.data.curves.new('Caption','FONT')
        c.body=body
        c.align_x=anchor
        c.align_y='CENTER'
        c.size=size*px
        c.resolution_u=5
        if font:c.font=strong if b else font
        ob=add(notes,'Type | '+body[:20],c,color)
        ob['text']=body
        front(ob,x,y,2)
        letters.append((ob,limit))
    label(98,83,'FLOWLINE    /    '+t('构造试算    ·    编号沿用九格索引',
                                      'SECTION STUDY    /    IDs match the 3 × 3 grid'),34,FADE,True,1100)
    label(98,169,t('同一座花园，三种构造','One garden, three profiles'),75,INK,True,1090)
    label(2148,84,t('分区  ','Parcel  ')+doc['zone']+'     /     '+
          t('花园总面积 ','Garden area ')+pretty(info['garden_m2'])+' m²',38,INK,True,900,'RIGHT')
    unit=t('个花园单元','garden units')if info['unit_count']!=1 else t('个花园单元','garden unit')
    label(2148,159,str(info['unit_count'])+' '+unit+'    /    '+
          t('每个约 ','Approx. ')+metric(info['unit_area_m2'])+' m²'+t('',' each'),35,FADE,False,867,'RIGHT')
    rect(97,233,2053,2,LINE)
    label(98,296,t('1 m × 1 m 示意切片，厚度按原参数','1 m × 1 m sample at true thickness'),37,INK,True,880)
    rect(1040,283,39,13,BLUE)
    label(1102,291,t('可蓄高度，不代表实际积水','Height limit, not a water level'),34,BLUE,True,598)
    rect(1730,283,39,13,SOIL)
    label(1796,291,t('土层厚度','Soil depth'),34,RUST,True)
    for i,(name,row)in enumerate(zip(names(doc,en),rows)):
        x=98+i*707
        col=[INK,'#08775f',RUST][i]
        rect(x,1081,640,5,col)
        label(x,1146,name,46,col,True,604)
        label(x,1216,t('表层  ','Height   ')+pretty(row['height_mm'])+' mm',35,BLUE,True,302)
        label(x+325,1216,t('土层  ','Soil   ')+pretty(row['soil_mm'])+' mm',35,RUST,True,300)
        label(x,1284,t('本区花园表面出流','Garden surface outflow, parcel'),32,FADE,False,354)
        label(x+640,1284,metric(row['surface_m3'])+' m³',35,INK,True,270,'RIGHT')
        label(x,1341,t('全场径流保存峰值','Site runoff peak, saved'),32,FADE,False,354)
        label(x+640,1341,metric(row['peak_lps'])+' L/s',35,INK,True,270,'RIGHT')
    rect(98,1393,2052,2,LINE)
    risk=any(r.get('risk')for r in rows)
    label(98,1444,t('示意植被，非现场开挖或施工图。','Symbolic planting. No excavation or construction detail.'),32,FADE,False,1020)
    label(2148,1444,t('有水力提示，请查试算报告。','Review hydraulic warnings in the run report.')if risk else
          t('表面出流按全分区花园合计。','Surface outflow covers all gardens in this parcel.'),
          32,RUST if risk else FADE,True,979,'RIGHT')
    bpy.context.view_layer.update()
    for ob,limit in letters:
        if limit and ob.dimensions.x>limit*px:ob.data.size*=limit*px/ob.dimensions.x
        ob.select_set(True)
    bpy.context.view_layer.objects.active=letters[0][0]
    bpy.ops.object.convert(target='MESH',keep_original=False)
    for o in bpy.context.selected_objects:o.select_set(False)
    for curve in list(bpy.data.curves):
        if isinstance(curve,bpy.types.TextCurve)and not curve.users:bpy.data.curves.remove(curve)
    for f in list(bpy.data.fonts):
        if f.filepath and f.filepath!='<builtin>':bpy.data.fonts.remove(f,do_unlink=True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.overlay.show_overlays=False
                space.shading.type='SOLID'
                space.shading.color_type='MATERIAL'
                space.shading.light='STUDIO'
                space.shading.background_type='WORLD'
                space.region_3d.view_location=mid
                space.region_3d.view_rotation=q
                space.region_3d.view_distance=span*.84
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_camera_zoom=14.
            for other in area.spaces:
                if other.type!='FILE_BROWSER'or other.params is None:continue
                for n in range(1281,1,-1):other.params.directory=b'/'*n
                for n in range(255,-1,-1):other.params.filename='.'*n
    text=bpy.data.texts.new('01_README')
    text.write(t('每档为 1 × 1 m 构造参数示意。以土层顶面 Z=0 对齐，蓝框中心线表示可蓄高度。\n'
                 '表面出流按本区所有花园合计。地表径流峰值按全场保存点，均非单个切片的模拟结果。\n'
                 '两位编号沿用九格索引。不代表实际积水或工程开挖。改用正立面或检查原几何时隐藏相机图注。\n',
                 'Each metric sample is 1 m × 1 m. The soil surface is Z=0. The frame centreline is the storage limit.\n'
                 'Surface outflow = parcel gardens in aggregate. Peak = whole-site saved runoff. Neither is a slice result.\n'
                 'Two-digit IDs match the 3 × 3 grid. No water level or excavation is inferred. Hide camera annotations for elevation or orbit.\n'))
    bpy.data.texts.new('Study.json').write(json.dumps(doc,ensure_ascii=False,indent=1))
    bpy.context.preferences.filepaths.save_version=0
    need(not os.path.lexists(dest))
    status=bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False,copy=True)
    need('FINISHED'in status)
    bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    need(len(s.collection.children)==7 and s.camera.data.type=='ORTHO')
    need(all(not v.get('swmm_zone',True)for v in s.objects))
    for i,row in enumerate(rows):
        tag=prefix(doc,i)
        soil=s.objects[tag+'SOIL']
        heights=[(soil.matrix_world@v.co).z for v in soil.data.vertices]
        need(abs(max(heights))<1.e-7 and abs(min(heights)+row['soil_mm']/1000)<1.e-6)
        frame=s.objects[tag+'HEIGHT']
        top=[pt.co.z for edge in frame.data.splines for pt in edge.points]
        need(abs(min(top))<1.e-7 and abs(max(top)-row['height_mm']/1000)<1.e-6)
    print('FL_SECTION_OK '+hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__' and '--'in sys.argv:
    target,token=sys.argv[sys.argv.index('--')+1:]
    f=Path(target)
    need(f.is_absolute()and f.name=='Section.blend' and not os.path.lexists(f)and f.parent.is_dir())
    doc=json.loads(base64.urlsafe_b64decode(token))
    need(doc==packet(doc,doc['en']))
    build(doc,f)
