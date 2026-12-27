"""Native GDI vector clipboard/export for the application's own SVG drawings.

No browser, image decoder, font files, URL handlers, clipboard or file I/O.
Reject raster content, unsupported elements and external references explicitly.
The caller can offer a bitmap alternative when conversion raises ValueError.
"""
from __future__ import annotations
import ctypes as ct
from ctypes import wintypes as wt
import math
import os
import re
import xml.etree.ElementTree as ET
from PIL import ImageColor

BAD='图形超出可用的 EMF 矢量格式，请使用 PNG / Unsupported vector content. Use PNG.'
IDENTITY=(1.,0.,0.,1.,0.,0.)
NUMBER=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
POINT=re.compile(NUMBER)
PATH=re.compile(NUMBER+r'|[AaCcHhLlMmQqSsTtVvZz]')
NS='{http://www.w3.org/2000/svg}'
GDI_SIZE=20000
LAYER={'fill','stroke','stroke-width','stroke-dasharray','color','stroke-opacity','fill-opacity',
       'text-anchor','font-family','font-weight','font-size','font-style','visibility','fill-rule',
       'dominant-baseline','paint-order','stroke-linecap','stroke-linejoin'}

def require(v,msg=BAD):
    if not v:raise ValueError(msg)

def number(v):
    if isinstance(v,str):
        v=v.strip().removesuffix('px')
        require(len(v)<=64 and re.fullmatch(NUMBER,v))
    n=float(v)
    require(math.isfinite(n) and abs(n)<=1e12)
    return n

def size(v,scale):
    if isinstance(v,str) and v.endswith('%'):return number(v[:-1])*scale/100
    return number(v)

def tokens(data,pattern=POINT):
    index=0
    for m in pattern.finditer(data):
        require(not data[index:m.start()].strip(' \n\r\t,'))
        s=m[0];index=m.end()
        yield s if s[0].isalpha() else number(s)
    require(not data[index:].strip(' \n\r\t,'))

def seq(data,max_n=500000):
    result=[]
    for n in tokens(data):
        require(len(result)<max_n);result.append(n)
    return result

def mul(m,n):
    a,b,c,d,e,f=m;u,v,w,x,y,z=n
    return (a*u+c*v,b*u+d*v,a*w+c*x,b*w+d*x,a*y+c*z+e,b*y+d*z+f)

def translation(x,y):return (1,0,0,1,x,y)

def transform(m,s):
    if not s:return m
    require(len(s)<2048)
    i=0
    for match in re.finditer(r'([a-zA-Z]+)\s*\(([^()]*)\)',s):
        require(not s[i:match.start()].strip(' ,\t\r\n'));i=match.end()
        k=match[1];v=seq(match[2],6)
        if k=='matrix' and len(v)==6:n=v
        elif k=='translate' and len(v) in (1,2):n=translation(v[0],v[1] if len(v)>1 else 0)
        elif k=='scale' and len(v) in (1,2):n=(v[0],0,0,v[-1],0,0)
        elif k=='rotate' and len(v) in (1,3):
            angle=math.radians(v[0]);a,b=math.cos(angle),math.sin(angle)
            n=a,b,-b,a,0,0
            if len(v)==3:n=mul(translation(v[1],v[2]),mul(n,translation(-v[1],-v[2])))
        else:raise ValueError(BAD)
        m=mul(m,n)
    require(not s[i:].strip(' ,\n\r\t') and all(abs(x)<1e12 for x in m))
    return m

def tag(el):
    return el.tag.removeprefix(NS)

def reference(value,defs):
    match=re.fullmatch(r'url\(\s*([\'"]?)#([\w\-.:]+)\1\s*\)',value)
    require(match and match[2] in defs)
    return defs[match[2]]

def style(el,parent):
    props=dict(el.attrib);attrs=parent.copy()
    raw=props.get('style','')
    require(len(raw)<=4096)
    for pair in raw.split(';'):
        k,sep,v=pair.partition(':')
        if sep:props[k.strip()]=v.strip()
    for k,v in props.items():
        if k in LAYER and v!='inherit':attrs[k]=v
    attrs['opacity']=parent.get('opacity',1)*size(props.get('opacity',1),1)
    require(0<=attrs['opacity']<=1)
    for k in ('mask','filter','marker-start','marker-end','marker-mid'):
        require(props.get(k,'none')=='none')
    return props,attrs

def rgb(v):
    require(isinstance(v,str) and len(v)<96)
    if v.lower()=='transparent':return (0,0,0,0.)
    if v.lower().startswith('rgba(') and v.endswith(')'):
        r,g,b,a=seq(v[5:-1],4)
        require(0<=a<=1 and 0<=min(r,g,b)<=max(r,g,b)<=255)
        return r,g,b,a
    r,g,b,a=ImageColor.getcolor(v,'RGBA')
    return r,g,b,a/255

def tint(v,opacity):
    r,g,b,a=rgb(v)
    require(0<=opacity<=1)
    amount=a*opacity
    if not amount:return None
    return sum(round(255-(255-value)*amount)<<i for value,i in zip((r,g,b),(0,8,16)))

def paint_color(v,attrs,alpha,defs):
    if v=='none' or not alpha:return None,None
    if v=='currentColor':v=attrs.get('color','black')
    if not v.startswith('url('):return tint(v,alpha),None
    ref=reference(v,defs)
    if tag(ref)=='linearGradient':
        stops=[s for s in ref if tag(s)=='stop']
        require(1<=len(stops)<=32)
        # GDI has no portable alpha gradients. Keep the vector boundary and blend the stops on white.
        cols=[]
        for stop in stops:
            p,_=style(stop,{})
            c=tint(p.get('stop-color','black'),alpha*size(p.get('stop-opacity',1),1))
            cols.append(0xffffff if c is None else c)
        horizontal=size(ref.get('x2',1),1)-size(ref.get('x1',0),1)
        vertical=size(ref.get('y2',0),1)-size(ref.get('y1',0),1)
        if (vertical if abs(vertical)>abs(horizontal) else horizontal)<0:cols.reverse()
        return cols[0],('gradient',cols,abs(vertical)>abs(horizontal))
    if tag(ref)=='pattern':
        lines=[s for s in ref if tag(s)=='path']
        require(1<=len(lines)<=2 and all(tag(s) in ('path','rect') for s in ref))
        base=next((s for s in ref if tag(s)=='rect'),None)
        fill=None if base is None else tint(base.get('fill','white'),alpha*size(base.get('opacity',1),1))
        hatch=5 if len(lines)>1 or lines[0].get('d','').lower().count('m')>1 else 3
        spacing=number(ref.get('width',8));thickness=number(lines[0].get('stroke-width',1))
        require(.05<=spacing<=1024 and 0<=thickness<=512)
        return fill,('hatch',hatch==5,tint(lines[0].get('stroke','black'),alpha),spacing,thickness)
    raise ValueError(BAD)

def arc(start,rx,ry,angle,large,positive,end):
    """SVG endpoint ellipse to cubic segments of at most a quarter turn."""
    require(large in (0,1) and positive in (0,1))
    x,y=start;X,Y=end
    if x==X and y==Y:return
    rx=abs(rx);ry=abs(ry)
    if min(rx,ry)<1e-10:yield ('L',end);return
    q=math.radians(angle);c=math.cos(q);s=math.sin(q)
    u=(c*(x-X)+s*(y-Y))/2;v=(-s*(x-X)+c*(y-Y))/2
    ratio=max(1,math.hypot(u/rx,v/ry))
    rx*=ratio;ry*=ratio
    d=(u/rx)**2+(v/ry)**2
    if not d:return
    scale=(-1 if large==positive else 1)*math.sqrt(max(0,1/d-1))
    ax=scale*rx*v/ry;ay=-scale*ry*u/rx
    mid=((x+X)/2+c*ax-s*ay,(y+Y)/2+s*ax+c*ay)
    a=math.atan2((v-ay)/ry,(u-ax)/rx);b=math.atan2((-v-ay)/ry,(-u-ax)/rx)
    sweep=(b-a)%(2*math.pi)
    if not positive:sweep-=2*math.pi
    n=max(1,math.ceil(abs(sweep)/(math.pi/2)))
    h=sweep/n
    k=4/3*math.tan(h/4)
    def at(t,m):
        i=rx*(math.cos(t)-m*math.sin(t));j=ry*(math.sin(t)+m*math.cos(t))
        return (mid[0]+c*i-s*j,mid[1]+s*i+c*j)
    for index in range(n):
        t=a+h*index
        yield ('C',at(t,k),at(t+h,-k),at(t+h,0) if index<n-1 else end)

def path(d):
    items=[]
    for value in tokens(d,PATH):
        require(len(items)<700000)
        items.append(value)
    i=0;x=y=0;start=(0,0);cmd=None;control=None;last=''
    while i<len(items):
        if isinstance(items[i],str):cmd=items[i];i+=1
        require(cmd and (last or cmd.upper()=='M'))
        k=cmd.upper();offset=cmd.islower()
        nx,ny=(x,y) if offset else (0,0)
        count={'M':2,'L':2,'H':1,'V':1,'C':6,'S':4,'Q':4,'T':2,'A':7,'Z':0}[k]
        args=items[i:i+count];i+=count
        require(len(args)==count and not any(isinstance(v,str) for v in args))
        def point(j):return args[j]+nx,args[j+1]+ny
        if k=='Z':
            x,y=start;yield ('Z',);cmd=None
        elif k=='M':
            x,y=start=point(0);yield ('M',start);cmd='l' if offset else 'L'
        elif k in 'LHV':
            if k=='H':x=nx+args[0]
            elif k=='V':y=ny+args[0]
            else:x,y=point(0)
            yield ('L',(x,y))
        elif k in 'CS':
            p=point(0) if k=='C' else (2*x-control[0],2*y-control[1]) if last in ('C','S') else (x,y)
            control=point(count-4);x,y=point(count-2)
            yield ('C',p,control,(x,y))
        elif k in 'QT':
            control=point(0) if k=='Q' else (2*x-control[0],2*y-control[1]) if last in ('Q','T') else (x,y)
            X,Y=point(count-2)
            a,b=control
            yield ('C',((x+2*a)/3,(y+2*b)/3),((X+2*a)/3,(Y+2*b)/3),(X,Y))
            x,y=X,Y
        elif k=='A':
            p=point(5);yield from arc((x,y),*args[:5],p);x,y=p
        last=k

def shape(k,el,w,h):
    def px(a):return size(el.get(a,0),w)
    def py(a):return size(el.get(a,0),h)
    if k=='path':yield from path(el.get('d',''));return
    if k=='line':
        yield ('M',(px('x1'),py('y1')));yield ('L',(px('x2'),py('y2')));return
    if k in ('polygon','polyline'):
        points=seq(el.get('points',''));require(len(points)%2==0)
        for i in range(0,len(points),2):yield ('L' if i else 'M',(points[i],points[i+1]))
        if k=='polygon' and points:yield ('Z',)
        return
    if k in ('circle','ellipse'):
        x,y=px('cx'),py('cy')
        rx,ry=(px('r'),px('r')) if k=='circle' else (px('rx'),py('ry'))
        require(rx>=0 and ry>=0)
        if not rx or not ry:return
        yield ('M',(x+rx,y))
        yield from arc((x+rx,y),rx,ry,0,0,1,(x-rx,y))
        yield from arc((x-rx,y),rx,ry,0,0,1,(x+rx,y))
        yield ('Z',);return
    require(k=='rect')
    x,y=px('x'),py('y');dx,dy=px('width'),py('height')
    require(dx>=0 and dy>=0)
    if not dx or not dy:return
    rx=min(dx/2,px('rx') if 'rx' in el.attrib else py('ry'))
    ry=min(dy/2,py('ry') if 'ry' in el.attrib else px('rx'))
    X,Y=x+dx,y+dy
    if not rx or not ry:
        yield ('M',(x,y));yield ('L',(X,y));yield ('L',(X,Y));yield ('L',(x,Y));yield ('Z',);return
    yield ('M',(x+rx,y))
    for p,q in (((X-rx,y),(X,y+ry)),((X,Y-ry),(X-rx,Y)),((x+rx,Y),(x,Y-ry)),((x,y+ry),(x+rx,y))):
        yield ('L',p);yield from arc(p,rx,ry,0,0,1,q)
    yield ('Z',)

H,I,U,P=ct.c_void_p,ct.c_int,ct.c_uint,ct.c_wchar_p
PT=ct.POINTER(wt.POINT)
class Brush(ct.Structure):
    _fields_=[('style',U),('color',U),('hatch',ct.c_size_t)]

def checked(v):
    if not v or v==H(-1).value:raise ValueError('Windows 矢量绘制失败 / Windows vector rendering failed')
    return v

def scaled(m,p):
    a,b,c,d,e,f=m;x,y=p
    X=a*x+c*y+e;Y=b*x+d*y+f
    require(max(abs(X),abs(Y))<=8_000_000)
    return round(X),round(Y)

def rootview(root):
    v=seq(root.get('viewBox',''),4)
    require(not v or len(v)==4)
    w=size(root.get('width',v[2] if v else 0),v[2] if v else 0)
    h=size(root.get('height',v[3] if v else 0),v[3] if v else 0)
    require(1<=min(w,h) and max(w,h)<=1000000 and max(w,h)<=min(w,h)*250)
    return w,h

class Canvas:
    def __init__(self,w,h,defs):
        self.dll=ct.WinDLL('gdi32',use_last_error=True)
        self.defs=defs;self.budget=270000;self.text_budget=500000
        self.resources={};self.calls={};self.dc=None
        self.w=round(w/max(w,h)*GDI_SIZE);self.h=round(h/max(w,h)*GDI_SIZE)
        self.frame=wt.RECT(0,0,round(self.w*22000/GDI_SIZE),round(self.h*22000/GDI_SIZE))
        # Use native device extents in the header and independent logical vector units.
        ref=checked(self.fn('CreateCompatibleDC',H,H)(None))
        try:
            caps=self.fn('GetDeviceCaps',I,H,I)
            self.vx=max(1,round(self.frame.right*checked(caps(ref,118) or caps(ref,8))/(100*checked(caps(ref,4)))))
            self.vy=max(1,round(self.frame.bottom*checked(caps(ref,117) or caps(ref,10))/(100*checked(caps(ref,6)))))
        finally:
            self.fn('DeleteDC',I,H)(ref)

    def fn(self,k,result,*types):
        if k not in self.calls:
            f=getattr(self.dll,k)
            f.argtypes=types;f.restype=result;self.calls[k]=f
        return self.calls[k]

    def dcfn(self,k,*args):
        return checked(self.fn(k,I,H,*[I]*len(args))(self.dc,*args))

    def use(self,key,create):
        if key not in self.resources:
            require(len(self.resources)<2048)
            self.resources[key]=checked(create())
        checked(self.fn('SelectObject',H,H,H)(self.dc,self.resources[key]))

    def color(self,v):
        require(self.fn('SetTextColor',U,H,U)(self.dc,v)!=0xffffffff)

    def pen(self,value,width,s,mag):
        n=round(max(1,width))
        require(1<=n<=32767)
        dash=s.get('stroke-dasharray','none')
        dashes=[] if dash in ('none','') else seq(dash,16)
        require(all(0<=n*mag<=1e6 for n in dashes))
        if len(dashes)%2:dashes+=dashes
        ds=tuple(max(1,round(n*mag))for n in dashes)
        if not any(dashes):
            self.use(('pen',value,n),lambda:self.fn('CreatePen',H,I,I,U)(0,n,value))
        else:
            def make():
                brush=Brush(0,value,0);lengths=(U*len(ds))(*ds)
                return self.fn('ExtCreatePen',H,U,U,ct.POINTER(Brush),U,ct.POINTER(U))(0x10007,n,ct.byref(brush),len(ds),lengths)
            self.use(('dash',value,n,ds),make)

    def brush(self,c,hatch=None):
        if hatch:
            self.use(('hatch',hatch),lambda:self.fn('CreateHatchBrush',H,I,U)(*hatch))
        else:
            self.use(('brush',c),lambda:self.fn('CreateSolidBrush',H,U)(c))

    def trace(self,parts,m):
        checked(self.fn('BeginPath',I,H)(self.dc))
        moved=False
        for group in parts:
            k=group[0]
            self.budget-=1;require(self.budget>=0)
            if k=='M':
                moved=True
                checked(self.fn('MoveToEx',I,H,I,I,H)(self.dc,*scaled(m,group[1]),None))
            elif k=='L':
                self.dcfn('LineTo',*scaled(m,group[1]))
            elif k=='C':
                a=(wt.POINT*3)(*(wt.POINT(*scaled(m,p)) for p in group[1:]))
                checked(self.fn('PolyBezierTo',I,H,PT,U)(self.dc,a,3))
            elif k=='Z':self.dcfn('CloseFigure')
        self.dcfn('EndPath')
        return moved

    def text(self,el,p,s,m,w,h,fill,line,sw,mag):
        if len(el):require(all(tag(c) in ('title','desc') for c in el))
        text=(el.text or '').replace('\t',' ')
        if not text.strip():return
        count=len(text.encode('utf-16-le'))//2
        self.text_budget-=count
        require(count<16000 and self.text_budget>=0)
        face=s.get('font-family','Segoe UI').split(',')[0].strip(' "\'')
        if any('\u3000'<=c<='\u9fff' for c in text):face='Microsoft YaHei UI'
        require(len(face)<=80 and not re.search(r'[/\\:\0]',face))
        raw=s.get('font-size','16')
        font_size=number(raw[:-2])*4/3 if raw.endswith('pt') else size(raw,16)
        weight=s.get('font-weight','400')
        weight={'bold':700,'normal':400,'lighter':300,'bolder':700}.get(weight,weight)
        angle=round(math.degrees(math.atan2(-m[1],m[0]))*10)
        font_height=max(1,round(font_size*mag));italic=int(s.get('font-style')=='italic')
        weight=round(number(weight));require(1<=weight<=1000 and font_height<32760)
        def select(width):
            key=('font',font_height,width,face,angle,weight,italic)
            self.use(key,lambda:self.fn('CreateFontW',H,*([I]*5),*([U]*8),P)(
                -font_height,width,angle,angle,weight,italic,0,0,1,4,0,4,0,face))
        width=0
        if p.get('textLength') and count:
            target=size(p['textLength'],w)*mag
            if target>0 and target<3000000:width=max(1,min(32760,round(target/count)))
        select(width)
        x=size(p.get('x',0),w)+size(p.get('dx',0),w)
        y=size(p.get('y',0),h)+size(p.get('dy',0),h)
        if s.get('dominant-baseline') in ('central','middle'):y+=font_size*.35
        point=scaled(m,(x,y))
        flags={'middle':6,'end':2}.get(s.get('text-anchor'),0)
        require(self.fn('SetTextAlign',U,H,U)(self.dc,24|flags)!=0xffffffff)
        textout=self.fn('TextOutW',I,H,I,I,P,I)
        if line is not None and sw>0:
            self.dcfn('BeginPath')
            checked(textout(self.dc,*point,text,count))
            self.dcfn('EndPath')
            self.pen(line,sw,s,mag);self.dcfn('StrokePath')
        if fill is not None:
            self.color(fill);checked(textout(self.dc,*point,text,count))

    def texture(self,tex,parts,m,mag):
        # Scale application hatch strokes and gradient bands with the drawing.
        # A clip preserves the exact model boundary, including holes and curves.
        xy=[p for r in parts for p in r[1:]]
        if not xy:return
        xmin=min(p[0] for p in xy);xmax=max(p[0] for p in xy)
        ymin=min(p[1] for p in xy);ymax=max(p[1] for p in xy)
        if xmin==xmax or ymin==ymax:return
        self.dcfn('SaveDC')
        try:
            self.trace(parts,m);self.dcfn('SelectClipPath',1)
            if tex[0]=='gradient':
                _,colors,vertical=tex
                for i in range(24):
                    ratio=(i+.5)/24;f=ratio*(len(colors)-1);left=int(f);right=min(len(colors)-1,left+1)
                    z=f-left
                    color=sum(round(((colors[left]>>j)&255)*(1-z)+((colors[right]>>j)&255)*z)<<j for j in (0,8,16))
                    if vertical:
                        a,b=xmin,xmax;c=ymin+(ymax-ymin)*i/24;d=ymin+(ymax-ymin)*(i+1)/24
                    else:
                        c,d=ymin,ymax;a=xmin+(xmax-xmin)*i/24;b=xmin+(xmax-xmin)*(i+1)/24
                    self.brush(color)
                    self.trace([('M',(a,c)),('L',(b,c)),('L',(b,d)),('L',(a,d)),('Z',)],m)
                    self.dcfn('FillPath')
            else:
                _,cross,ink,spacing,stroke=tex
                if ink is None:return
                count=(xmax-xmin+ymax-ymin)/spacing
                if count>1400 or self.budget<count*6+5000:
                    self.brush(None,(5 if cross else 3,ink))
                    self.trace(parts,m);self.dcfn('FillPath')
                    return
                self.pen(ink,mag*stroke,{},mag)
                segments=[]
                for slope in ((1,-1) if cross else (1,)):
                    # x + slope*y = n*spacing
                    low=xmin+(ymin if slope>0 else -ymax);high=xmax+(ymax if slope>0 else -ymin)
                    for j in range(math.floor(low/spacing),math.ceil(high/spacing)+1):
                        value=j*spacing
                        segments.extend((('M',(xmin,slope*(value-xmin))),('L',(xmax,slope*(value-xmax)))))
                self.trace(segments,m);self.dcfn('StrokePath')
        finally:
            self.dcfn('RestoreDC',-1)

    def paint(self,el,p,s,m,w,h):
        mag=math.hypot(m[0],m[1])
        if mag<1e-10:return
        k=tag(el)
        fill,hatch=paint_color(s.get('fill','black'),s,s['opacity']*size(s.get('fill-opacity',1),1),self.defs)
        line,unused=paint_color(s.get('stroke','none'),s,s['opacity']*size(s.get('stroke-opacity',1),1),self.defs)
        sw=number(s.get('stroke-width',1))*mag
        if sw<=0:line=None
        require(unused is None)
        if k=='text':
            self.text(el,p,s,m,w,h,fill,line,sw,mag);return
        if k=='line':fill=None
        require(k in ('polygon','polyline','line','rect','circle','ellipse','path'))
        if fill is None and line is None and not hatch:return
        self.dcfn('SetPolyFillMode',1 if s.get('fill-rule')=='evenodd' else 2)
        parts=list(shape(k,el,w,h)) if hatch else shape(k,el,w,h)
        if not self.trace(parts,m):return
        if line is not None:self.pen(line,sw,s,mag)
        if fill is not None:
            self.brush(fill);self.dcfn('StrokeAndFillPath' if line is not None else 'FillPath')
        elif line is not None:self.dcfn('StrokePath')
        if hatch:
            self.texture(hatch,parts,m,mag)
            if line is not None:
                self.trace(parts,m);self.pen(line,sw,s,mag);self.dcfn('StrokePath')

    def draw(self,el,parent,m,w,h,depth=0):
        k=tag(el);require(depth<=48)
        if k in ('title','desc','defs','linearGradient','clipPath','pattern','metadata'):return
        p,s=style(el,parent)
        if s['opacity']==0 or p.get('display')=='none' or s.get('visibility') in ('hidden','collapse'):return
        m=transform(m,p.get('transform'))
        clip=p.get('clip-path','none')
        scoped=(clip!='none' or k=='svg' and depth>0)
        if scoped:self.dcfn('SaveDC')
        try:
            if k=='svg':
                x=size(p.get('x',0),w);y=size(p.get('y',0),h)
                m=mul(m,translation(x,y))
                W=size(p.get('width',w),w);H0=size(p.get('height',h),h)
                require(W>0 and H0>0)
                if depth:
                    self.trace([('M',(0,0)),('L',(W,0)),('L',(W,H0)),('L',(0,H0)),('Z',)],m)
                    self.dcfn('SelectClipPath',1)
                v=seq(p.get('viewBox',''),4)
                if v:
                    u,vv,w,h=v;require(w>0 and h>0)
                    sx=W/w;sy=H0/h
                    if p.get('preserveAspectRatio','')!='none':sx=sy=min(sx,sy)
                    m=mul(m,(sx,0,0,sy,(W-sx*w)/2-u*sx,(H0-sy*h)/2-vv*sy))
                else:w,h=W,H0
            if clip!='none':
                ref=reference(clip,self.defs)
                require(tag(ref)=='clipPath' and len(ref)==1 and ref.get('clipPathUnits','userSpaceOnUse')=='userSpaceOnUse')
                e=ref[0]
                mx=transform(transform(m,ref.get('transform')),e.get('transform'))
                require(self.trace(shape(tag(e),e,w,h),mx))
                self.dcfn('SelectClipPath',1)
            if k in ('svg','g'):
                for child in el:self.draw(child,s,m,w,h,depth+1)
            else:self.paint(el,p,s,m,w,h)
        finally:
            if scoped:self.dcfn('RestoreDC',-1)

    def render(self,root,width,height):
        meta=None
        try:
            frame=ct.byref(self.frame)
            self.dc=checked(self.fn('CreateEnhMetaFileW',H,H,P,ct.POINTER(wt.RECT),P)(None,None,frame,None))
            try:
                self.dcfn('SetMapMode',8)
                checked(self.fn('SetWindowExtEx',I,H,I,I,H)(self.dc,self.w,self.h,None))
                checked(self.fn('SetViewportExtEx',I,H,I,I,H)(self.dc,self.vx,self.vy,None))
                self.dcfn('SetBkMode',1)
                self.draw(root,{},(self.w/width,0,0,self.h/height,0,0),width,height)
            finally:
                meta=self.fn('CloseEnhMetaFile',H,H)(self.dc)
            checked(meta)
            bits=self.fn('GetEnhMetaFileBits',U,H,U,H)
            n=checked(bits(meta,0,None));require(88<=n<=96*1024**2)
            out=ct.create_string_buffer(n)
            require(bits(meta,n,out)==n)
            return out.raw
        finally:
            if meta:self.fn('DeleteEnhMetaFile',I,H)(meta)
            for obj in self.resources.values():self.fn('DeleteObject',I,H)(obj)

def emf(svg: str)->bytes:
    """Convert a self-contained SVG from Flowline. Raise ValueError, never silently rasterize."""
    require(os.name=='nt','矢量 EMF 仅支持 Windows / Windows required for EMF')
    require(type(svg) is str and 0<len(svg)<=12*1024**2 and '<!' not in svg and '<?' not in svg and '\x00' not in svg)
    try:
        root=ET.fromstring(svg)
        require(tag(root)=='svg')
        definitions={}
        for index,el in enumerate(root.iter()):
            require(index<60000 and len(el.attrib)<=90)
            require(tag(el) not in ('script','image','foreignObject','use','style','object','embed','iframe'))
            for attr in el.attrib:
                key=attr.split('}')[-1].lower()
                require(not key.startswith('on') and key not in ('href','src'))
            if el.get('id') and tag(el) in ('pattern','clipPath','linearGradient'):
                key=el.get('id');require(key not in definitions)
                definitions[key]=el
        w,h=rootview(root)
        return Canvas(w,h,definitions).render(root,w,h)
    except (ET.ParseError,ArithmeticError,IndexError,TypeError,KeyError,OverflowError,ValueError,ct.ArgumentError) as exc:
        raise ValueError(BAD) from exc
