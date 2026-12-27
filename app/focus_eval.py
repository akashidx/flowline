"""Keep the enforced screening logic unchanged. Attribute every full-run and sampled change."""
from math import isfinite
import hydraulic_qa as qa
from plan_session import guard,flood_ok
from storm_sweep import _pair

def value(v):
    guard(type(v) in (int,float) and isfinite(v) and v>=0,'读数不完整','Missing or invalid value')
    return v

def causes(old,new):
    a,b=old['audit'],new['audit']
    check=qa.compare(a,b)
    guard(a.get('routing') and b.get('routing') and not any(m['code']=='audit_invalid' for m in check['errors']),
        '无法逐项比对，已停止判优','Hydraulic comparison unavailable')
    flags=[]
    def add(reason,unit,start,end,kind,node=None,tol=0):
        if start is not None:
            start=value(start)
        if end is not None:end=value(end)
        flags.append(dict(reason=reason,unit=unit,base=start,design=end,source=kind,node=node,tolerance=tol,
                          change=end-start if start is not None and end is not None else None))
    for node in sorted(check['worse_nodes']):
        z=b['nodes'][node];x=a['nodes'].get(node)
        if x is None:
            add('new',a['flow'],None,z['peak'],'RPT',node)
            continue
        for name in sorted(z):
            if value(z[name])>value(x[name]):
                add(name,dict(hours='h',peak=a['flow'],pond_depth_m='m',pond_volume_m3='m³',volume_m3='m³')[name],x[name],z[name],'RPT',node)
    if value(b['flood_loss_m3'])>value(a['flood_loss_m3']):
        add('flood_loss_m3','m³',a['flood_loss_m3'],b['flood_loss_m3'],'RPT')
    guard(bool(flags)==(not check['ok']),'报告指标未能还原','Unexplained solver report status')
    for name,unit in [('sampled_flood_m3','m³'),('flood_peak',a['flow'])]:
        x=value(old[name]);y=value(new[name])
        eps=max(1.e-7,abs(x)*1.e-6)
        if y>x+eps:add(name,unit,x,y,'OUT',tol=eps)
    guard(any(f['source']=='OUT' for f in flags)==(not flood_ok(old,new)),
        '保存结果未能还原','Unexplained sampled flood status')
    return flags

def pair(a,h,b,k,goal,token,node,ceiling=None):
    """Only call on ingested and individually verified trials. No inference for unavailable reports."""
    if ceiling is not None:value(ceiling)
    c=_pair(a,h,b,k,goal,token)
    flags=causes(h,k)
    guard(bool(flags)==(c['reason']=='flooding'),'未能匹配筛选原因','Inconsistent flood screen')
    pre=h['audit']['nodes'].get(node)
    post=k['audit']['nodes'].get(node)
    old=value(pre['peak']) if pre is not None else 0.
    new=value(post['peak']) if post is not None else 0.
    blocked=ceiling is not None and (new>ceiling or ceiling==0 and post is not None)
    gap=abs(new-old)
    return dict(cell=c,from_node=old,to_node=new,recorded=post is not None,
            difference=round(new-old,7),flags=flags,exceeds=blocked,unit=a['flow'],
            passed=bool(c['pass_goal'] and not blocked),at_resolution=0<gap<=qa.node_rate_quantum(a['flow'])+1.e-8,
            convergence=[h['audit']['not_converging_pct'],k['audit']['not_converging_pct']])

def aggregate(events,settings,eligible,rows):
    """No auto-adoption. A failed or incomplete step can only remove an option.
    Settings may include a change to the reporting interval alone: never label it solver refinement.
    """
    schedule=[(r,p,i) for r,p in settings for i in range(len(events))]
    guard(schedule and len(set(schedule))==len(schedule) and len(set(eligible))==len(eligible),
          '时段重复或缺失','Duplicate or missing event')
    grouped={code:{} for code in eligible}
    base={}
    by_route=set()
    units=set()
    for row in rows:
        key=row['route'],row['step'],row['event']
        code=row['layout']
        guard(code in grouped and key in schedule and key not in grouped[code],
            '结果重复或超出本次范围','Duplicate or unexpected result')
        item=row['result']
        ref=tuple([row['input'],item['unit'],item['from_node'],item['cell']['base_peak'],item['cell']['base_volume_m3']])
        guard(base.setdefault(key,ref)==ref and row['input']!=item['cell']['input_sha256'],
             '现状不一致或未改动','Mismatched reference or unchanged design')
        units.add(item['unit'])
        guard(len(units)==1,'流量单位发生变化','Changing flow units')
        grouped[code][key]=item
        by_route.add(key[0])
    epsilon=qa.node_rate_quantum(next(iter(units),None))+1.e-8
    limits=[]
    for code,data in grouped.items():
        missing=[key for key in schedule if key not in data]
        rejected=[key for key in schedule if key in data and not data[key]['passed']]
        flip=[];range_only=[];sampling=[]
        for i,event in enumerate(events):
            series=[item for key,item in data.items() if key[2]==i]
            ds=[x['difference'] for x in series]
            if not ds:continue
            if min(ds)<0<max(ds):flip.append(i)
            if min(ds)<0 and max(ds)>=-epsilon:range_only.append(i)
            if any(len({(x['from_node'],x['to_node']) for k,x in data.items() if k[2]==i and k[0]==route})>1 for route in by_route):sampling.append(i)
        conv=any(any(x is None or x>0 for x in r['convergence']) for r in data.values())
        peaks=[]
        for route,step in settings:
            subset=[data.get((route,step,i)) for i in range(len(events))]
            if not all(subset):continue
            peaks.append(dict(route=route,step=step,original=max(r['from_node'] for r in subset),
                              peak=max(r['to_node'] for r in subset),passed=sum(r['passed'] for r in subset)))
        code_status=('stopped' if missing and rejected else 'incomplete' if missing else 'failed' if rejected else 'unstable' if flip or sampling
                 else 'insufficient' if len(by_route)<2 else 'unresolved' if any(x['original']-x['peak']<=epsilon for x in peaks)
                 else 'review' if conv else 'consistent')
        limits.append(dict(layout=code,status=code_status,peaks=peaks,missing=missing,rejected=rejected,
                           sign_changes=flip,near_zero=range_only,report_changes=sampling,convergence_warning=conv))
    return dict(items=limits,consistent=[i['layout'] for i in limits if i['status']=='consistent'],
                reference_count=len(base),paired_count=sum(len(v) for v in grouped.values()))

def rank_changes(items,flow='LPS'):
    """Test every pair on common settings. One report quantum is unresolved.
    Opposite signs under a different report step alone warrant a separate warning.
    """
    eligible=[v for v in items if v['status'] in ('consistent','review')]
    results=[]
    epsilon=qa.node_rate_quantum(flow)+1.e-8
    for i,first in enumerate(eligible):
        for last in eligible[i+1:]:
            def table(v):
                t={(x['route'],x['step']):x for x in v['peaks']}
                guard(len(t)==len(v['peaks']) and len(t)>0,'复核组合缺失或重复','Missing or duplicate settings')
                return t
            a,b=table(first),table(last)
            guard(a.keys()==b.keys() and all(a[k]['original']==b[k]['original'] for k in a),
                '缺少统一的现状试算','Settings and references must match')
            delta=[dict(route=r,step=p,delta=round(value(a[r,p]['peak'])-value(b[r,p]['peak']),6)) for r,p in a]
            changes=[]
            for j,x in enumerate(delta):
                for y in delta[j+1:]:
                    d,e=x['delta'],y['delta']
                    if min(d,e)<-epsilon and max(d,e)>epsilon:
                        changes.append(dict(left=x,right=y,kind='report' if x['route']==y['route'] else
                                            'routing' if x['step']==y['step'] else 'both'))
            if changes:results.append(dict(a=first['layout'],b=last['layout'],reversals=changes))
    return results
