"""Generate comparable SWMM 5.1 RG screening alternatives from an INP string.

inspect -> generate -> apply are pure operations. There is no file IO, design
approval, costing, coordinate placement or implicit solver invocation here.
Inputs and budget caps are in m² independent of the INP's FLOW_UNITS.
"""
from __future__ import annotations
import hashlib
import json
import math
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_FLOOR

import scenario
from projdeps import scan_dependencies

__all__ = ['inspect','generate','apply']
SCHEMA = 'Flowline.storm-plan/1'
CONTROL = 'FL_RG'
SI = ('LPS','CMS','MLD')
US = ('CFS','GPM','MGD')
ACRE = 4046.8564224
FT2 = .09290304
INCH = 25.4
MAX_SHARE = .05
MAX_UNIT_M2 = 150.
MAX_FROM_PCT = 60.
LOADING = 10.
TOKEN = re.compile(r'"[^"]*"|[^;\s"]+|;.*')
NUMBER = re.compile(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?')
ALIAS = {'SUBAREA':'SUBAREAS','LID_CONTROL':'LID_CONTROLS'}
STRATEGIES = ('distributed','peak','volume','capacity','cluster','west','east','south',
              'north','outlet','small')


def _need(ok,zh,en):
    if not ok:
        raise ValueError(zh+' / '+en)


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _num(x,*,text=False):
    if text:
        _need(isinstance(x,str) and NUMBER.fullmatch(x),'INP 参数不是有效数字','Invalid number in INP')
        x = float(x)
    _need(type(x) in (int,float) and abs(x)<=1.e15 and math.isfinite(x),
          '需要有限数值','Expected a finite number')
    return float(x)


def _cents(value):
    # Use decimal floor for a strict, portable area budget, including US INPs.
    return int((Decimal(str(value))*100).to_integral_value(rounding=ROUND_FLOOR))


def _cap(value):
    _need(type(value) in (float,int,str,Decimal) and len(str(value))<=80 and NUMBER.fullmatch(str(value).strip()),
          '面积上限必须是数值','Area limits must be numeric')
    try:
        q=Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError('面积上限无效 / Invalid area limit') from None
    _need(0<=q<=Decimal('1e15') and (not q or q.adjusted()>=-50),
          '请核查面积上限，不能为负','Check area limits. Negative values are not allowed')
    x=float(q)
    return math.nextafter(x,0.) if Decimal(str(x))>q else x


def _records(inp):
    _need(isinstance(inp,str) and inp.strip() and '\x00' not in inp,
          '请提供有效的工程文本','Provide a non-empty INP')
    section=''
    rows=defaultdict(list)
    for line in inp.lstrip('\ufeff').splitlines():
        raw=line.strip()
        if not raw or raw.startswith(';'):
            continue
        if raw.startswith('['):
            tag=re.fullmatch(r'\[\s*([^\]]+?)\s*\]\s*(?:;.*)?',raw)
            _need(tag,'分段名不完整','Malformed section header')
            name=tag[1].strip().upper()
            section=ALIAS.get(name,name)
            _need(not section.startswith(('SUBCATCH','OPTION')) or section in ('SUBCATCHMENTS','OPTIONS'),
                  '请使用标准的汇水区及选项段名','Use standard SUBCATCHMENTS and OPTIONS headers')
            # A prefix like [LID_CONT] can be recognized by a legacy engine.
            _need(not section.startswith('LID') or section in ('LID_CONTROLS','LID_USAGE'),
                  '请先核查已有 LID 段','Review the existing LID sections first')
            continue
        if section not in ('OPTIONS','SUBCATCHMENTS','SUBAREAS','LID_USAGE','LID_CONTROLS',
                           'MAP','POLYGONS','RAINGAGES','TIMESERIES'):
            continue
        fields=[]
        for token in TOKEN.findall(raw):
            if token.startswith(';'):
                break
            fields.append(token if section=='SUBCATCHMENTS' and not fields else token.strip('"'))
        if fields:
            rows[section].append(fields)
    return rows


def _policy(flow):
    return dict(
        purpose='screening', basis='examples/RainGarden.inp',
        area_policy='proportional_mixed_cover', unchanged=['subcatchment_area','imperv_pct_nonlid',
          'catchment_width','rainfall','infiltration','network','time_options'],
        maximum_share_pct=100*MAX_SHARE,maximum_unit_m2=MAX_UNIT_M2,increment_m2=.01,
        treatment_area_ratio=LOADING,maximum_from_imperv_pct=MAX_FROM_PCT,
        control=CONTROL,type='RG',initial_saturation_pct=0.,overflow_to_pervious=False,
        surface=dict(storage_mm=150.,veg_frac=.1,roughness=0.,slope_pct=0.,side_slope=0.),
        soil=dict(thickness_mm=500.,porosity=.45,field_capacity=.25,wilting_point=.1,
                  ksat_mm_h=15.,kcoeff=10.,suction_mm=90.),
        units=dict(area='m²',land='ha' if flow in SI else 'ac',
                   deployment='m²' if flow in SI else 'ft²',width='m' if flow in SI else 'ft',
                   depth='mm' if flow in SI else 'in',conductivity='mm/h' if flow in SI else 'in/h'),
        notes=[
            dict(zh='示例仅用于方案筛选。实施前核查土壤、地下水位、汇流连接及退界，明确排除屋面、禁建区和不允许下渗的地块。',
                 en='Screening assumptions only. Check soil, groundwater, routing and setbacks. Exclude roofs, restricted land and areas unsuitable for infiltration.'),
            dict(zh='假设按原地表比例占地。非设施区不透水率及汇水区宽度不变，设施占地与等效不透水面积减少量分列。',
                 en='The footprint replaces mixed cover proportionally. Non-LID impervious percentage and catchment width stay fixed. Footprint and equivalent impervious area removed are separate.'),
            dict(zh='每区占地暂限 5%，单元不超过 150 m²。假设接入的不透水面积为占地的 10 倍，最多接入剩余不透水面径流的 60%。请现场核实。',
                 en='Screening caps are 5% of each zone and 150 m² per unit. Assumed tributary impervious area is 10 times the footprint, limited to 60% of remaining impervious runoff. Verify actual connections.'),
            dict(zh='沿用示例蓄水深度、植被体积分数和土层，初始饱和度 0% 对应萎蔫点。采用越堰溢流，表层糙率、坡度与出口宽参数均置 0，溢流排至原出口。无独立排水管或蓄水层。',
                 en='Example ponding depth, vegetation fraction and soil. Initial 0% saturation means wilting point. For berm overflow set surface roughness, slope and outlet width to zero. Overflow reaches the existing outlet. No underdrain or storage layer.')])


def _inputs(inp,protected,caps_m2):
    records=_records(inp)
    _need(not records['LID_CONTROLS'] and not records['LID_USAGE'],
          '工程已有 LID 定义或部署。请使用未布置设施的基准工程，避免重复占地或接入径流',
          'Existing LID controls or usage. Select a baseline without LIDs to avoid double counting land or runon')
    _need(not any(item['mode']=='read' and item['kind']!='BACKDROP' for item in scan_dependencies(inp)),
          '请先把降雨等外部输入写入工程','Embed external rainfall and other inputs first')
    _need(0<len(records['SUBCATCHMENTS'])<=5000,
          '自动选区支持 1 至 5000 个汇水区','Screening supports 1 to 5000 subcatchments')
    rain=scenario._rain_definitions(records)
    options=[row for row in records['OPTIONS'] if row[0].upper()=='FLOW_UNITS']
    _need(len(options)<=1 and (not options or len(options[0])==2),
          'FLOW_UNITS 缺值或重复','Missing or duplicate FLOW_UNITS value')
    flow=options[0][1].upper() if options else 'CFS'
    _need(flow in SI+US,'不支持的 SWMM 流量单位','Unsupported SWMM flow units')
    areas={}
    index={}
    for row in records['SUBCATCHMENTS']:
        _need(len(row)>=8,'汇水区参数不完整','Incomplete subcatchment record')
        key=row[0]
        signature,external=rain.get(row[1].casefold(),(None,True))
        _need(signature and not external,'请核查分区对应的内置降雨序列',
              'Check the internal rain series for each subcatchment')
        _need(key and len(key.encode('utf8'))<=31 and not re.search(r'[\s;"\[\]\x00-\x1f]',key),
              '分区编号过长或含歧义字符','Ambiguous or overly long subcatchment ID')
        _need(key.casefold() not in index,'汇水区编号重复','Duplicate subcatchment ID')
        _need(_num(row[3],text=True)>0,'汇水面积必须为正','Subcatchment area must be positive')
        area=float(Decimal(row[3])*(Decimal('10000') if flow in SI else Decimal(str(ACRE))))
        pct=_num(row[4],text=True)
        _need(0<area<=1.e12 and 0<=pct<=100 and all(_num(v,text=True)>=0 for v in row[5:8]),
              '请核查汇水面积和不透水率','Check subcatchment area and imperviousness')
        areas[key]=(area,pct)
        index[key.casefold()]=key
    _need(areas,'未找到汇水区','No subcatchments found')
    def canonical(name):
        _need(isinstance(name,str) and name.strip().casefold() in index,
              '禁区或上限中的分区编号不存在','Unknown protected or capped subcatchment')
        return index[name.strip().casefold()]
    _need(isinstance(protected,(list,tuple,set,frozenset)),
          '请按分区编号列表设置禁区','Expected an ID list for protected zones')
    locked={canonical(q) for q in protected}
    _need(len(locked)==len(protected),'禁区编号重复','Duplicate protected subcatchment')
    policy={} if caps_m2 is None else caps_m2
    _need(isinstance(policy,dict),'面积上限应按分区设置','Use a catchment-to-area mapping for caps')
    caps={}
    for key,cap in policy.items():
        name=canonical(key)
        qty=_cap(cap)
        _need(name not in caps and qty>=0,'面积上限重复或为负','Duplicate or negative area cap')
        caps[name]=qty
    bypass=set()
    for row in records['SUBAREAS']:
        if len(row)>6 and row[6].upper().startswith(('PERV','IMPERV')):
            # Existing intra-subcatchment diversion changes what is physically
            # available for the FromImp inlet. Do not invent that connection.
            diverted=_num(row[7],text=True) if len(row)>7 else 100.
            _need(0<=diverted<=100,'分区内转流比例超限','Internal diversion must be in 0–100%')
            if diverted>0:
                bypass.add(canonical(row[0]))
    return flow,areas,caps,locked,bypass,not options


def inspect(inp,protected=(),*,caps_m2=None):
    """Inspect model area and eligibility. No polygon or map-unit inference."""
    flow,areas,caps,locked,bypass,default=_inputs(inp,protected,caps_m2)
    zones=[]
    for key,(area,pct) in areas.items():
        reason=('protected' if key in locked else 'internal_routing' if key in bypass else
                'no_impervious' if pct==0 else 'area_cap' if caps.get(key)==0 else '')
        cap=_cents(min(Decimal(str(area))*Decimal(str(MAX_SHARE)),Decimal(str(caps.get(key,area)))))
        if not reason and cap<1:
            reason='small_area'
        zones.append(dict(id=key,model_m2=area,lid_m2=0.,nonlid_m2=area,before=pct,
                          impervious_m2=area*pct/100,available_m2=0. if reason else cap/100,
                          protected=key in locked,excluded=reason))
    total=math.fsum(q['model_m2'] for q in zones)
    digest=_sha(inp)
    return dict(source=digest[:10],source_sha256=digest,flow=flow,default_cfs=default,
                area_m2=total,nonlid_m2=total,lid_m2=0.,impervious_m2=math.fsum(q['impervious_m2'] for q in zones),
                eligible_m2=sum(_cents(q['available_m2'])for q in zones)/100,
                protected=sorted(locked),caps_m2=dict(sorted(caps.items())),
                zones=zones,assumptions=_policy(flow))


def _quantities(row,cents):
    area=cents/100
    sub=row['model_m2']
    _need(0<area<=row['available_m2'] and not row['protected'] and row['before']>0,
          '设施占地超出分区上限','Footprint exceeds available area')
    remaining=sub-area
    imp=remaining*row['before']/100
    count=max(1,math.ceil(area/MAX_UNIT_M2))
    _need(imp>0,'无法计算有效的不透水面积','Unable to resolve the impervious area')
    fraction=min(MAX_FROM_PCT,100*LOADING*area/imp)
    _need(0<area<=row['available_m2'] and count<=2147483647 and 0<fraction<=100,
          '设施占地或接入比例越界','Footprint or treated runoff fraction exceeds constraints')
    return dict(row,after=row['before'],reduction_pp=0.,
                area_m2=area,coverage_pct=100*area/sub,removed_m2=area*row['before']/100,
                lid_after_m2=area,nonlid_after_m2=remaining,impervious_after_m2=imp,
                units=count,unit_area_m2=area/count,width_m=0.,initial_saturation_pct=0.,
                from_imperv_pct=fraction,treated_impervious_m2=imp*fraction/100,to_pervious=0)


def _number(n):
    return format(float(n),'.15g')


def _text(inp,flow,rows):
    depth,area=(1.,1.) if flow in SI else (INCH,FT2)
    rg=_policy(flow)
    surface,soil=rg['surface'],rg['soil']
    fields=[surface['storage_mm']/depth,surface['veg_frac'],surface['roughness'],
            surface['slope_pct'],surface['side_slope']]
    soilfields=[soil['thickness_mm']/depth,soil['porosity'],soil['field_capacity'],
                soil['wilting_point'],soil['ksat_mm_h']/depth,soil['kcoeff'],soil['suction_mm']/depth]
    newlines=[
        '; Flowline RG screening only. Check site feasibility, soil and inflow routing.',
        '; Replaces mixed cover proportionally. Existing non-LID impervious percent and width unchanged.',
        '[LID_CONTROLS]',CONTROL+' RG',CONTROL+' SURFACE '+' '.join(map(_number,fields)),
        CONTROL+' SOIL '+' '.join(map(_number,soilfields)),'',
        '[LID_USAGE]','; Subcatchment RG Units Area Width InitSat FromImp ToPerv']
    for q in rows:
        newlines.append(' '.join([q['id'],CONTROL,str(q['units']),_number(q['unit_area_m2']/area),
                                  '0','0',_number(q['from_imperv_pct']),'0']))
    match=re.search(r'\r\n|\r|\n',inp)
    sep=match[0] if match else '\n'
    return inp+('' if inp.endswith(('\n','\r')) else sep)+sep+sep.join(newlines)+sep


def _profiles(model,records,baseline):
    eligible=[row for row in model['zones'] if row['available_m2']>0]
    subs={q[0]:q for q in records['SUBCATCHMENTS']}
    if baseline is not None:
        try:
            rain=scenario._rain_definitions(records)
            if (baseline['schema']!='Flowline.scenario/1' or baseline['ok'] is not True or
                baseline['source']!=model['source'] or baseline['flow']!=model['flow'] or
                baseline['sub'].keys()!=subs.keys()):
                raise ValueError
            for row in model['zones']:
                saved=baseline['sub'][row['id']]
                if (saved['imperv_pct']!=row['before'] or saved['outlet']!=subs[row['id']][2] or
                    saved['rain_input']!=rain[subs[row['id']][1].casefold()][0] or
                    not math.isclose(saved['area_ha']*10000,row['model_m2'],rel_tol=1e-10,abs_tol=1e-7)):
                    raise ValueError
            if (not baseline['report']['rain_mm'] or not any(baseline['curves']['rain_mm_h'])):
                return
        except (ValueError,KeyError,AttributeError,TypeError,IndexError,OverflowError):
            raise ValueError('基准结果与工程不符 / Baseline results do not match the input') from None
    if not eligible:
        return
    def ordered(fn):
        return sorted(eligible,key=lambda s:(fn(s),s['id'].casefold()))
    yield 'distributed',eligible
    if baseline is not None:
        for name,key in (('peak','peak'),('volume','volume_m3')):
            local={s['id']:baseline['sub'][s['id']].get(key) for s in eligible}
            if all(type(q) in (int,float) and math.isfinite(q) and q>=0 for q in local.values()):
                yield name,ordered(lambda s:-local[s['id']]/s['model_m2'])
    biggest=ordered(lambda s:-s['available_m2'])
    yield 'capacity',biggest
    # Only use map geometry to order alternatives. It never sets the budget.
    if any(len(q)==2 and q[0].upper()=='UNITS' and q[1].upper() in ('METERS','FEET')
           for q in records['MAP']):
        polys=defaultdict(set)
        try:
            for q in records['POLYGONS']:
                if q[0] in subs:
                    polys[q[0]].add((_num(q[1],text=True),_num(q[2],text=True)))
        except (ValueError,IndexError):
            polys.clear()
        if all(len(polys[s['id']])>=3 for s in eligible):
            centres={k:tuple(math.fsum(x)/len(x) for x in zip(*p)) for k,p in polys.items()}
            anchor=centres[biggest[0]['id']]
            yield 'cluster',ordered(lambda s:math.dist(anchor,centres[s['id']]))
            for name,axis,sign in (('west',0,1),('east',0,-1),('south',1,1),('north',1,-1)):
                yield name,ordered(lambda s:sign*centres[s['id']][axis])
    yield 'outlet',ordered(lambda s:(subs[s['id']][2].casefold(),-s['available_m2']))
    yield 'small',ordered(lambda s:s['available_m2'])


def _allocate(seq,amount,distributed):
    caps={q['id']:_cents(q['available_m2']) for q in seq}
    changes={}
    if distributed:
        # Largest remainder method, in 0.01 m² steps. Never round up a cap.
        total=sum(caps.values())
        tails=[]
        for key,cap in caps.items():
            changes[key],remainder=divmod(amount*cap,total)
            tails.append((-remainder,key))
        for _,key in sorted(tails)[:amount-sum(changes.values())]:
            changes[key]+=1
    else:
        for key,cap in caps.items():
            changes[key]=min(amount,cap)
            amount-=changes[key]
            if not amount:
                break
    return {k:v for k,v in changes.items() if v}


def _canonical(value):
    # Native JS drops the '.0' on integer-valued numbers on its JSON round trip.
    def normalize(q):
        if isinstance(q,dict):
            return {k:normalize(v) for k,v in q.items()}
        if isinstance(q,list):
            return [normalize(v) for v in q]
        if type(q) is float and q.is_integer():
            return int(q)
        return q
    return json.dumps(normalize(value),ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def _build(inp,model,budget,strategy,changes):
    total=sum(changes.values())
    _need(strategy in STRATEGIES and 0<total<=_cents(budget),
          '策略、面积或预算不符','Invalid strategy, footprint or budget')
    rows=[_quantities(s,changes[s['id']]) for s in model['zones'] if s['id'] in changes]
    _need(len(rows)==len(changes),'找不到目标分区','Unknown zone')
    text=_text(inp,model['flow'],rows)
    digest=_sha(text)
    plan=dict(schema=SCHEMA,kind='rg',id=digest[:16],source=model['source'],
              source_sha256=model['source_sha256'],input_sha256=digest,flow=model['flow'],
              strategy=strategy,budget_m2=budget,area_m2=total/100,
              removed_m2=math.fsum(s['removed_m2'] for s in rows),
              units=sum(s['units'] for s in rows),protected=list(model['protected']),
              caps_m2=dict(model['caps_m2']),rows=rows,assumptions=_policy(model['flow']))
    plan['plan_sha256']=_sha(_canonical(plan))
    return text,plan


def generate(inp,budget_m2,protected=(),*,baseline=None,limit=18,caps_m2=None):
    """Produce distinct RG footprints, not rankings or runoff predictions.

    Optional baseline is a scenario.snapshot for this exact INP. All input and
    output area constraints are m². One RG deployment per selected subcatchment.
    """
    _need(type(limit) is int and 1<=limit<=96,'候选数量应为 1 至 96','Use a limit between 1 and 96')
    budget=_cap(budget_m2)
    model=inspect(inp,protected,caps_m2=caps_m2)
    capacity=sum(_cents(s['available_m2']) for s in model['zones'])
    maximum=min(_cents(budget),capacity)
    if maximum<1:
        return []
    profiles=list(_profiles(model,_records(inp),baseline))
    seeds=[(100,0),(100,1),(50,0),(100,2),(25,1)]
    schedule=seeds+[(pct,j) for pct in (100,50,25,75,10,90,33,67) for j in range(len(profiles))]
    seen=set()
    plans=[]
    for pct,j in dict.fromkeys(schedule):
        goal=maximum*pct//100
        if not goal or j>=len(profiles):
            continue
        strategy,seq=profiles[j]
        changes=_allocate(seq,goal,strategy=='distributed')
        key=tuple(sorted(changes.items()))
        if key in seen:
            continue
        seen.add(key)
        _,plan=_build(inp,model,budget,strategy,changes)
        plans.append(plan)
        if len(plans)>=limit:
            break
    return plans


def apply(inp,plan):
    """Verify source, exclusions, budget, fields and output hash, then return a new INP string."""
    try:
        if (plan['schema']!=SCHEMA or plan['kind']!='rg' or plan['source_sha256']!=_sha(inp)):
            raise ValueError
        model=inspect(inp,plan['protected'],caps_m2=plan['caps_m2'])
        changes={q['id']:_cents(_num(q['area_m2'])) for q in plan['rows']}
        text,rebuilt=_build(inp,model,_cap(plan['budget_m2']),plan['strategy'],changes)
        if _canonical(rebuilt)!=_canonical(plan):
            raise ValueError
        return text
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,ArithmeticError):
        raise ValueError('候选与工程或约束不符，请重新生成 / Plan, source or constraints changed. Generate again') from None

