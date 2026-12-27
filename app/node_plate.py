"""A3 node flooding diagnostic. All curves come from the finest saved OUT records."""
import math
from datetime import datetime, timedelta
from pathlib import Path

from sheet import Sheet, pdf_book
from storm_plate import _ems, _safe, _num, _trim
from native_psd import save_editable_psd

INK='#143d3c'
MUTED='#486663'
BLUE='#305e86'
GREEN='#087966'
WARM='#b34521'
GRID='#cadbd5'
PAPER='#fdfcf8'
PALE='#edf3ef'
LEFT,RIGHT=52,1628
WIDTH=RIGHT-LEFT


def _show(v,d=2,sign=False):
    if not _num(v):return '—'
    value=abs(v)
    if 0<value<10**(-d) or value>=1e6:text=f'{value:.3g}'
    else:text=f'{value:,.{d}f}'
    return ('−' if v<0 else ('+' if sign and v>0 else ''))+text


def _pair(a,b,field,fmt):
    left=fmt(a.get(field))
    return left+'  /  '+fmt(b.get(field)) if b else left


def _minutes(time):
    if not time:return '—'
    parts=str(time).split()
    return f'{parts[0]}d {parts[1]}' if len(parts)==2 else str(time)


def _direction(x):
    return WARM if _num(x) and x>0 else GREEN if _num(x) and x<0 else MUTED


def _center(n,focus,length):
    i=max(0,min(n-length,focus-(length-1)//2))
    return (i,min(n,i+length))


def _windows(n,focus):
    """Choose one contiguous frame or two explicitly separated local frames."""
    if not focus:return [(0,min(17,n))]
    x,y=min(focus),max(focus)
    if y-x>21:
        a,b=_center(n,x,13),_center(n,y,13)
        if a[1]<b[0]:return [a,b]
    return [_center(n,(x+y)//2,max(17,y-x+9))]


def _scale(v):
    if v<=0:return 1.
    base=10**math.floor(math.log10(v))
    return next(f*base for f in (1,1.2,1.5,2,2.5,3,4,5,6,8,10,12) if f*base>=v)


class _Station:
    def __init__(self,data,lang):
        self.data=data;self.en=lang=='en'
        self.rows=data['rows']
        tr=data['traces']
        self.b=tr['base'];self.d=tr.get('design')
        self.pair=self.d is not None
        count=len(self.b)
        if (not 1<=len(self.rows)<=4 or not count or not _num(tr['step']) or
            tr['step']<1 or int(tr['step'])!=tr['step'] or tr['step']!=self.rows[-1]['report'] or
            self.pair and len(self.d)!=count or
            any((r.get('design') is not None)!=self.pair for r in self.rows) or
            any(not _num(x) or x<0 for line in (self.b,self.d or []) for x in line)):
            raise ValueError('节点过程缺失或不相符 / Invalid node series')
        from hydraulic_qa import node_rate_digits
        self.digits=node_rate_digits(data.get('flow'))
        self.unit=data['unit']
        self.last='ABCD'[len(self.rows)-1]
        self.start=datetime.fromisoformat(tr['start'])
        self.step=int(tr['step'])
        self.st=data.get('status','uncertain') if self.pair else 'single'
        self.s=Sheet(self.t('节点溢流峰值与采样','Node flooding and sampling')+' · '+_safe(data['node']))
        self.s.groups=type(self.s.groups)(zip(('01 Paper','02 Grid','03 Peak changes','04 Saved series',
                                       '05 Instantaneous differences','06 Annotations','07 Type'),self.s.groups.values()))
        self.peak=[]
        for line in ([self.b,self.d] if self.pair else [self.b]):
            peak=max(line)
            self.peak.append(line.index(peak) if peak>0 else None)
        self.focus=[i for i in self.peak if i is not None]
        self.frames=_windows(count,self.focus)
        self.ymax=_scale(max(max(self.b),max(self.d or [0])))
        self.reversal=any(_num(row.get('delta')) and row['delta']>0 for row in self.rows) and any(
            _num(row.get('delta')) and row['delta']<0 for row in self.rows)

    def t(self,zh,en):
        return en if self.en else zh

    def txt(self,x,y,v,size=16,color=INK,bold=False,anchor='start',w=None,g=7):
        v=_safe(v)
        if not v:return
        if w:
            size=max(13,min(size,int(w*.985/max(.01,_ems(v,bold)))))
            if _ems(v,bold)*size>w:
                i=min(len(v),math.ceil(w/size*2))
                while i>1 and _ems(v[:i]+'…',bold)*size>w:i-=1
                v=v[:i]+'…'
        self.s.text(x,y,v,size,color,bold,anchor,g)

    def stamp(self,i):
        return self.start+timedelta(seconds=i*self.step)

    def time(self,i):
        if i is None:return '—'
        return self.stamp(i).strftime('%H:%M:%S')

    def status(self):
        t=self.t
        if len(self.rows)==1:return t('单组设置核对','One routing setting')
        if self.st=='flip' and self.reversal:return t('峰值差随步长变号','Peak difference changes sign')
        if self.st=='single' and len({r['routing'] for r in self.rows})==1:
            return t('单案采样核查','Single case · sampling check')
        return {
            'up':t('报告峰值上升','Higher reported peaks'),
            'down':t('报告峰值下降','Lower reported peaks'),
            'tie':t('报告精度内持平','Level at report precision'),
            'mixed':t('不同设置的结果不一致','Results vary by setting'),
            'single':t('单案时步敏感性检查','Single case · step sensitivity'),
        }.get(self.st,t('方向仍需复核','Check the direction of change'))

    def header(self):
        t=self.t;s=self.s;txt=self.txt
        s.r(0,0,1680,1188,PAPER,g=1)
        for i,h in enumerate((8,13,21,15,9)):
            s.r(52+5*i,51-h,3.2,h,BLUE if i==2 else GREEN,g=3)
        txt(86,51,'FLOWLINE   /   NODE FLOODING',16,GREEN,True)
        choice=self.data.get('choice') or ''
        stamp=self.stamp(self.frames[0][0]).strftime('%Y-%m-%d')
        label=t('场次  ','Event  ')+str(self.data['event'])
        if self.data.get('original_date'):
            label+='    /    '+str(self.data['original_date']).replace('T',' ')+' UTC+8'
        if choice:label+=t('    /    方案  ','    /    Layout  ')+choice
        if self.data.get('diagnostic'):
            s.r(375,26,310,35,'#fbeadf',g=2)
            txt(530,50,t('未通过全部筛查  ·  仅诊断，不可采用','Diagnostic only  /  Do not adopt'),
                16,WARM,True,'middle',287)
        txt(RIGHT,51,label,17,MUTED,True,'end',916)
        name=self.data['node']
        txt(LEFT,110,t(f'{name}  节点溢流诊断',f'{name}  Node flooding'),43,INK,True,w=780)
        txt(LEFT,143,t('动态波演算   /   节点溢流流量','Dynamic wave   /   Node flooding rate')+
            '   '+self.unit+'     ·     '+t('局部时窗起始日 ','Window opens ')+stamp,16,MUTED,w=782)
        color=WARM if self.st in ('flip','uncertain','mixed') else INK
        txt(RIGHT,103,self.status(),32,color,True,'end',735)
        txt(RIGHT,143,t('分别比较两个峰值，以及同一时刻的溢流差值。','Compare the two maxima separately from synchronous differences.')
            if self.pair else t('核对本案的演算步长、保存间隔及短时溢流。','Check routing, sampling and brief flooding in this case.'),
            17,MUTED,False,'end',727)
        s.line([(LEFT,167),(RIGHT,167)],INK,1.8,2)

    def table(self):
        t=self.t;s=self.s;txt=self.txt
        case=t('现状 / 方案','Base / design') if self.pair else t('本案','This case')
        txt(52,204,t('01   步长与峰值','01   Steps and peaks'),23,INK,True)
        txt(RIGHT,203,t('RPT 取内部计算峰值。OUT 只取保存时刻。时间栏为模拟开始后的日数和时分。',
                         'RPT uses internal peaks. OUT uses saved samples. RPT times show elapsed days, hours and minutes.'),
            16,MUTED,False,'end',1200)
        # All column widths are in A3 layout units. The fourth row is the source of the local plot.
        cols=[(60,t('组','Run'),49,'start'),(225,t('演算上限 s','Max step s'),112,'end'),
              (347,t('保存间隔 s','Report s'),110,'end')]
        if self.pair:
            cols.extend([(505,t('RPT 现状峰值','RPT base'),142,'end'),(659,t('RPT 方案峰值','RPT design'),140,'end'),
                         (844,t('峰值差  ·  方案 − 现状','Peak Δ  ·  design − base'),329,'middle'),
                         (1262,t('OUT 峰值  ','OUT peak  ')+case,231,'end'),(1614,t('RPT 峰时  ','RPT time  ')+case,324,'end')])
        else:
            cols.extend([(538,t('RPT 溢流峰值','RPT peak'),178,'end'),(735,t('OUT 溢流峰值','OUT peak'),179,'end'),
                         (935,t('RPT 峰时','RPT time'),178,'end'),(1052,t('RPT 水深','RPT depth'),160,'start'),
                         (1380,t('OUT 水深','OUT depth'),153,'end'),(1614,t('未收敛步占比','Non-convergence'),189,'end')])
        for x,v,w,anchor in cols:txt(x,242,v,16,MUTED,True,anchor,w)
        extreme=max([abs(r['delta']) for r in self.rows if _num(r.get('delta'))]+[0])
        full=_scale(extreme)
        for j,row in enumerate(self.rows):
            h=192/max(2,len(self.rows))
            y=256+h*j;mid=y+h/2
            base=row['base'];design=row.get('design')
            final=j==len(self.rows)-1
            if final or not j%2:s.r(LEFT,y,WIDTH,h,'#e5f1ec' if final else '#f1f4f0',g=2)
            s.line([(LEFT,y),(RIGHT,y)],GRID,1,2)
            s.r(61,mid-14,30,28,GREEN if final else INK,g=3)
            txt(76,mid+6,'ABCD'[j],16,PAPER,True,'middle')
            for x,k in ((225,'routing'),(347,'report')):
                txt(x,mid+7,_trim(row[k]),20,INK,True,'end',99)
            if self.pair:
                for x,v,color in ((505,base,BLUE),(659,design,GREEN)):
                    txt(x,mid+7,_show(v.get('peak'),self.digits),20,color,True,'end',145)
                delta=row.get('delta')
                xx=793
                s.line([(xx-96,mid),(xx+96,mid)],'#d3dfda',4,3)
                s.line([(xx,mid-13),(xx,mid+13)],MUTED,1.5,3)
                if _num(delta):
                    v=xx+96*delta/full
                    if delta:s.r(min(xx,v),mid-5,abs(xx-v),10,_direction(delta),g=3)
                    s.circle(v,mid,4.4,_direction(delta),PAPER,.8,3)
                txt(1007,mid+7,_show(delta,self.digits,True),20,_direction(delta),True,'end',108)
                txt(1262,mid+6,_pair(base,design,'saved',lambda v:_show(v,3)),18,INK,True,'end',229)
                txt(1614,mid+6,_pair(base,design,'time',_minutes),17,MUTED,False,'end',327)
            else:
                for x,k,d in ((538,'peak',self.digits),(735,'saved',3)):
                    txt(x,mid+6,_show(base.get(k),d),20,INK if k=='peak' else BLUE,True,'end',178)
                txt(935,mid+6,_minutes(base.get('time')),18,MUTED,False,'end',176)
                txt(1052,mid+6,_show(base.get('depth')),19,INK,True,'start',158)
                txt(1380,mid+6,_show(base.get('saved_depth'),3),19,BLUE,True,'end',157)
                z=base.get('nonconverging')
                txt(1614,mid+6,_trim(z,5)+'%' if _num(z) else '—',17,MUTED,True,'end',186)
        if len(self.rows)==1:
            txt(62,402,t('仅有一组设置，无法比较步长变化的影响。','One setting only. Step sensitivity cannot be evaluated.'),19,MUTED,True,w=1470)
        s.line([(LEFT,448),(RIGHT,448)],INK,1.4,2)
        if self.pair:
            txt(LEFT,477,t('两侧各取报告峰值再相减。正值表示方案峰值高于现状。','Subtract the two RPT maxima. A positive difference means a higher design peak.'),
                16,MUTED,False,'start',940)
            txt(RIGHT,477,t('溢流单位 ','Flood rate ')+self.unit+'     ·     '+t('差值轴 ','Difference axis ')+
                ('±'+_trim(full)+' '+self.unit if extreme else t('全部为零','All zero')),16,INK,True,'end',600)
        else:
            txt(LEFT,477,t('水深比较 RPT 的 Maximum Depth 与 OUT 保存水深最大值，不取原报告的 Reported Max Depth。',
                           'Depth compares RPT Maximum Depth and the largest saved OUT depth. The RPT Reported Max Depth column is excluded.'),16,MUTED,w=1310)
            txt(RIGHT,477,t('溢流 ','Flow ')+self.unit+t('   /   水深 ','   /   Depth ')+self.data['length'],16,INK,True,'end',235)

    def mark(self,x,y,design,r=4.3):
        if design:self.s.poly([(x,y-r-1),(x+r+1,y),(x,y+r+1),(x-r-1,y)],GREEN,PAPER,.9,4)
        else:self.s.circle(x,y,r,PAPER,BLUE,1.9,4)

    def legend(self,x,y,design,label):
        col=GREEN if design else BLUE
        self.s.line([(x,y-5),(x+29,y-5)],col,2,4)
        self.mark(x+14.5,y-5,design)
        self.txt(x+37,y,label,15,col,True,w=110)

    def plot(self):
        s=self.s;t=self.t;txt=self.txt
        txt(52,529,t('02   逐秒溢流','02   Flooding by second') if self.step==1 else
            t('02   局部溢流过程','02   Local flood trace'),23,INK,True)
        txt(368,528,self.last+'   /   OUT   ·   '+self.unit,16,MUTED,True,w=230)
        self.legend(771,528,False,t('现状','Base') if self.pair else t('本案','This case'))
        if self.pair:self.legend(915,528,True,t('方案','Design'))
        left=125;right=1055;gap=74
        y0=572;bottom=762 if self.pair else 897
        y=lambda v:bottom-(bottom-y0)*v/self.ymax
        width=(right-left-gap*(len(self.frames)-1))/len(self.frames)
        scale=_scale(max((abs(self.d[i]-self.b[i]) for a,b in self.frames for i in range(a,b)),default=0)) if self.pair else 1
        if self.pair:
            txt(52,804,(t('同秒差值','Same second') if self.step==1 else t('同步差值','Same time'))+
                t('  ·  方案 − 现状','  ·  design − base')+'   /   '+self.unit,16,INK,True,w=425)
            txt(1065,804,t('橘色为增加，青色为减少','Orange = increase   /   Green = decrease'),15,MUTED,False,'end',543)
        for frame,(a,b) in enumerate(self.frames):
            l=left+(width+gap)*frame;r=l+width
            if frame:
                x0=l-gap/2
                for yy in ([662,874] if self.pair else [734]):
                    for x1 in (x0-5,x0+5):
                        s.line([(x1-5,yy+10),(x1+5,yy-10)],MUTED,2.1,6)
            def X(k):return l+width*((k-a)/(b-a-1) if b-a>1 else .5)
            for f in (0,.25,.5,.75,1):
                level=f*self.ymax
                s.line([(l,y(level)),(r,y(level))],GRID if f else MUTED,1,2)
                if not frame:txt(left-14,y(level)+5,_trim(level,5),14,MUTED,False,'end',64)
            for idx in sorted(set(self.focus)):
                if a<=idx<b:
                    x=X(idx);s.line([(x,y0),(x,bottom)],'#a7c1b6',1.1,2)
            for design,line in enumerate(([self.b,self.d] if self.pair else [self.b])):
                points=[(X(i),y(line[i])) for i in range(a,b)]
                col=GREEN if design else BLUE
                if len(points)>1:s.line(points,col,2.3 if design else 2.9,4)
                for i,(xx,yy) in enumerate(points,a):
                    self.mark(xx,yy,design,3.4 if design else 4.4)
                    if i==self.peak[design]:s.circle(xx,yy,8.5,None,col,1.3,4)
            if self.pair:
                yy=873;half=46
                for sig in (1,0,-1):
                    z=yy-sig*half
                    s.line([(l,z),(r,z)],MUTED if not sig else GRID,1.2 if not sig else 1,2)
                    if not frame:txt(l-14,z+5,('+' if sig==1 else '')+_trim(sig*scale,5),14,MUTED,False,'end',65)
                for i in range(a,b):
                    delta=self.d[i]-self.b[i]
                    x=X(i);value=yy-delta*half/scale
                    if delta:
                        w=min(17,width/(b-a)*.53)
                        s.r(x-w*.5,min(yy,value),w,abs(value-yy),_direction(delta),g=5)
                        s.line([(x-w*.5,value),(x+w*.5,value)],_direction(delta),1.2,5)
                    else:s.circle(x,yy,1.9,MUTED,g=5)
            step=max(1,math.ceil((b-a-1)/max(1,int(width/91))))
            ticks=list(range(a,b,step))
            if len(ticks)>1 and X(b-1)-X(ticks[-1])<76:ticks.pop()
            if ticks[-1]!=b-1:ticks.append(b-1)
            for k in ticks:
                x=X(k)
                s.line([(x,bottom+3),(x,bottom+8)],MUTED,1,2)
                txt(x,950,self.time(k),14,INK,False,'middle',75)
        if not self.focus:
            txt(590,668,t('保存序列未见正溢流值','No positive flooding samples'),21,MUTED,True,'middle',660)
        warnings=[]
        if len(self.frames)>1:warnings.append(t('斜杠分开两个时窗，中间数据未画。','Slashes separate two windows. The gap is omitted.'))
        if any(self.stamp(i).date()!=self.stamp(self.frames[0][0]).date() for i in [self.frames[-1][1]-1]):
            warnings.append(t('结束日 ','Ends ')+self.stamp(self.frames[-1][1]-1).strftime('%Y-%m-%d'))
        txt(52,985,t(f'横轴为模拟时钟。点为每 {self.step} s 保存值。',f'Simulation clock. Samples every {self.step} s.')+'  '+'  '.join(warnings),15,MUTED,w=1020)

    def detail(self):
        s=self.s;t=self.t;txt=self.txt
        l=1112;r=1628;a=l+18;b=r-18
        s.r(l,503,r-l,490,PALE,g=2)
        s.r(l,503,r-l,53,INK,g=2)
        txt(a,538,t('03   峰值定位','03   Locating the peak'),21,PAPER,True,w=336)
        txt(b,536,self.last+f'  ·  {self.step} s',16,'#c5e7db',True,'end',112)
        rows=([self.b,self.d] if self.pair else [self.b])
        for i,values in enumerate(rows):
            p=self.peak[i];col=GREEN if i else BLUE
            yy=601+52*i
            txt(a,yy,t('方案','Design') if i else (t('现状','Base') if self.pair else t('本案','Case')),17,col,True,w=82)
            txt(a+96,yy,self.time(p),21,col,True,w=152)
            txt(b,yy,_show(max(values),3)+' '+self.unit,22,col,True,'end',217)
        if self.pair:
            text=t('无正溢流记录的一侧不标峰时。','No time is shown for a zero flood peak.')
            if all(v is not None for v in self.peak):
                dt=(self.peak[1]-self.peak[0])*self.step
                text=t('方案峰较现状提前 ','Design peak earlier by ') if dt<0 else t('方案峰较现状推迟 ','Design peak later by ')
                if dt:text+=_trim(abs(dt))+' s'
                else:text=t('两侧首次达到最大值的时刻相同','Both first reach their maxima together')
            txt(a,689,text,17,INK,True,w=b-a)
        else:
            txt(a,650,t('保存水深最大值','Peak saved depth'),17,MUTED,w=243)
            txt(b,650,_show(self.rows[-1]['base'].get('saved_depth'),3)+' '+self.data['length'],21,BLUE,True,'end',205)
            txt(a,689,t('列出首次保存峰值，零溢流无峰时。','First saved maximum. No time for a zero peak.'),16,MUTED,w=b-a)
        s.line([(a,710),(b,710)],GRID,1.2,2)
        if self.pair:
            valid=[i for x,z in self.frames for i in range(x,z)]
            delta=lambda i:self.d[i]-self.b[i]
            hi=max(valid,key=delta);lo=min(valid,key=delta)
            txt(a,742,t('图示时窗内的同秒差值','Same-second differences in view') if self.step==1 else
                t('图示时窗内的同步差值','Same-time differences in view'),17,INK,True,w=b-a)
            for j,(i,phrase) in enumerate([(hi,t('最大','Maximum')),(lo,t('最小','Minimum'))]):
                y=782+j*38
                txt(a,y,phrase,16,MUTED,w=100)
                txt(a+118,y,self.time(i),17,MUTED,w=137)
                txt(b,y,_show(delta(i),3,True)+' '+self.unit,19,_direction(delta(i)),True,'end',218)
        else:
            txt(a,749,t('最短保存间隔的对照','Finest reporting interval'),17,INK,True,w=450)
            txt(a,786,t('内部溢流峰值','Internal peak'),16,MUTED,w=218)
            txt(b,786,_show(self.rows[-1]['base'].get('peak'),self.digits)+' '+self.unit,19,BLUE,True,'end',222)
            txt(a,823,t('保存溢流峰值','Saved peak'),16,MUTED,w=218)
            txt(b,823,_show(max(self.b),3)+' '+self.unit,19,BLUE,True,'end',222)
        s.line([(a,846),(b,846)],GRID,1.2,2)
        outside=[z for z in (self.rows[0]['base'],self.rows[0].get('design')) if z]
        lost=any(_num(z.get('peak')) and z['peak']>0 and z.get('saved')==0 for z in outside)
        txt(a,883,t('保存序列存在漏峰','A saved series missed flooding') if lost else
            t('检查保存间隔','Check the reporting interval'),19,WARM if lost else INK,True,w=b-a)
        if lost:
            sample=self.rows[0]['report']
            first=t(f'A 组每 {sample:g} s 保存一次，存在内部峰值为正而保存峰值为零的情况。',
                    f'Run A at {sample:g} s intervals missed a positive internal peak.')
            last=t('请对照原报告，不能凭保存曲线排除溢流。','Check the RPT before ruling out brief flooding.')
            if len(self.rows)>1:
                after=self.rows[1]
                recovered=any(s and s.get('saved')==0 and _num(s.get('peak')) and s['peak']>0 and
                              _num(after[tag].get('saved')) and after[tag]['saved']>0
                              for tag,s in [('base',outside[0]),('design',self.rows[0].get('design'))])
                if after['routing']==self.rows[0]['routing'] and after['report']<sample and recovered:
                    fine=after['report']
                    last=t(f'B 组演算上限相同，改为每 {fine:g} s 保存后记录到溢流。',
                           f'B captured flooding at {fine:g} s with the same routing limit.')
        else:
            first=t('RPT 表示演算过程中的溢流峰值。','RPT tracks flooding maxima during routing.')
            last=t('OUT 曲线只反映已保存的离散时刻。','OUT covers only the saved samples.')
        txt(a,920,first,16,MUTED,w=b-a)
        txt(a,955,last,16,MUTED,w=b-a)

    def foot(self):
        t=self.t;s=self.s;txt=self.txt
        s.line([(52,1015),(1628,1015)],INK,1.3,2)
        nc=[];err=[];local=[]
        for r in self.rows:
            for z in [r['base'],r.get('design')]:
                if z and _num(z.get('nonconverging')):nc.append(z['nonconverging'])
                if z and _num(z.get('error')):err.append(abs(z['error']))
                if z and _num(z.get('local_error')):local.append(abs(z['local_error']))
        fmt=lambda seq:_trim(max(seq),5)+'%' if seq else '—'
        read=t('演算上限是允许的最大水力时步。保存间隔决定 OUT 输出频率。RPT 的峰时仅显示到分钟。',
               'The routing limit caps the hydraulic time step. The report interval controls OUT sampling. RPT peak times have minute precision.')
        audit=t('未收敛步占比最高 ','Largest non-converging step share ')+fmt(nc)+t('，汇流连续性误差绝对值最大 ',
               '. Largest absolute routing continuity error ')+fmt(err)
        audit+=(t('。原报列出的本节点连续性误差绝对值最大 ','. Largest absolute local continuity error listed for this node ')+fmt(local)+t('。','.')
                if local else t('。局部峰值仍需单独核对。','. Check local peaks separately.'))
        if any(r.get('other_rises') for r in self.rows):
            audit+=t('另有其他节点溢流峰值上升。','Other nodes also show increases.')
        note=t('本图仅用于节点和时步诊断。保持原筛选结果，不能据此单独判定措施成效或管网安全。',
               'Use this as a node and time-step check. It does not revise the original screening outcome or establish effectiveness or network safety.')
        if self.st=='flip' and self.reversal:
            note=t('峰值差的方向对步长敏感。应复核节点几何、边界和水力收敛，保留原筛选结果，不能据此认定方案优劣。',
                   'The sign depends on the step limit. Check node geometry, boundaries and convergence. Keep the screening result and avoid ranking from this test.')
        for j,(a,b,c) in enumerate([(t('口径','Reading'),read,MUTED),(t('数值检查','Numerics'),audit,MUTED),
                                      (t('判读边界','Scope'),note,WARM if self.st=='flip' else INK)]):
            y=1053+41*j
            txt(52,y,a,16,INK,True,w=103)
            txt(168,y,b,16,c,j==2,w=1457)

    def draw(self):
        self.header();self.table();self.plot();self.detail();self.foot()
        return self.s


def overview(study,lang='zh'):
    return _Station(study,lang).draw()


def write(folder,study,lang='zh'):
    p=Path(folder)
    files=['Station.'+ext for ext in ('svg','pdf','psd','png')]
    if not p.is_dir():raise FileNotFoundError(p)
    if any((p/f).exists() or (p/f).is_symlink() for f in files):
        raise FileExistsError('请另选空目录 / Choose an unused folder')
    sheet=overview(study,lang)
    (p/files[0]).write_text(sheet.svg(),'utf8')
    pdf_book(p/files[1],[sheet])
    save_editable_psd(p/files[2],sheet,150)
    with sheet.pixels(150) as im:im.save(p/files[3],dpi=(150,150))
    return files

