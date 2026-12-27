"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='copyseries71-',suffix='.local',dir=HERE))
sys.path.insert(0,str(APP))
import editor7, re, hashlib, subprocess
raw=(APP/'examples/Brookside.inp').read_text('utf8')
name='Source.dat'
points=[ln.split()[1:] for ln in raw.split('[TIMESERIES]')[1].split('[REPORT]')[0].strip().splitlines()]
assert len(points)==13
original=('\ufeff; 降雨\n'+'\n'.join('\t'.join(p if not i else p[1:]) for i,p in enumerate(points))+'\n').encode('utf8')
(wd/name).write_bytes(original)
for stem,body in [('Blank',',,\n08:00,1\n'),('Invalid','1 a\n'),('Repeated','2 4\n2 3\n'),('Calendar','07/16/2024 08:00 4\n07/15/2024 09:00 9\n')]:
    (wd/(stem+'.dat')).write_text(body,'utf8')
example=re.sub(r'(?s)(\[TIMESERIES\]).*?(\[REPORT\])',lambda m:m[1]+'\n; 现有引用\nStorm\tFILE\t"Source.dat"\n\n'+m[2],raw)
class Picker:
    """Only the native picker is simulated. All reads and exclusive creates are real."""
    def __init__(self,target): self.target=target
    def _ask(self,*args):
        assert args in [('dat txt tsv csv crv','SWMM'),('dat','SWMM','TimeSeries.dat')]
        assert not self.target or Path(self.target).name==self.target and (wd/self.target).resolve().parent==wd
        return (wd/self.target) if self.target else None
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
let lang='zh',source='',running=false,page='model',calls=[],n=0,seq=0,events={},receivers={},records=[],picker=''
const ok=(x,hint='')=>{if(!x)throw Error(n+' '+hint+' '+q('.fe-status')?.textContent);n++},q=s=>document.querySelector(s)
window.pywebview={api:{}}
function edit(text){source=text;records.push(source)}
chrome.webview.addEventListener('message',e=>{const {id,error,value}=e.data;error?receivers[id].reject(Error(error)):receivers[id].resolve(value);delete receivers[id]})
async function api(m,a){
 ok(m==='editor7'&&['read','write'].includes(a.op)&&a.series===true&&!a.path,'unexpected bridge')
 calls.push(a.op+' '+picker)
 return new Promise((resolve,reject)=>{let id=++seq;receivers[id]={resolve,reject};chrome.webview.postMessage({a,id,picker})})
}
const wait=async fn=>{for(let i=0;i<360;i++){if(fn())return;await new Promise(r=>setTimeout(r,10))}ok(false,'wait timeout')}
const act=a=>q('#fe7 [data-act='+a+']')
const click=a=>{let el=act(a);ok(el&&!el.disabled&&el.getClientRects().length,a);el.click()}
async function io(a,name=''){let before=calls.length;picker=name;click(a);await wait(()=>!q('#fe7 header').inert&&calls.length===before+1)}
function fill(pt,val){const el=q('[data-pt="'+pt+'"]');el.value=val;el.dispatchEvent(new Event('input',{bubbles:true}))}
const path=()=>q('[data-k=path]')?.value
const status=()=>q('.fe-status').textContent
async function run(){
 for(lang of ['zh','en']){
  const initial=source=original,old='Source.dat';calls=[];records=[]
  ok(Flow7Editor.open('TIMESERIES','Storm'),'open')
  ok(calls.length===0&&path()===old&&!q('[data-pt]'),'no unrequested access')
  ok(act('editCopy').textContent===(lang==='zh'?'编辑副本':'Edit a copy'))
  await io('editCopy')
  ok(path()===old&&source===initial&&!q('[data-pt]'),'read cancel')
  for(const bad of ['Blank.dat','Invalid.dat','Repeated.dat','Calendar.dat']){
    await io('editCopy',bad)
    ok(q('.fe-status.fe-bad')&&path()===old&&!q('[data-pt]')&&source===initial,'reject '+bad)
  }
  await io('editCopy',old)
  ok(act('saveLink').textContent===(lang==='zh'?'另存并重新关联':'Save as & relink'),'label')
  ok(q('.fe-art svg')&&q('[data-pt="1.2"]').value==='9'&&q('.fe-records pre').textContent.includes('08:10\t9'),'preview')
  ok(act('apply').disabled&&act('dup').disabled&&q('#fe7-target').disabled&&q('.fe-ack').hidden,'copy isolation')
  ok(q('.fe-form').scrollWidth<=q('.fe-form').clientWidth+1,'form width')
  fill('1.1','08:00')
  ok(act('saveLink').disabled&&q('.fe-status.fe-bad'),'invalid time')
  fill('1.1','08:10');fill('1.2','x')
  ok(act('saveLink').disabled&&q('.fe-status.fe-bad'),'invalid value')
  fill('1.2','16')
  ok(!act('saveLink').disabled&&q('.fe-records pre').textContent.includes('08:10\t16'))
  await io('saveLink')
  ok(q('[data-pt="1.2"]').value==='16'&&source===initial,'write cancel')
  await io('saveLink',old)
  ok(status().includes('overwriting')&&q('.fe-status.fe-bad')&&q('[data-pt="1.2"]').value==='16','collision')
  await io('saveLink','Bad-'+lang+'.txt')
  ok(status().includes('.dat')&&q('.fe-status.fe-bad'),'extension')
  click('cancelCopy')
  ok(path()===old&&source===initial&&!q('[data-pt]')&&act('apply').disabled,'abandon copy')
  await io('editCopy',old)
  fill('1.2','11')
  await io('saveLink',lang+';invalid.dat')
  ok(q('.fe-status.fe-bad')&&act('saveLink')&&source===initial,'written but unsafe path not linked')
  await io('saveLink',lang+'-已保存.dat')
  ok(path().endsWith(lang+'-已保存.dat')&&source===initial&&records.length===0,'draft path only')
  click('close');click('discard')
  ok(source===initial&&!q('#fe7'),'discard full draft leaves original')
  ok(Flow7Editor.open('TIMESERIES','Storm')&&path()===old,'reopen')
  await io('editCopy',old)
  fill('1.2','16')
  const copy=lang+' New.dat'
  await io('saveLink',copy)
  const chosen=path()
  ok(chosen.endsWith(copy)&&q('.fe-records pre').textContent.includes('FILE')&&act('apply').disabled,'relink staged')
  q('.fe-ack input').click()
  click('apply')
  const rows=Inp.parse(source).rows('TIMESERIES')
  ok(!q('#fe7')&&records.length===1&&rows[0].join(' ')==='Storm FILE "'+chosen+'"','linked')
  ok(source.replace(chosen,old)===initial,'only path changed')
  events[lang]={calls,copy,initial,updated:source}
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
                            assert data.get('op') in ('read','write') and data.get('series') is True
                            value=editor7.dispatch(Picker(packet['picker']),data)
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
if not results or 'events' not in results[0]:
    print(wd.name,results)
    sys.exit(1)
data=results[0]
assert (wd/'Source.dat').read_bytes()==original and data['events']['zh']['copy']!=''
for language,event in data['events'].items():
    assert 'Source.dat' in event.pop('initial')
    body=(wd/event['copy']).read_text('utf8').splitlines()
    assert len(body)==13 and body[1]=='08:10\t16' and len(body[0].split())==3
    assert (wd/(language+'-已保存.dat')).is_file() and not (wd/('Bad-'+language+'.txt')).exists()
    assert (wd/(language+';invalid.dat')).is_file()
    updated=event.pop('updated')
    assert (str(wd/event['copy'])+'"') in updated
    assert '现有引用' in updated and 'Storm' in updated
    (wd/(language+'.inp')).write_text(updated,'utf8')
if '--solver' in sys.argv:
    engine=APP/'engine/swmm5.exe'
    sig=hashlib.sha256(engine.read_bytes()).hexdigest()
    assert sig=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
    paths=[]
    for stem,body in [('external',updated),('embedded',raw.replace('08:10   9','08:10   16')),('source',raw)]:
        prefix=wd/stem
        assert not prefix.with_suffix('.inp').exists()
        # CLI 5.1 uses ANSI filenames. Keep the relative filename, copy the full path in the unaltered UI proof above.
        inp=body.replace(str(wd)+'\\','').replace('现有引用','reference')
        prefix.with_suffix('.inp').write_text(inp,encoding='ascii')
        job=subprocess.run([engine,stem+'.inp',stem+'.rpt',stem+'.out'],cwd=wd,capture_output=True,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
        msg=prefix.with_suffix('.rpt').read_text('latin1')
        assert job.returncode==0 and 'ERROR ' not in msg and 'Build 5.1.010' in msg,msg[:520]
        paths.append(hashlib.sha256(prefix.with_suffix('.out').read_bytes()).hexdigest())
    print(paths)
    assert paths[0]==paths[1] and paths[2]!=paths[0]
    data['solver']={'sha256':sig,'out_sha256':dict(zip(['external','embedded','source'],paths))}
(wd/'proof.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
print(wd.name,data['n'],data['width'])
