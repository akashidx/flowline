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
let lang='zh',source=original,model=Inp.parse(source),page='model',running=false,n=0,answer=null,last=[],edits=[],meta=null
function edit(next,refresh){ok(refresh&&next!==source,'commit');edits.push(next);source=next;model=Inp.parse(source)}
let issue='';function toast(x,bad){if(bad)issue=x}
async function api(k,a){ok(k==='editor7'&&a.op==='lid-report','picker op');return answer}
const q=selector=>document.querySelector(selector),qa=x=>q('#advanced7 '+x),lg=x=>q('#lidGroup7 '+x),ok=(v,name)=>{if(!v)throw Error('check '+n+' '+name+' '+qa('.a7-status')?.textContent+' '+q('#ch7msg')?.textContent);n++}
const click=x=>{const b=typeof x==='string'?q(x):x;ok(b&&!b.disabled,'button '+x);b.click()}
const act=(key,extra='')=>click(qa('[data-act="'+key+'"]'+extra))
const field=x=>qa('[data-field="'+x+'"]')
const tick=()=>new Promise(r=>setTimeout(r,12))
const load=(s,target='')=>ok(Flow7Advanced.open(s,target),'open '+s)
const stop=()=>{act('close');if(qa('.a7-confirm:not([hidden])'))act('agree');ok(!q('#advanced7'),'closed')}
const set=(x,v)=>{ok(x,'field');x.value=v;x.dispatchEvent(new Event('input',{bubbles:true}))}
const pick=x=>click(lg('[data-lg="'+x+'"]'))
function size(box){ok(box.scrollWidth<=box.clientWidth+3,'overflow '+box.className+' '+box.scrollWidth+' vs '+box.clientWidth)}
async function run(){
 const patterns=[['Month','MONTHLY',12],['Day','DAILY',7],['Hour','HOURLY',24],['End','WEEKEND',24]]
 const units='\n[HYDROGRAPHS]\nRain1 RG1\nRain1 ALL SHORT 0.05 1 1\nRain2 RG1\nRain2 JUL SHORT 0.05 1 1\n[RDII]\nJ4 Rain2 0.15\n'
 const flow='\n[PATTERNS]\n'+patterns.map(([id,mode,len])=>id+' '+mode+' '+'1 '.repeat(len)).join('\n')+'\n[DWF]\nJ1 FLOW 3 Month Day Hour End\n[INFLOWS]\nJ2 FLOW Storm FLOW 1 1 3 Month\n'
 for(lang of ['zh','en']){
  source=original+flow+units+'\n[LID_CONTROLS]\nGarden RG\nGarden SURFACE 150 0.1 0.1 1 0\nGarden SOIL 450 0.5 0.1 0.05 15 5 50\n[LID_USAGE]\nS6 Garden 1 30 3 0 25 0\n'
  model=Inp.parse(source);const start=source
  for(let i=0;i<4;i++){
   load('DWF');size(qa('main'))
   ok(field('values.'+i).value===patterns[i][0],'slot')
   act('in-pat','[data-i="'+i+'"]')
   ok(field('id').value===patterns[i][0],'open slot '+i)
   stop()
   load('DWF');act('drop-pat','[data-i="'+i+'"]')
   ok(!field('values.'+i).value&&field('values.'+((i+1)%4)).value===patterns[(i+1)%4][0],'remove only slot '+i)
   stop()
  }
  load('DWF');act('zero-average');ok(field('average').value==='0','average zero');stop()
  load('INFLOWS');act('zero-base');ok(field('values.2').value==='0','base zero');act('drop-pat');ok(!field('pattern').value&&field('series').value==='Storm');act('drop-series');ok(!field('series').value);stop()
  load('RDII');act('in-hydro');ok(field('id').value==='Rain2','select second unit')
  ok(field('responses.0.period').selectedOptions[0].textContent.includes('*'),'month marker');stop()
  load('RDII');act('unlink');act('decline');ok(source===start,'decline unlink');stop()
  load('LID_USAGE','S6');ok(qa('.a7-used-lid')?.innerText.includes('450 mm'),'linked layers');answer='garden 1.txt';act('lid-pick');await tick()
  ok(field('values.8').value===answer,'picked usage')
  size(qa('main'))
  answer=null;act('lid-pick');await tick();ok(field('values.8').value==='garden 1.txt','picker cancel');act('lid-clear');ok(!field('values.8').value);stop()
  load('LID_GROUP','S6');pick('edit');answer='Garden Second.txt';pick('report');await tick()
  ok(lg('[data-lid="8"]').value===answer,'picked group');pick('clear');ok(!lg('[data-lid="8"]').value);pick('cancel');pick('close')
  FlowManage7.open('JUNCTIONS','J2');ok(document.querySelectorAll('#manage7 [data-near]').length===2,'two links')
  click('#manage7 [data-near][data-id="P1"]');ok(q('#mgSec').value==='CONDUITS')
  click('#manage7 [data-near][data-id="J1"]');ok(q('#mgSec').value==='JUNCTIONS')
  click('#manage7 [data-mg="close"]');ok(source===start,'no commit so far')
  ok(Flow7Channel.open(),'channel')
  click('#ch7editDesc');set(q('.ch7extra textarea'),'should cancel')
  click('.ch7extra [data-exit]');await tick();ok(!q('#ch7desc').value,'description cancelled')
  click('#ch7editDesc');set(q('.ch7extra textarea'),'First\nSecond');click('.ch7extra [data-accept]');await tick()
  ok(q('#ch7desc').value==='First\nSecond','multiline')
  click('#ch7enlarge');ok(q('.ch7extra svg pattern#ch7bigsoil'),'expanded profile')
  click('.ch7extra [data-exit]');await tick();click('#ch7save')
  ok(source.includes('; First\n; Second\nNC'),'two comments')
  ok(Flow7Channel.profiles(source)[0].desc==='First\nSecond','read')
  ok(Flow7Channel.open(),'reopen '+issue+' '+q('dialog[open]')?.className);set(q('#ch7desc'),'Replaced');click('#ch7save')
  ok(!source.includes('; Second')&&source.includes('; Replaced\nNC'),'new note')
 }
 checkAdvisor();await checkUsageAndUH()
 return {checks:n,edits:edits.length,width:innerWidth}
}
function checkAdvisor(){
 const mode=m=>{set(qa('.a7-drain-mode'),m);ok(!qa('[data-approach="'+m+'"]').hidden,'selected '+m)}
 const checked=(v,n)=>{act('drain-calc');act('drain-use')
  ok(Math.abs(Number(field('layers.1.values.0').value)-v)<1e-8 && +field('layers.1.values.1').value===n,'coefficient '+v)
  ok(qa('.a7-drain output').textContent.includes('C ='),'readout retained')
  ok(field('layers.1.values.2').value==='4'&&field('layers.1.values.3').value==='6','offset and delay')
 }
 for(lang of ['zh','en'])for(const units of ['CFS','LPS']){
  source='[OPTIONS]\nFLOW_UNITS '+units+'\n[LID_CONTROLS]\nTank RB\nTank STORAGE 40 1 0 0\nTank DRAIN 2 0.4 4 6 ; keep\nRoof RD\nRoof SURFACE 2 0 0.1 1 0\nRoof DRAIN 4 0.5 0 0\n'
  model=Inp.parse(source);const start=source
  load('LID_CONTROLS','Tank');qa('.a7-drain').open=true
  ok(qa('.a7-drain summary').innerText.includes(lang==='en'?'Drain Advisor':'排水系数助手'),'translated')
  size(qa('.a7-scroll'))
  ok(qa('.a7-head').value==='36','net depth');set(qa('.a7-hours'),'12');checked(1,0.5)
  set(qa('.a7-head'),'49');set(field('layers.0.values.0'),'53');ok(qa('.a7-head').value==='49','manual') 
  set(field('layers.0.values.0'),'40');act('drain-auto');ok(qa('.a7-head').value==='36','auto')
  set(qa('.a7-hours'),'0');act('drain-calc');ok(qa('[data-act="drain-use"]').disabled,'zero target time')
  mode('slots');set(qa('.a7-slot-ratio'),'1.5');act('drain-calc');ok(qa('[data-act="drain-use"]').disabled,'ratio must be a fraction')
  set(qa('.a7-slot-ratio'),'0.000035');checked(2.1*(units==='LPS'?Math.sqrt(25.4):1),0.5)
  mode('fixed');set(qa('.a7-capacity'),'2.5');checked(2.5,0)
  mode('off');checked(0,0)
  ok(source===start,'draft only')
  mode('time');set(qa('.a7-hours'),'12');checked(1,0.5);act('save')
  ok(source.includes('Tank DRAIN 1 0.5 4 6')&&source.includes('; keep')&&source.includes('Roof DRAIN 4 0.5 0 0'),'persist')
  stop()
  load('LID_CONTROLS','Roof')
  ok(!qa('.a7-drain')&&!field('layers.1.values.1')&&field('layers.1.values.0').parentElement.innerText.includes(units==='LPS'?'mm/h':'in/h'),'roof capacity only')
  stop()
 }
}
async function checkUsageAndUH(){
 let clipboard=''
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async x=>{clipboard=x}}})
 const series='[HYDROGRAPHS]\nTwo RG1\nTwo ALL SHORT 0.2 1 2 3 4 0\nTwo JAN SHORT 0.3 2 3 4 5 1\n'
 const base='[SUBCATCHMENTS]\nCourt RG1 Out 0.05 80 20 1\n[LID_CONTROLS]\nGarden RG\nGarden SURFACE 10 0.1 0.1 1 0\nGarden SOIL 20 0.5 0.1 0.05 1 5 2\n[LID_USAGE]\nCourt Garden 5 3 3 0 25 1\n[RAINGAGES]\nRG1 INTENSITY 1 1 TIMESERIES Rain\n'+series
 const gid=i=>lg('[data-lid="'+i+'"]'),value=i=>field('values.'+i)
 for(lang of ['zh','en'])for(const units of ['CMS','GPM']){
  source='[OPTIONS]\nFLOW_UNITS '+units+'\n'+base
  const area=units==='CMS'?500:2178
  model=Inp.parse(source)
  load('LID_USAGE','Court')
  act('lid-split');size(qa('main'))
  ok(+value(3).value===area/5&&value(3).disabled&&value(6).disabled&&value(0).disabled,'divide by existing count')
  set(value(2),'7');ok(+value(3).value===area/7&&!qa('[data-act=save]').disabled,'change count')
  set(value(2),'0');ok(!value(3).value&&qa('[data-act=save]').disabled,'zero count locked')
  set(value(2),'5');act('lid-split');ok(!value(3).disabled&&value(3).value==='3'&&value(6).value==='25'&&value(7).value==='1','manual restore')
  stop()
  load('LID_GROUP','Court');pick('edit');pick('full')
  ok(gid(3).disabled&&+gid(3).value===area/5,'group by count')
  set(gid(2),'4');ok(+gid(3).value===area/4,'group change count')
  const origGroup=source;pick('save');ok(source===origGroup,'staged until OK');pick('commit')
  ok(model.rows('LID_USAGE')[0].join(' ')==='Court Garden 4 '+(area/4)+' 3 0 0 0','capture and return zero')
  const before=source
  load('HYDROGRAPHS','Two')
  const cell=(i,j)=>field('responses.'+i+'.args.'+j)
  async function menu(i,j,action,text=''){
    cell(i,j).dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,button:2}))
    const item=key=>q('.ie-point-menu7 [data-ptdo='+key+']')
    ok(!item('row')&&!item('insert')&&!item('delete')&&item(action),'fixed actions only')
    click(item(action))
    if(action==='paste'){q('.ie-point-menu7 textarea').value=text;click(item('apply'))}
    await tick()
  }
  const mouse=(el,shiftKey=false)=>el.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,button:0,shiftKey}))
  mouse(cell(0,3));mouse(cell(1,5),true)
  ok(document.querySelectorAll('.a7-hydro-grid .ie-point7').length===6,'initial losses rectangle')
  await menu(1,4,'copy')
  ok(clipboard==='3\t4\t0\r\n4\t5\t1','copy losses')
  await menu(1,4,'cut')
  ok(!cell(0,3).value&&!cell(1,5).value&&cell(0,0).value==='0.2','cut only losses')
  await menu(1,3,'paste',clipboard)
  ok(!cell(1,3).value&&qa('.a7-status').textContent.includes(lang==='en'?'rectangular':'等列数'),'overflow blocked')
  await menu(0,3,'paste',clipboard)
  ok(cell(1,5).value==='1'&&source===before,'restore losses')
  await menu(0,0,'paste','0.12\t1.5\t2\n0.14\t2.5\t3')
  ok(!qa('[data-act=save]').disabled&&cell(0,3).value==='3','R T K and losses independent')
  act('save')
  ok(source.includes('Two ALL SHORT 0.12 1.5 2 3 4 0')&&source.includes('Two JAN SHORT 0.14 2.5 3 4 5 1'),'hydrograph commit')
  stop()
 }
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
