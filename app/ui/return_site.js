/* A model copy is used only to generate an inspectable registered sheet.
   Applying parameters and exporting artwork remain independent operations. */
window.ReturnSite=(()=>{
 const t=(...v)=>tr(...v),num=x=>x.toLocaleString('en-US',{maximumFractionDigits:2});
 const request=(op,a={})=>api('surfacePaint',{op,...a});
 const option=(key,zh,en)=>`<option value="${key}">${t(zh,en)}</option>`;
 let opening=false;
 async function open(refresh){
    if(opening||running)return;
    opening=true;
    try{
     const ref=source;
     if(!await refresh()||ref!==source)return;
     const opt=await request('options');
     const demo=opt.demo&&opt.redraw;
     if(!opt.redraw_pages.length){toast(t('请先打开带有平面分区的工程，并运行模拟。','Open a model with catchment boundaries and run it first.'),true);return}
     const h=`<div class="rr-setup">
       <div class="rr-steps"><b>01　SKP · BLEND</b>→<b>02　PSD</b>→<b>03　SWMM</b></div>
       <p>${t('在 Paint.skp 或 Paint.blend 的副本中调整 FL_DESEAL 面。保留原始场地和编号。这里只读水平投影，原图与工程保持不变。','Edit the FL_DESEAL faces in a copy of Paint.skp or Paint.blend. Keep base geometry and IDs intact. Only plan geometry is used. The original files are preserved.')}</p>
       <label>${t('原设计包','Original Design')}<select id="rrBase">
       ${option('file','选择原设计的 Link.json','Choose original Link.json')}
       ${option('folder','选择 Design 文件夹','Select Design folder')}
       ${opt.last?option('last','刚导出的场地','Latest design'):''}
       ${opt.demo?option('sample','溪畔示例场地','Brookside design'):''}
       </select></label>
       <label>${t('底图与精度','Sheet & DPI')}<select id="rrSheet">
       ${opt.redraw_pages.includes('09-Landscape')?option('09-Landscape','09　场地水文总图','09　Site water atlas'):''}
       ${opt.redraw_pages.includes('02-Impervious')?option('02-Impervious','02　不透水面','02　Impervious cover'):''}</select>
       <select id="rrDpi"><option>150</option><option>300</option></select></label>
       <label>${t('计算方式','Assumption')}<select id="rrAssumption">
       ${option('uniform','混合区域，按原不透水率','Mixed · proportional to original cover')}
       ${option('targeted','仅涂了硬化面','Only impervious surfaces painted')}</select></label>
       <label>${t('拟改造比例','Treatment')}<select id="rrStrength">${[100,80,75,60,50,40,25,20,10].map(k=>`<option value="${k}">${k}%</option>`).join('')}</select></label>
       <small>${t('重叠面按最高不透明度合并。区外部分不进入模型。以输出 PSD 的像素核算面积，边缘会随分辨率略变。','Overlaps use maximum opacity. Off-site paint is excluded. Area uses PSD pixels, so edges can vary slightly with resolution.')}</small>
       ${demo?`<section><b>${t('先试一遍 · 移动 S2 的改造面','Try moving the S2 footprint')}</b>
       <div>${btn('rrShift','move',t('区内平移','Within S2'),'','sbtn')}${btn('rrCross','git-compare-arrows',t('跨入 S3','Cross into S3'),'','sbtn')}</div>
       <small>${t('练习直接读取已核对的三维面，无需启动设计软件。','Examples use verified, pre-extracted geometry. No design apps required.')}</small></section>`:''}

     </div>`;
     let preset='';
     const wait=modal(t('从三维改图生成 PSD','Convert 3D edits to PSD'),h,t('选择文件…','Choose files…'));
     for(const k of ['Shift','Cross'])if($('#rr'+k))$('#rr'+k).onclick=()=>{preset=k;$('#ok').click()};
     if(!await wait||ref!==source)return;
     const params={design:$('#rrBase').value,page:$('#rrSheet').value,dpi:+$('#rrDpi').value,
             strength:+$('#rrStrength').value/100,assumption:$('#rrAssumption').value,text:ref,example:preset};
     let v;
     const busy=document.createElement('dialog');busy.className='rr-busy';
     busy.innerHTML=`<b>${t('配准场地与图纸','Registering geometry')}</b><p role="status">${t('核对三维稿与原始设计…','Checking the model against the base design…')}</p><progress></progress>`;
     busy.oncancel=e=>e.preventDefault();document.body.appendChild(busy);busy.showModal();
     let checking=false;
     const timer=setInterval(async()=>{if(!checking){checking=true;try{const s=await request('status');if(s)busy.querySelector('p').textContent=s}catch{}finally{checking=false}}},480);
     try{v=await request('read3d',params)}
     finally{clearInterval(timer);busy.close();busy.remove()}
     if(!v||ref!==source)return;
     await review(ref,v);
    }catch(e){
      await modal(t('无法完成三维回传','Cannot complete the return'),`<p>${esc(e.message)}</p>`,t('关闭','Close'),false)
    }finally{opening=false}
 }
 async function review(ref,packet){
    const {info,stats,token}=packet;
    const invoke=(op,a={})=>request(op,{text:ref,digest:info.digest,token,...a});
    const data=await invoke('preview3d');
    const d=document.createElement('dialog'),q=s=>d.querySelector(s),id=x=>q('#rr'+x);
    const control=(k,ic,zh,en,primary=false)=>btn('rr'+k,ic,t(zh,en),'',primary?'sbtn primary':'sbtn');
    const pin=!!meta?.job&&!runData?.external;
    const mode=stats.example==='Cross'?t('跨区练习 · S2 → S3','Study · S2 to S3'):stats.example==='Shift'?t('区内练习 · S2','Study · within S2'):esc(stats.file);
    const title=info.page_id.slice(0,2)+'　/　'+info.dpi+' dpi';
    const facts=[
      [t('三角面加权和','Weighted triangles'),num(stats.weighted_m2)+' m²'],
      [t('合并后图层','Merged layer'),num(stats.ink_m2)+' m²'],
      [t('区外排除','Excluded'),num(stats.outside_m2)+' m²'],
      [t('区内加权','Inside zones'),num(stats.map_m2)+' m²'],
      [t('可编辑文字','Type layers'),stats.layer_count]];
    d.className='pv-dialog rr-review';
    d.innerHTML=`<div class="pv-hd">${icon('box')}<strong>${mode}</strong><span>${title}</span>
       ${control('Image','layers','核对 PSD','PSD proof')}
       ${control('Explain','list-checks','核算依据','Breakdown')}
       ${control('Close','x','关闭','Close')}</div>
      <div class="rr-stage"><div class="pv-canvas"></div><div id="rrArt" hidden><img alt="PSD · FL_DESEAL"><aside>${t('橙色为改绘区域。底图仍为原方案，应用修改后请重新模拟。','Orange shows edits. Run the revised model to update the underlying results.')}</aside></div>
        <section id="rrDetails" hidden><b>${t('从模型投影到参数','From projection to parameters')}</b>
          <p>${num(stats.triangles)} ${t('个三角面按世界 XY 投影。显示抬高量不参与面积。重叠取最高不透明度，透明度加权面积在栅格化时可能小幅变化。','triangles projected to world XY. Display offsets do not affect area. Overlaps use maximum opacity. Pixel rounding can change weighted area slightly.')}</p>
          ${facts.map(([k,v])=>`<div><span>${k}</span><strong>${v}</strong></div>`).join('')}
          <p>${t('计算按实际图层与分区交叠比例，剔除区外部分。以下为当前改造假设。','The model uses the fraction painted in each zone, excluding off-site areas. Current assumptions follow.')}</p>
          <ul>${info.warnings.map(w=>`<li>${esc(w[lang]||w.en)}</li>`).join('')}</ul>
          <button class="sbtn" id="rrBack">${t('返回图纸','Back to review')}</button></section>
      </div>
      <div id="rrMessage" hidden role="status"></div>
      <div class="rr-bottom">
        <label title="${t('需要改图前的 Paint.json 和同目录的 Manifest.json','Requires Paint.json and Manifest.json from the earlier design')}"><input id="rrMove" type="checkbox" ${stats.example?'checked':''}>${t('附改绘对照图 A3','Add A3 comparison')}</label>
        ${control('Save','download','另存 PSD','Save PSD')}
        <button class="sbtn" id="rrFolder" hidden>${icon('folder-open')}${t('文件夹','Folder')}</button>
        ${control('Models','box','导出模型','3D export')}
        <span></span>
        ${pin?`<label><input id="rrPin" type="checkbox" checked>${t('锁定基准','Pin baseline')}</label>`:''}
        ${control('Apply','check','应用修改','Apply edits',true)}
      </div>`;
    document.body.appendChild(d);d.showModal();
    const unmount=PaintView(q('.pv-canvas'),data,lang);
    if(stats.example){
       const focus=stats.example==='Cross'?'S3':'S2';
       const active=Array.from(q('.pv-list').querySelectorAll('button')).find(b=>b.querySelector('b').textContent===focus);
       if(active){active.click();active.scrollIntoView({block:'nearest'})}
    }
    const status=(s,error=false)=>{
        const m=id('Message');m.textContent=s;m.hidden=!s;m.classList.toggle('bad',error)
    };
    const empty=!info.totals.changed;
    id('Apply').disabled=empty;
    let occupied=false;
    const task=fn=>async()=>{
       if(occupied)return;
       occupied=true;
       const lock=Array.from(d.querySelectorAll('.pv-hd button,.rr-bottom button,.rr-bottom input')).filter(e=>!e.disabled);
       lock.forEach(e=>e.disabled=true);
       try{await fn()}catch(e){status(e.message,true)}
       finally{occupied=false;lock.forEach(e=>e.disabled=false)}
    };
    id('Save').onclick=task(async()=>{
       id('Folder').hidden=true;
       const compare=id('Move').checked;
       status(compare&&!stats.example?t('先选旧稿的 Paint.json，再选另存目录。','Choose the earlier Paint.json, then a destination.'):t('请指定保存位置…','Choose a destination…'));
       const saved=await invoke('save3d',{compare,lang});
       if(!saved){status('');return}
       id('Folder').hidden=false;
       status(t('已保存 · ','Saved · ')+saved.folder+' / '+saved.psd+'   +   Zones.csv'+(compare?'   +   A3':''))
    });
    id('Models').onclick=task(async()=>{await PaintDesktop.show({...packet,data},invoke)});
    id('Folder').onclick=task(()=>invoke('locate3d'));
    id('Explain').onclick=()=>id('Details').hidden=!id('Details').hidden;
    id('Back').onclick=()=>id('Details').hidden=true;
    id('Image').onclick=task(async()=>{
      id('Details').hidden=true;
      const art=id('Art'),img=q('#rrArt img');
      if(!img.src){img.src=await invoke('image3d');await img.decode()}
      art.hidden=!art.hidden;
      q('#rrImage span').textContent=art.hidden?t('核对 PSD','PSD proof'):t('返回地形','Back to terrain');
    });
    id('Art').onclick=()=>id('Art').classList.toggle('expanded');
    try{
      const confirmed=await new Promise(done=>{
        id('Close').onclick=()=>{if(!occupied)done(false)};
        d.oncancel=e=>{e.preventDefault();if(!occupied){if(!id('Details').hidden)id('Details').hidden=true;else done(false)}};
        id('Apply').onclick=task(async()=>{
           if(source!==ref||running)throw Error(t('请重新读取工程','Reopen the project'));
           await invoke('accept3d');
           done(true)
        });
      });
      if(confirmed&&source===ref&&!running){
        if(pin&&id('Pin').checked)await Compare.keepCurrent(meta,runData?.report||'',api,t('改造前','Before retrofit'),t);
        const updated=await api('paintApply',{text:ref,digest:info.digest});
        if(source===ref&&!running){edit(updated,true);toast(t('已更新不透水率。请另存并重新模拟。','Cover updated. Save As and run the model again.'))}
      }
    }finally{unmount();d.close();d.remove();await request('clear')}
 }
 return {open}
})();