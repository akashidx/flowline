"""Rain garden section and simulated per-control water balance. No assumed component geometry."""
import csv, math
from atlas import fmt
from boards import _header, _anchor, SEA, INK, CORAL, PALE, FADE, PAPER, MOSS, WHITE, SOFT
ID='12-RainGarden'
BLUE='#267988';TEAL='#419c90';CLAY='#bc7959';GRASS='#839b63';MIST='#e6eeeb'
FIELDS=('initial','inflow','surface','drain','evap','infil','final')
def title(a):return a.t('雨水花园构造与水量平衡','Rain garden water balance')
def measure(a):
    if a.out is None or a.daily is not None or not a.rows['LID_USAGE']:return None
    if not any(len(s)>1 and s[1].upper()=='RG' for s in a.rows['LID_CONTROLS']):return None
    from lid_report import analyze
    info=analyze(a.source,a.report)
    active=[o for o in info['controls'] if o.get('valid') and o.get('uses') and all(r['valid'] for r in o['uses'])
            and (o.get('area_m2') or 0)>0 and (o.get('count') or 0)>0]
    if not active:return None
    active.sort(key=lambda s:(-s['area_m2'],s['id'].casefold()))
    info['sheets']={ID+(f'-{k+1:03d}' if k else ''):o['id'] for k,o in enumerate(active)}
    info['options']=len(active)
    return info
def line(p,x,y,x1,color=SOFT,w=1):
    p.line([(x,y),(x1,y)],color,w,g=2)
def label(p,i,x,y,width,text,note=''):
    line(p,x,y-28,x+width,INK,1.25)
    p.text(x,y,'0'+str(i),16,CORAL,True)
    p.text(x+36,y,text,21,INK,True,limit=width*.61)
    if note:p.text(x+width,y,note,15,FADE,False,'end',limit=width*.32)
def _locate(a,p,control,x,y,w,h):
    """Only the host catchment is highlighted, never a garden footprint."""
    t=a.t
    own={u['subcatchment'].casefold() for u in control['uses']}
    poly={k:ps for k,ps in a.poly.items() if k in a.sub and len(ps)>2}
    pts=[q for ps in poly.values() for q in ps]
    if not pts or not own.issubset({k.casefold() for k in poly}):
        p.r(x,y,w,h,PALE,g=2)
        p.text(x+18,y+44,t('缺少对应分区边界','Boundaries unavailable'),17,INK,True,limit=w-32)
        for j,u in enumerate(control['uses'][:5]):
            p.text(x+18,y+84+j*31,u['subcatchment'],16,SEA,True,limit=w-139)
            p.text(x+w-20,y+84+j*31,fmt(u['area_m2'],1)+' m²',15,INK,True,'end',limit=108)
        return False
    xx,yy=zip(*pts);xlo=min(xx);xhi=max(xx);ylo=min(yy);yhi=max(yy)
    sc=min((w-10)/max(1.e-6,xhi-xlo),(h-12)/max(1.e-6,yhi-ylo))
    def point(q):return x+w*.5+(q[0]-(xlo+xhi)*.5)*sc,y+h*.5-(q[1]-(ylo+yhi)*.5)*sc
    for u in range(0,w,29):
        for v in range(0,h,29):p.circle(x+u,y+v,.75,'#bdc9c1',g=2)
    p.review_frame=(x,y,x+w,y+h)
    p.review_areas={}
    selected=[]
    for k,ps in poly.items():
        coords=[point(q) for q in ps]
        p.review_areas[k]=coords
        if k.casefold() in own:selected.append((k,coords))
        else:p.poly(coords,'#d7e2d8',PAPER,2.8,g=3)
    for k,coords in selected:p.poly(coords,SEA,PAPER,2.8,g=3)
    taken=[]
    for k,coords in selected:
        cx,cy=_anchor(coords)
        width=min(len(k),10)*11+16
        if cx-width/2<x or cx+width/2>x+w or cy-12<y or cy+12>y+h:continue
        if any(abs(cy-z[1])<26 and abs(cx-z[0])<(width+z[2])/2+3 for z in taken):continue
        p.r(cx-width/2,cy-12,width,24,INK,g=5)
        p.text(cx,cy+5,k,15,WHITE,True,'middle',limit=width-6)
        taken.append((cx,cy,width))
    return True

def _site(a,p,o):
    t=a.t;x=995
    label(p,2,x,245,630,t('设施所在分区','Host catchments'),t('模型平面','Model plan'))
    _locate(a,p,o,x,283,327,262)
    p.r(x,575,13,13,SEA,g=4)
    p.text(x+23,587,t('设有该类雨水花园的汇水区','Catchments with this garden type'),15,INK,True,limit=355)
    p.text(x,614,t('色块为汇水边界，设施位置未定义。','Garden footprints are not mapped.'),14,FADE,limit=354)
    right=1370
    for j,(cap,v,unit) in enumerate([(t('设施总面积','Garden footprint'),fmt(o['area_m2'],1),'m²'),
                    (t('单元总数','Garden units'),fmt(o['count'],0),''),
                    (t('所属汇水区数','Host catchments'),str(len(set(r['subcatchment'].casefold() for r in o['uses']))),'')]):
        y=278+j*118
        line(p,right,y,1625)
        p.text(right,y+24,cap,16,FADE,True)
        size=38 if len(v)>8 else 45
        p.text(right,y+80,v,size,INK if j else SEA,True,limit=230 if unit else 250)
        if unit:p.text(1625,y+80,unit,18,SEA,True,'end')
    soil=o.get('soil') or {}
    p.r(x,649,630,52,'#e9ede3',g=2)
    por=soil.get('porosity');rate=soil.get('ksat_mm_h')
    p.text(x+14,681,t('土壤孔隙率','Porosity'),16,MOSS,True)
    p.text(x+135,681,fmt(None if por is None else por*100,1)+' %' if por is not None else '—',18,INK,True,limit=95)
    p.text(x+262,681,t('饱和导水率','Saturated K'),16,MOSS,True)
    p.text(x+611,681,fmt(rate,2)+' mm/h' if rate is not None else '—',18,INK,True,'end',limit=206)


def _spread(rows,y0,y1):
    """Constrain tiny flow label positions without distorting the ribbons."""
    pos=[];height=32
    for i,(_,_,mid) in enumerate(rows):pos.append(max(mid,y0 if not i else pos[-1]+height))
    for i in reversed(range(len(pos))):pos[i]=min(pos[i],y1 if i==len(pos)-1 else pos[i+1]-height)
    return pos
def _balance(a,p,o):
    t=a.t
    label(p,3,55,765,891,t('设施水量平衡','Water balance'),t('全模拟时段   /   m³','Entire run   /   m³'))
    water=o.get('water')
    if not water:
        p.r(55,809,891,216,PALE,g=2)
        p.text(81,858,t('本次报告中没有完整匹配的设施水量','No complete matching water balance'),22,INK,True)
        p.text(81,907,t('请核对 RPT 中的 LID Performance Summary 和分区编号。','Check the RPT LID Performance Summary and catchment IDs.'),17,FADE)
        p.text(81,943,t('右侧仅列出模型参数。缺测项显示为短横。','Only model inputs are listed at right. Dashes indicate missing values.'),17,FADE)
        return
    items=water['m3']
    left=[('inflow',t('设施入流','Inflow'),BLUE),('initial',t('初始蓄水','Prior storage'),GRASS)]
    right=[('surface',t('地表出流','Surface flow'),SEA),('drain',t('排水出流','Drain flow'),TEAL),
           ('infil',t('底部下渗损失','Soil loss'),CLAY),('evap',t('蒸发损失','Evaporation'),CORAL),
           ('final',t('期末蓄水','Final storage'),GRASS)]
    inbound=math.fsum(items[k] for k,*_ in left)
    outbound=math.fsum(items[k] for k,*_ in right)
    last=items['final']-items['initial']
    peak=max(inbound,outbound)
    p.text(55,808,t('入流与初始蓄水','Inputs & prior storage'),15,FADE,True)
    p.text(945,808,t('出流、损失与期末蓄水','Outputs & final storage'),15,FADE,True,'end')
    for arr,rev in ((left,False),(right,True)):
        span=134;scale=span/max(peak,1.e-12)
        cursor=858
        count=sum(items[k]>0 for k,*_ in arr)
        seen=0
        end=691 if rev else 303
        stem=519 if rev else 461
        rows=[]
        for num,(key,cap,color) in enumerate(arr):
            v=items[key]
            height=max(0,v*scale)
            mid=cursor+height*.5
            offset=0 if count<=1 else -28+56*seen/(count-1)
            if height>0:
                def curve(edge):
                    return [(stem+(end-stem)*i/24,edge+(.5*(1-math.cos(i/24*math.pi)))*offset) for i in range(25)]
                p.poly(curve(cursor)+list(reversed(curve(cursor+height))),color,g=3)
                seen+=1
            rows.append((cap,v,mid+offset if v else 840+172*num/(len(arr)-1)))
            cursor+=height
        for (cap,v,mid),y in zip(rows,_spread(rows,840,1014)):
            col=INK if v else FADE
            if rev:
                p.text(731,y+6,cap,15,col,True,limit=116)
                p.text(945,y+6,fmt(v),16,col,True,'end',limit=96)
            else:
                p.text(55,y+6,cap,15,col,True,limit=120)
                p.text(258,y+6,fmt(v),16,col,True,'end',limit=96)
            if v>0:
                sign=1 if rev else -1
                p.line([(end,mid),(end+9*sign,mid),(end+26*sign,y),(end+32*sign,y)],FADE,1.1,g=4)
    if peak>0:
        p.r(461,858,58,134,MIST,g=3)
        p.line([(481,925),(499,925)],INK,1.6,g=4)
        p.line([(493,919),(499,925),(493,931)],INK,1.6,g=4)
    else:p.text(490,920,t('无水量记录','No recorded water'),18,FADE,True,'middle')
    line(p,55,1048,945)
    p.text(55,1079,t('净蓄水变化','Storage change')+'    '+('+' if last>0 else '')+fmt(last)+' m³',18,SEA,True,limit=421)
    residual=inbound-outbound
    p.text(945,1078,t('按报告值折算的水量差','Residual from rounded data')+'    '+fmt(residual,3)+' m³',16,
           CORAL if abs(residual)>max(.01,peak*.01) else FADE,True,'end',limit=380)
    p.text(55,1107,t('带宽按体积计算。蓄水变化为期末减初始。增蓄量不能直接当作全场径流削减量。',
        'Width encodes volume. Storage change is final minus initial storage. It differs from site runoff reduction.'),14,FADE,limit=887)

def _table(a,p,o):
    t=a.t
    entries=sorted(o['uses'],key=lambda r:(-(r.get('area_m2') or 0),r['subcatchment']))
    with_flow=o.get('water') is not None
    label(p,4,995,765,630,t('分区明细','By catchment'),t('按设施面积排序','By footprint'))
    labels=([t('分区','ID'),t('面积','Area'),t('入流','Inflow'),t('地表出流','Surface'),t('蓄水变化','Δ storage')]
            if with_flow else [t('分区','ID'),t('面积','Area'),t('单元数','Units'),t('区内占比','Coverage'),t('接收比例','Treated')])
    units=['','m²']+(['m³']*3 if with_flow else ['','%','%'])
    xs=[995,1223,1348,1483,1624]
    for j,text in enumerate(labels):
        p.text(xs[j],805,text,16,INK,True,'end' if j else 'start')
        if units[j]:p.text(xs[j],826,units[j],13,FADE,False,'end')
    line(p,995,836,1625)
    for i,u in enumerate(entries[:5]):
        y=867+38*i
        vals=[u['subcatchment'],fmt(u['area_m2'],1)]
        if with_flow:
            data=u['water']['m3']
            vals.extend([fmt(data['inflow']),fmt(data['surface']),fmt(data['final']-data['initial'])])
        else:vals.extend([fmt(u['count'],0),fmt(u.get('share_pct')),fmt(u.get('from_imperv_pct'))])
        for j,text in enumerate(vals):
            p.text(xs[j],y,text,16,SEA if not j else INK,not j,'end' if j else 'start',limit=[110,112,117,120,125][j])
        line(p,995,y+10,1625)
    note=t('全表与各项换算见 RainGardens.csv。','Complete results in RainGardens.csv.')
    if len(entries)>5:note=t('列出前五行。','Top five rows. ')+note
    if not with_flow:note=t('接收比例为接入设施的不透水区径流比例。','Treated = assigned share of impervious runoff.')
    p.text(995,1078,note,15,FADE,True,limit=630)
    p.text(995,1106,t('报告深度按设施面积换算体积。数据保留原报告的舍入误差。','Volume uses garden area and rounded depths from the report.')
           if with_flow else t('完整输入值见 RainGardens.csv。','Full input values in RainGardens.csv.'),14,FADE,limit=630)

def board(a,key=ID):
    from rg_section import draw
    t=a.t;r=a.garden
    o=next(item for item in r['controls'] if item['id']==r['sheets'][key])
    n=r['options']
    pos=list(r['sheets']).index(key)+1
    scope=t('模型构造与模拟响应','Construction and response') if n==1 else t('雨水花园','Rain gardens')+f'    {pos} / {n}'
    p=_header(a,t('雨水花园的水量平衡','Rain garden flows'),
              t('从下凹地表到种植土层，核对流入、排出与蓄水变化。','From surface to soil. Compare inflow, outflow and storage.'),
              (t('设施','Control')+'   /   '+o['id'],scope),'12')
    if n>1:p.title+=' · '+o['id']
    label(p,1,55,245,891,t('雨水花园剖面','Garden section'),t('构造参数','Design parameters'))
    draw(p,55,253,890,455,not a.en,(o.get('surface') or {}).get('storage_mm'),(o.get('soil') or {}).get('thickness_mm'))
    _site(a,p,o);_balance(a,p,o);_table(a,p,o)
    return p

def save(a,folder,selected):
    from exporter import safe
    path=folder/'RainGardens.csv'
    cols=['subcatchment','control','count','unit_area_m2','area_m2','subcatchment_area_m2','share_pct','width_m','init_sat_pct','from_imperv_pct','to_pervious']
    surface=['storage_mm','veg_frac','roughness','slope_pct','side_slope']
    soil=['thickness_mm','porosity','field_capacity','wilting_point','ksat_mm_h','kcoeff','suction_mm']
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['input_key','sheet','exported']+cols+['surface_'+k for k in surface]+['soil_'+k for k in soil]+[k+'_'+u for u in ('mm','m3') for k in FIELDS]+['storage_change_m3','residual_m3','continuity_error_pct'])
        indexed={v:k for k,v in a.garden['sheets'].items()}
        for o in a.garden['controls']:
            for r in o['uses']:
                sheet=indexed.get(o['id'],'')
                values=[a.key,sheet,sheet in selected]+[safe(r.get(k)) if k in ('subcatchment','control') else r.get(k) for k in cols]
                values.extend((o.get(group) or {}).get(k) for group,fields in [('surface',surface),('soil',soil)] for k in fields)
                data=r.get('water')
                values.extend(data[u][key] if data else None for u in ('mm','m3') for key in FIELDS)
                values.extend([data['m3']['final']-data['m3']['initial'],data['residual_m3'],data['error_pct']] if data else [None]*3)
                w.writerow(values)
    return [path.name]
