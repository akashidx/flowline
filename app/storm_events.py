"""Self-contained SWMM 5.1 rainfall profiles. Offsets used for editing stay private.

All public values lists are intensities in mm/h. A timestamp opens its interval.
Unmarked data end at the last wet interval. A verified site CSV window
keeps its measured dry intervals and omits only the generated end marker.
"""
import csv
import hashlib
import io
import json
import math
import re
from collections import defaultdict
from datetime import datetime,timedelta

CODES=('reverse','front','back','flat','high','low')
_NUM=re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?\Z')
_CLOCK=re.compile(r'([0-9]{1,7}):([0-9]{1,2})(?::([0-9]{1,2}))?\Z')
_DATE=re.compile(r'([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})\Z')
_HEADER=re.compile(r'\[\s*([A-Za-z_]+)\s*\]\s*(?:;.*)?\Z')
_TOKEN=re.compile(r'"[^"]*"|[^";\s]+|;.*')
_MAX=110000


def _check(ok,zh,en):
    if not ok:raise ValueError(zh+' / '+en)


def _number(x):
    valid=type(x) in (int,float) or (isinstance(x,str) and _NUM.fullmatch(x))
    try:y=float(x) if valid else math.nan
    except (ValueError,OverflowError):y=math.nan
    _check(math.isfinite(y) and 0<=y<=1e24,'雨量、间隔和系数必须是非负有限数。','Expected a finite, non-negative rain value, interval or factor.')
    return y


def _seconds(x,hours=False):
    m=_CLOCK.fullmatch(x)
    if m:
        h,mi,s=int(m[1]),int(m[2]),int(m[3] or 0)
        if mi<60 and s<60:return 3600*h+60*mi+s
    elif hours and _NUM.fullmatch(x):
        raw=_number(x)*3600
        if abs(raw-round(raw))<.005:return round(raw)
    raise ValueError('时标或间隔无效，请使用时:分或时:分:秒。 / Invalid time or interval. Use H:MM or H:MM:SS.')


def _date(s):
    m=_DATE.fullmatch(s)
    if m:
        try:return datetime(int(m[3]),int(m[1]),int(m[2]))
        except ValueError:pass
    raise ValueError('日期应为有效的月/日/四位年份。 / A valid MM/DD/YYYY date is required.')


def _advance(d,t):
    try:return d+timedelta(seconds=t)
    except (OverflowError,ValueError):
        raise ValueError('日期或时长超出范围。 / Date or interval outside the supported range.') from None


def _rows(text):
    _check(isinstance(text,str) and text and '\0' not in text,'需要有效的 INP 文本。','A valid INP text is required.')
    sections=defaultdict(list)
    sec=None;offset=0
    for i,line in enumerate(text.splitlines(keepends=True)):
        left=1 if i==0 and line.startswith('\ufeff') else 0
        a=line[left:].strip()
        if a.startswith('['):
            h=_HEADER.fullmatch(a)
            _check(h,'区段名无效。','Malformed INP section.')
            sec=h[1].upper()
            if sec=='RAINGAGE':sec='RAINGAGES'
        elif sec and a and not a.startswith(';'):
            matches=[];j=left;tail=len(line)
            for x in _TOKEN.finditer(line,left):
                if x[0].startswith(';'):
                    tail=x.start()
                    break
                if sec in ('RAINGAGES','TIMESERIES'):
                    _check(not line[j:x.start()].strip() and (not matches or x.start()>j),
                           '雨量字段分隔或引号无效。','Malformed rainfall field separator or quote.')
                matches.append(x);j=x.end()
            if sec in ('RAINGAGES','TIMESERIES'):
                _check(not line[j:tail].strip(),'雨量字段引号不配对。','Unmatched quote in rain data.')
            words=[x[0].strip('"') for x in matches]
            if words:
                spans=[]
                if sec=='TIMESERIES':
                    for x in matches:
                        q=int(x[0].startswith('"'))
                        spans.append((offset+x.start()+q,offset+x.end()-q))
                sections[sec].append((words,spans))
        offset+=len(line)
    return sections


def _timeframe(rows):
    o={}
    for r in rows['OPTIONS']:
        k=r[0].upper()
        _check(k not in o and len(r)>=2,'模拟参数重复或缺少值。','An option is repeated or missing its value.')
        o[k]=r[1]
    flow=o.get('FLOW_UNITS','').upper()
    _check(flow in ('CFS','GPM','MGD','LPS','CMS','MLD'),'请明确指定支持的流量单位。','Specify a supported FLOW_UNITS value.')
    _check(o.get('IGNORE_RAINFALL','NO').upper()=='NO','模型已禁用降雨。','Rainfall is disabled in the model.')
    _check(all(k in o for k in ('START_DATE','END_DATE','REPORT_STEP')),
           '需指定起止日期及报告间隔。','Specify START_DATE, END_DATE and REPORT_STEP.')
    start=_advance(_date(o['START_DATE']),_seconds(o.get('START_TIME','0:00')))
    finish=_advance(_date(o['END_DATE']),_seconds(o.get('END_TIME','0:00')))
    step=_seconds(o['REPORT_STEP'])
    report=_advance(_date(o.get('REPORT_START_DATE',o['START_DATE'])),_seconds(o.get('REPORT_START_TIME','0:00')))
    _check(start<finish and step>0 and (finish-start).total_seconds()>2*step,
           '模型时段需能保存至少两个完整报告点。','Allow at least two full saved reports in the simulation window.')
    _check(report<=start,'请从模拟起点开始报告。','Start reporting at or before the simulation start.')
    return flow,start,finish,step


def _station(rows):
    _check(len(rows['RAINGAGES'])==1,'多场校核只支持一个雨量计。','This check requires exactly one rain gage.')
    g=rows['RAINGAGES'][0]
    _check(len(g)>=5,'雨量计字段不完整。','Rain gage fields are incomplete.')
    fmt=g[1].upper()
    _check(fmt!='CUMULATIVE','累计读数暂不支持，请先核查复位并转成时段雨量。',
           'Cumulative readings need reset-aware conversion to interval depths first.')
    _check(fmt in ('INTENSITY','VOLUME'),'仅支持雨强或时段雨量。','Use INTENSITY or VOLUME.')
    _check(g[4].upper()=='TIMESERIES' and len(g)==6 and g[0] and g[5],
           '请使用内嵌时间序列，不能直接替换外部雨量文件。','Use an embedded time series instead of an external rain file.')
    _number(g[3])
    _check(rows['SUBCATCHMENTS'] and all(len(r)>1 and r[1].casefold()==g[0].casefold() for r in rows['SUBCATCHMENTS']),
           '所有汇水区需明确使用同一个雨量计。','Every subcatchment must use the same rain gage.')
    step=_seconds(g[2],True)
    _check(step<86400,'日雨量不能用于多场削峰校核，需逐时或更细雨量。','Daily depths cannot establish storm peaks. Use hourly or finer rainfall.')
    _check(step>0 and step%60==0,'本工具要求雨量间隔为正整数分钟。','Use a positive whole-minute rain interval.')
    return g[0],g[5],fmt,step


def _isolate(rows,series):
    key=series.casefold()
    external=bool(rows['FILES'] or rows['FILE'] or
                  any(len(r)>1 and r[1].upper()=='FILE' for r in rows['TIMESERIES']) or
                  any(r[0].upper()=='FILE' for s in ('TEMPERATURE','EVAPORATION') for r in rows[s]) or
                  any(len(r)>8 and r[8]!='*' for r in rows['LID_USAGE']))
    _check(not external,'有外部输入或输出文件，请先整理为自包含模型。','External files detected. Prepare a self-contained model first.')
    shared=any(len(r)>2 and r[2].casefold()==key for r in rows['INFLOWS'])
    # In the 5.1.010 EXT buildup formula, C3 is the time-series identifier.
    shared=shared or any(len(r)>5 and r[2].upper().startswith('EXT') and r[5].casefold()==key
                         for r in rows['BUILDUP'])
    for sec in ('OUTFALLS','EVAPORATION','TEMPERATURE','CONTROLS'):
        for r in rows[sec]:
            if any(x.upper()=='TIMESERIES' and y.casefold()==key for x,y in zip(r,r[1:])):shared=True
    _check(not shared,'降雨序列还用于入流、出水口、污染累积、气象或控制。请先复制为独立雨量序列。',
           'Rain series shared with inflows, outfalls, buildup, climate or controls. Give the gage a dedicated copy.')
    _check(not rows['SNOWPACKS'] and not any(r[0].upper()=='RAIN' and any(_number(x)!=1 for x in r[1:]) for r in rows['ADJUSTMENTS']),
           '检测到融雪或降雨修正，请另行核对有效降雨。','Snowpacks or rainfall adjustments require separate verification.')


def _samples(lines,series,start,end,step):
    key=series.casefold();base=start
    values=[];spans=[];times=[]
    for row,positions in lines:
        if row[0].casefold()!=key:continue
        i=1
        _check(len(row)>=3,'雨量行缺少时标或数值。','A rain row lacks a time or value.')
        while i<len(row):
            if '/' in row[i]:
                base=_date(row[i]);i+=1
            _check(i+1<len(row),'每个雨量时标必须有一个数值。','Each rainfall time must have one value.')
            seconds=_seconds(row[i],True)
            at=_advance(base,seconds)
            _check(start<=at<=end,'雨量时标超出模拟时段。无日期时以模拟起点为零。',
                   'Rain timestamps are outside the run. Undated times start at zero at the simulation start.')
            if times:
                _check((at-times[-1]).total_seconds()==step,'雨量记录重复、缺段或间隔与雨量计不符。请明确填写各段无雨时的零值。',
                       'Duplicate, missing or irregular rain intervals. Enter an explicit zero for each dry interval.')
            times.append(at);values.append(_number(row[i+1]));spans.append(positions[i+1])
            _check(len(values)<=_MAX,'降雨序列过长。','Rain series is too long.')
            i+=2
    _check(len(values)>=2,'缺少降雨序列或不足两个时标。','Rainfall time series is missing or has fewer than two timestamps.')
    n=len(values)
    while n>0 and values[n-1]==0:n-=1
    _check(n>0,'序列内没有有效降雨。','The rain series contains no positive rainfall.')
    stop=_advance(times[n-1],step)
    _check(stop<=end,'最后一段降雨在模拟结束处被截断，请延长模拟。','The last wet interval is truncated. Extend the simulation.')
    return values,spans,times[0],stop,n


_SITE_TAG='; FLOWLINE RAIN WINDOW 1 '


def site_marker(meta,start,step,values):
    """Consistency record for site_event.model, not proof of authorship."""
    data=[meta,start,step,[format(v,'.15g') for v in values]]
    digest=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return _SITE_TAG+str(len(values))+' '+digest


def _site_window(text,rows,flow,start,finish,step,t0,values):
    # Do not infer a CSV window from a label, a CSV digest or the last zero.
    n=len(values)-1
    if (_SITE_TAG not in text or flow!='LPS' or not 2<=n<=4320 or values[-1]!=0 or
        step>3600 or n*step>72*3600 or t0!=start or not 1901<=start.year<=finish.year<=2099 or
        rows['RAINGAGES']!=[['RG1','INTENSITY',f'{step//3600}:{step//60%60:02d}','1.0','TIMESERIES','Storm']]):
        return None
    lines=text.removeprefix('\ufeff').splitlines()
    tags=[i for i,l in enumerate(lines) if l.strip().upper().startswith('; FLOWLINE RAIN WINDOW')]
    if len(tags)!=1 or tags[0]<5:return None
    i=tags[0]
    if (next((s.strip() for s in reversed(lines[:i]) if s.lstrip().startswith('[')),'')!='[TITLE]' or
        lines[i-4]!='; FLOWLINE SITE STORM 1 | Independent free outlets. No drainage network or surface inundation.' or
        lines[i-3]!='; Check outlet levels, effective width, imperviousness, Horton parameters and rain timing.'):
        return None
    h=re.fullmatch(r'; TIME (START|END|OFFSET \(2025-01-01 is a placeholder\)) \| Source unit (mm|mm_h) \| Added dry tail ([1-9]|[1-3][0-9]|4[0-8]) h',lines[i-2])
    s=re.fullmatch(r'; (BASE )?RAIN CSV SHA256 ([0-9a-f]{64})',lines[i-1])
    if not h or not s:return None
    meta=dict(mode=h[1].split()[0],unit=h[2],tail=int(h[3]),sha=s[2],variant=bool(s[1]))
    if (meta['mode']=='OFFSET' and start!=datetime(2025,1,1) or
        (finish-start).total_seconds()!=n*step+meta['tail']*3600 or
        lines[i]!=site_marker(meta,start.isoformat(),step,values[:-1])):return None
    return meta


def _total(values,step):
    total=math.fsum(values)*step/3600
    _check(total>0 and math.isfinite(total),'场次总雨量须大于零。','Event depth must be positive.')
    return total


def _parse(text):
    raw=_rows(text)
    rows=defaultdict(list,{k:[a for a,_ in entries] for k,entries in raw.items()})
    flow,start,finish,report=_timeframe(rows)
    gage,series,fmt,step=_station(rows)
    _check(report<=step,
           f'报告间隔大于雨量间隔，请将 REPORT_STEP 缩短至 {min(300,step//2)} 秒或更短。',
           f'Report step exceeds rain interval. Set REPORT_STEP to {min(300,step//2)} seconds or less.')
    _isolate(rows,series)
    raw_values,spans,t0,wet_end,n=_samples(raw['TIMESERIES'],series,start,finish,step)
    window=_site_window(text,rows,flow,start,finish,step,t0,raw_values)
    if window:n=len(raw_values)-1
    original,spans=raw_values[:n],spans[:n]
    t1=_advance(t0,n*step)
    metric=flow in ('LPS','CMS','MLD')
    factor=(1. if metric else 25.4)*(3600/step if fmt=='VOLUME' else 1.)
    values=[_number(q*factor) for q in original]
    profile=dict(values=values,n=len(values),step_s=step,rain_mm=_total(values,step),
                 gage=gage,series=series,flow=flow,format=fmt,
                 unit=('mm' if metric else 'in')+('/h' if fmt=='INTENSITY' else ''),
                 start=t0.isoformat(),end=t1.isoformat(),sim_start=start.isoformat(),sim_end=finish.isoformat(),
                 zero_tail=len(raw_values)-n,report_step_s=report,coarse_rain=step>=3600,
                 dry_tail_s=int((finish-wet_end).total_seconds()))
    if window:profile['site_window']=window
    profile['profile_id']=hashlib.sha256(json.dumps(profile,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    return profile,spans,factor


def inspect(text):
    """Return normalized rain and the left-closed, right-open editing window."""
    return _parse(text)[0]


def _list(values,p):
    if 'site_window' in p:
        _check(isinstance(values,(list,tuple)) and len(values)==p['n'],
               f'请保留原 CSV 全部 {p["n"]} 段，包括无雨段，不另加结束行。',
               f'Use all {p["n"]} CSV intervals including dry periods, without an extra end row.')
    _check(isinstance(values,(list,tuple)) and len(values)==p['n'],
           f'雨量应恰有 {p["n"]} 项，不含结束零值。',f'Expected exactly {p["n"]} values, excluding any terminal zeros.')
    values=[_number(q) for q in values]
    _total(values,p['step_s'])
    return values


def _name(value):
    _check(isinstance(value,str) and len(value)<=100 and all(c.isprintable() for c in value),
           '场次名称需为 100 字以内的单行文字。','Use a single-line event name up to 100 characters.')
    return value.strip()


def _pattern(code,v):
    if code=='record':return list(v)
    if code=='reverse':return v[::-1]
    if code=='front':return sorted(v,reverse=True)
    if code=='back':return sorted(v)
    if code=='flat':return [math.fsum(v)/len(v)]*len(v)
    if code=='high':return [x*1.25 for x in v]
    if code=='low':return [x*.75 for x in v]
    raise ValueError('雨型代码无效。 / Unknown storm code.')


def _dry_tail(profile,values):
    last=len(values)
    while last and values[last-1]==0:last-=1
    base=profile['site_window']['tail']*3600 if 'site_window' in profile else profile['dry_tail_s']
    return base+(len(values)-last)*profile['step_s']


def build(text,codes,custom=None):
    """Return the record, requested perturbations, then the optional custom event."""
    p=inspect(text)
    _check(isinstance(codes,(list,tuple)) and all(isinstance(c,str) and c in (*CODES,'record') for c in codes),
           '雨型代码无效。','Unknown storm code.')
    _check(len(set(codes))==len(codes),'请勿重复选择相同雨型。','Do not repeat a storm code.')
    def event(code,values,name=''):
        values=_list(values,p)
        return dict(code=code,name=name,values=values,step_s=p['step_s'],
                    rain_mm=_total(values,p['step_s']),profile_id=p['profile_id'],
                    dry_tail_s=_dry_tail(p,values))
    out=[event('record',p['values'])]
    for code in codes:
        if code!='record':out.append(event(code,_pattern(code,p['values'])))
    if custom is not None:
        _check(isinstance(custom,dict) and 'values' in custom,'缺少自定义雨量。','Custom rainfall values are required.')
        out.append(event('custom',custom['values'],_name(custom.get('name',''))))
    return out


def apply(text,event):
    """Replace rain values and, for a site CSV, refresh its provenance comment."""
    if isinstance(event,dict) and 'grid' in event:
        import hour_set
        return hour_set.apply(text,event)
    p,spans,factor=_parse(text)
    _check(isinstance(event,dict) and event.get('code') in ('record','custom',*CODES)
           and event.get('step_s')==p['step_s'] and event.get('profile_id',p['profile_id'])==p['profile_id'],
           '雨型来源或步长不符，请重新生成。','Mismatched profile or time step. Regenerate events.')
    v=_list(event.get('values'),p);code=event['code']
    _check('dry_tail_s' not in event or event['dry_tail_s']==_dry_tail(p,v),
           '退水余量与场次不符。','Dry tail differs from the event values.')
    _check(math.isclose(_number(event.get('rain_mm')),_total(v,p['step_s']),rel_tol=1e-10,abs_tol=1e-10),
           '场次总雨量与各段不符。','Event depth differs from its intervals.')
    if code!='custom':
        _check(v==_pattern(code,p['values']),'场次数据已变动，请重新生成。','Storm values changed. Regenerate events.')
    if code=='record':return text
    chunks=[];pos=0
    for (a,b),old,new in zip(spans,p['values'],v):
        if old==new:continue
        token=format(new/factor,'.15g')
        chunks.extend([text[pos:a],token]);pos=b
    chunks.append(text[pos:])
    result=''.join(chunks)
    if 'site_window' in p and result!=text:
        meta=p['site_window']
        marker=site_marker(meta,p['start'],p['step_s'],p['values'])
        replacement=site_marker(dict(meta,variant=True),p['start'],p['step_s'],v)
        lines=result.splitlines(keepends=True)
        i=next(i for i,line in enumerate(lines) if line.rstrip('\r\n')==marker)
        if not meta['variant']:
            lines[i-1]=lines[i-1].replace('; RAIN CSV','; BASE RAIN CSV',1)
        lines[i]=lines[i].replace(marker,replacement,1)
        result=''.join(lines)
    return result


def parse_csv(body,profile):
    """Read minute offsets, or the site model's original time convention."""
    if isinstance(body,bytes):
        try:body=body.decode('utf-8-sig')
        except UnicodeDecodeError:raise ValueError('请使用 UTF-8 CSV。 / Use a UTF-8 CSV file.') from None
    _check(isinstance(body,str) and len(body)<=12*1024*1024 and '\0' not in body,
           'CSV 为空、编码无效或超过大小限制。','CSV is empty, invalid or too large.')
    _check(isinstance(profile,dict) and type(profile.get('step_s')) is int and 0<profile['step_s']<86400
           and profile['step_s']%60==0 and isinstance(profile.get('values'),list) and
           profile.get('n')==len(profile['values'])<=_MAX,
           '请先检查原始雨量。','Inspect the source rain series first.')
    step=profile['step_s']
    if 'site_window' in profile:
        import site_event
        item=site_event.parse(body)
        meta=profile['site_window']
        _check(item['step']*60==step,'CSV 间隔与场地模型不符。','CSV time step differs from the site.')
        if item['clock']:
            start=item['start']-timedelta(seconds=step if meta['mode']=='END' else 0)
            _check(meta['mode']!='OFFSET' and start.isoformat()==profile['start'],
                   '日期或起止标签与场地 CSV 不符。也可改用从 0 开始的 minute 列。',
                   'Dates or time convention differ from the site CSV. Alternatively use minute offsets from 0.')
        # Match the precision actually stored in the template.
        return _list([float(format(x,'.15g')) for x in item['values']],profile)
    data=csv.reader(io.StringIO(body.removeprefix('\ufeff'),newline=''),strict=True)
    try:
        head=[v.strip().lower() for v in next(data,[])]
        _check(head in (['minute','mm_h'],['minute','mm']),
               'CSV 表头应为 minute,mm_h 或 minute,mm。','Use minute,mm_h or minute,mm as the CSV header.')
        values=[]
        for i,row in enumerate(data):
            minute=i*(step//60)
            _check(i<profile['n'] and len(row)==2 and re.fullmatch(r'[0-9]{1,10}',row[0].strip())
                   and int(row[0].strip())==minute,
                   f'CSV 第 {i+2} 行多余、列数不符或分钟偏移错误。请从 0 起等间隔排列。',
                   f'Extra row, invalid columns or wrong offset at CSV row {i+2}. Start at zero, use equal steps.')
            value=_number(row[1].strip())
            values.append(value if head[1]=='mm_h' else value*3600/step)
    except csv.Error:
        raise ValueError('CSV 引号或分隔符无效。 / Invalid CSV quoting or delimiter.') from None
    return _list(values,profile)
