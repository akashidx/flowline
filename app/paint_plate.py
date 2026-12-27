"""A3 plan and accounting sheet for a registered paint mask. All map coordinates are metres."""
from __future__ import annotations
from collections import OrderedDict,defaultdict
from copy import copy
from pathlib import Path
import math

from change_plate import _Plate,_clean,_width,INK,FADE,GREEN,ORANGE,WHITE,RULE,PAPER,DPI
from plan_labels import _Index,_edges,_bounds,_pad,_cuts,_contains,_intrudes,_inner_boxes,_outer_boxes
from sheet import Sheet,pdf_book
from native_psd import save_editable_psd

SURFACE='#edf1e9'; GRID='#dae3da'; EDGE='#74988a'; FOCUS='#235996'
REGION='#d5e1d5'; TOUCHED='#add3bd'; WARM='#a33d1f'; BLUE='#e5edf9'
OVERVIEW=(54,257,994,730)
DETAIL=(1034,257,1624,518)


def _tone(level):
    return '#'+''.join(f'{round(a+(b-a)*level/255):02x}' for a,b in zip((255,219,149),(193,61,26)))


def _amount(q,dec=2):
    if not q:return '0'
    if q<.5*10**-dec:return '<'+str(10**(-dec))
    if q>=1.e9:return f'{q:.3g}'
    return f'{q:,.{dec}f}'


def _val(x):
    return f'{x:.5f}'.rstrip('0').rstrip('.') or '0'


class _WaitPage:
    """Keep the background on the current PDF page until the foreground is drawn."""
    def __init__(self,c):self.c=c
    def __getattr__(self,key):return getattr(self.c,key)
    def showPage(self):pass


class _Board(_Plate):
    def __init__(self,title):
        super().__init__(title)
        self.groups=OrderedDict(zip(('01 Paper','02 Reference grid','03 Parcel fills','04 Paint',
            '05 Boundaries','06 Accounting','07 Type'),self.groups.values()))
        self.r(0,0,0,0,None,g=4)
        self.ink=defaultdict(list)
        self.labels={}
        self.maps={}
        self.relief={}
        self.slope=None
        self.height_cards=[]

    def svg(self,only=None):
        xml=Sheet.svg(self,only)
        if only and only!='04 Paint':return xml
        i=xml.index('>',xml.index('<g id="layer04"'))+1
        j=xml.index('</g>',i)
        output=[]
        # One compound path per view, parcel and opacity. Never draw individual triangle strokes.
        for (view,idx,a),faces in self.ink.items():
            d=''.join('M'+'L'.join(_val(x)+' '+_val(y) for x,y in face)+'Z' for face in faces)
            output.append(f'<path id="mask-{view}-{idx}-{a}" fill="{_tone(a)}" fill-rule="nonzero" stroke="none" d="{d}"/>')
        return xml[:i]+''.join(output)+xml[j:]

    def pdf(self,c):
        from reportlab.lib.colors import HexColor
        layer=copy(self)
        layer.groups=OrderedDict(list(self.groups.items())[:3])
        Sheet.pdf(layer,_WaitPage(c))
        c.saveState()
        c.scale(72/25.4/4,72/25.4/4)
        for (_,__,a),faces in self.ink.items():
            path=c.beginPath()
            for face in faces:
                path.moveTo(face[0][0],1188-face[0][1])
                for x,y in face[1:]:path.lineTo(x,1188-y)
                path.close()
            c.setFillColor(HexColor(_tone(a)))
            c.drawPath(path,stroke=0,fill=1,fillMode=1)
        c.restoreState()
        layer.groups=OrderedDict(list(self.groups.items())[4:])
        Sheet.pdf(layer,c)


def _clip(poly,box):
    """Sutherland–Hodgman clipping, with no rescaling of either axis."""
    for axis,border,direction in ((0,box[0],1),(0,box[2],-1),(1,box[1],1),(1,box[3],-1)):
        if not poly:break
        start=poly[-1]
        ds=direction*(start[axis]-border)
        result=[]
        for end in poly:
            de=direction*(end[axis]-border)
            if ds*de<0:
                f=ds/(ds-de)
                v=start[1-axis]+f*(end[1-axis]-start[1-axis])
                result.append((v,border) if axis else (border,v))
            if de>=0:result.append(end)
            start=end;ds=de
        poly=result
    return poly


def _line(edge,rect):
    (x,y),(u,v)=edge
    lo,hi=0.,1.
    for v0,d,a,b in ((x,u-x,rect[0],rect[2]),(y,v-y,rect[1],rect[3])):
        if abs(d)<1.e-10:
            if not a<=v0<=b:return None
        else:
            t,j=(a-v0)/d,(b-v0)/d
            lo=max(lo,min(t,j));hi=min(hi,max(t,j))
            if lo>=hi:return None
    return [(x+f*(u-x),y+f*(v-y)) for f in (lo,hi)]


def _transform(ext,rect,inset):
    l,t,r,b=rect
    a,c,d,e=ext
    scale=min((r-l-2*inset)/max(1.e-8,d-a),(b-t-2*inset)/max(1.e-8,e-c))
    x0=(l+r)/2-(d+a)*scale/2
    y0=(t+b)/2+(e+c)*scale/2
    return (lambda x,y:(x*scale+x0,y0-y*scale)),scale,((l-x0)/scale,(y0-b)/scale,(r-x0)/scale,(y0-t)/scale)


def _step(value):
    d=10**math.floor(math.log10(value))
    return max(k*d for k in (1,2,5,10) if k*d<=value+1.e-10*d)


def _scale(p,x,y,scale):
    m=_step(127/scale)
    size=m*scale
    p.r(x,y-7,size,6,INK,g=6)
    p.r(x,y-7,size/2,6,GREEN,g=6)
    p.words(x+size+10,y+1,f'{m:g} m',14,INK,True,limit=87)


def _draw_map(p,plan,zones,view,rect,transform):
    xy,scale,b=transform
    x,y,r,t=rect
    p.maps[view]=dict(scale=scale,rect=rect,world=b)
    p.r(x,y,r-x,t-y,SURFACE,g=2)
    pitch=_step(144/scale)
    for axis in (0,1):
        lo=math.ceil(b[axis]/pitch);hi=math.floor(b[axis+2]/pitch)
        for i in range(lo,hi+1):
            if axis:
                level=xy(0,i*pitch)[1];pts=[(x,level),(r,level)]
            else:
                level=xy(i*pitch,0)[0];pts=[(level,y),(level,t)]
            p.line(pts,GRID,.9,2)
    covered={z['id'] for z in zones}
    polygons={}
    for k,ring in plan.items():
        pts=[xy(*pt[:2])for pt in ring]
        polygon=_clip(pts,rect) if view=='detail' else pts
        if len(polygon)<3:continue
        polygons[k]=polygon
        picked=k in covered
        p.poly(polygon,TOUCHED if picked else REGION,g=3)
        for edge in _edges(pts):
            segment=_line(edge,rect)
            if segment:
                p.line(segment,WHITE,3.6,5)
                p.line(segment,GREEN if picked else EDGE,1.55 if picked else .95,5)
    ink=_Index()
    for i,z in enumerate(zones,1):
        for piece in z['pieces']:
            ring=[xy(pt[0],pt[1])for pt in piece['xyz']]
            if view=='detail':ring=_clip(ring,rect)
            if len(ring)<3:continue
            p.ink[(view,i,piece['alpha'])].append(ring)
            if view=='main':ink.add(_bounds(ring),ring)
    p.r(x,y,r-x,t-y,None,RULE,1.1,5)
    return polygons,ink


def _label(p,polys,ink,frame,zones):
    busy=_Index();occupied=_Index()
    selected={z['id']for z in zones}
    safe=_pad(OVERVIEW,-5)
    for k,pts in polys.items():occupied.add(_bounds(pts),(k,pts))
    for a,b in _edges(frame):busy.add(_pad(_bounds((a,b)),3))
    def conflict(box,key=None):
        if next(busy.near(box),None):return True
        if any(_intrudes(mask,box)for _,mask in ink.near(box)):return True
        return any(owner!=key and _intrudes(ring,box) for _,(owner,ring) in occupied.near(box))
    def assign(k,box,size,dot=None,pin=None):
        x,y,r,b=box
        touched=k in selected
        if dot is not None:
            p.line([dot,pin],WHITE,4,5)
            p.line([dot,pin],INK,1.4,5)
            p.circle(*dot,3,INK,WHITE,.9,5)
            busy.add(_pad(_bounds((dot,pin)),3))
        if touched or dot is not None:p.r(x,y,r-x,b-y,INK if touched else WHITE,g=5)
        p.words((x+r)/2,(b+y)/2+size*.35,k,size,WHITE if touched else INK,True,'middle')
        p.labels[k]=dict(box=box,dot=dot)
        busy.add(_pad(box,2.5))
    pending=[]
    for k,pts in sorted(polys.items(),key=lambda v:(v[0]not in selected,v[0])):
        bounds=_bounds(pts)
        found=False
        for size in (17,14,12.5):
            tw=max(35,_width(k,size)+15)
            for box in _inner_boxes(pts,bounds,tw,size+9):
                guard=_pad(box,2)
                if not _contains(safe,guard) or conflict(guard,k):continue
                if any(_cuts(e,guard)for e in _edges(pts)):continue
                assign(k,box,size)
                found=True;break
            if found:break
        if not found:pending.append((k,pts,bounds))
    for k,pts,bounds in pending:
        for box,dot,pin in _outer_boxes(pts,bounds,max(37,_width(k,13)+14),23):
            if not _contains(safe,box) or conflict(_pad(box,1.2)):continue
            if conflict(_pad(_bounds((dot,pin)),3.5),k):continue
            assign(k,box,13,dot,pin)
            break
    return busy


def _finder(p,xy,b):
    x0,y0=xy(b[0],b[3]);x1,y1=xy(b[2],b[1])
    l,t,r,d=OVERVIEW
    x0=max(l+3,x0);y0=max(t+3,y0);x1=min(r-3,x1);y1=min(d-3,y1)
    frame=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    for (a,b),(c,e) in _edges(frame):
        length=math.hypot(c-a,e-b)
        if length<1:continue
        for i in range(0,int(length),12):
            u=i/length;v=min(1,(i+7)/length)
            seg=[(a+h*(c-a),b+h*(e-b))for h in (u,v)]
            p.line(seg,WHITE,3.5,5);p.line(seg,FOCUS,1.6,5)
    z=max(1,min(13,(x1-x0)/4,(y1-y0)/4))
    for x,y in frame:
        p.line([(x+(z if x==x0 else -z),y),(x,y),(x,y+(z if y==y0 else -z))],FOCUS,2.7,5)
    return frame


def _dimensions(p,local,xy):
    """Label XY extents only in the margin outside all stroke faces. No boundary smoothing."""
    u,v,r,b=local
    x0,y0=xy(u,b);x1,y1=xy(r,v)
    faces=[f for (view,_,__),items in p.ink.items() if view=='detail' for f in items]
    def frame(clear,lines,center,text):
        if not _contains(DETAIL,clear) or any(_intrudes(face,clear)for face in faces):return
        x,y=center
        width=_width(text,14)+14
        for edge in lines:
            p.line(edge,WHITE,3.2,5)
            p.line(edge,INK,1.1,5)
        p.r(x-width/2,y-10,width,20,WHITE,g=5)
        p.words(x,y+5,text,14,INK,True,'middle')
    text='ΔX  '+_amount(r-u)+' m'
    cx=(x0+x1)/2
    cy=y0-15
    if x1-x0>_width(text,14)+39:
        frame((x0-2,cy-11,x1+2,cy+11),[[(x0,cy),(x1,cy)],[(x0,cy-5),(x0,cy+9)],[(x1,cy-5),(x1,cy+9)]],(cx,cy),text)
    text='ΔY  '+_amount(b-v)+' m'
    dx=x0-15
    cy=(y0+y1)/2
    width=_width(text,14)+14
    if y1-y0>45:
        frame((dx-width-8,y0-1,dx+10,y1+1),[[(dx,y0),(dx,y1)],[(dx-5,y0),(dx+9,y0)],[(dx-5,y1),(dx+9,y1)]],(dx-width/2-6,cy),text)



def _mix(c,d,f):
    f=max(0.,min(1.,f))
    return '#'+''.join(f'{round(int(c[i:i+2],16)*(1-f)+int(d[i:i+2],16)*f):02x}'for i in (1,3,5))


def _cross(u,v,w):
    return (v[0]-u[0])*(w[1]-u[1])-(v[1]-u[1])*(w[0]-u[0])


def _piece_interval(segment,polygon):
    """Parametric interval in a convex polygon. Accept either winding."""
    a,b=segment
    sign=1 if math.fsum(_cross(polygon[0],u,v)for u,v in _edges(polygon))>=0 else -1
    lo=0.;hi=1.
    for u,v in _edges(polygon):
        s=sign*_cross(u,v,a);t=sign*_cross(u,v,b)
        if s<0 and t<0:return
        if s<0:lo=max(lo,s/(s-t))
        if t<0:hi=min(hi,s/(s-t))
        if hi<=lo:return
    return lo,hi


def _lerp(a,b,f):
    return tuple(u+f*(v-u) for u,v in zip(a,b))


def _pieces(edge,index):
    intervals=[]
    for _,(polygon,alpha)in index.near(_bounds(edge)):
        part=_piece_interval(edge,polygon)
        if part:intervals.append((*part,alpha))
    combined=[]
    for s,t,level in sorted(intervals):
        if combined and level==combined[-1][2] and s<=combined[-1][1]+1.e-6:
            combined[-1][1]=max(t,combined[-1][1])
        else:combined.append([s,t,level])
    return [([_lerp(*edge,s),_lerp(*edge,t)],a)for s,t,a in combined]


def _relief(p,terrain,view,transform,selected):
    """Render piecewise planar TIN faces. The separate 04 Paint group stays unchanged."""
    if not terrain:return
    detailed=view=='detail'
    box=DETAIL if detailed else OVERVIEW
    xy,scale,_=transform
    levels=[v[2]for z in terrain.values()for v in z['vertices']]
    if not levels:return
    low=min(levels);high=max(levels)
    if high-low<1.e-8:return
    ci=_step((high-low)/25)/(2 if detailed else 1)
    masks=_Index()
    for (key,_,alpha),shapes in p.ink.items():
        if key==view:
            for f in shapes:masks.add(_bounds(f),(f,alpha))
    candidates=[]
    lines=[]
    slopes=[]
    for k,z in terrain.items():
        points=z['vertices']
        for face in z['faces']:
            a,b,c=[points[i]for i in face]
            den=_cross(a,b,c)
            if abs(den)<1.e-9:continue
            tri=[xy(*v[:2])for v in (a,b,c)]
            polygon=_clip(tri,box)
            if len(polygon)<3:continue
            gx=((b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]))/den
            gy=((b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2]))/den
            gradient=math.hypot(gx,gy)
            # Northwest illumination, with display-only exaggeration to resolve gentle grades.
            illumination=(.74+9*(gx-gy))/math.sqrt(1+324*gradient*gradient)
            zmean=sum(v[2]for v in (a,b,c))/3
            f=(zmean-low)/(high-low)
            if k in selected:base=_mix('#70ac99','#cbe6c2',f)
            else:base=_mix('#98b7a4','#e4ecd1',f)
            colour=_mix(base,'#21554c'if illumination<.74 else '#ffffe6',min(.24,abs(illumination-.74)*.63))
            p.poly(polygon,colour,g=3)
            # Each contour endpoint is interpolated on an actual TIN edge.
            if gradient<1.e-10:continue
            zlo=min(a[2],b[2],c[2]);zhi=max(a[2],b[2],c[2])
            for tick in range(math.ceil(zlo/ci),math.ceil(zhi/ci)):
                elev=tick*ci
                hit=[]
                for u,v in ((a,b),(b,c),(c,a)):
                    if (u[2]<=elev)!=(v[2]<=elev):
                        q=_lerp(u,v,(elev-u[2])/(v[2]-u[2]))
                        hit.append(xy(q[0],q[1]))
                if len(hit)!=2:continue
                segment=_line(hit,box)
                if not segment or math.dist(*segment)<.1:continue
                major=tick%5==0
                lines.append((segment,major))
                if major and math.dist(*segment)>42:candidates.append((elev,segment,k))
            if detailed and k==p.detail:
                dx,dy=-gx/gradient,gy/gradient
                # Choose the longest visible downslope transect inside one planar face and the mask.
                for j in range(1,10):
                    for i in range(1,11-j):
                        pos0=_lerp(tri[0],tri[1],j/11)
                        cx,cy=_lerp(pos0,tri[2],i/(11-j))
                        edge=[(cx-1400*dx,cy-1400*dy),(cx+1400*dx,cy+1400*dy)]
                        part=_piece_interval(edge,polygon)
                        if not part:continue
                        span=[_lerp(*edge,f)for f in part]
                        for sub,alpha in _pieces(span,masks):
                            if math.dist(*sub)>95:
                                slopes.append((math.dist(*sub),sub,gradient,k,a,gx,gy))
    for segment,major in lines:
        p.line(segment,'#679180' if major else '#96b59d',1.02 if major else .53,g=3)
        for portion,alpha in _pieces(segment,masks):
            p.line(portion,_mix(_tone(alpha),'#fff8e8',.45 if major else .22),1.10 if major else .58,g=5)
    p.relief[view]=dict(candidates=candidates,index=masks,interval=ci,lines=len(lines))
    if not slopes:return
    _,span,gradient,k,origin,gx,gy=max(slopes,key=lambda item:item[0])
    a,b=(_lerp(*span,f)for f in (.17,.83))
    length=math.dist(a,b)
    ux=(b[0]-a[0])/length;uy=(b[1]-a[1])/length
    p.line([a,b],INK,4.4,5);p.line([a,b],WHITE,2.35,5)
    p.circle(*a,4.8,INK,WHITE,1.6,5)
    p.poly([(b[0]+3*ux,b[1]+3*uy),(b[0]-10*ux-6*uy,b[1]-10*uy+6*ux),
            (b[0]-10*ux+6*uy,b[1]-10*uy-6*ux)],WHITE,INK,1.2,5)
    z0=origin[2]
    x0,y0=xy(origin[0],origin[1])
    heights=[z0+((x-x0)*gx-(y-y0)*gy)/scale for x,y in (a,b)]
    p.slope=dict(edge=(a,b),percent=gradient*100,heights=heights,zone=k)
    for (x,y),z,f in zip((a,b),heights,(1,-1)):
        name=f'{z:.2f} m'
        size=_width(name,13)+12
        tx=x-ux*f*(size*.5+11);ty=y-uy*f*19
        bounds=(tx-size/2,ty-11,tx+size/2,ty+11)
        if not _contains(_pad(DETAIL,-2),bounds):continue
        p.r(tx-size/2,ty-11,size,22,INK,g=6)
        p.words(tx,ty+4.5,name,13,WHITE,True,'middle')
        p.height_cards.append(bounds)


def _height_names(p,view,polys,busy):
    if view not in p.relief:return
    data=p.relief[view];detail=view=='detail'
    count=0
    levels=set()
    labelled=set()
    positions=[]
    for z,edge,k in sorted(data['candidates'],key=lambda obj:-math.dist(*obj[1])):
        if k in labelled and not detail or z in levels:continue
        text=f'{z:.4f}'.rstrip('0').rstrip('.')+' m'
        half=(_width(text,12.5)+8)/2
        for f in (.5,.33,.67,.18,.82):
            x,y=_lerp(*edge,f)
            box=(x-half,y-9,x+half,y+9)
            guard=_pad(box,3)
            if not _contains(_pad(DETAIL if detail else OVERVIEW,-4),guard):continue
            if next(busy.near(guard),None):continue
            if any(_cuts(e,guard) for e in _edges(polys[k])):continue
            if any(_intrudes(ring,guard)for _,(ring,_)in data['index'].near(guard)):continue
            if any(math.dist((x,y),other)<(74 if detail else 140)for other in positions):continue
            p.r(*box[:2],2*half,18,'#eef2e5',g=6)
            p.words(x,y+4,text,12.5,'#436859',True,'middle')
            busy.add(_pad(box,8));count+=1;labelled.add(k);levels.add(z);positions.append((x,y))
            break
        if count>=(3 if detail else 6):break
    data['named']=count


def _map(p,plan,zones,focus,t,terrain):
    w=p.words
    ext=_bounds([pt[:2] for pts in plan.values() for pt in pts])
    local=_bounds([pt[:2]for piece in focus['pieces']for pt in piece['xyz']])
    main=_transform(ext,OVERVIEW,19)
    zoom=_transform(local,DETAIL,29)
    polygons,ink=_draw_map(p,plan,zones,'main',OVERVIEW,main)
    details,_=_draw_map(p,plan,zones,'detail',DETAIL,zoom)
    selected={z['id'] for z in zones}
    _relief(p,terrain,'main',main,selected)
    _relief(p,terrain,'detail',zoom,selected)
    _dimensions(p,local,zoom[0])
    frame=_finder(p,main[0],zoom[2])
    blocked=_label(p,polygons,ink,frame,zones)
    _height_names(p,'main',polygons,blocked)
    if 'detail' in p.relief:
        blocked=_Index()
        a,b=zoom[0](local[0],local[3]);r,d=zoom[0](local[2],local[1])
        blocked.add((a-4,b-28,r+4,b-2));blocked.add((a-138,b-1,a-4,d+1))
        for box in p.height_cards:blocked.add(box)
        _height_names(p,'detail',details,blocked)
    w(54,236,'01',16,ORANGE,True)
    w(91,236,t('笔触与汇水分区','Paint and catchments'),21,INK,True,limit=405)
    if 'main' in p.relief:
        ci=p.relief['main']['interval']
        w(467,236,t('等高距 ','Contours ')+f'{ci:g} m',14,FADE,True,'end',128)
    if len(p.labels)<len(plan):
        w(721,236,t('已标区名 ','Labels shown ')+f'{len(p.labels)} / {len(plan)}',14,FADE,False,'end',220)
    p.r(764,221,22,14,None,FOCUS,1.9,g=6)
    w(801,236,t('局部范围','Detail extent'),15,FOCUS,True,limit=152)
    w(991,236,'+Y ↑',15,INK,True,'end',52)
    w(1034,236,'02',16,ORANGE,True)
    w(1072,236,t('笔触详图','Paint detail')+'   /   '+focus['id'],21,INK,True,limit=270 if p.relief else 422)
    if 'detail' in p.relief:
        ci=p.relief['detail']['interval']
        w(1492,236,t('等高距 ','Contours ')+f'{ci:g} m',14,FADE,True,'end',133)
    ratio=zoom[1]/main[1]
    w(1623,236,f'×{ratio:.2f}',18,FOCUS,True,'end',118)
    _scale(p,58,773,main[1])
    _scale(p,1037,549,zoom[1])
    levels={s['alpha']for s in focus['pieces']}
    pct=100*focus['weighted_m2']/focus['area_m2'] if focus['area_m2'] else 0.
    note=t('平均不透明度','Mean opacity')+f'   {pct:.2f}%'
    if len(levels)==1:note+=f'   ({next(iter(levels))} / 255)'
    if p.slope:
        w(1221,549,t('局部坡降 ','Slope ')+f"{p.slope['percent']:.2f}%",15,INK,True,limit=133)
    w(1622,549,note,15,FADE,True,'end',254 if p.slope else 357)
    p.r(282,758,24,16,REGION,EDGE,1,g=6)
    w(318,772,t('其他地块','Other zones'),15,INK,True,limit=123)
    p.r(464,758,24,16,TOUCHED,GREEN,1,g=6)
    w(500,772,t('涉及地块','Painted zones'),15,INK,True,limit=148)
    for j in range(12):p.r(669+9*j,758,9.3,16,_tone(1+round(j*254/11)),g=6)
    w(793,772,t('笔触不透明度  低 → 高','Opacity   low → high'),15,INK,True,limit=203)


def _account(p,z,t):
    w=p.words
    p.line([(1034,575),(1624,575)],INK,1.2,6)
    w(1034,609,t('扣除现有设施','Deduct existing LID')+'   /   '+z['id'],19,INK,True,limit=470)
    w(1623,609,'m²',17,FADE,True,'end')
    for x,name,key in [(1035,t('模型分区面积','Model area'),'zone_m2'),
                       (1268,t('设施占地','LID area'),'lid_m2'),
                       (1457,t('非设施基数','Non-LID area'),'nonlid_m2')]:
        w(x,651,name,15,FADE,False,limit=155)
        w(x,690,_amount(z[key]),26,GREEN if key=='nonlid_m2' else INK,True,limit=167)
    w(1234,687,'−',23,FADE,True,'middle')
    w(1420,687,'=',22,FADE,True,'middle')
    p.r(1034,715,591,65,BLUE,g=6)
    w(1048,755,t('投影面积','Projected'),15,FOCUS,True,limit=104)
    w(1160,756,_amount(z['area_m2']),21,FOCUS,True,limit=126)
    w(1310,755,'→',20,FOCUS,True,'middle')
    w(1341,755,t('按不透明度加权','Opacity-weighted'),15,FOCUS,True,limit=139)
    w(1612,756,_amount(z['weighted_m2']),21,FOCUS,True,'end',125)


def _ledger(p,zones,visible,payload,t,count):
    w=p.words
    p.line([(54,805),(1624,805)],INK,1.5,6)
    w(54,840,'03',16,ORANGE,True)
    w(91,840,t('分区减铺核算','Depaving by catchment'),21,INK,True,limit=432)
    assumption=payload['assumption']
    method=t('均匀分布','Uniform')if assumption=='uniform'else t('定向减铺','Targeted')
    w(1624,839,method+'    /    '+t('转换强度 ','Conversion ')+f"{payload['strength']*100:g}%"+t('     ·     面积单位 m²','     ·     Areas in m²'),16,INK,True,'end',863)
    p.r(54,857,1570,44,INK,g=6)
    w(71,886,t('分区','Zone'),15,WHITE,True)
    cols=[(454,t('水平投影','Projected'),'area_m2'),(618,t('加权投影','Weighted'),'weighted_m2'),
          (763,t('覆盖率','Coverage'),'coverage_pct'),(935,t('模型折算','Model cover'),'model_paint_m2'),
          (1076,t('设施占地','LID area'),'lid_m2'),(1244,t('非设施基数','Non-LID area'),'nonlid_m2'),
          (1453,t('不透水率变化','Impervious cover'),'pct'),(1606,t('等效减铺','Net removal'),'removed_m2')]
    for x,txt,_ in cols:w(x,886,txt,15,WHITE,True,'end',143)
    for i,z in enumerate(visible):
        y=931+i*44
        p.line([(54,y+14),(1624,y+14)],RULE,.9,6)
        w(71,y,z['id'],18,INK,True,limit=210)
        for x,_,key in cols:
            if key=='pct':s=f"{z['before']:.2f}% → {z['after']:.2f}%"
            elif key=='coverage_pct':s=f"{z[key]:.2f}%"
            else:s=_amount(z[key])
            w(x,y,s,17 if key!='pct' else 16,GREEN if key=='removed_m2' else INK,key=='removed_m2','end',188 if key=='pct' else 134)
    p.r(54,1036,1570,52,'#e3ece3',g=6)
    w(71,1069,t('全部涉及分区','All painted zones')+'   /   '+str(len(zones)),16,INK,True,limit=219)
    for x,_,key in cols:
        if key not in ('pct','coverage_pct'):
            val=math.fsum(z[key]for z in zones)
            w(x,1069,_amount(val),18,GREEN if key=='removed_m2' else INK,True,'end',138)
    rule=t('均匀分布按扣除设施后的不透水面积 × 覆盖率 × 强度计算。','Uniform removal uses non-LID impervious area × coverage × conversion.') if assumption=='uniform' else t('定向减铺按模型折算面积 × 强度计算。','Targeted removal uses model cover × conversion.')
    w(54,1119,rule+t('等效减铺不超过可用的不透水面积。',' Removal is capped at available impervious area.'),15,INK,True,limit=1348)
    outside=payload.get('totals',{}).get('outside_fraction')
    if outside is not None:w(1623,1119,t('界外未计 ','Excluded ')+f'{100*outside:.2f}%',15,ORANGE,True,'end',204)
    p.line([(54,1137),(1624,1137)],INK,1,6)
    if p.relief:
        text=t('等高线和坡降来自场地模型。投影沿 XY 平面量取，加权投影计入不透明度，模型折算采用分区面积参数。施工前须核对铺装和设施位置。','Contours and grades use model terrain. XY areas weighted by opacity are scaled to model areas. Verify paving and facilities on site.')
    else:
        text=t('投影沿模型 XY 平面量取。加权投影计入不透明度，模型折算采用分区面积参数。施工前须核对真实铺装和设施位置。','Projected area follows the XY footprint. Weighted area accounts for opacity. Model cover uses the model area. Verify on site.')
    w(54,1168,text,14,FADE,False,limit=1220)
    w(1624,1168,'PSD   /   '+str(payload.get('digest',''))[:12],14,INK,True,'end',342)


def _sheet(payload,j=0,lang='zh'):
    name=lambda a,b:a if lang=='zh' else b
    zones=payload['zones'];plan=payload['plan']
    count=(len(zones)+2)//3
    visible=zones[3*j:3*j+3]
    focus=max(visible,key=lambda z:(z['area_m2']-z['weighted_m2'],z['removed_m2']))
    title=name('从笔触到减铺面积','From paint to depaving')
    p=_Board(title);w=p.words
    p.r(0,0,14,1188,INK,g=6);p.r(0,0,14,198,ORANGE,g=6)
    w(54,44,'F L O W L I N E',14,INK,True)
    p.line([(187,31),(187,46)],RULE,1.4,6)
    w(206,44,'SITE DESIGN   /   SURFACE CHANGE',14,INK,True)
    w(1624,44,str(payload.get('page',''))+'    /    '+str(payload.get('source',''))+f'     ·     A3     /     {j+1:02} – {count:02}',15,INK,True,'end',886)
    p.line([(54,63),(1624,63)],INK,1.4,6)
    w(51,132,title,55,INK,True,limit=778)
    w(55,173,name('将图层 FL_DESEAL 的笔触投回场地，按汇水区核算不透水面积变化。','FL_DESEAL mapped back to the site and measured by catchment.'),17,FADE,False,limit=784)
    for x,text,k,c in [(884,name('笔触水平投影','Paint footprint'),'area_m2',ORANGE),
                       (1269,name('模型等效减铺','Modelled removal'),'removed_m2',GREEN)]:
        w(x,105,text+'   /   m²',17,INK,True,limit=340)
        w(x-3,166,_amount(math.fsum(z[k]for z in zones)),46,c,True,limit=349)
    p.line([(54,198),(1624,198)],INK,1.4,6)
    p.detail=focus['id']
    _map(p,plan,zones,focus,name,payload.get('terrain'))
    _account(p,focus,name)
    _ledger(p,zones,visible,payload,name,count)
    p.detail=focus['id']
    return p


def render(payload,dest,lang='zh'):
    """Write the plan, detail and area ledger, with three painted zones per page."""
    if payload.get('schema')!='Flowline.paint/1' or payload.get('units')!='m' or not payload.get('plan') or not payload.get('zones'):
        raise ValueError('需要已配准的米制场地图形 / Registered metric paint geometry required')
    if payload.get('assumption')not in ('uniform','targeted'):raise ValueError('Unknown paint assumption / 未知折算方式')
    for z in payload['zones']:
        if z['id'] not in payload['plan'] or not z['pieces']:raise ValueError('缺少对应地块或笔触 / Missing parcel or paint')
    lang='en' if str(lang).lower().startswith('en')else 'zh'
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    paths=[]
    count=(len(payload['zones'])+2)//3
    for j in range(count):
        p=_sheet(payload,j,lang)
        stub='Flowline-Paint-'+lang.upper()+('' if count==1 else f'-{j+1:02}')
        files={ext:dest/(stub+'.'+ext) for ext in ('svg','pdf','png','psd')}
        files['svg'].write_text(p.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
        pdf_book(files['pdf'],[p])
        p.pixels(DPI).convert('RGB').save(files['png'],dpi=(DPI,DPI),compress_level=5)
        save_editable_psd(files['psd'],p,DPI)
        paths.extend(f.name for f in files.values())
    return paths

