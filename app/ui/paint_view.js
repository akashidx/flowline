/* Shared paint review, drawn from the same clipped XYZ facets exported to CAD. */
window.PaintView=(host,payload,locale,offline=false)=>{
 const t=(zh,en)=>locale==='zh'?zh:en,q=sel=>host.querySelector(sel),all=s=>Array.from(host.querySelectorAll(s));
 const text=x=>String(x??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
 const num=(x,d=2)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:d});
 const zones=payload.zones.slice().sort((a,b)=>b.removed_m2-a.removed_m2),total=payload.totals;
 const grouped=new Map(zones.map((z,i)=>[z.id,i]));
 const bounds=pts=>{let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity;
    for(const [x,y]of pts){a=Math.min(x,a);b=Math.min(y,b);c=Math.max(x,c);d=Math.max(y,d)}
    return {x:(a+c)/2,y:(b+d)/2,w:c-a,h:d-b,a,b,c,d};
 };
 const sites=Object.keys(payload.terrain).map(id=>{
   const {vertices,faces}=payload.terrain[id],i=grouped.get(id);
   const boundary=payload.plan[id].map(([x,y])=>{
      let j=0,dist=Infinity;
      for(let k=0;k<vertices.length;k++){const a=vertices[k],d=(x-a[0])**2+(y-a[1])**2;if(d<dist){dist=d;j=k}}
      return vertices[j];
   });
   const paint=new Map();
   if(i!=null)for(const {alpha,xyz}of zones[i].pieces){
      if(!paint.has(alpha))paint.set(alpha,[]);
      paint.get(alpha).push(xyz);
   }
   return {id,i,vertices,faces,boundary,paint};
 });
 const cloud=sites.flatMap(s=>s.vertices),whole=bounds(cloud);
 let zmin=Infinity,zmax=-Infinity;
 for(const pt of cloud){zmin=Math.min(zmin,pt[2]);zmax=Math.max(zmax,pt[2])}
 const centre=(zmax+zmin)/2;
 function interval(v){const n=10**Math.floor(Math.log10(Math.max(v,1e-8)));return [1,2,5,10].find(k=>k*n>=v)*n}
 const step=interval((zmax-zmin)/24);
 const contours=step>=.001&&zmin!==zmax;
 let index=0,iso=false,angle=-24,opacity=true,lines=contours,zoom=1,cx=0,cy=0,pan=null;
 let canvas,ctx,obs=null,drawJob=0,pix=1,W=0,H=0,scale=1,hit=[],proj,view;
 const ctl=(cmd,label,caption=label)=>`<button type="button" data-pv="${cmd}" title="${text(caption)}" aria-label="${text(caption)}">${label}</button>`;
 const metric=(a,b,f='')=>`<div class="pv-val ${f}"><span>${a}</span><strong>${num(b)} <small>m²</small></strong></div>`;
 function build(){
    const en=locale!=='zh';
    if(offline)document.documentElement.lang=en?'en':'zh-CN';
    host.classList.add('pv');
    host.innerHTML=`<section class="pv-wrap">
     <div class="pv-left">
      <div class="pv-title"><div><small>FLOWLINE　 /　 FL_DESEAL　 ·　 ${text(payload.source)}</small>
      <h2>${t('改造范围与地形','Painted areas on terrain')}</h2></div>
      <div class="pv-tabs">${ctl('plan',t('平面','Plan'))}${ctl('iso',t('轴测','3D'))}${offline?ctl('language',t('English','中文')):''}</div></div>
      <div class="pv-stage">
        <canvas tabindex="0" aria-label="${t('滚轮缩放，拖动平移。用右侧列表选区','Wheel to zoom, drag to move. Use the zone list to select.')}"></canvas>
        <div class="pv-controls">${ctl('in','＋',t('放大','Zoom in'))}${ctl('out','−',t('缩小','Zoom out'))}${ctl('fit',t('全场','Fit'))}</div>
        <div class="pv-rotate">${ctl('ccw','↶',t('向左旋转','Rotate left'))}<b></b>${ctl('cw','↷',t('向右旋转','Rotate right'))}</div>
        <div class="pv-meter"></div>
        <div class="pv-cursor"></div>
      </div>
      <div class="pv-options">
       <label><input type="checkbox" data-pv-check="opacity" ${opacity?'checked':''}>${t('显示笔触','Paint')}</label>
       ${contours?`<label><input type="checkbox" data-pv-check="lines" ${lines?'checked':''}>${t('等高距','Contours')} ${num(step,4)} m</label>`:''}
       <span class="pv-gradient"><i></i>${t('低 → 高不透明度','Low → high opacity')}</span>
      </div>
     </div>
     <aside class="pv-side">
      <div class="pv-total"><small>${t('全场 · 等效减铺面积','Site · equivalent impervious area removed')}</small>
      <strong>${num(total.removed_m2)} <small>m²</small></strong>
      <div>${t('涂色范围涉及','Paint across')} ${zones.length} / ${sites.length} ${t('区','zones')}　·　${t('转化率','Treatment')} ${num(payload.strength*100)}%</div></div>
      <div class="pv-breakdown">${metric(t('水平投影','XY footprint'),total.projected_m2)}
      ${metric(t('透明度加权','Alpha weighted'),total.weighted_m2)}
      </div>
      <div class="pv-list-title"><span>${t('分区','Zone')}</span><span>${t('新不透水率','Proposed')}</span><span>${t('等效减铺','Removed')} · m²</span></div>
      <div class="pv-list">${zones.map((z,i)=>`<button type="button" data-pv-index="${i}" title="${text(z.model)}"><b>${text(z.id)}</b><span>${num(z.after,3)}%</span><strong>${num(z.removed_m2)}</strong></button>`).join('')}</div>
      <div class="pv-detail"></div>
      <div class="pv-tip">${t('图外','Outside zones')} ${num(total.outside_fraction*100)}% ${t('加权笔触已排除。笔触位置不表示实际硬化面或 LID 边界。','of weighted paint excluded. The paint does not identify existing pavement or LID boundaries.')}</div>
     </aside></section>`;
    canvas=q('canvas');ctx=canvas.getContext('2d');
    if(obs)obs.disconnect();
    obs=new ResizeObserver(layout);obs.observe(q('.pv-stage'));
    host.onclick=e=>{
       const b=e.target.closest('button');if(!b)return;
       if(b.dataset.pvIndex!=null){index=+b.dataset.pvIndex;select();return}
       switch(b.dataset.pv){
         case 'plan':case 'iso':iso=b.dataset.pv==='iso';reset();break;
         case 'in':magnify(1.35);break;
         case 'out':magnify(1/1.35);break;
         case 'ccw':case 'cw':angle=(angle+360+(b.dataset.pv==='cw'?15:-15))%360;reset();break;
         case 'fit':reset();break;
         case 'detail':focus();break;
         case 'language':locale=en?'zh':'en';build();break;
       }
    };
    host.onchange=e=>{
       if(e.target.dataset.pvCheck==='opacity')opacity=e.target.checked;
       else if(e.target.dataset.pvCheck==='lines')lines=e.target.checked;
       request();
    };
    wire();select();layout();
 }
 function select(){
    all('[data-pv-index]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.pvIndex===index));
    const z=zones[index],uniform=payload.assumption==='uniform';
    const item=(s,v)=>`<div><span>${s}</span><b>${v}</b></div>`;
    q('.pv-detail').innerHTML=`<header><strong>${text(z.id)}</strong>${ctl('detail',t('放大笔触','Zoom to paint'))}</header>
       <div class="pv-alpha"><span>${t('平均不透明度','Mean opacity')}</span>
       <i><em style="width:${Math.min(100,z.weighted_m2/z.area_m2*100)}%"></em></i>
       <b>${num(z.weighted_m2/z.area_m2*100)}%</b></div>
       ${item(t('投影 / 加权','XY / weighted'),num(z.area_m2)+' / '+num(z.weighted_m2)+' m²')}
       ${item(t('加权涂色占比','Weighted coverage'),num(z.coverage_pct)+'%')}
       ${item(t('模型折算面积','Modelled footprint'),num(z.model_paint_m2)+' m²')}
       ${item(t('已扣设施面积','LID area deducted'),num(z.lid_m2)+' m²')}
       ${item(t('不透水率','Imperviousness'),num(z.before,3)+'% → '+num(z.after,3)+'%')}
       <p>${uniform?t('按区内原不透水率折算，已扣除设施。','Proportional conversion outside LID areas.'):t('按涂色全在硬化面内计算，以可用面积封顶。','All paint assumed on paving, capped to available area.')}</p>`;
    if(zoom>1.18)focus();else request();
 }
 function layout(){
   const box=q('.pv-stage').getBoundingClientRect();
   W=Math.round(box.width);H=Math.round(box.height);
   pix=Math.min(2,window.devicePixelRatio||1);
   canvas.width=Math.round(W*pix);canvas.height=Math.round(H*pix);
   request();
 }
 function request(){cancelAnimationFrame(drawJob);drawJob=requestAnimationFrame(draw)}
 function reset(){zoom=1;cx=cy=0;request()}
 function focus(){
   if(!proj)return;
   const a=bounds(zones[index].pieces.flatMap(z=>z.xyz.map(proj)));
   zoom=Math.min(48,Math.max(1,Math.min(W*.62/a.w,H*.54/a.h)/view.scale));
   cx=a.x-view.x;cy=a.y-view.y;request();
 }
 function magnify(f,x=W/2,y=H/2){
   if(!view)return;
   const last=zoom;
   zoom=Math.min(48,Math.max(.65,zoom*f));
   const offset=(1/last-1/zoom)/view.scale;
   cx+=(x-W/2)*offset;cy+=(y-H/2)*offset;request();
 }
 function areaPath(points,path=new Path2D()){
    points.forEach(([x,y],j)=>j?path.lineTo(x,y):path.moveTo(x,y));
    path.closePath();return path;
 }
 function label(x,y,s,w,bg,fg){
   ctx.beginPath();ctx.roundRect(x-w/2,y-11,w,22,4);
   ctx.fillStyle=bg;ctx.fill();
   ctx.fillStyle=fg;ctx.fillText(s,x,y+.5,w-10);
 }
 function draw(){
    if(!canvas||W<2||H<2)return;
    ctx.setTransform(pix,0,0,pix,0,0);
    ctx.clearRect(0,0,W,H);
    const rad=iso?angle*Math.PI/180:0,cs=Math.cos(rad),sn=Math.sin(rad);
    proj=([x,y,z])=>{
      x-=whole.x;y-=whole.y;
      return [x*cs-y*sn,iso?-(x*sn+y*cs)*.68-(z-centre)*Math.sqrt(1-.68**2):-y];
    };
    const ext=bounds(cloud.map(proj));
    view={...ext,scale:Math.min(Math.max(50,W-108)/ext.w,Math.max(50,H-86)/ext.h)};
    scale=view.scale*zoom;
    const X=W/2-(ext.x+cx)*scale,Y=H/2-(ext.y+cy)*scale;
    const pixel=v=>{const [x,y]=proj(v);return [X+x*scale,Y+y*scale]};
    all('[data-pv=plan],[data-pv=iso]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.pv===(iso?'iso':'plan')));
    q('.pv-rotate').hidden=!iso;
    q('.pv-rotate b').textContent=(angle+360)%360+'°';
    const ref=interval(Math.min(56,W/8)/scale);
    q('.pv-meter').innerHTML=iso?t('轴测 · 高程 1×','Axonometric · Z 1×'):`<i style="width:${ref*scale}px"></i> ${num(ref,5)} m`;
    if(!iso){
       ctx.beginPath();
       for(let x=X%(ref*scale);x<W;x+=ref*scale){ctx.moveTo(x,0);ctx.lineTo(x,H)}
       for(let y=Y%(ref*scale);y<H;y+=ref*scale){ctx.moveTo(0,y);ctx.lineTo(W,y)}
       ctx.strokeStyle='#e0e6da';ctx.lineWidth=.75;ctx.stroke();
    }
    hit=[];
    const available=[],labels=[];
    const G=sites.map(s=>{
       const pts=s.vertices.map(pixel),ring=s.boundary.map(pixel);
       return {s,pts,ring,b:bounds(ring),path:areaPath(ring)};
    }).filter(({b})=>b.a<W&&b.b<H&&b.c>0&&b.d>0).sort((a,b)=>a.b.y-b.b.y);
    for(const {s,pts,ring,b,path}of G){
       if(iso){
          ctx.save();ctx.translate(0,Math.max(3,Math.min(12,scale*5)));
          ctx.fillStyle='#94aa99';ctx.fill(path);ctx.restore();
       }
       const touch=s.i!=null,selected=s.i===index;
       ctx.fillStyle=touch?'#bbd4c5':'#dce6d9';ctx.fill(path);
       const rules=new Path2D();
       for(const face of s.faces){
          const tri=face.map(j=>s.vertices[j]),screen=face.map(j=>pts[j]);
          const [a,c,d]=tri;
          const ax=c[0]-a[0],ay=c[1]-a[1],az=c[2]-a[2],dx=d[0]-a[0],dy=d[1]-a[1],dz=d[2]-a[2];
          const den=ax*dy-ay*dx;
          const illum=Math.max(-1,Math.min(1,6*((az*dy-ay*dz)-(dz*ax-dx*az))/den));
          ctx.fillStyle=illum>0?`rgba(255,255,243,${illum*.4})`:`rgba(19,83,81,${-illum*.34})`;ctx.fill(areaPath(screen));
          if(lines&&contours){
             const lo=Math.min(a[2],c[2],d[2]),hi=Math.max(a[2],c[2],d[2]);
             for(let k=Math.ceil(lo/step);k*step<hi;k++){
                const z=k*step;
                let first=true;
                for(let j=0;j<3;j++){
                  const l=(j+1)%3,za=tri[j][2],zb=tri[l][2];
                  if((za>z)===(zb>z))continue;
                  const f=(z-za)/(zb-za),p=screen[j],q=screen[l],x=p[0]+f*(q[0]-p[0]),y=p[1]+f*(q[1]-p[1]);
                  if(first)rules.moveTo(x,y);else rules.lineTo(x,y);first=false;
                }
             }
          }
       }
       if(opacity){
          for(const [alpha,pieces]of s.paint){
            const layer=new Path2D();
            for(const poly of pieces)areaPath(poly.map(pixel),layer);
            ctx.fillStyle=`rgba(201,68,26,${alpha/255})`;ctx.fill(layer);
          }
       }
       ctx.strokeStyle='#335c5055';ctx.lineWidth=.8;ctx.stroke(rules);
       ctx.strokeStyle=selected?'#083e3b':touch?'#548677':'#9ab5a4';ctx.lineWidth=selected?2.6:1.1;ctx.stroke(path);
       hit.push({s,pts,path,b});
       labels.push({id:s.id,selected,touch,ring,b,path});
    }
    ctx.font='600 12px "Segoe UI", "Microsoft YaHei", sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
    for(const {id,selected,touch,ring,b,path}of labels.sort((a,b)=>b.selected-a.selected||b.touch-a.touch)){
       const w=Math.min(135,Math.ceil(ctx.measureText(id).width+14));
       if(!touch&&(b.w<w+5||b.h<26))continue;
       const anchors=[.22,.5,.73].flatMap(v=>[.5,.3,.7].map(u=>[b.a+u*b.w,b.b+v*b.h]));
       for(const [x,y]of anchors){
           if(x<w/2+2||x>W-w/2-2||y<14||y>H-14||!ctx.isPointInPath(path,x*pix,y*pix))continue;
           if(available.some(v=>Math.abs(v.x-x)<(v.w+w)/2+5&&Math.abs(v.y-y)<26))continue;
           available.push({x,y,w});label(x,y,id,w,selected?'#103f39':touch?'#fffdf5e8':'#f3f8f184',selected?'white':'#23483f');break;
       }
    }
    if(!iso){ctx.fillStyle='#435d53';ctx.fillText('↑ +Y',W-35,28)}
 }
 function probe(e){
    const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
    const box=q('.pv-cursor');box.textContent='';
    for(let k=hit.length-1;k>=0;k--){
       const {s,pts,path,b}=hit[k];
       if(x<b.a||x>b.c||y<b.b||y>b.d||!ctx.isPointInPath(path,x*pix,y*pix))continue;
       canvas.style.cursor=s.i!=null?'pointer':'crosshair';
       for(const f of s.faces){
          const [[a,c],[d,g],[h,j]]=f.map(i=>pts[i]);
          const den=(g-j)*(a-h)+(h-d)*(c-j);if(Math.abs(den)<1e-10)continue;
          const u=((g-j)*(x-h)+(h-d)*(y-j))/den,v=((j-c)*(x-h)+(a-h)*(y-j))/den;
          if(u< -1e-8||v< -1e-8||u+v>1.00000001)continue;
          const val=[0,1,2].map(i=>s.vertices[f[0]][i]*u+s.vertices[f[1]][i]*v+s.vertices[f[2]][i]*(1-u-v));
          box.textContent=s.id+'　'+val.map((d,i)=>'XYZ'[i]+' '+num(d)).join('　')+' m';break;
       }
       return s.i;
    }
    canvas.style.cursor='grab';
 }
 function wire(){
   canvas.onwheel=e=>{
      e.preventDefault();const p=canvas.getBoundingClientRect();
      magnify(e.deltaY>0?.85:1/.85,e.clientX-p.left,e.clientY-p.top);
   };
   canvas.onpointerdown=e=>{
      if(e.button||pan)return;
      canvas.setPointerCapture(e.pointerId);pan={id:e.pointerId,x:e.clientX,y:e.clientY,cx,cy};
   };
   canvas.onpointermove=e=>{
      if(!pan){probe(e);return}
      if(pan.id!==e.pointerId)return;
      const dx=e.clientX-pan.x,dy=e.clientY-pan.y;
      if(Math.abs(dx)+Math.abs(dy)>4)pan.moved=true;
      if(pan.moved){cx=pan.cx-dx/scale;cy=pan.cy-dy/scale;request()}
   };
   canvas.onpointerup=e=>{
     if(!pan||pan.id!==e.pointerId)return;
     if(!pan.moved){const i=probe(e);if(i!=null){index=i;select()}}
     pan=null;
   };
   canvas.onlostpointercapture=()=>{pan=null};
   canvas.onpointerleave=()=>q('.pv-cursor').textContent='';
   canvas.ondblclick=reset;
   canvas.onkeydown=e=>{
     if(e.key==='0')reset();
     if(['+','=','-'].includes(e.key))magnify(e.key==='-'?.78:1/.78);
     const a={ArrowRight:[-1,0],ArrowLeft:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
     if(a){e.preventDefault();cx+=a[0]*42/scale;cy+=a[1]*42/scale;request()}
   };
 }
 build();
 return ()=>{cancelAnimationFrame(drawJob);obs.disconnect();host.onclick=host.onchange=null;host.classList.remove('pv');host.replaceChildren()};
};
