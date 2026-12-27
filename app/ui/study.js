/* One exhibition board. Mutations are confined to its proof and its own new folder. */
window.SiteStudy=function({top,root,bottom,req,button,message,run,initial,locale}){
 const t=tr,ls=locale,q=id=>document.getElementById('st'+id);
 let state=initial,zoom=1,drag=null;
 top.innerHTML=button('studyBack',t('返回对照','Back to pair'),'chevron-left');
 bottom.innerHTML='<div id="stOut"></div><div class="duo-grow" id="stSaved"></div>'+button('studySave',t('导出 A1 展板','Export A1 board'),'download','duo-main');
 const options=(values)=>values.map(([x,y])=>`<option value="${esc(x)}">${esc(y)}</option>`).join('');
 const peak=(val,txt)=>`<button type="button" class="fsx-chip" data-peak="${val}">${txt}</button>`;
 const tool=(id,ic,label)=>`<button type="button" aria-label="${label}" id="st${id}" title="${label}">${icon(ic)}</button>`;
 root.innerHTML=`<div class="fsx-shell">
 <div class="fsx-stage">
  <div class="fsx-preview" tabindex="0" id="stScroll"><div id="stPaper"><img id="stImage" draggable="false" alt="${t('可缩放的 A1 横版预览','Zoomable landscape preview')}"></div></div>
  <div id="stExplorer" hidden></div>
  <div class="fsx-tools"><div class="t53-switch"><button type="button" id="stBoard">A1　${t('展板','Board')}</button><button type="button" id="stStudy">${t('平面与剖面','Plan + section')}</button></div>
   <div id="stZoom">${tool('Minus','minus',t('缩小','Zoom out'))}<output id="stPercent">100%</output>${tool('Plus','plus',t('放大','Zoom in'))}${tool('Fit','scan',t('整页','Fit page'))}</div>
   <span id="stHint"></span></div>
 </div>
 <aside class="fsx-panel">
   <div class="fsx-intro"><small>FLOWLINE　/　A1</small>
     <strong>${t('场地水文展板','Site hydrology board')}</strong>
     <span>${t('已核对两版设计与改造参数','Matched designs and retrofit parameters')}</span>
   </div>
   <div class="fsx-controls">
   <label>${t('展板标题','Sheet title')}<input maxlength="64" id="stTitle" type="text" spellcheck="false" placeholder="${t('一场雨，两种地表','One storm, two surfaces')}"></label>
   <div class="fsx-row">
    <label>${t('改造区','Zone')}<select id="stZone"></select></label>
    <label>${t('剖切方向','Section line')}<select id="stAngle">${options([['',t('自动选线','Automatic')],['0','X　0°'],['45','45°'],['90','Y　90°'],['-45','−45°'],['custom',t('自定角度','Custom')]])}</select></label>
   </div>
   <label id="stAngleField" hidden>${t('从 +X 逆时针旋转（度）','CCW from +X (degrees)')}<input id="stDegrees" type="number" min="-180" max="180" step="any" value="30"></label>
   <output id="stCut"></output>
   <div class="fsx-time"><div><b>${t('报告时刻','Report time')}</b><span id="stIndex"></span></div>
      <strong id="stDate"></strong>
      <input aria-label="${t('报告序号','Report number')}" type="range" id="stRange" min="1" step="1">
      <div class="fsx-peaks">${peak('localA',t('选区 A 峰时','Zone A peak'))}${peak('localB',t('选区 B 峰时','Zone B peak'))}${peak('allA',t('全场 A 峰时','System A peak'))}${peak('allB',t('全场 B 峰时','System B peak'))}</div>
   </div>
   <div id="stResult"></div>
   <div class="fsx-source"><div><b>Paint.json</b><span id="stSource"></span></div>
     <small>${t('取自原方案的改造包。更换时请选择配套的 Paint.json。','From the original design. Choose a matching Paint.json to replace.')}</small>
     ${button('studyFile',t('更换改造包','Change paint package'),'folder-open')}
     ${button('studyRestore',t('从 Study.json 恢复排版','Restore from Study.json'),'file-code')}
   </div></div>
 </aside>
 </div>`;
 const scroll=q('Scroll'),paper=q('Paper'),img=q('Image');
 function fit(scale=zoom,at=null){
   if(scroll.hidden)return;
   const rect=scroll.getBoundingClientRect();
   const ox=at?at.clientX-rect.left:rect.width/2,oy=at?at.clientY-rect.top:rect.height/2;
   const fx=(scroll.scrollLeft+ox-paper.offsetLeft)/Math.max(1,paper.offsetWidth);
   const fy=(scroll.scrollTop+oy-paper.offsetTop)/Math.max(1,paper.offsetHeight);
   zoom=Math.max(1,Math.min(4,scale));
   const v=Math.min(rect.width-42,(rect.height-42)*841/594);
   paper.style.width=Math.max(220,v*zoom)+'px';
   q('Percent').value=Math.round(zoom*100)+'%';
   q('Minus').disabled=zoom===1;q('Plus').disabled=zoom>=4;
   scroll.scrollLeft=paper.offsetLeft+fx*paper.offsetWidth-ox;
   scroll.scrollTop=paper.offsetTop+fy*paper.offsetHeight-oy;
   scroll.classList.toggle('fsx-zoom',zoom>1);
 }
 const explorer=SectionView(q,t,fit);
 const ro=new ResizeObserver(()=>fit());ro.observe(scroll);
 q('Fit').onclick=()=>fit(1);
 q('Plus').onclick=()=>fit(zoom*1.35);q('Minus').onclick=()=>fit(zoom/1.35);
 scroll.onwheel=e=>{e.preventDefault();fit(zoom*(e.deltaY<0?1.2:1/1.2),e)};
 scroll.onpointerdown=e=>{if(zoom>1&&e.button===0){drag=[e.clientX+scroll.scrollLeft,e.clientY+scroll.scrollTop];scroll.setPointerCapture(e.pointerId)}};
 scroll.onpointermove=e=>{if(drag){scroll.scrollLeft=drag[0]-e.clientX;scroll.scrollTop=drag[1]-e.clientY}};
 scroll.onlostpointercapture=()=>drag=null;
 scroll.ondblclick=e=>fit(zoom>1?1:2.1,e);
 const format=(x)=>x.toLocaleString(ls==='zh'?'zh-CN':'en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 function showTime(){
   const info=state.measures,i=Number(q('Range').value);
   q('Index').textContent=i+' / '+info.samples;
   const ms=Date.parse(info.start+'Z')+(i-1)*info.step_s*1000;
   q('Date').textContent=new Date(ms).toISOString().slice(0,19).replace('T','  ');
 }
 function draw(v,reset=true){
   state=v;explorer.update(v);
   const info=v.measures;
   q('Zone').innerHTML=options(v.zones.map(z=>[z,z]));q('Zone').value=v.id;
   q('Angle').value=v.angle==null?'':([0,45,90,-45].includes(v.angle)?String(v.angle):'custom');
   q('AngleField').hidden=q('Angle').value!=='custom';
   if(v.angle!=null)q('Degrees').value=v.angle;
   q('Cut').textContent='A – A′    '+v.actual.toFixed(1)+'°    /    '+format(v.length)+' m';
   q('Title').value=v.title;
   q('Range').max=info.samples;q('Range').value=info.report;showTime();
   q('Source').textContent=v.sample?t('示例','Study'):'A  '+v.inputs[0];
   img.src=v.preview;
   const m=info.zone_values;
   q('Result').innerHTML=`<small>${t('选区同刻径流','Zone runoff at this time')}　/　${esc(info.unit)}</small><div><b>A　${format(m.a.value)}</b><b>B　${format(m.b.value)}</b></div>`;
   if(reset)q('Saved').innerHTML=''
   bottom.querySelector('[data-duo=studySave]').disabled=false;
   q('Result').classList.remove('fsx-stale');
 }
 function pending(){
   if(q('Zone').value===state.id && (q('Angle').value==='custom'?(q('Degrees').value!==''&&+q('Degrees').value===state.angle):q('Angle').value===(state.angle==null?'':String(state.angle))) && q('Title').value===state.title && +q('Range').value===state.index+1){
     bottom.querySelector('[data-duo=studySave]').disabled=false;q('Result').classList.remove('fsx-stale');return;
   }
   bottom.querySelector('[data-duo=studySave]').disabled=true;
   q('Result').classList.add('fsx-stale');
 }
 function optionsNow(){
   const angle=q('Angle').value;
   if(angle==='custom'&&(!q('Degrees').value||!q('Degrees').checkValidity()))throw Error(t('角度应在 −180° 至 180° 之间。','Choose an angle from −180° to 180°.'));
   return {lang:ls,ticket:state.ticket,id:q('Zone').value,index:+q('Range').value-1,
           title:q('Title').value,angle:angle===''?null:Number(angle==='custom'?q('Degrees').value:angle)};
 }
 function update(){run('studyUpdate')}
 for(const id of ['Zone','Range','Degrees','Title']){
   q(id).oninput=()=>{pending();if(id==='Range')showTime()};
   q(id).onchange=update;
   if(['Title','Degrees'].includes(id))q(id).onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();e.target.blur()}};
 }
 q('Angle').onchange=()=>{q('AngleField').hidden=q('Angle').value!=='custom';pending();update()};
 for(const b of root.querySelectorAll('[data-peak]'))b.onclick=()=>run('studyUpdate',b.dataset.peak);
 draw(initial);fit(1);
 return {
   dispose:()=>{ro.disconnect();explorer.dispose()},
   handle:async(op,val)=>{
     if(op==='studyBack'){await req('studyClose',{ticket:state.ticket});return 'back'}
     if(op==='studyReveal'){await req('studyReveal',{ticket:state.ticket});return}
     if(op==='studyRestore'){
        message(t('选择本次改造导出过的 Study.json…','Choose a Study.json for this retrofit…'));
        const next=await req('studyRestore',{lang:ls,ticket:state.ticket});
        if(next)draw(next);
        message();return;
     }
     if(op==='studySave'){
        message(t('选好位置后将生成分层 PSD、印刷图纸与剖面数据，请稍候…','Choose a folder. Preparing layered artwork and section files…'));
        const extra=explorer.models();
        if(extra.hosts.length)message(t('正在准备图纸与模型副本，完成复核后将一起保存…','Verifying the artwork and native copies before saving…'));
        const v=await req('studySave',{ticket:state.ticket,...extra});
        message();if(!v)return;
        q('Saved').innerHTML=button('studyReveal',t('文件夹','Open folder')+' · '+v.files.length,'folder-open');
        message(t('已导出 ','Saved ')+v.folder+'　/　'+v.sheet.base+'　·　'+v.sheet.native_type+t(' 个文字层',' type layers'));return;
     }
     try{
       message(op==='studyFile'?t('选择所配套的 Paint.json，保留同目录的 Manifest.json。','Choose Paint.json next to its Manifest.json.'):t('正在排版…','Updating sheet…'));
       const args={...optionsNow(),peak:val};
       const next=await req(op==='studyFile'?'studyOpen':'studyPreview',args);
       if(next)draw(next);else draw(state,false);
       message();
     }catch(e){draw(state,false);throw e}
   }
 }
}
