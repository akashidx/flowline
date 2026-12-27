/* Neighbourhood view. Only a specific selected cell feeds a project. */
window.FineClimate=(()=>{
 const qtxt=(x,y)=>x.toFixed(2)+'° E　'+y.toFixed(2)+'° N';
 const stamp=v=>v.slice(0,16).replace('T',' ');
 const cells=['#e1f0eb','#c7e6dc','#9cd4c7','#5db9ad','#258e89','#166d73','#16485b'];
 function confirm(d,t){
    const s=d.series;
    const where=`<strong>${qtxt(s.lon,s.lat)}</strong>　·　${d.km.toFixed(2)} km`;
    const msg=d.other?t('使用手动选择的邻格。请确认该格点适用于场地。','Using a manually selected nearby cell. Check it represents the site.'):t('使用包含查询点的格点。','Using the cell containing the search point.');
    return `<p class="${d.other?'wxwarning':''}">${msg}<br>${where}</p>
    <p>CHM_PRE V2.1.1　·　${s.total.toFixed(2)} mm<br>${stamp(s.start)}　—　${stamp(s.end)}　UTC+08<br>${t('只使用 CHM 日量。NASA POWER 仅供对照。','Only CHM daily depths will be used. POWER is for comparison.')}</p>`
 }
 function windowMap(ctx){
    const {d,fmt,t}=ctx;
    const [lo,hi]=d.bounds,r=d.radius,n=2*r+1,ref=d.cells.find(c=>c.id===d.ref);
    const valid=lo!=null,range=valid?hi-lo:0;
    const output=[];
    for(let y=r;y>=-r;--y){
      for(let x=-r;x<=r;++x){
        const c=d.cells.find(p=>p.dx===x&&p.dy===y);
        if(!c){output.push('<i class="fm-off"></i>');continue}
        const swatch=c.complete?(range?Math.min(6,Math.floor(7*(c.total-lo)/range)):3):-1;
        const value=c.complete?c.total>0&&c.total<.5?'<0.5':fmt(c.total,0):'—';
        const label=qtxt(c.lon,c.lat)+'　·　'+(c.complete?fmt(c.total,2)+' mm':t('无资料','No data'));
        output.push(`<button type="button" class="fm-cell ${c.complete?'':'fm-blank'} ${swatch>3?'fm-dark':''} ${c.id===d.ref?'fm-home':''}"
          aria-label="${label}" title="${label}" data-fine="${c.id}" aria-pressed="${c.id===d.id}" tabindex="${c.id===d.id?'0':'-1'}"
          style="--tile:${cells[swatch]||'transparent'}">${value}</button>`);
      }
    }
    const lon=k=>(ref.lon+.1*k).toFixed(2)+'°',lat=k=>(ref.lat+.1*k).toFixed(2)+'°';
    return `<section class="fm-map">
     <div class="fm-head"><h3>${t('周边降水','Nearby rainfall')} <em>mm</em></h3><button id="fineReset" ${d.other?'':'disabled'}>${icon('locate')}${t('查询点','Home cell')}</button></div>
     <div class="fm-frame">
       <div class="fm-long"><span>${lon(-r)}</span><span>${lon(0)} E</span><span>${lon(r)}</span></div>
       <div class="fm-lat"><span>${lat(r)}</span><span>${lat(0)} N</span><span>${lat(-r)}</span></div>
       <div class="fm-grid" role="group" aria-label="${t('方向键移动，回车选择，Esc 回到查询格','Arrows to move, Enter to select, Esc for home cell')}">${output.join('')}</div>
     </div>
     <div class="fm-scale">${valid?`<b>${fmt(lo,1)}</b><i>${(range?cells:[cells[3]]).map(c=>`<span style="background:${c}"></span>`).join('')}</i><b>${fmt(hi,1)}</b>`:''}
     <span class="fm-empty-key"></span>${t('无值','No data')}</div>
     <div class="fm-key">${t('圆点为查询格，橙框为所选格。格内取整，色阶随范围调整。','Dot = query. Outline = selected. Rounded totals, local scale.')}</div>
     <output id="fineHover"></output></section>`
 }
 function chartData(d,mon){
    const a=d.series,groups=new Map();
    a.dates.forEach((day,i)=>{
        const x=d.month?+day.slice(8):+day.slice(5,7);
        if(!groups.has(x))groups.set(x,{id:x,label:d.month?String(x):mon(x),a:0,b:0});
        const g=groups.get(x),v=a.values[i],p=d.pair?.rows[i]?.power;
        g.a=g.a!=null&&v!=null?g.a+v:null;
        g.b=g.b!=null&&p!=null?g.b+p:null;
    });
    return [...groups.values()]
 }
 function rainChart(ctx,groups){
    const {d,t,fmt}=ctx;
    const top=Math.max(1,...groups.flatMap(g=>[g.a||0,g.b||0]));
    const unit=.125*10**Math.floor(Math.log10(top/4));
    const ceiling=Math.ceil(top/(4*unit))*4*unit;
    const tick=[0,.25,.5,.75,1].map(k=>`<i style="bottom:${k*100}%"><span>${fmt(k*ceiling,2)}</span></i>`).join('');
    const bars=groups.map((g,j)=>{
       const title=[g.label,'CHM '+fmt(g.a,2)+' mm','POWER '+fmt(g.b,2)+' mm'].join(' · ');
       const col=(k,kind)=>k==null?`<i class="fm-gap ${kind}"></i>`:`<i class="${kind}" style="height:${100*k/ceiling}%"></i>`;
       return `<button type="button" data-fperiod="${j}" title="${title}" aria-label="${title}">${col(g.a,'fm-a')}${d.pair?col(g.b,'fm-b'):''}<span>${g.label}</span></button>`
    }).join('');
    return `<div class="fm-head"><h3>${d.month?t('逐日降水','Daily depths'):t('逐月降水','Monthly depths')} <em>mm</em></h3>
       <div class="fm-legend"><i class="fm-a"></i>CHM${d.pair?'<i class="fm-b"></i>POWER':''}</div></div>
       <div class="fm-graph ${d.month?'fm-dense':''}">${tick}${bars}</div>
       <div class="fm-read"><output id="fineRead"></output><button id="fineYear" ${d.month?'':'hidden'}>${t('全年','Full year')}</button></div>
       <small>${d.month?t('点选一天查看对应时段。','Select a day to see its window.'):t('点击月份展开日值。','Select a month for daily values.')} ${t('缺测留空。','Gaps are left blank.')}</small>`
 }
 function similar(ctx){
    const {t,d,fmt}=ctx,p=d.pair;
    if(!p)return `<div class="fm-pair"><b>${t('逐时对照不可用','Hourly comparison unavailable')}</b><p>${t('未能读取逐时库。此项不影响所选日量。','The hourly record could not be read. Daily totals are unaffected.')}</p></div>`;
    const diff=p.shared?p.sumCHM-p.sumPower:null;
    return `<div class="fm-pair">
     <div class="fm-head"><h3>${t('相同时段对照','Matched periods')}</h3><span>${p.shared} / ${d.series.days} ${t('日','days')}</span></div>
     <div class="fm-numbers"><div>CHM_PRE<b>${fmt(p.sumCHM,1)}</b></div><div>NASA POWER<b>${fmt(p.sumPower,1)}</b></div>
     <div>${t('差值','CHM − POWER')} <em>mm</em><b>${diff>0?'+':''}${fmt(diff,1)}</b></div></div>
     <p>POWER　${qtxt(p.cellPower[1],p.cellPower[0])}<br>
     ${t('按北京时间前日 20 时至当日 20 时累计，只比两组均有值的整日。','Both use 20:00–20:00 (UTC+08). Only complete days shared by both sources are summed.')}
     ${d.series.first==='2025-01-01'?t('1 月 1 日缺前 4 小时，排除在对照外。','January 1 lacks the first 4 hours and is excluded.'):''}</p>
    </div>`
 }
 function daily(ctx){
    const {d,t,fmt}=ctx,s=d.series,cols=[t('日期标签','Date'),t('起点 · 北京时间','From · UTC+08'),t('终点 · 北京时间','To · UTC+08'),'CHM (mm)','POWER (mm)',t('差值 (mm)','Diff (mm)')];
    const rows=s.dates.map((label,i)=>{
        const start=stamp(i?s.dates[i-1]+'T20:00':s.start),end=label+' 20:00',r=d.pair?.rows[i];
        const vals=[label,start,end,fmt(s.values[i],4),fmt(r?.power,4),fmt(r?.difference,4)];
        return `<tr data-fdate="${i}">${vals.map(v=>`<td>${v}</td>`).join('')}</tr>`
    });
    return `<details class="fm-table"><summary>${t('逐日明细与累计时段','Daily depths and observation windows')}　·　${s.days}</summary><div class="wxtable"><table>
     <thead><tr>${cols.map(v=>`<th>${v}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div></details>`
 }
 function render(ctx){
    const {d,t,fmt,metric,mon,one,root,label,focus,load}=ctx;
    const s=d.series,gs=chartData(d,mon),selected=d.cells.find(c=>c.id===d.id),query=d.cells.find(c=>c.id===d.ref);
    one('#wxcount').textContent='CHM_PRE　·　'+fmt(d.active_cells,0)+' '+t('个有效格点','active cells');
    one('#wxtitle').textContent=(label?label+'　·　':'')+qtxt(s.lon,s.lat);
    one('#wxnear').replaceChildren();
    const sorted=[...d.cells].sort((a,b)=>a.km-b.km);
    const near=Array.from(new Set([query,selected,...sorted])).slice(0,8);
    one('#wxnear').innerHTML=near.map(c=>`<button class="${c.id===d.id?'chosen':''}" data-fcell="${c.id}">
       <div><b>${c.lon}° E · ${c.lat}° N</b><small>${c.id===d.ref?t('查询格','Home'):t('邻格','Nearby')} · ${fmt(c.km,2)} km</small></div>
       <span>${c.complete?fmt(c.total,1)+' mm':t('无值','No data')}</span></button>`).join('');
    one('#wxnear').onclick=e=>{
      const el=e.target.closest('[data-fcell]');if(el&&el.dataset.fcell!==d.id)load(el.dataset.fcell)
    };
    const wet=s.values.filter(x=>x!=null&&x>=.1).length;
    const note=d.other?t('已手动选择邻格，查询点未变。请核对地形与距离。','Nearby cell selected manually. The search point is unchanged. Check topography and distance.'):
         t('正在查看查询点所在格。','Viewing the cell containing the requested point.');
    const missing=!s.complete?`<div class="wxwarning fm-missing">${t('此格点缺少降水资料，未补零，不能建模。可在周边图上另选有值格点。','No complete record here. Missing values stay blank. To build a model, select another cell explicitly.')}</div>`:'';
    const period=stamp(s.start)+' – '+stamp(s.end);
    const mark=d.other?`<b>${t('邻格','Nearby')}</b>`:'';
    one('#wxmain').innerHTML=`<div class="fm-status ${d.other?'fm-neighbor':''}">${mark}${note}　${fmt(d.km,2)} km <span>${period}　UTC+08</span></div>${missing}
      <div class="wxmetrics">
        ${metric(fmt(s.total),t('格点累计降水','Cell total'),'mm')}
        ${metric(fmt(s.peak),t('最大日量','Wettest day')+' · '+(s.peak_day?.slice(5)||'—'),'mm')}
        ${metric(s.complete?wet:'—',t('降水日数 ≥ 0.1 mm','Wet days ≥ 0.1 mm'),t('天','days'))}
        ${metric(s.valid,t('有效记录','Valid days'),'/ '+s.days)}
      </div>
      <div id="fineLayout">${windowMap(ctx)}
      <section class="fm-chart">${rainChart(ctx,gs)}${similar(ctx)}</section></div>
      <div class="wxwarning fm-tip">${t('建模仅使用所选 CHM 格点。插值日量用于初筛，无法还原场地短时雨峰。两种资料的格点和来源不同，差值不等于观测误差。','Only the selected CHM cell feeds a model. Interpolated daily depths cannot recover short rainfall peaks. The grids and sources differ. Their difference is not an observation error.')}</div>
      ${daily(ctx)}
      <p class="fm-source">CHM_PRE V2.1.1 · Hu, Miao &amp; Zhang (2026) · CC BY 4.0 · DOI 10.5281/zenodo.20378336<br>
      ${t('覆盖中国大陆部分格点，0.1° 逐日插值。对照来自 NASA POWER 逐时再分析，0.5° × 0.625°。','Mainland China, 0.1° interpolated daily depths. Comparison uses NASA POWER hourly reanalysis on a 0.5° × 0.625° grid.')}</p>`;
    const live=one('#fineHover'),area=one('.fm-grid'),show=c=>{
        live.textContent=qtxt(c.lon,c.lat)+'　·　'+(c.complete?fmt(c.total,2)+' mm':t('无资料','No data'))
    };
    show(selected);
    area.onclick=e=>{
        const el=e.target.closest('[data-fine]');if(el&&el.dataset.fine!==d.id)load(el.dataset.fine,d.month,true)
    };
    area.onmouseover=area.onfocusin=e=>{const c=d.cells.find(c=>c.id===e.target.dataset.fine);if(c)show(c)};
    area.onmouseleave=()=>show(selected);
    area.onkeydown=e=>{
        const a=d.cells.find(c=>c.id===e.target.dataset.fine);
        if(!a)return;
        if(e.key==='Escape'){e.preventDefault();if(d.other)load(d.ref,d.month,true);return}
        const m=({ArrowUp:[0,1],ArrowDown:[0,-1],ArrowLeft:[-1,0],ArrowRight:[1,0]})[e.key];
        if(!m)return;
        e.preventDefault();
        const b=d.cells.find(c=>c.dx===a.dx+m[0]&&c.dy===a.dy+m[1]);
        if(b)one(`[data-fine="${b.id}"]`).focus({preventScroll:true})
    };
    if(focus)one(`[data-fine="${d.id}"]`).focus({preventScroll:true});
    one('#fineReset').onclick=()=>load(d.ref);
    one('#fineYear').onclick=()=>load(d.id,0);
    const chart=one('.fm-graph');
    const detail=i=>{
        const g=gs[i],title=d.month?s.dates[i]:g.label;
        one('#fineRead').textContent=title+'　·　CHM '+fmt(g.a,2)+' mm'+(d.pair?'　/　POWER '+fmt(g.b,2)+' mm':'')
    };
    const index=e=>e.target.closest('[data-fperiod]')?.dataset.fperiod;
    chart.onmouseover=chart.onfocusin=e=>{const i=index(e);if(i!=null)detail(+i)};
    detail(gs.reduce((j,g,i)=>(g.a??-1)>(gs[j].a??-1)?i:j,0));
    chart.onclick=e=>{
        const i=index(e);if(i==null)return;
        if(!d.month){load(d.id,gs[+i].id);return}
        const table=one('.fm-table');table.open=true;
        table.querySelector('tr.mark')?.classList.remove('mark');
        const row=one(`[data-fdate="${i}"]`);
        row.classList.add('mark');row.scrollIntoView({block:'center'});
    };
 }
 return {render,confirm}
})();
