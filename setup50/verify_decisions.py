"""Exercise preflight, duplicate registration and document retention predicates.
All filesystem writes are limited to a new workspace test folder. Neither
Installer.Apply nor the uninstaller or a shortcut/registry writer is invoked.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from build import HERE, CSC, ICON, sha, check

def verify(job):
    job=job.resolve(strict=True)
    check(job.parent==HERE,'Pass a build folder created here')
    state=json.loads((job/'result.json').read_bytes())
    for k,file in (('source_sha256',HERE/'Setup.cs'),('requirements_sha256',HERE/'Requirements.cs'),
                   ('vc10_sha256',HERE/'Vc10Runtime.cs'),('prerequisites_sha256',HERE/'Prerequisites.cs'),
                   ('index_sha256',job/'Files.tsv')):
        check(sha(file)==state[k],'File has changed since build: '+str(file))
    trial=HERE/state['sandbox']
    check(trial.parent==HERE and trial.name.startswith('verify-'),'Sandbox folder')
    root=Path(tempfile.mkdtemp(prefix='review-',dir=HERE))
    print('Evidence',root,flush=True)
    env={**os.environ,'TMP':str(root),'TEMP':str(root),'TMPDIR':str(root)}
    src=(trial/'Studio/RainGarden.inp').read_bytes()
    (root/'edited.inp').write_bytes(bytes([src[0]^1])+src[1:])
    (root/'longer.inp').write_bytes(src+b'\r\n; additional line')
    def compile_sample(exe,main,code,remove=False):
        cmd=[str(CSC),'/nologo','/platform:x64','/codepage:65001','/r:System.IO.Compression.dll',
             '/out:'+exe,'/main:'+main,'/resource:'+str(job/'Files.tsv')+',Flowline.Index']
        if ICON.is_file():cmd+=['/win32icon:'+str(ICON)]
        if remove:cmd+=['/define:REMOVE']
        cmd.extend(str(p) for p in [job/'Build.cs',job/'SetupHash.cs',HERE/'Setup.cs',HERE/'Requirements.cs',HERE/'Prerequisites.cs',HERE/'Vc10Runtime.cs',HERE/code])
        subprocess.run(cmd,cwd=root,env=env,timeout=30,check=True)
    compile_sample('Checks.exe','Checks','Checks.cs')
    r=subprocess.run([str(root/'Checks.exe'),str(trial)],cwd=root,env=env,timeout=30,capture_output=True)
    (root/'result.txt').write_bytes(r.stdout+r.stderr)
    print(r.stdout.decode('utf8','replace'))
    r.check_returncode()
    for mode in [False,True]:
        exe='Layout-'+str(mode)+'.exe'
        compile_sample(exe,'LayoutCheck','Layout.cs',mode)
        subprocess.run([str(root/exe)],cwd=root,env=env,timeout=30,check=True)
    check(len(list(root.glob('*.png')))==4,'Missing language previews')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('build',type=Path)
    verify(parser.parse_args().build)
