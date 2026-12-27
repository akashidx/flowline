"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='opt-view-',suffix='.local',dir=HERE))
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
html += ui('main.css') + ui('opt7.css') + '</style></head><body><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','audit.js','opt7.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""

let lang='zh',running=false,source=original,edits=[],opens=[],n=0,apiNames=[],picker='data\\第一场.hsf'
const ok=(v,msg)=>{if(!v)throw Error('check '+n+' '+msg);n++}
const edit=(s,refresh)=>{ok(refresh,'refresh');edits.push(s);source=s}
const dataTab=tab=>opens.push(tab)
async function api(method,arg){
 apiNames.push([method,arg.kind])
 if(picker==='bad')throw Error('<b>bad file</b>')
 return picker
}
window.addEventListener('error',e=>window.out={error:e.message,at:e.lineno})
const tick=()=>new Promise(resolve=>setTimeout(resolve,4))
async function run(){
 const get=s=>document.querySelector('#opt7 '+s)
 const click=async s=>{const el=get(s);ok(el&&!el.disabled,'enabled '+s);el.click();await tick()}
 const press=a=>click('[data-do='+a+']'),tab=a=>click('[data-tab='+a+']')
 const change=(s,v)=>{
  const el=get(s);ok(el&&!el.disabled,'editable '+s)
  el.value=v
  el.dispatchEvent(new Event(el.type==='text'?'input':'change',{bubbles:true}))
 }
 const opt=(k,v)=>change('[data-opt='+k+']',v)
 const read=k=>get('[data-opt='+k+']')
 const is=a=>get('[data-do='+a+']').disabled
 const layout=()=>{
   for(const selector of ['.o7-body','.o7-center','aside','footer','header','nav']){
    const node=get(selector)
    ok(node.scrollWidth<=node.clientWidth+2,[lang,selector,node.scrollWidth,node.clientWidth].join(' '))
   }
 }
 const open=k=>{ok(Flow7Options.open(k),'open '+k);layout()}
 running=true
 ok(!Flow7Options.open(),'running')
 running=false
 open('FLOW_UNITS')
 ok(!Flow7Options.open('FILES'),'reentry')
 ok(read('FLOW_UNITS').value==='LPS'&&read('FLOW_UNITS')===document.activeElement,'units')
 ok(read('IGNORE_QUALITY').checked&&is('save'),'defaults')
 opt('FLOW_UNITS','CFS')
 ok(!get('.o7-review').hidden&&is('save'),'unit warning')
 await click('.o7-review input')
 ok(!is('save'),'ack')
 opt('FLOW_ROUTING','KINWAVE')
 ok(get('.o7-warning').textContent.includes('P8')&&is('save'),'network and renewed acknowledgment')
 await press('close')
 ok(!get('.o7-confirm').hidden,'confirm')
 await press('cancel')
 await press('restore')
 await press('ok')
 ok(read('FLOW_UNITS').value==='LPS'&&edits.length===0&&is('save'),'restored')
 await click('[data-opt=IGNORE_QUALITY]')
 await click('[data-opt=INPUT]')
 await tab('DATES');layout()
 await press('follow')
 ok(read('REPORT_START_DATE').value===''&&read('REPORT_START_TIME').value==='','defaults pair')
 opt('END_DATE','02/29/2023')
 ok(is('save'),'bad day')
 change('[data-cal=END_DATE]','2024-07-17')
 ok(!is('save')&&read('END_DATE').value==='07/17/2024','calendar')
 await tab('STEPS');layout()
 ok(read('ROUTING_STEP').value==='5','numeric seconds')
 change('[data-day=REPORT_STEP]','1')
 opt('REPORT_STEP','00:00:00')
 ok(!is('save')&&get('.o7-delta').textContent.includes('24:00:00'),'one day')
 opt('REPORT_STEP','00:60:00')
 ok(is('save'),'invalid clock')
 await press('dynamic');layout()
 ok(get('[data-variable]').checked&&read('VARIABLE_STEP').value==='75','original factor')
 await click('[data-variable]')
 ok(read('VARIABLE_STEP').value==='0','variable disabled')
 await click('[data-variable]')
 opt('VARIABLE_STEP','80.25')
 await tab('STEPS')
 ok(read('REPORT_STEP').value==='00:60:00'&&is('save'),'invalid retained')
 change('[data-day=REPORT_STEP]','0')
 opt('REPORT_STEP','00:02:30')
 await tab('FILES');layout()
 await press('add')
 ok(is('save'),'empty path')
 await press('browse')
 ok(get('[data-file=path]').value===picker&&apiNames[0].join()==='pickHot7,HOTSTART','pick hot')
 await press('add')
 ok(get('[data-index="1"] [data-file=mode]').value==='SAVE','second hot')
 await press('add')
 picker='in\\inflows.dat'
 await click('[data-index="2"] [data-do=browse]')
 ok(apiNames.at(-1).join()==='pickInterface7,INFLOWS','pick general')
 picker='bad'
 await click('[data-index="2"] [data-do=browse]')
 ok(get('.o7-status').textContent==='<b>bad file</b>'&&!get('.o7-status b'),'escaped picker error')
 picker=null
 await click('[data-index="2"] [data-do=browse]')
 ok(get('[data-index="2"] [data-file=path]').value==='in\\inflows.dat','cancel retained')
 await click('[data-index="2"] [data-do=remove]')
 await press('save')
 ok(edits.length===1&&!document.getElementById('opt7'),'one edit')
 let written=Flow7Options.create(source)
 ok(written.raw.INPUT==='YES'&&written.raw.IGNORE_QUALITY==='YES'&&written.get('VARIABLE_STEP')==='0.8025','switches')
 ok(written.raw.REPORT_START_DATE===null&&written.raw.REPORT_START_TIME===null&&written.get('REPORT_STEP')==='00:02:30','dates')
 ok(written.files.length===2&&written.files[0].path==='data\\第一场.hsf','paths')
 lang='en'
 open('HOTSTART')
 ok(document.activeElement.dataset.file==='path'&&get('h2').textContent==='Simulation options','file entry')
 change('[data-index="1"] [data-file=kind]','OUTFLOWS')
 ok(get('[data-index="1"] [data-file=path]').value==='state.hsf','existing filename preserved')
 await tab('GENERAL');layout()
 await tab('DATES');layout()
 await tab('STEPS');layout()
 await tab('DYNAMIC');layout()
 await press('session')
 ok(read('INERTIAL_DAMPING').value==='PARTIAL'&&read('VARIABLE_STEP').value==='75'&&read('THREADS').value==='1','5.1 interface example')
 await press('defaults')
 ok(read('INERTIAL_DAMPING').value==='FULL'&&read('VARIABLE_STEP').value==='0','omitted inertia full')
 await press('table')
 await press('ok')
 ok(opens.join()==='OPTIONS'&&edits.length===1,'discard all')
 open('LINK_OFFSETS')
 opt('LINK_OFFSETS','ELEVATION')
 await click('.o7-review input')
 source+='; external change\n'
 await press('save')
 ok(get('.o7-status').textContent.includes('Model changed')&&edits.length===1,'stale model')
 await press('close')
 await press('ok')
 open('EVENTS')
 ok(get('.o7-events').textContent.includes('[EVENTS]'),'legacy engine')
 await press('close')
 open('SLOPE_WEIGHTING')
 ok(get('details').open,'legacy field expanded')
 await press('close')
 source='[OPTIONS]\nFLOW_UNITS LPS\nFLOW_UNITS CFS\nREPORT_START_DATE 01/01/2024\nREPORT_START_TIME 00:01\nREPORT_START_TIME 00:02\n'
 open()
 ok(read('FLOW_UNITS').disabled,'duplicate disabled')
 await tab('DATES')
 ok(is('follow'),'pair locked')
 await press('close')
 return {checks:n,width:innerWidth,height:innerHeight,edits:edits.length,links:opens}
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
