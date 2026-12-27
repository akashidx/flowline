/* Native map tools. Drafts are local to the Map studio until Apply or one INP transaction. */
window.MapTools7=(()=>{
'use strict';
const K=Flow7Map.kit,{T,E,upper,same,finite,fixed,fmt,fail,short,tag,row,note,title,choose,field,input,check,get,val,hook,listen,
  message,access,draw,mode,tab,query,commit,units,setAuto,simple,inside,within,keyOf,validBox,bgBox,mapEntry,getBox,setMap,focusBox,
  defaults,renderImage,labelWrite,regionNote,attrs,len}=K;
const S='SUBCATCHMENTS',C='CONDUITS',R='RAINGAGES',kinds=['sub','node','link'],all=[...kinds,'time'],
 objLayers=['gages','areas','points','links','labels','background'],
 names={sub:'汇水区|Catchments',node:'节点|Nodes',link:'管段|Links',time:'时间|Time',gage:'雨量计|Rain gages',label:'地图文字|Labels'},
 clone=o=>JSON.parse(JSON.stringify(o)),pref=()=>window.Pro7?.config?.()||{},selected=()=>access().sel;
const swatches=[['#0000ff','#00ffff','#00ff00','#ffff00','#ff0000'],['#d4f0eb','#93d2ca','#42a69c','#187f83','#145061'],
 ['#ffffcc','#a1dab4','#41b6c4','#2c7fb8','#253494'],['#fff2ce','#f7cf79','#eb943e','#c4582b','#892e2e'],
 ['#1e668f','#71b5c7','#e2e9df','#eda773','#b84534'],['#eeeeee','#bdbdbd','#888888','#555555','#222222']];
const ordinary=[25,50,75,100],small=[.01,.05,.1,.5],classic={
 sub:[ordinary,ordinary,[.5,1,5,10],[20,40,60,80],[.00001,25,50,75],small,[.5,1,3,6],small,small,small,small,ordinary,[.1,.2,.3,.4],[.25,.5,.75,1]],
 node:[ordinary,[1,5,10,20],ordinary,[100,1000,10000,100000],ordinary,ordinary,ordinary,[.25,.5,.75,1]],
 link:[[.5,1,2,4],[.001,.005,.01,.1],[0,1,5,10],ordinary,[.5,1,2,4],[.01,.1,1,2],[100,1000,10000,100000],[.25,.5,.75,1],[.25,.5,.75,1]]};
const blank=()=>Object.fromEntries(all.map(k=>[k,{frame:true,show:false,position:null,colors:[...swatches[0]],field:null,axes:{}}]));
let current=blank(),region=null,vertex=null,overview=false,fontCopy,cache=new Map(),cachedResult,grab=null,groupAll=false;
function reset(){stored='';current=blank();region=vertex=cachedResult=grab=null;overview=groupAll=false;cache.clear()}
function begin(d){d.ext=clone(current);d.ring=region;d.all=groupAll}
function accept(d){current=d.ext;region=d.ring;groupAll=d.all}
function restore(d){d.ext=blank();Object.assign(access().show,{time:true,labels:true,gages:true,background:true,pipes:false})}
const settings=()=>K.D?.ext||current;
const activeMap=()=>!!(document.getElementById('network')&&page==='map');
function route(id){
 try{
  if(running||document.querySelector('dialog[open]')||!model)return false;
  if(!activeMap())navigate('map');
  const a=access();if(!a.base||!activeMap())return false;
  if(id===24||id===174||id===137){a.tool('select');return true}
  if(id===25||id===120){a.tool('vertices');return true}
  if(id===135||id===136)return vertexOp(id===135);
  if(id===41){a.tool('pan');return true}
  if(id===42||id===43){a.zoom(id===42?1.3:1/1.3);return true}
  if(id===44){a.fit();return true}
  if(id===36)return a.backdrop();
  if(id===37){a.setBg(null);return true}
  if(id===40){if(!a.bg)fail('请先载入底图。|Load a backdrop first.');a.setBg({...a.bg,watermark:!a.bg.watermark});return true}
  if(id===46||id===177){overview=!overview;draw();return true}
  if(id===103||id===104){
   if(id===103&&!units(model).ratio)fail('先在地图范围中设置米或英尺，并设置模型的流量单位。|Set projected map units and model flow units first.');
   cart.autoLength=id===103;window.Pro7?.status?.();toast(T(id===103?'自动长度开启 · 新增或移动时更新管长和面积|Auto on · update conduit length and area on geometry edits':'自动长度关闭 · 保留已有参数，新增使用默认值|Auto off · retain existing parameters and use defaults for new objects'));return true
  }
  if(id>=123&&id<=128)id-=75;if(id>=130&&id<=133)id-=75;
  if(id>=48&&id<=53){a.toggle(objLayers[id-48]);return true}
  if(id>=55&&id<=58){
    const k=all[id-55],item=current[k];item.show=!item.show;
    if(k==='time')a.show.time=item.show;
    else a.show['legend_'+k]=item.show;
    if(k==='time'&&!meta&&item.show)toast(T('有模拟结果后可显示时间。|A result is needed for the time legend.'));
    draw();return true
  }
  if(!Flow7Map.open())return false;
  const d=K.D;
  if(id===26)mode('poly');
  else if(id===27){d.all=true;d.ring=null;query();message(T('已选全部对象。切换对象类型可分组编辑，或按类型分组删除。|All objects selected. Choose a type to edit or open Group removal.'))}
  else if(id===31||id===159)groupStart(d);
  else if(id===32||id===158)tab('delete');
  else if(id===34||id===172)tab('extent');
  else if([38,39,143,144].includes(id)){tab('image');if(id===38&&a.bg)mode('move');if(id===39||id===143)get('resize7')?.scrollIntoView({block:'start'})}
  else if(id===165)tab('label');
  else if([88,134,175].includes(id))tab('style');
  else if([60,61,62,148,167].includes(id)){
    d.kind7=all[id-60]||cart.kind||'sub';d.ext[d.kind7].show=true;a.show['legend_'+d.kind7]=true;
    tab('legend');if(id===148)get('ramp7')?.focus()
  }
  return true
 }catch(e){toast(e.message,true);return false}
}
function menus(opts,e){
 const anchor={id:'network',getBoundingClientRect:()=>({left:e.clientX,bottom:e.clientY})};
 const sub=(keys,labels,active)=>()=>setTimeout(()=>popup(anchor,keys.map((k,i)=>[active(i)?'check':'square',T(labels[i]),()=>route(k)])),10);
 opts.push(['layers',T('地图对象 ›|Map objects ›'),sub([123,124,125,126,127,128],['雨量计|Rain gages','汇水区|Catchments','节点|Nodes','管段|Links','标注|Labels','底图|Backdrop'],i=>access().show[objLayers[i]])],
 ['palette',T('图例 ›|Legends ›'),sub([130,131,132,133],all.map(k=>names[k]),i=>current[all[i]].show)],
 ['settings-2',T('显示选项…|Display options…'),()=>route(134)],['pentagon',T('圈选区域|Select region'),()=>route(26)])
}
function tool(s){
 vertex=null;const svg=document.getElementById('network');if(svg)svg.dataset.action7=s
}
function points(o){
 const p=[...o.pts];
 if(o.t==='sub'&&p.length>3&&len(p[0],p.at(-1))<1e-9)p.pop();
 if(o.t==='sub'&&!simple(p)||o.t==='link'&&(!o.r.slice(1,3).every(id=>access().base.nodes.get(upper(id))?.pts.length===1)||p.length<2))
   fail('边界不完整、自交或过于复杂，请先检查原始坐标。|Check incomplete, complex or crossed geometry.');
 return p
}
function near(o,pt){
 const p=points(o);let best={dist:Infinity};
 for(let j=0;j<p.length-(o.t==='link'?1:0);j++){
   const a=p[j],b=p[(j+1)%p.length],d=b.map((x,k)=>x-a[k]),den=d[0]**2+d[1]**2;
   if(den<1e-16)continue;
   let f=((pt[0]-a[0])*d[0]+(pt[1]-a[1])*d[1])/den;
   f=Math.max(0,Math.min(1,f));
   const dist=len(pt,a.map((x,i)=>x+f*d[i]));
   if(f<1e-6||f>1-1e-6)f=.5;
   if(dist<best.dist)best={dist,idx:j+1,point:a.map((x,i)=>x+f*d[i])}
 }
 if(!best.point)fail('没有可插入的边线。|No usable segment.');
 return best
}
function pick(o,p,i){
 try{
  if(!['sub','link'].includes(o?.t))fail('请点选管段或汇水区的边线。|Pick a link or catchment outline.');
  const q=points(o);if(i===q.length&&o.t==='sub')i=0;
  const v=near(o,p);vertex={s:o.s,id:o.id,index:i,point:v.point,idx:v.idx};
  access().select(o)
 }catch(ex){toast(ex.message,true)}
}
function vertexOp(insert){
 const a=access(),o=a.sel,v=vertex;
 if(a.mode!=='vertices'||!o||!v||v.id!==o.id||v.s!==o.s)fail('先切换顶点模式，点选边线或顶点。|Use vertex mode and pick a segment or vertex.');
 const p=points(o),sub=o.t==='sub',section=sub?'POLYGONS':'VERTICES',i=v.index;
 if(insert)p.splice(v.idx,0,v.point);
 else{
   if(!Number.isInteger(i)||i<0||i>=p.length||!sub&&(i===0||i===p.length-1))fail('请选择中间折点或边界顶点。|Select an interior bend or polygon vertex.');
   if(sub&&p.length<=3)fail('边界至少保留三个顶点。|Keep at least three polygon vertices.');
   p.splice(i,1)
 }
 if(sub&&!simple(p))fail('修改后边界无效。|Invalid boundary.');
 a.update(m=>{
   const rows=m.rows(section),rest=rows.filter(r=>!same(r[0],o.id)),xy=sub?p:p.slice(1,-1);
   if(rows.length-rest.length!==o.pts.length-(sub?0:2))fail('原坐标行不完整。|Invalid coordinate rows.');
   let pos=rows.findIndex(r=>same(r[0],o.id));if(pos<0)pos=rest.length;
   rest.splice(pos,0,...xy.map(([x,y])=>[o.id,String(x),String(y)]));m.setRows(section,rest);
   validateMove(m,o);if(cart.autoLength)setAuto(m,o.s,o.id)
 });
 vertex=null;draw();return true
}
function validateMove(m,o,delta){
 if(o.t==='sub'){
  const pts=m.rows('POLYGONS').filter(r=>same(r[0],o.id)).map(r=>r.slice(1,3).map(Number));
  if(pts.length>3&&len(pts[0],pts.at(-1))<1e-9)pts.pop();
  if(!simple(pts))fail('多边形交叉、重叠或退化，本次移动已取消。|Move cancelled. Invalid boundary.')
 }
 if(['sub','node'].includes(o.t)&&delta){
   const rows=m.rows('LABELS');let dirty=false;
   for(const r of rows)if(same(short(r[3]),o.id)){r[0]=fixed(+r[0]+delta[0]);r[1]=fixed(+r[1]+delta[1]);dirty=true}
   if(dirty)m.setRows('LABELS',rows)
 }
 vertex=null
}
function snap(point){
 const tol=K.style?.snap||0;if(!tol)return point;
 const scale=access().transform().scale;let p=point,d=tol/scale;
 for(const o of access().base.by[S])for(const q of o.pts){const r=len(q,point);if(r<d){d=r;p=q}}
 return p
}
function context(e,xy){
 const a=access();if(K.D)return false;
 const anchor={id:'network',getBoundingClientRect:()=>({left:e.clientX,bottom:e.clientY})};
 const label=e.target.closest('[data-note7]'),legend=e.target.closest('[data-f7legend]');
 if(label){const i=+label.dataset.note7;
   popup(anchor,[['table',T('编辑标注…|Edit label…'),()=>openLabel(i)],['copy',T('复制字体|Copy font'),()=>copyFont(i)],['clipboard',T('粘贴字体|Paste font'),()=>pasteFont(i)]]);
   return true
 }
 if(legend){editLegend(legend.dataset.f7legend);return true}
 if(a.mode!=='vertices')return false;
 const hit=e.target.closest('[data-i]'),index=e.target.dataset.vertex;
 const o=hit?a.base.items[hit.dataset.i]:a.sel;
 if(o&&['link','sub'].includes(o.t))pick(o,a.transform().from(xy),index!=null?+index:undefined);
 popup(anchor,[['plus',T('添加顶点|Add vertex'),()=>route(135)],['trash-2',T('删除顶点|Remove vertex'),()=>route(136)],null,['check',T('结束编辑|Finish editing'),()=>route(137)]]);
 return true
}
document.addEventListener('keydown',e=>{
 if(!activeMap()||K.D||document.querySelector('dialog[open]')||e.target.closest('input,textarea,select,[contenteditable]')||e.ctrlKey||e.metaKey)return;
 if(access().mode!=='vertices'&&!['pan'].includes(access().mode))return;
 const id={Escape:137,Insert:135,Delete:136}[e.key];if(!id||id!==137&&access().mode!=='vertices')return;
 e.preventDefault();e.stopImmediatePropagation();route(id)
},true);
// One typed selection across sections. Check surviving consumers before any mutation.
const aux={sub:['POLYGONS','SUBAREAS','INFILTRATION','LID_USAGE','COVERAGES','LOADINGS','GROUNDWATER','GWF'],node:['COORDINATES','DWF','INFLOWS','TREATMENT','RDII'],link:['VERTICES','XSECTIONS','LOSSES'],gage:['SYMBOLS']};
function removeGroup(m,objects,labels){
 if(!objects.length&&!labels.length)fail('没有选中可删除的对象。|Select at least one object.');
 const sets={node:new Set(),sub:new Set(),link:new Set(),gage:new Set()},by=new Map(),labelSet=new Set(labels);
 for(const o of objects){
  if(!sets[o.t]||sets[o.t].has(upper(o.id)))fail('编号不唯一，请检查模型。|Check duplicate IDs.');
  sets[o.t].add(upper(o.id));if(!by.has(o.s))by.set(o.s,new Set());by.get(o.s).add(upper(o.id))
 }
 const has=(k,id)=>sets[k].has(upper(short(id)));
 const check=(sec,col,kind,owner,ownCol=0)=>{
  m.rows(sec).forEach((r,i)=>{
   if(owner==='label'?labelSet.has(i):owner&&has(owner,r[ownCol]))return;
   if(col.some(j=>has(kind,r[j])))throw Error(T('请先处理保留对象的引用 · |Resolve surviving reference · ')+sec+' · '+r[0])
  })
 };
 for(const sec of linkSecs)check(sec,[1,2],'node','link');
 for(const k of ['node','sub']){check(S,[2],k,'sub');check('LID_USAGE',[9],k,'sub')}
 check(S,[1],'gage','sub');check('GROUNDWATER',[2],'node','sub');check('LABELS',[3],'node','label');check('LABELS',[3],'sub','label');
 check('OUTFALLS',[4,5],'sub','node');check('SNOWPACKS',[7],'sub');check('DIVIDERS',[2],'link','node');
 for(const r of m.rows('REPORT')){
   const type={NODES:'node',LINKS:'link',SUBCATCHMENTS:'sub'}[upper(r[0])];
   if(type&&r.slice(1).some(v=>has(type,v)&&!['ALL','NONE'].includes(upper(v))))throw Error(T('请先调整报告对象 · |Edit report targets first · ')+r[0])
 }
 check('PROFILES',[1],'link');
 const control={NODE:'node',LINK:'link',CONDUIT:'link',PUMP:'link',ORIFICE:'link',WEIR:'link',OUTLET:'link',GAGE:'gage',SUBCATCHMENT:'sub'};
 for(const r of m.rows('CONTROLS'))for(let j=0;j+1<r.length;j++){
   const type=control[upper(r[j])];if(type&&has(type,r[j+1]))throw Error(T('规则仍引用该对象 · |Control rule refers to ')+r[j+1])
 }
 for(const [s,set]of by)if(m.rows(s).filter(r=>set.has(upper(r[0]))).length!==set.size)fail('对象有变化，请重新选择。|Selection changed. Select again.');
 const drop=(s,p)=>{
   const rows=m.rows(s),keep=rows.filter((r,i)=>!p(r,i));
   if(rows.length!==keep.length)m.setRows(s,keep)
 };
 for(const [s,set]of by)drop(s,r=>set.has(upper(r[0])));
 for(const [k,secs]of Object.entries(aux))if(sets[k].size)for(const s of secs)drop(s,r=>has(k,r[0]));
 drop('TAGS',r=>Object.keys(sets).some(k=>upper(r[0]).startsWith(k==='sub'?'SUBCATCH':upper(k))&&has(k,r[1])));
 if(labelSet.size)drop('LABELS',(_,i)=>labelSet.has(i))
}
function removePanel(d){
 const opts=d.remove7||={rule:'center',attach:false,chosen:{},tags:{}},groups=['gage','sub','node','link','label'],a=access(),labels=model.rows('LABELS');
 get('side').innerHTML=title('按类别与标签移除|Delete by class and tag')+
 note('可同时选择多类。先审阅范围和关联项，再确认。没有圈选时检查全模型，包括无坐标的对象。|Preview multiple types in one pass. With no region, checks the entire model including objects without geometry.')+
 field('区域条件|Region test',choose('delRule',[['center',T('中心点在内|Marker inside')],['intersect',T('相交或包含|Intersects')]],opts.rule))+
 groups.map(k=>row(check('del'+k,names[k],opts.chosen[k]),k==='label'?'':input('match'+k,opts.tags[k]||'','text','placeholder="'+T('标签，不填为全部|Tag or blank for all')+'"'))).join('')+
 check('attach7','包括所有相连管段，可能超出区域|Include incident links, even outside the region',opts.attach)+
 '<div id="m7deleteList"></div>'+row(tag('reviewDel','核对引用及清单|Review dependencies','list-checks'))+'<div id="m7deleteConfirm"></div>';
 const refresh=()=>{
  d.hits=[];d.highlight=true;d.focus=null;const ids=new Set();d.serial++;
  get('deleteConfirm').innerHTML='';get('region').textContent=regionNote();get('clear').disabled=!d.ring;
  if(d.ring&&a.base.items.reduce((n,o)=>n+o.pts.length,0)*d.ring.length>1.8e7&&opts.rule!=='center')fail('请改用中心点选择或简化圈选范围。|Use marker selection or a simpler region.');
  for(const o of a.base.items){
    const k=o.t;
    if(!opts.chosen[k]||opts.tags[k]&&!same(opts.tags[k],d.tags.get(keyOf(o)))||!within(o,d.ring,opts.rule))continue;
    d.hits.push(o);if(k==='node')ids.add(upper(o.id))
  }
  const li=opts.chosen.label?labels.map(([x,y],i)=>!d.ring||inside([+x,+y],d.ring)?i:-1).filter(i=>i>=0):[];
  const seen=new Set(d.hits),links=opts.attach?a.base.items.filter(o=>o.t==='link'&&!seen.has(o)&&o.r.slice(1,3).some(id=>ids.has(upper(id)))):[];
  d.hits.push(...links);
  const snapshot=[...d.hits],token=d.serial,count=snapshot.length+li.length;
  const desc=groups.map(k=>T(names[k])+' '+(k==='label'?li.length:snapshot.filter(o=>o.t===k).length)).join(' · ');
  get('deleteList').innerHTML='<p>'+desc+'</p>'+T('额外相连管段 |Extra incident links ')+links.length+
    '<div class="m7objects">'+[...snapshot.map(o=>nm(o.s)+' · '+o.id),...li.map(i=>'#'+(i+1)+' · '+short(labels[i][2]))].map(E).join('<br>')+'</div>';
  get('reviewDel').disabled=!count;draw();
  hook('reviewDel',()=>{
    removeGroup(Inp.parse(source),snapshot,li);
    get('deleteConfirm').innerHTML=note('未发现已知保留引用。同步移除这些对象的附属记录并清空模拟结果，可用 Ctrl+Z 撤销。|No known remaining references. Also removes dependent rows and clears results. Undo with Ctrl+Z.')+
    row(tag('confirmDel','确认移除 '+count+' 项|Remove '+count+' objects','','m7danger'));
    hook('confirmDel',()=>{if(token!==d.serial)fail('选择已变化，请重新核对。|Review the changed selection.');commit(m=>removeGroup(m,snapshot,li))});
    get('deleteConfirm').scrollIntoView({block:'nearest'})
  })
 };
 listen('delRule',v=>{opts.rule=v;refresh()});listen('attach7',v=>{opts.attach=v;refresh()});
 for(const k of groups){
   listen('del'+k,v=>{opts.chosen[k]=v;refresh()});
   listen('match'+k,v=>{opts.tags[k]=v.trim();refresh()})
 }
 refresh()
}
function labelFont(r=[]){
 return [short(r[4])||'Arial',finite(r[5])?+r[5]:10,...[6,7].map(i=>['YES','TRUE','1'].includes(upper(r[i])))];
}
function fontCells([face,size,bold,italic]){
 if(!face.trim()||face.length>80||/[";\x00-\x1f]/.test(face)||!Number.isInteger(+size)||size<4||size>144)fail('字体名称或字号无效。|Use a valid font name and size from 4 to 144.');
 return ['"'+face.trim()+'"',String(size),bold?'YES':'NO',italic?'YES':'NO']
}
function writeFont(m,index,font,anchor){
 const rows=m.rows('LABELS'),r=rows[index];if(!r)fail('标注已变化。|Label changed.');
 r[3]=anchor===undefined?r[3]||'""':anchor||'""';r.splice(4,4,...fontCells(font));m.setRows('LABELS',rows)
}
function copyFont(index){
 const r=model.rows('LABELS')[index];if(!r)return;
 fontCopy=labelFont(r);toast(T('已复制字体、字号和字形|Font, size and style copied'))
}
function pasteFont(index){
 try{
   if(!fontCopy)fail('请先复制标注字体。|Copy a label font first.');
   access().update(m=>writeFont(m,index,fontCopy))
 }catch(e){toast(e.message,true)}
}
function openLabel(i){if(route(165)){get('notesList').value=i;get('notesList').dispatchEvent(new Event('input'))}}
function labelPanel(d,labels){
 const fonts=['Arial','Segoe UI','Microsoft YaHei UI','SimSun','Calibri','Times New Roman','Courier New'];
 const nodes=[...access().base.nodes.values(),...access().base.subs.values()];
 get('side').insertAdjacentHTML('beforeend',title('文字属性|Label properties')+
 field('锚定对象|Anchor',choose('node7',[['',T('无|None')],...nodes.map(o=>[o.id,T(names[o.t])+' · '+o.id])],''))+
 note('锚定节点或汇水区后，缩放时保持相对于它的屏幕偏移。|Anchored labels keep their screen offset from a node or catchment when zooming.')+
 field('字体|Font',input('face7','Arial','text','list="m7fonts" maxlength="80"')+'<datalist id="m7fonts">'+fonts.map(f=>'<option>'+f+'</option>').join('')+'</datalist>')+
 field('字号 pt|Size pt',input('fontSize7',10,'number','min="4" max="144"'))+
 row(check('bold7','粗体|Bold'),check('italic7','斜体|Italic'))+
 row(tag('copy7','复制字体|Copy font'),tag('paste7','粘贴字体|Paste font'))+
 row(tag('deleteNote','移除标注…|Remove label…'))+'<div id="m7confirmNote"></div>');
 const read=()=>[val('face7'),+val('fontSize7'),get('bold7').checked,get('italic7').checked];
 const set=([face,size,bold,italic])=>{get('face7').value=face;get('fontSize7').value=size;get('bold7').checked=bold;get('italic7').checked=italic};
 const load=()=>{
  const r=labels[+val('notesList')];set(labelFont(r));get('node7').value=nodes.find(o=>same(o.id,short(r?.[3])))?.id||'';
  get('deleteNote').disabled=!r;get('confirmNote').innerHTML='';mode(r?'pan':'pin')
 };
 get('notesList').addEventListener('input',load);load();
 hook('copy7',()=>{fontCells(read());fontCopy=read();message(T('已复制字体属性。|Font copied.'))});
 hook('paste7',()=>{if(!fontCopy)fail('请先复制字体。|Copy a font first.');set(fontCopy);message(T('请写入标注以保存字体。|Write the label to save the font.'))});
 hook('deleteNote',()=>{
   const n=+val('notesList');
   get('confirmNote').innerHTML=tag('delNoteNow','确认删除这条标注|Confirm label removal','','m7danger');
   hook('delNoteNow',()=>commit(m=>{const rows=m.rows('LABELS');rows.splice(n,1);m.setRows('LABELS',rows)}))
 });
 hook('writeNote',()=>commit(m=>{
  const i=val('notesList');labelWrite(m,i,val('noteText'),val('lx'),val('ly'));writeFont(m,i==='new'?labels.length:+i,read(),val('node7'))
 }))
}
function backdropRows(m,bg){
 const records=m.rows('BACKDROP'),keep=records.filter(r=>!['FILE','DIMENSIONS'].includes(upper(r[0])));
 if(bg){
   if(!bg.token||/[";\x00-\x1f]/.test(bg.token)||bg.world)fail('请另存底图包，或使用文件关联并定位为矩形。|Use a backdrop pack, or link an image and set rectangular bounds.');
   if(!validBox(bgBox(bg)))fail('请核对图片范围。|Check backdrop bounds.');
   keep.push(['FILE','"'+bg.token+'"'],['DIMENSIONS',...bgBox(bg).map(fixed)])
 }
 m.setRows('BACKDROP',keep)
}
function boxComparison72(B){
 const b=mapEntry(model,'DIMENSIONS'),v=validBox(b)?b:null
 if(!validBox(B))return ''
 const fmtCell=(box,i)=>box?E(fixed(Number(box[i]))):'—'
 return '<div style="overflow:auto"><table style="width:100%;font:inherit;text-align:right;font-variant-numeric:tabular-nums"><thead><tr><th>'+T('坐标|XY')+'</th><th>'+T('底图|Backdrop')+'</th><th>'+T('项目|Project')+'</th></tr></thead><tbody>'+
 ['X min','Y min','X max','Y max'].map((label,i)=>'<tr><th scope="row">'+label+'</th><td>'+fmtCell(B,i)+'</td><td>'+fmtCell(v,i)+'</td></tr>').join('')+
 '</tbody></table></div>'+note('已应用范围。前两行是左下角，后两行是右上角。横线表示 INP 未指定项目范围。|Applied bounds. Lower left, then upper right. A dash means no INP map bounds.')
}
function imagePanel(d,saved){
 const a=access(),b=a.bg,B=bgBox(b),file=model.rows('BACKDROP').find(r=>same(r[0],'FILE'))?.slice(1).join(' '),stored=short(file),matches=stored.split(/[\\/]/).at(-1);
 const side=get('side');side.insertAdjacentHTML('afterbegin',row(tag('packOpen','打开底图包|Open .flmap','folder-open'),b?tag('packSave','另存底图包|Save .flmap','download'):'')+
 note('底图包保存像素、定位与淡化，须自行打开。与项目同用一个坐标系。|Packs contain pixels, placement and watermark. Open separately using the same CRS.')+
 (b?check('water7','淡化底图|Watermark',b.watermark):''));
 side.insertAdjacentHTML('beforeend','<section id="m7resize7">'+title('底图与项目|Backdrop and project')+
 (stored?'<p class="m7path">'+E(matches)+'</p>':'')+
 row(tag('link7','选择关联文件|Link an image'),stored?tag('unlink7','清除引用…|Unlink…'):'')+
 note('软件不会自动打开 INP 所列文件。重开工程后手动选择同名图以恢复矩形范围，仍须核对内容。|INP paths are not opened automatically. Reselect the same filename to recover bounds. Verify the actual image.')+
 (b?.token?'<div class="m7path">'+E(b.token)+'</div>'+(!b.relative?note('此文件与模型不在同一文件夹，或尚未保存项目。绝对路径可能含用户名，分享时请改用底图包。|Absolute paths can reveal user names. Use a pack to share, or save INP and image together first.'):'')+
 check('consent7','确认写入此路径与矩形范围|Confirm this path and rectangle')+
 row(tag('commitBg','写入 BACKDROP|Write BACKDROP','','primary')):'')+
 '<div id="m7unlinkBox"></div></section>');
 if(b){
   side.querySelector('#m7resize7').insertAdjacentHTML('beforeend',title('调整大小|Resize')+boxComparison72(B)+
    row(tag('bgFit','底图适应图形|Fit image to objects'),tag('box7','底图适应地图|Fit image to map'))+
    note('拉伸图片以填满范围，清除旋转倾斜，不移动对象。反向调整对象见地图范围。|Stretches the image, clearing rotation and skew. To move objects instead, use Extent.'));
   const fit=bounds=>{if(!validBox(bounds))fail('缺少有效的范围。|Valid bounds are required.');
     const [x,y,X,Y]=bounds.map(Number);a.setBg({...access().bg,x,y,w:X-x,h:Y-y,world:null});focusBox([x,y,X,Y]);renderImage()};
   hook('bgFit',()=>fit(a.base.bounds));hook('box7',()=>fit(mapEntry(model,'DIMENSIONS')));
 }
 listen('water7',v=>a.setBg({...access().bg,watermark:v}));
 const active=()=>K.D===d&&d.tab==='image'&&d.model===model;
 hook('packSave',async()=>{
   const bg=access().bg,reply=await api('mapio7',{op:'save',map:{src:bg.src,bounds:bgBox(bg),world:bg.world||null,alpha:bg.alpha,watermark:!!bg.watermark,unit:d.u.unit||'NONE'}});
   if(active()&&reply)message(T('底图包已另存 · |Saved pack · ')+reply.name)
 });
 hook('packOpen',async()=>{
   const reply=await api('mapio7',{op:'open'});if(!reply||!active())return;
   if(reply.unit!==(d.u.unit||'NONE'))fail('坐标单位不一致，请先检查项目。|Map unit mismatch. Check the project.');
   const {bounds:[x,y,X,Y],src,px,py,world,alpha,watermark}=reply;
   a.setBg({x,y,w:X-x,h:Y-y,src,px,py,world,alpha,watermark});focusBox(reply.bounds);renderImage();
   message(T('已读取底图包，请复核坐标。|Backdrop loaded. Check placement.'))
 });
 hook('link7',async()=>{
   const img=await api('mapio7',{op:'image'});if(!img||!active())return;
   const reuse=validBox(saved)&&same(matches,img.token.split(/[\\/]/).at(-1));
   const [x,y,X,Y]=reuse?saved:a.base.bounds,scale=Math.max((X-x)/img.px,(Y-y)/img.py,1e-9),w=reuse?X-x:scale*img.px,h=reuse?Y-y:scale*img.py;
   a.setBg({...img,x:(x+X-w)/2,y:(y+Y-h)/2,w,h,alpha:.6});renderImage();
   message(T(reuse?'已套用同名引用的范围，请核实底图内容。|Reused same-name bounds. Verify the image.':'请先定位，再确认写入文件关联。|Align before writing the reference.'))
 });
 hook('commitBg',()=>{if(!get('consent7').checked)fail('请先核对路径并勾选确认。|Review and confirm the path.');commit(m=>backdropRows(m,access().bg))});
 hook('unlink7',()=>{
   get('unlinkBox').innerHTML=tag('unlinkNow','仅移除 INP 引用，保留图像文件|Unlink only. Keep image file.','','m7danger');
   hook('unlinkNow',()=>commit(m=>backdropRows(m,null)))
 })
}
function resize(m,from,to,recalc){
 if(!validBox(from)||!validBox(to))fail('范围须有正的宽度与高度。|Use positive width and height.');
 const [x,y,X,Y]=from.map(Number),[u,v,U,V]=to.map(Number);
 for(const s of ['COORDINATES','SYMBOLS','POLYGONS','VERTICES','LABELS']){
   const j=s==='LABELS'?0:1,rows=m.rows(s);
   for(const r of rows){
     if(!finite(r[j])||!finite(r[j+1]))fail('坐标不完整，未调整。|Check missing coordinates.');
     const a=u+(+r[j]-x)*(U-u)/(X-x),b=v+(+r[j+1]-y)*(V-v)/(Y-y);
     if(!Number.isFinite(a+b)||Math.max(Math.abs(a),Math.abs(b))>=1e16)fail('缩放结果无效。|Invalid transformed coordinates.');
     r[j]=fixed(a);r[j+1]=fixed(b)
   }
   if(rows.length)m.setRows(s,rows)
 }
 if(recalc)setAuto(m)
}
function extent(d){
 const a=access(),b=mapEntry(model,'DIMENSIONS');
 get('side').insertAdjacentHTML('beforeend',title('同步调整坐标|Transform coordinates')+(a.bg?boxComparison72(bgBox(a.bg)):'')+
 note('此操作同时移动所有点、边界、折线和文字。按新范围线性缩放，非投影转换，可能改变形状。|Transforms all points, boundaries, bends and labels. Linear scaling can distort shapes. No reprojection.')+
 field('原范围|From',choose('scaleFrom',[['objects',T('对象范围|Objects')],...(validBox(b)?[['map',T('项目地图范围|Project map')]]:[])],'objects'))+
 row(a.bg?tag('toBg','将目标设为底图|Target image bounds'):'',tag('showResize','核对变换|Review scale'))+
 check('recalc7','同步重算面积与管长|Recompute area and length',!!cart.autoLength)+'<div id="m7affine"></div>');
 hook('toBg',()=>{get('fromImg').click();get('showResize').click()});
 hook('showResize',()=>{
   const read=()=>[val('scaleFrom')==='map'?b:a.base.bounds,getBox(),val('units'),get('recalc7').checked];
   const current=read(),[from,to,unit,recalc]=current;
   const apply=m=>{setMap(m,to,unit);resize(m,from,to,recalc)};
   apply(Inp.parse(source));
   get('affine').innerHTML='<p>ΔX × '+fmt((to[2]-to[0])/(from[2]-from[0]))+' · ΔY × '+fmt((to[3]-to[1])/(from[3]-from[1]))+'</p>'+
   note(recalc?'会覆盖水文面积及管长。宽度、坡度和高程保持原值。|Overwrites area and conduit length. Width, slopes and elevations stay unchanged.':'只调整地图坐标与范围，所有水文和水力参数保持原值。|Map only. Hydrologic and hydraulic inputs are unchanged.')+
   tag('confirmResize','确认变换并关闭|Transform & close','','primary');
   hook('confirmResize',()=>{if(JSON.stringify(read())!==JSON.stringify(current))fail('设置已变，请重新核对。|Review changes again.');
     commit(apply);if(!units(model).ratio)cart.autoLength=false;window.Pro7?.status?.();access().fit()});
   get('affine').scrollIntoView({block:'nearest'})
 })
}
const moreDefaults={nodeSymbol:true,linkSymbol:true,subValues:true,nodeValues:true,linkValues:true,nodeBorder:true,linkBorder:false,notationClear:true,labelClear:true,
 symbolZoom:0,labelZoom:0,arrowZoom:0,marker:6,snap:0,nodeSize:false,linkSize:false};
function stylePanel(d){
 const st=d.style,a=access();for(const [k,v]of Object.entries(moreDefaults))if(st[k]===undefined)st[k]=v;
 const checks=[['nodeBorder','节点描边|Node borders'],['linkBorder','管段描边|Link borders'],['nodeSize','节点按值缩放|Size nodes by value'],['linkSize','管段按值缩放|Size links by value'],
 ['nodeSymbol','节点类型符号|Node symbols'],['linkSymbol','管段类型符号|Link symbols'],['labelClear','文字透明底|Clear label background'],['notationClear','编号与数值透明底|Clear notation background'],
 ['subValues','汇水区数值|Catchment values'],['nodeValues','节点数值|Node values'],['linkValues','管段数值|Link values']];
 const scales=[['marker','汇水标记半径|Area marker size',1,20],['snap','吸附顶点 px|Snap radius px',0,50],['labelZoom','文字起显 %|Label zoom %',0,10000],['symbolZoom','符号起显 %|Symbol zoom %',0,10000],['arrowZoom','箭头起显 %|Arrow zoom %',0,10000]];
 get('side').insertAdjacentHTML('afterbegin',row(tag('multi','独立图例|Separate legends','layers'),tag('classic','5.1 样式|5.1 preset'))+
 '<details id="m7more"><summary>'+T('分类标记与起显条件|Symbols and zoom limits')+'</summary><div class="m7checks">'+checks.map(([k,l])=>check(k,l,st[k])).join('')+'</div>'+
 scales.map(([k,l,min,max])=>field(l,input(k,st[k],'number','min="'+min+'" max="'+max+'"'))).join('')+
 field('自选底色|Paper colour',input('customPaper',/^#[a-f0-9]{6}$/i.test(st.paper)?st.paper:'#ffffff','color'))+
 note('100% 表示全图缩放。吸附用于绘制汇水区时对准现有边界顶点，0 为关闭。|100% is Fit all. Snap follows existing polygon corners while drawing. Use 0 to disable.')+'</details>');
 for(const [k] of checks)listen(k,v=>{st[k]=v;draw()});
 for(const [k,,lo,hi]of scales)listen(k,(v,el)=>{
   const valid=Number.isInteger(+v)&&v!==''&&+v>=lo&&+v<=hi;el.setAttribute('aria-invalid',String(!valid));
   d.issue=get('more').querySelector('[aria-invalid=true]')?T('数值超出范围。|Check the symbol or zoom range.'):'';
   message(d.issue,d.issue!=='');if(valid){st[k]=+v;draw()}
 });
 listen('customPaper',v=>{st.paper=v;get('paper').value='';draw()});
 saveViewButton(d);hook('multi',()=>tab('legend'));
 hook('classic',()=>{
   d.style={...defaults(),...moreDefaults,nodes:false,subs:false,gages:false,subValues:false,nodeValues:false,linkValues:false,notationClear:false,marker:5,
    arrowZoom:100,labelZoom:100,symbolZoom:100,zoom:100,arrows:'none',font:7,border:1,radius:3,pipe:1,fill:'diagonal',paper:'#ffffff',arrow:5};
   Object.assign(a.show,{areas:true,gages:true,points:true,links:true,labels:true,pipes:false,drain:true});
   d.issue='';tab('style')
 })
}
function fields(k){
 const u=units(model),basic={
  sub:[['imp','不透水率|Impervious','%',4,3],['area','面积|Area',u.area,3,0],['width','宽度|Width',u.length,5,1],['slope','坡度|Slope','%',6,2]],
  node:[['elev','底高程|Invert',u.length,1,0],['depth','最大深度|Max. depth',u.length,2,1]],
  link:[['length','管长|Length',u.length,3,3],['manning','糙率|Roughness','n',4,1]]
 }[k].map(([key,name,unit,index,slot])=>({key,label:T(name),unit,index,slot}));
 for(const [i,v] of (meta?.vars?.[k]||[]).entries())basic.push({key:'v'+i,label:v[lang],unit:v.unit,index:i,result:true,slot:i+({sub:4,node:2,link:4}[k])});
 return basic
}
function dataFor(k,st){
 const a=access(),list=fields(k),follow=meta&&cart.kind===k?'v'+cart.variable:'';
 const f=list.find(x=>x.key===(st.field||follow))||list[0];
 let map=null,pending=false,error=false;
 if(f.result){
  if(cachedResult!==meta){cache.clear();cachedResult=meta}
  const i=cart.index,key=k+'/'+f.index+'/'+i;
  if(cart.shown7?.kind===k&&cart.shown7.variable===f.index&&cart.shown7.index===i)map=a.results;
  else{
   if(!cache.has(key)){
    const token=meta,entry={};cache.set(key,entry);if(cache.size>12)cache.delete(cache.keys().next().value);
    api('slice',{kind:k,index:i,var:f.index}).then(v=>entry.values=v).catch(()=>entry.error=true).finally(()=>{
      if(meta===token&&i===cart.index&&cache.get(key)===entry&&activeMap())draw()
    })
   }
   const entry=cache.get(key);map=entry.values;error=entry.error;pending=!error&&!map
  }
 }
 const values=new Map();let lo=Infinity,hi=-Infinity;
 for(const o of a.base.items)if(o.t===k){
   const v=f.result?map?.[o.id]:k==='link'&&o.s!==C||f.key==='depth'&&o.s==='OUTFALLS'?null:o.r[f.index];
   if(!finite(v))continue;values.set(o,+v);lo=Math.min(lo,+v);hi=Math.max(hi,+v)
 }
 const range=st.axes[f.key]||{cuts:[...(classic[k][f.slot]||ordinary)]};
 return {f,values,lo,hi,pending,error,...range}
}
function interval(values){
 const out=[];let empty=false;
 for(let v of values){
   if(String(v).trim()===''){empty=true;continue}
   if(empty||!finite(v)||out.length&&+v<=out.at(-1))fail('分界值应递增，空位仅可放在末尾。|Use increasing limits. Leave blanks at the end only.');
   out.push(+v)
 }
 return out
}
function legend(d){
 const a=access(),k=d.kind7||='sub',st=d.ext[k],time=k==='time';
 const data=time?null:dataFor(k,st),f=data?.f;
 get('side').innerHTML=title('独立浮动图例|Floating legends')+
  '<div class="m7checks">'+all.map(x=>check('show7'+x,names[x],d.ext[x].show)).join('')+'</div>'+
  field('编辑类别|Edit legend',choose('which7',all.map(x=>[x,T(names[x])]),k))+row(check('frame7','图例边框|Frame',st.frame),tag('home7','复位位置|Reset position'))+
  (time?check('elapsed7','使用经过时间|Show elapsed time',st.elapsed??pref().elapsed)+
  note('时间以模拟开始时刻为零点。运行后显示。|Time starts at the model start date. Available after running.'):
  field('分级字段|Variable',choose('axis7',[['',T('跟随当前结果或默认输入|Follow active result or input')],...fields(k).map(x=>[x.key,(x.result?T('结果 · |Result · '):'')+x.label+' '+x.unit])],st.field||''))+
  '<p id="m7range7"></p>'+title('图例颜色与分界|Colours and limits')+
  field('预设色带|Ramp',choose('ramp7',[['',T('自定|Custom')],...['5.1 标准|5.1 standard','青绿|Teal','蓝绿|Blue green','赭黄|Ochre','蓝橙|Blue orange','灰度|Grey'].map((x,i)=>[i,T(x)])],''))+
  row(...st.colors.map((c,i)=>input('ink7'+i,c,'color','aria-label="'+T('色阶 |Colour ')+(i+1)+'"')))+
  '<div class="m7cuts">'+Array.from({length:4},(_,i)=>input('lim7'+i,data.cuts[i]??'','text','inputmode="decimal" aria-label="'+T('分界值 |Limit ')+(i+1)+'"')).join('')+'</div>'+
  row(tag('autos7','当前范围等分|Equal intervals'),tag('invert7','反转|Reverse'),tag('reset7','重置|Reset'))+
  note('填写 0–4 个递增分界，等于分界值进入较高一档。灰色代表缺失，输入管长与糙率仅限管渠。|Enter up to 4 increasing limits. Equal values start the next class. Grey indicates unavailable data. Length and roughness apply only to conduits.'))+
  note('可拖动图例，右键修改，双击隐藏。未勾选的类别沿用显示选项。|Drag to move a legend. Right-click to edit, double-click to hide. Hidden legends fall back to Display settings.');
 saveViewButton(d);
 for(const x of all)listen('show7'+x,v=>{d.ext[x].show=v;a.show[x==='time'?'time':'legend_'+x]=v;draw()});
 listen('which7',v=>{if(d.issue){get('which7').value=k;return}d.kind7=v;legend(d);draw()});
 listen('frame7',v=>{st.frame=v;draw()});hook('home7',()=>{st.position=null;draw()});
 if(time){listen('elapsed7',v=>{st.elapsed=v;draw()});return}
 const change=()=>{d.issue='';legend(d);draw()};
 listen('axis7',v=>{st.field=v||null;change()});
 for(let i=0;i<5;i++){
   listen('ink7'+i,v=>{st.colors[i]=v;get('ramp7').value='';draw()});
   if(i<4)listen('lim7'+i,()=>{
     try{st.axes[f.key]={cuts:interval([0,1,2,3].map(j=>val('lim7'+j)))};d.issue='';message(T('已更新图例。|Legend updated.'));draw()}
     catch(e){message(d.issue=e.message,true)}
   })
 }
 listen('ramp7',v=>{if(v!==''){st.colors=[...swatches[+v]];st.colors.forEach((v,i)=>get('ink7'+i).value=v);draw()}});
 hook('invert7',()=>{st.colors.reverse();st.colors.forEach((v,i)=>get('ink7'+i).value=v);draw()});
 hook('reset7',()=>{delete st.axes[f.key];st.colors=[...swatches[0]];change()});
 hook('autos7',()=>{
   const {lo,hi}=dataFor(k,st);
   if(!Number.isFinite(lo+hi))fail('当前没有可用数值。|No values available.');
   st.axes[f.key]={cuts:hi>lo?[...new Set([1,2,3,4].map(i=>+(lo+(hi-lo)*i/5).toPrecision(4)))]:[]};change()
 })
}
function editLegend(k){
 if(K.D){if(K.D.issue)return;K.D.kind7=k;tab('legend')}
 else if(Flow7Map.open()){K.D.kind7=k;tab('legend')}
}
function reportTime(st){
 if(!meta)return '';
 const date=Date.parse(meta.start+'Z')+cart.index*meta.step*1000;
 if(!Number.isFinite(date))return '';
 if(!(st.elapsed??pref().elapsed))return new Date(date).toISOString().slice(0,19).replace('T',' ');
 const opts=Object.fromEntries(model.rows('OPTIONS').map(r=>[upper(r[0]),r[1]]));
 const dateParts=(opts.START_DATE||'').split('/').map(Number),[h,m,s=0]=(opts.START_TIME||'00:00').split(':').map(Number);
 const origin=Date.UTC(dateParts[2],dateParts[0]-1,dateParts[1],h,m,s);
 if(!Number.isFinite(origin))return new Date(date).toISOString().slice(0,19).replace('T',' ');
 const z=Math.round((date-origin)/1000),pad=n=>String(n).padStart(2,'0');
 return T('经过 |Elapsed ')+Math.floor(z/86400)+' d '+pad(Math.floor(z/3600)%24)+':'+pad(Math.floor(z/60)%60)+':'+pad(z%60)
}
function legendSVG(svg,k,st,d,index,total,t){
 const time=k==='time',w=time?181:161,h=time?30:45+16*(d.cuts.length+1);
 const scale=Math.max(.45,Math.min(1,(t.w-30)/(total*166),(t.h-100)/h));
 const left=12+index*166*scale,top=time?Math.max(12,t.h-53):K.D?16:67;
 let x=st.position?st.position[0]*t.w:time?(t.w-w*scale)/2:left,y=st.position?st.position[1]*t.h:top;
 x=Math.max(0,Math.min(t.w-w*scale,x));y=Math.max(0,Math.min(t.h-h*scale,y));
 const text=(y,s,size=11,weight=500,x=10)=>'<text x="'+x+'" y="'+y+'" fill="#173a45" font-size="'+size+'" font-weight="'+weight+'"'+(String(s).replace(/[^\x00-\xff]/g,'xx').length*size*.59>w-x-8?' textLength="'+(w-x-8)+'" lengthAdjust="spacingAndGlyphs"':'')+'>'+E(s)+'</text>';
 let body='<rect width="'+w+'" height="'+h+'" rx="5" stroke="'+(st.frame?'#557781':'none')+'" fill="#ffffff" fill-opacity=".94"/>';
 if(time)body+=text(20,reportTime(st),12,650);
 else{
   const label=d.f.label+(d.f.unit?' · '+d.f.unit:'');
   body+=text(16,T(names[k]),12,700)+text(31,d.error?T('读取失败|Read failed'):d.pending?T('读取中…|Loading…'):label);
   for(let i=0;i<=d.cuts.length;i++){
     const format=n=>n==null?null:Math.abs(n)>1e-10&&Math.abs(n)<.001?n.toExponential(3):String(+n.toPrecision(6));
     const low=format(d.cuts[i-1]),hi=format(d.cuts[i]),s=low==null&&hi==null?T('全部值|All values'):low==null?'< '+hi:hi==null?'≥ '+low:low+'–<'+hi;
     body+='<rect x="10" y="'+(38+i*16)+'" height="11" width="19" rx="1" fill="'+st.colors[i]+'"/>'+text(48+i*16,s,11,500,35)
   }
 }
 svg.insertAdjacentHTML('beforeend','<g data-f7legend="'+k+'" data-x="'+x+'" data-y="'+y+'" transform="translate('+x+' '+y+') scale('+scale+')" style="cursor:move"><title>'+T('拖动位置，双击隐藏，右键编辑|Drag to move, double-click to hide, right-click to edit')+'</title>'+body+'</g>')
}
function wire(svg){
 if(svg.dataset.legendWire)return;svg.dataset.legendWire='1';
 const stop=e=>{e.stopImmediatePropagation();e.preventDefault()};
 svg.addEventListener('pointerdown',e=>{
  const target=e.target.closest('[data-f7legend]'),label=e.target.closest('[data-note7]');
  if(label&&!K.D&&e.button===0&&access().mode==='select'&&!e.shiftKey){
   stop(e);const index=+label.dataset.note7,r=model.rows('LABELS')[index],a=access(),key=upper(short(r?.[3]));
   if(!r)return;
   const anchored=a.base.nodes.has(key)||a.base.subs.has(key);
   grab={note:label,id:e.pointerId,index,x:e.clientX,y:e.clientY,scale:a.transform().scale/(anchored?a.view.zoom:1),original:model};svg.setPointerCapture(e.pointerId);return
  }
  if(!target||e.button!==0||K.D&&K.D.tool!=='pan')return;
  stop(e);grab={k:target.dataset.f7legend,id:e.pointerId,x:+target.dataset.x-e.clientX,y:+target.dataset.y-e.clientY};
  svg.setPointerCapture(e.pointerId)
 },true);
 svg.addEventListener('pointermove',e=>{
  if(!grab||grab.id!==e.pointerId)return;
  stop(e);if(grab.note){attrs(grab.note,{transform:'translate('+(e.clientX-grab.x)+' '+(e.clientY-grab.y)+')'});return}
  const t=access().transform();
  settings()[grab.k].position=[(grab.x+e.clientX)/t.w,(grab.y+e.clientY)/t.h].map(v=>Math.max(0,Math.min(1,v)));draw()
 },true);
 for(const k of ['pointercancel','pointerup','lostpointercapture'])svg.addEventListener(k,e=>{
   if(grab&&grab.id===e.pointerId){stop(e);const v=grab;grab=null;
     if(v.note){const dx=e.clientX-v.x,dy=e.clientY-v.y;v.note.removeAttribute('transform');
      if(k==='pointerup'&&v.original===model&&Math.hypot(dx,dy)>=3&&v.scale>0)access().update(m=>{
       const rows=m.rows('LABELS'),r=rows[v.index];r[0]=fixed(+r[0]+dx/v.scale);r[1]=fixed(+r[1]-dy/v.scale);m.setRows('LABELS',rows)
      })
     }
   }
 },true);
 svg.addEventListener('dblclick',e=>{
   const g=e.target.closest('[data-f7legend]'),l=e.target.closest('[data-note7]');
   if(g){stop(e);const k=g.dataset.f7legend;
    settings()[k].show=false;access().show[k==='time'?'time':'legend_'+k]=false;
    if(K.D?.tab==='legend')get('show7'+k).checked=false;draw()}else if(l&&!K.D){stop(e);openLabel(+l.dataset.note7)}
 },true)
}
function paint(svg,a){
 wire(svg);
 const t=a.transform(),z=a.view.zoom*100,st=K.style||{},s=settings(),config=pref(),zoom=z>=+(st.zoom||0),symbols=z>=+(st.symbolZoom||0);
 const show=k=>s[k].show&&a.show[k==='time'?'time':'legend_'+k]!==false;
 const data={},visible=kinds.filter(show);
 if(K.D?.tab==='legend'&&K.D.kind7!=='time'){
    const k=K.D.kind7||'sub',d=dataFor(k,s[k]),el=get('range7');data[k]=d;
    if(el)el.textContent=d.f.label+' · '+d.f.unit+' · '+(d.pending?'…':d.values.size?fmt(d.lo)+' – '+fmt(d.hi):T('无数据|No values'))
 }
 for(const k of visible)data[k]??=dataFor(k,s[k]);
 // Sizing is independent of both the floating legend and thematic colour.
 // Use its selected variable, or the active result / first input if none was set.
 const sizes={};
 if(st.nodeSize)sizes.node=data.node||dataFor('node',s.node);
 if(st.linkSize)sizes.link=data.link||dataFor('link',s.link);
 const flow=meta?.ids?.link?.length&&st.arrows!=='none'&&z>=(st.arrowZoom||0)?data.link?.f.key==='v0'?data.link:dataFor('link',{field:'v0',axes:{}}):null;
 const paper=st.paper&&st.paper!=='grid'?st.paper:'#ffffff',defs=new Set();
 if(config.fly===false)svg.querySelectorAll('g.pick title').forEach(e=>e.remove());
 const hatch=(c,fill)=>{
  if(!defs.has(c)){
    defs.add(c);
    svg.insertAdjacentHTML('afterbegin','<defs><pattern id="m7hat'+c.slice(1)+'" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="'+c+'" opacity=".18"/><path d="M0 8L8 0'+(fill==='cross'?'M0 0L8 8':'')+'" stroke="'+c+'" stroke-width="1.4"/></pattern></defs>')
  }
  return 'url(#m7hat'+c.slice(1)+')'
 };
 const extra=[];
 for(const g of svg.querySelectorAll('g.pick')){
  const o=a.base.items[+g.dataset.i],k=o.t,on=a.sel===o,d=showSafe(k)?data[k]:null;
  if(on&&config.blink&&!K.D)g.classList.add('m7blink');
  const v=d?.values.get(o),color=d?Number.isFinite(v)?s[k].colors[d.cuts.filter(x=>v>=x).length]:'#afbfc6':null;
  const poly=g.querySelector('polygon'),dot=g.querySelector('circle.hot'),path=g.querySelector('polyline.hot'),symbol=g.querySelector('g[transform]'),marker=k==='sub'?g.querySelector('rect'):null;
  const scaleData=sizes[k],value=scaleData?.values.get(o);
  const mag=Number.isFinite(value)?.6+Math.min(1,Math.abs(value)/Math.max(1e-12,Math.abs(scaleData.lo),Math.abs(scaleData.hi)))*1.7:1;
  if(poly){
    if(color&&st.fill!=='clear')poly.setAttribute('fill',['diagonal','cross'].includes(st.fill)?hatch(color,st.fill):color);
    continue
  }
  if(marker){
   const [x,y]=t.to(o.center),r=st.marker||6;
   attrs(marker,{x:x-r,y:y-r,width:r*2,height:r*2,rx:Math.min(3,r/2)});
   if(!on&&color)attrs(marker,{fill:color});
  }
  if(k==='node'&&symbol){
   const radius=st.radius||5;
   let shape=dot||symbol.querySelector('rect,path');
   if(!dot&&(!symbols||st.nodeSymbol===false)&&shape){
      shape.outerHTML='<circle r="5" fill="'+shape.getAttribute('fill')+'"/>';shape=symbol.lastElementChild
   }
   if(color&&shape&&!on)attrs(shape,{fill:color});
   if(mag!==1&&shape)attrs(shape,{transform:'scale('+mag+')'});
   if(st.nodeBorder===false&&shape&&!on){attrs(shape,{stroke:'none'});if(dot&&!color)attrs(shape,{fill:'#347695'})}
   else if(st.nodeBorder===true&&shape&&!on)attrs(shape,{stroke:'#224558','stroke-width':Math.min(2,radius*.52)})
  }
  if(path){
   const arrow=g.querySelector('path');
   if(!on&&color)attrs(path,{stroke:color});
   const ink=path.getAttribute('stroke'),size=+path.getAttribute('stroke-width')*mag;attrs(path,{'stroke-width':size});
   if(st.linkBorder){
    const outline=path.cloneNode();outline.classList.remove('hot');attrs(outline,{'stroke-width':size+2,stroke:'#274456'});g.insertBefore(outline,path)
   }
   if(arrow){
     if(z<(st.arrowZoom||0))arrow.remove();
     else{
       if(st.arrows==='fancy')attrs(arrow,{d:'M-6 -4 L7 0 L-6 4 L-2 0Z'});
       attrs(arrow,{stroke:ink,fill:st.arrows==='open'?'none':ink});
       if(flow){
         const flip=cart.kind==='link'&&cart.variable===0&&a.results[o.id]<0;
         if(flip!==(flow.values.get(o)<0))attrs(arrow,{transform:arrow.getAttribute('transform')+' rotate(180)'})
       }
     }
   }
  }
  const showIds=k==='link'?a.show.pipes:a.show.labels,enabled={sub:st.subs,node:st.nodes,gage:st.gages}[k]!==false;
  const showValue=st[k+'Values']!==false&&a.show.values,labels=[...g.querySelectorAll('text')];let foundId=false;
  for(const el of labels){
    const id=el.textContent===o.id,device=k==='link'&&o.s!==C&&el.textContent===o.s.slice(0,2);
    if(device){if(!symbols||st.linkSymbol===false)el.remove();continue}
    if(!zoom||id&&(!showIds||!enabled)&&!on||!id&&(!showValue||!!d)){el.remove();continue}
    if(id)foundId=true;
    if(st.notationClear===false)attrs(el,{stroke:paper,'stroke-width':7});else if(st.notationClear===true)attrs(el,{stroke:'none'})
  }
  const [x,y]=t.to(o.center);
  const addText=(str,Y)=>extra.push('<text x="'+x+'" y="'+Y+'" text-anchor="middle" fill="#173947" font-size="'+(st.font||11)+'" font-weight="600" stroke="'+(st.notationClear===false?paper:'white')+'" stroke-width="'+(st.notationClear===false?7:2.4)+'" paint-order="stroke">'+E(str)+'</text>');
  if(k==='link'&&!foundId&&showIds&&zoom&&enabled)addText(o.id,y-13);
  if(d&&zoom&&showValue&&Number.isFinite(v)){
    const places=d.f.result?window.Pro7?.digits?.(k,d.f.index):null;
    addText(num(v,Math.min(8,Math.max(0,places??3))),y+(k==='link'?o.s===C?17:29:22))
  }
 }
 function showSafe(k){return k!=='gage'&&show(k)}
 if(extra.length)svg.insertAdjacentHTML('beforeend','<g pointer-events="none">'+extra.join('')+'</g>');
 if(a.show.labels&&st.notes!==false&&z>=(st.labelZoom||0)){
   const rows=model.rows('LABELS'),parts=[];
   rows.forEach(([u,v,text,anchor,...font],i)=>{
    if(!finite(u)||!finite(v))return;
    const n=(a.base.nodes.get(upper(short(anchor)))||a.base.subs.get(upper(short(anchor))))?.center;
    let [x,y]=t.to([+u,+v]);
    if(n){const [a0,a1]=t.to(n);x=a0+(x-a0)/a.view.zoom;y=a1+(y-a1)/a.view.zoom}
    const [face,size,bold,italic]=labelFont(rows[i]);
    parts.push('<text data-note7="'+i+'" x="'+x+'" y="'+y+'" fill="#183d4f" font-family="'+E(face)+'" font-size="'+Math.min(144,Math.max(4,size))*4/3+'" font-weight="'+(bold?700:400)+'" font-style="'+(italic?'italic':'normal')+'" stroke="'+(st.labelClear===false?paper:'none')+'" stroke-width="7" paint-order="stroke">'+E(short(text))+'</text>')
   });
   svg.insertAdjacentHTML('beforeend',parts.join(''))
 }
 if(a.mode==='vertices'){
  for(const el of svg.querySelectorAll('[data-vertex]'))if(+el.dataset.vertex===vertex?.index)attrs(el,{r:6,fill:'#ed8d30',stroke:'#9f441b'});
  if(vertex&&vertex.index==null){
    const [x,y]=t.to(vertex.point);
    svg.insertAdjacentHTML('beforeend','<circle cx="'+x+'" cy="'+y+'" r="4" fill="#078776" stroke="#fff" stroke-width="2" pointer-events="none"/>')
  }
 }
 if(!K.D&&region)svg.insertAdjacentHTML('beforeend','<polygon id="m7regionLive" points="'+region.map(pt=>t.to(pt).join(',')).join(' ')+'" fill="none" stroke="#00796e" stroke-dasharray="6 3" pointer-events="none"/>');
 if(visible.length)document.getElementById('key').hidden=true;
 visible.forEach((k,i)=>legendSVG(svg,k,s[k],data[k],i,visible.length,t));
 if(meta){
   const stamp=document.getElementById('modelTime');if(stamp)stamp.textContent=reportTime(s.time);
   if(show('time'))legendSVG(svg,'time',s.time,null,0,1,t)
 }
 overviewDraw(a,t)
}
function overviewDraw(a,t){
 const stage=document.getElementById('stage');if(!stage)return;
 let panel=document.getElementById('m7overview');
 if(!overview||K.D){panel?.remove();return}
 if(!panel){
   stage.insertAdjacentHTML('beforeend','<aside id="m7overview"><header><b>'+T('全图导航|Overview')+'</b><button type="button" title="'+T('关闭|Close')+'">×</button></header><svg viewBox="0 0 212 145" aria-label="'+T('拖动调整主地图中心|Drag to pan map')+'"></svg></aside>');
   panel=document.getElementById('m7overview');const head=panel.querySelector('header');
   panel.querySelector('button').onclick=()=>route(46);
   let delta;
   head.onpointerdown=e=>{if(e.target.tagName==='BUTTON')return;delta=[e.clientX-panel.offsetLeft,e.clientY-panel.offsetTop];head.setPointerCapture(e.pointerId)};
   head.onpointermove=e=>{if(!delta)return;panel.style.right='auto';panel.style.left=Math.max(0,Math.min(stage.clientWidth-panel.offsetWidth,e.clientX-delta[0]))+'px';panel.style.top=Math.max(0,Math.min(stage.clientHeight-panel.offsetHeight,e.clientY-delta[1]))+'px'};
   head.onpointercancel=head.onpointerup=()=>delta=null
 }
 const svg=panel.querySelector('svg'),[x,y,X,Y]=a.base.bounds,ratio=Math.min(196/Math.max(.01,X-x),129/Math.max(.01,Y-y)),cx=(x+X)/2,cy=(y+Y)/2;
 const to=([u,v])=>[106+(u-cx)*ratio,72.5-(v-cy)*ratio];
 if(panel._base!==a.base){
   const art=[];
   for(const o of a.base.items)if(o.center){
      const [x,y]=to(o.center),pts=o.pts.map(p=>to(p).map(n=>n.toFixed(2)).join(',')).join(' ');
      art.push(o.t==='sub'?'<polygon points="'+pts+'" fill="#c2e6da" stroke="#65aa97" stroke-width="0.7"/>':o.t==='link'?'<polyline fill="none" stroke="#28678a" stroke-width="1.2" points="'+pts+'"/>':'<circle r="1.6" cx="'+x+'" cy="'+y+'" fill="#214e65"/>')
   }
   svg.innerHTML=art.join('')+'<rect stroke="#c95624" stroke-width="2" fill="#e2824b" fill-opacity=".12"/><circle r="3" fill="#bc5421"/>';
   panel._base=a.base
 }
 const first=to(t.from([0,0])),end=to(t.from([t.w,t.h])),center=to([a.view.x,a.view.y]);
 const l=Math.max(1,first[0]),r=Math.min(211,end[0]),top=Math.max(1,first[1]),bottom=Math.min(144,end[1]);
 attrs(svg.querySelector('rect'),{x:l,y:top,width:Math.max(0,r-l),height:Math.max(0,bottom-top)});
 attrs(svg.lastElementChild,{cx:center[0],cy:center[1]});
 const move=e=>{const q=svg.getScreenCTM().inverse(),p=new DOMPoint(e.clientX,e.clientY).matrixTransform(q);
   a.view.x=cx+(p.x-106)/ratio;a.view.y=cy-(p.y-72.5)/ratio;draw()};
 svg.onpointerdown=e=>{svg.setPointerCapture(e.pointerId);move(e)};svg.onpointermove=e=>{if(e.buttons===1)move(e)};
 svg.onwheel=e=>{e.preventDefault();a.zoom(e.deltaY>0?1/1.22:1.22)}
}
// SWMM ignores these short comment records. Only explicit view saves add them.
// The reader is an allow-list. No paths, HTML, source text, script or image payloads.
const viewFields=['areas','links','points','gages','background','time','drain','pipes','labels','values'];
let stored='';
function sanitize(config){
 const result={ext:blank(),show:{},style:null};
 if(config?.version!==1)fail('地图配置版本不支持。|Unsupported map settings.');
 const color=c=>typeof c==='string'&&/^#[0-9a-f]{6}$/i.test(c),numbers=(a,len,valid)=>Array.isArray(a)&&a.length===len&&a.every(valid);
 const variable=id=>typeof id==='string'&&/^(v\d{1,3}|imp|area|slope|width|elev|depth|length|manning)$/.test(id);
 for(const k of viewFields)if(typeof config.show?.[k]==='boolean')result.show[k]=config.show[k];
 for(const k of all){
   const st=config.ext?.[k];if(!st)continue;
   const l=result.ext[k];
   for(const p of ['frame','show','elapsed'])if(typeof st[p]==='boolean')l[p]=st[p];
   if(numbers(st.position,2,n=>Number.isFinite(n)&&n>=0&&n<=1))l.position=[...st.position];
   if(numbers(st.colors,5,color))l.colors=[...st.colors];
   if(variable(st.field))l.field=st.field;
   for(const id of Object.keys(st.axes||{}).slice(0,128)){
     const limits=st.axes[id]?.cuts;
     if(variable(id)&&Array.isArray(limits)&&limits.length<=4&&limits.every((n,i)=>Number.isFinite(n)&&(!i||n>limits[i-1])))l.axes[id]={cuts:[...limits]}
   }
 }
 if(config.style){
  const source=config.style,s=result.style={...defaults(),...moreDefaults};
  for(const k of Object.keys(s))if(typeof s[k]==='boolean'&&typeof source[k]==='boolean')s[k]=source[k];
  for(const [k,[min,max]]of Object.entries({opacity:[0,100],border:[0,5],pipe:[1,9],radius:[2,12],font:[4,19],arrow:[4,22],marker:[1,20],snap:[0,50],zoom:[0,10000],labelZoom:[0,10000],symbolZoom:[0,10000],arrowZoom:[0,10000]})){
    const n=source[k];if(Number.isFinite(n)&&n>=min&&n<=max)s[k]=n
  }
  if(color(source.paper))s.paper=source.paper;
  if(numbers(source.colors,6,color))s.colors=[...source.colors];
  for(const [k,list]of Object.entries({arrows:['filled','open','none','fancy'],theme:['auto','impervious'],fill:['clear','solid','diagonal','cross'],cmap:['auto','0','1','2','3']}))if(list.includes(source[k]))s[k]=source[k];
  if(numbers(source.bounds,5,Number.isFinite)&&source.bounds.every((n,i,v)=>!i||n>v[i-1])&&typeof source.boundTo==='string'&&source.boundTo.length<120){
    s.bounds=[...source.bounds];s.cuts=s.bounds.join(', ');s.boundTo=source.boundTo
  }
 }
 return result
}
function storeView(d,m){
 const text=m.text(),sep=text.match(/\r\n|\r|\n/)?.[0]||'\n',show={};
 for(const k of viewFields)show[k]=!!access().show[k];
 const view=sanitize({version:1,show,style:d.style,ext:d.ext});
 const payload=btoa(unescape(encodeURIComponent(JSON.stringify({version:1,...view}))));
 if(payload.length>48000)fail('显示配置过大，请简化图例。|Reduce the number of saved legends.');
 const rows=payload.match(/.{1,160}/g).map(chunk=>';@Flowline.Map7 '+chunk).join(sep)+sep;
 const clean=text.replace(/^;@Flowline\.Map7 [a-zA-Z0-9+/=]{1,160}(?:\r\n|\n|\r|$)/gm,'');
 m.replace(rows+clean)
}
function loadView(){
 const data=(source.match(/^;@Flowline\.Map7 [a-zA-Z0-9+/=]{1,160}$/gm)||[]).map(r=>r.slice(16)).join('');
 if(stored===data)return;stored=data;
 const a=access();
 if(!data){current=blank();K.setStyle(null);for(const k of viewFields)a.show[k]=k!=='pipes';return}
 try{
   if(data.length>48000)throw Error();
   const pack=sanitize(JSON.parse(decodeURIComponent(escape(atob(data)))));
   current=pack.ext;K.setStyle(pack.style);Object.assign(a.show,pack.show);
   for(const k of kinds)a.show['legend_'+k]=current[k].show
 }catch{toast(T('已忽略无效的地图显示配置。|Ignored invalid map settings.'),true)}
}
function saveViewButton(d){
 get('side').insertAdjacentHTML('beforeend',title('项目显示配置|Project display')+
 note('将图例、样式和图层开关保存为模型短注释。请另存 INP。写入会清空当前结果。底图文件另存。|Store legends, styles and layers as short comments. Save the INP afterwards. Clears current results. Store images separately.')+
 row(tag('store7','写入显示配置并关闭|Store view & close','check')));
 hook('store7',()=>{if(d.issue)fail(d.issue);commit(m=>storeView(d,m))})
}
// Complement the fixed arithmetic fields in Query with their owner-linked records.
// Group Editor (SWMM 5.1 manual, "Editing or Deleting a Group of Objects").
// The match list is the studio's live region + owner tag. Never keep an ID list
// after a write: changing tags or an object's data can change the next selection.
const INF='INFILTRATION',J='JUNCTIONS',ST='STORAGE',SA='SUBAREAS',LO='LOSSES',XS='XSECTIONS';
const batchKinds=[S,INF,J,ST,C],groupOwner=k=>k===INF?S:k;
function groupStart(d,previous){
 const bi=access().base.by;
 const family=[previous?.family,d.filter.group,...batchKinds].find(k=>batchKinds.includes(k)&&bi[groupOwner(k)]?.length);
 if(!family)return fail('工程缺少可分组修改的汇水区、检查井、调蓄池或管渠。|No subcatchments, junctions, storage units or conduits.');
 const tag=previous?.tag??d.filter.tag;
 d.batch={family,tag,limit:previous?.limit??!!tag,rule:previous?.rule||d.filter.rule};
 if(previous){
   d.ring=previous.ring||null;d.all=!!previous.all;
 }
 d.edit=true;
 Object.assign(d.filter,{group:groupOwner(family),column:'0',value:'',test:'all',tag:d.batch.limit?tag||'\u001f':'',rule:d.batch.rule,field:null,op:'set',arg:''});
 tab('query')
}
function groupFinished(keep,count,hits){
 const dialog=document.createElement('dialog'),before=model;
 dialog.className='m7again';dialog.setAttribute('aria-labelledby','m7againTitle');
 dialog.innerHTML='<strong id="m7againTitle">'+T('已修改 |Updated ')+count+' / '+hits+T(' 个匹配对象| matches')+'</strong>'+
  note('继续时将根据本次区域和标签重新匹配。已写入当前模型，旧结果已清除。Ctrl+Z 可撤销本次写入。|Continue with the same region and tag, checked against the new data. Results were cleared. Ctrl+Z undoes this write.')+
  '<div><button type="button" id="m7finish">'+T('结束|Done')+'</button><button type="button" id="m7continue">'+T('继续编辑|Continue editing')+'</button></div>';
 document.body.append(dialog);
 dialog.addEventListener('close',()=>dialog.remove(),{once:true});
 const dismiss=()=>{dialog.close();dialog.remove()};
 dialog.querySelector('#m7finish').onclick=dismiss;
 dialog.querySelector('#m7continue').onclick=()=>{
   dismiss();
   if(model!==before||!Flow7Map.open())return toast(T('模型已变化，请重新圈选。|Model changed. Select the group again.'),true);
   try{groupStart(K.D,keep)}catch(e){message(e.message,true)}
 };
 dialog.showModal()
}
const groupShape={
 CIRCULAR:['圆管|Circular','直径|Diameter'],
 FILLED_CIRCULAR:['底部淤积圆管|Filled circular','直径|Diameter','淤积深度|Fill depth'],
 RECT_CLOSED:['矩形暗渠|Closed rectangle','高度|Height','宽度|Width'],
 RECT_OPEN:['矩形明渠|Open rectangle','高度|Height','宽度|Width','忽略侧壁数|Ignored sides'],
 TRAPEZOIDAL:['梯形|Trapezoidal','高度|Height','底宽|Bottom width','左坡比|Left slope','右坡比|Right slope'],
 TRIANGULAR:['三角形|Triangular','高度|Height','顶宽|Top width'],
 PARABOLIC:['抛物线|Parabolic','高度|Height','顶宽|Top width'],
 POWER:['幂函数|Power','高度|Height','顶宽|Top width','指数|Exponent']
};
function groupSpec(d){
 const family=d.batch.family,u=d.u,fields=[],records=(s,row)=>Inp.fields(s,lang,row,model);
 const opt=k=>upper(model.rows('OPTIONS').filter(r=>same(r[0],k)).at(-1)?.[1]);
 const method=opt(INF)||'HORTON',absolute=opt('LINK_OFFSETS')==='ELEVATION';
 const soilCols=method.includes('GREEN_AMPT')?[1,2,3]:method==='CURVE_NUMBER'?[1,3]:[1,2,3,4,5];
 const from=s=>[...new Set(model.rows(s).map(r=>r[0]))];
 const list=(sec,cols,units=[])=>{
    const names=records(sec);
    for(const i of cols)fields.push({key:sec+i,sec,i,label:(names[i]||'#'+i)+(units[i]?' · '+units[i]:'')});
 };
 const ref=(sec,i,options,label)=>fields.push({key:sec+i,sec,i,label:label||records(sec)[i],options});
 const form=(sec,name)=>fields.push({key:sec,sec,label:T(name)+' …',form:true});
 const l=u.length,rain=u.si?'mm':'in',flow=opt('FLOW_UNITS')||'CFS';
 if(family!==INF)fields.push({key:'tag',sec:'TAGS',i:2,label:T('标签|Tag'),string:true});
 if(family===S){
   ref(S,1,from(R));
   list(S,[3,4,5,6,7],{3:u.area,5:l,7:l});
   ref(S,8,['',...from('SNOWPACKS')]);
   list(SA,[1,2,3,4,5],{3:rain,4:rain});
   ref(SA,6,['OUTLET','IMPERVIOUS','PERVIOUS']);
   list(SA,[7])
 }else if(family===INF){
   list(INF,soilCols,method.includes('GREEN_AMPT')?{1:rain,2:rain+'/h'}:method==='CURVE_NUMBER'?{}:{1:rain+'/h',2:rain+'/h',5:rain});
   form(INF,'整套入渗参数|All infiltration values')
 }else if(family===J||family===ST){
   list(family,family===J?[1,2,3,4,5]:[1,2,3],{1:l,2:l,3:l,4:l,5:l+'²'});
   if(family===ST){
     form(ST,'面积与水深关系|Area vs depth');
     list(ST,[9]); // Apond is deprecated in SWMM 5.1. Keep the original placeholder.
     fields.push({key:'seep',sec:ST,label:T('土壤渗漏参数 …|Seepage parameters …'),form:true})
   }
 }else if(family===C){
   list(C,[3,4,5,6,7,8],{3:l,5:l,6:l,7:flow,8:flow});
   form(XS,'断面形状与尺寸|Cross section');
   list(XS,[6]);list(LO,[1,2,3]);ref(LO,4,['YES','NO']);list(LO,[5],{5:rain+'/h'})
 }
 return {fields,method,absolute,soilCols}
}
function groupNumber(raw){
 if(!/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(String(raw??'').trim())||!finite(raw)||Math.abs(+raw)>1e12)
   fail('请输入有效范围内的十进制数。|Use a finite decimal value in range.');
 return +raw
}
function groupPrepare(d,spec,f,op,values,m=Inp.parse(source)){
 const b=d.batch,sec=f.sec,owner=groupOwner(b.family),target=access().base.by[owner],isTag=sec==='TAGS',
    tagType=({sub:'SUBCATCH',node:'NODE',link:'LINK'})[target[0].t];
 if(!d.hits.length||b.limit&&!b.tag.trim())fail('没有匹配项，请检查区域和标签。|No matches. Check region and tag.');
 if(!['set','mul','add'].includes(op)||op!=='set'&&(isTag||f.form||f.options))fail('此项仅支持替换。|Use Replace for this property.');
 if(b.family===INF&&!['HORTON','MODIFIED_HORTON','GREEN_AMPT','MODIFIED_GREEN_AMPT','CURVE_NUMBER'].includes(spec.method))fail('无法识别入渗方法。|Unsupported infiltration method.');
 const count=new Map();
 for(const o of access().base.items)count.set(keyOf(o),(count.get(keyOf(o))||0)+1);
 const rows=m.rows(sec),targets=new Map(),edits=[],arg=values[0]?.trim(),lid=new Map();
 if(f.options&&(!f.options.includes(arg)||arg&&/[\s;"\x00-\x1f]/.test(arg)))fail('请选择有效的目标。|Select an existing value.');
 if(isTag&&(!arg||/[";\x00-\x1f]/.test(arg)))fail('请输入有效标签，不能包含引号或分号。|Use a tag without quotes or semicolons.');
 if(sec===S&&f.i===3)for(const [id,,n,a] of m.rows('LID_USAGE'))lid.set(upper(id),(lid.get(upper(id))||0)+groupNumber(n)*groupNumber(a));
 for(const r of rows){
   if(isTag&&!same(r[0],tagType))continue;
   const k=upper(r[isTag?1:0]);
   if(targets.has(k))fail('表中有重复编号，请先核对。|Duplicate record in the table.');
   targets.set(k,r)
 }
 const infer=(sec===XS||sec===ST)&&f.form;
 const storageCurves=new Set(sec===ST?m.rows('CURVES').filter(r=>same(r[1],ST)).map(r=>upper(r[0])):[]);
 for(const o of d.hits){
   const id=upper(o.id),bad=()=>{throw Error(o.id+' · '+T('缺少记录或参数不满足约束，整组未写入。|Missing data or invalid parameters. No write.'))};
   if(o.s!==owner||count.get(keyOf(o))!==1)bad();
   let r=targets.get(id);const created=!r,prior=r?.length??0;
   if(!r&&(isTag||sec===LO)){r=isTag?[tagType,o.id,'']:[o.id,'0','0','0','NO','0'];rows.push(r)}
   if(!r||isTag&&r.length!==3)bad();
   let i=f.i,old='',next='';
   if(sec===ST){
     if(!['FUNCTIONAL','TABULAR'].includes(upper(r[4])))bad();
     if(i>=8&&same(r[4],'TABULAR'))i-=2
   }
   if(f.key==='seep'){
     const start=same(r[4],'TABULAR')?6:8,n=values.map(groupNumber);
     if(r.length<start||n.length!==3||n.some(k=>k<0)||n[2]>1)bad();
     old=r.slice(start+2,start+5).join(' ');
     while(r.length<start+2)r.push('0');
     r.splice(start+2,3,...n.map(fixed));
     next=r.slice(start+2,start+5).join(' ')
   }else if(infer){
     const [shape,...rest]=values;
     if(sec===XS){
       if(!Object.hasOwn(groupShape,shape)||rest.length!==groupShape[shape].length-1||r.length<3)bad();
       const a=rest.map(groupNumber),v=a[1];
       if(a[0]<=0||a.some(n=>n<0)||shape==='FILLED_CIRCULAR'&&v>=a[0]||
          shape==='TRAPEZOIDAL'&&v+a[2]+a[3]<=0||shape==='RECT_OPEN'&&![0,1,2].includes(a[2])||
          !['CIRCULAR','FILLED_CIRCULAR','TRAPEZOIDAL'].includes(shape)&&v<=0||shape==='POWER'&&a[2]<=0)bad();
       if(r[7]!=null&&+r[7]!==0&&!same(shape,r[1]))throw Error(o.id+' · '+T('先核对涵洞代码，不能跨形状替换。|Review culvert codes before changing shape.'));
       old=r.slice(1,6).join(' ');
       while(a.length<4)a.push(0);
       r.splice(1,5,shape,...a.map(fixed));next=r.slice(1,6).join(' ')
     }else{
       const size=same(r[4],'TABULAR')?2:4;
       if(r.length<4+size)bad();
       old=r.slice(4,4+size).join(' ');
       if(shape==='TABULAR'){
         if(!storageCurves.has(upper(rest[0])))bad();
         r.splice(4,size,shape,rest[0])
       }else{
         const a=rest.map(groupNumber);
         if(shape!=='FUNCTIONAL'||a.length!==3||a.some(n=>n<0)||a[0]+a[2]===0)bad();
         r.splice(4,size,shape,...a.map(fixed))
       }
       next=r.slice(4,shape==='TABULAR'?6:8).join(' ')
     }
   }else if(f.form&&sec===INF){
     if(spec.soilCols.length!==values.length)bad();
     old=spec.soilCols.map(k=>r[k]??'—').join(' ');
     spec.soilCols.forEach((k,n)=>{if(r[k]==null&&k!==5)bad();r[k]=fixed(groupNumber(values[n]))});
     next=spec.soilCols.map(k=>r[k]).join(' ')
   }else{
     const optStart=sec===ST?(same(r[4],'TABULAR')?6:8):null;
     const defaults=sec===J?{2:0,3:0,4:0,5:0}:sec===ST?{[optStart]:0,[optStart+1]:0}:sec===C?{7:0,8:0}:sec===LO?{4:'NO',5:0}:
       sec===SA?{7:100}:sec===S?{7:0,8:''}:sec===INF?{5:0}:sec===XS?{3:0,4:0,5:0,6:1}:{};
     
     while(r.length<=i){if(!Object.hasOwn(defaults,r.length))bad();r.push(String(defaults[r.length]))}
     old=r[i];
     if(isTag)next=/\s/.test(arg)?'"'+arg+'"':arg;
     else if(f.options)next=arg;
     else{
       const n=groupNumber(arg),base=sec===C&&[5,6].includes(i)&&spec.absolute&&r[i]==='*'?null:groupNumber(r[i]);
       if(base===null&&op!=='set')bad();
       const v=groupNumber(op==='set'?n:op==='add'?base+n:base*n);
       if(v<0&&!((sec===ST||sec===J)&&i===1||sec===C&&(i===7||spec.absolute&&[5,6].includes(i))))bad();
       if((sec===S&&i===4||sec===SA&&[5,7].includes(i))&&v>100)bad();
       if((sec===S&&[3,5].includes(i)||sec===C&&[3,4].includes(i)||sec===SA&&i<=2)&&v<=0)bad();
       if(sec===XS&&(!Number.isInteger(v)||v<=0||v>2147483647))bad();
       if(sec===ST&&i===optStart+1&&v>1)bad();
       if(sec===S&&i===3&&lid.has(id)&&lid.get(id)>v*(d.u.si?10000:43560)+1e-7)bad();
       if(sec===C&&[5,6].includes(i)&&spec.absolute){
         const node=access().base.nodes.get(upper(r[i-4]));
         if(!node||v<groupNumber(node.r[1]))bad();
       }
       next=fixed(v);
       if(base!==null&&+next===base)next=old
     }
     if(old===next){if(created)rows.pop();else r.length=prior;continue}
     if(sec===S&&i===8&&!next)r.splice(i,1);else r[i]=next
   }
   if(sec===INF){
     const a=groupNumber(r[1]),b=spec.method==='CURVE_NUMBER'?0:groupNumber(r[2]),c=groupNumber(r[3]),e=r[4]??0;
     if(spec.soilCols.some(k=>groupNumber(r[k]??0)<0)||(spec.method.includes('GREEN')?b<=0||c>1:spec.method==='CURVE_NUMBER'?a<1||a>100||c<=0:a<b||e<=0))bad()
   }
   if((sec===ST||sec===J)&&[2,3].includes(f.i)&&+r[2]>0&&+r[3]>+r[2])bad();
   if(old!==next)edits.push([o.id,old||'—',next||'—'])
 }
 if(!edits.length)fail('匹配项的值均未改变。|No values changed.');
 
 m.setRows(sec,rows);
 return {edits,text:m.text()}
}
function groupPanel(d){
 const b=d.batch,by=access().base.by;
 if(!b){
   if(batchKinds.some(k=>by[groupOwner(k)]?.length)){
     get('result').insertAdjacentHTML('afterend',tag('batchopen','圈选与标签分组编辑…|Edit by region and tag…','sliders-horizontal'));
     hook('batchopen',()=>groupStart(d))
   }
   return
 }
 const q=d.filter,spec=groupSpec(d),labels=[...new Set(by[q.group].map(o=>d.tags.get(keyOf(o))).filter(Boolean))],
       rules=[['intersect',T('相交或位于区域内|Intersects or inside')],['center',T('标注中心在区域内|Map marker inside')]];
 // Keep the shared region selector, live list, CSV and fit controls. Hide
 // unrelated query filters so only visible conditions affect group updates.
 for(const el of [...get('side').children])el.hidden=!['m7result','m7rows','m7pages'].includes(el.id);
 get('result').insertAdjacentHTML('beforebegin','<div id="m7batch">'+row('<strong>'+T('分组编辑|Group editor')+'</strong>',tag('batchclose','返回查询|Back to query'))+
   field('对象类型|Object type',choose('bfamily',batchKinds.map(k=>[k,nm(k)+'  ·  '+(by[groupOwner(k)]?.length||0)]),b.family))+
   field('圈选依据|Region test',choose('brule',rules,b.rule))+
   row(check('blimit','标签等于|With tag equal to',b.limit),input('btag',b.tag,'text','list="m7taglist" maxlength="100" autocomplete="off"'))+
   '<datalist id="m7taglist">'+labels.map(x=>'<option value="'+E(x)+'"></option>').join('')+'</datalist>'+
   (b.family===INF?note('使用所属汇水区的标签和位置。|Uses the parent subcatchment tag and location.'):'')+
   '<div id="m7bform">'+field('修改属性|Property',choose('bfield',spec.fields.map(f=>[f.key,f.label]),spec.fields[0].key))+
   '<div id="m7beditor"></div></div>'+
   '<details><summary>'+T('如何分组修改？|How to edit a group')+'</summary>'+
   note('仅按对象类型、圈选和标签匹配。未圈选时检查整个工程，包括缺坐标的对象。标签值完整匹配，忽略大小写。|Matches type, region and tag only. Without a region the entire project is checked, even objects without coordinates. Tag comparison is exact, ignoring case.')+
   note('请先预览。只有“确认写入”会改动属性并清空旧结果，随后可继续编辑或用 Ctrl+Z 撤销。底部“应用视图”仅保留圈选与显示。|Preview first. Apply writes model changes and clears results. Continue or undo with Ctrl+Z. Apply view saves only the region and display.')+'</details>'+
   row(tag('bpreview','预览差异|Preview','list-checks'),tag('bapply','确认写入|Apply','check','primary'))+
   '<div id="m7bdiff" aria-live="polite"></div></div>');
 for(const el of get('bfamily').options)el.disabled=!by[groupOwner(el.value)]?.length;
 get('btag').disabled=!b.limit;
 const value=()=>val('btag').trim(),fieldNow=()=>spec.fields.find(f=>f.key===val('bfield'));
 let pending;
 const clear=()=>{pending=null;get('bapply').disabled=true;get('bdiff').replaceChildren()};
 const old=d.clearRelated;d.clearRelated=()=>{old?.();clear()};
 hook('batchclose',()=>{
    d.batch=null;d.edit=false;d.filter.tag=labels.find(x=>b.limit&&same(x,b.tag))||'';tab('query')
 });
 listen('bfamily',family=>groupStart(d,{...b,family,ring:d.ring,all:d.all}));
 listen('brule',x=>{b.rule=q.rule=x;query()});
 const filter=()=>{
    get('btag').disabled=!(b.limit=get('blimit').checked);
    b.tag=value();q.tag=b.limit?b.tag||'\u001f':'';
    query();
    if(b.limit&&!b.tag)message(T('输入完整标签后再预览。|Enter a tag to see matches.'))
 };
 listen('blimit',filter);listen('btag',filter);
 const num=(id,label,v='')=>field(label,input(id,v,'text','inputmode="decimal" autocomplete="off"'));
 const editor=()=>{
   clear();const f=fieldNow(),text=f.string||f.form||f.options;
   let html=field('操作|Action',choose('bop',[['set',T('替换|Replace')],...(text?[]:[['mul',T('乘以|Multiply by')],['add',T('加上|Add')]])],'set'));
   if(f.form){
     if(f.sec===XS)html+=field('断面|Shape',choose('bshape',Object.entries(groupShape).map(([k,a])=>[k,T(a[0])]),'CIRCULAR'))+
       note('按工程长度单位输入，坡比为水平比竖直。保留并联数和原涵洞代码。|Use project lengths. Slopes are horizontal to vertical. Barrels and culvert codes are retained.');
     if(f.sec===ST&&f.key!=='seep')html+=field('面积关系|Area type',choose('bshape',[['FUNCTIONAL',T('函数|Functional')],['TABULAR',T('已有曲线|Tabular')]],'FUNCTIONAL'));
     if(f.key==='seep')html+=note('导水率为零时不计渗漏。|Zero conductivity disables seepage.');
     if(f.sec===INF)html+='<strong>'+E(spec.method)+'</strong>';
     html+='<div id="m7bparams"></div>'
   }else if(f.options)html+=field('替换为|New value',choose('barg',f.options.map(v=>[v,v||T('无|None')]),f.options[0]));
   else html+=field(f.string?'新标签|New tag':'数值|Value',input('barg','','text','maxlength="100" autocomplete="off"'));
   if(f.sec===C&&[5,6].includes(f.i))html+=note(spec.absolute?'当前使用绝对高程。|Current convention is elevation.':'当前使用相对深度。|Current convention is depth.');
   if(f.sec===LO)html+=note('缺少损失记录时按零损失、无止回阀补行。|If missing, add a record with zero losses and no flap gate.');
   get('beditor').innerHTML=html;
   const sub=()=>{
      clear();const kind=val('bshape');
      const rain=d.u.si?'mm':'in';
      const list=f.key==='seep'?[T('吸力水头|Suction')+' · '+rain,T('导水率|Conductivity')+' · '+rain+'/h',T('初始缺水率|Initial deficit')+' (0–1)']:f.sec===XS?groupShape[kind]?.slice(1).map(T):f.sec===ST?['系数 A|Coefficient A','指数 B|Exponent B','常量 C|Constant C'].map(T):spec.soilCols.map(k=>spec.fields.find(x=>x.i===k).label);
      const rows=kind==='TABULAR'?field('面积曲线|Area curve',choose('bcurve',model.rows('CURVES').filter(r=>same(r[1],ST)).map(r=>[r[0],r[0]]),'')):
        list.map((s,i)=>num('bg'+i,s)).join('');
      get('bparams').innerHTML=rows;
      if(kind==='FUNCTIONAL')get('bparams').insertAdjacentHTML('beforeend',note('水面面积 = A × 水深 ^ B + C|Area = A × Depth ^ B + C'))
   };
   if(f.form){sub();listen('bshape',sub)}
 };
 listen('bfield',editor);editor();get('beditor').addEventListener('input',clear);
 const prepare=m=>{
    const f=fieldNow(),values=f.form?[...get('beditor').querySelectorAll('input,select:not(#m7bop)')].map(el=>el.value):[val('barg')];
    return groupPrepare(d,spec,f,val('bop'),values,m)
 };
 hook('bpreview',()=>{
   clear();
   const {edits,text}=prepare();
   pending={serial:d.serial,text};
   const total=edits.length;
   get('bapply').disabled=false;
   get('bdiff').innerHTML='<b>'+T('将修改 |Will change ')+total+' / '+d.hits.length+'</b><div class="m7objects">'+
      edits.slice(0,120).map(([id,from,to])=>'<div><b>'+E(id)+'</b>  '+E(from)+' → '+E(to)+'</div>').join('')+'</div>'+
      (total>120?note('仅列出前 120 条，提交将修改全部匹配的差异。|Showing the first 120 changes. Applying changes all affected records.'):'');
   get('bdiff').scrollIntoView({block:'nearest'});
   message(T('核对编号及原值与新值，确认后清空旧结果。|Check IDs and values. Writing clears previous results.'))
 });
 hook('bapply',()=>{
    const snapshot={...b,ring:d.ring,all:d.all},n=d.hits.length;
    let count=0;
    commit(m=>{
       const result=prepare(m);
       if(!pending||pending.serial!==d.serial||result.text!==pending.text)fail('预览已过期，请重新核对。|Preview expired. Review again.');
       count=result.edits.length
    });
    groupFinished(snapshot,count,n)
 })
}
function relatedEditor(d){
 const owner=d.filter.group,t=access().base.by[owner]?.[0]?.t;
 if(!t||!get('rows'))return;
 const options=[['TAGS',T('对象标签|Tag')]];
 if(owner===S)options.unshift(['INFILTRATION',T('入渗|Infiltration')],['SUBAREAS',T('地表分区|Subareas')],['GAGE',T('雨量计|Rain gage')]);
 if(owner===C)options.unshift(['SECTION',T('管渠断面|Cross section')],['LOSSES',T('局部损失|Losses')]);
 if(owner==='STORAGE')options.unshift(['STORAGE',T('蓄水参数|Storage parameters')]);
 const host=document.createElement('details');host.id='m7moreEdit';get('rows').before(host);
 host.innerHTML='<summary>'+icon('sliders-horizontal')+T('批改附表与引用|Edit related records')+'</summary>'+
  field('匹配组属性|Property set',choose('related7',options,options[0][0]))+
  '<div id="m7relatedBody"></div>';
 const control=()=>{
  const k=val('related7'),sec=k==='GAGE'?S:k==='SECTION'?'XSECTIONS':k;
  const map={sub:'SUBCATCH',link:'LINK',node:'NODE',gage:'GAGE'},type=map[t];
  const method=upper(model.rows('OPTIONS').find(r=>same(r[0],'INFILTRATION'))?.[1]||'HORTON');
  const fields=Inp.fields(sec,lang,k==='STORAGE'?null:model.rows(sec)[0],model);
  const indices=({SUBAREAS:[1,2,3,4,5,6,7],INFILTRATION:method==='CURVE_NUMBER'?[1,3]:method.includes('GREEN')?[1,2,3]:[1,2,3,4,5],GAGE:[1],TAGS:[2],SECTION:[2,3,4,5,6],LOSSES:[1,2,3,4,5],STORAGE:[5,6,7,9]})[k];
  get('relatedBody').innerHTML=field('参数|Parameter',choose('relatedColumn',indices.map(i=>[i,fields[i]||'Field '+i]),indices[0]))+
    '<div id="m7relatedValue"></div>'+note('沿用上方匹配清单及标签。原行缺失、格式混合或计算越界会整批停止。|Uses the query and tag above. Missing, mixed or invalid rows stop the entire edit.')+
    row(tag('relatedReview','预览差异|Preview'),tag('relatedApply','确认写入|Apply changes','','primary'))+'<div id="m7relatedDiff" class="m7objects"></div>';
  const clear=()=>{get('relatedApply').disabled=true;get('relatedDiff').innerHTML=''};
  d.clearRelated=clear;
  const column=()=>{
   const i=+val('relatedColumn'),pick=k==='GAGE'?model.rows(R).map(r=>r[0]):k==='SUBAREAS'&&i===6?['OUTLET','IMPERVIOUS','PERVIOUS']:k==='LOSSES'&&i===4?['YES','NO']:null;
   const text=!!pick||k==='TAGS';
   get('relatedValue').innerHTML=row(choose('relatedOp',[['set',T('替换|Replace')],...(text?[]:[['add',T('加上|Add')],['mul',T('乘以|Multiply')]])],'set'),
    pick?choose('relatedArg',pick.map(x=>[x,x]),pick[0]):input('relatedArg','','text','maxlength="100" placeholder="'+T(text?'输入标签|Enter a tag':'数字|Number')+'"'));
   clear();listen('relatedOp',clear);listen('relatedArg',clear);
   const transform=m=>{
     const rows=m.rows(sec),seen=new Map(),changes=[];
     for(const r of rows){
       if(k==='TAGS'&&!same(r[0],type))continue;
       const id=upper(r[k==='TAGS'?1:0]);if(seen.has(id))fail('存在重复编号，不能批改。|Duplicate record. Review IDs.');seen.set(id,r)
     }
     const shapes=new Set(),v=val('relatedArg')?.trim(),op=val('relatedOp');
     if(!v||!text&&!finite(v)||text&&/[";\x00-\x1f]/.test(v)||pick&&!pick.includes(v))fail('请输入有效属性。|Enter a valid value.');
     if(!d.hits.length)fail('请先筛选对象。|Filter at least one object.');
     for(const o of d.hits){
       let r=seen.get(upper(o.id));
       if(!r&&k==='TAGS'){r=[type,o.id,''];rows.push(r)}
       if(!r||r[i]==null||!text&&!finite(r[i]))throw Error(o.id+' · '+T('缺少字段或附表。|Missing attribute or record.'));
       if(k==='SECTION'){
         shapes.add(upper(r[1]));
         if(shapes.size!==1||!['CIRCULAR','FILLED_CIRCULAR','RECT_CLOSED','RECT_OPEN','TRAPEZOIDAL','TRIANGULAR','PARABOLIC','POWER'].includes(upper(r[1])))fail('仅支持同一种基本几何断面。|Select a single basic geometric shape.');
         const max=({CIRCULAR:2,FILLED_CIRCULAR:3,RECT_CLOSED:3,RECT_OPEN:4,TRAPEZOIDAL:5,TRIANGULAR:3,PARABOLIC:3,POWER:4})[upper(r[1])];
         if(i>max&&i!==6)fail('所选断面未使用此参数。|This shape does not use the selected parameter.')
       }
       if(k==='STORAGE'&&!same(r[4],'FUNCTIONAL'))fail('仅支持函数式蓄水曲线。|Select functional storage shapes.');
       const before=r[i],n=op==='add'?+before+(+v):op==='mul'?+before*v:+v;
       if(!text&&(!Number.isFinite(n)||n<0||n>1e12))fail('数值超出范围。|Value out of range.');
       r[i]=text?(k==='TAGS'&&/\s/.test(v)?'"'+v+'"':v):fixed(n);
       let bad=false;
       if(k==='INFILTRATION'){
         if(method.includes('GREEN'))bad=+r[2]<=0||+r[3]>1;
         else if(method==='CURVE_NUMBER')bad=+r[1]<1||+r[1]>100||+r[3]<=0;
         else bad=+r[1]<+r[2]||+r[4]<=0
       }
       if(k==='SUBAREAS')bad=i<=2&&n<=0||[5,7].includes(i)&&n>100;
       if(k==='SECTION')bad=+r[2]<=0||i===6&&(!Number.isInteger(n)||n<=0)||same(r[1],'FILLED_CIRCULAR')&&+r[3]>=+r[2];
       if(k==='STORAGE')bad=i===9&&n>1;
       if(bad)throw Error(o.id+' · '+T('该参数与当前对象不匹配。|Value conflicts with object parameters.'));
       if(r[i]!==before)changes.push(o.id+'   '+(before||'—')+' → '+r[i])
     }
     if(!changes.length)fail('数值未改变。|No changed records.');
     m.setRows(sec,rows);return changes
   };
   hook('relatedReview',()=>{
     clear();const changes=transform(Inp.parse(source)),serial=d.serial;
     get('relatedDiff').innerHTML=changes.map(E).join('<br>');get('relatedApply').disabled=false;
     message(T('确认将更改 |Review affected records · ')+changes.length);
     hook('relatedApply',()=>{if(serial!==d.serial)fail('匹配项已改变，请重新预览。|Matches changed. Preview again.');commit(transform)})
   })
  };
  listen('relatedColumn',column);column()
 };
 listen('related7',control);control();groupPanel(d)
}
return {route,loadView,relatedEditor,begin,reset,restore,accept,menus,tool,snap,context,pick,validateMove,removeGroup,removePanel,labelPanel,imagePanel,extent,stylePanel,legend,paint}
})();
