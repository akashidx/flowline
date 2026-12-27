window.PlateStudio=(()=>{
 let firstDemo=null,profileOwner='';
 function primeDemo(jobId){
   firstDemo=jobId;
   bundle=defaults();
   titles[name+'|'+lang]=[tr('溪畔社区 · 雨水花园','Brookside · Rain gardens'),tr('方案 02   /   合成降雨示例','Design 02   /   Synthetic event'),tr('雨水的路径','TRACING RAIN')];
 }
 let settings={palette:'auto',labels:true,dpi:150,formats:['pdf','svg','png','native','html'],pages:null},job='',fn='',current='',titles={},pending=false;
 const defaults=()=>({enabled:false,source:'file',style:'landscape',pixels:2600,poster:true,posterDpi:100});
 let bundle=defaults();
 const signatureFor=()=>name+':'+source.length+':'+(meta?.job||'')+':'+(window.Compare?.baseline?.()?.job||'');
 function archive(){
    const linkedTitles={};
    for(const l of ['zh','en']){
        const key=name+'|'+l;
        if(titles[key])linkedTitles[l]=titles[key]
    }
    const same=job===signatureFor();
    return {...settings,current:same?current:'',pages:same?settings.pages:null,bundle:{...bundle},titles:linkedTitles}
 }
 function restore(config){
    const {titles:labels,bundle:recipe,current:k,...options}=config;
    titles={};for(const l of ['zh','en'])if(labels[l])titles[name+'|'+l]=labels[l];
    settings=options;firstDemo=null;bundle={...recipe};profileOwner=name;
    if(bundle.source==='active')bundle.source='file';
    current=k;job=signatureFor()
 }
 function mount(root){
 const t=tr;let alive=true;const local=s=>root.querySelector(s);
 const base=window.Compare?.baseline?.();const signature=signatureFor();
 if(signature!==job){job=signature;current='';settings.pages=null;bundle.enabled=false}
 if(profileOwner!==name){delete settings.profile;profileOwner=name}
 const field=(id,lbl,v)=>`<label>${esc(lbl)}<input id="${id}" value="${esc(v)}" maxlength="80"></label>`;
 const saved=titles[name+'|'+lang]||[name.replace(/\.inp$/i,''),source.includes('; FLOWLINE HOURLY 2025')?tr('逐小时格点情景 · 北京时间','Hourly reanalysis · UTC+8'):source.includes('Daily precipitation | runoff screening')?tr('日雨量初筛','Daily screening'):tr('方案 01','Scenario 01')];
 const format=(key,title,note)=>`<label class="ax-fmt"><input type="checkbox" value="${key}" ${settings.formats.includes(key)?'checked':''}><div><b>${title}</b><small>${note}</small></div></label>`;
 root.innerHTML=`<div class="ax"><aside><div class="ax-title">${icon('panels-top-left')} ${t('图集目录','Sheet index')}</div>
 <div class="ax-all"><button id="axall">${t('全选','Select all')}</button> · <button id="axonly">${t('仅当前图','Current only')}</button></div>
 <div id="axlist"></div><div class="ax-bottom" id="axhint"></div></aside>
 <section class="ax-center"><div class="ax-bar row"><b id="axtitle">${t('正在排版…','Preparing…')}</b><div class="grow"></div>${btn('axprev','chevron-left','',t('上一张','Previous'))}${btn('axnext','chevron-right','',t('下一张','Next'))}<span id="axnumber"></span>${btn('axzoom','zoom-in','',t('切换预览大小','Zoom'))}</div><div class="ax-art"><p id="axProblem" role="alert" hidden></p><img id="axpreview" alt="A3" hidden></div><div class="ax-meta" id="axmeta"></div></section>
 <aside class="ax-right"><div class="ax-title">${icon('sliders-horizontal')} ${t('图纸设置','Sheet settings')}<button id="axverify">${icon('list-checks')}${t('核对交接','Check files')}</button></div><div class="ax-settings">
 ${field('axproject',t('项目名称','Project'),saved[0])}${field('axscenario',t('设计情景','Design scenario'),saved[1])}
 <div id="axcaption" hidden>${field('axboard',t('总图标题','Exhibit title'),saved[2]||t('雨水的路径','TRACING RAIN'))}</div>
 <details id="axRoute" hidden><summary>${icon('git-compare-arrows')} ${t('纵剖面路线','Profile route')}</summary>
    <div class="axRouteFields"><p id="axMethod">${t('指定起点后按管道方向和管长取最短路径。终点留空时选最近的可达排口。','Shortest directed conduit length. With no end, use the nearest reachable outfall.')}</p>
    <label>${t('起点','Start')}<input id="axFrom" list="axNodes" maxlength="255" placeholder="${t('自动选择','Automatic')}"></label>
    <label>${t('终点','End')}<input id="axTo" list="axNodes" maxlength="255" placeholder="${t('最近排口','Nearest outfall')}"></label>
    <datalist id="axNodes"></datalist>
    <div><button id="axPath">${t('预览路线','Show route')}</button><button id="axAuto">${t('恢复自动','Reset')}</button></div>
    </div><small id="axDirection"></small></details>
 <div class="row" style="gap:9px" ><select id="axpalette"><option value="auto">${t('主题配色','Thematic')}</option><option value="blue">${t('蓝绿渐变','Teal')}</option></select><label class="row" style="gap:6px"><input type="checkbox" id="axlabels" ${settings.labels?'checked':''}>${t('标注','Labels')}</label></div>
 <div class="ax-link">
 <label><input type="checkbox" id="axb"> <strong>${t('联动三维模型','3D design exchange')}</strong></label>
 <small id="axbnote"></small>
 <div id="axboptions" hidden>
 <select id="axbsrc"><option value="file">${t('选择 SKP、BLEND 或 JSON','Select SKP, BLEND or JSON')}</option><option value="active" hidden>${t('已载入场地','Loaded site')}</option><option value="example">${t('示例 · 溪畔社区','Example · Brookside')}</option></select>
 <select id="axbstyle"><option value="landscape">${t('景观轴测 · 模型质感','Landscape model')}</option><option value="engineering">${t('工程视图 · 径流分级','Engineering · Runoff')}</option></select>
 <select id="axbpx"><option value="1600">${t('快速预览','Draft')} · 1600 px</option><option value="2600" selected>${t('展示','Presentation')} · 2600 px</option><option value="4200">${t('精细打印','Print')} · 4200 px</option></select>
 <label class="row" style="gap:7px;margin-block:9px"><input type="checkbox" id="axposter" checked>${t('同时生成 A1 竖版展板','Also create A1 poster')}</label>
 <select id="axposterDpi"><option value="100">A1　100 dpi　·　2339 × 3311</option><option value="150">A1　150 dpi　·　3508 × 4967</option><option value="200">A1　200 dpi　·　4677 × 6622</option><option value="300">A1　300 dpi　·　7016 × 9933</option></select>
 <small>${t('A1 含 PDF、SVG、PNG 和分层 PSD。景观植被和设施位置为示意。高精度渲染需更多内存，请保持软件开启。','Includes A1 PDF, SVG, PNG and layered PSD. Plants and LID locations are illustrative. Higher resolutions need more memory. Keep Flowline open.')}</small>
 </div></div>
 <button id="axpaint" class="sbtn">${icon('layers')}${t('读回 PSD 改造范围','Read PSD proposal')}</button>
 <button id="axredraw" class="sbtn">${icon('box')}${t('从三维改图生成 PSD','3D edits to PSD')}</button>
 <h3>${t('输出与互通','Export & exchange')}</h3>
 ${format('html',t('离线审图页','Offline viewer'),t('单个 HTML · 对照、定位、查曲线','One HTML · Compare, locate & inspect'))}
 ${format('pdf','PDF',t('A3 横版 · 多页矢量图','A3 landscape · Vector set'))}
 ${format('svg','Illustrator  /  SVG',t('文字、路径与图层可编辑','Editable text and paths'))}
 ${format('psd','Photoshop  /  PSD',t('独立分层，可选原生文字','Layered artwork with optional live type'))}
 <div id="axtype">${format('native',t('原生可编辑文字','Editable type layers'),t('标题、图例、统计文字 · 无需脚本','Titles, legend and charts · No scripts'))}</div>
 ${format('png','PNG',t('整张图纸 · 透明度合成','Flattened sheets'))}
 ${format('skp','SketchUp  /  SKP',t('Z = 0 分组着色面 · 需本机接口','Flat groups · Local API required'))}
 ${format('dxf','AutoCAD  /  DXF',t('平面坐标 · 分层线稿','Layered plan linework'))}
 ${format('shp','ArcGIS  /  QGIS',t('SHP 点线面 · 项目本地坐标','SHP layers · Local coordinates'))}
 <select id="axdpi"><option value="150">150 dpi · 2480 × 1754</option><option value="200">200 dpi · 3307 × 2339</option><option value="300">300 dpi · 4961 × 3508</option></select>
 <p>${t('每套附数据 CSV 和来源清单。导出将在所选位置新建文件夹。','Includes CSV and a manifest. Creates a new folder at the selected location.')}</p></div>
 <div class="ax-foot"><div id="axprogress"></div>${btn('axmake','download',t('生成分析图集','Export atlas'),'','sbtn primary')}<button hidden id="axproof">${t('打开离线审图','Open offline viewer')}</button><button hidden id="axshow">${t('查看上次展板','View last design')}</button><button hidden id="axfolder">${t('打开文件夹','Open folder')}</button></div></aside></div>`;
 let pages=[],seq=0,ver=0,gardens={},hint='',hintColor='',routeError='';
 const from=local('#axFrom'),to=local('#axTo'),routeBox=local('#axRoute'),status=local('#axDirection');
 from.value=settings.profile?.start||'';to.value=settings.profile?.end||'';
 if(settings.profile)routeBox.open=true;
 const routeDraft=()=>{
    const start=from.value.trim(),end=to.value.trim();
    if(start||end)settings.profile={start,end};else delete settings.profile;
 };
 const direction=async reset=>{
    if(reset)from.value=to.value='';
    routeDraft();current='09-Landscape';await refresh();
 };
 local('#axPath').onclick=()=>direction(false);local('#axAuto').onclick=()=>direction(true);
 for(const input of [from,to]){
    input.oninput=()=>{routeDraft();status.textContent=t('点「预览路线」核对新起讫点。','Show route to check these endpoints.')};
    input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();direction(false)}};
 }
 routeBox.addEventListener('toggle',()=>{
   const choose=local('#axNodes');
   if(!routeBox.open||choose.childElementCount)return;
   const ids=['JUNCTIONS','OUTFALLS','DIVIDERS','STORAGE'].flatMap(s=>model.rows(s).map(row=>row[0]));
   choose.innerHTML=ids.slice(0,5000).map(id=>'<option value="'+esc(id)+'"></option>').join('');
 });
 const formats=()=>Array.from(root.querySelectorAll('.ax-fmt input:checked:not(:disabled)'),v=>v.value);
 function list(){
 local('#axlist').innerHTML=pages.map(o=>`<div class="ax-row ${current===o.id?'is-on':''}"><input type="checkbox" data-page="${o.id}" ${settings.pages.includes(o.id)?'checked':''}><button data-sheet="${o.id}"><small>${o.id.slice(0,2)}</small>${esc(o.title)}</button></div>`).join('');
 local('#axnumber').textContent=(1+pages.findIndex(x=>x.id===current))+' / '+pages.length;
 }
 async function view(k){
 const turn=++seq;current=k;list();local('#axtitle').textContent=pages.find(x=>x.id===current)?.title||'';
 const rg=gardens[k],msg=local('#axhint');
 msg.style.color=rg?(rg.hasReport?'#096756':'#a9472f'):hintColor;
 msg.textContent=!rg?hint:rg.count+t(' 个单元',' units')+'   /   '+num(rg.area,2)+' m² · '+
    (rg.hasReport?t('按设施面积将报告水深折算为体积。导出附分区表 RainGardens.csv。','Report depths use garden area. See RainGardens.csv for volumes.'):
      t('报告水量未能完整匹配，图中仅列模型参数。请检查 RPT 和导出清单。','Incomplete report match. Only model parameters are shown. Check RPT and Manifest.json.'));
 local('#axProblem').hidden=true;
 if(k==='09-Landscape'&&routeError){
    local('#axProblem').hidden=false;local('#axProblem').textContent=routeError;
    msg.style.color='#a9472f';msg.textContent=routeError;local('#axpreview').hidden=true;return
 }
 const vector=await api('sheet',{id:k});if(!alive||turn!==seq)return;
 local('#axpreview').src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(vector);local('#axpreview').hidden=false
 }
 async function refresh(){
 let n=++ver;
 const title=local('#axproject').value,scenario=local('#axscenario').value;
 const boardTitle=local('#axboard').value;titles[name+'|'+lang]=[title,scenario,boardTitle];settings.palette=local('#axpalette').value;settings.labels=local('#axlabels').checked;
 const d=await api('atlas',{title,scenario,boardTitle,profile:settings.profile,lang,baseline:base,text:source,results:!!meta&&!runData?.external,report:runData?.report||'',palette:settings.palette,labels:settings.labels});
 if(!alive||n!==ver)return;
 pages=d.pages;
 const route=d.profile;
 routeBox.hidden=!d.canProfile;
 routeError=route?.error||'';
 status.textContent=routeError||(route?[route.start+' → '+route.end,num(route.length,2)+' '+route.unit,route.n+t(' 段',' links'),route.mapped?'':t('平面定位不完整','Incomplete map')].filter(Boolean).join(' · '):t('没有连续的排口路径。','No continuous outfall route.'));
 status.classList.toggle('warn',!!routeError);
 if(routeError)routeBox.open=true;
 const bx=local('#axb'),sel=local('#axbsrc'),loaded=sel.querySelector('option[value="active"]');
 loaded.hidden=!d.site;if(d.site)loaded.textContent=t('已载入 · ','Loaded · ')+d.site;
 bx.disabled=!d.blender||!d.results||d.daily;
 if(bx.disabled)bx.checked=false;
 if(firstDemo&&firstDemo===meta?.job&&d.results){
    firstDemo=null;
    if(!bx.disabled){
      bx.checked=true;sel.value='example';
      local('#axposterDpi').value='150';
    }
    for(const key of ['psd','native','png','pdf','svg','html']){
       const c=local('.ax-fmt input[value="'+key+'"]');if(c)c.checked=true;
    }
    onFormat();
 }
 local('#axbnote').textContent=!d.blender?t('在场地页指定 Blender','Locate Blender in Site'):d.daily?t('逐日筛查不生成三维峰值图','Unavailable for daily screening'):!d.results?t('模拟后开启三维出图','Run first to enable'):(d.sketchup?'SKP  +  ':'')+'BLEND  +  PSD  +  PNG';
 local('#axboptions').hidden=!bx.checked;
 const exhibit=pages.find(o=>o.id==='09-Landscape'||o.id==='10-Rainfall');local('#axcaption').hidden=!exhibit||d.daily;
 if(!pages.some(o=>o.id===current))current=(pages.find(o=>o.id==='11-Event')||exhibit||pages[0]).id;
 if(settings.pages==null)settings.pages=pages.map(o=>o.id);
 else settings.pages=settings.pages.filter(key=>pages.some(p=>p.id===key));
 remember();
 local('#axhint').textContent=!d.geometry?t('项目缺少平面坐标，请检查模型数据。','Add map coordinates to draw the plan.'):d.results?t('模拟结果已关联。图示峰值取报告时刻样本，实际工程请核对计算报告。','Results linked. Peaks use saved samples. Check the simulation report.'):t('重新运行当前工程可增加径流、溢流、管道及过程线图。','Run this model to add hydrology and hydraulic sheets.');
 const descr=local('#axhint');
 if(base&&meta?.job&&base.job!==meta.job){
   const x=(d.issues||[]).filter(v=>v.level!=='info').map(v=>v[lang]||v.en);
   descr.textContent=(d.paired?t('对比基准','Baseline'):t('两方案无法直接出图','Comparison unavailable'))+' · '+base.title+'  '+x.join(' ');
   descr.style.color=d.paired?'#096756':'#a9472f'
 }else if(d.results){descr.textContent=t('峰值取报告时刻。可在「方案对比」锁定基准，再运行同场地的新设计，生成第 08 张对比图。','Peaks use saved samples. Pin a baseline in Compare, then run a design for the same site to add sheet 08.')}
 local('#axmeta').textContent='A3   /   420 × 297 mm     ·     '+d.units+'     ·     '+(d.results?t('当前模型与模拟输出','Model & results'):t('仅模型输入','Model only'))+'     ·     SketchUp '+(d.sketchup?'✓':'—');
 if(d.daily)descr.textContent=t('产流筛查工程仅输出地表资料与水量分析。选中降水历，可查看输入日量和报告水量。','Runoff screening includes surface sheets and a daily water budget. See the rainfall calendar for input totals and report values.');
 if(d.invalidDaily){descr.textContent=t('日量情景的时间、雨量计或引用已改变。请核对 VOLUME、24:00、P2025 和完整日界，或在全国数据页重新生成。降水历已隐藏。','Daily inputs changed. Check VOLUME, 24:00, P2025, full days and gauge references, or rebuild in Climate. The calendar is unavailable.');descr.style.color='#a9472f'}
 gardens=d.gardens||{};hint=descr.textContent;hintColor=descr.style.color;
 await view(current)
 if(alive&&n===ver)return d.ticket;
 }
 local('#axpalette').value=settings.palette;local('#axdpi').value=settings.dpi;
 local('#axb').checked=bundle.enabled;local('#axbsrc').value=bundle.source;
 local('#axbstyle').value=bundle.style;local('#axbpx').value=bundle.pixels;
 local('#axposter').checked=bundle.poster;local('#axposterDpi').value=bundle.posterDpi;
 local('#axposterDpi').disabled=!bundle.poster;
 function remember(){
    settings.dpi=+local('#axdpi').value;
    titles[name+'|'+lang]=['axproject','axscenario','axboard'].map(id=>local('#'+id).value);
    bundle={enabled:local('#axb').checked,source:local('#axbsrc').value,style:local('#axbstyle').value,
      pixels:+local('#axbpx').value,poster:local('#axposter').checked,posterDpi:+local('#axposterDpi').value}
 }
 root.addEventListener('change',remember);
 root.addEventListener('input',e=>{if(e.target.matches('input[type=text],#axproject,#axscenario,#axboard'))remember()});
 local('#axlist').onclick=e=>{const b=e.target.closest('[data-sheet]');if(b)view(b.dataset.sheet)};
 local('#axlist').onchange=()=>{settings.pages=Array.from(root.querySelectorAll('[data-page]:checked'),x=>x.dataset.page)};
 local('#axb').onchange=()=>{local('#axboptions').hidden=!local('#axb').checked};
 local('#axposter').onchange=()=>{local('#axposterDpi').disabled=!local('#axposter').checked};
 for(const id of ['axboard','axproject','axscenario','axpalette','axlabels'])local('#'+id).onchange=refresh;
 function onFormat(){
   const enabled=local('.ax-fmt [value="psd"]').checked;
   local('#axtype').hidden=!enabled;
   local('#axtype input').disabled=!enabled;
   settings.formats=Array.from(root.querySelectorAll('.ax-fmt input:checked'),v=>v.value)
 }
 for(let b of root.querySelectorAll('.ax-fmt input'))b.onchange=onFormat;onFormat();
 at('axall',()=>{settings.pages=pages.map(x=>x.id);list()});at('axonly',()=>{settings.pages=[current];list()});
 const go=dir=>view(pages[(pages.findIndex(o=>o.id===current)+dir+pages.length)%pages.length].id);
 at('axprev',()=>go(-1));at('axnext',()=>go(1));at('axzoom',()=>local('.ax-art').classList.toggle('big'));
 at('axfolder',()=>api('exportFolder'));
 at('axshow',()=>DesignReview.open());
 at('axverify',()=>Handoff.open());
 api('lastDesign').then(b=>{if(alive&&b?.names?.length)local('#axshow').hidden=false});
 at('axpaint',()=>{if(!pending&&!running)DesignPaint(refresh)});
 at('axredraw',()=>{if(!pending&&!running)ReturnSite.open(refresh)});
 at('axmake',async()=>{
 if(pending)return;
 if(!settings.pages?.length||!formats().length){toast(t('选择至少一张图和一种格式','Select a sheet and format'),true);return}
 pending=true;local('#axmake').disabled=true;local('#axfolder').hidden=local('#axproof').hidden=true;
 const progress=local('#axprogress');progress.textContent=t('请选择导出目录…','Choose a folder…');
 let timer;
 try{
 const ticket=await refresh();
 if(!ticket){progress.textContent=t('图纸已变化，请核对后重新导出。','Preview changed. Check and export again.');return}
 settings.dpi=+local('#axdpi').value;
 timer=setInterval(async()=>{const f=await api('exportStatus');if(f&&alive&&pending)progress.textContent=f},700);
 const bundle=local('#axb').checked?{source:local('#axbsrc').value,style:local('#axbstyle').value,pixels:+local('#axbpx').value,poster:local('#axposter').checked,posterDpi:+local('#axposterDpi').value}:null;
 if(routeError&&(settings.pages.includes('09-Landscape')||bundle)){
   progress.textContent=routeError;routeBox.open=true;from.focus();return
 }
 const r=await api('makeBook',{ticket,formats:formats(),pages:settings.pages,dpi:settings.dpi,bundle});
 if(!r){progress.textContent='';return}
 progress.textContent=t('已输出 ','Exported ')+r.files.length+t(' 项',' items');local('#axfolder').hidden=false;
 if(r.hasDesign)local('#axshow').hidden=false;
 if(r.review){
   local('#axproof').hidden=false;
   local('#axproof').onclick=()=>api('openProof',{sha:r.review.sha256})
 }
 if(r.errors.length)await modal(t('部分文件未能生成','Some files failed'),'<p style="overflow-wrap:anywhere">'+r.errors.map(esc).join('<br>')+'</p>',t('关闭','Close'),false);
 else if(r.warnings?.length)await modal(t('三维模型提示','3D model notes'),'<p>'+r.warnings.map(esc).join('<br>')+'</p>',t('关闭','Close'),false);
 else if(r.hasDesign&&alive&&page==='atlas'&&!$('#dialog').open)await DesignReview.open();
 else toast(t('已生成图集，文件夹在 ','Atlas created in ')+r.folder)
 }finally{pending=false;clearInterval(timer);if(alive)local('#axmake').disabled=false}
 });
 refresh();
 return {destroy:()=>{alive=false;seq++;ver++}}
 }
 return {mount,primeDemo,archive,restore,busy:()=>pending}
})();

