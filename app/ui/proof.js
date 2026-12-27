'use strict';
(()=>{
const $=id=>document.getElementById(id);
const data=JSON.parse($('data').textContent), {cards,tables,geometry,curves}=data;
const node=(tag,text,cls)=>{const el=document.createElement(tag);if(text!=null)el.textContent=text;if(cls)el.className=cls;return el};
const svg=(tag,attrs)=>{const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const k of Object.keys(attrs))el.setAttribute(k,attrs[k]);return el};
const get=(obj,id)=>Object.hasOwn(obj,id)?obj[id]:null;
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(x,hi));
const stage=$('stage'),dialog=$('dialog'),drawer=$('drawer'),inside=$('inside');
const values=new Map(Object.entries(tables).map(([k,t])=>[k,new Map(t.rows)]));
let en=Number(data.lang==='en'),idx=['A1','11','10','09','08'].map(k=>cards.findIndex(c=>c.no===k)).find(i=>i>=0)??0;
let crop=false,reading='series',station=0;
let alt=-1,scale=1,dx=0,dy=0,drag=null,chosen=null,sample=-1,figures=[],hits=[];
const t=(zh,eng)=>en?eng:zh, active=()=>cards[idx],table=()=>tables[active().key];
const coords=t=>geometry[t.layout||t.kind];
const rainTable=tbl=>tbl?.kind==='date'||tbl?.kind==='hour';
const timePage=()=>curves&&['07','08','11'].includes(active().no);
const unit=(v,u)=>v==null?'—':(v!==0&&Math.abs(v)<.001?v.toPrecision(3):v.toLocaleString(en?'en-US':'zh-CN',{maximumFractionDigits:3}))+(u?' '+u:'');
function label(id,str){$(id).title=str;$(id).setAttribute('aria-label',str)}
function chrome(){
 document.documentElement.lang=t('zh-CN','en');
 document.title=data.name+' · Flowline';
 $('lang').textContent=t('English','中文');$('help').textContent=t('读图帮助','Guide');
 $('list').textContent='☰';label('list',t('图纸目录','Contents'));
 $('project').textContent=data.name;$('scenario').textContent=data.scenario;
 for(const [id,zh,eng] of [['prev','上一张','Previous sheet'],['next','下一张','Next sheet'],['fit','适合窗口','Fit to window'],['minus','缩小','Zoom out'],['plus','放大','Zoom in'],['close','收起数据','Hide details'],['back','关闭','Close']])label(id,t(zh,eng));
 $('meta').replaceChildren(node('b',t('离线审图','Offline viewer')+'  ·  '+cards.length+t(' 张',' sheets')),
    node('div',data.records?data.records+t(' 个报告时刻',' report steps')+'  ·  '+data.flow:t('输入资料','Input only')),
    node('div','INP   '+data.model.slice(0,12)));
 $('files').textContent=t('打开原件  ↗','Files  ↗');
 $('nav').replaceChildren();let last;
 for(const [i,c] of cards.entries()){
   const group=['A1','3D'].includes(c.no)?t('场地模型','Site model'):c.no<'04'?t('现状与边界','Site conditions'):c.no<'09'?t('系统响应','System response'):['10','11'].includes(c.no)?t('气候背景','Climate'):t('设计图纸','Design');
   if(group!==last)$('nav').append(node('h3',group));last=group;
   const b=node('button');b.append(node('span',c.no),c.title[en]);b.onclick=()=>go(i);$('nav').append(b);
 }
}
function navigation(){
 const c=active();
 $('title').textContent=c.title[en];$('title').title=c.title[en];$('counter').textContent=(idx+1)+' / '+cards.length;
 $('caption').textContent=c.caption[en];$('desc').textContent=c.desc[en];$('files').hidden=!c.links.length;
 $('prev').disabled=idx===0;$('next').disabled=idx===cards.length-1;
 $('detail').hidden=!(table()||timePage());$('detail').textContent=active().no==='11'?t('雨量','Rainfall'):timePage()?t('时序','Series'):t('查值','Values');
 $('route').hidden=!c.profile;
 $('route').textContent=t('纵剖面','Profile');
 $('map').textContent=rainTable(table())?t('聚焦降水','Rain'):t('聚焦地图','Map');
 $('map').hidden=!table()||!Object.keys(coords(table())).length;
 $('map').setAttribute('aria-pressed',String(crop&&!$('map').hidden));
 label('map',t('在整张图与局部范围之间切换','Focus on the plot or fit the entire sheet'));
 $('compare').hidden=cards.length<2;$('compare').textContent=t('对照','Compare');
 $('compare').setAttribute('aria-pressed',String(alt>=0));
 $('nav').querySelectorAll('button').forEach((b,i)=>{b.setAttribute('aria-current',String(i===idx));b.classList.toggle('other',i===alt);if(i===idx)b.scrollIntoView({block:'nearest'})});
}
function selectMenu(show){document.body.classList.toggle('menu',show);$('list').setAttribute('aria-expanded',String(show))}
function go(i,reset=true){
 selectMenu(false);
 if(i<0||i>=cards.length)return;
 if(i===alt)alt=idx;
 idx=i;if(chosen&&(chosen.kind!==table()?.kind||!values.get(active().key)?.has(chosen.id)))chosen=null;
 if(reset){scale=1;dx=dy=0;reading=active().no==='11'?'map':'series'}
 if(!table()||!Object.keys(coords(table())).length)crop=false;
 navigation();inspect(!drawer.hidden);draw();
}
function layout(){
 stage.classList.toggle('large',scale>1);
 for(const f of figures){
  const {clientWidth:w,clientHeight:h}=f.frame;
  const pad=Math.min(24,Math.min(w,h)*.04),height=h-(alt>=0?40:0);
  const {cx,cy,rw,rh}=crop&&f.box?f.box:{cx:.5,cy:.5,rw:1,rh:1};
  const W=Math.max(1,Math.min((w-pad*2)/rw,(height-pad*2)*f.ratio/rh)),H=W/f.ratio;
  const X=Math.max(0,(W*scale*rw-w+pad*2)/2),Y=Math.max(0,(H*scale*rh-height+pad*2)/2);
  const x=w/2-W*scale*cx+clamp(dx*W,-X,X),y=height/2-H*scale*cy+clamp(dy*H,-Y,Y);
  f.surface.style.clipPath=crop&&f.box?f.clip:'';
  Object.assign(f.surface.style,{width:W+'px',height:H+'px',transform:'translate('+x+'px,'+y+'px) scale('+scale+')'});
  Object.assign(f,{cx,cy,w,h:height,W,H,x,y,X,Y});
 }
 $('fit').textContent=scale===1?t('适配','Fit'):Math.round(scale*100)+'%';
 $('minus').disabled=scale===1;$('plus').disabled=scale===12;
}
function zoom(z,f=figures[0],px=f.w/2,py=f.h/2){
 z=clamp(z,1,12);if(z===1)dx=dy=0;
 else{
  const rx=(px-f.x)/(f.W*scale),ry=(py-f.y)/(f.H*scale);
  dx=(px-f.w/2)/f.W+(f.cx-rx)*z;dy=(py-f.h/2)/f.H+(f.cy-ry)*z;
 }
 scale=z;layout();hideTip();
}
function focus(){
 const show=active().profile&&reading==='profile'&&!drawer.hidden;
 stage.classList.toggle('profile',!!show);
 for(const item of hits){
   const picked=show?item.kind==='profile'&&item.id===active().profile.points[station].id:
     item.kind===chosen?.kind&&item.id===chosen.id;
   item.el.classList.toggle('focus',!!picked);
 }
}
function hideTip(){if($('bubble'))$('bubble').hidden=true;for(const v of hits)v.el.classList.remove('hot')}
function overlay(f,c){
 const table=tables[c.key];if(!table)return;
 const g=svg('svg',{class:'overlay',viewBox:'0 0 1680 1188','aria-hidden':'true'});
 const {kind}=table;
 let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
 for(const ps of Object.values(coords(table)))for(const [x,y] of ps){
  x0=Math.min(x,x0);x1=Math.max(x,x1);y0=Math.min(y,y0);y1=Math.max(y,y1);
 }
 if(x1>=x0&&y1>=y0)f.box={cx:(x0+x1)/3360,cy:(y0+y1)/2376,rw:Math.max(.15,(x1-x0+44)/1680),rh:Math.max(.12,(y1-y0+44)/1188)};
 const [left,top,right,bottom]=table.frame||(c.no==='08'?[62,237,962,887]:c.no==='09'?[57,199,1106,785]:c.no==='10'?[49,594,1083,1073]:c.no==='11'?[144,259,1195,390]:[62,194,1116,959]);
 f.clip='inset('+[top/1188,(1680-right)/1680,(1188-bottom)/1188,left/1680].map(v=>(100*v)+'%').join(' ')+')';
 for(const [id,v] of table.rows){
  const p=get(coords(table),id);if(!p)continue;
  const shape=kind==='node'?svg('circle',{cx:p[0][0],cy:p[0][1],r:13}):
   svg('path',{d:'M'+p.join(' L')+(kind!=='link'?' Z':''),class:kind==='link'?'pipe':''});
  if(rainTable(table))shape.classList.add('rain-cell');
  shape.setAttribute('fill','transparent');shape.setAttribute('stroke','transparent');shape.setAttribute('stroke-width',kind==='link'?14:1);
  hits.push({id,kind,el:shape});
  shape.onpointerenter=()=>{
   if(drag)return;
   hits.forEach(h=>{if(h.kind===kind&&h.id===id)h.el.classList.add('hot')});
   $('bubble').textContent=id+' · '+table.metric[en]+'  '+unit(v,table.unit);
  };
  shape.onpointermove=e=>{
   if(drag)return;
   const r=stage.getBoundingClientRect(),b=$('bubble');b.hidden=false;
   b.style.left=Math.max(2,Math.min(e.clientX-r.x+14,r.width-b.offsetWidth-5))+'px';
   b.style.top=Math.max(2,Math.min(e.clientY-r.y+15,r.height-b.offsetHeight-5))+'px';
  };
  shape.onpointerleave=hideTip;shape._pick={id,kind};g.append(shape);
 }
 if(c.profile&&f.index===idx){
  c.profile.points.forEach((pt,i)=>{
   for(const area of ['plan','section']){
    if(!pt[area])continue;
    const marker=svg('circle',{cx:pt[area][0],cy:pt[area][1],r:area==='plan'?15:13,class:'station '+area,stroke:'transparent',fill:'transparent'});
    marker._pick={profile:true,index:i};
    marker.onpointerenter=()=>{
      if(drag)return;
      hits.forEach(h=>{if(h.kind==='profile'&&h.id===pt.id)h.el.classList.add('hot')});
      $('bubble').textContent=pt.id+'  ·  '+unit(pt.distance,c.profile.unit);
    };
    marker.onpointermove=e=>{
      if(drag)return;
      const r=stage.getBoundingClientRect(),b=$('bubble');b.hidden=false;
      b.style.left=Math.max(2,Math.min(e.clientX-r.x+13,r.width-b.offsetWidth-6))+'px';
      b.style.top=Math.max(2,Math.min(e.clientY-r.y+11,r.height-b.offsetHeight-6))+'px';
    };
    marker.onpointerleave=hideTip;
    hits.push({el:marker,kind:'profile',id:pt.id});g.append(marker);
   }
  });
 }
 f.surface.append(g);
}
function pan(f){
 const frame=f.frame;
 frame.addEventListener('wheel',e=>{
  if(e.target.closest('figcaption'))return;
  e.preventDefault();const r=frame.getBoundingClientRect();
  zoom(scale*(e.deltaY<0?1.2:1/1.2),f,e.clientX-r.x,e.clientY-r.y);
 },{passive:false});
 frame.onpointerdown=e=>{
  if(e.button!==0||drag||e.target.closest('figcaption'))return;
  hideTip();frame.setPointerCapture(e.pointerId);
  drag={x:e.clientX,y:e.clientY,id:e.pointerId,dx:clamp(dx,-f.X/f.W,f.X/f.W),dy:clamp(dy,-f.Y/f.H,f.Y/f.H),obj:e.target._pick};
 };
 frame.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId)return;
  const x=e.clientX-drag.x,y=e.clientY-drag.y;
  if(!drag.moved&&Math.hypot(x,y)<5)return;
  drag.moved=true;stage.classList.add('panning');
  dx=drag.dx+x/f.W;dy=drag.dy+y/f.H;layout();
 };
 frame.onpointerup=e=>{
  if(!drag||e.pointerId!==drag.id)return;
  const {moved,obj}=drag;drag=null;stage.classList.remove('panning');
  if(moved)return;
  if(obj){
   if(obj.profile){station=obj.index;reading='profile';inspect(true);return}
   chosen=obj;reading='map';
   if(f.index===alt){go(alt,false)}
   focus();inspect(true);
  }else{
   const r=frame.getBoundingClientRect();zoom(scale>1?1:2,f,e.clientX-r.x,e.clientY-r.y);
  }
 };
 frame.onlostpointercapture=()=>{drag=null;stage.classList.remove('panning')};
}
function draw(){
 hits=[];drag=null;figures=[];stage.replaceChildren();
 stage.classList.toggle('dual',alt>=0);stage.classList.remove('panning');
 for(const index of alt<0?[idx]:[idx,alt]){
  const c=cards[index],frame=node('figure'),surface=node('div',null,'surface'),img=node('img');
  const f={frame,surface,index,ratio:c.no==='A1'?594/841:1680/1188};
  img.alt=c.title[en];img.draggable=false;
  img.onload=()=>{if(img.naturalWidth&&img.naturalHeight){f.ratio=img.naturalWidth/img.naturalHeight;layout()}};
  img.src=c.src;surface.append(img);frame.append(surface);
  figures.push(f);pan(f);overlay(f,c);
  if(alt>=0){
   const caption=node('figcaption'),select=node('select');
   select.setAttribute('aria-label',index===idx?t('主图','Primary'):t('对照图','Reference'));
   cards.forEach((v,j)=>{const o=node('option',v.no+' · '+v.title[en]);o.value=j;o.selected=index===j;select.append(o)});
   select.onchange=()=>{const j=+select.value;if(index===idx)go(j,false);
    else{if(j===idx)idx=alt;alt=j;go(idx,false)}};
   caption.append(node('b',index===idx?'A':'B'),select);frame.append(caption);
  }
  stage.append(frame);
 }
 const tip=node('div');tip.id='bubble';tip.hidden=true;stage.append(tip);
 focus();layout();
}
function paired(parent,name,v,color){
 const line=node('div'),k=node('span',name);if(color)k.style.color=color;
 line.append(k,node('span',v));parent.append(line);
}
function overview(tbl){
 const panel=node('div',null,'inset'),search=node('input'),filters=node('div',null,'filters');
 const count=node('div'),list=node('div',null,'records'),pager=node('div',null,'jump');
 const rain=rainTable(tbl);
 search.type='search';search.placeholder=rain?t('按日期筛选，如 2025-08','Filter by date, e.g. 2025-08'):t('输入对象编号','Filter by ID');search.setAttribute('aria-label',search.placeholder);
 count.id='count';let rev=false,page=0;
 const order=node('button',null,'text');filters.append(search,order);
 const title=tbl.metric[en]+(tbl.unit?'  ·  '+tbl.unit:'');
 const stats=node('div',title,'note');
 if(rain)inside.append(node('div',tbl.kind==='date'?t('按当前输入统计日量。日量均布在 24 小时内，仅作水量初筛。','Daily input spread over 24 h. Use for water-budget screening only.'):
  t('起始时刻为北京时间。数值为后一小时的格点估算。','Interval starts in UTC+8. Values estimate rainfall in the following hour.')+
  (tbl.stride>1?t(' 图上每 '+tbl.stride+' 小时取最大值，表内保留每小时输入。',' Bars show maxima over '+tbl.stride+' hours. The table keeps every hour.'):'')
 ,'note'));
 if(active().no==='12')inside.append(node('div',t('图上定位所属汇水区。数值为该分区内这一类设施的面积合计。','Map highlights host catchments. Values sum this control’s footprint per catchment.'),'note'));
 inside.append(panel,filters,stats,list,count,pager);
 function fill(){
  panel.hidden=chosen==null;panel.replaceChildren();
  if(!chosen)return;
  panel.append(node('b',chosen.id));
  for(const [key,v] of Object.entries(tables)){
   if(v.kind===chosen.kind&&values.get(key).has(chosen.id))paired(panel,v.metric[en],unit(values.get(key).get(chosen.id),v.unit));
  }
  if(!rain&&!get(coords(tbl),chosen.id))panel.append(node('small',t('此对象没有可定位的图形。','No map geometry for this record.')));
 }
 const all=tbl.rows.slice().sort((a,b)=>a[1]==null?b[1]==null?0:1:b[1]==null?-1:b[1]-a[1]);
 function show(){
  const term=search.value.toLowerCase(),rows=term?all.filter(r=>r[0].toLowerCase().includes(term)):all.slice();
  if(rev)rows.reverse();
  order.textContent=rev?t('升序 ↑','Asc ↑'):t('降序 ↓','Desc ↓');
  const first=page*60,n=rows.length;
  if(rain)stats.textContent=title+' · '+t('筛选合计 ','Filtered sum ')+unit(rows.reduce((a,r)=>a+(r[1]??0),0),'mm');
  count.textContent=n?(first+1)+' – '+Math.min(first+60,n)+' / '+n:t('没有匹配编号','No matches');
  list.replaceChildren();pager.replaceChildren();
  for(const [id,v] of rows.slice(first,first+60)){
   const b=node('button');b.append(node('span',id),node('span',unit(v)));
   b.classList.toggle('picked',id===chosen?.id);
   b.onclick=()=>{
    chosen={id,kind:tbl.kind};fill();focus();
    list.querySelector('.picked')?.classList.remove('picked');b.classList.add('picked');
    const poly=get(coords(tbl),id);
    if(poly&&scale>1){
     const center=poly.reduce((a,b)=>[a[0]+b[0],a[1]+b[1]],[0,0]);
     dx=scale*(figures[0].cx-center[0]/poly.length/1680);dy=scale*(figures[0].cy-center[1]/poly.length/1188);layout();
    }
    inside.scrollTop=0;
   };
   list.append(b);
  }
  if(n>60)for(const delta of [-1,1]){
   const b=node('button',delta<0?t('上一组','Back'):t('下一组','Next'),'text');
   b.disabled=delta<0?page===0:first+60>=n;b.onclick=()=>{page+=delta;show();inside.scrollTop=0};pager.append(b);
  }
 }
 search.oninput=()=>{page=0;show()};order.onclick=()=>{rev=!rev;page=0;show()};fill();show();
}
function timeline(){
 const {n,indices,values:traces,flow,start,step}=curves;
 const labels={design:t('当前径流','Runoff'),base:t('基准径流','Baseline'),outfall:t('系统排放','Discharge')};
 const colors={design:'#116c62',base:'#ac482c',outfall:'#415999'};
 const keys=Object.keys(traces).filter(k=>k==='design'||(active().no==='08'?k==='base':k==='outfall'));
 const stamp=i=>new Date(Date.parse(start.replace(' ','T')+'Z')+indices[i]*step*1000).toISOString().slice(0,19).replace('T',' ');
 const N=indices.length,peak={},chart=svg('svg',{viewBox:'0 0 260 128',class:'trace','aria-hidden':'true'});
 let min=0,max=0;
 for(const k of keys)traces[k].forEach((v,i)=>{
  if(v==null)return;
  if(peak[k]==null||v>traces[k][peak[k]])peak[k]=i;
  min=Math.min(min,v);max=Math.max(max,v);
 });
 const x=i=>n===1?130:4+252*indices[i]/(n-1),y=v=>121-111*(v-min)/(max-min||1);
 for(const v of new Set([max,0,min]))chart.append(svg('line',{x1:4,y1:y(v),x2:256,y2:y(v),stroke:'#c1d1c9'}));
 for(const k of keys){
  let path='',code='M';
  traces[k].forEach((v,i)=>{if(v==null){code='M';return}path+=code+x(i).toFixed(3)+' '+y(v).toFixed(3);code='L'});
  chart.append(svg('path',{d:path,fill:'none',stroke:colors[k],'stroke-width':1.7,'stroke-dasharray':k==='base'?'4 2':'none'}));
 }
 const line=svg('line',{x1:0,y1:3,x2:0,y2:126,stroke:'#697f75'});chart.append(line);
 const circles=keys.map(k=>{const point=svg('circle',{r:3.7,fill:colors[k],stroke:'white'});chart.append(point);return point});
 const slider=node('input'),box=node('div',null,'inset'),jumps=node('div',null,'jump');
 slider.type='range';slider.min=0;slider.max=N-1;slider.step=1;slider.setAttribute('aria-label',t('报告时刻','Report time'));
 const at=i=>{
  sample=i;slider.value=i;slider.setAttribute('aria-valuetext',stamp(i));
  box.replaceChildren(node('span',(indices[i]+1)+' / '+n),node('b',stamp(i),'time'));
  line.setAttribute('x1',x(i));line.setAttribute('x2',x(i));
  keys.forEach((k,j)=>{
   const v=traces[k][i];paired(box,labels[k],unit(v,flow),colors[k]);
   circles[j].setAttribute('cx',x(i));circles[j].setAttribute('cy',y(v));circles[j].setAttribute('opacity',v==null?0:1);
  });
 };
 slider.oninput=()=>at(+slider.value);
 function scrub(e){
  const r=chart.getBoundingClientRect(),q=clamp(260*(e.clientX-r.left)/r.width,4,256);
  let lo=0,hi=N-1;
  while(lo<hi){const mid=Math.floor((lo+hi)/2);if(x(mid)<q)lo=mid+1;else hi=mid}
  at(lo>0&&q-x(lo-1)<x(lo)-q?lo-1:lo);
 }
 chart.onpointerdown=e=>{chart.setPointerCapture(e.pointerId);scrub(e)};
 chart.onpointermove=e=>{if(chart.hasPointerCapture(e.pointerId))scrub(e)};
 for(const k of keys){
  if(peak[k]==null)continue;
  const b=node('button',labels[k]+t('峰值',' peak'),'text');b.onclick=()=>at(peak[k]);jumps.append(b);
 }
 inside.append(box,node('div',unit(max,flow),'note'),chart,slider,jumps,
  node('div',t('模型时间，报告间隔 ','Model time. Report step ')+step+' s. '+(n>N?
   t('长序列已保留峰谷抽样。仅显示所选报告时刻的读数。','Overview with local extrema retained. Values are from stored report steps only.'):
   t('峰值按报告时刻统计，并列取最早时刻。','Peaks use the first matching report time.')),'note'));
 at(sample<0?peak.design??0:sample);
}
function sectionInspector(){
 const {unit:u,time,points}=active().profile;
 const panel=node('div',null,'inset'),list=node('div',null,'records');
 const hint=node('div',time?t('橙线为系统径流峰时的水头。','Orange shows hydraulic head at peak system runoff.')+' '+time:
  t('无可显示的同刻水头。','No concurrent head values to show.'),'note');
 inside.append(panel,node('div',t('沿线节点　/　累计管长','Node · Cumulative length')+'  ·  '+u,'note'),list,hint,
   node('p',t('里程按模型管长累计。井顶按井底高程加正的最大深度计算。横纵比例不同。','Distance follows modeled pipe lengths. Junction rim is invert plus positive maximum depth. Horizontal and vertical scales differ.'),'note'));
 function select(i){
   station=i;const pt=points[i];panel.replaceChildren(node('b',pt.id));
   paired(panel,t('里程','Station'),unit(pt.distance,u));
   paired(panel,t('井底高程','Invert'),unit(pt.invert,u));
   paired(panel,t('井顶高程','Rim'),unit(pt.rim,u));
   if(pt.head!=null)paired(panel,t('同刻水头','Head'),unit(pt.head,u),'#a84722');
   if(pt.pipe!=null){
     paired(panel,t('下一段管道','Next conduit'),pt.pipe);
     paired(panel,t('管长','Length'),unit(pt.length,u));
   }
   if(!pt.plan)panel.append(node('p',t('路线的平面坐标不完整。','Plan location not available.'),'note'));
   list.querySelector('.picked')?.classList.remove('picked');list.children[i]?.classList.add('picked');
   focus();
 }
 for(const [i,pt] of points.entries()){
   const b=node('button');b.append(node('span',pt.id),node('span',unit(pt.distance)));
   b.onclick=()=>{select(i);inside.scrollTop=0};list.append(b);
 }
 select(station<points.length?station:0);
}
function inspect(show){
 drawer.hidden=!show||!(table()||timePage());
 document.body.classList.toggle('inspecting',!drawer.hidden);
 const profile=!!active().profile&&reading==='profile'&&!drawer.hidden;
 $('route').setAttribute('aria-pressed',String(profile));
 $('detail').setAttribute('aria-pressed',String(!drawer.hidden&&!profile));inside.replaceChildren();
 focus();
 if(drawer.hidden)return;
 if(profile){
   $('section').textContent=t('纵剖面 · 节点','Profile · Stations');
   sectionInspector();inside.scrollTop=0;return;
 }
 const series=timePage()&&(!table()||reading==='series');
 $('section').textContent=series?t('系统过程线','System response'):table().metric[en];
 if(timePage()&&table()){
  const sw=node('button',series?(rainTable(table())?t('查看小时雨量 →','Hourly rainfall →'):t('查看分区削减率 →','Catchment reduction →')):t('查看系统时序 →','System series →'),'text switch');
  sw.onclick=()=>{reading=series?'map':'series';inspect(true)};inside.append(sw);
 }
 if(series)timeline();else overview(table());
 inside.scrollTop=0;
}
function modal(title,...els){
 dialog.querySelector('b').textContent=title;$('sheet').replaceChildren(...els);dialog.showModal();
}
$('files').onclick=()=>{
 const links=node('div',null,'links');
 for(const [path,zh,eng,frag] of active().links){
  const a=node('a',t(zh,eng));a.href='./'+path+frag;a.title=path;
  if(path.endsWith('.pdf')){a.target='_blank';a.rel='noopener noreferrer'}else a.download=path.split('/').pop();
  links.append(a);
 }
 modal(active().title[en],node('p',t('图纸预览已随本页保存。要打开或下载原件，请保留导出文件夹中的相对路径。','Previews are embedded. To open or download original files, keep the exported folder together.')),links);
};
$('help').onclick=()=>modal(t('离线读图','Reading the sheets'),
 node('p',t('用 ← → 翻页，滚轮以指针为中心缩放。拖动平移，按 0 复位。对照模式下，两张图共用缩放比例，两幅图下方可分别换图。','Use ← → to turn pages. Scroll to zoom at the pointer. Drag to pan, press 0 to fit. Compare two sheets at the same zoom using their two selectors.')),
 node('p',t('在 01–06、08、09、12 图上指向对象，或点“查值”搜索编号。选择对象可关联本次导出的同类指标。09 可用纵剖面定位沿线节点。10 和 11 可按日期筛选雨量。07、08 和 11 可查报告时刻的流量。','Point at a feature on 01–06, 08, 09 or 12 or search its ID in Values. Select it to see related metrics included here. Use Profile to locate stations on 09. Filter rain by date on 10 and 11. Read flow steps on 07, 08 and 11.')),
 node('p',t('语言切换用于目录、说明和交互。印刷图纸保留导出时的语言。图纸和数据可离线阅读，另存的原件需要原文件夹。','The language switch updates the viewer and captions. Plates keep their export language. Previews and values work offline. Original files require the export folder.')));
$('back').onclick=()=>dialog.close();$('list').onclick=()=>selectMenu(!document.body.classList.contains('menu'));
$('lang').onclick=()=>{en=1-en;chrome();go(idx,false)};
$('prev').onclick=()=>go(idx-1);$('next').onclick=()=>go(idx+1);
$('route').onclick=()=>{
 if(!active().profile)return;
 const show=drawer.hidden||reading!=='profile';
 reading='profile';crop=false;zoom(1);navigation();inspect(show);
};
$('detail').onclick=()=>{
 const show=drawer.hidden||reading==='profile';
 if(reading==='profile')reading='map';
 inspect(show);
};$('close').onclick=()=>inspect(false);
$('compare').onclick=()=>{alt=alt>=0?-1:(idx+1)%cards.length;crop=alt>=0&&!!table()&&!!tables[cards[alt].key];go(idx)};
$('map').onclick=()=>{crop=!crop;zoom(1);navigation()};
$('fit').onclick=()=>{crop=false;zoom(1);navigation()};$('plus').onclick=()=>zoom(scale*1.5);$('minus').onclick=()=>zoom(scale/1.5);
document.addEventListener('keydown',e=>{
 if(dialog.open||e.ctrlKey||e.altKey||e.metaKey)return;
 if(e.key==='Escape'){selectMenu(false);inspect(false);return}
 if(e.target.closest('input,select'))return;
 const fn={ArrowRight:()=>go(idx+1),ArrowLeft:()=>go(idx-1),'0':()=>$('fit').click(),'+':()=>zoom(scale*1.5),'-':()=>zoom(scale/1.5)};
 get(fn,e.key)?.();
});
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#toc,#list'))selectMenu(false)});
new ResizeObserver(layout).observe(stage);
chrome();go(idx);
})();
