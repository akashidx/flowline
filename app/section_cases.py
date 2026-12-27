"""One-zone RG section sweep from a verified automatic design or inlet trial.

All dimensions exposed by this API are in mm. The source INP and its non-target
deployments are never edited in place. The caller owns the isolated Search worker.
"""
from __future__ import annotations
import math
import re
import hydraulic_qa
import intake_runs
import lid_report
import lid_variant as rg
import scenario
import source_intake
from plan_session import digest, flood_ok, guard

__all__=['inspect','change','run']
CLONE='FL_RG_SEC'


def _same(a,b):
    return (type(a) in (int,float) and abs(a)<=1.e15 and math.isfinite(a) and
            math.isclose(a,b,rel_tol=1.e-13,abs_tol=1.e-10))


def _millimetres(x):
    guard(type(x) in (int,float) and 1.e-100<=x<=1.e15 and math.isfinite(x),
          '收蓄高度和土层厚度须为正数，单位毫米','Height and soil depth must be positive numbers in mm')
    return float(x)


def _metric(x):
    # Remove only the floating round trip, e.g. 19.6850393700787 in back to 500 mm.
    return float(format(x,'.14g'))


def _locate(text,zone):
    """Use the source validator first, then keep absolute offsets into the original text."""
    info=source_intake.inspect(text,zone)
    zone=info['zone']
    active=''
    layers={}
    used=[]
    target=None
    end=None
    offset=0
    for line in text.splitlines(keepends=True):
        body=line.partition(';')[0].rstrip('\r\n')
        head=body.lstrip('\ufeff').strip()
        if head.startswith('['):
            name=head[1:-1].strip().upper()
            active=rg.ALIAS.get(name,name)
        elif head and active in ('LID_CONTROLS','LID_USAGE'):
            matches=list(source_intake._TOKEN.finditer(body))
            tokens=[w[0] for w in matches]
            def span(i):
                return offset+matches[i].start(),offset+matches[i].end()
            if active=='LID_CONTROLS':
                key=tokens[1].upper()
                layers[key]=(tokens,span(2) if key in ('SURFACE','SOIL') else None)
                end=offset+len(line)
            else:
                used.append(tokens[0])
                if tokens[0].casefold()==zone.casefold():
                    target=span(1)
        offset+=len(line)
    guard(target and end and set(layers)=={'RG','SURFACE','SOIL'},
          '找不到唯一的自动花园定义','A unique automatic rain garden is required')
    surface,soil=layers['SURFACE'][0],layers['SOIL'][0]
    scale=rg.INCH if info['flow_units'] in rg.US else 1.
    info.update(control=rg.CONTROL,shared=len(used)>1,uses=len(used),
                unit_count=info['units'],unit_area_m2=info['garden_m2']/info['units'],
                height_mm=_metric(float(surface[2])*scale),soil_mm=_metric(float(soil[2])*scale),
                void_fraction=1.-float(surface[3]),porosity=float(soil[3]),field_capacity=float(soil[4]),
                wilting_point=float(soil[5]),conductivity_mmh=_metric(float(soil[6])*scale))
    return info,(layers,end,target,scale)


def inspect(text:str,zone:str)->dict:
    """Profile the unmodified FL_RG control at any valid selected inlet share."""
    return _locate(text,zone)[0]


def _verify(text,info,control,height,soil):
    """Independent readback, including US depth conversion and deployment identity."""
    report=lid_report.analyze(text)
    uses=report['uses']
    mine=[entry for entry in uses if entry['subcatchment'].casefold()==info['zone'].casefold()]
    controls={entry['id'].upper():entry for entry in report['controls']}
    valid=(report['flow_units']==info['flow_units'] and len(mine)==1 and len(uses)==info['uses'] and
           set(controls)=={rg.CONTROL,control} and all(c['valid'] for c in controls.values()) and
           all(u['valid'] and u['control'].upper()==(control if u is mine[0] else rg.CONTROL) for u in uses))
    if valid:
        c=controls[control]
        q=mine[0]
        valid=(q['count']==info['unit_count'] and _same(q['area_m2'],info['garden_m2']) and
               q['from_imperv_pct']==info['original_pct'] and
               _same(c['surface']['storage_mm'],height) and _same(c['soil']['thickness_mm'],soil))
    guard(valid,'构造写回或分区关联未通过核对','Section dimensions or deployment did not round-trip')


def _edit(text,info,loc,height,soil):
    layers,end,target,scale=loc
    values={}
    for column,field,request in [('SURFACE','height_mm',height),('SOIL','soil_mm',soil)]:
        request=_millimetres(request)
        if not _same(request,info[field]):
            encoded=rg._number(request/scale)
            guard(0<float(encoded) and _same(float(encoded)*scale,request),
                  '数值超出可写入精度','Dimension cannot be represented in this INP')
            values[column]=encoded
    if not values:return text,rg.CONTROL
    if info['shared']:
        # Insert a complete new definition after the last original control row.
        # The existing definition, including comments, remains byte-for-byte intact.
        clone=[]
        for layer in ('RG','SURFACE','SOIL'):
            cols=layers[layer][0].copy()
            cols[0]=CLONE
            if layer in values:cols[2]=values[layer]
            clone.append(' '.join(cols))
        sep=re.search(r'\r\n|\r|\n',text)[0]
        block=sep.join(clone)
        block=block+sep if text[:end].endswith(('\r','\n')) else sep+block
        edits=[(*target,CLONE),(end,end,block)]
        control=CLONE
    else:
        edits=[(*layers[k][1],word) for k,word in values.items()]
        control=rg.CONTROL
    result=text
    for start,stop,value in sorted(edits,reverse=True):
        result=result[:start]+value+result[stop:]
    _verify(result,info,control,height,soil)
    return result,control


def change(text:str,zone:str,height_mm:float,soil_mm:float)->str:
    """Create one variant directly from the selected INP. No edit for the original."""
    info,loc=_locate(text,zone)
    return _edit(text,info,loc,height_mm,soil_mm)[0]


def _levels(items,original):
    guard(isinstance(items,(list,tuple)) and len(items)==3,
          '每项需提供三个数值','Supply exactly three values per dimension')
    requested=[_millimetres(v) for v in items]
    values=[original if _same(v,original) else v for v in requested]
    guard(original in values and all(not _same(a,b)for i,a in enumerate(values)for b in values[i+1:]),
          '每项需提供三个不同数值，含原案数值','Each set must have three distinct values including the original')
    return values


def _baseline(expected,text,info):
    if expected is None:return
    valid=isinstance(expected,dict)
    if valid and 'input_sha256' in expected:
        valid=(expected['input_sha256']==digest(text) and
               all(k not in expected or _same(expected[k],info[field])for k,field in
                   [('pct','original_pct'),('equivalent_m2','equivalent_m2')]))
    elif valid:
        valid=expected.get('source')==digest(text)[:10] and expected.get('flow')==info['flow_units']
    guard(valid,'原案与接水试算输入不符','The original and selected inlet trial do not match')


def _check_result(row,expected,info):
    if expected is None:return
    if 'input_sha256' in expected:
        reference=expected
    else:
        flow=info['flow_units']
        peak=expected.get('peak')
        reference=dict(peak_lps=peak*scenario._TO_CMS[flow]*1000 if type(peak)in(float,int)and abs(peak)<1.e15 else None,
                       runoff_m3=expected.get('volume_m3'))
    def match(k,tolerance):
        x=reference.get(k)
        return (type(x) in (float,int) and abs(x)<1.e20 and math.isfinite(x) and
                math.isclose(x,row[k],rel_tol=tolerance,abs_tol=1.e-9))
    guard(match('peak_lps',1.e-7) and match('runoff_m3',1.e-8) and
          all(k not in reference or match(k,1.e-8) for k in
              ('rain_mm','inflow_m3','surface_m3','infil_m3','evap_m3','initial_m3','storage_m3','error_pct')),
          '构造原案复算读数与已选档位不符，请重新试算','Original metrics differ from the selected inlet trial. Rerun it first')


def run(worker,text:str,zone:str,heights,soils,expected=None):
    """Nine runs, in given soil-major order. Pass the selected intake row as expected."""
    info,loc=_locate(text,zone)
    _baseline(expected,text,info)
    heights=_levels(heights,info['height_mm'])
    soils=_levels(soils,info['soil_mm'])
    original=3*soils.index(info['soil_mm'])+heights.index(info['height_mm'])
    pairs=[(h,s) for s in soils for h in heights]
    cases=[_edit(text,info,loc,h,s) for h,s in pairs]
    models=[inp for inp,control in cases]
    guard(models[original]==text and len(set(models))==9,
          '九种构造未能唯一写回','Could not encode nine distinct variants')
    rows=[];headers=[];samples=[]
    for i,((height,soil),(inp,control)) in enumerate(zip(pairs,cases)):
        row,header=intake_runs.model_result(worker,inp,info['zone'],info,samples,control=control)
        row.update(height_mm=height,soil_mm=soil,key='original' if i==original else 'sample',control=control)
        if i==original:_check_result(row,expected,info)
        rows.append(row);headers.append(header)
    # intake_runs.joint assumes its final sample is the comparison baseline.
    indices=intake_runs.joint(samples[:original]+samples[original+1:]+[samples[original]])
    base=rows[original]
    origin=headers[original]
    guard(base['input_sha256']==digest(text),'原案输入已变动','The original input changed')
    for row,hy,(_,_,values) in zip(rows,headers,samples):
        guard(row['rain_mm']==base['rain_mm'] and row['routing']==base['routing'],
              '降雨或汇流设置不一致','Rainfall or routing settings differ')
        row['series']=[[i,values[i]] for i in indices]
        if row['flooded']:
            detected=hy['audit']['nodes']
            guard(len(detected)==row['flooded'],'报告溢流节点数不一致','Flooded node count mismatch')
            row['flooded_preview']=sorted(detected)[:5]
        qa=hydraulic_qa.compare(origin['audit'],hy['audit'])
        row.update(worse=not qa['ok'] or not flood_ok(origin,hy),worse_nodes=qa['worse_nodes'],
                   risk_notes=qa['errors'])
    return rows,models,headers
