"""Hold the layout, inflow share and layers fixed while changing the test conditions."""
from __future__ import annotations
import copy,csv,hashlib,json,math,secrets
from pathlib import Path
import hydraulic_qa,section_cases,rain_cases,rain_metrics,move_service,handoff,choice_models
from plan_session import guard,digest,flood_ok,Search,Cancelled
CODES=('original','front','back','plus20','tail6','tail24','fine')
SHAPES=CODES[:4]
CHANGED=('构造、接水档或原工程已变，请返回九格重新复核','The site, inflow or sections changed. Start a new review.')
EXPIRED=('本次复核已更改，请使用最新结果','The review changed. Use the latest results.')
FIELDS=('rain_mm','peak_lps','runoff_m3','surface_m3','initial_m3','storage_m3')
def fingerprint(o):
    return digest(json.dumps(o,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False))
def equal(a,b):
    return type(a)in(int,float)and type(b)in(int,float)and math.isclose(a,b,rel_tol=1.e-8,abs_tol=1.e-7)
def identity(doc):
    keys='schema reference zone part option selected source option_sha256 site_sha256 picks step_s resolution_m3'.split()
    return fingerprint(dict({k:doc[k]for k in keys},rank=doc['rank'],runs=[{k:r[k]for k in ('index','input_sha256','height_mm','soil_mm','pct',*FIELDS)}for r in doc['runs']]))
def shape(i,j,k):
    return dict(index=i,height_mm=j['height_mm'],soil_mm=j['soil_mm'],pct=j['pct'],
                input_sha256=j['input_sha256'],excluded=list(k))
def lineup(doc):
    return [shape(i,r,doc['rank']['flags'][i])for i,r in zip(doc['picks'],doc['runs'])]
def choices(text):
    opts=rain_cases.catalog(text)
    guard(tuple(i['code']for i in opts)==CODES and opts[0]['available'],*CHANGED)
    return opts

def inspect_pairs(runs,hydro):
    base=runs[0]
    for row,h in zip(runs,hydro):
        guard(all(row[k]==base[k]for k in ('n','step_s','first','last','flow','rain_step_s','rain_mm','routing','routing_step_s')),*CHANGED)
        risk=hydraulic_qa.compare(hydro[0]['audit'],h['audit'])
        guard(not any(n.get('code')=='audit_invalid'for n in risk['errors']),*CHANGED)
        row['worse']=bool(not risk['ok']or not flood_ok(hydro[0],h))if base['routing']else None
        row['worse_nodes']=sorted(set(risk['worse_nodes']))
        row['risk_errors']=[n['code']for n in risk['errors']]
        if row['routing']and not flood_ok(hydro[0],h):row['risk_errors'].append('sampled_system_flood')
        row['delta']={k:row[k]-base[k]for k in FIELDS[1:]}
        row['missed_nodes']=[k for k,n in (row.get('nodes')or{}).items()if n.get('missed')]
        guard(row['routing'] or row['flooded']is None,*CHANGED)

def summarize(doc):
    """No weighted score. Per-metric wins, ties and losses use displayed resolution."""
    events=doc['events']
    group=[e for e in events if e['code']in SHAPES]
    results=[]
    for index in (1,2):
        cases=[e['runs'][index]for e in group]
        changes={}
        for key,quant in [('surface_m3','garden_resolution_m3'),('peak_lps',None),('runoff_m3','resolution_m3')]:
            counts=[0,0,0]
            for r in cases:
                v=r['delta'][key]
                # Two rounded reports may differ by one quantum due to rounding alone.
                tolerance=max(.0005,r[quant]if quant else 0)
                bucket=0 if v < -tolerance-1.e-8 else 2 if v>tolerance+1.e-8 else 1
                counts[bucket]+=1
            changes[key]=counts
        risk=[e['code']for e in group if e['runs'][index]['worse']]
        results.append(dict(changes=changes,worse=risk))
    return dict(count=len(group),comparisons=results,
        affected=[e['code']for e in events if any(r['unconverged_pct']for r in e['runs'])],
        risk=[e['code']for e in events if any(r['worse']for r in e['runs'])],
        flooded=[e['code']for e in events if any(r['flooded']for r in e['runs'])],
        missed=[e['code']for e in events if any(r['missed_nodes']for r in e['runs'])])

class Review:
    def __init__(self,doc,models,rev):
        ids=doc['picks']
        guard(doc.get('schema')=='Flowline.section/1'and doc.get('reference')==4 and len(doc['runs'])==len(ids)==3
            and len(models)==9 and all(type(n)is int and 0<=n<9 for n in ids) and ids[0]==4 and len(set(ids))==3
            and ids[1]==doc['selected']and all(r['index']==k for r,k in zip(doc['runs'],ids)),*CHANGED)
        self.origin=identity(doc)
        self.rev=rev
        self.picks=doc['picks'][:]
        self.models=tuple(models[i]for i in self.picks)
        self.reference=copy.deepcopy(doc['runs'])
        self.variants=lineup(doc)
        self.zone=doc['zone']
        guard(self.picks[0]==4 and len(self.picks)==len(set(self.picks))==3,*CHANGED)
        self.signed=tuple(v['input_sha256']for v in self.variants)
        guard(digest(self.models[0])==doc['source']and tuple(map(digest,self.models))==self.signed,*CHANGED)
        main=section_cases.inspect(self.models[0],self.zone)
        for v,text in zip(self.variants,self.models):
            guard(equal(v['pct'],main['original_pct'])and text==section_cases.change(self.models[0],self.zone,v['height_mm'],v['soil_mm']),*CHANGED)
        self.available=choices(self.models[0])
        self.seed=dict(schema='Flowline.weather/1',option=doc['option'],zone=self.zone,part=doc['part'],
            site_sha256=doc['site_sha256'],option_sha256=doc['option_sha256'],source=doc['source'],
            variants=self.variants,picks=self.picks,limits=doc['rank']['limits'],available=self.available,
            scope='One fixed layout and connected fraction. Each condition uses 05, A, B. Separate simulations. No return periods.')
        self.key=None;self.doc=None;self.queue=[];self.names={};self.ready=None

    def matches(self,doc,u):
        return (self.origin==identity(doc) and self.rev==u.rev and self.models==tuple(u.models[i]for i in self.picks))

    def begin(self,items):
        allowed={o['code']for o in self.available if o['available']}
        guard(type(items)is list and 1<=len(items)<=len(CODES) and all(type(i)is str and i in allowed for i in items)
              and items[0]=='original' and len(set(items))==len(items),
              '请保留原雨，仅选择可用且不重复的条件','Keep the original. Select only available, distinct conditions.')
        self.ready=None;self.key=secrets.token_hex(16)
        self.queue=[k for k in CODES if k in items]
        self.doc=dict(copy.deepcopy(self.seed),selected=self.queue[:],events=[],failed=[],diagnostics=[])
        self.names={}
        return self.view()

    def view(self):
        return copy.deepcopy(dict(key=self.key,ready=self.ready,next=self.queue[0]if self.queue else None,
            overview=self.seed,doc=self.doc if self.ready else None,
            failed=self.doc['failed']if self.doc else [],done=(len(self.doc['selected'])-len(self.queue))if self.doc else 0))

    def run_event(self,worker,code,parent=None):
        runs=[];hydro=[];items={}
        for j,(model,variant) in enumerate(zip(self.models,self.variants)):
            worker.checkpoint()
            input_model=self.names[parent['runs'][j]['input']]if parent else model
            if parent:
                guard(digest(input_model)==parent['runs'][j]['input_sha256']and input_model==rain_cases.apply(model,parent['code']),*CHANGED)
            text=rain_cases.apply(input_model,code)
            if j==0:original=text
            # The same storm and runtime must remain after re-applying only layer changes.
            guard(text==section_cases.change(original,self.zone,variant['height_mm'],variant['soil_mm']),*CHANGED)
            row={}
            def read(out,report,snap):
                row.update(rain_metrics.read(text,report,snap,self.zone,out))
            snap,h=worker._simulate(text,on_verify=read)
            guard(snap.get('source')==digest(text)[:10] and row.get('input_sha256',digest(text))==digest(text),*CHANGED)
            guard(all(row[k]==snap['timing'][k] for k in ('first','last','n','step_s')),*CHANGED)
            if code=='original':
                guard(text==model and all(equal(row[k],self.reference[j][k])for k in FIELDS),*CHANGED)
            if code in ('fine','tail6','tail24'):
                compare=parent['runs'][j]if parent else self.reference[j]
                guard(equal(row['rain_mm'],compare['rain_mm']),'诊断时总雨量已变','Rain total changed in the diagnostic')
            part='08-'+parent['code']+'-fine'if parent else str(CODES.index(code)+1).zfill(2)+'-'+code
            fname='Inputs/'+part+'/'+('05','A','B')[j]+'.inp'
            items[fname]=text
            row.update(index=variant['index'],input=fname,input_sha256=digest(text),n=snap['timing']['n'],
                       first=snap['timing']['first'],last=snap['timing']['last'])
            runs.append(row);hydro.append(h)
        inspect_pairs(runs,hydro)
        if code not in SHAPES:
            for j,row in enumerate(runs):
                base=(parent or self.doc['events'][0])['runs'][j]
                row['vs_parent'if parent else 'vs_original']={k:row[k]-base[k]for k in FIELDS[1:]}
        return dict(code=code,runs=runs),items

    def step(self,key,code,worker):
        guard(self.key and key==self.key and self.queue and self.queue[0]==code,*EXPIRED)
        try:
            event,files=self.run_event(worker,code)
            worker.checkpoint()
        except Cancelled:
            self.key=None;self.queue=[]
            raise
        except ValueError as exc:
            if code=='original' or any(msg in str(exc)for msg in CHANGED)or 'Unexpected engine'in str(exc):
                self.key=None;self.queue=[]
                raise
            # Failed optional checks remain named in the export, never treated as zero.
            self.doc['failed'].append(dict(code=code,reason=str(exc)[:420]))
        else:
            self.doc['events'].append(event)
            self.names.update(files)
        self.queue.pop(0)
        if not self.queue:
            self.doc['summary']=summarize(self.doc)
            self.ready=fingerprint(self.doc)
        return self.view()
    def detail(self,code,worker):
        guard(code in SHAPES[1:]and not any(e['parent']==code for e in self.doc['diagnostics']),*EXPIRED)
        base=next((e for e in self.doc['events']if e['code']==code),None)
        guard(base and self.ready and not self.queue,*EXPIRED)
        added,files=self.run_event(worker,'fine',parent=base)
        worker.checkpoint()
        added.update(code=code+'-fine',parent=code)
        for old,new in zip(base['runs'],added['runs']):
            guard(new['step_s']<old['step_s']and old['step_s']%new['step_s']==0 and
                old['routing_step_s']==new['routing_step_s'],*CHANGED)
        draft=dict(self.doc,diagnostics=self.doc['diagnostics']+[added])
        self.ready=fingerprint(draft);self.doc=draft;self.names.update(files)
        return self.view()
    def check(self,request):
        guard(self.ready and request.get('ready')==self.ready and request.get('job')==self.key and
              fingerprint(self.doc)==self.ready and not self.queue,*EXPIRED)
        entries=[r for e in self.doc['events']+self.doc['diagnostics']for r in e['runs']]
        guard(len(entries)==len(self.names) and all(digest(self.names.get(r['input'],''))==r['input_sha256']for r in entries),*EXPIRED)
    def save(self,folder,en):
        import rain_plate
        doc=copy.deepcopy(self.doc)
        guard(self.ready==fingerprint(doc),*EXPIRED)
        root=Path(folder)
        rain_plate.write(root,doc,en)
        rows=[];nodes=[]
        for event in doc['events']+doc['diagnostics']:
            for role,r in zip(['05','A','B'],event['runs']):
                text=self.names[r['input']]
                guard(digest(text)==r['input_sha256'],*CHANGED)
                dest=root/r['input'];dest.parent.mkdir(exist_ok=True,parents=True)
                with dest.open('xb')as f:f.write(text.encode('utf8'))
                base=[event['code'],role,r['index']+1,r['input']]
                rows.append([*base,*(r.get(k)for k in COLUMN),r['delta']['surface_m3'],r['delta']['peak_lps'],r['delta']['runoff_m3']])
                for key,n in (r['nodes']or{}).items():
                    nodes.append([*base,safe(key),*(safe(n.get(k))for k in NODE),key in r['worse_nodes']])
        for file,fields,table in [('Runs',COLUMN+['change_out_m3','change_peak_lps','change_runoff_m3'],rows),
                                 ('Nodes',['node',*NODE,'worse'],nodes)]:
            with (root/(file+'.csv')).open('x',encoding='utf-8-sig',newline='')as f:
                c=csv.writer(f);c.writerow(['event','choice','cell','input',*fields]);c.writerows(table)
        (root/'Readme.txt').write_text(notes(doc,en),'utf-8-sig')
        guard(fingerprint(doc)==self.ready,*EXPIRED)
        files={f.relative_to(root).as_posix():handoff._hash(f)for f in root.rglob('*')if f.is_file()}
        choice_models.dump(root/'Review.json',dict(doc,files=files,review_sha256=self.ready,language='en'if en else 'zh'))
        return len(files)+1

def safe(v):
    return "'"+v if isinstance(v,str)and v.lstrip().startswith(('=','-','@','+'))else v

COLUMN='rain_mm step_s n first last peak_lps runoff_m3 resolution_m3 inflow_m3 surface_m3 initial_m3 storage_m3 garden_resolution_m3 error_pct continuity_pct routing flooded worse flood_loss_m3 routing_pct unconverged_pct input_sha256'.split()
NODE='peak_lps saved_lps volume_m3 hours time saved_at missed volume_below_resolution'.split()

def notes(doc,en):
    if en:
        lines=['FLOWLINE    /    REVIEW BEFORE CHOOSING A',
         '05 is the selected inflow share with original layers. A and B change layers here. Every row uses the same layout, inflow share and storm for all three cases. No return period is implied.',
         'Original rainfall, front/back reordering and +20% are separate tests. Fine saves more times. Tail variants extend the original model end by 6 or 24 h with no added rain. Existing inflows and boundary changes may continue. Final storage is not drawdown time.',
         'Open any Inputs file for a separate simulation. Runs.csv has one row per input. Change columns use the reference 05 from that row group only. Nodes.csv lists reported flooding only. Blank fields indicate missing or inapplicable values. Check the routing flag.',
         'Peak runoff is read at saved times. The node report covers the full simulation. A zero at saved points does not rule out a short overflow. Check volume resolution, nonconvergence and water balance. See Review.json for the exact codes, warnings and digests.',
         'Validation only. Any material or ground change requires new calculations.']
    else:
        lines=['FLOWLINE    /    采用 A 前，换雨复核',
         '05 是当前接水档的原构造。A 与 B 改花园层厚。同一行的三个输入固定布局、接水比例和降雨。合成雨不代表特定重现期。',
         '前峰、后峰重排原雨。加量将原雨放大至 1.2 倍。细步只缩短保存间隔。延时从原计算截止点再算 6 或 24 小时，雨量计不增加降雨，既有入流和边界仍可能变化。末存量不能换算成排空时间。',
         'Inputs 里的 INP 可以单独重算。Runs.csv 每行对应一个输入，change 列只与同场次的 05 相减。Nodes.csv 只列报告中有溢流的节点。空白为无读数或不适用。先看 routing 是否计算管网。',
         '全场峰值取保存点。节点同时列全程报告与保存峰值，保存点全零仍可能漏掉短时溢流。需核对体积分度、未收敛和水量误差。Review.json 含完整记录、告警和文件摘要。',
         '此表供复核，场地或材料条件改变后需重新模拟。']
    lines.extend(['',str(doc['zone'])+'    05 / A / B    '+doc['source'][:16]])
    if doc['diagnostics']:
        lines+=['','Additional shorter intervals appear in the CSV files and Inputs, outside the main comparison and drawing.' if en else '补充细步在两份 CSV 和 Inputs 的 08 目录，未计入主表和图纸。']
        lines+=['  '+row['code']+'   '+str(row['runs'][0]['step_s'])+' s'for row in doc['diagnostics']]
    for row in doc['failed']:lines.append(row['code']+'    '+row['reason'])
    return '\n'.join(lines)

def handle(s,u,ctx,task,app,a,choose,doc,en):
    op=a['action']
    def check():
        guard(s.sections is u and task.shift is ctx and ctx.study is s and ctx.doc is task.proof
              and task.source==ctx.source and u.rev==a.get('rev') and u.models[4]==s.models[u.idx],*CHANGED)
        s.validate(app,task,ctx)
    check()
    review=getattr(u,'weather',None)
    if op=='sectionRainOpen':
        if not review or not review.matches(doc,u):
            u.weather=review=Review(doc,u.models,u.rev)
        return review.view()
    guard(review and review.matches(doc,u),*CHANGED)
    if op=='sectionRainStart':
        return review.begin(a.get('tests'))
    if op=='sectionRainStep':
        worker=Search(task.engine,task.expected,task.workspace)
        s.worker=worker
        try:
            response=review.step(a.get('job'),a.get('code'),worker)
            check()
            return response
        finally:s.worker=None
    review.check(a)
    if op=='sectionRainDetail':
        worker=Search(task.engine,task.expected,task.workspace)
        s.worker=worker
        try:
            data=review.detail(a.get('code'),worker)
            check()
            return data
        finally:s.worker=None
    lang=a.get('paper')
    guard(lang in ('zh','en'),'请选择图纸语言','Select sheet language')
    if op=='sectionRainPlate':
        import rain_plate
        return move_service.contents(rain_plate.draw(copy.deepcopy(review.doc),lang=='en'))
    guard(op=='sectionRainSave','未知复核操作','Unknown review operation')
    parent=choose()
    if not parent:return
    report={}
    def save(folder):
        def unchanged():
            check()
            guard(getattr(u,'weather',None)is review and review.matches(doc,u),*CHANGED)
            review.check(a)
        unchanged()
        report['count']=review.save(folder,lang=='en')
        unchanged()
    folder=move_service.new_folder(parent,'Review',save)
    app._concept_output=folder
    return dict(folder=folder.name,count=report['count'])
