"""Export independent, labelled 1 m x 1 m RG sections. No user file is opened."""
from __future__ import annotations
from pathlib import Path
from collections import Counter
import base64,hashlib,json,math,mmap,os,re,secrets,sys
import section_blend as geometry

__all__=['write','worker']
SIZE=32768
BAD='无法核对三维切片，请核对参数或本机建模程序 / Could not validate the metric section model'
EXISTS='请选用未包含 Section 模型的新目录 / Use a new directory for Section models'
NEED=geometry.need


def _camera(api,data,setting):
    from skp import Bool,P,ptr,D
    rows=data['runs']
    zmax=max(.26,max(r['height_mm']for r in rows)/1000)
    zmin=-max(r['soil_mm']for r in rows)/1000
    z=(zmax+zmin)*.5
    camera=api.ref('ModelGetCamera',api.model)
    ortho=max(3.72,(zmax-zmin+1.26)*1.16,(geometry.framing(data)[1]*2+1.9)*.75)
    if setting:
        api.call('CameraSetOrientation',camera,ptr(P(1.37/.0254,-9/.0254,(z+3.18)/.0254)),
                 ptr(P(0,0,z/.0254)),ptr(P(0,0,1)))
        api.call('CameraSetPerspective',camera,Bool(False))
        api.call('CameraSetOrthographicFrustumHeight',camera,D(ortho/.0254))
    else:
        h=D()
        flag=Bool()
        api.call('CameraGetPerspective',camera,ptr(flag))
        api.call('CameraGetOrthographicFrustumHeight',camera,ptr(h))
        NEED(not flag.value and abs(h.value*.0254-ortho)<1.e-6,BAD)


def _attrs(doc,obj):
    import skp_return as su
    attrs=dict(schema=geometry.SCHEMA,role=su.ROLE,zone=doc['zone'],units='m',ref=obj['key'],
               sample_m2=1.,unit_count=doc['info']['unit_count'],garden_m2=doc['info']['garden_m2'])
    if obj['row']>=0:
        row=doc['runs'][obj['row']]
        attrs.update(case_id=row['index']+1,case_label=geometry.names(doc,doc['en'])[obj['row']],
                     height_mm=row['height_mm'],soil_mm=row['soil_mm'],
                     parcel_surface_m3=row['surface_m3'],site_peak_lps=row['peak_lps'])
    return attrs


def _notes(doc):
    en=doc['en']
    def t(a,b):return b if en else a
    rgb=geometry.rgb
    p=geometry.pretty
    q=geometry.metric
    rows=doc['runs'];info=doc['info']
    hi=max(.26,max(r['height_mm']for r in rows)/1000)
    lo=-max(r['soil_mm']for r in rows)/1000
    zone=doc['zone'] if len(doc['zone'])<=24 else doc['zone'][:12]+'…'+doc['zone'][-11:]
    head=t('分区 ','Parcel ')+zone+'     /     '+str(info['unit_count'])+t(' 个单元',' units')
    head+='     /     '+p(info['garden_m2'])+t(' m² 合计',' m² in total')
    caption=t('每块 1 m × 1 m   •   蓝框为可蓄高度，非实际积水   •   示意植被，非施工图',
              '1 m × 1 m samples   •   Blue frame = height limit, not actual water   •   Concept only')
    spacing=geometry.framing(doc)[1]
    factor=max(1.,(hi-lo+1.26)*1.16/3.72,(2*spacing+1.9)*.75/3.72)
    head+=t('   /   编号沿用九格索引','   /   IDs match the 3 × 3 grid')
    yield head+'\n'+caption,(-spacing*.68,.5,hi+.79*factor),(.001,0,.04),rgb(geometry.INK)
    for i,r in enumerate(rows):
        x=geometry.center(i,doc)
        heading=geometry.names(doc,en)[i]
        a=heading+'\n'+t('可蓄高度 ','Height ')+p(r['height_mm'])+' mm'
        b=t('土层 ','Soil ')+p(r['soil_mm'])+' mm'
        yield a+'\n'+b,(x-.5,.5,r['height_mm']/1000),(.04,.04,hi-r['height_mm']/1000+.365*factor),rgb(geometry.INK)
        value=t('本区花园表面出流合计 ','Garden surface outflow, parcel ')+q(r['surface_m3'])+' m³'
        value+='\n'+t('全场径流保存峰值 ','Site runoff, saved peak ')+q(r['peak_lps'])+' L/s'
        if r['risk']:value+='\n'+t('请查水力提示','Review warnings')
        yield value,(x-.45,-.5,-r['soil_mm']/1000),(.04,-.06,lo+r['soil_mm']/1000-.23),rgb(geometry.FADE)


def _groups(doc):
    return geometry.shape(doc)+[dict(key='FL_NOTES',row=-1,title=
                ('Scope and results' if doc['en']else '范围与读数'),faces=(),edges=())]


def _create(api,doc):
    from skp import ptr,Size,Bool
    from story_skp import _text
    import relief_skp as relief
    import skp_return as su
    api.call('ModelCreate',ptr(api.model))
    relief._options(api,True)
    _camera(api,doc,True)
    root=api.ref('ModelGetEntities',api.model)
    mat={}
    layers={}
    for obj in _groups(doc):
        key=obj['key']
        tag='FL_NOTES'if key=='FL_NOTES'else (
            'FL_SYMBOLS'if 'LEAF'in key or 'PATTERN'in key else
            'FL_DIM'if 'DIM'in key else geometry.prefix(doc,obj['row'])+'SAMPLE')
        if tag not in layers:
            layer=api.ref('LayerCreate')
            api.call('LayerSetName',layer,tag.encode())
            api.call('ModelAddLayers',api.model,Size(1),ptr(layer))
            api.call('LayerSetVisibility',layer,Bool(True))
            layers[tag]=layer
        layer=layers[tag]
        group=su._group(api,root,obj['title'])
        api.call('DrawingElementSetLayer',su._cast(api,'GroupToDrawingElement',group),layer)
        su._put(api,group,_attrs(doc,obj))
        ent=api.ref('GroupGetEntities',group)
        if key=='FL_NOTES':
            fonts=su._entities(api,api.model,'Fonts','Model')
            NEED(fonts,BAD)
            for label in _notes(doc):_text(api,ent,layer,fonts[0],label)
            continue
        color=obj['color']
        rgb=geometry.rgb(color)
        if obj['edges']:
            relief._edges(api,ent,obj['edges'],rgb)
        if obj['faces']:
            if color not in mat:mat[color]=su._new_material(api,'FL_'+color[1:],rgb)
            su._mesh(api,ent,obj['faces'],mat[color])
            for edge in su._entities(api,ent,'Edges'):
                api.call('EdgeSetColor',edge,ptr(su.Color(*rgb,255)))


def _verify(api,path,doc):
    import relief_skp as relief
    import skp_return as su
    from skp import identity,T,ptr,world,Ref,P
    api.call('ModelCreateFromFile',ptr(api.model),str(path).encode('utf8'))
    relief._options(api,False)
    _camera(api,doc,False)
    root=api.ref('ModelGetEntities',api.model)
    items={q['title']:q for q in _groups(doc)}
    count=0
    for group in su._entities(api,root,'Groups'):
        name=api.string('GroupGetName',group)
        obj=items.pop(name)
        key=obj['key']
        NEED(su.is_overlay(api,group),BAD)
        su._verify_dict(api,group,_attrs(doc,obj))
        transform=T()
        api.call('GroupGetTransform',group,ptr(transform))
        NEED(tuple(transform)==tuple(identity),BAD)
        ent=api.ref('GroupGetEntities',group)
        if key=='FL_NOTES':
            labels=Counter()
            for txt in su._entities(api,ent,'Texts'):
                msg=api.string('TextGetString',txt).replace('\r','')
                anchor,leader,path=P(),P(),Ref()
                try:api.call('TextGetPoint',txt,ptr(anchor),ptr(path))
                finally:
                    if path:api.call('InstancePathRelease',ptr(path))
                api.call('TextGetLeaderVector',txt,ptr(leader))
                labels[msg,relief._key([world(anchor,identity),world(leader,identity)])]+=1
            NEED(labels==Counter((q[0],relief._key(q[1:3]))for q in _notes(doc)),BAD)
        elif obj['edges']:
            found=Counter()
            for edge in su._entities(api,ent,'Edges'):
                found[relief._key(relief._edge(api,edge))]+=1
                rgb=su.Color()
                api.call('EdgeGetColor',edge,ptr(rgb))
                NEED(tuple(rgb[:3])==geometry.rgb(obj['color']),BAD)
            NEED(relief._same(found,obj['edges']),BAD)
        else:
            found=Counter()
            for face in su._entities(api,ent,'Faces'):
                NEED(su._material(api,'FaceGetFrontMaterial',face)=='FL_'+obj['color'][1:],BAD)
                for f in su._triangles(api,face,identity):found[relief._key(f)]+=1
            NEED(relief._same(found,obj['faces']),BAD)
        count+=1
    NEED(not items,BAD)
    api.traverse(root,identity,[])
    NEED(not api.zones,BAD)
    return count


def _skp(dll,dest,doc):
    import skp
    import skp_return
    import relief_skp
    NEED(dest.is_absolute() and dest.name=='Section.skp' and not os.path.lexists(dest),EXISTS)
    NEED(doc==geometry.packet(doc,doc['en']),BAD)
    stage=dest.parent/('.FL_'+secrets.token_hex(12)+'.pending')
    NEED(not os.path.lexists(stage),EXISTS)
    api=skp.API(str(relief_skp._local(dll)))
    try:
        _create(api,doc)
        api.call('ModelSaveToFile',api.model,str(stage).encode('utf8'))
        skp_return._release(api)
        _verify(api,stage,doc)
    finally:api.close()
    NEED(not os.path.lexists(dest),EXISTS)
    os.rename(stage,dest)
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def _put(mm,obj):
    raw=json.dumps(obj,allow_nan=False,ensure_ascii=True).encode('ascii')
    NEED(len(raw)+1<SIZE,BAD)
    mm[:len(raw)+1]=raw+b'\0'


def _read(mm):
    return json.loads(mm[:].split(b'\0',1)[0])


def worker(args):
    if len(args)!=3 or os.name!='nt':return 2
    dll,target,key=args
    if not re.fullmatch(r'FlowCut_[0-9a-f]{48}',key):return 2
    with mmap.mmap(-1,SIZE,tagname=key)as mm:
        try:
            d=_read(mm)
            NEED(d['dll']==dll and d['target']==target,BAD)
            answer={'ok':_skp(dll,Path(target),d['doc'])}
        except Exception as exc:
            answer={'error':str(exc)if str(exc)in (BAD,EXISTS)else BAD}
        _put(mm,answer)
    return 0


def write(folder:Path,doc:dict,models:dict,en=False):
    """Write only the enabled native models in an unused directory."""
    import yard_models
    folder=Path(folder).resolve(strict=True)
    NEED(folder.is_dir() and not str(folder).startswith('\\\\'),BAD)
    planned=[]
    for k in ('blend','skp'):
        if not models.get(k):continue
        target=folder/('Section.'+k)
        if os.path.lexists(target):raise FileExistsError(EXISTS)
        planned.append((k,yard_models._tool(models[k],'.'+k),target))
    if not planned:return []
    try:d=geometry.packet(doc,en)
    except (TypeError,KeyError,OverflowError,IndexError):
        raise ValueError(BAD)from None
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    result=[]
    for k,exe,target in planned:
        if k=='blend':
            src=Path(__file__).resolve().with_name('section_blend.py')
            NEED(src.is_file(),BAD)
            token=base64.urlsafe_b64encode(json.dumps(d,allow_nan=False).encode('ascii')).decode('ascii')
            args=[str(exe),'--background','--factory-startup','--offline-mode','--disable-autoexec',
                  '--python-exit-code','3','-P',str(src),'--',str(target),token]
            raw=yard_models._subprocess(args,exe.parent,env)
            lines=[x.split()[-1]for x in raw.splitlines()if x.startswith('FL_SECTION_OK ')]
            NEED(len(lines)==1,BAD)
            digest=lines[0]
        else:
            channel='FlowCut_'+secrets.token_hex(24)
            args=[sys.executable]
            if not getattr(sys,'frozen',False):
                import skp
                args+=['-B',str(Path(__file__).resolve())]
                env['PYTHONPATH']=str(Path(skp.__file__).resolve().parent)
            args+=['--section-skp',str(exe),str(target),channel]
            with mmap.mmap(-1,SIZE,tagname=channel)as mm:
                _put(mm,dict(target=str(target),dll=str(exe),doc=d))
                yard_models._subprocess(args,exe.parent,env)
                message=_read(mm)
            if 'error'in message:raise ValueError(message['error'])
            digest=message.get('ok')
        NEED(target.is_file()and not target.is_symlink()and
             hashlib.sha256(target.read_bytes()).hexdigest()==digest,BAD)
        result.append(target.name)
    return result


if __name__=='__main__' and len(sys.argv)==5 and sys.argv[1]=='--section-skp':
    sys.exit(worker(sys.argv[2:]))
