/* Page setup and print preview. System printing requires explicit user action. */
(() => {
'use strict';
const T=(s)=>s.split('|')[lang==='zh'?0:1]||s.split('|')[0],E=v=>esc(v),ids=['map','chart','atlas'],
 kinds={map:'当前地图视口|Map viewport',chart:'当前结果图|Result chart',atlas:'当前出图预览|Atlas preview',rpt:'完整报告 RPT|Full report (RPT)',inp:'模型原文 INP|Model text (INP)'},
 title=k=>T(kinds[k]),Q=s=>document.querySelector('#dialog.fp7 '+s),G=id=>Q('#fp7'+id),
 btn7=(id,text,cls='')=>'<button type="button" id="fp7'+id+'" class="'+cls+'">'+E(T(text))+'</button>',
 pick=(id,options,current)=>'<select id="fp7'+id+'">'+options.map(([v,l])=>'<option value="'+E(v)+'" '+(v===current?'selected':'')+'>'+E(T(l))+'</option>').join('')+'</select>',
 fld=(label,el)=>'<label><span>'+E(T(label))+'</span>'+el+'</label>',
 line=(...parts)=>'<div class="fprow">'+parts.join('')+'</div>',
 numbox=(id,v,min,max,step=1)=>'<input id="fp7'+id+'" value="'+v+'" type="number" min="'+min+'" max="'+max+'" step="'+step+'">',
 check=(id,t,on)=>'<label class="fpcheck"><input id="fp7'+id+'" type="checkbox" '+(on?'checked':'')+'>'+E(T(t))+'</label>',
 group=(label,contents)=>'<section><h3>'+T(label)+'</h3>'+contents+'</section>',
 panels={map:'地图|Network',chart:'结果图|Chart',atlas:'图纸|Sheet',rpt:'模拟报告|Simulation report',inp:'模型原文|Model input'},
 align=[['l','左|Left'],['c','居中|Centre'],['r','右|Right']],
 numberPositions=[['none','无|None'],['tl','左上|Top left'],['tc','上中|Top centre'],['tr','右上|Top right'],['bl','左下|Bottom left'],['bc','下中|Bottom centre'],['br','右下|Bottom right']];
let dialog=null;
// Preferences are local to the open project; never cache its text, images or requested page range.
let committed=null;
const settings=['paper','orient','top','bottom','left','right','hOn','header','headPos','fOn','footer','footPos','numbers','frame','scale','size','auto'];
function remember(d){
 const values={};
 for(const k of settings){
   const e=G(k);
   // A hidden, invalid graphic/text field cannot become the next document's default.
   values[k]=e.type==='checkbox'?e.checked:e.validity.valid&&(!e.matches('[type=number]')||e.value!=='')?e.value:d.defaults?.values[k]??e.defaultValue
 }
 return {values,customHead:!!d.customHead,device:value('device'),info:d.info||null}
}
function restore(d,cfg){
 if(!cfg)return;
 for(const [k,v] of Object.entries(cfg.values)){
   if(typeof v==='boolean')G(k).checked=v;else G(k).value=v
 }
 d.customHead=cfg.customHead;
 d.keepOrientation=cfg!==d.defaults;
 d.scan=(d.scan||0)+1;d.info=cfg.info;
 const picker=G('device');picker.replaceChildren();picker.hidden=!cfg.device;
 G('deviceHelp').textContent='';G('deviceHelp').classList.remove('bad');
 if(cfg.device){
   picker.append(new Option(T('打印时选择|Choose at print time'),''),new Option(cfg.device,cfg.device));
   picker.value=cfg.device;paperInfo(d)
 }
}
function lock(yes){
 for(const id of ['ok','keep','save','printer'])if(G(id))G(id).disabled=yes
}
function keep(){
 const d=dialog;if(!d?.current||d.saving)return;
 try{
   const a=spec();
   if(Object.keys(a).some(k=>JSON.stringify(a[k])!==JSON.stringify(d.current[k])))return schedule(true,0)
 }catch(e){schedule(true,0);return}
 committed=remember(d);d.keepOrientation=true;
 if(d.setup){close();toast(T('本工程已保留页面设置。|Page setup retained for this project.'))}
 else msg(T('本工程已保留设置，关闭后可在预览中继续使用。|Settings kept for this project. Reopen the preview to reuse them.'))
}

const value=k=>G(k).value,checked=k=>G(k).checked;
function msg(s,err=false){if(!dialog)return;G('message').textContent=s;G('message').classList.toggle('bad',err)}
function close(){
 const d=dialog;if(!d||d.saving)return;
 clearTimeout(d.timer);d.observer?.disconnect();dialog=null;
 d.el.close();d.el.classList.remove('fp7','fp7setup');d.el.oncancel=null;d.el.removeAttribute('aria-label');d.el.replaceChildren();d.focus?.focus?.()
}
function validate(ok,message){if(!ok)throw Error(T(message))}
function drawable(kind){
 if(kind==='map')return page==='map'&&document.getElementById('network');
 if(kind==='chart')return page==='results'&&document.querySelector('.rs-chart svg');
 if(kind==='atlas'){const im=document.getElementById('axpreview');return page==='atlas'&&im&&!im.hidden&&/^data:image\/svg\+xml(?:;charset=utf-8)?,/i.test(im.src)?im:null}
 return null
}
const clean=v=>String(v??'').replace(/[\r\n\t]+/g,' ').trim();
function capture(kind){
 const target=drawable(kind);
 validate(target,'未找到当前图形，请在对应页面打开。|Open this graphic in its workspace first.');
 let copy;
 if(kind==='atlas'){
    const body=decodeURIComponent(target.src.slice(target.src.indexOf(',')+1));
    copy=new DOMParser().parseFromString(body,'image/svg+xml').documentElement;
    validate(copy.localName==='svg','出图预览不可用。|Atlas preview unavailable.')
 }else copy=target.cloneNode(true);
 copy.querySelectorAll('script,style,foreignObject,iframe,object,embed,use,animate,animateTransform,set,a,.rs-cross,#preview,[data-vertex],#f7marks').forEach(o=>o.remove());
 for(const el of [copy,...copy.querySelectorAll('*')])for(const attr of [...el.attributes]){
    const val=attr.value;
    if(/^on/i.test(attr.name)||attr.localName==='href'&&!/^data:image\/(?:png|jpg|jpeg|bmp);base64,[a-z0-9+/=]+$/i.test(val)||/url\(\s*['"]?(?!#)[^)]/i.test(val)&&!/url\(#[\w-]+\)/.test(val))el.removeAttributeNode(attr)
 }
 const map=kind==='map',vb=copy.viewBox.baseVal;
 const w=map?target.clientWidth:vb.width||+copy.getAttribute('width'),h=map?target.clientHeight:vb.height||+copy.getAttribute('height');
 validate(w>0&&h>0,'图形尺寸为空。|Graphic dimensions are empty.');
 if(!vb.width)copy.setAttribute('viewBox','0 0 '+w+' '+h);
 copy.setAttribute('width',w);copy.setAttribute('height',h);
 copy.removeAttribute('id');
 const lines=[];
 if(kind==='chart'){
   const head=document.querySelector('.rs-title');
   if(head)lines.push([clean(head.textContent)+'  ·  '+clean(head.nextElementSibling?.textContent),'#163d48']);
   for(const label of target.parentElement.previousElementSibling?.querySelectorAll('.rs-key')||[]){
      const clr=label.querySelector('.rs-dot')?.style.backgroundColor||'#176557';
      lines.push(['●  '+clean(label.textContent),clr])
   }
 }
 if(map){
    const key=document.getElementById('key');
    const stamp=document.getElementById('modelTime');
    const time=stamp&&!stamp.hidden&&!copy.querySelector('[data-f7legend="time"]')?clean(stamp.textContent):'';
    if(meta){
      const ready=cart.shown7;
      validate(ready&&ready.index===cart.index&&ready.kind===cart.kind&&ready.variable===cart.variable,'地图切换中，请稍后再试。|The map is updating. Try again when it settles.');
      const caption=key&&!key.hidden?clean(key.firstElementChild?.textContent):'';
      const text=[time,caption].filter(Boolean).join('   ·   ');
      if(text)lines.push([text,'#113b4a'])
    }
 }
 // Reserve a dedicated, unclipped strip for legends. Never append one too close to the map edge.
 const bands=[];
 if(map&&!document.getElementById('key')?.hidden){
   const spans=[...document.querySelectorAll('#key span')],ramp=document.querySelector('#key .f7-ramp');
   if(ramp){
      if(!meta)lines.push([clean(spans[0]?.textContent),'#123644']);
      const children=[...ramp.childNodes];
      for(const node of children)bands.push(node.nodeType===3?{text:node.textContent}:{color:node.style.backgroundColor})
   }else if(meta&&spans[1]){
      const range=spans[1];
      bands.push({text:clean(range.firstChild?.textContent)},...['#cff1e8','#97ddcd','#56c5bb','#209eaa','#187496','#164b72'].map(color=>({color})),{text:clean(range.lastChild?.textContent)})
   }
 }
 const top=lines.length?lines.length*20+12:0,below=bands.length?28:0,total=h+top+below;
 copy.setAttribute('y',top);
 const svg=new XMLSerializer().serializeToString(copy);
 let legend='',x=10;
 for(const band of bands){
   if(band.text){
     legend+='<text x="'+x+'" y="'+(top+h+18)+'" font-size="11" fill="#234751">'+E(band.text)+'</text>';x+=band.text.length*7+6
   }else if(band.color){legend+='<rect x="'+x+'" y="'+(top+h+7)+'" width="18" height="11" fill="'+E(band.color)+'"/>';x+=21}
 }
 const drawLines=lines.map(([s,color],i)=>{
    const long=s.length*10>w-20;
    return '<text x="10" y="'+(19+i*20)+'" font-size="13" fill="'+E(color)+'" '+(long?'textLength="'+(w-20)+'" lengthAdjust="spacingAndGlyphs"':'')+'>'+E(s)+'</text>'
 }).join('');
 return {w,h:total,vector:'<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+total+'" viewBox="0 0 '+w+' '+total+'" font-family="Segoe UI, Microsoft YaHei UI, sans-serif"><rect width="100%" height="100%" fill="#fff"/>'+svg+drawLines+
   (legend?'<g transform="scale('+Math.min(1,w/(x+4))+' 1)">'+legend+'</g>':'')+'</svg>'}
}
async function raster(kind){
 const {w,h,vector}=capture(kind);
 const scale=Math.min(4,5600/w,5600/h,Math.sqrt(12000000/(w*h)));
 validate(scale>0,'图形过大。|Graphic too large.');
 const canvas=document.createElement('canvas');
 const width=canvas.width=Math.floor(w*scale),height=canvas.height=Math.floor(h*scale);
 const im=new Image();
 im.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(vector.replace('width="'+w+'" height="'+h+'"','width="'+width+'" height="'+height+'"'));
 await im.decode();
 const ctx=canvas.getContext('2d');
 ctx.fillStyle='white';ctx.fillRect(0,0,width,height);ctx.drawImage(im,0,0,width,height);
 const png=canvas.toDataURL('image/png');canvas.width=canvas.height=1;
 validate(png.startsWith('data:image/png;base64,')&&png.length<48*1024*1024,'图像过大，尝试缩小窗口。|Graphic too large. Try a smaller window.');
 return {png,width,height}
}
function spec(){
 const d=dialog,k=value('kind');
 const numeric=id=>{validate(value(id)!==''&&G(id).validity.valid,'请检查尺寸、字号与边距。|Check sizes, margins and type size.');return +value(id)};
 const a={kind:k,paper:value('paper'),landscape:value('orient')==='landscape',margins:['left','top','right','bottom'].map(numeric),
 header:checked('hOn')?value('header'):'',footer:checked('fOn')?value('footer'):'',numbers:value('numbers'),
 headerAlign:value('headPos'),footerAlign:value('footPos'),frame:checked('frame')};
 if(ids.includes(k))a.scale=numeric('scale');
 else Object.assign(a,{size:numeric('size'),auto:checked('auto'),text:d.text[k]});
 return a
}
function layout(){
 const d=dialog;if(!d||!d.preview)return;
 const pg=d.preview,space=G('viewport');
 let zoom=d.zoom==='fit'?Math.min((space.clientWidth-50)/pg.width,(space.clientHeight-40)/pg.height):d.zoom==='width'?(space.clientWidth-48)/pg.width:d.zoom;
 zoom=Math.max(.08,zoom);
 const paper=G('paperView');paper.style.width=pg.width*zoom+'px';paper.style.height=pg.height*zoom+'px';G('zoom').textContent=Math.round(zoom*75)+'%';
 d.actual=zoom;
}
function paint(pg,png){
 const d=dialog;d.preview=pg;d.index=pg.page;
 const [x,y,w,h]=pg.zone;
 let body='<rect width="100%" height="100%" fill="white"/>';
 const lineY=at=>'<path d="M'+x+' '+at+'h'+w+'" fill="none" stroke="#a8bdc0" stroke-width=".55"/>';
 if(pg.head)body+=lineY(y-6);if(pg.foot)body+=lineY(y+h+6);
 if(pg.frame)body+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" stroke="#a8bdc0" fill="none" stroke-width=".55"/>';
 if(pg.image){
   const [ix,iy,iw,ih]=pg.image;
   body+='<image x="'+ix+'" y="'+iy+'" width="'+iw+'" height="'+ih+'" preserveAspectRatio="none" href="'+png+'"/>';
 }
 for(const [tx,ty,txt,pt,font,ink,wide]of pg.lines){
   body+='<text xml:space="preserve" x="'+tx+'" y="'+ty+'" font-family="'+(font==='mono'?'Consolas, Courier New, monospace':'Microsoft YaHei, SimHei, sans-serif')+'" font-size="'+pt+'" fill="'+ink+'" textLength="'+wide+'" lengthAdjust="spacingAndGlyphs">'+E(txt)+'</text>'
 }
 const step=72/2.54;
 body+='<g id="fp7guides"><defs><pattern id="fp7pattern" patternUnits="userSpaceOnUse" width="'+step+'" height="'+step+'"><path d="M0 '+step+'V0H'+step+'" stroke="#2c9d9c" opacity=".35" fill="none"/></pattern></defs><rect width="100%" height="100%" fill="url(#fp7pattern)"/><rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="none" stroke="#078c86" stroke-dasharray="4 3"/></g>';
 G('paperView').innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+pg.width+' '+pg.height+'">'+body+'</svg>';
 G('paperView').classList.toggle('guides',checked('grid'));
 G('page').max=pg.total;G('page').value=pg.page;G('total').textContent='/ '+pg.total;
 G('prev').disabled=pg.page<=1;G('next').disabled=pg.page>=pg.total;
 G('first').max=G('last').max=pg.total;
 if(!d.rangeDirty){G('first').value=1;G('last').value=pg.total}
 G('dimensions').textContent=+(pg.width*25.4/72).toFixed(1)+' × '+ +(pg.height*25.4/72).toFixed(1)+' mm'+(pg.image?'  ·  '+pg.dpi+' dpi':'  ·  '+(+pg.size.toFixed(2))+' pt');
 G('rangeBox').hidden=d.setup||pg.total===1;
 layout();
 if(pg.wrapped)msg(T('因行宽换行的行数 |Wrapped source lines ')+pg.wrapped+T('。若需保留列对齐，建议改为横向、A3 或更小字号。|. Try landscape, A3 or smaller text to preserve columns.'),true);
 else if(pg.image)msg(T('按比例置入当前画面。图形写为位图，页眉页脚为可选文字。|Fits the current graphic as an image. Header and footer text remain selectable.'));
 else msg(T('原文可能含文件路径和工程信息，对外分享前请检查。|Check file paths and project details before sharing.'));
}
async function preview(token){
 const d=dialog;if(!d||token!==d.serial)return;
 try{
   const a=spec(),k=a.kind;
   if(ids.includes(k)){
     d.image||=raster(k);
     const art=await d.image;
     if(dialog!==d||token!==d.serial)return;
     a.width=art.width;a.height=art.height;d.png=art.png
   }
   const pg=await api('print7',{op:'preview',page:d.index,...a});
   if(d!==dialog||d.serial!==token)return;
   d.current=a;paint(pg,d.png);lock(false);G('paperView').style.opacity=1
 }catch(e){if(dialog===d&&d.serial===token){msg(e.message,true);d.current=null;d.image=null;lock(true)}}
}
function schedule(reset=true,delay=150){
 const d=dialog;if(!d||d.saving)return;
 if(reset){d.index=1;d.rangeDirty=false}
 clearTimeout(d.timer);d.current=null;lock(true);G('paperView').style.opacity=.35;
 msg(T('正在排版…|Updating preview…'));const n=++d.serial;d.timer=setTimeout(()=>preview(n),delay)
}
function updateRange(){
 G('customRange').hidden=value('pages')!=='range'
}
function paperInfo(d){
 if(!d.info)return
 const supported=d.info.papers.includes(value('paper'))
 const msg7=G('deviceHelp')
 msg7.textContent=(supported?T('可用纸张|Paper sizes'):T('请更换纸张，可用|Change paper, supported'))+' · '+(d.info.papers.join(' / ')||T('无匹配纸张|No match'))+(d.info.duplex?T(' · 可双面| · Duplex available'):'')
 msg7.classList.toggle('bad',!supported)
}
async function devices(list){
 const d=dialog,seq=d.scan=(d.scan||0)+1
 const picker=G('device'),label=G('deviceHelp')
 const empty=T('打印时选择|Choose at print time')
 d.info=null;label.classList.remove('bad')
 label.textContent=T('正在读取设备…|Reading device…')
 try{
   if(list){
     const names=await api('print7',{op:'deviceList'})
     if(d!==dialog||seq!==d.scan)return
     const current=picker.value
     picker.replaceChildren(new Option(empty,''),...names.map(n=>new Option(n,n)))
     picker.value=names.includes(current)?current:''
     picker.hidden=false;picker.focus()
     if(!names.length){label.textContent=T('未发现设备，可以另存 PDF。|No devices. PDF export is available.');return}
   }
   if(!picker.value){label.textContent=T('仅对本次预览有效。打印前会再次确认。|This preview only. Confirm again before printing.');return}
   const info=await api('print7',{op:'deviceInfo',device:picker.value})
   if(d===dialog&&seq===d.scan){d.info=info;paperInfo(d)}
 }catch(e){if(d===dialog&&seq===d.scan){label.textContent=String(e.message||e);label.classList.add('bad')}}
}
async function save(device=false){
 const d=dialog;if(!d?.current||d.saving)return;
 const pg=d.preview,mode=pg.total===1?'all':value('pages');
 const first=mode==='all'?1:mode==='single'?pg.page:+value('first'),last=mode==='all'?pg.total:mode==='single'?pg.page:+value('last');
 if(!Number.isInteger(first)||!Number.isInteger(last)||first<1||last>pg.total||first>last){msg(T('请输入有效页码范围。|Check the page range.'),true);return}
 d.saving=true;d.el.inert=true;msg(device?T('请确认系统打印对话框，可在进度窗口取消。|Check the printer dialog. Cancel in the progress window.'):T('正在准备 PDF，请另选新文件名…|Preparing PDF. Choose a new filename…'));
 try{
   const result=await api('print7',{...d.current,device:device?value('device'):'',op:device?'printer':'save',first,last,png:pg.image?d.png:null});
   if(device)return msg(result?(T('已提交打印队列 · |Sent to print queue · ')+result.count):T('未完成打印。|Print not completed.'))
   msg(result?(T('已导出 |Saved ')+result.file+'   ·   '+result.count+T(' 页| page(s)')):T('已取消导出。|Export cancelled.'))
 }catch(e){msg(e.message,true)}finally{d.el.inert=false;d.saving=false}
}
function changeSource(){
 const d=dialog,k=value('kind'),art=ids.includes(k);
 clearTimeout(d.timer);d.image=null;d.png=null;d.current=null;
 G('graphic').hidden=!art;G('text').hidden=art;
 if(!d.keepOrientation)G('orient').value=art?'landscape':'portrait';
 G('pages').value='all';updateRange();
 if(!d.customHead)G('header').value=window.Flow7Editor?.header?.()?.slice(0,128)||[T(panels[k]),clean(name).split(/[\\/]/).at(-1)].filter(Boolean).join('   /   ').slice(0,80);
 schedule(true,0)
}
function open(kind,setup=false){
 if(dialog||!model||running||document.querySelector('dialog[open]'))return false;
 if(document.getElementById('applyProps')?.classList.contains('pending'))document.getElementById('applyProps').click();
 if(page==='map')cart.access7?.().pause();
 const sources=ids.filter(drawable);
 if(runData?.report?.trim())sources.push('rpt');if(source?.trim())sources.push('inp');
 if(!sources.length){toast(T('没有可预览的内容。|Nothing to preview.'),true);return false}
 const el=document.getElementById('dialog');
 const d=dialog={setup,el,focus:document.activeElement,index:1,zoom:'fit',serial:0,text:{rpt:runData?.report,inp:source}};
 el.classList.add('fp7');el.classList.toggle('fp7setup',setup);
 const headingText=T(setup?'页面设置|Page setup':'打印预览|Print preview');el.setAttribute('aria-label',headingText);
 const heading=(which,word,alignKey,selected,defaultValue)=>line(check(which+'On',word,true),pick(alignKey,align,selected))+
   '<input type="text" id="fp7'+(which==='h'?'header':'footer')+'" aria-label="'+E(T(word))+'" maxlength="128" value="'+E(defaultValue)+'">';
 try{
   el.innerHTML='<header>'+icon('file-text')+'<strong>'+headingText+'</strong><small id="fp7dimensions"></small><span></span>'+btn7('fit','整页|Full page')+btn7('width','页宽|Page width')+btn7('minus','−')+'<b id="fp7zoom"></b>'+btn7('plus','+')+check('grid','10 mm 网格|10 mm grid',false)+'</header>'+
    '<div class="fp7body"><aside id="fp7controls">'+
    '<div class="fp7keepNote">'+T(setup?'确认后本工程沿用这些设置。取消或 Esc 放弃本次修改。|Confirm to use these settings in this project. Cancel or Esc discards this draft.':'保留设置后，本工程下次预览与打印时沿用。|Keep settings to reuse this layout in the current project.')+'</div>'+group('页面设置|Page setup',
      fld('内容|Content',pick('kind',sources.map(k=>[k,kinds[k]]),sources.includes(kind)?kind:sources[0]))+
      line(fld('纸张|Paper',pick('paper',['A4','A3','Letter','Legal'].map(k=>[k,k]),'A4')),fld('方向|Orientation',pick('orient',[['portrait','纵向|Portrait'],['landscape','横向|Landscape']],'portrait')))+
      '<div class="fprow">'+btn7('devices','选择打印机…|Select printer…')+'<select id="fp7device" hidden aria-label="'+T('本次打印机|Printer for this preview')+'"></select></div><small id="fp7deviceHelp" role="status"></small>'+
      '<div id="fp7graphic">'+fld('图形占比 %|Graphic fit %',numbox('scale',100,20,100))+'</div>'+
      '<div id="fp7text">'+fld('文字字号 pt|Text size pt',numbox('size',9,6,16,.5))+check('auto','按最长行缩小，最低 6 pt|Fit longest line down to 6 pt',true)+'</div>'+
      check('frame','内容外框|Frame content',false))+
    group('页边距 · mm|Margins · mm',
      line(fld('上|Top',numbox('top',13,0,120,.5)),fld('下|Bottom',numbox('bottom',13,0,120,.5)))+
      line(fld('左|Left',numbox('left',12,0,120,.5)),fld('右|Right',numbox('right',12,0,120,.5))))+
    group('页眉与页脚|Headers & footers',heading('h','页眉|Header','headPos','l','')+heading('f','页脚|Footer','footPos','l','Flowline   /   SWMM')+fld('页码|Page numbers',pick('numbers',numberPositions,'br')))+
    '<div id="fp7rangeBox" hidden>'+group('输出页码|Export pages',pick('pages',[['all','全部|All pages'],['single','当前页|Current page'],['range','指定范围|Page range']],'all')+'<div id="fp7customRange" hidden>'+line(fld('从|From',numbox('first',1,1,1000)),fld('到|To',numbox('last',1,1,1000)))+'</div>')+'</div>'+
    '</aside><main class="fp7main"><div id="fp7viewport"><div id="fp7paperView"></div></div><nav>'+btn7('prev','上一页|Previous')+numbox('page',1,1,1000)+'<span id="fp7total"></span>'+btn7('next','下一页|Next')+'</nav></main></div>'+
    '<footer><span id="fp7message" role="status"></span>'+(setup?
      btn7('reset','恢复默认|Defaults')+btn7('close','取消|Cancel')+btn7('ok','确定|OK','act'):
      btn7('keep','保留设置|Keep settings')+btn7('close','关闭|Close')+btn7('printer','系统打印…|Print…')+btn7('save','另存 PDF|Save PDF','act'))+'</footer>';
   el.oncancel=e=>{e.preventDefault();close()};
   G('page').setAttribute('aria-label',T('当前页|Current page'));
   G('controls').oninput=e=>{
      const id=e.target.id;
      if(id==='fp7device')return
      if(id==='fp7paper')paperInfo(d)
      if(id==='fp7orient')d.keepOrientation=true
      if(id==='fp7kind'){changeSource();return}
      if(id==='fp7pages'){updateRange();return}
      if(['fp7first','fp7last'].includes(id)){d.rangeDirty=true;return}
      if(id==='fp7header')d.customHead=true;
      schedule()
   };
   for(const k of ['fit','width','plus','minus'])G(k).onclick=()=>{d.zoom=['fit','width'].includes(k)?k:Math.max(.16,Math.min(5,(d.actual||1)*(k==='plus'?1.25:.8)));layout()};
   G('grid').oninput=()=>G('paperView').classList.toggle('guides',checked('grid'));
   function go(n){
      if(!d.preview)return;
      d.index=Math.max(1,Math.min(d.preview.total,Math.round(n||1)));G('viewport').scrollTop=0;schedule(false,0)
   }
   G('prev').onclick=()=>go(d.index-1);G('next').onclick=()=>go(d.index+1);G('page').onchange=()=>go(+value('page'));
   G('devices').onclick=()=>devices(true);G('device').onchange=()=>devices(false);
   G('close').onclick=close;
   if(setup){
     G('ok').onclick=keep;
     G('reset').onclick=()=>{restore(d,d.defaults);changeSource()}
   }else{
     G('keep').onclick=keep;
     G('save').onclick=()=>save(false);G('printer').onclick=()=>save(true)
   }
   d.defaults=remember(d);restore(d,committed);
   el.showModal();d.observer=new ResizeObserver(layout);d.observer.observe(G('viewport'));changeSource();return true
 }catch(e){close();toast(e.message,true);return false}
}
window.Flow7Print={open,setup:kind=>open(kind,true),reset:()=>{committed=null},capture,raster,drawable}
})();
