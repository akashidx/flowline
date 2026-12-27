'use strict';
window.MoveStudio=(()=>{
 let loading=false
 async function open({send,p,option,picked,t,lang,trigger,onUse,direct=false}){
   if(loading||document.querySelector('#move67'))return
   const id=option.score.id,initial={ticket:p.ticket,id,lang}
   loading=true;trigger.disabled=true
   let ctx
   try{ctx=await send('moveOpen',initial)}
   finally{loading=false;trigger.disabled=false}
   if(!trigger.isConnected)return
   const {nonce,items,formats}=ctx
   let busy=false,current,dx=0,dy=0,stamp=0,timer,serial=Promise.resolve(),checked=null,closed=false
   const popup=document.createElement('dialog')
   popup.id='move67'
   const key=q=>popup.querySelector(q),by=id=>key('#mv'+id)
   const act=(op,label,cls='',attrs='')=>`<button type="button" class="${cls}" data-move="${op}" ${attrs}>${label}</button>`
   const text=(code,value)=>by(code).textContent=value
   const format=(x,d=3)=>x.toFixed(d)
   const method=m=>m==='rg'?t('雨水花园','Rain garden'):t('铺装透水化','Paving conversion')
   const scope=t('平移分块','Move footprint')
   const modelNames=formats.map(s=>s==='.skp'?'SketchUp':'Blender').join(' + ')
   popup.setAttribute('aria-label',scope)
   popup.innerHTML=`<header><div><strong>${scope}</strong>　${t('方案','Option')} ${String(ctx.number).padStart(2,'0')}　/　${esc(id.slice(0,8))}</div><div>${act('help',t('手册 F1','Guide F1'))}${act('steps',t('如何改图','Edit guide'))}${act('exit',t('返回比选','Back to options'),'mv-ghost')}</div></header>
    <section class="mv-main"><div class="mv-left">
      <div class="mv-strip"><span id="mvIdentify"></span><div>${act('local',t('局部','Local'))}${act('zone',t('本区','Parcel'))}${act('site',t('全场','Site'))}${act('both',t('看两处','Fit both'))}${act('minus','−','',`aria-label="${t('缩小','Zoom out')}"`)}${act('plus','+','',`aria-label="${t('放大','Zoom in')}"`)}</div></div>
      <div id="mvBoard" tabindex="0" role="group" aria-label="${t('平面图，用方向键移动所选分块','Map, arrow keys move the selected part')}"></div>
      <div class="mv-key">${[['#f3bd86','原位','Original'],['#168569','提案','Proposed'],['#94b9ca','同案分块','Other parts'],['#e4a977','禁改','Exclusions'],['#386995','净距','Clearance']].map(([c,z,e],i)=>`<span><i style="background:${c}" class="l${i}"></i>${t(z,e)}</span>`).join('')}</div>
      <div class="mv-hint">${t('拖动绿色分块，或按方向键移 0.1 m，按住 Shift 移 1 m。拖底图平移视野，滚轮缩放。','Drag the green footprint or use arrow keys for 0.1 m steps. Hold Shift for 1 m. Pan the map and scroll to zoom.')}</div>
    </div>
    <aside>
      <label for="mvPart">${t('01　要移动哪一块','01　Choose a footprint')}</label>
      <select id="mvPart">${items.map((row,k)=>`<option value="${k}">${esc(row.zone)} · ${method(row.method)} · ${t('第 ','Part ')}${row.index}${t(' 块','')}　${format(row.area,2)} m²</option>`).join('')}</select>
      <div class="mv-line"><b>${t('02　相对原位的偏移','02　Offset from original')}</b>${act('reset',t('复位','Reset'))}</div>
      <div class="mv-xy"><label>${t('X 向右为正','X right')} · m<input type="number" id="mvDX" step="0.1" value="0"></label><label>${t('Y 向上为正','Y up')} · m<input type="number" id="mvDY" step="0.1" value="0"></label></div>
      <div class="mv-line"><b>${t('03　检查最近限制','03　Check clearance')}</b></div>
      <div id="mvReport" aria-live="polite"></div>
      <div class="mv-line"><b>${t('04　设计软件改图','04　Design app exchange')}</b></div>
      <p>${t('另存 Move.psd，只移动顶部 FL_MOVE 图层。每份文件只对应上面选中的一块。','Save a copy of Move.psd. Move only the top FL_MOVE layer. Each file is tied to one selected footprint.')}</p>
      <div class="mv-cmd">${act('template',t('导出移动底图','Export Move.psd'))}${act('read',t('读回副本','Read copy'))}</div>
      <p id="mvSoftware">${formats.length?t('也可读入最近一次落位的单块平移副本。','Also accepts a single-part translation from the latest placement.')+' '+modelNames:t('要读回三维副本，请先从比选页的「三维落位」导出本轮模型。','To work in 3D, use Place in 3D from the shortlist first.')}</p>
    </aside></section>
    <footer><div id="mvMessage" role="status"></div>${act('inflow',t('接水试算','Test inflow'),'mv-primary','hidden')+act('reveal',t('查看目录','Folder'),'','hidden')+(ctx.terrain?act('relief',t('看剖面与轴测','Terrain detail'),'','disabled'):'')+act('preview',t('预览 A3','Preview A3'),'','disabled')+act('save',t('保存改图…','Save revision…'),'mv-primary','disabled')}</footer>`
   document.body.appendChild(popup);popup.showModal()
   const command=(action,data={})=>{
     const item=items[current],body={...initial,nonce,zone:item.zone,index:item.index,...data}
     const next=serial.then(()=>send(action,body))
     serial=next.catch(()=>{})
     return next
   }
   const msg=(s,err=false)=>{
     text('Message',s)
     by('Message').classList.toggle('mv-bad',err)
   }
   const button=op=>key('[data-move="'+op+'"]')
   function sync(){
      popup.setAttribute('aria-busy',String(busy))
      button('inflow').hidden=items[current].method!=='rg'||!!p.volume_only
      key('.mv-main').inert=busy
      for(const b of popup.querySelectorAll('button'))b.disabled=busy||(b.dataset.move==='inflow'&&!(checked?.allowed||checked?.cause==='unchanged'))||(['preview','relief','save'].includes(b.dataset.move)&&!checked?.allowed)
   }
   function forget(){
      checked=null;button('reveal').hidden=true
      sync()
   }
   const map=ShiftMap(by('Board'),p,items,t,{busy:()=>busy,change:(x,y)=>set(+x.toFixed(3),+y.toFixed(3))})
   const boundary=(kind,name)=>({zone:t('本区边界','Boundary'),part:t('其他分块','Other part'),exclusion:t('禁改区','Exclusion'),other_zone:t('邻区','Next parcel')}[kind]||'')+' '+name
   function display(report){
      checked=report;sync()
      const {cause,before,distance,required,limit,kind,allowed}=report
      const prompt={
        invalid:t('数据未能核对，请重新打开。','Cannot verify the layout. Reopen it.'),
        unchanged:t('这是原位。拖动分块开始调整。','Original location. Drag the footprint to start.'),
        zone:t('碰到本区边界，请向内移。','Crosses this zone. Move inward.'),
        outside:t('已移出原分区，请移回。','Outside this parcel. Move it back.'),
        part:t('与另一分块相交，请让开。','Overlaps another part. Move clear.'),
        other_zone:t('跨入邻区，请移回。','Enters another parcel. Move back.'),
        exclusion:t('碰到禁改区，请让开。','Touches an exclusion. Move clear.'),
        setback:t('不足规定退距，请向远离限制线的方向移。','Setback not met. Move away from the constraint.'),
        ok:t('通过平面检查','Plan check passed')
      }[cause]||t('请核对范围','Check the footprint')
      const row=(k,a)=>`<div><span>${k}</span><b>${esc(String(a))}</b></div>`
      by('Report').className=allowed?'good':cause==='unchanged'?'':'bad'
      by('Report').innerHTML=`<b>${prompt}</b>
       ${row(t('原位 → 当前','Before → now'),format(before)+' → '+format(distance)+' m')}
       ${row(t('要求退距','Required'),format(required)+' m')}
       ${row(t('最近限制','Constraint'),boundary(kind,limit))}
       ${row(t('直线位移','Shift'),format(Math.hypot(dx,dy))+' m')}`
      map.set(dx,dy,report)
      if(direct){
         direct=false
         if(items[current].zone===picked&&items[current].method==='rg'&&!button('inflow').disabled)button('inflow').click()
      }
   }
   function set(x,y,fill=true){
      const ticket=++stamp
      clearTimeout(timer)
      forget()
      if(!Number.isFinite(x)||!Number.isFinite(y)||Math.max(Math.abs(x),Math.abs(y))>=1e8){
         text('Report',t('请输入有效的 X 和 Y 距离。','Enter valid X and Y offsets.'))
         msg(t('数值未填写完整。','Missing values.'),true);return
      }
      dx=x;dy=y
      if(fill){by('DX').value=+dx.toFixed(8);by('DY').value=+dy.toFixed(8)}
      map.set(dx,dy)
      by('Report').className='';text('Report',t('核对中…','Checking…'))
      msg(t('只调整平面位置。分区、面积和原 SWMM 输入不变。需另核实际接水路径。','Same area, catchment and SWMM input. Verify real drainage paths separately.'))
      timer=setTimeout(async()=>{
         if(ticket!==stamp||closed)return
         try{const reply=await command('moveCheck',{dx,dy})
           if(ticket===stamp&&!closed)display(reply)
         }catch(e){if(ticket===stamp&&!closed){msg(e.message,true);text('Report',t('没有可用读数','Unavailable'))}}
      },70)
   }
   function select(k){
      current=k;by('Part').value=String(k)
      const b=items[k]
      map.select(b)
      text('Identify',b.zone+'   /   '+method(b.method)+'   ·   '+format(b.area,2)+' m²')
      set(0,0)
   }
   function modal(title,html,style=''){
      const dlg=document.createElement('dialog')
      dlg.className='mv-dialog '+style
      dlg.innerHTML=`<header><strong>${title}</strong>${act('back',t('返回','Back'))}</header><section>${html}</section>`
      dlg.oncancel=e=>{e.preventDefault();dlg.close();dlg.remove()}
      popup.appendChild(dlg);dlg.showModal()
      return dlg
   }
   function steps(){
      modal(t('怎样移动一块设施','Moving a single footprint'),`
      <h3>${t('直接在平面图上试','Work in plan')}</h3>
      <p>${t('先选分区与块号。点「本区」看完整边界，移动色块或输入相对原位的 X、Y。蓝虚线指向最近限制。点「看两处」同时查看原位、提案与限制位置。','Select a parcel and part. Use Parcel to see the boundary. Drag or enter X and Y offsets. The blue dashed line points to the nearest constraint. Fit both shows both positions and the constraint.')}</p>
      <h3>Photoshop    /    Move.psd</h3>
      <p>${t('点「导出移动底图」，底图始终从原位生成。另存副本，用移动工具仅平移 FL_MOVE，保留画布和底图。不能缩放、旋转或重画。回到同一分块，读回 PSD。排版图 Shift.psd 不能用来改位置。','Export Move.psd from the original layout. Save a copy, then use Move on FL_MOVE only. Keep the canvas and base. No resizing, rotation or repainting. Read the copy into the same part. Shift.psd is for presentation only.')}</p>
      <h3>SketchUp   /   Blender</h3>
      <p>${t('先在比选页用「三维落位」导出本轮模型。在原件旁另存 Choices 模型副本，只在 XY 平面平移同一块的编辑轮廓，保持名称、用途和面积。若从修订版接着移，请将副本和记录保存在同一修订目录。其他多块改绘请用三维落位里的「读回改绘」。','Use Place in 3D on the shortlist first. Keep the copy next to its placement or revision records. Move only the matching XY outline. Preserve name, use and area. For multiple edits, use Read edit in 3D placement.')}</p>
      <p class="mv-info">${t('一次只保存一块的变化。换块会丢弃未保存的试移。没有底模时不判断坡度、竖向或真实汇水。','Save one moved part at a time. Switching parts clears the preview. No terrain, grade or real drainage is inferred from a plan.')}</p>`)
   }
   function saveDialog(){
      if(!checked?.allowed)return
      const b=items[current]
      const d=modal(t('另存平移方案','Save a separate revision'),`
       <h3>${esc(b.zone)}  /  ${method(b.method)}  ·  ${b.index}　　${format(b.area,2)} m²</h3>
       <p>X　${format(dx)} m　　 Y　${format(dy)} m　　 ${t('净距','Clearance')}　${format(checked.distance)} m</p>
       <p>${t('另存 A3 核对图、轮廓 DXF 与 CSV、原现状和选案 INP、位置记录。计算输入没有改变。未改动的图纸和当前工程保留。','Save an A3 review, DXF and CSV footprints, both INP files and location records. Model inputs are unchanged. Existing files and your project are preserved.')}</p>
       ${ctx.terrain?`<label class="mv-toggle"><input type="checkbox" id="mvGround" checked> ${t('附原地形、剖面和轴测对照图','Include the terrain, profile and axonometric comparison')}</label>`:''}
       ${modelNames?`<label class="mv-toggle"><input type="checkbox" id="mvModels" checked> ${t('同时按原地形出三维副本','Also update terrain models')}　${modelNames}</label>
       <p>${t('使用本次首次落位的原件重做地形投影，保存贴地详图。核对前请勿移动原件。','The original placement files are required to reproject onto the terrain and save revised details.')}</p>`:''}
       <p class="mv-info">${t('选择已存在的父目录。将在里面新建独立文件夹。此平移不改变原始模拟得分。','Choose a parent folder. A separate directory will be created. The original simulation score stays fixed.')}</p>
       ${act('confirm',t('选目录并保存','Choose folder and save'),'mv-primary')}`)
      if(by('Models')){
         const keep=()=>{by('Ground').disabled=by('Models').checked;if(by('Ground').disabled)by('Ground').checked=true}
         by('Models').onchange=keep;keep()
      }
   }
   async function job(note,worker){
     if(busy)return
     busy=true;sync()
     msg(note)
     try{await worker()}
     catch(e){msg(e.message||String(e),true)}
     finally{busy=false;sync()}
   }
   async function close(){
     if(busy||closed)return
     closed=true;stamp++;clearTimeout(timer)
     try{await command('moveClose')}catch(e){}
     popup.close();popup.remove();trigger.focus({preventScroll:true})
   }
   async function action(e){
     const b=e.target.closest('button[data-move]')
     if(!b||b.disabled||busy)return
     const op=b.dataset.move
     if(op==='exit')return close()
     if(op==='help')return api('manual',{page,learn:'shift'})
     if(op==='steps')return steps()
     if(op==='back'){const d=b.closest('dialog');d.close();d.remove();return}
     if(op==='reset')return set(0,0)
     if(op==='plus'||op==='minus')return map.adjust(op==='plus'?1.35:1/1.35)
     if(['local','zone','site','both'].includes(op))return map.fit(op)
     if(op==='reveal')return command('reveal')
     if(op==='inflow'){
       if(!checked||button('inflow').hidden)return
       let selected=null
       await job(t('核对分区和花园…','Verifying the parcel and garden…'),async()=>{
          const input={action:'open',dx,dy}
          const info=await command('intake',input)
          const item=items[current]
          const sendJob=data=>command('intake',{dx,dy,...data})
          const cancel=()=>send('intakeStop',{...initial,nonce,study:info.study})
          selected=await IntakeStudio.open(info,t,data=>data==='reveal'?command('reveal'):sendJob(data),cancel,button('inflow'))
          msg(t('试算没有替换原案。需要时可单独打开已保存的 Trial.inp。','The original is unchanged. Open a saved Trial.inp separately to work on it.'))
       })
       if(selected){await close();onUse(selected)}
       return
     }
     if(op==='template'){
        await job(t('生成原位移动底图…','Drawing the registered template…'),async()=>{
          const response=await command('moveTemplate')
          if(!response)return msg(t('已取消。','Cancelled.'))
          msg(response.folder+'   /   Move.psd   ·   '+format(response.ppm,3)+' px/m · '+t('另存副本，只移动 FL_MOVE。','Save a copy. Move FL_MOVE only.'))
          button('reveal').hidden=false
        });return
     }
     if(op==='read'){
        await job(t('检查来源与轮廓…','Checking origin and outline…'),async()=>{
          let response
          try{response=await command('moveRead')}
          catch(e){
            msg(t('未载入，图中仍为上次位置。','Not loaded. The previous position is still shown. ')+(e.message||String(e)),true)
            return
          }
          if(!response)return msg(t('未选择副本，位置未变。','No copy selected. Position unchanged.'))
          ++stamp;clearTimeout(timer);button('reveal').hidden=true
          dx=response.dx;dy=response.dy
          by('DX').value=+dx.toFixed(8);by('DY').value=+dy.toFixed(8)
          display(response);map.fit('both')
          const details=(response.registered?t('   /   套图起点 ','   /   Sheet offset ')+response.registered.map(v=>format(v,3)).join(', ')+' m':'')+(response.pixels?'   /   '+response.pixels.join(', ')+' px':'')
          msg(response.source+details+'   ·   '+t('已读回预览。面积不变，保存前请核对位置和限制。','Preview loaded. Same area. Check location and constraints before saving.'))
        });return
     }
     if(!checked?.allowed)return
     if(op==='preview'||op==='relief'){
       await job(t('绘制局部核对图…','Drawing a detail…'),async()=>{
         const terrain=op==='relief'
         const src=await command('moveSheet',{dx,dy,terrain})
         const d=modal(terrain?t('剖面与轴测 · A3','Terrain detail · A3'):t('移位核对 · A3','Footprint review · A3'),`<img alt="${scope}" src="${src}">`,'mv-full')
         const im=d.querySelector('img')
         im.onclick=()=>im.classList.toggle('mv-large')
         msg(t('点图可放大或缩回。','Click the sheet to zoom.'))
       });return
     }
     if(op==='save')return saveDialog()
     if(op==='confirm'){
       const models=!!by('Models')?.checked,terrain=!!by('Ground')?.checked
       const dlg=b.closest('dialog');dlg.close();dlg.remove()
       await job(t('复核并生成新图纸与文件…','Validating and writing revision files…'),async()=>{
          const output=await command('moveSave',{dx,dy,models,terrain})
          if(!output)return msg(t('未选择输出位置。','No destination selected.'))
          msg(t('已保存 ','Saved ')+output.folder+'  ·  '+(models?modelNames+' + ':'')+'A3 / DXF / INP')
          button('reveal').hidden=false
       })
     }
   }
   popup.onclick=e=>action(e).catch(x=>msg(x.message||String(x),true))
   popup.onkeydown=e=>{if(e.key==='F1'){e.preventDefault();e.stopPropagation();if(!busy)api('manual',{page,learn:'shift'}).catch(x=>msg(x.message,true))}}
   popup.oncancel=e=>{e.preventDefault();close()}
   by('Part').onchange=e=>select(+e.target.value)
   by('DX').oninput=by('DY').oninput=()=>set(by('DX').valueAsNumber,by('DY').valueAsNumber,false)
   select(Math.max(0,items.findIndex(row=>row.zone===picked)))
   by('Board').focus({preventScroll:true})
 }
 function pending(){
    const span=document.querySelector('#mvMessage')
    if(span)span.textContent=lang==='en'?'Still working. Wait for the revision to finish.':'正在处理，请等本次改图完成再退出。'
 }
 return {open,pending}
})()
