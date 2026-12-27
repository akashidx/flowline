// Site coordinates and terrain parameters are metres. [MAP] has its own drawing units.
// Keep the existing rainfall, hydraulic units, node elevations, links and one-step Undo.
async function mergeSite(zones,params){
 const src=source,m=Inp.parse(src),gages=m.rows('RAINGAGES');
 const setting=(section,key)=>m.rows(section).filter(row=>row[0]?.toUpperCase()===key);
 const flow=setting('OPTIONS','FLOW_UNITS'),inf=setting('OPTIONS','INFILTRATION');
 if(flow.length!==1||!['LPS','CMS','MLD'].includes(flow[0][1]?.toUpperCase())||inf.length>1||
    (inf.length&&!['HORTON','MODIFIED_HORTON'].includes(inf[0][1]?.toUpperCase())))
   throw Error(tr('接入管网需使用公制流量和 Horton 或改进 Horton 下渗。也可单独生成新工程。','Use metric flow and Horton or modified Horton infiltration, or make a separate project.'));
 const units=setting('MAP','UNITS'),mapUnit=units.length===1&&units[0].length===2?units[0][1]?.toUpperCase():'';
 if(!['METERS','FEET'].includes(mapUnit))
   throw Error(tr('无法确认底图比例。请先在 [MAP] 仅声明一次 UNITS METERS 或 UNITS FEET，并核对坐标原点。','Unknown map scale. Set exactly one UNITS METERS or UNITS FEET in [MAP] and check the origin.'));
 const feet=mapUnit==='FEET',metres=feet ? .3048 : 1;
 const nodes=nodeSecs.flatMap(s=>m.rows(s).map(([id])=>id));
 if(!gages.length||!nodes.length)throw Error(tr('当前工程缺少雨量计或排水节点。','The project needs a gage and at least one node.'));
 const index=new Map(nodes.map(id=>[id.toUpperCase(),id]));
 if(index.size!==nodes.length)throw Error(tr('排水节点编号重复，请先检查工程。','Resolve duplicate drainage node IDs before merging.'));
 const valid=x=>/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$/.test(x)&&Number.isFinite(+x);
 const xy=new Map(),ambiguous=new Set();
 for(const [id,x,y] of m.rows('COORDINATES')){
   const key=id.toUpperCase();
   if(!index.has(key))continue;
   if(xy.has(key)||!valid(x)||!valid(y))ambiguous.add(key);
   else xy.set(key,[+x*metres,+y*metres]);
 }
 const hasAll=xy.size===nodes.length&&!ambiguous.size;
 const names=new Set();
 for(const hit of src.matchAll(/;\s*SWMM_ZONE=(\S+)(?:[ \t]+SWMM_SOURCE=(\S+))?/gi)){
   for(const value of hit.slice(1))if(value){try{names.add(decodeURIComponent(value))}catch{names.add(value)}}
 }
 if(zones.some(z=>names.has(z.name)||names.has(z.sourceName)))
   throw Error(tr('当前工程已有同名分区或原对象，请检查是否重复导入。','A zone or source mesh with this name is already in the project. Check for duplicate areas.'));
 const ids=new Set([...nodes,...m.rows('SUBCATCHMENTS').map(r=>r[0])].map(s=>s.toUpperCase()));let next=1;
 const keys=zones.map(()=>{while(ids.has('B'+next))next++;return 'B'+(next++)});
 const opts=list=>list.map(k=>`<option value="${esc(k)}">${esc(k)}</option>`).join('');
 const choices=zones.map(z=>{
   let near=null,best=Infinity,tied=false;
   if(hasAll&&Array.isArray(z.outlet)&&z.outlet.length>=2&&z.outlet.slice(0,2).every(Number.isFinite)){
     for(const n of nodes){
       const p=xy.get(n.toUpperCase());
       const d=Math.hypot(p[0]-z.outlet[0],p[1]-z.outlet[1]);
       if(d<best-1e-7){best=d;near=n;tied=false}
       else if(Math.abs(d-best)<=1e-7)tied=true;
     }
   }
   return {near:tied?null:near,best,tied};
 });
 const unitNote=feet?tr('英尺底图 · 已换算','Feet map · converted'):tr('米制底图','Metre map');
 const detail=feet?tr('1 ft = 0.3048 m。按米计算最近距离，新增边界按英尺写入。','1 ft = 0.3048 m. Distances use metres. New boundaries use feet.'):
   tr('按米计算最近距离，新边界沿用米制。','Distances and new boundaries use metres.');
 const hint=tr('最近点仅按平面距离推荐。请核对原点、坐标系、实际接入口及受雨面重叠。','Nearest suggestions use plan distance only. Check origin, coordinates, actual connections and overlap.');
 const manual=tr('手动指定节点','Select a node');
 const question=modal(tr('接入当前排水管网','Connect to current network'),`
 <div style="padding:11px 13px;background:#eaf6f4;border-radius:8px;line-height:1.65">
  <strong style="color:#087e78">${unitNote}</strong><br>${detail}
 </div>
 <p>${tr('保留已有分区及工程降雨、时段和管网。','Keep existing catchments, rain, dates and network.')} ${hint}</p>
 <div class="row pair"><label for="linkGage">${tr('工程雨量计','Project gage')}</label><select id="linkGage">${opts(gages.map(r=>r[0]))}</select></div>
 ${hasAll?'':'<p style="color:#924b17;background:#fff4e6;padding:8px 12px;border-radius:6px">'+tr('节点坐标缺失、重复或无效。请手动指定各分区的接入口。','Node coordinates are missing, repeated or invalid. Select each connection manually.')+'</p>'}
 <div style="max-height:33vh;overflow:auto;border-top:1px solid #dee7eb">${zones.map((z,i)=>`
 <div class="row pair"><label class="elip" for="connect${i}" title="${esc(z.name)}"><strong>${keys[i]} · ${esc(z.name)}</strong><br>
 <span class="tiny">${choices[i].near?tr('最近','Nearest')+' '+esc(choices[i].near)+' · '+num(choices[i].best,2)+' m':
     choices[i].tied?tr('存在等距节点，请手选','Equal distances. Select manually.'):tr('无距离建议','No distance estimate')}</span></label>
 <input list="siteNodes" id="connect${i}" required autocomplete="off" placeholder="${manual}" value="${esc(choices[i].near||'')}"></div>`).join('')}</div>
 <datalist id="siteNodes">${opts(nodes)}</datalist>
 <div id="connectStatus" role="status" class="tiny"></div>`,tr('添加分区','Add catchments'));
 const inputs=zones.map((_,i)=>$('#connect'+i));
 const selection=()=>inputs.map(el=>index.get(el.value.trim().toUpperCase()));
 const update=()=>{
   const missing=selection().filter(x=>!x).length;
   $('#ok').disabled=missing>0;
   const note=$('#connectStatus');
   note.style.color=missing?'#924b17':'';
   note.textContent=missing?tr('请指定有效节点，尚余 ','Select valid nodes. Remaining ')+missing:
     tr('可用 Ctrl + Z 撤销本次接入。建议另存工程副本。','Ctrl + Z undoes this merge. Save a separate project copy.');
 };
 inputs.forEach(el=>{el.oninput=el.onchange=update});update();
 if(!await question)return;
 const idsOut=selection();
 if(idsOut.some(x=>!x))throw Error(tr('请选择已有节点的编号。','Choose existing node IDs.'));
 const gage=$('#linkGage').value,ref=await api('buildSite',params);
 if(src!==source||page!=='site')return;
 const site=Inp.parse(ref.text),map=new Map(zones.map((z,i)=>[z.id,i]));
 for(const s of ['SUBCATCHMENTS','SUBAREAS','INFILTRATION','POLYGONS']){
   const rows=m.rows(s);
   for(const row of site.rows(s)){
     const i=map.get(row[0]);
     if(i===undefined)throw Error(tr('场地分区已变化，请重新接入。','Site parcels changed. Try again.'));
     row[0]=keys[i];
     if(s==='SUBCATCHMENTS'){
       const z=zones[i];
       row[1]=gage;row[2]=idsOut[i];
       row.push(';SWMM_ZONE='+encodeURIComponent(z.name)+(z.sourceName&&z.sourceName!==z.name?' SWMM_SOURCE='+encodeURIComponent(z.sourceName):''));
     }else if(s==='POLYGONS'&&feet){
       for(const k of [1,2]){
         const value=+row[k]/metres;
         if(!valid(row[k])||!Number.isFinite(value))throw Error(tr('场地边界坐标无效。','Invalid site boundary coordinate.'));
         row[k]=String(value);
       }
     }
     rows.push(row);
   }
   m.setRows(s,rows);
 }
 const rpt=m.rows('REPORT'),r=rpt.find(a=>a[0].toUpperCase()==='SUBCATCHMENTS');
 if(r){r.splice(1,r.length-1,'ALL');m.setRows('REPORT',rpt)}else m.setRows('REPORT',[...rpt,['SUBCATCHMENTS','ALL']]);
 edit(m.text());cart.reset();navigate('map');
 toast(tr('已新增 ','Added ')+keys.length+tr(' 个汇水区，已启用全部汇水区输出。',' catchments. Reporting all catchments.'));
}
