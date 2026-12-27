// Compile with the x64 .NET Framework setup. No installation, loading of the
// candidate DLL, networking, command launch, or writes to registry/files.
using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography.X509Certificates;

internal static class Vc10Runtime
{
    internal const string InfoUrl = "https://www.microsoft.com/en-us/download/details.aspx?id=26999";
    internal const string X86Url = "https://download.microsoft.com/download/1/6/5/165255e7-1014-4d0a-b094-b6a430a6bffc/vcredist_x86.exe";
    internal const string MissingMessage =
        "未检测到可信的 Microsoft Visual C++ 2010 SP1 x86 运行库。即使电脑是 64 位，SWMM 求解器也需要 x86 版。\r\n"+
        "请从微软页面单独获取 vcredist_x86.exe，按安装程序提示完成安装或修复后再试。\r\n\r\n"+
        "The 32-bit SWMM solver requires Microsoft Visual C++ 2010 SP1 (x86), even on 64-bit Windows. "+
        "Get vcredist_x86.exe from Microsoft, install or repair it, then retry.\r\n"+InfoUrl;

    [StructLayout(LayoutKind.Sequential)]
    struct TrustFile {
        internal uint size;
        internal IntPtr path, file, subject;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct TrustData {
        internal uint size;
        internal IntPtr policy, sip;
        internal uint ui, revocation, choice;
        internal IntPtr file;
        internal uint action;
        internal IntPtr state, url;
        internal uint flags, context;
        internal IntPtr signatures;
    }
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("wintrust.dll", ExactSpelling=true)]
    static extern int WinVerifyTrust(IntPtr window, ref Guid action, ref TrustData data);
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
    static extern uint GetSystemWow64DirectoryW(StringBuilder path, uint size);

    // Standard Authenticode file verification. WTD_UI_NONE and cache-only URL
    // retrieval. Revocation is not refreshed during an offline installation.
    internal static int Trust(string path) {
        Guid action = new Guid("00AAC56B-CD44-11D0-8CC2-00C04FC295EE");
        var file = new TrustFile();
        var data = new TrustData();
        file.size=(uint)Marshal.SizeOf(file);
        data.size=(uint)Marshal.SizeOf(data);
        data.ui=2;
        data.choice=1;
        data.flags=0x1000 | 0x10;
        try {
            file.path=Marshal.StringToCoTaskMemUni(path);
            data.file=Marshal.AllocHGlobal((int)file.size);
            Marshal.StructureToPtr(file,data.file,false);
            return WinVerifyTrust(new IntPtr(-1),ref action,ref data);
        } finally {
            if(data.file!=IntPtr.Zero) Marshal.FreeHGlobal(data.file);
            if(file.path!=IntPtr.Zero) Marshal.FreeCoTaskMem(file.path);
        }
    }

    internal static string SystemPath() {
        if(!Environment.Is64BitOperatingSystem||!Environment.Is64BitProcess) return null;
        var dir=new StringBuilder(1024);
        uint n=GetSystemWow64DirectoryW(dir,(uint)dir.Capacity);
        if(n==0 || n>=dir.Capacity)return null;
        return Path.Combine(dir.ToString(),"vcomp100.dll");
    }
    internal static string Signer(string path) {
        using(var cert = new X509Certificate2(X509Certificate.CreateFromSignedFile(path)))
            return cert.GetNameInfo(X509NameType.SimpleName,false);
    }
    internal static Version VersionOf(FileVersionInfo file) {
        return new Version(file.FileMajorPart,file.FileMinorPart,file.FileBuildPart,file.FilePrivatePart);
    }
    internal static bool Supported(Version v) {
        return v!=null && v.Major==10 && v.Minor==0 && v>=new Version(10,0,40219,325);
    }
    internal static bool I386(BinaryReader reader) {
        var f=reader.BaseStream;
        if(f.Length<1024 || f.Length>2*1024*1024 || reader.ReadUInt16()!=0x5a4d)return false;
        f.Position=0x3c;
        int pe=reader.ReadInt32();
        if(pe<64 || pe+26L>f.Length)return false;
        f.Position=pe;
        if(reader.ReadUInt32()!=0x4550 || reader.ReadUInt16()!=0x014c)return false;
        f.Position=pe+22L;
        return (reader.ReadUInt16()&0x2000)!=0 && reader.ReadUInt16()==0x10b;
    }
    internal static string Inspect(string path) {
        try {
            if(String.IsNullOrEmpty(path)||!File.Exists(path))return "missing";
            if((File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)return "link";
            using(var reader=new BinaryReader(File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read))) {
                if(!I386(reader))return "architecture";
                var info=FileVersionInfo.GetVersionInfo(path);
                if(!String.Equals(info.OriginalFilename,"vcomp100.dll",StringComparison.OrdinalIgnoreCase))return "identity";
                if(!Supported(VersionOf(info)))return "version";
                int rc=Trust(path);
                if(rc!=0)return "trust-0x"+rc.ToString("X8");
                if(!String.Equals(Signer(path),"Microsoft Corporation",StringComparison.OrdinalIgnoreCase))return "publisher";
                return "ok";
            }
        } catch(Exception){return "unavailable";}
    }
    internal static bool Present() {
        try {return Inspect(SystemPath())=="ok";}
        catch(Exception){return false;}
    }
}
