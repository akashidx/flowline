"""Create an isolated portable release. Run venv python build.py [--design]."""
import pathlib,shutil,subprocess,sys,os,tempfile,json,hashlib
from pathlib import Path
work=Path(__file__).resolve().parent
os.chdir(work)
root=Path(tempfile.mkdtemp(dir=work,prefix='release-'))
app=work/'app'
def fingerprint():
    found={}
    for p in [work/'Flowline.spec',*sorted(app.rglob('*'))]:
        if not p.is_file() or '__pycache__' in p.parts or p.name.endswith(('.pyc','.blend1','settings.json')):continue
        with p.open('rb') as f:
            found[p.relative_to(work).as_posix()]=hashlib.file_digest(f,'sha256').hexdigest()
    return found
original=fingerprint()
(root/'build-source.json').write_text(json.dumps(original,indent=2,ensure_ascii=False),'utf8')
def tree(src,dst):
 shutil.copytree(src,dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc','flowline.settings.json'))
def check(cmd,**args):subprocess.run(cmd,check=True,**args)
print('Preparing',root,flush=True)
with (root/'build.log').open('wb') as lg:
 check([sys.executable,'-m','PyInstaller','--distpath',str(root/'dist'),'--workpath',str(root/'obj'),'Flowline.spec'],stdout=lg,stderr=lg)
target=root/'dist/Flowline'
for n in ['examples','blender']:tree(app/n,target/n)
if (work/'offline-manual/Guide.html').is_file():tree(work/'offline-manual',target)
tree(app/'engine',target/'_internal/engine')
if (work/'Classic').is_dir():tree(work/'Classic',target/'Classic')
if (work/'licenses').is_dir():tree(work/'licenses',target/'licenses')
print('Program',target,flush=True)
if '--design' in sys.argv:
 check([str(target/'Flowline.exe'),'--smoke-test','--verify-design'],cwd=root,timeout=270)
 if (root/'smoke-error.txt').exists():raise RuntimeError((root/'smoke-error.txt').read_text('utf8'))
 print('Design',json.loads((root/'smoke.json').read_text('utf8'))[-1],flush=True)
if (work/'verify.py').is_file() and (work/'orig/swmm5.exe').is_file():check([sys.executable,'verify.py',str(target)])
if original!=fingerprint():raise RuntimeError('Source changed during verification. Build again.')
(work/'last-verified.txt').write_text(str(root),'utf8')
print('OK',target)

