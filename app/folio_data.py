"""Join a live section matrix to its intake trial, original ground and concept.

Read only. Call Study.validate immediately before this join so that linked
models and the active task have also been checked. A document for figures
is not an authorization to adopt a filtered or higher-risk option.
"""
import datetime as dt
import json,math
from plan_session import guard,digest,flood_ok
import move_service as moves,move_limits,scenario
import hydraulic_qa,intake_runs,source_intake,section_cases,section_study,relief_data

__all__=['make']

def _near(x,y):
    return type(x) in (int,float) and math.isfinite(x) and math.isclose(x,y,abs_tol=1.e-9,rel_tol=1.e-9)

def _same(a,b):
    # Dict equality would accept booleans in place of report indices.
    return moves._fingerprint(a)==moves._fingerprint(b)

def _printed(value,quantum):
    """A nonnegative depth/volume printed by SWMM, without implying finer accuracy."""
    if type(value) not in (int,float) or value<0 or not math.isfinite(value):return False
    reading=value/quantum
    return math.isclose(reading,round(reading),abs_tol=.00001,rel_tol=1.e-12)

def _study(s,u,ctx,section):
    guard(ctx.study is s and s.sections is u and u.rev and not s.worker and
          0<u.idx<len(s.samples)-1 and u.ref==s.samples[u.idx] and
          ctx.focus['zone']==s.zone and ctx.focus['index']==s.part and ctx.focus['method']=='rg',
          '试算会话或所选花园已变，请重新比选','Garden or study session changed. Rerun the comparison.')
    guard(s.text==s.models[-1] and s.info==source_intake.inspect(s.text,s.zone) and
          u.model==s.models[u.idx]==u.models[4] and u.info==section_cases.inspect(u.model,s.zone),
          '接水档或构造基准输入已变','Inflow reference or central section input changed')
    rank=section_study.ranking(u.rows,section['rank']['limits'])
    _,a,b=section['picks']
    for i in (a,b):section_study.checkidx(i)
    guard(_same(section,u.doc(s,ctx,rank,a,b)),
          '选中构造或筛选记录已过期','Stale section document or filters')
    inflow=s.doc(ctx,u.idx)
    guard(section['source']==inflow['runs'][1]['input_sha256']==u.rows[4]['input_sha256'] and
          section['option_sha256']==inflow['input_sha256']==s.samples[-1]['input_sha256'] and
          section['site_sha256']==inflow['reference_sha256'] and section['zone']==s.zone==u.info['zone'],
          '场地、选案或接水参考记录不一致','Site, automatic option or inflow reference mismatch')
    return inflow

def _plan(s,ctx):
    doc,score=ctx.doc,ctx.score
    sid=digest(ctx.source)
    aid=digest(s.text)
    choice=score['plan']
    geometry=doc['map']
    guard(moves._fingerprint(doc)==ctx.seal and sid==doc['source_sha256']==score['source_sha256']==choice['source_sha256'] and
          aid==score['input_sha256']==choice['input_sha256'] and aid[:16]==ctx.selected==score['id']==choice['id'] and
          score['design']['source']==aid[:10] and score['baseline']['source']==sid[:10] and not doc['volume_only'],
          '场地版本与自动方案不符，请重新选案','The base project and automatic option differ. Reopen the search.')
    packet=moves.original(doc)
    opt=moves.option(packet,ctx.selected)
    originals=[dict(zone=r['id'],index=p['index'],method=r['method'],area=p['area_m2'],
                    clearance=p['clearance_m'],xy=p['xy']) for r in opt['rows']for p in r['parts']]
    guard(ctx.focus in originals and ctx.blocks==originals and opt==ctx.opt and geometry['units']=='m' and
          doc['options'][opt['index']-1]['score']==score and
          choice['flow']==s.info['flow_units'] and choice['protected']==doc['capacity']['protected'] and
          choice['caps_m2']==doc['capacity']['caps_m2'],
          '选案位置或单位有变','Option layout or units changed')
    import mixed_plan,lid_variant,opt_spatial
    build={'mixed':mixed_plan.apply,'rg':lid_variant.apply}[choice['kind']]
    rings,_,factor=opt_spatial._inp(ctx.source)
    guard(build(ctx.source,choice)==s.text and _same(geometry['rings'],rings) and geometry['scale']==factor,
          '选案输入或场地平面与原模型不符','Selected INP or site plan differs from the source model')
    pos=move_limits.check(doc,packet,ctx.selected,s.zone,s.part,s.dx,s.dy)
    guard((pos['allowed'] or pos['cause']=='unchanged')and pos['after_xy']==s.garden and
          geometry['rings'][s.zone]==s.ring and geometry['exclusions']==s.avoid,
          '请复核目标花园位置和退界','Check the selected garden and its clearance')
    focus=None
    blocks=[]
    for r in opt['rows']:
        for p in r['parts']:
            active=r['id']==s.zone and p['index']==s.part
            block=dict(zone=r['id'],index=p['index'],method=r['method'],area_m2=p['area_m2'],
                       units=p['units'],xy=s.garden if active else p['xy'],focus=active)
            blocks.append(block)
            if active:
                guard(not focus and r['method']=='rg' and p['area_m2']==s.area,
                      '目标分块或面积不符','Garden part or area mismatch')
                focus=dict(block,before_xy=p['xy'],dx=s.dx,dy=s.dy)
    local=[b for b in blocks if b['zone']==s.zone]
    guard(focus and s.others==[b['xy']for b in local if not b['focus']] and
          sum(b['units']for b in local)==s.info['units'] and
          math.isclose(math.fsum(b['area_m2']for b in local),s.info['garden_m2'],rel_tol=1.e-6,abs_tol=.0001),
          '花园分块发生变化','Garden footprints changed')
    scale=scenario._TO_CMS[s.info['flow_units']]*1000
    return dict(units='m',rings=geometry['rings'],exclusions=geometry['exclusions'],blocks=blocks,
        protected=choice['protected'],caps_m2=choice['caps_m2'],focus=focus,setback_m=doc['setback_m'],
        option=opt['index'],kind=opt['kind'],id=opt['id'],source_sha256=sid,input_sha256=aid,
        timing=doc['timing'],baseline=dict(score['baseline'],peak_lps=score['baseline']['peak']*scale),
        design=dict(score['design'],peak_lps=score['design']['peak']*scale))

def _ground(s,inflow):
    surface=edge=line=rim=None
    if s.origin:
        kind,sha=s.origin
        guard(kind in ('models','tin') and len(sha)==64 and all(c in '0123456789abcdef'for c in sha) and s.triangles,
              '原地面资料或版本缺失','Missing ground data or identity')
        try:
            surface=relief_data.ground(s.triangles,s.ring)
            edge=relief_data.edge(s.triangles,s.garden)
        except ValueError as exc:
            # Same explicit contour / rim fallback as the live inflow study.
            if s.status!=str(exc):raise
        if s.line:
            line=s.trace(s.line['start'])
            rim=relief_data.rim(edge,line)
    guard((s.origin or not s.triangles) and _same([surface,edge,line,rim],[s.surface,s.edge,s.line,s.rim]),
          '地形、探查线或花园边缘与当前位置不符','Ground, transect or rim differs from the current garden')
    if surface and line:return s.plate(inflow)
    return dict(inflow,relief=surface,rim=rim,others=s.others,exclusions=s.avoid,triangles=s.triangles or [])

def _series(curve,clock,peak,peak_time,factor=1.,full=False):
    n=clock['n']
    indices=[i for i,_ in curve]
    guard(indices and indices[0]==0 and indices[-1]==n-1 and
          all(type(i)is int and 0<=i<n for i in indices) and
          all(i<j for i,j in zip(indices,indices[1:])) and (not full or len(indices)==n) and
          all(type(x)in (int,float) and math.isfinite(x) for _,x in curve),
          '径流曲线保存编号或数值异常','Invalid sample indices or runoff readings')
    pts={i:x*factor for i,x in curve}
    k=max(pts,key=pts.get)
    time=(dt.datetime.fromisoformat(clock['first'])+dt.timedelta(seconds=k*clock['step_s'])).isoformat()
    guard(_near(peak,pts[k]) and peak>=0 and peak_time==(time if peak else None),
          '峰值或峰现时间与保存曲线不符','Saved hydrograph and peak time or value disagree')
    return pts

def _agree(a,b):
    # Independent compressions retain different indices on long runs.
    # Compare coincident reports only, never indices within a list.
    guard(a and b and all(_near(a[i],b[i])for i in a.keys()&b.keys()),
          '相同输入的同一保存时刻流量不符','Same-input runoff differs at a common saved time')

def _clock(ctx,plan):
    t=plan['timing']
    opts={r[0].upper():r[1]for r in scenario._sections(ctx.source)['OPTIONS']if len(r)>1}
    issues=[]
    clock=scenario._time_fields(opts,dict(start=t['first'],step=t['step_s'],n=t['n']),issues)
    guard(scenario._ok(issues) and _same(clock,t) and t['n']>=2 and
          plan['design']['rain_mm']==plan['baseline']['rain_mm']>0,
          '降雨或模拟保存窗口不同','Rainfall or reporting window changed')
    option=ctx.doc['options'][plan['option']-1]
    curve=None
    flow=ctx.score['plan']['flow']
    for name,q in [('baseline',ctx.doc['baseline_curve']),('design',option['curve'])]:
        state=plan[name]
        guard(all(state[k]==t[k]for k in ('first','last','n','step_s')) and state['flow']==flow and
              _near(state['volume_quantum_m3'],10 if flow in ('CMS','LPS','MLD') else 43560*.3048**3*.001) and
              _printed(state['volume_m3'],state['volume_quantum_m3']) and abs(state['continuity_pct'])<=5,
              '选案的报告时间或单位不匹配','Option reporting times or units differ')
        curve=_series(q,t,state['peak_lps'],state['peak_time'],scenario._TO_CMS[flow]*1000)
        guard(state['peak_report']==(max(curve,key=curve.get)+1 if state['peak_lps'] else None),
              '选案峰值报告号异常','Incorrect option peak sample')
        full=ctx.doc.get('timeseries')
        if full:
            values=full['baseline'] if name=='baseline' else full['designs'][plan['id']]
            profile=scenario._metrics(values,t['step_s'],scenario._TO_CMS[flow],t['first'])
            guard(len(values)==t['n'] and _near(profile['peak'],state['peak']) and
                  state['peak_time']==profile['peak_time'] and _near(profile['volume_m3'],state['sampled_volume_m3']) and
                  all(values[i]==v for i,v in q),
                  '选案的完整曲线与摘要不符','Full option hydrograph differs from summary')
            if name=='design':
                curve={i:v*scenario._TO_CMS[flow]*1000 for i,v in enumerate(values)}
    return curve

def _risks(row,header,base,original):
    q=header['audit']
    routed=q['routing']
    readings=dict(flooded=len(q['nodes'] or {}),unconverged_pct=q['not_converging_pct'],
                  routing_pct=header['routing_pct'],flood_loss_m3=q['flood_loss_m3'],flood_m3=header['sampled_flood_m3'])
    guard(q['ok'] and not q['volume_only'] and row['routing'] is routed and
          all(row[k]==(v if routed else None) for k,v in readings.items()) and
          row['notes']==q['warnings'] and row['warnings']==header['warnings'] and row['issues']==header['issues'],
          '水量审查或溢流记录不一致','Hydraulic audit or flooding records differ')
    def check(origin):
        result=hydraulic_qa.compare(origin['audit'],q)
        return (not result['ok'] or not flood_ok(origin,header)),set(result['worse_nodes']),result['errors']
    worse,nodes,notes=check(base)
    if original is not None:
        other,extra,errors=check(original)
        guard(row['worse_from_option'] is other and
              (not readings['flooded'] or row['flooded_preview']==sorted(q['nodes'])[:5]),
              '自动原案风险参照不符','Incorrect automatic reference for flood checks')
        worse|=other
        nodes|=extra
        if other:notes+=errors
    guard(row['worse'] is worse and set(row['worse_nodes'])==nodes and row['risk_notes']==notes,
          '风险标记与报告不符','Flood screening flags differ from the reports')

def _readings(s,u,ctx,plan):
    t=plan['timing']
    design=plan['design']
    prior=_clock(ctx,plan)
    guard(len(s.models)==len(s.samples)==len(s.headers) in (5,6) and
          len(u.models)==len(u.rows)==len(u.headers)==9 and
          s.headers[u.idx]==u.headers[4] and s.headers[-1]==ctx.doc['options'][plan['option']-1]['hydraulic'],
          '试算数量或两组参考报告不符','Run count or reference hydraulic reports differ')
    last=s.samples[-1]
    shares=[r['pct']for r in s.samples]
    guard(s.samples[0]['key']=='direct' and last['key']=='original' and
          any(intake_runs.rates(s.info,p)[0]==shares for p in shares[1:-1]),
          '接水档位不完整','Inflow trial shares are incomplete')
    guard(all(_near(last[key],design[field]) for key,field in
          [('peak_lps','peak_lps'),('runoff_m3','volume_m3'),('continuity_pct','continuity_pct')]) and
          last['peak_at']==design['peak_time'] and last['pct']==s.info['original_pct'] and
          s.samples[0]['pct']==0 and all(a['pct']<b['pct']for a,b in zip(s.samples,s.samples[1:])),
          '接水试算原案与所选方案读数不符','Inflow reference does not reproduce the automatic option')
    hs,ds=section_study.levels(u.info,[u.rows[0]['height_mm'],u.rows[2]['height_mm'],u.rows[0]['soil_mm'],u.rows[6]['soil_mm']])
    quantum=s.info['garden_m2']*(.00001 if design['flow'] in ('CMS','LPS','MLD') else .000254)
    central={}
    for matrix,rows,models,headers,reference in ((False,s.samples,s.models,s.headers,-1),(True,u.rows,u.models,u.headers,4)):
        indices=None
        for k,(r,model,hy) in enumerate(zip(rows,models,headers)):
            audit=hy['audit']
            guard(r['rain_mm']==audit['rain_mm']==design['rain_mm'] and audit['flow']==design['flow'] and
                  audit['step_s']==t['step_s'] and r['routing'] is last['routing'] and
                  r['input_sha256']==digest(model),
                  '试算的降雨、时间、单位或模型摘要不符','Different rain, time step, units or model hash')
            if matrix:
                h,depth=hs[k%3],ds[k//3]
                guard(r['index']==k and r['height_mm']==h and r['soil_mm']==depth and
                      r['key']==('original' if k==4 else 'sample') and r['pct']==u.info['original_pct'] and
                      r['control']==(section_cases.CLONE if u.info['shared'] and k!=4 else u.info['control']) and
                      r['section_mm']==h+depth and _near(r['retained_m3'],r['storage_m3']-r['initial_m3']) and
                      _near(r['capacity_m3'],u.info['garden_m2']*h*u.info['void_fraction']/1000) and
                      model==section_cases.change(u.model,s.zone,h,depth),
                      '构造矩阵与输入或储水量不符','Section grid differs from input or storage figures')
            else:
                guard(model==source_intake.change(s.text,s.zone,r['pct']),
                      '接水试算存在其他输入变化','Additional input change in inflow trial')
            incoming=[r['initial_m3'],r['inflow_m3']]
            outgoing=[r[key+'_m3']for key in ('surface','infil','evap','drain','storage')]
            residual=math.fsum(incoming+[-v for v in outgoing])
            # Both incoming and all five outgoing fields are rounded. The
            # error percentage is separately printed to 0.01 percentage point.
            factor=1.-r['error_pct']/100
            tolerance=.5*quantum*(2*abs(factor)+5)+.00005*(math.fsum(incoming)+quantum)+1.e-8
            guard(_printed(r['runoff_m3'],design['volume_quantum_m3']) and
                  all(_printed(v,quantum)for v in incoming+outgoing) and
                  abs(math.fsum(incoming)*factor-math.fsum(outgoing))<=tolerance and
                  _near(r['residual_m3'],residual) and _near(r['equivalent_m2'],s.info['impervious_m2']*r['pct']/100) and
                  abs(r['continuity_pct'])<=5 and (abs(r['error_pct'])<=5 or
                  (r['inflow_m3']==r['initial_m3']==0 and abs(residual)<1.e-8)),
                  '接入面积或花园水量记录不符','Connected area or garden volumes disagree')
            _risks(r,hy,headers[reference],s.headers[-1] if matrix else None)
            series=_series(r['series'],t,r['peak_lps'],r['peak_at'],full=t['n']<=360)
            guard(indices is None or indices==series.keys(),'同组采样时刻不一致','Different report samples within a study')
            indices=series.keys()
            if not matrix and k==len(rows)-1:_agree(series,prior)
            if k==(4 if matrix else u.idx):central[matrix]=series
    _agree(central[False],central[True])
    guard(all(u.rows[4][k]==v for k,v in u.ref.items()if k not in
              ('key','series','worse','worse_nodes','risk_notes','input','flooded_preview')),
          '05 格与所选接水档的复算读数不同','Central section and selected inflow have different readings')

def make(s,u,ctx,section):
    """Return a detached, JSON-compatible view. The caller verifies live paths first."""
    try:
        inflow=_study(s,u,ctx,section)
        plan=_plan(s,ctx)
        _readings(s,u,ctx,plan)
        data=dict(ground=_ground(s,inflow),section=section,inflow=inflow,plan=plan)
        return json.loads(json.dumps(data,ensure_ascii=False,allow_nan=False))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError,StopIteration) as exc:
        if isinstance(exc,ValueError) and ' / 'in str(exc):raise
        raise ValueError('缺少同版的试算资料，请重新比选 / Missing or inconsistent study data. Rerun the comparison.') from None
