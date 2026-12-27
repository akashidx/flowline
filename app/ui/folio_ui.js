'use strict'
window.Folio71=(()=>{
 function open(t,root,send,base,models,first,showFolder,help,done,study=null){
   const d=document.createElement('dialog')
   d.id='folio71'
   const q=s=>d.querySelector(s)
   const action=(op,word,mods='')=>`<button type="button" data-folio="${op}" ${mods}>${word}</button>`
   const sel=k=>q('[data-folio="'+k+'"]')
   const helptext=[
      t('同一场雨，三种尺度','One storm at three scales'),
      t('01   全场落位','01   Site placement'),t('02   原地面','02   Ground'),
      t('03   花园构造','03   Garden section'),t('04   入口探查','04   Inlet'),
      t('05   径流过程','05   Runoff'),t('06   四步对照','06   Four inputs')]
   const views=[[0,0,1680,1188],[27,164,393,602],[417,164,769,602],[1179,164,486,602],[25,775,392,290],[420,775,600,290],[1023,775,642,290]]
   let active=0,busy=false,shot=first,finished=null,pointer=null,scale=1,exit=()=>{}
   function explain(){
      const b=shot.info
      return [
        b.ground?t('先找分区，再核对地形和 A 构造。点上方六个按钮，或按 1 至 6 逐块读图。','Locate the parcel, then check the ground and section A. Choose a view or press 1–6.'):t('先找分区，再核对分块位置和 A 构造。点上方六个按钮，或按 1 至 6 逐块读图。','Locate the parcel, then check the footprint and section A. Choose a view or press 1–6.'),
        t('大圈只标位置。这里标出单块面积。点「全图」对照全场和分区的合计。','The large ring marks one piece. Choose Fit for the site and parcel totals.'),
        b.ground?t('这是原地面。点植和切块底座仅作示意，垂向放大倍数见图。','Existing ground. Plants and base are illustrative. Check the vertical exaggeration.'):t('当前只能核对平面。右图的 X、Y 是分块外包尺寸与本地坐标。','Plan only. Read the XY envelope and centroid at right.'),
        t('围蓄高度是模型上限。对比 05、A、B 的花园表出，数值按本区全部单元统计。','Storage height is a limit. Compare surface outflow for all units here across 05, A and B.'),
        b.probe&&b.ground?t('探查点 A 到花园边缘 B。图旁标有独立的垂向倍率。遇到回升先核实路缘。','Probe A to edge B. Check vertical scale and curb heights.'):t('只改变硬地接入比例，查看原构造的表面出流。要判断高差，需先在原地面选点。','Only the routed share varies. Probe existing ground before judging the grade.'),
        t('三条线重合时看下方差值。彩色短线画的是同刻差，向下表示 A 更低。','For overlapping curves, read the lower difference strip. Down means A is below 05 at that time.'),
        t('第一行与末行比较整套改造。比较末两行才能单独看构造。全场峰值按保存点读取。','First to last measures the complete redesign. Only the final pair isolates layer changes. Peaks use saved times.')]
   }
   d.innerHTML=`<header><div><b>${study?t('练习 · 一起读图','Read a real sheet'):t('综合评图','Design review')}</b><span>840 × 594 mm</span></div><div>
       ${action('guide',t('图解 F1','Guide F1'))}${action('back',study?t('回到课堂','Back to class'):t('返回九格','Back to grid'))}</div></header>
     <div class="fl-body">
     <div class="fl-stage"><div class="fl-view" tabindex="0" aria-label="${t('图纸预览','Drawing preview')}"><div class="fl-paper"><img draggable="false" alt="${helptext[0]}"></div></div>
      <div class="fl-tools">${action('fit',t('全图','Fit'))}${action('minus','−',`aria-label="${t('缩小','Zoom out')}"`)}<output></output>${action('plus','+',`aria-label="${t('放大','Zoom in')}"`)}
      <small>${t('按住拖动   /   双击放大','Drag to pan   /   Double-click to zoom')}</small></div></div>
     <div class="fl-side">
       <strong class="fl-index"></strong><div class="fl-hints">${helptext.slice(1).map((s,i)=>action(i+1,s)).join('')}</div>
       <p id="flExplain"></p><p id="flRisk"></p>
       <div id="flQuiz" hidden></div>
       <div class="fl-delivery"><div><strong>${t('图纸语言','Sheet language')}</strong>${action('lang','')}</div>
       <p>${t('彩色总图与分图、可编辑 PSD、DXF、试算表和 INP。','Large sheet, details, layered PSD, DXF, tables and INP.')}</p>
       <div class="fl-native">${models.map(k=>`<label><input type="checkbox" data-tool="${k}">${k==='blend'?'Blender':'SketchUp'}</label>`).join('')}</div>
       <p id="flModels"></p>
       <label class="fl-edit"><input type="checkbox" id="flEdit">${t('附可回传的改图副本','Add placement work copies')}</label>
       <p id="flFiles" aria-live="polite"></p>
       ${action('save',t('导出整套…','Export set…'),'class="sc-primary"')}
       ${action('folder',t('打开目录','Open folder'),'hidden')}
       <p id="flReply" role="status"></p></div>
     </div></div>`
   const img=q('img'),paper=q('.fl-paper'),viewport=q('.fl-view')
   if(study){d.classList.add('fl-class');q('.fl-delivery').hidden=true;q('#flQuiz').hidden=false}
   function scaleTo(n,cx=.5,cy=.5,px=viewport.clientWidth/2,py=viewport.clientHeight/2){
      const w=viewport.clientWidth,h=viewport.clientHeight
      scale=Math.max(.1,Math.min(4,n))
      img.style.width=Math.round(1680*scale)+'px';img.style.height=Math.round(1188*scale)+'px'
      const [a,b,r,s]=views[active]
      img.style.left=-Math.round(a*scale)+'px';img.style.top=-Math.round(b*scale)+'px'
      paper.style.width=Math.round(r*scale)+'px';paper.style.height=Math.round(s*scale)+'px'
      paper.style.marginTop=Math.max(0,(h-s*scale)/2)+'px'
      viewport.scrollLeft=cx*r*scale-px
      viewport.scrollTop=cy*s*scale-py
      q('output').textContent=Math.round(100*scale)+'%'
   }
   function frame(i){
      active=i
      const [x,y,w,h]=views[i]
      img.alt=sel(i)?.textContent||helptext[0]
      scaleTo(Math.min((viewport.offsetWidth-12)/w,(viewport.offsetHeight-12)/h))
      for(let k=1;k<=6;k++)sel(k).setAttribute('aria-pressed',String(i===k))
      q('#flExplain').textContent=study&&i?'':explain()[i]
      if(study)study(d,active,frame)
   }
   function zoom(r,x=viewport.clientWidth/2,y=viewport.clientHeight/2){
      const outer=viewport.getBoundingClientRect(),inner=paper.getBoundingClientRect()
      if(!inner.width)return
      scaleTo(scale*r,(outer.left+x-inner.left)/inner.width,(outer.top+y-inner.top)/inner.height,x,y)
   }
   function status(msg,flag=false){
      const label=q('#flReply')
      label.textContent=msg;label.classList.toggle('sc-bad',flag)
      if(msg)label.scrollIntoView({block:'nearest'})
   }
   const linked=()=>['skp','blend'].filter(k=>shot.info.bound.includes('.'+k)&&q('[data-tool="'+k+'"]')?.checked)
   function editInfo(){
      const list=q('#flEdit').checked?['Move.psd',...linked().map(k=>'Choices.'+k)]:[]
      q('#flFiles').textContent=list.length?list.join(' · ')+t('。只回传该分块的位置。',' · Position of this piece only.'):t('另存一份 Photoshop 移动图和已勾选且关联的场地模型。','Adds a PSD movement template and any selected, linked site models.')
   }
   q('.fl-delivery').onchange=editInfo
   function refresh(){
      img.src=shot.image
      const b=shot.info
      q('.fl-index').textContent=b.zone+'   /   '+t('方案 ','Option ')+b.option+'   /   A '+String(b.index).padStart(2,'0')+'   /   B '+String(b.alternate).padStart(2,'0')
      sel(2).textContent=b.ground?helptext[2]:t('02   分块定位','02   Footprint')
      sel(4).textContent=b.probe&&b.ground?helptext[4]:t('04   接水检查','04   Inflow')
      q('#flRisk').textContent=b.risks.join('  ')
      sel('lang').textContent=shot.lang==='zh'?t('中文 → 英文','ZH → EN'):t('英文 → 中文','EN → ZH')
      q('#flModels').textContent=models.length?(b.probe&&b.terrain?t('三维选项另加地面与构造切片，供量测。','Optional terrain and section slices for review.'):t('三维选项另加构造切片。本次没有地形核查图。','Optional section slices. No terrain detail.')):t('本机没有可用的三维接口，仍可保存全部图表。','No 3D tools found. Sheets and tables remain available.')
      editInfo()
      finished=null;sel('folder').hidden=true;frame(active)
   }
   function lock(value){
      if(value)viewport.focus({preventScroll:true})
      busy=value;d.setAttribute('aria-busy',String(busy))
      for(const item of d.querySelectorAll('input,button'))item.disabled=busy
   }
   async function act(op){
      if(busy)return
      if(op==='guide'){await help();return}
      if(op==='back'){exit();return}
      if(study&&['folder','lang','save'].includes(op))return
      if(op==='folder'){await showFolder();return}
      if(op==='fit'){frame(0);return}
      if(op==='plus'||op==='minus'){zoom(op==='plus'?1.35:1/1.35);return}
      if(/^[1-6]$/.test(op)){frame(+op);q('.fl-side').scrollTop=0;return}
      if(!['lang','save'].includes(op))return
      lock(true)
      try{
         if(op==='lang'){
            status(t('正在重排图纸…','Rebuilding sheet…'))
            shot=await send('sectionFolio',{...base,sheetLanguage:shot.lang==='zh'?'en':'zh'})
            refresh();status('');return
         }
         const options=Object.fromEntries([...d.querySelectorAll('[data-tool]:checked')].map(i=>[i.dataset.tool,true]))
         status(t('选目录后将核对并生成整套文件，请保留窗口…','Choose a folder. Keep this window open while files are verified and saved…'))
         const out=await send('sectionIssue',{...base,...options,sheetLanguage:shot.lang,preview:shot.key,edit:q('#flEdit').checked,editModels:linked()})
         if(!out){status(t('已取消，没有新增套图。','Cancelled. No set created.'));return}
         finished=out;sel('folder').hidden=false
         status(out.folder+'　·　'+out.count+t(' 个文件',' files'))
      }finally{lock(false);sel(op).focus({preventScroll:true})}
   }
   function call(op){act(op).catch(e=>status(e.message||String(e),true))}
   d.onclick=e=>{const b=e.target.closest('[data-folio]');if(b)call(b.dataset.folio)}
   d.oncancel=e=>{e.stopPropagation();e.preventDefault();if(!busy)exit()}
   d.onkeydown=e=>{
       e.stopPropagation()
       if(e.key==='F1'){e.preventDefault();call('guide')}
       if(e.ctrlKey||e.altKey||e.metaKey||busy)return
       if(/^[0-6]$/.test(e.key)){e.preventDefault();frame(+e.key);q('.fl-side').scrollTop=0}
       else if(['+','=','-'].includes(e.key)){e.preventDefault();zoom(e.key==='-'?1/1.35:1.35)}
   }
   viewport.ondblclick=e=>{
       const r=viewport.getBoundingClientRect()
       zoom(1.55,e.clientX-r.left,e.clientY-r.top)
   }
   viewport.onpointerdown=e=>{
       if(e.button!==0||e.target!==img)return
       viewport.setPointerCapture(e.pointerId)
       pointer=[e.pointerId,viewport.scrollLeft+e.clientX,viewport.scrollTop+e.clientY]
       viewport.classList.add('fl-moving')
   }
   viewport.onpointermove=e=>{
       if(pointer&&pointer[0]===e.pointerId){
          viewport.scrollLeft=pointer[1]-e.clientX
          viewport.scrollTop=pointer[2]-e.clientY
       }
   }
   viewport.onlostpointercapture=()=>{pointer=null;viewport.classList.remove('fl-moving')}
   const resize=new ResizeObserver(()=>{if(d.open)frame(active)})
   return new Promise(resolve=>{
      root.append(d);d.showModal();refresh()
      resize.observe(q('.fl-stage'))
      exit=()=>{
         if(!d.isConnected)return
         resize.disconnect()
         if(d.open)d.close()
         d.remove()
         try{done(finished)}finally{resolve()}
      }
      d.addEventListener('close',exit,{once:true})
   })
 }
 return {open}
})()
