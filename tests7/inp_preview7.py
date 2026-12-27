"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='figures-',suffix='.local',dir=HERE))
example=(APP/'examples/Brookside.inp').read_text('utf8')
lib = Path(webview.__file__).parent / 'lib'
for dll in ('System.Windows.Forms', 'System.Drawing', *[str(lib / ('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms')]):
    clr.AddReference(dll)
from System.Drawing import Size
from System.Threading import Thread, ThreadStart, ApartmentState
from System.Windows.Forms import Form, DockStyle, Application, Timer
from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties

def ui(name):
    return (APP/'ui'/name).read_text('utf8')

html = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'"><style>"""
html += ui('main.css') + ui('inp.css') + ui('editor7.css')+ui('arch7.css')+ui('channel7.css')+ui('advanced7.css')+ui('figures7.css') + '</style></head><body><dialog id="dialog"></dialog><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','arch7.js','channel7.js','opt7.js','editor7.js','advanced7.js','figures7.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""
let lang='zh',source=original+'\n[CURVES]\nSh SHAPE 0 0 0.5 1 1 0\n',model=Inp.parse(source),page='model',running=false,n=0,calls=[]
const ok=(x,hint='')=>{if(!x)throw Error(n+' '+hint+' '+q('#f7preview section')?.textContent);n++},q=s=>document.querySelector(s)
async function api(m,a){
 ok(m==='print7'&&a.op==='preview','safe preview only')
 calls.push({...a})
 return {page:1,total:1,width:842,height:594,image:[8,8,800,362],lines:[],dpi:300,size:8}
}
const wait=async fn=>{for(let i=0;i<200;i++){if(fn())return;await new Promise(r=>setTimeout(r,10))}ok(false,'wait timeout')}
const click=s=>{ok(q(s),s);q(s).click()}
async function run(){
 for(lang of ['zh','en'])for(const [s,id] of [['CURVES','Sh'],['TIMESERIES','Storm']]){
  const before=source
  Flow7Editor.open(s,id)
  click('#fe7 [data-act=zoom]');click('.fe-zoom [data-act=return]')
  await wait(()=>!q('.fe-zoom'))
  click('#fe7 [data-act=figure]')
  await wait(()=>q('#f7paper svg image'))
  ok(q('#f7preview header').textContent.includes(id))
  ok(q('#f7preview [data-printer]')&&q('#f7preview [data-image]')&&q('#f7preview [data-text]'))
  ok(calls.at(-1).kind==='chart'&&calls.at(-1).width>=3000)
  const mode=q('#f7preview [data-mode]');mode.value='rpt';mode.dispatchEvent(new Event('change',{bubbles:true}))
  await wait(()=>calls.at(-1).kind==='rpt')
  const last=calls.at(-1)
  ok(last.text.includes(id==='Sh'?'0.5':'08:10'),last.text.slice(0,150))
  ok(q('#f7preview [data-c2]').value===(id==='Sh'?'2':'3'))
  click('#f7preview [data-close]');await wait(()=>!q('#f7preview'))
  ok(q('#fe7[open]')&&source===before)
  click('#fe7 [data-act=close]');await wait(()=>!q('#fe7'))
 }
 return {checks:n,preview:calls.length}
}
run().then(x=>window.out=x).catch(e=>window.out={error:e.message,trace:e.stack})
</script></body></html>"""
results = []
def run():
    try:
        os.environ['WEBVIEW2_USER_DATA_FOLDER'] = str(wd)
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"'
        os.environ['PATH'] = str(lib/'runtimes/win-x64/native')+os.pathsep+os.environ['PATH']
        form = Form()
        form.ShowInTaskbar=False
        form.Opacity=0.0
        form.ClientSize=Size(840,617) if '--small' in sys.argv else Size(1280,785)
        view=WebView2()
        view.Dock=DockStyle.Fill
        conf=CoreWebView2CreationProperties()
        conf.UserDataFolder=str(wd)
        view.CreationProperties=conf
        form.Controls.Add(view)
        state=[None,0]
        timer=Timer()
        timer.Interval=120
        def start(sender,args):
            state[0]=view.EnsureCoreWebView2Async(None)
        def done(obj):
            results.append(obj)
            timer.Stop()
            form.Close()
        def tick(sender,event):
            try:
                job,n=state
                if not job or not job.IsCompleted:return
                if job.IsFaulted:raise Exception(str(job.Exception))
                if n==0:
                    view.NavigateToString(html)
                elif n>100:
                    return done({'error':'timeout'})
                else:
                    result=json.loads(job.Result)
                    if result:return done(result)
                state[:]=[view.ExecuteScriptAsync('window.out || null'),n+1]
            except Exception:return done({'error':traceback.format_exc()})
        form.Shown+=start
        timer.Tick+=tick
        timer.Start()
        Application.Run(form)
        view.Dispose()
        form.Dispose()
    except Exception:results.append({'error':traceback.format_exc()})
thread=Thread(ThreadStart(run))
thread.SetApartmentState(ApartmentState.STA)
thread.Start()
thread.Join(30000)
print(json.dumps(results))
if not results or results[0].get('error'):sys.exit(1)
