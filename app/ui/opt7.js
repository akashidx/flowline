/* SWMM 5.1.010 simulation settings.
 * See reference/options7.md for the default probes and unsupported options.
 * Only changed tokens are patched. A blank row is not a default override.
 */
;window.Flow7Options=(()=>{
'use strict'
const opts={
 GENERAL:['常规','General'],DATES:['日期','Dates'],STEPS:['时间步长','Time steps'],
 DYNAMIC:['动态波','Dynamic wave'],FILES:['接口文件','Files']
}
const kinds={
 RAINFALL:['降雨','Rainfall','rainfall.dat','供外部雨量站复用的二进制接口，不接受站点 CSV。','Binary rainfall interface, not an ordinary gage CSV.'],
 RUNOFF:['地表径流','Runoff','runoff.dat','复用地表径流。核对分区顺序、单位、水质变量和计算期。','Reuse runoff. Check subcatchment order, units, pollutants and dates.'],
 HOTSTART:['热启动','Hot start','state.hsf','读取初始状态或保存末态。核对原工程对象和水力参数。','Load an initial state or save the final state. Verify model objects and hydraulics.'],
 RDII:['雨致入流','RDII','rdii.dat','USE 可接入 RDII 序列。SAVE 需有单位线及接收节点。','USE an RDII interface. SAVE requires unit hydrographs and receiving nodes.'],
 INFLOWS:['上游入流','Inflow routing','inflows.dat','读取水力接口文本。上游出口编号需匹配本工程节点。','Read routing text. Match upstream outlet IDs to receiving nodes.'],
 OUTFLOWS:['下游出流','Outflow routing','outflows.dat','保存出口流量和污染物浓度文本，可用于接口文件合并。','Save routing text with outlet flows and concentrations for downstream use.']
}
const general=['IGNORE_RAINFALL','IGNORE_SNOWMELT','IGNORE_GROUNDWATER','IGNORE_RDII','IGNORE_ROUTING','IGNORE_QUALITY']
const switches=['ALLOW_PONDING','INPUT','CONTROLS','SKIP_STEADY_STATE']
const reportKeys=['INPUT','CONTROLS']
const sections={OPTIONS:'OPTIONS',OPTION:'OPTIONS',REPORT:'REPORT',FILE:'FILES',FILES:'FILES'}
const steps=['WET_STEP','DRY_STEP','REPORT_STEP']
const legacy=['SLOPE_WEIGHTING','COMPATIBILITY']
const entries={}
// The third entry is the omitted INP value in this engine, not a project template.
function define(tab,rows){
 for(const [k,z,e,def,type,values] of rows)entries[k]={key:k,tab,z,e,def,type,values,section:reportKeys.includes(k)?'REPORT':'OPTIONS'}
}
define('GENERAL',[
 ['FLOW_UNITS','流量单位','Flow units','CFS','choice',['CFS','GPM','MGD','CMS','LPS','MLD']],
 ['INFILTRATION','入渗模型','Infiltration','HORTON','choice',['HORTON','MODIFIED_HORTON','GREEN_AMPT','MODIFIED_GREEN_AMPT','CURVE_NUMBER']],
 ['FLOW_ROUTING','水力演算方法','Flow routing','KINWAVE','choice',['STEADY','KINWAVE','DYNWAVE']],
 ['LINK_OFFSETS','管端偏移定义','Link offsets','DEPTH','choice',['DEPTH','ELEVATION']],
 ['IGNORE_RAINFALL','降雨与径流','Rainfall & runoff','NO','ignore'],
 ['IGNORE_SNOWMELT','融雪','Snowmelt','NO','ignore'],
 ['IGNORE_GROUNDWATER','地下水','Groundwater','NO','ignore'],
 ['IGNORE_RDII','雨致入渗与入流','Rain-dependent I/I','NO','ignore'],
 ['IGNORE_ROUTING','水力演算','Flow routing','NO','ignore'],
 ['IGNORE_QUALITY','水质','Water quality','NO','ignore'],
 ['MIN_SLOPE','最小管道坡度','Minimum conduit slope','0','slope'],
 ['ALLOW_PONDING','允许地面积水','Allow ponding','NO','flag'],
 ['INPUT','输入汇总','Input summary','NO','flag'],
 ['CONTROLS','记录控制动作','Report control actions','NO','flag']
])
define('DATES',[
 ['START_DATE','模拟起始日期','Start date','01/01/2004','date'],
 ['START_TIME','模拟起始时刻','Start time','00:00:00','clock'],
 ['REPORT_START_DATE','报告起始日期','Reporting date','','date'],
 ['REPORT_START_TIME','报告起始时刻','Reporting time','','clock'],
 ['END_DATE','模拟结束日期','End date','01/01/2004','date'],
 ['END_TIME','模拟结束时刻','End time','00:00:00','clock'],
 ['SWEEP_START','清扫季开始','Sweeping from','01/01','annual'],
 ['SWEEP_END','清扫季结束','Sweeping until','12/31','annual'],
 ['DRY_DAYS','前期干旱天数','Antecedent dry days','0','number']
])
define('STEPS',[
 ['REPORT_STEP','报告保存间隔','Report interval','00:15:00','duration'],
 ['WET_STEP','湿天径流步长','Wet-weather runoff','00:05:00','duration'],
 ['DRY_STEP','干天径流步长','Dry-weather runoff','01:00:00','duration'],
 ['ROUTING_STEP','水力演算步长','Routing step','300','seconds'],
 ['SKIP_STEADY_STATE','跳过稳定流时段','Skip steady flow periods','NO','flag'],
 ['SYS_FLOW_TOL','系统流量容差','System flow tolerance','5','number'],
 ['LAT_FLOW_TOL','侧向流量容差','Lateral flow tolerance','5','number']
])
define('DYNAMIC',[
 ['INERTIAL_DAMPING','惯性项','Inertial terms','FULL','choice',['NONE','PARTIAL','FULL']],
 ['NORMAL_FLOW_LIMITED','正常流限制判据','Normal flow criterion','BOTH','choice',['SLOPE','FROUDE','BOTH']],
 ['FORCE_MAIN_EQUATION','压力管摩阻方程','Force main equation','H-W','choice',['H-W','D-W']],
 ['VARIABLE_STEP','变步长安全系数','Variable step factor','0','factor'],
 ['MINIMUM_STEP','最小变步长','Minimum variable step','0.5','number'],
 ['LENGTHENING_STEP','管道延长步长','Lengthening step','0','seconds'],
 ['MIN_SURFAREA','最小节点表面积','Minimum node area','0','number'],
 ['MAX_TRIALS','每步最多迭代次数','Maximum trials per step','0','integer'],
 ['HEAD_TOLERANCE','水头收敛容差','Head tolerance','0','number'],
 ['THREADS','请求线程数','Requested threads','0','integer'],
 ['SLOPE_WEIGHTING','坡度加权','Slope weighting','YES','flag'],
 ['COMPATIBILITY','兼容权重','Compatibility','4','choice',['3','4','5']]
])
const labels={
 CFS:['立方英尺/秒','ft³/s'],GPM:['美加仑/分','US gal/min'],MGD:['百万美加仑/日','million US gal/d'],
 CMS:['立方米/秒','m³/s'],LPS:['升/秒','L/s'],MLD:['百万升/日','million L/d'],
 HORTON:['霍顿','Horton'],MODIFIED_HORTON:['修正霍顿','Modified Horton'],GREEN_AMPT:['格林–安普特','Green–Ampt'],
 MODIFIED_GREEN_AMPT:['修正格林–安普特','Modified Green–Ampt'],CURVE_NUMBER:['曲线数法','Curve number'],
 STEADY:['恒定流','Steady flow'],KINWAVE:['运动波','Kinematic wave'],DYNWAVE:['动态波','Dynamic wave'],
 DEPTH:['相对井底深度','Depth above invert'],ELEVATION:['绝对高程','Absolute elevation'],
 NONE:['保留','Keep'],PARTIAL:['部分阻尼','Dampen'],FULL:['忽略惯性','Ignore inertia'],
 SLOPE:['水面坡度','Water surface slope'],FROUDE:['弗劳德数','Froude number'],BOTH:['任一条件','Either criterion'],
 'H-W':['海曾–威廉斯','Hazen–Williams'],'D-W':['达西–魏斯巴赫','Darcy–Weisbach']
}
const has=(o,k)=>Object.prototype.hasOwnProperty.call(o,k)
const str=x=>String(x??''),trim=x=>str(x).trim(),up=x=>trim(x).toUpperCase()
const encode=x=>str(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const finite=v=>/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(trim(v))&&Number.isFinite(Number(v))
const bytes=s=>new TextEncoder().encode(s).length
const safe=(s,en)=>{if(!s)throw Error(en)}
const pad=x=>str(x).padStart(2,'0')
const padclock=n=>[Math.floor(n/3600),Math.floor(n%3600/60),Math.floor(n%60)].map(pad).join(':')
const numeric=n=>Number.isFinite(n)?String(+n.toPrecision(13)):''
const choices=(mode,kind)=>kind==='INFLOWS'?mode==='USE':kind==='OUTFLOWS'?mode==='SAVE':['USE','SAVE'].includes(mode)
const routeAlias={NF:'STEADY',KW:'KINWAVE',EKW:'KINWAVE',XKINWAVE:'KINWAVE',DW:'DYNWAVE',NONE:'NONE'}
const top=k=>has(entries,k)?entries[k].tab:has(opts,k)?k:has(kinds,k)?'FILES':({
 OPTIONS:'GENERAL',TIME:'STEPS',TIME_STEPS:'STEPS',TIMESTEPS:'STEPS',SCHEDULE:'DATES',
 ROUTING:'STEPS',DYNWAVE:'DYNAMIC',DYNAMIC_WAVE:'DYNAMIC',EVENTS:'DATES',EVENT:'DATES',
 REPORT:'GENERAL',INTERFACE:'FILES',FILE:'FILES',TEMPDIR:'FILES'
})[k]||'GENERAL'
const monthCodes='JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(' ')
function parseDate(s,annual=false){
 const m=/^(\d{1,2}|[a-zA-Z]{3})[/-](\d{1,2})(?:[/-](\d{4}))?$/.exec(trim(s))
 if(!m||annual===!!m[3])return NaN
 // The 5.1.010 parser appends 1947 for the two sweeping dates.
 const y=annual?1947:+m[3],mo=/^\d+$/.test(m[1])?+m[1]:monthCodes.indexOf(up(m[1]))+1,d=+m[2]
 if(y<100||mo<1||mo>12||d<1)return NaN
 const stamp=Date.UTC(y,mo-1,d)
 return new Date(stamp).getUTCMonth()===mo-1?stamp/1000:NaN
}
function seconds(raw,decimalSeconds=false){
 const s=trim(raw),m=/^(\d+):([0-5]?\d)(?::([0-5]?\d))?$/.exec(s)
 if(m)return +m[1]*3600+ +m[2]*60+ +(m[3]||0)
 if(!finite(s)||+s<0)return NaN
 // Numeric WET/DRY/REPORT are decimal hours. Numeric ROUTING and LENGTHENING are seconds.
 return decimalSeconds?+s:Math.round(+s*3600)
}
function dayParts(raw){
 const n=seconds(raw)
 return Number.isSafeInteger(n)&&n>=0?[String(Math.floor(n/86400)),padclock(n%86400)]:['0',raw]
}
function duration(days,clock){
 if(!/^\d+$/.test(trim(days))||!/^(?:[01]?\d|2[0-3]):[0-5]?\d(?::[0-5]?\d)?$/.test(trim(clock)))return null
 const n=+days*86400+seconds(clock)
 return n>0&&n<=2147483647?padclock(n):null
}
function scan(s){
 const fields=[];let i=0
 while(i<s.length){
  if(/\s/.test(s[i])){i++;continue}
  if(s[i]===';')break
  const start=i,quoted=s[i]==='"'
  if(quoted){
   i=s.indexOf('"',i+1)
   if(i<0)return {fields,invalid:true}
   i++
   if(i<s.length&&!/[\s;]/.test(s[i]))return {fields,invalid:true}
  }else{
   while(i<s.length&&!/[\s;"]/.test(s[i]))i++
   if(s[i]==='"')return {fields,invalid:true}
  }
  fields.push({start,end:i,value:s.slice(start+(quoted?1:0),i-(quoted?1:0)),quoted})
 }
 return {fields,tail:s.slice(i)}
}
function read(text){
 const rows=[],known=new Map(),issues=[],heads={},files=[],used=[],rawData={},blocked=new Set()
 const eol=text.match(/\r\n|\r|\n/)?.[0]||'\n'
 let section='',header=null
 for(const m of text.matchAll(/([^\r\n]*)(\r\n|\n|\r|$)/g)){
  if(!m[0])continue
  const r={raw:m[1],eol:m[2],i:rows.length}
  rows.push(r)
  const h=/^\s*\[([^\]]+)\]/.exec(r.raw)
  if(h){
   if(header)header.end=r.i
   const name=up(h[1]);section=has(sections,name)?sections[name]:['RAINGAGES','LID_USAGE','INFILTRATION','SNOWPACKS','JUNCTIONS','STORAGE','DIVIDERS','CONDUITS','ORIFICES','WEIRS','OUTLETS','AQUIFERS','GROUNDWATER','POLLUTANTS','RDII','SUBCATCHMENTS','TIMESERIES','CONTROLS'].includes(name)?name:''
   if(name==='EVENTS')issues.push({kind:'events',line:r.i})
   if(section==='FILES'&&!/^\s*\[\s*FILES?\s*\]\s*(?:;.*)?$/i.test(r.raw))issues.push({kind:'file',line:r.i})
   header={end:null,start:r.i}
   if(section)heads[section]=header
   continue
  }
  if(!section)continue
  const {fields:f,invalid,tail}=scan(r.raw)
  if(!f.length)continue
  const k=up(f[0].value),a=f.map(x=>x.value)
  if(!['OPTIONS','REPORT','FILES'].includes(section)){
   if(!invalid&&section==='LID_USAGE'&&+a[2]>0&&a[8]&&a[8]!=='*')used.push(a[8])
   if(section==='RAINGAGES')(rawData.gages??=[]).push(a)
   rawData[section]=(rawData[section]||0)+1
   continue
  }
  if(section==='OPTIONS'&&k==='TEMPDIR')issues.push({kind:'temp',line:r.i})
  if(section==='OPTIONS'&&(!has(entries,k)||entries[k].section!=='OPTIONS')&&k!=='TEMPDIR')issues.push({kind:'unknown',line:r.i,label:k})
  Object.assign(r,{f,tail,section})
  if(has(entries,k)&&entries[k].section===section){
   if(invalid||f.length!==2||f[0].quoted||!a[1]){
    blocked.add(k);issues.push({kind:'ambiguous',line:r.i,label:k})
   }
   if(known.has(k)){blocked.add(k);issues.push({kind:'duplicate',line:r.i,label:k})}
   known.set(k,r)
  }
  if(section==='FILES'){
   const mode=up(a[0]),kind=up(a[1])
   if(invalid||f.length!==3||!a[2]||!has(kinds,kind)||!choices(mode,kind)||f[0].quoted||f[1].quoted){
    issues.push({kind:'file',line:r.i,label:kind})
   }else files.push({line:r.i,mode,kind,path:a[2]})
  }
 }
 if(header)header.end=rows.length
 return {rows,known,issues,heads,files,used,rawData,blocked,eol}
}
function patch(book,delta,t){
 const changed=new Map(),insert=new Map(),missing=new Map()
 for(const x of delta){
  const {line,section,fields}=x
  if(line==null){
   const head=book.heads[section]
   const record=fields.join('  ')+book.eol
   if(head){
    let pos=head.end
    while(pos>head.start+1&&!book.rows[pos-1].raw.trim())pos--
    insert.set(pos,(insert.get(pos)||'')+record)
   }else missing.set(section,(missing.get(section)||'')+record)
   continue
  }
  const row=book.rows[line]
  if(!fields){
   const prefix=row.raw.slice(0,row.f[0].start)
   changed.set(line,row.tail?prefix+row.tail+row.eol:'')
   continue
  }
  let next=row.raw
  for(let i=fields.length-1;i>=0;i--){
   const f=row.f[i]
   if(fields[i]==null)continue
   next=next.slice(0,f.start)+fields[i]+next.slice(f.end)
  }
  safe(bytes(next)<=1022||row.raw===next,t('改写后的行过长，请先缩短原文或注释。','The edited line is too long. Shorten the line or its comment.'))
  changed.set(line,next+row.eol)
 }
 const result=[]
 function append(s){
  if(result.length&&result.at(-1)&&!/[\r\n]$/.test(result.at(-1)))result.push(book.eol)
  result.push(s)
 }
 for(let i=0;i<=book.rows.length;i++){
  if(insert.has(i))append(insert.get(i))
  if(i<book.rows.length){
   const part=changed.get(i)??book.rows[i].raw+book.rows[i].eol
   if(part)result.push(part)
  }
 }
 for(const [sec,s] of missing)append((result.length?book.eol:'')+'['+sec+']'+book.eol+s)
 return result.join('')
}

const isUS=value=>['CFS','GPM','MGD'].includes(up(value))
const infilFamily=k=>up(k).replace(/^MODIFIED_/,'')
const pathKey=path=>up(path).replaceAll('\\','/').replace(/\/+/g,'/').replace(/^(?:\.\/)+/,'')
const filename=path=>pathKey(path).split('/').at(-1)
const sameFile=(a,b)=>a&&b&&a.line===b.line&&a.mode===b.mode&&a.kind===b.kind&&a.path===b.path

function create(text,en=false){
 const book=read(text),t=(z,e)=>en?e:z
 const raw=Object.fromEntries(Object.keys(entries).map(k=>[k,book.known.get(k)?.f[1]?.value??null]))
  // Reuse the existing network audit only when switching into a tree-based method.
  // A short-lived cache avoids recalculating the geometry while typing dates.
  let routeCache=null
  function routeCheck(){
   const key=['FLOW_ROUTING','IGNORE_ROUTING','LINK_OFFSETS','FLOW_UNITS'].map(k=>[k,get(k)])
   const stamp=JSON.stringify(key)
   if(routeCache?.stamp===stamp)return routeCache.warning
   let warning=t('恒定流和运动波需复核反坡、环路与分流。请检查管网。','Check adverse slopes, loops and branching for steady or kinematic routing.')
   if(window.Audit?.inspect&&window.Inp?.parse){
    try{
     const original=window.Inp.parse(text)
     const projected={rows:s=>s==='OPTIONS'?key:original.rows(s)}
     const issues=window.Audit.inspect(projected,en?'en':'zh',{geometry:false}).issues
     const hits=issues.filter(x=>x.level==='error'&&['ADVERSE_SLOPE','REGULATOR_SOURCE','OUTLET_COUNT','DIRECTED_LOOP'].includes(x.code))
     warning=hits.length?t('此演算方法与管网存在冲突，请先检查 ','This method conflicts with the network. Check ')+
       hits.slice(0,3).map(x=>x.id+' · '+x.title).join(' / ')+(hits.length>3?' …':''):''
    }catch{/* Keep a generic reminder if the independent network check is unavailable. */}
   }
   routeCache={stamp,warning}
   return warning
  }
 const values={...raw},files=book.files.map(f=>({...f}))
 const get=k=>values[k]??entries[k].def
 const name=k=>en?entries[k].e:entries[k].z
 const dirty=k=>raw[k]!==values[k]
 const fileDirty=()=>files.length!==book.files.length||files.some((f,i)=>!sameFile(f,book.files[i]))
 function set(k,v){
  safe(has(entries,k),'SWMM option')
  safe(!book.blocked.has(k),t('此项重复或格式不明。请先在数据表核对。','Duplicate or ambiguous field. Check the table first.'))
  values[k]=v==null?null:trim(v)
 }
 const reset=k=>set(k,null)
 function restore(tab){
  for(const [k,spec] of Object.entries(entries))if(!tab||spec.tab===tab)values[k]=raw[k]
  if(!tab||tab==='FILES')files.splice(0,files.length,...book.files.map(f=>({...f})))
 }
 function addFile(kind='HOTSTART',mode=kind==='OUTFLOWS'?'SAVE':'USE',path=''){
  safe(has(kinds,kind)&&choices(mode,kind),t('接口类型与读写方向不符。','Incorrect direction for this file type.'))
  const row={line:null,mode,kind,path}
  files.push(row)
  return row
 }
 function analyze(){
  const delta=[],warnings=[],errors=[],risks=[]
  const tabsChanged=new Set(Object.keys(entries).filter(dirty).map(k=>entries[k].tab))
  const err=(key,msg)=>errors.push({key,msg})
  const warn=(key,msg)=>warnings.push({key,msg})
  const risk=(key,msg)=>risks.push({key,msg})
  const dateEdit=tabsChanged.has('DATES'),timeEdit=dateEdit||tabsChanged.has('STEPS')
  const counts=book.rawData
  const us=isUS(get('FLOW_UNITS')),route=up(get('FLOW_ROUTING'))
  // Legacy NONE sets IgnoreRouting while reading this line. A later IGNORE_ROUTING can reset it.
  const laterEnabled=values.IGNORE_ROUTING!==null&&(book.known.get('IGNORE_ROUTING')?.i??Infinity)>(book.known.get('FLOW_ROUTING')?.i??Infinity)
  const active=up(get('IGNORE_ROUTING'))!=='YES'&&(route!=='NONE'||laterEnabled)
  const dynamic=active&&['DYNWAVE','DW'].includes(route)
  for(const x of book.issues){
   const place='L'+(x.line+1)+' · '
   if(x.kind==='file')(fileDirty()?err:warn)('FILES',place+t('该接口写法不会被改写。先在原文核对。','Unsupported file directive. Review it in the source first.'))
   if(x.kind==='temp')warn('FILES',place+t('保留 TEMPDIR 原文。桌面运行使用隔离目录。','TEMPDIR is preserved. Desktop runs use isolated folders.'))
   if(x.kind==='events')warn('DATES',place+t('[EVENTS] 不受本版支持，运行前请在原文处理。','[EVENTS] is unsupported. Review the source before running.'))
   if(x.kind==='unknown')warn('GENERAL',place+x.label+t(' 不在 5.1.010 选项表内，保留原文。',' is outside the 5.1.010 option list. Left unchanged.'))
   if(['duplicate','ambiguous'].includes(x.kind))warn(x.label,place+x.label+t(' 重复或不完整，暂时锁定。',' is duplicated or malformed. Left locked.'))
  }
  for(const [k,spec] of Object.entries(entries)){
   const type=spec.type,v=trim(get(k)),row=book.known.get(k)
   if(dirty(k)){
    if(book.blocked.has(k)){err(k,t('原文中此设置有歧义。','Ambiguous original setting.'));continue}
    const val=values[k]
    delta.push({key:k,section:spec.section,line:row?.i,before:raw[k],after:val,fields:val===null?null:[row?null:k,val]})
   }
   if(book.blocked.has(k))continue
   if(!v&&values[k]===null)continue
   let ok=false,expected=''
   if(type==='choice'){
    ok=spec.values.includes(up(v))
    if(!ok&&!dirty(k)&&((k==='FLOW_ROUTING'&&has(routeAlias,up(v)))||(k==='NORMAL_FLOW_LIMITED'&&['YES','NO'].includes(up(v))))){
     warn(k,k+t(' 为旧式写法，未修改时原样保留。',' uses legacy syntax. Preserved unless edited.'))
     ok=true
    }
   }else if(type==='flag'||type==='ignore')ok=['YES','NO'].includes(up(v))
   else if(type==='date'||type==='annual'){
    ok=Number.isFinite(parseDate(v,type==='annual'))
    expected=type==='annual'?t('MM/DD，按平年','MM/DD, non-leap year'):'MM/DD/YYYY'
   }else if(type==='duration'||type==='clock'){
    const x=seconds(v)
    ok=Number.isFinite(x)&&(type==='duration'?x>0&&x<=2147483647:x>=0&&x<=86400)
    expected=type==='duration'?t('正数时长，精确到秒','Positive duration in whole seconds'):'hh:mm:ss'
   }else if(type==='seconds'){
    const x=seconds(v,true)
    ok=Number.isFinite(x)&&x<=2147483647&&x>=(k==='ROUTING_STEP'?0.001:0)
    expected=k==='ROUTING_STEP'?'≥ 0.001 s':'≥ 0 s'
   }else{
    ok=finite(v)&&+v>=0
    expected='≥ 0'
    if(type==='integer'){ok=ok&&/^\d+$/.test(v)&&+v<=2147483647;expected=t('非负整数','Non-negative integer')}
    if(type==='slope'){ok=ok&&+v<100;expected='0 ≤ % < 100'}
    if(type==='factor'){ok=ok&&+v<=2;expected='0–200%'}
   }
   if(!ok){
    const strict=dirty(k)||timeEdit&&['date','duration','clock'].includes(type)||timeEdit&&k==='ROUTING_STEP'
    ;(strict?err:warn)(k,name(k)+' · '+(expected||t('值不在本版选项中','Value outside available choices')))
   }
  }
  if(dirty('FLOW_UNITS')&&up(raw.FLOW_UNITS??entries.FLOW_UNITS.def)!==up(get('FLOW_UNITS'))){
   risk('FLOW_UNITS',isUS(raw.FLOW_UNITS??entries.FLOW_UNITS.def)!==us?
    t('跨公英制只改变数值解释，面积、高程、降雨和流量等不会自动换算。','Switching unit systems reinterprets values. Areas, levels, rainfall and flows are not converted.'):
    t('流量单位已改变，入流、曲线等数值不会自动换算。','The flow unit changed. Inflow and curve values are not converted.'))
  }
  if(dirty('LINK_OFFSETS')&&up(raw.LINK_OFFSETS??'DEPTH')!==up(get('LINK_OFFSETS'))&&
    ['CONDUITS','WEIRS','ORIFICES','OUTLETS'].some(k=>counts[k]))risk('LINK_OFFSETS',t('管端偏移定义改变。既有高程和偏移值仍为原数值。','The offset convention changed. Existing heights and offsets keep their numbers.'))
  if(dirty('INFILTRATION')&&counts.INFILTRATION&&infilFamily(raw.INFILTRATION??'HORTON')!==infilFamily(get('INFILTRATION')))
    risk('INFILTRATION',t('入渗参数含义已改变。运行前逐区核对 [INFILTRATION]。','Infiltration fields changed meaning. Review [INFILTRATION] for each subcatchment before running.'))
  if(dirty('FORCE_MAIN_EQUATION')&&counts.CONDUITS&&up(raw.FORCE_MAIN_EQUATION??'H-W')!==up(get('FORCE_MAIN_EQUATION')))
    risk('FORCE_MAIN_EQUATION',t('有压管摩阻参数的含义改变，请核对压力管断面。','Review force-main roughness. The equation changes its meaning.'))
  if(!active)warn('IGNORE_ROUTING',t('水力演算未启用，不能据此判断管网水位、溢流或水质输移。','Routing is off. Do not infer network levels, flooding or quality routing.'))
  if(route==='NONE'&&up(get('IGNORE_ROUTING'))==='NO')warn('FLOW_ROUTING',t('旧式 NONE 与过程开关的效果受行序影响。请改用明确的演算方法和开关。','Legacy NONE and the process switch depend on line order. Choose an explicit method and switch.'))
  if(up(get('IGNORE_RAINFALL'))==='YES')warn('IGNORE_RAINFALL',t('降雨径流已关闭，其他入流仍可能存在。','Rainfall/runoff is off. Other inflows may still exist.'))
  if(up(get('CONTROLS'))==='YES'&&!counts.CONTROLS)warn('CONTROLS',t('当前没有可记录的控制规则。','The project has no control rules to log.'))
  if(up(get('IGNORE_QUALITY'))==='YES'&&counts.POLLUTANTS)warn('IGNORE_QUALITY',t('已有污染物，本次禁用水质计算。','Water quality is off despite defined pollutants.'))
  const startsAt=parseDate(get('START_DATE'))+seconds(get('START_TIME'))
  const endsAt=parseDate(get('END_DATE'))+seconds(get('END_TIME'))
  if(active&&!dynamic&&['FLOW_ROUTING','LINK_OFFSETS','IGNORE_ROUTING'].some(dirty)){
   const problem=routeCheck()
   if(problem)warn('FLOW_ROUTING',problem)
  }
  const reportDate=!!get('REPORT_START_DATE'),reportTime=!!get('REPORT_START_TIME')
  const report=reportDate&&reportTime?parseDate(get('REPORT_START_DATE'))+seconds(get('REPORT_START_TIME')):startsAt
  const T=endsAt-startsAt,routing=seconds(get('ROUTING_STEP'),true)
  const effectiveReport=Math.max(startsAt,report),span=endsAt-effectiveReport
  const wet=seconds(get('WET_STEP')),dry=seconds(get('DRY_STEP')),saved=seconds(get('REPORT_STEP'))
  if(reportDate!==reportTime){
   const partial=dirty('REPORT_START_DATE')||dirty('REPORT_START_TIME')
   ;(partial?err:warn)('REPORT_START_DATE',t('报告日期和时刻应成对填写，或同时保持缺省。','Specify both report date and time, or leave both at engine defaults.'))
  }
  if(T<=0)(timeEdit?err:warn)('END_DATE',t('结束时刻必须晚于模拟开始。','End must be later than start.'))
  else if(span<=0)(timeEdit?err:warn)('REPORT_START_DATE',t('起报时刻必须早于结束。','Reporting must start before the end.'))
  if(report<startsAt)warn('REPORT_START_DATE',t('起报早于模拟，引擎按模拟开始截齐。','Earlier report start is clipped to the simulation start.'))
  if(saved>T&&T>0)warn('REPORT_STEP',t('报告间隔大于计算期，引擎会缩短间隔。','The report interval exceeds the run and will be shortened.'))
  if(routing>Math.min(saved,T)&&T>0)(timeEdit?err:warn)('REPORT_STEP',t('有效报告间隔不得短于水力步长。','Effective report interval must not be shorter than routing step.'))
  if(wet>dry)warn('DRY_STEP',t('干天步长较短，引擎会调至湿天步长。','Dry step will be raised to the wet step.'))
  if(routing>wet)warn('ROUTING_STEP',t('水力步长会被引擎限制到湿天步长。','The solver limits the routing step to the wet step.'))
  if((counts.gages||[]).some(a=>seconds(a[2])<wet)&&up(get('IGNORE_RAINFALL'))==='NO')warn('WET_STEP',t('雨量计间隔较短，实际湿天步长可能缩小。','A shorter gage interval can reduce the effective wet step.'))
  if(span>0&&span<=saved)warn('REPORT_STEP',t('末段较短，可能没有足够的保存点。请核对实际 OUT 时刻。','The remaining period may give few or no saved points. Check OUT times.'))
  if(dynamic&&+get('VARIABLE_STEP')>0){
   if(+get('MINIMUM_STEP')>routing||+get('MINIMUM_STEP')<.001)warn('MINIMUM_STEP',t('引擎将最小变步长限制在 0.001 秒与水力步长之间。','Minimum variable step is clipped between 0.001 s and the routing step.'))
   if(+get('VARIABLE_STEP')>1)warn('VARIABLE_STEP',t('系数大于 100%，请核查稳定性。','Factor above 100%. Check numerical stability.'))
  }
  if(!dynamic&&tabsChanged.has('DYNAMIC'))warn('DYNAMIC',t('当前未使用动态波。专用设置只保存到模型。','Dynamic wave is inactive. Its settings are stored for later.'))
  if(get('SKIP_STEADY_STATE').toUpperCase()==='YES')warn('SKIP_STEADY_STATE',t('跳过稳定时段可能降低精度。','Skipping steady periods can reduce accuracy.'))
  if((counts.TIMESERIES||counts.RAINGAGES)&&dateEdit)warn('START_DATE',t('改日期不会移动降雨、温度和入流序列。请核对覆盖期。','Changing dates does not move rain, temperature or inflow series. Check coverage.'))
  const byLine=new Map(book.files.map(f=>[f.line,f])),seen=new Set(),outNames=new Set(book.used.map(filename)),seenPaths=new Map(),inputNames=new Set(files.filter(x=>x.mode==='USE').map(x=>filename(x.path)))
  const invalidFile=fileDirty()?err:warn
  for(const row of files){
   const {line,kind,mode}=row,original=byLine.get(line),path=trim(row.path)
   const updated=!sameFile(original,row),save=mode==='SAVE'
   if(line!=null&&(!original||files.filter(f=>f.line===line).length>1)){err('FILES',t('接口来源行不唯一。','Ambiguous interface row.'));continue}
   if(!has(kinds,kind)||!choices(mode,kind)){
    err('FILES',t('接口方向不受支持。','Direction not supported for this interface.'));continue
   }
   const slot=kind==='HOTSTART'?mode+kind:kind
   if(seen.has(slot))invalidFile('FILES',kind+t(' 重复。只有热启动可同时读取和保存。',' is duplicated. Only hot starts allow USE and SAVE together.'))
   seen.add(slot)
   if(!path||/["\x00-\x1f*?<>|]/.test(path)||updated&&path.includes(';')||bytes(path)>258){
    invalidFile('FILES',kind+t(' 需要有效文件名，限 258 字节，不含引号或分号。',' requires a filename of at most 258 bytes without quotes or semicolons.'))
   }else{
    const token=pathKey(path),base=filename(path)
    if(seenPaths.has(token))invalidFile('FILES',kind+' / '+seenPaths.get(token)+t(' 指向同一文件。',' refer to the same file.'))
    seenPaths.set(token,kind)
    if(save){
     if(outNames.has(base))invalidFile('FILES',kind+t(' 与另一份输出重名。',' duplicates another output name.'))
     if(inputNames.has(base))invalidFile('FILES',kind+t(' 与输入文件同名。另填一个输出名。',' matches an input filename. Choose a different output name.'))
     outNames.add(base)
     if(updated&&(!/^[^\\/:]+[.](?:dat|txt|hsf|hot|rif|bin|int|ifc|rdi|rdii)$/i.test(path)||/^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\s*\./i.test(path)))
      err('FILES',kind+t(' 请使用普通文件名，如 out.dat 或 state.hsf，不要填写目录。',' Enter a filename only, such as out.dat or state.hsf.'))
    }
   }
   if(updated){
    const next=[mode,kind,'"'+path+'"']
    const fields=!original?next:[mode===original.mode?null:mode,kind===original.kind?null:kind,path===original.path?null:next[2]]
    delta.push({key:'FILES',section:'FILES',line,before:original?[original.mode,original.kind,original.path].join(' '):null,after:next.join(' '),fields})
   }
  }
  for(const row of book.files)if(!files.some(x=>x.line===row.line))
   delta.push({key:'FILES',section:'FILES',line:row.line,before:[row.mode,row.kind,row.path].join(' '),after:null,fields:null})
  if(files.some(r=>r.mode==='USE')&&fileDirty())warn('FILES',t('已检查引用写法。时间、节点、变量和二进制兼容性需在运行时复核。','Only references checked. Verify dates, IDs, variables and binary compatibility when running.'))
  if(files.some(r=>r.mode==='USE'&&r.kind==='RUNOFF')&&(fileDirty()||tabsChanged.has('GENERAL')))risk('FILES',t('复用径流文件会绕过本次地表径流重算。','Reusing runoff bypasses new surface runoff calculations.'))
  return {delta,errors,warnings,risks,us,active,dynamic,routing,wet,dry,saved,span,duration:T,report:effectiveReport,startsAt,endsAt}
 }
 function write(){
  const result=analyze()
  safe(!result.errors.length,result.errors[0]?.msg)
  return patch(book,result.delta,t)
 }
 return {get,set,reset,restore,files,addFile,values,raw,name,dirty,analyze,write,blocked:book.blocked,counts:book.rawData}
}

function open(tab='GENERAL'){
 if(document.getElementById('opt7')||document.querySelector('dialog[open]')||running)return false
 document.activeElement?.blur()
 const base=source,en=lang==='en',t=(a,b)=>en?b:a,db=create(base,en)
 const root=document.createElement('dialog')
 root.id='opt7';root.setAttribute('aria-labelledby','o7-title')
 const q=s=>root.querySelector(s),all=s=>Array.from(root.querySelectorAll(s)),e=encode
 const text=(k)=>db.name(k),get=k=>db.get(k),label=k=>has(labels,k)?labels[k][+en]+' · '+k:k
 const btn=(act,txt,extra='',style='')=>'<button type="button" data-do="'+act+'" class="o7-button '+style+'" '+extra+'>'+e(txt)+'</button>'
 const title=(s,a='')=>'<div class="o7-section"><h3>'+e(s)+'</h3>'+a+'</div>'
 const info=(s,cls='')=>'<div class="o7-note '+cls+'">'+e(s)+'</div>'
 const grid=(s,n=2)=>'<div class="o7-grid" style="--o7-n:'+n+'">'+s+'</div>'
 const options=(xs,v)=>xs.map(([id,str])=>'<option value="'+e(id)+'" '+(up(id)===up(v)?'selected':'')+'>'+e(str)+'</option>').join('')
 let current=top(up(tab)),savedFactor='',busy=false,alarm=null,invalidDurations=new Map(),underReview=false
 const attr=k=>'data-opt="'+k+'" id="o7-'+k+'" aria-label="'+e(text(k))+'" '+(db.blocked.has(k)?'disabled':'')
 const restore=k=>btn('omit','↺','title="'+t('移除此设置，沿用引擎缺省值','Remove this override and inherit the engine default')+'" aria-label="'+e(text(k)+' · '+t('沿用缺省','Inherit default'))+'" data-reset="'+k+'"','o7-omit')
 const wrap=(k,inside,unit='')=>'<div class="o7-field" data-field="'+k+'"><div class="o7-caption"><label for="o7-'+k+'">'+e(text(k))+
  (unit?' <span>'+e(unit)+'</span>':'')+'</label>'+restore(k)+'</div>'+inside+'<small>'+k+'</small></div>'
 const input=(k,v=get(k),unit='',ph='')=>wrap(k,'<input type="text" '+attr(k)+' value="'+e(v)+'" placeholder="'+e(ph)+'" autocomplete="off" spellcheck="false">',unit)
 function select(k){
  const items=entries[k].values.map(x=>[x,label(x)]),v=get(k)
  if(!items.some(r=>r[0]===up(v)))items.unshift([v,t('原值','Source')+' · '+v])
  return wrap(k,'<select '+attr(k)+'>'+options(items,v)+'</select>')
 }
 function flag(k){
  const status=up(get(k))===(entries[k].type==='ignore'?'NO':'YES')
  return '<div class="o7-field o7-switch" data-field="'+k+'"><label><input type="checkbox" '+attr(k)+(status?' checked':'')+'><span>'+e(text(k))+'<small>'+k+'</small></span></label>'+restore(k)+'</div>'
 }
 function dateField(k){
  const v=get(k),n=parseDate(v),iso=Number.isFinite(n)?new Date(n*1000).toISOString().slice(0,10):''
  return wrap(k,'<div class="o7-calendar"><input type="text" '+attr(k)+' value="'+e(v)+'" placeholder="MM/DD/YYYY" autocomplete="off">'+
   '<input type="date" value="'+iso+'" data-cal="'+k+'" aria-label="'+t('日历','Calendar')+' · '+e(text(k))+'" '+(db.blocked.has(k)?'disabled':'')+'></div>')
 }
 const datePair=prefix=>dateField(prefix+'_DATE')+input(prefix+'_TIME',get(prefix+'_TIME'),'','hh:mm:ss')
 function step(k){
  const [d,h]=invalidDurations.get(k)||dayParts(get(k))
  const disabled=db.blocked.has(k)?'disabled':''
  return '<div class="o7-field o7-duration" data-field="'+k+'"><label for="o7-'+k+'">'+e(text(k))+'<small>'+k+'</small></label>'+
   '<input type="text" inputmode="numeric" aria-label="'+e(text(k))+' · '+t('天','Days')+'" value="'+e(d)+'" data-day="'+k+'" '+disabled+'>'+
   '<input type="text" '+attr(k)+' value="'+e(h)+'" placeholder="hh:mm:ss">'+restore(k)+'</div>'
 }
 function sectionGeneral(){
  return title(t('单位与计算方法','Units and methods'))+
   grid(['FLOW_UNITS','LINK_OFFSETS','INFILTRATION','FLOW_ROUTING'].map(select).join(''))+
   title(t('参与计算的过程','Processes to compute'))+grid(general.map(flag).join(''),3)+
   info(t('勾选表示启用，对应 IGNORE 项写 NO。工程还需有相应对象及数据。','Checked means enabled, with IGNORE set to NO. Each process still requires its own model data.'))+
   title(t('积水与报告','Ponding and reporting'))+
   grid(input('MIN_SLOPE',get('MIN_SLOPE'),'%')+flag('ALLOW_PONDING')+flag('INPUT')+flag('CONTROLS'))+
   info(t('积水还需要节点设有非零积水面积。控制动作记录针对离散开关，长模拟可能产生大量文字。','Ponding also requires nonzero ponded area at the node. The control log tracks discrete changes and can grow large on long runs.'))
 }
 function sectionDates(){
  return title(t('模拟窗口','Simulation window'))+
   grid(datePair('START')+datePair('END'))+
   title(t('开始保存结果','Reporting start'),btn('follow',t('随模拟开始','Follow start'),db.blocked.has('REPORT_START_DATE')||db.blocked.has('REPORT_START_TIME')?'disabled':''))+grid(datePair('REPORT_START'))+
   info(t('日期写作月/日/年，时间按本地模型时钟。起报时间是保存范围的下限，首个 OUT 时刻取决于报告步长。','Dates use month/day/year and the model clock. Reporting start is a lower bound. The first saved OUT time depends on the report step.'))+
   title(t('清扫和初始累积','Sweeping and initial buildup'))+
   grid(input('SWEEP_START',get('SWEEP_START'),'','MM/DD')+input('SWEEP_END',get('SWEEP_END'),'','MM/DD')+input('DRY_DAYS',get('DRY_DAYS'),t('天','d')),3)+
   info(t('清扫季每年重复，月日按平年填写。前期干旱天数影响初始污染物累积。','Sweeping dates recur each year. Use a non-leap month/day. Antecedent dry days affect initial buildup.'))+
   info(t('5.1.010 仅接受连续模拟期，不识别 [EVENTS]。多场降雨可用连续时间序列，独立场次需分别运行。','5.1.010 accepts a continuous period and does not parse [EVENTS]. Use a continuous rain series or run independent events separately.'),'o7-events')
 }
 function sectionSteps(){
  const routing=seconds(get('ROUTING_STEP'),true)
  return title(t('报告与地表径流','Reporting and runoff'))+
   '<div class="o7-duration o7-subhead"><span>'+t('用途','Use')+'</span><span>'+t('天','Days')+'</span><span>hh:mm:ss</span><span></span></div>'+
   steps.map(step).join('')+
   info(t('天数与时分秒相加写成总时长。报告间隔只控制保存频度，过粗会漏掉两次保存间的峰值。','Days and clock length combine into total hours. A coarse reporting interval can miss peaks between saved points.'))+
   title(t('水力与水质演算','Routing and water quality'),btn('dynamic',t('动态波参数','Dynamic wave options')))+
   grid(input('ROUTING_STEP',numeric(routing)||get('ROUTING_STEP'),'s')+flag('SKIP_STEADY_STATE'))+
   grid(input('SYS_FLOW_TOL',get('SYS_FLOW_TOL'),'%')+input('LAT_FLOW_TOL',get('LAT_FLOW_TOL'),'%'))+
   info(t('水力步长按秒，可用小数。启用跳过时，只有系统出入流差异和各点侧向入流变化均在容差内才会沿用上一步解。','Enter the routing step in seconds, including fractions. Skipping can reuse the last hydraulic solution when system imbalance and local inflow changes both meet their tolerances.'))
 }
 function sectionDynamic(){
  const r=db.analyze(),u=r.us?'ft':'m',n=seconds(get('LENGTHENING_STEP'),true),on=+get('VARIABLE_STEP')>0
  const safety=Number.isFinite(+get('VARIABLE_STEP'))?numeric(+get('VARIABLE_STEP')*100):get('VARIABLE_STEP')
  const defaultArea=r.us?'12.566 ft²':'≈ 1.1674 m²',defaultHead=r.us?'0.005 ft':'0.001524 m'
  return title(t('流动方程','Flow equations'),'<div class="o7-resets">'+btn('session',t('5.1 界面示例值','5.1 example'))+btn('defaults',t('引擎缺省值','Engine defaults'))+'</div>')+
   info(t('示例为 5.1.010 界面另存 Brookside 的值，惯性项为 PARTIAL。删除设置后，本机 5.1.010 求解器按 FULL 运行。两者结果可能不同。','The 5.1.010 interface saved Brookside with PARTIAL inertia damping. The 5.1.010 solver uses FULL for an omitted value. Results can differ.'))+
   (!r.dynamic?info(t('当前未启用动态波。要使用本页参数，请回到常规选择动态波并启用水力演算。','Dynamic wave is inactive. Enable routing and select Dynamic wave on General.'),'o7-events'):'')+
   grid(select('INERTIAL_DAMPING')+select('NORMAL_FLOW_LIMITED')+select('FORCE_MAIN_EQUATION'),3)+
   title(t('变步长与管道延长','Variable time step and lengthening'),
    '<label class="o7-var"><input type="checkbox" data-variable '+(on?'checked':'')+' '+(db.blocked.has('VARIABLE_STEP')?'disabled':'')+'>'+t('使用变步长','Variable steps')+'</label>')+
   grid(input('VARIABLE_STEP',safety,'%')+input('MINIMUM_STEP',get('MINIMUM_STEP'),'s')+input('LENGTHENING_STEP',numeric(n)||get('LENGTHENING_STEP'),'s'),3)+
   info(t('安全系数输入 75 表示向 INP 写入 0.75，0 表示固定步长。管道延长步长填 0 时不延长。','Enter 75 to write 0.75 to the INP, or 0 for fixed routing. Zero disables conduit lengthening.'))+
   title(t('收敛与并行','Convergence and parallelism'))+
   grid(input('MIN_SURFAREA',get('MIN_SURFAREA'),u+'²')+input('HEAD_TOLERANCE',get('HEAD_TOLERANCE'),u)+input('MAX_TRIALS')+input('THREADS'))+
   info(t('最小面积、水头容差和迭代次数填 0 时，分别取 ','Zero area, head tolerance and trial count use ')+defaultArea+' / '+defaultHead+' / 8'+t('。线程为 0 时交由引擎决定，实际线程数还受管网规模限制。','. Zero threads lets the engine decide. Network size can further limit parallelism.'))+
   '<details class="o7-legacy" '+(legacy.includes(up(tab))?'open':'')+'><summary>'+t('旧版兼容字段','Legacy fields')+'</summary>'+
    grid(flag('SLOPE_WEIGHTING')+select('COMPATIBILITY'))+
    info(t('本版读取这两项。它们不属于原始动态波选项页，也不随上述缺省按钮清除。','The engine reads these two fields. They are outside the original Dynamic Wave page and its reset action.'))+'</details>'
 }
 function fileCard(r,i){
  const k=r.kind,use=r.mode==='USE',modeChoices=[['USE',t('读取','Use')+' · USE'],['SAVE',t('保存','Save')+' · SAVE']].filter(a=>choices(a[0],k))
  return '<section class="o7-file" data-index="'+i+'"><div class="o7-file-bar"><b>'+String(i+1).padStart(2,'0')+'</b>'+
    '<select data-file="kind" aria-label="'+t('文件类型','File type')+'">'+options(Object.keys(kinds).map(kind=>[kind,kinds[kind][+en]+' · '+kind]),k)+'</select>'+
    '<select data-file="mode" aria-label="'+t('读写方向','Direction')+'">'+options(modeChoices,r.mode)+'</select>'+
    '<div class="o7-factions">'+btn('file-edit',t('编辑…','Edit…'))+btn('remove',t('移除','Remove'),'','o7-remove')+'</div></div>'+
   '<div class="o7-path"><input type="text" data-file="path" aria-label="'+t('接口文件','Interface file')+' '+(i+1)+'" value="'+e(r.path)+'" placeholder="'+e(use?t('相对工程目录的路径或完整路径','Relative or absolute path'):kinds[k][2])+'">'+
   (use?btn('browse',t('浏览…','Browse…')):'')+'</div>'+info(kinds[k][2+(+en)+1])+'</section>'
 }
 function sectionFiles(){
  const available=Object.keys(kinds).some(k=>spare(k))
  return title(t('接口引用','Interface references'),'<div class="o7-factions">'+btn('add',t('快速加行','Quick row'),available?'':'disabled')+btn('file-new',t('＋ 添加文件…','+ Add file…'),available?'':'disabled','o7-add')+'</div>')+
   info(t('USE 从本机读取。SAVE 只在隔离的运行目录生成文件，计算后从结果页另存。移除引用不会删除磁盘文件。','USE reads local data. SAVE creates run-folder outputs for export from Results. Removing a reference does not delete the file.'))+
   (db.files.length?db.files.map(fileCard).join(''):'<div class="o7-empty"><b>'+t('未设置接口文件','No interfaces defined')+'</b>'+info(t('可添加热启动、降雨、径流、RDII 或上下游水力接口。','Add a hot start, rainfall, runoff, RDII or routing interface.'))+'</div>')+
   info(t('只有热启动可以同时读写两个文件，且文件名应不同。外部文件不会随模型中单位或时间的更改自动更新。','Only hot starts can use and save two separate files. Check dates and units after changing the model.'))
 }
 function spare(k){
  const used=db.files.filter(f=>f.kind===k)
  return ['USE','SAVE'].find(m=>choices(m,k)&&(!used.length||k==='HOTSTART'&&!used.some(f=>f.mode===m)))
 }


 const pages={GENERAL:sectionGeneral,DATES:sectionDates,STEPS:sectionSteps,DYNAMIC:sectionDynamic,FILES:sectionFiles}
 const spanText=n=>Number.isFinite(n)&&n>=0?(n>=86400?Math.floor(n/86400)+t(' 天 ',' d '):'')+padclock(n%86400):'—'
 function draw(scroll=true){
  const body=q('.o7-body'),offset=body.scrollTop
  body.innerHTML=pages[current]()
  body.scrollTop=scroll?0:offset
  for(const b of all('[data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===current))
  refresh()
 }
 function show(k){
  current=top(k)
  draw()
  if(k==='EVENTS'||k==='EVENT')q('.o7-events')?.scrollIntoView({block:'nearest'})
  if(has(kinds,k)){
   const i=db.files.findIndex(f=>f.kind===k)
   if(i>=0)q('[data-index="'+i+'"] [data-file=path]')?.focus()
  }
  if(legacy.includes(k))q('.o7-legacy').open=true
  const field=has(entries,k)?q('[data-opt="'+k+'"]'):null
  if(field){
   field.focus({preventScroll:true})
   field.closest('[data-field]').scrollIntoView({block:'nearest'})
  }
 }
 function list(messages,level){
  return messages.map(x=>'<button type="button" class="o7-'+level+'" data-jump="'+e(x.key)+'">'+e(x.msg)+'</button>').join('')
 }
 function refresh(){
  const r=db.analyze(),invalidKeys=new Set(r.errors.map(x=>x.key))
  const overrides=r.delta.length,issueCount=r.warnings.length
  const changed=overrides>0||invalidDurations.size>0
  const muted=!+get('VARIABLE_STEP')
  for(const f of all('[data-field]')){
   const k=f.dataset.field,omit=f.querySelector('[data-reset]')
   f.classList.toggle('o7-empty-key',db.values[k]===null)
   f.classList.toggle('o7-edited',db.dirty(k))
   f.classList.toggle('o7-invalid',invalidKeys.has(k))
   f.classList.toggle('o7-muted',k==='MINIMUM_STEP'&&muted||['LAT_FLOW_TOL','SYS_FLOW_TOL'].includes(k)&&up(get('SKIP_STEADY_STATE'))!=='YES')
   if(omit)omit.disabled=db.values[k]===null||db.blocked.has(k)
   if(f.querySelector('small'))f.querySelector('small').textContent=k+(db.values[k]===null?t(' · 缺省',' · Default'):'')
  }
  if(q('[data-variable]'))q('[data-variable]').checked=+get('VARIABLE_STEP')>0
  for(const b of all('[data-tab]')){
   const count=r.delta.filter(x=>top(x.key)===b.dataset.tab).length
   b.querySelector('small').textContent=count||''
   b.classList.toggle('o7-tab-error',r.errors.some(x=>top(x.key)===b.dataset.tab))
  }
  const mode=r.active?label(up(get('FLOW_ROUTING'))==='NONE'?'KINWAVE':up(get('FLOW_ROUTING'))):t('未演算','Routing off')
  q('.o7-info').innerHTML='<small>'+e(t('当前设置','Current settings'))+'</small><strong>'+e(get('FLOW_UNITS'))+' · '+e(mode)+'</strong>'+
   '<div><span>'+t('总时长','Run length')+'</span><b>'+e(spanText(r.duration))+'</b></div>'+
   '<div><span>'+t('报告窗口','Report window')+'</span><b>'+e(spanText(r.span))+'</b></div>'+
   '<div><span>'+t('报告 / 水力','Report / routing')+'</span><b>'+e(spanText(r.saved))+' / '+e(numeric(r.routing)||'—')+' s</b></div>'
  q('.o7-messages').innerHTML=list(r.errors,'error')+list(r.risks,'risk')+list(r.warnings,'warning')
  q('.o7-delta').innerHTML=overrides?r.delta.map(c=>{
    const remove=c.after===null
    return '<button type="button" data-jump="'+c.key+'"><small>['+c.section+'] '+(c.key==='FILES'?'':e(c.key))+'</small><div>'+
     (c.before===null?'':'<del>'+e(c.before)+'</del> → ')+
     '<b>'+e(remove?(c.key==='FILES'?t('移除','Remove'):t('缺省','Default')):c.after)+'</b></div></button>'
   }).join(''):info(t('仅记录有改动的项目。带“缺省”的值没有写入 INP。用 ↺ 可移除显式设置。','Only edits are written. Default means no explicit INP value. Use ↺ to remove an override.'))
  q('.o7-count').textContent=overrides
  const errors=r.errors.length
  q('.o7-status').textContent=errors?(errors+t(' 项待修正，请查看右侧',' errors to correct')):changed?
   (overrides+t(' 处改动，尚未应用',' pending changes')):t('只读预览 · 未改动工程','No changes to the model')
  q('.o7-status').classList.toggle('o7-bad',!!errors)
  q('.o7-review').hidden=!r.risks.length
  q('.o7-review input').checked=underReview
  q('[data-do=save]').disabled=!!errors||!changed||!!r.risks.length&&!underReview
  q('[data-do=restore]').disabled=!changed
  q('.o7-messages').hidden=!(errors||issueCount||r.risks.length)
  return r
 }
 function dialog(message,work){
  alarm=work
  q('.o7-confirm span').textContent=message
  q('.o7-confirm').hidden=false
  for(const node of all('header,footer,nav,.o7-center'))node.inert=true
  q('[data-do=cancel]').focus()
 }
 function discard(work){
  return db.analyze().delta.length||invalidDurations.size?dialog(t('放弃这个窗口里的全部未应用改动？','Discard all unapplied changes in this window?'),work):work()
 }
 function close(){root.close();root.remove()}
 function status(msg){q('.o7-status').classList.add('o7-bad');q('.o7-status').textContent=msg}
 function change(el){
  if(busy||alarm)return
  const k=el.dataset.opt||el.dataset.day||el.dataset.cal
  const filePart=el.dataset.file
  if(el.matches('.o7-review input')){underReview=el.checked;refresh();return}
  underReview=false
  if(filePart){
   const row=db.files[+el.closest('[data-index]').dataset.index]
   if(filePart==='path'){row.path=el.value;refresh();return}
   if(filePart==='kind'){
    const prior=row.kind
    row.kind=el.value
    if(!choices(row.mode,row.kind))row.mode=row.kind==='INFLOWS'?'USE':'SAVE'
    if(row.line==null&&row.path===kinds[prior][2]&&row.mode==='SAVE')row.path=kinds[row.kind][2]
   }else row.mode=el.value
   draw(false);return
  }
  if(el.matches('[data-variable]')){
   if(!el.checked&&+get('VARIABLE_STEP')>0)savedFactor=get('VARIABLE_STEP')
   db.set('VARIABLE_STEP',el.checked?savedFactor||'0.75':'0')
   draw(false);return
  }
  if(!k)return
  const spec=entries[k]
  if(el.dataset.cal){
   const date=el.value.split('-')
   if(date.length!==3)return
   db.set(k,[date[1],date[2],date[0]].join('/'))
   q('#o7-'+k).value=get(k)
  }else if(el.type==='checkbox'){
   db.set(k,el.checked!== (spec.type==='ignore')?'YES':'NO')
  }else if(spec.type==='duration'){
   const days=q('[data-day="'+k+'"]').value,clock=q('#o7-'+k).value
   const formatted=duration(days,clock)
   if(formatted)invalidDurations.delete(k)
   else invalidDurations.set(k,[days,clock])
   db.set(k,formatted||'')
  }else if(spec.type==='factor'){
   db.set(k,finite(el.value)?numeric(+el.value/100):'')
  }else{
   db.set(k,el.value)
   if(spec.type==='date'){
    const n=parseDate(el.value)
    q('[data-cal="'+k+'"]').value=Number.isFinite(n)?new Date(n*1000).toISOString().slice(0,10):''
   }
  }
  refresh()
 }
 async function act(node){
  if(!node||node.disabled||busy)return
  const a=node.dataset.do
  if(alarm){
   const work=alarm
   alarm=null;q('.o7-confirm').hidden=true
   for(const el of all('header,footer,nav,.o7-center'))el.inert=false
   if(a==='ok')work()
   return
  }
  const target=node.dataset.tab||node.dataset.jump
  if(target)return show(target)
  if(a==='file-new'||a==='file-edit')return fileDialog(a==='file-new'?-1:+node.closest('[data-index]').dataset.index)
  if(a==='close')return discard(close)
  if(a==='table')return discard(()=>{close();dataTab(current==='FILES'?'FILES':'OPTIONS')})
  if(a==='dynamic')return show('DYNAMIC')
  if(a==='restore')return discard(()=>{db.restore();invalidDurations.clear();underReview=false;draw()})
  if(a==='save'){
   const r=refresh()
   if(r.errors.length||r.risks.length&&!underReview)return
   safe(!running&&base===source,t('模型已更新或正在运行，请关闭后重新打开。','Model changed or running. Close and reopen.'))
   const next=db.write()
   if(next!==source)edit(next,true)
   close();return
  }
  underReview=false
  if(a==='omit'){
   const k=node.dataset.reset;invalidDurations.delete(k);db.reset(k)
  }else if(a==='follow'){
   for(const k of ['REPORT_START_DATE','REPORT_START_TIME'])db.reset(k)
  }else if(a==='session'){
   const sample={INERTIAL_DAMPING:'PARTIAL',NORMAL_FLOW_LIMITED:'BOTH',FORCE_MAIN_EQUATION:'H-W',VARIABLE_STEP:'0.75',
     LENGTHENING_STEP:'0',MIN_SURFAREA:'0',MAX_TRIALS:'0',HEAD_TOLERANCE:'0',MINIMUM_STEP:'0.5',THREADS:'1'}
   for(const [key,val] of Object.entries(sample))if(!db.blocked.has(key))db.set(key,val)
  }else if(a==='defaults'){
   for(const [k,v]of Object.entries(entries))if(v.tab==='DYNAMIC'&&!legacy.includes(k)&&!db.blocked.has(k))db.reset(k)
  }else if(a==='add'){
   const kind=['HOTSTART','INFLOWS','OUTFLOWS','RUNOFF','RAINFALL','RDII'].find(k=>spare(k))
   if(!kind)return
   const mode=spare(kind)
   db.addFile(kind,mode,mode==='SAVE'?kinds[kind][2]:'')
  }else if(a==='remove'){
   db.files.splice(+node.closest('[data-index]').dataset.index,1)
  }else if(a==='browse'){
   const index=+node.closest('[data-index]').dataset.index,row=db.files[index]
   if(row.mode!=='USE')return
   busy=true
   q('.o7-center').inert=true
   try{
    const path=await api(row.kind==='HOTSTART'?'pickHot7':'pickInterface7',{kind:row.kind})
    if(path)row.path=path
   }finally{busy=false;q('.o7-center').inert=false}
  }else return
  draw(false)
  if(a==='add')q('.o7-file:last-of-type')?.scrollIntoView({block:'nearest'})
 }
 root.innerHTML='<header><div><h2 id="o7-title">'+t('模拟选项','Simulation options')+'</h2><small>SWMM 5.1.010</small></div>'+
  btn('table',t('查看原表','Open table'))+btn('close',t('取消','Cancel'))+'</header>'+
  '<nav>'+Object.keys(opts).map(k=>'<button type="button" data-tab="'+k+'">'+e(opts[k][+en])+'<small></small></button>').join('')+'</nav>'+
  '<div class="o7-center"><div class="o7-body"></div><aside><div class="o7-info"></div>'+
  '<div class="o7-messages"></div><div class="o7-revision"><h3>'+t('写入预览','Pending edits')+' <span class="o7-count"></span></h3><div class="o7-delta"></div></div></aside></div>'+
  '<footer><div><span class="o7-status" role="status"></span>'+
  '<label class="o7-review" hidden><input type="checkbox">'+t('已核对右侧影响，保留原有参数数值','I reviewed the effects and will retain the input numbers')+'</label></div>'+
  btn('restore',t('还原全部','Reset edits'))+btn('save',t('应用到模型','Apply to model'),'','o7-primary')+'</footer>'+
  '<div class="o7-confirm" hidden role="alertdialog"><span></span>'+btn('cancel',t('继续编辑','Keep editing'))+btn('ok',t('放弃','Discard'),'','o7-remove')+'</div>'
 root.addEventListener('keydown',e=>{
  e.stopPropagation()
  if(e.ctrlKey&&!e.altKey&&['n','o','s','enter'].includes(e.key.toLowerCase()))e.preventDefault()
 })
 root.addEventListener('input',e=>{if(e.target.matches('input[type=text]'))change(e.target)})
 root.addEventListener('change',e=>{if(e.target.matches('select,input[type=checkbox],input[type=date]'))change(e.target)})
 root.onclick=e=>act(e.target.closest('button')).catch(err=>status(err.message))
 root.oncancel=e=>{e.preventDefault();if(busy)return;if(alarm)q('[data-do=cancel]').click();else discard(close)}
 document.body.append(root)
 root.showModal()
 show(up(tab))
 return true
 // The row is a local copy until OK. The parent window remains an independent draft.
 function fileDialog(index){
  if(q('#o7-interface'))return
  const src=db.files[index],fresh=!src
  const newKind=fresh&&['HOTSTART','INFLOWS','OUTFLOWS','RUNOFF','RAINFALL','RDII'].find(k=>spare(k))
  if(fresh&&!newKind)return
  const value=src?{...src}:{line:null,kind:newKind,mode:spare(newKind),path:''}
  if(fresh&&value.mode==='SAVE')value.path=kinds[newKind][2]
  const paths=new Map([[value.kind+value.mode,value.path]])
  const popup=document.createElement('dialog'),find=x=>popup.querySelector(x),probe=create(base,en)
  popup.id='o7-interface'
  popup.setAttribute('aria-labelledby','o7-ititle')
  popup.innerHTML='<h2 id="o7-ititle">'+(fresh?t('添加接口文件','Add interface file'):t('编辑接口文件','Edit interface file')+' · '+pad(index+1))+'</h2>'+
   '<div class="o7-choice"><label>'+t('文件类型','File type')+'<select id="o7-kind">'+
   options(Object.keys(kinds).map(k=>[k,kinds[k][+en]+' · '+k]),value.kind)+'</select></label>'+
   '<fieldset><legend>'+t('读写方向','Direction')+'</legend><label><input type="radio" name="o7-way" value="USE"> '+t('读取','Use')+'</label> '+
   '<label><input type="radio" name="o7-way" value="SAVE"> '+t('保存','Save')+'</label></fieldset></div>'+
   '<p class="o7-note" id="o7-typehint"></p><label for="o7-ipath" id="o7-plabel"></label>'+
   '<div class="o7-path"><input type="text" id="o7-ipath" spellcheck="false" autocomplete="off">'+
   btn('iface-browse',t('浏览…','Browse…'))+'</div><p class="o7-note" id="o7-iprompt"></p>'+
   '<div class="o7-icheck" role="status"></div><div class="o7-end">'+btn('iface-cancel',t('取消','Cancel'))+btn('iface-ok',t('确定','OK'),'','o7-primary')+'</div>'
  const path=find('#o7-ipath'),accept=find('[data-do=iface-ok]'),browse=find('[data-do=iface-browse]'),hint=find('.o7-icheck')
  let selecting=false
  const check=()=>{
   const next={...value,path:trim(path.value)}
   probe.files.splice(0,probe.files.length,...db.files)
   if(fresh)probe.files.push(next);else probe.files[index]=next
   const error=probe.analyze().errors.find(m=>m.key==='FILES')
   const changed=base!==source||running||db.files[index]!==src
   accept.disabled=!!error||changed
   hint.classList.toggle('invalid',accept.disabled)
   hint.textContent=changed?t('工程已变动，请重新打开。','Project changed. Reopen the editor.'):error?error.msg:
    next.mode+' '+next.kind+' "'+next.path+'"'
   return !accept.disabled&&next
  }
  const render=()=>{
   const {kind,mode}=value,use=mode==='USE'
   for(const radio of popup.querySelectorAll('input[type=radio]')){
    radio.checked=mode===radio.value
    radio.disabled=!choices(radio.value,kind)
   }
   find('#o7-typehint').textContent=kinds[kind][3+(+en)]
   find('#o7-iprompt').textContent=(use?t('只登记输入路径，运行时核对数据。','Only the input path is stored. Verify data at run time.'):
    t('仅填文件名。运行后从结果页另存输出。','Use a filename only. Export the output from Results after running.'))+
    t(' 确定后还需在模拟选项中应用。',' After OK, apply the changes in Simulation options.')
   find('#o7-plabel').textContent=use?t('输入文件路径','Input file path'):t('输出文件名','Output filename')
   path.value=paths.get(kind+mode)??(use?'':kinds[kind][2])
   path.placeholder=use?t('完整或相对路径','Absolute or relative path'):kinds[kind][2]
   browse.hidden=!use
   check()
  }
  popup.oninput=ev=>{ev.stopPropagation();if(ev.target===path)check()}
  popup.onchange=ev=>{
   ev.stopPropagation()
   const el=ev.target
   if(selecting||el===path)return
   paths.set(value.kind+value.mode,path.value)
   if(el.id==='o7-kind'){
    value.kind=el.value
    if(!choices(value.mode,value.kind)||fresh&&spare(value.kind))value.mode=spare(value.kind)||(value.kind==='INFLOWS'?'USE':'SAVE')
   }else if(el.type==='radio'&&el.checked)value.mode=el.value
   render()
  }
  function finish(){popup.close();popup.remove()}
  popup.oncancel=ev=>{ev.stopPropagation();ev.preventDefault();if(!selecting)finish()}
  popup.onclick=async ev=>{
   ev.stopPropagation()
   if(selecting)return
   const act=ev.target.closest('button')?.dataset.do
   if(act==='iface-cancel')return finish()
   if(act==='iface-browse'&&value.mode==='USE'){
    const kind=value.kind
    selecting=true
    for(const el of popup.querySelectorAll('input,button,select'))el.inert=true
    try{
     const name=await api(kind==='HOTSTART'?'pickHot7':'pickInterface7',{kind})
     if(name&&popup.isConnected){path.value=name;check()}
    }catch(err){hint.textContent=err.message;hint.classList.add('invalid')}
    finally{selecting=false;for(const el of popup.querySelectorAll('input,button,select'))el.inert=false}
   }
   if(act==='iface-ok'){
    const next=check()
    if(!next)return
    if(fresh)db.files.push(next);else db.files[index]=next
    if(!src||!sameFile(src,next))underReview=false
    finish();draw(false)
    q('[data-index="'+(fresh?db.files.length-1:index)+'"] [data-do=file-edit]')?.focus()
   }
  }
  root.append(popup);render();popup.showModal();path.focus()
 }
}
return Object.freeze({open,create,seconds,dayParts,duration,parseDate,keys:Object.freeze(Object.keys(entries))})
})()
