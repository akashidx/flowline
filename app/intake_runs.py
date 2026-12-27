"""Vary only one RG FromImp in a verified scored model. Preserve warnings and the original input."""
import math,copy
import hydraulic_qa,lid_report,scenario,source_intake
from plan_session import Search,guard,digest,flood_ok
def finite(x):
    return type(x)in(int,float) and math.isfinite(x)

def rates(info,pct):
    def exact(v):return float(format(v,'.15g'))
    guard(finite(pct) and 0<pct<info['original_pct'],
          '接入比例须大于 0 并低于原案，两个端点会自动计算','Choose a share between zero and the original. Both ends are included.')
    r=[exact(f*info['original_pct']/4)for f in range(5)]
    pct=exact(pct)
    guard(0<pct<r[-1],'请勿重复两个端点','Avoid the two endpoints')
    if pct not in r:r.append(pct)
    guard(len(set(r))==len(r),'比例太小，无法区分五档','Too little resolution to sample five settings')
    return sorted(r),pct

def model_result(worker,text,zone,info,series=None,control='FL_RG'):
    water={}
    def parse(out,rpt,snap):
        report=lid_report.analyze(text,rpt)
        uses=[row for row in report['uses']if row['subcatchment'].casefold()==zone.casefold()and row['control'].upper()==control.upper()]
        guard(len(uses)==1 and uses[0]['valid'] and uses[0]['water'] and
              math.isclose(uses[0]['area_m2'],info['garden_m2'],abs_tol=.00001,rel_tol=.000001),
              '该分区的花园水量表无法核对，请单独运行查看报告','Cannot verify this garden in the LID water balance. Inspect the run report.')
        water.update(uses[0]['water'])
    snap,hy=worker._simulate(text,on_verify=parse)
    q=hy['audit']
    guard(not q['volume_only'],'降雨或输出步长过粗，无法比峰值','Insufficient rain or output resolution for a peak comparison')
    guard(snap.get('source')==digest(text)[:10] and snap.get('flow')==info['flow_units'] and snap.get('flow') in scenario._TO_CMS,
          '当前档位的输入或流量单位不符','Unexpected source or flow units for this run')
    scale=scenario._TO_CMS[snap['flow']]*1000
    v=water['m3'];s=snap['system']['runoff'];r=snap['report']
    row=dict(pct=info['original_pct'],equivalent_m2=info['equivalent_m2'],input_sha256=digest(text),
       inflow_m3=v['inflow'],surface_m3=v['surface'],infil_m3=v['infil'],evap_m3=v['evap'],drain_m3=v['drain'],
       storage_m3=v['final'],initial_m3=v['initial'],error_pct=water['error_pct'],residual_m3=water['residual_m3'],
       peak_lps=s['peak']*scale,peak_at=s['peak_time'],runoff_m3=r['volume_m3'],flood_m3=hy['sampled_flood_m3'],
       flood_loss_m3=q['flood_loss_m3'],flooded=len(q['nodes'] or {}),continuity_pct=r['continuity_pct'],
       routing_pct=hy['routing_pct'],warnings=hy['warnings'],issues=hy['issues'],notes=q['warnings'],
       unconverged_pct=q['not_converging_pct'],rain_mm=r['rain_mm'],routing=q['routing'])
    guard(snap['flow']==info['flow_units'] and finite(r['continuity_pct']) and abs(r['continuity_pct'])<=5,
          '请复核流量单位与全场径流水量平衡，筛查容许误差为 5%','Check flow units and site runoff balance. The screening limit is 5%.')
    guard(abs(water['error_pct'])<=5 or (v['inflow']==v['initial']==0 and abs(water['residual_m3'])<1.e-8),
          '该分区花园水量平衡误差超过 5%，请检查报告','Garden balance error exceeds 5%. Inspect the report.')
    guard(all(finite(row[k])for k in ('peak_lps','runoff_m3','flood_m3','rain_mm','error_pct')),
          '存在缺失读数，请复核模拟报告','Missing metrics. Inspect the simulation reports.')
    if not q['routing']:
        for k in ('flood_m3','flood_loss_m3','flooded','routing_pct','unconverged_pct'):row[k]=None
    if series is not None:
        from array import array
        series.append((snap['timing']['first'],snap['timing']['step_s'],
                       array('d',(value*scale for value in snap['curves']['runoff']))))
    else:
        row['series']=[[idx,value*scale]for idx,value in __import__('plan_session').lines(snap,320)]
    return row,hy

def joint(samples):
    """One index set for all cases. Preserve each peak and every share's paired extremes."""
    reference=samples[-1][2];n=len(reference)
    guard(n and all(len(q)==n and (origin,step)==samples[-1][:2]for origin,step,q in samples),
          '各档保存时刻不一致','Runs have different reporting clocks')
    if n<=360:return list(range(n))
    keep={0,n-1}
    width=math.ceil(n/32)
    for a in range(0,n,width):
        slots=range(a,min(n,a+width))
        for _,_,values in samples:
            keep.add(min(slots,key=values.__getitem__))
            keep.add(max(slots,key=values.__getitem__))
            if values is reference:continue
            def difference(i):return values[i]-reference[i]
            keep.add(min(slots,key=difference))
            keep.add(max(slots,key=difference))
    return sorted(keep)

def run(worker,text,info,pct,expected):
    guard(expected.get('source')==digest(text)[:10] and info==source_intake.inspect(text,info['zone']),
          '试算依据与原方案不符','The study and selected model do not match')
    zone=info['zone']
    choices,pct=rates(info,pct)
    readings=[];headers=[];models=[];series=[]
    for x in choices:
        inp=source_intake.change(text,zone,x)
        data=source_intake.inspect(inp,zone)
        guard(math.isclose(data['original_pct'],x,rel_tol=1.e-12),'接入比例未正确写入','Could not verify the new share')
        row,hy=model_result(worker,inp,zone,data,series)
        row['key']='direct'if x==0 else 'trial'if x==pct else 'original'if x==choices[-1]else 'sample'
        readings.append(row);headers.append(hy);models.append(inp)
    indices=joint(series)
    for row,(_,_,values)in zip(readings,series):
        row['series']=[[i,values[i]]for i in indices]
    last=readings[-1]
    guard(text==models[-1] and expected['flow']==info['flow_units']
          and math.isclose(last['peak_lps'],expected['peak']*scenario._TO_CMS[expected['flow']]*1000,rel_tol=1.e-7)
          and math.isclose(last['runoff_m3'],expected['volume_m3'],rel_tol=1.e-8),
          '原案复算与入选读数不符，请重新比选','Original readings do not match the shortlist. Run the search again.')
    for row,hy in zip(readings,headers):
        guard(row['rain_mm']==last['rain_mm'],'雨量不一致','Different rainfall')
        qa=hydraulic_qa.compare(headers[-1]['audit'],hy['audit'])
        row.update(worse=not qa['ok'] or not flood_ok(headers[-1],hy),worse_nodes=qa['worse_nodes'],
                   risk_notes=qa['errors'])
    return readings,models,headers
