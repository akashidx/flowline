"""Run only the known 5.1.010 CLI and only the clean, byte-checked fixtures from inp_verify72.py."""
from pathlib import Path
import json, hashlib, subprocess, tempfile, re, sys, struct

T=Path(__file__).resolve().parent
EXE=T.parent/'app/engine/swmm5.exe'
sha=lambda content:hashlib.sha256(content).hexdigest()
sig=sha(EXE.read_bytes())
assert sig=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
wd=T/sys.argv[1]
assert re.fullmatch('input72-[a-z0-9_]+[.]local',wd.name) and wd.resolve().parent==T
dest=Path(tempfile.mkdtemp(prefix='solver72-',suffix='.local',dir=T))
print(dest.name,flush=True)
known={
    "options": "7228ee5460b5a3cfb47aaafdebe241b85142935d72d1b3334a84ee3abdef210c",
    "restart": "763997749712458b392b90a1cf70e64951e5db0c0e05cde583f440095e9a7fbb",
    "title": "b2b975ff1fe5758e10723096e2b5f1da1c47fe29ccc5c4be9426080addfb62e5",
    "climate": "c058144a60843c13a14138f9bb342ec05f1ac63c82ca46c67e12c9b5d069465b",
    "snow": "2b4684d2888d1094b2d5eb24565d25f243c34be9960f09f18ac79a2dfca0cace",
    "patterns": "0c54b342651f255aed75b172637e67dd9ddc2e30160476689f22d8fa1f37e272",
    "curves": "e3e6cae3447c0d09e033cff93fb901a7b9913b3aa5e3a9af4ff4d0c9d968c9b4",
    "timeseries": "ea31077ebe2143c1ff4a6dfba08b1e26be16089122c9461eef512d5782b65a2f",
    "rtk": "9d36f728ea9a7d817a35721026be69dbbf5567b10335483c078e99585dec397a"
}
report={'engine':sig,'models':wd.name,'runs':{}}
def run(name,body):
    assert not (dest/(name+'.inp')).exists()
    (dest/(name+'.inp')).write_bytes(body)
    p=subprocess.run([EXE,name+'.inp',name+'.rpt',name+'.out'],capture_output=True,cwd=dest,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    rpt=(dest/(name+'.rpt')).read_text('latin1')
    assert p.returncode==0 and 'Build 5.1.010' in rpt and 'ERROR ' not in rpt,(name,rpt[:750])
    out=(dest/(name+'.out')).read_bytes()
    periods,errcode,magic=struct.unpack_from('<iii',out,len(out)-12)
    assert magic==516114522 and not errcode and periods==(79 if name in ['options','restart']else 47),(name,periods,magic,errcode)
    report['runs'][name]={'inp':sha(body),'out':sha(out),'periods':periods,'warnings':[line.strip() for line in rpt.splitlines()if 'WARNING 'in line]}
    if name=='options':
        for f in ['downstream.dat','start.hsf']:
            data=(dest/f).read_bytes()
            assert len(data)>128
            report[f]={'bytes':len(data),'sha256':sha(data)}
    if name=='title':
        assert all(t in rpt for t in ['Field test 72','State 2','Line three']) and 'Do not print line four' not in rpt and 'FLOWLINE_TITLE_HEADER' not in rpt,rpt[:630]
    return out
for name,sig in known.items():
    data=(wd/(name+'.inp')).read_bytes()
    assert sha(data)==sig,name
    out=run(name,data)
    if name=='rtk':
        text=data.decode('utf8')
        first=text.index('Block_New ALL SHORT')
        storm=text.index('[RDII]')
        short,medium,summer=text[first:storm].splitlines()
        months='JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
        expanded='\r\n'.join(x.replace(' ALL ',' '+m+' ')for m in months for x in (summer if m=='JUL' else short,medium))
        alternate=text[:first]+expanded+'\r\n'+text[storm:]
        assert run('expanded',alternate.encode())==out,'ALL + JUL vs explicit monthly responses'
with (dest/'solver.json').open('x') as f:json.dump(report,f,indent=2)
print('OK',len(report['runs']),report['start.hsf']['bytes'],report['downstream.dat']['bytes'])
