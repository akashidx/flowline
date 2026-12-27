"""Choose offline hourly scenarios without touching the active engineering file."""
import secrets
import choice_link
import hour_set
import storm_design
from plan_session import Search, guard, digest, lines


def check(job,app):
    guard(job is app._site_event and job['site'] is app._site,
          '场地已改变，请重新打开。','The site changed. Start again.')


def selected(job,app,a):
    check(job,app)
    feed=job.get('feed')
    guard(feed and a.get('feed')==feed['id'],
          '地点或时段已变化，请重新查找。','Refresh the grid and windows first.')
    spec=hour_set._params(dict(feed['params'],starts=a.get('starts')),True)
    n=len(job['site']['zones'])
    guard((spec['span']+spec['tail'])*60*n<=3000000,
          '场地分区和时段组合过大，请缩短时段。','Too many zones for this duration. Shorten the window.')
    # Discard the generated template's unused 1 mm series as well as its label.
    template=job['template']
    marker='; Synthetic 1-hour storm. Verify terrain parameters, soils and routing before use.'
    block,tag,placeholder=template.partition('[TIMESERIES]\n')
    guard(template.count(marker)==1 and tag and len(placeholder.splitlines())==13 and
          all(row.startswith('Storm 01/01/2025 ') for row in placeholder.splitlines()),
          '场地模板有变化，请重建。','Site template changed. Recreate the model.')
    clean=template.replace(marker,'; Independent free outlets. No drainage network or surface inundation.\n'
                           '; Review local slopes, imperviousness, widths, Horton soils and rainfall before use.')
    text=hour_set.project(spec,clean)
    guard(text.endswith(placeholder),'请重新核查时间序列。','Recheck the time series.')
    text=text[:-len(placeholder)]
    guard(hour_set._binding(text)['grid_hash']==feed['hash'],
          '格点资料已更新，请重新选取。','Grid data changed. Repeat the selection.')
    events=hour_set.events(text)
    return spec,text,events


def dispatch(app,a,job,engine,expected):
    op=a['op']
    if op=='gridList':
        spec=hour_set._params(a)
        q,cat,h=hour_set._catalog(spec)
        check(job,app)
        job['feed']=feed=dict(id=secrets.token_hex(12),params=spec,hash=h)
        return dict(cat,feed=feed['id'],requested=spec,version=q['version'],license=q['license'])
    spec,text,events=selected(job,app,a)
    if op=='gridTrial':
        idx=a.get('index')
        guard(type(idx) is int and 0<=idx<len(events),'请重选时段。','Select the windows again.')
        guard(app._lock.acquire(False),'已有试算在运行。','Another run is active.')
        try:
            runner=Search(engine,expected,app._wd)
            snap,qa=runner._simulate(hour_set.apply(text,events[idx]))
            s=storm_design._summary(snap)
            guard(not qa['audit']['volume_only'] and s['flow']=='LPS' and s['step_s']==60,
                  '时步或流量单位异常，未显示结果。','Check report step and flow units.')
            check(job,app)
            import datetime as dt
            start=dt.datetime.fromisoformat(events[idx]['name'])
            rates=snap['curves']['runoff']
            guard(s['n']==60*(spec['span']+spec['tail']) and
                  s['first']==(start+dt.timedelta(minutes=1)).isoformat(),
                  '保存时标不符，未绘图。','Saved times do not match the chart.')
            samples=[dict(start=(start+dt.timedelta(minutes=i)).isoformat(),
                          high=max(rates[i:i+60]),end=rates[i+59]) for i in range(0,s['n'],60)]
            return dict(hours=samples,start=spec['starts'][idx],peak=s['peak'],at=s['peak_time'],volume=s['volume_m3'],
                        curve=lines(snap,560),minutes=s['n'],balance=s['continuity_pct'],last=snap['curves']['runoff'][-1],warnings=s['warnings'])
        finally:app._lock.release()
    info=choice_link.dispatch(app,engine,expected,dict(op='inspect',text=text),None)
    guard(info['grid']==events and not info['coarse'] and not info['daily'],
          '多场降雨核验失败。','Grid event verification failed.')
    event=events[0]
    grid=event['grid']
    stamp=lambda key:grid[key].replace('T',' ')+':00'
    profile=dict(start=stamp('label'),stop=stamp('wet_end_exclusive'),end=stamp('end_exclusive'),
                 values=event['values'],peak=max(event['values']),step=60,depth=event['rain_mm'],
                 input_m3=event['rain_mm']*job['site']['area']/1000,unit='mm',clock=True,
                 ending=False,tail=spec['tail'],review=digest(text),grid=grid,request=spec,
                 periods=[dict(start=r['name'],depth=r['rain_mm']) for r in events])
    check(job,app)
    job['preview']=text
    job.pop('record',None)
    return profile

def study(app,a,engine,expected,home,base):
    """An independent read-only teaching context, with no reference to the user's active site."""
    from types import SimpleNamespace
    import site_origin,terrain
    if a['op']=='init':
        p=site_origin.example(home,base,'json')
        site=terrain.read_site(p,None,1.)
        template=terrain.build_inp(site,1,60)
        job=dict(token=secrets.token_hex(12),site=site,template=template)
        app._weather_lesson=SimpleNamespace(_site=site,_site_event=job,_wd=app._wd,_lock=app._lock)
        return dict(token=job['token'],area=site['area'],zones=len(site['zones']))
    sandbox=getattr(app,'_weather_lesson',None)
    guard(sandbox and a.get('token')==sandbox._site_event['token'] and a['op'] in ('gridList','gridTrial'),
          '请重新打开雨量课堂。','Reopen the rainfall lesson.')
    return dispatch(sandbox,a,sandbox._site_event,engine,expected)
