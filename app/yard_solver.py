"""Isolated 500 m² teaching experiment for the pinned SWMM 5.1.010 engine."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess

from results import Out


SHA = '217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
START = datetime(2024, 7, 16)
STEP = 5
TAIL = 4 * 3600
AREA = 500
RAIN = 30
GARDEN = {
    'berm_mm': 150, 'vegetation_fraction': .1, 'soil_mm': 450, 'porosity': .45,
    'field_capacity': .25, 'wilting_point': .1, 'conductivity_mm_h': 15,
    'conductivity_slope': 10, 'suction_mm': 90, 'initial_saturation_pct': 0,
}
NATIVE = {'max_mm_h': 60, 'min_mm_h': 6, 'decay_h_inv': 4, 'dry_days': 7}


def _guard(ok, zh, en):
    if not ok:
        raise ValueError(f'{zh} / {en}')


def _clock(s):
    return f'{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}'


def _inp(minutes, area, capture):
    time = _clock(minutes*60)[:5]
    duration = _clock(minutes * 60 + TAIL)
    imperv = 100*(400-area)/(AREA-area)
    controls = ''
    if area:
        controls = f"""
[LID_CONTROLS]
Garden RG
Garden SURFACE 150 0.1 0 0 0
Garden SOIL 450 0.45 0.25 0.10 15 10 90

[LID_USAGE]
;;One rain garden on former paving. FromImp refers only to remaining impervious runoff.
Yard Garden 1 {area} 0 0 {capture} 0
"""
    return f"""[TITLE]
Flowline | Synthetic courtyard teaching example | {minutes} min, garden {area} m2
;One 25 m by 20 m subcatchment, 1% south. Original green strip x=0..5.
;Garden plan is 10 m by {area/10:g} m if area > 0.
;XY placement is recorded separately and has no effect inside the same catchment.
;Existing pervious area 100 m2, remaining pavement {400-area} m2.
;Artificial 30 mm event, no evaporation. No pipes. Single free outfall.

[OPTIONS]
FLOW_UNITS LPS
INFILTRATION HORTON
FLOW_ROUTING KINWAVE
START_DATE 07/16/2024
START_TIME 00:00:00
REPORT_START_DATE 07/16/2024
REPORT_START_TIME 00:00:00
END_DATE 07/16/2024
END_TIME {duration}
WET_STEP 00:00:05
DRY_STEP 00:00:05
REPORT_STEP {_clock(STEP)}
ROUTING_STEP 00:00:01

[EVAPORATION]
CONSTANT 0

[RAINGAGES]
Rain INTENSITY {time} 1 TIMESERIES Pulse

[TIMESERIES]
Pulse 00:00 {RAIN * 60 // minutes}
Pulse {time} 0

[OUTFALLS]
Free 0 FREE NO

[SUBCATCHMENTS]
;;Name   Gage Outlet Area_ha %Imperv_non-LID Width_m Slope_pct Curb_m
Yard Rain Free 0.05 {imperv:.12f} 25 1 0

[SUBAREAS]
Yard 0.015 0.20 1 2 20 OUTLET

[INFILTRATION]
Yard 60 6 4 7 0
{controls}
[REPORT]
INPUT NO
CONTROLS NO
SUBCATCHMENTS ALL
NODES ALL
LINKS ALL

[MAP]
DIMENSIONS -1 -2 26 21
UNITS METERS

[COORDINATES]
Free 12.5 0

[POLYGONS]
Yard 0 0
Yard 25 0
Yard 25 20
Yard 0 20
"""


def _run(engine, root, name, minutes, area, capture):
    _guard(engine.is_file() and sha256(engine.read_bytes()).hexdigest() == SHA,
           '未找到已核验的 5.1.010 求解器', 'Verified SWMM 5.1.010 engine required')
    with (root/f'{name}.inp').open('x', encoding='ascii') as f:
        f.write(_inp(minutes, area, capture))
    result = subprocess.run([str(engine),f'{name}.inp',f'{name}.rpt',f'{name}.out'],
                            cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=30, check=False, shell=False,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    _guard(result.returncode == 0, '求解器未正常结束', 'SWMM did not exit normally')
    rpt = (root/f'{name}.rpt').read_text('ascii')
    out = Out(root/f'{name}.out')
    return rpt, out


def _check(ok, code):
    _guard(ok, '院子算例核验未通过', 'Courtyard check failed (' + code + ')')


def _numbers(lines, pattern, n):
    hits = re.findall('^[ \\t]*' + pattern + r'[ \t]+([-+0-9. \t]+)$', lines, re.M)
    _check(len(hits) == 1, 'RPT row ' + pattern)
    values = [float(x) for x in hits[0].split()]
    _check(len(values) == n and all(math.isfinite(x) for x in values), 'RPT columns')
    return values


def _val(block, name, n=2):
    return _numbers(block, re.escape(name)+r'[ \t]+\.{2,}', n)[-1]


def _garden(rpt, area, capture):
    name = 'LID Performance Summary'
    if not area:
        _check(name not in rpt, 'unexpected LID')
        return None
    _check(rpt.count(name) == 1, 'LID table')
    raw = rpt.partition(name)[2]
    _check(re.search(r'LID Control(?:[ \t]+mm){7}[ \t]+%',raw), 'LID units')
    row = _numbers(raw, r'Yard[ \t]+Garden', 8)
    inflow, evap, infil, surface, drain, initial, final, error = row
    _check(min(row[:-1]) >= 0 and inflow >= RAIN and evap == drain == 0, 'LID flows')
    _check(capture or inflow == RAIN, 'LID direct rainfall')
    _check(initial == GARDEN['soil_mm']*GARDEN['wilting_point'], 'initial LID soil moisture')
    # Seven depths rounded independently to 0.01 mm, plus the signed error in %.
    residue = initial + inflow - evap - infil - surface - drain - final
    _check(abs(error) <= .1 and abs(residue) <= .036 + (initial + inflow)*.00005, 'LID balance')
    result = dict(balance_pct=error, balance_residual_mm=residue)
    for key, mm in zip(('inflow','evap','infil','surface','drain','initial','final'), row):
        result[key+'_mm'] = mm
        result[key+'_m3'] = mm*area/1000
    result['direct_m3'] = area*RAIN/1000
    result['paving_inflow_m3'] = (inflow-RAIN)*area/1000
    result['storage_change_m3'] = (final-initial)*area/1000
    return result


def _read(rpt, out, minutes, area, capture):
    _check('Build 5.1.010' in rpt and not re.search(r'\b(?:ERROR|WARNING)\s+\d+',rpt), 'RPT status')
    meta = out.meta
    n = (minutes * 60 + TAIL) // STEP
    _check(meta['ids'] == dict(sys=['System'], sub=['Yard'], node=['Free'], link=[]), 'objects')
    _check(meta['flow'] == 'LPS' and meta['version'] == 51000 and meta['step'] == STEP and
           meta['n'] == n and meta['start'] == (START + timedelta(seconds=STEP)).isoformat(), 'clock and units')

    def values(kind, obj, code):
        vs = meta['vars'][kind]
        indices = [i for i,v in enumerate(vs) if v['code']==code and v['unit']=='L/s']
        _check(len(indices) == 1,'flow field')
        a = out.series(kind, obj, indices[0])
        _check(len(a)==n and all(v is not None and math.isfinite(v) and v>=-1e-9 for v in a),'flow series')
        return [0. if v<0 else v for v in a]

    series = values('sys','System',11)
    _check(series==values('node','Free',4), 'outlet and node agreement')
    _check(not any(values('sys','System',10)), 'unexpected flooding')
    peak = max(series)
    _check(peak > 0 and series[-1] <= .001,'outlet tail')
    # Trapezoidal integral in m3. The dry courtyard starts with zero flow at t=0.
    volume = (math.fsum(series) - series[-1]/2)*STEP/1000
    _check(0 < volume <= AREA*RAIN/1000, 'outlet volume')

    _check(re.search(r'Runoff Quantity Continuity\s+hectare-m\s+mm',rpt) and
           re.search(r'Flow Routing Continuity\s+hectare-m\s+10\^6 ltr',rpt), 'RPT units')
    runoff = rpt.partition('Runoff Quantity Continuity')[2].partition('Flow Routing Continuity')[0]
    route = rpt.partition('Flow Routing Continuity')[2].partition('Subcatchment Runoff Summary')[0]
    rain = _val(runoff,'Total Precipitation')
    evap = _val(runoff,'Evaporation Loss')
    infil = _val(runoff,'Infiltration Loss')
    initial = _val(runoff,'Initial LID Storage') if area else 0
    final = _val(runoff,'Final Storage')
    q = _val(runoff,'Surface Runoff')
    balance = _val(runoff,'Continuity Error (%)',1)
    routing = _val(route,'Continuity Error (%)',1)
    _check(rain==RAIN and evap==0 and min(infil,initial,final,q)>=0, 'rain and storage')
    _check(abs(balance)<=.1 and abs(routing)<=.1, 'continuity error')
    _check(abs(initial-area*45/AREA) <= .00051, 'initial storage')
    scale = AREA/1000
    runoff_m3 = q*scale
    residual = (rain+initial-infil-evap-final-q)*scale
    _check(abs(residual)<=.002, 'depth balance')
    # A 0.001 million litre display interval equals 1 m3. Only use this as a coarse check.
    _check(abs(_val(route,'External Outflow')*1000-volume)<=.51, 'rounded external outflow')
    _check(abs(volume-runoff_m3)<=.005,'sampled and reported volumes')
    row = _numbers(rpt.partition('Subcatchment Runoff Summary')[2], 'Yard', 8)
    _check(abs(row[0]-RAIN)<=.005 and abs(row[4]-q)<=.006
           and abs(row[6]-peak)<=.01,'subcatchment cross-check')
    lid = _garden(rpt, area, capture)
    if lid:
        _check(lid['final_m3'] <= final*scale+.001, 'LID storage counted once')
        _check(lid['paving_inflow_m3'] <= RAIN*(400-area)*capture/100000 + .001, 'connected area')
    return {
        'imperv_m2':400-area, 'imperv_pct':100*(400-area)/(AREA-area), 'garden_m2':area,
        'captured_m2':(400-area)*capture/100, 'capture_pct':capture,
        'peak_lps':peak, 'peak_s':(series.index(peak)+1)*STEP, 'volume_m3':volume,
        'runoff_m3':runoff_m3, 'runoff_peak_report_lps':row[6], 'infil_m3':infil*scale,
        'evap_m3':evap*scale, 'initial_m3':initial*scale, 'final_m3':final*scale,
        'storage_change_m3':(final-initial)*scale, 'balance_pct':balance, 'routing_pct':routing,
        'balance_residual_m3':residual, 'integration_diff_m3':volume-runoff_m3,
        'last_lps':series[-1], 'rain_mm':rain, 'series':series, 'lid':lid,
    }


def solve(engine: Path, root: Path, minutes: int, area: int, capture: int) -> dict:
    """Run a fixed pair in a fresh, already-created directory. Never overwrite previous results."""
    _guard(type(minutes) is int and minutes in (15,30,60,120), '历时须为 15、30、60 或 120 分钟',
           'Choose 15, 30, 60 or 120 minutes')
    _guard(type(area) is int and area in (10,20,40,60,80), '花园面积须为 10、20、40、60 或 80 平方米',
           'Choose 10, 20, 40, 60 or 80 square metres')
    _guard(type(capture) is int and capture in (0,25,50,75,100), '截接比例须为 0、25、50、75 或 100%',
           'Choose 0, 25, 50, 75 or 100 percent')
    root = Path(root).resolve()
    engine = Path(engine).resolve()
    _guard(root.is_dir() and not any(root.iterdir()), '院子试算需要新建的空目录',
           'A new empty courtyard folder is required')
    runs = []
    for name, footprint, percent in [('current',0,0), ('design',area,capture)]:
        rpt,out = _run(engine,root,name,minutes,footprint,percent)
        runs.append(_read(rpt,out,minutes,footprint,percent))
    current, design = runs
    d_peak = current['peak_lps']-design['peak_lps']
    d_volume = current['volume_m3']-design['volume_m3']
    delta = {
        'peak_lps':d_peak, 'volume_m3':d_volume,
        'peak_pct':d_peak*100/current['peak_lps'], 'volume_pct':d_volume*100/current['volume_m3']
    }
    with (root/'Yard.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w = csv.writer(f,lineterminator='\r\n')
        w.writerow(['elapsed_s','model_time','previous_interval_rain_mm_h','current_lps','design_lps'])
        for k,(a,b) in enumerate(zip(current['series'],design['series']),1):
            s = STEP*k
            w.writerow([s,(START+timedelta(seconds=s)).isoformat(),RAIN*60//minutes if s<=minutes*60 else 0,a,b])
    files = ['current.inp','current.out','current.rpt','design.inp','design.out','design.rpt',
             'Yard.csv','Summary.json']
    result = {
        'schema':'Flowline.yard/1','engine':'5.1.010','engine_sha256':SHA,
        'minutes':minutes, 'area':area, 'capture':capture, 'rain_mm':RAIN, 'rain_m3':AREA*RAIN/1000,
        'intensity_mm_h':RAIN*60//minutes, 'step_s':STEP, 'n':len(current['series']),
        'start':START.isoformat(),'first':(START+timedelta(seconds=STEP)).isoformat(),
        'current':current, 'design':design, 'delta':delta, 'files':files,
        'assumptions':{
            'area_m2':AREA, 'width_m':25, 'height_m':20, 'slope_pct':1, 'aspect':'S',
            'green_m2':100, 'tail_s':TAIL, 'wet_s':5, 'dry_s':5, 'route_s':1,
            'native':dict(NATIVE), 'garden':dict(GARDEN), 'evap_mm_d':0,
            'imperv_n':.015, 'perv_n':.20, 'imperv_depression_mm':1,
            'perv_depression_mm':2, 'imperv_zero_storage_pct':20,
            'links':0, 'outfall':'FREE','volume_method':'OUT.sys.11.trapezoid',
        },
    }
    with (root/'Summary.json').open('x',encoding='utf8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        f.write('\n')
    return result
