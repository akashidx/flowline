using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Collections.Generic;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;
using System.Drawing;
using System.Diagnostics;
using Microsoft.Win32;

[assembly: AssemblyTitle("Flowline 7.0")]
[assembly: AssemblyDescription("Flowline 7.0 · Offline setup and maintenance")]
[assembly: AssemblyProduct("Flowline 7.0")]
[assembly: AssemblyVersion(Build.Version4)]
[assembly: AssemblyFileVersion(Build.Version4)]

internal class Entry {
    internal string Path, Hash;
    internal long Length;
}

internal static class Files {
    internal static readonly StringComparer CI=StringComparer.OrdinalIgnoreCase;
    internal static readonly string Home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Flowline-7.0");
    internal const string Uninstall=@"Software\Microsoft\Windows\CurrentVersion\Uninstall";
    internal static readonly string Key=Uninstall+@"\Flowline-7.0";
    internal const string Name="Flowline 7.0";
    internal static readonly string Exe="Flowline/Flowline.exe";
#if REMOVE
    internal static readonly string MaintenanceId=Hash(Application.ExecutablePath).Substring(0,16);
#else
    internal static readonly string MaintenanceId=Setup.HelperHash.Substring(0,16);
#endif
    internal static readonly string Helper=Path.Combine(Home,"Maintenance","Remove-"+MaintenanceId+".exe");
    internal static readonly string DefaultLocation=Path.Combine(Home,"Desktop");
    internal static readonly string[] LinkTitles={Name,Name,Name+" - Uninstall"};
    internal static bool En=false;
    internal static string T(string zh,string en) { return En?en:zh; }
    internal static Stream Resource(string name) {
        var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("Flowline."+name);
        if(s==null) throw new InvalidDataException(name);
        return s;
    }
    internal static string Hash(Stream input) {
        using(var h=SHA256.Create()) return BitConverter.ToString(h.ComputeHash(input)).Replace("-","").ToLowerInvariant();
    }
    internal static string Hash(string path) {
        using(var fs=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read)) return Hash(fs);
    }
    internal static void Guard(bool good,string msg) { if(!good) throw new InvalidDataException(msg); }
    internal static void CleanPath(string path) {
        var p=Path.GetFullPath(path);
        while(!String.IsNullOrEmpty(p)) {
            try {
                Guard((File.GetAttributes(p)&FileAttributes.ReparsePoint)==0,"Link / junction: "+p);
            }
            catch(FileNotFoundException) {}
            catch(DirectoryNotFoundException) {}
            p=Path.GetDirectoryName(p);
        }
    }
    internal static bool SafeName(string name) {
        if(String.IsNullOrEmpty(name)||name.Length>220||name.Contains("\\")||name.Contains(":"))return false;
        foreach(string part in name.Split('/')) {
            if(part.Length==0||part!=part.Trim()||part.EndsWith(".")||part.IndexOfAny(Path.GetInvalidFileNameChars())>=0)return false;
            string stem=part.Split('.')[0].TrimEnd().ToUpperInvariant();
            if(stem=="CON"||stem=="PRN"||stem=="AUX"||stem=="NUL"||stem=="CONIN$"||stem=="CONOUT$"||
                (stem.Length==4&&(stem.StartsWith("COM")||stem.StartsWith("LPT"))&&"0123456789¹²³".Contains(stem[3])))return false;
        }
        return true;
    }
    internal static string Inside(string root,string path) {
        Guard(SafeName(path),"Unsafe name: "+path);
        string parent=Path.GetFullPath(root).TrimEnd('\\')+"\\";
        string full=Path.GetFullPath(Path.Combine(parent,path.Replace('/','\\')));
        Guard(full.StartsWith(parent,StringComparison.OrdinalIgnoreCase)&&full.Length<248,
              T("安装路径过长，请选择较短的目录。","Choose a shorter installation path.")+" "+path);
        return full;
    }
    internal static Dictionary<string,Entry> Index() {
        var index=new Dictionary<string,Entry>(CI);
        using(var raw=Resource("Index")) {
            Guard(Hash(raw)==Build.IndexHash,"Index SHA-256");
            raw.Position=0;
            using(var reader=new StreamReader(raw,new UTF8Encoding(false,true))) {
                string line;
                while((line=reader.ReadLine())!=null){
                    var v=line.Split('\t');
                    Guard(v.Length==3 && SafeName(v[2]) && v[0].Length==64,"Invalid file list");
                    var ent=new Entry{Path=v[2],Hash=v[0],Length=Int64.Parse(v[1])};
                    Guard(ent.Length>=0 && ent.Length<=2147483648L,"Bad length");
                    index.Add(ent.Path,ent);
                }
            }
        }
        Guard(index.Count==Build.Count && index.ContainsKey(Exe) && index.Values.Sum(x=>x.Length)==Build.Size,"Package size");
        return index;
    }
    internal static string LinkPath(int id) {
        string dir=Environment.GetFolderPath(id==0?Environment.SpecialFolder.DesktopDirectory:Environment.SpecialFolder.Programs);
        Guard(!String.IsNullOrEmpty(dir),"Windows shortcuts");
        return Path.Combine(dir,LinkTitles[id]+".lnk");
    }
    internal static bool NoEntry(string path) {
        try { File.GetAttributes(path);return false; }
        catch(FileNotFoundException){return true;}
        catch(DirectoryNotFoundException){return true;}
    }
    internal static string SizeText(long n) {return (n/1048576.0).ToString("0.0")+" MiB";}
    internal static string Root() {
        using(var key=Registry.CurrentUser.OpenSubKey(Key)) {
            Guard(key!=null && (string)key.GetValue("FlowlinePayload")==Build.Digest &&
                CI.Equals((string)key.GetValue("UninstallString"),"\""+Helper+"\""),"Flowline registration");
            string root=(string)key.GetValue("InstallLocation");
            Guard(CI.Equals(root,InstallLocation.Normalize(root)),"Flowline location");
            InstallLocation.Local(root);
            InstallLocation.VerifyIdentity(root,key);
            return root;
        }
    }
    internal static bool Unchanged(string path,Entry file) {
        CleanPath(path);
        return File.Exists(path) && new FileInfo(path).Length==file.Length && Hash(path)==file.Hash;
    }

}

#if !REMOVE
internal static class Extract {
    internal static void Payload(string root,Action<int,string> progress) {
        var index=Files.Index();
        Files.Guard(Files.NoEntry(root),"Directory exists");
        Files.CleanPath(root);
        progress(1,Files.T("正在校验完整安装包…","Verifying package…"));
        using(var raw=Files.Resource("Payload")) {
            Files.Guard(raw.Length==Build.ZipSize && Files.Hash(raw)==Build.Digest,"ZIP SHA-256");
            raw.Position=0;
            using(var zip=new ZipArchive(raw,ZipArchiveMode.Read,true)) {
                Files.Guard(zip.Entries.Count==index.Count,"File count");
                var seen=new HashSet<string>(Files.CI);
                foreach(var e in zip.Entries) {
                    string full=Files.Inside(root,e.FullName);
                    Entry ent;
                    if(!seen.Add(full)||!index.TryGetValue(e.FullName,out ent)||e.FullName!=ent.Path||e.Length!=ent.Length)
                        throw new InvalidDataException(e.FullName);
                }
                InstallLocation.CheckSpace(root);
                Directory.CreateDirectory(root);
                var buf=new byte[131072];
                long done=0;
                foreach(var e in zip.Entries) {
                    string path=Files.Inside(root,e.FullName);
                    string parent=Path.GetDirectoryName(path);
                    Files.CleanPath(path);
                    Directory.CreateDirectory(parent);
                    Files.CleanPath(parent);
                    using(var input=e.Open())
                    using(var output=new FileStream(path,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None)) {
                        int n;
                        long limit=e.Length;
                        while((n=input.Read(buf,0,buf.Length))>0) {
                            limit-=n;
                            Files.Guard(limit>=0,"File too long");
                            output.Write(buf,0,n);
                        }
                        output.Flush();
                        output.Position=0;
                        Files.Guard(limit==0 && Files.Hash(output)==index[e.FullName].Hash,"SHA-256: "+e.FullName);
                    }
                    done+=e.Length;
                    progress(8+(int)(done*82/Build.Size),e.FullName);
                }
            }
        }
        using(var resource=Files.Resource("Remove")) Files.Guard(Files.Hash(resource)==Setup.HelperHash,"Maintenance SHA-256");
    }

}
#endif

internal static class ActionPlan {
#if REMOVE
    internal static void Preview(string root) {
        Files.Guard(Files.CI.Equals(Application.ExecutablePath,Files.Helper) && Files.CI.Equals(Files.Root(),root),"Maintenance registration");
        Files.CleanPath(Files.Helper);
        using(var reg=Registry.CurrentUser.OpenSubKey(Files.Key)) {
            Files.Guard(Files.Hash(Files.Helper)==(string)reg.GetValue("HelperHash"),"Maintenance SHA-256");
        }
    }
    static bool RemoveOne(string path,string hash) {
        if(Files.NoEntry(path)) return true;
        Files.CleanPath(path);
        if(!File.Exists(path)||Files.Hash(path)!=hash)return false;
        File.Delete(path);
        return true;
    }
    internal static string Apply(string root,bool desktop,Action<int,string> update) {
        Preview(root);
        var index=Files.Index();
        int done=0,changed=0;
        // Verify access before deleting anything. Changed and additional
        // documents are deliberately left where the user saved them.
        var pending=new List<Entry>();
        var folders=new HashSet<string>(Files.CI);
        using(var reg=Registry.CurrentUser.OpenSubKey(Files.Key)) {
            if((int)reg.GetValue("CreatedFolder",0)==1)folders.Add(root);
        }
        foreach(var ent in index.Values) {
            string path=Files.Inside(root,ent.Path);
            Files.CleanPath(path);
            string parent=Path.GetDirectoryName(path);
            while(!Files.CI.Equals(parent,root)){
                folders.Add(parent);
                parent=Path.GetDirectoryName(parent);
            }
            if(!Files.NoEntry(path)) {
                if(Files.Unchanged(path,ent))
                    pending.Add(ent);
                else changed++;
            }
            update(1+(++done*38/index.Count),ent.Path);
        }
        done=0;
        foreach(var ent in pending) {
            if(!RemoveOne(Files.Inside(root,ent.Path),ent.Hash)) changed++;
            update(40+(++done*55/pending.Count),ent.Path);
        }
        Preview(root);
        string marker=Path.Combine(root,InstallLocation.Marker);
        Files.CleanPath(marker);
        File.Delete(marker);
        foreach(string folder in folders.OrderByDescending(f=>f.Length)) {
            Files.CleanPath(folder);
            if(Directory.Exists(folder) && !Directory.EnumerateFileSystemEntries(folder).Any())Directory.Delete(folder,false);
        }
        using(var reg=Registry.CurrentUser.OpenSubKey(Files.Key)) {
            for(int i=0;i<3;i++) {
                string hash=(string)reg.GetValue("Link"+i);
                if(!String.IsNullOrEmpty(hash)&&!RemoveOne(Files.LinkPath(i),hash))changed++;
            }
            Files.Guard(reg.SubKeyCount==0,"Unexpected maintenance key");
        }
        Registry.CurrentUser.DeleteSubKey(Files.Key,false);
        update(100,"");
        if(changed>0||(Directory.Exists(root)&&Directory.EnumerateFileSystemEntries(root).Any()))return Files.T("保留了更改或新增的文件。","Modified or additional files have been kept.");
        return Files.T("已移除应用和快捷方式。","The application and its shortcuts were removed.");
    }
#else
    internal static void Preview(string root) {
        Requirements.Verify();
        Files.CleanPath(Files.Home);
        using(var current=Registry.CurrentUser.OpenSubKey(Files.Key)) {
            Files.Guard(current==null,Files.T(
                "已安装 Flowline 7.0。如需更换安装位置，请先备份工程，并在 Windows 的“已安装的应用”中卸载旧版。",
                "Flowline 7.0 is installed. Back up your projects and uninstall it in Windows Installed apps before choosing a new location."));
        }

        Files.CleanPath(Files.Helper);
        Files.Guard(Files.NoEntry(Files.Helper) || Files.Hash(Files.Helper)==Setup.HelperHash,
                    Files.T("维护程序已改变，安装已停止。","Existing maintenance file differs."));
    }
    static string Shortcut(int id,string root) {
        string path=Files.LinkPath(id);
        Files.CleanPath(path);
        if(!Files.NoEntry(path)) return null;
        string target=id==2?Files.Helper:Files.Inside(root,Files.Exe);
        string staged=Path.Combine(Path.GetDirectoryName(path),"Flowline-"+Guid.NewGuid().ToString("N")+".lnk");
        Files.Guard(Files.NoEntry(staged),"Shortcut exists");
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell",true));
        dynamic link=shell.CreateShortcut(staged);
        link.TargetPath=target;
        link.WorkingDirectory=Path.GetDirectoryName(target);
        link.IconLocation=target+",0";
        link.Description=Files.LinkTitles[id];
        link.Save();
        string digest=Files.Hash(staged);
        File.Move(staged,path);
        return digest;
    }
    internal static string Apply(string root,bool desktop,Action<int,string> update) {
        Preview(root);
        string summary;
        InstallLocation.Validate(root,true,out summary);
        bool existing=Directory.Exists(root);
        string stage=InstallLocation.CreateStageName(root);
        Files.CleanPath(stage);
        Directory.CreateDirectory(Path.GetDirectoryName(root));
        Files.CleanPath(stage);
        Extract.Payload(stage,update);
        Preview(root);
        update(92,Files.T("正在登记应用…","Registering application…"));
        Directory.CreateDirectory(Path.GetDirectoryName(Files.Helper));
        if(Files.NoEntry(Files.Helper)) {
            string q=Files.Helper+"."+Guid.NewGuid().ToString("N")+".tmp";
            using(var source=Files.Resource("Remove"))
            using(var write=new FileStream(q,FileMode.CreateNew,FileAccess.Write,FileShare.None))source.CopyTo(write);
            Files.Guard(Files.Hash(q)==Setup.HelperHash,"Maintenance verification");
            File.Move(q,Files.Helper);
        }
        Files.Guard(Files.Hash(Files.Helper)==Setup.HelperHash,"Maintenance mismatch");
        string locationId=InstallLocation.Commit(root,stage,existing);
        string target=Files.Inside(root,Files.Exe);
        int missing=0;
        try {
            using(var reg=Registry.CurrentUser.CreateSubKey(Files.Key)){
                Files.Guard(reg.ValueCount==0,"Installation entry exists");
                reg.SetValue("DisplayName",Files.Name);
                reg.SetValue("DisplayVersion",Build.Version);
                reg.SetValue("DisplayIcon",target+",0");
                reg.SetValue("InstallLocation",root,RegistryValueKind.String);
                reg.SetValue("LocationId",locationId);
                reg.SetValue("CreatedFolder",existing?0:1,RegistryValueKind.DWord);
                reg.SetValue("EstimatedSize",(int)((Build.Size+1023)/1024),RegistryValueKind.DWord);
                reg.SetValue("NoModify",1);
                reg.SetValue("NoRepair",1);
                reg.SetValue("FlowlinePayload",Build.Digest);
                reg.SetValue("HelperHash",Setup.HelperHash);
                reg.SetValue("UninstallString","\""+Files.Helper+"\"");
                update(96,Files.T("正在创建快捷方式…","Creating shortcuts…"));
                for(int i=desktop?0:1;i<3;i++) {
                    try {
                        var hash=Shortcut(i,root);
                        if(hash!=null) reg.SetValue("Link"+i,hash); else missing++;
                    } catch(Exception) { missing++; }
                }
            }
        } catch {
            // A failed registration leaves a complete checked payload. Never
            // remove or replace an existing user's folders to recover.
            throw;
        }
        update(100,"");
        return missing==0?Files.T("可从开始菜单打开应用。","Open Flowline from the Start menu."):
               Files.T("已安装。部分快捷方式重名或不可写，已保留原文件。","Installed. Some shortcuts already existed or could not be written.");
    }
#endif
}

internal sealed class Installer : Form {
    Panel band=new Panel();
    Label brand=new Label(),title=new Label(),lead=new Label(),folderLabel=new Label(),info=new Label(),status=new Label();
    Button action=new Button(),cancel=new Button(),lang=new Button();
    TextBox path=new TextBox();
    CheckBox desktop=new CheckBox();
#if !REMOVE
    Button terms=new Button(),browse=new Button();
    Label disk=new Label();
    System.Windows.Forms.Timer delay=new System.Windows.Forms.Timer();
    void QueueCheck(){
        if(running||complete)return;
        delay.Stop();
        disk.Text=T("正在检查安装位置…","Checking installation folder…");
        disk.ForeColor=ink;
        action.Enabled=false;
        delay.Interval=220;
        delay.Start();
    }
    bool CheckDestination(){
        if(running||complete)return false;
        delay.Stop();
        try {
            string detail;
            root=InstallLocation.Validate(path.Text,true,out detail);
            disk.Text=detail;
            disk.ForeColor=Color.FromArgb(4,108,88);
            action.Enabled=true;
        } catch(Exception error){
            action.Enabled=false;
            disk.Text=error is InvalidDataException ? error.Message :
                error is UnauthorizedAccessException ? T("无权访问，请选择有写入权限的文件夹。","Access denied. Choose a writable folder.") :
                T("无法使用该安装位置，请检查路径和磁盘。","Cannot use this folder. Check the path and drive.");
            disk.ForeColor=Color.FromArgb(171,55,35);
        }
        delay.Interval=4000;
        delay.Start();
        return action.Enabled;
    }
    void BrowseFolder(object sender,EventArgs e){
        if(running||complete||reading)return;
        using(var dialog=new FolderBrowserDialog()){
            dialog.Description=T("选择上级文件夹。将自动添加 Flowline 7.0，返回后可修改完整路径。",
              "Choose a parent folder. Flowline 7.0 is added automatically. You can edit the path afterwards.");
            dialog.ShowNewFolderButton=true;
            try {
                string start=InstallLocation.Normalize(path.Text);
                InstallLocation.Local(start);
                while(!String.IsNullOrEmpty(start)&&!Directory.Exists(start))start=Path.GetDirectoryName(start);
                if(!String.IsNullOrEmpty(start))dialog.SelectedPath=start;
            } catch(Exception){}
            if(dialog.ShowDialog(this)==DialogResult.OK && !String.IsNullOrEmpty(dialog.SelectedPath)){
                path.Text=InstallLocation.SelectedFolder(dialog.SelectedPath);
                CheckDestination();
                path.SelectionStart=path.Text.Length;
                path.ScrollToCaret();
            }
        }
    }
    TextBox notice=new TextBox();
    bool reading;
    internal void ShowConditions(bool open){
        if(running || complete)return;
        reading=open;
        lead.Visible=folderLabel.Visible=path.Visible=info.Visible=desktop.Visible=browse.Visible=disk.Visible=!open;
        notice.Visible=open;
        Fill();
        if(open){notice.Select(0,0);notice.ScrollToCaret();notice.Focus();}
        else terms.Focus();
    }
#endif
    ProgressBar bar=new ProgressBar();
    Color teal=Color.FromArgb(8,126,120),ink=Color.FromArgb(23,47,61);
    bool running=false,complete=false;
    string root;
    static string T(string zh,string en){return Files.T(zh,en);}
    void Place(Control c,int x,int y,int w,int h) {
        c.SetBounds(x,y,w,h);
        Controls.Add(c);
    }
    void Fill(){
#if REMOVE
        Text=T("卸载 Flowline 7.0","Uninstall Flowline 7.0");
        title.Text=T("移除 Flowline 7.0","Remove Flowline 7.0");
        lead.Text=T("请先关闭 Flowline 7.0。仅移除内容未改变的安装文件与快捷方式。更改过的图纸、个人工程和小型维护工具将保留。","Close Flowline 7.0 first. Unchanged application files and shortcuts will be removed. Edited drawings, personal work and the small maintenance utility stay.");
        info.Text=T("移除前将逐项核对安装记录。","Each file is checked before removal.");
        action.Text=T("确认卸载","Uninstall");
#else
        Text=T("安装 Flowline 7.0.1","Install Flowline 7.0.1");
        title.Text=T("安装 Flowline 7.0.1","Install Flowline 7.0.1");
        browse.Text=T("浏览…","Browse…");
        lead.Text=T("输入安装路径，或浏览选择上级文件夹。请选择空文件夹或新目录。",
            "Enter a new or empty folder, or browse to choose its parent.");
        info.Text=T("仅当前用户    ·    应用 ","Current user    ·    App ")+Files.SizeText(Build.Size)+
            T("    ·    另预留 64 MiB","    ·    64 MiB reserve");
        action.Text=T("立即安装","Install");
        terms.Text=reading?T("返回安装选项","Back to options"):T("查看组件条款","Component terms");
        if(reading)title.Text=T("Windows 组件条款","Windows component terms");
        notice.Text=T(
            "本程序使用随 Python 提供的 Microsoft 可分发代码。以下约定只适用于这些组件。点击“立即安装”，表示您同意：\r\n\r\n"+
            "1. 保留 Microsoft 组件的版权、商标和专利声明。\r\n2. 不在软件名称中使用 Microsoft 商标，也不暗示其提供或认可本软件。\r\n"+
            "3. 仅为 Microsoft 操作系统、运行时技术或应用平台分发这些组件。\r\n4. 不将这些组件用于恶意、欺骗或违法的软件。\r\n"+
            "5. 再分发时，要求分发者及外部用户接受保护程度不低于 Microsoft 要求的条款。保留随附许可。\r\n\r\n"+
            "安装后的原文见 Flowline\\licenses\\Python.txt 中的 Additional Conditions。其他组件和数据遵循各自许可。不同意请取消安装。",
            "The following terms apply only to Microsoft Distributable Code included with Python. By selecting Install you agree to:\r\n\r\n"+
            "1. Preserve all Microsoft copyright, trademark and patent notices.\r\n2. Do not use Microsoft trademarks in product names or imply Microsoft origin or endorsement.\r\n"+
            "3. Distribute the code only for Microsoft operating systems, runtime technologies or application platforms.\r\n4. Do not include the code in malicious, deceptive or unlawful programs.\r\n"+
            "5. Require distributors and external end users to agree to terms at least as protective as Microsoft's requirements. Preserve the included notices.\r\n\r\n"+
            "See Additional Conditions in Flowline\\licenses\\Python.txt after installation. Other components and data have their own licenses. If you disagree, cancel setup.");
        notice.Select(0,0);
        desktop.Text=T("创建桌面快捷方式","Create a desktop shortcut");
#endif
        folderLabel.Text=T("安装位置","Installation folder");
#if !REMOVE
        CheckDestination();
#endif
        lang.Text=Files.En?"简体中文":"English";
        cancel.Text=T("取消","Cancel");
#if REMOVE
        status.Text=T("离线安装包   ·   SHA-256 文件校验","Offline package   ·   SHA-256 file verification");
#else
        status.Text=reading?
            T("向下滚动阅读全部条款。点击“立即安装”即表示同意。","Scroll to read all terms. By clicking Install, you agree to them."):
            T("点击“立即安装”即表示您同意组件条款。","By clicking Install, you agree to the component terms.");
#endif
    }
    internal Installer(string folder) {
        root=folder;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AutoScaleMode=AutoScaleMode.Dpi;
        AutoScaleDimensions=new SizeF(96f,96f);
        FormBorderStyle=FormBorderStyle.FixedSingle;
        MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;
        Font=new Font("Microsoft YaHei UI",10F);
        BackColor=Color.White;ForeColor=ink;
        ClientSize=new Size(600,428);
        Place(band,0,0,600,56);
        band.BackColor=ink;
        brand.Text="FLOWLINE     /    "+Build.Version;
        brand.Font=new Font("Segoe UI",13,FontStyle.Bold);
        brand.ForeColor=Color.White; brand.SetBounds(28,15,350,35);band.Controls.Add(brand);
        lang.SetBounds(465,11,106,34);lang.FlatStyle=FlatStyle.Flat;lang.ForeColor=Color.White;
        lang.FlatAppearance.BorderColor=Color.FromArgb(92,117,130);
        lang.Click+=delegate {Files.En=!Files.En;Fill();};
        band.Controls.Add(lang);
        Place(title,28,76,545,38);title.Font=new Font("Microsoft YaHei UI",17,FontStyle.Bold);
        Place(lead,29,121,545,66);lead.ForeColor=Color.FromArgb(76,97,110);
        folderLabel.ForeColor=teal;
#if REMOVE
        Place(folderLabel,29,189,545,23);
        Place(path,30,215,540,28);
        path.ReadOnly=true;path.BackColor=Color.FromArgb(245,248,249);
#else
        lead.Height=44;
        Place(folderLabel,29,162,545,23);
        Place(path,30,190,432,28);
        path.Name="InstallPath";path.TabIndex=0;
        Place(browse,472,185,98,34);
        browse.Name="BrowseFolder";browse.TabIndex=1;
        browse.FlatStyle=FlatStyle.Flat;browse.ForeColor=teal;
        browse.FlatAppearance.BorderColor=Color.FromArgb(98,160,151);
        browse.Click+=BrowseFolder;
        Place(disk,29,224,545,25);disk.Name="DiskSpace";
        disk.Font=new Font("Microsoft YaHei UI",9.5F,FontStyle.Bold);
        disk.AutoEllipsis=true;
        delay.Tick+=delegate{CheckDestination();};
        FormClosed+=delegate{delay.Dispose();};
        path.TextChanged+=delegate{QueueCheck();};
        path.Leave+=delegate{if(!running&&!complete)CheckDestination();};
#endif
        path.Text=root;
        path.BorderStyle=BorderStyle.FixedSingle;path.Font=new Font("Segoe UI",9.5F);
        Place(info,29,253,550,28);
        Place(desktop,30,279,540,28);desktop.Checked=true;
#if REMOVE
        desktop.Visible=false;
#else
        desktop.Width=330;desktop.TabIndex=2;
        info.Font=new Font("Microsoft YaHei UI",9F);info.ForeColor=Color.FromArgb(76,97,110);
        terms.TabIndex=3;
        action.Name="InstallNow";action.TabIndex=4;cancel.TabIndex=5;
        Place(notice,30,118,540,149);
        notice.Multiline=true;notice.ReadOnly=true;notice.ScrollBars=ScrollBars.Vertical;
        notice.BackColor=Color.FromArgb(245,248,249);notice.BorderStyle=BorderStyle.FixedSingle;
        notice.Height=149;notice.Visible=false;
        Place(terms,389,275,181,32);terms.FlatStyle=FlatStyle.Flat;
        terms.ForeColor=teal;terms.FlatAppearance.BorderColor=Color.FromArgb(176,208,201);
        terms.Click+=delegate{ShowConditions(!reading);};
#endif
        Place(bar,30,282,540,17);bar.Visible=false;
        Place(status,29,312,542,35);status.AutoEllipsis=true;status.ForeColor=Color.FromArgb(80,107,119);
        status.Font=new Font("Microsoft YaHei UI",9F);
        Place(action,416,357,154,44);action.ForeColor=Color.White;action.BackColor=teal;
        action.FlatStyle=FlatStyle.Flat;action.FlatAppearance.BorderSize=0;
        Place(cancel,285,357,116,44);cancel.FlatStyle=FlatStyle.Flat;
        cancel.FlatAppearance.BorderColor=Color.FromArgb(194,211,217);
        cancel.Click+=delegate {Close();};
        action.Click+=Start;
        FormClosing+=delegate(object sender,FormClosingEventArgs e){ if(running)e.Cancel=true;};
        Fill();
    }
    void Display(int value,string text){
        BeginInvoke(new Action(delegate{bar.Value=value;status.Text=text;}));
    }
    void Start(object sender,EventArgs e){
        if(running)return;
        if(complete) {
#if !REMOVE
            try {
                string app=Files.Inside(root,Files.Exe);
                Files.CleanPath(app);
                Files.Guard(Files.Hash(app)==Files.Index()[Files.Exe].Hash,"Flowline SHA-256");
                Process.Start(new ProcessStartInfo(app){WorkingDirectory=Path.GetDirectoryName(app),UseShellExecute=false,
                    Arguments=Files.En?"--welcome-en":""});
            } catch(Exception exc) { MessageBox.Show(this,exc.Message,Text);return; }
#endif
            Close();return;
        }
        bool desk=desktop.Checked;
#if !REMOVE
        ShowConditions(false);
        if(!CheckDestination()){path.Focus();return;}
        path.Text=root;
        delay.Stop();
        terms.Visible=false;
        browse.Enabled=false;
        path.ReadOnly=true;
        disk.Text=T("正在使用目标磁盘…","Using the selected drive…");
#endif
        running=true;desktop.Visible=false;bar.Visible=true;action.Enabled=false;cancel.Enabled=false;lang.Enabled=false;
        action.Text=T("处理中…","Working…");
        var thread=new Thread(new ThreadStart(delegate {
            string answer=null;
            Exception error=null;
            try { answer=ActionPlan.Apply(root,desk,Display); } catch(Exception exc) {error=exc;}
            BeginInvoke(new Action(delegate{
                running=false;cancel.Enabled=true;cancel.Text=T("关闭","Close");
                if(error!=null) {
                    status.Text=T("操作未完成，请查看详细信息。","Could not finish. See details.");
                    bar.Visible=false;
#if REMOVE
                    action.Visible=false;
#else
                    path.ReadOnly=false;
                    browse.Enabled=lang.Enabled=desktop.Visible=terms.Visible=true;
                    Fill();
#endif
                    MessageBox.Show(this,error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Warning);
                    return;
                }
                complete=true;action.Enabled=true;status.Text=answer;
#if REMOVE
                title.Text=T("已完成卸载","Uninstall complete");
                action.Text=T("完成","Finish");cancel.Visible=false;
#else
                title.Text=T("Flowline 7.0 已就绪","Flowline 7.0 is ready");
                disk.Text=T("已安装到所选文件夹。","Installed in your selected folder.");
                action.Text=T("打开 Flowline","Open Flowline");
#endif
            }));
        }));
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
    }
}

internal static class Program {
    [STAThread]
    static int Main(string[] args){
#if STATIC_TEST
        // Builds made by the compile check cannot perform installation or removal.
        return 64;
#else
        if(args.Length!=0)return 64;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try {
            bool first;
            using(var mutex=new Mutex(true,@"Local\Flowline70Setup_Desktop",out first)) {
                Files.Guard(first,"Flowline 7.0 安装窗口已打开。 / Setup is already open.");
#if REMOVE
                string root=Files.Root();
#else
                Files.Guard(Path.IsPathRooted(Files.Home),"无法定位当前用户的本地应用目录。 / Cannot locate the local application data folder.");
                Requirements.Verify(true);
                if(!Prerequisites.Ensure())return 2;
                string root=Files.DefaultLocation;
#endif
                ActionPlan.Preview(root);
                Application.Run(new Installer(root));
            }
            return 0;
        } catch(Exception ex) {
            MessageBox.Show(ex.Message,Files.Name,MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return 1;
        }
#endif
    }
}
