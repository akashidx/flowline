"""Offline WebView2 self-check. Native dialogs are simulated, summaries are real."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr
from combine_test import A, B, APP, HERE
from combine7 import _Table, _Merge

wd = Path(tempfile.mkdtemp(prefix='combine-view-', suffix='.local', dir=HERE))
inputs = []
for k, text in [('A', A), ('B', B)]:
    path = wd / (k + '.dat')
    path.write_text(text, 'utf8')
    inputs.append(_Table(path))
files = {k:dict(ref=k, **v.summary()) for k, v in zip('AB', inputs)}
files['A']['title'] = '<i>quoted</i> ' + ('测试' * 100)
files['summary'] = _Merge(*inputs).summary()

lib = Path(webview.__file__).parent / 'lib'
for dll in ('System.Windows.Forms', 'System.Drawing', *[str(lib / ('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms')]):
    clr.AddReference(dll)
from System.Drawing import Size
from System.Threading import Thread, ThreadStart, ApartmentState
from System.Windows.Forms import Form, DockStyle, Application, Timer
from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties

def ui(name):
    return (APP/'ui'/name).read_text('utf8')

html = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'"><style>"""
html += ui('main.css') + ui('combine7.css') + '</style></head><body><script>'
html += 'const data=' + json.dumps(files).replace('<',r'\u003c') + ';'
html += ui('combine7.js')
html += r"""
let lang='zh',cancel=false,invalid=false,saves=0,closed=0,n=0;
const ok=(v,msg)=>{if(!v)throw Error('check '+n+' '+msg);n++}
window.addEventListener('error',e=>window.out={error:e.message,at:e.lineno})
async function api(method,a){
 ok(method==='combine7',method)
 if(a.op==='open')return 'session'
 ok(a.ticket==='session','session')
 if(a.op==='pick'){
  if(invalid)throw Error('<u>Invalid</u>')
  if(cancel)return null
  return data[a.slot]
 }
 if(a.op==='close'){closed++;return true}
 ok(a.A==='A'&&a.B==='B','binding')
 if(a.op==='check')return data.summary
 if(a.op==='save'){
  ok(a.title==='河道'&&a.confirmed,'arguments')
  if(cancel)return null
  saves++
  return {path:'Export/新文件.dat'}
 }
 throw Error('unknown op')
}
const tick=()=>new Promise(resolve=>setTimeout(resolve,5))
async function run(){
 const get=s=>document.querySelector('#combine7 '+s)
 const click=async s=>{const x=get(s);ok(x&&!x.disabled,'enabled '+s);x.click();await tick()}
 const layout=()=>{
   for(const k of ['.c7-body','.c7-pair','.c7-result','footer']){
     const el=get(k);ok(el.scrollWidth<=el.clientWidth+1,'overflow '+k+' '+el.scrollWidth+' '+el.clientWidth)
   }
   const rect=get('footer').getBoundingClientRect()
   ok(rect.bottom<=innerHeight&&rect.top>10,'footer')
 }
 ok(Flow7Combine.open(),'open')
 await tick()
 ok(!Flow7Combine.open(),'duplicate')
 ok(get('[data-save]').disabled,'empty')
 layout()
 await click('[data-pick=A]')
 ok(!get('#c7-A i')&&get('#c7-A').textContent.includes('<i>quoted</i>'),'escaped')
 ok(get('[data-save]').disabled,'one')
 await click('[data-pick=B]')
 layout()
 ok(get('.c7-result').textContent.includes('West'),'shared')
 ok(get('.c7-warnings').childElementCount===4,'warnings')
 ok(get('[data-save]').disabled,'confirmation')
 await click('.c7-ack input')
 ok(!get('[data-save]').disabled,'enabled')
 get('.c7-title input').value='河道'
 cancel=true
 await click('[data-save]')
 ok(!saves,'cancel')
 cancel=false
 await click('[data-save]')
 ok(saves===1&&get('[role=status]').textContent.includes('新文件.dat'),'saved')
 invalid=true
 await click('[data-pick=A]')
 ok(get('[data-save]').disabled&&get('[role=status]').textContent==='<u>Invalid</u>'&&!get('[role=status] u'),'invalid')
 await click('[data-close]')
 await new Promise(r=>setTimeout(r,70))
 ok(closed===1&&!document.querySelector('#combine7'),'closed')
 lang='en';invalid=false
 ok(Flow7Combine.open(),'reopen')
 await tick()
 ok(get('h2').textContent==='Combine routing files','language')
 await click('[data-pick=B]');await click('[data-pick=A]')
 await click('summary')
 layout()
 ok(get('details').open,'help')
 return {checks:n,width:innerWidth,saves}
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
