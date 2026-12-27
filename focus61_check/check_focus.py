"""Read-only, offline audit of the Brookside LPS Focus archive. Python 3.11 stdlib.

No imports from Flowline, no solver, no writes. --prototype reads the original
development evidence through a local adapter. --lesson pins the complete example.
"""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import hashlib
import itertools
import json
import math
import re
import stat
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SOURCE = '44268b9822ecee0f6e2732d6ec3f65522e892294677ca31cb0f5691a4af87542'
ENGINE = '217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
HISTORICAL = '79788f3fb940fdb1c05c8667817a041be87c78e5189931a021198d62654b4600'
PROFILE = '1bf6bc64f70e18b1e50148e100a4dcafe99f95529e9f3bf018c22b63fa3d1255'
SEARCH = ('49b4638416ffcbd6','b7f8883f7ec29a6a','38152508f8bde737')
REFINED = ('583715a29fef7563','5c4823ae624b799a','45916864374a8066','29cccb2fd99d205a')
STEPS = [(5,300),(2,300),(1,300),(1,1)]
RAIN = [4,9,18,28,45,74,52,34,21,15,9,4]
PATTERNS = dict(record=RAIN, reverse=RAIN[::-1], front=sorted(RAIN,reverse=True),
                back=sorted(RAIN), flat=[sum(RAIN)/12]*12,
                high=[1.25*z for z in RAIN], low=[.75*z for z in RAIN])
T0 = dt.datetime(2024,7,16,8)
EPOCH = (T0-dt.datetime(1899,12,30)).total_seconds()/86400
MODEL_FILES = ('model.inp','model.rpt','model.out')
HEADER = """; Flowline RG screening only. Check site feasibility, soil and inflow routing.
; Replaces mixed cover proportionally. Existing non-LID impervious percent and width unchanged.
[LID_CONTROLS]
FL_RG RG
FL_RG SURFACE 150 0.1 0 0 0
FL_RG SOIL 500 0.45 0.25 0.1 15 10 90

[LID_USAGE]
; Subcatchment RG Units Area Width InitSat FromImp ToPerv
"""

class Invalid(ValueError):
    pass

def need(condition, label):
    if not condition:
        raise Invalid(label)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def numeric(x):
    need(type(x) in (int,float) and math.isfinite(x), 'expected a finite number')
    return x

def compare(actual, expected, name='result'):
    """Require exact field set, list order and logical types. Only floats have tolerance."""
    if isinstance(expected,dict):
        need(isinstance(actual,dict) and actual.keys()==expected.keys(), name+' fields')
        for k,v in expected.items():
            compare(actual[k], v, name+'.'+k)
    elif isinstance(expected,list):
        need(isinstance(actual,list) and len(actual)==len(expected), name+' list size')
        for i,v in enumerate(expected):
            compare(actual[i], v, f'{name}[{i}]')
    elif type(expected) is float:
        need(math.isclose(numeric(actual),expected,abs_tol=2e-11,rel_tol=2e-13), name+' value')
    else:
        need(type(actual) is type(expected) and actual==expected, name+' mismatch')

def local(p, folder=False):
    info = p.lstat()
    need((stat.S_ISDIR if folder else stat.S_ISREG)(info.st_mode) and
         not getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
         'not a regular local path')
    return info.st_size

def read(p, mib=24):
    need(0 < local(p) <= mib * 1048576, 'unexpected file size')
    return p.read_bytes()

def parse(raw):
    def unique(pairs):
        obj = dict(pairs)
        need(len(obj)==len(pairs), 'duplicate JSON field')
        return obj
    return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique,
                      parse_float=lambda s:numeric(float(s)),parse_constant=numeric)

class Archive:
    """Enumerate local names first. Never open a path supplied by untrusted metadata."""
    prototype = False

    def __init__(self, root):
        self.root = Path(root).absolute()
        local(self.root,True)
        manifest = parse(read(self.root/'Manifest.json',2))
        need(manifest['schema']=='Flowline.focus-manifest/1','manifest schema')
        self.files = manifest['files']
        need(isinstance(self.files,dict) and {'Source.inp','Focus.json'}<=self.files.keys() and
             2<=len(self.files)<=1500,'manifest entries')
        names = {}
        def walk(folder,depth):
            need(depth<6,'unexpected nesting')
            for f in folder.iterdir():
                if stat.S_ISDIR(f.lstat().st_mode):
                    local(f,True)
                    walk(f,depth+1)
                else:
                    key = f.relative_to(self.root).as_posix()
                    if key!='Manifest.json':
                        names[key] = local(f)
                        need(len(names)<=1500,'too many files')
        walk(self.root,0)
        need(names.keys()==self.files.keys() and len({n.casefold() for n in names})==len(names)
             and sum(names.values())<=5000*1048576,'missing, extra or ambiguous file')
        for name in names:
            if name.startswith('Models/'):
                need(re.fullmatch(r'Models/[0-9a-f]{64}/model\.(inp|rpt|out)',name),'unexpected evidence file')
            elif name not in ('Focus.json','Source.inp'):
                h = hashlib.sha256()
                with (self.root/name).open('rb') as stream:
                    for chunk in iter(lambda:stream.read(1048576), b''):
                        h.update(chunk)
                need(h.hexdigest()==self.files[name],'attachment digest')
        self.doc = parse(self.file('Focus.json'))
        self.source = self.file('Source.inp')

    def file(self, name):
        need(name in self.files,'missing evidence '+name)
        data = read(self.root/name)
        need(sha(data)==self.files[name],'manifest digest '+name)
        return data

    def evidence(self, h):
        return [self.file('Models/'+h+'/'+k) for k in MODEL_FILES]

    def finish(self, hashes):
        need({s for s in self.files if s.startswith('Models/')}==
             {'Models/'+h+'/'+name for h in hashes for name in MODEL_FILES},
             'orphaned or missing model evidence')

def section(input_data, tag):
    lines = input_data.split('['+tag+']',1)[1].split('[',1)[0].splitlines()
    return [s.split() for line in lines if (s:=line.split(';',1)[0].strip())]

def area(points):
    need(3<=len(points)<=2000 and all(len(xy)==2 and all(abs(numeric(v))<10000 for v in xy)
                                     for xy in points),'footprint polygon')
    return abs(math.fsum(x*b-y*a for (x,y),(a,b) in zip(points,points[1:]+points[:1])))*.5

def geometry(o, rows):
    g = o['layout']
    need(g['schema']=='Flowline.concept/1' and g['complete'] is True and g['units']=='m'
         and numeric(g['map_scale'])==1 and len(g['rows'])==len(rows),'layout metadata')
    need({q['id'] for q in g['rows']}==rows.keys(),'layout IDs')
    total = 0.
    for q in g['rows']:
        r = rows[q['id']]
        need(q['kind']==r.get('method',o['kind']) and q['status']=='placed' and q['parts'],
             'layout assignment')
        placed = 0.
        for piece in q['parts']:
            value = area(piece['xy'])
            need(value>0 and abs(numeric(piece['area_m2'])-value)<1e-5 and
                 numeric(piece['clearance_m'])>=numeric(g['setback_m'])-1e-5,'piece area/setback')
            placed += value
        need(max(abs(numeric(z)-placed) for z in (q['area_m2'],q['placed_m2'],r['area_m2']))<1e-4,
             'zone area')
        total += placed
    need(max(abs(numeric(z)-total) for z in (o['area_m2'],g['placed_m2'],g['requested_m2']))<1e-4,
         'total site area')

def design(text, option):
    """Rebuild original input even if the (5,300,0) design was never run."""
    subs = {r[0]:r for r in section(text,'SUBCATCHMENTS')}
    rows = {r['id']:r for r in option['rows']}
    need(rows and len(rows)==len(option['rows']) and rows.keys()<=subs.keys(),'plan zone IDs')
    kind = option['kind']
    methods = {r.get('method',kind) for r in rows.values()}
    need(methods=={'deseal','rg'} if kind=='mixed' else methods=={kind} and kind in ('rg','deseal'),
         'plan measures')
    geometry(option,rows)
    gardens = []
    for zone,r in rows.items():
        old = subs[zone]
        a = 10000*float(old[3])
        before = float(old[4])
        after = numeric(r['after'])
        need(numeric(r['before'])==before and 0<=after<=before and
             abs(numeric(r['model_m2'])-a)<.00001 and numeric(r['area_m2'])>0,
             'land cover before/after')
        if r.get('method',kind)=='deseal':
            expected = a*(before-after)/100
            new = old[:4]+[format(after,'.15g')]+old[5:]
            text = text.replace('  '.join(old)+'\n','  '.join(new)+'\n')
        else:
            n = r['units']
            need(type(n) is int and n>0 and after==before,'garden count/cover')
            expected = n*numeric(r['unit_area_m2'])
            inflow = min(100.,100*10*expected/((a-expected)*before/100))
            need(abs(numeric(r['from_imperv_pct'])-inflow)<1e-8,'garden intake')
            gardens.append(f"{zone} FL_RG {n} {r['unit_area_m2']:.15g} 0 0 {r['from_imperv_pct']:.15g} 0\n")
        need(abs(expected-r['area_m2'])<.00001,'net measure area')
    need(abs(sum(r['area_m2'] for r in rows.values())-numeric(option['area_m2']))<.00001,'plan area')
    if gardens:
        text = text.rstrip()+'\n\n'+HEADER+''.join(gardens)
    need(sha(text.encode())[:16]==option['id'],'design identity '+option['id'])
    return text

def storm(text, values, route, step):
    rates = iter(values)
    def change(m):
        v = next(rates)
        return m[1]+(m[2] if v==float(m[2]) else format(v,'.15g'))
    text,count = re.subn(r'(?m)^(Storm +\S+ +\S+ +)([1-9]\d*)$',change,text)
    need(count==12,'input hyetograph')
    for key,n in [('ROUTING_STEP',route),('REPORT_STEP',step)]:
        text,count = re.subn('(?m)^('+key+r' +)\d\d:\d\d:\d\d$',
                             lambda m:m[1]+f'00:{n//60:02d}:{n%60:02d}',text)
        need(count==1,'time step option')
    return text.encode()

def table(text, name):
    need(text.count('\n  '+name+'\n')==1,'missing/duplicate RPT table '+name)
    lines = text.split('\n  '+name+'\n')[1].splitlines()
    rules = [i for i,t in enumerate(lines[:18]) if re.fullmatch(r'\s*-{10,}\s*',t)]
    need(len(rules)>=2,'RPT header '+name)
    data = {}
    for line in lines[rules[1]+1:]:
        if not line.strip():break
        key,*cells = line.split()
        need(key not in data,'repeated RPT ID')
        data[key] = cells
    return data

def report(raw, route, step, values, gardens):
    s = raw.decode().replace('\r\n','\n')
    need('VERSION 5.1 (Build 5.1.010)' in s and not re.search(r'(?m)^\s*ERROR\s+\d+',s)
         and all(s.count(token)==1 for token in ('Analysis begun on:','Analysis ended on:',
         'Total elapsed time:','Runoff Quantity Continuity','Flow Routing Continuity',
         'Node Flooding Summary','Outfall Loading Summary')),'RPT build, completeness or errors')
    def field(k, block=s):
        matches = re.findall(r'^[ \t]*'+re.escape(k)+r'[ \t]*(?:\.+|:)[ \t]+([^\n]+)',block,re.M)
        need(len(matches)==1,'RPT missing/duplicate '+k)
        return matches[0].strip()
    for k,expect in [('Flow Units','LPS'),('Flow Routing Method','DYNWAVE'),
                     ('Starting Date','JUL-16-2024 08:00:00'),('Ending Date','JUL-16-2024 12:00:00'),
                     ('Report Time Step',f'00:{step//60:02d}:{step%60:02d}'),
                     ('Routing Time Step',f'{route}.00 sec'),('Variable Time Step','YES')]:
        need(field(k)==expect,'RPT '+k)
    need(float(field('Maximum Time Step').split()[0])==route,'RPT routing maximum')
    need(('LID Performance Summary' in s)==bool(gardens) and
         (not gardens or {k:v[0] for k,v in table(s,'LID Performance Summary').items()}==
          dict.fromkeys(gardens,'FL_RG')),'RPT rain garden identities')
    runoff,hyd = s.split('Runoff Quantity Continuity')[1].split('Flow Routing Continuity')
    need('hectare-m' in runoff and '10^6 ltr' in hyd,'RPT volume unit')
    rain = float(field('Total Precipitation',runoff).split()[1])
    need(abs(rain-math.fsum(values)/6)<.00051,'RPT precipitation')
    volume = round(float(field('Surface Runoff',runoff).split()[0])*10000,6)
    err = float(field('Continuity Error (%)',runoff))
    routing = float(field('Continuity Error (%)',hyd))
    nc = float(field('Percent Not Converging'))
    loss = float(field('Flooding Loss',hyd).split()[1])*1000.
    need(volume>5 and volume%10==0 and abs(err)<=5 and abs(routing)<=5 and 0<=nc<=5
         and 0<=loss<1e6,'RPT continuity, convergence or volume')
    depth = table(s,'Node Depth Summary')
    need(list(depth)==[f'J{i}' for i in range(1,12)]+['Out1'] and
         len(table(s,'Subcatchment Runoff Summary'))==12,'RPT object list')
    block = s.split('Node Flooding Summary')[1].split('Outfall Loading Summary')[0]
    records = {}
    if 'No nodes were flooded.' in block:
        need('10^6 ltr' not in block and not re.search(r'(?m)^\s*J\d+\s+',block),'ambiguous zero flood')
    else:
        need('10^6 ltr' in block and 'LPS' in block and 'Meters' in block,'RPT flood units')
        for key,row in table(s,'Node Flooding Summary').items():
            need(key in depth and len(row)==6 and int(row[2])==0 and
                 re.fullmatch(r'0[0-3]:[0-5]\d|04:00',row[3]),'flood time')
            records[key] = dict(hours=float(row[0]),peak=float(row[1]),
                                volume_m3=float(row[4])*1000,pond_depth_m=float(row[5]))
            need(all(0<=v<1e6 for v in records[key].values()),'invalid flood record')
        need(records,'empty flood table without explicit zero')
    warnings = (['node_flooding'] if records else [])+(['nonconvergence'] if nc else [])
    return dict(volume_m3=volume,rain_mm=rain,routing_pct=routing,runoff_pct=err,nc_pct=nc,
                flood_m3=loss,warnings=warnings,records=records,depth=depth,
                report_hash=sha(s.partition('Analysis begun on:')[0].rstrip().encode()))

def binary(raw, step, values, rpt):
    """Decode all samples. The SWMM date stamps here include a one millisecond bias."""
    need(struct.unpack_from('<7i',raw)==(516114522,51000,4,12,12,11,0),'OUT header')
    pos,props,offset,n,err,magic = struct.unpack_from('<6i',raw,-24)
    need(pos==28 and err==0 and magic==516114522 and n==14400//step-1,'OUT footer')
    def names(k):
        nonlocal pos
        result = []
        for _ in range(k):
            size, = struct.unpack_from('<i',raw,pos)
            pos += 4
            need(0<size<64 and pos+size<=props,'OUT name length')
            result.append(raw[pos:pos+size].decode('ascii'))
            pos += size
        return result
    zones,nodes,pipes = names(12),names(12),names(11)
    need(zones==[f'S{i}' for i in range(1,13)] and nodes==list(rpt['depth']) and
         pipes==[f'P{i}' for i in range(1,12)] and pos==props,'OUT object order')
    for count,ids in [(12,(1,)),(12,(0,2,3)),(11,(0,4,4,3,5))]+[(0,tuple(range(k))) for k in (8,6,5,15)]:
        size = 1+len(ids)
        need(struct.unpack_from(f'<{size}i',raw,pos)==(len(ids),*ids),'OUT field order')
        pos += 4*(size+count*len(ids))
    start,interval = struct.unpack_from('<di',raw,pos)
    record = struct.Struct('<d238f')
    need(abs(start-EPOCH)<1e-8 and interval==step and pos+12==offset and
         len(raw)==offset+n*record.size+24,'OUT dimensions and timing')
    runoff = []
    flood = []
    sys_index = 1+12*8+12*6+11*5
    j8 = 1+12*8+6*nodes.index('J8')
    saved_depth = 0.
    for i in range(n):
        v = record.unpack_from(raw,offset+i*record.size)
        sec = (i+1)*step
        need(all(map(math.isfinite,v)) and abs((v[0]-start)*86400-sec-.001)<2e-6,
             'OUT missing, invalid or shifted tick')
        rain = values[(sec+1)//600] if sec+1<7200 else 0.
        need(abs(v[1]-rain)<.00002,'OUT precipitation clock')
        runoff.append(v[sys_index+4])
        flood.append(v[sys_index+10])
        need(flood[-1]>=0 and flood[-1]==v[j8+5],'unexpected non-J8 sampled flooding')
        saved_depth = max(saved_depth,v[j8])
    need(flood[0]==flood[-1]==0 and max(flood)<=rpt['records'].get('J8',{}).get('peak',0)+.0051,
         'OUT flood vs RPT')
    need(abs(float(rpt['depth']['J8'][-1])-saved_depth*.3048)<.0051,'RPT/OUT J8 saved depth')
    peak = max(runoff)
    need(peak>0,'no saved runoff peak')
    when = T0+dt.timedelta(seconds=(runoff.index(peak)+1)*step)
    return dict(peak=peak,peak_time=when.isoformat(),sampled_flood_m3=math.fsum(flood)*step*.001,
                flood_peak=max(flood),out_hash=sha(raw))

class Prototype:
    """Read the internal trial in-place. This mode makes no claim about a release manifest."""
    prototype = True
    def __init__(self, root):
        root = Path(root).absolute()
        local(root,True)
        self.doc = parse(read(root/'Run.json'))
        self.source = read(root/'Source.inp')
        s = parse(read(root/'Sources.json'))
        need(re.fullmatch(r'focus-[a-z0-9_]+',s['folder']),'prototype folder')
        self.root = root/s['folder']
        local(self.root,True)
        self.files = s['files']
    def evidence(self, h):
        local(self.root/h,True)
        raw = [read(self.root/h/name) for name in MODEL_FILES]
        need(all(sha(b)==self.files[h+'/'+name] for name,b in zip(MODEL_FILES,raw)),'trial digest')
        return raw
    def finish(self, hashes):
        need(set(self.files)=={h+'/'+s for h in hashes for s in MODEL_FILES},'prototype model count')

def flags(old,new):
    causes = []
    changed = []
    def add(key,u,node,x,y,source='RPT',eps=0):
        causes.append(dict(reason=key,unit=u,base=x,design=y,source=source,node=node,
                           tolerance=eps,change=None if x is None else y-x))
    units = {'hours':'h','peak':'LPS','volume_m3':'m³','pond_depth_m':'m'}
    for name,row in sorted(new['records'].items()):
        before = old['records'].get(name)
        if before is None:
            changed.append(name)
            add('new','LPS',name,None,row['peak'])
        else:
            raised = [k for k in sorted(row) if row[k]>before[k]]
            if raised:changed.append(name)
            for k in raised:
                add(k,units[k],name,before[k],row[k])
    if new['flood_m3']>old['flood_m3']:
        add('flood_loss_m3','m³',None,old['flood_m3'],new['flood_m3'])
    for k,u in [('sampled_flood_m3','m³'),('flood_peak','LPS')]:
        eps = max(1e-7,abs(old[k])*1e-6)
        if new[k]>old[k]+eps:
            add(k,u,None,old[k],new[k],'OUT',eps)
    return causes,changed

def pair(old,new,doc):
    reasons,nodes = flags(old,new)
    selected = doc['node']
    limit = doc['ceiling']
    q,v = old['peak'],old['volume_m3']
    dq,dv = q-new['peak'],v-new['volume_m3']
    peak = 100*dq/q
    lower = 100*(dv-10)/(v-5)
    targets = doc['goal']
    why = 'ok'
    if reasons:
        why = 'flooding'
    elif min(dq,dv)<0:
        why = 'worse'
    elif dq<=max(1e-12,1e-6*q) and dv<=10.00000001:
        why = 'no_gain'
    elif peak<targets['peak_pct'] or (targets['volume_pct']>0 and
            (dv<=10.00000001 or lower<targets['volume_pct'])):
        why = 'target'
    keys = ('peak','volume_m3','peak_time','rain_mm','routing_pct','runoff_pct',
            'nc_pct','flood_m3','warnings','input_sha256')
    cell = {k:new[k] for k in keys}
    cell.update(base_peak=q,base_volume_m3=v,peak_pct=peak,volume_pct=100*dv/v,lower_pct=lower,
                pass_goal=why=='ok',clear=why in ('ok','target'),reason=why,nodes=nodes,
                node_values=[dict(id=n,base=old['records'].get(n),design=new['records'][n]) for n in nodes[:6]])
    pre = old['records'].get(selected,{}).get('peak',0.)
    post = new['records'].get(selected,{}).get('peak',0.)
    recorded = selected in new['records']
    blocked = limit is not None and (post>limit or limit==0 and recorded)
    return dict(cell=cell,from_node=pre,to_node=post,difference=round(post-pre,7),recorded=recorded,
                flags=reasons,unit='LPS',exceeds=blocked,passed=why=='ok' and not blocked,
                at_resolution=0<abs(post-pre)<=.01000001,convergence=[old['nc_pct'],new['nc_pct']])

def totals(cells, schedule, settings):
    """Group independently by event, by run configuration and by common routing limit."""
    items = []
    events = sorted({k[2] for k in schedule})
    routes = {r for r,p in settings}
    for code,data in cells.items():
        rejected = [list(k) for k in schedule if k in data and not data[k]['passed']]
        missing = [list(k) for k in schedule if k not in data]
        changes,near,report_changes = [],[],[]
        for i in events:
            differences = [data[k]['difference'] for k in data if k[2]==i]
            if differences and min(differences)<0:
                if max(differences)>0:changes.append(i)
                if max(differences)>=-.01000001:near.append(i)
            for route in routes:
                pairs = {(v['from_node'],v['to_node']) for (r,p,event),v in data.items() if r==route and event==i}
                if len(pairs)>1:
                    report_changes.append(i)
                    break
        peaks = []
        for r,p in settings:
            group = [v for k,v in data.items() if k[:2]==(r,p)]
            if len(group)==len(events):
                peaks.append(dict(route=r,step=p,original=max(v['from_node'] for v in group),
                                  peak=max(v['to_node'] for v in group),passed=sum(v['passed'] for v in group)))
        warning = any(x is None or x>0 for v in data.values() for x in v['convergence'])
        if missing:status = 'stopped' if rejected else 'incomplete'
        elif rejected:status = 'failed'
        elif changes or report_changes:status = 'unstable'
        elif len(routes)<2:status = 'insufficient'
        elif any(z['original']-z['peak']<=.01000001 for z in peaks):status = 'unresolved'
        else:status = 'review' if warning else 'consistent'
        items.append(dict(layout=code,status=status,peaks=peaks,missing=missing,rejected=rejected,
                          sign_changes=changes,near_zero=near,report_changes=report_changes,
                          convergence_warning=warning))
    return dict(items=items,consistent=[o['layout'] for o in items if o['status']=='consistent'],
                reference_count=len(set().union(*cells.values())),paired_count=sum(map(len,cells.values())))

def turns(items):
    result = []
    for a,b in itertools.combinations([v for v in items if v['status'] in ('consistent','review')],2):
        relation = []
        for x,y in zip(a['peaks'],b['peaks'],strict=True):
            need(all(x[k]==y[k] for k in ('route','step','original')),'incompatible ranking references')
            delta = round(x['peak']-y['peak'],6)
            if abs(delta)>.010001:
                relation.append(dict(route=x['route'],step=x['step'],delta=delta))
        flips = []
        for x,y in itertools.combinations(relation,2):
            if x['delta']*y['delta']<0:
                kind = 'report' if x['route']==y['route'] else 'routing' if x['step']==y['step'] else 'both'
                flips.append(dict(left=x,right=y,kind=kind))
        if flips:
            result.append(dict(a=a['layout'],b=b['layout'],reversals=flips))
    return result

def metadata(doc, source, lesson):
    need(doc['schema']=='Flowline.focus/1' and doc['flow']=='LPS' and doc['unit']=='L/s' and
         doc['engine']==ENGINE and sha(source)==doc['source_sha256']==SOURCE,'Brookside identity')
    need(doc['node'] in [f'J{j}' for j in range(1,12)] and
         (doc['ceiling'] is None or numeric(doc['ceiling'])>=0),'node or ceiling')
    need(set(doc['goal'])=={'peak_pct','volume_pct'} and
         all(0<=numeric(x)<=100 for x in doc['goal'].values()),'targets')
    need(doc['issues']==[],'trial errors present, cannot certify missing or failed evidence')
    settings = [tuple(z) for z in doc['settings']]
    need(settings and settings[0]==STEPS[0] and settings==[z for z in STEPS if z in settings] and
         all(type(x) is int for z in settings for x in z),'settings')
    events = doc['events']
    codes = [e['code'] for e in events]
    need(2<=len(events)<=8 and codes[0]=='record' and len(set(codes))==len(events),'events')
    for e in events:
        code = e['code']
        need(code in PATTERNS or code=='custom','unsupported rainfall type')
        values = e['values']
        need(len(values)==12 and all(0<=numeric(x)<=200 for x in values) and sum(values)>0
             and 'grid' not in e and e['step_s']==600 and e['profile_id']==PROFILE,'rainfall profile')
        if code!='custom':
            compare(values,list(map(float,PATTERNS[code])),code+' intensities')
        compare(e['rain_mm'],math.fsum(values)/6,'storm depth')
        tail = next(j for j,x in enumerate(reversed(values)) if x)
        compare(e['dry_tail_s'],7200+tail*600,'dry tail')
    opts = {o['id']:o for o in doc['options']}
    need(len(doc['options'])==len(opts) and 1<=len(opts)<=7,'number of options')
    search = [k for k,o in opts.items() if o['origin']=='search']
    need(1<=len(search)<=3 and list(opts)[:len(search)]==search,'original options')
    text = source.decode('utf-8')
    models = {}
    for k,o in opts.items():
        need(re.fullmatch('[0-9a-f]{16}',k) and ((k in search and o['seed'] is None) or
             (o['origin']=='refine' and o['seed'] in search and o['kind']=='mixed')),'layout lineage')
        models[k] = design(text,o)
        if o['origin']=='refine':
            key = lambda card:{(r['id'],r.get('method',card['kind'])) for r in card['rows']}
            need(key(o)==key(opts[o['seed']]),'refined layout switched its zones')
        if 'constraints' in doc:
            c = doc['constraints']
            need(o['area_m2']<=numeric(c['budget_m2'])+1e-6 and o['kind'] in c['methods']
                 and o['layout']['setback_m']==numeric(c['setback_m'])
                 and all(p['area_m2']+1e-6>=numeric(c.get('min_piece_m2',0)) for r in o['layout']['rows']
                         for p in r['parts']),'constraint violation')
    if lesson:
        need(doc['node']=='J8' and doc['ceiling'] is None and settings==STEPS and codes==list(PATTERNS)
             and tuple(opts)==SEARCH+REFINED and search==list(SEARCH)
             and all(opts[k]['seed']==SEARCH[0] for k in REFINED),'lesson scope')
        compare(doc['goal'],dict(peak_pct=.1,volume_pct=.3),'lesson targets')
        need(doc['constraints']['budget_m2']==800 and doc['constraints']['setback_m']==1,'lesson constraints')
    return settings,events,opts,models

def plan_token(p):
    def norm(x):
        if type(x) is float and x.is_integer() and abs(x)<2**53:return int(x)
        if type(x) is list:return [norm(a) for a in x]
        if type(x) is dict:return {k:norm(v) for k,v in x.items()}
        return x
    value = norm({k:v for k,v in p.items() if k!='plan_sha256'})
    return sha(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())

def attachments(archive,models,schedule,lesson):
    """Cross-check editable plans, vertices and tabular evidence with the verified matrix."""
    if archive.prototype:return {}
    doc = archive.doc
    titles = {
        'Trials':'option id storm event routing_s report_s status node units limit base_flood_peak design_flood_peak delta_peak node_record surface_peak_reduction_pct volume_reduction_pct lower_pct base_nc_pct design_nc_pct base_sha256 design_sha256',
        'Flags':'option id storm event routing_s report_s source reason node units before after change program_tolerance',
        'Layouts':'option id status parent catchment method area_m2 total_m2_repeated units from_imperv_pct source_inp',
        'Footprints':'option type layer catchment part part_area_m2_repeated vertex x_m y_m'}
    expected = {k:[] for k in titles}
    packets = {(x['layout'],x['route'],x['step'],x['event']):x for x in doc['data']}
    polylines = []
    design_names = set()
    constraints = doc.get('constraints',{})
    for n,card in enumerate(doc['options'],1):
        key = card['id']
        fname = f'{n:02d}-{key}'
        base = 'Layouts/'+fname
        design_names.update([base+'.inp',base+'.json'])
        if lesson or base+'.inp' in archive.files or base+'.json' in archive.files:
            plan = parse(archive.file(base+'.json'))
            need(archive.file(base+'.inp')==models[key].encode() and
                 plan['schema']=='Flowline.storm-plan/1' and plan['source_sha256']==SOURCE and
                 plan['input_sha256']==sha(models[key].encode()) and plan['flow']=='LPS','editable plan source')
            for stage in [plan,*plan.get('stages',[])]:
                need(plan_token(stage)==stage['plan_sha256'],'editable plan checksum')
            for field in ('kind','id','rows','area_m2'):
                compare(plan[field],card[field],'editable plan '+field)
            for field in ('protected','caps_m2','budget_m2'):
                if field in constraints:
                    target = constraints[field]
                    compare(plan[field],float(numeric(target)) if field=='budget_m2' else target,'plan '+field)
        for row in card['rows']:
            need(row['id'] not in constraints.get('protected',[]) and
                 row['area_m2']<=constraints.get('caps_m2',{}).get(row['id'],math.inf)+.00001,
                 'protected area or budget')
            expected['Layouts'].append([n,key,doc['summary']['items'][n-1]['status'],card['seed'],
                row['id'],row.get('method',card['kind']),row['area_m2'],card['area_m2'],
                row.get('units'),row.get('from_imperv_pct'),fname+'.inp'])
        for row in card['layout']['rows']:
            layer = f"FL_{n:02d}_{row['kind'].upper()}"
            for j,piece in enumerate(row['parts'],1):
                polylines.append([layer,piece['xy']])
                for m,xy in enumerate(piece['xy'],1):
                    expected['Footprints'].append([n,row['kind'],layer,row['id'],j,piece['area_m2'],m,*xy])
        for r,p,i in schedule:
            ref = [n,key,i+1,doc['events'][i]['code'],r,p]
            rec = packets.get((key,r,p,i))
            status = 'not_run'
            values = [None]*11
            if rec:
                result = rec['result']
                cell = result['cell']
                status = cell['reason']
                values = [result['from_node'],result['to_node'],result['difference'],result['recorded'],
                          cell['peak_pct'],cell['volume_pct'],cell['lower_pct'],*result['convergence'],
                          rec['input'],cell['input_sha256']]
                for f in result['flags']:
                    expected['Flags'].append(ref+[f[k] for k in ('source','reason','node','unit','base',
                                                                'design','change','tolerance')])
                if result['exceeds']:
                    if cell['pass_goal']:status = 'ceiling'
                    limit = doc['ceiling']
                    expected['Flags'].append(ref+['RPT','ceiling',doc['node'],doc['unit'],limit,
                        result['to_node'],result['to_node']-limit,0])
            expected['Trials'].append(ref+[status,doc['node'],doc['unit'],doc['ceiling']]+values)
    actual_names = {nm for nm in archive.files if nm.startswith('Layouts/')}
    if actual_names or lesson:need(actual_names==design_names,'unexpected layout files')
    result = {}
    for k,rows in expected.items():
        name = k+'.csv'
        if name not in archive.files and not lesson:continue
        raw = archive.file(name).decode('utf-8-sig').splitlines()
        actual = list(csv.reader(raw,strict=True))
        need(actual and actual[0]==titles[k].split() and len(actual)==len(rows)+1,'columns or count '+name)
        for j,(actual_row,want) in enumerate(zip(actual[1:],rows),2):
            need(actual_row==['' if v is None else str(v) for v in want],f'{name} row {j}')
        result[k] = len(rows)
    if lesson or 'Footprints.dxf' in archive.files:
        doc_text = archive.file('Footprints.dxf').decode('ascii').replace('\r\n','\n')
        need('\n$INSUNITS\n70\n6\n' in doc_text and '\nENTITIES\n' in doc_text,'DXF units and entities')
        entities = []
        for block in doc_text.split('\nENTITIES\n')[1].split('0\nLWPOLYLINE\n')[1:]:
            lines = block.splitlines()
            need(lines[2]=='8' and lines[6]=='90' and lines[8:10]==['70','1'],'DXF open line')
            layer = lines[3]
            if re.fullmatch(r'FL_\d{2}_(RG|DESEAL)',layer):
                coords = []
                for v in range(int(lines[7])):
                    a,b,c,d = lines[10+4*v:14+4*v]
                    need(a=='10' and c=='20','DXF vertex')
                    coords.append([float(b),float(d)])
                entities.append([layer,coords])
        compare(entities,polylines,'DXF layout')
    return result

def verify(archive, lesson=False, cache=None):
    doc = archive.doc
    settings,events,opts,models = metadata(doc,archive.source,lesson)
    schedule = [(r,p,i) for r,p in settings for i in range(len(events))]
    all_cases = {}
    def measure(text, key):
        r,p,i = key
        values = events[i]['values']
        expected = storm(text,values,r,p)
        h = sha(expected)
        need(h not in all_cases,'duplicate model input')
        # cache is supplied only by in-process tests with immutable evidence.
        if cache is None or h not in cache:
            raw,rpt,out = archive.evidence(h)
            need(raw==expected,'different model source or time settings')
            gardens = [v[0] for v in section(text,'LID_USAGE')] if '[LID_USAGE]' in text else []
            info = report(rpt,r,p,values,gardens)
            info.update(binary(out,p,values,info),input_sha256=h)
            if cache is not None:cache[h] = info
        else:
            info = cache[h]
        all_cases[h] = info
        return info
    refs = {key:measure(archive.source.decode('utf-8'),key) for key in schedule}
    data = doc['data']
    need(isinstance(data,list) and 0<len(data)<=len(opts)*len(schedule),'matrix row count')
    matrix = {code:{} for code in opts}
    worst = max(schedule[:len(events)],key=lambda k:refs[k]['records'].get(doc['node'],{}).get('peak',0))
    for code,option in opts.items():
        order = schedule
        refined = option['origin']=='refine'
        if refined:
            seed = matrix[option['seed']]
            failures = [k for k in schedule if not seed[k]['passed']]
            priority = [max(failures,key=lambda k:settings.index(k[:2]))] if failures else []
            order = list(dict.fromkeys(priority+[worst]+schedule))
        done = matrix[code]
        for key in order:
            trial = measure(models[code],key)
            done[key] = pair(refs[key],trial,doc)
            if refined and not done[key]['passed']:break
        observed = [x for x in data if x['layout']==code]
        need(len(observed)==len(done),'unexplained missing, repeated or post-stop result '+code)
        for actual,(key,expected) in zip(observed,done.items()):
            r,p,i = key
            row = dict(layout=code,event=i,route=r,step=p,input=refs[key]['input_sha256'],result=expected)
            compare(actual,row,f'{code}/{r}/{p}/{i}')
    summary = totals(matrix,schedule,settings)
    need(len(data)==summary['paired_count'],'unknown layout')
    compare(doc['summary'],summary,'summary')
    reversals = turns(summary['items'])
    compare(doc['reversals'],reversals,'rank reversal')
    full = [it['layout'] for it in summary['items'] if not it['missing']]
    chosen = doc.get('chosen_by_user',False)
    need(type(chosen) is bool and doc['default'] in opts,'unknown selection')
    good = [it['layout'] for it in summary['items'] if not it['missing'] and not it['rejected']]
    initial = (good or full or list(opts))[0]
    if 'initial_default' in doc or 'chosen_by_user' in doc:
        need(doc['initial_default']==initial and (chosen or doc['default']==initial),'initial display layout')
    else:
        need(doc['default'] in (full or [next(iter(opts))]),'default must be a complete layout when available')
    count = len(all_cases)
    budget = len(schedule)*(len(opts)+1)
    for k,v in [('planned',budget),('performed',count),('skipped',budget-count)]:
        if k in doc or lesson:compare(doc[k],v,k)
    archive.finish(set(all_cases))
    digest = sha(''.join(h+all_cases[h]['report_hash']+all_cases[h]['out_hash']
                         for h in sorted(all_cases)).encode('ascii'))
    if lesson:
        need(initial==REFINED[0] and (chosen or doc['default']==initial)
             and digest==HISTORICAL,'lesson default or historical evidence')
        if not archive.prototype:
            need({'Focus.png','Focus.svg','Focus.psd','Focus.pdf','README.txt'}<=archive.files.keys(),
                 'missing lesson materials')
    tables = attachments(archive,models,schedule,lesson)
    return dict(ok=True,mode='prototype' if archive.prototype else 'archive',
                manifest_entries=None if archive.prototype else len(archive.files),csv_rows=tables,
                model_files=count*3,models=count,events=len(events),reference_count=len(refs),
                pairs=len(data),skipped=budget-count,history_match=digest==HISTORICAL,
                reversals=reversals,layouts=[dict(id=o['layout'],status=o['status'],
                passes=[v['passed'] for v in o['peaks']],rejected=len(o['rejected']),missing=len(o['missing']))
                for o in summary['items']])

if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--prototype',action='store_true',help='read Run.json and Sources.json instead')
    ap.add_argument('--lesson',action='store_true',help='require the complete seven-layout training archive')
    args = ap.parse_args()
    try:
        result = verify((Prototype if args.prototype else Archive)(args.folder),args.lesson)
    except (Invalid,KeyError,TypeError,ValueError,OverflowError,IndexError,OSError,struct.error,ArithmeticError) as e:
        print('REJECTED',str(e) if isinstance(e,Invalid) else type(e).__name__,file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result,indent=2,allow_nan=False))
