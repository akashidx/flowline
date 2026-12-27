"""Extract RG design inputs and per-footprint SWMM 5.1 report balances.

Both arguments are already decoded text. No paths, solver calls or inferred
construction layers. The caller is responsible for pairing a report with the
exact INP that generated it. See README.md for provenance and field meanings.
"""
from collections import defaultdict
from math import fsum, isfinite
import re

__all__ = ['analyze']
_TERMS = ('inflow','evap','infil','surface','drain','initial','final')
_SI = {'LPS','CMS','MLD'}
_US = {'CFS','GPM','MGD'}
_HEAD = re.compile(r'^\[\s*([^\]]+?)\s*\]')
_FIELD = re.compile(r'"([^"]*)"|([^;\s"]+)')
_NUMERIC = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?')
_LAYER = {
    'SURFACE': ('storage_mm','veg_frac','roughness','slope_pct','side_slope'),
    'SOIL': ('thickness_mm','porosity','field_capacity','wilting_point',
             'ksat_mm_h','kcoeff','suction_mm'),
}


def _sections(text):
    rows=defaultdict(list)
    current=''
    for lineno,line in enumerate(text.lstrip('\ufeff').splitlines(),1):
        raw=line.lstrip()
        if not raw or raw.startswith(';'):
            continue
        if raw.startswith('['):
            header=_HEAD.match(raw)
            current=header[1].strip().upper() if header else ''
            current={'LID_CONTROL':'LID_CONTROLS','SUBCATCHMENT':'SUBCATCHMENTS',
                     'OPTION':'OPTIONS'}.get(current,current)
            continue
        if current not in ('OPTIONS','LID_CONTROLS','LID_USAGE','SUBCATCHMENTS'):
            continue
        fields=[]
        for match in _FIELD.finditer(line):
            if ';' in line[fields[-1][1] if fields else 0:match.start()]:
                break
            fields.append((match[1] if match[1] is not None else match[2],match.end()))
        if fields:
            rows[current].append((lineno,[v for v,_ in fields]))
    return rows


def _finite(n):
    return n if isfinite(n) else None


def _value(tokens,i,scale=1.,*,positive=False,limit=None,negative=False):
    if scale is None or i>=len(tokens) or not _NUMERIC.fullmatch(tokens[i]):
        return None
    try:n=float(tokens[i])*scale
    except (ValueError,OverflowError):return None
    if not isfinite(n) or (not negative and n<0) or (positive and n<=0):
        return None
    if limit is not None and n>limit:return None
    return n


def _total(numbers):
    seq=list(numbers)
    if any(n is None for n in seq):return None
    try:return _finite(fsum(seq))
    except (ValueError,OverflowError):return None


def _parse_layer(name,records,depth_factor,issue):
    keys=_LAYER[name]
    layer={k:None for k in keys}
    if len(records)!=1:
        issue('layer_count',f'{name} 层缺失或重复。',f'Missing or duplicate {name} layer.',
              records[0][0] if records else None)
        return layer,False
    line,tokens=records[0]
    layer['line']=line
    for i,k in enumerate(keys,2):
        scaled=k.endswith('_mm') or k=='ksat_mm_h'
        bounded=k in ('veg_frac','porosity','field_capacity','wilting_point')
        v=_value(tokens,i,depth_factor if scaled else 1.,positive=k in ('thickness_mm','porosity','ksat_mm_h'),
                 limit=1 if bounded else None)
        if k=='veg_frac' and v==1:v=None
        layer[k]=v
    valid=all(layer[k] is not None for k in keys)
    if not valid:
        issue('layer_value',f'{name} 层参数缺失、越界或单位不明。',f'Invalid or missing {name} parameter or units.',line)
    if name=='SOIL':
        wp,fc,por=(layer[k] for k in ('wilting_point','field_capacity','porosity'))
        if all(v is not None for v in (wp,fc,por)) and not wp<fc<por:
            valid=False
            issue('soil_order','萎蔫点、田间持水量、孔隙率应依次增大。',
                  'Wilting point, field capacity and porosity must increase in that order.',line)
    return layer,valid


def _label_key(s):
    return ' '.join(s.upper().split())


def _report_values(line):
    # SWMM 5.1.010 writes two names with MINIMUM widths of 16. Long names
    # expand the line. Read the fixed-width numeric tail from the right.
    text=line.rstrip()
    if len(text)>82 and text[-12:-10]=='  ':
        start=len(text)-82
        columns=[text[start+i*10:start+i*10+10].strip() for i in range(7)]
        columns.append(text[-10:].strip())
        if all(re.fullmatch(r'[-+]?\d+\.\d\d',c) for c in columns):
            return text[:start].strip(),columns
    # Also accept a whitespace-normalised extract with the full column header.
    parts=text.rsplit(None,8)
    if len(parts)==9:return parts[0].strip(),parts[1:]
    return '',[]


def _water(mm,m3,error,source):
    residual=_total([m3['initial'],m3['inflow']]+[-m3[k] for k in ('evap','infil','surface','drain','final')])
    return dict(mm=mm,m3=m3,error_pct=error,residual_m3=residual,source=source)


def _balance(row,area):
    """Validate the printed balance allowing each original column ±0.005."""
    line,tokens,unit=row
    values=[_value(tokens,i,negative=i==7) for i in range(8)]
    if any(v is None for v in values):return None,'report_number'
    vol=values[:7]
    err=values[7]
    a,b=_total([vol[0],vol[5]]),_total(vol[1:5]+[vol[6]])
    if a is None or b is None:return None,'report_number'
    # RPT error = 100*(A-B)/A at full precision. When A=0 the 5.1
    # engine prints 100.00. Allow round-off of both inputs and % error.
    factor=1.-err/100
    uncertainty=.005*(2*abs(factor)+5)+.00005*(a+.01)+1e-9
    diff=abs(factor*a-b)
    if not isfinite(diff) or diff>uncertainty:return None,'report_balance'
    scale=25.4 if unit=='in' else 1.
    mm={k:v*scale for k,v in zip(_TERMS,vol)}
    m3={k:d*(area/1000.) for k,d in mm.items()}
    if not all(isfinite(n) for n in (*mm.values(),*m3.values())):
        return None,'report_number'
    water=_water(mm,m3,err,'rpt')
    water.update(line=line,unit=unit,raw=dict(zip(_TERMS,vol)))
    return water,None


def _table(report,flow,unit_system,known,required,issue):
    rows=defaultdict(list)
    if not report.strip():
        issue('no_report','未提供 RPT，只显示设计参数。','No report supplied. Design inputs only.',None,'rpt')
        return rows,'missing'
    lines=report.lstrip('\ufeff').splitlines()
    def reject(code,zh,en,number=None):
        issue(code,zh,en,number,'rpt')
        return defaultdict(list),'invalid'
    if any(re.match(r'^\s*ERROR\s+\d+\b',l,re.I) for l in lines):
        return reject('solver_error','报告含计算错误。','Solver errors in report.')
    matches=[i for i,l in enumerate(lines) if ' '.join(l.upper().split())=='LID PERFORMANCE SUMMARY']
    if len(matches)!=1:
        return reject('report_table','未找到唯一 LID 水量平衡表。','Missing or ambiguous LID performance table.')
    title=matches[0]
    flows=re.findall(r'^\s*Flow\s+Units\s*[.]+\s*(\w+)\s*$',report,re.I|re.M)
    if unit_system is None or any(v.upper()!=flow for v in flows):
        return reject('report_units','报告与工程流量单位不一致或不明。','Unknown or conflicting flow units.',title+1)
    start=None
    for i in range(title+3,min(title+15,len(lines))):
        words=lines[i].lower().split()
        if words[:3]!=['subcatchment','lid','control']:continue
        if lines[i-2].lower().split()!=['total','evap','infil','surface','drain','initial','final','continuity']:continue
        if lines[i-1].lower().split()!=['inflow','loss','loss','outflow','outflow','storage','storage','error']:continue
        unit='mm' if unit_system=='SI' else 'in'
        if words[3:]!=[unit]*7+['%']:
            return reject('report_units','水深单位与工程不符。','LID report depth units do not match the project.',i+1)
        start=i+1
        break
    if start is None:
        return reject('report_header','无法确认水量平衡表列顺序。','Unrecognized balance columns.',title+1)
    in_table=False
    for i in range(start,len(lines)):
        line=lines[i].strip()
        if not line:
            if in_table:break
            continue
        if line.startswith('***'):break
        if set(line)=={'-'}:
            if in_table:break
            continue
        in_table=True
        labels,values=_report_values(lines[i])
        words=labels.upper().split()
        choices=[(' '.join(words[:n]),' '.join(words[n:])) for n in range(1,len(words))]
        matched=[key for key in choices if key in known]
        if len(matched)!=1:
            return reject('report_id','报告对象与本工程不符，或名称无法唯一拆分。',
                          'Unmatched or ambiguous report object IDs.',i+1)
        if matched[0] in required:rows[matched[0]].append((i+1,values,unit))
    return rows,'parsed'


def _rollup(uses):
    """Return None rather than a partial or zero-filled sum."""
    count=sum(u['count'] for u in uses) if all(u['count'] is not None for u in uses) else None
    area=_total(u['area_m2'] for u in uses)
    result=dict(count=count,area_m2=area,water=None)
    if not uses or not area or not all(u['water'] for u in uses):return result
    if len(uses)==1:
        result['water']=uses[0]['water']
        return result
    m3={k:_total(u['water']['m3'][k] for u in uses) for k in _TERMS}
    if any(v is None for v in m3.values()):return result
    mm={k:(v/area)*1000. for k,v in m3.items()}
    if not all(isfinite(v) for v in mm.values()):return result
    w=_water(mm,m3,None,'aggregate')
    basis=_total([m3['initial'],m3['inflow']])
    if basis and w['residual_m3'] is not None:
        w['error_pct']=_finite((w['residual_m3']/basis)*100.)
    result['water']=w
    return result


def analyze(inp: str, report: str='') -> dict:
    """Return RG controls, active uses, metrics in m²/mm/m³ and diagnostics.

    Missing or ambiguous balances remain None, including incomplete aggregates.
    Issues identify INP or RPT and the one-based line when available.
    """
    if not isinstance(inp,str) or not isinstance(report,str):
        raise TypeError('Expected decoded INP and RPT text')
    raw=_sections(inp)
    issues=[]
    def issue(code,zh,en,line=None,source='inp'):
        issues.append(dict(code=code,zh=zh,en=en,line=line,source=source))

    opts=[t[1].upper() if len(t)>1 else '' for _,t in raw['OPTIONS'] if t[0].upper()=='FLOW_UNITS']
    flow=opts[0] if len(set(opts))==1 else None
    if not opts:
        flow='CFS'
        issue('default_flow_units','未指定 FLOW_UNITS，按 SWMM 默认 CFS 处理。',
              'FLOW_UNITS omitted. Applying the SWMM default CFS.')
    system='SI' if flow in _SI else 'US' if flow in _US else None
    if not system:
        issue('flow_units','FLOW_UNITS 无效或冲突，无法换算尺寸。','Invalid or conflicting FLOW_UNITS. Dimensions unavailable.')
    depth,foot,square,land={'SI':(1.,1.,1.,10000.),'US':(25.4,.3048,.09290304,4046.8564224)}.get(system,(None,)*4)
    subs=defaultdict(list)
    for n,t in raw['SUBCATCHMENTS']:
        subs[_label_key(t[0])].append((t[0],_value(t,3,land,positive=True),n))
    definitions=defaultdict(list)
    layers=defaultdict(lambda:defaultdict(list))
    for n,t in raw['LID_CONTROLS']:
        if len(t)<2:continue
        key=_label_key(t[0])
        kind=t[1].upper()
        if kind in (*_LAYER,'STORAGE','DRAIN','DRAINMAT','PAVEMENT'):
            layers[key][kind].append((n,t))
        elif kind in ('RG','BC','IT','PP','RB','RD','GR','VS'):
            definitions[key].append((n,t[0],kind))

    controls={}
    for cid,entries in definitions.items():
        rg=[e for e in entries if e[2]=='RG']
        if not rg:continue
        n,label,_=rg[0]
        surface,sok=_parse_layer('SURFACE',layers[cid]['SURFACE'],depth,issue)
        soil,kok=_parse_layer('SOIL',layers[cid]['SOIL'],depth,issue)
        if len(entries)>1:issue('duplicate_control','设施编号重复。','Duplicate LID control ID.',n)
        extra=sorted(set(layers[cid]).difference(_LAYER))
        if extra:
            issue('unsupported_layer','RG 含额外构造层，请核对设施类型。','Extra layers on an RG control. Check the design type.',layers[cid][extra[0]][0])
        controls[cid]=dict(id=label,type='RG',line=n,surface=surface,soil=soil,
                           valid=len(entries)==1 and sok and kok and not extra,uses=[])

    uses=[]
    known=set()
    by_key=defaultdict(list)
    by_sub=defaultdict(list)
    all_area=defaultdict(list)
    all_imperv=defaultdict(list)
    for n,t in raw['LID_USAGE']:
        if len(t)<2:continue
        sub,cid=_label_key(t[0]),_label_key(t[1])
        copies=_value(t,2,limit=2147483647)
        if copies==0:
            if cid in controls:issue('inactive','数量为零，已排除停用的部署。','Zero units. Inactive deployment excluded.',n)
            continue
        known.add((sub,cid))
        count=int(copies) if copies is not None and copies.is_integer() else None
        unit_area=_value(t,3,square,positive=True)
        area=_finite(count*unit_area) if count and unit_area else None
        incoming=_value(t,6,limit=100)
        if area is not None:all_area[sub].append(area)
        if incoming is not None:all_imperv[sub].append(incoming)
        ctrl=controls.get(cid)
        if ctrl is None:continue
        width=_value(t,4,foot)
        saturation=_value(t,5,limit=100)
        routing=_value(t,7,limit=1)
        to_pervious=bool(routing) if routing in (0,1) else None
        sub_label,sub_area,_=subs[sub][0] if len(subs[sub])==1 else (t[0],None,None)
        share=_finite(area/sub_area*100.) if area and sub_area else None
        valid=ctrl['valid']
        if not sub_area:
            issue('subcatchment','分区缺失、重复或面积无效。','Missing or duplicate subcatchment, or invalid area.',n)
            valid=False
        if None in (count,unit_area,area,width,saturation,incoming,to_pervious):
            issue('usage_value','部署数量、尺寸或百分数无效。','Invalid deployment count, dimensions or percentage.',n)
            valid=False
        use=dict(line=n,subcatchment=sub_label,control=ctrl['id'],count=count,
                 unit_area_m2=unit_area,area_m2=area,subcatchment_area_m2=sub_area,
                 share_pct=share,width_m=width,init_sat_pct=saturation,from_imperv_pct=incoming,
                 to_pervious=to_pervious,valid=valid,water=None)
        uses.append(use)
        ctrl['uses'].append(use)
        by_key[(sub,cid)].append(use)
        by_sub[sub].append(use)

    for sub,group in by_sub.items():
        footprint=_total(all_area[sub])
        share=_total(all_imperv[sub])
        capacity=group[0]['subcatchment_area_m2']
        if (capacity and (footprint is None or footprint>capacity*1.001)) or (share is not None and share>100.1):
            issue('usage_total','该区 LID 总面积或承接比例超限。','Combined LID area or run-on fraction exceeds its limit.',group[0]['line'])
            for use in group:use['valid']=False

    report_status='not_applicable'
    if uses:
        rows,report_status=_table(report,flow,system,known,by_key,issue)
        for key,matches in by_key.items():
            if len(matches)!=1:
                issue('ambiguous_usage','同区同设施重复部署，无法唯一关联报告行。',
                      'Repeated control within one catchment. Report association is ambiguous.',matches[0]['line'])
                continue
            use=matches[0]
            if not use['valid'] or report_status!='parsed':continue
            found=rows.get(key,())
            if len(found)!=1:
                issue('report_row','缺失或重复的水量平衡报告行。','Missing or duplicate balance row.',
                      found[0][0] if found else None,'rpt')
                continue
            water,err=_balance(found[0],use['area_m2'])
            if err:
                issue(err,'报告数值无效，或与连续性误差不符。','Invalid report number or inconsistent continuity error.',found[0][0],'rpt')
                continue
            # For an RG, soil water is the only initial store. Site input
            # saturation spans wilting point through porosity (lid.c, 5.1.010).
            soil=controls[key[1]]['soil']
            wp=soil['wilting_point']
            expected=soil['thickness_mm']*(wp+(soil['porosity']-wp)*(use['init_sat_pct']/100.))
            display_half_step=.005*(25.4 if water['unit']=='in' else 1.)
            if abs(water['mm']['initial']-expected)>display_half_step+1e-7:
                issue('initial_storage','报告初储量与 RG 土层初始状态不一致。','Initial storage disagrees with RG soil and saturation inputs.',found[0][0],'rpt')
                continue
            use['water']=water
        if report_status=='parsed':
            verified=sum(u['water'] is not None for u in uses)
            report_status='complete' if verified==len(uses) else 'partial' if verified else 'invalid'

    for ctrl in controls.values():
        ctrl.update(_rollup(ctrl['uses']))
    return dict(flow_units=flow,unit_system=system,report_status=report_status,
                controls=list(controls.values()),uses=uses,issues=issues,**_rollup(uses))
