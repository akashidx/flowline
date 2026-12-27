"""Water-budget exhibit for Flowline daily screening models, based on current INP values."""
import datetime as dt,math,re,calendar
from boards import _header,INK,CORAL,MOSS,SEA,FADE,SOFT,PAPER
from atlas import fmt
PALETTE=['#eeede4','#d1e0cf','#abcdbb','#81b8a7','#519588','#237370','#125059']
BINS=[.1,1,5,10,25,50]
ID='10-Rainfall'
def title(a):return a.t('降水历与水量平衡','Rainfall calendar & balance')
def daily(a):
    if '2025 | Daily precipitation | runoff screening only' not in a.source:return None
    try:
        start,end=[dt.datetime.strptime(a.u[k],'%m/%d/%Y').date() for k in ['START_DATE','END_DATE']]
        # The generated daily model relies on VOLUME over a complete 24-hour interval.
        # INTENSITY would silently multiply all supplied depths by 24.
        gauges=a.rows['RAINGAGES']
        if len(gauges)!=1:return []
        g=gauges[0]
        if (len(g)!=6 or g[1].upper()!='VOLUME' or g[2] not in ('24:00','24:00:00') or
                float(g[3])!=1 or g[4].upper()!='TIMESERIES' or g[5].upper()!='P2025'):return []
        if not a.sub or any(s[1].casefold()!=g[0].casefold() for s in a.rows['SUBCATCHMENTS']):return []
        if any(a.rows[k] for k in ('ADJUSTMENTS','FILES','TEMPERATURE','SNOWPACKS')):return []
        if a.u.get('IGNORE_RAINFALL','NO').upper()!='NO' or a.u.get('IGNORE_ROUTING','NO').upper()!='YES':return []
        chm=bool(re.search(r'(?mi)^; Source: CHM_PRE V2[.]1[.]1, ',a.source))
        stamp='20:00' if chm else '00:00'
        allowed=('20:00','20:00:00') if chm else ('00:00:00','00:00','0:00')
        if any(a.u.get(k,'00:00:00') not in allowed for k in ('START_TIME','REPORT_START_TIME','END_TIME')):return []
        if a.u.get('REPORT_START_DATE',a.u['START_DATE'])!=a.u['START_DATE']:return []
        if any(len(row)!=4 or row[2]!=stamp for row in a.rows['TIMESERIES'] if row[0].upper()=='P2025'):return []
        rows=[(dt.datetime.strptime(row[1],'%m/%d/%Y').date(),float(row[3])*(1 if a.si else 25.4)) for row in a.rows['TIMESERIES'] if row[0].upper()=='P2025' and row[2]==stamp]
        if len(rows)!=(end-start).days+1 or rows[-1]!=(end,0.) or len(rows) not in (366,32,31,29):return []
        if chm:
            delta=dt.timedelta(days=1)
            start,end=start+delta,end+delta
            rows=[(d+delta,v) for d,v in rows]
        if start.year!=2025 or start.day!=1 or end.day!=1 or len(rows)==366 and start.month!=1:return []
        if any(d!=start+dt.timedelta(days=i) or v<0 or not math.isfinite(v) for i,(d,v) in enumerate(rows)):return []
        return rows[:-1]
    except (ValueError,KeyError,IndexError,OverflowError):return []
def board(a):
    t=a.t;series=daily(a)
    assert series
    months=len(series)==365
    start=series[0][0];end=series[-1][0]
    mm=sum(x[1] for x in series)
    wet=sum(x[1]>=.1 for x in series)
    peak=max(series,key=lambda x:x[1])
    src=re.search(r'(?mi)^; Source: (NOAA[^\r\n]+)',a.source)
    text=t('当前输入 · 来源备注 ','Current input · Source note ')+src[1] if src else t('当前模型日量','Current daily model')
    chm=a.u.get('START_TIME','').startswith('20:00')
    if chm:
        from chm_view import source_status
        state=source_status(a.source,series)
        mark={True:t('与库中日值一致','daily values match'),False:t('已偏离库中日值','differs from archive'),None:t('来源未核对','unverified source')}[state]
        text=t('源注 CHM_PRE V2.1.1 · 前日 20 时至当日 20 时（北京）','CHM_PRE V2.1.1 · 20:00–20:00 UTC+08')+' · '+mark
    date=start.isoformat()+'   —   '+end.isoformat()
    p=_header(a,t('一年的雨','A YEAR IN RAIN') if months else t(str(start.month)+' 月的雨','RAIN IN '+start.strftime('%B').upper()),t('逐日降水与地表水量平衡    /    DAILY WATER BUDGET','DAILY PRECIPITATION   /   SURFACE WATER BUDGET'),[date,t('日量初筛    ·    降水全日均摊','DAILY SCREENING    /    24 H UNIFORM RAIN')],'10')
    p.line([(1112,205),(1112,1108)],SOFT,1.4)
    p.text(56,237,t('逐月降水','MONTHLY RAINFALL') if months else t('逐日降水','DAILY RAINFALL'),20,INK,True)
    p.text(1066,237,'mm     /     '+text,14,FADE,False,'end',limit=720)
    data=([sum(v for d,v in series if d.month==n) for n in range(1,13)] if months else [v for _,v in series])
    top=max(1,math.ceil(max(data,default=1)/4.)*4)
    for n in range(5):
        y=494-n*47
        p.line([(115,y),(1065,y)],SOFT,.75)
        p.text(100,y+5,fmt(top*n/4,1 if top<4 else 0),13,FADE,False,'end')
    step=950/len(data)
    for j,v in enumerate(data):
        x=115+step*(j+.5);h=188*v/top
        col=CORAL if v==max(data) and v>0 else SEA
        p.r(x-step*.32,494-h,step*.64,h,col)
        if months or v==max(data) and v>0:p.text(x,483-h,fmt(v,1),15,col,True,'middle')
        p.text(x,518,str(j+1).zfill(2),13,FADE,False,'middle')
    p.text(56,516,t('月','M') if months else t('日','D'),13,FADE)
    p.text(56,580,t('降水历','RAIN CALENDAR'),20,INK,True)
    for j,s in enumerate(['< 0.1','0.1–1','1–5','5–10','10–25','25–50','≥ 50']):
        x=353+j*101
        p.r(x,566,16,16,PALETTE[j])
        p.text(x+22,580,s,13,INK)
    p.text(1065,580,'mm',13,INK,True,'end')
    p.review_cells={}
    if months:
        for j in range(31):p.text(128+30.5*j,626,str(j+1).zfill(2),12,FADE,False,'middle')
        for j in range(12):
            p.text(92,659+34*j,str(j+1).zfill(2),14,INK,True,'end')
        for d,v in series:
            x=114+30.5*(d.day-1);y=639+(d.month-1)*34
            p.review_cells[d.isoformat()]=(x,y,27.5,30)
            p.r(x,y,27.5,30,PALETTE[sum(v>=i for i in BINS)],g=3)
            if d==peak[0] and v>0:p.r(x+1.3,y+1.3,25,27.4,None,CORAL,2.6,g=4)
        p.text(56,1088,t('每行一个月，每列为当月日序。橙框标出时段内首个最大日值。','Months by row, days by column. Orange marks the first wettest day.'),14,FADE)
    else:
        first=start.weekday()
        for j,k in enumerate(t('一 二 三 四 五 六 日','MON TUE WED THU FRI SAT SUN').split()):
            p.text(132+j*144,625,k,14,FADE,True,'middle')
        for d,v in series:
            i=first+d.day-1;x=62+i%7*144;y=642+i//7*70
            n=sum(v>=i for i in BINS)
            p.review_cells[d.isoformat()]=(x,y,136,62)
            p.r(x,y,136,62,PALETTE[n],g=3)
            col=PAPER if n>=4 else INK
            p.text(x+11,y+23,str(d.day).zfill(2),14,col)
            p.text(x+122,y+47,fmt(v,1),21,col,True,'end')
    def line(y,label,big,unit,col=INK):
        p.text(1149,y,label,16,INK,True)
        p.text(1146,y+67,big,50,col,True,limit=340)
        p.text(1612,y+62,unit,17,FADE,False,'end')
        p.line([(1149,y+94),(1618,y+94)],SOFT)
    line(239,t('01   累计降水','01   TOTAL RAIN'),fmt(mm,1),'mm',SEA)
    line(379,t('02   最大日量','02   WETTEST DAY'),fmt(peak[1],1),'mm    /    '+(peak[0].strftime('%m-%d') if peak[1] else '—'),CORAL)
    line(519,t('03   降水日数','03   WET DAYS'),str(wet)+' / '+str(len(series)),'≥ 0.1 mm')
    p.text(1149,671,t('04   模拟水量平衡','04   MODELED WATER BALANCE'),16,INK,True)
    p.text(1617,671,'mm',15,FADE,False,'end')
    for i,(label,key) in enumerate([(t('总降水量','Precipitation'),'Total Precipitation'),(t('地表径流','Runoff'),'Surface Runoff'),(t('下渗损失','Infiltration'),'Infiltration Loss'),(t('蒸发损失','Evaporation'),'Evaporation Loss'),(t('期末蓄水','Final storage'),'Final Storage')]):
        row=a.water.get(key);v=row*(1 if a.si else 25.4) if row is not None else None
        y=718+i*47
        p.text(1149,y,label,15,FADE)
        p.r(1290,y-11,180,9,SOFT)
        if v is not None and mm>0:p.r(1290,y-11,min(180,180*v/mm),9,SEA if i==1 else MOSS)
        p.text(1615,y,fmt(v,2),17,INK,True,'end')
    p.line([(1149,948),(1618,948)],SOFT)
    for i,s in enumerate([t('阅读提示','INTERPRETATION'),t('各日降水在 24 小时内均匀输入。','Rain is spread evenly over each day.'),t('本页只用于水量初筛。','Use only for water-budget screening.'),t('不用于管径、洪峰或内涝设计。','Do not infer peaks, pipe sizes or flood risk.')]):
        p.text(1149,984+i*32,s,15,CORAL if i==0 else INK,i==0)
    return p

