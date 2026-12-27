"""Read a single SWMM 5.1.010 event while Search._simulate still owns its OUT.

worker._simulate(text, on_verify=lambda out,rpt,snap:
    row.update(rain_metrics.read(text,rpt,snap,zone,out)))
No solver calls. The selected garden is all units in the zone's one active RG
deployment. Control names can change when isolating a shared definition.
"""
from __future__ import annotations
import math
import re

import hydraulic_qa as qa
import lid_report
import scenario
import station
from plan_session import digest, guard, hydraulic

__all__ = ['read']
_SI = {'CMS','LPS','MLD'}


def _note(notes, code, zh, en):
    notes.append(dict(code=code,zh=zh,en=en))


def _verify(text,report,snap,out):
    guard(snap.get('ok') and snap.get('source')==digest(text)[:10] and 'Build 5.1.010' in report[:200],
          '请使用同一次 SWMM 5.1.010 计算的模型、报告和结果',
          'Use input, report and results from one SWMM 5.1.010 run')
    flow=snap['flow']
    timing=snap['timing']
    issues=[]
    quantity,_=scenario._report(report,flow,issues)
    rows=scenario._sections(text)
    scenario._report_clock(report,timing,rows,issues)
    guard(flow in scenario._TO_CMS and scenario._ok(issues) and quantity==snap['report'],
          '全程径流表或计算时段不符','Runoff report or clock mismatch')
    if out is not None:
        m=out.meta
        guard((m['flow'],m['start'],m['step'],m['n'])==
              (flow,timing['first'],timing['step_s'],timing['n']) and
              m['version']==snap['engine_file_version'] and
              all(scenario._series(out,'sys','System',code)==snap['curves'][key]
                  for key,code in [('runoff',4),('flooding',10)]),
              '保存时刻或系统结果不符','Saved clock or system results mismatch')
    audit=qa.check(text,report,snap)
    if not audit['ok']:
        item=audit['errors'][0]
        guard(False,item['zh'],item['en'])
    guard(not audit['volume_only'],'本场只能比总量，无法比峰值','This event is suitable for volume comparisons only')
    if audit['nodes']:
        keyset={k.casefold()for k in audit['nodes']}
        model=set(scenario._groups(rows,scenario._NODES))
        guard(len(keyset)==len(audit['nodes']) and keyset<=model,
              '报告中的溢流节点与模型不符','Flooded nodes do not match the model')
    return audit


def _garden(text,report,zone,flow):
    parsed=lid_report.analyze(text,report)
    matched=[r for r in parsed['uses']if r['subcatchment'].casefold()==zone.casefold()]
    guard(parsed['flow_units']==flow and len(matched)==1 and matched[0]['valid'] and
          matched[0]['water'] and matched[0]['water']['source']=='rpt',
          '请核对分区内唯一在用雨水花园及其水量平衡表',
          'Verify the single active rain garden deployment and its reported balance for this zone')
    row=matched[0]
    w=row['water'];v=w['m3']
    guard(abs(w['error_pct'])<=5 or (v['initial']==v['inflow']==0 and abs(w['residual_m3'])<1.e-8),
          '花园水量平衡误差超过本次筛查限值 5%','Garden balance error exceeds the 5% screening limit')
    return dict(zone=row['subcatchment'],control=row['control'],garden_m2=row['area_m2'],units=row['count'],
                garden_resolution_m3=row['area_m2']*(.00001 if flow in _SI else .000254),
                inflow_m3=v['inflow'],surface_m3=v['surface'],infil_m3=v['infil'],evap_m3=v['evap'],
                drain_m3=v['drain'],initial_m3=v['initial'],storage_m3=v['final'],
                storage_change_m3=v['final']-v['initial'],error_pct=w['error_pct'],residual_m3=w['residual_m3'])


def _nodes(out,report,audit,clock,scale,notes):
    """Keep full-run rates, end-to-end sampled integrals and rounded report volumes separate."""
    peaks=station.event_peaks(audit,report)
    guard(peaks is not None,'无法核实节点溢流表及发生时刻','Could not verify the node flooding table or its timing')
    saved={}
    if out is not None:
        for key in out.meta['ids']['node']:
            k=key.casefold()
            saved[k]=key if k not in saved else None
        if sum(q['code']==5 for q in out.meta['vars']['node'])!=1:
            saved.clear()
    records={}
    for key,entry in audit['nodes'].items():
        sample_peak=sample_time=sample_total=None
        oid=saved.get(key.casefold())
        if oid is not None:
            try:
                values=scenario._series(out,'node',oid,5)
            except (ValueError,StopIteration):
                values=None
            if values is not None and min(values)>=0:
                sample=scenario._metrics(values,clock['step_s'],scale/1000,clock['first'])
                sample_peak=sample['peak']*scale
                sample_time=sample['peak_time']
                sample_total=sample['volume_m3']
        # Rows exist only for flooded nodes. A printed 0.000 total is rounded,
        # not evidence that a short-lived flood never occurred.
        rec=dict(peak_lps=entry['peak']*scale,volume_m3=entry['volume_m3'],time=peaks[key][1],
                 hours=entry['hours'],saved_lps=sample_peak,saved_at=sample_time,saved_m3=sample_total,
                 missed=None if sample_peak is None else sample_peak==0,
                 volume_below_resolution=entry['volume_m3']<audit['flood_loss_quantum_m3'],
                 peak_below_resolution=entry['peak']<qa.node_rate_quantum(audit['flow']))
        for name in ('pond_depth_m','pond_volume_m3'):
            if name in entry:rec[name]=entry[name]
        records[key]=rec
    if any(v['missed']is None for v in records.values()):
        _note(notes,'node_unsaved','有节点缺少完整的保存序列。空白值不表示零。',
              'Some nodes have no complete saved series. Blank values are unavailable.')
    if any(v['missed'] for v in records.values()):
        _note(notes,'node_missed','全程报告记录到溢流，但部分节点的保存点全部为零。',
              'The full report records flooding even though some nodes have only zero saved rates.')
    if any(v['volume_below_resolution'] or v['peak_below_resolution'] for v in records.values()):
        _note(notes,'node_rounded','溢流节点表有峰值或总量舍入为零，不能据此排除溢流。',
              'Some peak rates or totals round to zero in the flooding table. The node still flooded.')
    return records


def read(text,report,snap,zone,out=None):
    """Return plain SI readings. Pass the live OUT for saved node peaks and volumes.

    With routing disabled, node and flooding statistics are None. Routed but
    no flooding gives an empty nodes mapping. Missing OUT data stays None.
    """
    audit=_verify(text,report,snap,out)
    flow=snap['flow'];si=flow in _SI
    clock=snap['timing'];r=snap['report'];runoff=snap['system']['runoff']
    guard(r['continuity_pct']is not None and abs(r['continuity_pct'])<=5,
          '请核实径流水量平衡，本次筛查限值 5%','Check runoff continuity against the 5% screening limit')
    scale=scenario._TO_CMS[flow]*1000
    hy=hydraulic(report,snap)
    row=_garden(text,report,zone,flow)
    notes=list(audit['warnings'])
    routed=audit['routing']
    nodes=_nodes(out,report,audit,clock,scale,notes) if routed else None
    route=re.search(r'(?im)^[ \t]*Routing Time Step[ \t]*\.+[ \t]*([\d.]+)[ \t]+sec',report)
    row.update(input_sha256=digest(text),flow=flow,step_s=clock['step_s'],first=clock['first'],
               last=clock['last'],n=clock['n'],rain_step_s=audit['rain_step_s'],
               rain_mm=r['rain_mm'],runoff_m3=r['volume_m3'],resolution_m3=10. if si else 43560*.3048**3*.001,
               peak_lps=runoff['peak']*scale,peak_at=runoff['peak_time'],continuity_pct=r['continuity_pct'],
               routing=routed,routing_step_s=float(route[1])if routed and route else None,
               routing_pct=audit['routing_pct'],unconverged_pct=audit['not_converging_pct'],
               flood_loss_m3=audit['flood_loss_m3'],flood_m3=hy['sampled_flood_m3'] if routed else None,
               flood_peak_lps=hy['flood_peak']*scale if routed else None,
               node_peak_resolution_lps=qa.node_rate_quantum(flow)*scale if routed else None,
               node_volume_resolution_m3=audit['flood_loss_quantum_m3'],
               flooded=len(nodes)if routed else None,nodes=nodes,
               warnings=hy['warnings'],issues=hy['issues'],notes=notes)
    guard(all(math.isfinite(value)for value in row.values()if isinstance(value,float)),
          '存在无效读数，请检查本场报告','Invalid reading. Check the event report.')
    return row
