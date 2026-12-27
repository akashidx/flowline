;window.Outside=(()=>{
 let pending=false;
 const idList=(keys)=>keys.flatMap(k=>model.rows(k).map(r=>String(r[0]).toUpperCase()));
 const localTime=(d,t='00:00:00')=>{
    const day=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(d||''),time=/^(\d{1,2}):(\d\d)(?::(\d\d))?$/.exec(t);
    if(!day||!time)return NaN;
    const [,m,b,y]=day,[,hh,mm,ss]=time;
    return Date.UTC(+y,+m-1,+b,+hh,+mm,+(ss||0))
 };
 const stamp=n=>Number.isFinite(n)&&Math.abs(n)<8.64e15?new Date(n).toISOString().slice(0,19).replace('T',' '):'—';
 function check(record){
   const x=record.meta;
   if(!x)return `<p class="ox-note">${tr('只读这份文字报告。请核对报告里的分析时段和单位。同名 OUT 不会自动载入，当前工程与计算不变。','Only the selected text report is read. Check its dates and units. No OUT was linked. Current results are unchanged.')}</p>`;
   const rows=[],options=Object.fromEntries(model.rows('OPTIONS').map(r=>[String(r[0]).toUpperCase(),r[1]]));
   const row=(label,external,current,result)=>rows.push(`<tr><th>${label}</th><td>${esc(external)}</td><td>${esc(current)}</td><td class="${result===false?'different':''}">${result==null?'—':result?tr('相符','Match'):tr('需核对','Check')}</td></tr>`);
   const units=(options.FLOW_UNITS||'CFS').toUpperCase();
   row(tr('流量单位','Flow units'),x.flow,units,x.flow===units);
   const parts=String(options.REPORT_STEP||'').split(':').map(Number);
   const step=parts.length>=2&&parts.length<=3?parts[0]*3600+60*parts[1]+(parts[2]??0):NaN;
   row(tr('报告步长','Report step'),x.step+' s',Number.isFinite(step)?step+' s':'—',Number.isFinite(step)?step===x.step:null);
   const start=Date.parse(x.start+'Z'),end=start+(x.n-1)*x.step*1000;
   const a=localTime(options.START_DATE,options.START_TIME),b=localTime(options.END_DATE,options.END_TIME);
   const c=localTime(options.REPORT_START_DATE||options.START_DATE,options.REPORT_START_TIME||options.START_TIME);
   const lower=Number.isFinite(c)?Math.max(a,c):a;
   row(tr('首条 / 不早于','First / earliest'),stamp(start),stamp(lower),Number.isFinite(lower)?start>=lower&&(!Number.isFinite(b)||start<=b):null);
   row(tr('末条 / 不晚于','Last / latest'),stamp(end),stamp(b),Number.isFinite(b)?end<=b&&(!Number.isFinite(lower)||end>=lower):null);
   for(const [key,title,keys]of [['sub',tr('子汇水区','Catchments'),['SUBCATCHMENTS']],['node',tr('节点','Nodes'),nodeSecs],['link',tr('管段','Links'),linkSecs]]){
     const current=new Set(idList(keys)),out=x.ids[key],miss=out.filter(id=>!current.has(id.toUpperCase()));
     const count=out.length-miss.length;
     row(title,out.length+(miss.length?tr('　未找到 ','　Missing ')+miss.slice(0,2).join(', ')+(miss.length>2?'…':''):''),current.size+tr(' 个 · 同名 ',' · shared ')+count,count===current.size&&miss.length===0)
   }
   const note=record.identical?tr('这份 OUT 与当前计算的 OUT 逐字节相同。要看剖面，请返回本工程的结果分析。','This OUT is byte-identical to the current run. Return to the local results for profiles.'):tr('单位、时段和编号只能初筛，不能证明是同一场雨或同一次计算。部分输出也会让对象数不同。','These checks cannot identify a storm or prove a common run. Partial reporting can also change the counts.');
   return `<table class="ox-table"><thead><tr><th>${tr('核对项','Check')}</th><th>${tr('所选 OUT','Selected OUT')} · ${x.n} ${tr('时刻','periods')}</th><th>${tr('当前模型','Current INP')} · ${esc(name)}</th><th>${tr('初筛','Screen')}</th></tr></thead><tbody>${rows.join('')}</tbody></table><p class="ox-note">${note}</p><p class="ox-note">${tr('独立阅读不会关联同名 RPT，也不会把数值叠到现有地图、场地或纵剖面。','This file will not be joined to a namesake RPT, map, site or profile.')}</p>`
 }
 async function open(){
   if(pending||running||$('#dialog').open||changingBranch||savingInp)return;
   pending=true;
   const previous=document.activeElement;
   let view=null,d=null,session='',compared=false;
   const remote=(action,args)=>api('reader',{action,args,session});
   const bridge=(key,a)=>['series','slice','observedExample','observedPreview','observedExport'].includes(key)?remote(key,a):api(key,a);
   try{
     if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
     previous?.blur();
     $('#app').inert=true;
     const r=await api('readResult',{job:meta?.job});
     if(!r)return;
     session=r.reader;
     const x=r.meta;
     const badge=x?x.flow+'　·　'+x.n+' × '+x.step+' s　·　'+stamp(Date.parse(x.start+'Z')):tr('文字报告 · 不读取同名 OUT','Report only · no OUT attached');
     d=document.createElement('dialog');d.id='outside74';d.setAttribute('aria-labelledby','oxTitle');
     d.innerHTML=`<header class="ox-head"><div class="ox-name"><strong id="oxTitle">${tr('外部文件 · 独立阅读','External file')}　/　${esc(r.external)}</strong><span>${esc(badge)}</span></div><div id="oxLinks"></div>${btn('oxClose','x',tr('返回工程','Back to project'),'','sbtn')}</header><div class="ox-main"></div><div class="ox-tip" role="status"></div>`;
     document.body.append(d);
     const host=d.querySelector('.ox-main'),links=$('#oxLinks');
     const tip=message=>{const el=document.createElement('div');el.className='toast';el.textContent=message;d.querySelector('.ox-tip').replaceChildren(el);setTimeout(()=>el.remove(),3100)};
     function show(mode){
       view?.destroy?.();view=null;
       host.replaceChildren();
       d.dataset.mode=mode;
       const go=(id,label)=>btn(id,'',label,'','sbtn');
       links.innerHTML=(mode!=='check'?go('oxCheck',tr('文件核对','File checks')):'')+(mode==='compare'?go('oxRead',tr('查看时序','Time series')):'')+(x&&mode==='read'?go('oxCompare',tr('方案对比','Compare')):'');
       if(mode==='check'){
         host.innerHTML=`<div class="ox-scroll"><div class="ox-preview"><h2>${x?tr('先对照外部结果与当前模型','Review this output against your model'):tr('查看独立报告','Inspect a standalone report')}</h2>${check(r)}<footer>${go('oxCancel',tr('取消','Cancel'))}${btn('oxRead','',x?tr('独立查看时序','View time series'):tr('阅读这份报告','Read report'),'','sbtn primary')}</footer></div></div>`;
       }else if(mode==='read'){
         view=Results.mount(host,{lang,api:bridge,meta:x,report:r.report,isolated:true});
       }else{
         compared=true;
         view=Compare.mount(host,{lang,api:bridge,meta:x,report:'',name:r.external,toast:tip});
       }
       at('oxRead',()=>show('read'));at('oxCheck',()=>show('check'));at('oxCompare',()=>show('compare'));
       at('oxCancel',finish);at('oxClose',finish)
     }
     let settle;
     const done=new Promise(resolve=>{settle=resolve;d.onclose=resolve});
     // WebView2 can defer 'close' while the app is hidden. Do not leave the
     // workspace inert until another animation frame becomes available.
     function finish(){if(d.open)d.close();settle()}
     d.oncancel=e=>{e.preventDefault();finish()};
     show('check');d.showModal();$('#oxRead').focus({preventScroll:true});await done
   }catch(error){
     toast(error.message||tr('读取失败，原工程保留。','Read failed. The project has been kept.'),true)
   }finally{
     view?.destroy?.();d?.remove();
     if(session)await remote('close').catch(()=>{});
     pending=false;$('#app').inert=false;
     if(compared&&['compare','atlas'].includes(page))navigate(page);
     if(previous?.isConnected)previous.focus({preventScroll:true})
   }
 }
 return {open,busy:()=>pending}
})();

function fileGuide74(opened,has){
 const choose=(stem,learn='start')=>({page,learn,figure:'read'+stem.replaceAll('_','')+'t74'});
 const report=k=>choose('rp_'+k,'results'),field=k=>choose('fl_'+k),transfer=k=>choose('tx_'+k,'data');
 const pop=document.querySelector('#pop:not([hidden])')?.dataset.owner;
 if(!opened){
   if(pop==='files')return choose('bk_menu');
   if(pop==='exports'&&meta&&page==='map')return choose('bk_export');
   if(pop==='layers')return field('layers');
 }
 if(has('#guard74'))return choose('bk_guard');
 if(has('.pr-pane')&&!has('#prMode'))return choose('bk_save');
 if(has('#prMode')&&$('#prMode').value!=='-1')return choose('bk_copy');
 if(has('#outside74')){
   return opened.dataset.mode==='check'?report(has('.different')?'mismatch':has('.ox-table')?'check':'report'):
     opened.dataset.mode==='compare'?{page,learn:'compare'}:report(has('.rs-search')?'report':'series')
 }
 if(has('#bSec'))return field('query');
 if(has('#bg0'))return field('backdrop');
 if(has('#connectStatus'))return field($('#ok')?.disabled?'node':'attach');
 if(has('.au-diff'))return field('length');
 if(has('[name=lengthPct]'))return field('threshold');
 if(has('#removeModelObject'))return field('cancel');
 if(has('#syncslope'))return transfer('scope');
 if(has('.sync-count')&&!has('[data-sync-guide=package]'))return transfer('cancel');
 if(has('.ie-modal pre')&&activeView?.section==='SUBCATCHMENTS')return transfer('remove');
 if(has('.ie-modal textarea')&&activeView?.section==='SUBCATCHMENTS')return transfer('file');
 if(opened)return null;
 if(page==='results'){
    if($('#fromFile'))return report('load');
    if($('.rs-search')&&!meta)return report('error');
    if($('.rs-start'))return report('profile')
 }
 if(page==='map'){
    if($('#notices [data-tutorial="referenced"]'))return field('blocked');
    if($('#tool-measure.active'))return field('tape');
    if(!file&&dirty&&extractedCopy)return choose('bk_detached')
 }
 if(page==='audit'&&$('.au-focus .au-origin code'))return field('evidence');
 if(page==='model'&&activeView?.section==='!'&&$('.ie-validation [data-issue]')?.textContent.includes('编号或选项重复'))return transfer('issue');
 if(page==='model'&&activeView?.section==='SUBCATCHMENTS'&&$('.ie-query')?.value)return transfer('start');
 return null;
}
