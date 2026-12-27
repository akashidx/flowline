window.PlacementDetail=({count,op,t,fmt,action,trigger,originalSite=false,stormBoard=false})=>{
    const element=id=>document.getElementById('ad'+id);
    if(!count||element('Book'))return;
    const book=document.createElement('dialog');
    book.id='adBook';book.setAttribute('aria-labelledby','adBookTitle');
    const presets=stormBoard?[['Full',t('全图','Fit')],['Plan',t('场地落位','Site')],['Axon',t('逐场径流','Storms')],['Cut',t('方案对比','Performance')]]:[['Full',t('全图','Fit')],['Plan',t('平面','Plan')],['Axon',t('轴测与读数','Terrain')],['Cut',t('剖面','Profile')]];
    book.innerHTML='<header><b id="adBookTitle">'+(stormBoard?t('综合展板','Storm overview'):originalSite?t('原位剖面','Original terrain'):t('改绘详图','Terrain details'))+'</b>'+
       '<div class="ad-book-tabs">'+presets.map(q=>action('See'+q[0],q[1])).join('')+'</div><div>'+
       action('Less','−')+action('More','＋')+'</div>'+
       (count>1?action('Prev','‹')+'<span id="adCount"></span>'+action('Next','›'):'')+
       action('BookDone',t('关闭','Close'))+'</header>'+
       '<div class="ad-paper" tabindex="0"><div class="ad-crop"><div class="ad-print"><img draggable="false"><i id="adPin"></i><i id="adRule"></i><i id="adSpot"></i><i id="adHigh"></i></div></div>'+
       '<div id="adRelated" hidden><div class="ad-mini"><img draggable="false" alt=""><i id="adSmall"></i></div>'+
       '<div><b>'+t('沿 A–B 核对测点','Explore a station along A–B')+'</b><strong id="adGround"></strong><p id="adXY"></p><p id="adAlong"></p>'+
       '<p>'+t('点上方剖面或移动下方滑块，平面和剖面上的黄点对应同一个地面位置。','Select the profile or move the slider. The yellow points mark the same ground position.')+'</p></div></div></div>'+
       '<div id="adProbe"><b>A</b><input id="adStation" type="range" min="0" max="10000" step="1" value="5000" aria-label="'+t('剖面测点','Profile station')+'"><b>B</b>'+
       '<output id="adReading" for="adStation"></output>'+action('Atold',t('原位段中点','Old midpoint'))+action('Atnew',t('改绘段中点','New midpoint'))+'</div><footer><span id="adBookHint" role="status"></span><span>PDF　/　SVG　/　PSD　/　PNG</span></footer>';
    document.body.appendChild(book);
    if(originalSite){
        element('Rule').style.height='11.2%';
        element('Atold').hidden=true;element('Atold').style.display='none';
        element('Atnew').textContent=t('占地段中点','Footprint midpoint')
    }
    const scroller=book.querySelector('.ad-paper'),img=book.querySelector('img');
    let focus=0,ratio=1,active=0,seq=0,drag,trace,nativeWidth=0;
    const pane=book.querySelector('.ad-crop'),page=book.querySelector('.ad-print'),slider=element('Station');
    const tiles=stormBoard?[[0,0,1680,1188],[36,250,883,650],[940,248,700,810],[36,760,883,292]]:[[0,0,1680,1188],[30,147,956,634],[984,147,666,634],[26,793,1628,276]];
    function resize(){
        const [x,y,w,h]=tiles[focus];
        nativeWidth=Math.max(0.2,Math.min((scroller.clientWidth-38)/w,(scroller.clientHeight-38)/h))*ratio;
        const space=scroller.clientHeight-h*nativeWidth-60;
        element('Related').hidden=stormBoard||focus!==3||space<145||scroller.clientWidth<680;
        const tall=Math.min(370,Math.max(145,space));
        element('Related').style.height=tall+'px';
        element('Related').querySelector('.ad-mini').style.width=(tall*905/516)+'px';
        pane.style.width=(w*nativeWidth)+'px';pane.style.height=(h*nativeWidth)+'px';
        page.style.cssText='left:'+(-x*nativeWidth)+'px;top:'+(-y*nativeWidth)+'px;width:'+(1680*nativeWidth)+'px;height:'+(1188*nativeWidth)+'px'
    }
    function set(index){
        focus=index;ratio=1;
        if(stormBoard&&boardReady){
            hint.textContent=boardHints[focus];element('Ledger').hidden=focus!==3
        }
        presets.forEach(([id],i)=>element('See'+id).setAttribute('aria-pressed',String(i===focus)));
        resize();scroller.scrollTo(0,0)
    }
    function zoom(k){
        const old=pane.getBoundingClientRect(),r=scroller.getBoundingClientRect();
        if(!old.width||!old.height)return;
        const u=(r.x+scroller.clientWidth/2-old.x)/old.width,v=(r.y+scroller.clientHeight/2-old.y)/old.height;
        ratio=Math.min(5,Math.max(.72,ratio*k));resize();
        scroller.scrollTo(16+pane.offsetWidth*u-scroller.clientWidth/2,16+pane.offsetHeight*v-scroller.clientHeight/2)
    }
    const mark=(el,p)=>{
      el.style.left=(100*p[0]/1680)+'%';el.style.top=(100*p[1]/1188)+'%';
    };
    function probe(){
        if(!trace)return;
        const sec=trace.section,{map_cut:[a,b],axes}=trace.display;
        const u=Number(slider.value)/10000;
        const d=u*sec.length_m;
        const segment=sec.segments.find(s=>d>=s.d0-1e-7&&d<=s.d1+1e-7);
        const within=r=>r.some(([l,h])=>d>=l&&d<=h);
        const old=within(sec.old),now=within(sec.new);
        const where=originalSite?(now?t('占地内','Inside footprint'):t('占地外','Outside')):old&&now?t('两者重叠','Overlap'):old?t('仅原位','Original only'):now?t('仅改绘','Revised only'):t('占地外','Outside');
        const x=axes.x0+axes.w*u;
        const plan=[a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u];
        mark(element('Pin'),plan);
        element('Small').style.left=(plan[0]-55)/905*100+'%';
        element('Small').style.top=(plan[1]-204)/516*100+'%';
        mark(element('Rule'),[x,originalSite?882:845]);
        element('Spot').hidden=!segment;
        const height=segment?segment.z0+(segment.z1-segment.z0)*(d-segment.d0)/(segment.d1-segment.d0):null;
        if(segment)mark(element('Spot'),[x,axes.base-(height-axes.lo)*axes.dz]);
        const ax=trace.display.axon;
        element('High').hidden=!segment;
        if(segment)mark(element('High'),[ax.a[0]+(ax.b[0]-ax.a[0])*u,ax.a[1]+(ax.b[1]-ax.a[1])*u-(height-ax.z0)*ax.scale]);
        const ground=segment?t('地面高程 ','Elevation ')+height.toFixed(3)+' m':t('此处无地形','No ground data');
        element('Ground').textContent=ground;
        const xy=sec.a.map((v,k)=>v+u*(sec.b[k]-v));
        element('XY').textContent='X '+fmt(xy[0])+' m     /     Y '+fmt(xy[1])+' m';
        element('Along').textContent=t('距 A ','From A ')+fmt(d)+' m    ·    '+(segment?segment.id+'    ·    '+where:t('缺测','Gap'));
        const reading=t('距 A ','From A ')+fmt(d)+' m    ·    '+
          (segment?segment.id+'    ·    Z '+height.toFixed(3)+' m    ·    '+where:t('无地形数据','Terrain gap'));
        element('Reading').textContent=reading;slider.setAttribute('aria-valuetext',reading)
    }
    function jump(key){
        const intervals=trace.section[key];
        if(!intervals.length)return;
        const [a,b]=intervals[0];slider.value=5000*(a+b)/trace.section.length_m;probe();
    }
    slider.oninput=probe;
    for(const k of ['old','new'])element('At'+k).onclick=()=>jump(k);
    img.onclick=e=>{
        if(!trace||focus===2)return;
        const r=img.getBoundingClientRect(),x=(e.clientX-r.left)*1680/r.width,y=(e.clientY-r.top)*1188/r.height;
        const {axes,map_cut:[a,b]}=trace.display;
        let p;
        if(y>=840&&y<1042)p=(x-axes.x0)/axes.w;
        else if(x<965&&y>199&&y<720){
            const dx=b[0]-a[0],dy=b[1]-a[1];
            p=((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy);
            if(Math.hypot(x-(a[0]+dx*p),y-(a[1]+dy*p))>15/nativeWidth)return
        }else return;
        if(p>=0&&p<=1){slider.value=p*10000;probe()}
    };
    const hint=element('BookHint');
    let boardReady=false;
    const boardHints=stormBoard?[
       t('字母是场次，数字是方案。导出全套后在 StormChecks/Overview.pdf 查看。','Letters mark storms, numbers mark plans. Export set includes StormChecks/Overview.pdf.'),
       t('色块是改造占地。+Y 指模型坐标方向，地形来自原场地。','Color marks the footprint. +Y follows the model axes. Elevations, if shown, are from the original site.'),
       t('蓝柱看小时雨量，灰线看现状。每行刻度相同，小时雨可能平滑短时峰值。','Blue bars show hourly rain. Gray lines are the baseline. Axes are shared. Hourly rain may smooth short peaks.'),
       t('两列分别取各场的最低值。减量下限不大于零时，报告精度不足以证实每场都能减量。','Each column shows its own minimum. Non-positive bounds leave the volume cut uncertain in at least one storm.')
    ]:[];
    if(stormBoard){
        book.classList.add('ad-storm-book');
        element('Probe').replaceChildren();
        book.querySelector('footer span:last-child').textContent=t('拖动平移　·　双击恢复','Drag to pan · Double-click to fit')
    }
    function learn(data){
        const bar=element('Probe'),keys=data.rows;
        const question=document.createElement('b'),reply=document.createElement('span');
        question.textContent=t('哪场的现状径流峰值最高？','Which storm has the highest baseline runoff peak?');
        reply.setAttribute('role','status');
        reply.textContent=t('试着选一个字母。按图中数值判断。','Choose a letter using the printed peaks.');
        bar.append(question);
        const largest=Math.max(...keys.map(r=>Number(r.peak)));
        const highlight=document.createElement('i');
        highlight.className='ad-storm-mark';highlight.hidden=true;
        page.append(highlight);
        keys.forEach((r,i)=>{
            const b=document.createElement('button');
            b.type='button';b.className='ad-button';b.textContent=r.letter;
            b.setAttribute('aria-pressed','false');
            b.onclick=()=>{
                const yes=Number(r.peak)===largest;
                bar.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
                const lead=yes?t('答对了。','Correct. '):t('再比一比灰色峰值。','Compare the gray peaks again. ');
                reply.textContent=lead+r.letter+'　'+r.peak+' '+data.unit+t('　出现于 ','　at ')+r.time.slice(5,16).replace('T',' ')+t('（北京时间）',' UTC+8');
                const h=731/keys.length;
                highlight.style.top=((318+i*h)*100/1188)+'%';
                highlight.style.height=((h-5)*100/1188)+'%';
                highlight.hidden=false;
                set(2)
            };
            bar.append(b)
        });
        bar.append(reply);
        img.alt=t('各方案在原场地的位置和不同场次的径流过程。','Plan footprints and runoff profiles by storm.')+
            keys.map(r=>r.letter+' '+r.date+' '+r.peak+' '+data.unit).join(' / ');
        const ledger=document.createElement('div');
        ledger.id='adLedger';
        ledger.hidden=true;
        const write=(node,tag,text)=>{
            const part=document.createElement(tag);part.textContent=text;node.append(part);return part
        };
        write(ledger,'h3',t('减量为什么可能“未证实”？','Why might a volume cut be unresolved?'));
        write(ledger,'p',t('每案取减量下限最低的一场。把现状减去半个报告刻度，方案加上半个刻度（约 ','Take one storm with the lowest bound for each plan. Subtract half a reporting unit from baseline and add it to design (≈ ')+data.ledger[0].half+t(' m³），再看能否区分。',' m³). Compare again.'));
        const cols=document.createElement('div');ledger.append(cols);
        for(const r of data.ledger){
            const c=document.createElement('section');cols.append(c);
            write(c,'b',t('方案 ','Plan ')+r.number+t('　/　场次 ','　/　Storm ')+r.letter);
            write(c,'p',t('报告值　','Reported　')+r.base+' → '+r.design+' m³　·　'+r.value);
            write(c,'p',t('保守比较　','Tightest gap　')+r.low+' → '+r.high+' m³');
            const row=write(c,'strong',t('下限 ','Bound ')+r.bound+'　·　'+(r.unresolved?
                t('仍无法区分','Unresolved'):t('仍能区分','Still distinct')));
            if(r.unresolved)row.className='overlap'
        }
        scroller.append(ledger);
        tiles[1][3]=data.top-243;
        tiles[3][1]=data.top+15;tiles[3][3]=1045-data.top;
        img.hidden=false;pane.style.visibility='visible';bar.inert=false;
        boardReady=true;set(0)
    }
    async function load(page){
        if(page<0||page>=count)return;
        active=page;
        const token=++seq;
        if(count>1){
            element('Prev').disabled=active===0;element('Next').disabled=active===count-1;
            element('Count').textContent=(page+1)+' / '+count
        }
        hint.textContent=t('正在打开图纸…','Opening drawing…');
        img.hidden=true;trace=null;element('Probe').inert=true;pane.style.visibility='hidden';
        try{
            const data=await op('detailPage',{page});
            if(token!==seq||!book.open)return;
            img.alt=t('局部平面、地形轴测与剖面','Detail, terrain and profile');
            img.src=data.image;await img.decode();
            if(token!==seq||!book.open)return;
            if(stormBoard){learn(data);return}
            trace=data.trace;
            element('Related').querySelector('img').src=data.image;
            for(const key of ['old','new']){
                const btn=element('At'+key);btn.disabled=!trace.section[key].length;
                btn.title=btn.disabled?t('剖线未穿过此占地','The section misses this footprint'):t('定位到剖线与占地交段的中点','Locate the midpoint of the intersected segment')
            }
            img.hidden=false;pane.style.visibility='visible';element('Probe').inert=false;
            jump('new');probe();
            hint.textContent=data.name+'　·　'+(originalSite?t('原始地形，可在导出全套的 Terrain 目录找到此图。','Existing terrain. Export set includes this sheet in Terrain.'):t('拖动平移，双击恢复全图。剖面数值见 Sections.csv。','Drag to pan. Double-click to fit. See Sections.csv for profile data.'));
            set(focus)
        }catch(e){if(token===seq)hint.textContent=e.message}
    }
    presets.forEach(([id],index)=>element('See'+id).onclick=()=>set(index));
    if(count>1){
        element('Prev').onclick=()=>load(active-1);element('Next').onclick=()=>load(active+1)
    }
    for(const [id,k] of [['Less',.8],['More',1.25]]){
        const b=element(id);b.onclick=()=>zoom(k);
        b.setAttribute('aria-label',k>1?t('放大','Zoom in'):t('缩小','Zoom out'))
    }
    scroller.ondblclick=()=>set(0);
    scroller.onpointerdown=e=>{
        if(e.button!==0||e.target!==img)return;
        drag=[e.clientX,e.clientY,scroller.scrollLeft,scroller.scrollTop];
        img.setPointerCapture(e.pointerId)
    };
    scroller.onpointermove=e=>{if(drag)scroller.scrollTo(drag[2]+drag[0]-e.clientX,drag[3]+drag[1]-e.clientY)};
    scroller.onlostpointercapture=scroller.onpointerup=()=>{drag=null};
    book.onkeydown=e=>{
        e.stopPropagation();
        if(e.key==='+'||e.key==='=')zoom(1.25);
        if(e.key==='-')zoom(.8);
        if(e.key==='0')set(0)
    };
    const observer=new ResizeObserver(()=>{if(book.open&&!img.hidden)set(focus)});
    observer.observe(book);
    // A hidden WebView2 can defer the close event. Dispose immediately so
    // the next detail never finds a stale dialog with the same id.
    const dispose=()=>{
        if(!book.isConnected)return;
        seq++;observer.disconnect();book.remove();
        if(trigger?.isConnected)trigger.focus();
    };
    const dismiss=()=>{book.close();dispose()};
    element('BookDone').onclick=dismiss;
    book.oncancel=e=>{e.preventDefault();dismiss()};
    book.onclose=dispose;
    book.showModal();load(0)
  };
/* A verified export or one same-area move. No change to the original simulation. */
window.SiteChoices=async({note,send,t,option,proof,fmt,action,check,block,info,no,preview})=>{
  const opt=option(),id=opt.score.id,ticket=proof.ticket;
  const op=(method,options={})=>send(method,{ticket,id,lang,...options});
  const element=id=>document.getElementById('ad'+id);
  block(true);
  let cfg;
  try{cfg=await op('modelInfo')}catch(e){no(e);return}finally{block(false)}
  const body=element('Body'),footer=element('Footer');
  const freeze=flag=>{body.inert=footer.inert=flag;note.classList.toggle('ad-place',flag)};
  function close(){freeze(false);info();preview(null);element('Models')?.focus()}
  function panel(html){
    info();note.hidden=false;note.innerHTML=html;freeze(true);
    element('No').onclick=close;
    element('No').focus()
  }
  function show(out){
    const v=out.placement,edit=out.review;
    const prefix=edit?t('改绘已核验','Revised locations checked'):t('已贴合原场地','Placed on the source terrain');
    const board=out.overview?t('综合展板见 Plans/StormChecks/Overview.pdf。','See Plans/StormChecks/Overview.pdf. '):'';
    const msg=board+(out.bundled?t('保留 Design 底模和 Plans 原件，分层平面见 Plans/Choices.psd。','Keep Design and Plans intact. The layered plan is Plans/Choices.psd. '):'')+t('高程取自原地形，净距按平面计算。','Heights follow the terrain. Clearance is horizontal.')+(out.warnings?.length?t('　附加输出有提示，请核对 Design/Link.json。','  Check additional export notes in Design/Link.json.'):'');
    const rev=t('分区和占地不变，沿用原模拟。新位置和图纸保存在独立目录。','Catchments and areas stay fixed. The revised drawings use the original SWMM results.');
    const detail=out.detail_count?action('Detail',t('改绘详图','Details'),'','map'):'';
    const measurements=x=>t('地形标高','Ground Z')+'　'+fmt(x.min_z)+' – '+fmt(x.max_z)+' m　　'+t('最小净距','Min. clearance')+'　'+fmt(x.clearance)+' m　　'+t('最大坡度','Max. grade')+'　'+fmt(x.max_slope)+'%';
    const put=edit?`<button class="ad-button" id="adToggleXY">${t('查看原位','Show original')}</button>`:'';
    panel(`<div class="ad-move"><div><b>${prefix}　·　${out.formats.join(' + ')}　·　${esc(out.folder)}</b>
      <p>${measurements(v)}</p>
      <span>${edit?rev:msg}</span></div>
      <div>${detail}${put}${action('Reveal',t('打开目录','Folder'),'','folder-open')}${action('No',t('返回比选','Back'),'ad-primary')}</div></div>`);
    if(detail)element('Detail').onclick=()=>window.PlacementDetail({count:out.detail_count,op,t,fmt,action,trigger:element('Detail')});
    element('Reveal').onclick=()=>op('reveal').catch(e=>toast(e.message,true));
    if(edit){
       preview(v,true);let now=true;
       const desc=note.querySelector('.ad-move>div>b');
       const name=desc.textContent;
       desc.textContent=name+t('　·　当前图示为改绘',' · Revised map');
       element('ToggleXY').onclick=e=>{
          now=!now;preview(now?v:null);
          note.querySelector('.ad-move p').textContent=measurements(now?v:out.prior);
          desc.textContent=name+(now?t('　·　当前图示为改绘',' · Revised map'):t('　·　当前图示为原位',' · Original map'));
          e.currentTarget.textContent=now?t('查看原位','Show original'):t('查看改绘','Show revision');
       }
    }
  }
  async function produce(read,resume=false){
    const params={origin:element('Origin').value,skp:element('Skp').checked,blend:element('Blend').checked};
    if(!params.skp&&!params.blend){element('SiteHint').textContent=t('请勾选要输出的模型格式。','Choose a model format.');return}
    freeze(false);block(true);
    info(resume?(params.origin==='folder'?t('依次选择原 Design、首次落位目录、改绘副本和新输出位置。','Choose the original Design, first placement folder, edited copy and destination in order.'):
           t('依次选择首次落位目录、改绘副本和新输出位置。','Select the original placement folder, edited copy and destination.')):read?t('选择改绘后的 SKP 或 BLEND 副本，再选择新输出位置。','Pick an edited copy, then a new output location.'):
        params.origin==='folder'?t('先选含 Link.json 的 Design 文件夹，再选输出位置。','Select the Design folder containing Link.json, then a destination.'):
        t('请选择输出位置。正在核验同源场地，输出并重新检查模型。','Choose a destination. Verifying the original terrain and exported models.'));
    try{
        const out=await op(resume?'resumeModel':read?'readModel':'models',params);
        block(false);
        if(out)show(out);else close()
    }catch(e){block(false);no(e)}
  }
  const resume=action('Resume3D',t('从旧包读回…','Read earlier edit…'),'','upload');
  const read=cfg.can_read?action('Read3D',t('读回改绘…','Read edit…'),'','upload'):'';
  const ok=cfg.skp||cfg.blend;
  const hint=ok?(cfg.can_read?t('读回本轮最近输出的模型副本。只改所选方案的 XY 平面轮廓，保持分区、面积和块数。','Read a copy from the latest export. Only edit this option’s XY outline. Keep zones, areas and part counts.'):
        t('先用同一现状工程导出三维设计包。模型底图保留现状属性，彩色贴面显示改造位置。','Export a 3D Design folder using the same reference input. Terrain data stays at baseline. Coloured overlays locate each option.')):
        t('请先在「场地模型」指定 Blender 或 SketchUp 的安装位置。','Locate Blender or SketchUp in 3D Site first.');
  panel(`<div class="ad-move"><div><div class="ad-target"><b>${t('三维落位','3D placement')}</b>
      <select id="adOrigin" aria-label="${t('场地来源','Terrain source')}">
        ${cfg.site?`<option value="site">${t('当前场地 · 自动建底模','Active site · build base')}</option>`:''}
        ${cfg.recent?`<option value="recent">${t('最近导出的同源设计包','Last matching Design')}</option>`:''}
        ${cfg.demo?`<option value="demo">${t('溪畔社区 · 同源示例','Brookside example')}</option>`:''}
        <option value="folder">${t('选择 Design 文件夹…','Choose Design folder…')}</option>
      </select>
      ${check('Skp','SketchUp',cfg.skp,!cfg.skp)}${check('Blend','Blender',cfg.blend,!cfg.blend)}</div>
      <p id="adSiteHint">${hint}</p></div><div>${action('No',t('取消','Cancel'))}${read}${ok?resume:''}${ok?action('To3D',t('输出模型…','Export 3D…'),'ad-primary','box'):''}</div></div>`);
  if(ok){
    function explain(){
      const direct=element('Origin').value==='site';
      const prev=t('可直接读回本轮最近导出的改绘副本。','You can read the latest edited copy directly.');
      const text=direct?
        cfg.site+'  ·  '+t('基准复算后自动保存同源底模和分层平面图。请保留整个落位目录，另存改绘副本。','Builds the reference model and layered plan. Keep the whole folder. Edit copies only.')+(cfg.can_read?' '+prev:''):hint;
      element('SiteHint').textContent=text
    }
    element('Origin').onchange=explain;explain();
    element('To3D').onclick=()=>produce(false);
    element('Resume3D').onclick=()=>{
      const from=element('Origin').value;
      const steps=from==='site'?t('含 Design 的首次落位目录 → 改绘副本 → 新输出位置','First placement folder with Design → edited file → destination'):from==='folder'?t('原 Design 目录 → 首次落位目录 → 改绘副本 → 新输出位置','Original Design → placement folder → edited file → destination'):
         t('首次落位目录 → 改绘副本 → 新输出位置','Placement folder → edited file → destination');
      const right=note.querySelector('.ad-move>div+div');
      note.querySelector('.ad-target').hidden=true;
      element('SiteHint').innerHTML='<b>'+steps+'</b><br>'+t('请保留最初的原件和 Plans，核对现状模型与全部条件。原文件不会被覆盖。','Keep all original models and Plans. The model and search criteria must match the original export.');
      right.innerHTML=action('No',t('上一步','Back'))+action('Browse',t('开始选择…','Choose files…'),'ad-primary');
      element('Browse').onclick=()=>produce(true,true);
      element('No').onclick=()=>{
        freeze(false);element('Models').click()
      };
      element('Browse').focus()
    };
  }
  if(read)element('Read3D').onclick=()=>produce(true)
};
