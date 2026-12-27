"""Build and sandbox-check an offline per-user Flowline setup with stock .NET 4.x.
This never starts an install, registers a program, or creates shortcuts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import uuid
import zipfile

HERE=Path(__file__).resolve().parent
CSC=Path(os.environ.get('WINDIR','C:/Windows'))/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
ICON=HERE.parent/'app/Flowline.ico'


def check(ok,msg):
    if not ok:raise ValueError(msg)


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def records(archive):
    rows=[]
    seen=set()
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            name=item.filename
            parts=name.split('/')
            check(item.orig_filename==name and not item.is_dir() and name and len(name)<=220 and
                  not re.search(r'[<>:"\\|?*\x00-\x1F]',name) and not item.flag_bits&1 and
                  not stat.S_ISLNK(item.external_attr>>16) and not (item.external_attr&0x400),
                  'Invalid file '+name)
            for part in parts:
                check(part and part==part.strip() and not part.endswith('.') and
                      not re.fullmatch(r'(CON|NUL|PRN|AUX|COM[0-9¹²³]|LPT[0-9¹²³]|CONIN\$|CONOUT\$)',
                                       part.split('.')[0].strip(),re.I),'Unsafe Windows filename '+name)
            check(name.casefold() not in seen,'Duplicate name '+name)
            seen.add(name.casefold())
            check(item.compress_type in (0,8) and item.file_size<2**31,'Use a regular ZIP')
            with z.open(item) as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            rows.append((digest,item.file_size,name))
    for _,_,name in rows:
        parts=name.casefold().split('/')
        check(not any('/'.join(parts[:i]) in seen for i in range(1,len(parts))),'File and directory conflict')
    check('flowline/flowline.exe' in seen and sum(x[1] for x in rows)<4*2**30,'Unexpected application package')
    return rows


def build(src,version):
    check(re.fullmatch(r'\d{1,4}\.\d{1,4}(?:\.\d{1,4})?',version),'Example version: 5.0')
    check(CSC.is_file(),'No x64 .NET Framework compiler')
    job=Path(tempfile.mkdtemp(prefix='build-',dir=HERE))
    print('Workspace',job,flush=True)
    env={**os.environ,'TEMP':str(job),'TMP':str(job),'TMPDIR':str(job)}
    digest=sha(src)
    rows=records(src)
    index=job/'Files.tsv'
    index.write_text(''.join(f'{h}\t{n}\t{name}\n' for h,n,name in rows),'utf8',newline='\n')
    version4=version+'.0'*(3-version.count('.'))
    data=job/'Build.cs'
    size=sum(row[1] for row in rows)
    data.write_text('internal static class Build {\n'+
        f'internal const string Version="{version}", Version4="{version4}", Id="{digest[:16]}", Digest="{digest}", IndexHash="{sha(index)}";\n'+
        f'internal const int Count={len(rows)}; internal const long Size={size}L, ZipSize={src.stat().st_size}L;\n'+'}\n','utf8')
    compiler=[str(CSC),'/nologo','/target:winexe','/platform:x64','/optimize+','/codepage:65001',
              '/r:System.IO.Compression.dll','/r:System.Drawing.dll','/r:System.Windows.Forms.dll',
              '/r:Microsoft.CSharp.dll','/resource:Files.tsv,Flowline.Index']
    if ICON.is_file():compiler+=['/win32icon:'+str(ICON)]
    def compile_exe(name,*extra):
        subprocess.run(compiler+['/out:'+name]+list(extra)+[str(HERE/'Setup.cs'),str(HERE/'Requirements.cs'),str(HERE/'Vc10Runtime.cs'),str(HERE/'Prerequisites.cs'),data.name],
                       cwd=job,env=env,check=True,timeout=180)
    helper=job/'Remove-Flowline.exe'
    compile_exe(helper.name,'/define:REMOVE')
    (job/'SetupHash.cs').write_text('internal static class Setup { internal const string HelperHash="'+sha(helper)+'"; }\n','ascii')
    exe=job/'Flowline-Setup.exe'
    compile_exe(exe.name,'/resource:'+str(src)+',Flowline.Payload','/resource:'+helper.name+',Flowline.Remove','SetupHash.cs')
    print('Compiled',exe.stat().st_size,'bytes. Verifying the embedded archive...',flush=True)
    trial=HERE/('verify-'+uuid.uuid4().hex[:12])
    # No modal UI and no shell operations on this execution path.
    subprocess.run([str(exe),'--verify-only',str(trial)],cwd=job,env=env,timeout=300,check=True)
    expected={name:(n,h) for h,n,name in rows}
    actual={f.relative_to(trial).as_posix():(f.stat().st_size,sha(f)) for f in trial.rglob('*') if f.is_file()}
    check(actual==expected and sha(src)==digest,'Extracted file mismatch')
    exe_hash=sha(exe)
    out=job/'Flowline-Setup-Windows.zip'
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_STORED) as z:z.write(exe,exe.name)
    with zipfile.ZipFile(out) as z:
        check(z.namelist()==[exe.name],'Wrong outer contents')
        with z.open(exe.name) as f:check(hashlib.file_digest(f,'sha256').hexdigest()==exe_hash,'Stored EXE mismatch')
    result=dict(version=version,package_sha256=digest,files=len(rows),installed_bytes=size,
                setup_bytes=exe.stat().st_size,setup_sha256=exe_hash,output=str(out),output_sha256=sha(out),
                helper_bytes=helper.stat().st_size,helper_sha256=sha(helper),source_sha256=sha(HERE/'Setup.cs'),
                requirements_sha256=sha(HERE/'Requirements.cs'),vc10_sha256=sha(HERE/'Vc10Runtime.cs'),
                prerequisites_sha256=sha(HERE/'Prerequisites.cs'),index_sha256=sha(index),verified_extracted=len(actual),sandbox=trial.name,mode='extract-only',
                installer_run=False,uninstaller_run=False)
    (job/'result.json').write_text(json.dumps(result,indent=2),'utf8')
    print(json.dumps(result,indent=2),flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload',type=Path)
    parser.add_argument('--version',default='5.1')
    args=parser.parse_args()
    build(args.payload.resolve(strict=True),args.version)
