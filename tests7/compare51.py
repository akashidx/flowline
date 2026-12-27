"""Run on Windows in a new empty folder. Compare raw binary output, not a rounded plot."""
import json,hashlib,tempfile,sys,subprocess,shutil,os
from pathlib import Path
root=Path.cwd()
ref=Path(sys.argv[1]).resolve()
record=json.loads(Path(sys.argv[2]).read_text('utf8'))
build=Path(tempfile.mkdtemp(prefix='dll51-',dir=root))
runner=build/'Reference51.exe'
subprocess.run([str(Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'),'/nologo','/platform:x86','/target:exe','/out:'+str(runner),str(Path(__file__).with_name('Reference51.cs'))],check=True)
dll=Path(sys.argv[3]).resolve()
assert hashlib.sha256(dll.read_bytes()).hexdigest()=='a56a9c6d9889ea3df8f8e2ecae93901c63288ac1bc7033cd6dec05f026a08ed2'
shutil.copyfile(dll,build/'swmm5.dll')
data={}
for name,target in record.items():
    trial=[]
    for repeat in range(2):
        dest=build/(name+'-'+str(repeat));dest.mkdir()
        text=(ref/'examples'/name).read_text('utf-8-sig')
        (dest/'model.inp').write_bytes(text.replace('\n','\r\n').encode('utf8'))
        subprocess.run([str(runner)],cwd=dest,check=True,timeout=90)
        trial.append(hashlib.sha256((dest/'model.out').read_bytes()).hexdigest())
    data[name]={'Flowline':target['sha256'],'DLL_1':trial[0],'DLL_2':trial[1],'periods':target['periods'],'byte_identical':target['sha256']==trial[0]==trial[1]}
    print(name,data[name]['byte_identical'])
(root/'reference51.json').write_text(json.dumps(data,indent=2),'utf8')
assert len(data)==8 and all(x['byte_identical'] for x in data.values())
