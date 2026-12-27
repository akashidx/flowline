"""Write metre DXF and line-only OBJ from a validated Intake profile and TIN contours.

Keep the plan-only rings distinct from the XYZ probe and terrain. No interpolation,
coordinate recentering, terrain creation, project updates or application imports.
"""
from __future__ import annotations

import math
from pathlib import Path

__all__ = ['write']

_LAYERS = {'0':7, 'FL_CONTOURS':34, 'FL_LEVELS':32, 'FL_PROBE':5,
           'FL_POINTS':1, 'FL_ELEVATIONS':7, 'FL_SITE_XY':8, 'FL_GARDEN_XY':94}
_BAD = '请核对米制地形、探查线与等高线数据 / Check the metric terrain, profile and contour coordinates'
_EXISTS = '目录中已有地形文件，请另选空目录 / Relief files already exist. Choose a new directory'


def _need(ok):
    if not ok:
        raise ValueError(_BAD)


def _value(n):
    _need(type(n) in (float,int) and abs(n)<=1e10 and math.isfinite(n))
    return float(n)


def _point(p,n=2):
    _need(isinstance(p,(list,tuple)) and len(p)==n)
    return tuple(_value(v) for v in p)


def _path(raw,ring=False):
    _need(isinstance(raw,(list,tuple)) and len(raw)>=2)
    points=[_point(p) for p in raw]
    loop=points[0]==points[-1]
    if loop:
        points.pop()
    _need(len(points)>=(3 if loop or ring else 2))
    _need(all(a!=b for a,b in zip(points,points[1:])))
    if loop or ring:
        _need(points[0]!=points[-1] and len(set(points))>=3)
    return points,loop


def _collect(doc):
    surface=doc['relief']
    lo,hi=_value(surface['min_z']),_value(surface['max_z'])
    flat=surface['flat']
    _need(lo<=hi and type(flat) is bool and isinstance(surface['contours'],(list,tuple)))
    _need(not (flat and surface['contours']))
    if not flat:
        _need(_value(surface['interval_m'])>0)
    site=_path(doc['ring'],True)[0]
    garden=_path(doc['garden'],True)[0]
    profile=doc['line']
    start,end=map(_point,(profile['start'],profile['end']))
    length=_value(profile['length_m'])
    _need(length>0 and math.isclose(length,math.dist(start,end),abs_tol=2.e-6))
    line=[]
    prev=-1.
    for p in profile['points']:
        s,z,x,y=_point(p,4)
        _need(0<=s<=length+2.e-6 and s>prev and lo-2.e-6<=z<=hi+2.e-6)
        _need(math.isclose(s,math.dist(start,(x,y)),abs_tol=2.e-6) and
              math.isclose(length-s,math.dist(end,(x,y)),abs_tol=2.e-6))
        line.append((x,y,z))
        prev=s
    _need(len(line)>=2 and math.dist(start,line[0][:2])<=2.e-6 and
          math.dist(end,line[-1][:2])<=2.e-6)
    curves=[]
    for contour in surface['contours']:
        z=_value(contour['z'])
        _need(lo-2.e-6<=z<=hi+2.e-6)
        xy,loop=_path(contour['xy'])
        curves.append((z,xy,loop))
    return site,garden,line,curves


def _number(n):
    return repr(n) if n else '0.0'


def _label(n):
    text=format(n,'.6f').rstrip('0').rstrip('.')
    return ('0' if text=='-0' else text)+' m'


def _obj(f,curves,en):
    f.write('# Flowline | contours only | world X Y Z | metres | Z up\n')
    f.write('# Blender: scale 1, forward +Y, up +Z. Requires a reader that imports line elements.\n')
    if not en:
        f.write('# 等高折线，原场地 XYZ，单位米。Blender 前向 +Y，上方 +Z，缩放 1。\n')
    f.write('o FL_CONTOURS\n')
    first=1
    for z,xy,loop in curves:
        f.write('# Z '+_number(z)+' m\n')
        for x,y in xy:
            f.write(f'v {_number(x)} {_number(y)} {_number(z)}\n')
        last=first+len(xy)-1
        # Short line elements avoid implementation-specific record length limits.
        for i in range(first,last):
            f.write(f'l {i} {i+1}\n')
        if loop:
            f.write(f'l {last} {first}\n')
        first=last+1


class _Dxf:
    """UTF-8 AC1021, WCS, decimal metres. Handles are unique within the drawing."""

    def __init__(self,f):
        self.f=f
        self.last=0x100
        self.model='1A'

    def tags(self,*items):
        it=iter(items)
        self.f.write(''.join(f'{k:3d}\n{_number(v) if isinstance(v,float) else v}\n' for k,v in zip(it,it)))

    def handle(self):
        self.last+=1
        return f'{self.last:X}'

    def header(self,site,relief,en,seed):
        x,y=zip(*site)
        a,b,c,d=min(x),min(y),max(x),max(y)
        self.height=max(d-b,c-a)
        self.cx=(a+c)/2
        self.cy=(b+d)/2
        self.th=max(.0001,self.height*.0105)
        _need(self.height>0)
        low=min(0.,relief['min_z'])
        high=max(0.,relief['max_z'])
        emit=self.tags
        emit(0,'SECTION',2,'HEADER',
             9,'$ACADVER',1,'AC1021',9,'$DWGCODEPAGE',3,'ANSI_1252',
             9,'$HANDSEED',5,f'{seed:X}',9,'$INSUNITS',70,6,
             9,'$MEASUREMENT',70,1,9,'$LUNITS',70,2,9,'$LUPREC',70,6,
             9,'$PDMODE',70,35,9,'$PDSIZE',40,self.th,
             9,'$INSBASE',10,0.,20,0.,30,0.,
             9,'$EXTMIN',10,a,20,b,30,low,9,'$EXTMAX',10,c,20,d,30,high,
             9,'$LIMMIN',10,a,20,b,9,'$LIMMAX',10,c,20,d,0,'ENDSEC')
        emit(999,('Metres. *_XY are 2D outlines only. FL_PROBE follows model ground elevations.'
                  if en else '单位米。*_XY 仅为平面投影。FL_PROBE 采用模型原地面高程。'))
        if not relief['contours']:
            emit(999,'No contour at this interval.' if en else '本等高距无可绘制的等高线。')

    def tables(self):
        emit=self.tags
        def table(name,handle,count):
            emit(0,'TABLE',2,name,5,handle,330,'0',100,'AcDbSymbolTable',70,count)
        def row(kind,name,parent,cls,handle=None):
            emit(0,kind,5,handle or self.handle(),330,parent,100,'AcDbSymbolTableRecord',
                 100,cls,2,name,70,0)
        emit(0,'SECTION',2,'TABLES')
        table('VPORT','2',1)
        row('VPORT','*ACTIVE','2','AcDbViewportTableRecord')
        emit(10,0.,20,0.,11,1.,21,1.,12,self.cx,22,self.cy,
             16,0.,26,0.,36,1.,17,0.,27,0.,37,0.,40,1.33*self.height,41,1.5,
             0,'ENDTAB')
        table('LTYPE','3',3)
        for name in ('BYBLOCK','BYLAYER','CONTINUOUS'):
            row('LTYPE',name,'3','AcDbLinetypeTableRecord')
            emit(3,'Solid line' if name=='CONTINUOUS' else '',72,65,73,0,40,0.)
        emit(0,'ENDTAB')
        table('LAYER','4',len(_LAYERS))
        for name,color in _LAYERS.items():
            row('LAYER',name,'4','AcDbLayerTableRecord')
            emit(62,color,6,'CONTINUOUS',370,-3)
        emit(0,'ENDTAB')
        table('STYLE','5',1)
        row('STYLE','STANDARD','5','AcDbTextStyleTableRecord')
        emit(40,0.,41,1.,50,0.,71,0,42,self.th,3,'txt',4,'',0,'ENDTAB')
        table('APPID','6',1)
        row('APPID','ACAD','6','AcDbRegAppTableRecord')
        emit(0,'ENDTAB')
        spaces=[('*Model_Space',self.model),('*Paper_Space','1B')]
        table('BLOCK_RECORD','7',2)
        for name,handle in spaces:
            row('BLOCK_RECORD',name,'7','AcDbBlockTableRecord',handle)
        emit(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'BLOCKS')
        for name,handle in spaces:
            self.entity('BLOCK','0','AcDbBlockBegin',handle)
            emit(2,name,70,0,10,0.,20,0.,30,0.,3,name,1,'')
            self.entity('ENDBLK','0','AcDbBlockEnd',handle)
        emit(0,'ENDSEC')

    def entity(self,kind,layer,cls,owner=None):
        handle=self.handle()
        self.tags(0,kind,5,handle,330,owner or self.model,100,'AcDbEntity',8,layer)
        if cls:
            self.tags(100,cls)
        return handle

    def ring(self,layer,xy):
        # Intentionally no group 38 or vertex Z. Only plan coordinates are known.
        self.entity('LWPOLYLINE',layer,'AcDbPolyline')
        self.tags(90,len(xy),70,1)
        for x,y in xy:
            self.tags(10,x,20,y)

    def polyline(self,layer,points,loop=False):
        owner=self.entity('POLYLINE',layer,'AcDb3dPolyline')
        self.tags(66,1,10,0.,20,0.,30,0.,70,9 if loop else 8)
        for x,y,z in points:
            self.entity('VERTEX',layer,'AcDbVertex',owner)
            self.tags(100,'AcDb3dPolylineVertex',10,x,20,y,30,z,70,32)
        self.entity('SEQEND',layer,None,owner)

    def text(self,layer,text,x,y,z,h):
        self.entity('TEXT',layer,'AcDbText')
        self.tags(10,x,20,y,30,z,40,h,1,text,7,'STANDARD',100,'AcDbText',73,0)

    def draw(self,site,garden,line,curves,warning=''):
        self.tags(0,'SECTION',2,'ENTITIES')
        self.ring('FL_SITE_XY',site)
        self.ring('FL_GARDEN_XY',garden)
        self.polyline('FL_PROBE',line)
        # One label per level on a long segment, where it does not crowd the probe.
        candidates={}
        for z,xy,loop in curves:
            self.polyline('FL_CONTOURS',((x,y,z) for x,y in xy),loop)
            for a,b in zip(xy,xy[1:]+([xy[0]] if loop else [])):
                length=math.dist(a,b)
                if length>candidates.get(z,(0.,))[0]:
                    candidates[z]=(length,(a[0]+b[0])/2,(a[1]+b[1])/2)
        h=self.th
        placed=[]
        for name,(x,y,z),sign in [('A',line[0],1),('B',line[-1],-1)]:
            self.entity('POINT','FL_POINTS','AcDbPoint')
            self.tags(10,x,20,y,30,z)
            ox,oy=x+.65*h,y+(.7 if sign>0 else -1.7)*h
            self.text('FL_ELEVATIONS',name+'  Z='+_label(z)+(('  ·  '+warning)if name=='B' and warning else ''),ox,oy,z,h)
            placed.append((ox,oy))
        for z,(length,x,y) in sorted(candidates.items()):
            if len(placed)>82:break
            if length<h or any(abs(x-u)<13*h and abs(y-v)<2.3*h for u,v in placed):
                continue
            self.text('FL_LEVELS',_label(z),x,y,z,h*.72)
            placed.append((x,y))
        self.tags(0,'ENDSEC',0,'EOF')


def write(folder:Path, doc:dict, en:bool=False) -> None:
    """Write Relief.dxf and, only when contours exist, Relief.obj. No overwrite."""
    folder=Path(folder)
    dxf,obj=folder/'Relief.dxf',folder/'Relief.obj'
    if dxf.exists() or obj.exists():
        raise FileExistsError(_EXISTS)
    try:
        site,garden,line,curves=_collect(doc)
    except (TypeError,KeyError,IndexError,OverflowError):
        raise ValueError(_BAD) from None
    with dxf.open('x',encoding='utf8',newline='\r\n') as f:
        cad=_Dxf(f)
        # Reserve handles for the symbol tables, blocks and sparse annotation too.
        seed=0x200+len(line)+sum(len(xy)+2 for _,xy,_ in curves)
        cad.header(site,doc['relief'],en,seed)
        warning=('AB crosses exclusion' if en else 'AB 穿过禁改区') if doc['line'].get('excluded') else ''
        if warning:cad.tags(999,'FL_PROBE: '+warning)
        cad.tables()
        cad.draw(site,garden,line,curves,warning)
    if curves:
        with obj.open('x',encoding='utf8',newline='\n') as f:
            _obj(f,curves,en)
