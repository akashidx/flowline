'use strict'
window.PeakLesson=(()=>{
 function open(english,trigger){
    if(document.getElementById('peak72'))return
    const t=(z,e)=>english?e:z
    const example=window.PeakSamples
    const [coarse,fine]=example.runs
    const d=document.createElement('dialog')
    d.id='peak72'
    const q=s=>d.querySelector(s)
    const button=(key,title)=>`<button data-pk="${key}">${title}</button>`
    const btn=k=>q('[data-pk="'+k+'"]')
    const peak=fine.points.reduce((a,b)=>a[1]>b[1]?a:b)
    const clock=s=>new Date(Date.parse(example.start+'Z')+1000*s).toISOString().slice(11,19)
    let state='coarse',answer=null
    const title=t('曲线全是零，井口就没冒水吗？','Can zero samples hide flooding?')
    d.setAttribute('aria-label',title)
    d.innerHTML=`<div class="pk-top"><strong>${t('读数练习 · 溪畔社区','Reading lab · Brookside')}</strong>
      ${button('help',t('图解 F1','Guide F1'))}${button('exit',t('回到课堂','Back to class'))}</div>
      <div class="pk-wrap">
       <div class="pk-sub">${t('前峰重排 · S6 花园构造 A 03 · 观察下游节点 J8','Front-loaded test · A 03 in S6 · Inspect node J8')}</div>
       <h2>${title}</h2>
       <div class="pk-mode">${button('coarse',t('每 5 分钟保存','Every 5 min'))}${button('fine',t('每 5 秒保存','Every 5 s'))}${button('both',t('叠在一起看','Overlay'))}</div>
       <div id="pkGraph"></div>
       <div id="pkFacts"></div>
       <div class="pk-quiz"><b>${t('要判断本场有没有节点溢流，先看哪里？','Where should you check whether the node flooded?')}</b>
         <div>${button('guess',t('看五分钟曲线','Five-minute samples'))}${button('report',t('查全程节点报告','Full flooding report'))}${button('again',t('再试一次','Try again'))}</div>
         <p id="pkAnswer" role="status"></p>
       </div>
       <p class="pk-foot">${t('只画开始后的前 20 分钟。用两次实算保存的数据练习，相同模型、相同降雨、相同汇流步。没有在起算时补零。','First 20 minutes only. Two real runs share a model, rainfall and routing step. No value is assumed at time zero.')}</p>
      </div>`
    function graph(){
       const xm=example.window_s,Y=Math.max(160,20*Math.ceil(peak[1]/20))
       const x=a=>64+760*a/xm,y=a=>214-170*a/Y
       const active=state==='coarse'?coarse:fine
       const draw=state!=='coarse'
       const points=(arr,r,c)=>arr.map(([s,a])=>`<circle cx="${x(s)}" cy="${y(a)}" r="${r}" fill="${c}" stroke="white" stroke-width=".7"><title>${clock(s)} · ${a.toFixed(3)} L/s</title></circle>`).join('')
       const guides=[0,Y/4,Y/2,3*Y/4,Y].map(v=>`<path d="M64 ${y(v)}H837" stroke="#c8dbd5"/><text text-anchor="end" x="52" y="${y(v)+5}">${v}</text>`).join('')
       const ticks=[0,300,600,900,1200].map(s=>`<path d="M${x(s)} 215v5" stroke="#144d4b"/><text text-anchor="middle" x="${x(s)}" y="240">${clock(s)}</text>`).join('')
       const detail=draw?`${points(fine.points,2.15,'#126e60')}<path d="M${x(peak[0])+5} ${y(peak[1])}h35" stroke="#126e60"/><text x="${x(peak[0])+49}" y="${y(peak[1])+5}" fill="#126e60" font-weight="700">${clock(peak[0])}　${peak[1].toFixed(3)} L/s</text>`:''
       const preview=!draw?`<path d="M${x(300)} 172v-9H${x(600)}v9" stroke="#a05d31" fill="none"/><text text-anchor="middle" x="${x(450)}" y="148" fill="#914c21">${t('中间发生了什么？','Between samples?')}</text>`:''
       q('#pkGraph').innerHTML=`<svg viewBox="0 0 884 253" role="img" aria-label="${t('J8 溢流量保存点','J8 saved flow samples')}"><g font-size="15" fill="#234d4a"><text x="24" y="26" font-weight="700">J8   /   L/s</text>${guides}${ticks}${detail}${preview}${state!=='fine'?points(coarse.points,6.5,'#b8612d'):''}</g></svg>`
       q('#pkFacts').innerHTML=`<div><span>${t('前 20 分钟保存点','Samples in 20 min')}</span><b>${state==='both'?t('橘 4　绿 240','4 orange · 240 green'):active.points.length}</b></div>
          <div><span>${t('整场保存峰值','Saved peak') } · L/s</span><b>${state==='both'?coarse.saved_lps.toFixed(3)+' / ':''}${active.saved_lps.toFixed(3)}</b></div>
          <div><span>${t('全程报告峰值','Full report peak')} · L/s</span><b>${active.peak_lps.toFixed(2)}</b></div>`
       for(const key of ['coarse','fine','both'])btn(key).setAttribute('aria-pressed',String(key===state))
       for(const key of ['guess','report'])btn(key).setAttribute('aria-pressed',String(answer===key))
       q('#pkAnswer').textContent=answer===null?t('点上方按钮加密保存，或叠在一起看。','Try the shorter interval or overlay both.'):(answer==='report'?t('答对了。','Correct. '):t('再看全程报告。','Check the full report. '))+
          t('08:06:05 的短时溢流刚好在两个五分钟保存点之间。原始报告与加密报告都记录到峰值 148.68 L/s。单个点无法确定持续时间。另有 0.10% 未收敛步，需复核。井口溢流不能直接换算成街面积水深度。','The 08:06:05 peak falls between samples. Both reports show 148.68 L/s. One point cannot tell duration. Review the 0.10% unconverged steps. Node flooding does not measure street depth.')
    }
    function close(){if(!d.isConnected)return;d.close();d.remove();trigger.focus({preventScroll:true})}
    function help(){api('manual',{page,learn:'raincheck'}).catch(e=>toast(e.message,true))}
    d.onclick=e=>{
       const k=e.target.closest('[data-pk]')?.dataset.pk
       if(!k)return
       if(k==='exit')return close()
       if(k==='help')return help()
       if(k==='again'){answer=null;state='coarse'}
       else if(k==='guess'||k==='report'){answer=k;state='both'}
       else state=k
       graph()
       if(answer)q('#pkAnswer').scrollIntoView({block:'nearest'})
    }
    d.oncancel=e=>{e.preventDefault();e.stopPropagation();close()}
    d.onkeydown=e=>{e.stopPropagation();if(e.key==='F1'){e.preventDefault();help()}}
    document.body.append(d);d.showModal();graph()
 }
 return {open}
})()
