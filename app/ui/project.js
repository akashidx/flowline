// Portable local projects. No model run or external document is triggered by file selection.
window.ProjectBook=(()=>{
 let busy=false;
 const allowed=()=>!busy&&!running&&!Workbench.busy()&&!PlateStudio.busy()&&!Site.busy()&&!$('#dialog').open;
 const t=(a,b)=>tr(a,b);
 function details(v,save,external){
   const unit=k=>({FEET:t('英尺','ft'),METERS:t('米','m'),DEGREES:t('度','°'),NONE:'—'})[k]||'—';
   const bad=v.rows.some(x=>x.reads);
   const fmt=k=>Number(k).toLocaleString('en',{maximumFractionDigits:1});
   const names=v.rows.map((r,i)=>`<div class="pr-row">
       <b>${i===0?t('当前','Active'):v.base===i-1?t('基准','Base'):'A'+String(i).padStart(2,'0')}</b>
       <span>${esc(r.label)}${i>0&&i===v.active+1?'　•':''}</span>
       <small>${esc(r.flow)}　/　${unit(r.units)}</small><small>${fmt(r.bytes/1024)} KiB</small></div>`).join('');
   const refs=v.rows.filter(r=>r.count).map(r=>`<details class="pr-dep" ${r.reads?'open':''}><summary>${esc(r.label)}　·　${r.count} ${t('处外部引用','file references')}</summary>
      ${r.refs.map(d=>`<div>${d.mode==='read'?t('读取','Read'):t('输出','Write')}　${esc(d.section)}　L${d.line}　${esc(d.token)}</div>`).join('')}
      ${r.count>r.refs.length?t('仅列出前 80 项','First 80 entries shown'):''}</details>`).join('');
   const b=v.atlas.bundle;
   const pick=save?'':`<label class="pr-pick">${t('打开方式','Open mode')}
     <select id="prMode"><option value="-1" ${bad?'disabled':''}>${t('恢复完整工作区','Restore workspace')} · ${v.steps? t('本机复算 ','Recalculate ')+v.steps:t('不计算','No run')}</option>
       ${v.rows.map((r,i)=>`<option value="${i}">${t('只取模型副本','Copy INP only')}　/　${esc(r.label)}</option>`).join('')}</select></label>`;
   const w=v.climate,h=w.hour,model=v.rows[0];
   const time=model.dates.filter((s,i,x)=>!i||s!==x[0]).join(' – ');
   const tag=v.page==='atlas'?t('分析出图','Atlas'):v.page==='compare'?t('方案对比','Compare'):t('模型与设置','Model and settings');
   return `<div class="pr-pane">
      <header><span>FLOWLINE　/　${esc(tag)}</span><small>${esc(v.saved.replace('T',' '))}</small></header>
      ${save?'<p>'+t('工程包会包含已登记的配对观测值、命名剖面、图表设置和工程默认值。','Saved workspaces include matched observation records, named profiles, chart settings and project defaults.')+'</p>':''}
      ${names}
      <section><div><small>${t('当前模型 · ','Active model · ')}${model.zones}${t(' 个汇水区',' catchments')}</small>
         <strong>${esc(time||v.rows[0].flow)}</strong>${w.typ==='hour'&&h?t('查询时段 ','Query window ')+(h.end-h.start)+' h':t('日期为月 / 日 / 年','Dates as MM / DD / YYYY')}</div>
         <div><small>${t('图纸与交接','Sheets & exchange')}</small>
         <strong>A3　${v.atlas.dpi} dpi　${b.enabled&&b.poster?'A1　'+b.posterDpi+' dpi':''}</strong>
         ${v.atlas.formats.filter(k=>k!=='native').join(' · ').toUpperCase()}</div></section>
      ${v.site?`<p>${t('场地需重选','Relink site')}　${esc(v.site.name)}　× ${v.site.scale}</p>`:''}
      ${w.label||w.hour||w.code?`<p>${t('上次查询地点（仅恢复检索）','Last lookup (search only)')}　${w.lon}° E　${w.lat}° N　${esc(w.label)}</p>`:''}
      ${refs}
      ${bad?`<p class="pr-warn">${t('含外部输入。保留 INP 引用，需单独打开模型副本、核对路径并重新定位数据。','External inputs. Open a model copy and review or relink its data before running.')}</p>`:''}
      ${external?`<p class="pr-warn">${t('外部 OUT 或 RPT 没有关联的模型，本次不归档它们的结果。','Standalone OUT and RPT files have no linked inputs and are excluded.')}</p>`:''}
      ${save?`<p>${t('工程包保存模型原文、锁定的本地方案、出图和查询设置。原始三维文件、PSD、外部数据及结果文件需另存。','Includes INP inputs, local pins, sheet options and climate query. Keep 3D sources, PSD, external data and results separately.')}</p>`:''}
      ${pick}<div id="prNote"></div></div>`
 }
 async function review(v,save,external){
   const d=$('#dialog');
   const promise=modal(save?t('保存工程包','Save workspace'):t('打开工程包','Open workspace')+'  /  '+v.file,
     details(v,save,external),save?t('选择保存位置','Choose destination'):t('打开','Open'));
   d.classList.add('project-dialog');
   const mode=$('#prMode');
   if(mode){
     if(!v.canRun)mode.value='0';
     mode.onchange=()=>{
       const full=mode.value==='-1';
       $('#ok').textContent=full?(v.steps?t('复算并恢复','Run & restore'):t('恢复工作区','Restore')):t('打开副本','Open copy');
       $('#prNote').textContent=full?t('将替换当前模型、方案对比和已载入的场地。仅对可信的模型执行复算。','Replaces this model, comparison and linked site. Only run trusted inputs.'):t('替换当前模型，保留已有的对比方案。不启动计算。','Replace this model and keep existing pins. No simulation.')
     };mode.onchange()
   }
   try{return await promise?(mode?+mode.value:-1):null}
   finally{d.classList.remove('project-dialog')}
 }
 async function recover(v){
   const runs=[],snaps=[];
   let stop=false;
   const d=$('#dialog');
   if(v.steps){
      d.innerHTML=`<h2>${t('正在复算设计方案','Recalculating scenarios')}</h2>
        <p id="prRun"></p><progress style="width:100%" value="0" max="${v.steps}"></progress>
        <div class="actions">${btn('prStop','square',t('停止并保留原工作区','Stop and keep workspace'),'','sbtn')}</div>`;
      d.showModal();
      at('prStop',()=>{stop=true;$('#prStop').disabled=true;api('stop')});
      d.oncancel=e=>{e.preventDefault();$('#prStop').click()}
   }
   try{
     for(let i=0;i<v.steps;i++){
       const label=v.rows[i+1]?.label||v.rows[0].label;
       $('#prRun').textContent=(i+1)+' / '+v.steps+'　'+label;
       const r=await api('projectStep',{key:v.key,step:i});
       if(stop||r.cancelled){toast(t('已停止，原工作区未更换','Stopped. Workspace unchanged.'));return}
       runs.push(r.result);
       if(i+1<v.rows.length)snaps.push(await Compare.rebuild(r.result,r.series,label));
       $('#dialog progress').value=i+1
     }
     if(stop)return;
     if(v.steps)$('#prStop').disabled=true;
     const r=await api('projectCommit',{key:v.key});
     Compare.restore(snaps,v.base,r.pins,r.display);
     Site.clearSource();Climate.restore(r.climate);
     applyData(r.model);
     runData=v.active>=0?runs[v.active]:runs[snaps.length]||null;meta=runData?.meta||null;
     if(meta?.ids?.sub?.length){
        const vals=await api('series',{kind:'sys',id:'System',var:4}).catch(()=>[]);
        cart.index=vals.reduce((a,x,i)=>x>vals[a]?i:a,0)
     }else if(meta)cart.kind=meta.ids.node.length?'node':'link';
     Pro7.restore(r.project7);window.Flow7Plots?.restore?.(r.analysis7);
     PlateStudio.restore(r.atlas);
     navigate(r.page==='site'||(r.page==='results'&&!runData)?'map':r.page);
     toast(t('工作区已恢复　','Workspace restored　')+v.file)
   }finally{if(v.steps)d.close()}
 }
 async function studies(){
    if(!allowed())return;
    const lessons=[
      [t('从原场地到雨水花园','Rain gardens'),t('比较基准与设计的径流总量和峰值','Compare total runoff and peak discharge')],
      [t('从 Photoshop 到透水化方案','Photoshop retrofit'),t('回读三个改造分区，对比两次设计','Follow three changes into a second design')],
      [t('60 小时降水事件','60-hour rainfall event'),t('读取 2025 年再分析降水，查看逐时响应','Explore 2025 hourly reanalysis rainfall')],
      [t('杭州格点的 365 天','365 days in Hangzhou'),t('按月查看日降水和地表水量','Compare daily rainfall and runoff by month')]
    ];
    const hasNode=await api('focusSample',{action:'available'}).catch(()=>false);
    if(!allowed())return;
    if(hasNode)lessons.push([t('七案复核 · 保护 J8','Seven layouts · J8'),t('对读两案，查看三维改绘与贴地剖面','Compare peaks, inspect a moved garden and its profile')]);
    const list=lessons.map(([a,b],i)=>`<button class="pr-lesson" data-study="${i}"><b>0${i+1}</b><span><strong>${a}</strong><small>${b}</small></span>${icon('chevron-right')}</button>`).join('');
    let index=null;
    const ok=modal(t('成套练习','Study files'),list,t('返回','Back'),false);
    $$('#dialog [data-study]').forEach(e=>e.onclick=()=>{index=+e.dataset.study;$('#ok').click()});
    if(await ok&&index!==null){
       if(index===4){await NodeDesign.study();return}
       await task(false,index)
    }
 }
 async function task(save,sample=null){
   if(!allowed()){toast(t('请先完成当前操作','Finish the current operation first'));return}
   document.activeElement?.blur();
   if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
   busy=true;$('#app').inert=true;
   try{
      const {external,...values}=Compare.archive();
      const v=save?await api('projectDraft',{...values,name,text:source,analysis7:window.Flow7Plots?.archive?.()||null,project7:Pro7.project(),job:meta?.job||null,atlas:PlateStudio.archive(),climate:Climate.archive(),page}):await api('projectOpen',{sample});
      if(!v)return;
      const row=await review(v,save,save&&(external||runData?.external));
      if(row===null)return;
      if(save){
         const file=await api('projectSave',{key:v.key});
         if(file)toast(t('已保存工程包　','Saved workspace　')+file);return
      }
      if(!await protectSwitch(row<0))return;
      if(row>=0){applyData({...await api('projectExtract',{key:v.key,row}),extracted:true});return}
      await recover(v)
   }catch(e){toast(e.message||String(e),true)}finally{
      await api('projectCancel').catch(()=>{});
      busy=false;$('#app').inert=false
   }
 }
 return {busy:()=>busy,open:()=>task(false),save:()=>task(true),studies,launch:()=>task(false,'launch')}
})();

