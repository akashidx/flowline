"""Offline 2025 daily data. No networking, geocoding service, or interpolation."""
from pathlib import Path
import calendar,datetime as dt,sqlite3,math,json,struct,zlib,csv,io,re,hashlib
from contextlib import closing
from functools import lru_cache
from atlas import section_rows
ROOT=Path(__file__).resolve().parent/'climate'
FIRST=dt.date(2025,1,1)
_station=None
def load_optional(path):
    global _station
    spec=json.loads((ROOT/'research-source.json').read_text('utf8'))
    f=Path(path)
    if f.stat().st_size!=spec['size']:raise ValueError('所选研究包与版本不符 / Wrong research bundle version')
    with f.open('rb') as fp:
        if hashlib.file_digest(fp,'sha256').hexdigest()!=spec['sha256']:
            raise ValueError('文件检查失败 / Unexpected data file')
    _station=f
    index.cache_clear()
    return index()
def connect(name):
    db=_station if name=='station' else ROOT/'grid.sqlite'
    if name not in ('grid','station') or not db or not db.is_file():raise ValueError('未找到该数据包 / Dataset unavailable')
    return sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)
@lru_cache(maxsize=1)
def index():
    obj=json.loads((ROOT/'places.json').read_text('utf8'))
    for k in ['grid','station']:
        if k=='station' and _station or k=='grid' and (ROOT/'grid.sqlite').is_file():
            with closing(connect(k)) as db:obj[k]=json.loads(db.execute('select data from info').fetchone()[0])
    return obj
def km(x,y,u,v):
    a=math.sin(math.radians((y-v)/2))**2+math.cos(math.radians(y))*math.cos(math.radians(v))*math.sin(math.radians((x-u)/2))**2
    return 12742*math.asin(math.sqrt(min(1,max(a,0))))
def nearby(lon,lat):
    x,y=float(lon),float(lat)
    if not (72<=x<137 and 3<=y<55):raise ValueError('数据范围 72°–137°E、3°–55°N / Coordinates outside regional subset')
    ret={}
    for typ in ('grid','station'):
        if typ not in index():continue
        radius=2.1 if typ=='grid' else 7
        with closing(connect(typ)) as db:rows=db.execute('select id,lon,lat,name,elevation,days from series where lon between ? and ? and lat between ? and ?', (x-radius,x+radius,y-radius,y+radius)).fetchall()
        result=[]
        for r in rows:
            k,u,v,n,h,l=r
            dist=km(x,y,u,v)
            result.append(dict(id=k,lon=u,lat=v,name=n,elevation=h,days=l,distance=round(dist,2),inside=abs(x-u)<=.25000001 and abs(y-v)<=.25000001 if typ=='grid' else False))
        ret[typ]=sorted(result,key=lambda a:(not a['inside'],a['distance'],a['id']))[:9]
    return ret
def read(typ,k):
    with closing(connect(typ)) as db:r=db.execute('select id,lon,lat,name,elevation,days,payload,flags from series where id=?',(k,)).fetchone()
    if not r:raise ValueError('无此记录 / Unknown location')
    rows=[]
    flags=json.loads(zlib.decompress(r[7])) if r[7] else {}
    for i,(pr,hi,lo) in enumerate(struct.iter_unpack('<fff',zlib.decompress(r[6]))):
        def val(v):return round(v,6) if math.isfinite(v) else None
        pr,hi,lo=map(val,(pr,hi,lo))
        if pr is not None and pr<0:raise ValueError('降水量小于零 / Negative precipitation')
        rows.append([(FIRST+dt.timedelta(days=i)).isoformat(),pr,hi,lo,flags.get(str(i),'')])
    if len(rows)!=365 or sum(a[1] is not None for a in rows)!=r[5]:raise ValueError('记录完整性异常 / Invalid series')
    return dict(id=k,kind=typ,lon=r[1],lat=r[2],name=r[3],elevation=r[4],data=rows)
def csvfile(typ,k):
    q=read(typ,k)
    f=io.StringIO(newline='');s=csv.writer(f)
    s.writerow(['source','id','longitude_E','latitude_N','date','precip_mm','tmax_C','tmin_C','flags'])
    for row in q['data']:s.writerow(['NOAA CPC / PSL' if typ=='grid' else 'NOAA GHCN-Daily',k,q['lon'],q['lat'],*row])
    return f.getvalue()
def season(q,month=0):
    month=int(month)
    if not 0<=month<=12:raise ValueError('请选择月份 / Choose a month')
    rows=[r for r in q['data'] if not month or int(r[0][5:7])==month]
    bad=[r[0] for r in rows if r[1] is None]
    if bad:raise ValueError(f'有 {len(bad)} 天缺测，未补零 / Missing dates, no zero fill: '+', '.join(bad[:5]))
    return rows
def screening(q,month,inp):
    """Build a NEW runoff-only screening INP. No routing, other weather or external file references."""
    rows=season(q,month)
    src=section_rows(inp)
    options={a[0].upper():a[1].upper() for a in src['OPTIONS'] if len(a)>1}
    unit=options.get('FLOW_UNITS','CFS');method=options.get('INFILTRATION','HORTON')
    us=unit in ('CFS','GPM','MGD')
    if not src['SUBCATCHMENTS']:raise ValueError('请先载入有汇水区的工程 / Open a catchment model first')
    if method not in ('HORTON','MODIFIED_HORTON','GREEN_AMPT','MODIFIED_GREEN_AMPT','CURVE_NUMBER'):raise ValueError('未知下渗模型 / Unknown infiltration method')
    if any(len(row)<7 for row in src['SUBCATCHMENTS']):raise ValueError('汇水区参数不足 / Incomplete catchments')
    start=dt.date.fromisoformat(rows[0][0]);end=dt.date.fromisoformat(rows[-1][0])+dt.timedelta(days=1)
    chm=q.get('kind')=='chm'
    if chm:
        start-=dt.timedelta(days=1)
        end-=dt.timedelta(days=1)
    first=start.strftime('%m/%d/%Y');last=end.strftime('%m/%d/%Y')
    hour='20:00' if chm else '00:00'
    source='CHM_PRE V2.1.1, Hu Jinlong, Miao Chiyuan and Zhang Qi (2026), https://doi.org/10.5281/zenodo.20378336, CC BY 4.0' if chm else ('NOAA CPC via PSL' if q['kind']=='grid' else 'NOAA GHCN-Daily')
    lines=['[TITLE]','2025 | Daily precipitation | runoff screening only',
            '; Source: '+source+' '+q['id']+' '+str(q['lon'])+' E '+str(q['lat'])+' N',
            '; Daily rain distributed over 24h. No hydraulic routing or snow, groundwater or pollutant processes.',
            '; Evaporation set to zero. Not suitable for design storms, peaks or compliance assessment.','',
            '[OPTIONS]','FLOW_UNITS '+unit,'INFILTRATION '+method,'FLOW_ROUTING KINWAVE',
            'IGNORE_ROUTING YES','START_DATE '+first,'START_TIME '+hour+':00','REPORT_START_DATE '+first,'REPORT_START_TIME '+hour+':00',
            'END_DATE '+last,'END_TIME '+hour+':00','REPORT_STEP 06:00:00','WET_STEP 00:15:00','DRY_STEP 01:00:00','ROUTING_STEP 00:05:00','THREADS 1',
            '','[EVAPORATION]','CONSTANT 0','','[RAINGAGES]','Daily25 VOLUME 24:00 1 TIMESERIES P2025','','[TIMESERIES]']
    for day,pr,*_ in rows:
        d=dt.date.fromisoformat(day)-dt.timedelta(days=int(chm))
        scale=17 if chm else 9
        lines.append(f'P2025 {d:%m/%d/%Y} {hour} {pr/(25.4 if us else 1):.{scale}g}')
    if chm:
        lines.insert(2,'; Precipitation interval starts at 20:00 UTC+08 on the day before the source date.')
        lines.insert(3,'; https://creativecommons.org/licenses/by/4.0/ | Converted daily depths to VOLUME. No gap filling.')
    lines.extend(['P2025 '+last+' '+hour+' 0','','[REPORT]','INPUT NO','CONTROLS NO','SUBCATCHMENTS ALL','NODES NONE','LINKS NONE'])
    subs={r[0].upper() for r in src['SUBCATCHMENTS']}
    out='FL25OUT'
    while out in subs:out+='X'
    for sec in ['SUBCATCHMENTS','SUBAREAS','INFILTRATION','LID_CONTROLS','LID_USAGE','MAP','POLYGONS']:
        if not src[sec]:continue
        lines.extend(['','['+sec+']'])
        for raw in src[sec]:
            r=raw[:]
            if sec=='SUBCATCHMENTS':
                r=r[:8];r[1]='Daily25'
                if r[2].upper() not in subs:r[2]=out
            if sec=='LID_USAGE':
                r=r[:8]
            if sec=='LID_CONTROLS' and len(r)>1 and r[1].upper() in ('REMOVALS',):continue
            if sec=='MAP' and r[0].upper() not in ('DIMENSIONS','UNITS'):continue
            if any('[' in v or ']' in v or '\n' in v for v in r):raise ValueError('非法区段 / Invalid input section')
            lines.append(' '.join(r))
    lines+=['','[OUTFALLS]',out+' 0 FREE NO','']
    return '\n'.join(lines)

