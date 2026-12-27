"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='verified-',suffix='.local',dir=HERE))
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
const fixture=original.replace(/CONSTANT 0\b/,'TIMESERIES Climate\nRECOVERY Month\nDRY_ONLY NO')+
'\n[TIMESERIES]\nClimate 0:00 1\nClimate 1:00 2\n[CONTROLS]\nRULE Test\nIF NODE J1 DEPTH > 0.15\nTHEN CONDUIT P1 STATUS = CLOSED\n[TREATMENT]\nJ1 TSS R = 0.1\n[AQUIFERS]\nAQ 0.5 0.1 0.3 10 10 12 0.35 3 0.15 10 14 0.25\n[GROUNDWATER]\nS1 AQ J1 23 0.01 1 0 1 0 0 *\n[GWF]\nS1 LATERAL 0.001*KS\n[HYDROGRAPHS]\nGroup RG1\nGroup ALL SHORT 0.15 0.5 1.5\n[RDII]\nJ1 Group 0.15\n[PATTERNS]\nMonth MONTHLY 1 1 1 1 1 1 1 1 1 1 1 1\n[INFLOWS]\nJ2 FLOW Climate FLOW 1 1 3 Month\n[LOADINGS]\nS1 TSS 0.1\n[TEMPERATURE]\nTIMESERIES Climate\n[ADJUSTMENTS]\nRAINFALL 1 1 1 1 1 1 1 1 1 1 1 1\n[SNOWPACKS]\nSN PLOWABLE 0.1 0.5 0 0.25 5 1 0.2\nSN IMPERV 0.1 0.5 0 0.25 5 1 30\nSN PERV 0.1 0.5 0 0.25 5 1 30\n'
const seriesTest=fixture+'\n[CURVES]\nSh STORAGE 0 12\nSh 1 25\n'
function advancedCases(){
 const cases=[
  [82,83,'AQUIFERS','values.4','17'],
  [238,239,'CONTROLS','when.0.value','0.207'],
  [288,289,'GROUNDWATER','values.3','25'],
  [314,315,'GWF','expr','0.007*KS'],
  [368,369,'INFLOWS','values.2','3.274'],
  [373,374,'LOADINGS','pairs.0.amount','0.312'],
  [377,378,'LANDUSES','values.1','14'],
  [674,675,'PATTERNS','values.0','1.36'],
  [679,680,'POLLUTANTS','values.2','0.886'],
  [848,849,'SNOWPACKS','snow.0.values.0','0.305'],
  [882,883,'COVERAGES','pairs.0.amount','93'],
  [961,962,'TREATMENT','expr','0.224'],
  [969,970,'HYDROGRAPHS','responses.0.args.0','0.161'],
  [231,232,'ADJUSTMENTS','values.0','1.33'],
  [396,397,'LID_CONTROLS','layers.0.values.0','213'],
  [489,490,'LID_USAGE','values.3','92']
 ]
 for(const [save,cancel,section,key,v] of cases){
  const text=section.startsWith('LID_')?lidBase:fixture,baseWrites=writes
  setup(text);openAdv(section);put(key,v)
  ok(!qa('[data-act=save]').disabled,'draft '+key)
  adv('close');adv('decline')
  ok(field(key).value===v&&source===text,'keep')
  adv('close');adv('agree')
  ok(!q('#advanced7')&&writes===baseWrites&&source===text,'discard '+section)
  record([cancel],section+' 改值后关闭，先留在草稿，再确认放弃，原模型逐字符不变')
  openAdv(section);put(key,v);adv('save')
  ok(source!==text&&writes===baseWrites+1&&model.rows(section).some(a=>a.join(' ').includes(v)),'commit '+section)
  hideAdv();openAdv(section)
  ok(field(key).value===v,'saved field '+field(key).value+' expected '+v)
  if(section==='GWF'){
   const startGwf=source
   put('expr','');adv('save');adv('decline')
   ok(startGwf===source&&field('expr').value==='','clear cancelled')
   adv('save');adv('agree')
   ok(model.rows('GWF').length===0&&model.rows('GROUNDWATER').length===1,'standard restored, groundwater retained')
  }
  hideAdv()
  record([save],section+' 应用 '+key+' = '+v+'，检查 INP 及重开后的字段。按记录提交')
  if(save===231)record([228],'按月降雨修正写回并重开检查首月系数')
  if(save===848)record([851],'PLOWABLE 最低融化率写入 0.305，重开读取')
  if(save===396)record([407],'RG SURFACE 深度写入 213，重开读取')
 }
 setup(lidBase)
 for(const [id,k,key,value] of [[418,'LID5','PAVEMENT','132'],[428,'LID3','SOIL','151'],[443,'LID4','STORAGE','301'],[460,'LID3','DRAINMAT','31']]){
  openAdv('LID_CONTROLS',k)
  const d=Flow7Advanced.create(source),j=d.table.LID_CONTROLS.findIndex(v=>v.tag===k)
  const i=d.draft('LID_CONTROLS',j).layers.findIndex(x=>x.kind===key)
  put('layers.'+i+'.values.0',value);adv('save')
  saved('LID_CONTROLS',r=>r[0]===k&&r[1]===key&&r[2]===value)
  hideAdv()
  record([id],key+' 对应层首项写成 '+value+'，检查所属设施与层')
 }
 openAdv('LID_USAGE','S1');put('values.7','1');adv('save');hideAdv()
 saved('LID_USAGE',r=>r[0]==='S1'&&r[7]==='1')
 record([501],'向本区透水面回流写入第八项 1，只检验设置')
 const group=()=>openAdv('LID_GROUP','S1')
 const gl=k=>click('#lidGroup7 [data-lg='+k+']')
 const before=source
 step='LID_GROUP';ok(Flow7Advanced.open('LID_GROUP','S1'),'open group');gl('edit')
 set(q('#lidGroup7 [data-lid="3"]'),'93');gl('cancel');gl('confirm');gl('close')
 ok(source===before&&!q('#lidGroup7'),'group discard')
 ok(Flow7Advanced.open('LID_GROUP','S1'),'staging group');gl('edit')
 set(q('#lidGroup7 [data-lid="3"]'),'93');gl('save');ok(source===before,'stage 1')
 gl('edit');set(q('#lidGroup7 [data-lid="3"]'),'97');gl('save');ok(source===before,'stage 2')
 gl('close');gl('confirm');ok(source===before&&!q('#lidGroup7'),'discard staged rows')
 record([472],'组内两次暂存后取消并放弃，关闭后原模型未改')
 ok(Flow7Advanced.open('LID_GROUP','S1'),'open group');gl('edit');set(q('#lidGroup7 [data-lid="3"]'),'103');gl('save');ok(source===before,'staged');gl('commit')
 saved('LID_USAGE',r=>r[0]==='S1'&&r[3]==='103')
 record([471],'暂存仍不改模型，整组确认后复查 S1 单元面积 103')
}
async function optionsCases(){
 const opt=k=>qo('[data-opt="'+k+'"]'),action=k=>click(qo('[data-do="'+k+'"]')),tab=k=>click(qo('[data-tab="'+k+'"]'))
 const accept=()=>{
   if(!qo('.o7-review').hidden&&!qo('.o7-review input').checked)click(qo('.o7-review input'))
   action('save')
   ok(!q('#opt7'),'saved')
 }
 for(const [id,k] of [[15,'IGNORE_RAINFALL'],[16,'IGNORE_SNOWMELT'],[17,'IGNORE_GROUNDWATER'],[18,'IGNORE_ROUTING'],[20,'IGNORE_RDII'],[24,'ALLOW_PONDING'],[25,'CONTROLS'],[26,'INPUT'],[52,'SKIP_STEADY_STATE']]){
   setup(original);step=k;ok(Flow7Options.open(k),'open')
   const old=opt(k).checked
   click(opt(k));ok(opt(k).checked!==old,'toggle');accept()
   const spec=Flow7Options.create(source)
   ok(spec.raw[k]==='YES',k+'='+spec.raw[k])
   ok(Flow7Options.open(k)&&opt(k).checked!==old,'reopen checkbox')
   action('close')
   record([id],'点击并写入 '+k+' YES，重开核验勾选状态。IGNORE 项取消勾选表示忽略该过程')
 }
 for(const [id,k,v] of [[27,'INFILTRATION','GREEN_AMPT'],[28,'FLOW_ROUTING','KINWAVE']]){
   setup(original);step=k;ok(Flow7Options.open(k),'open')
   set(opt(k),v);accept()
   saved('OPTIONS',r=>r[0]===k&&r[1]===v)
   record([id],'选 '+v+'，按要求确认并检查 '+k+'。仅试设置，不保证已有模型参数适用')
 }
 const prior=original+'\n[FILES]\nUSE HOTSTART prior.hsf ; A\nSAVE HOTSTART final.hsf ; B\n'
 step='FILES';setup(prior)
 const file=i=>qo('[data-index="'+i+'"] [data-file=path]')
 ok(Flow7Options.open('FILES'),'open')
 set(file(0),'temp.hsf')
 action('close');action('cancel');ok(file(0).value==='temp.hsf','keep changes')
 action('close');action('ok');ok(source===prior&&!q('#opt7'),'cancel entire dialog')
 record([73,322],'接口路径草稿可取消关闭，放弃整窗后未写入。无单独接口子窗')
 ok(Flow7Options.open('FILES'),'reopen')
 picker='data\\新状态.hsf';action('browse');await tick()
 ok(calls.at(-1).m==='pickHot7'&&file(0).value===picker,'file picker')
 picker=null;action('browse');await tick();ok(file(0).value==='data\\新状态.hsf','hold path')
 set(file(0),'edited.hsf');accept()
 const edited=Flow7Options.create(source)
 ok(edited.files.length===2&&edited.files[0].path==='edited.hsf'&&edited.files[1].path==='final.hsf'&&source.includes('; B'),'other file untouched')
 record([70,72,321],'接口行内编辑，文件选择替身取消后保留路径。确认改首项，另一个热启动项及注释仍在')
 ok(Flow7Options.open('FILES'),'delete');click(qo('[data-index="1"] [data-do=remove]'));accept()
 ok(Flow7Options.create(source).files.length===1&&Flow7Options.create(source).files[0].path==='edited.hsf','delete only second')
 record([71],'移除第二个热启动项并保存，首项原值仍在')
 setup(original)
 step='Combine'
 const before=calls.length
 ok(Flow7Combine.open(),'combine');await tick();click('#combine7 [data-close]');await tick()
 ok(!q('#combine7')&&source===original&&calls.slice(before).map(r=>r.op).join()==='open,close','ticket release')
 record([268],'关闭合并窗。隔离文件桥只收到打开及释放，无保存，工程未改')
}
function reportCases(){
 for(const [a,b,k,sample] of [[784,785,'SUBCATCHMENTS','S3'],[786,787,'NODES','J2'],[788,789,'LINKS','P4']]){
  setup(original)
  openAdv('REPORT',k);ok(field('type').value===k&&field('scope').value==='ALL','chosen group '+k)
  put('scope','SOME');click(qa('[data-report-id="'+sample+'"]'))
  adv('report-clear')
  ok(!qa('[data-report-id]:checked')&&qa('[data-act=save]').disabled,'clear')
  click(qa('[data-report-id="'+sample+'"]'));adv('save')
  saved('REPORT',r=>r[0]===k&&r[1]===sample)
  put('scope','ALL');adv('save');hideAdv()
  saved('REPORT',r=>r[0]===k&&r[1]==='ALL')
  record([a,b],k+' 先只选 '+sample+'，核对写入后切换全部再确认 ALL')
 }
 ok(!q('#advanced7'),'reports closed')
 record([793,794],'逐组清空选择，确认勾选已全清且不能提交空集。补选并应用，关闭后检查 INP')
}
const fe=k=>click(qe('[data-act="'+k+'"]'))
const fv=k=>qe('[data-k="'+k+'"]')
async function climateCases(){
 for(const [section,target,action,ids] of [
  ['TEMPERATURE','TIMESERIES','series-open',[189,192,193]],
  ['EVAPORATION','TIMESERIES','series-open',[197,202]],
  ['INFLOWS','J2','in-series',[342]]
 ]){
  setup(fixture);openAdv(section,target);adv(action)
  ok(!q('#advanced7')&&qe('#fe7-target').value==='Climate','jump to exact series')
  fe('close');ok(!q('#fe7')&&source===fixture,'cancel series')
  record(ids,section+' 点击编辑关联时序，打开 Climate 点表而非工程第一条雨型，退出未修改')
 }
 setup(fixture)
 openAdv('TEMPERATURE','TIMESERIES');adv('delete');adv('agree')
 ok(!model.rows('TEMPERATURE').some(r=>r[0]==='TIMESERIES')&&model.rows('TIMESERIES').some(r=>r[0]==='Climate'),'temperature source only')
 record([191],'移除气温源后保留原时序。当前按记录删除并确认，无单独无数据开关')
 hideAdv()
 openAdv('EVAPORATION','RECOVERY');adv('pattern-open')
 ok(field('id').value==='Month'&&field('type').value==='MONTHLY','pattern link')
 put('description','Period 1\nPeriod 2');adv('save')
 ok(source.includes('Period 1')&&source.includes('Period 2'),'pattern description')
 hideAdv();openAdv('PATTERNS','Month')
 ok(field('description').value==='Period 1\nPeriod 2','description reload');hideAdv()
 record([203,677],'恢复模式跳转到 Month，内嵌多行说明写入、重开。没有单独说明弹窗')
 openAdv('EVAPORATION','RECOVERY');adv('unlink');adv('decline');ok(model.rows('EVAPORATION').some(r=>r[0]==='RECOVERY'),'first cancel')
 adv('unlink');adv('agree')
 ok(!model.rows('EVAPORATION').some(r=>r[0]==='RECOVERY')&&model.rows('PATTERNS')[0][0]==='Month','remove link not pattern')
 hideAdv();record([204],'先取消再确认解除 RECOVERY，Month 模式保留')
 openAdv('EVAPORATION','DRY_ONLY');put('values.0','YES');adv('save')
 saved('EVAPORATION',r=>r.join(' ')==='DRY_ONLY YES');hideAdv();record([205],'启用仅干期蒸发后读到 DRY_ONLY YES')
 setup(original)
 openAdv('TEMPERATURE')
 put('type','FILE')
 picker='weather\\气象数据.dat'
 adv('climate-pick');await tick();ok(field('values.0').value===picker&&calls.at(-1).kind==='CLIMATE','picker weather')
 picker=null;adv('climate-pick');await tick()
 ok(field('values.0').value==='weather\\气象数据.dat','cancelled')
 put('values.1','07/15/2024');adv('save');saved('TEMPERATURE',r=>r[0]==='FILE'&&r[2]==='07/15/2024')
 record([196],'气象文件选择与取消走隔离替身，确认路径保留并写入起读日 07/15/2024')
 adv('new');put('type','WINDSPEED');put('values.0','3.75');adv('copy-month');adv('save')
 saved('TEMPERATURE',r=>r.slice(0,2).join(' ')==='WINDSPEED MONTHLY'&&r.length===14&&r.slice(2).every(x=>+x===3.75))
 record([206,208],'风速按月填值，复制一月至其余各月，核对 12 项')
 put('mode','FILE');adv('save');saved('TEMPERATURE',r=>r.join(' ')==='WINDSPEED FILE')
 record([209],'有气象文件记录时风速改读文件，核对 WINDSPEED FILE。未实际读取气象文件')
 adv('new');put('type','SNOWMELT')
 ;['1','0.5','0.4','20','42','10'].forEach((v,i)=>put('values.'+i,v));adv('save')
 saved('TEMPERATURE',r=>r.join(' ')==='SNOWMELT 1 0.5 0.4 20 42 10')
 record([210],'设置六项融雪参数，检查雨雪分界温度、负融雪比、纬度及修正的排列')
 adv('new');put('type','ADC');adv('adc-natural')
 ok(field('values.1').value==='0.35','natural')
 adv('adc-full');adv('save')
 saved('TEMPERATURE',r=>r[0]==='ADC'&&r.slice(2).length===10&&r.slice(2).every(k=>k==='1'))
 record([226,227],'先点自然区域读取第二项 0.35，再点不消退，写回十项均为 1')
 hideAdv()
}
let meta=null
async function editorCases(){
 const pair=async(section,id,key,val,confirm,cancel,extra=[])=>{
  setup(seriesTest);step=section
  const show=()=>ok(Flow7Editor.open(section,id),'open editor')
  const alter=()=>set(fv(key),val)
  show();alter()
  fe('close');fe('keep')
  ok(fv(key).value===val,'retain')
  fe('close');fe('discard')
  ok(!q('#fe7')&&source===seriesTest,'discard edits')
  record([cancel],section+' 改值后关闭并返回继续编辑，确认放弃后原文逐字符未变')
  show();alter()
  if(!qe('.fe-ack').hidden)click(qe('.fe-ack input'))
  fe('apply');ok(!q('#fe7')&&source!==seriesTest,'save editor')
  show();ok(fv(key).value===val,'reopen '+key+' '+fv(key).value);fe('close')
  record([confirm,...extra],section+' 写入 '+key+'，重开同一对象检查字段保留'+(key==='notes'?'。直接改多行说明，未使用独立弹窗':''))
 }
 await pair('TITLE','','notes','Hydrology\nSecond line',638,639)
 await pair('XSECTIONS','P1','p.0','1.11',991,992)
 await pair('INFILTRATION','S2','args.0','150',327,328)
 await pair('CURVES','Sh','notes','Curve A\nStorage',251,252,[257])
 await pair('TIMESERIES','Climate','notes','Climate\nSecond line',921,922,[917,925])
 setup(seriesTest);step='time links'
 ok(Flow7Editor.open('TIMESERIES','Climate'),'time')
 fe('zoom');ok(qe('.fe-zoom svg'),'view plot');fe('return');await tick()
 ok(!qe('.fe-zoom')&&qe('.fe-art svg'),'plot close')
 record([924],'从时序打开大图，核对 SVG 并返回原图')
 set(fv('external'),'file')
 picker='climate\\城市 1.dat';fe('browse');await tick()
 ok(fv('path').value===picker&&calls.at(-1).op==='series','external file picker')
 picker=null;fe('browse');await tick()
 ok(fv('path').value==='climate\\城市 1.dat','picker canceled')
 click(qe('.fe-ack input'));fe('apply')
 saved('TIMESERIES',r=>r[0]==='Climate'&&r[1]==='FILE'&&r[2].includes('城市 1.dat'))
 record([926,928],'选外部数据文件，选择器替身返回中文路径，取消后不丢原值。写入 FILE 引用，未读取文件内容')
 ok(Flow7Editor.open('TIMESERIES','Climate'),'reopen file')
 set(fv('external'),'table');fe('input');set(qe('.fe-paste textarea'),'0:00 1\n1:00 4')
 fe('use');click(qe('.fe-ack input'));fe('apply')
 saved('TIMESERIES',r=>r[0]==='Climate'&&r[1]==='1:00'&&r[2]==='4')
 record([927],'外部文件切回点表，粘贴两条时序，写回后复核第二时刻和值')
 step='arch';setup(brook)
 for(const apply of [false,true]){
  ok(Flow7Arch.open('P2'),'arch')
  set(q('#ar7code'),'22')
  click('#ar7confirm')
  click(apply?'#ar7save':'#ar7cancel');await tick()
  ok(!q('#dialog').open,'close arch')
  if(apply)saved('XSECTIONS',r=>r[0]==='P2'&&r[1]==='ARCH'&&r[2]==='22')
  else ok(source===brook,'arch unchanged')
 }
 record([88,89],'选 P2 与拱形尺寸 22，确认后先取消检查原文，再提交并核对 ARCH 22')
 step='channel';setup(brook)
 for(const apply of [false,true]){
  ok(Flow7Channel.open(),'transect')
  set(q('#ch7desc'),'Left\nRight')
  click(apply?'#ch7save':'#ch7cancel');await tick()
  ok(!q('#dialog').open,'closed channel')
  if(apply)ok(Flow7Channel.profiles(source)[0].desc==='Left\nRight','description round trip')
  else ok(source===brook,'transect unchanged')
 }
 record([952,955,956],'编辑天然断面说明后取消，原文未变。再提交并解析两行备注')
}
function legacyCases(){
 const label='Group ALL SHORT 0.15 0.5 1.5'
 const row='Group ALL 0.06 0.14 1.2 0.08 0.32 1.5 0.15 0.5 2.5 2 1 0.5'
 const text=fixture.replace(label,row+' ; original note')
 setup(text);openAdv('HYDROGRAPHS')
 ok(qa('form')?.textContent.includes('RTK')||q('#advanced7').textContent.includes(lang==='zh'?'旧式单行':'Legacy rows'),'conversion notice')
 for(let j=0;j<3;j++){
  ok(field('responses.'+j+'.speed').value===['SHORT','MEDIUM','LONG'][j],'response '+j)
  ok(field('responses.'+j+'.args.5').value==='0.5','D0 '+j)
 }
 hideAdv();ok(source===text,'no change on close')
 openAdv('HYDROGRAPHS');adv('save')
 ok(source.includes('Group ALL SHORT 0.06 0.14 1.2 2 1 0.5 ; original note')&&model.rows('HYDROGRAPHS').length===4,'update only on apply')
 hideAdv();setup(text);openAdv('HYDROGRAPHS')
 put('responses.1.args.0','0.125');adv('save');hideAdv()
 ok(source.includes('Group ALL MEDIUM 0.125 0.32 1.5 2 1 0.5')&&source.includes('Group ALL LONG 0.15 0.5 2.5 2 1 0.5'),'edited one response')
 for(const raw of [row+' 99',row.split(' ').slice(0,10).join(' '),row.replace('0.14','?'),row.replace('ALL','XYZ')]){
  const keep=fixture.replace(label,raw)
  setup(keep);openAdv('HYDROGRAPHS')
  ok(!field('responses.0.args.0')&&qa('[data-act=save]').disabled,'preserve malformed row')
  hideAdv();ok(source===keep,'protected')
 }
 proof[lang][969]+='。旧式单行可转换和改单项，关闭不转换，四种不明格式保留'
}
async function run(){
 for(lang of ['zh','en']){
  advancedCases();await optionsCases();reportCases();await climateCases();await editorCases();legacyCases()
 }
 return {...proof,width:innerWidth,n,writes}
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
assert result['zh']==result['en'] and len(result['zh'])>0
with (wd/'controls.json').open('x',encoding='utf8')as f:
    json.dump(result,f,indent=2,ensure_ascii=False,sort_keys=True)
print(json.dumps({'run':wd.name,'controls':len(result['zh']),'width':result['width'],'checks':result['n'],'writes':result['writes']}))
