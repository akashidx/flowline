"""Same-scale comparison of multiple simulated site interventions. All placements are conceptual."""
import math
from sheet import Sheet,fit
ink='#133b38';sub='#47635e';grid='#c6d9d0';tint='#f4f6f0';green='#087d70';orange='#d66a2b';blue='#335e87'
WORK_COLORS={'deseal':'#cf612d','rg':'#087969'}
def points(page):
    return [pt for ring in page['map']['rings'].values() for pt in ring]

def frame(pts,rect):
    x,y,w,h=rect
    xl,xh=min(p[0]for p in pts),max(p[0]for p in pts)
    yl,yh=min(p[1]for p in pts),max(p[1]for p in pts)
    k=min(w/max(.001,xh-xl),h/max(.001,yh-yl))
    def project(p):return (x+w/2+(p[0]-(xl+xh)/2)*k,y+h/2-(p[1]-(yl+yh)/2)*k)
    return project,k

def map_view(page,proof,option,rect,col):
    x,y,w,h=rect
    active={r['id'] for r in option['layout']['rows']}
    frozen=set(proof['capacity']['protected'])
    page.r(x,y,w,h,tint,g=2)
    fn,k=frame(points(proof),(x+14,y+12,w-28,h-49))
    labels=[]
    for key,pts in proof['map']['rings'].items():
        fill='#a9d7c1' if key in active else '#d4dbd9' if key in frozen else '#e0eae1'
        poly=list(map(fn,pts))
        page.poly(poly,fill,ink if key in active else '#94afa4',1.5 if key in active else .85)
        if len(proof['map']['rings'])<=32 and len(key)<=8:
            left,right=min(p[0] for p in poly),max(p[0] for p in poly)
            top,base=min(p[1] for p in poly),max(p[1] for p in poly)
            cx=(left+right)*.5;cy=(base+top)*.5
            def inside(x0,y0):
                count=0
                for u,v in zip(poly,poly[1:]+poly[:1]):
                    if (u[1]>y0)!=(v[1]>y0) and x0<(v[0]-u[0])*(y0-u[1])/(v[1]-u[1])+u[0]:count+=1
                return count%2
            from storm_plate import _ems
            wide=max(10,7*_ems(key,key in active)+2)
            places=[(cx,ly)for ly in ([cy,top+17,base-18] if key not in active else [top+16,base-17])]
            if key in active:
                # Try the wide shoulders of an irregular site before hiding its label.
                places.extend((left+u*(right-left),top+v*(base-top))
                              for v in (.28,.72,.38,.62,.5,.2,.8) for u in (.5,.37,.63,.26,.74,.19,.81))
            candidates=[(lx,ly) for lx,ly in places if all(inside(lx+ax,ly+ay)
                         for ax in (-wide,0,wide) for ay in (-10,0,10))]
            if candidates:labels.append((key,wide,candidates))
    for block in proof['map']['exclusions']:
        page.poly(list(map(fn,block)),'#c7c8c4','#888f8d')
    by_method=any(opt['score']['kind']=='mixed' for opt in proof['options'])
    forbidden=[]
    for row in option['layout']['rows']:
        if by_method:col=WORK_COLORS[row.get('kind',option['score']['kind'])]
        for p in row['parts']:
            poly=list(map(fn,p['xy']))
            page.poly(poly,col,ink,.9,g=4)
            forbidden.append((min(v[0] for v in poly)-12,min(v[1] for v in poly)-12,
                              max(v[0] for v in poly)+12,max(v[1] for v in poly)+12))
            # Outline small sites for legibility, preserving the true footprint.
            if math.sqrt(p['area_m2'])*k<18:
                cx=sum(q[0]for q in poly)/len(poly);cy=sum(q[1]for q in poly)/len(poly)
                page.circle(cx,cy,11,None,col,1.5,5)
    for key,wide,candidates in sorted(labels,key=lambda z:z[0] not in active):
        for cx,cy in candidates:
            if any(a-wide<=cx<=b+wide and bottom-9<=cy<=top+9 for a,bottom,b,top in forbidden):continue
            page.text(cx,cy+5,key,14,ink if key in active else sub,key in active,'middle',7)
            forbidden.append((cx-wide,cy-10,cx+wide,cy+10))
            break
    m=10**math.floor(math.log10(90/k))
    n=m*next(i for i in [5,2,1] if i*m*k<=90)
    page.line([(x+16,y+h-23),(x+16,y+h-18),(x+16+n*k,y+h-18),(x+16+n*k,y+h-23)],ink,1.5)
    page.text(x+24+n*k,y+h-14,f'{n:g} m',13,ink)
    page.text(x+w-16,y+h-14,' · '.join(sorted(active)),15,ink,True,'end',limit=w-196)

def _inset(s,proof,opt,key,x,t):
    # Local footprints are enlarged independently and use their own metric scales.
    row=max((z for z in opt['layout']['rows'] if z['kind']==key),key=lambda z:z['area_m2'])
    attrs=next(z for z in opt['score']['plan']['rows'] if z['id']==row['id'])
    boundary=proof['map']['rings'][row['id']]
    fn,k=frame(boundary,(x+15,360,218,213))
    color=WORK_COLORS[key]
    title=t('去硬化','Depaving') if key=='deseal' else t('雨水花园','Rain garden')
    s.r(x,299,455,348,'#edf3ec',g=2)
    s.text(x+18,333,row['id']+' / '+title,21,ink,True,limit=295)
    s.text(x+437,333,t('局部放大','LOCAL PLAN'),14,sub,True,'end')
    s.poly(list(map(fn,boundary)),'#d2e6db',sub,1.6)
    for part in row['parts']:s.poly(list(map(fn,part['xy'])),color,ink,1.2,g=4)
    gap=min(p['clearance_m']for p in row['parts'])
    fmt=lambda v:f'{v:.2f}%'
    data=[(t('水平占地','Footprint'),f"{row['area_m2']:,.2f} m²"),
          (t('最小净距','Min. clearance'),f'{gap:,.2f} m'),
          (t('不透水率','Impervious'),fmt(attrs['before'])+' → '+fmt(attrs['after'])) if key=='deseal'
          else (t(f"{attrs['units']} 单元 · 单元面积",f"Unit area · {attrs['units']} units"),f"≈ {attrs['unit_area_m2']:.2f} m²")]
    for i,(label,num) in enumerate(data):
        y=388+i*69
        s.text(x+253,y,label,15,sub)
        s.text(x+253,y+27,num,19,color,True,limit=186)
    n=10**math.floor(math.log10(95/k));n*=next(i for i in [5,2,1] if i*n*k<=95)
    s.line([(x+19,608),(x+19,614),(x+19+n*k,614),(x+19+n*k,608)],ink,1.5)
    s.text(x+28+n*k,618,f'{n:g} m',14,ink)
    s.text(x+435,618,t('该措施最大分区','Largest zone by work area'),14,sub,False,'end')

def _ids(options):
    ids=[v['score']['id'] for v in options]
    for length in range(8,17):
        short=[s[:length] for s in ids]
        if len(set(short))==len(ids):return short
    raise ValueError('Duplicate option key')

def _bands(proof,width):
    # Only compare coincident engine samples. The display polylines can be thinned
    # independently and must never be subtracted from one another.
    data=proof.get('timeseries')
    if not data or proof.get('volume_only'):return {},0
    base=proof['selection']['baseline']
    ref=data['baseline'];n=len(ref)
    if n!=base['n'] or n<2:raise ValueError('Mismatched reference length')
    from datetime import datetime,timedelta
    start=datetime.fromisoformat(base['first'])
    def stamp(i):return (start+timedelta(seconds=i*base['step_s'])).isoformat()
    if stamp(n-1)!=base['last']:raise ValueError('Mismatched end time')
    count=min(n,max(2,int((width-18)/3)))
    bands={};extent=0
    for opt in proof['options']:
        row=opt['score'];key=row['id'];design=row['design']
        if any(design[k]!=base[k] for k in ('n','first','last','step_s','flow')):raise ValueError('Mismatched report axis')
        run=data['designs'][key]
        if len(run)!=n:raise ValueError('Mismatched option length')
        low=high=0.;lo=hi=None
        bins=[[0.,0.] for _ in range(count)]
        for i,(qref,q) in enumerate(zip(ref,run)):
            d=q-qref
            if not math.isfinite(d):raise ValueError('Non-finite runoff')
            j=round((count-1)*i/(n-1))
            if d<low:low=d;lo=stamp(i)
            if d>high:high=d;hi=stamp(i)
            if d<bins[j][0]:bins[j][0]=d
            if d>bins[j][1]:bins[j][1]=d
        bands[key]=(bins,(low,lo),(high,hi))
        extent=max(extent,abs(low),high)
    return bands,extent

def _delta_strip(s,x,width,band,extent,clock,unit,t):
    rows,low,high=band
    mid=954;pitch=(width-18)/(len(rows)-1);bw=min(11,pitch*.76)
    # A single symmetric, linear scale for all columns. Do not inflate small changes.
    for j,(a,b) in enumerate(rows):
        cx=x+9+j*pitch
        up=25*b/(extent or 1);down=-25*a/(extent or 1)
        if up>0:s.r(cx-bw/2,mid-up,bw,up,'#bd4f21',g=6)
        if down>0:s.r(cx-bw/2,mid,bw,down,'#067769',g=6)
    s.line([(x,mid),(x+width,mid)],'#8aa29c',.8)
    for i,(v,when) in enumerate((low,high)):
        tone=['#09675d','#a3421c'][i]
        label=[t('未出现下降','No decrease'),t('未出现增加','No increase')][i]
        if when:
            val=f'{abs(v):,.2f}' if abs(v)>=.01 else f'{abs(v):.3g}'
            label=clock(when)+' '+('−' if v<0 else '+')+val+' '+unit
            cx=x+9+next(j for j,z in enumerate(rows) if z[i]==v)*pitch
            cy=mid-v*25/extent
            dy=-1 if i else 1
            s.poly([(cx-5,cy+dy),(cx+5,cy+dy),(cx,cy+8*dy)],tone,g=6)
        from storm_plate import _ems
        if _ems(label,True)*13>width*.48:
            label=clock(when)+' '+f'{v:+.3g}'.replace('-','−')+' '+unit
        size=min(16,math.floor(.48*width/_ems(label,True)))
        s.text(x+(width if i else 0),1008,label,size,tone,True,'end' if i else 'start')

def overview(proof,lang='zh'):
    options=proof['options']
    if not options:raise ValueError('No feasible alternatives')
    t=lambda zh,en:en if lang=='en' else zh
    s=Sheet(t('雨洪设计方案比选','Stormwater options'))
    s.r(0,0,1680,1188,'#fdfcf7',g=1)
    s.text(54,53,'FLOWLINE / SITE DESIGN '+proof['selection']['baseline']['source'].upper(),16,green,True)
    volume=proof.get('volume_only',False)
    title=t('场地改造与地表径流总量','Surface runoff and land use') if volume else t('同一场雨，怎样使用有限的场地？','One storm, limited space')
    if proof.get('storms'):title=t('跨场入选方案 · 工程原雨表现','Shortlist · Project storm results')
    if proof.get('revised'):title=t('改绘后落位 · 分区和面积保持不变','Revised locations · Same areas and zones')
    s.text(52,115,title,43,ink,True)
    selected=proof['selection'];base=selected['baseline'];unit={'LPS':'L/s','CMS':'m³/s','MLD':'ML/d','CFS':'ft³/s','MGD':'MGD','GPM':'GPM'}[selected['flow']]
    s.text(1625,52,t('概念选址 / 已完成模拟','CONCEPT SITES / SIMULATED')+f" {proof['computed']} / {proof['generated']}",16,sub,True,'end')
    s.text(1625,111,t('可用面积上限','Area limit')+f" {proof['budget_m2']:,.2f} m²",28,ink,True,'end')
    s.line([(54,144),(1626,144)],ink,2)
    labels=[(t('基准降雨','Storm'),f"{base['rain_mm']:g} mm"),(t('现状径流峰值','Peak runoff'),f"{base['peak']:,.2f} {unit}"),
            (t('现状径流总量','Total runoff'),f"{base['volume_m3']:,.1f} m³"),(t('报告间隔','Interval'),f"{base['step_s']} s")]
    if volume:
        labels[0]=(t('累计降雨','Rainfall'),f"{base['rain_mm']:,.3f} mm")
        labels[1]=(t('筛选指标','Screen'),t('减量与占地','Volume & area'))
    for j,(name,v) in enumerate(labels):
        px=55+j*412
        s.text(px,187,name,17,sub);s.text(px+(120 if lang=='zh' else 137),187,v,20,ink,True)
    roles={'peak':t('削峰优先','Peak reduction'),'volume':t('减量优先','Volume reduction'),'balanced':t('综合平衡','Balanced'),'least_area':t('少占地','Compact footprint'),'alternative':t('另一种布局','Alternative layout')}
    width=(1572-30*(len(options)-1))/len(options)
    short=_ids(options)
    bands,extent=_bands(proof,width)
    def clock(v):
        end=19 if base['step_s']%60 or base['first'][17:19]!='00' else 16
        return v[5:end].replace('T',' ') if base['first'][:10]!=base['last'][:10] else v[11:end]
    for i,opt in enumerate(options):
        col=[green,blue,orange][i];x=54+i*(width+30);right=x+width
        row=opt['score'];before=row['baseline'];after=row['design'];plan=row['plan']
        method=t('雨水花园','Rain gardens') if row['kind']=='rg' else t('去硬化','Depaving')
        if row['kind']=='mixed':method=t('组合措施','Mixed measures')
        s.r(x,224,width,5,col,g=2)
        s.text(x,262,'0'+str(i+1)+' '+roles[opt['role']],26,col,True)
        s.text(right,262,method,19,ink,True,'end')
        s.text(x,285,'ID '+short[i],15,sub,True)
        if len(options)==1 and row['kind']=='mixed' and proof.get('storms'):
            map_view(s,proof,opt,(x+472,299,width-944,348),col)
            _inset(s,proof,opt,'deseal',x,t)
            _inset(s,proof,opt,'rg',right-455,t)
        else:map_view(s,proof,opt,(x,299,width,348),col)
        s.text(x,698,f"{row['area_m2']:,.2f} m²",31,ink,True)
        n=len(plan['rows'])
        count=t(f'{n} 个分区',f'{n} zone'+('s' if n!=1 else ''))
        if row['kind']=='rg':
            units=sum(v['units'] for v in plan['rows'])
            count+=t(f' / {units} 个单元',f' / {units} units')
        if row['kind']=='mixed':
            for j,(key,label) in enumerate((('deseal',t('去硬化','Depaving')),('rg',t('雨水花园','Rain garden')))):
                entries=[v for v in plan['rows'] if v['method']==key]
                amount=math.fsum(v['area_m2'] for v in entries)
                if len(entries)==1 and len(entries[0]['id'])<=5 and (lang=='zh' or key=='deseal'): label=entries[0]['id']+' '+label
                y=675+24*j
                s.r(right-247,y-12,14,12,WORK_COLORS[key],g=4)
                s.text(right-221,y,label,16,ink,True,limit=117)
                s.text(right,y,f'{amount:,.2f} m²',16,ink,True,'end',limit=110)
        else:s.text(right,697,count,16,sub,False,'end')
        s.line([(x,718),(right,718)],grid)
        if volume:
            s.text(x,758,t('地表径流总量','Surface runoff'),18,sub)
            s.text(right,758,f"{after['volume_m3']:,.1f} m³",24,ink,True,'end')
            s.text(x,806,t('较现状减少','Reduction'),18,sub)
            s.text(right,806,f"{row['volume_drop_m3']:,.1f} m³ / {row['volume_reduction_pct']:.2f}%",22,col,True,'end')
            for k,(v,label,color) in enumerate([(base['volume_m3'],t('现状','Reference'),'#7f9892'),(after['volume_m3'],t('改造','Proposed'),col)]):
                y=859+52*k
                s.text(x,y+13,label,15,sub)
                s.r(x+110,y,width-110,16,'#e6ebe5')
                s.r(x+110,y,(width-110)*v/base['volume_m3'],16,color)
            s.text(x,986,t('模拟时段','Period'),15,sub)
            s.text(right,986,proof['timing']['sim_start'][:10]+' — '+proof['timing']['sim_end'][:10],16,ink,True,'end')
            continue
        for j,(label,k,v,delta) in enumerate([(t('径流峰值','Peak'),unit,after['peak'],row['peak_drop']),
                                (t('径流总量','Volume'),'m³',after['volume_m3'],row['volume_drop_m3'])]):
            y=751+j*40
            s.text(x,y,label,17,sub)
            s.text(x+width*.63,y,f'{v:,.2f} {k}',21,ink,True,'end')
            diff=f'−{delta:,.2f}' if delta>0 else f'+{-delta:,.2f}' if delta<0 else '0'
            if j and not row['volume_resolved']:diff=t('接近舍入量','Near rounding')
            else:diff+=' '+k
            s.text(right,y,diff,18,col,True,'end')
        pts=opt['curve'];qmax=base['peak'] or 1
        bottom=893 if bands else 976
        height=58 if bands else 132
        def curve(ps):
            return [(x+9+(width-18)*a/(base['n']-1),bottom-height*q/qmax)for a,q in ps]
        s.text(x,822,t('系统径流','System runoff')+' / '+unit,14,sub)
        s.text(right,822,t('峰时 ','Peak ')+(clock(after['peak_time']) if after['peak_time'] else '—'),14,ink,False,'end')
        s.line([(x,bottom),(right,bottom)],grid,1)
        s.line([(x,bottom-height/2),(right,bottom-height/2)],'#e0e8e3',1)
        s.line(curve(proof['baseline_curve']),'#b6c7c0',5)
        s.line(curve(pts),col,2.2)
        if after['peak_report']:
            a,b=curve([(after['peak_report']-1,after['peak'])])[0]
            s.circle(a,b,5,col,'white',1.2,6)
        s.text(x,bottom+22,clock(base['first']),14,sub)
        s.text(right,bottom+22,clock(base['last']),14,sub,False,'end')
        if bands:
            sign=f'±{extent:.4g}' if extent else '0'
            s.text(x+width/2,915,'ΔQ / '+sign+' '+unit,14,ink,True,'middle')
            _delta_strip(s,x,width,bands[row['id']],extent,clock,unit,t)
    s.line([(54,1021),(1626,1021)],ink,1.3)
    s.text(54,1054,t('图例','KEY'),15,ink,True)
    for i,(color,label) in enumerate([('#a9d7c1',t('实施分区','Target zone')),('#d4dbd9',t('禁改区','Exclusion')),('#7f9892',t('现状','Reference')) if volume else ('#b6c7c0',t('现状过程线','Reference curve'))]):
        x=165+i*215;s.r(x,1042,26,11,color);s.text(x+37,1054,label,15,sub)
    if any(opt['score']['kind']=='mixed' for opt in options):
        for i,(key,label) in enumerate((('deseal',t('去硬化','Depaving')),('rg',t('雨水花园','Rain garden')))):
            x=810+i*183;s.r(x,1042,26,11,WORK_COLORS[key]);s.text(x+37,1054,label,15,sub)
        label=t('各局部图独立标尺，细圈提示总图位置。','Each local plan has its own scale.') if len(options)==1 and proof.get('storms') else t('同图尺对照，细圈提示小面积。','Same scale. Rings mark small sites.')
        s.text(1625,1054,label,16,sub,False,'end',limit=446)
    else:s.text(1625,1054,t('各列使用相同图尺。彩色面为候选范围，细圈提示小面积。','Maps share a scale. Outlined circles locate small footprints.'),16,sub,False,'end')
    s.text(54,1088,t('按整场报告的地表径流量和占地比较。单列的设施暗排不计入。本组时间分辨率不支持削峰评估。','Full-run surface runoff excludes separately reported drains. The time resolution does not support a peak assessment.') if volume else t('削峰比较已保存的报告步。总量取 RPT 地表径流，不计单列的设施暗排。负数表示减少，面积为措施占地。','Peaks use saved reports. RPT surface runoff excludes separately reported drains. Negative differences are reductions. Areas show footprints.'),16,ink)
    if bands:
        s.text(54,1111,t('ΔQ 为同时刻方案减现状，各栏量程一致。三角标出最大减幅与增幅，下方标注首次出现的时刻。密集数据分段保留双向极值。','ΔQ = design − reference at each saved step, same scale. Triangles mark the greatest decrease and increase with first times below. Bins keep both extremes.'),15,ink)
    note_y=1134 if bands else 1144
    if proof.get('storms'):s.text(54,note_y,t('入选依据为多场次最低改善幅度与占地。图中读数和过程线仅对应工程原雨。概念位置需现场复核。','Worst-case improvements and area determine selection. Figures and curves use project rain only. Verify sites in the field.'),16,sub)
    else:s.text(54,note_y,t('仅在已计算的候选中筛选。选址按地块边界、退界与禁区推算，需另核铺装、地下管线和实际入渗。','This shortlist covers the tested choices only. Check pavement, underground services and site infiltration before detailed design.'),16,sub)
    audits=[h.get('audit',{}) for h in [proof['hydraulic']]+[op['hydraulic'] for op in options]]
    if proof.get('revised') and any(a.get('warnings') for a in audits):
        s.text(54,1157 if bands else 1170,t('原模拟存在需核查的提示，详见同目录 Simulation.json。改绘位置未改变模型参数。','See Simulation.json for warnings from the original run. No hydrological input changed.'),14,'#985129',True)
    elif any(a.get('warnings') for a in audits):
        s.text(54,1157 if bands else 1170,t('模拟存在需核查的提示，详见 Choices.json 及 SWMM 运行报告。','Review the model warnings in Choices.json and the SWMM run reports.'),14,'#985129',True)
    return s
