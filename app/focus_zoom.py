"""Focused site overlay for *verified* Focus detail records, in source metres.

No ranking, catchment routing or hydraulic computation. The site review's
single A-B cut and its original chainage drive all three interactive views.
"""
import math
from collections import OrderedDict

import choice_detail as cd
from choice_detail_geo import _clip
from sheet import Sheet
from storm_plate import _ems, _safe, _trim


PAPER='#fdfcf8'
INK='#123e39'
GREEN='#006956'
OLD='#ad401b'
MUTED='#45645f'
ORANGE='#d45120'
WATER='#305682'
OLD_FILL='#f6bd87'
NEW_FILL='#68bb9e'
COMMON='#206f74'
LINE='#c4d6ce'
WHITE='#ffffff'


class _Sheet(Sheet):
    def text(self,x,y,s,*args,**kwargs):
        # Normalize the shared profile labels before SVG and native PSD export.
        return super().text(x,y,_safe(s),*args,**kwargs)


def _text(s,x,y,v,size=16,c=INK,bold=False,align='start',w=None):
    v=_safe(v)
    if not v:
        return
    if w:
        size=max(13,min(size,int(.98*w/max(.01,_ems(v,bold)))))
        if _ems(v,bold)*size>w:
            v=v[:int(w/3)]
            while v and _ems(v+'…',bold)*size>w:
                v=v[:-1]
            v+='…'
    s.text(x,y,v,size,c,bold,align)


def _area(poly):
    if len(poly)<3:
        return 0.
    x,y=poly[0][:2]
    return math.fsum((a[0]-x)*(b[1]-y)-(a[1]-y)*(b[0]-x)
                     for a,b in cd.edges(poly))*.5


def _intersection(poly,ring):
    """Convex XY intersection. Preserve linearly interpolated Z on TIN facets."""
    out=list(poly)
    sign=1 if _area(ring)>0 else -1
    for a,b in cd.edges(ring):
        if not out:
            break
        u,v=b[0]-a[0],b[1]-a[1]
        def side(p):
            return sign*(u*(p[1]-a[1])-v*(p[0]-a[0]))
        src,out=out,[]
        for p,q in cd.edges(src):
            left,right=side(p),side(q)
            if left>=0:
                out.append(p)
            if left*right<0:
                out.append(cd.lerp(p,q,left/(left-right)))
    return out if abs(_area(out))>1.e-11 else []


def _frame(points,width,height,margin):
    xs=[p[0] for p in points];ys=[p[1] for p in points]
    u=(min(xs)+max(xs))*.5;v=(min(ys)+max(ys))*.5
    k=max(.0001,(max(xs)-min(xs))/width,(max(ys)-min(ys))/height)*(1+2*margin)
    return (u-width*k*.5,v-height*k*.5,u+width*k*.5,v+height*k*.5)


def _local_triangles(d,frame,project):
    for tri in d['triangles']:
        points=[project(p) for p in tri]
        if _area(points)<0:
            points.reverse()
        yield from _clip(points,frame)


def _contours(s,d,frame,project,view):
    for path in d['contours']:
        points=[project([*p,path['z']]) for p in path['xy']]
        for a,b in zip(points,points[1:]):
            line=cd.zone_clip(a,b,frame)
            if line:s.line([view(p) for p in line],'#779882',.94,3)


def _extents(d):
    return d['old']['xy']+d['new']['xy']+[d['section'][key] for key in ('a','b')]


def _before(s,ring):
    for a,b in cd.edges(ring):
        cd.dash(s,a,b,PAPER,5.5,13,4)
        cd.dash(s,a,b,OLD,2.55,13,4)


def _hatch(s,poly):
    if len(poly)<3:
        return
    low,high=min(x+y for x,y in poly),max(x+y for x,y in poly)
    for i in range(math.ceil(low/11),math.ceil(high/11)):
        hits=[]
        for a,b in cd.edges(poly):
            y0=sum(a)-11*i;y1=sum(b)-11*i
            if (y0>0)!=(y1>0):
                hits.append(cd.lerp(a,b,y0/(y0-y1)))
        if len(hits)==2:
            s.line(hits,'#91c5bb',1.05,4)


def _key(s,d,proof,t,area):
    """Locators share metric coordinates. No routed link is inferred."""
    rings=proof['map']['rings']
    focus=proof['focus']
    node=focus.get('coordinates')
    s.r(55,204,220,516,'#edf1ea',g=1)
    _text(s,70,233,t('场地索引','Site key'),17,INK,True,w=143)
    _text(s,259,233,'+Y ↑',14,MUTED,True,'end')
    points=[p for r in rings.values() for p in r]
    if node is not None:
        points.append(node)
    view,_=cd.fit(points,(71,252,188,147))
    for key,ring in sorted(rings.items(),key=lambda row:row[0]==d['id']):
        s.poly([view(p) for p in ring],GREEN if key==d['id'] else '#b9cfc3',PAPER,1.4,3)
    if node is not None:
        s.circle(*view(node),6,WATER,WHITE,2,5)
    y=431
    s.r(71,y-13,14,14,GREEN,g=5)
    _text(s,96,y,d['id'],16,GREEN,True,w=161)
    if node is not None:
        s.circle(78,y+23,6,WATER,WHITE,1.6,5)
    else:
        _text(s,78,y+28,'—',14,MUTED,True,'middle')
    _text(s,96,y+28,focus['node']+('' if node is not None else t('  未定位','  Unlocated')),16,WATER,True,w=162)
    s.line([(71,481),(259,481)],LINE,1.3,2)
    _text(s,70,511,t('水平叠合','Plan overlap'),16,INK,True,w=144)
    _text(s,259,511,'m²',15,MUTED,False,'end')
    a,b=d['old']['area_m2'],d['new']['area_m2']
    for i,(name,amount,col) in enumerate(((t('仅原位','Old only'),a-area,OLD_FILL),
             (t('重叠','Shared'),area,COMMON),(t('仅改绘','New only'),b-area,NEW_FILL))):
        y=548+i*34
        s.r(71,y-13,14,14,col,g=5)
        _text(s,96,y,name,15,INK,w=65)
        _text(s,259,y,f'{max(0.,amount):,.2f}',16,INK,True,'end',91)
    s.line([(71,635),(259,635)],LINE,1.3,2)
    _text(s,70,663,t('原占地保留率','Share retained'),15,MUTED,w=187)
    _text(s,70,701,f'{min(100.,100.*area/a):.1f}%',29,COMMON,True,w=182)


def _plan(s,d,proof,t,shared):
    frame=_frame(_extents(d),682,516,.062)
    fn,k=cd.fit([frame[:2],frame[2:]],(278,204,682,516))
    s.r(278,204,682,516,'#f1f3ec',g=1)
    triangles=list(_local_triangles(d,frame,lambda p:p))
    # Common Z range with the axon. Do not assign elevations between separate patches.
    for ring,c in cd.bands(triangles,d['min_z'],d['max_z']):
        s.poly(list(map(fn,ring)),c,c,.65,2)
    _contours(s,d,frame,lambda p:p,fn)
    for name,ring in proof['map']['rings'].items():
        for a,b in cd.edges(ring):
            seg=cd.zone_clip(a,b,frame)
            if seg:s.line(list(map(fn,seg)),INK if name==d['id'] else '#7d9686',2 if name==d['id'] else 1,3)
    for ring in proof['map'].get('exclusions',[]):
        for a,b in cd.edges(ring):
            seg=cd.zone_clip(a,b,frame)
            if seg:cd.dash(s,*map(fn,seg),OLD,1.6,8,3)
    base=10**math.floor(math.log10(107/k))
    step=next(n*base for n in (10,5,2,1) if n*base*k<=107)
    for i in range(math.ceil(frame[0]/step),math.ceil(frame[2]/step)):
        for j in range(math.ceil(frame[1]/step),math.ceil(frame[3]/step)):
            u,v=fn((i*step,j*step))
            s.line([(u-2,v),(u+2,v)],'#8ba08e',.9,3)
            s.line([(u,v-2),(u,v+2)],'#8ba08e',.9,3)
    old,new=([fn(p) for p in d[key]['xy']] for key in ('old','new'))
    common=[fn(p) for p in shared]
    s.poly(old,OLD_FILL,g=4)
    s.poly(new,NEW_FILL,g=4)
    s.poly(common,COMMON,g=4)
    _hatch(s,common)
    s.poly(new,None,WHITE,6,4);s.poly(new,None,GREEN,3.2,4)
    _before(s,old)
    cut=[fn(d['section'][key]) for key in ('a','b')]
    s.line(cut,WHITE,4,5)
    cd.dash(s,*cut,INK,1.6,11,5)
    for label,(x,y) in zip('AB',cut):
        s.circle(x,y,14,INK,WHITE,1.4,5)
        _text(s,x,y+5,label,15,WHITE,True,'middle')
    a,b=[fn(d[key]['center']) for key in ('old','new')]
    if math.dist(a,b)>12:
        cd.arrow(s,a,b,WHITE,8,21,5)
        cd.arrow(s,a,b,ORANGE,4,18,5)
        s.circle(*a,5.5,OLD,WHITE,2,5)
    else:
        s.circle(*b,5,GREEN,WHITE,2,5)
    label=f"{d['shift_m']:.2f} m"
    width=_ems(label,True)*15+21
    if math.dist(a,b)>18 and width<175:
        cx,cy=cd.lerp(a,b,.5)
        # The witness runs perpendicular to the centroid vector. Its start is
        # on the shaft and its label stays outside both outlines.
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        for shift in (45,-45,67,-67,96,-96,124,-124,155,-155,185,-185,217,-217):
            x,y=cx-dy/length*shift,cy+dx/length*shift
            rect=x-width/2-3,y-18,x+width/2+3,y+18
            if not (284<rect[0] and rect[2]<954 and 209<rect[1] and rect[3]<715):
                continue
            if any(cd.zone_clip(p,q,rect) for p,q in [*cd.edges(old),*cd.edges(new),cut,(a,b)]):
                continue
            if any(_inside((x,y),ring) for ring in (old,new)):
                continue
            if any(cd.zone_clip((cx,cy),(x,y),(u-17,v-17,u+17,v+17)) for u,v in cut):
                continue
            s.line([(cx,cy),(x,y)],WHITE,3.2,5)
            s.line([(cx,cy),(x,y)],INK,1.2,5)
            s.circle(cx,cy,3.5,INK,WHITE,1.3,5)
            s.r(x-width/2,y-14,width,28,INK,g=5)
            _text(s,x,y+5,label,15,WHITE,True,'middle')
            break
    x=58;y=755
    s.line([(x,y-7),(x,y),(x+step*k,y),(x+step*k,y-7)],INK,2,5)
    _text(s,x+step*k+10,y+4,_trim(step,5)+' m',15,INK,True,w=105)
    _text(s,369,y+4,f"{d['min_z']:.2f}",15,INK,False,'end',86)
    for i,c in enumerate(cd.scale):
        s.r(381+i*19,y-10,19.3,13,c,g=2)
    _text(s,583,y+4,f"{d['max_z']:.2f} m",15,INK,w=105)
    note=t('等高距 ','Contour interval ')+_trim(d['interval_m'],6)+' m' if d['contours'] else t('无等高线','No contours')
    _text(s,960,y+4,note,15,MUTED,False,'end',248)
    return cut


def _inside(p,ring):
    def cross(a,b):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    signs=[cross(a,b) for a,b in cd.edges(ring)]
    return max(signs)<=0 or min(signs)>=0


def _perimeter(part):
    border={}
    for p in part['pieces']:
        for a,b in cd.edges(p['xyz']):
            k=tuple(sorted(tuple(round(v,7) for v in point[:2]) for point in (a,b)))
            if k in border:
                del border[k]
            else:
                border[k]=(a,b)
    return list(border.values())


def _axon(s,d,parts,t):
    # A plan rotation keeps the shift parallel to the page X axis. The profile
    # may run at a different bearing and is never substituted for that shift.
    center=d['new']['center']
    moving=d['shift_m']>1.e-6
    sec=d['section']
    if moving:
        x,y=d['dx'],d['dy']
    else:
        x,y=[q-p for p,q in zip(sec['a'],sec['b'])]
    length=math.hypot(x,y)
    x,y=x/length,y/length
    def rot(p):
        a,b=p[0]-center[0],p[1]-center[1]
        return (a*x+b*y,b*x-a*y,p[2] if len(p)>2 else 0.)
    points=[rot(p) for p in _extents(d)]
    frame=_frame(points,1,.63,.08)
    triangles=list(_local_triangles(d,frame,rot))
    allpts=[v for tri in triangles for v in tri]
    z0=min(v[2] for v in allpts);z1=max(v[2] for v in allpts)
    size=frame[2]-frame[0]
    gain=max(1,min(20,math.floor(.14*size/max(.000001,z1-z0))))
    floor=z0-.043*size/gain
    def under(p):
        return p[0],p[1],floor
    def xy(p):
        return (p[0],p[1]*.5+(p[2]-z0)*gain*.866025403784)
    project,k=cd.fit([xy(v) for v in allpts]+[xy(under(v)) for v in allpts],(1007,203,613,224))
    def view(v):
        return project(xy(v))
    def world(p):
        return view(rot(p))
    edge={}
    for tri in triangles:
        for a,b in cd.edges(tri):
            key=tuple(sorted(tuple(round(v,6) for v in point) for point in (a,b)))
            if key in edge:
                del edge[key]
            else:
                edge[key]=(a,b)
    for a,b in sorted(edge.values(),key=lambda p:-p[0][1]-p[1][1]):
        shade='#6d9484' if abs(b[0]-a[0])>abs(b[1]-a[1]) else '#456c62'
        s.poly([view(v) for v in (a,b,under(b),under(a))],shade,shade,.68,2)
    for ring,c in sorted(cd.bands(triangles,d['min_z'],d['max_z']),key=lambda z:-sum(p[1] for p in z[0])/len(z[0])):
        s.poly([view(p) for p in ring],c,c,.68,3)
    _contours(s,d,frame,rot,view)
    old,new=parts
    for part,col in ((old,OLD_FILL),(new,NEW_FILL)):
        for piece in part['pieces']:
            s.poly(list(map(world,piece['xyz'])),col,col,.75,4)
    for piece in new['pieces']:
        ring=_intersection(piece['xyz'],old['xy'])
        if ring:s.poly(list(map(world,ring)),COMMON,COMMON,.75,4)
    for a,b in _perimeter(new):
        s.line([world(a),world(b)],WHITE,3.5,4)
        s.line([world(a),world(b)],GREEN,2.1,4)
    for a,b in _perimeter(old):
        cd.dash(s,world(a),world(b),WHITE,3.4,9,4)
        cd.dash(s,world(a),world(b),OLD,1.9,9,4)
    msg=t('形心位移朝右','Shift runs to the right') if moving else t('沿剖线朝右','A to B runs to the right')
    _text(s,1003,451,msg,15,MUTED,w=290)
    _text(s,1625,451,t('地形轴测   /   竖向放大 ','Axonometric   /   vertical scale ')+f'×{gain}',15,MUTED,False,'end',304)
    trace=dict(a=world([*sec['a'],z0]),b=world([*sec['b'],z0]),z0=z0,scale=k*gain*.866025403784)
    return gain,trace


def _title(s,d,focus,before,after,t,page,total):
    for i,h in enumerate((7,12,21,14,9)):
        s.r(54+i*5,50-h,3.5,h,GREEN if i!=2 else WATER,g=2)
    _text(s,90,50,'FLOWLINE   /   SITE REVIEW    ·    '+str(before['source']).upper()[:10],16,GREEN,True,w=433)
    s.r(539,26,265,35,'#fbe6d8',g=2)
    _text(s,671.5,50,t('改绘后未重算水文','No rerun after editing'),16,OLD,True,'middle',245)
    order=int(focus['order']);trial=int(focus['trial'])
    stamp=t(f'复核序号  {trial:02}    /    三维序号  {order:02}',f'Trial  {trial:02}    /    Model order  {order:02}')
    stamp+='    ·    '+after['review']['id']+'     /     '+t(f'第 {page:02} 页 共 {total:02} 页',f'{page:02} of {total:02}')
    _text(s,1625,50,stamp,16,MUTED,True,'end',785)
    kind=t('雨水花园','Rain garden') if d['kind']=='rg' else t('去硬化','Depaving')
    header=d['id']+'    /    '+kind+t('位置复核',' location review')
    _text(s,53,113,header,38,INK,True,w=831)
    _text(s,1625,111,t('形心位移   ','Centroid shift   ')+f"{d['shift_m']:.2f} m",32,GREEN,True,'end',624)
    s.line([(54,142),(1626,142)],INK,1.7,2)
    _text(s,55,182,t('01    占地对照','01    Footprints'),22,INK,True,w=233)
    for x,name,col in ((303,t('原位','Original'),OLD_FILL),(457,t('改绘','Revised'),NEW_FILL),
                       (608,t('重叠','Overlap'),COMMON)):
        s.r(x,167,24,16,col,g=4)
        if col==OLD_FILL:cd.dash(s,(x,175),(x+24,175),OLD,2,8,5)
        if col==NEW_FILL:s.r(x,167,24,16,None,GREEN,1.7,5)
        _text(s,x+35,181,name,16,INK,True,w=106)
    cd.arrow(s,(756,175),(795,175),ORANGE,3,13)
    _text(s,805,181,t('形心位移','Centroid shift'),16,INK,w=157)
    _text(s,1003,182,t('02    贴地叠合','02    Terrain overlay'),22,INK,True,w=312)
    _text(s,1625,181,t('分块 ','Part ')+str(d['index'])+'    /    '+
          (t('设施单元 ','Units ')+str(d['units']) if d.get('units') else t('去硬化','Depaving')),16,GREEN,True,'end',277)


def _measures(s,d,proof,t):
    s.line([(1002,471),(1625,471)],INK,1.35,2)
    for x,name,c in ((1004,t('本块指标','Part measures'),INK),(1312,t('原位','Original'),OLD),
                     (1460,t('改绘','Revised'),GREEN),(1624,t('改绘 − 原位','Change'),MUTED)):
        _text(s,x,500,name,16,c,True,'start' if x==1004 else 'end',166 if x==1004 else 128)
    fields=(('area_m2',t('水平占地','Plan area'),'m²'),('surface_m2',t('贴地面积','Terrain area'),'m²'),
            ('clearance_m',t('最小净距','Clearance'),'m'),('min_z',t('最低地面','Lowest point'),'m'),
            ('max_z',t('最高地面','Highest point'),'m'),('max_slope_pct',t('最大坡度','Max grade'),'%'))
    for i,(key,name,unit) in enumerate(fields):
        y=538+34*i
        s.line([(1002,y-25),(1625,y-25)],LINE,.92,2)
        _text(s,1004,y,name+'   '+unit,16,INK,i==0,w=178)
        old,new=(d[m][key] for m in ('old','new'))
        delta=new-old
        sign=f'{delta:+,.2f}' if abs(delta)>=.005 else '0.00'
        if unit=='%':sign+=t(' 个百分点',' pp')
        for x,text,c in ((1312,f'{old:,.2f}',MUTED),(1460,f'{new:,.2f}',GREEN),(1624,sign,INK)):
            _text(s,x,y,text,16,c,x==1460,'end',129 if x!=1624 else 149)
    _text(s,1004,753,t('形心变化','Centroid')+f"    X {d['dx']:+.2f} m    Y {d['dy']:+.2f} m",15,MUTED,w=388)
    _text(s,1625,753,t('退界要求  ','Setback  ')+_trim(proof['setback_m'],4)+' m',15,INK,True,'end',218)


def plate(d,proof,before,after,lang,page,total):
    """Render an already verified Focus detail using the standard detail viewer ABI."""
    t=lambda zh,en:en if lang=='en' else zh
    focus=proof['focus']
    code=after['review']['id']
    parts=[cd.part_of(packet,code,d) for packet in (before,after)]
    shared=_intersection(d['old']['xy'],d['new']['xy'])
    area=min(abs(_area(shared)),d['old']['area_m2'],d['new']['area_m2'])
    s=_Sheet(t('改绘位置复核','Location review')+'   /   '+_safe(d['id']))
    s.groups=OrderedDict(zip(('01 Paper','02 Relief','03 Site','04 Footprints','05 Section cut',
                              '06 Dimensions','07 Type'),s.groups.values()))
    s.r(0,0,1680,1188,PAPER,g=1)
    _title(s,d,focus,before,after,t,page,total)
    _key(s,d,proof,t,area)
    cut=_plan(s,d,proof,t,shared)
    gain,axon=_axon(s,d,parts,t)
    _measures(s,d,proof,t)
    s.line([(54,787),(1625,787)],INK,1.6,2)
    factor,axes=cd.section_plot(s,d,t)
    s.line([(54,1070),(1625,1070)],INK,1.6,2)
    _text(s,54,1105,t('关注点 ','Node ')+focus['node'],18,WATER,True,w=251)
    warn=t('沿用原方案的水文结果，不能据位移推断入井路径或溢流变化。',
           'Only the original trial was simulated. This shift establishes neither inflow paths nor changes in flooding.')
    if focus.get('status')=='review':
        warn+=t('原方案仍需复核收敛情况。',' Check solver convergence.')
    _text(s,322,1105,warn,17,OLD,True,w=1300)
    _text(s,54,1145,t('剖面上方橙色虚线与绿色实线标明剖切的原位及改绘范围。高程取自现有地形，空白处超出局部数据范围。差值由未舍入值计算。图中未设计开挖、填土或接管。',
          'Orange dashes and green lines mark old and revised spans on A–B. Existing terrain only. Blank areas fall outside the local data. Changes use unrounded values. No earthworks or pipes are proposed.'),16,MUTED,w=1568)
    return s,dict(axon_scale=gain,profile_scale=factor,map_cut=cut,axes=axes,axon=axon)
