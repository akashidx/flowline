/* Offline 2025 calendar windows. The server rebuilds each selection from local data. */
window.HourSet=(()=>{
 const t=(a,b)=>tr(a,b),time=v=>esc(v.slice(5).replace('T',' '));
 const explain=v=>{const note=String(v?.message||v);const sep=note.indexOf(' / ');return sep<0?note:lang==='en'?note.slice(sep+3):note.slice(0,sep)};
 const pick=(k,title,vs,n)=>'<label>'+title+'<select id="hs'+k+'">'+vs.map(v=>'<option '+(v===n?'selected':'')+' value="'+v+'">'+v+' h</option>').join('')+'</select></label>';
 function plot(values,max,tail){
   const dx=230/(values.length+tail),a=dx*values.length;
   return '<svg viewBox="0 0 230 42" aria-hidden="true"><rect x="'+a+'" y="0" width="'+(230-a)+'" height="40" fill="#e3efe6"/>'+
     values.map((v,j)=>{let h=37*v/(max||1);return '<rect x="'+(dx*j)+'" y="'+(39-h)+'" width="'+Math.max(1,dx-1)+'" height="'+h+'" fill="'+(v===max?'#0e4761':'#478993')+'"/>'}).join('')+
     '<path d="M0 39.5 H230" stroke="#9db8b4"/><text x="'+((a+230)/2)+'" y="24" text-anchor="middle" fill="#27644c" font-size="10">'+tail+'h</text></svg>'
 }
 function rows(q,selectable){
    const maximum=Math.max(...q.windows.map(w=>Math.max(...w.values)));
    return q.windows.map((w,i)=>'<label class="hs-row">'+
     (selectable?'<input type="checkbox" data-window="'+w.start+'" '+(i<2?'checked':'')+'>':'')+
     '<b class="hs-idx">0'+(i+1)+'</b><span class="hs-time"><b>'+time(w.label)+' → '+time(w.end_exclusive)+'</b><small>'+
     t('开始连续无雨 ','Dry from ')+time(w.wet_end_exclusive)+'</small></span>'+plot(w.values,maximum,q.tail)+
     '<span class="hs-mm"><b>'+w.amount.toFixed(4)+' mm</b><small>'+t('最大小时量 ','Max hour ')+Math.max(...w.values).toFixed(4)+' mm</small></span></label>').join('')
 }
 function description(q){
    return '<div class="hs-head"><b>2025　/　UTC+8</b><span>'+q.lon+'°E　'+q.lat+'°N'+(q.km!=null?'　·　'+t('距查询点 ','Offset ')+q.km.toFixed(1)+' km':'')+'</span><strong>NASA POWER　/　MERRA-2</strong></div>'
 }
 function explainTail(){
    return t('各场独立初始化。绿段为库中连续零雨量，不保证完全退水。逐小时再分析会平滑短峰，不能代替设计暴雨或现场观测。','Each event starts independently. Green bands are recorded dry hours, not proof of full drainage. Hourly reanalysis smooths peaks and cannot replace local design storms or observations.')
 }
 async function open(coord,live){
    const d=$('#dialog'),original=source;
    if(d.open||!live()||running)return;
    d.classList.add('hs-dialog');
    let revision=0,active=null,draft=null,preparing=false;
    const promise=modal(t('用 2025 年降雨比较方案','Design with 2025 storms'),
      '<div class="hs-body"><div class="hs-controls">'+pick('Span',t('主段','Main'),[12,24,48],24)+pick('Tail',t('无雨尾段','Dry tail'),[6,12,24],12)+
      '<b id="hsPicked" aria-live="polite"></b></div><p class="hs-intro">'+t('按主段总量排序，主段末小时须有雨，时段完整且互不重叠。最多列 8 场，选择 2 至 4 场。首个勾选行作为工程原雨。','Ranked by depth, ending with a wet hour. Up to eight complete, non-overlapping windows. Select two to four. The top checked row supplies the project rain.')+'</p>'+
      '<div id="hsGrid"></div><div id="hsRows"></div><p id="hsError" role="alert" hidden></p><p class="hs-tip">'+explainTail()+'</p></div>',
      t('创建副本并设置方案','Create copy and set limits'));
    const q=id=>d.querySelector('#'+id);
    const btn=q('ok');btn.id='ok';btn.disabled=true;
    const submit=btn.onclick;
    const inputs=()=>Array.from(d.querySelectorAll('[data-window]'));
    function update(){
        const selected=inputs().filter(n=>n.checked);
        btn.disabled=!active||selected.length<2||selected.length>4||preparing;
        for(const n of inputs())n.disabled=preparing||(!n.checked&&selected.length>=4);
        q('hsPicked').textContent=selected.length+t(' 场已选',' selected')+(selected.length?'　/　'+t('首场 ','First ')+time(active.windows.find(w=>w.start===+selected[0].dataset.window).label):'')
    }
    function message(s){q('hsError').textContent=s;q('hsError').hidden=!s}
    async function refresh(){
        const v=++revision;active=null;
        q('hsRows').replaceChildren();q('hsGrid').replaceChildren();message('');update();
        try{
            const a=await api('hourWindows',{...coord,span:+q('hsSpan').value,tail:+q('hsTail').value});
            if(!d.open||v!==revision)return;
            active=a;q('hsGrid').innerHTML=description(a);q('hsRows').innerHTML=rows(a,true);
            if(a.windows.length<2)message(t('可用时段少于两场。请调整主段或尾段，或在逐时页单独导出 CSV。','Fewer than two windows. Adjust the hours or export an individual CSV from Hourly.'));
            update()
        }catch(e){if(d.open&&v===revision)message(explain(e))}
    }
    q('hsSpan').onchange=q('hsTail').onchange=refresh;q('hsRows').onchange=update;
    const back=q('abort');
    btn.onclick=async()=>{
        if(!active||preparing||btn.disabled||!live()||original!==source)return;
        const starts=inputs().filter(n=>n.checked).map(n=>+n.dataset.window);
        preparing=true;message('');update();
        const old=d.oncancel;d.oncancel=e=>e.preventDefault();
        back.disabled=q('hsSpan').disabled=q('hsTail').disabled=true;
        try{
            draft=await api('hourSelection',{...coord,span:active.span,tail:active.tail,starts,text:original});
            if(!live()||source!==original)throw Error(t('工程已改变，请重试。','Project changed. Try again.'));
            await api('detachDraft');submit()
        }catch(e){draft=null;message(explain(e))}
        finally{
            preparing=false;d.oncancel=old;
            back.disabled=q('hsSpan').disabled=q('hsTail').disabled=false;update()
        }
    };
    refresh();let yes=false;
    try{yes=await promise}finally{revision++;d.classList.remove('hs-dialog')}
    if(!yes||!draft||original!==source)return;
    adoptCopy(draft);cart.reset();navigate('map');
    await AutoDesign.open()
 }
 async function review(items,state,onset){
    const d=document.createElement('dialog'),q={...items[0].grid,windows:items.map(e=>({...e.grid,amount:e.rain_mm,values:e.values}))};
    d.className='hs-dialog hs-check';d.id='hsCheck';d.setAttribute('aria-labelledby','hsReviewTitle');
    d.innerHTML='<h2 id="hsReviewTitle">'+t('核对原始降雨日期','Original calendar dates')+'</h2>'+
        '<div class="hs-body">'+description(q)+'<p class="hs-intro">'+t('按原日期分别计算现状和所有可落位的候选。第一行对应当前画布。更换场次时，请从原始管网进入「全国数据」。','Each date uses the same layouts and its own reference run. The first row is the current model. To change the set, use the original site in Climate data.')+'</p><div id="hsRows">'+rows(q,false)+'</div><p class="hs-tip">'+explainTail()+'</p></div>'+
        '<div class="actions"><button class="sbtn" id="hsOne">'+t('仅用第一场','First only')+'</button><button class="sbtn" id="hsBack">'+t('取消','Cancel')+'</button><button id="hsAll" class="sbtn primary">'+t('使用全部场次','Use all dates')+'</button></div>';
    document.body.appendChild(d);
    d.addEventListener('close',()=>d.remove(),{once:true});
    d.querySelector('#hsBack').onclick=()=>d.close();
    function set(n){d.close();state.sweep=n?{grid:n}:null;state.proof=null;onset()}
    d.querySelector('#hsOne').onclick=()=>set(0);
    d.querySelector('#hsAll').onclick=()=>set(items.length);
    d.showModal()
 }
 return {open,review}
})();
