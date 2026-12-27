"""Lifecycle of the read-only node diagnosis. Run and export use separate private directories."""
from pathlib import Path
import csv,hashlib,json,os,secrets,shutil,subprocess,tempfile,threading,time
from plan_session import Cancelled,guard,digest,portable
import station
from pair_export import cell

def _sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def _write(p,value):
    p.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False),'utf8')

class Analysis:
    def __init__(self,api,engine,expected,source,design,identity):
        self.ticket=secrets.token_hex(16)
        self.workspace=Path(api._wd)
        self.engine,self.expected=Path(engine).resolve(strict=True),expected
        self.inputs=[source] if design is None else [source,design]
        self.identity=identity
        self.info=station.configure(source,design)
        self.stop=threading.Event()
        self.progress=dict(done=0,total=self.info['runs'],stage='ready')
        self.report=self.exported=self.folder=None
        self.files={}

    def check(self):
        if self.stop.is_set():raise Cancelled('已停止 / Stopped')

    def simulate(self,folder,model):
        portable(model);self.check()
        guard(_sha(self.engine)==self.expected,'原引擎校验失败','Unexpected engine')
        folder.mkdir()
        (folder/'model.inp').write_bytes(model.lstrip('\ufeff').encode('utf8'))
        env=dict(os.environ,TEMP=str(folder),TMP=str(folder),TMPDIR=str(folder))
        with subprocess.Popen([str(self.engine),'model.inp','model.rpt','model.out'],cwd=folder,env=env,
              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,
              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as child:
            timer=time.monotonic()
            try:
                while child.poll() is None:
                    self.check()
                    guard(time.monotonic()-timer<=150,'单次计算超过 150 秒，请截取单场降雨','Trial exceeded 150 s. Select one event')
                    try:child.wait(.12)
                    except subprocess.TimeoutExpired:pass
            finally:
                if child.poll() is None:child.terminate();child.wait(timeout=10)
        self.check()
        rpt=folder/'model.rpt'
        guard(rpt.is_file() and rpt.stat().st_size<=64*1024**2,'未能读取复算报告','No usable report')
        if child.returncode:raise ValueError(rpt.read_text('utf8',errors='replace')[-360:])
        for x in ['model.inp','model.rpt','model.out']:
            path=folder/x
            if path.is_file():self.files[folder.name+'/'+x]=_sha(path)

    def run(self,node):
        import neighbors
        a=self.info
        guard(node in a['nodes'] and self.progress['stage']=='ready','请选择已报告节点','Choose an available node')
        guard(shutil.disk_usage(self.workspace).free>a['size']*1.2+268435456,'本地空间不足，请缩短时段','Insufficient space. Shorten the event')
        self.folder=Path(tempfile.mkdtemp(prefix='station-',dir=self.workspace))
        rows=[];network={};traces={}
        count=0
        for i,(route,report) in enumerate(a['steps'],1):
            row=dict(routing=route,report=report,base=None,design=None,delta=None)
            for j,original in enumerate(self.inputs):
                tag=('base','design')[j]
                self.progress=dict(done=count,total=a['runs'],stage='running',side=tag,routing=route,report=report)
                model=original if i==1 else station.variant(original,route,report)
                folder=self.folder/f'{i:02d}-{tag.title()}'
                self.simulate(folder,model)
                item,q,out=station.summarize(folder,a,node,route,report)
                item['input_sha256']=self.files[folder.name+'/model.inp']
                row[tag]=item
                count+=1
                if i==len(a['steps']):
                    network[tag]=neighbors.local_network(model,out,node)
                    if not traces:traces=dict(start=out.meta['start'],step=report,base=q,design=None)
                    else:
                        guard(len(traces['base'])==len(q) and out.meta['start']==traces['start'],
                              '双方时标不一致','Mismatched clocks')
                        traces['design']=q
            if row['design']:
                b,d=row['base'],row['design']
                row['delta']=round(d['peak']-b['peak'],6)
                row['other_rises']=[dict(id=k,base=b['flooded'].get(k,0.),design=v)
                    for k,v in d['flooded'].items() if k!=node and v>b['flooded'].get(k,0.)]
            rows.append(row)
        self.check()
        for row in rows:
            for other in row.get('other_rises',[]):
                other['downstream']=other['id'] in network['base']['downstream']
        for tag,ns in network.items():
            for z in ns['links']:
                for k in ('negative_i','positive_i'):
                    if z.get(k) is not None:guard(0<=z[k]<len(traces[tag]),'管段时标异常','Invalid pipe clock')
        flow=a['flow']
        self.report=dict(schema='Flowline.station/1',node=node,flow=flow,unit=station._UNITS[flow],
                         length='m' if flow in ('CMS','LPS','MLD') else 'ft',status=station.verdict(rows,flow),
                         rows=rows,traces=traces,network=network,start=a['start'],seconds=a['seconds'],
                         variable=a['variable'],ponding=a['ponding'],engine=self.expected,**self.identity)
        self.progress=dict(done=count,total=count,stage='complete')
        return self.report

    def export(self,parent,lang):
        import node_plate
        from datetime import datetime,timedelta
        from handoff import _linked
        p=self.report
        guard(lang in ('zh','en') and self.progress['stage']=='complete' and p,'复算未完成','Complete the checks first')
        for name,h in self.files.items():
            f=self.folder/name
            guard(not _linked(f.lstat()) and h==_sha(f),'复算证据已改变，请重算','The evidence has changed. Rerun the check')
        guard(len(self.files)==3*self.info['runs'],'原始记录缺失','Missing raw evidence')
        # Render first. A failed renderer must not create a seemingly finished user export.
        temp=Path(tempfile.mkdtemp(prefix='sheet-',dir=self.folder))
        node_plate.write(temp,p,lang)
        import node_context
        context=node_context.write(temp,p,lang,self.inputs[0])
        _write(temp/'Station.json',p)
        with (temp/'Steps.csv').open('x',encoding='utf-8-sig',newline='')as f:
            writer=csv.writer(f)
            writer.writerow('node event choice trial routing_limit_s report_step_s arm flow_unit solver_peak saved_peak peak_elapsed_d_hm length_unit depth_max saved_depth_max routing_error_pct nonconverging_pct other_nodes_rising design_minus_base input_sha256'.split())
            for i,row in enumerate(p['rows'],1):
                for k in ['base','design']:
                    x=row[k]
                    if x:writer.writerow([cell(p['node']),cell(p['event']),cell(p['choice']),i,row['routing'],row['report'],k,
                        p['unit'],x['peak'],x['saved'],x['time'],p['length'],x['depth'],x['saved_depth'],
                        x['error'],x['nonconverging'],cell(' · '.join(z['id'] for z in row.get('other_rises',[]))) if k=='design' else '',
                        row['delta'] if k=='design' else '',x['input_sha256']])
        t=p['traces'];start=datetime.fromisoformat(t['start'])
        with (temp/'Trace.csv').open('x',encoding='utf-8-sig',newline='')as f:
            writer=csv.writer(f);writer.writerow(['model_clock','flow_unit','base','design','synchronous_design_minus_base'])
            for i,y in enumerate(t['base']):
                z=t['design'][i] if t['design'] is not None else None
                writer.writerow([(start+timedelta(seconds=i*t['step'])).isoformat(),p['unit'],y,z,z-y if z is not None else None])
        (temp/'README.txt').write_text(
            'Flowline · 节点诊断 / Node review\n'+
            ('此方案未通过全部筛查，不得作为推荐案。 / Diagnostic layout only. Not a recommendation.\n' if p['diagnostic'] else '')+
            'Steps.csv 对比逐步统计的溢流峰值，Trace.csv 逐时刻相减。两者含义不同。井内水深不代表地面积水深度。\n'
            'Steps.csv compares solver peaks. Trace.csv compares simultaneous samples. Node depth is not surface depth.\n'
            '01 是原设置。后续各组仅调整报告间隔或水力步长。请结合管底高程、非收敛比例和实测复核。\n'
            '01 uses the original settings. Subsequent trials change only timing options. Check elevations, convergence and observations.\n'
            'RPT 5.1.010 公制 Node Depth Summary 末列换算有误。记录峰值请读取 OUT 文件。\n'
            'For metric 5.1.010 use OUT instead of the last Node Depth Summary column for saved peaks.\n'
            '结果仅用于诊断。文件清单见 Manifest.json。 / Diagnostic evidence only. See Manifest.json.\n','utf-8-sig')
        required=['Station.'+s for s in ('psd','pdf','svg','png','json')]+['Steps.csv','Trace.csv','README.txt']
        if context:required.extend(context)
        if p.get('events'):
            with (temp/'StormPeaks.csv').open('x',encoding='utf-8-sig',newline='')as f:
                writer=csv.writer(f)
                writer.writerow('node choice event rain_mm flow_unit layout solver_peak elapsed_d_hm reported_volume_m3 source_sha256'.split())
                for e in p['events']:
                    for k in ('base','design'):
                        x=e[k] or {}
                        writer.writerow([cell(p['node']),cell(p['choice']),cell(e['event']),e['rain'],p['unit'],k,
                                         x.get('peak'),x.get('time'),x.get('volume_m3'),x.get('sha256')])
            required.append('StormPeaks.csv')
        guard(all((temp/name).is_file() for name in required),'诊断图导出不完整','Incomplete plate')
        dest=Path(tempfile.mkdtemp(prefix='Flowline_Station_',dir=parent))
        hashes={**{name:_sha(temp/name) for name in required},**self.files}
        for name,h in hashes.items():
            path=dest/name
            path.parent.mkdir(exist_ok=True)
            shutil.copyfile((self.folder if name in self.files else temp)/name,path)
            guard(_sha(path)==h,'存档核验失败，请重新导出','Archive verification failed. Export again')
        _write(dest/'Manifest.json',hashes)
        self.exported=dest
        return dest


def dispatch(app,engine,expected,args,choose):
    act=args['op']
    if act in ('cancel','progress'):
        job=getattr(app,'_station',None)
        if not job or job.ticket!=args.get('key'):return None
        if act=='cancel':
            job.stop.set()
            return True
        return job.progress
    guard(app._lock.acquire(False),'有其他计算正在进行','Another task is running')
    try:
        if act=='prepare':
            job=Analysis(app,engine,expected,*station.supplied(app,args))
            app._station=job
            return dict(**job.info,**job.identity,key=job.ticket)
        job=getattr(app,'_station',None)
        guard(job and job.ticket==args.get('key'),'复核已失效，请重新打开','Check expired. Reopen the node')
        if act=='events':
            work=getattr(app,'_concept',None)
            guard(work and work.ticket==args.get('ticket') and args.get('node') in job.info['nodes'] and
                  args.get('choice')==job.identity['choice'],'场次已变动，请重新选择','Reopen the storm selection')
            return station.by_event(work,job.identity['choice'],args['node'])
        if act=='run':
            a,b,identifier=station.supplied(app,args)
            guard(job.identity==identifier and job.inputs==([a,b] if b is not None else [a]),
                  '模型或事件已变动，请重新打开复核','Model or storm changed. Reopen the node')
            try:
                result=job.run(args['node'])
                context=station.by_event(getattr(app,'_concept',None),identifier['choice'],args['node'])
                if context:
                    for side in ('base','design'):
                        remembered=context[args['index']][side]
                        if remembered is not None:
                            fresh=result['rows'][0][side]
                            guard(fresh['peak']==remembered['peak'] and fresh['time']==remembered['time'],
                                  '原设置的复算与之前记录不一致，无法联用','Original and repeated peaks differ. Cannot link these records.')
                    result['events']=context
                return result
            except Cancelled:
                job.progress.update(stage='stopped')
                return dict(cancelled=True)
            except Exception:
                job.progress.update(stage='failed')
                raise
        if act=='export':
            dest=choose()
            if not dest:return None
            folder=job.export(dest,args.get('lang'))
            return dict(folder=folder.name,context=(folder/'Context.pdf').is_file())
        if act=='reveal' and job.exported:
            from handoff import _linked
            guard(job.exported.is_dir() and not _linked(job.exported.lstat()),'导出目录不可用','Folder unavailable')
            os.startfile(str(job.exported));return True
        guard(False,'操作不可用','Unavailable')
    finally:app._lock.release()
