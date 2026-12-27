"""A second, read-only design pass to protect one nominated node.
The default selection remains reproducible. Checked layouts never overwrite a site.
"""
from pathlib import Path
import math,tempfile,json,shutil,os,copy
from plan_session import guard,digest,Cancelled,hydraulic,sd,scenario,portable
import station,station_run,focus_eval as ev,focus_priority as priority
import storm_archive,storm_events,hydraulic_qa as qa
from results import Out

MiB=1024**2
def baseline(app,args):
    search=getattr(app,'_concept',None)
    guard(search and search.ticket==args.get('ticket') and search.source==args.get('text')
          and search.progress.get('stage')=='complete' and digest(search.source)==search.proof['source_sha256'],
          '模型或方案已更改，请重新生成','Project or search changed. Compute the layouts again')
    guard(search.proof.get('storms') and getattr(search,'focus_pool',None) and not search.proof['volume_only'],
          '请先完成多场短历时降雨试算','First run a multi-storm search with subdaily rainfall')
    return search

def metadata(search):
    text=search.source;s=search.proof['storms']
    cfg=station.configure(text)
    sections=scenario._sections(text)
    available={z[0] for key in ('JUNCTIONS','DIVIDERS','STORAGE')for z in sections[key]}
    nodes=[n for n in cfg['nodes'] if n in available]
    guard(nodes and len(nodes)==len({n.casefold() for n in nodes}),
          '请选择能输出结果的非排口节点','Include a non-outfall node in the report')
    r,p=cfg['steps'][0];m=cfg['minimum']
    steps=list(dict.fromkeys([(r,p),(max(r//2,m),p),(m,p),(m,m)]))
    guard(s['flow']==cfg['flow'] and s['report_s']==p and 2<=len(s['events'])<=8,
          '初选场次或时间信息无效，请重新生成','Invalid storm series or interval. Run the search again')
    wet={}
    for ref in s['references']:
        table=search._node_index.get(ref['input_sha256'])
        guard(isinstance(table,dict),'缺少现状节点汇总，不能把缺失当作零','Missing baseline flood report')
        for node,(rate,_,_) in table.items():wet[node]=max(rate,wet.get(node,0.))
    nodes.sort(key=lambda n:(n not in wet,-wet.get(n,0)))
    return dict(nodes=nodes,peaks={k:wet[k] for k in nodes if k in wet},steps=steps,unit=station._UNITS[s['flow']],
                flow=s['flow'],rate_digits=qa.node_rate_digits(s['flow']),events=len(s['events']),trials=len(s['rows']),passes=s['count'],variable=cfg['variable'])

def options(search,node,ceiling=None):
    ctx=metadata(search);s=search.proof['storms']
    guard(node in ctx['nodes'],'请指定列表中的关注节点','Choose a node in this list')
    guard(ceiling is None or type(ceiling) in (float,int) and math.isfinite(ceiling) and ceiling>=0,
          '峰值上限须为非负数或留空','Use a non-negative ceiling or leave it blank')
    index=search._node_index
    test=priority.assessment(s,index,node,ctx['nodes'],ceiling)
    failures=dict(test['rejected']);ranked=[]
    for r in s['rows']:
        key=r['id']
        if key not in search.focus_pool:continue
        plan=search.focus_pool[key]['plan']
        values=[priority.get_value(index,c,node)for c in r['cells']]
        missing=not all(values)
        rate=max((c['rate']for c in values),default=0) if not missing else None
        ranked.append(dict(id=key,kind=plan['kind'],area=plan['area_m2'],eligible=r['eligible'],passed=r['passed'],
            zones=[dict(id=z['id'],area=z['area_m2'],kind=z.get('method',plan['kind'])) for z in plan['rows']],
            issue='missing' if missing else failures.get(key),peak=rate,frontier=key in test['frontier'],
            leader=key==test['preferred'],site=key in s['frontier'],site_peak=r.get('worst_peak_pct'),
            site_volume=r.get('worst_lower_pct')))
    ranked.sort(key=lambda r:(bool(r['issue']),not r['leader'],not r['site'],not r['frontier'],-r['passed'],
                         r['peak'] if r['peak'] is not None else math.inf,r['id']))
    return dict(original=test['original'],reason=test['reason'],items=ranked)

def _item(plan,layout,seed=None):
    return dict(id=plan['id'],kind=plan['kind'],area_m2=plan['area_m2'],rows=plan['rows'],layout=layout,
                seed=seed,origin='refine' if seed else 'search')

class Review(station_run.Analysis):
    def __init__(self,app,engine,expected,search,node,ceiling,ids,refine):
        proof=search.proof;src=search.source
        super().__init__(app,engine,expected,src,None,{})
        self.series=s=proof['storms']
        self.search=search
        self.node=node;self.ceiling=ceiling
        self.ctx=metadata(search);self.settings=self.ctx['steps']
        selector=options(search,node,ceiling)
        guard(isinstance(ids,list) and 1<=len(ids)<=3 and all(isinstance(k,str) and k in search.focus_pool for k in ids)
              and len(set(ids))==len(ids),'请选择一至三个不同的初选方案','Choose one to three distinct layouts')
        guard(type(refine) is bool,'请确认是否调整措施面积','Specify whether to rebalance measures')
        self.selected={r['id']:r for r in s['rows'] if r['id'] in ids}
        self.choices={k:search.focus_pool[k]for k in ids}
        self.initial=selector;self.extras=dict(skipped=[],direct=[])
        if refine:
            import focus_layout
            guard('mixed' in proof['methods'] and any(d['plan']['kind']=='mixed' for d in self.choices.values()),
                  '请选择含两种措施的组合方案','Select a mixed layout for reallocation')
            cap=proof['capacity']
            added=focus_layout.generate(src,node,[v['plan'] for v in self.choices.values()],
                     proof['budget_m2'],cap['protected'],cap['caps_m2'],proof['setback_m'],
                     proof['map']['exclusions'],proof.get('min_piece_m2',0.),4,self.check)
            self.extras={k:added[k]for k in ('skipped','direct')}
            for v in added['plans']:
                if v['plan']['id'] not in self.choices:self.choices[v['plan']['id']]=v
        self.designs={};self.cards=[]
        for code,d in self.choices.items():
            self.check()
            plan=d['plan'];layout=d['layout']
            design=storm_archive._source(src,plan)
            guard(digest(design)==plan['input_sha256'] and plan['id']==code and layout['complete'] and
                  abs(plan['area_m2']-layout['placed_m2'])<=max(.01,plan['area_m2']*1e-6) and
                  plan['area_m2']<=proof['budget_m2']+1e-7 and
                  all(p['area_m2']+1e-6>=proof.get('min_piece_m2',0.) for z in layout['rows'] for p in z['parts']),
                  '方案或地块不符合原约束','Layout differs from original constraints')
            self.designs[code]=design
            self.cards.append(_item(plan,layout,d.get('seed')))
        shape=scenario._sections(src)
        n=sum(len(shape[k])for k in ('JUNCTIONS','STORAGE','DIVIDERS','OUTFALLS','SUBCATCHMENTS',
                                    'CONDUITS','ORIFICES','WEIRS','PUMPS','OUTLETS'))
        self.total=(len(self.designs)+1)*len(s['events'])*len(self.settings)
        size=(128+4*n*(8+len(shape['POLLUTANTS'])))*sum(self.info['seconds']//p for r,p in self.settings)
        overhead=max(len(x.encode('utf8')) for x in [src,*self.designs.values()])+65536+1800*n
        self.estimate=math.ceil(1.2*size*len(s['events'])*(1+len(self.designs))+overhead*self.total)
        if self.estimate>3600*MiB:
            limit=max(0,math.floor(3600*MiB*(1+len(self.designs))/self.estimate)-1)
            tip=(f'保留现有雨场时，建议最多 {limit} 案，可先关闭重分。' if limit else
                 '一案加现状也超出预算。请减少雨场，或缩短时窗并保留完整退水。')
            hint=(f'Try up to {limit} layouts without reallocation.' if limit else
                  'Even one layout exceeds the budget. Use fewer storms or a shorter window with full recession.')
            needed=math.ceil(self.estimate/MiB)
            guard(False,f'预计 {needed:,} MiB，超过 3600 MiB。'+tip,
                        f'Estimated {needed:,} MiB exceeds 3600 MiB. '+hint)
        self.progress=dict(stage='ready',total=self.total,done=0)
        self.used=0

    def plan(self):
        return dict(key=self.ticket,total=self.total,steps=self.settings,mib=math.ceil(self.estimate/MiB),
                    layouts=[dict(id=c['id'],area=c['area_m2'],origin=c['origin'],zones=[
                       dict(id=z['id'],kind=z.get('method',c['kind']),area=z['area_m2']) for z in c['rows']])
                       for c in self.cards],**self.extras)

    def model(self,code,event,setting):
        src=self.designs[code] if code else self.search.source
        raw=storm_events.apply(src,self.series['events'][event]) if event else src
        if not code or code in self.selected:
            ref=(self.selected[code]['cells'] if code else self.series['references'])[event]
            guard(not ref or digest(raw)==ref['input_sha256'],'复算工程与初选不一致','Input does not match the initial screen')
        return (raw if not setting else station.variant(raw,*self.settings[setting])).lstrip('\ufeff')

    def trial(self,code,i,j):
        self.check()
        model=self.model(code,i,j)
        token=digest(model)
        path=self.folder/token
        route,step=self.settings[j]
        guard(not path.exists(),'试算输入重复，请重新选案','Duplicate input. Select distinct layouts or storms')
        guard(shutil.disk_usage(self.folder).free>256*MiB,'本地空间不足，请减少场次','Insufficient free space')
        self.progress=dict(stage='running',event=i+1,layout=code or '',done=self.done,total=self.total,
                           route=route,step=step,skipped=self.skipped)
        self.simulate(path,model)
        guard(self.files[token+'/model.inp']==token and token+'/model.out' in self.files,'模型或输出不完整','Incomplete model or output')
        self.used+=sum((path/f).stat().st_size for f in ['model.inp','model.rpt','model.out'])
        guard(self.used<4000*MiB,'资料超过 4000 MB，请减少方案','Output exceeded 4000 MB. Select fewer layouts')
        self.done+=1
        result=Out(path/'model.out',encoding='utf8')
        report=(path/'model.rpt').read_text('utf8')
        import re
        actual=re.search(r'(?mi)^\s*Routing Time Step\s*\.+\s*([\d.]+)\s*sec',report)
        guard(actual and float(actual[1])==route and result.meta['step']==step and self.node in result.meta['ids']['node'],
              '引擎使用的步长或节点与预期不同','Solver timing or node differs from this request')
        try:snap=scenario.snapshot(model,result,report)
        finally:
            if hasattr(result,'close'):result.close()
        guard(snap.get('ok'),'复算结果不完整','Incomplete simulation')
        audit=qa.check(model,report,snap)
        if not audit['ok']:
            err=audit['errors'][0];guard(False,err['zh'],err['en'])
        guard(audit['routing'] and not audit['volume_only'] and station.event_peaks(audit,report) is not None,
              '无法核对完整溢流记录','Full-run flood record unavailable')
        summary=sd._summary(snap)
        ref=self.series['references'][i]
        guard(summary['saved_rain'] and summary['rain_mm']==ref['rain_mm'] and
              summary['flow']==self.ctx['flow'] and summary['step_s']==step,
              '时间或降雨与初选不符','Storm or time step differs from initial screen')
        if not j and (not code or code in self.selected):
            old=self.selected[code]['cells'][i] if code else ref
            guard(not old or all(old[k]==summary[k] for k in ('peak','volume_m3','peak_time')),
                  '原设置下未能重现初选结果，请重新计算','Could not reproduce original screen. Recompute first')
        return summary,dict(hydraulic(report,snap),audit=audit),token

    def run(self):
        guard(self.progress['stage']=='ready' and self.folder is None,'本轮复核已开始','Run already started')
        guard(shutil.disk_usage(self.workspace).free>self.estimate+512*MiB,
              '复算空间不足，请缩短时段或减少方案','Insufficient space. Shorten the period or choose fewer layouts')
        self.folder=Path(tempfile.mkdtemp(dir=self.workspace,prefix='focus-'))
        events=self.series['events'];goal=self.series['goal'];node=self.node
        schedule=[(i,j) for j in range(len(self.settings)) for i in range(len(events))]
        refs={};rows=[];issues=[]
        self.done=self.skipped=0
        for i,j in schedule:
            a,h,ref=self.trial(None,i,j)
            guard(a['peak']>0 and a['volume_m3']>.5*a['volume_quantum_m3'],
                  '现状没有可比较的径流','Reference runoff cannot be compared')
            refs[i,j]=(a,h,ref)
        self.base_keys={k:v[-1]for k,v in refs.items()}
        peak_event=max(range(len(events)),key=lambda i:refs[i,0][1]['audit']['nodes'].get(node,{}).get('peak',0))
        for item in self.cards:
            code=item['id'];retry=item['origin']=='refine'
            order=list(schedule)
            if retry:
                # Revisit the finest failed setting, then the original worst reference.
                misses=[(r['event'],self.settings.index((r['route'],r['step']))) for r in rows
                         if r['layout']==item['seed'] and not r['result']['passed']]
                first=[max(misses,key=lambda z:z[1])] if misses else []
                order=list(dict.fromkeys(first+[(peak_event,0)]+schedule))
            for t,(i,j) in enumerate(order):
                a,h,ref=refs[i,j];route,step=self.settings[j]
                b,k,sha=self.trial(code,i,j)
                trial=ev.pair(a,h,b,k,goal,sha,node,self.ceiling)
                rows.append(dict(input=ref,layout=code,route=route,step=step,event=i,result=trial))
                if retry and not trial['passed']:
                    self.skipped+=len(order)-1-t
                    break
        self.check()
        summary=ev.aggregate(events,self.settings,list(self.designs),rows)
        turns=ev.rank_changes(summary['items'],self.ctx['flow'])
        full=[i for i in summary['items'] if not i['missing']]
        passed=[i for i in full if not i['rejected']]
        lead=(passed or full or summary['items'])[0]['layout']
        digest0=digest(self.search.source)
        guard(self.done+self.skipped==self.total and len(self.files)==3*self.done,
              '计算数量无法核对','Run count mismatch')
        self.report=dict(schema='Flowline.focus/1',engine=self.expected,source_sha256=digest0,node=node,
              unit=self.ctx['unit'],flow=self.ctx['flow'],ceiling=self.ceiling,settings=self.settings,
              events=copy.deepcopy(events),goal=copy.deepcopy(goal),options=self.cards,data=rows,issues=issues,summary=summary,
              reversals=turns,default=lead,performed=self.done,skipped=self.skipped,planned=self.total,
              constraints={k:copy.deepcopy(self.search.proof[k]) for k in ('budget_m2','methods','setback_m','min_piece_m2') if k in self.search.proof},
              inspect=self.extras)
        # Numeric forms from WebView2 and the API must yield identical study bindings.
        c=self.report['constraints']
        c['setback_m']=float(c['setback_m'])
        if float(c['budget_m2']).is_integer():c['budget_m2']=int(c['budget_m2'])
        if self.search.proof['map']['exclusions']:
            c['exclusion_sha256']=digest(sd._canonical(self.search.proof['map']['exclusions']))
        import focus_archive
        self.completed_digest=focus_archive.identity(self.report,self.files)
        self.progress=dict(stage='complete',done=self.done,skipped=self.skipped,total=self.total)
        return self.report

def dispatch(app,engine,expected,args,choose,home=None):
    action=args.get('op')
    task=getattr(app,'_focus_job',None)
    if action in ('progress','cancel'):
        if not task or task.ticket!=args.get('key'):return None
        if action=='progress':return task.progress
        if task.progress['stage'] in ('ready','running'):task.stop.set()
        return True
    guard(app._lock.acquire(False),'已有任务正在执行','Another task is busy')
    try:
        search=baseline(app,args)
        previous=getattr(app,'_focus_done',None)
        if previous and previous.search is not search:previous=None
        if action=='nodes':
            return dict(**metadata(search),last=previous.ticket if previous else None)
        if action=='choices':
            return options(search,args.get('node'),args.get('ceiling'))
        if action=='prepare':
            job=Review(app,engine,expected,search,args.get('node'),args.get('ceiling'),args.get('ids'),args.get('refine',False))
            app._focus_job=job
            return job.plan()
        if action=='run':
            guard(task and task.search is search and task.ticket==args.get('key') and task.progress['stage']=='ready',
                  '设置已变化，请重新选案','Selection changed. Choose the layouts again')
            try:report=task.run()
            except Cancelled:
                task.progress=dict(stage='cancelled')
                return dict(cancelled=True)
            except Exception:
                task.progress=dict(stage='failed')
                raise
            app._focus_done=task
            return report
        guard(previous and previous.ticket==args.get('key'),'无当前复核结果','No current check')
        if action=='last':return previous.report
        if action=='siteDetail':
            import choice_models
            return choice_models.read_preview(getattr(previous,'spatial_preview',None),
                (previous.ticket,args.get('id'),args.get('name')),args.get('page'))
        if action in ('siteInfo','siteSend','siteEdit','siteResume'):
            import focus_site
            return focus_site.execute(app,previous,args,choose,home)
        if action=='save':
            import focus_archive
            parent=choose()
            if not parent:return None
            folder=focus_archive.save(previous,parent,args.get('lang'),args.get('id'))
            previous.exported=folder
            return dict(name=folder.name,count=len(previous.files)//3)
        if action in ('locate','siteLocate'):
            folder=getattr(previous,'spatial',None) if action=='siteLocate' else previous.exported
            guard(folder and folder.is_dir() and not folder.is_symlink(),'请先导出','Export the evidence first')
            os.startfile(str(folder))
            return True
        guard(False,'无效操作','Unknown action')
    finally:app._lock.release()
