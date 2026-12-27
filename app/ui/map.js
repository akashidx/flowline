'use strict';
const nodeSecs=['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'],linkSecs=['CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'];
const cart=(()=>{
 const S='SUBCATCHMENTS',R='RAINGAGES',J='JUNCTIONS',O='OUTFALLS',C='CONDUITS',G='STORAGE',all=[R,S,...nodeSecs,...linkSecs];
 const types={RAINGAGES:['cloud-rain','#407fc2','RG'],SUBCATCHMENTS:['pentagon','#158b78','S'],JUNCTIONS:['circle-dot','#2e7499','J'],OUTFALLS:['triangle','#de8133','Out'],STORAGE:['database','#7b66bf','ST'],DIVIDERS:['split','#7d61bb','D'],CONDUITS:['move-up-right','#347799','P'],PUMPS:['fan','#7555b4','PU'],ORIFICES:['square-dot','#448190','OR'],WEIRS:['waves','#337b98','W'],OUTLETS:['panel-top-open','#347799','L']};
 const kind=s=>s===S?'sub':nodeSecs.includes(s)?'node':linkSecs.includes(s)?'link':'gage';
 const options=()=>Object.fromEntries(model.rows('OPTIONS')),si=()=>['LPS','CMS','MLD'].includes(options().FLOW_UNITS?.toUpperCase());
 const same=(a,b)=>String(a).toUpperCase()===String(b).toUpperCase();
 const coord=s=>s===S?'POLYGONS':s===R?'SYMBOLS':linkSecs.includes(s)?'VERTICES':'COORDINATES';
 const forRow=(s,id)=>model.rows(s).find(r=>same(r[0],id));
 let view,sel,mode='select',open=new Set([S]),q='',par,show,results,step,playing,serial=0,obs,bg,base,drag,measure,theme,expanded=false;
 const c={zoomPercent7:()=>Math.round((view?.zoom??1)*10000)/100,frameDelay:null,autoLength:null,mount,remove,tool,stop,reset,clearResults,export:saveSVG,locate,selected:()=>sel?.t==='sub'?sel.id:''};
 function locate(id,report){
    const o=base.subs.get(id.toUpperCase());if(!o)return false;
    pause();tool('select');show.areas=show.values=true;
    if(q){q='';$('#search').value=''}
    if(meta&&report!=null&&Number.isInteger(report)&&report>=0&&report<meta.n){
       c.kind='sub';c.variable=4;c.index=report;playbar();
    }
    select(o,true);return true;
 }
 const color=(v,lo,hi)=>{
 if(v==null||!Number.isFinite(+v))return '#b8cbd0';
 return ['#cff1e8','#97ddcd','#56c5bb','#209eaa','#187496','#164b72'][Math.min(5,Math.floor(6*Math.max(0,(v-lo)/((hi-lo)||1))))]
 };
 function reset(){window.Flow7Map?.reset?.();window.Flow7Print?.reset?.();c.autoLength=null;view=sel=bg=null;mode='select';q='';par=[];measure='';show={labels:true,areas:true,gages:true,points:true,background:true,legend_sub:true,legend_link:true,legend_node:true,time:true,links:true,drain:true,values:true,left:true,right:true};clearResults()}
 function clearResults(){c.shown7=null;c.kind='sub';c.variable=4;c.index=0;results={};step=null;theme=null;serial++;clearInterval(playing);playing=null}
 function stop(){clearInterval(playing);playing=null;obs?.disconnect();obs=null;serial++}
 function index(){
 const nodes=new Map(),subs=new Map(),items=[],by={},bounds=[Infinity,Infinity,-Infinity,-Infinity],areaSets={};
 const data={};for(let s of ['POLYGONS','SYMBOLS','COORDINATES','VERTICES']){
 data[s]=new Map();for(let [id,x,y] of model.rows(s))if(Number.isFinite(+x)&&Number.isFinite(+y)){
 let k=id.toUpperCase();if(!data[s].has(k))data[s].set(k,[]);data[s].get(k).push([+x,+y])
 }}
 for(let s of all){by[s]=[];for(let r of model.rows(s)){
 let id=r[0],pts=data[coord(s)].get(id.toUpperCase())||[],t=kind(s);
 let a={s,id,r,t,pts,i:items.length};items.push(a);by[s].push(a);
 if(t==='node')nodes.set(id.toUpperCase(),a);
 if(t==='sub')subs.set(id.toUpperCase(),a);
 if(t==='link')a.pts=[nodes.get(r[1]?.toUpperCase())?.pts[0],...pts,nodes.get(r[2]?.toUpperCase())?.pts[0]].filter(Boolean);
 if(a.pts.length){
 let x=0,y=0;for(let [u,v] of a.pts){x+=u;y+=v;bounds[0]=Math.min(bounds[0],u);bounds[1]=Math.min(bounds[1],v);bounds[2]=Math.max(bounds[2],u);bounds[3]=Math.max(bounds[3],v)}
 a.center=[x/a.pts.length,y/a.pts.length]
 }
 }}
 if(!isFinite(bounds[0])||(bounds[0]===bounds[2]&&bounds[1]===bounds[3])){
 let dims=model.rows('MAP').find(r=>same(r[0],'DIMENSIONS'))?.slice(1,5).map(Number);
 if(dims?.length===4&&dims.every(Number.isFinite))bounds.splice(0,4,...dims);
 else if(!isFinite(bounds[0]))bounds.splice(0,4,0,0,1000,700)
 }
 base={items,by,nodes,subs,bounds};sel=sel?items.find(o=>o.s===sel.s&&o.id===sel.id):null;
 }
 function fit(){
 const [x,y,X,Y]=base.bounds;view={x:(x+X)/2,y:(y+Y)/2,zoom:1};draw()
 }
 function transform(){
 const el=$('#network'),w=el.clientWidth,h=el.clientHeight,[x,y,X,Y]=base.bounds;
 let scale=Math.min(Math.max(w-144,120)/Math.max(X-x,.01),Math.max(h-147,120)/Math.max(Y-y,.01))*view.zoom;
 if(X===x&&Y===y)scale=view.zoom;
 return {w,h,scale,to:([u,v])=>[(u-view.x)*scale+w/2,(view.y-v)*scale+h/2+3],from:([u,v])=>[(u-w/2)/scale+view.x,view.y-(v-h/2-3)/scale]}
 }
 const value=o=>(meta&&o.t===c.kind)?results[o.id]:null;
 function draw(){
 if(!$('#network')||!view)return;
 const zoomReadout=document.getElementById('p7zoom');if(zoomReadout)zoomReadout.textContent=c.zoomPercent7()+'%';
 let svg=$('#network'),{to,w,h,scale}=transform(),v=Object.values(results).filter(Number.isFinite),lo=0,hi=0;
 for(let u of v){lo=Math.min(lo,u);hi=Math.max(hi,u)}
 const selColor='#e1862e',stroke='#347695',label=(x,y,t,size=11,fill='#214f62',weight=600)=>`<text x="${x}" y="${y}" fill="${fill}" font-size="${size}" text-anchor="middle" font-weight="${weight}" paint-order="stroke" stroke="#f4faf9" stroke-linejoin="round" stroke-width="3">${esc(t)}</text>`;
 let layers=['','','','','',''],path=points=>points.map(p=>p.map(n=>n.toFixed(2)).join(',')).join(' ');
 if(bg&&show.background!==false){const [x,y]=to([bg.x,bg.y+bg.h]);layers[0]=`<image href="${bg.src}" x="${x}" y="${y}" width="${bg.w*scale}" height="${bg.h*scale}" opacity="${bg.alpha*(bg.watermark?.28:1)}" preserveAspectRatio="none"/>`}
 const obj=(o,k,html)=>layers[k]+=`<g class="pick" data-i="${o.i}"><title>${esc(nm(o.s)+' · '+o.id)}</title>${html}</g>`;
 for(let o of base.items){
 if(!o.center)continue;
 let pts=o.pts.map(to),[x,y]=to(o.center),on=sel===o,val=value(o),key=meta&&o.t===c.kind,txt=key&&val!=null&&show.values?num(val,Math.min(8,Math.max(0,Number(window.Pro7?.digits?.(o.t,c.variable)??window.Flow7?.config?.().decimals??3)))):'',col=key?color(val,lo,hi):stroke;
 if(o.t==='sub'&&show.areas){
 const imp=+o.r[4]||0,fill=key?col:['#d7eae1','#bfe3d5','#a8dacc','#8dccbe'][Math.min(3,Math.floor(imp/25))];
 obj(o,1,`<polygon class="subshape hot" points="${path(pts)}" fill="${fill}" fill-opacity="${bg?'0.62':'.9'}" stroke="${on?selColor:key?'#619e9f':'#69af9e'}" stroke-linejoin="round" stroke-width="${on?3:1.25}"/>`);
 let target=base.nodes.get(o.r[2]?.toUpperCase())||base.subs.get(o.r[2]?.toUpperCase());
 if(show.drain&&target?.center){
 let a=to(target.center);layers[2]+=`<path d="M${x} ${y} L${a.join(' ')}" fill="none" stroke="#498983" stroke-width="1.25" stroke-dasharray="4 4" pointer-events="none"/>`
 }
 if(show.labels||on||txt||window.MapTools7)obj(o,3,`<rect x="${x-6}" y="${y-6}" width="12" height="12" rx="3" fill="${on?selColor:'#267e74'}" stroke="white" stroke-width="2" transform="rotate(45 ${x} ${y})"/>`+label(x,y-13,o.id,12,'#205d57')+(txt?label(x,y+21,txt,12):''))
 }else if(o.t==='link'&&show.links&&pts.length>=2){
 const a=pts[Math.floor((pts.length-2)/2)],b=pts[Math.floor((pts.length-2)/2)+1],mx=(a[0]+b[0])/2,my=(a[1]+b[1])/2,angle=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
 if(on)col=selColor;
 obj(o,3,`<polyline points="${path(pts)}" fill="none" stroke="transparent" stroke-width="14"/><polyline class="hot" points="${path(pts)}" fill="none" stroke="${col}" stroke-linejoin="round" stroke-width="${key?5:on?4:2.9}"/><path d="M-5 -5 L6 0 L-5 5 Z" transform="translate(${mx} ${my}) rotate(${angle+(val<0&&c.variable===0?180:0)})" fill="${col}"/>`+(o.s===C?'':label(mx,my+15,o.s.slice(0,2)))+(on||txt||show.pipes?label(mx,my-9,txt||o.id):''));
 }else if(o.t==='node'&&show.points||o.t==='gage'&&show.gages){
 if(on)col=selColor;
 const radius=on?8:key?7:5;
 let dot=o.s===O?`<path d="M0 8 L-9 -7 H9Z" fill="${key?col:'#ea9045'}"/>`:o.s===R?'<path d="M-9 -7H9L6 6H-6Z" fill="#589cce"/><path d="M-6 -14v3M0 -17v5M6 -14v3" stroke="#2878b2"/>':o.s===G?`<rect x="-7" y="-7" width="14" height="14" rx="2" fill="${key?col:'#8465bb'}"/>`:`<circle class="hot" r="${radius}" fill="${key?col:'#fff'}" stroke="${key?'#214862':col}" stroke-width="2.7"/>`;
 obj(o,4,`<g transform="translate(${x} ${y})" stroke="white" stroke-width="2">${on?'<circle r="13" fill="#fdc06b52" stroke="#ee9134"/>':''}${dot}</g>`+(show.labels||on||txt?label(x+14,y+(o.s===R?18:-10),o.id):'')+(txt?label(x,y+22,txt,12):''))
 }
 }
 if(show.labels&&!window.MapTools7)for(let [u,v,str] of model.rows('LABELS'))if(isFinite(+u)&&isFinite(+v))layers[4]+=label(...to([+u,+v]),(str||'').replaceAll('"',''),13);
 if(sel&&['select','vertices'].includes(mode)&&[S,'link'].includes(sel.s===S?S:sel.t)){
 sel.pts.forEach((p,i)=>{if(sel.t==='link'&&(i===0||i===sel.pts.length-1))return;let [x,y]=to(p);layers[5]+=`<circle data-vertex="${i}" cx="${x}" cy="${y}" r="4.5" fill="white" stroke="#df7e23" stroke-width="2" style="cursor:move"/>`})
 }
 if(par.length){
 let ps=par.map(to);
 if(mode==='measure'&&measure)layers[5]+=`<polygon points="${path(ps)}" stroke="#177976" stroke-dasharray="2 4" fill="#177976" fill-opacity=".09" pointer-events="none"/>`;
 layers[5]+=`<polyline points="${path(ps)}" stroke="#e28935" stroke-dasharray="5 3" stroke-width="2" fill="none"/>`+ps.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="4" fill="#e28935"/>`).join('')
 }
 svg.innerHTML=layers.join('');
 const legend=$('#key');
 if(meta&&meta.vars[c.kind]?.[c.variable]&&meta.ids[c.kind].length){
 const v=meta.vars[c.kind][c.variable];legend.innerHTML=`<span>${esc(v[lang])} · ${esc(v.unit)}</span><span>${num(lo,3)}<i style="width:93px;height:9px;border-radius:3px;background:linear-gradient(90deg,#cff1e8,#56c5bb,#164b72)"></i>${num(hi,3)}</span>`
 }else legend.innerHTML=`<span><i style="height:11px;width:13px;background:#addccb;border:1px solid #5caa96;border-radius:2px"></i>${tr('汇水区','Catchment')}</span><span><i style="height:10px;width:10px;border:2px solid #347695;border-radius:50%"></i>${tr('节点','Node')}</span><span><i style="background:#347695;width:17px;height:3px"></i>${tr('管渠','Pipe')}</span><span><i style="width:0;height:0;border-top:10px solid #e68e42;border-left:6px solid transparent;border-right:6px solid transparent"></i>${tr('排口','Outfall')}</span>`;
 window.Flow7Map?.paint?.(svg,c.access7());
 legend.hidden=!!meta&&show['legend_'+c.kind]===false;
 const stamp=$('#modelTime');if(stamp)stamp.hidden=show.time===false;
 window.MapTools7?.paint(svg,c.access7());
 }
 function tree(){
 const el=$('#tree'),old=el.scrollTop;let text='';
 for(let s of all){
 const arr=base.by[s],rows=arr.filter(o=>!q||o.id.toLowerCase().includes(q));
 if(q&&!rows.length)continue;
 if(!q&&!arr.length&&![R,S,J,O,C].includes(s)&&!expanded)continue;
 if(!q&&[R,J,C].includes(s))text+=`<div class="treeHeading">${s===R?tr('水文','HYDROLOGY'):s===J?tr('节点','NODES'):tr('管段','LINKS')}</div>`;
 let opened=q||open.has(s);
 text+=`<button class="treebtn" data-sec="${s}">${icon(opened?'chevron-down':'chevron-right')}<span style="color:${types[s][1]}">${icon(types[s][0])}</span><b class="elip">${esc(nm(s))}</b><small>${arr.length}</small></button>`;
 if(opened)text+=rows.slice(0,500).map(o=>`<button class="treebtn item ${o===sel?'active':''}" data-object="${o.i}"><span style="border-radius:50%;width:7px;height:7px;background:${types[s][1]}"></span><span class="elip">${esc(o.id)}</span>${!o.center?icon('map-pin-off'):''}</button>`).join('')+(rows.length>500?'<div class="tiny" style="padding:8px">'+tr('仅列前 500 项，搜索可筛选','First 500 shown. Search to filter.')+'</div>':'')
 }
 el.innerHTML=text+btn('moreTypes','ellipsis',expanded?tr('隐藏空分组','Hide empty groups'):tr('全部对象类型','All object types'),'','tb');el.scrollTop=old;
 at('moreTypes',()=>{expanded=!expanded;tree()});
 el.onclick=e=>{let b=e.target.closest('button');if(!b)return;let s=b.dataset.sec;if(s){open.has(s)?open.delete(s):open.add(s);tree()}else if(b.dataset.object!=null)select(base.items[+b.dataset.object],true)}
 }
 function select(o,pan=false){
 sel=o;if(o){open.add(o.s);if(pan&&o.center){view.x=o.center[0];view.y=o.center[1]}if(!o.center)toast(tr('未定义坐标，请在模型数据中补充。','Missing map coordinates. Add them in Model data.'))}
 if(!show.right&&o){show.right=true;$('#mapView').classList.remove('noRight');$('#openRight')?.remove()}
 tree();inspect();draw()
 }
 function update(mutator,target=sel){
 const m=Inp.parse(source);mutator(m);sel=target;edit(m.text());index();tree();inspect();playbar();draw()
 }
 function inspect(){
 const el=$('#inspector'),title=sel?tr('对象属性','Properties'):tr('项目概览','Overview'),opts=options();
 let html=`<div class="railTitle">${title}${btn('closeProps','panel-right-close','',tr('收起','Collapse'))}</div><div class="scrollpart">`;
 const pair=(x,y)=>`<div class="row pair"><span>${esc(x)}</span><strong class="elip">${esc(y)}</strong></div>`;
 const sub=base.by[S],area=sub.reduce((n,o)=>n+(+o.r[3]||0),0),imp=sub.reduce((n,o)=>n+(+o.r[3]*o.r[4]||0),0)/(area||1);
 if(sel){
 let {s,id,r,t}=sel;
 html+=`<div class="block"><div class="row" style="gap:10px"><h2 class="elip">${esc(id)}</h2><span class="tag">${esc(nm(s))}</span><div class="grow"></div>${btn('unselect','x','',tr('取消选择','Clear'))}</div>`;
 if(window.FlowManage7)html+=btn('manageObject7','sliders-horizontal',tr('管理对象','Manage object'),'','sbtn');
 if(meta&&meta.ids[t]?.includes(id))html+=`<div id="selectedValue"></div>`+btn('openChart','chart-spline',tr('查看过程线','View time series'),'','sbtn');
 if(t==='sub'&&window.DesignPair?.available())html+=btn('resumePair','git-compare-arrows',tr('回到两版对照','Back to A/B'),'','sbtn');
 html+='</div>';
 if(sel.t==='node'&&meta?.job&&meta.ids.node.includes(sel.id))html+='<div class="block">'+btn('nodeCheck','activity',tr('复核这个节点','Check this node'),'','sbtn primary')+'</div>';
 let secs=[s];if(s===S)secs.push('SUBAREAS','INFILTRATION');if([C,'WEIRS','ORIFICES'].includes(s))secs.push('XSECTIONS');
 for(let sec of secs){
 let row=sec===s?r:forRow(sec,id);if(!row)continue;
 let names=Inp.fields(sec,lang,row,model);
 html+=`<div class="block"><h3>${esc(sec===s?tr('基本参数','Parameters'):nm(sec))}</h3>`;
 row.forEach((v,i)=>{
 if(!i&&sec!==s)return;
 let title=names[i]||'#'+(i+1);
 const unit=({SUBCATCHMENTS:{3:si()?'ha':'ac',5:si()?'m':'ft',7:si()?'m':'ft'},CONDUITS:{3:si()?'m':'ft'},JUNCTIONS:{1:si()?'m':'ft',2:si()?'m':'ft'},OUTFALLS:{1:si()?'m':'ft'},XSECTIONS:{2:si()?'m':'ft'}})[sec]?.[i];
 if(unit)title+=' ('+unit+')';
 html+=`<div class="pair row"><label title="${esc(title)}">${esc(title)}</label><input data-edit="${sec}" data-idx="${i}" aria-label="${esc(title)}" value="${esc(v)}" ${!i?'readonly':''}></div>`
 });html+='</div>'
 }
 html+='</div><div class="railFoot"><div class="row" style="gap:7px">'+btn('tableEdit','table',tr('数据表','Table'),'','sbtn grow')+btn('applyProps','check',tr('应用','Apply'),'','sbtn primary grow')+btn('delObj','trash-2','',tr('删除对象','Delete object'),'sbtn red')+'</div></div>'
 }else{
 const title=name==='Brookside.inp'&&!file?tr('溪畔社区','Brookside'):name==='RainGarden.inp'&&!file?tr('雨水花园','Rain gardens'):name==='WaterQuality.inp'&&!file?tr('水质与冲刷','Water quality'):name.replace(/\.inp$/i,'');
 html+=`<div class="block"><h2 title="${esc(title)}" class="elip">${esc(title)}</h2><div class="tiny elip">${esc(opts.START_DATE||'')}　${esc((opts.START_TIME||'').slice(0,5))} – ${esc((opts.END_TIME||'').slice(0,5))}</div><div class="pairs" style="margin-top:17px"><div><div class="tiny">${tr('总汇水面积','Total area')}</div><b>${num(area)}</b><small>${si()?'ha':'ac'}</small></div><div><div class="tiny">${tr('不透水率','Impervious')}</div><b>${num(imp,1)}</b><small>%</small></div></div></div>`;
 if(meta){
 html+=`<div class="block"><h3>${tr('模拟结果','Simulation')} <span class="tag">${meta.n} × ${meta.step}s</span></h3>`;
 const matches=Array.from(runData.report.matchAll(/(Runoff Quantity|Flow Routing|Quality Routing|Runoff Quality|Groundwater|Snow)\s+Continuity[\s\S]*?Continuity Error \(%\)\s*\.+\s+([-\d.]+)/g));
 for(const m of matches)html+=pair(tr(({'Runoff Quantity':'径流','Flow Routing':'水流演算','Quality Routing':'水质演算','Runoff Quality':'径流水质','Groundwater':'地下水','Snow':'融雪'}[m[1]]||m[1])+'平衡误差',m[1]+' error'),m[2]+' %');
 html+=btn('toResults','chart-no-axes-combined',tr('图表与报告','Charts and report'),'','sbtn primary')+'</div>'
 }
 const ts=model.rows('TIMESERIES'),g=base.by[R][0]?.r;let data=ts.filter(r=>same(r[0],g?.[5])&&Number.isFinite(+r.at(-1))).slice(0,300);
 if(data.length){
 let vals=data.map(r=>+r.at(-1)),max=Math.max(0,...vals),w=220/vals.length;
 html+=`<div class="block"><div class="row" style="justify-content:space-between"><b>${tr('降雨过程','Rainfall')}</b>${btn('rainEdit','pencil','',tr('编辑序列','Edit series'),'tb compact')}</div><div class="tiny elip">${esc(g[0])} · ${esc(g[5])}　${tr('峰值','Peak')} ${num(max)} ${si()?'mm':'in'}${g[1].toUpperCase()==='INTENSITY'?'/h':''}</div><svg width="100%" viewBox="0 0 220 76" style="margin-top:6px">${[14,34,54].map(n=>`<line x1="0" y1="${n}" x2="220" y2="${n}" stroke="#dfebee"/>`).join('')}${vals.map((v,i)=>`<rect x="${w*i+1}" y="${55-51*v/(max||1)}" width="${Math.max(.5,w-3)}" height="${51*v/(max||1)}" rx="2" fill="${v===max?'#0c8682':'#78bbb9'}"/>`).join('')}<g font-size="10" fill="#668090"><text x="0" y="72">${esc(data[0].at(-2))}</text><text x="220" text-anchor="end" y="72">${esc(data.at(-1).at(-2))}</text></g></svg></div>`
 }
 html+=`<div class="block"><h3>${tr('计算设置','Analysis options')}</h3>`+pair(tr('流量单位','Flow units'),opts.FLOW_UNITS||'CFS')+pair(tr('下渗模型','Infiltration'),opts.INFILTRATION||'HORTON')+pair(tr('水流演算','Routing'),opts.FLOW_ROUTING||'KINWAVE')+pair(tr('报告步长','Report step'),opts.REPORT_STEP||'00:15:00')+'</div><div class="block">'+btn('batch','sliders-horizontal',tr('筛选与批量修改','Query and group edit'),'','sbtn')+btn('toSite','box',tr('三维场地建模','Build from a 3D site'),'','sbtn')+'</div></div>'
 }
 el.innerHTML=html;at('closeProps',()=>toggle('right'));at('rainEdit',()=>dataTab('TIMESERIES'));at('toSite',()=>navigate('site'));at('toResults',()=>navigate('results'));at('unselect',()=>select(null));at('tableEdit',()=>dataTab(sel.s));at('delObj',remove);at('batch',batch);
 at('manageObject7',()=>{if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();if(sel&&!$('#applyProps')?.classList.contains('pending'))window.FlowManage7.open(sel.s,sel.id)});
 at('resumePair',()=>DesignPair.resume());
 at('nodeCheck',()=>{if(!$('#applyProps')?.classList.contains('pending'))Station.open({text:source,job:meta?.job},sel.id);else toast(tr('请先应用修改并重新模拟','Apply edits and rerun first'),true)});
 at('openChart',()=>navigate('results',{kind:sel.t,id:sel.id,var:sel.t===c.kind?c.variable:sel.t==='sub'?4:0}));
 // Every inspector box corresponds to exactly one INP token. Missing fields,
 // extra columns or an unquoted semicolon could otherwise move or drop the suffix.
 at('applyProps',()=>{
 const inputs=[...el.querySelectorAll('input[data-edit]')];
 for(const b of inputs){
   const s=b.dataset.edit,i=+b.dataset.idx,v=b.value.trim();
   if(i===0||v===b.defaultValue)continue;
   let reason='';
   if(!v||!/^(?:[^\s;"\r\n]|"[^"\r\n]*")+$/.test(v))reason=tr('每格须保留一个值。带空格的名称请放入双引号。','Keep one value per field. Quote names containing spaces.');
   const numeric=s===S&&i>=3&&i<=7||s===J&&i<=5||s===C&&[3,4].includes(i);
   if(!reason&&numeric&&(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?$/.test(v)||!Number.isFinite(+v)))
      reason=tr('请输入有效数值。','Enter a finite number.');
   if(!reason&&(s===S&&i===4&&(+v<0||+v>100)||s===S&&i===3&&+v<=0||s===C&&[3,4].includes(i)&&+v<=0||s===J&&i>=2&&+v<0))
      reason=tr('不透水率须在 0–100 之间，面积、管长和糙率须为正，节点深度与积水面积不得为负。','Use 0–100 for imperviousness, positive area, length and roughness, and nonnegative depths and ponded area.');
   if(reason){
     b.setAttribute('aria-invalid','true');b.setCustomValidity(reason);
     b.focus();b.reportValidity();toast(tr('未应用属性。','Properties not applied. ')+reason,true);return
   }
 }
 update(m=>{
 for(let s of new Set(inputs.map(b=>b.dataset.edit))){
 let rows=m.rows(s),r=rows.find(r=>same(r[0],sel.id));for(let b of inputs.filter(b=>b.dataset.edit===s))r[+b.dataset.idx]=b.value.trim();m.setRows(s,rows)
 }
 });api('dirty',{value:dirty});toast(tr('已应用','Applied'))});
 el.oninput=e=>{if(e.target.matches('input[data-edit]')){e.target.removeAttribute('aria-invalid');e.target.setCustomValidity('')}if($('#applyProps')){$('#applyProps').classList.add('pending');$('#applyProps').title=tr('切换对象时自动应用','Applied when selecting another object');api('dirty',{value:true})}};
 if(sel)el.onkeydown=e=>{if(e.key==='Enter'&&!e.ctrlKey&&!e.isComposing)$('#applyProps')?.click()};
 valueBox()
 }
 function valueBox(){
 const box=$('#selectedValue');if(!box||!meta||!sel)return;
 if(sel.t===c.kind){const v=meta.vars[c.kind][c.variable];box.innerHTML=`<div class="row pair">${esc(v[lang])}<strong>${value(sel)!=null?num(value(sel),4):'–'} ${esc(v.unit)}</strong></div>`}
 }
 function playbar(){
 const el=$('#playback');if(!meta){el.innerHTML='';return}
 let kinds=['sub','node','link'].filter(k=>meta.ids[k].length);
 if(!kinds.length){el.innerHTML='';return}
 if(!kinds.includes(c.kind)){c.kind=kinds[0];c.variable=c.kind==='sub'?4:0}
 let vars=meta.vars[c.kind];if(c.variable>=vars.length)c.variable=0;
 const labels={sub:tr('汇水区','Catchments'),node:tr('节点','Nodes'),link:tr('管段','Links')};
 el.innerHTML=`<div class="row"><select id="kind">${kinds.map(k=>`<option value="${k}" ${k===c.kind?'selected':''}>${labels[k]}</option>`).join('')}</select><select id="variable">${vars.map((v,i)=>`<option value="${i}" ${i===c.variable?'selected':''}>${esc(v[lang])} (${esc(v.unit)})</option>`).join('')}</select><div class="grow"></div><b id="modelTime" style="font-size:12px"></b></div><div class="row" style="margin-top:6px"><button id="rewind7" title="${tr('回到开始','Rewind')}">|◀</button><button id="back7" title="${tr('向后播放','Play backwards')}">◀</button>${btn('play','play','',tr('向前播放或暂停','Play forward / pause'),'tb compact active')}<select id="speed7" aria-label="${tr('播放间隔（毫秒）','Frame delay (ms)')}">${[100,200,400,800,1500,3000].map(n=>'<option value="'+n+'" '+(n===+(c.frameDelay||window.Flow7?.config?.().speed||400)?'selected':'')+'>'+n+' ms</option>').join('')}</select><input class="grow" type="range" min="0" max="${meta.n-1}" value="${c.index}" id="timeSlider"><span id="progress" class="tiny"></span></div>`;
 $('#kind').onchange=e=>{c.kind=e.target.value;c.variable=c.kind==='sub'?4:0;pause();playbar()};
 $('#variable').onchange=e=>{c.variable=+e.target.value;tick()};
 $('#timeSlider').oninput=e=>{c.index=+e.target.value;tick()};
 function animate(dir){
   if(playing){pause();return}
   $('#play').innerHTML=icon('pause')
   if(dir<0)$('#back7').classList.add('active')
   playing=setInterval(()=>{if(!meta||!$('#timeSlider')){pause();return}c.index=(c.index+dir+meta.n)%meta.n;tick()},+$('#speed7').value)
 }
 at('play',()=>animate(1));at('back7',()=>animate(-1));at('rewind7',()=>{pause();c.index=0;tick()})
 $('#speed7').onchange=e=>{c.frameDelay=+e.target.value;pause()}
 tick()
 }
 function pause(){$('#back7')?.classList.remove('active');clearInterval(playing);playing=null;if($('#play'))$('#play').innerHTML=icon('play')}
 async function tick(){
 const call=++serial;
 const d=new Date(Date.parse(meta.start+'Z')+1000*c.index*meta.step);
 $('#modelTime').textContent=d.toISOString().slice(0,19).replace('T',' ');
 $('#timeSlider').value=c.index;$('#progress').textContent=(c.index+1)+' / '+meta.n;
 const slice=await api('slice',{index:c.index,kind:c.kind,var:c.variable});
 if(call!==serial||!$('#network'))return;
 c.shown7={kind:c.kind,variable:c.variable,index:c.index};results=slice;draw();valueBox()
 }
 const distance=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1]);
 function add(m,s,...rows){m.setRows(s,[...m.rows(s),...rows.map(r=>r.map(String))])}
 function configured(s,row){return window.Pro7?.newRow?.(s,[...row])||row}
 function newId(s){
 const group=base.items.filter(o=>o.t===kind(s)),prefix=window.Flow7?.config?.()[{RAINGAGES:'gid',JUNCTIONS:'nid',CONDUITS:'cid',SUBCATCHMENTS:'sid'}[s]]||types[s][2];let n=1;
 const suggested=window.Pro7?.newId?.(s,group);if(suggested&&!group.some(o=>same(o.id,suggested)))return suggested;
 while(group.some(o=>same(o.id,prefix+n)))n++;return prefix+n
 }
 function tool(s){
 mode=s;par=[];measure='';drag=null;window.MapTools7?.tool(s);
 if(!$('#network'))return;
 $('#network').classList.toggle('draw',s!=='select');
 $$('.map-tools button').forEach(b=>b.classList.toggle('active',b.id==='tool-'+s));
 let tip=$('#tip');tip.hidden=s==='select';
 tip.textContent=s==='pan'?tr('拖动平移地图 · Esc 退出','Drag to pan · Esc to exit'):s==='vertices'?tr('选择边线或顶点，右键增删，拖动调整 · Esc 退出','Pick an edge or vertex, right-click to edit, drag to move · Esc exits'):s===S?tr('单击添加顶点，双击闭合 · Esc 退出','Click vertices, double-click to close · Esc to exit'):linkSecs.includes(s)?nm(s)+' · '+tr('依次点击上游、下游节点 · Esc 退出','Click upstream and downstream nodes · Esc to exit'):s==='measure'?tr('沿折线测距，三点起显示围合面积 · Esc 结束','Click a path · 3+ points show enclosed area · Esc exits'):s==='select'?'':nm(s)+' · '+tr('点击地图放置，Esc 退出','Click to place · Esc to exit');
 draw()
 }
 async function remove(){
 if(!sel)return;
 let {s,id,t}=sel;
 let links=base.items.filter(o=>o.t==='link'&&(same(o.r[1],id)||same(o.r[2],id)));
 let used=base.by[S].filter(o=>same(o.r[t==='gage'?1:2],id));
 if((t==='node'&&links.length)||(t!=='link'&&used.length)){toast(tr('该对象仍被引用，请先调整关联管段或汇水区。','Still referenced. Reassign related links or catchments first.'),true);$('#notices').lastElementChild.dataset.tutorial='referenced';return}
 const current=source,original=sel;
 try{if(window.Flow7Map?.removeMany)Flow7Map.removeMany(Inp.parse(current),[sel])}catch(e){toast(e.message,true);return}
 if(window.Pro7?.config?.()?.confirmDelete!==false&&!await modal(tr('删除对象','Remove object'),'<p id="removeModelObject">'+esc(id)+' · '+tr('同时移除该对象的坐标和相关参数。可撤销。','Also remove its geometry and parameters. Undo is available.')+'</p>',tr('删除','Remove')))return;
 if(current!==source||sel!==original)return;
 if(window.Flow7Map?.removeMany)return update(m=>Flow7Map.removeMany(m,[original]),null);
 const extra={sub:['SUBAREAS','INFILTRATION','LID_USAGE','COVERAGES','LOADINGS','GROUNDWATER','GWF'],node:['DWF','INFLOWS','TREATMENT','RDII'],link:['XSECTIONS','LOSSES'],gage:[]};
 update(m=>{for(let key of [s,coord(s),...extra[t]]){const rows=m.rows(key);if(rows.some(r=>same(r[0],id)))m.setRows(key,rows.filter(r=>!same(r[0],id)))}},null);
 }
 function place(p,o){
 const s=mode;
 if(s==='select'){select(o);return}
 if(s==='pan')return;
 if(s==='vertices'){window.MapTools7?.pick(o,p);return}
 if(s==='measure'){
 par.push(p);let d=0;for(let i=1;i<par.length;i++)d+=distance(par[i],par[i-1]);
 const u=window.Flow7Map?.units(model),unit=model.rows('MAP').find(r=>same(r[0],'units'))?.[1]||tr('地图单位','map units');
 let text=num(d)+' '+unit;measure=false;
 if(par.length>=3){
   // Close only for area. A click back on the origin can already close the measured path.
   const [x0,y0]=par[0],ring=par.map(([x,y])=>[x-x0,y-y0]);
   if(distance(ring.at(-1),ring[0])<1e-9)ring.pop();
   const k=window.Flow7Map?.kit;
   if(!u?.ratio||!k)text+=tr(' · 需米或英尺及有效流量单位',' · Set m/ft and flow units for area');
   else if(ring.length>2048)text+=tr(' · 测面最多 2048 点',' · Area limit 2048 points');
   else if(!k.simple(ring))text+=tr(' · 自交或退化，无法测面',' · Crossed or degenerate ring');
   else{
     measure=true;
     const area=k.area(ring)*u.ratio**2;
     const show=v=>v>0&&v<.000001?v.toExponential(3):num(v,v<1?6:2);
     text+=tr(' · 围合 ',' · Enclosed ')+show(area)+' '+u.length+'² ('+show(area/(u.si?10000:43560))+' '+u.area+')'
   }
 }
 $('#tip').textContent=text+' · Esc';draw();return
 }
 if(s===S){
 const now=performance.now(),scale=transform().scale;
 if(par.length>=3&&(distance(par[0],p)*scale<7||(now-par.lastClick<500&&distance(par.at(-1),p)*scale<5))){closePoly();return}
 p=window.MapTools7?.snap(p)||p;
 if(!par.length||distance(par.at(-1),p)*scale>1)par.push(p);
 par.lastClick=now;draw();
 if(par.length>=3){
 $('#tip').innerHTML=btn('closePoly','check',tr('闭合汇水区','Close polygon'),'','tb');
 at('closePoly',closePoly)
 }
 return
 }
 let id=newId(s);
 if(linkSecs.includes(s)){
 if(par.length&&o?.t!=='node'){
 par.push(p);draw();return
 }
 if(o?.t!=='node'){toast(tr('请选择一个节点。','Choose a node.'));return}
 if(!par.length){par.push(o.center);par.first=o;$('#tip').textContent=o.id+' → '+tr('点击折点或下游节点','Click bends or downstream node');draw();return}
 let a=par.first;if(a===o)return;
 const points=[...par,o.center];let d=0;for(let i=1;i<points.length;i++)d+=distance(points[i-1],points[i]);
 const args={CONDUITS:[num(Math.max(.1,d)),window.Flow7?.config?.().roughness??.013,0,0,0,0],PUMPS:['*','ON',0,0],ORIFICES:['SIDE',0,.65,'NO',0],WEIRS:['TRANSVERSE',0,3.33,'NO',0,0,'YES'],OUTLETS:[0,'FUNCTIONAL/DEPTH',1,1,'NO']};
 update(m=>{
 if(s===C)args[s][0]=num(100*(si()?1:3.28084),4);
 const row=configured(s,[a.id,o.id,...args[s]]);
 if(s===C){const fac=window.Flow7Map?.units?.(m)?.ratio;
 if(c.autoLength!==false&&fac)row[2]=num(Math.max(.001,d*fac),6);
 else if(c.autoLength!==false)toast(tr('坐标或流量单位不明，采用默认管长，请核对。','Unknown map or flow units. Verify the default conduit length.'))}
 add(m,s,[id,...row]);
 if(par.length>1)add(m,'VERTICES',...par.slice(1).map(p=>[id,...p.map(x=>num(x,6))]));
 if(s===C||s==='ORIFICES')add(m,'XSECTIONS',[id,...(s===C?configured('XSECTIONS',['CIRCULAR',si()?.6:2,0,0,0,1]):['CIRCULAR',si()?.6:2,0,0,0,1])]);
 if(s==='WEIRS')add(m,'XSECTIONS',[id,'RECT_OPEN',si()?.6:2,si()?1:3,0,0,1])
 },{s,id});
 if(s!==C)toast(tr('已使用示例参数，请核对设备特性和流量单位。','Check default device properties and units.'));
 tool('select');return
 }
 const rows={DIVIDERS:[id,0,base.by[C][0]?.id||'P1','OVERFLOW',3,0,0,0],JUNCTIONS:[id,0,window.Flow7?.config?.().depth??3,0,0,0],OUTFALLS:[id,0,'FREE','NO'],STORAGE:[id,0,3,0,'FUNCTIONAL',0,0,100,0,0],RAINGAGES:[id,'INTENSITY','0:10',1,'TIMESERIES',model.rows('TIMESERIES')[0]?.[0]||'Storm']};
 if(s==='DIVIDERS')toast(tr('请在属性中指定从该节点引出的分流管段。','Specify an outgoing diversion link in Properties.'));
 if(rows[s])update(m=>{add(m,s,[id,...configured(s,rows[s].slice(1))]);add(m,coord(s),[id,...p.map(x=>num(x,5))])},{s,id});
 }
 function closePoly(){
 if(par.length<3){toast(tr('至少需要三个顶点','At least three vertices required'));return}
 const pts=par.slice();if(distance(pts[0],pts.at(-1))<.0001)pts.pop();
 let a=0,x=0,y=0;
 pts.forEach(([u,v],i)=>{let [X,Y]=pts[(i+1)%pts.length];a+=u*Y-v*X;x+=u;y+=v});
 const center=[x/pts.length,y/pts.length];a=Math.abs(a)/2;
 if(!a||window.Flow7Map?.kit&&!Flow7Map.kit.simple(pts)){toast(tr('面积为零、边界交叉或过于复杂。','Zero area, crossed edges or complex polygon.'),true);return}
 const id=newId(S),node=[...base.nodes.values()].filter(o=>o.center).sort((a,b)=>distance(center,a.center)-distance(center,b.center))[0];
 const g=base.by[R][0];if(!node||!g){toast(tr('请先添加节点和雨量计','Add a node and a rain gage first'),true);return}
 const inf=(options().INFILTRATION||'HORTON').toUpperCase(),metric=si();
 let soil=inf.includes('GREEN')?(metric?[90,6,.3]:[3.5,.24,.3]):inf.includes('CURVE')?[75,0,7]:metric?[70,5,4,7,0]:[3,.2,4,7,0];
 update(m=>{const fac=window.Flow7Map?.units?.(m)?.ratio;
 const row=configured(S,[g.id,node.id,5,window.Flow7?.config?.().imperv??50,500,1,0]);
 if(fac&&c.autoLength!==false){row[2]=num(Math.max(.00000001,a*fac**2/(metric?10000:43560)),8);if(!window.Pro7?.newRow)row[4]=num(Math.sqrt(a)*fac,4)}
 else toast(tr('未按图形计算面积，使用默认值。请检查地图和流量单位。','Using default area. Check map and flow units.'));
 add(m,S,[id,...row]);add(m,'SUBAREAS',[id,...configured('SUBAREAS',[.014,.15,metric?1.5:.06,metric?4:.16,25,'OUTLET'])]);add(m,'INFILTRATION',[id,...configured('INFILTRATION',soil)]);add(m,'POLYGONS',...pts.map(p=>[id,...p.map(x=>num(x,5))]))},{s:S,id});tool('select');
 toast(tr('已连接最近节点，请核对面积、宽度、坡度和出口。','Connected nearest node. Check area, width, slope and outlet.'))
 }
 function zoom(factor,p){
 let t=transform();p=p||[t.w/2,t.h/2];let a=t.from(p);
 view.zoom=Math.max(.02,Math.min(2000,view.zoom*factor));let b=transform().from(p);view.x+=a[0]-b[0];view.y+=a[1]-b[1];draw()
 }
 function wire(){
 let svg=$('#network');
 const mouse=e=>{let r=svg.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};
 svg.onwheel=e=>{e.preventDefault();zoom(e.deltaY>0?1/1.22:1.22,mouse(e))};
 svg.oncontextmenu=e=>{
   e.preventDefault()
   if(window.MapTools7?.context(e,mouse(e)))return;
   if(mode!=='select'||document.querySelector('dialog[open]')){tool('select');return}
   const el=e.target.closest('[data-i]'),o=el?base.items[el.dataset.i]:e.target.dataset.vertex!=null?sel:null
   if(o)select(o)
   const item=(i,a,b,k)=>[i,tr(a,b),()=>Flow7.open(k)]
   const opts=[]
   if(o){
     opts.push(['table',nm(o.s)+' · '+o.id,()=>{dataTab(o.s);activeView?.goto(o.s,base.by[o.s].indexOf(o),true)}])
     opts.push(['copy',tr('复制属性','Copy properties'),()=>window.Pro7?.copyObject(o)],['clipboard',tr('粘贴属性','Paste properties'),()=>window.Pro7?.pasteObject(o)])
     opts.push(item('copy','复制属性到…','Copy properties to…','properties'))
     if(o.t==='link')opts.push(item('git-compare-arrows','反转管段','Reverse link','reverse'))
     if(o.t==='node'||o.t==='link')opts.push(item('sliders-horizontal','转换对象类型…','Convert type…','convert'))
     if(o.t==='link'||o.t==='sub')opts.push(['pentagon',tr('编辑顶点…','Edit vertices…'),()=>window.MapTools7?Flow7Map.route(120):Flow7.open('vertices')])
     opts.push(['trash-2',tr('移除对象…','Remove object…'),remove],null)
   }else opts.push(item('plus','新增对象…','Add object…','create'),item('search','查找对象…','Find object…','objects'))
   if(!o)window.MapTools7?.menus(opts,e);
   opts.push(['layers',tr('地图工作台','Map studio'),()=>Flow7Map.open()],['map',tr('全图导航','Overview map'),()=>window.MapTools7?Flow7Map.route(46):Flow7.open('overview')])
   opts.push(['settings-2',tr('自动管长','Automatic lengths')+' · '+(c.autoLength===true?'ON':c.autoLength===false?'OFF':tr('仅新管','New only')),()=>{
      if(window.MapTools7)return Flow7Map.route(c.autoLength?104:103);Flow7.go(c.autoLength?'auto:off':'auto:on').catch(ex=>toast(ex.message,true))}])
   popup({id:'network',getBoundingClientRect:()=>({left:e.clientX,bottom:e.clientY})},opts)
 };
 
 svg.ondblclick=()=>{if(mode===S&&par.length>=3)closePoly()};
 svg.onpointerdown=e=>{
 if(e.button===2)return;
 let target=e.target.closest('[data-i]'),o=target&&base.items[target.dataset.i],p=mouse(e),v=e.target.dataset.vertex;
 drag={o,p,world:transform().from(p),view:{...view},moved:false,vertex:v,pan:mode==='pan'||e.button===1||e.shiftKey||(!o&&v==null&&mode==='select')};
 svg.setPointerCapture(e.pointerId)
 };
 svg.onpointermove=e=>{
 let p=mouse(e),t=transform(),w=t.from(p);if($('#position'))$('#position').textContent='X '+num(w[0])+'　Y '+num(w[1]);
 if(!drag||(!drag.moved&&distance(drag.p,p)<4))return;
 drag.moved=true;
 if(drag.pan){view.x=drag.view.x-(p[0]-drag.p[0])/t.scale;view.y=drag.view.y+(p[1]-drag.p[1])/t.scale;draw()}
 else if(mode==='select'||mode==='vertices'&&drag.vertex!=null){
 const o=drag.vertex==null?drag.o:sel;
 if(o&&(o.t!=='link'||drag.vertex!=null)){
 svg.querySelector('#preview')?.remove();
 svg.insertAdjacentHTML('beforeend',`<circle id="preview" cx="${p[0]}" cy="${p[1]}" r="8" stroke="#ffffff" stroke-width="2" fill="#df852c"/>`)
 }
 }
 };
 svg.onpointercancel=()=>{drag=null;draw()};
 svg.onpointerup=e=>{
 if(!drag)return;
 let d=drag;drag=null;
 if(!d.moved){if(d.vertex!=null&&mode==='vertices'){window.MapTools7?.pick(sel,d.world,+d.vertex);return}if(e.button===0)place(d.world,d.o);return}
 if(mode!=='select'&&!(mode==='vertices'&&d.vertex!=null)||d.pan)return;
 const o=d.vertex==null?d.o:sel;if(!o||(o.t==='link'&&d.vertex==null))return;
 let p=transform().from(mouse(e)),s=coord(o.s),i=0;
 try{update(m=>{let rows=m.rows(s);
 if(o.t==='sub'&&d.vertex!=null){const points=rows.filter(r=>same(r[0],o.id));
 if(points.length>3&&distance(points[0].slice(1),points.at(-1).slice(1))<1e-9){const j=+d.vertex===points.length-1?0:+d.vertex;if(j===0){points.pop();let last=-1;rows.forEach((r,k)=>{if(same(r[0],o.id))last=k});rows.splice(last,1);d.vertex='0'}}}
 for(let r of rows){if(!same(r[0],o.id))continue;
 const j=i+++(o.t==='link'?1:0);if(d.vertex!=null&&j!==+d.vertex)continue;
 for(let k=0;k<2;k++)r[1+k]=num(+r[1+k]+p[k]-d.world[k],6)
 }m.setRows(s,rows)
 window.MapTools7?.validateMove(m,o,[p[0]-d.world[0],p[1]-d.world[1]]);
 if(c.autoLength&&['link','node','sub'].includes(o.t))Flow7Map.setAuto(m,o.s,o.id)
 },o)}catch(ex){draw();return toast(ex.message,true)}
 window.Pro7?.status?.();
 if(!c.autoLength&&(o.t==='sub'||o.t==='node'))toast(tr('已移动图形。原水文参数与管长保留。','Geometry moved. Hydrologic parameters and pipe lengths retained.'))
 };
 }
 async function batch(){
 const secs=all.filter(s=>base.by[s].length>0);
 if(!secs.length)return;
 const opt=(k,t)=>`<option value="${esc(k)}">${esc(t)}</option>`,row=(t,str)=>`<div class="row pair"><label>${t}</label>${str}</div>`;
 const ok=modal(tr('筛选与批量修改','Query and group edit'),row(tr('对象','Group'),'<select id="bSec">'+secs.map(s=>opt(s,nm(s))).join('')+'</select>')+row(tr('属性','Property'),'<select id="bField"></select>')+row(tr('筛选条件','Condition'),'<select id="bOp">'+['*','=','>','<','>=','<='].map(i=>opt(i,i)).join('')+'</select>')+row(tr('比较值','Value'),'<input id="bVal">')+row(tr('改为（留空仅查找）','Set to (blank to find)'),'<input id="bNew">')+'<div class="tiny" id="bList"></div>',tr('执行','Apply'));
 const field=()=>{let s=$('#bSec').value,r=base.by[s][0].r,n=Inp.fields(s,lang,r,model);$('#bField').innerHTML=r.map((_,i)=>i?opt(i,n[i]||'#'+i):'').join('')};
 function matches(){let k=$('#bField').value,v=$('#bVal').value,op=$('#bOp').value;return base.by[$('#bSec').value].filter(o=>{const x=o.r[k];return x!=null&&({'*':true,'=':same(x,v),'>':+x>+v,'<':+x<+v,'>=':+x>=+v,'<=':+x<=+v})[op]})}
 const calc=()=>{let a=matches();$('#bList').textContent=tr('命中 ','Matches ')+a.length+' · '+a.map(o=>o.id).slice(0,20).join(', ')};
 field();calc();$('#bSec').onchange=()=>{field();calc()};for(let id of ['bField','bOp','bVal'])$('#'+id).oninput=calc;
 if(!await ok)return;let a=matches(),val=$('#bNew').value.trim(),s=$('#bSec').value,k=$('#bField').value;if(!a.length)return;
 if(!val){select(a[0],true);return}
 let keys=new Set(a.map(o=>o.id));update(m=>{let rows=m.rows(s);for(let r of rows)if(keys.has(r[0]))r[k]=val;m.setRows(s,rows)});toast(tr('已更新 ','Updated ')+keys.size)
 }
 async function backdrop(){
 const src=await api('background');if(!src)return;
 const [x,y,X,Y]=base.bounds;
 if(await modal(tr('底图范围 · 本次会话','Backdrop · this session'),['X min','Y min',tr('宽','Width'),tr('高','Height'),tr('透明度 (0–1)','Opacity (0–1)')].map((n,i)=>`<div class="pair row">${n}<input type="number" id="bg${i}" value="${[x,y,X-x,Y-y,.6][i]}"></div>`).join(''))){
 const [x,y,w,h,alpha]=[0,1,2,3,4].map(i=>+$('#bg'+i).value);if(![x,y,w,h,alpha].every(Number.isFinite)||w<=0||h<=0||alpha<0||alpha>1)return toast(tr('底图范围或不透明度无效','Invalid extent or opacity'),true);bg={src,x,y,w,h,alpha};show.background=true;draw()}
 }
 function toggle(key){show[key]=!show[key];if(key==='left'||key==='right')mount($('#mapView').parentElement);else draw()}
 function layerMenu(b){
 popup(b,[...(window.Flow7Map?[['layers',tr('\u5730\u56fe\u5de5\u4f5c\u53f0','Map studio'),()=>Flow7Map.open()],null]:[]),...['areas','links','points','gages','labels','pipes','drain','values','background','time'].map((k,i)=>[show[k]?'check':'square',[tr('汇水分区','Catchments'),tr('管段','Links'),tr('节点','Nodes'),tr('雨量计','Rain gages'),tr('名称标签','Name labels'),tr('管段编号','Link IDs'),tr('汇流方向','Outlet lines'),tr('显示结果值','Result values'),tr('背景图片','Backdrop'),tr('显示时间','Time legend')][i],()=>toggle(k)]),null,['image',tr('载入底图…','Load image…'),backdrop],...(bg?[['eye-off',tr('移除底图','Remove image'),()=>{bg=null;draw()}]]:[]),['sliders-horizontal',tr('批量编辑','Group edit'),batch],['download',tr('导出地图','Export map'),()=>Flow7MapExport.open()]])
 }
 function saveSVG(){
 let el=$('#network'),clone=el.cloneNode(true);
 clone.setAttribute('width',el.clientWidth);clone.setAttribute('height',el.clientHeight);clone.setAttribute('xmlns','http://www.w3.org/2000/svg');clone.setAttribute('font-family','Segoe UI, Microsoft YaHei UI, sans-serif');
 api('saveText',{ext:'svg',name:'Network.svg',text:clone.outerHTML}).then(p=>p&&toast(p))
 }
 function mount(root){
 stop();index();mode='select';par=[];window.MapTools7?.loadView()
 const tools=[['select','mouse-pointer-2',tr('选择与移动','Select and drag')],[S,'pentagon',tr('绘制汇水区','Draw catchment')],[J,'circle-dot',tr('添加节点','Add junction')],[C,'move-up-right',tr('连接管渠','Connect conduit')],[O,'triangle',tr('添加排口','Add outfall')],[G,'database',tr('添加蓄水池','Add storage')],[R,'cloud-rain',tr('添加雨量计','Add rain gage')],['measure','ruler',tr('测量','Measure')]];
 root.innerHTML=`<div id="mapView" class="${show.left?'':'noLeft'} ${show.right?'':'noRight'}"><aside id="browser"><div class="railTitle">${tr('模型对象','Model objects')}${btn('hideLeft','panel-left-close','',tr('收起','Collapse'))}</div><label class="search row">${icon('search')}<input id="search" placeholder="${tr('按编号搜索','Find by ID')}" value="${esc(q)}"></label><div id="tree"></div><div class="railFoot">${btn('allData','table-2',tr('全部模型数据','All model data'),'','sbtn')}</div></aside>
 <div id="canvasCol"><div id="stage"><svg id="network" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Microsoft YaHei UI, sans-serif"></svg>
 <div class="map-tools row">${tools.map(([s,i,t],j)=>btn('tool-'+s,i,[tr('选择','Select'),tr('汇水区','Area'),tr('节点','Node'),tr('管渠','Pipe'),tr('排口','Outfall'),tr('蓄水','Tank'),tr('雨量计','Gage'),tr('测距','Measure')][j],t,'tb'+(s==='select'?' active':''))).join('')}${btn('moreDraw','circle-plus','',tr('分流、泵、孔口、堰和出流口','Divider, pump, orifice, weir and outlet'))}<div class="line"></div>${btn('layers','layers','',tr('图层、底图和导出','Layers and export'))}</div>
 <div class="zoompad">${btn('zoomIn','plus','',tr('放大','Zoom in'))}${btn('zoomOut','minus','',tr('缩小','Zoom out'))}${btn('fit','scan','',tr('显示全图','Fit all'))}</div>
 <div class="compass">+Y<br><svg width="18" height="24"><path d="M9 1L1 22L9 17L17 22Z" fill="#37576b"/><path d="M9 4V17L15 20Z" fill="#a8bdc5"/></svg></div>
 <div class="mapkey" id="key"></div><div class="modeTip" hidden id="tip"></div>
 ${!show.left?'<button class="peek" id="openLeft" style="left:10px">'+icon('panel-left-open')+'</button>':''}${!show.right?'<button class="peek" id="openRight" style="right:10px">'+icon('panel-right-open')+'</button>':''}
 </div><div id="playback"></div></div><aside id="inspector"></aside></div>`;
 at('moreDraw',e=>popup(e.currentTarget,['DIVIDERS','PUMPS','ORIFICES','WEIRS','OUTLETS'].map(s=>[types[s][0],nm(s),()=>tool(s)])));
 at('layers',e=>layerMenu(e.currentTarget));at('allData',()=>dataTab('SUBCATCHMENTS'));at('hideLeft',()=>toggle('left'));at('openLeft',()=>toggle('left'));at('openRight',()=>toggle('right'));at('zoomIn',()=>zoom(1.3));at('zoomOut',()=>zoom(1/1.3));at('fit',fit);
 tools.forEach(([s])=>at('tool-'+s,()=>tool(s)));
 $('#search').oninput=e=>{q=e.target.value.toLowerCase();tree()};
 tree();inspect();playbar();wire();if(!view)fit();else draw();
 obs=new ResizeObserver(()=>draw());obs.observe($('#stage'))
 }
 c.access7=()=>({base,view,sel,show,bg,results,transform,draw,select,fit,pause,backdrop,zoom,mode,toggle,update,tool,remove,setBg:(v,reveal=true)=>{bg=v;if(reveal)show.background=true;draw()}});
 return c
})();


