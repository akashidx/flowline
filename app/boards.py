"""Landscape exhibit sheets. Strictly graphic symbols, inputs and saved results.
The site plan is drawn in model XY; the long section uses node levels and link lengths.
"""
import math,random,collections,hashlib,datetime as dt
from sheet import Sheet,fit,W,H
from atlas import centre,number,fmt
PAPER='#fbf9f3';WHITE='#fffefa';INK='#193e3b';FADE='#637972';SOFT='#dcded1';CORAL='#c7502c'
SEA='#166a73';MOSS='#527465';PALE='#e8ebe1'
ROUTE='#254eaf'
RAMP=['#e1e6cc','#c7dbbd','#a2c6aa','#7cb39d','#449381','#25695e']
def name(a):return a.t('场地水文总图','Site water atlas')
def _pairs(pts):
    return zip(pts,pts[1:]+pts[:1])
def _sweep(pts,y):
    nodes=sorted(x1+(y-y1)*(x2-x1)/(y2-y1) for (x1,y1),(x2,y2) in _pairs(pts) if (y1>y)!=(y2>y))
    return zip(nodes[::2],nodes[1::2])
def _anchor(pts):
    if not pts:return
    x,y=centre(pts)
    if any(lo<x<hi for lo,hi in _sweep(pts,y)):return x,y
    low=min(p[1] for p in pts);high=max(p[1] for p in pts)
    choices=[]
    for j in range(1,14):
        yy=low+(high-low)*(j/14)
        for lo,hi in _sweep(pts,yy):choices.append((hi-lo,(lo+hi)/2,yy))
    return max(choices)[1:] if choices else pts[0]
def _marker(p,a,b,size=5,c=INK,g=4):
    x,y=a;u,v=b;length=math.dist(a,b)
    if length<1:return
    dx=(u-x)/length;dy=(v-y)/length
    p.poly([(u,v),(u-dx*size-dy*size*.52,v-dy*size+dx*size*.52),(u-dx*size+dy*size*.52,v-dy*size-dx*size*.52)],c,g=g)
def _header(a,title,subtitle,caption,serial='09'):
    p=Sheet(title);p.groups['01 Paper'].clear()
    p.r(0,0,W,H,PAPER,g=1)
    p.r(0,0,15,H,INK,g=1)
    p.line([(55,62),(1627,62)],INK,1,g=1)
    p.text(55,45,'F L O W L I N E     /     L A N D S C A P E      H Y D R O L O G Y',13,INK,True)
    p.text(864,45,fit(a.name,31),16,INK,True,'end')
    p.text(891,45,'/    '+fit(a.note,40),14,FADE)
    p.text(1624,45,'PLATE     '+serial+'      +      SWMM   5.1.010',13,INK,True,'end')
    p.text(52,143,title,66,INK,True,limit=937)
    p.text(58,180,subtitle,17,CORAL,True,limit=980)
    p.text(1627,160,serial,83,INK,False,'end')
    p.text(1488,119,caption[0],16,INK,True,'end',limit=490)
    p.text(1488,148,caption[1],15,FADE,False,'end',limit=490)
    p.line([(55,1133),(1626,1133)],INK,1,g=1)
    p.text(56,1160,a.t('数据源  /  模型输入及可用的报告时刻结果','SOURCE   /   Model input and available saved samples')+'      ·      '+a.key+'      ·      '+a.flow+'    /    '+a.mapunit,13,FADE,limit=1000)
    footer='NASA POWER   /   MERRA-2    ·    CC BY 4.0    /    UTC+8' if a.hourly else a.t('景观水文研究     /     地块与管网','LANDSCAPE STUDIES     /     SITE & NETWORK')
    p.text(1625,1160,footer,13,INK,True,'end')
    return p
def _canopy(p,x,y,s,rng,c):
    angles=[2*math.pi*i/9 for i in range(9)]
    rim=[rng.uniform(.73,1.16)*s for _ in angles]
    pts=[(x+d*math.cos(a),y+d*math.sin(a)) for a,d in zip(angles,rim)]
    p.poly(pts,c,g=3)
    if s>4:
        p.line(pts[:5],'#6a9179',.65,3)
        p.circle(x-.21*s,y-.3*s,.31*s,'#c8dcb6',g=3)
        p.circle(x,y,.7,INK,g=3)
def _context(a,p,bounds,*,emphasis=None):
    """Draw non-spatial surface texture. No individual glyph encodes a tree location."""
    x0,y0,x1,y1=bounds
    paths=[v for v in a.poly.values() if len(v)>2]
    pts=[v for path in paths for v in path]+list(a.xy.values())+[v for path in a.bend.values() for v in path]
    if not pts:return False
    x,y=zip(*pts);w=max(x)-min(x);h=max(y)-min(y)
    scale=min((x1-x0-96)/max(w,.01),(y1-y0-72)/max(h,.01))
    def xy(q):
        return ((x0+x1)/2+(q[0]-(minx+maxx)/2)*scale,(y0+y1)/2-(q[1]-(miny+maxy)/2)*scale)
    minx=min(x);maxx=max(x);miny=min(y);maxy=max(y)
    for xx in range(x0+10,x1-10,51):
        for yy in range(y0+12,y1-4,51):
            p.line([(xx-2,yy),(xx+2,yy)],'#cdd4c5',.62,2)
            p.line([(xx,yy-2),(xx,yy+2)],'#cdd4c5',.62,2)
    rng=random.Random(51010)
    poly={k:[xy(v) for v in ps] for k,ps in a.poly.items() if len(ps)>=3}
    p.review_areas=poly
    for ps in poly.values():
        p.poly([(xx+3,yy+5) for xx,yy in ps],'#d3d9ca',g=2)
    # Permeability is mapped to both tint and graphic grain. No spatial vegetation claim.
    density=max(1.,math.sqrt(len(poly)/50))
    for k,ps in poly.items():
        imp=a.imp.get(k);rate=1-min(1,max(0,imp/100)) if imp!=None else 0
        color=RAMP[min(5,int(rate*6))] if imp!=None else '#efede6'
        p.poly(ps,color,WHITE,3,g=3)
        ylo=min(y for x,y in ps);yhi=max(y for x,y in ps);st=6.6*density
        z=ylo+st/2
        while z<yhi and len(ps)<2500:
            for left,right in _sweep(ps,z):
                cursor=left+rng.random()*st
                while cursor<right-1:
                    v=rng.random();rad=rng.uniform(1.2,5.0)*(.85+.55*rate)
                    if v<rate*.37 and left+rad<cursor<right-rad and z+rad<yhi and z-rad>ylo:
                        _canopy(p,cursor,z+rng.uniform(-1,1),rad,rng,rng.choice(['#8bb494','#d9e9c5','#658e72','#b9d6ac','#4b826b']))
                    elif v<.78:
                        p.circle(cursor,z,.64,WHITE if v<.56 else '#7c9e87',g=3)
                    cursor+=st
            z+=st
        p.line(ps+[ps[0]],'#7a9c81',.8,3)
    # Outline only compared catchments. Drainage geometry and LID marks remain above it.
    if emphasis:
        for k,ps in poly.items():
            colour=emphasis.get(k.casefold())
            if colour:
                p.line(ps+[ps[0]],WHITE,5.6,3)
                p.line(ps+[ps[0]],colour,2.9,3)
    # Annotate in sheet units. Keep polygon rendering and map coordinates unchanged.
    from plan_labels import paint
    section,_,mapped=_section(a)
    if mapped and section:
        selected={k for u,v,*_ in section for k in (u,v)}
        if selected.issubset(a.xy):
            p.review_nodes={k:xy(a.xy[k]) for k in selected}
    paint(a,p,bounds,poly,xy,scale,(INK,SEA,CORAL,WHITE,PAPER),_marker,
          section=section if mapped else (),accent=ROUTE)
    if a.mapunit in ('METERS','FEET'):
        length=140/scale;d=10**math.floor(math.log10(length))
        value=max(z*d for z in [1,2,5,10] if z*d<=length+1e-12)
        p.r(x0+15,y1-15,value*scale,3,INK,g=5)
        p.r(x0+15,y1-15,value*scale/2,3,CORAL,g=5)
        p.text(x0+25+value*scale,y1-9,fmt(value,2)+(' m' if a.mapunit=='METERS' else ' ft'),13,INK,True)
    p.text(x1-22,y0+18,'+Y',13,INK,True,'middle')
    p.line([(x1-22,y0+64),(x1-22,y0+32)],INK,1.8)
    _marker(p,(x1-22,y0+59),(x1-22,y0+27),11,INK,6)
    return True
def _route(a):
    """Longest directed acyclic path leading to an outfall, ignoring cycles."""
    if a.opt.get('profile'):
        import profile_path
        return profile_path.resolve(a)
    adj=collections.defaultdict(list);deg=collections.Counter();dist={};back={}
    for k,(s,row) in a.links.items():
        if s!='CONDUITS' or len(row)<4 or not number(row[3]) or number(row[3])<=0:continue
        x,y=row[1:3];adj[x].append((y,k,float(row[3])));deg[y]+=1;dist.update({x:0,y:0})
    queue=collections.deque(n for n in dist if not deg[n]);done=set()
    while queue:
        n=queue.popleft();done.add(n)
        for end,k,d in adj[n]:
            if dist[end]<dist[n]+d:back[end]=(n,k);dist[end]=dist[n]+d
            deg[end]-=1
            if not deg[end]:queue.append(end)
    targets=[n for n in done if dist[n]>0 and a.nodes.get(n)=='OUTFALLS']
    if not targets:return []
    n=max(targets,key=lambda k:(dist[k],k));path=[]
    while n in back:
        m,l=back[n];path.append((m,n,l,dist[m],dist[n]));n=m
    return path[::-1]
def _section(a):
    """Use one selection rule for plan and profile. Never map only a fragment."""
    route=_route(a)
    elevation={v[0]:(number(v[1]),number(v[2]) if sec=='JUNCTIONS' and len(v)>2 else None) for sec in ['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'] for v in a.rows[sec] if len(v)>1}
    if not route or not all(elevation.get(k,[None])[0] is not None for e in route for k in e[:2]):
        return [],elevation,False
    mapped=all(k in a.pipes and any(q!=a.pipes[k][0] for q in a.pipes[k][1:])
               for _,_,k,_,_ in route)
    return route,elevation,mapped

def _stations(p,nodes,positions,levels,distances,unit):
    """Name both ends, then fit the remaining stations without truncating identifiers."""
    from plan_labels import _width
    last=len(nodes)-1
    used=[]
    for i in (0,last,*range(1,last)):
        xx=positions[i]
        name=nodes[i]
        distance=fmt(distances[i],1)+' '+unit
        size=14
        if i in (0,last):
            anchor,tx=('start',xx+18) if not i else ('end',xx-18)
            if _width(name,size)>450:size=12
            extent=max(_width(name,size)+18,_width(distance,12.5))
            l,r=(xx-12,xx+extent) if not i else (xx-extent,xx+12)
        else:
            anchor,tx='middle',xx
            half=.5*max(_width(name,size),_width(distance,12.5))
            l,r=xx-half,xx+half
            if any(r+16>u and v+16>l for u,v in used):continue
        used.append((l,r))
        p.line([(xx,levels[i]+6),(xx,1080)],FADE,.7,5)
        if i in (0,last):
            p.circle(xx,1092,10.6,ROUTE,g=5)
            p.text(xx,1096.5,'A' if not i else 'B',13,WHITE,True,'middle')
        p.text(tx,1097,name,size,INK,True,anchor)
        p.text(xx,1116,distance,12.5,FADE,False,anchor)

def _profile(a,p):
    t=a.t;route,elevation,mapped=_section(a)
    if not route:return False
    nodes=[route[0][0]]+[e[1] for e in route];unit='m' if a.si else 'ft'
    svals=[0]+[e[4] for e in route]
    zs=[elevation[k][0] for k in nodes];ground=[b+h if h and h>0 else None for b,h in (elevation[k] for k in nodes)]
    # Bound the section using all features, including offsets and surcharged heads.
    limits=zs+[value for value in ground if value is not None]
    pipes=[]
    for idx,(u,v,k,_,__) in enumerate(route):
        row=a.links[k][1]
        ends=[]
        for col,base_z in [(5,zs[idx]),(6,zs[idx+1])]:
            offset=number(row[col]) if len(row)>col and row[col]!='*' else None
            ends.append(base_z if offset is None else offset if a.u.get('LINK_OFFSETS','DEPTH').upper()=='ELEVATION' else base_z+offset)
        limits.extend(ends);pipes.append(ends)
    head=None
    if a.routing and a.hydro and all(n in a.out.meta['ids']['node'] for n in nodes):
        peak=max(range(len(a.hydro)),key=lambda j:a.hydro[j] or 0)
        head=a.out.slice(peak,'node',1)
        if all(number(head.get(k)) is not None for k in nodes):
            limits.extend(head[k] for k in nodes)
        else:head=None
    low=min(limits);high=max(limits)
    if high-low<.1:
        high+=.05;low-=.05
    x=lambda v:90+976*v/svals[-1];y=lambda z:1064-151*(z-low)/max(high-low,.1)
    p.text(56,864,t('管线纵剖面','LONGITUDINAL SECTION'),21,INK,True)
    if mapped:
        p.line([(346,858),(388,858)],ROUTE,6.4,6)
        _marker(p,(346,858),(374,858),8,WHITE,6)
        p.text(402,864,t('平面图中的剖线','Route on plan'),15,ROUTE,True)
    else:
        p.text(346,864,t('平面定位不完整，未标剖线','Plan incomplete · route not marked'),14,CORAL,True)
    caption=(t('指定起点 · ','Selected · ') if a.opt.get('profile') else '')+str(len(route))+t(' 段管道   /   累计管长 ',(' conduit' if len(route)==1 else ' conduits')+'   /   Total length ')+fmt(svals[-1],1)+' '+unit
    p.text(1104,864,caption,16,INK,True,'end',limit=450)
    decimals=2 if high-low<.3 else 1
    for i in range(3):
        z=low+(high-low)*i/2;yy=y(z)
        p.line([(89,yy),(1105,yy)],SOFT,1,2)
        p.text(80,yy+4,fmt(z,decimals),11,FADE,False,'end',limit=51)
    for i,(u,v,l,dx,ex) in enumerate(route):
        row=a.links[l][1];z0=zs[i];z1=zs[i+1];xx=x(dx);xe=x(ex)
        g0=ground[i];g1=ground[i+1]
        if g0 is not None and g1 is not None:
            p.poly([(xx,y(g0)),(xe,y(g1)),(xe,1073),(xx,1073)],'#e5e9d6',g=2)
            p.line([(xx,y(g0)),(xe,y(g1))],MOSS,2,3)
            for j in range(0,int(xe-xx-3),6):
                yy=y(g0)+(y(g1)-y(g0))*j/(xe-xx)
                p.line([(xx+j,yy+2),(xx+j,yy+7+(j%7))],'#abc29f',1,3)
        z0,z1=pipes[i]
        p.line([(xx,y(z0)),(xe,y(z1))],WHITE,8,4);p.line([(xx,y(z0)),(xe,y(z1))],SEA,3.2,4)
    if head:
        p.line([(x(v),y(head[n])) for n,v in zip(nodes,svals)],CORAL,1.7,4)
    for i,(n,d) in enumerate(zip(nodes,svals)):
        xx=x(d);yy=y(zs[i]);g=ground[i]
        if g is not None:p.line([(xx,y(g)),(xx,yy)],MOSS,1.1,4)
        p.circle(xx,yy,4.6,WHITE,SEA,2,5)
    if hasattr(p,'review_areas'):
        captured=getattr(p,'review_nodes',{})
        time=None
        if head:
            start=dt.datetime.fromisoformat(a.out.meta['start'])
            time=(start+dt.timedelta(seconds=peak*a.out.meta['step'])).isoformat(' ')
        p.review_profile=dict(unit=unit,time=time,points=[
            dict(id=n,distance=svals[i],invert=zs[i],rim=ground[i],head=head[n] if head else None,
                 plan=captured.get(n),section=[x(svals[i]),y(zs[i])],
                 pipe=route[i][2] if i<len(route) else None,
                 length=route[i][4]-route[i][3] if i<len(route) else None)
            for i,n in enumerate(nodes)])
    _stations(p,nodes,[x(v) for v in svals],[y(z) for z in zs],svals,unit)
    p.text(56,890,t('高程','Levels')+' / '+unit+'     '+t('竖向独立标尺，绿线连接井顶，青线表示管底。里程按模型管长累计。','Separate vertical scale. Green rims, teal inverts. Distance along pipes.')+(t('  橙线为系统径流峰时的节点水头。','  Orange shows heads at peak system runoff.') if head else ''),13,FADE,limit=1040)
    return True

def _curves(p,a):
    t=a.t
    x0,x1=1175,1612;y0,y1=906,1039
    n=len(a.hydro)
    series=[a.hydro]
    if a.compare:series.insert(0,a.compare['baseline']['curves']['runoff'])
    top=max([.01]+[v for s in series for v in s if v!=None])
    y=lambda v:y1-(v or 0)*(y1-y0)/top;x=lambda i:x0+i*(x1-x0)/max(n-1,1)
    for k in range(4):
        line=y(top*k/3);p.line([(x0,line),(x1,line)],SOFT,1,4)
    for j,s in enumerate(series):
        pts=[]
        for i in range(0,n,max(1,math.ceil(n/650))):
            step=max(1,math.ceil(n/650));ix=range(i,min(n,i+step))
            indexes=[i] if step==1 else sorted({i,min(ix,key=lambda v:s[v] or 0),max(ix,key=lambda v:s[v] or 0),ix.stop-1})
            pts.extend((x(h),y(s[h])) for h in indexes)
        if j==0:p.poly([(x0,y1),*pts,(x1,y1)],'#d3e4d7',g=3)
        p.line(pts,CORAL if len(series)==2 and not j else SEA,4 if len(series)==2 and not j else 2.5,5)
    high=max(range(n),key=lambda i:a.hydro[i] or 0)
    p.circle(x(high),y(a.hydro[high]),4.5,SEA,WHITE,1.4,5)
    p.text(x0,894,t('径流峰值   ','PEAK   ')+fmt(a.hydro[high],2)+'  '+a.flow,16,SEA,True)
    start=dt.datetime.fromisoformat(a.out.meta['start']);step=a.out.meta['step']
    stamp=lambda j:(start+dt.timedelta(seconds=step*j)).strftime('%m/%d %H:%M')
    p.text(x0,1060,stamp(0),13,FADE);p.text(x1,1060,stamp(n-1),13,FADE,False,'end')
    p.text(x1,894,stamp(high),13,FADE,False,'end')
    p.text(x0,1093,(t('橙 / 基准       青 / 设计','ORANGE    BASE    /    TEAL    DESIGN') if a.compare else t('系统径流过程','SYSTEM RUNOFF'))+'     ·     '+str(step)+' s',13,INK,True,limit=440)

def board(a, *, legacy_layers=False):
    t=a.t
    r=a.compare
    peak=r['system']['runoff']['peak'] if r else None
    vol=r['system']['report_volume_m3'] if r else None
    show=peak is not None and peak['reduction_pct'] is not None and vol['reduction_pct'] is not None
    title=a.opt.get('boardTitle','').strip() or t('雨水的路径','TRACING RAIN')
    p=_header(a,title,t('从承雨面到排放口    /    WATER   THROUGH   THE   SITE','FROM CATCHMENT TO OUTFALL     /     DRAINAGE LOGIC'),[t('场地排水组织与地表响应','SITE DRAINAGE AND RESPONSE'),t('汇水分区   +   设施   +   产流','CATCHMENTS   +   LID   +   RUNOFF')])
    p.line([(1135,207),(1135,1110)],SOFT,1.2,g=1)
    p.line([(55,828),(1109,828)],INK,1.2,g=1)
    if not _context(a,p,(57,199,1106,785)):
        p.text(540,480,t('未提供可用的平面坐标','No plan geometry provided'),25,FADE,True,'middle')
    p.text(55,810,t('点状肌理表达透水比例，植被与设施符号均为分区级示意。管线箭头为模型定义方向。','Texture represents permeable fraction. Vegetation and LID symbols are schematic. Arrows show defined link direction.'),13,FADE,limit=1050)
    cut={k:len(v) for k,v in p.groups.items()}
    if not _profile(a,p):
        p.text(56,864,t('各汇水区的透水构成','SURFACE COMPOSITION'),20,INK,True)
        bars=sorted(a.area,key=lambda k:-(a.area[k] or 0))[:16]
        for j,k in enumerate(bars):
            dx=1020/max(1,len(bars));x=72+j*dx
            z=a.imp[k] or 0
            p.r(x,915,dx*.68,134,'#c9cfbd')
            if z<100:p.r(x,915+1.34*z,dx*.68,1.34*(100-z),MOSS)
            p.text(x,1074,k,13,INK,True,limit=dx*.8)
            p.text(x,905,fmt(100-z,1)+'%',13,MOSS,limit=dx*.8)
        p.text(56,1106,t('绿色为透水比例。没有可用的连续管网剖面，最多显示面积最大的 16 区。','Green shows permeable fraction. No connected section available. Largest 16 areas shown.'),13,FADE)
    full=math.fsum((a.area[k] or 0)*(a.imp.get(k) or 0) for k in a.area)
    avg=full/a.total if a.total and all(v!=None for v in a.imp.values()) else None
    p.text(1175,232,t('01      地表构成','01      GROUND COVER'),17,INK,True)
    p.text(1173,307,fmt(a.total,2),60,INK,True,limit=221)
    p.text(1610,298,a.areas+'  /  '+str(len(a.sub))+' '+t('个汇水区','zones'),17,FADE,False,'end',limit=203)
    p.text(1175,344,t('透水比例','PERMEABLE FRACTION'),14,FADE)
    p.text(1612,344,fmt(100-avg if avg is not None else None,1)+'%',17,INK,True,'end')
    for j,c in enumerate(RAMP):p.r(1175+j*73,361,73,11,c)
    p.text(1175,393,'0%',12,FADE);p.text(1612,393,'100%',12,FADE,False,'end')
    p.line([(1175,414),(1615,414)],SOFT)
    p.text(1175,451,t('02      雨洪设施','02      RETENTION'),17,INK,True)
    p.text(1175,507,fmt(sum(a.lid.values()),1),44,CORAL,True,limit=282)
    p.text(1612,500,'m²' if a.si else 'ft²',20,INK,False,'end')
    p.text(1175,536,t('LID 布设面积，按模型单元数和单元面积汇总。','Total LID footprint from unit counts and areas.'),14,FADE,limit=444)
    p.circle(1185,572,8,CORAL,g=5);p.text(1185,576,'+',13,WHITE,True,'middle',5)
    p.text(1204,577,t('设施汇水区','LID ZONES'),14,INK,True)
    p.text(1612,577,'   /   '.join(k for k,v in a.lid.items() if v) or '—',15,INK,True,'end',limit=286)
    p.line([(1175,609),(1615,609)],SOFT)
    p.text(1175,648,t('03      设计前后','03      DESIGN PERFORMANCE') if show else t('03      排水组织','03      DRAINAGE'),17,INK,True)
    if show:
        for x,stat,label in [(1175,vol,t('总量削减','Volume reduction')),(1408,peak,t('峰值削减','Peak reduction'))]:
            p.text(x,718,fmt(stat['reduction_pct'],2)+'%',43,SEA if stat['reduction_pct']>=0 else CORAL,True,limit=200)
            p.text(x,748,label,15,INK,True)
        p.text(1175,785,t('总量取全程报告值，峰值取保存时刻。','Report total and sampled system peak.'),14,FADE,limit=432)
        note=t('两项指标变化方向相反，请分别评估。','Opposite changes. Review both measures.') if vol['delta']*peak['delta']<0 else t('基准  /  ','Base   /   ')+r['baseline']['name']
        p.text(1175,809,note,14,CORAL,True,limit=435)
    else:
        nout=sum(k=='OUTFALLS' for k in a.nodes.values())
        for x,value,label in [(1175,len(a.pipes),t('图示管线','Mapped links')),(1408,nout,t('模型排口','Outfalls'))]:
            p.text(x,716,str(value),43,SEA,True)
            p.text(x,749,label,15,INK,True)
        p.text(1175,793,t('排水关系据模型定义，反流与溢流需结合报告。','See the hydraulic report for reversals and flooding.'),14,FADE,limit=436)
    p.line([(1175,831),(1615,831)],INK,1.2)
    if a.hydro:_curves(p,a)
    else:
        p.text(1175,879,t('模型连接','MODEL KEY'),17,INK,True)
        for i,(c,label) in enumerate([(SEA,t('管段与节点','Links and nodes')),(CORAL,t('排口与设施标记','Outfalls and LID')),(MOSS,t('透水地表比例','Permeable surface fraction'))]):
            p.r(1175,920+i*37,24,8,c);p.text(1217,930+i*37,label,16,INK)
        p.text(1175,1094,t('本页依据输入绘制，无模拟结果。','Input-only plate. No simulation linked.'),14,FADE)
    if not legacy_layers:
        # Section, charts and legends must never change the registration layer.
        # Preserve the original z order when consolidating their drawing commands.
        charts=p.groups['06 Charts']
        content=[]
        for k,items in p.groups.items():
            if k in ('02 Grid','03 Catchments','04 Network','05 Map labels'):
                content.extend(items[cut[k]:])
                del items[cut[k]:]
        charts[cut['06 Charts']:cut['06 Charts']]=content
    return p

