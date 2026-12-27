/* Map-object manager. Edits are staged, typed by SWMM object namespace and committed once. */
(() => {
'use strict';
const SUB='SUBCATCHMENTS', GAGE='RAINGAGES', NODES=['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'],
 LINKS=['CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'], TYPES=[SUB,...NODES,...LINKS,GAGE],
 groups={sub:[SUB],gage:[GAGE],node:NODES,link:LINKS},
 aux={sub:['POLYGONS','SUBAREAS','INFILTRATION','COVERAGES','LOADINGS','GROUNDWATER','GWF','LID_USAGE'],node:['COORDINATES','DWF','INFLOWS','TREATMENT','RDII'],link:['VERTICES','XSECTIONS','LOSSES'],gage:['SYMBOLS']},
 tags={node:'Node',link:'Link',sub:'Subcatch',gage:'Gage'},
 tagKind=x=>({NODE:'node',LINK:'link',SUBCATCH:'sub',SUBCATCHMENT:'sub',GAGE:'gage',RAINGAGE:'gage'})[upper(x)],
 kind=s=>Object.keys(groups).find(k=>groups[k].includes(s)),
 unquote=v=>String(v??'').replace(/^"(.*)"$/,'$1'), upper=v=>unquote(v).toUpperCase(),
 eq=(x,y)=>upper(x)===upper(y), norm=x=>String(x??'').trim(), coord=k=>k==='node'?'COORDINATES':k==='gage'?'SYMBOLS':'',
 num=x=>/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(x)&&Number.isFinite(+x),
 token=x=>/^(?:"[^"\r\n]*"|[^\s;"]+)$/.test(x), bytes=x=>new TextEncoder().encode(x).length,
 esc=x=>String(x??'').replace(/[&<>"']/g,y=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[y])),
 pair=en=>s=>s.split('|')[en?1:0]||s.split('|')[0];
function locate(text){
 const lines=[],map=new Map(),heads=new Map();
 let section='';
 for(const m of text.matchAll(/([^\r\n]*)(\r\n|\n|\r|$)/g)){
  if(!m[0])continue;
  const i=lines.length,raw=m[1],eol=m[2],h=raw.match(/^\s*\[([^\]]+)\]/);
  if(h){section=h[1].trim().toUpperCase();heads.set(section,(heads.get(section)||0)+1)}
  const tokens=[],spans=[];
  if(!h)for(const p of raw.matchAll(/(?:[^\s;"]+|"[^"]*")+(?=\s|;|$)|;.*$|"[^"]*$/g)){
   if(p[0][0]===';')break;
   tokens.push(p[0]);spans.push(p.index)
  }
  const l={raw,eol,section,tokens,spans,i,head:!!h};
  lines.push(l);
  if(tokens.length){
   if(!map.has(section))map.set(section,[]);
   map.get(section).push(l)
  }
 }
 return {lines,rows:k=>map.get(k)||[],heads}
}
function rewrite(l,vs){
 let out='',end=0;
 for(let j=0;j<l.tokens.length;j++){
  const k=l.spans[j];if(j<vs.length)out+=l.raw.slice(end,k)+vs[j];end=k+l.tokens[j].length
 }
 return out+(vs.length>l.tokens.length?'  '+vs.slice(l.tokens.length).join('  '):'')+l.raw.slice(end)
}
// Non-data comments immediately before an object move with the object. Preserve headings and metadata.
function description(lines,r){
 const notes=[];
 if(r)for(let j=r.i-1;j>=0;j--){
  const m=lines[j].raw.match(/^\s*;(?![;@]) ?(.*)$/);
  if(!m||/^\s*(?:[-=]{3}|SWMM_|FLOWLINE|@)/i.test(m[1]))break;
  notes.unshift(m[1])
 }
 return notes
}
function create(text,en=false){
 const t=pair(en),fail=(s,x='')=>{throw Error(t(s)+(x?' · '+x:''))},lang=en?'en':'zh';
 if(typeof text!=='string')fail('没有可编辑的工程。|No editable project.');
 const {lines,rows,heads}=locate(text),m=Inp.parse(text),eol=m.eol||'\n',items=[],ids={},tagMap=new Map();
 for(const k in groups)ids[k]=new Map();
 for(const l of rows('TAGS')){
  const [type,id]=l.tokens,k=tagKind(type);if(!k)continue;
  const name=k+'_'+upper(id);if(!tagMap.has(name))tagMap.set(name,[]);tagMap.get(name).push(l)
 }
 const tagged=(k,id)=>tagMap.get(k+'_'+upper(id))||[];
 for(const s of TYPES){
  const k=kind(s);
  for(const l of rows(s)){
   const id=unquote(l.tokens[0]),key=upper(id);
   if(!ids[k].has(key))ids[k].set(key,[]);
   ids[k].get(key).push(l);
   items.push({section:s,id,tag:unquote(tagged(k,id)[0]?.tokens?.slice(2).join(' ')),note:description(lines,l).join('\n')})
  }
 }
 const find=(k,id)=>ids[k]?.get(upper(id))||[],has=(k,id)=>find(k,id).length>0;
 function row(s,id){
  const r=find(kind(s),id);
  if(!r.length||r[0].section!==s)fail('对象不存在，请重新选择。|Object not found. Reselect it.',id);
  if(r.length!==1)fail('同类对象重名，请先在数据表处理。|Duplicate object ID. Resolve in the data table.',id);
  return r[0]
 }
 function refs(k,id){
  const a=[],seen=new Set();
  function hit(l,i,ambiguous=false){
   if(!eq(l.tokens[i],id))return;
   const key=l.i+','+i;
   if(!seen.has(key)){a.push({l,i,ambiguous});seen.add(key)}
  }
  const column=(s,i)=>{for(const l of rows(s))hit(l,i)};
  for(const s of aux[k])column(s,0);
  for(const l of tagged(k,id))hit(l,1);
  if(k==='node'){
   for(const s of LINKS){column(s,1);column(s,2)}
   column('GROUNDWATER',2)
  }
  if(k==='node'||k==='sub'){
   const both=has(k==='node'?'sub':'node',id);
   for(const [s,i] of [[SUB,2],['LID_USAGE',9],['LABELS',3]])for(const l of rows(s))hit(l,i,both)
  }
  if(k==='sub'){
   for(const l of rows('OUTFALLS'))hit(l,['FREE','NORMAL'].includes(upper(l.tokens[2]))?4:5);
   for(const l of rows('SNOWPACKS'))if(eq(l.tokens[1],'REMOVAL'))hit(l,8)
  }
  if(k==='link'){
   column('DIVIDERS',2);
   for(const l of rows('PROFILES'))for(let j=1;j<l.tokens.length;j++)hit(l,j)
  }
  if(k==='gage'){
   column(SUB,1);
   for(const l of rows('HYDROGRAPHS'))if(l.tokens.length===2)hit(l,1)
  }
  const types={NODE:'node',LINK:'link',CONDUIT:'link',ORIFICE:'link',PUMP:'link',WEIR:'link',OUTLET:'link',GAGE:'gage',SUBCATCHMENT:'sub'};
  for(const l of rows('CONTROLS')){
   const v=l.tokens;
   if(!/^(IF|AND|OR|THEN|ELSE)$/.test(upper(v[0])))continue;
   for(let j=1;j+1<v.length;j++){
    if((j===1||/^(?:=|<>|<=|>=|<|>)$/.test(v[j-1]))&&types[upper(v[j])]===k)hit(l,j+1)
   }
  }
  for(const l of rows('REPORT')){
   const v=l.tokens;
   if(({NODES:'node',LINKS:'link',SUBCATCHMENTS:'sub'})[upper(v[0])]!==k)continue;
   if(['ALL','NONE'].includes(upper(v[1])))continue;
   for(let j=1;j<v.length;j++)hit(l,j)
  }
  return a
 }
 const opt=Object.fromEntries(rows('OPTIONS').map(l=>l.tokens.map(upper))),si=!['CFS','GPM','MGD'].includes(opt.FLOW_UNITS||'CFS');
 function defaults(s){
  const [a='',b='']=Array.from(ids.node.values(),v=>v[0].tokens[0]),h=si?3:10;
  const v={
   SUBCATCHMENTS:[rows(GAGE)[0]?.tokens[0]||'',a,si?1:2.5,50,si?100:330,1,0],
   RAINGAGES:['INTENSITY','0:10',1,'TIMESERIES',rows('TIMESERIES')[0]?.tokens[0]||''],
   JUNCTIONS:[0,h,0,0,0],OUTFALLS:[0,'FREE','NO'],STORAGE:[0,h,0,'FUNCTIONAL',0,0,si?100:1000,0,0],
   DIVIDERS:[0,'','OVERFLOW',h,0,0,0],
   CONDUITS:[a,b,si?100:330,.013,0,0,0,0],PUMPS:[a,b,'*','ON',0,0],ORIFICES:[a,b,'SIDE',0,.65,'NO',0],
   WEIRS:[a,b,'TRANSVERSE',0,3.33,'NO',0,0,'YES'],OUTLETS:[a,b,0,'FUNCTIONAL/DEPTH',1,1,'NO']
  };
  return v[s].map(String)
 }
 function draft(s,id,mode=id?'edit':'new'){
  if(!TYPES.includes(s)||!['new','edit','copy'].includes(mode))fail('对象类型不适用。|Unsupported object type.');
  const k=kind(s),r=mode==='new'?null:row(s,id),old=r?unquote(r.tokens[0]):'',meta=tagged(k,old),p=rows(coord(k)).filter(l=>eq(l.tokens[0],old));
  if(meta.length>1||p.length>1)fail('标签或坐标重复，请先在数据表修正。|Resolve duplicate tags or coordinates in the data table.',old);
  let name=old;
  if(mode!=='edit'){
   const prefix={SUBCATCHMENTS:'S',CONDUITS:'C',JUNCTIONS:'J',WEIRS:'W',ORIFICES:'Or',OUTFALLS:'Out',OUTLETS:'OL',STORAGE:'ST',DIVIDERS:'D',PUMPS:'P',RAINGAGES:'RG'}[s];
   let i=1;do{name=prefix+i++}while(has(k,name)||(k==='node'||k==='sub')&&(has('node',name)||has('sub',name)))
  }
  return {section:s,original:old,mode,id:name,tag:unquote(meta[0]?.tokens?.slice(2).join(' ')),note:description(lines,r).join('\n'),fields:r?r.tokens.slice(1):defaults(s),x:p[0]?.tokens[1]||'',y:p[0]?.tokens[2]||'',dx:'0',dy:'0',extra:false}
 }
 function checkRow(s,a){
  const required=(i,pred=true)=>{if(!a[i]||!pred)fail('请核对必填属性或引用。|Verify required field or reference.',s+' / '+i)};
  const numeric=(i,min=-Infinity,max=Infinity)=>{if(a[i]!==undefined&&(!num(a[i])||+a[i]<min||+a[i]>max))fail('属性须为范围内的有效数值。|Use a number in range.',s+' / '+i)};
  const choice=(i,set)=>required(i,set.includes(upper(a[i])));
  const ref=(i,sec)=>required(i,rows(sec).some(l=>eq(l.tokens[0],a[i])));
  const gate=i=>{if(a[i])choice(i,['YES','NO'])};
  if(s===SUB){
   for(const i of [3,4,5,6,7])numeric(i,0,i===4?100:Infinity);
   if(a[8]&&a[8]!=='*')ref(8,'SNOWPACKS');
   if(eq(a[2],a[0]))fail('不能向自己排水。|A subcatchment cannot drain to itself.');
  }else if(s===GAGE){
   choice(1,['INTENSITY','VOLUME','CUMULATIVE']);numeric(3,0);choice(4,['FILE','TIMESERIES']);
   required(2,num(a[2])?+a[2]>0:/^\d+:[0-5]?\d(?::[0-5]?\d)?$/.test(a[2])&&a[2].split(':').some(x=>+x>0));
   if(eq(a[4],'TIMESERIES'))ref(5,'TIMESERIES');else choice(7,['IN','MM'])
  }else if(NODES.includes(s)){
   numeric(1);
   if(s==='JUNCTIONS')for(let i=2;i<=5;i++)numeric(i,0);
   if(s==='OUTFALLS'){
    choice(2,['FREE','NORMAL','FIXED','TIDAL','TIMESERIES']);
    const type=upper(a[2]),i=['FREE','NORMAL'].includes(type)?3:4;
    if(type==='FIXED'){required(3);numeric(3)}
    if(['TIDAL','TIMESERIES'].includes(type))ref(3,type==='TIDAL'?'CURVES':'TIMESERIES');
    gate(i);if(a[i+1]&&a[i+1]!=='*')ref(i+1,SUB)
   }
   if(s==='STORAGE'){
    numeric(2,0);numeric(3,0);choice(4,['TABULAR','FUNCTIONAL']);
    if(eq(a[4],'TABULAR'))ref(5,'CURVES');
    else{required(7);for(let i=5;i<=7;i++)numeric(i)}
   }
   if(s==='DIVIDERS'){choice(3,['OVERFLOW','CUTOFF','TABULAR','WEIR']);required(2,has('link',a[2]));if(eq(a[3],'TABULAR'))ref(4,'CURVES')}
  }else if(s==='CONDUITS'){
   numeric(3,0);numeric(4,0);numeric(7);numeric(8,0);
   for(const i of [5,6])if(a[i]!=='*')numeric(i)
  }else if(s==='PUMPS'){
   if(a[3]&&a[3]!=='*')ref(3,'CURVES');
   if(a[4])choice(4,['ON','OFF']);numeric(5,0);numeric(6,0)
  }else if(s==='WEIRS'||s==='ORIFICES'){
   choice(3,s==='WEIRS'?['TRANSVERSE','SIDEFLOW','V-NOTCH','TRAPEZOIDAL','ROADWAY']:['SIDE','BOTTOM']);
   numeric(4);numeric(5,0);gate(6);numeric(7,0);
   if(s==='WEIRS'){numeric(8);gate(9)}
  }else if(s==='OUTLETS'){
   numeric(3);
   if(/^TABULAR(?:\/(?:DEPTH|HEAD))?$/i.test(a[4])){ref(5,'CURVES');gate(6)}
   else{required(4,/^FUNCTIONAL(?:\/(?:DEPTH|HEAD))?$/i.test(a[4]));numeric(5,0);required(6);numeric(6);gate(7)}
  }
 }
 function order(s,id,action){
  const r=row(s,id),arr=rows(s),from=arr.indexOf(r),ordered=arr.slice(),to=from+(action==='up'?-1:1);
  if(heads.get(s)!==1)fail('请先整理重复区段。|Consolidate repeated sections first.',s);
  if(rows('FILES').some(l=>eq(l.tokens[0],'USE')&&['HOTSTART','RUNOFF','RDII','INFLOWS'].includes(upper(l.tokens[1]))))fail('请先核对并移除外部输入接口，避免重排后数据错配。|Detach input interfaces before reordering objects.');
  if(action==='asc'||action==='desc'){
   const cmp=new Intl.Collator('en',{numeric:true,sensitivity:'base'});
   ordered.sort((x,y)=>cmp.compare(unquote(x.tokens[0]),unquote(y.tokens[0]))*(action==='asc'?1:-1))
  }else{
   if(!['up','down'].includes(action)||to<0||to>=ordered.length)fail('已经到达边界。|Already at the end of the list.');
   [ordered[from],ordered[to]]=[ordered[to],ordered[from]]
  }
  const out=lines.map(l=>l.raw+l.eol);
  const chunk=l=>lines.slice(l.i-description(lines,l).length,l.i+1);
  arr.forEach((l,i)=>{
   const group=chunk(ordered[i]);for(const old of chunk(l))out[old.i]='';
   out[l.i]=group.map((g,j)=>g.raw+(j===group.length-1?l.eol:g.eol||eol)).join('')
  });
  return {text:out.join(''),id,section:s,count:arr.length}
 }
 function propose(d){
  const {section:s,mode,original:old}=d,k=kind(s),id=norm(d.id),prior=draft(s,old,mode),r=old?row(s,old):null,adding=mode!=='edit',renaming=!adding&&id!==old;
  if(mode==='new'&&old)fail('新增对象不能带原编号。|New objects must not have a prior ID.');
  if((adding||renaming)&&(!id||/[\s";\[\]*\x00-\x1f]/.test(id)||bytes(id)>31||/^(ALL|NONE)$/i.test(id)))fail('编号须为 1 至 31 字节，不能含空白、引号、分号、星号、中括号或使用 ALL、NONE。|Use 1–31 bytes without spaces, quotes, semicolons, asterisks, brackets, ALL or NONE.');
  if((adding||!eq(id,old))&&(has(k,id)||((k==='node'||k==='sub')&&(has('node',id)||has('sub',id)))))fail('编号已占用或会产生出口歧义。|ID in use or ambiguous outlet.',id);
  if((adding||!eq(id,old))&&refs(k,id).length)fail('此编号已被孤立记录引用，先核对数据表。|This ID has existing dangling references. Check the data table.',id);
  if((adding||renaming)&&rows('FILES').some(l=>['INFLOWS','HOTSTART','RDII','RUNOFF','RAINFALL'].includes(upper(l.tokens[1]))&&eq(l.tokens[0],'USE')))fail('正读取外部接口。请先核对编号与顺序，再切换或移除接口。|Review and detach input interface files before changing IDs.');
  const changed=new Map(),out=lines.map(l=>l.raw+l.eol),counts={},newRows=new Map();
  const change=l=>{if(!changed.has(l.i))changed.set(l.i,l.tokens.slice());return changed.get(l.i)};
  const add=(a,v)=>{if(!newRows.has(a))newRows.set(a,[]);newRows.get(a).push(v)};
  const replace=(l,i)=>{change(l)[i]=l.tokens[i].startsWith('"')?'"'+id+'"':id;counts[l.section]=(counts[l.section]||0)+1};
  const note=String(d.note??'').replace(/\r\n?/g,'\n'),tag=norm(d.tag);
  if((adding||note!==prior.note)&&note.split('\n').some(x=>bytes(x)>900||/^\s*(?:[;@]|[-=]{3}|SWMM_|FLOWLINE)/i.test(x)||/[\0]/.test(x)))fail('说明行过长或使用了保留前缀，请改为普通文字。|Use short plain lines without section or metadata prefixes.');
  if((adding||tag!==prior.tag)&&tag&&(/[\s;"\[\]\0]/.test(tag)||bytes(tag)>31))fail('请使用不带空格的短标签，最多 31 字节。|Use a single tag without spaces, up to 31 bytes.');
  if(!Array.isArray(d.fields))fail('缺少属性。|Properties are missing.');
  const vs=d.fields.map(norm);while(vs.length&&!vs.at(-1))vs.pop();
  if(!vs.length||vs.some(x=>!token(x)||/[\r\n\0]/.test(x))||bytes(vs.join('  '))>930)fail('属性缺项、引号未配对或过长。请补全中间字段，路径含空格时加双引号。|Complete intermediate fields, quote paths with spaces and check line length.');
  const data=[r&&!renaming&&!adding?r.tokens[0]:id,...vs];
  if(adding||JSON.stringify(prior.fields)!==JSON.stringify(vs))checkRow(s,data);
  if(renaming){
   for(const {l,i,ambiguous} of refs(k,old)){
    if(ambiguous)fail('同名节点和汇水区使引用不明确。|Ambiguous reference to node and subcatchment.',l.section);
    replace(l,i)
   }
  }
  const notes=note?note.split('\n').map(x=>'; '+x):[];
  if(adding){
   for(const line of notes)add(s,line);
   add(s,data.join('  '))
  }else{
   changed.set(r.i,data);
   if(note!==prior.note)for(let j=r.i-description(lines,r).length;j<r.i;j++)out[j]=''
  }
  const label=adding?null:tagged(k,old)[0];
  if(adding||tag!==prior.tag){
   if(!label){if(tag)add('TAGS',[tags[k],id,tag].join('  '))}
   else if(tag)changed.set(label.i,[label.tokens[0],id,tag]);
   else {changed.delete(label.i);const comment=label.raw.slice(label.spans.at(-1)+label.tokens.at(-1).length).trim();out[label.i]=comment?comment+label.eol:''}
  }
  const xy=coord(k);
  if(xy){
   const [x,y]=[d.x,d.y].map(norm),existing=adding?null:rows(xy).find(l=>eq(l.tokens[0],old));
   if(x||y||existing){
    if(!num(x)||!num(y))fail('坐标须成对填写有效数值。|Enter both numeric map coordinates.');
    if(!existing)add(xy,[id,x,y].join('  '));
    else if(x!==prior.x||y!==prior.y)change(existing).splice(1,2,x,y)
   }
  }
  if(mode==='copy'){
   for(const sec of aux[k]){
    if(sec===xy||!d.extra&&!['POLYGONS','VERTICES','XSECTIONS','LOSSES','SUBAREAS','INFILTRATION'].includes(sec))continue;
    for(const l of rows(sec)){
     if(!eq(l.tokens[0],old))continue;
     const vals=[id,...l.tokens.slice(1)];
     if(sec==='POLYGONS'||sec==='VERTICES'){
      if(![d.dx,d.dy,vals[1],vals[2]].every(num))fail('位移或原顶点不是有效数值。|Check offsets and original vertices.');
      for(let j=1;j<=2;j++){const delta=+(j===1?d.dx:d.dy);if(delta)vals[j]=String(+vals[j]+delta);if(!num(vals[j]))fail('位移超出范围。|Invalid offset.')}
     }
     if(sec==='LID_USAGE'&&vals[8]&&!['*','""'].includes(vals[8]))fail('原设施有单独报告文件，请取消附属记录复制并另设报告路径。|Separate LID report paths must not be reused. Clear optional records and set a new path later.');
     add(sec,vals.join('  '))
    }
   }
  }
  if(mode==='new'){
   if(['CONDUITS','ORIFICES','WEIRS'].includes(s))add('XSECTIONS',[id,...(s==='WEIRS'?['RECT_OPEN',si?.6:2,si?1:3]:['CIRCULAR',si?.6:2,0]),0,0,1].join('  '));
   if(s===SUB){
    const type=opt.INFILTRATION||'HORTON';
    add('SUBAREAS',[id,.014,.15,si?1.5:.06,si?4:.16,25,'OUTLET'].join('  '));
    add('INFILTRATION',[id,...(type.includes('GREEN')?(si?[90,6,.3]:[3.5,.24,.3]):type.includes('CURVE')?[75,0,7]:si?[70,5,4,7,0]:[3,.2,4,7,0])].join('  '))
   }
  }
  for(const [i,vals] of changed){
   const l=lines[i],value=rewrite(l,vals);
   if(bytes(value)>1022&&value!==l.raw)fail('修改后数据行过长。|Edited row too long.',l.section);
   out[i]=(r===l&&!adding&&note!==prior.note&&notes.length?notes.join(eol)+eol:'')+value+l.eol
  }
  // Insert records immediately after existing ones. Leave other sections, comments and EOLs intact.
  let tail='';
  for(const [sec,values] of newRows){
   const pos=rows(sec).at(-1)?.i??lines.find(l=>l.head&&l.section===sec)?.i;
   if(pos===undefined)tail+=eol+'['+sec+']'+eol+values.join(eol)+eol;
   else out[pos]+=(out[pos].endsWith('\n')||out[pos].endsWith('\r')?'':eol)+values.join(eol)+eol
  }
  const result=out.join('')+tail,before=Inp.check(m,lang),after=Inp.check(Inp.parse(result),lang);
  const seen=new Map();
  for(const x of before){const key=x.section+'\n'+x.message;seen.set(key,(seen.get(key)||0)+1)}
  for(const x of after){const key=x.section+'\n'+x.message;if(!(seen.get(key)>0))throw Error(x.section+' · '+x.message);seen.set(key,seen.get(key)-1)}
  return {text:result,section:s,id,counts,added:Object.fromEntries(Array.from(newRows,([key,a])=>[key,a.length]))}
 }
 return {items,draft,order,propose,refs:(s,id)=>refs(kind(s),id).map(({l,i,ambiguous})=>({section:l.section,row:l.i+1,field:i+1,ambiguous})),model:m,units:opt.FLOW_UNITS||'CFS',mapUnits:rows('MAP').find(l=>eq(l.tokens[0],'UNITS'))?.tokens[1]||'?'};
}
function open(initial,id){
 const en=typeof lang!=='undefined'&&lang==='en',t=pair(en),local=en?'en':'zh',name=s=>Inp.name(s,local);
 if(document.querySelector('#manage7')?.open)return;
 if(typeof running!=='undefined'&&running){toast(t('请等模拟完成。|Wait for the simulation to finish.'));return}
 if(document.querySelector('#applyProps.pending')){toast(t('请先应用地图属性。|Apply pending map edits first.'));return}
 const el=document.createElement('dialog');el.id='manage7';document.body.append(el);
 const $=q=>el.querySelector(q),all=q=>Array.from(el.querySelectorAll(q));
 let base=source,db=create(base,en),active=TYPES.includes(initial)?initial:'JUNCTIONS',current='',filter='',f=null,dirty=false,history=[],forward=[],hold=null;
 const button=(a,label,cls='',off=false)=>'<button type="button" data-mg="'+a+'" class="'+cls+'"'+(off?' disabled':'')+'>'+esc(t(label))+'</button>';
 const link=(s,x)=>'<option value="'+s+'"'+(s===x?' selected':'')+'>'+esc(name(s))+'</option>';
 const safe=()=>{if(source!==base||typeof running!=='undefined'&&running)throw Error(t('模型已变化或正在计算，请关闭后重新打开。|Model changed or running. Close and reopen.'))};
 function guard(action){try{const result=action();if(result&&result.catch)result.catch(error)}catch(e){error(e)}}
 function error(e){const b=$('.mg-status');b.textContent=e.message||String(e);b.classList.add('err')}
 function status(x=''){const b=$('.mg-status');b.textContent=x;b.classList.remove('err')}
 function input(label,key,val,more=''){return '<label><span>'+esc(label)+'</span><input spellcheck="false" data-prop="'+key+'" value="'+esc(val)+'" '+more+'></label>'}
 function showPrompt(label,detail,action,labelOk='确认|Confirm'){
  hold=action;const b=$('.mg-confirm');b.hidden=false;
  b.innerHTML='<div><h3>'+esc(t(label))+'</h3><p>'+esc(detail)+'</p><div>'+button('back','返回|Back')+button('yes',labelOk,'mg-primary')+'</div></div>';
  $('.mg-shell').inert=true;b.querySelector('button').focus()
 }
 function closePrompt(){hold=null;$('.mg-confirm').hidden=true;$('.mg-shell').inert=false}
 function leave(next){if(!dirty)return next();showPrompt('放弃尚未应用的修改？|Discard pending edits?',t('当前表格里的改动尚未写入模型。|Your changes have not yet been applied.'),()=>{dirty=false;return next()},'放弃修改|Discard edits')}
 function panel(){
  el.innerHTML='<div class="mg-shell"><header><div><h2>'+t('对象管理|Object manager')+'</h2><span>'+esc(db.units)+' · '+t('地图单位|Map units')+' '+esc(db.mapUnits)+'</span></div>'+button('undo','撤销|Undo','',!history.length)+button('redo','重做|Redo','',!forward.length)+button('close','关闭|Close')+'</header>'+
   '<div class="mg-split"><aside><select id="mgSec" aria-label="'+t('对象类型|Object type')+'">'+TYPES.map(s=>link(s,active)).join('')+'</select>'+
   '<input type="search" id="mgSearch" placeholder="'+t('查编号、标签或说明|Find ID, tag or description')+'" value="'+esc(filter)+'"><label class="mg-check"><input type="checkbox" id="mgAll">'+t('搜索全部类型|Search all types')+'</label>'+
   '<div class="mg-count"></div><div class="mg-list" role="list"></div><div class="mg-nav">'+button('up','上移|Up')+button('down','下移|Down')+button('asc','升序|A–Z')+button('desc','降序|Z–A')+'</div></aside>'+
   '<main></main></div><footer><span role="status" class="mg-status"></span>'+button('reset','还原|Reset')+button('apply','应用修改|Apply','mg-primary')+'</footer></div><div class="mg-confirm" hidden></div>'
 }
 function list(){
  const q=upper(filter.trim()),every=$('#mgAll').checked;
  const data=db.items.filter(o=>(every||o.section===active)&&(!q||[o.id,o.tag,o.note].some(x=>upper(x).includes(q))));
  if(q)data.sort((a,b)=>Number(eq(b.id,q))-Number(eq(a.id,q)));
  $('.mg-count').textContent=data.length+' '+t('条记录|records')+(q?' · '+t('已筛选|filtered'):'');
  const found=data.findIndex(x=>x.section===active&&eq(current,x.id)),start=Math.max(0,Math.floor(Math.max(0,found)/250)*250);
  const items=$('.mg-list');
  function render(offset){
   const a=data.slice(offset,offset+250);
   items.innerHTML=(offset?button('prev','上一页|Previous'):'')+a.map(x=>
    '<button data-id="'+esc(x.id)+'" data-sec="'+x.section+'" aria-current="'+(x.section===active&&eq(current,x.id))+'" title="'+esc(x.note||x.id)+'"><strong>'+esc(x.id)+'</strong><small>'+esc(every?name(x.section):x.tag)+'</small></button>'
   ).join('')+(offset+250<data.length?button('next','下一页|Next'):'');
   const prev=items.querySelector('[data-mg="prev"]'),next=items.querySelector('[data-mg="next"]');
   if(prev)prev.onclick=e=>{e.stopPropagation();render(offset-250)};
   if(next)next.onclick=e=>{e.stopPropagation();render(offset+250)};
   items.scrollTop=0
  }
  render(start);
  const group=db.items.filter(x=>x.section===active),i=group.findIndex(x=>eq(x.id,current));
  for(const b of all('.mg-nav button'))b.disabled=!!q||every||i<0||group.length<2||b.dataset.mg==='up'&&i===0||b.dataset.mg==='down'&&i===group.length-1;
  items.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'})
 }
 function nearby(s,id){
  const k=kind(s),links=[];
  const add=(sec,target,direction,title)=>{
   links.push('<button type="button" data-near data-sec="'+esc(sec)+'" data-id="'+esc(target)+'"><small>'+esc(name(sec))+'</small><strong>'+esc(title)+'</strong><span>'+esc(direction)+'</span></button>')
  };
  if(k==='node'){
   for(const sec of LINKS)for(const [code,from,to] of db.model.rows(sec)){
    if(eq(from,id)||eq(to,id))add(sec,unquote(code),unquote(from)+' → '+unquote(to),unquote(code))
   }
  }else if(k==='link'){
   const endpoints=db.model.rows(s).find(r=>eq(r[0],id))?.slice(1,3)||[];
   endpoints.forEach((target,i)=>{
    for(const sec of NODES)if(db.model.rows(sec).some(r=>eq(r[0],target)))add(sec,unquote(target),t(i?'终点|End':'起点|Start'),unquote(target))
   })
  }else return '';
  return '<details class="mg-near" open><summary>'+t(k==='node'?'相邻管段|Adjacent links':'端点节点|Endpoint nodes')+' · '+links.length+'</summary>'+
   '<small>'+t('按模型连接方向列出，与实际水流方向可能不同。|Declared directions may differ from actual flow.')+'</small>'+
   '<div>'+links.join('')+'</div></details>'
 }
 function props(){
  const wrap=$('main'),s=active,k=kind(s);
  wrap.innerHTML='<div class="mg-tools"><h3>'+esc(name(s))+'</h3>'+button('new','新增|New')+button('copy','复制|Duplicate','',!current)+button('locate','地图定位|Locate','',!current)+'</div>';
  if(!f){wrap.innerHTML+='<p>'+t('请选择已有对象或新增。|Choose an object or create one.')+'</p>';return}
  const fields=Inp.fields(s,local,[f.id,...f.fields],db.model),labels=fields.slice(1),columns=Math.max(labels.length,f.fields.length);
  const note=t('说明|Description'),tag=t('标签|Tag'),coordinate=coord(k),translatable=f.mode==='copy'&&['link','sub'].includes(k);
  const ref=f.mode==='edit'?db.refs(s,current):[];
  const text=ref.map(v=>v.section+' · '+v.row+' / '+v.field+(v.ambiguous?' ?':'')).join('\n');
  const info=[
   f.mode==='new'?t('新增使用示例参数。请检查流量制式、几何与各项参数。|New objects use sample values. Check units, geometry and all parameters.'):'',
   f.mode==='copy'?t('副本有独立编号。外部对象的指向、报告范围及控制规则不跟随复制。|The new ID does not inherit external references, report selections or rules.'):'',
   f.mode==='copy'&&k==='sub'?t('复制地表、入渗及边界。面积另计，请避免重叠。|Copies subareas, infiltration and boundary. Avoid overlap and double counting.'):'',
   f.mode==='copy'&&k==='link'?t('复制断面、局部损失与折点。位移只移动折点，端点取自所选节点。|Copies cross section, losses and bends. Offsets move bends only. Endpoints use their nodes.'):'',
   f.mode==='new'&&s===SUB?t('按当前方法增加示例地表与入渗，未绘边界。|Adds sample subareas and infiltration without a boundary.'):'',
   f.mode==='new'&&['CONDUITS','ORIFICES','WEIRS'].includes(s)?t('同步添加示例断面，请核对断面和尺寸。|A sample cross section will be added. Check shape and dimensions.'):'',
   f.mode==='new'&&s==='DIVIDERS'?t('分流管必须从该分流节点引出，请另行连接。|Connect the diversion link from this divider separately.'):'',
   t('坐标使用底图单位，改坐标不改长度、面积或高程。|Map coordinates do not change length, area or elevation.'),
   t('名称联动限已知 INP 引用。另请检查外部文件与交接包。|Only known INP references follow a rename. Check external files and handoff packages.')
  ].filter(Boolean);
  wrap.innerHTML+='<div class="mg-mode">'+esc(t({edit:'编辑|Editing',new:'新增|New',copy:'复制自|Copy of'}[f.mode]))+' '+esc(f.original)+'<small>['+s+']</small></div>'+
   (f.mode==='edit'?nearby(s,current):'')+
   '<div class="mg-grid mg-identity">'+input(t('对象编号|Object ID'),'id',f.id)+input(tag,'tag',f.tag)+'</div>'+
   '<label><span>'+note+'</span><textarea data-prop="note" rows="2" spellcheck="false">'+esc(f.note)+'</textarea></label>'+
   (coordinate?'<div class="mg-grid">'+input('X','x',f.x)+input('Y','y',f.y)+'</div>':'')+
   (translatable?'<div class="mg-grid">'+input(t('水平位移 ΔX|Offset ΔX'),'dx',f.dx)+input(t('垂直位移 ΔY|Offset ΔY'),'dy',f.dy)+'</div>':'')+
   (f.mode==='copy'&&['node','sub'].includes(k)?'<label class="mg-check"><input type="checkbox" data-prop="extra">'+t(k==='node'?'也复制节点入流、处理与 RDII|Also copy inflows, treatment and RDII':'也复制设施、地下水、土地利用与负荷|Also copy LID, groundwater, land uses and loads')+'</label>':'')+
   '<div class="mg-grid mg-fields">'+Array.from({length:columns},(_,i)=>input(labels[i]||t('字段|Field')+' '+(i+2),i,f.fields[i]??'')).join('')+'</div>'+
   (f.mode==='edit'?'<details><summary>'+t('联动字段|Linked fields')+' · '+ref.length+'</summary><small>'+t('区段 · 原文行号 / 字段序号|Section · Line / Field')+'</small><pre>'+esc(text)+'</pre></details>':'')+
   '<p>'+esc(info.join(' '))+'</p>';
  wrap.scrollTop=0
 }
 function select(sec,object,mode,notice=''){
  active=sec;current=object??db.items.find(o=>o.section===active)?.id??'';dirty=false;f=null;
  $('#mgSec').value=active;
  list();status(notice);
  try{if(current||mode==='new')f=db.draft(sec,current,mode)}catch(e){error(e)}
  props();
  $('[data-mg="apply"]').disabled=!f;
  if(f&&mode&&mode!=='edit'){dirty=true;$('[data-prop="id"]').select()}
 }
 function reload(s,id,msg){
  base=source;db=create(base,en);filter='';active=s;panel();select(s,id,undefined,msg)
 }
 function commit(result){
  safe();
  if(result.text===base){status(t('没有改动。|No changes.'));return}
  const old={s:active,id:current,text:base};
  edit(result.text,true);
  if(source!==result.text)throw Error(t('模型未更新。|The model was not updated.'));
  history.push(old);if(history.length>60)history.shift();forward=[];
  reload(result.section,result.id,t('已应用，可撤销。请重新检查并模拟。|Applied. You can undo. Recheck and rerun.'))
 }
 async function playback(back){
  safe();const h=back?history:forward,other=back?forward:history,point=h.at(-1),stack=back?undo:redo;
  if(!point||stack.at(-1)!==point.text)throw Error(t('撤销记录已变化，请重新打开。|Undo history changed. Reopen the manager.'));
  const prev={s:active,id:current,text:base};await historyStep(back);
  if(source!==point.text)throw Error(t('请等当前操作结束。|Wait until the current operation finishes.'));
  h.pop();other.push(prev);reload(point.s,point.id,t(back?'已撤销。|Undone.':'已重做。|Redone.'))
 }
 function apply(){
  safe();if(!f)return;
  const r=db.propose(f);
  if(r.text===base){dirty=false;status(t('没有改动。|No changes.'));return}
  const label={new:'确认新增|Confirm new object',edit:'确认修改|Confirm edits',copy:'确认复制|Confirm duplicate'}[f.mode];
  const stats=x=>Object.entries(x).map(([a,b])=>a+' × '+b).join('   ');
  const detail=[active+' · '+(f.original&&r.id!==f.original?f.original+' → ':'')+r.id,
    stats(r.counts)&&t('同步引用|Update references')+'  '+stats(r.counts),
    stats(r.added)&&t('新增记录与说明行|New records and notes')+'  '+stats(r.added),
    t('提交后旧结果失效，需重新模拟。|Results will be cleared. Rerun the model after editing.')].filter(Boolean).join('\n\n');
  showPrompt(label,detail,()=>commit(r),'应用|Apply')
 }
 function close(){el.close();el.remove()}
 function command(a){
  if(a==='back'){closePrompt();return}
  if(a==='yes'){const fn=hold;closePrompt();return fn?.()}
  if(a==='close')return leave(close);
  if(a==='reset')return select(active,current);
  if(a==='apply')return apply();
  return leave(()=>{
   safe();
   if(a==='undo'||a==='redo')return playback(a==='undo');
   if(a==='locate'){
    const id=current;close();
    if(page!=='map')navigate('map');
    const view=cart.access7(),o=view.base.by[active]?.find(v=>eq(v.id,id));
    if(o)view.select(o,true);else toast(t('地图上没有该对象。|Object is not on the map.'));
    return
   }
   if(a==='copy'||a==='new')return select(active,a==='new'?'':current,a);
   if(['up','down','asc','desc'].includes(a)){
    const r=db.order(active,current,a);
    if(r.text===base){status(t('已按该顺序排列。|Already in that order.'));return}
    showPrompt('调整对象顺序|Reorder objects',name(active)+' · '+r.count+'\n\n'+t('仅调整当前区段，说明随对象移动。请重新检查外部接口及序号。|Only this section is reordered, including descriptions. Recheck interface files and indices.'),()=>commit(r))
   }
  })
 }
 panel();el.showModal();select(active,id);
 el.onclick=e=>guard(()=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.sec)return leave(()=>{if(b.hasAttribute('data-near')){filter='';$('#mgSearch').value='';$('#mgAll').checked=false}select(b.dataset.sec,b.dataset.id)});
  if(b.dataset.mg)return command(b.dataset.mg)
 });
 el.oncancel=e=>{e.preventDefault();guard(()=>command(hold?'back':'close'))};
 el.oninput=e=>guard(()=>{
  const x=e.target;
  if(x.id==='mgSearch'){filter=x.value;list();return}
  if(x.id==='mgAll'){list();return}
  const key=x.dataset.prop;if(!f||key===undefined)return;
  if(/^\d+$/.test(key))f.fields[+key]=x.value;
  else f[key]=x.type==='checkbox'?x.checked:x.value;
  dirty=true;status(t('尚未应用。|Edits pending.'))
 });
 el.onchange=e=>guard(()=>{
  if(e.target.id==='mgSec'){
   const sec=e.target.value;e.target.value=active;
   leave(()=>{filter='';$('#mgSearch').value='';$('#mgAll').checked=false;select(sec)})
  }
 });
 el.onkeydown=e=>{
  e.stopPropagation();
  if(e.key==='Enter'&&e.target.id==='mgSearch'){e.preventDefault();$('.mg-list button[data-id]')?.click()}
  if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!hold){e.preventDefault();guard(apply)}
 }
}
window.FlowManage7={open,create,sections:TYPES.slice()};
})();
