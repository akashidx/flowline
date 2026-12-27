"""Disjoint-zone depaving and rain gardens in one reproducible INP.

Use the actual intermediate input when adding LID. Never add predicted reductions
from different simulations. Each accepted model still requires a full run.
"""
import math
import storm_design as sd
import lid_variant as rg
from decimal import Decimal,ROUND_FLOOR
from storm_design import _need,_canonical,_hash

_BAD='组合措施与来源、占地或约束不符 / Mixed design, source or constraints differ'
_NONE='未找到可分区布置的去硬化和雨水花园组合 / No disjoint depaving and rain-garden layout found'

def _compose(text,dep,garden,budget,protected,caps):
    _need(type(budget) in (int,float) and math.isfinite(budget) and budget>0,_BAD)
    master=sd.inspect(text,protected,caps_m2=caps)
    mid=sd.apply(text,dep)
    revised=rg.apply(mid,garden)
    # A garden may occupy mixed cover even where impervious cover is
    # below 5%. Its own stage verifies the inlet and footprint allowance.
    zones={q['id']:q for q in master['zones']}
    rows=[dict(row,method=p['kind'])for p in (dep,garden)for row in p['rows']]
    _need(dep['rows'] and garden['rows'] and len({z['id']for z in rows})==len(rows),_BAD)
    _need(all(row['id'] in zones and not zones[row['id']]['protected'] and
              0<row['area_m2']<=master['caps_m2'].get(row['id'],zones[row['id']]['model_m2'])+1e-7 for row in rows),_BAD)
    _need(all(key in garden['protected'] for key in {z['id']for z in dep['rows']}),_BAD)
    for stage in (dep,garden):
        _need(set(master['protected'])<=set(stage['protected']),_BAD)
        for k,v in master['caps_m2'].items():
            _need(k in stage['protected'] or stage['caps_m2'].get(k)==v,_BAD)
    area=math.fsum(row['area_m2']for row in rows)
    _need(area<=budget and dep['budget_m2']+garden['budget_m2']<=budget+1e-8,_BAD)
    stamp=_hash(revised)
    result=dict(schema='Flowline.storm-plan/1',kind='mixed',id=stamp[:16],
                source=master['source'],source_sha256=master['source_sha256'],input_sha256=stamp,
                flow=master['flow'],strategy='complement',budget_m2=float(budget),area_m2=area,
                removed_m2=math.fsum(r['removed_m2']for r in rows),units=garden['units'],
                stages=[dep,garden],rows=rows,protected=master['protected'],caps_m2=master['caps_m2'])
    result['plan_sha256']=_hash(_canonical(result))
    return result,revised

def apply(text,plan):
    try:
        dep,garden=plan['stages']
        rebuilt,edited=_compose(text,dep,garden,plan['budget_m2'],plan['protected'],plan['caps_m2'])
        _need(_canonical(plan)==_canonical(rebuilt),_BAD)
        return edited
    except (TypeError,KeyError,AttributeError,IndexError,ArithmeticError,ValueError,RecursionError):
        raise ValueError(_BAD) from None

def _couples(screened,volume_only):
    """Pairs of seed areas. The seed may fail the final user target on its own."""
    def ranked(method):
        ok=[item for item in screened if item['kind']==method and item['eligible']]
        def key(a):
            s=sd._criteria(a)
            return (s[1],s[0],s[2],a['id']) if method=='rg' or volume_only else (*s,a['id'])
        found=set()
        for v in sorted(ok,key=key):
            keys=frozenset(r['id'] for r in v['plan']['rows'])
            if keys in found:continue
            found.add(keys)
            yield keys
    a,b=list(ranked('deseal')),list(ranked('rg'))
    seen=set()
    for i,j in sorted(((i,j) for i in range(len(a)) for j in range(len(b))),key=lambda p:(sum(p),p)):
        x,y=a[i],b[j]
        for u,v in ((x-y,y),(x,y-x)):
            if not u or not v or (u,v) in seen:continue
            seen.add((u,v));yield u,v

def _tight(plans):
    # Prefer useful compact layouts at the requested split. A distributed
    # variant is tried if it is the only one with the requested capacity.
    if not plans:return
    return min(plans,key=lambda p:(-round(p['area_m2'],2),len(p['rows']),
             p['strategy']!='capacity',p['strategy']=='distributed',p['id']))

def generate(text,budget,capacity,screened,volume_only,limit,checkpoint):
    """Use both disjoint and partly overlapping single-method seed sets.

    A shared subcatchment is assigned to only one method at a time. Retain
    the project cap independently of each method's search area.
    """
    keys={z['id'] for z in capacity['zones']}
    protected,caps=capacity['protected'],capacity['caps_m2']
    total=int((Decimal(str(budget))*100).to_integral_value(rounding=ROUND_FLOOR))
    if total<2:return []
    pairs=[]
    for pair in _couples(screened,volume_only):
        pairs.append(pair)
        if len(pairs)>=min(limit,8):break
    # If the leading seeds occupy the same single zone, try a physically
    # eligible second area rather than abandoning mixtures at the outset.
    if not pairs:
        gardens=rg.inspect(text,protected,caps_m2=caps)
        def top(zones):return [z['id']for z in sorted(zones,key=lambda z:(-z['available_m2'],z['id']))if z['available_m2']>0][:4]
        for g in top(gardens['zones']):
            for p in top(capacity['zones']):
                if p!=g:pairs.append(({p},{g}))
    shares=[50,25,75,37,63,12,88,45,55,33,67,20,80,42,58,10,90]
    queue=[(i,0) for i in range(min(3,len(shares)))] if pairs else []
    queue.extend((i,j) for i in range(len(shares)) for j in range(len(pairs)) if j or i>=3)
    out=[];seen=set()
    for i,j in queue[:max(12,limit*3)]:
        checkpoint()
        share=total*shares[i]//100
        if not 0<share<total:continue
        x,y=pairs[j]
        left,right=share/100,(total-share)/100
        dep=_tight(sd.generate(text,left,sorted(keys-x),limit=4,caps_m2={k:v for k,v in caps.items() if k in x}))
        if not dep:continue
        checkpoint()
        mid=sd.apply(text,dep)
        garden=_tight(rg.generate(mid,right,sorted(keys-y),limit=4,caps_m2={k:v for k,v in caps.items() if k in y}))
        if not garden:continue
        # A separate method should make a visible contribution. This is
        # strictly a search preference, not a construction minimum.
        if min(dep['area_m2'],garden['area_m2'])<.05*(dep['area_m2']+garden['area_m2']):continue
        plan,_=_compose(text,dep,garden,budget,protected,caps)
        if plan['id'] in seen:continue
        seen.add(plan['id']);out.append(plan)
        if len(out)>=limit:break
    return out
