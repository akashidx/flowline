"""Reallocate an existing mixed layout at a selected node. No engine calls."""
from decimal import Decimal,ROUND_FLOOR
import math

import mixed_plan as mix
import opt_spatial
import scenario

_SPLITS=(40,60,75,25)
_BAD='请检查局部重分的输入、范围和上限。 / Invalid local allocation settings.'
_DIFFER='原案与当前模型或约束不同，请重新选案。 / The seed differs from this model or its constraints. Select a current plan.'


def _need(ok,why=_BAD):
    if not ok:raise ValueError(why)


def _number(x):
    return type(x) in (float,int) and 0<=x<=1e15 and math.isfinite(x)


def _direct(text,node):
    rows=scenario._sections(text)
    target=node.strip().casefold()
    matches=[r for sec in ('JUNCTIONS','DIVIDERS','STORAGE','OUTFALLS') for r in rows[sec]
             if r and r[0].casefold()==target]
    _need(len(matches)==1,'关注节点不存在或编号重复。 / Focus node missing or ambiguous.')
    # Equal node and subcatchment identifiers make an outlet reference ambiguous.
    if any(r[0].casefold()==target for r in rows['SUBCATCHMENTS']):
        return [],'ambiguous_outlet'
    direct=[r[0] for r in rows['SUBCATCHMENTS'] if r[2].casefold()==target]
    return direct,None if direct else 'no_direct'


def _stage(module,text,amount,keys,allowed,local,caps,minimum):
    """Use only full-size generated stages, including genuine capacity limits."""
    subset={k:v for k,v in caps.items() if k in allowed}
    choices=module.generate(text,amount,sorted(keys-allowed),limit=4,caps_m2=subset)
    if not choices:return None,'capacity'
    # The generators also expose deliberately smaller trial allocations. Those
    # cannot stand in for the requested split. Compare at the RG cent precision.
    largest=max(round(x['area_m2'],2) for x in choices)
    choices=[x for x in choices if round(x['area_m2'],2)==largest]
    if local:
        choices=[v for v in choices if any(r['id'] in local for r in v['rows'])]
    if not choices:return None,'capacity'
    choices=[v for v in choices if all(r['area_m2']+1e-6>=minimum for r in v['rows'])]
    if not choices:return None,'min_piece'
    # Keep the original distribution if its main-stage allocation is feasible.
    full=[v for v in choices if {r['id'] for r in v['rows']}==allowed]
    return mix._tight(full or choices),None


def _verified_layout(layout,p,minimum,setback):
    if not layout['complete'] or layout['units']!='m' or layout['setback_m']!=setback:
        return 'placement'
    if not math.isclose(layout['placed_m2'],p['area_m2'],rel_tol=1e-8,abs_tol=1e-6):
        return 'placement'
    parts={v['id']:v for v in layout['rows']}
    if len(parts)!=len(layout['rows']) or set(parts)!={r['id'] for r in p['rows']}:
        return 'placement'
    for r in p['rows']:
        v=parts[r['id']]
        if v['kind']!=r['method'] or v['status']!='placed' or not v['parts']:
            return 'placement'
        if not math.isclose(v['placed_m2'],r['area_m2'],rel_tol=1e-8,abs_tol=1e-6):
            return 'placement'
        for item in v['parts']:
            if item['area_m2']+1e-6<minimum:return 'min_piece'
            if item['clearance_m']+1e-7<setback:return 'placement'
    return None


def generate(text,node,plans,budget,protected,caps,setback,avoid,min_piece,limit,checkpoint):
    """Create up to four local variants. All supplied model/plan inputs stay unchanged.

    A design is admitted only after replaying both edit stages, confirming an
    actual area change to a direct tributary, then checking its spatial layout.
    Return geometry candidates, never hydraulic conclusions.
    """
    _need(isinstance(text,str) and text.strip() and isinstance(node,str) and node.strip()
          and isinstance(plans,(list,tuple)) and callable(checkpoint))
    _need(_number(budget) and budget>0 and _number(setback)
          and _number(min_piece) and min_piece<=budget and type(limit) is int and 1<=limit<=4)
    _need(avoid is None or isinstance(avoid,(list,tuple)))
    checkpoint()
    capacity=mix.sd.inspect(text,protected,caps_m2=caps)
    keys={z['id'] for z in capacity['zones']}
    locked=capacity['protected'];caps=capacity['caps_m2']
    for ring in avoid or ():
        checkpoint()
        opt_spatial._ring(ring)
    direct,reason=_direct(text,node)
    result=dict(plans=[],skipped=[],direct=direct)
    def stop(code):
        result['skipped'].append(code)
        return result
    focus=set(direct)
    seeds=[];known=set();mixed=False
    for seed in plans:
        checkpoint()
        _need(isinstance(seed,dict) and seed.get('kind') in ('deseal','rg','mixed'))
        if seed['kind']!='mixed':continue
        mixed=True
        mix.apply(text,seed)
        _need(seed['source_sha256']==capacity['source_sha256'] and seed['budget_m2']==budget
              and seed['protected']==locked and seed['caps_m2']==caps,_DIFFER)
        if seed['id'] in known:continue
        known.add(seed['id'])
        groups={kind:{r['id'] for r in seed['rows'] if r['method']==kind} for kind in ('deseal','rg')}
        left,right=groups['deseal'],groups['rg']
        _need(left and right and left.isdisjoint(right) and (left|right)<=keys,_DIFFER)
        if focus & (left|right):
            seeds.append((seed,left,right))
    if reason:return stop(reason)
    if focus<=set(locked):return stop('protected')
    if not mixed:return stop('no_seed')
    if not seeds:return stop('no_local_seed')
    total=int((Decimal(str(budget))*100).to_integral_value(rounding=ROUND_FLOOR))
    if total<2:return stop('capacity')
    rings,_,_=opt_spatial._inp(text)
    if not rings or any(k not in rings for k in locked):return stop('placement')
    _need(sum(map(len,rings.values()))<=120000,'场地超过 12 万个顶点。 / Site exceeds 120,000 vertices.')
    used=set()
    for seed,left,right in seeds:
        before={v['id']:v for v in seed['rows']}
        for pct in _SPLITS:
            if pct in used:continue
            checkpoint()
            portion=total*pct//100
            if not 0<portion<total:
                result['skipped'].append('capacity')
                continue
            dep,why=_stage(mix.sd,text,portion/100,keys,left,focus&left,caps,min_piece)
            if not dep:
                result['skipped'].append(why)
                continue
            checkpoint()
            mid=mix.sd.apply(text,dep)
            garden,why=_stage(mix.rg,mid,(total-portion)/100,keys,right,focus&right,caps,min_piece)
            if not garden:
                result['skipped'].append(why)
                continue
            # Match the existing mixed search's minimum contribution rule.
            if min(dep['area_m2'],garden['area_m2'])<.05*(dep['area_m2']+garden['area_m2']):
                result['skipped'].append('capacity')
                continue
            checkpoint()
            p,edited=mix._compose(text,dep,garden,budget,locked,caps)
            _need(mix.apply(text,p)==edited and 0<p['area_m2']<=budget,_DIFFER)
            _need(all(r['id'] in before and before[r['id']]['method']==r['method']
                      and r['id'] not in locked and r['area_m2']<=caps.get(r['id'],budget)+1e-7
                      for r in p['rows']),_DIFFER)
            if not any(r['id'] in focus and abs(r['area_m2']-before[r['id']]['area_m2'])>1e-7 for r in p['rows']):
                result['skipped'].append('unchanged')
                continue
            if p['id'] in known:
                result['skipped'].append('duplicate')
                continue
            checkpoint()
            layout=opt_spatial.place(text,p,setback_m=setback,avoid=avoid)
            checkpoint()
            reason=_verified_layout(layout,p,min_piece,setback)
            if reason:
                result['skipped'].append(reason)
                continue
            used.add(pct);known.add(p['id'])
            result['plans'].append(dict(plan=p,layout=layout,seed=seed['id']))
            if len(result['plans'])>=limit or len(used)==len(_SPLITS):return result
    return result
