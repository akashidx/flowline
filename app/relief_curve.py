"""A3 runoff chart for Flowline's intake sheet. Input series are [OUT index, L/s].

Coordinates use sheet.Sheet's 1680 x 1188 grid, inside the requested
300 dpi window (3000,1880)..(4770,2825). Only groups 06 and 07 are used.
"""
from __future__ import annotations
import datetime as dt
import math
from change_plate import _width


PAPER = '#f9f8f2'
INK, MUTED, RULE = '#183f40', '#4c6769', '#cbd7d1'
DIRECT, TRIAL, ORIGINAL = '#6a7c7d', '#007865', '#305b87'
PLUS, MINUS = '#b14d28', '#007865'
LEFT, RIGHT = 1082, 1600
ORDER = ('direct','trial','original')


def _check(ok, reason):
    if not ok:
        raise ValueError('无法绘制接水过程图 / Intake graph: ' + reason)


def _number(n):
    return type(n) in (int,float) and math.isfinite(n)


def _prepare(doc):
    step = doc.get('step_s')
    _check(_number(step) and 1<=step<=86400 and step==int(step), 'invalid report interval')
    step = int(step)
    rows = doc.get('runs') or []
    _check(len(rows)==3 and [r.get('key') for r in rows]==list(ORDER),
           'expected direct, trial and original runs, in order')
    clocks, runs, peaks = set(), [], []
    for row in rows:
        series = row.get('series')
        _check(isinstance(series,(list,tuple)) and len(series)>0, 'missing saved samples')
        prev = -1
        values = {}
        for pair in series:
            _check(isinstance(pair,(list,tuple)) and len(pair)==2, 'expected [index, L/s]')
            i,q = pair
            _check(type(i) is int and prev<i<=2147483647, 'invalid or unordered sample index')
            _check(_number(q) and 0<=q<1e36, 'invalid runoff')
            prev = i
            values[i] = float(q)
        # scenario._metrics uses the first saved occurrence of a tied maximum.
        # plan_session.lines retains that sample, even in a thinned export.
        idx = max(values,key=values.get)
        peak = values[idx]
        stated = row.get('peak_lps',peak)
        _check(_number(stated) and math.isclose(stated,peak,rel_tol=1.e-7,abs_tol=1.e-10),
               'reported maximum does not match the curve')
        if row.get('peak_at') and peak>0:
            try:
                clocks.add(dt.datetime.fromisoformat(row['peak_at'])-dt.timedelta(seconds=idx*step))
            except (ValueError,TypeError,OverflowError):
                raise ValueError('请检查峰值时刻 / Invalid peak timestamp') from None
        pct = row.get('pct')
        _check(pct is None or (_number(pct) and 0<=pct<=100), 'invalid routed share')
        peaks.append((idx,peak,pct))
        runs.append(values)
    _check(len(clocks)<=1, 'runs have different reporting clocks')
    first = next(iter(clocks),None)
    last = max(max(r) for r in runs)
    # Independent extrema selection may yield different indices. Never subtract
    # array positions or estimate one run from its neighbours.
    trial, original = runs[1:]
    diff = {k:q-original[k] for k,q in trial.items() if k in original}
    thin = any(len(s)!=last+1 for s in runs)
    return step, first, last, runs, peaks, diff, thin


def _num(v,digits=3,sign=False):
    if v==0:return '0'
    prefix = '+' if v>0 and sign else '−' if v<0 else ''
    a = abs(v)
    text = format(a,',.'+str(digits)+'f').rstrip('0').rstrip('.') if digits else format(a,',.0f')
    if a<.5*10**(-digits) or len(text)>10:
        text = f'{a:.3g}'
    return prefix+text


def _scale(value):
    if value==0:return 1.
    exp = 10.**math.floor(math.log10(value))
    return next(n*exp for n in (1,1.2,1.4,1.6,1.8,2,2.4,2.8,3,3.5,4,4.5,5,6,7,8,9,10)
                if n*exp>=value)


def _axis(v,sign=False):
    if not v:return '0'
    precision = max(0,2-math.floor(math.log10(abs(v))))
    text = _num(v,min(precision,7),sign)
    if _width(text,12,False)>58:
        text = ('+' if v>0 and sign else '−' if v<0 else '')+format(abs(v),'.3g')
    return text


def draw(c,doc,en=False):
    """Append the chart to a sheet.Sheet. All three input curves use one scale."""
    step, first, last, runs, peaks, diff, thin = _prepare(doc)
    tr = lambda cn,us:us if en else cn
    X = lambda i:LEFT+(RIGHT-LEFT)*i/last if last else (RIGHT+LEFT)/2
    def line(x,y,x2,y2,color=RULE,stroke=.8):
        c.line([(x,y),(x2,y2)],color,stroke,6)
    def text(x,y,s,size=13.4,color=INK,bold=False,anchor='start',limit=0):
        # All four output renderers must position the same label, including spaces.
        s=' '.join(s.split())
        if limit:
            size = min(size,math.floor(100*size*(limit-1)/_width(s,size,bold))/100)
        _check(size>=10.5,'label too long')
        c.text(x,y,s,size,color,bold,anchor,7)

    # A missing peak timestamp (for instance zero runoff) never implies midnight.
    # Clock labels are used only within a single day. Otherwise measure from
    # report index 0, not the start of the simulation.
    clock = first is not None and first.hour*3600+first.minute*60+first.second+last*step<86400
    seconds = step%60!=0 or (clock and first.second!=0)
    unit = 'min' if step%60==0 else 's'
    factor = 60 if unit=='min' else 1
    def when(i):
        if clock:
            return (first+dt.timedelta(seconds=i*step)).strftime('%H:%M:%S' if seconds else '%H:%M')
        return str(i*step//factor)
    def at(i):
        return when(i) if clock else when(i)+' '+unit
    interval = f'{step//factor} {unit}'
    # The host allocates this rectangle. Leave the outside margins transparent.
    c.r(1018,639,595,315,PAPER,g=6)
    text(1021,660,tr('全场地表径流','Site runoff')+'   /   L/s',18.4,INK,True)
    text(1608,659,tr(f'{interval} 保存一次   ·   峰值取保存点，不插值',
                     f'{interval} step   ·   saved peaks, no interpolation'),13.5,MUTED,False,'end',387)
    colors = [DIRECT,TRIAL,ORIGINAL]
    def mark(k,x,y,r):
        if k==0:c.circle(x,y,r,colors[k],PAPER,.7,6)
        elif k==1:c.poly([(x-r,y),(x,y-r),(x+r,y),(x,y+r)],colors[k],PAPER,.65,6)
        else:c.r(x-r,y-r,2*r,2*r,colors[k],PAPER,.7,6)
    names = [tr('仅直雨','Direct rain'),tr('本次试算','Trial'),tr('原选案','Original')]
    for k,(idx,peak,pct) in enumerate(peaks):
        x = 1022+198*k
        mark(k,x+6,683,5.15)
        text(x+18,688,names[k],14.6,colors[k],True)
        if pct is not None:
            text(x+184,688,_num(pct)+'%',13.5,colors[k],False,'end',82)
        label = tr('峰值  ','Peak  ')+_num(peak)
        if peak:
            label += '   ·   '+at(idx)
            if _width(label,10.6,False)>185:label=_num(peak)+' · '+at(idx)
        text(x,708,label,13.35,INK,False,'start',187)

    # One scale. Paths never cross a gap left by independent thinning.
    high = _scale(max(q for i,q,pct in peaks))
    Y = lambda v:803-77*v/high
    for v in (0,high/2,high):
        y = Y(v)
        line(LEFT,y,RIGHT,y)
        text(1072,y+4.5,_axis(v),12.6,MUTED,False,'end',54)
    ticks = sorted(set(round(i*last/4) for i in range(5)))
    for i in ticks:
        line(X(i),726,X(i),803,'#dce4db',.63)
    # The broad under-strokes leave all colours visible on coincident paths.
    # Stagger symbols at actual sample positions, without moving a trace.
    for k in (0,2,1):
        pts = []
        prev = None
        for i,v in runs[k].items():
            if prev is not None and i!=prev+1:
                if len(pts)>1:c.line(pts,colors[k],(3.9,1.53,2.68)[k],6)
                pts=[]
            pts.append((X(i),Y(v)))
            prev=i
        if len(pts)>1:c.line(pts,colors[k],(3.9,1.53,2.68)[k],6)
    for k in (0,2,1):
        arr = runs[k]
        spacing = max(1,round((last+1)/15))
        for j,(i,v) in enumerate(arr.items()):
            single = i-1 not in arr and i+1 not in arr
            if single or (j%spacing==0 and (j//spacing)%3==k) or i==peaks[k][0]:
                radius = (3.9,2.6,3.1)[k] if not single or len(arr)<=55 else (1.7,1.2,1.45)[k]
                mark(k,X(i),Y(v),radius)

    text(1021,833,tr('同刻差值   本次 − 原案','Same time   Trial − original')+'   /   L/s',
         14.4,INK,True,'start',246)
    if diff:
        low = min(diff,key=diff.get)
        top = max(diff,key=diff.get)
        def change(i):
            prefix=tr('最高 ','Max ') if diff[i]>0 else tr('最低 ','Min ')
            value=_num(diff[i],sign=True)+' · '+at(i)
            return prefix+value if _width(prefix+value,10.8,True)<=154 else value
        if diff[top]>0:
            text(1431,833,change(top),13.3,PLUS,True,'end',156)
        if diff[low]<0:
            text(1608,833,change(low),13.3,MINUS,True,'end',166)
        if diff[low]==diff[top]==0:
            text(1608,833,tr('所有匹配点差值为 0','All paired differences are zero'),13.3,MUTED,True,'end')
    else:
        text(1608,833,tr('无同步保存点，无法比较','No matching times to compare'),13.3,MUTED,True,'end')

    mid, half = 876,26
    high = _scale(max(map(abs,diff.values()),default=0))
    c.r(LEFT,mid-half,RIGHT-LEFT,half,'#f5e9df',g=6)
    c.r(LEFT,mid,RIGHT-LEFT,half,'#e3efe8',g=6)
    for v in (high,0,-high):
        text(1072,mid-half*v/high+4.6,_axis(v,True),12.3,MUTED,False,'end',54)
    for i in ticks:
        line(X(i),mid-half,X(i),mid+half,'#d9ded6',.64)
        label = when(i)
        anchor = 'end' if i==last and last else 'start' if not i and last else 'middle'
        text(X(i),921,label,13,MUTED,False,anchor,103)
    line(LEFT,mid,RIGHT,mid,'#8fa7a0',.93)
    # At most one positive and one negative extreme per horizontal screen
    # column on a dense export. All numeric annotations use unbinned matches.
    bars={}
    for i,v in diff.items():
        key = round(X(i)*2), v>0
        if key not in bars or abs(v)>abs(bars[key][1]):bars[key]=(i,v)
    w = min(8,max(.58,(RIGHT-LEFT)*.69/max(last,1)))
    for i,v in bars.values():
        x = X(i)
        if not v:
            c.circle(x,mid,min(1.7,w*.42),MUTED,g=6)
        else:
            y = mid-half*v/high
            c.r(x-w/2,min(mid,y),w,abs(y-mid),PLUS if v>0 else MINUS,g=6)
    if clock:
        origin=first.strftime('%Y-%m-%d')
    else:
        origin=tr('距首个保存点','From first sample')+' / '+unit
    paired=tr(f'同步 {len(diff)} 点',f'{len(diff)} paired')
    note=tr('曲线抽样，缺口不补','Thinned, gaps omitted') if thin else tr('正值表示本次径流更大','Positive = more runoff in trial')
    if not thin and not any(diff.values()):
        note=tr('两案在保存点的径流相同','Trial and original match at saved times')
    text(1021,947,origin+'    ·    '+paired+'    ·    '+note,13.35,MUTED,False,'start',585)
