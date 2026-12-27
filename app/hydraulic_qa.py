"""Read-only screening for Flowline's SWMM 5.1.010 design trials.

Call check(text, report, scenario_snapshot) on each run and require ok.
Call compare(base_check, candidate_check) in addition to the OUT flooding guard.
The optional allow_volume_only=True is only for a separate volume-only selector.
Do not feed a volume_only=True result to a selector ranking any kind of peak.
All results use plain JSON-compatible values. No file or network access.
"""
from datetime import datetime
from math import isfinite
import re

import scenario

_SI = {'CMS', 'LPS', 'MLD'}
_US = {'CFS', 'GPM', 'MGD'}
_SCHEMA = 'Flowline.hydraulic_qa/1'


def _message(q, code, zh, en, warn=False):
    q['warnings' if warn else 'errors'].append(dict(code=code, zh=zh, en=en))
    if not warn:
        q['ok'] = False


def node_rate_digits(flow):
    """5.1.010 Node Flooding Summary, maximum rate column, in model flow units."""
    return 3 if flow in ('CMS','MGD') else 2

def node_rate_quantum(flow):
    return 10.**-node_rate_digits(flow)

def _number(v, signed=False):
    if isinstance(v, bool):
        raise ValueError
    x = float(v)
    if not isfinite(x) or (x < 0 and not signed) or abs(x) > 1e24:
        raise ValueError
    return x


def _interval(value):
    # SWMM's rain gage recording interval accepts H:MM[:SS] or decimal HOURS.
    seconds = scenario._clock(value) if ':' in value else round(3600 * _number(value))
    if not 0 < seconds <= 366 * 86400:
        raise ValueError
    return seconds


def _sampling(q, rows, snap, allow_volume_only):
    timing = snap['timing']
    step = timing['step_s']
    if type(step) is not int or step <= 0 or not snap.get('ok'):
        raise ValueError
    q['step_s'] = step
    gauges = {}
    for row in rows['RAINGAGES']:
        if row[0].casefold() in gauges:
            raise ValueError
        gauges[row[0].casefold()] = row
    used = {r[1].casefold() for r in rows['SUBCATCHMENTS']}
    intervals = [_interval(gauges[k][2]) for k in used]
    short, long = min(intervals), max(intervals)
    q['rain_step_s'], q['max_rain_step_s'] = short, long
    daily = long >= 86400
    suggestion = min(21600, short // 2) if short >= 86400 else min(300, max(1, short // 2))
    q['recommended_step_s'] = suggestion
    start, first, last, end = [datetime.fromisoformat(timing[k])
                                for k in ('sim_start', 'first', 'last', 'sim_end')]
    if ((first-start).total_seconds() > step + 1 or (end-last).total_seconds() > step + 1
            or first < start or last > end or first >= last or timing['n'] < 2):
        _message(q, 'report_window', '报告时段未完整覆盖模拟。请从模拟起点开始报告，至少保留两步。',
                 'Use the full simulation window and start reporting at the simulation start. Save at least two steps.')
    elif timing.get('report_start') and datetime.fromisoformat(timing['report_start']) > start:
        _message(q, 'report_start', '报告设置晚于模拟起点。首个报告仍在首个间隔内，请核对起始段。',
                 'Reporting starts late but the first sample is within one report interval. Review the start.', True)
    sampled = snap['curves']['rain_mm_h']
    if not sampled or len(sampled) != timing['n']:
        raise ValueError
    active = any(_number(r) > 0 for r in sampled)
    mm = _number(snap['report']['rain_mm'])
    runoff = _number(snap['report']['volume_m3'])
    peak = _number(snap['system']['runoff']['peak'])
    q['rain_mm'] = mm
    q['volume_only'] = daily or step > short
    if step > short:
        _message(q, 'coarse_report',
                 f'报告间隔 {step} 秒大于雨量间隔 {short} 秒，可能遗漏峰值。请将 REPORT_STEP 调至 {suggestion} 秒或更短。',
                 f'Report step ({step} s) exceeds the rain interval ({short} s). Peaks may be missed. Set REPORT_STEP to {suggestion} s or less.',
                 allow_volume_only)
    if daily:
        _message(q, 'daily_rain', '日雨量仅适合总量筛查。削峰比较需换用真实逐时或更细的降雨序列，缩短报告步长不能恢复雨峰。',
                 'Daily rainfall is for volume screening only. Use hourly or finer rainfall for peak comparison. Shorter reports cannot restore a storm peak.',
                 allow_volume_only)
    elif long >= 3600:
        _message(q, 'coarse_rain', '雨量间隔至少一小时。峰值只代表本模型的报告时刻，不能推断短历时暴雨峰值。',
                 'At least one rain interval is an hour or longer. Sampled model peaks cannot describe short storms.', True)
    if mm > 0 and not active:
        q['volume_only'] = True
        _message(q, 'sampling_gap', f'全程报告有 {mm:g} mm 降雨，保存时刻却无雨。请核对报告起点并缩短报告间隔。',
                 f'The full run received {mm:g} mm but all saved rainfall samples are zero. Check the start and shorten the report interval.')
    elif mm == 0 and active:
        _message(q, 'rain_below_resolution', '保存时刻有雨，但全程报告雨深为零。请检查单位及报告舍入。',
                 'Rain appears in the saved series but full-run rainfall rounds to zero. Check units and precision.')
    if runoff > 0 and not peak:
        q['volume_only'] = True
        _message(q, 'runoff_gap', '全程存在地表径流，保存时刻的径流却全为零。请缩短报告间隔。',
                 'Full-run surface runoff is positive but every saved runoff rate is zero. Shorten the report interval.')


def _nodes(report, flow, factor):
    part = re.search(r'(?im)^[ \t]*Node Flooding Summary[ \t]*\r?$', report)
    if not part:
        raise ValueError
    lines = report[part.end():].splitlines()
    if any(v.strip() == 'No nodes were flooded.' for v in lines[:6]):
        return {}
    bars = [i for i, v in enumerate(lines[:16]) if re.fullmatch(r'\s*-{12,}\s*', v)]
    if len(bars) != 2:
        raise ValueError
    header = ' '.join(lines[bars[0]+1:bars[1]]).lower()
    unit = 'ltr' if flow in _SI else 'gal'
    if ('flooded' not in header or flow.lower() not in header.split()
            or not re.search(r'10\^6\s+' + unit + r'\b', header)):
        raise ValueError
    pond_depth = 'depth' in header.split()
    nodes = {}
    for line in lines[bars[1]+1:]:
        if not line.strip():
            break
        key, hours, rate, day, clock, volume, pond = line.rsplit(None, 6)
        key = key.strip()
        if (not key or key in nodes or not day.isdigit() or
                not re.fullmatch(r'\d{1,2}:\d{2}', clock)):
            raise ValueError
        node = dict(hours=_number(hours), peak=_number(rate), volume_m3=_number(volume)*factor)
        if pond_depth:
            node['pond_depth_m'] = _number(pond)*(1. if flow in _SI else .3048)
        else:
            node['pond_volume_m3'] = _number(pond)*(1000. if flow in _SI else 1000.*.3048**3)
        nodes[key] = node
    if not nodes:
        raise ValueError
    return nodes


def _hydraulics(q, report, snap):
    # An outfall-only model can print a Routing Continuity table even when
    # Analysis Options says Flow Routing NO. Never certify a pipe network then.
    flow = snap['flow']
    if flow not in _SI | _US:
        raise ValueError
    q['flow'] = flow
    options = re.search(r'(?im)^[ \t]*Analysis Options[ \t]*\r?$', report)
    if not options:
        raise ValueError
    section = report[options.end():options.end()+3200]
    units = re.search(r'(?im)^[ \t]*Flow Units\s*\.+\s*(\w+)', section)
    routing = re.search(r'(?im)^[ \t]*Flow Routing\s*\.+\s*(YES|NO)\b', section)
    if not routing or not units or units[1].upper() != flow:
        raise ValueError
    q['routing'] = routing[1].upper() == 'YES'
    if re.search(r'(?im)^[ \t]*LID Drainage\s*\.+', report):
        _message(q, 'lid_drain', '总量指标取全程 Surface Runoff，不含单列的 LID Drainage。请另核对设施暗排。',
                 'The volume metric uses full-run Surface Runoff. Review separately reported LID Drainage as well.', True)
    if not q['routing']:
        _message(q, 'routing_off', '未进行管网汇流计算。仅比较地表径流，不评价节点溢流或管网安全。',
                 'Network routing is inactive. Surface runoff only. No node flooding or network safety assessment.', True)
        return
    si = flow in _SI
    factor = 1000. if si else 3785.411784
    head = re.search(r'(?im)^[ \t]*Flow Routing Continuity[ \t]+([^\r\n]+)', report)
    if not head or not re.search(r'10\^6\s+' + ('ltr' if si else 'gal') + r'\b', head[1], re.I):
        raise ValueError
    block = report[head.end():head.end()+4600]
    end = re.search(r'(?im)^[ \t]*Continuity Error \(%\)\s*\.+\s*(\S+)', block)
    if not end:
        raise ValueError
    loss = re.search(r'(?im)^[ \t]*Flooding Loss[ \t]*\.{2,}[ \t]*(\S+)[ \t]+(\S+)', block[:end.start()])
    if not loss:
        raise ValueError
    q['routing_pct'] = _number(end[1], signed=True)
    if abs(q['routing_pct']) > 5:
        _message(q, 'routing_balance', '汇流水量平衡误差超过筛查阈值 5%。请检查计算步长和管网。',
                 'Absolute routing error exceeds the 5% screen. Check routing step and network.')
    q['flood_loss_m3'] = _number(loss[2])*factor
    q['flood_loss_quantum_m3'] = .001*factor
    q['nodes'] = _nodes(report, flow, factor)
    if not q['nodes'] and q['flood_loss_m3'] > 0:
        raise ValueError
    if q['nodes']:
        _message(q, 'node_flooding', f'全程报告有 {len(q["nodes"])} 个节点溢流。请核查节点，采样值可能漏掉短时溢流。',
                 f'Full-run report shows {len(q["nodes"])} flooded node(s). Review nodes even when saved samples show no flooding.', True)
    convergence = re.search(r'(?im)^[ \t]*Percent Not Converging\s*:\s*(\S+)', report)
    if convergence:
        v = q['not_converging_pct'] = _number(convergence[1])
        if v > 0:
            _message(q, 'nonconvergence', f'动态波有 {v:g}% 的计算步未收敛。请核查汇流步长和相关节点。',
                     f'{v:g}% of dynamic-wave steps did not converge. Check the routing step and affected nodes.', True)


def check(inp, report, snap, *, allow_volume_only=False):
    """Screen a single SWMM run. Errors prevent ranking, warnings need review."""
    q = dict(schema=_SCHEMA, ok=True, errors=[], warnings=[], volume_only=False,
             flow=None, step_s=None, rain_step_s=None, max_rain_step_s=None, rain_mm=None,
             recommended_step_s=None, routing=None, routing_pct=None, nodes={},
             flood_loss_m3=None, flood_loss_quantum_m3=None, not_converging_pct=None)
    bad = (KeyError, TypeError, ValueError, OverflowError, IndexError, AttributeError)
    try:
        _sampling(q, scenario._sections(inp), snap, allow_volume_only is True)
    except bad:
        _message(q, 'sampling_invalid', '无法核实雨量间隔、报告时段或保存时刻。请核实模型与结果是否匹配。',
                 'Cannot verify rain interval or saved report coverage. Check the model and results.')
    try:
        _hydraulics(q, report, snap)
    except bad:
        _message(q, 'routing_invalid', '无法核实全程汇流或节点溢流报告。请检查统计表、流量单位和异常数字。',
                 'Cannot verify full-run routing and flooding. Check summary tables, flow units and numeric overflows.')
    return q


def compare(a, b):
    """Additional full-run guard. Caller retains OUT flooding and scenario checks."""
    result = dict(ok=True, errors=[], warnings=[], worse_nodes=[])
    try:
        if not (a['ok'] is True and b['ok'] is True and a['schema'] == b['schema'] == _SCHEMA and
                all(a[k] == b[k] for k in ('routing','step_s','rain_step_s','max_rain_step_s','flow','rain_mm','volume_only'))):
            raise ValueError
        if not a['routing']:
            _message(result, 'routing_off', '未启用管网汇流，本次仅筛查地表径流。',
                     'Routing inactive. This comparison covers surface runoff only.', True)
            return result
        if _number(b['flood_loss_m3']) > _number(a['flood_loss_m3']):
            _message(result, 'flood_loss', '全程汇流报告的溢流损失量增加。', 'Full-run flooding loss increased.')
        for key, row in b['nodes'].items():
            old = a['nodes'].get(key)
            if old is None or any(_number(row[k]) > _number(old[k]) for k in row):
                result['worse_nodes'].append(key)
        if result['worse_nodes']:
            names = ', '.join(result['worse_nodes'][:4])
            _message(result, 'node_increase', f'发现新增或加重的节点溢流或积水，请核查 {names}。',
                     f'New or increased node flooding or ponding. Check {names}.')
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        _message(result, 'audit_invalid', '现状和方案的审查未通过或计算条件不一致。',
                 'Incompatible screening results or simulation settings.')
    return result


def minimum_reduction_pct(score):
    """Conservative lower bound from the two rounded RPT Surface Runoff amounts.

    Return None if the baseline may be zero. Includes only display rounding,
    not hydrologic or numerical uncertainty. Intended for an explicit target.
    """
    a, b = score['baseline'], score['design']
    lo = _number(a['volume_m3']) - .5*_number(a['volume_quantum_m3'])
    hi = _number(b['volume_m3']) + .5*_number(b['volume_quantum_m3'])
    return None if lo <= 0 else 100*(lo-hi)/lo
