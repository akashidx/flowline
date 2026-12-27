/* In-memory scenario comparison. No localStorage, networking, or changes to the active model. */
(() => {
  'use strict';
  const maxSaved=8;
  const pinned=[], keyFor=new WeakMap(), hidden=new Set();
  let uid=0, baseKey=null, metric=4, clock='absolute', scope='report', flowUnit='CMS';
  const colors=['#087e78','#da7729','#3f72bf','#9a58ac','#a9485e','#368794','#78973c','#775b3c','#434e92'];
  // Exact customary unit conversions use the international foot & US gallon.
  const gallon=0.003785411784;
  const flowSI={CFS:0.3048**3,GPM:gallon/60,MGD:1e6*gallon/86400,CMS:1,LPS:.001,MLD:1000/86400};
  const fields=[
    [4,'地表径流量','Runoff rate'],[11,'排口出流量','Outfall discharge'],[10,'溢流量','Flooding'],
    [9,'总侧向入流量','Lateral inflow'],[12,'系统蓄水体积','Storage'],[1,'降雨强度','Rainfall']
  ];
  const icons={
    pin:'M9 3h8l-1 6 4 4v2H4v-2l4-4-1-6h2 M12 15v6',
    save:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
    close:'M6 6l12 12 M18 6L6 18',
    flag:'M5 21V4c5-5 9 5 15 0v10c-6 5-10-5-15 0',
    chart:'M3 4v16h18 M6 16l5-9 4 4 6-7 M6 18l7-3 4 2 4-6',
    rename:'M4 20l4-1L20 7l-4-4L4 15z M13 6l4 4'
  };
  const icon=k=>`<svg class="cp-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[k]}"/></svg>`;
  const finite=Number.isFinite;
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt=(v,n=5)=>finite(v)?String(+v.toPrecision(n)):'—';
  const csvCell=v=>{
    if(finite(v))return String(+v.toPrecision(10));
    let text=String(v??'');
    if(/^\s*[-+=@]/.test(text))text="'"+text;
    return '"'+text.replaceAll('"','""')+'"';
  };
  const csv=rows=>rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
  const option=(value,title,active)=>`<option value="${esc(value)}"${value===active?' selected':''}>${esc(title)}</option>`;
  const dot=color=>`<i class="cp-dot" style="background:${color}"></i>`;
  const stamp=sec=>new Date(sec*1000).toISOString().slice(0,19).replace('T',' ');
  const elapsed=sec=>[Math.floor(sec/3600),Math.floor((sec%3600)/60),Math.floor(sec%60)].map(n=>String(n).padStart(2,'0')).join(':');
  const delta=(v,b)=>finite(v)&&finite(b)&&b!==0?100*(v-b)/Math.abs(b):null;
  const keyOf=meta=>{
    if(!keyFor.has(meta))keyFor.set(meta,++uid);
    return keyFor.get(meta);
  };
  function parseReport(raw,unit,start,end) {
    const rpt=String(raw||'');
    const number=s=>s!=null&&s!==''&&finite(+s)?+s:null;
    const units=rpt.match(/Flow Units\s*\.+\s*(CFS|GPM|MGD|CMS|LPS|MLD)\b/i)?.[1]?.toUpperCase();
    const from=rpt.match(/Starting Date\s*\.+\s*([^\r\n]+)/i)?.[1]?.trim();
    const to=rpt.match(/Ending Date\s*\.+\s*([^\r\n]+)/i)?.[1]?.trim();
    const sec=v=>v?Date.parse(v.replaceAll('-',' ')+' UTC')/1000:NaN;
    const mismatched=!!(units&&units!==unit||start<sec(from)-1||end>sec(to)+1);
    const section=title=>{
      const lines=rpt.split(/\r?\n/);
      const pos=lines.findIndex(s=>s.trimStart().startsWith(title));
      if(pos<0||mismatched)return {find:()=>[],header:''};
      let stop=pos+2;
      while(stop<lines.length&&stop<pos+45&&!/^\s*\*{6}/.test(lines[stop]))stop++;
      return {header:lines[pos],find:label=>{
        const line=lines.slice(pos+2,stop).find(v=>v.trimStart().startsWith(label));
        if(!line)return [];
        const vals=line.split(/\.{2,}/)[1];
        return vals?vals.trim().split(/\s+/).map(number):[];
      }};
    };
    const runoff=section('Runoff Quantity Continuity'),routing=section('Flow Routing Continuity');
    const areaFactor=v=>/hectare-m/i.test(v)?10000:/acre-feet/i.test(v)?43560*0.3048**3:null;
    const vol=(sec,key)=>{
      const a=sec.find(key),k=areaFactor(sec.header);
      // Routing continuity also prints 10^6 litres or 10^6 US gal with finer resolution.
      if(finite(a[1])&&/10\^6\s+ltr/i.test(sec.header))return 1000*a[1];
      if(finite(a[1])&&/10\^6\s+gal/i.test(sec.header))return 1e6*gallon*a[1];
      return finite(a[0])&&k!==null?a[0]*k:null;
    };
    const rain=runoff.find('Total Precipitation')[1];
    return {from,to,mismatched,
      rain:finite(rain)?rain*(/inches/i.test(runoff.header)?25.4:1):null,
      totals:{4:vol(runoff,'Surface Runoff'),11:vol(routing,'External Outflow'),10:vol(routing,'Flooding Loss')},
      errors:[runoff.find('Continuity Error')[0]??null,routing.find('Continuity Error')[0]??null]};
  }
  async function capture(meta,report,api,name,t) {
    const key=keyOf(meta),start=Date.parse(String(meta.start).replace(' ','T').replace(/Z$/,'')+'Z')/1000;
    const flow=String(meta.flow).toUpperCase(),n=+meta.n,step=+meta.step,end=start+(n-1)*step;
    if(!finite(start)||!finite(end)||!Number.isSafeInteger(n)||n<1||!(step>0)||!Object.hasOwn(flowSI,flow))
      throw Error(t('无法识别报告时刻或流量单位。','Unrecognized report times or flow units.'));
    const data={},metricUnit=['CFS','GPM','MGD'].includes(flow)?'US':'SI';
    const results=meta.vars?.sys;
    for(const [code] of fields) {
      const idx=results?.some(x=>x.code!=null)?results.findIndex(x=>x.code===code):code;
      if(idx<0||results&&idx>=results.length)continue;
      const source=await api('series',{kind:'sys',id:'System',var:idx});
      if(!Array.isArray(source)||source.length!==n)throw Error(t('结果时段已变化。请重新进入对比。','Result length changed. Reopen comparison.'));
      const factor=code===12?(metricUnit==='US'?0.3048**3:1):code===1?(metricUnit==='US'?25.4:1):flowSI[flow];
      data[code]=Float64Array.from(source,v=>finite(v)?v*factor:NaN);
    }
    return {key,job:meta.job,title:String(name||t('当前结果','Current results')).replace(/\.(?:inp|out)$/i,'').slice(0,48),
      start,end,n,step,flow,data,rpt:parseReport(report,flow,start,end)};
  }
  function interval(s) {
    return clock==='absolute'?[s.start,s.end]:[0,s.end-s.start];
  }
  function summarize(s,code,from,to) {
    const series=s.data[code];
    if(!series||from>to)return {peak:null,time:null,volume:null};
    const origin=interval(s)[0],lo=(from-origin)/s.step,hi=(to-origin)/s.step;
    let peak=null,time=null,volume=0,gap=false;
    for(let i=Math.max(0,Math.floor(lo));i<=Math.min(s.n-1,Math.ceil(hi));i++) {
      const y=series[i];
      if(i>=lo&&i<=hi&&finite(y)&&(peak==null||y>peak)){peak=y;time=origin+i*s.step;}
      if(i>=hi||i+1<=lo||i+1>=s.n)continue;
      const next=series[i+1];
      if(!finite(y)||!finite(next)){gap=true;continue;}
      const a=Math.max(lo-i,0),b=Math.min(hi-i,1);
      volume+=s.step*(b-a)*(y+(next-y)*(a+b)*.5);
    }
    return {peak,time,volume:gap||!(to>from)?null:volume};
  }
  function mount(root,{lang='zh',api,meta,report='',name='',toast=()=>{}}) {
    const t=(cn,en)=>lang==='en'?en:cn;
    const dom=document.createElement('div');
    dom.className='cp-view';
    root.replaceChildren(dom);
    const $=q=>dom.querySelector(q);
    const $$=q=>Array.from(dom.querySelectorAll(q));
    const flowLabel=()=>flowUnit==='CMS'?'m³/s':'L/s',qFactor=()=>flowUnit==='CMS'?1:1000;
    const units=()=>metric===1?'mm/h':metric===12?'m³':flowLabel();
    const scale=()=>metric===1||metric===12?1:qFactor();
    const label=code=>{
      const f=fields.find(v=>v[0]===code);return t(f[1],f[2]);
    };
    const formatTime=v=>!finite(v)?'—':clock==='absolute'?stamp(v):elapsed(v);
    let current=null,problem='',loading=!!meta,disposed=false,observer=null;
    const stateList=()=>[...pinned,...(current&&!pinned.some(v=>v.key===current.key)?[current]:[])];
    const byKey=key=>stateList().find(s=>s.key===key);
    const color=s=>s.color||colors[8];
    const save=async(ext,stem,text)=>{
      try{
        const file=await api('saveText',{ext,name:stem+'.'+ext,text});
        if(file)toast(t('已保存 ','Saved ')+file);
      }catch(e){toast(e.message||String(e),true);}
    };
    function titleFor(input,omit=null) {
      let title=String(input).replace(/[\r\n\t]/g,' ').trim().slice(0,48);
      if(!title)title=t('方案','Scenario');
      let out=title,n=1;
      while(pinned.some(s=>s.key!==omit&&s.title===out))out=title+' ('+(++n)+')';
      return out;
    }
    function pin() {
      if(!current||pinned.length>=maxSaved||pinned.some(s=>s.key===current.key))return;
      current.title=titleFor($('.cp-new-name').value);
      current.color=colors.slice(0,maxSaved).find(c=>!pinned.some(s=>s.color===c));
      pinned.push(current);hidden.delete(current.key);
      if(!baseKey||!byKey(baseKey))baseKey=current.key;
      render();toast(t('已锁定方案 ','Pinned ')+current.title);
    }
    function modal(s,remove) {
      const dlg=$('.cp-dialog');
      dlg.innerHTML=`<h3>${remove?t('从本次对比中移除？','Remove from this comparison?'):t('修改方案名称','Rename scenario')}</h3>
        ${remove?`<p>${esc(s.title)}</p><p>${t('只移除本次会话的锁定副本。模型和结果文件不受影响。','Only the pinned copy will be removed. Model and result files are unchanged.')}</p>`:`<input maxlength="48" value="${esc(s.title)}" aria-label="${t('方案名称','Scenario name')}">`}
        <div class="cp-inline cp-end"><button class="cp-cancel">${t('取消','Cancel')}</button><button class="cp-confirm ${remove?'cp-danger':'cp-primary'}">${remove?t('确认移除','Remove'):t('保存','Save')}</button></div>`;
      dlg.querySelector('.cp-cancel').onclick=()=>dlg.close();
      dlg.querySelector('.cp-confirm').onclick=()=>{
        dlg.close();
        if(remove) {
          const position=pinned.findIndex(v=>v.key===s.key);
          if(position<0)return;
          pinned.splice(position,1);hidden.delete(s.key);
          if(baseKey===s.key)baseKey=pinned[0]?.key??null;
          if(current===s)current.color=null;
        }else s.title=titleFor(dlg.querySelector('input').value,s.key);
        render();
      };
      dlg.showModal();
      if(remove)dlg.querySelector('.cp-cancel').focus();
      else dlg.querySelector('input').select();
    }

    function render() {
      if(disposed)return;
      observer?.disconnect();observer=null;
      const list=stateList(), isSaved=current&&pinned.some(s=>s.key===current.key);
      if(current&&!isSaved)current.title=titleFor(current.title);
      const draft=$('.cp-new-name')?.value??(current?titleFor(current.title):'');
      if(!byKey(baseKey)&&list.length)baseKey=list[0].key;
      hidden.delete(baseKey);
      const visible=list.filter(s=>!hidden.has(s.key));
      const base=byKey(baseKey);
      const ranges=visible.map(interval);
      const common=[Math.max(...ranges.map(r=>r[0])),Math.min(...ranges.map(r=>r[1]))];
      const sameTimes=ranges.every(([a,b])=>a===ranges[0][0]&&b===ranges[0][1]);
      const sameSteps=visible.every(s=>s.step===base.step);
      const sameRpt=visible.every(s=>s.rpt.from===base.rpt.from&&s.rpt.to===base.rpt.to);
      const full=scope==='report';
      const shared=scope==='shared';
      const set=visible.map(s=>{
        const [a,b]=shared?common:interval(s);
        const series={};
        for(const code of [4,11,10])series[code]=summarize(s,code,a,b);
        const data=[];
        for(const k of [4,11,10]) {
          const peak=series[k].peak;
          data.push(full?s.rpt.totals[k]:series[k].volume,finite(peak)?peak*qFactor():null);
        }
        return {s,a,b,series,data};
      });
      const reference=set.find(v=>v.s===base);
      const columns=[
        t('径流总量','Runoff volume'),t('径流峰值','Peak runoff'),
        t('排口总出流','Outflow volume'),t('排口峰值','Peak outflow'),
        t('溢流总量','Flood volume'),t('溢流峰值','Peak flooding')
      ];
      const deltaLabel=x=>finite(x)?(x>0?'+':'')+fmt(x,4)+'%':'—';
      const headers=columns.map((c,i)=>c+' ('+(i%2?flowLabel():'m³')+')');
      const options=[['report',t('全模拟总量 · RPT','Run totals · RPT')],['own',t('各方案输出区间 · OUT','Own window · OUT')],['shared',t('共同输出区间 · OUT','Shared window · OUT')]];
      const align=clock==='absolute'?t('模型时钟','Model clock'):t('距首个输出','From first sample');
      const info=options.find(v=>v[0]===scope)[1];
      const warning=[];
      if(visible.some(s=>s.rpt.mismatched))warning.push(t('有报告与 OUT 的单位或日期不符，已停用相关报告值。','Some reports have incompatible dates or units. Those report values are disabled.'));
      if(full&&set.some(r=>r.data.some((v,i)=>i%2===0&&!finite(v))))warning.push(t('部分 RPT 总量缺失。可切换至 OUT 区间积分估算。','Some RPT totals are unavailable. Choose an OUT window to estimate volumes.'));
      if(full&&!sameRpt)warning.push(t('各方案的完整模拟日期或时段不同。','Full simulation dates or periods differ.'));
      if(shared&&common[1]<common[0])warning.push(t('当前没有共同区间。可改用“距首个输出”对齐。','No overlap. Try aligning from the first sample.'));
      else if(!sameTimes&&!shared)warning.push(t('输出区间不同。可改用共同区间。','Report windows differ. Consider the shared window.'));
      if(!sameSteps)warning.push(t('报告步长不同，采样峰值会受影响。','Different reporting steps affect sampled peaks.'));
      if(visible.some(s=>s.rpt.errors.some(v=>finite(v)&&Math.abs(v)>5)))warning.push(t('存在绝对值超过 5% 的水量平衡误差，请查阅报告。','One or more volume balance errors exceed 5% in magnitude. Review reports.'));
      const sideScroll=$('.cp-side')?.scrollTop||0;
      const mainScroll=$('.cp-content')?.scrollTop||0;
      dom.innerHTML=`<dialog class="cp-dialog"></dialog>
        <div class="cp-side">
          <div class="cp-title">${icon('chart')}${t('方案对比','Compare scenarios')}</div>
          <section class="cp-current">
            <div class="cp-inline"><b>${t('当前结果','Current result')}</b>${isSaved?`<span class="cp-badge">${t('已锁定','Pinned')}</span>`:''}</div>
            ${loading?`<p>${t('读取时序数据中…','Loading time series…')}</p>`:problem?`<p class="cp-issue">${esc(problem)}</p>`:!current?`<p>${t('运行模型或打开 OUT 后，可将结果锁定到这里。','Run a model or open an OUT to pin its results here.')}</p>`:isSaved?`<p>${esc(current.title)} · ${t('可切换项目或修改后重算。','Change projects or rerun after edits.')}</p>`:`
              <input class="cp-new-name" maxlength="48" value="${esc(draft)}" aria-label="${t('方案名称','Scenario name')}">
              <button class="cp-pin cp-primary" ${pinned.length>=maxSaved?'disabled':''}>${icon('pin')}${pinned.length>=maxSaved?t('已满，需先移除方案','Full · remove one first'):t('锁定当前结果','Pin current result')}</button>`}
          </section>
          <div class="cp-inline cp-count"><b>${t('已锁定','Pinned')} ${pinned.length} / ${maxSaved}</b><span class="cp-space"></span><small>${t('勾选显示','Check to show')}</small></div>
          ${list.map(s=>`<section class="cp-entry ${s===base?'cp-base':''}" data-key="${s.key}">
            <div class="cp-inline"><label><input type="checkbox" ${hidden.has(s.key)?'':'checked'} ${s===base?'disabled':''}>
              ${dot(color(s))}<strong>${esc(s.title)}</strong></label></div>
            <div class="cp-note">${stamp(s.start)}<br>${t('至 ','to ')}${stamp(s.end)}<br>${s.n} × ${s.step} s · ${esc(s.flow)}</div>
            <div class="cp-inline cp-small">
              ${s===base?`<span class="cp-badge">${icon('flag')}${t('基准','Baseline')}</span>`:`<button class="cp-use">${icon('flag')}${t('设为基准','Set baseline')}</button>`}
              <span class="cp-space"></span>${pinned.includes(s)?`<button class="cp-rename" title="${t('重命名','Rename')}" aria-label="${t('重命名','Rename')}">${icon('rename')}</button><button class="cp-remove" title="${t('移除锁定','Unpin')}" aria-label="${t('移除锁定','Unpin')}">${icon('close')}</button>`:`<small>${t('未锁定','Unpinned')}</small>`}
            </div>
          </section>`).join('')}
          <p class="cp-note">${t('锁定后可切换模型。关闭前用「项目 → 保存工程包」保留本地模型，外部结果请另行保存。','Use Project → Save workspace to keep local inputs. Keep external results separately.')}</p>
        </div>
        <div class="cp-content">
        ${!list.length?`<div class="cp-empty">
          ${icon('chart')}<h3>${loading?t('正在读取结果','Loading results'):t('从第一份模拟结果开始','Start with one simulation')}</h3>
          <p>${t('运行模型并锁定结果。修改参数或切换项目后再运行一次，即可比较变化。','Pin one result, change parameters or projects, then run again to see the difference.')}</p>
          </div>`:`
        <div class="cp-inline cp-tools">
          <label>${t('总量来源','Volumes')}<select class="cp-scope">${options.map(([v,title])=>option(v,title,scope)).join('')}</select></label>
          <label>${t('时间对齐','Time axis')}<select class="cp-clock">${option('absolute',t('模型时钟','Model clock'),clock)}${option('relative',t('距首个输出','From first sample'),clock)}</select></label>
          <label>${t('流量单位','Flow units')}<select class="cp-flow">${option('CMS','m³/s',flowUnit)}${option('LPS','L/s',flowUnit)}</select></label>
          <span class="cp-space"></span><button class="cp-summary">${icon('save')}${t('汇总 CSV','Summary CSV')}</button>
        </div>
        ${warning.length?`<div class="cp-issue">${warning.map(esc).join(' ')}</div>`:''}
        <div class="cp-panel">
          <div class="cp-inline"><h3>${t('系统水量','System water balance')}</h3>
            <span class="cp-note">${t('相对基准','Relative to')} · ${esc(base.title)}</span></div>
          <div class="cp-scroll"><table><thead><tr><th>${t('方案','Scenario')}</th>
            ${columns.map((v,i)=>`<th>${v}<small>${i%2?flowLabel():'m³'}</small></th>`).join('')}</tr></thead>
            <tbody>${set.map(r=>`<tr class="${r.s===base?'cp-mainrow':''}"><td>${dot(color(r.s))}${esc(r.s.title)}${r.s===base?' '+icon('flag'):''}</td>
            ${r.data.map((v,i)=>{
              const diff=delta(v,reference.data[i]);
              const at=i%2?r.series[[4,11,10][(i-1)/2]].time:null;
              return `<td title="${esc(headers[i])}${finite(at)?' · '+formatTime(at):''}"><strong>${fmt(v,6)}</strong><small class="${diff>0?'cp-rise':diff<0?'cp-fall':''}">${r.s===base?t('基准','Base'):deltaLabel(diff)}</small></td>`;
            }).join('')}</tr>`).join('')}</tbody></table></div>
          <div class="cp-note">${full?t('总量取完整模拟的 RPT 水量平衡，受报告舍入影响。峰值取各方案 OUT 保存时刻。','Volumes use full-run RPT balances at printed precision. Peaks use saved OUT samples.'):t('总量按 OUT 相邻流量梯形积分，边界线性插值，缺测时不估算总量。峰值只取区间内保存样本。','Trapezoidal OUT volumes use linear boundaries and require complete samples. Peaks use saved samples only.')}
          ${shared&&common[1]>=common[0]?`<br>${t('共同区间','Shared window')} · ${formatTime(common[0])} — ${formatTime(common[1])}`:''}
          ${t('基准为零或数据缺失时，变化率显示为 —。','A zero baseline or missing data yields — for change.')}</div>
        </div>
        <div class="cp-panel cp-plotbox">
          <div class="cp-inline"><h3>${t('系统过程线','System time series')}</h3>
            <select class="cp-variable" aria-label="${t('系统变量','System variable')}">${fields.map(([id])=>option(id,label(id),metric)).join('')}</select>
            <span class="cp-space"></span><button class="cp-svg">${icon('save')}SVG</button><button class="cp-series">${icon('save')}${t('时序 CSV','Series CSV')}</button></div>
          <div class="cp-inline cp-key">${set.map(({s})=>`<span>${dot(color(s))}${esc(s.title)}</span>`).join('')}</div>
          <div class="cp-canvas"></div>
          <div class="cp-note">${align} · ${t('曲线连接已保存样本。悬停查看最近报告时刻，CSV 保留原始时刻。','Lines connect saved samples. Hover for nearest output times. CSV keeps original timestamps.')}</div>
        </div>`}
        </div>`;
      $('.cp-side').scrollTop=sideScroll;
      $('.cp-content').scrollTop=mainScroll;
      if($('.cp-pin'))$('.cp-pin').onclick=pin;
      $$('.cp-entry').forEach(card=>{
        const s=byKey(+card.dataset.key);
        card.querySelector('input').onchange=e=>{if(e.target.checked)hidden.delete(s.key);else hidden.add(s.key);render();};
        const use=card.querySelector('.cp-use');
        if(use)use.onclick=()=>{baseKey=s.key;hidden.delete(s.key);render();};
        if(pinned.includes(s)){
          card.querySelector('.cp-rename').onclick=()=>modal(s,false);
          card.querySelector('.cp-remove').onclick=()=>modal(s,true);
        }
      });
      if(!set.length)return;
      $('.cp-scope').onchange=e=>{scope=e.target.value;render();};
      $('.cp-clock').onchange=e=>{clock=e.target.value;render();};
      $('.cp-flow').onchange=e=>{flowUnit=e.target.value;render();};
      $('.cp-variable').onchange=e=>{metric=+e.target.value;render();};
      $('.cp-summary').onclick=()=>{
        const head=[t('方案','Scenario'),t('基准','Baseline'),t('累计口径','Volume source'),t('对齐','Alignment'),t('模拟开始','Simulation start'),t('模拟结束','Simulation end'),t('首个输出','First output'),t('末个输出','Last output'),t('报告步长 (s)','Step (s)'),t('原单位','Original flow units'),t('区间起点','Window from'),t('区间终点','Window to'),t('RPT 总降水 (mm)','RPT rain (mm)'),t('RPT 径流平衡误差 (%)','RPT runoff continuity error (%)'),t('RPT 汇流平衡误差 (%)','RPT routing continuity error (%)')];
        headers.forEach((h,i)=>{head.push(h,columns[i]+t('变化 (%)',' change (%)'));if(i%2)head.push(columns[i]+t('时刻',' time'));});
        const rows=set.map(r=>{
          const s=r.s;
          const vals=[s.title,base.title,info,align,s.rpt.from,s.rpt.to,stamp(s.start),stamp(s.end),s.step,s.flow,r.a<=r.b?formatTime(r.a):'',r.a<=r.b?formatTime(r.b):'',s.rpt.rain,...s.rpt.errors];
          r.data.forEach((v,i)=>{
            vals.push(v,delta(v,reference.data[i]));
            if(i%2)vals.push(formatTime(r.series[[4,11,10][(i-1)/2]].time));
          });
          return vals;
        });
        save('csv','Flowline-comparison',csv([head,...rows]));
      };
      $('.cp-series').onclick=()=>{
        const output=[csv([[t('方案','Scenario'),t('模型时间','Model time'),t('距首个输出 (s)','From first sample (s)'),...fields.map(([k])=>label(k)+' ('+(k===1?'mm/h':k===12?'m³':flowLabel())+')')]])];
        set.forEach(({s,a,b})=>{
          const origin=interval(s)[0];
          for(let i=Math.max(0,Math.ceil((a-origin)/s.step));i<=Math.min(s.n-1,Math.floor((b-origin)/s.step));i++){
            const values=fields.map(([k])=>{
              const v=s.data[k]?.[i];return finite(v)?v*(k===1||k===12?1:qFactor()):null;
            });
            output.push([s.title,stamp(s.start+i*s.step),i*s.step,...values].map(csvCell).join(','));
          }
        });
        save('csv','Flowline-comparison-series',output.join('\r\n'));
      };
      chart(set,align);
    }

    function chart(rows,align) {
      const canvas=$('.cp-canvas');
      let xMin=Infinity,xMax=-Infinity,lo=0,hi=0,count=0;
      const multiplier=scale();
      const traces=rows.map(({s,a,b})=>{
        const origin=interval(s)[0],series=s.data[metric];
        const from=Math.max(0,Math.ceil((a-origin)/s.step)),to=Math.min(s.n-1,Math.floor((b-origin)/s.step));
        const get=i=>series?.[i]*multiplier,x=i=>origin+i*s.step;
        if(from<=to&&series) {
          xMin=Math.min(xMin,x(from));xMax=Math.max(xMax,x(to));
          for(let i=from;i<=to;i++) {
            const v=get(i); if(!finite(v))continue;
            lo=Math.min(lo,v);hi=Math.max(hi,v);count++;
          }
        }
        return {s,origin,from,to,get,x};
      });
      if(!count) {
        canvas.innerHTML=`<div class="cp-empty">${t('区间内没有可用样本。','No samples in the selected interval.')}</div>`;
        $('.cp-svg').disabled=true;return;
      }
      if(hi===lo)hi=1;
      if(xMax===xMin)xMax+=1;
      const txt=(x,y,text,anchor='middle',fill='#61768a')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${fill}">${esc(text)}</text>`;
      const short=x=>clock==='relative'?elapsed(x):stamp(xMin).slice(0,10)===stamp(xMax).slice(0,10)?stamp(x).slice(11):stamp(x).slice(5,16);
      function draw() {
        const W=Math.max(290,canvas.clientWidth),H=Math.max(190,canvas.clientHeight);
        const left=63,right=W-24,top=29,bottom=H-33;
        const X=v=>left+(v-xMin)*(right-left)/(xMax-xMin);
        const Y=v=>bottom-(v-lo)*(bottom-top)/(hi-lo);
        let html=txt(left,15,label(metric)+' · '+units(),'start','#28445b')+txt(right,15,align,'end');
        const nY=Math.max(3,Math.min(6,Math.floor((bottom-top)/38))),nX=Math.max(1,Math.floor((right-left)/124));
        for(let i=0;i<=nY;i++){
          const y=bottom-(bottom-top)*i/nY;
          html+=`<path d="M${left} ${y}H${right}" stroke="#dce6ec" stroke-dasharray="4 3"/>`+txt(left-9,y+4,fmt(lo+(hi-lo)*i/nY,4),'end');
        }
        for(let i=0;i<=nX;i++){
          const x=xMin+(xMax-xMin)*i/nX;
          html+=txt(X(x),bottom+21,short(x),i===0?'start':i===nX?'end':'middle');
        }
        html+=`<path d="M${left} ${Y(0)}H${right}" stroke="#b7c8d2"/>`;
        for(const {s,from,to,get,x} of traces){
          let d='',active=false;
          // Min/max envelope per rendering bucket, preserving the original order.
          const size=Math.max(1,Math.ceil((to-from+1)/(2*W)));
          for(let i=from;i<=to;i+=size) {
            const stop=Math.min(to,i+size-1);
            let low=i,high=i,missing=false;
            for(let k=i;k<=stop;k++){
              const v=get(k);
              if(!finite(v))missing=true;
              if(v<get(low))low=k;
              if(v>get(high))high=k;
            }
            const points=size===1?[i]:missing?Array.from({length:stop-i+1},(_,j)=>i+j):[i,Math.min(low,high),Math.max(low,high),stop];
            for(const k of points){
              const v=get(k);
              if(!finite(v)){active=false;continue;}
              const px=X(x(k)).toFixed(2),py=Y(v).toFixed(2);
              d+=(active?'L':'M')+px+' '+py;active=true;
              if(to-from<18)html+=`<circle cx="${px}" cy="${py}" r="3" fill="${color(s)}"/>`;
            }
          }
          if(d)html+=`<path d="${d}" stroke="${color(s)}" stroke-width="${s.key===baseKey?2.8:2}" fill="none" stroke-linecap="round" stroke-linejoin="round" ${s.key===baseKey&&traces.length>1?'stroke-dasharray="7,3"':''}/>`;
        }
        const svg=(height,view,body)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${height}" viewBox="${view}" font-family="Segoe UI,Microsoft YaHei UI,sans-serif" font-size="11.5">${body}</svg>`;
        canvas.innerHTML=svg(H,`0 0 ${W} ${H}`,html+'<path class="cp-cross" stroke="#657d8e" stroke-dasharray="4 3"/>')+'<div class="cp-tip" hidden></div>';
        const pop=canvas.querySelector('.cp-tip'),cross=canvas.querySelector('.cp-cross');
        canvas.onpointerleave=()=>{pop.hidden=true;cross.setAttribute('d','');};
        canvas.onpointermove=e=>{
          const r=canvas.getBoundingClientRect(),u=(e.clientX-r.left)/r.width*W;
          const pos=Math.min(right,Math.max(u,left)),v=xMin+(pos-left)/(right-left)*(xMax-xMin);
          cross.setAttribute('d',`M${pos} ${top}V${bottom}`);
          pop.innerHTML=`<b>${units()}</b>`+traces.map(({s,origin,from,to,get,x})=>{
            const i=Math.round((v-origin)/s.step),ok=v>=x(from)&&v<=x(to)&&i>=from&&i<=to;
            return `<div>${dot(color(s))}${esc(s.title)} · ${ok?formatTime(x(i))+' · '+fmt(get(i),6):'—'}</div>`;
          }).join('');
          pop.hidden=false;
          pop.style.left=Math.max(0,Math.min(W-pop.offsetWidth,pos+14+pop.offsetWidth>W?pos-14-pop.offsetWidth:pos+14))+'px';
          pop.style.top=Math.max(0,Math.min(top,H-pop.offsetHeight))+'px';
        };
        $('.cp-svg').onclick=()=>{
          const extra=traces.length*20+49;
          const styles=`<rect x="0" y="-${extra}" width="${W}" height="${H+extra}" fill="#fff"/>`;
          const legend=txt(15,22-extra,label(metric)+' · '+units()+'  /  '+formatTime(xMin)+' — '+formatTime(xMax),'start','#193449')+
            traces.map(({s},i)=>txt(15,43-extra+i*20,'● '+s.title+(s.key===baseKey?t('  ·  基准','  ·  Baseline'):''),'start',color(s))).join('');
          save('svg','Flowline-comparison',svg(H+extra,`0 -${extra} ${W} ${H+extra}`,styles+legend+html));
        };
      }
      observer=new ResizeObserver(draw);observer.observe(canvas);draw();
    }
    render();
    if(meta) {
      const found=pinned.find(s=>s.key===keyOf(meta));
      const fetch=found?Promise.resolve(found):capture(meta,report,api,name,t);
      fetch.then(s=>{current=s;}).catch(e=>{problem=e.message||String(e);}).finally(()=>{loading=false;render();});
    }
    return {destroy(){disposed=true;observer?.disconnect();dom.remove();}};
  }
  async function keepCurrent(meta,report,api,name,t){
    if(!meta?.job)return false;
    const found=pinned.find(s=>s.key===keyOf(meta));
    if(found){baseKey=found.key;return true}
    if(pinned.length>=maxSaved)throw Error(t('已保存八个方案，请先在方案对比页腾出位置。','Eight saved scenarios. Remove a pin in Compare first.'));
    const snap=await capture(meta,report,api,name,t);
    snap.color=colors.slice(0,maxSaved).find(c=>!pinned.some(s=>s.color===c));
    let n=1,orig=snap.title;
    while(pinned.some(s=>s.title===snap.title))snap.title=orig+' ('+(++n)+')';
    pinned.push(snap);baseKey=snap.key;return true
  }
  function archive(){
    const local=pinned.filter(p=>p.job);
    return {locked:local.map(p=>({title:p.title,job:p.job,hidden:hidden.has(p.key)})),
      base:local.findIndex(p=>p.key===baseKey),display:{metric,clock,scope,flowUnit},
      external:pinned.length-local.length}
  }
  async function rebuild(r,series,title){
    const snap=await capture(r.meta,r.report,async(k,a)=>series[a.var],title,tr);
    snap.title=title;return snap
  }
  function restore(rows,base,descriptions,display){
    pinned.length=0;hidden.clear();
    rows.forEach((p,i)=>{
      p.color=colors[i];pinned.push(p);
      if(descriptions[i].hidden&&i!==base)hidden.add(p.key)
    });
    baseKey=rows[base]?.key??rows[0]?.key??null;
    ({metric,clock,scope,flowUnit}=display)
  }
  window.Compare={mount,keepCurrent,archive,rebuild,restore,count:()=>pinned.length,baseline:()=>{
    const b=pinned.find(s=>s.key===baseKey);
    return b&&b.job?{job:b.job,title:b.title}:null;
  }};
})();
