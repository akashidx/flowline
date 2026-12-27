"""Send reviewed alternatives to the same TIN without changing the simulation or original ranking."""
from pathlib import Path
import hashlib,copy,json,secrets,tempfile
import choice_site as site,choice_models as cm,choice_plan,focus_archive,focus_art,handoff,storm_archive
from plan_session import guard,digest
from station_run import _write,_sha

def encoded(doc):
    return json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')

def eligible(job):
    # Spatial studies only. No site is ever adopted from this interface.
    return [x['layout']for x in job.report['summary']['items'] if x['status'] in ('review','consistent')
            and not x['rejected'] and not x['missing']]

def _position(src,node,scale):
    import math,scenario
    points=[r for r in scenario._sections(src).get('COORDINATES',[]) if r and r[0].casefold()==node.casefold()]
    if len(points)!=1 or len(points[0])<3:return None
    try:
        xy=[float(v)*scale for v in points[0][1:3]]
        return xy if all(math.isfinite(v) for v in xy) else None
    except (ValueError,TypeError,OverflowError):return None

def _identity(job,design,ids):
    report=job.report
    selected=[]
    for i,opt in enumerate(report['options'],1):
        if opt['id'] not in ids:continue
        plan=job.choices[opt['id']]['plan']
        selected.append(dict(index=i,id=opt['id'],seed=opt['seed'],input_sha256=plan['input_sha256'],
                       plan_sha256=plan['plan_sha256'],status=report['summary']['items'][i-1]['status']))
    return dict(schema='Flowline.focus-binding/1',node=report['node'],source_sha256=report['source_sha256'],
                report_sha256=hashlib.sha256(encoded(report)).hexdigest(),link_sha256=design.digest,
                selected=selected,engine=report['engine'],purpose='Geometry review only. No adoption or new hydraulic benefit.')

def bind(job,design,ids,edit=None,*,compare=None):
    p=job.report;src=job.search.source;origin=job.search.proof
    guard(1<=len(ids)<=3 and len(set(ids))==len(ids) and set(ids)<=set(eligible(job)),
          '仅可传递完整且符合硬指标的复核案','Only fully screened layouts may enter the terrain study')
    guard(digest(src)==p['source_sha256'],'工程已改变','Source model changed')
    focus_archive.verify_constraints(job,ids)
    cap=origin['capacity'];rings,areas,scale=site.spatial._inp(src)
    site.exchange._boundaries(list(rings.values()))
    bundle=site._Bundle(design,'Link.json')
    names,models=site._verify_site(bundle,src,cap,rings,areas)
    header=_identity(job,bundle,ids)
    binding=hashlib.sha256(encoded(header)).hexdigest()
    setback=origin['setback_m']
    doc=dict(source_sha256=p['source_sha256'],setback_m=int(setback) if float(setback).is_integer() else setback,
             capacity=cap,map=origin['map'],options=[])
    guard(site._equal(rings,doc['map']['rings']) and scale==doc['map']['scale'],
          '地块坐标发生变化','Changed map geometry')
    for item in header['selected']:
        code=item['id'];entry=job.choices[code];plan=entry['plan']
        guard(plan['id']==code and storm_archive._source(src,plan)==job.designs[code] and
              digest(job.designs[code])==item['input_sha256'],'方案参数与复核不一致','Plan no longer matches the calculation')
        layout=site.spatial.place(src,plan,setback_m=doc['setback_m'],avoid=doc['map']['exclusions'])
        guard(layout['complete'] and site._equal(layout,entry['layout']),'落位不一致，请重新生成','Recomputed footprints differ')
        doc['options'].append(dict(role='alternative',score=dict(id=code,kind=plan['kind'],plan=plan),layout=layout))
    if compare is not None:
        site._clearances(doc,rings)
        prior=site._assemble(doc,bundle.doc,names,models,binding,bundle.digest)
        guard(edit and site._equal(compare,prior),'原始贴地数据有变化，无法对照','Original terrain data changed')
    if edit is not None:
        identity=dict(source=bundle.doc['inp'],source_sha256=p['source_sha256'],
                      choices_sha256=binding,link_sha256=bundle.digest)
        change=site._edit(doc,names,edit,identity)
        guard(change['changed'],'所选方案的 XY 轮廓没有变化','No change to the selected XY footprint')
    site._clearances(doc,rings)
    guard(all(piece['area_m2']+1e-6>=origin.get('min_piece_m2',0) for v in doc['options']
              for z in v['layout']['rows'] for piece in z['parts']),
          '改绘的单块小于原限制','Revised part below original minimum')
    packet=site._assemble(doc,bundle.doc,names,models,binding,bundle.digest)
    if edit is not None:packet['review']=change
    if compare is not None:
        import choice_detail_geo
        pick=lambda book:next(q for q in book['options'] if q['id']==change['id'])
        old,new=pick(prior),pick(packet)
        doc['changes']=choice_detail_geo.measure_change(doc,rings,names,models,old,new,change)
        trial=next(q for q in header['selected'] if q['id']==new['id'])
        doc['focus']=dict(node=p['node'],trial=trial['index'],order=new['index'],status=trial['status'],
                         flow=p['unit'],coordinates=_position(src,p['node'],scale))
    bundle.confirm()
    return header,packet,doc

def _verify_original(folder,header,packet,selected):
    book=site._Bundle(folder,'FocusPlacement.json')
    doc=book.doc
    issued={r['id']for r in header['selected']}
    core={'FocusBinding.json','ChoiceSite.json','Focus.pdf','Focus.svg','Focus.png','Focus.psd',
          'Footprints.csv','Footprints.dxf','Terrain.csv','README.txt'}
    native={'Choices.skp','Choices.blend'}
    guard(core<=set(book.files) and set(book.files)&native and set(book.files)<=core|native,
          '初始落位文件清单不完整','Incomplete original placement manifest')
    guard(doc.get('schema')=='Flowline.focus-placement/1' and doc.get('revised') is False and
          doc.get('review') is None and doc.get('source_sha256')==header['source_sha256'] and
          doc.get('selected') in issued and selected in issued,
          '请指定此案最初导出的三维包','Select the original placement folder for this study')
    for name,expected in [('FocusBinding.json',header),('ChoiceSite.json',packet)]:
        guard(name in book.files and site._equal(site._decode(site._read(folder,name,64,book.files[name])),expected),
              '场地、目标、选案或复算与三维原包不符','Terrain, targets, layouts or trials differ from the original export')
    guard(book.files['FocusBinding.json']==packet['choices_sha256'],'复核关联摘要不符','Binding digest mismatch')
    book.confirm()
    return book

def available(app,job,home):
    cfg=cm.model_info(app,job.search,home)
    cfg['can_read']=bool(getattr(job,'binding',None))
    cfg['ids']=eligible(job)
    return cfg

def execute(app,job,args,choose,home):
    cfg=available(app,job,home)
    action=args['op']
    if action=='siteInfo':return cfg
    code=args.get('id');lang=args.get('lang')
    guard(lang in ('zh','en') and code in cfg['ids'],'仅可研究复核完整且满足硬指标的方案','Select a fully screened layout')
    formats=[ext for ext in ('.blend','.skp') if args.get(ext[1:]) is True]
    guard(formats,'请选择可用格式','Select an available format')
    for ext in formats:cm.tool(app,ext)
    ids=cfg['ids'] if len(cfg['ids'])<=3 else [code]
    original=action=='siteSend'
    live=getattr(job,'binding',None)
    if action=='siteEdit':
        guard(live and code in live['ids'],'请先为所选案导出三维包','Issue a terrain package for this layout first')
        design=live['design']
    else:
        design=cm.terrain_source(app,home,cfg,args.get('origin'),choose)
        if not design:return
    focus_archive.verify(job)
    header,packet,doc=bind(job,design,ids)
    prior=cm.placement(next(o for o in packet['options'] if o['id']==code))
    edit=None
    if not original:
        folder=live['folder'] if action=='siteEdit' else choose()
        if not folder:return
        bundle=_verify_original(folder,header,packet,code)
        file=app._ask('skp blend','Flowline',directory=folder)
        if not file:return
        suffix=file.suffix.lower()
        guard(suffix in ('.skp','.blend') and 'Choices'+suffix in bundle.files and
              file.is_file() and not handoff._linked(file.lstat()) and file.stat().st_size<=1024**3,
              '请选择与初始落位包同格式的改绘副本','Choose a model copy in a format from the original package')
        worker,path,name=cm.tool(app,suffix)
        edit=worker.extract(path,design/name,folder/'ChoiceSite.json',file,code)
        guard(edit['id']==code,'改绘不属于选中方案','Selection differs from the edited layout')
        bundle.confirm()
        before=packet
        header2,packet,doc=bind(job,design,ids,edit,compare=before)
        guard(header2==header,'底模发生变化','Base model changed')
    parent=choose()
    if not parent:return
    guard(parent.is_dir() and not handoff._linked(parent.lstat()),'请选择本地目录','Choose a local folder')
    stage=Path(tempfile.mkdtemp(dir=parent,prefix='Flowline_Partial_'))
    (stage/'FocusBinding.json').write_bytes(encoded(header))
    info=stage/'ChoiceSite.json';_write(info,packet)
    current=cm.placement(next(o for o in packet['options'] if o['id']==code))
    cm.measurements(stage,packet)
    if edit is not None:_write(stage/'Edit.json',edit)
    choice_plan.write(stage,doc)
    p=copy.deepcopy(job.report);p['default']=code
    for part in doc['options']:
        next(v for v in p['options'] if v['id']==part['score']['id'])['layout']=part['layout']
    if edit is not None:p['geometry_review']=packet['review']
    focus_art.write(stage,job.search.source,p,lang)
    pages=[]
    if edit is not None:
        import choice_detail,focus_zoom
        pages=choice_detail.write_items(stage,doc,before,packet,lang,doc['changes'],focus_zoom.plate)
    for ext in formats:
        worker,path,name=cm.tool(app,ext)
        guard(name in packet['files'],'底模没有所选输出格式','Source package lacks requested format')
        worker.generate(path,design/name,info,stage/('Choices'+ext),code)
    lines=['Flowline  /  节点方案的空间复查  /  Geometry review only',
      '水文读数沿用初选复算结果，图形移位没有重新计算水文表现。未收敛和排序反转仍需检查。原模型保持不变。',
      'Hydraulic results refer to the original trials. Geometry edits were not re-simulated. Review convergence and rank reversals.',
      '在副本中只改所选方案的 XY 控制轮廓。保留分区、方法、分块、面积与单元数。请勿覆盖原件。',
      'Edit only the selected XY outline in a separate copy. Preserve zones, methods, parts, areas and unit counts.',
      '三维序号 / Spatial order     复核序号 / Trial order     ID']
    for i,q in enumerate(header['selected'],1):lines.append(f"{i:02}    {q['index']:02}    {q['id']}")
    if pages:
        lines+=['','Detail 图按改动分块逐页编制。Sections.csv 的距离从 A 起量。Details.json 包含分块、剖线与原位、改绘交段。',
                'One Detail sheet per changed part. Sections.csv measures distance from A. See Details.json for profile geometry.']
    (stage/'README.txt').write_text('\n'.join(lines),'utf-8-sig')
    index=dict(schema='Flowline.focus-placement/1',selected=code,source_sha256=p['source_sha256'],
        revised=not original,review=packet.get('review'),files={f.name:_sha(f)for f in stage.iterdir()if f.is_file()})
    _write(stage/'FocusPlacement.json',index)
    site._Bundle(stage,'FocusPlacement.json').confirm()
    final=parent/(('Flowline_FocusPlacement_' if original else 'Flowline_FocusEdit_')+secrets.token_hex(5))
    guard(not final.exists(),'目标位置已存在','Destination exists')
    stage.rename(final)
    if original:job.binding=dict(folder=final,design=design,ids=ids)
    job.spatial=final
    job.spatial_preview=dict(folder=final,key=(job.ticket,code,final.name),images=[
        (q['file']+'.png',index['files'][q['file']+'.png'],q) for q in pages])
    return dict(name=final.name,layout=code,detail_count=len(pages),order=[x['index']for x in header['selected']],count=len(ids),
        min_z=current['min_z'],max_z=current['max_z'],slope=current['max_slope'],clearance=current['clearance'],
        prior=prior['clearance'],review=packet.get('review'))
