"""A local, paired SWMM yard experiment on an A3 landscape sheet.

No simulation takes place here. Layout coordinates are presentation inputs only.
The section uses scaled layer depths and a schematic width. The plan is 1:150.
"""
from __future__ import annotations

from collections import OrderedDict
from math import sin, cos, pi, ceil, floor, log10, isfinite, hypot, fsum, isclose
from pathlib import Path
from random import Random

from sheet import Sheet, pdf_book
from native_psd import save_editable_psd
from change_plate import _width

PAPER = '#faf9f3'
INK = '#153e39'
MUTED = '#486760'
HAIR = '#c6d4cd'
IVORY = '#fffef7'
TEAL = '#057c70'
DEEP = '#065e58'
ORANGE = '#bc5726'
BLUE = '#426184'
TURF = '#a6bf83'
PAVE = '#d2cdc0'
WATER = '#278897'
RUST = '#965023'
DPI = 150


def _require(value):
    if not value:
        raise ValueError('院子计算或平面参数不匹配，请重新试算 / Yard layout or result mismatch. Run again.')


def _same(a,b):
    return isclose(a,b,abs_tol=1e-7,rel_tol=1e-7)


def _check(data):
    _require(data['schema']=='Flowline.yard/1')
    a,c,m = data['area'],data['capture'],data['minutes']
    x,y = data.get('x',6),data.get('y',2)
    _require(a in (10,20,40,60,80) and c in (0,25,50,75,100) and m in (15,30,60,120))
    _require(5 <= x <= 25-a/10+1e-8 and 0 <= y <= 10)
    step,n = data['step_s'],data['n']
    q = data['assumptions']
    _require((q['width_m'],q['height_m'],q['green_m2'],q['slope_pct'],q['aspect'])==(25,20,100,1,'S'))
    _require(q['evap_mm_d']==q['links']==0 and q['outfall']=='FREE' and q['tail_s']==14400)
    _require(data['rain_mm']==30 and data['rain_m3']==15 and data['intensity_mm_h']*m==1800)
    _require(0<step<=60 and n*step==m*60+q['tail_s'])
    cur,des=data['current'],data['design']
    for d,area in ((cur,0),(des,a)):
        _require(d['garden_m2']==area and d['imperv_m2']==400-area)
        v=d['series']
        _require(len(v)==n and all(isfinite(y) and y>=0 for y in v))
        peak=max(v)
        _require(peak>0 and _same(peak,d['peak_lps']) and (v.index(peak)+1)*step==d['peak_s'])
        _require(_same((fsum(v)-v[-1]/2)*step/1000,d['volume_m3']))
    _require(_same(des['captured_m2'],(400-a)*c/100))
    _require(_same(des['capture_pct'],c))
    _require(abs(des['infil_m3']+des['storage_change_m3']+des['runoff_m3']-15)<.003)
    lid=des['lid']
    _require(_same(lid['direct_m3'],a*.030))
    _require(abs(lid['direct_m3']+lid['paving_inflow_m3']-lid['inflow_m3'])<.001)
    _require(abs(lid['storage_change_m3']+lid['surface_m3']+lid['evap_m3']+
                 lid['infil_m3']+lid['drain_m3']-lid['inflow_m3'])<.003)
    _require(lid['drain_m3']==lid['evap_m3']==0)
    for key,out in (('peak_lps','peak_pct'),('volume_m3','volume_pct')):
        _require(_same(data['delta'][out],100*(1-des[key]/cur[key])))


def _coord(z):
    return f'{z:.3f}'.rstrip('0').rstrip('.')


def _duration(sec):
    return f'{sec//3600:02d}:{(sec//60)%60:02d}:{sec%60:02d}'


def _steps(v):
    q=10**floor(log10(v/4))
    step=next(k*q for k in (1,1.25,1.5,2,2.5,3,4,5,6,8,10) if k*q>=v/4)
    return step,ceil(v/step-1e-6)


class _Yard(Sheet):
    def __init__(self,data,en):
        _check(data)
        self.en=bool(en)
        self.d=data
        self.c,self.b=data['current'],data['design']
        self.area,self.pct=data['area'],data['capture']
        self.u,self.v=data.get('x',6),data.get('y',2)
        self.rng=Random(7216)
        title=self.t('院子里的 15 m³ 雨水去了哪里？','Where does 15 m³ of rain go?')
        super().__init__(title)
        self.groups=OrderedDict((n,[]) for n in (
            '01 Paper','02 Plan','03 Planting','04 Plan details',
            '05 Garden section','06 Flow and comparison','07 Type'))
        self.r(0,0,1680,1188,PAPER,g=1)

    def t(self,z,e):
        return e if self.en else z

    def txt(self,x,y,s,size=16,col=INK,b=False,align='start',w=None):
        # SVG and TySh collapse whitespace. Use the same strings in PDF and for measuring.
        s=' '.join(str(s).split())
        if w and _width(s,size,b)>w:
            size=round(size*w/_width(s,size,b)-.06,2)
            if size<13:
                raise ValueError(f'Caption too wide: {s}')
        self.text(x,y,s,size,col,b,align)

    def band(self,x,y,n,label):
        self.txt(x,y,n,19,TEAL,True)
        self.line([(x+36,y-17),(x+36,y+1)],TEAL,1.5)
        self.txt(x+51,y,label,22,INK,True)

    def arrow(self,x,y,u,v,col,sw=1.6,sz=6,g=4):
        a,b=u-x,v-y
        k=sz/hypot(a,b)
        a,b=a*k,b*k
        self.line([(x,y),(u,v)],col,sw,g)
        self.line([(u-a-.56*b,v-b+.56*a),(u,v),(u-a+.56*b,v-b-.56*a)],col,sw,g)

    def dash(self,x,y,u,v,col,w=1,g=4,dash=5):
        length=hypot(u-x,v-y)
        if length<.1:return
        a,b=(u-x)/length,(v-y)/length
        for j in range(ceil(length/(dash*1.65))):
            h=dash*1.65*j
            e=min(h+dash,length)
            self.line([(x+h*a,y+h*b),(x+e*a,y+e*b)],col,w,g)

    def header(self):
        w,t=self.txt,self.t
        self.r(53,35,6,15,TEAL,g=1)
        w(70,49,t('FLOWLINE   /   景观水文课     ·     院子实算','FLOWLINE   /   LANDSCAPE HYDROLOGY     ·     COURTYARD STUDY'),16,TEAL,True,w=671)
        w(51,104,self.title,42,INK,True,w=710)
        for x,title,value,unit in (
            (826,t('合成等强雨','Uniform storm'),self.d['minutes'],'min'),
            (1091,t('平均雨强','Rain intensity'),self.d['intensity_mm_h'],'mm/h'),
            (1364,t('降雨','Rain')+'   500 m² × 30 mm',self.d['rain_m3'],'m³')):
            w(x,51,title,17,MUTED,True)
            s=f'{value:g}'
            w(x,104,s,40,INK,True)
            w(x+_width(s,40)+10,103,unit,20,MUTED)
        self.line([(53,132),(1627,132)],INK,1.8)
        self.line([(794,162),(794,923)],HAIR,1.1)

    def leaf(self,x,y,r,colour,g=3,ry=None):
        points=[]
        for i in range(15):
            a=i*2*pi/15
            f=self.rng.uniform(.83,1.11)
            points.append((x+r*f*cos(a),y+(ry or r)*f*sin(a)))
        self.poly(points,colour,g=g)

    def tree(self,x,y,r):
        # Illustrative crowns in the retained western strip. No hydraulic footprint.
        rnd=self.rng
        self.leaf(x+4,y+7,r,'#809470')
        self.leaf(x,y,r,'#658861')
        for j in range(12):
            a=2*pi*j/12
            u=x+r*.67*cos(a)
            v=y+r*.67*sin(a)
            self.leaf(u,v,r*.349,rnd.choice(['#8eac6d','#82a068','#8ba55d','#698d58']))
        for j in range(51):
            a=rnd.uniform(0,2*pi)
            rr=r*.87*rnd.random()**.53
            u=x+rr*cos(a)
            v=y+rr*sin(a)
            palette=['#b2bf68','#c4c97a','#afc373','#85ab65'] if u+v<x+y else ['#6d9256','#89a76b','#779453','#648654']
            self.leaf(u,v,rnd.uniform(3,r*.235),rnd.choice(palette))
        for i in range(8):
            a=i*pi/4+rnd.uniform(-.21,.21)
            u=x+cos(a)*r*.28
            v=y+sin(a)*r*.28
            self.line([(x,y),(u,v),(x+cos(a+.15)*r*.73,y+sin(a+.15)*r*.73)],'#4a7653',.86,3)
            self.line([(u,v),(x+cos(a-.25)*r*.58,y+sin(a-.25)*r*.58)],'#627d4b',.52,3)
        self.circle(x,y,2,'#3f6950',g=3)

    def rosette(self,x,y,r,variant,g=3):
        palettes=[('#367765','#739b66','#a9ba72'),('#0a615d','#279086','#75ba9a'),
                  ('#28674f','#85a549','#c9c973')]
        shade,mid,tip=palettes[variant]
        self.circle(x+1.1,y+1.7,r*.87,shade,g=g)
        for i in range(9):
            a=2*pi*i/9+self.rng.uniform(-.15,.15)
            u,v=r*cos(a),r*sin(a)
            self.poly([(x,y),(x+.5*u+.15*v,y+.5*v-.15*u),(x+u,y+v),
                       (x+.43*u-.16*v,y+.43*v+.16*u)],tip if i>4 else mid,g=g)
        self.circle(x,y,r*.19,'#e4b35f' if variant==2 else tip,g=g)

    def plan(self):
        t,w=self.t,self.txt
        k=4000/150
        x0,y0=760-25*k,224
        x1,y1=760,y0+20*k
        left=x0+5*k
        gx,gy=x0+self.u*k,y1-(self.v+10)*k
        gw,gh=self.area*k/10,10*k
        gx1,gy1=gx+gw,gy+gh
        self.band(53,174,'01',t('从铺装中留出一座花园','Make room for a rain garden'))
        w(653,173,t('总平面  1:150','Site plan  1:150'),16,MUTED,True,'end')
        self.poly([(725,182),(735,149),(743,182),(735,176)],INK,g=4)
        self.poly([(735,155),(741,179),(735,174)],PAPER,g=4)
        w(747,175,'N',15,INK,True)
        rnd=self.rng
        # All clipping is explicit, including the half-width edge pavers.
        self.r(x0,y0,25*k,20*k,'#ece7da',g=2)
        for row in range(20):
            for col in range(11):
                a=max(left,left+(2*col-row%2)*k)
                b=min(x1,left+(2*col+2-row%2)*k)
                if b<=a:continue
                c=rnd.choice(('#eae6db','#ede9df','#eeeae0','#ede9df','#eae7dc','#eae6db','#e8e3d8'))
                self.r(a,y0+row*k,b-a,k,c,'#d6d2c6',.51,g=2)
            for i in range(20):
                a=left+rnd.uniform(1,x1-left-3)
                h=y0+row*k+rnd.uniform(1,k-1)
                self.line([(a,h),(a+1.4,h)],'#ccc8bc',.54,2)
        self.r(x0,y0,5*k,20*k,'#c8d7b3',g=2)
        for i in range(365):
            x=rnd.uniform(x0+3,left-3)
            y=rnd.uniform(y0+6,y1-2)
            c=rnd.choice(('#a1bd90','#8eaa70','#99b581','#edf0cf'))
            self.line([(x-2,y-3),(x,y),(x+1.7,y-3.7)],c,.81,2)
        for j in range(43):
            self.rosette(rnd.uniform(x0+13,left-13),rnd.uniform(y0+12,y1-13),
                         rnd.uniform(4,10),rnd.choice((0,2)))
        for dx,dy,r in ((48,58,36),(85,139,39),(42,213,33),(69,307,46),(91,401,31),(45,472,35)):
            self.tree(x0+dx,y0+dy,r)
        self.line([(left,y0),(left,y1)],'#647e66',1.3,3)
        self.r(x0,y0,25*k,20*k,None,'#517168',1.45,g=3)
        # A 10 m tall footprint always leaves a clear lane for the label on one side.
        east=x1-gx1>=gx-left
        edge=gx1 if east else gx
        space=x1-gx1 if east else gx-left
        cx=edge+space*.54*(1 if east else -1)
        cy=gy+gh/2
        label=min(186,space-27)
        # Slope arrows reference the common southward fall, never the modelled connection.
        for column in range(4):
            a=left+(2.5+5*column)*k
            for j in (3,10,17):
                h=y0+j*k
                if gx-14<a<gx1+14 and gy-30<h<gy1+30:continue
                if abs(cy-h)<58 and abs(cx-a)<label/2+9:continue
                if abs(cy-h)<22 and min(edge,cx)-5<a<max(edge,cx)+5:continue
                if abs(h-gy1)<22 and a<gx:continue
                if abs(a-gx)<11 and h>gy1:continue
                self.arrow(a,h-15,a,h+15,'#93988c',1.22,5.3,3)
        # XY guides extend from the south-west corner, including when the bed touches an edge.
        self.dash(x0,gy1,gx,gy1,RUST,.99,4)
        self.dash(gx,gy1,gx,y1,RUST,.99,4)
        self.r(gx,gy,gw,gh,TEAL,g=4)
        self.r(gx+3,gy+3,gw-6,gh-6,'#509e87',g=4)
        # A paler rectangular planting bed shows the interior without inventing a channel.
        margin=min(13,gw*.14)
        self.r(gx+margin,gy+margin,gw-2*margin,gh-2*margin,'#72b99c',g=4)
        for j in range(round(gw*.67)):
            xx=rnd.uniform(gx+4,gx1-4)
            yy=rnd.uniform(gy+4,gy1-4)
            self.circle(xx,yy,rnd.uniform(.6,1.8),rnd.choice(('#a3daba','#8bc9aa','#4d9b87')),g=4)
        for j in range(15):
            for i in range(max(1,round(gw/22))):
                x=gx+gw*(i+.5+rnd.uniform(-.11,.11))/max(1,round(gw/22))
                y=gy+gh*(j+.5+rnd.uniform(-.08,.08))/15
                if gw>45 and .32<(x-gx)/gw<.68 and j%3!=0:
                    self.rosette(x,y,rnd.uniform(2.5,3.8),1,4)
                else:self.rosette(x,y,rnd.uniform(4.3,6.8),rnd.choice((0,1,1,2)),4)
        self.r(gx,gy,gw,gh,None,IVORY,4.4,g=4)
        self.r(gx,gy,gw,gh,None,ORANGE,1.8,g=4)
        self.circle(gx,gy1,4.6,ORANGE,IVORY,1.2,g=4)
        self.line([(edge,cy),(cx,cy)],INK,1.4,4)
        self.circle(edge,cy,3.7,INK,IVORY,1,g=4)
        self.r(cx-label/2,cy-33,label,66,IVORY,g=4)
        w(cx,cy-5,t('雨水花园','Rain garden'),19,DEEP,True,'middle',label-8)
        w(cx,cy+19,f'{self.area/10:g} × 10 m · {self.area:g} m²',16,INK,True,'middle',label-8)
        for i in range(26):
            a=x0+i*k
            self.line([(a,y0-8 if i%5==0 else y0-3),(a,y0)],MUTED,1,4)
            if i%5==0:w(a,209,str(i),15,MUTED,False,'middle')
        for j in range(21):
            y=y1-j*k
            self.line([(x0-(8 if j%5==0 else 3),y),(x0,y)],MUTED,1,4)
            if j%5==0:w(x0-16,y+5,str(j),15,MUTED,False,'end')
        w(53,209,'m',15,MUTED,True)
        out=x0+12.5*k
        # Marker sits below the boundary so the full rectangle remains visible at Y=0.
        self.poly([(out-7,y1+6),(out+7,y1+6),(out,y1+16)],DEEP,g=4)
        w(out,792,t('自由排口','Free outfall'),16,DEEP,True,'middle')
        for j in range(5):
            self.r(x0+k*j,779,k,7,INK if j%2==0 else PAPER,INK,.95,4)
        w(x0+5*k+10,790,'5 m',15,INK,True)
        self.arrow(596,773,596,793,MUTED,1.6,5.5,4)
        w(611,790,t('全场向南 1%','1% fall south'),16,MUTED,True)
        self.area_ledger()

    def area_ledger(self):
        t,w=self.t,self.txt
        w(53,829,t('地表组成','Surface cover'),17,INK,True)
        w(760,829,t('花园西南角','Garden SW corner')+
          f'    X {_coord(self.u)} m    Y {_coord(self.v)} m',16,RUST,True,'end',412)
        x0=151
        for y,label,a in ((860,t('现状','Existing'),0),(898,t('方案','Design'),self.area)):
            w(53,y+5,label,16,INK,True)
            x=x0
            for area,c in ((100,TURF),(a,TEAL),(400-a,PAVE)):
                if area:
                    width=(760-x0)*area/500
                    self.r(x,y-10,width,20,c,g=4)
                    x+=width
        for x,c,s in (
            (53,TURF,t('保留绿地  100 m²','Planting  100 m²')),
            (266,TEAL,t('花园','Garden')+f'  {self.area:g} m²'),
            (478,PAVE,t('铺装','Paving')+f'  400 → {400-self.area:g} m²')):
            self.r(x,923,13,13,c,g=4)
            w(x+22,935,s,15.6,MUTED,True)

    def grass(self,x,y,h,b,dark=False):
        rnd=self.rng
        colours=(['#4c713c','#5a7654','#375f46','#84a163'] if dark else
                 ['#58794d','#8c9d45','#94ac61','#568368','#a8af56'])
        for i in range(9):
            a=i/4-1
            dx=b*a*rnd.uniform(.86,1.07)
            dy=-h*(1-.54*abs(a))*rnd.uniform(.86,1.12)
            u=x+dx
            end=y+dy
            self.poly([(x+3*a-1.2,y+1),(x+.2*dx-1.1,y+dy*.68),
                       (x+.5*dx-.7,y+dy*.91),(u,end),(x+.5*dx+1.1,y+dy*.86),
                       (x+.21*dx+1.6,y+dy*.63),(x+3*a+1.2,y+1)],rnd.choice(colours),g=5)
        for i in range(3):
            u=x+rnd.uniform(-b*.65,b*.65)
            v=y-h*rnd.uniform(.93,1.25)
            self.line([(x,y),(x+(u-x)*.18,y-h*.58),(u,v)],'#77844e',.88,5)
            self.leaf(u,v,1.7,rnd.choice(['#ca782e','#ab7747','#d5a958']),5,3.3)

    def section(self):
        t,w,rnd=self.t,self.txt,self.rng
        self.band(826,174,'02',t('雨水怎样进入花园？','How does the garden receive water?'))
        w(1627,173,t('构造示意   /   非施工图','Section   /   diagram only'),15.5,MUTED,True,'end',226)
        garden=self.d['assumptions']['garden']
        lid=self.b['lid']
        # The drawing shows available headroom only. No inferred water surface.
        datum=291
        floor_y=datum+garden['berm_mm']*.2
        base=floor_y+garden['soil_mm']*.2
        a,b=826,1198
        def surface(x):
            f=max(0,min(1,(x-899)/57,(1180-x)/55))
            return datum+(floor_y-datum)*f*f*(3-2*f)
        top=[(x,surface(x)) for x in range(a,b+1,2)]
        for j,col in enumerate(('#d8c499','#e2d1b3','#efe3c9','#f4eddd')):
            self.r(a,base+j*5,b-a,5.5,col,g=5)
        self.poly(top+[(b,base),(a,base)],'#d7b385',g=5)
        for i in range(7):
            h=base-9-i*11
            pts=[(x,h+1.2*sin(x/18+i)+.63*sin(x/7+i*.2))for x in range(a+2,b-1,6)]
            self.line(pts,'#c59c74' if i%2 else '#e6c99d',.86,5)
        for _ in range(375):
            x=rnd.uniform(a+3,b-3)
            y=rnd.uniform(surface(x)+8,base-3)
            self.circle(x,y,rnd.uniform(.45,1.35),rnd.choice(['#f6dba9','#b98457','#ba935c','#e5c6a6']),g=5)
        self.poly(top+[(x,y+6)for x,y in top[::-1]],'#865f44',g=5)
        for _ in range(77):
            x=rnd.uniform(895,b-3)
            self.leaf(x,surface(x)+3,rnd.uniform(1.4,3.8),rnd.choice(['#bd905d','#6c563b','#825337','#d5ad79']),5,1.19)
        self.line(top,'#6f5e3f',1.1,5)
        self.r(a,datum,69,12,'#d1c9b5','#9e9d8b',.8,5)
        for x in (845,867,888):
            self.line([(x,datum),(x,datum+12)],'#a59c8c',1.05,5)
        self.dash(896,datum,1177,datum,WATER,1.2,5)
        self.line([(a,base),(b,base)],'#946b45',1.27,5)
        for x,h,r,k in ((912,22,12,1),(933,49,13,0),(951,39,13,1),(969,63,15,0),
                         (987,40,12,1),(1003,29,10,1),(1097,43,15,0),(1116,60,15,0),
                         (1132,41,11,1),(1149,78,19,1),(1165,39,13,0),(1184,44,12,1)):
            y=surface(x)
            for _ in range(5):
                dx=rnd.uniform(-r,r)
                dy=rnd.uniform(10,h*1.28)
                dy=min(dy,base-y-5)
                path=[(x,y+1),(x+.67*dx,y+dy*.39),(x+.52*dx,y+dy*.74),(x+dx,y+dy)]
                self.line(path,'#916449',.76,5)
                self.line([path[2],(x+dx*.2+4,y+dy*.93)],'#aa7949',.59,5)
            self.grass(x,y,h,r,k)
        # Vertical depths share one scale. The section width does not imply a built side slope.
        for y,text,color in (
            (datum,t('表面蓄深','Storage'),TEAL),
            (floor_y,t('种植土','Soil'),RUST)):
            lower=floor_y if y==datum else base
            self.line([(1195,y),(1213,y)],color,1.1,5)
            self.line([(1195,lower),(1213,lower)],color,1.1,5)
            self.line([(1207,y),(1207,lower)],color,1.2,5)
            self.line([(1203,y+4),(1211,y-4)],color,1.2,5)
            self.line([(1203,lower+4),(1211,lower-4)],color,1.2,5)
            h=(y+lower)/2
            w(1219,h-3,text,14.1,color,True,w=80)
            w(1219,h+15,f'{(lower-y)*5:.0f} mm',14.8,color,True,w=81)
        if self.pct:
            w(826,231,t('铺装来水','Paving inflow'),15.5,TEAL,True,w=111)
            self.arrow(827,250,910,282,TEAL,1.96,6,5)
        else:
            w(826,231,t('未接铺装','Disconnected'),15.5,MUTED,True,w=111)
        w(1047,220,t('直接降雨','Direct rain'),15.7,TEAL,True,'middle')
        for i in range(7):
            x=1014+11*i
            self.line([(x,231+i%3*5),(x,239+i%3*5)],'#77b5b2',1.3,5)
            self.line([(x,247+(i+1)%3*4),(x,257+(i+1)%3*4)],'#79aba7',1.25,5)
            self.line([(x,267+i%2*5),(x,277+i%2*5)],'#77b5b2',1.2,5)
        for i in range(3):
            x=1030+18*i
            z=357 if i%2 else 348
            self.arrow(x,309,x,z,IVORY,4,5.3,5)
            self.arrow(x,309,x,z,TEAL,1.85,5.3,5)
        self.r(1007,364,82,24,'#f6e2bc',g=5)
        w(1048,381,t('土层蓄水','Soil store'),14.5,INK,True,'middle')
        w(826,459,t('植被占表面容积','Plant volume')+f" {100*garden['vegetation_fraction']:g}%   ·   "+
          t('土壤孔隙率','Porosity')+f" {100*garden['porosity']:g}%   ·   "+
          t('饱和导水率','Ksat')+f" {garden['conductivity_mm_h']:g} mm/h",15.2,MUTED,False,w=457)
        w(826,486,t('虚线为表面蓄水上限。图中未推算实际水位。','Dashes mark the storage limit. Water levels are not shown.'),15.3,MUTED,w=461)
        self.line([(1312,206),(1312,490)],HAIR,1.2,5)
        w(1334,222,t('铺装径流接入比例','Paving runoff routed'),16,INK,True,w=218)
        w(1627,222,f'{self.pct:g}%',24,TEAL,True,'end')
        fraction=self.pct/100
        self.r(1334,239,293,11,PAVE,g=5)
        if fraction:self.r(1334,239,293*fraction,11,TEAL,g=5)
        w(1334,275,t('接入 / 剩余铺装','Routed / paved'),15.5,MUTED)
        w(1627,275,f"{self.b['captured_m2']:g} / {400-self.area:g} m²",16,INK,True,'end')
        self.line([(1334,290),(1627,290)],HAIR,1,5)
        w(1334,315,t('花园水量收支','Garden balance'),17,INK,True)
        w(1627,315,'m³',16,MUTED,True,'end')
        for j,(name,key,col) in enumerate((
            (t('直接降雨','Direct rain'),'direct_m3',BLUE),
            (t('铺装来水','Paving inflow'),'paving_inflow_m3',BLUE),
            (t('地表溢出','Surface outflow'),'surface_m3',RUST),
            (t('底部下渗','Bottom seepage'),'infil_m3',RUST),
            (t('蓄水净增','Net storage gain'),'storage_change_m3',TEAL))):
            y=345+j*32
            value=lid[key]
            if j==4:self.line([(1334,y-22),(1627,y-22)],HAIR,1,5)
            self.r(1334,y-10,10,10,col,g=5)
            w(1356,y,name,16,col,j==4,w=186)
            w(1627,y,f'{value:.4f}',18,col,True,'end')

    def curves(self):
        t,w=self.t,self.txt
        self.line([(826,509),(1627,509)],HAIR,1.1,6)
        self.band(826,548,'03',t('自由排口的流量过程','Flow at the free outfall'))
        def marker(x,y,c,base,shared=False):
            if base:self.circle(x,y,7.8 if shared else 4.5,None if shared else PAPER,c,1.9,6)
            else:
                r=4.35 if shared else 6
                self.poly([(x-r,y),(x,y-r),(x+r,y),(x,y+r)],c,PAPER,.85,6)
        for x,c,base,txt in ((1376,BLUE,True,t('现状','Existing')),(1523,TEAL,False,t('方案','Design'))):
            self.line([(x,541),(x+28,541)],c,2.4,6)
            marker(x+14,541,c,base)
            w(x+38,547,txt,15.8,c,True)
        m=self.d['minutes']
        duration=m+30
        step=self.d['step_s']
        count=duration*60//step
        left,right,top,bottom=874,1626,608,764
        xt=lambda minute:left+(right-left)*minute/duration
        ystep,nt=_steps(max(self.c['peak_lps'],self.b['peak_lps']))
        y_max=max(nt*ystep,self.c['peak_lps'],self.b['peak_lps'])
        yt=lambda v:bottom-(bottom-top)*v/y_max
        w(826,586,'L/s',15.2,MUTED,True)
        self.r(left,top,xt(m)-left,bottom-top,'#e3efeb',g=6)
        self.r(left,574,xt(m)-left,7,WATER,g=6)
        self.dash(xt(m),581,xt(m),bottom,TEAL,1.24,6)
        w(xt(m)-8,601,t('降雨','Rain')+f'  {m:g} min',14.2,DEEP,True,'end')
        w(xt(m)+8,601,t('雨后','Dry')+'  30 min',14.2,MUTED,False,w=right-xt(m)-10)
        for j in range(nt+1):
            y=yt(j*ystep)
            self.line([(left,y),(right,y)],HAIR if j else MUTED,.88 if j else 1.15,6)
            w(left-12,y+5,f'{j*ystep:g}',14.6,MUTED,False,'end',40)
        tick={15:5,30:10,60:15,120:30}[m]
        for k in range(0,duration+1,tick):
            x=xt(k)
            self.line([(x,bottom),(x,bottom+6)],MUTED,1,6)
            w(x,bottom+24,str(k)+(' min' if k==duration else ''),14.6,MUTED,False,'end' if k==duration else 'middle')
        series=[(side,c,[(left,bottom)]+[(xt(k*step/60),yt(q)) for k,q in enumerate(side['series'][:count],1)])
                for side,c in ((self.c,BLUE),(self.b,TEAL))]
        for i,(_,_,pts) in enumerate(series):
            # Draw every saved point in the window. No smoothing or resampled peaks.
            if not i:self.poly(pts+[(right,bottom)],'#c5d7df',g=6)
            else:self.poly(pts+[(right,bottom)],'#b7d9c9',g=6)
        for i,(_,c,pts) in enumerate(series):
            self.line(pts,c,2.7 if i else 2.4,6)
        tight=abs(yt(self.c['peak_lps'])-yt(self.b['peak_lps']))<11
        for i,(side,c,_) in enumerate(series):
            marker(xt(side['peak_s']/60),yt(side['peak_lps']),c,i==0,tight)
        self.line([(826,807),(1627,807)],HAIR,1.15,6)
        rows=[(t('现状','Existing'),self.c,BLUE),(t('方案','Design'),self.b,TEAL)]
        cols=(826,1121,1360,1627)
        for j,name in enumerate((t('全时段','Full run'),t('峰值','Peak')+'  L/s',t('首次峰时','First peak')+'  h:m:s',t('排出量','Outflow')+'  m³')):
            w(cols[j],831,name,16,INK,True,'start' if not j else 'end')
        for i,(name,case,c) in enumerate(rows):
            y=863+i*34
            for j,v in enumerate((name,f"{case['peak_lps']:.3f}",_duration(case['peak_s']),f"{case['volume_m3']:.4f}")):
                w(cols[j],y,v,18,c,True,'start' if not j else 'end')
        self.r(815,909,822,38,'#dfebe2',g=6)
        delta=self.d['delta']
        w(826,935,t('相对现状削减','Reduction'),17,DEEP,True)
        w(1121,935,f"{delta['peak_pct']:.2f}%",22,DEEP,True,'end')
        w(1360,935,'—',17,MUTED,False,'end')
        w(1627,935,f"{delta['volume_pct']:.2f}%",22,DEEP,True,'end')

    def notes(self):
        w,t=self.txt,self.t
        lid=self.b['lid']
        self.line([(53,970),(1627,970)],INK,1.52)
        if lid['surface_m3']>.0005:
            read=t(f"花园收到 {lid['inflow_m3']:.4f} m³，其中 {lid['surface_m3']:.4f} m³ 从表面溢出。接入的径流未必都能留住。试加宽花园，再看溢出量。",
                   f"Of {lid['inflow_m3']:.4f} m³ entering the garden, {lid['surface_m3']:.4f} m³ leaves at the surface. Try a wider bed and compare surface outflows.")
            if self.area==80:
                read=t(f"花园收到 {lid['inflow_m3']:.4f} m³，其中 {lid['surface_m3']:.4f} m³ 从表面溢出。接入的径流未必都能留住。",
                       f"Of {lid['inflow_m3']:.4f} m³ entering the garden, {lid['surface_m3']:.4f} m³ leaves at the surface. Routing runoff to the garden does not guarantee retention.")
        elif self.pct:
            other=60 if self.d['minutes']==15 else 15
            read=t(f"花园蓄水净增 {lid['storage_change_m3']:.4f} m³，雨后仍可能流走。保持总雨量，把历时改成 {other} 分钟，观察排口峰值怎样变化。",
                   f"The garden gained {lid['storage_change_m3']:.4f} m³ in storage. Water may leave later. Keep rain depth fixed. Try {other} min and check peak flow again.")
        else:
            read=t(f"铺装没有接入。花园仍直接承接 {lid['direct_m3']:.4f} m³ 降雨。保持面积和雨时，试把接入比例调至 50%，再对照排口峰值。",
                   f"Paving is disconnected. The garden still receives {lid['direct_m3']:.4f} m³ of rain. Keep area and storm fixed, route 50% and compare peaks.")
        z=self.d['step_s']
        a,b,c=self.b['runoff_m3'],self.b['infil_m3'],self.b['storage_change_m3']
        whole=t(f'15 m³ 降雨 ≈ 地表径流 {a:.4f} + 入渗 {b:.4f} + 蓄水净增 {c:.4f} m³。方案已含花园。地表径流按报告深度折算，与排口积分可有微差。',
                f'15 m³ of rain ≈ {a:.4f} runoff + {b:.4f} infiltration + {c:.4f} net storage gain in m³. Runoff uses reported depth for the whole yard, including the garden.')
        for i,(label,s) in enumerate((
            (t('全院','Yard'),whole),
            (t('读图','Reading'),read),
            (t('时间','Timing'),t(f'横轴从雨开始计时，图示至雨停后 30 分钟。表中含雨后 4 小时。排口峰值取每 {z} 秒保存的最大流量，排出量从初始零流量做梯形积分。',
                              f'Clock starts with rain. Plot ends 30 min after rain stops. Totals include 4 dry hours. Outlet peak uses {z} s samples. Outflow uses trapezoids from zero flow.')),
            (t('边界','Limits'),t('单一汇水区，接入比例作用于剩余铺装径流。区内只平移不改变计算。未模拟蒸发、管网或街道积水。植物与接缝为示意。',
                              'One catchment. Routing applies to remaining paving. Moving the bed alone has no effect. No evaporation, sewers or street flooding. Planting is illustrative.')))):
            y=1000+31*i
            w(53,y,label,17,DEEP,True,w=103)
            w(174,y,s,16.6,INK,i==0,w=1453)
        self.line([(53,1111),(1627,1111)],HAIR,1.2)
        w(53,1144,t('教学假设','Teaching model')+f"   /   SWMM {self.d['engine']}     ·     current.inp   +   design.inp     ·     Summary.json     ·     Yard.csv     ·     Layout.json",15.5,MUTED,False,w=1300)
        w(1627,1144,'FLOWLINE    /    A3',15.5,DEEP,True,'end')

    def build(self):
        self.header()
        self.plan()
        self.section()
        self.curves()
        self.notes()
        return self


def overview(data:dict,en=False)->Sheet:
    """Return an editable sheet without writing files or mutating the input."""
    return _Yard(data,en).build()


def render(root:Path,data:dict,en=False)->dict:
    root=Path(root)
    names=['Yard.'+ext for ext in ('pdf','png','psd','svg')]
    if not root.is_dir():raise FileNotFoundError(root)
    if any((root/f).exists() or (root/f).is_symlink() for f in names):
        raise FileExistsError('请使用新的图纸目录 / Choose a fresh drawing folder')
    sheet=overview(data,en)
    # Physical units only on the delivery SVG. Preview and rasterisation use the viewBox.
    svg=sheet.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1)
    with (root/names[3]).open('x',encoding='utf8') as f:f.write(svg)
    pdf_book(root/names[0],[sheet])
    with sheet.pixels(DPI) as im:im.save(root/names[1],dpi=(DPI,DPI))
    count=save_editable_psd(root/names[2],sheet,DPI)
    return dict(files=names,dpi=DPI,width_mm=420,height_mm=297,editable=count)
