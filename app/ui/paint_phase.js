// Compare a single PSD under the same embedded weather without committing an edit.
window.PaintPhases=async function(info,call){
 const t=tr,fmt=(x,k=2)=>x==null?'—':x.toLocaleString('en-US',x&&Math.abs(x)<.5*10**(-k)?{maximumSignificantDigits:3}:{maximumFractionDigits:k}),
 per=x=>x==null?'—':fmt(x,3)+'%',clock=x=>(x||'').slice(11,19)||'—',
 d=document.createElement('dialog'),el=s=>d.querySelector(s);
 d.className='phase-study';
 d.innerHTML=`<header><div><small>FLOWLINE　/　FL_DESEAL　　SWMM 5.1.010</small>
 <h2>${t('先做多少，能达到目标？','How much pavement should change first?')}</h2></div>
 ${btn('phaseBack','',t('返回预览','Back to preview'),'','sbtn')}</header>
 <div id="phaseBody"><div class="phase-busy"><b>${t('正在分档复算…','Running treatment fractions…')}</b> <span id="phaseProgress" role="status"></span>
 <p>${t('使用同一张画稿、同一场雨和独立副本，工程保持原样。','One drawing, identical rainfall, separate copies. Your project stays intact.')}</p>
 </div></div>`;
 document.body.appendChild(d);d.showModal();
 let busy=true,stop=false,settle,picked=null;
 const done=new Promise(resolve=>settle=resolve);
 const back=el('#phaseBack');
 function exit(){
   if(busy){if(!stop&&el('#phaseProgress')){stop=true;call('phaseStop').catch(()=>{});back.disabled=true}return}
   settle();
 }
 d.oncancel=e=>{e.preventDefault();exit()};back.onclick=exit;
 back.textContent=t('停止复算','Stop runs');
 let polling=false;
 const timer=setInterval(async()=>{
    if(polling||!d.open)return;
    polling=true;
    try{
       const s=await call('status');
       if(el('#phaseProgress'))el('#phaseProgress').textContent=s;
       if(stop)await call('phaseStop')
    }catch{}finally{polling=false}
 },350);
 const body=el('#phaseBody');
 const error=e=>`<div class="phase-alert" role="alert">${esc(e.message)}</div>`;
 try{
   let study;
   try{study=await call('phaseRun')}
   finally{clearInterval(timer);busy=false;back.textContent=t('返回预览','Back to preview');back.disabled=false}
   if(stop||!study)return;
   const {rows,unit,coarse,routing,initial,quantum,step,ticket}=study,base=rows[0];
   let targets={};
   let selected=rows.find(r=>r.pct===initial)||rows.at(-1);
   const label=info.assumption==='uniform'?t('混合地表','Mixed cover'):t('仅涂硬化面','Pavement only');
   const td=(h,v)=>`<div><small>${h}</small><b>${v}</b></div>`;
   body.innerHTML=`<div class="phase-bar">
    ${td(t('涂色折算范围','Modelled footprint'),fmt(info.totals.area_m2)+' m²')}
    ${td(t('涂色含义','Paint assumption'),label)}
    ${td(t('累计降雨','Rainfall'),fmt(study.rain,3)+' mm')}
    ${td(t('报告间隔','Report step'),step+' s')}
    ${td(t('原引擎复算','SWMM runs'),study.runs+' ×')}</div>
    <section class="phase-charts"><div id="phaseGraph"></div><div id="phaseCard"></div></section>
    <div class="phase-goals">
     <label>${t('净减面积上限','Conversion cap')} <input type="number" inputmode="decimal" min="0" step="any" id="phaseCap" placeholder="${t('不限','Any')}"> m²</label>
     <label>${t('最低削峰','Min. peak cut')} <input type="number" inputmode="decimal" min="0" max="100" step="any" id="phaseAim" placeholder="${coarse?'—':t('不限','Any')}" ${coarse?'disabled':''}> %</label>
     <label>${t('最低减量','Min. volume cut')} <input type="number" inputmode="decimal" min="0" max="100" step="any" id="phaseVol" placeholder="${t('不限','Any')}"> %</label>
     <span id="phaseHint" role="status"></span></div>
    <div class="phase-grid"><table><thead><tr>
    ${[t('改造份额','Share'),t('净减 m²','Converted m²'),t('保存峰值 ','Saved peak ')+unit,t('削峰','Peak cut'),t('径流 m³','Runoff m³'),t('减量 m³','Cut m³'),t('减量下界','Cut floor'),t('筛选','Screen')].map(v=>`<th>${v}</th>`).join('')}
    </tr></thead><tbody></tbody></table></div>
    <div id="phaseNotes"></div>
    <details><summary>${t('如何读表，为什么筛掉某一档？','How to read the table and exclusions')}</summary>
    <p>${t('份额表示在同一涂色范围内落实的比重，图形边界保持不变。净减指从模型里扣除的硬化面积。现状为零改造。点份额逐档查看，可比较目标内净减面积最小的一档。','Share is the fraction treated inside one fixed drawing. Converted area is the impervious area removed in the model. Select any row to inspect it. The smallest eligible conversion is marked.')}</p>
    <p>${t('地表径流峰值只取报告保存时刻，可能漏掉短峰。日雨量或报告过疏时只查总量。总量按报告读数，每格 ','Peaks are saved surface runoff samples and may miss spikes. Daily or sparse data allow volume screening only. RPT volume resolution is ')}${fmt(quantum,6)} m³${t('。差值不超过一格用 ≈ 标记。下界只考虑两次报告的取整，未计模型误差。','; ≈ means within one increment. The floor accounts for report rounding only, excluding model uncertainty.')}</p>
    <p>${t('目标均为非负数，最多三位小数。面积应小于十亿平方米，削峰和减量不超过 100%。按未取整值筛选。排除无可辨改善、总量或可比峰值上升，以及管网启用时新增或加重溢流的档位。未填目标表示该项不限。这里不判断积水深度、工程造价或施工范围。','Use up to three decimals. Area must be under one billion m². Percentages range from 0 to 100. Screening uses unrounded values. No resolved benefit, worsening volume or comparable peak, or increased flooding with routing active exclude a share. Blank targets impose no limit. No flood depths, costs or construction boundaries are inferred.')}</p>
    </details>
    <div id="phaseStatus" role="status"></div>`;
   d.insertAdjacentHTML('beforeend',`<footer><span>${t('只更新预览，仍需确认应用。','Preview only. Confirm edits separately.')}</span>
    ${btn('phaseSave','folder-open',t('另存 A3 与全部模型','Save A3 + all models'),'','sbtn')}
    ${btn('phasePick','arrow-right','','','sbtn primary')}</footer>`);
   const save=el('#phaseSave'),choose=el('#phasePick'),status=el('#phaseStatus');
   const get=q=>{const e=el(q);return !e.validity.valid?NaN:e.value===''?null:e.valueAsNumber};
   
   function graph(r){
     const svg=s=>`<svg viewBox="0 0 514 136" role="img" aria-label="${t('现状与选中档地表径流','Existing vs selected surface runoff')}">${s}</svg>`;
     const label=(x,y,s,a='start',fill='#47686a')=>`<text x="${x}" y="${y}" fill="${fill}" text-anchor="${a}">${esc(String(s))}</text>`;
     const hi=Math.max(...rows.map(v=>coarse?v.volume:v.peak),.00001);
     const y=v=>106-76*v/hi;
     let plot=label(5,14,coarse?t('径流量  /  m³','Runoff  /  m³'):t('地表径流  /  ','Surface runoff  /  ')+unit);
     plot+=label(296,14,t('┄ 现状','┄ Existing'),'start','#b04423')+label(415,14,'━ '+r.pct+'%','start','#03685b');
     for(const v of [0,hi/2,hi])plot+=`<path d="M64 ${y(v)}h440" stroke="#cfded9"/>`+label(58,y(v)+3,fmt(v,v<10?3:0),'end');
     if(coarse){
       const dx=440/rows.length;
       rows.forEach((v,i)=>{
         const x=64+dx*(i+.5);
         plot+=`<rect x="${x-dx*.28}" y="${y(v.volume)}" width="${dx*.56}" height="${106-y(v.volume)}" fill="${v===base?'#c96036':v===r?'#007463':'#a5c8bd'}"/>`+label(x,124,v.pct+'%','middle')
       })
     }else{
       const x=i=>64+440*i/(study.sampled-1);
       const path=v=>'M'+v.series.map(([i,q])=>x(i)+','+y(q)).join(' L');
       plot+=`<path d="${path(r)} L504,106 H64 Z" fill="#c4e2da" fill-opacity=".78"/>
       <path d="${path(r)}" stroke-width="2.2" fill="none" stroke="#006e62"/>
       <path d="${path(base)}" stroke-width="1.8" fill="none" stroke="#b44621" stroke-dasharray="5 3"/>`;
       const peak=r.series.find(p=>p[1]===r.peak);
       if(peak)plot+=`<circle cx="${x(peak[0])}" cy="${y(r.peak)}" r="3.5" fill="#006e62" stroke="white"/>`;
       plot+=label(64,124,clock(study.first))+label(504,124,clock(study.last),'end')+
         label(284,124,study.first.slice(0,10)+(study.last.slice(0,10)===study.first.slice(0,10)?'':' – '+study.last.slice(0,10)),'middle')
     }
     el('#phaseGraph').innerHTML=svg(plot);
     const desc=coarse?t('报告径流总量','Reported runoff volume'):t('地表径流保存峰值','Saved runoff peak');
     el('#phaseCard').innerHTML=`<img alt="FL_DESEAL" src="${info.detail||info.preview}"><div><small>${r.pct}%　·　${desc}</small>
      <strong>${coarse?fmt(r.volume)+' m³':fmt(r.peak)+' '+unit}</strong>
      <span>${coarse?t('仅筛查总量','Volume only'):t('削峰 ','Peak cut ')+per(r.drop)+'　/　'+clock(r.at)}</span>
      <span>${t('溢流节点 ','Flooded nodes ')}${routing?r.flooded:t('未演算','Not routed')}</span></div>`;
   }
   function update(){
     const area=get('#phaseCap'),peak=get('#phaseAim'),vol=get('#phaseVol');
     const invalid=area>999999999.999||[area,peak,vol].some(x=>x!=null&&(!Number.isFinite(x)||x!==Number(x.toFixed(3))));
     targets={area,peak,volume:vol};
     const limited=[area,peak,vol].some(v=>v!=null);
     function why(r){
       if(!r.pct)return t('现状','Existing');
       if(r.risk)return t('溢流加重','Flooding ↑');
       if(!r.eligible)return r.delta<0||r.drop<0?t('径流增加','Worse'):t('改善不明','Unresolved');
       if(invalid)return '—';
       if(area!=null&&r.area>area)return t('超面积','Over cap');
       if(peak!=null&&(r.drop==null||r.drop<peak))return t('削峰不足','Peak short');
       if(vol!=null&&(r.low==null||r.low<vol))return t('减量不足','Volume short');
       return '';
     }
     const valid=rows.filter(r=>!why(r)).sort((a,b)=>a.area-b.area||a.pct-b.pct);
     const first=limited?valid[0]:null;
     const hint=el('#phaseHint');
     hint.textContent=invalid?t('非负，最多三位小数','0 or more, ≤3 decimals'):!limited?t('点选份额看变化','Select a share'):first?t('最小达标份额 ','First fit ' )+first.pct+'%':t('没有符合档位','No match');
     hint.className=invalid||!valid.length?'alert':'';
     const current=selected;
     const precise=(v,goal,k,n)=>v!=null&&goal!=null&&v<goal&&Number(v.toFixed(k))>=goal?'&lt; '+n(goal):n(v);
     el('tbody').innerHTML=rows.map(r=>`<tr class="${r===current?'active':''}" data-share="${r.pct}">
       <td>${r.pct?`<button type="button" aria-pressed="${r===current}" ${r.area<=0?'disabled':''}>${r.pct}%</button>`:'0%'}</td>
       <td>${area!=null&&r.area>area&&Number(r.area.toFixed(2))<=area?'&gt; '+fmt(area,3):fmt(r.area)}</td><td>${fmt(r.peak)}</td><td>${r.pct?precise(r.drop,peak,3,per):'—'}</td>
       <td>${fmt(r.volume)}</td><td>${!r.pct?'—':(r.resolved?'':'≈ ')+fmt(r.delta)}</td>
       <td>${precise(r.low,vol,3,per)}</td><td class="${why(r)&&r.pct?'warn':''}">${why(r)||(r===first?t('最小达标档','First fit'):t('可比较','Eligible'))}</td></tr>`).join('');
     d.querySelectorAll('tbody tr').forEach((row,i)=>row.onclick=()=>{
        if(busy||!rows[i].area)return;
        const focus=row.contains(document.activeElement);
        selected=rows[i];update();
        if(focus)el('tr.active button')?.focus({preventScroll:true})
     });
     graph(current);
     const issues=[];
     if(!current.area)issues.push(t('此档没有可扣减的面积，请另选份额。','No area changes at this share. Select another.'));
     if(!routing)issues.push(t('未启用管网，只比较地表径流。','Routing off. Surface runoff only.'));
     if(coarse)issues.push(t('雨量或报告过疏，不比较峰值。','Sparse records. Volume only.'));
     if(current.risk)issues.push(t('溢流加重，请核查 ','Worse flooding. Check ')+current.nodes.join(' / '));
     if(current.cap.length)issues.push(t('已按现状硬化面封顶 ','Capped by existing pavement ')+current.cap.join(' / '));
     const err=v=>v.unconverged==null?'—':per(v.unconverged);
     if(base.unconverged>0||current.unconverged>0)issues.push(t('动态波未收敛步占比，现状 ','Unconverged dynamic-wave steps, existing ')+err(base)+t('，所选 ',' / selected ')+err(current)+t('。请复核步长。','. Check routing steps.'));
     if(current.warnings.length)issues.push('SWMM  '+current.warnings.join(', '));
     if(limited&&why(current))issues.unshift(t('所选档未通过当前筛选。','The selection is outside this screen.'));
     el('#phaseNotes').textContent=issues.join('　');
     choose.textContent=t('带回预览 ','Preview ')+current.pct+'%';
     choose.disabled=!!why(current)||busy;save.disabled=invalid||busy||!current.area;
     d.dataset.stage=limited&&(!valid.length||invalid)?'none':limited?'goal':'run';
   }
   d.querySelectorAll('#phaseBody input').forEach(n=>n.oninput=update);
   async function proceed(exporting){
     if(busy)return;
     busy=true;d.inert=true;
     status.textContent=exporting?t('选择新建图纸包的位置…','Choose where to create the drawing set…'):'';
     try{
       const answer=await call(exporting?'phaseSave':'phasePick',{ticket,pct:selected.pct,lang,targets});
       if(exporting)status.textContent=answer?answer.path+'  ·  '+answer.count+t(' 项',' files'):'';
       else{picked=answer;settle()}
     }catch(e){status.innerHTML=error(e)}
     finally{busy=false;d.inert=false}
   }
   save.onclick=()=>proceed(true);choose.onclick=()=>proceed(false);
   update();
   await done;
 }catch(e){body.innerHTML=error(e);await done}
 finally{clearInterval(timer);d.close();d.remove()}
 return picked;
};
