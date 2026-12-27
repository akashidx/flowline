"""A3 evidence sheet for the shortlisted layouts on calendar storms.
Data flow is one-way, from registered models and summaries into figures.
"""
import math,json
from collections import OrderedDict
from datetime import datetime,timedelta
from change_plate import _Plate,pdf_book,save_editable_psd,DPI,_width
from plan_session import guard
import folio_relief

INK='#102f30'
GREY='#536c6a'
GRID='#cbd6ce'
RAIN='#598ba7'
BLUE='#325f7a'
PALETTE=('#586865','#007973','#bd4a1f','#624c8a')
UNITS={'LPS':'L/s','CFS':'ft³/s','CMS':'m³/s','GPM':'US gal/min','MGD':'MGD','MLD':'ML/d'}


def _require(ok):
    guard(ok,'综合展板与试算记录不符，请重算后再导出。','The overview and the storm checks disagree. Recompute before exporting.')


def _pairs(proof,plots):
    report=proof['storms']
    events=report['events']
    options=report['options']
    base=report['references']
    step=report['report_s']
    g=events[0]['grid']
    hours=g['tail']+g['span']
    n=proof['timing']['n']
    _require(2<=len(events)==len(base)<=4 and 1<=len(options)==len(proof['options'])<=3 and
             base[0]['input_sha256']==proof['source_sha256'] and report['flow'] in UNITS and
             n>=2 and step>0 and n*step<=3600*hours<(n+1)*step and step==proof['timing']['step_s'])
    for o,data in zip(options,proof['options']):
        s=data['score']
        _require(o['eligible'] and o['id']==s['id'] and o['kind']==s['kind'] and
                 o['area_m2']==s['area_m2'] and len(o['cells'])==len(events) and
                 o['cells'][0]['input_sha256']==s['input_sha256'] and
                 all(cell and cell['pass_goal'] for cell in o['cells']) and
                 o['worst_peak_pct']==min(c['peak_pct'] for c in o['cells']) and
                 o['worst_lower_pct']==min(c['lower_pct'] for c in o['cells']))
    rows=[]
    for i,e in enumerate(events):
        grid=e['grid']
        _require(e['step_s']==3600 and len(e['values'])==g['span'] and
                 all(grid[k]==g[k] for k in ('tail','span','lon','lat','source')) and
                 math.isclose(math.fsum(e['values']),e['rain_mm'],abs_tol=1.e-7))
        start=datetime.fromisoformat(grid['label'])
        checks=[base[i]]+[o['cells'][i] for o in options]
        encoded=[]
        for cell in checks:
            xy=plots.get(cell['input_sha256'])
            _require(xy and xy[0][0]==0 and xy[-1][0]==n-1 and
                     all(math.isfinite(v) and v>=0 for _,v in xy) and
                     all(a[0]<b[0] for a,b in zip(xy,xy[1:])) and
                     max(v for _,v in xy)==cell['peak'])
            at=next(j for j,v in xy if v==cell['peak'])
            if cell['peak']>0:_require(start+timedelta(seconds=step*(at+1))==datetime.fromisoformat(cell['peak_time']))
            encoded.append(dict(input_sha256=cell['input_sha256'],peak=cell['peak'],peak_time=cell['peak_time'],
                                points=[[(j+1)*step,v] for j,v in xy]))
        rows.append(dict(letter='ABCD'[i],start=grid['label'],rain_mm=e['rain_mm'],hourly_mm=e['values'],curves=encoded))
    return rows


def _number(a,d=2):
    if 0<abs(a)<10**(-d) or abs(a)>=1.e6:return f'{a:.3g}'
    return f'{a:.{d}f}'.rstrip('0').rstrip('.')


def _upper(value):
    k=10.**math.floor(math.log10(value))
    return next(t*k for t in (1,1.2,1.5,2,2.5,3,4,5,6,8,10) if t*k>=value)


def _low(o,metric):
    cells=o['cells']
    val=min(v[metric]for v in cells)
    return val,''.join('ABCD'[j]for j,v in enumerate(cells)if v[metric]==val)


def _percent(v):
    return ('<0.01' if 0<v<.005 else '>−0.01' if -.005<v<0 else f'{v:.2f}')+'%'


def _reading(rows,opts,tr):
    pairs=[(l,h)for l in rows for h in rows if l['rain_mm']<h['rain_mm'] and l['curves'][0]['peak']>h['curves'][0]['peak']*1.05]
    if pairs:
        a,b=max(pairs,key=lambda p:p[0]['curves'][0]['peak']/p[1]['curves'][0]['peak'])
        x,y=a['letter'],b['letter']
        ratio=_number(a['curves'][0]['peak']/b['curves'][0]['peak'])
        return tr(f'{x} 场的雨比 {y} 场少，现状径流峰值却是它的 {ratio} 倍。',f'Less rain in {x} than in {y}, yet the baseline runoff peak was {ratio}× as high.')
    val,letter=_low(opts[0],'peak_pct')
    if val>0:
        return tr(f'在所选各场雨中，方案 01 的削峰率最低为 {_percent(val)}。',f'Across these storms, the smallest peak cut by plan 01 was {_percent(val)}.')
    return tr('各场雨均按原日期独立计算，与本场现状逐一配对。','Each storm starts independently and uses its own baseline.')

def _peak_text(value):
    return f'{value:.2f}' if .01<=value<1.e6 else _number(value,4)


def _chart(p,row,i,count,scales,unit,tr):
    # Reserve the same gutter on every row. Never crop a numeric label.
    ticks=(_number(v,4)for v in (scales['mm'],scales['runoff'],scales['runoff']*.5))
    x=max(998,954+math.ceil(max(_width(s,13,False)for s in ticks)))
    u=1440
    stride=731/count
    head=337+i*stride
    top=head+16
    floor=head+stride-56
    height=floor-top
    rainheight=height*.21
    flowheight=height*.59
    hours=scales['hours']
    dx=(u-x)/hours
    k=flowheight/scales['runoff']
    label=p.words
    label(x,head,row['letter'],20,PALETTE[1],True)
    label(x+33,head,row['start'].replace('T','   '),18,INK,True)
    label(u,head,f"{row['rain_mm']:.4f} mm",17,BLUE,True,'end',178)
    label(1622,head,tr('峰值   ','Peak   ')+unit,15,GREY,True,'end',158)
    a=x+dx*len(row['hourly_mm'])
    p.r(a,top,u-a,height,'#e3eee5',g=2)
    def line(y,colour=GRID,left=x,right=u):
        p.line([(left,y),(right,y)],colour,1,g=3)
    for z in (1,.5,0):
        q=z*scales['runoff']
        y=floor-k*q
        label(x-8,y+4,_number(q,4),13,GREY,False,'end')
        line(y)
    line(top)
    for h,value in enumerate(row['hourly_mm']):
        if value:p.r(x+dx*h,top,.88*dx,rainheight*value/scales['mm'],RAIN,g=5)
    for z in (0,1):
        y=top+rainheight*z
        label(x-8,y+4,_number(z*scales['mm'],4),13,BLUE,False,'end')
        line(y,BLUE,x-4,x+4)
    for h in sorted({0,hours,len(row['hourly_mm']),len(row['hourly_mm'])//2}):
        align='start' if h==0 else 'end' if h==hours else 'middle'
        label(x+dx*h,floor+20,str(h)+' h',13,GREY,False,align)
    n=len(row['curves'])
    for j,series in enumerate(row['curves']):
        colour=PALETTE[j]
        points=[(x+dx*t/3600,floor-v*k) for t,v in series['points']]
        sw=1.65+.63*(n-j-1)
        p.line(points,colour,sw,g=5)
        by=top+(j+.5)*height/n+6
        label(1466,by,tr('现状','Base')if j==0 else f'{j:02d}',14,colour,True)
        value=series['peak']
        word=_peak_text(value)
        label(1622,by+1,word,21 if count==4 else 23,colour,True,'end',108)
    if max(s['peak'] for s in row['curves'])<.09*scales['runoff']:
        hint=tr('同尺度下曲线贴近零线，请读右侧峰值。','Near the shared baseline. Use the peaks at right.')
        label(x+8,floor-.35*flowheight,hint,14,GREY,False,'start',u-x-18)
    if i+1<count:line(floor+36,GRID,956,1622)


def _left(p,proof,tin,lang,tr):
    opts=proof['storms']['options']
    areas=proof['capacity']['area_m2']
    n=len(opts)
    names={'rg':tr('雨水花园','Rain gardens'),'deseal':tr('硬地改绿','Depaving'),'mixed':tr('花园与硬地改绿','Gardens + depaving')}
    roles={'peak':tr('削峰优先','Peak control'),'volume':tr('减量优先','Runoff volume'),
           'least_area':tr('节地优先','Compact footprint'),'balanced':tr('均衡','Balanced'),'alternative':tr('备选','Alternative')}
    label=p.words
    first=opts[0]
    h={1:527,2:446,3:413}[n]
    y=h+364
    c=PALETTE[1]
    label(58,286,'01    '+names[first['kind']]+'    /    '+_number(first['area_m2'])+' m²',27,c,True,'start',603)
    label(904,286,roles[first['role']],18,c,True,'end',234)
    def mapview(j,box):
        o=opts[j];detail=proof['options'][j]
        info=folio_relief.render(p,box,tin,proof['map']['rings'],detail['layout']['rows'],PALETTE[j+1],lang,detailed=j==0,mark_types=mixed)
        _require(info['total'] and not info['skipped'] and
                 math.isclose(math.fsum(info['areas_m2'].values()),o['area_m2'],abs_tol=.01,rel_tol=1.e-6))
        return dict(column=f'{j+1:02d}',id=o['id'],role=o['role'],kind=o['kind'],area_m2=o['area_m2'],drawing=info,
                    minimum_peak_pct=_low(o,'peak_pct'),minimum_volume_bound_pct=_low(o,'lower_pct'))
    mixed=any(o['kind']=='mixed' for o in opts)
    records=[mapview(0,(54,343,852,h))]
    nz=records[0]['drawing']['total']
    pct=_percent(first['area_m2']*100/areas)
    key=tr(f'{nz} 个分区    /    占模型总汇水面积的 {pct}',f'{nz} catchment'+('s' if nz!=1 else '')+f'    /    {pct} of the modeled drainage area')
    label(58,322,key,17,GREY,False,'start',432)
    if mixed:
        for x,icon,caption in ((564,'circle',tr('雨水花园','Rain garden')),(726,'square',tr('硬地改绿','Depaving'))):
            if icon=='circle':p.circle(x,316,5,INK,g=6)
            else:p.r(x-5,311,10,10,INK,g=6)
            label(x+16,322,caption,16,INK,True)
    p.line([(58,y),(904,y)],GRID,1)
    if n>1:
        width=248 if n==2 else 192
        for j in range(1,n):
            o=opts[j]
            x=58+(j-1)*(width+18)
            colour=PALETTE[j+1]
            label(x,y+39,f'{j+1:02d}   '+names[o['kind']],19,colour,True,'start',width+6)
            label(x,y+67,_number(o['area_m2'])+' m²',17,INK,True,'start',width)
            label(x,y+91,roles[o['role']],15,GREY,False,'start',width)
            records.append(mapview(j,(x-3,y+97,width+6,102 if n==2 else 136)))
        label(58,1033,tr('小图另定比例，详见各案平面。','Insets at separate scales. See plans.'),13,GREY,False,'start',399)
    x={1:58,2:404,3:525}[n]
    span=(915-x)/2
    if n>1:p.line([(x-67,y+23),(x-67,1035)],GRID,1)
    if n==3:
        x=536;span=197
    size={1:47,2:33,3:28}[n]
    label(x,y+39,tr('最低削峰率','Min. peak cut'),17,INK,True)
    label(x+span,y+39,tr('最低减量下限','Min. volume bound'),17,INK,True,'start',span-7)
    for j,o in enumerate(opts):
        b=y+{1:110,2:107,3:95}[n]+j*(64 if n==2 else 53)
        if n>1:label(x-48,b-3,f'{j+1:02d}',17,PALETTE[j+1],True)
        for d,key in enumerate(('peak_pct','lower_pct')):
            a=x+d*span
            val,letters=_low(o,key)
            unresolved=d==1 and val<=0
            copy=tr('未证实','Unresolved') if unresolved else _percent(val)
            sz=min(size,25 if unresolved else size)
            room=span-40-_width(letters,15)
            sz=min(sz,max(13,round(sz*(room-4)/_width(copy,sz),1)))
            label(a,b,copy,sz,GREY if unresolved else PALETTE[j+1],True,'start',room)
            ax=a+min(room,_width(copy,sz))+13
            label(ax,b-3,letters,15,GREY,True)
    label(x,1033,tr('字母标出最低值所在场次。','Letters flag the minimum in each column.'),14,GREY,False,'start',903-x)
    return records

def overview(search,lang):
    proof=search.proof
    report=proof['storms']
    opts=report['options']
    rows=_pairs(proof,search.folio_plots)
    ground=getattr(search,'ground_source',None)
    if ground:_require(ground['reference']==proof['source_sha256'] and proof['map']['scale']==1)
    count=len(rows)
    g=report['events'][0]['grid']
    def tr(zh,en):return en if lang=='en' else zh
    ch='两三四'[count-2]
    title=tr('一片场地，'+ch+'场雨','One site, '+['two','three','four'][count-2]+' storms')
    p=_Plate(title)
    p.groups=OrderedDict(zip(('01 Paper','02 Terrain','03 Contours','04 Designs','05 Storms','06 Leaders','07 Type'),p.groups.values()))
    label=p.words
    def rule(y,c=GRID,w=1):p.line([(58,y),(1622,y)],c,w)
    rule(51,INK,2)
    label(58,89,tr('雨洪方案比选    /    2025','STORMWATER DESIGN    /    2025'),18,PALETTE[1],True)
    label(58,163,title,60,INK,True,'start',856)
    label(60,211,_reading(rows,opts,tr),20,GREY,False,'start',856)
    for j,(tag,val) in enumerate([
      (tr('汇水面积   ha','Area   ha'),_number(proof['capacity']['area_m2']/1.e4,3)),
      (tr('生成布局','Generated'),str(report['generated'])),
      (tr('候选 × 场次','Plans × storms'),f"{len(report['rows'])} × {count}"),
      (tr('代表方案','Shown'),str(len(opts)))]):
        x=980+170*j
        label(x,109,tag,16,GREY,True,'start',148)
        label(x,176,val,42,INK,True,'start',148)
    rule(240)
    p.line([(935,269),(935,1039)],GRID,1)
    records=_left(p,proof,ground and ground['tin'],lang,tr)
    scales=dict(hours=g['tail']+g['span'],mm=_upper(max(max(row['hourly_mm']) for row in rows)),
                runoff=_upper(max(c['peak']for row in rows for c in row['curves'])))
    unit=UNITS[report['flow']]
    label(987,286,tr('同尺度径流过程','Runoff profiles'),22,INK,True,'start',190)
    label(1622,286,tr(f'↓ 小时雨量 mm     ↑ 径流 {unit}     绿底为无雨尾段',f'↓ Hourly mm    ↑ {unit}    Green shading = dry tail'),15,GREY,False,'end',432)
    for i,row in enumerate(rows):_chart(p,row,i,count,scales,unit,tr)
    rule(1063,INK,2)
    uncertain=[f'{j:02d}'for j,o in enumerate(opts,1)if o['worst_lower_pct']<=0]
    if uncertain:
        keys=' / '.join(uncertain)
        foot=tr(f'方案 {keys} 部分场次的减量下限不大于零。考虑报告舍入后，无法确认每场都能减少径流总量。',f'{keys}  ·  A non-positive bound leaves some volume cuts uncertain after report rounding.')
    else:
        foot=tr('减量下限只考虑报告舍入。各场独立起算，尾段结束时设施仍可能蓄水。','Bounds cover rounding only. Each storm starts independently and may end with stored water.')
    values=report['references']+[cell for o in opts for cell in o['cells']]
    risk=any((cell['nc_pct']or 0)>0 for cell in values)
    if any('node_flooding' in c['warnings'] or (c['flood_m3'] or 0)>0 for c in values):
        foot+=tr('   /   有节点溢流，地表削峰不能说明内涝已消除。','   /   Check flooded nodes.')
    off=any('routing_off' in c['warnings']for c in report['references'])
    if risk:foot+=tr('   /   存在未收敛时步，请检查管网。','   /   Check non-converging steps.')
    elif off:foot+=tr('   /   未模拟管网输送。','   /   No routing.')
    if report['failures']:foot+=tr('   /   部分试算失败，详见 Checks.csv。','   /   Some trials failed. See Checks.csv.')
    label(58,1101,foot,16,INK,True,'start',1540)
    coord=f"{g['lon']:g}° E  {g['lat']:g}° N"
    source=f"NASA POWER · MERRA-2  {coord}   UTC+8"
    clock="SWMM 5.1.010    "+tr('报告步长 ','Report interval ')+str(report['report_s'])+' s'
    limits=tr('逐时再分析，独立时窗，非设计暴雨','Independent hourly reanalysis windows, no return period')
    label(58,1137,f'{limits}    /    {source}    /    {clock}',15,GREY,False,'start',1245)
    label(1622,1137,'FLOWLINE    /    '+proof['source_sha256'][:10].upper(),16,PALETTE[1],True,'end')
    meta=dict(schema='Flowline.overview/1',source_sha256=proof['source_sha256'],language=lang,
              timezone='UTC+8',grid=g['source'],lon=g['lon'],lat=g['lat'],report_s=report['report_s'],flow=report['flow'],
              units=unit,scales=scales,plans=records,storms=rows,
              notes='Curves ordered by reference then plan column. Each point is [elapsed seconds, system runoff]. Min/max per display bin for plotting only. Raw model output was used for scoring. Rain in mm by hour before the dry tail. Each storm starts independently.')
    return p,meta


def write(search,dest,lang,layers):
    page,receipt=overview(search,lang)
    (dest/'Overview.svg').write_text(page.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
    with page.pixels(DPI)as image:image.save(dest/'Overview.png',dpi=(DPI,DPI))
    pdf_book(dest/'Overview.pdf',[page])
    if layers:receipt['text_layers']=save_editable_psd(dest/'Overview.psd',page,DPI)
    (dest/'Overview.json').write_text(json.dumps(receipt,ensure_ascii=False,allow_nan=False,indent=1),'utf8')

def preview(search,lang):
    """Render only an in-memory drawing from this session's sealed search."""
    import io,base64
    guard(getattr(search,'folio_plots',None) and search.progress['stage']=='complete' and
          search.proof.get('storms',{}).get('count',0)>0 and search.proof['options'],
          '请先用两至四场格点雨筛选出可用方案。','Select a feasible set using two to four grid storms first.')
    page,receipt=overview(search,lang)
    buf=io.BytesIO()
    with page.pixels(DPI)as image:image.save(buf,'PNG')
    rows=[]
    for storm in receipt['storms']:
        rows.append(dict(letter=storm['letter'],date=storm['start'],rain=storm['rain_mm'],
            peak=_peak_text(storm['curves'][0]['peak']),time=storm['curves'][0]['peak_time']))
    ledger=[]
    for no,(o,d) in enumerate(zip(search.proof['storms']['options'],search.proof['options']),1):
        i=min(range(len(rows)),key=lambda i:o['cells'][i]['lower_pct'])
        cell=o['cells'][i]
        half=d['score']['baseline']['volume_quantum_m3']/2
        base=cell['base_volume_m3'];alt=cell['volume_m3']
        ledger.append(dict(number=f'{no:02d}',letter=rows[i]['letter'],half=_number(half,4),
             base=_number(base,3),design=_number(alt,3),low=_number(base-half,3),high=_number(alt+half,3),
             value=_percent(cell['volume_pct']),bound=_percent(cell['lower_pct']),unresolved=cell['lower_pct']<=0))
    return dict(image='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),ledger=ledger,
                unit=receipt['units'],rows=rows,top=343+{1:527,2:446,3:413}[len(receipt['plans'])])
