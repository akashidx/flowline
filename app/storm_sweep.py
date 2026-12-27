"""Same-site storm pairs. Each variant inherits a previously checked footprint."""
import math,json
from plan_session import guard,digest,flood_ok,lines
import storm_design as sd
import hydraulic_qa as qa

def _entry(summary,hyd):
    audit=hyd['audit']
    return dict(peak=summary['peak'],volume_m3=summary['volume_m3'],peak_time=summary['peak_time'],
                rain_mm=summary['rain_mm'],routing_pct=hyd['routing_pct'],runoff_pct=summary['continuity_pct'],
                nc_pct=audit['not_converging_pct'],flood_m3=audit.get('flood_loss_m3'),
                warnings=[v['code'] for v in audit['warnings']])

def _pair(a,old,b,new,goal,stamp):
    guard(a['flow']==b['flow'] and a['n']==b['n'] and a['first']==b['first'] and
          a['last']==b['last'] and a['step_s']==b['step_s'] and a['rain_mm']==b['rain_mm']
          and b['saved_rain'] and not new['audit']['volume_only'],
          '两次计算的降雨或时间不一致','Rainfall or timing mismatch')
    r=_entry(b,new)
    impact=qa.compare(old['audit'],new['audit'])
    reason='ok'
    dp=a['peak']-b['peak'];dv=a['volume_m3']-b['volume_m3']
    peak=100*dp/a['peak'];volume=100*dv/a['volume_m3']
    low=qa.minimum_reduction_pct({'baseline':a,'design':b})
    if not flood_ok(old,new) or not impact['ok']:reason='flooding'
    elif dp<0 or dv<0:reason='worse'
    elif dp<=max(1e-12,1.e-6*a['peak']) and dv<=a['volume_quantum_m3']*(1+1.e-9):reason='no_gain'
    clear=reason=='ok'
    if clear and (peak<goal['peak_pct'] or (goal['volume_pct'] and
            (low is None or low<goal['volume_pct'] or dv<=a['volume_quantum_m3']*(1+1.e-9)))):reason='target'
    seen=impact.get('worse_nodes',[])
    r.update(input_sha256=stamp,base_peak=a['peak'],base_volume_m3=a['volume_m3'],peak_pct=peak,
             volume_pct=volume,lower_pct=low,pass_goal=reason=='ok',reason=reason,clear=clear,nodes=seen,
             node_values=[dict(id=k,base=old['audit']['nodes'].get(k),design=new['audit']['nodes'].get(k))for k in seen[:6]])
    return r

def _beats_volume(a,b,q):
    """Is the worst-storm reduction larger even allowing for RPT rounding?

    Within a storm both designs use the same reference volume. It cancels
    when ordering the two reductions: the displayed design totals must
    differ by more than q. Across storms references differ, so compare
    conservative reduction bounds as well. Only use complete eligible rows.
    """
    if a['worst_lower_pct']<=b['worst_lower_pct']+1.e-9:return False
    upper=min(100*(c['base_volume_m3']-c['volume_m3']+q)/(c['base_volume_m3']+.5*q)
              for c in b['cells'])
    return all(x['lower_pct']>upper+1.e-9 or y['volume_m3']-x['volume_m3']>q*(1+1.e-9)
               for x,y in zip(a['cells'],b['cells']))


def _rank(pool,details):
    """Use worst-storm performance for each criterion. Duplicate footprints add no slots."""
    def criteria(r):return (-round(r['worst_peak_pct'],4),-round(r['worst_lower_pct'],6),round(r['area_m2'],2))
    front=[]
    for r in sorted(pool,key=lambda r:(criteria(r),r['id'])):
        if not any(all(i<=j for i,j in zip(criteria(q),criteria(r)))for q in front):front.append(r)
    def score(r):return details[r['id']]['score']
    def better(a,b):return _beats_volume(a,b,score(a)['baseline']['volume_quantum_m3'])
    picked=sd._representatives(front,3,score,lambda r:r['worst_peak_pct'],
                              lambda r:r['worst_lower_pct'],better,.0001)
    choices=[dict(item,role=role) for item,role in picked]
    return choices,[v['id']for v in front]

def prepare(text,settings):
    import storm_events as rain
    if isinstance(settings,dict) and set(settings)=={'grid'}:
        import hour_set
        items=hour_set.events(text)
        guard(type(settings['grid']) is int and settings['grid']==len(items) and 2<=len(items)<=4,
              '场次信息已变动，请重新选窗','The grid window count changed. Select again.')
        return items
    guard(isinstance(settings,dict) and isinstance(settings.get('codes'),list) and
          all(isinstance(c,str)for c in settings['codes']) and
          len(settings['codes'])<=6 and set(settings)<=set(('codes','custom')),
          '请选择对照雨型','Select comparison storms')
    events=rain.build(text,settings['codes'],settings.get('custom'))
    guard(2<=len(events)<=8 and events[0]['code']=='record','至少添加一场对照降雨','Add at least one comparison storm')
    guard(len({tuple(round(x,9) for x in e['values']) for e in events})==len(events),
          '对照雨型中存在相同雨量序列。请取消重复项或调整雨强。',
          'Duplicate rainfall sequences. Deselect repeated patterns or adjust intensity.')
    guard(all(e['dry_tail_s']>0 for e in events),
          '末段降雨后没有退水时间，模拟可能截断。请延长模拟结束时间。',
          'No recession time after the last rain interval. Extend the simulation end to avoid truncation.')
    return events

def run(task,text,events,base,initial,details,goal,generated,default):
    """Retain input digests and paired results only. No OUT buffers retained across storms."""
    import storm_events as rain
    goal={k:float(goal.get(k,0)) for k in ('peak_pct','volume_pct')}
    full=(len(events)-1)*(1+len(details))
    tick=0;failures=[];references=[]
    # Keep only a small plot of each independent run, never a live OUT or an
    # entire year's data. At selection discard everything off the shortlist.
    capture=bool(events[0].get('grid'))
    plots={}
    if capture:
        plots[digest(text)]=lines(base)
        for entry in details.values():
            plots[entry['score']['input_sha256']]=entry['curve']
    rows=[]
    for key,v in details.items():
        s=v['score']
        rows.append(dict(id=key,kind=s['kind'],area_m2=s['area_m2'],cells=[]))
    def progress(i):
        task.checkpoint()
        task.progress=dict(stage='storms',event=i+1,events=len(events),done=tick,total=full)
    def calendar(i):
        clock=base['timing']
        if not events[i].get('grid'):return clock
        from datetime import datetime,timedelta
        start=events[i]['grid']
        shift=timedelta(hours=start['start']-events[0]['grid']['start'])
        t={k:(datetime.fromisoformat(v)+shift).isoformat() if k in ('first','last','sim_start','sim_end','report_start') else v
           for k,v in clock.items()}
        guard(t['sim_start']==t['report_start']==start['label']+':00' and t['sim_end']==start['end_exclusive']+':00',
              '雨量与模拟起止错位','Simulation and rainfall dates differ')
        return t
    def simulate(source,i):
        nonlocal tick
        progress(i)
        try:data,hyd=task._simulate(source)
        finally:tick+=1
        guard(data['timing']==calendar(i),'模拟时间窗发生变化','Simulation period changed')
        if capture:plots[digest(source)]=lines(data)
        return sd._summary(data),hyd
    methods=task.methods
    actual=0
    for i,e in enumerate(events):
        task.checkpoint()
        if 'grid' in e:calendar(i)
        inp=rain.apply(text,e) if i else text
        a,old=simulate(inp,i) if i else (sd._summary(base),initial)
        guard(not old['audit']['volume_only'] and a['saved_rain'] and a['peak']>0 and
              a['volume_m3']>.5*a['volume_quantum_m3'] and a['rain_mm']>0,
              f'第 {i+1} 场缺少可比较的降雨或径流','No comparable rainfall or runoff in storm '+str(i+1))
        guard(abs(a['rain_mm']-e['rain_mm'])<=max(.013 if a['flow'] in ('CFS','GPM','MGD') else .0011,.00001*a['rain_mm']),
              f'第 {i+1} 场输入雨量与模型报告不符，请检查时段或修正系数',
              'Rainfall differs from the model report for storm '+str(i+1)+'. Check timing and adjustments')
        references.append(dict(_entry(a,old),input_sha256=digest(inp)))
        for row in rows:
            task.checkpoint()
            v=details[row['id']]
            score=v['score']
            try:
                if i:
                    variant=methods[row['kind']].apply(text,score['plan'])
                    changed=rain.apply(variant,e)
                    b,new=simulate(changed,i)
                    stamp=digest(changed)
                else:
                    b,new=score['design'],v['hydraulic']
                    stamp=score['input_sha256']
                row['cells'].append(_pair(a,old,b,new,goal,stamp))
                actual+=1
            except (ValueError,OverflowError) as exc:
                if not i:raise
                failures.append(dict(id=row['id'],event=i,reason=str(exc)[:240]))
                row['cells'].append(None)
    usable=[]
    for r in rows:
        cells=r['cells']
        r['passed']=sum(1 for c in cells if c and c['pass_goal'])
        r['eligible']=r['passed']==len(events)
        if None not in cells:
            r.update(worst_peak_pct=min(q['peak_pct']for q in cells),worst_lower_pct=min(q['lower_pct']for q in cells))
        if r['eligible']:usable.append(r)
    choices,front=_rank(usable,details)
    if not choices:
        # Diagnostic cards must never be promoted to the save/adopt catalogue.
        lookup={r['id']:r for r in rows}
        choices=[dict(lookup[k['id']],role=k['role'])for k in default['roles']]
        if not choices:
            choices=[dict(r,role='alternative')for r in sorted(rows,key=lambda z:(-z['passed'],z['id']))[:3]]
    task.checkpoint()
    if capture and usable:
        ids={item['input_sha256'] for item in references}
        ids.update(cell['input_sha256']for proposal in choices for cell in proposal['cells'])
        task.folio_plots={key:plots[key]for key in ids}
    return dict(schema='Flowline.storm-sweep/1',events=events,goal=goal,generated=generated,
                count=len(usable),flow=a['flow'],report_s=a['step_s'],options=choices,
                references=references,rows=rows,failures=failures,completed=actual,
                expected=len(rows)*len(events),frontier=front)
