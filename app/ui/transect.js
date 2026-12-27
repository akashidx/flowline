/* Plan and section share a metre station. Gaps stay empty. All numbers come from the current proof. */
window.SectionView=function(q,t,fit){
 const view=q('Explorer'),out=q('Out'),fmt=(x,k=2)=>Number(x).toFixed(k),clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
 let proof,c,d,station=0,frame=0,key='',planPick,sectionPick;
 const input=(id,name)=>'<label><input id="st'+id+'" type="checkbox">'+name+'</label>';
 out.innerHTML='<span>'+t('附带模型','Add models')+'</span>'+input('Blend','Blender')+input('Skp','SketchUp')+
 '<select id="stSides" aria-label="'+t('模型版本','Model versions')+'"><option value="AB">A + B</option><option value="A">A</option><option value="B">B</option></select><small id="stReason"></small>';
 const hosts=[['blend',q('Blend')],['skp',q('Skp')]],sides=q('Sides');
 const chosen=()=>hosts.filter(([id,el])=>el.checked).map(([id])=>id);
 function options(){
   const selected=chosen();
   for(const [id,el] of hosts){
     const cap=proof.hosts[id],exists=cap?.ready&&cap.sides.length;
     const blocked=exists&&selected.length&&!el.checked&&!selected.every(h=>proof.hosts[h].sides.some(x=>cap.sides.includes(x)));
     el.disabled=!exists||blocked;
     el.parentNode.title=el.disabled?(blocked?t('所选软件缺少同一版模型','No shared model version'):!cap?.ready?t('先在场地页指定本机软件','Locate this app in Site first'):t('设计包没有此模型','No matching model in design folder')):t('生成带剖面标记的副本','Create a separate copy with section markings');
   }
   for(const opt of sides.options)opt.disabled=!Array.from(opt.value).every(side=>selected.every(id=>proof.hosts[id].sides.includes(side)));
   if(sides.selectedOptions[0]?.disabled)sides.value=Array.from(sides.options).find(o=>!o.disabled)?.value||'';
   sides.disabled=!selected.length;
   q('Reason').textContent=hosts.every(([,el])=>el.disabled)?t('请核对本机软件和设计包','Check host paths and models'):'';
   q('Saved').innerHTML='';
 }
 out.onchange=options;
 const tile=(label,id)=>'<div><small>'+label+'</small><strong id="st'+id+'"></strong></div>';
 view.innerHTML='<div class="t53-upper"><div class="t53-map"><canvas id="stMap" aria-label="'+t('场地与剖切方向','Site and cut line')+'"></canvas></div>'+
 '<div class="t53-card"><header><b id="stZoneHere"></b><small id="stAt"></small></header>'+
 '<div class="t53-trio">'+tile(t('桩距 · m','Station · m'),'Station')+tile(t('高程 · m','Level · m'),'Level')+tile(t('蒙版权重','Mask weight'),'Weight')+'</div>'+
 '<small id="stXY"></small><div id="stRate"></div><div id="stFlows"></div></div></div>'+
 '<div class="t53-profile"><canvas id="stProfile" aria-label="'+t('地形高程随桩距变化','Terrain elevation by distance')+'"></canvas></div>'+
 '<div class="t53-move"><button id="stCenter" type="button">'+t('回到改造点','Focus treatment')+'</button><span>A</span>'+
 '<input type="range" aria-label="'+t('沿剖面移动（米）','Station in metres')+'" id="stSeek" min="0" step="any"><span>A′</span>'+
 '<button id="stGap" type="button"></button></div>';
 function segment(x){
   let a=0,b=c.segments.length;
   while(a<b){const mid=(a+b)>>1;if(c.segments[mid].d0<=x)a=mid+1;else b=mid}
   const s=c.segments[a-1];return s&&x<=s.d1?s:null;
 }
 const ink='#153d38',teal='#087768',copper='#c34d20',sky='#486885',muted='#56726f';
 function base(id){
   const el=q(id),w=el.clientWidth,h=el.clientHeight,scale=Math.min(3,window.devicePixelRatio||1);
   el.width=Math.round(w*scale);el.height=Math.round(h*scale);
   const g=el.getContext('2d');g.scale(scale,scale);
   g.lineCap='round';g.lineJoin='round';g.textBaseline='middle';
   const path=(points,colour,width=1,fill=null,closed=false)=>{
     g.beginPath();for(const p of points)g.lineTo(...p);
     if(closed)g.closePath();if(fill){g.fillStyle=fill;g.fill()}
     if(colour){g.lineWidth=width;g.strokeStyle=colour;g.stroke()}
   };
   const text=(s,x,y,color=muted,size=12,align='left',weight=500)=>{
     g.fillStyle=color;g.font=weight+' '+size+'px "Segoe UI","Microsoft YaHei",sans-serif';g.textAlign=align;g.fillText(s,x,y);
   };
   const mark=(x,y,gap=false)=>{
     g.beginPath();g.arc(x,y,5.3,0,Math.PI*2);g.fillStyle=gap?'white':copper;g.fill();g.lineWidth=2;g.strokeStyle=gap?muted:'white';g.stroke();
     g.beginPath();g.arc(x,y,7,0,Math.PI*2);g.lineWidth=1.3;g.strokeStyle=gap?muted:ink;g.stroke()
   };
   return {w,h,g,path,text,mark}
 }
 const xy=x=>c.a.map((a,i)=>a+(c.b[i]-a)*x/c.length_m);
 function drawMap(point,s){
   const {w,h,g,path,text,mark}=base('Map'),rings=Object.entries(d.plan);
   let xl=Infinity,yl=Infinity,xh=-Infinity,yh=-Infinity;
   function include([x,y]){xl=Math.min(xl,x);xh=Math.max(xh,x);yl=Math.min(yl,y);yh=Math.max(yh,y)}
   include(c.a);include(c.b);
   for(const [,pts] of rings)pts.forEach(include);
   const k=Math.min((w-78)/Math.max(.1,xh-xl),(h-64)/Math.max(.1,yh-yl));
   const p=([x,y])=>[w*.5+k*(x-(xl+xh)/2),h*.5-k*(y-(yl+yh)/2)];
   const a=p(c.a),b=p(c.b),dx=(b[0]-a[0])/(k*c.length_m),dy=(b[1]-a[1])/(k*c.length_m);
   planPick=(x,y)=>((x-a[0])*dx+(y-a[1])*dy)/k;
   for(const [z,pts] of rings)path(pts.map(p),'#709b91',.8,z===s?.id?'#a4d8c6':'#dfede6',true);
   for(const [alpha,pts] of d.patches){g.globalAlpha=alpha/255;path(pts.map(p),null,0,'#ef8540',true)}
   g.globalAlpha=1;
   for(const [z,pts] of rings)if(z===c.zone_id||z===s?.id)path(pts.map(p),teal,1.8,null,true);
   g.setLineDash([3,4]);path([a,b],muted,1.1);g.setLineDash([]);
   for(const seg of c.segments)path([p(xy(seg.d0)),p(xy(seg.d1))],seg.alpha?copper:ink,seg.alpha?3.5:1.9);
   for(const [pt,label,sgn] of [[a,'A',-1],[b,'A′',1]])text(label,pt[0]+sgn*dx*15,pt[1]+sgn*dy*15,ink,13,'center',750);
   // Choose visible interior labels clear of the cut, neighbouring IDs and active marker.
   if(rings.length<210){
     const used=[],pos=p(point);
     for(const [id,ring] of rings){
       if(id.length>18||ring.length>1200)continue;
       const poly=ring.map(p),clip=new Path2D();
       poly.forEach(pt=>clip.lineTo(...pt));clip.closePath();
       const xs=poly.map(pt=>pt[0]),ys=poly.map(pt=>pt[1]);
       const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
       g.font='600 11px "Segoe UI","Microsoft YaHei",sans-serif';
       const wide=.5*g.measureText(id).width+4;
       if(x1-x0<2*wide+5||y1-y0<19)continue;
       const inside=(x,y)=>g.isPointInPath(clip,x*g.getTransform().a,y*g.getTransform().d);
       for(const [u,v] of [[.5,.5],[.5,.26],[.5,.74],[.3,.5],[.7,.5],[.3,.3],[.7,.7]]){
         const x=x0+(x1-x0)*u,y=y0+(y1-y0)*v;
         if(Math.abs((x-a[0])*dy-(y-a[1])*dx)<10+Math.abs(dy)*wide||Math.hypot(x-pos[0],y-pos[1])<wide+12)continue;
         if(!inside(x,y)||![-wide,wide].every(off=>inside(x+off,y-6)&&inside(x+off,y+6)))continue;
         if(used.some(([ox,oy,ow])=>Math.abs(ox-x)<ow+wide&&Math.abs(oy-y)<16))continue;
         g.strokeStyle='#ffffffdf';g.lineWidth=3;g.textAlign='center';g.strokeText(id,x,y);
         text(id,x,y,ink,11,'center',600);used.push([x,y,wide]);break
       }
     }
   }
   mark(...p(point),!s);
   text('XY   /   m',12,15,teal,11,'left',700);
   if(d.partial)text(t('局部底图省略','Context omitted'),12,h-14,copper,11);
   else {
     const m=10**Math.floor(Math.log10(55/k)),n=m*([5,2,1].find(j=>j*m*k<73)||1);
     path([[12,h-16],[12,h-12],[12+n*k,h-12],[12+n*k,h-16]],ink,1.4);
     text(+n.toPrecision(4)+' m',17+n*k,h-13,ink,11)
   }
   path([[w-16,32],[w-16,20],[w-19,25],[w-16,20],[w-13,25]],teal,1.2);text('+Y',w-16,12,teal,11,'center')
 }
 function drawProfile(s,z){
   const {w,h,g,path,text,mark}=base('Profile');
   const end=w-29,start=68,top=37,bottom=h-27,x=a=>start+(end-start)*a/c.length_m;
   sectionPick=a=>(a-start)/(end-start)*c.length_m;
   const dz=Math.max(.1,c.max_z-c.min_z),avg=(c.min_z+c.max_z)/2;
   const y=a=>(top+bottom)*.5-(bottom-top)*(a-avg)/dz;
   const vex=(bottom-top)*c.length_m/(dz*(end-start));
   const xl=fmt(vex,vex>10?1:2);
   text('A — A′     /     Z  (m)',14,15,ink,12,'left',700);
   text(t('竖向倍率','Vertical')+'  × '+xl,w-14,15,muted,11,'right');
   const sample=(x,col,label)=>{path([[x,15],[x+16,15]],col,4);text(label,x+23,15,ink,11)};
   sample(w*.28,teal,t('地形','Terrain'));sample(w*.44,copper,t('改造','Treated'));sample(w*.61,'#cedad6',t('空缺','Gap'));
   for(const f of (bottom-top>=76?[.5,0,-.5]:[.5,-.5])){
     const v=avg+f*dz;
     path([[start,y(v)],[end,y(v)]],'#d4e3de',.9);text(fmt(v),start-8,y(v),muted,11,'right')
   }
   for(const [a,b] of c.gaps){
     g.fillStyle='#e1e8e5';g.fillRect(x(a),top,x(b)-x(a),bottom-top);
   }
   for(const v of c.segments){
     const left=x(v.d0),right=x(v.d1),line=[[left,y(v.z0)],[right,y(v.z1)]];
     path([...line,[right,bottom],[left,bottom]],null,0,v.alpha?'#fde4d4':'#e2f0e9');
     path(line,v.alpha?copper:teal,v.alpha?4:2.3)
   }
   const n=clamp(Math.floor((end-start)/115),3,8);
   for(let i=0;i<=n;i++){
     const distance=c.length_m*i/n;
     text((i===0?'A   0':fmt(distance,1))+(i===n?' m':''),x(distance),bottom+14,muted,11,'center')
   }
   const at=x(station);
   path([[at,top-6],[at,bottom+3]],ink,1.4);
   if(s)mark(at,y(z));else text(t('空缺','Gap'),at+(at>w/2?-9:9),(top+bottom)/2,ink,12,at>w/2?'right':'left',700)
 }
 const put=(id,value)=>{q(id).textContent=value};
 function render(pixels=true){
   if(view.hidden||!proof)return;
   const s=segment(station),point=xy(station);
   const z=s?s.z0+(s.z1-s.z0)*(station-s.d0)/(s.d1-s.d0):null;
   const a=s?d.runoff[s.id]:null,info=proof.measures;
   if(pixels&&q('Map').clientWidth>78&&q('Profile').clientWidth>110){drawMap(point,s);drawProfile(s,z)}
   put('Station',fmt(station));put('Level',s?fmt(z):'—');put('Weight',s?fmt(100*s.alpha/255,1)+'%':'—');
   put('ZoneHere',s?s.id:t('无地形','No surface'));q('ZoneHere').title=q('ZoneHere').textContent;
   put('At',info.time.replace('T',' '));
   put('XY','X   '+fmt(point[0])+'      Y   '+fmt(point[1])+'    m');
   put('Rate',s?t('所在分区总径流','Whole-zone runoff')+'  /  '+info.unit:t('此处没有地形面，不插值','No terrain here. No interpolation.'));
   q('Flows').innerHTML=a?'<b>A　'+fmt(a[0])+'</b><b>B　'+fmt(a[1])+'</b>':'';
   q('Seek').setAttribute('aria-valuetext',fmt(station)+' m · '+q('ZoneHere').textContent+(s?' · Z '+fmt(z)+' m':''))
 }
 function repaint(){
    // A hidden or occluded WebView2 can suspend animation frames. Keep the
    // accessible values current even if drawing waits for the next frame.
    render(false);cancelAnimationFrame(frame);frame=requestAnimationFrame(()=>render(true))
 }
 function move(x){
   station=clamp(x,0,c.length_m);
   q('Seek').value=station;repaint();
 }
 const ro=new ResizeObserver(repaint);ro.observe(view);
 function toggle(flag){
   q('Scroll').hidden=flag;q('Zoom').hidden=flag;view.hidden=!flag;
   q('Board').setAttribute('aria-pressed',String(!flag));q('Study').setAttribute('aria-pressed',String(flag));
   put('Hint',flag?t('在图上拖动 · 方向键微调桩距','Drag in either view · Arrow keys adjust station'):t('滚轮缩放 · 拖动平移','Wheel to zoom · Drag to pan'));
   if(flag)repaint();else fit()
 }
 q('Board').onclick=()=>toggle(false);q('Study').onclick=()=>toggle(true);
 q('Seek').oninput=e=>move(+e.target.value);
 q('Seek').onkeydown=e=>{
   const inc={ArrowRight:1,ArrowLeft:-1,ArrowDown:-1,ArrowUp:1}[e.key];
   if(inc){e.preventDefault();move(station+inc*(e.shiftKey?10:1))}
 };
 for(const id of ['Map','Profile']){
   const canvas=q(id);
   const drag=e=>{
     const r=canvas.getBoundingClientRect(),pick=id==='Map'?planPick:sectionPick;
     if(pick)move(pick(e.clientX-r.left,e.clientY-r.top))
   };
   canvas.onpointerdown=e=>{if(e.button===0){canvas.setPointerCapture(e.pointerId);q('Seek').focus({preventScroll:true});drag(e)}};
   canvas.onpointermove=e=>{if(canvas.hasPointerCapture(e.pointerId))drag(e)}
 }
 q('Center').onclick=()=>move(c.target_d);
 q('Gap').onclick=()=>{
   const list=c.gaps.map(([x,y])=>(x+y)/2);
   if(list.length)move(list.find(x=>x>station+1e-6)??list[0])
 };
 toggle(false);
 return {update(v){
    proof=v;d=v.context;c=d.section;
    for(const [id,el] of hosts)if(!v.hosts[id]?.ready||!v.hosts[id].sides.length)el.checked=false;
    options();
    const signature=JSON.stringify([c.zone_id,c.a,c.b,c.target_d,c.length_m]);
    q('Seek').max=c.length_m;
    q('Gap').disabled=!c.gaps.length;put('Gap',t('查空缺','Next gap')+' · '+c.gaps.length);
    move(key===signature?station:c.target_d);key=signature;
   },
   dispose(){cancelAnimationFrame(frame);ro.disconnect()},
   models(){return {hosts:chosen(),sides:Array.from(sides.value)}}
 }
}
