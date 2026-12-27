"""Full extent 2D map exchange. Rebuild strictly from the loaded INP on every request.
No filesystem paths, active content or renderer input are accepted from the client.
"""
from __future__ import annotations

import base64
from collections import defaultdict
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
from html import escape
import math
import os
from pathlib import Path
import re
import threading

SAVING = threading.Lock()
NODES = ('JUNCTIONS', 'OUTFALLS', 'STORAGE', 'DIVIDERS')
LINKS = ('CONDUITS', 'PUMPS', 'ORIFICES', 'WEIRS', 'OUTLETS')
KINDS = {'SUBCATCHMENTS':'areas', **dict.fromkeys(LINKS,'links'),
         **dict.fromkeys(NODES,'nodes'), 'RAINGAGES':'gages', 'LABELS':'labels'}
FORMATS = ('map','dxf','emf','svg','png')
MARKS = ('open','solid','square')
SECTIONS = ('COORDINATES','VERTICES','POLYGONS','SYMBOLS','LABELS')
ALLOWED = frozenset(KINDS) | set(SECTIONS) | {'MAP'}
UNITS = {'METERS':6,'FEET':2,'DEGREES':0,'NONE':0}
# Layer, colour, and CAD fallback colour. Never let a model identifier name a CAD layer.
STYLE = {'SUBCATCHMENTS':('#429283',73),'CONDUITS':('#215476',5),
    'PUMPS':('#72509a',202),'WEIRS':('#b3743e',32),'ORIFICES':('#b3525a',14),
    'OUTLETS':('#406e9a',154),'JUNCTIONS':('#1a5277',5),'DIVIDERS':('#4b6781',144),
    'STORAGE':('#765f9a',201),'OUTFALLS':('#d35f27',30),'RAINGAGES':('#2788ac',133),
    'LABELS':('#203e4e',7),'ID_SUBCATCHMENTS':('#216858',74),'ID_GAGES':('#21738d',134),
    'ID_NODES':('#173d54',7),'ID_LINKS':('#475e70',8)}
GEOMETRY = frozenset(KINDS.values())
WHITE = '#ffffff'
INPUT_ERROR = '地图参数无效 / Invalid map options'

def require(ok, message=INPUT_ERROR):
    if not ok:
        raise ValueError(message)

def fmt(x):
    return ('0' if x == 0 else repr(float(x)).removesuffix('.0'))

def scalar(x):
    v=float(x)
    if not math.isfinite(v) or abs(v)>1e14:
        raise ValueError('Invalid map coordinate')
    return v

def clean(token):
    return token[1:-1] if token.startswith('"') and token.endswith('"') else token

def tokens(line):
    # Preserve quoted labels, anchors and names. Drop comments; never export input metadata.
    quote=False
    start=None
    for pos,ch in enumerate(line):
        if not quote and (ch.isspace() or ch==';'):
            if start is not None:
                yield line[start:pos]
                start=None
            if ch==';':
                return
        else:
            if start is None:
                start=pos
            if ch=='"':
                quote=not quote
    require(not quote,'标注或编号引号未闭合 / Unclosed quote in map data')
    if start is not None:
        yield line[start:]

def tables(text):
    require(isinstance(text,str) and 0<len(text)<=32*1024*1024,
            '工程为空或超过地图处理上限 / Missing or oversized project')
    rows=defaultdict(list)
    name=''
    count=0
    for s in text.lstrip('\ufeff').splitlines():
        s=s.strip()
        if not s or s.startswith(';'):
            continue
        if s.startswith('['):
            name=s[1:].split(']',1)[0].strip().upper()
        elif name in ALLOWED:
            count+=1
            require(count<=300000 and len(s)<=8192, '地图数据过大 / Too many map records or long lines')
            row=list(tokens(s))
            if row:
                rows[name].append(row)
    return rows

def safe_text(text, max_len=255):
    require(0<len(text)<=max_len and not re.search(r'[\x00-\x1f\x7f\ud800-\udfff\ufffe\uffff]',text),
            '编号或标注过长、含控制字符 / Invalid or oversized ID or label')
    return text

@dataclass
class Feature:
    section: str
    label: str
    pts: list
    fields: tuple = ()

def middle(pts):
    lens=[math.dist(a,b) for a,b in zip(pts,pts[1:])]
    half=sum(lens)/2
    for d,a,b in zip(lens,pts,pts[1:]):
        if d and half<=d:
            return a[0]+(b[0]-a[0])*half/d,a[1]+(b[1]-a[1])*half/d
        half-=d
    return pts[0]

def centre(pts):
    x0,y0=pts[0]
    rel=[(x-x0,y-y0) for x,y in pts]
    w=sx=sy=0.
    for (x,y),(u,v) in zip(rel,rel[1:]+rel[:1]):
        k=x*v-y*u
        w+=k
        sx+=(x+u)*k
        sy+=(y+v)*k
    if w:
        a,b=x0+sx/(3*w),y0+sy/(3*w)
    else:
        a,b=x0+sum(x for x,y in rel)/len(pts),y0+sum(y for x,y in rel)/len(pts)
    # A concave boundary can have its centroid outside. Try an interior chord for the ID.
    low,high=min(y for x,y in pts),max(y for x,y in pts)
    for scan in (b, low+(high-low)*.5, low+(high-low)*.25, low+(high-low)*.75):
        cuts=sorted(x+(scan-y)*(u-x)/(v-y) for (x,y),(u,v) in zip(pts,pts[1:]+pts[:1])
                    if (y>scan)!=(v>scan))
        pairs=list(zip(cuts[::2],cuts[1::2]))
        if any(l<a<r for l,r in pairs):return a,scan
        if pairs:
            l,r=max(pairs,key=lambda pair:pair[1]-pair[0])
            if l<r:return l+(r-l)/2,scan
    return pts[0]

def text_width(s,h):
    return sum(.72 if ord(c)<128 else 1.07 for c in s)*h

def layout_ids(labels,geo,frame,span):
    """Keep physical positions and user annotations fixed. Route optional IDs around other ink."""
    if len(geo)>5000 or sum(len(o.pts) for o in geo)>50000:return labels
    blocked=defaultdict(int)
    k=500/span
    def xy(x,y):
        return round((x-frame[0])*k),round((y-frame[1])*k)
    def box(x,y,w,h):
        i,j=xy(x,y)
        return (max(0,i+120),j-round(.3*h*k)-1,round(w*k)+3,round(1.4*h*k)+2)
    def score(rect,write=False):
        i,j,w,h=rect
        line=((1<<w)-1)<<i
        if write:
            for n in range(j,j+h):blocked[n]|=line
        else:return sum((blocked[n]&line).bit_count() for n in range(j,j+h))
    for o in geo:
        if o.section=='LABELS':continue
        if o.section in NODES or o.section=='RAINGAGES':
            i,j=xy(*o.pts[0])
            for n in range(j-4,j+5):blocked[n]|=511<<(i+117)
        else:
            points=[xy(*p) for p in o.pts]
            if o.section=='SUBCATCHMENTS':points.append(points[0])
            for (i,j),(u,v) in zip(points,points[1:]):
                steps=min(512,max(1,abs(i-u),abs(j-v)))
                for n in range(steps+1):
                    blocked[j+round((v-j)*n/steps)]|=7<<(120+i+round((u-i)*n/steps))
    result=[]
    for layer,(x,y),s,h in sorted(labels,key=lambda r:0 if r[0]=='LABELS' else 1):
        w=text_width(s,h)
        if layer in ('ID_NODES','ID_GAGES','ID_LINKS'):
            gap=span*(.005 if layer=='ID_LINKS' else .008)
            x-=gap
            y-=span*(.005 if layer=='ID_LINKS' else .007)
            choices=[(x+gap,y+gap),(x-w-gap,y+gap),(x+gap,y-gap-h*.78),(x-w-gap,y-gap-h*.78),
                     (x-w/2,y+gap),(x-w/2,y-gap-h*.78),(x+gap,y-h*.34),(x-w-gap,y-h*.34)]
            x,y=min(choices,key=lambda p:score(box(*p,w,h))+
                    (10000 if p[0]<frame[0]-.01*span or p[1]<frame[1]-.01*span else 0))
        score(box(x,y,w,h),True)
        result.append((layer,(x,y),s,h))
    return result

class Drawing:
    def __init__(self,a):
        require(isinstance(a,dict) and a.get('format') in FORMATS)
        self.format=a['format']
        self.classic=a.get('classic',False)
        require(type(self.classic) is bool and (not self.classic or self.format in ('map','dxf','emf')))
        self.mark=a.get('symbol','open')
        self.ids=a.get('ids',False)
        self.width=a.get('width',2560)
        layers=a.get('layers',sorted(GEOMETRY))
        require(self.mark in MARKS and type(self.ids) is bool)
        require(type(self.width) is int and self.width in (1440,2560,4096))
        require(type(layers) is list and layers and all(type(k) is str and k in GEOMETRY for k in layers))
        if self.classic:
            layers=['nodes','links','labels'] if self.format=='dxf' else sorted(GEOMETRY)
            self.ids=False
            if self.format!='dxf':self.mark='open'
        self.available={k:0 for k in sorted(GEOMETRY)}
        self.omitted=[]
        self.counts=defaultdict(int)
        self.geo=[]
        self.rows=defaultdict(list)
        self.unit='NONE'
        self.declared=None
        self.changed=False
        self.orphans=0
        data=tables(a.get('text'))
        for row in data['MAP']:
            if row[0].upper()=='UNITS' and len(row)>=2:
                self.unit=row[1].upper()
            if row[0].upper()=='DIMENSIONS':
                try:
                    l,b,r,t=map(scalar,row[1:5])
                    if l<r and b<t:self.declared=(l,b,r,t)
                except ValueError:
                    pass
        if self.unit not in UNITS:self.unit='NONE'
        coords=defaultdict(list)
        bad=set()
        for s in SECTIONS[:-1]:
            for row in data[s]:
                key=s,clean(row[0]).upper()
                try:
                    x,y=map(scalar,row[1:3])
                    coords[key].append((x,y))
                except ValueError:
                    bad.add(key)
        seen=set()
        node_xy={}
        for sec in (*NODES,'SUBCATCHMENTS',*LINKS,'RAINGAGES','LABELS'):
            group=KINDS[sec]
            self.available[group]+=len(data[sec])
            for i,row in enumerate(data[sec],1):
                ident=safe_text(clean(row[0])) if sec!='LABELS' else str(i)
                key=ident.upper()
                typ=('COORDINATES' if sec in NODES else 'POLYGONS' if sec=='SUBCATCHMENTS' else
                     'VERTICES' if sec in LINKS else 'SYMBOLS' if sec=='RAINGAGES' else 'LABELS')
                if sec!='LABELS':
                    require((typ,key) not in seen,
                        '重复对象编号 / Duplicate map identity · '+sec+' · '+ident)
                    seen.add((typ,key))
                if group not in layers and sec not in NODES and self.format!='map':
                    continue
                pts=coords.get((typ,key),[])
                invalid=(typ,key) in bad
                extra=()
                if typ=='LABELS':
                    try:
                        x,y=map(scalar,row[:2])
                        ident=safe_text(clean(row[2]))
                        require('"' not in ident)
                        pts=[(x,y)]
                        extra=tuple(row[3:])
                        if len(extra)>5 or any('"' in clean(s) or not re.fullmatch(r'"[^"\r\n]*"|[^\s";]+',s) for s in extra):invalid=True
                    except (ValueError,IndexError):
                        invalid=True
                elif typ=='VERTICES':
                    p,q=(node_xy.get(clean(v).upper()) for v in (row[1:3]+['',''])[:2])
                    invalid=invalid or p is None or q is None
                    if not invalid:
                        pts=[p,*pts,q]
                        invalid=len(set(pts))<2
                elif typ=='POLYGONS':
                    invalid=invalid or len(set(pts))<3
                else:
                    invalid=invalid or len(pts)!=1
                    if not invalid and sec in NODES:node_xy[key]=pts[0]
                if group not in layers and self.format!='map':continue
                if invalid:
                    self.omitted.append(sec+' · '+ident[:56])
                    continue
                self.geo.append(Feature(sec,ident,pts,extra))
                self.counts[group]+=1
                if typ=='LABELS':
                    self.rows[typ].append((fmt(x),fmt(y),'"'+ident+'"',*extra))
                else:
                    for x,y in (pts[1:-1] if typ=='VERTICES' else pts):
                        self.rows[typ].append((row[0],fmt(x),fmt(y)))
        self.orphans=len((set(coords)|bad)-seen)
        require(self.geo,'所选图层没有可用坐标，请检查区段和几何 / No usable coordinates in these layers')
        require(len(self.geo)<=40000,'对象过多，请分图层输出 / Too many features, export one layer at a time')
        self.geo.sort(key=lambda o:0 if o.section=='SUBCATCHMENTS' else 1 if o.section in LINKS else 3 if o.section=='LABELS' else 2)
        xmin=min(x for o in self.geo for x,y in o.pts)
        ymin=min(y for o in self.geo for x,y in o.pts)
        xmax=max(x for o in self.geo for x,y in o.pts)
        ymax=max(y for o in self.geo for x,y in o.pts)
        self.bounds=(xmin,ymin,xmax,ymax)
        frame=self.declared or self.bounds
        left,bottom,right,top=frame
        if self.declared and (left>xmin or bottom>ymin or right<xmax or top<ymax):
            self.changed=True
        left,bottom=min(xmin,left),min(ymin,bottom)
        right,top=max(xmax,right),max(ymax,top)
        span=max(right-left,top-bottom)
        if span==0:
            span=0.001 if self.unit=='DEGREES' else 1.
        require(span>1e-14,'坐标范围太小 / Degenerate map extent')
        if right<=left:left,right=left-span*.2,right+span*.2
        if top<=bottom:bottom,top=bottom-span*.2,top+span*.2
        self.frame=(left,bottom,right,top)
        self.ids=self.ids and self.format!='map'
        self.mark='open' if self.format=='map' else self.mark
        self.span=max(top-bottom,right-left)
        self.radius=self.span*.005
        self.font=self.span*.0115
        self.labels=[]
        for o in self.geo:
            if o.section=='LABELS':
                self.labels.append(('LABELS',o.pts[0],o.label,self.font*1.2))
            elif self.ids:
                if o.section in LINKS:
                    x,y=middle(o.pts)
                    label=('ID_LINKS',(x+self.radius,y+self.radius),o.label,self.font*.85)
                elif o.section=='SUBCATCHMENTS':
                    x,y=centre(o.pts)
                    label=('ID_SUBCATCHMENTS',(x,y),o.label,self.font)
                else:
                    x,y=o.pts[0]
                    label=('ID_GAGES' if o.section=='RAINGAGES' else 'ID_NODES',
                           (x+self.radius*1.6,y+self.radius*1.4),o.label,self.font)
                self.labels.append(label)
        if self.ids:
            self.labels=layout_ids(self.labels,self.geo,self.frame,self.span)
        # Additional image margin is for annotations only. It does not change model coordinates.
        margin=self.span*.028
        for _,(x,y),text,h in self.labels:
            right=max(right,x+sum(.78 if ord(ch)<128 else 1.1 for ch in text)*h)
            bottom=min(bottom,y-h*.39)
            top=max(top,y+h*1.1)
        self.imagebox=(left-margin,bottom-margin,right+margin,top+margin)
        w,h=right-left+2*margin,top-bottom+2*margin
        factor=1440/max(w,h)
        self.W,self.H=max(1,round(w*factor)),max(1,round(h*factor))
        self.scale=min(self.W/w,self.H/h)
        if self.classic and self.format=='emf':
            # The sample viewport ratio is only a layout convention, not a model unit.
            left,bottom,right,top=self.frame
            self.W,self.H=1440,round(1440*401/508)
            self.scale=min(self.W/(right-left),self.H/(top-bottom))
            mx=(left+right)/2;my=(bottom+top)/2
            self.imagebox=(mx-self.W/self.scale/2,my-self.H/self.scale/2,
                           mx+self.W/self.scale/2,my+self.H/self.scale/2)
            self.radius=3*1440/508/self.scale
            self.targets={clean(r[0]).upper():clean(r[2]).upper() for r in data['SUBCATCHMENTS'] if len(r)>2}
            self.markers={o.label.upper():tuple(sum(t)/len(t) for t in zip(*o.pts))
                          for o in self.geo if o.section=='SUBCATCHMENTS'}
            self.destinations={**self.markers,**node_xy}
            self.connections=sum(key in self.destinations for key in self.targets.values())
        if self.classic and self.format=='dxf':
            # Display widths measured from the 1000-unit 5.1 export. Scale relative
            # to the drawing, not hydraulic pipe dimensions or design footprints.
            self.radius=1.52399992942810*(self.span/1000)
            self.pen_width=.508000016212463*(self.span/1000)
        self.non_ascii=any(not token.isascii() for rows in self.rows.values() for row in rows for token in row)

    def point(self,pt):
        return ((pt[0]-self.imagebox[0])*self.scale,(self.imagebox[3]-pt[1])*self.scale)

    def info(self):
        return dict(format=self.format,classic=self.classic,unit=self.unit,bounds=self.bounds,frame=self.frame,
                    expanded=self.changed,available=self.available,counts=dict(self.counts),skipped=len(self.omitted),
                    examples=self.omitted[:4],orphans=self.orphans,non_ascii=self.non_ascii,
                    pixels=[round(self.W*self.width/1440),round(self.H*self.width/1440)])

    def as_map(self):
        if self.classic:return self.swmm_map()
        lines=['[MAP]','DIMENSIONS\t'+'\t'.join(map(fmt,self.frame)),'UNITS\t'+self.unit]
        for k in SECTIONS:
            if k in SECTIONS[:3] or self.rows[k]:
                lines+=['','['+k+']']
                lines.extend('\t'.join(row) for row in self.rows[k])
        return ('\r\n'.join(lines)+'\r\n').encode('utf-8')

    def swmm_map(self):
        """5.1 coordinate table spacing and CRLF; never round away sub-millimetre data."""
        def value(x):
            s=f'{float(x):.3f}'
            return s if float(s)==float(x) else fmt(x)
        lines=['','[MAP]','DIMENSIONS '+' '.join(map(value,self.frame)),'Units      '+self.unit.title(),'']
        columns=(('COORDINATES','Node'),('VERTICES','Link'),('POLYGONS','Subcatchment'),('SYMBOLS','Gage'))
        for sec,name in columns:
            lines+=['['+('Polygons' if sec=='POLYGONS' else sec)+']',
                    f';;{name:<14} {"X-Coord":<18} {"Y-Coord":<18}',
                    ';;-------------- ------------------ ------------------']
            for key,x,y in self.rows[sec]:
                lines.append(f'{key:<16} {value(x):<18} {value(y):<18}')
            lines.append('')
        if self.rows['LABELS']:
            lines.append('[LABELS]')
            for x,y,*words in self.rows['LABELS']:
                lines.append(' '.join((value(x),value(y),*words)))
            lines.append('')
        return ('\r\n'.join(lines)+'\r\n').encode('utf-8')

    def swmm_dxf(self):
        """Topology-only ASCII profile using POLYLINE/VERTEX records, not the CAD design layers."""
        lines=[]
        def emit(*pairs):
            lines.extend(str(p) for p in pairs)
        def val(x):
            x=float(x)
            mantissa,exponent=f'{x: .14E}'.split('E')
            return mantissa+'E'+f'{int(exponent):+05d}'
        def point(p,i=0):
            emit(10+i,val(p[0]),20+i,val(p[1]))
        def polyline(k,pts,w,bulge=0):
            emit(0,'POLYLINE',8,k,66,1,40,val(w),41,val(w),62,7)
            for x,y in pts:
                emit(0,'VERTEX',8,k)
                point((x,y));emit(30,'0.0',42,val(bulge))
            emit(0,'SEQEND')
        emit(0,'SECTION',2,'HEADER',9,'$EXTMIN');point(self.frame[:2]);emit(9,'$EXTMAX');point(self.frame[2:])
        emit(0,'ENDSEC',0,'SECTION',2,'TABLES',
             0,'TABLE',2,'LTYPE',70,1,0,'LTYPE',2,'CONTINUOUS',70,64,3,'SOLID LINE',72,65,73,0,40,'0.0',
             0,'ENDTAB',0,'TABLE',2,'LAYER',70,4)
        for k in ('Links','Nodes','Arrows','Labels'):
            emit(0,'LAYER',2,k,70,0,62,7,6,'CONTINUOUS')
        emit(0,'ENDTAB',0,'TABLE',2,'VIEW',70,0,0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
        for o in self.geo:
            if o.section in LINKS:polyline('Links',o.pts,self.pen_width)
            if o.section not in NODES:continue
            p=o.pts[0];x,y=p;r=self.radius
            mark=self.mark if o.section=='JUNCTIONS' else 'open'
            if mark=='open':
                emit(0,'CIRCLE',8,'Nodes');point(p);emit(40,val(r),62,7)
            elif mark=='solid':
                polyline('Nodes',[(x-r/2,y),(x+r/2,y),(x-r/2,y)],r,1)
            else:
                emit(0,'SOLID',8,'Nodes')
                for i,(a,b) in enumerate(((-1,-1),(1,-1),(-1,1),(1,1))):point((x+a*r,y+b*r),i)
                emit(62,7)
        for _,p,text,height in self.labels:
            text=text.replace('\\','\\U+005C').replace('%','\\U+0025')
            # No code-page declarations in this legacy profile. Escape to ASCII UTF-16 code units.
            def escape_unit(c):
                b=c.encode('utf-16-le')
                return ''.join('\\U+%04X'%int.from_bytes(b[i:i+2],'little') for i in range(0,len(b),2))
            text=''.join(c if ord(c)<128 else escape_unit(c) for c in text)
            emit(0,'TEXT',8,'Labels');point(p);emit(40,val(height),1,text,62,7)
        emit(0,'ENDSEC',0,'EOF')
        return ('\r\n'.join(lines)+'\r\n').encode('ascii')

    def classic_commands(self):
        """Match the 5.1 static catchment marks, outlet connections and unlabelled networks."""
        cad=self.format=='dxf'
        black='#161919' if cad else '#000000'
        r=self.radius
        for o in self.geo:
            pts=o.pts;sec=o.section;x,y=pts[0]
            if sec=='SUBCATCHMENTS':
                yield 'polygon',sec,pts,black,'hatch',2
                x,y=self.markers[o.label.upper()];d=self.span*5/508
                yield 'mark',sec,[(x+i*d,y+j*d) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],black,black,1
                target=self.destinations.get(self.targets.get(o.label.upper()))
                if target:yield 'drain',sec,[(x,y),target],black,None,2
            elif sec in LINKS:
                yield 'line',sec,pts,black,None,max(.8,self.pen_width*self.scale) if cad else 2.8
            elif sec in NODES:
                if self.mark=='square' and sec=='JUNCTIONS':
                    yield 'mark',sec,[(x+i*r,y+j*r) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],black,black,1
                else:
                    fill=black if (not cad or (sec=='JUNCTIONS' and self.mark=='solid')) else WHITE
                    yield 'circle',sec,[(x,y)],black,fill,1.6
            elif sec=='RAINGAGES':
                yield 'mark',sec,[(x+i*r,y+j*r) for i,j in ((-2,1),(2,1),(1,-2),(-1,-2))],black,WHITE,2
                for j in (-1,0,1):
                    yield 'line',sec,[(x+j*r,y+1.7*r),(x+j*r,y+2.7*r)],black,None,2

    def commands(self):
        """World-space primitives for all rendered formats."""
        if self.classic and self.format in ('dxf','emf'):
            yield from self.classic_commands()
            return
        for o in self.geo:
            layer=o.section
            if layer=='LABELS':continue
            ink=STYLE[layer][0]
            pts=o.pts
            x,y=pts[0]
            d=self.radius
            if layer=='SUBCATCHMENTS':
                if pts[0]==pts[-1]:pts=pts[:-1]
                yield 'polygon',layer,pts,ink,'#e1efea',1.7
            elif layer in LINKS:
                yield 'line',layer,pts,ink,None,3.3
            elif layer=='JUNCTIONS' and self.mark!='square':
                yield 'circle',layer,[(x,y)],ink,WHITE if self.mark=='open' else ink,2.5
            else:
                if layer=='RAINGAGES':
                    shape=[(-1.3,1.1),(1.3,1.1),(.8,-1),(-.8,-1)]
                elif layer=='OUTFALLS':
                    shape=[(-1.4,1),(1.4,1),(0,-1.45)]
                elif layer=='DIVIDERS':
                    shape=[(-1.3,0),(0,1.3),(1.3,0),(0,-1.3)]
                else:
                    shape=[(-1,-1),(1,-1),(1,1),(-1,1)]
                yield 'mark',layer,[(x+u*d,y+v*d) for u,v in shape],ink,ink,1.5

    def svg(self):
        out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
             f'viewBox="0 0 {self.W} {self.H}" stroke-linejoin="round" stroke-linecap="round">',
             '<rect width="100%" height="100%" fill="white"/>']
        if self.classic and self.format=='emf':
            out.append('<defs><pattern width="10" height="10" id="xh" patternUnits="userSpaceOnUse"><path stroke="black" d="M0 10L10 0"/></pattern></defs>')
        prev=None
        def group(k):
            nonlocal prev
            if k!=prev:
                if prev:out.append('</g>')
                out.append(f'<g id="{k}">')
                prev=k
        # Keep semantic groups together, without embedding file paths or style references.
        order={s:i for i,s in enumerate(STYLE)}
        for what,k,pts,ink,fill,sw in sorted(self.commands(),key=lambda row:order[row[1]]):
            group(k)
            if what=='circle':
                x,y=self.point(pts[0])
                head=f'circle cx="{x:.4f}" cy="{y:.4f}" r="{self.radius*self.scale:.4f}"'
            else:
                geom=' '.join('%.4f,%.4f'%self.point(p) for p in pts)
                tag='polyline' if what in ('line','drain') else 'polygon'
                head=f'{tag} points="{geom}"'
            if what=='drain':head+=' stroke-dasharray="3,5"'
            if fill=='hatch':fill='url(#xh)'
            out.append(f'<{head} stroke="{ink}" stroke-width="{sw}" fill="{fill or "none"}"/>')
        for k,pt,label,h in sorted(self.labels,key=lambda row:order[row[0]]):
            group(k)
            x,y=self.point(pt)
            out.append(f'<text x="{x:.4f}" y="{y:.4f}" font-family="Microsoft YaHei, Segoe UI, sans-serif" '
                       f'font-size="{h*self.scale:.4f}" fill="{STYLE[k][0]}">{escape(label)}</text>')
        if prev:out.append('</g>')
        return '\n'.join(out+['</svg>'])

    def png(self):
        import resvg_py
        fontdir=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        fonts=[str(p) for p in [fontdir/'msyh.ttc',fontdir/'segoeui.ttf',fontdir/'simhei.ttf'] if p.is_file()]
        if self.labels:require(fonts,'缺少本机字体 / Missing local fonts')
        w,h=self.info()['pixels']
        svg=self.svg().replace(f'width="{self.W}" height="{self.H}"',f'width="{w}" height="{h}"',1)
        return resvg_py.svg_to_bytes(svg_string=svg,font_files=fonts,skip_system_fonts=True,
                                     font_family='Microsoft YaHei')

    def dxf(self):
        """AC1021 model space. UTF-8, no projection changes, no locally resolved font paths."""
        if self.classic:return self.swmm_dxf()
        lines=[]
        handle=0x20

        def emit(*pairs):
            lines.extend(str(a) for a in pairs)
        def next_handle():
            nonlocal handle
            handle+=1
            return format(handle,'X')
        def table(key,n,ref):
            emit(0,'TABLE',2,key,5,ref,330,0,100,'AcDbSymbolTable',70,n)
        def record(key,ref,k,h):
            emit(0,key,5,h,330,ref,100,'AcDbSymbolTableRecord',100,k)
        def entity(what,sec,subclass):
            emit(0,what,5,next_handle(),330,'1F',100,'AcDbEntity',8,sec,100,subclass)
        def vertex(p,i=0):
            emit(10+i,fmt(p[0]),20+i,fmt(p[1]),30+i,0)
        def poly(sec,pts,closed=False):
            entity('LWPOLYLINE',sec,'AcDbPolyline')
            emit(90,len(pts),70,int(closed))
            for x,y in pts:emit(10,fmt(x),20,fmt(y))
        def solid(sec,pts):
            entity('SOLID',sec,'AcDbTrace')
            for i,j in enumerate((0,1,len(pts)-1,2)):vertex(pts[j],i)

        emit(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1021',9,'$DWGCODEPAGE',3,'ANSI_1252',
             9,'$HANDSEED',5,'FFFFFF',9,'$INSUNITS',70,UNITS[self.unit],
             9,'$MEASUREMENT',70,int(self.unit=='METERS'),9,'$FILLMODE',70,1,9,'$EXTMIN')
        vertex(self.imagebox[:2]);emit(9,'$EXTMAX');vertex(self.imagebox[2:])
        emit(0,'ENDSEC',0,'SECTION',2,'TABLES')
        table('LTYPE',3,'2')
        for lt in ('ByBlock','ByLayer','CONTINUOUS'):
            record('LTYPE','2','AcDbLinetypeTableRecord',next_handle())
            emit(2,lt,70,0,3,'Solid line',72,65,73,0,40,0)
        emit(0,'ENDTAB')
        use={x.section for x in self.geo}|{k for k,*_ in self.labels}
        table('LAYER',len(use)+1,'3')
        for layer in ('0',*sorted(use)):
            record('LAYER','3','AcDbLayerTableRecord',next_handle())
            emit(2,layer,70,0,62,STYLE.get(layer,('',7))[1],6,'CONTINUOUS')
        emit(0,'ENDTAB')
        table('STYLE',1,'4')
        record('STYLE','4','AcDbTextStyleTableRecord',next_handle())
        emit(2,'STANDARD',70,0,40,0,41,1,50,0,71,0,42,1,3,'msyh.ttc',4,'',0,'ENDTAB')
        table('BLOCK_RECORD',2,'5')
        for block,ref in (('*Model_Space','1F'),('*Paper_Space','20')):
            record('BLOCK_RECORD','5','AcDbBlockTableRecord',ref)
            emit(2,block,70,UNITS[self.unit],280,1,281,0)
        emit(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'BLOCKS')
        for block,ref in (('*Model_Space','1F'),('*Paper_Space','20')):
            emit(0,'BLOCK',5,next_handle(),330,ref,100,'AcDbEntity',8,0,100,'AcDbBlockBegin',
                 2,block,70,0,10,0,20,0,30,0,3,block,1,'',
                 0,'ENDBLK',5,next_handle(),330,ref,100,'AcDbEntity',8,0,100,'AcDbBlockEnd')
        emit(0,'ENDSEC',0,'SECTION',2,'ENTITIES')
        for what,k,pts,ink,fill,sw in self.commands():
            if what=='circle':
                x,y=pts[0]
                if self.mark=='solid':
                    # A zero-inner-diameter donut. Use the open circle for readers without bulge support.
                    d=self.radius
                    entity('LWPOLYLINE',k,'AcDbPolyline')
                    emit(90,2,70,1,43,fmt(d))
                    for cx in (x-.5*d,x+.5*d):
                        emit(10,fmt(cx),20,fmt(y),42,1)
                else:
                    entity('CIRCLE',k,'AcDbCircle');vertex((x,y));emit(40,fmt(self.radius))
            elif what=='mark':solid(k,pts)
            else:poly(k,pts,what=='polygon')
        for k,pt,text,height in self.labels:
            entity('TEXT',k,'AcDbText')
            vertex(pt)
            # Avoid CAD text macros and accidental backslash Unicode escapes.
            text=text.replace('\\','\\U+005C').replace('%','\\U+0025')
            emit(40,fmt(height),1,text,7,'STANDARD',100,'AcDbText')
        emit(0,'ENDSEC',0,'EOF')
        return ('\r\n'.join(lines)+'\r\n').encode('utf-8')

    def emf(self):
        """Record GDI vectors directly in an in-memory enhanced metafile; never spool or open a file."""
        require(os.name=='nt','EMF 仅支持 Windows / Windows required for EMF')
        dll=ct.WinDLL('gdi32',use_last_error=True)
        H,I,U,P=ct.c_void_p,ct.c_int,ct.c_uint,ct.c_wchar_p
        def bind(name,ret,*params):
            f=getattr(dll,name)
            f.argtypes=params
            f.restype=ret
            return f
        def check(value):
            if not value or value==H(-1).value:
                raise OSError('Windows 矢量绘制失败 / EMF drawing failed')
            return value
        def rgb(col):
            return int(col[1:3],16)+(int(col[3:5],16)<<8)+(int(col[5:7],16)<<16)
        create=bind('CreateEnhMetaFileW',H,H,P,ct.POINTER(wt.RECT),P)
        close=bind('CloseEnhMetaFile',H,H)
        release=bind('DeleteEnhMetaFile',I,H)
        caps=bind('GetDeviceCaps',I,H,I)
        bits=bind('GetEnhMetaFileBits',U,H,U,H)
        select=bind('SelectObject',H,H,H)
        dispose=bind('DeleteObject',I,H)
        pen=bind('CreatePen',H,I,I,U)
        brush=bind('CreateSolidBrush',H,U)
        font=bind('CreateFontW',H,*([I]*5),*([U]*8),P)
        poly=bind('Polygon',I,H,ct.POINTER(wt.POINT),I)
        line=bind('Polyline',I,H,ct.POINTER(wt.POINT),I)
        circle=bind('Ellipse',I,H,I,I,I,I)
        color=bind('SetTextColor',U,H,U)
        textout=bind('TextOutW',I,H,I,I,P,I)
        fix=4
        w,h=self.W*fix,self.H*fix
        # Keep the Office insertion size modest. Coordinate precision is independent
        # of the physical 220 mm long side, by means of an anisotropic GDI mapping.
        frame=wt.RECT(0,0,round(self.W*22000/1440),round(self.H*22000/1440))
        ref=check(bind('CreateCompatibleDC',H,H)(None))
        try:
            # EMF records physical pixels in szlDevice, even when HORZRES is DPI-virtualized.
            vx=round(frame.right*check(caps(ref,118) or caps(ref,8))/(100*check(caps(ref,4))))
            vy=round(frame.bottom*check(caps(ref,117) or caps(ref,10))/(100*check(caps(ref,6))))
        finally:
            bind('DeleteDC',I,H)(ref)
        dc=check(create(None,None,ct.byref(frame),None))
        def px(pt):
            x,y=self.point(pt)
            return round(x*fix),round(y*fix)
        items={}
        orig={}
        def choose(kind,key,new):
            handle=items.get((kind,key))
            if not handle:
                handle=items[kind,key]=check(new())
            previous=check(select(dc,handle))
            orig.setdefault(kind,previous)
        handle=None
        try:
            try:
                check(bind('SetMapMode',I,H,I)(dc,8))
                check(bind('SetWindowExtEx',I,H,I,I,H)(dc,w,h,None))
                check(bind('SetViewportExtEx',I,H,I,I,H)(dc,vx,vy,None))
                choose('brush',WHITE,lambda:brush(rgb(WHITE)))
                choose('pen',(WHITE,1),lambda:pen(0,1,rgb(WHITE)))
                check(bind('Rectangle',I,H,I,I,I,I)(dc,0,0,w,h))
                check(bind('SetBkMode',I,H,I)(dc,1))
                bind('SetTextAlign',U,H,U)(dc,24) # TA_BASELINE
                for what,k,pts,ink,fill,sw in self.commands():
                    if what=='drain':choose('pen',('dotted',ink),lambda:pen(2,1,rgb(ink)))
                    else:choose('pen',(ink,sw),lambda:pen(0,round(sw*fix),rgb(ink)))
                    if fill=='hatch':
                        choose('brush',fill,lambda:bind('CreateHatchBrush',H,I,U)(3,rgb(ink)))
                    elif fill:choose('brush',fill,lambda:brush(rgb(fill)))
                    if what=='circle':
                        x,y=px(pts[0])
                        d=max(1,round(self.radius*self.scale*fix))
                        check(circle(dc,x-d,y-d,x+d,y+d))
                    else:
                        require(len(pts)<=16000,'单条折线过长，请使用 DXF 或 SVG / Too many vertices for EMF, use DXF or SVG')
                        arr=(wt.POINT*len(pts))(*(wt.POINT(*px(p)) for p in pts))
                        check((line if what in ('line','drain') else poly)(dc,arr,len(pts)))
                for k,pt,text,size in self.labels:
                    em=max(1,round(size*self.scale*fix))
                    choose('font',em,lambda:font(-em,0,0,0,400,0,0,0,1,4,0,4,0,'Microsoft YaHei'))
                    color(dc,0 if self.classic else rgb(STYLE[k][0]))
                    check(textout(dc,*px(pt),text,len(text.encode('utf-16-le'))//2))
            finally:
                for hnd in orig.values():select(dc,hnd)
                for hnd in items.values():dispose(hnd)
                handle=close(dc)
            check(handle)
            size=check(bits(handle,0,None))
            require(88<=size<=96*1024*1024)
            buf=ct.create_string_buffer(size)
            require(bits(handle,size,buf)==size)
            return buf.raw
        finally:
            if handle:release(handle)

    def render(self):
        if self.format=='map':return self.as_map()
        if self.format=='svg':return self.svg().encode('utf-8')
        if self.format=='dxf':return self.dxf()
        if self.format=='emf':return self.emf()
        return self.png()

def dispatch(app,a):
    """Return a static preview or send one file to the shell's own Save As picker."""
    require(isinstance(a,dict) and a.get('op') in ('preview','save'))
    d=Drawing(a)
    info=d.info()
    if a['op']=='preview':
        preview=d.svg().encode('utf-8')
        if len(preview)<=6*1024*1024:
            info['preview']='data:image/svg+xml;base64,'+base64.b64encode(preview).decode('ascii')
        return info
    require(not (d.omitted or d.orphans) or a.get('allowPartial') is True,
            '有无法导出的坐标，请先确认 / Review skipped records before saving')
    if not SAVING.acquire(False):
        raise RuntimeError('地图正在导出 / Export already in progress')
    try:
        kind=d.format
        result=app._ask(kind,'Flowline Map','Flowline-Map.'+kind)
        if not result:return None
        target=Path(result)
        require(target.suffix.lower()=='.'+kind and not target.is_symlink())
        data=d.render()
        require(0<len(data)<=96*1024*1024,'导出内容过大 / Output too large')
        try:
            with target.open('xb') as f:
                f.write(data)
        except FileExistsError as ex:
            raise ValueError('请另选未使用的文件名 / Choose a new filename') from ex
        return dict(file=target.name,size=len(data),format=kind,counts=info['counts'])
    finally:
        SAVING.release()
