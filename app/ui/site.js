const cleanSiteName=s=>String(s).replace(/ ~SU3\.[a-f0-9.]+(?=$|\s)/i,'');
/* Local Blender, SketchUp and OBJ surface preview, SWMM generation and results transfer. */
(() => {
'use strict';
const $=(el,s)=>el.querySelector(s), all=(el,s)=>Array.from(el.querySelectorAll(s)),
  esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
  num=(v,n=2)=>Number(v).toLocaleString('en-US',{maximumFractionDigits:n}),
  clamp=(x,a,b)=>Math.max(a,Math.min(b,x)), id=x=>String(x).toUpperCase(),
  svg=k=>window.icon?window.icon(k):({'plus':'+','minus':'−','rotate-ccw':'↺'}[k]||''),
  defaultCamera=()=>({angle:-.55,tilt:.72,zoom:1,dx:0,dy:0}),
  basinColour=i=>['#308ead','#41ad93','#d99a49','#736bb0','#b77378','#87ad55','#5a7a99','#ba789c'][i%8],
  state={site:null,example:true,values:[],widths:[],slopes:[],scale:1,rain:50,imperv:60,cam:defaultCamera(),
         index:0,paint:'height',blender:null,sketchup:null,busy:false,peaks:null,meta:null,
         form:new Map(),splitOpen:false,minArea:50,maxZones:12,fill:true,paths:true};
let current=null, watch=null;
const mapNames=source=>{
  let map=new Map(), section='';
  for (const line of String(source||'').split(/\r?\n/)){
    const tag=line.trim().match(/^\[([^\]]+)\]/);
    if(tag){section=id(tag[1]); continue}
    if(section!=='SUBCATCHMENTS') continue;
    const hit=line.match(/^\s*([^;\s]+)[^;]*;\s*SWMM_ZONE=(\S+)/i);
    if(hit){
      const tag=line.match(/\sSWMM_SOURCE=(\S+)/i);
      try{map.set(id(hit[1]),{name:decodeURIComponent(hit[2]),source:decodeURIComponent(tag?.[1]||hit[2])})}catch{}
    }
  }
  return map
};
function zonesFromResults(ctx){
  let names=mapNames(ctx.inp);
  return (ctx.meta?.ids?.sub||[]).filter(k=>names.has(id(k))).map(k=>({id:k,...names.get(id(k))}));
}
// SWMM_ZONE is an object label, not a spatial identifier. Verify the actual
// input footprints, including split catchments, merged B IDs and DXF plans.
function matchPlans(inp,site,results){
  const names=new Map(results.map(r=>[r.name,r]));
  if(names.size!==results.length||results.length!==site.zones.length||!site.zones.length)return null;
  const rows=site.zones.map(z=>names.get(z.name));
  if(rows.some((r,i)=>!r||r.source!==(site.zones[i].sourceName||r.name)))return null;
  const plans=new Map(rows.map(r=>[id(r.id),{xy:[]}]));
  if(plans.size!==rows.length)return null;
  const m=window.Inp.parse(inp);
  function unit(section,key){
    const a=m.rows(section).filter(r=>id(r[0])===key);
    return a.length===1&&a[0].length===2?id(a[0][1]):'';
  }
  const units=unit('MAP','UNITS'),flow=unit('OPTIONS','FLOW_UNITS');
  const distance=units==='METERS'?1:units==='FEET'?0.3048:0;
  const area=['LPS','CMS','MLD'].includes(flow)?10000:['CFS','GPM','MGD'].includes(flow)?4046.8564224:0;
  if(!distance||!area)return null;
  for(const row of m.rows('SUBCATCHMENTS')){
    const p=plans.get(id(row[0]));if(!p)continue;
    if(p.area!==undefined)return null;
    p.area=Number(row[3])*area;
  }
  for(const [key,x,y] of m.rows('POLYGONS')){
    const p=plans.get(id(key));if(p)p.xy.push([Number(x)*distance,Number(y)*distance]);
  }
  // Account for numeric formatting of exported METERS / FEET coordinates.
  // A different start corner or ring direction does not change a footprint.
  const close=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=Math.max(1e-6,1e-13*Math.abs(b));
  const same=(a,b)=>close(a[0],b[0])&&close(a[1],b[1]);
  const count=a=>a.length>3&&same(a[0],a[a.length-1])?a.length-1:a.length;
  for(let i=0;i<rows.length;i++){
    const z=site.zones[i],p=plans.get(id(rows[i].id)),ring=z.polygon;
    if(!Array.isArray(ring)||!(p.area>0)||!Number.isFinite(p.area)||
       Math.abs(p.area-z.area)>Math.max(1e-6,z.area*1e-9))return null;
    const n=count(ring);if(n<3||count(p.xy)!==n)return null;
    const start=p.xy.findIndex(q=>same(q,ring[0]));if(start<0)return null;
    const dir=same(p.xy[(start+1)%n],ring[1])?1:-1;
    for(let j=1;j<n;j++)if(!same(p.xy[(start+n+dir*j)%n],ring[j]))return null;
  }
  return rows;
}
function mount(root,ctx){
  watch?.disconnect();
  const here={root,ctx}, zh=ctx.lang!=='en', t=(a,b)=>zh?a:b;
  current=here;
  if(ctx.meta!==state.meta){
    state.peaks=state.byObject=null;state.meta=ctx.meta;
    if(state.paint==='peaks')state.paint=state.site?.partition?'basins':'height'
  }
  if(!state.blender)state.blender=ctx.blender;
  if(!state.sketchup)state.sketchup=ctx.sketchup;
  let mapped=zonesFromResults(ctx),pendingChanges=0;
  const allMappings=mapNames(ctx.inp);
  const reported=new Set(mapped.map(z=>id(z.id)));
  const incomplete=Array.from(allMappings).some(([key])=>!reported.has(key));
  const qs=s=>$(root,s), qa=s=>all(root,s), v=state;
  let matchRev=0, checkedSketchUp=false, suStatus="",planMismatch=false;
  async function matchGeometry(){
    const rev=++matchRev,site=v.site;
    mapped=zonesFromResults(ctx);pendingChanges=0;checkedSketchUp=false;suStatus='';planMismatch=false;
    v.peaks=v.byObject=null;
    if(!site||!ctx.meta?.job)return;
    // A SU3 token includes mutable revision and model stamps. Keep exact
    // grouped exports, but never return an old stamp for a revised site.
    const sources=new Set(mapped.filter(z=>z.source!==z.name).map(z=>z.source));
    const sameGroups=site.zones.every(z=>sources.has(z.name));
    checkedSketchUp=!site.partition&&!site.cad&&!sameGroups&&site.zones.some(z=>/ ~SU3\./.test(z.name));
    if(allMappings.size&&!checkedSketchUp){
      const matched=incomplete?null:matchPlans(ctx.inp,site,mapped);
      planMismatch=!matched&&!incomplete;
      mapped=matched||[];
      return
    }
    if(site.partition||site.cad)return;
    if(checkedSketchUp){mapped=[];suStatus='checking'}
    const result=await ctx.api('siteMatches',{job:ctx.meta.job,text:ctx.inp}).catch(()=>null);
    if(current!==here||site!==v.site||rev!==matchRev)return;
    if(!result||result.rows.length!==site.zones.length||result.rows.some((row,i)=>row.name!==site.zones[i].name)){
      if(checkedSketchUp){suStatus='blocked';if(!v.busy)render()}
      return
    }
    suStatus='';mapped=result.rows;pendingChanges=result.changes;
    if(!v.busy)render()
  }
  function msg(s){if(s)ctx.toast(String(s))}
  function busy(flag) {
    v.busy=flag;
    if(current!==here)return;
    qa('[data-work]').forEach(b=>b.disabled=flag||b.hasAttribute('data-off'));
    let p=qs('.st-wait'); if(p)p.hidden=!flag;
  }
  async function doWork(fn){
    if(v.busy)return;
    busy(true);
    try{await fn()}catch(e){msg(e?.message||e)}
    finally{busy(false);if(current!==here&&current)current.refreshBusy()}
  }
  here.refreshBusy=()=>busy(false);
  function accept(data,example,reset=true){
    const key=z=>JSON.stringify([z.name,z.area,z.slope,z.width,z.outlet,z.count]);
    let inherited=new Map();
    if(reset){
      v.form.clear();
      v.cam=defaultCamera()
    }else{
      v.site?.zones.forEach((z,i)=>{
        v.form.set(key(z),[v.values[i],v.widths[i],v.slopes[i]]);
        if(!v.site.partition)inherited.set(z.name,v.values[i])
      })
    }
    v.site=data;v.example=example;v.levels=data.zones.map(()=>'');v.values=[];v.widths=[];v.slopes=[];
    for(const z of data.zones){
      const saved=v.form.get(key(z))||[inherited.get(z.sourceName)??z.imperv??'','',''];
      v.values.push(saved[0]);v.widths.push(saved[1]);v.slopes.push(saved[2])
    }
    v.paint=data.partition?'basins':'height';v.index=0;
    if(current)current.render();
    matchGeometry().then(()=>{if(current===here)render()})
  }
  const options=()=>({min_area:+v.minArea,max_zones:+v.maxZones,fill:v.fill});
  async function loadSite(sample,terrainSample=false,lesson=false){
    if(v.busy||(!sample&&!valid('.st-scale')))return;
    let loaded=null;
    await doWork(async()=>{
      const scale=sample?1:+v.scale;
      const data=await ctx.api('site',{sample,scale,terrainSample,lesson});
      loaded=data;
      if(!data)return;
      v.splitOpen=terrainSample;
      accept(data,sample);
      if(terrainSample){
        v.minArea=50;v.maxZones=12;v.fill=true;v.paths=true;
        const demo=await ctx.api('partitionSite',{split:options()});
        if(demo)accept(demo,true,false)
      }
    });
    if(lesson&&loaded&&loaded===v.site&&current===here)qs('[data-st="storm"]')?.click()
  }
  function loadCad(){
    doWork(async()=>{
      const d=await ctx.api('cadProbe');
      if(!d||current!==here)return;
      const layers=d.layers.filter(l=>l.closed);
      if(!layers.length)throw Error(t('未发现闭合多段线，请导出二维轮廓。','No closed polylines found. Export closed 2D outlines.'));
      const sel=(items,k)=>items.map(row=>'<option value="'+esc(row[0])+'" '+(row[0]===k?'selected':'')+'>'+esc(row[1])+'</option>').join('');
      const fl=layers.some(v=>v.name==='SUBCATCH')&&d.layers.some(v=>v.name==='LABEL'&&v.text);
      const labels=d.layers.filter(v=>v.text).map(v=>[v.name,v.name+'   /  '+v.text]);
      const markup='<div class="cad-import"><p><b>'+esc(d.filename)+'</b> · '+t('选择闭合的二维分区边界，图形单位将统一换算为米。','Choose closed plan boundaries. Coordinates will be converted to metres.')+'</p>'+
        '<label>'+t('图纸单位','Drawing units')+'<select id="cadunit" required><option value="">'+t('图纸未声明，请选择','Unspecified · choose')+'</option>'+sel(d.units.map(x=>[x,x]),d.unit)+'</select></label>'+
        '<label>'+t('分区图层','Boundary layer')+'<select id="cadlayer">'+sel(layers.map(l=>[l.name,l.name+'   /  '+l.closed]),fl?'SUBCATCH':layers[0].name)+'</select></label>'+
        '<label>'+t('编号所在文字层','ID text layer')+'<select id="cadtext">'+sel([['',t('自动编号','Automatic numbering')],...labels],fl?'LABEL':'')+'</select></label>'+
        '<label>'+t('编号前缀（可选）','Optional ID prefix')+'<input id="cadprefix" maxlength="80" value="'+(fl?'S':'')+'"></label>'+
        '<p>'+t('仅导入平面边界。场地倍率不会叠加。需填写坡度和出口高程，出口平面位置是示意。请先清理孔洞、块参照与曲线。','Plan geometry only. Import scale is ignored. Supply slopes and outlet levels. Outlet XY are schematic. Resolve holes, blocks and curves first.')+'</p></div>';
      const promise=modal(t('从 CAD 导入分区','Import CAD catchments'),markup,t('读取分区','Read boundaries'));
      const input=document.getElementById('cadunit'), ok=document.getElementById('ok');
      input.onchange=()=>ok.disabled=!input.value;input.onchange();
      if(!await promise||current!==here)return;
      const get=k=>document.getElementById('cad'+k).value;
      const data=await ctx.api('cadRead',{layers:[get('layer')],unit:get('unit'),labels:get('text')?[get('text')]:[],prefix:get('prefix')});
      if(data){v.splitOpen=false;accept(data,false);v.paint='imperv';if(current)current.render();
        const c=data.cad;
        msg(t('导入 '+c.zoneCount+' 区，排除 '+c.excludedZones+' 区。请复核建模提示。',c.zoneCount+' zones loaded, '+c.excludedZones+' excluded. Review modelling notes.'))}
    })
  }
  function partition(active){
    if(active&&!valid('.st-minarea,.st-maxzones'))return;
    doWork(async()=>{
      const data=await ctx.api('partitionSite',{split:active?options():null});
      if(data)accept(data,v.example,false)
    })
  }
  function valid(s){
    for(const input of qa(s)){
      if(!input.checkValidity()){input.reportValidity();return false}
    }
    return true
  }
  async function obtainPeaks(){
    if(v.peaks)return v.peaks;
    const byZone=new Map(),byObject=[],groups=new Map();
    for(const z of mapped){
      if(!groups.has(z.source))groups.set(z.source,[]);
      groups.get(z.source).push(z)
    }
    for(const [name,group] of groups){
      let total=null;
      for(const z of group){
        const data=await ctx.api('series',{kind:'sub',id:z.id,var:4});
        if(!total)total=new Float64Array(data.length);
        if(data.length!==total.length)throw Error(t('报告时刻不匹配','Inconsistent reporting periods'));
        let peak=-Infinity;
        for(let i=0;i<data.length;i++){
          const n=data[i];if(!Number.isFinite(n)){total[i]=NaN;continue}
          total[i]+=n;if(n>peak)peak=n
        }
        if(!Number.isFinite(peak))throw Error(t('缺少有效结果','Missing results')+' • '+z.id);
        byZone.set(z.id,{...z,value:peak})
      }
      // Aggregate synchronous samples before taking the peak. Adding separate
      // catchment peaks would overstate runoff whenever those peaks differ in time.
      let mx=-Infinity;
      for(const n of total)if(Number.isFinite(n)&&n>mx)mx=n;
      if(!Number.isFinite(mx))throw Error(t('没有共同报告时刻','No common reporting times'));
      byObject.push({name,id:group.map(x=>x.id).join('+'),value:mx})
    }
    const peaks=mapped.map(z=>byZone.get(z.id));
    if(v.meta===ctx.meta){v.peaks=peaks;v.byObject=byObject}
    return peaks
  }
  async function exportCSV(){
    if(!mapped.length||incomplete||planMismatch||(checkedSketchUp&&(pendingChanges||suStatus)))return;
    const revision=matchRev;
    await obtainPeaks();
    if(revision!==matchRev||current!==here)return;
    const peaks=v.byObject;
    if(!peaks||ctx.meta!==v.meta)return;
    const quote=x=>'"'+String(x).replaceAll('"','""')+'"';
    const txt=['id,name,value',...peaks.map(z=>[quote(z.id),quote(z.name),z.value].join(','))].join('\r\n')+'\r\n';
    const saved=await ctx.api('saveText',{name:'SWMM-peaks-'+ctx.meta.flow+'.csv',text:txt,ext:'csv'});
    if(saved)msg(t('峰值已导出','Peak values exported')+' · '+saved)
  }
  function render(){
    if(current!==here)return;
    watch?.disconnect();
    const site=v.site, zones=site?.zones||[], split=site?.partition;
    const same=mapped.length&&zones.length===mapped.length&&mapped.every((z,i)=>z.name===zones[i].name);
    if(!same&&v.paint==='peaks')v.paint='height';
    const btn=(act,ico,text,props='')=>'<button type="button" data-st="'+act+'" '+props+'>'+svg(ico)+text+'</button>',
      tool=(act,ico,title)=>btn(act,ico,'','title="'+title+'" aria-label="'+title+'"');
    const chooseApp=(act,label,file)=>{
      const path=v[act],title=path?t('已找到','Detected')+' · '+path:t('选择 ','Locate ')+file;
      return btn(act,'settings',label+'<i aria-hidden="true"></i>','class="st-app'+(path?' found':'')+'" data-work title="'+esc(title)+'" aria-label="'+esc(title)+'"')
    };
    const row=(z,i)=>`<tr data-i="${i}" aria-selected="${i===v.index}">
        <td><button class="st-link" title="${esc(cleanSiteName(z.name))}" data-jump="${i}">${split?`<i style="background:${basinColour(i)}"></i>`:''}<b>${esc(z.id)}</b> ${z.id!==z.name?esc(cleanSiteName(z.name)):''}</button></td>
        <td>${num(z.area)}</td>
        ${site.cad?`<td><input class="st-level" type="number" required step="any" data-ix="${i}" aria-label="${esc(cleanSiteName(z.name))} ${t('出口高程','Outlet level')}" value="${esc(v.levels[i])}" placeholder="${t('必填','Required')}"></td>`:''}
        <td><input type="number" class="st-est" ${site.cad?'required':''} aria-label="${esc(cleanSiteName(z.name))} ${t('坡度','slope')}" title="${t('清空恢复估算值','Clear to restore estimate')} · ${num(Math.max(.01,z.slope),6)}%" min="0.01" step="any" data-est="slopes" data-ix="${i}" value="${esc(v.slopes[i])}" placeholder="${site.cad?t('必填','Required'):num(Math.max(.01,z.slope),3)}"></td>
        <td><input type="number" class="st-est" aria-label="${esc(cleanSiteName(z.name))} ${t('宽度','width')}" title="${t('清空恢复估算值','Clear to restore estimate')} · ${num(z.width,6)} m" min="0.00000001" step="any" data-est="widths" data-ix="${i}" value="${esc(v.widths[i])}" placeholder="${num(z.width,3)}"></td>
        <td><input type="number" aria-label="${esc(cleanSiteName(z.name))} ${t('不透水率','impervious')}" min="0" max="100" step="any" data-z="${i}" class="st-zone" value="${esc(v.values[i])}" placeholder="${esc(v.imperv)}"></td>
      </tr>`;
    root.innerHTML=`<div class="st-shell">
      <div class="st-head">
        <h2>${svg('box')}Blender / SketchUp</h2>
        <label>${t('导入倍率','Import scale')} <input class="st-scale" type="number" min="0.000000000001" max="1000000000000" required step="any" value="${esc(v.scale)}"></label>
        ${btn('open','upload',t('导入场地','Import site'),'data-work class="st-primary" title=".skp · .blend · .obj · .json"')}
        ${btn('storm','droplets',t('场地 + 降雨选案','Site + storm'),'data-work class="st-start"'+(site?'':' disabled data-off'))}
        ${btn('cad','layers','DXF','data-work title="AutoCAD DXF"')}
        ${btn('sample','layers',t('示例','Example'),'data-work')}
        <span class="st-wait" hidden>${t('处理中…','Working…')}</span>
        <span class="st-grow"></span>
        ${chooseApp('blender','Blender','blender.exe')}
        ${chooseApp('sketchup','SketchUp','SketchUp.exe / SketchUpAPI.dll')}
        ${btn('folder','folder-open',t('插件与示例','Add-on & files'),'data-work')}
      </div>
      <div class="st-body${site?'':' st-first'}">
        <div class="st-left">
          <div class="st-viewport">
            ${site?'':`<div class="st-cover">
              <div class="st-intro"><b>${t('栖谷里    /    互动练习','FOLDED VALE    /    WALKTHROUGH')}</b>
              <h3>${t('一场雨，几种改法？','One site, one storm')}</h3>
              <p>${t('用一块 2.79 公顷的虚构场地，看看雨水花园和减少硬化铺装如何改变径流。','Explore rain gardens and depaving on a fictional 2.79 ha site.')}</p>
              <div>${btn('lesson','leaf',t('试算栖谷里','Try Folded Vale'),'data-work class="st-primary"')}${btn('mine','upload',t('导入我的场地','Import my site'),'data-work')}</div>
              <span>${t('12 个分区 · 合成降雨 52 mm · 无需建模软件','12 zones · 52 mm synthetic storm · No 3D tools required')}</span></div>
              <img alt="${t('按不透水率着色的栖谷里地形','Folded Vale terrain and impervious cover')}"></div>`}
            <canvas aria-label="${t('可旋转场地预览','Rotatable surface preview')}"></canvas>
            <div class="st-model">${site?`<strong>${v.example?t('示例 · ','Example · '):''}${esc(site.name)}</strong>
             <span>${num(site.area)} m²　·　${zones.length} ${t('个分区','zones')}　·　${num(site.count)} ${t('个三角面','faces')}</span>`:
              '<strong>'+t('导入场地或打开示例','Import a site or open the example')+'</strong>'}</div>
            <div class="st-viewopts">
              <select aria-label="${t('场地指标','Surface metric')}">
                ${split?`<option value="basins">${t('坡向分区','Drainage zones')}</option>`:''}
                <option value="height">${t('高程','Elevation')} · m</option>
                <option value="imperv">${t('不透水率','Impervious')} · %</option>
                ${same?`<option value="peaks">${t('峰值径流','Peak runoff')} · ${esc(ctx.meta.flow)}</option>`:''}
              </select>
              <div class="st-tools">${tool('in','plus',t('放大','Zoom in'))}${tool('out','minus',t('缩小','Zoom out'))}${tool('reset','rotate-ccw',t('复位','Reset view'))}</div>
            </div>
            <div class="st-hint">${t('拖动旋转 · 滚轮缩放 · Shift 拖动平移','Drag to rotate · Scroll to zoom · Shift + drag to pan')}</div>
            <div class="st-key"></div>
          </div>
          <section class="st-list">
            <h3>${t('汇水区参数','Catchment parameters')} <small>${site?.cad?t('出口高程和坡度必填','Outlet level and slope required'):t('留空使用几何估算值或默认不透水率','Blanks use estimates or the default impervious %')}</small></h3>
            <div class="st-table"><table><thead><tr><th>${t('分区 / 对象','Zone / object')}</th><th>${t('投影面积','Area')} (m²)</th>${site?.cad?'<th>'+t('出口高程','Outlet')+' (m)</th>':''}<th>${t('坡度','Slope')} (%)</th><th>${t('宽度','Width')} (m)</th><th>${t('不透水率','Imperv.')} (%)</th></tr></thead>
            <tbody>${zones.map(row).join('')}</tbody></table></div>
          </section>
        </div>
        <aside class="st-side">
          <section class="st-part">
            ${site?.cad?`<h3>DXF　·　${esc(site.cad.selectedLayers.join(' · '))}　/　${esc(site.cad.chosenUnit)}</h3><p>${t('仅边界，分区出口位置为示意。已排除 '+site.cad.excludedZones+' 区，识别 '+site.cad.labelsMatched+' 个编号。按项目资料补齐高程和坡度。','Plan only. Schematic outlet XY. '+site.cad.excludedZones+' excluded, '+site.cad.labelsMatched+' IDs matched. Enter elevations and slopes from surveyed data.')}</p><div class="cad-fill"><input aria-label="${t('统一高程','Common level')}" type="number" id="cadLvl" step="any" placeholder="${t('高程 m','Level m')}"><input type="number" step="any" min="0.01" id="cadSlp" aria-label="${t('统一坡度','Common slope')}" placeholder="${t('坡度 %','Slope %')}">${btn('fillcad','',t('填空项','Fill blanks'))}</div>`:''}
            <div class="st-parthead">
              <button class="st-toggle" data-st="toggle" aria-expanded="${v.splitOpen}">${svg('layers')}${t('按坡向划分','Delineate')} <span>${v.splitOpen?'▴':'▾'}</span></button>
              ${btn('terrain','box',t('地形示例','Terrain demo'),'data-work')}
            </div>
            ${split?`<div class="st-stat">${t('已从 '+split.objects+' 个对象划分出 '+zones.length+' 区',zones.length+' zones from '+split.objects+' mesh(es)')}</div>`:''}
            <div class="st-partform" ${v.splitOpen?'':'hidden'}>
              <p>${t('按相邻顶点最大坡降追踪流向。仅适用于连续、无叠层的裸地或地表。每个网格分别计算。','Trace the steepest descent on each connected, single-layer terrain mesh.')}</p>
              <label>${t('最小分区面积','Min. area')} (m²)<input class="st-minarea" type="number" min="0" step="any" required value="${esc(v.minArea)}"></label>
              <label>${t('每个对象最多分区数','Max. zones per mesh')}<input class="st-maxzones" type="number" min="1" max="500" step="1" required value="${esc(v.maxZones)}"></label>
              <label class="st-check"><input class="st-fill" type="checkbox" ${v.fill?'checked':''}>${t('判定流向时填洼','Fill depressions for routing')}</label>
              <div class="st-partactions">${btn('split','layers',split?t('重新划分','Recalculate'):t('划分预览','Preview'),'data-work'+(site?'':' disabled data-off'))}
                ${split?btn('objects','rotate-ccw',t('按对象','By object'),'data-work'):''}
              </div>
              ${split?`<label class="st-check"><input class="st-paths" type="checkbox" ${v.paths?'checked':''}>${t('显示代表性流路','Show representative paths')}</label>
                <p>${t('初始出口 '+split.initial+' 个，填洼顶点 '+split.filled+' 个，最大填深 '+num(split.maxDepth,3)+' m。',split.initial+' initial outlets, '+split.filled+' filled vertices. Max. fill '+num(split.maxDepth,3)+' m.')}</p>
                ${split.pits?`<p class="st-caution">${t('有 '+split.pits+' 个内洼低点。默认自由排水，请复核真实蓄排条件。',split.pits+' interior sinks. Verify storage before using free outlets.')}</p>`:''}`:''}
              <p>${t('重新读取源文件。小区按最低相邻鞍部合并。流路仅供校核，不模拟淹没。','Re-reads the source. Small zones merge at low saddles. Paths are estimates, not flood extents.')}</p>
            </div>
          </section>
          <section>
            <h3>${svg('droplets')}${t('降雨与产流','Rainfall & runoff')}</h3>
            ${site?.exposure?'<div class="st-exposure" role="alert">'+esc(zh?site.exposure.zh:site.exposure.en)+
              (site.exposure.reason==='limit'?'<label class="st-check"><input class="st-checked" type="checkbox">'+t('已人工核查，仅建模或接管','Manually checked. Build or connect only.')+'</label>':'')+'</div>':''}
            <label>${t('降雨强度','Rain intensity')} (mm/h)
              <input class="st-rain" type="number" min="0" required step="any" value="${esc(v.rain)}"></label>
            <label>${t('默认不透水率','Default impervious')} (%)
              <input class="st-imp" type="number" min="0" max="100" required step="any" value="${esc(v.imperv)}"></label>
            <p>${t('本页强度用于新建均匀雨项目，降雨 1 小时、退水 5 小时。接管保留原雨，顶部选案可用 CSV 或 2025 小时库。','Rain intensity here applies to new projects only (1 h wet, 5 h dry). Connections retain project rain. Site + storm uses a CSV or 2025 hourly data.')}</p>
            ${btn('generate','arrow-right',t('生成 SWMM 项目','Create SWMM project'),'data-work class="st-wide st-primary"'+(site?'':' disabled data-off'))}
            ${btn('merge','network',t('接入当前管网','Connect to current network'),'data-work class="st-wide"'+(site?'':' disabled data-off'))}
            ${site&&!site.cad&&!split?btn('sync','refresh-cw',t('同步已有分区参数','Sync existing zones'),'data-work class="st-wide"'):''}
          </section>
          <section class="st-focus"></section>
          <section>
            <h3>${svg('box')}${t('导出场地结果','Surface results')}</h3>
            ${planMismatch?'<p class="st-caution">'+t('场地与已运行工程的分区不一致。核对导入倍率、单位、对象名和边界，重新载入原场地或生成新工程后重算。','The site does not match the simulated catchments. Check import scale, units, object names and outlines. Reload the original surface or rebuild and run again.')+'</p>':
              '<p>'+(mapped.length?t('当前项目有 '+mapped.length+' 个分区可匹配。导出报告时刻的峰值 CSV，Blender 和 SketchUp 插件可按原对象名着色。',mapped.length+' project zones matched. Export peak runoff and colour by source name with the Blender or SketchUp add-on.'):t('生成项目并运行模拟后，回到这里导出峰值 CSV，供 Blender 或 SketchUp 插件着色。','Create a project, run the simulation, then return here to export peaks for Blender or SketchUp.'))+'</p>'}
            ${suStatus?'<p class="st-caution">'+(suStatus==='checking'?t('正在核对 SketchUp 实例…','Checking SketchUp instances…'):t('未能核对当前实例与结果。请检查工程、分区和边界。','Could not verify instances against current results. Check the project, zone IDs and boundaries.'))+'</p>':''}
            ${pendingChanges?`<p class="st-caution">${t('场地参数与当前项目不同。显示和回传的是已运行方案。请先同步已有分区参数并重新模拟。','Surface properties differ. Values are from the current run. Sync and rerun before returning results.')}</p>`:''}
            ${mapped.some(z=>z.source!==z.name)?`<p>${t('同一对象的各区先按报告时刻汇总，再取流量峰值。','Subzones of one object are summed at each report time before taking the peak.')}</p>`:''}
            ${ctx.meta&&incomplete?`<p class="st-caution">${t('分区报告不全。请在 REPORT 中设 SUBCATCHMENTS ALL 后重算。','Incomplete zone results. Set SUBCATCHMENTS ALL in REPORT and rerun.')}</p>`:''}
            ${btn('csv','download',t('导出峰值 CSV','Export peak CSV'),'class="st-wide" data-work'+(mapped.length&&!incomplete&&!(checkedSketchUp&&pendingChanges)?'':' disabled data-off'))}
          </section>
          ${site?'':`<section class="st-guide">
           <h3>${t('自己的场地从这里开始','Work with your site')}</h3>
           <h4>01　${t('确认地表','Prepare the ground')}</h4>
           <p>${t('在 SketchUp 或 Blender 里把屋面、道路、绿地按对象分开。裁去屋面下的地面，保留一次受雨面积。','Separate roofs, roads and planting in SketchUp or Blender. Trim the ground beneath roofs so each area receives rain once.')}</p>
           <h4>02　${t('核对尺度与排口','Check units and outlets')}</h4>
           <p>${t('导入 SKP、BLEND、OBJ 或场地 JSON。检查投影面积、坡向与低点。只有平面边界时，使用 DXF 并补充标高。','Import SKP, BLEND, OBJ or site JSON. Check area, slope and low points. For 2D boundaries use DXF and supply elevations.')}</p>
           <h4>03　${t('选择降雨','Choose storms')}</h4>
           <p>${t('点「场地 + 降雨选案」，选 2025 多场雨，或按模板准备逐时段 CSV。先保护屋面和必须保留的通道，再比较改造方案。','Use Site + storm for 2025 events or an interval CSV. Protect roofs and access routes before comparing designs.')}</p>
           <p class="st-guideNote">${t('只做地表产流比较。市政管网需另行接入。','Surface runoff only. Connect a drainage network separately.')}</p>
          </section>`}
          <section class="st-notes">
            ${site?btn('lesson','leaf',t('重开栖谷里练习','Restart Folded Vale'),'data-work class="st-wide"'):''}
            <h3>${svg('triangle-alert')}${t('建模提示','Modelling notes')}</h3>
            <p>${t('支持 SketchUp .skp、Blender .blend、OBJ 和场地 JSON。仅用外露地表，默认按对象划分。点上方软件名可指定程序或 DLL，绿点表示已找到。','Import SketchUp .skp, Blender .blend, OBJ or site JSON. Use exposed surfaces. Click the application names to locate a program or DLL. Green indicates detection.')}</p>
            ${(site?.warnings||[]).map(w=>'<p>'+esc(zh?w.zh:w.en)+'</p>').join('')}
          </section>
        </aside>
      </div>
    </div>`;
    const act=(name,handler)=>qs('[data-st="'+name+'"]').onclick=handler;
    act('cad',loadCad);
    act('lesson',()=>loadSite(true,false,true));
    if(!site){
      act('mine',()=>loadSite(false));
      const cover=qs('.st-cover img');
      Promise.resolve().then(()=>ctx.api('siteCover')).then(src=>{if(src&&cover.isConnected)cover.src=src}).catch(()=>{})
    }
    if(site?.cad){
      qs('[data-st="toggle"]').disabled=true;
      qa('.st-level').forEach(inp=>inp.oninput=()=>v.levels[+inp.dataset.ix]=inp.value);
      act('fillcad',()=>{
        if(!valid('#cadLvl,#cadSlp'))return;
        const lvl=qs('#cadLvl').value,slp=qs('#cadSlp').value;
        if(lvl)v.levels=v.levels.map(x=>x===''?lvl:x);
        if(slp)v.slopes=v.slopes.map(x=>x===''?slp:x);
        render()
      })
    }
    act('open',()=>loadSite(false));act('sample',()=>loadSite(true));
    act('terrain',()=>loadSite(true,true));
    act('toggle',()=>{v.splitOpen=!v.splitOpen;render()});
    act('split',()=>partition(true));
    if(split)act('objects',()=>partition(false));
    qs('.st-minarea').oninput=e=>v.minArea=e.target.value;
    qs('.st-maxzones').oninput=e=>v.maxZones=e.target.value;
    qs('.st-fill').onchange=e=>v.fill=e.target.checked;
    if(split)qs('.st-paths').onchange=e=>{v.paths=e.target.checked;redraw()};
    act('folder',()=>doWork(()=>ctx.api('folder',{type:'blender'})));
    for(const app of ['blender','sketchup'])act(app,()=>doWork(async()=>{
      const file=await ctx.api(app);if(file)v[app]=file;
      if(current)current.render()
    }));
    act('csv',()=>doWork(exportCSV));
    if(site&&!site.cad&&!split)act('sync',()=>doWork(()=>SiteSync()));
    for(const action of ['generate','merge','storm'])act(action,()=>{
      if(!valid((action==='generate'?'.st-rain,':'')+'.st-imp,.st-zone,.st-est,.st-level')||!site)return;
      const values=v.values.map(x=>x===''?null:Number(x));
      const widths=v.widths.map((x,i)=>x===''?zones[i].width:+x);
      const slopes=v.slopes.map((x,i)=>x===''?zones[i].slope:+x);
      const params={values,widths,slopes,rain:+v.rain,imperv:+v.imperv};
      if(site.cad)params.levels=v.levels.map(Number);
      if(qs('.st-checked')?.checked)params.exposureReviewed=true;
      if(action==='storm')return doWork(()=>SiteStorm.open(site,params,ctx));
      doWork(()=>action==='merge'?mergeSite(zones,params):ctx.replace(()=>ctx.api('generate',params)))
    });
    qs('.st-scale').oninput=e=>v.scale=e.target.value;
    qs('.st-rain').oninput=e=>v.rain=e.target.value;
    qs('.st-imp').oninput=e=>{v.imperv=e.target.value;qa('.st-zone').forEach(n=>n.placeholder=v.imperv);redraw()};
    function focus(i,scroll=false){
      const zone=zones[i], el=qs('.st-focus');
      el.hidden=!zone;if(!zone)return;
      v.index=i;
      qa('tr[data-i]').forEach(n=>n.setAttribute('aria-selected',+n.dataset.i===i?'true':'false'));
      el.innerHTML=`<h3><b>${esc(zone.id)}</b> ${zone.id!==zone.name?esc(cleanSiteName(zone.name)):''}</h3>
        <div class="st-coord"><i></i>${split?(zone.outletType==='sink'?t('内洼低点','Interior sink'):t('建议排水口','Suggested outlet')):site.cad?t('示意位置，Z 为占位值','Diagram, Z placeholder'):t('低点坐标','Low point')} · m</div>
        ${split?`<div class="st-route">${t('代表流路','Path length')}　${num(zone.routeLength)} m</div>`:''}
        <div class="st-xyz">${zone.outlet.map((q,j)=>'<span>'+['X','Y','Z'][j]+' <strong>'+num(q,3)+'</strong></span>').join('')}</div>`;
      if(scroll)qs('tr[data-i="'+i+'"]')?.scrollIntoView({block:'nearest',inline:'nearest'});
      redraw()
    }
    qa('tr[data-i]').forEach(n=>n.onclick=()=>focus(+n.dataset.i));
    qa('.st-zone').forEach(n=>{
      n.onfocus=()=>focus(+n.dataset.z);
      n.oninput=()=>{v.values[+n.dataset.z]=n.value;redraw()}
    });
    qa('.st-est').forEach(n=>{
      n.onfocus=()=>focus(+n.dataset.ix);
      n.oninput=()=>{v[n.dataset.est][+n.dataset.ix]=n.value}
    });
    const canvas=qs('canvas'), select=qs('.st-viewopts select');
    let pending=0, hit=[];
    function redraw(){
      if(!pending)pending=requestAnimationFrame(()=>{
        pending=0;if(current!==here||!canvas.isConnected||!site)return;
        hit=draw(canvas,site,qs('.st-key'),t)
      })
    }
    select.value=v.paint;
    select.onchange=async()=>{
      const value=select.value;
      if(value==='peaks'&&!v.peaks){
        await doWork(obtainPeaks);
        if(!v.peaks){select.value=v.paint;return}
      }
      v.paint=value;redraw()
    };
    function zoom(d){v.cam.zoom=clamp(v.cam.zoom*d,.25,12);redraw()}
    act('in',()=>zoom(1.22));act('out',()=>zoom(1/1.22));act('reset',()=>{v.cam=defaultCamera();redraw()});
    canvas.onwheel=e=>{e.preventDefault();zoom(e.deltaY<0?1.12:1/1.12)};
    let down;
    canvas.onpointerdown=e=>{
      canvas.setPointerCapture(e.pointerId);
      down={x:e.clientX,y:e.clientY,cam:{...v.cam},pan:e.shiftKey||e.button===1};
    };
    canvas.onpointermove=e=>{
      if(!down)return;
      let dx=e.clientX-down.x,dy=e.clientY-down.y;
      if(down.pan){v.cam.dx=down.cam.dx+dx;v.cam.dy=down.cam.dy+dy}
      else{v.cam.angle=down.cam.angle+dx*.008;v.cam.tilt=clamp(down.cam.tilt+dy*.008,.12,Math.PI/2)}
      redraw()
    };
    canvas.onpointerup=e=>{
      if(down&&Math.hypot(e.clientX-down.x,e.clientY-down.y)<4){
        for(let i=hit.length-1;i>=0;i--){
          const {p,index}=hit[i], x=e.offsetX,y=e.offsetY;
          const sides=p.map(([a,b],j)=>(x-a)*(p[(j+1)%3][1]-b)-(y-b)*(p[(j+1)%3][0]-a));
          if(sides.every(q=>q>=0)||sides.every(q=>q<=0)){focus(index,true);break}
        }
      }
      down=null
    };
    canvas.onpointercancel=()=>down=null;
    watch=new ResizeObserver(redraw);watch.observe(canvas);
    focus(v.index);busy(v.busy)
  }
  here.render=render;
  if(v.site){if(v.paint==='peaks')v.paint='height';matchGeometry()}
  render();
  // Let the user choose a teaching case or their own site before assigning any surfaces.
  return {destroy(){if(current===here){watch?.disconnect();current=null}}}
}
// Orthographic projection with painter sorting and a saturated colour ramp.
function draw(canvas,site,key,t){
  const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(window.devicePixelRatio||1,2);
  if(w<2||h<2)return [];
  canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);
  const g=canvas.getContext('2d');g.scale(d,d);
  const {cam,paint,index}=state, [[x0,y0,z0],[x1,y1,z1]]=site.bounds, zones=site.zones,
    c=Math.cos(cam.angle),s=Math.sin(cam.angle),st=Math.sin(cam.tilt),ct=Math.cos(cam.tilt),
    xmid=(x0+x1)/2,ymid=(y0+y1)/2,zmid=(z0+z1)/2,
    span=Math.max(x1-x0,y1-y0,1e-6), lift=Math.max(.05*span,(z1-z0)*.13),
    factor=cam.zoom*Math.min((w-120)/(1.42*span),(h-71)/(.99*span+.8*(z1-z0))),
    project=([x,y,z])=>{
      x-=xmid;y-=ymid;z-=zmid;
      const depth=s*x+c*y;
      return [w*.5+cam.dx+factor*(c*x-s*y),h*.53+cam.dy-factor*(depth*st+z*ct),depth*ct-z*st]
    };
  const path=(a,closed=false)=>{g.beginPath();g.moveTo(a[0][0],a[0][1]);for(let i=1;i<a.length;i++)g.lineTo(a[i][0],a[i][1]);if(closed)g.closePath()};
  const line=(a,b,col,stroke=1)=>{path([a,b]);g.lineWidth=stroke;g.strokeStyle=col;g.stroke()};
  const step=span/10, plane=z0-lift;
  for(let k=-12;k<=12;k++){
    const x=xmid+k*step,y=ymid+k*step,stroke=k%5===0?'#d3e0e7':'#e0ebef';
    line(project([x,ymid-1.2*span,plane]),project([x,ymid+1.2*span,plane]),stroke);
    line(project([xmid-1.2*span,y,plane]),project([xmid+1.2*span,y,plane]),stroke)
  }
  const ramp=paint==='peaks'?[[39,78,126],[17,184,168],[250,149,58]]:
    paint==='imperv'?[[178,222,169],[49,171,157],[24,77,106]]:[[36,117,156],[42,173,160],[186,220,158]];
  const rgb=a=>'rgb('+a.join(',')+')', tint=(v)=>{
    const t=clamp(v,0,1)*2,i=Math.min(1,Math.floor(t)),q=t-i;
    return rgb(ramp[i].map((a,j)=>Math.round(a+(ramp[i+1][j]-a)*q)))
  };
  let low=paint==='height'?z0:0, high=paint==='height'?z1:100;
  if(paint==='peaks'&&state.peaks){low=Infinity;high=-Infinity;for(const q of state.peaks){low=Math.min(low,q.value);high=Math.max(high,q.value)}}
  let faces=[], labels=[], marks=[],skirts=[];
  zones.forEach((z,i)=>{
    let center=[0,0,0],weight=0,edges=new Map();
    const swatch=basinColour(i).slice(1).match(/../g).map(q=>parseInt(q,16));
    for(const points of z.triangles){
      if(site.count<=7000){
        for(let j=0;j<3;j++){
          const a=points[j],b=points[(j+1)%3],key=String(a)<String(b)?a+'|'+b:b+'|'+a;
          if(!edges.delete(key))edges.set(key,[a,b])
        }
      }
      const p=points.map(project), depth=(p[0][2]+p[1][2]+p[2][2])/3;
      const mid=points[0].map((x,j)=>(x+points[1][j]+points[2][j])/3);
      const [a,b,f]=points,area=Math.abs((b[0]-a[0])*(f[1]-a[1])-(b[1]-a[1])*(f[0]-a[0]));
      weight+=area;for(let j=0;j<3;j++)center[j]+=area*mid[j];
      const value=paint==='height'?mid[2]:paint==='peaks'?state.peaks?.[i]?.value??0:+(state.values[i]===''?state.imperv:state.values[i]);
      let col;
      if(paint==='basins'){
        const u=b.map((q,j)=>q-a[j]),v=f.map((q,j)=>q-a[j]),sign=Math.sign(u[0]*v[1]-u[1]*v[0]);
        const nx=sign*(u[1]*v[2]-u[2]*v[1]),ny=sign*(u[2]*v[0]-u[0]*v[2]);
        const light=clamp(1+.42*(-nx+.5*ny)/Math.hypot(nx,ny,area),.67,1.31);
        col=rgb(swatch.map(q=>Math.min(255,Math.round(q*light))))
      }else col=tint(high>low?(value-low)/(high-low):.5);
      faces.push({p,depth,index:i,col})
    }
    for(const [a,b] of edges.values()){
      const p=project(a),q=project(b),u=project([a[0],a[1],plane]),r=project([b[0],b[1],plane]);
      skirts.push({poly:[p,q,r,u],shade:(q[1]-p[1])*(q[0]-p[0])>0?'#457985':'#729da0',depth:p[2]+q[2],active:i===index})
    }
    if(weight>0)labels.push({p:project(center.map(x=>x/weight)),index:i,text:z.id});
    marks.push(project(z.outlet))
  });
  skirts.sort((a,b)=>b.depth-a.depth);
  for(const edge of skirts){
    path(edge.poly,true);g.fillStyle=edge.shade;g.strokeStyle=edge.shade;g.lineWidth=.6;g.fill();g.stroke()
  }
  faces.sort((a,b)=>b.depth-a.depth);
  for(const f of faces){
    path(f.p,true);g.fillStyle=f.col;g.fill();g.strokeStyle=f.col;g.lineWidth=.8;g.stroke();
    g.lineWidth=.7;
    g.strokeStyle=site.count>150?(f.index===index?'rgba(255,255,255,.115)':'rgba(7,70,87,.07)'):(f.index===index?'rgba(255,255,255,.44)':'rgba(7,70,87,.16)');g.stroke()
  }
  for(const edge of skirts)if(edge.active)line(edge.poly[0],edge.poly[1],'#145566',1.6);
  if(site.partition&&state.paths){
    g.save();g.lineJoin='round';g.lineCap='round';
    for(const z of zones){
      if(!z.path||z.path.length<2)continue;
      const route=z.path.map(project);
      path(route);g.strokeStyle='#f5ffff';g.lineWidth=3.8;g.stroke();
      g.strokeStyle='#12588b';g.lineWidth=1.8;g.stroke();
      let distance=0;
      for(let j=1;j<route.length;j++){
        const [x,y]=route[j-1],dx=route[j][0]-x,dy=route[j][1]-y,len=Math.hypot(dx,dy);
        distance+=len;
        if(distance<40||len<1e-4)continue;
        distance=0;
        g.save();g.translate(x+dx*.6,y+dy*.6);g.rotate(Math.atan2(dy,dx));
        path([[5,0],[-3,-4],[-2,0],[-3,4]],true);g.fillStyle='#12588b';g.strokeStyle='white';g.lineWidth=1.5;g.stroke();g.fill();g.restore()
      }
    }
    g.restore()
  }
  marks.forEach(([x,y],i)=>{
    g.beginPath();g.arc(x,y,i===index?5:3.4,0,Math.PI*2);g.fillStyle=zones[i].outletType==='sink'?'#cd3b42':'#ed8939';g.fill();g.strokeStyle='white';g.lineWidth=1.5;g.stroke()
  });
  g.font='600 12px "Segoe UI",sans-serif';g.textAlign='center';g.textBaseline='middle';
  let used=[];
  labels.sort((a,b)=>(b.index===index)-(a.index===index));
  for(const {p:[x,y],index:i,text} of labels){
    if(used.some(([a,b])=>Math.abs(x-a)<44&&Math.abs(y-b)<24))continue;
    used.push([x,y]);const width=g.measureText(text).width+16;
    g.beginPath();g.roundRect(x-width/2,y-10,width,20,5);
    g.fillStyle=i===index?'#123d51':'rgba(255,255,255,.93)';g.fill();
    g.fillStyle=i===index?'white':'#153541';g.fillText(text,x,y)
  }
  // Plan orientation. The arrow marks model +Y rather than assuming true north.
  g.save();g.translate(45,h-79);
  g.beginPath();g.arc(0,0,25,0,Math.PI*2);g.fillStyle='rgba(255,255,255,.87)';g.fill();
  g.strokeStyle='#d7e3e9';g.lineWidth=1;g.stroke();
  g.font='600 10px "Segoe UI",sans-serif';g.fillStyle='#195d65';g.fillText('+Y',-s*16,-c*16);
  g.rotate(-cam.angle);path([[-4,7],[0,-9],[4,7],[0,4]],true);g.fillStyle='#217d77';g.fill();g.restore();
  const html=paint==='basins'
    ?'<span class="st-dot">'+t('排水口','Outlet')+'</span>'+(site.partition?.pits?'<span class="st-dot st-sink">'+t('内洼','Sink')+'</span>':'')
    :'<span>'+num(low,2)+'</span><i style="background:linear-gradient(90deg,'+ramp.map(rgb).join(',')+')"></i><span>'+num(high,2)+'</span>';
  if(key.innerHTML!==html)key.innerHTML=html;
  return faces
}
function clearSource(){
  watch?.disconnect();watch=null;current=null;
  Object.assign(state,{site:null,example:true,values:[],widths:[],slopes:[],scale:1,rain:50,imperv:60,cam:defaultCamera(),
    index:0,paint:'height',busy:false,peaks:null,meta:null,form:new Map(),splitOpen:false,minArea:50,maxZones:12,fill:true,paths:true})
}
window.Site={mount,clearSource,busy:()=>state.busy};
})();
