"""Paired runoff hydrographs on a common reporting clock. No hydrology is inferred from artwork."""
from __future__ import annotations
from collections import OrderedDict
from datetime import datetime,timedelta
from pathlib import Path
import math

from change_plate import (_Plate,_rows,_width,_clean,_pad,_hits,_cross,_cut,
    GREEN,ORANGE,INK,FADE,PAPER,WHITE,MINT,RULE,SOFT,DPI)
from sheet import pdf_book
from native_psd import save_editable_psd

BLUE='#234b98'; ICE='#e8eef9'; FILL='#dceddf'; FAINT='#edf1e9'
X0=342;X1=1066
UNIT={'LPS':'L/s','CMS':'m³/s','MLD':'ML/d','CFS':'ft³/s','GPM':'gal/min','MGD':'MGD'}


def _pair(data,n):
    if not isinstance(data,(list,tuple)) or len(data)!=2:raise ValueError('需要两条曲线 / A and B series required')
    result=[]
    for seq in data:
        if not isinstance(seq,(list,tuple)) or len(seq)!=n:
            raise ValueError('报告时刻数不一致 / Series length mismatch')
        if not all(isinstance(q,(int,float)) and not isinstance(q,bool) and math.isfinite(q) and q>=0 for q in seq):
            raise ValueError('径流序列含无效值 / Invalid runoff sample')
        imax=max(range(n),key=seq.__getitem__)
        result.append((seq,imax,seq[imax]))
    return result


def _num(x,places=2):
    if x==0:return '0'
    if abs(x)>=1.e7 or abs(x)<10**(-places):return f'{x:.3g}'
    return f'{x:,.{places}f}'


def _pct(a,b):
    if not a:return '—'
    d=(b-a)/a*100
    if not d:return '0%'
    return ('−' if d<0 else '+')+_num(abs(d))+'%'


def _required(payload):
    s=payload.get('series') or {}
    n,step=s.get('n'),s.get('step')
    if type(n)!=int or n<1 or type(step) not in (int,float) or not math.isfinite(step) or step<1 or int(step)!=step:
        raise ValueError('报告时间轴不完整 / Invalid reporting clock')
    start=datetime.fromisoformat(s['start'])
    end=start+timedelta(seconds=(n-1)*step)
    system=_pair(s.get('system'),n)
    bookmark=payload.get('bookmark') or {}
    pin=bookmark.get('id')
    selected=sorted(_rows(payload.get('rows',()),pin),key=lambda z:(z['source']!=pin,-abs(z['area'])))[:3]
    if bookmark and (not selected or selected[0]['source']!=pin or type(bookmark.get('report'))!=int or not 1<=bookmark['report']<=n):
        raise ValueError('所选分区或报告时刻不在图中 / Unknown zone or report time')
    for j,r in enumerate(selected):
        r['num']=f'{j+1:02}'
        r['data']=_pair(s.get('zones',{}).get(r['source']),n)
    return n,int(step),start,end,system,selected


def _axis(n,step,start,end,focus):
    dates=start.date()!=end.date()
    seconds=bool(start.second or step%60)
    short=('%m/%d ' if dates else '')+('%H:%M:%S' if seconds else '%H:%M')
    def stamp(i):
        return (start+timedelta(seconds=i*step)).strftime(short)
    def xx(i):
        return X0+(X1-X0)*(i/(n-1) if n>1 else .5)
    # Always retain the focus. Suppress nearby secondary labels, never displace time samples.
    slots=[]
    for i in dict.fromkeys([focus,0,n-1,*[round((n-1)*v/5)for v in range(1,5)]]):
        x=xx(i)
        text=stamp(i)
        wide=_width(text,14,True)
        align='start' if x-wide/2<X0-10 else 'end' if x+wide/2>X1+10 else 'middle'
        l=x if align=='start' else x-wide if align=='end' else x-wide/2
        if any(a<l+wide+16 and b+16>l for a,b,*_ in slots):continue
        slots.append((l,l+wide,i,x,text,align))
    return stamp,xx,slots


def _indices(seq,focus,peak):
    """Preserve extrema and bin endpoints for long records without moving their timestamps."""
    n=len(seq)
    if n<=1450:return range(n)
    keep={focus,peak}
    width=math.ceil(n/724)
    for i in range(0,n,width):
        span=range(i,min(n,i+width))
        keep.update((i,span[-1],min(span,key=seq.__getitem__),max(span,key=seq.__getitem__)))
    return sorted(keep)


def _ceiling(q):
    if not q:return 1.
    decade=10.**math.floor(math.log10(q))
    return next(v*decade for v in (1,1.2,1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,9,10,12) if v*decade>=q*1.035)


def _tick(z):
    if not z:return '0'
    if z>=1.e6 or z<.001:return f'{z:.3g}'
    return f'{z:,.5f}'.rstrip('0').rstrip('.')


def _mark(p,x,y,which,r=6):
    if which==0:
        p.poly([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],ORANGE,WHITE,1.5,g=5)
    else:
        p.circle(x,y,r,GREEN,WHITE,1.5,g=5)


def _plot(p,key,pair,cap,axis,focus,top,bottom,main=False):
    stamp,xx,slots=axis
    def yy(v):return bottom-(bottom-top)*v/cap
    w=p.words
    steps=4 if main else 2
    for i in range(steps+1):
        q=i*cap/steps
        y=yy(q)
        p.line([(X0,y),(X1,y)],RULE if not i else SOFT,1.15 if not i else .9,2)
        w(X0-14,y+4,_tick(q),13.5,FADE,False,'end',61)
    for _,_,i,x,_,_ in slots:
        if i!=focus:p.line([(x,top),(x,bottom)],SOFT,.9,2)
    pts=[]
    for j,(seq,idx,peak)in enumerate(pair):
        line=[(xx(i),yy(seq[i]))for i in _indices(seq,focus,idx)]
        pts.append(line)
    if len(pts[1])>1:
        p.poly([(X0,bottom),*pts[1],(X1,bottom)],FILL,g=4)
    fx=xx(focus)
    p.r(fx-4.5,top,9,bottom-top,ICE,g=4)
    p.line([(fx,top-3),(fx,bottom+4)],BLUE,1.55,4)
    for j,line in enumerate(pts):
        if len(line)>1:
            p.line(line,ORANGE if j==0 else GREEN,(4.5 if j==0 else 3.1) if main else (3.6 if j==0 else 2.5),4)
    # Coincident peaks use a diamond with a smaller circle inside it.
    overlap=(pair[0][2]>0 and pair[1][2]>0 and
             math.dist((xx(pair[0][1]),yy(pair[0][2])),(xx(pair[1][1]),yy(pair[1][2])))<10)
    for j,(seq,i,v) in enumerate(pair):
        if v:_mark(p,xx(i),yy(v),j,((11 if j==0 else 4.5) if overlap else (7.7 if main else 6.2)))
        if focus!=i or not v:
            p.circle(fx,yy(seq[focus]),3.8,WHITE,ORANGE if not j else GREEN,2,5)
    p.samples[key]=dict(focus=focus,at=[r[0][focus]for r in pair],peaks=[r[2]for r in pair],
                        peak_i=[r[1]for r in pair],cap=cap,top=top,bottom=bottom,
                        focus_x=fx,vertices=list(map(len,pts)))


def _timestamps(p,axis,focus,y):
    for l,r,i,x,s,a in axis[2]:
        if i==focus:p.r(l-6,y-16,r-l+12,23,ICE,g=5)
        p.words(x,y,s,14,BLUE if i==focus else FADE,i==focus,a)


def _locate(p,im,rows):
    x,y,w,h=p.photo(im,(1121,274,496,285),3)
    pts={r['num']:(x+r['pos'][0]*w,y+r['pos'][1]*h)for r in rows if r['pos']}
    used=[]
    for label,pt in pts.items():
        if any(math.dist(item['line'][0],pt)<11 for item in p.callouts):continue
        choices=[]
        for d in (27,39,55,77):
            for dx,dy in ((0,-1),(-1,0),(1,0),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)):
                k=d/math.hypot(dx,dy)
                cx,cy=pt[0]+dx*k,pt[1]+dy*k
                if not 1127<cx<1608 or not 286<cy<553:continue
                box=_pad((cx,cy,cx,cy),16)
                line=pt,(cx,cy)
                if any(_hits(box,_pad((*q,*q),7))for q in pts.values()):continue
                if any(_hits(box,b) or _cut(line,b)for b in used):continue
                if any(_cut(obj['line'],box)or _cross(*obj['line'],*line) for obj in p.callouts):continue
                if any(q!=pt and _cut(line,_pad((*q,*q),6))for q in pts.values()):continue
                choices.append((d+(8 if dx*dy else 0),box,line))
        if not choices:continue
        _,box,line=min(choices,key=lambda item:item[0])
        used.append(box)
        p.callouts.append(dict(id=label,box=box,line=line))
        cx,cy=line[1]
        p.line(line,WHITE,4.5,4);p.line(line,INK,1.5,4)
        p.circle(*pt,4.5,INK,WHITE,1.8,5)
        p.circle(cx,cy,14.6,INK,WHITE,1.7,5)
        p.words(cx,cy+5,label,14,WHITE,True,'middle')


def _id(p,name,x,y):
    # Even a 31-character zone name in wide uppercase letters fits without ellipses.
    for lines in (1,2,3):
        step=math.ceil(len(name)/lines)
        parts=[name[i:i+step]for i in range(0,len(name),step)]
        if lines==3 or all(_width(s,13)<=156 for s in parts):break
    for i,s in enumerate(parts):
        p.words(x,y+18*(i-(len(parts)-1)/2),s,24 if lines==1 else 15,INK,True,limit=159)


def _sheet(payload,images,lang):
    n,step,start,end,system,rows=_required(payload)
    bookmark=payload.get('bookmark')
    focus=bookmark['report']-1 if bookmark else system[1][1]
    wet=system[1][2]>0
    axis=_axis(n,step,start,end,focus)
    stamp,xx,_=axis
    unit=_clean(payload.get('flow','LPS'))
    u=UNIT.get(unit,unit)
    zh=lang=='zh'
    def t(zh_text,en_text):return zh_text if zh else en_text
    title=t('径流过程与关键时刻','Runoff timing and peaks')
    p=_Plate(title)
    p.samples={}
    p.groups=OrderedDict(zip(('01 Paper','02 Time grid','03 Revision','04 Hydrographs','05 Markers','06 Rules','07 Type'),p.groups.values()))
    w=p.words
    p.r(0,0,14,1188,INK,g=6)
    p.r(0,0,14,217,BLUE,g=6)
    w(54,45,'F L O W L I N E',14,INK,True)
    p.line([(188,33),(188,46)],RULE,1.4,6)
    w(205,45,'HYDROLOGY   /   TIME SERIES',14,INK,True)
    style='%Y-%m-%d %H:%M:%S' if step%60 or start.second else '%Y-%m-%d %H:%M'
    span=start.strftime(style)+' – '+end.strftime(style if start.date()!=end.date() else style[9:])
    w(1624,45,span+'    /    '+str(step)+' s    ·    '+str(n)+t(' 个报告时刻',' saved samples'),15,INK,True,'end',953)
    p.line([(54,65),(1624,65)],INK,1.6,6)
    w(52,143,title,56,INK,True,limit=875)
    intro=t('沿蓝线对照方案 B 系统达峰时的各区径流，再看各区何时达到自身峰值。','The blue line marks the system peak in B. Compare it with the time of each local peak.')
    if not wet:intro=t('方案 B 全程未产流，蓝线标出首个报告时刻。','No runoff in B. The blue line marks the first saved sample.')
    if bookmark:
        qa,qb=(_num(row[0][focus])for row in system)
        intro=t(f'第 {focus+1} 步　{stamp(focus)}　/　此刻系统径流　A  {qa}　→　B  {qb} {u}',
                f'Report {focus+1}  ·  {stamp(focus)}   /   System runoff   A  {qa}   →   B  {qb} {u}')
    w(55,190,intro,19,FADE,False,limit=894)
    for j,(lab,col) in enumerate((('A',ORANGE),('B',GREEN))):
        y=115+43*j
        p.line([(1001,y),(1058,y)],col,3.8,5)
        _mark(p,1029,y,j,8)
        w(1075,y+7,payload.get('name'+lab)or lab,20,col,True,limit=540)
    p.line([(54,216),(1624,216)],INK,1.4,6)
    p.line([(1100,235),(1100,578)],RULE,1.2,6)
    w(55,258,t('系统径流','System runoff')+'   /   '+u,20,INK,True,limit=234)
    for i,(_,idx,val) in enumerate(system):
        y=312+i*92
        col=ORANGE if i==0 else GREEN
        _mark(p,63,y-5,i,7)
        w(81,y,('A' if not i else 'B')+t(' 峰值',' peak'),16,col,True,limit=75)
        w(252,y,stamp(idx) if val else '—',15,FADE,False,'end',104)
        w(54,y+44,_num(val),36,col,True,limit=203)
    p.line([(54,469),(253,469)],RULE,1.1,6)
    w(54,498,t('系统峰值变化','System peak change'),16,FADE,True,limit=210)
    delta=_pct(system[0][2],system[1][2])
    w(54,543,delta,35,GREEN if system[1][2]<=system[0][2]else ORANGE,True,limit=202)
    w(1121,258,t('所选分区与改造区','Focus and changes') if bookmark else t('变更分区定位','Changed zones'),19,INK,True,limit=256)
    w(1620,258,t('方案 B 轴测','B   /   SITE VIEW'),14,FADE,True,'end',222)
    _locate(p,images[1],rows)
    select=t('按等效铺装变化面积的绝对值选取，最多显示 3 区。','Up to three zones by absolute change in paved area.')
    if bookmark:select=t('01 为所选分区，其余按等效铺装变化面积绝对值排序。','01 is selected. Others ranked by absolute paved area change.')
    if len(p.callouts)<len(rows):
        select=t('部分定位点缺失或过密，按下表编号核对。','Some pins are absent or too close. Use the IDs below.')
    w(1122,577,select,14,FADE,False,limit=500)
    mainceil=_ceiling(max(q[2]for q in system))
    _plot(p,'system',system,mainceil,axis,focus,292,540,True)
    _timestamps(p,axis,focus,568)
    fx=xx(focus)
    tag=t('B 系统峰时','B system peak') if wet else t('首个时刻','First sample')
    if bookmark:tag=t('报告','Report')+f'  #{focus+1}'
    tag+='   '+stamp(focus)
    tw=_width(_clean(tag),16)+28
    tx=min(X1-tw/2,max(X0+tw/2,fx))
    p.r(tx-tw/2,237,tw,33,BLUE,g=5)
    w(tx,260,tag,16,WHITE,True,'middle')
    p.line([(fx,270),(fx,289)],BLUE,1.5,5)
    p.line([(54,599),(1624,599)],INK,1.3,6)
    w(55,631,t('B 峰时与蓝线之差','B peak vs blue line') if bookmark else t('相对 B 系统峰时','Lag vs B system peak'),16,INK,True,limit=209)
    w(X0,631,t('局地径流','Local runoff')+'   /   '+u,16,INK,True,limit=247)
    p.circle(714,625,4,WHITE,BLUE,1.8,5)
    w(729,631,t('蓝线为同一报告时刻','Blue line = same sample time'),15,BLUE,True,limit=343)
    w(1122,631,t('方案','Run'),15,FADE,True,limit=67)
    w(1323,631,stamp(focus)+'   /   '+u,15,BLUE,True,'end',153)
    w(1483,631,t('局地峰值','Local peak')+'   /   '+u,15,INK,True,'end',149)
    w(1622,631,t('峰值时刻','Peak time'),15,INK,True,'end',132)
    if rows:
        p.r(1185,649,146,435,ICE,g=2)
        cap=_ceiling(max(q[2]for row in rows for q in row['data']))
    else:
        w(840,866,t('未检测到不透水率变化','No change in impervious cover'),30,FADE,True,'middle')
    for i,row in enumerate(rows):
        size=453/len(rows)
        y=648+size*i
        mid=y+size/2
        data=row['data']
        local=data[1]
        p.line([(54,y),(1624,y)],RULE,1,2)
        p.r(54,mid-38,39,32,INK,g=5)
        w(73.5,mid-16,row['num'],15,WHITE,True,'middle')
        _id(p,row['id'],104,mid-14)
        seconds=(local[1]-focus)*step
        if not local[2] or not wet:lag=t('无可比峰时','No comparable peak')
        elif not seconds:lag=t('此刻达峰','Peaks now') if bookmark else t('与系统同步','Same as system')
        else:
            divisor,name=(3600,'h')if seconds%3600==0 else (60,'min') if seconds%60==0 else (1,'s')
            d=f'{abs(seconds)//divisor} {name}'
            lag=(('晚 ' if seconds>0 else '早 ')+d) if zh else d+(' later' if seconds>0 else ' earlier')
        w(55,mid+30,lag,18,BLUE if seconds and wet and local[2] else FADE,True,limit=203)
        _plot(p,'zone:'+row['id'],data,cap,axis,focus,y+21,y+size-22)
        for j,(seq,k,val)in enumerate(data):
            cy=mid+(-16 if j==0 else 30)
            colour=ORANGE if not j else GREEN
            _mark(p,1130,cy-6,j,6.5)
            w(1146,cy,'A'if not j else 'B',17,colour,True)
            w(1323,cy,_num(seq[focus]),20,BLUE,True,'end',135)
            w(1483,cy,_num(val),20,colour,True,'end',140)
            w(1622,cy,stamp(k)if val else '—',17,INK,False,'end',128)
    if rows:_timestamps(p,axis,focus,1113)
    p.line([(54,1134),(1624,1134)],INK,1.4,6)
    text=t('峰值取保存时刻，并列时取首次。系统径流直接读取系统输出，各区峰值不能相加。',
           'First saved maximum. System runoff is read directly from SWMM. Local peaks cannot be added.')
    if not system[0][2]:text+=t(' A 峰值为零，变化率不适用。',' A is zero. No relative change is defined.')
    w(55,1164,text,14,FADE,False,limit=1180)
    w(1624,1164,t('报告单位','Report units')+'   /   '+unit+'    ·    A3',14,INK,True,'end',343)
    return p


def render(payload,images,dest,lang='zh'):
    """Write a single A3 sheet in four formats and return its relative filenames."""
    code='en' if str(lang).lower().startswith('en') else 'zh'
    if len(images)!=2 or images[0].size!=images[1].size or not images[1].getbbox():
        raise ValueError('轴测图缺失或未配准 / Expected two aligned site views')
    sheet=_sheet(payload,images,code)
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    paths={ext:dest/f'Flowline-Runoff-{code.upper()}.{ext}'for ext in ('svg','pdf','png','psd')}
    paths['svg'].write_text(sheet.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
    pdf_book(paths['pdf'],[sheet])
    sheet.pixels(DPI).convert('RGB').save(paths['png'],dpi=(DPI,DPI),compress_level=5)
    save_editable_psd(paths['psd'],sheet,DPI)
    return [f.name for f in paths.values()]

