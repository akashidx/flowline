"""Preview and apply explicit site percentages to existing SWMM subcatchments.

The caller keeps both documents. No source is opened or written here. Normalized
sites use terrain.read_site's full-resolution polygon and area, never its display
triangles for measurement. The generated site.id is not a model identifier.
"""
import hashlib
import json
import math
import re
from collections import defaultdict
from urllib.parse import unquote

# The SWMM map uses independent units. No implicit assumptions about missing units.
_MAP = {'METERS': 1.0, 'FEET': .3048}
_AREA = {k: 10000.0 for k in ('LPS', 'CMS', 'MLD')}
_AREA.update({k: 4046.8564224 for k in ('CFS', 'GPM', 'MGD')})
_XY = .001               # metres at each vertex
_TAG = re.compile(r'(?<!\S)SWMM_(ID|ZONE|SOURCE)=([^\s;]*)', re.I)
_TOKEN = re.compile(r'"[^"]*"|[^\s;]+')
_FIELDS = {'imperv': 4, 'slope': 6}


class _Block(ValueError):
    def __init__(self, code, zh, en):
        self.code, self.zh, self.en = code, zh, en
        super().__init__(zh + ' / ' + en)


def _number(v):
    if isinstance(v, bool):
        raise ValueError('boolean')
    n = float(v)
    if not math.isfinite(n):
        raise ValueError('not finite')
    return n


def _text(v):
    return '' if v is None else str(v).strip()


def _decode(value):
    if not value or re.search(r'%(?![0-9A-Fa-f]{2})', value):
        raise ValueError('invalid source tag')
    return unquote(value, errors='strict')


# SU3 embeds both immutable project/instance identifiers and mutable revision
# and surface stamps. Only parameter review can follow an instance across
# revisions. Its plan boundary and area still must pass all geometric checks.
_SU3 = re.compile(r'(.+) ~SU3\.([a-f0-9]{20})\.[a-f0-9]{16}\.([a-f0-9]{24})\.[a-f0-9]{24}')


def sketchup_key(name):
    match = _SU3.fullmatch(name)
    return match.groups() if match else None


def _parse(source):
    lines = source.splitlines(keepends=True)
    records = {}
    polygons = defaultdict(list)
    units = defaultdict(set)
    aliases = defaultdict(set)
    section = ''
    for no, raw in enumerate(lines):
        # Retain the BOM in character offsets for lossless editing.
        body, _, comment = raw.partition(';')
        tag = re.fullmatch(r'\s*\[([^\]]+)\]\s*', body.lstrip('\ufeff'))
        if tag:
            section = tag[1].strip().upper()
            continue
        if section not in ('SUBCATCHMENTS', 'POLYGONS', 'MAP', 'OPTIONS'):
            continue
        parts = list(_TOKEN.finditer(body))
        if not parts:
            continue
        cols = [p.group().strip('"') for p in parts]
        key = cols[0]
        if section in ('MAP', 'OPTIONS'):
            if (section, key.upper()) in (('MAP','UNITS'), ('OPTIONS','FLOW_UNITS')):
                units[section].add(cols[1].upper() if len(cols) > 1 else '')
        elif section == 'POLYGONS':
            polygons[key].append(cols[1:3])
        else:
            if key in records:
                records[key]['duplicate'] = True
                continue
            record = records[key] = dict(index=no, cols=cols, parts=parts, tags={})
            aliases[('id', key)].add(key)
            aliases[('name', key)].add(key)
            for field, value in _TAG.findall(comment):
                field = field.upper()
                try:
                    label = _decode(value)
                except (ValueError, UnicodeError):
                    record['invalid'] = True
                    continue
                if field in record['tags'] and record['tags'][field] != label:
                    record['invalid'] = True
                record['tags'][field] = label
                aliases[('id' if field == 'ID' else 'name', label)].add(key)
                su = sketchup_key(label) if field != 'ID' else None
                if su:
                    aliases[('su3', su)].add(key)
    return lines, records, polygons, aliases, units


def _identifiers(zone):
    data = zone.get('blender')
    explicit = (zone.get('swmm_id'), zone.get('SWMM_ID'),
                data.get('sourceId') if isinstance(data, dict) else None)
    sources = (zone.get('swmm_source'), zone.get('SWMM_SOURCE'), zone.get('sourceName'))
    return ({_text(a) for a in explicit if _text(a)}, {_text(a) for a in sources if _text(a)})


def _match(zone, aliases, records):
    ids, sources = _identifiers(zone)
    if len(ids) > 1 or len(sources) > 1:
        raise _Block('key_conflict', '来源标识互相冲突。', 'Conflicting source identifiers.')
    key = next(iter(ids), '')
    src = next(iter(sources), '')
    name = _text(zone.get('name'))
    clues = []
    for kind, value in [('id', key), ('name', src), ('name', name)]:
        if not value:
            continue
        su = sketchup_key(value) if kind == 'name' else None
        options = aliases.get(('su3', su) if su else (kind, value), set())
        if options:
            clues.append(options)
        elif kind == 'id' or value == src:
            raise _Block('missing_key', '原工程没有相同的明确编号或来源键，请核对工程及分区。', 'Explicit ID or source key is absent. Check project and zone.')
    if not clues:
        raise _Block('not_found', '无精确匹配。请保留原分区编号或来源名。', 'No exact match. Keep the original zone ID or source name.')
    possible = set.intersection(*clues)
    if not possible:
        raise _Block('key_conflict', '编号、对象名或来源指向不同分区。', 'ID, object name or source refer to different catchments.')
    if len(possible) != 1:
        raise _Block('ambiguous', '同一来源对应多个分区，请按单个分区导出。', 'One source covers several catchments. Export individual zones.')
    sid, = possible
    rec = records[sid]
    if rec.get('duplicate') or rec.get('invalid'):
        raise _Block('invalid_id', '工程内有重复编号或损坏的关联注释。', 'Duplicate ID or invalid link comment in the project.')
    tags = rec['tags']
    if key:
        why = 'SWMM_ID'
    elif tags.get('SOURCE') in {src, name}:
        why = 'SWMM_SOURCE'
    elif tags.get('ZONE') in {src, name}:
        why = 'SWMM_ZONE'
    elif sketchup_key(name) or sketchup_key(src):
        why = 'SketchUp'
    else:
        why = 'name'
    return sid, why


def _ring(points, factor=1.0):
    result = []
    for p in points:
        if len(p) != 2:
            raise ValueError('malformed XY')
        q = (_number(p[0]) * factor, _number(p[1]) * factor)
        if not result or q != result[-1]:
            result.append(q)
    if len(result) > 1 and result[0] == result[-1]:
        result.pop()
    if len(result) < 3 or len(set(result)) != len(result):
        raise _Block('polygon', '缺少可核对的单一闭合边界。', 'A single verifiable polygon is required.')
    return result


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _surface_area(ring):
    area = abs(math.fsum(_cross(ring[0], ring[i-1], ring[i]) for i in range(2,len(ring)))) / 2
    if not math.isfinite(area) or area < 1e-9:
        raise _Block('polygon', '边界无有效投影面积。', 'Invalid projected area.')
    return area


def _corners(ring):
    # Only collapse subdivisions on a straight segment, never a reversed run.
    def inline(a, b, c):
        d = math.dist(a,c)
        return d > 0 and abs(_cross(a,b,c)) <= 1e-7*d and max(math.dist(a,b),math.dist(b,c)) <= d
    return [p for i,p in enumerate(ring) if not inline(ring[i-1],p,ring[(i+1)%len(ring)])]


def _aligned(left, right):
    def equivalent(a, b):
        if len(a) != len(b) or len(a) < 3:
            return False
        start = min(range(len(b)), key=lambda i: math.dist(a[0],b[i]))
        return any(all(math.dist(p,b[(start+step*i)%len(b)]) <= _XY for i,p in enumerate(a))
                   for step in (1,-1))
    return equivalent(left, right) or equivalent(_corners(left), _corners(right))


def _units(values, override):
    flow = next(iter(values['OPTIONS'])) if len(values['OPTIONS']) == 1 else ''
    unit = next(iter(values['MAP'])) if len(values['MAP']) == 1 else ''
    manual = _text(override).upper()
    if flow not in _AREA:
        raise _Block('flow_units','需明确唯一的 FLOW_UNITS 才能换算公顷或英亩。','Set one FLOW_UNITS value to convert hectares or acres.')
    if len(values['MAP']) > 1 or (manual and unit in _MAP and unit != manual):
        raise _Block('map_conflict','地图单位冲突，请先核对 MAP。','Conflicting map units. Check MAP first.')
    if unit not in ('', 'NONE', *_MAP):
        raise _Block('map_unsupported','仅能核对以米或英尺表示的投影平面坐标。','Only projected coordinates in metres or feet can be verified.')
    unit = manual or unit
    if unit not in _MAP:
        raise _Block('map_units','地图单位未知，请确认地图坐标使用米或英尺。','Unknown map units. Confirm whether coordinates use metres or feet.')
    return flow, unit


def _measure(site, raw):
    if site.get('format') is not None:
        import terrain
        # The raw protocol only defines metres. Refuse other units/formats.
        single = dict(site, zones=[raw])
        name, triangles, imperv = terrain._read_json(single, 1.0)[0]
        zone = terrain._geometry(name, triangles, lambda *_: None)
        if not zone:
            raise _Block('surface','场地无有效水平投影。','The site has no usable horizontal projection.')
        zone['imperv'] = imperv
    else:
        zone = raw
    polygon = _ring(zone['polygon'])
    area = _number(zone['area'])
    triangles = zone.get('triangles')
    full = triangles and len(triangles) == zone.get('count',len(triangles)) and site.get('count',0) <= 7000
    if full:
        # Reject a convex-hull preview of holes or disconnected components.
        import terrain
        triples = [tuple(tuple(p) for p in t) for t in triangles]
        boundary, simplified = terrain._outline(triples, {p for t in triples for p in t})
        if simplified or not _aligned(_ring(boundary), polygon):
            raise _Block('mesh_outline','网格与边界不符，或含多个环、洞或断开面。','Mesh boundary differs or contains holes or disconnected rings.')
        projected = math.fsum(abs(_cross(*t)) for t in triples) / 2
        if not math.isclose(projected, area, rel_tol=1e-7, abs_tol=1e-6):
            raise _Block('mesh_area','三角网与场地投影面积不一致。','The mesh and site projection areas differ.')
    if area <= 0 or not math.isclose(area, _surface_area(polygon),rel_tol=1e-7,abs_tol=1e-6):
        raise _Block('mesh_area','场地边界与有效面投影面积不一致，请检查重叠面或孔洞。','Site outline and projected surface area differ. Check overlaps and holes.')
    return zone, polygon, area


def _slope(site, zone):
    # A 2-D import may have a placeholder 0.01% assigned by terrain.
    if ('partition' in site or 'cad' in site or zone.get('sourceName') or
        not zone.get('triangles') or zone.get('slope') is None or not zone.get('bounds')):
        return None
    lo, hi = zone['bounds']
    value = _number(zone['slope'])
    if _number(hi[2]) - _number(lo[2]) > .000001 and .01 < value <= 100:
        return value
    return None


def _existing(record, flow):
    cols = record['cols']
    area = _number(cols[3]) * _AREA[flow]
    before = {key:_number(cols[i]) for key,i in _FIELDS.items()}
    if len(cols) < 8 or not (0 <= before['imperv'] <= 100) or before['slope'] < 0 or not (0 < area < math.inf):
        raise _Block('model_value', '原汇水区参数无效。', 'Invalid existing catchment parameters.')
    return before, area


def _review(row, records, polygons, site, raw, flow, unit, slope):
    sid = row['id']
    before, model_area = _existing(records[sid], flow)
    row.update(before=before, after=before.copy(), modelAreaM2=model_area)
    zone, shape, measured = _measure(site, raw)
    row['areaM2'] = measured
    outline = _ring(polygons.get(sid, ()), _MAP[unit])
    mapped = _surface_area(outline)
    row['polygonAreaM2'] = mapped
    tolerance = max(.0001, min(.5, model_area*.0005))
    if max(abs(a - model_area) for a in (measured,mapped)) > tolerance:
        nums = f'{model_area:.8g} / {mapped:.8g} / {measured:.8g} m²'
        raise _Block('area_mismatch', '工程、地图、场地投影面积不一致，请核对比例及单位。' + nums, 'Model, map and site areas differ. Check scale and units. ' + nums)
    if not _aligned(shape, outline):
        raise _Block('coordinate_mismatch','平面边界位置或形状已改变，请核对坐标系、位移和缩放。','Plan boundary moved or changed shape. Check coordinates, position and scale.')
    grade = _slope(site, zone)
    row['slopeAllowed'] = grade is not None
    percent = zone.get('imperv')
    if isinstance(raw.get('imperv'), bool):
        raise ValueError('boolean')
    proposals = {}
    if percent is not None:
        percent = _number(percent)
        if not 0 <= percent <= 100:
            raise _Block('percent', '不透水率必须在 0 至 100% 内。', 'Imperviousness must be between 0 and 100%.')
        proposals['imperv'] = percent
    if slope and grade is not None:
        proposals['slope'] = grade
    for field, value in proposals.items():
        # Blender stores vertex coordinates with single-precision round-off.
        tol = 1e-5 if field == 'slope' else 1e-6
        v = float(format(value, '.10g'))
        if abs(before[field] - v) > tol:
            row['fields'].append(field)
            row['after'][field] = v
    if row['fields']:
        row.update(status='change',code='change',zh='可同步已选参数。',en='Selected parameters may be updated.')
    elif not proposals:
        row.update(status='unchanged',code='empty',zh='未给出可用参数，保留原值。',en='No explicit usable values. Keep existing parameters.')
    else:
        row.update(status='unchanged',code='same',zh='与原工程一致。',en='Matches the existing project.')
    if slope and grade is None:
        row['zh'] += ' 坡度未采用，仅支持具有高差的未划分三维面。'
        row['en'] += ' Slope skipped. Only unsplit 3D surfaces with relief qualify.'


def _plan(inp_text, site, slope, map_units):
    if not isinstance(inp_text, str) or not isinstance(site, dict) or not isinstance(site.get('zones'),list) or not site['zones']:
        raise ValueError('请先载入工程及场地。 / Load a project and a site first.')
    if not isinstance(slope, bool):
        raise ValueError('坡度开关应为布尔值。 / Slope option must be boolean.')
    lines, records, polygons, aliases, units = _parse(inp_text)
    rows, matched = [], defaultdict(list)
    unit_error = None
    flow = unit = ''
    try:
        flow, unit = _units(units, map_units)
    except _Block as error:
        unit_error = error

    def block(row, err):
        row.update(status='blocked', code=err.code, zh=err.zh, en=err.en,
                   after=row['before'].copy(), fields=[], slopeAllowed=False)

    for raw in site['zones']:
        if not isinstance(raw, dict):
            raw = {}
        row = dict(id='', name=_text(raw.get('name')), match='', before={}, after={}, fields=[],
                   areaM2=None,modelAreaM2=None,polygonAreaM2=None,slopeAllowed=False)
        rows.append(row)
        try:
            row['id'], row['match'] = _match(raw, aliases, records)
            matched[row['id']].append(row)
            if unit_error:
                raise unit_error
            _review(row, records, polygons, site, raw, flow, unit, slope)
        except _Block as err:
            block(row, err)
        except (ValueError, TypeError, IndexError, KeyError, ArithmeticError) as err:
            block(row, _Block('invalid','工程数值、网格或导入参数无效，请核对源文件。','Invalid model, mesh or site values. Check the source file.'))
    for targets in matched.values():
        if len(targets) > 1:
            for row in targets:
                block(row, _Block('duplicate', '多个来源指向同一汇水区，请保留一个分析面。', 'More than one source targets this catchment. Keep one analysis surface.'))
    changes = sum(r['status'] == 'change' for r in rows)
    blocked = sum(r['status'] == 'blocked' for r in rows)
    result = dict(ok=not blocked, changes=changes, blocked=blocked, unchanged=len(rows)-changes-blocked,
                  rows=rows, flowUnits=flow, mapUnits=unit, slope=slope)
    # Bind confirmation to the exact INP, the inspected proposals and options.
    digest = hashlib.sha256(inp_text.encode('utf-8','surrogatepass'))
    digest.update(b'\0' + json.dumps(result, sort_keys=True, allow_nan=False, separators=(',',':')).encode('ascii'))
    result['token'] = digest.hexdigest()
    return result, lines, records


def preview(inp_text, site, *, slope=False, map_units=None):
    """Return JSON-ready review rows and a confirmation token. Never mutate inputs."""
    return _plan(inp_text, site, slope, map_units)[0]


def apply(inp_text, site, *, ids, token, slope=False, map_units=None):
    """Return patched INP text. Refuse stale, empty, blocked or duplicate selections."""
    review, lines, records = _plan(inp_text, site, slope, map_units)
    if not isinstance(token, str) or token != review['token']:
        raise ValueError('工程或候选参数已变化，请重新预览。 / Project or proposed values changed. Preview again.')
    allowed = {r['id']:r for r in review['rows'] if r['status']=='change'}
    if (not isinstance(ids,(list, tuple)) or not ids or any(not isinstance(i,str) or i not in allowed for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError('仅可选择预览中允许变更的分区，且不得重复。 / Select distinct eligible changes from the preview.')
    for sid in ids:
        row = allowed[sid]
        rec = records[sid]
        no = rec['index']
        # Work backwards so every untouched space, tab, note and newline survives.
        for field in sorted(row['fields'], key=_FIELDS.get, reverse=True):
            start, end = rec['parts'][_FIELDS[field]].span()
            lines[no] = lines[no][:start] + format(row['after'][field], '.10g') + lines[no][end:]
    return ''.join(lines)
