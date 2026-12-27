"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='input72-',suffix='.local',dir=HERE))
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
html += ui('main.css') + ui('inp.css') + ui('editor7.css')+ui('arch7.css')+ui('channel7.css')+ui('advanced7.css')+ui('manage7.css')+ui('opt7.css')+ui('combine7.css') + '</style></head><body><dialog id="dialog"></dialog><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','combine7.js','arch7.js','channel7.js','opt7.js','editor7.js','advanced7.js','manage7.js']:
    html+='\n;'+ui(name)+'\n;'
for var,filename in [('lidBase','LID-Metric.inp'),('brook','Brookside.inp')]:
    html+='const '+var+'='+json.dumps((APP/'examples'/filename).read_text('utf8')).replace('<',r'\u003c')+';'
html += r"""

let lang,source,model,running=false,activeView=null,page='model',writes=0,n=0,step='',issue='',picker=null
const proof={zh:{},en:{}},calls=[]
const q=s=>document.querySelector(s),qa=s=>q('#advanced7 '+s),qe=s=>q('#fe7 '+s),qo=s=>q('#opt7 '+s)
const tick=()=>new Promise(resolve=>setTimeout(resolve,7))
window.addEventListener('error',e=>issue=e.message)
function ok(v,msg){
 if(!v||issue)throw Error([lang,step,n,msg,issue,qa('.a7-message')?.textContent,qe('.fe-status')?.textContent,qo('.o7-status')?.textContent].join(' '))
 n++
}
function record(items,description){
 for(const id of items){ok(!proof[lang][id],'duplicate '+id);proof[lang][id]=description}
}
function setup(s){ok(!q('dialog[open]'),'residual dialog');source=s;model=Inp.parse(source)}
function edit(s,refresh){ok(s!==source&&refresh,'edit');source=s;model=Inp.parse(s);writes++}
function toast(s,bad){if(bad)throw Error('toast '+s)}
function dataTab(s){throw Error('escaped to '+s)}
async function api(m,a){
 calls.push({m,...a})
 if(m==='combine7')return 'ticket'
 if(['editor7','pickInterface7','pickHot7'].includes(m))return picker
 throw Error(m)
}
function ready(x){return x&&x.isConnected&&!x.disabled&&!x.closest('[hidden],[inert]')&&x.getClientRects().length}
function click(x){
 const e=typeof x==='string'?q(x):x
 ok(ready(e),'button '+(typeof x==='string'?x:e?.outerHTML.slice(0,90)))
 e.click()
}
function set(el,v,mode){
 ok(ready(el),'can set '+(el?.dataset.field||el?.dataset.k||'?')+' '+v)
 el.value=v
 ok(el.value===String(v),'value '+v)
 el.dispatchEvent(new Event(mode||(el.tagName==='SELECT'?'change':'input'),{bubbles:true}))
}
const adv=k=>click(qa('[data-act='+k+']'))
const field=k=>qa('[data-field="'+k+'"]')
const put=(k,v)=>set(field(k),v)
const openAdv=(s,id='')=>{step=s+' '+id;ok(Flow7Advanced.open(s,id),'open');ok(qa('h2').textContent===(lang==='en'?'Advanced model editor':'高级模型编辑'),'language')}
const saved=(s,predicate)=>{const rows=model.rows(s);ok(rows.some(predicate),s+' '+JSON.stringify(rows).slice(0,180))}
function hideAdv(){
 adv('close')
 if(qa('.a7-confirm:not([hidden])'))adv('agree')
 ok(!q('#advanced7'),'closed')
}

const models={zh:{},en:{}}
function snap(key){ok(!(key in models[lang]),'duplicate '+key);models[lang][key]=source}
const fe=k=>click(qe('[data-act="'+k+'"]'))
const fv=k=>qe('[data-k="'+k+'"]')
const gridOK=(el,cls)=>ok(el.scrollWidth<=el.clientWidth+1,cls+' width '+el.scrollWidth+' / '+el.clientWidth)
const closeFe=()=>{fe('close');if(qe('.fe-ask:not([hidden])'))fe('discard');ok(!q('#fe7'),'closed')}
const dispatchEscape=dialog=>dialog.dispatchEvent(new Event('cancel',{cancelable:true,bubbles:true}))
async function options(){
 const opt=k=>qo('[data-opt="'+k+'"]'),action=k=>click(qo('[data-do="'+k+'"]')),tab=k=>click(qo('[data-tab="'+k+'"]'))
 const view=k=>ok(Flow7Options.open(k),'options '+k)
 const accept=()=>{
   if(!qo('.o7-review').hidden&&!qo('.o7-review input').checked)click(qo('.o7-review input'))
   action('save')
   ok(!q('#opt7'),'outer commit')
 }
 const row=(index,selector)=>qo('.o7-file[data-index="'+index+'"] '+selector)
 const child=()=>q('#o7-interface[open]'),editAt=n=>click(row(n,'[data-do=file-edit]'))
 const file=n=>row(n,'[data-file=path]').value
 const cf=(key)=>q('#o7-interface [data-do="iface-'+key+'"]'),button=k=>click(cf(k))
 const invalid=()=>cf('ok').disabled&&q('#o7-interface .o7-icheck.invalid')
 const path=()=>q('#o7-ipath')
 const kind=()=>q('#o7-kind')
 const direction=m=>q('#o7-interface [value='+m+']')
 const create=()=>action('file-new')
 const prior=brook+'\n[FILES]\nUSE HOTSTART prior.hsf ; hold A\nSAVE HOTSTART final.hsf ; hold B\n'
 step='FILES'
 setup(prior);view('FILES');gridOK(qo('.o7-body'),'options')
 editAt(0);ok(child()&&path().value==='prior.hsf'&&kind().value==='HOTSTART','initial edit')
 ok(cf('cancel').textContent===(lang==='en'?'Cancel':'取消'),'child lang')
 gridOK(child(),'child')
 set(path(),'temporary.hsf');button('cancel')
 ok(file(0)==='prior.hsf'&&source===prior&&qo('[data-do=save]').disabled,'escape child')
 create();ok(child()&&kind().value==='INFLOWS'&&direction('SAVE').disabled&&invalid(),'new inflows')
 set(path(),'upstream.dat');dispatchEscape(child());ok(!child()&&q('#opt7')&&file(1)==='final.hsf'&&!row(2,'input'),'child Escape')
 record([322],'在接口子窗修改后取消，接口行未变。另验新增后 Esc，只关闭子窗。')
 editAt(0)
 picker='data\\旧状态.hsf';button('browse');await tick()
 ok(calls.at(-1).m==='pickHot7'&&path().value===picker,'hot picker')
 picker=null;button('browse');await tick();ok(path().value==='data\\旧状态.hsf','picker cancel')
 set(path(),'final.hsf');ok(invalid(),'same as output')
 set(path(),'edited.hsf');click(direction('SAVE'));ok(invalid(),'two save states')
 click(direction('USE'));ok(path().value==='edited.hsf','per-direction path')
 button('ok')
 ok(file(0)==='edited.hsf'&&file(1)==='final.hsf'&&source===prior,'tentative only')
 record([70,321],'编辑已登记热启动，阻止同路径和重复 SAVE。确认仅写入父窗草稿，未动同类另一行。')
 action('close');action('cancel');ok(file(0)==='edited.hsf','retain')
 action('close');action('ok');ok(!q('#opt7')&&source===prior,'outer rollback')
 record([73],'子窗确定后，父窗选择继续编辑保留草稿，再放弃整窗，原 INP 逐字符未变。')
 view('FILES');editAt(0);set(path(),'edited.hsf');button('ok')
 create()
 for(const k of ['RAINFALL','RUNOFF','RDII','INFLOWS','OUTFLOWS']){
  set(kind(),k)
  ok(direction('SAVE').disabled===(k==='INFLOWS')&&direction('USE').disabled===(k==='OUTFLOWS'),'directions '+k)
 }
 ok(cf('browse').hidden,'save only')
 for(const bad of ['D:\\file.dat','x;abc.txt','abc?.dat','nul.txt','state.exe']){set(path(),bad);ok(invalid(),bad)}
 set(kind(),'INFLOWS');picker='data\\上游接口.dat';button('browse');await tick()
 ok(calls.at(-1).m==='pickInterface7'&&calls.at(-1).kind==='INFLOWS'&&path().value===picker,'inflow picker')
 button('ok');ok(file(2)===picker,'new staged');accept()
 ok(source.includes('hold A')&&source.includes('hold B')&&source.includes('final.hsf'),'annotations')
 view('FILES');ok(file(0)==='edited.hsf'&&file(1)==='final.hsf'&&file(2)===picker,'reopen changes')
 click(row(2,'[data-do=remove]'));accept()
 ok(Flow7Options.create(source).files.length===2,'delete single row')
 record([69,71,72,324],'新增上游接口并确定，保留两份热启动及行注释，重开核对三行。移除新增行再次确定只留两行。')
 setup(brook)
 view('GENERAL');click(opt('ALLOW_PONDING'));tab('DATES');set(opt('DRY_DAYS'),'4')
 tab('STEPS');set(opt('REPORT_STEP'),'00:03:00');tab('DYNAMIC');set(opt('MAX_TRIALS'),'12')
 set(opt('NORMAL_FLOW_LIMITED'),'FROUDE')
 tab('FILES');create();click(direction('SAVE'));set(path(),'start.hsf');button('ok')
 create();set(kind(),'OUTFLOWS');set(path(),'downstream.dat');button('ok')
 accept()
 view('GENERAL');ok(opt('ALLOW_PONDING').checked,'ponding')
 tab('DATES');ok(+opt('DRY_DAYS').value===4,'dry days')
 tab('STEPS');ok(opt('REPORT_STEP').value==='00:03:00','report')
 tab('DYNAMIC');ok(opt('MAX_TRIALS').value==='12'&&opt('NORMAL_FLOW_LIMITED').value==='FROUDE','wave')
 tab('FILES');ok(file(0)==='start.hsf'&&file(1)==='downstream.dat','2 outputs');action('close');snap('options')
 view('FILES');editAt(0);click(direction('USE'));set(path(),'start.hsf');button('ok')
 click(row(1,'[data-do=remove]'));accept();snap('restart')
 record([139],'常规允许积水、前期无雨四天、保存步长三分钟、动态波十二次迭代和 FROUDE、两项接口均已提交并重开。')
}

const weather=brook+'\n[TIMESERIES]\nDegrees 0 -2\nDegrees 2 1\nDegrees 4 4\n[TEMPERATURE]\nTIMESERIES Degrees ; keep inline\nWINDSPEED MONTHLY 1 1 1 1 1 1 1 1 1 1 1 1\n'
const packRows=['PLOWABLE 0.1 0.5 0 0.25 5 1 0.2','IMPERV 0.1 0.5 0 0.25 5 1 30','PERV 0.1 0.5 0 0.25 5 1 30']
const snowSource=weather.replace(/^(S1 .*?)$/m,'$1 SN').replace(/^(S2 .*?)$/m,'$1 PackB')+'\n[SNOWPACKS]\n'+['SN','PackB'].flatMap(n=>packRows.map(v=>n+' '+v)).join('\n')+'\n'
function weatherTests(){
 const type=v=>put('type',v),disabled=()=>qa('[data-act=save]').disabled
 setup(weather)
 openAdv('TEMPERATURE','TIMESERIES')
 type('NONE');ok(!disabled()&&qa('.a7-plan').textContent.includes(lang==='en'?'No temperature':'不写入'),'none preview')
 type('TIMESERIES');ok(field('values.0').value==='Degrees'&&disabled(),'restore temperature')
 type('NONE');adv('save');adv('decline');ok(source===weather,'declined')
 hideAdv();ok(source===weather,'cancel')
 openAdv('TEMPERATURE','TIMESERIES');type('NONE');adv('save');adv('agree')
 ok(!model.rows('TEMPERATURE').some(r=>r[0]==='TIMESERIES'||r[0]==='NONE')&&model.rows('TEMPERATURE').length===1&&source.includes('keep inline'),'remove one source')
 ok(field('type').value==='NONE'&&disabled(),'new blank source')
 hideAdv()
 ok(model.rows('TIMESERIES').filter(r=>r[0]==='Degrees').length===3,'keep data')
 openAdv('TEMPERATURE');adv('temp-source');ok(field('type').value==='NONE','reopen no data')
 type('TIMESERIES');put('values.0','Degrees');adv('save')
 saved('TEMPERATURE',r=>r.join(' ')==='TIMESERIES Degrees');hideAdv()
 for(const blocked of [
   weather.replace('TIMESERIES Degrees ; keep inline','FILE "weather.dat"').replace('WINDSPEED MONTHLY 1 1 1 1 1 1 1 1 1 1 1 1','WINDSPEED FILE'),
   weather.replace('TIMESERIES Degrees ; keep inline','FILE "weather.dat"').replace('CONSTANT 0','TEMPERATURE'),
   weather.replace('TIMESERIES Degrees ; keep inline','FILE "weather.dat"').replace('CONSTANT 0','FILE 1 1 1 1 1 1 1 1 1 1 1 1'),
   weather.replace('TIMESERIES Degrees ; keep inline','TIMESERIES Degrees\nFILE "weather.dat"'),snowSource]){
  setup(blocked);openAdv('TEMPERATURE');type('NONE')
  ok(disabled()&&qa('.a7-preview').dataset.state==='bad','dependent source or snow')
  hideAdv();ok(source===blocked,'retain dependent')
 }
 setup(weather.replace('TIMESERIES Degrees ; keep inline','FILE "climate.dat"'))
 openAdv('TEMPERATURE','FILE');type('NONE');adv('save');adv('agree');hideAdv()
 ok(!source.includes('climate.dat')&&source.includes('WINDSPEED MONTHLY'),'retained wind, detached file')
 record([191],'无数据只移除时序或 FILE 气温来源，时序、独立风速和注释保留。重开恢复来源，拦截外部依赖、启用融雪的在用积雪组和重复来源。')
 openAdv('EVAPORATION','CONSTANT')
 type('MONTHLY');put('values.0','1.2');adv('copy-month');put('values.6','2.175');adv('save')
 adv('new');type('DRY_ONLY');put('values.0','YES');adv('save');hideAdv()
 openAdv('TEMPERATURE','WINDSPEED');put('values.0','5.25');adv('copy-month');put('values.1','3.4');adv('save');hideAdv()
 openAdv('EVAPORATION','MONTHLY')
 ok(field('values.6').value==='2.175'&&field('values.7').value==='1.2','monthly evaporation')
 hideAdv();openAdv('TEMPERATURE','WINDSPEED');ok(field('values.1').value==='3.4'&&field('values.2').value==='5.25','monthly wind')
 ok(!qa('[data-field=type] option[value=NONE]'),'no accidental deletion of wind')
 hideAdv();snap('climate')
 record([147],'重开核对月蒸发 1.2 和七月 2.175、仅干期、月风速 5.25 和二月 3.4。无气温数据不写温度零值。')
 setup(snowSource);openAdv('SNOWPACKS','SN');put('snow.0.values.6','0.55')
 adv('snow-add');put('snow.3.values.0','12.5')
 for(const [i,v] of ['0.1','0.2','0.15','0.05','0.4'].entries())put('snow.3.values.'+(i+1),v)
 ok(disabled(),'no snow destination')
 put('snow.3.values.6','S1');ok(disabled(),'same pack')
 put('snow.3.values.6','S2');ok(!disabled()&&qa('[data-snow-total]').textContent.includes('90%'),'valid snow')
 put('snow.3.values.1','0.3');ok(disabled()&&qa('[data-snow-total]').dataset.invalid==='true','110%')
 put('snow.3.values.1','0.1');adv('save');hideAdv();openAdv('SNOWPACKS','SN')
 ok(field('snow.0.values.6').value==='0.55'&&field('snow.3.values.6').value==='S2'&&field('snow.3.values.0').value==='12.5','restore snow')
 saved('SNOWPACKS',r=>r.join(' ')==='SN REMOVAL 12.5 0.1 0.2 0.15 0.05 0.4 S2')
 hideAdv();snap('snow')
 record([197],'检查可清扫比例、清运阈值和五项分配，拦截 110% 和错误接收区，提交 90% 分配后重开核对 S2。')
}
function notes(){
 const expected='Pond north\n; 2026 / B\n[Field note]\n中文说明'
 const cases=[['TIMESERIES','Storm',925],['CURVES','Grade',257],['PATTERNS','Week',677]]
 for(const [s,id,num] of cases){
  step=s
  const old=brook+'\n[CURVES]\n; initial\nGrade STORAGE 0 10\nGrade 2 15\n[PATTERNS]\n; saved\nWeek DAILY 1 1 1 1 1 1 1\n'
  const advanced=s==='PATTERNS',start=()=>advanced?openAdv(s,id):ok(Flow7Editor.open(s,id),'series')
  const desc=()=>advanced?field('description'):fv('notes')
  const press=()=>click(q('dialog[open] [data-note72]'))
  const pane=()=>q('#note72[open]'),area=()=>q('#note72 textarea'),btn=k=>q('#note72 [data-note-action='+k+']')
  const close=()=>advanced?hideAdv():closeFe()
  setup(old);start()
  const before=desc().value
  press();ok(pane()&&area().value===before,'seed')
  gridOK(pane(),'notes');ok(btn('ok').textContent===(lang==='en'?'OK':'确定'),'lang')
  set(area(),'Discard');dispatchEscape(pane())
  ok(!pane()&&desc().value===before&&source===old,'escape')
  press();set(area(),'Ignore');click(btn('cancel'));ok(desc().value===before,'child cancel')
  press();set(area(),'汉'.repeat(314));ok(btn('ok').disabled,'UTF8 line limit')
  click(btn('clear'));ok(!area().value&&!btn('ok').disabled,'clear')
  click(btn('reset'));ok(area().value===before,'restore')
  set(area(),expected);click(btn('ok'))
  ok(desc().value===expected&&source===old,'parent draft only')
  close();ok(source===old,'parent cancellation')
  start();press();set(area(),expected);click(btn('ok'))
  if(advanced){
    put('values.1','1.5');put('values.2','0.5');adv('save');hideAdv()
  }else{click(qe('.fe-ack input'));fe('apply')}
  ok(source.includes('; [Field note]')&&source.includes('; ; 2026 / B')&&!model.sections().includes('FIELD NOTE'),'injection safe')
  start();ok(desc().value===expected,'notes recovery '+desc().value)
  press();ok(area().value===expected,'popup read');click(btn('cancel'))
  if(advanced){
   ok(field('values.1').value==='1.5'&&field('values.2').value==='0.5'&&qa('.a7-pattern small').textContent.includes('1'),'daily')
   put('values.1','-1');ok(qa('[data-act=save]').disabled,'bad factor')
   record([179],'保存七日模式和多行说明，重开核对周一 1.5 与周二 0.5，图示均值 1，负倍数阻止提交。')
  }
  close();record([num],s+' 说明子窗检查清空、恢复、字节上限、Esc、取消和确定。父窗放弃不写入，保存后重开核对含分号、方括号与中文的四行。')
  snap(s.toLowerCase())
 }
 step='TITLE'
 setup(brook)
 const title='Field test 72\nState 2\nLine three\nDo not print line four'
 ok(Flow7Editor.open('TITLE'));set(fv('notes'),title)
 click(fv('use'));ok(qe('.fe-print').textContent==='Field test 72','header')
 ok(qe('.fe-summary pre').textContent===title.split('\n').slice(0,3).join('\n'),'preview 3')
 fe('apply')
 ok(Flow7Editor.header()==='Field test 72','header selected')
 ok(Flow7Editor.open('TITLE'));ok(fv('notes').value===title&&fv('use').checked,'reopen')
 snap('title')
 click(fv('use'));fe('apply');ok(Flow7Editor.header()===null&&source.includes(title),'clear only print flag')
 record([176],'四行标题说明中选第一行作页眉，保存重开核对原文与勾选，预览前三行，取消页眉单独保存后四行不变。')
}
function hydro(){
 const sample=brook+'\n[HYDROGRAPHS]\nBlock RG1\nBlock ALL SHORT 0.12 0.2 1.1 2.4 0.5 0.25\nBlock ALL MEDIUM 0.06 0.5 1.5\n[RDII]\nJ1 Block 0.02\n'
 setup(sample);openAdv('HYDROGRAPHS','Block')
 const month=()=>qa('[data-month72]'),summary=()=>qa('[data-month-summary]').textContent
 ok(summary().includes('0.18'),'default sum')
 set(month(),'JUL','change')
 ok(summary().includes('ALL')&&summary().includes('0.18'),'inherited')
 click(qa('[data-act=month-add][data-speed=SHORT]'))
 ok(field('responses.2.period').value==='JUL'&&field('responses.2.args.5').value==='0.25','clone')
 ok(month().selectedOptions[0].textContent.includes('*'),'month star')
 put('responses.2.args.0','0.95');ok(qa('[data-act=save]').disabled,'R max')
 put('responses.2.args.0','0.17');put('responses.2.args.5','2.5')
 ok(qa('[data-act=save]').disabled,'initial > maximum')
 put('responses.2.args.5','0.5');put('id','Block_New');adv('save');hideAdv()
 saved('RDII',r=>r[1]==='Block_New');saved('HYDROGRAPHS',r=>r.join(' ')==='Block_New JUL SHORT 0.17 0.2 1.1 2.4 0.5 0.5')
 openAdv('HYDROGRAPHS','Block_New');set(month(),'JUL','change')
 ok(summary().includes('0.23')&&summary().includes('ALL'),'monthly effective')
 click(qa('[data-act=month-jump][data-speed=SHORT]'));ok(document.activeElement===field('responses.2.args.0'),'jump')
 set(month(),'AUG','change');ok(summary().includes('0.18'),'other months preserved')
 hideAdv();snap('rtk')
 record([210],'将全年短响应含三项初损复制到七月，更改后重开核对 R 合计七月 0.23、八月 0.18，改名联动 RDII。超限初损和总 R 被拦截。')
}
async function run(){
 for(lang of ['zh','en']){await options();weatherTests();notes();hydro()}
 return {...proof,width:innerWidth,n,writes,models}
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
                elif n>250:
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
thread.Join(45000)
if not results or results[0].get('error'):
    print(json.dumps(results,ensure_ascii=False));sys.exit(1)
result=results[0]
print(wd.name)
models=result.pop('models')
assert models['zh']==models['en']
for name,body in models['zh'].items():
    with (wd/(name+'.inp')).open('x',encoding='utf8') as f:f.write(body)
assert result['zh']==result['en'] and len(result['zh'])>0
with (wd/'controls.json').open('x',encoding='utf8')as f:
    json.dump(result,f,indent=2,ensure_ascii=False,sort_keys=True)
print(json.dumps({'run':wd.name,'controls':len(result['zh']),'width':result['width'],'checks':result['n'],'writes':result['writes']}))
