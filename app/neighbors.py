"""Near-node static connectivity, conduit inverts and observed OUT flow signs.

All elevations and lengths use the input project's native model units.
Indices are zero-based report indices. No interpolation or causal attribution.
"""
import math
import re
from collections import defaultdict,deque
from datetime import datetime,timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import results

_NODE=('JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS')
_LINK=('CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS')
_FLOW=('CFS','GPM','MGD','CMS','LPS','MLD')
_WANTED=set(_NODE+_LINK+('OPTIONS','SUBCATCHMENTS','XSECTIONS','INFLOWS','DWF','RDII','GROUNDWATER','LID_USAGE'))
_TOKEN=re.compile(r'"[^"]*"|[^";\s]+|;.*')
_HEADER=re.compile(r'^\[\s*([A-Za-z_]+)\s*\]')


def _key(x):
    return x.casefold() if isinstance(x,str) else ''


def _at(r,i):
    return r[i] if i<len(r) else None


def _num(v):
    if isinstance(v,bool):return None
    try:x=float(v)
    except (TypeError,ValueError,OverflowError):return None
    return x if math.isfinite(x) and abs(x)<=1e30 else None


def _near(x,y):
    return x is not None and y is not None and math.isclose(x,y,abs_tol=2e-6,rel_tol=3e-7)


def _clock_match(options,meta):
    """Compare saved dates only if calendar fields and metadata are available."""
    step=meta.get('step')
    if not step:return True
    def seconds(raw):
        parts=raw.split(':')
        if len(parts) not in (2,3) or any(not s.isdigit() or len(s)>7 for s in parts):raise ValueError
        if any(int(v)>=60 for v in parts[1:]):raise ValueError
        return sum(int(v)*scale for v,scale in zip(parts,(3600,60,1)))
    def point(key):
        return (datetime.strptime(options[key+'_DATE'],'%m/%d/%Y')
                +timedelta(seconds=seconds(options.get(key+'_TIME','00:00'))))
    try:
        if 'REPORT_STEP' in options and seconds(options['REPORT_STEP'])!=step:return False
        if not meta.get('start') or not meta.get('n'):return True
        first=datetime.fromisoformat(meta['start'])
        if 'START_DATE' in options:
            start=point('START')
            report=point('REPORT_START') if 'REPORT_START_DATE' in options else start
            if 'REPORT_START_DATE' not in options and 'REPORT_START_TIME' in options:
                report=datetime.strptime(options['START_DATE'],'%m/%d/%Y')+timedelta(seconds=seconds(options['REPORT_START_TIME']))
            if not start<=first<=max(start,report)+timedelta(seconds=step+1):return False
            if first<report-timedelta(seconds=1):return False
        if 'END_DATE' in options:
            end=point('END')
            last=first+timedelta(seconds=(meta['n']-1)*step)
            if not -1<=(end-last).total_seconds()<=step+1:return False
        return True
    except (ValueError,TypeError,OverflowError):
        return False


def _sections(inp):
    rows=defaultdict(list)
    if not isinstance(inp,str):raise ValueError('需要已解码的 INP 文本。 / Expected decoded INP text.')
    section=''
    for line in inp.lstrip('\ufeff').splitlines():
        line=line.strip()
        if not line or line.startswith(';'):continue
        if line.startswith('['):
            header=_HEADER.match(line)
            section=header[1].upper() if header else ''
        elif section in _WANTED:
            values=[t[0].strip('"') for t in _TOKEN.finditer(line) if not t[0].startswith(';')]
            if values:rows[section].append(values)
    return rows


def _index(rows,sections):
    found={}
    for sec in sections:
        for r in rows[sec]:
            k=_key(r[0])
            if not k or k in found:
                raise ValueError('编号为空或重复，无法可靠识别对象。 / Empty or duplicate object ID.')
            found[k]=(sec,r)
    return found


def _walk(seeds,graph):
    """Reachability in a directed multigraph without repeatedly expanding a cycle."""
    seen=set(seeds);todo=deque(seeds)
    while todo:
        k=todo.popleft()
        for nxt in graph.get(k,()):
            if nxt not in seen:
                seen.add(nxt);todo.append(nxt)
    return seen


def _cyclic(vertices,graph):
    # Kahn removes all acyclic vertices. Parallel links are deduplicated.
    deg={k:0 for k in vertices}
    for k in vertices:
        for other in graph.get(k,()):
            if other in deg:deg[other]+=1
    queue=deque(k for k,v in deg.items() if not v);count=0
    while queue:
        k=queue.popleft();count+=1
        for other in graph.get(k,()):
            if other in deg:
                deg[other]-=1
                if deg[other]==0:queue.append(other)
    return count!=len(deg)


def _names(objects,keys):
    return [row[0] for k,(_,row) in objects.items() if k in keys]


def _extrema(obj,out,actual,col,n):
    """Do not promote peaks over a series with missing or invalid samples."""
    if not actual or col is None or not n or out is None:return
    try:
        seq=out.series('link',actual,col)
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError):
        return
    if not isinstance(seq,(list,tuple)):return
    count=0;pos=None;neg=None;ip=None;ineg=None
    for i,v in enumerate(seq):
        if type(v) not in (float,int) or not math.isfinite(v) or v==-1e10:continue
        count+=1
        if v>0 and (pos is None or v>pos):pos,ip=v,i
        if v<0 and (neg is None or v<neg):neg,ineg=v,i
    obj['valid']=count
    if len(seq)==n==count:
        obj.update(status='ok',positive=pos,positive_i=ip,negative=neg,negative_i=ineg)
    elif count:obj['status']='partial'


def _endpoint(z,raw,mode):
    # Requested elevation is distinct from the possible effective elevation.
    value=_num(raw)
    if mode=='ELEVATION':
        wanted=z if raw=='*' else value
    elif mode=='DEPTH' and z is not None and value is not None:
        wanted=z+value
    else:wanted=None
    return wanted


def _geometry(obj,r,shape,mode,zs,props,warning):
    if obj['kind']!='CONDUITS':
        obj['geometry']='non_conduit';return
    length=_num(_at(r,3));obj['length']=length if length is not None and length>0 else None
    if shape=='DUMMY':
        obj['geometry']='dummy';return
    if obj['length'] is None:
        warning('length','有管长缺失或无效，无法计算几何坡降。','A conduit length is missing or invalid. Its geometric grade is unavailable.')
    z_ends=[];clamped=False
    for i,(field,z) in enumerate(zip(('from','to'),zs)):
        raw=_at(r,5+i)
        req=_endpoint(z,raw,mode)
        obj[field+'_offset']=raw if raw=='*' else _num(raw)
        obj[field+'_requested_z']=req
        end=None
        if z is not None and req is not None:
            if req>=z:
                end=req
            else:
                warning('low_offset','有管端低于节点底。仅在 OUT 偏移量确认为零时采用节点底标高。','A specified end falls below the node invert. A clamp is used only if OUT confirms zero offset.')
                if props is not None and _near(_num(_at(props,1+i)),0):
                    end=z;clamped=True
        z_ends.append(end)
    obj['from_z'],obj['to_z']=z_ends
    if any(v is None for v in z_ends):
        warning('geometry_unknown','有管端高程或偏移量无法核实。','At least one conduit invert or offset is uncertain.')
        return
    obj['geometry']='clamped' if clamped else 'input'
    drop=z_ends[0]-z_ends[1]
    obj['drop']=drop;obj['adverse']=drop < -1e-9
    if obj['length'] is not None:
        if abs(drop)>length:
            warning('length_short','有管端高差超过管长，未给出坡度。','An elevation difference exceeds its conduit length. The grade is omitted.')
        else:
            obj['slope_pct']=100.*drop/length
    if shape=='FILLED_CIRCULAR':
        warning('filled','填充圆管显示管体底高程，未加淤积厚度。','Filled circular conduit elevations refer to the original pipe, excluding the sediment layer.')


def _offsets_match(obj,props):
    """If stored, conduit properties are relative offsets, not absolute elevations."""
    if not props or len(props)<3 or obj['kind']!='CONDUITS' or obj['shape'] in ('DUMMY','FILLED_CIRCULAR'):
        return True
    for i,end in enumerate(('from','to'),1):
        z=obj[end+'_z'];invert=obj[end+'_invert']
        if z is not None and invert is not None and not _near(z-invert,_num(props[i])):return False
    return True


def local_network(inp:str,out:'results.Out',node:str)->dict:
    """Read static local connectivity and full saved link-flow series only."""
    rows=_sections(inp)
    nodes=_index(rows,_NODE);links=_index(rows,_LINK);subs=_index(rows,('SUBCATCHMENTS',))
    target=_key(node)
    if not target or target not in nodes:
        raise ValueError('所选节点不在模型中。 / The selected node is absent from this INP.')
    notices={}
    def warning(code,zh,en):
        notices.setdefault(code,dict(code=code,zh=zh,en=en))
    options={}
    for r in rows['OPTIONS']:
        field=r[0].upper()
        if field in ('FLOW_UNITS','LINK_OFFSETS','REPORT_STEP','START_DATE','START_TIME','END_DATE',
                     'END_TIME','REPORT_START_DATE','REPORT_START_TIME'):
            if field in options:raise ValueError('关键模拟选项重复。 / Repeated model option.')
            options[field]=(_at(r,1) or '').upper()
    mode=options.get('LINK_OFFSETS','DEPTH')
    if mode not in ('DEPTH','ELEVATION'):
        warning('offset_mode','管端偏移定义不明。','LINK_OFFSETS mode is unknown.')
        mode=None
    meta=getattr(out,'meta',{}) or {}
    outflow=meta.get('flow')
    flow=options.get('FLOW_UNITS',outflow)
    if flow not in _FLOW:flow=None
    length_unit='ft' if flow in _FLOW[:3] else ('m' if flow else None)
    n=meta.get('n',0)
    if type(n) is not int or n<0:n=0
    mismatch=bool(meta) and (not flow or outflow!=flow)
    if not _clock_match(options,meta):mismatch=True
    ids=meta.get('ids',{}) or {};vars_=meta.get('vars',{}) or {}
    props=meta.get('props',{}) or {};look={};coverage={}
    for family,objects in (('node',nodes),('link',links),('sub',subs)):
        names=ids.get(family,[]) or [];lookup={}
        for i,actual in enumerate(names):
            k=_key(actual)
            if k not in objects or k in lookup:mismatch=True
            lookup[k]=(actual,i)
        look[family]=lookup
        coverage[family]=dict(total=len(objects),saved=len(lookup.keys() & objects.keys()))
    def prop(family,k):
        if k not in look[family]:return None
        pp=props.get(family,[]) or []
        idx=look[family][k][1]
        return pp[idx] if idx<len(pp) and isinstance(pp[idx],(list,tuple)) else None
    cols=[j for j,t in enumerate(vars_.get('link',[]) or []) if t.get('code')==0]
    col=cols[0] if len(cols)==1 else None
    z={k:_num(_at(r,1)) for k,(_,r) in nodes.items()}
    for k,val in z.items():
        pp=prop('node',k)
        if pp and val is not None and not _near(val,_num(_at(pp,1))):mismatch=True
    if mismatch:
        warning('out_mismatch','INP 与 OUT 的单位、报告设置或对象属性不符，已停用流量极值。','INP and OUT units, reporting interval or object properties disagree. Flow extrema are disabled.')
    partial=not n or mismatch or any(v['saved']<v['total'] for v in coverage.values())
    if not n:
        warning('no_out','缺少有效的 OUT 报告时刻，仅显示模型关系。','No saved OUT periods. Only model relationships are shown.')
    elif partial and not mismatch:
        warning('subset','OUT 只覆盖部分模型对象。未保存的对象不按零处理。','OUT covers only some model objects. Unreported objects are not treated as zero.')
    if target not in look['node']:
        warning('node_missing','所选节点没有保存到 OUT。','The selected node is absent from OUT.')
    graph=defaultdict(set);reverse=defaultdict(set);adjacent=[]
    for key,(sec,r) in links.items():
        a,b=_key(_at(r,1)),_key(_at(r,2))
        if a not in nodes or b not in nodes:
            warning('endpoint','有连接引用缺失节点，已从可达关系中排除。','A link with a missing endpoint was excluded from reachability.')
        else:
            graph[a].add(b);reverse[b].add(a)
        if target in (a,b):adjacent.append((key,sec,r,a,b))
    up=_walk([target],reverse);down=_walk([target],graph)
    in_cycle=bool((up & down)-{target}) or target in graph[target]
    cycle=in_cycle or _cyclic(up,graph) or _cyclic(down,graph)
    if cycle:
        warning('cycle','该节点或其可达支路存在环路。上下游按输入方向查找，可能重叠。','There is a directed cycle here or on a reachable branch. Upstream and downstream sets can overlap.')
    rev_sub=defaultdict(set);sub_graph=defaultdict(set);drains=defaultdict(set)
    for k,(_,r) in subs.items():
        dest=_key(_at(r,2))
        if dest in nodes and dest in subs:
            warning('ambiguous_outlet','有出口编号同时匹配节点和汇水区，已排除该连接。','An outlet ID matches both a node and a subcatchment. The ambiguous connection was excluded.')
        elif dest in nodes:drains[dest].add(k)
        elif dest in subs:rev_sub[dest].add(k);sub_graph[k].add(dest)
        else:
            warning('unknown_outlet','有汇水区出口无法识别。','An unrecognized subcatchment outlet was excluded.')
    sub_cycle=_cyclic(subs.keys(),sub_graph)
    if sub_cycle:
        warning('subcycle','模型内存在汇水区出口环路，不能视为已排向节点。','A subcatchment outlet cycle is present. It does not establish a drainage path to a node.')
    direct=drains.get(target,set())
    via_sub=_walk(direct,rev_sub)-direct
    via_links=_walk([k for key in up-{target} for k in drains.get(key,())],rev_sub)
    indirect=(via_links|via_sub)-direct
    lateral=[]
    for sec,idx in [('INFLOWS',0),('DWF',0),('RDII',0),('GROUNDWATER',2),('LID_USAGE',9)]:
        if any(_key(_at(r,idx))==target and (sec not in ('INFLOWS','DWF') or _key(_at(r,1))=='flow')
               for r in rows[sec]):lateral.append(sec)
    if lateral:
        warning('lateral','此处还存在其他入流配置，不能仅由汇水区出口解释入流。','Additional inflow settings are present. Subcatchment outlets alone do not explain inflow.')
    if any(len(r)>=(5 if _at(r,2) and r[2].upper() in ('NORMAL','FREE') else 6)
           and r[-1].upper() not in ('NO','YES','*','') for r in rows['OUTFALLS']):
        warning('outfall_return','排口可能返排至地表。此处不沿返排关系追踪。','An outfall may route back to a subcatchment. Surface returns are excluded from reachability.')
    if any(sec!='CONDUITS' and (_key(_at(r,1)) in down or _key(_at(r,2)) in up) for sec,r in links.values()):
        warning('devices','可达关系包含泵、堰等非管连接，不代表实际启闭状态。','Static reachability includes non-conduit devices. It does not establish their operating state.')
    shapes={}
    for r in rows['XSECTIONS']:
        k=_key(r[0])
        shapes[k]=(_at(r,1) or '').upper() if k not in shapes else None
    local=[]
    for key,sec,r,a,b in adjacent:
        src=nodes[a][1][0] if a in nodes else _at(r,1)
        dst=nodes[b][1][0] if b in nodes else _at(r,2)
        direction='loop' if a==b else ('out' if a==target else 'in')
        opp={'out':'in','in':'out','loop':'loop'}[direction]
        pp=prop('link',key)
        bad=mismatch or a not in nodes or b not in nodes
        if pp:
            if _at(pp,0)!=_LINK.index(sec):bad=True
            if sec=='CONDUITS' and len(pp)>=5:
                length=_num(_at(r,3))
                if length and length>0 and not _near(length,_num(pp[4])):bad=True
        obj=dict(id=r[0],kind=sec,to=dst,other=dst if a==target else src,direction=direction,
                 positive_direction=direction,negative_direction=opp,
                 from_invert=z.get(a),to_invert=z.get(b),shape=shapes.get(key),
                 from_z=None,to_z=None,from_offset=None,to_offset=None,
                 from_requested_z=None,to_requested_z=None,length=None,geometry='unknown',
                 drop=None,slope_pct=None,adverse=None,positive=None,positive_i=None,
                 negative=None,negative_i=None,status='missing',valid=0)
        obj['from']=src
        _geometry(obj,r,shapes.get(key),mode,(z.get(a),z.get(b)),None if bad else pp,warning)
        if not _offsets_match(obj,pp):bad=True
        if bad:
            obj['status']='mismatch'
            warning('link_mismatch','有连接属性不匹配或端点不全，已隐藏对应流量。','Flow is unavailable for a link with mismatched properties or incomplete endpoints.')
        else:
            actual=look['link'].get(key,(None,None))[0]
            _extrema(obj,out,actual,col,n)
        if obj['status']!='ok':
            partial=True
            warning('link_missing','相邻连接流量未报、缺值或不匹配，未计算该连接的正反流极值。','A link has missing, incomplete or mismatched flow data. Its positive and negative extrema are omitted.')
        local.append(obj)
    if not adjacent:
        warning('isolated','没有查到相邻连接。','No adjacent links found.')
    return dict(node=nodes[target][1][0],kind=nodes[target][0],flow=flow,length_unit=length_unit,
                invert=z[target],offset_mode=mode,n=n,direct=_names(subs,direct),
                indirect=_names(subs,indirect),via_sub=_names(subs,via_sub),via_network=_names(subs,via_links),
                upstream=_names(nodes,up-{target}),downstream=_names(nodes,down-{target}),
                adjacent_in=_names(nodes,reverse[target]-{target}),adjacent_out=_names(nodes,graph[target]-{target}),
                cycle=cycle,in_cycle=in_cycle,sub_cycle=sub_cycle,partial=partial,coverage=coverage,
                node_saved=target in look['node'] and not mismatch and bool(n),
                links=local,inflow_sections=lateral,warnings=list(notices.values()))
