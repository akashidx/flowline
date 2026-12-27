;window.Flow7=(()=>{
'use strict';
const t=(a,b)=>tr(a,b),e=x=>esc(x),core=()=>document.getElementById('f7'),
q=(s,d=core())=>d?.querySelector(s),all=(s,d=core())=>Array.from(d?.querySelectorAll(s)||[]);
const first={units:'LPS',routing:'DYNWAVE',infil:'HORTON',linkoffsets:'DEPTH',step:'00:05:00',gid:'RG',nid:'J',cid:'P',sid:'S',roughness:0.013,imperv:50,depth:3,dense:false,showStandard:true,showMap:true,showObjects:true,showLegend:true,remember:false,decimals:'3',speed:'400'};
const forms='CONTROLS REPORT LID_CONTROLS LID_USAGE INFLOWS DWF PATTERNS RDII HYDROGRAPHS POLLUTANTS LANDUSES BUILDUP WASHOFF COVERAGES LOADINGS TREATMENT AQUIFERS GROUNDWATER GWF TEMPERATURE EVAPORATION ADJUSTMENTS SNOWPACKS'.split(' ')
const linked=k=>['XSECTIONS','TITLE','TIMESERIES','CURVES','INFILTRATION'].includes(k)?'editor:'+k:k==='OPTIONS'?'opts:GENERAL':k==='FILES'?'opts:FILES':forms.includes(k)?'adv:'+k:k==='TRANSECTS'?'channel':'data:'+k
let settings={...first},lastGroup='home',currentPage='home',busy=false;
const command=(key,label,cls='')=>`<button type="button" class="op ${cls}" data-act="${e(key)}">${e(label)}</button>`;
const names=()=>({
 inputPlot:t('输入数据预览','Input data viewer'),home:t('常用工具','Workbench'),library:t('原版功能索引','SWMM index'),summary:t('项目摘要','Project summary'),defaults:t('工程默认值','Project defaults'),prefs:t('界面设置','Display'),hot:t('热启动','Hot start'),topics:t('帮助主题','Help topics'),helpIndex:t('主题目录','Topic directory'),lesson71:t('30 步实践课','30 lessons'),tables:t('参数参考','Parameter reference'),howto:t('操作指南','How do I…'),tutorial7:t('入门实操','Tutorial'),menus:t('菜单栏','Menus'),toolCopies:t('工具副本','Tool copies'),units:t('单位速查','Units'),overview:t('全图导航','Overview map'),reverse:t('反转管段','Reverse links'),convert:t('转换对象','Convert object'),recent:t('最近打开','Recent files'),copy:t('复制到','Copy to'),vertices:t('编辑顶点','Vertices'),tools:t('外部工具','External tools'),properties:t('复制对象属性','Copy properties'),about:t('关于','About'),messages:t('错误与警告','Error messages'),objects:t('查询与编辑对象','Find & edit'),selectall:t('选择全部对象','Select all objects'),create:t('新增对象','Add object'),status7:t('运行状态','Run status')
});
const shortcuts=()=>[
 ['adv:CONTROLS','sliders-horizontal',t('控制规则','Control rules'),t('条件、阀门动作、PID 与优先级','Conditions, actions and priority')],
 ['adv:TREATMENT','flask-conical',t('水质处理','Treatment'),t('按节点和污染物编辑处理公式','Build treatment expressions')],
 ['adv:AQUIFERS','layers',t('地下水','Groundwater'),t('含水层、地下水流与自定义方程','Aquifers, groundwater and equations')],
 ['adv:HYDROGRAPHS','chart-spline',t('降雨入渗入流','Rainfall-derived I/I'),t('单位线、月份与接入节点','Unit hydrographs, months and RDII')],
 ['adv:ADJUSTMENTS','cloud-rain',t('月度气象修正','Monthly adjustments'),t('温度、蒸发、降雨和导水率','Climate factors and conductivity')],
 ['cart','map',t('地图工作台','Map studio'),t('区域查询、批量编辑、底图定位','Query, batch edit and georeference')],
 ['adv:REPORT','list-checks',t('报告范围','Reporting options'),t('选择对象和输出内容','Choose objects and output fields')],
 ['analytics','chart-no-axes-combined',t('事件统计与校准','Statistics & calibration'),t('需要模拟结果 · 事件与多站对照','Results required · Events & stations')],
 ['plots','panels-top-left',t('图表与多窗口','Charts & tables'),t('需要模拟结果 · 纵剖面和时序','Results required · Profiles and time series')],
 ['hot','database',t('热启动','Hot start'),t('保存末态，指定下次模拟的初态','Save final state or link a starting state')],
 ['combine','git-compare-arrows',t('合并接口文件','Combine interface files'),t('合并不同模型的流量记录','Combine flows across models')],
 ['print','file-text',t('页面设置与预览','Page setup & preview'),t('排版、分页与 PDF 导出','Set margins and export PDF')]
];
function fitSettings(){
 for(let k of ['dense','showStandard','showMap','showObjects','showLegend'])document.body.classList.toggle('f7-'+k,!!settings[k])
}
async function init(){try{let v=await api('prefs7');settings={...first,...v};Pro7.load(settings);fitSettings()}catch(ex){console.warn(ex.message)}}
function blank(text){
 const m=Inp.parse(text),rows=m.rows('OPTIONS');
 const defaults={FLOW_UNITS:settings.units,FLOW_ROUTING:settings.routing,INFILTRATION:settings.infil,LINK_OFFSETS:settings.linkoffsets,REPORT_STEP:settings.step};
 for(const [k,v]of Object.entries(defaults)){let row=rows.find(r=>r[0]?.toUpperCase()===k);if(row)row[1]=v;else rows.push([k,v])}
 m.setRows('OPTIONS',rows);Pro7.applyDefaults(m,true);return m.text()
}
function close(){if(busy)return;const d=core();if(d?.open)d.close()}
function note(s,warn=false){const n=q('.f7msg');if(n){n.textContent=s;n.classList.toggle('problem',warn)}else toast(s,warn)}
function open(pageKey='home'){
 if(running||changingBranch||savingInp||switchingModel||document.querySelector('dialog[open]:not(#f7)'))return;
 if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
 let d=core()
 if(!d){
   d=document.createElement('dialog');d.id='f7';document.body.append(d);
   d.oncancel=ev=>{if(busy)ev.preventDefault()};
   d.onclick=async ev=>{const b=ev.target.closest('[data-act]');if(!b||busy)return;try{await go(b.dataset.act)}catch(x){note(String(x.message||x),true)}};
   d.onclose=()=>{if(!d.open)d.remove()};
 }
 if(!d.open)d.showModal()
 show(pageKey)
}
function show(key,number=181){
 currentPage=key;const ns=names(),d=core();d.dataset.page=key
 d.innerHTML=`<div class="f7top"><span class="f7mark">${logo}</span><strong>${t('专业工作台','Professional workspace')}</strong><span>7.0 · SWMM Studio</span><div class="grow"></div><small>${e(name)}</small>${command('close',t('关闭','Close'))}</div>
 <div class="f7main"><div class="f7nav">${['home','menus','library','inputPlot','summary','objects','create','recent','defaults','prefs','overview','vertices','reverse','convert','properties','hot','copy','units','status7','messages','tools','topics','helpIndex','tables','howto','tutorial7','lesson71','toolCopies','about'].map(k=>command(k,ns[k],key===k?'on':'')).join('')}</div>
 <section class="f7pane"></section></div><div class="f7bottom">${command('manual7',t('新版图解','7.0 guide'))}<span class="f7msg"></span>${command('howto',t('操作指南','How do I…'))}</div>`
 d.scrollTop=0
 q('.f7nav .on')?.scrollIntoView({block:'nearest'})
 const pane=q('.f7pane')
 pane.innerHTML=`<h2>${ns[key]}</h2><div class="f7view"></div>`
 const v=q('.f7view')
 if(key==='home'){
    v.innerHTML=`<div class="hint">${t('直接编辑当前工程。修改模型后请重新计算，Ctrl + Z 可撤销模型修改。','Edit the active project. Re-run after a change. Use Ctrl+Z to undo model edits.')}</div><div class="f7grid">${shortcuts().map(([k,i,s,d])=>`<button type="button" class="f7tile" data-act="${k}">${icon(i)}<b>${s}</b><small>${d}</small></button>`).join('')}</div><div class="f7row">${command('library',t('按原版菜单查找','Browse original commands'))}${command('adv:LID_CONTROLS',t('海绵设施','LID'))}${command('channel',t('河道断面','Transects'))}${command('arch',t('拱形管','Arch pipes'))}${command('mapout',t('导出地图','Export map'))}${command('opts:FILES',t('接口文件设置','Interface files'))}${command('simulate',t('运行模拟','Run simulation'),'go')}</div>`;
    note(t('所有计算仍使用 EPA SWMM 5.1.010。','Calculations use EPA SWMM 5.1.010.'));return
 }
 const rt={inputPlot,helpIndex:HelpDesk7.browse,tables:v=>HelpTables7.render(v,number),lesson71:v=>Lesson71.render(v),menus:Pro7.menus,topics:Pro7.topics,howto:Pro7.howto,tutorial7:Pro7.tutorial,messages,objects,selectall:objects,create:objects,status7:statusView,tools,properties,about,library,summary,recent,prefs:preferences,defaults:preferences,hot,toolCopies,overview,units,copy,vertices,reverse:linkChange,convert:linkChange};
 const result=rt[key]?.(v);result?.catch?.(ex=>note(ex.message,true))
}
function leave(fn){close();return fn()}
function readyMap(){if(page!=='map')navigate('map');return cart.access7()}
function requireResults(){if(!meta)throw Error(t('请先运行有效的模型。','Run a valid model first.'))}
async function go(id){
 if(id==='close')return close()
 if(names()[id])return show(id)
 const [key,value]=id.split(':')
 if(id==='print:setup')return leave(()=>Flow7Print.setup())
 if(key==='saveResults'||key==='loadResults')return guarded(()=>Pro7[key]())
 if(key==='tables')return show('tables',Number(value))
 if(['adv','editor','opts','manage','plots','analytics','combine','channel','mapout','arch','print'].includes(key))requestAnimationFrame(()=>{
    const d=Array.from(document.querySelectorAll('dialog[open]:not(#f7)')).at(-1)
    if(d)d.dataset.flowRoute=id
 })
 if(key==='plots'||key==='analytics'){
   if(!(key==='analytics'&&value==='calibration')&&!(key==='plots'&&['profile','routes','profileStyle'].includes(value)))requireResults()
   return leave(()=>key==='plots'?Flow7Plots.open(value):Flow7Analytics.open(value))
 }
 if(key==='manage')return leave(()=>FlowManage7.open(value))
 if(key==='editor')return leave(()=>{
   const opened=Flow7Editor.open(value)
   if(opened&&id.endsWith(':preview')&&document.querySelector('#fe7 .fe-art svg'))document.querySelector('#fe7 [data-act=zoom]')?.click()
   return opened
 })
 if(key==='map7')return leave(()=>{readyMap();return Flow7Map.route(Number(value))})
 if(key==='bar')return Pro7.toggleBar(value)
 if(key==='choice')return Pro7.choose(value)
 if(key==='prop')return Pro7.propertyCommand(value)
 if(key==='grid')return leave(()=>{
   if(page!=='model'||!activeView?.section||!Inp.sections.includes(activeView.section)||['OPTIONS','TITLE'].includes(activeView.section))dataTab('JUNCTIONS')
   return Inp.command(value)
 })
 if(key==='draw')return leave(()=>{readyMap();cart.tool(value)})
 if(key==='browser')return leave(()=>{dataTab('OPTIONS');activeView.goto('*')})
 if(key==='animation'){
   requireResults();return leave(()=>{readyMap();$('#timeSlider')?.focus();$('#playback')?.scrollIntoView({block:'nearest'})})
 }
 if(key==='carttab')return leave(()=>{readyMap();Flow7Map.open();if(value==='rect')$('#m7rect')?.click();else if(value==='batch'){const el=$('#m7edit');if(el)el.open=true}else $('#m7tab'+value)?.click()})
 if(key==='arch')return leave(()=>Flow7Arch.open())
 if(key==='mapout')return leave(()=>Flow7MapExport.open())
 if(key==='opts')return leave(()=>Flow7Options.open(value))
 if(key==='channel')return leave(()=>Flow7Channel.open())
 if(key==='data')return leave(()=>dataTab(value))
 if(key==='adv')return leave(()=>Flow7Advanced.open(value))
 if(key==='legend'){
    requireResults()
    if(!meta.ids[value]?.length)throw Error(t('当前结果中没有这类对象。','Missing object type in current results.'))
    return leave(()=>{let a=readyMap(),k='legend_'+value;let same=cart.kind===value;a.show[k]=!same||a.show[k]===false;let sel=$('#kind');sel.value=value;sel.onchange({target:sel});a.draw()})
 }
 if(key==='auto'){
   if(value==='on'&&!Flow7Map.units(model).ratio)throw Error(t('先在地图工作台中设置米或英尺地图单位与模型流量单位。','Set projected map units and flow units first.'))
   return leave(()=>{readyMap();cart.autoLength=value==='on';toast(cart.autoLength?t('拖动节点和折点时将重算平面管长。','Moves will recalculate planar lengths.'):t('已停用自动管长，新增管道默认 100 米或等值英尺。','Auto length off. New conduits default to 100 m or equivalent.'))})
 }
 if(key==='layer')return leave(()=>{let a=readyMap();a.show[value]=!a.show[value];a.draw()})
 if(key==='tab'){
   if(!runData)throw Error(t('请先运行模型或载入结果。','Run a model or load results first.'))
   return leave(()=>{navigate('results');let tab=$('.rs-tabs [data-tab="'+value+'"]');if(tab){tab.click();if(id==='tab:report:summary')$('.rs-report-tables')?.click()}else toast(t('当前结果不含该视图。','Unavailable for these results.'),true)})
 }
 const actions={
  cart:()=>{readyMap();Flow7Map.open()},combine:()=>Flow7Combine.open(),print:()=>Flow7Print.open(),

  new:()=>example(0),open:openFile,save:()=>save(),as:()=>save(true),simulate,model:()=>dataTab('OPTIONS'),audit:()=>navigate('audit'),
  map:()=>{readyMap();cart.tool('select')},find:()=>{readyMap();$('#search').focus();$('#search').select()},
  delete:()=>{const a=readyMap();if(a.sel)cart.remove();else toast(t('请先选中地图对象。','Select an object on the map.'))},
  fit:()=>readyMap().fit(),svg:()=>{readyMap();cart.export()},zoomIn:()=>{readyMap();$('#zoomIn').click()},zoomOut:()=>{readyMap();$('#zoomOut').click()},
  background:()=>readyMap().backdrop(),removebg:()=>readyMap().setBg(null),
  manual7:()=>api('guide7').catch(err=>toast(err.message,true)),guide:showTaskGuide,learn:()=>FlowLearn.open(),exit:()=>api('close7'),
  rpt:()=>api('export',{key:'rpt',name}).then(p=>p&&toast(p)),
 };
 if(id==='rpt'&&!runData?.report)throw Error(t('请先生成运行报告。','Generate a report first.'))
 
 if(id==='exit'&&!await Pro7.offer())return
 if(id==='exit'&&!await confirmAction(t('退出 Flowline？','Exit Flowline?')))return
 if(!actions[id])throw Error('Missing action '+id)
 return leave(actions[id])
}
async function confirmAction(s){return window.confirm(s)}
function inputPlot(v){
 const types=[
   ['CURVES','chart-spline',t('曲线','Curves'),t('泵、调蓄、分流、断面、控制、流量关系与潮位','Pump, storage, diversion, shape, control, rating and tidal')],
   ['TRANSECTS','layers',t('天然河道断面','Channel transects'),t('桩号、高程、主槽、滩地与试读水深','Stations, elevation, channel, overbanks and test depth')],
   ['TIMESERIES','cloud-rain',t('时间序列','Time series'),t('按日期或累计小时查看时序输入','Review inputs by date or elapsed hours')]
 ]
 const keys=k=>[...new Map(model.rows(k).filter(r=>k!=='TRANSECTS'||r[0]?.toUpperCase()==='X1').map(r=>r[k==='TRANSECTS'?1:0]).filter(Boolean).map(s=>[s.toUpperCase(),s])).values()]
 const sets=types.map(([k])=>keys(k))
 v.innerHTML='<p class="hint">'+t('直接查看当前工程的输入数据，无需先运行模拟。选择编号打开大图，可复制或打印。','Inspect input data before simulation. Choose an ID to view, copy or print its plot.')+'</p>'+types.map(([k,i,s,h],j)=>{
  const items=sets[j]
  return '<div class="f7item"><div><b>'+icon(i)+' '+s+' · '+items.length+'</b><small>'+h+'</small></div><div class="f7row">'+(items.length?'<select style="max-width:14em" aria-label="'+e(s)+'" data-pick="'+j+'">'+items.map((m,n)=>'<option value="'+n+'">'+e(m)+'</option>').join('')+'</select>':'')+'<button class="op" data-input-plot="'+j+'">'+(items.length?t('预览','View'):t('新建','New'))+'</button></div></div>'
 }).join('')
 v.onclick=ev=>{
   const el=ev.target.closest('[data-input-plot]');if(!el)return
   const j=Number(el.dataset.inputPlot),k=types[j][0],arg=sets[j][Number(q('[data-pick="'+j+'"]')?.value)]||''
   leave(()=>{
     const river=k==='TRANSECTS',opened=river?Flow7Channel.open(arg):Flow7Editor.open(k,arg)
     if(!arg||!opened)return
     if(document.querySelector(river?'#ch7graph svg':'#fe7 .fe-art svg'))document.querySelector(river?'#ch7enlarge':'#fe7 [data-act=zoom]')?.click()
   })
 }
}
function library(v){
 const groups={all:t('全部','All'),main:t('主菜单','Main menus'),popup:t('快捷菜单','Context menus'),form:t('窗体与控件','Forms and controls'),data:t('数据区段','Data sections')};
 const rows=Flow7Catalog.concat(Inp.sections.map(k=>['data',k,Inp.name(k,'en')||k,Inp.name(k,'zh')||k,linked(k)]));
 v.innerHTML=`<p class="hint">${t('按中英文菜单名检索。所有命令在本应用中操作。点击分组可查看下级命令。','Search in Chinese or English. Commands open within Flowline. Choose a group to see its commands.')}</p>
 <div class="f7row"><input id="f7search" type="search" placeholder="${t('例如  校准、降雨、Report、LID','E.g. calibration, rainfall, LID')}" aria-label="Search"><select id="f7group">${Object.entries(groups).map(([k,n])=>`<option value="${k}">${n}</option>`).join('')}</select><span id="f7count"></span></div><div class="f7items"></div>`
 const render=()=>{
   const text=q('#f7search').value.toLowerCase().trim().split(/\s+/),g=q('#f7group').value
   const picked=rows.filter(row=>(g==='all'||row[0]===g)&&text.every(x=>row.join(' ').toLowerCase().includes(x)))
   q('#f7count').textContent=picked.length+' / '+rows.length
   q('.f7items').innerHTML=picked.map(row=>{
     let [kind,id,en,zh,act]=row
     const group=act==='group',part=window.Flow7Limits?.[id];
     return `<div class="f7item ${group?'f7group':''}"><div><b>${e(lang==='zh'?zh:en)}</b><small>${e(lang==='zh'?en:id)}</small>${part?'<small class="f7limit">'+e(t(part,'Partial match · check the comparison sheet.'))+'</small>':''}</div>${group?'<button class="op mini" data-section="'+e(en)+'">'+t('展开','Expand')+'</button>':command(act,t('对应工具','Open tool'),'mini')}</div>`
   }).join('')||`<p>${t('没有匹配项','No matches')}</p>`
 }
 q('.f7items').onclick=event=>{let b=event.target.closest('[data-section]');if(b){q('#f7search').value=b.dataset.section;q('#f7group').value='all';render()}}
 q('#f7search').oninput=q('#f7group').onchange=render;render();q('#f7search').focus()
}
function summary(v){
 const options=Object.fromEntries(model.rows('OPTIONS')),sc=model.rows('SUBCATCHMENTS'),metric=['LPS','CMS','MLD'].includes(options.FLOW_UNITS?.toUpperCase())
 const area=sc.reduce((a,r)=>a+Number(r[3]),0)
 const total=secs=>secs.reduce((a,s)=>a+model.rows(s).length,0)
 const entries=[
  [t('总汇水面积','Total area'),Number.isFinite(area)?num(area,4)+(metric?' ha':' ac'):'—'],
  [t('节点','Nodes'),total(nodeSecs)],[t('管段','Links'),total(linkSecs)],
  [t('流量单位','Flow units'),options.FLOW_UNITS||'CFS'],[t('汇流','Routing'),options.FLOW_ROUTING||'—'],[t('入渗','Infiltration'),options.INFILTRATION||'—']]
 const multi=new Set(['SNOWPACKS','HYDROGRAPHS','TIMESERIES','PATTERNS','CURVES','LID_CONTROLS'])
 const custom=['RAINGAGES','SUBCATCHMENTS','AQUIFERS','SNOWPACKS','HYDROGRAPHS',...nodeSecs,...linkSecs,'POLLUTANTS','LANDUSES','CURVES','TIMESERIES','PATTERNS','LID_CONTROLS']
 const counts=custom.map(k=>[k,multi.has(k)?new Set(model.rows(k).map(r=>r[0].toUpperCase())).size:model.rows(k).length])
 v.innerHTML=`<div class="f7stats">${entries.map(([k,x])=>`<div><small>${e(k)}</small><strong>${e(x)}</strong></div>`).join('')}</div><p class="hint">${t('按对象编号去重统计','Objects by unique ID')}</p><div class="f7cols">${counts.map(([k,n])=>command(linked(k),(nm(k)||k)+'  ·  '+n)).join('')}</div><p class="hint">${t('以下按数据行计数，点击可进入编辑。','Data row counts. Select a section to edit it.')}</p><div class="f7cols">${Inp.sections.map(k=>command(linked(k),(nm(k)||k)+'  ·  '+model.rows(k).length)).join('')}</div>`
}
async function recent(v){
 const list=await api('listRecent7')
 if(!v.isConnected)return
 v.innerHTML=`<p class="hint">${settings.remember?t('已在本机记住最近 10 个模型路径，可在界面设置中关闭。','Last ten model paths saved on this PC. Disable in Display.'):t('本次会话读取或保存的 INP。默认不长期记录路径。','Session paths only. Enable history in Display to retain them.')}</p>`+list.map((p,i)=>`<button class="op f7recent" data-recent="${i}">${e(p)}</button>`).join('')+command('open',t('浏览文件…','Browse…'),'go')
 all('[data-recent]').forEach(b=>b.onclick=()=>leave(()=>replace(()=>api('recent7',{path:list[b.dataset.recent]}))))
}
async function saveCfg(next){await api('changePrefs7',{values:next});settings=next;fitSettings();Pro7.load(next)}
function preferences(v){Pro7.preferences(v,currentPage==='prefs')}
function units(v){Pro7.units(v)}
async function guarded(fn){
 if(busy)return
 busy=true;const view=q('.f7main');view.inert=true;note(t('正在处理…','Working…'))
 try{await fn()}catch(ex){note(ex.message||String(ex),true)}finally{busy=false;view.inert=false}
}
async function toolCopies(v){
 const s=await api('bridge7',{op:'status'})
 if(!v.isConnected)return
 v.innerHTML=`<p class="hint">${t('从外部工具接收修改，核对差异后再应用到模型。','Review changes from external tools before applying them.')}</p>
 <div class="f7card">${s.path?`<input class="f7path" readonly value="${e(s.path)}"><div class="f7row"><button type="button" class="op" id="f7copy">${t('复制文件路径','Copy path')}</button><button type="button" class="op" id="f7folder">${t('打开工作目录','Show folder')}</button></div>`:command('tools',t('配置外部工具','Configure tools'))}
 <button class="op" id="f7review" ${s.path?'':'disabled'}>${t('核对副本变化','Compare working file')}</button><div id="f7diff"></div></div>`
 if(!s.path)return
 q('#f7folder').onclick=()=>guarded(async()=>{await api('bridge7',{op:'folder'});note('Working.inp')})
 q('#f7copy').onclick=async()=>{q('.f7path').select();try{await navigator.clipboard.writeText(s.path)}catch{if(!document.execCommand('copy'))return note('Ctrl + C')}note(t('路径已复制','Copied'))}
 q('#f7review').onclick=()=>guarded(async()=>{
  const original=source,r=await api('bridge7',{op:'review',text:source})
  let d=q('#f7diff');d.replaceChildren()
  if(r.same)return note(t('副本还没有已保存的改动。','No saved changes.'))
  note(t('请核对修改和删除的区段。','Review modified and removed sections.'))
  d.innerHTML=`<p>${t('按行比较，显示每个区段的首处差异。格式变化也可能计入。','Line comparison, first change in each section. Formatting may count.')}</p>`+
    r.changes.map(z=>`<div class="f7delta"><b>${e(z.id)}　${z.before} → ${z.after}</b><code>− ${e(z.left)}</code><code>+ ${e(z.right)}</code></div>`).join('')+
    `<details><summary>${t('核对完整文本','Inspect all text')}</summary><textarea readonly>${e(r.text)}</textarea></details><button class="op go" id="f7apply">${t('应用到内存并保留撤销','Apply as an undoable edit')}</button>`
  q('#f7apply').onclick=async()=>{
   try{
     const check=await api('bridge7',{op:'review',text:source})
     if(source!==original||check.text!==r.text)throw Error(t('副本又有变化，请重查。','The file changed. Compare again.'))
     if(!await confirmAction(t('将用副本替换当前模型并清空过期结果。磁盘原件不变，继续吗？','Replace the in-memory model and clear old results? The original file stays unchanged.')))return
     close();cart.reset();edit(r.text,true)
   }catch(ex){note(ex.message,true)}
  }
 })
}
function hot(v){
 const entries=model.rows('FILES'),use=entries.find(x=>x[0]?.toUpperCase()==='USE'&&x[1]?.toUpperCase()==='HOTSTART')
 v.innerHTML=`<p class="hint">${t('用一次模拟结束时的水力状态开始下一次计算。两个模型的节点、管段、污染物、单位和顺序需要兼容。','Start the next run from a saved state. Match the network, IDs, order, pollutants and units.')}</p>
 <div class="f7card"><strong>${t('本次模拟的初始状态','Starting conditions')}</strong><p class="f7long">${e(use?.slice(2).join(' ')||t('使用模型自身初值','Model initial values'))}</p>
 <div class="f7row"><button type="button" class="op" id="f7use">${t('选择 HSF 文件…','Choose HSF…')}</button><button type="button" class="op" id="f7unlink" ${use?'':'disabled'}>${t('解除引用','Unlink')}</button>${command('opts:FILES',t('接口文件设置','Interface files'))}</div></div>
 <div class="f7card"><strong>${t('另存模拟末态','Save final state')}</strong><p>${t('使用当前设置独立复算，最多十分钟。另选新文件名。不会替换原有模拟结果。','Runs the current model separately, with a ten minute limit. Choose a new file. Your current results stay open.')}</p><button type="button" class="op go" id="f7hotrun">${t('复算并保存 HSF…','Run & save HSF…')}</button><div id="f7hotout"></div></div>`
 Pro7.hot(v)
 const link=p=>{
  const m=Inp.parse(source);let rows=m.rows('FILES').filter(r=>!(r[0]?.toUpperCase()==='USE'&&r[1]?.toUpperCase()==='HOTSTART'))
  if(p)rows.push(['USE','HOTSTART','"'+p+'"'])
  m.setRows('FILES',rows);edit(m.text(),true);hot(v);note(t('初始状态已更新，需重新运行模型。','Initial state updated. Run the model again.'))
 }
 q('#f7use').onclick=()=>guarded(async()=>{let p=await api('pickHot7');if(p)link(p);else note('')})
 q('#f7unlink').onclick=()=>link(null)
 q('#f7hotrun').onclick=()=>guarded(async()=>{
   let res=await api('bridge7',{op:'hot',text:source});note('')
   if(res)q('#f7hotout').innerHTML=`<p class="f7long">${e(res.path)} · ${res.size} bytes</p><pre>${e(res.warnings.join('\n'))}</pre>`
 })
}
function overview(v){
 const a=readyMap();const [x,y,X,Y]=a.base.bounds;
 const scale=Math.min(840/Math.max(.01,X-x),435/Math.max(.01,Y-y))
 const point=([u,b])=>[455+(u-(x+X)/2)*scale,245-(b-(y+Y)/2)*scale]
 const pos=o=>o.pts.map(p=>point(p).join(',')).join(' ')
 const scene=a.base.items.filter(o=>o.pts.length).sort((a,b)=>b.pts.length-a.pts.length).map(o=>{
  if(o.t==='sub')return `<polygon points="${pos(o)}" stroke="#348776" fill="#c5e5d8"/>`
  if(o.t==='link')return `<polyline points="${pos(o)}" stroke-width="2" stroke="#13537b" fill="none"/>`
  let [x,y]=point(o.pts[0]);return `<circle cx="${x}" cy="${y}" r="4" fill="${o.t==='gage'?'#c55429':'#11364f'}"/>`
 }).join('')
 v.innerHTML=`<p class="hint">${t('点击全图选择新的视图中心。橙框示意当前可视范围。','Click to recenter the map. Orange indicates the viewport.')}</p><svg class="f7overview" viewBox="0 0 910 490">${scene}<rect stroke="#cd692d" stroke-width="3" fill="#de873222"/></svg>`
 const svg=q('.f7overview')
 function update(){
   const r=a.transform(),p=point(r.from([0,0])),b=point(r.from([r.w,r.h]))
   const rect=q('rect',svg);['x','y','width','height'].forEach((k,i)=>rect.setAttribute(k,[...p,b[0]-p[0],b[1]-p[1]][i]))
 }
 update()
 svg.onclick=ev=>{
   let p=new DOMPoint(ev.clientX,ev.clientY).matrixTransform(svg.getScreenCTM().inverse())
   a.view.x=(p.x-455)/scale+(x+X)/2;a.view.y=(245-p.y)/scale+(y+Y)/2
   a.draw();update()
 }
}
function copy(v){Pro7.copy(v)}
function vertices(v){
 const a=readyMap(),items=a.base.items.filter(o=>o.t==='link'||o.t==='sub')
 if(!items.length){v.innerHTML=command('map',t('请先绘制汇水区或管段','Draw a catchment or link first'));return}
 v.innerHTML=`<p class="hint">${t('按顺序编辑汇水区边界或管段中间折点。修改几何后，核对并按需要重算面积、管长和坡度。','Edit polygon vertices or interior link bends in order. Review areas, lengths and slopes after changing geometry.')}</p>
 <div class="f7row"><select aria-label="Object">${items.map((o,i)=>`<option value="${i}" ${o===a.sel?'selected':''}>${e(nm(o.s))} · ${e(o.id)}</option>`).join('')}</select><button id="f7add" class="op">${t('添加顶点','Add vertex')}</button><button id="f7write" class="op go">${t('应用几何','Apply geometry')}</button></div>
 <div class="f7split"><div id="f7points"></div><svg id="f7line" viewBox="0 0 340 340"></svg></div>`
 let o,rows,s
 function preview(){
   const p=rows.map(x=>x.map(Number))
   if(o.t==='link'){const A=a.base.nodes.get(o.r[1]?.toUpperCase())?.pts[0],B=a.base.nodes.get(o.r[2]?.toUpperCase())?.pts[0];if(A)p.unshift(A);if(B)p.push(B)}
   let svg=q('#f7line');svg.replaceChildren()
   if(!p.length||!p.flat().every(Number.isFinite))return
   const xs=p.map(x=>x[0]),ys=p.map(x=>x[1]),X=Math.max(...xs),x=Math.min(...xs),Y=Math.max(...ys),y=Math.min(...ys),scale=295/Math.max(X-x,Y-y,.001)
   const pts=p.map(([i,j])=>[170+(i-(x+X)/2)*scale,170-(j-(y+Y)/2)*scale])
   svg.innerHTML=`<${o.t==='sub'?'polygon':'polyline'} fill="${o.t==='sub'?'#ceebde':'none'}" stroke="#177968" stroke-width="2" points="${pts.map(x=>x.join(',')).join(' ')}"/>`+pts.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="4" fill="#116c61"/><text x="${x+5}" y="${y-4}" font-size="12">${o.t==='sub'?i+1:i}</text>`).join('')
 }
 function paint(){
   q('#f7points').innerHTML=rows.map((p,i)=>`<div class="f7row"><b>${i+1}</b>${[0,1].map(j=>`<input type="number" step="any" aria-label="${i+1} ${j?'Y':'X'}" data-cell="${i},${j}" value="${e(p[j])}">`).join('')}<button class="op" data-insert="${i}" title="Insert">＋</button><button class="op" data-drop="${i}" title="Remove">−</button></div>`).join('')
   all('[data-cell]').forEach(el=>el.oninput=()=>{const [i,j]=el.dataset.cell.split(',');rows[i][j]=el.value;preview()})
   all('[data-insert]').forEach(el=>el.onclick=()=>{const i=+el.dataset.insert,p=rows[i],n=rows[i+1]||rows[0];rows.splice(i+1,0,p.map((x,j)=>(Number(x)+Number(n[j]))/2));paint()})
   all('[data-drop]').forEach(el=>el.onclick=()=>{rows.splice(+el.dataset.drop,1);paint()})
   preview()
 }
 const sel=q('select')
 sel.onchange=()=>{o=items[+sel.value];s=o.t==='sub'?'POLYGONS':'VERTICES';rows=model.rows(s).filter(x=>x[0]?.toUpperCase()===o.id.toUpperCase()).map(r=>r.slice(1,3));paint()}
 sel.onchange()
 q('#f7add').onclick=()=>{rows.push(['','']);paint();all('[data-cell]').at(-2).focus()}
 q('#f7write').onclick=()=>{
  if(rows.some(z=>z.length!==2||z.some(x=>String(x).trim()===''||!Number.isFinite(Number(x)))))return note(t('每行都要填写有效 X、Y。','Enter valid X and Y.'),true)
  let keys=rows.map(z=>z.map(Number).join(' '));if(keys.some((v,i)=>i&&keys[i-1]===v))return note(t('相邻顶点不能重复。','Consecutive points must differ.'),true)
  if(s==='POLYGONS'){
   const dx=Number(rows[0]?.[0]),dy=Number(rows[0]?.[1]);let area=0
   rows.forEach(([x,y],i)=>{let [u,b]=rows[(i+1)%rows.length];area+=(x-dx)*(b-dy)-(y-dy)*(u-dx)})
   if(new Set(keys).size<3||!Number.isFinite(area)||Math.abs(area)<1e-10)return note(t('多边形至少要有三个不共线顶点。','Use at least three non-collinear vertices.'),true)
  }
  const m=Inp.parse(source),arr=m.rows(s),allrows=[],next=rows.map(p=>[o.id,...p.map(String)]);let added=false
  for(let r of arr){if(r[0]?.toUpperCase()===o.id.toUpperCase()){if(!added)allrows.push(...next);added=true}else allrows.push(r)}
  if(!added)allrows.push(...next);m.setRows(s,allrows);
  try{if(cart.autoLength&&o.s==='CONDUITS')Flow7Map.setAuto(m,o.s,o.id)}catch(ex){return note(ex.message,true)}
  close();edit(m.text(),true)
 }
}
function linkChange(v){
 const flip=currentPage==='reverse'
 const a=readyMap(),items=a.base.items.filter(o=>flip?o.t==='link':o.t==='node'||o.t==='link')
 if(!items.length){v.innerHTML=command('map',t('先在地图上建模','Draw objects first'));return}
 v.innerHTML=`<p class="hint">${flip?t('交换上下游、进出口偏移和进出口损失，反排折点并反转初始流量。请重新检查止回阀、控制规则和纵剖面。','Swap ends, offsets and loss factors. Reverse bends and the initial flow sign. Revisit check valves, controls and profiles.'):t('保留 ID、位置和节点高程或管段两端。新类型有独立参数，转换前请核对预览，转换后请检查关联和单位。','Keep IDs, geometry and elevation or end nodes. Review the new parameters, dependencies and units.')}</p><div class="f7row"><select id="f7obj" aria-label="Object">${items.map((o,i)=>`<option value="${i}" ${a.sel===o?'selected':''}>${e(nm(o.s))} · ${e(o.id)}</option>`).join('')}</select><select id="f7target" aria-label="Target" ${flip?'hidden':''}></select></div><div id="f7changes"></div>`
 const sel=q('#f7obj'),dst=q('#f7target')
 function paint(){
   const o=items[+sel.value],m=Inp.parse(source),s=o.s,rows=m.rows(s),match=r=>r[0]?.toUpperCase()===o.id.toUpperCase()
   const i=rows.findIndex(match),r=rows[i];let d=[...r],to=flip?s:dst.value
   if(flip){
     ;[d[1],d[2]]=[r[2],r[1]]
     if(s==='CONDUITS'&&r.length>5){d[5]=r[6]||'0';d[6]=r[5]||'0'}
     if(s==='CONDUITS'&&r.length>7&&Number.isFinite(+r[7]))d[7]=String(-Number(r[7]))
     rows[i]=d;m.setRows(s,rows)
     const verts=m.rows('VERTICES'),reversed=verts.filter(match).reverse()
     m.setRows('VERTICES',verts.map(r=>match(r)?reversed.shift():r))
     m.setRows('LOSSES',m.rows('LOSSES').map(z=>match(z)?[z[0],z[2]||'0',z[1]||'0',...z.slice(3)]:z))
   }else{
     const options={JUNCTIONS:[3,0,0,0],STORAGE:[3,0,'FUNCTIONAL',0,0,100,0,0],OUTFALLS:['FREE','NO'],DIVIDERS:[model.rows('CONDUITS').find(x=>x[1]===r[0])?.[0]||'*','OVERFLOW',3,0,0,0],CONDUITS:[100,settings.roughness,0,0,0,0],PUMPS:['*','ON',0,0],WEIRS:['TRANSVERSE',0,3.33,'NO',0,0,'YES'],OUTLETS:[0,'FUNCTIONAL/DEPTH',1,1,'NO'],ORIFICES:['SIDE',0,.65,'NO']}
     d=[...r.slice(0,o.t==='link'?3:2),...options[to]].map(String);m.moveRow(s,r,to,d)
     if(o.t==='link'){
       const xs=m.rows('XSECTIONS').filter(x=>!match(x));if(['CONDUITS','WEIRS','ORIFICES'].includes(to))xs.push([o.id,...(to==='WEIRS'?['RECT_OPEN','1','1']:['CIRCULAR','1','0']),'0','0','1'])
       m.setRows('XSECTIONS',xs);m.setRows('LOSSES',m.rows('LOSSES').filter(x=>!match(x)))
     }
   }
   const host=q('#f7changes')
   host.innerHTML=`<div class="f7card"><b>${e(nm(s))}</b><pre>${e(r.join('　'))}</pre><b>→　${e(nm(to))}</b><pre>${e(d.join('　'))}</pre><p>${flip?'':t('替换类型专用参数。管段转换将同步重置断面，移除原局部损失。','This replaces type-specific parameters. A link conversion resets the cross-section and removes its old loss record.')}</p><button id="f7change" class="op go">${t('确认修改并检查','Apply & inspect')}</button></div>`
   q('#f7change').onclick=()=>{if(to==='DIVIDERS'&&d[2]==='*')return note(t('请先添加至少一条出流管。','An outgoing conduit is required.'),true);close();edit(m.text(),true);const a=cart.access7();a.select(a.base.items.find(z=>z.s===to&&z.id===o.id),true)}
 }
 sel.onchange=()=>{let o=items[+sel.value];dst.innerHTML=(o.t==='node'?nodeSecs:linkSecs).filter(s=>s!==o.s).map(k=>`<option value="${k}">${e(nm(k))}</option>`).join('');paint()}
 dst.onchange=paint;sel.onchange()
}
async function tools(v){
 const call=(op,a={})=>api('external7',{op,...a})
 let list=await call('list')
 const macros=['$PROJDIR','$SWMMDIR','$INPFILE','$RPTFILE','$OUTFILE','$RIFFILE']
 function paint(){
   v.innerHTML=`<p class="hint">${t('只选择可信的本机应用。启动前核对参数，新建单独的工作副本。参数和工具仅保存在本机，模型不能指定程序。','Choose trusted desktop apps. Review arguments before creating a separate working copy. Tool settings stay on this PC.')}</p><div id="f7tools">${list.map((r,i)=>`<div class="f7item" data-tool="${i}"><div style="min-width:0"><b>${e(r.title)}</b><small class="f7long">${e(r.program)}</small></div><div class="f7row" style="flex-shrink:0">${[['up','↑'],['down','↓'],['edit',t('编辑','Edit')],['delete',t('移除','Remove')],['run',t('启动','Run')]].map(([k,l])=>`<button class="op ${k==='run'?'go':''}" data-op="${k}">${l}</button>`).join('')}</div></div>`).join('')}</div><div class="f7row"><button id="f7newtool" class="op go">＋ ${t('添加工具','Add tool')}</button>${command('toolCopies',t('核对已有副本','Review last copy'))}</div><div id="f7edittool"></div>`
   q('#f7newtool').onclick=()=>editTool({})
   all('[data-op]').forEach(b=>b.onclick=()=>guarded(async()=>{
      let op=b.dataset.op,r=list[+b.closest('[data-tool]').dataset.tool]
      if(op==='edit'){editTool(r);return note('')}
      if(op==='run'){
        note(t('请完成外部应用操作。等待模式会在外部应用退出后继续。','Finish in the external program. Wait mode resumes on exit.'))
        let res=await call(op,{key:r.key,text:source,job:meta?.job})
        if(!res)return note('')
        if(res.waiting){
          let stop=false
          const b=document.createElement('button');b.type='button';b.className='op go';b.id='f7detach'
          b.textContent=t('停止等待，保留副本','Stop waiting, keep files')
          b.onclick=()=>{stop=true;b.disabled=true}
          q('.f7bottom').append(b);b.focus()
          note(t('正在等待外部应用。停止等待不会关闭外部程序。','Waiting for the external app. Stop waiting leaves it open.'))
          try{
            do{
              await new Promise(ok=>setTimeout(ok,350))
              Object.assign(res,await call(stop?'detach':'poll',{token:res.token}))
            }while(res.waiting)
          }finally{b.remove()}
          if(stop)return note(t('已停止等待。可稍后核对副本 · ','Detached. Review later · ')+res.path)
        }
        if(res.review&&res.code===0){
          show('toolCopies')
          for(let j=0;j<60&&!q('#f7review');j++)await new Promise(ok=>setTimeout(ok,50))
          queueMicrotask(()=>setTimeout(()=>q('#f7review')?.click(),40))
        }
        return note((res.code===null?'':'Exit '+res.code+' · ')+res.path,!!res.code)
      }
      list=await call(op,{key:r.key});paint();note('')
   }))
 }
 function editTool(r){
    const host=q('#f7edittool')
    host.innerHTML=`<div class="f7card"><label>${t('名称','Tool name')}<input maxlength="64" id="tn7" value="${e(r.title)}"></label>
    ${[['program','EXE'],['directory',t('工作目录 · 留空使用副本目录','Working directory · defaults to project copy')]].map(([k,label])=>`<small>${label}</small><div class="f7row"><input style="flex:1" readonly id="t${k}7" value="${e(r[k])}"><button class="op" data-browse="${k}">${t('选择…','Browse…')}</button></div>`).join('')}
    <div class="f7row"><small>${t('工作目录宏','Working directory macros')}</small>${macros.slice(0,2).map(k=>`<button class="op" data-foldermacro="${k}">${k}</button>`).join('')}<button class="op" data-foldermacro="">${t('默认','Default')}</button></div>
    <label>${t('参数 · 每行一个。OUT、RPT 指向隔离副本，尚未计算时可由工具填入。','One argument per line. OUT and RPT point to isolated copies or new files if no run exists.')}<textarea id="ta7" rows="3">${e(r.args??'$INPFILE')}</textarea></label>
    <div class="f7row">${macros.map(k=>`<button class="op" data-macro="${k}">${k}</button>`).join('')}</div>
    <label>${t('运行时锁定当前窗口','Wait for the app to exit')}<input type="checkbox" id="tw7" ${r.wait?'checked':''}></label>
    <label>${t('退出后核对副本改动（同时启用等待）','Review changes on exit (also waits)')}<input type="checkbox" id="tr7" ${r.review?'checked':''}></label>
    <div class="f7row"><button class="op go" id="tok7">${t('保存工具','Save tool')}</button><button class="op" id="tx7">${t('取消','Cancel')}</button></div></div>`
    all('[data-browse]').forEach(b=>b.onclick=()=>guarded(async()=>{
       const k=b.dataset.browse,exe=k==='program',p=await call(exe?'select':'directory')
       if(p){q('#t'+k+'7').value=p;if(exe&&!q('#tn7').value)q('#tn7').value=p.split('\\').at(-1).replace(/\.exe$/i,'')}
       note('')
    }))
    all('[data-foldermacro]').forEach(b=>b.onclick=()=>{q('#tdirectory7').value=b.dataset.foldermacro})
    all('[data-macro]').forEach(b=>b.onclick=()=>{let x=q('#ta7');x.value+=(x.value?'\n':'')+b.dataset.macro})
    q('#tx7').onclick=()=>paint()
    q('#tok7').onclick=()=>guarded(async()=>{
       list=await call('save',{key:r.key,title:q('#tn7').value,program:q('#tprogram7').value,directory:q('#tdirectory7').value,args:q('#ta7').value,wait:q('#tw7').checked,review:q('#tr7').checked})
       paint();note(t('工具已保存','Saved tool'))
    })
    host.scrollIntoView({block:'nearest'})
 }
 if(!v.isConnected)return
 paint()
}
function about(v){
 const tab=(i,title)=>`<button class="op" type="button" data-info72="${i}" aria-pressed="${!i}" aria-controls="info72-${i}">${title}</button>`
 v.innerHTML=`<div class="f7row">${tab(0,t('软件介绍','Description'))}${tab(1,t('使用声明','Disclaimer'))}</div>
 <div class="f7card" id="info72-0"><strong>Flowline 7.0　/　Windows x64</strong><p>${t('双语桌面应用。用 EPA SWMM 5.1.010 模拟单场降雨或连续时段的产流、管网输送及水质变化。','Bilingual desktop app. Use EPA SWMM 5.1.010 to model runoff, drainage and water quality for a storm or a continuous period.')}</p><p>${t('从场地建模开始，比较设计方案、制作分析图，或在实操课程中练习。通过原版功能索引可直接打开对应工具。','Build a site model, compare designs, make analysis sheets or practise in the guided lessons. The SWMM index opens each tool directly.')}</p>
 <div class="f7row">${command('guide',t('使用手册','Manual'))}${command('topics',t('帮助主题','Help topics'))}</div></div>
 <div class="f7card" id="info72-1" hidden><strong>${t('模型的适用范围','Scope of the model')}</strong><p>${t('Flowline 独立开发。美国环保署没有为本产品背书，也不对设计结果作保证。教学示例不能代替场地实测资料。请核对单位、边界条件和连续性误差，用观测数据校准后交由专业人员复核。','Flowline is independently developed. No EPA endorsement or engineering warranty is implied. Examples are for training. Check units, boundaries and continuity errors. Calibrate with observations and obtain professional review.')}</p><p>${t('程序和第三方组件的许可见安装目录下的 licenses。','See licenses in the application folder for software and third-party notices.')}</p></div>
 <div class="f7card"><strong>EPA Storm Water Management Model 5.1.010</strong><p>National Risk Management Research Laboratory<br>U.S. Environmental Protection Agency<br>Cincinnati, Ohio 45268</p><button type="button" class="op" id="epa72">${t('EPA 官方模型资料 · 在浏览器打开','EPA model resources · Open in browser')} ↗</button></div>
 <div class="f7row"><button class="op go" type="button" id="info72ok" data-act="close">${t('确定','OK')}</button></div>`
 v.querySelector('#epa72').onclick=()=>guarded(()=>api('pro7',{op:'epaSite'}))
 const tabs=[...v.querySelectorAll('[data-info72]')]
 const select=i=>tabs.forEach((b,j)=>{b.setAttribute('aria-pressed',String(i===j));b.classList.toggle('on',i===j);v.querySelector('#info72-'+j).hidden=i!==j})
 tabs.forEach((b,i)=>{b.onclick=()=>select(i);b.onkeydown=x=>{if(['ArrowLeft','ArrowRight'].includes(x.key)){x.preventDefault();select(1-i);tabs[1-i].focus()}}});select(0)
}
function properties(v){Pro7.properties(v)}
function messages(v){
 let report=runData?.report||'',hits=Flow7Errors.filter(([l])=>report.includes(l.split(':')[0]))
 v.innerHTML=`<p class="hint">${t('按编号或关键词检索。英文来自 5.1.010 引擎，中文给出核查方向。请在运行报告中定位出错对象。','Filter by number or keyword. Confirm the specific object in the report. English message templates come from 5.1.010.')}</p><div class="f7row"><input id="f7search" placeholder="ERROR 211 / ${t('糙率','roughness')}"><button class="op" id="f7hits">${t('本次报告','This report')} · ${hits.length}</button>${command('audit',t('工程诊断','Diagnostics'))}${command('tab:report',t('运行报告','Report'))}</div><div class="f7items"></div>`
 const box=q('#f7search'),b=q('#f7hits');let current=false
 function paint(){
    let s=box.value.toLowerCase().trim(),r=(current?hits:Flow7Errors).filter(a=>a.join(' ').toLowerCase().includes(s))
    b.classList.toggle('on',current)
    q('.f7items').innerHTML=r.map(([l,z])=>`<div class="f7item"><div><b>${e(l.split(':')[0])}　${e(lang==='zh'?z:l.split(': ').slice(1).join(': '))}</b>${lang==='zh'?`<small>${e(l)}</small>`:''}</div></div>`).join('')||t('没有符合条件的条目。','No matching messages.')
    note(r.length+' / '+Flow7Errors.length)
 }
 box.oninput=paint;b.onclick=()=>{current=!current;paint()};paint()
}
function objects(v){
 const a=readyMap(),items=a.base.items,selected=new Set(),add=currentPage==='create'
 if(add){
  v.innerHTML=`<p class="hint">${t('选取对象后，回到地图放置。管段先点起点，再点终点。按 Esc 结束绘制。其他对象可通过下方数据编辑器建立。','Choose an object to place on the map. Pick both endpoints for a link. Press Esc to stop drawing. Use the data editor below for other objects.')}</p><div class="f7cols">${Object.keys(a.base.by).map(s=>command('draw:'+s,'＋ '+nm(s))).join('')}</div><h3>${t('更多数据','Other data')}</h3><div class="f7cols">${Inp.sections.filter(s=>!(s in a.base.by)).map(k=>command(linked(k),nm(k))).join('')}</div>`
  return
 }
 v.innerHTML=`<div class="f7row"><input type="search" id="f7search" placeholder="${t('筛选对象编号或类型','Filter by ID or type')}"><button class="op" id="f7all">${t('全选匹配项','Select matches')}</button>${command('manage',t('管理对象','Manage objects'))}<button class="op" id="f7none">${t('取消全选','Clear selection')}</button><button class="op" id="f7dropobjects">${t('核对移除…','Review removal…')}</button><button class="op" id="f7saveobj">${t('导出所选清单','Save selection')}</button></div><div id="f7objectconfirm"></div><div id="f7list"></div><div class="f7row"><button class="op" id="f7prev">‹</button><span id="f7at"></span><button class="op" id="f7next">›</button></div>`
 let offset=0
 const src=q('#f7search'),matches=()=>items.filter(o=>(o.id+' '+o.s+' '+nm(o.s)).toLowerCase().includes(src.value.trim().toLowerCase()))
 if(currentPage==='selectall')items.forEach(o=>selected.add(o))
 function count(){q('#f7objectconfirm').replaceChildren();note(t('已选','Selected')+' '+selected.size+' / '+items.length)}
 function paint(){
    const found=matches(),visible=found.slice(offset,offset+30)
    q('#f7list').innerHTML=visible.map((o,i)=>`<div class="f7item"><input type="checkbox" data-obj="${i}" ${selected.has(o)?'checked':''}><div style="flex:1"><b>${e(o.id)}</b><small>${e(nm(o.s))}</small></div><button class="op" data-locate="${i}">${t('定位并编辑','Inspect')}</button><button class="op mini" data-editrow="${i}">${t('数据行','Record')}</button></div>`).join('')
    all('[data-obj]').forEach(b=>b.onchange=()=>{selected[b.checked?'add':'delete'](visible[b.dataset.obj]);count()})
    all('[data-locate]').forEach(b=>b.onclick=()=>leave(()=>a.select(visible[b.dataset.locate],true)))
    all('[data-editrow]').forEach(b=>b.onclick=()=>leave(()=>{const o=visible[b.dataset.editrow];dataTab(o.s);activeView.goto(o.s,a.base.by[o.s].indexOf(o),true)}))
    q('#f7prev').disabled=!offset;q('#f7next').disabled=offset+30>=found.length
    q('#f7at').textContent=found.length?`${offset+1} – ${offset+visible.length} / ${found.length}`:'0'
    count()
 }
 src.oninput=()=>{offset=0;paint()}
 q('#f7prev').onclick=()=>{offset-=30;paint()};q('#f7next').onclick=()=>{offset+=30;paint()}
 q('#f7all').onclick=()=>{matches().forEach(o=>selected.add(o));paint()}
 q('#f7none').onclick=()=>{selected.clear();paint()}
 q('#f7dropobjects').onclick=()=>{
   const region=q('#f7objectconfirm')
   region.replaceChildren()
   try{
      if(!selected.size)throw Error(t('请先勾选对象。','Select one or more objects first.'))
      const text=source,m=Inp.parse(text)
      const groups=['SUBCATCHMENTS',...linkSecs,...nodeSecs,'RAINGAGES'].map(s=>[...selected].filter(o=>o.s===s)).filter(group=>group.length)
      for(const group of groups)Flow7Map.removeMany(m,group)
      region.innerHTML=`<div class="f7card"><b>${t('核对即将移除的对象和附属记录','Review objects and related records to remove')} · ${selected.size}</b><p class="f7long">${groups.map(group=>e(nm(group[0].s))+' · '+e(group.map(o=>o.id).join(', '))).join('<br>')}</p><button class="op" id="f7abortObjects">${t('取消','Cancel')}</button> <button class="op go" id="f7confirmObjects">${t('确认移除并检查模型','Remove & inspect')}</button></div>`
      q('#f7abortObjects').onclick=()=>region.replaceChildren()
      q('#f7confirmObjects').onclick=()=>{
        if(source!==text||running)return note(t('模型已变化，请重新选择。','Model changed. Select again.'),true)
        close();edit(m.text(),true);navigate('audit')
      }
      note(t('只修改当前模型，可用 Ctrl + Z 撤销。','In-memory change. Undo with Ctrl + Z.'))
   }catch(ex){note(ex.message,true)}
 }
 q('#f7saveobj').onclick=()=>guarded(async()=>{
   if(!selected.size)return note(t('还没有选择对象。','Select objects first.'),true)
   const csv=x=>'"'+(/^[\s]*[=+\-@]/.test(x)&&!Number.isFinite(+x)?"'":'')+String(x??'').replaceAll('"','""')+'"'
   const text=['Section,ID,X,Y',...Array.from(selected,o=>[o.s,o.id,...(o.center||['',''])].map(csv).join(','))].join('\r\n')
   note(await api('saveText',{ext:'csv',name:'Objects.csv',text})||'')
 })
 paint()
}
function balances7(report){
 const names=['Runoff Quantity','Groundwater','Flow Routing','Runoff Quality','Quality Routing']
 const labels=[t('地表径流','Surface runoff'),t('地下水','Groundwater'),t('管网水量','Flow routing'),t('地表水质','Runoff quality'),t('管网水质','Quality routing')]
 const values=names.map(()=>[]),lines=report.split(/\r?\n/)
 let section=-1,keys=[]
 for(let j=0;j<lines.length;j++){
   const row=lines[j].trim(),k=names.findIndex(s=>row.startsWith(s+' Continuity'))
   if(k!==-1){section=k;keys=(lines[j-1]||'').replace(/^\s*\*+\s*/,'').trim().split(/\s+/);continue}
   if(section<0)continue
   if(!row||/Summary|Analysis begun/i.test(row)){section=-1;continue}
   const hit=/^Continuity Error\s*\(%\)\s*\.*\s*(.+)$/i.exec(row)
   if(!hit)continue
   const vals=hit[1].trim().split(/\s+/)
   for(let i=0;i<vals.length;i++){
     const v=vals[i],title=section<3?'':(keys[i]||('#'+(i+1)))+'　'
     values[section].push(title+(Number.isFinite(Number(v))?v+' %':v))
   }
   section=-1
 }
 return values.map((a,i)=>({name:labels[i],values:a}))
}
function statusView(v){
 const n=meta?.n,s=runData?.report||''
 v.innerHTML=`<div class="f7stats"><div><small>${t('保存时刻','Report periods')}</small><strong>${n??'—'}</strong></div><div><small>${t('错误','Errors')}</small><strong>${(s.match(/\bERROR \d+/g)||[]).length}</strong></div><div><small>${t('警告','Warnings')}</small><strong>${(s.match(/\bWARNING \d+/g)||[]).length}</strong></div></div>
 <div class="f7row"><button type="button" class="op go" data-act="close" id="run72ok">${t('确定','OK')}</button>${command('simulate',t('重新模拟','Run simulation'),'go')}${command('messages',t('错误与警告','Diagnostics'))}${command('tab:report',t('查看运行报告','Open report'))}</div>
 <div class="f7row">${meta?.job?command('saveResults',t('保存结果组','Save results')):''}${command('loadResults',t('恢复结果组','Restore results'))}</div>
 <p class="hint">${runData?.restored?e(runData.restored)+' · ':''}${t('保存同名 OUT、RPT 和 .flrun。打开相同模型后选择索引恢复。外部雨量或气象数据有更新时，请重新计算。','Keep the OUT, RPT and .flrun together. Open the matching model and select the index. Re-run after external rainfall or climate changes.')}</p>
 <div class="f7card" id="balance7"><b>${t('连续性误差 · 运行报告','Continuity error · status report')}</b>
 ${balances7(s).map(({name,values})=>`<div class="f7row"><span class="grow">${e(name)}</span><strong>${values.map(e).join('<br>')||t('报告未列出','Not reported')}</strong></div>`).join('')}</div>
 <pre>${e(s.slice(0,1500)||t('暂无运行报告。','No report available.'))}</pre>`
}

function config(){return settings}
document.addEventListener('keydown',ev=>{
 if(ev.key==='F7'&&!document.querySelector('dialog[open]')){ev.preventDefault();open()}
},true)
return {open,init,balances7,config,blank,go,note,leave,guarded,show,saveCfg,close,shortcuts,forms,linked}
})();
