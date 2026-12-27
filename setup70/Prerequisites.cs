#if !REMOVE
// x64 .NET Framework 4.6.2+, C# 5. Dependencies: Files.En, Requirements, Vc10Runtime.
// Interactive setup only. This code never invokes an installer or requests elevation.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32.SafeHandles;

internal sealed class Prerequisites : Form {
    // The two optional dependencies are checked again on each explicit retry.
    // Check OS, architecture, WOW64 and .NET separately before this dialog.
    internal static bool Ensure() {
        bool vc=Vc10Runtime.Present(), web=Requirements.WebAvailable();
        if(vc && web) return true;
        using(var ui=new Prerequisites(vc,web))
            return ui.ShowDialog()==DialogResult.OK;
    }

    static readonly Color Ink=Color.FromArgb(23,47,61), Teal=Color.FromArgb(8,116,110),
        Grey=Color.FromArgb(70,94,107), Edge=Color.FromArgb(184,207,211),
        Mist=Color.FromArgb(242,247,248), Amber=Color.FromArgb(157,70,18);
    readonly Label title,lead,note,vcState,webState,vcHelp,webHelp;
    readonly LinkLabel vcUrl,webUrl;
    readonly Button language,vcCopy,webCopy,download,webOpen,retry,cancel;
    readonly ToolTip tips=new ToolTip();
    readonly Font headFont=new Font("Microsoft YaHei UI",16F,FontStyle.Bold);
    readonly Font bodyFont=new Font("Microsoft YaHei UI",9.5F);
    readonly Font boldFont=new Font("Segoe UI",12F,FontStyle.Bold);
    readonly Font urlFont=new Font("Segoe UI",8.25F);
    readonly Font smallFont=new Font("Microsoft YaHei UI",9F);
    bool readyVC,readyWeb,working;
    Vc10Download job;
    string zhNote,enNote;
    static string T(string zh,string en){return Files.En?en:zh;}
    static TControl Add<TControl>(Control parent,TControl child,int x,int y,int width,int height) where TControl:Control {
        child.SetBounds(x,y,width,height); parent.Controls.Add(child); return child;
    }
    Label Caption(Control box,int x,int y,int w,int h,Font font,Color color) {
        return Add(box,new Label{Font=font,ForeColor=color,UseMnemonic=false,TextAlign=ContentAlignment.MiddleLeft},x,y,w,h);
    }
    Button ButtonAt(Control box,int x,int y,int w,int h,bool primary) {
        var button=Add(box,new Button{FlatStyle=FlatStyle.Flat,UseVisualStyleBackColor=false,
            BackColor=primary?Teal:Color.White,ForeColor=primary?Color.White:Ink,Cursor=Cursors.Hand},x,y,w,h);
        button.FlatAppearance.BorderColor=primary?Teal:Edge;
        return button;
    }
    Panel Card(int y,string product,out Label state,out Label help,out LinkLabel url,string page) {
        Panel card=Add(this,new Panel{BackColor=Mist},26,y,636,122);
        Caption(card,17,9,475,30,boldFont,Ink).Text=product;
        state=Caption(card,495,10,123,28,smallFont,Amber);
        state.TextAlign=ContentAlignment.MiddleRight;
        help=Caption(card,17,39,603,25,bodyFont,Grey);
        url=Add(card,new LinkLabel{Text=page,Font=urlFont,LinkColor=Teal,ActiveLinkColor=Ink,
            TextAlign=ContentAlignment.MiddleLeft,LinkBehavior=LinkBehavior.HoverUnderline},17,69,386,43);
        url.LinkClicked+=delegate { OpenPage(page); };
        return card;
    }
    internal Prerequisites(bool vc,bool web) {
        SuspendLayout();
        Font=bodyFont; BackColor=Color.White; ForeColor=Ink;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AutoScaleDimensions=new SizeF(96,96); AutoScaleMode=AutoScaleMode.Dpi;
        AutoScroll=true; FormBorderStyle=FormBorderStyle.FixedSingle;
        MaximizeBox=false; StartPosition=FormStartPosition.CenterScreen;
        ClientSize=new Size(688,536);
        Panel band=Add(this,new Panel{BackColor=Ink},0,0,688,54);
        Caption(band,26,8,495,37,boldFont,Color.White).Text="◒    FLOWLINE     /    SETUP";
        language=ButtonAt(band,552,10,110,34,false);
        language.BackColor=Ink; language.ForeColor=Color.White;
        language.FlatAppearance.BorderColor=Color.FromArgb(92,117,130);
        language.Click+=delegate {Files.En=!Files.En;Render();};
        title=Caption(this,23,65,642,40,headFont,Ink);
        lead=Caption(this,26,106,636,46,bodyFont,Grey);
        Panel first=Card(164,"Microsoft Visual C++ 2010 SP1  ·  x86",out vcState,out vcHelp,out vcUrl,Vc10Runtime.InfoUrl);
        Panel second=Card(296,"Microsoft Edge WebView2 Runtime  ·  x64",out webState,out webHelp,out webUrl,Requirements.WebUrl);
        vcCopy=ButtonAt(first,407,73,80,36,false);
        download=ButtonAt(first,495,73,123,36,false);
        webCopy=ButtonAt(second,407,73,80,36,false);
        webOpen=ButtonAt(second,495,73,123,36,false);
        tips.SetToolTip(download,Vc10Runtime.X86Url+"\r\nSHA-256  "+Vc10Download.Hash);
        note=Caption(this,26,425,636,48,smallFont,Grey);
        cancel=ButtonAt(this,333,478,116,40,false);
        retry=ButtonAt(this,459,478,203,40,true);
        vcCopy.Click+=delegate {CopyPage(Vc10Runtime.InfoUrl);};
        webCopy.Click+=delegate {CopyPage(Requirements.WebUrl);};
        webOpen.Click+=delegate {OpenPage(Requirements.WebUrl);};
        download.Click+=delegate {PickFile();};
        retry.Click+=delegate {
            if(!working && Recheck(Vc10Runtime.Present(),Requirements.WebAvailable()))
                DialogResult=DialogResult.OK;
        };
        cancel.Click+=delegate { if(working)Stop(); else DialogResult=DialogResult.Cancel; };
        AcceptButton=retry;
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            if(working) { e.Cancel=true; Stop(); }
        };
        readyVC=vc;readyWeb=web;Render();ResumeLayout(true);
    }
    protected override void OnShown(EventArgs e) {
        base.OnShown(e);
        Rectangle area=Screen.FromControl(this).WorkingArea;
        if(Height>area.Height || Width>area.Width) {
            Size=new Size(Math.Min(Width,area.Width),Math.Min(Height,area.Height));
            CenterToScreen();
        }
    }
    protected override bool ProcessCmdKey(ref Message msg,Keys key) {
        if(key==Keys.Escape) {cancel.PerformClick();return true;}
        return base.ProcessCmdKey(ref msg,key);
    }
    protected override void Dispose(bool disposing) {
        base.Dispose(disposing);
        if(disposing) {
            tips.Dispose();headFont.Dispose();bodyFont.Dispose();
            boldFont.Dispose();urlFont.Dispose();smallFont.Dispose();
        }
    }
    void Report(string zh,string en,bool error) {
        zhNote=zh;enNote=en;
        note.ForeColor=error?Amber:Teal;
        note.Text=T(zh,en);
    }
    void Render() {
        Text=T("Flowline 7.0 安装准备","Flowline 7.0 setup");
        language.Text=Files.En?"简体中文":"English";
        title.Text=T("请先补齐运行组件","Install the missing components");
        lead.Text=T("请自行安装或修复缺少的微软组件，然后回到本窗口重新检测。\r\n安装系统组件可能需要管理员协助。",
          "Get any missing components from Microsoft. Install or repair them yourself, then return here and check again. You may need an administrator’s help.");
        vcHelp.Text=readyVC?T("已找到适用于 32 位 SWMM 求解器的可信运行库。",
            "A trusted x86 runtime is available for the SWMM solver."):
            T("32 位 SWMM 求解器需要 x86 版。可下载 vcredist_x86.exe（8.58 MiB）。",
            "The 32-bit SWMM solver needs x86, even on 64-bit Windows. File size 8.58 MiB.");
        webHelp.Text=readyWeb?T("已检测到显示工作区所需的 WebView2 运行时。",
            "The WebView2 runtime for the workspace is available."):
            T("工作区需要 WebView2 105 或更高版本。请安装或更新微软 x64 独立版。",
            "Requires WebView2 105+. Install or update the x64 Evergreen Standalone Runtime.");
        vcState.ForeColor=readyVC?Teal:Amber; webState.ForeColor=readyWeb?Teal:Amber;
        vcState.Text=readyVC?T("已就绪","Ready"):T("需要安装","Action needed");
        webState.Text=readyWeb?T("已就绪","Ready"):T("需要安装","Action needed");
        vcCopy.Text=webCopy.Text=T("复制网址","Copy URL");
        download.Text=readyVC?T("无需操作","No action"):T("下载 x86…","Save x86 file…");
        webOpen.Text=readyWeb?T("无需操作","No action"):T("打开微软网页","Open website");
        retry.Text=T("重新检测并继续","Check again && continue");
        cancel.Text=working?T("停止下载","Stop"):T("取消安装","Cancel");
        download.Enabled=!working && !readyVC;
        webOpen.Enabled=!working && !readyWeb;
        vcUrl.Enabled=vcCopy.Enabled=webUrl.Enabled=webCopy.Enabled=language.Enabled=retry.Enabled=!working;
        if(zhNote==null) {
            note.Text=T("打开网页或下载时才会联网。保存 x86 文件前会核验微软签名和 SHA-256。请自行运行安装文件。",
                "Setup goes online when you open a page or download the x86 file. It checks the Microsoft signature and SHA-256 before saving. You decide when to run it.");
        } else note.Text=T(zhNote,enNote);
    }
    internal bool Recheck(bool vc,bool web) {
        readyVC=vc;readyWeb=web;Render();
        if(vc && web)return true;
        Report("仍有组件未就绪。请检查上方状态，安装或修复后再试。",
          "Some components still need attention. Check their status above, install or repair them and retry.",true);
        return false;
    }
    internal static bool PageAllowed(string page) {
        return page=="https://www.microsoft.com/en-us/download/details.aspx?id=26999" ||
               page=="https://developer.microsoft.com/microsoft-edge/webview2/#download";
    }
    void CopyPage(string page) {
        if(!PageAllowed(page) || working)return;
        try {Clipboard.SetText(page);Report("已复制微软网页地址。","Microsoft page address copied.",false);}
        catch(Exception) {Report("剪贴板不可用。可点击网页地址打开。","Clipboard unavailable. Click the link to open it.",true);}
    }
    void OpenPage(string page) {
        if(!PageAllowed(page) || working)return;
        try {Process.Start(new ProcessStartInfo(page){UseShellExecute=true});}
        catch(Exception) {Report("无法打开浏览器。请复制网址后手动访问。","Could not open your browser. Copy the URL instead.",true);}
    }
    void PickFile() {
        if(working || readyVC)return;
        string path;
        using(var dlg=new SaveFileDialog{Title=T("选择新文件，下载后请自行安装","Choose a new file to install manually"),
                Filter="Microsoft Visual C++ 2010 SP1 x86 (*.exe)|*.exe",DefaultExt="exe",
                AddExtension=true,CheckPathExists=true,OverwritePrompt=false,RestoreDirectory=true,
                FileName="vcredist_x86.exe",DereferenceLinks=false}) {
            if(dlg.ShowDialog(this)!=DialogResult.OK)return;
            path=dlg.FileName;
        }
        if(!Vc10Download.NewLocalFile(path)) {
            Report("请选择本机 NTFS 文件夹下未使用的 .exe 文件名。已有文件不会被覆盖。",
                "Choose a new .exe name in a local NTFS folder. Existing files will not be overwritten.",true);
            return;
        }
        job=new Vc10Download();
        working=true;Render();
        Report("正在从 download.microsoft.com 下载…","Downloading from download.microsoft.com…",false);
        var thread=new Thread(new ThreadStart(delegate {
            string result=job.Fetch(path,delegate(int percent) {
                BeginInvoke(new Action(delegate {
                    if(job!=null && !job.Stopped)
                        Report("正在从微软下载并校验  "+percent+"%","Downloading from Microsoft and verifying  "+percent+"%",false);
                }));
            });
            BeginInvoke(new Action(delegate {
                working=false;job=null;cancel.Enabled=true;Render();
                if(result=="ok") {
                    Report("文件已经核验并保存。请手动运行，完成安装后重新检测。","Verified and saved. Run the file yourself, then check again.",false);
                    MessageBox.Show(this,T("已验证微软签名和 SHA-256。请手动运行下列文件，完成后回到本窗口。",
                        "Microsoft signature and SHA-256 verified. Run this file yourself, then return here.")+"\r\n\r\n"+path,
                        Text,MessageBoxButtons.OK,MessageBoxIcon.Information);
                } else if(result=="stop") Report("已停止下载。","Download stopped.",false);
                else if(result=="network") Report("未能从微软下载。可在可联网的电脑打开上方网址获取 x86 版。",
                    "Could not download from Microsoft. Use the link above on an online PC to get the x86 file.",true);
                else if(result=="verify") Report("文件或签名未通过校验。未生成安装程序。请向管理员核实。",
                    "File or signature verification failed. No installer was saved. Check with an administrator.",true);
                else Report("未能保存文件。请选择可写的本机 NTFS 文件夹和未使用的文件名。",
                    "Could not save. Choose a writable local NTFS folder and a new file name.",true);
            }));
        }));
        thread.IsBackground=true;
        try {thread.Start();}
        catch(Exception) {
            working=false;job=null;Render();
            Report("无法开始下载。请使用上方网址。","Could not start the download. Use the link above.",true);
        }
    }
    void Stop() {
        if(job==null)return;
        cancel.Enabled=false;
        Report("正在停止，请稍候…","Stopping, please wait…",false);
        job.Stop();
    }
}

// Fixed Microsoft URL only. No redirection, default credentials, certificate
// bypass, execution, elevation, registry writes or overwrite of existing files.
internal sealed class Vc10Download {
    internal const int Bytes=8993744;
    internal const string Hash="99dce3c841cc6028560830f7866c9ce2928c98cf3256892ef8e6cf755147b0d8";
    volatile bool stopped;
    volatile HttpWebRequest request;
    internal bool Stopped {get{return stopped;}}
    internal void Stop() {
        stopped=true;
        var q=request;
        if(q!=null)try{q.Abort();}catch(Exception){}
    }
    internal static bool NewLocalFile(string path) {
        try {
            if(String.IsNullOrEmpty(path) || path.Length>225 || !Regex.IsMatch(path,@"^[A-Za-z]:\\") ||
                path.IndexOf(':',2)>=0 || !String.Equals(Path.GetFullPath(path),path,StringComparison.OrdinalIgnoreCase) ||
                !path.EndsWith(".exe",StringComparison.OrdinalIgnoreCase))return false;
            string name=Path.GetFileName(path);
            if(name.Length<=4 || name!=name.Trim() || name.IndexOfAny(Path.GetInvalidFileNameChars())>=0 ||
               Regex.IsMatch(name.Split('.')[0].Trim(),@"^(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]|CONIN\$|CONOUT\$)$",
                RegexOptions.IgnoreCase|RegexOptions.CultureInvariant))return false;
            var drive=new DriveInfo(Path.GetPathRoot(path));
            if((drive.DriveType!=DriveType.Fixed && drive.DriveType!=DriveType.Removable) ||
               !String.Equals(drive.DriveFormat,"NTFS",StringComparison.OrdinalIgnoreCase))return false;
            for(DirectoryInfo d=new DirectoryInfo(Path.GetDirectoryName(path));d!=null;d=d.Parent)
                if(!d.Exists || (d.Attributes&FileAttributes.ReparsePoint)!=0)return false;
            return !File.Exists(path) && !Directory.Exists(path);
        }catch(Exception){return false;}
    }
    internal static HttpWebRequest OfficialRequest() {
        if(!String.Equals(Vc10Runtime.X86Url,
                "https://download.microsoft.com/download/1/6/5/165255e7-1014-4d0a-b094-b6a430a6bffc/vcredist_x86.exe",
                StringComparison.OrdinalIgnoreCase))throw new InvalidDataException();
        var req=(HttpWebRequest)WebRequest.Create(Vc10Runtime.X86Url);
        req.AllowAutoRedirect=false;
        req.UseDefaultCredentials=false;req.PreAuthenticate=false;
        req.KeepAlive=false;req.Timeout=25000;req.ReadWriteTimeout=20000;
        req.AutomaticDecompression=DecompressionMethods.None;
        return req;
    }
    internal string Fetch(string path,Action<int> progress) {
        if(stopped)return "stop";
        if(!NewLocalFile(path))return "save";
        byte[] data;
        try {
            // .NET Framework 4.x compiler defaults may exclude TLS 1.2.
            // Only this process is affected. Restore even on cancellation.
            var previous=ServicePointManager.SecurityProtocol;
            try {
                ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
                request=OfficialRequest();
                if(stopped)return "stop";
                using(var r=(HttpWebResponse)request.GetResponse()) {
                    if(r.StatusCode!=HttpStatusCode.OK || r.ResponseUri!=request.RequestUri ||
                       (r.ContentLength>=0 && r.ContentLength!=Bytes))return "verify";
                    using(var stream=r.GetResponseStream())data=ReadExact(stream,progress);
                }
            } finally {
                request=null;
                ServicePointManager.SecurityProtocol=previous;
            }
        } catch(InvalidDataException){return stopped?"stop":"verify";}
          catch(Exception){return stopped?"stop":"network";}
        if(stopped)return "stop";
        return Store(path,data);
    }
    internal byte[] ReadExact(Stream input,Action<int> progress) {
        byte[] data=new byte[Bytes];
        int used=0,last=0;
        while(used<Bytes) {
            if(stopped)throw new OperationCanceledException();
            int n=input.Read(data,used,Math.Min(Bytes-used,65536));
            if(n<=0)throw new InvalidDataException();
            used+=n;
            int pct=used*100/Bytes;
            if(pct>=last+4 || pct==100) {progress(pct);last=pct;}
        }
        if(input.ReadByte()!=-1)throw new InvalidDataException();
        return data;
    }
    internal static bool Matches(Stream data) {
        if(data.Length!=Bytes)return false;
        data.Position=0;
        using(var sha=SHA256.Create())return String.Equals(
            BitConverter.ToString(sha.ComputeHash(data)).Replace("-",""),Hash,StringComparison.OrdinalIgnoreCase);
    }
    internal static bool Trusted(string path) {
        try {
            using(var f=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read)) {
                if(!Matches(f) || Vc10Runtime.Trust(path)!=0 ||
                    !String.Equals(Vc10Runtime.Signer(path),"Microsoft Corporation",StringComparison.OrdinalIgnoreCase))return false;
                var info=FileVersionInfo.GetVersionInfo(path);
                return String.Equals(info.OriginalFilename,"vcredist_x86.exe",StringComparison.OrdinalIgnoreCase) &&
                    Vc10Runtime.VersionOf(info)==new Version(10,0,40219,325);
            }
        }catch(Exception){return false;}
    }
    internal string Store(string path,byte[] data) {
        try {
            if(stopped)return "stop";
            if(!NewLocalFile(path))return "save";
            using(var memory=new MemoryStream(data,false))if(!Matches(memory))return "verify";
            if(stopped)return "stop";
            // The non-executable, new staging file lives on the destination
            // volume. Any failed verification leaves no .exe and never removes
            // or overwrites a user file. Rename is atomic with no replacement.
            string temp=Path.Combine(Path.GetDirectoryName(path),"Flowline-"+Guid.NewGuid().ToString("N").Substring(0,14)+".pending");
            using(var f=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                f.Write(data,0,data.Length);f.Flush(true);
            }
            if(!Trusted(temp))return "verify";
            if(stopped)return "stop";
            return Publish(temp,path);
        } catch(Exception){return "save";}
    }
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,ExactSpelling=true,SetLastError=true)]
    static extern SafeFileHandle CreateFileW(string name,uint access,uint share,IntPtr security,uint disposition,uint flags,IntPtr template);
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("kernel32.dll",ExactSpelling=true,SetLastError=true)]
    static extern bool SetFileInformationByHandle(SafeFileHandle handle,int kind,byte[] value,uint bytes);
    internal static bool Rename(SafeFileHandle handle,string path) {
        // x64 FILE_RENAME_INFO. Zero flags means ReplaceIfExists = FALSE.
        if(IntPtr.Size!=8)return false;
        byte[] name=Encoding.Unicode.GetBytes(path), info=new byte[24+2*path.Length];
        Buffer.BlockCopy(BitConverter.GetBytes(name.Length),0,info,16,4);
        Buffer.BlockCopy(name,0,info,20,name.Length);
        return SetFileInformationByHandle(handle,3,info,(uint)info.Length);
    }
    string Publish(string temp,string path) {
        if(!NewLocalFile(path))return "save";
        // Pin the verified bytes by handle until rename. GENERIC_READ | DELETE
        // grants the rename right. FILE_FLAG_OPEN_REPARSE_POINT rejects a swap
        // to a link by preventing its target from being read as the payload.
        using(var handle=CreateFileW(temp,0x80010000,1,IntPtr.Zero,3,0x00200000,IntPtr.Zero)) {
            if(handle.IsInvalid)return "save";
            using(var stream=new FileStream(handle,FileAccess.Read)) {
                if(!Matches(stream))return "verify";
                if(stopped)return "stop";
                // Preserve Mark of the Web on the final executable.
                using(var ads=CreateFileW(temp+":Zone.Identifier",0x40000000,4,IntPtr.Zero,1,0x80,IntPtr.Zero)) {
                    if(ads.IsInvalid)return "save";
                    using(var zone=new FileStream(ads,FileAccess.Write)) {
                        byte[] mark=Encoding.ASCII.GetBytes("[ZoneTransfer]\r\nZoneId=3\r\nHostUrl="+Vc10Runtime.X86Url+"\r\n");
                        zone.Write(mark,0,mark.Length);zone.Flush(true);
                    }
                }
                if(stopped)return "stop";
                return Rename(handle,path)?"ok":"save";
            }
        }
    }
}
#endif
