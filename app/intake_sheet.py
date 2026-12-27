"""A3 review of one terrain transect and three independent RG routing assumptions.

All distances are metres and runs arrive in SI units. The transect cannot feed
or modify a run. Each garden value covers all RG units of the chosen parcel.
"""
from __future__ import annotations

from collections import OrderedDict
import math
from pathlib import Path

from sheet import Sheet,pdf_book
from change_plate import _width,_clean
from native_psd import save_editable_psd
from move_sheet import frame,scale,clipped,midpoint
from choice_detail import edges,dash,zone_clip

PAPER='#faf9f3'
INK='#173f3c'
TEAL='#087769'
DARK='#12574d'
GREEN='#6eaf95'
SAGE='#a9c5a7'
SLATE='#4b6966'
BLUE='#345c80'
RUST='#a55229'
STROKE='#c8d5cd'
WHITE='#fffef9'
LIGHT='#e4eee7'
OCHRE='#ce794a'
SILT='#e9d6b6'
COLS=(1113,1368,1626)
COLORS=(SLATE,TEAL,BLUE)


def _check(doc):
    # A missing profile is a valid condition. It does not suppress model values.
    if not (len(doc['ring'])>=3 and len(doc['garden'])>=3 and
            0<doc['piece_m2']<=doc['garden_m2']+1.e-4 and doc['impervious_m2']>=0):
        raise ValueError('请核对分区和花园面积 / Check parcel and garden area')
    if [r['key']for r in doc['runs']]!=['direct','trial','original']:
        raise ValueError('三组试算顺序不符 / Expected direct, trial and original cases')
    for run in doc['runs']:
        keys=('equivalent_m2','inflow_m3','surface_m3','infil_m3','storage_m3','peak_lps','runoff_m3')
        if doc.get('routing',True):keys+=('flood_m3',)
        if not (0<=run['pct']<=100 and all(math.isfinite(run[k])for k in keys)):
            raise ValueError('试算数据不完整 / Check simulation records')
    if doc.get('line'):
        line=doc['line']
        pts=line['points']
        if (line['length_m']<=0 or len(pts)<2 or any(len(p)!=4 or
                not all(math.isfinite(v)for v in p) for p in pts) or
                any(a[0]>b[0] for a,b in zip(pts,pts[1:]))):
            raise ValueError('检查探查线方向和里程 / Check direction and offsets of the transect')


def _fmt(v,digits=2,sign=False):
    if v==0:v=0.;sign=False
    if v and abs(v)<.5/10**digits:
        return format(v,'+.3g' if sign else '.3g')
    raw=format(v,('+' if sign else '')+',.'+str(digits)+'f')
    if len(raw)>13:return format(v,'+.5g' if sign else '.5g')
    return raw


def _step(x):
    mag=10**math.floor(math.log10(x))
    return next(k*mag for k in (1,1.25,1.5,2,2.5,3,4,5,6,8,10) if k*mag>=x)


def _rise(pts):
    """Largest subsequent rise. Preserve positions of both ends of this interval."""
    low=a=b=pts[0]
    for p in pts:
        if p[1]-low[1]>b[1]-a[1]:a,b=low,p
        if p[1]<low[1]:low=p
    return a,b


class _Intake(Sheet):
    def __init__(self,doc,en):
        _check(doc)
        self.d=doc
        self.en=bool(en)
        self.runs=doc['runs']
        self.all_runs=doc.get('all_runs') or self.runs
        self.routing=bool(doc.get('routing',True))
        self.profile=doc.get('line')
        self.excluded=bool(self.profile and self.profile.get('excluded'))
        self.resolution=doc.get('resolution_m3')
        self.pct_digits=3
        unique={v['pct']for v in self.all_runs}
        while self.pct_digits<8 and len({_fmt(p,self.pct_digits)for p in unique})<len(unique):
            self.pct_digits+=1
        self.garden=doc['garden']
        self.ring=doc['ring']
        self.piece=doc['piece_m2']
        super().__init__(self.t('花园接水试算','Rain garden inflow scenarios'))
        self.groups=OrderedDict((k,[]) for k in ('01 Paper','02 Parcel','03 Garden',
            '04 Transect','05 Profile','06 Scenarios','07 Type'))
        self.r(0,0,1680,1188,PAPER,g=1)

    def t(self,cn,en):
        return en if self.en else cn

    def txt(self,x,y,s,size=16,c=INK,bold=False,align='start',w=0):
        s=_clean(s)
        if not s:return
        if w:
            size=min(size,round(size*(w-2)/_width(s,size,bold),2))
        if size<13.2:
            raise ValueError('标注超宽 / Wide caption: '+s)
        self.text(x,y,s,size,c,bold,align)

    def label(self,x,y,num,name,c):
        self.txt(x,y,num,19,c,True)
        self.line([(x+34,y-17),(x+34,y+1)],c,1.45,6)
        self.txt(x+49,y,name,22,INK,True)

    def rule(self,x,y,r,w=1,c=STROKE,g=6):
        self.line([(x,y),(r,y)],c,w,g)

    def header(self):
        t,w,d=self.t,self.txt,self.d
        self.r(53,34,6,16,TEAL,g=1)
        w(70,49,t('FLOWLINE  /  自动比选   ·   雨水花园','FLOWLINE  /  CONCEPT SEARCH   ·   RAIN GARDENS'),16,TEAL,True)
        w(52,107,self.title,43,INK,True,w=681)
        label=t('选案','OPTION')+f"  {d['option']:02d}     /     "+t('分块','PART')+f"  {d['part']:02d}"
        if d.get('parts'):label+=f" / {d['parts']:02d}"
        w(803,47,label,16,SLATE,True,w=470)
        title=t('分区','Parcel')+' '+str(d['zone'])
        if _width(title,14,True)<465:
            w(803,99,title,25,DARK,True,w=478)
        else:
            split=min(range(1,len(title)),key=lambda k:abs(_width(title[:k],16)-_width(title[k:],16)))
            w(803,78,title[:split],18,DARK,True,w=478)
            w(803,104,title[split:],18,DARK,True,w=478)
        w(1626,47,'A3    /    '+str(d['source']),16,SLATE,True,'end',300)
        m=len(self.all_runs)
        n=self.runs[0].get('rain_mm')
        by=t('单场','One storm') if n is None else _fmt(n,3)+' mm'
        if n is not None:by=t('单场  ','One storm  ')+by
        w(1626,98,by+t(f'    ·    {m} 档实算',f'    ·    {m} runs'),21,TEAL,True,'end',319)
        self.rule(53,133,1627,1.9,INK)
        self.line([(769,162),(769,976)],STROKE,1.25,6)

    def hatch(self,polygon):
        """Parallel strokes cut by the exact ring. No planted surface is inferred."""
        a=min(x+y for x,y in polygon)
        b=max(x+y for x,y in polygon)
        for k in range(math.ceil(a/11),math.floor(b/11)+1):
            f=11*k
            pts=[]
            for p,q in edges(polygon):
                u,v=p[0]+p[1],q[0]+q[1]
                if u<=f<v or v<=f<u:
                    z=(f-u)/(v-u)
                    pts.append((p[0]+z*(q[0]-p[0]),p[1]+z*(q[1]-p[1])))
            pts.sort()
            for p,q in zip(pts[::2],pts[1::2]):
                self.line([p,q],'#96ceb1',1.1,3)

    def plan(self):
        t,w=self.t,self.txt
        transect=self.profile
        corners=self.garden
        self.label(53,179,'01',t('地面探查','Ground check'),BLUE)
        status=t('单条直线，非实际流路','One transect, no flow path inferred') if transect else t('仅有平面','Plan only')
        if self.excluded:status=t('探查线与禁改区交叠，请现场核查','Transect overlaps an exclusion. Verify on site.')
        w(734,178,status,16,RUST if self.excluded else BLUE,True,'end',380)
        # The local map focuses on exactly one footprint. The left strip always
        # shows the complete catchment even if a tiny garden needs strong zoom.
        rect=(237,209,497,357)
        self.r(53,209,681,357,'#f0efe7',g=1)
        ab=[v[2:4]for v in (transect['points'][0],transect['points'][-1])] if transect else []
        xy,k,box=frame(corners+ab,rect,.34)
        l,b,r,u=box
        mask=[[l,b],[r,b],[r,u],[l,u]]
        self.poly([xy(p) for p in clipped(self.ring,mask)],'#e2ebe0',g=2)
        step=scale(99/k)
        ox=l+(r-l)/2
        oy=b+(u-b)/2
        for i in range(-math.ceil((r-l)/step/2),math.ceil((r-l)/step/2)+1):
            x=ox+i*step
            if not l<x<r:continue
            self.line([xy((x,b)),xy((x,u))],'#ccdbcf',.85,2)
            for j in range(-math.ceil((u-b)/step/2),math.ceil((u-b)/step/2)+1):
                y=oy+j*step
                if not b<y<u:continue
                if not i:self.line([xy((l,y)),xy((r,y))],'#ccdbcf',.85,2)
                X,Y=xy((x,y))
                if 241<X<730 and 213<Y<562:
                    self.line([(X-3,Y),(X+3,Y)],'#9db6a7',.9,2)
                    self.line([(X,Y-3),(X,Y+3)],'#9db6a7',.9,2)
        for a,z in edges(self.ring):
            cut=zone_clip(a,z,box)
            if cut:self.line([xy(v)for v in cut],'#839e91',1.6,2)
        garden=[xy(p)for p in self.garden]
        self.poly(garden,GREEN,g=3)
        self.hatch(garden)
        for c,sw in ((WHITE,5.6),(DARK,2.25)):
            self.line(garden+[garden[0]],c,sw,3)
        for p in garden:
            self.circle(*p,2.75,WHITE,DARK,1.08,g=3)
        self.r(53,209,184,357,'#e6ece5',g=4)
        w(67,238,t('分区定位','Parcel locator'),15,SLATE,True,w=159)
        thumb,_,_=frame(self.ring,(66,251,157,119),.05)
        self.poly([thumb(p)for p in self.ring],'#b7cfc0','#759685',1.3,4)
        self.poly([thumb(p)for p in self.garden],DARK,g=4)
        x,y=thumb(midpoint(self.garden))
        self.circle(x,y,6.1,None,WHITE,3.5,4)
        self.circle(x,y,6.1,None,BLUE,1.7,4)
        for j,(name,v) in enumerate(((t('所选分块','Selected footprint'),self.piece),
                                      (t('本区花园合计','All gardens here'),self.d['garden_m2']))):
            y=398+61*j
            w(67,y,name,15.2,SLATE,False,w=157)
            w(67,y+26,_fmt(v,2)+' m²',19,TEAL if not j else INK,True,w=160)
        self.rule(66,503,224,1,'#b7c9bc',4)
        self.r(67,530,step*k,6,INK,g=4)
        self.r(67+step*k/2,530,step*k/2,6,'#79a593',g=4)
        w(67,555,f'{step:g} m',14.4,INK,True,w=99)
        self.line([(195,544),(195,520),(190,528),(195,520),(200,528)],INK,1.3,4)
        w(213,540,'+Y',14.5,INK,True,'middle')
        self.r(*rect,None,'#b3c5b8',1.15,4)
        if ab:self.markers(xy(ab[0]),xy(ab[1]))
        else:
            loc=xy(midpoint(self.garden))
            self.circle(*loc,7,TEAL,WHITE,2.5,4)
        self.r(54,587,16,13,GREEN,DARK,1,4)
        w(79,599,t('所选花园分块','Garden footprint'),15.6,INK,True,w=164)
        if ab:
            w(273,599,t('A  指定地面点','A   Ground point'),15.6,BLUE,True,w=186)
            w(484,599,t('B  最近花园边缘','B   Nearest garden edge'),15.6,BLUE,True,w=252)
        else:
            w(734,599,t('未提供探查线，未绘制坡向','No transect or slope direction shown'),15.7,SLATE,False,'end',448)

    def markers(self,a,b):
        dx,dy=b[0]-a[0],b[1]-a[1]
        norm=max(.001,math.hypot(dx,dy))
        u,v=dx/norm,dy/norm
        self.line([a,b],WHITE,6,4)
        dash(self,a,b,RUST if self.excluded else BLUE,2.9,12,g=4)
        if norm>115:
            # Station marks correspond to section ticks, not to measured inlets.
            for j in (1,2,3):
                x=a[0]+j*dx/4
                y=a[1]+j*dy/4
                self.line([(x-v*5,y+u*5),(x+v*5,y-u*5)],RUST if self.excluded else BLUE,1.5,4)
        for endpoint,sense,name in ((a,-1,'A'),(b,1,'B')):
            self.circle(*endpoint,4.8,BLUE,WHITE,1.65,4)
            x=endpoint[0]+sense*u*24
            y=endpoint[1]+sense*v*24
            if norm<.001:x=endpoint[0]+sense*24
            self.line([endpoint,(x,y)],BLUE,1.35,4)
            self.circle(x,y,13,BLUE,WHITE,1.25,4)
            self.txt(x,y+5.2,name,15.1,WHITE,True,'middle')

    def no_line(self):
        # In plan-only mode, avoid an illustrative slope or fake cross section.
        t,w=self.t,self.txt
        self.label(53,660,'02',t('现场需补什么？','What to check on site'),BLUE)
        for j,(title,s) in enumerate((
            (t('标出进水位置','Find the opening'),
             t('在现场标明花园入口、路缘缺口及周围硬地，不从平面距离推断连通。','Locate inlets, kerb openings and paving. Proximity alone cannot establish a connection.')),
            (t('核对实测高程','Survey levels'),
             t('将入口与铺装高程统一到同一基准，检查坡向、局部高点和障碍。','Use one datum for paving and inlet levels. Check falls, high points and barriers.')),
            (t('划出来水范围','Trace contributing areas'),
             t('核查哪些硬地确实向花园排水，据此另行选择接入比例。','Identify the hard surfaces that actually drain to this garden before choosing a share.')))):
            y=716+j*92
            self.rule(53,y-31,734)
            self.circle(70,y-5,12,'#e4edef',g=5)
            w(70,y,str(j+1),15,BLUE,True,'middle')
            w(96,y,title,17,BLUE,True,w=633)
            w(96,y+30,s,15.6,INK,w=637)
        w(53,973,t('缺少探查线。右图只比较假定的接入比例。','No transect. The scenarios on the right use assumed routing shares.'),16,RUST,True,w=681)

    def section(self):
        if not self.profile:return self.no_line()
        t,w=self.t,self.txt
        cur=self.profile
        pts=cur['points']
        length=cur['length_m']
        zs=[p[1]for p in pts]
        low,high=min(zs),max(zs)
        step=_step(max(.001,(high-low)/3.3))
        lo=step*math.floor(low/step+1.e-7)
        hi=step*math.ceil(high/step-1.e-7)
        if hi-lo<step*1.5:lo-=step;hi+=step
        left,right,top,bottom=150,719,715,843
        X=lambda p:left+(right-left)*p[0]/length
        Y=lambda z:bottom-(z-lo)/(hi-lo)*(bottom-top)
        Z=lambda p:(X(p),Y(p[1]))
        self.label(53,656,'02',t('沿 A 至 B 看高程','Levels from A to B'),BLUE)
        w(734,655,t('水平距离','Plan distance')+'  '+_fmt(length,2)+' m',16.5,BLUE,True,'end',248)
        w(53,693,t('高程','Level')+' / m',14.3,SLATE,True)
        w(left,693,'A   '+_fmt(zs[0],3)+' m',16,INK,True,w=258)
        w(right,693,'B   '+_fmt(zs[-1],3)+' m',16,INK,True,'end',258)
        profile=[Z(q)for q in pts]
        self.poly(profile+[(right,bottom),(left,bottom)],'#d5e4d7',g=5)
        for j in range(round((hi-lo)/step)+1):
            val=lo+j*step
            y=Y(val)
            self.rule(left,y,right,1.05 if j==0 else .79,'#91ada2' if not j else '#bfd2c7',5)
            w(left-11,y+5,_fmt(val,max(2,math.ceil(-math.log10(step))+1)),14.2,SLATE,False,'end',85)
        for i in range(5):
            d=length*i/4
            x=left+(right-left)*i/4
            self.line([(x,bottom),(x,bottom+5)],SLATE,.95,5)
            w(x,bottom+23,_fmt(d,2)+(' m'if i==4 else ''),14.2,SLATE,False,'end'if i==4 else 'middle',108)
        self.line(profile,BLUE,2.7,5)
        a,b=_rise(pts)
        if cur['rise_m']>0:
            self.line([Z(p)for p in pts if a[0]<=p[0]<=b[0]],OCHRE,3.4,5)
            for v in (a,b):self.circle(*Z(v),4.1,OCHRE,WHITE,1.3,5)
        for pt in (pts[0],pts[-1]):self.circle(*Z(pt),4.5,BLUE,WHITE,1.58,5)
        status={'uphill':t('沿线存在回升','Rise detected'),'downhill':t('沿线下降','Downhill'),'flat':t('近似水平','Nearly level')}
        for x,title,value,col in (
                (53,t('首末落差 A − B','Drop A − B'),_fmt(cur['fall_m'],3,True)+' m',INK),
                (275,t('沿线最大回升','Largest rise'),_fmt(cur['rise_m'],3)+' m',RUST if cur['rise_m']>0 else BLUE),
                (522,t('沿线平均坡降','Mean grade'),_fmt(cur['grade_pct'],2,True)+'%',INK)):
            w(x,905,title,15.5,SLATE,False,w=199)
            w(x,934,value,20,col,True,w=199)
        w(53,973,status[cur['kind']],16.2,BLUE,True,w=169)
        txt=t('橙色段为最大回升区间。纵横比例不同。','Orange marks the largest rise. Scales differ.')
        if cur['rise_m']<=1.e-9:
            txt=t('未见沿线回升。纵横比例不同。','No rise along this line. Scales differ.')
        w(734,973,txt,15.5,SLATE,False,'end',489)

    def table_row(self,y,label,key,dec=3,unit='',strong=False):
        w=self.txt
        w(803,y,label,16.1,INK if strong else SLATE,strong,w=191)
        for j,r in enumerate(self.runs):
            value=r[key]
            w(COLS[j],y,_fmt(value,dec)+unit,18.1 if strong else 17.2,COLORS[j],strong,'end',127 if j==0 else 209)

    def scenarios(self):
        t,w=self.t,self.txt
        self.label(803,179,'03',t('只改变本区硬地接入比例','Vary only the routing share'),TEAL)
        w(1626,178,'SWMM   /   FromImp',16,SLATE,True,'end')
        w(803,223,t('剩余不透水面','Remaining impervious area')+
          '   '+_fmt(self.d['impervious_m2'],2)+' m²',16.5,INK,True,w=442)
        w(1626,223,t('接入面积为参数折算值','Equivalent areas are model inputs'),16,SLATE,False,'end',365)
        self.rule(803,245,1627)
        w(803,278,t('假设','Scenario'),16.6,SLATE,True)
        for j,s in enumerate((t('只接直雨','Direct rain'),t('本次试算','Trial'),t('原选案','Original'))):
            w(COLS[j],278,s,18,COLORS[j],True,'end',138 if not j else 199)
        self.table_row(315,t('接入比例','Routed share'),'pct',self.pct_digits,'%',True)
        for x,r,c in zip(COLS,self.runs,COLORS):
            self.r(x-142,329,142,7,'#e0e6df',g=6)
            if r['pct']>0:self.r(x-142,329,142*r['pct']/100,7,c,g=6)
        self.table_row(368,t('折算面积','Equivalent area')+'  m²','equivalent_m2',2)
        self.rule(803,389,1627)
        w(803,420,t('本区全部花园','All gardens in this parcel'),17.5,DARK,True)
        w(1626,420,t('末存含初始水量','Final storage includes initial water')+'   /   m³',15.6,SLATE,False,'end',426)
        self.r(789,435,851,36,'#e4eee6',g=6)
        self.table_row(460,t('总进水','Total inflow'),'inflow_m3',3,strong=True)
        self.table_row(499,t('表面出水','Surface outflow'),'surface_m3')
        self.table_row(536,t('底部下渗','Bottom seepage'),'infil_m3')
        self.table_row(575,t('末存水量','Final storage'),'storage_m3')
        self.rule(803,594,1627)
        w(803,627,t('全场响应','Whole-site response'),17.5,DARK,True)
        desc=t('地表径流与节点溢流','Site runoff and node flooding') if self.routing else t('未启用管网演算','Network routing disabled')
        if self.resolution and self.resolution>0:
            desc=t('报告径流总量舍入档距','Reported runoff volume increment')+f'   {self.resolution:g} m³'
        w(1626,627,desc,15.6,SLATE,False,'end',420)
        self.r(789,643,851,36,'#e8edf1',g=6)
        self.table_row(668,t('记录峰值','Runoff peak')+'  L/s','peak_lps',3,strong=True)
        self.table_row(707,t('径流总量','Runoff volume')+'  m³','runoff_m3',2)
        if self.routing:
            self.table_row(745,t('节点溢流积分','Flood volume')+'  m³','flood_m3',3)
        else:
            w(803,745,t('节点溢流积分','Flood volume')+'  m³',16,SLATE)
            for x in COLS:w(x,745,t('未算','Not run'),16,SLATE,False,'end')

    def interpretation(self):
        t,w=self.t,self.txt
        _,trial,base=self.runs
        diff=trial['peak_lps']-base['peak_lps']
        vol=trial['runoff_m3']-base['runoff_m3']
        self.rule(803,774,1626,1.35,STROKE)
        self.label(803,816,'04',t('全场记录峰值','Saved peak runoff')+'  /  L/s',TEAL)
        self.line([(1280,802),(1280,990)],STROKE,1.1,6)
        w(1301,816,t('试算减原选案','Trial minus original'),17,INK,True)
        # Y is deliberately a labelled local range so close results remain visible.
        q=self.all_runs
        hi=max(v['peak_lps'] for v in q)
        lo=min(v['peak_lps'] for v in q)
        r=max(.002,(hi-lo)/2)
        U=(hi+lo)/2+r*1.15
        D=max(0,(hi+lo)/2-r*1.15)
        left,right,top,bot=892,1244,849,948
        maximum=max(v['pct']for v in q) or 1
        X=lambda p:left+(right-left)*p/maximum
        Y=lambda v:bot-(bot-top)*(v-D)/(U-D)
        for j in range(3):
            v=D+(U-D)*j/2
            yy=Y(v)
            self.rule(left,yy,right,1.04,STROKE)
            w(left-11,yy+5,_fmt(v,3 if r<1 else 1),14.7,SLATE,False,'end',76)
        for pct in (0,maximum/2,maximum):
            x=X(pct)
            self.line([(x,bot),(x,bot+5)],SLATE,1,6)
            w(x,bot+22,_fmt(pct,3)+'%',14.2,SLATE,False,'middle'if pct<maximum else 'end',115)
        colors={'direct':SLATE,'trial':TEAL,'original':BLUE,'sample':'#839694'}
        close=[row for row in q if row.get('key')!='trial' and
               math.hypot(X(row['pct'])-X(trial['pct']),Y(row['peak_lps'])-Y(trial['peak_lps']))<13]
        crowd=bool(close)
        cap=t('横轴为接入比例，菱形代表本次试算。','X = routed share. Diamond = chosen trial.')
        if crowd:
            cap=t('试算菱形与相邻点重叠，详值请查 Trials.csv。','Trial diamond overlaps another dot. See Trials.csv.')
            if len(close)==1:
                pair='    /    '.join(_fmt(row['pct'],self.pct_digits)+'%   '+_fmt(row['peak_lps'],3)
                                    for row in (trial,close[0]))
                msg=t('重叠点   试算 ','Overlap   trial ')+pair+' L/s'
                if _width(msg,13.4,False)<=454:cap=msg
        w(803,995,cap,15.4,SLATE,False,w=458)
        # Draw the chosen trial last. The source table retains the precise values
        # even when two settings project to a single fraction of a pixel.
        for v in sorted(q,key=lambda o:o.get('key')=='trial'):
            x,y=X(v['pct']),Y(v['peak_lps'])
            key=v.get('key','sample')
            if key=='trial':
                self.line([(x,y),(x,bot)],TEAL,1.1,6)
                r=4.8 if crowd else 7
                self.poly([(x-r,y),(x,y-r),(x+r,y),(x,y+r)],TEAL,WHITE,1.45,6)
            else:self.circle(x,y,8.1 if crowd else 5.6,colors[key],WHITE,1.2,6)
        for i,(label,value,unit,digits)in enumerate((
            (t('全场径流峰值','Site runoff peak'),diff,' L/s',3),
            (t('全场径流总量','Site runoff volume'),vol,' m³',2))):
            y=856+i*42
            if abs(value)<1.e-8:value=0
            w(1301,y,label,16.2,SLATE,w=161)
            w(1626,y,_fmt(value,digits,True)+unit,18.7,
              RUST if value>0 else TEAL if value<0 else INK,True,'end',154)
        if abs(vol)<1.e-8 and abs(diff)>1.e-6:
            msg=(t('总量在报告精度下相同，','Volumes match at report precision.'),
                 t('记录峰值仍有差别。','The sampled peaks still differ.'))
        elif abs(diff)<1.e-6:
            msg=(t('两案的记录峰值接近，','The sampled peaks are close.'),
                 t('可再比较末存和表面出水。','Check storage and surface outflow.'))
        elif diff*(trial['pct']-base['pct'])>0:
            msg=(t('两案中，接入比例较高的一案','Of these two, the higher share'),
                 t('记录峰值也较高。','also has a higher sampled peak.'))
        else:
            msg=(t('两案中，接入比例较高的一案','Of these two, the higher share'),
                 t('记录峰值较低。','has a lower sampled peak.'))
        self.r(1292,922,341,73,LIGHT,g=6)
        for i,s in enumerate(msg):w(1302,950+26*i,s,16.1,DARK,True,w=316)

    def notes(self):
        t,w=self.t,self.txt
        self.rule(53,1018,1626,1.8,INK)
        risk=[]
        if self.routing:
            if any(v.get('worse')for v in self.all_runs):
                risk.append(t('有档位溢流加重','worsening flood check'))
            elif any(v.get('flooded',0)for v in self.all_runs):
                risk.append(t('有节点溢流或积水','flooding or ponding'))
            if any((v.get('unconverged_pct') or 0)>0 for v in self.all_runs):
                risk.append(t('有计算步未收敛','unconverged steps'))
        if not risk and any(v.get('warnings')or v.get('issues')or v.get('notes') for v in self.all_runs):
            risk.append(t('有模拟警告','model warnings'))
        warn=t('。'.join(risk)+'。请查明细和原报告。','Check details for '+', '.join(risk)+'.') if risk else t('仅代表本场，请核对原报告。','One event only. Verify against reports.')
        water=t('节点溢流按保存点积分，可能漏掉短峰。','Sampled flood volumes can miss brief peaks. ') if self.routing else t('未作管网演算。','No network routing. ')
        for i,(label,s)in enumerate((
            (t('探查边界','Ground'),t('直线只检查指定点至花园边缘的地面高程，不能识别实际水路。核查铺装、路缘开口和障碍后，再确定接入比例。',
                                   'One straight transect checks ground levels only. Verify paving, kerb openings and barriers before choosing a share. It does not identify a flow path.')),
            (t('接入假设','Routing'),t('接入比例作用于本区设施以外的不透水面径流。0% 仍接收花园直雨。平面分块和剖面不会替您调整参数。',
                                   'The share applies to non-LID impervious runoff in this parcel. Zero still admits direct rain. Footprints and levels do not set the parameter.')),
            (t('计算复核','Checks'),t('峰值取保存点，地表径流总量取全期报告。','Peak from samples. Runoff from full report. ')+water+warn))):
            y=1059+i*40
            w(53,y,label,16.6,TEAL,True,w=113)
            w(181,y,s,16.5,RUST if i==2 and risk else INK,i==2 and bool(risk),w=1446)

    def build(self):
        self.header()
        self.plan()
        self.section()
        self.scenarios()
        self.interpretation()
        self.notes()
        return self


def draw(doc,en=False):
    """Return a Sheet for local previews. Does not modify the model or rerun SWMM."""
    return _Intake(doc,en).build()


def write(root,doc,en=False):
    """Write an A3 plate to a fresh set of paths in an existing output folder."""
    root=Path(root)
    files=['Intake.'+ext for ext in ('pdf','svg','png','psd')]
    if not root.is_dir():raise FileNotFoundError(root)
    if any((root/f).exists() or (root/f).is_symlink() for f in files):
        raise FileExistsError('图纸文件已存在 / Drawing already exists')
    p=draw(doc,en)
    with (root/files[1]).open('x',encoding='utf8')as f:
        f.write(p.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1))
    pdf_book(root/files[0],[p])
    with p.pixels(150) as im:im.save(root/files[2],dpi=(150,150))
    save_editable_psd(root/files[3],p,150)
    return files
