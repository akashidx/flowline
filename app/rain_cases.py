"""Independent checks of one recorded SWMM event for the 05/A/B construction study.

Always start each variant from its own original input. No cumulative edits,
no simulation, no weather retrieval, and no change to the integration step.
"""
from collections import defaultdict
import math
import re

import storm_events as rain
from projdeps import scan_dependencies

__all__=['catalog','apply']
CODES=('original','front','back','plus20','tail6','tail24','fine')
_ORIGINAL='保留原始输入。 / Keep the original input unchanged.'
_INVALID='请检查输入格式、时标和选项。 / Check input format, timestamps and options.'
_OVER='预计结果太大，请缩短模拟或减小模型规模。 / Estimated output is too large. Use a shorter run or a smaller model.'
_SERIES='时序或雨量核对失败，未生成对照。 / Time or rainfall check failed. No variant generated.'
_BAD_CODE='请选择支持的复核项目。 / Choose a supported check.'
_BOUND='逐时组合已绑定原雨和报告窗口，请用组合校核。 / Bound hourly windows require their original rain and reporting clock.'
_SLOT=re.compile(r'^([ \t]*)([A-Za-z_]+)([ \t]+)([^;\s"]+)([ \t]*(?:;[^\r\n]*)?)$')
_HOUR=re.compile(r'(?im)^[ \t\ufeff]*;[ \t]*FLOWLINE_HOUR_(?:SET|MEMBER)')
_CREDIT=re.compile(r'(?im)^[ \t\ufeff]*;[ \t]*FLOWLINE HOURLY 2025\b')
_SITE=re.compile(r'(?im)^[ \t\ufeff]*;[ \t]*FLOWLINE RAIN WINDOW\b')
_UNSAFE=(KeyError,IndexError,TypeError,AttributeError,ArithmeticError,StopIteration)
_SECTIONS=('OPTIONS','RAINGAGES','TIMESERIES','FILES','ADJUSTMENTS','SNOWPACKS',
           'INFLOWS','OUTFALLS','CONTROLS','BUILDUP','EVAPORATION','TEMPERATURE')

def _canonical(rows):
    # A singular/extended heading can be treated as a normal section by
    # SWMM's prefix matching while a strict reader would see a different table.
    # rain._rows already canonicalizes [RAINGAGE].
    for k in rows:
        if k in _SECTIONS:continue
        if k.startswith('RAINGAUG') or any(k.startswith(s.removesuffix('S'))for s in _SECTIONS):
            return False
    return True

def _require(ok,why=_INVALID):
    if not ok:raise ValueError(why)

def _clock(seconds):
    return f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}'

def _slots(text):
    """Absolute ranges of plain OPTION value tokens. Leave comments and line endings alone."""
    start=0
    active=False
    slots={}
    for line in text.splitlines(keepends=True):
        body=line.rstrip('\n\r')
        header=body.lstrip('\ufeff').strip()
        if header.startswith('['):
            section=rain._HEADER.fullmatch(header)
            active=bool(section and section[1].upper()=='OPTIONS')
        elif active and header and not header.startswith(';'):
            m=_SLOT.fullmatch(body)
            _require(m,'选项应逐行填写一个未加引号的值。 / Use one unquoted value per option line.')
            name=m[2].upper()
            _require(name not in slots,'选项重复。 / Repeated option.')
            slots[name]=(start+m.start(4),start+m.end(4),start+len(body),line[len(body):])
        start+=len(line)
    return slots

def _replace(text,slots,values):
    edits=[]
    for k,v in values.items():
        if k=='END_TIME' and k not in slots:
            _,_,pos,eol=slots['END_DATE']
            edits.append((pos,pos,(eol or '\n')+'END_TIME '+v))
        else:
            a,b,_,_=slots[k]
            edits.append((a,b,v))
    for a,b,y in sorted(edits,reverse=True):text=text[:a]+y+text[b:]
    return text

def _site_tail(text,p,extra):
    """Retain a verified CSV interval count and source attribution after extension."""
    old=p['site_window']
    meta=dict(old,tail=old['tail']+extra)
    prior=rain.site_marker(old,p['start'],p['step_s'],p['values'])
    marker=rain.site_marker(meta,p['start'],p['step_s'],p['values'])
    lines=text.splitlines(keepends=True)
    where=[i for i,line in enumerate(lines)if line.rstrip('\r\n')==prior]
    _require(len(where)==1 and where[0]>=2,_SERIES)
    k=where[0]
    lines[k-2]=lines[k-2].replace(f"Added dry tail {old['tail']} h",f"Added dry tail {meta['tail']} h",1)
    lines[k]=lines[k].replace(prior,marker,1)
    return ''.join(lines)

def _limit(rows,span,step):
    # Conservative bound using all subcatchments, nodes and links even on a
    # partially reported project. The ordinary run is never rejected here.
    n=math.ceil(span/step)
    quality=len(rows['POLLUTANTS'])
    sub=len(rows['SUBCATCHMENTS'])
    nodes=sum(len(rows[k])for k in ('JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'))
    links=sum(len(rows[k])for k in ('CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'))
    record=4*(17+(8+quality)*sub+(6+quality)*nodes+(5+quality)*links)
    _require(n<=110000 and n*record<=128*1024*1024,_OVER)

class _Study:
    def __init__(self,text):
        _require(isinstance(text,str) and 0<len(text.encode('utf8'))<=12*1024**2 and '\0' not in text)
        _require(not _HOUR.search(text),_BOUND)
        _require(not scan_dependencies(text),
                 '请先整理为无外部读写的工程。 / Use a self-contained model without external files.')
        self.text=text
        self.slots=_slots(text)
        _require('TEMPDIR' not in self.slots,'请移除自定临时目录。 / Remove the custom TEMPDIR setting.')
        self.rows=rows=defaultdict(list,{k:[words for words,_ in seq]for k,seq in rain._rows(text).items()})
        _require(_canonical(rows),'请使用标准降雨、模拟和边界区段名。 / Use standard rainfall, model and boundary section names.')
        self.flow,self.start,self.end,self.step=rain._timeframe(rows)
        self.span=int((self.end-self.start).total_seconds())
        self.opts=opts={v[0].upper():v[1]for v in rows['OPTIONS']}
        _require(set(self.slots)==set(opts))
        for key in ('START_TIME','REPORT_START_TIME','END_TIME'):
            _require(rain._seconds(opts.get(key,'0:00'))<86400,
                     '起止时间请用当天 00 至 23 时。 / Use times within the specified calendar day.')
        self.profile=None
        self.unavailable=None

    def _profile(self):
        if self.unavailable:raise ValueError(self.unavailable)
        if self.profile is not None:return self.profile
        try:
            _require(not _CREDIT.search(self.text),
                '逐时格点原始时段带来源标记，保留原雨。 / Preserve the attributed hourly grid window.')
            p=rain.inspect(self.text)
            _require(not _SITE.search(self.text) or 'site_window' in p,
                '场地雨量窗口登记已失效，请重新核验 CSV。 / Recheck the source CSV and its rain-window record.')
            _require(not any(r[0].upper().startswith('RAIN') and r[0].upper()!='RAIN'
                             for r in self.rows['ADJUSTMENTS']),
                '请先核查降雨修正。 / Review rainfall adjustments first.')
            self.profile=p
            return p
        except ValueError as exc:
            self.unavailable=str(exc)if ' / 'in str(exc)else _INVALID
            raise ValueError(self.unavailable)from None

    def fine(self):
        """Only change the reporting interval. Retain every old sampling position."""
        _require(not any(r[0].upper().startswith('AVERAG')and r[1].upper()!='NO'for r in self.rows['REPORT']),
                 '请先改用瞬时报告。 / Use instantaneous reports first.')
        gauges={r[0].casefold():r for r in self.rows['RAINGAGES']}
        used={r[1].casefold()for r in self.rows['SUBCATCHMENTS']}
        _require(used and used<=gauges.keys()and len(gauges)==len(self.rows['RAINGAGES']),
                 '请核对分区所用雨量计。 / Check assigned rain gages.')
        for name in used:
            g=gauges[name]
            _require(len(g)==6 and g[4].upper()=='TIMESERIES'and
                     0<self.step<=rain._seconds(g[2],True)<86400,
                     '需逐日以下的内嵌降雨，原报告步不能长于雨量间隔。 / Use embedded subdaily rain with no coarser original reports.')
        raw=self.opts.get('ROUTING_STEP')
        _require(raw,'请明确设置 ROUTING_STEP。 / Specify ROUTING_STEP.')
        route=rain._seconds(raw)if ':'in raw else rain._number(raw)
        _require(0<route<self.step,'汇流步已不小于报告步。 / Routing step is not shorter than the report step.')
        lower=max(5,math.ceil(route))
        step=next((k for k in range(lower,self.step//2+1)if self.step%k==0),None)
        _require(step is not None,
                 '无可对齐的更短报告步，最小为 5 秒且不短于汇流步。 / No aligned finer step of at least 5 s and no shorter than routing.')
        _limit(self.rows,self.span,step)
        return step

    def describe(self,code):
        if code=='fine':
            step=self.fine()
            return step,f'只把报告步从 {self.step} 秒缩到 {step} 秒，不改汇流步。 / Reports every {step} s instead of {self.step} s. Routing step unchanged.'
        p=self._profile()
        if code in ('tail6','tail24'):
            hours=int(code[4:])
            end=rain._advance(self.end,hours*3600)
            if 'site_window' in p:
                _require(p['site_window']['tail']+hours<=48 and end.year<=2099,
                         '延长后超出场地 CSV 的 48 小时尾段或日期上限。 / Site CSV tail would exceed 48 hours or its calendar limit.')
            _limit(self.rows,self.span+hours*3600,self.step)
            return end,(f'原结束后延长 {hours} 小时，无新增雨，仍可能有其他进水。 / '
                        f'Add {hours} h after the original end. Other inflows may continue without extra rain.')
        if code in ('front','back'):
            values=sorted(p['values'],reverse=code=='front')
            _require(values!=p['values'],'与原雨型重复。 / This ordering duplicates the original rain.')
            msg=('各段从强到弱，总雨量不变。 / Descending intensities, same total depth.' if code=='front'else
                 '各段从弱到强，总雨量不变。 / Ascending intensities, same total depth.')
            return values,msg
        _require(code=='plus20',_BAD_CODE)
        values=[rain._number(v*1.2)for v in p['values']]
        return values,'各段雨量乘 1.20，历时不变。 / Multiply every interval by 1.20 without changing its duration.'

    def build(self,code):
        data,_=self.describe(code)
        if code=='fine':
            result=_replace(self.text,self.slots,{'REPORT_STEP':_clock(data)})
            _require(_Study(result).step==data,_SERIES)
            return result
        p=self._profile()
        if code in ('tail6','tail24'):
            target=data
            changes={}
            if target.date()!=self.end.date():changes['END_DATE']=target.strftime('%m/%d/%Y')
            if target.time()!=self.end.time():changes['END_TIME']=target.strftime('%H:%M:%S')
            result=_replace(self.text,self.slots,changes)
            extra=int(code[4:])
            if 'site_window' in p:result=_site_tail(result,p,extra)
            q=rain.inspect(result)
            _require(all(q[k]==p[k]for k in ('start','end','values','step_s','sim_start','rain_mm','report_step_s'))
                     and q['sim_end']==target.isoformat() and q['dry_tail_s']==p['dry_tail_s']+3600*extra and
                     ('site_window'not in p or q.get('site_window')==dict(p['site_window'],tail=p['site_window']['tail']+extra)),_SERIES)
            return result
        if code=='plus20':
            event=rain.build(self.text,[],custom=dict(name='+20%',values=data))[1]
        else:event=rain.build(self.text,[code])[1]
        result=rain.apply(self.text,event)
        q=rain.inspect(result)
        wanted=data[:]
        if 'site_window'not in p:
            while wanted and wanted[-1]==0:wanted.pop()
        _require(result!=self.text and all(q[k]==p[k]for k in ('start','flow','gage','series','format','step_s','sim_start','sim_end','report_step_s')) and
                 ('site_window' not in p or q.get('site_window')==dict(p['site_window'],variant=True)) and
                 q['dry_tail_s']==event['dry_tail_s'] and len(q['values'])==len(wanted) and
                 all(math.isclose(a,b,rel_tol=1.e-12)for a,b in zip(q['values'],wanted)) and
                 math.isclose(q['rain_mm'],p['rain_mm']*(1.2 if code=='plus20' else 1.),rel_tol=1.e-12),_SERIES)
        return result

def _reason(exc):
    return str(exc)if isinstance(exc,ValueError)and ' / 'in str(exc)else _INVALID

def catalog(text:str)->list[dict]:
    """Describe independent cases even if one alteration is unavailable."""
    out=[dict(code='original',available=True,reason=_ORIGINAL)]
    try:job=_Study(text)
    except (ValueError,*_UNSAFE)as exc:
        return out+[dict(code=c,available=False,reason=_reason(exc))for c in CODES[1:]]
    for code in CODES[1:]:
        try:_,reason=job.describe(code)
        except (ValueError,*_UNSAFE)as exc:
            out.append(dict(code=code,available=False,reason=_reason(exc)))
        else:out.append(dict(code=code,available=True,reason=reason))
    return out

def apply(text:str,code:str)->str:
    """Produce the one requested derivative. The original path is byte-preserving."""
    _require(isinstance(text,str))
    _require(isinstance(code,str)and code in CODES,_BAD_CODE)
    if code=='original':return text
    try:return _Study(text).build(code)
    except (ValueError,*_UNSAFE)as exc:raise ValueError(_reason(exc))from None
