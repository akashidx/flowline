"""Local hourly series. UTC+8. Ranking is empirical and does not imply a recurrence interval."""
import math,csv,io,re,datetime as dt
from pathlib import Path
from atlas import section_rows
import rain25
ZERO=dt.datetime(2025,1,1)
YEAR=8760
def stamp(h):return (ZERO+dt.timedelta(hours=h)).isoformat(timespec='minutes')
def get(data):
    lat,lon=float(data['lat']),float(data['lon'])
    q=rain25.lookup(lat,lon)
    q['requested_lat']=lat;q['requested_lon']=lon
    return q
def stats(q):
    vals=q['values']
    if q['hours']!=YEAR or len(vals)!=YEAR or q['step']!=60 or q['method']!='VOLUME' or q['units']!='mm':
        raise ValueError('降水时间尺度有误 / Expected 8760 one-hour totals')
    mm=[0];gaps=[0]
    for z in vals:
        if z is not None and (not math.isfinite(z) or z<0):raise ValueError('无效雨量 / Invalid precipitation')
        mm.append(mm[-1]+round(10000*(z or 0)));gaps.append(gaps[-1]+int(z is None))
    def total(i,j):return (mm[j]-mm[i])/10000 if gaps[i]==gaps[j] else None
    def top(span):
        ranked=[]
        for i in range(YEAR-span+1):
            x=total(i,i+span)
            if x is not None and x>0:ranked.append((x,i))
        selected=[]
        for x,i in sorted(ranked,key=lambda r:(-r[0],r[1])):
            if any(abs(i-k['start'])<span for k in selected):continue
            selected.append(dict(start=i,end=i+span,label=stamp(i),amount=x,length=span))
            if len(selected)>=8:break
        return selected
    obj={k:v for k,v in q.items() if k!='values'}
    obj.update(windows={str(h):top(h) for h in (1,3,6,12,24,48,72)},daily=[total(i,i+24) for i in range(0,YEAR,24)])
    return obj
def range_of(query):
    first=int(query['start']);last=int(query['end'])
    if not 0<=first<last<=YEAR:raise ValueError('请检查 2025 年内的起止时间，结束时间不计入 / Check start and exclusive end')
    return first,last
def series(q,query):
    i,j=range_of(query);v=q['values'][i:j]
    rows=[(stamp(n),z) for n,z in enumerate(v,i)]
    n=sum(z is None for z in v)
    return dict(start=i,end=j,rows=rows,missing=n,amount=None if n else round(math.fsum(v),4),peak=None if n else max(v))
def table(q,query):
    f=io.StringIO(newline='');out=csv.writer(f)
    out.writerow(['hour_start_UTC+8','hour_end_UTC+8','rain_mm','lon_E','lat_N','source','license'])
    first,last=range_of(query)
    for i in range(first,last):out.writerow([stamp(i),stamp(i+1),q['values'][i],q['lon'],q['lat'],q['source'],q['license']])
    return f.getvalue()
def _requirements(inp):
    rows=section_rows(inp)
    if not rows['SUBCATCHMENTS'] or not rows['RAINGAGES']:raise ValueError('需要已有雨量计和汇水区 / Open a rainfall model first')
    extra=[]
    for k in ('FILES','FILE','INFLOWS','DWF','RDII','HYDROGRAPHS','TEMPERATURE','GROUNDWATER','CONTROLS','SNOWPACKS','ADJUSTMENTS'):
        if rows[k]:extra.append(k)
    if any(any(s.upper()=='FILE' for s in r) for k in ['EVAPORATION','TIMESERIES'] for r in rows[k]):extra.append('FILE')
    if any(len(r)>=3 and r[2].upper() in ('TIMESERIES','TIDAL') for r in rows['OUTFALLS']):extra.append('OUTFALLS')
    if any(len(r)>=1 and r[0].upper() not in ('CONSTANT','DRY_ONLY','RECOVERY') for r in rows['EVAPORATION']):extra.append('EVAPORATION')
    if extra:raise ValueError('含外部文件或与日期关联的边界条件，请先单独导出 CSV 并手动核对时间 / Check dates of time-sensitive inputs manually: '+', '.join(extra))
    opts={r[0].upper():r[1].upper() for r in rows['OPTIONS'] if len(r)>1}
    if opts.get('IGNORE_RAINFALL')=='YES':raise ValueError('模拟已关闭降雨 / Rainfall disabled')
    if '2025 | Daily precipitation | runoff screening only' in inp:
        raise ValueError('请从完整管网原工程开始 / Use the original drainage model')
    return rows,opts
def scenario(q,query,inp):
    rows,opts=_requirements(inp)
    i,j=range_of(query)
    hours=q['values'][i:j]
    if len(hours)!=j-i or any(v is None or v<0 or not math.isfinite(v) for v in hours):
        raise ValueError('选择时间含缺测，未做补零 / Missing hourly records')
    start,end=ZERO+dt.timedelta(hours=i),ZERO+dt.timedelta(hours=j)
    oldnames={r[0].upper() for r in rows['TIMESERIES']}
    series='MERRA25'
    while series in oldnames:series+='X'
    rainunit=25.4 if opts.get('FLOW_UNITS','CFS') in ('CFS','GPM','MGD') else 1
    entries=[]
    for offset,value in enumerate([*hours,0.]):
        tm=start+dt.timedelta(hours=offset)
        entries.append(f'{series}  {tm:%m/%d/%Y %H:%M}  {value/rainunit:.12g}')
    # Keep requested WGS84 and grid centre distinct, including zero-rain windows.
    x=q.get('requested_lon',max(72.,q['lon']))
    y=q.get('requested_lat',q['lat'])
    text=['; FLOWLINE HOURLY 2025 | Rainfall scenario. Check all parameters.',
          '; '+q['source']+f" | {q['lon']} E {q['lat']} N | UTC+08 | VOLUME 1 hour",
          f"; Interval [{stamp(i)}, {stamp(j)}) | {sum(hours):.4f} mm",
          f"; Requested WGS84 lon={x!r} lat={y!r} | Grid annual {q['total']:.4f} mm" if q.get('total') is not None else f"; Requested WGS84 lon={x!r} lat={y!r} | Grid annual missing",
          '; '+q['attribution'].replace('\r',' ').replace('\n',' ')[:740],
          '; '+q['licenseUrl']+' | '+q['sourceUrl'],
          '; Gridded reanalysis, spatially uniform. Check initialization, tail and routing.',
          '; No return period or surveyed conditions implied.']
    updates={}
    for prefix,when in [('START',start),('END',end),('REPORT_START',start)]:
        updates[prefix+'_DATE']=when.strftime('%m/%d/%Y')
        updates[prefix+'_TIME']=when.strftime('%H:%M:%S')
    # Preserve original calculation steps except coarse reporting, avoiding hidden resampling.
    parts=opts.get('REPORT_STEP','').split(':')
    if not parts or len(parts)<2 or int(parts[0])>=1 or int(parts[1])>15:updates['REPORT_STEP']='00:15:00'
    def changed(line,sec):
        core,sep,comment=line.partition(';')
        ks=core.split()
        if not ks:return line
        if sec=='OPTIONS' and ks[0].upper() in updates:
            return ks[0].ljust(22)+updates[ks[0].upper()]+'  '+sep+comment
        if sec=='RAINGAGES':
            return ks[0]+'  VOLUME  1:00  1.0  TIMESERIES  '+series+'  '+sep+comment
        return line
    have=set();sec=''
    for line in inp.splitlines():
        tag=re.match(r'^\s*\[([^]]+)\]',line)
        if tag:
            sec=tag[1].strip().upper();text.append(line)
            if sec not in have:
                if sec=='OPTIONS':text.extend(k.ljust(22)+v for k,v in updates.items() if k not in opts)
                if sec=='TIMESERIES':text.extend(entries)
            have.add(sec)
        else:text.append(changed(line,sec))
    if 'OPTIONS' not in have:text.extend(['','[OPTIONS]',*(k.ljust(22)+v for k,v in updates.items())])
    if 'TIMESERIES' not in have:text.extend(['','[TIMESERIES]',*entries])
    return '\n'.join(text)+'\n'
def dispatch(m,a,studio):
    if m=='hourInfo':return rain25.info()
    q=get(a)
    if m=='hourStats':return stats(q)
    if m=='hourSeries':return series(q,a)
    if m=='hourCSV':return table(q,a)
    if m=='hourProject':
        text=scenario(q,a,a['text'])
        studio._model=None;studio._enc='utf8'
        return dict(text=text,generated=True,path='',name='Hour25-'+stamp(int(a['start']))[:10]+'.inp')
    raise ValueError('Unknown action')

