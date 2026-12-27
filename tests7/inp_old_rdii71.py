from pathlib import Path
import sys,tempfile,subprocess,re,json,hashlib,os
T=Path(__file__).resolve().parent
A=T.parent/'app'
engine=A/'engine/swmm5.exe'
digest=lambda b:hashlib.sha256(b).hexdigest()
assert digest(engine.read_bytes())=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
root=Path(tempfile.mkdtemp(prefix='rdii-',suffix='.local',dir=T))
print(root.name)
src=(A/'examples/Brookside.inp').read_text('utf8').rstrip()+'\n\n[RDII]\nJ1 UH1 0.5\n\n[HYDROGRAPHS]\nUH1 RG1\n'
rtk='0.06 0.14 1.2 0.08 0.32 1.5 0.15 0.5 2.5'
extra='2 1 0.5'.split()
def simulate(name,data):
    d=root/name
    d.mkdir()
    (d/'run.inp').write_text(data,encoding='utf8')
    proc=subprocess.run([str(engine),'run.inp','run.rpt','run.out'],cwd=d,env={**os.environ,'TEMP':str(d),'TMP':str(d)},capture_output=True,timeout=15)
    rpt=(d/'run.rpt').read_text('ascii',errors='replace')
    out=(d/'run.out').read_bytes() if (d/'run.out').exists() else b''
    return {'out':digest(out),'info':[s.strip() for s in rpt.splitlines() if 'RDII' in s or 'ERROR' in s], 'size':len(out)}
script="""
const path=require('node:path'),fs=require('node:fs')
global.window=global
require(path.resolve('inp.js')); require(path.resolve('advanced7.js'))
const text=fs.readFileSync(0,'utf8')
const db=Flow7Advanced.create(text,true)
const draft=db.draft('HYDROGRAPHS',0)
if(!draft.legacy||draft.locked)throw Error('Not decoded')
const after=db.proposed(draft).apply()
if(after===text||after.split('; note').length!==2)throw Error('Wrong comment')
const round=Flow7Advanced.create(after,true)
const again=round.draft('HYDROGRAPHS',0)
if(again.legacy||again.locked||round.proposed(again).apply()!==after)throw Error('Not stable')
process.stdout.write(after)
"""
def compare(n,rows):
    original=src+rows
    newtext=subprocess.run(['node','-e',script],cwd=A/'ui',input=original.encode('ascii'),capture_output=True,check=True).stdout.decode('ascii')
    assert newtext.split('UH1 RG1')[0]==original.split('UH1 RG1')[0]
    old=simulate('old'+str(n),original)
    new=simulate('new'+str(n),newtext)
    assert old==new and new['size']>1000 and any('RDII Produced' in s and float(s.split()[-1])>0 for s in new['info'])
    assert not any('ERROR' in s for s in new['info'])
    print(n,old['out'][:8],old['info'][0])
    return dict(name=n,old=old,new=new)
if __name__=='__main__':
    records=[compare(n,'UH1 ALL '+rtk+' '+' '.join(extra[:n])+' ; note\n') for n in range(4)]
    records.append(compare('july','UH1 ALL '+rtk+' 2 1 0.5 ; note\nUH1 JUL '+rtk.replace('0.06','0.05')+'\n'))
    records.append(compare('mixed','UH1 ALL '+rtk+' ; note\nUH1 JUL SHORT 0.03 0.1 1.2 3 2 1\n'))
    records.append(compare('inactive','UH1 jul 0.1 0.2 1 0 0 0 0 0 0 ; note\n'))
    (root/'result.json').write_text(json.dumps(records,indent=2),encoding='utf8')

