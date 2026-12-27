'use strict'
window.RainReview=(()=>{
 function open(t,send,cancel,base,packet,showFolder,help,done){
   const d=document.createElement('dialog')
   d.id='rain72'
   const q=s=>d.querySelector(s),all=s=>[...d.querySelectorAll(s)],op=k=>q('[data-r72="'+k+'"]')
   const b=(k,label,attrs='')=>`<button type="button" data-r72="${k}" ${attrs}>${label}</button>`
   const lang=t('zh','en')
   const tr=s=>{const p=(s||'').split(' / ');return p.length===2?t(p[0],p[1]):s||''}
   const fmt=(a,d=3)=>a==null?'—':a.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
   const delta=(v,d=3)=>v==null?'—':(v>=.5*10**-d?'+':'')+fmt(Math.abs(v)<.5*10**-d?0:v,d)
   const id=i=>String(i+1).padStart(2,'0')
   const opts=packet.overview
   const names={original:t('原始降雨','Original'),front:t('前峰重排','Front-loaded'),back:t('后峰重排','Back-loaded'),
     plus20:t('雨量增加 20%','20% more rain'),tail6:t('延长 6 小时','Extend 6 h'),tail24:t('延长 24 小时','Extend 24 h'),fine:t('加密保存','Shorter reports')}
   const roles=['05','A '+id(opts.picks[1]),'B '+id(opts.picks[2])]
   const metrics=[[t('花园表出','Garden outflow'),'surface_m3','m³'],[t('全场保存峰值','Site peak'),'peak_lps','L/s'],[t('全场径流','Site runoff'),'runoff_m3','m³'],[t('花园末存','Final storage'),'storage_m3','m³']]
   let metric=0,selection='original',paper=lang,busy=false,stop=false,closed=false,folder=null,exit,zoom=false
   const title=t('换雨复核','Check other storms')
   d.setAttribute('aria-label',title)
   const original=packet.doc?.selected||['original','front','back','plus20','tail6','fine']
   const excluded=opts.variants.flatMap((r,i)=>r.excluded.length?[roles[i]]:[])
   const legend=opts.variants.map((v,i)=>`<span class="rr-pair rr-${i}"><b>${roles[i]}</b>${fmt(v.height_mm,1)} + ${fmt(v.soil_mm,1)}</span>`).join('')
   const checks=opts.available.map((a,i)=>`${i===4?`<h4>${t('另做诊断 · 不计入场次','Diagnostics · separate')}</h4>`:''}<label class="${!a.available?'off':''}"><input type="checkbox" data-rain="${a.code}" ${original.includes(a.code)&&a.available?'checked':''} ${!i||!a.available?'disabled':''}><span><b>${names[a.code]}</b><small>${esc(tr(a.reason))}</small></span></label>`).join('')
   d.innerHTML=`<div class="rr-head"><div><strong>${title}</strong><span>${esc(opts.zone)}　/　${t('方案','Option')} ${opts.option}　/　${t('接入','Inflow')} ${fmt(opts.variants[0].pct)}%</span></div>
     <div>${b('help',t('读图 F1','Guide F1'))}${b('exit',t('返回九格','Back to grid'))}</div></div>
     <div class="rr-body">
       <div class="rr-rail">
        <div class="rr-title"><strong>${t('01　选复核条件','01　Conditions')}</strong>${b('all',t('全选','Select all'))}</div>
        <div id="rrChecks">${checks}</div>
        <div class="rr-do">${b('run','','class="rr-primary"')}${b('stop',t('停止复核','Stop checks'),'hidden')}</div>
       </div>
       <div class="rr-pages">
         <div class="rr-data">
           <div class="rr-title"><strong>${t('02　同一场地，三组构造','02　Same site, three sections')}</strong><small>${t('表层 + 土层 · mm','Storage + soil · mm')}</small></div>
           <div class="rr-legend">${legend}</div>
           ${excluded.length?`<div class="rr-note">${t('原雨下未过筛','Excluded on original storm')}　${excluded.join(' · ')}</div>`:''}
           <div id="rrData"></div>
         </div>
         <div class="rr-read"><div class="rr-title"><strong>${t('03　逐场判读','03　Read one event')}</strong>${b('matrix',t('↑ 回到对照表','↑ Back to table'))}</div><div id="rrRead"></div></div>
       </div>
     </div>
     <div class="rr-floor"><span id="rrStatus" role="status"></span><div>${b('folder',t('打开目录','Open folder'),'hidden')}${b('plate',t('复核图 A3','A3 sheet'))}${b('save',t('另存复核…','Save checks…'),'class="rr-primary"')}</div></div>`
   const codes=()=>all('[data-rain]:checked').map(i=>i.dataset.rain)
   const ready=()=>!!(packet.ready&&packet.doc&&packet.doc.selected.join()===codes().join())
   const matchingFolder=()=>ready()&&folder&&folder.key===packet.key&&folder.ready===packet.ready&&folder.paper===paper?folder:null
   const setMsg=(msg='',bad=false)=>{q('#rrStatus').textContent=msg;q('#rrStatus').classList.toggle('rr-error',bad)}
   const diag=c=>['fine','tail6','tail24'].includes(c)
   function lock(flag,stoppable=false){
      busy=flag;d.setAttribute('aria-busy',String(flag))
      q('#rrChecks').inert=flag
      for(const btn of all('button'))btn.disabled=flag
      op('stop').hidden=!flag||!stoppable;op('stop').disabled=stop||!stoppable
      op('run').hidden=flag&&stoppable
      op('run').textContent=(ready()?t('再算一次','Rerun'):t('开始复核','Run checks'))+'　·　'+codes().length*3+t(' 次',' runs')
      for(const k of ['save','plate'])op(k).disabled=flag||!ready()
      op('folder').hidden=!matchingFolder()
   }
   function welcome(){
      const art=[[1,3,7,8,4,2,1,1],[8,7,4,3,2,1,1,1],[1,1,1,2,3,4,7,8]]
      q('#rrData').innerHTML=`<div class="rr-story">
        <h2>${t('换了雨，结论还成立吗？','Would the conclusion hold?')}</h2>
        <p>${t('固定位置、面积与接水比例。每个条件都从头计算 05、A 和 B。05 是接水档的原构造。','Keep location, area and routed share fixed. Each condition runs 05, A and B separately. 05 retains the original layers.')}</p>
        <div class="rr-sketch">${art.map((values,n)=>`<div><svg viewBox="0 0 100 72" aria-hidden="true">${values.map((v,k)=>`<rect x="${5+11.5*k}" y="${68-7*v}" width="8.4" height="${7*v}" rx="1.5" fill="${['#306789','#117866','#bc6b39'][n]}"/>`).join('')}</svg><b>${[t('示意雨型','Example'),t('强雨在前','Earlier'),t('强雨在后','Later')][n]}</b></div>`).join('')}</div>
        <p>${t('示意图只说明顺序。合成雨帮助找薄弱处，不能赋予重现期。','Sketches illustrate ordering only. Synthetic tests have no assigned return period.')}</p>
       </div>`
      q('#rrRead').innerHTML=`<h3>${t('读图前先分清三件事','Before you start')}</h3>
       <p>${t('① 花园表出看这一分区所有花园单元的表面出流。全场峰值看所有分区合起来的径流。','① Garden outflow covers all garden units here. The site peak covers all parcels.')}</p>
       <p>${t('② 延长计算可再查末存。原雨结束后，其他来水可能还在继续。','② A longer run checks storage later. Other inflows can continue.')}</p>
       <p>${t('③ 全程报告有溢流，曲线却可能全为零。缩短报告间隔能检查漏掉的短时变化。','③ Short floods may be missing from saved samples. Try shorter reports.')}</p>
       <div class="rr-info">${t('这一步只做复核，保留当前工程和九格选择。','Your project and grid selections stay unchanged.')}</div>`
   }


   const visibleMetric=(row,k)=>fmt(row[k],k==='runoff_m3'&&Number.isInteger(row.resolution_m3)?0:3)
   function compare(rows,key,label){
      if(key==='storage_m3')return t('末存含有初存和延迟来水，不能按高低判优。','Final water includes initial storage and delayed inflow. No ranking.')
      let score=[0,0,0]
      for(const e of rows){
         if(diag(e.code))continue
         const [,a,b]=e.runs,diff=a[key]-b[key]
         const q=key==='surface_m3'?a.garden_resolution_m3:key==='runoff_m3'?a.resolution_m3:0
         const tol=Math.max(.0005,q)+1.e-8
         score[diff< -tol?0:diff>tol?2:1]++
      }
      return label+' · '+t('A 较 B 更低 ','A below B in ')+score[0]+t(' 场，难分 ',' · close ')+score[1]+t(' 场，更高 ',' · higher ')+score[2]+t(' 场。','.')
   }
   function render(){
     if(!ready()){welcome();lock(false);return}
     const doc=packet.doc,summary=doc.summary,rows=doc.events
     const [label,key,unit]=metrics[metric]
     if(!rows.some(r=>r.code===selection))selection='original'
     const current=rows.find(r=>r.code===selection)
     const max=Math.max(.000001,...rows.flatMap(e=>e.runs.map(r=>r[key])))
     const group=summary.comparisons
     const count=summary.count
     const result=`<div class="rr-tally"><b>${t('低于同场 05','Below 05')}</b>${metrics.slice(0,3).map(r=>`<b>${r[0]}</b>`).join('')}
         ${group.map((r,i)=>`<b class="rr-${i+1}">${roles[i+1]}</b>${metrics.slice(0,3).map(m=>`<span>${r.changes[m[1]][0]} <small>/ ${count}</small></span>`).join('')}`).join('')}</div>`
     const warnings=[summary.flooded.length?t('有节点溢流','Floods')+' · '+summary.flooded.map(k=>names[k]).join('、'):'',
         summary.risk.length?t('部分构造有加重','Worse flooding in some cases'):'',
         summary.affected.length?t('有未收敛步，需复核','Review unconverged steps'):''].filter(Boolean)
     const band=`<div class="rr-tabs">${metrics.map(([label],i)=>b('m'+i,label,`aria-pressed="${i===metric}"`)).join('')}</div>
       <div class="rr-matrix">
       <div class="rr-line rr-cap"><b>${label} · ${unit}</b>${roles.map((v,i)=>`<b class="rr-${i}">${v}</b>`).join('')}</div>
       ${rows.map((e,i)=>{
           const text=`<span>${names[e.code]}${e.runs.some(r=>r.flooded)?'<em> ●</em>':''}</span>`+
              e.runs.map((r,k)=>`<span class="rr-num rr-${k}">${visibleMetric(r,key)}<i style="width:${Math.max(0,100*r[key]/max)}%"></i></span>`).join('')
           return (diag(e.code)&&!diag(rows[i-1].code)?`<small class="rr-break">${t('诊断 · 仅原雨','Diagnostics · original rain only')}</small>`:'')+b('row-'+e.code,text,`class="rr-line" aria-pressed="${selection===e.code}"`)
       }).join('')}</div>`
     const ra=rows[0].runs[0]
     const caption=t('只统计上方各场雨，体积差须超过一档，峰值差须超过 0.0005 L/s。场地与花园分度分别为 ',
       'Storms only. A reduction must exceed one volume increment or 0.0005 L/s. Site and garden increments are ')+
       (+ra.resolution_m3.toPrecision(4))+' / '+(+ra.garden_resolution_m3.toPrecision(4))+' m³'
     q('#rrData').innerHTML=band+result+`<div class="rr-opinion">${compare(rows,key,label)}</div><small class="rr-scale">${caption}</small>`+
        (warnings.length?`<div class="rr-note">${warnings.join('　/　')}</div>`:'')+
        doc.failed.map(r=>`<div class="rr-note">${names[r.code]}　${t('未纳入','Skipped')} · ${esc(tr(r.reason))}</div>`).join('')
     read(current)
     lock(false)
   }
   function read(e){
     const [head,a]=e.runs
     const key=e.code,doc=packet.doc
     const x=doc.diagnostics.find(row=>row.parent===key)
     const ids=[...new Set(e.runs.flatMap(r=>Object.keys(r.nodes||{})))]
     const entry=(text,k,digits=3,fn=null)=>`<div class="rr-vals"><span>${text}</span>${e.runs.map((r,i)=>`<span>${fn?fn(r,i):fmt(r[k],digits)}</span>`).join('')}</div>`
     const cap=`<div class="rr-vals rr-cap"><span></span>${roles.map((r,i)=>`<b class="rr-${i}">${r}</b>`).join('')}</div>`
     let html=`<h3>${names[key]}</h3>
       <div class="rr-meta">${fmt(head.rain_mm)} mm　·　${head.step_s} s　·　${head.n} ${t('个保存点','samples')}</div>
       <h4>${t('减去同场 05','Difference from 05')}</h4>${cap}`+
       metrics.map(([name,k,u])=>entry(name+' '+u,k,3,r=>delta(r.delta[k],k==='runoff_m3'&&Number.isInteger(r.resolution_m3)?0:3))).join('')
     if(key.startsWith('tail')){
       html+=`<h4>${t('比原截止点 · m³','Since original end · m³')}</h4>${cap}`+
          entry(t('末存变化','Storage'),'storage_m3',3,r=>delta(r.vs_original.storage_m3))+
          entry(t('累计进水增加','Inflow added'),'',3,(r,i)=>delta(r.inflow_m3-doc.events[0].runs[i].inflow_m3))+
          `<div class="rr-info">${t('延长时段没有新雨，既有来水可能延迟抵达。这里是两个截止点的对照，不能推算排空时间。','No new rain. Delayed inflows can raise final storage. Two end points cannot determine drawdown time.')}</div>`
     }
     if(key==='fine')html+=`<h4>${t('仅缩短原雨报告间隔','Original storm resampled')}</h4>${cap}`+
         entry(t('峰值变化 L/s','Peak Δ L/s'),'',3,r=>delta(r.vs_original.peak_lps))+
         `<p>${t('对照原雨粗步。这里只改变保存间隔，未修改汇流步。','Compare with original reports. The routing step is unchanged.')}</p>`
     html+=`<h4>${t('节点与汇流','Network')}</h4>`
     if(!head.routing)html+=`<div class="rr-note">${t('未演算管网，不能判断溢流风险。','Routing is off. Flooding cannot be assessed.')}</div>`
     else{
       html+=cap+entry(t('溢流节点','Flooded'),'flooded',0)+entry(t('未收敛 %','Unconv. %'),'unconverged_pct',2)+entry(t('汇流误差 %','Routing %'),'routing_pct',3)
       const worse=e.runs.flatMap((r,i)=>r.worse?[roles[i]+(r.worse_nodes.length?' · '+esc(r.worse_nodes.join(', ')):'')]:[])
       if(worse.length)html+=`<div class="rr-note">${t('较同场 05 恶化','Worse than 05')}　${worse.join(' / ')}</div>`
       if(!ids.length)html+=`<p>${t('全程报告未列出溢流节点。仍需检查管网完整性与数值误差。','No node flooding in this report. Check network coverage and numerical errors.')}</p>`

       if(ids.length){
          html+=`<h4>${t('溢流峰值 · L/s','Node peaks · L/s')}</h4>`
          const missed=e.runs.some(r=>r.missed_nodes.length)
          if(missed)html+=`<div class="rr-note">${t('报告有溢流，部分保存点组全为零。检查间隔和峰现时间。','Some reported floods were missed at all saved times. Check timing.')}</div>`
          for(const node of ids.slice(0,30)){
             const peak=(r,k)=>r.nodes?.[node]?.[k]
             const digits=Math.max(2,Math.min(5,Math.ceil(-Math.log10(head.node_peak_resolution_lps))))
             html+=`<b class="rr-node">${esc(node)}</b>`+cap+
               entry(t('全程报告','Report'),'',3,r=>fmt(peak(r,'peak_lps'),digits))+
               entry(head.step_s+' s','',3,r=>fmt(peak(r,'saved_lps')))
             if(x){
                const step=x.runs[0].step_s
                html+=entry(step+' s','',3,(_,i)=>fmt(peak(x.runs[i],'saved_lps')))+
                  entry(t('细步时刻','At'),'',3,(_,i)=>(peak(x.runs[i],'saved_at')||'—').slice(-8))
             }
             if(e.runs.some(r=>peak(r,'volume_below_resolution')))html+=`<small>${t('有汇总量小于报告分度。','A volume is below report resolution.')}</small>`
          }
          if(ids.length>30)html+=`<p>${t('其余节点见 Nodes.csv。','See Nodes.csv for more nodes.')}</p>`
       }
     }
     if(['front','back','plus20'].includes(key)&&opts.available.find(o=>o.code==='fine').available){
         if(x){
            html+=`<div class="rr-info">${t('已对本场三案加密保存，汇流步未改。补算仅写入 CSV 和输入目录，主表保留原步长。','All three saved more often. Routing unchanged. See CSV files and inputs. Main table keeps the original interval.')}</div>`
            if(e.runs.some((r,i)=>r.flooded!==x.runs[i].flooded||r.flood_loss_m3!==x.runs[i].flood_loss_m3||Object.keys(r.nodes||{}).some(k=>r.nodes[k].peak_lps!==x.runs[i].nodes?.[k]?.peak_lps)))html+=`<div class="rr-note">${t('前后全程记录有差异，也要查看两次原报告。','Full reports differ. Inspect both runs.')}</div>`
            html+=entry(t('细步峰值','Fine peak'),'',3,(_,i)=>fmt(x.runs[i].peak_lps))
         }else html+=b('detail',names[key]+t(' · 再算三案，缩短保存间隔',' · Repeat at shorter intervals'),'class="rr-detail"')
     }
     html+=`<small class="rr-scale">${t('时刻以模型为准。横线表示缺读数或不适用。','Times use the model clock. A dash means missing or inapplicable.')}</small>
        <details id="rrExtra"><summary>${t('误差、时段与报告提示','Quality and coverage')}</summary>${cap}`+
        entry(t('径流误差 %','Runoff %'),'continuity_pct')+entry(t('花园误差 %','LID %'),'error_pct')+
        `<p>${esc(head.first.replace('T',' '))} → ${esc(head.last.replace('T',' '))}</p>`+
        e.runs.map((r,i)=>`<p>${roles[i]}　${esc([...r.warnings,...r.issues,...r.notes.map(n=>t(n.zh,n.en))].join(' · ')||'—')}</p>`).join('')+'</details>'
     q('#rrRead').innerHTML=html
   }
   function refresh(note=''){
      if(busy)return
      render();setMsg(note||(!ready()?t('仅使用当前 05、A 和 B。','Only the current 05, A and B.'):t('点一行查看差值与节点。','Select a row for changes and nodes.')))
   }
   function preview(uri){
      const next=document.createElement('dialog');next.className='rr-plate'
      next.innerHTML=`<div><strong>${t('复核图 · A3','Review sheet · A3')}</strong>${b('language',paper==='zh'?'中文 → EN':'EN → 中文') }${b('back',t('返回','Back'))}</div><article><img draggable="false" alt="A3"></article>`
      const img=next.querySelector('img')
      img.src=uri
      img.onclick=()=>img.classList.toggle('large')
      const remove=()=>{next.close();next.remove();op('plate').focus()}
      next.oncancel=e=>{e.preventDefault();e.stopPropagation();remove()}
      next.onclick=e=>{
         const btn=e.target.closest('button')
         if(!btn)return
         e.stopPropagation()
         const key=btn.dataset.r72
         remove()
         if(key==='language'){paper=paper==='zh'?'en':'zh';call('plate')}
      }
      d.append(next);next.showModal()
   }
   const args=()=>({...base,job:packet.key,ready:packet.ready,paper})
   async function act(k){
      if(k==='stop'&&busy&&!stop){
         stop=true;op('stop').disabled=true;setMsg(t('正在停止…','Stopping…'))
         await cancel();return
      }
      if(busy)return
      if(k==='help'){await help();return}
      if(k==='exit'){exit();return}
      if(k==='folder'){if(matchingFolder())await showFolder();return}
      if(k==='matrix'){q('.rr-pages').scrollTop=0;op('row-'+selection)?.focus({preventScroll:true});return}
      if(k==='all'){
          for(const el of all('[data-rain]:enabled'))el.checked=true
          refresh();return
      }
      if(k.startsWith('row-')||/^m[0-3]$/.test(k)){
          const row=k.startsWith('row-')
          if(row)selection=k.slice(4);else metric=+k.slice(1)
          render();op(k).focus({preventScroll:true})
          if(row){
             q('.rr-read').scrollTop=0
             if(d.clientWidth<=1130)q('.rr-read').scrollIntoView({block:'start'})
          }
          setMsg(t('选中 ','Selected · ')+names[selection]);return
      }
      stop=false;lock(true,['detail','run'].includes(k))
      try{
         if(k==='run'){
            const tests=codes()
            folder=null;q('.rr-pages').scrollTop=0
            packet=await send('sectionRainStart',{...base,tests})
            q('#rrRead').textContent=t('按场次独立计算。停止后不保留不完整的比较。','Running groups independently. Partial comparisons will not be retained.')
            while(packet.next&&!stop){
               const tag=names[packet.next]
               setMsg(tag+'　·　'+(packet.done+1)+' / '+tests.length)
               q('#rrData').innerHTML=`<div class="rr-story"><h2>${tag}</h2><p>05　/　${roles[1]}　/　${roles[2]}</p><progress max="${tests.length}" value="${packet.done}"></progress></div>`
               packet=await send('sectionRainStep',{...base,job:packet.key,code:packet.next})
            }
            if(stop&&!packet.ready)throw new Error('stopped')
            q('.rr-pages').scrollTop=0;q('.rr-read').scrollTop=0
            selection=packet.doc.events.find(e=>e.runs.some(r=>r.worse||r.flooded))?.code||'original'
            render()
            setMsg(packet.doc.failed.length?t('有场次未完成，见表下说明。','Partial results. See excluded tests below.'):t('完成。点任意一行核对同场差值与节点。','Done. Select a row to inspect changes and nodes.'),!!packet.doc.failed.length)
            return
         }
         if(k==='detail'){
            setMsg(names[selection]+t(' · 正在加密保存…',' · Repeating all three…'))
            packet=await send('sectionRainDetail',{...args(),code:selection})
            render();setMsg(t('补算完成。主表沿用原报告步。','Finished. Main rows keep the original interval.'));return
         }
         if(k==='plate'){
            setMsg(t('另存将采用以下图纸语言','Save using sheet language')+' · '+paper.toUpperCase())
            preview(await send('sectionRainPlate',args()));return
         }
         if(k==='save'){
            setMsg(t('选目录后请保留窗口…','Choose a folder and keep the window open…'))
            const out=await send('sectionRainSave',args())
            if(!out){setMsg(t('取消保存。复核结果已保留。','Save cancelled. Results retained.'));return}
            folder={...out,key:packet.key,ready:packet.ready,paper};setMsg(folder.folder+'　·　'+folder.count+t(' 个文件',' files'));return
         }
      }finally{lock(false)}
   }
   function call(k){act(k).catch(e=>{
      if(!busy)render()
      setMsg(stop?t('已停止。可重新复核，九格不变。','Stopped. Grid unchanged.'):e.message||String(e),true)
   })}
   d.onclick=e=>{const ctrl=e.target.closest('[data-r72]');if(ctrl)call(ctrl.dataset.r72)}
   d.onchange=e=>{if(e.target.matches('[data-rain]'))refresh(t('条件已变。请核对后再算。','Conditions changed. Check and rerun.'))}
   d.oncancel=e=>{e.preventDefault();e.stopPropagation();if(!busy)exit()}
   d.onkeydown=e=>{e.stopPropagation();if(e.key==='F1'){e.preventDefault();call('help')}}
   return new Promise(resolve=>{
      exit=()=>{
         if(closed)return
         closed=true;if(d.open)d.close();d.remove()
         try{done(matchingFolder(),ready()?packet.doc:null)}finally{resolve()}
      }
      document.body.append(d);d.showModal();refresh()
      d.addEventListener('close',exit,{once:true})
   })
 }
 return {open}
})()
