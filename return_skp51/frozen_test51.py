"""Verify native SKP redraw through an extracted Flowline.exe, with no GUI.

python -B frozen_test51.py <unpacked-root> [--dll path/to/SketchUpAPI.dll]
python -B frozen_test51.py --trial [--build <release-directory>]

All output and worker scratch files stay under this script's directory.
"""
import argparse
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
CASES={'Shift':(12,6),'Cross':(106,-36)}
EXTRA={'edit_sha256','blend_sha256','blend_source_sha256'}


def require(condition,message):
    if not condition:raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def load(path):
    def unique(items):
        result={}
        for key,value in items:
            require(key not in result,'Duplicate JSON key')
            result[key]=value
        return result
    def invalid(_):
        raise ValueError('Nonfinite JSON value')
    return json.loads(path.read_text('utf-8-sig'),object_pairs_hook=unique,parse_constant=invalid)


def write(path,value):
    with path.open('x',encoding='utf8') as f:
        json.dump(value,f,ensure_ascii=False,allow_nan=False,indent=2)


def local(root,name):
    f=root/name
    require(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root.resolve()),
            'Missing or nonlocal asset: '+name)
    return f


def last(kind):
    path=Path((WORK/('last-'+kind+'.txt')).read_text('utf-8-sig').strip()).resolve(strict=True)
    require(path.is_relative_to(WORK) and path.is_dir(),'Unexpected local fixture directory')
    return path


def trial(folder,build):
    build=build.resolve(strict=True) if build else last('verified')
    require(build.is_relative_to(WORK),'Expected a local workspace build')
    design,=build.glob('design-*/Design')
    paint=last('paint')
    samples=last('return')
    revision=last('chain')/'Design'
    link=sha(design/'Link.json')
    require(load(paint/'Paint.json')['link_sha256']==link,'Rebuild the Paint sample for this Design')
    require(all(load(samples/key/'Manifest.json')['link_sha256']==link for key in CASES),
            'Rebuild the Return samples for this Design')
    root=folder/'Extracted 5.1'
    # Isolate all executables and their runtime resources. Only the two
    # original design files needed by this test are staged with each Link.
    shutil.copytree(build/'dist/Flowline',root/'Flowline')
    for src,part in ((design,'Design'),(revision,'Revision/Design')):
        dest=root/'Studio'/part
        dest.mkdir(parents=True)
        for key in ['Analysis.skp','Link.json','Landscape.blend']:
            shutil.copyfile(local(src,key),dest/key)
    shutil.copytree(paint,root/'Studio/Paint')
    shutil.copytree(samples,root/'Studio/Return')
    print('Isolated fixture:',root.relative_to(HERE),flush=True)
    return root


def verify_folder(folder):
    manifest=load(local(folder,'Manifest.json'))
    require(isinstance(manifest.get('files'),dict) and manifest['files'],'Missing file inventory')
    for key,digest in manifest['files'].items():
        require(sha(local(folder,key))==digest,'Inventory mismatch: '+key)
    require({p.name for p in folder.iterdir()}==set(manifest['files'])|{'Manifest.json'},
            'Unexpected or missing sample file')
    return manifest


def identity(root):
    base=root/'Studio/Design'
    paint=root/'Studio/Paint'
    link=load(local(base,'Link.json'))
    m=verify_folder(paint)
    data=load(local(paint,'Paint.json'))
    require(data['link_sha256']==sha(base/'Link.json') and data['input_sha256']==link['input_sha256'],
            'Paint/Design reference mismatch')
    require(m['project']==data['source']==link['inp'] and data['digest']==m['paint'],'Wrong paint project')
    for name in ('Analysis.skp','Landscape.blend'):
        require(data['files'][name]==link['files'][name]==sha(local(base,name)),'Original model mismatch')
    return link,data


def run_worker(exe,dll,tmp,original,painted,negative=False):
    tmp.mkdir()
    source=tmp/'Analysis.skp'
    model=tmp/'Edited.skp'
    output=tmp/'Proposal.json'
    shutil.copyfile(original,source)
    shutil.copyfile(painted,model)
    expected=(sha(original),sha(painted))
    require(expected==(sha(source),sha(model)),'Staged model mismatch')
    env=dict(os.environ,SKETCHUP_API=str(dll),TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp),
             PYTHONDONTWRITEBYTECODE='1',PYINSTALLER_RESET_ENVIRONMENT='1')
    # Exactly six argv entries. The packaged entry point dispatches to the
    # native worker and exits before constructing any pywebview window.
    cmd=[str(exe),'--skp-worker','redraw',str(dll),str(model),str(output)]
    p=subprocess.run(cmd,cwd=tmp,env=env,stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,
                     creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    require(expected==(sha(source),sha(model))==(sha(original),sha(painted)),'Input changed in SKP worker')
    error=tmp/'error.txt'
    if negative:
        require(p.returncode==1 and error.is_file() and not output.exists(),'Wrong design was accepted or worker crashed')
        cause=error.read_text('utf8',errors='replace')
        if 'Proposal and original Analysis.skp do not match' in cause:
            return 'mismatched-source'
        if 'Choose the original Analysis.skp' in cause:
            return 'paint-used-as-original'
        raise RuntimeError('Unexpected rejection. Inspect the scratch error.txt.')
    require(p.returncode==0 and output.is_file() and not error.exists(),'Native redraw failed, check local SDK and scratch error.txt')
    doc=load(output)
    require(doc['schema']=='Flowline.proposal/1' and doc['units']=='m','Incorrect native result schema')
    require(doc['source_sha256']==expected[0] and doc['summary']['edited_sha256']==expected[1],
            'Native model fingerprint mismatch')
    return doc


def geometry(doc):
    areas=[]
    weighted=[]
    xy=collections.defaultdict(list)
    rows=doc['triangles']
    require(len(rows)==doc['summary']['triangles'] and 0<len(rows)<=100000,'Invalid triangle count')
    for item in rows:
        tri=item['xy']
        value=item['alpha']
        require(type(value) is int and 1<=value<=255,'Alpha is invalid')
        require(len(tri)==3 and all(len(p)==2 and all(type(x) in (int,float) and math.isfinite(x) for x in p)
                                    for p in tri),'Coordinates are invalid')
        a,b,c=tri
        area=.5*abs((a[0]-b[0])*(a[1]-c[1])-(a[1]-b[1])*(a[0]-c[0]))
        require(area>1.e-12,'Degenerate native triangle')
        areas.append(area)
        weighted.append(area*value/255)
        xy[value].extend(tri)
    raw=math.fsum(areas)
    ink=math.fsum(weighted)
    require(math.isclose(raw,doc['summary']['area_m2'],rel_tol=1.e-10,abs_tol=1.e-7) and
            math.isclose(ink,doc['summary']['weighted_m2'],rel_tol=1.e-10,abs_tol=1.e-7),
            'Independent area check failed')
    return dict(triangles=len(rows),area_m2=raw,weighted_m2=ink,alpha_levels=sorted(xy)),xy


def offsets(original,current,dx,dy):
    require(set(original)==set(current)=={128,255},'Unexpected opacity groups')
    for alpha in original:
        expected=(dx,dy) if alpha==128 else (0,0)
        # Check every vertex in both directions. Keep a multiset so that
        # duplicate corners and shared-edge multiplicities are not lost.
        for axis in (0,1):
            old=sorted(p[axis]+expected[axis] for p in original[alpha])
            new=sorted(p[axis] for p in current[alpha])
            require(len(old)==len(new) and max(abs(x-y) for x,y in zip(old,new))<1.e-7,
                    'Incorrect world shift for opacity group')
        expected_points=collections.Counter((round(x+expected[0],6),round(y+expected[1],6)) for x,y in original[alpha])
        actual_points=collections.Counter((round(x,6),round(y,6)) for x,y in current[alpha])
        require(actual_points==expected_points,'Unexpected world XY vertex pairs')


def check_case(root,tmp,exe,dll,link,data,original,reference,baseline,key,move):
    where=root/'Studio/Return'/key
    inventory=verify_folder(where)
    skp=local(where,key+'.skp')
    blend=local(where,key+'.blend')
    expected=load(local(where,'Proposal.json'))
    require(inventory['schema']=='Flowline.return-example/1' and inventory['name']==key and
            inventory['zone']=='S2' and (inventory['dx_m'],inventory['dy_m'])==move,
            'Wrong example identity')
    require(inventory['paint_sha256']==sha(root/'Studio/Paint/Paint.json') and
            inventory['link_sha256']==data['link_sha256'] and inventory['source']==data['source'] and
            inventory['input_sha256']==data['input_sha256'],'Example built from another release')
    require(inventory['source_sha256']==expected['source_sha256']==link['files']['Analysis.skp'] and
            inventory['blend_source_sha256']==expected['blend_source_sha256']==link['files']['Landscape.blend'],
            'Example design identifiers differ')
    require(expected['edit_sha256']==sha(skp) and expected['blend_sha256']==sha(blend),
            'Example SKP/BLEND fingerprint mismatch')
    actual=run_worker(exe,dll,tmp/key,original,skp)
    require({k:v for k,v in expected.items() if k not in EXTRA}==actual,
            'Native redraw and saved Proposal.json differ')
    detail,points=geometry(actual)
    offsets(reference,points,*move)
    require(detail['triangles']==baseline['triangles']==inventory['triangles']['skp'] and
            actual['summary']['model_id']==data['source'] and inventory['hosts_equal'] is True,
            'Native model counts or identities differ')
    for metric in ('area_m2','weighted_m2'):
        require(math.isclose(detail[metric],baseline[metric],rel_tol=1.e-9,abs_tol=1.e-6),
                'Moving S2 changed raw area')
    detail.update(proposal_equal=True,sha256=sha(skp),vertices_verified=True,world_shift_m=list(move))
    print('PASS',key,detail['triangles'],'triangles, exact native proposal, shift',move,flush=True)
    return detail


def snapshot(root):
    names=['Flowline/Flowline.exe','Studio/Design/Analysis.skp','Studio/Design/Landscape.blend',
           'Studio/Design/Link.json']
    for item in ['Studio/Paint']+['Studio/Return/'+k for k in CASES]:
        names.extend(item+'/'+p.name for p in (root/item).iterdir())
    if (root/'Studio/Revision/Design/Analysis.skp').exists():
        names.extend(['Studio/Revision/Design/Analysis.skp','Studio/Revision/Design/Link.json'])
    return {name:sha(local(root,name)) for name in sorted(names)}


def verify(root,dll,tmp):
    snap=snapshot(root)
    exe=local(root,'Flowline/Flowline.exe')
    original=local(root,'Studio/Design/Analysis.skp')
    link,data=identity(root)
    require(all({fragment['alpha'] for fragment in zone['pieces']}==({128} if zone['id']=='S2' else {255})
                for zone in data['zones']),'Unexpected placement of S2 alpha samples')
    paint=local(root,'Studio/Paint/Paint.skp')
    plain=run_worker(exe,dll,tmp/'original',original,paint)
    baseline,reference=geometry(plain)
    require(abs(baseline['area_m2']-data['totals']['projected_m2'])<.001 and
            abs(baseline['weighted_m2']-data['totals']['weighted_m2'])<.001,
            'Original Paint.skp differs from the registered sheet')
    records={k:check_case(root,tmp,exe,dll,link,data,original,reference,baseline,k,v) for k,v in CASES.items()}
    revision=root/'Studio/Revision/Design/Analysis.skp'
    cases=[('paint-used-as-original',paint)]
    if revision.exists():
        manifest=load(local(revision.parent,'Link.json'))
        require(sha(revision)==manifest['files']['Analysis.skp']!=sha(original),'Wrong negative-control model')
        cases.append(('mismatched-source',revision))
    refused=[]
    for why,wrong in cases:
        for name in CASES:
            p=local(root,'Studio/Return/'+name+'/'+name+'.skp')
            result=run_worker(exe,dll,tmp/('reject-'+why+'-'+name),wrong,p,negative=True)
            require(result==why,'Wrong rejection reason')
            refused.append([name,why])
            print('PASS reject',name,why,flush=True)
    require(snap==snapshot(root),'Input files changed during verification')
    result=dict(ok=True,exe_sha256=sha(exe),sdk_sha256=sha(dll),source_sha256=sha(original),
                baseline=baseline,records=records,rejected=refused,unmodified=True)
    write(tmp/'acceptance.json',result)
    print('PASS',tmp.name+'/acceptance.json')


def main():
    arg=argparse.ArgumentParser(description='Test packaged Flowline SKP redraw in a trusted, unpacked release')
    arg.add_argument('root',type=Path,nargs='?',help='Root containing Flowline/ and Studio/')
    arg.add_argument('--dll',type=Path,default=os.getenv('SKETCHUP_API'),required=not os.getenv('SKETCHUP_API'))
    arg.add_argument('--trial',action='store_true',help='Use independent copies of current workspace fixtures')
    arg.add_argument('--build',type=Path,help='Optional verified release directory for --trial')
    opts=arg.parse_args()
    if opts.trial==bool(opts.root) or (opts.build and not opts.trial):
        arg.error('Supply either <root> or --trial [--build <dir>]')
    dll=opts.dll.resolve(strict=True)
    require(dll.is_file() and dll.name.lower()=='sketchupapi.dll','Choose a local SketchUpAPI.dll')
    tmp=Path(tempfile.mkdtemp(prefix='frozen-',dir=HERE))
    print('Scratch:',tmp.name,flush=True)
    root=trial(tmp,opts.build) if opts.trial else opts.root.resolve(strict=True)
    verify(root,dll,tmp)


if __name__=='__main__':main()
