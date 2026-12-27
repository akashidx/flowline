/* Natural channels in SWMM 5.1.010. GR stores elevation first, station second.
   Geometry inspection below integrates straight survey segments, not a hydraulic run. */
(()=>{
'use strict';
const T=(zh,en)=>lang==='en'?en:zh, E=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
 U=v=>String(v??'').toUpperCase(), rowId=(a,b)=>U(a)===U(b), err=(zh,en)=>{throw Error(T(zh,en))},
 fmt=v=>Number.isFinite(v)?String(+v.toPrecision(6)):'–', lim=1499,
 numeric=v=>/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(String(v).trim())&&Number.isFinite(Number(v)),
 endline=l=>l.match(/(?:\r\n|\r|\n)$/)?.[0]||'',
 headers=/^\s*\[([^\]]+)\]/, unquote=s=>s?.replace(/^"(.*)"$/,'$1')||'';
function read(text){
 const lines=text.match(/[^\r\n]+(?:\r\n|\r|\n)?|\r\n|\r|\n/g)||[],groups=[];
 let start=-1,end=lines.length,g=null,active=false;
 for(let i=0;i<lines.length;i++){
   const h=headers.exec(lines[i]);
   if(h){
     if(active){active=false;end=i}
     const section=U(h[1].trim());
     if(section==='TRANSECTS'||section==='TRANSECT'){
       if(start>=0)err('发现多个断面段，请先在 INP 中合并。','Merge repeated TRANSECTS sections in the INP first.');
       start=i;active=true
     }
     continue
   }
   if(!active)continue;
   const data=lines[i].split(';')[0].trim();if(!data)continue;
   const a=data.split(/\s+/),key=U(a[0]);
   if(key==='NC'){
     if(a.length!==4)err('NC 需要左滩、右滩、主槽三个糙率。','NC needs left, right and channel roughness.');
     const notes=[];
     for(let j=i-1;j>start;j--){
       const q=lines[j].match(/^\s*;(?![;@]) ?([^\r\n]*)/);
       if(!q||/^\s*(?:[-=]{3}|SWMM_|FLOWLINE|@)/i.test(q[1]))break;
       notes.unshift(q[1])
     }
     g={nc:a.slice(1),at:[i],points:[],desc:notes.join('\n'),descAt:notes.length?i-notes.length:-1};
     groups.push(g)
   }else if(key==='X1'&&g&&!g.x){
     if(a.length<10||a.slice(2).some(v=>!numeric(v)))err('X1 格式不完整或含非数字参数。','X1 must contain an ID and at least eight numeric fields.');
     g.x=a;g.id=unquote(a[1]);g.at.push(i)
   }else if(key==='GR'&&g?.x){
     if(a.length<3||a.length%2!==1)err('GR 必须由成对的高程和桩号组成。','GR requires complete elevation and station pairs.');
     for(let j=1;j<a.length;j+=2)g.points.push([a[j+1],a[j]]);
     g.at.push(i)
   }else err('请核对第 '+(i+1)+' 行，每个断面须独立使用 NC、X1 和 GR。','Review line '+(i+1)+'. Each transect needs its own NC, X1 and GR records.')
 }
 const ids=new Set();
 for(const group of groups){
   if(!group.x||!group.points.length)err('断面缺少 X1 或 GR，请先修正 INP。','Missing X1 or GR. Correct the INP first.');
   if(ids.has(U(group.id)))err('断面编号重复，请先修正 INP。','Duplicate transect ID. Correct it in the INP.');
   ids.add(U(group.id))
 }
 return {groups,start,end,lines,eol:text.match(/\r\n|\r|\n/)?.[0]||'\n'}
}
function draft(g){
 return {id:g.id,desc:g.desc,left:g.x[3],right:g.x[4],length:g.x[7],width:g.x[8],offset:g.x[9],
    nl:g.nc[0],nr:g.nc[1],nm:g.nc[2],points:g.points.map(v=>v.slice())}
}
function fresh(id){
 return {id,desc:'',left:'3',right:'9',length:'1',width:'1',offset:'0',nl:'0.045',nr:'0.045',nm:'0.03',
   points:[[0,2.4],[1.5,1.9],[3,1.8],[4,.4],[5,0],[7,0],[8,.6],[9,1.8],[11,2],[12,2.4]].map(p=>p.map(String))}
}
function check(d,all,old){
 const id=String(d.id).trim();
 if(!/^[\x21-\x7e]{1,31}$/.test(id)||/[";[\]]/.test(id)||id==='*')
   err('断面编号须为 1–31 个无空格的 ASCII 字符，不含引号、分号或方括号。','Use 1–31 printable ASCII characters without spaces, quotes, semicolons or brackets.');
 if(all.some(g=>g!==old&&rowId(g.id,id)))err('断面编号已被使用。','This transect ID is already used.');
 if(d.desc.length>12000||d.desc.split(/\r\n?|\n/).some(x=>/[\x00-\x08\x0b-\x1f]/.test(x)||/^\s*(?:[;@]|[-=]{3}|SWMM_|FLOWLINE)/i.test(x)||encodeURIComponent(x).replace(/%../g,'.').length>900))
   err('说明总长至多 12000 字，每行最多 900 字节，请勿以分号或保留标记开头。','Use up to 12,000 characters and 900 bytes per line, without leading semicolons or reserved markers.');
 for(const k of ['left','right','length','width','offset','nl','nr','nm']){
   if(!numeric(d[k])||Math.abs(+d[k])>1e9)err('请补齐数值参数并检查范围。','Complete all numeric fields with finite values.')
 }
 if(+d.nl<0||+d.nr<0||+d.nm<=0)err('主槽糙率须大于零，滩地糙率不能为负。','Channel roughness must be positive. Floodplain values cannot be negative.');
 if(+d.length<0||+d.width<0)err('长度和宽度系数不能为负，零按 1 计。','Scale factors cannot be negative. Zero uses 1.');
 const scale=+d.width||1,off=+d.offset;
 if(d.points.length<2||d.points.length>lim)err('请输入 2–1499 个测点。','Use 2–1499 surveyed stations.');
 const pts=[],left=+d.left*scale,right=+d.right*scale;
 d.points.forEach(([x,y],i)=>{
   if(!numeric(x)||!numeric(y)||Math.max(Math.abs(+x),Math.abs(+y),Math.abs(x*scale))>1e9)
     err('第 '+(i+1)+' 个点需填写有效桩号和高程。','Check station and elevation at row '+(i+1)+'.');
   if(i){
     const [prevX,prevY]=d.points[i-1];
     if(+x<+prevX)err('第 '+(i+1)+' 个点桩号倒退，请从左向右排列。','Stations must increase from left to right. Check row '+(i+1)+'.');
     if(+x===+prevX&&(+y===+prevY||(i>=2&&+x===+d.points[i-2][0]&&(+y-prevY)*(+prevY-d.points[i-2][1])<0)))
       err('第 '+(i+1)+' 个点重复或竖直段折返。','Duplicate point or reversed vertical segment at row '+(i+1)+'.')
   }
   pts.push([x*scale,+y+off])
 });
 const lo=pts[0][0],hi=pts.at(-1)[0],z=pts.map(p=>p[1]),bottom=Math.min(...z),top=Math.max(...z);
 if(hi-lo<=1e-8||top-bottom<=1e-8)err('必须有非零断面宽度和高差。','The transect must have positive width and depth.');
 if(left<lo||right>hi||left>right)err('请在测点范围内设置左右岸桩号，左岸不得大于右岸。','Set both banks within the survey range. Left must not exceed right.');
 const p={pts,lo,hi,top,bottom,left,right,width:hi-lo,depth:top-bottom};
 if(geometry(p,top-bottom).area<=0)err('断面没有有效面积。','This transect has no positive area.');
 return p
}
function geometry(p,depth){
 const h=p.bottom+Math.max(0,Math.min(depth,p.depth)),wet=[];
 let area=0,width=0;
 for(let i=1;i<p.pts.length;i++){
   let [x,z]=p.pts[i-1],[X,Z]=p.pts[i];
   if(z>=h&&Z>=h)continue;
   if(z>h){x+=(X-x)*(z-h)/(z-Z);z=h}
   if(Z>h){X=x+(X-x)*(h-z)/(Z-z);Z=h}
   if(X<=x)continue;
   width+=X-x;area+=(X-x)*((h-z)+(h-Z))/2;
   if(!wet.length||wet.at(-1).at(-1)[0]!==x)wet.push([[x,z]]);
   wet.at(-1).push([X,Z])
 }
 return {area,width,h,wet}
}
function records(d,old){
 const val=n=>String(Number(n)),extra=old?.x.slice(10)||[],reserved=old?.x.slice(5,7)||['0','0'];
 const rows=[['NC',val(d.nl),val(d.nr),val(d.nm)],['X1',d.id.trim(),String(d.points.length),val(d.left),val(d.right),...reserved,
    val(d.length),val(d.width),val(d.offset),...extra]];
 for(let i=0;i<d.points.length;i+=5)rows.push(['GR',...d.points.slice(i,i+5).flatMap(([x,y])=>[val(y),val(x)])]);
 return rows.map(r=>r.join('  '))
}
function splice(section,d,g){
 const lines=section.lines.slice(),e=section.eol,rows=records(d,g);
 const comment=d.desc.trim()?d.desc.split(/\r\n?|\n/).map(x=>'; '+x+e).join(''):'';
 if(g){
   const last=g.at.at(-1);
   for(let j=0;j<g.at.length;j++){
     const i=g.at[j],line=lines[i],comment=line.indexOf(';'),tail=comment<0?'':line.slice(comment).replace(/[\r\n]+$/,'');
     lines[i]=(rows[j]||'')+(tail?(rows[j]?'  ':'')+tail:'')+(rows[j]||tail?endline(line):'')
   }
   if(rows.length>g.at.length){
     if(!endline(lines[last]))lines[last]+=e;
     lines[last]+=rows.slice(g.at.length).join(e)+e
   }
   if(d.desc!==g.desc){
     if(g.descAt>=0)for(let i=g.descAt;i<g.at[0];i++)lines[i]='';
     lines[g.at[0]]=comment+lines[g.at[0]]
   }
 }else{
   const block=comment+rows.join(e)+e;
   if(section.start===-1){
     const where=lines.findIndex(line=>/^\s*\[(XSECTIONS|SUBCATCHMENTS|COORDINATES|REPORT)\]/i.test(line));
     if(where>=0){lines.splice(where,0,'[TRANSECTS]'+e+block+e);return lines.join('')}
     return lines.join('')+e+'[TRANSECTS]'+e+block+e+'[TAGS]'+e
   }
   const idx=section.end;
   lines.splice(idx,0,(endline(lines[idx-1])?'':e)+block)
 }
 let result=lines.join('');
 // 5.1.010 finalizes the last transect at the next section header, not at EOF.
 if(section.end===section.lines.length)result+=(endline(result)?'':e)+e+'[TAGS]'+e;
 return result
}
function refs(m,id){
 return id?m.rows('XSECTIONS').filter(r=>rowId(r[1],'IRREGULAR')&&rowId(unquote(r[2]),id)).map(r=>r[0]):[]
}
function target(m,link){
 if(!link)return null;
 if(m.rows('CONDUITS').filter(r=>rowId(r[0],link)).length!==1)err('未找到唯一河段。','The target conduit must be unique.');
 const rows=m.rows('XSECTIONS').filter(r=>rowId(r[0],link));
 if(rows.length>1)err('同一河段有多个断面记录，请先整理。','This conduit has duplicate XSECTIONS rows.');
 const r=rows[0];
 if(r&&!rowId(r[1],'IRREGULAR')&&((r[6]&&+r[6]!==1)||(r[7]&&+r[7]!==0)||r.length>8))
     err('多孔或涵洞参数需先单独处理，不能直接替换。','Resolve multiple barrels or culvert parameters before replacing this section.');
 return r||null
}
function depthWarnings(m,links,depth){
 const selected=new Set(links.map(U)),nodes=new Map(),below=new Set();
 if(!selected.size)return [];
 const absolute=m.rows('OPTIONS').some(r=>rowId(r[0],'LINK_OFFSETS')&&rowId(r[1],'ELEVATION'));
 for(const kind of ['JUNCTIONS','STORAGE'])for(const row of m.rows(kind))nodes.set(U(row[0]),row);
 for(const c of m.rows('CONDUITS'))if(selected.has(U(c[0])))for(const i of [1,2]){
   const row=nodes.get(U(c[i])),offset=c[i+4];
   if(!row||!numeric(row[2])||+row[2]<=0)continue;
   if(absolute&&!numeric(row[1]))continue;
   let lift=0;
   if(numeric(offset))lift=+offset-(absolute?+row[1]:0);
   else if(offset&&offset!=='*')continue;
   if(depth+Math.max(0,lift)>+row[2]+1e-8)below.add(row[0])
 }
 return [...below]
}
function rewrite(text,section,g,d,link='',confirm=false){
 check(d,section.groups,g);
 const m=Inp.parse(splice(section,d,g)),r=target(m,link),id=d.id.trim();
 if(text!==section.lines.join(''))err('项目已改变，请重新打开。','The project changed. Reopen the editor.');
 if(r&&!confirm&&!(rowId(r[1],'IRREGULAR')&&rowId(r[2],g?.id||id)))
   err('请先确认替换原断面。','Confirm replacement of the existing section.');
 const rows=m.rows('XSECTIONS');
 let changed=false,attached=false;
 for(const row of rows){
   if(link&&rowId(row[0],link)){
     attached=true;
     if(!rowId(row[1],'IRREGULAR')||!rowId(unquote(row[2]),g?.id||id)){
       row.splice(1,row.length-1,'IRREGULAR',id,'0','0','0','1');changed=true;continue
     }
   }
   if(g&&g.id!==id&&rowId(row[1],'IRREGULAR')&&rowId(unquote(row[2]),g.id)){row[2]=id;changed=true}
 }
 if(link&&!attached){rows.push([link,'IRREGULAR',id,'0','0','0','1']);changed=true}
 if(changed)m.setRows('XSECTIONS',rows);
 return m.text()
}

function graphic(p,wet,index,unit){
 const W=720,H=286,L=62,R=698,top=44,bottom=243;
 const x=v=>L+(v-p.lo)/p.width*(R-L),y=v=>bottom-(v-p.bottom)/p.depth*(bottom-top);
 const path=pts=>pts.map(([a,b])=>x(a).toFixed(3)+','+y(b).toFixed(3)).join(' ');
 const label=(a,b,msg,anchor='middle',fill='#587579',size=12)=>'<text x="'+a+'" y="'+b+'" fill="'+fill+'" font-size="'+size+'" text-anchor="'+anchor+'">'+E(msg)+'</text>';
 const line=(a,b,c,d,color,stroke='')=>'<path d="M'+a+' '+b+'L'+c+' '+d+'" stroke="'+color+'" '+stroke+'/>';
 const l=x(p.left),r=x(p.right),root='url(#ch7soil)';
 let svg='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+T('横断面示意','Cross section')+'"><defs>'+
   '<pattern id="ch7soil" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="7" height="7" fill="#eee6d2"/><path d="M-1 1L1 -1M0 7L7 0M6 8L8 6" stroke="#dbcfb6" stroke-width=".7"/></pattern></defs>';
 svg+='<rect x="'+l+'" y="32" width="'+(r-l)+'" height="'+(bottom-32)+'" fill="#f1f8f6"/>';
 for(let i=0;i<=4;i++){
   const z=p.bottom+p.depth*i/4,Y=y(z);
   svg+=line(L,Y,R,Y,'#d9e8e5','stroke-dasharray="3 4"')+label(L-7,Y+4,fmt(z),'end','#51656c',11.4)
 }
 for(let i=0;i<=5;i++){
   const s=p.lo+p.width*i/5,X=x(s);
   svg+=line(X,top,X,bottom,'#deebe8')+label(X,bottom+19,fmt(s),i===5?'end':i===0?'start':'middle')
 }
 svg+=label(L-7,top-14,'Z · '+unit,'end')+label((L+R)/2,H-3,T('桩号','Station')+' · '+unit);
 svg+='<polygon points="'+L+','+bottom+' '+path(p.pts)+' '+R+','+bottom+'" fill="'+root+'"/>';
 for(const pts of wet.wet){
   const a=x(pts[0][0]),b=x(pts.at(-1)[0]),h=y(wet.h);
   svg+='<polygon points="'+a+','+h+' '+path(pts)+' '+b+','+h+'" fill="#96d5ed" opacity=".72"/>'+line(a,h,b,h,'#287ea3','stroke-width="1.6"')
 }
 svg+='<polyline fill="none" stroke="#0a5b55" stroke-width="2.25" stroke-linejoin="round" points="'+path(p.pts)+'"/>';
 for(const a of [l,r])svg+=line(a,27,a,bottom,'#b96c39','stroke-dasharray="4 3"')+'<path d="M'+(a-4)+' 24h8l-4 6Z" fill="#b96c39"/>';
 if(r-l>=125){
   for(const [v,s]of [[l,T('左岸','Left bank')],[r,T('右岸','Right bank')]])svg+=label(Math.max(L+30,Math.min(R-30,v)),18,s,'middle','#a5552c',12)
 }else svg+=label(Math.max(L+45,Math.min(R-45,(l+r)/2)),18,T('左右岸','Both banks'),'middle','#a5552c',12);
 p.pts.forEach(([a,b],i)=>{
   if(i!==index&&p.pts.length>135)return;
   svg+='<circle cx="'+x(a)+'" cy="'+y(b)+'" r="'+(i===index?5:2.8)+'" stroke="'+(i===index?'white':'#07534c')+'" stroke-width="1.6" fill="'+(i===index?'#d36a32':'white')+'"><title>#'+(i+1)+' · '+fmt(a)+' / '+fmt(b)+'</title></circle>'
 });
 return svg+'</svg>'
}
function paste(raw,swap){
 const lines=raw.trim().split(/\r\n|\n|\r/).filter(s=>s.trim());
 if(lines.length<2||lines.length>lim)err('请粘贴 2–1499 行数据。','Paste 2–1499 rows.');
 return lines.map((s,i)=>{
   const pair=s.trim().split(/\s*[,，]\s*|\s+/);
   if(pair.length!==2||!pair.every(numeric))err('第 '+(i+1)+' 行需要两个数字。','Row '+(i+1)+' needs two numbers.');
   return swap?pair.reverse():pair
 })
}
let D=null;
const get=k=>document.getElementById('ch7'+k),
 button=(k,t,c='')=>'<button id="ch7'+k+'" class="'+c+'" type="button">'+E(t)+'</button>',
 field=(k,t,v,extra='')=>'<label>'+E(t)+'<input id="ch7'+k+'" type="text" value="'+E(v)+'" autocomplete="off" '+extra+'></label>',
 option=(k,t)=>'<option value="'+E(k)+'">'+E(t)+'</option>';
function message(s,error=false){const el=get('msg');el.textContent=s;el.classList.toggle('ch7err',error);el.title=s}
function guard(fn){return (...a)=>{try{return fn(...a)}catch(e){message(e.message,true)}}}
function on(k,fn,event='click'){get(k).addEventListener(event,guard(fn),{signal:D.abort.signal})}
function rows(keep=false){
 const t=get('grid'),pos=t.scrollTop;
 get('body').innerHTML=D.d.points.map(([x,y],i)=>'<tr data-row="'+i+'"'+(D.index===i?' class="ch7on"':'')+'><th scope="row">'+(i+1)+'</th>'+
   [x,y].map((v,j)=>'<td><input type="text" inputmode="decimal" aria-label="'+E((j?T('高程','Elevation'):T('桩号','Station'))+' '+(i+1))+'" data-xy="'+j+'" value="'+E(v)+'"></td>').join('')+'</tr>').join('');
 if(window.Inp.pointGrid)Inp.pointGrid(get('body'),{lang,max:lim,get:()=>D.d.points,loc:x=>[+x.closest('tr').dataset.row,+x.dataset.xy],warn:s=>message(s,true),
  put:(p,i)=>{D.d.points=p;select(i)}});
 t.scrollTop=keep?pos:0
}
function refresh(){
 const d=D.d,old=D.g,unit=D.unit;
 get('save').disabled=true;
 get('count').textContent=d.points.length+' '+T('个点','points');
 get('records').textContent='';
 const link=get('bind').value;
 let low=[];
 let note='';
 try{
   const associated=refs(model,old?.id);
   get('refs').textContent=associated.length?T('已关联','Used by')+' · '+associated.join(' · '):T('尚未被管段引用','No current references');
   const p=check(d,D.section.groups,old);
   low=depthWarnings(model,link?[...associated,link]:associated,p.depth);
   const wet=geometry(p,p.depth*Number(get('depth').value)/1000);
   get('graph').innerHTML=graphic(p,wet,D.index,unit);
   get('range').textContent=fmt(wet.h-p.bottom)+' '+unit;
   get('stats').innerHTML=[[T('断面宽','Span'),p.width,unit],[T('最大高差','Relief'),p.depth,unit],[T('水面合宽','Wet width'),wet.width,unit],[T('过水面积','Wet area'),wet.area,unit+'²']].map(([key,v,u])=>'<div><span>'+key+'</span><b>'+fmt(v)+'</b> <small>'+u+'</small></div>').join('');
   get('records').textContent=records(d,old).join('\n');
   if(old&&Number(old.x[2])!==old.points.length)note=T('X1 原点数与 GR 不符，写入时将按列表修正。','X1 point count will be corrected from the survey.');
   else if(p.left===p.right)note=T('两岸重合，主槽横向宽度为零，请核对。','The banks coincide. Review the zero-width main channel.');
   else if(wet.h>Math.min(p.pts[0][1],p.pts.at(-1)[1])+1e-9)note=T('水面高于端点，几何读数在端点处按竖直封闭。','Water is above a surveyed end. Geometry closes vertically at the ends.');
   else if(!old)note=T('新断面从示例点起步，请替换为实测值。','New profiles start with sample points. Replace with surveyed values.');
   else note=T('写入后请重新模拟，原关联将保留。','Run again after writing. Current references will be retained.')
 }catch(e){
   get('graph').innerHTML='<div class="ch7empty">'+E(e.message)+'</div>';
   get('range').textContent='–';get('stats').textContent='';message(e.message,true);return
 }
 try{
   get('confirmWrap').hidden=true;
   const r=target(model,link),replacement=r&&!(rowId(r[1],'IRREGULAR')&&rowId(unquote(r[2]),old?.id||d.id.trim()));
   if(link)get('records').textContent+='\n\n[XSECTIONS]\n'+link+'  IRREGULAR  '+d.id.trim()+'  0  0  0  1';
   if(replacement){
     get('confirmWrap').hidden=false;
     get('confirmText').textContent=T('同意替换 ','Replace ')+link+' · '+r.slice(1,3).join(' ');
     if(!get('confirm').checked)err('替换会更改河段过水断面，请先勾选确认。','Confirm the change to the conduit cross section.')
   }
   if(!link&&!refs(model,old?.id).length)note+=' '+T('未绑定，仅保存断面。','Unassigned. Profile only.');
   if(low.length)note=T('超过节点最大深度，模拟可能自动加深节点，请核对报告。','Section exceeds node depth. Check for automatic depth increases in the report.')+' '+low.slice(0,4).join(', ')+(low.length>4?' …':'');
   if(get('pasteBox').hidden===false)err('请先采用粘贴的点或返回测点表。','Apply pasted rows or return to the station table.');
   message(note);get('save').disabled=false
 }catch(e){message(e.message,true)}
}
function close(){
 const previous=D;D=null;previous.abort.abort();
 const dlg=previous.dlg;dlg.close();dlg.oncancel=null;dlg.classList.remove('ch7');dlg.removeAttribute('aria-label');dlg.replaceChildren();
 previous.trigger?.focus?.()
}
function select(i){
 i=Math.min(D.d.points.length-1,Math.max(0,i));
 D.index=i;rows(true);get('body').rows[i]?.querySelector('input')?.focus();refresh()
}
function load(index){
 const groups=D.section.groups,old=groups[index],next=D.drafts.get(index);
 let counter=1;
 while(groups.some(g=>rowId(g.id,'XS'+counter)))counter++;
 D.index=-1;D.g=old;D.selected=index;D.d=next|| (old?draft(old):fresh('XS'+counter));D.drafts.set(index,D.d);
 get('profile').value=String(index);
 for(const [key,val]of Object.entries(D.d))if(key!=='points')get(key).value=val;
 get('bind').value='';get('confirm').checked=false;get('depth').value='550';
 get('pasteBox').hidden=get('records').hidden=true;get('grid').hidden=false;get('tableTools').hidden=get('see').hidden=false;get('raw').value='';
 get('see').textContent=T('查看记录','Records');get('paste').textContent=T('粘贴测点','Paste pairs');
 rows();refresh()
}
function save(){
 if(running||model!==D.model||source!==D.source||D.meta!==meta)err('模型或结果已改变，请重新打开。','Model or results changed. Reopen the editor.');
 const text=rewrite(source,D.section,D.g,D.d,get('bind').value,get('confirm').checked);
 if(text===source)err('断面未改变。','No changes to write.');
 close();edit(text,true);toast(T('已更新断面。请检查并重新模拟。','Transect updated. Check and run the model again.'))
}

function enlarge(notes){
 const old=D,original=old.d,child=document.createElement('dialog');
 child.className='ch7extra';
 const title=notes?T('编辑说明','Edit description'):T('横断面预览','Cross-section preview');
 child.setAttribute('aria-label',title);
 child.innerHTML='<h3>'+title+' · '+E(original.id)+'</h3>'+
  (notes?'<textarea spellcheck="false" rows="10" maxlength="12000" aria-label="'+title+'"></textarea>':'<div class="ch7large"></div>')+
  '<p></p><div class="ch7foot"><button type="button" data-exit>'+T(notes?'取消':'关闭',notes?'Cancel':'Close')+'</button>'+
  (notes?'<button type="button" data-accept>'+T('采用说明','Use description')+'</button>':'')+'</div>';
 if(notes){
  const box=child.querySelector('textarea');box.value=original.desc;
  child.querySelector('p').textContent=T('每一行会存为独立注释。回到主窗后需写入断面。','Each line is saved as a comment. Write the transect in the main editor afterwards.');
  child.querySelector('[data-accept]').onclick=()=>{
   if(old===D&&original===D.d){get('desc').value=original.desc=box.value;refresh()}
   child.close();child.remove()
  }
 }else{
  const svg=get('graph').querySelector('svg');
  if(!svg)return message(T('请先修正断面输入。','Correct the transect first.'),true);
  const copy=svg.cloneNode(true);copy.querySelector('#ch7soil')?.setAttribute('id','ch7bigsoil');
  for(const el of copy.querySelectorAll('[fill="url(#ch7soil)"]'))el.setAttribute('fill','url(#ch7bigsoil)');
  child.querySelector('.ch7large').append(copy);
  if(window.Flow7Figures?.preview){
    const print=document.createElement('button')
    print.type='button';print.dataset.chFigure='';print.textContent=T('打印与复制','Print & copy')
    child.querySelector('.ch7foot').prepend(print)
    print.onclick=()=>{
      const unit=old.unit,header=[T('原始桩号','Raw station')+' · '+unit,T('原始高程','Raw elevation')+' · '+unit]
      const data=[header,...original.points.map(pts=>pts.slice())],svgElement=copy.cloneNode(true)
      svgElement.setAttribute('width','2160');svgElement.setAttribute('height','858')
      const caption=T('河道断面','Transect')+' · '+original.id+' · '+T('试读水深 ','Test depth ')+get('range').textContent
      window.Flow7Figures.preview({title:caption,rows:()=>data,root:child,svgElement,call:api})
    }
  }
  child.querySelector('p').textContent=T('横纵比例不同。试读水深 ','Independent scales. Test depth ')+get('range').textContent
 }
 document.body.append(child);
  child.querySelector('[data-exit]').onclick=()=>{child.close();child.remove()};
 child.onclose=()=>child.remove();child.addEventListener('keydown',e=>e.stopPropagation());child.showModal()
}
function open(preselect=''){
 if(D||running||!model||document.querySelector('dialog[open]'))return false;
 if(document.getElementById('applyProps')?.classList.contains('pending'))document.getElementById('applyProps').click();
 if(page==='map'&&typeof cart!=='undefined')cart.stop();
 const dlg=document.getElementById('dialog');
 try{
   const section=read(source),groups=section.groups,flow=model.rows('OPTIONS').find(r=>rowId(r[0],'FLOW_UNITS'))?.[1]||'CFS';
   const unit=['CFS','GPM','MGD'].includes(U(flow))?'ft':'m',measure=' · '+unit;
   D={dlg,source,model,meta,trigger:document.activeElement,abort:new AbortController(),section,drafts:new Map(),unit};
   const links=model.rows('CONDUITS').map(r=>r[0]),title=T('自然河道横断面','Natural channel transects');
   dlg.classList.add('ch7');dlg.setAttribute('aria-label',title);
   const number=(k,label)=>field(k,label,'','inputmode="decimal"');
   dlg.innerHTML='<header><strong>'+title+'</strong><select aria-label="'+T('选择断面','Select profile')+'" id="ch7profile">'+
     groups.map((g,i)=>option(i,g.id)).join('')+option(-1,T('＋ 新建断面','＋ New transect'))+'</select><span>'+T('工程单位','Project units')+' · '+unit+'</span></header>'+
   '<div class="ch7main"><aside id="ch7settings"><h3><em>01</em>'+T('断面与河段','Transect and link')+'</h3>'+
     field('id',T('断面编号','Transect ID'),'','maxlength="31"')+'<div class="ch7cap"><label for="ch7desc">'+T('说明（选填）','Description (optional)')+'</label>'+button('editDesc',T('编辑…','Edit…'))+'</div><textarea id="ch7desc" rows="2" maxlength="12000"></textarea>'+
     '<p id="ch7refs"></p><label>'+T('另绑定到河段','Assign to conduit')+'<select id="ch7bind">'+
     option('',T('不新增关联','Keep current links'))+links.map(k=>option(k,k)).join('')+'</select></label>'+
     '<label id="ch7confirmWrap" hidden><input type="checkbox" id="ch7confirm"><span id="ch7confirmText"></span></label>'+
     '<h3><em>02</em>'+T('曼宁糙率','Manning roughness')+' <b>NC</b></h3><div class="ch7three">'+
      number('nl',T('左滩','Left'))+number('nm',T('主槽','Channel'))+number('nr',T('右滩','Right'))+'</div>'+
      '<h3><em>03</em>'+T('岸线及修正','Banks and factors')+' <b>X1</b></h3>'+
      '<div class="ch7two">'+number('left',T('左岸桩号','Left bank')+measure)+number('right',T('右岸桩号','Right bank')+measure)+
      number('length',T('河长系数','Length factor'))+number('width',T('宽度系数','Width factor'))+'</div>'+
      number('offset',T('高程增量','Elevation offset')+measure)+
      '<p>'+T('桩号和岸线均填原始值。预览应用宽度系数与高程增量。河长系数用于水力计算，不改变图宽。','Enter raw stations and bank positions. Width and elevation adjustments appear in the plot. The length factor affects hydraulics only.')+'</p></aside>'+
    '<section class="ch7right"><section class="ch7chart"><div class="ch7cap"><strong>'+T('横断面预览','Cross section')+'</strong>'+button('enlarge',T('放大','View'))+'<small>'+T('横纵比例不同 · 水深仅供几何试读','Independent axes · Test depth, not a simulation')+'</small></div>'+
     '<div id="ch7graph"></div><label id="ch7level">'+T('试读水深','Test depth')+'<input id="ch7depth" type="range" min="0" max="1000" value="550"><output id="ch7range"></output></label><div id="ch7stats"></div></section>'+
     '<section class="ch7survey"><div class="ch7cap"><strong>'+T('测点','Stations')+' · GR</strong><small id="ch7count"></small><div id="ch7tableTools">'+
     button('add',T('插入点','Insert'))+button('remove',T('移除点','Remove'))+button('paste',T('粘贴测点','Paste pairs'))+'</div>'+
     button('see',T('查看记录','Records'))+'</div>'+
     '<div id="ch7grid"><table><thead><tr><th>#</th><th>'+T('桩号','Station')+measure+'</th><th>'+T('高程','Elevation')+measure+'</th></tr></thead><tbody id="ch7body"></tbody></table></div>'+
     '<div id="ch7pasteBox" hidden><textarea id="ch7raw" aria-label="'+T('测点数据','Station pairs')+'" placeholder="'+
     T('每行一对数值，可用制表符、逗号或空格分隔。采用后将替换当前草稿点表。','One pair per line. Use tabs, commas or spaces. Apply replaces the draft points.')+'"></textarea><div>'+
     '<select id="ch7order" aria-label="'+T('列顺序','Column order')+'">'+option('xz',T('桩号，高程','Station, elevation'))+option('zx',T('高程，桩号','Elevation, station'))+'</select>'+
     button('adopt',T('采用这组测点','Use these rows'))+button('back',T('返回','Back'))+'</div></div><pre id="ch7records" hidden></pre></section></section></div>'+
   '<footer><span id="ch7msg" role="status"></span>'+button('cancel',T('取消','Cancel'))+button('save',T('写入当前断面','Write selected'),'ch7primary')+'</footer>';
   dlg.oncancel=e=>{e.preventDefault();close()};
   on('cancel',close);on('save',save);on('profile',e=>load(+e.target.value),'change');
   on('editDesc',()=>enlarge(true));on('enlarge',()=>enlarge(false));
   for(const k of ['id','desc','left','right','length','width','offset','nl','nr','nm'])on(k,e=>{
      D.d[k]=e.target.value;refresh()
   },'input');
   on('depth',refresh,'input');on('bind',()=>{get('confirm').checked=false;refresh()},'change');on('confirm',refresh,'change');
   on('body',e=>{
     const row=e.target.closest('tr');if(!row)return;
     for(const el of get('body').querySelectorAll('.ch7on'))el.classList.remove('ch7on');
     D.index=+row.dataset.row;row.classList.add('ch7on');refresh()
   },'focusin');
   on('body',e=>{
      if(e.target.dataset.xy===undefined)return;
      D.d.points[+e.target.closest('tr').dataset.row][+e.target.dataset.xy]=e.target.value;refresh()
   },'input');
   on('body',e=>{
      if(!['ArrowDown','ArrowUp','Enter'].includes(e.key))return;
      const i=+e.target.closest('tr').dataset.row+(e.key==='ArrowUp'?-1:1);
      if(i>=0&&i<D.d.points.length){e.preventDefault();get('body').rows[i].querySelectorAll('input')[+e.target.dataset.xy].select()}
   },'keydown');
   on('add',()=>{
      const pts=D.d.points,i=D.index<0?pts.length-1:D.index;
      if(pts.length>=lim)err('最多 1499 个点。','Maximum 1499 points.');
      const a=pts[i],b=pts[i+1],pair=b&&[...a,...b].every(numeric)?a.map((v,j)=>String((+v+ +b[j])/2)):['',''];
      pts.splice(i+1,0,pair);select(i+1)
   });
   on('remove',()=>{
      if(D.index<0)err('请先点选一行。','Select a row first.');
      if(D.d.points.length<=2)err('至少保留两个测点。','Keep at least two stations.');
      D.d.points.splice(D.index,1);select(D.index)
   });
   function subpage(kind){
     get('grid').hidden=kind!=='list';get('pasteBox').hidden=kind!=='paste';get('records').hidden=kind!=='records';
     get('see').hidden=kind==='paste';get('tableTools').hidden=kind!=='list';
     get('see').textContent=kind==='records'?T('返回测点','Stations'):T('查看记录','Records');refresh()
   }
   on('see',()=>subpage(get('records').hidden?'records':'list'));
   on('paste',()=>{subpage('paste');get('raw').focus()});on('back',()=>subpage('list'));
   on('adopt',()=>{
     const points=paste(get('raw').value,get('order').value==='zx');
     D.d.points=points;D.index=-1;get('raw').value='';rows();subpage('list')
   });
   load(preselect?groups.findIndex(x=>rowId(x.id,preselect)):groups.length?0:-1);dlg.showModal();return true
 }catch(e){if(D)close();toast(e.message,true);return false}
}
window.Flow7Channel={open};
if(window.Flow7Channel)window.Flow7Channel.profiles=text=>read(text).groups.map(draft);
})();
