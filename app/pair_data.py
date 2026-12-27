"""Pair already verified Flowline Design bundles. No I/O or result transfer.
Only a one-to-one, full-coverage impervious percentage edit is comparable.
"""
import csv
import hashlib
import io
import itertools
import json
import math
import re
from collections import Counter, defaultdict

import link_audit as audit
from design3 import _xyz_area
from ps_feedback import AREA_FACTORS
from atlas import section_rows

__all__ = ['context', 'compare']
_SCHEMA = 'Flowline.pair/1'
_XYZ = .001  # metres, including Z
_WEATHER = {'RAINGAGES','RAINGAGE','TIMESERIES','EVAPORATION','TEMPERATURE',
            'ADJUSTMENTS','SNOWPACKS','FILES','FILE'}
_REASONS = {
    'context': ('缺少分区核对摘要。请用新版重新导出，或提供与旧包完全对应的原 INP。',
                'Missing catchment checks. Export again in the new version or supply the exact original INP for the older package.'),
    'input': ('工程摘要与输入不符或内容不完整，请核实原 INP。','The input or its checks are inconsistent. Check the original INP.'),
    'external': ('模型引用外部输入，无法由交接包确认数据相同。','External input files cannot be compared from these bundles.'),
    'units': ('流量或地图单位不同、无效，或场地坐标未采用米。','Flow or map units differ or are invalid, or the site is not in metres.'),
    'weather': ('降雨、时序或气象输入不同，无法仅比较不透水率。','Rainfall, time series or weather inputs differ.'),
    'metadata': ('场地或气象来源标记不同，无法确认对应关系。','Source or weather annotations differ. The correspondence is uncertain.'),
    'settings': ('除不透水率外还有工程内容、计算设置或区段顺序差异。','Other project data, simulation settings or section order differ.'),
    'nonlid': ('扣除 LID 后无可用面积，或两包的模型面积、设施占地无效或不同。','No usable area outside LID, or the model or LID areas are invalid or different.'),
    'controls': ('汇水区除不透水率外的输入也有变化，如面积、坡度或出口。','Other catchment inputs such as area, slope or outlet differ.'),
    'coverage': ('需要两个场地完整覆盖同一组分区，编号唯一，且一分区对应一个对象。','Both sites must fully cover the same unique catchment IDs, one object per catchment.'),
    'parameters': ('不透水率、编号或来源与工程记录不符，或参数表无效。','Invalid parameters or disagreement in percentages, identifiers or sources.'),
    'locations': ('位置表或分区峰值记录缺失、重复或不一致。','Location or peak records are missing, duplicated or inconsistent.'),
    'area': ('分区投影面积无效，或与网格、清单或另一方案不符。','A projected area is invalid or disagrees with the mesh, inventory or other design.'),
    'geometry': ('分区的三维网格、坐标或高程存在差异，或缺少有效几何。','Meshes, coordinates or elevations differ, or geometry is unavailable.'),
    'method': ('两包未明确采用相同的报告时刻径流统计口径。','A common saved-step runoff method could not be verified.'),
    'unchanged': ('所有分区的模拟不透水率都相同。请选择有不透水率调整的方案。','Simulated impervious percentages are unchanged. Choose a revised design.'),
    'invalid': ('缺少可核对的设计包数据，或数据格式不受支持。','The design bundle is incomplete or unsupported.'),
}


def _hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',',':'))
    return hashlib.sha256(raw.encode('utf8')).hexdigest()


def _value_hash(percent):
    return _hash(sorted((k, float(v)) for k, v in percent.items()))


def context(inp):
    """For a new Link.json add pair_context=context(book.source). Never serialize raw input."""
    text = audit._text(inp)
    snap, values = audit._scan(text)
    bad = dict(schema=_SCHEMA, valid=False)
    if not snap['valid'] or not values:
        return bad
    active = False
    fixed = {}
    for line in text.split('\n'):
        line = line.strip(' \t')
        if not line or line.startswith(';'):
            continue
        header = audit._HEADER.fullmatch(line)
        if header:
            active = header[1].upper() == 'SUBCATCHMENTS'
            continue
        if not active:
            continue
        fields = []
        pos = 0
        while pos < len(line) and line[pos] != ';':
            if line[pos] in ' \t':
                pos += 1
                continue
            m = audit._FIELD.match(line, pos)
            if not m:
                return bad
            fields.append(m[0])
            pos = m.end()
        if len(fields) < 7 or fields[0] in fixed or fields[0] not in values:
            return bad
        try:
            if audit._num(fields[3]) <= 0 or min(audit._num(v) for v in fields[5:7]) < 0:
                return bad
        except (ValueError, OverflowError):
            return bad
        fixed[fields[0]] = fields[:4] + fields[5:]
    if fixed.keys() != values.keys():
        return bad
    si = snap['flow'] in ('LPS','CMS','MLD')
    factor = AREA_FACTORS['ha' if si else 'ac']
    model = {k: audit._num(row[3]) * factor for k,row in fixed.items()}
    # Same model area and LID footprint convention as ps_feedback._validate_input.
    lid = defaultdict(float)
    try:
        for r in section_rows(text)['LID_USAGE']:
            units, footprint = audit._num(r[2]), audit._num(r[3])
            if r[0] not in model or units < 0 or not units.is_integer() or footprint < 0:
                return dict(bad,reason='nonlid')
            lid[r[0]] += units * footprint * (1 if si else .3048**2)
    except (ValueError, IndexError, OverflowError):
        return dict(bad,reason='nonlid')
    if any(not math.isfinite(v) or not 0 < v < 1.e10 * factor or lid[k] > v + 1.e-5 for k,v in model.items()):
        return dict(bad,reason='nonlid')
    effective = {k:max(0.,v-lid[k]) for k,v in model.items()}
    return dict(schema=_SCHEMA, valid=True, count=len(values),model_m2=model,nonlid_m2=effective,
                input_sha256=hashlib.sha256(text.encode('utf8')).hexdigest(),
                audit_sha256=_hash(snap), fixed_sha256=_hash(fixed), values_sha256=_value_hash(values))


class _Reject(Exception):
    pass


def _require(condition, code):
    if not condition:
        raise _Reject(code)


def _review(packet):
    m = packet['manifest']
    snap = m.get('input_audit')
    _require(audit._valid_stamp(snap) and snap['valid'], 'input')
    _require(snap['read_refs'] == 0, 'external')
    _require('SUBCATCHMENTS' in snap['sections'] and 'OPTIONS' in snap['sections'], 'input')
    _require(m.get('flow') == snap['flow'] and m['flow'] in audit._FLOW
             and snap['map_unit'] in ('METERS','FEET') and m.get('units') == 'm', 'units')
    full = m.get('input_sha256')
    _require(audit._hex(full) and m.get('inp') == full[:10], 'input')
    c = m.get('pair_context')
    if packet.get('inp') is not None:
        ref = context(packet['inp'])
        _require(c is None or ref == c, 'input')
        c = ref
    _require(c is not None, 'context')
    if isinstance(c,dict) and c.get('reason') == 'nonlid':
        raise _Reject('nonlid')
    _require(isinstance(c,dict) and c.get('schema') == _SCHEMA and c.get('valid') is True
             and c.get('input_sha256') == full and c.get('audit_sha256') == _hash(snap)
             and type(c.get('count')) is int and c['count'] > 0
             and all(audit._hex(c.get(k)) for k in ('fixed_sha256','values_sha256')), 'input')
    ids = m['ids']
    _require(isinstance(ids,list) and all(isinstance(k,str) and k for k in ids)
             and all(type(m.get(k)) is int and m[k] == len(ids) for k in ('count','catchments'))
             and len(ids) == c['count'] == len({k.casefold() for k in ids})
             and len({audit._safe(k) for k in ids}) == len(ids), 'coverage')
    for field in ('model_m2','nonlid_m2'):
        d = c.get(field)
        _require(isinstance(d,dict) and d.keys() == set(ids) and all(
            type(v) in (int,float) and math.isfinite(v) and v>=0 for v in d.values()), 'nonlid')
    _require(all(c['model_m2'][k] > 0 and c['nonlid_m2'][k]<=c['model_m2'][k] for k in ids), 'nonlid')
    return m, snap, c


def _pair(left, right):
    ml, a, ca = left
    mr, b, cb = right
    _require(a['flow'] == b['flow'] and a['map_unit'] == b['map_unit'], 'units')
    _require(set(ml['ids']) == set(mr['ids']), 'coverage')
    _require(isinstance(ml.get('method'), str) and ml['method'] == mr.get('method')
             and ml['method'].startswith('Synchronous source sum, then maximum over saved intervals.'), 'method')
    sa, sb = a['sections'], b['sections']
    diffs = {s for s in set(sa)|set(sb) if sa.get(s) != sb.get(s)}
    _require(not diffs.intersection(_WEATHER), 'weather')
    _require(a['metadata'] == b['metadata'], 'metadata')
    _require(a['order'] == b['order'] and not diffs - {'SUBCATCHMENTS'}, 'settings')
    _require(ca['model_m2'] == cb['model_m2'] and ca['nonlid_m2'] == cb['nonlid_m2'], 'nonlid')
    _require(ca['fixed_sha256'] == cb['fixed_sha256'], 'controls')
    if ca['values_sha256'] != cb['values_sha256']:
        _require(ml['input_sha256'] != mr['input_sha256'] and 'SUBCATCHMENTS' in diffs, 'input')


def _natural(name):
    return tuple((0,int(v)) if v.isdigit() and len(v)<16 else (1,v.casefold())
                 for v in re.split('([0-9]+)',name))


def _locations(files, flow, ids):
    data = files['Locations.csv']
    table = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    _require(next(table,None) == ['name','catchments','area_m2','z_min_m','z_max_m','peak_'+flow], 'locations')
    rows = {}
    keys = {audit._safe(k):k for k in ids}
    for name, label, area, lo, hi, peak in table:
        _require(label in keys and keys[label] not in rows and name, 'locations')
        area, lo, hi, peak = map(audit._num, (area,lo,hi,peak))
        _require(peak >= 0 and lo <= hi, 'locations')
        _require(area > 0, 'area')
        rows[keys[label]] = dict(name=name, area=area, lo=lo, hi=hi, peak=peak)
    _require(rows.keys() == set(ids), 'locations')
    key = 'SWMM-peaks-'+flow+'.csv'
    if key in files:
        peaks = csv.reader(io.StringIO(files[key].decode('utf-8-sig'),newline=''),strict=True)
        _require(next(peaks,None) == ['id','name','value'], 'locations')
        seen = set()
        for label,name,value in peaks:
            _require(label in keys and label not in seen, 'locations')
            r = rows[keys[label]]
            _require(name == r['name'] and audit._num(value) == r['peak'], 'locations')
            seen.add(label)
        _require(seen == keys.keys(), 'locations')
    return rows

def _read(files, reviewed):
    m, snap, c = reviewed
    ids = m['ids']
    try:
        records, groups = audit._table(files['Parameters.csv'],m['inp'],ids)
        _require(len(groups) == len(ids) and all(n == 1 for n in groups.values()), 'coverage')
        # A record order change must not invalidate the ID-based check.
        byid = {r['id']:r for r in records}
        preview = m['parameters']['preview']
        order = [x['id'] for x in preview]
        _require(len(set(order)) == len(order), 'parameters')
        included = set(order)
        ordered = [byid[i] for i in order] + [r for r in records if r['id'] not in included]
        audit._preview(m['parameters'],ordered,groups)
        _require(c['values_sha256'] == _value_hash({k:r['model'] for k,r in byid.items()}), 'parameters')
    except audit._BAD:
        raise _Reject('parameters')
    try:
        loc = _locations(files,snap['flow'],ids)
    except audit._BAD:
        raise _Reject('locations')
    try:
        model = audit._zones(files['ModelSite.json'],m['inp'])
        raw = audit._zones(files['Surfaces.json'])
        _require(model.keys() == set(ids) and raw.keys() == groups.keys(), 'coverage')
        _require(len({z['name'].casefold() for z in raw.values()}) == len(ids),'coverage')
        for k,r in loc.items():
            info = byid[k]
            _require(r['name'] == info['name'],'locations')
            z,src = model[k],raw[info['name']]
            pct = src.get('imperv')
            _require(z['imperv']==info['model'] and info['raw']==(None if pct is None else round(float(pct),10)), 'parameters')
            pts,faces = z['vertices'],z['faces']
            _require(pts == src['vertices'] and faces == src['faces'],'geometry')
            _require(all(len(set(f))==3 for f in faces),'geometry')
            lo,hi = min(v[2] for v in pts),max(v[2] for v in pts)
            _require(lo == r['lo'] and hi == r['hi'],'geometry')
            area = _xyz_area(pts,faces,k,[])
            _require(math.isfinite(area) and area > 0 and math.isclose(r['area'],area,rel_tol=1.e-10,abs_tol=1.e-6),'area')
            # Exchange.validate allows a rounded declared area. No such 2% allowance between designs.
            declared = c['model_m2'][k]
            _require(abs(area-declared) <= max(.01,declared*.02),'area')
            r.update(name=src['name'],imperv=info['model'],points=pts,faces=faces)
        _require(math.isclose(math.fsum(r['area'] for r in loc.values()),audit._num(m['area_m2']),
                              rel_tol=1.e-10,abs_tol=1.e-6),'area')
    except audit._BAD:
        raise _Reject('geometry')
    return loc


def _same_mesh(a,b):
    """A strict 3D vertex bijection plus triangle multiset, regardless of index or winding order."""
    pa,pb = a['points'],b['points']
    _require(len(pa)==len(pb) and len(a['faces'])==len(b['faces']),'geometry')
    _require(abs(a['lo']-b['lo'])<=_XYZ and abs(a['hi']-b['hi'])<=_XYZ,'geometry')
    if all(math.dist(x,y)<=_XYZ for x,y in zip(pa,pb)):
        indices = list(range(len(pa)))
    else:
        def cell(pt):
            return tuple(math.floor(v/_XYZ) for v in pt)
        grid = defaultdict(list)
        for i,pt in enumerate(pa):
            grid[cell(pt)].append(i)
        indices = []
        for p in pb:
            cells = itertools.product(*(range(v-1,v+2) for v in cell(p)))
            found = (i for bucket in cells for i in grid.get(bucket,()) if math.dist(pa[i],p)<=_XYZ)
            match = next(found,None)
            _require(match is not None and next(found,None) is None,'geometry')
            indices.append(match)
        _require(len(set(indices)) == len(indices),'geometry')
    first = Counter(tuple(sorted(face)) for face in a['faces'])
    second = Counter(tuple(sorted(indices[i] for i in face)) for face in b['faces'])
    _require(first == second,'geometry')
    _require(math.isclose(a['area'],b['area'],rel_tol=1.e-6,abs_tol=1.e-4),'area')


def _compare(left,right):
    la,lb = _review(left),_review(right)
    _pair(la,lb)
    a,b = _read(left['files'],la),_read(right['files'],lb)
    c = la[2]
    rows = []
    for k in sorted(a,key=_natural):
        x,y = a[k], b[k]
        _same_mesh(x,y)
        ia,ib = x['imperv'],y['imperv']
        pa,pb = x['peak'],y['peak']
        available = c['nonlid_m2'][k]
        rate = (pa-pb)/pa*100 if pa > 0 else None
        _require(rate is None or math.isfinite(rate),'locations')
        rows.append(dict(id=k,name_a=x['name'],name_b=y['name'],area_m2=x['area'],
                         model_m2=c['model_m2'][k],nonlid_m2=available,
                         imperv_a=ia,imperv_b=ib,delta_pp=ib-ia,removed_m2=(ia-ib)*available/100,
                         peak_a=pa,peak_b=pb,delta_peak=pb-pa,reduction_pct=rate))
    def total(key):
        return math.fsum(r[key] for r in rows)
    net = total('nonlid_m2')
    _require(net>0,'nonlid')
    changed = sum(r['delta_pp'] != 0 for r in rows)
    _require(changed,'unchanged')
    _require(any(r['delta_pp'] and r['nonlid_m2']>0 for r in rows),'nonlid')
    def mean(key):
        return math.fsum(r[key]*r['nonlid_m2'] for r in rows)/net
    wa,wb = mean('imperv_a'),mean('imperv_b')
    notes = [
        ['不透水率按扣除 LID 后的模型面积加权。面积减少量取 A 减 B，正值表示减少。',
         'Impervious percentages use model area outside LID. Area removed is A minus B, positive for a decrease.'],
        ['峰值按各分区自身的报告时刻统计。各分区峰值之和不能代表系统峰值。',
         'Peaks use each catchment’s saved samples. Their sum does not represent a system peak.'],
        ['按输入记录和三维网格比对，普通注释与空白可不同。未重新运行模拟。',
         'Compared input records and 3D meshes. Ordinary comments and spacing may differ. No simulation was rerun.']
    ]
    if any(r['nonlid_m2']==0 for r in rows):
        notes.append(['部分分区全部为 LID，占地已从加权基数中扣除。','Fully LID-covered catchments have zero weight.'])
    if any(r['peak_a']==0 for r in rows):
        notes.append(['A 峰值为零的分区不计算削减率。','No reduction percentage is defined for a zero A peak.'])
    return dict(ok=True,flow=la[0]['flow'],area_m2=total('area_m2'),model_m2=total('model_m2'),
                nonlid_m2=net,removed_m2=total('removed_m2'),count=len(rows),changed=changed,
                imperv_a=wa,imperv_b=wb,delta_pp=wb-wa,rows=rows,notes=notes)


def compare(left,right):
    """Return verified pairs or a bilingual reason and no rows. Never compare zones by row number."""
    try:
        return _compare(left,right)
    except _Reject as exc:
        code = str(exc)
    except audit._BAD + (ArithmeticError,):
        code = 'invalid'
    zh,en = _REASONS[code]
    return dict(ok=False,code=code,zh=zh,en=en,rows=[])
