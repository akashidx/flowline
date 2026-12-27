"""Audit a Brookside/J8/03-front station folder against the native experiments.

Run with Python 3.11 or newer, standard library only. Never launches SWMM.
Use either the reference model alone or the matched S6 diagnostic case.
"""
from __future__ import annotations
import argparse,csv,io,json,sys,re,math
from datetime import timedelta
from pathlib import Path
sys.dont_write_bytecode=True
from reader import (EVENT,HERE,STEPS,TARGET,T0,REF_HASH,case,sha,read,local,require,load,near,Rejected,table,number)

EVIDENCE='4c63b71cd63efcddfa52c6a0acb68833c67ebce1024ce7176f14acfb6b0a25a9'
EXPECTED_ENGINE='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
LIVE=HERE.parent/'verify58/live-_j2vaq67'
LIVE_MANIFEST='b52d48b87c1754af1f3320eee2c8c2a35b0cb01a9c626ad7b38217bc013e5348'
ORIGINAL=('44268b9822ecee0f6e2732d6ec3f65522e892294677ca31cb0f5691a4af87542',
          '52fd8bd113e438e9d55d180d4872315d11121b0e7608947f4e82cc745a61d1f0')

def check_field(obj,name,expected,where):
    value=obj[name]
    if type(expected) in (float,int):
        require(type(value) in (float,int),where+' '+name+' is not numeric')
        near(value,expected,where+' '+name,1e-9)
    elif type(expected) is bool:require(expected is value,where+' '+name+' boolean')
    else:require(value==expected,where+' '+name+' mismatch')

def fields(obj,expect,where,optional=False):
    for name,v in expect.items():
        if not optional or name in obj:check_field(obj,name,v,where)

def network(net,trace,tag):
    """The network check is fixed to the signed, adverse-slope P8 connection at J8."""
    n=len(trace['flood'])
    fields(net,dict(node='J8',flow='LPS',invert=16.1,direct=['S9'],upstream=[],
               downstream=['J4','J5','J7','J10','Out1'],n=n),tag+' neighborhood')
    fields(net,dict(kind='JUNCTIONS',length_unit='m',offset_mode='DEPTH',indirect=[],via_sub=[],
               via_network=[],adjacent_in=[],adjacent_out=['J4'],cycle=False,in_cycle=False,
               sub_cycle=False,node_saved=True,partial=False),tag+' network',True)
    pipe=trace['pipe']
    require(len(net['links'])==1,'expected one incident pipe')
    link=net['links'][0]
    fields(link,{'id':'P8','from':'J8','to':'J4','length':126.6,'drop':16.1-16.7,
                 'slope_pct':100*(16.1-16.7)/126.6,'adverse':True,'positive':max(pipe),
                 'negative':min(pipe),'positive_i':pipe.index(max(pipe)),'negative_i':pipe.index(min(pipe))},
           tag+' P8')
    fields(link,dict(kind='CONDUITS',other='J4',direction='out',positive_direction='out',
                negative_direction='in',from_invert=16.1,to_invert=16.7,from_z=16.1,to_z=16.7,
                shape='CIRCULAR',geometry='input',status='ok',valid=n),tag+' P8',True)

def one(folder,record,snapshot,route,report,index):
    key=('Base','Design')[index]
    match=snapshot[f'{key}-{route}-{report}']
    obj=case(folder,route,report,index)
    for field in ('digest','side','details'):
        require(obj[field]==match[field],folder.name+' native '+field+' differs from same-storm reference')
    measure=obj['side'];info=obj['details'];q=obj['trace']['flood']
    fields(record,measure,folder.name)
    fields(record,dict(volume_m3=info['flood_m3'],hours=info['flooded_hours'],
               local_error=info['highest_error_pct'],flooded={'J8':measure['peak']},errors=[],
               warnings=['node_flooding','nonconvergence'],saved_i=q.index(max(q)) if max(q)>0 else None,
               saved_n=len(q),start=info['start'],missed=measure['peak']>0 and not any(q),
               input_sha256=sha(read(folder/'model.inp'))),folder.name,True)
    return obj

def trace_array(values,want,key):
    require(isinstance(values,list) and len(values)==len(want),key+' series length')
    for i,(a,b) in enumerate(zip(values,want,strict=True)):
        require(type(a) in (float,int) and math.isfinite(a) and abs(a-b)<1e-9,
                f'{key} native sample {i+1} differs')

def check_doc(doc,reader):
    pair=doc['choice']!=''
    sides=('base','design') if pair else ('base',)
    fields(doc,dict(node='J8',flow='LPS',unit='L/s',length='m',
               choice=TARGET if pair else ''),'identity')
    require(doc['event'] in ((EVENT,) if pair else ('project',EVENT)),'incorrect storm indicator')
    fields(doc,dict(schema='Flowline.station/1',start=T0.isoformat(),seconds=14400,variable=True,
               ponding=False,engine=EXPECTED_ENGINE,diagnostic=pair,screen='flooding' if pair else None,
               original_date=None),'scenario',True)
    require(len(doc['rows'])==len(STEPS),'expected the four teaching step configurations')
    confirmed=[];witness=[];last={}
    for j,(row,(route,report)) in enumerate(zip(doc['rows'],STEPS,strict=True),1):
        require(type(row['routing']) is int and type(row['report']) is int
                and (row['routing'],row['report'])==(route,report),'routing/report step or ordering')
        result=[]
        for i,k in enumerate(sides):
            native=reader(j,k,row[k],route,report,i)
            result.append(native)
            if j==len(STEPS):last[k]=native
        if pair:
            base,design=result
            require(base['trace']['rain']==design['trace']['rain'],'mismatched paired rainfall')
            d=round(design['side']['peak']-base['side']['peak'],2)
            check_field(row,'delta',d,'design minus reference RPT')
            require(not row.get('other_rises',[]),'expected no other flooding')
            witness.append(d)
        else:require(row['design'] is row['delta'] is None,'unexpected comparison in single-model run')
        confirmed.append(dict(route_s=route,report_s=report,n=result[0]['details']['n'],
              rpt=[u['side']['peak'] for u in result],saved=[u['side']['saved'] for u in result],
              signed_delta=witness[-1] if pair else None))
    expected='single' if not pair else ('flip' if min(witness)<0<max(witness) else None)
    require(expected and doc['status']==expected,'incorrect station conclusion')
    traces=doc['traces']
    fields(traces,dict(start=last['base']['details']['start'],step=1),'trace clock')
    if not pair:require(traces['design'] is None,'design in single-model trace')
    for k in sides:
        trace_array(traces[k],last[k]['trace']['flood'],k)
        if 'network' in doc:network(doc['network'][k],last[k]['trace'],k)
    if 'network' in doc:require(set(doc['network'])==set(sides),'neighborhood side count')
    return dict(verified=True,status=expected,event=doc['event'],node='J8',unit='L/s',
                native_files=3*len(STEPS)*len(sides),steps=confirmed,
                first=traces['start'],last=last['base']['details']['end'],
                samples=len(traces['base'])*len(sides),
                peak_s={k:last[k]['details']['flood_peak_s'] for k in sides},
                network_checked='network' in doc,swmm_launches=0)

def csvrows(raw,columns):
    reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    require(next(reader,None)==columns.split(),'CSV schema '+columns[:20])
    return reader

def storm_reference():
    """Find the 14 source decks by digest, independently of catalogue order.

    Recreate each hyetograph using the archived original model for its arm.
    The application, session snapshots, election and result JSONs are not used.
    """
    local(LIVE,True)
    manifest=LIVE/'manifest.json'
    require(sha(read(manifest))==LIVE_MANIFEST,'changed source experiment manifest')
    runs=load(manifest)
    by_hash={q['digest']:q for q in runs}
    require(len(by_hash)==len(runs)==175 and ORIGINAL[1][:16]==TARGET,'invalid source catalogue')
    def sample(h,ext):
        require(h in by_hash,'storm input absent from native experiments')
        record=by_hash[h]
        require(re.fullmatch(r'case-\d{3}',record['folder']),'invalid native experiment directory')
        d=LIVE/record['folder']
        local(d,True)
        raw=read(d/ext)
        require(sha(raw)==record['files'][ext] and (ext!='source.inp' or sha(raw)==h),
                'native experiment file changed '+record['folder']+'/'+ext)
        return raw
    source=[sample(h,'source.inp') for h in ORIGINAL]
    original=(4,9,18,28,45,74,52,34,21,15,9,4)
    patterns={'record':original,'reverse':original[::-1],
              'front':sorted(original,reverse=True),'back':sorted(original),
              'flat':[sum(original)/12]*12,'high':[x*1.25 for x in original],
              'low':[x*.75 for x in original]}
    result=[]
    for seq,(code,hyeto) in enumerate(patterns.items(),1):
        event=dict(event=f'{seq:02d}-{code}',label=None,rain=math.fsum(hyeto)/6)
        for index,arm in enumerate(('base','design')):
            values=iter(hyeto)
            deck,count=re.subn(rb'(?m)^(Storm +\S+ +\S+ +)([1-9]\d*)$',
                      lambda m:m[1]+format(next(values),'.15g').encode('ascii'),source[index])
            h=sha(deck)
            require(count==12 and deck==sample(h,'source.inp'),'storm rainfall or original model changed')
            text=sample(h,'model.rpt').decode('utf-8-sig').replace('\r\n','\n')
            require('VERSION 5.1 (Build 5.1.010)' in text
                    and not re.search(r'(?m)^\s*ERROR\s+\d+',text)
                    and re.search(r'(?m)^\s*Flow Units\s+\.+\s+LPS\s*$',text)
                    and ('LID Performance Summary' in text)==bool(index),
                    'source RPT build, units or identity')
            total=re.findall(r'(?m)^\s*Total Precipitation\s+\.+\s+[\d.]+\s+([\d.]+)',text)
            require(len(total)==1,'source report rain depth missing')
            near(total[0],event['rain'],'source RPT rain depth',.000501)
            require(text.count('Node Flooding Summary')==1 and text.count('Outfall Loading Summary')==1,
                    'ambiguous native flooding summary')
            flood=text.split('Node Flooding Summary')[1].split('Outfall Loading Summary')[0]
            if 'No nodes were flooded.' in flood:
                # Only an explicit dry-node report supports a known zero.
                require(not re.search(r'(?m)^\s*J8\s+',flood),'conflicting native report')
                peak,when,volume=0.,'',0.
            else:
                records=table(text,'Node Flooding Summary')
                require(set(records)=={'J8'} and len(records['J8'])==6 and '10^6 ltr' in flood and
                        'LPS' in flood,'unexpected native node record or units')
                q=records['J8']
                peak,when,volume=number(q[1]),' '.join(q[2:4]),number(q[4])*1000
            require((peak>0)==(code=='front'),'unexpected flooding outside reference event')
            if code=='front':require(h==REF_HASH[index],'front case identity changed')
            event[arm]=dict(peak=peak,time=when,volume_m3=volume,sha256=h)
        result.append(event)
    return result

def event_fields(doc,reference):
    rows=doc['events']
    require(isinstance(rows,list) and len(rows)==7,'Station.json.events must include all seven storms')
    for row,expected in zip(rows,reference,strict=True):
        require(isinstance(row,dict),'invalid Station.json event')
        fields(row,{k:expected[k] for k in ('event','label','rain')},'Station.json.events')
        for arm in ('base','design'):
            require(isinstance(row.get(arm),dict),'missing storm record '+arm)
            fields(row[arm],expected[arm],expected['event']+' '+arm)
    return len(rows)

def storm_csv(raw,doc,reference):
    records=csvrows(raw,'node choice event rain_mm flow_unit layout solver_peak elapsed_d_hm '
                        'reported_volume_m3 source_sha256')
    for item in reference:
        for arm in ('base','design'):
            row=next(records,[])
            value=item[arm]
            require(len(row)==10 and row[:3]==[doc['node'],doc['choice'],item['event']] and
                    row[4:6]==[doc['unit'],arm] and row[7]==value['time'] and row[9]==value['sha256'],
                    'StormPeaks.csv association, clock or source')
            for column,expected,name in [(3,item['rain'],'rain'),(6,value['peak'],'peak'),
                                         (8,value['volume_m3'],'volume')]:
                near(row[column],expected,'StormPeaks.csv '+name,1e-9)
    require(next(records,None) is None,'extra StormPeaks.csv row')
    return 2*len(reference)

def storm_context(doc,raw=None):
    if 'events' not in doc and raw is None:return {}
    if not doc['choice']:
        require(raw is None and doc.get('events')==[],'single-model run has no paired storm evidence')
        return {}
    reference=storm_reference()
    for arm in ('base','design'):
        front=reference[2][arm]
        first=doc['rows'][0][arm]
        fields(first,dict(peak=front['peak'],time=front['time']),'selected storm and original trial')
        fields(first,dict(volume_m3=front['volume_m3'],input_sha256=front['sha256']),
               'selected storm and original trial',True)
    result=dict(original_event_models=14)
    if 'events' in doc:result['json_events']=event_fields(doc,reference)
    if raw is not None:result['storm_csv_rows']=storm_csv(raw,doc,reference)
    return result

def steps_csv(raw,doc):
    table=csvrows(raw,'node event choice trial routing_limit_s report_step_s arm flow_unit solver_peak '
                  'saved_peak peak_elapsed_d_hm length_unit depth_max saved_depth_max routing_error_pct '
                  'nonconverging_pct other_nodes_rising design_minus_base input_sha256')
    n=0
    for j,row in enumerate(doc['rows'],1):
        for k in ('base','design'):
            value=row[k]
            if value is None:continue
            r=next(table,[])
            require(len(r)==19 and r[:8]==[doc['node'],doc['event'],doc['choice'],str(j),str(row['routing']),
                   str(row['report']),k,doc['unit']] and r[10:12]==[value['time'],doc['length']]
                   and not r[16] and r[18]==value['input_sha256'],'Steps.csv association or clock')
            for col,key in ((8,'peak'),(9,'saved'),(12,'depth'),(13,'saved_depth'),(14,'error'),(15,'nonconverging')):
                near(r[col],value[key],'Steps.csv '+key,1e-9)
            if k=='design':near(r[17],row['delta'],'Steps.csv peak difference',1e-9)
            else:require(not r[17],'Steps.csv baseline contains a difference')
            n+=1
    require(next(table,None) is None,'extra Steps.csv row')
    return n

def trace_csv(raw,doc):
    table=csvrows(raw,'model_clock flow_unit base design synchronous_design_minus_base')
    ts=doc['traces']
    for i,q in enumerate(ts['base']):
        row=next(table,[])
        require(len(row)==5 and row[0]==(T0+timedelta(seconds=i+1)).isoformat() and row[1]==doc['unit'],
                'Trace.csv clock or unit')
        near(row[2],q,'Trace.csv reference',1e-9)
        if ts['design'] is None:require(row[3:]==['',''],'Trace.csv unexpected design')
        else:
            x=ts['design'][i]
            near(row[3],x,'Trace.csv design',1e-9)
            near(row[4],x-q,'Trace.csv synchronous difference',1e-9)
    require(next(table,None) is None,'extra Trace.csv sample')
    return len(ts['base'])

CONTEXT={'Context.'+ext for ext in ('svg','psd','png','pdf')}

def context_graphics(root,declared):
    names={p.name for p in root.iterdir() if p.name.casefold() in {v.casefold() for v in CONTEXT}}
    if not names and not CONTEXT.intersection(declared):return set()
    require(names==CONTEXT and CONTEXT.issubset(declared),'incomplete or unlisted Context graphics')
    for name in CONTEXT:require(sha(read(root/name,128))==declared[name],'archive digest '+name)
    return CONTEXT

def package(root,doc,reserved):
    declared=load(root/'Manifest.json')
    native={name+'/model.'+ext for name in reserved for ext in ('inp','rpt','out')}
    expected=native|{'Station.'+ext for ext in ('json','png','pdf','svg','psd')}|{'Steps.csv','Trace.csv','README.txt'}
    if (root/'StormPeaks.csv').exists():expected.add('StormPeaks.csv')
    graphics=context_graphics(root,declared)
    expected.update(graphics)
    require(set(declared)==expected,'missing or extra evidence in manifest')
    for name in expected-graphics:require(sha(read(root/name,128))==declared[name],'archive digest '+name)
    info=read(root/'README.txt').decode('utf-8-sig')
    require(all(k in info for k in ('Steps.csv','Trace.csv','Node Depth Summary')),'missing caveat')
    return dict(steps_csv=steps_csv(read(root/'Steps.csv'),doc),trace_csv=trace_csv(read(root/'Trace.csv'),doc),
                manifest_files=len(expected),context_files=len(graphics))

def verify(folder,doc=None):
    root=Path(folder).resolve(strict=True)
    if root.name=='Station.json':root=root.parent
    local(root,True)
    if doc is None:doc=load(root/'Station.json')
    frozen=HERE/'evidence.json'
    require(sha(read(frozen).replace(b'\r\n',b'\n'))==EVIDENCE,'reference file changed')
    snapshot=load(frozen)['rows']
    tags=('Base','Design') if doc['choice'] else ('Base',)
    reserved={f'{i:02d}-{side}' for side in tags for i in range(1,5)}
    found={p.name for p in root.iterdir() if re.fullmatch(r'\d+-(Base|Design)',p.name,re.I)}
    require(reserved==found,'model subfolders mismatch')
    def get(j,k,row,route,report,index):
        return one(root/f'{j:02d}-{k.title()}',row,snapshot,route,report,index)
    result=check_doc(doc,get)
    extra=root/'StormPeaks.csv'
    result.update(storm_context(doc,read(extra) if extra.exists() else None))
    if (root/'Manifest.json').is_file():result.update(package(root,doc,reserved))
    else:context_graphics(root,{})
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    try:print(json.dumps(verify(args.folder),indent=2,allow_nan=False))
    except (ValueError,KeyError,TypeError,IndexError,OSError,OverflowError) as exc:
        detail=str(exc) if isinstance(exc,Rejected) else type(exc).__name__
        print('REJECTED: '+detail,file=sys.stderr)
        raise SystemExit(1)
