window.SheetLibrary=(()=>{
 async function open(){
  const t=tr,local=v=>{const [zh,en]=v.split('|');return esc(t(zh,en||zh))};
  if(document.querySelector('.wk-lib'))return;
  let pages;
  try{pages=await api('artwork',{op:'list'})}catch(e){toast(e.message,true);return}
  const d=document.createElement('dialog'),sel=s=>d.querySelector(s);
  d.className='wk-lib';let group='',index=-1,serial=0,z=1,x=0,y=0,drag;
  d.innerHTML=`<div class="wk-top"><b>FLOWLINE <i>/</i> ${t('示例图集','SHEET LIBRARY')}</b>
   <span id="wk-num"></span><button id="wk-prev" aria-label="${t('上一张','Previous')}">←</button>
   <button id="wk-next" aria-label="${t('下一张','Next')}">→</button>
   <button id="wk-close">${t('关闭','Close')}　×</button></div>
   <div class="wk-body"><div class="wk-list">${pages.map((v,i)=>{
     let heading=group==v.g?'':`<div>${local(v.g)}</div>`;group=v.g;
     return heading+`<button data-wk="${i}"><small>${esc(v.id)}</small>${local(v.name)}${v.mark?`<em>${local(v.mark)}</em>`:''}</button>`
   }).join('')}</div><div class="wk-main"><div class="wk-box"><img hidden draggable="false"><div class="wk-status" role="status"></div></div>
    <div class="wk-controls"><b></b><button id="wk-minus">−</button><button id="wk-fit"></button><button id="wk-plus">+</button></div>
    <div class="wk-foot"><div></div><p></p><section></section></div></div></div>`;
  document.body.appendChild(d);
  const close=()=>{serial++;if(d.open)d.close();d.remove()};
  const box=sel('.wk-box'),img=sel('img'),foot=sel('.wk-foot'),state=sel('.wk-status'),fit=sel('#wk-fit');
  function transform(){
   const edge=(n,limit)=>Math.max(-limit,Math.min(n,limit));
   x=edge(x,(z-1)*box.clientWidth/2);y=edge(y,(z-1)*box.clientHeight/2);
   img.style.transform=`translate(${x}px,${y}px) scale(${z})`;
   fit.textContent=z===1?t('适合窗口','Fit'):Math.round(z*100)+'%';
   box.style.cursor=z>1?'grab':'zoom-in';
  }
  const zoom=(scale,u=0,v=0)=>{
    const target=Math.max(1,Math.min(scale,9));
    x=u-(u-x)*target/z;y=v-(v-y)*target/z;z=target;transform();
  };
  function pointerZoom(e,v){let r=box.getBoundingClientRect();zoom(v,e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2)}
  box.onwheel=e=>{e.preventDefault();pointerZoom(e,z*Math.exp(-e.deltaY*.0018))};
  box.ondblclick=e=>pointerZoom(e,z>1?1:2.6);
  box.onpointerdown=e=>{drag=[e.clientX-x,e.clientY-y];box.setPointerCapture(e.pointerId)};
  box.onpointermove=e=>{if(drag){x=e.clientX-drag[0];y=e.clientY-drag[1];transform()}};
  box.onlostpointercapture=()=>drag=null;
  fit.onclick=()=>zoom(1);sel('#wk-plus').onclick=()=>zoom(z*1.4);sel('#wk-minus').onclick=()=>zoom(z/1.4);
  async function go(n){
    let token=++serial;index=(n+pages.length)%pages.length;
    const v=pages[index];sel('#wk-num').textContent=String(index+1).padStart(2,'0')+'　/　'+pages.length;
    for(let b of d.querySelectorAll('[data-wk]')){
      b.classList.toggle('picked',+b.dataset.wk==index);
      if(+b.dataset.wk==index)b.scrollIntoView({block:'nearest'});
    }
    foot.firstElementChild.innerHTML=`<b>${local(v.name)}</b>${local(v.caption)}`;
    foot.querySelector('p').innerHTML=local(v.desc);
    const row=foot.querySelector('section');
    row.innerHTML=`<span>${t('定位文件','Show in folder')}</span><button>PNG</button>`+v.files.map(([l])=>`<button>${local(l)}</button>`).join('');
    row.querySelectorAll('button').forEach((b,k)=>b.onclick=async()=>{
      try{await api('artwork',{op:'folder',index,asset:k?k-1:null})}catch(e){state.textContent=e.message}
    });
    if(v.src.startsWith('Studio/Study/')){
     const b=document.createElement('button');b.id='wk-study';b.textContent=t('调整这张展板 ↗','Edit this board ↗');
     b.onclick=()=>{close();DesignPair.open('',false,true)};row.appendChild(b);
    }
    if(v.src.startsWith('Studio/Paint/')){
     const b=document.createElement('button');b.id='wk-site';b.textContent=t('查看改造落位 ↗','Inspect site ↗');
     b.onclick=()=>{close();PaintDesktop.inspect()};row.appendChild(b);
    }
    img.hidden=true;zoom(1);state.textContent=t('正在读取原图…','Loading sheet…');sel('.wk-controls b').textContent='';
    try{
      const file=await api('artwork',{op:'image',index});
      if(token!==serial)return;
      img.src=file.src;await img.decode();if(token!==serial)return;
      img.hidden=false;state.textContent='';img.dataset.ready=index;
      sel('.wk-controls b').textContent=file.width+' × '+file.height+' px';
    }catch(e){if(token===serial)state.textContent=e.message}
  }
  d.querySelectorAll('[data-wk]').forEach(b=>b.onclick=()=>go(+b.dataset.wk));
  sel('#wk-prev').onclick=()=>go(index-1);sel('#wk-next').onclick=()=>go(index+1);
  sel('#wk-close').onclick=close;d.onclose=()=>{if(d.isConnected)close()};
  d.oncancel=e=>{e.preventDefault();close()};
  d.onkeydown=e=>{
    e.stopPropagation();
    if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();go(index+(e.key==='ArrowLeft'?-1:1))}
    if(e.key==='Home')go(0);if(e.key==='End')go(pages.length-1);
  };
  d.showModal();go(0);
 }
 return {open}
})();