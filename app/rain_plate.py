"""Metric A3 evidence sheet for a rain garden, one location and three sections."""
from __future__ import annotations
from collections import OrderedDict
from pathlib import Path
from math import isfinite,ceil,log10,pi,sin,cos
from random import Random
from sheet import Sheet,FONTS
from change_plate import _width,_clean
from native_psd import save_editable_psd

PAPER='#fbfaf4';INK='#0a3736';MUTE='#506d64';RULE='#bbcdc0'
RED='#b23f1b';LEAF='#007563';BLUE='#265e81';COPPER='#97552b'
PALETTE=(BLUE,LEAF,COPPER)
LABELS={'original':('原始降雨','Original rain'),
        'front':('前峰重排','Early peak'),
        'back':('后峰重排','Late peak'),
        'plus20':('雨量增加 20%','Rain +20%'),
        'tail6':('延长 6 小时','Run on +6 h'),
        'tail24':('延长 24 小时','Run on +24 h'),
        'fine':('加密保存','Finer reports')}
DASH='—'
L,R=46.,1634.

def _ok(x):
    if not x:raise ValueError('请核对雨况、构造顺序和各场模型读数 / Check the test conditions, section order and model results')

def _num(x):return type(x)in (int,float)and isfinite(x)
def _fmt(x,d=3):
    if x is None:return DASH
    if not x:x=0.
    if abs(x)>=1.e7 or 0<abs(x)<.5*10**-d:return f'{x:.3g}'
    return f'{x:,.{d}f}'
def _delta(a,b,d=3):
    if a is None or b is None:return DASH
    v=a-b
    if abs(v)<1.e-10:v=0.
    return ('+' if v>0 else '')+_fmt(v,d)
def _depth(v):
    return f'{v:.4f}'.rstrip('0').rstrip('.')

def _reported_peak(value,quantum):
    if not _num(value):return DASH
    known=_num(quantum)and quantum>0
    if not value and known:return '< '+f'{quantum:.3g}'
    digits=min(6,max(0,ceil(-log10(quantum)))) if known else 3
    return _fmt(value,digits)

def _report_key(row):
    """Compare reported flooding, excluding sampled peaks and timestamps."""
    fields=('peak_lps','volume_m3','hours','time','pond_depth_m','pond_volume_m3')
    if row.get('nodes')is None:return None
    nodes=sorted((k,tuple(n.get(f)for f in fields))for k,n in row['nodes'].items())
    return row.get('flood_loss_m3'),nodes

def _diagnostic(d):
    """Pick the first matching missed example. Never pool separate simulations."""
    diagnostics=d.get('diagnostics')or[]
    if not diagnostics:return
    parents={e['code']:e for e in d['events']}
    lookup={diag['parent']:diag for diag in diagnostics}
    _ok(len(diagnostics)==len(lookup) and set(lookup)<=set(parents)&{'front','back','plus20'})
    example=None;changed=False
    for code in parents:
        if code not in lookup:continue
        finer=lookup[code]
        _ok(len(finer['runs'])==3)
        for i,(a,b)in enumerate(zip(parents[code]['runs'],finer['runs'])):
            _ok(b.get('index',d['picks'][i])==d['picks'][i] and 0<b['step_s']<a['step_s'] and
                a.get('routing_step_s')==b.get('routing_step_s') and
                abs(a['rain_mm']-b['rain_mm'])<.00001)
            if _report_key(a)!=_report_key(b):changed=True
            for key,node in sorted((a.get('nodes')or{}).items()):
                if example or not (node.get('missed')or key in a.get('missed_nodes',[])):continue
                target=(b.get('nodes')or{}).get(key)
                new_peak=target.get('saved_lps')if target else None
                example=dict(parent=code,slot=i,node=key,coarse=a['step_s'],fine=b['step_s'],quantum=a.get('node_peak_resolution_lps'),
                             old=node.get('saved_lps'),new=new_peak,report=node.get('peak_lps'))
    return dict(example=example,changed=changed,n=len(diagnostics))

def _check(d):
    picks=d['picks'];events=d['events']
    _ok(len(picks)==3 and picks[0]==4 and len(set(picks))==3 and
        all(type(k)is int and 0<=k<=8 for k in picks))
    _ok(len(d['variants'])==3 and 1<=len(events)<=7 and events[0]['code']=='original')
    _ok(len({e['code']for e in events})==len(events))
    for i,v in zip(picks,d['variants']):
        _ok(v.get('index',i)==i and all(_num(v[k]) and v[k]>0 for k in ('height_mm','soil_mm')))
    for event in events:
        rows=event['runs']
        _ok(event['code']in LABELS and len(rows)==3)
        for i,r in zip(picks,rows):
            _ok(r.get('index',i)==i and all(_num(r[k]) and r[k]>=0 for k in
                  ('surface_m3','runoff_m3','peak_lps','rain_mm','resolution_m3','step_s')))
            _ok(r['step_s']>0 and r['resolution_m3']>0 and r['step_s']==rows[0]['step_s'])
            _ok(all(v is None or _num(v)and v>=0 for v in
                  (r.get('initial_m3'),r.get('storage_m3'),r.get('unconverged_pct'))))
            _ok(type(r['routing'])is bool and r['routing']==rows[0]['routing'])
            _ok(r.get('worse')is None or type(r['worse'])is bool)
            n=r.get('flooded')
            _ok(n is None or type(n)is int and n>=0)
            if r['routing']and isinstance(r.get('nodes'),dict)and n is not None:_ok(len(r['nodes'])==n)
            _ok(abs(r['rain_mm']-rows[0]['rain_mm'])<.00001)

class Review(Sheet):
    def __init__(self,d,en=False):
        _check(d)
        self.groups=OrderedDict((name,[])for name in ('01 Paper','02 Garden sections','03 Conditions',
                    '04 Measures','05 Routing','06 Guides','07 Type'))
        self.doc=d;self.en=en;self.rows=d['events'];self.n=len(self.rows)
        self.r(0,0,1680,1188,PAPER,g=1)
        self.synthetic=any(e['code']in ('front','back','plus20')for e in self.rows)
        self.test=any(e['code']in ('tail6','tail24','fine')for e in self.rows)
        self.title=self.t('同一座花园，换一场雨','One garden, different storms') if self.synthetic else self.t('一座花园，三种构造','One garden, three sections')
        self.added=90 if self.n==1 else 54 if self.n==2 else 0
        self.top=270+self.added
        self.dy=246 if self.n==1 else 188 if self.n==2 else 644/self.n
        self.rows_end=self.top+self.dy*self.n
        self.ref=self.rows[0]['runs']
        self.runs=[r for e in self.rows for r in e['runs']]
        self.hi=max(r['surface_m3']for r in self.runs)
        self.missed=sorted({key for r in self.runs for key in (r.get('missed_nodes')or[])})
        self.worse=any(r.get('worse') for e in self.rows for r in e['runs'][1:])
        self.unknown=any(r['routing']and r.get('worse')is None for e in self.rows for r in e['runs'][1:])
        self.routed=any(r['routing'] for r in self.runs)
        self.diag=_diagnostic(d)
        self.prec=0 if min(r['resolution_m3']for r in self.runs)>=1. else 3
        self.tags=['05']+[f'{j} {i+1:02}'for j,i in zip('AB',d['picks'][1:])]
    def t(self,zh,en):return en if self.en else zh
    def put(self,x,y,label,size=15,ink=INK,bold=False,align='start',limit=0.):
        label=_clean(str(label))
        if not label:return
        if limit:size=min(size,(limit-1)*size/_width(label,size,bold))
        if size<10.5:raise ValueError('图面字段过长 / Label too long')
        self.text(x,y,label,size,ink,bold,align,g=7)
    def rule(self,x,y,x2,c=RULE,w=1.,g=6):
        self.line([(x,y),(x2,y)],c,w,g)
    def tuft(self,x,y,s,n,rng):
        # Illustrative planting marks. The graphic is not a construction detail.
        colors=[('#175745','#488060','#719b50'),('#487041','#8e9d45','#beae56'),
                ('#1a6355','#398069','#68a889')][n%3]
        if n%2:
            for j in range(3):
                dx=s*rng.uniform(-.26,.22)
                h=s*rng.uniform(.85,1.4)
                self.line([(x,y),(x+dx*.26,y-h*.62),(x+dx,y-h)],'#696f37',.68,2)
                for k in range(3):
                    u=x+dx*(1-.06*k);v=y-h+1.9*k
                    self.line([(u,v),(u+(-1 if k%2 else 1)*2.1,v-2.5)],'#bb692d',1.38,2)
        for j in range(11):
            lean=(j-5)/5
            w=lean*s*.57;h=s*(1-abs(lean)*.65)*rng.uniform(.75,1.05)
            self.poly([(x-.52,y),(x+w*.23-1.4,y-h*.63),(x+w*.46,y-h*1.03),
                (x+w,y-h*.91),(x+w*.54+.3,y-h*.87),(x+w*.18+1.17,y-h*.44),(x+.53,y)],colors[j%3],g=2)
    def profile(self,x,bottom,i,scale):
        v=self.doc['variants'][i];tag=self.tags[i];col=PALETTE[i]
        w=self.put;t=self.t
        rng=Random(10245)
        width=111*scale
        soil=scale*(23+22*(v['soil_mm']/max(p['soil_mm']for p in self.doc['variants']))**.75)
        depth=scale*(9+21*(v['height_mm']/max(p['height_mm']for p in self.doc['variants']))**.75)
        a=x;b=x+width;mid=bottom-soil;top=mid-depth
        self.r(a,mid,width,soil,'#d6b386',g=2)
        self.r(a,mid,width,scale*3,'#94673f',g=2)
        for _ in range(78):
            self.circle(rng.uniform(a+.8,b-.8),rng.uniform(mid+5,bottom-1),
                        rng.uniform(.28,.95),rng.choice(('#ac8059','#bc9570','#efd2a4','#f2dbb5')),g=2)
        self.r(a,top,width,depth,'#d8e8e4',g=2)
        for j in range(11):
            self.rule(a+width*j/11+.3,top,a+width*(j+.65)/11,BLUE,1.,2)
        for j in range(7):
            self.tuft(a+width*(j+.47)/7,mid+.7,scale*rng.uniform(14,35),j,rng)
        self.rule(a,bottom,b,'#896442',1.,2)
        self.line([(a,mid),(a,bottom),(b,bottom),(b,mid)],'#926c4c',.85,2)
        tx=b+15
        w(tx,bottom-75*scale,tag if i else t('05  接水基准','05  Reference'),17*scale,col,True,limit=139)
        for j,(z,field,k,c)in enumerate(((top+.47*depth,'height_mm',.45,BLUE),(mid+soil*.54,'soil_mm',.78,COPPER))):
            text=_depth(v[field])+' mm'
            dy=bottom-(44 if j==0 else 10)*scale
            self.line([(b-10,z),(b+5,z),(tx-4,dy-5)],c,.88,2)
            self.circle(b-10,z,1.9,c,g=2)
            w(tx,dy,text,16.8*scale,c,True,limit=126)
    def head(self):
        d=self.doc;t=self.t;w=self.put
        self.r(L,34,7,15,RED,g=6)
        w(62,48,'FLOWLINE   /   '+t('雨水花园复核','RAIN GARDEN REVIEW'),16,LEAF,True)
        w(L,107+self.added*.32,self.title,44,INK,True,limit=640)
        zone=_clean(str(d['zone']))
        zone=zone if len(zone)<=17 else zone[:15]+'…'
        w(L,143+self.added*.52,t('方案 ','Option ')+f"{d['option']:02}"+'   /   '+t('分区 ','Parcel ')+zone+
                '   /   '+t('分块 ','Piece ')+str(d['part']),17,LEAF,True,limit=628)
        details=[t('固定落位','Fixed layout')]
        if _num(d['variants'][0].get('pct')):
            details.append(t('硬地径流接入 ','Impervious runoff routed ')+_fmt(d['variants'][0]['pct'])+'%')
        if _num(self.ref[0].get('garden_m2')):
            details.append(t('本区花园 ','Parcel gardens ')+_fmt(self.ref[0]['garden_m2'],2)+' m²')
        w(L,176+self.added*.83,'   /   '.join(details),15,MUTE,limit=640)
        for j in range(3):self.profile(716+318*j,143+self.added*.62,j,1+self.added/450.)
        w(716,176+self.added*.83,t('上为表面围蓄高度，下为土层厚度。图示不按比例，虚线表示围蓄上限。',
                       'Surface storage depth above, soil depth below. Dashes mark the storage limit. Schematic.'),14,MUTE,limit=902)
        self.rule(L,195+self.added,R,INK,1.6)

    def headings(self):
        w=self.put;t=self.t;o=self.top
        for left,right,zh,en in [(L,380,'试验条件','Test conditions'),(402,826,'本区雨水花园','Parcel gardens'),
                (852,1180,'全场地表径流','Site runoff'),(1208,R,'管网核查','Network checks')]:
            w(left,o-46,t(zh,en),18.5,INK,True,limit=right-left)
            self.rule(left,o-36,right,INK,1.)
        for x,width,zh,en in [(L,260,'雨量与保存步长','Rain and report interval'),(323,66,'构造','Section'),
              (402,255,'表面出流  m³','Surface outflow  m³'),(690,140,'末存  m³','End storage  m³'),
              (852,160,'保存峰值  L/s','Saved peak  L/s'),(1030,151,'总量  m³','Total  m³'),
              (1208,123,'溢流节点数','Flooded nodes'),(1342,144,'最大溢流  L/s','Top node  L/s'),
              (1500,134,'未收敛步  %','Unconverged  %')]:
            numeric=(x>=690)
            w(x+width if numeric else x,o-12,t(zh,en),14,MUTE,True,'end' if numeric else 'start',width)
    def icon(self,x,y,code):
        # Condition symbols only. No storm hyetograph is inferred from the total.
        c=BLUE if code=='original'else LEAF if code in ('front','back','plus20')else COPPER
        def line(pts,w=1.6):
            self.line([(x+u,y+v)for u,v in pts],c,w,3)
        if code.startswith('tail')or code=='fine':
            self.circle(x,y,17.5,None,c,1.7,3)
            self.circle(x,y,2.14,c,g=3)
            for j in range(12):
                a=j*pi/6
                line([(u*sin(a),-u*cos(a))for u in (13.7 if j%3==0 else 15.,17.)],1.26)
            line([(0,-9),(0,0),(8,4)])
            if code=='fine':
                for j in range(3):self.circle(x+22,y-3.6+3.6*j,1.,c,g=3)
            else:
                line([(15,-17),(23,-17)]);line([(19,-21),(19,-13)])
        else:
            p=[(0,-18),(3,-13),(8,-6),(11,.5),(11.1,5),(10,8),(7.2,11.3),
               (4,13.2),(0,13.8),(-4,13.2),(-7.2,11.3),(-10,8),(-11.1,5),(-11,.5),(-8,-6),(-3,-13)]
            self.poly([(x+a,y+b)for a,b in p],'#d5e7e4',c,1.74,3)
            line([(-7,3),(-6,6),(-3,8.5)],1.27)
            if code=='plus20':line([(12,-12),(21,-12)]);line([(16.5,-16.5),(16.5,-7.5)])
            elif code in ('front','back'):
                d=1 if code=='back'else -1
                line([(d*15,-3),(d*20,2),(d*15,7)],1.9)
            else:
                line([(-19,18),(-6,18)]);line([(-1,18),(16,18)])
    def node_display(self,r):
        if not r['routing']:return DASH,DASH,DASH
        count=r.get('flooded');nc=r.get('unconverged_pct')
        num=DASH if count is None else f'{count:,}'
        top=DASH
        if count and r.get('nodes'):
            flow=[item.get('peak_lps') for item in r['nodes'].values()]
            if all(_num(x)for x in flow):
                res=r.get('node_peak_resolution_lps')
                top=_reported_peak(max(flow),res)if res or max(flow)else self.t('舍入为零','Rounded to 0')
        return num,top,_fmt(nc,2)
    def matrix(self):
        t=self.t;w=self.put;h=self.dy
        basic=h<=116
        size=16 if basic else 17 if h<=180 else 18.3
        for i,event in enumerate(self.rows):
            code=event['code'];ref=event['runs'][0]
            y=self.top+i*h;cy=y+h*.5
            category=0 if code=='original' else 1 if code in ('front','back','plus20')else 2
            hue=(BLUE,LEAF,COPPER)[category]
            if not i:self.r(L,y,R-L,h,'#e8f1ed',g=1)
            elif i%2==0:self.r(L,y,R-L,h,'#f3f3ea',g=1)
            self.r(L,y,4,h,hue,g=3)
            self.icon(80,cy,code)
            label=(t('基准场','Reference'),t('合成雨','Synthetic'),t('诊断','Diagnostic'))[category]
            w(115,cy-20,label,12.8,hue,True,limit=178)
            w(115,cy+5.7,LABELS[code][self.en],19,INK,True,limit=185)
            w(115,cy+30,_fmt(ref['rain_mm'])+' mm   /   '+_depth(ref['step_s'])+' s',14,MUTE,limit=187)
            step=min(h*.278,58)
            for j,r in enumerate(event['runs']):
                line=cy+step*(j-1)
                baseline=line+size*.344
                c=PALETTE[j]
                self.r(322,line-5.35,4,10.7,c,g=4)
                w(335,baseline,self.tags[j],size*.90,c,True,limit=55)
                # One absolute zero-based scale shared by all outflow bars.
                self.r(402,line-4.6,149,9.2,'#dce7de',g=4)
                if r['surface_m3'] and self.hi>0:self.r(402,line-4.6,149*r['surface_m3']/self.hi,9.2,c,g=4)
                w(675,baseline,_fmt(r['surface_m3']),size,c,True,'end',117)
                for stop,lim,val,digits in ((830,140,r.get('storage_m3'),3),(1012,156,r['peak_lps'],3),
                                            (1181,150,r['runoff_m3'],self.prec)):
                    w(stop,baseline,_fmt(val,digits),size,INK,i==0,'end',lim)
                n,peak,nc=self.node_display(r)
                active=r['routing'];up=active and j and r.get('worse')is True
                hazard=bool(active and r.get('flooded'))
                if up:
                    self.poly([(1220,line-7.6),(1213.1,line+5.2),(1226.9,line+5.2)],RED,g=5)
                elif active and j and r.get('worse')is None:
                    self.circle(1220,line,4.4,None,MUTE,1.3,5)
                if active and r.get('missed_nodes'):
                    self.circle(1243,line,4.7,RED,g=5)
                NC=active and r.get('unconverged_pct')
                w(1331,baseline,n,size,RED if hazard else MUTE,hazard,'end',76)
                w(1486,baseline,peak,size,RED if hazard else MUTE,hazard,'end',145)
                w(R-6,baseline,nc,size,RED if NC else MUTE,bool(NC),'end',121)
            self.rule(L,y+h,R,INK if not i else RULE,1.15 if not i else .85)
        self.rule(L,self.rows_end,R,INK,1.3)
    def storage_detail(self):
        if self.n>=3:return
        t=self.t;w=self.put
        top=self.rows_end+37
        w(L,top,t('原雨下的初存与末存','Original rain  /  Storage at start and end'),21,INK,True)
        w(R,top,t('花园合计，单位 m³','All gardens in this parcel, m³'),15,MUTE,True,'end')
        high=max([v or 0. for r in self.ref for v in (r.get('initial_m3'),r.get('storage_m3'))]+[1.e-9])
        dy=55 if self.n==1 else 38
        for j,r in enumerate(self.ref):
            x=L+j*538;c=PALETTE[j]
            self.rule(x,top+17,x+500)
            w(x,top+49,self.tags[j],18,c,True)
            for m,(k,lab)in enumerate([('initial_m3',t('初存','Initial')),('storage_m3',t('末存','Final'))]):
                val=r.get(k);y=top+49+m*dy
                w(x+84,y,lab,16,MUTE,limit=78)
                self.r(x+168,y-10,189,9,'#dce7de',g=4)
                if val:self.r(x+168,y-10,189*val/high,9,c,g=4)
                w(x+496,y,_fmt(val),17,c,True,'end',130)
            a=r.get('storage_m3');b=r.get('initial_m3')
            y=top+50+dy*2
            w(x+84,y,t('末存减初存','Net storage change'),16,INK,limit=245)
            w(x+496,y,_delta(a,b),17,INK,True,'end',130)
        w(L,899,t('末存是模拟结束时仍保留的水量，不能用初末差推断排空时间。',
                  'Final storage is water remaining at the end of the run. A change in storage does not establish drain time.'),15,MUTE,limit=1510)
        self.rule(L,914,R,INK,1.3)

    def footer(self):
        t=self.t;w=self.put;d=self.doc
        w(L,953,t('原雨差值','Original rain'),18.5,INK,True,limit=220)
        w(L,981,t('各构造减去 05，单位同上','Subtract 05, in the units above'),14,MUTE,limit=260)
        for j in (1,2):
            y=953+(j-1)*28
            w(322,y,self.tags[j]+'  −  05',16,PALETTE[j],True)
            for k,x,width,prec in [('surface_m3',675,165,3),('storage_m3',830,143,3),
                        ('peak_lps',1012,157,3),('runoff_m3',1181,151,self.prec)]:
                w(x,y,_delta(self.ref[j].get(k),self.ref[0].get(k),prec),16,INK,True,'end',width)
        if self.worse:
            self.poly([(1221,941),(1214,954),(1228,954)],RED,g=5)
            msg=t('较同场 05 新增或加剧溢流','More or new flooding versus 05 in this row')
        elif self.routed:
            msg=t('请与同场 05 比较溢流变化。','Compare flooding against 05 in the same row.')
        else:msg=t('未启用管网演算','Routing is off')
        w(1238,953,msg,14.5,RED if self.worse or not self.routed else INK,True,limit=393)
        if self.missed:
            self.circle(1221,976,4.7,RED,g=5)
            extra='  /  '+self.missed[0] if len(self.missed)==1 and len(self.missed[0])<=10 else ''
            msg=t('部分节点有溢流，保存点均为零','Flooding missed at saved times')+extra
        elif self.unknown:
            self.circle(1221,976,4.5,None,MUTE,1.3,5)
            msg=t('未比较恶化。横线表示无读数或不适用。','Not compared. Dashes mean no reading or N/A.')
        else:msg=t('横线表示无读数或不适用。','Dash means no reading or not applicable.')
        w(1238,981,msg,14,RED if self.missed else MUTE,limit=393)
        self.rule(L,1003,R,INK,1.4)
        quantum=max(v['resolution_m3']for v in self.runs)
        any_route=self.routed
        intro=t('节点列按全程报告统计，峰值取各溢流节点最大值。','Node columns use the full report and the highest node peak.') if any_route else t('未启用管网演算，不能据此排除节点溢流。','Routing is off. Node flooding has not been checked.')
        tip=t('未收敛步大于零时，请复核步长及原始报告。','Check solver steps and reports if convergence was incomplete.')if any_route else t('这里只比较地表响应，需另核排水能力。','Review drainage capacity separately from runoff.')
        if self.unknown and self.missed:
            tip=t('空心圈表示未比较，横线表示未读出或不适用。','Open ring = unknown change. Dash = no reading or N/A.')
        elif self.missed:
            intro=t('节点峰值取自全程报告，横线表示无读数或不适用。','Node peaks use full reports. Dash means no reading or N/A.')
        heading=t('节点与收敛','Routing and convergence')
        if self.diag:
            info=self.diag['example'];n=self.diag['n']
            if info:
                key=_clean(info['node'])
                if len(key)>15:key=key[:13]+'…'
                heading=(t('细步示例','Fine example')+'   /   '+LABELS[info['parent']][self.en]+
                         '   /   '+self.tags[info['slot']]+'   /   '+key)
                def sample(dt,val):return _depth(dt)+' s   '+_fmt(val)
                intro=t('保存峰值   ','Saved peaks   ')+sample(info['coarse'],info['old'])+'   →   '+sample(info['fine'],info['new'])+' L/s'
                msg=t('原场全程报告峰值 ','Full report peak ')+_reported_peak(info['report'],info['quantum'])+' L/s'
            else:
                heading=t('另做细步复核','Additional fine checks')
                intro=t('附加计算单列，主表仍保留各场原保存步长。','Additional runs are separate from the rows above.')
                msg=t('核查各场报告和保存值','Check reported and saved peaks')
            if self.diag['changed']:msg=t('有溢流报告变化，核查前后数值','Flood reports differ. Compare both runs')
            tip=msg+('   /   '+str(n)+t(' 场加密',' fine tests') if n>1 else '')+'   /   Nodes.csv'
        context=t('前后峰为合成重排。续算不增雨，其他入流可能持续。','Peaks are reordered. Other inflows may persist after rain.')
        samples=t('加密只改变保存步长。各行不代表降雨重现期。','Finer reports change sampling only. No return periods implied.')
        if not self.test:
            context=t('前后峰为合成重排，增雨按比例调整各时段。','Early and late peaks reorder rain. Extra rain scales each interval.') if self.synthetic else t('只采用当前工程的原始降雨和模型时段。','Only the original rain and simulation period are shown.')
            samples=t('试验条件不代表降雨重现期。','The test conditions do not indicate return periods.')
        elif not self.synthetic:
            context=t('续算期间不增雨，其他入流可能持续。','Extended runs add no rain. Other inflows may continue.')
        notes=[
         (L,490,t('读图','Reading the chart'),t('色条仅表示花园表面出流，所有行共用零起点量尺。','Outflow bars use the same zero-based scale across all rows.'),
          t('保存峰值可能漏掉短峰。全场总量分度约 ','Short peaks can be missed. Runoff resolution ≈ ')+f'{quantum:.3g} m³'),
         (574,514,t('试验边界','Test limits'),context,samples),
         (1120,514,heading,intro,tip)]
        for i,(x,limit,title,first,second) in enumerate(notes):
            w(x,1036,title,16.6,INK,True,limit=limit)
            w(x,1065,first,14.6,MUTE,limit=limit)
            w(x,1091,second,14.6,MUTE,limit=limit)
        self.rule(L,1113,R)
        bottom=[t('同址三种构造对照，不能据此判定最优方案。','Three sections at one site. No optimum is implied.')]
        failed=d.get('failed')or[]
        excluded=[s for s,v in zip(self.tags,d['variants'])if v.get('excluded')]
        if failed:bottom.append(t('未完成的检查未列入图表，共 ','Omitted incomplete tests  ')+str(len(failed)))
        if excluded:bottom.append(t('原雨筛选未通过  ','Original filter flagged  ')+', '.join(excluded))
        if self.diag and any(r.get('unconverged_pct')for r in self.runs):
            bottom.append(t('有未收敛步，请复核。','Check convergence warnings.'))
        w(L,1147,'   /   '.join(bottom),14,RED if failed or excluded else LEAF,True,limit=1070)
        w(R,1147,'SWMM 5.1.010    /    '+t('场地 ','Site ')+str(d['site_sha256'])[:16],14,INK,True,'end',475)
    def render(self):
        self.head();self.headings();self.matrix();self.storage_detail();self.footer()
        return self

def draw(doc,en=False):
    """Return a Sheet suitable for SVG preview. No input data are modified."""
    return Review(doc,bool(en)).render()

def _pdf(stream,page):
    # sheet.pdf_book stringifies its destination. Keep the exclusive handle
    # and pass it directly to ReportLab, with the original A3 sheet transform.
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for tag,font in [('FLR','msyh.ttc'),('FLB','msyhbd.ttc')]:
        if tag not in pdfmetrics.getRegisteredFontNames():
            name=FONTS/font
            if not name.is_file():name=FONTS/'simhei.ttf'
            pdfmetrics.registerFont(TTFont(tag,str(name)))
    c=canvas.Canvas(stream,pagesize=(420*72/25.4,297*72/25.4),pageCompression=1)
    c.setTitle('Flowline | '+page.title)
    c.setAuthor('Flowline SWMM Studio')
    c.bookmarkPage('review')
    c.addOutlineEntry(page.title,'review')
    page.pdf(c)
    c.save()

def write(folder,doc,en=False):
    """Produce four A3 files in an existing fresh location. Editable PSD text."""
    dest=Path(folder).resolve(strict=True)
    if not dest.is_dir():raise NotADirectoryError(dest)
    names=['Review.'+ext for ext in ('svg','pdf','png','psd')]
    files=[dest/name for name in names]
    if any(f.exists() or f.is_symlink() for f in files):raise FileExistsError('已有同名图纸 / File exists')
    sheet=draw(doc,en)
    with files[0].open('x',encoding='utf8')as out:
        out.write(sheet.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1))
    with files[1].open('xb')as out:_pdf(out,sheet)
    with sheet.pixels(150)as image,files[2].open('xb')as out:image.save(out,format='PNG',dpi=(150,150))
    with files[3].open('xb')as out:save_editable_psd(out,sheet,150)
    return names
