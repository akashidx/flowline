"""Turn an imported terrain and one explicitly timed storm into an independent-outlet model."""
from datetime import datetime,timedelta
from pathlib import Path
import csv,hashlib,io,math,re
import storm_events,terrain
from plan_session import guard,digest

MAX_MINUTES=72*60
SAMPLE='minute,mm\n0,0\n10,1\n20,1\n30,2\n40,3\n50,6\n60,15\n70,9\n80,6\n90,5\n100,2\n110,2\n'
def _time(txt,row):
    m=re.fullmatch(r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})[ T](\d{1,2}):(\d{2})(?::00)?',txt)
    if m and len(set(re.findall(r"[-/]",txt)))==1:
        try:
            dt=datetime(*map(int,m.groups()))
            if 1901<=dt.year<=2099:return dt
        except ValueError:pass
    raise ValueError(f'第 {row} 行日期或时刻无效，请使用 2025-07-16 09:05 格式的模型时间。 / Invalid model time on row {row}. Use YYYY-MM-DD HH:MM.')

def parse(raw):
    guard(isinstance(raw,str) and 0<len(raw)<=524288 and '\0' not in raw,
          '请提供不超过 512 KiB 的 UTF-8 降雨表。','Use a UTF-8 CSV up to 512 KiB.')
    try:
        reader=csv.reader(io.StringIO(raw.removeprefix('\ufeff'),newline=''),strict=True)
        head=[v.strip().casefold() for v in next(reader,[])]
        first={'minute':'offset','time':'clock','分钟':'offset','时间':'clock'}
        units={'mm':'mm','mm_h':'mm_h','mm/h':'mm_h','时段雨量(mm)':'mm','雨强(mm/h)':'mm_h'}
        guard(len(head)==2 and head[0] in first and head[1] in units,
            '需要两列。第一列为 minute 或 time，第二列为 mm（时段量）或 mm_h（雨强），不接收累计表。','Use minute or time, then mm for interval depth or mm_h for intensity. No cumulative readings.')
        clock=first[head[0]]=='clock'
        unit=units[head[1]]
        vals=[];at=None;step=None
        for row in reader:
            i=reader.line_num
            guard(len(row)==2 and all('\n' not in x and '\r' not in x for x in row),
                  f'第 {i} 行应有两列。请用英文逗号分隔。',f'Expected two comma-separated cells at row {i}.')
            key,value=[x.strip()for x in row]
            if clock:stamp=_time(key,i)
            else:
                guard(re.fullmatch(r'[0-9]{1,8}',key) and (vals or int(key)==0),
                      f'第 {i} 行需要从 0 开始的整数分钟。',f'Use whole-minute offsets starting at 0. Check row {i}.')
                stamp=int(key)
            if vals:
                delta=(stamp-at).total_seconds()/60 if clock else stamp-at
                if step is None:
                    guard(1<=delta<=60,'请使用 1 至 60 分钟等间隔的单场降雨。','Use one event at regular intervals of 1 to 60 minutes.')
                    step=int(delta)
                guard(delta==step,f'第 {i} 行与 {step} 分钟间隔不符。请核实重复、缺测和时序，仅在确认无雨时填 0。',
                      f'Row {i} breaks the {step}-minute interval. Check gaps, order and duplicates. Only enter zero for confirmed dry periods.')
                guard((len(vals)+1)*step<=MAX_MINUTES,'单场记录最长 72 小时，请截取一场并保留完整过程。','Select one complete event of up to 72 hours.')
            else:start=stamp
            at=stamp
            try:v=storm_events._number(value)
            except ValueError:raise ValueError(f'第 {i} 行缺测或雨量无效。请核实后补齐，不自动填零。 / Missing or invalid rainfall at row {i}. Check the source, no automatic zero fill.') from None
            guard(not(v==0 and re.search(r'[1-9]',re.split('[Ee]',value)[0])),
                  f'第 {i} 行小数精度超出范围。',f'Value underflow at row {i}.')
            vals.append(v)
    except csv.Error:raise ValueError('CSV 引号或分隔错误。 / Invalid quoting in CSV.') from None
    guard(len(vals)>=2,'至少需要两个连续时段才能确定间隔。','Supply at least two consecutive intervals.')
    intensity=vals if unit=='mm_h' else [x*(60/step) for x in vals]
    guard(max(intensity)>0,'整场无雨，请换用有降雨的记录。','No positive rainfall. Select a wet event.')
    guard(max(intensity)<=1e6,'换算后雨强异常，请核查雨量单位。','Extreme intensity. Check the rainfall units.')
    return dict(clock=clock,start=start if clock else datetime(2025,1,1),step=step,unit=unit,values=intensity,
                sha=hashlib.sha256(raw.removeprefix('\ufeff').replace('\r\n','\n').encode('utf8')).hexdigest())

def profile(record,ending=False,tail=5):
    guard(type(ending)is bool and (not ending or record['clock']),'相对分钟从第 0 分钟起算。','Offsets start at minute zero.')
    guard(type(tail)is int and 1<=tail<=48,'请设置 1 至 48 个整小时的退水时间。','Choose 1 to 48 whole hours for the dry tail.')
    v=record['values'];step=record['step']
    start=record['start']-timedelta(minutes=step if ending else 0)
    stop=start+timedelta(minutes=step*len(v))
    end=stop+timedelta(hours=tail)
    guard(1901<=start.year and end.year<=2099,'起止时刻应在 1901 至 2099 年。','The event must fit within 1901 to 2099.')
    return dict(start=start,stop=stop,end=end,ending=ending,tail=tail,minutes=len(v)*step,depth=math.fsum(v)*step/60,peak=max(v),**{k:record[k] for k in ('clock','unit','values','step','sha')})

def _verify_map(zones):
    # Use the actual model outlines, never the decimated on-screen TIN.
    from dxf_import import _triangulate,_Budget,_apart,_shared_interior,DxfError
    budget=_Budget();objects=[]
    for i,z in enumerate(zones,1):
        key='S'+str(i)
        guard(not z.get('boundary_approx'),
              f'{key} 只能显示凸包。请拆开孔洞、不相连或叠放的面后再选案。',
              f'{key} uses an approximate hull. Separate holes, disconnected pieces and stacked faces.')
        try:ring=_triangulate(None,[tuple(x[:2])for x in z['polygon']],budget)
        except DxfError as e:raise ValueError(key+' · '+str(e)) from None
        guard(math.isclose(ring.area,z['area'],abs_tol=1e-5,rel_tol=1e-5),
              f'{key} 边界与受雨面积不符。请分离孔洞、重叠或不相连的面。',
              f'{key} plan and catchment areas differ. Split holes, overlapping or disconnected surfaces.')
        objects.append((ring.box[0],key,ring))
    active=[]
    for x,key,ring in sorted(objects):
        active=[(k,r) for k,r in active if r.box[2]>x]
        for k,r in active:
            if not _apart(r.box,ring.box) and _shared_interior(r,ring,budget):
                raise ValueError(f'{k} 与 {key} 重叠，重复计算了受雨面。请只保留最上层外露面。 / {k} and {key} overlap. Keep each exposed area once.')
        active.append((key,ring))

def model(template,pr):
    """Replace the synthetic one-hour block of terrain.build_inp, never a user's open document."""
    start,end=pr['start'],pr['end']
    options={}
    for name,stamp in [('START',start),('REPORT_START',start),('END',end)]:
        options[name+'_DATE']=stamp.strftime('%m/%d/%Y')
        options[name+'_TIME']=stamp.strftime('%H:%M:%S')
    rows=template.splitlines()
    begin=rows.index('[TIMESERIES]')
    guard(begin>rows.index('[MAP]') and not any('[' in l for l in rows[begin+1:]),
          '请重新生成场地模型。','Recreate the site model.')
    step=pr['step']
    if step==1:
        # SWMM samples at report times. A first-minute pulse could otherwise have no sample.
        options.update(REPORT_STEP='00:00:15', WET_STEP='00:00:15')
    meta=dict(mode='END' if pr['ending'] else 'START' if pr['clock'] else 'OFFSET',
              unit=pr['unit'],tail=pr['tail'],sha=pr['sha'],variant=False)
    output=[]
    for line in rows[:begin+1]:
        key=line.partition(' ')[0]
        if key in options:line=key+' '+options[key]
        if line.startswith('RG1 INTENSITY '):
            line=f'RG1 INTENSITY {step//60}:{step%60:02d} 1.0 TIMESERIES Storm'
        if line.startswith('; Synthetic 1-hour'):
            line=('\n'.join((
                '; FLOWLINE SITE STORM 1 | Independent free outlets. No drainage network or surface inundation.',
                '; Check outlet levels, effective width, imperviousness, Horton parameters and rain timing.',
                '; TIME '+(meta['mode'] if pr['clock'] else 'OFFSET (2025-01-01 is a placeholder)')+
                ' | Source unit '+pr['unit']+' | Added dry tail '+str(pr['tail'])+' h',
                '; RAIN CSV SHA256 '+pr['sha'],
                storm_events.site_marker(meta,start.isoformat(),step*60,pr['values']))))
        output.append(line)
    for k,v in enumerate(pr['values']+[0]):
        dt=start+timedelta(minutes=k*step)
        output.append('Storm '+dt.strftime('%m/%d/%Y %H:%M')+' '+format(v,'.15g'))
    text='\n'.join(output)+'\n'
    check=storm_events.inspect(text)
    guard(check['start']==start.isoformat() and check['sim_end']==end.isoformat()
          and check.get('site_window')==meta and check['n']==len(pr['values']) and check['end']==pr['stop'].isoformat()
          and check['step_s']==step*60 and math.isclose(check['rain_mm'],pr['depth'],rel_tol=1e-12),
          '写入后的雨量或时标不一致，未创建项目。','The rain check failed. No model was created.')
    return text

def read_file(app):
    from handoff import _linked
    p=app._ask('csv','Rainfall')
    if p is None:return None
    p=Path(p)
    guard(p.is_file() and not _linked(p.lstat()) and p.stat().st_size<=524288,
          '请选择不超过 512 KiB 的本地 CSV。','Select a local CSV no larger than 512 KiB.')
    raw=p.read_bytes()
    for encoding in ('utf-8-sig','gb18030'):
        try:return p.name,raw.decode(encoding)
        except UnicodeDecodeError:pass
    raise ValueError('请将降雨表另存为 UTF-8。 / Save the rainfall CSV as UTF-8.')

def dispatch(app,a,engine=None,expected=None):
    import secrets
    site=app._site
    guard(site and site['zones'],'请先导入场地。','Load a site first.')
    mode=a['op']
    if mode=='template':return SAMPLE
    if mode=='init':
        params=a['params'];n=len(site['zones'])
        guard(all(len(params.get(k,[]))==n for k in ('values','widths','slopes')),
              '场地分区已改变，请重开。','The site has changed. Reopen the check.')
        import exposure
        exposure.require(site)
        _verify_map(site['zones'])
        template=app._call('buildSite',dict(params,rain=1))['text']
        import choice_link
        init=choice_link.dispatch(app,None,None,dict(op='inspect',text=template),None)
        areas=init['capacity'];rows=[]
        for i,(r,z) in enumerate(zip(areas['zones'],site['zones'])):
            guard(r['id']==z['id'],'分区顺序不一致，请重新导入。','Re-import the site. Zone order mismatch.')
            rows.append(dict(id=r['id'],name=z['name'],area=r['model_m2'],imperv=r['before'],
                             default=params['values'][i] is None,available=r['available_m2'],
                             level=params['levels'][i] if site.get('cad') else z['outlet'][2]))
        job=app._site_event=dict(token=secrets.token_hex(12),site=site,template=template)
        return dict(token=job['token'],rows=rows,area=areas['area_m2'],garden=bool(init['rg']),cad=bool(site.get('cad')))
    job=getattr(app,'_site_event',None)
    guard(job and job['token']==a.get('token') and job['site'] is site,'场地已变化，请重新核对。','Site changed. Start again.')
    if mode in ('gridList','gridBind','gridTrial'):
        import site_weather
        return site_weather.dispatch(app,a,job,engine,expected)
    if mode in ('csv','sample'):
        item=read_file(app) if mode=='csv' else ('Example.csv',SAMPLE)
        if not item:return None
        name,raw=item
        job.pop('record',None);job.pop('preview',None)
        job['record']=record=parse(raw)
        job['example']=record['sha']==parse(SAMPLE)['sha']
        return dict(name=name,clock=record['clock'],unit=record['unit'],example=job['example'])
    if mode=='preview':
        guard('record' in job,'请先选一场雨。','Select a storm first.')
        job.pop('preview',None)
        pr=profile(job['record'],a.get('ending',False),a.get('tail',5))
        text=model(job['template'],pr)
        if job['example']:
            text=text.replace('[TITLE]\n','[TITLE]\n; Synthetic teaching example, not a measured storm.\n',1)
        guard((pr['minutes']+pr['tail']*60)*len(site['zones'])*(4 if pr['step']==1 else 1)<=3000000,
              '时步与分区组合过大，请缩小场地或截取一场雨。','This run is too large. Use fewer zones or a shorter storm.')
        job['preview']=text
        out={k:(v.isoformat(' ') if isinstance(v,datetime) else v) for k,v in pr.items()}
        return dict(out,review=digest(text),input_m3=pr['depth']*site['area']/1000)
    if mode=='prepare':
        text=job.get('preview')
        guard(text and a.get('review')==digest(text),'预览已变化，请核对时刻与退水。','The preview has changed. Check times and the dry tail.')
        if 'record' not in job:
            import hour_set
            hour_set.events(text)
        import site_origin
        site_origin.register(app,text)
        return dict(text=text,name='Site-Storm.inp',path='',generated=True)
    raise ValueError('Unknown storm action')
