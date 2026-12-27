"""Preview a change on verified imported TIN data, with or without installed 3D editors."""
import math,copy
from plan_session import guard,digest
import choice_detail,choice_detail_geo as geo,choice_site as site,opt_spatial as spatial,site_origin

def active(app,task):
    source=getattr(task,'ground_source',None)
    origin=getattr(app,'_origin',None)
    return bool(source and origin and origin['site'] is app._site and source['reference']==task.proof['source_sha256']
                and source['sha']==origin['checksum'] and source['tin'] is origin['tin']
                and task.proof['map']['scale']==1)

def project(app,task,ctx,report):
    guard(active(app,task),'原始地形已切换','Terrain reference changed')
    origin=site_origin.check(app)
    source=task.ground_source
    doc=task.proof;item=ctx.focus;key=item['zone'];idx=item['index']
    guard(digest(task.source)==source['reference'] and source['reference']in origin['generated'],
          '当前场地与模拟方案不一致','Terrain and input do not match')
    triangles={}
    for name,rows in source['tin'].items():
        triangles[name]=dict(triangles=[t if spatial._cross(*t)>0 else (t[0],t[2],t[1])for t in rows])
    reference=copy.deepcopy(ctx.opt)
    for row in reference['rows']:
        if reference['kind']!='mixed':row.pop('method',None)
        for j,part in enumerate(row['parts']):
            if (row['id'],part['index'])==(key,idx):part['clearance_m']=report['before']
            projected=site._piece(part,triangles[row['id']]['triangles'],part['index'])
            row['parts'][j]=projected
    after=copy.deepcopy(reference)
    r=next(r for r in after['rows'] if r['id']==key)
    row=r['parts'][idx-1]
    row.update(xy=report['after_xy'],clearance_m=report['distance'])
    r['parts'][idx-1]=site._piece(row,triangles[key]['triangles'],idx)
    review=dict(id=ctx.selected,changed=1)
    details=geo.measure_change(doc,doc['map']['rings'],source['names'],triangles,reference,after,review)
    before=dict(source=doc['source_sha256'][:10],options=[reference])
    # A local terrain proof uses the original surface digest and INP digest,
    # not the identity of a nonexistent Design/Link.json or a placement folder.
    new=dict(source=before['source'],source_sha256=doc['source_sha256'],options=[after],review=review,
             link_sha256=source['sha'],choices_sha256=ctx.score['input_sha256'])
    return before,new,details

def draped(app,task,ctx,report):
    import move_service
    if move_service.binding(app,task):
        live,old=move_service.verify(app,task,ctx.selected)
        item=ctx.focus
        edit=move_service.native_edit(old,ctx.selected,item['zone'],item['index'],report['after_xy'])
        new=site.review(live['plans'],live['design'],edit)
        details=geo.build(live['plans'],live['design'],old,new,ctx.selected)
        return old,new,details
    return project(app,task,ctx,report)

def preview(app,task,ctx,report,lang):
    old,new,details=draped(app,task,ctx,report)
    guard(len(details)==1,'请只移动一个分块','Move a single footprint')
    return choice_detail.plate(details[0],task.proof,old,new,lang,1,1)[0]

def write(folder,app,task,ctx,report,lang):
    from pathlib import Path
    import json
    before,new,items=draped(app,task,ctx,report)
    files=choice_detail.write_items(folder,ctx.doc,before,new,lang,items,choice_detail.plate)
    if 'schema'not in before:
        p=folder/'Details.json';data=json.loads(p.read_bytes())
        data.update(schema='Flowline.shift-terrain/1',measured_on='active terrain',source_surface_sha256=data.pop('link'),
                    model_sha256=data.pop('choices'))
        p.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2),'utf8')
    return ['Details.json','Sections.csv']+[z['file']+'.'+ext for z in files for ext in ('pdf','png','svg','psd')]
