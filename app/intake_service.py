"""Explore an RG's contributing fraction independently of a straight ground transect."""
import csv,math,secrets,copy,hashlib
from pathlib import Path
import move_service as moves,choice_site as site,choice_models,shift_ground
import opt_spatial as geo,source_intake,intake_line,intake_runs as calc
from plan_session import Search,digest,guard
from pair_export import cell

def ground(app,task,ctx,key):
    live=moves.binding(app,task)
    if live:
        live,original=moves.verify(app,task,ctx.selected)
        a=site._Bundle(live['plans'],'Choices.json');b=site._Bundle(live['design'],'Link.json')
        text,rings,areas=site._verify_choices(a)
        names,models=site._verify_site(b,text,a.doc['capacity'],rings,areas)
        guard(b.digest==original['link_sha256'] and a.digest==original['choices_sha256'],
              '模型记录已改变，请重新落位','Placement changed. Export again.')
        a.confirm();b.confirm()
        return models[key]['triangles'],('models',b.digest)
    if shift_ground.active(app,task):
        import site_origin
        origin=site_origin.check(app)
        src=task.ground_source
        guard(digest(task.source)==src['reference'] and src['reference']in origin['generated'],
              '当前场地与选案不符','Terrain and selection do not match')
        return src['tin'][key],('tin',src['sha'])
    return None,None

def on_way(p,q,ring):
    return geo._inside(p,ring)or geo._inside(q,ring)or any(geo._intersects(p,q,a,b)for a,b in geo._edges(ring))

class Study:
    def __init__(self,app,task,ctx,item,position):
        guard(item['method']=='rg' and not ctx.doc['volume_only'],
              '请选用有短历时降雨的雨水花园方案','Use a rain garden option with subdaily rain')
        guard(position['allowed'] or position['cause']=='unchanged','请先把分块移回可行位置','Resolve the footprint location first')
        self.lock=secrets.token_hex(16);self.stamp=0
        self.text=task.recover(task.source,task.ticket,ctx.selected)
        self.zone=key=item['zone'];self.part=item['index']
        self.dx,self.dy=position['dx'],position['dy']
        self.garden=position['after_xy'];self.ring=ctx.doc['map']['rings'][key]
        self.info=source_intake.inspect(self.text,key)
        self.area=item['area']
        self.others=[q['xy']for q in ctx.blocks if q is not item and q['zone']==key]
        guard(math.isclose(self.info['garden_m2'],math.fsum(q['area']for q in ctx.blocks if q['zone']==key),abs_tol=.0001,rel_tol=1.e-6),
              '模型中的花园面积与图中不符','Model and plan garden areas differ')
        self.avoid=ctx.doc['map']['exclusions']
        self.triangles,self.origin=ground(app,task,ctx,key)
        self.samples=self.worker=self.line=None
        self.formats=[s for s,path in [('skp',app._skp),('blend',app._blender)]if path]
        self.surface=self.edge=self.rim=None
        self.status=None
        if self.origin:
            import relief_data
            try:
                self.surface=relief_data.ground(self.triangles,self.ring)
                self.edge=relief_data.edge(self.triangles,self.garden)
            except ValueError as error:
                self.status=str(error)
    def check(self,a,ctx):
        guard(a.get('study')==self.lock and a.get('stamp')==self.stamp and
              (self.zone,self.part,self.dx,self.dy)==(ctx.focus['zone'],ctx.focus['index'],a.get('dx'),a.get('dy')),
              '试算位置或输入已变，请重新打开','The location or inputs changed. Reopen the study.')
    def validate(self,app,task,ctx):
        guard(task.recover(task.source,task.ticket,ctx.selected)==self.text,'原案已改变','The selected input changed')
        if self.origin:
            tris,origin=ground(app,task,ctx,self.zone)
            guard(origin==self.origin and tris==self.triangles,'地形变更，请重新核验场地并打开接水试算','Terrain changed. Verify the site and reopen the inflow study.')
    def trace(self,p):
        guard(self.triangles and isinstance(p,list) and len(p)==2 and all(calc.finite(x)for x in p),
              '请选择有效的地形点','Choose a valid ground point')
        line=intake_line.trace(self.triangles,self.ring,self.garden,p)
        q=line['points'][-1][2:]
        guard(not any(on_way(p,q,r)for r in self.others),'探查线穿过其他设施，请换一点','The line crosses another footprint. Choose another point.')
        line['excluded']=any(on_way(p,q,r)for r in self.avoid)
        return line
    def show(self,ctx):
        return dict(study=self.lock,stamp=self.stamp,zone=self.zone,part=self.part,info=self.info,area=self.area,
              relief=self.surface,formats=self.formats,edgeIssue=self.status,terrain=bool(self.origin),parts=1+len(self.others),ring=self.ring,garden=self.garden,others=self.others,
              exclusions=self.avoid,source=ctx.selected[:10],storms=bool(ctx.doc.get('storms')),
              step=ctx.score['design']['step_s'],resolution=ctx.score['design']['volume_quantum_m3'])
    def run(self,task,ctx,pct):
        # A stopped or invalid rerun must never leave the previous rows selectable.
        self.sections=None
        self.samples=self.models=self.headers=self.selected=None
        task.intake_pick=None
        self.worker=Search(task.engine,task.expected,task.workspace)
        try:
            data=calc.run(self.worker,self.text,self.info,pct,ctx.score['design'])
            self.worker.checkpoint()
            self.samples,self.models,self.headers=data
            self.selected=next(i for i,r in enumerate(self.samples)if r['key']=='trial')
            self.stamp+=1
        finally:self.worker=None
        return dict(stamp=self.stamp,rows=self.samples,trial=self.selected)
    def doc(self,ctx,idx):
        guard(self.samples and type(idx)is int and 0<idx<len(self.samples)-1,
              '请先选中已计算的中间档位','Select a simulated intermediate share')
        all_runs=[dict(s)for s in self.samples]
        for i,s in enumerate(all_runs):
            if 0<i<len(all_runs)-1:s['key']='trial' if i==idx else 'sample'
        return dict(schema='Flowline.intake/1',zone=self.zone,part=self.part,option=ctx.opt['index'],source=ctx.selected[:10],
               input_sha256=digest(self.text),reference_sha256=ctx.doc['source_sha256'],origin=self.origin,
               garden_m2=self.info['garden_m2'],piece_m2=self.area,impervious_m2=self.info['impervious_m2'],
               parts=len(self.others)+1,dx=self.dx,dy=self.dy,ring=self.ring,garden=self.garden,line=self.line,
               runs=[all_runs[i]for i in (0,idx,len(all_runs)-1)],all_runs=all_runs,routing=all_runs[-1]['routing'],
               info=self.info,selected=idx,storm_scope='one original event',search_had_sweep=bool(ctx.doc.get('storms')),
               step_s=ctx.score['design']['step_s'],resolution_m3=ctx.score['design']['volume_quantum_m3'])
    def plate(self,doc):
        guard(self.surface and self.line,'请先查询有地形的剖线','Trace a verified section first')
        return dict(doc,relief=self.surface,rim=self.rim,others=self.others,exclusions=self.avoid,triangles=self.triangles)
    def save(self,root,ctx,doc,en,relief=False,models=None):
        import intake_sheet,choice_plan,handoff
        draft=copy.deepcopy(ctx.doc)
        for opt in draft['options']:
            if opt['score']['id']==ctx.selected:
                row=next(r for r in opt['layout']['rows']if r['id']==self.zone)
                row['parts'][self.part-1]['xy']=self.garden
        site._clearances(draft,draft['map']['rings'])
        choice_plan.write(root,draft)
        model_dir=root/'Models';model_dir.mkdir()
        for i,(s,txt)in enumerate(zip(doc['all_runs'],self.models)):
            name=f"{i:02d}-{s['key']}.inp"
            guard(digest(txt)==s['input_sha256'],'输入记录不匹配','Inputs changed')
            (model_dir/name).write_bytes(txt.encode('utf8'));s['input']='Models/'+name
        (root/'Trial.inp').write_bytes(self.models[doc['selected']].encode('utf8'))
        columns='key input pct equivalent_m2 inflow_m3 surface_m3 evap_m3 infil_m3 initial_m3 storage_m3 error_pct peak_lps runoff_m3 routing flood_m3 flood_loss_m3 flooded worse unconverged_pct input_sha256'.split()
        with (root/'Trials.csv').open('x',encoding='utf-8-sig',newline='')as f:
            out=csv.writer(f);out.writerow(columns)
            for s in doc['all_runs']:
                out.writerow([''if not s['routing']and k in('flood_m3','flood_loss_m3','flooded','worse')else s[k]for k in columns])
        if doc['line']:
            with (root/'Ground.csv').open('x',encoding='utf-8-sig',newline='')as f:
                out=csv.writer(f);out.writerow(['distance_m','z_m','x_m','y_m']);out.writerows(doc['line']['points'])
        intake_sheet.write(root,doc,en)
        if relief:
            import relief_data
            plate=self.plate(doc)
            relief_data.write(root,plate,en)
            if models:relief_data.native(root,plate,models,en)
        choice_models.dump(root/'Checks.json',self.headers)
        doc['files']={p.relative_to(root).as_posix():handoff._hash(p)for p in root.rglob('*')if p.is_file()}
        choice_models.dump(root/'Intake.json',doc)

def stop(task,a):
    ctx=getattr(task,'shift',None)
    study=getattr(ctx,'study',None)
    if ctx and study and study.lock==a.get('study') and ctx.nonce==a.get('nonce') and study.worker:
        worker=study.worker
        if worker:worker.cancel();return True
    return False

def handle(app,task,ctx,item,a,choose,position,en):
    op=a.get('action')
    if op=='open':
        study=Study(app,task,ctx,item,position)
        task.intake_pick=None
        ctx.study=study
        return study.show(ctx)
    study=getattr(ctx,'study',None)
    guard(study,'请重新打开接水试算','Reopen the inflow study')
    study.check(a,ctx)
    if isinstance(op,str) and op.startswith('section'):
        import section_study
        return section_study.handle(study,app,task,ctx,a,choose,en)
    if op=='close':
        ctx.study=None
        return True
    # Do not read out or adopt a cached terrain after its linked sources changed.
    if study.origin and (op in ('sheet','relief','select','run') or (op=='point' and a.get('point') is not None)):
        study.validate(app,task,ctx)
    if op=='point':
        p=a.get('point')
        trace=None if p is None else study.trace(p)
        import relief_data
        rim=relief_data.rim(study.edge,trace)
        study.sections=None
        study.line,study.rim=trace,rim
        study.stamp+=1
        return dict(stamp=study.stamp,line=trace,rim=rim)
    if op=='run':return study.run(task,ctx,a.get('pct'))
    if op=='select':
        doc=study.doc(ctx,a.get('pick'))
        row=doc['runs'][1]
        task.intake_pick=dict(id=ctx.selected,zone=study.zone,token=secrets.token_hex(24),seal=ctx.seal,
                              pct=row['pct'],hash=row['input_sha256'])
        return dict(zone=study.zone,token=task.intake_pick['token'],pct=row['pct'],
                    routed=row['routing'],worse=row['worse'],flooded=row['flooded'],unconverged=row['unconverged_pct'],
                    line=study.line and dict(rise=study.line['rise_m'],excluded=study.line['excluded']),
                    warning=bool(row['notes'] or row['warnings'] or row['issues'] or row['risk_notes']))
    if op in ('sheet','relief','save'):
        import intake_sheet
        doc=study.doc(ctx,a.get('pick'))
        if op=='sheet':return moves.contents(intake_sheet.draw(doc,en))
        if op=='relief':
            import relief_sheet
            return moves.contents(relief_sheet.draw(study.plate(doc),en))
        extra=a.get('relief') is True
        if extra:study.plate(doc)
        requested=[k for k in ('blend','skp')if a.get(k)is True]
        guard(not requested or extra and set(requested)<=set(study.formats),'请重新检查本机三维程序和地形开关','Check modelling tools and the terrain option')
        models={k:(app._blender if k=='blend'else app._skp)for k in requested}
        dest=choose()
        if not dest:return
        study.validate(app,task,ctx)
        folder=moves.new_folder(dest,'Intake',lambda root:study.save(root,ctx,doc,en,extra,models))
        app._concept_output=folder
        return dict(folder=folder.name,count=len(doc['files'])+1)
    raise ValueError('无效操作 / Invalid action')

def restore(app,task,a):
    rec=getattr(task,'intake_pick',None)
    guard(rec and rec['id']==a.get('id') and rec['token']==a.get('token') and task is app._concept
          and rec['seal']==moves._fingerprint(task.proof),'试算已过期，请重新运行','Reopen the inflow study and rerun')
    original=task.recover(task.source,task.ticket,rec['id'])
    text=source_intake.change(original,rec['zone'],rec['pct'])
    if rec.get('section'):
        import section_cases
        text=section_cases.change(text,rec['zone'],**rec['section'])
    guard(digest(text)==rec['hash'] and text!=original,'试算输入不一致','Inflow model changed')
    if a.get('op')=='draftIntake':
        app._model=None
        app._enc='utf-8'
        task.intake_pick=None
    return dict(text=text,name=('Section-'if rec.get('section')else 'Intake-')+rec['hash'][:8]+'.inp')
