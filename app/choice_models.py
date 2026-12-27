"""Local-only verified TIN placement, native model editing and same-area redraws."""
from pathlib import Path
import csv,copy,json,tempfile,secrets,base64,hashlib
import handoff,choice_site,choice_save,choice_plan,choice_plate
from plan_session import guard
from pair_export import cell
from sheet import pdf_book
from native_psd import save_editable_psd

def dump(file,d):
    file.write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,indent=2),'utf8')

def measurements(wd,packet):
    with (wd/'Terrain.csv').open('x',newline='',encoding='utf-8-sig') as f:
        out=csv.writer(f)
        out.writerow(['option','purpose','method','id','model','part','units','area_plan_m2','surface_m2','min_z_m','max_z_m','mean_slope_pct','max_slope_pct','clearance_m'])
        for o in packet['options']:
            for r in o['rows']:
                for p in r['parts']:
                    out.writerow([o['index'],o['role'],r.get('method',o['kind']),cell(r['id']),cell(r['model']),p['index'],p['units'],p['area_m2'],p['surface_m2'],p['min_z'],p['max_z'],p['slope_pct'],p['max_slope_pct'],p['clearance_m']])

def placement(p):
    pieces=[x for row in p['rows'] for x in row['parts']]
    return dict(id=p['id'],area=p['area_m2'],min_z=min(x['min_z'] for x in pieces),max_z=max(x['max_z'] for x in pieces),
                clearance=min(x['clearance_m'] for x in pieces),max_slope=max(x['max_slope_pct'] for x in pieces),
                rows=[dict(id=row['id'],parts=[{k:q[k] for k in ('xy','area_m2','clearance_m')} for q in row['parts']]) for row in p['rows']])

def update_plans(original,packet,wd,lang):
    """Re-issue cartography for the checked edit. The original INP scores stay fixed."""
    record=copy.deepcopy(original)
    record['revised']=True
    for old,new in zip(record['options'],packet['options'],strict=True):
        guard(old['score']['id']==new['id'],'方案顺序已改变','Option order changed')
        by_id={z['id']:z for z in placement(new)['rows']}
        for row in old['layout']['rows']:
            for part,rev in zip(row['parts'],by_id[row['id']]['parts'],strict=True):
                part.update(rev)
    choice_plan.write(wd,record)
    page=choice_plate.overview(record,lang)
    (wd/'Revised.svg').write_text(page.svg(),'utf8')
    with page.pixels(150) as image:image.save(wd/'Revised.png',dpi=(150,150))
    pdf_book(wd/'Revised.pdf',[page])
    save_editable_psd(wd/'Revised.psd',page,150)

def tool(app,suffix):
    if suffix=='.blend':
        import choice_blend
        guard(app._blender,'请先在场地模型页指定 Blender','Locate Blender in 3D Site first')
        return choice_blend,app._blender,'Landscape.blend'
    guard(suffix=='.skp','请选改绘后的 SKP 或 BLEND','Choose an edited SKP or BLEND')
    import choice_skp
    guard(app._skp,'请先在场地模型页指定 SketchUp','Locate SketchUp in 3D Site first')
    return choice_skp,app._skp,'Analysis.skp'

def model_info(app,task,home):
    from handoff import project_key
    sample=(Path(home).parent/'Studio/ChoiceBase')
    demo=False
    if (sample/'Link.json').is_file():
        try:demo=json.loads((sample/'Link.json').read_bytes())['input_sha256']==project_key(task.source,full=True)
        except (ValueError,KeyError,OSError):pass
    import site_origin
    return dict(skp=bool(app._skp),blend=bool(app._blender),demo=demo,site=site_origin.available(app,task),
                recent=bool(app._design and app._design[1].get('input_sha256')==project_key(task.source,full=True)),
                can_read=bool(getattr(app,'_choice_binding',None)))

def terrain_source(app,home,cfg,origin,choose):
    if origin=='demo' and cfg['demo']:design=Path(home).parent/'Studio/ChoiceBase'
    elif origin=='recent' and cfg['recent']:design=app._design[0]
    elif origin=='folder':
        design=choose()
        if not design:return
    else:raise ValueError('请选择匹配的 Design 目录 / Select a matching Design folder')
    guard((design/'Link.json').is_file(),'应选含 Link.json 的 Design 文件夹','Choose the Design folder containing Link.json')
    return design

def preview(app,task,selected,index):
    ctx=getattr(app,'_placement_pages',None)
    return read_preview(ctx,(task.ticket,selected),index)

def read_preview(ctx,key,index):
    guard(ctx and ctx['key']==key and type(index)is int and 0<=index<len(ctx['images']),
          '请重新打开本次改绘结果','Reopen the checked edit')
    folder=ctx['folder']
    name,digest,trace=ctx['images'][index]
    path=folder/name
    guard(not handoff._linked(folder.lstat()) and path.is_file() and not handoff._linked(path.lstat())
          and path.stat().st_size<=32*1024**2,'预览图不可用','Drawing unavailable')
    data=path.read_bytes()
    guard(hashlib.sha256(data).hexdigest()==digest,'图像文件已改变，请核实改绘包','The preview file has changed')
    return dict(name=name,trace=trace,image='data:image/png;base64,'+base64.b64encode(data).decode('ascii'))

def execute(app,task,a,choose,home,*,translation=None):
    lang=a.get('lang','zh')
    selected=a.get('id')
    task.recover(task.source,task.ticket,selected)
    cfg=model_info(app,task,home)
    if a['op']=='modelInfo':return cfg
    if a['op']=='detailPage':return preview(app,task,selected,a.get('page'))
    resume=a['op']=='resumeModel'
    review=resume or a['op']=='readModel'
    names=[];prior=None;built=None
    direct=a.get('origin')=='site'
    if direct:
        guard(cfg['site'],'原场地或现状已改变。请重新生成。','Source site or reference changed. Rebuild the model.')
    types=[s for s in ('.blend','.skp') if a.get(s[1:]) is True]
    guard(types,'请选择一种三维输出','Select at least one model format')
    for ext in types:tool(app,ext)
    if review:
        if resume:
            import choice_reopen
            if not direct:
                design=terrain_source(app,home,cfg,a.get('origin'),choose)
                if not design:return
            previous=choose()
            if not previous:return
            if direct:design=previous/'Design'
            live=choice_reopen.bind(task,design,previous,selected)
        else:live=getattr(app,'_choice_binding',None)
        guard(live and live['ticket']==task.ticket,'请先导出本轮三维方案','Export this search to 3D first')
        design=live['design']
        if translation:
            edit=translation[0]
        else:
            file=app._ask('skp blend','Flowline',directory=live['folder'])
            if not file:return
            suffix=file.suffix.lower()
            guard(suffix in live['formats'],'文件格式与本轮输出不符','File type differs from this export')
            worker,path,name=tool(app,suffix)
            guard(file.is_file() and not handoff._linked(file.lstat()) and file.stat().st_size<=1024**3,
                  '请选择普通的本地编辑副本，大小应小于 1 GB','Select a regular local edited copy up to 1 GB')
            packet_file=live['folder']/'ChoiceSite.json'
            guard(handoff._hash(packet_file)==live['digest'],'关联文件已改变，请重新输出','The matching file changed. Export again.')
            edit=worker.extract(path,design/name,packet_file,file,selected)
            guard(edit['id']==selected,'改绘与当前方案不符','Different option selected')
        packet=choice_site.review(live['plans'],design,edit)
        guard(packet['review']['changed'],'选中方案的平面轮廓没有变化，请编辑 XY 轮廓副本','No change to this option. Edit its XY outline copy.')
    elif not direct:
        design=terrain_source(app,home,cfg,a.get('origin'),choose)
        if not design:return
    parent=choose()
    if not parent:return
    guard(parent.is_dir() and not handoff._linked(parent.lstat()),'请选择本地输出文件夹','Choose a local output folder')
    title=('Flowline_Revised_' if review else 'Flowline_Placement_')+secrets.token_hex(5)
    final=parent/title
    with tempfile.TemporaryDirectory(dir=parent,prefix='Flowline_Stage_') as temp:
        stage=Path(temp)/title
        stage.mkdir()
        if not review:
            if direct:
                import site_origin
                built=site_origin.write(app,task,stage,lang,types)
                design=stage/'Design'
            plans=choice_save.export(task,task.source,task.ticket,stage,lang,True,with_storms=bool(task.proof.get('storms')))
            plans.rename(stage/'Plans')
            packet=choice_site.bind(stage/'Plans',design)
        else:
            dump(stage/'Edit.json',edit)
            import choice_detail
            before=choice_site._decode(choice_site._read(live['folder'],'ChoiceSite.json',64,live['digest']))
            prior=placement(next(o for o in before['options'] if o['id']==selected))
            update_plans(task.proof,packet,stage,lang)
            dump(stage/'Simulation.json',dict(schema='Flowline.placement-results/1',source=packet['source_sha256'],
                 note='Original SWMM simulations. The geometry review does not change model inputs.',
                 baseline=task.proof['hydraulic'],options=[dict(id=v['score']['id'],role=v['role'],hydraulic=v['hydraulic'],
                 scores=v['score'])for v in task.proof['options']]))
            names=choice_detail.write(stage,task.proof,live['plans'],design,before,packet,lang)
        info=stage/'ChoiceSite.json'
        dump(info,packet)
        measurements(stage,packet)
        for suffix in types:
            worker,path,name=tool(app,suffix)
            guard(name in packet['files'],'底模包缺少所选格式，请检查三维导出选项','Missing source model. Check the 3D export options.')
            worker.generate(path,design/name,info,stage/('Choices'+suffix),selected)
        if translation:translation[1](stage)
        current=next(o for o in packet['options'] if o['id']==selected)
        details=dict(schema='Flowline.placement/1',id=selected,source=packet['source'],reference=packet['source_sha256'],
                     method='TIN drape, plan area unchanged. Display lifts are not elevation changes.',
                     review=packet.get('review'),files={f.name:handoff._hash(f)for f in stage.iterdir() if f.is_file()})
        if not review:details['files']['Plans/Choices.json']=handoff._hash(stage/'Plans/Choices.json')
        dump(stage/'Placement.json',details)
        guard(not final.exists() and not final.is_symlink(),'目录已存在','Destination exists')
        stage.rename(final)
    if built:
        design=final/'Design'
        app._design=(design,built)
    if not review:
        app._choice_binding=dict(folder=final,ticket=task.ticket,plans=final/'Plans',formats=types,
                                 digest=details['files']['ChoiceSite.json'],design=design)
    elif resume:app._choice_binding=live
    app._placement_pages=dict(folder=final,key=(task.ticket,selected),
                              images=[(x['file']+'.png',details['files'][x['file']+'.png'],x) for x in names])
    app._concept_output=final
    return dict(folder=title,formats=types,count=len(packet['options']),review=packet.get('review'),placement=placement(current),prior=prior,detail_count=len(names),
                overview=(final/'Plans/StormChecks/Overview.pdf').is_file(),bundled=bool(built),warnings=built.get('warnings',[]) if built else [])
