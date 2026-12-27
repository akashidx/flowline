"""Editable local plan and adjacent-link diagnostic. Map axes follow INP coordinates."""
import math
from datetime import datetime,timedelta
from pathlib import Path
from collections import OrderedDict,defaultdict

from sheet import Sheet,pdf_book
from native_psd import save_editable_psd
from scenario import _sections
from storm_plate import _ems,_safe,_num,_trim
from node_plate import _show,INK,MUTED,BLUE,GREEN,WARM,GRID,PAPER,PALE

L,R=52,1628
MR=996
X=1032
DIRECT='#74b69c'
INDIRECT='#bce0d0'
OTHER='#e3e8df'
BRANCH='#326e88'
FOCUS='#ae461d'
AUX='#839d99'


def _key(q):
    return str(q).casefold()


def _points(rows,one=False):
    points=defaultdict(list);bad=set()
    for row in rows:
        key=_key(row[0])
        try:
            vals=float(row[1]),float(row[2])
            if not all(math.isfinite(x) and abs(x)<1e15 for x in vals):raise ValueError
        except (IndexError,TypeError,ValueError):
            bad.add(key);continue
        if one and points[key]:bad.add(key)
        if not points[key] or points[key][-1]!=vals:points[key].append(vals)
    return {k:v[0] if one else v for k,v in points.items() if k not in bad},bad


def _rank(link,other):
    reverse=any(x and x.get('status')=='ok' and _num(x.get('negative')) and x['negative']<0
                for x in (link,other))
    adverse=bool(link.get('adverse'))
    ok=link.get('geometry') in ('input','clamped') and _num(link.get('length'))
    return (not (reverse and adverse),not (reverse or adverse),not ok,not reverse,
            not adverse,not link.get('status')=='ok',_key(link['id']))


def _map(study,inp):
    if not isinstance(inp,str):return
    net=study['network']['base']
    target=_key(study['node'])
    if target!=_key(net['node']):return
    rows=_sections(inp)
    coords,_=_points(rows['COORDINATES'],True)
    vertices,bad=_points(rows['VERTICES'])
    polygons,_=_points(rows['POLYGONS'])
    nodes={_key(r[0]):r[0] for sec in ('JUNCTIONS','STORAGE','DIVIDERS','OUTFALLS') for r in rows[sec]}
    subs={_key(r[0]):r[0] for r in rows['SUBCATCHMENTS']}
    names={_key(r[0]):r for sec in ('CONDUITS','ORIFICES','WEIRS','PUMPS','OUTLETS') for r in rows[sec]}
    if target not in coords or target not in nodes:return
    coords={k:v for k,v in coords.items() if k in nodes}
    rings={}
    for k,r in polygons.items():
        if k not in subs or len(r)<3:continue
        if r[0]==r[-1]:r=r[:-1]
        if len(r)<3:continue
        x,y=r[0]
        if not math.fsum((a[0]-x)*(b[1]-y)-(b[0]-x)*(a[1]-y) for a,b in zip(r,r[1:]+r[:1])):continue
        rings[k]=r
    links={}
    for k,r in names.items():
        if len(r)<3 or k in bad:continue
        src,dst=map(_key,r[1:3])
        if src in coords and dst in coords:
            links[k]=[coords[src]]+vertices.get(k,[])+[coords[dst]]
    local={_key(z['id']):z for z in net['links']}
    for k,z in local.items():
        if k not in names or [_key(x) for x in names[k][1:3]]!=[_key(z['from']),_key(z['to'])]:return
    all_points=list(coords.values())+[v for ring in rings.values() for v in ring]+[v for p in links.values() for v in p]
    xmin,ymin=map(min,zip(*all_points));xmax,ymax=map(max,zip(*all_points))
    if max(xmax-xmin,ymax-ymin)<1e-12:return
    units=next((_key(r[1]) for r in rows['MAP'] if len(r)>=2 and _key(r[0])=='units'),'')
    unit={'meters':'m','metres':'m','feet':'ft','m':'m','ft':'ft'}.get(units)
    parameters={_key(x[0]):x for x in rows['SUBCATCHMENTS']}
    return dict(nodes=nodes,coords=coords,links=links,local=local,subs=subs,rings=rings,params=parameters,
                extent=(xmin,ymin,xmax,ymax),unit=unit,n_links=len(names))


def _arrow(s,a,b,col,width,g):
    x,y=a;u,v=b
    dx,dy=u-x,v-y
    length=math.hypot(dx,dy)
    if length<=0:return
    dx*=width/length;dy*=width/length
    s.poly([(u,v),(u-dx+dy*.48,v-dy-dx*.48),(u-.74*dx,v-.74*dy),
            (u-dx-dy*.48,v-dy+dx*.48)],col,g=g)


def _inside(r,x,y):
    n=0
    for a,b in zip(r,r[1:]+r[:1]):
        if (a[1]>y)!=(b[1]>y) and x<a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]):n+=1
    return n%2


def _label_slot(r,wide,h,clear):
    lx,ly=map(min,zip(*r));rx,ry=map(max,zip(*r))
    if rx-lx<wide or ry-ly<h:return
    for cx,cy in sorted(((i/10,j/10) for i in range(1,10) for j in range(1,10)),
                        key=lambda p:(p[0]-.5)**2+(p[1]-.5)**2):
        x=lx+cx*(rx-lx);y=ly+cy*(ry-ly)
        rect=(x-wide*.5,y-h*.5,x+wide*.5,y+h*.5)
        if clear(rect) and all(_inside(r,x+wide*u,y+h*v) for u in (-.5,-.25,0,.25,.5) for v in (-.5,0,.5)):
            # Reject narrow re-entrant corners crossing the letter box.
            if not any(rect[0]<u<rect[2] and rect[1]<v<rect[3] for u,v in r):return x,y


class _Plan:
    def __init__(self,data,geom,lang):
        self.en=lang=='en';self.d=data;self.g=geom;self.n=data['network']['base']
        self.dn=data['network'].get('design')
        self.node=data['node'];self.id=_key(self.node)
        self.unit=data['unit'];self.length=data['length']
        self.stamp=datetime.fromisoformat(data['traces']['start']);self.step=data['traces']['step']
        self.direct={_key(x) for x in self.n['direct']}
        self.indirect={_key(x) for x in self.n['indirect']}-self.direct
        self.other={_key(z['id']):z for z in (self.dn or {}).get('links',[])}
        self.links=sorted(self.n['links'],key=lambda z:_rank(z,self.other.get(_key(z['id']))))
        self.focus=_key(self.links[0]['id']) if self.links else None
        self.s=Sheet(self.t('节点位置与管底坡降','Node context and invert grade')+' · '+self.node)
        self.s.groups=OrderedDict(zip(('01 Paper','02 Grid','03 Drainage areas','04 Network',
                         '05 Location and labels','06 Diagnostics','07 Type'),self.s.groups.values()))

    def t(self,zh,en):
        return en if self.en else zh

    def txt(self,x,y,v,size=16,c=INK,b=False,a='start',w=None):
        v=_safe(v)
        if not v:return
        if w:
            size=max(13,min(size,int(w*.98/max(.01,_ems(v,b)))))
            if size*_ems(v,b)>w:
                k=len(v)
                while k>1 and _ems(v[:k]+'…',b)*size>w:k-=1
                v=v[:k]+'…'
        self.s.text(x,y,v,size,c,b,a)

    def header(self):
        s=self.s;t=self.t;txt=self.txt
        s.r(0,0,1680,1188,PAPER,g=1)
        for i,h in enumerate((8,13,21,15,9)):s.r(L+i*5,51-h,3.2,h,BLUE if i==2 else GREEN,g=3)
        txt(86,51,'FLOWLINE   /   NODE CONTEXT',16,GREEN,True)
        if self.d.get('diagnostic'):
            s.r(363,26,310,35,'#fbeadf',g=2)
            txt(518,50,t('未通过全部筛查  ·  仅诊断，不可采用','Diagnostic only  /  Do not adopt'),16,WARM,True,'middle',286)
        label=t('场次  ','Event  ')+str(self.d.get('event','project'))
        if self.d.get('choice'):label+=t('    /    方案  ','    /    Layout  ')+str(self.d['choice'])
        txt(R,51,label,17,MUTED,True,'end',914)
        txt(L,111,t(f'{self.node}   汇水与邻接关系',f'{self.node}   Drainage context'),41,INK,True,w=846)
        x,y=self.g['coords'][self.id]
        unit=self.g['unit'] or t('图面单位未定','Unspecified map units')
        txt(L,146,t('模型坐标','Model coordinates')+'    X  '+_trim(x,4)+'       Y  '+_trim(y,4)+'      /      '+unit,
            16,MUTED,w=835)
        for i,(name,k) in enumerate([(t('直接汇入','Direct areas'),len(self.direct)),
                  (t('间接汇入','Indirect areas'),len(self.indirect)),(t('相邻连接','Incident links'),len(self.links))]):
            a=975+i*230
            s.line([(a-20,84),(a-20,143)],GRID,1.2,2)
            txt(a,99,name,16,MUTED,True,w=187)
            txt(a,144,k,33,(GREEN,BLUE,INK)[i],True,w=180)
        s.line([(L,169),(R,169)],INK,1.8,2)

    def map(self):
        s=self.s;t=self.t;txt=self.txt;g=self.g
        txt(L,206,t('01   场地定位','01   Site plan'),23,INK,True)
        txt(MR,206,t('箭头按 INP 起点和终点绘制','Arrows follow the INP endpoint order') if g['links'] else
            t('以模型平面坐标定位','Model coordinates'),16,MUTED,True,'end',647)
        top,bottom=231,926
        s.r(L,top,MR-L,bottom-top,'#f1f4ee',g=2)
        xl,yl,xr,yr=g['extent']
        k=min((MR-L-101)/(xr-xl or 1.e-16),(bottom-top-113)/(yr-yl or 1.e-16))
        cx=(MR+L)*.5;cy=(top+bottom)*.5-7
        def pt(p):return cx+(p[0]-(xl+xr)*.5)*k,cy-(p[1]-(yl+yr)*.5)*k
        polygons={key:list(map(pt,r)) for key,r in g['rings'].items()}
        coords={key:pt(p) for key,p in g['coords'].items()}
        links={key:list(map(pt,r)) for key,r in g['links'].items()}
        block=[]
        def free(box):
            x,y,u,v=box
            return (x>=L+7 and y>=top+7 and u<=MR-7 and v<=bottom-7 and not any(
                min(u,x2)+1>max(x,x1) and min(v,y2)+1>max(y,y1) for x1,y1,x2,y2 in block))
        if g['unit']:
            max_len=141/k
            factor=10**math.floor(math.log10(max_len))
            tick=next(j*factor for j in (5,2,1) if j*factor<=max_len)
            spacing=tick*k
            for axis,lo,hi in ((0,xl,xr),(1,yl,yr)):
                start=math.ceil(lo/tick)
                for i in range(start,min(start+26,1+math.floor(hi/tick))):
                    x,y=pt((i*tick,i*tick))
                    if axis==0:s.line([(x,top+12),(x,bottom-12)],'#e4eae4',.8,2)
                    else:s.line([(L+12,y),(MR-12,y)],'#e4eae4',.8,2)
            a=L+24;b=bottom-27
            s.line([(a,b-7),(a,b),(a+spacing,b),(a+spacing,b-7)],INK,2.1,5)
            txt(a+spacing+12,b+5,_trim(tick,5)+' '+g['unit'],16,INK,True,w=118)
            block.append((a-6,b-22,a+spacing+127,b+14))
        else:
            txt(L+23,bottom-23,t('图面单位未知，省略比例尺','Map units unavailable. Scale omitted.'),15,MUTED,w=418)
            block.append((L+15,bottom-47,L+444,bottom))
        x=MR-39;y=bottom-23
        s.line([(x,y),(x,y-34)],INK,2.3,5);_arrow(s,(x,y),(x,y-39),INK,11,5)
        txt(x-16,y-9,'+Y',16,INK,True,'end')
        block.append((x-52,y-45,x+14,y+10))
        def priority(key):return 0 if key in self.direct else 1 if key in self.indirect else 2
        for key,r in sorted(polygons.items(),key=lambda rec:-priority(rec[0])):
            i=priority(key)
            s.poly(r,(DIRECT,INDIRECT,OTHER)[i],(GREEN,'#6da28f','#a1b5ac')[i],(2.3,1.6,1.1)[i],3)
        keypoints={}
        for tag,path in sorted(links.items(),key=lambda pair:(pair[0] in g['local'],pair[0]==self.focus)):
            near=tag in g['local'];focus=tag==self.focus
            col=FOCUS if focus else (BRANCH if near else AUX)
            width=5.6 if focus else 4 if near else 1.8
            s.line(path,PAPER,width+3.4,4);s.line(path,col,width,4)
            parts=[(math.dist(a,b),a,b) for a,b in zip(path,path[1:])]
            length,a,b=max(parts,key=lambda q:q[0])
            middle=((a[0]+b[0])*.5,(a[1]+b[1])*.5)
            keypoints[tag]=middle
            if length>29:
                p=(a[0]+(b[0]-a[0])*.57,a[1]+(b[1]-a[1])*.57)
                _arrow(s,a,p,col,18 if near else 12,4)
            if len(links)<320 or near:
                for dist,a,b in parts:
                    m=max(1,math.ceil(dist/12))
                    for i in range(m):
                        x=a[0]+(b[0]-a[0])*i/m;y=a[1]+(b[1]-a[1])*i/m
                        block.append((x-5,y-5,x+5,y+5))
        adjacent={_key(z['other']) for z in self.links}
        for key,(x,y) in sorted(coords.items(),key=lambda pair:pair[0]==self.id):
            focus=key==self.id
            radius=10 if focus else 6 if key in adjacent else 4.3
            if focus:
                s.circle(x,y,16,None,FOCUS,2.2,5)
                s.circle(x,y,12,PAPER,g=5)
            s.circle(x,y,radius,FOCUS if focus else PAPER,PAPER if focus else BRANCH if key in adjacent else MUTED,2.2,5)
            if focus:s.circle(x,y,3,PAPER,g=5)
            block.append((x-radius-6,y-radius-6,x+radius+6,y+radius+6))
        def tag(x,y,name,col,size,pad,solid=False):
            # Long IDs may shrink in the map only. The selected node also has
            # its full identifier in the title, and the link in the profile.
            size=max(13,min(size,int(237/max(.1,_ems(name,True)))))
            w=min(238,size*_ems(name,True))+14
            h=size+10
            for step in (0,18,35):
                for u,v in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)):
                    tx=x+(w*.5+pad+step)*u;ty=y+(h*.5+pad+step)*v
                    box=tx-w*.5,ty-h*.5,tx+w*.5,ty+h*.5
                    if not free(box):continue
                    block.append(box)
                    target=(tx-u*(w*.5),ty-v*h*.5)
                    if step or solid:
                        radius=15 if name==self.node else 5
                        dist=math.dist((x,y),target)
                        if dist>radius:
                            a=x+(target[0]-x)*radius/dist,y+(target[1]-y)*radius/dist
                            s.line([a,target],col,1.4,5)
                    s.r(box[0],box[1],w,h,col if solid else PAPER,g=5)
                    txt(tx,ty+size*.36,name,size,PAPER if solid else col,True,'middle',w-10)
                    return True
            return False
        tag(*coords[self.id],self.node,INK,20,19,True)
        for link in self.links[:10]:
            key=_key(link['id'])
            if key in keypoints:tag(*keypoints[key],link['id'],FOCUS if key==self.focus else BRANCH,16,12,True)
        for key in sorted(adjacent-{self.id}):
            if key in coords:tag(*coords[key],g['nodes'][key],BRANCH,15,13)
        for key,r in sorted(polygons.items(),key=lambda rec:priority(rec[0]))[:150]:
            i=priority(key)
            size=(20,18,16)[i];name=g['subs'][key]
            size=max(13,min(size,int(145/max(.1,_ems(name,i<2)))))
            wide=_ems(name,i<2)*size+13
            if wide>180:continue
            spot=_label_slot(r,wide,size+12,free)
            if not spot:continue
            x,y=spot;block.append((x-wide*.5,y-size*.5-5,x+wide*.5,y+size*.5+5))
            txt(x,y+size*.35,name,size,INK if i<2 else '#536d63',i<2,'middle')
        if len(coords)<=44:
            for key,(x,y) in coords.items():
                if key!=self.id and key not in adjacent:tag(x,y,g['nodes'][key],MUTED,13,11)
        labels=[(t('直接汇入','Direct'),DIRECT),(t('间接汇入','Indirect'),INDIRECT),
                (t('其余分区','Other areas'),OTHER),(t('其他相邻连接','Other adjacent'),BRANCH),(t('选取连接','Featured link'),FOCUS)]
        if not self.links:labels=labels[:3]
        for i,(label,col) in enumerate(labels):
            a=L+188*i
            if i<3:s.r(a,955,22,14,col,g=5)
            else:
                s.line([(a,962),(a+23,962)],col,3.6,5)
                _arrow(s,(a,962),(a+28,962),col,11,5)
            txt(a+36,968,label,15,INK,True,w=147)
        missed=len(g['subs'])-len(g['rings'])
        missed_lines=g['n_links']-len(links)
        text=t('直接汇入分区  ','Direct areas  ')+(', '.join(self.n['direct']) or '—')
        text+=t('      /      间接汇入分区  ','      /      Indirect areas  ')+(', '.join(self.n['indirect']) or '—')
        if missed or missed_lines or len(coords)<len(g['nodes']):
            text=t(f'缺图形的分区 {missed} 个，未绘连接 {missed_lines} 条，未定位节点 {len(g["nodes"])-len(coords)} 个。',
                   f'Cannot map {missed} areas, {missed_lines} links and {len(g["nodes"])-len(coords)} nodes.')
        txt(L,997,text,15,MUTED,w=MR-L)

    def profile(self):
        s=self.s;t=self.t;txt=self.txt
        a=X+22;b=R-22
        s.r(X,228,R-X,340,PALE,g=2)
        txt(X,206,t('02   相邻管底','02   Adjacent invert') if self.links else
            t('02   节点记录','02   Node record'),23,INK,True)
        if not self.links:
            txt(a,278,t('无相邻连接','No adjacent links'),25,MUTED,True,w=b-a)
            txt(a,321,t('此节点没有相邻管段，不能绘制管底纵断面。','No adjacent conduit is available for a profile.'),17,MUTED,w=b-a)
            z=self.n.get('invert')
            for j,(name,v) in enumerate([(t('节点编号','Node'),self.node),(t('模型类型','Model type'),self.n.get('kind','—')),
                    (t('节点底标高','Node invert'),_show(z,3)+' '+self.length if _num(z) else '—')]):
                y=387+j*60
                s.line([(a,y-35),(b,y-35)],GRID,1,6)
                txt(a,y,name,17,INK,True,w=136)
                txt(b,y,v,19,INK,True,'end',386)
            return
        z=self.links[0];geometry=z['geometry']
        valid=geometry in ('input','clamped') and all(_num(z.get(v)) for v in ('from_z','to_z','length','slope_pct'))
        txt(R,206,z['id'],21,FOCUS,True,'end',321)
        txt(a,265,t('模型正向','Model direction'),15,MUTED,True,w=162)
        names=z['from']+'    →    '+z['to']
        txt(b,265,names,19,INK,True,'end',373)
        if not valid:
            txt(a,346,t('管底剖面不可用','No invert profile'),24,MUTED,True,w=b-a)
            txt(a,398,t('未取得可核实的两端管底或管长。','The link lacks verified conduit endpoints or length.'),16,MUTED,w=b-a)
            txt(a,438,z['kind']+'   /   '+z['id'],16,MUTED,w=b-a)
            return
        x1=a+36;x2=b-36
        checked=[z,self.other.get(self.focus)]
        if any(q and q.get('status')=='ok' and _num(q.get('negative')) and q['negative']<0 for q in checked):
            txt(a,299,t('保存序列出现反向流动','Reverse flow recorded'),15,FOCUS,True,w=393)
        diff=z['drop']
        dy=62 if diff>1e-9 else -62 if diff< -1e-9 else 0
        y1=374-dy*.5;y2=374+dy*.5
        col=FOCUS if z['adverse'] else BRANCH
        s.line([(x1-14,430),(x2+14,430)],'#b3c8bf',1,6)
        s.line([(x1,y1),(x2,y2)],col,3.5,6)
        for x,y,v,side in [(x1,y1,z['from_z'],'start'),(x2,y2,z['to_z'],'end')]:
            s.line([(x,y),(x,433)],MUTED,1.2,6)
            s.circle(x,y,6,PAPER,col,2.5,6)
            txt(x,y-17,_show(v,3)+' '+self.length,17,INK,True,side,222)
        txt((x1+x2)*.5,453,t('模型管长  ','Model length  ')+_trim(z['length'])+' '+self.length,16,INK,True,'middle',440)
        txt(a,495,t('逆坡','Adverse grade') if z['adverse'] else t('管底坡降','Invert grade'),20,col,True,w=205)
        txt(b,496,_show(z['slope_pct'],3,True)+'%',28,col,True,'end',258)
        note=t('坡降 = 起端减终端的管底高差 / 模型管长','Grade = start invert minus end invert, divided by length')
        txt(a,529,note,15,MUTED,w=b-a)
        txt(a,553,t('纵横比例不同','Unequal axis scales')+
            (t('   ·   管端采用已确认的节点底修正','   ·   Clamped offset confirmed') if geometry=='clamped' else
            t('   ·   只示管底线，不示水面','   ·   Invert only, water surface omitted')),14,MUTED,w=b-a)

    def signed(self,z,key,timed=False):
        if not z or z.get('status')!='ok':return self.t('缺报','N/A')
        v=z.get(key)
        if not _num(v):return '—'
        if timed:
            i=z.get(key+'_i')
            if not isinstance(i,int):return '—'
            d=self.stamp+timedelta(seconds=i*self.step)
            return d.strftime('%m-%d %H:%M:%S')
        return _show(v,3,True)

    def flows(self):
        s=self.s;t=self.t;txt=self.txt
        txt(X,612,t('03   相邻连接极值','03   Link extrema') if self.links else
            t('03   直接汇入分区','03   Direct catchments'),23,INK,True)
        if not self.links:
            s.r(X,636,R-X,43,INK,g=2)
            for x,name in [(X+15,t('分区','Area')),(X+201,t('模型出口','Outlet')),(X+405,t('现状不透水率','Base impervious'))]:
                txt(x,664,name,16,PAPER,True,w=171)
            for i,tag in enumerate(self.n['direct'][:5]):
                row=self.g['params'].get(_key(tag),[])
                y=718+i*43
                for x,value in [(X+15,tag),(X+201,self.node),(X+405,row[4]+'%' if len(row)>4 else '—')]:
                    txt(x,y,value,17,INK,True,w=168)
                s.line([(X,y+10),(R,y+10)],GRID,1,2)
            if not self.n['direct']:txt(X+15,718,t('无直接汇入分区','No direct catchment'),17,MUTED,w=500)
            if len(self.direct)>5:txt(X+15,945,t('仅列前 5 个分区','First five areas shown'),15,MUTED,w=545)
            txt(X,985,t('分区出口可直接指定节点，未在此推算汇入流量。','Outlet assignments do not quantify the inflow.'),16,MUTED,w=588)
            return
        txt(R,611,t('保存间隔 ','Sampled every ')+_trim(self.step)+' s    /    '+self.unit,15,MUTED,True,'end',305)
        z=self.links[0]
        x=X+14;hi=R-190;lo=R-12
        s.r(X,634,R-X,43,INK,g=2)
        txt(x,663,z['id'],17,PAPER,True,w=198)
        txt(hi,663,t('最大正流','Positive max'),16,PAPER,True,'end',170)
        txt(lo,663,t('最小负流','Negative min'),16,PAPER,True,'end',163)
        rows=[(t('现状','Base') if self.dn else t('本案','Case'),z)]
        if self.dn:rows.append((t('方案','Design'),self.other.get(self.focus)))
        for i,(label,v) in enumerate(rows):
            y=709+i*72
            txt(x,y,label,17,INK,True,w=140)
            txt(x,y+22,t('首次出现','First at'),14,MUTED,w=143)
            for key,a,c in (('positive',hi,BLUE),('negative',lo,WARM)):
                txt(a,y,self.signed(v,key),22,c,True,'end',160)
                txt(a,y+22,self.signed(v,key,True),14,MUTED,False,'end',162)
            s.line([(X,y+33),(R,y+33)],GRID,1,2)
        pos=840 if self.dn else 770
        if len(self.links)>1:
            extra=self.links[1:4 if self.dn else 6]
            txt(x,pos,t('其他相邻连接  ·  ','Other links  ·  ')+(t('现状','Base') if self.dn else t('本案','Case'))+
                f'   {len(extra)} / {len(self.links)-1}',15,INK,True,w=314)
            txt(hi,pos,t('正流','Positive'),15,MUTED,True,'end',105)
            txt(lo,pos,t('负流','Negative'),15,MUTED,True,'end',128)
            for j,w in enumerate(extra,1):
                y=pos+j*27
                txt(x,y,w['id']+'   '+w['from']+' → '+w['to'],15,INK,w=313)
                txt(hi,y,self.signed(w,'positive'),15,BLUE,True,'end',113)
                txt(lo,y,self.signed(w,'negative'),15,WARM,True,'end',133)
        else:
            y=pos+7
            txt(x,y,t('正流','Positive')+'     '+z['from']+'  →  '+z['to'],16,BLUE,True,w=548)
            txt(x,y+34,t('负流','Negative')+'     '+z['to']+'  →  '+z['from'],16,WARM,True,w=548)
            txt(x,y+67,t('极值按整个保存序列提取。','Extrema use the full saved series.'),15,MUTED,w=544)
        txt(X,961,t('“—”表示未记录该方向的流量，缺报不作零值处理。',
                    'A dash means no sample in that direction. N/A means missing.'),15,MUTED,w=590)
        txt(X,989,t('时间为模型时钟，月-日 时:分:秒。','Model clock, month-day hh:mm:ss.'),15,MUTED,w=585)

    def foot(self):
        t=self.t;txt=self.txt;s=self.s
        s.line([(L,1016),(R,1016)],INK,1.3,2)
        note=t('分区按输入文件的出水口和连接方向分类。间接汇入包括经过其他分区或上游节点的路径。其余分区在该拓扑上不通往所选节点。',
            'Direct areas drain to this node. Indirect paths run via another area or upstream node. Other areas have no such path in the input network.')
        reading=t('从模型起点到终点为正向。负流表示保存时刻出现反向流动。逆坡描述管底几何，不能单凭坡降解释溢流。',
                  'Positive follows the input direction. A negative sample records reverse flow. An adverse invert grade alone cannot explain flooding.')
        if not self.links:reading=t('缺少邻接关系，无法判断流向或管底坡降。','Without adjacent links, flow direction and conduit grade are unavailable.')
        if self.n.get('cycle') or self.n.get('sub_cycle'):
            note=t('存在有向环路。分类仅表示沿输入方向可达，不能分摊各分区对溢流的贡献。',
                   'The input contains a cycle. Directed reachability does not assign flood contributions.')
        warning=t('图中表达模型位置及拓扑关系，不能从邻接、反向流量或管底高程推算地面积水范围与水深。',
                  'The plan describes model topology. Connectivity, reverse flow and invert elevation cannot establish surface inundation or depth.')
        for j,(k,z) in enumerate([(t('汇水关系','Drainage'),note),(t('方向','Direction'),reading),(t('判读边界','Scope'),warning)]):
            y=1053+j*41
            txt(L,y,k,16,INK,True,w=99)
            txt(164,y,z,16,INK if j==2 else MUTED,j==2,w=1460)

    def draw(self):
        self.header();self.map();self.profile();self.flows();self.foot()
        return self.s


def overview(study,lang,inp):
    geom=_map(study,inp)
    return _Plan(study,geom,lang).draw() if geom else None


def write(folder,study,lang,inp):
    s=overview(study,lang,inp)
    if s is None:return []
    folder=Path(folder)
    files=['Context.'+k for k in ('svg','pdf','png','psd')]
    if not folder.is_dir():raise FileNotFoundError(folder)
    if any((folder/f).exists() or (folder/f).is_symlink() for f in files):
        raise FileExistsError('该位置图已存在 / Context sheet already exists')
    (folder/files[0]).write_text(s.svg(),'utf8')
    pdf_book(folder/files[1],[s])
    with s.pixels(150) as im:im.save(folder/files[2],dpi=(150,150))
    save_editable_psd(folder/files[3],s,150)
    return files

