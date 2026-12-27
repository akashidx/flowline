"""Isolated, reproducible storm design session. No changes to an open project or to its current results."""
import copy,hashlib,json,math,os,re,secrets,subprocess,tempfile,threading,time
from pathlib import Path
from array import array
from results import Out
from projdeps import scan_dependencies
import storm_design as sd
import scenario,opt_spatial,hydraulic_qa

class Cancelled(Exception):
    pass

def guard(ok,zh,en):
    if not ok:raise ValueError(zh+' / '+en)

def digest(text):return hashlib.sha256(text.encode('utf8')).hexdigest()

def portable(inp):
    guard(isinstance(inp,str) and 0<len(inp.encode('utf8'))<=12*1024*1024 and '\0' not in inp,
          '请选择有效工程','Choose a valid project')
    guard(not scan_dependencies(inp) and not re.search(r'(?im)^\s*TEMPDIR\b',inp),
          '请先将外部雨量等数据嵌入工程并取消外部读写路径','Embed weather data and clear external file paths first')

def hydraulic(report,snap):
    # The RPT runoff volume is preferable to a truncated report-window integral.
    # Keep routing continuity separate from the runoff balance.
    routing=None
    line=re.search(r'(?ims)^\s*Flow Routing Continuity\b.{0,6000}?^\s*Continuity Error \(%\)\s*\.+\s*([+-]?[.0-9]+)',report)
    if line:routing=float(line.group(1))
    if routing is not None:
        guard(math.isfinite(routing) and abs(routing)<=5,'管网水量误差超过本次筛选阈值','Routing error exceeds the screening threshold')
    f=snap['system']['flooding']
    warnings=list(dict.fromkeys(re.findall(r'(?im)^\s*WARNING\s+(\d+)',report)))
    return dict(routing_pct=routing,sampled_flood_m3=f['volume_m3'],flood_peak=f['peak'],
                outflow_peak=snap['system']['outflow']['peak'],warnings=warnings,
                issues=[v['code'] for v in snap['issues'] if v.get('level')!='info'])

def flood_ok(a,b):
    return all(b[k]<=a[k]+max(1.e-7,abs(a[k])*1.e-6) for k in ['sampled_flood_m3','flood_peak'])

def lines(snapshot,count=420):
    n=snapshot['timing']['n']
    # Preserve extrema within each display bin. Selection always uses the full series.
    q=snapshot['curves']['runoff']
    step=max(1,math.ceil(n/(count//2)))
    keep={0,n-1}
    for a in range(0,n,step):
        cells=range(a,min(a+step,n))
        keep.update([min(cells,key=q.__getitem__),max(cells,key=q.__getitem__)])
    return [[i,q[i]] for i in sorted(keep)]

class Search:
    def __init__(self,engine,expected,workspace):
        self.engine=Path(engine).resolve(strict=True)
        self.expected=expected
        self.workspace=Path(workspace).resolve(strict=True)
        self.stop=threading.Event()
        self.lock=threading.Lock()
        self.ticket=secrets.token_hex(12)
        self.source=None
        self.proof=None
        self.catalog={}
        self.progress=dict(stage='ready',done=0,total=0)
    def checkpoint(self):
        if self.stop.is_set():raise Cancelled('已停止生成 / Search stopped')
    def cancel(self):self.stop.set()
    def _simulate(self,text,*,on_verify=None):
        self.checkpoint()
        portable(text)
        guard(hashlib.sha256(self.engine.read_bytes()).hexdigest()==self.expected,'引擎核验失败','Unexpected engine')
        with tempfile.TemporaryDirectory(dir=self.workspace,prefix='trial-') as tmp:
            path=Path(tmp)
            (path/'model.inp').write_bytes(('\r\n'.join(text.lstrip('\ufeff').splitlines())+'\r\n').encode('utf8'))
            env=dict(os.environ,TEMP=tmp,TMP=tmp,TMPDIR=tmp)
            cmd=[str(self.engine),'model.inp','model.rpt','model.out']
            with subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,
                                  cwd=path,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as child:
                start=time.monotonic()
                try:
                    while child.poll() is None:
                        self.checkpoint()
                        guard(time.monotonic()-start<150,'单方案计算超时','Trial timed out')
                        try:child.wait(timeout=.12)
                        except subprocess.TimeoutExpired:pass
                finally:
                    if child.poll() is None:child.terminate();child.wait(timeout=12)
            self.checkpoint()
            rpt=path/'model.rpt'
            guard(rpt.is_file() and rpt.stat().st_size<=64*1024**2,'请先检查单次模拟报告','Check a single run first')
            report=rpt.read_text('utf8',errors='replace')
            err=re.search(r'(?mi)^\s*ERROR\s+\d+[^\r\n]*',report)
            if err:raise ValueError(err.group().strip()[:210])
            guard(not child.returncode and (path/'model.out').is_file(),'计算失败，请单独运行此工程','Simulation failed. Check a single run.')
            result=Out(path/'model.out',encoding='utf8')
            try:
                snap=scenario.snapshot(text,result,report)
                guard(snap.get('ok'),'结果不完整，无法比较','Incomplete results')
                audit=hydraulic_qa.check(text,report,snap,allow_volume_only=True)
                if not audit['ok']:
                    msg=audit['errors'][0];guard(False,msg['zh'],msg['en'])
                if hasattr(self,'_node_index'):
                    import station
                    self._node_index[digest(text)]=station.event_peaks(audit,report)
                if on_verify is not None:on_verify(result,report,snap)
            finally:
                if hasattr(result,'close'):result.close()
            return snap,dict(hydraulic(report,snap),audit=audit)

    def run(self,text,budget,*,protected=(),caps=None,kinds=('deseal','rg'),trials=12,setback=1.,avoid=None,goal=None,sweep=None,min_piece=0):
        import lid_variant as rg
        guard(self.lock.acquire(False),'正在生成另一组候选方案','Another search is running')
        try:
            guard(self.source is None,'请新建一次搜索','Start a new search')
            self.source=text
            portable(text)
            import mixed_plan
            self.methods=options={'deseal':sd,'rg':rg,'mixed':mixed_plan}
            events=None
            if sweep is not None:
                import storm_sweep
                events=storm_sweep.prepare(text,sweep)
                self._node_index={}
            guard(isinstance(kinds,(tuple,list)) and 1<=len(kinds)<=3 and all(k in options for k in kinds)
                  and ('mixed' not in kinds or set(kinds)==set(options))
                  and len(set(kinds))==len(kinds),'请选择设计措施','Choose measures')
            guard(type(trials)is int and 1<=trials<=48,'请输入 1 至 48 个候选','Use 1 to 48 candidates per measure')
            guard(type(budget) in (int,float) and math.isfinite(budget) and budget>0,'请输入正的面积上限','Enter a positive land budget')
            guard(type(min_piece) in (int,float) and math.isfinite(min_piece) and 0<=min_piece<=budget,
                  '单块最小面积应在 0 至总上限之间','Minimum footprint must be between zero and the total limit')
            goal=goal or {}
            guard(isinstance(goal,dict) and all(k in ('peak_pct','volume_pct') and type(v) in (int,float) and 0<=v<=100
                 for k,v in goal.items()),'减幅应在 0 与 100% 之间','Use reduction targets between 0 and 100%')
            cap=sd.inspect(text,protected,caps_m2=caps)
            rings,areas,scale=opt_spatial._inp(text)
            guard(rings and sum(map(len,rings.values()))<=120000,
                  '请先导入含分区边界的场地，最多 12 万个顶点','Provide a site with catchment boundaries, up to 120,000 vertices')
            guard(type(setback) in (int,float) and math.isfinite(setback) and setback>=0,
                  '退界距离须按米填写，且不小于零','Enter a nonnegative setback in metres')
            guard(all(k in rings for k in cap['protected']),'禁改区缺少边界，请补齐后再试','Add missing protected zone boundaries first')
            self.progress=dict(stage='baseline',done=0,total=1)
            base,h0=self._simulate(text)
            volume_only=h0['audit']['volume_only']
            guard(not (events and volume_only),'多场比较需要逐日以下的降雨与足够密的报告','Multi-storm comparisons require subdaily rain and sufficiently frequent reports')
            if volume_only and goal.get('peak_pct'):
                guard(False,'当前时序分辨率不足以比较峰值。请取消削峰目标或使用更细时间步。','Peak targets require finer data. Clear the peak target or refine the time series.')
            picked=sd.select(base,[],volume_only=volume_only)
            rejected=[];skipped=[];candidates=[];seen=set()
            if picked['reason']!='no_rain':
                for kind in kinds:
                    if kind=='mixed':continue
                    try:
                        plans=options[kind].generate(text,budget,protected,baseline=None if volume_only else base,limit=trials,caps_m2=caps)
                    except ValueError as exc:
                        skipped.append(dict(kind=kind,reason=str(exc)[:260]));continue
                    for plan in plans:
                        if plan['input_sha256'] not in seen:
                            candidates.append(plan);seen.add(plan['input_sha256'])
            scored=[];details={};computed=0;seeds=[]
            curves={}
            complete=len(base['curves']['runoff'])<=110000
            def trials_in_order():
                yield from candidates
                if 'mixed' not in kinds or picked['reason']=='no_rain':return
                self.checkpoint()
                self.progress=dict(stage='combining',done=len(candidates),total=len(candidates)+trials)
                extra=[]
                try:
                    if any(v['kind']=='rg' for v in seeds) and any(v['kind']=='deseal' for v in seeds):
                        extra=mixed_plan.generate(text,budget,cap,seeds,volume_only,trials,self.checkpoint)
                    if not extra:skipped.append(dict(kind='mixed',reason=mixed_plan._NONE))
                except ValueError as exc:
                    skipped.append(dict(kind='mixed',reason=str(exc)[:260]))
                for plan in extra:
                    if plan['input_sha256'] in seen:continue
                    candidates.append(plan);seen.add(plan['input_sha256'])
                yield from (r for r in candidates if r['kind']=='mixed')
            for i,plan in enumerate(trials_in_order()):
                self.checkpoint()
                self.progress=dict(stage='placement',done=i,total=len(candidates))
                key=plan['id'];kind=plan['kind']
                stage='placement'
                try:
                    layout=opt_spatial.place(text,plan,setback_m=setback,avoid=avoid)
                    if not layout['complete']:
                        invalid=[r['id'] for r in layout['rows'] if r['status']!='placed']
                        rejected.append(dict(id=key,kind=kind,reason='no_space',zones=invalid));continue
                    guard(abs(layout['placed_m2']-plan['area_m2'])<=max(.01,1e-6*plan['area_m2']),
                          '平面图与实施面积不符','Map and implementation areas disagree')
                    if min_piece:
                        undersized=[dict(zone=z['id'],area_m2=p['area_m2']) for z in layout['rows']
                                    for p in z['parts'] if p['area_m2']+1e-6<min_piece]
                        if undersized:
                            rejected.append(dict(id=key,kind=kind,reason='small_patch',parts=undersized))
                            continue
                    stage='compute'
                    self.progress=dict(stage=stage,done=i,total=len(candidates))
                    variant=options[kind].apply(text,plan)
                    revised,h=self._simulate(variant);computed+=1
                    stage='metrics'
                    item=sd.assess(text,plan,base,revised,apply_fn=options[kind].apply,volume_only=volume_only)
                    if events:
                        details[key]=dict(score=item,layout=layout,hydraulic=h,curve=lines(revised))
                        if complete:curves[key]=array('d',revised['curves']['runoff'])
                    impact=hydraulic_qa.compare(h0['audit'],h['audit'])
                    if not flood_ok(h0,h) or not impact['ok']:
                        rejected.append(dict(id=key,kind=kind,reason='flooding',impacts=impact));continue
                    if kind!='mixed':seeds.append(item)
                    if events:
                        scored.append(item);continue
                    if ((goal.get('peak_pct') and goal['peak_pct']>(item['peak_reduction_pct'] or 0))
                            or (goal.get('volume_pct') and goal['volume_pct']>(hydraulic_qa.minimum_reduction_pct(item) or 0))
                            or (goal.get('volume_pct') and not item['volume_resolved'])):
                        rejected.append(dict(id=key,kind=kind,reason='target'));continue
                    scored.append(item)
                    if complete:curves[key]=array('d',revised['curves']['runoff'])
                    details[key]=dict(score=item,layout=layout,hydraulic=h,curve=lines(revised))
                except (ValueError,OverflowError) as exc:
                    rejected.append(dict(id=key,kind=kind,reason=stage,detail=str(exc)[:260]))
            self.checkpoint()
            choice=sd.select(base,scored,volume_only=volume_only)
            report=None
            if events and details:
                report=storm_sweep.run(self,text,events,base,h0,details,goal,len(candidates),choice)
                # Keep the complete set passing the original screen privately. A layout
                # dominated at site scale can still protect a particular inlet better.
                # Retain no full curves, reports or time series for this additional set.
                pool=[o for o in report['rows'] if o['eligible']] or report['options']
                self.focus_pool={r['id']:dict(plan=details[r['id']]['score']['plan'],
                                              layout=details[r['id']]['layout']) for r in pool}
                relevant=report['references']+[c for o in pool for c in o['cells'] if c]
                self._node_index={c['input_sha256']:self._node_index.get(c['input_sha256']) for c in relevant}
                elected=report['options'] if report['count'] else []
                reason='improved' if elected else 'sweep_unmet'
                choice.update(pareto=report['frontier'],reason=reason,retain_current=not bool(elected),
                              recommended=[o['id']for o in elected],roles=[dict(id=o['id'],role=o['role'])for o in elected],
                              peak_basis='minimum saved-peak reduction across storms',
                              volume_basis='minimum lower bound of volume reduction across storms',
                              excluded=[dict(id=r['id'],reason='dominated_or_equivalent' if r['eligible'] else 'sweep_unmet')
                                        for r in report['rows'] if r['id']not in report['frontier'] and
                                        not any(t['id']==r['id'] for t in rejected)])
                self.comparison={o['id']:details[o['id']] for o in report['options']}
            finalists=[dict(details[r['id']],role=r['role']) for r in choice['roles']]
            reason=choice['reason']
            if not finalists and reason=='no_candidates':
                causes={r['reason'] for r in rejected}
                if causes=={'target'}:reason='target_unmet'
                elif causes=={'no_space'}:reason='no_space'
                elif 'small_patch' in causes and causes<={'no_space','small_patch'}:reason='small_patch'
                elif causes=={'flooding'}:reason='flooding'
                elif len(skipped)==len(kinds):reason='unavailable'
                elif rejected:reason='screened_out'
                elif all(z['protected'] for z in cap['zones']):reason='all_protected'
                else:reason='no_eligible_area'
            result=dict(schema='Flowline.search/1',ticket=self.ticket,source_sha256=digest(text),capacity=cap,goal=goal,
                        volume_only=volume_only,budget_m2=budget,methods=list(kinds),trials_per_method=trials,setback_m=setback,outcome=reason,
                        generated=len(candidates),computed=computed,skipped=skipped,rejected=rejected,selection=choice,
                        map=dict(rings=rings,scale=scale,exclusions=avoid or [],units='m'),
                        trials=[dict(id=r['id'],kind=r['kind'],area_m2=r['area_m2'],peak=r['design']['peak'],
                                     volume_m3=r['design']['volume_m3'],eligible=r['eligible']) for r in scored],
                        timing=base['timing'],baseline_curve=lines(base),hydraulic=h0,options=finalists)
            if min_piece:result['min_piece_m2']=float(min_piece)
            if report:result['storms']=report
            if complete and not volume_only:
                result['timeseries']=dict(baseline=base['curves']['runoff'],
                    designs={k:list(curves[k]) for k in choice['recommended']})
            json.dumps(result,allow_nan=False)
            self.checkpoint()
            self.proof=copy.deepcopy(result)
            self.catalog={r['score']['id']:r for r in self.proof['options']}
            self.progress=dict(stage='complete',done=len(candidates),total=len(candidates))
            return result
        finally:self.lock.release()

    def recover(self,current,ticket,plan_id):
        import lid_variant as rg
        guard(self.progress['stage']=='complete' and current==self.source and ticket==self.ticket and plan_id in self.catalog,
              '工程或候选已更新，请重新计算','Project or selection changed. Run the search again.')
        plan=self.catalog[plan_id]['score']['plan']
        import mixed_plan
        out={'deseal':sd,'rg':rg,'mixed':mixed_plan}[plan['kind']].apply(current,plan)
        guard(digest(out)==plan['input_sha256'],'候选与结果不匹配','Candidate input changed')
        return out
