'use strict';
window.YardLesson=(()=>{
 const Art=window.YardArt,D={minutes:60,area:40,capture:50,x:6,y:2}
 let box,v={...D},en=false,busy=false,tools={},views=[],key='',tab='curve',full=false,time=0,choice='',drag,book=null
 let status='',bad=false,exported=null,mode='art'
 const t=(a,b)=>en?b:a,n=(x,d=2)=>Number(x).toFixed(d),f=(x,d=2)=>+n(x,d)
 const get=s=>box.querySelector(s),selected=()=>views.find(o=>o.key===key)
 const valid=()=>{const o=selected()?.result;return o&&['minutes','area','capture'].every(k=>v[k]===o[k])}
 const ready=()=>tools.blender||tools.skp
 const format=x=>x>0?'−'+n(x):x<0?'+'+n(-x):'0.00'
 const input=(k,z,e,unit,list)=>`<div class="yc-param" role="group" aria-label="${t(z,e)}"><label>${t(z,e)} <small>${unit}</small></label><div>${list.map(value=>`<button data-y="param" data-param="${k}" data-num="${value}" aria-pressed="${v[k]===value}">${value}</button>`).join('')}</div></div>`
 const act=(id,z,e,style='',extra='')=>`<button data-y="${id}" class="${style}" ${extra}>${t(z,e)}</button>`
 const hashLayout=()=>[v.x,v.y,v.area,v.capture,v.minutes,en,key].join('|')
 function label(){
    const area=f((400-v.area)*v.capture/100)
    return t(`雨深 30 mm，平均雨强 ${n(1800/v.minutes,0)} mm/h。花园接收余下硬地径流的 ${v.capture}%，折算硬地 ${area} m²，另有自身降雨。`,`30 mm of rain at ${n(1800/v.minutes,0)} mm/h. The garden takes ${v.capture}% of remaining paved runoff (${area} m² equivalent) plus direct rain.`)
 }
 function sidebar(){
   return `<div id="ycPlan" tabindex="0" role="group" aria-label="${t('花园平面，可用方向键平移','Garden plan. Arrow keys move the footprint')}">${Art.plan(v,en)}</div>
   <div class="yc-note">${t('拖动绿色矩形或用方向键调整位置','Drag the green footprint or use arrow keys')}${act('origin','复位','Reset')}</div>
   ${input('minutes','降雨历时','Duration','min',[15,30,60,120])}
   ${input('area','花园占地','Garden','m²',[10,20,40,60,80])}
   ${input('capture','硬地接入','Capture','%',[0,25,50,75,100])}
   <p class="yc-tip">${label()}</p>
   <div class="yc-actions">${act('run','模拟现状与方案','Run the pair','yc-go')}${act('sweep','对照三档接入','Test 3 rates','yc-alt')}</div>
   <div class="yc-note">${t('同一面积，试算 0%、50%、100% 三档。','One area · 0%, 50%, 100% capture.')}</div>`
 }
 function welcome(){
   const changed=views.length>0
   return `<div class="yc-before"><div class="yc-kicker">${t('从一座虚构小院开始','A FICTIONAL COURTYARD')}</div>
   <h2>${changed?t('条件改了，先看哪里会变','Test the changed assumptions'):t('让更多水流进花园，峰值一定更低吗？','Does routing more water into a garden always reduce the peak?')}</h2>
   <p>${changed?t('上一次的图表已收起。重新模拟后，才能用新条件读数或出图。','Previous results are hidden. Run the new inputs before reading results or exporting.'):t('一场 30 mm 的雨落在院子里，总共 15 m³。先把一部分铺装改为雨水花园，再把硬地上的水引进去。','30 mm over this courtyard is 15 m³ of rain. Replace some paving with a garden, then direct runoff into it.')}</p>
   <div class="yc-journey">
   ${[[t('先定面积','Size it'),t(`硬地 400 → ${400-v.area} m²，西边绿地 100 m² 保留。`,`Paving goes from 400 to ${400-v.area} m². Keep 100 m² of planting.`)],
   [t('再看时间','Set the storm'),t(`雨深不变，${v.minutes} 分钟下完。雨后再看 4 小时。`,`Same depth in ${v.minutes} min. Watch a further four hours after rain.`)],
   [t('比较两条线','Compare flows'),t('先看排口最忙时每秒排多少水，再看这一场总共排多少。','Read the highest outfall flow, then compare total volume.')]].map(([h,b],i)=>`<div><span>0${i+1}</span><b>${h}</b><p>${b}</p></div>`).join('')}</div>
   <div class="yc-question"><b>${t('先猜一猜','Make a prediction')}</b><p>${t('把剩余硬地的接入比例从 50% 提到 100%，排口峰值会怎样？','What happens to the peak when capture rises from 50% to 100%?')}</p>
   ${[['up','升高','Higher'],['down','降低','Lower'],['same','不变','Same']].map(([k,z,e])=>act('predict',z,e,'',`data-pick="${k}" aria-pressed="${choice===k}"`)).join('')}
   <p>${choice?t('已记下预测。点左边「对照三档接入」检验。','Prediction recorded. Test three rates on the left to check it.'):t('可以直接开始模拟。每一档都用同一场雨重算现状和改造。','Or run the model directly. Each pair shares one storm.')}</p></div>
   <details><summary>${t('这里假设了什么？','Model assumptions')}</summary>${assumptions()}</details></div>`
 }
 function assumptions(){
    return `<p>${t('教学场地只有一个汇水分区和一个自由排口。没有管网、外部来水或下游顶托。地面南低北高，坡度 1%。蓝箭头表示接入关系，位置与箭头数量不代表水力流路或进水口。','One catchment and one free outfall. No network, external inflow or tailwater. A 1% fall to the south. Blue arrows indicate routing intent, not actual inlets or flow paths.')}</p>
    <p>${t('30 mm 均匀等强合成雨。原有绿地用 Horton 下渗，最大和最小速率 60、6 mm/h。蒸发为零。雨水花园用 RG，围堰 150 mm、土层 450 mm，导水率 15 mm/h。这些是练习取值。','A synthetic 30 mm constant storm. Existing soil uses Horton infiltration at 60 to 6 mm/h. No evaporation. Rain garden RG uses a 150 mm berm, 450 mm soil layer and 15 mm/h conductivity. All values are illustrative.')}</p>
    <p>${t('SWMM 只看到分区参数。移动矩形不会改变同区同面积的水文计算。能否真正引水、什么时候漫上路面、具体做多深都要另行核对。','SWMM uses catchment parameters. Translating the same area within it leaves this simulation unchanged. Verify grading, drainage access and ponding separately.')}</p>`
 }
 function overview(d){
   const metric=(z,e,key,unit,delta,precision)=>`<div><label>${t(z,e)} · ${unit}</label><div><strong>${n(d.design[key],precision)}</strong> <b class="${delta<0?'yc-alert':''}">${format(delta)}%</b></div><small>${t('较现状','vs. current')} ${n(d.current[key],precision)}</small></div>`
   return `<div class="yc-summary">
   ${metric('排口峰值','Peak flow','peak_lps','L/s',d.delta.peak_pct,3)}
   ${metric('排口总量','Outfall volume','volume_m3','m³',d.delta.volume_pct,4)}
   <div><label>${t('花园表面出水','Garden surface outflow')} · m³</label><div><strong>${n(d.design.lid.surface_m3,4)}</strong></div><small>${t('不等于路面积水','Not street flooding')}</small></div></div>`
 }
 function hydro(d){
   const l=Art.span(d,full)
   return `<div class="yc-chartMenu"><b>${t('排口流量','Outfall flow')} · L/s</b><span>${t('每 5 秒一个值','5 s samples')}</span>
    ${act('extent',full?'只看降雨前后':'全程含雨后 4 小时',full?'Focus on rain':'Show full run')}</div>
    ${Art.chart(d,full,en)}
    <div class="yc-read"><strong id="ycTime"></strong><span class="yc-flow-now">┄ ${t('现状','Existing')} <b></b></span><span class="yc-flow-now">━ ${t('方案','Design')} <b></b></span></div>
    <input id="ycCursor" type="range" aria-label="${t('读数时刻','Read-out time')}" min="0" max="${l}" value="${Math.min(time,l)}">
    <p class="yc-explain">${t(`从开雨起计时。点曲线或拖滑块读数。方案峰值最早在 ${Art.time(d.design.peak_s)} 出现。总量按全部 ${d.n} 个排口流量保存值和初始零点做梯形积分，不会随缩放改变。`,`Read time from the start of rainfall. The design first peaks at ${Art.time(d.design.peak_s)}. Volume uses all ${d.n} samples and an initial zero by trapezoidal integration, independent of zoom.`)}</p>`
 }
 function budget(d){
   const r=d.design,lid=r.lid
   const bar=(z,e,val,total,cl)=>`<div class="yc-line"><span>${t(z,e)}</span><i><i style="width:${Math.max(0,Math.min(100,val/total*100))}%;background:${cl}"></i></i><b>${n(val,4)} m³</b></div>`
   return `<section class="yc-balance"><h3>${t('全院 · 雨水往哪里走','Whole court · water accounting')}</h3>
   ${bar('地表径流','Surface runoff',r.runoff_m3,15,'#407786')}
   ${bar('下渗','Infiltration',r.infil_m3,15,'#388768')}
   ${bar('储量净增加','Net storage gain',r.storage_change_m3,15,'#c58e46')}
   <p>${t(`全院降雨 15 m³，蒸发为 0。末存 ${n(r.final_m3,4)} 减去初存 ${n(r.initial_m3,4)} 得到净增加。上面三项按报告深度折算。排口总量按 5 秒流量积分，两者末位可能有舍入差。`,`15 m³ of rain, no evaporation. Final ${n(r.final_m3,4)} minus initial ${n(r.initial_m3,4)} m³ gives the storage gain. Rounded report depths can differ slightly from the integrated 5 s outfall flows.`)}</p>
   <h3>${t('只看花园 · 这些水已经计入上表','Garden only · already counted above')}</h3>
   <p>${t('花园直接受雨','Direct rainfall')} ${n(lid.direct_m3,4)} + ${t('铺装来水','paving run-on')} ${n(lid.paving_inflow_m3,4)} = ${n(lid.inflow_m3,4)} m³</p>
   ${bar('花园储量净增','Storage gain',lid.storage_change_m3,lid.inflow_m3,'#c58e46')}
   ${bar('表面出水','Surface outflow',lid.surface_m3,lid.inflow_m3,'#407786')}
   <p>${t('初存为土厚 450 mm × 体积含水率 10% × 花园面积。末存水不能当作永久消纳或已渗到场地下方的水。','Initial storage is 450 mm of soil at 10% volumetric moisture times the footprint. It need not be permanent retention or deep infiltration.')}</p></section>`
 }
 function table(){
   if(views.length!==3)return `<div class="yc-question">${t('保持这场雨和花园面积，试算余下硬地的三种接入比例。先猜哪一档能把峰值压得最低。','Keep rainfall and garden size fixed. Which share of paved runoff will give the lowest peak?')}<p>${act('sweep','对照三档接入','Test three rates','yc-go')}</p></div>`
   const rows=views.map(v=>v.result),a=rows[1].design,b=rows[2].design
   const outcome=(x,y,d=3)=>n(x,d)===n(y,d)?'same':y>x?'up':'down'
   const trend=outcome(a.peak_lps,b.peak_lps),vol=outcome(a.volume_m3,b.volume_m3,4)
   const direction=k=>({up:t('上升','higher'),down:t('下降','lower'),same:t('显示精度下相同','same at displayed precision')})[k]
   return `<div class="yc-rates"><h3>${t('三次配对 · 点击行切换方案','Three paired runs · select a row')}</h3>
   <div class="yc-thead"><span>${t('接入比例','Capture')}</span><span>${t('峰值','Peak')} L/s</span><span>${t('总量','Volume')} m³</span><span>${t('花园表面出水','Surface outflow')} m³</span></div>
   ${views.map(({key:k,result:r})=>`<button class="yc-tr" data-y="select" data-uid="${k}" aria-pressed="${k===key}"><b>${r.capture}%</b><span>${n(r.design.peak_lps,3)}</span><span>${n(r.design.volume_m3,4)}</span><span>${n(r.design.lid.surface_m3,4)}</span></button>`).join('')}
   <section class="yc-question"><b>${choice?(choice===trend?t('和你的预测一致','Your prediction matched'):t('结果与你的预测不同','Compare with your prediction')):t('从 50% 到 100%','From 50% to 100%')}</b>
   <p>${t(`接入比例从一半增到全部时，排口峰值${direction(trend)}，本场总排量${direction(vol)}。`,`With full capture instead of half, peak flow is ${direction(trend)} and total outfall volume is ${direction(vol)}.`)}
   ${b.lid.surface_m3>0?t(`接入 100% 时，花园在模拟期内有 ${n(b.lid.surface_m3,4)} m³ 表面出水。还要看进水集中程度和可用空间。`,`At 100% capture, garden surface outflow was ${n(b.lid.surface_m3,4)} m³ over the run. Check storage and inflow concentration.`):t('接入 100% 时本场花园表面没有出水，更大暴雨仍需复核。','No garden surface outflow with 100% capture in this storm. Check larger storms separately.')}</p></section>
   <small>${t('每档用相同的原始院子重算现状。当前选中行用于出图，三档的计算输入会一同导出。','Each rate uses a fresh identical baseline. Export draws the selected row and retains inputs for all three rates.')}</small></div>`
 }
 function results(){
   const d=selected().result
   const list=[['curve','排口曲线','Hydrograph'],['water','水量去向','Water balance'],['rates','三档接入','Three rates'],['check','假设与校核','Checks']]
   const panel=tab==='curve'?hydro(d):tab==='water'?budget(d):tab==='rates'?table():
   `<section class="yc-check">${assumptions()}<h3>${t('径流连续性误差','Runoff continuity error')}</h3>
   <p>${t('现状','Current')} ${n(d.current.balance_pct,3)}%　${t('设计','Design')} ${n(d.design.balance_pct,3)}%　·　SWMM 5.1.010</p>
   <p>${t(`方案末次排口流量为 ${n(d.design.last_lps,6)} L/s。排口体积与报告地表径流相差 ${n(Math.abs(d.design.integration_diff_m3),6)} m³。小误差不能证明场地参数准确。`,`Final design outflow is ${n(d.design.last_lps,6)} L/s. Difference between integrated outfall flow and reported runoff is ${n(Math.abs(d.design.integration_diff_m3),6)} m³. A small residual does not validate site assumptions.`)}</p></section>`
   return `<div class="yc-topline"><div class="yc-kicker">SWMM 5.1.010　 /　${t('同场实算','PAIRED RUN')}</div><span>${v.minutes} min　·　${v.area} m²　·　${v.capture}%</span></div>
   ${overview(d)}<nav>${list.map(([k,z,e])=>act('panel',z,e,'',`data-id="${k}" aria-pressed="${tab===k}"`)).join('')}</nav>${panel}`
 }
 function showPanel(){
   const target=get('.yc-main')
   target.innerHTML=valid()?results():welcome()
   if(valid()&&tab==='curve'){
      const d=selected().result
      time=Math.max(0,Math.min(time,Art.span(d,full)))
      Art.cursor(d,full,time,box)
   }
 }
 function note(message,warning=false){
    status=message;bad=warning
    const text=get('#ycStatus')
    text.textContent=message;text.classList.toggle('yc-alert',bad)
 }
 function draw(){
    box.innerHTML=`<header><div><b>${t('院子实算','Courtyard lab')}</b><span>500 m²　 /　${t('独立练习','Training model')}</span></div>
    <div>${act('lang','English','中文')}${act('help','手册 F1','Guide F1')}${act('exit','回到学习中心','Back to lessons','yc-quit')}</div></header>
    <div class="yc-shell"><aside>${sidebar()}</aside><main class="yc-main"></main></div>
    <footer><span id="ycStatus" role="status"></span>
    ${exported?act('show','查看目录','Show folder'):''}
    ${act('model','读回改图','Read an edit')}
    ${act('preview','预览 A3','Preview A3','',valid()?'':'disabled')}
    ${act('export','导出作业','Export','yc-go',valid()?'':'disabled')}</footer>`
    note(status||t('当前工程保持原样。拖动花园只改变图纸位置。','Your project is unchanged. Moving the garden only changes the drawing.'),bad)
    showPanel()
 }
 function panel(title,html,cls=''){
    const pop=document.createElement('dialog')
    pop.className='yc-pop '+cls
    pop.innerHTML=`<header><strong>${title}</strong>${act('back','返回','Back')}</header><div class="yc-popupBody">${html}</div>`
    const cleanup=()=>{pop.close();pop.remove()}
    pop.oncancel=e=>{e.preventDefault();cleanup()}
    box.appendChild(pop);pop.showModal()
    return pop
 }
 function exportDialog(){
   const both=tools.blender&&tools.skp,available=both?'Blender + SketchUp':tools.blender?'Blender':tools.skp?'SketchUp':''
   const pop=panel(t('保存这一次练习','Save this exercise'),`<h3>${v.minutes} min　·　${v.area} m²　·　${v.capture}%</h3>
   <p>${t('选择文件夹后，会在里面新建独立目录。','Choose a parent folder to create a new directory.')}</p>
   <p>${t('包含图解练习单、现状与设计 INP、RPT、OUT、逐时刻 CSV 和位置记录。','Includes the walkthrough, current and design INP, RPT, OUT, sampled CSV and location data.')}
   ${views.length>1?t('另附三档对照表和所有实算记录。','All three rates and the comparison table are included.') :''}</p>
   <p>${t('另有 Photoshop 回传底图 Yard-Edit.psd，保留底图和 SWMM_YARD 两个图层。','Yard-Edit.psd is for Photoshop edits. Keep both the base and SWMM_YARD layers.')}</p>
   <label><input type="checkbox" id="ycArt" checked> ${t('另存 A3 分析图','Include A3 analysis sheet')} · PDF / SVG / PNG / PSD</label>
   <label><input type="checkbox" id="ycNative" ${ready()?'':'disabled'}> ${t('同时生成三维副本','Create editable 3D copies')} ${available}</label>
   <div class="yc-note">${ready()?t('模型是概念表达。请另存副本，只移动 SWMM_YARD，或修改东西宽度为 1、2、4、6、8 m。南北保持 10 m。轮廓为方便编辑有抬高。','For editing, use a copy. Move SWMM_YARD or choose an east–west width of 1, 2, 4, 6 or 8 m. Keep the north–south length at 10 m. The overlay is raised for editing.'):t('如需原生副本，请先在场地模型页选择本机 Blender 或 SketchUp。','Locate Blender or SketchUp on the site page to enable native files.')}</div>
   ${act('commit','选择文件夹并保存','Choose folder and save','yc-go')}`)
   pop.dataset.hash=hashLayout()
 }
 function howToReturn(){
   panel(t('在设计软件里试着改一次','Edit a copy in your design app'),`<p>${t('先完成一次模拟并导出作业。打开练习目录，另存要编辑的文件，只改 SWMM_YARD。','Run a simulation and export the exercise. Open its folder, save a copy and edit only SWMM_YARD.')}</p>
     <div class="yc-how">
       <b>Photoshop　/　Yard-Edit.psd</b>
       <p>${t('保留两个图层和原画布。移动最上面的矩形，或自由变换时取消等比，将宽度设为 64、128、256、384 或 512 px，高度保持 640 px。Yard.psd 是排版图，不能读回。','Keep both layers and the original canvas. Move the top rectangle or unlink proportions in Free Transform and set width to 64, 128, 256, 384 or 512 px. Keep height at 640 px. Yard.psd is only for presentation.')}</p>
       <b>Blender　/　Yard.blend　 ·　 SketchUp　/　Yard.skp</b>
       <p>${ready()?t('在顶视图里平移花园，或只沿东西方向改宽为 1、2、4、6 或 8 m。保留南北长度 10 m、原坡面及名称。不要旋转、复制或改底图。','Move the garden in plan or change only its east–west width to 1, 2, 4, 6 or 8 m. Preserve the 10 m north–south length, slope and name. No rotation, copies or base changes.'):t('需要在场地模型工作区选择本机软件。未配置时可先用 PSD 练习。','Locate your installation in the site workspace. You can use the PSD exercise without these tools.')}</p>
     </div>
     <p>${t('只从文件读回花园的轮廓。降雨和接入比例沿用练习当前设置。','Import only the garden footprint. Keep the current rain duration and capture.')}</p>
     ${act('pick','选择副本并预览','Choose a copy and preview','yc-go')}`)
 }
 function reviewEdit(got){
   const {format,...next}=got
   const change=v.area!==next.area
   const where=site=>`${site.area} m²　 /　X ${n(site.x,3)}　Y ${n(site.y,3)} m`
   const out=panel(t('核对花园的位置','Check the garden location')+'　 /　'+({psd:'Photoshop',blend:'Blender',skp:'SketchUp'}[format]||''),`
   <div class="yc-return">${[v,next].map((item,i)=>`<div><b>${i?t('文件内','From file'):t('当前练习','Current')}</b>${Art.plan(item,en).replaceAll('ycRect','editRect'+i).replaceAll('ycTiles','editTiles'+i).replaceAll('ycReeds','editReeds'+i)}<span>${where(item)}</span></div>`).join('')}</div>
   <p>${t('保留本次设置','Keep these settings')}　30 mm　·　${v.minutes} min　·　${v.capture}%</p>
   <p>${change?t('花园面积变了。应用后会收起旧结果，请重新实算再出图。','Area changed. Apply the rectangle, then rerun before exporting.'):t('面积不变。同一汇水分区内仅改变位置不会改变排口计算。','Same area. Translation within this subcatchment does not change the flow calculation.')}</p>
   ${format==='psd'?`<p>${t('每米 64 像素，坐标可能因取整偏差最多约 8 毫米。','At 64 px/m, rounding can shift each coordinate by up to 8 mm.')}</p>`:''}
   ${act('apply','应用到独立练习','Apply to exercise','yc-go')}`,'yc-confirm')
   out.proposed=next
 }
 function updatePosition(x,y){
    const q=+f(Math.min(25-v.area/10,Math.max(5,x)),4),r=+f(Math.min(10,Math.max(0,y)),4)
    if(v.x===q&&v.y===r)return
    v.x=q;v.y=r
    book=null;exported=null
    const show=get('[data-y=show]');if(show)show.remove()
    get('#ycPlan').innerHTML=Art.plan(v,en)
    note(t('同一分区内平移，保留原排口计算。图纸将使用新位置。','Location updated. The same subcatchment flow applies. Sheets use the new placement.'))
 }
 function positionInput(){
   box.onpointerdown=e=>{
     if(busy||e.button!==0)return
     if(e.target.closest('#ycGraph')){
       const d=selected().result,r=get('#ycGraph').getScreenCTM().inverse()
       const l=Art.span(d,full)
       time=Math.round(l*Math.min(1,Math.max(0,(new DOMPoint(e.clientX,e.clientY).matrixTransform(r).x-50)/605)))
       Art.cursor(d,full,time,box);return
     }
     if(!e.target.closest('#ycRect'))return
     e.preventDefault()
     const el=get('#ycPlan')
     el.focus({preventScroll:true});el.setPointerCapture(e.pointerId)
     drag={id:e.pointerId,px:e.clientX,py:e.clientY,m:11*Math.abs(get('.yc-plan').getScreenCTM().a),x:v.x,y:v.y}
   }
   box.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId||busy)return
     updatePosition(drag.x+(e.clientX-drag.px)/drag.m,drag.y-(e.clientY-drag.py)/drag.m)
   }
   box.onpointerup=box.onpointercancel=box.onlostpointercapture=()=>{drag=null}
   box.oninput=e=>{
     if(e.target.id==='ycCursor'){
        time=+e.target.value
        Art.cursor(selected().result,full,time,box)
     }
   }
   box.onkeydown=e=>{
     if(e.key==='F1'){e.preventDefault();e.stopPropagation();if(!busy)guide();return}
     if(e.target.id!=='ycPlan'||busy)return
     const delta={ArrowRight:[1,0],ArrowLeft:[-1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key]
     if(!delta)return
     e.preventDefault()
     const m=e.shiftKey?1:.25
     updatePosition(v.x+delta[0]*m,v.y+delta[1]*m)
   }
 }
 function guide(){return api('manual',{page,learn:'yard'})}
 async function job(text,worker){
    if(busy)return
    busy=true;drag=null
    box.setAttribute('aria-busy','true');note(text)
    const held=[...box.querySelectorAll('button:not(:disabled),input:not(:disabled)')]
    held.forEach(b=>b.disabled=true)
    try{await worker()}
    catch(e){note(e.message||String(e),true)}
    finally{
      busy=false;box.removeAttribute('aria-busy')
      held.forEach(b=>{if(b.isConnected)b.disabled=false})
    }
 }
 function setPair(index){
    const r=views[index]
    key=r.key
    v={...v,minutes:r.result.minutes,area:r.result.area,capture:r.result.capture}
    time=r.result.design.peak_s/r.result.step_s
    exported=null;book=null
 }
 async function actions(e){
    const a=e.target.closest('[data-y]')
    if(!a||a.disabled||busy)return
    const p=a.dataset,op=p.y
    if(op==='exit'){close();return}
    if(op==='back'){const pop=a.closest('dialog');pop.close();pop.remove();return}
    if(op==='lang'){en=!en;status='';bad=false;draw();return}
    if(op==='origin'){updatePosition(6,2);return}
    if(op==='help'){await guide();return}
    if(op==='show'){await api('yard',{op:'reveal'});return}
    if(op==='param'){
       if(v[p.param]===+p.num)return
       v[p.param]=+p.num
       const old=v.x
       v.x=Math.min(v.x,25-v.area/10)
       exported=null;choice='';status='';bad=false
       if(v.x!==old)status=t('增宽后会越界，花园已靠东边界放置。','The wider garden now meets the east boundary.')
       if(p.param==='capture'&&views.length===3){
         const i=views.findIndex(o=>['capture','area','minutes'].every(k=>o.result[k]===v[k]))
         if(i>=0){setPair(i);tab='rates'}
       }
       draw();return
    }
    if(op==='predict'){choice=p.pick;showPanel();return}
    if(op==='extent'){full=!full;showPanel();return}
    if(op==='panel'){tab=p.id;showPanel();return}
    if(op==='select'){setPair(views.findIndex(o=>o.key===p.uid));status='';bad=false;draw();return}
    const proof={...v,key,en}
    if(op==='run'||op==='sweep'){
       const multi=op==='sweep'
       await job(t('正在分别求解现状和设计…','Simulating each current and design pair…'),async()=>{
          const out=await api('yard',{op:multi?'compare':'solve',...v})
          views=multi?out:[out]
          const saved=views.findIndex(o=>o.result.capture===v.capture)
          setPair(saved>=0?saved:1)
          tab=multi?'rates':'curve';full=false
          status=multi&&saved<0?t('三档已完成。已选择 50% 作为对照行。','Three pairs complete. Showing the 50% row.'):t('每次配对均使用相同的雨。结果仅供理解模型。','Each pair uses one storm. This model is for learning.')
          bad=false;draw()
       });return
    }
    if(op==='export'){if(valid())exportDialog();return}
    if(op==='commit'){
       const pop=a.closest('dialog'),art=get('#ycArt').checked,native=get('#ycNative').checked
       const same=pop.dataset.hash===hashLayout()
       pop.close();pop.remove()
       if(!same||!valid()){note(t('条件变化，请重新保存。','Settings changed. Save again.'),true);return}
       await job(t('正在保存独立练习副本…','Saving an independent exercise…'),async()=>{
          const r=await api('yard',{op:'save',...proof,art,native})
          if(!r){note(t('未选择目录。','No folder selected.'));return}
          exported=r;status=t('已保存 ','Saved ')+r.name+' · '+r.files+t(' 个文件',' files');bad=false;draw()
       });return
    }
    if(op==='preview'&&valid()){
       await job(t('正在绘制本场 A3…','Drawing A3 sheet…'),async()=>{
          if(book?.hash!==hashLayout())book={hash:hashLayout(),src:await api('yard',{op:'preview',...proof})}
          const pop=panel(t('本次练习 · A3','Courtyard study · A3'),`<img src="${book.src}" alt="${t('院子改造分析图','Courtyard analysis')}">`,'yc-sheet')
          const img=pop.querySelector('img')
          img.onclick=()=>img.classList.toggle('large')
          note(t('单击图纸切换放大与适应窗口。','Click to toggle zoom.'))
       });return
    }
    if(op==='model'){howToReturn();return}
    if(op==='apply'){
       const pop=a.closest('.yc-confirm')
       if(!pop?.proposed)return
       const changed=v.area!==pop.proposed.area
       v=pop.proposed;pop.close();pop.remove();book=null;exported=null;choice=''
       if(changed)key=''
       status=valid()?t('面积不变，已更新位置，原计算仍适用。','Same area. New location with the same simulation.'):
         changed?t('宽度已改，请按新面积重新实算。','Width changed. Rerun for this area.'):
                 t('轮廓已读回，请先实算。','Footprint imported. Run the exercise next.')
       bad=false;draw();return
    }
    if(op==='pick'){
       const pop=a.closest('.yc-pop');pop.close();pop.remove()
       await job(t('读取 SWMM_YARD 矩形…','Reading the SWMM_YARD rectangle…'),async()=>{
          const got=await api('yard',{op:'read',...proof})
          if(!got){note(t('未选择文件。','No file selected.'));return}
          note(t('仅预览，尚未更改练习。','Preview only. No changes applied.'))
          reviewEdit(got)
       })
    }
 }
 function close(){
    if(busy||!box)return
    const old=box
    old.close();old.remove()
    box=null;drag=null
 }
 async function open(english=false){
    if(box?.open)return
    en=english
    status='';bad=false
    tools=await api('yard',{op:'tools'})
    if(box?.open||!document.querySelector('#flLearn[open]'))return
    box=document.createElement('dialog');box.id='yard66'
    box.setAttribute('aria-label',t('院子实算','Courtyard lab'))
    document.body.appendChild(box);box.showModal()
    box.onclick=e=>actions(e).catch(error=>{if(box)note(error.message||String(error),true)})
    box.oncancel=e=>{e.preventDefault();close()}
    positionInput()
    draw()
    get('[data-y="run"]').focus({preventScroll:true})
 }
 return {open,guide,pending(){if(box&&busy)note(t('练习仍在计算、读取或写入文件，结束后可退出。','Wait for the exercise to finish before closing.'),true)}}
})()
