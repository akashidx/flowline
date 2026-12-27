/* Offline, projection-preserving concept plan. Coordinates and clearances in metres. */
window.ConceptMap=function(root,lang,onselect,onavoid,onend){
 'use strict';
 const t=(a,b)=>lang==='en'?b:a, clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
 const num=(x,n=2)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:n,minimumFractionDigits:n});
 const m=v=>v<.01&&v>0?'<0.01 m':num(v)+' m';
 const icons={
   plus:'M5 12h14M12 5v14',minus:'M5 12h14',
   fit:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5M8 9h8v6H8z',
   focus:'M19 12a7 7 0 1 1-14 0 7 7 0 1 1 14 0M12 2v4m0 12v4M2 12h4m12 0h4M12 10v4m-2-2h4',
   setback:'M3 5v14M21 5v14M6 12h12m-3-3 3 3-3 3M9 9l-3 3 3 3',
   draw:'M4 16V9m2-3 9-2m4 2 1 11m-2 2H7M2 5h4v4H2zM15 2h4v4h-4zM18 17h4v4h-4zM2 16h5v5H2z',
   undo:'M3 11h11a6 6 0 0 1 6 6v1M9 5l-6 6 6 6',cancel:'M6 6l12 12m0-12L6 18',done:'M4 12l5 5L20 6'
 };
 const btn=(id,label,word='',style='')=>'<button type="button" data-cm="'+id+'" aria-label="'+label+
   '" title="'+label+'" class="'+(word?'cm54-wide ':'')+style+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+
   icons[id]+'"/></svg>'+word+'</button>';
 const dom=document.createElement('div');
 dom.className='cm54';dom.lang=lang==='en'?'en':'zh-CN';
 dom.innerHTML='<div class="cm54-plot"><canvas tabindex="0" aria-label="'+
  t('候选范围图，滚轮缩放，拖动平移，双击分区聚焦','Concept map. Scroll to zoom, drag to pan, double-click a zone to focus.')+'"></canvas>'+
  '<div class="cm54-box cm54-tools">'+btn('plus',t('放大 (+)','Zoom in (+)'))+btn('minus',t('缩小 (−)','Zoom out (−)'))+
  btn('fit',t('全部范围 (Home)','Fit all (Home)'))+'<i></i>'+btn('focus',t('定位选区','Focus zone'))+
  btn('setback',t('显示退界带和最小净距','Show setback and minimum clearance'))+'</div>'+
  '<div class="cm54-area"><div class="cm54-box cm54-edit">'+btn('draw',t('逐点绘制禁改区','Draw an exclusion'),t('画禁改区','Draw exclusion'))+
  btn('undo',t('撤回上个禁改区','Undo last exclusion'))+btn('done',t('完成多边形 (Enter)','Finish polygon (Enter)'),t('完成','Finish'),'cm54-go')+
  btn('cancel',t('放弃绘制 (Esc)','Cancel drawing (Esc)'))+'</div><div class="cm54-info"></div></div>'+
  '<div class="cm54-tip" hidden></div><div class="cm54-note" role="status" hidden></div>'+
  '<div class="cm54-empty"><b>'+t('没有可用的分区边界','No mapped catchments')+'</b>'+
  t('检查地图单位与分区多边形。','Check map units and catchment polygons.')+'</div></div>'+
  '<div class="cm54-bottom"></div>';
 root.appendChild(dom);
 const get=s=>dom.querySelector(s),tool=id=>get('[data-cm="'+id+'"]');
 const canvas=get('canvas'),g=canvas.getContext('2d'),tip=get('.cm54-tip'),note=get('.cm54-note');
 const controller=new AbortController(),listen=(el,k,f,opt={})=>el.addEventListener(k,f,{...opt,signal:controller.signal});
 const font='"Segoe UI","Microsoft YaHei UI","Microsoft YaHei",sans-serif';
 const point=p=>Array.isArray(p)&&p.length>=2&&Number.isFinite(p[0])&&Number.isFinite(p[1]);
 const valid=ring=>Array.isArray(ring)&&ring.length>=3&&ring.every(point);
 const area=ring=>{
   let a=0;const x=ring[0][0],y=ring[0][1];
   for(let i=1;i<ring.length-1;i++)a+=(ring[i][0]-x)*(ring[i+1][1]-y)-(ring[i][1]-y)*(ring[i+1][0]-x);
   return Math.abs(a)/2;
 };
 function box(ring){
   let a=Infinity,b=a,c=-a,d=-a;
   for(const [x,y] of ring){a=Math.min(a,x);b=Math.min(b,y);c=Math.max(c,x);d=Math.max(d,y)}
   return [a,b,c,d];
 }
 const rect=(x,y,w,h)=>[x,y,x+w,y+h];
 const overlaps=(a,b)=>a[0]<b[2]&&b[0]<a[2]&&a[1]<b[3]&&b[1]<a[3];
 const within=(p,b)=>p[0]>=b[0]&&p[0]<=b[2]&&p[1]>=b[1]&&p[1]<=b[3];
 const mid=b=>[(b[0]+b[2])/2,(b[1]+b[3])/2];
 const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
 function inside([x,y],ring){
   let yes=false;
   for(let i=0,j=ring.length-1;i<ring.length;j=i++){
     const [a,b]=ring[i],[c,d]=ring[j];
     if((b>y)!==(d>y)&&x<a+(c-a)*(y-b)/(d-b))yes=!yes;
   }
   return yes;
 }
 const projected=(p,a,b)=>{
   const x=b[0]-a[0],y=b[1]-a[1],u=clamp(((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y||1),0,1);
   return [a[0]+u*x,a[1]+u*y];
 };
 const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 function touches(a,b,c,d){
   return Math.max(a[0],b[0])>=Math.min(c[0],d[0])&&Math.max(c[0],d[0])>=Math.min(a[0],b[0])
    &&Math.max(a[1],b[1])>=Math.min(c[1],d[1])&&Math.max(c[1],d[1])>=Math.min(a[1],b[1])
    &&cross(a,b,c)*cross(a,b,d)<=0&&cross(c,d,a)*cross(c,d,b)<=0;
 }
 function anchors(r,b){
   const candidates=[];
   // Label centres on the widest interior chords. Centroids may lie in a concavity.
   for(const f of [.50,.68,.32,.79,.21,.135,.865]){
     const y=b[1]+(b[3]-b[1])*f,xs=[];
     for(let i=0,j=r.length-1;i<r.length;j=i++){
       const [x0,y0]=r[j],[x1,y1]=r[i];
       if((y0>y)!==(y1>y))xs.push(x0+(x1-x0)*(y-y0)/(y1-y0));
     }
     xs.sort((a,b)=>a-b);
     let span=0,a;
     for(let i=1;i<xs.length;i+=2){
       let w=xs[i]-xs[i-1];
       if(w>span){span=w;a=[xs[i]-w/2,y,w]}
     }
     if(a)candidates.push(a);
   }
   return candidates;
 }
 function pathData(id,r){
   const b=box(r);
   return {id,r,b,size:area(r),labels:anchors(r,b)};
 }
 let byMethod=false,zones=[],byId=new Map(),layout=null,rows=new Map(),parts=[],avoid=[],locked=new Set();
 let active='',hover='',mode='edit',setback=0,showDistance=true,measure=null,bounds=[],scale=1;
 let center=[0,0],zoom=1,w=0,h=0,dpr=1,base=1,drawId=0,dead=false;
 let draft=null,ghost=null,drag=null,space=false,targets=[],timer=0,prior=null;
 const okEdit=()=>mode==='edit'&&typeof onavoid==='function'&&zones.length>0;
 const screen=([a,b])=>[w/2-10+(a-center[0])*scale,h/2+3-(b-center[1])*scale];
 const world=([x,y])=>[center[0]+(x-w/2+10)/scale,center[1]-(y-h/2-3)/scale];
 const mouse=e=>{let b=canvas.getBoundingClientRect();return [(e.clientX-b.left)*w/b.width,(e.clientY-b.top)*h/b.height]};
 const extent=b=>[...screen([b[0],b[3]]),...screen([b[2],b[1]])];
 const request=()=>{if(!drawId&&!dead)drawId=requestAnimationFrame(paint)};
 function message(text,error=false){
   clearTimeout(timer);
   const draftText=draft&&draft.length>=3?num(area(draft),1)+' m² · '+t('点首点或按 Enter 完成','First point or Enter to finish'):t('逐点绘制，Esc 取消','Click to draw, Esc to cancel');
   note.textContent=text||(draft?draftText:'');
   note.classList.toggle('cm54-bad',error);note.hidden=!note.textContent;
   if(text)timer=setTimeout(()=>{if(!dead)message('')},2600);
 }
 function recompute(){
   if(!zones.length)return;
   base=Math.max(1e-12,Math.min(Math.max(w-92,1)/(bounds[2]-bounds[0]),Math.max(h-63,1)/(bounds[3]-bounds[1])));
   scale=base*zoom;
 }
 function resize(){
   if(dead)return;
   const W=canvas.clientWidth,H=canvas.clientHeight,D=Math.max(1,Math.min(3,window.devicePixelRatio||1));
   if(!W||!H||w===W&&h===H&&dpr===D)return;
   w=W;h=H;dpr=D;canvas.width=Math.round(w*D);canvas.height=Math.round(h*D);
   tip.hidden=true;recompute();request();
 }
 function fit(){
   if(dead)return;
   resize();zoom=1;if(zones.length)center=mid(bounds);
   hover='';tip.hidden=true;recompute();request();
 }
 function limit(){
   for(let i=0;i<2;i++){
     const span=(i?h:w)*.35/scale;
     center[i]=clamp(center[i],bounds[i]-span,bounds[i+2]+span);
   }
 }
 function magnify(k,anchor){
   if(!zones.length)return;
   const pt=anchor||[w/2-10,h/2+3],prev=world(pt);
   zoom=clamp(zoom*k,.65,128);recompute();
   const next=world(pt);
   center=[center[0]+prev[0]-next[0],center[1]+prev[1]-next[1]];
   limit();tip.hidden=true;request();
 }
 function focus(id){
   let z=byId.get(id);if(!z)return;
   const [x,y,u,v]=z.b;
   center=mid(z.b);zoom=clamp(Math.min((w-135)/(u-x),(h-89)/(v-y))/base,1,128);
   tip.hidden=true;hover='';recompute();request();
 }
 function pick(p){
   for(const [id,b] of targets)if(within(p,b))return id;
   const q=world(p);
   for(const z of zones)if(within(q,z.b)&&inside(q,z.r))return z.id;
   return '';
 }
 function dimension(){
   measure=null;
   if(!layout||!byId.has(active))return;
   let chosen=null;
   for(const p of parts)if(p.id===active&&Number.isFinite(p.clearance_m)&&
       (!chosen||p.clearance_m<chosen.clearance_m))chosen=p;
   if(!chosen)return;
   const [x,y,u,v]=chosen.b,dist=chosen.clearance_m,pad=dist+1e-5,range=[x-pad,y-pad,u+pad,v+pad];
   // Locate the same nearest edge pair used by the solver. Never invent a
   // dimension when the layout's reported clearance cannot be reproduced.
   const rings=[byId.get(active).r,...avoid];
   for(const z of zones)if(z.id!==active&&overlaps(range,z.b))rings.push(z.r);
   for(const p of parts){if(p===chosen)break;if(overlaps(range,p.b))rings.push(p.xy)}
   const test=(a,b)=>{if(Math.abs(distance(a,b)-dist)<Math.max(1e-5,dist*1e-7))measure=[a,b,dist]};
   for(const r of rings)for(let i=0,j=r.length-1;i<r.length;j=i++){
     const a=r[j],b=r[i];
     for(let k=0,l=chosen.xy.length-1;k<chosen.xy.length;l=k++){
       const c=chosen.xy[k],d=chosen.xy[l];
       test(c,projected(c,a,b));if(measure)return;
       test(projected(a,c,d),a);if(measure)return;
     }
   }
 }
 function locateDimension(){
   if(!measure)return;
   showDistance=true;
   const [a,b,dist]=measure;
   center=mid(box([a,b]));
   zoom=clamp(Math.min(w*.34,h*.40)/Math.max(.00001,dist)/base,1,128);
   hover='';recompute();controls();
 }
 function controls(){
   const all=zones.length,editing=okEdit(),r=rows.get(active);
   get('.cm54-empty').hidden=!!all;
   get('.cm54-tools').hidden=!all;
   get('.cm54-edit').hidden=!editing;
   for(const k of ['done','cancel'])tool(k).hidden=!draft;
   tool('draw').hidden=!!draft;
   tool('undo').disabled=draft?!draft.length:!avoid.length;
   tool('undo').title=draft?t('撤回上一点','Undo vertex'):t('撤回上个禁改区','Undo last exclusion');
   tool('undo').setAttribute('aria-label',tool('undo').title);
   tool('done').disabled=!draft||draft.length<3;
   tool('setback').disabled=!setback&&!parts.length;
   tool('setback').setAttribute('aria-pressed',String(!tool('setback').disabled&&showDistance));
   tool('focus').disabled=!byId.has(active)||!!draft;
   const info=get('.cm54-info');
   info.replaceChildren();
   function append(s,k='span'){const el=document.createElement(k);el.textContent=s;el.title=s;info.appendChild(el)}
   if(all&&!draft){
     if(locked.size&&zones.every(z=>locked.has(z.id)))append(t('所有分区已保护','All zones protected'),'b');
     else if(mode==='result'&&!parts.length)append(t('本方案无可用范围','No mapped proposals'),'b');
     else if(mode==='result'&&byId.has(active)){
       append(active,'b');
       if(r&&r.parts?.length){
         append(num(r.placed_m2)+' m²');
         const dist=Math.min(...r.parts.map(p=>p.clearance_m));
         if(Number.isFinite(dist)){
           const value=t('净距 ','Clearance ')+m(dist);
           if(!measure)append(value);
           else{
             const b=document.createElement('button');
             b.className='cm54-dimension';b.dataset.cm='dimension';b.type='button';
             b.title=t('放大至最小净距','Zoom to minimum clearance');
             b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 15l6 6M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M7 10h6M10 7v6"/></svg>';
             b.append(document.createTextNode(value));info.appendChild(b);
           }
         }
       }else append(locked.has(active)?t('已保护','Protected'):t('本区未布置','No proposal here'));
     }else if(mode==='result'&&layout)append(t('候选面积 ','Candidate area ')+num(layout.placed_m2)+' m²');
   }
   info.hidden=!info.childElementCount;
   const chips=[['',t('汇水区','Catchment')]];
   if(locked.size)chips.push(['lock',t('保护区','Protected')]);
   if(avoid.length||draft)chips.push(['ban',t('禁改区','Excluded')]);
   if(byMethod){
     if(parts.some(p=>p.kind==='deseal'))chips.push(['zone',t('去硬化','Depaving')]);
     if(parts.some(p=>p.kind==='rg'))chips.push(['rg',t('雨水花园','Rain garden')]);
   }
   else if(parts.length)chips.push(['zone',t('概念范围','Concept area')]);
   const legend=get('.cm54-bottom');
   legend.innerHTML=chips.map(([c,s])=>'<span><i class="cm54-'+c+'"></i>'+s+'</span>').join('')+
     (setback?'<span>'+t('退界 ','Setback ')+m(setback)+'</span>':'')+
     '<em>'+(mode==='result'?t('概念选址，需现场复核','Concept only. Verify on site.'):t('拖动平移 · 滚轮缩放','Drag to pan · Scroll to zoom'))+'</em>';
   canvas.style.cursor=draft?'crosshair':'grab';
   tip.hidden=true;request();
 }
 function update(data){
   if(dead)return;
   const entries=Object.entries(data.rings||{}).filter(([id,r])=>id&&valid(r)&&area(r)>1e-9);
   const changed=zones.length!==entries.length||entries.some(([id,r],i)=>{
     const old=zones[i];
     return !old||old.id!==id||r.length!==old.r.length||r.some((p,j)=>p[0]!==old.r[j][0]||p[1]!==old.r[j][1]);
   });
   if(changed){
     zones=entries.map(([id,r])=>pathData(id,r.map(p=>[...p])));
     byId=new Map(zones.map(z=>[z.id,z]));
     bounds=box(zones.flatMap(z=>[z.b.slice(0,2),z.b.slice(2)]));
   }
   locked=new Set((data.protected||[]).map(String));
   const oldId=active;
   active=String(data.active??'');layout=data.layout||null;
   byMethod=!!data.byMethod||new Set((layout?.rows||[]).map(r=>r.kind)).size>1;
   mode=data.mode==='result'?'result':'edit';
   const requested=Number(layout?.setback_m??data.setback_m);
   setback=Number.isFinite(requested)?Math.max(0,requested):0;
   avoid=(data.avoid||[]).filter(valid).map(r=>r.map(p=>[...p]));
   rows=new Map((layout?.rows||[]).map(row=>[String(row.id),row]));
   parts=[];
   for(const [id,r] of rows)if(byId.has(id))for(const p of r.parts||[]){
     if(valid(p.xy))parts.push({...p,id,kind:r.kind,b:box(p.xy)});
   }
   if(changed||!okEdit()){draft=null;drag=null;ghost=null;message('')}
   hover='';dimension();controls();if(changed)fit();else resize();
   if(!changed&&oldId!==active&&byId.has(active)&&zoom>1){
     const b=byId.get(active).b;
     if(!overlaps(extent(b),[22,26,w-56,h-26]))center=mid(b);
   }
 }
 function paint(){
   drawId=0;if(dead||!w||!h)return;
   g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,h);
   g.lineJoin='round';g.lineCap='round';g.textAlign='center';g.textBaseline='middle';
   const text=(v,x,y,size,color,weight=600)=>{
     g.font=weight+' '+size+'px '+font;g.fillStyle=color;g.fillText(v,x,y);
   };
   const shape=(pts,fill,stroke,n=1,closed=true)=>{
     g.beginPath();for(const [x,y] of pts)g.lineTo(x,y);if(closed)g.closePath();
     if(fill){g.fillStyle=fill;g.fill()}
     if(stroke){g.strokeStyle=stroke;g.lineWidth=n;g.stroke()}
   };
   const line=(p,c,w=1)=>shape(p,null,c,w,false);
   const chip=(x,y,width,height,color,edge)=>{
     g.beginPath();g.roundRect(x,y,width,height,4);g.fillStyle=color;g.fill();
     if(edge){g.strokeStyle=edge;g.lineWidth=1;g.stroke()}
   };
   const dot=(x,y,r,c)=>{g.fillStyle=c;g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill()};
   const nice=n=>{
     const t=Math.pow(10,Math.floor(Math.log10(n)));
     return [5,2,1].find(v=>v*t<=n)*t||t;
   };
   if(!zones.length)return;
   tool('plus').disabled=zoom>=128;tool('minus').disabled=zoom<=.65;
   // A graphic scale and a world-registered dot grid, independent of DPI.
   const unit=nice(Math.min(102,w*.20)/scale),span=unit*scale,step=span/2;
   const [sx,sy]=screen([0,0]);
   g.fillStyle='#d2e1d9';
   for(let x=sx%step;x<w;x+=step)for(let y=sy%step;y<h;y+=step)g.fillRect(Math.floor(x),Math.floor(y),1.5,1.5);
   const view=[0,0,w,h],seen=[];
   function hatched(path,b,color,angle){
     g.save();shape(path,null,null);g.clip();
     const y0=Math.max(-2,b[1]),y1=Math.min(h+2,b[3]);
     const x0=Math.max(-2,b[0])-(y1-y0),x1=Math.min(w+2,b[2])+(y1-y0);
     g.beginPath();
     for(let x=x0;x<=x1;x+=7){g.moveTo(x,y0);g.lineTo(x+angle*(y1-y0),y1)}
     g.strokeStyle=color;g.lineWidth=1;g.stroke();g.restore();
   }
   for(const z of zones){
     let b=extent(z.b);if(!overlaps(b,view))continue;
     const protectedZone=locked.has(z.id),selected=z.id===active;
     const p=z.r.map(screen);
     seen.push({z,p,b});
     shape(p,protectedZone?'#ecf0ee':selected?'#cfe9dc':rows.has(z.id)?'#d7eae1':'#e3efe8','#95b4a8',1.05);
     if(protectedZone)hatched(p,b,'#aab8b4',-1);
     else if(showDistance&&setback*scale>=.8){
       g.save();shape(p,null,null);g.clip();
       shape(p,null,'#43857533',2*setback*scale);
       for(const ring of avoid)shape(ring.map(screen),null,'#c877513a',2*setback*scale);
       g.restore();
     }
   }
   const obstacle=[];
   for(const r of avoid){
     const p=r.map(screen),b=box(p);if(!overlaps(b,view))continue;
     shape(p,'#f7e3d8ee','#a65b46',1.3);hatched(p,b,'#bb6c51',1);
   }
   for(const {z,p} of seen){
     if(z.id===active||z.id===hover){
       shape(p,null,'#ffffffdb',4);shape(p,null,z.id===active?'#057367':'#22948a',z.id===active?2.4:1.8);
     }
   }
   for(const part of parts){
     const b=extent(part.b);if(!overlaps(b,view))continue;
     const p=part.xy.map(screen),sel=active===part.id;
     shape(p,null,'#fffdf6',sel?4:3);
     if(byMethod&&part.kind==='rg')shape(p,sel?'#047267':'#18a090','#01483f',sel?1.7:1.1);
     else shape(p,sel?'#e36930':'#f18a51',sel?'#ad461c':'#bd5b2b',sel?1.7:1.1);
     obstacle.push(b);
   }
   const toolbar=get('.cm54-area');
   const canvasRect=canvas.getBoundingClientRect();
   const scaleText=(unit>=1000?Number((unit/1000).toPrecision(4))+' km':Number(unit.toPrecision(4))+' m');
   const exclude=[[w-52,2,w,177],[4,h-42,span+46,h],[w-(h<230?96:52),h-53,w,h]];
   for(const el of toolbar.children)if(!el.hidden){
     const r=el.getBoundingClientRect();
     exclude.push([0,0,r.right-canvasRect.left+5,r.bottom-canvasRect.top+3]);
   }
   const covered=b=>exclude.some(other=>overlaps(other,b));
   if(showDistance&&measure&&!draft){
     const [a,b,v]=measure,A=screen(a),B=screen(b),len=distance(A,B);
     if(len>12&&within(A,view)&&within(B,view)){
       const dx=(B[0]-A[0])/len,dy=(B[1]-A[1])/len;
       const bar=(color,width)=>{
         line([A,B],color,width);
         for(const [x,y] of [A,B])line([[x-dy*4,y+dx*4],[x+dy*4,y-dx*4]],color,width);
       };
       bar('#fffefa',3.8);bar('#713d2e',1.3);
       const tag=m(v);g.font='600 11px '+font;
       const tw=g.measureText(tag).width+12;
       for(const sign of [1,-1]){
         const offset=13+Math.abs(dy)*tw*.55;
         const x=(A[0]+B[0])/2+dy*offset*sign,y=(A[1]+B[1])/2-dx*offset*sign;
         const r=rect(x-tw/2,y-10,tw,20);
         if(covered(r)||obstacle.some(b=>overlaps(r,b))||x<tw/2+2||x>w-tw/2-2||y<13||y>h-13)continue;
         chip(r[0],r[1],tw,20,'#fffaf5f7','#dfc7b8');text(tag,x,y,11,'#793e27');exclude.push(r);break;
       }
     }
   }
   targets=[];
   seen.sort((a,b)=>(b.z.id===active)-(a.z.id===active)||(b.z.id===hover)-(a.z.id===hover)||b.z.size-a.z.size);
   for(const {z,b} of seen){
     const select=z.id===active,over=z.id===hover;
     if((b[2]-b[0]<25||b[3]-b[1]<18)&&!select&&!over)continue;
     const size=select?13.5:h<285?11.5:13;
     g.font='600 '+size+'px '+font;
     let name=z.id;
     const max=select||over?116:Math.max(35,Math.min(100,b[2]-b[0]-6));
     if(g.measureText(name).width>max){
       let num=Math.min(8,Math.floor(name.length/2));
       do{name=z.id.slice(0,num)+'…'+z.id.slice(-num)}while(--num>0&&g.measureText(name).width>max);
     }
     const width=g.measureText(name).width+10;
     let candidate;
     for(const allow of [false,true]){
       for(const p of z.labels){
         const [x,y]=screen(p),r=rect(x-width/2,y-10,width,20);
         if(x<width/2||x+width/2>w||y<10||y>h-10||covered(r))continue;
         if(obstacle.some(b=>overlaps(r,b))||(!allow&&!select&&p[2]*scale<width))continue;
         if(allow&&!select&&!over&&p[2]*scale<width*.9)continue;
         candidate={x,y,r,allow};break;
       }
       if(candidate)break;
     }
     // Keep the area readable even in a shallow window. If an active label
     // cannot fit, tether it beyond the parcel without covering the footprint.
     if(!candidate&&select&&z.labels.length){
       const c=screen(z.labels[0]);
       for(const dir of [-1,1]){
         const x=dir===1?b[2]+width/2+12:b[0]-width/2-12,y=c[1],r=rect(x-width/2,y-10,width,20);
         if(x<width/2+2||x+width/2>w-2||y<11||y>h-11||covered(r)||obstacle.some(v=>overlaps(r,v)))continue;
         const tail=[x-dir*width/2,y],tip=[dir===1?b[2]-3:b[0]+3,y];
         line([tip,tail],'#fffdf6',3.5);line([tip,tail],'#066b60',1.2);
         candidate={x,y,r,allow:true};break;
       }
     }
     if(!candidate)continue;
     const {x,y,r,allow}=candidate;
     if(select)chip(r[0],r[1],width,20,'#066b60');
     else if(over||allow)chip(r[0],r[1],width,20,'#fffffff2');
     text(name,x,y,size,select?'#fff':locked.has(z.id)?'#475f5d':'#154c42');
     exclude.push(r);targets.push([z.id,r]);
   }
   if(draft){
     const p=draft.map(screen);
     if(p.length){
       const path=ghost?[...p,ghost]:p;
       if(path.length>2){g.setLineDash([4,4]);shape(path,'#edbd9c4f','#aa5d40',1.3);g.setLineDash([])}
       if(p.length>1)line(p,'#9d4e30',2);
       if(ghost)line([p[p.length-1],ghost],'#b96543',1.7);
       p.forEach(([x,y],i)=>{dot(x,y,i?4:6,'#fff');dot(x,y,i?2.6:4.6,'#b8552e')});
       if(p.length>=3)dot(...p[0],2,'#fff');
     }
   }
   // The model's +Y direction does not imply geographic north.
   if(!draft){
     chip(7,h-38,span+17,32,'#ffffffd9');
     const x=15,baseY=h-15;
     text(scaleText,x+span/2,baseY-10,11,'#325a51');
     line([[x,baseY-3],[x,baseY],[x+span,baseY],[x+span,baseY-3]],'#285c52',1.6);
     line([[x+span/2,baseY-2],[x+span/2,baseY]],'#285c52',1.4);
     const u=w-(h<230?69:27),v=h-31;
     chip(u-14,v-15,28,40,'#ffffffd4');
     shape([[u,v-11],[u+6,v+6],[u,v+2],[u-6,v+6]],'#2e6358');
     text('+Y',u,v+16,11,'#2e6358');
   }
 }
 function select(id){
   if(!id||!byId.has(id))return;
   active=id;hover='';dimension();controls();onselect?.(id);
 }
 function inspect(p){
   if(draft||drag||!zones.length)return;
   const id=pick(p);
   if(hover!==id){hover=id;request()}
   tip.hidden=!id;canvas.style.cursor=id?'pointer':'grab';
   if(!id)return;
   const z=byId.get(id),r=rows.get(id),lines=[id+'   ·   '+num(z.size,1)+' m²'];
   if(locked.has(id))lines.push(t('受保护，排除改造','Protected from alterations'));
   if(r?.parts?.length){
     lines.push((r.kind==='rg'?t('花园占地 ','Gardens '):t('去硬化 ','Depaving '))+num(r.placed_m2)+' m²');
     const dist=Math.min(...r.parts.map(v=>v.clearance_m));
     if(Number.isFinite(dist))lines.push(t('最小净距 ','Min. clearance ')+m(dist));
   }
   tip.textContent=lines.join('\n');
   const [x,y]=p,u=tip.offsetWidth,v=tip.offsetHeight;
   tip.style.left=clamp(x+u+20<w?x+14:x-u-14,6,w-u-6)+'px';
   tip.style.top=clamp(y+v+18<h?y+12:y-v-12,6,h-v-6)+'px';
 }
 function drawing(state){
   draft=state?[]:null;hover='';drag=null;ghost=null;space=false;prior=null;
   message('');controls();canvas.focus({preventScroll:true});
   if(!state)onend?.();
 }
 function commit(polygons){
   avoid=polygons;drawing(false);dimension();onavoid?.(polygons.map(r=>r.map(p=>[...p])));
 }
 function removeLast(){
   if(!okEdit())return;
   if(draft){draft.pop();message('');controls();canvas.focus({preventScroll:true})}
   else if(avoid.length)commit(avoid.slice(0,-1));
 }
 function finish(){
   if(!draft||!okEdit())return;
   const n=draft.length;
   if(n<3){message(t('至少需要三个顶点','Add at least three vertices'),true);return}
   for(let i=0;i<n;i++)for(let j=i+2;j<n;j++){
     if(!i&&j===n-1)continue;
     if(touches(draft[i],draft[i+1],draft[j],draft[(j+1)%n])){
       message(t('边线相交，撤回后重画','Crossing edges. Undo the last point.'),true);return;
     }
   }
   for(let j=0;j<n;j++){
     const a=draft[(j+n-1)%n],b=draft[j],c=draft[(j+1)%n];
     if(Math.abs(cross(a,b,c))<1e-10&&(a[0]-b[0])*(c[0]-b[0])+(a[1]-b[1])*(c[1]-b[1])>=0){
       message(t('边线折返重叠，请撤回','Overlapping edges. Undo a point.'),true);return;
     }
   }
   if(area(draft)<=1e-8){message(t('多边形面积过小','Polygon too small'),true);return}
   const b=box(draft);
   const hit=zones.some(z=>{
     if(!overlaps(b,z.b))return false;
     if(inside(z.r[0],draft)||inside(draft[0],z.r))return true;
     for(let i=0,j=z.r.length-1;i<z.r.length;j=i++)
       for(let k=0,l=n-1;k<n;l=k++)if(touches(z.r[i],z.r[j],draft[k],draft[l]))return true;
     return false;
   });
   if(!hit){message(t('禁改区未覆盖场地','Exclusion misses the site'),true);return}
   const ring=draft;
   commit([...avoid,ring]);
 }
 function addVertex(p){
   if(draft.length>=3&&distance(screen(draft[0]),p)<=9){finish();return}
   if(draft.length>=10000){message(t('顶点过多，请先完成绘制','Too many points. Finish this polygon.'),true);return}
   if(draft.some(v=>distance(screen(v),p)<2))return;
   draft.push(world(p));ghost=null;message('');controls();
 }
 listen(dom,'click',e=>{
   const btn=e.target.closest('button[data-cm]');
   if(!btn||btn.disabled||btn.hidden)return;
   e.preventDefault();e.stopPropagation();
   switch(btn.dataset.cm){
     case 'plus':magnify(1.4);break;
     case 'minus':magnify(1/1.4);break;
     case 'fit':fit();break;
     case 'focus':focus(active);break;
     case 'dimension':locateDimension();break;
     case 'setback':showDistance=!showDistance;controls();break;
     case 'draw':if(okEdit())drawing(true);break;
     case 'undo':removeLast();break;
     case 'done':finish();break;
     case 'cancel':drawing(false);break;
   }
 });
 listen(canvas,'wheel',e=>{
   if(!zones.length)return;
   e.preventDefault();e.stopPropagation();
   const pos=mouse(e);if(draft)ghost=pos;
   magnify(Math.exp(-clamp(e.deltaY*(e.deltaMode===1?16:1),-500,500)*.0018),pos);
 },{passive:false});
 listen(canvas,'pointerdown',e=>{
   if(!zones.length||drag||!e.isPrimary||![0,1].includes(e.button))return;
   canvas.focus({preventScroll:true});e.preventDefault();e.stopPropagation();
   const p=mouse(e);
   drag={id:e.pointerId,p,from:center.slice(),moved:false,pan:space||e.button===1};
   canvas.setPointerCapture(e.pointerId);tip.hidden=true;
 });
 listen(canvas,'pointermove',e=>{
   const p=mouse(e);
   if(drag&&e.pointerId===drag.id){
     if(distance(p,drag.p)>4)drag.moved=true;
     if(drag.moved){
       center=[drag.from[0]-(p[0]-drag.p[0])/scale,drag.from[1]+(p[1]-drag.p[1])/scale];
       limit();canvas.style.cursor='grabbing';ghost=null;hover='';request();
     }
   }else if(draft){ghost=p;request()}else inspect(p);
 });
 listen(canvas,'pointerup',e=>{
   if(!drag||e.pointerId!==drag.id)return;
   const d=drag,p=mouse(e);drag=null;
   if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);
   canvas.style.cursor=draft?'crosshair':'grab';
   if(d.pan||d.moved||distance(p,d.p)>4)return;
   const twice=prior&&e.timeStamp-prior.time<350&&distance(p,prior.p)<5;
   prior={p,time:e.timeStamp};
   if(draft){if(twice&&draft.length>=3)finish();else addVertex(p);return}
   const id=pick(p);
   if(twice&&id&&id===active){focus(id);prior=null;return}
   select(id);
 });
 const lost=e=>{if(drag?.id===e.pointerId){drag=null;canvas.style.cursor=draft?'crosshair':'grab'}};
 listen(canvas,'pointercancel',lost);listen(canvas,'lostpointercapture',lost);
 listen(canvas,'pointerleave',()=>{tip.hidden=true;ghost=null;hover='';request()});
 listen(dom,'keydown',e=>{
   if(!zones.length)return;
   if(draft&&['Escape','Enter','Backspace','Delete'].includes(e.key)&&
       (e.key!=='Enter'||e.target===canvas)){
     e.preventDefault();e.stopPropagation();
     if(e.key==='Escape')drawing(false);else if(e.key==='Enter')finish();else removeLast();
     return;
   }
   if(e.target!==canvas)return;
   const d=45/scale;
   switch(e.key){
     case ' ':space=true;break;
     case '+':case '=':magnify(1.4);break;
     case '-':magnify(1/1.4);break;
     case 'Home':case '0':fit();break;
     case 'ArrowUp':center[1]+=d;break;
     case 'ArrowDown':center[1]-=d;break;
     case 'ArrowRight':center[0]+=d;break;
     case 'ArrowLeft':center[0]-=d;break;
     case 'Enter':if(active)focus(active);break;
     default:return;
   }
   e.preventDefault();e.stopPropagation();limit();tip.hidden=true;request();
 });
 listen(canvas,'keyup',e=>{if(e.key===' ')space=false});
 listen(canvas,'blur',()=>{space=false});
 const observer=new ResizeObserver(resize);observer.observe(canvas);
 listen(window,'resize',resize);update({});
 return {update,fit,focus,cancelDrawing(){if(!draft)return false;drawing(false);return true},dispose(){
   dead=true;observer.disconnect();controller.abort();clearTimeout(timer);
   if(drawId)cancelAnimationFrame(drawId);
   dom.remove();
 }};
};
