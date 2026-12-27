"""Reproduce the reference digest from the three earlier unmodified trial folders.
For development only. Reads files, does not import application code or run any solver.
"""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
from check_focus import SOURCE,SEARCH,REFINED,sha,read,parse,need,MODEL_FILES

ROOT=Path(__file__).resolve().parents[1]

def references():
    cases={}
    def add(folder,files,inp='model.inp'):
        raw=[]
        for name in (inp,*MODEL_FILES[1:]):
            b=read(folder/name)
            need(sha(b)==files[name], 'historical digest')
            raw.append(b)
        model,rpt,out=raw
        head=rpt.decode().replace('\r\n','\n').partition('Analysis begun on:')[0].rstrip()
        h=sha(model)
        need(h not in cases,'duplicated historical case')
        cases[h]=(sha(head.encode()),sha(out))
    old=ROOT/'verify58/live-_j2vaq67'
    data=read(old/'manifest.json')
    need(sha(data)=='b52d48b87c1754af1f3320eee2c8c2a35b0cb01a9c626ad7b38217bc013e5348','original catalog')
    index={x['digest']:x for x in parse(data)}
    records=parse(read(ROOT/'test/evidence61-uxuoipsb/Review.json'))['data']
    initial={h for d in records if d['route']==5 for h in (d['input'],d['result']['cell']['input_sha256'])}
    need(SOURCE in initial and len(initial)==28,'original run count')
    for h in initial:
        m=index[h]
        add(old/m['folder'],m['files'],'source.inp')
    def group(root,manifest):
        for key in manifest:
            if key.endswith('/model.inp'):
                name=key.split('/')[0]
                need(name.isascii() and all(c.isalnum() or c=='-' for c in name),'case label')
                add(root/name,{item:manifest[name+'/'+item] for item in MODEL_FILES})
    pilot=ROOT/'test/screen61-cn5g5697'
    data=read(pilot/'hashes.json')
    need(sha(data)=='354c3ff9f1962b5680c953d5760e3a859c92aa92d1f33e8628ba2af432b89f1e','pilot catalog')
    group(pilot,parse(data))
    need(len(cases)==112,'original+pilot count')
    for k in REFINED:
        folder=ROOT/'test/refine61-v9mm3hb1'/k
        d=parse(read(folder/'Audit.json'))
        need(d['layout']==k and len(d['hashes'])==3*len(d['rows']),'refinement catalog')
        group(folder,d['hashes'])
    need(len(cases)==172,'full historical count')
    return cases

if __name__=='__main__':
    data=references()
    print(len(data),sha(''.join(key+''.join(data[key]) for key in sorted(data)).encode('ascii')))
