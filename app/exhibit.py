"""A1 site exhibit. All annotations refer to a matching immutable run."""
from pathlib import Path
from collections import Counter
from PIL import Image
from poster import Poster
from sheet import Sheet
import datetime as dt
import math
from atlas import fmt
from boards import _profile,_context,RAMP,INK,SOFT,FADE,SEA,CORAL,MOSS
W,H=2376,3364
CREAM='#faf9f2';GRAY='#d1d9cb';FROST='#ebeee4';DEEP='#123e3a';RUST='#bc4a24'
SHADE=['#E5E4CD','#C6D5B8','#99BEA1','#6D9F8D','#457D76','#23594F']
COOL=['#DEF1DF','#A1DDC7','#52B5AD','#1E838E','#17607A','#12425D']
def placed(p,path,x,y,w,h,g=3):
    with Image.open(path) as im:iw,ih=im.size
    ratio=min(w/iw,h/ih)
    a,b=iw*ratio,ih*ratio
    p.image(path,x+(w-a)/2,y+(h-b)/2,a,b,g=g)
def _scale(p,x,y,w,colours,low,high):
    for i,c in enumerate(colours):
        d=w/len(colours)
        p.r(x+i*d,y,d,16,c,g=6)
    p.text(x,y+44,low,18,FADE)
    p.text(x+w,y+44,high,18,FADE,False,'end')
def chapter(p,n,x,y,label,lim):
    p.text(x,y,str(n).zfill(2),24,RUST,True)
    p.text(x+58,y,label,32,DEEP,True,limit=lim-58)
def bar(p,x,y,w=2196):
    p.line([(x,y),(x+w,y)],DEEP,1.6,g=2)

VIOLET='#6d4774'

def _changes(a):
    """Compare the solver inputs from the two snapshots, never the editable site mesh."""
    pair=a.compare
    if not pair or pair.get('ok') is False:return None
    def keyed(items):
        return {key.casefold():(key,row) for key,row in items.items()}
    base=keyed(pair['baseline'].get('sub',{}))
    design=keyed(pair.get('design',{}).get('sub',{}))
    if not base or base.keys()!=design.keys():return None
    def value(row,field):
        number=row.get(field)
        return number if isinstance(number,(int,float)) and math.isfinite(number) else None
    use_imp=all(value(row,'imperv_pct') is not None and 0<=row['imperv_pct']<=100
                for records in (base,design) for key,row in records.values())
    # A LID-only proposal can change runoff without changing impervious cover.
    # In that case identify the measured response without inferring the cause.
    for field in (('imperv_pct','peak') if use_imp else ('peak',)):
        changes=[]
        for folded,(name,current) in design.items():
            old=value(base[folded][1],field)
            new=value(current,field)
            if old is None or new is None:return None
            if not math.isclose(old,new,rel_tol=1e-9,abs_tol=1e-7):
                changes.append((name,old,new))
        if changes:
            changes.sort(key=lambda row:(-abs(row[2]-row[1]),row[0].casefold()))
            return field,changes
    return 'peak',[]

def _change_note(p,a,changes):
    if changes is None:return
    t=a.t
    field,rows=changes
    imp=field=='imperv_pct'
    y=3202
    what=t('不透水率','Impervious') if imp else t('分区径流峰值','Runoff peak')
    unit='%' if imp else a.flow
    if not rows:
        p.text(90,y,what+'   /   '+t('各分区与基准相同','Unchanged across all catchments'),22,DEEP,True)
        return
    count=len(rows)
    more=t(f'{count} 区变化 · 前 3 区',f'Top 3 of {count}') if count>3 else t(f'{count} 区变化',f'{count} changed')
    p.text(90,y,what+' ('+unit+')   /   '+more,22,VIOLET,True,limit=480)
    p.text(594,y,t('基准 → 设计','Base → Design'),20,DEEP,True)
    for i,(key,old,new) in enumerate(rows[:3]):
        x=805+i*426
        if fmt(old,2)==fmt(new,2):
            delta=new-old
            values=('+' if delta>0 else '−')+format(abs(delta),'.3g')+(' pp' if imp else '')
        else:
            values=fmt(old,2)+' → '+fmt(new,2)
        p.text(x,y,key,22,VIOLET,True,limit=136)
        p.text(x+144,y,values,22,DEEP,True,limit=272)

def _curve(p,a,x,y,w,h):
    t=a.t
    n=len(a.hydro)
    base=a.compare['baseline']['curves']['runoff'] if a.compare else []
    paired=len(base)==n
    if not paired:base=[]
    same=paired and all((v or 0)==(b or 0) for v,b in zip(a.hydro,base))
    peak=max((float(v or 0) for s in (a.hydro,base) for v in s),default=0)
    top=peak if peak>0 else 1.
    now=max(range(n),key=lambda k:a.hydro[k] or 0)
    step=a.out.meta['step'];start=dt.datetime.fromisoformat(a.out.meta['start'])
    date=lambda j:(start+dt.timedelta(seconds=j*step)).strftime('%m/%d %H:%M')
    XX=lambda j:x+(j/max(n-1,1))*w
    YY=lambda v:y+h-h*(v or 0)/top
    for i in range(4):
        yy=y+i*h/3
        p.line([(x,yy),(x+w,yy)],GRAY,1.3,g=2)
        if peak>0 or i==3:
            value=top*(3-i)/3
            tick=fmt(value,1) if value>=1 else format(value,'.2g')
            if len(tick)>8:tick=format(value,'.2g')
            p.text(x-12,yy+6,tick,17,FADE,False,'end')
    def points(s):
        pts=[];stride=max(1,math.ceil(n/540))
        for i in range(0,n,stride):
            ix=range(i,min(n,i+stride))
            indices={ix.start,ix.stop-1}
            if stride>1:indices.update([max(ix,key=lambda j:s[j] or 0),min(ix,key=lambda j:s[j] or 0)])
            pts.extend([(XX(j),YY(s[j]))for j in sorted(indices)])
        return pts
    pts=points(a.hydro)
    p.poly([(x,y+h),*pts,(x+w,y+h)],'#cfdfce',g=3)
    if paired and not same:
        # No vertical displacement. A wide, dashed baseline peeks out either side of a thin solid design.
        p.dashed_line(points(base),RUST,5.6,g=4,dash=14,gap=12)
    p.line(pts,SEA,2.9 if paired and not same else 4,g=4)
    p.circle(XX(now),YY(a.hydro[now]),7,SEA,CREAM,1.8,g=5)
    label=t('设计峰值','Design peak') if paired else t('径流峰值','Runoff peak')
    p.text(x,y-27,label+'   '+fmt(a.hydro[now],2)+' '+a.flow,26,SEA,True,limit=485)
    p.text(x+w,y-27,date(now),20,FADE,False,'end')
    p.text(x,y+h+31,date(0),19,FADE);p.text(x+w,y+h+31,date(n-1),19,FADE,False,'end')
    ly=y+h+74
    if paired and not same:
        p.dashed_line([(x,ly-7),(x+56,ly-7)],RUST,5.6,g=4,dash=14,gap=12)
        peak_base=max(v or 0 for v in base)
        p.text(x+68,ly,t('基准峰值','Base peak')+' '+fmt(peak_base,2)+' '+a.flow,19,DEEP,True,limit=288)
        p.line([(x+373,ly-7),(x+423,ly-7)],SEA,2.9,g=4)
        p.text(x+436,ly,t('设计','Design'),19,DEEP,True)
    else:
        p.text(x,ly,t('基准与设计的保存值重合','Baseline and design samples coincide') if same else t('系统径流量','SYSTEM RUNOFF'),19,DEEP,True)
    p.text(x+w,ly,str(step)+' s',19,FADE,False,'end')

def _metrics(p,a,scene):
    t=a.t
    x=1745;end=2283
    p.text(x,397,t('场地概况','SITE DATA'),25,DEEP,True)
    p.text(x,500,fmt(a.total,2),79,DEEP,True,limit=380)
    p.text(end,483,a.areas,28,FADE,False,'end')
    total=math.fsum(a.lid.values());n=sum((f['count'] for z in scene['zones'] for f in z.get('facilities',[])),0)
    area='m²' if a.si else 'ft²'
    p.text(x,550,t('汇水总面积','TOTAL DRAINAGE AREA'),20,FADE,True)
    p.line([(x,590),(end,590)],GRAY,1.5)
    for j,(title,value) in enumerate([(t('场地分区 / 总汇水区','Zones / catchments'),f"{len(scene['zones'])} / {len(a.sub)}"),
       (t('管线 / 排放口','Links / outfalls'),str(len(a.links))+' / '+str(sum(k=='OUTFALLS' for k in a.nodes.values()))),
       (t('图示场地的设施单元','LID units on site'),str(n)),
       (t('工程设施合计','Project LID area'),fmt(total,1)+' '+area)]):
        y=640+58*j
        p.text(x,y,title,23,FADE,limit=303)
        p.text(end,y,value,25,CORAL if j==3 else DEEP,True,'end',limit=229)
    p.line([(x,856),(end,856)],GRAY,1.5)
    p.text(x,916,t('报告时段','REPORT PERIOD'),22,DEEP,True)
    start=dt.datetime.fromisoformat(a.out.meta['start']);enddate=start+dt.timedelta(seconds=(a.out.meta['n']-1)*a.out.meta['step'])
    p.text(x,963,start.strftime('%Y.%m.%d    %H:%M')+'   —   '+enddate.strftime('%Y.%m.%d    %H:%M' if enddate.date()!=start.date() else '%H:%M'),23,DEEP,limit=530)
    p.text(x,1005,t('保存时刻','Saved samples')+'   '+str(a.out.meta['n'])+'     /     '+str(a.out.meta['step'])+' s',22,FADE)
    for j,(label,key) in enumerate([(t('报告降水深','Rain depth'),'Total Precipitation'),(t('报告径流深','Runoff depth'),'Surface Runoff'),(t('下渗损失','Infiltration loss'),'Infiltration Loss')]):
        val=a.water.get(key);y=1081+53*j
        p.text(x,y,label,23,FADE);p.text(end,y,fmt(val,2)+('  mm' if a.si else '  in'),25,DEEP,True,'end')
    p.line([(x,1228),(end,1228)],GRAY,1.5)
    p.text(x,1281,t('模型方向','PLAN ORIENTATION'),21,FADE)
    p.text(end,1281,'+Y',22,DEEP,True,'end')
    p.text(x,1328,t('图中数值为各区保存时刻的径流峰值。','Labels show saved runoff peaks by site zone.'),21,INK,limit=550)
    p.text(x,1366,t('分区峰值可发生在不同时刻。','Zone peaks can occur at different times.'),21,INK,limit=550)
def _bottom(p,a,scene,assets):
    t=a.t
    chapter(p,4,90,2527,t('排水路径与高程','PATH & ELEVATION'),1350)
    # The original hydraulic profile is redrawn as vectors at print scale.
    small=Sheet('Profile')
    if _profile(a,small):
        p.add_sheet(small,87,2582,1.33,crop=(45,834,1070,286),skip_paper=True)
    else:
        p.text(90,2612,t('没有可连至排放口的管道纵断面，以下为面积最大的分区。','No continuous conduit path to an outfall. Largest areas shown.'),23,FADE)
        ids=sorted(a.area,key=lambda k:-(a.area.get(k) or 0))[:10];w=1410/max(1,len(ids))
        peak=max((a.area[k] or 0 for k in ids),default=0) or 1
        for i,k in enumerate(ids):
            x=95+i*w;h=195*(a.area[k] or 0)/peak
            p.r(x,2884-h,w*.7,h,MOSS)
            p.text(x,2867-h,fmt(a.area[k],2),18,INK,True,limit=w*.89)
            p.text(x,2924,k,20,INK,True,limit=w*.86)
        p.text(90,2970,a.areas,22,FADE)
    detail=assets/'detail-clean.png'
    groups=Counter()
    for z in scene['zones']:
        for f in z.get('facilities',[]):groups[(f['kind'],f['name'])]+=f['count']
    garden=next((name for (kind,name),count in groups.items() if kind=='RG' and count),None)
    chapter(p,5,1600,2527,t('雨洪设施','RETENTION') if groups else t('单位面积径流峰值','RUNOFF PER AREA'),695)
    if detail.is_file() and garden is not None:
        placed(p,detail,1575,2560,440,365)
        cfg=scene['lid_defs'].get(garden,{})
        for j,(k,lab) in enumerate([('SURFACE',t('蓄水深度','Ponding')),('SOIL',t('种植土层','Soil layer'))]):
            val=cfg.get(k);y=2660+j*130
            p.text(2050,y,lab,21,FADE,limit=230)
            p.text(2050,y+53,fmt(val,1)+' mm',29,DEEP,True,limit=230)
        p.text(1600,2969,t('雨水花园示意','Rain garden concept')+'      /      '+garden,22,INK,True,limit=685)
    elif groups:
        for i,((kind,name),count) in enumerate(groups.most_common(6)):
            y=2620+i*63
            p.text(1600,y,kind+'   /   '+name,24,INK,True,limit=470)
            p.text(2277,y,str(count)+' ×',25,MOSS,True,'end')
    else:
        by_zone=[]
        for z in scene['zones']:
            area=math.fsum(a.area[k] or 0 for k in z['keys'])
            if area>0 and z['peak'] is not None:by_zone.append((z['peak']/area,z['id']))
        by_zone.sort(key=lambda item:(-item[0],item[1]))
        high=by_zone[0][0] if by_zone else 0
        p.text(1600,2600,t('按模型面积折算，最多列前五区','Up to five zones by peak per model area'),21,FADE,limit=526)
        p.text(2280,2600,a.flow+' / '+a.areas,20,DEEP,True,'end')
        for i,(intensity,key) in enumerate(by_zone[:5]):
            y=2656+i*56
            p.text(1600,y,key,21,DEEP,True,limit=133)
            p.r(1752,y-17,351,18,FROST)
            if high>0:p.r(1752,y-17,351*intensity/high,18,SEA if i else RUST)
            p.text(2280,y,fmt(intensity,2),22,INK,True,'end',limit=156)
        p.text(1600,2969,t('该场地未关联 LID 设施。','No LID units linked to this site.'),21,FADE)
def make(a,scene,assets,style='landscape'):
    t=a.t;assets=Path(assets)
    if not a.hydro or a.daily is not None or not scene['zones']:raise ValueError('此图需要小时或短历时模拟 / Run a subdaily scenario')
    main=assets/'main.png'
    if not main.is_file():raise ValueError('三维分层素材缺失 / Missing rendered layers')
    title=a.opt.get('boardTitle','').strip() or t('雨水的路径','TRACING RAIN')
    p=Poster(title)
    p.groups['01 Paper'].clear()
    p.r(0,0,W,H,CREAM,g=1)
    p.r(0,0,26,H,DEEP,g=1)
    p.r(0,0,26,316,CORAL,g=1)
    p.text(89,89,'F L O W L I N E       /       L A N D S C A P E    H Y D R O L O G Y',21,DEEP,True)
    p.text(2285,89,'A1      /      SWMM  5.1.010',20,FADE,True,'end')
    bar(p,90,117)
    p.text(83,247,title,108,DEEP,True,limit=1480)
    p.text(92,299,t('从降雨到排放    /    场地雨洪响应与设施策略','CATCHMENT RESPONSE   /   WATER THROUGH THE SITE'),26,CORAL,True)
    p.text(2283,211,a.name,39,DEEP,True,'end',limit=660)
    p.text(2283,265,a.note or t('场地方案','Site proposal'),24,FADE,False,'end',limit=650)
    p.line([(1685,366),(1685,1403)],GRAY,1.5,g=2)
    chapter(p,1,90,398,t('汇水单元与水流路径','SURFACE RUNOFF'),1150)
    placed(p,main,58,418,1602,913)
    p.text(90,1373,t('分区径流峰值','PEAK RUNOFF')+'     /     '+a.flow,21,DEEP,True)
    _scale(p,395,1351,570,SHADE if style=='landscape' else COOL,'0',fmt(max(z['peak'] for z in scene['zones']),1))
    note=t('轴测示意    /    植被和设施位置未经测绘','AXONOMETRIC     /     PLANTING & LID ARE SCHEMATIC') if style=='landscape' else t('工程轴测    /    颜色为分区峰值','AXONOMETRIC    /    COLOUR SHOWS ZONE PEAKS')
    p.text(1620,1373,note,19,FADE,False,'end',limit=610)
    _metrics(p,a,scene)
    bar(p,90,1443)
    chapter(p,2,90,1513,t('地表构成与排水组织','GROUND COVER & DRAINAGE'),1260)
    # Keep labels and symbols at a readable physical size.
    src=Sheet('Plan')
    changes=_changes(a)
    emphasis={k.casefold():VIOLET for k,_,_ in changes[1]} if changes else {}
    shown=bool({k.casefold()for k,path in a.poly.items()if len(path)>2}&emphasis.keys())
    if shown:
        p.r(1052,1491,29,22,None,VIOLET,3,g=6)
        marker=t('不透水率变化','Impervious cover changed') if changes[0]=='imperv_pct' else t('分区峰值变化','Runoff peak changed')
        p.text(1100,1511,marker,20,VIOLET,True,limit=397)
    _context(a,src,(57,199,1106,785),emphasis=emphasis)
    p.add_sheet(src,90,1542,1.32,crop=(47,190,1070,612),skip_paper=True)
    p.text(90,2408,t('分区透水比例','PERMEABLE FRACTION'),21,INK,True)
    _scale(p,390,2384,484,RAMP,'0%','100%')
    legend=t('橙色标出有设施的分区和排口','ORANGE    /    LID ZONES & OUTFALLS') if any(a.lid.values()) else t('橙色为排口，箭头为管线方向','ORANGE    /    OUTFALLS')
    p.text(1490,2408,legend,20,FADE,False,'end')
    chapter(p,3,1600,1513,t('径流响应','RUNOFF RESPONSE'),690)
    _curve(p,a,1604,1650,674,251)
    metrics=a.compare['system'] if a.compare else None
    bar(p,1600,2034,680)
    if metrics:
        p.text(1600,2096,t('相对基准方案的削减率','REDUCTION FROM BASELINE'),23,DEEP,True)
        for i,(k,n) in enumerate([(metrics['report_volume_m3'],t('全程径流总量','Runoff volume')),(metrics['runoff']['peak'],t('报告时刻峰值','Sampled peak'))]):
            x=1600+355*i;value=k['reduction_pct']
            p.text(x,2200,fmt(value,2)+('%' if value is not None else ''),60,SEA if (value or 0)>=0 else RUST,True,limit=312)
            p.text(x,2254,n,22,DEEP,True)
        base=a.compare['baseline']['name']
        p.text(1600,2332,t('基准  /  ','Base   /   ')+base,22,FADE,limit=678)
        p.text(1600,2381,t('负值表示增加。总量来自报告，峰值来自时序结果。','Negative values indicate increases. Total from report.'),21,FADE,limit=688)
    else:
        p.text(1600,2100,t('出流与径流','OUTFLOW & RUNOFF'),23,DEEP,True)
        for j,(label,vals) in enumerate([(t('排放流量峰值','Peak outflow'),a.out.series('sys','System',11)),(t('节点溢流合计峰值','Peak system flooding'),a.out.series('sys','System',10))]):
            p.text(1600,2188+j*72,label,23,FADE,limit=330)
            p.text(2273,2188+j*72,fmt(max(v or 0 for v in vals),2)+'   '+a.flow,29,INK,True,'end',limit=335)
        p.text(1600,2376,t('各项峰值按保存时刻读取，可能不在同一小时。','Saved peaks may occur at different times.'),21,FADE,limit=690)
    bar(p,90,2455)
    _bottom(p,a,scene,assets)
    p.r(26,3060,W-26,231,FROST,g=1)
    _change_note(p,a,changes)
    p.text(90,3109 if changes else 3123,t('数据与图示说明','SOURCES AND SCOPE'),24,DEEP,True)
    origin=t('当前工程与 SWMM 报告','Current model and SWMM report')
    if '; FLOWLINE HOURLY 2025' in a.source:origin='NASA POWER   /   MERRA-2    ·    CC BY 4.0    ·    UTC+8'
    p.text(90,3155 if changes else 3180,origin+'     /     '+a.key+'      ·      '+a.flow+'      /      '+a.mapunit,23,DEEP,limit=1964)
    p.text(90,3249 if changes else 3237,t('图例纹理、植被和设施落位均属示意。箭头沿输入管线方向。流量图不代表二维地面积水深度，需结合实测资料校核。','Planting, ground textures and LID positions are schematic. Arrows show model direction. Flows do not measure surface flooding depth.'),22,FADE,limit=1970)
    p.text(2283,3214,'01',97,DEEP,False,'end')
    p.text(90,3336,'W A T E R     /     S I T E    S T U D I E S',17,DEEP,True)
    p.text(2284,3336,'594 × 841 mm      •      A1',17,FADE,False,'end')
    return p

