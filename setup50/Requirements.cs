#if !REMOVE
using System;
using System.Text;
using System.IO;
using System.Collections.Generic;
using Microsoft.Win32;
internal static class Requirements {
    internal const string WebUrl="https://developer.microsoft.com/microsoft-edge/webview2/#download";
    const string WebKey=@"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
    [System.Runtime.InteropServices.DllImport("kernel32.dll")]
    static extern int IsWow64GuestMachineSupported(ushort type,out bool supported);
    [System.Runtime.InteropServices.DllImport("kernel32.dll",CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
    static extern uint GetSystemWow64Directory(StringBuilder name,uint length);
    static object Get(RegistryKey parent,string name,string field) {
        try {
            using(var key=parent.OpenSubKey(name,false))return key==null?null:key.GetValue(field);
        } catch(UnauthorizedAccessException){return null;}
    }
    internal static bool Runtime(string text) {
        Version value;
        // This UI relies on :has and container queries. Runtime presence alone is insufficient.
        return Version.TryParse(text,out value) && value.Major>=105;
    }
    internal static bool Wow64() {
        bool support;
        try { return IsWow64GuestMachineSupported(0x014c,out support)==0 && support; }
        catch(EntryPointNotFoundException) {
            var dir=new StringBuilder(1024);
            var n=GetSystemWow64Directory(dir,1024);
            return n>0 && n<1024 && File.Exists(Path.Combine(dir.ToString(),"kernel32.dll"));
        }
    }
    internal static string Missing(bool x64,int build,bool client,bool wow,int release,bool web) {
        var errors=new List<string>();
        if(!x64 || build<10240 || !client)errors.Add("Windows 10 / 11 x64");
        if(!wow)errors.Add("WOW64 · 32 位求解器 / x86 solver");
        if(release<394802)errors.Add(".NET Framework 4.6.2+");
        if(!web)errors.Add("Microsoft Edge WebView2 Runtime 105+\r\n请安装或更新 x64 离线版 / Install or update the x64 Evergreen Standalone Runtime\r\n"+WebUrl);
        return String.Join("\r\n\r\n",errors);
    }
    internal static bool WebAvailable() {
        return Runtime(Get(Registry.LocalMachine,@"SOFTWARE\WOW6432Node\"+WebKey,"pv") as string) ||
               Runtime(Get(Registry.CurrentUser,@"SOFTWARE\"+WebKey,"pv") as string);
    }
    internal static string Detect(bool systemOnly=false) {
        var lm=Registry.LocalMachine;
        const string os=@"SOFTWARE\Microsoft\Windows NT\CurrentVersion";
        string type=(string)Get(lm,os,"InstallationType");
        string cpu=(string)Get(lm,@"SYSTEM\CurrentControlSet\Control\Session Manager\Environment","PROCESSOR_ARCHITECTURE");
        int build;
        Int32.TryParse(Convert.ToString(Get(lm,os,"CurrentBuildNumber")),out build);
        bool x64=Environment.Is64BitOperatingSystem && Environment.Is64BitProcess && String.Equals(cpu,"AMD64",StringComparison.OrdinalIgnoreCase);
        int release=Convert.ToInt32(Get(lm,@"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full","Release"));
        string missing=Missing(x64,build,type=="Client",Wow64(),release,systemOnly||WebAvailable());
        if(!systemOnly&&!Vc10Runtime.Present())missing+=(missing.Length==0?"":"\r\n\r\n")+Vc10Runtime.MissingMessage;
        return missing;
    }
    internal static void Verify(bool systemOnly=false) {
        string note=Detect(systemOnly);
        Files.Guard(note.Length==0,"缺少运行条件 / Missing requirements\r\n\r\n"+note+
            "\r\n\r\n请补齐后重新打开安装程序。可按 Ctrl+C 复制此信息。\r\nComplete these steps separately, then retry. Press Ctrl+C to copy.");
    }
}
#endif
