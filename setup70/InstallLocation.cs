using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

// Shared between setup and the per-user maintenance executable.
internal static class InstallLocation {
    const long MiB=1048576L;
    internal const long Reserve=64*MiB;
    internal const long MaintenanceReserve=4*MiB;
    internal const string Leaf="Flowline 7.0";
    internal const string Marker=".flowline-7.0.install";
    static readonly Lazy<int> Longest=new Lazy<int>(()=>Files.Index().Keys.Max(x=>x.Length));
    static string T(string zh,string en){return Files.T(zh,en);}
    internal static string SelectedFolder(string parent){
        string trimmed=parent.TrimEnd('\\');
        return (Files.CI.Equals(Path.GetFileName(trimmed),Leaf)||Files.CI.Equals(Path.GetFileName(trimmed),"Flowline-7.0")||
            Files.CI.Equals(Path.GetFileName(trimmed),"Flowline")) ? trimmed : Path.Combine(parent,Leaf);
    }
    internal static string Normalize(string text){
        string s=(text??"").Trim().Replace('/','\\');
        if(s.Length>1 && s[0]=='"' && s[s.Length-1]=='"')s=s.Substring(1,s.Length-2);
        Files.Guard(s.Length>=3 && "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz".Contains(s[0]) &&
            s[1]==':' && s[2]=='\\',T(@"请输入本地完整路径，例如 G:\Apps\Flowline 7.0。",@"Enter a full local path, e.g. G:\Apps\Flowline 7.0."));
        s=s.TrimEnd('\\');
        Files.Guard(s.Length>3,T("请指定文件夹，不能直接安装到磁盘根目录。","Choose a folder below the drive root."));
        Files.Guard(Files.SafeName(s.Substring(3).Replace('\\','/')),T("文件夹名无效。请检查字符、空格和路径层级。","Check folder names, special characters and spaces."));
        string root=Path.GetFullPath(s);
        Files.Guard(Files.CI.Equals(root,s),T("请使用不含相对路径的完整地址。","Use an absolute path with no relative components."));
        Files.Guard(root.Length+1+Longest.Value<248 && Path.GetDirectoryName(root).Length+1+24+1+Longest.Value<248,
            T("路径过长，请选择更短的安装位置。","This path is too long. Choose a shorter folder."));
        return root;
    }
    internal static void Local(string root){
        var drive=new DriveInfo(Path.GetPathRoot(root));
        Files.Guard((drive.DriveType==DriveType.Fixed || drive.DriveType==DriveType.Removable) && drive.IsReady,
            T("请选择已连接的本地磁盘。","Select an available local drive."));
        // A linked ancestor can change volumes and invalidate both space checks and maintenance.
        for(string d=root;!String.IsNullOrEmpty(d);d=Path.GetDirectoryName(d)){
            try {
                var attrs=File.GetAttributes(d);
                Files.Guard((attrs&FileAttributes.ReparsePoint)==0,T("安装路径不能包含链接或联接点。","The path cannot include links or junctions."));
                Files.Guard((attrs&FileAttributes.Directory)!=0,T("同名文件已存在，请更换文件夹。","A file already uses this path. Choose another folder."));
            } catch(FileNotFoundException){} catch(DirectoryNotFoundException){}
        }
    }
    internal static string Identity(string root,string id){
        return "Flowline/"+Build.Version+"\n"+Path.GetFullPath(root).ToUpperInvariant()+"\n"+Build.Digest+"\n"+id+"\n";
    }
    internal static void VerifyIdentity(string root,RegistryKey key){
        string id=key.GetValue("LocationId") as string;
        string path=Path.Combine(root,Marker);
        Files.CleanPath(path);
        Files.Guard(!String.IsNullOrEmpty(id) && id.Length==32 && id.All(Uri.IsHexDigit) &&
            File.Exists(path) && new FileInfo(path).Length<2048 && File.ReadAllText(path,Encoding.UTF8)==Identity(root,id),
            T("安装目录标记不匹配。请检查驱动器及安装位置，未移除任何文件。","Installation marker mismatch. Check the drive and folder. Nothing was removed."));
    }
#if !REMOVE
    static string Space(long n){return (n/1073741824.0).ToString("0.00")+" GiB";}
    internal static long Required { get {return Build.Size+Reserve;} }
    internal static string DiskInfo(string root,long free,long maintenanceFree,bool sameDrive,out bool enough){
        string target=Path.GetPathRoot(root).TrimEnd('\\');
        long needed=Required+(sameDrive ? MaintenanceReserve : 0);
        enough=free>=needed && (sameDrive || maintenanceFree>=MaintenanceReserve);
        string line=target+T("  可用 ","  Free ")+Space(free)+T("    ·    需要 ","    ·    Required ")+Space(needed);
        if(free<needed)return line+T("    ·    空间不足","    ·    Not enough space");
        if(!sameDrive && maintenanceFree<MaintenanceReserve)
            return T("用户配置盘需保留 4 MiB 用于卸载工具。","The user profile drive needs 4 MiB for maintenance.");
        return line+T("    ·    空间充足","    ·    Enough space");
    }
    internal static string Capacity(string root,out bool ok){
        string drive=Path.GetPathRoot(root),home=Path.GetPathRoot(Files.Home);
        bool same=Files.CI.Equals(drive,home);
        long free=new DriveInfo(drive).AvailableFreeSpace;
        return DiskInfo(root,free,same?free:new DriveInfo(home).AvailableFreeSpace,same,out ok);
    }
    internal static string Validate(string text,bool space,out string message) {
        string root=Normalize(text);
        Local(root);
        string maintenance=Path.GetDirectoryName(Files.Helper);
        Files.Guard(!Files.CI.Equals(Files.Home,root) && !Files.CI.Equals(maintenance,root) &&
            !root.StartsWith(maintenance+"\\",StringComparison.OrdinalIgnoreCase),
            T("请勿选择维护工具目录。","Choose a folder outside the maintenance area."));
        Files.Guard(Files.NoEntry(root) || !Directory.EnumerateFileSystemEntries(root).Any(),
            T("文件夹已有内容。请另选空文件夹或新建子目录。","This folder is not empty. Choose an empty or new folder."));
        message="";
        if(space){
            bool ok;
            message=Capacity(root,out ok);
            Files.Guard(ok,message);
        }
        return root;
    }
    internal static void CheckSpace(string stage){
        bool enough;
        string line=Capacity(stage,out enough);
        Files.Guard(enough,line);
    }
    internal static string CreateStageName(string root){
        return Path.Combine(Path.GetDirectoryName(root),".fl-"+Guid.NewGuid().ToString("N").Substring(0,20));
    }
    internal static string Commit(string root,string stage,bool existing) {
        string unused;
        Validate(root,false,out unused);
        Files.CleanPath(stage);
        Files.Guard(Files.CI.Equals(Path.GetDirectoryName(stage),Path.GetDirectoryName(root)) &&
             Path.GetFileName(stage).StartsWith(".fl-",StringComparison.Ordinal), "Setup staging location");
        string id=Guid.NewGuid().ToString("N");
        using(var f=new FileStream(Path.Combine(stage,Marker),FileMode.CreateNew,FileAccess.Write,FileShare.None)){
            byte[] data=Encoding.UTF8.GetBytes(Identity(root,id));f.Write(data,0,data.Length);
        }
        if(!existing){
            Files.Guard(Files.NoEntry(root),T("安装期间目标文件夹已被创建。","The destination was created during setup."));
            Directory.Move(stage,root);
        }else{
            // Preserve an existing empty folder, including its owner and permissions.
            Files.Guard(Directory.Exists(root),T("目标文件夹已更改，请重新选择。","The destination changed. Select it again."));
            foreach(string item in Directory.GetFileSystemEntries(stage)){
                string dest=Path.Combine(root,Path.GetFileName(item));
                Files.CleanPath(item);Files.CleanPath(dest);
                if(Directory.Exists(item))Directory.Move(item,dest);
                else File.Move(item,dest);
            }
            Directory.Delete(stage,false);
        }
        return id;
    }
#endif
}
