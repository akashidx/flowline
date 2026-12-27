"""Audit one node on a matched copy. No interpolation, no inference of surface depth."""
from datetime import datetime,timedelta
import re, math
import scenario,storm_events,hydraulic_qa as qa
from plan_session import guard,digest,portable

_UNITS=dict(CFS='ft³/s',GPM='gal/min',MGD='MGD',CMS='m³/s',LPS='L/s',MLD='MLD')
def _limits(text):
    portable(text)
    tab=scenario._sections(text)
    opts={r[0].upper():r[1] for r in tab['OPTIONS'] if len(r)>1}
    guard(opts.get('FLOW_ROUTING','').upper()=='DYNWAVE' and opts.get('IGNORE_ROUTING','NO').upper()=='NO',
          '检查井复核需要启用动态波管网演算','Enable dynamic wave routing to check a node')
    flow,start,end,report=storm_events._timeframe(tab)
    raw=opts.get('ROUTING_STEP','')
    route=storm_events._seconds(raw) if ':' in raw else float(raw or -1)
    lower=float(opts.get('MINIMUM_STEP','0.5'))
    guard(1<=route<=report and int(route)==route and math.isfinite(lower) and 0<=lower<=route,
          '请明确指定整秒的水力步长，且不超过报告间隔','Use an explicit whole-second routing step up to the reporting interval')
    route=int(route)
    minimum=max(1,math.ceil(lower))
    cfg=list(dict.fromkeys([(route,report),(route,route)]+[(s,s) for s in [max(route//2,minimum),minimum]]))
    names=[r[0] for sec in ['JUNCTIONS','STORAGE','DIVIDERS','OUTFALLS'] for r in tab[sec]]
    declared=[x.upper() for r in tab['REPORT'] if r[0].upper()=='NODES' for x in r[1:]]
    if declared and 'ALL' not in declared:
        names=[n for n in names if n.upper() in declared]
    guard(names and len(set(names))==len(names),'需在报告中保留关注节点','Include the node in the model report')
    size=sum(len(tab[k]) for k in ('JUNCTIONS','STORAGE','DIVIDERS','OUTFALLS','SUBCATCHMENTS',
                                   'CONDUITS','ORIFICES','WEIRS','PUMPS','OUTLETS'))
    rows=int((end-start).total_seconds())
    approx=(96+4*size*(8+len(tab['POLLUTANTS'])))*sum(rows//s for _,s in cfg)
    return dict(steps=cfg,nodes=names,flow=flow,seconds=rows,start=start.isoformat(),size=approx,minimum=minimum,
                variable=float(opts.get('VARIABLE_STEP','0'))>0,ponding=opts.get('ALLOW_PONDING','NO').upper()=='YES')

def variant(text,route,report):
    # Replace exactly two option values, preserving line endings, comments and other sections.
    sec=False;seen=set();out=[]
    for line in text.splitlines(True):
        stripped=line.lstrip('\ufeff \t')
        if stripped.startswith('['):sec=stripped[1:].split(']',1)[0].strip().upper()=='OPTIONS'
        match=re.match(r'(?i)^([ \t]*(ROUTING_STEP|REPORT_STEP)[ \t]+)([^;\s]+)',line) if sec else None
        if match:
            key=match[2].upper()
            guard(key not in seen,'重复的时间参数','Repeated interval')
            seen.add(key)
            x=route if key=='ROUTING_STEP' else report
            line=match[1]+f'{x//3600:02}:{x//60%60:02}:{x%60:02}'+line[match.end():]
        out.append(line)
    guard(len(seen)==2,'缺少完整的时间设置','Missing timing options')
    return ''.join(out)

def configure(base,design=None):
    info=_limits(base)
    if design is not None:
        other=_limits(design)
        guard(info==other,'两案节点或计算设置不一致','Incompatible nodes or simulation settings')
    info['runs']=len(info['steps'])*(2 if design is not None else 1)
    info['size']*=2 if design is not None else 1
    count=info['seconds']//info['minimum']
    guard(count<=200000,
        f'最细设置含 {count:,} 个报告时刻，上限为 200,000。请缩短降雨时窗并保留完整退水。若不满足条件，请用普通模拟。',
        f'The finest interval produces {count:,} records, above 200,000. Use a shorter storm window with full recession or run a regular simulation.')
    guard(info['size']<=1600*1024**2,
        '细步复算文件过大。请先截取单场降雨并保留退水时段，或减小模型范围',
        'Fine outputs too large. Use one event with its recession period or a smaller model')
    return info

def _sequence(out,node,code):
    col=[i for i,x in enumerate(out.meta['vars']['node']) if x['code']==code]
    guard(len(col)==1 and node in out.meta['ids']['node'],'此节点未输出或缺少变量','Missing node or output variable')
    data=out.series('node',node,col[0])
    guard(data and all(x is not None and math.isfinite(x) for x in data),'所选节点记录缺测','Incomplete node record')
    return data

def _report(report,flow,node):
    flag='无法从原生报告完整读取节点信息'
    q=dict(warnings=[],errors=[],ok=True,not_converging_pct=None)
    try:
        guard('Build 5.1.010' in report[:200],flag,'Unrecognized build')
        qa._hydraulics(q,report,dict(flow=flow))
        guard(q['routing'] and q['not_converging_pct'] is not None,flag,'Missing routing statistics')
        d=report.split('Node Depth Summary',1)[1].split('Node Inflow Summary',1)[0]
        match=re.search(r'(?m)^[ \t]*'+re.escape(node)+r'[ \t]+(?:JUNCTION|OUTFALL|STORAGE|DIVIDER)\s+\S+\s+(\S+)\s+\S+\s+\d+\s+\d+:\d+',d)
        guard(match,flag,'Missing depth record')
        # Use only the solver maximum; never use the defective metric final column.
        depth=qa._number(match[1])
        flooded=q['nodes'].get(node)
        peak=flooded['peak'] if flooded else 0.
        time=''
        if flooded:
            block=re.split(r'(?m)^[ \t]*\*{5,}[ \t]*$',report.split('Node Flooding Summary',1)[1],maxsplit=2)[1]
            line=re.search(r'(?m)^[ \t]*'+re.escape(node)+r'[ \t]+\S+\s+\S+\s+(\d+)\s+(\d+:\d+)',block)
            time=line[1]+' '+line[2]
        errors=re.search(r'(?im)^[ \t]*Node[ \t]+'+re.escape(node)+r'[ \t]+\(([-+\d.]+)%\)',report)
        return dict(peak=peak,time=time,depth=depth,nonconverging=q['not_converging_pct'],error=q['routing_pct'],
                    volume_m3=flooded['volume_m3'] if flooded else 0.,hours=flooded['hours'] if flooded else 0.,
                    local_error=qa._number(errors[1],signed=True) if errors else None,
                    flooded={k:v['peak'] for k,v in q['nodes'].items()},
                    errors=[m['code'] for m in q['errors']],warnings=[m['code'] for m in q['warnings']])
    except (ValueError,AttributeError,TypeError,IndexError,KeyError,OverflowError) as exc:
        raise ValueError(flag+' / Incomplete node statistics in solver report') from exc

def summarize(folder,info,node,route,report):
    from results import Out
    text=(folder/'model.rpt').read_text('utf8',errors='replace')
    err=re.search(r'(?mi)^\s*ERROR\s+\d+[^\r\n]*',text)
    if err:raise ValueError(err.group().strip()[:210])
    out=Out(folder/'model.out',encoding='utf8')
    m=out.meta
    first=datetime.fromisoformat(info['start'])+timedelta(seconds=report)
    rstep=re.search(r'(?mi)^\s*Routing Time Step\s*\.+\s*([\d.]+)\s*sec',text)
    guard(rstep and float(rstep[1])==route and m['step']==report and m['flow']==info['flow'] and
          m['start']==first.isoformat() and 0<=info['seconds']-m['n']*report<=report,
          '模型时间轴不完整或计算步长不一致','Incomplete clock or unexpected step')
    a=_report(text,m['flow'],node)
    q=_sequence(out,node,5);d=_sequence(out,node,0)
    a.update(saved=max(q),saved_depth=max(d),saved_i=q.index(max(q)) if max(q)>0 else None,
             saved_n=m['n'],start=m['start'],missed=a['peak']>0 and max(q)==0)
    return a,q,out

def verdict(rows,flow='LPS'):
    if rows[0]['design'] is None:return 'single'
    ds=[r['delta'] for r in rows]
    if min(ds)<0<max(ds):return 'flip'
    if any(x['errors'] for r in rows for x in (r['base'],r['design'])):return 'uncertain'
    if max(ds)==min(ds)==0:return 'tie'
    if 0 in ds:return 'mixed'
    if len(set(r['routing'] for r in rows))<2:return 'uncertain'
    if any(a['delta']!=b['delta'] and a['routing']==b['routing'] for a,b in zip(rows,rows[1:])):return 'uncertain'
    if min(map(abs,ds))<=qa.node_rate_quantum(flow)+1.e-8:return 'uncertain'
    return 'up' if min(ds)>0 else 'down'

def pair(search,ticket,text,choice,index):
    import storm_archive,storm_events
    guard(search and search.source==text and search.ticket==ticket and search.progress.get('stage')=='complete',
          '模型已变化，请重新生成','Model changed. Run the search again')
    study=search.proof.get('storms')
    guard(study and type(index) is int and 0<=index<len(study['events']),
          '请重新选择已计算的雨型','Select a completed storm')
    record=next((k for k in study['options'] if k['id']==choice),None)
    guard(record and record['cells'][index] and choice in search.comparison,
          '所选方案未完成这场计算','The layout has no result for this event')
    item=study['events'][index]
    a=text
    b=storm_archive._source(a,search.comparison[choice]['score']['plan'])
    if index:a,b=storm_events.apply(a,item),storm_events.apply(b,item)
    guard(digest(a)==study['references'][index]['input_sha256'] and
          digest(b)==record['cells'][index]['input_sha256'],
          '复核输入不匹配，请重新生成','Could not match both input digests')
    return a,b,dict(event=f"{index+1:02}-{item['code']}",choice=choice,
                    diagnostic=not bool(study['count']),screen=record['cells'][index]['reason'],
                    original_date=item.get('grid',{}).get('label'))

def supplied(app,args):
    if args.get('ticket'):
        return pair(getattr(app,'_concept',None),args.get('ticket'),args.get('text'),args.get('choice'),args.get('index'))
    job=args.get('job')
    from pathlib import Path
    file=app._jobs.get(job)
    guard(file and app._out and Path(app._out.path).parent==file and
          (file/'submitted.txt').read_bytes()==args['text'].encode('utf8'),
          '请先运行当前工程，外部结果和未保存的修改不能用于同源复核','Run this model first. Imported results or later edits cannot be checked.')
    return args['text'],None,dict(event='project',choice='',diagnostic=False,screen=None,original_date=None)

def event_peaks(audit,report):
    """Retain reported peaks privately for the duration of one design comparison."""
    if not audit.get('routing') or audit.get('nodes') is None:return None
    if not audit['nodes']:return {}
    if 'Node Flooding Summary' not in report:return None
    result={}
    for line in report.split('Node Flooding Summary',1)[1].splitlines():
        fields=line.strip().rsplit(None,6)
        if len(fields)!=7:continue
        key,_,rate,day,hm,*_=fields
        if key not in audit['nodes'] or not day.isdigit() or not re.fullmatch(r'\d+:\d+',hm):continue
        rec=audit['nodes'][key]
        if qa._number(rate)!=rec['peak']:return None
        result[key]=[rec['peak'],day+' '+hm,rec['volume_m3']]
        if len(result)==len(audit['nodes']):break
    return result if len(result)==len(audit['nodes']) else None

def by_event(search,choice,node):
    if not choice:return []
    study=search.proof['storms']
    catalogue=getattr(search,'_node_index',{})
    def read(entry):
        if not entry:return None
        source=entry.get('input_sha256')
        values=catalogue.get(source)
        if values is None:return None
        rate,when,volume=values.get(node,(0.,'',0.))
        return dict(peak=rate,time=when,volume_m3=volume,sha256=source)
    option=next(r for r in study['options'] if r['id']==choice)
    return [dict(event=f"{i+1:02}-{e['code']}",label=e.get('grid',{}).get('label'),rain=e['rain_mm'],
                 base=read(study['references'][i]),design=read(option['cells'][i]))
            for i,e in enumerate(study['events'])]
