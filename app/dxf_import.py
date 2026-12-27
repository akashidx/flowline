"""Closed 2D DXF boundaries -> SWMM-Site/1 in metres. Standard library only.

No CAD process, block expansion, sidecar reading or coordinate inference.
Entity definitions follow Autodesk's public ASCII DXF reference (see README).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import argparse
import json
import math
import re

# Common project units. Unknown or unitless drawings require an explicit choice.
_UNITS = {
    1: ('in', .0254), 2: ('ft', .3048), 3: ('mi', 1609.344),
    4: ('mm', .001), 5: ('cm', .01), 6: ('m', 1.), 7: ('km', 1000.),
    10: ('yd', .9144), 14: ('dm', .1), 15: ('dam', 10.), 16: ('hm', 100.),
    21: ('us-ft', 1200/3937), 22: ('us-in', 100/3937),
    23: ('us-yd', 3600/3937), 24: ('us-mi', 6336000/3937)
}
SCALES = dict(_UNITS.values())
_ALIASES = {'meter':'m','meters':'m','metre':'m','metres':'m','feet':'ft',
            'foot':'ft','inch':'in','inches':'in','millimeters':'mm','centimeters':'cm'}
_MAX_BYTES = 64*1024*1024
_MAX_PAIRS = 1000000
_MAX_POINTS = 4096
_MAX_ZONES = 5000
_ESCAPE = re.compile(r'\\U\+([A-Fa-f0-9]{4})')


class DxfError(ValueError):
    """A stable diagnostic identifier plus a bilingual message."""
    def __init__(self, code, zh, en, warnings=None):
        self.code = code
        self.zh = zh
        self.en = en
        self.warnings = warnings or []
        super().__init__(f'{zh} / {en}')


@dataclass
class _Entity:
    kind: str
    line: int
    tags: list
    vertices: list = field(default_factory=list)
    ended: bool = False

    def all(self, code):
        return [v for c, v in self.tags if c == code]

    def get(self, code, default=None):
        values = self.all(code)
        if len(values) > 1:
            raise DxfError('duplicate_tag', f'第 {self.line} 行实体重复组码 {code}。',
                           f'Duplicate group {code} on entity at line {self.line}.')
        return values[0] if values else default

    @property
    def layer(self):
        return self.get(8, '0') or '0'

    @property
    def model(self):
        return self.get(67, '0') == '0' and self.get(410, 'Model').casefold() in ('model', '模型')

    @property
    def poly(self):
        return self.kind in ('POLYLINE','LWPOLYLINE')

    @property
    def closed(self):
        return bool(_integer(self.get(70,'0')) & 1)


def _integer(raw):
    if raw is None or not re.fullmatch(r'[+-]?\d{1,10}', raw):
        raise DxfError('invalid_integer','缺少整数或整数格式有误。','Invalid or missing integer.')
    return int(raw)


def _number(raw):
    try:
        if not isinstance(raw,str) or not re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?', raw):
            raise ValueError
        result = float(raw)
        if not math.isfinite(result):
            raise ValueError
        return result
    except (ValueError, OverflowError):
        raise DxfError('invalid_number','坐标或数值无效。','Invalid coordinate or numeric value.') from None


def _decode(raw):
    if raw.startswith(b'AutoCAD Binary DXF') or b'\0' in raw:
        raise DxfError('binary','请导出 ASCII DXF。','Export an ASCII DXF drawing.')
    charset = re.search(rb'\$DWGCODEPAGE\s+3\s+ANSI_(\d+)',raw[:131072],re.I)
    version = re.search(rb'\$ACADVER\s+1\s+AC(\d{4})',raw[:131072],re.I)
    legacy = bool(charset and (not version or int(version[1])<1021))
    codec = 'cp'+charset[1].decode('ascii') if legacy else 'utf-8-sig'
    if raw.startswith(b'\xef\xbb\xbf'):
        codec = 'utf-8-sig'
    try:
        return raw.decode(codec),codec
    except (UnicodeError, LookupError):
        raise DxfError('encoding','无法按声明编码读取文字。请另存为 UTF-8 ASCII DXF。',
                       'Drawing text cannot be decoded. Save as UTF-8 ASCII DXF.') from None


def _unescape(s):
    if r'\U+' not in s:
        return s
    # DXF may encode non-BMP text as two UTF-16 escape sequences.
    value = _ESCAPE.sub(lambda m:chr(int(m[1],16)),s)
    try:
        decoded = value.encode('utf-16-le','surrogatepass').decode('utf-16-le')
        if any(ord(c)<32 for c in decoded):
            raise UnicodeError
        return decoded
    except UnicodeError:
        raise DxfError('invalid_text','文字包含非法转义。','Invalid text escape.') from None


def _open(path):
    path=Path(path)
    if path.stat().st_size>_MAX_BYTES:
        raise DxfError('file_limit','DXF 超过 64 MiB，请先导出所需的边界图层。',
                       'DXF exceeds 64 MiB. Export the required boundary layers separately.')
    text,encoding=_decode(path.read_bytes())
    parts=text.replace('\r\n','\n').replace('\r','\n').split('\n')
    if parts and parts[-1]=='':
        parts.pop()
    while len(parts)%2 and not parts[-1].strip():
        parts.pop()
    if len(parts)>_MAX_PAIRS*2:
        raise DxfError('pair_limit','DXF 记录过多，请拆分图层。','Too many DXF records. Split the drawing.')
    if not parts or len(parts)%2:
        raise DxfError('truncated','DXF 的组码和值不成对。','Unpaired DXF group code or value.')
    records=[]
    for i in range(0,len(parts),2):
        c,v=parts[i].strip(),parts[i+1].strip()
        if not c and not v and i>=len(parts)-2:
            break
        if not re.fullmatch(r'\d{1,4}',c):
            raise DxfError('group_code',f'第 {i+1} 行不是有效的 DXF 组码。',f'Invalid group code at line {i+1}.')
        code=int(c)
        if code==999:
            continue
        if code==0:
            records.append(_Entity(v.upper(),i+1,[]))
        elif not records:
            raise DxfError('expected_section','缺少 DXF 文件头。','Expected a DXF section.')
        else:
            records[-1].tags.append((code,_unescape(v) if code in (1,2,8,410) else v))
    entities=[]
    section=None
    version=None
    insunits=None
    found=False
    pending=None
    for rec in records:
        if rec.kind=='SECTION':
            if section is not None:
                raise DxfError('section','DXF 区段未结束。','Unterminated section.')
            section=(rec.tags[0][1].upper() if rec.tags and rec.tags[0][0]==2 else '')
            if not section:
                raise DxfError('section','区段名称缺失。','Missing section name.')
            if section=='HEADER':
                for i,(code,k) in enumerate(rec.tags):
                    if code!=9:
                        continue
                    next_code,v=rec.tags[i+1] if i+1<len(rec.tags) else (None,None)
                    if k.upper()=='$INSUNITS':
                        if next_code!=70 or insunits is not None:
                            raise DxfError('units_conflict','单位声明缺失或重复。','Invalid or repeated $INSUNITS.')
                        insunits=_integer(v)
                    if k.upper()=='$ACADVER':
                        version=v
            elif section=='ENTITIES':
                if found:
                    raise DxfError('section','ENTITIES 区段重复。','Multiple ENTITIES sections.')
                found=True
            continue
        if rec.kind=='ENDSEC':
            if section is None:
                raise DxfError('section','ENDSEC 没有对应区段。','Unexpected ENDSEC.')
            section=None
            pending=None
            continue
        if rec.kind=='EOF':
            if rec is not records[-1] or section is not None or rec.tags:
                raise DxfError('eof','文件结束标记不完整。','Unexpected content at EOF.')
            continue
        if section!='ENTITIES':
            continue
        if pending and rec.kind=='VERTEX':
            pending.vertices.append(rec)
            continue
        if pending and rec.kind=='SEQEND':
            pending.ended=True
            pending=None
            continue
        pending=rec if rec.kind=='POLYLINE' else None
        entities.append(rec)
    if not records or records[-1].kind!='EOF' or section is not None:
        raise DxfError('eof','DXF 截断，缺少文件结束标记。','Incomplete DXF. Missing EOF.')
    if not found:
        raise DxfError('no_entities','找不到 ENTITIES 区段。','Missing ENTITIES section.')
    layers={}
    paper=0
    for rec in entities:
        if not rec.model:
            paper+=1
            continue
        layer=layers.setdefault(rec.layer.casefold(),dict(name=rec.layer,closed=0,open=0,text=0,other=0))
        field=('closed' if rec.closed else 'open') if rec.poly else 'text' if rec.kind=='TEXT' else 'other'
        layer[field]+=1
    unit=_UNITS.get(insunits,(None,None))[0]
    info=dict(version=version,encoding=encoding,insunits=insunits,unit=unit,
              unitRequired=unit is None,layers=list(layers.values()),paperSpace=paper)
    return info,entities


def probe(path):
    """Inspect header and model-space layer inventory without selecting units."""
    return _open(path)[0]


def _space(ent, label=False):
    codes=(30,31,38,39) if label else (30,38,39)
    if any(_number(q)!=0 for c in codes for q in ent.all(c)):
        raise DxfError('nonplanar','包含标高或厚度，已排除。','Elevation or thickness present. Skipped.')
    vector=tuple(_number(ent.get(c,default)) for c,default in ((210,'0'),(220,'0'),(230,'1')))
    if vector!=(0.,0.,1.):
        raise DxfError('extrusion','不支持非标准挤出方向。','Non-default extrusion direction.')
    if label:
        return
    if any(_number(q)!=0 for q in ent.all(42)):
        raise DxfError('bulge','多段线含弧段。请按项目精度转为直线后重试。',
                       'Bulged polyline. Tessellate curves to the required tolerance first.')
    if any(_number(q)!=0 for c in (40,41,43) for q in ent.all(c)):
        raise DxfError('width','不支持带宽度的多段线。','Polyline has nonzero width.')


def _point(x,y,scale):
    q=(_number(x)*scale,_number(y)*scale)
    if not all(math.isfinite(v) and abs(v)<=1e12 for v in q):
        raise DxfError('extent','平面坐标超出支持范围。','Coordinates outside the supported range.')
    return q


def _points(rec,scale):
    if _integer(rec.get(70,'0')) & ~129:
        raise DxfError('poly_flags','不读取三维、多边网格或拟合曲线。',
                       '3D, mesh and fitted polylines are excluded.')
    _space(rec)
    if rec.kind=='POLYLINE':
        if not rec.ended:
            raise DxfError('seqend','多段线缺少 SEQEND。','Missing SEQEND on polyline.')
        pts=[]
        for v in rec.vertices:
            _space(v)
            if not v.model or _integer(v.get(70,'0'))!=0:
                raise DxfError('vertex_flags','不支持网格、三维或曲线型顶点。',
                               'Mesh, 3D or fitted vertices are excluded.')
            pts.append(_point(v.get(10),v.get(20),scale))
        return pts
    n=_integer(rec.get(90))
    pts=[]
    x=None
    for c,v in rec.tags:
        if c==10 and x is None:
            x=v
        elif c==20 and x is not None:
            pts.append(_point(x,v,scale))
            x=None
        elif c in (10,20):
            raise DxfError('vertex_pair','顶点 X、Y 坐标不成对。','Unpaired LWPOLYLINE coordinates.')
    if x is not None or n!=len(pts):
        raise DxfError('vertex_count','顶点数量与声明不一致。','Vertex count mismatch.')
    return pts


def _label(rec,scale):
    _space(rec,label=True)
    code=11 if _integer(rec.get(72,'0')) or _integer(rec.get(73,'0')) else 10
    p=_point(rec.get(code),rec.get(code+10),scale)
    label=rec.get(1,'').strip()
    if not label or len(label)>80 or any(ord(c)<32 for c in label):
        raise DxfError('invalid_label','文字标注为空、过长或含控制符。','Empty, long or invalid text label.')
    return p,label


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _edges(ring):
    for i,p in enumerate(ring):
        yield ring[i-1],p


def _bounds(pts):
    xs,ys=zip(*pts)
    return min(xs),min(ys),max(xs),max(ys)


def _apart(a,b):
    return a[2]<b[0] or b[2]<a[0] or a[3]<b[1] or b[3]<a[1]


def _on(a,b,p,eps):
    return abs(_cross(a,b,p))<=eps and min(a[0],b[0])<=p[0]<=max(a[0],b[0]) and min(a[1],b[1])<=p[1]<=max(a[1],b[1])


def _intersect(a,b,c,d,eps):
    if _apart(_bounds((a,b)),_bounds((c,d))):
        return False
    if _on(a,b,c,eps) or _on(a,b,d,eps) or _on(c,d,a,eps) or _on(c,d,b,eps):
        return True
    return ((_cross(a,b,c)>0)!=(_cross(a,b,d)>0) and
            (_cross(c,d,a)>0)!=(_cross(c,d,b)>0))


def _inside(ring,p,eps):
    count=0
    for a,b in _edges(ring):
        if _on(a,b,p,eps):
            return False
        if (a[1]>p[1])!=(b[1]>p[1]) and (_cross(a,b,p)>0)==(b[1]>a[1]):
            count+=1
    return bool(count%2)


def _overlap(a,b,eps):
    # A separating axis along any edge excludes shared boundaries and corners.
    return not any(max(_cross(i,j,p) for p in points)<=eps
                   for tri,points in ((a,b),(b,a)) for i,j in _edges(tri))


class _Budget:
    def __init__(self):
        self.left=16_000_000

    def visit(self,n=1):
        self.left-=n
        if self.left<0:
            raise DxfError('complexity','图面过于复杂，请分图层或简化后重试。',
                           'Plan too complex. Split layers or simplify the drawing.')


@dataclass
class _Ring:
    ent: _Entity
    pts: list
    faces: list
    area: float
    box: tuple
    eps: float
    triangles: list


def _triangulate(rec,raw,budget):
    pts=[]
    for p in raw:
        if not pts or p!=pts[-1]:
            pts.append(p)
    if len(pts)>1 and pts[0]==pts[-1]:
        pts.pop()
    if len(pts)>_MAX_POINTS:
        raise DxfError('vertex_limit',f'分区顶点超过 {_MAX_POINTS} 个，请简化。',
                       f'More than {_MAX_POINTS} vertices in a zone. Simplify first.')
    if len(pts)<3 or len(set(pts))!=len(pts):
        raise DxfError('ring_vertices','分区点数不足或有非相邻重复点。','Too few vertices or repeated nonadjacent vertices.')
    box=_bounds(pts)
    eps=max(1e-12,max(box[2]-box[0],box[3]-box[1])**2*1e-14)
    for j,a in enumerate(pts):
        b=pts[(j+1)%len(pts)]
        if abs(_cross(pts[j-1],a,b))<=eps and not _on(pts[j-1],b,a,eps):
            raise DxfError('retrace','边界折返或重合。','Retraced or coincident boundary.')
    for j,a in enumerate(pts):
        b=pts[(j+1)%len(pts)]
        budget.visit(len(pts)-j-2 if j<len(pts)-2 else 0)
        for k in range(j+2,len(pts)):
            if not j and k==len(pts)-1:
                continue
            if _intersect(a,b,pts[k],pts[(k+1)%len(pts)],eps):
                raise DxfError('self_intersection','分区边界自交或自切。','Self-crossing or touching boundary.')
    signed=math.fsum(_cross(pts[0],a,b) for a,b in _edges(pts))/2
    if abs(signed)<max(1e-8,eps):
        raise DxfError('zero_area','投影面积过小或为零。','Zero or negligible projected area.')
    if signed<0:
        pts.reverse()
    # Ear clipping preserves simple concave rings instead of filling their hull.
    ids=list(range(len(pts)))
    faces=[]
    while len(ids)>3:
        for j,k in enumerate(ids):
            idx=(ids[j-1],k,ids[(j+1)%len(ids)])
            a,b,c=(pts[v] for v in idx)
            if _cross(a,b,c)<=eps:
                continue
            budget.visit(len(ids))
            if any(_cross(a,b,pts[v])>=-eps and _cross(b,c,pts[v])>=-eps and
                   _cross(c,a,pts[v])>=-eps for v in ids if v not in idx):
                continue
            faces.append(list(idx))
            ids.pop(j)
            break
        else:
            raise DxfError('triangulation','无法对边界可靠三角化。','Cannot reliably triangulate this boundary.')
    faces.append(ids)
    triangles=[tuple(pts[i] for i in face) for face in faces]
    values=[_cross(*tri) for tri in triangles]
    if min(values)<=eps or not math.isclose(math.fsum(values)/2,abs(signed),rel_tol=1e-10,abs_tol=1e-10):
        raise DxfError('triangle_area','三角形面积与边界不一致。','Triangle and boundary areas disagree.')
    return _Ring(rec,pts,faces,abs(signed),box,eps,[(_bounds(tri),tri) for tri in triangles])


def _shared_interior(a,b,budget):
    eps=min(a.eps,b.eps)
    for box,tri in a.triangles:
        if _apart(box,b.box):
            continue
        budget.visit(len(b.triangles))
        for box2,tri2 in b.triangles:
            if not _apart(box,box2) and _overlap(tri,tri2,eps):
                return True
    return False


def _choose(names,available):
    items=[names] if isinstance(names,str) else list(names)
    if not all(isinstance(k,str) for k in items):
        raise DxfError('invalid_layer','图层名应为文本。','Layer names must be text.')
    selected={k.strip().casefold() for k in items}
    missing=selected-set(available)
    if missing:
        v=', '.join(sorted(missing))[:180]
        raise DxfError('unknown_layer',f'图层不存在或仅位于图纸空间 · {v}',f'Unknown or paper-space layer · {v}')
    return selected


def _scale(info,unit):
    if unit is None or not str(unit).strip():
        if not info['unit']:
            raise DxfError('unit_required','DXF 未声明可识别的单位。请明确选择原图单位。',
                           'DXF units are unknown. Select the original drawing units.')
        return info['unit'],'header'
    k=str(unit).strip().casefold()
    k=_ALIASES.get(k,k)
    if k not in SCALES:
        raise DxfError('invalid_unit','原图单位无效。请使用 m、mm、cm、ft 等。',
                       'Unknown drawing unit. Use m, mm, cm, ft, etc.')
    return k,'user'


def read_dxf(path,layers=None,unit=None,label_layers=None,label_prefix=None):
    """Return a JSON-compatible SWMM-Site/1 document; no filesystem writes.

    Coordinates are planar and Z=0 is only a placeholder. A caller must check
    slope, outlet elevation, outlet position and drainage before modelling.
    """
    info,records=_open(path)
    chosen,source=_scale(info,unit)
    scale=SCALES[chosen]
    labels={layer['name'].casefold():layer['name'] for layer in info['layers']}
    candidates=[x['name'] for x in info['layers'] if x['closed']]
    if layers is None:
        if len(candidates)>1:
            raise DxfError('layer_required','存在多个闭合边界层，请明确选择分区图层。',
                           'Multiple layers contain closed boundaries. Choose catchment layers.')
        layers=candidates
    selected=_choose(layers,labels)
    if not selected:
        raise DxfError('no_layer','没有选中闭合边界层。','No closed boundary layer selected.')
    texts=_choose(label_layers,labels) if label_layers else set()
    prefix=(label_prefix or '').strip().casefold()
    warnings=[]
    counts=Counter()
    rings=[]
    text_points=[]
    affected=set()
    skipped=Counter()
    budget=_Budget()
    def warn(code,zh,en):
        counts[code]+=1
        if counts[code]<=5:
            warnings.append(dict(code=code,zh=zh,en=en))
    warn('plan_only','DXF 仅提供平面边界，Z=0 是占位值。请手动核实各分区坡度、出口高程、汇流宽度、排水去向和不透水率。',
         'DXF supplies plan boundaries only. Z=0 is a placeholder. Set slopes, outlet elevations, widths, drainage and imperviousness manually.')
    if source=='user' and info['unit'] and chosen!=info['unit']:
        warn('unit_override',f'已明确改用 {chosen}，原图声明为 {info["unit"]}。请核实比例。',
             f'Using explicit {chosen} instead of declared {info["unit"]}. Verify scale.')
    if info['paperSpace']:
        warn('paper_space',f'已忽略 {info["paperSpace"]} 个图纸空间对象。',
             f'Ignored {info["paperSpace"]} paper-space entities.')
    model_records=[v for v in records if v.model]
    selected_closed=0
    for rec in model_records:
        k=rec.layer.casefold()
        if rec.kind=='TEXT' and k in texts:
            try:
                p,value=_label(rec,scale)
                if value.casefold().startswith(prefix):
                    text_points.append((p,value))
            except DxfError as exc:
                warn(exc.code,f'第 {rec.line} 行 · {exc.zh}',f'Line {rec.line} · {exc.en}')
        if k not in selected:
            continue
        if not rec.poly:
            # Skip non-boundary marks. Objects that could hide a hole or
            # arbitrary geometry prevent use of their layer in this pass.
            if rec.kind in ('TEXT','MTEXT','POINT','DIMENSION','ATTRIB','ATTDEF','SEQEND'):
                continue
            skipped[rec.kind]+=1
            if rec.kind not in ('LINE','RAY','XLINE','LEADER'):
                affected.add(k)
            continue
        if not rec.closed:
            skipped['OPEN']+=1
            continue
        selected_closed+=1
        if selected_closed>_MAX_ZONES:
            raise DxfError('zone_limit',f'分区数量超过 {_MAX_ZONES}，请拆分图层。',
                           f'More than {_MAX_ZONES} zones. Split the drawing.')
        try:
            ring=_triangulate(rec,_points(rec,scale),budget)
        except DxfError as exc:
            if exc.code=='complexity':
                raise
            skipped[exc.code]+=1
            affected.add(k)
            warn(exc.code,f'{rec.layer} · 第 {rec.line} 行 · {exc.zh}',
                 f'{rec.layer} · line {rec.line} · {exc.en}')
            continue
        rings.append(ring)
    if skipped:
        msg=', '.join(f'{key} × {n}' for key,n in sorted(skipped.items()))[:500]
        warn('excluded_entities','已排除非分区或不支持的实体 · '+msg,'Excluded non-boundary or unsupported entities · '+msg)
    if affected:
        msg=', '.join(labels[k] for k in sorted(affected))[:300]
        warn('unsafe_layer','为防止将孔洞计为面积，以下图层整体跳过。请单独导出无孔、无弧、无块的简单平面边界 · '+msg,
             'Skipped entire layers with ambiguous geometry. Export simple planar boundaries without holes, arcs or blocks · '+msg)
    # Do not calculate a union, convex hull or hole filling. Every polygon in
    # an ambiguous pair is excluded. Common edges are accepted.
    order=sorted(range(len(rings)),key=lambda i:rings[i].box[0])
    rejected=set()
    for p,i in enumerate(order):
        left=rings[i]
        for q in range(p+1,len(order)):
            j=order[q]
            right=rings[j]
            if right.box[0]>left.box[2]:
                break
            budget.visit()
            if _apart(left.box,right.box):
                continue
            if _shared_interior(left,right,budget):
                rejected.update((i,j))
                refs=f'{left.ent.layer} #{left.ent.line} ↔ {right.ent.layer} #{right.ent.line}'
                warn('overlap',f'边界交叠、重复或内嵌，两个分区均不导入 · {refs}',
                     f'Overlapping, duplicate or nested rings. Both excluded · {refs}')
    zones=[]
    used=set()
    area=[]
    matched=0
    for i,r in enumerate(rings):
        if i in rejected or r.ent.layer.casefold() in affected:
            continue
        name=None
        if texts:
            found=[]
            x0,y0,x1,y1=r.box
            budget.visit(len(text_points))
            for pos,label in text_points:
                if not(x0<pos[0]<x1 and y0<pos[1]<y1):
                    continue
                budget.visit(len(r.pts))
                if _inside(r.pts,pos,r.eps):
                    found.append(label)
            if len(found)==1:
                name=found[0]
            else:
                warn('ambiguous_label',f'第 {r.ent.line} 行边界内有 {len(found)} 个候选标注，改用生成名称。',
                     f'{len(found)} candidate labels in boundary at line {r.ent.line}. Generated a name.')
        if name and name.casefold() in used:
            warn('duplicate_name',f'标注 {name} 重复，已使用生成名称。',f'Duplicate label {name}. Generated a name.')
            name=None
        if name:
            matched+=1
        else:
            name=f'CAD_{len(zones)+1}'
            while name.casefold() in used:
                name+='_'
        used.add(name.casefold())
        zones.append(dict(name=name,vertices=[[x,y,0.] for x,y in r.pts],faces=r.faces,
                          imperv=None,cad=dict(layer=r.ent.layer,line=r.ent.line,areaM2=r.area,
                                               elevation=None,slopePct=None,outlet=None)))
        area.append(r.area)
    if not zones:
        reasons=' · '.join(w['en'] for w in warnings[1:4])[:450]
        reasons_zh=' · '.join(w['zh'] for w in warnings[1:4])[:450]
        raise DxfError('no_zones','没有可安全导入的分区。'+reasons_zh,
                       'No safe closed 2D boundaries to import. '+reasons,warnings)
    if any(n>5 for n in counts.values()):
        warn('similar','每类警告只展示前 5 条，完整数量见 cad.warningCounts。',
             'Only the first five warnings of each kind are shown. See cad.warningCounts.')
    meta=dict(info,chosenUnit=chosen,unitSource=source,metresPerUnit=scale,
              selectedLayers=[labels[k] for k in sorted(selected)],labelLayers=[labels[k] for k in sorted(texts)],
              labelPrefix=label_prefix,labelsMatched=matched,zoneCount=len(zones),areaM2=math.fsum(area),
              excludedZones=selected_closed-len(zones),excludedEntities=dict(skipped),
              warningCounts=dict(counts),planOnly=True)
    return dict(format='SWMM-Site/1',units='m',source='dxf',requiresManualHydrology=True,
                warnings=warnings,cad=meta,zones=zones)


def _main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('drawing',type=Path)
    parser.add_argument('--inspect',action='store_true',help='Read layers and unit declarations only.')
    parser.add_argument('--unit',choices=sorted(SCALES))
    parser.add_argument('--layer',action='append')
    parser.add_argument('--label-layer',action='append')
    parser.add_argument('--label-prefix')
    parser.add_argument('--output',type=Path,help='Create a new JSON without overwriting existing files.')
    args=parser.parse_args()
    try:
        result=probe(args.drawing) if args.inspect else read_dxf(
            args.drawing,args.layer,args.unit,args.label_layer,args.label_prefix)
        if args.output:
            with args.output.open('x',encoding='utf-8') as f:
                json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
            summary=result.get('cad',result)
            print(json.dumps(summary,ensure_ascii=True))
        else:
            print(json.dumps(result,ensure_ascii=True,allow_nan=False,indent=2))
    except (OSError,DxfError) as error:
        parser.exit(2,json.dumps({'code':getattr(error,'code','io_error'),'message':str(error)},ensure_ascii=True)+'\n')


if __name__=='__main__':
    _main()

