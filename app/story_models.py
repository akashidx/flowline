"""Section reviewer and optional native copies for a verified pair."""
import json, tempfile, shutil
from pathlib import Path
from paint_mesh import check
from handoff import _file, _hash, _linked

NATIVE={'blend':('Landscape.blend','_blender','Blender'),'skp':('Analysis.skp','_skp','SketchUp')}

def review(paint,series,index,section):
    # Original metre coordinates only, never the translated artboard rings.
    plan=paint['plan']
    limit=80000
    shapes=sum(len(p) for p in plan.values())
    parts=[r for z in paint['zones'] for r in z['pieces']]
    parcels=shapes<=limit
    marks=parcels and shapes+sum(len(r['xyz']) for r in parts)<=limit
    zones={s['id'] for s in section['segments']}
    return dict(section=section,plan=plan if parcels else {},
                patches=[[r['alpha'],[p[:2] for p in r['xyz']]] for r in parts] if marks else [],
                partial=not marks,runoff={z:[v[index] for v in series['zones'][z]] for z in sorted(zones)})

def available(slots,studio):
    return {k:dict(ready=bool(getattr(studio,field,None)),
                   sides=[side for side,p in zip('AB',slots) if name in p.manifest['files']])
            for k,(name,field,_) in NATIVE.items()}

def selection(slots,studio,args):
    hosts=args.get('hosts',[])
    check(type(hosts)is list and len(hosts)<=2 and all(type(k)is str and k in NATIVE for k in hosts)
          and len(hosts)==len(set(hosts)))
    if not hosts:return []
    sides=args.get('sides')
    check(sides in (['A'],['B'],['A','B']))
    caps=available(slots,studio)
    jobs=[]
    for side in sides:
        slot=slots['AB'.index(side)]
        for key in hosts:
            name,field,label=NATIVE[key]
            check(caps[key]['ready'] and side in caps[key]['sides'],
                  f'{label} · 请核对本机路径与方案 {side} 中的 {name}',f'{label} · Check host path and {name} in design {side}')
            original=_file(slot.root,name)
            digest=slot.manifest['files'][name].lower()
            check(_hash(original)==digest,'原模型已改变，请重新导出设计包','Source model changed. Re-export the design.')
            jobs.append((key,side,getattr(studio,field),original,digest))
    return jobs

def write(study_path,record,dest,jobs):
    """Only called with freshly derived data in an unpublished stage."""
    check(jobs and not dest.exists())
    dest.mkdir()
    sha=_hash(study_path)
    files={}
    for key,side,host,original,digest in jobs:
        name,_,label=NATIVE[key]
        with tempfile.TemporaryDirectory(prefix='FlowlineSlice_') as tmp:
            tmp=Path(tmp)
            route=tmp/'Route.json'
            src=tmp/name
            out=tmp/('Section.'+key)
            data=dict(schema='Flowline.route/1',units='m',side=side,source_sha256=digest,
                      section=record['section'],measures=record['values']['measures'],
                      inputs=record['proof']['inputs'],lang=record['settings']['lang'],study_sha256=sha)
            route.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),'utf8')
            shutil.copyfile(_file(original.parent,name),src)
            check(_hash(src)==digest)
            if key=='blend':
                from story_blend import generate
                info=generate(host,src,route,out)
            else:
                from skp import convert
                convert(route,out,'section',host)
                info=json.loads(_file(tmp,'checked.json').read_bytes())
            check(isinstance(info,dict) and info.get('segments')==len(record['section']['segments']) and info.get('side')==side,
                  label+' 剖面复核失败',label+' section verification failed')
            check(info.get('report')==data['measures']['report'])
            if key=='blend':
                check(info.get('collection')=='FL_SECTION' and info.get('study_sha256')==sha
                      and info.get('sha256')==digest and info.get('online') is False)
            else:
                check(info.get('verified') is True and info.get('layer')=='FL_SECTION'
                      and info.get('sourceHash')==digest and info.get('copyHash')==_hash(_file(tmp,out.name)))
            check(_hash(src)==digest and _hash(_file(original.parent,name))==digest)
            check(out.is_file() and not _linked(out.lstat()) and out.stat().st_size>1000)
            target=dest/('Section-'+side+'.'+key)
            shutil.copyfile(out,target)
            safe={k:v for k,v in info.items() if k in ('segments','gaps','labels','lift_m','pieces','triangles','faces',
                    'frame','max_error_m','verified','frame_matched','matched','zones','visible','painted_m','display_offset_m','groups') and type(v) in (int,float,bool)}
            files[target.name]=dict(host=label,side=side,source_sha256=digest,bytes=target.stat().st_size,sha256=_hash(target),check=safe)
    for _,_,_,source,digest in jobs:check(_hash(_file(source.parent,source.name))==digest)
    check(_hash(study_path)==sha)
    index=dict(schema='Flowline.section-models/1',study_sha256=sha,packages=record['packages'],units='m',
               layer='FL_SECTION',report=record['values']['measures']['report'],files=files)
    (dest/'Models.json').write_text(json.dumps(index,ensure_ascii=False,allow_nan=False,indent=2),'utf8')
    return list(files)+['Models.json']
