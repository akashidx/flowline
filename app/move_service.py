"""Move a single, unchanged concept footprint. Sources and search results stay immutable."""
import base64,copy,hashlib,json,math,secrets,tempfile
from pathlib import Path
import choice_models,choice_site,handoff,move_limits
from plan_session import guard,digest

def _fingerprint(obj):
    raw=json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    return digest(raw)

def original(doc):
    """Minimal plan view. Does not imply a terrain mesh, a CRS or a finished design."""
    opts=[]
    for i,entry in enumerate(doc['options'],1):
        score=entry['score'];plan=score['plan']
        rows=[]
        for r in entry['layout']['rows']:
            pieces=[]
            for j,p in enumerate(r['parts'],1):
                pieces.append(dict(index=j,xy=p['xy'],area_m2=p['area_m2'],clearance_m=p['clearance_m'],units=p.get('units',0)))
            rows.append(dict(id=r['id'],model=r['id'],method=r['kind'],area_m2=r['area_m2'],parts=pieces))
        opts.append(dict(id=score['id'],index=i,kind=plan['kind'],area_m2=plan['area_m2'],role=entry['role'],rows=rows))
    return dict(schema='Flowline.choice-site/1',units='m',source=doc['source_sha256'][:10],
                source_sha256=doc['source_sha256'],setback_m=doc['setback_m'],options=opts)

def option(packet,selected):
    return next(o for o in packet['options'] if o['id']==selected)

def one(packet,selected,zone,index):
    return next(p for row in option(packet,selected)['rows'] if row['id']==zone for p in row['parts'] if p['index']==index)

def binding(app,task):
    live=getattr(app,'_choice_binding',None)
    return live if live and live['ticket']==task.ticket else None

def ops(app,task):
    live=binding(app,task)
    return [s for s in (live['formats'] if live else []) if (app._blender if s=='.blend' else app._skp)]

def verify(app,task,selected):
    import choice_reopen
    live=binding(app,task)
    guard(live and not task.proof['volume_only'],'请先在三维落位中导出本轮模型','Export the current reference in 3D placement first')
    original=choice_reopen.bind(task,live['design'],live['folder'],selected)
    guard(original['digest']==live['digest'],'原件与当前选择不符，请重新输出','The original placement changed. Export again.')
    packet=choice_site._decode(choice_site._read(live['folder'],'ChoiceSite.json',64,live['digest']))
    return live,packet

def native_edit(packet,selected,zone,index,xy):
    obj=option(packet,selected);rows=[]
    for r in obj['rows']:
        parts=[dict(index=p['index'],xy=xy if r['id']==zone and p['index']==index else p['xy']) for p in r['parts']]
        block=dict(id=r['id'],model=r['model'],parts=parts)
        if obj['kind']=='mixed':block['method']=r['method']
        rows.append(block)
    return dict(schema='Flowline.choice-edit/1',units='m',id=selected,rows=rows,
                **{k:packet[k]for k in ('source','source_sha256','choices_sha256','link_sha256')})

def ref_file(live,task,selected,file):
    """Rebind an edited model to its own terrain packet. Never trust a replacement packet."""
    owner=live['folder']
    original=owner/'ChoiceSite.json'
    folder=file.parent
    if folder==owner or not (folder/'ChoiceSite.json').is_file():return original,live['digest']
    header=choice_site._decode(choice_site._read(folder,'Placement.json',1))
    guard(header.get('id')==selected and header.get('reference')==task.proof['source_sha256'] and
          isinstance(header.get('review'),dict) and header['review'].get('id')==selected,
          '请把改绘副本与首次落位或对应的修订文件放在一起','Keep the model copy beside its original or revision documents')
    files=header.get('files')
    guard(isinstance(files,dict) and all(k in files for k in ('ChoiceSite.json','Edit.json')),
          '缺少修订资料','Missing revision records')
    proposal=choice_site._decode(choice_site._read(folder,'Edit.json',32,files['Edit.json']))
    guard(proposal.get('id')==selected,'修订方案不同','Different revision')
    replay=choice_site.review(live['plans'],live['design'],proposal)
    payload=choice_site._read(folder,'ChoiceSite.json',64,files['ChoiceSite.json'])
    expected=json.dumps(replay,ensure_ascii=False,allow_nan=False,indent=2).encode('utf8')
    guard(payload.replace(b'\r\n',b'\n')==expected,
          '修订资料与原始输入不匹配，请取回完整副本','Revision does not match the original inputs')
    return folder/'ChoiceSite.json',hashlib.sha256(payload).hexdigest()

def vector(a,b):
    """Preserve sub-millimetre import tolerance, without applying the editor's rounding as a scale."""
    if len(a)!=len(b):return
    n=len(a)
    dx=math.fsum(r[0]-l[0]for l,r in zip(a,b))/n
    dy=math.fsum(r[1]-l[1]for l,r in zip(a,b))/n
    for k in range(n):
        if all(math.hypot(b[(i+k)%n][0]-p[0]-dx,b[(i+k)%n][1]-p[1]-dy)<=.0001 for i,p in enumerate(a)):
            return dx,dy

def contents(p):
    return 'data:image/svg+xml;base64,'+base64.b64encode(p.svg().encode('utf8')).decode('ascii')

def checked_folder(p):
    parent=Path(p)
    guard(parent.is_dir() and not handoff._linked(parent.lstat()),'请选择本地目录','Choose a local folder')
    return parent

def new_folder(parent,title,build):
    parent=checked_folder(parent)
    name='Flowline_'+title+'_'+secrets.token_hex(5)
    dest=parent/name
    with tempfile.TemporaryDirectory(dir=parent,prefix='Flowline_Stage_')as work:
        root=Path(work)/name
        root.mkdir()
        build(root)
        guard(not dest.exists()and not dest.is_symlink(),'输出目录已存在','Destination exists')
        root.rename(dest)
    return dest

class Project:
    def __init__(self,task,selected):
        self.doc=task.proof
        self.seal=_fingerprint(self.doc)
        self.source=task.source
        self.margin=self.doc['setback_m']
        self.selected=selected
        self.ticket=task.ticket
        self.packet=original(self.doc)
        self.score=task.catalog[selected]['score']
        self.opt=option(self.packet,selected)
        self.blocks=[dict(zone=r['id'],index=p['index'],method=r['method'],area=p['area_m2'],clearance=p['clearance_m'],xy=p['xy'])
                     for r in self.opt['rows']for p in r['parts']]
        self.focus=self.plan=None
        self.nonce=secrets.token_hex(16)
    def select(self,zone,index):
        valid=type(index)is int and isinstance(zone,str)
        item=next((q for q in self.blocks if q['zone']==zone and q['index']==index),None)
        guard(valid and item,'请选择本方案内的一块设施','Select a footprint in this option')
        if self.focus!=item:
            self.measure=move_limits.prepare(self.doc,self.packet,self.selected,zone,index)
            self.focus=item;self.plan=None
        return item
    def check(self,x,y):
        guard(all(type(n)in (int,float)and -1.e8<n<1.e8 and math.isfinite(n) for n in (x,y)),
              '请输入有限的平移距离','Enter a finite displacement')
        return dict(self.measure(x,y),dx=x,dy=y)
    def art(self,en):
        import shift_base
        if self.plan is not None and self.plan[0]==en:return self.plan[1]
        part=self.focus
        page=shift_base.draw(self.doc,self.packet,self.selected,part['zone'],part['index'],en)
        page['identity']=_fingerprint(dict(template='Flowline.Move.1',input=self.score['input_sha256'],
                 source=self.doc['source_sha256'],map=self.doc['map'],setback=self.doc['setback_m'],
                 part=part,layout=self.opt,frame=page['frame'],origin=page['origin'],ppm=page['ppm'],en=en))
        self.plan=(en,page)
        return page
    def template(self,app,en,choose):
        import move_psd
        parent=choose()
        if not parent:return
        page=self.art(en);item=self.focus
        def build(root):
            p=root/'Move.psd'
            result=move_psd.write(p,page['base'],page['shape'],page['identity'],en,method=item['method'])
            v=move_psd.read(p,page['base'],page['shape'],page['identity'],en)
            guard(v==dict(dx=0,dy=0),'底图校准失败','PSD registration failed')
            choice_models.dump(root/'Template.json',dict(schema='Flowline.move/1',option=self.selected,zone=item['zone'],
                 part=item['index'],scale_px_m=page['ppm'],footprint_m2=item['area'],image_id=page['identity'],
                 original_sha256=handoff._hash(p),units='m',input_sha256=self.score['input_sha256']))
        folder=new_folder(parent,'Move',build)
        app._concept_output=folder
        return dict(folder=folder.name,ppm=page['ppm'])
    def read(self,app,task,en):
        formats=ops(app,task)
        f=app._ask('psd'+''.join(' '+t[1:]for t in formats),'Flowline')
        if not f:return
        suffix=f.suffix.lower()
        guard(f.is_file()and not handoff._linked(f.lstat()) and f.stat().st_size<=1024**3,
              '请选择可读的本地副本','Choose a local copy')
        item=self.focus;zone,part=item['zone'],item['index']
        if suffix=='.psd':
            import move_psd,folio_edit
            registered=folio_edit.read(self,f)
            if registered is not None:return registered
            issue=None
            for language in (en,not en):
                p=self.art(language)
                try:delta=move_psd.read(f,p['base'],p['shape'],p['identity'],language)
                except ValueError as e:
                    if issue is None or str(issue)==move_psd.WRONG:issue=e
                    continue
                dx=delta['dx'];dy=delta['dy']
                left,top,right,bottom=p['frame']
                guard(all(left<=x+dx<=right and top<=y+dy<=bottom for x,y in p['shape']),
                      '移动超出局部图框。请在这里输入米数，或把图层移回图框内。','Outside the local frame. Enter metres here or move the layer back inside.')
                return dict(self.check(dx/p['ppm'],-dy/p['ppm']),source='PSD',pixels=[dx,dy],ppm=p['ppm'])
            raise issue
        guard(suffix in formats,'请选本次导出的副本','Select a copy of this export')
        live,packet=verify(app,task,self.selected)
        worker,path,name=choice_models.tool(app,suffix)
        entry,digest_in=ref_file(live,task,self.selected,f)
        guard(handoff._hash(entry)==digest_in,'原记录已改变','Placement record changed')
        data=worker.extract(path,live['design']/name,entry,f,self.selected)
        guard(handoff._hash(entry)==digest_in,'资料在读取期间有变动','Packet changed during reading')
        guard(data['id']==self.selected,'请选择相同方案的副本','Different option selected')
        actual=choice_site.review(live['plans'],live['design'],data)
        for r in option(packet,self.selected)['rows']:
            for p in r['parts']:
                after=one(actual,self.selected,r['id'],p['index'])
                d=vector(p['xy'],after['xy'])
                if (r['id'],p['index'])==(zone,part):
                    guard(d,'分块形状改变。请用三维落位的读回改绘核对同面积变形。','Shape changed. Use Read edit in 3D placement for equal-area reshaping.')
                    answer=d
                else:
                    guard(d and math.hypot(*d)<.0001,'另有分块移动。请选中被移动的分块，或用三维落位读回多块改绘。','Another footprint moved. Select that part or use 3D placement for multiple edits.')
        if math.hypot(*answer)<.0001:answer=(0.,0.)
        return dict(self.check(*answer),source='SKP'if suffix=='.skp'else'BLEND')
    def write(self,app,task,report,root,en,dimensions,extras=()):
        import move_sheet
        item=self.focus
        model=task.recover(task.source,task.ticket,self.selected)
        guard(digest(model)==self.score['input_sha256'],'计算输入已变更','The scored input changed')
        (root/'Selected.inp').write_bytes(model.encode('utf8'))
        (root/'Reference.inp').write_bytes(task.source.encode('utf8'))
        names=move_sheet.write(root,self.doc,self.opt,item,report,en)
        note=dict(schema='Flowline.shift/1',units='m',source=self.doc['source_sha256'],option=self.selected,
                  design=self.score['input_sha256'],simulation='unchanged',terrain=dimensions,
                  original=item,check=report,files={n:handoff._hash(root/n)for n in ['Selected.inp','Reference.inp','Footprints.dxf','Footprints.csv',*names,*extras]})
        choice_models.dump(root/'Shift.json',note)
    def save(self,app,task,a,choose,home,report,en):
        guard(report.get('allowed') is True,'请先通过位置和净距核验','Check the location and setbacks first')
        native=a.get('models') is True
        item=self.focus
        if native:
            live,packet=verify(app,task,self.selected)
            edit=native_edit(packet,self.selected,item['zone'],item['index'],report['after_xy'])
            formats=ops(app,task)
            guard(formats,'未找到本次对应的模型程序','Matching model software unavailable')
            args=dict(op='readModel',origin='folder',lang='en' if en else 'zh',id=self.selected,
                      skp='.skp' in formats,blend='.blend' in formats)
            def additional(root):
                self.write(app,task,report,root,en,True)
            out=choice_models.execute(app,task,args,choose,home,translation=(edit,additional))
            if not out:return
            return dict(folder=out['folder'],models=out['formats'],details=out['detail_count'])
        parent=choose()
        if not parent:return
        def build(root):
            import choice_plan
            draft=copy.deepcopy(self.doc)
            for o in draft['options']:
                if o['score']['id']==self.selected:
                    for row in o['layout']['rows']:
                        if row['id']==item['zone']:
                            row['parts'][item['index']-1].update(xy=report['after_xy'],clearance_m=report['distance'])
            choice_site._clearances(draft,draft['map']['rings'])
            choice_plan.write(root,draft)
            extra=[]
            if a.get('terrain') is True:
                import shift_ground
                extra=shift_ground.write(root,app,task,self,report,'en' if en else 'zh')
            self.write(app,task,report,root,en,bool(extra),extra)
        folder=new_folder(parent,'Shift',build)
        app._concept_output=folder
        return dict(folder=folder.name,models=[],details=0)

def handle(app,task,a,choose,home):
    op=a['op'];selected=a.get('id')
    guard(a.get('ticket')==task.ticket and a.get('text')==task.source,'工程已更改，请重新生成方案','Source changed. Rebuild options.')
    guard(isinstance(selected,str) and task.progress.get('stage')=='complete'
          and selected in task.catalog,'候选已更新，请重新打开','Reopen a completed option')
    if op=='moveOpen':
        task.recover(task.source,task.ticket,selected)
        ctx=Project(task,selected)
        guard(ctx.blocks and all(row['status']=='placed' for row in task.catalog[selected]['layout']['rows']),
              '该选案尚未全部落位，请先调整条件','Resolve all unplaced footprints first')
        task.shift=ctx
        import shift_ground
        return dict(nonce=ctx.nonce,items=ctx.blocks,formats=ops(app,task),number=ctx.opt['index'],
                    terrain=bool(binding(app,task) or shift_ground.active(app,task)))
    ctx=getattr(task,'shift',None)
    guard(ctx and ctx.doc is task.proof and ctx.selected==selected and ctx.nonce==a.get('nonce')
          and ctx.ticket==task.ticket,'改图窗口已过期，请重新打开','This view has expired. Reopen it.')
    if op=='moveClose':
        task.shift=None
        return True
    guard(ctx.margin==task.proof.get('setback_m') and ctx.source==task.source
          and (op=='moveCheck' or ctx.seal==_fingerprint(task.proof)),
          '约束或方案已经变更，请重新生成方案','The constraints or shortlist changed. Run the search again.')
    item=ctx.select(a.get('zone'),a.get('index'))
    en=a.get('lang')=='en'
    if op=='moveTemplate':return ctx.template(app,en,choose)
    if op=='moveRead':return ctx.read(app,task,en)
    report=ctx.check(a.get('dx'),a.get('dy'))
    if op=='intake':
        import intake_service
        return intake_service.handle(app,task,ctx,item,a,choose,report,en)
    if op=='moveCheck':return report
    if op=='moveSave':return ctx.save(app,task,a,choose,home,report,en)
    if op=='moveSheet':
        import move_sheet
        guard(report.get('allowed') is True,'请检查净距','Check the proposed clearance')
        if a.get('terrain') is True:
            import shift_ground
            return contents(shift_ground.preview(app,task,ctx,report,'en' if en else 'zh'))
        return contents(move_sheet.draw(ctx.doc,ctx.opt,item,report,en))
    raise ValueError('无效操作 / Unknown action')
