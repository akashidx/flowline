using System;
using System.Runtime.InteropServices;
using System.IO;
using System.Security.Cryptography;
class Reference51 {
 [DllImport("swmm5.dll",CallingConvention=CallingConvention.StdCall,ExactSpelling=true)]
 static extern int swmm_getVersion();
 [DllImport("swmm5.dll",CallingConvention=CallingConvention.StdCall,ExactSpelling=true,CharSet=CharSet.Ansi)]
 static extern int swmm_run(string inp,string rpt,string output);
 static int Main(){
  string path=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"swmm5.dll");
  using(SHA256 h=SHA256.Create())using(var f=File.OpenRead(path)){
    if(BitConverter.ToString(h.ComputeHash(f)).Replace("-","").ToLowerInvariant()!="a56a9c6d9889ea3df8f8e2ecae93901c63288ac1bc7033cd6dec05f026a08ed2")return 81;
  }
  if(swmm_getVersion()!=51000)return 82;
  return swmm_run("model.inp","model.rpt","model.out");
 }
}