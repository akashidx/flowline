'use strict'
window.IntakeStudio=(()=>{
 const num=(x,d=3)=>Number.isFinite(x)?x.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}):'—'
 const delta=(x,d=3)=>x&&Math.abs(x)<.5*10**-d?x.toPrecision(2):num(x,d)
 function open(c,t,send,cancel,trigger){
   const info=c.info,avg=info.original_pct*.5
   let busy=false,finished=false,rows,trial,mode='site',line,valid=false,interrupted=false,unit='pct',value=avg
   let done,rim=null
   const wait=new Promise(ok=>done=ok)
   const dlg=document.createElement('dialog')
   dlg.id='intake68'
   const q=id=>dlg.querySelector('#ia'+id),btn=a=>dlg.querySelector('[data-intake="'+a+'"]')
   const act=(a,label,cls='',attrs='')=>`<button type="button" data-intake="${a}" class="${cls}" ${attrs}>${label}</button>`
   const call=(action,data={})=>send({action,study:c.study,stamp:c.stamp,...data})
   const show=(id,txt)=>{q(id).textContent=txt}
   const note=(txt,bad=false)=>{show('Msg',txt);q('Msg').classList.toggle('ia-fail',bad)}
   const heading=t('花园接水试算','Rain garden inflow')
   const focal=esc(c.zone)+' · '+t('第 ','Part ')+c.part+t(' 块','')+'　'+num(c.area,2)+' m²'
   dlg.setAttribute('aria-label',heading)
   dlg.innerHTML=`<header><div><b>${heading}</b><span>${focal}</span></div><div>${act('help',t('手册 F1','Guide F1'))}${act('how',t('怎么判断','How to read'))}${act('close',t('返回平面','Back to plan'),'ia-ghost')}</div></header>
   <div id="iaBody"><section class="ia-land">
    <div class="ia-head"><b>01　${t('从哪里接水','Where might water enter?')}</b><div>${c.relief?act('contour',t('等高线','Contours'),'ia-selected','aria-pressed="true"'):''}${act('less','−','',`aria-label="${t('缩小','Zoom out')}"`)}${act('more','+','',`aria-label="${t('放大','Zoom in')}"`)}${act('fit',t('本区','Fit parcel'))}</div></div>
    <div id="iaMap" class="${c.terrain?'ia-click':''}"></div>
    <div class="ia-legend"><i></i>${t('当前花园','Garden')}<i></i>${t('其他分块','Other parts')}<i></i>${t('禁改范围','Exclusion')}　${t('拖底图平移 · 滚轮缩放','Drag to pan · scroll to zoom')}</div>
    ${c.terrain?`<div class="ia-pos"><label>X · m<input id="iaX" type="number" step="any"></label><label>Y · m<input id="iaY" type="number" step="any"></label>${act('mark',t('查剖线','Check line'))}${act('clear',t('清除','Clear'))}${act('rim',t('看周界','Rim'),'','hidden')}</div>`:''}
    <div id="iaLine"></div>${c.edgeIssue?'<p class="ia-issue">'+esc(c.edgeIssue)+'</p>':''}
   </section><section class="ia-model">
    <div class="ia-head"><b>02　${t('接入多少硬地径流','How much runoff to route?')}</b><span>${esc(c.zone)} · ${info.units} ${t('个单元','units')}</span></div>
    <p class="ia-light">${t('本区花园合计','All gardens here')} <b>${num(info.garden_m2,2)} m²</b>　${t('剩余硬地','Other impervious area')} <b>${num(info.impervious_m2,2)} m²</b></p>
    <div class="ia-fields">
     <label>${t('接入比例','Routed share')} · %<input id="iaRate" type="number" min="0" step="any"></label>
     <label>${t('折算硬地','Equivalent area')} · m²<input id="iaArea" type="number" min="0" step="any"></label>
     ${act('half',t('取一半','Half'))}${act('run',t('试算 5–6 档','Run 5–6 cases'),'ia-primary')}
    </div>
    <div class="ia-slider"><span>0%</span><input type="range" id="iaRange" min="0.1" max="99.9" step=".1" value="50" aria-label="${t('原方案接入量的百分比','Percent of original connection')}"><span>${t('原案','Original')} ${num(info.original_pct)}%</span></div>
    <div id="iaExplain"></div>
    <div id="iaCompare"></div>
   </section></div>
   <footer><div id="iaMsg" role="status"></div>${act('cancel',t('停止试算','Stop run'),'','hidden')+act('folder',t('打开目录','Folder'),'','hidden')+act('preview',t('预览 A3','Preview A3'),'','disabled')+act('relief',t('地形图 A3','Terrain A3'),'','hidden')+act('save',t('另存试算…','Save study…'),'','disabled')+act('adopt',t('采用此档…','Use case…'),'ia-primary','disabled')}</footer>`
   document.body.appendChild(dlg)
   dlg.showModal()
   const map=IntakeView.site(q('Map'),c,{busy:()=>busy,mark},t)
   function sync(){
      q('Body').inert=busy
      dlg.setAttribute('aria-busy',String(busy))
      for(const node of dlg.querySelectorAll(':scope>header button,:scope>footer button'))node.disabled=busy&&node.dataset.intake!=='cancel'
      btn('preview').disabled=btn('save').disabled=btn('adopt').disabled=busy||!rows
      btn('run').disabled=busy||!valid
      if(c.terrain){
         btn('clear').disabled=!line
         btn('rim').hidden=!rim
      }
      btn('relief').hidden=!(line&&c.relief)
      btn('relief').disabled=busy||!rows
   }
   async function job(status,fn,running=false){
      if(busy||finished)return
      busy=true;interrupted=false;btn('cancel').hidden=!running;sync();note(status)
      try{await fn()}
      catch(e){note(interrupted?t('试算已停止，原案保留。','Run stopped. Original kept.'):e.message||String(e),true)}
      finally{busy=false;btn('cancel').hidden=true;sync()}
   }
   function terrain(){
      if(!line){
         q('Line').innerHTML=c.terrain?
         `<div class="ia-empty"><b>${t('点分区内、花园外的地面','Pick ground inside the parcel, outside the garden')}</b><p>${t('在图上点一个可能来水的位置，或输入 X、Y 查剖线。A 是你的点，B 是花园的最近边缘。','Click a potential source, or enter X and Y. The section runs from your point A to the nearest garden edge B.')}</p><p>${t('检查有没有上坡段。地表坡度不能证明雨水会沿线流入。','Check for rises. Slope alone cannot confirm a drainage path.')}</p></div>`:
         `<div class="ia-empty"><b>${t('只有平面，暂时无法看高差','No verified ground surface')}</b><p>${t('本次仍能按接入假设试算。需要剖面时，使用包含高程的场地或先从比选页导出同源的三维落位。','You can still test inflow assumptions. For a profile, start with terrain or export a matching 3D placement from the shortlist.')}</p><p>${t('硬地位置、路缘开口和水流去向需要另核。','Verify paving, kerb openings and drainage on site.')}</p></div>`
         return
      }
      const p=line.points[0],r=line.points.at(-1),bad=line.kind==='uphill'
      q('X').value=+p[2].toFixed(6);q('Y').value=+p[3].toFixed(6)
      q('Line').innerHTML=`<div class="ia-head"><b class="${bad?'ia-brown':''}">${bad?t('有回升段','Local rise'):line.kind==='flat'?t('地面近乎平坦','Nearly flat'):t('沿线未见回升','No rise along line')}</b>
        <span>A ${num(p[1])} m　→　B ${num(r[1])} m</span></div>
        ${IntakeView.profile(line,t)}
        <div class="ia-stats"><div>${t('净落差 A − B','Net drop A − B')}<b>${delta(line.fall_m)} m</b></div><div>${t('沿途最大回升','Largest rise')}<b>${delta(line.rise_m)} m</b></div><div>${t('平均坡度','Mean grade')}<b>${delta(line.grade_pct,2)}%</b></div></div>
        <p class="ia-footnote ${line.excluded||bad?'ia-brown':''}">${line.excluded?t('穿过禁改区，请查替代路径。','Crosses an exclusion. Check another path. '):''}${bad&&line.rise_m<.001?t('计算回升不足 1 毫米，请核对实测精度。','Computed rise under 1 mm. Check survey accuracy.'):bad?t('橙色区间内有上坡，先查标高和开口。','Check inlet levels along the highlighted rise.'):t('只是原地面直线剖面。需另核硬地、入口和溢流去向。','Ground profile only. Verify paving, inlets and overflow route.')}</p>`
   }
   async function mark(p){
      if(!c.terrain||busy)return
      await job(t('沿三角网取剖面…','Tracing the ground…'),async()=>{
        try{
          const out=await call('point',{point:p})
          c.stamp=out.stamp;line=out.line;rim=out.rim;map.set(line);terrain()
          if(!line){q('X').value='';q('Y').value=''}
          btn('folder').hidden=true
          if(rows)render()
          else note(t('剖面只用于核对地面，右侧接入参数未变。','Ground check only. The routing share stays unchanged.'))
        }catch(err){
           terrain()
           throw Error(t('未更新剖线。','Section unchanged. ')+err.message)
        }
      })
   }
   function controls(next,focus=''){
     value=next;rows=null;trial=null
     const full=info.original_pct
     valid=Number.isFinite(next)&&next>0&&next<full
     if(focus!=='rate')q('Rate').value=Number.isFinite(value)?+value.toPrecision(8):''
     if(focus!=='area')q('Area').value=Number.isFinite(value)?+(value*info.impervious_m2/100).toPrecision(8):''
     if(focus!=='slider')q('Range').value=valid?100*value/full:value>=full?99.9:.1
     btn('folder').hidden=true
     q('Explain').className=valid?'':'ia-brown'
     show('Explain',valid?t('按本区花园以外的硬地折算。0%、原案和中间三档一起算。','Based on non-garden impervious area. Includes both endpoints and three intermediate settings.'):t('请填大于零且小于原案的值，两个端点会自动计算。','Enter a positive value below the original. Both endpoints are included.'))
     note(t('仅复算原降雨。试算结果独立保存，原选案不变。','Original rainfall only. This study leaves the shortlist unchanged.'))
     q('Compare').innerHTML=`<div class="ia-empty"><b>${t('如果只接到一半，会怎样？','What if only half can reach the garden?')}</b>
      <p>${t('选「取一半」，再点「试算」。0% 时花园仍接收直接落下的雨。每一档都用同一场雨单独运行 SWMM。','Choose Half and run the cases. At zero the garden still receives direct rain. Each case is a separate SWMM run with the same rainfall.')}</p>
      <p>${t('先看花园接到多少、从表面流出多少，再看全场峰值。若有回升段，不要直接按整片硬地接入。','Read garden inflow and surface outflow, then the site peak. A rise along the section calls for a closer look at the connection.')}</p></div>
      <div class="ia-callout">${t('接入比例作用于本区全部花园。选点、移位或画一条线均不会自动决定接入量。','The share applies to all garden units in this parcel. A point, footprint move or transect does not set it automatically.')}</div>`
     sync()
   }
   function render(){
      const r=rows[trial],site=mode==='site',check=mode==='checks'
      const humid=rows.some(v=>v.unconverged_pct>0),worse=rows.filter(v=>v.worse)
      const title=site?t('全场保存峰值 · L/s','Site peak at saved times · L/s'):t('本区花园进水 · m³','Garden inflow · m³')
      const tabs=[['site',t('全场','Site')],['garden',t('花园','Garden')],['checks',t('核查','Checks')]]
      const current=q('Compare')
      const header=`<div class="ia-tabs"><div>${tabs.map(([k,l])=>act(k,l,k===mode?'ia-selected':'')).join('')}${act('sections',t('比选构造','Sections'),'ia-sections')}</div><span>${t('已算','Runs')} ${rows.length}　/　${t('选中','Selected')} ${num(r.pct)}%</span></div>`
      const labels=check?[t('未收敛 %','Unconv. %'),t('溢流节点','Flooded'),t('径流误差 %','Runoff err. %'),t('花园误差 %','RG err. %')]:site?
        [t('硬地 m²','Area m²'),t('峰值 L/s','Peak L/s'),t('径流 m³','Runoff m³'),t('溢流 m³','Flood m³')]:
        [t('进水 m³','In m³'),t('表出 m³','Out m³'),t('末存 m³','Final m³'),t('底渗 m³','Seep m³')]
      const format=v=>check?[num(v.unconverged_pct,2),num(v.flooded,0),num(v.continuity_pct),num(v.error_pct,2)]:site?
        [num(v.equivalent_m2,1),num(v.peak_lps),num(v.runoff_m3,2),num(v.flood_m3,2)]:
        [num(v.inflow_m3),num(v.surface_m3),num(v.storage_m3),num(v.infil_m3)]
      const cells=arr=>arr.map(l=>`<span>${esc(String(l))}</span>`).join('')
      const table=`<div class="ia-table"><div>${cells([t('接入','Routed'),...labels])}</div>${rows.map((v,j)=>{
          const label=j===rows.length-1?t('原','Ref'):j===0?t('直','Rain'):v.worse?'!':''
          return act('pick',cells([num(v.pct)+'% '+label,...format(v)]),j===trial?'ia-picked':v.worse?'ia-unsafe':'',`data-index="${j}" aria-pressed="${j===trial}" ${!j||j===rows.length-1?'disabled':''}`)
      }).join('')}</div>`
      const data=check?'':`<div class="ia-graphCap">${title}<span>${t('实算点 · 仅对照本场','Sampled cases · one storm')}</span></div>${IntakeView.curve(rows,trial,mode,t)}`
      const original=rows.at(-1),delta=r.peak_lps-original.peak_lps
      const low=Math.min(...rows.map(v=>v.peak_lps))
      let summary=site?`<b>${t('相对原案峰值','Peak vs original')}　${delta>0?'+':''}${num(delta)} L/s</b>　${t('受试档位的最低读数','Lowest value tested')} ${num(low)} L/s`:
        `<b>${t('进水含直雨。末存包含初存。','Inflow includes rain. End storage includes initial water.')}</b>　${t('本档初存','Initial')} ${num(r.initial_m3)} m³ · ${t('蒸发','Evap.')} ${num(r.evap_m3)} m³`
      if(check){
         const notes=[...new Set(r.notes.concat(r.risk_notes).map(x=>t(x.zh,x.en)))]
         if(r.warnings.length)notes.push(t('引擎提示编号 ','Engine warning codes ')+r.warnings.join(', '))
         if(r.issues.length)notes.push(t('报告复核项 ','Check report ')+r.issues.join(', '))
         summary=`<b>${t('本档','Selection')}　${num(r.pct)}%　${t('全程雨深','Rain')} ${num(r.rain_mm)} mm</b><p>${notes.map(s=>esc(s)).join('　')||t('未触发本次报告提示。','No report warnings flagged.')}</p>
         <p>${t('径流体积按报告读取，最小报告档距约 ','Runoff volume report increment ≈ ')}${num(c.resolution,3)} m³。${t('相近档位不宜折算精确改善率。溢流节点以全程报告为准。','Avoid precise percentages for close volumes. Node counts use the full report.')}</p>`
      }
      let flag=[]
      if(humid)flag.push(t('有未收敛步，打开「核查」。','Unconverged steps. Open Checks.'))
      if(!r.routing)flag.push(t('未启用管网，溢流未评估。','No routing. Flooding not assessed.'))
      else if(worse.length)flag.push(t('有档位溢流加重，须核对各节点。','Flooding worsens in some cases. Check nodes.'))
      else if(rows.some(r=>r.flooded>0))flag.push(t('报告中存在溢流节点。','Flooded nodes reported.'))
      current.innerHTML=header+data+table+`<div class="ia-callout">${summary}</div>
      <p class="ia-footnote">${site?t('径流为报告全时段量。溢流按保存时刻积分，可能漏掉短时溢流。','Runoff is the full report volume. Flooding integrates saved samples and can miss events.'):check?t('未收敛为动态波未收敛步占比。横线表示未报告或未启用。','Unconv. shows the share of unconverged steps. Dashes indicate unavailable values.'):t('表出为表面出水，底渗为底部下渗。进入土层的水可以计入末存。','Out is surface flow. Seep is loss at the bottom. Water in soil can contribute to final storage.')}</p>`
      if(flag.length)note(flag.join(' '),humid||!!worse.length||rows.some(v=>v.flooded>0))
      else note(t('点选中间任一档出图。只针对当前降雨，仍需复核现场和管网。','Pick an interior row for the sheet. Check site and network separately.'))
   }
   function pop(title,body,full=false){
      const sub=document.createElement('dialog')
      sub.className='ia-sheet'+(full?' ia-full':'')
      sub.innerHTML=`<header><b>${title}</b>${act('back',t('返回','Back'))}</header><section>${body}</section>`
      sub.oncancel=e=>{e.preventDefault();e.stopPropagation();sub.close();sub.remove()}
      dlg.appendChild(sub);sub.showModal();return sub
   }
   const help=()=>api('manual',{page,learn:dlg.querySelector('.rg-detail[open],.rg-relief[open]')?'relief':'intake'})
   function guide(){
      pop(t('区分三件事','Three separate checks'),`<h3>01　${t('水能到吗？','Can water reach the garden?')}</h3>
       <p>${t('点本区花园外的地面。图上画的是从点 A 到最近边缘 B 的直线。若中间要爬坡，先核标高。即使全线向下，也要查附近更低的路径、挡墙、路缘开口、入口堵塞和安全溢流去向。','Pick ground outside the garden in this parcel. The line connects point A to nearest edge B. Check any rise. Even on a falling line, inspect alternative low routes, walls, kerb cuts, obstructions and the overflow route.')}</p>
       <h3>02　${t('接到多少？','What share arrives?')}</h3>
       <p>${t('模型用 FromImp 表示区内非设施硬地产生的径流有多大比例接入花园。用剩余硬地面积乘这个比例，得到折算面积。每档只改这一格，降雨和其他参数不变。图上的线不会把某片铺装接入模型。','FromImp is the fraction of runoff routed from non-LID impervious surfaces. Multiply their area by this share for equivalent area. Rain and all other inputs stay fixed. Drawing a line does not connect a paved area.')}</p>
       <h3>03　${t('试算改变了什么？','What changed?')}</h3>
       <p>${t('从仅直雨到原案，先计算 0、¼、½、¾、原值五档。如另输比例，再算一档。点中间一行对照原案。峰值来自全场地表径流保存时刻，接入多未必削峰多。重点井、不同雨型和更细步长还需另做复核。','The five cases span zero, a quarter, half, three quarters and the original share. A custom share adds one case. Pick an interior row. More inflow may not reduce the saved site runoff peak. Review critical nodes, other storms and finer time steps separately.')}</p>
       <p class="ia-callout">${t('按接入假设复算仅适用于自动生成的 FL_RG。不会推断真实汇水范围、积水深度或工程安全。','This study covers generated FL_RG units. It does not infer contributing boundaries, inundation depth or safety.')}</p>`)
   }
   async function close(chosen=null){
      if(busy||finished)return
      finished=true
      try{await call('close')}catch(e){}
      dlg.close();dlg.remove();done(chosen)
   }
   async function action(e){
      const b=e.target.closest('[data-intake]')
      if(!b||b.disabled||finished)return
      const op=b.dataset.intake
      if(op==='cancel'&&busy){b.disabled=true;interrupted=true;await cancel();return}
      if(busy)return
      if(op==='close')return close()
      if(op==='how')return guide()
      if(op==='help')return help()
      if(op==='back'){const d=b.closest('dialog');d.close();d.remove();return}
      if(op==='less'||op==='more')return map.zoom(op==='less'?.75:1.35)
      if(op==='fit')return map.reset()
      if(op==='contour'){
         const enabled=map.relief()
         b.classList.toggle('ia-selected',enabled)
         b.setAttribute('aria-pressed',String(enabled))
         return
      }
      if(op==='rim'&&rim)return RimView.show(pop,t,c,rim,line)
      if(op==='groundGuide')return api('manual',{page,learn:'relief'})
      if(op==='half')return controls(avg)
      if(op==='mark'){
        const p=[q('X').valueAsNumber,q('Y').valueAsNumber]
        if(!p.every(Number.isFinite))return note(t('填好 X、Y 或点地面。','Enter X and Y or click on the ground.'),true)
        return mark(p)
      }
      if(op==='clear')return mark(null)
      if(op==='folder')return send('reveal')
      if(op==='run'&&valid){
         rows=null;trial=null;btn('folder').hidden=true
         q('Compare').innerHTML=`<p class="ia-callout">${t('逐档运行 SWMM，核对原案与花园水量…','Running SWMM for each setting and checking the reported balances…')}</p>`
         await job(t('正在试算，请保留此窗口…','Keep this study open…'),async()=>{
            const res=await call('run',{pct:value})
            c.stamp=res.stamp;rows=res.rows;trial=res.trial
            render()
         },true)
         if(!rows)q('Compare').innerHTML=`<p class="ia-callout">${t('本次没有完整的对照结果。请查看下方信息。','No complete comparison is available. See the message below.')}</p>`
         return
      }
      if(!rows)return
      if(['site','garden','checks'].includes(op)){mode=op;render();btn(op).focus({preventScroll:true});return}
      if(op==='pick'){
         trial=+b.dataset.index
         value=rows[trial].pct
         q('Rate').value=+value.toPrecision(8);q('Area').value=+rows[trial].equivalent_m2.toPrecision(8)
         q('Range').value=100*value/info.original_pct
         btn('folder').hidden=true;render()
         dlg.querySelector('[data-index="'+trial+'"]').focus({preventScroll:true})
         return
      }
      if(op==='sections'){
         let chosen
         await job(t('正在读取花园构造…','Reading the garden section…'),async()=>{
            const begin=await call('sectionStart',{pick:trial})
            chosen=await SectionLab.open(t,begin,(action,data)=>call(action,{pick:trial,session:begin.session,...data}),cancel,c.formats,()=>send('reveal'))
            btn('folder').hidden=true
            if(!chosen){render();btn('sections').focus({preventScroll:true})}
         })
         if(chosen)await close(chosen)
         return
      }
      if(op==='adopt'){
        let chosen
        await job(t('核对所选输入…','Checking the selected model…'),async()=>{
           chosen=await call('select',{pick:trial})
        })
        if(chosen)await close(chosen)
        return
      }
      if(op==='preview'||op==='relief')return job(t('绘制 A3…','Drawing A3…'),async()=>{
          const ground=op==='relief'
          const img=await call(ground?'relief':'sheet',{pick:trial})
          const name=ground?t('花园边的地形与来水 · A3','Ground and runoff · A3'):t('接水试算 · A3','Inflow study · A3')
          const sub=pop(name,`<img alt="${name}" src="${img}">`,true)
          if(ground){
             sub.classList.add('rg-relief')
             sub.querySelector('header button').insertAdjacentHTML('beforebegin',act('groundGuide',t('读图 F1','Guide F1'),'rg-link'))
          }
          const im=sub.querySelector('img')
          im.onclick=()=>im.classList.toggle('ia-zoom')
          note(t('点图可放大或缩回。','Click the sheet to zoom.'))
      })
      if(op==='save'){
          const r=rows[trial]
          const modelBox=c.formats?.length?`<div class="ia-pack">
          <span>${t('另加可编辑的地形副本','Optional terrain models')}</span>
          ${c.formats.map(k=>`<label class="ia-check"><input type="checkbox" data-format="${k}">${k==='blend'?'Blender':'SketchUp'}</label>`).join('')}</div>`:''
          const panel=pop(t('另存接水试算','Save an inflow study'),`<h3>${esc(c.zone)}　${num(r.pct,5)}%　·　${num(r.equivalent_m2,2)} m²</h3>
          <p>${t('将选中档另存为 Trial.inp，随附全部档位 INP、读数表、平面轮廓和 A3 核对图。绘制过剖线时另附地形采样。','Save this row as Trial.inp, plus all tested models, tables, plans and A3 sheet. Ground samples are included if a section was drawn.')}</p>
          <p>${t('本次只有原降雨。试算未重做多场雨、最低目标或代表方案筛选。可从项目中打开新文件继续编辑和模拟。','Only the original rainfall is used. Multi-storm tests, targets and ranking have not been rerun. Open the new file to edit or run it.')}</p>
          <p class="ia-callout">${t('不会覆盖原案，也不会更新任何三维模型的接水方式。请另核现场条件、未收敛步和节点溢流。','The shortlist and 3D models stay unchanged. Check the site, convergence and node flooding.')}</p>
          ${line&&c.relief?`<label class="ia-check"><input id="iaBundle" type="checkbox" checked>${t('附地形图、CAD 和地面读数','Include terrain sheet, CAD and ground data')}</label>${modelBox}`:''}
          ${act('confirm',t('选目录并另存','Choose folder and save'),'ia-primary') }`)
          const bundle=panel.querySelector('#iaBundle')
          if(bundle)bundle.onchange=()=>{for(const k of panel.querySelectorAll('[data-format]')){
            k.disabled=!bundle.checked
            if(k.disabled)k.checked=false
          }}
          return
      }
      if(op==='confirm'){
          const d=b.closest('dialog'),relief=!!d.querySelector('#iaBundle')?.checked
          const formats=Object.fromEntries([...d.querySelectorAll('[data-format]:checked')].map(k=>[k.dataset.format,true]))
          d.close();d.remove()
          await job(t('正在核对原件、编制图纸…','Verifying sources and preparing files…'),async()=>{
             const out=await call('save',{pick:trial,relief,...formats})
             if(!out)return note(t('已取消。','Cancelled.'))
             note(out.folder+' · '+out.count+t(' 个文件 · Trial.inp',' files · Trial.inp'))
             btn('folder').hidden=false
          })
      }
   }
   q('Range').oninput=e=>controls(e.target.valueAsNumber*info.original_pct/100,'slider')
   q('Rate').oninput=e=>controls(e.target.valueAsNumber,'rate')
   q('Area').oninput=e=>controls(e.target.valueAsNumber*100/info.impervious_m2,'area')
   dlg.onclick=e=>action(e).catch(x=>note(x.message||String(x),true))
   dlg.oncancel=e=>{e.preventDefault();close()}
   dlg.onkeydown=e=>{
      e.stopPropagation()
      if(e.key==='F1'){e.preventDefault();help().catch(x=>note(x.message,true))}
   }
   terrain();controls(avg)
   return wait
 }
 return {open}
})()
