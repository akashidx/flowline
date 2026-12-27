"""Terrain / XY revision plates. All coordinates are source metres, never screen-space measurements."""
from collections import OrderedDict
from pathlib import Path
import math, json, csv
from sheet import Sheet,pdf_book
from native_psd import save_editable_psd
from pair_export import cell

ink='#103941';light='#fbfaf4';sub='#476463';green='#006654';mint='#d4e99d'
oldc='#af421e';orange='#ee672b';gold='#f9d45e';line='#c1d0c8';grey='#e7eae2';white='#ffffff'
scale=['#99c8c0','#abd3c5','#bddac8','#cadfcb','#d8e4cc','#e3e7cc','#edebd2','#f1e9ce','#f2e4c1','#f1dbaa']

def fit(pts,rect):
    x,y,w,h=rect
    p=list(pts)
    xmin,xmax=min(t[0] for t in p),max(t[0] for t in p)
    ymin,ymax=min(t[1] for t in p),max(t[1] for t in p)
    k=min(w/max(.00001,xmax-xmin),h/max(.00001,ymax-ymin))
    return lambda u:(x+w/2+(u[0]-(xmin+xmax)/2)*k,y+h/2-(u[1]-(ymin+ymax)/2)*k),k

def edges(q):return zip(q,q[1:]+q[:1])
def lerp(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def arrow(s,a,b,c,w=2,h=10,g=5):
    L=math.dist(a,b)
    if L<2:return
    h=min(h,L*.46);u=(b[0]-a[0])/L;v=(b[1]-a[1])/L
    p=b[0]-h*u,b[1]-h*v
    s.line([a,p],c,w,g)
    s.poly([b,(p[0]+v*h*.42,p[1]-u*h*.42),(p[0]-v*h*.42,p[1]+u*h*.42)],c,g=g)
def dash(s,a,b,c,w,period=12,g=5):
    L=math.dist(a,b)
    if L<.01:return
    for i in range(math.ceil(L/period)):
        s.line([lerp(a,b,i*period/L),lerp(a,b,min(1,(i+.57)*period/L))],c,w,g)

def threshold(poly,z,above):
    out=[]
    for p,q in edges(poly):
        a=(p[2]>=z)==above;b=(q[2]>=z)==above
        if a:out.append(p)
        if a!=b:out.append(lerp(p,q,(z-p[2])/(q[2]-p[2])))
    return out

def bands(triangles,z0,z1):
    """Intersect a TIN with common Z planes. Do not attribute a band to a gap."""
    step=(z1-z0)/len(scale)
    for tri in triangles:
        if step<1e-8:
            yield tri,scale[5]
            continue
        lo,hi=min(x[2]for x in tri),max(x[2]for x in tri)
        for i,color in enumerate(scale):
            if hi<z0+i*step or lo>=z0+(i+1)*step and i<len(scale)-1:continue
            pts=threshold(tri,z0+i*step,True) if i else tri
            if i<len(scale)-1:pts=threshold(pts,z0+(i+1)*step,False)
            if len(pts)>=3:yield pts,color

def zone_clip(p,q,box):
    t0,t1=0.,1.
    for i in (0,1):
        d=q[i]-p[i]
        if abs(d)<1e-10:
            if not box[i]<=p[i]<=box[i+2]:return
            continue
        a=(box[i]-p[i])/d;b=(box[i+2]-p[i])/d
        t0=max(t0,min(a,b));t1=min(t1,max(a,b))
        if t0>t1:return
    return lerp(p,q,t0),lerp(p,q,t1)

def draw_plan(s,d,proof,t,levels):
    box=d['box'];sec=d['section'];x,y,w,h=55,204,905,516
    fn,k=fit([box[:2],box[2:]],(x+193,y+30,w-225,h-60))
    s.r(x,y,w,h,'#f1f2eb',g=1)
    for poly,c in levels:s.poly(list(map(fn,poly)),c,c,.65,g=2)
    for contour in d['contours']:
        s.line(list(map(fn,contour['xy'])),'#8ca694',.95,3)
    for name,pts in proof['map']['rings'].items():
        for p,q in edges(pts):
            seg=zone_clip(p,q,box)
            if seg:s.line(list(map(fn,seg)),'#456e65' if name==d['id'] else '#9aae9d',1.9 if name==d['id'] else .9,3)
    for pts in proof['map']['exclusions']:
        for p,q in edges(pts):
            seg=zone_clip(p,q,box)
            if seg:s.line(list(map(fn,seg)),'#854b33',2.3,3)
    # Grid always references global project X/Y rather than inventing a compass orientation.
    grid=10**math.floor(math.log10(115/k))
    step=next(n*grid for n in (10,5,2,1) if n*grid*k<=115)
    for i in range(math.ceil(box[0]/step),math.floor(box[2]/step)+1):
        for j in range(math.ceil(box[1]/step),math.floor(box[3]/step)+1):
            u,v=fn((i*step,j*step));s.line([(u-2,v),(u+2,v)],'#879f8f',.8,3);s.line([(u,v-2),(u,v+2)],'#879f8f',.8,3)
    new=list(map(fn,d['new']['xy']));old=list(map(fn,d['old']['xy']))
    s.poly(new,'#36947c',white,6,4)
    s.poly(new,None,green,3,4)
    if not d.get('single'):
        for a,b in edges(old):
            dash(s,a,b,light,6,15,4);dash(s,a,b,oldc,3,15,4)
    near=d['new']['nearest'];a,b=fn(near['a']),fn(near['b'])
    if near.get('edge'):
        edge=zone_clip(*near['edge'],box)
        if edge:s.line(list(map(fn,edge)),ink,3.3,4)
    s.line([a,b],white,5.5,4);s.line([a,b],ink,1.8,4)
    for p in (a,b):s.circle(*p,4,white,ink,2,4)
    # A and B labels sit on the same baseline as the longitudinal plot below.
    l,r=fn(sec['a']),fn(sec['b'])
    s.line([l,r],white,3.9,5);dash(s,l,r,ink,1.45,10)
    for z,(u,v) in zip('AB',(l,r)):
        s.circle(u,v,14,ink,white,1.5,g=5)
        s.text(u,v+5,z,15,white,True,'middle')
    c0,c1=fn(d['old']['center']),fn(d['new']['center'])
    if math.dist(c0,c1)>12:
        arrow(s,c0,c1,white,7,20);arrow(s,c0,c1,orange,3.8,17)
        s.circle(*c0,5,oldc,white,2,g=5)
    else:s.circle(*c1,6,green,white,2,g=5)
    # Choose a clear position on the horizontal distance leader, never over the transect.
    label=f"{d['new']['clearance_m']:.2f} m"
    pad=max(42,len(label)*4.8)
    reserved=[]
    for frac in (.55,.38,.73,.22,.87):
        u,v=lerp(a,b,frac)
        if not(x+pad+6<u<x+w-pad-6 and y+16<v<y+h-16):continue
        rr=[u-pad-3,v-17,u+pad+3,v+17]
        if any(zone_clip(p,q,rr) for p,q in [*edges(new),*edges(old),(l,r)]):continue
        if min(math.dist((u,v),j) for j in (a,b))<pad:continue
        s.r(u-pad,v-13,2*pad,26,ink,g=5);s.text(u,v+5,label,15,white,True,'middle')
        reserved.append(rr)
        break
    if d.get('spots') and d['new']['max_z']-d['new']['min_z']>.001:
        for point in d['spots']:
            start=fn(point)
            cx,cy=start
            side=1 if cx>=c1[0] else -1
            label=f"Z {point[2]:.3f} m";pad=max(57,len(label)*4.75)
            for sense in (side,-side):
                for rise in (-28,28,0,-64,64):
                    u,v=cx+sense*(pad+48),cy+rise
                    rect=(u-pad-4,v-17,u+pad+4,v+17)
                    if rect[0]<x+158 or rect[2]>x+w-6 or rect[1]<y+8 or rect[3]>y+h-8:continue
                    if any(zone_clip(p,q,rect) for p,q in [*edges(new),(l,r),(a,b)]):continue
                    if any(not (rect[0]>rx or rect[1]>ry or rect[2]<lx or rect[3]<ly) for lx,ly,rx,ry in reserved):continue
                    end=(u-sense*pad,v)
                    s.line([start,end],white,4,5);s.line([start,end],green,1.2,5)
                    s.r(u-pad,v-13,2*pad,26,white,green,1,5)
                    s.circle(*start,4,green,white,1.8,5)
                    s.text(u,v+5,label,15,green,True,'middle')
                    reserved.append(rect);break
                else:continue
                break
    # Fixed margin locates the detail in the entire project. Never assume world north.
    rings=proof['map']['rings']
    view,small=fit([p for ring in rings.values()for p in ring],(x+14,y+56,123,108))
    s.r(x,y,151,h,'#e4eae1',g=2)
    s.text(x+15,y+31,t('场地索引','Key plan'),15,ink,True)
    for key,ring in rings.items():
        active=key==d['id']
        s.poly(list(map(view,ring)),green if active else '#b9ccc0',light,1.1,3)
    u,v=view(d['new']['center'])
    s.circle(u,v,4,orange,white,1.6,5)
    s.text(x+15,y+194,d['id'],20,green,True,limit=126)
    s.line([(x+14,y+215),(x+136,y+215)],'#a4b8aa',1.1)
    s.text(x+15,y+245,t('本块占地','Footprint'),14,sub)
    s.text(x+15,y+272,f"{d['new']['area_m2']:,.2f} m²",16,ink,True,limit=127)
    if d['units']:
        s.text(x+15,y+313,t('设施单元','Units'),14,sub)
        s.text(x+15,y+340,str(d['units']),18,ink,True)
    s.text(x+15,y+381,t('局部三角片','Local facets'),14,sub)
    s.text(x+15,y+408,str(len(d['triangles'])),18,ink,True)
    # Keep the scale and orientation outside the terrain.
    arrow(s,(x+21,y+h-17),(x+21,y+h-55),ink,1.9,10)
    s.text(x+21,y+h-62,'+Y',14,ink,True,'middle')
    arrow(s,(x+21,y+h-17),(x+78,y+h-17),ink,1.9,10)
    s.text(x+86,y+h-12,'+X',14,ink,True)
    sx=58;sy=755
    s.line([(sx,sy-7),(sx,sy),(sx+step*k,sy),(sx+step*k,sy-7)],ink,2.3)
    s.text(sx+step*k+12,sy+4,f'{step:g} m',15,ink,True)
    z0,z1=d['min_z'],d['max_z']
    s.text(379,sy+4,f'{z0:.2f}',15,ink,False,'end')
    for i,c in enumerate(scale):s.r(391+20*i,sy-10,20.2,13,c,g=2)
    s.text(603,sy+4,f'{z1:.2f} m',15,ink)
    s.text(960,sy+4,t('等高距  ','Interval  ')+f"{d['interval_m']:g} m" if d['contours'] else t('无等高线','No contours'),15,sub,False,'end')

    return [fn(sec['a']),fn(sec['b'])]

def draw_axon(s,d,parts,levels,t):
    x,y,w,h=1003,198,621,250
    box=d['box'];z0=d['min_z'];z1=d['max_z']
    size=max(box[2]-box[0],box[3]-box[1])
    # Use the same transform for every surface, outline and vertical cut face.
    cap=.19*size/max(.000001,z1-z0)
    gain=max(1,min(20,math.floor(cap)))
    floor=z0-.041*size/gain
    co=math.cos(.54);si=math.sin(.54)
    def uv(p):
        return (p[0]*co-p[1]*si,(p[0]*si+p[1]*co)*.50+(p[2]-z0)*gain*.8660254)
    def under(p):return p[0],p[1],floor
    pts=[p for tri in d['triangles']for p in tri]
    xy,k=fit([uv(p)for p in pts]+[uv(under(p))for p in pts],(x+3,y+8,w-6,h-27))
    def ax(p):return xy(uv(p))
    outline={}
    for tri in d['triangles']:
        for a,b in edges(tri):
            key=tuple(sorted(tuple(round(c,5)for c in p)for p in (a,b)))
            if key in outline:del outline[key]
            else:outline[key]=[a,b]
    for a,b in sorted(outline.values(),key=lambda q:-sum(si*p[0]+co*p[1]for p in q)):
        color='#799e8d' if abs(b[0]-a[0])>abs(b[1]-a[1])else '#456c62'
        s.poly([ax(p) for p in [a,b,under(b),under(a)]],color,color,1,g=2)
    for poly,c in sorted(levels,key=lambda q:-sum(si*p[0]+co*p[1]for p in q[0])/len(q[0])):
        s.poly(list(map(ax,poly)),c,c,.75,g=3)
    for contour in d['contours']:
        s.line([ax((p[0],p[1],contour['z']))for p in contour['xy']],'#87a793',.93,3)
    orig,new=parts
    for piece in new['pieces']:
        s.poly(list(map(ax,piece['xyz'])),green,green,.85,4)
    for part,rev in ((new,True),(orig,False)):
        if part is None:continue
        # Only perimeter edges from the clipped facets, so ridges do not become a boundary.
        segs={}
        for piece in part['pieces']:
            for a,b in edges(piece['xyz']):
                key=tuple(sorted(tuple(round(c,5)for c in p[:2])for p in (a,b)))
                if key in segs:del segs[key]
                else:segs[key]=[a,b]
        for a,b in segs.values():
            if rev:s.line([ax(a),ax(b)],white,1.5,4)
            else:dash(s,ax(a),ax(b),oldc,1.85,9)
    s.text(x+w,447,t('地形轴测   /   竖向放大 ','Axonometric   /   vertical scale ')+f'×{gain}',14,sub,False,'end')
    # Reference the XY start and end at a common Z to support a live cursor in the same model.
    sec=d['section']
    trace=dict(a=ax([*sec['a'],z0]),b=ax([*sec['b'],z0]),z0=z0,scale=k*gain*.8660254)
    return gain,trace

def section_plot(s,d,t):
    sec=d['section']
    x,y,w,h=122,884,1471,130
    zlo,zhi=sec['min_z'],sec['max_z']
    span=zhi-zlo
    # Meaningful round ticks, including a completely level patch.
    step=max(.01,span/2.7)
    e=10**math.floor(math.log10(step));step=next(q*e for q in (1,1.5,2,2.5,3,4,5,7.5,10) if q*e>=step)
    lo=math.floor(zlo/step+1e-7)*step
    hi=math.ceil(zhi/step-1e-7)*step
    if hi-lo<1.5*step:lo-=step;hi+=step
    dx=w/sec['length_m'];dz=h/(hi-lo)
    X=lambda u:x+u*dx
    Y=lambda z:y+h-(z-lo)*dz
    s.text(55,825,t('03    地形剖面','03    Terrain profile'),22,ink,True)
    s.text(320,825,'A — B',20,green,True)
    axis=t('沿新址形心的平均坡降方向','Mean fall through the revised centroid')
    if d.get('single'):axis=t('沿占地形心的平均坡降方向','Mean fall through the footprint centroid')
    s.text(420,825,(axis if sec.get('method')!='level' else t('无主坡向，沿 +X 剖切','No mean fall, cut along +X')),16,sub,limit=604)
    s.text(1625,825,t('剖线长 ','Length ')+f"{sec['length_m']:.2f} m     /     "+t('竖向比例为水平的 ','Vertical / horizontal ')+f"{dz/dx:.2f}×",16,ink,True,'end')
    for i in range(round((hi-lo)/step)+1):
        z=lo+step*i
        s.line([(x,Y(z)),(x+w,Y(z))],line,1,2)
        s.text(x-12,Y(z)+5,f'{z:.2f}',14,sub,False,'end',limit=96)
    for seg in sec['segments']:
        u,v=X(seg['d0']),X(seg['d1']);a,b=Y(seg['z0']),Y(seg['z1'])
        s.poly([(u,a),(v,b),(v,y+h),(u,y+h)],'#cee1cf','#cee1cf',.75,3)
        s.line([(u,a),(v,b)],ink,2.1,4)
        for start,end in sec['new']:
            l=max(start,seg['d0']);r=min(end,seg['d1'])
            if l>=r:continue
            Z=lambda d:seg['z0']+(seg['z1']-seg['z0'])*(d-seg['d0'])/(seg['d1']-seg['d0'])
            s.poly([(X(l),Y(Z(l))),(X(r),Y(Z(r))),(X(r),y+h),(X(l),y+h)],'#7eb499','#7eb499',.65,3)
            s.line([(X(l),Y(Z(l))),(X(r),Y(Z(r)))],green,4,4)
    for name,color,pos in [('old',oldc,850),('new',green,862)]:
        for a,b in sec[name]:
            if name=='old':dash(s,(X(a),pos),(X(b),pos),color,4,13)
            else:s.line([(X(a),pos),(X(b),pos)],color,5,5)
            for tick in (X(a),X(b)):dash(s,(tick,pos),(tick,y+h),color,1,8)
    if d.get('single'):
        for a,b in sec['new']:
            caption=f"{b-a:.2f} m"
            if X(b)-X(a)>max(156,len(caption)*10+36):
                mid=(X(a)+X(b))/2
                s.r(mid-56,848,112,28,green,g=6)
                s.text(mid,867,caption,15,white,True,'middle')
    for i,label in enumerate(('A','B')):
        u=x+i*w
        s.circle(u,857,13,ink,g=6);s.text(u,862,label,14,light,True,'middle')
    for i in range(7):
        u=x+i*w/6
        s.line([(u,y+h),(u,y+h+6)],ink,1.3,6)
        s.text(u,1045,f"{sec['length_m']*i/6:.2f} m",14,sub,False,'middle')
    s.text(55,857,t('高程 m','Z  m'),14,sub)
    return dz/dx,dict(x0=x,w=w,base=y+h,lo=lo,dz=dz)

def comparison(s,d,t):
    a,b=d['old'],d['new']
    s.line([(1002,468),(1625,468)],ink,1.4)
    for name,x,c in ((t('地形与占地','Site measures'),1004,ink),(t('原位','Original'),1310,oldc),(t('改绘','Revised'),1460,green),(t('原值之差','Change'),1624,sub)):
        s.text(x,500,name,16,c,True,'start' if x==1004 else 'end')
    rows=[('clearance_m',t('最小净距','Clearance'),'m'),('min_z',t('最低地面','Low point'),'m'),
          ('max_z',t('最高地面','High point'),'m'),('area_m2',t('水平占地','Plan area'),'m²'),
          ('surface_m2',t('贴地面积','Terrain area'),'m²'),('max_slope_pct',t('最大坡度','Max grade'),'%')]
    for i,(key,name,unit) in enumerate(rows):
        h=540+36*i
        s.line([(1002,h-27),(1625,h-27)],line,.9,2)
        s.text(1004,h,name+'   '+unit,16,ink,i==0)
        delta=b[key]-a[key]
        v=f'{delta:+,.2f}' if abs(delta)>=.005 else '0.00'
        if unit=='%':v+=t(' 个百分点',' pp')
        for x,label,c in ((1310,f'{a[key]:,.2f}',sub),(1460,f'{b[key]:,.2f}',green),(1624,v,ink)):
            s.text(x,h,label,17,c,x==1460,'end',limit=143)
    kind=b['nearest']['kind']
    why={'boundary':t('分区边界','parcel edge'),'exclusion':t('禁改边界','protected area'),'zone':t('相邻分区','other parcel'),'part':t('相邻改造块','other footprint')}.get(kind,t('边界','edge'))
    s.text(1004,760,t('净距量至','To')+'  '+why+'    /    '+t('形心偏移','Offset')+f"    X {d['dx']:+.2f} m    Y {d['dy']:+.2f} m",15,sub,limit=618)

def part_of(packet,which,d):
    option=next(o for o in packet['options'] if o['id']==which)
    row=next(r for r in option['rows'] if r['id']==d['id'])
    return next(p for p in row['parts'] if p['index']==d['index'])

def plate(d,proof,before,after,lang,page,total):
    t=lambda zh,en:en if lang=='en' else zh
    which=after['review']['id']
    order=next(o['index'] for o in after['options'] if o['id']==which)
    type_label=t('雨水花园','Rain garden') if d['kind']=='rg' else t('去硬化','Depaving')
    zone=d['id']
    s=Sheet(t('地形与改绘','Terrain revision')+f"   {zone} · {d['index']}")
    s.groups=OrderedDict(zip(('01 Paper','02 Relief','03 Site','04 Footprints','05 Section cut','06 Dimensions','07 Type'),s.groups.values()))
    s.r(0,0,1680,1188,light,g=1)
    s.text(54,51,'FLOWLINE     /     TERRAIN REVISION      •      '+str(before['source']).upper()[:12],16,green,True)
    s.text(1624,51,t('方案 ','Option ')+f"{order:02d}     /     "+t('部位 ','Zone ')+f"{zone} · {d['index']}       {page:02d} / {total:02d}",16,sub,True,'end',limit=840)
    s.text(53,116,type_label+t('的场地调整',' relocation')+'   /   '+zone,42,ink,True,limit=1000)
    s.text(1624,114,t('形心移动 ','Centroid shift ')+f"{d['shift_m']:.2f} m",26,green,True,'end',limit=555)
    s.line([(54,142),(1626,142)],ink,1.7)
    s.text(55,183,t('01    改绘定位','01    Revised footprint'),22,ink,True)
    dash(s,(397,177),(447,177),oldc,3.2,15)
    s.text(459,182,t('原位','Original'),15,oldc,True)
    s.r(576,168,27,15,green)
    s.text(614,182,t('改绘','Revised'),15,green,True)
    arrow(s,(769,176),(808,176),orange,3,13)
    s.text(820,182,t('形心偏移','Centroid shift'),15,sub)
    s.text(1003,183,t('02    与地形的关系','02    Terrain fit'),22,ink,True)
    s.text(1625,182,t('退界要求  ','Setback  ')+f"{proof['setback_m']:.2f} m",16,green,True,'end')
    levels=list(bands(d['triangles'],d['min_z'],d['max_z']))
    ab=draw_plan(s,d,proof,t,levels)
    parts=[part_of(p,which,d) for p in (before,after)]
    ax,axtrace=draw_axon(s,d,parts,levels,t)
    comparison(s,d,t)
    s.line([(54,787),(1625,787)],ink,1.6)
    gain,axes=section_plot(s,d,t)
    s.line([(54,1070),(1625,1070)],ink,1.6)
    s.text(55,1106,t('分区与模型参数保持不变，沿用原案水文结果。图中只比较现状地形，不表示设计开挖或填土。','The SWMM inputs and results are unchanged. This comparison uses existing ground only. Cut and fill have not been designed.'),17,ink,True,limit=1558)
    s.text(55,1144,t('平面与剖面的橙色虚线代表原位，绿色实线代表改绘。仅标注剖切线穿过的占地。地形空白处无数据，管线与施工条件需另核。差值按原始数值计算。','Dashed orange shows the original. Solid green shows the revision. Bars show intersections with A–B. Blank terrain has no data. Verify utilities on site.'),15,sub,limit=1560)
    return s,dict(axon_scale=ax,profile_scale=gain,map_cut=ab,axes=axes,axon=axtrace)

def write(folder,proof,plans,design,before,after,lang):
    """Emit one layered A3 per actual edit and a compact numerical audit trail."""
    import choice_detail_geo
    key=after['review']['id']
    items=choice_detail_geo.build(plans,design,before,after,key)
    return write_items(folder,proof,before,after,lang,items,plate)


def write_items(folder,proof,before,after,lang,items,renderer):
    """Export from a verified placement pair. Reuse section stations across views."""
    key=after['review']['id']
    total=len(items)
    if not total:raise ValueError('未找到移动部位 / No edited part')
    info=dict(schema='Flowline.terrain-change/1',option=key,source=after['source_sha256'],
              link=after['link_sha256'],choices=after['choices_sha256'],units='m',original_swmm_reused=True,
              section='Straight cut through new centroid. Gaps are unknown. Distances measured from A.',
              plates=[])
    if 'focus' in proof:
        info['focus']=proof['focus']
        info['section']='Straight section through the revised centroid. See each plate for direction. Gaps are unknown. Distance from A.'
    fields=['page','zone','part','segment','ground_zone','station_start_m','station_end_m','z_start_m','z_end_m',
            'x_start_m','y_start_m','x_end_m','y_end_m','in_original','in_revision']
    with (folder/'Sections.csv').open('x',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f);out.writerow(fields)
        for i,d in enumerate(items,1):
            page,scale_info=renderer(d,proof,before,after,lang,i,total)
            base=f'Detail-{i:02d}'
            (folder/(base+'.svg')).write_text(page.svg(),'utf8')
            pdf_book(folder/(base+'.pdf'),[page])
            with page.pixels(150) as im:im.save(folder/(base+'.png'),dpi=(150,150))
            save_editable_psd(folder/(base+'.psd'),page,150)
            info['plates'].append(dict(name=base,detail=d,display=scale_info))
            section=d['section']
            n=0
            for seg in section['segments']:
                a,b=seg['d0'],seg['d1']
                breaks=sorted({a,b}|{v for name in ('old','new')for interval in section[name]for v in interval if a<v<b})
                for left,right in zip(breaks,breaks[1:]):
                    if right-left<=1e-8:continue
                    n+=1
                    z=lambda station:seg['z0']+(seg['z1']-seg['z0'])*(station-a)/(b-a)
                    mark=lambda name:int(any(l<=(left+right)/2<=r for l,r in section[name]))
                    xy=lambda station:lerp(section['a'],section['b'],station/section['length_m'])
                    out.writerow([i,cell(d['id']),d['index'],n,cell(seg['id']),left,right,z(left),z(right),
                                  *xy(left),*xy(right),mark('old'),mark('new')])
    (folder/'Details.json').write_text(json.dumps(info,ensure_ascii=False,allow_nan=False,separators=(',',':')),'utf8')
    return [dict(file=p['name'],section=p['detail']['section'],zone=p['detail']['id'],display=p['display']) for p in info['plates']]
