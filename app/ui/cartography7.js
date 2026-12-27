/* Flowline — map studio. Coordinates stay in the INP world; no reprojection.
   Preview is the live map. Model writes happen once after reviewing the affected rows. */
(() => {
'use strict';
const T=(s)=>s.split('|')[lang==='zh'?0:1]||s.split('|')[0],E=v=>esc(v),
 upper=v=>String(v??'').trim().toUpperCase(),same=(a,b)=>upper(a)===upper(b),
 finite=v=>v!=null&&String(v).trim()!==''&&Number.isFinite(Number(v)),
 fixed=v=>Number.isFinite(v)?String(+v.toPrecision(12)):'—',
 fmt=v=>Number.isFinite(v)?String(+v.toPrecision(6)):'—',
 fail=msg=>{throw Error(T(msg))},Q=s=>document.querySelector('#dialog.m7 '+s),
 short=s=>String(s??'').replace(/^"(.*)"$/,'$1'),
 S='SUBCATCHMENTS',C='CONDUITS',R='RAINGAGES',
 modes=['query','style','image','extent','label'],
 palettes=[['#cff1e8','#97ddcd','#56c5bb','#209eaa','#187496','#164b72'],
 ['#f6edc8','#e4c471','#d99649','#ce633d','#b33136','#7c2140'],
 ['#155778','#3c95af','#a5d9dd','#fae4b4','#e39056','#ad442d'],
 ['#e2f0da','#b8d7a7','#77b69b','#399186','#176963','#114341']],
 defaults=()=>({fill:'solid',paper:'grid',opacity:90,border:1.25,radius:5,pipe:3,font:12,zoom:0,
   arrows:'filled',arrow:10,nodes:true,links:true,subs:true,gages:true,notes:true,
   proportional:false,cmap:'auto',colors:[...palettes[0]],cuts:'',reverse:false,theme:'auto',scale:true,frame:true});
let style=null,D=null;
const len=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function area(poly){
 if(poly.length<3)return 0;
 const [x,y]=poly[0];let twice=0;
 for(let i=1;i+1<poly.length;i++){
  const a=poly[i],b=poly[i+1];twice+=(a[0]-x)*(b[1]-y)-(b[0]-x)*(a[1]-y)
 }
 return Math.abs(twice)/2
}
function lineLength(pts,close=false){
 let n=0;for(let i=1;i<pts.length;i++)n+=len(pts[i-1],pts[i]);
 return n+(close&&pts.length>2?len(pts[0],pts.at(-1)):0)
}
function turn(a,b,c){
 const ux=b[0]-a[0],uy=b[1]-a[1],vx=c[0]-a[0],vy=c[1]-a[1];
 const v=ux*vy-uy*vx;
 return Math.abs(v)<=1e-12*Math.max(1,Math.abs(ux*vy)+Math.abs(uy*vx))?0:Math.sign(v)
}
const between=(x,y,z)=>z>=Math.min(x,y)-1e-9&&z<=Math.max(x,y)+1e-9;
const on=(a,b,p)=>!turn(a,b,p)&&between(a[0],b[0],p[0])&&between(a[1],b[1],p[1]);
const cuts=(a,b,c,d)=>on(a,b,c)||on(a,b,d)||on(c,d,a)||on(c,d,b)||(turn(a,b,c)*turn(a,b,d)<0&&turn(c,d,a)*turn(c,d,b)<0);
function inside(p,ring){
 let yes=false;
 for(let i=0,j=ring.length-1;i<ring.length;j=i++){
   const a=ring[j],b=ring[i];if(on(a,b,p))return true;
   if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]))yes=!yes
 }
 return yes
}
function simple(poly){
 const n=poly.length;if(n<3||n>2048||!Number.isFinite(area(poly))||area(poly)<1e-12)return false;
 for(let i=0;i<n;i++){
  const a=poly[i],b=poly[(i+1)%n],c=poly[(i+2)%n];
  if(len(a,b)<1e-9||on(a,b,c)||on(b,c,a))return false;
  for(let j=i+2;j<n;j++)if((j+1)%n!==i&&cuts(a,b,poly[j],poly[(j+1)%n]))return false
 }
 return true
}
function within(o,poly,rule){
 if(!poly?.length)return true;if(!o.center)return false;
 if(rule==='center')return inside(o.center,poly);
 const pts=o.pts,closed=o.t==='sub'&&pts.length>=3;
 if(pts.some(p=>inside(p,poly)))return true;
 if(closed&&inside(poly[0],pts))return true;
 for(let i=closed?0:1;i<pts.length;i++)for(let j=0;j<poly.length;j++)
  if(cuts(pts[(i||pts.length)-1],pts[i],poly[j],poly[(j+1)%poly.length]))return true;
 return false
}
function box(points){
 const b=[Infinity,Infinity,-Infinity,-Infinity];
 for(const [x,y]of points){b[0]=Math.min(b[0],x);b[1]=Math.min(b[1],y);b[2]=Math.max(b[2],x);b[3]=Math.max(b[3],y)}
 return b
}
const validBox=b=>b?.length===4&&b.every(finite)&&+b[2]>+b[0]&&+b[3]>+b[1]&&b.every(v=>Math.abs(v)<1e16);
function world(text,w,h){
 // ESRI world file order A D B E C F. C and F locate the top-left pixel CENTER.
 const v=text.replace(/^\uFEFF/,'').trim().split(/\s+/);
 if(v.length!==6||!v.every(n=>/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(n)&&finite(n)))
   fail('需按 A D B E C F 输入六个数。|Enter six numbers in A D B E C F order.');
 const [a,d,b,e,c,f]=v.map(Number),det=a*e-b*d;
 if(!Number.isFinite(det)||Math.abs(det)<=1e-12*Math.hypot(a,d)*Math.hypot(b,e))fail('世界文件的变换退化。|Singular world transform.');
 const m=[a*w,d*w,b*h,e*h,c-(a+b)/2,f-(d+e)/2];
 const bounds=box([[0,0],[1,0],[1,1],[0,1]].map(([u,v])=>[m[0]*u+m[2]*v+m[4],m[1]*u+m[3]*v+m[5]]));
 if(!validBox(bounds)||w<1||h<1)fail('图像范围无效。|Invalid image extent.');
 return {m,bounds}
}
const keyOf=o=>({sub:'SUBCATCH',node:'NODE',link:'LINK',gage:'GAGE'})[o.t]+' '+upper(o.id);
function tags(m){
 const a=new Map();
 for(const r of m.rows('TAGS'))a.set(upper(r[0])+' '+upper(r[1]),short(r[2]));
 return a
}
const mapEntry=(m,k)=>m.rows('MAP').filter(r=>same(r[0],k)).at(-1)?.slice(1)||[];
function units(m){
 const unit=upper(mapEntry(m,'UNITS')[0]),flow=upper(m.rows('OPTIONS').filter(r=>same(r[0],'FLOW_UNITS')).at(-1)?.[1]);
 const si=['LPS','CMS','MLD'].includes(flow),known=si||['CFS','GPM','MGD'].includes(flow);
 const u={METERS:'m',FEET:'ft',DEGREES:'°'}[unit]||T('图上单位|map units');
 const factor=unit==='METERS'?1:unit==='FEET'?.3048:null;
 return {u,unit,si,length:si?'m':'ft',area:si?'ha':'ac',ratio:factor&&known?factor/(si?1:.3048):null}
}
// Fixed columns only. Mixed schemas and reference IDs are never changed by arithmetic.
const editable={SUBCATCHMENTS:[3,4,5,6,7],CONDUITS:[3,4,7,8],JUNCTIONS:[1,2,3,4,5],OUTFALLS:[1],STORAGE:[1,2,3],DIVIDERS:[1],RAINGAGES:[3],PUMPS:[5,6],ORIFICES:[4,5,7],WEIRS:[4,5],OUTLETS:[3]};
const quantity=(s,i,u)=>{
 if(s===S)return ({3:u.area,5:u.length,7:u.length})[i]||'';
 if(s===C)return i===3?u.length:i>=7?model.rows('OPTIONS').find(r=>same(r[0],'FLOW_UNITS'))?.[1]||'':'';
 if(s==='JUNCTIONS'&&i===5)return u.length+'²';
 return nodeSecs.includes(s)||s==='PUMPS'||(['WEIRS','ORIFICES'].includes(s)&&i===4)||s==='OUTLETS'?u.length:''
};
function validParameter(s,i,n){
 if(!Number.isFinite(n)||Math.abs(n)>1e15)return false;
 if(nodeSecs.includes(s)&&i===1)return true;
 if(s===S&&i===4)return n>=0&&n<=100;
 if((s===S&&[3,5].includes(i))||(s===C&&[3,4].includes(i)))return n>0;
 return n>=0
}
function compare(v,op,w){
 if(op==='all')return true;if(v==null)return false;
 if(op==='has')return upper(v).includes(upper(w));
 if(op==='is'||op==='not')return same(v,w)===(op==='is');
 if(!finite(v)||!finite(w))return false;
 const a=+v,b=+w;return ({gt:a>b,lt:a<b,ge:a>=b,le:a<=b,eq:a===b,ne:a!==b})[op]===true
}
function measure(o,u,base,invalid){
 if(!u.ratio||invalid.has(upper(o.id)))return NaN;
 if(o.s===C){
   const a=base.nodes.get(upper(o.r[1])),b=base.nodes.get(upper(o.r[2]));
   if(a?.pts.length!==1||b?.pts.length!==1||invalid.nodes.has(upper(o.r[1]))||invalid.nodes.has(upper(o.r[2])))return NaN;
   return lineLength(o.pts)*u.ratio
 }
 const p=[...o.pts];if(p.length&&len(p[0],p.at(-1))<1e-9)p.pop();
 if(!simple(p))return NaN;
 return area(p)*u.ratio**2/(u.si?10000:43560)
}
function changes(m,base,objects,s,field,op,arg){
 if(!objects.length)fail('先筛出要编辑的对象。|Select at least one object.');
 const u=units(m),i=+field,geo=op==='geometry';
 if(!editable[s]?.includes(i)||geo&&(![C,S].includes(s)||i!==3))fail('不可编辑该列。|Unsupported edit field.');
 if(geo&&!u.ratio)fail('需明确米或英尺坐标及流量单位，不能按经纬度重算。|Set a projected map unit and flow unit first. Degrees are unsupported.');
 if(!geo&&(!finite(arg)||!/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(String(arg).trim())))fail('请输入有限数值。|Enter a finite number.');
 const seen=new Set(),conflict=new Set(),invalid=new Set();invalid.nodes=new Set();
 for(const obj of base.items){
   if(seen.has(keyOf(obj)))conflict.add(keyOf(obj));seen.add(keyOf(obj))
 }
 if(geo){
   for(const sec of ['COORDINATES',s===C?'VERTICES':'POLYGONS'])
    for(const [id,x,y]of m.rows(sec))if(!finite(x)||!finite(y))(sec==='COORDINATES'?invalid.nodes:invalid).add(upper(id))
 }
 const lid=new Map();
 if(s===S&&i===3)for(const [id,,count,area]of m.rows('LID_USAGE')){
   const key=upper(id);lid.set(key,(lid.get(key)??0)+Number(count)*Number(area))
 }
 if(geo&&s===S&&objects.reduce((cost,o)=>cost+o.pts.length**2,0)>18000000)
   fail('几何核对量过大，请缩小圈选范围。|Check fewer polygons at a time.');
 const patch=new Map();
 for(const o of objects){
   if(s!==o.s||conflict.has(keyOf(o))||patch.has(upper(o.id)))fail('分组不符或编号重复，请先核对模型。|Wrong group or duplicate ID.');
   const raw=o.r[i];
   if(!finite(raw))throw Error(o.id+' · '+T('缺项或非数值，未更改|Missing or non-numeric value. Nothing has changed.'));
   const next=geo?measure(o,u,base,invalid):op==='set'?+arg:op==='add'?+raw+(+arg):op==='mul'?+raw*(+arg):NaN;
   if(!validParameter(s,i,next))throw Error(o.id+' · '+T('数值越界或几何缺失、无效，整组未更改。|Invalid value or geometry. Nothing has changed.'));
   if(s===S&&i===3&&lid.has(upper(o.id))&&(!u.ratio&&geo||!Number.isFinite(lid.get(upper(o.id)))||lid.get(upper(o.id))>next*(u.si?10000:43560)+1e-7))
      throw Error(o.id+' · '+T('请核对 LID 占地，不能超过新的汇水区面积。|Check the LID footprint against the revised catchment area.'));
   patch.set(upper(o.id),{old:raw,value:fixed(next)})
 }
 return {s,i,patch}
}
function applyChanges(m,{s,i,patch}){
 const rows=m.rows(s);let count=0,touched=0;
 for(const row of rows){
   const change=patch.get(upper(row[0]));if(!change)continue;
   if(change.old!==row[i])fail('原值已变，请重新预览。|Original value changed. Preview again.');
   if(+row[i]!==+change.value){row[i]=change.value;touched++}count++
 }
 if(count!==patch.size)fail('匹配对象不唯一。|Objects do not match uniquely.');
 if(touched)m.setRows(s,rows);
 return touched
}
function breaks(val){
 if(!String(val).trim())return null;
 const b=String(val).trim().split(/[,，\s]+/);
 if(b.length!==5||!b.every(finite)||b.some((v,i)=>i&&+v<=+b[i-1]))fail('请给出 5 个严格递增的分级值。|Enter 5 strictly increasing class breaks.');
 return b.map(Number)
}
function placeWorld(image,bg,t){
 const [a,d,b,e,c,f]=bg.world,[x,y]=t.to([c,f]),k=t.scale;
 image.setAttribute('x',0);image.setAttribute('y',0);
 image.setAttribute('width',1);image.setAttribute('height',1);
 image.setAttribute('transform','matrix('+[a*k,-d*k,b*k,-e*k,x,y].join(' ')+')')
}
const attrs=(el,p)=>{if(el)for(const [k,v]of Object.entries(p))el.setAttribute(k,v)};
const colors=st=>st.reverse?[...st.colors].reverse():st.colors;
function paint(svg,a){
 const st=D?D.style:style,bg=a.bg;
 if(!D&&!st&&!bg?.world&&!svg.dataset.f7)return;
 const t=a.transform();
 if(bg?.world){const image=svg.querySelector('image');if(image)placeWorld(image,bg,t)}
 const key=document.getElementById('key');
 if(!st){
   if(svg.dataset.f7){svg.style.background='';key.style.border='';delete svg.dataset.f7}
 }else{
   svg.dataset.f7='1';svg.style.background=st.paper==='grid'?'':st.paper;
   key.style.border=st.frame?'':'none';
   const data=meta&&meta.vars[cart.kind]?.[cart.variable],imp=st.theme==='impervious'||!data;
   let lo=Infinity,hi=-Infinity;
   if(imp){lo=0;hi=100}else for(const v of Object.values(a.results))if(Number.isFinite(v)){lo=Math.min(lo,v);hi=Math.max(hi,v)}
   const palette=colors(st),custom=st.bounds&&st.boundTo===(imp?'impervious':cart.kind+'/'+cart.variable+'/'+data?.unit);
   const steps=custom?st.bounds:[1,2,3,4,5].map(i=>lo+i*(hi-lo)/6);
   const shade=v=>Number.isFinite(v)?palette[steps.filter(b=>v>=b).length]:'#b4c6cc';
   const nodes={node:st.nodes,sub:st.subs,link:st.links,gage:st.gages};
   if(st.fill==='diagonal'||st.fill==='cross'){
     svg.insertAdjacentHTML('afterbegin','<defs>'+[...new Set([...palette,'#b4c6cc'])].map(col=>
       '<pattern id="f7hat'+col.slice(1)+'" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="'+col+'" opacity=".16"/><path d="M0 8L8 0'+(st.fill==='cross'?'M0 0L8 8':'')+'" stroke="'+col+'" stroke-width="1.5"/></pattern>').join('')+'</defs>')
   }
   for(const g of svg.querySelectorAll('g.pick')){
     const o=a.base.items[+g.dataset.i];if(!o)continue;
     const focus=a.sel===o,active=imp?o.t==='sub':cart.kind===o.t;
     const value=active?imp?+o.r[4]:a.results[o.id]:null,col=shade(value);
     const ownSize=(o.t==='node'&&st.nodeSize)||(o.t==='link'&&st.linkSize);
     const mag=st.proportional&&!ownSize&&Number.isFinite(value)?(.65+Math.min(1,Math.abs(value)/(Math.max(Math.abs(lo),Math.abs(hi))||1))*1.65):1;
     const poly=g.querySelector('polygon'),path=g.querySelector('polyline.hot'),dot=g.querySelector('circle.hot');
     if(poly){
       let fill=active?col:poly.getAttribute('fill');
       if(st.fill==='clear')fill='transparent';
       if(active&&['diagonal','cross'].includes(st.fill))fill='url(#f7hat'+col.slice(1)+')';
       attrs(poly,{fill,'fill-opacity':st.opacity/100,'stroke-width':focus?Math.max(3,st.border):st.border})
     }
     if(path){
       attrs(path,{'stroke-width':st.pipe*mag+(focus?1:0)});
       if(active&&!focus)attrs(path,{stroke:col});
       const arrow=g.querySelector('path'),ink=path.getAttribute('stroke');
       if(st.arrows==='none')arrow?.remove();
       else if(arrow){
         const open=st.arrows==='open';
         attrs(arrow,{d:open?'M-5 -5L6 0L-5 5':'M-5 -5L6 0L-5 5Z',stroke:ink,'stroke-width':open?1.75:.5,fill:open?'none':ink,transform:arrow.getAttribute('transform')+' scale('+st.arrow/10+')'})
       }
     }
     if(dot){
       attrs(dot,{r:st.radius*mag+(focus?2:0)});
       if(active&&!focus)attrs(dot,{fill:col})
     }
     if(o.t==='node'&&!dot){
       const symbol=g.querySelector('g[transform]');if(symbol)attrs(symbol,{transform:symbol.getAttribute('transform')+' scale('+st.radius*mag/5+')'});
       if(active&&!focus)attrs(symbol?.querySelector('rect,path'),{fill:col})
     }
     for(const label of g.querySelectorAll('text')){
       const id=label.textContent===o.id;
       if(!focus&&((id&&!nodes[o.t])||a.view.zoom*100<st.zoom))label.remove();
       else attrs(label,{'font-size':st.font})
     }
   }
   for(const text of svg.querySelectorAll(':scope > text')){
     if(!st.notes)text.remove();else attrs(text,{'font-size':st.font+1})
   }
   if(Number.isFinite(lo)){
     const head=imp?T('汇水区不透水率 %|Impervious area %'):data[lang]+' · '+data.unit;
     let html='<span>'+E(head)+'</span>';
     if(hi===lo&&!custom)html+='<span class="f7-ramp"><i style="background:'+shade(lo)+'"></i>'+fmt(lo)+'</span>';
     else html+='<span class="f7-ramp">'+palette.map((col,i)=>'<i style="background:'+col+'"></i>'+(i<5?fmt(steps[i]):'')).join('')+'</span>';
     key.innerHTML=html
   }
   if(st.scale&&['m','ft'].includes(units(model).u)){
     const max=Math.min(120,t.w*.17)/t.scale,unit=10**Math.floor(Math.log10(max)),sz=[5,2,1].find(k=>k*unit<=max)*unit;
     if(Number.isFinite(sz)&&sz>0&&t.w>350)svg.insertAdjacentHTML('beforeend','<g pointer-events="none" transform="translate(22 30)"><path d="M0 -6V0H'+sz*t.scale+'v-6" stroke="#183d4e" stroke-width="2" fill="none"/><text y="15" font-size="11" stroke="#fff" paint-order="stroke" stroke-width="3" fill="#183d4e">'+fmt(sz)+' '+units(model).u+'</text></g>')
   }
 }
 if(!D)return;
 const pt=p=>t.to(p).join(','),d=D;
 let marks='';
 if(d.tab==='query'||d.tab==='delete'){
   const ring=d.sketch||d.ring;
   if(ring?.length){
     marks+='<'+(d.sketch?'polyline':'polygon')+' points="'+ring.map(pt).join(' ')+'" fill="#13897b" fill-opacity=".08" stroke="#006e67" stroke-width="2" stroke-dasharray="5 4"/>';
     for(const p of ring){const [x,y]=t.to(p);marks+='<circle cx="'+x+'" cy="'+y+'" r="3" stroke="white" fill="#087e78"/>'}
   }
   if(d.highlight)for(const o of d.hits){
     if(!o.center)continue;
     const [x,y]=t.to(o.center),ink=o===d.focus?'#9a3519':'#d5662c';
     if(['sub','link'].includes(o.t)&&o.pts.length>=2)
       marks+='<'+(o.t==='sub'?'polygon':'polyline')+' points="'+o.pts.map(pt).join(' ')+'" stroke="'+ink+'" stroke-width="'+(o===d.focus?4:2.4)+'" fill="none" stroke-linejoin="round"/>';
     else marks+='<circle cx="'+x+'" cy="'+y+'" r="11" stroke="'+ink+'" stroke-width="2.5" fill="none"/>'
   }
 }
 if(d.tab==='extent'&&validBox(d.dims)){
   const [x,y,X,Y]=d.dims,a=t.to([x,Y]);
   marks+='<rect x="'+a[0]+'" y="'+a[1]+'" width="'+(X-x)*t.scale+'" height="'+(Y-y)*t.scale+'" fill="none" stroke="#b35a24" stroke-width="2" stroke-dasharray="6 5"/>'
 }
 if(d.tab==='label'&&d.anchor){
   const [x,y]=t.to(d.anchor);
   marks+='<g transform="translate('+x+' '+y+')"><circle r="6" fill="#bb4d24" stroke="white" stroke-width="2"/><text y="-13" text-anchor="middle" stroke="white" stroke-width="4" paint-order="stroke" font-size="15" font-weight="700" fill="#184f52">'+E(d.text)+'</text></g>'
 }
 if(marks)svg.insertAdjacentHTML('beforeend','<g id="f7marks" pointer-events="none">'+marks+'</g>');
 const status=Q('#m7zoom');if(status)status.textContent=fmt(a.view.zoom*100)+'%';
}
const tag=(id,label,iconName,cls='')=>'<button type="button" class="m7b '+cls+'" id="m7'+id+'" title="'+E(T(label))+'" aria-label="'+E(T(label))+'">'+(iconName?icon(iconName):'')+(label?'<span>'+E(T(label))+'</span>':'')+'</button>',
 row=(...html)=>'<div class="m7row">'+html.join('')+'</div>',
 note=(text)=>'<p class="m7fine">'+E(T(text))+'</p>',
 title=text=>'<h3>'+E(T(text))+'</h3>',
 choose=(id,opts,current)=>'<select id="m7'+id+'">'+opts.map(([v,l])=>'<option value="'+E(v)+'" '+(String(v)===String(current)?'selected':'')+'>'+E(l)+'</option>').join('')+'</select>',
 field=(label,html)=>'<label class="m7line"><span>'+E(T(label))+'</span>'+html+'</label>',
 input=(id,v='',type='text',attr='')=>'<input id="m7'+id+'" type="'+type+'" value="'+E(v)+'" '+attr+'>',
 check=(id,word,val)=>'<label class="m7toggle">'+input(id,'','checkbox',val?'checked':'')+E(T(word))+'</label>',
 get=id=>Q('#m7'+id), val=id=>get(id)?.value,
 hook=(id,fn,ev='click')=>{const el=get(id);if(el)el['on'+ev]=event=>guard(()=>fn(event.target,event))},
 listen=(id,fn)=>hook(id,el=>fn(el.type==='checkbox'?el.checked:el.value,el),'input');
function message(text,bad=false){
 const m=get('status');if(!m)return;
 m.textContent=text;m.classList.toggle('bad',bad)
}
function warn(e){message(e?.message||String(e),true)}
function guard(fn){
 try{const out=fn();if(out?.catch)out.catch(warn)}catch(e){warn(e)}
}
const access=()=>cart.access7(),draw=()=>access().draw();
function focusBox(b){
 const a=access(),t=a.transform(),[x,y,X,Y]=b,dx=X-x,dy=Y-y;
 if(!b.every(Number.isFinite))return;
 Object.assign(a.view,{x:(x+X)/2,y:(y+Y)/2});
 if(dx>0||dy>0)a.view.zoom=Math.max(.02,Math.min(2000,Math.min((t.w-72)/Math.max(dx,1e-12),(t.h-120)/Math.max(dy,1e-12))*a.view.zoom/t.scale));
 draw()
}
function mode(next){
 if(!D)return;
 D.tool=next;D.sketch=null;D.drag=null;
 Q('.m7map').dataset.tool=next;
 for(const el of Q('.m7tools').querySelectorAll('button'))el.classList.toggle('current',el.id==='m7'+next);
 get('done').hidden=get('back').hidden=next!=='poly';
 const tip={poly:'逐点绘制，右键、回车或双击闭合|Click corners. Right-click, Enter or double-click to close.',rect:'按住左键拖出矩形|Drag to define a rectangle.',move:'拖动底图，位置按地图单位更新。|Drag the image to align it.',pin:'单击放置标注|Click to place a label.'}[next];
 get('tip').hidden=!tip;get('tip').textContent=tip?T(tip):'';
 draw()
}
function finish(poly){
 if(!simple(poly)){message(T('边界不能交叉、重叠或退化，请重新圈选。|Draw a simple area without crossings or overlaps.'),true);return}
 D.ring=poly;D.all=false;mode('pan');query()
}
function wire(svg,signal){
 const xy=e=>{const r=svg.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};
 const bind=(type,fn)=>svg.addEventListener(type,e=>{
    if(!D)return;e.stopImmediatePropagation();e.preventDefault();guard(()=>fn(e))
 },{capture:true,signal});
 bind('pointerdown',e=>{
   if(e.button===2)return;
   const a=access(),p=xy(e),t=a.transform();
   D.drag={p,id:e.pointerId,start:t.from(p),view:{...a.view},tool:e.button===1||e.shiftKey?'pan':D.tool,t,bg:a.bg};
   svg.setPointerCapture(e.pointerId)
 });
 bind('pointermove',e=>{
    const p=xy(e),a=access(),pos=a.transform().from(p);
    get('loc').textContent='X '+fixed(pos[0])+'    Y '+fixed(pos[1])+'   '+D.u.u;
    const d=D.drag;if(!d||d.id!==e.pointerId)return;
    const [x,y]=d.start,[X,Y]=d.t.from(p),dx=X-x,dy=Y-y;
    if(d.tool==='pan'){a.view.x=d.view.x-dx;a.view.y=d.view.y-dy;draw()}
    if(d.tool==='rect'){D.sketch=[[x,y],[X,y],[X,Y],[x,Y],[x,y]];draw()}
    if(d.tool==='move'&&d.bg){
       const bg={...d.bg,x:d.bg.x+dx,y:d.bg.y+dy};
       if(d.bg.world){bg.world=[...d.bg.world];bg.world[4]+=dx;bg.world[5]+=dy}
       a.setBg(bg);showBox()
    }
 });
 bind('pointerup',e=>{
   const d=D.drag;if(!d||d.id!==e.pointerId)return;D.drag=null;
   const point=d.t.from(xy(e));
   if(d.tool==='rect'){
     const [x,y]=d.start,[X,Y]=point;
     D.sketch=null;if(Math.min(Math.abs(X-x),Math.abs(Y-y))*d.t.scale<3){draw();return}
     finish([[x,y],[X,y],[X,Y],[x,Y]])
   }
   if(d.tool==='poly'){
     const p=D.sketch||=[];
     if(p.length>=3&&len(point,p[0])*d.t.scale<7){finish([...p]);return}
     if(p.length>=512)fail('圈选最多 512 个点。|Selection limit is 512 corners.');
     if(!p.length||len(point,p.at(-1))*d.t.scale>2)p.push(point);
     draw()
   }
   if(d.tool==='pin'){
      D.anchor=point;get('lx').value=fixed(point[0]);get('ly').value=fixed(point[1]);draw()
   }
 });
 bind('pointercancel',()=>{D.drag=null;if(D.tool==='rect')D.sketch=null;draw()});
 bind('dblclick',()=>{if(D.tool==='poly')finish([...(D.sketch||[])])});
 bind('contextmenu',()=>{if(D.tool==='poly'&&D.sketch?.length>=3)finish([...D.sketch]);else mode('pan')});
 svg.addEventListener('wheel',e=>{if(D?.drag){e.preventDefault();e.stopImmediatePropagation()}},{capture:true,passive:false,signal})
}
function props(s){
 const r=access().base.by[s][0]?.r||[],fields=Inp.fields(s,lang,r,model);
 return fields.map((name,i)=>[String(i),name+(quantity(s,i,D.u)&&editable[s]?.includes(i)?' · '+quantity(s,i,D.u):'')])
}
function regionNote(){
 const p=D.ring;
 if(!p)return T('全部区域|All extents');
 const u=D.u,k=u.ratio;
 return T('圈选|Region')+' · '+fmt(area(p))+' '+u.u+'² · '+T('周长 |Perimeter ')+fmt(lineLength(p,true))+' '+u.u+
    (k?' · '+fmt(area(p)*k*k/(u.si?10000:43560))+' '+u.area:'')
}
function removeMany(m,objects){
 if(window.MapTools7?.removeGroup)return MapTools7.removeGroup(m,objects,[]);
 if(!objects.length)fail('没有匹配对象。|No objects match.')
 const {s,t}=objects[0],ids=new Set(objects.map(o=>upper(o.id))),has=id=>ids.has(upper(id));
 if(objects.some(o=>o.s!==s)||ids.size!==objects.length)fail('对象分组不唯一。|Invalid group.')
 const check=(sec,cols,skip=false)=>{
   for(const r of m.rows(sec)){
     if(skip&&has(r[0]))continue
     if(cols.some(k=>has(r[k])))throw Error(T('请先调整引用 · |Resolve reference · ')+sec+' · '+r[0])
   }
 }
 if(t==='node'){
   for(const k of linkSecs)check(k,[1,2])
   check(S,[2]);check('GROUNDWATER',[2]);check('LID_USAGE',[9]);check('LABELS',[3])
 }
 if(t==='sub'){check(S,[2],true);check('OUTFALLS',[4,5]);check('LID_USAGE',[9],true);check('SNOWPACKS',[7])}
 if(t==='gage')check(S,[1])
 if(t==='link')check('DIVIDERS',[2])
 for(const k of ['CONTROLS','REPORT','PROFILES']){
    for(const r of m.rows(k))if(r.some(has))throw Error(T('请先核对关联 · |Review reference · ')+k+' · '+r[0])
 }
 const aux={sub:['POLYGONS','SUBAREAS','INFILTRATION','LID_USAGE','COVERAGES','LOADINGS','GROUNDWATER','GWF'],node:['COORDINATES','DWF','INFLOWS','TREATMENT','RDII'],link:['VERTICES','XSECTIONS','LOSSES'],gage:['SYMBOLS']}
 for(const k of [s,...aux[t]]){const rows=m.rows(k);if(rows.some(r=>has(r[0])))m.setRows(k,rows.filter(r=>!has(r[0])))}
 const tags=m.rows('TAGS'),types={node:'NODE',link:'LINK',sub:'SUBCATCH',gage:'GAGE'}
 const keep=tags.filter(r=>!(upper(r[0]).startsWith(types[t])&&has(r[1])))
 if(keep.length!==tags.length)m.setRows('TAGS',keep)
}
function setAuto(m,s,id){
 const u=units(m);if(!u.ratio)fail('请先设置米或英尺地图单位与模型流量单位。|Set map units and flow units first.')
 if(!s||s===S){
    const groups=new Map();
    for(const [k,x,y] of m.rows('POLYGONS')){
       const key=upper(k);if(!groups.has(key))groups.set(key,[]);groups.get(key).push([+x,+y])
    }
    const items=m.rows(S).map(r=>({r,id:r[0],s:S,pts:groups.get(upper(r[0]))||[],t:'sub'}));
    const selected=s?items.filter(o=>same(o.id,id)):items;
    if(selected.length)applyChanges(m,changes(m,{items},selected,S,3,'geometry',''));
    if(s)return
 }
 if(s&&s!==C&&!nodeSecs.includes(s))return;
 const pos=new Map(m.rows('COORDINATES').map(([k,x,y])=>[upper(k),[+x,+y]])),bends=new Map()
 for(const [k,x,y]of m.rows('VERTICES')){const key=upper(k);if(!bends.has(key))bends.set(key,[]);bends.get(key).push([+x,+y])}
 const rows=m.rows(C);let dirty=false
 for(const r of rows){
   if(s&&(s===C?!same(r[0],id):!same(r[1],id)&&!same(r[2],id)))continue
   const pts=[pos.get(upper(r[1])),...bends.get(upper(r[0]))||[],pos.get(upper(r[2]))]
   if(pts.some(p=>!p||!p.every(Number.isFinite)))fail('管段坐标不完整。|Incomplete conduit geometry.')
   const dx=lineLength(pts)*u.ratio
   if(!(dx>=.001))fail('管长不能为零。|Zero conduit length.')
   r[3]=String(+dx.toFixed(6));dirty=true
 }
 if(dirty)m.setRows(C,rows)
}

function renderQuery(){
 const d=D,q=d.filter,{base}=access(),secs=Object.keys(base.by).filter(s=>base.by[s].length);
 if(!secs.length){get('side').innerHTML=note('模型还没有对象，可先设置地图范围或载入底图。|No objects yet. Set a map extent or load a backdrop first.');return}
 const s=q.group,t=base.by[s][0].t,columns=props(s),list=columns.filter(([i])=>editable[s]?.includes(+i)&&base.by[s].some(o=>o.r[+i]!=null));
 const tests=[...columns,['tag',T('对象标签|Tag')]];
 if(t==='link')tests.push(['node',T('连接的节点|Adjacent to node')]);
 if(meta?.ids[t]?.length)tests.push(...meta.vars[t].map((v,i)=>['v'+i,T('结果 · |Result · ')+v[lang]+' '+v.unit]));
 const numeric=q.column.startsWith('v')||editable[s]?.includes(+q.column);
 const operations=[['all',T('不限|Any')],...(numeric?[
  ['gt','>'],['ge','≥'],['lt','<'],['le','≤'],['eq','='],['ne','≠']
 ]:[['is',T('等于|Equals')],['not',T('不等于|Not equal')],['has',T('包含|Contains')]])];
 if(!list.some(([v])=>v===q.field))q.field=list.find(([v])=>s===S&&v==='4')?.[0]||list[0]?.[0];
 const geo=[C,S].includes(s)&&q.field==='3';if(!geo&&q.op==='geometry')q.op='set';
 const labels=[...new Set(base.by[s].map(o=>d.tags.get(keyOf(o))).filter(Boolean))];
 get('side').innerHTML=title('在地图中查找|Find on map')+
    field('对象|Objects',choose('group',secs.map(k=>[k,nm(k)+'  ·  '+base.by[k].length]),s))+
    field('查询项|Find by',choose('column',tests,q.column))+
    row(choose('test',operations,q.test),input('value',q.value,'text','autocomplete="off" placeholder="'+T('比较值|Compare with')+'" '+(q.test==='all'?'disabled':'')))+
    (labels.length?field('同时匹配标签|Also match tag',choose('tags',[['',T('所有标签|All tags')],...labels.map(k=>[k,k])],q.tag)):'')+
    field('圈选依据|Region test',choose('rule',[['intersect',T('相交或位于区域内|Intersects or lies inside')],['center',T('地图标注中心在区域内|Map marker inside')]],q.rule))+
    '<div id="m7result"></div>'+
    (list.length?'<details id="m7edit" '+(d.edit?'open':'')+'><summary>'+icon('sliders-horizontal')+T('批量编辑匹配项|Edit matching objects')+'</summary>'+
      field('更新项|Edit field',choose('field',list,q.field))+
      row(choose('op',[['set',T('替换为|Set to')],['mul',T('乘以|Multiply by')],['add',T('加上|Add')],...(geo?[['geometry',T('据图重算|From geometry')]]:[])],q.op),
          input('arg',q.arg,'text','inputmode="decimal" placeholder="'+T('输入数字|Number')+'" '+(q.op==='geometry'?'disabled':'')))+
      (q.op==='geometry'?note('按完整平面坐标计算，含管段折点。将覆盖原参数，不计算高差。经纬度或单位不明时停用。|Uses planar coordinates and all link bends. Overwrites the model property. Requires projected units.'):'')+
      note('不校验工程合理性。写入后清除旧结果，Ctrl+Z 可撤销这一次修改。|Check design limits separately. Writing clears results. Ctrl+Z undoes this edit.')+
      row(tag('preview','预览差异|Preview changes','list-checks'),tag('commit','确认写入|Write values','check','primary'))+'</details>':'')+
    '<div id="m7rows"></div><div id="m7pages"></div>'+row(tag('remove7','移除匹配对象…|Remove matches…'))+'<div id="m7safety"></div>';
 window.MapTools7?.relatedEditor(d);
 hook('remove7',()=>{
    if(!d.hits.length)fail('未匹配对象。|No matches.')
    const snapshot=[...d.hits],serial=d.serial
    removeMany(Inp.parse(source),snapshot)
    get('safety').innerHTML='<p>'+T('将从当前模型移除以下对象及附属记录，Ctrl+Z 可撤销。|Remove these objects and related records. Undo with Ctrl+Z.')+'</p><strong>'+E(nm(s))+' · '+snapshot.length+'</strong><p style="overflow-wrap:anywhere;max-height:96px;overflow:auto">'+E(snapshot.map(o=>o.id).join(', '))+'</p>'+row(tag('erase7','确认移除|Confirm removal'))
    hook('erase7',()=>{
      if(serial!==d.serial)fail('筛选已变，请重新确认。|Filter changed. Review again.')
      commit(m=>removeMany(m,snapshot))
    })
    get('safety').scrollIntoView({block:'nearest'})
 });
 if(get('edit'))get('edit').ontoggle=e=>{if(!D||!e.target.isConnected)return;d.edit=e.target.open;if(!d.edit)clearPatch()};
 listen('group',v=>{Object.assign(q,{group:v,column:'0',test:'all',tag:'',value:'',op:'set',arg:'',field:null});d.focus=null;renderQuery()});
 listen('column',v=>{Object.assign(q,{column:v,test:'all',value:''});renderQuery()});
 listen('test',v=>{q.test=v;get('value').disabled=v==='all';query()});
 for(const k of ['rule','value','tags'])listen(k,v=>{q[k==='tags'?'tag':k]=v;query()});
 listen('field',v=>{q.field=v;q.arg='';renderQuery()});
 listen('op',v=>{q.op=v;q.arg='';renderQuery()});
 listen('arg',v=>{q.arg=v;clearPatch()});
 hook('preview',()=>{
   d.patch=changes(model,base,d.hits,s,q.field,q.op,q.arg);
   d.offset=0;get('commit').disabled=false;drawList();message(T('请核对全部匹配项的原值和新值。|Review old and new values for all matches.'));
 });
 hook('commit',()=>{
   if(!d.patch)return;
   commit(m=>{if(!applyChanges(m,d.patch))fail('数值未变。|No values changed.')})
 });
 query()
}
function clearPatch(){
 if(!D)return;
 const before=D.patch;D.patch=null;if(get('commit'))get('commit').disabled=true;
 if(before&&get('rows'))drawList()
}
function query(){
 if(D.tab==='delete')return MapTools7.removePanel(D);
 const d=D,q=d.filter,{group:s,column:k,test,value,rule,tag}=q,objs=access().base.by[s]||[];
 if(!get('rows')||!objs.length)return;
 const kind=objs[0].t,result=k.startsWith('v'),token=++d.serial;
 if(get('safety'))get('safety').replaceChildren();if(get('relatedDiff'))d.clearRelated?.()
 clearPatch();d.offset=0;d.hits=[];d.read=()=>'';d.highlight=false;d.focus=null;
 get('region').textContent=regionNote();get('clear').disabled=!d.ring;
 get('rows').innerHTML=get('result').innerHTML=get('pages').innerHTML='';
 if(get('preview'))get('preview').disabled=true;draw();
 if(test!=='all'&&!String(value).trim()){message(T('请输入待比较的值。|Enter a comparison value.'));return}
 if(!['all','has','is','not'].includes(test)&&!finite(value)){message(T('比较值需要是数字。|Use a numeric comparison value.'),true);return}
 const doQuery=values=>{
   if(D!==d||token!==d.serial||d.tab!=='query')return;
   const saved=new Map(Object.entries(values||{}).map(([id,v])=>[upper(id),v]));
   const read=o=>result?saved.get(upper(o.id)):k==='tag'?d.tags.get(keyOf(o)):k==='node'?o.r[1]+' → '+o.r[2]:short(o.r[+k]);
   if(d.ring&&objs.reduce((n,o)=>n+o.pts.length,0)*d.ring.length>1.8e7&&rule!=='center')fail('边界过密，请改用中心筛选或简化圈选。|Use marker selection or a simpler region.');
   const hits=objs.filter(o=>{
      if(tag&&!same(d.tags.get(keyOf(o)),tag))return false;
      if(!within(o,d.ring,rule))return false;
      if(k==='node'&&test==='not')return o.r.slice(1,3).every(v=>compare(v,test,value));
      if(k==='node')return o.r.slice(1,3).some(v=>compare(v,test,value));
      return compare(read(o),test,value)
   });
   d.hits=hits;d.read=read;d.highlight=!!d.all||!!d.ring||!!tag||test!=='all'||result;d.focus=null;
   const stamp=result?new Date(Date.parse(meta.start+'Z')+1000*cart.index*meta.step).toISOString().slice(0,19).replace('T',' '):'';
   const missing=hits.filter(o=>!o.center).length;
   get('result').innerHTML=row('<b>'+T('匹配 |Matches ')+hits.length+' / '+objs.length+'</b>',tagButton('frame','定位|Fit matches','scan'),tagButton('csv','CSV','download'));
   if(stamp)get('result').insertAdjacentHTML('beforeend','<small>'+stamp+' · '+T('已保存结果|Saved values')+'</small>');
   hook('frame',()=>{const b=box(hits.flatMap(o=>o.pts));if(!b.every(Number.isFinite))fail('无可定位的坐标。|No coordinates to show.');focusBox(b)});
   hook('csv',()=>saveList(s,stamp));
   get('csv').disabled=get('frame').disabled=!hits.length;
   if(get('preview'))get('preview').disabled=!hits.length;
   drawList();draw();message(missing?T('匹配项中缺少定位信息的数量 |Matches without map coordinates ')+missing:
     T('橙线标出筛选对象。点表中编号可定位。|Filtered objects are outlined in orange. Select an ID to locate it.'))
 };
 if(result){
   message(T('正在读取报告时刻…|Reading the report time…'));
   const cacheKey=kind+'/'+cart.index+'/'+k;
   if(d.cache?.key!==cacheKey)d.cache={key:cacheKey,promise:api('slice',{kind,index:cart.index,var:+k.slice(1)})};
   d.cache.promise.then(doQuery).catch(e=>{if(D===d&&d.serial===token){d.cache=null;warn(e)}})
 }else doQuery()
}
const tagButton=tag;
function drawList(){
 const d=D,p=d.patch,k=d.offset,n=d.hits.length,lim=40;
 const rows=d.hits.slice(k,k+lim).map((o,j)=>{
   const v=p?.patch.get(upper(o.id));
   return '<tr><td><button data-m7id="'+(k+j)+'" type="button" title="'+E(o.id)+'">'+E(o.id)+'</button></td><td>'+E(v?v.old:d.read(o)??'—')+'</td>'+(p?'<td>'+E(v?.value)+'</td>':'')+'</tr>'
 });
 get('rows').innerHTML='<table><thead><tr><th>ID</th><th>'+E(p?T('原值|Before'):get('column').selectedOptions[0].textContent)+'</th>'+(p?'<th>'+T('新值|After')+'</th>':'')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>';
 get('rows').scrollTop=0;
 get('rows').onclick=e=>{
    const el=e.target.closest('[data-m7id]');if(!el)return;
    const o=d.hits[+el.dataset.m7id];d.focus=o;
    if(!o.center){message(T('此项缺少地图坐标。|No map coordinates.'),true);return}
    Object.assign(access().view,{x:o.center[0],y:o.center[1]});d.highlight=true;draw();
    get('inspect').disabled=false;get('inspect').title=nm(o.s)+' · '+o.id;
 };
 get('inspect').disabled=!d.focus;
 get('pages').innerHTML=n>lim?row(tag('prev','上页|Previous'),'<small>'+(k+1)+' – '+Math.min(n,k+lim)+' / '+n+'</small>',tag('next','下页|Next')):'';
 if(n>lim){
    get('prev').disabled=!k;get('next').disabled=k+lim>=n;
    hook('prev',()=>{d.offset-=lim;drawList()});hook('next',()=>{d.offset+=lim;drawList()})
 }
}
async function saveList(s,stamp){
 const d=D,field=get('column').selectedOptions[0].textContent;
 const encode=v=>{
   const a=String(v??'');
   return '"'+(!finite(a)&&/^[\s]*[=@+\-]/.test(a)?"'":'')+a.replaceAll('"','""')+'"'
 };
 const csv=[['Section','ID',field,'Report time','X','Y','Map unit','Tag'],...d.hits.map(o=>[s,o.id,d.read(o),stamp,...(o.center||['','']),d.u.u,d.tags.get(keyOf(o))])].map(r=>r.map(encode).join(',')).join('\r\n');
 if(await api('saveText',{name:'Map-query.csv',ext:'csv',text:csv})&&D===d)message(T('已导出所有匹配项。坐标为图上标注中心。|Matches exported with map marker coordinates.'))
}
function renderStyle(){
 const st=D.style||=defaults(),a=access();
 const thematic=meta?.vars[cart.kind]?.[cart.variable];
 if(st.boundTo&&st.boundTo!==(st.theme==='impervious'||!thematic?'impervious':cart.kind+'/'+cart.variable+'/'+thematic.unit)){st.cuts='';st.bounds=null}
 const checks=[
 ['nodes','节点编号|Node IDs'],['subs','汇水区编号|Catchment IDs'],['gages','雨量计编号|Gage IDs'],['notes','地图文字|Map labels'],
 ['proportional','符号按绝对值缩放|Size by magnitude'],['scale','比例尺|Scale bar'],['frame','图例边框|Legend frame']
 ];
 const control=k=>k==='zoom'?'notationZoom':k;
 const range=(id,l,min,max,step=1)=>field(l,row(input(control(id),st[id],'range','min="'+min+'" max="'+max+'" step="'+step+'"'),'<output>'+st[id]+'</output>'));
 const layers=[['areas','汇水区|Catchments'],['links','管段|Links'],['points','节点|Nodes'],['gages','雨量计|Rain gages'],['background','背景图片|Backdrop'],['time','显示时间|Time legend'],['drain','出流连线|Outlet lines'],['pipes','管段编号|Link IDs'],['labels','名称与文字|Names and text'],['values','结果数值|Result values']];
 get('side').innerHTML=title('图层与标注|Layers & notation')+'<div class="m7checks">'+
   layers.map(([k,l])=>check('vis'+k,l,a.show[k])).join('')+checks.map(([k,l])=>check(k,l,st[k])).join('')+'</div>'+
   title('颜色与分级|Colours & classes')+
   field('专题|Theme',choose('theme',[['auto',T('结果可用时按结果|Results when available')],['impervious',T('汇水区不透水率|Impervious area %')]],st.theme))+
   field('色带|Ramp',choose('cmap',[['auto',T('自定|Custom')],['0',T('蓝绿|Coastal')],['1',T('黄红|Ember')],['2',T('蓝橙|Diverging')],['3',T('草木|Woodland')]],st.cmap))+
   row(...st.colors.map((v,i)=>input('c'+i,v,'color','aria-label="'+T('第 |Colour ')+(i+1)+'"')))+
   row(check('reverse','反转色带|Reverse colours',st.reverse),tag('auto','自动分级|Auto-scale'))+
   field('5 个分界值|5 breaks',input('cuts',st.cuts,'text','placeholder="10, 25, 50, 75, 90"'))+
   note('留空自动等距。等于阈值归上一档。手动阈值仅用于当前主题变量。|Blank uses equal intervals. A break starts the higher class. Manual breaks apply to this variable only.')+
   title('符号与底色|Symbols & paper')+
   field('底色|Paper',choose('paper',[['grid',T('网格|Grid')],['#ffffff',T('白色|White')],['#f9f6ec',T('暖白|Warm white')],['#e1e8ef',T('冷灰|Cool grey')]],st.paper))+
   field('填充|Area fill',choose('fill',[['solid',T('实色|Solid')],['clear',T('无填充|Clear')],['diagonal',T('斜纹|Diagonal')],['cross',T('网纹|Cross hatch')]],st.fill))+
   field('流向箭头|Arrows',choose('arrows',[['filled',T('实心|Filled')],['open',T('开口|Open')],['fancy',T('燕尾|Fancy')],['none',T('隐藏|None')]],st.arrows))+
   range('opacity','面不透明度 %|Opacity %',0,100)+range('border','面边宽|Area outline',0,5,.25)+range('pipe','管段线宽|Link width',1,9,.5)+
   range('radius','节点半径|Node radius',2,12)+range('arrow','箭头大小|Arrow size',4,22)+range('font','字号|Font size',4,19)+range('zoom','编号起显 %|Show IDs at %',0,10000,25)+
   tag('defaults','恢复原始地图显示|Restore original display','undo');
 for(const [k]of checks)listen(k,v=>{st[k]=v;draw()});
 for(const [k]of layers)listen('vis'+k,v=>{a.show[k]=v;draw()});
 for(const k of ['opacity','border','pipe','radius','arrow','font','zoom'])listen(control(k),(v,el)=>{st[k]=+v;el.nextElementSibling.value=v;draw()});
 for(const k of ['fill','paper','arrows','reverse'])listen(k,v=>{st[k]=v;draw()});
 listen('theme',v=>{st.theme=v;st.bounds=null;st.cuts='';get('cuts').value='';D.issue='';draw()});
 listen('cmap',v=>{st.cmap=v;if(v!=='auto'){st.colors=[...palettes[+v]];st.colors.forEach((c,i)=>get('c'+i).value=c)}draw()});
 st.colors.forEach((_,i)=>listen('c'+i,v=>{st.colors[i]=v;st.cmap=get('cmap').value='auto';draw()}));
 function setCuts(v){
   try{
     const arr=breaks(v);st.cuts=v;st.bounds=arr;
     const data=meta?.vars[cart.kind]?.[cart.variable];
     st.boundTo=st.theme==='impervious'||!data?'impervious':cart.kind+'/'+cart.variable+'/'+data.unit;
     D.issue='';message(T('已更新图例。|Legend updated.'));draw()
   }catch(e){D.issue=e.message;warn(e)}
 }
 listen('cuts',setCuts);hook('auto',()=>{get('cuts').value='';setCuts('')});
 hook('defaults',()=>{
   Object.assign(a.show,{labels:true,areas:true,points:true,links:true,drain:true,values:true,pipes:false});
   window.MapTools7?.restore(D);D.style=null;D.restore=true;D.issue='';tab('query')
 });
 D.restore=false;window.MapTools7?.stylePanel(D);draw()
}
const bgBox=v=>v?[v.x,v.y,v.x+v.w,v.y+v.h]:null;
function boxFields(b){
 return ['X min','Y min','X max','Y max'].map((l,i)=>field(l,input('b'+i,b&&finite(b[i])?fixed(+b[i]):'','number','step="any"'))).join('')
}
function getBox(){
 const values=[0,1,2,3].map(i=>val('b'+i));if(!validBox(values))fail('左下角坐标必须小于右上角坐标。|Lower-left coordinates must be less than the upper-right pair.');
 return values.map(Number)
}
function showBox(b=bgBox(access().bg)){
 if(!b||!get('b0'))return;
 b.forEach((n,i)=>get('b'+i).value=fixed(n));
 const bg=access().bg;
 if(get('world')&&bg?.world){
   const [a,d,c,e,x,y]=bg.world,w=bg.px,h=bg.py;
   get('world').value=[a/w,d/w,c/h,e/h,x+(a/w+c/h)/2,y+(d/w+e/h)/2].map(fixed).join('\n')
 }
}
function renderImage(){
 const d=D,a=access(),v=a.bg,b=bgBox(v),saved=model.rows('BACKDROP').find(r=>same(r[0],'DIMENSIONS'))?.slice(1).map(Number);
 get('side').innerHTML=title('本次会话的底图|Session backdrop')+row(tag('load',v?'更换图片|Replace image':'选择图片|Load image','image','primary'),v?tag('drop','移除|Remove','x'):'')+
  note('临时选图不会自动写入 INP。底图和地图须采用同一坐标系。|Temporary images do not update INP. Use the map CRS. No reprojection.')+
  (v?field('不透明度 %|Opacity %',input('alpha',v.alpha*100,'range','min="0" max="100"'))+
  row(tag('move','拖动底图|Drag image','move'),tag('viewBg','全览底图|Fit image','scan'))+
  title('外框坐标|Image bounds')+boxFields(b)+
  row(tag('bounds','用图形范围|Use objects'),validBox(saved)?tag('fromInp','用底图记录|Use INP extent'):'',tag('setBox','按矩形定位|Set extent','','primary'))+
  note('矩形定位沿 X、Y 轴拉伸，会清除旋转和倾斜。|Setting a rectangle stretches the image to its bounds and clears rotation and skew.')+
  title('世界文件|World file')+
  '<textarea id="m7world" spellcheck="false" rows="6" aria-label="A D B E C F" placeholder="A&#10;D&#10;B&#10;E&#10;C&#10;F"></textarea>'+
  '<input id="m7file" type="file" accept=".pgw,.jgw,.tfw,.wld,.bpw,.pngw,.jpgw,.txt" hidden>'+
  row(tag('worldPick','读入文本|Read file','folder-open'),tag('align','应用六参数|Apply transform','','primary'))+
  note('每行一值，顺序 A D B E C F。C、F 为左上像素中心。支持旋转与倾斜。|Use A D B E C F, one per line. C and F locate the upper-left pixel centre. Rotation and skew are supported.'):'');
 showBox();window.MapTools7?.imagePanel(d,saved);
 hook('load',async()=>{
    const src=await api('background');if(!src||D!==d||d.tab!=='image')return;
    if(!/^data:image\/(?:png|jpg|jpeg|bmp);base64,[a-z0-9+/=]+$/i.test(src))fail('仅支持 PNG、JPEG 或 BMP。|Choose PNG, JPEG or BMP.');
    const image=new Image();image.src=src;await image.decode();
    if(D!==d||d.tab!=='image')return;
    const px=image.naturalWidth,py=image.naturalHeight;
    if(px*py>64000000||!px||!py)fail('图片像素超限或为空。|Image is empty or exceeds 64 megapixels.');
    const [x,y,X,Y]=a.base.bounds,scale=Math.max((X-x)/px,(Y-y)/py,1e-9);
    a.setBg({x:(x+X-px*scale)/2,y:(y+Y-py*scale)/2,w:px*scale,h:py*scale,src,alpha:.6,px,py});
    renderImage();message(T('已按模型范围初放，请校正外框或使用世界文件。|Initial fit only. Set bounds or supply a world file.'))
 });
 hook('drop',()=>{mode('pan');a.setBg(null);renderImage()});
 listen('alpha',v=>a.setBg({...access().bg,alpha:+v/100}));
 hook('move',()=>mode(D.tool==='move'?'pan':'move'));
 hook('viewBg',()=>focusBox(bgBox(access().bg)));
 hook('bounds',()=>showBox(a.base.bounds));hook('fromInp',()=>showBox(saved));
 function locate(b,m,px,py){
    const [x,y,X,Y]=b;mode('pan');
    a.setBg({...access().bg,x,y,w:X-x,h:Y-y,world:m,px,py});focusBox(b);renderImage()
 }
 hook('setBox',()=>locate(getBox(),null,v.px,v.py));
 hook('worldPick',()=>get('file').click());
 hook('file',async el=>{
   const f=el.files[0];if(!f)return;if(f.size>8192)fail('请选择小于 8 KB 的六行文本。|Choose a six-line text file under 8 KB.');
   const s=await f.text();if(D===d&&d.tab==='image')get('world').value=s
 },'change');
 hook('align',async()=>{
   const bg=access().bg;let px=bg.px,py=bg.py;
   if(!px||!py){const im=new Image();im.src=bg.src;await im.decode();px=im.naturalWidth;py=im.naturalHeight}
   if(D!==d||d.tab!=='image'||access().bg!==bg)return;
   const x=world(val('world'),px,py);locate(x.bounds,x.m,px,py)
 })
}
function setMap(m,b,unit){
 const rows=m.rows('MAP');
 for(const [key,args]of [['DIMENSIONS',b.map(fixed)],['UNITS',[unit]]]){
   const matched=rows.filter(r=>same(r[0],key));
   if(matched.length>1)fail('地图设置有重复行，请先核对。|Check duplicate map rows.');
   if(matched.length)matched[0].splice(1,matched[0].length-1,...args);else rows.push([key,...args])
 }
 m.setRows('MAP',rows)
}
const units7=units;
function renderExtent(){
 const unitsForMap=units7, d=D,a=access(),curr=mapEntry(model,'DIMENSIONS'),units=[['Meters',T('米|Metres')],['Feet',T('英尺|Feet')],['Degrees',T('经纬度|Degrees')],['None',T('未定义|None')]];
 d.dims=validBox(curr)?curr.map(Number):a.base.bounds;
 get('side').innerHTML=title('项目地图范围|Map dimensions')+boxFields(d.dims)+
    field('地图单位|Map units',choose('units',units,units.find(([v])=>same(v,d.u.unit))?.[0]||'None'))+
    row(tag('bounds','按对象|Use objects'),a.bg?tag('fromImg','按底图|Use image'):'',tag('viewBox','预览范围|Preview','scan'))+
    note('地图范围与单位写入 [MAP]。仅修改坐标说明，不投影、不缩放对象，也不改管长或面积。|Writes the [MAP] metadata only. Does not transform coordinates or change hydraulic lengths and areas.')+
    note('若需重算，先确认投影单位，再到「查询与编辑」选择管长或面积，按图形逐组检查和写入。|To recalculate lengths or areas, confirm projected units first, then review each group in Query & edit.')+
    tag('writeBox','写入 INP 并关闭|Write MAP & close','check','primary');
 const preview=b=>{d.dims=b;showBox(b);draw()};
 hook('bounds',()=>preview(a.base.bounds));hook('fromImg',()=>preview(bgBox(a.bg)));
 hook('viewBox',()=>{d.dims=getBox();focusBox(d.dims)});
 for(let i=0;i<4;i++)listen('b'+i,()=>{d.dims=[0,1,2,3].map(k=>val('b'+k));draw()});
 hook('writeBox',()=>{const b=getBox(),unit=val('units');commit(m=>{setMap(m,b,unit);if(!unitsForMap(m).ratio)cart.autoLength=false})});window.MapTools7?.extent(D)
}
function labelWrite(m,index,text,x,y){
 if(!finite(x)||!finite(y)||Math.abs(+x)>=1e16||Math.abs(+y)>=1e16)fail('标注坐标无效。|Invalid label coordinates.');
 const content=text.trim();
 if(!content||content.length>100||/[";\x00-\x1f]/.test(content))fail('输入 1 至 100 字，不能有双引号或分号。|Use 1–100 characters without quotation marks or semicolons.');
 const rows=m.rows('LABELS'),values=[fixed(+x),fixed(+y),'"'+content+'"'];
 if(index==='new')rows.push([...values,'""','"Arial"','10','0','0']);else rows[+index].splice(0,3,...values);
 m.setRows('LABELS',rows)
}
function renderLabel(){
 const d=D,labels=model.rows('LABELS');
 get('side').innerHTML=title('地图文字|Map labels')+
   field('标注|Label',choose('notesList',[['new',T('新增文字|New label')],...labels.map((r,i)=>[String(i),(i+1)+' · '+short(r[2])])],'new'))+
   field('内容|Text',input('noteText','','text','maxlength="100"'))+
   field('X',input('lx','','number','step="any"'))+field('Y',input('ly','','number','step="any"'))+
   row(tag('pin','点图定位|Pick on map','map-pin'),tag('writeNote','写入并关闭|Write & close','check','primary'))+
   note('红点标出文字坐标，保存时保留旧标注的附加列。可在模型数据的 LABELS 表检查字体和锚点。|Red marks the text coordinate. Existing extra fields are preserved. Check font and anchor in Model data → LABELS.');
 const changed=()=>{d.text=val('noteText');d.anchor=finite(val('lx'))&&finite(val('ly'))?[+val('lx'),+val('ly')]:null;draw()};
 for(const k of ['noteText','lx','ly'])listen(k,changed);
 listen('notesList',v=>{const [x,y,t]=labels[+v]||['','',''];get('lx').value=x;get('ly').value=y;get('noteText').value=short(t);changed();if(d.anchor)focusBox([...d.anchor,...d.anchor])});
 hook('pin',()=>mode('pin'));hook('writeNote',()=>commit(m=>labelWrite(m,val('notesList'),val('noteText'),val('lx'),val('ly'))));changed();mode('pin');window.MapTools7?.labelPanel(d,labels)
}
function tab(next){
 if(!D)return;
 if(D.issue&&next!==D.tab){message(D.issue,true);return}
 D.tab=next;D.serial++;D.patch=null;mode('pan');
 for(const t of modes){get('tab'+t).classList.toggle('current',next===t);get('tab'+t).setAttribute('aria-pressed',String(next===t))}
 for(const k of ['rect','poly','clear','inspect'])get(k).hidden=next!=='query'&&(next!=='delete'||k==='inspect');
 get('region').textContent=['delete','query'].includes(next)?regionNote():T('地图单位 |Map units ')+D.u.u;
 get('side').scrollTop=0;get('inspect').disabled=true;
 message(T('应用视图仅作用于当前会话。写入 INP 会清空旧结果。|View settings last this session. INP edits clear old results.'));
 ({query:renderQuery,style:renderStyle,image:renderImage,extent:renderExtent,label:renderLabel,legend:()=>MapTools7.legend(D),delete:()=>MapTools7.removePanel(D)})[next]();draw()
}
function commit(mutator){
 if(!D||model!==D.model||source!==D.source||meta!==D.meta||running)fail('项目已变，请重新打开地图工作台。|Project changed. Reopen Map studio.');
 const copy=Inp.parse(source);mutator(copy);
 const text=copy.text();if(text===source)fail('内容未改变。|No changes to write.');
 close(true);edit(text,true);toast(T('已写入当前模型。请检查并重新模拟。|Updated the model. Check it and run again.'))
}
function close(apply=false,inspect=false){
 const d=D;if(!d)return;
 if(apply&&d.issue)fail(d.issue);
 const a=access(),dlg=d.dlg;
 D=null;d.events.abort();
 d.home.insertBefore(d.stage,d.next);dlg.close();dlg.oncancel=null;dlg.replaceChildren();dlg.classList.remove('m7');dlg.removeAttribute('aria-label');
 if(!apply){
   Object.assign(a.view,d.originalView);
   for(const k in a.show)delete a.show[k];
   Object.assign(a.show,d.originalLayers);a.setBg(d.originalBg,false)
 }else{
   style=d.style;window.MapTools7?.accept(d);draw()
 }
 if(inspect&&d.focus)a.select(d.focus,true);
 d.trigger?.focus?.()
}
function open(){
 if(D||running||!model||document.querySelector('dialog[open]'))return false;
 if(page!=='map')navigate('map');
 if(document.getElementById('applyProps')?.classList.contains('pending'))document.getElementById('applyProps').click();
 if(!cart.access7||!document.getElementById('network')){toast(T('请先切换到管网地图。|Switch to the network map first.'),true);return}
 cart.tool('select');const a=access();a.pause();
 const dlg=document.getElementById('dialog'),stage=document.getElementById('stage'),u=units(model);
 const current=a.sel?.s||([S,C,'JUNCTIONS',...Object.keys(a.base.by)].find(s=>a.base.by[s]?.length))||S;
 const d=D={dlg,stage,model,source,meta,home:stage.parentNode,next:stage.nextSibling,events:new AbortController(),
  originalView:{...a.view},originalLayers:{...a.show},originalBg:a.bg,trigger:document.activeElement,
  tab:'query',ring:null,serial:0,hits:[],u,tags:tags(model),style:style?{...style,colors:[...style.colors]}:null,
  filter:{group:current,column:'0',test:'all',value:'',rule:'intersect',tag:'',field:null,op:'set',arg:''}};
 dlg.classList.add('m7');dlg.setAttribute('aria-label',T('地图工作台|Map studio'));
 try{
   window.MapTools7?.begin(d);
   if(window.MapTools7&&!modes.includes('legend'))modes.push('legend','delete');
   const names=['查询与编辑|Query & edit','显示选项|Display','底图定位|Backdrop','地图范围|Extent','文字|Labels','图例|Legends','分组删除|Group removal'];
   dlg.innerHTML='<header>'+icon('layers')+'<strong>'+T('地图工作台|Map studio')+'</strong><span class="m7name">'+E(name)+'</span><nav>'+
    modes.map((k,i)=>tag('tab'+k,names[i])).join('')+'</nav></header><div class="m7body"><section class="m7map">'+
    '<div class="m7tools">'+tag('pan','平移|Pan','move')+tag('rect','框选|Box','square')+tag('poly','圈选|Polygon','pentagon')+
    tag('back','退一点|Back','undo')+tag('done','闭合|Close ring','check')+tag('clear','取消圈选|Clear region','x')+
    '<span class="m7spacer"></span><b id="m7zoom"></b>'+tag('fit','全图|Fit all','scan')+'</div>'+
    '<div id="m7host"></div><div class="m7coords"><span id="m7region"></span><span id="m7loc"></span></div></section>'+
    '<aside id="m7side"></aside></div><footer><div id="m7status" role="status"></div>'+
    tag('inspect','查看属性|Inspect','panel-right-open')+tag('cancel','取消|Cancel')+tag('apply','应用视图|Apply view','check','primary')+'</footer>';
   get('host').append(stage);stage.insertAdjacentHTML('beforeend','<div class="m7tip" id="m7tip" hidden></div>');
   d.events.signal.addEventListener('abort',()=>stage.querySelector('#m7tip')?.remove(),{once:true});
   dlg.oncancel=e=>{e.preventDefault();if(d.tool!=='pan')mode('pan');else close()};
   dlg.addEventListener('close',()=>{if(D===d&&!dlg.open)close()},{signal:d.events.signal});
   dlg.addEventListener('keydown',e=>{
      if(e.key==='Enter'&&d.tool==='poly'&&d.sketch?.length>=3&&!e.target.matches('input,select,textarea')){e.preventDefault();guard(()=>finish([...d.sketch]))}
   },{signal:d.events.signal});
   dlg.showModal();
   for(const k of modes)hook('tab'+k,()=>tab(k));
   for(const k of ['pan','rect','poly'])hook(k,()=>mode(k));
   hook('fit',()=>a.fit());hook('done',()=>finish([...(d.sketch||[])]));hook('back',()=>{d.sketch?.pop();draw()});
   hook('clear',()=>{D.ring=null;D.all=false;mode('pan');query()});
   hook('cancel',()=>close());hook('apply',()=>close(true));hook('inspect',()=>close(true,true));
   wire(document.getElementById('network'),d.events.signal);tab('query');return true
 }catch(e){close();toast(e.message,true);return false}
}
function reset(){if(D)close();style=null;window.MapTools7?.reset()}
window.Flow7Map={open,paint,reset,units,setAuto,removeMany,route:n=>window.MapTools7.route(+n),
 kit:{get D(){return D},get style(){return D?D.style:style},setStyle(v){style=v},T,E,upper,same,finite,fixed,fmt,fail,short,tag,row,note,title,choose,field,input,check,get,val,hook,listen,
    message,access,draw,mode,tab,query,commit,close,units,setAuto,area,simple,inside,within,keyOf,validBox,bgBox,mapEntry,getBox,setMap,focusBox,
    defaults,renderStyle,renderImage,renderLabel,labelWrite,regionNote,attrs,world,box,len}};
})();
