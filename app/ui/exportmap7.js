/* 2D geometry exchange, independent of the active viewport and simulation results. */
;window.Flow7MapExport=(()=>{
'use strict';
const t=(zh,en)=>lang==='zh'?zh:en;
const f=(k)=>({
  dxf:t('CAD 分层图','CAD layers'), map:t('坐标文本','SWMM text'),
  emf:t('Windows 矢量图','Windows vector'), svg:t('矢量插图','Vector artwork'),png:t('高清图片','Raster image')
})[k];
const names=()=>({areas:t('汇水区','Catchments'),nodes:t('节点','Nodes'),links:t('管线','Links'),
                  gages:t('雨量计','Rain gages'),labels:t('地图文字','Map labels')});
const unit=k=>({METERS:'m',FEET:'ft',DEGREES:'°',NONE:t('单位未定义','Unspecified')})[k];
const color={areas:'#439485',links:'#215476',nodes:'#1a5277',gages:'#2788ac',labels:'#203e4e'};
let active;
function help(k,classic=false){
 if(classic)return ({map:t('5.1 栏表、三位小数。源坐标超过三位小数时保留更多位，防止误差。仅包含地图记录。','5.1 column layout, with extra decimals retained when needed. Geometry records only.'),dxf:t('传统四层管网简图，保留管线、节点及地图文字。省略分区、雨量计、对象编号和单位声明，Arrows 层预留。','Classic four-layer network with links, nodes and map text. No catchments, gages, IDs or declared unit. Arrows layer reserved.'),emf:t('全图黑白矢量、分区斜纹、出流连线及地图标注。保留几何与文字，图形符号按本软件重绘。','Monochrome vectors, catchment hatching, outlet connections and map text. Symbols are redrawn.')})[k];
 return ({
  dxf:t('模型空间保持原 XY。每类对象单独建层，分区为闭合多段线，管线为开口折线。默认只保留地图文字。','Model space keeps source XY. Separate layers per type, closed catchments and open links. Only map labels by default.'),
  map:t('保留地图范围、节点、管线折点、分区边界、雨量计位置和标注。只含坐标区段，需配套模型。','Extent, node coordinates, link bends, polygons, gage positions and labels. Geometry sections only. A matching model is required.'),
  emf:t('适合插入 Windows 文档。图形可缩放，长边 220 mm。保留文字，不含 CAD 图层。','Scalable Windows illustration, 220 mm long side. Includes text, without CAD layers.'),
  svg:t('按类型分组，可编辑线条和文字。坐标已换算成画布像素，外部字体会影响字形。','Grouped, editable lines and text. Uses image coordinates. Font availability affects text.'),
  png:t('白色底图，适合图文排版。图层将合并为像素。需量取模型坐标时请用 DXF。','White background, flattened to pixels for layout. Use DXF when model coordinates are required.')
 })[k];
}
function open(){
 if(active)return;
 const el=document.getElementById('dialog');
 if(!el||el.open)throw Error(t('请先关闭当前窗口。','Close the current dialog.'));
 const project=source;
 const state=active={el,saving:false,snapshot:null,token:0};
 const get=id=>el.querySelector('#ex7'+id);
 const all=s=>Array.from(el.querySelectorAll(s));
 const opts=(values)=>values.map(([k,v])=>'<option value="'+k+'">'+esc(v)+'</option>').join('');
 const layers=Object.entries(names()).map(([k,v])=>'<label><input type="checkbox" data-layer="'+k+'" checked><i style="--ink:'+color[k]+'"></i>'+esc(v)+'<small id="ex7n'+k+'">–</small></label>').join('');
 const title=t('导出地图','Export map');
 el.classList.add('ex7');el.setAttribute('aria-label',title);
 el.innerHTML='<header>'+icon('map')+'<strong>'+title+'</strong><span>'+esc(name)+'</span>'+
    '<button id="ex7close" type="button" aria-label="'+t('关闭','Close')+'">×</button></header>'+
    '<div class="ex7body"><aside>'+
    '<h3>'+t('文件格式','File format')+'</h3><div class="ex7types">'+
    ['dxf','map','emf','svg','png'].map(k=>'<button data-fmt="'+k+'" aria-pressed="'+(k==='dxf')+'">'+k.toUpperCase()+'</button>').join('')+'</div>'+
    '<label class="ex7profile" id="ex7choice"><input type="checkbox" id="ex7classic">'+t('使用 5.1 兼容布局','Use 5.1 layout')+'</label>'+
    '<div class="ex7text"><strong id="ex7type"></strong><p id="ex7help"></p></div>'+
    '<fieldset id="ex7layerSet"><legend>'+t('图层与对象','Layers & objects')+'</legend><div class="ex7layers">'+layers+'</div></fieldset>'+
    '<label class="ex7ids"><input id="ex7ids" type="checkbox">'+t('附加自动编号','Include object IDs')+'</label>'+
    '<label class="ex7row" id="ex7symrow">'+t('检查井','Junctions')+'<select id="ex7symbol">'+
    opts([['open',t('空心圆','Open circles')],['solid',t('实心圆','Filled circles')],['square',t('实心方形','Filled squares')]])+'</select></label>'+
    '<label class="ex7row" id="ex7widthRow">'+t('长边','Long side')+'<select id="ex7width">'+opts([1440,2560,4096].map(w=>[w,w+' px']))+'</select></label>'+
    '<p id="ex7note"></p></aside>'+
    '<section class="ex7preview"><div class="ex7title"><b>'+t('模型全图','Full extent')+'</b><span id="ex7unit"></span></div>'+
    '<div class="ex7canvas"><img id="ex7image" alt="'+title+'" hidden><p id="ex7wait"></p></div>'+
    '<div class="ex7caption"><div id="ex7bounds"></div><p>'+t('从模型平面坐标重绘，不含底图、结果着色和临时选区。符号大小仅供识别。','Redrawn from plan coordinates, without backdrop, result styling or selection. Marker sizes are symbolic.')+'</p></div>'+
    '<div id="ex7warn" hidden></div><label id="ex7ack" hidden><input id="ex7accept" type="checkbox">'+
    t('我已核对遗漏，仍导出可用对象','I reviewed omissions. Save the available objects.')+'</label></section></div>'+
    '<footer><span role="status" aria-live="polite" id="ex7status"></span><button id="ex7back">'+t('关闭','Close')+'</button>'+
    '<button id="ex7save" disabled>'+t('另存为…','Save as…')+'</button></footer>';
 get('width').value='2560';
 let kind='dxf',timer;
 const supported=()=>['map','dxf','emf'].includes(kind),classic=()=>supported()&&get('classic').checked;
 const layersOnly=()=>all('[data-layer]:checked').map(el=>el.dataset.layer);
 const requested=()=>classic()?(kind==='dxf'?['nodes','links','labels']:Object.keys(names())):kind==='map'?Object.keys(names()):layersOnly();
 const request=op=>({op,text:project,format:kind,classic:classic(),layers:requested(),
    ids:kind!=='map'&&!classic()&&get('ids').checked,width:Number(get('width').value),symbol:get('symbol').value,
    allowPartial:!get('ack').hidden&&get('accept').checked});
 function status(msg,bad=false){
   get('status').textContent=msg;
   get('status').classList.toggle('bad',bad);
 }
 function canSave(){
   get('save').disabled=state.saving||!state.snapshot||(!get('ack').hidden&&!get('accept').checked);
 }
 function close(){
   if(state.saving||active!==state)return;
   clearTimeout(timer);active=null;state.token++;
   el.close();el.oncancel=null;el.onclose=null;el.classList.remove('ex7');
   el.removeAttribute('aria-label');el.replaceChildren();
 }
 function updateControls(){
   const asMap=kind==='map';
   get('choice').hidden=!supported();
   for(const key of all('[data-layer]')){
     if(classic()){
       if(key.dataset.before==null)key.dataset.before=key.checked?'1':'0';
       key.checked=requested().includes(key.dataset.layer);
     }else if(key.dataset.before!=null){key.checked=asMap||key.dataset.before==='1';delete key.dataset.before}
   }
   all('[data-fmt]').forEach(b=>{b.disabled=state.saving;b.setAttribute('aria-pressed',String(b.dataset.fmt===kind))});
   get('layerSet').disabled=asMap||classic()||state.saving;get('ids').parentElement.hidden=asMap||classic();
   get('type').textContent=f(kind);get('help').textContent=help(kind,classic());
   get('symrow').hidden=asMap||classic()&&kind!=='dxf';get('widthRow').hidden=kind!=='png';
   all('input,select').forEach(b=>b.disabled=state.saving);
   get('close').disabled=get('back').disabled=state.saving;
   get('note').textContent=asMap?t('MAP 固定包含全部可用图层，预览只用于核对范围。','MAP always includes all available layers. Preview shows location only.'):
      (kind==='dxf'?t('实心圆需要支持圆弧宽线。若显示异常，改用空心圆或实心方形。','Filled circles need wide arcs. Use open circles or filled squares for older viewers.'):
      t('插图使用独立配色。密集处可关闭自动编号。','Fixed illustration colours. Turn IDs off in dense areas.'));
 }
 function display(info){
    const notes=[];
    if(info.skipped)notes.push(t('跳过坐标缺失或无效的对象 ','Skipped missing or invalid geometry · ')+info.skipped+' · '+info.examples.join(', '));
    if(info.orphans)notes.push(t('未关联的坐标组 ','Unmatched coordinate groups · ')+info.orphans);
    if(info.expanded)notes.push(t('已扩展地图范围以纳入范围外对象。','Extended the frame to include outlying objects.'));
    if(info.unit==='DEGREES'||info.unit==='NONE')notes.push(t('XY 未投影或未指定单位。DXF 按无单位写入，不可直接按米量取。','Unprojected or undefined XY. DXF is unitless. Do not measure as metres.'));
    if(kind==='map'&&info.non_ascii)notes.push(t('含非 ASCII 字符，将用 UTF-8。旧版读取时需核对文字编码。','Contains non-ASCII characters, saved in UTF-8. Check encoding in older tools.'));
    if(kind==='dxf'&&classic()&&info.non_ascii)notes.push(t('旧 DXF 中文使用 Unicode 转义，部分旧阅读器可能无法显示。','Classic DXF uses Unicode escapes. Older readers may not support them.'));
    if(kind==='dxf'&&!classic()&&info.non_ascii)notes.push(t('DXF 采用 UTF-8，中文字形由接收端字体决定。','UTF-8 DXF. Chinese glyphs depend on available fonts.'));
    get('warn').hidden=!notes.length;get('warn').textContent=notes.join('  ');
    get('ack').hidden=!info.skipped&&!info.orphans;
    get('unit').textContent=unit(info.unit)+(kind==='png'?'  ·  '+info.pixels.join(' × ')+' px':'');
    for(const key of Object.keys(names())){
       const selected=requested().includes(key);
       get('n'+key).textContent=selected?[info.counts[key]||0,info.available[key]].join(' / '):'–';
    }
    const [x,y,X,Y]=info.frame;
    get('bounds').textContent='X  '+x+' … '+X+'    /    Y  '+y+' … '+Y;
    get('image').hidden=!!(!info.preview);get('wait').hidden=!!info.preview;
    if(info.preview)get('image').src=info.preview;
    else get('wait').textContent=t('全图太大，已跳过预览。可直接导出。','Large drawing. Preview skipped. Export is available.');
    status(t('已选 / 模型总数 · 只写入新文件','Included / model total · New files only'));
    state.snapshot=info;canSave();
 }
 function fail(e){
   const msg=e?.message||String(e);
   get('wait').hidden=false;get('wait').textContent=msg;
   status(t('请检查图层与坐标','Check layers and coordinates'),true);canSave();
 }
 function refresh(){
   if(state.saving)return;
   clearTimeout(timer);
   const token=++state.token;
   updateControls();
   state.snapshot=null;get('accept').checked=false;get('warn').hidden=get('ack').hidden=true;
   get('wait').hidden=false;get('image').hidden=true;get('wait').textContent=t('正在读取地图…','Reading geometry…');
   get('unit').textContent=get('bounds').textContent='';status('');canSave();
   Object.keys(names()).forEach(k=>get('n'+k).textContent='–');
   if(!requested().length)return fail(t('至少选择一个图层。','Select at least one layer.'));
   timer=setTimeout(async()=>{
     try{
       const info=await api('exportmap7',request('preview'));
       if(active===state&&token===state.token)display(info);
     }catch(e){if(active===state&&token===state.token)fail(e)}
   },65);
 }
 get('close').onclick=get('back').onclick=close;
 el.oncancel=e=>{e.preventDefault();close()};
 all('[data-fmt]').forEach(b=>b.onclick=()=>{
   if(kind===b.dataset.fmt)return;
   for(const key of all('[data-layer]'))if(key.dataset.before!=null){key.checked=key.dataset.before==='1';delete key.dataset.before}
   if(b.dataset.fmt==='map'){
     state.previous=layersOnly();
     all('[data-layer]').forEach(x=>x.checked=true)
   }else if(kind==='map'&&state.previous)all('[data-layer]').forEach(x=>x.checked=state.previous.includes(x.dataset.layer));
   kind=b.dataset.fmt;refresh()
 });
 all('aside input,aside select').forEach(b=>b.onchange=refresh);
 get('accept').onchange=canSave;
 get('save').onclick=async()=>{
   if(state.saving||get('save').disabled)return;
   if(project!==source){status(t('工程已改变，请重新打开导出窗口。','Project changed. Reopen Export map.'),true);return}
   state.saving=true;updateControls();canSave();status(t('选择新的文件名…','Choose a new filename…'));
   try{
      const r=await api('exportmap7',request('save'));
      status(r?t('已保存 · ','Saved · ')+r.file+'  ·  '+Math.ceil(r.size/1024)+' KiB':t('已取消，未写入文件。','Cancelled. No file written.'));
   }catch(e){status(e?.message||String(e),true)}
   finally{state.saving=false;updateControls();canSave()}
 };
 el.showModal();refresh();
}
return {open};
})();
