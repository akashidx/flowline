"""A narrow, in-memory FromImp revision for the FL_RG screening design.

The caller must recover the selected source through the search session first.
This validates the supported input form. It cannot authenticate an INP or
replace a simulation, routing survey, hydraulic review or feasibility check.
"""
from __future__ import annotations

import math
import re
from decimal import Decimal
import lid_variant as rg

__all__ = ['inspect', 'change']
_TOKEN = re.compile(r'[^ \t;]+')
_SECTIONS = {'OPTIONS', 'SUBCATCHMENTS', 'SUBAREAS', 'LID_CONTROLS', 'LID_USAGE'}
_LIDS = {'LID_CONTROLS', 'LID_USAGE'}
_INVALID = '工程输入或设施参数无效 / Invalid model or RG parameter'
_SOURCE = '仅支持自动设计产生的 FL_RG 雨水花园 / Use an automatic FL_RG rain-garden design'
_AMBIGUOUS = '分区、设施或部署记录重复或不明确 / Duplicate or ambiguous zone, control or deployment'
_RATE = '接入比例不能小于零或超过本区筛选上限 / Capture must be between zero and this zone’s screening cap'


def _need(condition, msg):
    if not condition:
        raise ValueError(msg)


def _num(word):
    _need(word.isascii(),_INVALID)
    value = rg._num(word, text=True)
    _need(abs(value) >= 1.e-100 or not Decimal(word), _INVALID)
    return value


def _records(inp):
    """Retain original code-point offsets including a BOM, comments and every line ending."""
    _need(isinstance(inp,str) and inp and not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x85\u2028\u2029]', inp),
          _INVALID)
    base = []
    data = {k:[] for k in _SECTIONS}
    section = ''
    pos = 0
    for line in inp.splitlines(keepends=True):
        start = int(pos==0 and line.startswith('\ufeff'))
        body = line[start:].rstrip('\r\n').partition(';')[0]
        core = body.strip(' \t')
        if core.startswith('['):
            m = re.fullmatch(r'\[[ \t]*([A-Za-z0-9_]+)[ \t]*\]',core)
            _need(m,'请使用完整分段名 / Use complete section headers')
            key = m[1].upper()
            section = rg.ALIAS.get(key,key)
            if section not in _SECTIONS:
                _need(not section.startswith(('LID','SUBAREA','SUBCATCH','OPTION')) and
                      not any(s.startswith(section) for s in _SECTIONS),
                      '请核实 LID、汇水和选项段名 / Ambiguous LID, subcatchment or options section')
        elif core and section in _SECTIONS:
            spans = list(_TOKEN.finditer(body))
            row = [m[0] for m in spans]
            _need(row and all(word and not re.search(r'[\s"\ufeff]',word) for word in row),_INVALID)
            if section=='LID_USAGE':
                _need(len(row)==8,_SOURCE)
                target=spans[6]
                data[section].append((row,(pos+start+target.start(),pos+start+target.end())))
            else:
                data[section].append(row)
        if section not in _LIDS:
            base.append(line)
        pos += len(line)
    return data,''.join(base)


def _control(rows,flow):
    # Compare the fields (not whitespace or labels) to the current screening profile.
    expected = rg._records(rg._text('',flow,[]))['LID_CONTROLS']
    _need(len(rows)==len(expected),_SOURCE)
    defs = {}
    for row in rows:
        _need(len(row)>=2 and row[0].upper()==rg.CONTROL and row[1].upper() not in defs,_SOURCE)
        defs[row[1].upper()] = row
    for example in expected:
        found=defs.get(example[1])
        _need(found and len(found)==len(example) and
              all(_num(v)==float(x) for v,x in zip(found[2:],example[2:])),_SOURCE)


def _unique(rows):
    seen={}
    for r in rows:
        key=r[0].casefold()
        _need(key not in seen,_AMBIGUOUS)
        seen[key]=r
    return seen


def _routing(row):
    _need(row and len(row) in (7,8),'目标缺少完整 SUBAREAS 行 / A complete SUBAREAS row is required')
    _need(all(_num(v)>=0 for v in row[1:6]) and _num(row[5])<=100,_INVALID)
    route=row[6].upper()
    route={'PERV':'PERVIOUS','IMPERV':'IMPERVIOUS'}.get(route,route)
    share=_num(row[7]) if len(row)>7 else 100.
    _need(0<=share<=100 and route in ('OUTLET','IMPERVIOUS','PERVIOUS'),
          '分区内转流设置不明确 / Check the subarea routing setting')
    # The optional percentage only applies to routing between subareas.
    if route=='PERVIOUS' and share:
        raise ValueError('不透水面已向透水面转流，不能直接按剩余硬地折算 / Impervious runoff is routed to pervious ground')
    if route=='IMPERVIOUS' and share:
        raise ValueError('透水面已向不透水面转流，不能直接按剩余硬地折算 / Pervious runoff is routed to impervious ground')
    return route


def _find(inp,zone):
    _need(isinstance(zone,str) and zone and zone==zone.strip(),
          '请选择有花园的汇水区 / Choose a catchment with a rain garden')
    raw,reference=_records(inp)
    _need(raw['LID_USAGE'] and raw['LID_CONTROLS'],_SOURCE)
    # Reject abbreviations or a second definition rather than guessing the area system.
    flow_rows=[r for r in raw['OPTIONS'] if r[0].upper().startswith('FLOW_UNIT') or
               'FLOW_UNITS'.startswith(r[0].upper())]
    _need(len(flow_rows)==1 and len(flow_rows[0])==2 and flow_rows[0][0].upper()=='FLOW_UNITS',
          '需要唯一明确的 FLOW_UNITS / A single explicit FLOW_UNITS setting is required')
    flow=flow_rows[0][1].upper()
    _need(flow in rg.US+rg.SI,_INVALID)
    _control(raw['LID_CONTROLS'],flow)
    # Reuse the generator's units, area conversion, rainfall/dependency and zone checks.
    base=rg.inspect(reference)
    _need(base['flow']==flow and not base['default_cfs'],_INVALID)
    ids={r['id'].casefold():r for r in base['zones']}
    subs=_unique(raw['SUBCATCHMENTS'])
    routes=_unique(raw['SUBAREAS'])
    _need(ids.keys()==subs.keys() and routes.keys()<=subs.keys(),_AMBIGUOUS)
    uses=set()
    result=None
    for row,offset in raw['LID_USAGE']:
        key=row[0].casefold()
        _need(key in ids and key not in uses,_AMBIGUOUS)
        uses.add(key)
        _need(row[1].upper()==rg.CONTROL and re.fullmatch(r'[1-9][0-9]{0,9}',row[2]) and
              all(_num(row[i])==0 for i in (4,5,7)),_SOURCE)
        route=_routing(routes.get(key))
        _need(len(subs[key]) in (8,9),_INVALID)
        for param in subs[key][3:8]:
            _num(param)
        zone_info=ids[key]
        count=int(row[2])
        area=zone_info['model_m2']
        pct=zone_info['before']
        unit=_num(row[3])*(rg.FT2 if flow in rg.US else 1.)
        raw_area=unit*count
        # The generator allocates integer 0.01 m² increments, then writes unit area to
        # 15 significant digits in INP units. Restore cents only after validating that round trip.
        garden=round(raw_area,2)
        _need(0<garden<=zone_info['available_m2'] and count<=2147483647 and
              count==math.ceil(garden/rg.MAX_UNIT_M2) and
              math.isclose(raw_area,garden,abs_tol=1.e-10,rel_tol=1.e-14),
              '花园占地或单元数超出自动设计范围 / Garden area or count outside the automatic design limits')
        imperv=(area-garden)*pct/100
        _need(imperv>0,'没有可接入的剩余不透水面 / No remaining impervious source')
        cap=min(rg.MAX_FROM_PCT,100*rg.LOADING*garden/imperv)
        limit=float(rg._number(cap))
        original=_num(row[6])
        _need(0<=original<=limit and original<=rg.MAX_FROM_PCT,_RATE)
        if key==zone.casefold():
            maximum=min(garden*rg.LOADING,imperv*rg.MAX_FROM_PCT/100)
            info=dict(zone=zone_info['id'],area_m2=area,garden_m2=garden,impervious_m2=imperv,
                      original_pct=original,max_pct=limit,units=count,route=route,route_pct=0.,
                      outlet=subs[key][2],flow_units=flow,imperv_pct=pct,nonlid_m2=area-garden,
                      loading=rg.LOADING,max_m2=maximum,
                      equivalent_m2=maximum if original==limit else min(maximum,imperv*original/100))
            result=info,offset,cap
    _need(result is not None,'该分区没有自动布置的 FL_RG / No automatic FL_RG deployment in this catchment')
    return result


def _profile(inp,zone):
    try:
        return _find(inp,zone)
    except (IndexError,TypeError,KeyError,AttributeError,ArithmeticError,UnicodeError):
        raise ValueError(_INVALID) from None


def inspect(inp:str, zone:str) -> dict:
    """Return metric area and the connected-share limit of the selected deployment."""
    return _profile(inp,zone)[0]


def change(inp:str, zone:str, pct:float) -> str:
    """Return a copy, changing only the FromImp token of the named FL_RG row."""
    info,(start,end),unrounded=_profile(inp,zone)
    _need(type(pct) in (float,int) and 0<=pct<=rg.MAX_FROM_PCT and math.isfinite(pct),_RATE)
    # The source plan may keep the full-precision ratio while the INP has .15g.
    if pct==unrounded:
        pct=info['max_pct']
    _need(pct<=info['max_pct'] and (not pct or pct>=1.e-100),_RATE)
    if pct==info['original_pct']:
        return inp
    token=rg._number(pct) if pct else '0'
    _need(float(token)<=info['max_pct'],_RATE)
    return inp[:start]+token+inp[end:]
