"""Fixed painted boundary, different retrofit shares. Runs on portable temporary inputs only."""
import math,secrets
from plan_session import Search,guard,digest,lines,flood_ok,Cancelled
from handoff import _linked,_hash
import scenario,hydraulic_qa,storm_design,station,feedback,ps_feedback

def variant(info,pct):
    strength=pct/100
    rows=[];warn=[w for w in info['warnings'] if w['code'] not in ('capped','unchanged')]
    for r in info['rows']:
        n,b,k=r['nonlid_m2'],r['before'],r['id']
        avail=n*b/100
        request,after,removed=ps_feedback.conversion(info['assumption'],r['area_m2'],avail,r['coverage'],strength,n,b)
        if request>avail+1.e-6:
            warn.append(dict(code='capped',zh=f'{k} 已按现有非设施不透水面积封顶',
                en=f'{k} capped at existing non-LID impervious area',id=k))
        if after>=b:
            warn.append(dict(code='unchanged',zh=f'{k} 没有可减少的不透水面积或变化过小',
                en=f'{k} no convertible area or change below reporting precision',id=k))
        rows.append(dict(r,after=after,removed_m2=removed,changed=after<b,reduction_pp=b-after))
    totals=dict(info['totals'],changed=sum(r['changed']for r in rows),removed_m2=math.fsum(r['removed_m2']for r in rows))
    return dict(info,rows=rows,warnings=warn,totals=totals,strength=strength)

def current(studio,art):
    book,p,info,_=art
    guard(studio._paint_art is art and book is studio._book and
          p.is_file() and not _linked(p.lstat()) and _hash(p)==info['digest'] and
          studio._painting==(book.source,feedback.replace(book.source,info),info['digest']),
          '工程或画稿变化，请重新读入','Model or PSD changed. Reload the drawing.')

def check_pair(base,snap):
    pair=scenario.compare(base,snap)
    guard(pair['ok'] and not any(i['code'] in {'pair_version','pair_network','pair_process',
        'pair_weather','pair_outlet','rpt_rain_missing','rain_external'} for i in pair['issues'])
        and base['network']==snap['network'] and base['weather_signature']==snap['weather_signature']
        and base['curves']['rain_mm_h']==snap['curves']['rain_mm_h']
        and base['report']['rain_mm']==snap['report']['rain_mm'],
        '无法核对同雨同网','Rain or routing mismatch')

def near_limit(v):
    # Inputs can have at most three decimals. Ignore a handful of binary
    # rounding steps at an exact limit, never a display-sized tolerance.
    if v is None or not math.isfinite(v):return v
    boundary=round(v,3)
    return boundary if abs(v-boundary)<=8*math.ulp(v) else v

def summarize(base,ref,snap,head,model,info,pct):
    before,a=storm_design._summary(base),storm_design._summary(snap)
    check_pair(base,snap)
    h=head['audit']
    audit=hydraulic_qa.compare(ref['audit'],h)
    risk=not audit['ok'] or not flood_ok(ref,head)
    coarse=h['volume_only']
    # RPT gives thousandths of ha·m or acre-ft. Calculate differences and
    # their conservative lower bound in whole ticks before converting to SI.
    q=before['volume_quantum_m3']
    v0,v1=[round(row['volume_m3']/q) for row in (before,a)]
    guard(q==a['volume_quantum_m3'] and v0>0 and
          all(math.isclose(row['volume_m3'],n*q,rel_tol=1.e-12,abs_tol=1.e-9)for row,n in ((before,v0),(a,v1))),
          '报告精度不一致','Incompatible volume precision')
    change=(v0-v1)*q
    resolved=abs(v0-v1)>1
    diff=before['peak']-a['peak']
    peak=None if coarse or not before['peak'] else 100*diff/before['peak']
    low=200*(v0-v1-1)/(2*v0-1) if pct else None
    cap=[w['id']for w in info['warnings'] if w['code']=='capped']
    eligible=bool(pct and info['totals']['changed'] and not risk and (coarse or diff>=0) and change>=0
        and ((not coarse and diff>max(1.e-12,1.e-6*before['peak'])) or resolved))
    return dict(pct=pct,hash=digest(model),area=near_limit(info['totals']['removed_m2']),peak=None if coarse else a['peak'],
        at=None if coarse else a['peak_time'],drop=near_limit(peak),volume=a['volume_m3'],delta=change,low=near_limit(low),
        resolved=resolved,risk=risk,nodes=audit['worse_nodes'],flooded=len(h['nodes'])if h['routing']else None,
        eligible=eligible,cap=cap,series=[] if coarse else lines(snap,360),warnings=head['warnings'],
        balance=a['continuity_pct'],routing_balance=h['routing_pct'],
        advice=h['warnings'],unconverged=h['not_converging_pct'])

def run(session,studio,art,engine,expected):
    session.phases=None
    current(studio,art)
    book,_,info,_=art
    text=book.source
    pct=round(info['strength']*100)
    guard(0<pct<=100 and pct/100==info['strength'],'请选择整百分比','Use whole percentage points')
    queue=sorted({0,25,50,75,100,pct})
    prepared={}
    runner=Search(engine,expected,studio._wd)
    guard(studio._lock.acquire(False),'另有任务正在运行','Another task is running')
    try:
        rows=[];cache={}
        session.phase_worker=runner
        for i,p in enumerate(queue,1):
            session.status=f'{i} / {len(queue)}    ·    {p}%'
            runner.checkpoint()
            v=variant(info,p)
            model=feedback.replace(text,v)
            key=digest(model)
            if p==pct:
                guard(model==studio._painting[1] and v['rows']==info['rows'],
                      '原预览与计算值不一致','Preview does not match the calculation')
            if key not in cache:
                snap,head=runner._simulate(model)
                if not p:
                    base,ref=snap,head
                    b=storm_design._summary(base)
                    guard(b['rain_mm']>0 and b['volume_m3']>.5*b['volume_quantum_m3'],
                          '现状降雨或径流量不足以比较','Insufficient baseline rain or runoff')
                cache[key]=summarize(base,ref,snap,head,model,v,p)
            row=dict(cache[key],pct=p,cap=[w['id']for w in v['warnings']if w['code']=='capped'])
            rows.append(row)
            if p and v['totals']['changed']:prepared[p]=(v,model)
        current(studio,art)
        runner.checkpoint()
        ticket=secrets.token_hex(16)
        h=ref['audit']
        study=dict(rows=rows,initial=pct,runs=len(cache),rain=b['rain_mm'],step=b['step_s'],
            quantum=b['volume_quantum_m3'],flow=b['flow'],unit=station._UNITS[b['flow']],
            routing=h['routing'],coarse=h['volume_only'],first=b['first'],last=b['last'],
            sampled=b['n'],source=digest(text),psd=info['digest'],assumption=info['assumption'],
            engine=expected,advice=h['warnings'])
        session.phases=(ticket,art,prepared,study)
        return dict(study,ticket=ticket)
    except Cancelled:return None
    finally:
        session.phase_worker=None
        session.status=''
        studio._lock.release()

def screen(study,a):
    """Reproduce the three visible project thresholds from unrounded solver data."""
    limits=a.get('targets',{})
    guard(type(limits)is dict and not set(limits)-{'area','peak','volume'},'条件有误','Unexpected thresholds')
    area,peak,vol=[limits.get(k) for k in ('area','peak','volume')]
    for v,bound in ((area,999999999.999),(peak,100),(vol,100)):
        guard(v is None or (type(v) in (int,float)and 0<=v<=bound and v==round(v,3)),
              '请输入非负的目标，最多三位小数','Use nonnegative targets with up to three decimal places')
    guard(peak is None or not study['coarse'],'当前为总量筛查','Volume-only screening')
    targets=dict(area=area,peak=peak,volume=vol)
    def reason(r):
        if not r['pct']:return 'base'
        if r['risk']:return 'risk'
        if not r['eligible']:return 'worse' if r['delta']<0 or (r['drop']or 0)<0 else 'unresolved'
        if area is not None and r['area']>area:return 'area'
        if peak is not None and (r['drop']is None or r['drop']<peak):return 'peak'
        if vol is not None and (r['low']is None or r['low']<vol):return 'volume'
        return 'ok'
    rows=[dict(r,screen=reason(r)) for r in study['rows']]
    fits=[r for r in rows if r['screen']=='ok']
    if fits and any(v is not None for v in targets.values()):
        min(fits,key=lambda x:(x['area'],x['pct']))['screen']='least'
    return dict(study,rows=rows,targets=targets)

def selection(session,studio,art,a):
    s=session.phases
    pct=a.get('pct')
    guard(s and s[0]==a.get('ticket') and s[1] is art and type(pct)is int and pct in s[2],
          '比较已失效或该档无变化，请重新复算','Stale preview or unchanged option. Recalculate.')
    current(studio,art)
    return s[2][pct]

def choose(session,studio,art,a):
    info,model=selection(session,studio,art,a)
    choice=screen(session.phases[3],a)
    guard(any(r['pct']==a['pct']and r['screen']in ('least','ok') for r in choice['rows']),
          '该档未通过筛选，请核对条件','This share did not pass. Check thresholds.')
    book,path,_,retained=art
    session.active=session.output=session.redraw=session.phases=None
    studio._painting=(book.source,model,info['digest'])
    studio._paint_art=(book,path,info,retained)
    return info

def save(session,studio,art,a):
    from pathlib import Path
    import csv,json,tempfile
    from pair_export import cell
    info,model=selection(session,studio,art,a)
    study=screen(session.phases[3],a)
    parent=session.h.choose()
    if not parent:return None
    current(studio,art)
    guard(parent.is_dir() and not _linked(parent.lstat()),'请选择普通文件夹','Choose a local folder')
    dest=Path(tempfile.mkdtemp(prefix='Flowline_Phases_',dir=parent))
    prepared=session.phases[2]
    pct=a['pct']
    # The displayed percentages are labels. Use unrounded data and the exact models from each run.
    (dest/'Models').mkdir()
    (dest/'Selected.inp').write_bytes(model.encode('utf8'))
    keys=('pct','area','peak','at','drop','volume','delta','resolved','low','risk','nodes','flooded',
          'eligible','screen','cap','warnings','balance','routing_balance','unconverged','hash')
    titles=('treated_pct','converted_m2','saved_runoff_peak_'+study['flow'],'peak_time','peak_drop_pct',
        'rpt_runoff_m3','rpt_difference_m3','volume_resolved','volume_drop_lower_pct','routing_worse',
        'affected_nodes','flooded_nodes','passes_base_checks','screen','zones_capped','swmm_warnings','runoff_error_pct',
        'routing_error_pct','not_converging_pct','inp_sha256')
    def value(v):
        if isinstance(v,list):v=' | '.join(v)
        return cell(v) if isinstance(v,str) else v
    with (dest/'Phases.csv').open('x',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(('selected','model','routing_enabled','volume_only','cap_m2','min_peak_pct','min_volume_pct',*titles))
        for row in study['rows']:
            p=row['pct']
            path=f'Models/{p:03d}.inp'
            inp=prepared[p][1]if p in prepared else art[0].source
            guard(digest(inp)==row['hash'],'计算输入已变','Model fingerprint mismatch')
            (dest/path).write_bytes(inp.encode('utf8'))
            writer.writerow((p==pct,path,study['routing'],study['coarse'],*study['targets'].values(),
                *(None if not study['routing'] and k in ('risk','nodes','flooded','routing_balance','unconverged') else value(row[k]) for k in keys)))
    with (dest/'Areas.csv').open('x',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        keys=['id','zone_m2','lid_m2','coverage_pct','area_m2','before','after','removed_m2']
        writer.writerow(['treated_pct',*keys])
        for row in study['rows']:
            p=row['pct']
            for v in variant(info,p)['rows']:writer.writerow([p,*(value(v[k])for k in keys)])
    import phase_plate
    phase_plate.write(dest,study,info,pct,en=a.get('lang')=='en')
    current(studio,art)
    files={p.relative_to(dest).as_posix():_hash(p)for p in dest.rglob('*')if p.is_file()}
    report=dict(study,schema='Flowline.phases/1',selected=pct,files=files,
        note='Same painted boundary and model rain. Treatment share does not specify construction limits. Peaks at saved times only. RPT volume bound covers rounding only. No inference of surface water depth or cost. Screen flags do not certify design safety.')
    (dest/'Phases.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2),'utf8')
    return dict(path=str(dest),count=1+len(files))
