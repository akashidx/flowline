"""Compile a test-only entry point against the same installation policy and real manifest.
Run on Windows with: python test_location.py path-to-build-directory
The test does not start the setup UI, extract the payload or register the application.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import build as b

TEST = r'''
using System;
using System.IO;
internal static class PolicyChecks {
    static int count;
    static void Check(bool result,string name){
        if(!result)throw new Exception(name);
        count++;
    }
    static void Invalid(string s){
        try { InstallLocation.Normalize(s); }
        catch(InvalidDataException){ count++; return; }
        throw new Exception("Bad path accepted: "+s);
    }
    static void Space(long free,long home,bool same,bool expected) {
        bool ok;
        string line=InstallLocation.DiskInfo(@"G:\Flowline 7.0",free,home,same,out ok);
        Check(ok==expected && line.Length>0,"Wrong capacity threshold");
    }
    public static int Main(){
        long need=InstallLocation.Required,local=InstallLocation.MaintenanceReserve;
        foreach(bool english in new bool[]{false,true}){
            Files.En=english;
            Space(need-1,local,false,false);
            Space(need,local,false,true);
            Space(need+local-1,0,true,false);
            Space(need+local,0,true,true);
            Space(need*10,local-1,false,false);
            Space(0,0,true,false);
        }
        Check(InstallLocation.SelectedFolder(@"G:\")==@"G:\Flowline 7.0","Drive root");
        Check(InstallLocation.SelectedFolder(@"D:\Apps\Flowline 7.0")==@"D:\Apps\Flowline 7.0","Duplicate folder");
        Check(InstallLocation.Normalize("G:/测试 场地/Flowline/")==@"G:\测试 场地\Flowline","Unicode path");
        Check(InstallLocation.Normalize("\"G:\\Apps\\Flowline 7.0\"")==@"G:\Apps\Flowline 7.0","Quoted path");
        Check(InstallLocation.Identity(@"G:\Site","a")!=InstallLocation.Identity(@"D:\Site","a"),"Moved folder");
        Check(InstallLocation.Identity(@"G:\Site","a")!=InstallLocation.Identity(@"G:\Site","b"),"Wrong installation id");
        string a=InstallLocation.CreateStageName(@"G:\Projects\Flowline");
        Check(Path.GetDirectoryName(a)==@"G:\Projects","Stage on a different volume");
        foreach(var s in new string[]{null,"","relative","D:","D:relative",@"D:\",@"D:\..\Test",@"D:\Test\.\1",
            @"D:\CON.txt",@"G:\Bad. ",@"G:\x:y",@"\\host\share\name",@"\\?\C:\Local",@"G:\temp\*.tmp",
            @"G:\temp\PRN",@"G:\x\COM1 ",@"D:\"+new string('x',210)}) Invalid(s);
        Console.WriteLine("PASS: "+count+" location checks, including 12 simulated capacity boundaries");
        return 0;
    }
}
'''

def main():
    job=Path(sys.argv[1]).resolve(strict=True)
    if job.parent!=b.HERE or not job.name.startswith(('build-', 'check-')):
        raise SystemExit('Use a local setup70/build-* or setup70/check-* directory')
    with tempfile.TemporaryDirectory(dir=job) as tmp:
        src=Path(tmp)/'PolicyChecks.cs'
        src.write_text(TEST,'utf8')
        args=[str(b.CSC),'/nologo','/platform:x64','/codepage:65001','/target:exe','/main:PolicyChecks',
              '/define:STATIC_TEST','/out:PolicyChecks.exe','/r:System.IO.Compression.dll',
              '/r:System.Drawing.dll','/r:System.Windows.Forms.dll','/r:Microsoft.CSharp.dll',
              '/resource:'+str(job/'Files.tsv')+',Flowline.Index']
        args += [str(b.HERE/f) for f in b.SOURCES] + [str(job/'Build.cs'),str(job/'SetupHash.cs'),str(src)]
        subprocess.run(args,check=True,cwd=tmp)
        subprocess.run([str(Path(tmp)/'PolicyChecks.exe')],check=True,cwd=tmp)

if __name__=='__main__':
    main()
