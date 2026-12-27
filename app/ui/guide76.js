function rain76(opened,has){
 const shot=(k,learn='climate')=>({page,learn,figure:'readsw76'+k+'t76'})
 if(!opened&&page==='map'&&!file&&document.getElementById('startupRecovery'))
    return {page,learn:'start',figure:'readsw77recoveryt77'}
 if(has('#adBook.ad-storm-book')){
    const id=opened.querySelector('.ad-book-tabs [aria-pressed=true]')?.id
    const key=({adSeePlan:'site',adSeeAxon:'flow',adSeeCut:'rank'})[id]||'fit'
    return {page,learn:'climate',figure:'readsw77'+key+'t77'}
 }
 if(has('#siteWeather')){
    if(opened.dataset.stage==='locate')return shot(has('#swPlaces:not([hidden])')?'places':'locate')
    if(opened.dataset.stage==='result')return shot('result')
    return shot(opened.dataset.mode==='learn'?'trial':'pick')
 }
 if(has('#seGrid'))return shot(has('#seTail:disabled')?'bound':'start')
 if(has('#sweepDialog')&&has('.sw-surface')&&has('#hsParts'))return shot('matrix')
 if(has('#adStorm.ss-live')&&source.startsWith('; FLOWLINE_HOUR_SET_V1 ')&&source.includes('; Independent free outlets.'))return shot('criteria')
 if(has('#hsAll')&&source.includes('; Independent free outlets.'))return shot('review')
 return null
}

// 中文页面，用于 guideForTask() 的语言分流之后。无关对话框和通用帮助沿用原有逻辑。
function climate76(opened,has){
 const go=key=>({page,learn:'climate',figure:'read'+key.replaceAll('_','')+'t76'})
 if(opened){
   if(page!=='climate'||opened.id!=='dialog'||!has('#ok'))return null
   const title=opened.querySelector('h2')?.textContent.trim()
   if(title==='建立独立的产流筛查副本')return go(has('p:nth-of-type(5)')?'wx76_day':'wx76_cpc')
   if(title==='创建独立的小时降雨方案')return go('wx76_bind')
   if(title==='GHCN 研究数据')return go('wx76_station')
   return null
 }
 const daily=source.includes('2025 | Daily precipitation | runoff screening only')
 if(page==='model'&&activeView?.section==='OPTIONS'){
   if(daily)return go('wx76_screening')
   if(source.startsWith('; FLOWLINE HOURLY 2025 |'))return go('wx76_time')
 }
 if(page!=='climate')return null
 const notice=Array.from(document.querySelectorAll('#notices .toast.err')).at(-1)?.textContent||''
 if(/所选研究包与版本不符|文件检查失败|未找到该数据包/.test(notice))return go('wx76_retry')
 if(/请从完整管网原工程开始/.test(notice))return go('wx76_reopen')
 if(document.querySelector('#wxloc:focus,#wxx:focus,#wxy:focus'))return go('wx76_location')
 if(document.querySelector('#fineLayout')&&Number(document.querySelector('#wxmonth')?.value)>0)return go('wx76_precise')
 if(document.querySelector('#hxmodel:enabled')){
   if(daily)return go('wx76_reopen')
   const h=Climate.archive().hour
   if(h?.active&&(h.start<h.active.start||h.end>h.active.end))return go('wx76_extend')
   if(h?.h===24&&h.index>=0)return go('wx76_hour')
 }
 return null
}

function errors76(opened,has){
 if(!opened)return null
 const shot=(learn,k)=>({page,learn,figure:'read'+('er76_'+k).replaceAll('_','')+'t76'})
 if(has('#prRun')&&has('#prStop'))return shot('start','restore')
 if(has('#sweepDialog')&&has('.ss-block')&&has('[data-ss=back]'))return shot('storm','rain')
 if(has('.rr-busy'))return shot('paint','wait')
 if(has('.rr-review')&&has('#rrDetails:not([hidden])'))return shot('paint','proof')
 if(opened.id!=='dialog')return null
 const title=opened.querySelector('h2')?.textContent.trim()
 if(title==='部分文件未能生成')return shot('exhibit','partial')
 if(title==='三维模型提示')return shot('exhibit','extent')
 if(title==='无法读取设计图层')return shot('paint','layer')
 if(title==='无法完成三维回传')return shot('paint','source')
 return null
}

// Context-sensitive help only when the matching editor controls are visible.
function tools76(opened,has){
 const shot=(key,learn='data')=>({page,learn,figure:'readti76'+key+'t76'})
 const q=selector=>document.querySelector(selector)
 if(opened){
   if(has('.ad-approve')&&has('#adYes')&&!/接水试算|Inflow study/i.test(opened.querySelector('.ad-approve b')?.textContent||''))return shot('create','start')
   return null
 }
 const pop=q('#pop:not([hidden])')?.dataset.owner
 if(pop)return pop==='moreDraw'&&page==='map'?shot('menu','start'):null
 const focus=document.activeElement
 if(page==='model'&&q('.ie-table')){
   const btn=q('.ie-table [data-do]:hover,.ie-bar [data-do]:hover,.ie-foot [data-do]:hover')||focus
   const action=btn?.closest('[data-do]')?.dataset.do
   if(['insert','copy','add','csv'].includes(action))return shot(action)
   const tags=activeView?.section==='TAGS'
   const filter=q('.ie-query')?.value
   if(filter&&q('[data-do=csv]')&&(tags||(activeView?.section!=='SUBCATCHMENTS'&&focus?.matches('.ie-query'))))return shot('csv')
   if(tags&&!filter){
     const ids=[...document.querySelectorAll('.ie-table tbody tr')]
     const row=focus?.closest('.ie-table tbody tr')
     const n=ids.indexOf(row)
     if(n>=0){
       const record=r=>[...r.querySelectorAll('input[data-c]')].map(el=>el.value).join('\t')
       const key=record(row)
       if(n>0&&key.trim()&&record(ids[n-1])===key)return shot('copy')
       if(n<ids.length-1&&n>0)return shot('insert')
       if(n===ids.length-1)return shot('add')
     }
     if(!ids.length)return shot('add')
   }
   return null
 }
 if(page!=='map'||!q('#network'))return null
 const selected={DIVIDERS:'divider',PUMPS:'pump',ORIFICES:'orifice',WEIRS:'weir',OUTLETS:'outlet'}
 if(q('#network.draw')){
   const label=q('#tip:not([hidden])')?.textContent||''
   for(const [section,key] of Object.entries(selected))if(label.startsWith(nm(section)+' · '))return shot(key,'start')
   return q('.map-tools .active')?null:shot('menu','start')
 }
 const sec=q('#inspector [data-edit]')?.dataset.edit
 if(selected[sec])return shot(selected[sec],'start')
 if(!sec&&!file&&dirty&&q('#tool-select.active')){
   if(redo.length&&typeof redo.at(-1)==='object')return shot('restore','start')
   if(undo.length&&typeof undo.at(-1)==='object')return shot(meta?.job?'adopt':'redo','start')
 }
 return null
}

function home76(opened,has){
 const go=(k,learn='start')=>({page,learn,figure:'read'+('hm76_'+k).replaceAll('_','')+'t76'})
 if(opened){
   if(opened.id!=='dialog')return null
   if(has('.home-shell')&&has('#homeDemo'))return go('home')
   const title=opened.querySelector('h2')?.textContent.trim()
   if(title==='快速上手')return go('tips')
   if(title==='制作一套对比图')return go('demo')
   if(title==='自动设计需要场地与降雨')return go('blank','auto')
   if(has('#guardCopy')&&opened.querySelector('#guard74')?.textContent.includes('恢复工作区会替换'))return go('guard')
   return null
 }
 if(document.querySelector('#pop:not([hidden])'))return null
 if(document.querySelector('#run.busy')&&!document.querySelector('#app[inert]'))return go('stop')
 if(page==='compare'&&document.querySelector('.cp-entry input[type=checkbox]:not(:checked)'))return go('hide','compare')
 if(page==='atlas'&&document.querySelector('#axlist .is-on [data-sheet="08-Comparison"]')&&
    !document.activeElement?.closest('.ax-right'))return go('sheet','design')
 return null
}
