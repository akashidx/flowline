"""CHM_PRE on a local 7×7 grid, labelled by the end of each 24-hour day."""
import calendar,csv,io,math,re,datetime as dt
import chm_reader as daily
import rain25

RADIUS=3

def cell_id(row,col):
    return f'CHM-{row:03d}-{col:03d}'

def identify(k):
    match=re.fullmatch(r'CHM-([0-9]{3})-([0-9]{3})',str(k))
    if match:
        y,x=map(int,match.groups())
        if 0<=y<daily.ROWS and 0<=x<daily.COLS:
            return (1805+10*y)/100,(7205+10*x)/100
    raise ValueError('无效的日雨量格点编号 / Unknown CHM_PRE cell')

def _period(month):
    if type(month) is not int or not 0<=month<=12:
        raise ValueError('请选择月份 / Choose a month')
    if not month:return daily.FIRST,daily.LAST
    m=calendar.monthrange(2025,month)[1]
    prefix=f'2025-{month:02}-'
    return prefix+'01',prefix+str(m)

def _distance(lat,lon,r):
    return daily._distance(float(lat),float(lon),r['lat'],r['lon'])

def read(k):
    loc=identify(k)
    s=daily.lookup(*loc)
    return dict(kind='chm',id=k,lat=s['lat'],lon=s['lon'],name=s['source'],elevation=None,
                data=[[label,v,None,None,'' if v is not None else 'no_data'] for label,v in zip(s['dates'],s['values'])])

def project(k,month,provenance):
    _period(month)
    if type(provenance)!=dict:raise ValueError('缺少查询点 / Query coordinates required')
    y,x=daily.index(provenance.get('lat'),provenance.get('lon'))
    lat,lon=identify(k)
    j,i=daily.index(lat,lon)
    if max(abs(j-y),abs(i-x))>RADIUS or ((j,i)!=(y,x) and provenance.get('neighbor') is not True):
        raise ValueError('请确认选择邻格，或返回查询点 / Confirm a nearby cell or return to the query cell')
    return read(k)

def view(lat,lon,k='',month=0):
    first,last=_period(month)
    window=daily.neighbors(lat,lon,first,last,radius=RADIUS)
    cells=window['rows']
    for r in cells:
        r['id']=cell_id(r['row'],r['col'])
    primary=cells[window['reference']]
    chosen=primary if not k else next((c for c in cells if c['id']==k),None)
    if not chosen:raise ValueError('格点不在当前范围 / Cell outside this neighborhood')
    shifted=chosen is not primary
    series=daily.lookup(chosen['lat'],chosen['lon'],first,last)
    assert chosen['total']==series['total']
    site=(chosen['lat'],chosen['lon']) if shifted else (lat,lon)
    pair=None
    try:
        hourly=rain25.lookup(*site)
        pair=daily.paired(series,hourly)
        pair.update(km=hourly['km'])
    except (FileNotFoundError,OSError,ValueError):
        # Optional reference can be unavailable without changing the CHM depths.
        pass
    return dict(cells=cells,ref=primary['id'],id=chosen['id'],other=shifted,series=series,
                pair=pair,km=_distance(lat,lon,chosen),bounds=[window['min_mm'],window['max_mm']],
                year=2025,month=month,radius=RADIUS,query=[float(lat),float(lon)],active_cells=daily.info()['active_cells'])

def export_csv(lat,lon,k,month):
    info=view(lat,lon,k,month)
    s=info['series'];pair=info['pair']
    f=io.StringIO(newline='');writer=csv.writer(f)
    writer.writerow('query_lon_E query_lat_N cell_id used_neighbor lon_E lat_N distance_km date_label start_inclusive end_exclusive CHM_mm status POWER_lon_E POWER_lat_N POWER_24h_mm CHM_minus_POWER_mm source authors doi license changes'.split())
    start=dt.datetime.fromisoformat(s['start'])
    for i,(day,v) in enumerate(zip(s['dates'],s['values'])):
        t=start+dt.timedelta(days=i)
        side=[None]*4
        if pair:
            r=pair['rows'][i]
            side=[*reversed(pair['cellPower']),r['power'],r['difference']]
        writer.writerow([*reversed(info['query']),info['id'],int(info['other']),s['lon'],s['lat'],round(info['km'],5),
                         day,t.isoformat(),(t+dt.timedelta(days=1)).isoformat(),v,
                         'valid' if v is not None else 'no_data',*side,s['source'],s['credits'],s['doi'],s['license'],
                         'Selected cells. POWER summed over complete 24h windows. No gap filling.'])
    return f.getvalue()

def source_status(text,series):
    """Compare the current depth sequence with the cited archive, never certify the project."""
    note=re.findall(r'(?mi)^; Source: CHM_PRE V2\.1\.1,[^\r\n]* (CHM-[0-9]{3}-[0-9]{3}) ([0-9.]+) E ([0-9.]+) N\s*$',text)
    if len(note)!=1 or not series:return None
    k,x,y=note[0]
    try:
        lat,lon=identify(k)
        if lat!=float(y) or lon!=float(x):return False
        s=daily.lookup(lat,lon,series[0][0].isoformat(),series[-1][0].isoformat())
    except (ValueError,FileNotFoundError,OSError):
        return None
    return (s['complete'] and len(series)==len(s['values']) and
            all(day.isoformat()==label and math.isclose(v,ref,abs_tol=1.e-9,rel_tol=1.e-12)
                for (day,v),label,ref in zip(series,s['dates'],s['values'])))
