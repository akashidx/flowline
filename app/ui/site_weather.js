/* Local hourly windows. Both launchers share the same real, isolated SWMM preview. */
window.SiteWeather=(()=>{
 const date=s=>s.slice(5,16).replace('T',' '),n=(v,p=2)=>v.toLocaleString('en-US',{maximumFractionDigits:p})
 const letter=i=>String.fromCharCode(65+i)
 async function study(english,button){
   button.disabled=true
   try{
     const lesson=await api('weatherLesson',{op:'init'})
     const call=(op,data={})=>api('weatherLesson',{token:lesson.token,op,...data})
     await open({english,call,area:lesson.area,name:english?'Folded Vale':'栖谷里',lesson:true})
   }finally{button.disabled=false;button.focus({preventScroll:true})}
 }
 async function open({english,call,area,name,lesson=false,saved}){
   const t=(z,en)=>english?en:z
   const d=document.createElement('dialog');d.id='siteWeather';d.lang=english?'en':'zh-CN'
   d.dataset.mode=lesson?'learn':'project'
   d.setAttribute('aria-labelledby','swTitle')
   const $=k=>d.querySelector('#sw'+k),all=sel=>[...d.querySelectorAll(sel)]
   let cat=null,places=[],busy=false,revision=0,trial=null
   const done=new Promise(resolve=>d.onclose=()=>{d.remove();resolve(d.result||null)})
   const select=(id,label,opts,num)=>`<label>${label}<select id="sw${id}">${opts.map(v=>`<option value="${v}" ${v===num?'selected':''}>${v} h</option>`).join('')}</select></label>`
   d.innerHTML=`<header><div><strong>FLOWLINE　/　${lesson?t('水文入门　·　独立练习','LESSON　·　ISOLATED MODEL'):t('场地设计　·　逐小时降雨','SITE DESIGN　·　HOURLY RAIN')}</strong>
    <h2 id="swTitle">${lesson?t('哪场雨的径流峰值更高？','Which storm produces a higher peak?'):t('为场地选择 2025 年的雨','Choose 2025 storms for the site')}</h2></div>
    <div class="sw-area"><b>${esc(name)}</b><small>${n(area)} m²　/　${t('地表径流','Surface runoff')}</small></div>
    <button id="swExit">${lesson?t('返回课程','Back to lesson'):t('取消','Cancel')}</button></header>
    <div class="sw-body"><aside>
      <h3>01　${t('降雨来自哪里？','Locate rainfall')}</h3>
      <p>${lesson?t('虚构场地借用杭州一带的雨。峰值是记录中每秒流出的最大水量。练习不改动工程。','A fictional site with rain near Hangzhou. Peak means the highest recorded flow rate. Your project stays unchanged.'):t('场地 XY 不代表经纬度。地名仅帮你定位，请核对场地的 WGS84 坐标。','Local XY does not give a location. Place names are hints. Check your site in WGS84.')}</p>
      <label>${t('离线查地名','Offline place search')}<input id="swFind" placeholder="${t('中文或拼音，如 杭州','Name or pinyin, e.g. Hangzhou')}" maxlength="90" autocomplete="off" /></label>
      <div id="swPlaces" hidden></div>
      <div class="sw-pair"><label>${t('东经','Longitude')}　° E<input id="swLon" type="number" min="72" max="137" step="any" required></label>
      <label>${t('北纬','Latitude')}　° N<input id="swLat" type="number" min="3" max="55" step="any" required></label></div>
      <h3>02　${t('每场算多久？','Set duration')}</h3>
      <div class="sw-pair">${select('Span',t('主段','Main'),[12,24,48],saved?.span||24)}${select('Tail',t('无雨尾段','Dry tail'),[6,12,24],saved?.tail||12)}</div>
      <button id="swFetch">${t('查找完整时段','Find complete periods')}</button>
      <p id="swCell"></p>
      <div class="sw-foot"><b>NASA POWER　/　MERRA-2</b><br>PRECTOTCORR　·　0.625° × 0.5°<br>2025　/　UTC+8　/　CC BY 4.0</div>
      </aside>
      <div class="sw-content"><div id="swBody"></div><p id="swErr" role="alert" hidden></p></div>
    </div><footer><span id="swCount" aria-live="polite"></span>
    <button id="swBack" hidden>${t('重选场次','Change storms')}</button>
    <button id="swTest">${t('先算现状','Simulate site')}</button>
    <button id="swUse" class="sw-go" ${lesson?'hidden':''}>${t('带回场地核对','Review on site')}</button>
    </footer>`
   document.body.appendChild(d)
   d.showModal()
   const message=e=>{
     const s=String(e?.message||e||'').split(' / ')
     $('Err').hidden=!e;$('Err').textContent=english?s.slice(1).join(' / ')||s[0]:s[0]
     if(e)$('Err').scrollIntoView({block:'nearest'})
   }
   const picks=()=>all('#swChoices input:checked').map(el=>cat.windows[+el.value])
   const active=()=>trial?.windows||picks()
   const args=windows=>({feed:cat.feed,starts:windows.map(w=>w.start)})
   function reflect(status=''){
     const list=active(),count=list.length
     d.dataset.stage=trial?'result':cat?'pick':'locate'
     $('Count').textContent=status||(count?count+t(' 场　/　首场 ',' storms　/　First ')+date(list[0].label):t('选择 2–4 场。首个勾选行作为基准。','Pick 2–4 storms. First checked row is the reference.'))
     $('Back').hidden=!trial
     $('Test').hidden=!!trial
     $('Test').disabled=$('Use').disabled=busy||count<2||count>4
     $('Exit').disabled=busy;$('Back').disabled=busy
     d.querySelector('.sw-body').inert=busy
     for(const el of all('#swChoices input'))el.disabled=count>=4&&!el.checked
   }
   function reset(){
     revision++;cat=trial=null;message('')
     $('Cell').textContent=t('小时再分析会平滑短峰。请另核当地雨量站及设计暴雨。','Hourly reanalysis smooths peaks. Check local gauges and design storms.')
     $('Body').innerHTML=`<div class="sw-first"><svg viewBox="0 0 480 140" aria-hidden="true"><path d="M0 120H480" stroke="#92b6b8"/>
       ${[6,11,24,18,56,92,81,35,10,15,50,60,112,89,27,18,9,4].map((v,i)=>`<rect x="${i*20+8}" y="${120-v}" width="15" height="${v}" fill="${i===12?'#c56024':'#31827e'}"/>`).join('')}
       <rect x="375" y="8" width="105" height="111" fill="#dbeadf"/><text x="426" y="67" text-anchor="middle" fill="#2e6152">${t('无雨','Dry')}</text></svg>
       <small>${t('时段示意 · 未查询数据','Illustration · no data loaded')}</small>
       <h3>${t('同一场地，分别遇到几场雨','One site across several storms')}</h3>
       <p>${t('输入地点或经纬度，查找一组时长相同的降雨。先看现状水流，再决定哪几场用于比较方案。','Enter a point or choose a place. Find equal-length events and see the runoff before choosing storms for design.')}</p></div>`
     reflect()
   }
   const bar=(w,max)=>{
      const dx=222/(cat.span+cat.tail),left=dx*cat.span
      return `<svg viewBox="0 0 222 40" aria-hidden="true"><rect x="${left}" width="${222-left}" height="39" fill="#dcebe0"/>
       ${w.values.map((v,i)=>`<rect x="${i*dx}" y="${39-v/max*37}" width="${dx*.85}" height="${v/max*37}" fill="${v===max?'#cb682a':'#18787a'}"><title>+${i} h　${v} mm</title></rect>`).join('')}
       <path d="M0 39.5H222" stroke="#acc6c6"/></svg>`
   }
   const limits=()=>t('各场分别从初始条件开始。小时资料会平滑短时峰值。独立自由排口，未接管网，不能推算积水深度。','Independent initial states. Hourly inputs smooth peaks. Separate free outlets with no pipe network or ponding depth.')
   function choose(selected){
     trial=null
     const high=Math.max(...cat.windows.map(w=>Math.max(...w.values)))
     $('Body').innerHTML=`<h3>03　${t('选 2–4 场，同一场地分别算','Pick 2–4 storms for the same site')}</h3>
       <p>${t('按主段雨量从大到小，最多列 8 个互不重叠的完整时窗。首个打勾行是基准。绿段为格点连续零雨量，仍可能有水流出。','Up to eight complete, separate windows ranked by depth. First checked row = reference. Green marks zero rain in the record. Runoff can continue.')}</p>
       <div class="sw-axis"><span>${t('起点 → 结束（不含）','Start → end (exclusive)')}</span><span>${t('同尺度小时量','Hourly depth')}　0–${high>0?n(high,4):'—'} mm</span><span>${t('总量 / 最大小时量','Total / max hour')}</span></div>
       <div id="swChoices">${cat.windows.map((w,i)=>`<label>
        <input type="checkbox" value="${i}" ${selected.includes(w.start)?'checked':''}><b>${letter(i)}</b>
        <span>${date(w.label)} → ${date(w.end_exclusive)}<small>${t('尾段起点','Dry from')}　${date(w.wet_end_exclusive)}</small></span>
        ${bar(w,high)}
        <span><strong>${n(w.amount,4)} mm</strong><small>${n(Math.max(...w.values),4)} mm</small></span>
       </label>`).join('')}</div>
       <p class="sw-hint">${limits()}</p>`
     $('Choices').onchange=reflect.bind(null,'')
     if(cat.windows.length<2)message(t('这里不足两场。尝试缩短尾段或主段。','Too few windows. Try a shorter tail or main period.'))
     else d.querySelector('.sw-content').scrollTop=0
     reflect()
   }
   function row(w,res,max,rainTop){
     const x=i=>(i+1)*360/res.minutes,y=v=>104-62*v/max
     const points=res.curve.map(([i,v])=>x(i).toFixed(2)+','+y(v).toFixed(2)).join(' ')
     const peak=res.curve.find(r=>r[1]===res.peak),start=cat.span*360/(cat.span+cat.tail)
     return `<div class="sw-trace">
       <div><b>${letter(cat.windows.indexOf(w))}　${date(w.label)}</b>
       <small>${n(w.amount,4)} mm　/　${t('最大小时量 ','Max hour ')}${n(Math.max(...w.values),4)} mm</small></div>
       <div><strong>${n(res.peak,3)} L/s</strong><small>${res.at?date(res.at):t('无峰值','No peak')}　·　${n(res.volume,0)} m³</small></div>
       <svg viewBox="0 0 360 117" aria-hidden="true" preserveAspectRatio="none"><rect x="${start}" y="0" width="${360-start}" height="104" fill="#deece3"/>
        <rect class="sw-cursor" y="0" width="${360/res.hours.length}" height="104" fill="#fbddad"/>
        ${w.values.map((v,i)=>`<rect x="${i*360/res.hours.length}" width="${.8*360/res.hours.length}" height="${32*v/rainTop}" fill="#316d95"/>`).join('')}
        <path d="M0 .5H360 M0 73H360 M0 104H360" stroke="#a6c1c2" stroke-dasharray="3 3"/>
        <polygon points="0,104 ${points} 360,104" fill="#88c8c9" opacity=".42"/>
        <polyline points="${points}" fill="none" stroke="#106870" stroke-width="1.7"/>
        ${res.peak?`<circle r="3" cx="${x(peak[0])}" cy="${y(res.peak)}" fill="#c66523"/>`:''}
        <g font-size="10" fill="#486569"><text y="115">0 h</text><text x="${start}" y="115" text-anchor="middle">+${cat.span} h</text><text x="360" y="115" text-anchor="end">+${cat.span+cat.tail} h</text></g></svg>
       <div class="sw-read"></div>
       <small>${t('平衡误差','Balance error')} ${n(res.balance,3)}%　·　${t('末时刻','Final flow')} ${n(res.last,4)} L/s${res.warnings.length?'　⚠ '+esc(res.warnings.join(', ')):''}</small></div>`
   }
   function show(){
      const {windows,runs}=trial
      const max=Math.max(...runs.map(v=>v.peak)),best=runs.findIndex(v=>v.peak===max)
      const tied=runs.filter(v=>v.peak.toFixed(3)===max.toFixed(3)).length>1
      const rainTop=Math.max(...windows.flatMap(w=>w.values))
      const cursor=runs[best].hours.findIndex(h=>h.high===max)
      const name=i=>letter(cat.windows.indexOf(windows[i]))
      const tag=tied||!max?t('在当前显示精度下，最高峰值无法区分。','The displayed highest peaks are tied.'):
        t(name(best)+' 的径流峰值最大。',name(best)+' gives the highest runoff peak. ')+
        (windows[best].amount<windows[0].amount?t('它的雨量比 '+name(0)+' 更少。看看雨量集中在哪几个小时。','It has less rain than '+name(0)+'. Look at when the rain falls.'):
        t('对照各场最大小时量。总量相近，雨下得急缓也会影响峰值。','Compare the wettest hours. Rainfall timing can affect the peak even at similar totals.'))
      $('Body').innerHTML=`<h3>04　${t('现状地表径流','Existing surface runoff')}　/　SWMM 5.1.010</h3>
      <p>${t('每条曲线从各自开场起算。右上角依次看峰值、出现时刻和径流总量。绿段持续计算退水。','Elapsed time per event. At upper right see peak rate, clock time and runoff volume. Green marks the dry tail.')}</p>
      <div class="sw-resultNote">${tag}</div>
      <div class="sw-move"><label for="swHour">${t('对齐开场后','Since start')} <b id="swAt"></b></label>
      <input type="range" min="0" max="${cat.span+cat.tail-1}" value="${cursor}" step="1" id="swHour">
      <button id="swPeak">${t('最高峰','Highest peak')}</button><button id="swDry">${t('退水首小时','First dry hour')}</button></div>
      <div class="sw-axis"><span class="sw-scale">${t('蓝柱 ↓ 雨量','Blue ↓ Rain')}　0–${n(rainTop,4)} mm</span><span>${t('青线 ↑ 流量','Teal ↑ Flow')}　0–${n(max||1,3)} L/s</span></div>
      <div class="sw-lines">${runs.map((v,i)=>row(windows[i],v,max||1,rainTop)).join('')}</div>
      <p>${t('拖动滑块或点曲线，比较同一小时的雨量和其后 60 个分钟读数的最大值。全程总量按报告取至 10 m³。','Slide or click a plot for an hour of rain and the highest of the next 60 minute readings. Report volumes resolve 10 m³.')}</p>
      <p class="sw-hint">${limits()}</p>`
      const change=()=>{
         const i=+$('Hour').value
         $('At').textContent=i+'–'+(i+1)+' h'
         $('Hour').setAttribute('aria-valuetext',$('At').textContent)
         all('.sw-trace').forEach((node,k)=>{
            const report=runs[k].hours[i],amount=windows[k].values[i]??0
            node.querySelector('.sw-cursor').setAttribute('x',i*360/runs[k].hours.length)
            node.querySelector('.sw-read').innerHTML=`<span>${date(report.start)}</span><b>${n(amount,4)} mm</b><b>${t('段峰 ','Max ')}${n(report.high,3)} L/s</b>`
         })
      }
      $('Hour').oninput=change
      $('Peak').onclick=()=>{$('Hour').value=cursor;change()}
      $('Dry').onclick=()=>{$('Hour').value=cat.span;change()}
      all('.sw-trace svg').forEach(svg=>svg.onclick=e=>{
         const r=svg.getBoundingClientRect()
         $('Hour').value=Math.floor((cat.span+cat.tail)*(e.clientX-r.left)/r.width)
         change()
      })
      change();d.querySelector('.sw-content').scrollTop=0
   }
   async function find(restore){
     if(busy||!$('Lon').reportValidity()||!$('Lat').reportValidity())return
     reset();const v=revision
     $('Places').hidden=true;reflect(t('正在读取本机降雨库…','Reading local rainfall…'))
     try{
       const data=await call('gridList',{span:+$('Span').value,tail:+$('Tail').value,lon:+$('Lon').value,lat:+$('Lat').value})
       if(!d.open||v!==revision)return
       cat=data
       $('Cell').innerHTML=`<b>${t('实际格点中心','Grid centre')}　${cat.lon}° E　${cat.lat}° N</b><br>${t('距查询点约 ','Offset ≈ ')}${n(cat.km,1)} km　·　${t('全场均匀输入','Uniform rain')}<br>${t('格点再分析，不能替代站测或设计暴雨。','Reanalysis. Check local gauges and design rain.') }`
       let selected=cat.windows.slice(0,2).map(w=>w.start)
       if(restore&&saved)selected=saved.starts
       if(restore&&lesson&&cat.windows.length>=4)selected=[cat.windows[1].start,cat.windows[3].start]
       choose(selected)
     }catch(e){if(d.open&&v===revision){reflect();message(e)}}
   }
   function suggest(){
     reset();$('Lon').value=$('Lat').value=''
     const norm=s=>s.toLowerCase().replace(/[\s']/g,'')
     const term=norm($('Find').value.trim()),box=$('Places')
     box.hidden=!term
     if(!term)return
     const exact=p=>[p[1],p[2]].some(s=>norm(s)===term)
     const hits=places.filter(p=>norm([p[1],p[2],p[6]].join(',')).includes(term)).sort((a,b)=>+exact(b)-+exact(a)).slice(0,16)
     box.innerHTML=hits.map(([id,zh,en,x,y],i)=>`<button data-place="${i}"><span>${esc(zh)}　${esc(en)}</span><small>${n(x,4)}° E　${n(y,4)}° N</small></button>`).join('')||`<p>${t('未匹配。可直接输入坐标。','No match. Enter coordinates below.')}</p>`
     box.onclick=e=>{
        const hit=e.target.closest('[data-place]');if(!hit)return
        const [,zh,en,x,y]=hits[+hit.dataset.place]
        $('Find').value=t(zh,en);$('Lon').value=x;$('Lat').value=y;box.hidden=true
        find(false);$('Fetch').focus()
     }
   }
   $('Find').oninput=suggest
   for(const el of [$('Lon'),$('Lat')]){
     el.oninput=()=>{$('Find').value='';$('Places').hidden=true;reset()}
     el.onkeydown=e=>{if(e.key==='Enter')find(false)}
   }
   $('Span').onchange=$('Tail').onchange=()=>{reset();if($('Lat').value&&$('Lon').value)find(false)}
   $('Fetch').onclick=()=>find(false)
   let stop=false
   const exit=()=>{if(!busy)d.close();else if(!trial){stop=true;reflect(t('本场算完后停止…','Stopping after this event…'))}}
   d.oncancel=e=>{e.preventDefault();exit()}
   d.onkeydown=e=>e.stopPropagation()
   $('Exit').onclick=exit
   $('Back').onclick=()=>{const ids=args(trial.windows).starts;choose(ids);$('Test').focus()}
   $('Test').onclick=async()=>{
     if(busy||!cat||trial||$('Test').disabled)return
     const windows=picks(),runs=[],memo=args(windows)
     busy=true;stop=false;message('')
     try{
       $('Exit').textContent=t('停止','Stop')
       for(let i=0;i<windows.length;i++){
          reflect(t('现状计算 ','Simulating ')+(i+1)+' / '+windows.length+'　·　SWMM 5.1.010')
          $('Exit').disabled=false
          const record=await call('gridTrial',{...memo,index:i})
          if(stop||!d.open)return
          if(record.start!==windows[i].start)throw Error(t('时段变动，请重试。','Windows changed. Try again.'))
          runs.push(record)
       }
       trial={windows,runs};show()
     }catch(e){message(e)}finally{
       busy=false;reflect(stop?t('已停止，未采用部分结果。','Stopped. Partial results discarded.'):'')
       $('Exit').textContent=lesson?t('返回课程','Back to lesson'):t('取消','Cancel')
       if(trial)$('Back').focus()
     }
   }
   $('Use').onclick=async()=>{
     if(busy||lesson||!cat||$('Use').disabled)return
     busy=true;message('');reflect(t('校验资料和时段…','Checking data and dates…'))
     try{
       d.result=await call('gridBind',args(active()))
       d.close()
     }catch(e){message(e)}finally{busy=false;reflect()}
   }
   reset()
   api('metIndex').then(data=>{places=data.places;if(d.open&&$('Find').value&&!$('Lon').value)suggest()}).catch(()=>{$('Find').disabled=true})
   if(saved||lesson){
      $('Lon').value=saved?.lon??120.15;$('Lat').value=saved?.lat??30.27
      await find(true)
   }else $('Find').focus()
   return done
 }
 return {open,study}
})();
