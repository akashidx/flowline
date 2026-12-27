"""Bilingual WebView2 component checks of the workspace dialogs.
The only native executable run is the hash-checked SWMM command-line engine
on WaterQuality.inp in an isolated local folder. All workspace native calls
(files, settings, virtual progress, external tools and clipboard) are in memory.
No application is registered, launched, detached or removed from this computer.
"""
import os, re, json, hashlib, subprocess, tempfile
from pathlib import Path
import map7_view as host
from map7_view import APP,ROOT,UI,read
D=Path(tempfile.mkdtemp(dir=ROOT,prefix='wk-controls-',suffix='.local'))
print(D.name,flush=True)
def quality():
    engine=APP/'engine/swmm5.exe'
    assert hashlib.sha256(engine.read_bytes()).hexdigest()=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
    text=read(APP/'examples/WaterQuality.inp').lstrip('\ufeff')
    assert 'FILE' not in text.upper()
    (D/'demo.inp').write_text(text,encoding='utf8')
    subprocess.run([str(engine),'demo.inp','demo.rpt','demo.out'],cwd=D,capture_output=True,env={**os.environ,'TEMP':str(D),'TMP':str(D)},timeout=20,check=True)
    rpt=(D/'demo.rpt').read_text('ascii',errors='replace')
    assert '5.1.010' in rpt and 'ERROR ' not in rpt
    errs=re.findall(r'Continuity Error \(%\) *\.* +([-.\d]+)',rpt)
    sections=[k.split(' Continuity')[0].strip() for k in rpt.splitlines() if 'Continuity' in k and ('Routing' in k or 'Runoff' in k)]
    assert sections==['Runoff Quantity','Runoff Quality','Flow Routing','Quality Routing']
    assert len(errs)==4 and 'TSS' in rpt
    return dict(text=text,rpt=rpt,errors=errs)
CHECK=r"""
window.testMap=async function(language){
 const evidence={},calls=[]
 let prefs={},tools=[],count=0,pick=true,state='start',stops=0,seq=0
 const tick=(ms=22)=>new Promise(r=>setTimeout(r,ms))
 const ok=(test,why='')=>{count++;if(!test||problem.length)throw Error([lang,state,count,why,problem.join(','),$('#f7 .f7msg')?.textContent].join(' '))}
 const record=(ids,desc)=>{for(let id of ids){ok(!evidence[id],'repeat '+id);evidence[id]=desc}}
 const hit=target=>{
  const x=typeof target==='string'?$(target):target
  ok(x&&!x.disabled&&!x.closest('[inert]')&&x.getClientRects().length,'button '+target);x.click()
 }
 const tap=async s=>{hit(s);await tick()}
 const input=(target,v)=>{
  let x=$(target);ok(x&&!x.disabled&&x.getClientRects().length,target);x.value=v
  x.dispatchEvent(new Event('input',{bubbles:true}));x.dispatchEvent(new Event('change',{bubbles:true}))
  ok(x.value===String(v),'value '+v)
 }
 const open=async page=>{state=page;Flow7.open(page);await tick();ok($('#f7[open]')?.dataset.page===page,'open')}
 const close=async ()=>{await tap('#f7 .f7top [data-act=close]');ok(!$('#f7[open]'),'close')}
 const group=k=>{let p=$('[data-p7="'+k+'"]').closest('details');if(!p.open)hit(p.querySelector('summary'));ok(p.open)}
 window.api=async(method,a={})=>{
  calls.push(method+(a.op?'.'+a.op:''))
  if(method==='prefs7')return prefs
  if(method==='changePrefs7'){prefs=structuredClone(a.values);return true}
  if(method==='dirty'||method==='language')return true
  if(method==='saveText')return null
  if(method==='external7'){
    if(a.op==='list')return []
    if(a.op==='select')return pick?'Mock\\DataEditor.exe':null
    if(a.op==='directory')return pick?'Mock\\Folder':null
    if(a.op==='save'){
      let tool=structuredClone(a)
      tool.key=tool.key||'fake'
      if(a.key)tools=tools.map(x=>x.key===a.key?tool:x);else tools.push(tool)
      return structuredClone(tools)
    }
    if(a.op==='delete'){tools=tools.filter(x=>x.key!==a.key);return structuredClone(tools)}
  }
  if(method==='pro7'){
   if(a.op==='clearRecent')return true
   if(a.op==='progress'){seq++;return {seconds:93780,total:187560}}
   if(a.op==='epaSite')return true
   if(a.op==='copyText')return a.value===sample
  }
  if(method==='stop'){stops++;return true}
  problem.push('unexpected bridge call '+method+'.'+a.op);return null
 }
 lang=language;await Flow7.init();document.documentElement.lang=lang;applyData({text:sample,name:'Brookside.inp',path:''});await tick()
 await open('about')
 let info=$('.f7view').innerText
 ok(info.includes('U.S. Environmental Protection Agency')&&info.includes('Cincinnati, Ohio 45268')&&info.includes('5.1.010'),'source')
 ok(info.includes(tr('双语桌面应用','Bilingual desktop app')),'about')
 await tap('[data-info72="1"]')
 ok($('#info72-0').hidden&&!$('#info72-1').hidden&&$('.f7view').innerText.includes(tr('美国环保署没有','No EPA endorsement')),'disclaimer')
 await tap('[data-info72="0"]')
 ok(!$('#info72-0').hidden&&$('#info72-1').hidden,'return')
 await tap('#epa72');ok(calls.at(-1)==='pro7.epaSite','official project link requested')
 await tap('#info72ok');ok(!$('#f7[open]'),'OK closed')
 record([3,4,9,10],'双语核对 EPA 机构、城市和邮编，切换独立介绍与使用声明页后返回。')
 record([7],'点击确定，核对关于窗已退出。')
 await open('tools');ok(!$('#f7tools [data-tool]'),'clean tool list')
 hit('#f7newtool')
 await tap('[data-browse=program]');await tap('[data-browse=directory]')
 pick=false
 await tap('[data-browse=program]');await tap('[data-browse=directory]')
 ok($('#tprogram7').value==='Mock\\DataEditor.exe'&&$('#tn7').value==='DataEditor'&&$('#tdirectory7').value==='Mock\\Folder','preserve paths')
 record([943,944],'点浏览程序与目录，选择器替身依次返回模拟路径与取消，核对工具名派生及两路径未丢')
 hit('#tx7')
 ok(!tools.length&&!$('#tn7')&&!calls.includes('external7.save'),'cancel tool')
 record([946],'点击取消，工具编辑区收起，未发出保存请求')
 hit('#f7newtool');pick=true;await tap('[data-browse=program]')
 for(const k of ['$SWMMDIR','$PROJDIR']){
  hit('[data-foldermacro="'+k+'"]');ok($('#tdirectory7').value===k,'directory macro')
 }
 for(const k of ['$PROJDIR','$SWMMDIR','$INPFILE','$RPTFILE','$OUTFILE','$RIFFILE']){
  hit('[data-macro="'+k+'"]');ok($('#ta7').value.endsWith('\n'+k),'argument macro')
 }
 input('#tn7','Demo-1');hit('#tw7');hit('#tr7');await tap('#tok7')
 ok(tools.length===1&&tools[0].wait&&tools[0].review&&tools[0].directory==='$PROJDIR'&&tools[0].args.endsWith('$RIFFILE')&&$('#f7tools').innerText.includes('Demo-1'),'retained')
 record([949,950],'点选两个工作目录宏和六个参数宏，分别核对替换、逐行追加与保存请求')
 record([937,938,939,940,941,945],'在工具草稿录入名称、程序、目录、参数、等待和退出复核，核对提交参数和内存工具清单')
 await tap('[data-op=edit]');ok($('#tn7').value==='Demo-1'&&$('#ta7').value===tools[0].args&&$('#tw7').checked&&$('#tr7').checked,'edit')
 input('#tn7','Demo-2');await tap('#tok7')
 ok(tools.length===1&&tools[0].title==='Demo-2'&&$('#f7tools').innerText.includes('Demo-2'),'save edit')
 record([933],'点击已有项编辑，核对六个参数宏、等待与复核，改名后存回原项')
 await tap('[data-op=delete]')
 ok(!tools.length&&!$('#f7tools [data-tool]'),'removed')
 record([930,932],'内存工具清单从空到新增、改名，再点删除，列表和桥接记录都归零')
 await close()
 record([934],'点击关闭离开工具清单，核对对话框退出')
 await open('defaults');let baseDepth=Pro7.newRow('JUNCTIONS',[0,0])[1]
 input('[data-p7=depth]','4.6');await close()
 ok(!calls.includes('changePrefs7')&&Pro7.newRow('JUNCTIONS',[0,0])[1]===baseDepth&&source===sample,'defaults cancel')
 record([260],'更改井深后关闭默认值页，模型、后续新井及设置接口均未变化')
 await open('defaults');input('[data-p7=depth]','4.6');hit('#p7apply');hit('#p7global');await tap('#f7store')
 ok(+Pro7.newRow('JUNCTIONS',[0,0])[1]===4.6&&source===sample,'local default')
 await close()
 Pro7.reset();await Flow7.init();ok(+Pro7.newRow('JUNCTIONS',[0,0])[1]===4.6,'saved default')
 record([259,262],'更改新井深度至 4.6，关掉当前模型应用并选未来工程，保存、清空会话并从内存设置重载新井仍为 4.6')
 await open('prefs');hit('[data-p7=blink]');await close();ok(!Pro7.config().blink,'pref close')
 record([703],'界面设置切换闪烁后关闭，未保存的勾选未生效')
 await open('prefs')
 const prefs8=['blink','fly','confirmDelete','backup','tabs','elapsed','prompt']
 const expected={}
 for(const k of prefs8){
  const el=$('[data-p7='+k+']')
  expected[k]=!el.checked;hit(el);ok(el.checked===expected[k],k)
 }
 await tap('#p7clear');ok(calls.includes('pro7.clearRecent'),'clear request')
 record([693],'点击清空最近路径记录并检查内存请求，不访问真实记录')
 const vars=['node','link','sub']
 for(const [i,k] of vars.entries()){
  const field='d_'+k+'_0';group(field)
  input('[data-p7='+field+']',String(2+i))
 }
 input('[data-p7=theme]','slate')
 await tap('#f7store');await close();await Flow7.init()
 for(const [i,k] of prefs8.entries()){
   ok(Pro7.config()[k]===expected[k],k+' persisted')
   record([686+i],'切换 '+k+'，保存并从内存重载检查 '+k+' = '+expected[k])
 }
 for(const [i,k] of vars.entries()){
   ok(Pro7.digits(k,0)===2+i,'digits '+k)
   record([695+2*i,696+2*i],'打开 '+k+' 小数位分组，首个变量设 '+(2+i)+' 位，重载核对 Pro7.digits')
 }
 ok(document.body.dataset.theme7==='slate','theme')
 record([684,702],'打开常规选项，保存七个选项、主题及三类小数位，重载后核对主题和逐项值')
 await open('copy')
 const dest=$('#p7dest'),ei=[...dest.options].findIndex(o=>o.textContent==='INP')
 ok(ei>=0,'inp option')
 input('#p7dest',String(ei));ok($('.f7raw').value.trim()===sample.trim(),'INP preview')
 let changes=calls.length;await tap('#copy72no');ok(!$('#f7[open]'),'cancel closed');ok(calls.length===changes,'cancel copy')
 record([245],'复制到选择 INP，预览原始文本，关闭时未发出保存或复制请求')
 await open('copy');input('#p7dest',String(ei));await tap('#copy72yes')
 ok(calls.at(-1)==='pro7.copyText','clipboard request')
 await open('copy');input('#p7dest',String(ei));hit('input[name=copy72][value=file]');await tap('#copy72yes');ok(calls.at(-1)==='saveText','save request')
 if($('#f7[open]'))await close()
 record([244],'选择剪贴板或文件，分别点击确定并核对两次请求。')
 state='progress'
 Pro7.progress(true);for(let i=0;!seq&&i<15;i++)await tick(50)
 let progress=$('#runProgress7')
 ok(progress?.querySelector('progress')?.value===50&&/1 d\s+02:03\s+·\s+50%/.test(progress.querySelector('span').textContent),'progress '+progress?.textContent)
 ok(progress.querySelector('strong').textContent.includes(tr('正在运行','Running simulation')),'progress title')
 hit('#mini7');ok(progress.classList.contains('mini'),'minimise')
 hit('#mini7');ok(!progress.classList.contains('mini'),'restore')
 await tap('#stop7');ok(stops===1,'stop req')
 Pro7.progress(false);ok(!$('#runProgress7'),'progress removed')
 record([824,825,826,827,828,829,832,833,834,835],'给进度组件注入 93780 / 187560 秒，核对运行标题、进度条和 1 d 02:03 · 50%')
 record([830,831],'运行中点击最小化、展开、停止，核对折叠状态切换及停止请求')
 state='status'
 applyData({text:actual.text,name:'WaterQuality.inp',path:''});runData={report:actual.rpt}
 await open('status7')
 const values=[...document.querySelectorAll('#balance7 .f7row strong')].map(x=>x.textContent)
 ok(values.length===5&&values[1]===tr('报告未列出','Not reported'),'groundwater absent')
 for(const [index,num]of [[0,0],[2,2],[3,1],[4,3]])ok(values[index].endsWith(actual.errors[num]+' %'),values.join('/'))
 ok(values[4].includes('TSS'),'quality ID')
 record([836,839],'打开运行状态，逐项对照 WaterQuality 真实 RPT 的连续性误差，另核对地下水报告缺项')
 for(const [i,id]of [[0,840],[2,841],[4,842]])record([id,id+3],'从 WaterQuality 实算 RPT 独立提取误差，复核运行状态 '+values[i])
 await tap('#run72ok');ok(!$('#f7[open]'),'status OK')
 record([838],'结果页关闭后对话框退出，未启动新的计算')
 ok(source===actual.text,'status never edits')
 window.results7={lang,evidence,count,calls}
}
"""
def page():
    before=host.make_page().split('<script>'+host.CHECK)[0]
    extra=['window.HelpDesk7={browse(){}};window.actual='+json.dumps(quality(),ensure_ascii=False).replace('<','\\u003c')+';']
    extra.extend(read(UI/(s+'.js')) for s in ['catalog7','workspace7','mapstudio7','print7'])
    return before+''.join('<script>'+s+'</script>'for s in [*extra,CHECK])+'</body></html>'

cases=[('zh',1060,760,'wk'),('en',1280,802,'wk')]
thread=host.Thread(host.ThreadStart(lambda:host.run(prefix='wk-host-',cases=cases,source_factory=page)))
thread.SetApartmentState(host.ApartmentState.STA)
thread.Start()
thread.Join(50000)
if len(host.results)!=2 or any('error' in x for x in host.results):
    print([x.get('error') for x in host.results]);raise SystemExit(1)
assert host.results[0]['evidence']==host.results[1]['evidence']
(D/'proof.json').write_text(json.dumps(host.results,ensure_ascii=False,indent=2),encoding='utf8')
print([x['count'] for x in host.results],len(host.results[0]['evidence']))
