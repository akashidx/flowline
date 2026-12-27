"""Offline 2025 precipitation lookup. Python standard library only.

Bundle rain25.sqlite3 next to this module. No network, telemetry, coordinate
logging or third-party imports. Input order is latitude, longitude. Dates are
inclusive calendar dates. The returned 'end' is an exclusive timestamp.
"""
from array import array
from contextlib import closing
import datetime as dt
import json
import math
from pathlib import Path
import sqlite3
import sys
import zlib

DB=Path(__file__).resolve().with_name('rain25.sqlite3')
TZ=dt.timezone(dt.timedelta(hours=8))
DAY0=dt.date(2025,1,1)
HOURS=8760
_META=dict(year=2025,lat=[3,55],lon=[72,137],hours=HOURS,step=60,
           timezone='Asia/Shanghai',utcOffset='+08:00',
           latStep=.5,lonStep=.625,source='NASA POWER / MERRA-2 PRECTOTCORR',
           version='POWER Version 10.0.0',units='mm',quantum=.0001,
           license='CC BY 4.0',licenseUrl='https://creativecommons.org/licenses/by/4.0/',
           reference='https://power.larc.nasa.gov/docs/referencing/',
           start='2025-01-01T00:00:00+08:00',end='2026-01-01T00:00:00+08:00',
           attribution='NASA Langley Research Center, POWER Project, NASA Earth Science Division')

def _open(db):
    path=Path(db or DB).resolve()
    if not path.is_file():
        raise FileNotFoundError('缺少 2025 年降水库 / Missing 2025 precipitation database')
    cn=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=3)
    cn.execute('PRAGMA query_only=ON')
    cn.execute('PRAGMA trusted_schema=OFF')
    if cn.execute('PRAGMA user_version').fetchone()!=(1,):
        cn.close()
        raise ValueError('降水库版本不匹配 / Unexpected precipitation database version')
    return cn

def _metadata(cn):
    meta={k:json.loads(v) for k,v in cn.execute('SELECT key,value FROM archive')}
    if (meta.get('format')!='POWER-2025-v1' or meta.get('start')!=_META['start'] or
            meta.get('end')!=_META['end'] or meta.get('quantum')!=.0001 or
            meta.get('storage')!='i32le-lanes-zlib; missing=-1; scale=10000'):
        raise ValueError('降水库时间或单位异常 / Invalid precipitation metadata')
    return meta

def info(db=None):
    """Metadata remains available before a local database is mounted."""
    meta={**_META,'available':False,'cells':0,'complete':False}
    if Path(db or DB).is_file():
        with closing(_open(db)) as cn:
            meta.update(_metadata(cn))
        meta['available']=True
        meta['complete']=meta['cells']==11025 and meta.get('tiles')==484
    return meta

def _point(lat,lon):
    try:
        lat,lon=float(lat),float(lon)
    except (ValueError,TypeError,OverflowError):
        raise ValueError('经纬度无效 / Invalid coordinates') from None
    if not 3<=lat<=55 or not 72<=lon<=137:
        raise ValueError('限北纬 3–55°、东经 72–137° / Expected 3–55° N, 72–137° E')
    # Nearest centre on each coordinate axis; exact ties go north/east.
    y=math.floor((lat+90)*2+.5)
    x=math.floor((lon+180)/.625+.5)
    gy, gx=y*.5-90,x*.625-180
    p,q=math.radians(lat),math.radians(gy)
    angle=math.sin((p-q)/2)**2+math.cos(p)*math.cos(q)*math.sin(math.radians(lon-gx)/2)**2
    km=12742.0176*math.asin(math.sqrt(max(0.,min(1.,angle))))
    return y,x,gy,gx,round(km,3)

def _date(value,default):
    try:
        result=dt.date.fromisoformat(str(value or default))
        if result.year==2025:return result
    except (ValueError,TypeError):
        pass
    raise ValueError('需填写 2025 年有效日期 / Expected a valid date in 2025')

def _unpack(blob):
    codec=zlib.decompressobj()
    size=HOURS*4
    packed=codec.decompress(blob,size+1)
    if len(packed)!=size or not codec.eof or codec.unused_data or codec.unconsumed_tail:
        raise ValueError('降水序列损坏 / Damaged hourly record')
    data=bytearray(size)
    for lane in range(4):
        data[lane::4]=packed[HOURS*lane:HOURS*(lane+1)]
    raw=array('i')
    raw.frombytes(data)
    if sys.byteorder!='little':raw.byteswap()
    if len(raw)!=HOURS or min(raw)<-1 or max(raw)>120000000:
        raise ValueError('降水记录超出有效范围 / Value outside the documented range')
    return raw

def lookup(lat,lon,start='2025-01-01',end='2025-12-31',db=None):
    """Return a contiguous UTC+08 series of hourly precipitation in mm.

    The request includes all of start and end. Null hours stay null. A single
    unknown hour makes the period total and maximum unknown. With equal maxima
    the earliest interval is returned. All-zero periods have no storm time.
    """
    y,x,gy,gx,km=_point(lat,lon)
    d0=_date(start,'2025-01-01')
    d1=_date(end,'2025-12-31')
    if d1<d0:raise ValueError('结束日期早于开始日期 / Reversed date range')
    i0=(d0-DAY0).days*24
    i1=((d1-DAY0).days+1)*24
    begin=dt.datetime.combine(d0,dt.time(),TZ)
    stop=begin+dt.timedelta(hours=i1-i0)
    with closing(_open(db)) as cn:
        meta=_metadata(cn)
        row=cn.execute('SELECT payload,nmiss,total,peak FROM rain WHERE y=? AND x=?',(y,x)).fetchone()
    if not row:
        raise ValueError('离线库没有此格点 / Grid cell is not in the offline file')
    raw=_unpack(row[0])
    if raw.count(-1)!=row[1] or (not row[1] and (sum(raw)!=row[2] or max(raw)!=row[3])):
        raise ValueError('格点数据校验失败 / Inconsistent grid cell')
    hours=raw[i0:i1]
    count=hours.count(-1)
    peak=max(hours) if not count else None
    peak_time=(begin+dt.timedelta(hours=hours.index(peak))).isoformat() if peak else None
    return dict(lat=gy,lon=gx,km=km,start=begin.isoformat(),end=stop.isoformat(),
                hours=len(hours),step=60,timezone='Asia/Shanghai',utcOffset='+08:00',
                units='mm',method='VOLUME',values=[q/10000 if q!=-1 else None for q in hours],
                missing=count,total=None if count else sum(hours)/10000,
                peak=None if count else peak/10000,peakTime=peak_time,
                source=meta['source'],version=meta['version'],license=meta['license'],
                licenseUrl=meta['licenseUrl'],attribution=meta['attribution'],
                sourceUrl=meta['url'],firstAccess=meta['firstAccess'],lastAccess=meta['lastAccess'])
