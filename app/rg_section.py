"""A procedural rain garden section for Flowline A3 boards. No raster or font dependencies.

The water surface is a pictogram. Use the annotated SWMM dimensions, not distances
scaled from the diagram. All labels remain ordinary horizontal Sheet text objects.
"""
from __future__ import annotations

from math import cos,pi,sin,hypot,isfinite
from random import Random

INK='#193e3b'
FADE='#526f68'
SEA='#166a73'
POOL='#247f87'
RUST='#98532e'
GROUND='#654c39'
MOSS='#466954'
IVORY='#fffdf4'
DASH='#638e8a'
TINT='#c7d5c6'
XMAX=890
YMAX=455


def _mm(v,allow_zero=False):
    if isinstance(v,bool):
        return None
    try:
        v=float(v)
    except (TypeError,ValueError,OverflowError):
        return None
    if not isfinite(v) or v<0 or (not v and not allow_zero):
        return None
    return v if v else 0.


def _label(v):
    if v==0:
        return '0'
    value=format(v,',.4f').rstrip('0').rstrip('.')
    return value if 0.0001<=v and len(value)<=9 else format(v,'.4g')


def _quadratic(a,b,c,n=9):
    return [tuple((1-t)**2*x+2*t*(1-t)*y+t*t*z for x,y,z in zip(a,b,c))
            for t in (j/n for j in range(n+1))]


def _smooth(t):
    t=max(0.,min(t,1.))
    return t*t*(3.-2.*t)


def _between(a,b,t):
    def rgb(s):
        return tuple(int(s[j:j+2],16)for j in (1,3,5))
    return '#'+''.join(f'{round(x+(y-x)*t):02x}' for x,y in zip(rgb(a),rgb(b)))


class _Art:
    def __init__(self,p,x,y,w,h):
        self.p=p
        self.s=min(w/XMAX,h/YMAX)
        self.x=x+(w-XMAX*self.s)/2
        self.y=y+(h-YMAX*self.s)/2
        self.r=Random(514510)
        self.count=0
        self.labels=[]

    def pt(self,x,y):
        return self.x+x*self.s,self.y+y*self.s

    def line(self,points,color,weight=.8,g=6):
        self.p.line([self.pt(*v)for v in points],color,weight*self.s,g=g)
        self.count+=1

    def poly(self,points,color,g=3,stroke=None,weight=.6):
        self.p.poly([self.pt(*v)for v in points],color,stroke,weight*self.s,g=g)
        self.count+=1

    def dot(self,x,y,r,c,g=5):
        self.p.circle(*self.pt(x,y),r*self.s,c,g=g)
        self.count+=1

    def text(self,x,y,s,size=17,color=INK,bold=False,anchor='start'):
        self.p.text(*self.pt(x,y),s,size*self.s,color,bold,anchor,g=7)
        self.labels.append(s)

    def dashed(self,x1,x2,y,color,width=.95,dash=7,gap=4):
        while x1<x2-.01:
            self.line([(x1,y),(min(x2,x1+dash),y)],color,width)
            x1+=dash+gap

    def arrow(self,path,col=SEA,weight=2.2,size=8,halo=False):
        x,y=path[-1]
        dx,dy=x-path[-2][0],y-path[-2][1]
        norm=hypot(dx,dy)
        if norm==0:return
        dx,dy=dx*size/norm,dy*size/norm
        tip=[(x-dx+dy*.58,y-dy-dx*.58),(x,y),(x-dx-dy*.58,y-dy+dx*.58)]
        if halo:
            self.line(path,IVORY,weight+2.5)
            self.line(tip,IVORY,weight+2.5)
        self.line(path,col,weight)
        self.line(tip,col,weight)

    def blob(self,x,y,w,h,color,group=5,angle=0.,rough=.14,n=13):
        v=[]
        for j in range(n):
            a=2*pi*j/n
            f=self.r.uniform(1.-rough,1.+rough)
            xx,yy=w*cos(a)*f,h*sin(a)*f
            v.append((x+xx*cos(angle)-yy*sin(angle),y+xx*sin(angle)+yy*cos(angle)))
        self.poly(v,color,group)

    def twig(self,a,b,c,base,tip,col,g=5):
        path=_quadratic(a,b,c)
        pos,neg=[],[]
        for j,(x,y)in enumerate(path):
            u,v=path[max(0,j-1)]
            m,n=path[min(len(path)-1,j+1)]
            dx,dy=m-u,n-v
            radius=.5*(base+(tip-base)*j/(len(path)-1))/max(.01,hypot(dx,dy))
            pos.append((x+dy*radius,y-dx*radius))
            neg.append((x-dy*radius,y+dx*radius))
        self.poly(pos+neg[::-1],col,g)


def _tree(d,x,ground):
    """Deciduous canopy with a visible scaffold, separate light and shadow masses."""
    rng=d.r
    R=rng.uniform
    pick=rng.choice
    crowns=[(-35,-71,24,20),(-49,-88,21,20),(-29,-102,31,25),
            (-4,-108,33,31),(20,-104,27,23),(43,-86,21,23),
            (37,-70,23,18),(10,-78,33,30),(-2,-61,25,16)]
    shade=['#456b56','#4e7052','#5e805c','#638158']
    middle=['#78935c','#89a369','#9baa63','#789864','#7b9965']
    light=['#afb969','#bcc376','#c9c974','#d7d689','#b2bf80']
    for xx,yy,rx,ry in crowns:
        d.blob(x+xx,ground+yy,rx,ry,pick(shade),rough=.15,n=21)
    for xx,yy,rx,ry in crowns:
        for j in range(8):
            a=R(0,2*pi)
            s=R(.3,.88)
            u=x+xx+rx*s*cos(a)
            v=ground+yy+ry*s*sin(a)
            d.blob(u,v,R(6,13),R(6,11),pick(middle if j>2 else shade),n=10)
    # Roots and a forked trunk.
    for sign in (-1,1):
        d.twig((x,ground-5),(x+5*sign,ground+7),(x+sign*29,ground+11),6,.4,'#684f39',5)
        d.twig((x,ground-3),(x+6*sign,ground+4),(x+sign*14,ground+24),4,.6,'#916949',5)
    bark='#584c35'
    d.twig((x,ground+2),(x+5,ground-40),(x-7,ground-89),10,2,bark)
    d.twig((x-1,ground-2),(x+3,ground-40),(x-4,ground-72),2.8,.7,'#ad8555')
    for dest,side,fork in [(-44,-24,-41),(43,25,-31),(-26,-11,-63),(21,9,-58)]:
        a=(x+(0 if fork>-35 else -1),ground+fork)
        b=(x+side,ground+fork-15)
        c=(x+dest,ground+fork-41)
        d.twig(a,b,c,4,.7,bark)
        mid=_quadratic(a,b,c,2)[1]
        d.twig(mid,(mid[0]+side*.28,mid[1]-12),(mid[0]+side*.25,mid[1]-26),2.1,.5,bark)
        d.twig(mid,(mid[0]+side*.4,mid[1]-3),(mid[0]+side,mid[1]-9),1.9,.5,bark)
    # Small windward leaf groups. The scattered highlights leave the main stems visible.
    for xx,yy,rx,ry in crowns:
        for j in range(7):
            a=R(0,2*pi)
            u=x+xx-4+rx*R(.1,.86)*cos(a)
            v=ground+yy-4+ry*R(.15,.88)*sin(a)
            if v>ground-68 and abs(u-x)<19:continue
            d.blob(u,v,R(5,11),R(4,9),pick(middle if j%3 else light),n=11)
            for k in range(3):
                d.blob(u+R(-7,6),v+R(-6,4),R(1.6,3.5),R(.9,2.1),
                       pick(light if k else shade),angle=R(-.85,.85),n=7)
    for j in range(24):
        a=R(0,2*pi)
        d.dot(x-4+61*cos(a),ground-91+39*sin(a),R(.6,1.25),pick(light+middle))


def _tuft(d,x,y,height,width,kind=0):
    rng=d.r
    R=rng.uniform
    pick=rng.choice
    colors=(['#416e60','#37675b','#709170','#7e9767','#a0af6e'],
            ['#687f4c','#8c9a48','#a8b356','#677946','#b6b962'],
            ['#3c644b','#365f49','#57815c','#699568','#557c49'])[kind]
    for j in range(11):
        a=(j-5)/5
        u=x+a*width*R(.75,1.08)
        v=y-height*R(.73,1.08)*(1-.51*abs(a))
        b=(x+(u-x)*R(.12,.45),v-height*R(.05,.25))
        d.twig((x+R(-3,3),y+1),b,(u,v),R(1.4,3.),.11,pick(colors))
    if kind!=2:
        for j in range(3):
            u=x+R(-width*.47,width*.63)
            v=y-height*R(1.01,1.26)
            d.line(_quadratic((x+R(-2,2),y),(x,v+6),(u,v)),pick(colors),.72,5)
            d.blob(u,v,R(.9,1.5),R(2,4),pick(['#b76a36','#ce8a3d','#c5a04c']),angle=R(-.45,.45),n=7)


def _root(d,x,y,h,w):
    r=d.r
    for i in range(7):
        dx=r.uniform(-w,w)
        dy=h*r.uniform(.28,.94)
        a=x+r.uniform(-2,2),y
        b=x+dx*.7+r.uniform(-4,4),y+dy*.4
        c=x+dx,y+dy
        d.twig(a,b,c,1.32,.32,'#8b6440',4)
        m=_quadratic(a,b,c,2)[1]
        d.line([m,(m[0]+r.uniform(-5,5),m[1]+r.uniform(5,13))],'#a4774b',.55,4)


def _earth(d,ground,datum,floor,lower,wet):
    """Grain and root texture fade into unassigned ground rather than a fixed pipe section."""
    rng=d.r
    R=rng.uniform
    pick=rng.choice
    xs=list(range(18,619,3))
    top=[(x,ground(x))for x in xs]
    # Quiet substratum with a soft, open lower edge.
    for j in range(9):
        y=lower-2+j*4
        c=_between('#ded6bc','#f5f3e7',j/9)
        d.poly([(18,y),(618,y),(618,y+4.4),(18,y+4.4)],c,2)
    for _ in range(240):
        x=R(22,613)
        y=lower+R(1,38)
        d.blob(x,y,R(.6,2.4),R(.4,1.3),pick(['#c5b99b','#cfbf9c','#d4c6ac']),2,R(-.2,.2),n=6)
    for j in range(12):
        x=R(27,586)
        y=lower+R(4,24)
        d.line([(x,y),(x+R(6,21),y)],'#c4b898',.6,2)
    # The field around the root zone is intentionally left without an invented structural buildup.
    for j in range(10):
        t=j/10
        nxt=(j+1)/10
        a=[(x,y+(lower-y)*t) for x,y in top]
        b=[(x,y+(lower-y)*nxt+.35) for x,y in top[::-1]]
        d.poly(a+b,_between('#c29869','#e1c6a0',t),3)
    # Horizontal fragments and stratified grain give the cut face depth.
    for j in range(16):
        y=floor+6+(lower-floor-10)*j/16
        pts=[]
        x=R(23,44)
        while x<608:
            z=y+sin(x/37+j*.47)*2+sin(x/18-j)*.9
            pts.append((x,z))
            x+=R(8,30)
        d.line(pts,pick(['#b9946f','#c49d78','#e3c6a0','#ecd3af']),R(.32,.7),3)
    light=['#f2d6a1','#efd4ae','#deb782','#e5c69f','#efddbb']
    dark=['#9e6f43','#b48554','#b38455','#c59c70','#ac805c']
    for j in range(760):
        x=R(21,614)
        y=R(ground(x)+6,lower-4)
        u=R(.45,2.6)
        if j%3:
            d.dot(x,y,u*.51,pick(light if j%2 else dark),3)
        else:
            d.blob(x,y,u*1.28,u*.7,pick(light if j%2 else dark),3,R(-.48,.48),rough=.3,n=7)
    for j in range(34):
        x=R(24,610)
        y=R(ground(x)+10,lower-8)
        a=R(2.5,6.1)
        d.blob(x,y,a,a*.47,pick(['#aa845d','#b09172','#a37d57']),3,R(-.3,.3),n=8)
        d.line([(x-a*.48,y-a*.15),(x+a*.29,y-a*.24)],'#e5c09a',.57,3)
    # A single band of irregular surface grain.
    band=[(x,y+R(5,10))for x,y in top[::-1]]
    d.poly(top+band,'#865d3e',3)
    for j in range(135):
        x=R(21,613)
        y=ground(x)+R(2,7)
        d.blob(x,y,R(1.55,4.4),R(.55,1.45),pick(['#b98e5e','#a17649','#d2af75','#634832']),3,R(-.4,.4),n=6)
    d.line(top,GROUND,1.65,3)
    # Soil reference at the actual bottom of the labelled band.
    d.line([(151,lower),(619,lower)],'#927652',1.15,4)
    if wet:
        # All horizontal bands follow the same concave grade. No indicated simulation level.
        waterline=datum+(floor-datum)*.27
        def edges(y):
            left,right=139.,275.
            for _ in range(22):
                x=(left+right)/2
                if ground(x)<y:left=x
                else:right=x
            a=left
            left,right=382.,518.
            for _ in range(22):
                x=(left+right)/2
                if ground(x)>y:left=x
                else:right=x
            return a,right
        for i in range(11):
            y=waterline+(floor-waterline)*i/11
            z=waterline+(floor-waterline)*(i+1)/11
            a,b=edges(y)
            c,e=edges(z)
            d.poly([(a,y),(b,y),(e,z+.33),(c,z+.33)],_between('#b9e5df','#62b8b1',i/10),4)
        left,right=edges(waterline)
        d.line([(left,waterline),(right,waterline)],POOL,1.8,4)
        for i in range(16):
            y=R(waterline+3,floor-4)
            a,b=edges(y)
            x=R(a+4,b-37)
            d.line([(x,y),(x+R(5,33),y)],pick(['#e6f8ee','#389793','#d9f3e6']),R(.55,1.08),4)
        for i in (0,1):
            x=343
            y=waterline+4+i*3.5
            d.line(_quadratic((x-11-i*7,y),(x,y+2.6),(x+11+i*7,y)),IVORY,1.,4)
    # Stone apron where runoff enters the swale.
    points=[(x,ground(x))for x in range(18,109,3)]
    d.poly(points+[(x,y+11)for x,y in points[::-1]],'#a6a89c',4)
    d.line(points,'#676f64',1.25,4)
    for x in [43,72,99]:
        y=ground(x)
        d.line([(x,y),(x+1,y+10)],'#f0f1e7',1,4)
    for x in (112,121,133,141,148,157,167):
        y=ground(x)
        d.blob(x,y-1,R(4.5,8),R(2.8,5.3),pick(['#878977','#a8a58f','#7e8178']),4,n=9)
        d.line([(x-3,y-3),(x+2,y-4)],'#d0cbb7',.95,4)

def _planting(d,ground,floor,lower):
    _tree(d,542,ground(542))
    for x,h,w,kind in [(193,39,19,2),(211,56,21,1),(223,37,22,0),
                      (245,52,19,0),(263,31,17,1),(414,46,22,1),
                      (441,70,24,0),(458,42,21,2),(476,52,22,1),
                      (496,34,17,0),(520,22,16,2),(562,26,17,1),
                      (582,37,17,2),(600,21,15,1)]:
        y=ground(x)
        _root(d,x,y,min((lower-y)*.57,h*1.34),w*1.28)
        _tuft(d,x,y,h,w,kind)
    # Low grasses at the rim, deliberately leaving a clear inflow path and open water.
    for a,b in ((174,227),(482,615)):
        for i in range(36):
            x=d.r.uniform(a,b)
            y=ground(x)
            d.line([(x,y),(x+d.r.uniform(-4,4),y-d.r.uniform(3,10))],
                   d.r.choice(['#679072','#8f9a53','#637346']),.85,5)


def _hydrology(d,zh,ground,datum,floor,lower,wet):
    t=lambda a,b:a if zh else b
    # Fine arrows have a small light edge so they can pass over soil grain.
    d.text(21,98,t('地表入流','Surface inflow'),18,SEA,True)
    d.arrow(_quadratic((22,115),(86,117),(159,148)),SEA,2.3,9)
    d.line(_quadratic((20,122),(62,123),(99,135)), '#749d97',1.1)
    d.text(226,34,t('蒸散','Evapotranspiration'),17,MOSS,True,'middle')
    for j in (-1,0,1):
        x=218+j*17
        y0=(103 if wet else 86)+abs(j)*5
        y1=50+abs(j)*9
        wave=[(x+sin(t*pi*1.8)*3,y0+(y1-y0)*t) for t in (k/14 for k in range(15))]
        d.arrow(wave,MOSS,1.55,5.4)
    if wet:
        d.text(346,107,t('暂蓄','Storage'),18,SEA,True,'middle')
        line_y=datum+(floor-datum)*.27
        d.line([(345,118),(345,line_y-6)],POOL,1.25)
        d.dot(345,line_y-4,2.5,POOL,6)
    else:
        d.text(346,107,t('下凹绿地','Basin'),17,MOSS,True,'middle')
        d.line([(345,118),(345,floor-7)],MOSS,1.1)
        d.dot(345,floor-5,2.35,MOSS,6)
    available=lower-floor
    for i in (-1,0,1):
        x=338+i*33
        end=floor+available*(.51 if i else .62)
        d.arrow([(x,floor-7),(x,end)],SEA,2.05,7.1,True)
    cy=lower-available*.185
    width=79 if zh else 111
    d.poly([(338-width/2,cy-13),(338+width/2,cy-13),(338+width/2,cy+12),(338-width/2,cy+12)],'#f2e1c3',6)
    d.text(338,cy+5.8,t('下渗','Infiltration'),17,INK,True,'middle')


def _rulers(d,zh,datum,floor,lower,surface,soil):
    t=lambda a,b:a if zh else b
    x=649
    if surface is not None and surface>0:
        # The dashed line marks the upper design limit, not the pictured shallow waterline.
        d.dashed(253,415,datum,DASH,1.05,6,5)
        d.dashed(497,618,datum,'#f9efd1',1.1,6,5)
    if soil is not None or (surface is not None and surface>0):
        d.dashed(388,618,floor,'#fbefd8',1.25,6,5)
    ticks=set()
    def arrowheads(a,b,c):
        d.line([(x,a),(x,b)],c,1.4)
        for y,sign in ((a,1),(b,-1)):
            d.poly([(x,y),(x-3.35,y+sign*8.1),(x+3.35,y+sign*8.1)],c,6)
        ticks.update((a,b))
    def note(label,value,anchor,col):
        d.text(704,anchor-10,label,16 if len(label)>17 else 17,INK,True)
        if value is not None:
            num=_label(value)
            size=31 if len(num)<=5 else (27 if len(num)<=6 else (22 if len(num)<=9 else 18))
            d.text(704,anchor+26,num+' mm',size,col,True)
    if surface is not None and surface>0:
        arrowheads(datum,floor,SEA)
        mid=(datum+floor)/2
        d.line([(x+5,mid),(665,mid),(684,139),(694,139)],SEA,1.3)
        note(t('设计拦蓄深度','Design storage depth'),surface,139,SEA)
    elif surface==0:
        note(t('设计拦蓄深度','Design storage depth'),surface,139,SEA)
    if soil is not None:
        arrowheads(floor,lower,RUST)
        mid=(floor+lower)/2
        d.line([(x+5,mid),(672,mid),(684,289),(694,289)],RUST,1.3)
        note(t('种植土厚度','Soil thickness'),soil,289,RUST)
    for y in sorted(ticks):
        d.line([(620,y),(658,y)],'#57716a',1.12)
    # A drawing note belongs to this detail when pasted onto a board or into a report.
    d.line([(18,411),(871,411)],TINT,1.)
    d.text(19,438,t('示意剖面','SCHEMATIC'),16,INK,True)
    if zh:
        caption='图示不按比例绘制。水面仅示意暂蓄过程。' if surface and surface>0 else '图示不按比例绘制。箭头表示水文过程方向。'
    else:
        caption='Not to scale. Water level is illustrative.' if surface and surface>0 else 'Not to scale. Arrows indicate water movement.'
    d.text(152,438,caption,16,FADE)


def draw(p,x,y,w,h,zh:bool,surface_mm,soil_mm):
    """Draw inside (x,y,w,h). Inputs are SWMM garden surface and soil depths in mm.

    Fixed visual scale envelopes preserve legibility at extreme depth ratios. A zero
    design storage is shown dry. Absent or invalid inputs have no dimension callout.
    Returns diagnostics only. Names are strings in the selected language.
    """
    if not all(isfinite(v) for v in (x,y,w,h)) or min(w,h)<=0:
        raise ValueError('剖面绘图范围无效 / Invalid section bounds')
    d=_Art(p,x,y,w,h)
    datum=163.
    lower=352.
    surface=_mm(surface_mm,True)
    soil=_mm(soil_mm)
    wet=surface is not None and surface>0
    if wet and soil is not None:
        depth=(lower-datum)/(1.+soil/surface)
        depth=min(83.,max(37.,depth))
    else:
        depth=48. if wet else 12.
    floor=datum+depth
    def ground(u):
        if u<139:
            return 148+9*(u-18)/121
        if u<=274:
            return 157+(floor-157)*_smooth((u-139)/135)
        if u<=387:
            return floor
        if u<=518:
            return floor+(156-floor)*_smooth((u-387)/131)
        return 156+1.9*sin((u-518)*.052)-.012*(u-518)
    _earth(d,ground,datum,floor,lower,wet)
    _planting(d,ground,floor,lower)
    _hydrology(d,zh,ground,datum,floor,lower,wet)
    _rulers(d,zh,datum,floor,lower,surface,soil)
    return dict(labels=d.labels,primitives=d.count,surface_mm=surface,soil_mm=soil,
                water_illustrated=wet,illustration_scale=d.s)



