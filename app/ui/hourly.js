window.HourStudio=(()=>{
 const base=Date.UTC(2025,0,1),tz=3600000;
 const stamp=h=>new Date(base+h*tz).toISOString().slice(0,16);
 const label=h=>stamp(h).slice(5).replace('T',' ');
 const fmt=(n,k=2)=>n==null?'—':n.toLocaleString('en-US',{maximumFractionDigits:k});
 const spanToNumber=v=>(Date.parse(v+':00Z')-base)/tz;
 const tag=(text,value,unit='mm')=>`<div><small>${text}</small><b>${value} <em>${unit}</em></b></div>`;
 async function mount(one,state,live){
    const t=tr,coord={lat:state.lat,lon:state.lon},main=one('#wxmain');
    one('#wxnear').innerHTML='';
    one('#wxtitle').textContent=t('小时降水','Hourly rain');
    one('#wxtag').textContent='2025    /    NASA POWER    ·    UTC+8';
    main.innerHTML=`<p>${t('读取本地逐时序列…','Preparing hourly series…')}</p>`;
    const q=await api('hourStats',coord);
    if(!live())return;
    let h=24,index=0,seq=0,current,active=null;
    const saved=state.hour;
    if(saved){h=saved.h;index=saved.index}
    one('#wxtitle').textContent=(state.label?state.label+'  ·  ':'')+q.lon+'° E   '+q.lat+'° N';
    one('#wxnear').innerHTML=`<div class="hx-ranges"><b>${t('比较累计雨量','Compare windows')}</b>
     <div>${[1,3,6,12,24,48,72].map(n=>`<button data-span="${n}">${n} h</button>`).join('')}</div></div>
     <div id="hxwindows"></div><p class="hx-help">${t('按累计雨量从大到小选择互不重叠的时段。相邻时段可能属于同一场雨。','Windows ranked by total precipitation, excluding overlaps. Adjacent windows can be part of one storm.')}</p>`;
    main.innerHTML=`<div class="wxrow hx-head"><p>${esc(q.source)}    ·    0.5° × 0.625°    ·    ${fmt(q.km,1)} km    ·    ${t('北京时间','UTC +08:00')}</p><div class="grow"></div><button id="hxset" class="sbtn primary">${icon('layers')}${t('多场自动设计','Multi-storm design')}</button><button id="hxyear" class="sbtn">${icon('download')}${t('全年 CSV','Year CSV')}</button></div>
    <div class="wxmetrics">${tag(t('年度降水','Annual rainfall'),fmt(q.total,1))}${tag(t('最大小时量','Maximum hour'),fmt(q.peak,3))}${tag(t('峰值小时起点','Wettest start'),(q.peakTime||'').slice(5,16).replace('T',' ')||'—','')}${tag(t('有效小时','Available hours'),fmt(8760-q.missing,0),'/ 8,760')}</div>
    <section class="hx-chart"><div class="wxrow"><h3>${t('选定时段降水','Precipitation window')}</h3><div class="grow"></div><small>mm / h</small></div>
    <div class="hx-form">
    <label>${t('模拟起点','Start')}<input type="datetime-local" min="2025-01-01T00:00" max="2025-12-31T23:00" step="3600" id="hxstart" required></label>
    <label>${t('结束时刻（不含）','End (exclusive)')}<input type="datetime-local" min="2025-01-01T01:00" max="2026-01-01T00:00" step="3600" id="hxend" required></label>
    <button id="hxread" class="sbtn">${t('查看时段','Apply dates')}</button>
    <button id="hxextend" class="sbtn" title="${t('在原选定时段前后加入真实格点雨量，最多各 24 和 12 小时。','Add actual record values before and after the original window.')}">${t('前 24 h ＋ 后 12 h','−24 h / +12 h')}</button></div>
    <div id="hxplot"></div><div id="hxtot"></div>
    <div class="wxrow hx-actions"><button id="hxcsv" class="sbtn" disabled>${icon('download')}${t('时段 CSV','Window CSV')}</button><button id="hxmodel" class="sbtn primary" disabled>${icon('file-plus-2')}${t('建立小时降雨方案','Create rainfall scenario')}</button></div></section>
    <div class="wxwarning">${t('小时值为区域再分析估计，不能作为实测暴雨或指定重现期的雨型。时段两侧保留足够的前期降雨和退水时间，核对边界、初始蓄水和下游响应。','Hourly reanalysis estimates. Do not assign a return period. Include antecedent rainfall and recession time and verify boundary and initial conditions.')}</div>
    <div id="hxtable"></div>
    <p>${esc(q.attribution)}　·　${esc(q.license)}　·　${t('小时起点按北京时间显示，未插值。','Hours start at the stated time in UTC+8. No interpolation.')}</p>`;
    const start=one('#hxstart'),end=one('#hxend'),copy=one('#hxmodel'),csv=one('#hxcsv');
    one('#hxset').onclick=()=>HourSet.open(coord,live);
    const more=one('#hxextend');
    function dirty(){seq++;current=null;copy.disabled=csv.disabled=more.disabled=true}
    function choose(reopen=false){
      if(!live())return;
      for(const b of one('#wxnear').querySelectorAll('[data-span]'))b.classList.toggle('chosen',+b.dataset.span===h);
      const selected=q.windows[h];
      one('#hxwindows').innerHTML=selected.map((o,i)=>`<button data-event="${i}" class="${i===index?'chosen':''}"><div><b>${label(o.start)}</b><small>${t('至','to')} ${label(o.end)}</small></div><span>${fmt(o.amount)} mm</span></button>`).join('')||`<p class="hx-help">${t('无完整的降水时段，可手动选日期。','No complete wet windows. Enter dates manually.')}</p>`;
      if(reopen&&saved){active=saved.active;set(saved.start,saved.end);return}
      const event=selected[index];active=event||{start:0,end:h};set(active.start,active.end)
    }
    async function set(i,j){
       start.value=stamp(i);end.value=stamp(j);await show()
    }
    async function show(){
      dirty();if(!start.reportValidity()||!end.reportValidity())return;
      const i=spanToNumber(start.value),j=spanToNumber(end.value);
      if(!Number.isInteger(i)||!Number.isInteger(j)||i>=j||i<0||j>8760){toast(t('选择整点，结束应晚于开始','Choose whole hours with end later than start'),true);return}
      const id=seq,args={...coord,start:i,end:j};let s;
      try{s=await api('hourSeries',args)}
      catch(e){if(live()&&id===seq)toast(e.message,true);return}
      if(!live()||id!==seq)return;
      current=args;csv.disabled=false;copy.disabled=!!s.missing;
      if(!active)active={start:i,end:j};
      state.hour={h,index,start:i,end:j,active};
      more.disabled=i===Math.max(0,active.start-24)&&j===Math.min(8760,active.end+12);
      const group=Math.ceil((j-i)/96),bars=[];
      for(let k=0;k<s.rows.length;k+=group){
         const sub=s.rows.slice(k,k+group),v=sub.some(z=>z[1]==null)?null:Math.max(...sub.map(z=>z[1]));
         bars.push({v,a:label(i+k),b:label(i+k+sub.length)})
      }
      const u=Math.max(.01,s.peak||0,...bars.map(o=>o.v||0)),dx=890/bars.length;
      let xml='<svg viewBox="0 0 964 230">';
      for(let k=0;k<=4;k++){
          let y=187-39*k;xml+=`<text x="45" y="${y+4}" text-anchor="end">${fmt(u*k/4,3)}</text><path d="M57 ${y}h890" stroke="#dbe7e8"/>`
      }
      for(let k=0;k<bars.length;k++){
         const b=bars[k],x=57+k*dx,len=b.v==null?6:b.v*156/u;
         xml+=`<g><rect x="${x}" y="4" width="${dx}" height="185" fill="transparent"/><rect x="${x+dx*.14}" y="${187-len}" width="${dx*.72}" height="${len}" rx="1.4" fill="${b.v==null?'#ebb469':b.v===u?'#c9502e':'#228d81'}"/><title>${b.a} — ${b.b} / ${fmt(b.v,4)} mm</title></g>`;
         if(k%Math.ceil(bars.length/6)===0)xml+=`<text x="${x}" y="212">${b.a}</text>`
      }
      one('#hxplot').innerHTML=xml+'</svg>';
      const grouped=group>1?t('图中每柱取最多 '+group+' 小时内的最大小时量。','Each bar shows the maximum hourly total in up to '+group+' hours.'):'';
      one('#hxtot').innerHTML=`<b>${j-i} h</b>　${t('降水','Rain')} <b>${fmt(s.amount,4)} mm</b>　${t('最大小时量','Max hour')} <b>${fmt(s.peak,4)} mm</b>　<small>${s.missing?t('缺测 ','Missing ')+s.missing+' h  ':''}${grouped}</small>`;
      one('#hxtable').innerHTML=`<div class="wxtable"><table><thead><tr><th>${t('小时起点','Hour start')}　UTC+8</th><th>${t('该小时降水','Rainfall')} mm</th></tr></thead><tbody>${s.rows.slice(0,200).map(r=>`<tr><td>${r[0].replace('T',' ')}</td><td>${fmt(r[1],4)}</td></tr>`).join('')}</tbody></table></div>${s.rows.length>200?`<p>${t('预览前 200 小时。CSV 为所选全部记录。','First 200 hours shown. CSV includes the entire selection.')}</p>`:''}`
    }
    start.oninput=end.oninput=()=>{
      dirty();active=null;index=-1;state.hour=null;
      for(const b of one('#hxwindows').querySelectorAll('button'))b.classList.remove('chosen');
      one('#hxplot').replaceChildren();one('#hxtot').textContent=t('已修改时间，请点击查看时段。','Dates changed. Apply dates to update.');one('#hxtable').replaceChildren()
    };
    one('#hxread').onclick=()=>{active=null;show()};
    one('#hxextend').onclick=()=>{
       if(!active&&current)active={...current};
       if(active)set(Math.max(0,active.start-24),Math.min(8760,active.end+12))
    };
    one('#wxnear').onclick=e=>{
       if(!live())return;
       const el=e.target.closest('[data-span],[data-event]');if(!el)return;
       if(el.dataset.span){h=+el.dataset.span;index=0}else index=+el.dataset.event;
       choose()
    };
    async function save(args){if(!args)return;const text=await api('hourCSV',args);const path=await api('saveText',{name:'NASA-2025-'+args.start+'-'+args.end+'.csv',text,ext:'csv'});if(path)toast(path)}
    csv.onclick=()=>save(current);one('#hxyear').onclick=()=>save({...coord,start:0,end:8760});
    copy.onclick=async()=>{
       if(!current)return;const c=current;
       const yes=await modal(t('创建独立的小时降雨方案','Create hourly rainfall scenario'),`<p>${stamp(c.start).replace('T',' ')} — ${stamp(c.end).replace('T',' ')}　UTC+8</p><p>${t('保留管网和汇水参数，将所有雨量计统一绑定同一小时序列，重设开始、结束和报告开始时间。过粗的报告间隔会调到 15 分钟。','Uses the original network and catchments. All gauges use one hourly series. Dates are reset. Coarse reporting is adjusted to 15 minutes.')}</p><p>${t('不要把小时格点当成现场实测。检查蒸发、初始状态、事件前后的预热和退水。模拟只覆盖选定时段。','Grid estimates require verification. Check evaporation, warm-up and recession. Simulation covers this window only.')}</p>`,t('建立新工程','Create copy'));
       if(yes&&live())await replace(()=>api('hourProject',{...c,text:source}))
    };
    choose(true)
 }
 return {mount}
})();
