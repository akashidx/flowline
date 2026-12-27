'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const root=document.documentElement, en=root.lang==='en';
const txt=(z,e)=>en?e:z;
const menu=$('#menu'),nav=$('#nav');
const action=(sel,fn)=>$(sel).addEventListener('click',fn);
const mode=m=>{root.dataset.mode=m;$('#theme').setAttribute('aria-pressed',String(m==='dark'))};
try {mode(localStorage.getItem('flowline-mode')==='dark'?'dark':'light')} catch {mode('light')}
action('#theme',()=>{mode(root.dataset.mode==='dark'?'light':'dark');try{localStorage.setItem('flowline-mode',root.dataset.mode)}catch{}});
function fold(open){menu.setAttribute('aria-expanded',String(open));nav.classList.toggle('open',open)}
menu.onclick=()=>fold(!nav.classList.contains('open'));
document.addEventListener('click',e=>{if(!menu.contains(e.target))fold(false)});
function refresh(){
  const here=$$('main section').filter(s=>s.getBoundingClientRect().top<145).pop();
  const id=here?.id||'overview';
  $$('#nav a').forEach(a=>{const selected=a.hash==='#'+id;a.classList.toggle('current',selected);
    if(selected)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current')});
  const indexRect=$('#index7').getBoundingClientRect();
  const place=indexRect.top<152&&indexRect.bottom>145?'index7':id;
  $('.lang').href=(en?'index.html':'en.html')+(place==='overview'?'':'#'+place)
}
window.addEventListener('scroll',refresh,{passive:true});refresh();
const tabs=$$('[data-screen]'),slide=$('#slide'),screenImage=$('#screen');
let current=0;
function show(n){
  current=(n+tabs.length)%tabs.length;
  const tab=tabs[current], {screen,desc}=tab.dataset;
  tabs.forEach(b=>b.setAttribute('aria-pressed',String(b===tab)));
  const src='img/'+screen+'.webp';
  slide.href=src;slide.dataset.light=desc;screenImage.src=src;screenImage.alt=desc;
  $('#caption').textContent=desc;$('#counter').textContent='0'+(current+1)+' / 0'+tabs.length;
  const list=tab.parentNode;
  if(list.scrollWidth>list.clientWidth)list.scrollLeft=tab.offsetLeft-list.offsetWidth/2+tab.offsetWidth/2;
}
tabs.forEach((b,i)=>b.onclick=()=>show(i));
action('#prev',()=>show(current-1));action('#next',()=>show(current+1));
let touch;
screenImage.addEventListener('touchstart',e=>{touch=e.touches[0]},{passive:true});
screenImage.addEventListener('touchend',e=>{const p=e.changedTouches[0];if(touch&&Math.abs(p.clientY-touch.clientY)<60&&Math.abs(p.clientX-touch.clientX)>45)show(current+(p.clientX<touch.clientX?1:-1));touch=null},{passive:true});
const viewer=$('#viewer'),canvas=$('#canvas'),large=$('#large');
const images=$$('[data-light]');
let selected=null;
function zoom(big){
  canvas.classList.toggle('big',big);
  $('#actual').textContent=big?txt('适合窗口','Fit to window'):txt('查看原图','Full size');
  canvas.scrollTop=0;canvas.scrollLeft=0;
}
function present(el){
  selected=el;large.src=el.href;large.alt=el.dataset.light;$('#legend').textContent=large.alt;
  zoom(false);if(!viewer.open)viewer.showModal();
}
images.forEach(a=>a.addEventListener('click',e=>{
  if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||!viewer.showModal)return;
  e.preventDefault();present(a)
}));
action('#exit',()=>viewer.close());
action('#actual',()=>zoom(!canvas.classList.contains('big')));
action('#canvas',e=>{
  const rect=large.getBoundingClientRect(),w=(e.clientX-rect.left)/rect.width,h=(e.clientY-rect.top)/rect.height;
  zoom(!canvas.classList.contains('big'));
  if(canvas.classList.contains('big')){
    canvas.scrollLeft=large.clientWidth*w-canvas.clientWidth/2;
    canvas.scrollTop=large.clientHeight*h-canvas.clientHeight/2;
  }
});
viewer.addEventListener('click',e=>{if(e.target===viewer)viewer.close()});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape')fold(false);
  if(e.altKey||e.metaKey||e.ctrlKey||!['ArrowLeft','ArrowRight'].includes(e.key))return;
  const delta=e.key==='ArrowLeft'?-1:1;
  if(viewer.open){
    if(canvas.classList.contains('big'))return;
    e.preventDefault();
    if(selected===slide){show(current+delta);present(slide)}
    else if(selected.classList.contains('plate')){
      const plates=$$('.plate');present(plates[(plates.indexOf(selected)+delta+plates.length)%plates.length])
    }
  }else if($('.gallery').contains(e.target)){
    e.preventDefault();show(current+delta);if(e.target.dataset.screen)tabs[current].focus({preventScroll:true})
  }
});
$$('[data-copy]').forEach(b=>b.addEventListener('click',async()=>{
  try{
    await navigator.clipboard.writeText(b.dataset.copy);
    const s=b.querySelector('span');if(!b.dataset.label)b.dataset.label=s.textContent;
    s.textContent=txt('已复制','Copied');$('#status').setAttribute('aria-label',s.textContent);
    setTimeout(()=>{s.textContent=b.dataset.label},1700)
  }catch{window.prompt(txt('复制以下内容','Copy this text'),b.dataset.copy)}
}));

const demos7=$$('[data-demo7]'), preview7=$('#demo7');
function change7(i){
  const b=demos7[(i+demos7.length)%demos7.length];
  demos7.forEach(item=>item.setAttribute('aria-pressed',String(b===item)));
  const caption=b.querySelector('strong').textContent;
  const src='img/seven-'+b.dataset.demo7+'.png';
  $('.description7').textContent=b.lastElementChild.textContent;
  preview7.href=src;preview7.dataset.light=caption;
  const picture=preview7.querySelector('img');
  picture.src=src;picture.alt=caption;
  $('#demoCaption').textContent='0'+(demos7.indexOf(b)+1)+' / 06　'+caption;
}
demos7.forEach((b,i)=>b.onclick=()=>change7(i));
document.addEventListener('keydown',e=>{
  if(e.altKey||e.metaKey||e.ctrlKey||!['ArrowLeft','ArrowRight'].includes(e.key))return;
  const zoomed=viewer.open&&selected===preview7&&!canvas.classList.contains('big');
  if(!zoomed&&(viewer.open||!demos7.includes(e.target)))return;
  e.preventDefault();
  change7(demos7.indexOf($('.controls7 [aria-pressed=true]'))+(e.key==='ArrowRight'?1:-1));
  if(zoomed)present(preview7);
  else $('.controls7 [aria-pressed=true]').focus({preventScroll:true});
});

const lookup7=$('#lookup7');
const norm7=s=>s.normalize('NFKC').toLowerCase().replace(/[\s._→·…/\-]+/g,'');
const commands7=$$('#commands7 tbody tr').map(r=>[r,norm7(r.textContent+' '+r.dataset.search)]);
function search7(){
  const q=norm7(lookup7.value).replace(/^#/,'');
  let count=0;
  for (const [row,words] of commands7){
    row.hidden=/^\d+$/.test(q)?Number(row.dataset.id)!==Number(q):!words.includes(q);
    if(!row.hidden)count++;
  }
  $('#found7').textContent=count+' / '+commands7.length;
  $('#empty7').hidden=count!==0;
  $('.scroll7').scrollTop=0;
}
lookup7.addEventListener('input',search7);
$$('[data-example], #reset7').forEach(b=>b.onclick=()=>{
  lookup7.value=b.dataset.example||'';search7();lookup7.focus({preventScroll:true});
});
search7();
