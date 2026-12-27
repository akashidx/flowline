"""Derive areas, stages and water accounting from the actual edited input deck."""
import json,math
from raw57 import sha,require,number,close,integral
from geometry57 import index


def plan_hash(p):
    def normal(x):
        if type(x)==float and x.is_integer():return int(x)
        if type(x)==list:return [normal(v) for v in x]
        if type(x)==dict:return {k:normal(v) for k,v in x.items()}
        return x
    obj={k:v for k,v in p.items() if k!='plan_sha256'}
    return sha(json.dumps(normal(obj),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())


def fields(row,expected,label):
    for k,v in expected.items():
        require(k in row,label+' missing '+k)
        if type(v) is bool:require(row[k] is v,label+' '+k+' must be boolean')
        elif type(v) in (float,int):close(row[k],v,label+' '+k,1e-7)
        else:require(row[k]==v,label+' '+k+' mismatch')


def capacity(b,c):
    fields(c,dict(source=b.sha[:10],source_sha256=b.sha,flow=b.flow),'capacity')
    protected=c['protected'];caps=c['caps_m2']
    require(len(set(protected))==len(protected) and set(protected)<=set(b.zones)
            and set(caps)<=set(b.zones) and all(number(v)>=0 for v in caps.values()),'capacity constraints')
    z=index(c['zones']);require(set(z)==set(b.zones),'capacity coverage')
    for k,v in z.items():
        imp=b.net[k]*b.percent[k]/100
        avail=0 if k in protected else min(caps.get(k,imp),imp)
        fields(v,dict(model_m2=b.area[k],lid_m2=b.area[k]-b.net[k],nonlid_m2=b.net[k],
                      impervious_m2=imp,before=b.percent[k],protected=k in protected,
                      available_m2=avail),k+' capacity')
    for a,l in [('area_m2','model_m2'),('nonlid_m2','nonlid_m2'),('impervious_m2','impervious_m2'),
                ('lid_m2','lid_m2'),('eligible_m2','available_m2')]:
        close(c[a],math.fsum(v[l] for v in z.values()),a)


def controls(b,m,rg):
    old=b.s['LID_CONTROLS'];new=m.s['LID_CONTROLS']
    require(new[:len(old)]==old,'existing controls changed')
    added=new[len(old):]
    if not rg:
        require(not added,'extra LID controls')
        return
    names={m.lid[k][0]['control'] for k in rg}
    require(len(names)==1 and names.isdisjoint({v[0] for v in old}),'expected one new RG control')
    name=next(iter(names))
    require(len(added)==3 and added[0]==[name,'RG'],'RG control count')
    for row,layer,v in [(added[1],'SURFACE',[150/m.mm,.1,0,0,0]),
                        (added[2],'SOIL',[500/m.mm,.45,.25,.1,15/m.mm,10,90/m.mm])]:
        require(row[:2]==[name,layer] and len(row)==len(v)+2,'unexpected RG layer')
        for x,y in zip(row[2:],v):close(x,y,'RG '+layer)


def rg_parameters(p,m):
    assumptions=p['assumptions']
    names={m.lid[v['id']][0]['control'] for v in p['rows']}
    require(names=={assumptions['control']},'RG control name mismatch')
    fields(assumptions,dict(maximum_share_pct=5,maximum_unit_m2=150,increment_m2=.01,
           treatment_area_ratio=10,maximum_from_imperv_pct=60,type='RG',initial_saturation_pct=0,
           overflow_to_pervious=False,area_policy='proportional_mixed_cover'),'RG assumptions')
    fields(assumptions['surface'],dict(storage_mm=150,veg_frac=.1,roughness=0,slope_pct=0,side_slope=0),
           'RG surface assumptions')
    fields(assumptions['soil'],dict(thickness_mm=500,porosity=.45,field_capacity=.25,wilting_point=.1,
           ksat_mm_h=15,kcoeff=10,suction_mm=90),'RG soil assumptions')


def plan_ids(p,kind,start,end,flow,pilot=False):
    fields(p,dict(kind=kind,source=start[:10],source_sha256=start,input_sha256=end,
                  flow=flow,id=end[:16]),kind+' plan')
    if not pilot:
        require(p['schema']=='Flowline.storm-plan/1','plan schema')
        require(plan_hash(p)==p['plan_sha256'],'plan hash')
        close(p['removed_m2'],math.fsum(v['removed_m2'] for v in p['rows']),'plan removal')
        if kind!='deseal':
            require(p['units']==sum(v.get('units',0) for v in p['rows']),'plan RG counts')
    close(p['area_m2'],math.fsum(v['area_m2'] for v in p['rows']),'plan footprint total')
    require(0<p['area_m2']<=number(p['budget_m2'])+1e-7,'over budget')
    for v in p['rows']:
        require(v['id'] not in p['protected'] and
                v['area_m2']<=p['caps_m2'].get(v['id'],p['budget_m2'])+1e-7,'plan protected/cap conflict')


def changes(b,m,p,pilot=False):
    require(b.weather==m.weather,'different rain input')
    require(b.zones.keys()==m.zones.keys(),'zone IDs')
    for section in set(b.s)|set(m.s):
        if section not in ['SUBCATCHMENTS','LID_USAGE','LID_CONTROLS']:
            require(b.s.get(section,[])==m.s.get(section,[]),'unintended INP change '+section)
    rows=index(p['rows']);kind=p['kind']
    require(rows and rows.keys()<=b.zones.keys() and kind in ['mixed','rg','deseal'],'unknown zone or measure')
    methods={k:v.get('method',kind) for k,v in rows.items()}
    require(set(methods.values())==({'deseal','rg'} if kind=='mixed' else {kind}),'methods do not match plan')
    rg={k for k,v in methods.items() if v=='rg'}
    old=b.s['LID_USAGE'];added=m.s['LID_USAGE'][len(old):]
    require(m.s['LID_USAGE'][:len(old)]==old and len(added)==len(rg)
            and {r[0] for r in added}==rg,'extra, missing or altered deployments')
    updates=[];summary={}
    for k,q in b.zones.items():
        t=m.zones[k]
        require(q[:3]+q[4:]==t[:3]+t[4:],k+' hydrology edited outside specified field')
        if k not in rows:
            require(t==q and b.lid.get(k)==m.lid.get(k),k+' unlisted edit')
            continue
        a=rows[k];before=b.percent[k];after=m.percent[k];method=methods[k]
        pre=b.net[k]*before/100;post=m.net[k]*after/100
        removed=pre-post
        require(removed>0 and a['protected'] is False and k not in p['protected'],k+' protected or no change')
        if method=='rg':
            require(not b.lid.get(k) and len(m.lid[k])==1 and t==q,k+' illegal RG edit')
            row=m.lid[k][0]
            n=row['units'];footprint=n*row['unit_area']
            require(0<row['unit_area']<=150+1e-8 and footprint<=.05*b.area[k]+1e-6,
                    k+' RG footprint exceeds bounds')
            max_rg=min(.05*b.area[k],p['caps_m2'].get(k,math.inf))
            close(a['available_m2'],math.floor(max_rg*100+1e-8)/100,k+' RG capacity')
            close(footprint,round(footprint,2),k+' RG increment')
            require(row['ret']==row['width']==row['saturation']==0 and 0<row['feed']<=60+1e-7,
                    k+' RG operation')
            imperv_treated=post*row['feed']/100
            close(imperv_treated,min(10*footprint,.6*post),k+' feed area')
            close(removed,footprint*before/100,k+' equivalent RG change')
            fields(a,dict(units=n,unit_area_m2=row['unit_area'],width_m=0,to_pervious=0,
                          initial_saturation_pct=0,from_imperv_pct=row['feed'],
                          nonlid_after_m2=m.net[k],lid_after_m2=m.area[k]-m.net[k],
                          impervious_after_m2=post,treated_impervious_m2=imperv_treated),k+' RG')
            result=dict(units=n,unit_area_m2=row['unit_area'],from_imp_pct=row['feed'],
                        treated_m2=imperv_treated,control=row['control'])
        else:
            require(after<before and b.lid.get(k)==m.lid.get(k),k+' bad deseal change')
            close(a['available_m2'],min(pre,p['caps_m2'].get(k,math.inf)),k+' deseal capacity')
            footprint=b.net[k]*(before-after)/100
            close(footprint,removed,k+' actual area')
            fields(a,dict(converted_pct=100*removed/pre),k+' converted')
            updates.append((*b.fields[k][:2],m.fields[k][2]))
            result={}
        require(0<footprint<=number(a['available_m2'])+1e-7,k+' unavailable')
        fields(a,dict(area_m2=footprint,removed_m2=removed,model_m2=b.area[k],impervious_m2=pre,
                      nonlid_m2=b.net[k],lid_m2=b.area[k]-b.net[k],before=before,after=after,
                      reduction_pp=before-after,coverage_pct=100*footprint/b.area[k]),k)
        summary[k]=dict(method=method,area_m2=footprint,removed_m2=removed,before=before,after=after,**result)
    controls(b,m,rg)
    if rg:rg_parameters(p if kind=='rg' else p['stages'][1],m)
    mid=b.text
    for begin,end,value in sorted(updates,reverse=True):mid=mid[:begin]+value+mid[end:]
    if not rg:require(mid==m.text,'unexpected byte change in deseal INP')
    else:require(m.text.startswith(mid.rstrip()+'\n'),'unexpected byte change before RG append')
    interim=sha(mid.encode('utf8'))
    if kind=='mixed':
        stages=p['stages']
        require(len(stages)==2,'wrong stage count')
        for part,method,x,y in zip(stages,['deseal','rg'],[b.sha,interim],[interim,m.sha]):
            expected=[{k:v for k,v in r.items() if k!='method'} for r in rows.values() if r['method']==method]
            require(index(part['rows'])==index(expected),'stage row mismatch')
            plan_ids(part,method,x,y,m.flow)
    plan_ids(p,kind,b.sha,m.sha,m.flow,pilot)
    return dict(rows=summary,stage1_sha256=interim if kind=='mixed' else None,
                area_m2=math.fsum(v['area_m2'] for v in summary.values()),
                removed_m2=math.fsum(v['removed_m2'] for v in summary.values()))


def hydraulic(m,x,qa):
    rpt=x['report'];a=qa['audit']
    fields(qa,dict(routing_pct=rpt['routing_pct'],sampled_flood_m3=integral(x['flood'],x['step'],x['unit']),
                   flood_peak=max(x['flood']),outflow_peak=max(x['outflow'])),'hydraulics')
    fields(a,dict(flow=m.flow,step_s=x['step'],rain_mm=rpt['rain_mm'],routing_pct=rpt['routing_pct'],
                flood_loss_m3=rpt['flood_loss_m3'],not_converging_pct=rpt['nonconverging_pct']),'audit')
    require(a['ok'] is True and not a['errors'] and not qa['issues'],'unresolved hydraulic issues')
    if rpt['nonconverging_pct']:
        require(any(v['code']=='nonconvergence' for v in a['warnings']),'missing convergence caution')


def stats(m,x):
    rpt=x['report'];q=x['q'];peak=max(q);i=q.index(peak)
    return dict(source=m.sha[:10],flow=x['unit'],peak=peak,peak_time=x['dates'][i],peak_report=i+1,
                volume_m3=rpt['volume_m3'],sampled_volume_m3=integral(q,x['step'],x['unit']),
                volume_quantum_m3=rpt['volume_quantum_m3'],rain_mm=rpt['rain_mm'],
                continuity_pct=rpt['continuity_pct'],n=x['n'],step_s=x['step'],
                first=x['dates'][0],last=x['dates'][-1])


def evidence(m,x):
    rpt=x['report']
    return dict(**stats(m,x),inp_sha256=m.sha,out_sha256=x['out_sha256'],weather_sha256=m.weather,
                nonconverging_pct=rpt['nonconverging_pct'],routing_pct=rpt['routing_pct'],
                flood_loss_m3=rpt['flood_loss_m3'],outflow_peak=max(x['outflow']))


def assess(b,baseline,m,x,o,summary):
    require(x['dates']==baseline['dates'] and x['rain']==baseline['rain'] and
            x['unit']==baseline['unit'] and x['report']['rain_mm']==baseline['report']['rain_mm'],
            'different timing, units or precipitation')
    seen=set(summary['rows'])
    for k,v in x['sub'].items():
        aa=baseline['sub'][k]
        require(aa['rain']==v['rain'],k+' subcatchment weather')
        if k not in seen and not any(q[1].casefold()==k.casefold() for q in b.zones.values()):
            require(aa['q']==v['q'],k+' unexplained runoff change')
        if k in seen:
            row=summary['rows'][k]
            for name,raw in [('reference',baseline),('design',x)]:
                r=raw['report']['sub'][k]
                row[name]=dict(peak_saved=max(raw['sub'][k]['q']),peak_rpt=number(r[6]),
                               runoff_mm=number(r[4])*m.mm,rain_mm=number(r[0])*m.mm,
                               volume_est_from_rpt_depth_m3=number(r[4])*m.mm*m.area[k]/1000)
            if row['method']=='rg':
                table=x['report']['lids'][k,row['control']]
                mm=[v*m.mm for v in table[:7]]
                close(mm[5],50,'RG initial storage',.006*m.mm)
                require(abs(table[7])<5 and mm[0]>0,'RG continuity or no inflow')
                close((mm[0]+mm[5])*(1-table[7]/100),sum(mm[1:5])+mm[6],
                      'LID Performance Summary balance',.04*m.mm+.000051*(mm[0]+mm[5]))
                row['lid_rpt']=dict(zip(['inflow_mm','evap_mm','infil_mm','surface_mm','drain_mm',
                                          'initial_mm','final_mm','balance_pct'],mm+[table[7]]))
    s=o['score'];u=stats(b,baseline);v=stats(m,x)
    fields(s['baseline'],u,'baseline')
    fields(s['design'],v,'design')
    peak=u['peak']-v['peak'];vol=u['volume_m3']-v['volume_m3']
    fields(s,dict(kind=s['plan']['kind'],id=m.sha[:16],input_sha256=m.sha,source_sha256=b.sha,
                  area_m2=summary['area_m2'],peak_drop=peak,volume_drop_m3=vol,
                  peak_reduction_pct=100*peak/u['peak'],volume_reduction_pct=100*vol/u['volume_m3']),'score')
    require(s['eligible'] is True,'selected option is not eligible')
    hydraulic(m,x,o['hydraulic'])
    return dict(**evidence(m,x),peak_drop=peak,volume_drop_m3=vol,**summary)
