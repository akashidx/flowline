window.DesignPaint=async refresh=>{
 const t=tr,ref=source,num=x=>x.toLocaleString('en-US',{maximumFractionDigits:2});
 await refresh();
 const request=(op,args={})=>api('surfacePaint',{op,...args});
 const config=await request('options');
 let sample=false;
 const pending=modal(t('从 Photoshop 读回改造范围','Read a Photoshop proposal'),`
  <div class="pfx"><ol>
  <li>${t('导出带原生文字的 02 不透水面图或 09 场地水文总图，保留图层和原始尺寸。','Export sheet 02 or 09 as a layered PSD with editable type. Keep its layers and original dimensions.')}</li>
  <li>${t('在最上方新建普通透明像素层，命名为','Add a normal transparent pixel layer on top named')} <code>FL_DESEAL</code>${t('。图层不透明度和填充均为 100%。','. Set opacity and fill to 100%.')}</li>
  <li>${t('用任意颜色涂出拟改造范围。半透明像素按透明度折算。保留原稿，另存 PSD 副本。','Paint the retrofit area in any color. Pixel alpha weights coverage. Save a separate PSD copy.')}</li></ol>
  <label>${t('涂色含义','Paint interpretation')}<select id="pfmode">
  <option value="uniform">${t('区域混合，按原不透水率折算','Mixed surfaces · proportional')}</option>
  <option value="targeted">${t('只涂了待改造的硬化面','Only impervious surfaces were painted')}</option></select></label>
  <label>${t('拟改造比例','Treatment fraction')}<select id="pfstrength">${[100,80,75,60,50,40,25,20,10].map(v=>`<option value="${v}">${v}%</option>`).join('')}</select></label>
  </div>`,t('选择 PSD 副本','Choose PSD copy'));
 if(config.demo){
   $('#dialog .actions').insertAdjacentHTML('afterbegin',btn('paintDemo','layers',t('用溪畔示例画稿','Use sample PSD'),'','sbtn'));
   $('#paintDemo').onclick=()=>{sample=true;$('#ok').click()};
 }
 const first=await pending;
 if(!first||ref!==source)return;
 const strength=+$('#pfstrength').value/100,assumption=$('#pfmode').value;
 let data;
 try{data=await api('paintPreview',{text:ref,strength,assumption,sample})}
 catch(e){await modal(t('无法读取设计图层','Cannot read design layer'),`<p>${esc(e.message)}</p>`,t('关闭','Close'),false);return}
 if(!data||ref!==source)return;
 let pinned=true,phased=false;
 while(true){
 let next=null;
 const d=data.totals,ok=d.changed>0,pin=meta?.job&&!runData?.external;
 const preview=`<div class="pfx">
 <small>${esc(data.file)}　·　${esc(data.page_id)}  /  ${data.dpi} dpi</small>
 <div class="pf-overview"><img src="${data.preview}" alt="FL_DESEAL">
 <div>${t('拟减少不透水面积','Impervious area removed')}<br><b>${num(d.removed_m2)} m²</b>
 <p>${t('模型折算涂色面积','Modelled footprint')}　${num(d.area_m2)} m²<br>${t('影响分区','Affected zones')}　${d.changed} / ${d.touched}</p></div></div>
 <div class="pf-rows"><table><thead><tr><th>ID</th><th>${t('涂色占比','Painted')}</th><th>${t('原不透水率','Before')}</th><th>${t('设计值','After')}</th><th>${t('减少量','Removed')} m²</th></tr></thead><tbody>
 ${data.rows.map(v=>`<tr><td>${esc(v.id)}</td><td>${num(v.coverage_pct)}%</td><td>${num(v.before)}%</td><td><strong>${num(v.after)}%</strong></td><td>${num(v.removed_m2)}</td></tr>`).join('')}</tbody></table></div>
 ${data.warnings.length?`<div class="pf-warn">${data.warnings.map(x=>esc(x[lang]||x.en)).join('<br>')}</div>`:''}
 <div id="pfTest"><b>${t('当前改造份额','Current treatment')}　${num(100*data.strength)}%</b>${btn('phaseStart','file-chart-column',t('同一画稿，分档复算','Test shares on this drawing'),'','sbtn')}</div>
 <section id="pvpick"><strong>${t('把笔触落在三维场地','Place paint on the 3D site')}</strong>
 <small>${t('先选原设计包查看位置，可另存模型与 A3 图纸。','Check the original design before saving models and A3 drawings.')}</small>
 ${data.spatialError?esc(data.spatialError):
   `<div>${config.demo?btn('pvsample','box',t('溪畔场地','Brookside'),'','sbtn'):''}
   ${config.last?btn('pvlast','history',t('刚导出','Latest'),'','sbtn'):''}
   ${btn('pvfile','file-code',t('选择 Link.json','Select Link.json'),'','sbtn')}
   ${btn('pvfolder','folder-open',t('选择文件夹','Choose folder'),'','sbtn')}</div>`}
 <span id="pverr" role="status" hidden></span></section>
 <p>${t('只修改当前编辑区的分区不透水率，可撤销。确认后请另存设计，再运行模拟。','Changes catchment impervious cover in the editor only. Undo is available. Save as a new design and rerun.')}</p>
 ${pin?`<label><span>${t('将当前模拟锁定为基准方案','Pin current run as baseline')}</span><input id="pfpin" type="checkbox" checked></label>`:''}</div>`;
 const waiting=modal(t('核对透水化方案','Review surface conversion'),preview,ok?t('应用修改','Apply edits'):t('关闭','Close'),ok);
 const args={text:ref,digest:data.digest};
 if(phased)$('#pfTest').dataset.revised='yes';
 if(pin)$('#pfpin').checked=pinned;
 $('#phaseStart').onclick=async()=>{
    const dlg=$('#dialog');
    dlg.inert=true;
    try{
       const value=await PaintPhases(data,(op,extra={})=>request(op,{...args,...extra}));
       if(value&&dlg.open){next=value;pinned=!!$('#pfpin')?.checked;dlg.inert=false;$('#'+(ok?'abort':'ok')).click()}
    }finally{dlg.inert=false}
 };
 for(const op of ['sample','last','file','folder'])if($('#pv'+op))$('#pv'+op).onclick=async()=>{
    const msg=$('#pverr'),d=$('#dialog');d.inert=true;
    msg.hidden=false;msg.textContent=t('正在核对原始模型与笔触位置…','Checking geometry and coverage…');
    try{
      const v=await request(op,args);
      msg.hidden=true;
      if(!v||!d.open)return;
      await PaintDesktop.show(v,(op,extra={})=>request(op,{...args,token:v.token,...extra}));
    }catch(e){msg.textContent=e.message;msg.hidden=false}
    finally{d.inert=false}
 };
 const accept=await waiting;
 if(next&&source===ref&&!running){data=next;phased=true;continue}
 if(!ok||!accept||source!==ref||running){await request('clear');return}
 if(pin&&$('#pfpin').checked)await Compare.keepCurrent(meta,runData?.report||'',api,t('改造前','Before retrofit'),t);
 const updated=await api('paintApply',{text:ref,digest:data.digest,strength:data.strength,assumption});
 if(source!==ref||running)return;
 await request('clear');
 edit(updated,true);
 toast(t('已修改分区参数。可撤销，另存后运行模拟。','Edited. Undo is available. Save As and rerun.'));
 return;
 }
};

window.PaintDesktop=(()=>{
 async function inspect(){
    const choice=modal(tr('查看改造落位','Review painted site'),
      `<p>${tr('打开导出目录中的 Paint.json，保留同目录的 Manifest.json。可查看真实笔触、分区及地形高程，当前工程不会改变。','Open Paint.json with Manifest.json beside it. Inspect the paint, zones and elevations without changing this project.')}</p>`,tr('打开改造包','Open paint package'));
    $('#dialog .actions').insertAdjacentHTML('afterbegin',btn('pvExample','layers',tr('查看溪畔示例','Open example'),'','sbtn'));
    let demo=false;$('#pvExample').onclick=()=>{demo=true;$('#ok').click()};
    if(!await choice)return;
    try{const data=await api('surfacePaint',{op:'view',demo});if(data)await show({data})}catch(e){toast(e.message,true)}
 }
 async function show(v,call){
    const t=tr,d=document.createElement('dialog');
    const flag=(k,label,can=true)=>`<label><input id="pvt-${k}" type="checkbox" ${can?'checked':'disabled'}>${label}</label>`;
    const control=(k,label,ic='',style='')=>btn('pvt-'+k,ic,label,'','sbtn '+style);
    d.className='pv-dialog';
    d.innerHTML=`<div class="pv-hd">${icon('layers')}<strong>${t('改造落位','Painted site')}</strong>
       <span>${textID(v.data.page)}　/　${v.data.dpi} dpi</span>
       ${control('done',call?t('回到参数','Back to parameters'):t('关闭','Close'),'x')}</div>
       <div class="pv-canvas"></div>
       <div id="pvToast" role="status" hidden></div>
       ${call?`<div class="pv-ft">${flag('plates',t('A3 图纸','A3 sheets'))}${flag('blend','Blender',v.blender)}${flag('skp','SketchUp',v.skp)}
         <small>${t('含 DXF 与面积表','DXF and CSV included')}</small>
         <div></div>${control('folder',t('打开文件夹','Open folder'),'folder-open')}${control('save',t('导出改造包','Export paint package'),'download','primary')}</div>`:''}`;
    function textID(id){return esc(String(id??''))}
    document.body.append(d);
    const q=k=>d.querySelector('#pvt-'+k);
    let busy=false;
    d.showModal();
    const unmount=PaintView(d.querySelector('.pv-canvas'),v.data,lang);
    const msg=d.querySelector('#pvToast');
    if(call){
      q('folder').hidden=true;
      q('folder').onclick=async()=>{try{await call('reveal')}catch(e){msg.hidden=false;msg.textContent=e.message}};
      q('save').onclick=async()=>{
         if(busy)return;
         const options={lang,plates:q('plates').checked,blend:q('blend').checked,skp:q('skp').checked};
         busy=true;msg.classList.remove('pv-bad');msg.hidden=false;
         q('done').disabled=q('save').disabled=true;q('folder').hidden=true;
         msg.textContent=t('请选择新目录的保存位置…','Choose a parent folder…');
         let pending=false;
         const timer=setInterval(async()=>{
            if(pending)return;
            pending=true;
            try{const status=await call('status');if(status&&busy)msg.textContent=t('正在生成 · ','Preparing · ')+status}catch{}finally{pending=false}
         },1000);
         try{
             const data=await call('export',options);
             if(!data){msg.hidden=true;return}
             msg.textContent=data.folder+'　/　'+data.files.length+t(' 项',' files')+'　'+data.warnings.join(' · ');
             msg.classList.toggle('pv-bad',!!data.warnings.length);q('folder').hidden=false;
         }catch(e){msg.textContent=e.message;msg.classList.add('pv-bad')}
         finally{clearInterval(timer);busy=false;q('save').disabled=q('done').disabled=false}
      };
    }
    try{
      await new Promise(done=>{
         // A hidden/minimized WebView2 can defer the close event until its next frame.
         const finish=()=>{if(!busy){d.close();done()}};
         q('done').onclick=finish;
         d.oncancel=e=>{e.preventDefault();finish()};
         d.addEventListener('close',done,{once:true});
      });
    }finally{unmount();d.remove()}
 }
 return {inspect,show};
})();
