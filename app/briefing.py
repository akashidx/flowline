"""Bilingual text-only captions for Atlas sheet IDs.

Only model numbers, counts and trusted unit labels enter the returned text.
Do not include display names, paths, IDs, notes or user-supplied markup.
"""
from math import fsum, isfinite
from datetime import date, timedelta

__all__ = ['describe']

_SI = {'LPS','CMS','MLD'}
_US = {'CFS','GPM','MGD'}
_FLOWS = _SI | _US
_KEYS = ['01-Catchments','02-Impervious','03-Slope','04-Runoff','05-Overflow',
         '06-Fill','07-Hydrograph','08-Comparison','09-Landscape','10-Rainfall','11-Event']


def _text(cn, en, note, detail):
    return {'caption':[cn,en], 'desc':[note,detail]}


def _missing():
    return _text('暂无可核对的指标','No verified metrics',
                 '该页数据缺失或无效，请核对工程与对应的模拟输出。',
                 'Check model inputs and the matching simulation output.')


def _num(x, limit=None):
    if isinstance(x,bool):return None
    try:v=float(x)
    except (ValueError,TypeError,OverflowError):return None
    if not isfinite(v) or v<0 or (limit is not None and v>limit):return None
    return v


def _sum(seq):
    try:
        x=fsum(seq)
        return x if isfinite(x) else None
    except (ValueError,TypeError,ArithmeticError):
        return None


def _fmt(x, precision=3):
    if not x:return '0'
    if x>=1e8 or abs(x)<10**-precision:return f'{x:.4g}'
    return f'{x:,.{precision}f}'.rstrip('0').rstrip('.')


def _noun(n,word):
    return f'{n:,} {word}'+('' if n==1 else 's')


def _flow(a):
    flow=getattr(a,'flow',None)
    if flow not in _FLOWS:return None
    declared=getattr(a,'u',{}).get('FLOW_UNITS','CFS').upper()
    return flow if declared==flow else None


def _shape(points):
    try:
        if len(points)<3:return False
        x0,y0=points[0]
        area=fsum((x-x0)*(v-y0)-(u-x0)*(y-y0)
                  for (x,y),(u,v) in zip(points,points[1:]))
        return isfinite(area) and area!=0
    except (ArithmeticError,ValueError,TypeError,IndexError):
        return False


def _mapped(a,keys):
    poly=getattr(a,'poly',{})
    return sum(_shape(poly.get(k,())) for k in keys)


def _land(a):
    ids=list(a.sub)
    # The atlas indexes subcatchments by ID. Duplicate or malformed records
    # cannot be silently dropped when reporting totals.
    records=getattr(a,'rows',{}).get('SUBCATCHMENTS',[])
    if (records and len(records)!=len(ids)) or len({k.upper() for k in ids})!=len(ids):
        return None,None
    areas=[_num(a.area.get(k)) for k in ids]
    total=_sum(areas) if ids else None
    if not total:return total,None
    fractions=[_num(a.imp.get(k),100) for k in ids]
    if any(v is None for v in fractions):return total,None
    if len(set(fractions))==1:return total,fractions[0]
    mean=_sum(w/total*v for w,v in zip(areas,fractions))
    return total,max(0.,min(100.,mean)) if mean is not None else None


def _footprint(a):
    total=[]
    ids={k.upper() for k in a.sub}
    for row in getattr(a,'rows',{}).get('LID_USAGE',[]):
        if len(row)<4:return None
        count=_num(row[2])
        if count is None or not count.is_integer():return None
        if count==0:continue
        if row[0].upper() not in ids:return None
        size=_num(row[3])
        if not size:return None
        total.append(count*size)
    return _sum(total)


def _input(a,n):
    ids=list(a.sub)
    count=len(ids)
    if not ids:
        return _text('未定义汇水区','No catchments defined',
                     '工程未提供可统计的汇水区输入。','No catchment inputs are available for this sheet.')
    mapped=_mapped(a,ids)
    if n==3:
        slopes=[x for k in ids if (x:=_num(a.slope.get(k))) is not None]
        if not slopes:return _missing()
        lo,hi=min(slopes),max(slopes)
        span=_fmt(lo)+'%' if lo==hi else f'{_fmt(lo)}–{_fmt(hi)}%'
        return _text(f'分区坡度 {span} · 有效 {len(slopes)}/{count} 区',
                     f'Catchment slope {span} · {len(slopes)}/{count} valid',
                     '按各区输入的平均坡度统计。出口连线仅表示模型连接。' if mapped else '按各区输入的平均坡度统计。缺少可用分区边界。',
                     'Input mean slopes. Outlet connections show model routing.' if mapped else 'Input mean slopes. No usable catchment boundaries.')
    flow=_flow(a)
    if not flow:return _missing()
    land='ha' if flow in _SI else 'ac'
    unit='m²' if flow in _SI else 'ft²'
    total,mean=_land(a)
    if n==1:
        if total is None:
            return _text(f'{count} 个汇水区 · 面积合计待核对',f'{_noun(count,"catchment")} · total unavailable',
                         '面积缺失、无效或存在重复编号，未将缺项按零处理。',
                         'Check areas and duplicate IDs. Missing areas stay unknown.')
        return _text(f'{count} 个汇水区 · 合计 {_fmt(total,4)} {land} · {mapped} 区有边界',
                     f'{_noun(count,"catchment")} · {_fmt(total,4)} {land} · {mapped} mapped',
                     '按工程输入面积求和。虚线指向分区指定的排水出口。' if mapped else '按工程输入面积求和。缺少可用边界，无法核对分区位置。',
                     'Sum of model areas. Dashed links show assigned outlets.' if mapped else 'Sum of model areas. No usable catchment boundaries.')
    lid=_footprint(a)
    footprint=f'{_fmt(lid,2)} {unit}' if lid is not None else None
    if n==2:
        cn=f'面积加权不透水率 {_fmt(mean,2)}%' if mean is not None else '不透水率待核对'
        en=f'Weighted impervious cover {_fmt(mean,2)}%' if mean is not None else 'Impervious cover unavailable'
    else:
        cn=f'透水面积占比 {_fmt(100.-mean,2)}%' if mean is not None else '透水面积占比待核对'
        en=f'Weighted pervious cover {_fmt(100.-mean,2)}%' if mean is not None else 'Pervious cover unavailable'
    cn+=' · '+('LID 占地 '+footprint if footprint else 'LID 占地待核对')
    en+=' · '+('LID '+footprint if footprint else 'LID area unavailable')
    if mean is None or footprint is None:
        return _text(cn,en,'请核对汇水区面积、不透水率与设施部署参数。','Check catchment areas, cover and LID inputs.')
    return _text(cn,en,
                 '按汇水区输入面积加权。设施占地按单元数和面积汇总，位置为示意。' if mapped else '按汇水区输入面积加权。缺少可用边界，设施位置未定位。',
                 'Weighted by input area. LID locations are schematic.' if mapped else 'Area-weighted inputs. No usable catchment boundaries.')


def _peak(a,n,key):
    if not getattr(a,'out',None):return _missing()
    if n in (5,6) and a.u.get('IGNORE_ROUTING','').upper()=='YES':
        return _text('已停用水力演算','Routing disabled',
                     '该模型未计算管网水力响应。','This model has no simulated hydraulic response.')
    metric=next((row for row in a.themes if row[0]==key),None)
    if metric is None:return _missing()
    unit='%' if n==6 else _flow(a)
    if not unit or unit!=metric[3]:return _missing()
    if n==4:
        keys=list(a.sub)
        cn,en='分区径流峰值','Peak catchment runoff'
        noun='区'
        note='各区分别取报告时刻最大值。峰值可发生在不同时刻，不能直接相加。'
        detail='Each catchment peaks independently. Do not add the peaks.'
        mapped=_mapped(a,keys)
    elif n==5:
        keys=list(a.nodes)
        cn,en='节点溢流峰值','Peak node flooding'
        noun='个节点'
        note='仅统计节点报告时刻流量。不能据此推断积水深度或范围。'
        detail='Sampled node rates do not describe inundation extent.'
        mapped=sum(k in a.xy for k in keys)
    else:
        keys=[k for k,value in a.links.items() if value[0]=='CONDUITS']
        cn,en='管道最高充满度','Peak conduit fullness'
        noun='条管段'
        note='报告时刻过水面积与满管面积之比。是否超压还需复核节点水头。'
        detail='Sampled wetted area divided by full cross-sectional area.'
        mapped=sum(k in a.pipes for k in keys)
    allowed={k.upper() for k in keys}
    values={str(k).upper():_num(v) for k,v in metric[4].items()}
    valid=[x for k,x in values.items() if k in allowed and x is not None]
    if not valid or len(allowed)!=len(keys) or len(values)!=len(metric[4]):return _missing()
    maximum=max(valid)
    ties=valid.count(maximum)
    shown=_fmt(maximum,2 if n==6 else 3)+('' if n==6 else ' ')+unit
    if maximum==0:
        cn+='均为 '+shown
        en+=' · all '+shown
    else:
        cn+=' '+shown
        en+=' '+shown
        if ties>1:
            cn+=f' · {ties} {noun}并列'
            en+=f' · {ties} tied'
    cn+=f' · 有值 {len(valid)}/{len(keys)}'
    en+=f' · {len(valid)}/{len(keys)} reported'
    if n==6 and maximum>100.00001:
        note='报告过水面积比超过 100%，请核对断面参数及报告单位。'
        detail='Area ratio exceeds 100%. Check geometry and units.'
    if not mapped:
        note+='缺少平面定位。'
        detail='Only saved peaks are compared. No map positions.'
    return _text(cn,en,note,detail)


def _series(values):
    if not values:return None
    result=[_num(v) for v in values]
    return None if any(v is None for v in result) else result


def _hydro(a):
    flow=_flow(a)
    values=_series(a.hydro)
    if not flow or not values or not a.out:return _missing()
    peak=max(values)
    rain=_series(a.rain)
    cn=f'系统径流峰值 {_fmt(peak)} {flow}'
    en=f'Peak system runoff {_fmt(peak)} {flow}'
    if rain and len(rain)==len(values) and a.u.get('IGNORE_RAINFALL','').upper()!='YES':
        rate=_fmt(max(rain))+' '+('mm/h' if flow in _SI else 'in/h')
        cn+=' · 最大雨强 '+rate
        en+=' · peak rain '+rate
    else:
        cn+=' · 雨强不可用'
        en+=' · rain rate unavailable'
    count=values.count(peak) if peak else 0
    if count>1:
        return _text(cn,en,f'系统径流有 {count} 个报告时刻并列最高。内部计算步峰值可能更高。',
                     f'{count} runoff samples tied. Internal peaks may be higher.')
    return _text(cn,en,'取系统报告时刻最大值。径流和雨强峰值可能异时出现。',
                 'Runoff and rain peaks may occur at different saved times.')


def _compare(a):
    r=a.compare
    if not r or r.get('ok') is not True:
        return _text('暂无可比方案','No compatible pair',
                     '需提供通过时段、单位及模型一致性检查的基准和设计结果。',
                     'Check baseline, design, units and simulation periods.')
    flow=r.get('flow')
    if flow not in _FLOWS or flow!=_flow(a):return _missing()
    peak=r['system']['runoff']['peak']
    base,design=_num(peak['base']),_num(peak['design'])
    if base is None or design is None:return _missing()
    metric=f'{_fmt(base)} → {_fmt(design)} {flow}'
    cn='系统径流峰值 '+metric
    en='Peak runoff '+metric
    if base==design:
        cn+=' · 持平'
        en+=' · unchanged'
    elif base>0:
        pct=100.*((base-design)/base)
        if isfinite(pct):
            value=_fmt(abs(pct),2)+'%'
            cn+=' · '+('下降 ' if pct>0 else '增加 ')+value
            en+=' · '+('down ' if pct>0 else 'up ')+value
    if not base:
        return _text(cn,en,'左为基准，右为设计，均取系统报告时刻峰值。基准为零，无法计算比例。',
                     'Base to design. A zero baseline has no percentage change.')
    return _text(cn,en,'从基准到设计，分别取系统径流报告时刻最大值。此处比较峰值。',
                 'Baseline to design. Compare saved system runoff peaks.')


def _daily(a):
    rows=a.daily
    if not rows or not _flow(a):return _missing()
    dates=[d for d,v in rows]
    if not all(isinstance(d,date) and d==dates[0]+timedelta(days=i) for i,d in enumerate(dates)):
        return _missing()
    values=_series([v for d,v in rows])
    if not values:return _missing()
    total=_sum(values)
    if total is None:return _missing()
    wet=sum(x>=.1 for x in values)
    # The daily sheet is derived from INP values. A comment naming a data
    # vendor is not evidence that those values are still unedited.
    return _text(f'{len(values)} 天 · 累计降水 {_fmt(total,2)} mm · 降水日 {wet} 天',
                 f'{_noun(len(values),"day")} · {_fmt(total,2)} mm total · {_noun(wet,"wet day")}',
                 '按当前模型日量序列汇总。日量达到 0.1 mm 计为降水日，仅用于日尺度初筛。',
                 'Model daily inputs. Wet days start at 0.1 mm.')


def _event(a):
    if not a.hourly or not a.event or not a.out:return _missing()
    flow=_flow(a)
    h=a.hourly
    depths=_series(h['values'])
    runoff=_series(a.hydro)
    if not flow or not depths or not runoff:return _missing()
    total=_sum(depths)
    if total is None:return _missing()
    cn=f'{len(depths)} 小时降水 {_fmt(total,4)} mm · 系统径流峰值 {_fmt(max(runoff))} {flow}'
    en=f'{len(depths)} h rain {_fmt(total,4)} mm · peak runoff {_fmt(max(runoff))} {flow}'
    # eventboard.recognize checks every input depth, date and station against
    # the local archive. Never infer a source from a title or filename.
    q=h.get('source') or {}
    if (q.get('source')=='NASA POWER / MERRA-2 PRECTOTCORR' and q.get('utcOffset')=='+08:00'
        and q.get('units')=='mm' and q.get('step')==60 and isinstance(h.get('first'),int)
        and isinstance(h.get('last'),int) and q.get('values',[])[h['first']:h['last']]==depths):
        return _text(cn,en,'降水取核对后的 MERRA-2 小时格点值，采用 UTC+08。径流取系统报告时刻。',
                     'Hourly MERRA-2 grid, UTC+08. Runoff uses saved samples.')
    return _text(cn,en,'降水取当前小时输入序列合计，径流取系统报告时刻最大值。',
                 'Hourly model input total and sampled system runoff peak.')


def _garden(a,key):
    g=a.garden
    if not g or key not in g['sheets']:return _missing()
    slots=list(g['sheets'])
    items=[o for o in g['controls'] if o.get('id')==g['sheets'][key]]
    if len(items)!=1:return _missing()
    control=items[0]
    if not control.get('valid') or control.get('type')!='RG':return _missing()
    units=_num(control.get('count'))
    area=_num(control.get('area_m2'))
    if not area or not units or not units.is_integer():return _missing()
    ordinal=f' {slots.index(key)+1}/{len(slots)}' if len(slots)>1 else ''
    cn=f'雨水花园{ordinal} · {int(units)} 个单元 · {_fmt(area,2)} m²'
    en=f'Rain garden{ordinal} · {_noun(int(units),"unit")} · {_fmt(area,2)} m²'
    water=control.get('water') if a.report else None
    inflow=_num(((water or {}).get('m3') or {}).get('inflow'))
    if inflow is None:
        return _text(cn,en,'仅列本类型的设计单元与占地。缺少可核对的设施水量报告。',
                     'Design footprint only. No verified LID water balance.')
    metric=_fmt(inflow,3)+' m³'
    return _text(cn+' · 总入流 '+metric,en+' · inflow '+metric,
                 '仅计本页设施。按各区报告水深和设施占地换算入流，初始存水单列。',
                 'This design only. Inflow excludes initial storage.')


def describe(a,key: str) -> dict:
    """Return caption and desc, each a [Chinese, English] text pair."""
    if not isinstance(key,str):return _missing()
    try:
        if key.startswith('12-RainGarden'):return _garden(a,key)
        if key not in _KEYS:return _missing()
        n=_KEYS.index(key)+1
        if n in (1,2,3,9):return _input(a,n)
        if n in (4,5,6):return _peak(a,n,key)
        if n==7:return _hydro(a)
        if n==8:return _compare(a)
        if n==10:return _daily(a)
        if n==11:return _event(a)
    except (TypeError,KeyError,IndexError,ValueError,AttributeError,ArithmeticError):
        # A partial or externally supplied atlas must never emit a made-up zero.
        return _missing()
    return _missing()
