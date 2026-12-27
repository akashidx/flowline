"""Serializable, offline paired-scenario metrics for SWMM 5.1.

snapshot(inp_text, results.Out(...), report_text, name) -> dict
compare(baseline_snapshot, design_snapshot) -> dict

No application imports. OUT time samples are authoritative for the mapped
peaks and between-sample volume; RPT full simulation metrics are separate.
"""
from collections import defaultdict
import datetime as dt
import hashlib
import json
import math
import re

_SCHEMA = "Flowline.scenario/1"
_FT3 = 0.3048**3
_GAL = 0.003785411784
_TO_CMS = {"CFS": _FT3, "GPM": _GAL/60, "MGD": 1e6*_GAL/86400,
           "CMS": 1.0, "LPS": 0.001, "MLD": 1000/86400}
_NODES = ("JUNCTIONS", "OUTFALLS", "STORAGE", "DIVIDERS")
_LINKS = ("CONDUITS", "PUMPS", "ORIFICES", "WEIRS", "OUTLETS")
_SECONDS = dt.timedelta(seconds=1)


def _issue(issues, code, zh, en, level="error", **context):
    issues.append(dict(code=code, level=level, zh=zh, en=en, **context))


def _ok(issues):
    return all(i["level"] != "error" for i in issues)


def _digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _num(x):
    try:
        n = float(x)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _near(x, y, atol=1e-6):
    return x is not None and y is not None and math.isclose(x,y,rel_tol=1e-6,abs_tol=atol)


def _sections(text):
    items, section = defaultdict(list), ""
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line[1:].split("]",1)[0].strip().upper()
        elif line and not line.startswith(";"):
            row = []
            for token in re.findall(r'"[^"]*"|[^\s;"]+|;.*',line):
                if token.startswith(";"):
                    break
                row.append(token.strip('"'))
            if row:
                items[section].append(row)
    return items


def _clock(s):
    parts = str(s).split(":")
    if len(parts) == 1:
        return int(parts[0])
    h,m,*rest = (int(x) for x in parts)
    sec = rest[0] if rest else 0
    if len(rest)>1 or min(h,m,sec)<0 or max(m,sec)>59:
        raise ValueError("Invalid clock")
    return h*3600 + m*60 + sec


def _time_fields(options, meta, issues):
    start = dt.datetime.fromisoformat(meta["start"])
    count = int(meta["n"])
    step = int(meta["step"])
    if min(count,step)<1:
        raise ValueError("Invalid time range")
    last = start + _SECONDS*((count-1)*step)
    def when(k,default_date=None):
        date = options.get(k+"_DATE",default_date)
        if not date:
            return None
        return dt.datetime.strptime(date,"%m/%d/%Y") + _SECONDS*_clock(options.get(k+"_TIME","0:00"))
    sim0 = when("START")
    sim1 = when("END")
    rp = when("REPORT_START",options.get("START_DATE"))
    if not sim0 or not sim1:
        _issue(issues,"dates_unavailable","INP 未给出完整模拟日期，只能核对保存区间。",
               "Incomplete INP dates. Only the saved window can be checked.","warning")
    requested=_clock(options.get("REPORT_STEP","0:15:00"))
    if sim0 and sim1 and sim1>sim0:
        requested=min(requested,int((sim1-sim0).total_seconds()))
    if requested != step:
        _issue(issues,"step_input","INP 报告步长与 OUT 不同。","INP and OUT report steps differ.")
    # SWMM 5.1 may omit a sample exactly on the simulation end boundary.
    if ((sim0 and (start<=sim0 or (start-sim0).total_seconds()%step)) or
        (rp and start<rp) or (sim1 and (last>sim1 or (sim1-last).total_seconds()>step)) or
        (sim0 and rp and start>max(sim0,rp)+_SECONDS*step)):
        _issue(issues,"dates_input","OUT 保存区间与 INP 的模拟或报告日期不符。",
               "Saved OUT range conflicts with the INP simulation or report dates.")
    if count==1:
        _issue(issues,"one_sample","只有一个报告时刻，无法对流量积分。","A single sample cannot be integrated.","warning")
    return dict(first=start.isoformat(),last=last.isoformat(),n=count,step_s=step,
                sim_start=sim0.isoformat() if sim0 else None,sim_end=sim1.isoformat() if sim1 else None,
                report_start=rp.isoformat() if rp else None)


def _canonical_polygon(points):
    if len(points)<3:
        return None
    p=[(round(float(x),6),round(float(y),6)) for x,y in points]
    if p[-1]==p[0]:
        p.pop()
    if len(set(p))<3:
        return None
    # Starting vertex and winding are not material.
    def rotate(v):
        i=v.index(min(v))
        return v[i:]+v[:i]
    return _digest(min(rotate(p),rotate(p[::-1])))


def _rain_definitions(rows):
    times=defaultdict(list)
    for row in rows["TIMESERIES"]:
        times[row[0].casefold()].append(row[1:])
    def canonical(v):
        x=_num(v)
        return x if x is not None else v.casefold()
    result={}
    for row in rows["RAINGAGES"]:
        if len(row)<6:
            continue
        kind=row[4].upper()
        raw=times.get(row[5].casefold(),[]) if kind=="TIMESERIES" else [row[5:]]
        definition=([canonical(v) for v in row[1:5]],[[canonical(v) for v in line] for line in raw])
        external=kind=="FILE" or any(v and v[0].upper()=="FILE" for v in raw)
        result[row[0].casefold()]=(_digest(definition) if raw else None,external)
    return result


def _report(report,flow,issues):
    """Read only explicit water-balance rows, never quality totals."""
    result=dict(volume_m3=None,rain_mm=None,continuity_pct=None)
    if not report:
        return result,{}
    matched=re.search(r"(?im)^\s*Flow Units\s*\.+\s*(\w+)",report)
    if matched and matched[1].upper()!=flow:
        _issue(issues,"rpt_units","RPT 和 OUT 流量单位不符。","RPT flow units differ from OUT.")
        return result,{}
    if re.search(r"(?im)^\s*ERROR\s+\d+",report):
        _issue(issues,"rpt_error","RPT 含模拟错误。","RPT contains a simulation error.")
        return result,{}
    si=flow in ("CMS","LPS","MLD")
    parts=report.split("Runoff Quantity Continuity",1)
    if len(parts)>1:
        block=parts[1].split("Continuity Error",1)
        def values(key):
            found=re.search(r"(?im)^[ \t]*"+re.escape(key)+r"[ \t]*\.{2,}[ \t]*([^\r\n]+)",block[0])
            return [_num(v) for v in found[1].split()] if found else []
        rain=values("Total Precipitation")
        runoff=values("Surface Runoff")
        if len(rain)>=2 and rain[1] is not None:
            result["rain_mm"]=rain[1]*(1 if si else 25.4)
        header=block[0].splitlines()[0].lower() if block[0] else ""
        factor=10000 if "hectare-m" in header else (43560*_FT3 if "acre-feet" in header else None)
        if runoff and runoff[0] is not None and factor:
            result["volume_m3"]=runoff[0]*factor
        error=re.search(r"^\s*\(%\)\s*\.+\s*([-\d.]+)",block[1]) if len(block)>1 else None
        if error:
            result["continuity_pct"]=_num(error[1])
            if abs(result["continuity_pct"] or 0)>5:
                _issue(issues,"runoff_balance","径流水量平衡误差绝对值超过 5%，请复核报告。",
                       "Absolute runoff balance error exceeds 5%. Review the report.","warning")
    table={}
    if "Subcatchment Runoff Summary" in report:
        lines=report.split("Subcatchment Runoff Summary",1)[1].splitlines()
        bars=[i for i,line in enumerate(lines[:14]) if re.fullmatch(r"\s*-{12,}\s*",line)]
        if len(bars)>=2:
            header=" ".join(lines[bars[0]+1:bars[1]])
            unit_factor=1000 if re.search(r"10\^6\s+ltr",header,re.I) else (
                1e6*_GAL if re.search(r"10\^6\s+gal",header,re.I) else None)
            for line in lines[bars[1]+1:]:
                row=line.strip().split()
                if not row or row[0].startswith(("---","***")):
                    break
                if len(row)!=9:
                    continue
                depth,volume,peak=map(_num,row[5:8])
                table[row[0].casefold()]=dict(
                    depth_mm=depth*(1 if si else 25.4) if depth is not None else None,
                    volume_m3=volume*unit_factor if volume is not None and unit_factor else None,peak=peak)
    return result,table


def _report_clock(report,timing,rows,issues):
    """Reject obvious RPT/INP mix-ups, including a mismatched LID run."""
    months="JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    for label,field in (("Starting Date","sim_start"),("Ending Date","sim_end")):
        item=re.search(r"(?im)^\s*"+label+r"\s*\.+\s*([a-z]{3})-(\d{1,2})-(\d{4})\s+([\d:]+)",report)
        if not item or not timing[field] or item[1].upper() not in months:
            continue
        printed=dt.datetime(int(item[3]),months.index(item[1].upper())+1,int(item[2]))+_SECONDS*_clock(item[4])
        if printed.isoformat()!=timing[field]:
            _issue(issues,"rpt_dates","RPT 与 INP 的模拟时间不一致。","RPT and INP simulation dates differ.")
            break
    step=re.search(r"(?im)^\s*Report Time Step\s*\.+\s*([\d:]+)",report)
    if step and _clock(step[1])!=timing["step_s"]:
        _issue(issues,"rpt_step","RPT 与 OUT 报告步长不一致。","RPT and OUT reporting steps differ.")
    lid=any(len(r)>=4 and (_num(r[2]) or 0)>0 and (_num(r[3]) or 0)>0 for r in rows["LID_USAGE"])
    if "LID Performance Summary" in report and not lid:
        _issue(issues,"rpt_lid","RPT 包含低影响开发设施，但 INP 没有布设记录。",
               "RPT contains an LID summary but INP has no LID deployment.")
    elif lid and "LID Performance Summary" not in report and "Subcatchment Runoff Summary" in report:
        _issue(issues,"rpt_lid_missing","INP 布设了低影响开发设施，但 RPT 无对应汇总，请核对报告。",
               "LID deployment has no matching RPT summary. Check report pairing.","warning")


def _metrics(values,step,factor,start):
    """Integrate first through last saved sample. Never invent endpoint flows."""
    peak=max(values)
    peak_at=dt.datetime.fromisoformat(start)+dt.timedelta(seconds=step*values.index(peak))
    amount=None
    if len(values)>=2:
        amount=math.fsum((a+b)*.5 for a,b in zip(values,values[1:]))*step*factor
    return dict(peak=peak,peak_time=peak_at.isoformat() if peak!=0 else None,volume_m3=amount)


def _series(out,kind,key,code):
    m=out.meta
    index=next(i for i,v in enumerate(m["vars"][kind]) if v.get("code",i)==code)
    vals=out.series(kind,key,index)
    if len(vals)!=m["n"] or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in vals):
        raise ValueError("Missing or non-finite sample")
    return vals


def _groups(rows,groups):
    result={}
    for idx,tag in enumerate(groups):
        for row in rows[tag]:
            key=row[0].casefold()
            if key in result:
                raise ValueError("Duplicate model IDs")
            result[key]=(idx,row)
    return result


def _capture(s,inp,out,report):
    issues=s["issues"]
    rows=_sections(inp)
    opts={r[0].upper():r[1] for r in rows["OPTIONS"] if len(r)>1}
    m=out.meta
    flow=m["flow"].upper()
    s["flow"]=flow
    if flow not in _TO_CMS or opts.get("FLOW_UNITS","CFS").upper()!=flow:
        _issue(issues,"flow_input","INP 和 OUT 流量单位不同或不支持。","INP and OUT flow units differ or are unsupported.")
        return
    si=flow in ("CMS","LPS","MLD")
    factor=_TO_CMS[flow]
    rain_unit=1 if si else 25.4
    s["timing"]=timing=_time_fields(opts,m,issues)
    s["engine_file_version"]=m.get("version")
    s["map_unit"]=next((a[1].upper() for a in rows["MAP"] if len(a)>1 and a[0].upper()=="UNITS"),"NONE")
    s["model_options"]={k:opts.get(k) for k in ("FLOW_ROUTING","INFILTRATION","WET_STEP","DRY_STEP","ROUTING_STEP",
                                                   "IGNORE_RAINFALL","IGNORE_SNOWMELT","IGNORE_GROUNDWATER","DRY_DAYS")}
    s["weather_signature"]=_digest([rows[key] for key in ("EVAPORATION","TEMPERATURE","SNOWPACKS","ADJUSTMENTS")])
    subs=_groups(rows,("SUBCATCHMENTS",))
    ids={k.casefold():k for k in m["ids"]["sub"]}
    if not subs or len(ids)!=len(m["ids"]["sub"]) or ids.keys()!=subs.keys():
        _issue(issues,"sub_output","INP 与 OUT 汇水区不一致。请输出全部汇水区。",
               "Subcatchment sets differ between INP and OUT. Report all subcatchments.")
        return
    areas=dict(zip(m["ids"]["sub"],m["props"]["sub"],strict=True))
    s["network"]={}
    for kind,groups in [("node",_NODES),("link",_LINKS)]:
        objects=_groups(rows,groups)
        invalid=[]
        for k,p in zip(m["ids"][kind],m["props"][kind],strict=True):
            obj=objects.get(k.casefold())
            if not obj or obj[0]!=p[0]:
                invalid.append(k)
        if invalid:
            _issue(issues,kind+"_output","OUT 含 INP 中不存在或类型不符的节点或管段。",
                   "OUT contains unknown or inconsistent node or link types.",ids=invalid[:15])
        s["network"][kind]=dict(n=len(objects),signature=_digest({k:[v[0],*v[1][1:]] for k,v in objects.items()}))
    s["report"],table=_report(report,flow,issues)
    if report:
        _report_clock(report,timing,rows,issues)
    if table and not table.keys()<=subs.keys():
        _issue(issues,"report_ids","RPT 汇水区与 INP 不匹配。","RPT subcatchments do not match INP.")
    if not _ok(issues):
        return
    polygons=defaultdict(list)
    for row in rows["POLYGONS"]:
        if len(row)>=3:
            polygons[row[0].casefold()].append(row[1:3])
    rain=_rain_definitions(rows)
    s["curves"]=curves={}
    for code,label in [(1,"rain_mm_h"),(4,"runoff"),(10,"flooding"),(11,"outflow")]:
        series=_series(out,"sys","System",code)
        curves[label]=[v*rain_unit for v in series] if code==1 else series
    first,step=timing["first"],timing["step_s"]
    s["system"]={label:_metrics(curves[label],step,factor,first) for label in ("runoff","flooding","outflow")}
    area_bad=[];no_polys=[];external=[];unknown=[];peak_conflict=[]
    for key,(_,row) in subs.items():
        oid=ids[key]
        area=_num(row[3])
        if area is None or area<=0 or not _near(area,areas[oid][0],1e-9):
            area_bad.append(oid)
            continue
        gauge=row[1].casefold()
        signature,file_source=rain.get(gauge,(None,False))
        if not signature:unknown.append(oid)
        if file_source:external.append(oid)
        polygon=_canonical_polygon(polygons[key])
        if not polygon:no_polys.append(oid)
        ar=_series(out,"sub",oid,0)
        subrain=_digest([float(format(v*rain_unit,'.7g')) for v in ar])
        runoff=_series(out,"sub",oid,4)
        result=_metrics(runoff,step,factor,first)
        details=table.get(key,{})
        rpt_peak=details.get("peak")
        if rpt_peak is not None and result["peak"]>rpt_peak+max(.0051,abs(rpt_peak)*.0001):
            peak_conflict.append(oid)
        s["sub"][row[0]]=dict(area_ha=area*(1 if si else 43560*0.3048**2/10000),outlet=row[2],
            polygon=polygon,rain_input=signature,rain_saved=subrain,
            imperv_pct=_num(row[4]) if len(row)>4 else None,
            report_volume_m3=details.get("volume_m3"),report_depth_mm=details.get("depth_mm"),
            report_peak=rpt_peak,**result)
    if area_bad:
        _issue(issues,"area_input","INP 面积无效或与 OUT 不同。","Invalid INP area or mismatch with OUT.",ids=area_bad[:15])
    if no_polys:
        _issue(issues,"missing_polygon","部分汇水区缺少有效边界，无法核实这些区域的位置。",
               "Some subcatchments lack valid polygons. Their locations cannot be checked.","warning",ids=no_polys[:15])
    if unknown or external:
        _issue(issues,"rain_external","存在外部或未能解析的雨量输入，无法核实输出时刻之间的实测降雨。",
               "External or unresolved rainfall inputs prevent verification between saved samples.",
               "warning",ids=(unknown+external)[:15])
    if peak_conflict:
        _issue(issues,"report_peak","部分 OUT 峰值比 RPT 内部步峰值高，请核对报告配对或计算口径。",
               "Some OUT peaks exceed printed RPT internal peaks. Check file pairing and computation basis.",
               "warning",ids=peak_conflict[:15])
    s["area_ha"]=math.fsum(r["area_ha"] for r in s["sub"].values())


def snapshot(inp, out, report="", name=""):
    """Capture one run as JSON-safe values. 'out' is a results.Out object."""
    record=dict(schema=_SCHEMA,name=str(name),source=hashlib.sha256(inp.encode('utf8')).hexdigest()[:10],
                issues=[],sub={},curves={},system={},ok=False)
    try:
        _capture(record,inp,out,report or "")
    except (KeyError,IndexError,TypeError,ValueError,AttributeError,OverflowError,StopIteration,OSError):
        _issue(record["issues"],"input_invalid","模型、结果变量、时间或样本不完整。请检查 INP 和 OUT 是否配套。",
               "Incomplete model, result columns, timestamps or samples. Check that INP and OUT belong together.")
    record["ok"]=_ok(record["issues"])
    return record


def _delta(a,b):
    if a is None or b is None:
        return dict(base=a,design=b,delta=None,delta_pct=None,reduction=None,reduction_pct=None)
    diff=b-a
    pct=None if a==0 else 100*diff/abs(a)
    return dict(base=a,design=b,delta=diff,delta_pct=pct,reduction=-diff if diff else 0.0,
                reduction_pct=-pct if pct else pct)


def _check_pair(result):
    a,b,issues=result["baseline"],result["design"],result["issues"]
    for source,record in (("baseline",a),("design",b)):
        if record.get("schema")!=_SCHEMA:
            _issue(issues,"schema","方案数据版本不匹配。","Unsupported scenario schema.",source=source)
            continue
        issues.extend({**i,"source":source} for i in record["issues"])
        if not record.get("ok") and _ok(record["issues"]):
            _issue(issues,"incomplete","方案尚未通过验证。","An unverified run cannot be compared.",source=source)
    if not _ok(issues):
        return
    if a["flow"]!=b["flow"]:
        _issue(issues,"pair_flow","两方案的流量单位不同。请采用相同流量单位重新模拟。",
               "Run both scenarios with the same flow units.")
    if a["timing"]!=b["timing"]:
        _issue(issues,"pair_period","模拟日期、报告步长或已保存时间范围不同。",
               "Simulation dates, report steps or saved time ranges differ.")
    if a["engine_file_version"]!=b["engine_file_version"]:
        _issue(issues,"pair_version","两个 OUT 的文件版本不同，请核实引擎版本。",
               "The OUT format versions differ. Confirm engine versions.","warning")
    if a["map_unit"]!=b["map_unit"]:
        _issue(issues,"pair_xy","图面坐标单位不同，请先核实边界与位置。",
               "Map units differ. Verify boundaries and coordinates.")
    elif a["map_unit"] in ("NONE",""):
        _issue(issues,"pair_xy_missing","图面单位未声明，需自行确认坐标系及空间尺度。",
               "Map units are unspecified. Confirm the coordinate system and scale.","warning")
    if a["network"]!=b["network"]:
        _issue(issues,"pair_network","节点或管段有变化。可比较场地径流，但应一并评估管网差异。",
               "Nodes or links changed. Account for drainage changes when interpreting runoff.","warning")
    if a["model_options"]!=b["model_options"]:
        _issue(issues,"pair_process","产流、汇流方法或计算步长有变化，差异可能受计算设置影响。",
               "Process settings or calculation steps differ and may affect the comparison.","warning")
    if a.get("weather_signature")!=b.get("weather_signature"):
        _issue(issues,"pair_weather","蒸发、温度、积雪或气候修正输入发生变化。请复核其影响。",
               "Evaporation, temperature, snow or climate adjustments changed. Review effects.","warning")
    index={k.casefold():v for k,v in a["sub"].items()}
    if not index or len(index)!=len(a["sub"]) or set(index)!={k.casefold() for k in b["sub"]} or len(index)!=len(b["sub"]):
        _issue(issues,"pair_ids","两方案的汇水区编号集合不同，不能逐区比较。",
               "Subcatchment IDs differ. Per-zone comparison is unavailable.")
        return
    if not _ok(issues):
        return
    mismatches=defaultdict(list)
    for k,y in b["sub"].items():
        x=index[k.casefold()]
        if not _near(x["area_ha"],y["area_ha"],1e-9):mismatches["area"].append(k)
        if x["polygon"] and y["polygon"] and x["polygon"]!=y["polygon"]:mismatches["polygon"].append(k)
        if x["rain_input"]!=y["rain_input"]:mismatches["forcing"].append(k)
        if x["rain_saved"]!=y["rain_saved"]:mismatches["rain"].append(k)
        if x["outlet"].casefold()!=y["outlet"].casefold():mismatches["outlet"].append(k)
    for field,zh,en in (
        ("area","汇水面积变化。","Subcatchment area changed."),
        ("polygon","汇水分区边界不一致。","Subcatchment boundaries differ."),
        ("forcing","雨量站定义或输入降雨序列不同。","Rain gauge definitions or rainfall inputs differ."),
        ("rain","汇水区保存时刻的降雨不同。","Saved local rainfall differs."),
        ("outlet","部分汇水区排水去向变化。","Some subcatchment outlets changed.")):
        if field in mismatches:
            _issue(issues,"pair_"+field,zh,en,"warning" if field=="outlet" else "error",ids=mismatches[field][:15])
    for source,s in (("baseline",a),("design",b)):
        timing=s["timing"]
        first=dt.datetime.fromisoformat(timing["first"])
        end=first+dt.timedelta(seconds=timing["step_s"]*(timing["n"]-1))
        if end.isoformat()!=timing["last"] or any(
            len(s["curves"][key])!=timing["n"] or any(not math.isfinite(v) for v in s["curves"][key])
            for key in ("rain_mm_h","runoff","outflow","flooding")):
            _issue(issues,"pair_samples","序列长度、报告时刻或样本无效。","Invalid curve length, time range or samples.",source=source)
    rain1,rain2=a["curves"]["rain_mm_h"],b["curves"]["rain_mm_h"]
    if len(rain1)!=len(rain2) or any(not _near(x,y,1e-5) for x,y in zip(rain1,rain2)):
        _issue(issues,"pair_system_rain","系统降雨序列不一致。","System rainfall curves differ.")
    if rain1 and max(rain1)==0:
        _issue(issues,"no_rain","保存时刻的系统雨量全为零，请核实降雨时段。",
               "All saved rainfall rates are zero. Check the rainfall window.","warning")
    r1,r2=a["report"],b["report"]
    if r1["rain_mm"] is not None and r2["rain_mm"] is not None:
        if not _near(r1["rain_mm"],r2["rain_mm"],1e-6):
            _issue(issues,"pair_rpt_rain","两份 RPT 的模拟总降水深不同。","RPT precipitation totals differ.")
    else:
        _issue(issues,"rpt_rain_missing","缺少完整的 RPT 总降水深，未核对全模拟降雨量。",
               "Full-period precipitation is unavailable for one or both reports.","warning")
    _issue(issues,"sampling","OUT 峰值取已保存样本。积分只覆盖首末样本之间，完整模拟总量单列为 RPT 值。",
           "OUT peaks use saved samples. Integrals cover the first through last sample. Full-run RPT volumes are separate.","info")
    if not _ok(issues):
        return
    result["flow"]=a["flow"]
    result["timing"]=a["timing"].copy()
    for k,y in b["sub"].items():
        x=index[k.casefold()]
        changes={field:_delta(x[field],y[field]) for field in
                 ("peak","volume_m3","report_volume_m3","report_depth_mm","report_peak")}
        result["sub"][k]=dict(area_ha=y["area_ha"],base_peak_time=x["peak_time"],design_peak_time=y["peak_time"],**changes)
    system=result["system"]
    for series in ("runoff","outflow","flooding"):
        x,y=a["system"][series],b["system"][series]
        system[series]=dict(peak=_delta(x["peak"],y["peak"]),volume_m3=_delta(x["volume_m3"],y["volume_m3"]),
                            base_peak_time=x["peak_time"],design_peak_time=y["peak_time"])
    system["report_volume_m3"]=_delta(r1["volume_m3"],r2["volume_m3"])
    system["report_rain_mm"]=_delta(r1["rain_mm"],r2["rain_mm"])
    if any(r[k]["base"]==0 for r in result["sub"].values() for k in ("peak","volume_m3")):
        _issue(issues,"zero_base","基准为零时相对变化率为空，仍可查看绝对变化。",
               "Relative changes are undefined at zero baseline. Absolute changes are retained.","info")


def compare(baseline,design):
    """Pair two snapshots, returning no map metrics when hard checks fail."""
    result=dict(schema="Flowline.paired/1",baseline=baseline,design=design,issues=[],ok=False,sub={},system={})
    try:
        _check_pair(result)
    except (KeyError,IndexError,AttributeError,TypeError,ValueError,OverflowError):
        _issue(result["issues"],"snapshot_invalid","方案快照缺少必要字段或字段无效。",
               "A snapshot is missing required data or contains invalid fields.")
    result["ok"]=_ok(result["issues"])
    if not result["ok"]:
        result["sub"],result["system"]={},{}
    return result

