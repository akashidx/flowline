"""Nine simulations around a single verified FL_RG deployment. No external files in the active project."""
import secrets, math, copy, csv
from pathlib import Path
from plan_session import Search,guard,digest
import intake_runs as calc, move_service as moves
from pair_export import cell

def levels(info,low_high=None):
    out=[]
    if low_high is not None:
        guard(type(low_high)is list and len(low_high)==4 and all(calc.finite(x) for x in low_high),
              '请输入两组上下限，单位毫米','Enter both pairs of bounds in mm')
    for j,(key,ratio) in enumerate((('height_mm',.5),('soil_mm',.4))):
        mid=info[key]
        lo,hi=low_high[2*j:2*j+2] if low_high is not None else [round(mid*(1-ratio),3),round(mid*(1+ratio),3)]
        guard((10,50)[j]<=lo<mid<hi<=(1000,3000)[j] and hi>=mid+.01 and lo<=mid-.01,
              '上下限须在基准两侧且相隔至少 0.01 mm。表层范围 10–1,000 mm，土层 50–3,000 mm。','Use 10–1,000 mm for surface and 50–3,000 mm for soil. Bracket the reference by at least 0.01 mm.')
        out.append([lo,mid,hi])
    return out

def ranking(rows,limits):
    guard(type(limits)is list and len(limits)==3 and all(x is None or calc.finite(x) and 0<=x<1.e12 for x in limits),
          '上限应为非负数，留空则不限','Enter nonnegative limits or leave blank')
    # Filter on the unrounded readings; only absorb floating point noise.
    keys=('surface_m3','peak_lps','section_mm')
    guard(len(rows)==9 and all(calc.finite(r.get(k)) and r[k]>=0 for r in rows for k in keys),
          '无法核对全部构造读数','Missing or invalid section readings')
    flags=[]
    for row in rows:
        fail=[k for k,t in zip(keys,limits)if t is not None and row[k]>t and not math.isclose(row[k],t,rel_tol=1.e-12,abs_tol=1.e-10)]
        if row['worse']:fail.append('risk')
        flags.append(fail)
    valid=[i for i,f in enumerate(flags)if not f]
    # Do not erase real differences at the display precision.
    values=[tuple(round(r[k],10)for k in keys) for r in rows]
    def dominates(a,b):
        return values[a]!=values[b] and all(x<=y for x,y in zip(values[a],values[b]))
    front=[i for i in valid if not any(dominates(j,i)for j in valid)]
    def best(j):
        return min(front,key=lambda i:(values[i][j],values[i][2],values[i][0],values[i][1],abs(i-4),i),default=None)
    return dict(limits=limits,flags=flags,valid=valid,front=front,best=[best(i)for i in range(3)])

def enrich(rows,info):
    for i,r in enumerate(rows):
        r.update(index=i,section_mm=r['height_mm']+r['soil_mm'],
                 capacity_m3=info['garden_m2']*r['height_mm']*info['void_fraction']/1000,
                 retained_m3=r['storage_m3']-r['initial_m3'])
    guard(len(rows)==9 and rows[4]['key']=='original','构造基准位置异常','Invalid section reference')
    return rows

def recap(r):
    return {k:v for k,v in r.items()if k not in ('series',)}

def checkidx(i):
    guard(type(i)is int and 0<=i<9,'请选择九格中的一个构造','Choose a section in the matrix')
    return i

def triple(i,j):
    guard(i!=j and 4 not in (i,j),'请选择两个不同于基准的构造','Select two different alternatives to the reference')
    return [4,i,j]

class Survey:
    def __init__(self,s,idx):
        import section_cases as rg
        self.model=s.models[idx]
        self.ref=s.samples[idx]
        self.info=rg.inspect(self.model,s.zone)
        self.lock=secrets.token_hex(16)
        self.idx=idx
        self.rev=None
    def run(self,s,task,a):
        import section_cases as rg
        self.rev=None
        task.intake_pick=None
        hs,ds=levels(self.info,a.get('bounds'))
        s.worker=Search(task.engine,task.expected,task.workspace)
        try:
            rows,models,headers=rg.run(s.worker,self.model,s.zone,hs,ds,expected=self.ref)
            s.worker.checkpoint()
            enrich(rows,self.info)
            # A lower routing share can itself have increased flooding.
            if getattr(s,'headers',None):
                import hydraulic_qa
                from plan_session import flood_ok
                prior=s.headers[-1]
                for row,header in zip(rows,headers):
                    check=hydraulic_qa.compare(prior['audit'],header['audit'])
                    row['worse_from_option']=not check['ok'] or not flood_ok(prior,header)
                    if row['worse_from_option']:
                        row['worse']=True
                        row['worse_nodes']=sorted(set(row['worse_nodes'])|set(check['worse_nodes']))
                        row['risk_notes']+=check['errors']
            guard(models[4]==self.model and all(digest(m)==r['input_sha256']for m,r in zip(models,rows)),
                  '构造输入核对失败','Check the section inputs')
            self.rows,self.models,self.headers=rows,models,headers
            self.rev=secrets.token_hex(16)
        finally:s.worker=None
        return dict(rows=list(map(recap,rows)),rev=self.rev,rank=ranking(rows,a.get('limits',[None]*3)))
    def doc(self,s,ctx,rank,i,j):
        picks=triple(i,j)
        layers=[dict(r,input=f'Models/{k+1:02d}.inp') for k,r in enumerate(self.rows)]
        line=None if not s.line else {k:s.line[k]for k in ('excluded','rise_m','fall_m','start','end','kind')}
        return dict(schema='Flowline.section/1',zone=s.zone,option=ctx.opt['index'],part=s.part,parts=1+len(s.others),
            info=self.info,rank=rank,picks=picks,runs=[layers[k]for k in picks],all_runs=layers,
            selected=i,reference=4,source=digest(self.model),option_sha256=digest(s.text),
            site_sha256=ctx.doc['source_sha256'],line=line,
            step_s=ctx.score['design']['step_s'],resolution_m3=ctx.score['design']['volume_quantum_m3'],
            scope='Single original event. All RG units of one parcel. No grading, excavation or field survey.')
    def write(self,folder,doc,models,en):
        import handoff, section_plate,choice_models
        (folder/'Models').mkdir()
        for row,text in zip(doc['all_runs'],self.models):
            (folder/row['input']).write_bytes(text.encode('utf8'))
        (folder/'Section.inp').write_bytes(self.models[doc['selected']].encode('utf8'))
        choice_models.dump(folder/'Checks.json',self.headers)
        fields=('height_mm','soil_mm','section_mm','capacity_m3','surface_m3','inflow_m3','infil_m3','evap_m3','initial_m3','storage_m3','retained_m3','residual_m3','error_pct','rain_mm','peak_lps','peak_at','runoff_m3','continuity_pct','routing','flood_m3','flood_loss_m3','flooded','unconverged_pct','worse','control','input','input_sha256')
        with (folder/'Sections.csv').open('x',encoding='utf-8-sig',newline='')as f:
            writer=csv.writer(f)
            writer.writerow(['case','on_board','on_front','excluded_by',*fields])
            for k,r in enumerate(doc['all_runs']):
                writer.writerow([k+1,k in doc['picks'],k in doc['rank']['front'],'|'.join(doc['rank']['flags'][k]),*[None if key=='worse' and not r['routing'] else cell(r[key]) if isinstance(r[key],str) else r[key] for key in fields]])
        section_plate.write(folder,doc,en)
        if models:
            import section_solid
            section_solid.write(folder,doc,models,en)
        doc['files']={p.relative_to(folder).as_posix():handoff._hash(p)for p in folder.rglob('*')if p.is_file()}
        choice_models.dump(folder/'Section.json',doc)

def handle(s,app,task,ctx,a,choose,en):
    op=a['action']
    pick=a.get('pick')
    s.doc(ctx,pick)
    if op=='sectionStart':
        s.validate(app,task,ctx)
        s.sections=u=Survey(s,pick)
        task.intake_pick=None
        return dict(session=u.lock,info=u.info,grid=levels(u.info),ref=recap(u.ref),resolution=ctx.score['design']['volume_quantum_m3'])
    u=getattr(s,'sections',None)
    guard(u and u.lock==a.get('session') and u.idx==pick and s.models[pick]==u.model,
         '接水选择已变，请重新打开构造比选','Inflow changed. Reopen the section study.')
    if op=='sectionEnd':
        s.sections=None
        return True
    if op=='sectionRun':
        s.validate(app,task,ctx)
        return u.run(s,task,a)
    guard(u.rev and u.rev==a.get('rev'),'请先复算九种构造','Rerun all nine sections')
    rank=ranking(u.rows,a.get('limits'))
    if op=='sectionRank':
        s.validate(app,task,ctx)
        task.intake_pick=None
        return rank
    i=checkidx(a.get('caseIndex'))
    j=checkidx(a.get('other'))
    doc=u.doc(s,ctx,rank,i,j)
    s.validate(app,task,ctx)
    if op.startswith('sectionRain'):
        import rain_study
        return rain_study.handle(s,u,ctx,task,app,a,choose,doc,en)
    if op in ('sectionFolio','sectionIssue'):
        import folio_service
        return folio_service.handle(s,u,ctx,task,app,a,choose,doc,en)
    if op=='sectionPlate':
        import section_plate
        return moves.contents(section_plate.draw(doc,en))
    if op=='sectionSave':
        models={k:getattr(app,'_'+('blender'if k=='blend'else 'skp'))for k in ('skp','blend') if a.get(k)is True}
        guard(set(models)<=set(s.formats) and all(models.values()),'三维接口不可用，请重选格式','Check available 3D formats')
        dest=choose()
        if not dest:return
        s.validate(app,task,ctx)
        folder=moves.new_folder(dest,'Section',lambda path:u.write(path,doc,models,en))
        app._concept_output=folder
        return dict(folder=folder.name,count=len(doc['files'])+1)
    guard(op=='sectionAdopt','未知构造操作','Unknown section action')
    guard(i in rank['valid'],'超出目标或存在风险，请改选合格的构造','Select a case that passes the active filters and flood checks.')
    row=u.rows[i]
    details=dict(height_mm=row['height_mm'],soil_mm=row['soil_mm'])
    task.intake_pick=dict(id=ctx.selected,zone=s.zone,token=secrets.token_hex(24),seal=ctx.seal,
                          pct=row['pct'],hash=row['input_sha256'],section=details)
    return dict(zone=s.zone,token=task.intake_pick['token'],pct=row['pct'],section=details,
                routed=row['routing'],worse=row['worse'] or u.ref['worse'],flooded=row['flooded'],
                unconverged=row['unconverged_pct'],
                line=s.line and dict(rise=s.line['rise_m'],excluded=s.line['excluded']),
                warning=bool(row['notes'] or row['warnings'] or row['issues'] or row['risk_notes']))
