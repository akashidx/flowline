"""Parcel relief, circumferential ground section, and simultaneous site comparison."""
from pathlib import Path
from collections import OrderedDict
import math
from sheet import Sheet,pdf_book
from native_psd import save_editable_psd
from change_plate import _width,_clean
from choice_detail import edges,dash,fit,zone_clip
from move_sheet import clipped
import relief_curve

PAPER='#f9f8f2';PALE='#e9efe8';INK='#153d3d';TEAL='#00765e'
BLUE='#255d84';RUST='#b74b25';DIM='#436362';GRID='#c0cfc4';WHITE='#fffffc'
TOPSOIL='#cfac80';LIGHT='#ecdfc7';SAGE='#abc8aa';SEA='#a8ccc3'
def metric(x,n=2):
    if abs(x)<.5*10**(-n):x=0.
    return f'{x:,.{n}f}'

def delta(x,n):
    if x and abs(x)<.5*10**(-n):return format(x,'.2g')
    return metric(x,n)

def nice(x):
    m=10**math.floor(math.log10(x))
    return max(u*m for u in (1,2,5,10)if u*m<=x*(1+1e-10))

def conflict(rect,boxes):
    x,y,w,h=rect
    return any(x<a+c and y<b+d and x+w>a and y+h>b for a,b,c,d in boxes)

def point_on(pts,r):
    for p,q in zip(pts,pts[1:]):
        if q[0]>=r:
            return p[1]+(q[1]-p[1])*(r-p[0])/(q[0]-p[0])
    return pts[-1][1]

class Board(Sheet):
    def __init__(self,d,en):
        self.en=en;self.d=d;self.m=d['relief'];self.p=d['line'];self.e=d.get('rim')
        self.a=self.p['points'][0];self.b=self.p['points'][-1]
        self.direct,self.trial,self.original=d['runs']
        self.title=self.t('花园边的地形与来水','Ground and runoff at the rain garden')
        self.groups=OrderedDict((s,[])for s in ['01 Paper','02 Ground','03 Contours','04 Garden','05 Section','06 Hydrograph','07 Type'])
        self.r(0,0,1680,1188,PAPER,g=1)
    def t(self,a,b):return b if self.en else a
    def txt(self,x,y,s,size=16,c=INK,bold=False,anchor='start',maxw=0):
        s=_clean(str(s))
        if not s:return
        if maxw:size=min(size,round((maxw-1)*size/_width(s,size,bold),2))
        if size<12.5:raise ValueError('文字过长 / Long label: '+s)
        self.text(x,y,s,size,c,bold,anchor)
    def rule(self,y,l=52,r=1628,c=GRID):
        self.line([(l,y),(r,y)],c,1.4,1)
    def sub(self,x,y,number,label):
        self.txt(x,y,number,18,RUST,True)
        self.line([(x+32,y-17),(x+32,y+1)],TEAL,1.7,1)
        self.txt(x+46,y,label,21,INK,True)
    def header(self):
        w,t,d=self.txt,self.t,self.d
        self.r(52,38,7,16,RUST,g=1)
        w(70,52,t('FLOWLINE   /   场地剖面研究','FLOWLINE   /   GROUND STUDY'),16,TEAL,True)
        w(52,110,self.title,44,INK,True,maxw=965)
        w(1044,52,t('方案  ','OPTION  ')+f"{d['option']:02}     /     "+t('分区 ','PARCEL ')+d['zone']+'    /    '+t('分块 ','PART ')+str(d['part']),17,INK,True,maxw=395)
        w(1628,52,'A3    /    '+str(d['source']),15,DIM,True,'end')
        w(1044,90,metric(d['piece_m2'])+' m²',27,TEAL,True,maxw=198)
        w(1250,90,metric(self.trial['rain_mm'],3)+' mm',27,TEAL,True,maxw=193)
        w(1628,90,metric(self.trial['pct'],3)+'%',27,TEAL,True,'end')
        for x,zh,en in [(1044,'所选花园占地','Selected footprint'),(1250,'全程雨深','Storm total'),(1628,'本区接入假设','Routed share')]:
            w(x,113,t(zh,en),15,DIM,False,'end' if x==1628 else 'start')
        self.rule(135,c=INK)
    def badge(self,x,y,lab,col,r=13):
        self.circle(x,y,r,col,WHITE,2,5)
        self.txt(x,y+5,lab,15,WHITE,True,'middle')
    def mark(self,xy,p,label,ink,rect,boxes,r=14):
        x,y=xy(p)
        l,t,w,h=rect
        for radius in (32,50,74,103):
            for theta in (-45,135,45,-135,-90,90,0,180):
                u=x+radius*math.cos(math.radians(theta));v=y+radius*math.sin(math.radians(theta))
                goal=(u-r-4,v-r-4,r*2+8,r*2+8)
                if l+r+3<u<l+w-r-3 and t+r+3<v<t+h-r-3 and not conflict(goal,boxes):
                    boxes.append(goal)
                    self.line([(x,y),(u,v)],WHITE,4,5);self.line([(x,y),(u,v)],ink,2,5)
                    self.circle(x,y,4.5,ink,WHITE,1.7,5);self.badge(u,v,label,ink,r)
                    return
        raise ValueError('标号空间不足 / Cannot place marker')
    def plan(self):
        w,t,d,m=self.txt,self.t,self.d,self.m
        self.sub(52,176,'01',t('分区高程与花园边缘','Parcel relief and garden rim'))
        step=metric(m['interval_m'],max(1,-math.floor(math.log10(m['interval_m']))))if m['interval_m']else '0'
        w(968,176,t('平坦地面','Flat ground')if m['flat']else t('等高距  ','Contour interval  ')+step+' m',16,DIM,True,'end',245)
        self.r(52,196,916,610,PALE,g=1)
        self.r(52,196,224,610,'#f0efe6',g=1)
        xy,k=fit(d['ring'],(341,242,550,491))
        col='#537769'
        ring=[xy(q)for q in d['ring']]
        self.poly(ring,'#d4e4d8',g=2)
        for j,q in m['patches']:
            self.poly([xy(p)for p in q],m['colors'][j],m['colors'][j],.54,2)
        self.line(ring+[ring[0]],INK,1.85,3)
        scale=nice(100/k)
        dx,dy=xy([0,0])
        for i,origin,l,r in [(0,dx,301,931),(1,dy,215,752)]:
            grid=scale*k;v=l+(origin-l)%grid
            while v<=r:
                if i:self.line([(294,v),(949,v)],'#d2dbcc',.8,1)
                else:self.line([(v,212),(v,754)],'#d2dbcc',.8,1)
                v+=grid
        # Scale and project +Y stay independent of any north assumption.
        bar=nice(158/k);length=bar*k
        self.r(309,778,length/2,6,INK,g=3)
        self.r(309+length/2,778,length/2,6,'#72988c',g=3)
        w(309,769,f'{bar:g} m',15,INK,True)
        w(928,229,'+Y',15,INK,True,'middle')
        self.poly([(928,238),(919,268),(928,260),(937,268)],INK,g=3)
        if m['colors']:
            u=193/len(m['colors'])
            for j,c in enumerate(m['colors']):self.r(747+j*u,768,u+.1,8,c,g=3)
            w(747,795,metric(m['min_z'])+' m',14,DIM,True)
            w(940,795,metric(m['max_z'])+' m',14,DIM,True,'end')
        else:w(938,787,t('仅显示等高线','Contours only'),14,DIM,True,'end')
        for q in d.get('others',[]):self.poly([xy(p)for p in q],'#bcc9d1',BLUE,1.4,4)
        for q in d.get('exclusions',[]):
            mask=[(295,215),(943,215),(943,748),(295,748)]
            cropped=clipped([xy(p)for p in q],mask)
            if len(cropped)>=3:
                self.poly(cropped,'#e9c4ae',RUST,1.4,4)
        garden=[xy(p)for p in d['garden']]
        self.poly(garden,TEAL,WHITE,4,4)
        self.line(garden+[garden[0]],TEAL,1.5,4)
        a=xy(self.p['start']);b=xy(self.p['end'])
        boxes=[(x-8,y-8,16,16)for x,y in [a,b]+garden]
        boxes+=[(907,206,45,70),(288,751,664,48)]
        self.line([a,b],WHITE,6,5);dash(self,a,b,INK,3,14,5)
        self.mark(xy,self.p['start'],'A',BLUE,(297,211,647,541),boxes)
        self.mark(xy,self.p['end'],'B',TEAL,(297,211,647,541),boxes)
        for i in range(9):
            f=i/8;x=a[0]+(b[0]-a[0])*f;y=a[1]+(b[1]-a[1])*f
            boxes.append((x-15,y-12,30,24))
        labels=[]
        for path in m['contours']:
            p=[xy(a)for a in path['xy']]
            major=round(path['z']/m['interval_m'])%2==0
            self.line(p,'#617760' if major else '#778970',1.1 if major else .7,3)
            if major:
                labels.append((path['z'],sorted([(math.dist(a,b),a,b)for a,b in zip(p,p[1:])],reverse=True)))
        known=set()
        for level,segments in labels:
            if level in known or len(known)>=8:continue
            s=metric(level,max(1,-math.floor(math.log10(m['interval_m']))))
            width=_width(s,13,True)+8
            placed=False
            for span,u,v in segments[:6]:
                if span<33:break
                for f in (.52,.3,.75):
                    x=u[0]+f*(v[0]-u[0]);y=u[1]+f*(v[1]-u[1])
                    goal=(x-width/2-11,y-13,width+22,26)
                    if conflict(goal,boxes):continue
                    self.r(x-width/2,y-9.5,width,19,PAPER,g=4)
                    w(x,y+5,s,13,DIM,True,'middle')
                    boxes.append(goal);placed=True;known.add(level);break
                if placed:break
        self.zoom()
    def zoom(self):
        w,t,d,m,e=self.txt,self.t,self.d,self.m,self.e
        w(72,232,t('B  /  边缘放大','B  /  Rim detail'),17,INK,True,maxw=178)
        w(72,258,t('原地面 · 仅此分块','Ground · selected part'),14,DIM,maxw=183)
        ring=d['garden'];xy,k=fit(ring,(93,296,141,138))
        points=[xy(q)for q in ring]
        self.poly(points,'#d2e4cb',INK,1.4,4)
        if e:
            for a,b,code in zip(e['points'],e['points'][1:],e['signs']):
                col=BLUE if code<0 else RUST if code>0 else DIM
                self.line([xy(a[2:]),xy(b[2:])],col,5.4,5)
        self.mark(xy,self.p['end'],'B',TEAL,(61,263,201,202),[],12)
        L=nice(86/k)
        self.r(72,477,L*k,4,INK,g=5)
        w(255,485,f'{L:g} m',14,DIM,True,'end')
        self.rule(504,72,256)
        if e:
            for i,(zh,en,s,col)in enumerate([('低于 A','Below A',e['lower_m'],BLUE),('高于 A','Above A',e['higher_m'],RUST),('与 A 等高','Level with A',e['equal_m'],DIM)]):
                y=535+i*39
                self.r(72,y-10,10,6,col,g=5)
                w(89,y,t(zh,en),14,DIM,False,maxw=88)
                w(256,y,metric(s)+' m',16,col,True,'end',80)
        else:
            w(72,545,t('缺完整周界标高','Ground data incomplete'),15,RUST,True,maxw=182)
        self.rule(636,72,256)
        w(72,667,t('原区地面高程','Parcel elevation'),16,INK,True)
        w(72,697,metric(m['min_z'],3)+' – '+metric(m['max_z'],3)+' m',17,DIM,True,maxw=185)
        self.rule(719,72,256)
        w(72,747,t('本区花园合计','All garden units'),15,DIM)
        w(72,780,metric(d['garden_m2'])+' m²',23,TEAL,True,maxw=182)
    def rim(self):
        t,w,e=self.t,self.txt,self.e
        w(52,844,t('顺时针展开花园边缘','Garden rim, clockwise'),17,INK,True)
        w(52,872,t('从 B 到 B · 水平长度','B to B · plan length'),14,DIM)
        if not e:
            w(312,891,t('本次原地面不能完整覆盖周界，未计算周界读数。','Rim measurements unavailable for this footprint.'),17,RUST);return
        w(52,910,metric(e['length_m'])+' m',25,TEAL,True,maxw=215)
        w(52,941,t('两轴比例不同','Independent scales'),14,DIM)
        length=e['length_m']
        hi,lo=max(e['max_z'],self.a[1]),min(e['min_z'],self.a[1])
        dz=max(.02,hi-lo)
        x=lambda l:321+551*l/length
        y=lambda z:874-(z-(lo+hi)/2)*80/dz
        p=e['points']
        for z in (hi,lo)if hi-lo>.002 else (hi,):
            self.line([(311,y(z)),(885,y(z))],GRID,1,5)
            w(968,y(z)+5,metric(z,3),14,DIM,False,'end',75)
        for a,b,code in zip(p,p[1:],e['signs']):
            u,v=(x(a[0]),y(a[1])),(x(b[0]),y(b[1]))
            base=y(self.a[1]);shade=SEA if code<0 else '#ebc6ad'
            if code:self.poly([u,v,(v[0],base),(u[0],base)],shade,shade,.5,5)
            self.line([u,v],BLUE if code<0 else RUST if code>0 else DIM,2.75,5)
        dash(self,(307,y(self.a[1])),(882,y(self.a[1])),INK,1.3,9,5)
        w(294,y(self.a[1])+5,'A',15,INK,True,'middle')
        for i in range(5):
            at=length*i/4;xx=x(at)
            self.line([(xx,920),(xx,925)],DIM,1,5)
            w(xx,945,'B'if i in(0,4)else metric(at,1)+' m',14,DIM,True,'middle',113)
        w(968,945,t('高程 m','Z · m'),14,DIM,False,'end')
    def profile(self):
        w,t,p=self.txt,self.t,self.p
        self.sub(1010,176,'02',t('A 到 B 的地面剖面','Ground section A to B'))
        rise=p['rise_m']
        w(1626,176,t('有局部上坡','Local rise') if rise else t('未见上坡','No rise'),16,RUST if rise else TEAL,True,'end',154)
        a,b=self.a[1],self.b[1];pts=p['points']
        hi=max(q[1]for q in pts);lo=min(q[1]for q in pts)
        span=max(hi-lo,.03);mid=(hi+lo)/2
        x=lambda l:1078+l/p['length_m']*520
        y=lambda z:328-(z-mid)/span*143
        for q in (-.5,0,.5):
            z=mid+q*span;v=y(z)
            w(1062,v+5,metric(z,3),13.5,DIM,False,'end',60)
            self.line([(1074,v),(1603,v)],GRID,1,5)
        coords=[(x(l),y(z))for l,z,*_ in pts]
        self.poly([*coords,(1598,418),(1078,418)],LIGHT,g=5)
        for i in range(1,65):
            l=p['length_m']*i/65;v=y(point_on(pts,l))
            self.line([(x(l),v),(x(l),min(v+9+((i*17)%4)*3,418))],TOPSOIL,1.4,5)
        self.line(coords,TEAL,3,5)
        if rise:
            self.line([(x(l),y(z))for l,z,*_ in pts if p['rise_from_m']<=l<=p['rise_to_m']],RUST,3.8,5)
        for s,tag,clr in [(self.a,'A',BLUE),(self.b,'B',TEAL)]:
            xx=x(s[0]);yy=y(s[1])
            self.line([(xx,238),(xx,yy)],clr,1.5,5)
            self.circle(xx,yy,5,clr,WHITE,1.8,5)
            self.badge(xx,222,tag,clr)
            w(xx+(24 if tag=='A' else -24),228,metric(s[1],3)+' m',18,clr,True,'start' if tag=='A'else'end',175)
        for i in range(5):
            dist=p['length_m']*i/4
            self.line([(x(dist),418),(x(dist),425)],DIM,1,5)
            w(x(dist),445,metric(dist,2)+' m',14,DIM,False,'middle',92)
        for i,(zh,en,val,ink)in enumerate([
          ('净落差 A − B','Net drop A − B',delta(p['fall_m'],3)+' m',TEAL if p['fall_m']>=0 else RUST),
          ('沿途最大回升','Largest rise',delta(rise,3)+' m',RUST if rise else TEAL),
          ('平均坡度','Mean grade',delta(p['grade_pct'],2)+'%',INK)]):
            u=(1010,1230,1452)[i];w(u,489,t(zh,en),15,DIM,True);w(u,529,val,28,ink,True,maxw=173)
        note=t('计算回升不足 1 毫米，横纵比例不同。请核对实测精度。','Rise under 1 mm. Independent scales. Verify survey accuracy.') if 0<rise<.001 else t('地面标高与水平距离按不同尺度绘制。直线不代表实际水流路径。','Independent scales. The section does not predict a surface flow path.')
        w(1010,565,note,15,DIM,maxw=607)
        self.rule(586,1010,1626)
    def footer(self):
        d,t,w=self.d,self.t,self.txt
        e=self.e;p=self.p;run=self.trial
        self.rule(974,c=INK)
        warn=bool(p['rise_m'] or p['excluded'])
        w(52,1012,t('设计核查','DESIGN REVIEW'),17,RUST,True)
        w(242,1012,t('剖线穿过禁改区，请另找入口。','Transect crosses an exclusion. Check another inlet.')if p['excluded']else
          t('沿线有上坡，先复核入口和路缘标高。','Ground rises. Verify inlet and kerb levels.') if warn else
          t('继续核对路缘、雨水口和溢流去向。','Check kerbs, inlets and overflow routes.'),20,INK,True,maxw=686)
        w(52,1054,t('边缘长度按水平投影计。边缘低于 A，只说明两处原地面有高差。','Rim lengths are horizontal projections. A lower edge only indicates a ground level difference.'),16,DIM,maxw=912)
        w(52,1086,t('剖线、等高线和边缘都不决定接水比例。应另核硬地连接、入口尺寸和堵塞情况。','Check pavement connections, inlet dimensions and blockages before assigning runoff.'),16,DIM,maxw=912)
        w(1010,1012,t('本轮接入量','Routed share'),17,TEAL,True)
        w(1625,1012,t('折算硬地  ','Equivalent area  ')+metric(run['equivalent_m2'])+' m²',17,INK,True,'end',417)
        w(1010,1054,t('以 0%、本次及原案复算同一场雨。溢流和步长仍需单独核对。','One storm and three shares. Verify flooding and time steps.'),16,DIM,maxw=606)
        alerts=[]
        if not run['routing']:alerts.append(t('未评估管网','No routing'))
        if run['worse']:alerts.append(t('溢流风险增大','Possible flooding increase'))
        if run.get('unconverged_pct'):alerts.append(t('未收敛步 ','Unconverged steps ')+metric(run['unconverged_pct'])+'%')
        if run.get('flooded'):alerts.append(t('溢流节点 ','Flooded nodes ')+str(run['flooded']))
        w(1010,1086,'   /   '.join(alerts) if alerts else t('请查看模型检查表及警告记录。','Review model checks and warnings.'),16,RUST if alerts else DIM,True,maxw=617)
        self.rule(1115)
        u,v=p['start']
        w(52,1147,'A   '+metric(u,3)+'  /  '+metric(v,3)+' m',15,INK,True,maxw=389)
        u,v=p['end']
        w(468,1147,'B   '+metric(u,3)+'  /  '+metric(v,3)+' m',15,INK,True,maxw=411)
        w(1626,1147,t('本地 X、Y 坐标    /    原地面三角网','Local X, Y    /    Ground TIN')+'    ·    '+str(d['origin'][1])[:12],15,DIM,False,'end',692)
    def draw(self):
        self.header();self.plan();self.rim();self.profile()
        self.line([(990,161),(990,951)],GRID,1.2,1)
        self.sub(1010,625,'03',self.t('同一场雨的接入对照','Three shares under one storm'))
        relief_curve.draw(self,self.d,self.en)
        self.footer();return self

def draw(doc,en=False):return Board(doc,en).draw()
def write(root,doc,en=False):
    root=Path(root)
    sheet=draw(doc,en)
    names=['Relief.'+ext for ext in ('pdf','svg','png','psd')]
    if any((root/f).exists() or (root/f).is_symlink()for f in names):raise FileExistsError('图纸已存在 / Sheet already exists')
    with (root/names[1]).open('x',encoding='utf8')as f:
        f.write(sheet.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1))
    pdf_book(root/names[0],[sheet])
    with sheet.pixels(150)as im:im.save(root/names[2],dpi=(150,150))
    save_editable_psd(root/names[3],sheet,150)
    return names
