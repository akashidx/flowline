window.Climate=(()=>{
 const state={lon:116.4074,lat:39.9042,label:'',period:0,typ:'grid',code:'',search:'',cache:null};
 function mount(root){
   let active=true,version=0,items=null,candidates={},pick=null,weather=null;
   const one=s=>root.querySelector(s), all=s=>Array.from(root.querySelectorAll(s)),t=tr;
   const fmt=(n,k=1)=>n==null?'—':n.toLocaleString('en-US',{maximumFractionDigits:k});
   const mon=i=>t(i+'月','Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[i-1]);
   const metric=(v,label,u='')=>`<div><small>${label}</small><b>${v} <em>${u}</em></b></div>`;
   root.innerHTML=`<div class="wx"><aside><h2>${icon('database')} ${t('全国数据','Site data')} <b>2025</b></h2>
     <div class="wx-form"><label>${t('地点检索','Find a place')}<input id="wxfind" autocomplete="off" placeholder="${t('城市、区县或拼音','Name or pinyin')}" value="${esc(state.search)}"></label>
     <div id="wxplaces" hidden></div>
     <div class="wxrow"><label>${t('东经','Longitude')}<input type="number" id="wxx" min="72" max="136.999999" step="any" required value="${state.lon}"></label><label>${t('北纬','Latitude')}<input id="wxy" type="number" min="3" max="54.999999" step="any" required value="${state.lat}"></label></div>
     <button class="sbtn primary" id="wxloc">${icon('search')}${t('查找附近数据','Find data')}</button>
     <small id="wxcount"></small><button id="wxresearch" hidden>${t('载入研究用站点包…','Load research stations…')}</button></div>
     <div class="wxtype" id="wxsets"></div><div id="wxnear"></div>
     <div class="wxcredit">${t('地名索引仅用于定位，工程请使用 WGS84 坐标。距离为球面直线距离。','Use WGS84 coordinates for your project. Place names are search aids only. Distances are approximate.')}<br>GeoNames  ·  CC BY 4.0</div></aside>
     <div class="wxsheet"><div class="wxtop"><div><small id="wxtag">2025   /   DAILY</small><h1 id="wxtitle">${t('正在读取本机资料…','Reading local data…')}</h1></div>
     <div class="grow"></div><select id="wxmonth"><option value="0">${t('全年','Full year')}</option>${Array.from({length:12},(_,i)=>`<option value="${i+1}">${mon(i+1)}</option>`).join('')}</select>
     <button class="sbtn" id="wxcsv" disabled>${icon('download')}CSV</button><button class="sbtn primary" id="wxmodel" disabled>${icon('file-plus-2')}${t('新建日雨量分析','Runoff study')}</button></div>
     <div id="wxmain"></div></div></div>`;
   one('#wxmonth').value=state.period;
   function warning(msg){
     if(!active)return;
     weather=null;one('#wxtitle').textContent=t('数据不可用','Dataset unavailable');
     one('#wxmain').innerHTML='<p class="wxwarning">'+esc(msg)+'</p>';one('#wxmodel').disabled=one('#wxcsv').disabled=true
   }
   function find(){
     const box=one('#wxplaces'),key=one('#wxfind').value.trim().toLowerCase().replace(/[\s']/g,'');
     state.search=one('#wxfind').value;
     if(!key||!items){box.hidden=true;return}
     const records=items.places.filter(row=>[row[1],row[2],row[6]].join(',').toLowerCase().replace(/[\s']/g,'').includes(key));
     const exact=r=>[r[1],r[2]].some(v=>v.toLowerCase().replace(/[\s']/g,'')===key);
     const places=records.sort((a,b)=>+exact(b)-+exact(a)).slice(0,16);
     box.hidden=false;
     box.innerHTML=places.map((p,i)=>`<button data-place="${i}"><b>${esc(p[1])}</b> ${esc(p[2])}<small>${p[3].toFixed(3)}° E  /  ${p[4].toFixed(3)}° N</small></button>`).join('')||`<p>${t('试试拼音或直接输入坐标','Try pinyin or type coordinates.')}</p>`;
     box.onclick=e=>{
       const bt=e.target.closest('button');if(!bt)return;
       const p=places[+bt.dataset.place];box.hidden=true;
       one('#wxx').value=p[3];one('#wxy').value=p[4];state.search=one('#wxfind').value=state.label=t(p[1],p[2]);lookup()
     }
   }
   function pendingCoords(){
     version++;weather=pick=null;candidates={};
     state.search=state.label=one('#wxfind').value='';
     one('#wxplaces').hidden=true;
     one('#wxmodel').disabled=one('#wxcsv').disabled=true;
     for(const k of ['#wxnear','#wxsets','#wxmain'])one(k).replaceChildren();
     one('#wxtag').textContent='2025';
     one('#wxtitle').textContent=t('坐标已修改，请查找附近数据','Coordinates changed. Select Find data.');
   }
   one('#wxx').oninput=one('#wxy').oninput=pendingCoords;
   for(const item of ['#wxx','#wxy'])one(item).onkeydown=e=>{
     if(e.key==='Enter'){e.preventDefault();one('#wxloc').click()}
   };
   async function lookup(){
     if(!one('#wxx').reportValidity()||!one('#wxy').reportValidity())return;
     version++;const own=version;
     if(state.lon!==+one('#wxx').value||state.lat!==+one('#wxy').value){state.code='';state.hour=null}
     state.lon=+one('#wxx').value;state.lat=+one('#wxy').value;
     weather=null;
     for(const k of ['#wxnear','#wxsets','#wxmain'])one(k).replaceChildren();
     one('#wxmodel').disabled=one('#wxcsv').disabled=true;
     one('#wxplaces').hidden=true;
     let data;
     try{data=await api('metNear',{lon:state.lon,lat:state.lat})}
     catch(e){if(active&&own===version)warning(e.message);return}
     if(!active||version!==own)return;
     candidates=data;
     const types=[...Object.keys(data),'chm',...(items.hourly?.available?['hour']:[]),"soil"];
     if(!types.includes(state.typ))state.typ=types[0];
     if(!types.length){warning(t('本机缺少完整的 2025 数据库。','No complete 2025 data pack found.'));return}
     one('#wxsets').innerHTML=types.map(k=>`<button data-set="${k}">${k==='grid'?t('逐日格点','Daily'):k==='chm'?t('精细日格点','CHM daily'):k==='hour'?t('逐小时','Hourly'):k==='soil'?t('表层土壤','Topsoil'):t('研究站点','Stations')}</button>`).join('');
     all('[data-set]').forEach(b=>b.onclick=()=>{if(state.typ!==b.dataset.set)state.code='';state.typ=b.dataset.set;list()});list()
   }
   function list(){
     one('#wxcount').textContent=items.places.length.toLocaleString()+' '+t('个检索地点','place names')+'   ·   CPC '+(items.grid?.count||0).toLocaleString()+' '+t('个格点','cells');
     one('#wxnear').onclick=null;
     ++version;weather=pick=null;one('#wxmodel').disabled=one('#wxcsv').disabled=true;
     one('.wxsheet').scrollTop=0;
     one('.wx').classList.toggle('with-fine',state.typ==='chm');
     let cells=candidates[state.typ]||[];
     all('[data-set]').forEach(b=>b.classList.toggle('chosen',b.dataset.set===state.typ));
     for(const q of ['#wxmonth','#wxmodel','#wxcsv'])one(q).hidden=['soil','hour'].includes(state.typ);
     if(state.typ==='chm'){fine(state.code||'');return}
     if(state.typ==='hour'){
        weather=null;
        const own=++version,live=()=>active&&own===version;
        HourStudio.mount(one,state,live).catch(e=>{if(live())warning(e.message)});
        return
     }
     if(state.typ==='soil'){soil();return}
     one('#wxnear').innerHTML=cells.map((r,i)=>`<button data-cell="${i}"><div><b>${state.typ==='grid'?r.lon+'° E　'+r.lat+'° N':esc(r.name)}</b><small>${r.inside?t('包含查询点','Contains point'):r.days+' / 365 '+t('天','days')}</small></div><span>${fmt(r.distance)} km</span></button>`).join('');
     all('[data-cell]').forEach(btn=>btn.onclick=()=>read(cells[+btn.dataset.cell]));
     if(!cells.length){one('#wxtag').textContent='2025   /   DAILY';warning(t('搜索范围内没有记录。','No records nearby.'));return}
     const chosen=cells.find(r=>r.id===state.code);
     if(!chosen&&!cells[0].inside&&cells[0].distance>50){
        one('#wxtag').textContent='2025   /   '+(state.typ==='grid'?'CPC':'GHCN');
        warning(t('最近的数据距离查询点 ','The nearest data point is ')+fmt(cells[0].distance)+t(' km，超过 50 km 提醒距离。仅在核对代表性后从左侧手动选择。',' km away, beyond the 50 km advisory. Check suitability before selecting it manually.'));return
     }
     read(chosen||cells[0])
   }
   async function fine(id,period=state.period,focus=false){
     const own=++version,live=()=>active&&own===version&&state.typ==='chm';
     weather=pick=null;state.period=period;
     one('#wxmonth').value=period;
     one('#wxcsv').disabled=one('#wxmodel').disabled=true;
     one('#wxtag').textContent=t('2025   /   CHM_PRE   ·   0.1° 日格点','2025   /   CHM_PRE   ·   0.1° DAILY');
     const cfg={month:period,lat:state.lat,lon:state.lon,id};
     if(!one('#fineLayout')){
        one('#wxtitle').textContent=t('读取本地降水库…','Reading local data…');
        one('#wxnear').replaceChildren();one('#wxmain').replaceChildren()
     }
     if(cfg.lon<72||cfg.lon>=136||cfg.lat<18||cfg.lat>=54){
         state.code='';one('#wxnear').replaceChildren();
         warning(t('查询点在 CHM_PRE 存储范围外。东经 72° 至 136°、北纬 18° 至 54°，不含东、北边界。可改查逐日格点或逐小时。','Outside CHM_PRE coverage. Grid bounds are 72 to 136° E and 18 to 54° N, excluding north and east edges. Try Daily or Hourly.'));return
     }
     try{
        const d=await api('chmView',cfg);
        if(!live())return;
        FineClimate.render({d,one,root,t,fmt,mon,metric,focus,label:state.label,load:fine});
        state.code=d.id;weather={kind:'chm',id:d.id,fine:d};
        pick={distance:d.km,neighbor:d.other};
        one('#wxcsv').disabled=false;one('#wxmodel').disabled=!d.series.complete;
     }catch(e){if(live()){one('#wxnear').replaceChildren();warning(e.message)}}
   }
   async function soil(){
     const own=++version,coords={lon:state.lon,lat:state.lat};weather=null;
     one('#wxnear').innerHTML='';
     one('#wxtag').textContent='ISRIC   /   SOILGRIDS    ·    0.025°   ·   0–5 cm';
     one('#wxtitle').textContent=(state.label?state.label+'    ·    ':'')+t('表层土壤','Topsoil');
     let q;try{q=await api('soil',coords)}catch(e){if(active&&own===version)warning(e.message);return}
     if(!active||own!==version)return;
     const cells=[q,...q.neighbors];
     const sub=t('查询位置','Requested'),other=t('邻格参考','Nearby only');
     one('#wxnear').innerHTML=cells.map((r,i)=>`<button data-soil="${i}"><div><b>${i?other:sub}</b><small>${r.centerLon!=null?r.centerLon+'° E　'+r.centerLat+'° N':'—'}</small></div><span>${r.distanceKm!=null?fmt(r.distanceKm,2)+' km':'—'}</span></button>`).join('');
     all('[data-soil]').forEach(bt=>bt.onclick=()=>show(+bt.dataset.soil));
     function show(i){
       all('[data-soil]').forEach(bt=>bt.classList.toggle('chosen',+bt.dataset.soil===i));
       const r=cells[i],v=[r.sandPct,r.siltPct,r.clayPct],titles=[t('砂粒','Sand'),t('粉粒','Silt'),t('黏粒','Clay')];
       const alert={missing:t('缺少离线土壤库','Offline soil data missing'),partial:t('部分图层缺测，空项保留。','Some layers have missing values.'),outside:t('超出土壤数据范围。','Outside the soil subset.'),nodata:t('此处缺测，常见于城市与水面。','No values here. Common in urban areas and over water.')};
       const flag=r.qualityFlags?.length?t('持水量趋势异常，请勿用于设计。','Inconsistent water contents. Exclude from design.'):'';
       const content=`<div class="wxrow"><p>${i?other:sub}  ·  ${coords.lon}° E  ${coords.lat}° N  ·  ${fmt(r.distanceKm,2)} km</p><div class="grow"></div><button id="wxsoilcsv" class="sbtn">${icon('download')}${t('导出查询与邻格','Export cells')} CSV</button></div>
       <div class="wxwarning">${t('多年模型预测 · 2021 与 2023 年发表。只能作为场地背景参考，不代表 2025 年实测值。不得直接替代现场渗透试验。','Multi-year predictions published in 2021 and 2023. These are contextual estimates, not 2025 measurements or field infiltration tests.')}</div>
       ${i?`<div class="wxwarning">${t('当前仅查看邻格，查询位置没有被替换。','Viewing a nearby cell. The requested location has not changed.')}　${r.centerLon}° E  ${r.centerLat}° N</div>`:''}
       ${flag||alert[r.reason]?`<p class="wx-alert">${flag||alert[r.reason]}　${!i&&['nodata','partial'].includes(r.reason)?(cells.length>1?t('左侧可查看 12 公里内的完整格点。','Choose a nearby cell within 12 km on the left.'):t('12 公里内未找到完整记录。','No complete cells within 12 km.')):''}</p>`:''}`;
       const rows=[33,1500].map(h=>`<tr><td>${h} kPa</td>${['','Q05','Q95'].map(k=>`<td>${fmt(r['wv'+h+k+'Pct'])}</td>`).join('')}</tr>`).join('');
       one('#wxmain').innerHTML=content+(r.available?`<section><h3>${t('土壤质地 · 质量百分比','Soil texture · mass %')}</h3><div class="wxband">${v.map((n,j)=>`<div style="flex:${n||0};background:${['#dfb478','#ae845c','#90523c'][j]}"></div>`).join('')}</div><div class="wxmetrics">${v.map((n,j)=>metric(fmt(n),titles[j],'%')).join('')}</div><h3>${t('体积含水率 · %','Volumetric water content · %')}</h3>
       <p>${t('括定两个基质吸力下的模型预测范围。第 5 和第 95 百分位表示预测的不确定性。','Predictions at two soil water tensions. The 5th and 95th percentiles convey uncertainty.')}</p>
       <div class="wxtable"><table><thead><tr><th>${t('吸力','Tension')}</th><th>${t('均值','Mean')}</th><th>P05</th><th>P95</th></tr></thead><tbody>${rows}</tbody></table></div></section>`:'')+`<p>ISRIC – World Soil Information　·　SoilGrids　/　CC BY 4.0　·　${t('离线抽样格网，坐标为格点中心。','Offline subset. Coordinates indicate cell centers.')}</p>`;
       one('#wxsoilcsv').onclick=async()=>{const text=await api('soilCSV',coords);const path=await api('saveText',{name:'SoilGrids-'+coords.lon+'-'+coords.lat+'.csv',text,ext:'csv'});if(path)toast(path)};
     }
     show(0)
   }
   async function read(cell){
     const own=++version;state.code=cell.id;
     one('#wxmodel').disabled=one('#wxcsv').disabled=true;
     let data;
     try{data=await api('metRead',{kind:state.typ,id:cell.id})}catch(e){if(own===version)warning(e.message);return}
     if(!active||own!==version)return;
     weather=data;pick=cell;all('[data-cell]').forEach(btn=>btn.classList.toggle('chosen',candidates[state.typ][+btn.dataset.cell]===cell));draw()
   }
   function draw(){
     if(!weather)return;
     const rows=weather.data,selected=rows.filter(r=>!state.period||+r[0].slice(5,7)===state.period),valid=selected.filter(v=>v[1]!=null);
     const grid=weather.kind==='grid',full=valid.length===selected.length;
     const oneMax=valid.reduce((a,b)=>b[1]>(a?.[1]??-1)?b:a,null);
     const sum=a=>a.reduce((s,v)=>s+(v[1]||0),0);
     const wet=valid.filter(r=>r[1]>=.1).length;
     const msg=grid?t('NOAA CPC  ·  0.5° 格点分析','NOAA CPC  ·  0.5° grid analysis'):t('NOAA GHCN  ·  站点日值','NOAA GHCN  ·  Daily station');
     one('#wxmodel').disabled=!full;
     one('#wxcsv').disabled=false;
     one('#wxtag').textContent='2025   /   '+msg;
     one('#wxtitle').textContent=(state.label?state.label+'   ·   ':'')+(grid?weather.lon+'° E   '+weather.lat+'° N':weather.name);
     const note=pick.distance>50?t('当前为远距离参考值，请核对代表性。','Distant source. Check representativeness.'):grid&&!pick.inside?t('已选择邻近有效格点，所查位置不在该格点内。','The nearest available cell does not contain this point. '):'';
     const data=state.period?selected.map(r=>({k:r[0].slice(8),v:r[1],n:+(r[1]!=null),tot:1})):Array.from({length:12},(_,i)=>{
       let set=rows.filter(r=>+r[0].slice(5,7)===i+1),ok=set.filter(r=>r[1]!=null);return {k:mon(i+1),v:ok.length?sum(ok):null,n:ok.length,tot:set.length}
     });
     const hi=Math.ceil(Math.max(1,...data.map(x=>x.v||0))/4)*4;
     const step=886/data.length,width=step*.59;
     let chart='<svg viewBox="0 0 972 250" role="img">';
     for(let i=0;i<5;i++){
       let y=217-44*i;chart+=`<text x="50" y="${y+4}" text-anchor="end">${fmt(hi*i/4)}</text><path d="M62 ${y}h886" stroke="#dae5e6"/>`
     }
     for(let [i,d] of data.entries()){
       let cx=62+(i+.5)*step,h=d.v*176/hi;
       chart+=`<g ${!state.period?'data-month="'+(i+1)+'"':''}><rect x="${cx-step/2}" y="10" width="${step}" height="238" fill="transparent"/><rect x="${cx-width/2}" y="${217-h}" width="${width}" height="${h}" rx="2" fill="${d.n<d.tot?'#d0874e':d.v===Math.max(...data.map(x=>x.v||0))?'#105463':'#47ac9c'}"/><text x="${cx}" y="238" text-anchor="middle">${d.k}</text>${step>40||d.v===hi?`<text x="${cx}" y="${208-h}" text-anchor="middle">${fmt(d.v)}</text>`:''}<title>${d.k} · ${fmt(d.v,3)} mm · ${d.n}/${d.tot}</title></g>`
     }
     chart+='</svg>';
     const labels=[t('日期','Date'),t('降水量 mm','Rain mm'),t('最高气温 °C','High °C'),t('最低气温 °C','Low °C'),t('质量标记','Flags')];
     one('#wxmain').innerHTML=`<p>${esc(weather.id)}　·　${weather.lon}° E　${weather.lat}° N　·　${fmt(pick.distance)} km　${esc(note)}</p>
     <div class="wxmetrics">${metric(t('','')+fmt(valid.length?sum(valid):null),full?t('累计降水','Precipitation'):t('有效日小计','Partial sum'),'mm')}${metric(fmt(oneMax?.[1]),t('最大日降水','Wettest day')+'  '+(oneMax?.[1]?oneMax[0].slice(5):''),'mm')}${metric(wet,t('降水 ≥ 0.1 mm','Rain ≥ 0.1 mm'),t('天','days'))}${metric(valid.length+' / '+selected.length,t('降水有效天数','Available days'))}</div>
     <section><div class="wxrow"><h3>${state.period?t('逐日降水','Daily rain'):t('逐月降水','Monthly rain')}　<small>mm</small></h3><div class="grow"></div><small>${state.period?`<button id="wxyear">${t('返回全年','Full year')}</button>`:t('点柱形查看该月','Select a bar for daily records')}</small></div>${chart}</section>
     <div class="wxwarning">${full?'':t('该时段有缺测，橙色柱仅为有效日小计。请选择完整月份。','Missing values. Orange bars are partial sums. Choose a complete period. ')}${t('日量筛查用于了解长时段水量。日量按 24 小时均匀输入，不适用于管径设计、洪峰或内涝推断。','Daily totals are spread over 24 hours for water-budget screening. Do not use for peak flows, pipe sizing or inundation.')}</div>
     <div class="wxtable"><table><thead><tr>${labels.map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${selected.map(r=>`<tr>${r.map((x,i)=>`<td>${i===0||i===4?esc(x||'—'):fmt(x,3)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
     <p>${grid?t('数据由美国 NOAA PSL 提供。0.5° 日值格网，沿用源文件的日期。格点值是区域估算，地名只作检索。','Daily gridded estimates from NOAA PSL. Source calendar retained, with no timezone shift.'):t('站点包用于非商业科研和教学，遵循来源日界。空项为缺测或未通过质控。','Non-commercial research and teaching. Station days follow source conventions. Missing or rejected values are blank.')}</p>`;
     const period=m=>{state.period=m;one('#wxmonth').value=m;draw()};
     all('[data-month]').forEach(el=>el.onclick=()=>period(+el.dataset.month));
     if(one('#wxyear'))one('#wxyear').onclick=()=>period(0)
   }
   one('#wxfind').oninput=find;one('#wxfind').onfocus=find;
   one('#wxfind').onkeydown=e=>{if(e.key==='Enter')one('[data-place]')?.click();if(e.key==='Escape')one('#wxplaces').hidden=true};
   one('#wxloc').onclick=()=>{state.label=state.search=one('#wxfind').value='';lookup().catch(e=>warning(e.message))};
   one('#wxmonth').onchange=e=>{state.period=+e.target.value;if(state.typ==='chm')fine(state.code||'');else draw()};
   one('#wxcsv').onclick=async()=>{
      if(!weather)return;
      const base=weather,month=state.period,own=version;
      try{
        const text=base.fine?await api('chmCSV',{lat:state.lat,lon:state.lon,month,id:base.id}):await api('metCSV',{kind:base.kind,id:base.id});
        if(!active||own!==version||base!==weather)return;
        const stamp='2025'+(base.fine&&month?'-'+String(month).padStart(2,'0'):'');
        const path=await api('saveText',{name:base.id+'-'+stamp+'.csv',text,ext:'csv'});if(path)toast(path)
      }catch(e){toast(e.message)}
   };
   one('#wxmodel').onclick=async()=>{
     if(!weather)return;
     const base=weather,month=state.period,k=base.id;
     const distance=fmt(pick.distance,2)+' km',provenance={lon:state.lon,lat:state.lat,distance:pick.distance,neighbor:!!pick.neighbor};
     const yes=await modal(t('建立独立的产流筛查副本','Create a runoff screening copy'),`<p><b>${esc(k)}　${distance}　·　2025　${month?mon(month):t('全年','Full year')}</b></p>
     ${base.fine?FineClimate.confirm(base.fine,t):''}
     <p>${t('沿用当前汇水区、下渗、地块和 LID 输入。统一改用所选日降水，所有非分区出口汇入一个示意排口。','Uses current catchments, infiltration and LID. The selected daily rainfall is applied uniformly. External outlets are replaced with one schematic outfall.')}</p>
     <p>${t('仅计算地表产流，忽略管网、地下水、积雪和水质，蒸发设为零。每日均摊会改变下渗和产流，结果只用于初筛。原工程文件保持不变。','Runoff only. Routing, snow, groundwater and quality are omitted, with zero evaporation. Uniform daily input affects infiltration and runoff. The source file stays intact.')}</p>`,t('建立新副本','Create copy'));
     if(yes&&base===weather&&active)await replace(()=>api('metProject',{kind:base.kind,id:k,month,provenance,text:source}))
   };
   one('#wxresearch').onclick=async()=>{
      const yes=await modal(t('GHCN 研究数据','GHCN research data'),`<p>${t('站点资料仅供非商业研究及教学。部分国际交换数据存在商业用途或再分发限制。使用前请核实数据说明。','For non-commercial research and education. Check international data restrictions before any reuse.')}</p>
      <p>${t('请选择研究包中的 station.sqlite。离线只读，仅在本次软件运行期间有效。','Select station.sqlite from the research bundle. It is read locally for this session only.')}</p>`,t('选择文件','Choose file'));
      if(!yes)return;
      const data=await api('metLoad');if(!data||!active)return;
      data.hourly=items.hourly;state.cache=items=data;state.typ='station';state.code='';one('#wxresearch').hidden=true;
      await lookup()
   };
   (async()=>{try{items=state.cache||(state.cache=await api('metIndex'));if(!active)return;
      items.hourly=await api('hourInfo').catch(()=>null);if(!active)return;
      one('#wxresearch').hidden=!!items.station;
      one('#wxcount').textContent=items.places.length.toLocaleString()+' '+t('个检索地点','place names')+'   ·   '+(items.grid?.count||0).toLocaleString()+' '+t('个格点','cells');
      await lookup()
   }catch(e){warning(e.message)}})();
   return {destroy(){active=false;version++}}
 }
 function archive(){
   const {cache,hour,...opts}=state;
   const event=hour?.active;
   return {...opts,hour:hour?{...hour,active:{start:event.start,end:event.end}}:null}
 }
 function restore(opts){Object.assign(state,opts)}
 return {mount,archive,restore}
})();
