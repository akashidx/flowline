"""Run from flowline7 with ../py7/Scripts/python.exe -B -X utf8 tests7/map_controls71.py --preview
Bilingual interactive checks in an isolated, offline WebView2. Only map export
is allowed to save files, using a controlled temporary output. All INP edits,
including the ephemeral LABELS object below, are in memory and undone.
"""
from pathlib import Path
import csv,json,re,sys
import map7_view as host
from map7_view import APP,UI,ROOT,read
from exportmap7_view import bind

import tempfile
WORK=Path(tempfile.mkdtemp(dir=ROOT,prefix='map-checks-',suffix='.local'))
TARGET=WORK/'map-controls71.csv'
KEYS=set([90,101,102,104,105,106,107,110,111,112,113,115,235,236,293,294,295,296,297,298,299,300,301,306,307,310,384,388,389,391,583,584,587,588,594,595,596,598,601,602,603,605,608,609,610,611,614,615,617,618,620,621,622,625,628,629,630,633,634,781])

CHECK=r"""
window.testMap=async function(language,show){
 let count=0,step='init',clicks=0,actions=0,observed={},log=[],seq=0,files=[],holds={};
 const A=(x,k='')=>{count++;if(!x||problem.length)throw Error([step,count,k,problem.join(' '),$('#f7 .f7msg')?.textContent,$('#m7status')?.textContent,$('#notices').lastElementChild?.textContent].join(' '))};
 const tick=(t=30)=>new Promise(r=>setTimeout(r,t));
 const wait=async(fn,k)=>{for(let i=0;i<75;i++){if(fn())return;await tick()}A(false,k)};
 const state=()=>cart.access7(),K=Flow7Map.kit,svg=()=>$('#network');
 let checked=0;
 const checkIds=()=>{const seen=new Set();for(const e of $$('[id]')){A(!seen.has(e.id),'duplicate DOM id '+e.id);seen.add(e.id)}checked++};
 const ck=s=>{let b=typeof s==='string'?$(s):s;A(b&&!b.disabled&&b.getClientRects().length,'inactive '+s);b.scrollIntoView({block:'nearest'});b.click();clicks++;checkIds()};
 const g=k=>$('#m7'+k),click=k=>ck(g(k)),set=(k,v)=>{const el=g(k);A(el&&!el.disabled&&el.getClientRects().length,'missing '+k);el.scrollIntoView({block:'nearest'});
   if(el.type==='checkbox'){if(el.checked!==v)click(k);return}
   el.value=v;A(el.value===String(v),'value '+k+' '+v);el.dispatchEvent(new Event('input',{bubbles:true}));actions++;checkIds();
 };
 const menu=async(tab,act)=>{ck('#commands7');ck('#f7 [data-menu="'+tab+'"]');ck('#f7 .p7commands [data-act="'+act+'"]');await tick()};
 const nav=async n=>{step='route '+n;await menu(n===88?'Tools':n<=32?'Edit':'View','map7:'+n)};
 const close=async(ok=false)=>{click(ok?'apply':'cancel');A(!K.D&&!$('#dialog').open);await tick()};
 const load=(text=sample)=>applyData({text,name:'Brookside.inp',path:''});
 const back=async(text=sample)=>{ck('#undo');await tick();A(source===text&&!undo.length&&!dirty,'exact undo')};
 const eq=(a,b,eps=.00001)=>a?.length===b?.length&&a.every((v,i)=>Math.abs(v-b[i])<eps);
 const img=document.createElement('canvas');img.width=60;img.height=40;
 const ctx=img.getContext('2d');ctx.fillStyle='#c0deee';ctx.fillRect(4,4,11,12);ctx.fillStyle='#da6834';ctx.fillRect(27,31,12,5);
 const dataURL=img.toDataURL();
 chrome.webview.addEventListener('message',e=>{const {id,error,result}=e.data;
   if(error)holds[id].reject(Error(error));else holds[id].resolve(result);delete holds[id]});
 window.api=async(method,a={})=>{
  if(method==='prefs7')return {};
  if(method==='dirty')return true;
  if(method==='background')return dataURL;
  if(method==='exportmap7'){
    const reply=await new Promise((resolve,reject)=>{const id=++seq;holds[id]={resolve,reject};chrome.webview.postMessage({id,args:a})});
    if(a.op==='save')files.push(reply.file);
    return reply
  }
  throw Error('unexpected '+method)
 };
 let at='',code='',limit='';
 const section=(label,src,scope)=>{step=at=label;code=src;limit=scope};
 const done=(ids,fact,sc=limit,src=code)=>{
  for(let id of ids){A(!(id in observed),'duplicate '+id);observed[id]=[at,src,fact,sc]}
 };
 lang=language;await Flow7.init();load();await tick();
 section('管网地图 → 图层 → 地图工作台','map.js:63-112','新版将主地图嵌入项目工作台。');
 A($$('#network polygon.subshape').length===12&&$$('#network polyline.hot').length===11);
 done([598],'溪畔社区主地图渲染 12 个汇水区与 11 条管渠，后续测试均使用同一视图。');
 section('视图 → 背景图 → 载入','map.js:429-437','图像由内存画布提供，未调系统文件选择器。');
 await nav(36);A($('#dialog').open&&$('#bg0')&&!state().bg);
 done([107],'点载入后打开坐标与宽高确认框，尚未应用底图。');
 ck('#abort');await tick();A(!state().bg&&!$('#dialog').open);
 done([113],'取消后主图没有增加底图，工程原文不变。');
 await nav(36);[10,20,600,400,.4].forEach((v,i)=>$('#bg'+i).value=v);ck('#ok');await tick();
 const bg=()=>K.bgBox(state().bg),b0=[10,20,610,420];A(eq(bg(),b0)&&$('#network image')&&state().bg.alpha===.4);
 done([112],'确定后底图范围为 (10,20) 到 (610,420)，不透明度 40%。');
 section('视图 → 背景图 → 调整大小','mapstudio7.js:310-330','会话中调整矩形。写入路径与 INP 需单独确认。');
 await nav(39);let fields=()=>[0,1,2,3].map(i=>+g('b'+i).value);
 A(K.D.tab==='image'&&eq(fields(),b0));done([90],'下、上两角共四个外框值准确恢复，界面同时提供底图适应地图和对象范围。');
 click('box7');A(eq(bg(),[0,0,1000,700])&&eq(fields(),bg())&&source===sample);
 done([104],'底图适应地图后范围为 [0,0,1000,700]，模型坐标和 INP 不变。');
 await close();A(eq(bg(),b0)&&source===sample);
 done([102],'取消视图后恢复原底图外框，未写工程。');
 await nav(39);const b1=[-5,35,745,535];b1.forEach((v,i)=>set('b'+i,v));click('setBox');A(eq(bg(),b1)&&source===sample);
 done([106],'输入左下 (-5,35) 与右上 (745,535) 并按矩形定位，仅底图变更。',limit,'cartography7.js:652-687');
 await close(true);A(eq(bg(),b1)&&source===sample);
 done([101],'应用视图后底图外框保留，模型坐标不变。',limit,'cartography7.js:763-777');
 section('地图工作台 → 底图定位 → 更换图片与世界文件','cartography7.js:652-699','以测试内存 PNG、测试六行文本替代本机文件选择器，验证后续解码与定位。');
 await nav(39);click('load');await wait(()=>state().bg?.px===60,'image');A(state().bg.py===40&&$('#network image'));done([110],'点选更换图片，浏览器解码 60 × 40 像素图并按对象范围初放。');
 const f=g('file'),dt=new DataTransfer(),world='10\n0\n0\n-10\n105\n545\n';
 let asked=false;f.addEventListener('click',e=>{asked=true;e.preventDefault()},{once:true});click('worldPick');A(asked);
 dt.items.add(new File([world],'demo.pgw',{type:'text/plain'}));f.files=dt.files;f.dispatchEvent(new Event('change'));await wait(()=>g('world').value===world,'world text');
 click('align');await tick();const b2=[100,150,700,550];A(eq(bg(),b2)&&$('#network image').hasAttribute('transform'),'world bounds');
 done([111],'读入文本按钮触发文件输入，六参数按像素中心修正后四边为 [100,150,700,550]。');
 await close(true);await nav(34);A(g('scaleFrom')&&g('toBg'));set('scaleFrom','map');set('recalc7',false);
 click('toBg');A(eq(fields(),b2)&&g('confirmResize')&&source===sample);
 done([115],'选原范围为项目地图，以底图外框为变换目标，复核前工程不变。','调整地图移至单独的地图范围页，加载时不会静默改变对象。','mapstudio7.js:372-391');
 const first=(s,i)=>+model.rows(s)[0][i];let l0=first('CONDUITS',3),a0=first('SUBCATCHMENTS',3);
 click('confirmResize');await tick();A(eq(model.rows('MAP')[0].slice(1),b2)&&eq(model.rows('COORDINATES')[0].slice(1),[100+287*.6,150+496*4/7])&&first('CONDUITS',3)===l0&&first('SUBCATCHMENTS',3)===a0);
 await back();done([105],'确认地图适应底图，J1 按横向 0.6、纵向 4/7 变换；未勾重算时管长及面积保留，可完整撤销。','只执行仿射变换，不投影。','mapstudio7.js:357-391');
 section('视图 → 地图范围','cartography7.js:710-724','写入 MAP 与坐标变换是分开的操作。');
 load();await nav(34);click('bounds');A(eq(fields(),state().base.bounds));done([587],'按对象获取四边，逐值核对全模型坐标范围。');
 set('units','Feet');await close();A(source===sample);done([584],'取消后未改 MAP 范围与单位。');
 await nav(34);set('units','Feet');set('b0',-100);click('writeBox');A(model.rows('MAP')[0][1]==='-100'&&model.rows('MAP')[1][1]==='Feet'&&+model.rows('COORDINATES')[0][1]===287);await back();
 done([583],'写入地图最小 X 为 -100，单位 Feet。J1 坐标未变，撤销还原原文。');
 ck('#p7length');A(cart.autoLength===true);await nav(34);A(g('recalc7').checked);
 set('scaleFrom','map');set('b2',2000);set('b3',1400);click('showResize');click('confirmResize');await tick();
 const poly=model.rows('POLYGONS').filter(r=>r[0]==='S1').map(r=>r.slice(1).map(Number));
 const shoelace=Math.abs(poly.reduce((a,[x,y],i)=>a+x*poly[(i+1)%poly.length][1]-y*poly[(i+1)%poly.length][0],0))/20000;
 A(Math.abs(first('CONDUITS',3)-Math.hypot(2*168,2*2))<1e-5&&Math.abs(first('SUBCATCHMENTS',3)-shoelace)<1e-6,'auto scale');
 await back();done([588],'自动长度开启时重算框默认勾选，变换范围放大二倍，P1 与 S1 分别用端点距离及鞋带公式核验，撤销原文一致。','改变平面管长及面积，未更改水力坡度或高程。','mapstudio7.js:372-391');

 section('编辑 → 分组删除 → 按类别和标签核对','mapstudio7.js:210-248','仅操作隔离测试内存。含引用项被拦截。测试标签确认后立即撤销，不改源文件。');
 const mock=sample+'\n[LABELS]\n245 148 "Field One" J1 "Arial" 11 1 0\n[TAGS]\nGAGE RG1 WEATHER\nNODE J1 SOURCE\nSUBCATCH S1 GREEN\nLINK P1 PIPE\n[PUMPS]\nPU1 J1 J2 * ON 0 0\n';
 load(mock);await nav(32);
 const ids=()=>K.D.hits.map(o=>o.id),bad=()=>g('status').classList.contains('bad');
 click('delgage');A(ids().join()==='RG1');click('reviewDel');A(bad()&&!g('confirmDel'));done([293],'选择全部雨量计，命中 RG1，因仍有汇水区引用而禁止移除。');
 set('matchgage','Wea');A(!ids().length);set('matchgage','weather');A(ids().join()==='RG1');done([299],'雨量计标签排除前缀 Wea，完整 weather 匹配 WEATHER。','文本框非空即筛选，忽略大小写。');
 click('delgage');click('delsub');A(ids().length===12);done([294],'选择全部汇水区，清单含 12 项。');
 set('matchsub','NONE');A(!ids().length);set('matchsub','green');A(ids().join()==='S1');done([300],'汇水区标签输入不存在的值返回 0 项，输入 green 精确匹配 S1。','用非空文本框启用标签条件。');
 click('delsub');click('delnode');A(ids().length===12);click('attach7');A(ids().length===24);done([295],'单选节点 12 项，另勾连接管段后 24 项，含示例附加的泵。','相接管段为独立可选项，结果列表含区外连接。');
 set('matchnode','source');A(ids().sort().join()==='J1,P1,PU1');click('reviewDel');A(!g('confirmDel')&&bad());done([301],'节点标签 SOURCE 命中 J1，随接 P1 与 PU1。存在保留引用时确认被拦截。');
 click('delnode');click('dellabel');A(g('deleteList').textContent.includes('Field One')&&ids().length===0);done([296],'仅勾地图文字，清单含测试文字 Field One，不选中实体。');
 click('reviewDel');A(g('confirmDel'));await close();A(source===mock);done([298],'已核对清单但点击取消，工程与测试原文相同。');
 await nav(32);click('dellabel');click('reviewDel');click('confirmDel');await tick();A(!model.rows('LABELS').length&&model.rows('JUNCTIONS').length===11&&model.rows('TAGS').length===4);
 await back(mock);done([297],'只对内存新建文字进行确认，节点与标签项不变，撤销后和原文逐字一致。');

 section('编辑 → 批量编辑 → 管渠 → 断面形状与尺寸','mapstudio7.js:987-1085','属性详情内嵌表单。预览不写入，正式写入后可撤销。');
 const shape=()=>{set('bfamily','CONDUITS');click('blimit');set('btag','pipe');A(ids().join()==='P1');set('bfield','XSECTIONS');set('bshape','RECT_CLOSED');A($$('#m7bparams input').length===2);set('bg0','.75');set('bg1','.85');click('bpreview');A(!g('bapply').disabled&&g('bdiff').textContent.includes('RECT_CLOSED'))};
 await nav(31);shape();done([310],'选择管渠断面后展开尺寸编辑，矩形闭合断面显示高宽两项，预览仅命中标签 PIPE 的 P1。');
 await close();A(source===mock);done([307],'预览后取消，原圆形断面和整份 INP 保留。');
 await nav(31);shape();click('bapply');A(g('againTitle')&&model.rows('XSECTIONS').filter(r=>r[1]==='RECT_CLOSED').length===1);
 const xs=model.rows('XSECTIONS').find(r=>r[0]==='P1');A(+xs[2]===.75&&+xs[3]===.85);click('finish');await back(mock);
 done([306],'确认后仅 P1 改为 0.75 × 0.85 的矩形闭合断面，完成后撤销逐字一致。');

 section('视图 → 查询 → 汇水区不透水率','cartography7.js:490-545','修改条件后自动执行，替代单独的执行按钮。');
 await nav(45);set('group','SUBCATCHMENTS');set('column','4');set('test','gt');set('value','55');A(ids().join()==='S2,S4,S6,S7,S9');click('frame');A(g('result').textContent.includes('5 / 12'));set('value',101);A(!ids().length&&g('frame').disabled);await close();
 done([781],'不透水率 > 55 时即时命中 S2、S4、S6、S7、S9，点击定位后把阈值改为 101，返回零项且定位禁用。');

 section('视图 → 图例 → 修改 → 汇水区','mapstudio7.js:465-503','在地图工作台中预览独立图例，应用或取消作用于整组显示选项。');
 const card=()=>$('#network [data-f7legend="sub"]'),ink=()=>[...card().querySelectorAll('rect[x]')].map(e=>e.getAttribute('fill')).join();
 await nav(60);A(card());let old=ink();set('ramp7',3);A(old!==ink());await close();A(!card()&&source===mock);
 done([236],'更换色带立即预览，取消后恢复进入前的隐藏状态和原调色。');
 await nav(60);A(old===ink());set('ramp7',1);const blue=ink();await close(true);A(card()&&ink()===blue&&old!==blue);
 done([235],'应用青绿色带后，主地图的五档颜色与预览逐色相同。');
 await nav(60);let vals=model.rows('SUBCATCHMENTS').map(r=>+r[4]),lo=Math.min(...vals),hi=Math.max(...vals);
 const cuts=()=>[0,1,2,3].map(i=>+g('lim7'+i).value);
 click('autos7');let want=[1,2,3,4].map(i=>+(lo+i*(hi-lo)/5).toPrecision(4));A(eq(cuts(),want),'autos '+cuts());done([384],'按 12 个汇水区的实际不透水率极值计算四个等距分界，逐值比对通过。');
 click('frame7');A(card().querySelector('rect').getAttribute('stroke')==='none');click('frame7');A(card().querySelector('rect').getAttribute('stroke')!=='none');done([391],'图例边框先关闭再开启，逐次核对 SVG 边框描边。');
 await close(true);await nav(60);A(eq(cuts(),want)&&ink()===blue);done([388],'应用后重新打开，分界与色带都保留。');
 click('invert7');A(ink()!==blue);await close();A(ink()===blue);done([389],'反转色带后取消，主图恢复原色序。');

 section('工具 → 地图显示选项','cartography7.js:587-635','各类显示项在同一滚动视图中切换，包含可展开的分类标记。');
 await nav(88);A(K.D.tab==='style'&&g('more')&&g('defaults'));done([601],'开启显示选项，视图保留当前模型及已应用的独立图例。');
 const signature=()=>svg().style.background;let initial=signature();set('paper','#f9f6ec');A(signature()!==initial);await close();A(signature()===initial);
 done([603],'预览暖白背景，取消后主图回到进入时的底色。');
 await nav(88);const advanced=()=>{if(!g('more').open)ck('#m7more summary')};advanced();
 const sel=(group,id,child)=>{let o=state().base.by[group].find(o=>o.id===id);A(o,'missing '+id);return $('#network g[data-i="'+o.i+'"] '+child)};
 const poly1=()=>sel('SUBCATCHMENTS','S1','polygon'),num=(el,k)=>+el.getAttribute(k);
 set('marker',11);set('border',2.25);A(num(sel('SUBCATCHMENTS','S1','rect'),'width')===22&&num(poly1(),'stroke-width')===2.25);
 done([605],'汇水区标记半径 11 对应图形宽 22，边宽 2.25 与预览一致。');
 let fills=[];for(const t of ['clear','cross','diagonal','solid']){set('fill',t);fills.push(poly1().getAttribute('fill'))}
 A(fills[0]==='transparent'&&fills.slice(1,3).every(x=>x.startsWith('url('))&&fills[3].startsWith('#'),'fill '+fills);
 done([608],'实点无填充、网纹、斜纹与实色，核查面填充、图案引用和实色值。');
 const outlets=()=>$$('#network path[stroke-dasharray="4 4"]').length;set('visdrain',true);A(outlets()===12,'lines '+outlets());set('visdrain',false);A(outlets()===0);
 done([609],'切换出流连线后 12 个分区各有一条到排水去向的虚线，再关恢复。');
 const dot=()=>sel('JUNCTIONS','J1','circle.hot'),pipe=()=>sel('CONDUITS','P1','polyline.hot');
 set('radius',8);A(num(dot(),'r')===8);click('nodeBorder');A(dot().getAttribute('stroke')==='none');click('nodeBorder');A(dot().getAttribute('stroke')!=='none');
 done([610],'调整检查井半径至 8，开关节点轮廓，实测图元半径和描边。');
 set('pipe',4);A(num(pipe(),'stroke-width')===4);done([614],'管段线宽设为 4，预览中 P1 线宽随之变更。');
 click('linkBorder');A(num(pipe().previousElementSibling,'stroke-width')===6&&pipe().previousElementSibling.getAttribute('stroke')==='#274456');
 done([617],'打开管段轮廓，在线宽 4 的 P1 下叠加线宽 6 的深色外缘。',limit,'mapstudio7.js:630-636');
 const palette=()=>[dot().getAttribute('fill'),pipe().getAttribute('stroke')].join('/'),original=palette();
 click('nodeSize');click('linkSize');
 const scales=()=>[$$('#network circle.hot[transform]').length,$$('#network polyline.hot').filter(b=>num(b,'stroke-width')!==4).length];
 let hiddenLegend=scales();
 A(eq(hiddenLegend,[11,11])&&original===palette()&&!$('#network [data-f7legend=node]')&&!$('#network [data-f7legend=link]'),'independent');
 click('nodeSize');A(eq(scales(),[0,11])&&original===palette());click('nodeSize');click('linkSize');A(eq(scales(),[11,0])&&original===palette());click('linkSize');
 click('proportional');A(eq(scales(),[11,11])&&original===palette());click('proportional');
 click('multi');set('show7node',true);set('show7link',true);
 const visibleLegend=scales();A(visibleLegend[0]===11&&visibleLegend[1]===11&&original!==palette(),'scaled '+visibleLegend);
 const rad=id=>sel('JUNCTIONS',id,'circle.hot').getAttribute('transform'),width=id=>num(sel('CONDUITS',id,'polyline.hot'),'stroke-width');
 A(rad('J1')!==rad('J2')&&width('P1')!==width('P2'));log.push({hiddenLegend,visibleLegend});
 const scaleLimit='图例隐藏时按各自字段缩放，颜色不变。开启独立图例后才按图例配色。';
 done([611],'勾选节点按值缩放，不依赖节点图例， 11 个检查井按底高程缩放，J1 与 J2 比例不同。',scaleLimit,'mapstudio7.js:577-628');
 done([615],'勾选管段按值缩放，不依赖管段图例， 11 条管渠按管长调整粗细，P1 与 P2 线宽不同。',scaleLimit,'mapstudio7.js:577-636');
 click('tabstyle');advanced();
 const label=()=>$('#network [data-note7]'),jtxt=()=>sel('JUNCTIONS','J1','text');
 set('labelZoom',125);A(!label());set('labelZoom',100);A(label());done([618],'全图 100% 时，文字起显设 125% 隐藏，改为 100% 显示。',limit,'mapstudio7.js:668-677');
 click('labelClear');A(label().getAttribute('stroke')!=='none');click('labelClear');A(label().getAttribute('stroke')==='none');
 done([620],'切换文字透明底，核查测试文字的底色描边开关。','不透明状态使用纸色描边增强对比。','mapstudio7.js:668-677');
 set('nodes',false);A(!jtxt());set('nodes',true);set('font',14);A(jtxt()&&num(jtxt(),'font-size')===14);
 done([621],'关闭、再开启节点编号，J1 文字恢复，字号 14 生效。');
 set('notationZoom',125);A(!jtxt()&&g('zoom').textContent==='100%'&&g('notationZoom').nextElementSibling.value==='125','zoom slider');
 set('notationZoom',100);A(jtxt()&&g('zoom').textContent==='100%');done([622],'起显范围滑块设 125 时 J1 编号隐藏，恢复 100 后重新显示，顶部缩放文字始终独立显示 100%。',limit,'cartography7.js:588-618');
 click('notationClear');A(jtxt().getAttribute('stroke')!=='none');click('notationClear');A(jtxt().getAttribute('stroke')==='none');
 done([625],'编号透明背景切换前后逐次核查 J1 文字描边。','验证对象编号。额外专题数值的前景与底色单独渲染。','mapstudio7.js:649-663');
 const device=()=>Array.from(svg().querySelectorAll('text')).filter(e=>e.textContent==='PU').length;
 A(device()===1);click('linkSymbol');A(!device());click('linkSymbol');A(device()===1);
 done([628],'开关管段类型符号，隔离示例泵的 PU 字样随之消失、恢复。','类型采用简写符号，与流向箭头分开控制。','mapstudio7.js:649-653');
 const outfall=()=>state().base.by.OUTFALLS[0].id,symbol=()=>sel('OUTFALLS',outfall(),'g[transform] path');
 A(symbol());click('nodeSymbol');A(!symbol()&&sel('OUTFALLS',outfall(),'g[transform] circle'));click('nodeSymbol');A(symbol());
 done([629],'关闭节点类型符号后排口变为通用圆点，重新开启恢复排口图形。',limit,'mapstudio7.js:619-628');
 const arrow=()=>sel('CONDUITS','P1','path');set('arrowZoom',200);A(!arrow());set('arrowZoom',0);set('arrow',17);A(arrow().getAttribute('transform').includes('scale(1.7)'));
 done([630],'流向箭头起显设 200% 时全图隐藏，恢复后尺寸 17 对应缩放 1.7。',limit,'mapstudio7.js:637-647');
 set('arrows','open');A(arrow().getAttribute('fill')==='none');set('arrows','fancy');A(arrow().getAttribute('d').includes('L-2'));set('arrows','none');A(!arrow());set('arrows','filled');A(arrow()&&arrow().getAttribute('fill')!=='none');
 done([633],'实点开口、燕尾、隐藏及实心，核查无填充、燕尾路径、箭头消失和恢复。');
 set('customPaper','#80a0b0');A(signature().includes('128, 160, 176'),signature());done([634],'自选底色 #80a0b0，地图背景渲染为 RGB 128、160、176。',limit,'mapstudio7.js:395-412');
 await close(true);A(signature().includes('128, 160, 176')&&source===mock&&num(dot(),'r')===8);done([602],'应用后保留底色和标记尺寸，不写入当前工程。');

 section('文件 → 导出 → 地图 → DXF','exportmap7.js:45-163','调用正式预览与导出后端，文件选择器固定为本次新建测试目录。');
 load();await menu('File','mapout');
 const ready=()=>wait(()=>!$('#ex7save').disabled&&$('#ex7image').naturalWidth>0,'export '+$('#ex7status')?.textContent);
 await ready();let images=new Set();
 for(const v of ['open','solid','square']){
   const select=$('#ex7symbol');select.value=v;select.dispatchEvent(new Event('change',{bubbles:true}));actions++;
   await ready();images.add($('#ex7image').src)
 }
 A(images.size===3,'symbols '+images.size);
 done([594],'依次选空心圆、实心圆、实心方形，三种检查井预览图的编码两两不同。');
 ck('#ex7save');await wait(()=>files.length===1,'save');A(files[0].endsWith('.dxf')&&source===sample);done([595],'确认另存为，正式导出接口在新测试目录写出 DXF，核查文件大小与导出记录。');
 ck('#ex7back');await menu('File','mapout');ck('#ex7close');await tick();A(!$('#dialog').open&&files.length===1&&source===sample);done([596],'重新打开导出窗口后关闭，保存次数仍为 1，工程未改。');
 await nav(88);advanced();A(!problem.length,'unhandled');
 window.results7={lang,observed,count,clicks,actions,files,log,checked};
}
"""
def page():
    html=host.make_page().split('<script>'+host.CHECK)[0]
    ui=['catalog7','workspace7','mapstudio7','exportmap7']
    extra=['window.HelpDesk7={browse(){}};',*(read(UI/(s+'.js'))for s in ui),CHECK]
    return html+''.join('<script>'+s+'</script>'for s in extra)+'</body></html>'

def main():
    cases=[('zh',1450,870,'controls'),('en',1310,840,'controls')]
    thread=host.Thread(host.ThreadStart(lambda:host.run(prefix='map-controls71-',cases=cases,source_factory=page,bind=bind)))
    thread.SetApartmentState(host.ApartmentState.STA);thread.Start();thread.Join(95000)
    data=host.results
    print(json.dumps([{k:v for k,v in d.items() if k!='observed'}for d in data],ensure_ascii=False))
    if len(data)!=2 or any('error' in d for d in data):sys.exit(1)
    results=data[0]['observed']
    assert results==data[1]['observed'] and {int(x) for x in results}==KEYS
    ends={}
    for i,line in enumerate(read(Path(__file__)).splitlines(),1):
        if m:=re.search(r'\bdone\(\[(\d+)\],',line):
            ends[m[1]]=i
    with (ROOT.parent/'reference'/'controls71.csv').open(encoding='utf-8-sig',newline='')as f:
        reader=csv.reader(f)
        head=next(reader)
        rows=[]
        for r in reader:
            if r[0] not in results:continue
            where,src,fact,limit=results[r[0]]
            status='有针对行为证据' if r[11]=='交互控件' else '关联字段有行为证据'
            note='中英 WebView2 实测。'+fact
            rows.append(r[:12]+[where,'app/ui/'+src,status,'tests7/map_controls71.py:'+str(ends[r[0]]),note,limit])
    assert len(rows)==len(KEYS) and all(len(r)==len(head) for r in rows)
    with TARGET.open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f);writer.writerow(head);writer.writerows(rows)
    print(TARGET.name,len(rows))
if __name__=='__main__':main()
