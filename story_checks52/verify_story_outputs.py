"""Independent, read-only numeric checks for a Flowline.study/1 directory.

No app module is imported. Recompute the profile with convex half-space
clipping and terrain plane equations, and volumes with endpoint weights.
No drawing, simulation, native app, browser, or installer is launched.
"""
import argparse
import copy
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import stat
import sys

HERE=Path(__file__).resolve().parent
DEFAULT_STUDIO=HERE.parent.parent/'outputs'/'Studio'
TABLES={'Section.csv','Section.dxf','Runoff.csv'}
RUN_FIELDS='report model_time zone unit zone_A zone_B zone_B_A system_A system_B system_B_A selected'.split()
SECTION_FIELDS='segment zone start_m end_m x0_m y0_m z0_m x1_m y1_m z1_m alpha_255 layer'.split()
# Metres per inch are exact. The US liquid gallon is 231 cubic inches.
GAL=231*(.0254**3)
UNITS={'LPS':('L/s',1/1000),'CMS':('m³/s',1.),'CFS':('ft³/s',(12*.0254)**3),
       'MLD':('ML/d',1e6/1000/86400),'GPM':('US gal/min',GAL/60),
       'MGD':('M US gal/d',1e6*GAL/86400)}


def need(ok,reason):
    if not ok:raise ValueError(reason)


def number(v):
    return type(v) in {float,int} and math.isfinite(v)


def same(x,y,name,tol=1e-8):
    if type(y) in {int,float}:
        need(number(x) and math.isclose(x,y,abs_tol=tol,rel_tol=3e-13),name)
    elif type(y) in {list,tuple}:
        need(isinstance(x,(list,tuple)) and len(x)==len(y),name)
        for a,b in zip(x,y):same(a,b,name,tol)
    else:need(type(x) is type(y) and x==y,name)


def subset(row,expected,name):
    for key,val in expected.items():same(row[key],val,name+'.'+key)


def unique(items):
    d=dict(items)
    need(len(d)==len(items),'duplicate JSON key')
    return d


def regular(p):
    mode=p.lstat()
    need(not (getattr(mode,'st_file_attributes',0)&0x400) and stat.S_ISREG(mode.st_mode)
         and mode.st_size>0,'missing or unsafe '+p.name)
    return p


def digest(path):
    h=hashlib.sha256()
    with regular(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()


def content(path,expected=None):
    need(regular(path).stat().st_size<=64*1024**2,'oversized '+path.name)
    raw=path.read_bytes()
    if expected is not None:need(hashlib.sha256(raw).hexdigest()==expected,'SHA-256 '+path.name)
    return raw


def doc(path,expected=None):
    def bad(_):raise ValueError('non-finite JSON')
    return json.loads(content(path,expected).decode('utf-8-sig'),object_pairs_hook=unique,parse_constant=bad)


def table(raw,header):
    rows=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    need(next(rows)==header,'CSV header')
    result=[]
    for line in rows:
        need(len(line)==len(header),'CSV column count')
        result.append(dict(zip(header,line)))
    return result


def csv_label(s):
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\r','\n','\t')) else s


def verify_package(folder,studio):
    p=folder/'Study.json'
    study=doc(p)
    need(study['schema']=='Flowline.study/1','unsupported study')
    lang=study['settings']['lang']
    need(lang in ('zh','en'),'language')
    base='Flowline-Study-'+lang.upper()
    need(study['sheet']['base']==base,'sheet basename')
    names=TABLES|{base+'.'+suffix for suffix in ('svg','png','pdf','psd')}
    need(set(study['files'])==names,'wrong manifest roles')
    need({p.name for p in folder.iterdir()}==names|{'Study.json'},'unlisted Study assets')
    for name in names-TABLES:
        need(digest(folder/name)==study['files'][name],'SHA-256 '+name)
    raw={name:content(folder/name,study['files'][name])for name in TABLES}
    proof=study['proof']
    need(proof['schema']=='Flowline.story-proof/1' and proof['ok'] is True,'proof schema')
    roots=(studio/'Design',studio/'Revision'/'Design')
    links=[digest(p/'Link.json')for p in roots]
    need(links==study['packages']==proof['link_sha256'],'A/B inventory hashes')
    manifests=[doc(p/'Link.json',sha) for p,sha in zip(roots,links)]
    need(proof['input_sha256']==[m['input_sha256'] for m in manifests] and
         proof['inputs']==[m['inp']for m in manifests] and proof['inputs'][0]!=proof['inputs'][1],'A/B identities')
    sources=[]
    for root,m in zip(roots,manifests):
        r=doc(root/'Runoff.json',m['files']['Runoff.json'])
        need(m['runoff']['ok'] is True and m['runoff']['sha256']==m['files']['Runoff.json'],'runoff inventory')
        need(r['schema']=='Flowline.runoff/1' and r['clock']=='model' and r['complete'] is True and
             r['sub_var']==r['sys_var']==4 and r['flow']==m['flow']==proof['flow'] and
             r['input_sha256']==m['input_sha256'] and r['inp']==m['inp'] and
             r['map_unit']==proof['map_unit'] and m['input_audit']['read_refs']==0,'runoff source')
        need(set(r['zones'])==set(m['ids']) and len(r['zones'])==proof['count']==m['count'],'runoff IDs')
        for samples in [r['system'],*r['zones'].values()]:
            need(len(samples)==r['n'] and all(number(v) and v>=0 for v in samples),'runoff samples')
        sources.append(r)
    for k in ('start','last','step','n','out_version','plan','map_unit'):
        need(sources[0][k]==sources[1][k],'A/B '+k)
    paint_inv=doc(studio/'Paint'/'Manifest.json')
    need(study['paint_sha256']==paint_inv['files']['Paint.json'],'paint inventory')
    paint=doc(studio/'Paint'/'Paint.json',study['paint_sha256'])
    need(paint['schema']=='Flowline.paint/1' and proof['units']==paint['units']=='m' and
         paint['link_sha256']==links[0] and paint['input_sha256']==proof['input_sha256'][0] and
         paint['digest']==study['mask_sha256']==proof['psd_sha256']==paint_inv['paint'],'paint reference')
    site=doc(roots[0]/'ModelSite.json',manifests[0]['files']['ModelSite.json'])
    need(site['units']=='m' and {z['name']:{k:z[k]for k in ('vertices','faces')} for z in site['zones']}==paint['terrain'],
         'terrain vs original model')
    need(proof['zones']==[z['id']for z in paint['zones']] and proof['changed']==
         [z['id']for z in paint['zones']if z['after']<z['before']],'treated IDs')
    need(proof['assumption']==paint['assumption'] and proof['strength']==paint['strength'],'treatment')
    need(len(proof['rows'])==len(paint['zones']),'zone count')
    for x,z in zip(proof['rows'],paint['zones']):
        subset(x,{k:v for k,v in z.items() if k not in ('model','pieces')},'proposal')
        need(x['pieces']==len(z['pieces']) and x['changed']==(z['before']>z['after']),'pieces')
    subset(proof['totals'],{k:paint['totals'][k] for k in
        ('touched','changed','pieces','outside_fraction','removed_m2','projected_m2','weighted_m2')},'totals')
    same(proof['totals']['model_paint_m2'],paint['totals']['area_m2'],'model footprint')
    for m in manifests:same(proof['totals']['nonlid_m2'],math.fsum(m['pair_context']['nonlid_m2'].values()),'non-LID area')
    return study,raw,sources,paint


def volume(samples,flow,step):
    if len(samples)==1:return None
    # Independent integral of the piecewise-linear curve between saved
    # timestamps only. Do not extrapolate to the INP start or end.
    total=math.fsum(samples[1:-1])+(samples[0]+samples[-1])*.5
    return total*UNITS[flow][1]*step


def verify_hydro(study,raw,sources):
    proof=study['proof']
    meas=study['values']['measures']
    opts=study['settings']
    key=opts['id']
    index=opts['index']
    start=sources[0]['start'];step=sources[0]['step'];n=sources[0]['n'];flow=sources[0]['flow']
    need(key in proof['zones'] and flow in UNITS and type(index)is int and 0<=index<n,'selected report')
    need(type(step)is int and step>0 and type(n)is int and n>0,'model step')
    stamp=dt.datetime.fromisoformat(start)
    need(stamp.tzinfo is None and not stamp.microsecond,'model clock')
    times=[(stamp+dt.timedelta(seconds=i*step)).isoformat()for i in range(n)]
    need(times[-1]==sources[0]['last'],'source last')
    label=UNITS[flow][0]
    subset(proof,dict(start=times[0],last=times[-1],n=n,step=step),'proof clock')
    subset(meas,dict(zone=key,index=index,report=index+1,samples=n,step_s=step,time=times[index],
          unit=label,flow=flow,start=times[0],last=times[-1],volume_method='trapezoids between saved samples only',
          removed_m2=proof['totals']['removed_m2']),'measure')
    need(meas['subtotal']==next(z for z in proof['rows']if z['id']==key),'treated subtotal')
    local=[r['zones'][key]for r in sources]
    system=[r['system']for r in sources]
    rows=table(raw['Runoff.csv'],RUN_FIELDS)
    need(len(rows)==n,'Runoff.csv row count')
    for i,row in enumerate(rows):
        need(row['report']==str(i+1) and row['model_time']==times[i] and row['zone']==csv_label(key) and
             row['unit']==flow and row['selected']==str(int(i==index)),'Runoff.csv identifiers '+str(i+1))
        for prefix,pair in [('zone',local),('system',system)]:
            a,b=pair[0][i],pair[1][i]
            for suffix,expected in (('_A',a),('_B',b),('_B_A',b-a)):
                need(float(row[prefix+suffix])==expected,'Runoff.csv '+prefix+suffix+' #'+str(i+1))
    output={}
    for scope,pair in [('system',system),('zone_values',local)]:
        rec=meas[scope]
        peaks=[];vols=[]
        for j,q in enumerate(pair):
            high=max(q);idx=q.index(high)
            v=volume(q,flow,step)
            peaks.append(high);vols.append(v)
            subset(rec['ab'[j]],dict(value=q[index],peak=high,peak_report=idx+1,peak_time=times[idx],volume_m3=v),scope)
            if scope=='system':
                subset(proof['system'][j],dict(peak=high,report=idx+1,time=times[idx],ties=q.count(high)),'system peak')
        delta=peaks[1]-peaks[0]
        subset(rec,dict(difference=pair[1][index]-pair[0][index],peak_change=delta,
            peak_delta_percent=delta*100/peaks[0] if peaks[0] else None,
            volume_difference_m3=vols[1]-vols[0] if n>1 else None),scope)
        output[scope]=dict(peak_reports=[q.index(max(q))+1 for q in pair],volume_m3=vols)
    return dict(report=index+1,time=times[index],n=n,step=step,unit=label,**output)


def entities(data):
    lines=data.decode('ascii').splitlines()
    need(len(lines)%2==0,'odd DXF group count')
    pairs=[(int(c),v.strip())for c,v in zip(lines[::2],lines[1::2])]
    need(pairs[-1]==(0,'EOF'),'DXF EOF')
    sections={}
    pos=0
    while pos<len(pairs)-1:
        need(pairs[pos]==(0,'SECTION') and pairs[pos+1][0]==2,'DXF SECTION')
        name=pairs[pos+1][1]
        need(name not in sections,'DXF duplicate section')
        end=pairs.index((0,'ENDSEC'),pos+2)
        sections[name]=pairs[pos+2:end];pos=end+1
    need(set(sections)=={'HEADER','TABLES','ENTITIES'},'DXF sections')
    head=sections['HEADER']
    for field,expected in [('$ACADVER',(1,'AC1015')),('$INSUNITS',(70,'6')),('$MEASUREMENT',(70,'1'))]:
        need(head.count((9,field))==1 and head[head.index((9,field))+1]==expected,'DXF metre header')
    layers=sections['TABLES']
    need(layers.count((0,'LAYER'))==3,'DXF layer count')
    for l in ('0','FL_TERRAIN','FL_DESEAL'):
        need(layers.count((2,l))==1 and layers[layers.index((2,l))-1]==(0,'LAYER'),'DXF layer table')
    groups=[]
    for code,value in sections['ENTITIES']:
        if code==0:
            need(value=='LINE','DXF unexpected entity')
            groups.append({})
        else:
            need(groups and code not in groups[-1],'DXF duplicate field')
            groups[-1][code]=value
    result=[]
    for g in groups:
        need(set(g)=={8,10,20,30,11,21,31},'DXF missing XYZ')
        result.append((g[8],[float(g[i])for i in (10,20,30,11,21,31)]))
    return result


def diff(a,b):
    return a[0]-b[0],a[1]-b[1]


def cross(a,b):
    return a[0]*b[1]-a[1]*b[0]


def clip_line(poly,origin,axis):
    # Independent infinite-line clip. Each convex edge yields an inequality
    # intercept + slope * station >= 0. This also detects truncated endpoints.
    edges=list(zip(poly,poly[1:]+poly[:1]))
    sense=math.copysign(1,math.fsum(cross(diff(a,poly[0]),diff(b,poly[0]))for a,b in edges))
    lo=-math.inf;hi=math.inf
    for a,b in edges:
        v=diff(b,a)
        slope=sense*cross(v,axis)
        intercept=sense*cross(v,diff(origin,a))
        if abs(slope)<=1e-14*math.hypot(*v):
            if intercept < -1e-9*math.hypot(*v):return None
            continue
        station=-intercept/slope
        if slope>0:lo=max(lo,station)
        else:hi=min(hi,station)
        if lo>=hi:return None
    return (lo,hi) if hi-lo>1e-9 else None


def plane_z(face,p):
    a,b,c=face
    x,y=diff(b,a);u,v=diff(c,a)
    z1,z2=b[2]-a[2],c[2]-a[2]
    dx,dy=diff(p,a)
    return a[2]+(dx*(v*z1-y*z2)+dy*(x*z2-u*z1))/(x*v-y*u)


def geometric_review(section,paint,axis,xy):
    # Sweep all independent terrain/ink crossings along the full line.
    # Check both ends of every open subinterval. Linear interpolation then
    # proves the Z values throughout the interval including interior folds.
    events=[]
    def interval(l,r,kind,value):
        idx=len(events)
        events.append((l,1,kind,idx,value));events.append((r,0,kind,idx,value))
    for key,terrain in paint['terrain'].items():
        for face in terrain['faces']:
            tri=[terrain['vertices'][j] for j in face]
            cut=clip_line(tri,section['a'],axis)
            if cut:interval(*cut,'terrain',(key,tri))
    for zone in paint['zones']:
        for piece in zone['pieces']:
            cut=clip_line(piece['xyz'],section['a'],axis)
            if cut:interval(*cut,'ink',(zone['id'],piece['alpha']))
    for seg in section['segments']:interval(seg['d0'],seg['d1'],'record',seg)
    live={'terrain':{},'ink':{},'record':{}}
    last=None;checks=0;empty=0.;error=0.
    for point,opening,kind,key,value in sorted(events):
        if last is not None and point-last>1.e-7:
            active=list(live['record'].values())
            land=list(live['terrain'].values())
            need(len(active)==int(bool(land)),'line spans a gap or omits terrain')
            if not active:empty+=point-last
            else:
                checks+=1
                s=active[0]
                for k,face in land:
                    need(k==s['id'],'terrain ID')
                    for d in (last,point):
                        known=plane_z(face,xy(d))
                        actual=s['z0']+(s['z1']-s['z0'])*(d-s['d0'])/(s['d1']-s['d0'])
                        error=max(error,abs(actual-known))
                        same(actual,known,'TIN elevation',1e-6)
                weight=max((alpha for k,alpha in live['ink'].values()if k==s['id']),default=0)
                need(weight==s['alpha'],'brush opacity on transect')
        if opening:live[kind][key]=value
        else:del live[kind][key]
        last=point
    need(checks>0,'no verified terrain intervals')
    same(empty,section['length_m']-section['covered_m'],'physical gaps',1e-5)
    return dict(elementary_intervals=checks,max_z_error_m=error,gap_m=empty)


def verify_section(study,raw,paint):
    cut=study['section'];key=study['settings']['id']
    need(cut['zone_id']==key and cut['units']=='m','section identity')
    a,b=cut['a'],cut['b']
    need(len(a)==len(b)==2,'section endpoints')
    span=math.dist(a,b)
    need(span>0,'section length')
    same(cut['length_m'],span,'length')
    axis=tuple(v/span for v in diff(b,a))
    angle=math.degrees(math.atan2(axis[1],axis[0]))
    same(cut['angle'],angle,'actual angle')
    option=study['settings']['angle']
    if option is not None:
        need(number(option) and -180<=option<=180,'angle selection')
        same(math.remainder(option-angle,180),0.,'selected angle')
    def xy(d):return [a[0]+axis[0]*d,a[1]+axis[1]*d]
    same(cut['target'],xy(cut['target_d']),'target XY')
    rows=table(raw['Section.csv'],SECTION_FIELDS)
    drawing=entities(raw['Section.dxf'])
    segments=cut['segments']
    need(len(segments)==len(rows)==len(drawing)>0,'XYZ count')
    gaps=[];heights=[];stops=[];last=0.;hits=0
    for i,(s,line,(layer,xyz)) in enumerate(zip(segments,rows,drawing),1):
        d0,d1=s['d0'],s['d1']
        alpha=s['alpha']
        need(type(alpha)is int and 0<=alpha<=255 and 0<=last<=d0<d1<=span+1e-7,'segment order or alpha')
        if d0>last:gaps.append([last,d0])
        last=d1;heights.extend((s['z0'],s['z1']))
        need(line['segment']==str(i) and line['zone']==csv_label(s['id']) and line['alpha_255']==str(alpha),'Section.csv identifiers')
        need(line['layer']==layer==('FL_DESEAL' if alpha else 'FL_TERRAIN'),'DXF/CSV layer')
        expected=[*xy(d0),s['z0'],*xy(d1),s['z1']]
        same([float(line[k]) for k in SECTION_FIELDS[2:10]],[d0,d1,*expected],'Section.csv metric coordinates')
        same(xyz,expected,'DXF true XYZ')
        if alpha and s['id']==key and d0<=cut['target_d']<=d1:
            z=s['z0']+(s['z1']-s['z0'])*(cut['target_d']-d0)/(d1-d0)
            same(cut['target_z'],z,'target height')
            hits+=1
        stops.append((d1-d0,alpha,s['id']))
    need(hits>0 and segments[0]['d0']==0,'must cross selected treatment')
    same(last,span,'last station')
    same(cut['gaps'],gaps,'declared gaps')
    subset(cut,dict(min_z=min(heights),max_z=max(heights),
        covered_m=math.fsum(v for v,a,k in stops),painted_m=math.fsum(v for v,a,k in stops if a),
        weighted_m=math.fsum(v*a for v,a,k in stops)/255,selected_m=math.fsum(v for v,a,k in stops if a and k==key),
        selected_weighted_m=math.fsum(v*a for v,a,k in stops if k==key)/255),'section lengths')
    same(cut['covered_m']+math.fsum(v-u for u,v in gaps),span,'coverage')
    return dict(segments=len(segments),gaps=len(gaps),length_m=span,selected_weighted_m=cut['selected_weighted_m'],
                **geometric_review(cut,paint,axis,xy))


def self_checks(study,raw,sources,paint):
    # Independent analytical fixtures for [0,2,0] over two half-day intervals.
    for u,want in dict(LPS=86.4,CMS=86400.,MLD=1000.,CFS=2446.5755455488,
                       GPM=5.45099296896,MGD=3785.411784).items():
        same(volume([0.,2.,0.],u,43200),want,'conversion '+u)
        need(volume([3.],u,60) is None,'one sample')
    checks=[]
    def reject(label,fn):
        try:fn()
        except ValueError:checks.append(label)
        else:raise ValueError('corruption accepted '+label)
    for name,k,v in [('clock','time','1970-01-01T00:00:00'),('unit','unit','wrong'),
                     ('report','report',0),('selected','index',-1)]:
        bad=copy.deepcopy(study)
        bad['values']['measures'][k]=v
        reject(name,lambda:verify_hydro(bad,raw,sources))
    bad=copy.deepcopy(study)
    bad['values']['measures']['system']['b']['volume_m3']=-1.
    reject('volume',lambda:verify_hydro(bad,raw,sources))
    for field in ['system_A','zone_B','selected']:
        data=list(csv.reader(io.StringIO(raw['Runoff.csv'].decode('utf-8-sig'))))
        data[1][data[0].index(field)]='-99'
        f=io.StringIO()
        csv.writer(f).writerows(data)
        reject(field,lambda:verify_hydro(study,dict(raw,**{'Runoff.csv':f.getvalue().encode()}),sources))
    for field in ['x1_m','y0_m','z0_m','layer','alpha_255']:
        data=list(csv.reader(io.StringIO(raw['Section.csv'].decode('utf-8-sig'))))
        data[1][data[0].index(field)]='987654321'
        f=io.StringIO();csv.writer(f).writerows(data)
        reject(field,lambda:verify_section(study,dict(raw,**{'Section.csv':f.getvalue().encode()}),paint))
    for code in ['10','21','30','31','$INSUNITS']:
        data=raw['Section.dxf'].decode('ascii').splitlines()
        if code=='$INSUNITS':data[data.index(code)+2]='2'
        else:
            j=data.index('ENTITIES')
            data[data.index(code,j)+1]='987654321'
        bad=dict(raw,**{'Section.dxf':'\r\n'.join(data).encode()})
        reject('DXF '+code,lambda:verify_section(study,bad,paint))
    wrong=copy.deepcopy(paint)
    for g in wrong['terrain'].values():
        for pt in g['vertices']:pt[2]+=.05
    reject('wrong terrain',lambda:verify_section(study,raw,wrong))
    wrong=copy.deepcopy(paint);wrong['zones']=[]
    reject('missing paint',lambda:verify_section(study,raw,wrong))
    bad=copy.deepcopy(study)
    bad['section']['gaps'].append([0.,1.])
    reject('gap count',lambda:verify_section(bad,raw,paint))
    return dict(unit_fixtures=6,rejections=len(checks))


def verify(folder,studio=DEFAULT_STUDIO,selftest=False):
    folder=Path(folder)
    if folder.name=='Study.json':folder=folder.parent
    study,raw,sources,paint=verify_package(folder,Path(studio))
    result=dict(ok=True,lang=study['settings']['lang'],zone=study['settings']['id'],
                verified_hashes=len(study['files']),section=verify_section(study,raw,paint),
                hydro=verify_hydro(study,raw,sources))
    if selftest:result['fixtures']=self_checks(study,raw,sources,paint)
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('study',type=Path,nargs='+',help='Study directory or Study.json')
    cli.add_argument('--studio',type=Path,default=DEFAULT_STUDIO,help='Original Studio with Design, Revision/Design and Paint')
    cli.add_argument('--selftest',action='store_true',help='Also test altered data in memory only')
    opts=cli.parse_args()
    try:results=[verify(path,opts.studio,opts.selftest)for path in opts.study]
    except (ValueError,KeyError,IndexError,TypeError,ArithmeticError,StopIteration,OSError,csv.Error) as err:
        print('FAIL '+type(err).__name__+' '+str(err),file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(results,allow_nan=False,indent=2))
