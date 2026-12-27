"""Reproducible registration sheet for the two-layer FL_MOVE Photoshop workflow.

draw() consumes already verified search and site objects.  XY values in both
documents are horizontal metres (the source INP map scale is already applied).
The live top layer is written separately.  This module opens no project files.
"""
from __future__ import annotations

from functools import lru_cache
from math import ceil, floor, hypot, isfinite, log10
from PIL import Image, ImageDraw, ImageFont, ImageChops

import move_limits


SIZE=(2480,1754)
FRAME=(120,290,1710,1480)
PAPER='#f9f9f4'
INK='#1c4341'
SOFT='#536f6d'
SEA='#226c65'
LINE='#c4d2cb'
COPPER='#975132'
TEAL='#437e74'
SLATE='#506e85'
WHITE='#fffefa'
PLAN='#e1efe7'
LAND='#e5e9e3'
EDGE='#5e8779'
OUT='#f2f1ea'
HATCH='#c58465'
LOCKED='#f1dfd2'
OFFSET='#e5d4a5'
RG='#84b3a7'
DEPAVE='#d5a183'
S=2


def _need(yes):
    if not yes:
        raise ValueError('原方案或分区不匹配，请重新选择 / Select a footprint in the original option.')


def _bounds(ring):
    x,y=zip(*ring)
    return min(x),min(y),max(x),max(y)


def _box_intersects(a,b,margin=0):
    return (a[0]-margin<=b[2] and b[0]<=a[2]+margin and
            a[1]-margin<=b[3] and b[1]<=a[3]+margin)


def _clip(a,b,box):
    lo,hi=0.,1.
    for i in (0,1):
        d=b[i]-a[i]
        if not d:
            if not box[i]<=a[i]<=box[i+2]:return None
            continue
        p=(box[i]-a[i])/d
        q=(box[i+2]-a[i])/d
        lo=max(lo,min(p,q))
        hi=min(hi,max(p,q))
        if lo>=hi:return None
    return [(a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])) for t in (lo,hi)]


def _crop(points,box):
    # Clip fills before rasterising. Draw the actual edges separately so a cut
    # at the edge of the viewport cannot become a fictitious parcel boundary.
    for d,c,sgn in ((0,box[0],1),(0,box[2],-1),(1,box[1],1),(1,box[3],-1)):
        if not points:break
        out=[]
        a=points[-1]
        for b in points:
            aa=(a[d]-c)*sgn>=0
            bb=(b[d]-c)*sgn>=0
            if aa!=bb:
                f=(c-a[d])/(b[d]-a[d])
                out.append((a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])))
            if bb:out.append(b)
            a=b
        points=out
    return points


def _step(v):
    base=10**floor(log10(v))
    return next(k*base for k in (1,2,2.5,5,10) if k*base>=v)


def _num(x,n=3):
    s=f'{x:.{n}f}'.rstrip('0').rstrip('.')
    return '0' if s in ('','-0') else s


def _q(p):
    return tuple(round(z*S) for z in p)


def _path(pts):
    return [_q(p) for p in pts]


@lru_cache(maxsize=80)
def _font(size,bold):
    # Resolve standard Windows UI fonts by family file name. Never read a font
    # supplied by the project or refer to a user's file path on the sheet.
    return ImageFont.truetype('msyhbd.ttc' if bold else 'msyh.ttc',size,
                              layout_engine=ImageFont.Layout.BASIC)


class _Canvas:
    def __init__(self,wh,colour,en):
        self.en=bool(en)
        self.im=Image.new('RGB',_q(wh),colour)
        self.pen=ImageDraw.Draw(self.im)
        self.text_boxes=[]

    def t(self,zh,en):
        return en if self.en else zh

    def text(self,x,y,value,sz=24,c=INK,b=False,a='l',limit=0,minsize=18):
        s=' '.join(str(value).split())
        font=_font(round(S*sz),b)
        if limit and font.getlength(s)>limit*S:
            size=max(round(minsize*S),floor(font.size*limit*S/font.getlength(s)))
            font=_font(size,b)
            if font.getlength(s)>limit*S:
                n=min(len(s)//2,96)
                while n and font.getlength(s[:n]+'…'+s[-n:])>limit*S:n-=1
                s=s[:n]+'…'+s[-n:] if n else '…'
        coord=_q((x,y))
        box=self.pen.textbbox(coord,s,font=font,anchor=a+'s')
        self.text_boxes.append((tuple(v/S for v in box),s))
        self.pen.text(coord,s,fill=c,font=font,anchor=a+'s')

    def line(self,pts,c=LINE,w=1):
        self.pen.line(_path(pts),fill=c,width=max(1,round(w*S)),joint='curve')

    def rect(self,box,c=None,border=None,w=1):
        self.pen.rectangle(_q(box),fill=c,outline=border,width=max(1,round(w*S)))

    def dot(self,x,y,r,c,stroke=None,w=1):
        self.pen.ellipse(_q((x-r,y-r,x+r,y+r)),fill=c,outline=stroke,width=max(1,round(w*S)))

    def poly(self,pts,c):
        if len(pts)>2:self.pen.polygon(_path(pts),fill=c)

    def dash(self,a,b,c,w=2,n=12):
        length=hypot(b[0]-a[0],b[1]-a[1])
        if length<.05:return
        u=(b[0]-a[0])/length
        v=(b[1]-a[1])/length
        step=length/max(1,round(length/(1.65*n)))
        for j in range(max(1,round(length/step))):
            p=step*j
            q=step*(j+.61)
            self.line([(a[0]+u*p,a[1]+v*p),(a[0]+u*q,a[1]+v*q)],c,w)


def _registration(outer,xy):
    left,top,right,bottom=FRAME
    w,h=right-left,bottom-top
    x,y,r,b=_bounds(xy)
    u,v,z,q=_bounds(outer)
    _need(r>x and b>y and z>u and q>v)
    # Show the whole active parcel when practical. For very small footprints
    # enforce a useful edit size. The locator shows the crop in both cases.
    span=max(r-x,b-y)
    full=min(.91*w/(z-u),.91*h/(q-v))
    wanted=full if full*span>=109 else 155/span
    max_scale=min(.50*w/(r-x),.56*h/(b-y))
    k=min(wanted,max_scale)
    multiple=10**(floor(log10(k))-2)
    k=max(multiple,floor(k/multiple)*multiple)
    midx=x+(r-x)/2
    midy=y+(b-y)/2
    # Keep space on all sides, even for an off-centre part on a large parcel.
    def centre(low,high,point,sp):
        c=low+(high-low)/2
        reach=max(.085,.5-.12-span*k/(2*sp))*sp/k
        return point+max(-reach,min(reach,c-point))
    center=(centre(u,z,midx,w),centre(v,q,midy,h))
    # Shift the local chart origin close to the shape to avoid unstable grid
    # indexing at survey coordinates. Returned affine origin stays in pixels.
    axis=(_step(134/k))
    ox=round(center[0]/axis)*axis
    oy=round(center[1]/axis)*axis
    return k,center,(ox,oy),axis


class _Map(_Canvas):
    """A clipped drawing area in local display pixels."""
    def __init__(self,layout,small=False):
        self.layout=layout
        self.small=small
        self.frame=layout.indexframe if small else FRAME
        l,t,r,b=self.frame
        self.w,self.h=r-l,b-t
        self.bounds=0,0,self.w,self.h
        super().__init__((self.w,self.h),OUT if not small else '#f1f3ed',layout.en)
        if small:
            a,b,c,d=_bounds([p for ring in layout.rings.values()for p in ring])
            self.mid=(a+(c-a)/2,b+(d-b)/2)
            self.k=min((self.w-30)/(c-a),(self.h-30)/(d-b))
        else:
            self.mid,self.k=layout.mid,layout.ppm
        self.focus_mask=Image.new('L',self.im.size,0)
        self.labels=[]

    def pt(self,p):
        return (self.w/2+(p[0]-self.mid[0])*self.k,self.h/2-(p[1]-self.mid[1])*self.k)

    def paths(self,pts,extra=0):
        box=-extra,-extra,self.w+extra,self.h+extra
        for a,b in zip(pts,pts[1:]+pts[:1]):
            v=_clip(a,b,box)
            if v:yield v

    def stroke(self,pts,c,w):
        for v in self.paths(pts,w):
            self.line(v,c,w)

    def offset(self,pts,mask):
        # Rendering aid only; final tests use the original double-precision XY.
        r=self.layout.setback*self.k
        if r*S<.5:return
        pen=ImageDraw.Draw(mask)
        # Very wide margins may exceed a zoomed viewport. Clip each circular
        # endpoint and draw the interior of the capsule as a clipped rectangle.
        for a,b in self.paths(pts,r+1):
            n=hypot(b[0]-a[0],b[1]-a[1])
            if n<.01:continue
            u,v=(b[1]-a[1])*r/n,(a[0]-b[0])*r/n
            quad=[(a[0]+u,a[1]+v),(b[0]+u,b[1]+v),(b[0]-u,b[1]-v),(a[0]-u,a[1]-v)]
            poly=_crop(quad,self.bounds)
            if len(poly)>=3:pen.polygon(_path(poly),fill=255)
            for x,y in (a,b):
                if r<max(self.w,self.h)*3:
                    pen.ellipse(_q((x-r,y-r,x+r,y+r)),fill=255)
                else:
                    for j in range(max(0,ceil((y-r)*S)),min(self.im.height,floor((y+r)*S)+1)):
                        rad=(max(0,(r-abs(y-j/S))*(r+abs(y-j/S))))**.5
                        lo,hi=max(0,x-rad),min(self.w,x+rad)
                        if lo<=hi:pen.line([(round(lo*S),j),(round(hi*S),j)],fill=255)

    def hatch(self,poly,spacing=18):
        if len(poly)<3:return
        l,t,r,b=_q(_bounds(poly))
        if l>=r or t>=b:return
        im=Image.new('L',(r-l+1,b-t+1),0)
        pen=ImageDraw.Draw(im)
        pen.polygon([(x-l,y-t)for x,y in _path(poly)],fill=255)
        tile=Image.new('RGB',im.size,LOCKED)
        p=ImageDraw.Draw(tile)
        for i in range(-((l+t)%(spacing*S)),tile.width+tile.height,spacing*S):
            p.line([(i,0),(i-tile.height,tile.height)],fill='#cc9c81',width=3)
        self.im.paste(tile,(l,t),im)

    def geometry(self):
        layout=self.layout
        focus=layout.zone
        # Stable ordering means serialising dictionaries with a different key
        # order cannot change layer registration or source-pixel verification.
        items=[]
        width=layout.setback*self.k if not self.small else 0
        obstacle=Image.new('L',self.im.size,0) if not self.small else None
        for key in sorted(layout.rings,key=lambda z:(z==focus,z)):
            pts=[self.pt(p)for p in layout.rings[key]]
            if not _box_intersects(_bounds(pts),self.bounds,width+2):continue
            clipped=_crop(pts,self.bounds)
            active=key==focus
            if active:
                col='#9bc5b1' if self.small else PLAN
                self.poly(clipped,col)
                if len(clipped)>2:ImageDraw.Draw(self.focus_mask).polygon(_path(clipped),fill=255)
            elif key in layout.protected:
                if self.small:self.poly(clipped,'#e6c5ae')
                else:self.hatch(clipped)
            else:self.poly(clipped,LAND)
            if not self.small:
                self.offset(pts,obstacle)
                if not active and clipped:self.labels.append((key,clipped))
            items.append((key,pts))
        bans=[]
        for ring in layout.exclusions:
            pts=[self.pt(p) for p in ring]
            if not _box_intersects(_bounds(pts),self.bounds,width+2):continue
            clipped=_crop(pts,self.bounds)
            bans.append((pts,clipped))
            if not self.small:self.offset(pts,obstacle)
        others=[]
        for row in layout.opt['rows']:
            for part in row['parts']:
                if row['id']==layout.zone and part['index']==layout.index:continue
                pts=[self.pt(p) for p in part['xy']]
                if not _box_intersects(_bounds(pts),self.bounds,width+3):continue
                others.append((row,pts))
                if not self.small:self.offset(pts,obstacle)
        if not self.small:
            self.im.paste(OFFSET,(0,0,self.im.width,self.im.height),
                          ImageChops.multiply(self.focus_mask,obstacle))
            self.grid()
        for key,pts in items:
            active=key==focus
            col=EDGE if active else HATCH if key in layout.protected else '#98aca3'
            self.stroke(pts,col,(1.8 if active else .95)if self.small else (3.4 if active else 1.75))
        for pts,cut in bans:
            if self.small:self.poly(cut,'#d8b193')
            else:self.hatch(cut,13)
            self.stroke(pts,HATCH,1 if self.small else 2.4)
        for row,pts in others:
            color=RG if row.get('method',layout.opt['kind'])=='rg' else DEPAVE
            self.poly(_crop(pts,self.bounds),color)
            self.stroke(pts,'#537970' if color==RG else '#956a4e',1.2 if self.small else 2.2)
        if self.small:self.locator()
        else:self.guides()
        return self.im

    def grid(self):
        layout=self.layout
        cx,cy=self.pt(layout.offset)
        k=layout.tick*self.k
        mark='#9db3a7'
        self.xt=[];self.yt=[]
        for t in range(ceil(-cx/k),floor((self.w-cx)/k)+1):
            xx=cx+t*k
            self.xt.append((xx,t))
            self.line([(xx,0),(xx,self.h)],'#c3d6cb' if t else '#afc8be',.75 if t else 1.2)
        for i in range(ceil((cy-self.h)/k),floor(cy/k)+1):
            yy=cy-i*k
            self.yt.append((yy,i))
            self.line([(0,yy),(self.w,yy)],'#c3d6cb' if i else '#afc8be',.75 if i else 1.2)
        for i in range(ceil(-cx*4/k),floor((self.w-cx)*4/k)+1):
            xx=cx+k*i/4
            for j in range(ceil(-cy*4/k),floor((self.h-cy)*4/k)+1):
                yy=cy+k*j/4
                d=4.2 if not i%4 and not j%4 else 1.0
                if d>2:
                    self.line([(xx-d,yy),(xx+d,yy)],mark,1.38)
                    self.line([(xx,yy-d),(xx,yy+d)],mark,1.38)
                elif 0<xx<self.w and 0<yy<self.h:
                    self.dot(xx,yy,d,'#bfcec5')

    def guides(self):
        q=self.layout
        area=[self.pt(v) for v in q.part['xy']]
        a,b=_bounds(area)[:2]
        r,h=_bounds(area)[2:]
        occupied=[(a-16,b-16,r+16,h+16)]
        if q.gap and q.gap['before_points']:
            source=[self.pt(p) for p in q.gap['before_points']]
            line=_clip(*source,(2,2,self.w-2,self.h-2))
            # A clipped witness could be mistaken for a distance to the frame.
            if line and all(4<x<self.w-4 and 4<y<self.h-4 for x,y in source) and hypot(line[0][0]-line[1][0],line[0][1]-line[1][1])>28:
                self.line(line,WHITE,4.6)
                self.dash(*line,'#819485',2.15,9)
                for x,y in line:
                    self.dot(x,y,4.7,WHITE,EDGE,1.9)
                occupied.append(_bounds(line))
                (x0,y0),(x1,y1)=line
                x,y=(x0+x1)/2,(y0+y1)/2
                value=self.t('原距 ','Gap ')+f"{q.gap['before']:.3f} m"
                rad=_font(40,True).getlength(value)/4+10
                bb=(x-rad,y-18,x+rad,y+18)
                if (bb[0]>8 and bb[2]<self.w-8 and bb[1]>8 and bb[3]<self.h-8
                        and not _box_intersects(bb,occupied[0],3)
                        and not _box_intersects(bb,(x1,y1,x1,y1),11)):
                    self.rect(bb,'#edf4ed')
                    self.text(x,y+7,value,20,SOFT,True,'m')
                    occupied.append(bb)
        # The live colour and outer contour belong to FL_MOVE only.
        for x,y in self.paths(area):self.dash(x,y,SLATE,2.5,10)
        for x,y in area:self.dot(x,y,2.3,SLATE)
        self._nearby_labels(occupied)

    def _nearby_labels(self,occupied):
        for key,points in self.labels:
            l,t,r,b=_bounds(points)
            if r-l<80 or b-t<66:continue
            label=key if len(key)<=14 else key[:6]+'…'+key[-5:]
            w=_font(46,True).getlength(label)/(2*S)+12
            if 2*w>r-l-10:continue
            # Fit labels entirely in visible polygons, including concave parcels.
            tmask=Image.new('1',(ceil((r-l)/3)+1,ceil((b-t)/3)+1))
            ImageDraw.Draw(tmask).polygon([(round((x-l)/3),round((y-t)/3)) for x,y in points],fill=1)
            positions=sorted(((i,j) for i in range(1,9) for j in range(1,9)),
                             key=lambda p:abs(p[0]-4.5)+abs(p[1]-4.5))
            for i,j in positions:
                x=l+(r-l)*i/9
                y=t+(b-t)*j/9
                bb=(x-w,y-22,x+w,y+22)
                if bb[0]<l or bb[2]>r or bb[1]<t or bb[3]>b:continue
                if any(_box_intersects(bb,o,10)for o in occupied):continue
                box=floor((bb[0]-l)/3),floor((bb[1]-t)/3),ceil((bb[2]-l)/3),ceil((bb[3]-t)/3)
                if tmask.crop(box).getextrema()[0]==0:continue
                if key in self.layout.protected:self.rect(bb,LOCKED)
                self.text(x,y+7,label,23,COPPER if key in self.layout.protected else '#6c817d',True,'m')
                occupied.append(bb)
                break

    def locator(self):
        q=self.layout
        x,y=self.pt(q.mid)
        k=self.k/q.ppm
        a,b=k*(FRAME[2]-FRAME[0])/2,k*(FRAME[3]-FRAME[1])/2
        l,r=x-a,x+a
        t,d=y-b,y+b
        for p,v in self.paths([(l,t),(r,t),(r,d),(l,d)]):
            self.line([p,v],SLATE,1.85)
        points=[self.pt(p)for p in q.part['xy']]
        self.poly(points,SLATE)
        cx,cy,xx,yy=_bounds(points)
        xc,yc=(cx+xx)/2,(cy+yy)/2
        radius=max(10,min(28,max(xx-cx,yy-cy)*.7))
        self.dot(xc,yc,radius,None,WHITE,4.5)
        self.dot(xc,yc,radius,None,SLATE,2.2)
        self.dot(xc,yc,2.9,SLATE)


class _Page(_Canvas):
    indexframe=(1818,287,2400,636)

    def __init__(self,doc,packet,selected,zone,index,en):
        _need(packet['units']=='m' and doc['map'].get('units','m')=='m')
        _need(doc['source_sha256']==packet['source_sha256'])
        self.doc=doc
        self.source=packet['source']
        self.zone=zone
        self.index=index
        self.rings=doc['map']['rings']
        self.exclusions=doc['map'].get('exclusions',[])
        protected={str(k).casefold() for k in doc.get('capacity',{}).get('protected',[])}
        self.protected={k for k in self.rings if k.casefold() in protected}
        self.setback=float(packet['setback_m'])
        _need(self.setback>=0 and isfinite(self.setback) and self.setback==doc['setback_m'])
        _need(zone in self.rings and zone not in self.protected)
        self.opt=next((o for o in packet['options'] if o['id']==selected),None)
        _need(self.opt)
        self.row=next((r for r in self.opt['rows'] if r['id']==zone),None)
        _need(self.row)
        self.part=next((p for p in self.row['parts'] if p['index']==index),None)
        _need(self.part)
        self.method=self.row.get('method',self.opt['kind'])
        _need(self.method in ('rg','deseal'))
        self.garden=self.method=='rg'
        self.col=SEA if self.garden else COPPER
        self.ppm,self.mid,self.offset,self.tick=_registration(self.rings[zone],self.part['xy'])
        a,b,c,d=FRAME
        self.origin=[(a+c)/2-self.ppm*self.mid[0],(b+d)/2+self.ppm*self.mid[1]]
        self.shape=[[(a+c)/2+self.ppm*(x-self.mid[0]),(b+d)/2-self.ppm*(y-self.mid[1])]
                    for x,y in self.part['xy']]
        _need(all(a<=x<c and b<=y<d for x,y in self.shape))
        self.gap=move_limits.check(doc,packet,selected,zone,index,0,0)
        if self.gap.get('cause')!='unchanged':self.gap=None
        super().__init__(SIZE,PAPER,en)

    def title(self):
        t,w=self.t,self.text
        opt=self.opt
        typ=t('雨水花园','Rain garden')if self.garden else t('去硬化','Depaving')
        self.rect((78,66,88,90),SEA)
        w(106,88,t('FLOWLINE   /   自动比选    ·    分块移位','FLOWLINE   /   CONCEPT SEARCH    ·    PLACEMENT'),24,SEA,True)
        w(77,167,t('移动一块，保留原面积','Move one footprint at fixed area'),56,INK,True,limit=1040)
        self.line([(78,205),(2401,205)],INK,2.25)
        w(1179,88,t('方案','OPTION')+f"   {opt['index']:02d}    /    {opt['id']}",23,SOFT,True,limit=507)
        w(1179,159,f"{typ}     ·     {self.part['area_m2']:,.2f} m²",38,self.col,True,limit=509)
        w(1818,88,t('分区   /   分块','PARCEL   /   PART')+
          f"     {self.index:02d} / {len(self.row['parts']):02d}",24,SOFT,True)
        if _font(40,True).getlength(self.zone)>S*578:
            split=next((i for i in range(1,len(self.zone))
                        if _font(40,True).getlength(self.zone[i:])<S*578),len(self.zone)//2)
            pos=max(split,len(self.zone)//2)
            w(1818,136,self.zone[:pos],25,INK,True,limit=578,minsize=18)
            w(1818,170,self.zone[pos:],25,INK,True,limit=578,minsize=18)
        else:w(1818,159,self.zone,42,INK,True,limit=578,minsize=20)
        self.line([(1760,240),(1760,1605)],LINE,1.6)

    def main(self):
        t,w=self.t,self.text
        a,b,c,d=FRAME
        m=_Map(self)
        self.im.paste(m.geometry(),_q((a,b)))
        self.rect(FRAME,None,'#879f96',1.75)
        local=m.pt(self.offset)
        for x,j in m.xt:
            px=a+x
            self.line([(px,d),(px,d+9)],SOFT,1.55)
            self.line([(px,b),(px,b-8)],SOFT,1.55)
            if 28<x<m.w-28:
                s=_num(j*self.tick,7)
                w(px,d+36,('+' if j>0 else '')+s,21,SOFT,False,'m',limit=114)
        for y,j in m.yt:
            py=b+y
            self.line([(a-9,py),(a,py)],SOFT,1.45)
            self.line([(c,py),(c+8,py)],SOFT,1.45)
            if 18<y<m.h-18:
                s=_num(j*self.tick,7)
                w(a-17,py+7,('+' if j>0 else '')+s,21,SOFT,False,'r',limit=83,minsize=16)
        x,y=a+local[0],b+local[1]
        self.line([(x-8,y),(x+8,y)],'#698d84',1.8)
        self.line([(x,y-8),(x,y+8)],'#698d84',1.8)
        for px,py,dx,dy in [(a,b,1,1),(a,d,1,-1),(c,b,-1,1),(c,d,-1,-1)]:
            self.line([(px+dx*24,py),(px,py),(px,py+dy*24)],SOFT,3.1)
        w(80,259,t('01    落位详图','01    Local plan'),28,INK,True)
        w(431,258,t('相对坐标','Offsets')+'  /  m',23,SOFT)
        u,v=self.offset
        w(698,258,t('格网原点','Grid origin')+f'     X {_num(u,7)}    Y {_num(v,7)} m',22,SOFT,False,limit=750)
        self.poly([(1515,270),(1527,224),(1539,270),(1527,263)],SLATE)
        self.poly([(1527,232),(1536,265),(1527,260)],PAPER)
        w(1550,258,t('北向假定 +Y','N assumed +Y'),21,SLATE,True,limit=161)
        # Printed scale bar uses true canvas pixels and the same ppm as the live shape.
        bar=self.tick
        right=a+bar*self.ppm
        for j in range(4):
            l=a+j*(right-a)/4
            r=a+(j+1)*(right-a)/4
            self.rect((l,1564,r,1577),INK if not j%2 else PAPER,INK,1.6)
        w(right+15,1580,_num(bar,7)+' m',22,INK,True,limit=113)
        for x,label,col in (
            (546,t('本分区','Active parcel'),PLAN),
            (785,t('退距带','Setback'),OFFSET),
            (1004,t('禁改区','Exclusion'),LOCKED),
            (1235,t('同案其他块','Other parts'),DEPAVE),
            (1510,t('原位','Original'),SLATE)):
            if col==SLATE:
                self.dash((x,1571),(x+47,1571),SLATE,3,9)
            elif col==DEPAVE:
                self.rect((x,1558,x+18,1580),DEPAVE)
                self.rect((x+20,1558,x+38,1580),RG)
            elif col==LOCKED:
                self.rect((x,1558,x+38,1580),LOCKED)
                for k in (1,12,23):self.line([(x+k,1579),(x+k+14,1559)],HATCH,1.8)
            else:self.rect((x,1558,x+38,1580),col,EDGE if col==PLAN else None,1.75)
            w(x+54,1579,label,23,SOFT,True,limit=180)
        m.im.close()
        m.focus_mask.close()

    def locator(self):
        t,w=self.t,self.text
        w(1818,259,t('02    场地索引','02    Site index'),28,INK,True)
        w(2400,258,t('圆圈标原位','Circle marks original'),21,SLATE,True,'r')
        index=_Map(self,True)
        self.im.paste(index.geometry(),_q(self.indexframe[:2]))
        index.im.close()
        index.focus_mask.close()
        self.rect(self.indexframe,None,LINE,1.1)
        w(1818,675,t('项目','Project')+'   '+self.source,22,SOFT,True,limit=326)
        w(2400,675,t('分区','Parcels')+f'    {len(self.rings)}',22,SOFT,True,'r')

    def controls(self):
        t,w=self.t,self.text
        w(1818,747,t('03    移位条件','03    Placement limits'),28,INK,True)
        self.line([(1818,773),(2400,773)],LINE,1.5)
        role=self.opt['role']
        roles={'peak':t('削峰','Peak reduction'),'volume':t('减量','Volume reduction'),
               'least_area':t('最小占地','Least area'),'balanced':t('平衡','Balanced'),
               'alternative':t('备选','Alternative')}
        whole=self.opt['area_m2']
        limit=self.doc.get('budget_m2')
        mm=f'{whole:,.2f}'+(f' / {limit:,.2f}'if limit is not None else '')+' m²'
        facts=[
            (t('方案目标','Objective'),roles.get(role,role)),
            (t('全案占地 / 上限','Total / limit') if limit is not None else t('全案占地','Total area'),mm),
            (t('本块花园单元','Garden units') if self.garden else t('本区设施面积','Parcel works'),
             str(self.part.get('units',0)) if self.garden else f"{self.row['area_m2']:,.2f} m²"),
            (t('退距要求','Setback'),_num(self.setback,5)+' m'),
            (t('原位最小净距','Original clearance'),
             f"{self.gap['before']:.3f} m" if self.gap else t('需校核','Check in app'))]
        for j,(label,value) in enumerate(facts):
            y=817+59*j
            w(1818,y,label,24,SOFT,False,limit=253)
            w(2400,y,value,26,self.col if j==4 else INK,True,'r',limit=305)
            self.line([(1818,y+17),(2400,y+17)],LINE,1.08)

    def use(self):
        t,w=self.t,self.text
        w(1818,1131,t('04    只移动顶层','04    Move the top layer only'),28,INK,True)
        self.rect((1818,1161,2400,1239),'#e5eee8')
        w(1841,1212,'FL_MOVE',31,SEA,True)
        ppm=_num(self.ppm,7) if self.ppm>=1.e-5 else f'{self.ppm:.5g}'
        w(2379,1210,'1 m = '+ppm+' px',25,SEA,True,'r',limit=327)
        res=_num(1/self.ppm,5) if self.ppm<1.e5 else f'{1/self.ppm:.4g}'
        for i,(line1,line2) in enumerate((
            (t('选中 FL_MOVE，用移动工具按整像素平移。','Select FL_MOVE. Move by whole pixels.'),
             t('向右为 +X，向上为 +Y。','Right is +X. Up is +Y.')+f'  1 px ≈ {res} m'),
            (t('保留两层与画布，不动底图。','Keep both layers, base and canvas intact.'),
             t('勿缩放、旋转、重绘、裁切或合并。','Do not resize, rotate, paint, crop or merge.')),
            (t('另存 PSD 副本，回到本方案读回。','Save a PSD copy. Reopen in this option.'),
             t('校核原分区、禁区、其他分块与净距。','Check parcel, exclusions, parts and gap.')))):
            y=1290+112*i
            self.dot(1837,y-9,17.5,None,TEAL,1.9)
            w(1837,y-2,str(i+1),20,TEAL,True,'m')
            w(1874,y,line1,23.5,INK,True,limit=525)
            w(1874,y+38,line2,23,SOFT,False,limit=525)

    def render(self):
        self.title()
        self.main()
        self.locator()
        self.controls()
        self.use()
        self.line([(78,1625),(2400,1625)],INK,2.25)
        self.text(78,1684,self.t('概念移位   /   在图框内平移。底图色带仅作提示，以米制几何校核为准。平移不产生新的水文评分，施工条件需现场复核。',
                  'Concept plan   /   Stay inside the frame. Check setbacks in metres after return. Translation does not change the hydrologic score. Verify site conditions.'),23,SOFT,False,limit=2089)
        self.text(2400,1684,'RGB   /   150 dpi',22,SOFT,True,'r')
        img=self.im.resize(SIZE,Image.Resampling.LANCZOS)
        self.im.close()
        return dict(base=img,shape=self.shape,ppm=self.ppm,origin=self.origin,frame=list(FRAME))


def draw(doc:dict,packet:dict,selected:str,zone:str,index:int,en:bool=False)->dict:
    """RGB 2480×1754 base, XY footprint in pixel space, px/m, pixel origin and edit frame."""
    return _Page(doc,packet,selected,zone,index,en).render()
