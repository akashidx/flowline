"""Offline, read-only access to Flowline.CHM/1 from pack.py, 2025 only.

Coordinates are (latitude, longitude). Date arguments are inclusive labels,
each covering the 24 hours ending at 20:00 in UTC+08. The original grid
is an interpolated estimate, not a station observation or a design storm.

Hu, Jinlong; Miao, Chiyuan; Zhang, Qi (Beijing Normal University), CHM_PRE V2,
V2.1.1 (2026). https://doi.org/10.5281/zenodo.20378336, CC BY 4.0
https://creativecommons.org/licenses/by/4.0/ . Losslessly retiled, cell and
period extracted, NaN converted to null, totals calculated without infill.
"""
import calendar
from contextlib import contextmanager, closing
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import stat
import struct
import zlib

__all__=['PATH','index','lookup','info','audit','compare','neighbors','paired']
PATH=Path(__file__).resolve().with_name('chm2025.sqlite3')
# Optional release pins from pack.py's audit.json. With no DB pin, the first
# use of each file revision performs the full tile/count audit as well.
DB_SHA256='bfa1f3ec45580f0c53c3b5a1a92909e53b4ff8dbed2fe5a9581a8a12e2f734a0'
SOURCE_SHA256='0afe03071e5d7897d868780a9c8bea4b56cb9eb918e09c13d34ff2ae08803069'
DOI='https://doi.org/10.5281/zenodo.20378336'
LICENSE='https://creativecommons.org/licenses/by/4.0/'
SOURCE='CHM_PRE V2.1.1'
CREDIT='Hu, Jinlong, Miao, Chiyuan and Zhang, Qi, Beijing Normal University, 2026'
FIRST='2025-01-01'
LAST='2025-12-31'
DAY0=date(2025,1,1)
TZ=timezone(timedelta(hours=8))
ROWS,COLS,N,DAYS=360,640,8,365
CELLS=ROWS*COLS
TILES=CELLS//(N*N)
LABELS=tuple((DAY0+timedelta(days=i)).isoformat() for i in range(DAYS))
# Public byte-range spot checks from this exact NetCDF version, not data
# used to fill missing readings. Also catch axis or day transposition.
_REFERENCES=((30.25,120.25,'2025-01-31',11.25547183339538),
             (30.25,120.75,'2025-01-31',None),
             (39.95,116.45,'2025-08-27',72.3945537015424))
_FIELDS=dict(schema='Flowline.CHM/1',year=2025,days=DAYS,production=True,
             step_deg=.1,sw_center=[72.05,18.05],rows=ROWS,cols=COLS,tile=N,
             dates='UTC+08:00 20:00 previous day to 20:00 labelled day',
             kind='daily interpolated precipitation',unit='mm/day',
             license=LICENSE,doi=DOI,
             changes='Repacked into 8 by 8 grid tiles with lossless DEFLATE. No interpolation or rounding.')
_PROVENANCE=dict(source=SOURCE,version='V2.1.1',published_on='2026-05-25',credits=CREDIT,
                 doi=DOI,sourceUrl=DOI,license=LICENSE,licenseUrl=LICENSE,licenseName='CC BY 4.0',
                 unit='mm/day',units='mm',method='VOLUME',step=1440,step_deg=.1,
                 precision='original IEEE 754 binary64, no quantization',kind=_FIELDS['kind'],
                 timezone='Asia/Shanghai',utcOffset='+08:00',day_end='20:00',year=2025,
                 change='Selected grid cells and periods. NaN converted to null. No gap filling.',
                 caution=['插值格点，不能代表场地实测或小时雨型。日界为北京时间 20 时。',
                          'Interpolated grid, not a site gauge or hourly pattern. Days end at 20:00 UTC+08.'])
_BAD='逐日降水库不完整或版本不符 / Incomplete or incompatible daily precipitation database'
_CHANGED='降水库已变化，请核对原始完整版本 / The rainfall database changed. Check the original archive.'
_MISSING='缺少 2025 年 CHM_PRE 全年库 / The complete 2025 CHM_PRE archive is not installed'
_TIME='请输入 2025 年内有效的连续日期 / Use a valid inclusive 2025 date range'
_POINT='请输入有效经纬度 / Enter valid latitude and longitude'
_BOUNDS='限北纬 18° 至 54°、东经 72° 至 136°，不含北界和东界 / Grid extent is [18,54) N, [72,136) E'
_SERIES='时段、单位或降水序列无效 / Invalid accumulation periods, units or precipitation series'
_INVALID=(TypeError,KeyError,IndexError,AttributeError,ArithmeticError,struct.error,
          sqlite3.Error,zlib.error,UnicodeError,RecursionError,OSError)


def _require(ok,msg=_BAD):
    if not ok:raise ValueError(msg)


def _number(v):
    return type(v) in (float,int) and math.isfinite(v) and v>=0


def _axis(v,low,high):
    try:
        _require(type(v) in (float,int,str,Decimal) and (type(v) is not int or v.bit_length()<128),_POINT)
        text=str(v).strip()
        _require(0<len(text)<=80 and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?',text),_POINT)
        q=Decimal(text)
        _require(q.is_finite() and low<=q<high,_BOUNDS)
        with localcontext() as ctx:
            ctx.prec=96
            return int((q-low)*10),float(q)
    except (InvalidOperation,OverflowError,TypeError):
        raise ValueError(_POINT) from None


def _coordinate(lat,lon):
    y,py=_axis(lat,18,54)
    x,px=_axis(lon,72,136)
    return y,x,py,px


def index(lat,lon):
    """Zero-based (south→north row, west→east column). Exact ties go N/E."""
    return _coordinate(lat,lon)[:2]


def _dates(start,end):
    def parse(v):
        if type(v) is date:return v
        _require(type(v) is str and re.fullmatch(r'2025-[0-9]{2}-[0-9]{2}',v),_TIME)
        try:return date.fromisoformat(v)
        except ValueError:raise ValueError(_TIME) from None
    a,b=parse(start),parse(end)
    _require(a.year==b.year==2025 and a<=b,_TIME)
    return (a-DAY0).days,(b-DAY0).days+1


def _period(lo,hi):
    start=datetime.combine(DAY0+timedelta(days=lo-1),time(20),TZ)
    return dict(first=LABELS[lo],last=LABELS[hi-1],days=hi-lo,
                start=start.isoformat(),end=(start+timedelta(days=hi-lo)).isoformat())


def _revision(db):
    p=Path(PATH if db is None else db).absolute()
    _require(p.suffix.lower() in ('.db','.sqlite','.sqlite3') and not str(p).startswith(('\\\\','//')))
    try:st=p.lstat()
    except FileNotFoundError:raise FileNotFoundError(_MISSING) from None
    _require(stat.S_ISREG(st.st_mode) and not getattr(st,'st_file_attributes',0)&0x400 and
             0<st.st_size<=1024**3)
    # Immutable mode must never ignore a live transaction.
    _require(not any(Path(str(p)+s).exists() for s in ('-wal','-shm','-journal')))
    return (p,st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)


def _unique(pairs):
    d=dict(pairs)
    _require(len(d)==len(pairs))
    return d


def _hex(v):
    return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None


def _meta(cx):
    _require(set(cx.execute('SELECT type,name FROM sqlite_master'))=={('table','tiles'),('table','metadata')})
    records=cx.execute('SELECT source FROM metadata LIMIT 2').fetchall()
    _require(len(records)==1 and type(records[0][0]) is str and len(records[0][0])<32768)
    try:
        m=json.loads(records[0][0],object_pairs_hook=_unique,parse_constant=lambda s:_require(False))
    except ValueError:raise ValueError(_BAD) from None
    _require(type(m) is dict and all(type(m.get(k)) is type(v) and m[k]==v for k,v in _FIELDS.items()))
    _require(_hex(m['source_sha256']))
    pub=m['published']
    _require(pub['version']=='V2.1.1' and pub['doi']=='10.5281/zenodo.20378336'
          and pub['publication_date']=='2026-05-25' and pub['license']['id']=='cc-by-4.0'
          and pub['access_right']=='open' and pub['title'].startswith('CHM_PRE V2:')
          and [c['name']for c in pub['creators']]==['Hu, Jinlong','Miao, Chiyuan','Zhang, Qi']
          and all(c['affiliation']=='Beijing Normal University' for c in pub['creators']))
    _require(all(type(m[k]) is int and m[k]>=0 for k in ('values','missing','active_cells','complete_cells')))
    active,full=m['active_cells'],m['complete_cells']
    _require(0<active<=CELLS and 0<=full<=active and
             full*DAYS+(active-full)<=m['values']<=active*DAYS-(active-full) and
             m['values']+m['missing']==CELLS*DAYS)
    return m


@contextmanager
def _open(rev):
    try:
        with closing(sqlite3.connect(rev[0].as_uri()+'?mode=ro&immutable=1',uri=True,timeout=2)) as cx:
            cx.execute('PRAGMA query_only=ON')
            cx.execute('PRAGMA trusted_schema=OFF')
            cx.execute('PRAGMA temp_store=MEMORY')
            if hasattr(cx,'setlimit'):cx.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,256*1024)
            m=_meta(cx)
            yield cx,m
        _require(_revision(rev[0])==rev,_CHANGED)
    except _INVALID:
        raise ValueError(_BAD) from None


def _unpack(blob,days):
    _require(type(days) is int and 1<=days<=DAYS)
    size=N*N*days*8
    _require(type(blob)is bytes and 0<len(blob)<=size+512)
    try:
        dec=zlib.decompressobj()
        data=dec.decompress(blob,size+1)
        _require(len(data)==size and dec.eof and not dec.unused_data and not dec.unconsumed_tail)
        return data
    except zlib.error:raise ValueError(_BAD) from None


def _cell(block,days,slot):
    if block is None:return [None]*days
    raw=struct.unpack_from('<%dd'%days,block,slot*days*8)
    _require(all(math.isnan(v) or math.isfinite(v) and v>=0 for v in raw))
    return [None if math.isnan(v) else v for v in raw]


def _scan(cx,m):
    """Count actual valid days, including all empty cells in omitted tiles."""
    _require(cx.execute('PRAGMA integrity_check(1)').fetchall()==[('ok',)])
    days=m['days']
    _require(type(days) is int and 1<=days<=DAYS)
    cell=struct.Struct('<%dd'%days)
    by_day=[0]*days
    tiles=full=partial=count=0
    prev=-1
    for code,payload in cx.execute('SELECT tile,payload FROM tiles ORDER BY tile'):
        _require(type(code) is int and prev<code<TILES)
        prev=code
        block=_unpack(payload,days)
        before=count
        for vals in cell.iter_unpack(block):
            s=sum(vals)
            if math.isfinite(s):
                _require(min(vals)>=0)
                full+=1
                count+=days
            elif all(map(math.isnan,vals)):
                continue
            else:
                partial+=1
                seen=0
                for j,v in enumerate(vals):
                    if math.isnan(v):continue
                    _require(v>=0 and math.isfinite(v))
                    seen+=1
                    by_day[j]+=1
                _require(0<seen<days)
                count+=seen
        _require(count>before)
        tiles+=1
    by_day=[v+full for v in by_day]
    active=full+partial
    _require(count==m['values']==sum(by_day) and CELLS*days-count==m['missing'] and
             full==m['complete_cells'] and active==m['active_cells'])
    _require(min(by_day)>0,'存在全域无有效值的日期 / A date has no valid cells anywhere')
    return dict(days=days,tiles=tiles,empty_tiles=TILES-tiles,cells=CELLS,active_cells=active,
                complete_cells=full,partial_cells=partial,empty_cells=CELLS-active,
                values=count,missing=CELLS*days-count,missing_in_active=active*days-count,
                valid_by_day=by_day,all_active_complete=not partial)


def _digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()


def _spotcheck(cx):
    cache={}
    for lat,lon,label,expected in _REFERENCES:
        y,x=index(lat,lon)
        vals=_read_cell(cx,cache,y,x,DAYS)
        _require(vals[LABELS.index(label)]==expected,
                 '格点和日期与原档样本不符 / Grid or label does not match the original source sample')


def _verify(rev,db_hash,source_hash,scan):
    try:
        digest=_digest(rev[0])
        _require(not db_hash or _hex(db_hash) and db_hash==digest,_CHANGED)
        with _open(rev) as (cx,m):
            _require(not source_hash or _hex(source_hash) and source_hash==m['source_sha256'],_CHANGED)
            _spotcheck(cx)
            result=_scan(cx,m) if scan or not db_hash else {}
            return dict(result,ok=True,production=m['production'],year=2025,database_sha256=digest,
                        samples_checked=len(_REFERENCES),
                        source_sha256=m['source_sha256'],pinned=bool(db_hash),source_pinned=bool(source_hash))
    except _INVALID:raise ValueError(_BAD) from None


@lru_cache(maxsize=4)
def _checked(rev,db_hash,source_hash):
    return _verify(rev,db_hash,source_hash,False)['database_sha256']


def audit(db=PATH,*,database_sha256=None,source_sha256=None):
    """Always read all tiles, independent of the per-revision lookup cache."""
    return _verify(_revision(db),DB_SHA256 if database_sha256 is None else database_sha256,
                   SOURCE_SHA256 if source_sha256 is None else source_sha256,True)


def _source(m,dbid):
    return dict(_PROVENANCE,production=m['production'],attribution=m['published'],changes=m['changes'],
                source_sha256=m['source_sha256'],database_sha256=dbid,
                pinned=bool(DB_SHA256),source_pinned=bool(SOURCE_SHA256))


def info(db=PATH):
    """Absent archives are unavailable. A present partial or corrupt file raises."""
    base=dict(_PROVENANCE,available=False,production=False,complete=False,days=DAYS,
              rows=ROWS,cols=COLS,sw_center=list(_FIELDS['sw_center']),bounds=[72,18,136,54])
    try:rev=_revision(db)
    except FileNotFoundError:return base
    key=_checked(rev,DB_SHA256,SOURCE_SHA256)
    with _open(rev) as (_,m):
        base.update(_source(m,key))
        base.update(available=True,complete=True,cells=CELLS,active_cells=m['active_cells'],
                    complete_cells=m['complete_cells'],empty_cells=CELLS-m['active_cells'],
                    partial_cells=m['active_cells']-m['complete_cells'],values=m['values'],missing=m['missing'],
                    missing_in_active=m['active_cells']*DAYS-m['values'])
    base.update(_period(0,DAYS))
    return base


def _distance(ay,ax,by,bx):
    a,b=math.radians(ay),math.radians(by)
    h=math.sin((a-b)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(ax-bx)/2)**2
    return 12742.0176*math.asin(math.sqrt(min(1.,max(0.,h))))


def _read_cell(cx,cache,y,x,days):
    code=(y//N)*(COLS//N)+x//N
    if code not in cache:
        record=cx.execute('SELECT payload FROM tiles WHERE tile=?',(code,)).fetchone()
        cache[code]=None if record is None else _unpack(record[0],days)
    return _cell(cache[code],days,(y%N)*N+x%N)


def _summary(vals):
    missing=vals.count(None)
    valid=len(vals)-missing
    total=None if missing else math.fsum(vals)
    return dict(days=len(vals),valid=valid,missing=missing,total=total,complete=not missing)


def _months(vals,lo,hi):
    result=[]
    for i in range(1,13):
        first=(date(2025,i,1)-DAY0).days
        end=first+calendar.monthrange(2025,i)[1]
        a,b=max(first,lo),min(end,hi)
        if a<b:
            result.append(dict(_summary(vals[a:b]),month='2025-%02d'%i,first=LABELS[a],
                               last=LABELS[b-1],full_month=(a==first and b==end)))
    return result


def _point(cx,cache,p,lo,hi,details):
    y,x,py,px=p
    gy,gx=(1805+y*10)/100,(7205+x*10)/100
    allvals=_read_cell(cx,cache,y,x,DAYS)
    vals=allvals[lo:hi]
    period=_summary(vals)
    year=_summary(allvals)
    complete=period['complete']
    status=('no_data' if not year['valid'] else 'missing' if not period['valid']
            else 'complete' if complete else 'partial')
    peak=max(vals) if complete else None
    data=dict(period,row=y,col=x,lat=gy,lon=gx,km=_distance(py,px,gy,gx),
              status=status,peak=peak,peak_day=LABELS[lo+vals.index(peak)] if peak else None,
              year_total=year['total'],year_missing=year['missing'])
    if details:
        dates=list(LABELS[lo:hi])
        data.update(values=vals,dates=dates,missing_dates=[d for d,v in zip(dates,vals) if v is None],
                    annual=dict(year,year=2025),months=_months(allvals,0,DAYS),period_months=_months(allvals,lo,hi))
    return data


def lookup(lat,lon,start=FIRST,end=LAST,db=PATH):
    """A daily series plus separate full-year, full-month and selected-month totals.

    status=no_data means the entire cell is empty, missing means only the
    chosen period has no values. Null represents missing. Valid zeros are dry.
    start/end timestamps bound actual accumulations, first/last are day labels.
    """
    lo,hi=_dates(start,end)
    point=_coordinate(lat,lon)
    rev=_revision(db)
    key=_checked(rev,DB_SHA256,SOURCE_SHA256)
    with _open(rev) as (cx,m):
        result=_source(m,key)
        result.update(_period(lo,hi))
        result.update(_point(cx,{},point,lo,hi,True))
        return result


def _spatial(points,lo,hi,db,ref):
    rev=_revision(db)
    key=_checked(rev,DB_SHA256,SOURCE_SHA256)
    with _open(rev) as (cx,m):
        cache={}
        rows=[_point(cx,cache,p,lo,hi,False) for p in points]
        base=rows[ref]
        for r in rows:
            r['delta_mm']=r['total']-base['total'] if r['complete'] and base['complete'] else None
            r['distance_km']=_distance(base['lat'],base['lon'],r['lat'],r['lon'])
        totals=[r['total'] for r in rows if r['complete']]
        result=_source(m,key)
        result.update(_period(lo,hi))
        result.update(rows=rows,reference=ref,unique_cells=len({(r['row'],r['col']) for r in rows}),
                      complete_points=len(totals),incomplete_points=len(rows)-len(totals),
                      min_mm=min(totals,default=None),max_mm=max(totals,default=None))
        return result


def compare(points,start=FIRST,end=LAST,db=PATH):
    """Point-pair list in (lat,lon) order. Deltas are vs the first point only."""
    msg='请选择 1 至 81 个纬度、经度点 / Use 1 to 81 (latitude, longitude) pairs'
    _require(isinstance(points,(list,tuple)) and 1<=len(points)<=81,msg)
    _require(all(isinstance(p,(tuple,list)) and len(p)==2 for p in points),msg)
    lo,hi=_dates(start,end)
    return _spatial([_coordinate(*p)for p in points],lo,hi,db,0)


def neighbors(lat,lon,start=FIRST,end=LAST,db=PATH,radius=1):
    """North-up square, clipped at grid edges. Never substitute the reference cell."""
    _require(type(radius)is int and 1<=radius<=4,'邻域半径须为 1–4 格 / Radius must be 1 to 4 cells')
    y,x,py,px=_coordinate(lat,lon)
    lo,hi=_dates(start,end)
    points=[(j,i,py,px) for j in range(min(ROWS-1,y+radius),max(0,y-radius)-1,-1)
                        for i in range(max(0,x-radius),min(COLS-1,x+radius)+1)]
    result=_spatial(points,lo,hi,db,points.index((y,x,py,px)))
    for r in result['rows']:
        r.update(dy=r['row']-y,dx=r['col']-x)
    result.update(radius=radius,outside_grid=(2*radius+1)**2-len(points))
    return result


def paired(series,hourly):
    """CHM vs UTC+08 hourly VOLUME. Only compare fully shared 20:00–20:00 days."""
    def parse(obj,step,hour):
        start=datetime.fromisoformat(obj['start'])
        end=datetime.fromisoformat(obj['end'])
        vals=obj['values']
        _require(start.utcoffset()==end.utcoffset()==timedelta(hours=8) and
                 not (start.minute or start.second or start.microsecond) and
                 (hour is None or start.hour==hour) and obj['units']=='mm' and obj['method']=='VOLUME' and
                 obj['step']==step and isinstance(vals,list) and 1<=len(vals)<=365*1440//step and
                 all(v is None or _number(v) for v in vals) and
                 end==start+timedelta(minutes=step*len(vals)),_SERIES)
        return start,vals
    try:
        start,days=parse(series,1440,20)
        h0,hours=parse(hourly,60,None)
        offset=int((start-h0).total_seconds()/3600)
        labels=[(start.date()+timedelta(days=i+1)).isoformat() for i in range(len(days))]
        _require(labels[0]>=FIRST and labels[-1]<=LAST and series.get('dates',labels)==labels,_SERIES)
        rows=[]
        for i,(day,amount) in enumerate(zip(labels,days)):
            index=offset+i*24
            block=hours[index:index+24] if 0<=index<=len(hours)-24 else []
            other=math.fsum(block) if len(block)==24 and None not in block else None
            rows.append(dict(day=day,chm=amount,power=other,
                difference=amount-other if amount is not None and other is not None else None))
        valid=[r for r in rows if r['difference'] is not None]
        return dict(rows=rows,shared=len(valid),missing=len(rows)-len(valid),
                    sumCHM=math.fsum(r['chm'] for r in valid) if valid else None,
                    sumPower=math.fsum(r['power'] for r in valid) if valid else None,
                    cellCHM=[series['lat'],series['lon']],cellPower=[hourly['lat'],hourly['lon']])
    except _INVALID+(ValueError,):
        raise ValueError(_SERIES) from None
