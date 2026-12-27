/* Focused 5.1.010 editors. Only changed records are written.
 * See reference/parity-inp.json and tests7/inp_objects7.cjs. */
;window.Flow7Editor=(()=>{
'use strict'
const S=v=>String(v??''),U=v=>S(v).trim().toUpperCase(),Q=x=>S(x).replace(/^"(.*)"$/,'$1')
const E=v=>S(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const key=x=>U(Q(x)),match=(a,b)=>key(a)===key(b),size=s=>new TextEncoder().encode(s).length
const must=(ok,msg)=>{if(!ok)throw Error(msg)},valid=v=>/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(S(v).trim())&&Number.isFinite(+v)
const tr=(en=false)=>x=>x?.split('|')[en?1:0]||x?.split('|')[0]||''
const alpha=(v,k)=>/^[^;[\]\s"]+$/.test(v)&&size(v)<=k
const unitsUS=['CFS','GPM','MGD'],unitsSI=['CMS','LPS','MLD']
const nonempty=(a,b)=>a.some(x=>S(x).trim())||b
const unique=a=>Array.from(new Set(a))
const fmt=n=>Number.isFinite(n)?S(+n.toPrecision(6)):'—'
const labels={
 TITLE:'标题与说明|Title and notes', XSECTIONS:'断面向导|Cross-section wizard', CURVES:'关系曲线|Curve editor',
 TIMESERIES:'时间序列|Time series editor', INFILTRATION:'汇水区入渗|Infiltration editor'
}
const types={
 STORAGE:['蓄水|Storage','水深|Depth','表面积|Surface area','L','A'],DIVERSION:['分流|Diversion','入流|Inflow','分流|Diverted flow','Q','Q'],
 TIDAL:['潮位|Tidal','时刻|Hour','水位高程|Stage','h','L'],RATING:['水位流量|Rating','水头|Head','流量|Flow','L','Q'],
 CONTROL:['控制|Control','控制变量|Variable','设定值|Setting','',''],SHAPE:['断面轮廓|Shape','相对水深|Depth / full depth','相对宽度|Width / full depth','',''],
 PUMP1:['泵 1 · 分级|Pump 1 · stepped','进口体积|Inlet volume','流量|Flow','V','Q'],PUMP2:['泵 2 · 分级|Pump 2 · stepped','进口水深|Inlet depth','流量|Flow','L','Q'],
 PUMP3:['泵 3 · 压差|Pump 3 · head','水头差|Head difference','流量|Flow','L','Q'],PUMP4:['泵 4 · 连续|Pump 4 · continuous','进口水深|Inlet depth','流量|Flow','L','Q']
}
const shapeNames={
 CIRCULAR:'圆形|Circular',FILLED_CIRCULAR:'带淤积圆管|Filled circular',FORCE_MAIN:'有压管|Force main',
 RECT_CLOSED:'封闭矩形|Closed rectangle',RECT_OPEN:'敞口矩形|Open rectangle',TRAPEZOIDAL:'梯形|Trapezoidal',TRIANGULAR:'三角形|Triangular',
 PARABOLIC:'抛物线|Parabolic',POWER:'幂函数|Power law',RECT_TRIANGULAR:'矩形三角底|Triangular invert',RECT_ROUND:'矩形圆底|Rounded invert',
 MODBASKETHANDLE:'改良篮形|Modified basket',HORIZ_ELLIPSE:'横椭圆|Horizontal ellipse',VERT_ELLIPSE:'竖椭圆|Vertical ellipse',
 ARCH:'拱形|Arch',EGG:'蛋形|Egg',HORSESHOE:'马蹄形|Horseshoe',GOTHIC:'哥特式|Gothic',CATENARY:'悬链线形|Catenary',
 SEMIELLIPTICAL:'半椭圆|Semi-elliptical',BASKETHANDLE:'篮形|Basket handle',SEMICIRCULAR:'半圆形|Semicircular',
 IRREGULAR:'天然河道|Irregular',CUSTOM:'自定义|Custom',DUMMY:'虚拟管段|Dummy'
}
const fields={
 DUMMY:[],CIRCULAR:['diam'],FORCE_MAIN:['diam','rough'],FILLED_CIRCULAR:['diam','fill'],
 RECT_CLOSED:['depth','width'],RECT_OPEN:['depth','width','sides'],TRIANGULAR:['depth','top'],
 TRAPEZOIDAL:['depth','base','left','right'],PARABOLIC:['depth','top'],POWER:['depth','top','exponent'],
 RECT_TRIANGULAR:['depth','top','triangle'],RECT_ROUND:['depth','width','bottom'],MODBASKETHANDLE:['depth','width','roof'],
 ARCH:['depth','width'],HORIZ_ELLIPSE:['depth','width'],VERT_ELLIPSE:['depth','width'],
 CUSTOM:['depth','curve'],IRREGULAR:['transect']
}
const fieldNames={
 diameter:'直径|Diameter',diam:'直径|Diameter',depth:'满深|Full depth',width:'最大宽度|Max width',base:'底宽|Base width',
 top:'顶宽|Top width',left:'左坡 · 水平/竖直|Left · H/V',right:'右坡 · 水平/竖直|Right · H/V',fill:'淤积深度|Sediment depth',
 rough:'糙度|Roughness',sides:'忽略的侧壁数|Side walls ignored',exponent:'幂指数|Exponent',triangle:'三角底高度|Triangle depth',
 bottom:'底部半径|Bottom radius',roof:'顶部半径|Top radius',curve:'断面曲线|Shape curve',transect:'河道断面|Transect'
}
const oneField={EGG:2/3,HORSESHOE:1,GOTHIC:.84,CATENARY:.90,SEMIELLIPTICAL:1,BASKETHANDLE:.944,SEMICIRCULAR:1.64}
const stdKinds=['ARCH','HORIZ_ELLIPSE','VERT_ELLIPSE']
const wetted=['RECT_OPEN','TRIANGULAR','TRAPEZOIDAL','POWER','PARABOLIC','IRREGULAR']
// Minor / major axes (in) and normalized width samples from EPA SWMM v5.1.10, xsect.dat.
const ellipse=[[14,23],[19,30],[22,34],[24,38],[27,42],[29,45],[32,49],[34,53],[38,60],[43,68],[48,76],[53,83],[58,91],[63,98],[68,106],[72,113],[77,121],[82,128],[87,136],[92,143],[97,151],[106,166],[116,180]]
const widths={"EGG":[0,0.298,0.433,0.508,0.582,0.642,0.696,0.746,0.791,0.836,0.866,0.896,0.926,0.956,0.97,0.985,1,0.985,0.97,0.94,0.896,0.836,0.764,0.642,0.31,0],"HORSESHOE":[0,0.5878,0.8772,0.89,0.9028,0.9156,0.9284,0.9412,0.954,0.9668,0.9798,0.9928,0.9992,0.9992,0.9928,0.9798,0.96,0.933,0.898,0.8542,0.8,0.7332,0.6499,0.5426,0.3919,0],"GOTHIC":[0,0.286,0.643,0.762,0.833,0.905,0.952,0.976,0.976,1,1,0.976,0.976,0.952,0.905,0.833,0.762,0.667,0.524,0.357,0],"CATENARY":[0,0.6667,0.8222,0.9111,0.9778,1,1,0.9889,0.9778,0.9556,0.9333,0.8889,0.8444,0.8,0.7556,0.7,0.6333,0.5556,0.4444,0.3333,0],"SEMIELLIPTICAL":[0,0.7,0.98,1,1,1,0.99,0.98,0.96,0.94,0.91,0.88,0.84,0.8,0.75,0.7,0.64,0.56,0.46,0.34,0],"BASKETHANDLE":[0,0.49,0.667,0.82,0.93,1,1,1,0.997,0.994,0.988,0.982,0.967,0.948,0.928,0.904,0.874,0.842,0.798,0.75,0.697,0.637,0.567,0.467,0.342,0],"SEMICIRCULAR":[0,0.5488,0.8537,1,1,0.9939,0.9878,0.9756,0.9634,0.9451,0.9207,0.8902,0.8537,0.8171,0.7683,0.7073,0.6463,0.5732,0.4756,0.3354,0],"HORIZ_ELLIPSE":[0,0.3919,0.5426,0.6499,0.7332,0.8,0.8542,0.898,0.933,0.96,0.9798,0.9928,0.9992,0.9992,0.9928,0.9798,0.96,0.933,0.898,0.8542,0.8,0.7332,0.6499,0.5426,0.3919,0],"VERT_ELLIPSE":[0,0.3919,0.5426,0.6499,0.7332,0.8,0.8542,0.898,0.933,0.96,0.9798,0.9928,0.9992,0.9992,0.9928,0.9798,0.96,0.933,0.898,0.8542,0.8,0.7332,0.6499,0.5426,0.3919,0],"ARCH":[0,0.6272,0.8521,0.9243,0.9645,0.9846,0.9964,0.9988,0.9917,0.9811,0.968,0.9515,0.9314,0.9101,0.8864,0.8592,0.8284,0.7917,0.7527,0.7065,0.6544,0.5953,0.5231,0.4355,0.3195,0]}
function curvesPath(points,open){
 if(!points?.length||points.some(p=>p.some(v=>!Number.isFinite(v))))return ''
 const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),left=Math.min(...xs),right=Math.max(...xs),low=Math.min(...ys),high=Math.max(...ys)
 const k=Math.min(166/(right-left||1),119/(high-low||1))
 const xy=([x,y])=>[100+(x-(left+right)/2)*k,72-(y-(low+high)/2)*k].map(v=>v.toFixed(2)).join(',')
 return 'M'+points.map(xy).join(' L')+(open?'':' Z')
}
const ramp=(n,fn)=>Array.from({length:n+1},(_,j)=>fn(j/n))
function profile(shape,a,extra={}){
 let [h,w,t,v]=a.map(Number),points=[],note='',bed=[]
 if(shape==='DUMMY')return {points:[[0,0],[1,0]],open:true,dummy:true}
 if(shape==='IRREGULAR'){
  const tran=extra.profile,scale=+tran?.width||1
  points=tran?tran.points.map(p=>[+p[0]*scale,+p[1]+(+tran.offset||0)]):[[0,3],[1,2.8],[2,1],[4,0],[5,0],[6,2],[8,2.8]]
  const zs=points.map(p=>p[1]);h=Math.max(...zs)-Math.min(...zs);w=points.at(-1)[0]-points[0][0]
 }else if(shape==='CUSTOM'){
  const p=extra.curve||[[0,0],[.1,.65],[.3,1],[.8,.9],[1,.4]]
  w=h*Math.max(...p.map(r=>+r[1]))
  points=[...p.map(([y,x])=>[-x*h/2,y*h]),...p.slice().reverse().map(([y,x])=>[x*h/2,y*h])]
 }else if(widths[shape]){
  if(oneField[shape])w=oneField[shape]*h
  const p=widths[shape].map((x,i,arr)=>[x*w/2,h*i/(arr.length-1)])
  points=[...p.map(([x,y])=>[-x,y]),...p.reverse()]
 }else if(['CIRCULAR','FORCE_MAIN','FILLED_CIRCULAR'].includes(shape)){
  if(shape==='FILLED_CIRCULAR'&&w>0&&w<h){
   const theta=Math.acos(1-2*w/h);bed=ramp(40,k=>[h*Math.sin(theta*(2*k-1))/2,-h*Math.cos(theta*(2*k-1))/2])
  }
  w=h;points=ramp(72,k=>[h*Math.sin(2*k*Math.PI)/2,h*Math.cos(2*k*Math.PI)/2])
 }else if(shape==='TRAPEZOIDAL'){
  points=[[-t*h,h],[0,0],[w,0],[w+v*h,h]];w+=(t+v)*h
 }else if(['TRIANGULAR','RECT_TRIANGULAR'].includes(shape)){
  const ht=shape==='TRIANGULAR'?h:t;points=[[0,h],[0,ht],[w/2,0],[w,ht],[w,h]]
 }else if(['RECT_ROUND','MODBASKETHANDLE'].includes(shape)){
  const radius=Math.max(t,w/2),theta=Math.asin(w/(2*radius))
  points=[[-w/2,h],...ramp(48,k=>[radius*Math.sin(theta*(2*k-1)),radius*(1-Math.cos(theta*(2*k-1)))]),[w/2,h]]
  if(shape==='MODBASKETHANDLE')points=points.map(([x,y])=>[x,h-y])
 }else if(['POWER','PARABOLIC'].includes(shape)){
  points=ramp(64,k=>[w*k,h*Math.pow(Math.abs(2*k-1),shape==='POWER'?t:2)])
 }else points=[[0,h],[0,0],[w,0],[w,h]]
 return {points,bed,h,w,open:wetted.includes(shape)}
}
function svg(g,mini=false){
 const path=curvesPath(g.points,g.open),dims=mini?'':' role="img"'
 if(!path)return ''
 const stroke='#087e78',style='stroke="'+stroke+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+(mini?7:2.3)+'"'
 const bed=g.bed?.length?'<path fill="#cc9156" d="M'+g.bed.map(([x,y])=>[100+x*119/g.h,72-y*119/g.h].map(x=>x.toFixed(1)).join(',')).join(' L')+' Z"/>':''
 return '<svg viewBox="0 0 200 144"'+dims+'><path d="'+path+'" '+style+' fill="'+(g.open?'none':'#dbf1ed')+'"/>'+bed+
   (g.dummy?'<path d="M91 59 l18 13 -18 13" fill="none" '+style+'/>':'')+'</svg>'
}
const marker=';@FLOWLINE_TITLE_HEADER YES'
function titleInfo(text,t){
 const eol=text.match(/\r\n?|\n/)?.[0]||'\n'
 const lines=text.match(/[^\r\n]+(?:\r\n?|\n)?|(?:\r\n?|\n)/g)||[]
 let at=-1,end=lines.length,found=false,header=false,body=[]
 for(let i=0;i<lines.length;i++){
  const line=lines[i],h=/^\s*\[([^\]]+)\]/.exec(line)
  if(h){
   if(found){end=i;found=false}
   if(U(h[1])==='TITLE'){
    must(at<0,t('多个 TITLE 区段，请先核对原文。|Review repeated TITLE sections in source first.'));at=i;found=true
   }
  }else if(found){
   if(U(line)===marker)header=true
   else if(line.trim()&&!/^\s*;/.test(line))body.push({pos:i,value:line.replace(/[\r\n]+$/,'')})
  }
 }
 return {lines,at,end,eol,header,body}
}
function header(text=source){
 try{const i=titleInfo(text,tr());return i.header?i.body[0]?.value.trim()||null:null}catch{return null}
}
function titleWrite(text,d,t){
 const {lines,at,end,eol,body}=titleInfo(text,t)
 const data=d.notes.split(/\r\n?|\n/).filter(x=>x.trim())
 must(!d.use||data.length,t('先填写页眉标题。|Enter the title first.'))
 must(data.every(x=>!/^\s*[[;]/.test(x)&&size(x)<=1022&&!/[\x00-\x08\x0b-\x1f]/.test(x)),t('每行最多 1022 字节，不能以分号或左方括号开头。|Limit lines to 1022 bytes. Do not start with a semicolon or opening bracket.'))
 if(at<0&&!data.length)return text
 const notes=at<0?['[TITLE]'+eol]:[lines[at].replace(/(?<![\r\n])$/,eol)]
 if(d.use)notes.push(marker+eol)
 let j=0
 for(let i=at+1;at>=0&&i<end;i++){
  if(U(lines[i])===marker)continue
  if(body.some(x=>x.pos===i)){
   if(j<data.length)notes.push(data[j++]+eol)
   if(i===body.at(-1).pos)while(j<data.length)notes.push(data[j++]+eol)
  }else notes.push(lines[i])
 }
 while(j<data.length)notes.push(data[j++]+eol)
 if(at<0)return notes.join('')+eol+text
 return lines.slice(0,at).join('')+notes.join('')+lines.slice(end).join('')
}
const infil={
 HORTON:['最高入渗率|Maximum rate','最低入渗率|Minimum rate','衰减常数|Decay constant','干燥时间|Drying time','最大入渗量|Maximum volume'],
 GREEN_AMPT:['湿润锋吸力|Suction head','饱和导水率|Conductivity','初始含水亏缺|Initial deficit'],
 CURVE_NUMBER:['曲线数|Curve number','旧导水率（不参与计算）|Legacy conductivity (unused)','干燥时间|Drying time']
}
const clean=(a,b)=>a.filter(r=>match(r[0],b))
const fld=k=>fields[k]||['depth']
const fallback={diam:1,fill:.2,depth:1,width:1.4,top:1.4,base:.8,left:.5,right:.5,sides:0,exponent:2,triangle:.35,bottom:.85,roof:.85,curve:'',rough:120,transect:''}
function seriesRows(data,isSeries,t){
 const points=[]
 let type='',path=''
 for(const r of data){
  const line=r.slice(1)
  if(isSeries&&U(line[0])==='FILE'){
   must(line.length===2&&data.length===1,t('外部序列只能包含一条 FILE 引用。|Use only one FILE record per external series.'))
   path=Q(line[1])
  }else if(!isSeries&&!type){
   type=U(line.shift())
   must(Object.hasOwn(types,type),t('首行缺少可识别的曲线类型。|Missing a supported type on the first curve row.'))
  }
  while(line.length){
   const dt=isSeries&&/[/\-]/.test(line[0])&&!valid(line[0])?line.shift():''
   must(line.length>=2,t('数据不成对。请先在原表核对。|Incomplete point. Check the source table first.'))
   points.push(isSeries?[dt,line.shift(),line.shift()]:[line.shift(),line.shift()])
  }
 }
 return {type,path,points}
}
function pointsFor(d,t){
 let last=-Infinity,date=null,relative=null
 const stamp=s=>{
  must(/^(?:[0-9]+(?:\.\d+)?|\d+:[0-5]?\d(?::[0-5]?\d)?)$/.test(s),t('请按小时数或 hh:mm:ss 填写时刻。|Enter decimal hours or hh:mm:ss.'))
  return s.includes(':')?s.split(':').reduce((a,v,i)=>a+Number(v)/60**i,0):+s
 }
 const values=[]
 for(const [i,p] of d.points.entries()){
  if(!nonempty(p))continue
  const row=t('第 |Row ')+(i+1)+' · ',txt=p.map(s=>S(s).trim()),v=txt.at(-1)
  let x=txt.at(-2),y=+v
  must(valid(v),row+t('数值不合法|Invalid value'))
  if(d.section==='TIMESERIES'){
   const dt=txt[0]
   if(relative==null)relative=!dt
   if(dt){
    const n=window.Flow7Options.parseDate(dt)
    must(!relative&&Number.isFinite(n),row+t('请从首条记录开始填写月/日/年。|Set month/day/year on the first row, then on each new date.'));date=n/3600
   }
   const hours=stamp(x)
   must(!dt&&relative||hours<24,row+t('日历时刻应在当天之内。|Use a time within the calendar day.'))
   x=(date??0)+hours
  }else{
   must(valid(x),row+t('横坐标不是数值。|Invalid X coordinate.'));x=+x
   if(d.type==='SHAPE')must(x>=0&&x<=1&&y>=0,row+t('断面相对水深应在 0 和 1 之间，宽度非负。|Shape depth must be 0–1, width non-negative.'))
   if(d.type==='TIDAL')must(x>=0&&x<=24,row+t('潮位横坐标限 0–24 小时。|Tidal hour must be 0–24.'))
   if(!['TIDAL','CONTROL'].includes(d.type))must(y>=0,row+t('纵坐标应非负。|Non-negative Y required.'))
  }
  must(Number.isFinite(x)&&x>last,row+t('时刻或横坐标必须递增。|Time or X values must increase.'));last=x
  values.push({x,y,txt})
 }
 must(values.length>0,t('请输入至少一条有效记录。|Enter at least one point.'))
 if(d.type==='SHAPE')must(values.length>=2&&values[0].x<1&&values.some(p=>p.y>0),t('断面至少需要两个点和有效宽度。|A shape requires two points and positive width.'))
 return values
}

function descriptions(text,section,id,edit){
 const lines=text.match(/[^\r\n]+(?:\r\n?|\n)?|(?:\r\n?|\n)/g)||[],eol=text.match(/\r\n?|\n/)?.[0]||'\n'
 let active=false
 for(let i=0;i<lines.length;i++){
  const head=/^\s*\[([^\]]+)\]/.exec(lines[i])
  if(head){active=U(head[1])===section;continue}
  if(!active||!match(lines[i].trim().split(/\s+/)[0],id))continue
  let k=i
  while(k>0&&/^\s*;(?![;@])/.test(lines[k-1]))k--
  if(edit==null)return lines.slice(k,i).map(l=>l.replace(/^\s*;\s?/,'').trimEnd()).join('\n')
  const replacement=edit?edit.split(/\r\n?|\n/).map(l=>'; '+l+eol):[]
  lines.splice(k,i-k,...replacement);return lines.join('')
 }
 return edit==null?'':text
}
function importPairs(raw,series=false,en=false){
 const t=tr(en),rows=[],lines=raw.replace(/^\uFEFF/,'').split(/\r\n?|\n/)
 let type='',header=true
 for(const l of lines){
  const r=l.split(';')[0];if(!r.trim())continue
  let a=r.includes('\t')?r.split('\t'):r.includes(',')?r.split(','):r.trim().split(/\s+/)
  a=a.map(x=>Q(x.trim()))
  if(header&&!series&&a.length===1&&Object.hasOwn(types,U(a[0]))){type=U(a[0]);continue}
  if(header&&/^(?:X|TIME|DATE|时刻|日期)$/i.test(a[0])){header=false;continue}
  header=false
  if(series&&a.length===2)a.unshift('')
  must(a.length===(series?3:2),t('请逐行输入两个数，时间序列可增加日期列。|Use X and Y or an optional date, time and value.'))
  rows.push(a)
 }
 must(rows.length&&rows.length<=10000,t('一次导入 1–10000 个点。|Import 1–10000 rows at a time.'))
 return {type,points:rows}
}
function create(text,en=false){
 const t=tr(en),m=window.Inp.parse(text),rows=s=>m.rows(s)
 const opt=(k,d)=>clean(rows('OPTIONS'),k).at(-1)?.[1]||d
 const flow=U(opt('FLOW_UNITS','CFS')),si=unitsSI.includes(flow),L=si?'m':'ft',R=si?'mm':'in'
 const equation=U(opt('FORCE_MAIN_EQUATION','H-W')),method=U(opt('INFILTRATION','HORTON')),family=method.replace(/^MODIFIED_/,'')
 const links=['CONDUITS','ORIFICES','WEIRS']
 const names=s=>rows(s).map(r=>r[0])
 const list=s=>s==='TITLE'?['TITLE']:s==='INFILTRATION'?names('SUBCATCHMENTS'):s==='XSECTIONS'?links.flatMap(names):unique(names(s))
 const ids=s=>unique(list(s).map(key)).map(id=>list(s).find(x=>key(x)===id))
 const shapes=()=>rows('CURVES').filter(r=>U(r[1])==='SHAPE').map(r=>r[0])
 let terrain
 const profiles=()=>terrain??=window.Flow7Channel.profiles(text)
 function sections(id){
  const stores=links.map(s=>[s,clean(rows(s),id)]).filter(x=>x[1].length)
  must(stores.length===1&&stores[0][1].length===1&&!['PUMPS','OUTLETS'].some(s=>clean(rows(s),id).length),t('选择唯一的管道、堰或孔口。|Select a unique conduit, weir or orifice.'))
  const [s,rs]=stores[0]
  if(s==='CONDUITS')return {link:s,allowed:Object.keys(shapeNames)}
  if(s==='ORIFICES')return {link:s,allowed:['CIRCULAR','RECT_CLOSED']}
  const kind=U(rs[0][3])
  must(['V-NOTCH','TRAPEZOIDAL','TRANSVERSE','SIDEFLOW','ROADWAY'].includes(kind),t('先检查堰型。|Verify weir type.'))
  return {link:s,allowed:[kind==='V-NOTCH'?'TRIANGULAR':kind==='TRAPEZOIDAL'?'TRAPEZOIDAL':'RECT_OPEN']}
 }
 function sizes(kind){
  if(kind==='ARCH')return window.Flow7Arch.sizes(m).rows.map(([id,h,w])=>[id,h,w])
  const factor=si?.0254:1/12
  return ellipse.map(([minor,major],i)=>[i+1,...(kind==='VERT_ELLIPSE'?[major,minor]:[minor,major]).map(x=>x*factor)])
 }
 function sectionValues(shape){
  const p=fld(shape).map(f=>S(f==='curve'?shapes()[0]:f==='transect'?profiles()[0]?.id:f==='rough'&&equation==='D-W'?(si?.25:.01):fallback[f]))
  return {shape,p,standard:false,code:'1'}
 }
 function draft(section,id){
  must(Object.hasOwn(labels,section),t('编辑器不可用。|Editor unavailable.'))
  if(section==='TITLE'){
   const a=titleInfo(text,t)
   return {section,notes:a.body.map(r=>r.value).join('\n'),use:a.header}
  }
  const records=id?clean(rows(section),id):[],r=records[0],d={section,id:id||'',original:r?.[0]||''}
  if(section==='XSECTIONS'){
   const info=sections(id),shape=U(r?.[1])||info.allowed[0]
   must(records.length<=1&&(!r||r.length<=8),t('断面重复或含扩展字段，请先核对原表。|Duplicate section or extended fields. Review the table first.'))
   must(Object.hasOwn(shapeNames,shape),t('本版不支持此断面。|Unsupported cross section.'))
   const base=r?{shape,p:fld(shape).map((k,i)=>r[i+2]??''),standard:false,code:'1'}:sectionValues(shape)
   if(r&&stdKinds.includes(shape)&&(+r[3]===0||+r[4]>0)){
    base.standard=true;base.code=+r[3]===0?r[2]:r[4]
    if(+r[3]===0)base.p=['','']
   }
   return {...d,...base,...info,barrels:r?.[6]||'1',culvert:r?.[7]||'0'}
  }
  if(section==='INFILTRATION'){
   must(Object.hasOwn(infil,family)&&records.length<=1&&clean(rows('SUBCATCHMENTS'),id).length===1,t('请检查入渗方法、分区编号和重复记录。|Check the project method, subcatchment ID and duplicate rows.'))
   must(!r||r.length<=infil[family].length+1,t('现有列超出项目入渗方法，先检查数据表。|Too many fields for this method. Review existing data.'))
   return {...d,args:infil[family].map((f,i)=>r?.[i+1]??(family==='CURVE_NUMBER'&&i===1?'0':''))}
  }
  const series=section==='TIMESERIES',obj=seriesRows(records,series,t)
  must(!r||obj.points.length||obj.path,t('数据格式不完整，请核对原文。|Incomplete input. Check the source.'))
  if(!r)obj.type=series?'':'STORAGE'
  return {...d,...obj,external:!!obj.path,notes:r?descriptions(text,section,id):''}
 }
 function xs(d){
  const {shape,standard,code,p,barrels,culvert,id}=d,{link,allowed}=sections(id),conduit=link==='CONDUITS'
  must([...unitsUS,...unitsSI].includes(flow),t('请先指定有效工程单位。|Choose valid project units.'))
  must(allowed.includes(shape),t('此对象不适用该断面。|This shape cannot be used for this object.'))
  if(conduit){
   must(/^\d+$/.test(barrels)&&+barrels>0&&+barrels<=127,t('并联管数须为 1–127 的整数。|Use 1–127 whole barrels.'))
   must(/^\d+$/.test(culvert)&&+culvert<=57,t('涵洞入口编号为 1–57，不用时填 0。|Culvert code is 1–57, or 0 to disable.'))
  }
  const args=['0','0','0','0'],extra={},warnings=[]
  let geometry
  if(standard){
   const sz=sizes(shape)[+code-1]
   must(stdKinds.includes(shape)&&sz,t('标准编号不存在。|Choose a listed size.'))
   args[0]=S(sz[0]);geometry=sz.slice(1)
   if(shape==='ARCH')warnings.push(t('拱形标准尺寸按报告的两位小数展示，计算使用标准编号。|Arch dimensions show report precision. The code controls the calculation.'))
  }else{
   for(const [i,k] of fld(shape).entries()){
    const v=S(p[i]).trim();args[i]=v
    if(k==='curve'){
     must(shapes().filter(x=>match(x,v)).length===1,t('请选择唯一的 SHAPE 曲线。|Choose a unique SHAPE curve.'))
     const c=draft('CURVES',v);extra.curve=pointsFor(c,t).map(x=>[x.x,x.y])
    }else if(k==='transect'){
     extra.profile=profiles().find(x=>match(x.id,v));must(extra.profile,t('请先定义并选择天然河道断面。|Define and select a transect first.'))
     if(/^(?:TRANSECT|TRANSECTS)$/.test(m.sections().at(-1)))warnings.push(t('河道断面在文件末尾。将附加空 TAGS 段，使引擎完成断面初始化。|A final TRANSECTS block needs an empty TAGS header to finish initialization.'))
    }else if(k==='sides')must(['0','1','2'].includes(v),t('请选择要忽略的侧壁数。|Choose 0, 1 or 2 side walls.'))
    else must(valid(v)&&(['left','right','base','fill','roof'].includes(k)?+v>=0:+v>0),t(fieldNames[k])+t(' · 请检查正负和单位。| · Check sign and units.'))
   }
   if(shape==='FILLED_CIRCULAR')must(+p[1]<+p[0],t('淤积深度必须小于直径。|Sediment depth must be less than diameter.'))
   if(shape==='TRAPEZOIDAL')must(+p[1]+ +p[2]+ +p[3]>0,t('梯形不能退化为一条线。|Provide width or side slopes.'))
   if(shape==='RECT_TRIANGULAR')must(+p[2]<=+p[0],t('三角底不应超过满深。|Triangle exceeds total depth.'))
   if(['RECT_ROUND','MODBASKETHANDLE'].includes(shape)){
    const b=+p[1]/2,r=+p[2]||b
    must(r>=b&&r-Math.sqrt(Math.max(0,r*r-b*b))<=+p[0]+1e-9,t('半径不得小于半宽，圆弧高度不可超过满深。|Radius must be at least half the width and the arc must fit the depth.'))
   }
   if(shape==='FORCE_MAIN'&&U(opt('FLOW_ROUTING','KINWAVE'))!=='DYNWAVE')warnings.push(t('有压摩阻方程需启用动态波。|Use Dynamic Wave to activate force-main friction.'))
   geometry=args
  }
  const g=profile(shape,geometry,extra)
  must(g.dummy||g.h>0&&g.w>0&&g.points.every(p=>p.every(Number.isFinite)),t('断面尺寸无效。|Invalid geometry.'))
  const old=clean(rows('XSECTIONS'),id)[0]
  if(+culvert&&shape!=='CIRCULAR')warnings.push(t('核对涵洞入口类型、几何及入口控制条件。|Verify inlet code, geometry and culvert control conditions.'))
  const record=[id,shape,...args,...(conduit?[barrels,...(+culvert||old?.[7]?[culvert]:[])]:old?.slice(6)||[])]
  return {record,g,warnings}
 }
 function preview(d){
  const {section:s,original}=d
  if(s==='TITLE')return {content:titleWrite(text,d,t),records:[]}
  const id=S(d.id).trim()
  must(alpha(id,31)&&(!original||match(id,original)),t('编号须为 1–31 字节，不含空白、引号、中括号或分号。既有编号请用另存副本。|Use an ID of 1–31 bytes with no spaces, quotes, brackets or semicolons. Duplicate to change an ID.'))
  must(original||!clean(rows(s),id).length,t('同名记录已存在。|ID already exists.'))
  let result
  if(s==='XSECTIONS'){
   const x=xs(d);result={...x,records:[x.record]}
  }else if(s==='INFILTRATION'){
   const a=d.args.map(x=>S(x).trim())
   if(family==='HORTON'&&!a.at(-1))a.pop()
   must(a.every(v=>valid(v)&&+v>=0),t('请完整填写非负入渗参数。|Complete all required non-negative values.'))
   if(family==='HORTON')must(+a[0]>=+a[1],t('最大速率不得小于最小速率。|Maximum rate must not be less than minimum rate.'))
   if(family==='GREEN_AMPT')must(+a[1]>0&&+a[2]<=1,t('导水率需为正，初始亏缺为 0–1。|Conductivity must be positive. Initial deficit must be 0–1.'))
   if(family==='CURVE_NUMBER')must(+a[0]>=10&&+a[0]<=99&&+a[2]>0,t('本版将曲线数限制在 10–99，干燥时间应为正。|Use curve number 10–99 and positive drying time.'))
   result={records:[[id,...a]]}
  }else{
   must(['TIMESERIES','CURVES'].includes(s),t('请选择对象。|Select an object.'))
   if(s==='CURVES')must(Object.hasOwn(types,d.type),t('请选择曲线类型。|Choose a curve type.'))
   if(s==='CURVES'&&original&&U(clean(rows(s),original)[0]?.[1])!==d.type){
    const refs=[
     ['XSECTIONS',3,r=>U(r[1])==='CUSTOM'],['OUTFALLS',3,r=>U(r[2])==='TIDAL'],
     ['PUMPS',3,()=>true],['DIVIDERS',4,r=>U(r[3])==='TABULAR'],
     ['STORAGE',5,r=>U(r[4])==='TABULAR'],['OUTLETS',5,r=>U(r[4]).startsWith('TABULAR')]
    ]
    const target=refs.find(([sec,i,active])=>rows(sec).some(r=>active(r)&&match(r[i],original)))?.[0]||
      (rows('CONTROLS').some(r=>r.some((v,i)=>U(v)==='CURVE'&&match(r[i+1],original)))?'CONTROLS':'')
    must(!target,t('仍被引用，改变用途请先复制为新曲线。|In use. Duplicate the curve before changing its type.')+' '+target)
   }
   must(!d.notes?.split(/\r\n?|\n/).some(l=>size(l)>940||/[\x00-\x08\x0b-\x1f]/.test(l)),t('请缩短说明并去除控制字符。|Shorten description lines and remove control characters.'))
   if(s==='TIMESERIES'&&d.external){
    const p=S(d.path).trim()
    must(p&&!/[";\x00-\x1f]/.test(p)&&size(p)<=258,t('路径不能为空或含引号、分号，限 258 字节。|A path of at most 258 bytes is required. Avoid quotes and semicolons.'))
    result={records:[[id,'FILE','"'+p+'"']]}
   }else{
    const values=pointsFor(d,t)
    const records=values.map(({txt:r},i)=>[id,...(s==='CURVES'&&!i?[d.type]:[]),...r.filter(Boolean)])
    result={records,values}
   }
  }
  must(result.records.every(r=>size(r.join('\t'))<=1022),t('请缩短记录。|Shorten the record.'))
  return result
 }
 function write(d){
  const result=preview(d),s=d.section
  if(s==='TITLE')return result.content
  const fresh=window.Inp.parse(text),records=fresh.rows(s),id=d.original
  if(id&&JSON.stringify(d)===JSON.stringify(draft(s,id)))return text
  const current=id?clean(records,id):[]
  const tail=current.at(-1),extra=result.records.slice(current.length)
  let k=0,output=[]
  for(const r of records){
   if(id&&match(r[0],id)){
    if(k<result.records.length){
     r.splice(0,r.length,...result.records[k]);output.push(r)
    }
    k++
    if(r===tail)output.push(...extra)
   }else output.push(r)
  }
  if(!current.length)output.push(...extra)
  fresh.setRows(s,output)
  let out=fresh.text()
  if(s==='XSECTIONS'&&d.shape==='IRREGULAR'&&/^(?:TRANSECT|TRANSECTS)$/.test(fresh.sections().at(-1)))out+=fresh.eol+'[TAGS]'+fresh.eol
  if(['TIMESERIES','CURVES'].includes(s)){
   const prior=id?descriptions(text,s,id):''
   if(S(d.notes)!==prior)out=descriptions(out,s,d.id,d.notes)
  }
  return out
 }
 return {draft,preview,write,sections,sizes,ids,shapes,profiles,sectionValues,flow,method,equation,family,L,R}
}

function axes(d,b,t){
 if(d.section==='TIMESERIES')return [t('日期 · 留空续前日|Date · blank repeats'),t('时刻或小时数|Time or hours'),t('数值|Value')]
 const def=types[d.type],unit={L:b.L,V:b.L+'³',A:b.L+'²',Q:b.flow,h:'h'}
 return [1,2].map(i=>t(def[i])+(unit[def[i+2]]?' · '+unit[def[i+2]]:''))
}
function plot(values,d,b,t){
 if(!values?.length)return ''
 if(d.section==='CURVES')return curvePlot(values,d,b,t)
 const x=values.map(v=>v.x),y=values.map(v=>v.y)
 const xmin=x[0],xmax=x.at(-1),ymin=Math.min(...y),ymax=Math.max(...y)
 const X=v=>50+(xmax===xmin?150:308*(v-xmin)/(xmax-xmin)),Y=v=>130-(ymax===ymin?57:114*(v-ymin)/(ymax-ymin))
 const xy=values.map(v=>[X(v.x),Y(v.y)].map(v=>+v.toFixed(2)))
 let path='M'+xy[0]
 for(let i=1;i<xy.length;i++)path+=' L'+xy[i]
 const label=(u,v,s,anchor)=>'<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'" font-size="11" fill="#3a6070">'+E(s)+'</text>'
 const time=d.section==='TIMESERIES',edge=i=>time?values[i].txt.slice(0,2).join(' '):fmt(values[i].x)
 return '<svg viewBox="0 0 380 166"><path d="M50 14 V130 H360 M50 16 H360 M50 73 H360" stroke="#cfdee1" fill="none"/>'+
    '<path d="'+path+'" stroke-width="2" fill="none" stroke="#087e78"/>'+
    (xy.length<80?xy.map(([a,b])=>'<circle cx="'+a+'" cy="'+b+'" r="2.4" fill="#087e78"/>').join(''):'')+
    label(46,Y(ymax)+3,fmt(ymax),'end')+(ymax===ymin?'':label(46,133,fmt(ymin),'end'))+label(50,150,edge(0),'start')+
    (xy.length>1?label(358,150,edge(xy.length-1),'end'):'')+'</svg>'
}
// The data grid, text copies and INP retain the source order. Only the drawing
// uses head vs flow, a symmetric section, or the right-edge pump thresholds.
function graphLabels(d,b,t){
 const [x,y]=axes(d,b,t).slice(-2)
 if(d.type==='SHAPE')return [t('横距 / 满深|Offset / full depth'),x]
 if(d.type==='STORAGE')return [t('相对半宽 ∝ √面积|Relative half-width ∝ √area'),x]
 if(d.type==='PUMP3')return [y,x]
 return [x,y]
}
function graphNote(d,t){
 if(d.section==='TIMESERIES')return t('折线仅连接输入点。降雨按雨量计时段生效，不表示连续线性降雨。|The line connects samples. Rainfall values apply over gage intervals rather than interpolated ramps.')
 if(d.type==='SHAPE')return t('按各水深处的半宽左右对称展开。表格与文本副本保留原始水深、全宽顺序。|Each half-width is mirrored. The grid and text copies keep the original depth and full width.')
 if(d.type==='STORAGE')return t('半宽与表面积平方根成比例，仅作示意，不能据此量取池宽。复制表格仍为水深与表面积。|The half-width scales with the square root of area. This sketch does not measure basin width. The table keeps depth and area.')
 if(d.type==='PUMP3')return t('图上横轴为流量，纵轴为水头差。输入与复制表格仍是水头差在前、流量在后。|Flow is horizontal and head difference vertical. Input and text copies keep head difference first, then flow.')
 if(['PUMP1','PUMP2'].includes(d.type))return t('每段以右端的输入值为该级流量。圆点标出原始数据和阶梯转角。|Each interval uses the flow at its right end. Dots show the entered values and step corners.')
 return t('图示为输入点，实际插值规则随用途变化。|The display shows input points. Interpolation depends on curve type.')
}
function curvePlot(values,d,b,t){
 const type=d.type,shape=type==='SHAPE',storage=type==='STORAGE',mirror=shape||storage,step=type==='PUMP1'||type==='PUMP2'
 const [xlabel,ylabel]=graphLabels(d,b,t),title=d.id+' · '+type
 const left=75,right=401,mid=(left+right)/2,top=35,base=188,span=right-left,h=base-top
 let data
 if(mirror){
  const side=values.map(v=>[shape?v.y/2:Math.sqrt(v.y),v.x])
  data=side.slice().reverse().map(([x,y])=>[-x,y]).concat(side)
 }else data=values.map(v=>type==='PUMP3'?[v.y,v.x]:[v.x,v.y])
 const xs=data.map(p=>p[0]),ys=data.map(p=>p[1])
 const x0=Math.min(...xs),x1=Math.max(...xs),y0=shape?0:Math.min(...ys),y1=shape?1:Math.max(...ys)
 const round=x=>+x.toFixed(3)
 const frac=(n,a,z)=>a===z ? .5 : Number.isFinite(z-a)?(n-a)/(z-a):(n/2-a/2)/(z/2-a/2)
 const sx=shape?Math.min(h,span/2/x1):0
 const X=x=>round(shape?mid+x*sx:left+span*frac(x,x0,x1))
 const Y=y=>round(shape?(top+base)/2+(.5-y)*sx:base-h*frac(y,y0,y1))
 const points=[]
 for(const [x,y] of data){
  const last=points.at(-1),p=[X(x),Y(y)]
  if(step&&last&&last[1]!==p[1])points.push([last[0],p[1]])
  if(!last||last[0]!==p[0]||last[1]!==p[1])points.push(p)
 }
 const path='M'+points.join(' L')+(shape?' Z':'')
 const label=(x,y,v,size=11,extra='')=>'<text x="'+x+'" y="'+y+'" fill="#314e63" font-size="'+size+'" '+extra+'>'+E(v)+'</text>'
 const tick=x=>x!==0&&(Math.abs(x)>=1e5||Math.abs(x)<.001)?x.toExponential(2):S(+x.toPrecision(5))
 const ticks=(a,z,n)=>a===z?[a]:Array.from({length:n+1},(_,i)=>a*(1-i/n)+z*(i/n))
 let grid='',marks=''
 const yt=shape&&sx<106?[0,1]:ticks(y0,y1,4)
 for(const y of yt){
  if(shape&&sx<28)break
  grid+='M'+left+' '+Y(y)+' H'+right
  const text=tick(y)
  marks+=label(left-7,Y(y)+4,text,text.length>7?9:11,'text-anchor="end"')
 }
 if(mirror){
  grid+='M'+mid+' '+top+' V'+base
  if(shape){
   marks+=label(mid,base+17,'0')
   if(x1*sx>48)for(const x of [x0,x1])marks+=label(X(x),base+17,tick(x),10,X(x)>390&&tick(x).length>4?'text-anchor="end"':'')
  }
 }else{
  for(const x of ticks(x0,x1,4)){
   grid+='M'+X(x)+' '+top+' V'+base
   const text=tick(x)
   marks+=label(X(x),base+17,text,text.length>7?9:11,x0!==x1&&x===x1?'text-anchor="end"':'')
  }
 }
 const outline='<path data-curve="'+type+'" d="'+path+'" stroke="#087e78" stroke-width="2.1" stroke-linejoin="round" fill="'+(mirror?'#087e78':'none')+'" fill-opacity="0.07"/>'
 const dots=points.length<=120?points.map(([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="3" fill="#fff" stroke="#087e78" stroke-width="1.9"/>').join(''):''
 return '<svg viewBox="0 0 420 238" role="img" aria-label="'+E(title+' · '+xlabel+' → '+ylabel)+'" font-family="Segoe UI, Microsoft YaHei, sans-serif" text-anchor="middle">'+
  '<rect width="420" height="238" fill="#fff"/>'+label(210,19,title,title.length>34?11:13,'font-weight="600"')+
  '<path d="'+grid+'" stroke="#e0e9ed" fill="none"/><path d="M'+(left-4)+' '+(top-5)+' V'+(base+5)+' H'+(right+5)+'" stroke="#98afb9" fill="none"/>'+
  marks+outline+dots+label(mid,227,xlabel,12)+label(0,0,ylabel,12,'transform="translate(15 111.5) rotate(-90)"')+'</svg>'
}
function open(section='XSECTIONS',selected=''){
 section=U(section)
 if(!Object.hasOwn(labels,section)||running||document.querySelector('dialog[open]'))return false
 document.activeElement?.blur()
 if(document.getElementById('applyProps')?.classList.contains('pending'))document.getElementById('applyProps').click()
 if(typeof page!=='undefined'&&page==='map'&&typeof cart!=='undefined')cart.stop()
 const base=source,en=lang==='en',t=tr(en),book=create(base,en)
 const isXs=section==='XSECTIONS',time=section==='TIMESERIES',series=time||section==='CURVES',title=section==='TITLE'
 const root=document.createElement('dialog')
 root.id='fe7';root.setAttribute('aria-label',t(labels[section]))
 const q=s=>root.querySelector(s),all=s=>Array.from(root.querySelectorAll(s))
 const btn=(act,name,extra='',cls='')=>'<button type="button" data-act="'+act+'" class="'+cls+'" '+extra+'>'+E(t(name))+'</button>'
 const opt=(items,value)=>items.map(item=>{
   const [v,label]=Array.isArray(item)?item:[item,item]
   return '<option value="'+E(v)+'" '+(match(v,value)?'selected':'')+'>'+E(label)+'</option>'
 }).join('')
 const lab=(label,body)=>'<label><span>'+E(label)+'</span>'+body+'</label>'
 const select=(key,label,items,v)=>lab(label,'<select data-k="'+key+'">'+opt(items,v)+'</select>')
 const inp=(key,label,v,props='')=>lab(label,'<input type="text" data-k="'+key+'" value="'+E(v)+'" '+props+' autocomplete="off">')
 const check=(key,label,v)=>'<label class="fe-check"><input data-k="'+key+'" type="checkbox" '+(v?'checked':'')+'>'+E(t(label))+'</label>'
 const notes=(text,cls='')=>'<p class="fe-note '+cls+'">'+E(text)+'</p>'
 const h=(text,addon='')=>'<div class="fe-sub"><strong>'+E(text)+'</strong>'+addon+'</div>'
 const box=(a,n=2)=>'<div class="fe-fields" style="--cols:'+n+'">'+a+'</div>'
 const settings=()=>btn('settings','模拟选项|Simulation options')
 const ids=title?[]:book.ids(section)
 let d,externalDraft=null,initial='',busy=false,ask=null,ack=false,at=0,zoom=false,previewing=false
 root.innerHTML='<header><div><h2>'+E(t(labels[section]))+'</h2><small>['+E(section)+']</small></div>'+
   (title?'':'<select id="fe7-target" aria-label="'+t('选择对象|Select object')+'"></select>')+
   (series?btn('new','＋ 新建|＋ New')+btn('dup','创建副本|Duplicate'):'')+btn('table','原表|Table')+btn('close','取消|Cancel')+'</header>'+
   '<section class="fe-main"><div class="fe-form"></div><aside><div class="fe-art"></div><div class="fe-summary"></div>'+
   '<div class="fe-records"></div></aside></section>'+
   '<footer><div><div class="fe-status" role="status"></div><label class="fe-check fe-ack" hidden><input type="checkbox">'+t('确认替换当前记录|Replace existing records')+'</label></div>'+
   btn('reset','恢复原值|Reset')+btn('apply','写入模型|Apply to model','','fe-mainbtn')+'</footer>'+
   '<div class="fe-ask" hidden><strong></strong>'+btn('keep','继续编辑|Keep editing')+btn('discard','放弃|Discard')+'</div>'
 function close(){root.close();root.remove()}
 function error(s){q('.fe-status').textContent=s;q('.fe-status').classList.add('fe-bad')}
 function lock(v){for(const el of all('header,footer,.fe-main'))el.inert=v}
 function discard(f){
   if(!d||initial===JSON.stringify(d))return f()
   ask=f;lock(true);q('.fe-ask').hidden=false
   q('.fe-ask strong').textContent=t('放弃当前对象尚未应用的内容？|Discard this object’s unapplied changes?')
   q('[data-act=keep]').focus()
 }
 function launch(f){discard(()=>{close();f()})}
 function begin(id,duplicate=false){
   at=0;zoom=false;ack=false;previewing=false;externalDraft=null
   if(!title){
    const field=q('#fe7-target')
    field.innerHTML=opt(series?[['',t('＋ 新建|＋ New')],...ids]:ids,id);field.value=id
   }
   try{
    const next=duplicate?structuredClone(d):book.draft(section,id)
    if(duplicate){next.id='';next.original=''}
    d=next;initial=JSON.stringify(d)
    if(duplicate)initial=''
    if(series)q('[data-act=dup]').disabled=!d.original
    draw()
   }catch(e){
    d=null;initial=''
    q('.fe-form').innerHTML=notes(e.message,'fe-bad')+notes(t('可打开原表核对编号或补录数据。|Open the table to review IDs or add missing input.'))
    q('.fe-art').innerHTML=q('.fe-summary').innerHTML=q('.fe-records').innerHTML=''
    error(t('此对象暂时无法编辑。|Object unavailable.'));q('[data-act=apply]').disabled=true
    q('.fe-ack').hidden=true
   }
 }
 function shapeForm(){
   const list=d.allowed.map(k=>{
    const values=fld(k).map(f=>fallback[f])
    const item=svg(profile(k,values),true)
    return '<button type="button" data-shape="'+k+'" aria-pressed="'+(d.shape===k)+'" title="'+k+'">'+item+'<span>'+t(shapeNames[k])+'</span></button>'
   }).join('')
   const std=stdKinds.includes(d.shape),conduit=d.link==='CONDUITS'
   const branch=d.shape==='IRREGULAR'?btn('channel','编辑天然断面|Edit transects'):d.shape==='CUSTOM'?btn('shape','编辑轮廓曲线|Edit shape curve'):d.shape==='ARCH'?btn('arch','查标准表|Size catalogue'):''
   const spec=fld(d.shape).map((k,i)=>{
    const value=d.p[i],name=t(fieldNames[k]),field='p.'+i
    if(k==='curve'||k==='transect'){
      const opts=k==='curve'?book.shapes():book.profiles().map(x=>x.id)
      return select(field,name,[['',t('请选择|Select')],...(value&&!opts.some(x=>match(x,value))?[[value,value+' ?']]:[]),...opts],value)
    }
    if(k==='sides')return select(field,name,['0','1','2'],value)
    if(k==='rough')return inp(field,book.equation==='D-W'?t('糙高|Roughness height')+' · '+book.R:t('海曾系数|Hazen–Williams C'),value)
    return inp(field,name+(['exponent','left','right'].includes(k)?'':' · '+book.L),value)
   }).join('')
   const standard=d.standard?select('code',t('编号 · 满深 × 宽度|Code · depth × width')+' · '+book.L,book.sizes(d.shape).map(([i,h,w])=>[i,i+'   ·   '+fmt(h)+' × '+fmt(w)]),d.code):''
   return h(t('01　形状|01　Shape'),'<code>'+E(d.link)+'</code>')+'<div class="fe-shapes">'+list+'</div>'+
     h('02　'+t(shapeNames[d.shape])+' · '+d.shape,branch)+
     (std?check('standard','使用标准编号|Use standard code',d.standard):'')+
     (d.standard?standard:box(spec))+
     (d.shape==='DUMMY'?notes(t('虚拟段忽略截面尺寸，不可用来表示实际管径。|A dummy link ignores dimensions and does not represent a real pipe.')):'')+
     (d.shape==='MODBASKETHANDLE'?notes(t('顶部半径填 0 时取底宽的一半。|Zero top radius uses half the base width.')):'')+
     (conduit?h(t('03　并联与入口|03　Barrels and inlet'))+box(inp('barrels',t('相同并联管数|Identical barrels'),d.barrels)+inp('culvert',t('涵洞入口编号|Culvert inlet code'),d.culvert))+
      notes(t('入口编号按 EPA 手册 A.10 选择 1–57，不考虑入口控制时填 0。|Choose 1–57 per EPA table A.10, or 0 to disable culvert inlet control.')):'')
 }
 function soilForm(){
   const {family:f,method,L,R}=book
   const units=f==='HORTON'?[R+'/h',R+'/h','1/h','d',R]:f==='GREEN_AMPT'?[R,R+'/h','0–1']:['10–99','', 'd']
   return h(t('工程入渗模型|Project infiltration model'),settings())+'<code>'+E(method)+'</code>'+
    notes(t('方法由整个工程统一设置。修改这里的参数只影响选中的汇水区。|The method applies to the project. These parameters affect only the selected subcatchment.'))+
    box(infil[f].map((label,i)=>inp('args.'+i,t(label)+(units[i]?' · '+units[i]:''),d.args[i])).join(''))+
    notes(t(f==='HORTON'?'衰减按小时，干燥时间按天。最大入渗量留空或填 0 表示不设置此上限。|Use hours for decay and days for drying. Blank or zero disables the volume limit.':f==='GREEN_AMPT'?'初始亏缺是孔隙率与初始体积含水率之差，按小数填写。|Enter the difference between porosity and initial volumetric moisture as a fraction.':'本版限制曲线数为 10–99。第二列保留兼容占位，模型不使用它。|This solver limits curve numbers to 10–99. Keep the second column as an unused legacy placeholder.'))
 }
 function pointsForm(){
   const mode=time?select('external',t('数据来源|Data source'),[['table',t('嵌入表格|Embedded table')],['file',t('外部文件|External file')]],d.external?'file':'table'):
      select('type',t('曲线用途|Curve type'),Object.keys(types).map(k=>[k,t(types[k][0])+' · '+k]),d.type)
   const head=box(inp('id',t('编号|ID'),d.id,d.original?'readonly':'maxlength="31"')+mode)+
     h(t('说明|Description'),btn('description','编辑说明…|Edit description…','data-note72'))+'<textarea rows="2" data-k="notes" aria-label="'+t('说明|Description')+'">'+E(d.notes)+'</textarea>'
   if(time&&d.external)return head+h(t('外部时间序列|External time series'),'<div>'+btn('browse','选择文件|Browse')+btn('editCopy','编辑副本|Edit a copy')+'</div>')+
     inp('path',t('文件路径|File path'),d.path)+notes(t('保存 FILE 引用。文件内逐行填写日期（可省略）、时刻和值，无系列名称。运行时需能读取该文件。|Stores a FILE reference. Supply one optional date, time and value per line without the series ID. Keep the file available for simulation.'))
     +notes(t('“编辑副本”会请你选择要读取的文件。仅另存点表，原文件和工程引用在编辑时保持不变。|Edit a copy asks you to choose a file to read. Only points are saved. Editing leaves the original file and project reference intact.'))
   const actions=externalDraft?btn('saveLink','另存并重新关联|Save as & relink','','fe-mainbtn')+btn('cancelCopy','放弃副本|Cancel copy'):
     btn('load','载入数据|Load')+btn('export','另存数据|Save data')
   return (externalDraft?h(t('副本点表|Copy of data points')+' · '+d.id)+
     notes(t('另存为新的 .dat，不保留原排版及注释。新路径先写入草稿，确认后才更改工程。|Save points to a new .dat without formatting or comments. Confirm the new draft path before it changes the project.')):head)+
    h(externalDraft?'.dat':t('原始数据|Data points'),'<div>'+actions+btn('zoom','放大图表|Enlarge')+'</div>')+
    '<div class="fe-list"></div>'+
    '<div class="fe-sub"><div>'+btn('append','＋ 添加|＋ Add')+btn('insert','上方插入|Insert above')+btn('del','移除|Remove')+'</div>'+btn('input','粘贴多行|Paste rows')+'</div>'+
    '<div class="fe-paste" hidden><textarea rows="4" spellcheck="false" aria-label="'+t('数据行|Rows')+'"></textarea>'+btn('use','替换点表|Replace table')+btn('back','收起|Back')+'</div>'+
    notes(t(time?'首行有日期时，跨日再填新日期。无日期则按距模拟开始的小时数填。时刻须递增。|Provide dates on the first day and on date changes, or leave all dates blank for elapsed hours. Times must increase.':'横坐标必须递增。可载入两列文本或本窗口保存的 .dat，支持空格、逗号及制表符。|X must increase. Load two columns or a saved .dat file. Spaces, commas and tabs are accepted.'))
 }
 function rows(jump=false){
   const grid=q('.fe-list');if(!grid)return
   const col=axes(d,book,t),data=d.points.length?d.points:[col.map(()=>'')]
   at=Math.min(Math.max(0,at),data.length-1)
   const start=Math.floor(at/100)*100
   grid.innerHTML='<div class="fe-scroll"><table><thead><tr><th>#</th>'+col.map(k=>'<th>'+E(k)+'</th>').join('')+'</tr></thead><tbody>'+
   data.slice(start,start+100).map((r,i)=>'<tr class="'+(at===start+i?'fe-on':'')+'"><td>'+(start+i+1)+'</td>'+r.map((v,j)=>'<td><input type="text" aria-label="'+E(col[j])+'" data-pt="'+(start+i)+'.'+j+'" value="'+E(v)+'"></td>').join('')+'</tr>').join('')+
   '</tbody></table></div>'+(data.length>100?'<div class="fe-sub">'+btn('prev','上一页|Previous',!start?'disabled':'')+'<span>'+(start+1)+'–'+Math.min(start+100,data.length)+' / '+data.length+'</span>'+btn('next','下一页|Next',start+100>=data.length?'disabled':'')+'</div>':'')
   window.Inp.pointGrid(grid.querySelector('tbody'),{get:()=>d.points,lang,loc:x=>x.dataset.pt.split('.').map(Number),warn:error,
     put:(list,i)=>{d.points=list;at=i;ack=false;rows(true);refresh()}})
   if(jump)q('[data-pt="'+at+'.0"]')?.focus()
 }
 function draw(){
   const f=q('.fe-form')
   const old=f.scrollTop
   f.innerHTML=title?h(t('项目标题与备注|Project description'))+lab(t('首行为标题，每行一段|First line is the title'),'<textarea class="fe-notes" data-k="notes" rows="12">'+E(d.notes)+'</textarea>')+
     check('use','打印时使用首行作为页眉|Use first line as print header',d.use)+notes(t('该选择随工程存为注释，不影响模拟。普通分号注释请在原文中编辑。|The print preference is stored as a project comment and has no hydraulic effect. Edit ordinary comments in source.')):
      isXs?shapeForm():series?pointsForm():soilForm()
   f.scrollTop=old
   if(series)rows()
   refresh()
 }
 function refresh(){
   const summary=q('.fe-summary'),art=q('.fe-art'),records=q('.fe-records'),status=q('.fe-status'),save=q('[data-act=apply]')
   summary.innerHTML=art.innerHTML=records.innerHTML=''
   status.classList.remove('fe-bad')
   const changed=initial!==JSON.stringify(d)
   if(time){
    for(const el of all('#fe7-target,[data-act=new],[data-act=table]'))el.disabled=!!externalDraft
    q('[data-act=dup]').disabled=!!externalDraft||!d.original
    if(externalDraft)q('[data-act=saveLink]').disabled=true
   }
   q('[data-act=reset]').disabled=!!externalDraft||!changed
   const review=!externalDraft&&!!d.original&&changed&&(isXs||series)
   q('.fe-ack').hidden=!review;q('.fe-ack input').checked=ack
   save.disabled=true
   try{
    const r=book.preview(d)
    if(isXs){
     art.innerHTML=h(t('断面示意|Cross-section sketch'))+svg(r.g)+
        (r.g.dummy?'':notes(t('满深 × 宽度|Depth × width')+'　'+fmt(r.g.h)+' × '+fmt(r.g.w)+' '+book.L))+
        notes(t('按输入尺寸和标准断面宽度样点示意，不用于放样或过流能力判定。|Dimension and width samples guide this outline. Do not use it for setting out or capacity checks.'))
     summary.innerHTML=r.warnings.map(v=>notes(v,'fe-warn')).join('')
    }else if(title){
     art.innerHTML=h(t('打印页眉|Print header'))+'<strong class="fe-print">'+E(header(r.content)||t('未启用|Off'))+'</strong>'+notes(t('SWMM 状态报告只使用前几行标题，详细说明仍保留在 INP。|SWMM reports use a limited number of title lines. The full notes remain in the INP.'))
     const previewText=titleInfo(r.content,t).body.slice(0,3).map(line=>line.value).join('\n')
     summary.innerHTML=h(t('状态报告题名 · 前三行|Report title · first three lines'))+'<pre>'+E(previewText||'—')+'</pre>'
    }else if(r.values){
     art.innerHTML=h(t('点表预览|Point preview'),window.Flow7Figures?.preview?btn('figure','打印与复制|Print & copy'):'')+plot(r.values,d,book,t)+(time?notes(axes(d,book,t).slice(-2).join(' → ')):'')+
      notes(graphNote(d,t))
    }else if(series)art.innerHTML=notes(t('外部序列不会自动读取。选择“编辑副本”可检查点表和图形。|External files are never read automatically. Choose Edit a copy to review the points and plot.'))
    else art.innerHTML=h(t('参数范围|Scope'))+notes(t('请按场地土壤和试验资料录入。仅检查输入范围，不能替代现场率定。|Use site or test data. Range checks do not replace calibration.'))
    const recordsText=r.content?r.content.split(/\[TITLE\]/i)[1]?.split(/^\s*\[/m)[0]||'':r.records.slice(0,8).map(v=>v.join('  ')).join('\n')+(r.records.length>8?'\n…':'')
    if(externalDraft){
     records.innerHTML=h(t('新文件预览|New file preview'))+'<pre>'+E(pointText(r.values.slice(0,8))+(r.values.length>8?'…':''))+'</pre>'
     q('[data-act=saveLink]').disabled=false
     status.textContent=t('编辑副本中，原引用未变。|Editing a copy. Original link unchanged.')
     return
    }
    const old=d.original?clean(Inp.parse(base).rows(section),d.original)[0]:null
    records.innerHTML=(old?h(t('原首条记录|First original record'))+'<code>'+E(old.join('  '))+'</code>':'')+
      h(t('写入预览|Proposed records'))+'<pre>'+E(recordsText)+'</pre>'
    status.textContent=changed?t('草稿已就绪，应用后请重算。|Draft ready. Re-run after applying.'):t('尚未修改|No changes')
    save.disabled=!changed||review&&!ack
   }catch(err){error(err.message)}
 }

 function update(el){
   if(!d||ask||busy)return
   if(el.closest('.fe-ack')){ack=el.checked;refresh();return}
   ack=false
   if(el.dataset.pt!=null){
    const [i,j]=el.dataset.pt.split('.').map(Number)
    if(!d.points.length)d.points.push(Array(time?3:2).fill(''))
    d.points[i][j]=el.value
    refresh();return
   }
   const field=el.dataset.k
   if(!field)return
   const [k,i]=field.split('.'),v=el.type==='checkbox'?el.checked:el.value
   if(i!=null)d[k][+i]=v;else d[k]=k==='external'?v==='file':v
   if(k==='standard'&&v===false&&d.p.some(x=>!x)){
    const size=book.sizes(d.shape)[+d.code-1]
    if(size)d.p=size.slice(1).map(fmt)
   }
   if(['type','external','standard'].includes(k))draw();else refresh()
 }
 function addPoint(where){
   if(d.points.length>=10000)throw Error(t('超过 10000 点，请使用原表。|More than 10000 points. Use the source table.'))
   d.points.splice(where,0,Array(time?3:2).fill(''))
   at=where;ack=false;rows(true);refresh()
 }
 function usePairs(raw){
   const v=importPairs(raw,time,en),draft={...d,points:v.points,type:v.type||d.type}
   pointsFor(draft,t);d=draft;at=0;ack=false;draw()
 }
 function pointText(values){return values.map(v=>v.txt.filter(Boolean).join('\t')).join('\r\n')+'\r\n'}
 async function io(op,copy=false){
  busy=true;lock(true)
  try{
   const details={op,series:time}
   if(op==='write'){
    if(copy)must(externalDraft&&base===source&&!running,t('工程已改变，请重新打开。|Project changed. Reopen the editor.'))
    const values=copy?book.preview(d).values:pointsFor(d,t)
    details.text=(time?'':d.type+'\r\n')+pointText(values)
   }
   const data=await api('editor7',details)
   if(data==null||!root.isConnected)return
   if(copy&&op==='read'){
    const next={...d,external:false,points:importPairs(data,true,en).points}
    must(next.points.every(r=>r.some(v=>v.trim())),t('文件中有空数据行，请先核对。|Check empty data rows in the file.'))
    book.preview(next)
    externalDraft=d;d=next;at=0;ack=false;draw();q('.fe-form').scrollTop=0
    return
   }
   if(copy&&op==='write'){
    const next={...externalDraft,path:data}
    try{book.preview(next)}catch(x){throw Error(t('副本已保存，路径未关联。|Copy saved but not linked. ')+x.message)}
    d=next;externalDraft=null;at=0;ack=false;draw();q('.fe-form').scrollTop=0
    q('.fe-status').textContent=t('新文件已保存。核对草稿路径后写入模型，取消不会删除副本。|Copy saved. Review the path and apply to the model. Cancelling keeps the file.')
    return
   }
   if(op==='series'){d.path=data;ack=false;draw()}
   if(op==='read')usePairs(data)
   if(op==='write')q('.fe-status').textContent=t('数据已另存到新文件。|Data saved to a new file.')
  }finally{busy=false;lock(false)}
 }
 async function act(b){
   if(!b||b.disabled||busy)return
   const a=b.dataset.act
   if(ask){
    const f=ask;ask=null;lock(false);q('.fe-ask').hidden=true
    if(a==='discard')f()
    return
   }
   if(a==='close')return discard(close)
   if(a==='table')return launch(()=>{dataTab(section);if(typeof activeView!=='undefined'&&d?.original){
     const index=Inp.parse(base).rows(section).findIndex(r=>match(r[0],d.original))
     if(index>=0)activeView?.goto?.(section,index,true)
   }})
   if(a==='new')return discard(()=>begin(''))
   if(!d)return
   if(a==='reset')return discard(()=>begin(d.original||(!series?d.id:'')))
   if(a==='dup')return begin('',true)
   if(a==='settings')return launch(()=>Flow7Options.open('INFILTRATION'))
   if(a==='channel')return launch(()=>Flow7Channel.open(d.p[0]))
   if(a==='shape')return launch(()=>open('CURVES',d.p[1]||''))
   if(a==='arch')return launch(()=>Flow7Arch.open(d.id))
   if(a==='apply'){
    must(!running&&base===source,t('工程已改变，请重新打开。|Project changed. Reopen the editor.'))
    if(q('[data-act=apply]').disabled)return
    const updated=book.write(d)
    if(updated===base)return error(t('没有需要写入的改动。|No changes to write.'))
    close();edit(updated,true);return
   }
   if(b.dataset.shape){
    if(d.shape===b.dataset.shape)return
    Object.assign(d,book.sectionValues(b.dataset.shape));ack=false;draw();return
   }
   if(a==='description')return description(q('[data-k=notes]'),d.id,en)
   if(a==='editCopy'&&time&&d.external)return io('read',true)
   if(a==='saveLink'&&externalDraft)return io('write',true)
   if(a==='cancelCopy'&&externalDraft){
    d=externalDraft;externalDraft=null;at=0;ack=false;draw();q('.fe-form').scrollTop=0
    return
   }
   if(a==='browse')return io('series')
   if(a==='load')return io('read')
   if(a==='export')return io('write')
   if(a==='figure'){
    const {values}=book.preview(d),svgElement=q('.fe-art svg')?.cloneNode(true)
    must(svgElement&&values?.length,t('先补齐有效点表。|Complete the point table first.'))
    const view=svgElement.viewBox.baseVal
    svgElement.setAttribute('width',String(view.width*3));svgElement.setAttribute('height',String(view.height*3))
    const labels=axes(d,book,t),rows=[labels,...values.map(v=>v.txt.slice())]
    const title=d.id+' · '+(time?t('时间序列|Time series'):d.type)+' · '+graphLabels(d,book,t).join(' → ')
    return window.Flow7Figures.preview({title,rows:()=>rows,root,svgElement,call:api})
   }
   if(a==='zoom'){
    must(q('.fe-art svg'),t('先补齐有效点表。|Complete the point table first.'))
    const dialog=document.createElement('dialog');dialog.className='fe-zoom'
    dialog.innerHTML=q('.fe-art').innerHTML+btn('return','返回|Back')
    root.append(dialog);dialog.onclose=()=>dialog.remove()
    dialog.querySelector('[data-act="return"]').onclick=()=>dialog.close()
    dialog.showModal();return
   }
   if(a==='input'){q('.fe-paste').hidden=false;q('.fe-paste textarea').focus();return}
   if(a==='back'){q('.fe-paste').hidden=true;return}
   if(a==='use')return usePairs(q('.fe-paste textarea').value)
   if(a==='append')return addPoint(d.points.length)
   if(a==='insert')return addPoint(at)
   if(a==='del'){d.points.splice(at,1);ack=false;rows(true);refresh();return}
   if(['prev','next'].includes(a)){at=(Math.floor(at/100)+(a==='prev'?-1:1))*100;rows(true);return}
 }
 root.addEventListener('focusin',e=>{
  if(!e.target.dataset.pt)return
  at=+e.target.dataset.pt.split('.')[0]
  for(const r of all('.fe-list .fe-on'))r.classList.remove('fe-on')
  e.target.closest('tr').classList.add('fe-on')
 })
 root.addEventListener('input',e=>{
   if(e.target.matches('input[type=text],textarea[data-k]'))update(e.target)
 })
 root.addEventListener('change',e=>{
   const el=e.target
   if(el.id==='fe7-target'){
    const id=el.value;el.value=d?.original||(!series&&d?d.id:'')
    discard(()=>begin(id))
   }else if(el.matches('select,input[type=checkbox]'))update(el)
 })
 root.addEventListener('keydown',e=>{
  e.stopPropagation()
  if(e.ctrlKey&&['n','o','s','enter'].includes(e.key.toLowerCase()))e.preventDefault()
  if(e.key==='Enter'&&!e.isComposing&&e.target.dataset.pt){
    e.preventDefault()
    try{
     const [i,j]=e.target.dataset.pt.split('.').map(Number),next=i+(e.shiftKey?-1:1)
     if(next<0)return
     if(next>=d.points.length)addPoint(d.points.length)
     else if(!q('[data-pt="'+next+'.'+j+'"]')){at=next;rows()}
     q('[data-pt="'+next+'.'+j+'"]')?.focus()
    }catch(x){error(x.message)}
  }
 })
 root.onclick=e=>act(e.target.closest('button')).catch(x=>error(x.message))
 root.oncancel=e=>{if(e.target===root){e.preventDefault();if(!busy){if(ask)q('[data-act=keep]').click();else discard(close)}}}
 document.body.append(root)
 root.showModal()
 begin(title?'':selected?ids.find(x=>match(x,selected))||'':ids[0]||'')
 return true
}
// The pop-up edits its own buffer. OK only changes the inline field, never the INP.
function description(target,id,en=false){
 const owner=target?.closest('dialog[open]')
 if(!owner||owner.querySelector('#note72'))return false
 const t=tr(en),box=document.createElement('dialog'),initial=target.value
 box.id='note72';box.setAttribute('aria-labelledby','nt72-name')
 const button=(name,label)=>'<button type="button" data-note-action="'+name+'">'+t(label)+'</button>'
 box.innerHTML='<h3 id="nt72-name">'+t('编辑说明|Edit description')+(id?' · '+E(id):'')+'</h3>'+
  '<p>'+t('每行写成一条注释。确定先更新表单，应用后才写入工程。|Each line becomes a comment. OK updates the form. Apply the form to update the project.')+'</p>'+
  '<textarea rows="9" aria-labelledby="nt72-name" spellcheck="true"></textarea><p role="status"></p><div>'+
  button('reset','恢复原文|Restore')+button('clear','清空|Clear')+'<span></span>'+button('cancel','取消|Cancel')+button('ok','确定|OK')+'</div>'
 const text=box.querySelector('textarea'),ok=box.querySelector('[data-note-action=ok]'),msg=box.querySelector('[role=status]')
 text.value=initial
 const check=()=>{
  const values=text.value.split('\n'),bad=values.findIndex(v=>size(v)>940||/[\x00-\x08\x0b-\x1f]/.test(v))
  ok.disabled=bad>=0;msg.classList.toggle('invalid',ok.disabled)
  msg.textContent=bad>=0?t('第 |Line ')+(bad+1)+t(' 行不合规。每行最多 940 字节，请移除控制字符。| exceeds 940 bytes or contains control characters.'):
    (text.value?values.length:0)+t(' 行| lines')+' · '+size(text.value)+t(' 字节| bytes')
 }
 const finish=()=>{box.close();box.remove()}
 box.oncancel=ev=>{ev.preventDefault();ev.stopPropagation();finish()}
 box.oninput=ev=>{ev.stopPropagation();check()}
 box.onclick=ev=>{
  ev.stopPropagation()
  const act=ev.target.closest('button')?.dataset.noteAction
  if(act==='cancel')return finish()
  if(act==='ok'){
   check();if(ok.disabled)return
   const final=text.value
   finish()
   if(target.isConnected&&initial!==final){target.value=final;target.dispatchEvent(new Event('input',{bubbles:true}))}
  }else if(act==='reset'||act==='clear'){text.value=act==='reset'?initial:'';check();text.focus()}
 }
 owner.append(box);check();box.showModal();text.focus()
 return true
}
return Object.freeze({open,description,header,create,shapes:Object.freeze(Object.keys(shapeNames)),types:Object.freeze(Object.keys(types)),importPairs})
})()
