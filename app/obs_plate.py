"""A3 observation review. The caller supplies a verified selection and statistics.
The rendering reduction only selects existing samples. No interpolated readings.
"""
from collections import OrderedDict
from datetime import datetime, timedelta
from heapq import nlargest
import math

from sheet import Sheet
from storm_plate import _ems, _num, _safe, _trim


INK='#153d3b'
MUTED='#4a6764'
PAPER='#fdfcf8'
GRID='#cedcd6'
PALE='#eaf2ed'
GREEN='#007766'
MINT='#dcefe7'
BLUE='#315e8a'
WARM='#b0441c'
ORANGE='#de612a'
SAND='#f9e8d8'
WHITE='#ffffff'
L,R,DIV,SIDE=52,1628,1115,1146
PX,QX=143,1062


def _fmt(value,digits=3,signed=False):
    if not _num(value):
        return '—'
    a=abs(value)
    if a>=1.e6 or 0<a<10**(-digits):
        number=f'{a:.4g}'
    elif a!=1 and a and round(a,digits)==1:
        number=f'{a:.6g}'
        if number=='1':
            number='≈1'
    else:
        number=f'{a:,.{digits}f}'
    return ('−' if value<0 else '+' if signed and value>0 else '')+number


def _pct(n,total):
    if n==total:
        return '100%'
    if n==0:
        return '0%'
    p=100*n/total
    return ('<0.01' if p<.01 else '>99.99' if p>99.99 else f'{p:.2f}')+'%'


def _nice(x):
    if x<=0:
        return 1.
    e=10**math.floor(math.log10(x))
    return next(m*e for m in (1,1.5,2,2.5,3,4,5,6,8,10,12) if m*e>=x)


def _axis_labels(ticks):
    if not ticks:return []
    for digits in range(4,16):
        labels=[f'{v:.{digits}g}' for v in ticks]
        if len(set(labels))==len(labels) and all(math.isclose(float(a),v,rel_tol=1.e-11)
                                                    for v,a in zip(ticks,labels)):
            return labels
    return list(map(str,ticks))


def _scale(lo,hi):
    if lo is None or hi is None:
        return 0,1,[]
    if lo==hi:
        pad=abs(lo)*.15 or 1.
        lo,hi=(lo-pad,hi+pad) if lo else (0.,1.)
    span=hi-lo
    if 0<lo<.5*span:lo=0.
    if -.5*span<hi<0:hi=0.
    h=_nice((hi-lo)/4.8)
    a=math.floor(lo/h);b=math.ceil(hi/h)
    if b<=a:
        a-=1;b+=1
    ticks=[k*h for k in range(a,b+1)]
    return a*h,b*h,ticks


def _compact(indexes,count,bins,access):
    """Take time-ordered extrema in each occupied bin at their original times."""
    if len(indexes)<=bins*2:
        return indexes
    selected=[]
    current=-1
    for i in indexes:
        bucket=(i*bins)//count
        if current!=bucket:
            if current>=0:
                selected.extend(sorted({minimum,maximum}))
            minimum=maximum=i
            current=bucket
        else:
            v=access(i)
            if v<access(minimum):minimum=i
            if v>access(maximum):maximum=i
    if current>=0:
        selected.extend(sorted({minimum,maximum}))
    return selected


class _Review:
    def __init__(self,study,lang):
        self.en=lang=='en'
        self.data=d=study
        self.model=x=d['model']
        self.observed=y=d['observed']
        self.c=c=d['metrics']
        self.N=len(x)
        self.total=int(d['total'])
        self.step=d['step']
        self.start=datetime.fromisoformat(d['start'])
        self.title=_safe(d['title'])
        self.var=_safe(d['en' if self.en else 'zh'])
        self.unit=_safe(d['unit'])
        self.syn=bool(d.get('synthetic'))
        self.field=self.t('合成样本','Sample') if self.syn else self.t('观测','Observed')
        self.valid=[i for i,a in enumerate(x) if _num(a)]
        self.pairs=pairs=[i for i in self.valid if _num(y[i])] if len(y)==self.N else []
        self.n=n=len(pairs)
        if (not 1<=self.N<=self.total or len(y)!=self.N or not _num(self.step) or
                self.step<1 or int(self.step)!=self.step or c['span']!=self.N or c['n']!=n):
            raise ValueError('时段、数据与指标未对齐 / Selection and paired metrics do not match')
        self.end=self.at(self.N-1)
        self.whole=self.start.date()!=self.end.date()
        self.seconds=bool(self.step%60 or self.start.second)
        self.peak=max(self.valid,key=x.__getitem__,default=None)
        self.covered=bool(c['peakCovered'])
        if self.covered:
            self.peak=next(i for i in pairs if x[i]==x[self.peak])
        self.lag=c.get('lag') if self.covered and n>=2 else None
        self.longest=int(c['longest'])
        self.gap=None
        if self.longest:
            left=-1
            for right in pairs:
                if right-left-1==self.longest:
                    self.gap=(left+1,right-1)
                    break
                left=right
            if self.gap is None and self.N-left-1==self.longest:
                self.gap=(left+1,self.N-1)
        self.plot=_compact(self.valid,self.N,300,x.__getitem__)
        if self.valid:
            self.plot=sorted(set(self.plot+[self.valid[0],self.valid[-1],self.peak]))
        self.points=_compact(pairs,self.N,75,y.__getitem__)
        self.errors=_compact(pairs,self.N,75,self.diff)
        self.digits=3
        for v in (c.get('peakDiff'),):
            if _num(v) and 0<abs(v)<.001:
                self.digits=min(7,max(3,math.ceil(-math.log10(abs(v)))))
        self.reduced=(len(self.plot)<len(self.valid) or len(self.points)<n or len(self.errors)<n)
        self.top=sorted(nlargest(4,pairs,key=lambda i:abs(self.diff(i))))
        self.limit=_nice(max((abs(self.diff(i)) for i in pairs),default=0))
        self.sheet=Sheet(self.t('同刻配对核查','Matched observations')+' / '+self.title)
        self.sheet.groups=OrderedDict(zip(('01 Paper','02 Grid','03 Model','04 Observations',
            '05 Differences','06 Coverage','07 Type'),self.sheet.groups.values()))

    def t(self,zh,en):
        return en if self.en else zh

    def txt(self,x,y,v,size=16,col=INK,b=False,a='start',w=None):
        v=_safe(v)
        if not v:return
        if w:
            size=max(13,min(size,int(.985*w/max(.01,_ems(v,b)))))
            if _ems(v,b)*size>w:
                v=v[:max(1,int(w/3))]
                while v and _ems(v+'…',b)*size>w:
                    v=v[:-1]
                v+='…'
        self.sheet.text(x,y,v,size,col,b,a)

    def at(self,i):
        return self.start+timedelta(seconds=i*self.step)

    def time(self,i,full=False):
        if i is None:return '—'
        return self.at(i).strftime(('%Y-%m-%d ' if full else '%m-%d ' if self.whole else '')+
                                   ('%H:%M:%S' if self.seconds or full else '%H:%M'))

    def diff(self,i):
        return self.model[i]-self.observed[i]

    def x(self,i):
        return PX+(QX-PX)*(.5 if self.N==1 else i/(self.N-1))

    def intro(self):
        s,t,txt=self.sheet,self.t,self.txt
        s.r(0,0,1680,1188,PAPER,g=1)
        for i,h in enumerate((7,13,21,15,8)):
            s.r(L+i*5,49-h,3.6,h,GREEN if i!=2 else ORANGE,g=2)
        txt(87,49,'FLOWLINE   /   MODEL CHECK',16,GREEN,True)
        if self.syn:
            s.r(374,24,394,35,SAND,g=2)
            txt(571,48,t('教学合成样本，非现场监测','Synthetic observations · teaching only'),16,WARM,True,'middle',372)
        txt(R,49,t('模型时钟','Model clock')+'    /    '+self.time(0,True)+'   —   '+self.time(self.N-1,True),
            16,MUTED,False,'end',819)
        title=t('模拟与合成样本对照','Model and synthetic samples') if self.syn else t('模拟与观测对照','Model and observations')
        txt(L,108,title+'    /    '+self.title,39,INK,True,w=1028)
        coverage=_pct(self.n,self.N)
        txt(R,106,f'{self.n:,} / {self.N:,}    ·    '+coverage,32,GREEN if self.n==self.N else WARM,True,'end',523)
        lead=self.var+('    /    '+self.unit if self.unit else '')
        span=t('保存间隔','Report interval')+f'   {self.step:g} s'
        extent=(t(f'全程共 {self.total:,} 个保存时刻',f'Full series of {self.total:,} saved times') if self.N==self.total else
                t(f'选取 {self.N:,} 个保存时刻，全程共 {self.total:,} 个',f'Window includes {self.N:,} of {self.total:,} saved times'))
        txt(L,147,'     ·     '.join((lead,span,extent)),17,MUTED,False,w=1070)
        txt(R,147,t('已配对时刻  /  当前时段保存时刻     ·     覆盖率',
                    'Matched / saved times in window   ·   Coverage'),16,MUTED,False,'end',473)
        s.line([(L,169),(R,169)],INK,1.8,2)
        s.line([(DIV,190),(DIV,753)],GRID,1.35,2)

    def curve(self):
        s,t,txt=self.sheet,self.t,self.txt
        x,y=self.model,self.observed
        txt(L,209,t('01    同刻对照','01    Aligned samples')+('    /    '+self.unit if self.unit else ''),23,INK,True,w=422)
        s.line([(498,202),(534,202)],GREEN,3.5,3)
        txt(544,208,t('模拟','Model'),16,INK,w=114)
        s.circle(690,202,5.2,PAPER,GREEN,2,4)
        txt(705,208,t('已配对的模拟','Paired model'),16,INK,w=151)
        s.circle(874,202,6,ORANGE,WHITE,1.4,4)
        txt(888,208,self.field+t('点',' points'),16,INK,w=192)
        low=min((x[i] for i in self.valid),default=None)
        high=max((x[i] for i in self.valid),default=None)
        if self.pairs:
            low=min(low,min(y[i] for i in self.pairs))
            high=max(high,max(y[i] for i in self.pairs))
        low,high,ticks=_scale(low,high)
        if len(ticks)>1 and 0<high-low<.005:
            self.digits=max(self.digits,min(7,math.ceil(-math.log10((high-low)/(len(ticks)-1)))))
        top,bottom=274,536
        Y=lambda v:bottom-(bottom-top)*(v-low)/(high-low)
        # Draw the saved model series, leaving breaks where the model has no value.
        n_ticks=min(self.N,5 if self.whole else 7)
        positions=[round(i*(self.N-1)/max(1,n_ticks-1)) for i in range(n_ticks)]
        for i in positions:
            u=self.x(i)
            s.line([(u,top),(u,bottom)],GRID,.9,2)
            s.line([(u,625),(u,716)],GRID,.9,2)
            txt(u,744,self.time(i),14,MUTED,False,'middle' if i!=self.N-1 or self.N==1 else 'end',182)
        for value,label in zip(ticks,_axis_labels(ticks)):
            v=Y(value)
            s.line([(PX,v),(QX,v)],GRID,1.1 if value!=0 else 1.6,2)
            txt(PX-15,v+5,label,15,MUTED,False,'end',101)
        def draw(run):
            if len(run)>1:
                if low==0:
                    s.poly([*run,(run[-1][0],bottom),(run[0][0],bottom)],MINT,g=1)
                s.line(run,GREEN,1.1 if len(self.plot)>390 else 2.1 if len(self.plot)>120 else 3.1,3)
            elif run:
                s.circle(*run[0],2.8,GREEN,g=3)
        run=[];last=-1
        for i in self.plot:
            if last>=0 and any(not _num(x[j]) for j in range(last+1,i)):
                draw(run);run=[]
            run.append((self.x(i),Y(x[i])))
            last=i
        draw(run)
        if self.peak is not None:
            u=self.x(self.peak);v=Y(x[self.peak])
            color=GREEN if self.covered else WARM
            label=t('模拟最大值','Model max')+'    '+self.time(self.peak)+'    /    '+_fmt(x[self.peak],self.digits)
            label+='     ·     '+(t('已配对','Paired') if self.covered else t('未配对','Unpaired'))
            center=max(PX+222,min(QX-222,u))
            s.r(center-222,228,444,33,PALE if self.covered else SAND,g=2)
            txt(center,251,label,16,color,True,'middle',420)
            for k in range(263,round(v)-8,8):
                s.line([(u,k),(u,k+3.7)],color,1.55,4)
            s.circle(u,v,7.6,PAPER,color,2.4,4)
            if not self.covered:
                s.line([(u-2.6,v-2.6),(u+2.6,v+2.6)],color,1.4,4)
                s.line([(u-2.6,v+2.6),(u+2.6,v-2.6)],color,1.4,4)
        else:
            txt((PX+QX)/2,400,t('所选时段无模拟值','No model readings in this window'),19,MUTED,True,'middle')
        marker=5.9 if len(self.points)<65 else 3.2
        for i in self.points:
            u=self.x(i)
            a,b=Y(x[i]),Y(y[i])
            if self.n<=65 and abs(a-b)>marker*2:
                s.line([(u,a),(u,b)],'#b18f6f',1.4,4)
            s.circle(u,a,marker+.7,PAPER,GREEN,2 if marker>5 else 1,4)
            s.circle(u,b,marker,ORANGE,WHITE,1.6 if marker>5 else .8,4)
        txt(L,595,t('差值','Residual')+'    /    '+t('模拟 − ','Model − ')+self.field+('    ·    '+self.unit if self.unit else ''),
            17,INK,True,w=428)
        txt(QX,595,t('上方表示模拟偏高，下方表示模拟偏低','Above zero = model higher. Below zero = model lower.'),
            15,MUTED,False,'end',536)
        center=668
        scale=46/self.limit
        for v in (self.limit,0,-self.limit):
            yy=center-scale*v
            s.line([(PX,yy),(QX,yy)],GRID if v else '#89a6a0',1.1 if v else 1.5,2)
            txt(PX-15,yy+5,('+' if v>0 else '')+_trim(v,5),15,MUTED,False,'end',84)
        for i in self.errors:
            val=self.diff(i)
            u=self.x(i);v=center-scale*val
            col=ORANGE if val>0 else BLUE if val<0 else GREEN
            s.line([(u,center),(u,v)],col,2.3 if self.n<70 else 1.3,5)
            s.circle(u,v,4.9 if self.n<70 else 2.8,col,WHITE,1,5)
        if not self.pairs:
            txt((PX+QX)/2,651,t('无配对，无法计算差值','No paired residuals'),16,MUTED,True,'middle')
        self.strip(PX,551,QX-PX,12)

    def strip(self,x,y,w,h):
        s=self.sheet
        bins=min(self.N,116)
        count=[0]*bins
        for i in self.pairs:
            count[(i*bins)//self.N]+=1
        for i,v in enumerate(count):
            total=math.ceil((i+1)*self.N/bins)-math.ceil(i*self.N/bins)
            col=GREEN if v==total else '#92c9b7' if v else '#dce3df'
            s.r(x+i*w/bins,y,max(1,w/bins-1.6),h,col,g=6)

    def stats(self):
        s,t,txt=self.sheet,self.t,self.txt
        c=self.c
        txt(SIDE,209,t('02    峰值覆盖','02    Peak coverage'),22,INK,True,w=331)
        txt(R,208,self.unit,16,MUTED,True,'end',139)
        shade=PALE if self.covered else SAND
        s.r(SIDE-5,228,R-SIDE+9,49,shade,g=2)
        if not self.n:
            message=t('本时段没有有效配对','No valid pairs in this window')
        elif not self.covered:
            message=t('模拟最大值时刻缺少样本','Model maximum is unpaired')
        elif self.n==1:
            message=t('仅 1 个配对点，无法判断趋势','One pair cannot establish a trend')
        elif self.n<self.N:
            message=t('模拟最大值已配对，仍有缺测','Model peak paired. Gaps remain.')
        else:
            message=t('本时段全部保存时刻均已配对','Every saved time is paired')
        txt(SIDE+10,260,message,19,GREEN if self.covered else WARM,True,w=461)
        lag=self.lag
        units='min' if _num(lag) and lag%60==0 else 's'
        lag_text='—' if lag is None else _fmt(lag/60 if units=='min' else lag,0,True)+' '+units
        for j,(label,value) in enumerate(((t('配对模拟最大值','Paired model max'),_fmt(c['xPeak'],self.digits)),
               (t('配对','Paired ')+self.field+t('最大值',' max'),_fmt(c['yPeak'],self.digits)),
               (t('配对峰差','Paired peak difference'),_fmt(c['peakDiff'],3,True)),
               (t('配对峰现时差','Paired peak lag'),lag_text))):
            yy=311+34*j
            txt(SIDE,yy,label,16,MUTED,w=181 if j<2 else 256)
            if j<2 and self.n:
                at=c['xAt' if j==0 else 'yAt']
                txt(1414,yy,self.time(at) if at is not None else t('并列','Tied'),15,MUTED,False,'middle',148)
            txt(R,yy,value,19,INK,j>=2,'end',132 if j<2 else 204)
        if not self.n:
            note=t('请扩展选定时段后再核对。','Extend the window to find matching times.')
        elif not self.covered:
            note=t('峰差仅比较配对点，缺少完整峰值，时差留空。','Only paired maxima are compared. Lag is omitted.')
        elif self.n<2:
            note=t('单点不能估计峰现时差。','A single pair cannot establish peak lag.')
        elif lag is None:
            note=t('配对最大值并列，峰现时差留空。','A tied paired maximum makes lag ambiguous.')
        else:
            note=(t('模拟峰值更早。','Model peak is earlier. ') if lag<0 else
                  t('模拟峰值更晚。','Model peak is later. ') if lag>0 else
                  t('两个峰值出现在同一时刻。','The peaks coincide. '))
            note+=t('峰差取配对时段内各自最大值之差。','Peak difference uses paired maxima.')
        txt(SIDE,451,note,15,MUTED if self.covered else WARM,w=480)
        s.line([(SIDE,475),(R,475)],GRID,1.3,2)
        txt(SIDE,516,t('03    配对误差','03    Paired errors'),22,INK,True,w=330)
        txt(R,515,f'n = {self.n:,}',16,GREEN,True,'end',125)
        columns=[('rmse',t('均方根误差   ·   RMSE','RMSE')),('mae',t('平均绝对误差   ·   MAE','MAE')),
                 ('bias',t('平均偏差','Mean bias')),('nse',t('纳什效率系数   ·   NSE','Nash–Sutcliffe efficiency')),
                 ('r',t('皮尔逊相关系数   ·   r','Pearson r'))]
        for j,(key,label) in enumerate(columns):
            line=557+40*j
            value=c.get(key)
            txt(SIDE,line,label,16,MUTED,w=255)
            if j<3:
                txt(R-86,line,_fmt(value,3,key=='bias'),18,INK,True,'end',139)
                txt(R,line,self.unit,15,MUTED,False,'end',77)
            else:
                color=WARM if key=='nse' and _num(value) and value<0 else INK
                txt(R,line,_fmt(value),19,color,True,'end',192)
            if j<4:
                s.line([(SIDE,line+14),(R,line+14)],GRID,.8,2)
        if self.n<2:
            note=t('至少需要两个有效配对点才能检查相关性。','At least two pairs are needed to assess correlation.')
        elif not _num(c.get('nse')):
            note=t('样本值不变，NSE 无定义。','Constant samples make NSE undefined.')
        elif not _num(c.get('r')):
            note=t('模拟值不变，相关系数无定义。','A constant model makes correlation undefined.')
        elif self.n==2:
            note=t('仅有两个配对点，相关系数的绝对值为 1，不能验证趋势。','Two pairs alone give |r| = 1 and cannot verify a trend.')
        elif c['nse']<0:
            note=t('NSE < 0。用样本均值预测，误差平方和更小。','NSE < 0. The sample mean has lower squared error.')
        else:
            note=t('NSE 与 r 均无量纲。NSE = 1 表示逐点一致。','NSE and r are unitless. NSE = 1 means an exact match.')
        txt(SIDE,749,note,15,MUTED,w=481)

    def detail(self):
        s,t,txt=self.sheet,self.t,self.txt
        s.line([(L,778),(R,778)],INK,1.65,2)
        txt(L,820,t('04    配对读数','04    Matched readings'),22,INK,True,w=409)
        which=t('按绝对差值选取最大 4 个，按时间排列','Four largest absolute differences in time order') if self.n>4 else (
              t('列出全部配对','All matched times') if self.n else t('无可核对的记录','No matched readings'))
        txt(QX,819,which+('    /    '+self.unit if self.unit else ''),16,MUTED,False,'end',574)
        txt(L,861,t('模型时刻','Model time'),15,MUTED,True,w=182)
        for pos,title in ((389,t('模拟','Model')),(558,self.field),(733,t('差值','Difference'))):
            txt(pos,861,title,15,MUTED,True,'end',151)
        mid=904
        txt(774,861,t('模拟偏低','Lower'),15,BLUE,True,w=103)
        txt(mid,861,'0',15,MUTED,False,'middle')
        txt(QX,861,t('模拟偏高','Higher'),15,WARM,True,'end',106)
        s.line([(L,874),(QX,874)],GRID,1,2)
        if self.n:
            s.line([(mid,875),(mid,1037)],GRID,1.3,2)
            for j,i in enumerate(self.top):
                v=self.diff(i);col=WARM if v>0 else BLUE if v<0 else GREEN
                y=902+40*j
                if j and j%2:s.r(L-6,y-27,QX-L+12,37,'#f0f3ed',g=1)
                txt(L,y,self.time(i,True),16,INK,False,w=208)
                digits=self.digits
                while digits<7 and v and _fmt(self.model[i],digits)==_fmt(self.observed[i],digits):
                    digits+=1
                txt(389,y,_fmt(self.model[i],digits),17,GREEN,False,'end',123)
                txt(558,y,_fmt(self.observed[i],digits),17,INK,False,'end',153)
                txt(733,y,_fmt(v,3,True),17,col,True,'end',157)
                length=126*v/self.limit
                if abs(length)>.1:
                    s.r(mid+min(length,0),y-11,abs(length),11,col,g=5)
                else:
                    s.circle(mid,y-5,3.5,col,g=5)
        else:
            txt(L,940,t('所选时段没有同时有效的模拟值与观测值。','This selection contains no valid model–sample pairs.'),19,INK,True,w=970)
            txt(L,980,t('请确认模型时钟、保存间隔和采样时刻。','Check the model clock, report interval and sample times.'),17,MUTED,w=970)
        s.line([(DIV,796),(DIV,1032)],GRID,1.35,2)
        txt(SIDE,820,t('05    配对缺口','05    Coverage gaps'),22,INK,True,w=455)
        self.strip(SIDE,846,R-SIDE,18)
        for x,col,label in ((SIDE,GREEN,t('全部配对','Full')),(1312,'#92c9b7',t('部分配对','Partial')),
                              (1483,'#dce3df',t('无配对','None'))):
            s.r(x,884,16,14,col,g=6)
            txt(x+26,898,label,15,MUTED,w=116)
        txt(SIDE,936,t('未配对保存时刻数','Unpaired saved times'),16,MUTED,w=307)
        txt(R,936,f'{self.N-self.n:,}',20,INK,True,'end',148)
        txt(SIDE,975,t('最长连续缺口','Longest gap'),16,MUTED,w=143)
        if self.gap:
            a,b=self.gap
            key=(self.time(a)+' – '+self.time(b) if a!=b else self.time(a))
            txt(1419,975,key,15,MUTED,False,'middle',236)
        txt(R,975,f'{self.longest:,}',20,INK,True,'end',148)
        if not self.n:
            label=t('缺测与零值分开保留。','Missing entries remain distinct from zero.')
        elif self.n==1:
            label=t('仅一个有效样本，无法评估趋势。','One point cannot establish a trend.')
        elif self.n<self.N*.5:
            label=t('少于一半时刻有配对，样本稀疏。','Sparse coverage. Fewer than half the times are paired.')
        elif self.n<self.N:
            label=t('未配对时段内可能漏掉样本峰值。','Gaps can conceal the highest sample.')
        else:
            label=t('全部时刻配对。保存间隔内仍可能出现更高峰值。','Higher values may still occur between saved times.')
        txt(SIDE,1022,label,16,WARM if self.n<self.N else MUTED,True,w=481)

    def notes(self):
        s,t,txt=self.sheet,self.t,self.txt
        s.line([(L,1056),(R,1056)],GRID,1.4,2)
        unit=self.unit or t('模型单位','model units')
        provenance=(t('表头单位已与模型核对','Header matches the model unit') if self.data.get('unit_given') else
                    t('表头未提供单位，使用手动确认的模型单位','Unit absent from header. Manually confirmed model unit'))
        line1=provenance+'   '+unit+t('。只比较同一保存时刻的有效值，缺口不插补。请另核对测点位置、时钟与水位基准。',
                 '. Exact pairs only. No gaps are filled. Check station identity, model clock and vertical datum.')
        line2=(t('图中长序列按分箱选取原时刻极值，统计仍使用全部配对。','Long series show bin extrema at original times. Metrics use every pair. ')
               if self.reduced else t('图中样本只画离散点，差值为模拟减样本。','Sample dots are discrete. Differences are model minus sample. '))
        line2+=t('相关性不能单独证明模拟准确。','Correlation alone cannot establish accuracy. ')
        line2+=t('教学数据不用于验证实地表现。','Synthetic observations cannot validate field performance.') if self.syn else (
               t('请另用未参与调参的事件验证。','Validate on independent events held out from fitting.'))
        for i,(key,msg) in enumerate(((t('单位与时间','Units'),line1),(t('读图边界','Scope'),line2))):
            y=1095+i*41
            txt(L,y,key,16,INK,True,w=107)
            txt(177,y,msg,16,MUTED if i==0 else INK,i==1,w=1445)

    def render(self):
        self.intro()
        self.curve()
        self.stats()
        self.detail()
        self.notes()
        return self.sheet


def overview(study,lang='zh'):
    """One standard editable Sheet. Timestamps follow the selected model clock."""
    return _Review(study,lang).render()
