"""Coordinate-true site plan and focus parcel for a landscape jury sheet."""
import math
PINE='#0c4040';FADE='#526d67';JADE='#087c6d';RUST='#b8491e';BLUE='#3d7197';PAPER='#fbfaf5'
def _slices(poly,rate):
    # Intersections of a family of 45 degree lines with a simple polygon.
    pts=[(x+y,y)for x,y in poly]
    if len(pts)<3:return
    for k in range(math.ceil(min(x for x,y in pts)/rate),math.ceil(max(x for x,y in pts)/rate)):
        u=k*rate
        ys=sorted(y1+(u-x1)*(y2-y1)/(x2-x1)for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1])if min(x1,x2)<=u<max(x1,x2))
        for a,b in zip(ys[::2],ys[1::2]):
            if b-a>.05:yield [(u-a,a),(u-b,b)]
def _center(poly):
    x0,y0=poly[0];pts=[(x-x0,y-y0)for x,y in poly];xx=yy=d=0.
    for (x,y),(u,v)in zip(pts,pts[1:]+pts[:1]):
        c=x*v-y*u;xx+=c*(x+u);yy+=c*(y+v);d+=c
    if abs(d)<1e-12:return poly[0]
    return x0+xx/(3*d),y0+yy/(3*d)
def _step(m):
    u=10**math.floor(math.log10(m))
    return (5 if m>=5*u else 2 if m>=2*u else 1)*u
def view(sheet,plan,x,y,w,h,local=False):
    focus=plan['focus'];name=focus['zone']
    rings=plan['rings'] if not local else {name:plan['rings'][name]}
    bounds=[p for q in rings.values()for p in q]+list(focus['xy'])
    a,b=min(p[0]for p in bounds),max(p[0]for p in bounds)
    c,d=min(p[1]for p in bounds),max(p[1]for p in bounds)
    k=min((w-32)/max(b-a,.01),(h-46)/max(d-c,.01))
    def project(q):return [(x+w/2+(i-(a+b)*.5)*k,y+h/2-7-(j-(c+d)*.5)*k)for i,j in q]
    # Use interval marks from the actual XY units. No assumed north.
    m=_step(w*.29/k);pitch=max(.5,m*k/2)
    sheet.r(x,y,w,h,'#eef2e9',g=1)
    for n in range(1,math.ceil(w/pitch)):
        xx=x+n*pitch;sheet.line([(xx,y),(xx,y+h)],'#e2e9df',.66,g=2)
    for n in range(1,math.ceil(h/pitch)):
        yy=y+n*pitch;sheet.line([(x,yy),(x+w,yy)],'#e2e9df',.66,g=2)
    blocked=set(plan['protected'])
    for name_,poly in rings.items():
        xy=project(poly)
        color='#c0d8cb'if name_==name else('#e1dfe1'if name_ in blocked else '#daE6dc')
        sheet.poly(xy,color,'#95ac9e',.85,g=2)
        if name_ in blocked:
            for line in _slices(xy,6.4):sheet.line(line,'#988fa3',.95,g=2)
    active=project(rings[name])
    sheet.line(active+[active[0]],PINE,1.8,g=3)
    # Clip exclusions to the viewport, not to a fictional parcel boundary.
    for poly in plan['exclusions']:
        xy=project(poly)
        for index,limit,sign in [(0,x,1),(0,x+w,-1),(1,y,1),(1,y+h,-1)]:
            result=[]
            for u,v in zip(xy,xy[1:]+xy[:1]):
                i,j=(u[index]-limit)*sign>=0,(v[index]-limit)*sign>=0
                if i!=j:
                    t=(limit-u[index])/(v[index]-u[index])
                    result.append(tuple(a+(b-a)*t for a,b in zip(u,v)))
                if j:result.append(v)
            xy=result
        if len(xy)>=3:
            sheet.line(xy+[xy[0]],'#815480',1.25,g=3)
            for line in _slices(xy,6.4):sheet.line(line,'#95517d',1.15,g=3)
    for item in plan['blocks']:
        if local and item['zone']!=name:continue
        poly=project(item['xy']);color=JADE if item['method']=='rg' else RUST
        size=min(max(axis)-min(axis)for axis in zip(*poly))
        sheet.poly(poly,color,g=3)
        if size>=4:
            sheet.line(poly+[poly[0]],PAPER,.6,g=3)
        elif not local and not item['focus']:
            sheet.circle(*_center(poly),3.3,None,color,.75,g=3)
    cx,cy=_center(project(focus['xy']))
    if not local or sum(b['zone']==name for b in plan['blocks'])>1:
        sheet.circle(cx,cy,11,None,JADE,1.25,g=4)
        sheet.circle(cx,cy,14,None,PAPER,.95,g=4)
    sx,sy=x+13,y+h-11
    sheet.line([(sx,sy),(sx+k*m,sy)],PINE,2,g=4)
    for v in [0,.5,1]:sheet.line([(sx+k*m*v,sy-4),(sx+k*m*v,sy+1)],PINE,1,g=4)
    sheet.text(sx+k*m+7,sy+3,f'{m:g} m',12,PINE,True)
    xx=x+w-18;yy=y+h-18
    sheet.line([(xx,yy+8),(xx,yy-7)],PINE,1.3,g=4)
    sheet.poly([(xx-4,yy-1),(xx,yy-10),(xx+4,yy-1)],PINE,g=4)
    sheet.text(xx-11,yy+7,'+Y',12,PINE,True,'end')
    return k

def detail(sheet,plan,x,y,w,h):
    """Separate XY detail. Dimension lines are envelope extents, not edge lengths."""
    from section_plate import fmt
    t=sheet.t;label=sheet.put;poly=plan['focus']['xy']
    xs,ys=zip(*poly)
    dx=max(xs)-min(xs);dy=max(ys)-min(ys)
    sx,sy=_center(poly)
    k=min((w-64)/max(dx,.001),(h-116)/max(dy,.001))
    cx=x+.5*w;cy=y+.5*h+11
    p=[(cx+(i-.5*(min(xs)+max(xs)))*k,cy-(j-.5*(min(ys)+max(ys)))*k)for i,j in poly]
    sheet.r(x,y,w,h,'#e7efe6',g=1)
    label(x+15,y+28,t('分块放大','Enlarged footprint'),15,PINE,True)
    x1,x2=cx-dx*.5*k,cx+dx*.5*k
    y1,y2=cy-dy*.5*k,cy+dy*.5*k
    sheet.r(x1,y1,x2-x1,y2-y1,None,'#8fae9e',.9,g=3)
    sheet.poly(p,'#d0e6d5',JADE,2,g=3)
    for line in _slices(p,7.5):sheet.line(line,'#a2cab9',1,g=3)
    for a,b in p:
        sheet.circle(a,b,2.7,PAPER,JADE,1.25,g=4)
    for i in [x1,x2]:
        sheet.line([(i,y1-6),(i,y1-17)],PINE,1,g=4)
    sheet.line([(x1,y1-12),(x2,y1-12)],PINE,.86,g=4)
    label(cx,y1-19,'X  '+fmt(dx)+' m',12,PINE,True,'middle',w-36)
    for j in [y1,y2]:
        sheet.line([(x1-16,j),(x1-6,j)],PINE,1,g=4)
    sheet.line([(x1-11,y1),(x1-11,y2)],PINE,.86,g=4)
    label(cx,y2+26,'Y  '+fmt(dy)+' m',12,PINE,True,'middle',w-36)
    label(x+12,y+h+32,t('外包尺寸 / 分块形心','XY spans / centroid'),14,FADE,True,maxw=w-20)
    for n,v in enumerate((sx,sy)):
        label(x+12,y+h+60+n*24,('X  ' if n==0 else 'Y  ')+fmt(v)+' m',15,PINE,True,maxw=w-24)
    label(x+12,y+h+118,t('局部 XY，不是经纬度。','Local XY, not lat/lon.'),13,FADE,maxw=w-20)
