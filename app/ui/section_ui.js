'use strict'
window.SectionLab=(()=>{
 const n=(v,d=3)=>Number.isFinite(v)&&v!==0&&Math.abs(v)<.5*10**-d?v.toPrecision(3):Number.isFinite(v)?v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}):'—'
 const mm=v=>n(v,Number.isInteger(v)?0:3)
 const number=i=>String(i+1).padStart(2,'0')
 const button=(a,name,attrs='')=>`<button type="button" data-sc="${a}" ${attrs}>${name}</button>`
 const plans=['surface_m3','peak_lps','retained_m3','runoff_m3']
 function open(t,start,send,cancel,formats=[],reveal){
   const lesson=!send,c=start.info,ref=start.ref
   let busy=false,dirty=false,changed=false,stopped=false,selected=2,other=0,slot=0,cursor=2,field=0,rev,rows,rank
   let done
   const waiting=new Promise(ok=>done=ok)
   const root=document.createElement('dialog')
   root.id='section70'
   const q=s=>root.querySelector(s),all=s=>root.querySelectorAll(s),btn=a=>q('[data-sc="'+a+'"]')
   const txt=(el,str)=>{q(el).textContent=str}
   const msg=(s,fail=false)=>{txt('#scMsg',s);q('#scMsg').classList.toggle('sc-bad',fail)}
   const name=t('雨水花园 · 构造比选','Rain garden · Section study')
   root.setAttribute('aria-label',name)
   const volumeDigits=start.resolution>=1&&Number.isInteger(start.resolution)?0:3
   const labels=[t('花园表出','Surface out'),t('全场峰值','Site peak'),t('净增储水','Storage gain'),t('全场径流','Site volume')]
   const metrics=[t('表出少','Least out'),t('峰值低','Low peak'),t('总高小','Shallow')]
   const key=(a,b)=>`<label><span>${a}</span><input type="number" min="0" step="any" ${b}></label>`
   const group=(id,label)=>`<div class="sc-bound"><b>${label} · mm</b><div>${start.grid[id].map((v,i)=>key([t('较小','Low'),t('基准','Base'),t('较大','High')][i],'value="'+v+'" '+(i===1?'readonly':'data-bound'))).join('')}</div></div>`
   const lessons=`<div class="sc-rule"><strong>${t('练习 · 把土层加厚','Exercise · Deeper soil')}</strong>
    <p>${t('固定表层 150 mm，依次点中间一列的 02、05、08。对照右侧初存、末存和两者之差。','Keep surface storage at 150 mm. Pick 02, 05 and 08 in the middle column. Compare the two storage readings and their difference.')}</p>
    <b>${t('土层厚了，这场雨净增的储水量也变多了吗？','Does deeper soil increase the net storage gain here?')}</b>
    <div class="sc-buttons">${[t('增加','Yes'),t('一样','Same'),t('减少','Less')].map((s,k)=>button('answer',s,'data-v="'+k+'"')).join('')}</div>
    <p role="status" id="scAnswer"></p></div>`
   root.innerHTML=`<header><div><b>${lesson?t('练习 · 溪畔社区','Example · Brookside'):name}</b>
    <span>${esc(c.zone)}　·　${n(c.garden_m2,2)} m²　/　${c.unit_count} ${t('个单元','units')}　·　${t('接入','Share')} ${n(c.original_pct,5)}%　·　${n(ref.rain_mm)} mm</span></div>
    <div>${button('guide',t('读图 F1','Guide F1'))}${button('close',lesson?t('回到课堂','Back to lesson'):t('返回试算','Back to inflow'))}</div></header>
    <main><section class="sc-settings">
    <h3>${t('01　两项构造参数','01　Two layer settings')}</h3>
    <div id="scDiagram"></div>
    ${lesson?lessons:group(0,t('表层蓄水高度','Surface storage'))+group(1,t('土层厚度','Soil depth'))+
    `<div class="sc-buttons">${button('reset',t('还原','Reset'))}${button('run',t('试算 9 种构造','Run 9 sections'),'class="sc-primary"')}</div>
    <p>${t('中列沿用已选接水档的构造。上下限只供试算，不代表推荐尺寸。','The middle values come from your inflow case. Bounds are for testing only.')}</p>
    <div class="sc-limits"><h4>${t('筛选上限 · 可留空','Limits · optional')}</h4>
    ${[labels[0]+' m³',labels[1]+' L/s',t('两层总高 mm','Combined mm')].map(s=>key(s,'data-limit placeholder="—"')).join('')}
    <div class="sc-buttons">${button('clear',t('清空','Clear'))}${button('filter',t('按上限筛选','Apply limits'))}</div></div>`}
    </section>
    <section class="sc-center">
     <h3>${t('02　同一场雨，换一组构造','02　Same storm, different layers')}</h3>
     <div class="sc-buttons sc-metrics">${labels.map((s,i)=>button('metric',s,'data-v="'+i+'"')).join('')}</div>
     <div id="scCells"></div>
     <div id="scLegend"></div>
     <div id="scPicks"></div>
    </section>
    <section class="sc-report"><h3>${t('03　从花园到全场','03　Garden and site')}</h3><div id="scRead"></div></section></main>
    <footer><div id="scMsg" role="status"></div>
    ${lesson?button('again',t('重做练习','Try again')):button('stop',t('停止试算','Stop'),'hidden')+button('folder',t('打开目录','Folder'),'hidden')+button('folio',t('综合评图','Design review'))+button('plate',t('构造图 A3','A3 sheet'))+button('save',t('另存比选…','Save study…'))+button('adopt',t('采用 A 案…','Use A…'),'class="sc-primary"')}</footer>`
   document.body.append(root);root.showModal()
   const value=a=>a.valueAsNumber
   const weights=()=>[...all('[data-bound]')].map(value)
   const limits=()=>[...all('[data-limit]')].map(a=>a.value===''&&!a.validity.badInput?null:value(a))
   const update=()=>{
      all('[data-sc=metric]').forEach(b=>b.disabled=!rows||dirty||changed)
      root.setAttribute('aria-busy',String(busy))
      q('main').inert=busy
      for(const a of all(':scope>header button,:scope>footer button'))a.disabled=busy&&a.dataset.sc!=='stop'
      if(lesson)return
      for(const b of ['folio','plate','save','adopt'])btn(b).disabled=busy||dirty||changed||!rows||(b==='adopt'&&!rank?.valid.includes(selected))
      btn('filter').disabled=busy||dirty||!rows
      btn('stop').disabled=stopped
   }
   function figure(r){
      const upper=30+50*Math.sqrt(r.height_mm/1000),lower=30+48*Math.sqrt(r.soil_mm/3000),y=90
      const h=y-upper,L=y+lower
      const foliage=[25,55,91,117].map((x,k)=>`<g transform="translate(${x} 90) scale(${.63+k*.1})">
       <path d="M0 0 Q-19 -17 -21 -45 Q-4 -34 0 0" fill="#75a076"/><path d="M0 0 Q12 -43 23 -45 Q20 -23 0 0" fill="#3a7d57"/><path d="M0 0 Q-9 -46 3 -60 Q9 -30 0 0" fill="#487e53"/></g>`).join('')
      q('#scDiagram').innerHTML=`<svg viewBox="0 0 275 185" role="img" aria-label="${t('两层示意，蓝框为蓄水高度','Concept diagram. Blue outline shows storage height')}">
      <defs><pattern id="scSoil" width="16" height="13" patternUnits="userSpaceOnUse"><path d="M1 6l4 -3m7 10l2 -3" stroke="#997043" opacity=".45"/><circle cx="10" cy="4" r="1" fill="#c4a378"/></pattern></defs>
      <rect x="12" y="90" width="124" height="${lower}" fill="#dfc7a1"/><rect x="12" y="90" width="124" height="${lower}" fill="url(#scSoil)"/>
      <rect x="12" y="${h}" width="124" height="${upper}" fill="#e0f0ef" stroke="#3476a1" stroke-dasharray="3 3"/>
      ${foliage}<path d="M12 90H136" stroke="#4a6753" stroke-width="4"/>
      <path d="M142 ${h}h9m-4 0V90m-5 0h10M147 90V${L}m-4 0h9" fill="none" stroke="#557577"/>
      <g fill="#225965" font-size="12">${[[h+upper*.5,t('表层上限','Surface limit'),r.height_mm],[y+lower*.5,t('土层厚度','Soil depth'),r.soil_mm]].map(([a,label,amt])=>`<text x="158" y="${a-3}">${label}</text><text x="158" font-size="15" font-weight="bold" y="${a+14}">${mm(amt)} mm</text>`).join('')}</g>
      <text x="12" y="181" font-size="11.5" fill="#4b6362">${t('示意 · 蓝框表示空间，并非实际水位','Schematic · blue outline shows capacity')}</text></svg>`
   }

   function floodText(r){
     if(!(r?.flooded>0))return ''
     const ids=r.flooded_preview||[]
     const where=ids.length?' · '+ids.join(', ')+(r.flooded>ids.length?' …':''):''
     return t('全程报告有 '+r.flooded+' 个节点溢流','Full report · '+r.flooded+(r.flooded===1?' flooded node':' flooded nodes'))+where+
       (r.flood_m3===0?t('。保存点未捕捉到溢流。通过筛选仍需查节点。',' — missed at saved times. Check nodes even if eligible.'):t('。合格只表示通过本轮筛选。',' — passing the screen does not rule out flooding.'))
   }
   let reviewNote=null
   const reviewWarning=()=>reviewNote?.rev===rev&&reviewNote?.index===selected?reviewNote.warning:''
   function status(){
      const r=rows[cursor],warning=[]
      if(reviewWarning())warning.push(reviewWarning())
      if(rows[selected]?.flooded>0)warning.push('A · '+floodText(rows[selected]))
      else if(rows.some(a=>a.flooded>0))warning.push(t('部分构造有节点溢流，请查全程报告。','Some cases flood. Review the full report.'))
      if(ref.worse)warning.push(t('接水档相对入选方案有溢流风险','Inflow reference worsens flooding vs shortlist'))
      if(!ref.routing)warning.push(t('未评估管网','Routing off'))
      if(r.unconverged_pct>0)warning.push(t('未收敛步 ','Unconverged ')+n(r.unconverged_pct,2)+'%')
      if(r.worse)warning.push(t('溢流风险加重，请查核','Check flood risk'))
      if(rows.some(a=>a.worse))warning.push(t('含溢流核查未通过的构造','Some cases fail flood checks'))
      if(!rank.valid.length)warning.unshift(t('没有同时合格的构造。请调整上限或改试参数。','No matching section. Review limits or rerun.'))
      msg(warning.join('　·　')||t('只比较当前九种构造和同一场雨。采用前请核实场地和管网。','Nine cases for one event. Verify site and routing before use.'),!!warning.length)
   }
   function matrix(){
      all('[data-sc=metric]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===field)))
      const a=plans[field],values=rows?rows.map(r=>r[a]):[],min=Math.min(...values),max=Math.max(...values)
      const grid=rows?[rows.slice(0,3).map(r=>r.height_mm),[0,3,6].map(i=>rows[i].soil_mm)]:start.grid
      const group=(s)=>`<div class="sc-axis">${s}</div>`
      q('#scCells').innerHTML=`<div class="sc-heading"><b>${labels[field]} · ${field===1?'L/s':'m³'}</b><span>${t('表层高度 →　土层厚度 ↓　mm','Surface →　Soil ↓　mm')}</span></div><div class="sc-grid">${group('mm')}${grid[0].map(v=>group(mm(v))).join('')}
      ${grid[1].map((s,k)=>group(mm(s))+grid[0].map((h,j)=>{
          const i=3*k+j,r=rows?.[i]
          const tagged=lesson||!r?'':i===selected?'A':i===other?'B':''
          const label=i===4?t('基准','Base'):tagged
          const rejected=r&&rank.flags[i].length,valid=r&&rank.front.includes(i)
          const contrast=!values.length||max-min<1e-9?0:(values[i]-min)/(max-min)
          const prefix=valid?'◆ ':rejected?'× ':''
          return button('cell',`<span><small>${number(i)}</small><em>${label}</em></span>
            <b>${r?n(values[i],field===3?volumeDigits:3):'—'}</b><small>${prefix}${rejected?t('未通过','Filtered'):valid?t('有优势','Trade-off'):''}</small>`,
            `data-v="${i}" class="sc-tile ${rejected?'sc-rejected':''}" aria-pressed="${r&&i===cursor?'true':'false'}" style="--shade:${14+contrast*59}%" ${r?'':'disabled'}`)
         }).join('')).join('')}</div>`
      q('#scLegend').innerHTML=rows?`<p>${t('颜色越深，数值越大。◆ 没有其他合格构造能同时做到表出、峰值和总高都不增加且至少一项更低。× 超限或溢流核查未通过。','Darker means larger. ◆ No eligible alternative lowers outflow, peak or depth without raising another. × Filtered or flood check failed.')}</p>`:''
      const picks=q('#scPicks')
      picks.hidden=false;q('#scCells').inert=false
      if(!rows){
         picks.innerHTML=`<div class="sc-guide"><b>${t('土层加厚一倍，一定能多存一倍的水吗？','Does twice the soil depth mean twice the storage gain?')}</b>
           <p>${t('先点「试算 9 种构造」。沿一行换表层高度，沿一列换土厚。留意每场雨开始时土壤里已经有水。','Run the nine cases. Move across a row for the surface and down for soil depth. The soil already holds water when rain starts.')}</p></div>`
      }else if(lesson){
         picks.innerHTML=`<div class="sc-guide">${t('每格来自一次 SWMM 计算。切换「净增储水」，沿同一列读三次。再选右上角的 03 和左上角的 01，观察表层的影响。','Each cell is a SWMM run. Read storage gain down one column. Compare 03 with 01 for the effect of surface depth.')}</div>`
      }else{
         picks.innerHTML=`<div class="sc-slot"><span>${t('点图换','Set')}</span>${[selected,other].map((v,k)=>button('slot',(k?'B':'A')+'　'+number(v),'data-v="'+k+'" aria-pressed="'+String(slot===k)+'"')).join('')}${button('weather',t('换雨复核','Check storms'))}<span>${rows.some(r=>r.flooded>0)?t('入围 ','Eligible '):t('合格 ','Pass ')}${rank.valid.length} / 9</span></div>
           <div class="sc-buttons">${metrics.map((m,k)=>button('best',m+'　'+(rank.best[k]==null?'—':number(rank.best[k])),'data-v="'+k+'" '+(rank.best[k]==null?'disabled':''))).join('')}</div>
           <p>${t('先选 A 或 B，再点一个格子。05 固定作基准，只看读数。并列先取两层总高较小者。','Choose A or B, then a cell. 05 is the fixed reference. Ties favor less combined depth.')}</p>`
      }
   }
   function readout(){
      const r=rows?.[cursor]||ref,base=rows?.[4]||ref
      const info=(k,v,s=3)=>`<div><span>${k}</span><b>${n(v,s)}</b></div>`
      const label=rows?number(cursor)+'　'+(cursor===4?t('基准','Base'):cursor===selected&&!lesson?'A':cursor===other&&!lesson?'B':t('构造','Case')):t('已选接水档','Inflow reference')
      const header=(s)=>`<h4>${s}</h4>`
      const fail=rows?rank.flags[cursor]:[]
      const terms={surface_m3:labels[0],peak_lps:labels[1],section_mm:t('总高','Combined depth'),risk:t('溢流核查','Flood check')}
      const token=v=>n(v,3)
      const amount=r.height_mm==null?c.height_mm:r.height_mm
      const change=r.storage_m3-r.initial_m3
      figure(rows?r:c)
      const capacity=c.garden_m2*amount*c.void_fraction/1000
      q('#scRead').innerHTML=`<div class="sc-focus"><div><strong>${label}</strong><span>${t('两层总高','Combined depth')}　${mm(r.section_mm??c.soil_mm+c.height_mm)} mm</span></div>
          <small>${t('本区花园表面出流','Garden surface outflow')}</small>
          <div><strong>${token(r.surface_m3)} m³</strong><span>${t('比基准','vs base')}　${r.surface_m3>base.surface_m3?'+':''}${token(r.surface_m3-base.surface_m3)}</span></div></div>
       ${fail.length?`<p class="sc-bad">${t('未通过（按舍入前读数）','Filtered before rounding')} · ${fail.map(k=>terms[k]).join(' / ')}</p>`:''}
       ${header(t('本区花园合计 · m³','All units in parcel · m³'))}
       <div class="sc-kv">${info(t('进水','Inflow'),r.inflow_m3)}${info(t('底渗','Seepage'),r.infil_m3)}
       ${info(t('初存','Initial'),r.initial_m3)}${info(t('末存','Final'),r.storage_m3)}
       ${info(t('蒸发','Evaporation'),r.evap_m3)}${info(labels[2],change)}</div>
       <p>${t('末存减初存才是这段时间新增的储水，可为负。表层理论空间约 ','Net change = final minus initial. Surface capacity ≈ ')}${n(capacity,2)} m³${t('，按面积、高度和植被所余空间计算。',' from area, depth and available volume.')}</p>
       ${header(t('全场结果与核查','Site checks'))}
       ${r.flooded>0?`<p class="sc-bad">${esc(floodText(r))}</p>`:''}
       <div class="sc-kv">${info(t('峰值 L/s','Peak L/s'),r.peak_lps)}${info(t('径流 m³','Runoff m³'),r.runoff_m3,volumeDigits)}
       ${info(t('溢流井数','Flooded'),r.flooded,0)}${info(t('未收敛 %','Unconv. %'),r.unconverged_pct,2)}
       ${info(t('径流误差 %','Runoff err. %'),r.continuity_pct)}${info(t('花园误差 %','Garden err. %'),r.error_pct)}</div>
       <p>${t('以保存时刻读峰值。总高仅为两层参数相加，施工开挖量、排空时间和实际水深需另查。','Peak at saved times. Combined depth is a parameter sum. Check excavation, drawdown and water depth separately.')}</p>
       <p class="sc-quantum">${t('报告分度 · 全场径流 ','Report resolution · Site ')}${+start.resolution.toPrecision(6)} m³　/　${t('花园约 ','Garden ≈ ')}${+(c.garden_m2*(['CFS','GPM','MGD'].includes(c.flow_units)?.000254:.00001)).toPrecision(4)} m³</p>
       ${r.worse_nodes?.length?`<p class="sc-bad">${t('加重节点','Worse nodes')} · ${esc(r.worse_nodes.join(', '))}</p>`:''}
       ${r.warnings?.length||r.issues?.length?`<p class="sc-bad">${t('另有报告提示，请单独复算并查看报告。','Review additional warnings in the model report.')}</p>`:''}`
   }

   const ready=()=>!!rows&&!dirty&&!changed
   const payload=()=>({limits:limits(),caseIndex:selected,other,rev})
   async function run(message,fn,interrupt=false){
      if(busy)return
      busy=true;stopped=false;msg(message)
      if(!lesson)btn('stop').hidden=!interrupt
      update()
      try{await fn()}
      catch(e){msg(stopped?t('已停止。请重新试算，原接水档不变。','Stopped. Rerun when ready.'):e.message||String(e),true)}
      finally{busy=false;if(!lesson)btn('stop').hidden=true;update()}
   }
   async function close(keep=null){
      if(!lesson)await send('sectionEnd').catch(()=>{})
      root.close();root.remove();done(keep)
   }
   const help=()=>api('manual',{page,learn:'section'})
   function pop(title,inner,wide=false){
      const view=document.createElement('dialog')
      view.className='sc-pop'+(wide?' sc-wide':'')
      view.innerHTML=`<header><b>${title}</b>${button('back',t('返回','Back'))}</header><article>${inner}</article>`
      view.oncancel=e=>{e.preventDefault();e.stopPropagation();view.close();view.remove()}
      root.append(view);view.showModal()
      return view
   }
   const refresh=()=>{matrix();readout();update();if(rows)status()}
   function pick(i){
      cursor=i
      if(i!==4&&!lesson){
         if(i===(slot?selected:other))[selected,other]=[other,selected]
         else if(slot)other=i
         else selected=i
         btn('folder').hidden=true
      }
      refresh()
      q('[data-sc=cell][data-v="'+i+'"]').focus({preventScroll:true})
   }
   function invalidate(){
      rows=rank=rev=null;changed=false;dirty=true
      btn('folder').hidden=true
      refresh()
      txt('#scCells',t('范围已改变，请重新试算。','Bounds changed. Rerun all nine.'))
      msg(t('上下限需分列基准的两侧。表层 10–1,000 mm，土层 50–3,000 mm。','Bracket the reference. Surface 10–1,000 mm, soil 50–3,000 mm.'),false)
   }
   function warn(){
      changed=true
      btn('folder').hidden=true
      q('#scPicks').hidden=true
      q('#scCells').inert=true
      txt('#scLegend',t('上限已变，图中仍为旧结果。请点「按上限筛选」。','Previous results. Apply the revised limits.'))
      msg(t('请应用新上限。','Apply new limits.'))
      update()
   }
   async function filter(){
      if(!rows)return
      if(!q('main').querySelector('input:invalid')&&!limits().some(v=>v!=null&&!Number.isFinite(v))){
        await run(t('重新筛选…','Checking limits…'),async()=>{
            rank=await send('sectionRank',payload())
            changed=false;refresh()
        })
      }else msg(t('上限请填非负数或留空。','Enter nonnegative limits or leave blank.'),true)
   }
   function alertForSave(){
      const modelBox=formats.length?`<h4>${t('附加米制构造切片','Optional metric models')}</h4>
      <div class="sc-buttons">${formats.map(k=>`<label><input type="checkbox" data-solid="${k}">${k==='skp'?'SketchUp':'Blender'}</label>`).join('')}</div>`:''
      pop(t('另存九种构造','Save section study'),`<h3>${esc(c.zone)}　/　A · ${number(selected)}　${mm(rows[selected].height_mm)} + ${mm(rows[selected].soil_mm)} mm</h3>
       <p>${t('A 案另存为 Section.inp。Models 内含九份输入。附实算表、核查记录、PDF、PNG、SVG 和分层 PSD。','A is saved as Section.inp with nine inputs in Models, readings, checks, PDF, PNG, SVG and layered PSD.')}</p>
       <p>${t('图纸比较基准、A、B。构造模型为 1 m × 1 m 示意切片，仅供量测或表达。编辑图纸和切片不会修改计算模型。','The sheet compares the reference, A and B. The optional 1 m square slices are for inspection. Edits to drawings and models do not change SWMM inputs.')}</p>
       ${rows[selected].flooded>0?`<p class="sc-bad">A · ${esc(floodText(rows[selected]))}</p>`:''}
       ${modelBox}<p class="sc-bad">${rank.valid.includes(selected)?'':t('A 案未通过筛选，仅供核查。','A is excluded. Review only. ')}${t('仅复算原降雨。未核实开口、地质与排空条件。','One event. Check inlet, soils and drain time.')}</p>
       ${button('confirm',t('选目录并另存','Choose folder and save'),'class="sc-primary"')}`)
   }
   async function act(e){
      const b=e.target.closest('[data-sc]')
      if(!b||b.disabled)return
      const op=b.dataset.sc,i=+b.dataset.v
      if(op==='stop'&&busy&&!stopped){
         stopped=true;b.disabled=true;await cancel();return
      }
      if(busy)return
      if(op==='close')return close()
      if(op==='guide')return help()
      if(op==='back'){const v=b.closest('dialog');v.close();v.remove();return}
      if(op==='metric'&&!dirty&&!changed){field=i;matrix();return}
      if(op==='cell'&&ready()){pick(i);return}
      if(lesson){
         if(op==='answer'){
            all('[data-sc=answer]').forEach((a,j)=>a.setAttribute('aria-pressed',String(i===j)))
            txt('#scAnswer',i===1?t('答对了。三档末存相差 16 m³，初存也相差 16 m³。净增都是 86.484 m³。其他雨型可能不同。','Correct. The 16 m³ gap in final storage is already present at the start. All three gain 86.484 m³ here.'):t('再看看最薄和最厚的土层。用末存分别减去各自的初存。','Try again. Subtract each initial reading from its own final reading.'))
         }
         if(op==='again'){
            txt('#scAnswer','');all('[data-sc=answer]').forEach(a=>a.removeAttribute('aria-pressed'))
            field=0;pick(4)
         }
         return
      }
      if(op==='folder')return reveal()
      if(op==='reset'){
         const [hs,ds]=start.grid
         all('[data-bound]').forEach((v,j)=>v.value=[hs[0],hs[2],ds[0],ds[2]][j])
         invalidate();return
      }
      if(op==='clear'){
         all('[data-limit]').forEach(v=>v.value='')
         if(rows){warn();return filter()}
         return
      }
      if(op==='filter')return filter()
      if(op==='run'){
         const bounds=weights()
         if(bounds.every(Number.isFinite)&&!(10<=bounds[0]&&bounds[0]<=c.height_mm-.01&&bounds[1]>=c.height_mm+.01&&bounds[1]<=1000&&50<=bounds[2]&&bounds[2]<=c.soil_mm-.01&&bounds[3]>=c.soil_mm+.01&&bounds[3]<=3000)){
            msg(t('上下限需分列基准两侧，至少相差 0.01 mm。表层 10–1,000 mm，土层 50–3,000 mm。','Bracket the reference by at least 0.01 mm. Surface 10–1,000 mm, soil 50–3,000 mm.'),true)
            return
         }
         if(!bounds.every(Number.isFinite)||q('main input:invalid')||limits().some(v=>v!=null&&(!Number.isFinite(v)||v>=1e12))){
            msg(t('请核对参数和上限，使用有效的非负数。','Enter valid nonnegative bounds and limits.'),true);return
         }
         invalidate()
         txt('#scCells',t('正在计算九个独立模型…','Simulating nine independent models…'))
         return run(t('逐格计算并核对输入、水量和节点…','Running each case and checking balances and nodes…'),async()=>{
            let data
            try{data=await send('sectionRun',{bounds,limits:limits()})}
            catch(err){txt('#scCells',t('这一轮没有完整结果。请核查下方信息。','No complete results. See message below.'));throw err}
            if(stopped){txt('#scCells',t('已停止，请重新试算。','Stopped. Rerun to continue.'));msg(q('#scCells').textContent);return}
            rev=data.rev;rank=data.rank;rows=data.rows;dirty=changed=false
            selected=rank.best.find(a=>a!=null&&a!==4)??rank.valid.find(a=>a!==4)??2
            other=[rank.best[2],rank.best[1],rank.best[0],...rank.valid,0,8].find(a=>a!=null&&a!==4&&a!==selected)
            slot=0;cursor=selected;refresh()
         },true)
      }
      if(!ready())return
      if(op==='slot'){slot=i;cursor=slot?other:selected;refresh();return}
      if(op==='best'){pick(rank.best[i]);return}
      if(op==='save')return alertForSave()
      if(op==='confirm'){
         const v=b.closest('dialog'),model=Object.fromEntries([...v.querySelectorAll('[data-solid]:checked')].map(s=>[s.dataset.solid,true]))
         v.close();v.remove()
         btn('folder').hidden=true
         return run(t('正在核对并保存…','Checking and saving…'),async()=>{
            const out=await send('sectionSave',{...payload(),...model})
            if(!out)return msg(t('已取消保存。','Save cancelled.'))
            msg(out.folder+'　·　'+out.count+t(' 个文件',' files')+'　·　Section.inp')
            btn('folder').hidden=false
         })
      }
      if(op==='weather'&&ready())return run(t('核对来水与原始输入…','Checking inflow and inputs…'),async()=>{
          const base=payload()
          btn('folder').hidden=true
          const first=await send('sectionRainOpen',base)
          await RainReview.open(t,send,cancel,base,first,reveal,()=>api('manual',{page,learn:'raincheck'}),(out,doc)=>{
             if(doc){
                const issues=[]
                if(doc.events.some(e=>e.runs[1].worse))issues.push(t('A 在复核中加重了溢流','A worsened flooding in a check'))
                else if(doc.events.some(e=>e.runs[1].flooded))issues.push(t('A 在复核中仍有溢流','Some checks still flood in A'))
                if(doc.failed.length)issues.push(t('有未完成场次','Incomplete checks'))
                reviewNote={rev,index:selected,warning:issues.join(' / ')}
             }
             status()
             if(out){
                btn('folder').hidden=false
                msg(out.folder+' · Review.pdf　'+reviewWarning(),!!reviewWarning())
             }
          })
          requestAnimationFrame(()=>btn('weather')?.focus({preventScroll:true}))
      })
      if(op==='folio')return run(t('核对落位、接水和九格，开始排图…','Verifying the site, inflow and sections…'),async()=>{
          const base=payload()
          const first=await send('sectionFolio',{...base,sheetLanguage:t('zh','en')})
          await Folio71.open(t,root,send,base,formats,first,reveal,()=>api('manual',{page,learn:'folio'}),record=>{
             if(record){
                btn('folder').hidden=false
                msg(record.folder+'　·　'+record.count+t(' 个文件',' files')+'　·　Folio.pdf')
             }else status()
          })
          requestAnimationFrame(()=>btn('folio').focus({preventScroll:true}))
      })
      if(op==='plate')return run(t('正在绘制构造图…','Drawing sheet…'),async()=>{
          const uri=await send('sectionPlate',payload())
          const v=pop(t('雨水花园构造 · A3','Rain garden sections · A3'),`<img src="${uri}" alt="${name}">`,true)
          const img=v.querySelector('img')
          img.onclick=()=>img.classList.toggle('sc-zoom')
          status()
      })
      if(op==='adopt'&&reviewWarning())return pop(t('采用前再核对','Review before applying'),
         '<p class="sc-bad">'+esc(reviewWarning())+'</p><p>'+t('采用后打开的是原雨模型。合成雨和补算另存在复核目录。请确认已核对风险。','This opens the original storm only. Save the separate review if needed. Check the flagged conditions first.')+'</p>'+button('useAfterReview',t('已核对，继续','Reviewed · continue')))
      if(op==='useAfterReview'){const view=b.closest('dialog');view.close();view.remove()}
      if(op==='adopt'||op==='useAfterReview')return run(t('核对 A 案…','Checking A…'),async()=>close(await send('sectionAdopt',payload())))
   }
   root.oninput=e=>{
      if(e.target.hasAttribute('data-bound'))invalidate()
      if(e.target.hasAttribute('data-limit')&&rows)warn()
   }
   root.onclick=e=>act(e).catch(err=>msg(err.message||String(err),true))
   root.onkeydown=e=>{e.stopPropagation();if(e.key==='F1'){e.preventDefault();help().catch(err=>msg(err.message,true))}}
   root.oncancel=e=>{e.preventDefault();e.stopPropagation();if(!busy)close()}
   if(lesson){rows=start.rows;rank=start.rank;cursor=4}
   refresh()
   if(!lesson)msg(t('先确定两层范围，再试算。同一区的全部花园单元一起改。','Review the bounds, then run. All garden units in this parcel change together.'))
   return waiting
 }
 return {open}
})()
