window.DesignReview=(()=>{
 async function open(){
  const t=tr,info=await api('lastDesign');
  if(!info?.names?.length){toast(t('本次会话尚无三维输出','No 3D exports in this session'));return}
  const names=info.names,folder=info.folder;
  const tabs=[['Flowline-A1.png',t('A1 展板','A1 poster')],['Landscape.png',t('轴测分析','Axonometric')],['Artwork/main-clean.png',t('透明场地','Site cutout')],['Artwork/detail-clean.png',t('设施剖切','Detail')]].filter(x=>names.includes(x[0]));
  if(!tabs.length)return;
  if(info.parameters)tabs.push(['parameters',t('核对参数','Parameters')]);
  const targets=[['Flowline-A1.pdf','A1 PDF'],['Flowline-A1.psd','A1 PSD'],['Landscape.psd',t('轴测 PSD','3D PSD')],['Landscape.blend','Blender'],['Overlay.skp',t('SKP · 原场地叠图','SKP · Overlay')],['Analysis.skp',t('SKP · 方案参数','SKP · Design')]].filter(x=>names.includes(x[0]));
  const end=modal(t('三维设计包','3D design package'),`<div class="ax-review"><div class="ax-view-tabs">${tabs.map(([v,k],i)=>`<button class="sbtn" data-print="${i}">${k}</button>`).join('')}<span class="grow"></span><small id="axpx"></small><button id="axfull" class="sbtn">${icon('zoom-in')}${t('缩放','Zoom')}</button></div>
  <div class="ax-view-body"><div class="ax-view-scroll"><img id="axfullpreview" hidden alt="${t('上次导出的三维图纸','Last exported 3D sheet')}"></div>
  <aside><h4>${esc(info.name)}</h4><p>${info.count} ${t('个场地单元','site zones')}<br>${info.area.toLocaleString('en-US',{maximumFractionDigits:2})} m²</p><small>${t('导出时的工程标识','Project at export')}<br>${esc(info.id)}</small>
  <h4>${t('用本机关联程序打开','Open local file')}</h4>
  ${targets.map(([v,n],i)=>`<button class="sbtn" data-open-file="${i}" title="${v}">${icon('file')}${n}</button>`).join('')}
  <small>${t('这是上次导出的副本。外部编辑后请另存文件。','Last exported copies. Save edits under a new name.')}</small>
  </aside></div></div>`,t('关闭','Close'),false);
  const root=$('.ax-review'),img=$('#axfullpreview'),out=$('#axpx');
  let rev=0,check=false;
  const review=document.createElement('button');review.className='sbtn';review.id='axVerifyLatest';
  review.innerHTML=icon('list-checks')+t('核对本次交接','Check this package');
  review.onclick=()=>{check=true;$('#ok').click()};
  $('#dialog .actions').prepend(review);
  async function display(i){
    const request=++rev;img.hidden=true;out.textContent=t('预览载入中…','Preparing preview…');
    for(const b of root.querySelectorAll('[data-print]'))b.classList.toggle('primary',i===+b.dataset.print);
    const area=root.querySelector('.ax-view-scroll');
    area.querySelector('.ax-param')?.remove();
    const check=tabs[i][0]==='parameters';
    root.querySelector('#axfull').hidden=check;
    area.classList.toggle('checking',check);
    if(check){
       const v=info.parameters;
       out.textContent=v.total+' '+t('个汇水区','catchments');
       const panel=document.createElement('div');panel.className='ax-param';
       const pc=n=>n==null?'—':Number(n.toFixed(6))+'%';
       const val=n=>n==null?'—':(n>0?'+':'')+Number(n.toFixed(6));
       const kinds={different:t('有差异','Different'),same:t('一致','Match'),model:t('来自模型','From INP'),group:t('已细分','Split')};
       const rows=v.preview.map(r=>`<tr class="${r.mode==='different'?'delta':''}"><td>${esc(r.id)}</td><td title="${esc(r.name)}">${esc(r.name)}</td><td>${pc(r.raw)}</td><td><b>${pc(r.model)}</b></td><td>${val(r.delta)}</td><td>${kinds[r.mode]}</td></tr>`).join('');
       panel.innerHTML=`<h3>${t('场地与计算模型的不透水率','Imperviousness in site and model')}</h3>
        <p>${t('按当前 INP 出图。差值 = 计算采用值 − 场地属性，单位为百分点。原始文件保持不变。','The atlas uses INP values. Change = model minus site, in percentage points. Original files are unchanged.')}</p>
        <div><strong>${v.changed}</strong> ${t('处差异','different')}　　 ${v.inherited} ${t('区未设场地值','model only')}　　 ${v.groups} ${t('个对象已细分','split objects')}</div>
        <table><thead><tr>${[t('分区','ID'),t('来源对象','Object'),t('场地','Site'),t('计算','Model'),t('差值','Change'),t('状态','Status')].map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${rows}</tbody></table>
        <p>${v.site_copy?t('按分区编号重新导入 ModelSite.json，可保留本次采用的不透水率。原始场地另存于 Surfaces.json。','Reimport ModelSite.json to reuse the simulated values by catchment ID. Surfaces.json retains the source values.'):t('同一对象包含多个分区。请使用 Parameters.csv 分区核对，不对整块对象赋一个平均值。','One mesh covers multiple catchments. Check Parameters.csv individually. No single percentage was written to grouped SKP objects.')}</p>
        <small>${t('完整表','Full table')} · Design / Parameters.csv　 ${v.preview.length} / ${v.total}</small>`;
       area.append(panel);area.scrollTo(0,0);return
    }
    const obj=await api('designPreview',{folder,file:tabs[i][0]});
    if(request!==rev||!root.isConnected)return;
    if(!obj){out.textContent=t('文件不可用','File unavailable');return}
    out.textContent=obj.width+' × '+obj.height+' px';
    img.src=obj.src;img.hidden=false
  }
  img.onclick=()=>img.classList.toggle('large');
  root.onclick=el=>{
    const btn=el.target.closest('button');if(!btn)return;
    if(btn.id==='axfull')img.classList.toggle('large');
    else if(btn.hasAttribute('data-print'))display(+btn.dataset.print);
    else if(btn.hasAttribute('data-open-file'))api('openDesign',{folder,file:targets[+btn.dataset.openFile][0]})
  };
  display(0);await end;rev++;img.removeAttribute('src');
  if(check)await Handoff.open('last')
 }
 return {open}
})();
