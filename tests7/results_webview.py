"""Hidden, offline Windows test host for isolated Flowline result views."""
import os,sys,traceback,json
from pathlib import Path
import clr,webview
lib=Path(webview.__file__).parent/'lib'
for dll in ('System.Windows.Forms','System.Drawing',*(str(lib/('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms'))):
    clr.AddReference(dll)
from System.Drawing import Size
from System.Threading import Thread,ThreadStart,ApartmentState
from System.Windows.Forms import Form,DockStyle,Application,Timer
from Microsoft.Web.WebView2.WinForms import WebView2,CoreWebView2CreationProperties
from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
from System.IO import MemoryStream
os.environ['PATH']=str(lib/'runtimes/win-x64/native')+os.pathsep+os.environ['PATH']

def execute(script,args,folder,service=None):
    report=[]
    def test():
        try:
            form=Form()
            form.Opacity=0.0
            form.ShowInTaskbar=False
            form.ClientSize=Size(args.width,780 if args.width>1100 else 650)
            view=WebView2()
            view.Dock=DockStyle.Fill
            p=CoreWebView2CreationProperties()
            p.UserDataFolder=str(folder/'wv')
            view.CreationProperties=p
            form.Controls.Add(view)
            timer=Timer();timer.Interval=100
            task=None;step='create';count=0;target=None;buf=None
            def run(sender,event):
                nonlocal task
                task=view.EnsureCoreWebView2Async(None)
            def stop(info):
                report.append(info);timer.Stop();form.Close()
            def poll(sender,event):
                nonlocal step,count,task,target,buf
                try:
                    count+=1
                    if count>460: return stop({'error':'timeout','step':step})
                    if task is None or not task.IsCompleted:return
                    if task.IsFaulted:raise RuntimeError(str(task.Exception))
                    if step=='create':
                        if service:
                            def receiver(sender,args):
                                try:
                                    msg=json.loads(args.TryGetWebMessageAsString())
                                    data=service(msg)
                                except Exception as ex:
                                    data={'error':str(ex)}
                                sender.PostWebMessageAsJson(json.dumps(data,ensure_ascii=False))
                            view.CoreWebView2.WebMessageReceived+=receiver
                        view.NavigateToString(script);step='wait';return
                    if step=='wait':
                        task=view.ExecuteScriptAsync("typeof window.execute==='function'");step='ready';return
                    if step=='ready':
                        if json.loads(task.Result)!=True:step='wait';return
                        task=view.ExecuteScriptAsync('window.execute('+json.dumps(args.preview)+')');step='poll';return
                    if step=='result':
                        res=json.loads(task.Result)
                        if res.get('finished'): return stop(res['finished'])
                        if res.get('pending'):
                            name=res['pending']
                            assert name.isascii() and name.replace('-','').isalnum()
                            target=folder/(name+'.png');buf=MemoryStream()
                            task=view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,buf)
                            step='capture';return
                    if step=='capture':
                        target.write_bytes(bytes(buf.ToArray()))
                        task=view.ExecuteScriptAsync('window.advance()');step='poll';return
                    task=view.ExecuteScriptAsync('({finished:window.finished,pending:window.pending})')
                    step='result'
                except Exception:stop({'error':traceback.format_exc()})
            form.Shown+=run;timer.Tick+=poll;timer.Start()
            Application.Run(form)
            view.Dispose();form.Dispose()
        except Exception:report.append({'error':traceback.format_exc()})
    thread=Thread(ThreadStart(test))
    thread.SetApartmentState(ApartmentState.STA)
    thread.Start();thread.Join(52000)
    (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(report,ensure_ascii=False))
    if not report or 'error' in report[-1]:sys.exit(1)
