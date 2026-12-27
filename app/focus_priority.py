"""Preserve the original all-storm eligibility mask and all other guardrails."""
from math import isfinite
from hydraulic_qa import node_rate_quantum

def get_value(table,cell,node):
    if not cell or cell['input_sha256'] not in table:return None
    q=table[cell['input_sha256']]
    if not isinstance(q,dict):return None
    rate,elapsed,vol=q.get(node,(0.,'',0.))
    if min(rate,vol)<0 or not isfinite(rate) or not isfinite(vol):raise ValueError('Invalid flood report')
    return dict(rate=rate,elapsed=elapsed,volume_m3=vol)

def assessment(study,table,node,available,limit=None):
    if not node or node not in available:
        raise ValueError('Choose an available non-outfall node')
    if limit is not None and (type(limit) not in (int,float) or not isfinite(limit) or limit<0):
        raise ValueError('Non-negative flood ceiling required')
    n=len(study['events'])
    if len(study['references'])!=n or not n:raise ValueError('Unmatched reference storms')
    base=[get_value(table,b,node) for b in study['references']]
    if not all(base):raise ValueError('Missing reference flooding table')
    original=max(b['rate'] for b in base)
    choices=[];blocked=[]
    for r in study['rows']:
        if not r.get('eligible'):continue
        if len(r['cells'])!=n or not all(c and c['pass_goal'] and c['reason']=='ok' for c in r['cells']):
            raise ValueError('Global screen is inconsistent')
        vals=[get_value(table,c,node) for c in r['cells']]
        if not all(vals):
            blocked.append([r['id'],'missing']);continue
        if any(c['rate']>b['rate'] or c['volume_m3']>b['volume_m3'] for b,c in zip(base,vals)):
            blocked.append([r['id'],'rise']);continue
        worst=max(c['rate'] for c in vals)
        # Zero in a rounded column with a positive reported duration is not proof of no flooding.
        if limit is not None and (worst>limit or limit==0 and any(c['elapsed'] or c['volume_m3']>0 for c in vals)):
            blocked.append([r['id'],'ceiling']);continue
        gain=min((b['rate']-c['rate'] for b,c in zip(base,vals) if b['rate']>0),default=0.)
        choices.append(dict(id=r['id'],base=original,peak=worst,min_drop_when_wet=round(gain,6),
                            events=vals,worst_storms=[i for i,c in enumerate(vals) if c['rate']==worst] if worst else [],
                            site=r['worst_peak_pct'],volume=r['worst_lower_pct'],area=r['area_m2']))
    def key(x):
        return (-round(x['site'],4),-round(x['volume'],6),round(x['area'],2),x['peak'])
    front=[]
    for r in sorted(choices,key=lambda x:(key(x),x['id'])):
        if not any(all(a<=b for a,b in zip(key(o),key(r))) for o in front):front.append(r)
    target=min(front,key=lambda x:(x['peak'],key(x),x['id']),default=None)
    incomplete=any(flag=='missing' for _,flag in blocked)
    meaningful=bool(target and original>0 and original-target['peak']>node_rate_quantum(study.get('flow'))+1.e-8 and not incomplete)
    return dict(node=node,unit=study['flow'],ceiling=limit,original=original,base=base,
                rows=choices,frontier=[x['id'] for x in front],rejected=blocked,
                preferred=target['id'] if meaningful else None,
                reason='incomplete' if incomplete else 'no_match' if not front else 'no_flood' if not original else 'rounded' if not meaningful else 'check_steps')
