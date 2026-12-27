/* The source storm is always paired with its own reference. */
window.StormSweep=(()=>{
 const t=(a,b)=>tr(a,b);
 const form=v=>Number(v).toLocaleString('en-US',{maximumFractionDigits:3,minimumFractionDigits:3});
 const fmt=(n,p=2)=>n==null?'—':Number(n).toLocaleString('en-US',{minimumFractionDigits:p,maximumFractionDigits:p});
 const labels=()=>({record:t('工程原雨','Project rain'),reverse:t('时序逆转','Reverse'),front:t('前峰递减','Early peak'),back:t('后峰递增','Late peak'),flat:t('均匀分配','Uniform'),high:t('雨强 +25%','Intensity +25%'),low:t('雨强 −25%','Intensity −25%'),custom:t('另载雨量','Imported rain')});
 const codes=['reverse','front','back','flat','high','low'];
 const values=(a,k)=>{
    if(k==='reverse')return a.slice().reverse();
    if(k==='front'||k==='back')return a.slice().sort((x,y)=>k==='front'?y-x:x-y);
    if(k==='flat')return Array(a.length).fill(a.reduce((x,y)=>x+y,0)/a.length);
    return a.map(x=>x*(k==='high'?1.25:k==='low'?.75:1));
 };
 function bars(v,maximum){
    const n=Math.min(v.length,40),w=140/n;
    let html='<svg viewBox="0 0 140 38" preserveAspectRatio="none" aria-hidden="true">';
    for(let i=0;i<n;i++){
       const span=v.slice(Math.floor(v.length*i/n),Math.floor(v.length*(i+1)/n));
       const z=span.reduce((a,b)=>Math.max(a,b),0),y=35*z/(maximum||1);
       html+='<rect x="'+(w*i)+'" y="'+(37-y)+'" width="'+Math.max(1,w-1.25)+'" height="'+y+'" fill="'+(z===maximum?'#153e66':'#58959c')+'"/>';
    }
    return html+'<path d="M0 37 H140" stroke="#bed4d0"/></svg>';
 }
 // A hidden or background WebView can defer the close event past the next
 // search. Retire this dialog synchronously so a previous ticket cannot be targeted.
 function dismiss(d){d.close();d.remove()}
 function shell(title,subtitle){
    const d=document.createElement('dialog');d.className='ss58';d.id='sweepDialog';d.setAttribute('aria-labelledby','ssTitle');
    d.innerHTML='<header><div><small>FLOWLINE　 /　 STORM SERIES</small><h2 id="ssTitle">'+title+'</h2></div><p>'+subtitle+'</p><button type="button" data-ss="close" aria-label="'+t('关闭','Close')+'">×</button></header><section></section><footer></footer>';
    document.body.appendChild(d);
    d.addEventListener('close',()=>d.remove(),{once:true});
    d.oncancel=e=>{e.preventDefault();dismiss(d)};
    d.querySelector('[data-ss=close]').onclick=()=>dismiss(d);
    return d
 }
 const extra=s=>s?.grid?s.grid-1:(s?.codes?.length||0)+(s?.custom?1:0);
 const button=(k,name,prim=false)=>'<button type="button" data-ss="'+k+'" class="'+(prim?'ss-key':'')+'">'+name+'</button>';
 function configure(profile,error,state,send,onset,safeMsg){
    const names=labels(),d=shell(t('选择对照降雨','Compare storms'),t('保持管网、汇水区和改造范围不变。每场都单独模拟现状与候选。','Each storm uses the same site, network and footprints, with a separate reference run.'));
    const el=q=>d.querySelector(q),box=el('section'),foot=el('footer');
    if(!profile){
       box.innerHTML='<div class="ss-block"><b>'+t('当前工程无法换雨','The project cannot be paired')+'</b><p>'+esc(safeMsg(error))+'</p><p>'+t('可使用单场试算。多场比较请先准备单雨量计、等间隔的内置序列，报告间隔不得超过雨量间隔。','Single-storm design is still available. For a sweep, use one gage with regular embedded data and a report interval no longer than the rain interval.')+'</p></div>';
       foot.innerHTML=button('back',t('返回条件','Back'),true);el('[data-ss=back]').onclick=()=>dismiss(d);d.showModal();return
    }
    let chosen=new Set(state.sweep?.codes||[]),custom=state.sweep?.custom||null;
    const a=profile.values,step=profile.step_s/60;
    d.classList.add('ss-setup');
    box.innerHTML='<div class="ss-ref"><b>'+esc(profile.gage)+'　/　'+esc(profile.series)+'</b><span>'+esc(profile.start.replace('T',' '))+'　 ·　'+a.length+' × '+step+' min</span><strong>'+form(profile.rain_mm)+' mm</strong></div>'+
        '<div class="ss-grid"></div><div class="ss-import">'+button('import',t('更换 CSV','Replace CSV'))+
        '<span>'+t('UTF-8 表头 minute,mm_h（雨强）或 minute,mm（时段量）。首列从 0 起，每 ', 'UTF-8 header minute,mm_h (intensity) or minute,mm (depth). Start at 0. Use ')+step+t(' 分钟一行，共 ',' min, ')+a.length+t(' 行，替换同一时间窗。',' rows, same window.')+'</span></div>'+
        '<p role="alert" class="ss-err" hidden></p><div class="ss-notes">'+t('逆转、前峰、后峰和均匀分配保持总量。合成雨型只供敏感性分析，不代表当地实测、重现期或达标概率。','First four variations preserve rainfall depth. Synthetic patterns are sensitivity tests, not observations or return periods.')+
        (a.length>40?t(' 缩图按时段分组取最大值。',' Symbols show interval maxima.'):'')+
        (profile.coarse_rain?t(' 雨量间隔较大，不能据此推断短时暴雨峰值。',' Coarse rainfall can miss short peaks.'):'')+
        '</div>';
    if(profile.site_window){
      const m=profile.site_window.mode;
      el('.ss-import span').textContent=t('使用 minute,mm 或 minute,mm_h，从 0 起，','Use minute,mm or minute,mm_h from zero. ')+step+t(' 分钟一行，共 ',' min each, ')+a.length+t(' 行。保留无雨时段，不加结束行。',' rows including dry intervals. No end row.')+
         (m==='OFFSET'?'':m==='END'?t(' time 按原表的时段结束时刻。',' time follows the original interval ends.'):t(' time 按原表的时段开始时刻。',' time follows the original interval starts.'))
    }
    foot.innerHTML=button('single',t('仅用原雨','Project rain only'))+button('all',t('选全部变体','All variations'))+
         '<span class="ss-count"></span>'+button('apply',t('应用条件','Apply'),true);
    function settings(){return {codes:codes.filter(k=>chosen.has(k)),custom}}
    function refresh(){
       const n=extra(settings())+1;
       el('.ss-count').textContent=n+t(' 场　·　最多 ',' storms · up to ')+n*(1+state.trials*((+state.rg)+(+state.dep)+(+state.mix)))+t(' 次模拟',' runs')
    }
    function display(){
       const v=[{code:'record',values:a},...codes.map(code=>({code,values:values(a,code)}))];
       if(custom)v.push({code:'custom',values:custom.values});
       const max=v.reduce((x,r)=>r.values.reduce((a,b)=>Math.max(a,b),x),0);
       el('.ss-grid').innerHTML=v.map(r=>{
           const c=r.code,depth=r.values.reduce((x,y)=>x+y,0)*step/60;
           return '<label class="ss-item"><input type="checkbox" value="'+c+'" '+(c==='record'?'checked disabled':c==='custom'||chosen.has(c)?'checked':'')+'><span><b>'+esc(c==='custom'?custom.name:names[c])+'</b><small>'+form(depth)+' mm</small></span>'+bars(r.values,max)+'</label>'
       }).join('');
       el('[data-ss=import]').hidden=!custom;
       if(!custom){
         el('.ss-grid').insertAdjacentHTML('beforeend','<button type="button" class="ss-slot">＋　'+t('从 CSV 添加雨型','Add storm from CSV')+'</button>');
         el('.ss-slot').onclick=()=>el('[data-ss=import]').click()
       }
       el('.ss-grid').onchange=e=>{
          const c=e.target.value;
          if(c==='custom'){custom=null;display()}
          else if(e.target.checked)chosen.add(c);else chosen.delete(c);
          refresh()
       };
       refresh()
    }
    el('[data-ss=import]').onclick=async e=>{
       const busy=e.currentTarget;busy.disabled=true;const msg=el('.ss-err');msg.hidden=true;
       try{const next=await send('stormCSV');if(next){custom=next;display()}}
       catch(e){msg.textContent=safeMsg(e);msg.hidden=false;msg.scrollIntoView({block:'nearest'})}
       finally{busy.disabled=false}
    };
    el('[data-ss=all]').onclick=()=>{chosen=new Set(codes);display()};
    const done=s=>{state.sweep=s;state.proof=null;dismiss(d);onset()};
    el('[data-ss=single]').onclick=()=>done(null);
    el('[data-ss=apply]').onclick=()=>done(extra(settings())?settings():null);
    display();d.showModal()
 }
 function inspect(p,index,select,save,kind,units,openBoard){
    const s=p.storms,names=labels(),eligible=s.count>0;
    const title=eligible?t('逐场核对入选方案','Check shortlisted layouts'):t('没有全场达标的方案','No layout passed every storm');
    const d=shell(title,s.events.length+t(' 场降雨　·　',' storms　·　')+s.completed+' / '+s.expected+t(' 组成对计算　·　',' paired results　·　')+s.count+t(' 案全场通过',' passed all storms'));
    const el=q=>d.querySelector(q),box=el('section'),foot=el('footer');
    const maximum=s.events.reduce((x,r)=>r.values.reduce((a,b)=>Math.max(a,b),x),0);
    const grid=!!s.events[0]?.grid;
    const surface=p.hydraulic?.audit?.warnings?.some(w=>w.code==='routing_off');
    const name=e=>e.grid?e.grid.label.slice(5,13).replace('T',' ')+'h':e.code==='custom'?e.name:names[e.code],unit=units(s.flow);
    const reason=code=>({ok:t('通过','Pass'),target:t('未达目标','Target missed'),worse:t('径流增大','Runoff up'),
      flooding:t('溢流核查','Flood check'),no_gain:t('无明确改善','No clear gain')})[code]||t('计算缺失','Unavailable');
    const cap=t('每格显示削峰率与减量下限','Each cell shows peak reduction and lower volume bound')+
           t('　·　目标 ','　·　Targets ')+Number(s.goal.peak_pct)+'% / '+Number(s.goal.volume_pct)+'%';
    const intro=eligible?t('点击任一格查看该场现状与方案。','Choose a result for the paired values.'):t('下列方案仅用于排查，不能采用。','These layouts are diagnostic only.');
    d.classList.add('ss-results');
    const one=s.options.length===1;
    if(one)d.classList.add('ss-one');
    function metric(o,c){
       if(!c)return '—';
       const detail=key=>{
          const same=o.cells.some(z=>z&&z!==c&&Math.abs(z[key]-c[key])>1e-9&&form(z[key])===form(c[key]));
          return same?fmt(c[key],4):form(c[key])
       };
       if(!one)return detail('peak_pct')+'%　/　'+detail('lower_pct')+'%';
       const datum=(k,w)=>{
          const min=Math.abs(o[w]-c[k])<1e-10;
          const mx=Math.max(...o.cells.map(x=>x?.[k]??0),1e-9);
          return '<span class="ss-val'+(min?' ss-worst':'')+'"><i style="--ratio:'+Math.max(0,c[k]*100/mx)+'%"></i>'+form(c[k])+'%'+(min?' ↓':'')+'</span>'
       };
       return datum('peak_pct','worst_peak_pct')+datum('lower_pct','worst_lower_pct')
    }
    let column=Math.min(index,s.options.length-1),row=0;
    box.innerHTML='<main><div class="ss-lead">'+cap+'</div><div class="ss-scroll"><table><thead><tr><th>'+t('场次与雨量','Storm & depth')+'</th>'+
       s.options.map((o,i)=>'<th><b>0'+(i+1)+'　'+kind(o.kind)+'</b><small>'+fmt(o.area_m2)+' m²</small>'+(one?'<div class="ss-labels"><span>'+t('削峰率','Peak reduction')+'</span><span>'+t('减量下限','Volume lower bound')+'</span></div>':'')+'</th>').join('')+
       '</tr></thead><tbody>'+s.events.map((e,i)=>'<tr><th><div>'+bars(e.values,maximum)+'<span><b>'+esc(name(e))+'</b><small>'+form(s.references[i].rain_mm)+' mm</small></span></div></th>'+
       s.options.map((o,j)=>{
         const c=o.cells[i],ok=c?.pass_goal;
         return '<td><button type="button" data-cell="'+i+'-'+j+'" class="'+(ok?'ss-yes':!c?.clear?'ss-danger':'ss-mid')+'"><strong>'+metric(o,c)+'</strong><small>'+reason(c?.reason)+'</small></button></td>'
       }).join('')+'</tr>').join('')+'</tbody></table></div><div class="ss-notes">'+intro+(one?t(' ↓ 为各列最低值。条长按各列最大值缩放。',' ↓ marks minima. Bars scale to each column maximum.'):'')+' '+(grid?t('2025 格点再分析 · UTC+8。每场独立初始化，小时降雨会平滑短时峰值。减量下限仅考虑报告舍入。','2025 grid · UTC+8. Each event starts independently. Hourly data smooth peaks. Bounds cover report rounding only.'):t('合成变体用于敏感性分析，不表示重现期。减量下限只考虑报告舍入。','Synthetic variations have no assigned return period. The lower bound accounts for report rounding only.'))+'</div></main><aside></aside>';
    foot.innerHTML=button('back',eligible?t('回到地图','Back to map'):t('调整条件','Edit limits'))+
         '<span class="ss-count">'+s.frontier.length+t(' 个跨场次非劣解',' non-dominated across storms')+'</span>'+
         (grid&&eligible&&openBoard?button('board',t('综合展板','Overview')):'')+
         button('focus',t('按节点优化','Design for node'))+
         button('save',eligible?t('导出全套','Export set'):t('导出诊断','Export checks'),!eligible)+
         (eligible?button('show',t('定位到方案','Show on map'),true):'');
    if(surface){
       el('[data-ss=focus]').hidden=true;
       el('.ss-notes').insertAdjacentHTML('beforebegin','<p class="sw-surface">'+t('这里只算地表径流。要查哪里冒水，请在场地页把分区接入已有管网，核对接入点和高程再算。','Surface runoff only. To review flooding, connect the site to a drainage network and check node levels.')+'</p>');
    }
    if(grid&&eligible){
       if(el('[data-ss=board]'))el('[data-ss=board]').onclick=e=>openBoard(e.currentTarget);
       box.querySelector('.ss-scroll').insertAdjacentHTML('beforeend','<section id="hsParts"></section>');
    }
    function pieces(id){
       const target=el('#hsParts');if(!target)return;
       const choice=p.options.find(o=>o.score.id===id);
       if(!choice){target.replaceChildren();return}
       const parts=choice.layout.rows.flatMap(row=>row.parts.map(z=>[row.id,z.area_m2])).sort((a,b)=>a[1]-b[1]);
       const min=parts[0],max=parts[parts.length-1];
       const bound=p.min_piece_m2||0;
       target.innerHTML='<header><b>'+t('施工前核对','Footprint review')+'</b><span>ID '+esc(id.slice(0,8))+'</span></header>'+
         '<div><span>'+t('涉及分区','Catchments')+'<b>'+choice.layout.rows.length+'</b></span>'+
         '<span>'+t('最小改造块','Smallest patch')+'<b>'+esc(min[0])+' · '+fmt(min[1])+' m²</b></span>'+
         '<span>'+t('最大改造块','Largest patch')+'<b>'+esc(max[0])+' · '+fmt(max[1])+' m²</b></span></div>'+
         '<p>'+t('按图上连续范围核对，单块下限 ','Minimum per mapped patch ')+fmt(bound)+' m²'+
         t('。请复核入口、净宽和维护通道。如有过小地块，可在“调整条件”中提高单块最小面积再算。','. Check inflow, width and access. To exclude small patches, raise the minimum under Edit limits and rerun.')+'</p>'
    }
    function focus(i,j){
       row=i;column=j;
       d.querySelectorAll('[data-cell]').forEach(e=>e.setAttribute('aria-pressed',String(e.dataset.cell===i+'-'+j)));
       const o=s.options[j],k=o.cells[i],b=s.references[i],e=s.events[i];
       const sub=el('aside');pieces(o.id);
       const h='<header><small>0'+(j+1)+'　/　'+kind(o.kind)+'</small><b>'+esc(name(e))+'</b><span>'+reason(k?.reason)+'</span></header>';
       if(!k){sub.innerHTML=h+'<p>'+t('此场未完成，不能认定该候选全场达标。','An incomplete run cannot establish a pass.')+'</p>';return}
       const line=(l,v)=>'<div><span>'+l+'</span><b>'+v+'</b></div>';
       const f=t('径流峰值','Peak runoff'),v=t('地表径流量','Surface runoff');
       const warn=[b.nc_pct,k.nc_pct].some(x=>x>0);
       const item=(l,x,y)=>line(l,fmt(x)+' → '+fmt(y));
       const x=k.node_values?.[0];
       const caution=k.reason==='flooding'?'<p class="ss-alert">'+(x?
         esc(x.id)+'　'+t('节点溢流峰值','Node flood peak')+' '+unit+'<br>'+fmt(x.base?.peak)+' → '+fmt(x.design?.peak)+'<br>'+t('请检查该节点的溢流和积水记录。','Inspect flooding and ponding at this node.') :
         t('检查全程溢流量和保存时刻的溢流峰值。','Check full-run flooding and sampled flood peaks.'))+'</p>':'';
       sub.innerHTML=h+(grid?'<p class="hs-dates">'+esc(e.grid.label.replace('T',' '))+' → '+esc(e.grid.end_exclusive.slice(5).replace('T',' '))+' UTC+8<br>'+e.grid.lon+'°E · '+e.grid.lat+'°N · '+e.grid.tail+t(' h 无雨尾段',' h dry tail')+'</p>':'')+'<div class="ss-data"><b>'+t('本场现状 → 方案','Storm reference → layout')+'</b>'+
         item(f+' · '+unit,b.peak,k.peak)+item(v+' · m³',b.volume_m3,k.volume_m3)+
         line(t('削峰率','Peak reduction'),fmt(k.peak_pct,4)+'%')+
         line(t('减量率','Volume reduction'),fmt(k.volume_pct,4)+'%')+
         line(t('减量下限','Lower bound'),fmt(k.lower_pct,4)+'%')+
         line(t('报告间隔','Report step'),s.report_s+' s')+'</div>'+caution+
         (warn?'<p class="ss-alert">'+t('未收敛计算步','Non-convergent steps')+'　'+fmt(b.nc_pct)+'% → '+fmt(k.nc_pct)+'%<br>'+t('复核汇流步长与管网条件。','Review routing step and network.')+'</p>':'')+
         '<p>'+t('按原始精度判断，不按显示值舍入后判断。阈值附近及微小节点差异需复算核对。','Screening uses unrounded changes. Verify near-threshold results and small node differences.')+'</p>'+
         '<p>'+(grid?t('各场按原始日历重算。无雨尾段不等于充分退水，仍需检查末报。','Original dates. A dry tail does not guarantee complete drainage. Check the final report.'):t('工程原雨来自项目。换雨不改变地表、管网或时间窗。','Project rain comes from the source model. Every run keeps the land, network and time window fixed.'))+'</p>';
       if(surface){sub.scrollTop=0;return}
       const check=document.createElement('button');check.className='ss-station';check.type='button';
       check.textContent=t('复核节点溢流','Check node flooding')+(x?' · '+x.id:'');
       check.onclick=()=>Station.open({text:source,ticket:p.ticket,index:i,choice:o.id},x?.id);
       sub.querySelector('header').append(check);
       sub.scrollTop=0
    }
    el('table').onclick=e=>{
       const b=e.target.closest('[data-cell]');if(b)focus(...b.dataset.cell.split('-').map(Number))
    };
    el('[data-ss=back]').onclick=()=>dismiss(d);
    el('[data-ss=focus]').onclick=()=>NodeDesign.open(p,s.options[column]?.cells[row]?.node_values?.[0]?.id);
    el('[data-ss=save]').onclick=()=>{dismiss(d);save()};
    if(eligible)el('[data-ss=show]').onclick=()=>{dismiss(d);select(s.options[column].id)};
    const first=s.options[column].cells.findIndex(v=>!v?.pass_goal);
    focus(first<0?0:first,column);d.showModal()
 }
 return {configure,inspect,extra}
})();
