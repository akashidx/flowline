"""Same-cell hourly windows. All indices are local UTC+08 hours since 2025-01-01."""
import datetime as dt
import hashlib
import json
import math
import re
from functools import lru_cache

import storm25 as hour
import storm_events as rain

_TAG='FLOWLINE_HOUR_SET_V1'
_MEMBER='FLOWLINE_HOUR_MEMBER_V1'
_KEY=re.compile(r'(?im)^[ \t\ufeff]*;[ \t]*FLOWLINE_HOUR_SET[^\r\n]*')
_BAD='多场格点标记损坏，请从原始工程重新生成。 / Invalid hourly-set marker. Recreate from the source project.'
_MISMATCH='小时项目与选定雨量、日历或本地资料不符，请从原工程重建。 / Rain, calendar or local data changed. Recreate the hourly set.'


def _guard(value,why=_MISMATCH):
    if not value:raise ValueError(why)


def _json(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))


def _hash(v):
    return hashlib.sha256(_json(v).encode('ascii')).hexdigest()


def _params(a,with_starts=False):
    _guard(isinstance(a,dict),_BAD)
    span,tail=a.get('span',24),a.get('tail',12)
    _guard(type(span) is int and span in (12,24,48) and type(tail) is int and tail in (6,12,24),
           '主段须为 12、24 或 48 小时，连续无雨尾段须为 6、12 或 24 小时。 / Use 12, 24 or 48 main hours with 6, 12 or 24 dry hours.')
    try:
        _guard(not any(isinstance(a.get(k),bool) for k in ('lat','lon')),_BAD)
        lat,lon=float(a['lat']),float(a['lon'])
        if not math.isfinite(lat) or not math.isfinite(lon):raise ValueError
    except (KeyError,OverflowError,TypeError,ValueError):
        raise ValueError('请填写有效经纬度。 / Enter valid coordinates.') from None
    out=dict(span=span,tail=tail,lat=lat,lon=lon)
    if with_starts:
        starts=a.get('starts')
        _guard(isinstance(starts,(list,tuple)) and 2<=len(starts)<=4 and
               all(type(i) is int and 0<=i<=8760-span-tail for i in starts) and len(set(starts))==len(starts),
               '请按基准在先的顺序选择 2 至 4 个不重复的有效时窗。 / Select two to four distinct windows, reference first.')
        out['starts']=list(starts)
    return out


@lru_cache(maxsize=12)
def _rank(values,span,tail):
    depth=[0];gaps=[0]
    for v in values:
        depth.append(depth[-1]+max(v,0))
        gaps.append(gaps[-1]+int(v<0))
    valid=[]
    for i in range(len(values)-span-tail+1):
        j=i+span;k=j+tail
        if values[j-1]>0 and depth[k]==depth[j] and gaps[k]==gaps[i]:
            valid.append((depth[j]-depth[i],i))
    out=[]
    for amount,i in sorted(valid,key=lambda p:(-p[0],p[1])):
        if any(abs(i-j)<span+tail or values[i:i+span]==values[j:j+span] for j,_ in out):continue
        out.append((i,amount))
        if len(out)>=8:break
    return tuple(out)


def _catalog(a):
    q=hour.get(a)
    _guard(q.get('hours')==8760 and len(q['values'])==8760 and q['step']==60 and
           q['units']=='mm' and q['method']=='VOLUME' and q['utcOffset']=='+08:00')
    vals=[]
    for x in q['values']:
        if x is None:vals.append(-1);continue
        _guard(type(x) in (int,float) and math.isfinite(x) and 0<=x<=12000 and abs(round(x*1e4)/1e4-x)<1e-10)
        vals.append(round(x*1e4))
    span,tail=a['span'],a['tail']
    windows=[]
    for i,depth in _rank(tuple(vals),span,tail):
        j=i+span;k=j+tail
        windows.append(dict(start=i,end=k,label=hour.stamp(i),amount=depth/10000,values=q['values'][i:j],
                            wet_end_exclusive=hour.stamp(j),end_exclusive=hour.stamp(k)))
    out={k:q[k] for k in ('lon','lat','km','source')}
    out.update(span=span,tail=tail,windows=windows)
    digest=_hash([q[k] for k in ('lon','lat','source','version','sourceUrl','license','utcOffset')]+[vals])
    return q,out,digest


def windows(a):
    """At most eight complete, non-overlapping windows. Values omit the dry tail."""
    return _catalog(_params(a))[1]


def _selected(a):
    q,cat,h=_catalog(a)
    found={w['start']:w for w in cat['windows']}
    _guard(all(i in found for i in a['starts']),
           '所选时窗不在当前格点、主段和尾段的列表中。 / Choose windows from the current grid, span and dry-tail list.')
    return q,[found[i] for i in a['starts']],h


def _safe(text,bound=False):
    rows,opts=hour._requirements(text)
    _guard(len(rows['RAINGAGES'])==1,
           '逐时多场只支持单个雨量计。 / Hourly windows require exactly one rain gage.')
    g=rows['RAINGAGES'][0]
    _guard(len(g)==6 and g[1].upper() in ('VOLUME','INTENSITY') and g[4].upper()=='TIMESERIES' and
           all(len(r)>=2 and r[1].casefold()==g[0].casefold() for r in rows['SUBCATCHMENTS']) and
           any(r[0].casefold()==g[5].casefold() for r in rows['TIMESERIES']),
           '请使用所有汇水区共用一个内嵌降雨序列的完整模型。 / Use one embedded rain series for every subcatchment.')
    if bound:
        _guard(g[1].upper()=='VOLUME' and re.fullmatch(r'1(?:\.0+)?',g[3]))
    _guard(not any(len(r)>2 and r[2].upper().startswith('EXT') for r in rows['BUILDUP']) and
           not any(len(r)>8 and r[8]!='*' for r in rows['LID_USAGE']) and
           not any(rows[k] for k in ('AQUIFERS','PATTERNS','WINDSPEED')) and
           opts.get('FLOW_UNITS') in ('LPS','CMS','MLD','CFS','GPM','MGD'),
           '模型有时变资料、外部依赖或未指明单位，请先单独核对。 / Check time-sensitive inputs, external files and flow units first.')


def _marker(data):
    return '; '+_TAG+' '+_hash(data)+' '+_json(data)


def _binding(text):
    _guard(isinstance(text,str),_BAD)
    markers=_KEY.findall(text)
    if not markers:return None
    _guard(len(markers)==1,_BAD)
    m=re.fullmatch(r'; '+_TAG+r' ([0-9a-f]{64}) (\{.*\})',markers[0].lstrip('\ufeff \t').rstrip())
    _guard(m and len(m[2])<800,_BAD)
    try:
        data=json.loads(m[2])
        _guard(isinstance(data,dict) and set(data)=={'a','grid_hash','profile_id'} and
               all(isinstance(data[k],str) and re.fullmatch('[a-f0-9]{64}',data[k]) for k in ['grid_hash','profile_id']) and
               _json(data)==m[2] and _hash(data)==m[1] and _params(data['a'],True)==data['a'],_BAD)
    except (KeyError,ValueError,TypeError,OverflowError,RecursionError):
        raise ValueError(_BAD) from None
    return data


def metadata(text):
    """Return original requested coordinates and chosen order, never an inferred selection."""
    binding=_binding(text)
    return binding['a'] if binding is not None else None


def _dates(w):
    changes={}
    for prefix,k in [('START','start'),('END','end'),('REPORT_START','start')]:
        t=hour.ZERO+dt.timedelta(hours=w[k])
        changes[prefix+'_DATE']=t.strftime('%m/%d/%Y')
        changes[prefix+'_TIME']=t.strftime('%H:%M:%S')
    return changes


def _interval(w):
    return f"; Interval [{w['label']}, {w['end_exclusive']}) | {w['amount']:.4f} mm"


def _change(text,q,p,original,target,member=None):
    """Replace just the six option values, the chosen series rows and source comments."""
    before=_dates(original);after=_dates(target);seen=set();count=0;info=0;origin=0;requested=0
    first=original['start'];second=target['start'];size=original['end']-first
    factor=25.4 if p['flow'] in ('CFS','GPM','MGD') else 1.
    sec='';out=[]
    for line in text.splitlines(keepends=True):
        raw=line.rstrip('\r\n');eol=line[len(raw):];core=raw.lstrip('\ufeff')
        if _KEY.match(raw) and member:
            raw=raw[:len(raw)-len(core)]+'; '+_MEMBER+' '+_json(member)
        elif core.startswith('; Interval ['):
            _guard(core==_interval(original))
            raw=_interval(target);info+=1
        elif core.startswith('; '+q['source']+' | '):
            _guard(core=='; '+q['source']+f" | {q['lon']} E {q['lat']} N | UTC+08 | VOLUME 1 hour")
            origin+=1
        elif core.startswith('; Requested WGS84 '):
            _guard(core.startswith(f"; Requested WGS84 lon={q['requested_lon']!r} lat={q['requested_lat']!r} | "))
            requested+=1
        elif core.lstrip().startswith('['):
            sec=core.split(']',1)[0].strip()[1:].strip().upper()
        elif sec in ('OPTIONS','TIMESERIES') and not core.lstrip().startswith(';'):
            tokens=list(re.finditer(r'[^ \t;]+',core.split(';',1)[0]))
            if tokens:
                name=tokens[0][0].upper()
                if sec=='OPTIONS' and name in before:
                    _guard(len(tokens)==2 and name not in seen and tokens[1][0]==before[name])
                    seen.add(name);raw=core[:tokens[1].start()]+after[name]+core[tokens[1].end():]
                elif sec=='TIMESERIES' and name==p['series'].upper():
                    _guard(len(tokens)==4 and count<=size)
                    t0=hour.ZERO+dt.timedelta(hours=first+count);t1=hour.ZERO+dt.timedelta(hours=second+count)
                    v=0. if count==size else q['values'][first+count]/factor
                    y=0. if count==size else q['values'][second+count]/factor
                    _guard(tokens[1][0]==t0.strftime('%m/%d/%Y') and tokens[2][0]==t0.strftime('%H:%M')
                           and float(tokens[3][0])==float(format(v,'.12g')))
                    edits=[t1.strftime('%m/%d/%Y'),t1.strftime('%H:%M'),format(y,'.12g')]
                    for token,value in reversed(list(zip(tokens[1:],edits))):
                        raw=raw[:token.start()]+value+raw[token.end():]
                    count+=1
        out.append(raw+eol)
    _guard(seen==set(before) and count==size+1 and info==origin==requested==1)
    return ''.join(out)


def _profile(text,q,w,span,tail):
    p=rain.inspect(text)
    _guard(p['format']=='VOLUME' and p['step_s']==3600 and p['n']==span and p['dry_tail_s']==3600*tail
           and p['zero_tail']==tail+1 and p['sim_start']==w['label']+':00' and
           p['sim_end']==w['end_exclusive']+':00' and p['start']==p['sim_start'] and
           p['end']==w['wet_end_exclusive']+':00' and
           all(math.isclose(x,y,abs_tol=1e-10,rel_tol=1e-11) for x,y in zip(p['values'],w['values'])))
    return p


def project(a,text):
    """Create a separate project by delegating the calendar and rain series to storm25."""
    a=_params(a,True)
    _guard(metadata(text) is None and _MEMBER not in text,
           '请使用原始管网创建新的小时组合。 / Start from the original drainage model.')
    source=text.removeprefix('\ufeff')
    if source.startswith('; FLOWLINE HOURLY 2025 | '):
        parts=source.splitlines(keepends=True)
        _guard(len(parts)>8 and all(l.startswith('; ') for l in parts[:8]) and
               parts[7].startswith('; No return period or surveyed conditions implied.'))
        source=''.join(parts[8:])
    _safe(source)
    q,chosen,h=_selected(a);w=chosen[0]
    generated=hour.scenario(q,w,source)
    p=_profile(generated,q,w,a['span'],a['tail'])
    _change(generated,q,p,w,w)
    return _marker(dict(a=a,grid_hash=h,profile_id=p['profile_id']))+'\n'+generated


def _checked(text):
    data=_binding(text)
    _guard(data is not None,'未找到可重联的多场格点清单。 / No bound hourly set in this model.')
    _safe(text,bound=True);a=data['a']
    q,chosen,h=_selected(a)
    _guard(data['grid_hash']==h)
    p=_profile(text,q,chosen[0],a['span'],a['tail'])
    _guard(data['profile_id']==p['profile_id'])
    _change(text,q,p,chosen[0],chosen[0])
    result=[]
    for i,w in enumerate(chosen):
        grid={k:w[k] for k in ('start','end','label','wet_end_exclusive','end_exclusive')}
        grid.update({k:q[k] for k in ('lon','lat','source')},span=a['span'],tail=a['tail'])
        result.append(dict(code='record' if i==0 else f'grid{i+1:02d}',values=list(w['values']),
                         name=w['label'],step_s=3600,rain_mm=w['amount'],profile_id=p['profile_id'],
                         dry_tail_s=a['tail']*3600,grid=grid))
    return q,chosen,p,result,h


def events(text):
    """Recheck local data, timestamps, original rain and selected windows."""
    return _checked(text)[3]


def apply(text,e):
    """Create one original-calendar member. Only the reference retains its set binding."""
    q,chosen,p,items,h=_checked(text)
    _guard(isinstance(e,dict))
    i=next((j for j,v in enumerate(items) if v['code']==e.get('code')),None)
    _guard(i is not None and all(e.get(k)==v for k,v in items[i].items()))
    if i==0:return text
    w=chosen[i]
    member=dict(code=items[i]['code'],start=w['start'],end=w['end'],grid_hash=h)
    new=_change(text,q,p,chosen[0],w,member)
    _guard(metadata(new) is None)
    _profile(new,q,w,items[i]['grid']['span'],items[i]['grid']['tail'])
    return new
