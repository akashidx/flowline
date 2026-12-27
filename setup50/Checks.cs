// Read-only behavioural checks. No installation, shell changes, or removal.
using System;
using System.IO;
using System.Linq;
internal static class Checks {
    static int n=0;
    static void Expect(bool ok,string tag){if(!ok)throw new Exception(tag); n++;}
    static void Main(string[] args) {
        string local=Requirements.Detect();
        Console.WriteLine("Local runtime: "+(String.IsNullOrEmpty(local)?"PASS":local));
        Expect(Requirements.Missing(true,10240,true,true,394802,true)=="","Minimum");
        Expect(Requirements.Missing(true,22631,true,true,528040,true)=="","Windows 11");
        Expect(Requirements.Missing(false,22631,true,true,528040,true).Contains("x64"),"Non x64");
        Expect(Requirements.Missing(true,9600,true,true,528040,true).Contains("Windows"),"Old Windows");
        Expect(Requirements.Missing(true,22631,false,true,528040,true).Contains("Windows"),"Client only");
        Expect(Requirements.Missing(true,22631,true,false,528040,true).Contains("WOW64"),"WOW64");
        Expect(Requirements.Missing(true,22631,true,true,394801,true).Contains("4.6.2"),"Old NET");
        Expect(Requirements.Missing(true,22631,true,true,394802,false).Contains(Requirements.WebUrl),"WebView URL");
        Expect(!Requirements.Runtime(null) && !Requirements.Runtime("") && !Requirements.Runtime("0.0.0.0") &&
               !Requirements.Runtime("0.0") && !Requirements.Runtime("corrupt"),"Missing runtime");
        Expect(!Requirements.Runtime("85.0.0.0") && !Requirements.Runtime("104.0.9999.99"),"Outdated runtime");
        Expect(Requirements.Runtime("105.0.1343.25") && Requirements.Runtime("120.0.1.1"),"Detected runtime");
        Expect(Files.Conflict("Flowline-"+Build.Version,null,null),"Reserved key");
        Expect(Files.Conflict("Flowline-"+Build.Id,Build.Version,Build.Digest),"Same release");
        Expect(Files.Conflict("Flowline-old",Build.Version,new string('1',64)),"Repackaged same release");
        Expect(Files.Conflict("Flowline-old",Build.Version4,new string('0',64)),"Zero-padded version");
        Expect(!Files.Conflict("Flowline-old","4.9",new string('0',64)),"Old version alongside");
        foreach(var bad in new string[]{"../A","x/../../A","abc\\xyz","C:/Files","/UNC","//UNC","nul.txt","CON","foo:bar","x."," y","x/","x//y","LPT1.pdf","x/\0"}){
            Expect(!Files.SafeName(bad),"unsafe path");
        }
        Expect(Vc10Runtime.Supported(new Version(10,0,40219,325)),"Security update floor");
        Expect(Vc10Runtime.Supported(new Version(10,0,40219,473)),"Current VC10 runtime");
        Expect(!Vc10Runtime.Supported(new Version(10,0,40219,1)),"Legacy private runtime");
        Expect(!Vc10Runtime.Supported(new Version(11,0,60000,5)),"Wrong runtime");
        Expect(!Vc10Runtime.Supported(null),"Missing version");
        Expect(Vc10Runtime.MissingMessage.Contains("vcredist_x86.exe"),"Actionable runtime guidance");
        var index=Files.Index();
        Expect(!index.Keys.Any(k=>k.EndsWith("/vcomp100.dll",StringComparison.OrdinalIgnoreCase)),"No legacy runtime redistributed");
        Expect(!index.Keys.Any(k=>k.StartsWith("Flowline/Classic/",StringComparison.OrdinalIgnoreCase)),"No legacy GUI");
        var doc=index["Studio/RainGarden.inp"];
        string src=Files.Inside(args[0],doc.Path);
        Expect(Files.Unchanged(src,doc),"Original file");
        Expect(!Files.Unchanged("edited.inp",doc),"Same-size edit must survive");
        Expect(!Files.Unchanged("longer.inp",doc),"Longer edit must survive");
        Expect(!index.ContainsKey("Studio/personal.inp"),"User file excluded");
        Console.WriteLine("PASS "+n+" read-only checks");
    }
}
