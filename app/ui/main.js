'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let lang='zh',file='',name='',saved='',source='',model,page='map',section='OPTIONS',runData=null,meta=null,undo=[],redo=[],activeView,blender,sketchup,running=false,dirty=false;
const tr=(a,b)=>lang==='zh'?a:b, nm=s=>Inp.name(s,lang)||s, num=(n,d=2)=>Number.isFinite(+n)?String(Number((+n).toFixed(d))):'–';
const logo='<svg viewBox="0 0 36 36" fill="none"><rect width="36" height="36" rx="11" fill="#28d0b1"/><path d="M6 22C15 22 12 8 24 8M6 28C20 28 17 13 30 13M16 29C23 29 22 19 30 19" stroke="#113446" stroke-width="3" stroke-linecap="round"/></svg>';
const btn=(id,ic,label='',tip='',cls='tb')=>`<button type="button" id="${id}" class="${cls}" title="${esc(tip||label)}" aria-label="${esc(tip||label)}">${ic?icon(ic):''}${label?'<span>'+esc(label)+'</span>':''}</button>`;
function toast(msg,err=false){
 const el=document.createElement('div');el.className='toast'+(err?' err':'');el.textContent=String(msg).slice(0,1000);$('#notices').append(el);setTimeout(()=>el.remove(),err?7900:3200)
}
async function api(method,args={}){
 const res=await window.pywebview.api.call(method,args);
 if(res.error)throw Error(res.error);
 return res.data;
}
document.addEventListener('pointerdown',e=>{
 if(e.target.closest('#flLearn,#learn65,#yard66,#move67,#intake68'))return;
 if(page==='map' && !e.target.closest('#inspector') && $('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
},true);
window.addEventListener('unhandledrejection',e=>toast(e.reason?.message||e.reason,true));
window.addEventListener('error',e=>toast(e.message,true));
const at=(id,fn)=>{const el=document.getElementById(id);if(el)el.onclick=fn};
function popup(el,items){
 let p=$('#pop');p.dataset.owner=el.id||'';p.scrollTop=0;
 const command=(r,i)=>{if(!r)return '<hr>';
   const [label,shortcut]=r[1].split('    ');
   return `<button class="tb" data-i="${i}">${icon(r[0])}<span>${esc(label)}</span>${shortcut?`<kbd>${esc(shortcut)}</kbd>`:''}</button>`
 };
 if(el.id==='files'){
   const group=(label,ids)=>`<section><strong>${label}</strong>${ids.map(i=>command(items[i],i)).join('')}</section>`;
   p.innerHTML='<div>'+group(tr('模型与计算','Model & results'),[10,11,12,19,18])+group(tr('工程与文件','Workspace & files'),[3,4,20,21])+
      '</div><div>'+group(tr('协作与版本','Collaboration'),[6,7,8,22])+group(tr('学习与示例','Learn & explore'),[0,1,9,14,15,16])+'</div>'
 }else p.innerHTML=items.map((r,i)=>r?`<button class="tb" data-i="${i}">${icon(r[0])}${esc(r[1])}</button>`:'<hr>').join('');
 p.hidden=false;let r=el.getBoundingClientRect();p.style.left=Math.max(6,Math.min(r.left,innerWidth-p.offsetWidth-10))+'px';p.style.top=Math.max(6,Math.min(r.bottom+5,innerHeight-p.offsetHeight-10))+'px';
 p.onclick=e=>{const b=e.target.closest('[data-i]');if(b){p.hidden=true;items[b.dataset.i][2]()}}
}
document.addEventListener('keydown',e=>{
 const p=$('#pop');
 if(!p||p.hidden||e.ctrlKey||e.metaKey||e.altKey||e.isComposing)return;
 const owner=document.getElementById(p.dataset.owner);
 if(e.key==='Escape'){p.hidden=true;owner?.focus();e.preventDefault();e.stopImmediatePropagation();return}
 if(e.key==='Tab'&&!p.contains(document.activeElement)&&!e.shiftKey){
    e.preventDefault();p.querySelector('button')?.focus();return
 }
 if(!['ArrowDown','ArrowUp','ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
 const buttons=[...p.querySelectorAll('button')],i=buttons.indexOf(document.activeElement);
 let next;
 if(e.key==='Home'||i<0)next=e.key==='ArrowUp'?buttons.at(-1):buttons[0];
 else if(e.key==='End')next=buttons.at(-1);
 else if(e.key==='ArrowDown'||e.key==='ArrowUp')next=buttons[(i+(e.key==='ArrowUp'?-1:1)+buttons.length)%buttons.length];
 else if(p.dataset.owner==='files'){
   const here=buttons[i].getBoundingClientRect();
   const other=buttons.filter(b=>e.key==='ArrowLeft'?b.offsetLeft<buttons[i].offsetLeft:b.offsetLeft>buttons[i].offsetLeft);
   next=other.sort((a,b)=>Math.abs(a.getBoundingClientRect().top-here.top)-Math.abs(b.getBoundingClientRect().top-here.top))[0];
 }
 if(next){e.preventDefault();e.stopImmediatePropagation();next.focus()}
},true);
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#pop'))$('#pop').hidden=true});
function modal(title,content,confirmText=tr('确定','OK'),cancel=true){
 let d=$('#dialog');d.innerHTML=`<h2>${esc(title)}</h2>${content}<div class="actions">${cancel?btn('abort','',tr('取消','Cancel'),'','sbtn'):''}${btn('ok','',confirmText,'','sbtn primary')}</div>`;
 return new Promise(done=>{d.oncancel=e=>{e.preventDefault();d.close();done(false)};at('ok',()=>{d.close();done(true)});at('abort',()=>{d.close();done(false)});d.showModal()})
}
function setDirty(){
 const v=saved!==source;if(v!==dirty){dirty=v;api('dirty',{value:v})}
 if($('#filename')){$('#filename').innerHTML=esc(name)+(dirty?' <i>●</i>':'');$('#filename').title=file||name}
 if($('#undo')){$('#undo').disabled=!undo.length;$('#redo').disabled=!redo.length}
}
let extractedCopy=false;
function applyData(data){
 Pro7.reset();window.Flow7Analytics?.clearStage?.();
 if(data.name==='blank.inp'&&!data.path&&window.Flow7)data={...data,text:Flow7.blank(data.text)};
 extractedCopy=!!data.extracted;
 file=data.path;name=data.name;source=data.text;saved=file||data.archive||!(name==='Site.inp'||data.generated)?source:'';model=Inp.parse(source);
 if(name==='blank.inp')name=tr('新建模型.inp','Untitled.inp');
 meta=runData=null;undo=[];redo=[];cart.reset();setDirty();navigate('map')
}
async function protectSwitch(workspace=false){
 if(!dirty)return true;
 const before=source,original=name,d=$('#dialog');
 const content=`<div id="guard74"><strong>${esc(original)}</strong><p>${workspace?tr('恢复工作区会替换当前模型、场地与对比。想保留整套方案，请先取消，再用「项目 → 保存工程包」。','Restoring replaces the model, site and comparison. To keep the whole set, cancel and choose Project → Save workspace.'):tr('切换后无法撤销回这份模型。需要保留修改时，先给副本选一个新文件名。','After switching, Undo cannot restore this model. Pick a new filename to keep a copy.')}</p><p>${tr('副本仅保存 INP 原文。外部雨量、地形及结果文件需单独保留。换目录后请检查相对路径。','The copy contains INP text only. Keep rain files, terrain and results separately. Check relative paths after moving.')}</p></div>`;
 const decision=modal(tr('当前修改还未保存','Unsaved changes'),content,tr('放弃修改并继续','Discard and continue'));
 let backup=false;
 d.classList.add('guard-dialog');
 const next=$('#ok');next.className='sbtn';
 next.insertAdjacentHTML('afterend',btn('guardCopy','save-all',tr('另存副本后继续','Save a copy and continue'),'','sbtn primary'));
 at('guardCopy',()=>{backup=true;next.click()});
 $('#abort').focus();
 try{
   if(!await decision)return false;
   if(backup){
     const inert=$('#app').inert;
     $('#app').inert=true;
     try{
       const target=await api('saveDraftCopy',{name:original,text:before});
       if(!target)return false;
       toast(tr('已另存 INP 副本　','Saved INP copy　')+target)
     }catch(e){toast(e.message,true);return false}finally{$('#app').inert=inert}
   }
   if(source!==before||original!==name||running){toast(tr('模型状态已变化，请重新核对。','Project changed. Review it again.'),true);return false}
   return true
 }finally{d.classList.remove('guard-dialog')}
}
let switchingModel=false;
async function replace(fn){
 if(running||savingInp||changingBranch||switchingModel||Outside.busy())return false;
 switchingModel=true;
 const inert=$('#app').inert;
 try{
   if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
   document.activeElement?.blur();
   $('#app').inert=true;
   if(!await protectSwitch()||!await Pro7.offer())return false;
   const v=await fn();if(v)applyData(v);return !!v
 }finally{switchingModel=false;$('#app').inert=inert}
}
const example=index=>replace(()=>api('example',{index}));
const openFile=()=>replace(()=>api('open'));
let changingBranch=false,savingInp=false;
async function save(as=false){
 if(changingBranch||savingInp)return;
 if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
 const copy=source;
 savingInp=true;
 try{
  const p=await api('save',{as:as||!file,name,text:copy,target:file});
  if(p){file=p.path;name=p.name;saved=copy;setDirty();toast(tr('已保存  ','Saved  ')+p.name)}
 }finally{savingInp=false}
}
function branchPoint(){return {text:source,name,file:!!file}}
function adoptCopy(copy){
 const before=branchPoint();
 if(undo.length>=60)undo.shift();
 undo.push(before);redo=[];
 file='';name=copy.name;saved='';edit(copy.text,false,false);setDirty()
}
function edit(text,refresh=false,history=true){
 if(text===source)return;
 if(history){undo.push(source);if(undo.length>60)undo.shift();redo=[]}
 source=text;model=Inp.parse(text);runData=null;meta=null;cart.stop();cart.clearResults();setDirty();status();
 if(refresh)navigate(page)
}
async function historyStep(back){
 const from=back?undo:redo,to=back?redo:undo;
 if(!from.length||running||changingBranch||savingInp)return;
 const point=from[from.length-1];
 if(typeof point==='string'){to.push(source);edit(from.pop(),true,false);return}
 // Adopting an option creates a new document. Neither direction silently reattaches a file.
 changingBranch=true;$('#app').inert=true;
 try{
  await api('detachDraft');
  to.push(branchPoint());from.pop();
  file='';saved='';
  name=point.file?point.name.replace(/\.inp$/i,'')+tr('（副本）.inp',' - Copy.inp'):point.name;
  cart.reset();edit(point.text,true,false);setDirty();
  toast(tr('已切换到独立副本，下次保存时请选择文件。','Switched to a separate copy. Choose a file on the next save.'))
 }finally{$('#app').inert=false;changingBranch=false}
}
function status(){
 const opts=Object.fromEntries(model.rows('OPTIONS')),count=s=>model.rows(s).length;
 $('#status').innerHTML=`<strong>${icon(running?'loader':'circle-check')}${running?tr('计算中','Computing'):meta?tr('结果已载入','Results loaded'):runData?tr('请检查报告','Check report'):tr('尚未计算','No results')}</strong><span>SWMM 5.1.010</span><span>${esc(opts.FLOW_UNITS||'CFS')} · ${esc(opts.FLOW_ROUTING||'KINWAVE')}</span><span>${tr('汇水区','Catchments')} ${count('SUBCATCHMENTS')}　${tr('节点','Nodes')} ${nodeSecs.reduce((n,s)=>n+count(s),0)}　${tr('管段','Links')} ${linkSecs.reduce((n,s)=>n+count(s),0)}</span><div class="grow"></div><span id="position"></span><span>${meta?esc(meta.n+' × '+meta.step+' s'):tr('本地计算','Local solver')}</span>`
 Pro7.status();
 const report=$('#status strong');report.role='button';report.tabIndex=0
 report.title=tr('查看运行状态与保存结果','Run status and saved results')
 report.onclick=()=>Flow7.open('status7')
 report.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();report.click()}}
}
function toolbar(){
 const tabs=[['map','map',tr('管网地图','Network')],['model','table-2',tr('模型数据','Model data')],['results','chart-no-axes-combined',tr('结果分析','Results')],['site','box',tr('场地模型','3D site')],['climate','database',tr('全国数据','Site data')],['atlas','panels-top-left',tr('分析出图','Atlas')]];
 $('#top').innerHTML=`<div class="brand row">${logo}<div>Flowline<small>STUDIO 7.0</small></div></div>`+tabs.map(([v,i,t])=>btn('nav-'+v,i,t,'','navtab'+(page===v?' active':''))).join('')+'<div class="grow"></div>'+'<button id="learn65" type="button">'+FlowLearn.openBook+tr('学习中心','Learn')+'</button>'+btn('help','circle-help','',tr('使用帮助','Quick guide'))+btn('lang','languages',tr('English','简体中文'))+btn('run',running?'square':'play',running?tr('停止','Stop'):tr('运行模拟','Run model'),'Ctrl + Enter','tb'+(running?' busy':''));
 tabs.forEach(([v])=>at('nav-'+v,()=>navigate(v)));
 const logoButton=$('#top .brand');
 logoButton.setAttribute('role','button');logoButton.tabIndex=0;
 logoButton.title=tr('打开设计工作台','Open design workspace');
 logoButton.setAttribute('aria-label',logoButton.title);
 logoButton.onclick=()=>Workbench.open();
 logoButton.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();Workbench.open()}};
 const tool=(id,ic,title,short='')=>btn(id,ic,title,title+'  '+short),sep='<div class="line"></div>';
 $('#tools').innerHTML=btn('files','menu',tr('项目','Project'))+btn('pro7','sliders-horizontal',tr('专业','Pro'),tr('专业工作台 · F7','Professional workspace · F7'))+sep+tool('open','folder-open',tr('打开','Open'),'Ctrl+O')+tool('save','save',tr('保存','Save'),'Ctrl+S')+btn('as','save-all','',tr('另存为','Save as')+'  Ctrl+Shift+S')+sep+btn('undo','undo-2','','Ctrl+Z')+btn('redo','redo-2','','Ctrl+Y')+sep+'<div class="filename" id="filename"></div><div class="grow"></div>'+tool('opts','settings-2',tr('模拟设置','Settings'))+tool('check','list-checks',tr('工程诊断','Diagnostics'))+tool('concept','leaf',tr('自动设计','Auto design'))+tool('compare','git-compare-arrows',tr('方案对比','Compare'))+sep+btn('exports','download',tr('导出','Export'));
 at('concept',()=>AutoDesign.open());
 at('pro7',()=>Flow7.open());Pro7.installMenu();
 at('files',e=>popup(e.currentTarget,[
 ['circle-help',tr('学习中心 · 水文与设施','Learn · Hydrology and practices'),FlowLearn.open],
 ['panels-top-left',tr('设计工作台与演示','Workspace & demo'),Workbench.open],null,
 ['folder-open',tr('打开工程包…','Open workspace…')+'    Ctrl+Shift+O',ProjectBook.open],
 ['save-all',tr('保存工程包…','Save workspace…')+'    Ctrl+Alt+S',ProjectBook.save],null,
 ['list-checks',tr('核对设计交接…','Check design package…'),()=>Handoff.open()],
 ['layers',tr('查看改造落位…','Review painted site…'),()=>PaintDesktop.inspect()],
 ['git-compare-arrows',tr('对照两版设计…','Compare design packages…'),()=>DesignPair.open()],
 ['panels-top-left',tr('成套练习 · 从模型到展板','Studies · Model to poster'),ProjectBook.studies],
 ['file-plus-2',tr('新建模型','New project')+'    Ctrl+N',()=>example(0)],['folder-open',tr('打开 INP…','Open INP…'),openFile],['save-all',tr('另存为…','Save as…'),()=>save(true)],null,
 ['network',tr('示例 · 溪畔社区管网','Demo · Brookside'),()=>example(1)],['leaf',tr('示例 · 雨水花园','Demo · Rain gardens'),()=>example(2)],['flask-conical',tr('示例 · 水质与冲刷','Demo · Water quality'),()=>example(3)],null,
 ['file-chart-column',tr('载入已有 OUT / RPT…','Load OUT / RPT…'),readResult],['file-code',tr('编辑 INP 原文','Edit INP text'),()=>dataTab('*')],['folder',tr('示例文件夹','Examples folder'),()=>api('folder')],['box',tr('设计插件和示例','Design add-ons & samples'),()=>api('folder',{type:'blender'})],['layers',tr('示例图集','Sheet library'),()=>SheetLibrary.open()]]));
 at('save',()=>save());at('as',()=>save(true));at('open',openFile);at('undo',()=>historyStep(true));at('redo',()=>historyStep(false));at('opts',()=>window.Flow7Options?Flow7Options.open():dataTab('OPTIONS'));at('check',()=>navigate('audit'));at('compare',()=>navigate('compare'));at('exports',e=>exportsMenu(e.currentTarget));
 at('run',()=>simulate());at('lang',()=>{lang=tr('en','zh');document.documentElement.lang=lang;api('language',{lang});navigate(page)});
 at('learn65',FlowLearn.open);at('help',Workbench.open);setDirty();status()
}
function exportsMenu(el){
 const opts=[['panels-top-left',tr('成套分析图与设计文件','Analysis atlas & design files'),()=>navigate('atlas')],['file-text',tr('模型 · INP','Project · INP'),()=>save(true)]];
 if(page==='map')opts.push(['image',tr('当前地图 · SVG','Map view · SVG'),()=>cart.export()]);
 if(runData){
 const fn=(key,n)=>async()=>{let p=await api('export',{key,name:n});if(p)toast(p)};
 if(runData.report)opts.push(['file-text',tr('运行报告 · RPT','Report · RPT'),fn('rpt',name)]);
 if(meta)opts.push(['database',tr('完整结果 · OUT','Binary results · OUT'),fn('out',name)],['table',tr('时序表 · CSV','Time series · CSV'),()=>navigate('results')]);
 for(const [k,v] of Object.entries(runData.extras||{}))opts.push(['file',v,fn(k,v)])
 }
 popup(el,opts)
}
function dataTab(s){if(page==='model'&&activeView?.goto)activeView.goto(s);else{section=s;navigate('model')}}
function navigate(next,focus){
 if(running)return;
 if(page==='model'&&activeView?.section)section=activeView.section;
 activeView?.destroy?.();activeView=null;cart.stop();page=next;
 const root=$('#workspace');root.replaceChildren();$('#pop').hidden=true;toolbar();
 const pane=document.createElement('div');pane.style='width:100%;height:100%;overflow:hidden';root.append(pane);
 if(page==='map')cart.mount(pane);
 if(page==='model')activeView=Inp.mount(pane,{model,lang,section,api,onChange:text=>edit(text)});
 if(page==='climate')activeView=Climate.mount(pane);
 if(page==='atlas')activeView=PlateStudio.mount(pane);
 if(page==='audit')activeView=Audit.mount(pane,{model,lang,api,toast,onChange:x=>edit(x),onLocate:(s,id,i)=>{dataTab(s);activeView?.goto?.(s,i,true)}});
 if(page==='compare')activeView=Compare.mount(pane,{lang,api,meta,report:runData?.report||'',inp:source,name:runData?.external||name,toast});
 if(page==='site')activeView=Site.mount(pane,{lang,api,blender,sketchup,meta,inp:source,toast,replace});
 if(page==='results'){
 if(runData)activeView=Results.mount(pane,{lang,api,meta,inp:source,report:runData.report,focus});
 else{pane.innerHTML=`<div id="emptyResults">${icon('chart-spline')}<h2>${tr('运行模型后查看分析','Run your model to explore results')}</h2><div class="row" style="gap:10px">${btn('fromFile','folder-open',tr('打开 OUT / RPT','Open OUT / RPT'),'','sbtn')}${btn('simulate','play',tr('运行模拟','Run model'),'','sbtn primary')}</div></div>`;at('simulate',()=>simulate());at('fromFile',readResult)}
 }
}
async function readResult(){
 return Outside.open()
}
async function simulate(){
 if(running){await api('stop');return}
 if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
 document.activeElement?.blur();const snapshot=source;
 running=true;cart.stop();toolbar();$('#workspace').inert=true;$('#tools').inert=true;
 try{
 Pro7.progress(true);const r=await api('run',{text:snapshot});running=false;
 if(r.cancelled){runData=meta=null;cart.clearResults();navigate(page);toast(tr('运行已停止','Run stopped'));return}
 runData=r;meta=r.meta;if(meta&&r.job)meta.job=r.job;cart.clearResults();
 if(!meta){navigate('results');toast(tr('无可显示的数值结果，请查看运行报告。','No numerical results. See the report.'),true);return}
 const errs=Array.from(r.report.matchAll(/Continuity Error \(%\)\s*\.+\s+(-?[\d.]+)/g),m=>+m[1]);
 const warn=errs.some(e=>Math.abs(e)>5)||/\bWARNING \d+/.test(r.report);
 if(meta.ids.sub.length){
 const vals=await api('series',{kind:'sys',id:'System',var:4});cart.index=vals.reduce((a,b,i)=>b>vals[a]?i:a,0)
 }else cart.kind=meta.ids.node.length?'node':'link';
 navigate(page==='results'?'results':'map');toast(tr('模拟完成 · ','Completed · ')+meta.n+tr(' 个报告时刻',' periods')+(warn?tr('。请核对报告警告及平衡误差。','. Review warnings and mass balances.'):'') ,warn)
 }catch(e){runData=meta=null;cart.clearResults();running=false;navigate(page);throw e}finally{Pro7.progress(false);running=false;$('#workspace').inert=false;$('#tools').inert=false;toolbar()}
}
function guide(){
 const d=modal(tr('快速上手','Quick guide'),tr(
 '<p><b>1　查看结果</b><br>初始项目是虚构的溪畔社区。点「运行模拟」，在地图底部切换变量、拖动时间轴。选取对象查看数值或打开曲线。</p><p><b>2　编辑模型</b><br>滚轮缩放、空白处拖动平移。用绘图工具放置节点、依次选择两个端点画管，汇水区双击收尾。Esc 退出。选中对象可改属性，Ctrl+Z 撤销。</p><p><b>3　场地与文件</b><br>场地模型页支持 Blender、SketchUp 和 DXF，可独立建模或接入管网。项目菜单含更多示例和插件。运行结果需另行导出，修改模型会清除显示的结果。</p><p>先在方案对比锁定基准，再运行同场地的设计版本。进入分析出图，预览比选图或导出 PSD 等多种格式。</p><p>使用 SWMM 5.1.010 原版引擎，报告和 INP 关键字保留英文。请复核场地参数、单位、连通性及水量平衡。</p>',
 '<p><b>1　Explore results</b><br>Run the fictional Brookside project, then change variables and time on the map. Select an object to inspect its values or open a chart.</p><p><b>2　Edit the network</b><br>Use the wheel to zoom and drag empty space to pan. Place nodes, connect two endpoints or double-click to close a catchment. Press Esc to exit a tool, Ctrl+Z to undo.</p><p><b>3　Sites and files</b><br>Read site surfaces from Blender, SketchUp or DXF. Find demos and the add-on in Project. Export results before editing the model.</p><p>Pin a baseline in Compare, run your design and open the atlas to export change maps.</p><p>Original SWMM 5.1.010 solver. Check assumptions, units, connectivity and continuity before using results.</p>'),tr('知道了','Got it'),false)
 const b=document.createElement('button');b.className='sbtn';b.textContent=tr('查看本页手册  ·  F1','Open manual  ·  F1');b.onclick=showTaskGuide;document.querySelector('#dialog .actions').prepend(b);
}
// Use the visible task before falling back to its underlying workspace.
function guideForTask(){
 const opened=[...document.querySelectorAll('dialog[open]')].at(-1)
 const has=selector=>!!(opened?.matches(selector)||opened?.querySelector(selector)?.getClientRects().length)
 const direct=(learn,figure='')=>({page,learn,figure})
 const shot=(learn,name)=>direct(learn,'read'+name.replaceAll('_','')+'t73')
 if(lang==='en')return has('#stProfile')?shot('english','hub_section53_english'):direct('english')
 const route=rain76(opened,has)||errors76(opened,has)||climate76(opened,has)||tools76(opened,has)||home76(opened,has)||fileGuide74(opened,has)||guide75(opened,has);if(route)return route
 if(has('.phase-study'))return direct('paint','readph'+(opened.dataset.stage||'run')+'t75')
 if(has('#pfTest[data-revised]'))return direct('paint','readphpreviewt75')
 if(has('#phaseStart')&&(opened.querySelector('#phaseStart:focus')||opened.querySelector('#pfTest:hover')))return direct('paint','readphentryt75')
 if(has('.rr-review'))return shot('paint',has('#rrArt:not([hidden])')?'hub_return_proof':'hub_return_plan')
 if(has('#rrBase'))return shot('paint','hub_return_setup')
 if(has('.pv-dialog'))return shot('paint',has('[data-pv=iso][aria-pressed=true]')?'hub_paint_axon':'hub_paint_plan')
 if(has('#pfmode'))return shot('paint','hub_feedback')
 if(has('#pvpick'))return shot('paint','hub_paint_source')
 if(has('.ax-review'))return shot('paint','hub_parameters')
 if(has('#stProfile'))return shot('study',document.querySelector('#stLevel')?.textContent.trim()==='—'?'hub_section53_gap':'hub_section53_linked')
 if(has('#stZone'))return shot('study',has('#stDegrees')?'hub_study_user':'hub_study_sheet')
 if(has('#duo'))return shot('handoff',has('.pt-now')?'hub_pair_time':'hub_pair_view')
 if(has('#hx'))return shot('handoff',has('#hxPanel')?'hub_handoff_drift':'hub_handoff_start')
 if(has('[data-sync-guide=package]'))return shot('handoff','hub_handoff_pick')
 if(has('#syncall'))return shot('exhibit','hub_sync')
 if(has('.pr-pane'))return shot('start','hub_revision')
 if(has('.wk-lib'))return shot('start','hub_works')
 if(has('#sweepDialog'))return direct('storm')
 if(has('#focus61'))return direct('focus')
 if(has('#station60'))return direct('node')
 if(has('#hsCheck'))return direct('climate')
 if(has('#adBody'))return has('#adSave')?direct('auto','choices'):direct('auto','constraints')
 if(page==='model'){
   if(has('.ie-how'))return shot('data','edit_batch')
   if(has('.ie-modal textarea'))return shot('data','edit_paste')
   if(has('.ie-modal select')&&activeView?.section==='LID_CONTROLS')return shot('data','edit_template')
   const topic={OPTIONS:'options',SUBCATCHMENTS:'table',RAINGAGES:'gage',TIMESERIES:'series',CURVES:'curve',LID_CONTROLS:'layers',LID_USAGE:'usage','*':'source','!':'warning'}[activeView?.section]
   return topic?shot('data','edit_'+topic):direct('data')
 }
 if(page==='climate'){
   const k=document.querySelector('#wxsets .chosen')?.dataset.set
   if(k==='chm')return direct('climate','chm')
   return ['soil','hour','grid'].includes(k)?shot('climate',k==='soil'?'wx_soil':k==='hour'?'wx_hourly':'wx_month'):direct('climate')
 }
 if(page==='audit')return shot('atlas','hub_audit')
 if(page==='compare')return shot('compare','hub_compare')
 if(page==='site')return shot('bridge','hub_site')
 if(page==='atlas'){
   if(document.querySelector('#axb:checked'))return shot('exhibit','hub_options')
   return shot('design','hub_atlas')
 }
 if(page==='map'&&document.querySelector('#resumePair'))return shot('handoff','hub_pair_map')
 if(page==='map'){
   const tool=document.querySelector('.map-tools button.active')?.id
   if(tool==='tool-CONDUITS')return shot('start','map_path')
   if(tool==='tool-SUBCATCHMENTS')return shot('start','map_outline')
   if(tool==='tool-JUNCTIONS'||tool==='tool-OUTFALLS')return shot('start','map_start')
   return direct('start',document.querySelector('#timeSlider')?'maprun':'tools')
 }
 return {page}
}
function showTaskGuide(){return api('manual',guideForTask()).catch(e=>toast(e.message,true))}
document.addEventListener('keydown',e=>{
 if(e.key!=='F1'||e.defaultPrevented||e.isComposing)return
 // Independent lessons and detailed design dialogs own their own help.
 const top=document.activeElement?.closest('dialog[open]')||[...document.querySelectorAll('dialog[open]')].at(-1)
 if(window.HelpDesk7?.contextual(top)){e.preventDefault();e.stopImmediatePropagation();return}
 if(top?.closest('#flLearn,#peak72,#folio71,#rain72,#section70,#move67,#yard66,#intake68,.lc-detail,.rg-relief,.rg-detail'))return
 e.preventDefault();e.stopPropagation()
 if(!e.repeat)showTaskGuide()
},true)
document.addEventListener('keydown',e=>{
 if(document.querySelector('#flLearn[open]')){if(e.key==='F1'){e.preventDefault();FlowLearn.help()}return}
 if(e.key==='F1'){e.preventDefault();api('manual',{page:$('#dialog.handoff[open]')?'site':page});return}
 if(document.querySelector('dialog[open]'))return
 if(switchingModel||Outside.busy()||$('#dialog').open||document.querySelector('#station60[open]')||running||changingBranch||savingInp||Workbench.busy()||ProjectBook.busy())return;
 const k=e.key.toLowerCase(),typing=e.target.matches('input,textarea,[contenteditable=true]');
 if(e.ctrlKey&&e.altKey&&k==='s'){e.preventDefault();ProjectBook.save();return}
 if(e.ctrlKey&&e.shiftKey&&k==='o'){e.preventDefault();ProjectBook.open();return}
 if(e.ctrlKey&&!e.altKey){
 const fn={s:()=>save(e.shiftKey),o:openFile,n:()=>example(0),enter:simulate,z:()=>historyStep(!e.shiftKey),y:()=>historyStep(false)}[k];
 if(fn&&!(typing&&['z','y'].includes(k))){e.preventDefault();fn()}
 }
 if(k==='escape'){$('#pop').hidden=true;if(page==='map')cart.tool('select')}
 if(page==='map'&&k==='delete'&&!typing)cart.remove()
});
async function boot(){
 try{const r=await api('init');lang=r.lang;await window.Flow7?.init();FlowLearn.load(r.tutorial);blender=r.blender;sketchup=r.sketchup;document.documentElement.lang=lang;applyData(r);if(r.startupWarning){toast(r.startupWarning,true);if(r.recovery)$('#notices').lastElementChild.id='startupRecovery'}if(r.project)ProjectBook.launch()}
 catch(e){$('#workspace').textContent=e.stack||String(e)}
}
if(typeof window.pywebview?.api?.call==='function')boot();else window.addEventListener('pywebviewready',boot,{once:true})

