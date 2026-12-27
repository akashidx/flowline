"""Paired design plate and companion tables. Show changes only for comparable simulations."""
from datetime import datetime,timedelta
import csv,json,math
from atlas import INK,MUT,LINE,MINT,BRICK,fmt,centre
from sheet import fit

ID='08-Comparison'
def title(a):return a.t('方案比选与径流削减','Runoff change by design')
def pct(v):
    if v is None:return '—'
    if not v:return '0%'
    return ('+' if v>0 else '−')+fmt(abs(v),2)+'%'

def plate(a):
    r=a.compare
    if not r or not r['ok']:raise ValueError('缺少可比的基准 / No compatible baseline')
    t=a.t;p=a.header(title(a),ID)
    sys=r['system'];A=r['baseline'];B=r['design']
    values={k:q['peak']['reduction_pct'] for k,q in r['sub'].items()}
    rows=sorted(values,key=lambda k:-abs(values[k] or 0))
    magnitude=max((abs(v) for v in values.values() if v is not None),default=0)
    def clr(v):
        if v is None:return '#c2cbd0'
        if abs(v)<1e-10:return '#e2eae9'
        bins=['#aedfd4','#48b4a4','#08756d'] if v>0 else ['#f2d2b5','#eb985f','#b34c2e']
        return bins[min(2,int(abs(v)/magnitude*3))]
    p.text(64,210,t('分区径流峰值削减率','Reduction in local peak runoff'),24,INK,True)
    p.text(960,210,t('正值为削减，负值为增加','Positive = reduction, negative = increase'),16,MUT,False,'end')
    p.r(62,237,900,650,'#f6f9f8',LINE,1,g=1)
    pts=[u for ps in a.poly.values() for u in ps]
    coords={};p.review_areas={}
    if pts:
        X,Y=zip(*pts)
        scale=min(788/max(.01,max(X)-min(X)),514/max(.01,max(Y)-min(Y)))
        def xy(pt):return (512+(pt[0]-(max(X)+min(X))/2)*scale,557-(pt[1]-(max(Y)+min(Y))/2)*scale)
        for k,ps in a.poly.items():
            if len(ps)<3:continue
            poly=list(map(xy,ps));p.poly(poly,clr(values.get(k)),'#ffffff',3)
            p.line(poly+[poly[0]],'#87aaa8',.95,3)
            coords[k]=centre(poly);p.review_areas[k]=poly
        # Only draw the network if it lies inside the panel.
        for path in a.pipes.values():
            line=list(map(xy,path))
            if all(66<x<960 and 240<y<880 for x,y in line):p.line(line,'#496c76',1.8,4)
        busy=[]
        if a.opt.get('labels',True):
            for k in rows[:1000]:
                if k not in coords:continue
                x,y=coords[k];v=values[k];s=fit(k,7)+'   '+pct(v)
                w=12+sum(16 if ord(c)>255 else 9.4 for c in s)
                if x-w/2<65 or x+w/2>960 or not 266<y<842:continue
                if any(abs(x-u)<(w+d)/2+4 and abs(y-z)<30 for u,z,d in busy):continue
                busy.append((x,y,w))
                p.r(x-w/2,y-14,w,27,'#ffffff',g=5)
                p.text(x,y+5,s,15,INK,True,'middle',5)
        if a.mapunit in ('METERS','FEET'):
            step=10**math.floor(math.log10(144/scale))
            unit=max(v*step for v in [1,2,5,10] if v*step<=144/scale+1e-10)
            p.r(85,860,unit*scale,4,INK,g=5)
            p.text(85,849,fmt(unit,3)+(' m' if a.mapunit=='METERS' else ' ft'),14,INK)
        p.text(924,268,'+Y',14,INK,True,'middle');p.poly([(924,277),(915,304),(924,297),(933,304)],INK,g=5)
    else:p.text(512,567,t('没有可用边界','No mapped boundaries'),24,MUT,True,'middle')
    legend=[('#b34c2e',t('增加','Increase')),('#e2eae9',t('无变化','Unchanged')),('#08756d',t('削减','Reduction')),('#c2cbd0',t('无比率','No ratio'))]
    for i,(c,label) in enumerate(legend):
        x=65+150*i;p.r(x,913,23,15,c);p.text(x+33,926,label,16,INK)
    p.text(957,926,t('色深上限 ','Scale limit  ')+fmt(magnitude,3)+'%',16,MUT,False,'end')
    p.text(1000,209,t('系统表现','System performance'),24,INK,True)
    p.text(1615,209,t('径流峰值单位  ','Flow unit  ')+r['flow'],16,MUT,False,'end')
    orange='#b25429';teal='#007770'
    q=r['system']['runoff']['peak']
    vol=sys['report_volume_m3'];isfull=vol['base'] is not None and vol['design'] is not None
    if not isfull:vol=sys['runoff']['volume_m3']
    for x,label in [(1000,t('指标','Metric')),(1270,t('基准','Base')),(1438,t('设计','Design')),(1616,t('削减率','Reduction'))]:
        p.text(x,263,label,16,MUT,True,'start' if x==1000 else 'end')
    p.line([(1000,280),(1618,280)],LINE)
    for i,(label,stat) in enumerate([(t('峰值','Peak'),q),(t('全程','RPT')+' m³' if isfull else t('采样','OUT')+' m³',vol),(t('溢流峰值','Flood peak'),sys['flooding']['peak'])]):
        y=319+i*51
        p.text(1000,y,label,17,INK,True,limit=124)
        p.text(1270,y,fmt(stat['base'],3),18,orange,True,'end',limit=141)
        p.text(1438,y,fmt(stat['design'],3),18,teal,True,'end',limit=150)
        p.text(1616,y,pct(stat['reduction_pct']),18,INK,True,'end',limit=169)
    p.line([(1000,446),(1618,446)],LINE)
    p.text(1000,491,t('系统径流过程','System runoff hydrograph')+'   /   '+r['flow'],20,INK,True)
    for j,(s,c,lbl) in enumerate([(A,orange,t('基准','Base')),(B,teal,t('设计','Design'))]):
        y=528+j*28
        p.r(1001,y-10,30,5,c)
        p.text(1045,y,lbl+'   /   '+s['name'],16,INK,False,'start',limit=402)
        p.text(1616,y,s['source'],15,MUT,False,'end')
    curve=[v['curves']['runoff'] for v in (A,B)]
    top=max(max(v) for v in curve) or 1
    n=len(curve[0]);step=r['timing']['step_s']
    first=datetime.fromisoformat(r['timing']['first'])
    for j in range(5):
        y=812-53*j;p.line([(1091,y),(1615,y)],LINE)
        p.text(1077,y+5,fmt(top*j/4),15,MUT,False,'end',limit=80)
    for i,data in enumerate(curve):
        stride=max(1,math.ceil(n/1700))
        path=[]
        for k in range(0,n,stride):
            ints=range(k,min(n,k+stride))
            for ix in sorted(set([k,min(ints,key=data.__getitem__),max(ints,key=data.__getitem__),ints.stop-1])):
                path.append((1091+524*ix/max(1,n-1),812-212*data[ix]/top))
        p.line(path,[orange,teal][i],[6,3][i])
    for j in range(4):
        ix=round((n-1)*j/3)
        s=(first+timedelta(seconds=step*ix)).strftime('%H:%M:%S' if (n-1)*step<86400 else '%m/%d %H:%M')
        p.text(1091+524*ix/max(1,n-1),844,s,15,MUT,False,['start','middle','middle','end'][j])
    p.text(1000,908,t('报告时刻','Saved periods')+'   '+str(n)+'   /   '+str(step)+' s',16,MUT)
    p.text(1616,908,t('降雨总量  ','Rain total  ')+fmt(sys['report_rain_mm']['design'],3)+' mm',16,INK,True,'end')
    p.line([(62,950),(1618,950)],LINE)
    if vol['delta'] is not None and q['delta'] is not None and vol['delta']*q['delta']<0:
        p.text(64,985,t('系统径流总量与峰值的变化方向相反，请分别核对两项指标。','Review the design. System volume and peak runoff changed in opposite directions.'),19,BRICK,True)
        note_y=1016
    else:note_y=985
    p.text(64,note_y,t('削减率 =（基准值 − 设计值）÷ 基准值。基准为零时不计算比率。各区的峰值可能发生在不同时刻，不能相加。','Reduction = (base − design) / base. No ratio at zero base. Local peaks occur independently and must not be summed.'),17,INK,True,limit=1530)
    note=t('全程总量源于 RPT，峰值取 OUT 报告时刻。','Volumes use full-run RPT totals. Peaks use saved OUT samples.') if isfull else t('总量只对首末报告时刻之间的样本做梯形积分。','Volumes use trapezoidal integration between the first and last samples.')
    warnings=sum(i['level']=='warning' for i in r['issues'])
    note+=t('  对比提示 ','  Comparison warnings  ')+str(warnings)+t(' 项，详见 Comparison.json。','  ·  See Comparison.json.')
    p.text(64,note_y+38,note,16,MUT,False,limit=1530)
    return p

def save(r,folder):
    from exporter import safe
    with (folder/'Comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);keys=['base','design','delta','delta_pct','reduction','reduction_pct']
        wr.writerow(['kind','id','measure','unit',*keys])
        def metric(kind,k,label,unit,q):
            wr.writerow([kind,safe(k),label,unit,*[q[x] for x in keys]])
        for k,s in r['sub'].items():
            for m in ['peak','volume_m3','report_volume_m3']:metric('sub',k,m,r['flow'] if m=='peak' else 'm³',s[m])
        for tag in ('runoff','outflow','flooding'):
            for m in ('peak','volume_m3'):metric('system',tag,m,r['flow'] if m=='peak' else 'm³',r['system'][tag][m])
        metric('system','runoff','report_volume_m3','m³',r['system']['report_volume_m3'])
    (folder/'Comparison.json').write_text(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2),'utf8')

