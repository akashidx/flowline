"""Validate the hourly event against the local archive before attaching its label."""
import csv,datetime as dt, math,re,sqlite3
from boards import _header,INK,CORAL,MOSS,SEA,FADE,SOFT,PAPER,WHITE
from atlas import fmt
import rain25
ID='11-Event'
ZERO=dt.datetime(2025,1,1)
RAMP=['#eeede4','#d7e7d4','#b3d8c3','#7fbfb0','#429a95','#257b7d','#155664']
def title(a):return a.t('小时降雨与分区响应','Hourly rain and catchment response')
def recognize(a):
    """All gauges, dates and values must agree. Edited models can still use standard sheets."""
    if '; FLOWLINE HOURLY 2025' not in a.source[:512]:return None
    try:
        fields=re.search(r'(?m)^; NASA POWER / MERRA-2 PRECTOTCORR \| ([.0-9]+) E ([.0-9]+) N \| UTC\+08 \| VOLUME 1 hour\s*$',a.source[:500])
        if not fields:return
        gauges=a.rows['RAINGAGES']
        if not gauges or any(len(r)!=6 or [v.upper() for v in r[1:5]]!=['VOLUME','1:00','1.0','TIMESERIES'] for r in gauges):return
        ids={r[5].upper() for r in gauges}
        if len(ids)!=1 or not next(iter(ids)).startswith('MERRA25'):return
        if any(a.rows[k] for k in ('ADJUSTMENTS','FILES','TEMPERATURE','SNOWPACKS')) or a.u.get('IGNORE_RAINFALL','NO').upper()=='YES':return
        def clock(field):
            return dt.datetime.strptime(a.u[field+'_DATE']+' '+a.u[field+'_TIME'],'%m/%d/%Y %H:%M:%S')
        start,end=clock('START'),clock('END')
        if clock('REPORT_START')!=start or start>=end or any(t.minute or t.second for t in (start,end)):return
        i,j=[int((t-ZERO).total_seconds()/3600) for t in (start,end)]
        if not 0<=i<j<=8760:return
        lon,lat=map(float,fields.groups())
        # Adjacent grid cells can have identical records over dry intervals.
        point=re.search(r'(?m)^; Requested WGS84 lon=(\S+) lat=(\S+) \| Grid annual (.+)$',a.source[:512])
        if not point:return
        q=rain25.lookup(float(point[2]),float(point[1]))
        if q['lat']!=lat or q['lon']!=lon:return
        annual=f"{q['total']:.4f} mm" if q.get('total') is not None else 'missing'
        if point[3].strip()!=annual:return
        interval=f"; Interval [{start.isoformat(timespec='minutes')}, {end.isoformat(timespec='minutes')})"
        if interval not in a.source[:420]:return
        steps=[r for r in a.rows['TIMESERIES'] if r[0].upper() in ids]
        vals=q['values'][i:j]
        if len(steps)!=len(vals)+1 or any(v is None for v in vals):return
        if interval+f" | {math.fsum(vals):.4f} mm" not in a.source[:420]:return
        for offset,(r,depth) in enumerate(zip(steps,vals+[0.0])):
            when=start+dt.timedelta(hours=offset)
            if len(r)!=4 or r[1:3]!=[when.strftime('%m/%d/%Y'),when.strftime('%H:%M')]:return
            if not math.isclose(float(r[3])*(1 if a.si else 25.4),depth,abs_tol=1.e-8):return
        return dict(source=q,start=start,end=end,values=vals,first=i,last=j)
    except (KeyError,TypeError,IndexError,ValueError,OSError,OverflowError,sqlite3.Error):
        return None

def _peak(s):
    k=max(range(len(s)),key=lambda n:s[n])
    return k if s[k]>0 else None

def _number(v):
    return f'{v:.4g}' if v and abs(v)<1 else fmt(v,2)

def measure(a):
    if not a.hourly or not a.hydro:return
    src=a.hourly;start=src['start'];end=src['end'];step=a.out.meta['step']
    first=dt.datetime.fromisoformat(a.out.meta['start'])
    offset=(first-start).total_seconds()
    if step<=0 or not 0<=offset<=step+1 or first+dt.timedelta(seconds=(len(a.hydro)-1)*step)>end+dt.timedelta(seconds=1):return
    def series(xs):return len(xs)==len(a.hydro) and all(v is not None and math.isfinite(v) for v in xs)
    if not series(a.hydro):return
    out=a.out.series('sys','System',11)
    units=a.out.meta['ids']['sub']
    peaks=next((row[4] for row in a.themes if row[0]=='04-Runoff'),{})
    top=sorted((v for v in units if v in peaks),key=lambda k:-peaks[k])[:12]
    rows=[]
    for k in top:
        values=a.out.series('sub',k,4)
        if series(values):rows.append((k,values,_peak(values)))
    if not rows:return
    return dict(rows=rows,n=len(units),out=out if series(out) and a.has_outfall else None,
                step=step,offset=offset,first=first)

def save(a,folder):
    import storm25
    src=a.hourly;m=a.event
    csv_data=storm25.table(src['source'],dict(start=src['first'],end=src['last']))
    (folder/'Hourly2025.csv').write_text(csv_data,encoding='utf-8-sig',newline='')
    with (folder/'Response.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['id','peak_'+a.flow,'first_peak_UTC+8','value_at_system_runoff_peak_'+a.flow,'notes'])
        index=_peak(a.hydro)
        for k,s,pos in m['rows']:
            stamp=m['first']+dt.timedelta(seconds=m['step']*pos) if pos is not None else None
            key="'"+k if k.startswith(('=','@','-','+')) else k
            w.writerow([key,max(s),stamp.isoformat() if stamp else '',s[index] if index is not None else '','sampled surface runoff'])
    return ['Hourly2025.csv','Response.csv']

def board(a):
    t=a.t;src=a.hourly;m=a.event;q=src['source']
    start=src['start'];end=src['end'];vals=src['values'];n=len(vals)
    stamp=lambda when:when.strftime('%m/%d %H:%M')
    clock=lambda k:m['first']+dt.timedelta(seconds=m['step']*k)
    name=t('一场雨的时间线','RAIN IN TIME') if n<=168 else t('降雨与场地响应','RAIN & RESPONSE')
    period=f"2025   /   {stamp(start)}   –   {stamp(end)}" if end.year==2025 else f"{start:%Y/%m/%d %H:%M}  –  {end:%Y/%m/%d %H:%M}"
    p=_header(a,name,t('逐小时降雨量与模拟径流    /    HOURLY RAINFALL   +   RUNOFF','HOURLY RAINFALL   +   SIMULATED RUNOFF'),[period,f"{q['lon']:g}° E     {q['lat']:g}° N      /      UTC+08"],'11')
    left,right=148,1190;w=right-left
    x=lambda k:left+w*(m['offset']+k*m['step'])/(3600*n)
    xr=lambda i:left+w*i/n
    peak=_peak(a.hydro);pr=_peak(vals);out=m['out']
    p.line([(1225,204),(1225,1109)],SOFT,1.)
    p.text(57,231,t('01     降雨与响应','01     HYETOGRAPH & RESPONSE'),20,INK,True)
    p.text(right,230,t('纵轴向下为小时雨量，向上为报告时刻流量','Hourly depth below baseline   /   Saved flow above baseline'),14,FADE,False,'end',limit=688)
    for j in range(7):
        xx=xr(j*n/6)
        p.line([(xx,265),(xx,631)],SOFT,.86,g=2)
        tm=start+(end-start)*j/6
        p.text(xx,657,stamp(tm),13,INK,False,'middle')
    rain_ceiling=max(vals) or 1
    bottom=622
    flow_top=max(0,max(a.hydro),max(out) if out else 0) or 1
    flow_floor=min(0,min(a.hydro),min(out) if out else 0)
    yf=lambda v:bottom-193*(v-flow_floor)/(flow_top-flow_floor)
    empty_flow=all(z==0 for z in a.hydro) and not any(out or [])
    if pr is None:
        p.text((left+right)/2,333,t('所选时段没有降水','No rain during this interval'),19,FADE,True,'middle')
    if empty_flow:
        p.text((left+right)/2,535,t('报告时刻流量均为零','Zero flow at all saved times'),19,FADE,True,'middle')
    ticks=[(265,0),(yf(0),0)]
    if pr is not None:ticks.extend([(323,rain_ceiling/2),(381,rain_ceiling)])
    if not empty_flow:
        ticks.extend([(yf(flow_top),flow_top),(yf(flow_top/2),flow_top/2)])
        if yf(flow_floor)-yf(0)>18:ticks.append((yf(flow_floor),flow_floor))
    for y,v in ticks:
        p.line([(left,y),(right,y)],SOFT,.87,g=2)
        p.text(left-13,y+4,_number(v),13,FADE,False,'end',limit=79)
    p.text(57,251,'mm',14,INK,True)
    p.text(57,414,a.flow,14,INK,True,limit=74)
    stride=max(1,math.ceil(n/320))
    p.review_cells={};p.review_stride=stride
    # A grouped bar marks one maximum. Only single-hour bars can be hit as individual values.
    if stride==1:
        for i,v in enumerate(vals):
            p.review_cells[(start+dt.timedelta(hours=i)).strftime('%Y-%m-%d %H:%M')]=(xr(i),265,w/n,116)
    for i in range(0,n,stride):
        portion=vals[i:i+stride];dx=xr(i+len(portion))-xr(i)
        if max(portion)>0:
            p.r(xr(i)+dx*.065,265,dx*.87,116*max(portion)/rain_ceiling,CORAL if pr is not None and i<=pr<i+stride else '#629a91',g=3)
    def path(s):
        points=[];size=max(1,math.ceil(len(s)/610))
        for i in range(0,len(s),size):
            ix=range(i,min(len(s),i+size))
            for k in sorted({i,ix.stop-1,min(ix,key=s.__getitem__),max(ix,key=s.__getitem__)}):
                points.append((x(k),yf(s[k])))
        return points
    shape=path(a.hydro)
    p.poly([(x(0),yf(0)),*shape,(x(len(a.hydro)-1),yf(0))],'#cde1d2',g=3)
    p.line(shape,SEA,3.1,g=4)
    if out:p.line(path(out),CORAL,2.1,g=4)
    if peak is not None:
        p.line([(x(peak),409),(x(peak),bottom)],SEA,1,g=4)
        p.circle(x(peak),yf(a.hydro[peak]),5.4,SEA,WHITE,1.5,g=5)
    p.text(57,698,t('02     分区径流时序','02     CATCHMENT RUNOFF'),20,INK,True)
    rows=m['rows']
    p.text(461,698,t('同一时间轴    /    颜色按各区自身峰值归一化','Same timeline   /   Each row relative to its own maximum'),14,FADE,limit=520)
    p.text(right,698,f"{len(rows)} / {m['n']}   ·   "+t('按峰值','BY PEAK'),14,INK,True,'end')
    h=min(52,324/len(rows));top=727
    stride_s=max(1,math.ceil(len(a.hydro)/226))
    for j,(zone,run,pk) in enumerate(rows):
        y=top+h*j;high=max(run)
        p.text(57,y+h/2+4,zone,14,INK,True,limit=83)
        strips=[]
        for i in range(0,len(run),stride_s):
            portion=run[i:i+stride_s]
            idx=math.ceil(6*max(0,max(portion))/high) if high>0 else 0
            a0=max(left,x(i)-w*m['step']/n/3600)
            a1=min(x(i+len(portion)-1),right)
            if strips and strips[-1][2]==idx:strips[-1][1]=a1
            else:strips.append([a0,a1,idx])
        for a0,a1,idx in strips:
            p.r(a0,y,max(.01,a1-a0+.12),h-3,RAMP[min(6,idx)],g=3)
        if pk is not None:p.circle(x(pk),y+h/2-1,3.6,WHITE,INK,1.3,g=4)
    if peak is not None:p.line([(x(peak),top-6),(x(peak),top+h*len(rows)+4)],CORAL,1.7,g=5)
    if any(pk is not None for _,_,pk in rows):
        for j,c in enumerate(RAMP):p.r(148+j*30,1073,30,9,c)
        p.text(148,1104,'0',12,FADE);p.text(358,1104,'100%',12,FADE,False,'end')
        p.text(390,1084,t('白点为各区首次峰值，橙线为系统径流首次峰值。','White   /   first local peak         Orange   /   first system runoff peak'),14,INK,True,limit=799)
    else:
        p.text(390,1084,t('各区均无正向径流，未标记峰时。','No positive runoff recorded. No peak times marked.'),14,INK,True,limit=799)
    p.text(390,1107,t('每柱取段内最大值','Maximum within each bin')+f"    ·    "+t('降雨','Rain')+f"  {stride} h     /     "+t('径流色带','Runoff')+f"  {stride_s*m['step']} s",13,FADE,limit=794)
    _metrics(a,p,m,src,stamp,clock,peak,pr)
    return p



def _metrics(a,p,m,src,stamp,clock,peak,pr):
    t=a.t;vals=src['values'];n=len(vals);start=src['start'];q=src['source']
    l,r=1261,1620
    hour=lambda k:start+dt.timedelta(hours=k)
    p.text(l,233,t('选段降雨','PRECIPITATION'),18,INK,True)
    p.text(l,302,_number(math.fsum(vals)),54,INK,True,limit=260)
    p.text(r,296,'mm',20,SEA,True,'end')
    p.text(l,340,t('最大 1 小时','WETTEST HOUR'),15,FADE)
    p.text(r,340,fmt(max(vals),4)+' mm',17,CORAL,True,'end',limit=176)
    p.text(l,369,t('雨峰小时起点','HOUR START'),15,FADE)
    p.text(r,369,stamp(hour(pr)) if pr is not None else '—',16,INK,True,'end')
    p.line([(l,397),(r,397)],SOFT)
    for j,(k,curve,c) in enumerate([(t('地表径流','SURFACE RUNOFF'),a.hydro,SEA),(t('排口出流','OUTFALL DISCHARGE'),m['out'],CORAL)]):
        y=431+124*j
        p.line([(l,y-5),(l+27,y-5)],c,4.2)
        p.text(l+38,y,k,15,INK,True)
        if curve:
            ix=_peak(curve)
            p.text(l,y+46,_number(max(curve)),37,c,True,limit=270)
            p.text(r,y+44,a.flow,16,INK,True,'end')
            p.text(l,y+73,t('首次峰值','FIRST PEAK')+'   /   '+(stamp(clock(ix)) if ix is not None else '—'),14,FADE)
        else:
            p.text(l,y+44,t('无排口序列','No outfall series'),16,FADE)
    p.line([(l,675),(r,675)],INK,1.2)
    p.text(l,711,t('读图核对','READING THE PLOT'),18,INK,True)
    p.text(l,747,t('小时数','Input hours'),14,FADE)
    p.text(r,747,str(n),16,INK,True,'end')
    p.text(l,776,t('报告间隔','Report step'),14,FADE)
    p.text(r,776,str(m['step'])+' s',16,INK,True,'end')
    p.text(l,805,t('全年格点降雨','Annual grid rainfall'),14,FADE)
    p.text(r,805,fmt(q['total'],2)+' mm',16,INK,True,'end')
    p.text(l,834,t('占全年比例','Share of year'),14,FADE)
    frac=100*math.fsum(vals)/q['total'] if q.get('total') else None
    p.text(r,834,_number(frac)+'%' if frac is not None else '—',16,INK,True,'end')
    if q.get('total') and not q.get('missing'):
        monthly=[]
        for j in range(1,13):
            begin=(dt.datetime(2025,j,1)-ZERO).days*24
            stop=(dt.datetime(2025,j+1,1)-ZERO).days*24 if j<12 else 8760
            monthly.append(math.fsum(q['values'][begin:stop]))
        for j,mm in enumerate(monthly):
            xx=l+j*30;height=93*mm/max(monthly)
            c=CORAL if start.month<=j+1<=(src['end']-dt.timedelta(seconds=1)).month else '#8ab4a6'
            p.r(xx,954-height,25,height,c)
            p.text(xx+12,973,str(j+1),11,INK,False,'middle')
        p.text(l,997,t('全年月量    /    橙色标注选段所在月','Monthly totals   /   selected months in orange'),13,FADE,limit=359)
    note=[t('统一施加单个格点的再分析降水。','A single reanalysis cell drives all gauges.'),
          t('每柱为一小时累计量或分段最大值。','Bars show hourly depths or bin maxima.'),
          t('报告时间步更细，降雨精度仍为小时级。','Subhourly outputs use hourly forcing.'),
          t('不能据此判断设计重现期或实际淹水深度。','No recurrence interval or inundation depth.')]
    if peak==len(a.hydro)-1:note[2]=t('径流峰在最后时刻，建议延长退水时段。','Peak at final sample. Extend the tail.')
    for j,label in enumerate(note):p.text(l,1034+j*24,label,14,CORAL if j==3 or j==2 and peak==len(a.hydro)-1 else INK,j==3,limit=362)

