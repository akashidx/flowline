"""Read-only checks for Flowline's Design/Link.json. No file access or return authorisation."""
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
import re

from projdeps import scan_dependencies

__all__ = ['stamp', 'audit', 'decode_inp']

_VERSION = 'Flowline.input-audit/1'
_FLOW = {'LPS', 'CMS', 'MLD', 'CFS', 'GPM', 'MGD'}
_MAP = {'METERS', 'FEET', 'DEGREES', 'NONE'}
_CSV = ['model_key', 'source_name', 'catchment', 'source_impervious_pct',
        'simulated_impervious_pct', 'difference_percentage_points', 'match', 'zones_per_object']
_FIELD = re.compile(r'"[^"]*"|[^;\s"]+')
_HEADER = re.compile(r'\[\s*([A-Za-z_0-9]{1,64})\s*\]\s*(?:;.*)?')
_TAG = re.compile(r'\bSWMM_(?:ZONE|SOURCE|ID)\s*=|^\s*(?:FLOWLINE\b|SOURCE:|REQUESTED WGS84\b|NASA\b|INTERVAL\b)', re.I)


def decode_inp(data):
    """Decode bytes like Studio.readtext. Caller can also supply the open editor text."""
    for codec in ('utf-8-sig', 'gb18030', 'cp1252', 'latin1'):
        try:
            return data.decode(codec).replace('\r\n', '\n')
        except UnicodeDecodeError:
            pass


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _hash(obj):
    return _digest(json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf8'))


def _hex(value, length=64):
    return isinstance(value, str) and bool(re.fullmatch('[a-fA-F0-9]{%d}' % length, value))


def _text(inp):
    if isinstance(inp, bytes):
        return decode_inp(inp)
    if not isinstance(inp, str):
        raise TypeError('Expected INP text or bytes')
    return inp.replace('\r\n', '\n')


def _num(v):
    if type(v) not in (str, int, float):
        raise ValueError
    if isinstance(v, str) and not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', v):
        raise ValueError
    n = float(v)
    if not math.isfinite(n):
        raise ValueError
    return n


def _pct(v):
    n = _num(v)
    if not 0 <= n <= 100:
        raise ValueError
    return n


def _scan(text):
    """Keep token spelling, quotes, row order and section order. Ignore only separators."""
    sections = defaultdict(list)
    order, marks, flows, maps = [], [], [], []
    current = 'PREAMBLE'
    values, ids = {}, {}
    valid = True
    for raw in text.split('\n'):
        line = raw.strip(' \t')
        if not line:
            continue
        header = _HEADER.fullmatch(line)
        if header:
            current = header[1].upper()
            order.append(current)
            sections[current].append(['[' + header[1] + ']'])
            comment = line.partition(';')[2]
        else:
            pos, fields = 0, []
            while pos < len(line) and line[pos] != ';':
                if line[pos] in ' \t':
                    pos += 1
                    continue
                token = _FIELD.match(line, pos)
                if token is None or (token.end() < len(line) and line[token.end()] not in ' \t;'):
                    valid = False
                    fields.append(line[pos:])
                    pos = len(line)
                    break
                fields.append(token[0])
                pos = token.end()
            comment = line[pos+1:]
            if fields:
                if line.startswith('['):
                    valid = False
                sections[current].append(fields)
                name = fields[0]
                if current == 'OPTIONS' and name.upper() == 'FLOW_UNITS':
                    flows.append(fields[1].upper() if len(fields) == 2 else '')
                if current == 'MAP' and name.upper() == 'UNITS':
                    maps.append(fields[1].upper() if len(fields) == 2 else '')
                if current == 'SUBCATCHMENTS':
                    try:
                        if name.casefold() in ids:
                            values[ids[name.casefold()]] = None
                            raise ValueError
                        if len(fields) < 7:
                            raise ValueError
                        values[name] = _pct(fields[4])
                    except (ValueError, OverflowError):
                        values[name] = None
                        valid = False
                    ids[name.casefold()] = name
        if _TAG.search(comment):
            marks.append([current, len(sections.get(current, ())), line.startswith(';'), comment])
    flow, units = (flows or ['CFS'])[-1], (maps or ['NONE'])[-1]
    valid = valid and len(flows) <= 1 and len(maps) <= 1 and flow in _FLOW and units in _MAP
    refs = sum(r['mode'] == 'read' for r in scan_dependencies(text))
    return dict(schema=_VERSION, valid=valid, flow=flow if flow in _FLOW else None,
                map_unit=units if units in _MAP else None, read_refs=refs,
                order=_hash(order), metadata=_hash(marks),
                sections={k: _hash(v) for k, v in sections.items()}), values


def stamp(inp):
    """Additional value for Link.input_audit. No model text, filenames or full INP digest."""
    return _scan(_text(inp))[0]


def _valid_stamp(v):
    if not isinstance(v, dict) or v.get('schema') != _VERSION or type(v.get('valid')) is not bool:
        return False
    groups = v.get('sections')
    return (v.get('flow') in (*_FLOW, None) and v.get('map_unit') in (*_MAP, None)
            and type(v.get('read_refs')) is int and v['read_refs'] >= 0
            and all(_hex(v.get(k)) for k in ('order', 'metadata'))
            and isinstance(groups, dict) and all(isinstance(k, str) and re.fullmatch('[A-Z0-9_]{1,64}', k)
            and _hex(h) for k, h in groups.items()))


def _inputs(text, snap, link, original, issues):
    sha = _digest(text.encode('utf8'))
    key = link.get('inp')
    full = link.get('input_sha256')
    ref = link.get('input_audit')
    basis = 'none'
    reasons = []
    if not _hex(key, 10):
        key = None
        reasons.append('invalid_key')
    else:
        key = key.lower()
        basis = 'short_key'
    if 'input_sha256' in link:
        if not _hex(full) or full[:10].lower() != key:
            reasons.append('invalid_full_digest')
            full = None
        else:
            full = full.lower()
            basis = 'sha256'
    if 'input_audit' in link and not _valid_stamp(ref):
        reasons.append('invalid_input_audit')
        ref = None
    if original is not None:
        source = _text(original)
        digest = _digest(source.encode('utf8'))
        baseline = stamp(source)
        if digest[:10] != key or (full and digest != full) or (ref is not None and ref != baseline):
            reasons.append('wrong_reference')
            ref = None
        else:
            ref = baseline
            if not full:
                basis = 'original'
    if not snap['valid']:
        issues.append('invalid_input')
    if snap['read_refs'] or (ref and ref['read_refs']):
        issues.append('external_inputs_unchecked')
    short_match = sha[:10] == key
    flow = link.get('flow')
    if flow not in tuple(_FLOW):
        reasons.append('invalid_flow')
    if (ref and flow != ref['flow']) or ((sha == full or (not full and short_match))
            and (flow != snap['flow'] or (ref and ref != snap))):
        reasons.append('inconsistent_reference')
    if full and sha != full and short_match:
        reasons.append('short_key_conflict')
    changes = None
    if ref and not reasons:
        before, after = ref['sections'], snap['sections']
        changes = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        if not changes and snap['order'] != ref['order']:
            changes.append('ORDER')
        if snap['metadata'] != ref['metadata']:
            changes.append('METADATA')
    if reasons:
        relation = 'conflict'
        issues.extend(reasons)
    elif full == sha:
        relation = 'exact'
    elif short_match:
        relation = 'key_only'
    elif (flow != snap['flow'] and snap['flow']) or (ref and ref['map_unit'] != snap['map_unit']):
        relation = 'units_changed'
    elif not ref or not snap['valid'] or not ref['valid']:
        relation = 'unknown'
    elif not changes:
        relation = 'comments_or_spacing'
    elif changes == ['METADATA']:
        relation = 'metadata_changed'
    else:
        relation = 'content_changed'
    return dict(relation=relation, current=sha[:10], recorded=key, key_match=short_match,
                full_match=sha == full if full else None, basis=basis, changed_sections=changes,
                flow=snap['flow'], map_unit=snap['map_unit'], read_refs=snap['read_refs'])

_PARAMETERS, _SITE, _SOURCE = 'Parameters.csv', 'ModelSite.json', 'Surfaces.json'


def _safe(name):
    return "'" + name if name.startswith(('=', '+', '-', '@', '\t', '\r')) else name


def _require(value):
    if not value:
        raise ValueError


def _unique(pairs):
    obj = {}
    for name, value in pairs:
        _require(name not in obj)
        obj[name] = value
    return obj


def _zones(data, key=None):
    obj = json.loads(data.decode('utf-8-sig'), object_pairs_hook=_unique, parse_constant=_num)
    _require(isinstance(obj, dict) and obj.get('format') == 'SWMM-Site/1' and obj.get('units') == 'm')
    if key:
        _require(obj.get('source') == 'model' and isinstance(obj.get('flowline'), dict)
                 and obj['flowline'].get('project') == key)
    zones = obj['zones']
    _require(isinstance(zones, list) and zones)
    index = {}
    for z in zones:
        name = z['name']
        _require(isinstance(name, str) and name)
        field = name if key else _safe(name)
        _require(field not in index)
        points, faces = z['vertices'], z['faces']
        _require(isinstance(points, list) and points and isinstance(faces, list) and faces)
        _require(all(isinstance(p, list) and len(p) == 3 and all(
            type(c) in (int, float) and math.isfinite(c) for c in p) for p in points))
        _require(all(isinstance(f, list) and len(f) == 3 and all(
            type(i) is int and 0 <= i < len(points) for i in f) for f in faces))
        n = z.get('imperv')
        if key or n is not None:
            _require(type(n) in (int, float))
            _pct(n)
        index[field] = z
    return index


def _table(data, key, ids):
    f = io.StringIO(data.decode('utf-8-sig'), newline='')
    table = csv.reader(f, strict=True)
    _require(next(table, None) == _CSV)
    names = {_safe(name): name for name in ids}
    _require(len(names) == len(ids))
    values = {}
    for row in table:
        rec, name, label, raw, model, delta, mode, k = row
        _require(rec == key and name and label in names and label not in values)
        _require(re.fullmatch('[1-9][0-9]*', k))
        simulated = _pct(model)
        raw = None if raw == '' else _pct(raw)
        delta = None if delta == '' else _num(delta)
        count = int(k)
        _require(not (count > 1 and raw is not None))
        expected = ('group' if count > 1 else 'model' if raw is None else
                    'same' if math.isclose(raw, simulated, abs_tol=1.e-6) else 'different')
        _require(mode == expected and delta == (None if raw is None else round(simulated - raw, 6)))
        values[label] = dict(id=names[label], name=name, raw=raw, model=simulated,
                             delta=delta, mode=mode, source_count=count)
    _require(len(values) == len(ids))
    groups = Counter(r['name'] for r in values.values())
    _require(all(r['source_count'] == groups[r['name']] for r in values.values()))
    return list(values.values()), groups


def _preview(meta, records, groups):
    expected = dict(total=len(records), groups=sum(n > 1 for n in groups.values()),
                    changed=sum(r['mode'] == 'different' for r in records),
                    inherited=sum(r['mode'] == 'model' for r in records))
    _require(isinstance(meta, dict) and all(type(meta.get(k)) is int and meta[k] == n for k, n in expected.items()))
    _require(meta.get('site_copy') is (not expected['groups']))
    preview = meta.get('preview')
    _require(isinstance(preview, list) and len(preview) == min(200, len(records)))
    for saved, row in zip(preview, sorted(records, key=lambda r: r['mode'] != 'different')):
        _require(isinstance(saved, dict) and _safe(saved['name']) == row['name'])
        _require(all(saved[k] == row[k] and type(saved[k]) is not bool for k in row if k != 'name'))


_BAD = (ValueError, TypeError, OverflowError, KeyError, IndexError, AttributeError, csv.Error, RecursionError)


def _files(link, supplied, files, issues):
    manifest = link.get('files')
    if not isinstance(manifest, dict):
        issues.append('invalid_inventory')
        manifest = {}
    checked = {}
    for name, data in supplied.items():
        role = {_PARAMETERS: 'parameters', _SITE: 'site', _SOURCE: 'surfaces'}[name]
        if name not in manifest:
            status = 'unlisted' if data is not None else 'absent'
        elif not _hex(manifest[name]):
            status = 'invalid'
        elif data is None:
            status = 'unchecked' if name == _SOURCE else 'missing'
        elif not isinstance(data, bytes) or _digest(data) != manifest[name].lower():
            status = 'mismatch'
        else:
            status = 'match'
            checked[name] = data
        files[name] = status
        if status not in ('match', 'unchecked') and not (status == 'absent' and name != _PARAMETERS):
            issues.append(role + '_' + status)
    return checked


def _compare(report, values, records):
    report['aligned']=[]
    for r in records:
        name = r['id']
        current = values.get(name)
        if current == r['model']:
            report['matched'] += 1
            if len(report['aligned'])<100:
                report['aligned'].append(dict(id=name,source=r['raw'],simulated=r['model'],current=current,delta=0))
            continue
        field = 'missing' if current is None else 'different'
        report[field] += 1
        if len(report['rows']) < 100:
            report['rows'].append(dict(id=name, source=r['raw'], simulated=r['model'], current=current,
                                       delta=round(current - r['model'], 10) if current is not None else None))
    if report['missing']:
        report['issues'].append('unresolved_catchments')
    if report['different']:
        report['issues'].append('percentages_changed')
    report['outside'] = len(values.keys() - {r['id'] for r in records})


def audit(inp, link, parameters, site=None, *, original=None, source=None):
    """Pass the INP, parsed inventory, and unmodified bytes from the three named files.

    'original' is optional reference INP text. 'source' means Surfaces.json, never
    the user model. 'relation' covers text only. Counts compare linked simulated
    percentages only. Check 'issues' and 'files' independently before interpreting.
    """
    text = _text(inp)
    snap, values = _scan(text)
    issues, files = [], {}
    if not isinstance(link, dict):
        link = {}
    report = _inputs(text, snap, link, original, issues)
    report.update(total=0, matched=0, missing=0, different=0, outside=None,
                  issues=issues, files=files, rows=[])
    checked = _files(link, {_PARAMETERS: parameters, _SITE: site, _SOURCE: source}, files, issues)
    if _PARAMETERS not in checked:
        return report
    key, ids = report['recorded'], link.get('ids')
    if (not key or not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids)
            or len({n.casefold() for n in ids}) != len(ids) or link.get('catchments') != len(ids)):
        issues.append('invalid_catchment_inventory')
        return report
    try:
        records, groups = _table(checked[_PARAMETERS], key, ids)
    except _BAD:
        issues.append('invalid_parameters')
        return report
    if (link.get('units') != 'm' or type(link.get('count')) is not int
            or type(link.get('catchments')) is not int or link.get('count') != len(groups)):
        issues.append('invalid_site_inventory')
    report['total'] = len(records)
    try:
        _preview(link.get('parameters'), records, groups)
    except _BAD:
        issues.append('invalid_preview')
    _compare(report, values, records)
    if report['relation'] in ('exact', 'key_only') and (report['missing'] or report['different']):
        issues.append('input_table_conflict')
    zones = {}
    if _SOURCE in checked:
        try:
            raw = _zones(checked[_SOURCE])
            _require(set(raw) == groups.keys())
            for r in records:
                x = raw[r['name']].get('imperv')
                expected = None if x is None or r['source_count'] > 1 else round(float(x), 10)
                _require(expected == r['raw'])
            zones = raw
        except _BAD:
            issues.append('surface_conflict')
    if any(n > 1 for n in groups.values()):
        if files[_SITE] != 'absent':
            issues.append('unexpected_group_site')
    elif files[_SITE] == 'absent':
        issues.append('missing_model_site')
    elif _SITE in checked:
        try:
            models = _zones(checked[_SITE], key)
            _require(set(models) == set(ids))
            for r in records:
                m = models[r['id']]
                _require(m['imperv'] == r['model'])
                if zones:
                    _require(all(m[k] == zones[r['name']][k] for k in ('vertices', 'faces')))
        except _BAD:
            issues.append('model_site_conflict')
    return report
