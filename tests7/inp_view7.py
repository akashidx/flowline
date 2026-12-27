"""Optional offline DOM smoke check, run with the Windows project Python and pywebview installed.
No browser automation, native clicks, shell, network, or file writes to the app.
A fresh WebView2 data directory lives under tests7/inp-view-*.local.
"""
import base64, json, os, sys, tempfile, traceback
from pathlib import Path
import clr, webview
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app'
LIB=Path(webview.__file__).parent/'lib'
for dll in ('System.Windows.Forms','System.Drawing',*(str(LIB/('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms'))):
    clr.AddReference(dll)
from System.Drawing import Size
from System.Threading import Thread, ThreadStart, ApartmentState
from System.Windows.Forms import Form, DockStyle, Application, Timer, FormStartPosition
from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties
from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
from System.IO import MemoryStream
from System import Convert
def ui(f):
    return (APP/'ui'/f).read_text('utf8')
example=(APP/'examples/WaterQuality.inp').read_text('utf8')
header="""<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; img-src data:"><style>"""
body="""</style></head><body><main id="behind"></main><script>
let lang='zh',source=__INP__,running=false,snapshots=[]
function edit(next,refresh){if(!refresh)throw Error('view must refresh');snapshots.push(source);source=next}
let activeView=null
function dataTab(s){document.querySelector('#behind').textContent=s}
</script>""".replace('__INP__',json.dumps(example))
script=header+ui('main.css')+ui('inp.css')+ui('advanced7.css')+body
for f in ('inp.js','advanced7.js'):
    script+='<script>'+ui(f)+'</script>'
script+='<script>'+r"""
window.addEventListener('error',e=>{window.problem=e.message+' @ '+e.lineno})
window.check=function(){
let n=0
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
act('delete');ok(!get('.a7-status').textContent.includes('已移除'))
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
ok(!get('.a7-status').textContent.includes('已移除'))
tab('CONTROLS')
act('delete');act('decline')
ok(source.includes('RULE test'))
act('delete');act('agree');ok(!source.includes('RULE test'))
act('close')
lang='en'
ok(Flow7Advanced.open('TREATMENT'))
layout()
ok(get('.a7-title').textContent==='Treatment')
change('expr','5.5')
const baseline=source
act('close');act('agree')
ok(source===baseline)
ok(Flow7Advanced.open('CONTROLS'))
change('when.0.value','0.22')
act('add-when');change('when.1.as','VARIABLE');change('when.1.lhs.attr','HEAD');change('when.1.rhs.attr','HEAD');change('when.1.rhs.id','J2')
act('add-no');change('no.0.args.0','CLOSED')
layout()
return {checks:n,edits:snapshots.length,width:innerWidth,language:lang,problem:window.problem||''}
}
</script></body></html>"""
properties=[]
def run():
    try:
        folder=Path(tempfile.mkdtemp(prefix='inp-view-',suffix='.local',dir=ROOT))
        os.environ['WEBVIEW2_USER_DATA_FOLDER']=str(folder)
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"'
        os.environ['PATH']=str(LIB/'runtimes/win-x64/native')+os.pathsep+os.environ['PATH']
        form=Form()
        form.Text='Isolated model tests'
        form.ShowInTaskbar=False
        form.Opacity=0.0
        form.ClientSize=Size(840,617) if '--small' in sys.argv else Size(1280,785)
        view=WebView2()
        view.Dock=DockStyle.Fill
        c=CoreWebView2CreationProperties()
        c.UserDataFolder=str(folder)
        view.CreationProperties=c
        form.Controls.Add(view)
        state=[None]
        def start(sender,args):state[0]=view.EnsureCoreWebView2Async(None)
        form.Shown+=start
        timer=Timer()
        timer.Interval=95
        step=[0,0]
        def done(obj):
            properties.append(obj)
            timer.Stop()
            form.Close()
        cache=[]
        def tick(sender,event):
            try:
                step[1]+=1
                if step[1]>240:return done({'error':'timed out','at':step[0]})
                job=state[0]
                if job is None or not job.IsCompleted:return
                if job.IsFaulted:raise Exception(str(job.Exception))
                if step[0]==0:
                    view.NavigateToString(script)
                    step[0]=1
                    return
                if step[0]==1:
                    if step[1]<14:return
                    state[0]=view.ExecuteScriptAsync("(()=>{try{return window.check()}catch(e){return {error:e.message,stack:e.stack,problem:window.problem}}})()")
                    step[0]=2
                    return
                if step[0]==2:
                    result=json.loads(job.Result)
                    cache.append(result or {'error':'empty'})
                    if '--preview' not in sys.argv:return done(cache[0])
                    stream=MemoryStream()
                    cache.append(stream)
                    state[0]=view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream)
                    step[0]=3
                    return
                if step[0]==3:
                    print('preview='+Convert.ToBase64String(cache[1].ToArray()))
                    return done(cache[0])
            except Exception:return done({'error':traceback.format_exc()})
        timer.Tick+=tick
        timer.Start()
        Application.Run(form)
        view.Dispose()
        form.Dispose()
    except Exception:properties.append({'error':traceback.format_exc()})
thread=Thread(ThreadStart(run))
thread.SetApartmentState(ApartmentState.STA)
thread.Start()
thread.Join(35000)
print(json.dumps(properties))
if not properties or properties[0].get('error') or properties[0].get('problem'):sys.exit(1)
