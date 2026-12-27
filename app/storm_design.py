"""Deterministic catchment de-sealing alternatives, not predictions.

Only SUBCATCHMENTS field 5 is editable here. The caller runs each unique
INP with its verified solver, then supplies scenario.snapshot results.
No I/O, executable launch, simulation, optimization claim or model mutation.
"""
from collections import defaultdict
from decimal import Decimal, InvalidOperation, localcontext, ROUND_CEILING
import hashlib
import json
import math
import re

import scenario
from projdeps import scan_dependencies

__all__=['inspect','generate','apply','assess','select']

_STEP=Decimal('.000001')
_ZERO=Decimal(0)
_FT2=Decimal('0.09290304')
_AREA={'ha':Decimal(10000),'ac':Decimal(43560)*_FT2}
_PATTERN=re.compile(r'"[^"\r\n]*"|[^\s;"]+|;[^\r\n]*')
_DATA='汇水区、降雨、设施面积或单位无效 / Check catchments, rainfall, LID footprints and units'
_LIMIT='请核对禁改区编号与面积上限 / Check protected IDs and area limits'
_MATCH='方案与原模型或改造约束不一致 / The plan does not match its input or constraints'
_METRIC='结果缺失或口径不符，请以相同设置重新模拟并输出全部汇水区 / Inconsistent results. Rerun with identical settings and report all catchments'
_PAIR='比较条件不同，请核对工程、降雨、时段、单位及管网 / Check projects, rainfall, periods, units and drainage'
_BALANCE='径流水量平衡误差超过 5%，请先核实模型 / Runoff balance error exceeds 5%. Check the model first'
_PLAN='Flowline.storm-plan/1'
_SCORE='Flowline.storm-assessment/1'
_STRATEGIES={'distributed','peak','volume','capacity','west','east','south','north','cluster','outlet','small'}
_ERRORS=(KeyError,TypeError,AttributeError,IndexError,ArithmeticError,InvalidOperation)


def _need(ok,why=_DATA):
    if not ok:raise ValueError(why)


def _hash(text):
    return hashlib.sha256(text.encode('utf8')).hexdigest()


def _canonical(obj):
    # WebView2 may round-trip e.g. 25.0 as 25. Keep booleans distinct.
    def numbers(x):
        if type(x)is float and x.is_integer() and abs(x)<2**53:return int(x)
        if type(x)is list:return [numbers(v)for v in x]
        if type(x)is dict:return {k:numbers(v) for k,v in x.items()}
        return x
    return json.dumps(numbers(obj),sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def _dec(v,why=_DATA):
    try:
        _need(type(v) in (int,float,str,Decimal),why)
        text=str(v).strip()
        _need(0<len(text)<=80 and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?',text),why)
        d=Decimal(text)
        _need(d.is_finite() and (not d or -50<=d.adjusted()<=16),why)
        return d if d else _ZERO
    except (ValueError,OverflowError,InvalidOperation):
        raise ValueError(why) from None


def _cap(value):
    d=_dec(value,_LIMIT)
    _need(0<=d<=Decimal('1e16'),_LIMIT)
    # Area limits cross the JSON/API boundary as numbers. Never round up
    # a requested decimal budget to the next representable float.
    x=float(d)
    if Decimal(str(x))>d:x=math.nextafter(x,0.)
    return Decimal(str(x))


def _parse(inp,protected,caps):
    _need(type(inp)is str and inp.strip())
    _need(not any(item['mode']=='read' and item['kind']!='BACKDROP' for item in scan_dependencies(inp)),
          '外部输入无法由模型文字固定，请先将降雨等输入放入工程 / Embed external rainfall and inputs before designing')
    rows=scenario._sections(inp)
    units=[r[1].upper() for r in rows['OPTIONS'] if len(r)>=2 and r[0].upper()=='FLOW_UNITS']
    _need(len(units)<=1)
    flow=units[0] if units else 'CFS'
    _need(flow in ('LPS','CMS','MLD','CFS','GPM','MGD'))
    si=flow in ('LPS','CMS','MLD')
    factor=_AREA['ha' if si else 'ac']
    _need(0<len(rows['SUBCATCHMENTS'])<=5000 and rows['RAINGAGES'])
    rain=scenario._rain_definitions(rows)
    idx={}; subs={}
    for row in rows['SUBCATCHMENTS']:
        _need(len(row)>=7 and row[0] and row[0].casefold() not in idx)
        key=row[0];idx[key.casefold()]=key
        signature,external=rain.get(row[1].casefold(),(None,True))
        _need(signature and not external)
        gross=_dec(row[3])*factor
        before=_dec(row[4])
        _need(0<gross<Decimal('1e14') and 0<=before<=100 and _dec(row[6])>=0)
        subs[key]=dict(id=key,gross=gross,before=before,lid=_ZERO,outlet=row[2],rain=signature)
    def resolve(k):
        _need(isinstance(k,str) and k.casefold() in idx,_LIMIT)
        return idx[k.casefold()]
    _need(isinstance(protected,(list,tuple,set,frozenset)),_LIMIT)
    locked={resolve(k)for k in protected}
    _need(len(locked)==len(protected),_LIMIT)
    caps={} if caps is None else caps
    _need(isinstance(caps,dict),_LIMIT)
    bounds={resolve(k):_cap(v) for k,v in caps.items()}
    _need(len(bounds)==len(caps),_LIMIT)
    for r in rows['LID_USAGE']:
        _need(len(r)>=4 and r[0].casefold() in idx)
        k=idx[r[0].casefold()]
        n,m2=_dec(r[2]),_dec(r[3])
        _need(n>=0 and n==n.to_integral_value() and m2>=0)
        subs[k]['lid']+=n*m2*(1 if si else _FT2)
    # Locate only the editable numeric spans. Keep BOM, original line endings,
    # blank lines, quoted IDs, comments and all other bytes intact.
    section='';pos=0
    for line in inp.splitlines(keepends=True):
        stripped=line.lstrip('\ufeff').strip()
        if stripped.startswith('['):section=stripped[1:].partition(']')[0].strip().upper()
        elif section=='SUBCATCHMENTS' and stripped and not stripped.startswith(';'):
            tokens=[]
            for match in _PATTERN.finditer(line):
                if match[0].startswith(';'):break
                tokens.append(match)
            _need(len(tokens)>=7)
            k=tokens[0][0].strip('"')
            _need(k in subs and 'span' not in subs[k] and _dec(tokens[4][0])==subs[k]['before'])
            subs[k]['span']=(pos+tokens[4].start(),pos+tokens[4].end())
        pos+=len(line)
    coords=defaultdict(list)
    for row in rows['POLYGONS']:
        if len(row)>=3 and row[0].casefold() in idx:
            coords[idx[row[0].casefold()]].append((float(_dec(row[1])),float(_dec(row[2]))))
    for k,s in subs.items():
        _need('span' in s and s['lid']<=s['gross']+Decimal('.00001'))
        net=max(_ZERO,s['gross']-s['lid'])
        hard=net*s['before']/100
        room=_ZERO if k in locked else min(hard,bounds.get(k,hard))
        pts=coords[k]
        if len(pts)>1 and pts[0]==pts[-1]:pts=pts[:-1]
        centre=tuple(math.fsum(a)/len(a) for a in zip(*pts)) if len(set(pts))>=3 else None
        s.update(net=net,hard=hard,available=room,locked=k in locked,xy=centre)
    return dict(subs=subs,flow=flow,digest=_hash(inp),protected=sorted(locked),map_unit=next(
        (r[1].upper() for r in rows['MAP'] if len(r)>=2 and r[0].upper()=='UNITS'),'NONE'),
        caps_m2={k:float(v)for k,v in sorted(bounds.items())})


def _details(s):
    return dict(id=s['id'],model_m2=float(s['gross']),lid_m2=float(s['lid']),
                nonlid_m2=float(s['net']),before=float(s['before']),impervious_m2=float(s['hard']),
                available_m2=float(s['available']),protected=s['locked'])


def inspect(inp,protected=(),*,caps_m2=None):
    """Capacity from simulated non-LID impervious land, not mapped paving."""
    model=_parse(inp,protected,caps_m2)
    rows=[_details(s) for s in model['subs'].values()]
    total=lambda k:math.fsum(s[k] for s in rows)
    return dict(source=model['digest'][:10],source_sha256=model['digest'],flow=model['flow'],
                area_m2=total('model_m2'),nonlid_m2=total('nonlid_m2'),lid_m2=total('lid_m2'),
                impervious_m2=total('impervious_m2'),eligible_m2=total('available_m2'),
                protected=model['protected'],caps_m2=model['caps_m2'],zones=rows)


def _check_source(snapshot,model):
    _need(snapshot.get('schema')=='Flowline.scenario/1' and snapshot.get('ok') is True and
          snapshot['source']==model['digest'][:10] and snapshot['flow']==model['flow'] and
          snapshot['sub'].keys()==model['subs'].keys(),_PAIR)
    for k,s in model['subs'].items():
        r=snapshot['sub'][k]
        _need(r['imperv_pct']==float(s['before']) and math.isclose(r['area_ha']*10000,float(s['gross']),rel_tol=1e-10,abs_tol=1e-7)
              and r['outlet']==s['outlet'] and r['rain_input']==s['rain'],_PAIR)


def _profiles(model,baseline):
    eligible=[s for s in model['subs'].values() if s['available']>0]
    def order(fn):return sorted(eligible,key=lambda s:(fn(s),s['id'].casefold()))
    biggest=order(lambda s:-s['available'])
    candidates=[('distributed',eligible)]
    if baseline is not None:
        def per_area(s,key):
            r=baseline['sub'][s['id']]
            return -r[key]/float(s['gross'])
        for name,metric in [('peak','peak'),('volume','volume_m3')]:
            if all(_valid(baseline['sub'][s['id']][metric]) for s in eligible):
                candidates.append((name,order(lambda s:per_area(s,metric))))
    candidates.append(('capacity',biggest))
    if model['map_unit'] in ('METERS','FEET') and all(s['xy'] for s in eligible):
        # Geometry only orders proposals. It never substitutes for model area.
        centre=biggest[0]['xy']
        candidates.append(('cluster',order(lambda s:math.dist(centre,s['xy']))))
        for name,j,sign in [('west',0,1),('east',0,-1),('south',1,1),('north',1,-1)]:
            candidates.append((name,order(lambda s:sign*s['xy'][j])))
    candidates.extend([('outlet',order(lambda s:(s['outlet'].casefold(),-s['available']))),
                       ('small',order(lambda s:s['available']))])
    seen=set()
    for code,seq in candidates:
        key=(code=='distributed',tuple(s['id']for s in seq))
        if key not in seen:
            seen.add(key)
            yield code,seq


def _allocate(seq,goal,available,distributed):
    remaining=goal
    changes={}
    for s in seq:
        if remaining<=0:break
        ask=min(remaining,s['available'])
        last=not distributed and ask==remaining
        if distributed:ask=min(ask,goal*s['available']/available)
        rate=max(_ZERO,s['before']-100*ask/s['net']).quantize(_STEP,rounding=ROUND_CEILING)
        # Re-read the exact model percentage the CLI will receive. Round
        # upwards so a tiny remainder never increases allocated works.
        decrease=(s['before']-rate)*s['net']/100
        if decrease>ask:
            rate+=_STEP
            decrease=(s['before']-rate)*s['net']/100
        if decrease<=0:
            if last:break
            continue
        changes[s['id']]=rate
        remaining-=decrease
        # Do not add a separate intervention for a rounding remainder.
        if last:break
    return changes


def _render(inp,model,budget,strategy,changes):
    _need(strategy in _STRATEGIES and changes,_MATCH)
    edits=[];rows=[];total=_ZERO
    for key,s in model['subs'].items():
        if key not in changes:continue
        rate=changes[key]
        _need(0<=rate<s['before'] and rate==rate.quantize(_STEP),_MATCH)
        amount=(s['before']-rate)*s['net']/100
        _need(0<amount<=s['available'] and not s['locked'],_MATCH)
        total+=amount
        rows.append(dict(_details(s),after=float(rate),area_m2=float(amount),removed_m2=float(amount),
                         reduction_pp=float(s['before']-rate),coverage_pct=float(amount*100/s['gross']),
                         converted_pct=float(amount*100/s['hard'])))
        edits.append((*s['span'],format(rate,'f').rstrip('0').rstrip('.') if rate else '0'))
    _need(len(rows)==len(changes) and 0<total<=budget,_MATCH)
    parts=[];start=0
    for lo,hi,value in sorted(edits):
        parts.extend((inp[start:lo],value));start=hi
    text=''.join(parts)+inp[start:]
    digest=_hash(text)
    result=dict(schema=_PLAN,kind='deseal',id=digest[:16],source=model['digest'][:10],
                source_sha256=model['digest'],input_sha256=digest,flow=model['flow'],
                strategy=strategy,budget_m2=float(budget),area_m2=float(total),removed_m2=float(total),
                protected=model['protected'][:],caps_m2=dict(model['caps_m2']),rows=rows)
    result['plan_sha256']=_hash(_canonical(result))
    return text,result


def generate(inp,budget_m2,protected=(),*,baseline=None,limit=18,caps_m2=None):
    """Generate distinct feasible INPs at multiple budget levels. No simulated claims.

    'peak' and 'volume' rank local saved-sample values per gross area only
    for search. Final selection always uses system SWMM results.
    """
    _need(type(limit)is int and 1<=limit<=96,_LIMIT)
    budget=_cap(budget_m2)
    with localcontext() as ctx:
        ctx.prec=48
        model=_parse(inp,protected,caps_m2)
        if baseline is not None:
            _check_source(baseline,model)
            metrics=_summary(baseline)
            if not metrics['rain_mm'] or not metrics['saved_rain']:return []
        available=sum((s['available'] for s in model['subs'].values()),_ZERO)
        if not budget or not available:return []
        patterns=list(_profiles(model,baseline))
        seen=set();plans=[]
        seeds=[(100,0),(100,1),(50,0),(100,2),(25,1)]
        schedule=seeds+[(p,j)for p in (100,50,25,75,10,90,33,67)for j in range(len(patterns))]
        for pct,j in dict.fromkeys(schedule):
            if j>=len(patterns):continue
            strategy,seq=patterns[j]
            goal=min(budget,available)*pct/100
            changes=_allocate(seq,goal,available,strategy=='distributed')
            key=tuple(sorted(changes.items()))
            if not changes or key in seen:continue
            seen.add(key)
            _,plan=_render(inp,model,budget,strategy,changes)
            plans.append(plan)
            if len(plans)==limit:return plans
        return plans


def apply(inp,plan):
    """Check the exact original text and reproduce the candidate. No in-place edits."""
    try:
        with localcontext() as ctx:
            ctx.prec=48
            _need(plan['schema']==_PLAN and plan['kind']=='deseal' and plan['source_sha256']==_hash(inp),_MATCH)
            model=_parse(inp,plan['protected'],plan['caps_m2'])
            changes={r['id']:_dec(r['after'],_MATCH).quantize(_STEP) for r in plan['rows']}
            text,rebuilt=_render(inp,model,_cap(plan['budget_m2']),plan['strategy'],changes)
            _need(_canonical(rebuilt)==_canonical(plan),_MATCH)
            return text
    except _ERRORS:raise ValueError(_MATCH) from None


def _valid(v):
    return type(v) in (float,int) and math.isfinite(v) and v>=0


def _summary(s):
    _need(s.get('schema')=='Flowline.scenario/1' and s['ok'] is True and
          s['flow'] in scenario._TO_CMS and isinstance(s['source'],str),_METRIC)
    q=s['curves']['runoff'];rain=s['curves']['rain_mm_h']
    t=s['timing'];r=s['report']
    _need(type(t['step_s'])is int and t['step_s']>0 and len(q)==len(rain)==t['n']>=2 and
          all(_valid(v) for v in q) and all(_valid(v) for v in rain) and
          _valid(r['volume_m3']) and _valid(r['rain_mm']) and
          type(r['continuity_pct']) in (float,int) and math.isfinite(r['continuity_pct']),_METRIC)
    _need(abs(r['continuity_pct'])<=5,_BALANCE)
    actual=scenario._metrics(q,t['step_s'],scenario._TO_CMS[s['flow']],t['first'])
    _need(s['system']['runoff']==actual and _valid(actual['volume_m3']),_METRIC)
    _need(not {'rain_external','rpt_error','rpt_rain_missing'} & {v['code']for v in s['issues']},_PAIR)
    # SWMM 5.1.010 RPT prints 0.001 hectare-m or 0.001 acre-feet.
    quantum=10. if s['flow'] in ('LPS','CMS','MLD') else 43560*.3048**3*.001
    return dict(source=s['source'],flow=s['flow'],peak=actual['peak'],peak_time=actual['peak_time'],
                peak_report=q.index(max(q))+1 if max(q)>0 else None,volume_m3=r['volume_m3'],
                sampled_volume_m3=actual['volume_m3'],volume_quantum_m3=quantum,
                rain_mm=r['rain_mm'],saved_rain=any(rain),continuity_pct=r['continuity_pct'],
                warnings=sorted({i['code']for i in s['issues'] if i['level']=='warning'}),
                n=t['n'],step_s=t['step_s'],first=t['first'],last=t['last'])


def _score(plan,a,b,volume_only=False):
    area=plan['area_m2']
    changes=plan['rows']
    _need(changes and len({r['id']for r in changes})==len(changes) and
          all(_valid(r['area_m2']) and r['area_m2']>0 and r['id'] not in plan['protected'] for r in changes),_MATCH)
    _need(_valid(area) and area>0 and area<=plan['budget_m2'] and
          math.isclose(area,math.fsum(r['area_m2']for r in changes),rel_tol=1e-12,abs_tol=1e-8) and
          a['flow']==b['flow']==plan['flow'] and
          plan['source_sha256'][:10]==a['source'] and plan['input_sha256'][:10]==b['source'],_MATCH)
    dp=a['peak']-b['peak'];dv=a['volume_m3']-b['volume_m3']
    peak_tol=max(1e-12,1e-6*a['peak'])
    resolved=dv>a['volume_quantum_m3']*(1+1e-9)
    if not a['saved_rain'] or not a['rain_mm']:reason='no_rain'
    elif (not volume_only and dp<0) or dv<0:reason='worse'
    elif (volume_only or dp<=peak_tol) and not resolved:reason='no_resolved_gain'
    else:reason='improved'
    warnings=set(a['warnings'])|set(b['warnings'])
    if abs(dv)<=a['volume_quantum_m3']*(1+1e-9):warnings.add('volume_unresolved')
    if b['sampled_volume_m3']>a['sampled_volume_m3']:warnings.add('sampled_volume_increased')
    return dict(schema=_SCORE,id=plan['id'],kind=plan['kind'],plan=plan,area_m2=area,
                source_sha256=plan['source_sha256'],input_sha256=plan['input_sha256'],
                baseline=a,design=b,volume_only=volume_only,peak_drop=None if volume_only else dp,volume_drop_m3=dv,volume_resolved=resolved,
                peak_reduction_pct=dp*100/a['peak'] if not volume_only and a['peak'] else None,
                volume_reduction_pct=dv*100/a['volume_m3'] if a['volume_m3'] else None,
                eligible=reason=='improved',reason=reason,warnings=sorted(warnings))


def assess(inp,plan,baseline,design,*,apply_fn=None,volume_only=False):
    """Audit two scenario.snapshot results. RG plans supply their own apply_fn."""
    try:
        revised=(apply_fn or apply)(inp,plan)
        _need(_hash(inp)==plan['source_sha256'] and _hash(revised)==plan['input_sha256'] and revised!=inp,_MATCH)
        _check_source(baseline,_parse(inp,(),None))
        _check_source(design,_parse(revised,(),None))
        a,b=_summary(baseline),_summary(design)
        pair=scenario.compare(baseline,design)
        _need(pair['ok'] and not any(i['code'] in {'pair_version','pair_network','pair_process','pair_weather',
            'pair_outlet','rpt_rain_missing','rain_external'}for i in pair['issues']),_PAIR)
        _need(baseline['network']==design['network'] and baseline['weather_signature']==design['weather_signature']
              and baseline['curves']['rain_mm_h']==design['curves']['rain_mm_h']
              and a['rain_mm']==b['rain_mm'],_PAIR)
        result=_score(plan,a,b,volume_only)
        _canonical(result)
        return result
    except _ERRORS:raise ValueError(_METRIC) from None


def _criteria(item):
    # Group numerically indistinguishable options before ranking. This is
    # reporting precision, not an assertion of hydraulic or construction error.
    ref=item['baseline'];design=item['design']
    return (0 if item.get('volume_only') else round(design['peak']/max(1e-12,ref['peak']*1e-6)),
            round(design['volume_m3']/ref['volume_quantum_m3']),round(item['area_m2'],2))


def _distance(a,b):
    def weights(item):
        return {(r.get('method',item['kind']),r['id']):r['area_m2']for r in item['plan']['rows']}
    pa,pb=weights(a),weights(b)
    total=a['area_m2']+b['area_m2']
    return math.fsum(abs(pa.get(k,0)-pb.get(k,0)) for k in pa.keys()|pb.keys())/total


def _representatives(front,limit,score,peak_gain,vol_gain,beats_volume,peak_tol):
    """Pick representative plans from an audited frontier without padding the list.

    Gains are larger-is-better. For a sweep they are the worst per-storm
    reductions. beats_volume also tests whether RPT precision permits a claim.
    This step does not change eligibility, the frontier or the full trial log.
    """
    if not front:return []
    chosen=[];peak=None
    def area(r):return round(r['area_m2'],2)
    def distinct(r):
        return all(_distance(score(r),score(u))>=.04 for u,_ in chosen)
    def take(r,label):
        if len(chosen)<limit and distinct(r):chosen.append((r,label))

    p=max(map(peak_gain,front))
    # Keep peak priority within a numerical tie, preferring the lower volume.
    # Never relabel an unresolved peak drop as a peak winner.
    if p>peak_tol:
        peak=min((r for r in front if peak_gain(r)>peak_tol and p-peak_gain(r)<=peak_tol),
                 key=lambda r:(-round(vol_gain(r),9),area(r),-peak_gain(r),r['id']))
        take(peak,'peak')
    volume=min(front,key=lambda r:(-round(vol_gain(r),9),-peak_gain(r),area(r),r['id']))
    if (vol_gain(volume)>0 and score(volume)['volume_resolved'] and
            (peak is None or beats_volume(volume,peak))):
        take(volume,'volume')

    if len(chosen)==2 and len(chosen)<limit:
        # Both endpoints must exist. A candidate admitted to the frontier
        # solely because of a smaller footprint is not a hydraulic compromise.
        candidates=[r for r in front if r['kind']=='mixed' and distinct(r)
                    and peak_gain(r)>peak_tol and score(r)['volume_resolved'] and vol_gain(r)>0
                    and peak_gain(peak)-peak_gain(r)>peak_tol
                    and peak_gain(r)-peak_gain(volume)>peak_tol
                    and beats_volume(r,peak) and beats_volume(volume,r)]
        def balance(r):
            x=peak_gain(r)/peak_gain(peak)
            y=vol_gain(r)/vol_gain(volume)
            return (-min(x,y),abs(x-y),area(r),len(score(r)['plan']['rows']),r['id'])
        if candidates:take(min(candidates,key=balance),'balanced')

    # Apply the same .04 dissimilarity as _distance to total area alone.
    # A change of zones cannot by itself turn a negligible saving into a card.
    small=min(front,key=lambda r:(area(r),-peak_gain(r),-vol_gain(r),r['id']))
    if chosen:
        used=min(area(r) for r,_ in chosen)
        if used<=area(small) or used-area(small)<.04*(used+area(small)):return chosen
    take(small,'least_area')
    return chosen


def select(baseline,assessments,limit=3,*,volume_only=False):
    """Keep distinct, non-worsening Pareto alternatives among tested plans only.

    Return IDs referencing the caller's assessment list. If none are supported
    by a material improvement, keep the original. Never force a second option.
    """
    try:
        _need(type(limit)is int and 1<=limit<=12,_LIMIT)
        _need(isinstance(assessments,(tuple,list)) and len(assessments)<=500,_METRIC)
        base=_summary(baseline)
        seen={};ids=set();source=None;shortlist=[];excluded=[]
        for r in sorted(assessments,key=lambda x:(x['id'],x['input_sha256'])):
            plan=r['plan'];key=r['input_sha256']
            _need(r['baseline']==base and r['schema']==_SCORE and
                  _canonical(_score(plan,base,r['design'],volume_only))==_canonical(r),_METRIC)
            if source is None:source=r['source_sha256']
            _need(r['source_sha256']==source,_PAIR)
            if key in seen:
                _need(seen[key]['design']==r['design'] and seen[key]['area_m2']==r['area_m2'],_METRIC)
                continue
            _need(r['id'] not in ids,_MATCH)
            seen[key]=r;ids.add(r['id'])
            if r['eligible']:shortlist.append(r)
            else:excluded.append(dict(id=r['id'],reason=r['reason']))
        frontier=[]
        for candidate in sorted(shortlist,key=lambda r:(_criteria(r),0 if volume_only else r['design']['peak'],r['design']['volume_m3'],r['area_m2'],r['id'])):
            key=_criteria(candidate)
            if any(all(x<=y for x,y in zip(_criteria(prev),key)) for prev in frontier):
                excluded.append(dict(id=candidate['id'],reason='dominated_or_equivalent'))
            else:frontier.append(candidate)
        q=base['volume_quantum_m3']*(1+1e-9)
        def beats_volume(x,y):return x['volume_drop_m3']-y['volume_drop_m3']>q
        picked=_representatives(frontier,limit,lambda r:r,lambda r:r['peak_drop'] or 0,
                               lambda r:r['volume_drop_m3'],beats_volume,max(1e-12,base['peak']*1e-6))
        selected=[r for r,_ in picked]
        roles=[dict(id=r['id'],role=role) for r,role in picked]
        reason=('improved' if selected else 'no_rain' if not base['saved_rain'] or not base['rain_mm']
                else 'no_resolved_gain' if seen else 'no_candidates')
        return dict(schema='Flowline.storm-selection/1',baseline=base,flow=base['flow'],reason=reason,
                    evaluated=len(assessments),unique=len(seen),retain_current=not selected,
                    pareto=[r['id'] for r in frontier],recommended=[r['id'] for r in selected],
                    roles=roles,excluded=excluded,
                    peak_basis=None if volume_only else 'system surface runoff at saved report times',
                    volume_basis='full-run RPT surface runoff, rounded',
                    area_basis='converted or facility footprint in square metres')
    except _ERRORS:raise ValueError(_METRIC) from None
