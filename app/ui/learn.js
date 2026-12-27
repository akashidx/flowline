'use strict';
window.FlowLearn=(()=>{
 const openBook='<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7" aria-hidden="true"><path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/></svg>'
 let tab=0,steps=[0,0,0,0],dialog,english=false,compare='',answers={},passed=new Set()
 const t=(a,b)=>english?b:a,s=v=>esc(v[english?1:0]),labs=()=>window.FLLabs.definitions
 const $d=q=>dialog.querySelector(q)
 const courses=()=>window.FLLessons,fac=()=>window.FLPractices,tasks=()=>window.FLTasks
 function groups(){return [t('水文入门','Lessons'),t('设计小实验','Experiments'),t('设施图鉴','Green infrastructure'),t('功能地图','Task guide')]}
 function title(i){return [()=>s(courses()[i].title),()=>s(labs()[i][1]),()=>s(fac()[i].name),()=>esc(tasks()[i][english?2:1])][tab]()}
 function list(){return [courses(),labs(),fac(),tasks()][tab]}
 const chap=a=>({volume:'folded',site:'site',results:'results',design:'auto',profile:'node',diagnosis:'focus',observed:'results',folded:'folded',compare:'compare'}[a])
 function manual(id,label){
  return `<button data-learn="manual" data-id="${esc(id)}" class="lc-action">${openBook}${label||t('打开图解手册','Open illustrated guide')}</button>`
 }
 function references(refs,src){
   if(!refs?.length)return ''
   return `<details class="lc-refs"><summary>${t('出处与延伸阅读','References')}</summary>${refs.map(k=>src[k]).filter(Boolean).map(r=>`<div><b>${esc(r.title)}</b>　${esc(r.section)}<small>${esc(r.url)}</small></div>`).join('')}</details>`
 }
 function answer(l){
   const n=answers[l.id],done=n===l.answer
   return `<div class="lc-quiz"><div class="lc-cap">${t('随堂练习','QUICK CHECK')}</div><b>${s(l.question)}</b>
    ${l.options.map((q,i)=>`<button class="${i===n?(done?'is-right':'is-wrong'):''}" data-learn="answer" data-key="${i}" aria-pressed="${i===n}"><i>${String.fromCharCode(65+i)}</i>${s(q)}</button>`).join('')}
    <div class="lc-reason" role="status">${n===undefined?'':`<strong>${done?t('答对了。','Correct. '):t('再想一想。','Try again. ')}</strong> ${s(l.why)}`}</div></div>`
 }
 function lesson(i){
   const l=courses()[i],tips=l.steps.map((a,j)=>`<section><i>0${j+1}</i><div><b>${s(a.title)}</b><p>${s(a.text)}</p></div></section>`).join('')
   const extra=({rain:[1,0],runoff:[1,1],measures:[2,1],terrain:[1,2],choice:[2,5]})[l.id]
   return `<p class="lc-intro">${s(l.intro)}</p>
     <div class="lc-body"><div class="lc-steps">${tips}
     <div class="lc-exercise"><b>${t('动手做一次','Try it yourself')}</b><p>${s(l.exercise)}</p></div>
     </div><div>${answer(l)}
     <div class="lc-stack">${extra?`<button class="lc-action primary" data-learn="goto" data-tab="${extra[0]}" data-key="${extra[1]}">${icon(extra[0]===2?'leaf':'chart-spline')}${extra[0]===2?t('认识相关设施','Explore the practice'):t('用滑块试一试','Try a slider experiment')}</button>`:''}
     ${['rain','runoff','measures','choice'].includes(l.id)?`<button class="lc-action" data-learn="yard">${icon('play')}${t('用 SWMM 算一座小院','Run a courtyard in SWMM')}</button>`:''}
     ${l.id==='rain'?weatherButton():''}
     ${manual(chap(l.action),t('图解操作步骤','See the walkthrough'))}</div>
     ${references(l.refs,window.FLLessonSources)}</div></div>`
 }
 function facility(p){
   const fields=[['path','水从哪里来，往哪里去','Where does water go?'],['where','适合放在哪里','Where it fits'],['watch','落图前核对','Check before design'],['care','后期怎么养护','Maintenance'],['model','怎样放进模型','Modelling']]
   return `<article><div class="lc-art"><div><b>${s(p.name)}</b><span>${p.code?'SWMM · '+esc(p.code):t('景观措施','Site strategy')}</span></div>
   <button class="lc-open" data-learn="enlarge" data-id="${p.id}" title="${t('放大剖面','Enlarge section')}">${window.FLPracticeArt(p.id,english)}<small>${t('放大剖面','Enlarge section')} ↗</small></button>
   <p>${s(p.intro)}</p></div><dl>${fields.map(([key,z,e])=>`<div><dt>${t(z,e)}</dt><dd>${s(p[key])}</dd></div>`).join('')}</dl>
   ${references(p.refs,window.FLPracticeSources)}</article>`
 }
 function displayFacility(i){
   const a=fac()[i],b=fac().find(p=>p.id===compare&&p!==a)
   return `<label class="lc-compare">${t('放在一起看','Compare with')}<select id="lcOther">
    <option value="">${t('仅当前设施','Single practice')}</option>${fac().filter(p=>p!==a).map(p=>`<option value="${p.id}" ${p===b?'selected':''}>${s(p.name)}</option>`).join('')}</select>
    <small>${t('概念示意，构造与水位不按比例','Concept details · not to scale')}</small></label><div class="lc-fac ${b?'lc-split':''}">${facility(a)}${b?facility(b):''}</div>
    <p class="lc-info">${t('有 SWMM 代码表示求解器能描述这类控制措施。自动选案目前以去硬化和雨水花园为主。场地条件、材料和养护需要另行确定。','A code indicates an available solver control. Automated layouts focus on depaving and rain gardens. Verify site conditions, materials and maintenance separately.')}</p>
    ${manual('auto',t('查看自动设计的范围','What automated design covers'))}`
 }
 function weatherButton(){
   return `<button class="lc-action" type="button" data-learn="weather76">${icon('droplets')}${t('试算 · 哪场雨的径流峰值更高？','Try · Which storm peaks higher?')}</button>`
 }
 function task(i){
   const a=tasks()[i],copy=n=>esc(a[n+(english?1:0)])
   return `<div class="lc-route">${copy(3)}</div>${a[0]==='shift'?ShiftExercise.page(english):a[0]==='intake'?InflowLesson.page(english):''}<div class="lc-tasktext"><h3>${t('做什么，怎么看结果','What to look for')}</h3><p>${copy(5)}</p><h3>${t('继续前先检查','Before you continue')}</h3><p>${copy(7)}</p></div>
    ${['node','storm'].includes(a[0])?`<button class="lc-action" type="button" data-learn="peak72">${t('练习 · 曲线全零也会溢流吗','Exercise · A missed flood')}</button>`:''}
    ${a[0]==='intake'?`<button class="lc-action" type="button" data-learn="terrain69">${t('练习 · 换三个探查点','Exercise · three approach points')}</button> <button class="lc-action" type="button" data-learn="section70">${t('练习 · 土层越厚越好吗','Exercise · Is deeper better?')}</button> <button class="lc-action" type="button" data-learn="folio71">${t('练习 · 六步读图','Exercise · Read a sheet')}</button>`:''}
    ${a[0]==='climate'?weatherButton():''}
    ${manual(a[0],t('查看本章与操作截图','Open this chapter'))}${a[0]==='shift'?manual('placement',t('先看三维落位','Start with 3D placement'))+`<button class="lc-action" data-learn="goto" data-tab="3" data-key="${tasks().findIndex(row=>row[0]==='intake')}">${t('试试接水量','Explore inflow')}</button>`:''}
    <div class="lc-info">${t('F1 打开离线手册。按 / 输入关键词，点击截图即可放大。学习中心不会替换当前工程。','F1 opens the local guide. Press / to search. Select a screenshot for a closer look. Your project stays unchanged. Chapter links may open Chinese reference material.')}</div>`
 }
 const selected=()=>steps[tab]
 function rows(){
   const n=selected()
   return list().map((item,i)=>`<button data-learn="select" data-key="${i}" class="lc-row" aria-current="${n===i?'step':'false'}">
      <span>${tab===0&&passed.has(item.id)?icon('check'):String(i+1).padStart(2,'0')}</span><b>${title(i)}</b></button>`).join('')
 }
 function draw(){
   const i=selected(),head=title(i),count=list().length
   dialog.innerHTML=`<header><div>${openBook}<b>${t('学习中心','Learning centre')}</b></div>
    <nav>${groups().map((name,n)=>`<button data-learn="tab" data-key="${n}" aria-pressed="${n===tab}">${name}</button>`).join('')}</nav>
    <button data-learn="yard" class="yc-entry">${t('院子实算','Courtyard lab')}</button>
    <button data-learn="lang">${t('English','中文')}</button><button class="lc-x" data-learn="exit" aria-label="${t('关闭','Close')}">×</button></header>
   <div class="lc-wrap"><aside><div class="lc-top">${tab===0?`<div class="lc-count"><b>${t('已答对','Solved')}</b><span>${passed.size} / ${courses().length}</span></div><progress value="${passed.size}" max="${courses().length}"></progress>`:`<input type="search" id="lcQuery" autocomplete="off" aria-label="${t('查找','Filter')}" placeholder="${t('在本栏查找','Filter this list')}">`}</div>
   <div class="lc-items">${rows()}</div><div class="lc-foot">${t('离线学习 · 保留当前工程','Offline · project unchanged')}</div></aside>
   <main><div class="lc-cap">${groups()[tab]}　/　${String(i+1).padStart(2,'0')}　·　${count}</div>
   <h2>${head}</h2>
   ${[lesson,idx=>window.FLLabs.card(idx,english),displayFacility,task][tab](i)}
   ${tab===1?`<button class="lc-action" data-learn="yard">${icon('play')}${t('下一步 · 用 SWMM 实算院子','Try the courtyard in SWMM')}</button>`:''}
   <footer><button data-learn="previous" ${i?'':'disabled'}>←　${t('上一项','Previous')}</button>
   ${tab!==0?`<button data-learn="tab" data-key="0">${t('回到课程','Back to lessons')}</button>`:''}
   ${i+1<count?`<button class="lc-action primary" data-learn="next">${t('下一项','Next')}　→</button>`:`<button class="lc-action primary" data-learn="exit">${t('回到工程','Return to project')}</button>`}</footer>
   </main></div>`
   if(tab===3&&tasks()[i][0]==='shift')ShiftExercise.draw($d('main'),english)
   if(tab===1)window.FLLabs.compute(i,$d('main'),english)
   $d('.lc-row[aria-current=step]').scrollIntoView({block:'nearest'})
   $d('main').scrollTop=0
 }
 function help(id){
   const key=id||[()=>chap(courses()[selected()].action),()=>labs()[selected()][3],()=>'auto',()=>tasks()[selected()][0]][tab]()
   return api('manual',{page,learn:english&&key==='folded'?'valeen':key})
 }
 function onClick(e){
   let button=e.target.closest('button[data-learn]')
   if(!button||button.disabled)return
   const {learn:action,key,id}=button.dataset,i=selected()
   if(action==='exit'){dismiss(dialog);return}
   if(action==='manual'){help(id);return}
   if(action==='enlarge'){
      const p=fac().find(f=>f.id===id),pop=document.createElement('dialog')
      pop.className='lc-detail'
      pop.innerHTML=`<div><b>${s(p.name)}</b><span>${t('示意，非施工详图','Illustration · not for construction')}</span><button class="lc-action">${t('返回图鉴','Back')}　Esc</button></div>${window.FLPracticeArt(p.id,english)}<p>${s(p.path)}</p>`
      const leave=()=>{dismiss(pop);button.focus({preventScroll:true})}
      pop.querySelector('button').onclick=leave
      pop.oncancel=e=>{e.preventDefault();leave()}
      pop.onclose=()=>{if(pop.isConnected)leave()}
      dialog.append(pop);pop.showModal();return
   }
   if(action==='weather76'){SiteWeather.study(english,button).catch(e=>toast(e.message||String(e),true));return}
   if(action==='peak72'){PeakLesson.open(english,button);return}
   if(action==='folio71'){ReviewLesson.open(english,button).catch(e=>toast(e.message||String(e)));return}
   if(action==='section70'){SectionExercise.start(english,button);return}
   if(action==='terrain69'){GroundLesson.open(english,button);return}
   if(action==='case68'||action==='judge68'){InflowLesson.change($d('main'),english,action,+key);return}
   if(action==='relay'||action==='judge'){ShiftExercise.change($d('main'),english,action,+key);return}
   if(action==='answer'){
     const lesson=courses()[i],n=+key
     answers[lesson.id]=n
     if(n===lesson.answer&&!passed.has(lesson.id)){
        passed.add(lesson.id)
        $d('progress').value=passed.size
        $d('.lc-count span').textContent=passed.size+' / '+courses().length
        $d('.lc-items').innerHTML=rows()
        api('lessonPass',{id:lesson.id}).catch(()=>toast(t('本次进度仅保留至退出','Progress saved for this session only'),true))
     }
     $d('.lc-quiz').outerHTML=answer(lesson)
     $d('.lc-quiz button[data-key="'+key+'"]').focus({preventScroll:true})
     $d('.lc-reason').scrollIntoView({block:'nearest'})
     return
   }
   if(action==='yard'){window.YardLesson.open(english);return}
   if(action==='lang')english=!english
   if(action==='tab')tab=+key
   if(action==='select')steps[tab]=+key
   if(action==='previous')steps[tab]=Math.max(0,i-1)
   if(action==='next')steps[tab]=Math.min(i+1,list().length-1)
   if(action==='goto'){tab=Number(button.dataset.tab);steps[tab]=+key}
   if(tab===2&&fac()[selected()].id===compare)compare=''
   draw()
   if(action==='select')$d('.lc-row[aria-current=step]').focus({preventScroll:true})
   else $d('button[data-learn=tab][aria-pressed=true]').focus({preventScroll:true})
 }
 function dismiss(current){
   if(!current)return
   if(current.open)current.close()
   current.remove()
   if(dialog===current)dialog=null
 }
 function open(){
   if(dialog?.open)return
   english=lang==='en'
   dialog=document.createElement('dialog')
   dialog.id='flLearn'
   dialog.setAttribute('aria-label',t('学习中心','Learning centre'))
   document.body.append(dialog)
   const current=dialog
   current.oncancel=e=>{e.preventDefault();dismiss(current)}
   current.onclose=()=>{if(current.isConnected)dismiss(current)}
   current.onclick=onClick
   current.oninput=e=>{
     if(e.target.type==='range')window.FLLabs.compute(selected(),$d('main'),english)
     if(e.target.id==='lcQuery'){
       const q=e.target.value.toLowerCase().trim().split(/\s+/).filter(Boolean)
       const matches=[...dialog.querySelectorAll('.lc-row')]
       let visible=0
       matches.forEach((el,i)=>{
         const row=list()[i],text=(tab===1?row[1]:tab===2?[row.name,row.code,row.intro,row.where]:row.slice(1,7)).flat().join(' ').toLowerCase()
         const byCode=tab===2&&q.length===1&&fac().some(f=>f.code&&f.code.toLowerCase()===q[0])
         el.hidden=byCode?row.code.toLowerCase()!==q[0]:!q.every(k=>text.includes(k))
         if(!el.hidden)visible++
       })
       $d('.lc-foot').textContent=visible?t('从列表中选择','Pick a result'):t('没有匹配项，换个词试试','Try another term')
     }
   }
   current.onchange=e=>{
     if(e.target.id==='lcOther'){compare=e.target.value;draw();$d('#lcOther').focus({preventScroll:true})}
   }
   current.showModal()
   draw()
   $d('button[data-learn=tab][aria-pressed=true]').focus()
 }
 function load(ids){
   passed=new Set((Array.isArray(ids)?ids:[]).filter(id=>courses().some(item=>item.id===id)))
   for(const row of courses())if(passed.has(row.id))answers[row.id]=row.answer
   steps[0]=Math.max(0,courses().findIndex(r=>!passed.has(r.id)))
 }
 return {open,help,load,openBook}
})()
