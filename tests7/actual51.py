"""Use copies saved by EPA SWMM 5.1.010. No legacy executable required during this comparison."""
from pathlib import Path
import json,sys,hashlib,subprocess,tempfile,re
app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
from results import Out
from pro7 import snapshot,duration,collect
from types import SimpleNamespace
ref=Path(sys.argv[1]).resolve()
engine=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else app/'engine/swmm5.exe'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(engine.read_bytes())=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
root=Path(tempfile.mkdtemp(prefix="comparison-",dir=Path.cwd()))
cases=[('Session',0,'Frame1'),('Session',11,'Frame12'),('QualityGUI',6,'Quality07'),('LID-USGUI',0,'LID-US01'),('GWGUI',13,'GW14')]+[(s+'GUI',6,s+'07') for s in 'CFS GPM MGD CMS LPS MLD'.split()]
records=[]
def run(directory,source):
    directory.mkdir()
    (directory/'case.inp').write_bytes(source)
    studio=SimpleNamespace(_proc=subprocess.Popen([str(engine),'case.inp','case.rpt','case.out'],cwd=directory,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=0x08000000))
    msg=collect(studio,source.decode('utf8','replace'))
    rpt=(directory/'case.rpt').read_text('utf8','replace')
    if studio._proc.returncode or 'ERROR ' in rpt:raise RuntimeError((directory,rpt[:550],msg[:90]))
    return Out(directory/'case.out'),studio._progress7
for k,frame,hot in cases:
    gui=(ref/(k+'.out')).read_bytes();raw=(ref/(k+'.inp')).read_bytes();refhsf=(ref/(hot+'.hsf')).read_bytes()
    for n in [1,2]:
        wd=root/(hot+'-'+str(n))
        out,progress=run(wd,raw)
        buf=snapshot(out,frame)
        trial=wd/'resume'
        trial.mkdir()
        (trial/'period.hsf').write_bytes(buf)
        child=trial/'stage'
        text=raw+b'\r\n[FILES]\r\nUSE HOTSTART "../period.hsf"\r\n'
        out2,_=run(child,text)
        r=dict(model=k,period=frame+1,repeat=n,progress=progress,restored_periods=out2.meta['n'],input=sha(raw),
            GUI_OUT=sha(gui),new_OUT=sha(Path(out.path).read_bytes()),GUI_HSF=sha(refhsf),new_HSF=sha(buf))
        records.append(r)
        assert r['GUI_OUT']==r['new_OUT'] and r['GUI_HSF']==r['new_HSF'] and r['restored_periods']
        if k=='Session':assert progress['seconds']==10800 and progress['total']==14400
        print(k,n,frame+1,progress['seconds'],flush=True)
(root/'actual51.json').write_text(json.dumps(records,indent=1),'utf8')
print(root,flush=True)
