"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='objects-dom-',suffix='.local',dir=HERE))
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

html = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'"><style>"""
html += ui('main.css') + ui('inp.css') + ui('editor7.css')+ui('arch7.css')+ui('channel7.css')+ui('advanced7.css') + '</style></head><body><dialog id="dialog"></dialog><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','arch7.js','channel7.js','opt7.js','editor7.js','advanced7.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""

let lang='zh',running=false,source=original,model=Inp.parse(source),page='model',meta=null,changes=[],n=0,mock=null
function edit(t,refresh){ok(refresh&&source!==t,'edit');changes.push(t);source=t;model=Inp.parse(source)}
let table=null
function dataTab(s){table=s}
function toast(v){throw Error(v)}
async function api(m,a){ok(m==='editor7','api');if(a.op==='write'){ok(a.text.includes('0'),'content');return 'new.dat'}return mock}
const q=s=>document.querySelector('#fe7 '+s)
const ok=(a,msg)=>{if(!a)throw Error('check '+n+' '+msg);n++}
const tick=()=>new Promise(resolve=>setTimeout(resolve,3))
const fire=(x,key)=>x.dispatchEvent(new Event(key,{bubbles:true}))
const click=async s=>{const x=q(s);ok(x&&!x.disabled,'enabled '+s+' '+(q('.fe-status')?.textContent||''));x.click();await tick()}
const press=k=>click('[data-act='+k+']')
function fill(s,v){const x=q(s);ok(x&&!x.disabled,'field '+s);x.value=v;fire(x,x.matches('select')?'change':'input')}
const put=(k,v)=>fill('[data-k="'+k+'"]',v)
const val=k=>q('[data-k="'+k+'"]').value
function check(){
 for(const s of ['header','.fe-main','.fe-form','aside','footer']){
  const x=q(s);ok(x.scrollWidth<=x.clientWidth+2,s+' '+x.scrollWidth+' '+x.clientWidth+' '+q('h2').textContent)
 }
}
function open(s,id){
 ok(Flow7Editor.open(s,id),'open '+s);check()
}
window.addEventListener('error',e=>window.out={error:e.message,at:e.lineno})
let copied=''
Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async v=>{copied=v}}})
async function pointAction(sel,key,value){
 const x=document.querySelector(sel)
 ok(x,'point '+sel)
 x.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,button:2}))
 const hit=key=>document.querySelector('.ie-point-menu7 [data-ptdo='+key+']').click()
 hit(key)
 if(key==='paste'||key==='insert'){
   const box=document.querySelector('.ie-point-menu7 textarea')
   ok(box.value===''&&!box.hidden,'explicit point data')
   box.value=value||''
   hit(value==null?'cancel':'apply')
 }
 await tick()
}
async function run(){
 const tran='\n[TRANSECTS]\nNC .045 .045 .03\nX1 XS1 7 2 6 0 0 1 1 0 0\nGR 3 0 2 2 0 3 0 5 2 6 3 8 4 9\n[TAGS]\n'
 const curve='\n[CURVES]\nSh SHAPE 0 0 0.5 1 1 0\n'
 for(const language of ['zh','en']){
  lang=language
  source=(lang==='en'?original.replace('FLOW_UNITS           LPS','FLOW_UNITS           CFS'):original)+tran+curve
  model=Inp.parse(source)
  open('XSECTIONS','P2')
  ok(document.querySelectorAll('#fe7 [data-shape]').length===25,'catalogue')
  for(const k of Flow7Editor.shapes){
   await click('[data-shape="'+k+'"]')
   ok(q('.fe-art svg'),'no drawing '+k+' '+q('.fe-status').textContent)
   check()
  }
  await click('[data-shape=HORIZ_ELLIPSE]')
  await click('[data-k=standard]')
  put('code','23')
  ok(q('[data-act=apply]').disabled,'requires ack')
  await click('.fe-ack input')
  await press('apply')
  ok(model.rows('XSECTIONS').find(r=>r[0]==='P2')[2]==='23','applied')
  open('XSECTIONS','P1')
  await click('[data-shape=ARCH]')
  await press('arch');await press('discard')
  ok(document.querySelector('#ar7link').value==='P1','preloaded arch')
  document.querySelector('#ar7cancel').click()
  open('XSECTIONS','P1')
  await click('[data-shape=IRREGULAR]')
  await press('channel');await press('discard')
  ok(document.querySelector('#ch7id').value==='XS1','preloaded profile')
  await pointAction('#ch7body input','copy')
  ok(copied==='0','first station')
  await pointAction('#ch7body input','row')
  ok(document.querySelector('#ch7body').rows.length===8,'transect insert')
  await pointAction('#ch7body input','delete')
  ok(document.querySelector('#ch7body').rows.length===7,'transect delete')
  document.querySelector('#ch7cancel').click()
  open('INFILTRATION','S6')
  put('args.0','-1');ok(q('[data-act=apply]').disabled,'soil rejected')
  put('args.0','150');await press('apply')
  ok(model.rows('INFILTRATION').find(r=>r[0]==='S6')[1]==='150','selected catchment')
  open('CURVES','Sh')
  await press('zoom');ok(q('.fe-zoom svg'),'zoom')
  await press('return')
  const pair='[data-pt="0.0"]'
  q(pair).focus()
  q(pair).dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',shiftKey:true,cancelable:true,bubbles:true}))
  await pointAction(pair,'copy')
  ok(copied==='0\t0','range copy')
  await pointAction(pair,'cut')
  ok(q(pair).value===''&&q('[data-pt="0.1"]').value==='','point cut')
  await pointAction(pair,'paste','0\t0')
  ok(q(pair).value==='0','point paste')
  const point=(i,j)=>q('[data-pt="'+i+'.'+j+'"]').value
  const afterCopy=source
  await pointAction('[data-pt="1.0"]','insert')
  ok(point(1,0)==='0.5'&&source===afterCopy,'cancel paste insert')
  await pointAction('[data-pt="1.1"]','insert','0.12\n0.45\n')
  ok(point(1,0)===''&&point(1,1)==='0.12'&&point(2,1)==='0.45'&&point(3,0)==='0.5'&&source===afterCopy,'paste into second column')
  await press('reset');await press('discard')
  await pointAction('[data-pt="1.0"]','insert','0.2\t0.33\r\n0.4\t0.77\r\n')
  ok(point(1,0)==='0.2'&&point(2,1)==='0.77'&&point(3,0)==='0.5'&&point(4,0)==='1','insert two rows')
  if(!q('.fe-ack').hidden)await click('.fe-ack input')
  await press('apply')
  open('CURVES','Sh')
  ok(point(1,0)==='0.2'&&point(2,1)==='0.77'&&point(3,0)==='0.5'&&point(4,0)==='1','saved and reopened')
  await pointAction(pair,'shift')
  ok(q(pair).value===''&&q('[data-pt="1.0"]').value==='0','shift down')
  await press('reset');await press('discard')
  await press('new');put('id','New')
  mock='PUMP4\n0 0\n1 .5\n2 1\n'
  await press('load');ok(val('type')==='PUMP4'&&q('.fe-art svg'),'load')
  await press('insert');ok(document.querySelectorAll('#fe7 [data-pt]').length===8,'insert')
  await press('del');await press('export')
  put('notes','Curve for fixture');await press('apply')
  ok(source.includes('Curve for fixture'),'description')
  open('TIMESERIES','Storm')
  put('external','file')
  mock='data\\时序.dat';await press('browse')
  ok(val('path')===mock,'link')
  mock=null;await press('browse')
  ok(val('path')==='data\\时序.dat','cancel')
  put('external','table');await press('input')
  fill('.fe-paste textarea','0 10\n1 20\n2 30')
  await press('use')
  ok(q('.fe-art svg'),'preview')
  await click('.fe-ack input');await press('apply')
  ok(model.rows('TIMESERIES').length===3,'shorter')
  open('TITLE')
  put('notes','Demonstration\nSecond line')
  await click('[data-k=use]')
  await press('apply')
  ok(Flow7Editor.header()==='Demonstration','header')
  open('TITLE')
  put('notes','New title');source+='\n; changed'
  await press('apply')
  ok(q('.fe-bad')&&Flow7Editor.header()==='Demonstration','stale')
  await press('table');await press('keep');await press('close');await press('discard')
 }
 return {checks:n,changes:changes.length,width:innerWidth}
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
