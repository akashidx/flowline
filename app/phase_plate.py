"""A3 phase sheet. Values come from paint_phase.run and its registered source mask."""
from __future__ import annotations
import base64, math
from collections import OrderedDict
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

from PIL import Image,ImageChops
from change_plate import _Plate, INK, ORANGE, WHITE, RULE, FADE, DPI
from sheet import pdf_book
from native_psd import save_editable_psd

JADE='#007369'
MINT='#d9ede5'
CLAY='#bc4b24'
RISK='#a02b22'
BASE='#334f69'
SKY='#e2ebed'
DASH='—'


def _num(v,d=2):
    if v is None:return DASH
    if not math.isfinite(v):raise ValueError('Invalid phase value / 分期数值无效')
    if not v:return '0'
    if abs(v)>=1.e9 or abs(v)<.5*10**(-d):return f'{v:.3g}'
    return f'{v:,.{d}f}'

def _pct(v,d=2):
    return _num(v,d)+'%' if v is not None else DASH

def _tested(v,key,limits):
    """A rounded label must not appear to pass a threshold that it misses."""
    if v is None:return DASH
    n=2 if key=='area' else 3
    limit=limits.get(key)
    unit='' if key=='area' else '%'
    if limit is not None and key=='area' and round(limit,2)!=limit:n=3
    if limit is not None and round(v,n)==limit and v!=limit:
        return ('< ' if v<limit else '> ')+f'{limit:,.{n}f}'+unit
    return _num(v,n)+unit

def _delta(row):
    return ('' if row['resolved'] else '≈ ')+_num(row['delta'],0)

def _q(s):
    return f"{s['quantum']:.6f}".rstrip('0').rstrip('.')

def _stamp(d):
    at=datetime.fromisoformat(d)
    return at.strftime('%Y-%m-%d %H:%M:%S' if at.second else '%Y-%m-%d %H:%M')

def _validate(s,info,pct):
    rows=s['rows']
    baseline=rows[0]
    chosen=next((r for r in rows if r['pct']==pct),None)
    valid=(type(pct) is int and pct>0 and chosen is not None and 2<=len(rows)<=6
           and [r['pct']for r in rows]==sorted({r['pct']for r in rows})
           and baseline['pct']==0 and rows[-1]['pct']<=100 and s['quantum']>0
           and s['source']==baseline['hash'] and s['assumption']==info['assumption']
           and s['assumption'] in ('uniform','targeted')
           and (not info.get('source') or s['source'].startswith(info['source']))
           and (not info.get('digest') or info['digest']==s['psd'])
           and s['sampled']>=2 and s['step']>0)
    if not valid:raise ValueError('Phase and drawing mismatch / 分期资料与画稿不符')
    if info.get('strength')==pct/100 and not math.isclose(info['totals']['removed_m2'],chosen['area'],abs_tol=1.e-6):
        raise ValueError('Selected area mismatch / 所选档面积不符')
    return rows,baseline,chosen


def _caption(p,x,index,s,limit):
    p.words(x,250,index,16,ORANGE,True)
    p.words(x+37,250,s,22,INK,True,limit=limit)

def _title(p,s,r,t):
    w=p.words
    p.r(0,0,14,1188,INK,g=6)
    p.r(0,0,14,201,ORANGE,g=6)
    w(54,43,'F L O W L I N E',14,INK,True)
    p.line([(187,30),(187,46)],RULE,1.5)
    w(205,43,'SURFACE DESIGN    /    PHASE STUDY',14,INK,True)
    top=t('同场雨量  ','Event  ')+_num(s['rain'],3)+' mm     /     '+t('报告步长  ','Report step  ')+str(s['step'])+' s     /     SWMM  5.1.010     /     A3'
    w(1625,43,top,15,INK,True,'end',896)
    p.line([(54,63),(1625,63)],INK,1.3)
    w(51,132,p.title,51,INK,True,limit=617)
    w(55,174,t('保持涂色范围不变，比较各档相对现状的地表径流。','Same paint extent. Surface runoff compared with existing cover.'),17,FADE,False,limit=620)
    p.r(710,85,124,96,INK,g=4)
    w(772,113,t('所选份额','Selected'),16,WHITE,True,'middle',112)
    w(772,160,str(r['pct'])+'%',34,WHITE,True,'middle',116)
    # Volumes in cubic metres, including US-unit projects.
    is_volume=s['coarse']
    limits=_targets(s)
    centre=(t('径流总量','Runoff volume')+'  /  m³',_num(r['volume'],0)) if is_volume else (
            t('报告峰值降幅','Peak reduction'),_tested(r['drop'],'peak',limits))
    tiles=[(878,t('等效减铺','Depaving')+'  /  m²',_tested(r['area'],'area',limits),JADE),(1149,*centre,INK),
           (1407,t('径流减量','Volume cut')+'  /  m³',_delta(r),JADE if r['delta']>0 and r['resolved'] else CLAY)]
    for x,label,value,c in tiles:
        w(x,111,label,16,FADE,True,limit=217)
        w(x-2,165,value,39,c,True,limit=218)
    p.line([(54,201),(1625,201)],INK,1.5)

def _footprint(p,info,t):
    """Keep the original angle and mask. Crop only the empty paper around the diagram."""
    w=p.words
    _caption(p,54,'01',t('固定笔触范围','Fixed footprint'),281)
    w(519,249,info['page_id'],15,FADE,True,'end',172)
    src=info.get('preview')
    target=(54,272,466,289)
    if src:
        prefix='data:image/png;base64,'
        if not src.startswith(prefix) or len(src)>4_000_000:raise ValueError('Invalid preview / 预览图异常')
        with Image.open(BytesIO(base64.b64decode(src[len(prefix):],validate=True))) as im:
            if im.format!='PNG' or max(im.size)>1600:raise ValueError('Invalid preview / 预览图异常')
            im=im.convert('RGB')
            box=ImageChops.difference(im,Image.new('RGB',im.size,im.getpixel((0,0)))).getbbox()
            if box:
                x,y,u,v=box
                im=im.crop((max(0,x-12),max(0,y-12),min(u+12,im.width),min(v+12,im.height)))
            p.photo(im,target,2)
        p.r(*target,None,RULE,1,g=6)
    else:
        # Legacy preview-free proposals can still show their measured coverage.
        p.r(*target,'#eff4ee',g=3)
        w(72,303,t('加权覆盖率最高的分区','Largest weighted shares'),17,INK,True)
        for i,r in enumerate(sorted(info['rows'],key=lambda v:-v['coverage_pct'])[:5]):
            y=345+45*i
            w(72,y,r['id'],15,INK,True,limit=111)
            p.r(195,y-13,212,12,RULE,g=4)
            p.r(195,y-13,2.12*r['coverage_pct'],12,ORANGE,g=4)
            w(498,y,_pct(r['coverage_pct']),16,INK,True,'end')
    n=info['totals']
    p.r(54,580,18,14,'#ea7132',g=5)
    w(82,593,t('涉及分区  ','Painted zones  ')+str(n['touched']),16,INK,True,limit=198)
    w(519,593,t('图外已排除  ','Outside excluded  ')+_pct(n['outside_fraction']*100),16,FADE,True,'end',233)
    mode=t('均匀分布','Uniform') if info['assumption']=='uniform' else t('定向减铺','Targeted')
    w(54,625,mode+'    /    '+t('加权模型覆盖面积  ','Model cover  ')+_num(n['area_m2'])+' m²',16,INK,False,limit=462)


def _ticks(top):
    # Four equal bands and a readable, non-clipping upper tick.
    step=max(top,1.e-12)/4
    d=10**math.floor(math.log10(step))
    return next(q*d for q in (1,1.2,1.5,2,2.5,3,4,5,6,8,10,12) if q*d>=step)

def _series(p,s,b,r,t):
    w=p.words
    _caption(p,575,'02',t('全场地表径流','Site runoff')+'   /   '+s['unit'],427)
    for x,color,label in [(1061,BASE,t('现状','Existing')),(1191,CLAY,t('所选 ','Selected ')+str(r['pct'])+'%')]:
        p.line([(x,244),(x+29,244)],color,3.9)
        w(x+39,249,label,15,color,True,limit=124)
    n=s['sampled']
    x0,x1,y0,y1=660,1329,287,551
    a,c=b['series'],r['series']
    if not a or not c:raise ValueError('Missing series / 过程线数据缺失')
    floor=min(0,min(v for _,v in a+c))
    step=_ticks(max(max(b['peak'],r['peak'])-floor,0.01))
    high=floor+4*step
    xx=lambda i:x0+(x1-x0)*i/(n-1)
    yy=lambda v:y1-(y1-y0)*(v-floor)/(high-floor)
    start=datetime.fromisoformat(s['first'])
    for i in range(5):
        z=i*step+floor;y=yy(z)
        p.line([(x0,y),(x1,y)],RULE,1,g=3)
        w(x0-14,y+5,f'{z:,.5g}',14,FADE,False,'end',76)
    for j in sorted({round(i*(n-1)/4)for i in range(5)}):
        dt=start+timedelta(seconds=j*s['step'])
        label=dt.strftime('%m/%d %H:%M' if s['first'][:10]!=s['last'][:10] else '%H:%M:%S' if s['step']%60 else '%H:%M')
        x=xx(j)
        p.line([(x,y1),(x,y1+7)],FADE,1)
        w(x,y1+28,label,14,FADE,False,'middle',132)
    for points,col,fill in ((a,BASE,SKY),(c,CLAY,None)):
        pts=[(xx(k),yy(v))for k,v in points]
        if fill:p.poly([(x0,y1),*pts,(x1,y1)],fill,g=3)
        p.line(pts,col,3.1,g=4)
        k,v=max(points,key=lambda z:z[1])
        p.circle(xx(k),yy(v),5.1,col,WHITE,1.6,g=5)
    p.line([(1376,276),(1376,573)],RULE,1.3)
    for y,col,row,txt in ((300,BASE,b,t('现状峰值','Existing peak')),(449,CLAY,r,t('所选峰值','Selected peak'))):
        w(1400,y,txt+'   /   '+s['unit'],15,col,True,limit=224)
        w(1398,y+48,_num(row['peak'],3),32,col,True,limit=220)
        w(1400,y+80,_stamp(row['at']) if row['at'] else DASH,15,FADE,False,limit=223)
    thin=len(a)<n or len(c)<n
    msg=t('曲线按区间保留极值，峰值取全序列。','Curves retain bin extremes. Peaks use all records.') if thin else t('峰值只取保存时刻，间隔内可能有更高值。','Peaks use saved times. Higher flows between records may be missed.')
    w(577,625,msg,16,INK,False,limit=595)
    w(1625,625,t('首末记录  ','Records  ')+_stamp(s['first'])+'  –  '+_stamp(s['last']),15,FADE,False,'end',432)

def _volume(p,s,r,t):
    w=p.words
    rows=s['rows'][1:]
    _caption(p,575,'02',t('各档径流减量','Runoff volume cut')+'   /   m³',490)
    w(1625,249,t('仅比较总量，省略峰值','Volume only. Peaks omitted.'),16,CLAY,True,'end',531)
    lo=min([0]+[v['delta']for v in rows]);hi=max([s['quantum']]+[v['delta']for v in rows])
    x=lambda d:702+721*(d-lo)/(hi-lo)
    p.line([(x(0),282),(x(0),565)],FADE,1.2)
    for i,v in enumerate(rows):
        y=284+280*(i+.5)/len(rows)
        c=CLAY if v['delta']<0 else JADE if v is r else BASE
        w(665,y+6,str(v['pct'])+'%',17,c,v is r,'end')
        p.line([(702,y),(1424,y)],RULE,1,g=3)
        p.r(min(x(0),x(v['delta'])),y-12,abs(x(0)-x(v['delta'])),24,c,g=4)
        w(1625,y+6,_delta(v),18,c,True,'end',172)
    w(576,620,t('降雨或报告时段较粗。仅按报告中的地表径流总量比较，柱长为相对现状的报告差值。','Coarse intervals. Bars show differences in reported runoff volume from the existing site.'),16,INK,False,limit=1046)

def _targets(s):
    opts=s.get('targets') or {}
    return {k:opts[k] for k in ('area','peak','volume') if opts.get(k) is not None}

def _rule_text(limits,t):
    labels={'area':t('净减面积 ≤ ','Area ≤ '),'peak':t('削峰 ≥ ','Peak cut ≥ '),
            'volume':t('总量降幅下界 ≥ ','Vol. floor ≥ ')}
    terms=[]
    for k,v in limits.items():
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=(999999999.999 if k=='area' else 100) or round(v,3)!=v:
            raise ValueError('Invalid phase target / 分期目标无效')
        terms.append(labels[k]+f'{v:,.3f}'.rstrip('0').rstrip('.')+(' m²' if k=='area' else '%'))
    return '   /   '.join(terms)

def _state(v,limits,t):
    if not v['pct']:return t('现状','Existing')
    if v['risk']:return t('需核查','Risk')
    if not limits:return t('可供比较','Candidate') if v['eligible'] else t('未通过','Excluded')
    code=v.get('screen')
    pending=t('待核对','Check')
    # Positive labels require both the server screen and consistent, unrounded data.
    if code in ('ok','least'):
        if not v['eligible'] or ('area' in limits and v['area']>limits['area']):return pending
        for key,col in (('peak','drop'),('volume','low')):
            if key in limits and (v[col] is None or not v[col]>=limits[key]):return pending
    return {'risk':t('需核查','Risk'),'unresolved':t('改善不明','Unresolved'),
            'worse':t('径流增加','Worse'),'area':t('超面积','Over area'),
            'peak':t('削峰不足','Peak short'),'volume':t('减量不足','Volume short'),
            'least':t('最小达标档','Least area met'),'ok':t('达标','Met')}.get(code,pending)

def _ledger(p,s,r,t):
    w=p.words
    p.line([(54,650),(1625,650)],INK,1.5)
    w(54,692,'03',16,ORANGE,True)
    w(91,692,t('逐档复核','Phase comparison'),22,INK,True,limit=395)
    limits=_targets(s)
    if limits:
        w(389,692,t('0% 为现状，高亮为所选档','Shading marks your choice'),15,FADE,False,limit=246)
        w(1625,691,_rule_text(limits,t),17,INK,True,'end',964)
    else:
        w(1625,691,t('0% 为现状。减量与降幅为正表示减少。高亮为所选档，基础筛查不含自定门槛。','0% is existing cover. Positive cuts indicate reductions. Screening excludes custom targets. Shading marks your choice.'),16,FADE,False,'end',1080)
    route=s['routing']
    volume=s['coarse']
    cols=[(400,164,t('等效减铺','Depaving')+'  m²'),(584,160,t('报告峰值','Peak')+'  '+s['unit']),
          (726,125,t('峰值降幅','Peak cut')),(880,136,t('总量','Volume')+'  m³'),
          (1030,134,t('减量','Cut')+'  m³'),(1197,147,t('总量降幅下界','Min. vol. cut')),
          (1326,112,t('溢流节点数','Flooded')),
          (1460,112,t('未收敛步占比','Nonconv.')),(1607,130,t('目标筛查','Targets') if limits else t('基础筛查','Screen'))]
    p.r(54,712,1571,44,INK,g=3)
    w(74,741,t('转化份额','Share'),16,WHITE,True)
    for x,width,label in cols:w(x,741,label,15,WHITE,True,'end',width)
    rows=s['rows'];h=228/len(rows)
    for i,v in enumerate(rows):
        y=756+i*h
        if v is r:
            p.r(54,y,1571,h,MINT,g=3)
            p.r(54,y,6,h,JADE,g=4)
        elif i%2==0:p.r(54,y,1571,h,WHITE,g=3)
        p.line([(54,y+h),(1625,y+h)],RULE,.85,g=4)
        c=JADE if v is r else INK
        w(74,y+h/2+6,str(v['pct'])+'%',17,c,True)
        p.r(145,y+h/2-4,81,8,'#d4dfdc',g=4)
        if v['pct']:p.r(145,y+h/2-4,.81*v['pct'],8,c if v is r else '#72968b',g=5)
        state=_state(v,limits,t)
        warn=v.get('unconverged') if route else None
        cells=[_tested(v['area'],'area',limits),DASH if volume else _num(v['peak'],3),
               _tested(v['drop'],'peak',limits) if i and not volume else DASH,_num(v['volume'],0),
               _delta(v) if i else DASH,
               _tested(v['low'],'volume',limits) if i else DASH,
               _num(v['flooded'],0) if route else DASH,_pct(warn),state]
        for k,((x,width,_),value) in enumerate(zip(cols,cells)):
            alert=(k==8 and (v['risk'] or (i and limits and state not in (t('达标','Met'),t('最小达标档','Least area met'))))) or (k==6 and route and v['flooded']) or (k==7 and warn)
            w(x,y+h/2+6,value,16.4,RISK if alert else c,bool(alert or v is r),'end',width)

def _notes(p,s,r,t):
    w=p.words
    rows=s['rows']
    cap=any(x['cap'] for x in rows)
    flags=[x for x in rows if x['risk']]
    advice=[*s.get('advice',[]),*(a for x in rows for a in x.get('advice',[]))]
    nonconv=any(x.get('unconverged') for x in rows) or any(a.get('code')=='nonconvergence' for a in advice)
    q=_q(s)+' m³'
    w(54,1020,t('面积与总量口径','Area and volume basis'),17,INK,True)
    if s['assumption']=='uniform':
        method=t('均匀分布按非设施不透水面积 × 加权覆盖率 × 份额折算。','Uniform cover uses non-LID impervious area × weighted coverage × share.')
    else:
        method=t('定向减铺按加权模型面积 × 份额折算。','Targeted cover uses weighted model area × share.')
    method+=t('部分分区已封顶。',' Caps applied.') if cap else t('以可改面积为限。',' Capped by availability.')
    l1=t(f'总量取径流报告，最小刻度约 {q}。≈ 表示差值绝对值不超过一格，难以分辨。',f'RPT increment about {q}. ≈ marks differences within a single increment.')
    l2=t('降幅下界只考虑两次报告的舍入误差。份额不代表施工边界或入渗率。','Lower bounds cover rounding alone. Share defines neither works limits nor infiltration.')
    for i,line in enumerate((method,l1,l2)):w(54,1050+i*26,line,15,INK,False,limit=789)
    p.line([(867,1006),(867,1111)],RULE,1.2)
    if not s['routing']:
        head=t('未启用管网汇流','Network routing off')
        txt=t('本页只核对地表径流，不能据此判断节点积水、排口能力或管道安全。','Surface runoff only. Flooding, outfall capacity and pipe safety are not assessed.')
    elif flags:
        head=t('水力风险需复核','Review hydraulic risk')
        pc=', '.join(str(x['pct'])+'%' for x in flags)
        txt=t(f'{pc} 档存在溢流或积水恶化迹象，请复核相应节点与全程报告。',f'{pc} may worsen flooding or ponding. Check the affected nodes and full reports.')
    else:
        head=t('管网核查','Network checks')
        txt=t('本次未标出恶化档。溢流节点数取全程报告，仍需核查既有积水和排水能力。','No worsening flagged. Flooded counts use full reports. Check existing issues and capacity.')
    caution=bool(flags or nonconv or not s['routing'])
    w(889,1020,head,17,RISK if caution else INK,True,limit=670)
    w(889,1050,txt,15,INK,False,limit=735)
    if nonconv and s['routing']:
        msg=t('动态波存在未收敛步。复核汇流步长与节点后再判断。','Some dynamic-wave steps did not converge. Check routing steps and nodes.')
    else:
        msg=t('横杠表示不适用或没有可核实的读数。','Dashes indicate unavailable or inapplicable values.')
    w(889,1076,msg,15,RISK if nonconv and s['routing'] else INK,True,limit=735)
    end=t('按未取整数值筛查。最小达标档按净减面积比较，仅限本表，仍需安全复核。','Targets use raw values. Least area among tested shares only. Check safety.') if _targets(s) else t('仅比较所列档位。所选档不代表最优方案或安全结论。详见 Phases.json。','Tested shares only. No optimum or safety implied. See Phases.json for warnings.')
    w(889,1102,end,15,INK,False,limit=735)
    p.line([(54,1130),(1625,1130)],INK,1.3)
    w(54,1163,'INP   '+s['source'][:12]+'      /      PSD   '+s['psd'][:12]+'      /      '+t('所选 INP   ','Selected INP   ')+r['hash'][:12],14,FADE,True,limit=967)
    w(1625,1163,str(s['sampled'])+t(' 个报告时刻',' records')+'      /      '+str(s['runs'])+t(' 次实算',' runs')+'      /      FL   PHASES     01',14,INK,True,'end',564)


def _sheet(study,info,pct,en=False):
    t=lambda zh,us:us if en else zh
    rows,b,r=_validate(study,info,pct)
    p=_Plate(t('从画稿到分期减铺','Phased depaving'))
    p.groups=OrderedDict(zip(('01 Paper','02 Footprint','03 Chart base','04 Flow','05 Markers','06 Rules','07 Type'),p.groups.values()))
    _title(p,study,r,t)
    _footprint(p,info,t)
    if study['coarse']:_volume(p,study,r,t)
    else:_series(p,study,b,r,t)
    _ledger(p,study,r,t)
    _notes(p,study,r,t)
    return p


def write(dest,study,info,pct,en=False):
    """Write one four-format A3 in a fresh export folder. Return relative names."""
    p=_sheet(study,info,pct,en)
    stub='Flowline-Phases-'+('EN' if en else 'ZH')
    paths={k:Path(dest)/(stub+'.'+k) for k in ('svg','pdf','png','psd')}
    if any(f.exists() for f in paths.values()):raise FileExistsError('Phase plate exists / 分期图已存在')
    paths['svg'].write_text(p.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
    pdf_book(paths['pdf'],[p])
    p.pixels(DPI).convert('RGB').save(paths['png'],dpi=(DPI,DPI),compress_level=5)
    save_editable_psd(paths['psd'],p,DPI)
    return [f.name for f in paths.values()]
