"""Flowline 5.7 sample replay. Uses no desktop or optimisation code."""
import argparse,sys,re,math
from pathlib import Path
from datetime import datetime
from raw57 import (ENGINE,APPROVED,read,load_json,sha,fresh,save,Model,require,close,
                   number,run,Reject)
from geometry57 import check_tables,check_layout,site,signed,index
from measures57 import assess,capacity,changes,evidence,fields,hydraulic,stats


def series(raw,curve,all_samples):
    q=raw['q']
    require(len(q)==len(all_samples) and all(type(v) in (int,float) for v in all_samples)
            and all_samples==q,'OUT system series mismatch')
    indices=[]
    for i,value in curve:
        require(type(i) is int and 0<=i<len(q) and q[i]==number(value),'drawn series mismatch')
        indices.append(i)
    require(indices==sorted(set(indices)) and indices[0]==0 and
           indices[-1]==len(q)-1 and q.index(max(q)) in indices,'missing peak or endpoints')


def timing(t,m,x):
    fields(t,dict(first=x['dates'][0],last=x['dates'][-1],n=x['n'],step_s=x['step']),'timing')
    for a,l in [('sim_start','START'),('sim_end','END'),('report_start','REPORT_START')]:
        date=m.opts.get(l+'_DATE',m.opts['START_DATE'])[0]
        time=m.opts.get(l+'_TIME',['00:00:00'])[0]
        if time.count(':')==1:time+=':00'
        require(t[a]==datetime.strptime(date+' '+time,'%m/%d/%Y %H:%M:%S').isoformat(),l+' time')


def select(a,b,mixed):
    entries=a['options'];selection=a['selection']
    scores=[v['score'] for v in entries];ids=[v['id'] for v in scores]
    require(a['schema']=='Flowline.search/1' and a['source_sha256']==b.sha,'wrong base')
    require(0<len(ids)<=3 and len(ids)==len(set(ids)) and ids==selection['recommended']
            and set(ids)==set(a['timeseries']['designs']),'selected IDs')
    require(not mixed or any(s['kind']=='mixed' for s in scores),'no mixed proposal')
    require(selection['roles']==[dict(id=v['score']['id'],role=v['role']) for v in entries]
            and selection['flow']==b.flow and not selection['retain_current'],'role mismatch')
    require(len(set(e['role'] for e in entries))==len(entries),'duplicate role')
    require(len(a['trials'])==a['computed'] and a['computed']<=a['generated'],'trial count')
    trial=index(a['trials'])
    proposals={}
    for i,o in enumerate(entries,1):
        s=o['score'];p=s['plan'];v=trial[s['id']]
        fields(v,dict(kind=s['kind'],area_m2=s['area_m2'],peak=s['design']['peak'],
                      volume_m3=s['design']['volume_m3'],eligible=True),'trial')
        require(s['kind'] in a['methods'] and s['baseline']==selection['baseline']
                and s['volume_only']==a['volume_only'],'selection mismatch')
        proposals[f'{i:02}-{o["role"]}.inp']=s['id']
        require(p['protected']==a['capacity']['protected'] and p['caps_m2']==a['capacity']['caps_m2'],
                'protection or caps changed')
        close(p['budget_m2'],a['budget_m2'],'budget')
    require(proposals==a['proposals'],'proposal references')


def package(p,a):
    files={}
    needed={'00-Reference.inp','Footprints.csv','Footprints.dxf','Measures.csv',*a['proposals']}
    require(needed<=a['files'].keys() and len(a['files'])<=24,'missing manifest entries')
    require(len({n.casefold() for n in a['files']})==len(a['files']),'ambiguous names')
    for name,digest in a['files'].items():
        require(re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9]+',name),'unexpected manifest filename')
        data=read(p/name,128)
        require(sha(data)==digest,'SHA-256 mismatch '+name)
        if name in needed:files[name]=data
    require({x.name for x in p.iterdir() if x.suffix.casefold()=='.inp'}==
            {'00-Reference.inp',*a['proposals']},'unlisted or missing INP')
    return files


def audit(folder,engine=ENGINE,mixed=True):
    folder=Path(folder);raw=read(folder/'Choices.json')
    a=load_json(raw);files=package(folder,a)
    b=Model(files['00-Reference.inp'])
    select(a,b,mixed);capacity(b,a['capacity'])
    space=site(b,a['map']);csvinfo=check_tables(a,files,space)
    pending=[]
    for i,o in enumerate(a['options'],1):
        name=f'{i:02}-{o["role"]}.inp';m=Model(files[name])
        p=o['score']['plan']
        s=changes(b,m,p)
        layout=check_layout(m,p,o['layout'],space,a['setback_m'])
        for k,v in layout.items():s['rows'][k]['geometry']=v
        pending.append((i,name,m,o,s))
    d=fresh()
    base=run(engine,d/'00-reference',b)
    fields(a['selection']['baseline'],stats(b,base),'reference')
    series(base,a['baseline_curve'],a['timeseries']['baseline'])
    timing(a['timing'],b,base);hydraulic(b,base,a['hydraulic'])
    result=dict(schema='QA57.replay/1',engine_sha256=APPROVED,choices_sha256=sha(raw),
                files_verified=len(a['files']),tables=csvinfo,reference=evidence(b,base),
                protected=a['capacity']['protected'],caps_m2=a['capacity']['caps_m2'],
                budget_m2=a['budget_m2'],minimum_setback_m=a['setback_m'],replayed=[])
    for i,name,m,o,s in pending:
        x=run(engine,d/f'{i:02}-design',m)
        series(x,o['curve'],a['timeseries']['designs'][m.sha[:16]])
        row=assess(b,base,m,x,o,s)
        row.update(file=name,kind=o['score']['kind'],role=o['role'])
        result['replayed'].append(row)
    save(d/'evidence.json',result)
    return result


def pilot(folder,reference,engine=ENGINE):
    a=load_json(read(folder/'result.json'))
    b=Model(read(reference).decode('utf-8-sig').replace('\r\n','\n').encode())
    m=Model(read(folder/'model.inp').decode('utf-8-sig').replace('\r\n','\n').encode())
    p=a['assessment']['plan'];s=changes(b,m,p,pilot=True)
    sp=({k:r if signed(r)>0 else r[::-1] for k,r in b.rings.items()},[])
    layout=check_layout(m,p,a['tin_free_layout'],sp,a['tin_free_layout']['setback_m'])
    for k,v in layout.items():s['rows'][k]['geometry']=v
    d=fresh()
    base=run(engine,d/'00-reference',b);x=run(engine,d/'01-design',m)
    row=assess(b,base,m,x,dict(score=a['assessment'],hydraulic=a['qa']),s)
    row.update(file='model.inp',kind='mixed',role='pilot')
    result=dict(schema='QA57.pilot/1',engine_sha256=APPROVED,
                reference=evidence(b,base),replayed=[row])
    save(d/'pilot.json',result)
    return result


def discover(root,allow_single=False):
    if root.is_file():
        require(root.name=='Choices.json','expected Choices.json')
        return [root.parent]
    if (root/'Choices.json').is_file():return [root]
    sub=root/'Studio' if (root/'Studio').is_dir() else root
    hits=sorted(sub.glob('*/Choices.json'))+sorted(sub.glob('*/*/Choices.json'))
    if not allow_single:
        hits=[x for x in hits if any(v['score']['kind']=='mixed' for v in load_json(read(x))['options'])]
    require(hits,'no mixed Choices.json found, specify its folder')
    return [x.parent for x in hits]


def report(e):
    def line(name,v):
        print(f'{name}: {v["peak"]:.7f} {v["flow"]} #{v["peak_report"]}, '
              f'{v["volume_m3"]:.3f} m3 RPT, rain {v["rain_mm"]:.3f} mm, '
              f'unconverged {v["nonconverging_pct"]}%')
    line('Reference',e['reference'])
    for a in e['replayed']:
        line(a['file'],a)
        for k,r in a['rows'].items():
            print(f'  {k} {r["method"]}: {r["area_m2"]:.8f} m2, '
                  f'{r["before"]:.6f}% -> {r["after"]:.6f}%, '
                  f'RG units {r.get("units",0)}, min gap {min(r["geometry"]["clearance_m"]):.6f} m')


def main():
    ap=argparse.ArgumentParser(description='Independent replay of a Flowline mixed demonstration')
    ap.add_argument('folder',type=Path,help='Choices.json, design directory, Studio or unpacked release root')
    ap.add_argument('--engine',type=Path,default=ENGINE,help='verified SWMM 5.1.010 command line binary')
    ap.add_argument('--allow-single',action='store_true',help='also test legacy single-measure examples')
    ap.add_argument('--pilot',action='store_true',help='earlier model.inp + result.json experiment, no CSV')
    ap.add_argument('--reference',type=Path,default=ENGINE.parents[1]/'examples/Brookside.inp')
    args=ap.parse_args()
    require(sha(read(args.engine,16))==APPROVED,'unverified engine')
    f=args.folder.resolve()
    if args.pilot:
        report(pilot(f,args.reference,args.engine))
    else:
        packed=f/'Flowline/_internal/engine/swmm5.exe'
        if packed.is_file():require(sha(read(packed,16))==APPROVED,'release engine hash mismatch')
        for folder in discover(f,args.allow_single):
            print('Checking',folder.name)
            report(audit(folder,args.engine,not args.allow_single))
    print('PASS')


if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,TypeError,IndexError,OSError,ZeroDivisionError) as e:
        print('REJECTED',type(e).__name__,str(e),file=sys.stderr)
        sys.exit(1)
