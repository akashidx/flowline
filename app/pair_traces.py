"""Exact saved SWMM surface runoff for two already validated Flowline Design exports.

The system series is the independent SO_RUNOFF variable in the binary OUT.
Do not replace it with a sum of catchment series or a sum of local peaks.
"""
import datetime as dt
import hashlib
import json
import math
import mmap
import os
from pathlib import Path
import re
import struct
import tempfile

__all__ = ['write', 'join', 'NAME', 'MAX_BYTES', 'MAX_STEPS', 'MAX_ZONES', 'MAX_VALUES']
NAME = 'Runoff.json'
MAX_STEPS = 20_000
MAX_ZONES = 1_000
MAX_VALUES = 250_000
MAX_POINTS = 50_000
MAX_BYTES = 8 * 1024 * 1024

_SCHEMA = 'Flowline.runoff/1'
_UNITS = {'LPS':'L/s','CMS':'m³/s','MLD':'MLD','CFS':'ft³/s','GPM':'gal/min','MGD':'MGD'}
_LIMITS = ('完整径流时序超过上限，未导出 Runoff.json。最多 1,000 区、20,000 步、250,000 个流量值和 8 MiB。',
           'Runoff.json omitted. Full series exceed 1,000 catchments, 20,000 steps, 250,000 values or 8 MiB.')
_MSG = {
    'limit': _LIMITS,
    'missing': ('缺少完整的分区或系统地表径流记录。','Complete catchment and system surface runoff records are required.'),
    'source': ('工程指纹或输出来源不符。','Runoff and input fingerprints do not agree.'),
    'variable': ('输出变量或流量单位与工程不符。','Runoff variable or flow units do not agree.'),
    'ids': ('分区编号缺失、重复或不对应。','Catchment identifiers are missing, duplicated or unmatched.'),
    'time': ('报告时刻、间隔或步数不一致。','Saved timestamps, intervals or record counts do not agree.'),
    'values': ('径流数据不完整或含无效数值。','Incomplete or invalid runoff values.'),
    'plan': ('两版平面坐标或分区边界不一致。','Plan coordinates or catchment outlines do not agree.'),
    'peaks': ('分区峰值与交接记录不一致。','Local peaks disagree with the handoff records.'),
    'manifest': ('径流文件与清单不符。','Runoff file disagrees with its inventory.'),
    'schema': ('径流时序文件格式不受支持。','Unsupported runoff series format.'),
    'io': ('未能写入径流时序，请检查文件夹和同名文件。','Runoff export failed. Check the destination and existing files.'),
    'changed': ('读取时计算文件发生变化。','The binary output changed during extraction.'),
}


class _Error(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(' / '.join(_MSG[code]))


def _require(ok, code):
    if not ok:
        raise _Error(code)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _full(value):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{64}',value)


def _integer(x):
    return type(x) is int and x > 0


def _value(v):
    return type(v) in (float,int) and math.isfinite(v) and v >= 0


def _ids(keys):
    _require(isinstance(keys,list) and keys and all(isinstance(k,str) and k and k.strip()==k for k in keys),'ids')
    _require(len({k.casefold() for k in keys})==len(keys),'ids')
    return set(keys)


def _caps(count, n):
    _require(_integer(count) and _integer(n),'missing')
    _require(count<=MAX_ZONES and n<=MAX_STEPS and (count+1)*n<=MAX_VALUES,'limit')


def _clock(start,step,n):
    _require(_integer(step) and _integer(n) and isinstance(start,str),'time')
    try:
        first=dt.datetime.fromisoformat(start)
        _require(not first.tzinfo and not first.microsecond and first.isoformat()==start,'time')
        last=first+dt.timedelta(seconds=(n-1)*step)
    except (OverflowError,ValueError):
        raise _Error('time') from None
    return first,last.isoformat()


def _series(data,n):
    _require(isinstance(data,list) and len(data)==n and all(_value(v) for v in data),'values')
    return data


def _summary(obj,raw):
    return dict(ok=True,filename=NAME,sha256=_sha(raw),bytes=len(raw),complete=True,
                start=obj['start'],last=obj['last'],step=obj['step'],n=obj['n'],
                count=obj['count'],flow=obj['flow'],system_peak=max(obj['system']),plan=obj['plan'] is not None)


def _file_stamp(out):
    st=os.stat(out.path)
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns


def _binary_clock(out,first):
    # results.Out rounds the actual SWMM datetime record to whole seconds.
    # Inspect every record, including interior dates not exposed by Out.meta.
    off=out._offset['sub']-8
    stride=out._stride
    n,step=out.meta['n'],out.meta['step']
    start=int((first-dt.datetime(1899,12,30)).total_seconds())
    with open(out.path,'rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        _require(len(data)==out._size and stride>=8 and off+n*stride==len(data)-24,'time')
        for i in range(n):
            value=struct.unpack_from('<d',data,off+i*stride)[0]
            _require(math.isfinite(value) and abs(value*86400-(start+i*step))<.01,'time')


def _plan(points,ids):
    _require(isinstance(points,dict) and points.keys()==ids,'plan')
    _require(all(isinstance(v,list) and len(v)>=3 for v in points.values())
             and sum(map(len,points.values()))<=MAX_POINTS,'plan')
    for ring in points.values():
        _require(all(isinstance(p,list) and len(p)==2 and all(_value(v) for v in p) for p in ring),'plan')
        _require(len({tuple(p) for p in ring})>=3,'plan')
        x0,y0=ring[0]
        twice=math.fsum((p[0]-x0)*(q[1]-y0)-(q[0]-x0)*(p[1]-y0)
                        for p,q in zip(ring,ring[1:]+ring[:1]))
        _require(math.isfinite(twice) and twice!=0,'plan')
    _require(all(min(p[i] for ring in points.values() for p in ring)==0 for i in (0,1)),'plan')
    return points


def _relative(book,keys):
    try:
        if book.mapunit not in ('FEET','METERS') or set(book.poly)!=keys:
            return None
        n=sum(len(ring) for ring in book.poly.values())
        if n>MAX_POINTS or len(book.rows['POLYGONS'])!=n:
            return None
        x0=min(p[0] for ring in book.poly.values() for p in ring)
        y0=min(p[1] for ring in book.poly.values() for p in ring)
        return _plan({k:[[x-x0,y-y0] for x,y in ring] for k,ring in book.poly.items()},keys)
    except Exception:
        return None


def _extract(book):
    from scenario import _time_fields
    out=book.out
    _require(out is not None,'missing')
    meta=out.meta
    n,step,start=meta['n'],meta['step'],meta['start']
    names=meta['ids']['sub']
    _caps(len(names),n)
    keys=_ids(names)
    _require(keys==_ids(list(book.sub)) and len(book.rows['SUBCATCHMENTS'])==len(names)
             and meta['ids']['sys']==['System'],'ids')
    flow=meta['flow']
    _require(flow in _UNITS and book.flow==flow and book.u.get('FLOW_UNITS','CFS').upper()==flow,'variable')
    for kind in ('sub','sys'):
        descriptors=meta['vars'][kind]
        _require(len(descriptors)>4 and descriptors[4].get('code')==4
                 and descriptors[4].get('unit')==_UNITS[flow],'variable')
    _require(_integer(meta['version']),'source')
    full=_sha(book.source.replace('\r\n','\n').encode('utf8'))
    _require(full[:10]==book.key,'source')
    for k,prop in zip(names,meta['props']['sub'],strict=True):
        _require(prop and _value(prop[0]) and _value(book.area[k])
                 and math.isclose(prop[0],book.area[k],rel_tol=1e-6,abs_tol=1.e-9),'source')
    first,last=_clock(start,step,n)
    warnings=[]
    _time_fields(book.u,meta,warnings)
    _require(not any(issue.get('level')=='error' for issue in warnings),'time')
    before=_file_stamp(out)
    _binary_clock(out,first)
    system=_series(out.series('sys','System',4),n)
    _require(system==_series(book.hydro,n),'source')
    peaks=next((t[4] for t in book.themes if t[0]=='04-Runoff'),None)
    zones={}
    for k in names:
        trace=_series(out.series('sub',k,4),n)
        if peaks is not None:
            _require(peaks.get(k)==max(trace),'peaks')
        zones[k]=trace
    _require(before==_file_stamp(out),'changed')
    return dict(schema=_SCHEMA,complete=True,clock='model',out_version=meta['version'],
                inp=book.key,input_sha256=full,flow=flow,start=start,last=last,step=step,n=n,count=len(keys),
                sys_var=4,sub_var=4,system=system,zones=zones,
                map_unit=book.mapunit,plan=_relative(book,keys))


def write(book,folder):
    """Publish only complete series. Optional-material failures do not interrupt the design export."""
    try:
        obj=_extract(book)
        raw=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
        if len(raw)>MAX_BYTES and obj['plan'] is not None:
            obj['plan']=None
            raw=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
        _require(len(raw)<=MAX_BYTES,'limit')
        result=_summary(obj,raw)
        dest=Path(folder)/NAME
        _require(not os.path.lexists(dest),'io')
        # Publish only after the file is closed. Both branches refuse an existing destination.
        with tempfile.TemporaryDirectory(dir=folder,prefix='runoff-') as tmp:
            stage=Path(tmp)/NAME
            with stage.open('xb') as f:
                _require(f.write(raw)==len(raw),'io')
            if os.name=='nt':
                os.rename(stage,dest)
            else:
                os.link(stage,dest)
        return result
    except _Error as e:
        code=e.code
    except OSError:
        code='io'
    except (MemoryError,OverflowError):
        code='limit'
    except Exception:
        code='missing'
    zh,en=_MSG[code]
    return dict(ok=False,code=code,zh=zh,en=en)

def _unique(pairs):
    obj={}
    for k,v in pairs:
        _require(k not in obj,'schema')
        obj[k]=v
    return obj


def _bad_number(_):
    raise _Error('values')


def _read(package,expected,flow,peaks):
    manifest=package['manifest']
    inventory=manifest['files']
    files=package['files']
    _require(isinstance(inventory,dict) and isinstance(files,dict),'manifest')
    summary=manifest.get('runoff')
    if NAME not in inventory:
        _require(NAME not in files and (summary is None or
                 isinstance(summary,dict) and summary.get('ok') is False),'manifest')
        return None
    raw=files.get(NAME)
    _require(isinstance(raw,bytes) and raw,'manifest')
    _require(len(raw)<=MAX_BYTES,'limit')
    digest=inventory[NAME]
    _require(_full(digest) and digest==_sha(raw),'manifest')
    obj=json.loads(raw.decode('utf8'),object_pairs_hook=_unique,parse_constant=_bad_number)
    _require(isinstance(obj,dict) and obj.get('schema')==_SCHEMA
             and obj.get('complete') is True and obj.get('clock')=='model'
             and _integer(obj.get('out_version')),'schema')
    full=manifest['input_sha256']
    _require(_full(full) and obj['input_sha256']==full and
             obj['inp']==manifest['inp']==expected==full[:10],'source')
    _require(flow in _UNITS and flow==manifest['flow']==obj['flow']
             and obj['sys_var']==obj['sub_var']==4,'variable')
    zones=obj['zones']
    n=obj['n']
    _require(isinstance(zones,dict),'ids')
    _caps(obj['count'],n)
    keys=_ids(manifest['ids'])
    _require(keys==zones.keys()==peaks.keys() and obj['count']==len(keys),'ids')
    for key in ('count','catchments'):
        if key in manifest:
            _require(_integer(manifest[key]) and manifest[key]==len(keys),'ids')
    _,last=_clock(obj['start'],obj['step'],n)
    _require(obj['last']==last,'time')
    _series(obj['system'],n)
    for k,s in zones.items():
        _series(s,n)
        # Both sides are JSON round trips of the same saved float32, without rounding.
        _require(_value(peaks[k]) and peaks[k]==max(s),'peaks')
    if obj.get('plan') is not None:
        _require(obj.get('map_unit') in ('METERS','FEET'),'plan')
        if isinstance(manifest.get('input_audit'),dict):
            _require(manifest['input_audit'].get('map_unit')==obj['map_unit'],'plan')
        _plan(obj['plan'],keys)
    if summary is not None:
        _require(isinstance(summary,dict) and summary.get('ok') is True,'manifest')
        for k,v in _summary(obj,raw).items():
            _require(k in summary and type(summary[k]) is type(v) and v==summary[k],'manifest')
    return obj


def join(left,right,meta):
    """Read two verified packages. Legacy absence returns None. Contradictory data raise ValueError."""
    try:
        inputs=meta['inputs']
        _require(isinstance(inputs,(list,tuple)) and len(inputs)==2,'source')
        rows=meta['rows']
        _require(isinstance(rows,list),'ids')
        keys=[r['id'] for r in rows]
        _ids(keys)
        a=_read(left,inputs[0],meta['flow'],{r['id']:r['qa'] for r in rows})
        b=_read(right,inputs[1],meta['flow'],{r['id']:r['qb'] for r in rows})
        if a is None or b is None:
            return None
        _require(a['out_version']==b['out_version'],'source')
        _require(all(a[k]==b[k] for k in ('start','last','step','n')),'time')
        plan=None
        if a.get('plan') is not None and b.get('plan') is not None:
            _require(a['plan']==b['plan'] and a['map_unit']==b['map_unit'],'plan')
            plan=a['plan']
        return dict(start=a['start'],step=a['step'],n=a['n'],
                    system=[a['system'],b['system']],
                    zones={k:[a['zones'][k],b['zones'][k]] for k in keys},
                    plan=plan)
    except _Error:
        raise
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError,RecursionError,MemoryError):
        raise _Error('schema') from None
