"""Test only F1 key dispatch on the real editor dialogs in the offline WebView2 harness."""
from pathlib import Path
import map7_view as host
from map7_view import APP,UI,ROOT,read
import json,sys,tempfile
D=Path(tempfile.mkdtemp(dir=ROOT,prefix='inp-f1-',suffix='.local'))
print(D.name,flush=True)
CHECK=r"""
window.testMap=async function(language){
 let checks=0,current='',seen=[],calls=[]
 const tick=(ms=14)=>new Promise(r=>setTimeout(r,ms))
 const A=(v,why)=>{checks++;if(!v||problem.length)throw Error([lang,current,checks,why,problem.join('/'),$('#h7context')?.innerText?.slice(0,120),$('#notices').lastElementChild?.textContent].join(' '))}
 const hit=s=>{const b=$(s);A(b&&!b.disabled&&b.getClientRects().length,'click '+s);b.click()}
 const escClose=async(s)=>{hit(s);await tick(32);A(!document.querySelector('dialog[open]'),'close '+s)}
 const test=async(row,dlg,target,key,custom)=>{
   current=key;await tick()
   const el=$(dlg)
   A(el?.open,'modal '+dlg)
   const active=el.querySelector(custom||'button:enabled')||el
   const prior=source
   const snap=()=>[...el.querySelectorAll('textarea,input,select')].map(v=>[v.value,v.checked]).join('|')
   const state=snap()
   const send=()=>new KeyboardEvent('keydown',{bubbles:true,cancelable:true,key:'F1',code:'F1'})
   active.focus()
   const press=send();active.dispatchEvent(press);await tick()
   const ctx=$('#h7context')
   A(press.defaultPrevented&&ctx?.open,'context')
   const id=+ctx.dataset.topic||null
   const desc=ctx.querySelector('p').textContent
   const title=ctx.querySelector('small').textContent
   A(desc.length>10&&ctx.innerText.includes(tr('关闭帮助','Close this help')),'localized appendix')
   A(lang==='zh'?/[\u4e00-\u9fff]/.test(desc):!(/[\u4e00-\u9fff]/.test(desc)),'localized explanation')
   const replay=send();ctx.querySelector('button').dispatchEvent(replay)
   A(replay.defaultPrevented&&document.querySelectorAll('#h7context').length===1,'no duplicate')
   hit('#h7context .go');A(!ctx.open,'closed immediately');for(let j=0;j<180&&$('#h7context');j++)await tick()
   A(!$('#h7context')&&el.open&&source===prior&&snap()===state,'return to draft')
   seen.push({row,key,id,target,title,desc})
 }
 window.api=async(m,a={})=>{
   calls.push(m+'.'+(a.op||''))
   if(m==='prefs7')return {}
   if(m==='dirty'||m==='language')return true
   if(m==='external7'&&a.op==='list')return []
   if(m==='exportmap7'&&a.op==='preview')return null
   if(m==='combine7'&&['open','close'].includes(a.op))return 'internal-ticket'
   problem.push('unexpected call '+m);return null
 }
 lang=language;await Flow7.init();document.documentElement.lang=lang
 const load=text=>applyData({text,name:'Demo.inp',path:''})
 const synth=sample+'\n[TRANSECTS]\nNC .045 .045 .03\nX1 XS1 7 2 6 0 0 1 1 0 0\nGR 3 0 2 2 0 3 0 5 2 6 3 8 4 9\n[CURVES]\nSh SHAPE 0 0 0.5 1 1 0\n'
 load(synth);await tick()
 Flow7Options.open('GENERAL')
 for(const [i,k] of ['GENERAL','DATES','STEPS','DYNAMIC','FILES'].entries()){
    hit('#opt7 [data-tab='+k+']')
    await test(k==='FILES'?323:74,'#opt7',[280+i],k)
 }
 await escClose('#opt7 [data-do=close]')
 for(const [row,key,item,id] of [[253,'CURVES','Sh',223],[329,'INFILTRATION','S1',232],[923,'TIMESERIES','Storm',292],[993,'XSECTIONS','P1',222]]){
   Flow7Editor.open(key,item)
   await test(row,'#fe7',[id],key)
   if(key==='TIMESERIES'||key==='CURVES'){
    hit('#fe7 [data-act=zoom]');await test(row,'.fe-zoom',[id],key+' enlarged')
    hit('.fe-zoom [data-act=return]');await tick()
   }
   await escClose('#fe7 [data-act=close]')
 }
 Flow7Channel.open('XS1');await test(957,'#dialog',[296],'TRANSECTS');await escClose('#ch7cancel')
 Flow7Combine.open();await test(269,'#combine7',[241],'combine');await escClose('#combine7 [data-close]')
 load(lidBase);await tick()
 Flow7Advanced.open('LID_GROUP','S1')
 await test(473,'#lidGroup7',[258],'LID_GROUP')
 await escClose('#lidGroup7 [data-lg=close]')
 // Open from a single routed operation, then change tabs without closing. The
 // original route must never override the section actually on screen.
 await Flow7.go('adv:LID_CONTROLS');await tick(55)
 for(const [row,key,id] of [[398,'LID_CONTROLS',250],[491,'LID_USAGE',259],[240,'CONTROLS',44],[790,'REPORT',277],[370,'INFLOWS',237],[370,'DWF',238],[676,'PATTERNS',291],[370,'RDII',239],[971,'HYDROGRAPHS',298],[681,'POLLUTANTS',270],[379,'LANDUSES',244],[379,'BUILDUP',246],[379,'WASHOFF',247],[884,'COVERAGES',243],[375,'LOADINGS',240],[963,'TREATMENT',297],[84,'AQUIFERS',211],[290,'GROUNDWATER',229],[0,'GWF',230],[233,'TEMPERATURE',215],[233,'EVAPORATION',216],[233,'ADJUSTMENTS',220],[850,'SNOWPACKS',285]]){
   if($('#advanced7 [data-tab='+key+']').hidden)hit('#advanced7 [data-category='+key+']')
   hit('#advanced7 [data-tab='+key+']')
   A($('#advanced7 [data-tab='+key+']').getAttribute('aria-pressed')==='true','active '+key)
   await test(row,'#advanced7',[id],key)
 }
 await escClose('#advanced7 [data-act=close]')
 Flow7Advanced.open('AQUIFERS')
 const field=$('#advanced7 [data-field="values.4"]')
 field.value='2.736';field.dispatchEvent(new Event('input',{bubbles:true}))
 await test(84,'#advanced7',[211],'direct aquifer draft','[data-field="values.4"]')
 A(field.value==='2.736','draft intact')
 hit('#advanced7 [data-act=close]');await escClose('#advanced7 [data-act=agree]')
 load(sample);await tick()
 for(const [row,key,id]of [[246,'copy',163],[261,'defaults',273],[704,'prefs',96],[935,'tools',179]]){
  Flow7.open(key)
  await test(row,'#f7',[id],key)
  if(key==='tools'){hit('#f7newtool');await test(947,'#f7',[295],'tool editor')}
  await escClose('#f7 .f7top [data-act=close]')
 }
 for(const [row,key,target]of [[103,143,[212,213]],[114,144,[212,213]],[308,159,[231]],[390,167,[248]],[585,172,[260]],[604,175,[261]]]){
   Flow7Map.route(key);await test(row,'#dialog',target,'map '+key)
   await escClose('#m7cancel')
 }
 Flow7MapExport.open();await test(597,'#dialog',[137],'exportmap')
 await escClose('#ex7close')
 window.results7={lang,seen,calls,checks}
}
"""
def page():
    before=host.make_page().split('<script>'+host.CHECK)[0]
    extra=['window.lidBase='+json.dumps(read(APP/'examples/LID-Metric.inp')).replace('<','\\u003c')+';']
    extra.extend(read(UI/(s+'.js')) for s in ['catalog7','workspace7','mapstudio7','exportmap7','print7','helpIndex7','helpDesk7','combine7','arch7','channel7','opt7','editor7','advanced7'])
    html=before+''.join('<script>'+s+'</script>'for s in [*extra,CHECK])+'</body></html>'
    print('bytes',len(html.encode('utf8')))
    return html
cases=[('zh',1024,728,'f1'),('en',1273,802,'f1')]
thread=host.Thread(host.ThreadStart(lambda:host.run(prefix='inp-f1-host-',cases=cases,source_factory=page)))
thread.SetApartmentState(host.ApartmentState.STA)
thread.Start()
thread.Join(55000)
(D/'proof.json').write_text(json.dumps(host.results,ensure_ascii=False,indent=2),encoding='utf8')
if len(host.results)!=2 or any('error'in x for x in host.results):
    print([str(x.get('error',''))[:425] for x in host.results]);raise SystemExit(1)
a,b=host.results
assert a['lang']=='zh' and b['lang']=='en'
assert [(r['row'],r['key'],r['id']) for r in a['seen']]==[(r['row'],r['key'],r['id']) for r in b['seen']]
bad=[(x['key'],x['id'],x['target'])for x in a['seen']if x['id']not in x['target']]
print([x['checks']for x in host.results],len(a['seen']),len(set(r['row']for r in a['seen'])-{0}),bad[:9])
if bad:raise SystemExit(1)
