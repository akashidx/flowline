"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='obj-grid-',suffix='.local',dir=HERE))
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
html += ui('main.css') + ui('inp.css') + ui('editor7.css') + '</style></head><body><main id="test" style="height:100vh"></main><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""

window.addEventListener('error',e=>window.out={error:e.message,at:e.lineno})
let n=0,copied='',writes=0,blocked=false
const ok=(v,msg)=>{if(!v)throw Error('check '+n+' '+msg);n++}
const q=s=>document.querySelector(s)
const tick=()=>new Promise(resolve=>setTimeout(resolve,5))
Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
 async writeText(v){if(blocked)throw Error('denied');copied=v;writes++}
}})
const cell=(i,j)=>q('input[data-r="'+i+'"][data-c="'+j+'"]')
const mouse=(el,key,o={})=>el.dispatchEvent(new MouseEvent(key,{bubbles:true,cancelable:true,...o}))
const click=s=>{const b=q(s);ok(b&&!b.disabled,'enabled '+s);b.click()}
const command=async action=>{
 const k=writes
 ok(Inp.command(action),'open '+action)
 ok(document.activeElement.dataset.command===action&&writes===k,'preselection '+action)
 click('[data-command="'+action+'"]');await tick()
}
const right=(i,j)=>mouse(cell(i,j),'contextmenu',{button:2})
const apply=()=>click('.ie-modal [data-do=apply]')
const dismiss=()=>click('.ie-modal [data-do=cancel]')
function paste(x,txt){const f=new DataTransfer;f.setData('text/plain',txt);x.dispatchEvent(new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:f}))}
function input(x,v){x.value=v;x.dispatchEvent(new Event('input',{bubbles:true}))}
async function run(){
 for(const lang of ['zh','en']){
  let m=Inp.parse('[JUNCTIONS]\nA1 2 3 4 5 6 ; left\nB1 7 8 9 10 11\nA2 9 8 7 6 5 ; right\n[TITLE]\nStudy 01\nStudy 02\n')
  const original=m.text(),history=[]
  const view=Inp.mount(q('#test'),{lang,section:'JUNCTIONS',model:m,onChange:s=>history.push(s)})
  ok(view.section==='JUNCTIONS','grid')
  const get=()=>Inp.parse(m.text()).rows('JUNCTIONS')
  mouse(cell(0,1),'pointerdown',{button:0})
  mouse(cell(1,2),'pointerover',{buttons:1})
  mouse(cell(1,2),'pointerup')
  ok(document.querySelectorAll('.ie-box7').length===4,'drag')
  right(1,2)
  ok(q('.ie-pop7').querySelectorAll('[data-command]').length===7,'context')
  click('[data-command=copy]');await tick()
  ok(copied==='2\t3\r\n7\t8'&&!history.length,'copy')
  await command('cut')
  dismiss()
  ok(m.text()===original,'cancel cut')
  await command('cut');apply()
  ok(get()[0].join()==='A1,"","",4,5,6'&&get()[1].join()==='B1,"","",9,10,11','cut')
  cell(0,1).focus()
  ok(cell(0,1)===document.activeElement,'not focused '+document.activeElement.outerHTML.slice(0,100))
  await command('paste')
  ok(q('.ie-modal p').textContent.includes('C2'),'anchor '+q('.ie-modal p').textContent)
  input(q('.ie-modal textarea'),copied);apply()
  ok(m.text()===original,'paste restore '+m.text()+' '+q('.ie-error')?.textContent)
  mouse(cell(1,1),'pointerdown',{button:0});mouse(cell(1,1),'pointerup');cell(1,1).focus()
  await command('shift');apply()
  ok(get()[1].join()==='B1,"",7,8,9,10,11'&&get()[0][1]==='2','insert')
  await command('insertRow')
  ok(cell(1,0).value===''&&cell(2,0).value==='B1'&&get().length===3,'blank draft')
  input(cell(1,0),'C');input(cell(1,1),'0')
  ok(get()[1].join()==='C,0','new row')
  await command('remove');dismiss()
  ok(get().length===4,'cancel delete')
  await command('remove');apply()
  ok(get().length===3&&get()[1][0]==='B1','remove')
  input(q('.ie-query'),'A')
  mouse(cell(0,1),'pointerdown')
  mouse(cell(2,2),'pointerdown',{shiftKey:true})
  await command('copy')
  ok(copied==='2\t3\r\n9\t8','non-contiguous filtered')
  paste(cell(2,2),'80\t90\n30\t40\n')
  ok(get()[0][1]==='80'&&get()[2][2]==='40'&&get()[1][1]==='""','filtered block')
  const prior=m.text()
  cell(0,1).focus()
  paste(cell(0,1),'1\t2\n3\t4\n5\t6')
  ok(m.text()===prior&&q('[data-paste-error]'),'overrun blocked')
  input(cell(0,0),'Z')
  ok(!Inp.command('cut')&&q('[data-filter-warning]'),'stale')
  cell(2,1).focus()
  blocked=true
  await command('cut')
  ok(q('.ie-modal textarea').readOnly&&get()[2][1]==='30','clipboard denied')
  blocked=false;dismiss()
  view.goto('TITLE')
  cell(0,0).focus()
  await command('paste')
  input(q('.ie-modal textarea'),'Plan A\nPlan B');apply()
  ok(m.rows('TITLE')[0].join()==='Plan,A'&&m.rows('TITLE')[1].join()==='Plan,B','compact')
  view.goto('JUNCTIONS')
  cell(0,1).focus()
  cell(0,1).dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',shiftKey:true,bubbles:true,cancelable:true}))
  const f=new DataTransfer;document.activeElement.dispatchEvent(new ClipboardEvent('copy',{bubbles:true,cancelable:true,clipboardData:f}))
  ok(f.getData('text/plain').replace(/\r/g,'')==='80\n""','keyboard')
  ok(!document.querySelector('dialog[open]'),'no leak')
  // Item 4 inserts as many whole records as pasted lines, never #5's blank draft.
  mouse(cell(1,1),'pointerdown',{button:0});mouse(cell(1,1),'pointerup');cell(1,1).focus()
  const rev=m.text(),before=get(),count=history.length,priorWrites=writes
  await command('insert')
  ok(q('.ie-modal textarea').value===''&&m.text()===rev,'input required')
  input(q('.ie-modal textarea'),'17\t18\r\n27\t28\r\n');dismiss()
  ok(m.text()===rev&&history.length===count&&writes===priorWrites,'cancel insert')
  cell(1,1).focus();await command('insert')
  for(const bad of ['','1\t','1\t2\n3','1\n\n3','1\t2\t3\t4\t5\t6\t7\t8','"invalid','"x" ; note']){
   input(q('.ie-modal textarea'),bad);apply()
   ok(q('.ie-modal .ie-error')?.textContent&&m.text()===rev&&history.length===count,'reject '+bad)
  }
  input(q('.ie-modal textarea'),'17\t18\r\n27\t28\r\n');apply()
  ok(get()[1].join()==='"",17,18'&&get()[2].join()==='"",27,28','two new rows at second column '+m.text())
  ok(get()[0].join()===before[0].join()&&get()[3].join()===before[1].join()&&get()[4].join()===before[2].join(),'original rows preserved')
  ok(history.length===count+1&&writes===priorWrites&&cell(1,1)===document.activeElement,'one update, focus and no clipboard writes')
  input(q('.ie-query'),'A2')
  cell(4,0).focus();await command('insert')
  input(q('.ie-modal textarea'),before[2].join('\t'));apply()
  ok(get().length===6&&get()[4].join()===get()[5].join()&&q('.ie-query').value==='','filtered insert')
  const duplicates=m.text().split('\n').filter(v=>v.startsWith('A2'))
  ok(!duplicates[0].includes('; right')&&duplicates[1].includes('; right'),'comment stays on original '+m.text())
  view.goto('TITLE')
  cell(1,0).focus();await command('insert')
  input(q('.ie-modal textarea'),'New plan A\nNew plan B');apply()
  ok(m.rows('TITLE').map(r=>r.join(' ')).join('|')==='Plan A|New plan A|New plan B|Plan B','compact insert')
  view.goto('ORIFICES')
  await command('insert')
  input(q('.ie-modal textarea'),'O1\tB1\tA2');apply()
  ok(m.rows('ORIFICES')[0]?.join()==='O1,B1,A2','empty section')
  ok(!document.querySelector('dialog[open]'),'insert dialog closed')
 }
 return {checks:n,writes,width:innerWidth}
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
