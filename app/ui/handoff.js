window.Handoff=(()=>{
 async function open(initial=''){
    const d=$('#dialog');if(d.open)return;
    const t=tr,dispatch=(op,extra={})=>api('handoff',{op,...extra});
    const options=await dispatch('options');
    if(d.open)return;
    const closed=modal(t('核对设计交接','Check design package'),'<div id="hx"><div id="hxView"></div><div id="hxNote" role="status" hidden></div></div>',t('完成','Done'),false);
    d.classList.add('handoff');
    const root=$('#hx'),view=$('#hxView'),note=$('#hxNote'),ok=$('#ok');
    const action=(op,text,ic='',cls='')=>`<button class="hx-btn ${cls}" data-hx="${op}">${ic?icon(ic):''}${text}</button>`;
    const groups={blend:'Blender',skp:'SketchUp',psd:'Photoshop',plate:t('展板与图纸','Sheets'),data:t('计算与参数','Model data'),art:t('排版素材','Artwork')};
    const state={matched:t('一致','Match'),changed:t('已改动','Edited'),missing:t('未找到','Missing'),
     ambiguous:t('待辨认','Ambiguous'),renamed:t('已改名','Renamed'),extra:t('额外文件','Extra'),skipped:t('已跳过','Skipped')};
    const footer=d.querySelector('.actions');
    const left=document.createElement('div');left.className='hx-bottom';footer.prepend(left);
    d.querySelector('h2').insertAdjacentHTML('afterbegin',icon('list-checks'));
    let pair=null,sync=null,result=null,busy=false,tab='files',section='all',q='',group='',limit=80,serial=0,ready=true;
    const showMessage=(text='',bad=false)=>{note.hidden=!text;note.className=bad?'bad':'';note.textContent=text};
    const tip=t('仅在本机读取。文件一致性不能证明来源可信，也不能替代回传校验。','Local inspection. Matching files do not establish trust or validate model compatibility.');
    const go=(op,ic,label,note)=>`<button data-hx="${op}" class="hx-open">${icon(ic)}<div><strong>${label}</strong><small>${note}</small></div>${icon('chevron-right')}</button>`;
    const btns=[
      ['file','file-code',t('选择 Link.json','Select Link.json'),t('位于三维交接包的 Design 文件夹内','Inside the Design folder of the 3D export')],
      ['folder','folder-open',t('选择交接文件夹','Select a package folder'),t('选择 Design 或上一级导出目录','Choose Design or its enclosing export')],
    ];
    if(options.last)btns.push(['last','history',t('检查刚导出的设计','Check the latest export'),t('使用本次会话导出的三维设计包','Use the latest 3D package in this session')]);
    function home(){
      result=null;serial++;showMessage();
      view.innerHTML=`<div class="hx-home">
       <div class="hx-poster"><p>SKETCHUP　/　BLENDER　/　PHOTOSHOP</p>
        <h3>${t('同一块场地，\\n三种设计工具。','One site.\\nThree design tools.')}</h3>
        <img src="${window.BrooksidePreview}" alt="${t('溪畔示例','Brookside example')}">
        <div>${t('溪畔社区　·　示例轴测','Brookside  ·  Sample axonometric')}</div>
       </div>
       <div class="hx-pick"><h3>${t('检查文件与工程版本','Check files and versions')}</h3>
        <p>${t('核对设计文件是否齐全，查找改名副本，并对照源场地和 SWMM 工程。不会运行或修改模型。','Locate renamed files, check the source site and compare the SWMM project. No models are run or modified.')}</p>
        ${btns.map(b=>go(...b)).join('')}
        ${!options.sample&&!options.revision?'':`<div class="hx-examples"><b>${t('用随附样例体验','Try a supplied package')}</b><div>
          ${options.sample?action('sample',t('初版 · SketchUp','Original · SketchUp'),'box'):''}
          ${options.revision?action('revision',t('修订 · Blender','Revision · Blender'),'layers'):''}
        </div></div>`}
       </div></div>`.replaceAll('\\n','\n');
       left.textContent=tip;
    }
    const pill=(word,cls)=>`<span class="hx-mark ${cls}">${word}</span>`;
    function identity(){
     const r=result;
     const sk=r.sourceState,flags={unchecked:t('未核对','Not checked'),match:t('一致','Match'),mismatch:t('不同','Different'),unavailable:t('不可用','Unavailable')};
     const label=r.keyOK?(r.strong?t('文本一致','Match'):t('编号相同','ID match')):t('不同','Different');
     return `<div class="hx-identity">
       <h4>${t('工程输入','SWMM input')}${pill(label,r.keyOK?r.strong?'matched':'info':'changed')}</h4>
       <strong>${esc(r.project||name)}</strong>
       <small>${r.project?t('另选工程','Selected file'):t('当前编辑内容','Current editor')} · ${esc(r.actual)}</small>
       ${r.keyOK?'':`<small>${t('导出时','At export')} · ${esc(r.key)}</small>`}
       <div>${action('project',t('选择 INP','Pick INP'),'file') + (r.project?action('current',t('用当前工程','Use editor')):'')}</div>
       </div><div class="hx-identity">
       <h4>${t('原始场地','Original site')}${pill(flags[sk],sk==='match'?'matched':sk==='unchecked'?'info':'changed')}</h4>
       <strong>${esc(r.origin)}</strong>
       <small>${r.source?t('所选文件　','Selected  ')+esc(r.source):t('用导出时读取的源文件核对','Check against the original site file')}</small>
       <div>${action('source',t('选择模型','Pick source'),'box')}
       ${options.loaded?action('loaded',t('用已载入文件','Use loaded')):''}
       ${r.source?action('clearSource',t('清除','Clear')):''}</div>
       </div>`;
    }
    function visual(){
      const keys=result.previews;
      if(!keys.length)return '';
      return `<div class="hx-visual"><button id="hxZoom" data-hx="zoom" disabled><img id="hxThumb" hidden alt=""><span id="hxPreviewText">${t('准备预览…','Preparing…')}</span></button>
      <div class="hx-images">${keys.slice().reverse().map(k=>action(k,k==='Landscape.png'?t('轴测','Site'):t('A1 展板','A1 poster'))).join('')}</div></div>`;
    }
    async function image(key){
      if(!result?.previews.includes(key))return;
      const img=$('#hxThumb'),label=$('#hxPreviewText'),z=$('#hxZoom');if(!img)return;
      const id=++serial;
      for(const b of root.querySelectorAll('.hx-images button'))b.setAttribute('aria-pressed',String(b.dataset.hx===key));
      z.disabled=true;img.hidden=true;label.hidden=false;label.textContent=t('正在核对图像…','Checking image…');
      try{
       const v=await dispatch('preview',{token:result.token,key});
       if(id!==serial||!img.isConnected)return;
       if(!v?.src)throw Error(t('图像太大或格式不可用','Preview not available'));
       img.src=v.src;img.alt=key;img.hidden=false;label.hidden=true;z.disabled=false;
       z.title=key+'  ·  '+v.width+' × '+v.height;
      }catch(e){if(id===serial)label.textContent=e.message}
    }

    function shell(){
     const r=result,bad=r.rows.filter(x=>['missing','changed','skipped','ambiguous'].includes(x.state)).length;
     const renamed=r.rows.filter(x=>x.state==='renamed').length,extras=r.rows.filter(x=>x.state==='extra').length;
     const count=(n,s)=>n+' '+s;
     view.innerHTML=`<div class="hx-toolbar">
      ${action('home',t('选择其他包','Change package'),'chevron-left')}
      <div class="hx-filename"><b>${esc(r.parent)} / ${esc(r.folder)}</b><span>${r.example?t('内置练习','Example')+' · ':''}Link.json</span></div>
      <div class="hx-grow"></div>
      ${r.expected>0?action('pair',t('对照另一版','Compare versions'),'git-compare-arrows'):''}
      ${action('refresh',t('重新核对','Recheck'),'refresh-cw')}
      ${action('reveal',t('所在文件夹','Show folder'),'folder-open')}
     </div><div class="hx-layout"><aside>${visual()}${identity()}</aside><section>
       <div class="hx-sum ${bad?'warn':''}"><div class="hx-stat">${icon(bad?'triangle-alert':'circle-check')}
       <div><strong>${bad?t('清单有待确认项','Check flagged items'):renamed?t('原件齐全，名称有变','All found, some renamed'):t('清单文件齐全','All listed files present')}</strong>
       <div>${[count(r.match,t('原位一致','unchanged')),renamed?count(renamed,t('改名','renamed')):'',bad?count(bad,t('待核对','flagged')):'',extras?count(extras,t('清单外','extra')):'',r.warnings?count(r.warnings,t('导出提示','export warnings')):''].filter(Boolean).join('　·　')}</div></div></div>
       <b>${renamed+r.match}<small> / ${r.expected}</small></b></div>
       <div class="hx-tabs">
         <button data-tab="files">${t('交接文件','Files')}</button>
         <button data-tab="model">${t('工程与参数','Project & values')}${(!r.keyOK||r.analysis?.issues.length||r.sourceState==='mismatch')?'<i></i>':''}</button>
         <button data-tab="next">${t('后续操作','Next steps')}${r.restore?'<i></i>':''}</button>
       </div>
       <div id="hxPanel"></div>
     </section></div>`;
     left.innerHTML=r.restore?action('restore',t('按原名整理副本','Restore names in a copy'),'files','green')+'<span id="hxCopyStatus">'+t('在新文件夹内重建，不改动现有资料。','Builds a new folder. Originals stay in place.')+'</span>':esc(tip);
     if(r.previews.length)image(r.previews.at(-1));
     panel();
    }
    function panel(){
      const host=$('#hxPanel');host.dataset.page=tab;
      for(const el of root.querySelectorAll('[data-tab]'))el.setAttribute('aria-pressed',String(tab===el.dataset.tab));
      if(tab==='files'){
        host.innerHTML=`<div class="hx-filters">
         <select id="hxFilter" aria-label="${t('状态','Status')}">
          <option value="all">${t('全部状态','All statuses')}</option>
          <option value="check">${t('需核对','Flagged')}</option>
          ${Object.entries(state).filter(([s])=>result.rows.some(r=>r.state===s)).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}
         </select>
         <select id="hxGroup" aria-label="${t('类别','Type')}">
          <option value="">${t('全部类别','All types')}</option>
          ${Object.entries(groups).filter(([g])=>result.rows.some(r=>r.group===g)).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}
         </select>
         <input id="hxFind" type="search" placeholder="${t('搜索文件名','Find a file')}" aria-label="${t('文件名','Filename')}"><span id="hxCount"></span>
        </div><div id="hxList"></div>`;
        $('#hxFilter').value=section;$('#hxGroup').value=group;$('#hxFind').value=q;
        $('#hxFilter').onchange=e=>{section=e.target.value;limit=80;list()};
        $('#hxGroup').onchange=e=>{group=e.target.value;limit=80;list()};
        $('#hxFind').oninput=e=>{q=e.target.value;limit=80;list()};list();
      }else if(tab==='model')modelCheck(host);
      else next(host);
      host.scrollTop=0;
    }
    function list(){
      const rows=result.rows.filter(r=>(!group||r.group===group)&&(section==='all'||(section==='check'?['changed','missing','skipped','ambiguous'].includes(r.state):r.state===section))
          &&[r.name,r.actual,...(r.options||[])].some(v=>v?.toLowerCase().includes(q.trim().toLowerCase())));
      $('#hxCount').textContent=rows.length+' / '+result.rows.length;
      const wrap=$('#hxList'),before=limit>80?wrap.scrollTop:0;
      wrap.innerHTML=rows.length?rows.slice(0,limit).map(r=>{
        const memo=r.actual?`<small>→ ${esc(r.actual)}</small>`:r.options?.length?`<small>${r.choices} ${t('个候选','candidates')} · ${r.options.map(esc).join(' / ')}${r.choices>6?' …':''}</small>`:'';
        const glyph={skp:'box',psd:'layers',blend:'box',data:'table-2',art:'image',plate:'panels-top-left'}[r.group];
        return `<div class="hx-item" data-status="${r.state}"><span class="hx-symbol ${r.group}">${icon(glyph)}</span><div class="hx-path"><b>${esc(r.name)}</b>${memo}</div>
          <span class="hx-group">${groups[r.group]}</span>${pill(state[r.state],r.state)}</div>`;
      }).join('')+(rows.length>limit?action('more',t('再显示 80 项','Show 80 more'),'chevron-down'):''):`<p class="hx-null">${t('没有符合条件的文件','No matching files')}</p>`;
      wrap.scrollTop=before;
    }
    function block(title,body,kind=''){
      return `<div class="hx-block ${kind}"><h4>${title}</h4><p>${body}</p></div>`;
    }
    function modelCheck(host){
      const r=result,z=r.analysis;
      const messages={
        exact:[t('工程文本一致','Matching input text'),t('已按完整文本摘要核对。仍需另行确认外部依赖和计算结果。','Full text digest matches. External references and results require separate review.')],
        key_only:[t('旧版短编号相同','Matching legacy ID'),t('清单只记录了短编号，无法核对完整输入。','This manifest has no full input digest.')],
        comments_or_spacing:[t('注释或格式有变化','Formatting or comments changed'),t('区段内容的词元相同。请核对注释中的来源及外部引用。','Section tokens agree. Review metadata and external references.')],
        metadata_changed:[t('来源信息有变化','Metadata changed'),t('请核对场地映射、坐标或降雨来源备注。','Check site links, coordinates and rain source notes.')],
        units_changed:[t('单位不同','Units changed'),t('请核对流量、地图和长度使用的单位，再比较数值。','Check flow, map and length units before comparing values.')],
        content_changed:[t('输入内容已变','Project content changed'),t('请核对变更区段并重新计算，再更新同一版本的设计文件。','Review the changed sections, rerun and regenerate the design package.')],
        conflict:[t('清单有矛盾','Inconsistent inventory'),t('请从原始工程重新生成交接文件。','Regenerate from the original project.')],
        unknown:[t('无法确认输入差异','Differences not established'),t('请另选出图时使用的原始 INP，对照工程版本。','Choose the original INP used at export.')]
      };
      const what=z?.relation||(r.keyOK?(r.strong?'exact':'key_only'):'unknown');
      const info=messages[what]||messages.unknown;
      const changed=z?.changed_sections||[];
      const detail=changed.length?`<div class="hx-tags">${changed.slice(0,96).map(k=>'<code>['+esc(k)+']</code>').join('')}</div>`:'';
      const extra=z?.issues.filter(k=>!['percentages_changed','unresolved_catchments'].includes(k))||[];
      let markup=block(info[0],info[1],what==='exact'?'yes':'warn')+detail;
      const reasons={
       external_inputs_unchecked:t('外部输入文件尚未核对','External inputs are unchecked'),
       invalid_input:t('输入无法完整解析','Input could not be fully parsed'),
       invalid_parameters:t('参数表不完整','Incomplete parameter table'),
       invalid_preview:t('清单摘要与参数表矛盾','Inconsistent parameter summary'),
       input_table_conflict:t('工程与参数表矛盾','Input and table disagree'),
       unexpected_group_site:t('合并分区缺少唯一对应关系','Grouped zones cannot be linked individually'),
       missing_model_site:t('缺少 ModelSite.json','ModelSite.json missing'),
       model_site_conflict:t('模拟场地与参数或原始几何矛盾','Model site differs from values or source geometry'),
       surface_conflict:t('原始表面记录不一致','Surface data inconsistent'),
       invalid_site_inventory:t('场地记录不完整','Incomplete site records'),
       invalid_catchment_inventory:t('汇水区编号或数量异常','Check catchment IDs and counts'),
       invalid_input_audit:t('输入版本记录异常','Invalid input summary')
      };
      if(extra.length)markup+=block(t('请检查输入与依赖','Check inputs and dependencies'),extra.map(k=>esc(reasons[k]||t('请核对关联文件','Check linked files')+' ('+k+')')).join(' · '),'warn');
      if(z?.total){
        const pct=v=>v==null?'—':Number(v).toLocaleString('en-US',{maximumFractionDigits:6});
        const data=[...z.rows,...(z.aligned||[])].slice(0,100);
        markup+=`<h4>${t('分区不透水率','Catchment imperviousness')}　/　%</h4>
        <div class="hx-chips">${pill(z.matched+' '+t('相同','match'),'matched')}${pill(z.different+' '+t('不同','different'),z.different?'changed':'extra')}${pill(z.missing+' '+t('无法比对','unresolved'),z.missing?'missing':'extra')}${z.outside?pill(z.outside+' '+t('其他分区','other zones'),'info'):''}</div>
        <p>${t('源场地列采用出图时的记录。差值按所选 INP 减去当时模拟值，以百分点计。','Source values are from the export. Change equals selected INP minus simulated value, in percentage points.')}</p>
        ${data.length?`<table><thead><tr>${[t('分区','Zone'),t('源场地','Source'),t('出图时','At export'),t('所选 INP','INP'),t('差值','Change')].map(x=>'<th>'+x+'</th>').join('')}</tr></thead>
        <tbody>${data.map(x=>`<tr class="${x.current==null||x.delta?'drift':''}"><td>${esc(x.id)}</td><td>${pct(x.source)}</td><td>${pct(x.simulated)}</td><td>${pct(x.current)}</td><td>${x.delta>0?'+':''}${pct(x.delta)}</td></tr>`).join('')}</tbody></table>`:''}
        <p>${t('最多显示 100 条，差异在前。分区比例相同也可能存在管网或雨量变化。','Up to 100 rows, changes first. Equal percentages can coexist with network or rainfall changes.')}</p>`;
      }else markup+=block(t('无法比对分区表','No verified parameter table'),t('请检查 Parameters.csv 及关联的场地数据。','Check Parameters.csv and the linked site files.'));
      const status={
        editor:t('当前核对的是独立 INP。切换到编辑器内容后才可预览回填。','A separate INP is selected. Check against the editor to preview an update.'),
        noSite:t('本包缺少可逐区核对的 ModelSite.json、Surfaces.json 或 Parameters.csv。','This package lacks a verifiable one-to-one set of ModelSite.json, Surfaces.json and Parameters.csv.'),
        source:t('所选原场地不匹配。请先核对版本。','The original site does not match. Check the version first.'),
        conflict:t('存在文件矛盾、分区缺失或单位变化。请先核对工程和交接文件。','Resolve inconsistent files, missing zones or changed units first.'),
        same:t('已核对的分区不透水率无变化。','Verified imperviousness values are unchanged.'),
        review:t('可按出图时的不透水率预览回填。仍需逐区复核平面坐标和面积。','Preview exported imperviousness in the editor. Boundary and area checks still apply.')
      };
      const recover=r.eligibility==='review'?action('sync',t('预览回填','Preview update'),'refresh-cw','green'):r.eligibility==='editor'?action('current',t('核对当前工程','Check editor'),'file'):'';
      const callout='<div class="hx-apply"><span>'+esc(status[r.eligibility])+'</span>'+recover+'</div>';
      host.innerHTML=callout+markup;
    }

    function next(host){
      const r=result;
      let markup='';
      if(!r.complete)markup+=block(t('请先处理清单差异','Resolve flagged files first'),
       t('已改动的文件可能是设计成果，请保留。未找到时先找原件。存在同内容的多个候选时，请在副本里澄清名称。链接和快捷方式不作为原件。','Keep edited designs. Find missing originals. Resolve multiple candidates in a separate copy. Symbolic links cannot stand in for the originals.'),'warn');
      if(r.restore)markup+=block(t('需要按原始名称使用文件','Need the original filenames?'),
        t('点击下方「按原名整理副本」，选择其他位置。仅复制摘要相符的清单文件和 Link.json，不带入额外文件。','Click Restore names in a copy and choose another location. Only listed files with matching digests and Link.json are copied.'),'yes');
      if(r.sourceState!=='match'||!r.keyOK||!r.strong)markup+=block(t('原场地与工程','Source and input'),
        t('原始场地指生成这份交接包时导入的模型。选择原文件和那次使用的 INP。编辑过的 BLEND 应作为新设计另行核对。','Choose the original model imported at export and its SWMM input. Treat a modified BLEND as a new design.'),'warn');
      if(r.warnings||r.paths)markup+=block(t('检查清单备注','Check inventory notes'),
        t('清单含导出提示或疑似本机路径。分享前请核对 Link.json、贴图和模型自定义属性。','The inventory has warnings or possible local paths. Review Link.json, textures and custom properties before sharing.'),'warn');
      const has=key=>r.rows.some(x=>x.name===key&&['matched','renamed'].includes(x.state));
      if(has('Overlay.skp')||has('Analysis.skp'))markup+=block('SketchUp',t('Overlay.skp 保留原场地和结果叠图。Analysis.skp 是分析模型。保留组与对象编号，修改副本后在「场地模型」重新导入。','Overlay.skp retains the original site with a results layer. Analysis.skp is the analysis model. Keep group IDs and import the edited copy in Site.'));
      if(has('Landscape.blend'))markup+=block('Blender',t('编辑 Landscape.blend 的场地对象，另存后从「场地模型」导入。仅参数有变时选择「同步已有分区参数」，核对差值再应用。','Edit site objects in Landscape.blend and save a copy. Import through Site. For parameter-only changes use Sync existing zones and verify the preview.'));
      if(has('Flowline-A1.psd')||has('Landscape.psd'))markup+=block('Photoshop',t('展板 PSD 用于排版。要回传透水化设计，在同批次的 09-Landscape.psd 里新建 FL_DESEAL 透明像素层，另存后在「分析出图」读取副本。','Poster PSDs are for layout. Paint a transparent pixel layer named FL_DESEAL in 09-Landscape.psd from the same export. Save a copy and read it in Atlas.'));
      markup+=block(t('核对范围','Scope'),t('覆盖 Design 文件夹内的 Link.json 清单。无法证明清单来源，未验证外部贴图、字体或原始测量。仅打开你信任的模型。','Covers the Design inventory. It does not authenticate the inventory or check linked textures, fonts or surveys. Only open trusted models.'));
      host.innerHTML=markup;
    }
    async function command(op){
     if(busy||!ready)return;
     if(op==='sync'){
       if(running||Site.busy()||ProjectBook.busy()||PlateStudio.busy()){showMessage(t('请先等待当前任务完成','Wait for the active task'),true);return}
       if(result?.eligibility!=='review')return;
       sync={token:result.token,key:result.key,sourceOK:result.sourceState==='match'};ok.click();return
     }
     if(op==='pair'){pair=result.token;ok.click();return}
     if(op==='home'){home();return}
     if(op==='more'){limit+=80;list();return}
     if(op==='zoom'){
       const thumb=$('#hxThumb');
       if(thumb?.src){
         const sheet=document.createElement('div');sheet.id='hxOverlay';
         const large=document.createElement('img');large.src=thumb.src;large.alt=thumb.alt;
         sheet.append(large);sheet.insertAdjacentHTML('beforeend',action('dismiss',t('返回','Back'),'x'));
         root.append(sheet);sheet.querySelector('button').focus();
       }
       return;
     }
     if(op==='dismiss'){$('#hxOverlay')?.remove();$('#hxZoom')?.focus();return}
     if(result?.previews.includes(op)){image(op);return}
     if(op==='restore'){
       showMessage();left.innerHTML=`<span>${t('选择原目录之外的位置。仅复制清单原件。','Choose another location. Only listed files are copied.')}</span>${action('confirm',t('选择位置…','Choose location…'),'folder-open','green')}${action('cancelcopy',t('取消','Cancel'))}`;
       return;
     }
     if(op==='cancelcopy'){shell();return}
     if(op==='confirm')op='restore';
     busy=true;root.classList.add('hx-busy');ok.disabled=true;
     showMessage(op==='restore'?t('正在核对原件并建立副本…','Rechecking and creating a copy…'):t('正在核对…','Checking…'));
     try{
       const v=await dispatch(op,{token:result?.token,text:source});
       if(!ready)return;showMessage();if(!v)return;
       if(op==='reveal'||op==='destination')return;
       if(op==='restore'){
        left.innerHTML=action('destination',t('打开新文件夹','Show copy'),'folder-open','green')+`<span>${esc(v.name)}　·　${v.matched} ${t('份原件已核验','files verified')}</span>`;
        return;
       }
       const same=!!result&&result.folder===v.folder&&['source','loaded','project','current','clearSource','refresh'].includes(op);
       if(!same){tab='files';section='all';group='';q='';limit=80}
       if(['project','current'].includes(op))tab='model';
       if(!v.rows.some(r=>r.group===group))group='';
       if(!['all','check'].includes(section)&&!v.rows.some(r=>r.state===section))section='all';
       result=v;shell();
     }catch(e){
       if(ready)showMessage((result?t('未更新，仍显示上次核对内容。','No update. Showing the previous check. '):'')+e.message,true);
     }finally{busy=false;ok.disabled=false;root.classList.remove('hx-busy')}
    }
    root.onclick=left.onclick=e=>{
      if(busy)return;
      const b=e.target.closest('button');
      if(b?.dataset.hx)command(b.dataset.hx);
      else if(b?.dataset.tab){tab=b.dataset.tab;panel()}
    };
    const cancel=d.oncancel;
    d.oncancel=e=>{if(busy)e.preventDefault();else if($('#hxOverlay')){e.preventDefault();command('dismiss')}else cancel(e)};
    home();if(initial)command(initial);
    try{await closed}finally{
      ready=false;serial++;d.classList.remove('handoff');d.oncancel=null;
      try{if(sync)await SiteSync(sync);if(pair)await DesignPair.open(pair)}finally{await dispatch('clear')}
    }
 }
 return {open};
})();
