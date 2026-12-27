/* The search score, not a front-end re-ranking, determines the Pareto set.
   Lines use OUT report indices. Sparse runs have no interpolated values. */
(function () {
'use strict';
const colors=['#087d70','#335e87','#d66a2b'],pale=['#e1f3ed','#e5eef6','#fff0e6'];
const ink='#183e39',sub='#496760',guide='#dae7e1',baseColor='#758999';
const units={LPS:'L/s',CMS:'m³/s',MLD:'ML/d',CFS:'ft³/s',GPM:'GPM',MGD:'MGD'};
const clamp=(x,l,h)=>Math.max(l,Math.min(x,h)),valid=v=>Number.isFinite(v)&&v>=0;
const num=(x,d=2)=>{
 if(!Number.isFinite(x))return '—';
 if(x===0)return '0';
 const a=Math.abs(x);
 if(a>=1e7||a<.0001)return x.toExponential(2);
 return (+x.toFixed(a<1?Math.max(d,2-Math.floor(Math.log10(a))):d)).toString();
};
const delta=x=>x===0?'0':!Number.isFinite(x)?'—':(x<0?'−':'+')+num(Math.abs(x),3);
const tick=(v,scale)=>{
 const step=scale.ticks[1]-scale.ticks[0];
 if(!(step>0))return num(v);
 const precision=Math.max(0,Math.min(11,1-Math.floor(Math.log10(step))));
 return step>=.001&&v<1.e8?String(+v.toFixed(precision)):String(+v.toPrecision(10));
};
const idLabel=i=>String(i+1).padStart(2,'0');
const font='px "Segoe UI","Microsoft YaHei",sans-serif';
const nice=(v)=>{
 if(!(v>0))return 1;
 const f=Math.pow(10,Math.floor(Math.log10(v))),u=v/f;
 return (u<=1?1:u<=2?2:u<=2.5?2.5:u<=5?5:10)*f;
};
function axis(low,high,bins,zero=false,signed=false){
 if(low===high){
  const margin=Math.max(1e-6,low*.04||1);
  high+=margin;low=signed?low-margin:Math.max(0,low-margin);
 }
 const step=nice((high-low)/bins);
 const lo=zero?0:signed?Math.floor(low/step)*step:Math.max(0,Math.floor(low/step)*step),hi=Math.ceil(high/step)*step;
 const ticks=[];
 for(let i=0;i<=Math.round((hi-lo)/step)&&i<20;i++)ticks.push(+(lo+i*step).toPrecision(12));
 return {lo,hi,ticks};
}
function makeSeries(dense,short,n,difference=null){
 const all=!!difference||Array.isArray(dense)&&dense.length===n;
 const map=new Map();
 if(!all&&Array.isArray(short))for(const p of short){
  if(Array.isArray(p)&&Number.isInteger(p[0])&&p[0]>=0&&p[0]<n&&valid(p[1]))map.set(p[0],p[1]);
 }
 const value=i=>difference?difference(i):all?(valid(dense[i])?dense[i]:null):(map.get(i)??null);
 let maximum=0,minimum=0,peak=-1,count=0;
 const keys=all?null:[...map.keys()].sort((a,b)=>a-b);
 function each(fn){if(all){for(let i=0;i<n;i++){const v=value(i);if(v!==null)fn(i,v)}}else for(const i of keys)fn(i,map.get(i))}
 each((i,v)=>{count++;if(peak<0||v>maximum){peak=i;maximum=v}if(v<minimum)minimum=v});
 // Cache first, min, max and last by screen column. A missing report always
 // breaks the path, even when it lies in a single compressed display column.
 let width=0,bins;
 function points(w){
  if(width===w)return bins;
  width=w;bins=[];
  let prev=-2,col=-1,first,last,min,max;
  function flush(){
   if(first===undefined)return;
   let prior;
   for(const i of [first,Math.min(min,max),Math.max(min,max),last]){
    if(i!==prior)bins.push([i,value(i)]);prior=i;
   }
   first=undefined;
  }
  each((i,v)=>{
   const b=Math.floor(i*w/Math.max(1,n-1));
   if(i!==prev+1||b!==col)flush();
   if(i!==prev+1&&bins.length)bins.push(null);
   if(first===undefined)first=min=max=i;
   if(v<value(min))min=i;if(v>value(max))max=i;
   prev=last=i;col=b;
  });
  flush();return bins;
 }
 return {value,maximum,minimum,peak,sparse:count<n,count,points};
}
function timeLabels(first,n,seconds){
 // Treat SWMM dates as wall times, independent of the computer's time zone.
 const raw=String(first||'').match(/^(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(:\d\d)?/);
 const start=raw?Date.parse(raw[1]+'T'+raw[2]+(raw[3]||':00')+'Z'):NaN;
 const validTime=Number.isFinite(start)&&seconds>0&&Number.isFinite(new Date(start+(n-1)*seconds*1000).getTime());
 const stamp=i=>validTime?new Date(start+i*seconds*1000).toISOString().slice(0,19).replace('T',' '):'#'+(i+1);
 const end=stamp(n-1),begin=stamp(0);
 const offset=begin.slice(0,4)!==end.slice(0,4)?0:begin.slice(0,10)!==end.slice(0,10)?5:11;
 const stop=seconds%60||begin.slice(-2)!=='00'?19:16;
 return {stamp,axis:i=>validTime?stamp(i).slice(offset,stop):stamp(i),
  read:i=>validTime?stamp(i).slice(offset===0?0:5,stop):stamp(i)};
}
window.ConceptChart=function(root,lang,onselect){
 const zh=lang!=='en',t=(a,b)=>zh?a:b;
 const ref=t('现状','Base'),peakWord=t('峰值','Peak'),volWord=t('总量','Vol.'),areaWord=t('面积','Area');
 const trendHelp=t('系统地表径流。← → 逐个报告时刻，Home / End 跳至首尾，Page Up / Down 跳十步。','System surface runoff. ← → one report, Home / End first or last, Page Up / Down ten reports.');
 const scatterHelp=t('横轴为全时段报告径流量，纵轴为报告时刻的系统径流峰值。← → 浏览评分点，Enter 定位入选方案。','Full-run report volume on x, saved system runoff peak on y. ← → browse scored trials, Enter selects a finalist.');
 const el=document.createElement('div');el.className='cc54';
 el.innerHTML='<div class="cc54-bar">'+
 '<div class="cc54-tabs"><button type="button" data-action="runoff">'+t('径流过程','Runoff')+'</button><button type="button" data-action="pareto">Pareto</button></div>'+
 '<span class="cc54-hint cc54-wide"></span><div class="cc54-gap"></div><span class="cc54-size" hidden>'+t('面积','Area')+'</span><span class="cc54-ref"></span><div class="cc54-key"></div></div>'+
 '<div class="cc54-body"><canvas class="cc54-canvas" tabindex="0"></canvas><div class="cc54-blank" hidden></div></div>'+
 '<div class="cc54-read"><div class="cc54-row cc54-main" aria-live="polite" aria-atomic="true"></div>'+
 '<div class="cc54-row cc54-sub"><div class="cc54-time">'+
 '<button type="button" class="cc54-arr" data-action="prev">‹</button><input type="text" inputmode="numeric" autocomplete="off" spellcheck="false">'+
 '<span class="cc54-total"></span><button type="button" class="cc54-arr" data-action="next">›</button>'+
 '<button type="button" data-action="base"></button><button type="button" data-action="peak"></button></div>'+
 '<span class="cc54-info"></span><div class="cc54-leg" hidden></div><div class="cc54-other" hidden>'+
 '<button type="button" class="cc54-arr" data-action="back">‹</button><span class="cc54-index"></span>'+
 '<button type="button" class="cc54-arr" data-action="forward">›</button></div></div></div>';
 root.replaceChildren(el);
 const q=s=>el.querySelector('.cc54-'+s),act=s=>el.querySelector('[data-action="'+s+'"]');
 const canvas=q('canvas'),ctx=canvas.getContext('2d'),input=el.querySelector('input');
 const blank=q('blank'),main=q('main'),info=q('info'),leg=q('leg'),key=q('key');
 let proof,opts=[],base,curve=[],active=-1,n=0,unit='',time,points=[],picked=-1,cursor=0,mode='runoff';
 let request=0,dead=false,area;
 const current=()=>active<0?null:curve[active+1];
 function atPeak(i){
  const stats=i<0?proof?.selection?.baseline:opts[i]?.score?.design;
  const index=stats?.peak_report;
  if(Number.isInteger(index)&&index>=1&&index<=n)return index-1;
  const s=curve[i+1];
  return s&&s.maximum>0&&!s.sparse?s.peak:-1;
 }
 const color=i=>colors[i%3];
 const role=name=>({peak:t('削峰优先','Peak reduction'),volume:t('减量优先','Volume reduction'),
    balanced:t('综合平衡','Balanced'),least_area:t('少占地','Compact footprint'),alternative:t('另一种布局','Alternative layout')}[name]||'');
 const method=k=>k==='mixed'?t('组合改造','Combined'):k==='rg'?t('雨水花园','Rain garden'):k==='deseal'?t('去硬化','Deseal'):'';
 const title=(node,v)=>{node.title=v;node.setAttribute('aria-label',v)};
 title(act('prev'),t('前一报告时刻','Previous report'));title(act('next'),t('后一报告时刻','Next report'));
 title(act('back'),t('上一试算点','Previous trial'));title(act('forward'),t('下一试算点','Next trial'));
 title(act('runoff'),trendHelp);title(act('pareto'),scatterHelp);title(input,t('报告序号，回车定位','Report number. Press Enter to go'));
 title(q('size'),t('圆越大，去硬化或雨水花园占地越大。小点设最小显示尺寸。','Larger circles mean more converted land or garden footprint. Small dots have a minimum display size.'));
 const front=t('其余前沿','Other frontier'),other=t('其余评分','Other scored'),chosen=t('入选','Selected');
 leg.innerHTML='<span><i class="cc54-best"></i>'+chosen+'</span><span><i class="cc54-front"></i>'+front+'</span><span><i></i>'+other+'</span>';
 title(leg,t('前沿由峰值、报告径流量及措施面积三个目标共同筛选。颜色对应入选号。','The frontier uses peak, report volume and intervention area. Colors match finalist numbers.'));
 function init(data){
  proof=data||null;
  opts=(Array.isArray(data?.options)?data.options:[]).filter(o=>o?.score?.id);
  const sel=data?.selection||{},meta=sel.baseline||{},timing=data?.timing||meta,ts=data?.timeseries||{};
  n=Number.isSafeInteger(timing.n)&&timing.n>0?timing.n:0;
  time=timeLabels(timing.first,n,timing.step_s);
  unit=units[sel.flow||meta.flow]||'';
  base=makeSeries(ts.baseline,data?.baseline_curve,n);
  curve=[base,...opts.map(o=>makeSeries(ts.designs?.[o.score.id],o.curve,n))];
  cursor=clamp(atPeak(-1),0,Math.max(0,n-1));
  const pareto=new Set(sel.pareto||[]),idx=new Map(opts.map((o,i)=>[o.score.id,i]));
  const candidateRows=data?.storms?data.storms.rows.filter(p=>p.eligible).map(p=>({...p,peak:p.worst_peak_pct,volume_m3:p.worst_lower_pct})):(Array.isArray(data?.trials)?data.trials:[]);
  points=candidateRows.filter(p=>p&&valid(p.area_m2)&&valid(p.peak)&&Number.isFinite(p.volume_m3))
   .map(p=>({...p,option:idx.get(p.id)??-1,frontier:pareto.has(p.id)}))
   .sort((a,b)=>a.volume_m3-b.volume_m3||a.peak-b.peak||a.area_m2-b.area_m2);
  if(proof?.storms){
    title(act('pareto'),t('各场最低削峰率与最低减量下限。图中只列全场通过的方案。','Minimum peak reduction and minimum lower volume bound. Only layouts passing all storms are shown.'));
    title(leg,t('跨场前沿同时比较最弱削峰率、最弱减量下限及占地。','Worst-case peak reduction, lower volume bound and footprint.'))
  }
  key.replaceChildren();
  opts.forEach((o,i)=>{
   const btn=document.createElement('button');btn.type='button';btn.textContent=idLabel(i);btn.dataset.option=i;
   btn.style.setProperty('--cc54-c',color(i));btn.style.setProperty('--cc54-bg',pale[i%3]);
   title(btn,[idLabel(i),role(o.role),method(o.score.kind)].join(' · '));key.append(btn);
  });
  input.style.width=Math.max(4,String(n).length+2)+'ch';q('total').textContent='/ '+n;
  input.value=String(cursor+1);
 }
 function update(data,id){
  if(dead)return;
  const fresh=!base||proof!==data&&(!proof?.ticket||proof.ticket!==data?.ticket);
  const prior=cursor;
  if(!base||proof!==data)init(data);
  if(!fresh&&n)cursor=clamp(prior,0,n-1);
  active=opts.findIndex(o=>o.score.id===id);if(active<0&&opts.length)active=0;
  picked=points.findIndex(p=>p.option===active&&active>=0);
  if(picked<0&&points.length)picked=0;
  heads();schedule();
 }
 function heads(){
  const trend=mode==='runoff';
  for(const b of key.children)b.setAttribute('aria-pressed',String(+b.dataset.option===active));
  for(const m of ['runoff','pareto'])act(m).setAttribute('aria-pressed',String(m===mode));
  q('ref').classList.toggle('cc54-line',trend);q('ref').textContent=trend?ref:points.length+t(' 个已评分',' scored');
  q('hint').textContent=proof?.storms?(trend?t('工程原雨 · ← → 移动','Project rain · ← →'):t('全场通过 · 最低改善越大越靠右上','Passed · larger minima ↗')):trend?t('报告时刻 · ← → 移动','Reports · ← → move'):t('峰值、总量越低越靠左下','Lower peak and volume ↙');
  q('time').hidden=!trend;info.hidden=!trend;leg.hidden=trend;q('other').hidden=trend;
  q('size').hidden=trend;
  canvas.setAttribute('role','slider');title(canvas,trend?trendHelp:proof?.storms?act('pareto').title:scatterHelp);
  for(const prop of ['min','max','now','text'])canvas.removeAttribute('aria-value'+prop);
  canvas.setAttribute('aria-valuemin','1');canvas.setAttribute('aria-valuemax',String(Math.max(1,trend?n:points.length)));
  if(trend){
   act('base').textContent=t('现状峰','Base peak');
   act('peak').textContent=idLabel(active)+' '+t('峰','peak');act('peak').hidden=active<0;
   act('base').disabled=atPeak(-1)<0;act('peak').disabled=atPeak(active)<0;
   title(act('base'),t('跳到现状最大报告值','Go to maximum baseline report'));
   title(act('peak'),t('跳到当前入选方案的最大报告值','Go to maximum report for the current finalist'));
  }
 }
 function schedule(){
  if(!request&&!dead)request=requestAnimationFrame(()=>{request=0;draw()});
 }
 function choose(i){
  if(i<0||!opts[i])return;
  const id=opts[i].score.id;
  update(proof,id);
  if(typeof onselect==='function')onselect(id);

 }
 function add(a,b,fg='',tip=''){
  const span=document.createElement('span'),v=document.createElement('b');
  if(fg)span.style.color=fg;
  span.textContent=a?a+' ':'';v.className='cc54-val';v.textContent=b;
  if(fg)v.style.color=fg;
  span.append(v);if(tip)span.title=tip;main.append(span);
 }
 function readLine(){
  const v=base.value(cursor),a=current(),w=a?.value(cursor),partial=base.sparse||a?.sparse;
  add('',time.read(cursor),'',time.stamp(cursor));
  add(ref,num(v),'#526977',v==null?'':v+' '+unit);
  if(a){
   add(idLabel(active),num(w),color(active),w==null?'':w+' '+unit);
   const d=v==null||w==null?null:w-v;
   add('Δ',delta(d)+(unit?' '+unit:''),'',d==null?'':d+' '+unit);
  }else if(unit)add('',unit);
  act('prev').disabled=cursor===0;act('next').disabled=cursor>=n-1;
  if(document.activeElement!==input)input.value=cursor+1;
  const text=a?'Δ = '+idLabel(active)+' − '+ref:'';
  info.textContent=(partial?t('抽样 · 缺值留空','Sparse · gaps')+'  ':'')+text;
  info.classList.toggle('cc54-missing',!!partial);
  info.title=partial?t('旧版缩略序列。只显示实际保留的时刻，— 表示没有该值。','Legacy overview. Only stored reports are shown. A dash means missing data.'):trendHelp;
  canvas.setAttribute('aria-valuenow',String(cursor+1));
  canvas.setAttribute('aria-valuetext',[time.stamp(cursor),ref,num(v),a?idLabel(active)+' '+num(w):'',unit].join(' '));
 }
 function readDot(){
  const p=points[picked];
  const state=p.option>=0?chosen+' '+idLabel(p.option):p.frontier?front:other;
  const multi=!!proof?.storms;
  const pl=multi?t('最低削峰','Minimum peak drop'):peakWord,vl=multi?t('最低减量下限','Volume lower bound'):volWord;
  const pu=multi?'%':unit,vu=multi?'%':'m³';
  const detail=[state,method(p.kind),p.id,pl+' '+p.peak+' '+pu,vl+' '+p.volume_m3+' '+vu,areaWord+' '+p.area_m2+' m²'].join(' · ');
  add('',state,p.option>=0?color(p.option):p.frontier?colors[0]:sub,detail);
  if(el.clientWidth>=620)add('',method(p.kind),sub,detail);
  add('',(multi?p.peak.toFixed(4):num(p.peak))+' '+pu,'',pl+' '+p.peak+' '+pu);
  add('',(multi?p.volume_m3.toFixed(4):num(p.volume_m3))+' '+vu,'',vl+' '+p.volume_m3+' '+vu);
  add('',num(p.area_m2)+' m²','',areaWord+' '+p.area_m2+' m²');
  q('index').textContent=(picked+1)+' / '+points.length;
  act('back').disabled=picked<=0;act('forward').disabled=picked>=points.length-1;
  canvas.setAttribute('aria-valuenow',String(picked+1));canvas.setAttribute('aria-valuetext',detail);
 }
 function line(a,b,c,d,col=guide,width=1,dashes=[]){
  ctx.strokeStyle=col;ctx.lineWidth=width;ctx.setLineDash(dashes);
  ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(c,d);ctx.stroke();ctx.setLineDash([]);
 }
 function label(s,x,y,align='left',col=sub,bold=false){
  ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=col;ctx.font=(bold?'600 ':'')+'11'+font;ctx.fillText(s,x,y);
 }
 function disc(x,y,r,fill,stroke,width=1){
  ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
  if(fill){ctx.fillStyle=fill;ctx.fill()}
  if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke()}
 }
 function plot(w,h,yScale,yCaption,xLabels,xRatio,xCaption='',extra=0,xPositions=null,extraLabel=''){
  const sizes=yScale.ticks.map(v=>ctx.measureText(tick(v,yScale)).width);
  sizes.push(ctx.measureText(extraLabel).width);
  const inset=xCaption?9:0;
  const yPad=Math.ceil(Math.max(...sizes))+22+inset,xLast=xLabels.at(-1);
  const left=Math.max(yPad,ctx.measureText(xLabels[0]).width/2+2),right=w-Math.max(9+inset,ctx.measureText(xLast).width/2+2);
  const top=xCaption?14:10,bottom=h-17-extra-inset,span=Math.max(1,right-left);
  const X=i=>left+xRatio(i)*span,Y=v=>bottom-(v-yScale.lo)/(yScale.hi-yScale.lo)*(bottom-top);
  let prior=Infinity;
  for(const v of yScale.ticks){
   const y=Y(v);
   if(prior-y<12)continue;
   line(left,y,right,y);label(tick(v,yScale),left-5-inset,y,'right');prior=y;
  }
  ctx.save();ctx.translate(7,(top+bottom)/2);ctx.rotate(-Math.PI/2);
  label(yCaption,0,0,'center',ink,true);ctx.restore();
  line(left,bottom,right,bottom,'#abc5bd');
  let edge=-1;
  for(let i=0;i<xLabels.length;i++){
   const x=xPositions?X(xPositions[i]):left+i*span/Math.max(1,xLabels.length-1),s=xLabels[i],half=ctx.measureText(s).width/2;
   if(i!==xLabels.length-1&&(x-half<edge||x+half>right-ctx.measureText(xLast).width/2-9))continue;
   if(xCaption&&i&&i<xLabels.length-1&&Math.abs(x-(left+right)/2)<ctx.measureText(xCaption).width/2+half+8)continue;
   label(s,x,h-6,'center');edge=x+half+7;
  }
  if(xCaption)label(xCaption,(left+right)/2,h-6,'center',ink,true);
  return {X,Y,left,right,top,bottom,span};
 }
 function drawLine(w,h){
  const high=Math.max(...curve.map(s=>s.maximum),0);
  const a=current(),detail=h>=168&&a&&!base.sparse&&!a.sparse;
  const extra=detail?Math.round(clamp(h*.21,39,53)):0;
  // A secondary strip makes small departures visible without offsetting either hydrograph.
  if(detail&&!a.diff)a.diff=makeSeries(null,null,n,i=>a.value(i)-base.value(i));
  const d=detail?a.diff:null,dmin=d?.minimum||0,dmax=Math.max(0,d?.maximum||0);
  const extraLabel=delta(Math.max(dmax,-dmin));
  const yScale=axis(0,high,clamp(Math.floor((h-28-extra)/31),2,5),true);
  const room=ctx.measureText(time.axis(0)).width+24;
  const divs=Math.min(n-1,Math.max(1,Math.floor((w-120)/room)));
  const indices=Array.from({length:divs+1},(_,i)=>Math.round((n-1)*i/Math.max(divs,1)));
  const p=plot(w,h,yScale,unit||'Q',indices.map(time.axis),i=>n<2?0:i/(n-1),'',extra,indices,extra?extraLabel:'');area=p;
  const {X,Y,top,bottom,span}=p;
  function stroke(s,col,size,dashes,toY=Y){
   const pts=s.points(Math.floor(span));
   ctx.strokeStyle=col;ctx.lineWidth=size;ctx.lineJoin='round';ctx.lineCap='round';ctx.setLineDash(dashes);
   ctx.beginPath();
   let count=0;
   for(let j=0;j<pts.length;j++){
    const pair=pts[j];
    if(!pair){count=0;continue}
    const x=X(pair[0]),y=toY(pair[1]);
    if(!count)ctx.moveTo(x,y);else ctx.lineTo(x,y);
    if(!count&&!pts[j+1])ctx.lineTo(x+.1,y);
    count++;
   }
   ctx.stroke();ctx.setLineDash([]);
  }
  for(let i=0;i<opts.length;i++)if(i!==active)stroke(curve[i+1],color(i)+'a8',1.4,[]);
  if(current())stroke(current(),color(active),2.45,[]);
  stroke(base,baseColor,current()?1.8:2.1,[5,4]);
  const x=X(cursor);
  if(d){
   const first=bottom+13,last=bottom+extra-2;
   const y=v=>dmax===dmin?(first+last)/2:last-(v-dmin)/(dmax-dmin)*(last-first);
   ctx.fillStyle='#f2f8f5';ctx.fillRect(p.left,first-3,span,last-first+6);
   line(p.left,y(0),p.right,y(0),'#9bbcb4');
   label('Δ',7,(first+last)/2,'center',ink,true);
   label(delta(dmin),p.left-5,y(dmin),'right');
   if(dmax!==dmin)label(delta(dmax),p.left-5,y(dmax),'right');
   stroke(d,color(active),1.45,[],y);disc(x,y(d.value(cursor)),3,color(active),'white',1);
  }
  line(x,top-4,x,bottom+extra+3,'#466962',1,[3,3]);
  const v=base.value(cursor),after=current()?.value(cursor);
  if(v!=null)disc(x,Y(v),4.3,'#fff',baseColor,1.7);
  if(after!=null)disc(x,Y(after),3.6,color(active),'#fff',1.2);
  readLine();
 }
 function drawDots(w,h){
  const vols=points.map(p=>p.volume_m3),peaks=points.map(p=>p.peak);
  const xScale=axis(Math.min(...vols),Math.max(...vols),clamp(Math.floor(w/86),3,8),false,!!proof?.storms);
  const yScale=axis(Math.min(...peaks),Math.max(...peaks),clamp(Math.floor((h-28)/31),2,5));
  const caption=proof?.storms?t('最低削峰 %','Min peak drop %'):peakWord+' '+unit;
  const plotArea=plot(w,h,yScale,caption,xScale.ticks.map(v=>tick(v,xScale)),v=>(v-xScale.lo)/(xScale.hi-xScale.lo),
   proof?.storms?t('最低减量下限 %','Min vol. bound %'):t('报告径流量 m³','Report volume m³'));
  const {X,Y,left,right,top,bottom}=plotArea;area=plotArea;
  const largest=Math.max(.01,...points.map(p=>p.area_m2)),maxR=clamp(Math.min(w/60,h/15),5.5,10);
  const order=points.map((p,i)=>{
   p.tag=null;p.x=X(p.volume_m3);p.y=Y(p.peak);p.r=Math.max(2.6,maxR*Math.sqrt(p.area_m2/largest));
   return i;
  }).sort((i,j)=>((points[i].option>=0)-(points[j].option>=0))||
      (points[i].frontier-points[j].frontier)||points[j].r-points[i].r);
  for(const i of order){
   const p=points[i],fg=p.option>=0?color(p.option):p.frontier?'#137768':'#819699';
   disc(p.x,p.y,p.r,p.option>=0?fg:p.frontier?'#fff':'#ccdadd',p.option>=0?'#fff':fg,p.frontier?1.6:1.05);
   if(p.option>=0)disc(p.x,p.y,p.r+.8,null,fg,1);
  }
  const s=points[picked];disc(s.x,s.y,s.r+3.2,null,ink,1.35);
  if(s.option>=0)disc(s.x,s.y,s.r,color(s.option),'white',1.4);
  // Offset only text callouts, never the measured point positions.
  const taken=[];
  for(const i of order.filter(i=>points[i].option>=0).sort((i,j)=>points[i].option-points[j].option)){
   const p=points[i],c=color(p.option);
   let box=null,best=Infinity;
   for(const d of [15,30,45])for(const sx of [1,-1])for(const sy of [-1,1]){
    const x=p.x+sx*(p.r+d),y=p.y+sy*(p.r+d*.55);
    if(x<left+10||x>right-10||y<top||y>bottom-6||taken.some(b=>Math.abs(x-b.x)<24&&Math.abs(y-b.y)<16))continue;
    const score=d+points.filter(q=>Math.abs(q.x-x)<q.r+10&&Math.abs(q.y-y)<q.r+7).length*50;
    if(score<best){best=score;box={x,y}}
   }
   if(box){
    const {x,y}=box;taken.push(box);p.tag=box;
    line(p.x,p.y,x,y,c,1);
    ctx.fillStyle='rgba(255,255,255,.95)';ctx.fillRect(x-9,y-7,18,14);
    label(idLabel(p.option),x,y,'center',c,true);
   }
  }
  readDot();
 }
 function draw(){
  if(dead||!base)return;
  el.classList.toggle('cc54-tight',el.clientHeight<230);
  const w=canvas.clientWidth,h=canvas.clientHeight,ratio=window.devicePixelRatio||1;
  if(w<10||h<10)return;
  const pw=Math.round(w*ratio),ph=Math.round(h*ratio);
  if(canvas.width!==pw)canvas.width=pw;if(canvas.height!==ph)canvas.height=ph;
  ctx.setTransform(pw/w,0,0,ph/h,0,0);ctx.clearRect(0,0,w,h);
  ctx.font='11'+font;ctx.lineCap='butt';
  area=null;main.replaceChildren();
  const trend=mode==='runoff',empty=trend?!n||!curve.some(s=>s.count):!points.length;
  blank.hidden=!empty;
  q('read').hidden=empty;
  if(empty){
   blank.textContent=trend?t('暂无已存径流过程','No saved runoff series'):t('暂无已评分的试算方案','No scored trials');
   return;
  }
  if(trend)drawLine(w,h);else drawDots(w,h);
 }
 function move(k){
  if(mode==='runoff')cursor=clamp(k,0,Math.max(0,n-1));
  else if(points.length)picked=clamp(k,0,points.length-1);
  schedule();
 }
 function commit(){
  if(!n)return;
  const s=input.value.trim();
  if(/^\d+$/.test(s)&&+s>=1&&+s<=n)move(+s-1);
  input.value=cursor+1;
 }
 input.addEventListener('blur',commit);
 input.addEventListener('keydown',ev=>{
  ev.stopPropagation();
  if(ev.key==='Enter'){ev.preventDefault();commit();canvas.focus({preventScroll:true})}
  else if(ev.key==='Escape'){input.value=cursor+1;canvas.focus({preventScroll:true})}
  else if(ev.key==='ArrowUp'||ev.key==='ArrowDown'){
   ev.preventDefault();move(cursor+(ev.key==='ArrowUp'?1:-1));input.value=cursor+1;
  }
 });
 canvas.onkeydown=ev=>{
  const value=mode==='runoff'?cursor:picked;
  const jump={ArrowLeft:-1,ArrowRight:1,ArrowDown:-1,ArrowUp:1,PageUp:-10,PageDown:10}[ev.key];
  if(jump)move(value+jump);
  else if(ev.key==='Home'||ev.key==='End')move(ev.key==='Home'?0:Infinity);
  else if(mode==='pareto'&&ev.key==='Enter'&&points[picked])choose(points[picked].option);
  else return;
  ev.preventDefault();ev.stopPropagation();
 };
 function mouse(e,click=false){
  if(!area)return;
  const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
  if(mode==='runoff'){
   if(document.activeElement===input)return;
   const step=Math.round((x-area.left)/area.span*(n-1));if(cursor!==step)move(step);
  }else{
   let match=-1,best=Infinity;
   points.forEach((p,i)=>{
    const d=Math.hypot(x-p.x,y-p.y);
    if(d<=p.r+6&&(d<best||d===best&&p.option>=0)){match=i;best=d}
   });
   const tag=points.findIndex(p=>p.tag&&Math.abs(p.tag.x-x)<=10&&Math.abs(p.tag.y-y)<=8);
   if(tag>=0)match=tag;
   canvas.style.cursor=match<0?'default':points[match].option>=0?'pointer':'crosshair';
   if(match>=0){
    if(match!==picked)move(match);
    if(click)choose(points[match].option);
   }
  }
 }
 canvas.onpointermove=e=>mouse(e);
 canvas.onpointerdown=e=>{canvas.focus({preventScroll:true});mouse(e);if(mode==='runoff')canvas.setPointerCapture(e.pointerId)};
 canvas.onclick=e=>mouse(e,true);
 el.onclick=ev=>{
  const b=ev.target.closest('button');if(!b||!el.contains(b)||b.disabled)return;
  if(b.dataset.option!==undefined){choose(+b.dataset.option);return}
  const k=b.dataset.action;
  if(k==='runoff'||k==='pareto'){
   mode=k;area=null;canvas.style.cursor='crosshair';heads();schedule();
  }else if(k==='prev'||k==='next')move(cursor+(k==='prev'?-1:1));
  else if(k==='base')move(atPeak(-1));
  else if(k==='peak'&&current())move(atPeak(active));
  else if(k==='back'||k==='forward')move(picked+(k==='back'?-1:1));
 };
 const observer=new ResizeObserver(schedule);
 observer.observe(el);observer.observe(canvas);
 update(null);
 return {update,dispose(){
  dead=true;observer.disconnect();if(request)cancelAnimationFrame(request);el.remove();
  proof=null;opts=[];points=[];curve=[];base=null;
 }};
};
})();
