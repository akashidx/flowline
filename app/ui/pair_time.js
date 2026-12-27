/* The same model clock drives both graphs, map, CSV row and Blender report.
   UTC arithmetic only avoids introducing OS time zones into SWMM model time. */
window.PairTime=function(el,{v,rows,t,n,text,sign,unit,choose,onTime,state}){
 const q=s=>el.querySelector(s),all=s=>Array.from(el.querySelectorAll(s));
 const system=v.system,N=v.n;
 const iso=i=>new Date(Date.parse(v.start+'Z')+1000*v.step*i).toISOString().slice(0,19).replace('T',' ');
 const time=i=>iso(i).slice(11,v.step%60||+iso(0).slice(-2)?19:16);
 const stamp=i=>iso(i).slice(0,10)+'　'+time(i);
 const short=i=>(iso(N-1).slice(0,10)===iso(0).slice(0,10)?'':iso(i).slice(0,10)+' ')+time(i);
 const peak=a=>a.reduce((best,x,i)=>x>a[best]?i:best,0);
 const readable=x=>x!==0&&(Math.abs(x)<.01||Math.abs(x)>=1e6)?x.toExponential(2):n(x);
 const controls=(k,s,tit)=>`<button type="button" data-time="${k}" title="${tit}" aria-label="${tit}">${s}</button>`;
 const bands=['#15655f','#61aba0','#abd2bd','#e0e6db','#e6c092','#d37d4f','#9e3825'];
 const levels=['#e0e6db','#c1d9c0','#98cab6','#5db1a5','#308e85','#216968','#123c48'];
 let id=0,local,at=state.index??peak(system[1]),mode=state.mode??2,timer=null;
 let absolute=0,span=0;
 const series=rows.map(r=>v.zones[r.id]);
 for(const [a,b] of series)for(let i=0;i<N;i++){
    absolute=Math.max(absolute,a[i],b[i]);span=Math.max(span,Math.abs(a[i]-b[i]));
 }
 const rate=idx=>mode===2?series[idx][1][at]-series[idx][0][at]:series[idx][mode][at];
 const mini=(kind,title)=>`<section class="pt-plot" data-kind="${kind}">
    <div class="pt-caption"><strong>${title}</strong><small>${unit}</small>
        <div class="pt-values"><b></b><b></b><em></em></div></div>
    <div class="pt-graph"><svg viewBox="0 0 850 100" preserveAspectRatio="none" aria-hidden="true"></svg><small></small><i></i></div></section>`;
 const option=(k,s)=>`<button type="button" data-rate="${k}">${s}</button>`;
 const jump=(r)=>['A','B'].map((c,j)=>`<button type="button" data-peak="${r*2+j}">${c} <b></b></button>`).join('');
 el.innerHTML=`<div class="pt-board">
   <div class="pt-plan"><svg role="group" aria-label="${t('逐区径流','Catchment runoff')}"></svg>
     <div class="pt-ramp"></div></div>
   <div class="pt-console">
     <div class="pt-now"><span></span><strong></strong></div>
     <div class="pt-palette"><span>${t('径流','Runoff')} · ${unit}</span>${option(0,'A')}${option(1,'B')}${option(2,'B − A')}</div>
     <div class="pt-peaks"><strong>${t('系统峰时','System peak')}</strong>${jump(0)}
       <strong></strong>${jump(1)}</div>
   </div>
 </div>
 <div class="pt-plots">${mini('sys',t('系统径流','System runoff'))}${mini('sub','')}
   <div class="pt-extent"><span>${short(0)}</span>${N>=3&&N%2===1?`<span class="pt-mark ${short(0).length>9?'wide':''}">${short((N-1)/2)}</span>`:''}<span>${N>1?short(N-1):''}</span></div></div>
 <div class="pt-slider">${controls('play','▶',t('播放','Play'))}${controls('prev','‹',t('上一步','Previous report'))}
  <input type="range" min="0" max="${N-1}" step="1" aria-label="${t('报告时刻','Report time')}">${controls('next','›',t('下一步','Next report'))}
  <b></b></div>`;
 function createMap(){
   if(!v.plan){
      q('.pt-plan').textContent=t('未保存完整边界，请从列表选择分区。','Boundaries unavailable. Choose a zone in the list.');
      q('.pt-palette').hidden=true;return;
   }
   const src=rows.map(r=>v.plan[r.id]),pts=src.flat();
   let xmax=0,ymax=0;for(const [x,y] of pts){xmax=Math.max(xmax,x);ymax=Math.max(ymax,y)}
   const scale=600/Math.max(xmax,ymax,1e-12),svg=q('.pt-plan svg');
   svg.setAttribute('viewBox',`-12 -12 ${xmax*scale+24} ${ymax*scale+24}`);
   const polygons=[],labels=[];
   src.forEach((poly,i)=>{
     const pt=poly.map(([x,y])=>[x*scale,(ymax-y)*scale]);
     const label=text(rows[i].id);
     polygons.push(`<polygon data-zone="${i}" role="button" tabindex="0" aria-label="${label}" points="${pt.map(p=>p.join(',')).join(' ')}"><title></title></polygon>`);
     if(rows[i].id.length>12)return;
     let x=0,y=0;
     for(const p of pt){x+=p[0];y+=p[1]}
     x/=pt.length;y/=pt.length;
     let inside=false,dist=Infinity;
     for(let j=0;j<pt.length;j++){
       const [a,b]=pt[j],[c,d]=pt[(j+1)%pt.length],u=c-a,w=d-b;
       if((b>y)!==(d>y)&&x<a+u*(y-b)/w)inside=!inside;
       const f=Math.min(1,Math.max(0,((x-a)*u+(y-b)*w)/(u*u+w*w||1)));
       dist=Math.min(dist,Math.hypot(x-a-f*u,y-b-f*w));
     }
     if(inside&&dist>Math.max(20,rows[i].id.length*9))labels.push(`<text data-label="${i}" x="${x}" y="${y}">${label}</text>`);
   });
   svg.innerHTML=polygons.join('')+labels.join('');
   svg.onclick=e=>{if(e.target.closest('polygon'))choose(+e.target.closest('polygon').dataset.zone)};
   svg.onkeydown=e=>{if(['Enter',' '].includes(e.key)&&e.target.matches('polygon')){e.preventDefault();choose(+e.target.dataset.zone)}};
 }
 createMap();
 const shapes=all('[data-zone]'),labels=all('[data-label]');
 const paths=all('.pt-plot'),knob=q('input'),play=q('[data-time=play]');
 function legend(){
   if(!shapes.length)return;
   const ramp=mode===2?bands:levels,mx=mode===2?span:absolute;
   q('.pt-ramp').innerHTML=`<span>${mode===2?readable(-mx):0}</span><span>${ramp.map(c=>`<i style="background:${mx?c:ramp[mode===2?3:0]}"></i>`).join('')}</span><span>${readable(mx)}</span>`;
   all('[data-rate]').forEach(b=>b.setAttribute('aria-pressed',mode===+b.dataset.rate));
 }
 function map(){
   if(!shapes.length)return;
   const fills=shapes.map((s,i)=>{
      const r=rate(i),j=mode===2?3+(r===0?0:Math.sign(r)*Math.ceil(3*Math.abs(r)/(span||1))):Math.max(0,Math.ceil(6*r/(absolute||1)));
      s.setAttribute('fill',(mode===2?bands:levels)[j]);
      s.setAttribute('aria-pressed',i===id);
      const val=mode===2?sign(r):readable(r);
      s.querySelector('title').textContent=rows[i].id+' · '+['A','B','B − A'][mode]+'  '+val+' '+unit;
      return (mode===2?(j===0||j===6):j>=4)?'#fff':'#123e39';
   });
   labels.forEach(s=>s.setAttribute('fill',fills[+s.dataset.label]));
 }
 const x=i=>850*(N===1?.5:i/(N-1));
 // Keep both extrema and their original order in each bin of long records.
 function sample(a){
    if(N<=1500)return a.map((_,i)=>i);
    const out=[0],size=Math.ceil(N/750);
    for(let j=1;j<N-1;j+=size){
       let lo=j,hi=j;
       for(let i=j+1;i<Math.min(j+size,N-1);i++){if(a[i]<a[lo])lo=i;if(a[i]>a[hi])hi=i}
       out.push(Math.min(lo,hi));if(lo!==hi)out.push(Math.max(lo,hi));
    }
    out.push(N-1);return out;
 }
 function draw(k,pair){
   const plot=paths[k],max=Math.max(...pair[0],...pair[1]);
   plot.y=a=>96-87*a/(max||1);
   const line=a=>sample(a).map(i=>x(i).toFixed(2)+','+plot.y(a[i]).toFixed(3)).join(' ');
   const a=line(pair[0]),b=line(pair[1]);
   plot.querySelector('svg').innerHTML=`<path d="M0,9H850M0,52.5H850M0,96H850" stroke="#d8dfd8"/>
     <polygon points="0,96 ${b} 850,96" fill="#b1dbcf" opacity="${N>1?.48:0}"/>
     <polyline class="pt-b" points="${b}"/><polyline class="pt-a" points="${a}"/>`;
   plot.querySelector('.pt-graph small').textContent=readable(max);
   const graph=plot.querySelector('.pt-graph');
   if(!graph.querySelector('.pt-dot'))graph.insertAdjacentHTML('beforeend','<div class="pt-dot"></div><div class="pt-dot"></div>');
   if(k)plot.querySelector('strong').textContent=rows[id].id+' · '+t('分区径流','Zone runoff');
   pair.forEach((arr,j)=>{
      const b=q(`[data-peak="${k*2+j}"]`),idx=peak(arr);
      b.dataset.step=idx;
      b.disabled=arr[idx]===0;
      b.querySelector('b').textContent=b.disabled?'—':time(idx);
      b.title=(k?rows[id].id:t('系统','System'))+' · '+(j?'B':'A')+'　'+stamp(idx)+'　'+readable(arr[idx])+' '+unit;
      if(b.disabled)b.title=t('全程无径流峰值','No runoff in this period');
      b.setAttribute('aria-label',b.title);
   });
 }
 function refresh(){
    q('.pt-now span').textContent=iso(at).slice(0,10);
    q('.pt-now strong').textContent=time(at);
    q('.pt-slider b').textContent=`#${at+1} / ${N}`;
    knob.value=at;knob.setAttribute('aria-valuetext',stamp(at));
    q('[data-time=prev]').disabled=at===0;
    q('[data-time=next]').disabled=at===N-1;
    all('[data-peak]').forEach(b=>b.setAttribute('aria-pressed',!b.disabled&&at===+b.dataset.step));
    paths.forEach((plot,k)=>{
       const a=(k?local:system).map(s=>s[at]),delta=a[1]-a[0];
       const [left,right]=plot.querySelectorAll('.pt-values b'),diff=plot.querySelector('em');
       left.textContent='A  '+readable(a[0]);right.textContent='B  '+readable(a[1]);
       diff.textContent='Δ  '+(Math.abs(delta)>=1e6?(delta>0?'+':'')+readable(delta):sign(delta));diff.classList.toggle('plus',delta>0);
       plot.querySelector('.pt-graph').style.setProperty('--pt-clock',x(at)/8.5+'%');
       plot.querySelectorAll('.pt-dot').forEach((p,j)=>p.style.top=plot.y(a[j])+'%');
    });
    map();onTime(at);
 }
 function stop(){
   clearInterval(timer);timer=null;play.textContent='▶';
   play.title=t('播放','Play');play.setAttribute('aria-label',play.title);
 }
 function move(i){
   stop();at=Math.min(N-1,Math.max(0,i));refresh();
 }
 function pick(i){
   id=i;local=series[id];
   const cap=q('.pt-peaks strong:last-of-type');
   cap.textContent=rows[id].id+' '+t('峰时','peak');cap.title=cap.textContent;draw(1,local);refresh();
 }
 knob.oninput=()=>move(+knob.value);
 el.onclick=e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.dataset.rate!=null){mode=+b.dataset.rate;legend();map();return}
    if(b.dataset.step!=null){move(+b.dataset.step);return}
    if(b===play){
       if(timer){stop();return}
       if(at===N-1)move(0);
       play.textContent='Ⅱ';play.title=t('暂停','Pause');play.setAttribute('aria-label',play.title);
       timer=setInterval(()=>{at++;refresh();if(at===N-1)stop()},Math.max(70,Math.min(450,18000/N)));return;
    }
    if(b.dataset.time)move(at+(b.dataset.time==='prev'?-1:1));
 };
 for(const graph of all('.pt-graph')){
   function setPos(e){
     const r=graph.getBoundingClientRect();
     move(Math.round((e.clientX-r.left)*(N-1)/r.width));
   }
   graph.onpointerdown=e=>{if(e.button===0){graph.setPointerCapture(e.pointerId);setPos(e)}};
   graph.onpointermove=e=>{if(graph.hasPointerCapture(e.pointerId))setPos(e)};
 }
 play.disabled=knob.disabled=N<2;legend();draw(0,system);
 return {pick,stop,state:()=>({index:at,mode,clock:iso(at)})};
};
