"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='figproof71-',suffix='.local',dir=HERE))
sys.path.insert(0,str(APP))
from print7 import Layout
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
let lang='zh',source=original+'\n[CURVES]\nPB PUMP3 0 5\nPB 1 3\nPB 2 1\n',model=Inp.parse(source),running=false,page='model',calls=[],n=0,seq=0,clip='',graphic=0,events={},receivers={}
const ok=(x,hint='')=>{if(!x)throw Error(n+' '+hint+' '+q('#f7preview section')?.textContent);n++},q=s=>document.querySelector(s)
window.pywebview={api:{}}
chrome.webview.addEventListener('message',e=>{const {id,error,value}=e.data;error?receivers[id].reject(Error(error)):receivers[id].resolve(value);delete receivers[id]})
async function api(m,a){
 if(m==='pro7'&&a.op==='copyText'){clip=a.value;return true}
 if(m==='pro7'&&a.op==='image'&&a.clipboard&&a.png.startsWith('data:image/png;base64,')){graphic=a.png.length;return true}
 ok(m==='print7'&&['preview','save','printer'].includes(a.op),'unexpected bridge')
 const ret=await new Promise((resolve,reject)=>{let id=++seq;receivers[id]={resolve,reject};chrome.webview.postMessage({a,id})})
 calls.push({op:a.op,kind:a.kind,first:a.first,last:a.last,file:ret?.file,cancelled:ret===null})
 return ret
}
const wait=async fn=>{for(let i=0;i<360;i++){if(fn())return;await new Promise(r=>setTimeout(r,10))}ok(false,'wait timeout')}
const click=s=>{ok(q(s)&&q(s).getClientRects().length,s);q(s).click()}
async function run(){
 for(lang of ['zh','en'])for(const [s,id] of [['CURVES','PB'],['TIMESERIES','Storm']]){
  const before=source;clip='';graphic=0;calls=[]
  ok(Flow7Editor.open(s,id),id)
  click('#fe7 [data-act=zoom]');click('.fe-zoom [data-act=figure]')
  await wait(()=>q('#f7paper svg image'))
  ok(q('#f7preview header').textContent.includes(id))
  click('#f7preview [data-image]');await wait(()=>graphic);await new Promise(r=>setTimeout(r,12))
  ok(graphic>10000,'image')
  click('#f7preview [data-text]');await wait(()=>clip);await new Promise(r=>setTimeout(r,12))
  const raw=clip.split(/\r?\n/).slice(1)
  ok(raw.length===(id==='PB'?3:13),'rows '+raw.length)
  ok(id==='PB'?raw.join('/')==='0\t5/1\t3/2\t1':raw[1].includes('08:10'),'data')
  click('#f7preview [data-save]');await wait(()=>calls.at(-1)?.file)
  click('#f7preview [data-printer]');await wait(()=>calls.at(-1)?.cancelled)
  ok(calls.at(-1).op==='printer'&&calls.at(-1).first===1,'print intercepted')
  const mode=q('#f7preview [data-mode]');mode.value='rpt';mode.dispatchEvent(new Event('change',{bubbles:true}))
  await wait(()=>calls.at(-1).kind==='rpt')
  click('#f7preview [data-save]');await wait(()=>calls.at(-1)?.file)
  click('#f7preview [data-close]');await wait(()=>!q('#f7preview'))
  ok(q('.fe-zoom[open]'),'returns to plot')
  click('.fe-zoom [data-act=return]');await wait(()=>!q('.fe-zoom'))
  ok(q('#fe7[open]')&&source===before)
  click('#fe7 [data-act=close]');await wait(()=>!q('#fe7'))
  events[lang+'-'+id]={graphic,clip,calls}
 }
 return {n,events,width:innerWidth}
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
                    def receive(sender,args):
                        packet=json.loads(args.WebMessageAsJson)
                        data=packet['a']
                        try:
                            if data.get('kind') not in ('rpt','chart'):raise ValueError('Unexpected content')
                            layout=Layout(data)
                            if data['op']=='preview':value=layout.page(data['page'])
                            elif data['op']=='save':
                                raw=layout.pdf(data)
                                if not raw.startswith(b'%PDF-')or b'%%EOF' not in raw:raise ValueError('PDF')
                                out=wd/(str(packet['id'])+'-'+data['kind']+'.pdf')
                                with out.open('xb') as f:f.write(raw)
                                value={'file':out.name,'count':layout.count}
                            elif data['op']=='printer':value=None
                            else:raise ValueError('operation')
                            result={'id':packet['id'],'value':value}
                        except Exception as ex:result={'id':packet['id'],'error':str(ex)}
                        sender.PostWebMessageAsJson(json.dumps(result))
                    view.CoreWebView2.WebMessageReceived+=receive
                    view.NavigateToString(html)
                elif n>230:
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
if results and 'events' in results[0]:
    data=results[0]
    (wd/'proof.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(wd.name,data['n'],data['width'],len(list(wd.glob('*.pdf'))))
else:print(json.dumps(results))
if not results or results[0].get('error'):sys.exit(1)
