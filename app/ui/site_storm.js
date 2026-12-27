/* New independent-outlet project. No active INP or file handle is changed until confirmation. */
window.SiteStorm=(()=>{
 const fmt=(v,n=2)=>Number(v).toLocaleString('en-US',{maximumFractionDigits:n});
 const stamp=s=>s.slice(0,16),clock=s=>s.slice(11,16);
 function stormPlot(chart,p,t){
   const {values:v,peak,step}=p;
   const bins=Math.min(135,v.length);
   let bars='';
   for(let i=0;i<bins;i++){
     const a=Math.floor(i*v.length/bins),b=Math.floor((i+1)*v.length/bins);
     const top=Math.max(...v.slice(a,b)),h=top*83/peak;
     const label=(a*step)+'–'+(b*step)+' min  ·  '+fmt(top,4)+' mm/h';
     bars+='<rect x="'+(54+i*417/bins)+'" y="'+(98-h)+'" height="'+h+'" width="'+(417/bins*.87)+'" fill="'+(top===peak?'#df7937':'#197a78')+'"><title>'+label+'</title></rect>'
   }
   const note=v.length>bins?t('每组显示最大值，按全部记录计算','Max per group shown. Calculations use all rows.'):t('每柱为一个时段的平均雨强','Each bar shows the interval mean.');
   chart.innerHTML='<svg width="100%" viewBox="0 0 486 128" role="img" aria-label="'+t('雨强过程','Rain intensity')+'">'+[0,.5,1].map(k=>
     '<path stroke="#cbdad9" d="M53 '+(98-83*k)+'h420"/><text x="48" y="'+(102-83*k)+'" text-anchor="end">'+fmt(k*peak,1)+'</text>').join('')+bars+
     '<text x="54" y="118">'+(p.clock?clock(p.start):'0 min')+'</text><text x="471" y="118" text-anchor="end">'+(p.clock?clock(p.stop):p.minutes+' min')+'</text></svg>'+
     '<span>mm/h　·　'+note+'</span>';
 }
 function plan(site,rows,t){
    const [[x0,y0],[x1,y1]]=site.bounds,W=470,H=185;
    const scale=Math.min((W-18)/(x1-x0),(H-18)/(y1-y0));
    const xy=([x,y])=>[W/2+(x-(x0+x1)/2)*scale,H/2-(y-(y0+y1)/2)*scale];
    let html='<defs><pattern id="seBlock" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="7" height="7" fill="#ffefda"/><rect width="2.4" height="7" fill="#d48637"/></pattern></defs>';
    return '<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+t('点击分区锁定或解锁','Click an area to lock or unlock')+'">'+html+
      rows.map((r,i)=>{
        const z=site.zones[i],pts=z.polygon.map(xy),q=xy(z.outlet);
        const [a,b]=xy(z.bounds[0]),[c,d]=xy(z.bounds[1]);
        const size=Math.min(c-a,b-d);
        const label=rows.length<=40&&size>21?'<text x="'+((a+c)/2)+'" y="'+((b+d)/2+4)+'" text-anchor="middle">'+esc(r.id)+'</text>':'';
        return '<g data-reg="'+i+'"><title>'+esc(r.id+' · '+cleanSiteName(r.name))+'</title><polygon points="'+pts.map(p=>p.map(v=>v.toFixed(3)).join(',')).join(' ')+'" fill="hsl(165 35% '+(90-r.imperv*.47)+'%)"/><circle cx="'+q[0]+'" cy="'+q[1]+'" r="3"/>'+label+'</g>'
      }).join('')+'</svg>'
 }
 async function open(site,params,ctx){
    const t=(a,b)=>ctx.lang==='en'?b:a,previous=source;
    const d=document.createElement('dialog');d.id='seDialog';
    d.setAttribute('aria-labelledby','seTitle');
    const q=id=>d.querySelector('#se'+id);
    let init=null,locked=new Set(),reading=null,profile=null,finished=false,working=false;
    const warn=err=>{
      const parts=String(err?.message||err||'').split(' / ');
      q('Error').textContent=t(parts[0],parts.slice(1).join(' / ')||parts[0]);
      q('Error').hidden=!err
    };
    const btn=(id,label,cls='',symbol='')=>'<button type="button" id="se'+id+'" class="'+cls+'">'+(symbol?icon(symbol):'')+label+'</button>';
    const call=(op,data={})=>ctx.api('siteEvent',{token:init?.token,op,...data});
    const task=async (fn,keepFocus=false)=>{
      if(working||finished)return;
      working=true;d.querySelector('main').inert=!keepFocus;warn('');
      d.setAttribute('aria-busy','true');ready();
      try{await fn()}catch(e){warn(e)}finally{
        working=false;
        if(!finished){d.querySelector('main').inert=false;d.setAttribute('aria-busy','false');ready()}
      }
    };
    const end=()=>{finished=true;d.close();d.remove()};
    d.innerHTML='<header><div><h2 id="seTitle">'+t('用场地和降雨生成方案','Design from a site and rainfall')+'</h2><span>'+esc(site.name)+'　/　'+fmt(site.area)+' m²　/　'+site.zones.length+' '+t('个分区','zones')+'</span></div>'+btn('Close',t('取消','Cancel'))+'</header>'+
      '<main><section id="seLand"><h3>'+t('01　划定可改造范围','01　Select editable areas')+'</h3><div id="seMap"></div><div id="seZones"></div></section>'+
      '<section id="seRain"><h3>'+t('02　选择基准降雨','02　Choose reference rain')+btn('Grid',t('选 2025 多场雨','2025 storms'),'','droplets')+'</h3>'+
      '<div class="se-buttons">'+btn('Read',t('选降雨 CSV','Rain CSV'),'se-primary','upload')+btn('Sample',t('试用示例','Try example'))+btn('Template',t('保存模板','Save template'),'','download')+'</div>'+
      '<div id="seSource"></div><div id="seDefinition" hidden><label>'+t('原表时间标记','Timestamp marks')+'<select id="seEnding"><option value="">'+t('请选择','Choose')+'</option><option value="start">'+t('时段开始','Interval start')+'</option><option value="end">'+t('时段结束','Interval end')+'</option></select></label></div>'+
      '<div id="seGraph"></div><div id="seInfo"></div>'+
      '<div class="se-settings"><label><span id="seDry">'+t('表后无雨时长','Dry time after CSV')+'　h</span><input type="number" min="1" max="48" step="1" value="5" id="seTail" required></label>'+
      '<label>'+t('改造面积上限','Area limit')+'　m²<input type="number" id="seBudget" min="0.01" step="any" required></label></div>'+
      '<div id="seAssume">'+t('每区设独立自由排口，Horton 下渗。只比较地表径流，未接真实管网，不能据此判断积水深度。','Each area has a free outlet and Horton infiltration. Surface runoff only. No drainage network or flood depth.')+'</div>'+
      '</section></main><div id="seError" role="alert" hidden></div>'+
      '<footer><div id="seNotice">'+t('将创建未保存的基准副本。可撤销，原文件不变。','Creates an unsaved, undoable reference copy. Original file stays intact.')+'</div>'+
      btn('Setup',t('先改设计条件','Edit constraints'))+btn('Run',t('实算并比选','Run alternatives'),'se-primary','arrow-right')+'</footer>';
    document.body.append(d);
    const close=()=>{if(!working)end()};
    d.oncancel=e=>{e.preventDefault();close()};q('Close').onclick=close;
    d.onkeydown=e=>e.stopPropagation();d.showModal();
    function ready(){
       const enabled=!!profile&&!!init&&!working&&locked.size<init.rows.length&&q('Budget').checkValidity()&&q('Tail').checkValidity();
       q('Setup').disabled=q('Run').disabled=!enabled;
       for(const k of ['Close','Template','Sample','Read','Grid'])q(k).disabled=working;
    }
    function list(){
       const rows=init.rows;
       const limit=Math.max(.01,Math.floor(init.area*3)/100);
       q('Budget').max=init.area;q('Budget').value=+limit.toFixed(2);
       q('Map').innerHTML=plan(site,rows,t)+'<div class="se-legend"><b>+Y ↑</b><span>'+t('深色更不透水','Darker = more sealed')+'</span><i></i>'+t('排口','Outlet')+'<em></em>'+t('禁改','Protected')+'</div>';
       q('Zones').innerHTML='<div class="se-count"><b id="seCount"></b>'+btn('Reset',t('全部解锁','Unlock all'))+'</div>'+
       '<div class="se-table"><table><thead><tr><th>'+t('禁改','Lock')+'</th><th>'+t('场地区域','Area')+'</th><th>m²</th><th>'+t('不透水','Sealed')+'</th><th>'+t('排口高程','Level')+' m</th></tr></thead><tbody>'+
       rows.map((r,i)=>'<tr><td><input type="checkbox" id="seK'+i+'" aria-label="'+esc(r.id)+'"></td><td><label for="seK'+i+'" title="'+esc(cleanSiteName(r.name))+'">'+esc(r.id)+' '+esc(cleanSiteName(r.name))+'</label></td><td>'+fmt(r.area,1)+'</td><td>'+fmt(r.imperv,1)+'%'+(r.default?' *':'')+'</td><td>'+fmt(r.level,3)+'</td></tr>').join('')+'</tbody></table></div>'+
       '<div class="se-muted">'+(rows.some(r=>r.default)?t('* 沿用默认不透水率。','* Uses the default impervious cover. '):'')+
       (init.cad?t('DXF 排口位置为示意，请核对实测标高。','DXF outlets are schematic. Check elevations.'):t('排口为模型低点。请核查场地边界、排水方向与实测标高。','Outlets use model lows. Check boundaries, drainage and elevations.'))+'</div>';
       const regions=q('Map').querySelectorAll('[data-reg]');
       function show(){
         q('Count').textContent=t('已禁改 ','Protected ')+locked.size+' / '+rows.length+'　·　'+t('可选区 ','Unlocked ')+fmt(rows.reduce((sum,r)=>sum+(locked.has(r.id)?0:r.area),0),1)+' m²';
         warn(locked.size===rows.length?t('全部分区已锁定，请至少解锁一处。','Unlock at least one area.'):null);
         ready()
       }
       rows.forEach((r,i)=>{
          const box=q('K'+i);
          box.onchange=()=>{
            box.checked?locked.add(r.id):locked.delete(r.id);
            regions[i].classList.toggle('se-locked',box.checked);
            box.closest('tr').classList.toggle('se-locked',box.checked);show()
          };
          regions[i].onclick=()=>{box.click();box.scrollIntoView({block:'nearest'})};
          box.closest('tr').onmouseenter=()=>regions[i].classList.add('se-hover');
          box.closest('tr').onmouseleave=()=>regions[i].classList.remove('se-hover')
       });
       q('Reset').onclick=()=>{for(let i=0;i<rows.length;i++)if(q('K'+i).checked)q('K'+i).click()};
       show()
    }
    let csvTail=5;
    function resetRain(){
       if(q('Tail').disabled){q('Tail').value=csvTail;q('Tail').disabled=false}
       q('Dry').textContent=t('表后无雨时长','Dry time after CSV')+'　h';
       profile=reading=null;
       q('Source').innerHTML='<div class="se-muted">'+t('两列 CSV，等间隔 1–60 分钟，最长 72 小时。首列 minute 从 0 起，或 time 使用模型时钟。第二列 mm 为时段雨量，mm_h 为平均雨强。','Two CSV columns, 1–60 min intervals, up to 72 h. Use minute from 0 or time on the model clock, then mm for depth or mm_h for rate.')+'</div>';
       q('Graph').innerHTML='<div class="se-blank"><b>minute,mm</b><span>0,0<br>10,1<br>20,1</span><p>'+t('一行一个时段。缺测请先核实，不能用日总量或累计读数代替。','One row per interval. Resolve gaps first. No daily totals or cumulative readings.')+'</p></div>';
       q('Definition').hidden=true;q('Ending').value='';q('Info').replaceChildren();
       q('Info').innerHTML='<div class="se-muted">'+t('示例雨量为教学合成值。自己的记录请点「选降雨 CSV」。','The example is synthetic. Choose Rain CSV for local data.')+'</div>';
       ready()
    }
    async function preview(){
       profile=null;q('Info').replaceChildren();q('Graph').replaceChildren();ready();
       if(!reading)return resetRain();
       if(reading.clock&&!q('Ending').value){
          q('Graph').innerHTML='<div class="se-blank">'+t('请按采集仪器的定义选择时段开始或结束。若选结束，将往前移一个时间间隔。','Choose start or end per gauge documentation. End labels move back by one interval.')+'</div>';return
       }
       const tail=q('Tail');
       if(!tail.checkValidity())throw Error(t('退水时长需要 1–48 个整小时。','Enter a dry tail of 1–48 whole hours.'));
       const p=await call('preview',{tail:+tail.value,ending:q('Ending').value==='end'});
       if(finished)return;
       showProfile(p)
    }
    function showProfile(p){
       profile=p;
       stormPlot(q('Graph'),p,t);
       const unit=p.unit==='mm'?t('时段量','Depth'):t('雨强','Rate');
       const cards=[[t('场次总雨量','Rain depth'),fmt(p.depth,3)+' mm'],[t('降雨体积','Rain volume'),fmt(p.input_m3,2)+' m³'],[t('最大雨强','Max intensity'),fmt(p.peak,3)+' mm/h']];
       q('Info').innerHTML='<div class="se-grid">'+cards.map(([k,v])=>'<span>'+k+'<strong>'+v+'</strong></span>').join('')+'</div><div class="se-muted">'+unit+'　/　'+p.values.length+' × '+p.step+' min　/　'+t('记录时段 ','Input ')+stamp(p.start)+' – '+(p.stop.slice(0,10)===p.start.slice(0,10)?clock(p.stop):stamp(p.stop))+'<br>'+
        t('模拟至 ','Run until ')+stamp(p.end)+(p.clock?'':t('。日期为相对时间占位。',' · Relative clock, placeholder date.'))+'</div>'+
        ((p.step>=60||p.peak>=300)?'<div class="se-caution">'+(p.step>=60?t('小时雨量会平滑短时峰值。','Hourly data smooth short peaks. '):'')+(p.peak>=300?t('雨强较高，请核对间隔与单位。','High intensity. Check units.'):'' )+'</div>':'')
    }
    q('Grid').onclick=()=>task(async()=>{
       const p=await SiteWeather.open({english:ctx.lang==='en',call,area:site.area,name:site.name,saved:profile?.request})
       if(!p||finished)return
       reading=null
       if(!q('Tail').disabled)csvTail=q('Tail').checkValidity()?+q('Tail').value:5
       q('Ending').value='';q('Definition').hidden=true
       q('Tail').value=p.tail;q('Tail').disabled=true;q('Dry').textContent=t('库中无雨尾段','Dry tail in record')+'　h'
       q('Source').innerHTML='<b>'+p.periods.length+t(' 场　·　下图仅为首场',' storms　·　First shown')+'</b><span>NASA POWER　/　UTC+8</span>'
       showProfile(p)
       const g=p.grid
       const dates=p.periods.map((r,i)=>(i+1)+'. '+r.start.slice(5).replace('T',' ')+'　'+fmt(r.depth,4)+' mm')
       q('Info').insertAdjacentHTML('beforeend','<div class="se-muted">'+g.lon+'° E　'+g.lat+'° N　/　'+g.span+' h + '+p.tail+' h　·　'+t('点击「选 2025 多场雨」调整。','Use 2025 storms to edit.')+'<br>'+dates.join('　 /　 ')+'</div>')
    })
    function pick(op){
      task(async()=>{
        let record;
        try{record=await call(op)}catch(e){resetRain();throw e}
        if(!record)return;
        resetRain();reading=record;
        q('Source').innerHTML='<b>'+esc(reading.name)+'</b><span>'+(reading.example?t('合成教学雨','Synthetic'):t('本地 CSV','Local CSV'))+'</span>';
        q('Definition').hidden=!reading.clock;
        await preview()
      })
    }
    async function go(run){
      if(!profile||!init||working||finished)return;
      if(!(q('Budget').reportValidity()&&q('Tail').reportValidity()))return;
      const p=profile;
      const valid=()=>p===profile&&source===previous&&page==='site'&&!savingInp&&!changingBranch&&!running;
      let draft;
      await task(async()=>{
         if(!valid()||p.tail!==+q('Tail').value||p.ending!==(q('Ending').value==='end'))throw Error(t('时段或项目已改变，请重新核对。','Time settings or project changed. Check again.'));
         const model=await call('prepare',{review:p.review});
         if(!valid())return;
         await ctx.api('detachDraft');
         if(!valid())return;
         draft=model;end();
      });
      if(!draft)return;
      const names=Object.fromEntries(init.rows.map(r=>[r.id,cleanSiteName(r.name)]));
      adoptCopy(draft);cart.reset();navigate('map');
      await AutoDesign.open({text:draft.text,names,lesson:site.lesson,budget:+d.querySelector('#seBudget').value,protected:[...locked],run});
    }
    q('Budget').oninput=ready;
    let pending=false;
    async function refresh(){
        profile=null;ready();
        if(!reading)return;
        pending=true;
        if(working)return;
        do{
          pending=false;
          await task(preview,true)
        }while(pending&&!finished)
    }
    q('Tail').oninput=q('Ending').onchange=refresh;
    q('Read').onclick=()=>pick('csv');q('Sample').onclick=()=>pick('sample');
    q('Template').onclick=()=>task(async()=>ctx.api('saveText',{name:'Rainfall-example.csv',ext:'csv',text:await call('template')}));
    q('Setup').onclick=()=>go(false);q('Run').onclick=()=>go(true);
    resetRain();
    await task(async()=>{
      init=await call('init',{params});
      list()
    });
    if(init&&site.lesson){
      q('Budget').value=480;
      q('K1').click();q('K9').click();
      q('Notice').textContent=t('练习预设为 S4 上限 140 m²、单块至少 50 m²。创建基准副本，可撤销。','Lesson presets cap S4 at 140 m² with a 50 m² minimum footprint. Creates an undoable copy.');
      q('Sample').click()
    }
    if(!init){d.querySelector('main').inert=true;q('Notice').textContent=t('场地未通过检查，原工程保持不变。','Site check failed. The previous project is intact.')}
 }
 return {open}
})();
