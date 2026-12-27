"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='inp-all-dom-',suffix='.local',dir=HERE))
example=(APP/'examples/WaterQuality.inp').read_text('utf8')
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
html += 'const garden=' + json.dumps((APP/'examples/RainGarden.inp').read_text('utf8')).replace('<',r'\u003c') + ';'
html += r"""

window.addEventListener('error',e=>{window.problem=e.message+' @ '+e.lineno})
let lang,source,running=false,activeView=null,snapshots=[],mock=null
function edit(next,refresh){if(!refresh||next===source)throw Error('edit contract');snapshots.push(source);source=next}
async function api(m,a){if(m==='pickInterface7'&&a.kind==='CLIMATE')return mock;throw Error(m)}
const tick=()=>new Promise(resolve=>setTimeout(resolve,4))
function dataTab(s){window.last=s}
async function run(){
 let n=0
 const counts={}
 for(const language of ['zh','en']){
 lang=language;source=original
const get=s=>document.querySelector('#advanced7 '+s)
const ok=(v,label='')=>{if(!v)throw Error('check '+n+' '+label+' '+(window.problem||''));n++}
const click=s=>{const el=get(s);ok(el&&!el.disabled,s);el.click();if(window.problem)throw Error(window.problem)}
const act=x=>click('[data-act="'+x+'"]')
const field=k=>get('[data-field="'+k+'"]')
const change=(k,v)=>{const el=field(k);ok(el,k);el.value=v;ok(el.value===v,'value '+v);el.dispatchEvent(new Event(el.nodeName==='SELECT'?'change':'input',{bubbles:true}));if(window.problem)throw Error(window.problem)}
const tab=k=>click('[data-tab="'+k+'"]')
const saved=source
const layout=()=>{for(const s of ['.a7-scroll','.a7-preview','.a7-middle','.a7-body','footer']){const e=get(s);ok(e.scrollWidth<=e.clientWidth+3,s+' '+e.scrollWidth+' '+e.clientWidth)}}
ok(Flow7Advanced.open())
ok(!Flow7Advanced.open())
layout()
change('when.0.value','0.25')
act('add-when')
change('when.1.lhs.type','SIMULATION')
change('when.1.lhs.attr','CLOCKTIME')
change('when.1.value','08:45:00')
act('add-no')
change('no.0.args.0','CLOSED')
change('id','test')
change('priority','4')
layout()
ok(source===saved)
tab('TREATMENT')
act('decline')
ok(field('id').value==='test')
act('save')
ok(source.includes('RULE test'))
ok(snapshots[0]===saved)
tab('TREATMENT')
layout()
change('expr','EXP(')
ok(get('[data-act=save]').disabled)
change('expr','0.1')
act('save')
ok(source.includes('TSS R = 0.1'))
tab('AQUIFERS')
;['AQ','0.5','0.1','0.3','10','10','12','0.35','3','0.15','10','14','0.25'].forEach((v,i)=>change('values.'+i,v))
layout()
act('save')
tab('GROUNDWATER')
;['23','0.01','1','0','1','0','0'].forEach((v,i)=>change('values.'+(i+3),v))
layout()
act('save')
ok(source.includes(' 0 0 *'))
tab('GWF')
change('expr','0.001*')
click('[data-token="KS"]')
act('save')
ok(source.includes('LATERAL 0.001*KS'))
tab('HYDROGRAPHS')
;['0.15','0.5','1.5'].forEach((v,i)=>change('responses.0.args.'+i,v))
layout()
ok(get('.a7-curve svg'))
act('save')
tab('RDII');change('area','0.15');act('save')
tab('HYDROGRAPHS');change('id','RainOne');act('save')
ok(source.includes('J1 RainOne 0.15'))
act('delete');ok(!/(已移除|Removed)/.test(get('.a7-status').textContent))
tab('ADJUSTMENTS');change('type','RAINFALL');change('values.0','1.2');act('copy-month')
layout()
act('save')
tab('REPORT')
const reportIndex=Flow7Advanced.create(source).table.REPORT.findIndex(q=>q.tag==='NODES')
click('[data-index="'+reportIndex+'"]')
change('scope','SOME');click('[data-report-id="J2"]')
act('save')
ok(source.includes('NODES J2'))
click('[data-category="INFLOWS"]')
tab('PATTERNS')
change('id','BusinessHours');change('type','HOURLY');change('values.8','1.5')
layout()
ok(get('.a7-pattern rect'))
act('save')
ok(!field('description').value,'initial description')
change('description','Weekday factor')
act('save')
ok(source.includes('; Weekday factor'),'pattern comment')
tab('INFLOWS')
change('id','J3');change('values.2','3.5');change('pattern','BusinessHours')
layout()
act('save')
ok(source.includes('J3 FLOW "" FLOW 1 1 3.5 BusinessHours'))
tab('DWF')
change('id','J2');change('average','1.5');change('values.1','BusinessHours')
layout()
act('save')
tab('POLLUTANTS')
act('new')
change('values.0','COD');change('values.2','1.5');change('values.7','TSS');change('values.8','0.5')
layout()
act('save')
tab('LANDUSES')
act('new');change('values.0','Park');change('values.1','10');change('values.2','0.5')
act('save')
tab('COVERAGES')
act('pair-add');change('pairs.1.amount','30');ok(get('[data-act=save]').disabled)
change('pairs.0.amount','70')
layout()
act('save')
ok(source.includes('S1 Park 30'))
tab('LOADINGS')
change('pairs.0.amount','0.1')
act('save')
tab('BUILDUP')
change('id','Park');change('values.0','1');change('values.1','0.4')
layout()
act('save')
tab('WASHOFF')
act('new');change('id','Park');change('values.0','40')
layout()
act('save')
ok(source.includes('Park TSS EMC 40'))
tab('TEMPERATURE')
change('type','WINDSPEED');change('values.0','4.5');act('copy-month');layout();act('save')
ok(source.includes('WINDSPEED MONTHLY 4.5 4.5'))
tab('EVAPORATION')
change('type','MONTHLY');change('values.0','1.7');act('copy-month');layout();act('save')
ok(source.includes('MONTHLY 1.7 1.7'))
tab('SNOWPACKS')
change('id','SN')
for(let j=0;j<3;j++){
 const row=['0.1','0.5','0','0.25','5','1',j?'30':'0.2']
 row.forEach((v,i)=>change('snow.'+j+'.values.'+i,v))
}
act('snow-add')
change('snow.3.values.0','10');change('snow.3.values.1','0.3');change('snow.3.values.5','0.4')
ok(get('[data-act=save]').disabled)
change('snow.3.values.5','0')
layout()
act('save')
ok(source.includes('SN REMOVAL 10 0.3 0 0 0 0'))
click('[data-category="LID_CONTROLS"]')
for(const k of ['RB','RD','VS','PP','BC','GR','IT','RG']){
 change('type',k);layout()
 ok(get('.a7-depth'),'depth')
}
change('id','Meadow')
;[['150','0.1','0.1','1','0'],['450','0.45','0.24','0.1','10','10','60']].forEach((row,i)=>row.forEach((v,j)=>change('layers.'+i+'.values.'+j,v)))
ok(get('.a7-depth').textContent.includes('150 mm'))
act('save')
ok(source.includes('Meadow RG'))
tab('LID_USAGE')
change('values.0','S1')
change('values.3','9999999');change('values.4','10')
ok(get('[data-act=save]').disabled)
change('values.3','40');change('values.2','2');change('values.6','50')
ok(get('.a7-lid-live').textContent.includes('80 m²'))
layout()
act('save')
ok(source.includes('S1 Meadow 2 40 10 0 50 0'))
tab('LID_CONTROLS')
change('id','West')
ok(get('.a7-plan').textContent.includes('S1 West'))
act('save')
ok(source.includes('S1 West 2 40 10 0 50 0'))
act('delete')
ok(source.includes('West SOIL'))
tab('PATTERNS')
act('delete')
ok(!/(已移除|Removed)/.test(get('.a7-status').textContent))
tab('CONTROLS')
act('delete');act('decline')
ok(source.includes('RULE test'))
act('delete');act('agree');ok(!source.includes('RULE test'))
act('close')

 ok(!document.getElementById('advanced7'),'closed')
 ok(Flow7Advanced.open('TEMPERATURE'))
 act('new');change('type','ADC');act('adc-natural')
 ok(field('values.1').value==='0.35','EPA ADC')
 act('adc-full')
 ok(field('values.8').value==='1','no depletion');act('save')
 act('new');change('type','FILE');mock='data\\weather file.dat';act('climate-pick');await tick()
 ok(field('values.0').value===mock,'climate browse')
 act('reset');tab('ADJUSTMENTS');act('adjust-reset');act('adjust-clear');act('decline')
 ok(Inp.parse(source).rows('ADJUSTMENTS').length>0,'keep')
 act('adjust-clear');act('agree')
 ok(!Inp.parse(source).rows('ADJUSTMENTS').length,'clear all')
 tab('REPORT')
 const idx=Flow7Advanced.create(source).table.REPORT.findIndex(x=>x.tag==='NODES')
 click('[data-index="'+idx+'"]')
 const filter=get('.a7-filter')
 filter.value='J1';filter.dispatchEvent(new Event('input',{bubbles:true}))
 act('report-plus');ok(get('[data-report-id=J10]').checked,'add matches')
 act('report-minus');ok(!get('[data-report-id=J10]').checked,'remove matches')
 act('reset')
 tab('LANDUSES');act('land-wash');ok(get('[data-field="target"]'),'washoff jump')
 tab('PATTERNS')
 act('pattern-paste')
 get('.a7-factors textarea').value='1,1'
 act('pattern-fill');ok(field('values.8').value==='1.5','short rejected')
 get('.a7-factors textarea').value=Array(24).fill('0.75').join('\t')
 act('pattern-fill');ok(field('values.8').value==='0.75','paste all')
 act('reset')
 tab('LID_CONTROLS');act('new')
 change('type','RB')
 change('layers.0.values.0','36')
 get('.a7-hours').value='12';act('drain-calc');act('drain-use')
 ok(field('layers.1.values.0').value==='1'&&field('layers.1.values.1').value==='0.5','drain example')
 act('reset');act('close')
 source=garden
 ok(Flow7Advanced.open('LID_USAGE','S6'))
 act('lid-name');ok(field('values.8').value==='LID_S6_Garden_1.txt','unique suggested')
 act('lid-clear');ok(field('values.8').value==='','clear')
 act('lid-full');ok(field('values.2').value==='1'&&field('values.6').value==='0','full placement')
 act('reset');act('lid-group')
 const lg=s=>document.querySelector('#lidGroup7 '+s)
 const lgclick=k=>{const b=lg('[data-lg="'+k+'"]');ok(b&&!b.disabled,k+' '+lg('[role=status]')?.textContent);b.click()}
 const val=(i,v)=>{const x=lg('[data-lid="'+i+'"]');ok(x,'slot '+i);x.value=v;x.dispatchEvent(new Event('input',{bubbles:true}))}
 const stats=()=>Flow7Advanced.lidGroup(source,'S6',lang==='en')
 ok(lg('#lgzone').value==='S6','group selection')
 ok(stats().occupied===1200&&stats().capture===60,'original totals')
 const originalGroup=source
 lgclick('edit');val(2,'4');val(6,'45');lgclick('save')
 ok(source===originalGroup&&lg('[data-lg=mode]').disabled,'staged edit without commit')
 lgclick('copy');val(6,'10');val(3,'100');lgclick('save')
 ok(source===originalGroup&&lg('.lglist').querySelectorAll('article').length===2,'staged duplicate')
 lgclick('close');lgclick('stay');ok(lg('.lglist').querySelectorAll('article').length===2,'preserve staged group')
 lgclick('close');lgclick('confirm')
 ok(source===originalGroup&&!document.querySelector('#lidGroup7'),'cancel all staged')
 Flow7Advanced.open('LID_GROUP','S6');lgclick('mode')
 ok(lg('[data-lg=commit]').hidden,'instant mode')
 lgclick('edit')
 val(2,'4');val(6,'45')
 for(const s of ['.lgbody','.lglist','.lgform','footer']){
   const a=lg(s);ok(a.scrollWidth<=a.clientWidth+2,'group '+s)
 }
 lgclick('save')
 ok(stats().occupied===600&&stats().capture===45,'edited')
 lgclick('copy');val(6,'60')
 ok(lg('[data-lg=save]').disabled,'overcapture')
 val(6,'10');val(3,'100');lgclick('save')
 ok(stats().capture===55&&stats().occupied===1000&&stats().items.length===2,'copy as new')
 lgclick('edit');lgclick('full')
 ok(lg('[role=status]').classList.contains('lgbad'),'full with another placement blocked')
 lgclick('cancel')
 const prior=source;lgclick('remove');lgclick('stay');ok(source===prior,'cancel removal')
 lgclick('remove');lgclick('confirm')
 ok(stats().capture===10&&stats().occupied===400,'remove exact record')
 ok(Flow7Advanced.lidGroup(source,'S2').occupied===720,'other group unaffected')
 lgclick('add');val(2,'2');val(3,'40');val(4,'8');val(6,'40');lgclick('save')
 ok(stats().items.length===2&&stats().occupied===480&&stats().capture===50,'add')
 lgclick('edit');val(3,'800')
 const zone=lg('#lgzone');zone.value='S2';zone.dispatchEvent(new Event('change',{bubbles:true}));lgclick('stay')
 ok(zone.value==='S6','stay on unsaved')
 lgclick('cancel');lgclick('confirm')
 lgclick('edit');val(3,'25')
 source+='\n; updated'
 lgclick('save')
 ok(lg('[role=status]').classList.contains('lgbad')&&stats().occupied===480,'reject stale')
 lgclick('close');lgclick('confirm')
 ok(!document.querySelector('dialog[open]'),'close')
 counts[language]={checks:n-(counts.zh?.checks||0),edits:snapshots.length-(counts.zh?.edits||0)}
 }
 return {width:innerWidth,counts,checks:n}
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
