"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='manage-',suffix='.local',dir=HERE))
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
html += ui('main.css') + ui('inp.css') + ui('editor7.css')+ui('arch7.css')+ui('channel7.css')+ui('advanced7.css')+ui('manage7.css') + '</style></head><body><dialog id="dialog"></dialog><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','arch7.js','channel7.js','opt7.js','editor7.js','advanced7.js','manage7.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""
let lang='zh', source=original,model=Inp.parse(source),running=false,page='model',undo=[],redo=[],n=0,located=null
const tick=()=>new Promise(resolve=>setTimeout(resolve,0))
const ok=(x,msg='')=>{if(!x)throw Error(n+' '+msg+' '+(document.querySelector('.mg-status')?.textContent||''));n++}
const q=sel=>document.querySelector('#manage7 '+sel)
const btn=a=>q('[data-mg="'+a+'"]')
const click=a=>{ok(btn(a)&&!btn(a).disabled,a);btn(a).click()}
const input=(target,val)=>{const x=q(target);ok(x,target);if(x.type==='checkbox')x.checked=val;else x.value=val;x.dispatchEvent(new Event('input',{bubbles:true}))}
const set=(key,val)=>input('[data-prop="'+key+'"]',val)
function edit(next,refresh,history=true){ok(refresh&&next!==source,'commit');if(history){undo.push(source);redo=[]}source=next;model=Inp.parse(source)}
async function historyStep(back){(back?redo:undo).push(source);edit((back?undo:redo).pop(),true,false)}
function navigate(k){page=k}
const cart={access7:()=>({base:{by:{JUNCTIONS:model.rows('JUNCTIONS').map(r=>({id:r[0]}))}},select:(o,pan)=>{ok(pan,'pan');located=o.id}})}
function toast(x){throw Error(x)}
const checkSize=()=>{for(const x of [document.querySelector('#manage7'),q('.mg-shell'),q('.mg-split'),q('aside'),q('main'),q('footer')])ok(x.scrollWidth<=x.clientWidth+2,'overflow '+x.tagName+' '+x.scrollWidth+' > '+x.clientWidth)}
async function run(){
 const result={}
 for(const code of ['zh','en']){
  const before=n
  lang=code;page='model';located=null;source=original;model=Inp.parse(source);undo=[];redo=[]
  FlowManage7.open('JUNCTIONS','J1')
  ok(q('h2').textContent===(lang==='zh'?'对象管理':'Object manager'),'i18n')
  ok(q('[data-prop=id]').value==='J1')
  ok(btn('up').disabled&&!btn('down').disabled)
  checkSize()
  set('id','J2');click('apply');ok(q('.mg-status.err')&&undo.length===0)
  set('id','North');set('tag','Town');set('note','<em>note</em>\nSecond');set('0','12.75')
  click('apply');ok(q('.mg-confirm p').textContent.includes('COORDINATES')&&source===original);click('back')
  click('apply');click('yes')
  ok(undo.length===1&&source.includes('North  12.75')&&source.includes('Node  North  Town'))
  ok(q('textarea').value==='<em>note</em>\nSecond'&&!q('em'))
  ok(model.rows('CONDUITS')[0][1]==='North')
  const updated=source;checkSize()
  click('undo');await tick();ok(source===original&&redo.length===1,'undo')
  click('redo');await tick();ok(source===updated&&undo.length===1,'redo')
  click('down');click('yes');ok(model.rows('JUNCTIONS')[1][0]==='North','down')
  click('up');click('yes');ok(source===updated,'up')
  click('asc');click('yes');ok(model.rows('JUNCTIONS').at(-1)[0]==='North','asc')
  click('desc');click('yes');ok(model.rows('JUNCTIONS')[0][0]==='North','desc')
  input('#mgSearch','town');ok(q('.mg-list').children.length===1&&btn('down').disabled)
  input('#mgSearch','second');ok(q('.mg-list button').dataset.id==='North')
  input('#mgAll',true);input('#mgSearch','P1')
  q('#mgSearch').dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,key:'Enter'}))
  ok(q('[data-prop=id]').value==='P1'&&q('#mgSec').value==='CONDUITS')
  click('copy');set('id','PipeClone');click('apply');click('yes')
  ok(model.rows('XSECTIONS').some(r=>r[0]==='PipeClone'))
  click('new');set('id','NewPipe');set(0,'J2');set(1,'J3');click('apply');click('yes')
  ok(model.rows('CONDUITS').some(r=>r[0]==='NewPipe'));checkSize()
  const beforeDiscard=source;set('id','Ignore');click('close');click('back')
  ok(document.querySelector('#manage7').open&&source===beforeDiscard)
  click('close');click('yes');ok(!document.querySelector('#manage7')&&source===beforeDiscard)
  FlowManage7.open('JUNCTIONS','North');click('locate')
  ok(page==='map'&&located==='North')
  for(const sec of FlowManage7.sections){
    FlowManage7.open(sec);click('new');checkSize()
    click('close');click('yes')
  }
  FlowManage7.open('JUNCTIONS','North');set('id','A5');click('apply');source+='\n; other edit\n';click('yes')
  ok(q('.mg-status.err')&&!source.includes('A5  12.75'),'stale')
  click('close');click('yes')
  result[code]={checks:n-before,operations:undo.length}
 }
 return {width:innerWidth,checks:n,result}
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
