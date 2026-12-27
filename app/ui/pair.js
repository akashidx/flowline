/* Same renderer in the offline file and the native comparison dialog. */
window.FlowPair=function(host,data,language='zh',standalone=false,initial={}){
 if(standalone&&data.bookmark){
    initial={id:data.bookmark.id,index:data.bookmark.report-1,mode:data.bookmark.mode,time:true};
 }
 const rows=data.rows, all=rows.length, changed=rows.filter(r=>r.a!==r.b);
 const text=str=>String(str??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
 const n=(x,d=2)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:d});
 const sign=(x,d=2)=>Math.abs(x)>0&&Math.abs(x)<.5*10**-d?(x>0?'+':'−')+'<'+(1/10**d):((x>0?'+':x<0?'−':'')+n(Math.abs(x),d));
 const q=s=>host.querySelector(s), many=s=>Array.from(host.querySelectorAll(s));
 const t=(zh,en)=>language==='zh'?zh:en;
 const key=(tag,label)=>`<button type="button" data-cmd="${tag}">${label}</button>`;
 const unit=text(data.flow);
 let selection=0,cut=Math.min(90,Math.max(10,Math.round(rows[0].x*100))),mode=data.sameScale?'swipe':'b',filter=true,query='',limit=100,pointer=null;
 let labels='delta',observer=null,timeline=null,timeView=false,step=initial.index,ts=initial;
 const initialIndex=rows.findIndex(r=>r.id===initial.id);
 if(initialIndex!==-1){selection=initialIndex;if(rows[selection].a===rows[selection].b)filter=false}
 const difference=(i,r)=>timeView?data.series.zones[r.id][1][step]-data.series.zones[r.id][0][step]:r.qb-r.qa;
 function cursor(i){
   step=i;
   if(!timeView)return;
   for(const b of many('.pf-row')){
     const k=+b.dataset.index,x=difference(k,rows[k]),s=b.lastElementChild;
     s.classList.toggle('plus',x>0);s.textContent=sign(x);
   }
 }
 function showTime(enable){
   timeView=enable;
   host.dispatchEvent(new CustomEvent('viewmode',{detail:{time:enable}}));
   const frame=q('.pf-frame'),panel=q('.pt'),button=q('[data-cmd=time]');
   frame.hidden=enable;panel.hidden=!enable;
   button.setAttribute('aria-pressed',enable);
   button.textContent=enable?t('轴测对照','Axonometric'):t('同步时刻','Time series');
   q('.pf-columns span:last-child').textContent=(enable?t('此刻','Now'):t('峰值','Peak'))+' · '+data.flow;
   q('.pf-foot').textContent=enable?t('表中为 B 减 A。此刻取同一报告步，局地峰值仍按各区全时段统计。','Table shows B minus A at this report. Local peaks use the entire period.'):t('表中变化量为 B 减 A。各区峰值可能发生在不同时刻。','Changes use B minus A. Local peaks can occur at different times.');
   if(enable){
     if(!timeline)timeline=PairTime(panel,{v:data.series,rows,t,n,text,sign,unit,choose,onTime:cursor,state:ts});
     timeline.pick(selection);
   }else{timeline?.stop();dimensions()}
   list();
 }
 function markerText(idx){
    const x=rows[idx];
    return labels==='id'?text(x.id):labels==='delta'?sign(x.b-x.a,2):sign(x.qb-x.qa);
 }
 function describe(i){
    const x=rows[i];
    return `${text(x.id)} · ${n(x.a,6)}% → ${n(x.b,6)}% · ${n(x.qa,4)} → ${n(x.qb,4)} ${unit}`;
 }
 function info(){
   const x=rows[selection],d=x.qb-x.qa;
   const report=(title,l,r,st,cls)=>`<div class="pf-line"><b>${title}</b><strong>${l} <i>→</i> ${r}</strong><em class="${cls}">${st}</em></div>`;
   q('.pf-detail').innerHTML=`<div class="pf-zone"><span>${text(x.id)}</span><small>${x.id===x.model?t('汇水分区','Catchment'):text(x.model)}</small></div>
    ${report(t('不透水率','Impervious'),n(x.a,3)+'%',n(x.b,3)+'%',sign(x.b-x.a,3)+t(' 个百分点',' pp'),x.b>x.a?'plus':'')}
    ${report(t('局地峰值','Local peak')+' · '+unit,n(x.qa),n(x.qb),sign(d),d>0?'plus':'')}
    <div class="pf-audit"><span>${t('扣除 LID 后','Area outside LID')}<b>${n(x.nonlid_m2)} m²</b></span><span>${t('不透水面积','Impervious area')}<b>${sign(-x.removed)} m²</b></span></div>`;
 }
 function list(){
   const needle=query.trim().toLocaleLowerCase();
   let count=0,html='';
   rows.forEach((x,i)=>{
     if((filter&&x.a===x.b)||needle&&![x.id,x.model].some(v=>v.toLocaleLowerCase().includes(needle)))return;
     if(++count>limit)return;
     const delta=difference(i,x);
     html+=`<button type="button" class="pf-row" data-index="${i}" title="${describe(i)}" aria-pressed="${i===selection}">
      <b>${text(x.id)}</b><span class="${x.removed<0?'plus':''}">${sign(-x.removed)}</span>
      <span class="${delta>0?'plus':''}">${sign(delta)}</span></button>`;
   });
   q('.pf-list').innerHTML=(html||`<p>${t('没有符合条件的分区','No matches')}</p>`)+(count>limit?key('more',t('显示更多','More')):'');
   q('.pf-count').textContent=n(count)+' / '+all;
   q('[data-cmd=changed]').setAttribute('aria-pressed',filter);
   q('[data-cmd=all]').setAttribute('aria-pressed',!filter);
 }
 function pins(){
   const field=q('.pf-img');if(!field)return;
   const width=field.clientWidth,height=field.clientHeight;
   if(!width||!height)return;
   const used=[],html=[];
   const order=[selection,...rows.map((r,i)=>i).filter(i=>i!==selection)];
   for(const i of order){
      const x=rows[i],active=i===selection;
      if(!active && (filter&&x.a===x.b || labels==='off'))continue;
      const label=labels==='off'?text(x.id):markerText(i);
      const id=labels==='off'||labels==='id'?'':`<em>${text(x.id)}</em>`;
      const bx=x.x*width,by=x.y*height;
      const size=Math.min(116,Math.max(38,(id?Math.min(x.id.length,5)*7+19:0)+14+7*label.length));
      const left=Math.max(size/2,Math.min(width-size/2,bx)),top=Math.max(14,Math.min(height-14,by));
      if(!active && used.some(p=>Math.abs(p.top-top)<28&&Math.abs(p.left-left)<(p.size+size)/2+4))continue;
      if(used.length>120)break;
      used.push({left,top,size});
      html.push(`<button type="button" aria-pressed="${active}" style="left:${left}px;top:${top}px" class="pf-pin ${x.a===x.b?'same':''}" data-index="${i}" aria-label="${describe(i)}" title="${describe(i)}">${id}<b>${label}</b></button>`);
   }
   q('.pf-pins').innerHTML=html.join('');
 }
 function dimensions(){
    const box=q('.pf-stage');if(!box||!box.clientWidth)return;
    const ratio=data.width/data.height;
    const w=Math.min(box.clientWidth-12,(box.clientHeight-8)*ratio);
    q('.pf-img').style.width=Math.max(w,1)+'px';pins();
 }
 function legend(){
    const scale=mode==='b'?data.scaleRight:data.scale;
    q('.pf-legend').innerHTML=`<b>${t('分区峰值','Local peaks')} · ${unit}</b><span>${n(scale.min,4)}</span><div>${scale.colors.map(c=>`<i style="background:${/^#[a-fA-F\d]{6}$/.test(c)?c:'#aaa'}"></i>`).join('')}</div><span>${n(scale.max,4)}</span>`;
 }
 function position(){
    const v=mode==='a'?100:mode==='b'?0:cut;
    q('.pf-img').style.setProperty('--cut',v+'%');
    q('.pf-divider').hidden=mode!=='swipe';
    q('.pf-range').hidden=mode!=='swipe';
    q('.pf-hint').hidden=mode==='swipe';
    q('.pf-range input').value=String(cut);
    q('.pf-frame').dataset.mode=mode;
    many('[data-mode-btn]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.modeBtn===mode));
 }
 function choose(i){
   selection=i;
   if(timeView){
      if(query&&![rows[i].id,rows[i].model].some(v=>v.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))){q('.pf-filter input').value=query='';list()}
      if(filter&&rows[i].a===rows[i].b){filter=false;list()}
      timeline.pick(selection);
   }
   if(mode==='swipe'){cut=Math.min(94,Math.max(6,Math.round(rows[i].x*100)));position()}
   many('.pf-row').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.index===i));
   info();pins();
 }
 function build(){
   if(timeline){ts=timeline.state();timeline.stop();timeline=null}
   if(standalone)document.documentElement.lang=language==='zh'?'zh-CN':'en';
   host.classList.add('pf');
   const dec=data.removed>=0;
   const names=['A','B'].map((s,i)=>`<button type="button" data-mode-btn="${s.toLowerCase()}" title="${text(data.names[i])} · ${text(data.inputs[i])}">${s}<small>${text(data.inputs[i])}</small></button>`);
   host.innerHTML=`<div class="pf-layout">
    <div class="pf-body"><header class="pf-head"><div><strong>${t('场地改造对照','Site design comparison')}</strong>
    <div class="pf-origin" dir="auto">A　${text(data.names[0])}　→　B　${text(data.names[1])}</div></div>
    <div class="pf-buttons">${data.series?key('time',''):''}${key('method',t('计算口径','Method'))}${standalone?key('language',t('English','中文')):''}</div></header>
    <div class="pf-frame">
      <div class="pf-mode">${names[0]}${data.sameScale?`<button type="button" data-mode-btn="swipe">${t('滑动对照','Swipe')}</button>`:''}${names[1]}</div>
      <div class="pf-stage"><div class="pf-img" style="aspect-ratio:${data.width}/${data.height}">
       <img class="pf-b" alt="B" draggable="false"><img class="pf-a" alt="A" draggable="false">
       <div class="pf-divider"><i>◂ ▸</i></div><div class="pf-pins"></div>
      </div></div>
      <div class="pf-range"><b>A</b><input type="range" min="0" max="100" aria-label="${t('滑动对照位置','Swipe position')}"><b>B</b></div>
      <div class="pf-hint">${data.sameScale?t('切到滑动对照，拖动竖线查看变化。','Select Swipe and drag the divider.'):t('两版色标范围不同，请分别查值。','Scale ranges differ. Inspect each version separately.')}</div>
      <div class="pf-caption"><div class="pf-legend"></div>
       <select class="pf-layer" aria-label="${t('标注内容','Labels')}"><option value="delta">${t('不透水率变化 · 百分点','Impervious change · pp')}</option>
       <option value="peak">${t('峰值变化','Peak change')} · ${unit}</option><option value="id">${t('分区编号','Zone IDs')}</option><option value="off">${t('仅选中项','Selection only')}</option></select></div>
    </div><div class="pt" hidden></div></div>
    <aside class="pf-right">
     <section class="pf-metric">
      <div>${dec?t('不透水面积净减少','Net impervious area removed'):t('不透水面积净增加','Net impervious area added')}<b>${changed.length} / ${all} ${t('区调整','changed')}</b></div>
      <strong>${n(Math.abs(data.removed))} <small>m²</small></strong>
      <p>${t('加权不透水率','Weighted imperviousness')}　${n(data.weighted[0],3)}% → ${n(data.weighted[1],3)}%</p>
     </section>
     <section class="pf-detail" aria-live="polite"></section>
     <section class="pf-guide"><div class="pf-filter">${key('changed',t('仅改动','Changed'))}${key('all',t('全部','All'))}
       <input type="search" placeholder="${t('查找分区','Find zone')}" aria-label="${t('查找分区','Find zone')}"><span class="pf-count"></span></div>
     <div class="pf-columns"><span>${t('分区','Zone')}</span><span>${t('不透水面积','Impervious')} · m²</span><span>${t('峰值','Peak')} · ${unit}</span></div></section>
     <div class="pf-list"></div>
     <div class="pf-foot">${t('表中变化量为 B 减 A。各区峰值可能发生在不同时刻。','Changes use B minus A. Local peaks can occur at different times.')}</div>
    </aside>
    <section class="pf-notes" hidden><div><h3>${t('计算与图例','Reading this comparison')}</h3>
      <p>A　${text(data.inputs[0])} · ${text(data.names[0])}<br>B　${text(data.inputs[1])} · ${text(data.names[1])}</p>
      ${data.notes.map(pair=>`<p>${text(t(...pair))}</p>`).join('')}
      <p>${t('表格与标注采用 B 减 A，按不透水面积变化的绝对值排序。设施、植物和标记是示意位置。密集区域会隐藏部分标注，请用列表逐区查看。','Table and labels show B minus A, ranked by absolute change in impervious area. Markers and planting are illustrative. Select a row to locate hidden labels.')}</p>
      <p>${t('两份出图的原始对照基准可能不同。本页只比较所选 A、B 的模拟值。','The posters may refer to different baselines. Only the selected simulations are compared here.')}</p>
      ${data.series?`<p>${t('同步时刻采用两份 SWMM 输出的逐步系统径流与各区径流。色阶按全部时刻固定，绿色表示同刻径流减少，橙色表示增加。峰时按钮定位最早的最大值。两张过程线的纵轴独立。','Time series use SWMM system and catchment runoff at each saved report. Fixed scales span all steps. In B − A, green is lower and orange higher. Peak buttons find the first maximum. Each graph uses its own vertical axis.')}</p>`:''}
      ${key('close',t('返回对照','Back to comparison'))}</div></section>
    </div>`;
   q('.pf-a').src=data.images[0];q('.pf-b').src=data.images[1];
   q('.pf-layer').value=labels;q('.pf-filter input').value=query;
   legend();list();info();position();
   if(observer)observer.disconnect();
   observer=new ResizeObserver(dimensions);observer.observe(q('.pf-stage'));dimensions();
   q('.pf-layer').onchange=e=>{labels=e.target.value;pins()};
   q('.pf-filter input').oninput=e=>{query=e.target.value;limit=100;list()};
   q('.pf-range input').oninput=e=>{cut=+e.target.value;position()};
   const stage=q('.pf-stage');
   function move(e){
     if(pointer!==e.pointerId)return;
     const rect=q('.pf-img').getBoundingClientRect();
     cut=Math.max(0,Math.min(100,Math.round(100*(e.clientX-rect.x)/rect.width)));position();
   }
   stage.onpointerdown=e=>{
     if(e.target.closest('button')||e.button!==0||mode!=='swipe'||pointer!==null)return;
     pointer=e.pointerId;stage.setPointerCapture(pointer);move(e);
   };
   stage.onpointermove=move;
   stage.onlostpointercapture=()=>{pointer=null};
   if(data.series)showTime(timeView||initial.time===true);
   initial={};
 }
 const hide=()=>{q('.pf-notes').hidden=true;q('[data-cmd=method]').focus()};
 function click(e){
   const b=e.target.closest('button');if(!b)return;
   if(b.dataset.index!==undefined){
     const focused=b.classList.contains('pf-pin')&&e.detail===0;
     choose(Number(b.dataset.index));
     if(focused)q('.pf-pin[aria-pressed=true]')?.focus({preventScroll:true});
     return;
   }
   if(b.dataset.modeBtn){mode=b.dataset.modeBtn;position();legend();return}
   switch(b.dataset.cmd){
     case 'time':showTime(!timeView);break;
     case 'language':language=language==='zh'?'en':'zh';build();break;
     case 'changed':case 'all':filter=b.dataset.cmd==='changed';limit=100;
       if(filter&&rows[selection].a===rows[selection].b)choose(0);
       list();pins();break;
     case 'more':limit+=100;list();break;
     case 'method':timeline?.stop();q('.pf-notes').hidden=false;q('[data-cmd=close]').focus();break;
     case 'close':hide();break;
   }
 }
 function handle(e){
    if(!q('.pf-notes').hidden){
       if(e.key==='Escape'){e.stopPropagation();e.preventDefault();hide()}
       if(e.key==='Tab'){e.preventDefault();q('[data-cmd=close]').focus()}
    }
 }
 build();host.addEventListener('click',click);host.addEventListener('keydown',handle);
 const unmount=()=>{timeline?.stop();observer.disconnect();host.removeEventListener('click',click);host.removeEventListener('keydown',handle);host.classList.remove('pf');host.replaceChildren()};
 unmount.pick=()=>{timeline?.stop();return {id:rows[selection].id,time:timeView,...(timeView?timeline.state():{})}};
 return unmount;
};
