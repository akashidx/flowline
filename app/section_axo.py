"""Model-only rain-garden cutaway, drawn with Sheet primitives. No underlying site claims."""
from __future__ import annotations
import math
import random

PAPER='#f9f8f2'
INK='#153d3d'
RUST='#b74b25'
BLUE='#255d84'
GREEN='#0d7460'
DIM='#516964'

def _mix(a,b,t):
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}'for i in (1,3,5))

def _at(a,b,f):
    return a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])

def _curve(a,b,c,n):
    return [_at(_at(a,b,i/n),_at(b,c,i/n),i/n)for i in range(n+1)]

def _step(p,d,e=0):
    return (p[0]+d,p[1]+e)

def _surface(foot,u,v):
    return 179+238*u-157*v,foot+75*u+61*v

def _corners(y):
    return [_surface(y,x,z)for x,z in ((0,0),(1,0),(1,1),(0,1))]

def _num(x):
    return format(x,'.8g')

def _scale(x,ticks):
    """Piecewise visual scale for the supported parameter range."""
    for (a,u),(b,v) in zip(ticks,ticks[1:]):
        if x<=b:return u+(v-u)*max(0.,(x-a)/(b-a))
    return ticks[-1][1]


class _Sketch:
    def __init__(self,sheet,x,y,w,h,doc,en):
        self.s=sheet;self.r=random.Random(48370)
        self.k=k=min(w/690,h/568)
        if k<=0:raise ValueError('图框尺寸无效 / Invalid frame size')
        self.ox=x+(w-k*690)/2;self.oy=y+(h-k*568)/2
        self.en=en
        self.depth,self.soil,self.pore,self.cond,self.free=vals=tuple(float(doc[key])for key in
            ('height_mm','soil_mm','porosity','conductivity_mmh','void_fraction'))
        if not (all(math.isfinite(v)for v in vals)and self.depth>0 and self.soil>0 and self.cond>=0
                and 0<=self.pore<=1 and 0<=self.free<=1):
            raise ValueError('请检查花园参数 / Check the rain garden inputs')
        self.surf=117.
        self.head=_scale(self.depth,[(10,11),(75,19),(150,33),(225,46),(1000,61)])
        self.thick=_scale(self.soil,[(50,35),(300,62),(500,90),(700,112),(3000,130)])
        self.bed=268+(90-self.thick)*.3

    def xy(self,p):return self.ox+p[0]*self.k,self.oy+p[1]*self.k

    def poly(self,g,p,c,line=None,w=1.):
        self.s.poly([self.xy(pt)for pt in p],c,line,w*self.k,g)

    def line(self,g,p,c,w):
        self.s.line([self.xy(pt)for pt in p],c,w*self.k,g)

    def dot(self,g,p,r,c,line=None,w=1.):
        self.s.circle(*self.xy(p),r*self.k,c,line,w*self.k,g)

    def ellipse(self,g,p,rx,ry,c,m=10,slant=0.):
        self.poly(g,[(p[0]+rx*math.cos(i*math.tau/m),p[1]+ry*math.sin(i*math.tau/m)
                     +slant*math.cos(i*math.tau/m))for i in range(m)],c)

    def words(self,p,zh,en,size,color,bold=False,align='start'):
        self.s.text(*self.xy(p),en if self.en else zh,size*self.k,color,bold,align,g=7)

    def dash(self,g,a,b,c,w=1.15,step=7.,fraction=.57):
        n=max(1,round(math.dist(a,b)/step))
        for i in range(n):self.line(g,[_at(a,b,i/n),_at(a,b,(i+fraction)/n)],c,w)

    def ground(self):
        # A single body of soil. Colour changes mark different sunlit faces only.
        rnd=self.r
        z=self.bed;h=self.thick
        top=_corners(z);base=_corners(z+h)
        for dx,dy,c in [(9,12,'#f1eee4'),(6,9,'#e9e6d9'),(3,6,'#dcdcca'),(1,3,'#cbd1bc')]:
            self.poly(2,[_step(p,dx,dy)for p in base],c)
        B,R,F,L=top
        outline='#805338'
        for a,b,face,dust,shade in [(L,F,'#cc9f6c','#f0cd96','#91623e'),
                                    (F,R,'#ac704b','#d8a76e','#693f2e')]:
            def pos(u,v):
                p=_at(a,b,u)
                return p[0],p[1]+v*h
            self.poly(2,[pos(0,0),pos(1,0),pos(1,1),pos(0,1)],face)
            # Small stipples and vertical dry-brush striations, not stratigraphy.
            for i in range(26):
                u=(i+.2)/26
                dw=rnd.uniform(.004,.038)
                t=_mix(face,dust if i%3 else shade,rnd.uniform(.04,.16))
                self.poly(2,[pos(u,.02),pos(min(1,u+dw),.02),pos(min(1,u+dw*.75),.38),
                             pos(min(1,u+dw),.97),pos(u,.95),pos(u+.003,.56)],t)
            for _ in range(round(math.dist(a,b)*h/61)):
                u=rnd.uniform(.016,.983);v=rnd.uniform(.043,.966)
                c=_mix(face,dust if rnd.random()<.53 else shade,rnd.uniform(.38,.93))
                p=pos(u,v)
                if rnd.random()<.38:
                    self.line(2,[p,_step(p,rnd.uniform(.3,2.6),rnd.uniform(-.8,1.6))],c,rnd.uniform(.36,1.1))
                else:self.dot(2,p,rnd.uniform(.26,.99),c)
            # Fine roots at the cut face, tapering before the lower edge.
            for u in (.09,.23,.41,.52,.68,.88):
                width=1.08 if u in (.23,.68)else .83
                amp=rnd.uniform(.012,.026)
                scale=rnd.uniform(.56,.9)
                phase=rnd.uniform(0,math.tau)
                main=[pos(u+amp*math.sin(i*.46+phase)*min(1,i/4),.01+scale*i/22)for i in range(23)]
                self.line(2,main,_mix(shade,face,.34),width+.61)
                self.line(2,main[:-1],_mix(dust,PAPER,.61),width)
                for i in (3,5,9,13,17):
                    d=(-1 if i in (3,9,17)else 1)*rnd.uniform(.027,.073)
                    end=pos(u+d,(i+rnd.uniform(4,8))*scale/24)
                    middle=_step(_at(main[i],end,.44),rnd.uniform(-5.,5.),rnd.uniform(-2.,3.))
                    strand=_curve(main[i],middle,end,6)
                    self.line(2,strand,_mix(dust,PAPER,.64),.65)
                    tip=_step(strand[3],d*41,h*.061)
                    self.line(2,[strand[3],tip],_mix(dust,PAPER,.7),.43)
            self.line(2,[pos(0,0),pos(0,1),pos(1,1),pos(1,0)],outline,1.23)
            self.line(2,[pos(0,.98),pos(1,.98)],_mix(dust,face,.3),.64)
        self.poly(2,top,'#deb986',outline,1.1)
        for _ in range(152):
            u=rnd.uniform(.032,.968);v=rnd.uniform(.034,.965)
            p=_surface(z,u,v);c=rnd.choice(('#c29860','#b28a56','#f1d5a3','#f1d5a3','#936e44'))
            if rnd.random()>.56:
                self.ellipse(2,p,rnd.uniform(.75,2.4),rnd.uniform(.32,1.14),c,6,rnd.uniform(-.45,.45))
            else:
                self.line(2,[p,_step(p,rnd.uniform(1.1,4.35),rnd.uniform(-1,1.56))],c,rnd.uniform(.5,1.1))
        # Slightly ragged cut across the upper surface.
        for a,b in ((L,F),(F,R)):
            self.line(2,[_step(_at(a,b,i/70),0,rnd.uniform(.4,2.25))for i in range(71)],'#92653d',1.46)
            self.line(2,[_step(a,0,-1.15),_step(b,0,-1.15)],'#f1d29d',.91)

    def envelope(self):
        B,R,F,L=_corners(self.surf);b,r,f,l=_corners(self.surf-self.head)
        # Registration marks show the correspondence between the separated planes.
        lower=_corners(self.bed)
        for a,q in zip((L,F,R),(lower[3],_at(lower[0],lower[1],81/238),lower[1])):
            self.dash(3,_step(a,0,4),_step(q,0,-4),'#92a39a',.91,8.,.45)
        self.poly(3,[B,R,F,L],'#deebe5','#628d83',1.)
        for p,q,topa,topb,c in [(L,F,l,f,'#d5e9e9'),(F,R,f,r,'#b6d7df')]:
            self.poly(3,[p,q,topb,topa],c)
            divisions=int(abs(p[0]-q[0])//7.)
            for i in range(1,divisions):
                u=i/divisions
                self.line(3,[_at(p,q,u),_at(topa,topb,u)],'#e8f3f1' if p==L else '#d6ebec',.79)
            self.line(3,[p,q],BLUE,1.05)
        for a,q in [(l,b),(b,r),(L,l),(R,r),(B,b),(F,f)]:
            self.dash(3,a,q,'#5485a0',1.06,6.8)
        for i in range(1,10):
            for j in range(1,7):
                self.dot(3,_surface(self.surf,i/10,j/7),.88,'#9db9ac')
        # Dashed upper edges denote a capacity limit, with no waterline.
        for a,q in [(l,f),(f,r)]:
            self.dash(5,a,q,PAPER,3.25,8.,.58)
            self.dash(5,a,q,BLUE,1.42,8.,.58)
        for pt in (l,f,r):self.dot(5,pt,1.82,BLUE)

    def blade(self,start,pivot,end,width,shade,lit=None):
        # Split the ribbon along its midrib to catch light on one side.
        center=_curve(start,pivot,end,7)
        p=[];q=[]
        for i,a in enumerate(center):
            b=center[max(0,i-1)];c=center[min(7,i+1)]
            d=max(.00001,math.dist(b,c))
            m=width*math.sin(math.pi*i/7)**.86*(1.-.38*i/7)/d
            dx=(c[1]-b[1])*m;dy=(b[0]-c[0])*m
            p.append(_step(a,dx,dy));q.append(_step(a,-dx,-dy))
        self.poly(4,p+q[-2:0:-1],shade)
        if lit:self.poly(4,center+p[-2:0:-1],lit)

    def seed(self,start,end,c):
        rnd=self.r
        b=_step(_at(start,end,.5),rnd.uniform(-7.,7.),-3.)
        stem=_curve(start,b,end,9)
        self.line(4,stem,'#6f753d',.83)
        for i in range(9):
            f=.7+i*.031
            a=_at(_at(start,b,f),_at(b,end,f),f)
            s=1 if i%2 else -1
            tip=_step(a,s*rnd.uniform(2.,4.8)*(1-i/13),-rnd.uniform(3.,6.9))
            self.line(4,[a,tip],c,.82)
            self.ellipse(4,tip,.99,2.05,c,7,-1.2*s)

    def tuft(self,p,h,tone,with_seed=False):
        rnd=self.r
        families=[('#335d44','#578458','#85ac60','#b7c87a'),
                  ('#164f44','#397967','#619779','#90b982'),
                  ('#456936','#739044','#a2b74d','#cfcd7b')]
        palette=families[tone]
        if with_seed:
            for sign in [-1,0,1]:
                end=_step(p,h*(sign*.21+rnd.uniform(-.10,.09)),-h*rnd.uniform(1.13,1.39))
                self.seed(p,end,rnd.choice(('#ab603a','#bd8b43','#96603c')))
        for i in range(24):
            d=rnd.uniform(-1,1)
            dx=d*h*.58
            ht=h*rnd.uniform(.48,1.01)
            a=_step(p,d*h*.09,rnd.uniform(-1.2,1.))
            reach=_step(a,dx,-ht*(1.-.78*abs(d)))
            pivot=_step(a,dx*rnd.uniform(.12,.4),-ht*(1.03-.18*abs(d)))
            k=(0 if i<6 else rnd.choice((0,1,1,2)))
            self.blade(a,pivot,reach,rnd.uniform(.023,.047)*h,palette[k],palette[k+1]if i%3 else None)

    def bloom(self,p,r,color):
        n=7
        for i in range(n):
            a=i*math.tau/n
            self.ellipse(4,_step(p,r*.56*math.cos(a),r*.45*math.sin(a)),
                         .47*r,.39*r,color,6,.55*math.sin(a))
        self.dot(4,p,r*.39,'#c66b30')
        self.dot(4,_step(p,-.35,-.52),r*.20,'#ffda6b')

    def herb(self,p,h,flowers):
        rnd=self.r
        for j in range(4):
            dx=rnd.uniform(-.14,.14)+(j-1.5)*.19
            end=_step(p,dx*h,-rnd.uniform(.61,1.01)*h)
            b=_step(_at(p,end,.42),rnd.uniform(-6.,6.),0)
            self.line(4,_curve(p,b,end,8),'#335b43',1.12)
            for i in range(5):
                f=.14+.15*i
                base=_at(_at(p,b,f),_at(b,end,f),f)
                sign=-1 if (i+j)%2 else 1
                mid=_step(base,rnd.uniform(.065,.17)*h*sign,-h*.15)
                tip=_step(base,rnd.uniform(.18,.35)*h*sign,-h*rnd.uniform(.07,.24))
                fill,lit=rnd.choice((('#245c4c','#598761'),('#4f865d','#91b484'),
                                     ('#395c3c','#679355'),('#417662','#6e9b7a')))
                self.blade(base,mid,tip,.075*h,fill,lit)
            if flowers:
                self.bloom(end,rnd.uniform(3.3,5.75),'#fff9d8'if flowers==1 else '#eaa05c')

    def planting(self):
        # Botanical illustration only. Do not infer species or surveyed locations.
        self.r=random.Random(1473)
        clusters=[(.13,.14,74,0,1),(.32,.17,90,1,1),(.58,.12,68,0,0),
                  (.81,.17,59,1,0),(.91,.10,34,0,0),(.12,.49,68,1,1),
                  (.34,.45,62,3,1),(.58,.46,59,2,0),(.73,.29,50,3,2),
                  (.9,.42,49,0,1),(.11,.81,43,2,0),(.28,.78,61,0,0),
                  (.51,.74,45,1,0),(.71,.78,41,3,1),(.88,.77,39,1,0),
                  (.36,.92,28,2,0),(.48,.28,58,3,1),(.83,.67,34,0,0)]
        ordered=sorted((_surface(self.surf,u,v),h,tone,feature)for u,v,h,tone,feature in clusters)
        ordered.sort(key=lambda a:a[0][1])
        for p,h,_,_ in ordered:
            for i,fill in enumerate(('#c5d9cd','#a0bc9f','#729e7f')):
                self.ellipse(4,p,h*(.30-.065*i),h*(.083-.014*i),fill,13,.87)
        for p,h,tone,v in ordered:
            if tone==3:self.herb(p,h,v)
            else:self.tuft(p,h,tone,v)
        # A few prominent inflorescences, the uppermost carrying the first leader.
        for a,b in [((318,166),(330,77)),((307,165),(313,84)),((329,175),(345,98))]:
            self.seed(a,b,'#a76a3e')

    def leaders(self):
        cond_y=max(458.,self.bed+75+self.thick+17)
        for start,bend,end,color in [
            ((330,76),(376,39),(445,39),GREEN),
            ((258,self.bed+50),(372,275),(445,275),RUST),
            ((324,self.bed+111+self.thick*.69),(405,cond_y),(445,cond_y),RUST)]:
            self.line(5,[start,bend,end],PAPER,3)
            self.line(5,[start,bend,end],color,1.02)
            self.dot(5,start,3.,PAPER,color,1.08);self.dot(5,start,1.18,color)
        for y1,y2,c in [(self.surf+75-self.head,self.surf+75,BLUE),
                        (self.bed+75,self.bed+75+self.thick,RUST)]:
            self.line(5,[(437,y1),(437,y2)],c,1.28)
            for y in (y1,y2):
                self.line(5,[(420,y),(445,y)],c,.88)
                self.line(5,[(433.6,y+3.4),(440.4,y-3.4)],c,1.44)
        # Keep a continuous text gutter for an editable bilingual plate.
        def value(y,s,c):self.words((462,y),s,s,25.5,c,True)
        def key(y,zh,en):self.words((462,y),zh,en,16.25,INK,True)
        key(45,'植被体积占比','Vegetation fraction')
        value(80,_num((1-self.free)*100)+'%',GREEN)
        self.words((462,103),'按表层蓄水体积计','Of surface storage volume',13.6,DIM)
        key(156,'表层蓄水高度上限','Surface storage limit')
        value(191,_num(self.depth)+' mm',BLUE)
        self.words((462,215),'可用体积占比','Free volume fraction',13.6,DIM)
        free=_num(self.free*100)+'%'
        self.words((670,215),free,free,14,BLUE,True,'end')
        key(281,'土壤孔隙率','Soil porosity')
        value(316,_num(self.pore*100)+'%',RUST)
        key(365,'土层厚度','Soil depth')
        value(400,_num(self.soil)+' mm',RUST)
        key(cond_y+6,'饱和导水率','Saturated conductivity')
        value(cond_y+41,_num(self.cond)+' mm/h',RUST)
        self.line(5,[(21,539),(671,539)],'#c5d1c8',.95)
        self.dash(5,(22,555),(50,555),BLUE,1.45,7.1)
        self.words((61,560),'蓝色虚线表示表层蓄水上限。图中未绘实际水位，垂向高度仅作示意。',
                   'Blue dashes mark storage capacity. No water level is shown. Vertical scale is schematic.',
                   13.35,DIM)

def draw(sheet,x,y,width,height,doc,en=False):
    """Draw a 690 × 568 diagram from five parameters or the full selected case."""
    if 'height_mm' not in doc and 'info' in doc:
        case=doc['all_runs'][doc['selected']]
        doc=dict(doc['info'],height_mm=case['height_mm'],soil_mm=case['soil_mm'])
    z=_Sketch(sheet,x,y,width,height,doc,en)
    sheet.r(x,y,width,height,PAPER,g=1)
    z.ground()
    z.envelope()
    z.planting()
    z.leaders()
