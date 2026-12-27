"""Check built-in transect conventions using the previously verified solver only."""
import hashlib,os,re,subprocess,tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent/'app'
SWMM = APP/'engine/swmm5.exe'
ENGINE_SHA='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
def base():
    return (APP/'examples/Brookside.inp').read_text('utf8').replace('INPUT NO','INPUT YES').replace('P1  CIRCULAR  0.75  0  0  0  1','P1  IRREGULAR  T  0  0  0  1')
def probe(root, name, text):
    assert hashlib.sha256(SWMM.read_bytes()).hexdigest()==ENGINE_SHA
    dest=root/name
    dest.mkdir()
    (dest/'model.inp').write_text(text,'ascii')
    subprocess.run([str(SWMM),'model.inp','model.rpt','model.out'],cwd=dest,timeout=18,capture_output=True,
                   env=dict(os.environ,TEMP=str(dest),TMP=str(dest)))
    return (dest/'model.rpt').read_text('latin1')
if __name__=='__main__':
    root=Path(tempfile.mkdtemp(prefix='channel-probe-',suffix='.local',dir=HERE))
    print(root.name)
    test='NC 0.041 0.051 0.031\nX1 T 7 2 6 0 0 1 1 0\nGR 3 0 2 2 0 3 0 5 2 6 3 8 4 9\n'
    for name,repl in [('normal',()),('scale',('1 1 0','1 2 10')),('length',('1 1 0','2 1 0')),
              ('equal',('0 3','0 2')),('zeros',('1 1 0','0 0 0')),('counts',('T 7','T 5')),
              ('banks',('T 7 2 6','T 7 2.1 5.9')),('noNC',('NC 0.041 0.051 0.031\n','')),
              ('zeroNC',('0.041 0.051','0 0')),('xshort',('0 0 1 1 0','0 0 1 1'))]:
        text=base().replace('[SUBCATCHMENTS]','[TRANSECTS]\n'+(test.replace(*repl) if repl else test)+'\n[SUBCATCHMENTS]')
        rpt=probe(root,name,text)
        lines=[l.strip() for l in rpt.splitlines()if 'ERROR ' in l or 'WARNING ' in l or l.strip().startswith('P1 ')]
        print(name,lines[:3])
