/* Flowline 7 · focused editors for the SWMM 5.1.010 dialect.
 * Reference: USEPA/Stormwater-Management-Model/tree/v5.1.10/src
 * controls.c, mathexpr.c, treatmnt.c, gwater.c, rdii.c, climate.c, report.c,
 * inflow.c, landuse.c and subcatch.c.
 * Expressions and rules are data. No JS evaluation or solver call is involved. */
;window.Flow7Advanced=(()=>{
'use strict'
const groups=[
 ['调控与报告','Controls & reports',['CONTROLS','REPORT']],
 ['海绵设施','LID',['LID_CONTROLS','LID_USAGE']],
 ['入流与时段','Inflows & timing',['INFLOWS','DWF','PATTERNS','RDII','HYDROGRAPHS']],
 ['水质与用地','Water quality & land use',['POLLUTANTS','LANDUSES','BUILDUP','WASHOFF','COVERAGES','LOADINGS','TREATMENT']],
 ['地下水与气象','Groundwater & climate',['AQUIFERS','GROUNDWATER','GWF','TEMPERATURE','EVAPORATION','ADJUSTMENTS','SNOWPACKS']]
]
const keys=groups.flatMap(g=>g[2])
const patterns={MONTHLY:12,DAILY:7,HOURLY:24,WEEKEND:24}
const patternLen=v=>Object.hasOwn(patterns,v)?patterns[v]:0
const buildup=['NONE','POW','EXP','SAT','EXT']
const washoff=['NONE','EXP','RC','EMC']
const chemUnits=['MG/L','UG/L','#/L']
const pairs=['COVERAGES','LOADINGS']
const upstream=['INFLOWS','DWF']
const loading=['BUILDUP','WASHOFF']
const family=['PATTERNS','POLLUTANTS','LANDUSES']
const water=[...pairs,...upstream,...loading,...family]
const climate=['TEMPERATURE','EVAPORATION','SNOWPACKS']
const lids=['LID_CONTROLS','LID_USAGE']
const lidSections={
 BC:['SURFACE','SOIL','STORAGE','DRAIN'],RG:['SURFACE','SOIL'],GR:['SURFACE','SOIL','DRAINMAT'],
 IT:['SURFACE','STORAGE','DRAIN'],PP:['SURFACE','PAVEMENT','SOIL','STORAGE','DRAIN'],
 RB:['STORAGE','DRAIN'],VS:['SURFACE'],RD:['SURFACE','DRAIN']
}
const lidNames={
 BC:['生物滞留','Bioretention'],RG:['雨水花园','Rain garden'],GR:['绿色屋顶','Green roof'],IT:['渗沟','Infiltration trench'],
 PP:['透水铺装','Permeable pavement'],RB:['雨水桶','Rain barrel'],VS:['植草沟','Vegetative swale'],RD:['屋面断接','Rooftop disconnection']
}
const lidCount={SURFACE:5,SOIL:7,PAVEMENT:5,STORAGE:4,DRAIN:4,DRAINMAT:3}
const lidOptional=(type,k)=>k==='SOIL'&&type==='PP'||k==='STORAGE'&&['BC','PP'].includes(type)||k==='DRAIN'&&type!=='RB'
const lidLayer=(type,kind)=>({kind,values:({SURFACE:['','0','','','0'],SOIL:Array(7).fill(''),PAVEMENT:['','','0','','0'],
 STORAGE:type==='RB'?['','1','0','0']:['','','','0'],DRAIN:['0','0.5','0','0'],DRAINMAT:['','','']})[kind]})
const lidDefault=type=>lidSections[type].filter(k=>!(type==='PP'&&k==='SOIL')&&!(type!=='RB'&&type!=='RD'&&k==='DRAIN')).map(k=>lidLayer(type,k))
const evapTypes=['CONSTANT','MONTHLY','TIMESERIES','TEMPERATURE','FILE','RECOVERY','DRY_ONLY']
const tempTypes=['TIMESERIES','FILE','WINDSPEED','SNOWMELT','ADC']
const snows=['PLOWABLE','IMPERV','PERV','REMOVAL']
const snowLine=type=>({type,values:type==='REMOVAL'?['','0','0','0','0','0','']:['','','','','0','0','']})
const climateGroup=(sec,type,mode)=>sec==='TEMPERATURE'?['TIMESERIES','FILE'].includes(type)?'SOURCE':type==='ADC'?type+' '+mode:type:evapTypes.slice(0,5).includes(type)?'SOURCE':type
const climateRow=(s,type,mode)=>s==='EVAPORATION'?{CONSTANT:1,MONTHLY:12,TIMESERIES:1,TEMPERATURE:0,FILE:12,RECOVERY:1,DRY_ONLY:1}[type]:
 type==='WINDSPEED'?(mode==='FILE'?0:12):{TIMESERIES:1,FILE:2,SNOWMELT:6,ADC:10}[type]
const climateFields=(s,type,mode,series='')=>Array.from({length:climateRow(s,type,mode)},(_,i)=>type==='TIMESERIES'?series:type==='DRY_ONLY'?'NO':s==='EVAPORATION'&&type==='FILE'?'1':'')
const decodeID=x=>String(x||'').replace(/^"|"$/g,'')
const patternName=(v,i,en)=>v==='DAILY'?(en?'Sun Mon Tue Wed Thu Fri Sat'.split(' ')[i]:'周'+'日一二三四五六'[i]):v==='MONTHLY'?(en?months[i+1]:i+1+' 月'):String(i).padStart(2,'0')+':00'
const nodes=['JUNCTIONS','STORAGE','DIVIDERS','OUTFALLS']
const devices={CONDUIT:'CONDUITS',PUMP:'PUMPS',ORIFICE:'ORIFICES',WEIR:'WEIRS',OUTLET:'OUTLETS'}
const actions=Object.keys(devices), attributes={
 NODE:['DEPTH','HEAD','VOLUME','INFLOW'],SIMULATION:['TIME','CLOCKTIME','DATE','DAY','MONTH'],
 LINK:['FLOW','DEPTH','STATUS'],CONDUIT:['FLOW','DEPTH','STATUS'],PUMP:['FLOW','STATUS'],
 ORIFICE:['SETTING'],WEIR:['SETTING'],OUTLET:[]
}
for(const k of ['LINK',...actions])attributes[k].push('TIMEOPEN','TIMECLOSED')
const months='ALL JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(' ')
const speeds=['SHORT','MEDIUM','LONG']
const functions='ABS SQRT EXP LOG LOG10 SGN STEP COS SIN TAN COT ASIN ACOS ATAN ACOT SINH COSH TANH COTH'.split(' ')
const treatmentVars='HRT DT FLOW DEPTH AREA'.split(' ')
const gwVars='HGW HSW HCB HGS KS K THETA PHI FI FU A'.split(' ')
const adjustments=['TEMPERATURE','EVAPORATION','RAINFALL','CONDUCTIVITY']
// NODESTATS is tokenised as NODE in this build. Do not generate NODESTATS YES (error 209).
const reportTypes=['NODES','LINKS','SUBCATCHMENTS','CONTROLS','INPUT','CONTINUITY','FLOWSTATS']
const relations=['=','<>','<','<=','>','>=']
const up=x=>String(x??'').trim().toUpperCase()
const key=x=>up(x).replace(/^"|"$/g,'')
const same=(x,y)=>key(x)===key(y)
const includes=(a,x)=>a.some(v=>same(x,v))
const clean=x=>String(x??'').trim()
const finite=x=>/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(clean(x))&&Number.isFinite(+x)
const bytes=x=>new TextEncoder().encode(x).length
const quote=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const textFor=en=>(z,e)=>en?e:z
const adjust=x=>adjustments.find(v=>up(x).startsWith(v.slice(0,v==='CONDUCTIVITY'?7:4)))
const report=x=>reportTypes.find(v=>up(x)===v||v.endsWith('S')&&up(x)===v.slice(0,-1))
const initial=()=>({type:'SIMULATION',id:'',attr:'TIME'})
const modes=t=>t==='CONDUIT'?['STATUS']:t==='PUMP'?['STATUS','SETTING']:['SETTING']
const stateChoices=t=>t==='PUMP'?['ON','OFF']:['OPEN','CLOSED']
const actionFor=(type,id)=>({type,id,attr:modes(type)[0],method:'VALUE',args:[modes(type)[0]==='STATUS'?stateChoices(type)[0]:'']})
const assertion=(yes,msg)=>{if(!yes)throw Error(msg)}
const mathNames=/^[A-Za-z_][A-Za-z_0-9]*$/
const timeValid=(s,clock)=>{
 const match=/^(\d+):([0-5]?\d)(?::([0-5]?\d))?$/.exec(s)
 if(match)return !clock||+match[1]<24
 return finite(s)&&+s>=0&&(!clock||+s<24)
}
function dateValid(s){
 const m=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s)
 if(!m||+m[3]<100||+m[3]>9999)return false
 const d=new Date(Date.UTC(+m[3],+m[1]-1,+m[2]))
 return d.getUTCMonth()+1===+m[1]&&d.getUTCDate()===+m[2]
}

// A deliberately strict subset of mathexpr.c. A power needs a numeric exponent.
// Unary signs may start a group. The 5.1.010 scanner starts numbers with a digit.
function expression(s,variables,t){
 const refs=new Set(),list=[]
 let rest=clean(s),p=0
 const msg=token=>t('公式语法不完整，检查此处附近 ','Check expression syntax near ')+(token||t('结尾','the end'))
 while(rest){
  const a=/^(?:\d+(?:\.\d*)?(?:[Ee][+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|[-+*/^()])/.exec(rest)
  assertion(a,msg(rest.slice(0,14)))
  assertion(a[0].length<200,msg(a[0].slice(0,12)))
  list.push(up(a[0]))
  rest=rest.slice(a[0].length).trimStart()
 }
 function term(){
  const v=list[p++]
  if(v==='('){sum();assertion(list[p++ ]===')',msg(')'))}
  else if(functions.includes(v)){
   assertion(list[p++]==='(',msg(v+'('));sum();assertion(list[p++ ]===')',msg(')'))
  }else if(mathNames.test(v||'')){
   assertion(includes(variables,v),t('找不到变量或污染物 ','Unknown variable or pollutant ')+v);refs.add(v)
  }else assertion(finite(v),msg(v))
  while(list[p]==='^'){
   p++;const bracket=list[p]==='('
   if(bracket){p++;if(list[p]==='-')p++}
   assertion(finite(list[p]),t('指数必须是数值。负指数请用括号，如 ^(-2)。','Use a numeric power. Put negative powers in parentheses, e.g. ^(-2).'))
   p++
   if(bracket)assertion(list[p++ ]===')',msg(')'))
  }
 }
 function product(){term();while(list[p]==='*'||list[p]==='/'){
  if(list[p]==='/'&&finite(list[p+1])&&+list[p+1]===0)throw Error(t('分母不能为零。','Cannot divide by zero.'))
  p++;term()
 }}
 function sum(){if(list[p]==='-'||list[p]==='+')p++;product();while(list[p]==='+'||list[p]==='-'){p++;product()}}
 sum();assertion(p===list.length,msg(list[p]))
 return [...refs]
}

function create(text,en=false){
 const t=textFor(en),model=Inp.parse(text),eol=model.eol
 const by=Object.fromEntries(keys.map(s=>[s,[]])),all=[],heads={}
 let section='',line=-1
 // Use original lines as addresses to avoid flattening repeated sections,
 // inline comments, unknown clauses and interleaved hydrographs.
 for(const m of text.matchAll(/([^\r\n]*)(\r\n|\n|\r|$)/g)){
  if(!m[0])continue
  line++
  const raw=m[1],h=/^\s*\[([^\]]+)\]/.exec(raw)
  const row={raw,eol:m[2],line}
  all.push(row)
  if(h){section=up(h[1]);heads[section]=line;continue}
  if(!keys.includes(section))continue
  const comment=raw.indexOf(';')
  const code=comment<0?raw:raw.slice(0,comment)
  row.unsafe=(code.match(/"/g)||[]).length%2!==0
  const parts=[...code.matchAll(/"[^"]*"|\S+/g)]
  if(!parts.length)continue
  const end=parts.at(-1).index+parts.at(-1)[0].length
  Object.assign(row,{a:parts.map(v=>v[0]),prefix:code.slice(0,parts[0].index),tail:raw.slice(end),parts})
  row.offset=by[section].length
  by[section].push(row)
 }
 const catalog={},table=Object.fromEntries(keys.map(k=>[k,[]]))
 const groupsByID=new Map()
 const rainSeries=new Set(model.rows('RAINGAGES').filter(a=>same(a[4],'TIMESERIES')).map(a=>key(a[5])))
 const option=k=>up(model.rows('OPTIONS').filter(r=>same(r[0],k)).at(-1)?.[1])
 const us=!['CMS','LPS','MLD'].includes(option('FLOW_UNITS'))
 const unit={length:us?'ft':'m',volume:us?'ft³':'m³',flow:option('FLOW_UNITS')||'CFS',area:us?'ac':'ha',rain:us?'in':'mm'}
 function ids(kind){
  if(Object.hasOwn(catalog,kind))return catalog[kind]
  const sections=kind==='NODE'?nodes:kind==='LINK'?Object.values(devices):[Object.hasOwn(devices,kind)?devices[kind]:kind]
  const result=new Map()
  for(const s of sections)for(const r of model.rows(s))if(!result.has(key(r[0])))result.set(key(r[0]),r[0])
  catalog[kind]=Array.from(result.values())
  return catalog[kind]
 }
 function ob(s,tag,r,merge=false){
  const token=merge?s+'|'+key(tag):null
  let item=merge?groupsByID.get(token):null
  if(!item){
   item={s,tag,rows:[],index:table[s].length}
   table[s].push(item)
   if(merge)groupsByID.set(token,item)
  }
  item.rows.push(r)
 }
 for(const s of keys)for(const r of by[s]){
  const a=r.a
  if(s==='CONTROLS'){
   if(up(a[0])==='RULE'||!table[s].length)ob(s,a[1]||'?',r)
   else table[s].at(-1).rows.push(r)
  }else if(['HYDROGRAPHS','PATTERNS','SNOWPACKS','LID_CONTROLS',...pairs].includes(s))ob(s,a[0],r,true)
  else if(s==='TEMPERATURE'||s==='EVAPORATION')ob(s,up(a[0])==='ADC'?'ADC '+up(a[1]):up(a[0]),r)
  else if(['LANDUSES','POLLUTANTS'].includes(s))ob(s,a[0],r)
  else if(s==='REPORT'){
   const k=report(a[0]);if(k)ob(s,k,r,true)
  }else if(s==='ADJUSTMENTS')ob(s,adjust(a[0])||a[0],r)
  else ob(s,a.slice(0,['RDII','AQUIFERS','GROUNDWATER'].includes(s)?1:2).join(' · '),r)
 }
 function freshId(prefix,items){
  let index=1;const used=new Set(items.map(x=>key(x.tag)))
  while(used.has(prefix+index))index++
  return prefix+index
 }
 function newWhen(){
  const lhs=ids('NODE').length?{type:'NODE',id:ids('NODE')[0],attr:'DEPTH'}:initial()
  return {join:'AND',lhs,op:'>=',rhs:null,value:''}
 }
 function newAct(){
  const type=actions.find(k=>ids(k).length)||'CONDUIT'
  return actionFor(type,ids(type)[0]||'')
 }
 function response(){return {period:'ALL',speed:'SHORT',args:['','','','','','']}}
 function readRule(rows){
  const d={id:rows[0].a[1],priority:'',when:[],yes:[],no:[]}
  const check=v=>assertion(v,'syntax')
  check(up(rows[0].a[0])==='RULE'&&rows[0].a.length===2)
  let phase='start'
  function variable(a){
   const type=up(a.shift()),id=type==='SIMULATION'?'':a.shift(),attr=up(a.shift())
   check(Object.hasOwn(attributes,type)&&attr&&(type==='SIMULATION'||id))
   return {type,id,attr}
  }
  for(const row of rows.slice(1)){
   const a=row.a.slice(),word=up(a.shift())
   if(word==='IF'||(phase==='when'&&['AND','OR'].includes(word))){
    check(word==='IF'?phase==='start':phase==='when');phase='when'
    const lhs=variable(a),op=a.shift(),rhs=a.length>1?variable(a):null,value=rhs?'':a.shift()
    check(op&&(!rhs?value:true)&&!a.length)
    d.when.push({join:word==='OR'?'OR':'AND',lhs,op,rhs,value,line:row.line})
   }else if(word==='PRIORITY'){
    check(['yes','no'].includes(phase)&&a.length===1);d.priority=a[0];d.priorityLine=row.line;phase='end'
   }else{
    if(word==='THEN'&&phase==='when')phase='yes'
    else if(word==='ELSE'&&phase==='yes')phase='no'
    else check(word==='AND'&&['yes','no'].includes(phase))
    const v=variable(a);check(actions.includes(v.type)&&a.shift()==='=')
    const method=['CURVE','TIMESERIES','PID'].includes(up(a[0]))?up(a.shift()):'VALUE'
    check(a.length===(method==='PID'?3:1))
    d[phase].push({...v,method,args:a,line:row.line})
   }
  }
  check(d.when.length&&d.yes.length)
  return d
 }
 const pollUnit=id=>up(by.POLLUTANTS.find(r=>same(r.a[0],id))?.a[1]||'')
 const curveType=id=>up(table.PATTERNS.find(q=>same(q.tag,id))?.rows[0]?.a[1])
 function readWater(d,rows,a){
  const s=d.s,item=rows.length>0
  const defaults=base=>base.map((x,i)=>a[i]??x)
  const check=v=>assertion(v,'syntax')
  if(s==='PATTERNS'){
   const type=up(a[1]||'MONTHLY'),n=patternLen(type)
   const values=rows.flatMap((r,i)=>r.a.slice(i?1:2))
   check(n&&values.length<=n&&rows.every(row=>row.a.length>=2))
   Object.assign(d,{id:a[0]||freshId('PAT_',table[s]),type,values:Array.from({length:n},(_,i)=>values[i]??'1')})
   d.description=''
   if(item){
    for(let i=rows[0].line-1;i>=0&&/^\s*;(?![;@])/.test(all[i].raw);i--)d.description=all[i].raw.replace(/^\s*;\s?/,'')+(i<rows[0].line-1?'\n'+d.description:'')
   }
  }else if(pairs.includes(s)){
   const entries=[]
   for(const r of rows){
    check(r.a.length>=3&&r.a.length%2===1)
    for(let i=1;i<r.a.length;i+=2)entries.push({id:r.a[i],amount:r.a[i+1]})
   }
   if(!item)entries.push({id:ids(s==='COVERAGES'?'LANDUSES':'POLLUTANTS')[0]||'',amount:''})
   Object.assign(d,{id:a[0]||ids('SUBCATCHMENTS').find(x=>!table[s].some(q=>same(q.tag,x)))||'',pairs:entries})
  }else if(upstream.includes(s)){
   d.id=a[0]||ids('NODE').find(x=>!table[s].some(q=>same(q.rows[0].a[0],x)&&same(q.rows[0].a[1],'FLOW')))||ids('NODE')[0]||''
   d.target=a[1]||'FLOW'
   if(s==='INFLOWS'){
    check(a.length<=8&&(!item||a.length>=3))
    d.type=up(a[3]||(same(d.target,'FLOW')?'FLOW':'CONCEN'))
    check((same(d.target,'FLOW')?['FLOW']:['MASS','CONCEN']).includes(d.type))
    d.series=decodeID(a[2]);d.pattern=decodeID(a[7])
    d.values=[a[4]??'1',a[5]??'1',a[6]??'0']
   }else{
    check(a.length<=7&&(!item||a.length>=3))
    d.average=a[2]||''
    d.values=Array.from({length:4},(_,i)=>decodeID(a[3+i]))
   }
  }else if(loading.includes(s)){
   check(a.length<=7&&(!item||a.length>=3))
   d.id=a[0]||ids('LANDUSES')[0]||''
   d.target=a[1]||ids('POLLUTANTS')[0]||''
   d.type=item?(s==='BUILDUP'?buildup:washoff).find(k=>up(a[2]).startsWith(k)):s==='BUILDUP'?'POW':'EMC'
   check(!!d.type)
   d.values=[a[3]??'',a[4]??'0',a[5]??(s==='BUILDUP'?'1':'0'),a[6]??(s==='BUILDUP'?'AREA':'0')]
   if(d.type==='EXT')d.values[2]=decodeID(d.values[2])
  }else if(s==='POLLUTANTS'){
   check(a.length<=11&&a.length!==8&&(!item||a.length>=6))
   d.values=defaults([freshId('P_',table[s]),'MG/L','0','0','0','0','NO','*','0','0','0'])
  }else if(s==='LANDUSES'){
   check(!item||[1,4].includes(a.length))
   d.values=defaults([freshId('LU_',table[s]),'0','0','0'])
  }
 }
 function usesOf(s,name){
  const p=s==='PATTERNS',lu=s==='LANDUSES'
  const columns=p?{AQUIFERS:[13],INFLOWS:[7],DWF:[3,4,5,6]}:
     lu?{BUILDUP:[0],WASHOFF:[0]}:{POLLUTANTS:[7],BUILDUP:[1],WASHOFF:[1],DWF:[1],INFLOWS:[1],TREATMENT:[1]}
  const sections=Object.keys(columns).filter(k=>by[k].some(r=>columns[k].some(i=>same(name,r.a[i]))))
  if(p){
   if(model.rows('EVAPORATION').some(a=>same(a[0],'RECOVERY')&&same(a[1],name)))sections.push('EVAPORATION')
  }else{
   const k=lu?'COVERAGES':'LOADINGS'
   if(by[k].some(r=>r.a.some((v,j)=>j%2===1&&same(name,v))))sections.push(k)
   if(!lu&&by.TREATMENT.some(r=>up(r.a.slice(2).join(' ')).split(/[^A-Z_0-9]/).some(x=>same(name,x)||same('R_'+key(name),x))))sections.push('TREATMENT')
  }
  return [...new Set(sections)]
 }
 function checkWater(d,item,remove,{require,note,number,ref,unique,identifier,add}){
  const s=d.s,rows=item?.rows||[],a=rows[0]?.a||[],v=d.values?.map(clean)
  if(item&&family.includes(s)){
   const id=s==='PATTERNS'?d.id:v[0]
   const modified=s==='PATTERNS'?!same(d.type,a[1]):s==='POLLUTANTS'&&!same(v[1],a[1])
   const deps=usesOf(s,item.tag)
   if(deps.length){
    if(remove||!same(id,item.tag)||modified)throw Error(t('当前编号或单位仍被引用，请先取消关联','ID or units still referenced. Reassign first')+' · '+deps.join(', '))
    note(t('改动会作用于以下分区','Edits affect')+' · '+deps.join(', '))
   }
  }
  if(remove)return
  if(s!=='PATTERNS'&&(!upstream.includes(s)||!same(d.target,'FLOW'))&&option('IGNORE_QUALITY')==='YES')note('当前关闭了水质计算。','Water quality is currently disabled.')
  const vals=(fields,minimum,base)=>{
   let n=fields.length
   while(n>Math.max(minimum,a.length)&&fields[n-1]===base[n-1])n--
   return fields.slice(0,n)
  }
  if(s==='PATTERNS'){
   identifier(d.id);unique(q=>same(q.tag,d.id))
   require(patternLen(d.type)===v.length&&v.length,'时段数不符。','Wrong factor count.')
   require(!String(d.description||'').split(/\r\n?|\n/).some(x=>bytes(x)>940||/[\x00-\x08\x0b-\x1f]/.test(x)),'请缩短说明或移除控制字符。','Shorten the description or remove control characters.')
   v.forEach((x,i)=>number(x,patternName(d.type,i,en),0))
   if(Math.abs(v.reduce((a,b)=>a + +b,0)/v.length-1)>1e-6)note('平均倍数不为 1，均值或总量可能改变。','The mean multiplier is not 1. Averages or totals may change.')
   let start=0
   for(let i=0;start<v.length;i++){
    const n=rows[i]?rows[i].a.length-(i?1:2):12
    if(i>=rows.length&&rows.length&&v.slice(start).every(x=>x==='1'))break
    add([d.id,...(i?[]:[d.type]),...v.slice(start,start+n)],rows[i]?.line)
    start+=n
   }
  }else if(pairs.includes(s)){
   const cover=s==='COVERAGES'
   ref('SUBCATCHMENTS',d.id);unique(q=>same(q.tag,d.id))
   const fields=[],used=new Set()
   require(d.pairs.length,'至少添加一项。','Add at least one entry.')
   let total=0
   for(const p of d.pairs){
    ref(cover?'LANDUSES':'POLLUTANTS',p.id)
    require(!used.has(key(p.id)),'同一分区内项目重复。','Duplicate entry in this subcatchment.')
    used.add(key(p.id));number(p.amount,p.id,0,cover?100:Infinity)
    fields.push(p.id,p.amount);total+=+p.amount
   }
   if(cover){
    require(total<=100+1e-8,'各用地合计不能超过 100%。','Combined land cover exceeds 100%.')
    if(total<100-1e-8)note('未指定用地的部分没有对应的地表污染累积与冲刷。','Unassigned area has no land-use buildup or washoff.')
   }
   let start=0
   for(let i=0;start<fields.length;i++){
    const n=rows[i]?rows[i].a.length-1:2
    add([d.id,...fields.slice(start,start+n)],rows[i]?.line)
    start+=n
   }
  }else if(upstream.includes(s)||loading.includes(s)){
   const node=upstream.includes(s),flow=node&&same(d.target,'FLOW')
   ref(node?'NODE':'LANDUSES',d.id)
   if(!flow)ref('POLLUTANTS',d.target)
   else require(!includes(ids('POLLUTANTS'),'FLOW'),'污染物 FLOW 与流量关键字冲突。','A pollutant called FLOW is ambiguous.')
   unique(q=>same(q.rows[0].a[0],d.id)&&same(q.rows[0].a[1],d.target))
   if(node&&option('IGNORE_ROUTING')==='YES')note('当前关闭了管网演算。','Routing is currently disabled.')
   if(node&&!flow&&d.type!=='MASS'&&!by[s].some(r=>r!==rows[0]&&same(r.a[0],d.id)&&same(r.a[1],'FLOW')))note('此处未指定同类型流量，请核实对应来水。','Check the associated flow. This node has no FLOW record of this kind.')
   if(s==='INFLOWS'){
    require((flow?['FLOW']:['CONCEN','MASS']).includes(d.type),'入流类型与变量不符。','Invalid inflow type for this constituent.')
    if(d.series)ref('TIMESERIES',d.series)
    if(d.pattern)ref('PATTERNS',d.pattern)
    if(d.type==='MASS'){
     number(v[0],t('单位系数','Units factor'))
     require(+v[0]>0,'单位系数必须大于 0。','The units factor must be positive.')
    }
    number(v[1],t('缩放','Scale'))
    number(v[2],t('基线','Baseline'),flow?-Infinity:0)
    if(!d.series&&+v[2]===0)note('无时间序列且基线为零，此项不产生入流。','No series and zero baseline. This entry adds no inflow.')
    const series=d.series?(same(d.series,a[2])?a[2]:d.series):'""'
    const row=[d.id,d.target,series,d.type,...v]
    if(d.pattern)row.push(d.pattern)
    add(vals(row,3,['','','',flow?'FLOW':'CONCEN','1','1','0']),rows[0]?.line)
   }else if(s==='DWF'){
    number(d.average,t('平均值','Average'),flow?-Infinity:0)
    const used=new Set(),fields=[d.id,d.target,d.average]
    for(const [i,id] of v.entries()){
     if(id){
      ref('PATTERNS',id)
      const kind=curveType(id)
      require(patternLen(kind)&&!used.has(kind),'一个周期只能选择一个模式，不能让后项覆盖前项。','Use one pattern per period. A later one would override the first.')
      used.add(kind)
     }
     if(id||i+3<a.length||v.slice(i+1).some(Boolean))fields.push(id?(same(a[3+i],id)?a[3+i]:id):'""')
    }
    add(fields,rows[0]?.line)
   }else{
    const b=s==='BUILDUP'
    require((b?buildup:washoff).includes(d.type),'未知的函数形式。','Unknown function type.')
    const row=[d.id,d.target,d.type]
    if(d.type==='NONE'){add(a.length>3&&same(a[2],'NONE')?[...row,...a.slice(3)]:row,rows[0]?.line);return}
    number(v[0],'C1',0);number(v[1],'C2',b?0:-10,b?Infinity:10)
    if(b){
     if(d.type==='EXT')ref('TIMESERIES',v[2])
     else number(v[2],'C3',0)
     if(d.type==='POW'&&+v[2]!==0)number(v[2],'C3',.01,10)
     require(['AREA','CURB'].includes(up(v[3])),'请选择面积或路缘长度。','Select area or curb length.')
     if(same(v[3],'CURB'))note('请核实有关汇水区的路缘长度。长度为零时无对应累积。','Check each relevant curb length. Zero curb length means no corresponding buildup.')
    }else{
     number(v[2],t('清扫效率','Sweeping efficiency'),0,100)
     number(v[3],t('处理效率','Removal efficiency'),0,100)
    }
    add(vals([...row,...v],b?7:5,['','','','','','0','0']),rows[0]?.line)
   }
  }else{
   const pollut=s==='POLLUTANTS',f=Inp.fields(s,en?'en':'zh')
   identifier(v[0]);unique(q=>same(q.tag,v[0]))
   if(pollut){
    require(!['FLOW','*'].includes(key(v[0])),'污染物编号不可用 FLOW 或 *。','FLOW and * are reserved here.')
    require(chemUnits.includes(up(v[1])),'请选择浓度单位。','Choose concentration units.')
    for(const i of [2,3,4,5,8,9,10])number(v[i],f[i],i===5?-Infinity:0)
    require(['NO','YES'].includes(up(v[6])),'请选择是否仅随融雪产生。','Choose the snow-only setting.')
    if(v[7]!=='*'){
     ref('POLLUTANTS',v[7])
     const seen=new Set([key(v[0])])
     for(let id=v[7];id&&id!=='*';){
      require(!seen.has(key(id)),'伴生污染物存在循环。','Circular co-pollutant chain.')
      seen.add(key(id));id=by.POLLUTANTS.find(x=>same(x.a[0],id))?.a[7]
     }
    }else require(+v[8]===0,'请指定伴生污染物，或将比例设为 0。','Choose a co-pollutant or set its fraction to zero.')
    if(+v[5]<0)note('负衰减表示增长，请核实。','Negative decay implies growth. Check this value.')
    const fields=vals(v,6,['','','','','','','NO','*','0','0','0'])
    if(fields.length===8)fields.push(v[8])
    add(fields,rows[0]?.line)
   }else{
    number(v[1],f[1],0);number(v[2],f[2],0,1);number(v[3],f[3],0)
    add(a.length===1&&v.slice(1).every(x=>x==='0')?v.slice(0,1):v,rows[0]?.line)
   }
  }
 }
 function readLid(d,rows,a){
  if(d.s==='LID_CONTROLS'){
   d.id=a[0]||freshId('LID_',table.LID_CONTROLS)
   d.type=rows.length?up(a[1]):'RG'
   assertion(!rows.length||a.length===2&&Object.hasOwn(lidSections,d.type),'syntax')
   d.layers=rows.length?rows.slice(1).map(row=>{
    const kind=up(row.a[1])
    assertion(lidSections[d.type].includes(kind)&&row.a.length===lidCount[kind]+2,'syntax')
    return {kind,values:row.a.slice(2),line:row.line}
   }):lidDefault(d.type)
  }else{
   assertion(!rows.length||a.length>=8&&a.length<=10,'syntax')
   const v=[ids('SUBCATCHMENTS').find(id=>!by.LID_USAGE.some(r=>same(r.a[0],id)))||ids('SUBCATCHMENTS')[0]||'',
     ids('LID_CONTROLS')[0]||'','1','','','0','0','0','','']
   d.values=v.map((x,i)=>a[i]??x)
   if(a[8]&&a[8]!=='*')assertion(/^"[^"]+"$|^[^"]+$/.test(a[8]),'syntax')
   d.values[8]=a[8]==='*'?'':decodeID(a[8])
   if(a[9]==='*')d.values[9]=''
  }
 }
 function lidArea(d){
  const v=d.values
  const subs=model.rows('SUBCATCHMENTS').filter(r=>same(v[0],r[0]))
  const basin=subs[0],others=by.LID_USAGE.filter(r=>r!==table.LID_USAGE[d.index]?.rows[0]&&same(r.a[0],v[0]))
  const area=+basin?.[3]*(us?43560:10000)
  let existing=0,share=0,bad=subs.length!==1||!(area>0)||!Number.isFinite(area)
  for(const {a} of others){
   if(a[2]==='0')continue
   if(!/^\d+$/.test(a[2])||!finite(a[3])||+a[3]<=0||!finite(a[6])||+a[6]<0||+a[6]>100)bad=true
   existing+=a[2]*a[3];share+=+a[6]
  }
  const own=v[2]*v[3],total=own+existing
  return {area,existing,own,total,share,claimed:share+(+v[2]?+v[6]:0),bad,impervious:+basin?.[4],others}
 }
 function checkLid(d,item,remove,{require,note,number,ref,unique,identifier,add}){
  const rows=item?.rows||[],a=rows[0]?.a||[]
  if(d.s==='LID_CONTROLS'){
   const links=item?by.LID_USAGE.filter(r=>same(r.a[1],item.tag)):[]
   require(!remove||!links.length,'尚有布设记录。请先移除或转接布设。','Remove or reassign the linked usage records first.')
   if(remove)return []
   identifier(d.id);unique(x=>same(x.tag,d.id))
   const type=d.type,allowed=lidSections[type]
   require(Array.isArray(allowed)&&(!item||same(type,a[1])),'请新建设施来改变类型。','Create a new control to change type.')
   add([d.id,type],rows[0]?.line)
   const map={}
   for(const layer of d.layers){
    const k=layer.kind,v=layer.values.map(clean)
    require(allowed.includes(k)&&!map[k]&&v.length===lidCount[k],'构造层不适用、重复或字段数量有误。','Unsupported or duplicate layer, or wrong field count.')
    const labels=Inp.fields('LID_CONTROLS',en?'en':'zh',['',k])
    v.forEach((x,i)=>number(x,k+' · '+labels[i+2],0))
    if(k==='SURFACE'){
     require(+v[1]<1,'植被体积占比须小于 1。','Vegetation volume fraction must be below 1.')
     if(type==='VS')require(+v[0]>0&&+v[2]>0&&+v[3]>0,'植草沟的高度、糙率与坡度须大于 0。','A swale needs positive depth, roughness and slope.')
     if(+v[0]===0&&+v[1]>0)note('表层为零时，求解器会忽略植被体积。','At zero surface depth the solver ignores vegetation volume.')
    }
    if(k==='SOIL'){
     require(+v[0]>0&&+v[4]>0,'土层厚度与饱和导水率须大于 0。','Soil depth and saturated conductivity must be positive.')
     require(+v[3]<+v[2]&&+v[2]<+v[1]&&+v[1]<=1,'请满足萎蔫点 < 田间持水率 < 孔隙率 ≤ 1。','Require wilting point < field capacity < porosity ≤ 1.')
    }
    if(k==='PAVEMENT')require(+v[0]>0&&+v[1]>0&&+v[2]<1&&+v[3]>0,'铺层厚度、孔隙比、渗透率须为正，不透水比例须小于 1。','Pavement needs positive depth, void ratio and permeability, with impervious fraction below 1.')
    if(k==='STORAGE'){
     require(+v[0]>0&&+v[1]>0,'蓄水层厚度和孔隙比须为正。','Storage depth and void ratio must be positive.')
     if(type==='RB'&&(+v[2]||+v[3]))note('雨水桶不模拟底部下渗或堵塞。','Rain barrels do not model bottom infiltration or clogging.')
    }
    if(k==='DRAINMAT')require(+v[0]>0&&+v[1]>0&&+v[1]<=1,'排水垫层厚度须为正，孔隙率需大于 0 且不超过 1。','Use positive mat depth and a void fraction above 0 and at most 1.')
    if(k==='DRAIN'&&type!=='RB'&&+v[3]>0)note('排水延迟仅对雨水桶生效。','Drain delay applies only to rain barrels.')
    map[k]=v
    add([d.id,k,...v],layer.line)
   }
   for(const k of allowed)require(lidOptional(type,k)||map[k],'缺少构造层 · '+k,'Missing layer · '+k)
   if(map.DRAIN)require(+map.DRAIN[2]<=+(map.STORAGE?.[0]||0),'排水偏移不能超过蓄水层深度。','Drain offset exceeds storage depth.')
   if(links.length)note('这是共享构造，影响 '+links.length+' 条布设。','This control affects '+links.length+' usage records.')
   if(item&&!same(item.tag,d.id)){
    require(!model.sections().some(k=>k!=='LID_USAGE'&&k.startsWith('LID_USAGE')),'请先核实非标准的布设分区名。','Review nonstandard LID usage sections first.')
    return links.map(r=>({line:r.line,fields:r.a.map((x,i)=>i===1?clean(d.id):x)}))
   }
   return []
  }
  if(remove)return []
  const v=d.values.map(clean)
  const f=Inp.fields('LID_USAGE',en?'en':'zh')
  ref('SUBCATCHMENTS',v[0]);ref('LID_CONTROLS',v[1])
  const definitions=table.LID_CONTROLS.filter(q=>same(q.tag,v[1]))
  const lid=draft('LID_CONTROLS',definitions[0].index)
  require(!lid.locked,'需先核实关联的设施构造。','Review the linked control first.')
  // Do not place a broken control just because its name exists.
  proposed(lid)
  require(/^\d+$/.test(v[2])&&+v[2]<=2147483647,'数量须为非负整数且不超过 2147483647。','Use a non-negative integer up to 2147483647.')
  number(v[3],f[3],0);number(v[4],f[4],0);number(v[5],f[5],0,100);number(v[6],f[6],0,100)
  require(['0','1'].includes(v[7]),'回流开关仅可填 0 或 1。','Return flag must be 0 or 1.')
  require(+v[3]>0||+v[2]===0,'启用时单体面积须大于 0。','Active units need a positive area.')
  if(+v[2]===0)note('数量为零时引擎不模拟此行。','The engine skips this row when unit count is zero.')
  if(lid.type==='VS'&&+v[2])require(+v[4]>0,'植草沟宽度须大于 0。','Swales require positive width.')
  const m=lidArea(d)
  require(!m.bad,'请核对汇水区面积、重复编号及已有布设。','Check catchment area, duplicate IDs and existing placements.')
  require(m.total<=m.area+1e-8,'设施总面积超过汇水区。','Combined LID area exceeds subcatchment area.')
  require(m.claimed<=100+1e-8,'来自非设施硬地的接水比例之和超过 100%。','Total capture of non-LID impervious runoff exceeds 100%.')
  if(+v[2]&&+v[6]&&(m.impervious===0||m.total>.999*m.area))note('没有可供接入的非设施硬地，请核实接水比例。','No remaining non-LID impervious area. Check capture.')
  if(+v[7]&&m.impervious>=99.9)note('不透水率达到 99.9%，引擎会关闭回流透水区。','At 99.9% imperviousness or more, the engine disables pervious return.')
  if(m.others.some(r=>same(r.a[1],v[1])))note('同一分区另有同名设施，核对是否重复布设。','Another row uses this control in the same subcatchment. Check for duplicate placement.')
  if(v[9]){
   const n=includes(ids('NODE'),v[9]),c=includes(ids('SUBCATCHMENTS'),v[9])
   require(n!==c&&!same(v[9],v[0]),'排水去向无效、同名或指向自身。','Drain destination is missing, ambiguous or self-referential.')
  }
  if(v[8]){
   require(!/[";\r\n*?]/.test(v[8])&&bytes(v[8])<=258,'请填写报告文件路径，不含引号、通配符或分号。','Use a report path without quotes, wildcards or semicolons.')
   const filename=x=>key(x).replaceAll('\\','/').split('/').at(-1)
   require(!by.LID_USAGE.some(r=>r!==rows[0]&&r.a[8]&&filename(r.a[8])===filename(v[8]))&&
    !model.rows('FILES').some(r=>same(r[0],'SAVE')&&filename(r[2])===filename(v[8])),'输出文件名重复。','Duplicate output filename.')
  }
  const fields=v.slice(0,8)
  if(v[8]||v[9]||a.length>8)fields.push(v[8]?(decodeID(a[8])===v[8]?a[8]:'"'+v[8]+'"'):'*')
  if(v[9]||a.length>9)fields.push(v[9]||'*')
  add(fields,rows[0]?.line)
  return []
 }
 function readClimate(d,rows,a){
  const s=d.s,check=v=>assertion(v,'syntax')
  if(s==='SNOWPACKS'){
   d.id=a[0]||freshId('SNOW_',table[s])
   d.snow=rows.length?rows.map(r=>{
    const type=up(r.a[1])
    check(snows.includes(type)&&r.a.length>=8&&r.a.length<=9&&(type==='REMOVAL'||r.a.length===9))
    return {type,values:Array.from({length:7},(_,i)=>r.a[i+2]||''),line:r.line}
   }):snows.slice(0,3).map(snowLine)
   return
  }
  const temp=s==='TEMPERATURE',types=temp?tempTypes:evapTypes
  const busy=(type,mode)=>by[s].some(r=>climateGroup(s,up(r.a[0]),up(r.a[1]))===climateGroup(s,type,mode))
  d.type=a.length?up(a[0]):types.find(x=>!busy(x,'IMPERV'))||(temp?'ADC':'CONSTANT')
  check(types.includes(d.type))
  const adc=d.type==='ADC',wind=d.type==='WINDSPEED'
  d.mode=adc||wind?(a.length?up(a[1]):wind?'MONTHLY':busy('ADC','IMPERV')?'PERV':'IMPERV'):''
  check(!wind||['MONTHLY','FILE'].includes(d.mode))
  check(!adc||['IMPERV','PERV'].includes(d.mode))
  d.values=climateFields(s,d.type,d.mode,ids('TIMESERIES')[0])
  if(a.length){
   const fields=a.slice(d.mode?2:1)
   const file=temp&&d.type==='FILE'
   check(fields.length===d.values.length||file&&fields.length===1)
   if(file)check(/^"[^"]+"$|^[^"]+$/.test(fields[0]))
   d.values=d.values.map((x,i)=>fields[i]||'')
   if(file)d.values[0]=decodeID(d.values[0])
  }
 }
 function checkClimate(d,item,remove,{require,note,number,ref,unique,identifier,add}){
  const s=d.s,a=item?.rows[0].a||[],existing=by.TEMPERATURE.some(r=>same(r.a[0],'FILE'))
  if(s==='SNOWPACKS'){
   const links=item?model.rows('SUBCATCHMENTS').filter(row=>same(row[8],item.tag)):[]
   if(links.length){
    require(!remove&&same(d.id,item.tag),'此积雪组已关联汇水区。请先解除关联再改名或删除。','Detach linked subcatchments before renaming or removing a snow pack.')
    note('同时影响引用此组的汇水区。','This will affect all linked subcatchments.')
   }
   if(remove)return
   identifier(d.id);unique(q=>same(q.tag,d.id))
   const used=new Set()
   for(const row of d.snow){
    const v=row.values.map(clean),k=row.type
    require(snows.includes(k)&&!used.has(k),'积雪组有重复或无效分区。','Duplicate or invalid snow surface.')
    used.add(k)
    if(k==='REMOVAL'){
     number(v[0],t('清运阈值','Removal depth'),0)
     v.slice(1,6).forEach((x,i)=>number(x,k+' '+(i+1),0,1))
     require(v.slice(1,6).reduce((a,b)=>a + +b,0)<=1+1e-12,'清运比例总和不能超过 1。','Removal fractions must total at most 1.')
     if(v[6]||+v[5]>0)ref('SUBCATCHMENTS',v[6])
     if(+v[5]>0){
      const r=model.rows('SUBCATCHMENTS').find(x=>same(x[0],v[6]))
      require(!!r[8]&&includes(ids('SNOWPACKS'),r[8])&&+r[4]<100&&!same(r[8],d.id),'接收汇水区需另有积雪组及透水面积。','Receiving subcatchment needs its own snow pack and pervious area.')
     }
     if(!v[6])v.pop()
    }else{
     v.forEach((x,i)=>number(x,k+' '+(i+1),i===2?-Infinity:0,i===3||i===6&&k==='PLOWABLE'?1:Infinity))
     require(+v[0]<=+v[1],'最小融化系数不能超过最大值。','Minimum melt coefficient exceeds maximum.')
     require(+v[5]<=v[3]*v[4]+1e-10,'初始自由水超出雪层持水上限。','Initial free water exceeds the snowpack capacity.')
    }
    add([d.id,k,...v],row.line)
   }
   require(snows.slice(0,3).some(x=>used.has(x)),'请至少指定一个积雪表面。','Specify at least one snow surface.')
   if(!links.length)note('尚未关联。请在汇水区的积雪组栏填入此编号。','Not linked yet. Set this snow pack ID in Subcatchments.')
   if(!by.TEMPERATURE.some(r=>['FILE','TIMESERIES'].includes(up(r.a[0])))||option('IGNORE_SNOWMELT')==='YES')note('请核实气温来源并启用融雪。','Check temperature data and enable snowmelt.')
   return
  }
  const type=d.type,temp=s==='TEMPERATURE',mode=d.mode,v=d.values.map(clean)
  const empty=temp&&type==='NONE'
  if(empty||temp&&['TIMESERIES','FILE'].includes(up(a[0]))&&(remove||!['TIMESERIES','FILE'].includes(type))){
   const src=by.TEMPERATURE.filter(r=>['TIMESERIES','FILE'].includes(up(r.a[0])))
   require(!empty||!item||src.includes(item.rows[0]),'请在气温来源记录选择无数据。','Select No data on the temperature source record.')
   require(!src.length||src.length===1&&src[0]===item?.rows[0],'已有其他气温来源，请先在原表核对。','Review the other temperature source in the table first.')
   require(!by.EVAPORATION.some(r=>['FILE','TEMPERATURE'].includes(up(r.a[0])))&&!by.TEMPERATURE.some(r=>same(r.a[0],'WINDSPEED')&&same(r.a[1],'FILE')),
    '蒸发或风速依赖气象文件，请先更改相关设置。','Change evaporation or wind settings that rely on a climate file first.')
   require(option('IGNORE_SNOWMELT')==='YES'||!model.rows('SUBCATCHMENTS').some(r=>r[8]&&r[8]!=='*'),
    '汇水区使用了积雪组。请保留气温，或先明确关闭融雪。','A subcatchment uses a snow pack. Keep the temperature source or explicitly disable snowmelt first.')
   if(empty){
    note(item?'应用将只移除气温来源，保留时序对象及外部文件。':'当前未指定气温来源。',item?'Apply removes only the temperature source, retaining series and files.':'No temperature source set.')
    return
   }
  }
  if(temp&&same(a[0],'FILE')&&(remove||type!=='FILE')){
   const dependent=by.EVAPORATION.some(row=>['FILE','TEMPERATURE'].includes(up(row.a[0])))||
    by.TEMPERATURE.some(row=>same(row.a[0],'WINDSPEED')&&same(row.a[1],'FILE'))
   require(!dependent,'蒸发或风速仍依赖气象文件。','Evaporation or wind still requires this climate file.')
  }
  if(remove)return
  const role=climateGroup(s,type,mode)
  require((temp?tempTypes:evapTypes).includes(type)&&v.length===climateRow(s,type,mode),'请核实气象项目与参数数目。','Check the climate variable and value count.')
  require(!table[s].some(q=>q!==item&&climateGroup(s,up(q.rows[0].a[0]),up(q.rows[0].a[1]))===role),'该类参数已存在。请修改已有记录。','This setting already exists. Edit the existing record.')
  if(!temp&&['FILE','TEMPERATURE'].includes(type)||temp&&type==='WINDSPEED'&&mode==='FILE')
   require(existing,'请先到气温与风雪指定气象文件。','Select a climate file under Climate first.')
  if(type==='TIMESERIES')ref('TIMESERIES',v[0])
  else if(type==='RECOVERY'){
   ref('PATTERNS',v[0])
   require(curveType(v[0])==='MONTHLY','土壤恢复请用逐月模式。','Choose a monthly recovery pattern.')
  }else if(type==='DRY_ONLY')require(['YES','NO'].includes(up(v[0])),'请选择是或否。','Choose Yes or No.')
  else if(temp&&type==='FILE'){
   require(v[0]&&!/[";\r\n]/.test(v[0])&&bytes(v[0])<=258,'请填写有效路径，不含双引号或分号。','Enter a path without quotes or semicolons.')
   if(v[1])require(v[1]==='*'||dateValid(v[1]),'起始日期应为 MM/DD/YYYY 或 *。','Use MM/DD/YYYY or * for the starting date.')
   else v.pop()
   v[0]=a[1]&&decodeID(a[1])===v[0]?a[1]:'"'+v[0]+'"'
   note('这里只核对路径写法。运行前请核实气象文件格式和日期。','Only path syntax is checked here. Verify climate file contents and dates before running.')
  }else if(type==='SNOWMELT'){
   v.forEach((x,i)=>number(x,type+' '+(i+1),[1,2].includes(i)?0:-Infinity,[1,2].includes(i)?1:Infinity))
   require(Math.abs(+v[4])<89.99,'纬度绝对值须小于 89.99°。','Latitude must be strictly between −89.99° and 89.99°.')
  }else if(type==='ADC'){
   require(['IMPERV','PERV'].includes(mode),'请选择地表。','Select a surface.')
   v.forEach((x,i)=>number(x,'ADC '+(i+1),0,1))
   if(v.some((x,i)=>i&&+x<+v[i-1]))note('消退曲线随深度应当不减，请复核。','Review decreasing snow coverage at greater depth.')
  }else{
   if(type==='WINDSPEED')require(['MONTHLY','FILE'].includes(mode),'请选择风速来源。','Choose a wind source.')
   v.forEach((x,i)=>number(x,type+' '+(i+1),0))
  }
  add([type,...(mode?[mode]:[]),...v],item?.rows[0].line)
 }
 function draft(s,index=-1){
  assertion(keys.includes(s),'Section')
  const item=table[s][index],rows=item?.rows||[],a=rows[0]?.a||[]
  const d={s,index}
  if(index!==-1&&!item)throw Error('Record')
  try{
   if(rows.some(r=>r.unsafe))throw Error('quote')
   if(s==='CONTROLS')Object.assign(d,item?readRule(rows):{id:freshId('RULE_',table[s]),priority:'',when:[newWhen()],yes:[newAct()],no:[]})
   if(water.includes(s))readWater(d,rows,a)
   if(climate.includes(s))readClimate(d,rows,a)
   if(lids.includes(s))readLid(d,rows,a)
   if(s==='AQUIFERS'||s==='GROUNDWATER'){
    const aq=s==='AQUIFERS',max=14
    if(a.length>max)throw Error('syntax')
    const v=Array.from({length:max},(_,i)=>a[i]||'')
    if(!item){
     v[0]=aq?freshId('AQ_',table[s]):ids('SUBCATCHMENTS').find(x=>!table[s].some(q=>same(q.tag,x)))||''
     if(!aq){v[1]=ids('AQUIFERS')[0]||'';v[2]=ids('NODE')[0]||'';v[10]='*'}
    }
    d.values=v
   }
   if(s==='TREATMENT'||s==='GWF'){
    const tr=s==='TREATMENT',m=tr&&item?/^([RC])\s*=\s*(.*)$/i.exec(a.slice(2).join(' ')):null
    if(item&&tr&&!m)throw Error('syntax')
    if(item&&!tr&&!['LAT','LATERAL','DEEP'].includes(up(a[1])))throw Error('syntax')
    Object.assign(d,{id:a[0]||ids(tr?'NODE':'GROUNDWATER')[0]||'',target:!tr&&up(a[1])==='LAT'?'LATERAL':a[1]||(tr?ids('POLLUTANTS')[0]:'LATERAL')||'',mode:m?up(m[1]):'R',expr:m?m[2]:a.slice(2).join(' ')})
   }
   if(s==='HYDROGRAPHS'){
    const gauge=rows.filter(x=>x.a.length===2)
    if(item&&gauge.length!==1)throw Error('gage')
    Object.assign(d,{id:a[0]||freshId('UH_',table[s]),gage:gauge[0]?.a[1]||ids('RAINGAGES')[0]||'',gageLine:gauge[0]?.line,
       legacy:item&&rows.some(x=>x.a.length>=11),responses:item?rows.filter(x=>x.a.length!==2).flatMap(readHydrograph):[response()]})
   }
   if(s==='RDII'){
    if(a.length>3)throw Error('syntax')
    Object.assign(d,{id:a[0]||ids('NODE').find(x=>!table[s].some(q=>same(q.tag,x)))||'',group:a[1]||ids('HYDROGRAPHS')[0]||'',area:a[2]||''})
   }
   if(s==='ADJUSTMENTS'){
    const type=item?adjust(a[0]):adjustments.find(x=>!table[s].some(q=>q.tag===x))||adjustments[0]
    if(!type||a.length>13)throw Error('syntax')
    Object.assign(d,{type,values:Array.from({length:12},(_,i)=>item?a[i+1]||'':adjustments.indexOf(type)<2?'0':'1')})
   }
   if(s==='REPORT'){
    const type=item?.tag||reportTypes.find(x=>!table[s].some(v=>v.tag===x))||'NODES',single=reportTypes.indexOf(type)>=3
    const items=rows.flatMap(r=>r.a.slice(1))
    if(item&&(!items.length||items.length>1&&(single||items.some(x=>['ALL','NONE'].includes(up(x))))))throw Error('syntax')
    Object.assign(d,{type,scope:single?up(items[0]||'YES'):!item?'ALL':['NONE','ALL'].includes(up(items[0]))?up(items[0]):'SOME',items:single||!item||['NONE','ALL'].includes(up(items[0]))?[]:items})
   }
  }catch(_){d.locked=true}
  return d
 }
 const reportCategory=type=>({NODES:'NODE',LINKS:'LINK',SUBCATCHMENTS:'SUBCATCHMENTS'})[type]
 const varset=s=>s==='GWF'?gwVars:[...treatmentVars,...ids('POLLUTANTS').map(key).filter(x=>mathNames.test(x)).flatMap(x=>[x,'R_'+x])]
 function proposed(d,remove=false){
  const s=d.s,item=table[s]?.[d.index],rows=item?.rows||[],warn=[],out=[]
  const require=(v,z,e)=>assertion(v,t(z,e))
  const note=(z,e)=>warn.push(t(z,e))
  const number=(n,label,min=-Infinity,max=Infinity)=>{
   assertion(finite(n)&&Number(n)>=min&&Number(n)<=max,label+' · '+t('需要有效数值','Enter a valid number')+(Number.isFinite(min)?' ≥ '+min:'')+(Number.isFinite(max)?' ≤ '+max:''))
  }
  const ref=(type,x)=>{
   assertion(clean(x)&&includes(ids(type),x),t('找不到引用','Unknown reference')+' · '+type+' '+clean(x))
   if(type==='TIMESERIES')require(!rainSeries.has(key(x)),'雨量计已使用此序列。请另建独立序列。','A rain gage uses this series. Create a separate series.')
  }
  const unique=(fn)=>require(!table[s].some(v=>v!==item&&fn(v)),'该编号或组合已存在。','This identifier or combination already exists.')
  const identifier=x=>require(clean(x)&&!/[\x00-\x20;"[\]]/.test(clean(x))&&bytes(clean(x))<=31,'编号须为 1–31 字节，不能带空格、分号、引号或方括号。','Use a 1–31 byte ID without spaces, semicolons, quotes or brackets.')
  const add=(a,ln)=>{
   const fields=a.map(clean)
   require(fields.every(x=>x&&!/[\r\n;\x00]/.test(x)),'有缺项、换行或分号。','Missing field, line break or semicolon.')
   const row=fields.join(' ')
   require(fields.length<=40&&bytes(row)<=1000,'行太长，最多 40 项，建议精简公式。','Line too long. Limit each line to 40 fields and shorten expressions.')
   out.push({fields,line:ln})
  }
  require(!d.locked,'不支持无损转写，请从原文编辑。','Use source mode to preserve this syntax.')
  require(d.index===-1||!!item,'记录已改变，请重新选择。','Record changed. Select it again.')
  require(!remove||!!item,'尚未保存。','This item is not saved.')
  const aliases={CONTROLS:'CONTROL',TREATMENT:'TREATMENT',AQUIFERS:'AQUIFER',GROUNDWATER:'GROUNDWATER',GWF:'GWF',HYDROGRAPHS:'HYDROGRAPH',RDII:'RDII',ADJUSTMENTS:'ADJUSTMENT',REPORT:'REPORT'}
  const prefix=aliases[s]||s.replace(/S$/,'')
  require(!model.sections().some(k=>k!==s&&k.startsWith(prefix)),'存在非标准分区名。请先在原文中核对，避免重复。','A nonstandard section name may be an alias. Review the source first.')
  if(water.includes(s))checkWater(d,item,remove,{require,note,number,ref,unique,identifier,add})
  if(climate.includes(s))checkClimate(d,item,remove,{require,note,number,ref,unique,identifier,add})
  const lidRefs=lids.includes(s)?checkLid(d,item,remove,{require,note,number,ref,unique,identifier,add}):[]
  const rename=s==='HYDROGRAPHS'&&item&&!same(item.tag,d.id)
  const used=(s==='HYDROGRAPHS'&&item)?by.RDII.filter(x=>same(x.a[1],item.tag)):[]
  if(remove&&used.length)throw Error(t('先移除或转接这些 RDII 节点','Remove or reassign these RDII nodes first')+' · '+used.map(x=>x.a[0]).join(', '))
  if(s==='TREATMENT'&&item&&(remove||!same(d.id,rows[0].a[0])||!same(d.target,rows[0].a[1]))){
   const [node,poll]=rows[0].a
   const dep=by[s].find(x=>x!==rows[0]&&same(node,x.a[0])&&up(x.a.slice(2).join(' ')).split(/[^A-Z0-9_]/).includes('R_'+key(poll)))
   if(dep)throw Error(t('其他处理式引用了当前去除率','Removal referenced by another expression')+' · '+dep.a[1])
  }
  const aqUses=s==='AQUIFERS'&&item?by.GROUNDWATER.filter(x=>same(x.a[1],item.tag)):[]
  const aqRename=!remove&&aqUses.length&&!same(item.tag,d.values[0])
  if(remove&&aqUses.length)throw Error(t('该含水层仍被引用','Aquifer still referenced')+' · '+aqUses.map(x=>x.a[0]).join(', '))
  if(s==='GROUNDWATER'&&item&&(remove||!same(item.tag,d.values[0]))&&by.GWF.some(x=>same(x.a[0],item.tag)))
   throw Error(t('请先处理该分区已有的 GWF 公式。','Resolve this subcatchment’s GWF expressions first.'))
  const disabled=k=>option('IGNORE_'+k)==='YES'
  if(!remove){
   if(s==='CONTROLS'){
    identifier(d.id);unique(x=>same(x.tag,d.id))
    require(d.when.length&&d.yes.length,'至少需要一个条件和一个成立时的动作。','Add at least one condition and one action.')
    add(['RULE',d.id],rows[0]?.line)
    const variable=v=>{
     const {type,id,attr}=v
     require(Object.hasOwn(attributes,type)&&attributes[type].includes(attr),'不支持该对象与属性组合。','Incompatible object and attribute.')
     if(type==='SIMULATION')return [type,attr]
     ref(type,id)
     if(type==='LINK'&&attr==='STATUS')require(['PUMP','CONDUIT'].some(k=>includes(ids(k),id)),'仅管道和泵有可读开关状态。','Only pumps and conduits have readable status.')
     return [type,id,attr]
    }
    for(const [i,q]of d.when.entries()){
     const lhs=variable(q.lhs),a=q.lhs.attr,x=clean(q.value)
     require(relations.includes(q.op)&&(!i||['AND','OR'].includes(q.join)),'关系符或连接词有误。','Invalid comparison or connector.')
     if(q.rhs){
      if(a!==q.rhs.attr)note('不同属性比较会触发引擎警告，请检查量纲和物理意义。','Different attributes trigger an engine warning. Check units and meaning.')
     }else if(a==='STATUS')require(['OFF','ON','OPEN','CLOSED'].includes(up(x)),'请选择开关状态。','Select a status.')
     else if(a==='DATE')require(dateValid(x),'日期应为有效的 MM/DD/YYYY。','Use a valid MM/DD/YYYY date.')
     else if(['TIME','CLOCKTIME','TIMEOPEN','TIMECLOSED'].includes(a))require(timeValid(x,a==='CLOCKTIME'),'请输入小时数或有效的 hh:mm:ss。时钟小于 24 小时。','Use decimal hours or hh:mm:ss. Clock time must be below 24 hours.')
     else if(a==='DAY'||a==='MONTH'){
      number(x,a,1,a==='DAY'?7:12)
      require(Number.isInteger(+x),'日期序号必须是整数。','Use a whole number.')
     }else number(x,a)
     add([i?q.join:'IF',...lhs,q.op,...(q.rhs?variable(q.rhs):[x])],q.line)
    }
    for(const [which,word]of [['yes','THEN'],['no','ELSE']]){
     const targets=new Set()
     for(const [i,a]of d[which].entries()){
      const {type,id,attr,method,args}=a,x=clean(args[0])
      require(actions.includes(type)&&modes(type).includes(attr),'动作与对象不匹配。','Incompatible action and device.')
      ref(type,id)
      require(!targets.has(key(id)),'同一分支内不要重复控制一条管线。','Avoid multiple actions on the same link in one branch.')
      targets.add(key(id))
      if(attr==='STATUS')require(method==='VALUE'&&stateChoices(type).includes(up(x)),'动作的开关状态不正确。','Invalid status for this action.')
      else if(method==='VALUE')number(x,attr,0,type==='PUMP'?Infinity:1)
      else if(method==='CURVE'){
       ref('CURVES',x)
       require(model.rows('CURVES').some(r=>same(r[0],x)&&['CONTROL','CONTROLS'].includes(up(r[1]))),'请选用 CONTROL 类型曲线。','Choose a CONTROL curve.')
      }else if(method==='TIMESERIES')ref('TIMESERIES',x)
      else if(method==='PID'){
       require(args.length===3,'PID 需要三个参数。','PID requires three parameters.')
       args.forEach((n,j)=>number(n,['Kp','Ti','Td'][j],j?0:-Infinity))
      }else throw Error(t('请选择调节方式。','Select a control method.'))
      add([i?'AND':word,type,id,attr,'=',...(method==='VALUE'?[]:[method]),...args],a.line)
     }
    }
    if(clean(d.priority)){number(d.priority,t('优先级','Priority'));add(['PRIORITY',d.priority],d.priorityLine)}
    if(disabled('ROUTING'))note('已忽略管网演算。','Flow routing is disabled.')
    if(!by.REPORT.some(r=>report(r.a[0])==='CONTROLS'&&up(r.a[1])==='YES'))note('若要在报告中核对动作，请在报告范围中启用 CONTROLS。','Enable CONTROLS under Reporting to log actions.')
   }
   if(s==='AQUIFERS'||s==='GROUNDWATER'){
    const aq=s==='AQUIFERS',v=d.values.map(clean)
    unique(x=>same(x.tag,v[0]))
    const field=Inp.fields(s,en?'en':'zh')
    function validateWater(row,aqs){
     const pick=(index,base)=>+(row[index]&&row[index]!=='*'?row[index]:aqs[base])
     const floor=pick(11,10),table=pick(12,11),theta=pick(13,12)
     assertion(table>=floor&&+row[3]>=table&&+row[3]>floor,row[0]+' · '+t('应满足底高程 ≤ 地下水位 ≤ 地表高程，且含水层厚度应大于零。','Check bottom ≤ water table ≤ surface and positive aquifer thickness.'))
     assertion(theta>=+aqs[2]&&theta<=+aqs[1],row[0]+' · '+t('初始含水率必须在萎蔫点与孔隙率之间。','Initial moisture must lie between wilting point and porosity.'))
    }
    if(aq){
     identifier(v[0])
     for(let i=1;i<=12;i++)number(v[i],field[i],i===10||i===11?-Infinity:0,[1,2,3,7,12].includes(i)?1:Infinity)
     require(+v[2]<+v[3]&&+v[3]<+v[1],'萎蔫点需小于田间持水率，后者又需小于孔隙率。','Require wilting point < field capacity < porosity.')
     require(+v[4]>0,'饱和导水率须大于零。','Saturated conductivity must be positive.')
     require(+v[11]>=+v[10]&&+v[12]>=+v[2]&&+v[12]<=+v[1],'水位不得低于含水层底，含水率应介于萎蔫点与孔隙率之间。','Check the water table against the bottom and moisture against wilting point and porosity.')
     if(v[13])require(model.rows('PATTERNS').some(r=>same(r[0],v[13])&&up(r[1])==='MONTHLY'),'上层蒸发模式必须是已定义的月模式。','Use a defined MONTHLY pattern.')
     else v.pop()
     aqUses.forEach(r=>validateWater(r.a,v))
     if(aqRename)warn.push(t('同步更新关联分区','Update linked subcatchments')+' · '+aqUses.map(r=>r.a[0]).join(', '))
    }else{
     ref('SUBCATCHMENTS',v[0]);ref('AQUIFERS',v[1]);ref('NODE',v[2])
     for(let i=3;i<10;i++)number(v[i],field[i],i===9?0:-Infinity)
     while(v.length>11&&!v.at(-1))v.pop()
     for(let j=10;j<v.length;j++){if(!v[j])v[j]='*';if(v[j]!=='*')number(v[j],field[j])}
     const refs=by.AQUIFERS.filter(x=>same(x.a[0],v[1]))
     require(refs.length===1,'含水层编号重复。','Ambiguous aquifer ID.')
     validateWater(v,refs[0].a)
     if(disabled('GROUNDWATER'))note('当前选项已忽略地下水。','Groundwater is disabled.')
    }
    add(v,rows[0]?.line)
   }
   if(s==='TREATMENT'||s==='GWF'){
    const treatment=s==='TREATMENT'
    ref(treatment?'NODE':'SUBCATCHMENTS',d.id)
    if(treatment){
     ref('POLLUTANTS',d.target)
     require(['R','C'].includes(d.mode),'水质公式应以 R 或 C 开头。','Treatment must start with R or C.')
     if(disabled('QUALITY')||disabled('ROUTING'))note('已忽略水质或管网演算，请核对模拟选项。','Quality or routing is disabled. Review simulation options.')
    }else{
     ref('GROUNDWATER',d.id)
     const gw=by.GROUNDWATER.filter(x=>same(x.a[0],d.id))
     require(gw.length===1&&gw[0].a.length>=11,'请核对地下水连接。每区仅一条，至少 11 项。','Check groundwater. Supply one row with 11 or more fields.')
     ref('AQUIFERS',gw[0].a[1]);ref('NODE',gw[0].a[2])
     require(['LATERAL','DEEP'].includes(up(d.target)),'请选择侧向交换或深层损失。','Select lateral exchange or deep loss.')
     if(disabled('GROUNDWATER'))note('已忽略地下水演算。','Groundwater is disabled.')
    }
    unique(x=>same(x.rows[0].a[0],d.id)&&(same(x.rows[0].a[1],d.target)||(!treatment&&up(d.target)==='LATERAL'&&up(x.rows[0].a[1])==='LAT')))
    const exp=clean(d.expr)
    require(bytes(exp)<=900&&!/[\r\n;]/.test(exp),'请使用单行公式，最长 900 字节。','Use a single expression up to 900 bytes.')
    const vars=expression(exp,varset(s),t)
    if(treatment){
     const graph=new Map(),polls=ids('POLLUTANTS')
     const deps=all=>all.filter(v=>v.startsWith('R_')&&!includes(polls,v)).map(v=>v.slice(2))
     for(const r of by[s])if(same(r.a[0],d.id)&&r!==rows[0])graph.set(key(r.a[1]),deps(up(r.a.slice(2).join(' ')).match(/[A-Z_]\w*/g)||[]))
     const p=key(d.target)
     graph.set(p,deps(vars))
     const path=new Set(),done=new Set()
     function visit(v){
      if(done.has(v))return
      assertion(!path.has(v),t('去除率循环引用','Cyclic removal reference')+' · '+v)
      assertion(graph.has(v),t('同一节点还没有此处理式','Missing treatment at this node')+' · '+v)
      path.add(v);graph.get(v).forEach(visit);path.delete(v);done.add(v)
     }
     visit(p)
     if(finite(exp))number(exp,d.mode,0,d.mode==='R'?1:Infinity)
     if(vars.includes('HRT')&&!includes(ids('STORAGE'),d.id))note('HRT 在非调蓄节点取零。','HRT is zero outside storage nodes.')
    }
    add([d.id,d.target,...(treatment?[d.mode,'=']:[]),...exp.split(/\s+/)],rows[0]?.line)
   }
   if(s==='HYDROGRAPHS'){
    identifier(d.id);ref('RAINGAGES',d.gage);unique(v=>same(v.tag,d.id))
    require(d.responses.length,'请添加一项响应。','Add a response.')
    add([d.id,d.gage],d.gageLine)
    const twelve=months.slice(1).map(()=>({})),present=new Set()
    for(const r of d.responses){
     const {period,speed}=r,tag=period+speed
     require(months.includes(period)&&speeds.includes(speed),'月份或响应类型无效。','Invalid month or response type.')
     require(!present.has(tag),'同一月份与速度只能设置一次。','Each month and response can occur only once.')
     if(period==='ALL')require(![...present].some(p=>p.endsWith(speed)),'全年默认值须放在各月覆盖值之前。','Put ALL defaults before monthly overrides for this response.')
     present.add(tag)
     const args=r.args.map(clean)
     while(args.length>3&&!args.at(-1))args.pop()
     args.forEach((n,j)=>number(n,[speed+' R','T','K','Dmax','Drec','D0'][j],0,j===0?1:Infinity))
     const [R,T,K,max=0,rec=0,initial=0]=args.map(Number)
     require(initial<=max,'初始损失不得大于最大损失。','Initial abstraction cannot exceed the maximum.')
     require(R===0||(T*3600>=1&&K*T*3600>=1),'有效响应的峰前和峰后时长至少各为 1 秒。','For an active response allow at least one second on each side of the peak.')
     require(T*(1+K)*3600<2147483647,'单位线历时过大。','Hydrograph duration is too long.')
     twelve.forEach((spec,i)=>{if(period==='ALL'||months[i+1]===period)spec[speed]=R})
     add([d.id,period,speed,...args],r.line)
    }
    for(const [i,r]of twelve.entries())assertion(Object.values(r).reduce((a,b)=>a+b,0)<=1+1e-10,months[i+1]+t(' 的 R 合计超过 1。',' total R exceeds 1.'))
    if(rename&&used.length)note(t('同步更新 RDII 节点引用','Update RDII references')+' · '+used.map(x=>x.a[0]).join(', '), 'Update RDII references · '+used.map(x=>x.a[0]).join(', '))
    if(!used.length)note('保存后在 RDII 中关联受水节点。','Assign a receiving node under RDII after saving.')
   }
   if(s==='RDII'){
    ref('NODE',d.id);ref('HYDROGRAPHS',d.group);unique(v=>same(v.tag,d.id))
    number(d.area,unit.area,0)
    if(+d.area===0)note('服务面积为零，入流量也为零。','A zero service area contributes no inflow.')
    add([d.id,d.group,d.area],rows[0]?.line)
   }
   if(s==='HYDROGRAPHS'||s==='RDII'){
    if(disabled('RDII')||disabled('ROUTING'))note('已忽略 RDII 或管网演算。','RDII or routing is disabled.')
    if(model.rows('FILES').some(v=>same(v[0],'USE')&&same(v[1],'RDII')))note('当前使用外部 RDII 文件，单位线可能不参与计算。','An external RDII file may bypass the hydrographs.')
   }
   if(s==='ADJUSTMENTS'){
    require(adjustments.includes(d.type)&&d.values.length===12,'请选择参数并填写 12 个月。','Select a variable and supply all 12 months.')
    unique(v=>v.tag===d.type)
    d.values.forEach((v,i)=>number(v,months[i+1],adjustments.indexOf(d.type)<2?-Infinity:0))
    add([d.type,...d.values],rows[0]?.line)
   }
   if(s==='REPORT'){
    require(reportTypes.includes(d.type),'选择报告选项。','Choose a report option.')
    unique(v=>v.tag===d.type)
    const cat=reportCategory(d.type)
    if(cat&&d.scope==='SOME'){
     require(d.items.length,'请至少选择一个报告对象。','Select at least one object.')
     const set=new Set()
     let pack=[d.type]
     for(const v of d.items){
      ref(cat,v)
      require(!set.has(key(v)),'报告范围有重复项。','Duplicate selection.')
      set.add(key(v))
      if(pack.length===36||bytes(pack.join(' '))+bytes(v)>920){add(pack,rows[out.length]?.line);pack=[d.type]}
      require(pack.length!==1||!/^(ALL|NONE)/.test(key(v)),'首个编号与 ALL 或 NONE 关键字冲突。','The first ID conflicts with ALL or NONE.')
      pack.push(v)
     }
     add(pack,rows[out.length]?.line)
    }else{
     require((cat?['ALL','NONE']:['YES','NO']).includes(d.scope),'报告范围不正确。','Invalid report selection.')
     add([d.type,d.scope],rows[0]?.line)
    }
    if(cat&&d.scope!=='ALL')note('部分输出会影响地图、对比及依赖完整 OUT 的分析。','Partial output limits maps, comparisons and analyses that require a complete OUT file.')
   }
  }
  const extras=rename&&!remove?used.map(x=>({line:x.line,fields:x.a.map((v,i)=>i===1?clean(d.id):v)})):lidRefs
  if(aqRename)for(const x of aqUses)extras.push({line:x.line,fields:x.a.map((v,i)=>i===1?clean(d.values[0]):v)})
  const preview=out.map(x=>x.fields.join(' ')).join('\n')+(extras.length?'\n['+(aqRename?'GROUNDWATER':lidRefs.length?'LID_USAGE':'RDII')+']\n'+extras.map(r=>r.fields.join(' ')).join('\n'):'')
  if(s==='PATTERNS'&&!remove&&d.description!==(item?draft(s,d.index).description:'')){
   const comment=String(d.description||'').split(/\r\n?|\n/).map(x=>'; '+x).join(eol)
   return {preview:(d.description?comment+eol:'')+preview,warnings:warn,apply:()=>{
    const after=replace(s,rows,out,extras)
    const lines=after.match(/[^\r\n]+(?:\r\n?|\n)?|\r\n?|\n/g)||[]
    const found=create(after,en).table.PATTERNS.find(x=>same(x.tag,d.id))
    if(!found)throw Error(t('无法定位时段模式。','Cannot locate the pattern.'))
    const pos=found.rows[0].line;let start=pos
    if(item)while(start>0&&/^\s*;(?![;@])/.test(lines[start-1]))start--
    lines.splice(start,pos-start,d.description?comment+eol:'')
    return lines.join('')
   }}
  }
  return {preview,warnings:warn,apply:()=>replace(s,rows,out,extras)}
 }
 function replace(s,rows,out,extras){
  const mods=new Map(),addBefore=new Map()
  function format(r,a){
   if(s==='TREATMENT'&&r.a.slice(2).join('')===a.slice(2).join(''))a=[...a.slice(0,2),...r.a.slice(2)]
   if(s==='CONTROLS'&&a.length===r.a.length)a=a.map((v,j)=>up(r.a[j])===up(v)&&!(j===1&&up(a[0])==='RULE')?r.a[j]:v)
   // Reuse gaps between existing tokens. Keep the full inline annotation.
   const result=r.prefix+a.map((v,j)=>{
    if(!j)return v
    const prev=r.parts[j-1]
    return (j<r.parts.length?r.raw.slice(prev.index+prev[0].length,r.parts[j].index):' ')+v
   }).join('')+r.tail
   assertion(bytes(result)<=1022||result===r.raw,t('此行连注释超过 1022 字节，请先精简原文。','This line including its comment exceeds 1022 bytes. Shorten it in source mode.'))
   return result+r.eol
  }
  for(const x of extras)mods.set(x.line,format(all[x.line],x.fields))
  for(const row of rows)mods.set(row.line,row.tail.includes(';')?row.prefix+row.tail.trimStart()+row.eol:'')
  let at=rows.length?rows.at(-1).line+1:(by[s].at(-1)?.line??heads[s]??all.length-1)+1
  // A new clause goes immediately before the next retained clause.
  for(let i=out.length-1;i>=0;i--){
   const {line,fields}=out[i]
   if(line!=null){
    mods.set(line,format(all[line],fields));at=line
   }else addBefore.set(at,fields.join(' ')+eol+(addBefore.get(at)||''))
  }
  if(heads[s]===undefined&&out.length)addBefore.set(all.length,(all.length?eol:'')+'['+s+']'+eol+addBefore.get(all.length))
  const res=[]
  for(let i=0;i<=all.length;i++){
   if(addBefore.has(i)){
    if(res.length&&res.at(-1)&&!/\r$|\n$/.test(res.at(-1)))res.push(eol)
    res.push(addBefore.get(i))
   }
   if(i<all.length)res.push(mods.get(i)??all[i].raw+all[i].eol)
  }
  return res.join('')
 }
 return {table,draft,proposed,ids,option,unit,varset,newWhen,newAct,response,reportCategory,pollUnit,curveType,lidArea}
}

const headings={
 AQUIFERS:['含水层','Aquifers'],GROUNDWATER:['地下水连接','GW connections'],
 LID_CONTROLS:['构造分层','LID controls'],LID_USAGE:['分区布设','LID usage'],
 TEMPERATURE:['气温与风雪','Climate'],EVAPORATION:['蒸发','Evaporation'],SNOWPACKS:['积雪组','Snow packs'],
 INFLOWS:['直接入流','Direct inflow'],DWF:['旱天入流','Dry weather'],PATTERNS:['时段系数','Time patterns'],
 POLLUTANTS:['污染物','Pollutants'],LANDUSES:['用地类型','Land uses'],BUILDUP:['累积','Buildup'],WASHOFF:['冲刷','Washoff'],
 COVERAGES:['用地占比','Land cover'],LOADINGS:['初始负荷','Initial loads'],
 CONTROLS:['控制规则','Control rules'],TREATMENT:['净化公式','Treatment'],GWF:['地下水公式','Groundwater'],
 HYDROGRAPHS:['雨致入流单位线','Unit hydrographs'],RDII:['接入节点','RDII inflows'],
 ADJUSTMENTS:['逐月修正','Monthly adjustments'],REPORT:['报告范围','Reporting']
}
const titles={
 SURFACE:['表面层','Surface'],SOIL:['土壤层','Soil'],PAVEMENT:['透水铺层','Pavement'],STORAGE:['蓄水层','Storage'],DRAIN:['排水','Drain'],DRAINMAT:['排水垫层','Drainage mat'],
 NODE:['节点','Node'],LINK:['管线','Link'],PUMP:['泵','Pump'],ORIFICE:['孔口','Orifice'],CONDUIT:['管道','Conduit'],WEIR:['堰','Weir'],OUTLET:['出流设施','Outlet'],SIMULATION:['模拟时钟','Simulation'],
 HEAD:['水头','Head'],DEPTH:['水深','Depth'],INFLOW:['侧向入流','Lateral inflow'],VOLUME:['体积','Volume'],TIMEOPEN:['持续开启','Time open'],TIMECLOSED:['持续关闭','Time closed'],
 FLOW:['流量','Flow'],SETTING:['调节值','Setting'],STATUS:['开关','Status'],TIME:['已用时间','Elapsed time'],CLOCKTIME:['时刻','Clock time'],MONTH:['月份','Month'],DAY:['星期','Weekday'],DATE:['日期','Date'],
 ON:['启泵','On'],OFF:['停泵','Off'],OPEN:['打开','Open'],CLOSED:['关闭','Closed'],
 AND:['并且','And'],OR:['或者','Or'],CURVE:['控制曲线','Curve'],TIMESERIES:['时间序列','Time series'],VALUE:['给定值','Value'],PID:['PID 调节','PID'],
 SHORT:['快速','Short'],MEDIUM:['中速','Medium'],LONG:['慢速','Long'],ALL:['全部','All'],NONE:['不输出','None'],SOME:['指定对象','Selected IDs'],
 LATERAL:['侧向交换','Lateral flow'],DEEP:['深层损失','Deep loss'],TEMPERATURE:['温度增量','Temperature offset'],RAINFALL:['雨量倍数','Rainfall multiplier'],EVAPORATION:['蒸发增量','Evaporation offset'],CONDUCTIVITY:['导水率倍数','Conductivity multiplier'],
 CONTROLS:['控制动作记录','Control action log'],NODESTATS:['节点统计开关','Node statistics flag'],NODES:['节点时序','Node series'],LINKS:['管线时序','Link series'],SUBCATCHMENTS:['汇水区时序','Subcatchment series'],YES:['启用','Yes'],NO:['关闭','No'],
 C:['出流浓度','Effluent concentration'],R:['去除比例','Fraction removed'],VARIABLE:['与对象比较','Variable'],
 INPUT:['输入汇总','Input summary'],CONTINUITY:['连续性误差','Continuity'],FLOWSTATS:['流量统计','Flow statistics'],
 CONSTANT:['固定值','Constant'],FILE:['气象文件','Climate file'],RECOVERY:['土壤恢复模式','Soil recovery'],DRY_ONLY:['仅干时蒸发','Dry periods only'],
 WINDSPEED:['风速','Wind speed'],SNOWMELT:['融雪参数','Snowmelt'],ADC:['积雪消退曲线','Areal depletion'],
 PLOWABLE:['可清扫铺装','Plowable'],IMPERV:['其他硬地','Other impervious'],PERV:['透水地','Pervious'],REMOVAL:['积雪清运','Snow removal'],
 MONTHLY:['逐月','Monthly'],DAILY:['周内各日','Day of week'],HOURLY:['逐小时','Hourly'],WEEKEND:['周末逐小时','Weekend hourly'],
 MASS:['质量流率','Mass rate'],CONCEN:['浓度','Concentration'],EMC:['事件平均浓度','Event mean concentration'],
 POW:['幂函数','Power'],EXP:['指数函数','Exponential'],RC:['流量关系','Rating curve'],SAT:['饱和函数','Saturation'],EXT:['外部序列','External series'],
 AREA:['单位面积','Per area'],CURB:['单位路缘长度','Per curb length']
}
// LID group is a catchment-specific view. Each usage record retains its original
// line identity, even if other controls share a catchment or have the same name.
function lidGroup(text,zone,en=false){
 const db=create(text,en),m=Inp.parse(text),sub=m.rows('SUBCATCHMENTS').filter(r=>same(r[0],zone))
 const items=db.table.LID_USAGE.filter(item=>same(item.rows[0].a[0],zone))
 const a=db.lidArea({index:-1,values:[zone,'','0','0','0','0','0','0']})
 const invalid=a.bad||sub.length!==1||items.some(item=>db.draft('LID_USAGE',item.index).locked)
 const area=invalid?null:a.area
 return {zone,area,unit:db.unit.length+'²',items:items.map(item=>{
   const {line,a:r}=item.rows[0],n=+r[2]
   return {index:item.index,line:line+1,id:r[1],n:r[2],total:invalid?null:n?+r[3]*n:0,capture:invalid?null:n?+r[6]:0,out:r[9]||''}
  }),occupied:invalid?null:a.existing,capture:invalid?null:a.share,invalid}
}
// The source stores a count and unit area, never a persistent "full" flag.
// Keep the link in this draft only. Toggling off restores the original manual fields.
const whole=new WeakMap()
function fullPlacement(db,draft,root,t,toggle=false){
 const group=root.id==='lidGroup7',v=draft.values,indices=[3,6,7]
 const field=i=>root.querySelector(group?'[data-lid="'+i+'"]':'[data-field="values.'+i+'"]')
 const button=root.querySelector(group?'[data-lg=full]':'[data-act=lid-split]')
 if(!button)return
 const m=db.lidArea(draft),count=/^\d+$/.test(v[2])&&+v[2]>0&&+v[2]<=2147483647
 if(toggle){
  if(whole.has(draft)){
   indices.forEach((k,j)=>v[k]=whole.get(draft)[j])
   whole.delete(draft)
  }else{
   if(m.bad||m.existing>0)return t('请先核对面积并处理本区其他启用的布设。','Check the area and other active placements first.')
   if(!count)return t('请先填写正整数数量。','Enter a positive unit count first.')
   whole.set(draft,indices.map(k=>v[k]))
  }
 }
 const enabled=whole.has(draft)
 button.setAttribute('aria-pressed',String(enabled))
 button.textContent=enabled?t('取消整区联动','Return to manual area'):t('按数量占满本区','Full catchment by count')
 const quick=root.querySelector('[data-act=lid-full]')
 if(quick){quick.disabled=enabled;field(0).disabled=enabled}
 if(!enabled&&!toggle)return
 if(enabled){
  v[3]=count&&!m.bad&&m.existing===0?String(m.area/Number(v[2])):''
  v[6]=v[7]='0'
 }
 for(const i of indices){
  field(i).value=v[i]
  field(i).disabled=enabled
 }
}
function lidGroups(zone){
 if(running||document.querySelector('dialog[open]'))return false
 document.activeElement?.blur()
 const en=lang==='en',t=textFor(en),e=quote,sec='LID_USAGE'
 const dialog=document.createElement('dialog')
 dialog.id='lidGroup7';dialog.setAttribute('aria-label',t('分区设施组','LID groups'))
 const q=s=>dialog.querySelector(s)
 const btn=(k,z,n,attr='')=>'<button data-lg="'+k+'" type="button" '+attr+'>'+t(z,n)+'</button>'
 const fmt=x=>Number.isFinite(x)?String(+x.toPrecision(7)):'—'
 let origin=source,base=source,db=create(base,en),group,draft,active='',before='',intent='',ask=null,batch=true
 const basins=db.ids('SUBCATCHMENTS')
 const options=(list,id)=>list.map(x=>'<option value="'+e(x)+'" '+(same(x,id)?'selected':'')+'>'+e(x)+'</option>').join('')
 const first=zone||db.table.LID_USAGE[0]?.rows[0]?.a[0]||''
 active=basins.find(x=>same(x,first))||basins[0]||''
 dialog.innerHTML='<header><h2>'+t('分区设施组','LID groups')+'</h2><label>'+t('汇水区','Subcatchment')+' <select id="lgzone">'+options(basins,active)+'</select></label>'+
   btn('controls','编辑构造','Edit controls')+btn('mode','整组确认 ✓','Batch ✓')+btn('close','取消','Cancel')+btn('commit','确定','OK')+'</header><section class="lgbody"><div class="lglist"></div><div class="lgform"></div></section>'+
   '<footer><span role="status"></span>'+btn('cancel','放弃草稿','Discard draft')+btn('save','暂存此项','Stage placement')+'</footer>'+
   '<div class="lgask" hidden><span></span>'+btn('stay','取消','Cancel')+btn('confirm','确认','Confirm')+'</div>'
 const message=(s,err=false)=>{const el=q('[role=status]');el.textContent=s;el.classList.toggle('lgbad',err)}
 const stale=()=>source!==origin||running
 function close(){dialog.close();dialog.remove()}
 function updateMode(){
   q('[data-lg=mode]').textContent=batch?t('整组确认 ✓','Batch ✓'):t('即时应用','Apply instantly')
   q('[data-lg=mode]').setAttribute('aria-pressed',String(batch))
   q('[data-lg=mode]').disabled=origin!==base
   q('[data-lg=mode]').title=t('整组确认可一次提交多个分区的所有布设。切换为即时应用时每项单独更新。','Batch commits all staged placements together. Instant mode applies each change separately.')
   q('[data-lg=close]').textContent=batch?t('取消','Cancel'):t('关闭','Close')
   q('[data-lg=commit]').hidden=!batch
   q('[data-lg=save]').textContent=batch?t('暂存此项','Stage placement'):t('应用到模型','Apply to model')
 }
 function abandon(fn){
   if(origin!==base)prompt(t('放弃本次暂存的所有分区布设和当前草稿？','Discard all staged placements across catchments and the current draft?'),fn)
   else discard(fn)
 }
 function commit(){
   if(!batch||stale())return message(t('工程已改变，不能覆盖当前模型。','The project changed. Reopen this group.'),true)
   try{
     const next=draft&&JSON.stringify(draft)!==before?db.proposed(draft).apply():base
     if(next!==origin)edit(next,true)
     close()
   }catch(ex){message(ex.message,true)}
 }
 function prompt(label,fn){
  ask=fn;q('.lgask span').textContent=label;q('.lgask').hidden=false
  for(const el of dialog.querySelectorAll('header,.lgbody,footer'))el.inert=true
  q('[data-lg=stay]').focus()
 }
 function discard(fn){if(draft&&JSON.stringify(draft)!==before)prompt(t('放弃本组未应用的修改？','Discard the unapplied edits?'),fn);else fn()}
 function display(next){
  active=next;q('#lgzone').value=active
  group=lidGroup(base,active,en)
  const u=group.unit,pct=group.area?100*group.occupied/group.area:null
  const cell=(l,v)=>'<div><small>'+l+'</small><b>'+v+'</b></div>'
  const empty=!group.items.length
  q('.lglist').innerHTML='<div class="lgstats">'+
    cell(t('汇水面积','Catchment')+' · '+u,fmt(group.area))+cell(t('设施占地','Occupied')+' · '+u,fmt(group.occupied))+
    cell(t('占地比例','Footprint')+' · %',fmt(pct))+cell(t('硬地截接','Capture')+' · %',fmt(group.capture))+'</div>'+
    '<div class="lgh"><strong>'+t('已布设','Placements')+' · '+group.items.length+'</strong>'+btn('add','＋ 添加','＋ Add',!active||!db.ids('LID_CONTROLS').length?'disabled':'')+'</div>'+
    (empty?'<p>'+t('此分区没有布设。先定义设施构造，再按分区添加。','No placements. Define a control first, then place units in this catchment.')+'</p>':'')+
    group.items.map(x=>'<article data-row="'+x.index+'"><strong>'+e(x.id)+' × '+e(x.n)+'</strong><small>L'+x.line+'</small>'+
      '<div>'+fmt(x.total)+' '+u+'　·　'+t('截接 ','Capture ')+fmt(x.capture)+'%　·　'+e(x.out&&x.out!=='*'?x.out:t('默认排至分区出口','Default catchment outlet'))+'</div>'+
      '<div>'+btn('edit','编辑','Edit')+btn('copy','复制为新项','Duplicate')+btn('remove','移除','Remove')+'</div></article>').join('')+
    '<p>'+t('占地为数量乘以单体面积。截接以扣除设施后剩余硬地的径流为基数。数量为 0 的布设不参与合计。','Area = count × unit area. Capture refers to runoff from non-LID impervious area. Disabled rows with zero units are excluded.')+'</p>'
  reset()
 }
 function reset(){
   draft=null;intent='';before=''
   for(const r of dialog.querySelectorAll('[data-row]'))r.classList.remove('lgactive')
   q('.lgform').innerHTML='<strong>'+t('布设记录','Placement details')+'</strong><p>'+t('选择左侧某条记录编辑，或新增一组单体。不修改共享构造。','Edit a placement on the left or add units. Shared control definitions are preserved.')+'</p>'
   q('[data-lg=cancel]').hidden=q('[data-lg=save]').hidden=true
   updateMode()
   message(group.invalid?t('分区或面积异常，先检查数据原表。','Check subcatchments and area fields in the table.'):group.capture>100||group.occupied>group.area?t('检查总占地和截接比例。','Review total area and capture.'):origin!==base?t('有暂存项。确定将写入全部分区，取消将全部放弃。','Changes staged. OK commits all catchments. Cancel discards them.'):t('当前组与模型同步。','Group matches the model.'),group.invalid||group.capture>100||group.occupied>group.area)
 }
 function detail(action,index){
   reset()
   draft=db.draft(sec,index)
   if(draft.locked){draft=null;return message(t('此记录含无法辨认的参数，请用数据原表修正。','Review this record in the source table.'),true)}
   if(action==='copy'){draft.index=-1;draft.values[8]=''}
   draft.values[0]=active
   const v=draft.values
   before=action==='edit'?JSON.stringify(draft):''
   intent=action
   q('[data-row="'+index+'"]')?.classList.add('lgactive')
   const f=Inp.fields(sec,en?'en':'zh')
   const field=(i,list,u='')=>'<label><span>'+e(f[i])+(u?' · '+u:'')+'</span>'+
    (list?'<select data-lid="'+i+'">'+options([...(list.includes(v[i])?[]:[v[i]]),...list],v[i])+'</select>':
      '<input type="text" data-lid="'+i+'" value="'+e(v[i])+'">')+'</label>'
   const targets=['',...db.ids('NODE'),...basins.filter(x=>!same(x,active))]
   q('.lgform').innerHTML='<div class="lgh"><strong>'+e(active)+' · '+(draft.index<0?t('新布设','New placement'):t('编辑布设','Edit placement'))+'</strong>'+btn('full','占满本区','Full catchment')+'</div>'+
    '<div class="lgfields">'+field(1,db.ids('LID_CONTROLS'))+field(2)+field(3,null,group.unit)+field(4,null,db.unit.length)+field(5,null,'%')+field(6,null,'%')+
    field(7,['0','1'])+field(9,targets)+'</div>'+field(8)+btn('report','浏览文件名…','Browse name…')+btn('clear','清除文件名','Clear filename')+
    '<p>'+t('整区联动按面积除以数量，截接和回流设 0。回流填 1 时送回透水区，排水另有去向时仅回流地表出流。浏览仅取文件名，实算先写入独立目录，请在结果中另存。','Full area divides the catchment by count and sets capture and return to zero. Use 1 to return outflow to pervious land, surface only if the drain has a different outlet. Browse picks a name only. Save the staged report from the results after running.')+'</p>'+
    '<div class="lgtotal"></div><pre></pre><p class="lgwarning"></p>'
   q('[data-lg=cancel]').hidden=q('[data-lg=save]').hidden=false
   refresh()
 }
 function refresh(){
   fullPlacement(db,draft,dialog,t)
   const a=db.lidArea(draft),bad=a.bad||!Number.isFinite(a.total)||!Number.isFinite(a.claimed),save=q('[data-lg=save]')
   q('.lgtotal').textContent=bad?'—':t('更新后全组占地 ','Group after edit ')+fmt(a.total)+' '+group.unit+' ('+fmt(a.total/a.area*100)+'%)　·　'+t('截接 ','Capture ')+fmt(a.claimed)+'%'
   q('pre').textContent='';q('.lgwarning').textContent='';save.disabled=true
   try{
     const obj=db.proposed(draft)
     q('pre').textContent=obj.preview;q('.lgwarning').textContent=obj.warnings.join(' ')
     save.disabled=JSON.stringify(draft)===before
     message(t('请核对总量和布设去向。','Review totals and routing before applying.'))
   }catch(ex){message(ex.message,true)}
 }
 function apply(item,remove=false){
   if(stale())return message(t('工程已更新或正运行，请重新打开。','Project changed or running. Reopen the group.'),true)
   try{
    const next=db.proposed(item,remove).apply()
    if(batch)base=next
    else{
       if(next!==source)edit(next,true)
       origin=base=source
    }
    db=create(base,en);display(active)
    if(!batch)message(t('已更新本区，可撤销。请重新计算。','Group updated. Undo available. Run the model again.'))
   }catch(ex){message(ex.message,true)}
 }
 dialog.addEventListener('input',ev=>{
   const el=ev.target
   if(!el.hasAttribute('data-lid')||!draft||ask)return
   draft.values[+el.dataset.lid]=el.value;refresh()
 })
 q('#lgzone').onchange=ev=>{const target=ev.target.value;ev.target.value=active;discard(()=>display(target))}
 dialog.onclick=ev=>{
   const b=ev.target.closest('button');if(!b||b.disabled)return
   const cmd=b.dataset.lg,i=Number(b.closest('[data-row]')?.dataset.row??-1)
   if(ask){
    const ok=ask;ask=null;q('.lgask').hidden=true
    for(const el of dialog.querySelectorAll('header,.lgbody,footer'))el.inert=false
    if(cmd==='confirm')ok()
    return
   }
   if(cmd==='mode'&&origin===base){batch=!batch;updateMode();message(batch?t('点确定一起写入，或取消整组。','OK applies all. Cancel discards all.'):t('每项立即写入。已应用的记录可用撤销恢复。','Each change is applied separately. Use Undo to revert.'));return}
   if(cmd==='commit')return commit()
   if(cmd==='close')return abandon(close)
   if(cmd==='controls')return abandon(()=>{close();open('LID_CONTROLS')})
   if(cmd==='cancel')return discard(reset)
   if(cmd==='save')return apply(draft)
   if(cmd==='remove')return discard(()=>{
    const target=db.draft(sec,i)
    if(target.locked)return message(t('请先核对原表。','Check the source table first.'),true)
    prompt(t('仅移除当前布设记录？','Remove this placement only?')+' '+active+' · '+target.values[1]+' · L'+(1+db.table[sec][i].rows[0].line),()=>apply(target,true))
   })
   if(cmd==='report'){
    const now=draft,previous=now.values[8]
    b.disabled=true
    return api('editor7',{op:'lid-report'}).then(name=>{
     if(name&&draft===now&&previous===draft.values[8]&&!stale()&&b.isConnected&&!ask){
      draft.values[8]=name;q('[data-lid="8"]').value=name;refresh()
     }
    }).catch(ex=>message(ex.message,true)).finally(()=>{b.disabled=false})
   }
   if(cmd==='clear'||cmd==='full'){
    const v=draft.values
    if(cmd==='clear')v[8]=''
    else{
     const reason=fullPlacement(db,draft,dialog,t,true)
     if(reason)return message(reason,true)
    }
    for(const x of dialog.querySelectorAll('[data-lid]'))x.value=v[+x.dataset.lid]
    return refresh()
   }
   if(['add','edit','copy'].includes(cmd))return discard(()=>detail(cmd,i))
 }
 dialog.oncancel=ev=>{ev.preventDefault();if(ask)q('[data-lg=stay]').click();else abandon(close)}
 dialog.onkeydown=ev=>{if(ev.key!=='F1')ev.stopPropagation()}
 document.body.append(dialog);display(active);dialog.showModal();return true
}

function open(requested,target=''){
 if(up(requested)==='LID_GROUP')return lidGroups(target)
 if(document.getElementById('advanced7')||running||document.querySelector('dialog[open]'))return false
 document.activeElement?.blur()
 const en=lang==='en',t=textFor(en),title=k=>Object.hasOwn(titles,k)?titles[k][+en]:k
 const name=k=>headings[k][+en], esc=quote, labels=values=>values.map(v=>[v,title(v)])
 const d=document.createElement('dialog')
 d.id='advanced7';d.setAttribute('aria-label',t('高级模型编辑','Advanced model editor'))
 const q=selector=>d.querySelector(selector),many=selector=>Array.from(d.querySelectorAll(selector))
 const btn=(act,txt,cls='',more='')=>'<button type="button" class="a7-btn '+cls+'" data-act="'+act+'" '+more+'>'+esc(txt)+'</button>'
 const sec0=keys.includes(up(requested))?up(requested):'CONTROLS'
 let baseline=source,db=create(baseline,en),sec=sec0,item,state,initialState,error='',pending=null
 let candidate=null,filter='',listFilter='',changed=false,inspectMonth='ALL',temperatureMemory={}
 const input=(k,v,label,ph='',type='text')=>'<label><span>'+esc(label)+'</span><input type="'+type+'" data-field="'+k+'" value="'+esc(v)+'" placeholder="'+esc(ph)+'" spellcheck="false" autocomplete="off"></label>'
 const select=(k,v,label,choices,redraw=true)=>{
  const opts=choices.map(c=>Array.isArray(c)?c:[c,c])
  if(!opts.some(o=>same(o[0],v)))opts.unshift([v,clean(v)?'⚠ '+v:t('请选择','Select…')])
  return '<label><span>'+esc(label)+'</span><select data-field="'+k+'" '+(redraw?'data-redraw':'')+'>'+opts.map(([id,lab])=>'<option value="'+esc(id)+'" '+(same(id,v)?'selected':'')+'>'+esc(lab)+'</option>').join('')+'</select></label>'
 }
 const note=s=>'<p class="a7-note">'+esc(s)+'</p>'
 const chunk=(caption,body,add='',info='')=>'<section class="a7-group"><header><b>'+esc(caption)+'</b>'+add+'</header>'+body+(info?note(info):'')+'</section>'
 const grid=(s,n=3)=>'<div class="a7-fields" style="--a7-n:'+n+'">'+s+'</div>'
 const del=(act,i)=>btn(act,'×','a7-del','data-i="'+i+'" aria-label="'+t('移除此行','Remove row')+'"')
 const line=(i,body,remove)=>'<div class="a7-line"><span>'+i+'</span><div>'+body+'</div>'+remove+'</div>'
 function tabs(){
  const group=groups.find(g=>g[2].includes(sec))
  return '<div class="a7-cats">'+groups.map(g=>'<button type="button" data-category="'+g[2][0]+'" aria-pressed="'+(g===group)+'">'+esc(g[+en])+'</button>').join('')+
   '</div><div class="a7-subtabs">'+keys.map(k=>'<button type="button" data-tab="'+k+'" '+(group[2].includes(k)?'':'hidden')+' aria-pressed="'+(sec===k)+'"><span>'+esc(name(k))+'</span><small>'+db.table[k].length+'</small></button>').join('')+'</div>'
 }
 const feedback=txt=>{q('.a7-status').textContent=txt}
 function drawList(){
  q('.a7-list').innerHTML=db.table[sec].map(v=>!up(v.tag).includes(up(listFilter))?'':'<button type="button" data-index="'+v.index+'" aria-current="'+(v===item)+'"><strong>'+esc(sec==='ADJUSTMENTS'||sec==='REPORT'?title(v.tag):v.tag)+'</strong><small>L'+(v.rows[0].line+1)+' · '+v.rows.length+'</small></button>').join('')||'<p>'+t('暂无匹配项','No matching entries')+'</p>'
 }
 function begin(section,index){
  sec=section;item=db.table[sec][index];state=db.draft(sec,index);pending=null;initialState=JSON.stringify(state)
  inspectMonth='ALL';temperatureMemory={}
  if(sec==='TEMPERATURE'&&!item&&!db.table.TEMPERATURE.some(isTempSource)){
   Object.assign(state,{type:'NONE',mode:'',values:[]});initialState=JSON.stringify(state)
  }
  listFilter=filter='';q('.a7-search').value=''
  q('.a7-tabs').innerHTML=tabs();drawList()
  q('.a7-title').textContent=name(sec)
  q('.a7-code').textContent='['+sec+']'
  q('.a7-mode').textContent=item?t('编辑','Editing')+' · '+item.tag:t('新建','New')
  q('.a7-scroll').scrollTop=0
  q('.a7-confirm').hidden=true
  q('.a7-list [aria-current=true]')?.scrollIntoView({block:'nearest'})
  draw()
 }
 function variable(v,k){
  const types=labels(Object.keys(attributes))
  const t1=select(k+'.type',v.type,t('对象','Object'),types)
  const id=v.type==='SIMULATION'?'':select(k+'.id',v.id,t('编号','ID'),db.ids(v.type),false)
  return t1+id+select(k+'.attr',v.attr,t('属性','Property'),labels(attributes[v.type]||[]))
 }
 function rules(){
  const u=db.unit
  const cond=state.when.map((v,i)=>{
   const k='when.'+i,a=v.lhs.attr,types=labels(['VALUE','VARIABLE'])
   const unit={DEPTH:u.length,HEAD:u.length,VOLUME:u.volume,INFLOW:u.flow,FLOW:u.flow,DATE:'MM/DD/YYYY',TIME:'h:mm:ss',CLOCKTIME:'hh:mm:ss',TIMEOPEN:'h:mm:ss',TIMECLOSED:'h:mm:ss',DAY:'1–7',MONTH:'1–12'}[a]
   const rhs=v.rhs?variable(v.rhs,k+'.rhs'):a==='STATUS'?select(k+'.value',v.value,t('状态','Status'),labels(v.lhs.type==='LINK'?['OPEN','CLOSED','ON','OFF']:stateChoices(v.lhs.type)),false)
     :input(k+'.value',v.value,t('阈值','Threshold')+(unit?' · '+unit:''),a==='DAY'?t('1 为周日','1 = Sunday'):unit||'')
   return line(i+1,grid((i?select(k+'.join',v.join,t('连接','Join'),labels(['AND','OR']),false):'')+variable(v.lhs,k+'.lhs'),3+(i?1:0))+
    grid(select(k+'.op',v.op,t('比较','Compare'),relations,false)+select(k+'.as',v.rhs?'VARIABLE':'VALUE',t('右侧','Right side'),types)+rhs,v.rhs?5:3),i?del('drop-when',i):'')
  }).join('')
  const acts=branch=>state[branch].map((a,i)=>{
   const k=branch+'.'+i,kind=a.type,attr=a.attr,m=a.method,vals=a.args
   let value
   if(attr==='STATUS')value=select(k+'.args.0',vals[0],t('目标状态','Set status'),labels(stateChoices(kind)),false)
   else{
    const method=select(k+'.method',m,t('控制方式','Control method'),labels(['VALUE','CURVE','TIMESERIES','PID']))
    const addon=m==='VALUE'?input(k+'.args.0',vals[0],kind==='PUMP'?t('转速比','Speed ratio'):t('开度 0–1','Opening 0–1')):
      m==='PID'?['Kp','Ti · min','Td · min'].map((n,j)=>input(k+'.args.'+j,vals[j],n)).join(''):
      select(k+'.args.0',vals[0],title(m),db.ids(m==='CURVE'?'CURVES':'TIMESERIES'),false)
    value=method+addon
   }
   const remove=i||branch==='no'?del('drop-'+branch,i):''
   return line(i+1,grid(select(k+'.type',kind,t('设备','Device'),labels(actions))+select(k+'.id',a.id,t('编号','ID'),db.ids(kind),false)+select(k+'.attr',attr,t('动作','Action'),labels(modes(kind))))+grid(value,m==='PID'?4:2),remove)
  }).join('')
  return grid(input('id',state.id,t('规则编号','Rule ID'))+input('priority',state.priority,t('优先级 · 可选','Priority · optional'),t('默认 0','Default 0')),2)+
    chunk(t('如果 · IF','If · IF'),cond,btn('add-when',t('＋ 条件','+ Condition')),t('OR 先于 AND 组合。星期 1 为周日。节点 INFLOW 指侧向入流。','OR groups before AND. Day 1 is Sunday. Node INFLOW is lateral flow.'))+
    chunk(t('成立时 · THEN','When true · THEN'),acts('yes'),btn('add-yes',t('＋ 动作','+ Action')))+
    chunk(t('否则 · ELSE','Otherwise · ELSE'),acts('no')||note(t('可留空，不在此分支发出动作。','Optional. No command on this branch.')),btn('add-no',t('＋ 动作','+ Action')))+
    note(t('同一条管线冲突时，高优先级先行。同级时前面的规则先行。PID 的积分和微分时间以分钟计。','For competing rules the higher priority wins. Ties favour the earlier rule. PID times are in minutes.'))
 }
 function formula(){
  const tr=sec==='TREATMENT',x=db.unit
  const vars=tr?treatmentVars:gwVars
  const defs=tr?['HRT · '+t('调蓄停留时间 h','Storage residence h'),'DT · '+t('计算步长 s','Time step s'),'FLOW · '+x.flow,'DEPTH · '+x.length,'AREA · '+x.length+'²']:
   ['HGW · '+t('地下水位','Water table'),'HSW · '+t('地表水位','Surface water'),'HCB · '+t('交换阈值','Threshold'),'HGS · '+t('地表','Ground'),
    'KS · '+t('饱和导水率','Saturated conductivity'),'K · '+t('非饱和导水率','Unsaturated conductivity'),'THETA · '+t('含水率','Moisture'),'PHI · '+t('孔隙率','Porosity'),
    'FI · '+t('入渗','Infiltration'),'FU · '+t('下渗','Percolation'),'A · '+x.area]
  const chip=(v,label)=>btn('token',label||v,'a7-chip','data-token="'+esc(v)+'"')
  const poll=tr?db.varset(sec).slice(vars.length):[]
  const helper=tr?t('R 表示去除比例，0 到 1。C 表示出流浓度，沿用污染物的浓度单位。R_ 后接同节点已定义的污染物编号。','R is a fraction from 0 to 1. C is the outlet concentration in the pollutant’s units. R_ refers to removal at this node.'):
    t('侧向公式与原有侧向交换相加。深层公式替换深层损失。相对水位以含水层底为基准。若要恢复标准公式，清空原表达式并点击应用后确认。','The lateral expression adds to the existing exchange. Deep replaces deep loss. Water levels are relative to the aquifer bottom. Clear an existing expression, apply and confirm to restore the standard equation.')
  const fields=tr?select('id',state.id,t('处理节点','Node'),db.ids('NODE'),false)+select('target',state.target,t('污染物','Pollutant'),db.ids('POLLUTANTS'),false)+select('mode',state.mode,t('计算结果','Result'),labels(['R','C'])):
    select('id',state.id,t('已配置地下水的汇水区','Subcatchment with groundwater'),db.ids('GROUNDWATER'),false)+select('target',state.target,t('流向','Flux'),labels(['LATERAL','DEEP']))
  const body='<textarea data-field="expr" aria-label="'+t('公式','Expression')+'" placeholder="'+t('在下方点击插入变量或函数','Insert a variable or function below')+'" rows="3" spellcheck="false">'+esc(state.expr)+'</textarea>'
  const units=tr?'':(state.target==='DEEP'?x.rain+'/h':x.rain==='mm'?'m³/s/ha':'ft³/s/ac')
  return grid(fields,tr?3:2)+note(helper+(tr?'':t(' 输出单位 ',' Output units ')+units))+
    chunk(tr?state.mode+' =':state.target,body+'<div class="a7-chips">'+['+','-','*','/','^','(',')'].map(x=>chip(x)).join('')+'</div>')+
    chunk(t('变量','Variables'),'<div class="a7-chips">'+vars.map((v,i)=>chip(v,defs[i])).join('')+poll.map(x=>chip(x)).join('')+'</div>')+
    chunk(t('单参数函数','Single-argument functions'),'<div class="a7-chips">'+functions.map(f=>chip(f+'()',f)).join('')+'</div>',t('示例写法 0.25、EXP(-DT/3600)、DEPTH^2。变量随公式类型而定。','Syntax examples include 0.25, EXP(-DT/3600) and DEPTH^2. Available variables depend on the expression.'))
 }
 function hydroGrid(){
  const body=q('.a7-hydro-grid')
  if(!body||!state.responses.length)return
  window.Inp.pointGrid(body,{
   lang:en?'en':'zh',fixed:true,loc:el=>{
    const fields=el.dataset.field.split('.')
    return [+fields[1],+fields[3]]
   },
   get:()=>state.responses.map(x=>x.args),
   put:(list,i)=>{
    if(list.length!==state.responses.length)return
    list.forEach((args,j)=>state.responses[j].args=args)
    draw();q('[data-field="responses.'+i+'.args.0"]')?.focus()
   },
   warn:feedback
  })
 }
 function hydrograph(){
  const mm=db.unit.rain
  const forms=state.responses.map((v,i)=>{
   const k='responses.'+i
   return line(i+1,grid(select(k+'.period',v.period,t('月份','Month'),months.map((x,j)=>[x,!j?t('全年默认','All months'):(en?x:j+' 月')+(state.responses.some(r=>same(r.period,x))?' *':'')]))+select(k+'.speed',v.speed,t('响应','Response'),labels(speeds),false)+
    ['R · 0–1','T · h','K'].map((text,j)=>input(k+'.args.'+j,v.args[j],text)).join(''),5)+
    grid([t('最大初损','Max. abstraction')+' · '+mm,t('恢复率','Recovery')+' · '+mm+'/d',t('初始损失','Initial loss')+' · '+mm].map((text,j)=>input(k+'.args.'+(j+3),v.args[j+3],text,t('可选','Optional'))).join('')),del('response-drop',i))
  }).join('')
  return (state.legacy?note(t('旧式单行已展开为短、中、长三项响应，共用初损各自带入。应用后写为标准分行格式，关闭不转换。','Legacy rows are shown as short, medium and long responses with their shared losses copied to each. Apply to convert, or close to keep the source.')):'')+grid(input('id',state.id,t('单位线组编号','Group ID'))+select('gage',state.gage,t('雨量计','Rain gage'),db.ids('RAINGAGES'),false),2)+
   chunk(t('单位线响应','Unit responses'),'<div class="a7-hydro-grid">'+forms+'</div>',btn('response-add',t('＋ 响应','+ Response')),
    t('R 为转为入流的降雨比例。T 为至峰时间，K 为退水时长与 T 的比值。各月 R 之和不超过 1。星号表示已有该月响应。先设全年默认，再逐月覆盖。初损从左至右填。按 Shift 跨选数值，右键可复制、剪切或粘贴，按 R、T、K 和三项初损共六列排列。','R is the fraction entering the sewer. T is time to peak. K is recession time divided by T. Keep each month’s total R at or below 1. An asterisk marks months with responses. Enter ALL first, then monthly overrides. Fill loss fields from the left. Shift-select values and right-click to copy, cut or paste. Six columns hold R, T, K and three abstractions.'))+
   monthlyControls()+'<div class="a7-curve"></div>'
 }
 function chart(){
  const el=q('.a7-curve')
  if(!el||sec!=='HYDROGRAPHS')return
  drawMonthly()
  const points=state.responses.map(({args:a})=>[+a[1],+a[1]*(1+ +a[2]),+a[0]])
  const end=Math.max(0,...points.map(x=>x[1]))
  if(!Number.isFinite(end)||end<=0){el.textContent='';return}
  const h=Math.max(0,...points.map(x=>x[1]>0?x[2]/x[1]:0))
  if(!Number.isFinite(h)||h<=0){el.textContent='';return}
  const colors=['#087e78','#be5824','#5159aa']
  el.innerHTML='<svg viewBox="0 0 500 103" aria-hidden="true"><path d="M12 6V82H484" fill="none" stroke="#afbec6"/>'+points.map(([t,b,r],i)=>{
   if(!(t>0&&b>=t&&r>=0))return ''
   const x=12+470*t/end,y=82-70*(r/b)/h
   return '<path d="M12 82L'+x+' '+y+'L'+(12+470*b/end)+' 82Z" stroke-width="1.7" stroke="'+colors[i%3]+'" fill="'+colors[i%3]+'" fill-opacity=".07"/>'
  }).join('')+'<g font-size="11" fill="#516f82"><text x="12" y="98">0</text><text x="484" y="98" text-anchor="end">'+(+end.toFixed(3))+' h</text></g></svg>'+note(t('各行的归一化三角响应，横轴为历时，未叠加降雨。不同月份也一同展示。','Relative triangular responses by row. Duration in hours, without rainfall. All listed months are shown together.'))
 }
 function reportList(){
  const root=q('.a7-reportlist')
  if(!root)return
  const category=db.reportCategory(state.type)
  const selected=new Set(state.items.map(key))
  const filtered=db.ids(category).filter(v=>up(v).includes(up(filter)))
  root.innerHTML=filtered.map(id=>'<label><input type="checkbox" data-report-id="'+esc(id)+'" '+(selected.has(key(id))?'checked':'')+'><span>'+esc(id)+'</span></label>').join('')||note(t('没有匹配的对象。','No matching objects.'))
  q('.a7-count').textContent=t('已选 ','Selected ')+state.items.length
 }
 function patternChart(){
  const el=q('.a7-pattern')
  if(!el)return
  const values=state.values.map(x=>finite(x)&&+x>=0?+x:null)
  const max=Math.max(...values,1),mean=values.reduce((a,b)=>a+b,0)/values.length
  const parts=values.map((x,i)=>{
   const h=x/max*64,c=x===null?'#d85b37':'#138b82'
   return '<rect x="'+(i*21+2)+'" y="'+(66-h)+'" width="17" height="'+Math.max(1,h)+'" rx="1.5" fill="'+c+'"><title>'+esc(patternName(state.type,i,en)+' · '+(x??'—'))+'</title></rect>'
  })
  const width=values.length*21,base=66-64/max
  el.innerHTML='<svg width="100%" height="66" preserveAspectRatio="none" viewBox="0 0 '+width+' 68" aria-hidden="true">'+parts.join('')+'<path d="M0 '+base+'H'+width+'" stroke="#d77b3d" stroke-dasharray="4 2"/></svg>'+
    '<small>'+t('橙线为 1 倍，算术平均','Orange line = 1 · Arithmetic mean')+' '+(values.includes(null)||!Number.isFinite(mean)?'—':Number(mean.toPrecision(6)))+'</small>'
 }
 function waterForm(){
  const x=db.unit,us=x.rain==='in',v=state.values||[],ids=k=>db.ids(k),fields=Inp.fields(sec,en?'en':'zh')
  const optional=[['',t('无','None')]]
  const f=(i,label,unit='')=>input('values.'+i,v[i],(label||fields[i])+(unit?' · '+unit:''))
  const list=(k,a)=>select('values.'+k,v[k],fields[k],a)
  const pollUnit=k=>db.pollUnit(k),loadUnit=k=>pollUnit(k)==='#/L'?'#':us?'lb':'kg'
  const patternIDs=ids('PATTERNS').map(k=>[k,k+' · '+title(db.curveType(k))])
  if(sec==='PATTERNS'){
   return grid(input('id',state.id,t('模式编号','Pattern ID'))+select('type',state.type,t('周期','Cycle'),labels(Object.keys(patterns))),2)+
    '<div class="a7-note72"><label for="a7-pattern-note">'+t('模式说明','Description')+'</label>'+btn('description',t('编辑说明…','Edit description…'),'','data-note72')+'</div><textarea id="a7-pattern-note" data-field="description" rows="2">'+esc(state.description||'')+'</textarea>'+
    chunk(t('时段倍数','Period multipliers'),'<div class="a7-pattern"></div>'+grid(v.map((_,i)=>f(i,patternName(state.type,i,en))).join(''),v.length>12?6:4),btn('pattern-paste',t('粘贴倍数','Paste factors'))+btn('copy-month',t('按首项填满','Fill from first')),
     t('倍数为 1 时不变。周内各日从周日开始，逐小时从零时开始。旱流同时选用逐小时和周末模式时，周末使用后者。','1 means unchanged. Weeks start on Sunday and hourly patterns at midnight. A weekend pattern replaces the hourly one on Saturday and Sunday for dry weather flow.'))+
      '<div class="a7-factors" hidden><textarea rows="2" aria-label="'+t('倍数列表','Multipliers')+'"></textarea>'+btn('pattern-fill',t('按顺序填写','Apply in order'))+btn('pattern-hide',t('取消','Cancel'))+'</div>'
  }
  if(upstream.includes(sec)){
   const flow=same(state.target,'FLOW'),mass=state.type==='MASS'
   const unit=flow?x.flow:mass?pollUnit(state.target).split('/')[0]+'/s':pollUnit(state.target)
   const head=grid(select('id',state.id,t('受水节点','Receiving node'),ids('NODE'),false)+
    select('target',state.target,t('变量','Constituent'),[['FLOW',t('流量','Flow')+' · '+x.flow],...ids('POLLUTANTS').map(k=>[k,k+' · '+pollUnit(k)])]),2)
   if(sec==='DWF'){
    return head+chunk(t('基准量','Base value'),grid(input('average',state.average,t('平均值','Average')+' · '+unit),2),btn('zero-average',t('平均值归零','Set average to zero')))+
     chunk(t('时段修正 · 可选','Time patterns · optional'),grid(v.map((x,i)=>'<div class="a7-slot">'+select('values.'+i,x,t('模式 ','Pattern ')+(i+1),[...optional,...patternIDs],false)+
      btn('in-pat',t('编辑','Edit'),'','data-i="'+i+'"')+btn('drop-pat',t('清除','Clear'),'','data-i="'+i+'"')+'</div>').join(''),2),'',
     t('平均值乘以各模式对应的倍数。同一周期只能有一个模式。周末模式在周六日替代普通小时模式。','Multiply the average by applicable factors. Choose at most one pattern per cycle. The weekend pattern replaces ordinary hours on Saturdays and Sundays.'))
   }
   return head+chunk(t('序列入流','Time series'),grid(select('series',state.series,t('时间序列','Series'),[...optional,...ids('TIMESERIES')],false)+f(1,t('序列缩放','Scale')),2),btn('in-series',t('编辑序列','Edit series'))+btn('drop-series',t('清除序列','Clear series')))+
    chunk(t('基线入流','Base inflow'),grid(f(2,t('基线值','Baseline'),mass?'':unit)+select('pattern',state.pattern,t('基线模式','Baseline pattern'),[...optional,...patternIDs],false),2),btn('in-pat',t('编辑模式','Edit pattern'))+btn('zero-base',t('基线归零','Set baseline to zero'))+btn('drop-pat',t('清除模式','Clear pattern')))+
    (flow?'':chunk(t('污染物输入方式','Pollutant input'),grid(select('type',state.type,t('类型','Type'),labels(['CONCEN','MASS']))+(mass?f(0,t('单位换算','Units factor'),'→ '+unit):''),2)))+
    note(t('入流为序列值乘缩放，加上基线值乘模式倍数。无序列时仅用基线。质量流率另乘单位换算系数。','Inflow equals the scaled series plus the baseline times its pattern. Without a series only the baseline applies. Mass rates also use the units factor.'))
  }
  if(sec==='POLLUTANTS'){
   const u=v[1]
   return grid(f(0)+list(1,chemUnits),2)+
    chunk(t('背景浓度','Background concentrations')+' · '+u,grid([2,3,4,9,10].map(i=>f(i)).join('')))+
    chunk(t('衰减与融雪','Decay and snow'),grid(f(5,'','1/d')+list(6,labels(['NO','YES'])),2))+
    chunk(t('伴生关系','Co-pollutant'),grid(list(7,[['*',t('无','None')],...ids('POLLUTANTS').filter(id=>!same(id,item?.tag))])+(v[7]!=='*'?f(8):''),2),'',
     t('伴生比例乘以所选污染物的冲刷量，计入本项。改变单位不会换算既有数据。','This fraction of the selected pollutant’s washoff contributes to this pollutant. Changing units does not convert existing data.'))
  }
  if(sec==='LANDUSES')return grid(f(0)+f(1,'','d')+f(2,'','0–1')+f(3,'','d'),2)+
    '<div class="a7-chips">'+btn('land-build',t('编辑累积','Edit buildup'))+btn('land-wash',t('编辑冲刷','Edit washoff'))+'</div>'+
   note(t('清扫间隔填 0 表示不清扫。可清除比例是 0 至 1 的小数，各污染物的清扫效率在冲刷页按百分数填写。','A zero interval disables sweeping. The available fraction is 0 to 1. Set each pollutant’s sweeping efficiency as a percentage under Washoff.'))
  if(pairs.includes(sec)){
   const cover=sec==='COVERAGES',entries=state.pairs
   const options=ids(cover?'LANDUSES':'POLLUTANTS')
   return grid(select('id',state.id,t('汇水区','Subcatchment'),ids('SUBCATCHMENTS'),false),2)+
    chunk(cover?t('用地分配','Distribution'):t('初始单位面积负荷','Initial load per unit area'),entries.map(({id,amount},i)=>{
     const k='pairs.'+i+'.',u=cover?'%':loadUnit(id)+'/'+x.area
     return line(i+1,grid(select(k+'id',id,fields[1],options,!cover)+input(k+'amount',amount,u),2),del('pair-remove',i))
    }).join(''),btn('pair-add',t('＋ 添加一项','+ Add entry')),cover?t('一个分区的面积百分比之和不应超过 100%。这里的分配不改变地表不透水率。','The sum should not exceed 100% per subcatchment. These fractions do not change surface imperviousness.'):
     t('请先指定用地与相应污染物。在模型初始时刻，按汇水区单位面积给出既有负荷。','Assign land uses and pollutants first. Enter the existing load per unit subcatchment area at the simulation start.'))
  }
  const b=sec==='BUILDUP',type=state.type,unit=loadUnit(state.target)+'/'+(same(v[3],'CURB')?x.length:x.area)
  const head=grid(select('id',state.id,t('用地类型','Land use'),ids('LANDUSES'),false)+select('target',state.target,t('污染物','Pollutant'),ids('POLLUTANTS'))+
   select('type',type,t('计算方式','Function'),(b?buildup:washoff).map(k=>[k,k==='NONE'?t('停用','None'):title(k)])))
  if(type==='NONE')return head+note(t('不启用此组合的计算。','This function is inactive for this pair.'))
  if(!b)return head+chunk(t('冲刷系数','Washoff parameters'),grid(f(0,type==='EMC'?t('平均浓度','Mean concentration'):t('系数 C1','Coefficient C1'),type==='EMC'?pollUnit(state.target):'')+(type==='EMC'?'':f(1,t('指数 C2','Exponent C2'))),2))+
   chunk(t('清除效率','Removal efficiencies')+' · %',grid(f(2,fields[5])+f(3,fields[6]),2))+
   note(t('效率范围 0 到 100。事件平均浓度法不使用指数。指数法以径流强度为输入，流量关系法以流量为输入。','Enter efficiencies from 0 to 100. EMC ignores the exponent. Exponential washoff uses runoff intensity. Rating curves use flow.'))
  const args=type==='EXT'?f(1,t('序列倍数','Series scale'))+select('values.2',v[2],t('时间序列','Series'),ids('TIMESERIES'),false):
   type==='SAT'?f(2,t('半饱和时间','Half-saturation time'),'d'):f(1,t('速率系数','Rate constant'),type==='EXP'?'1/d':'')+(type==='POW'?f(2,t('时间指数','Time exponent')):'')
  return head+chunk(t('累积参数','Buildup parameters'),grid(select('values.3',v[3],t('计量基准','Normalizer'),labels(['AREA','CURB']))+f(0,t('上限','Maximum'),unit)+args,2),'',
   t('按所选面积或路缘长度折算。上限是单位基准的累积量，速率与指数需要依据监测或校准确定。','The maximum is a load per unit area or curb length. Determine the rates and exponents from monitoring or calibration.'))
 }
 function drawLid(){
  const strip=q('.a7-lid-live')
  if(!strip)return
  const u=db.unit,area=u.length+'²'
  const fmt=n=>Number.isFinite(n)?Number(n.toPrecision(7)):'—'
  if(sec==='LID_USAGE'){
   const m=db.lidArea(state)
   const bar=(name,a,b,max,unit)=>{
    const p=x=>Number.isFinite(x/max)?Math.max(0,Math.min(x/max*100,100)):0
    return '<div class="a7-meter"><div>'+esc(name)+' <strong>'+fmt(a+b)+' / '+fmt(max)+' '+unit+'</strong></div><div><i style="width:'+p(a)+'%"></i><i style="width:'+Math.min(100-p(a),p(b))+'%"></i></div></div>'
   }
   strip.innerHTML=bar(t('设施总占地','Total LID area'),m.existing,m.own,m.area,area)+
    bar(t('接水份额','Capture share'),m.share,m.claimed-m.share,100,'%')+
    '<small>'+t('蓝灰为其余设施，青色为本项。当前占地','Grey represents other placements. Teal marks this placement')+' · '+fmt(m.own)+' '+area+(m.area>0?' · '+fmt(100*m.own/m.area)+'%':'')+'</small>'
   const ctrl=db.table.LID_CONTROLS.filter(control=>same(control.tag,state.values[1]))
   if(ctrl.length===1){
    const spec=db.draft('LID_CONTROLS',ctrl[0].index)
    if(!spec.locked&&lidSections[spec.type]){
     const order=lidSections[spec.type].map(k=>spec.layers.find(l=>l.kind===k)).filter(l=>l&&l.kind!=='DRAIN')
     strip.innerHTML+='<div class="a7-used-lid"><strong>'+esc(lidNames[spec.type][+en])+'</strong><small>'+t('构造示意，非比例','Layers, not to scale')+'</small>'+
      order.map(({kind,values})=>'<div class="a7-depth a7-'+kind+'"><span>'+esc(title(kind))+'</span><b>'+esc(values[0]||'—')+' '+u.rain+'</b></div>').join('')+'</div>'
    }
   }
  }else{
   const layers=lidSections[state.type].map(k=>state.layers.find(l=>l.kind===k)).filter(l=>l&&l.kind!=='DRAIN')
   strip.innerHTML=layers.map(({kind,values})=>'<div class="a7-depth a7-'+kind+'"><span>'+esc(title(kind))+
    '</span><b>'+esc(values[0]||'—')+' '+u.rain+'</b></div>').join('')+
    '<small>'+t('层次示意，非比例剖面。数字为表层深度或各层厚度。','Layer order, not to scale. Values give surface storage depth or layer thickness.')+'</small>'
  }
 }
 function drainDepth(layers,index){
  const heights=layers.filter(r=>['SOIL','SURFACE','STORAGE','PAVEMENT'].includes(r.kind)).map(r=>r.values[0])
  const offset=layers[index].values[2]
  if(!heights.every(h=>finite(h)&&h>=0)||!finite(offset)||offset<0)return NaN
  const d=heights.reduce((s,h)=>s+Number(h),0)-Number(offset)
  return d>0&&Number.isFinite(d)?Number(d.toPrecision(12)):NaN
 }
 function drainAssist(index){
  if(state.type==='RD')return ''
  const mark='data-i="'+index+'"',depth=drainDepth(state.layers,index),u=db.unit.rain
  const modes=[
   ['time',t('目标排空时间','Target drawdown time')],
   ['fixed',t('限制单位面积流量','Limit flow per unit area')],
   ['slots',t('按孔口面积初估','Estimate from slot area')],
   ['off',t('无排水管','No drain')]
  ]
  const field=(cl,label,value='')=>'<label><span>'+esc(label)+'</span><input inputmode="decimal" autocomplete="off" class="a7-'+cl+'" value="'+esc(value)+'"></label>'
  return '<details class="a7-drain"><summary>'+t('排水系数助手','Drain Advisor')+'</summary>'+
    note(t('按单位设施面积估算。q = C hⁿ，饱和水头 h 用 ','Rate per unit area. For q = C hⁿ, use h in ')+u+t('，流量 q 用 ', ' and q in ')+u+t('/h。C 随单位制和指数变化。','/h. Units of C depend on n and the project units.'))+
    note(t('底部不透水时可从层底排水，偏移填 0。要先蓄满再排，可将偏移设到蓄水层顶。','For a sealed base, consider a bottom drain with zero offset. To fill storage before drainage, set the offset to the top of storage.'))+
    (state.type==='RB'?note(t('雨水桶的延迟从雨停开始计时。填 0 表示持续开启。','Barrel delay measures dry hours before opening. Zero keeps the drain open.')):'')+
    '<label><span>'+t('估算条件','Estimate by')+'</span><select class="a7-drain-mode">'+modes.map(([v,label])=>'<option value="'+v+'">'+label+'</option>').join('')+'</select></label>'+
    '<div data-approach="time">'+grid(field('head',t('水头 D','Head D')+' · '+u,depth||'')+field('hours',t('目标 T','Target T')+' · h','24'),2)+
    note(t('n = 0.5，C = 2√D / T。D 从排水口量到地表并计入围堰。手填 D 后不再联动厚度，可恢复。此法假设初始饱和，不能保证实际排空时间。','n = 0.5, C = 2√D / T. D extends from the outlet to the surface plus the berm. Editing D pauses automatic updates. The estimate assumes saturation and cannot guarantee the drawdown time.'))+
    btn('drain-auto',t('恢复按构造取 D','Use layer depths'),'',mark)+'</div>'+
    '<div data-approach="fixed" hidden>'+field('capacity',t('单位面积排水上限','Flow limit per area')+' · '+u+'/h')+
    note(t('n = 0，C 取上限。有水才排，不表示持续有水流出。','Use n = 0 and C equal to the limit. Actual discharge depends on available water.'))+'</div>'+
    '<div data-approach="slots" hidden>'+field('slot-ratio',t('总孔口面积 ÷ 设施平面面积 · 小数','Total slot area ÷ LID footprint · fraction'))+
    note(t('按 5.1 帮助中的英制示例初估，n = 0.5，C ≈ 60 000 × 面积比。','US example from the 5.1 help. With n = 0.5 use C ≈ 60,000 × area ratio.')+
    (u==='mm'?t('本工程以毫米计，再乘 √25.4。',' Multiply by √25.4 for millimetres in this project.'):'')+
    t('孔口与设施面积用相同单位。调节阀可能降低实际流量。',' Use the same area units in the ratio. A flow regulator can reduce the rate.'))+'</div>'+
    '<div data-approach="off" hidden>'+note(t('仅将 C 设为 0，保留指数、偏移和延迟。','Set only C to zero. Retain the exponent, offset and delay.'))+'</div>'+
    '<div class="a7-chips">'+btn('drain-calc',t('估算','Estimate'),'',mark)+'<output aria-live="polite"></output>'+btn('drain-use',t('填入草稿','Use in draft'),'a7-accent','disabled '+mark)+'</div></details>'
 }
 function drainReset(panel){
  const mode=panel.querySelector('.a7-drain-mode').value
  panel.querySelectorAll('[data-approach]').forEach(p=>p.hidden=p.dataset.approach!==mode)
  panel.querySelector('[data-act=drain-use]').disabled=true
  panel.querySelector('output').textContent=''
 }
 function drainCalculate(b,i,a){
  const panel=b.closest('.a7-drain'),value=cls=>panel.querySelector('.a7-'+cls).value
  const mode=value('drain-mode'),out=panel.querySelector('output')
  const positive=x=>finite(x)&&x>0
  const fail=message=>{drainReset(panel);out.textContent=message}
  if(a==='drain-auto'){
   const head=panel.querySelector('.a7-head')
   delete head.dataset.manual
   head.value=drainDepth(state.layers,i)||''
   drainReset(panel);return
  }
  if(!['CMS','LPS','MLD','CFS','GPM','MGD'].includes(db.unit.flow))return fail(t('先核对流量单位。','Check the project flow units first.'))
  let c=0,n=null
  if(mode==='time'){
   const h=value('head'),hours=value('hours')
   if(!positive(h)||!positive(hours))return fail(t('D 与 T 都应大于 0。','D and T must be positive.'))
   c=2*Math.sqrt(h)/hours;n=0.5
  }else if(mode==='fixed'){
   c=value('capacity');n=0
   if(!positive(c))return fail(t('请填写正的排水上限。','Enter a positive flow limit.'))
  }else if(mode==='slots'){
   const ratio=value('slot-ratio')
   if(!positive(ratio)||ratio>1)return fail(t('面积比应大于 0 且不超过 1。','Use an area ratio above 0 and at most 1.'))
   c=60000*ratio*(db.unit.rain==='mm'?Math.sqrt(25.4):1);n=0.5
  }else if(mode!=='off')return
  c=Number(Number(c).toPrecision(12))
  if(!Number.isFinite(c)||mode!=='off'&&c<=0)return fail(t('估值超出范围。','Estimate outside numeric range.'))
  out.textContent='C = '+c+(n===null?'':' · n = '+n)
  panel.querySelector('[data-act=drain-use]').disabled=false
  if(a!=='drain-use')return
  const values=state.layers[i].values
  values[0]=String(c)
  if(n!==null)values[1]=String(n)
  for(const j of [0,1])q('[data-field="layers.'+i+'.values.'+j+'"]').value=values[j]
  const result=out.textContent;preview()
  out.textContent=result+t('　已填入，待应用',' · In draft')
 }
 function lidForm(){
  const x=db.unit,mm=x.rain,rate=mm+'/h',u=x.length,area=u+'²',v=state.values||[]
  const live='<div class="a7-lid-live"></div>'
  if(sec==='LID_USAGE'){
   const f=Inp.fields(sec,en?'en':'zh')
   const field=(i,label,unit='')=>input('values.'+i,v[i],(label||f[i])+(unit?' · '+unit:''))
   const targets=[['',t('默认出口','Default outlet')],...db.ids('NODE').map(id=>[id,t('节点','Node')+' · '+id]),
     ...db.ids('SUBCATCHMENTS').filter(id=>!same(id,v[0])).map(id=>[id,t('分区','Subcatchment')+' · '+id])]
   return '<div class="a7-chips">'+btn('lid-group',t('查看本区设施组','View group'))+btn('lid-full',t('一单元占满本区','Fill catchment with one unit'))+btn('lid-split',t('按数量占满本区','Full catchment by count'))+'</div>'+grid(select('values.0',v[0],f[0],db.ids('SUBCATCHMENTS'))+select('values.1',v[1],f[1],db.ids('LID_CONTROLS')),2)+
    live+chunk(t('单体与数量','Units and footprint'),grid(field(2)+field(3,'',area)+field(4,t('单体出流宽度','Outflow width'),u)),'',
      t('占地为数量乘以单体面积，不能超过汇水区。整区联动按面积除以数量，截接和回流设 0。单体用平方米或平方英尺。','Multiply unit area by count. Do not exceed catchment area. Full area divides the catchment by count, with capture and return set to zero. Enter square metres or feet.'))+
    chunk(t('截接与出流','Capture and return'),grid(field(5)+field(6)+select('values.7',v[7],f[7],[['0',t('否','No')],['1',t('是','Yes')]],false)),'',
      t('接水比例按这组设施合计，针对非设施部分不透水面的径流。回流开启时送至透水区，排水另有去向时仅回流地表出流。','Capture is the share of non-LID impervious runoff sent to this entire group. The return flag sends outflow to pervious land. Only surface runoff returns if the drain has a different outlet.'))+
    chunk(t('排水与记录 · 可选','Drain and report · optional'),grid(select('values.9',v[9],f[9],targets,false)+field(8),2),btn('lid-pick',t('浏览文件名…','Browse name…'))+btn('lid-name',t('生成文件名','Suggest name'))+btn('lid-clear',t('清除','Clear')),
      t('留空沿用默认去向、不开详细报告。输出文件名请保持唯一。浏览仅取文件名，实算写入独立目录，请在结果中另存。','Leave blank for the default destination and no detailed report. Choose a unique filename. Browse retains just the name. Save the staged report from the results after running.'))
  }
  const type=state.type,types=Object.keys(lidSections).map(k=>[k,k+' · '+lidNames[k][+en]])
  const opts=lidSections[type].filter(k=>!state.layers.some(r=>r.kind===k))
  const layer=(r,i)=>{
   const k=r.kind,f=Inp.fields(sec,en?'en':'zh',['',k])
   const units={SURFACE:[mm],SOIL:[mm,'','','',rate,'',mm],PAVEMENT:[mm,'','',rate],STORAGE:[mm,'',rate],DRAIN:[type==='RD'?rate:'','',mm],DRAINMAT:[mm]}[k]
   const hints={
    SURFACE:t('植被体积占比小于 1。坡度填百分数，植草沟边坡为水平距离除以高差。','Vegetation volume is a fraction below 1. Enter slope as a percent and swale side slope as run over rise.'),
    SOIL:t('萎蔫点小于田间持水率，田间持水率小于孔隙率。三者都用小数。','Wilting point < field capacity < porosity. Enter all three as fractions.'),
    PAVEMENT:t('孔隙比为孔隙体积除以固体体积。不透水比例取 0 到 1 之间的小数。','Void ratio is voids divided by solids. Use a fraction below 1 for impervious area.'),
    STORAGE:type==='RB'?t('雨水桶用蓄水高度。引擎将空隙率视为 1，不计下渗。','For barrels the engine uses full void fraction and no seepage.'):
     t('孔隙比为孔隙体积除以固体体积，与土壤孔隙率的口径不同。','Void ratio is voids divided by solids. Soil porosity uses total volume.'),
    DRAIN:type==='RD'?t('屋面断接只用排水上限，表示檐沟与落水管溢流前能承受的最大强度。无此排水限额可填 0。','For disconnected roofs, enter only the gutter and downspout capacity before overflowing. Use zero if not applicable.'):
     t('系数为零表示无排水。偏移从蓄水层底部量起，延迟仅用于雨水桶。','A zero coefficient disables drainage. Measure offset from the storage base. Delay applies only to barrels.'),
    DRAINMAT:t('垫层孔隙率按孔隙占总体积的比例填写。','Enter the void fraction of the total mat volume.')
   }
   const body=r.values.map((y,j)=>{
    const unit=units[j]
    if(type==='RD'&&k==='DRAIN'&&(!j||finite(y)&&+y>=0&&(j!==2||+y===0)))return j===0?input('layers.'+i+'.values.0',y,t('屋面排水上限','Flow capacity')+' · '+rate):''
    return input('layers.'+i+'.values.'+j,y,f[j+2]+(j===2&&['SURFACE','DRAINMAT'].includes(k)?t(' · 曼宁 n',' · Manning n'):'')+(unit?' · '+unit:''))
   }).join('')
   return chunk(title(k)+' · '+k,grid(body)+(k==='DRAIN'?drainAssist(i):''),lidOptional(type,k)?del('lid-drop',i):'',hints[k])
  }
  return grid(input('id',state.id,t('设施编号','Control ID'))+
   (item?'<label><span>'+t('设施类型','Type')+'</span><input disabled value="'+esc(types.find(x=>x[0]===type)[1])+'"></label>':
    select('type',type,t('设施类型 · 更换会重置分层','Type · changing resets layers'),types)),2)+live+
   (opts.length?'<div class="a7-chips">'+opts.map(k=>btn('lid-add','＋ '+title(k),'a7-accent','data-layer="'+k+'"')).join('')+'</div>':'')+
   state.layers.map(layer).join('')
 }
 function climateForm(){
  const x=db.unit,temp=sec==='TEMPERATURE',us=x.rain==='in',deg=us?'°F':'°C',mm=x.rain
  const f=(i,label,unit='',ph='')=>input('values.'+i,state.values[i],label+(unit?' · '+unit:''),ph)
  if(sec==='SNOWPACKS'){
   const options=snows.filter(k=>!state.snow.some(r=>r.type===k))
   const surface=(row,i)=>{
    const k=row.type,v=row.values,rem=k==='REMOVAL'
    const field=(j,label,u='')=>input('snow.'+i+'.values.'+j,v[j],label+(u?' · '+u:''))
    const rate=mm+'/h/'+deg
    const controls=rem?field(0,t('开始清运水当量','Plowing depth'),mm)+
     [t('移出场地','Off-site'),t('转入硬地','To impervious'),t('转入透水地','To pervious'),t('即时融化','Immediate melt'),t('移至别区','To another catchment')].map((label,j)=>field(j+1,label)).join('')+
     select('snow.'+i+'.values.6',v[6],t('接收汇水区','Destination'),[['',t('无','None')],...db.ids('SUBCATCHMENTS')],false):
     field(0,t('最低融化系数','Minimum melt'),rate)+field(1,t('最高融化系数','Maximum melt'),rate)+field(2,t('融雪基温','Base temperature'),deg)+
     field(3,t('持水比例','Free water fraction'))+field(4,t('初始雪水当量','Initial snow water'),mm)+field(5,t('初始自由水','Initial free water'),mm)+
     (k==='PLOWABLE'?field(6,t('可清扫硬地占比','Plowable fraction')):field(6,t('全覆盖雪水当量','Full cover depth'),mm))
    const hint=rem?t('五项分配填 0 至 1 的小数，总和不能超过 1。','Use fractions from 0 to 1. Their total must not exceed 1.'):t('雪深按等效水深填报。各比例用 0 到 1 表示。','Use water-equivalent depths and fractions from 0 to 1.')
    return chunk(title(k),grid(controls)+(rem?'<div data-snow-total></div>':''),del('snow-drop',i),hint)
   }
   return grid(input('id',state.id,t('积雪组编号','Snow pack ID')),2)+
    (options.length?'<div class="a7-chips">'+options.map(k=>btn('snow-add','＋ '+title(k),'a7-accent','data-surface="'+k+'"')).join('')+'</div>':'')+
    state.snow.map(surface).join('')
  }
  const type=state.type,v=state.values
  const canClear=temp&&(item?isTempSource(item):!db.table.TEMPERATURE.some(isTempSource))
  const settings=(temp?tempTypes:evapTypes).map(k=>[k,!temp&&k==='TEMPERATURE'?t('按气温推算蒸发','Estimate from temperature'):title(k)])
  if(canClear)settings.unshift(['NONE',t('无数据','No data')])
  const head=(temp?temperatureSource():'')+grid(select('type',type,temp?t('气温来源或风雪设置','Temperature source or setting'):t('设置项目','Setting'),settings)+
   (type==='ADC'?select('mode',state.mode,t('地表','Surface'),[['IMPERV',t('不透水','Impervious')],['PERV',t('透水','Pervious')]]):
   type==='WINDSPEED'?select('mode',state.mode,t('来源','Source'),labels(['MONTHLY','FILE'])):''),2)
  let body=''
  if(noTemperature())return head+chunk(t('无气温数据','No temperature data'),note(t('适用于不模拟融雪且蒸发和风速不依赖气象文件的工程。只清除气温来源，不会写入虚构的零温度。','Use when snowmelt is off and wind and evaporation do not require a climate file. This clears the source without inserting zero temperatures.')))
  if(type==='TIMESERIES')body=grid(select('values.0',v[0],t('时间序列','Series')+' · '+(temp?deg:mm+'/d'),db.ids('TIMESERIES'),false),2)+btn('series-open',t('编辑关联序列','Edit linked series'))
  if(type==='FILE'&&temp)body=grid(f(0,t('气象文件路径','Climate file path'))+f(1,t('从此日期读取 · 可选','Read from · optional'),'','MM/DD/YYYY'),1)+btn('climate-pick',t('浏览气象文件','Browse climate files'))
  if(type==='SNOWMELT')body=grid(f(0,t('雨雪分界温度','Rain/snow threshold'),deg)+f(1,t('前期温度权重','ATI weight'))+
    f(2,t('负融雪比 · 比例','Negative melt ratio · fraction'))+f(3,t('海拔','Elevation'),x.length)+f(4,t('纬度','Latitude'),'°')+f(5,t('经度修正','Longitude correction'),'min'),2)
  if(type==='ADC')body=grid(v.map((x,i)=>f(i,i*10+'%')).join(''),5)+note(t('横坐标为雪水当量与全覆盖水深之比。各格填写对应的积雪覆盖比例，0 到 1。','Each heading is the snow water depth relative to full cover. Enter the corresponding covered fraction from 0 to 1.'))+btn('adc-full',t('无消退 · 全为 1','No depletion · all 1'))+btn('adc-natural',t('自然区域示例','Natural-area example'))+note(t('自然区域为 EPA 水文参考手册第 6-3 表示例，非现场资料。','Natural profile from EPA Hydrology Reference, Table 6-3. Illustrative values.'))
  if(type==='DRY_ONLY')body=grid(select('values.0',v[0],title(type),labels(['YES','NO']),false),2)
  if(type==='RECOVERY')body=grid(select('values.0',v[0],t('逐月模式','Monthly pattern'),db.ids('PATTERNS').filter(id=>db.curveType(id)==='MONTHLY'),false),2)+btn('pattern-open',t('编辑恢复模式','Edit recovery pattern'))+(item?btn('unlink',t('移除关联','Unlink pattern')):'')
  if(type==='CONSTANT')body=grid(f(0,t('蒸发率','Evaporation rate'),mm+'/d'),2)
  if(type==='TEMPERATURE'||type==='WINDSPEED'&&state.mode==='FILE')body=note(t('使用气温与风雪中指定的气象文件。需核对文件含对应的逐日数据。','Uses the climate file defined under Climate. Check that the file has the required daily observations.'))
  if(v.length===12){
   const u=type==='WINDSPEED'?(us?'mph':'km/h'):type==='FILE'?t('蒸发皿系数','Pan coefficient'):mm+'/d'
   return head+chunk(t('逐月输入','Monthly values')+' · '+u,grid(v.map((x,i)=>f(i,patternName('MONTHLY',i,en))).join(''),4),
    btn('copy-month',t('按一月填满','Fill from January')),type==='FILE'?t('用气象文件中的蒸发皿观测值乘以对应月份的系数。','Multiply each observed pan value in the climate file by the coefficient for its month.'):'')
  }
  return head+chunk(type,body)
 }
 function form(){
  const x=db.unit
  if(state.locked)return note(t('该记录含旧版、多义或未识别的写法。已保留原文，请转到数据表核对。','Legacy, ambiguous or unrecognised syntax. Source preserved. Open the table to review.'))
  if(sec==='AQUIFERS'||sec==='GROUNDWATER'){
   const aq=sec==='AQUIFERS',v=state.values,labels=Inp.fields(sec,en?'en':'zh'),f=(i,u='',hint='')=>input('values.'+i,v[i],labels[i]+(u?' · '+u:''),hint)
   const rate=x.rain+'/h'
   if(aq)return grid(f(0)+f(4,rate),2)+
    chunk(t('土壤水分 · 0 到 1','Water content · 0 to 1'),grid(f(2)+f(3)+f(1)+f(12),4))+
    chunk(t('导水与蒸发','Transport and evaporation'),grid(f(5)+f(6,x.length)+f(7)+f(8,x.length)+f(9,rate)+select('values.13',v[13],labels[13],[['',t('无','None')],...db.ids('PATTERNS')],false)))+
    chunk(t('初始标高','Initial elevations'),grid(f(10,x.length)+f(11,x.length),2),t('修改共享含水层会影响所有引用它的汇水区。','Edits to a shared aquifer affect all linked subcatchments.'))
   return grid(select('values.0',v[0],labels[0],db.ids('SUBCATCHMENTS'),false)+select('values.1',v[1],labels[1],db.ids('AQUIFERS'),false)+select('values.2',v[2],labels[2],db.ids('NODE'),false))+
    chunk(t('地表与节点','Surface and receiving node'),grid(f(3,x.length)+f(9,x.length)+f(10,x.length,'*')),t('节点高程留空将写入 *，沿用节点底高程。','A blank node elevation writes * to use the node invert.'))+
    chunk(t('侧向交换系数','Lateral flow coefficients'),grid([4,5,6,7,8].map(i=>f(i)).join(''),5),t('A1、A2 分别配合 B1、B2。A3 为交互项，系数应由场地条件确定。','A1 and A2 pair with B1 and B2. A3 is the interaction coefficient. Use site-specific values.'))+
    note(t('标准侧向项 QL = A1·(Hgw − Hcb)^B1 − A2·(Hsw − Hcb)^B2 + A3·Hgw·Hsw。深层项 QD = LGLR·Hgw/Hgs。各水头相对于含水层底部，另查 GWF 自定义项。QL 的单位取决于制式，公制 m³/s/ha、英制 ft³/s/ac。LGLR 为含水层深层渗漏率，单位为 mm/h 或 in/h。','Standard lateral term QL = A1·(Hgw − Hcb)^B1 − A2·(Hsw − Hcb)^B2 + A3·Hgw·Hsw. Deep term QD = LGLR·Hgw/Hgs. Heads are above the aquifer base. Review custom GWF terms separately. QL is in m³/s/ha or ft³/s/ac. LGLR is the aquifer lower groundwater loss rate in mm/h or in/h.')+t(' 侧向流量用 ',' Lateral flow in ')+(x.rain==='in'?'ft³/s/ac':'m³/s/ha')+t('，深层损失率用 ',' · Deep loss rate in ')+x.rain+'/h')+
    chunk(t('分区初始条件 · 可选','Local overrides · optional'),grid(f(11,x.length,'*')+f(12,x.length,'*')+f(13,'','*')),t('留空或填 * 沿用含水层初值。仅影响当前汇水区。','Leave blank or enter * to inherit aquifer values for this subcatchment.'))
  }
  if(water.includes(sec))return waterForm()
  if(climate.includes(sec))return climateForm()
  if(lids.includes(sec))return lidForm()
  if(sec==='CONTROLS')return rules()
  if(sec==='TREATMENT'||sec==='GWF')return formula()
  if(sec==='HYDROGRAPHS')return hydrograph()
  if(sec==='RDII')return grid(select('id',state.id,t('受水节点','Receiving node'),db.ids('NODE'),false)+
    select('group',state.group,t('单位线组','Hydrograph group'),db.ids('HYDROGRAPHS'),false)+input('area',state.area,t('服务面积','Service area')+' · '+x.area))+
    btn('in-hydro',t('编辑单位线组','Edit UH group'))+(item?btn('unlink',t('移除关联','Unlink group')):'')+
    note(t('一个节点仅对应一个单位线组。先在雨致入流单位线中指定雨量计和响应，再在这里关联。','One hydrograph group per node. First select a gage and define responses under Unit hydrographs.'))
  if(sec==='ADJUSTMENTS'){
   const j=adjustments.indexOf(state.type),unit=[x.rain==='in'?'°F':'°C',x.rain+'/d','×','×'][j]
   return grid(select('type',state.type,t('调整参数','Variable'),labels(adjustments)))+
    chunk(t('按月份填写','Monthly inputs')+' · '+unit,grid(state.values.map((v,i)=>input('values.'+i,v,en?months[i+1]:i+1+' 月')).join(''),4),
    btn('adjust-clear',t('清除所有修正','Clear all'))+btn('adjust-reset',t('本项复位','Neutral values'))+btn('copy-month',t('按一月填满','Fill from January')),j<2?t('在原值上加减。填 0 表示不调整。','Offset from the original. Use 0 for no adjustment.'):t('应用倍数，1 表示不变，0 会将该项降到零。','Multiply the original. Use 1 for unchanged. Zero suppresses the value.'))
  }
  const cat=db.reportCategory(state.type)
  return grid(select('type',state.type,t('报告项目','Report field'),labels(reportTypes))+
   select('scope',state.scope,t('输出内容','Selection'),labels(cat?['ALL','NONE','SOME']:['YES','NO'])),2)+
   (cat&&state.scope==='SOME'?chunk(t('选择编号','Choose IDs'),
   '<input class="a7-filter" placeholder="'+t('查找编号','Find ID')+'" aria-label="'+t('查找编号','Find ID')+'" value="'+esc(filter)+'"><div class="a7-reportlist"></div>',
   '<span class="a7-count"></span>'+btn('report-plus',t('加入筛选','Add matches'))+btn('report-minus',t('移出筛选','Remove matches'))+btn('report-clear',t('清空选择','Clear'))):
   note(t('指定对象只影响时序输出范围。引擎仍会计算未逐时保存的对象。','The selection controls saved time series. The engine still models unreported objects.')))
 }
 function draw(){
  const pane=q('.a7-scroll'),offset=pane.scrollTop
  pane.innerHTML=form()
  pane.scrollTop=offset
  reportList()
  if(sec==='HYDROGRAPHS'&&!state.locked)hydroGrid()
  if(q('.a7-filter'))q('.a7-filter').oninput=e=>{filter=e.target.value;reportList()}
  preview()
 }
 function preview(){
  if(sec==='LID_USAGE'&&!state.locked)fullPlacement(db,state,d,t)
  const head=q('.a7-drain .a7-head')
  if(head&&sec==='LID_CONTROLS'){
   const depth=drainDepth(state.layers,state.layers.findIndex(x=>x.kind==='DRAIN'))
   if(!head.dataset.manual)head.value=depth||''
   drainReset(head.closest('.a7-drain'))
  }
  changed=JSON.stringify(state)!==initialState
  const before=item?.rows.map(r=>r.raw).join('\n')||''
  const preview=q('.a7-preview')
  candidate=null;error=''
  try{candidate=db.proposed(state,resetWater72())}catch(e){error=e.message}
  q('.a7-original').hidden=!before
  q('.a7-original pre').textContent=before
  q('.a7-plan').textContent=resetWater72()&&!error?t('移除本项自定义公式，恢复标准计算','Remove this expression and restore the standard equation'):noTemperature()&&!error?t('不写入气温来源','No temperature source record'):state.locked?before:candidate?.preview||'—'
  q('.a7-message').textContent=error||candidate?.warnings.join(' ')||t('已检查当前表单语法和引用。运行模型后核对结果。','Current form and references checked. Run the model to confirm behaviour.')
  preview.dataset.state=error?'bad':candidate?.warnings.length?'warn':'ok'
  q('[data-act=save]').disabled=!!error||noTemperature()&&!item||!changed&&!!item&&!state.legacy
  q('[data-act=delete]').hidden=!item||!!state.locked
  q('[data-act=duplicate]').hidden=!item||!!state.locked||noTemperature()
  feedback(changed?t('草稿 · 尚未写入','Draft · not applied'):t('仅修改当前记录，可撤销','One record per edit · undo available'))
  chart()
  if(sec==='SNOWPACKS'&&!state.locked)snowTotal()
  if(sec==='PATTERNS'&&!state.locked)patternChart()
  if(lids.includes(sec)&&!state.locked)drawLid()
 }
 function ask(message,work,caption){
  pending=work
  const bar=q('.a7-confirm')
  bar.hidden=false
  for(const el of many(':scope>header,:scope>nav,.a7-middle,:scope>footer'))el.inert=true
  q('.a7-confirm strong').textContent=message
  q('[data-act=agree]').textContent=caption
  q('[data-act=decline]').focus()
 }
 function discard(work){
  if(changed)ask(t('放弃当前未应用的修改？','Discard the unapplied changes?'),work,t('放弃','Discard'))
  else work()
 }
 function finish(){d.close();d.remove()}
 function resetWater72(){
   if(sec!=='GWF'||!item||state.locked||String(state.expr??'').trim())return false
   const r=item.rows[0].a
   return same(state.id,r[0])&&same(state.target,up(r[1])==='LAT'?'LATERAL':r[1])
 }
 function commit(remove){
  try{
   assertion(!running&&baseline===source,t('模型已更新或正在运行，请重新打开。','The model changed or is running. Reopen this editor.'))
   const next=db.proposed(state,remove).apply()
   if(next!==source)edit(next,true)
   baseline=source;db=create(baseline,en)
   const index=noTemperature()?-1:remove?Math.min(state.index,db.table[sec].length-1):state.index<0?db.table[sec].length-1:state.index
   begin(sec,index)
   feedback(remove?t('已移除。可撤销。','Removed. Undo available.'):t('已应用到模型。运行后查看结果。','Applied to model. Run to review results.'))
  }catch(e){feedback(e.message)}
 }
 function setField(el){
  const k=el.dataset.field
  if(!k)return
  const fields=k.split('.'),prop=fields.pop(),obj=fields.reduce((o,p)=>o[p],state)
  const v=el.value
  if(prop==='as'){obj.rhs=v==='VARIABLE'?{...obj.lhs}:null;obj.value=''}
  else if(prop==='type'&&sec==='CONTROLS'){
   if(fields[0]==='when'){
    obj.type=v;obj.attr=attributes[v][0];obj.id=v==='SIMULATION'?'':db.ids(v)[0]||''
    if(fields[2]==='lhs')state.when[+fields[1]].value=''
   }else Object.assign(obj,actionFor(v,db.ids(v)[0]||''))
  }else{
   if(sec==='TEMPERATURE'&&prop==='type')temperatureMemory[state.type]={mode:state.mode,values:state.values.slice()}
   obj[prop]=v
   if(sec==='LID_CONTROLS'&&prop==='type'){
    state.layers=lidDefault(v)
   }else if((sec==='EVAPORATION'||sec==='TEMPERATURE')&&['type','mode'].includes(prop)){
    if(prop==='type')state.mode=v==='ADC'?'IMPERV':v==='WINDSPEED'?'MONTHLY':''
    state.values=climateFields(sec,state.type,state.mode,db.ids('TIMESERIES')[0])
    if(sec==='TEMPERATURE'&&prop==='type'&&Object.hasOwn(temperatureMemory,v))Object.assign(state,temperatureMemory[v])
   }else if(sec==='PATTERNS'&&prop==='type'){
    state.values=Array.from({length:patternLen(v)},(_,i)=>state.values[i]??'1')
   }else if(sec==='INFLOWS'&&prop==='target'){
    state.type=same(v,'FLOW')?'FLOW':'CONCEN';state.values[0]='1'
   }else if(sec==='INFLOWS'&&prop==='type'&&v!=='MASS')state.values[0]='1'
   else if(loading.includes(sec)&&prop==='type'){
    state.values=sec==='BUILDUP'?['','0',v==='EXT'?db.ids('TIMESERIES')[0]||'':'0','AREA']:['','0',state.values[2],state.values[3]]
   }else if(sec==='POLLUTANTS'&&prop==='7'&&v==='*')state.values[8]='0'
   else if(prop==='type'&&sec==='REPORT'){
    state.scope=db.reportCategory(v)?'ALL':'YES';state.items=[];filter=''
   }else if(prop==='type'&&sec==='ADJUSTMENTS'){
    state.values=Array(12).fill(adjustments.indexOf(v)<2?'0':'1')
   }else if(prop==='attr'&&sec==='CONTROLS'){
    if(fields[0]==='when'&&fields[2]==='lhs'){
     const w=state.when[+fields[1]]
     w.value=v==='STATUS'?stateChoices(w.lhs.type)[0]:''
    }else if(fields[0]!=='when'){
     obj.method='VALUE';obj.args=[v==='STATUS'?stateChoices(obj.type)[0]:'']
    }
   }else if(prop==='method'){
    obj.args=v==='PID'?['','','']:v==='VALUE'?['']:[db.ids(v==='CURVE'?'CURVES':'TIMESERIES')[0]||'']
   }
  }
  if(el.hasAttribute('data-redraw'))draw()
  else preview()
 }
 function click(e){
  const b=e.target.closest('button')
  if(!b||b.disabled)return
  const a=b.dataset.act,i=+b.dataset.i
  if(pending){
   const fn=pending;pending=null;q('.a7-confirm').hidden=true
   for(const el of many(':scope>header,:scope>nav,.a7-middle,:scope>footer'))el.inert=false
   if(a==='agree'){fn();return}
   if(a==='decline')return
  }
  const tab=b.dataset.tab||b.dataset.category
  if(tab){if(tab!==sec)discard(()=>begin(tab,db.table[tab].length?0:-1));return}
  if(b.hasAttribute('data-index')){discard(()=>begin(sec,+b.dataset.index));return}
  if(a==='close')return discard(finish)
  if(a==='new')return discard(()=>begin(sec,-1))
  if(a==='description')return Flow7Editor.description(q('[data-field=description]'),state.id,en)
  if(a==='temp-source')return discard(()=>begin('TEMPERATURE',db.table.TEMPERATURE.findIndex(isTempSource)))
  if(a==='month-jump'||a==='month-add')return monthAction(a,b)
  if(a==='table')return discard(()=>{const i0=item?.rows[0]?.offset??0;finish();dataTab(sec);activeView?.goto?.(sec,i0,true)})
  if(a==='lid-group')return discard(()=>{const zone=state.values[0];finish();lidGroups(zone)})
  if(a==='lid-split'){
   const reason=fullPlacement(db,state,d,t,true)
   if(reason)return feedback(reason)
   preview();return
  }
  if(a==='lid-full'){
   const sum=db.lidArea(state)
   if(sum.bad||sum.existing>0)return feedback(t('请先核对面积和其他启用的布设。','Review area and other placements first.'))
   state.values[2]='1';state.values[3]=String(sum.area);state.values[6]=state.values[7]='0'
  }
  if(a==='lid-clear')state.values[8]=''
  if(a==='lid-pick'){
   const now=state,previous=now.values[8]
   b.disabled=true
   return api('editor7',{op:'lid-report'}).then(name=>{
    if(name&&state===now&&previous===state.values[8]&&baseline===source&&b.isConnected&&!pending){state.values[8]=name;draw()}
   }).catch(ex=>feedback(ex.message)).finally(()=>{b.disabled=false})
  }
  if(a==='zero-base'){state.values[2]='0';draw();return}
  if(a==='zero-average'){state.average='0';draw();return}
  if(a==='drop-series'){state.series='';draw();return}
  if(a==='drop-pat'){
    if(sec==='DWF')state.values[i]=''
    else state.pattern=''
    draw();return
  }
  if(a==='in-hydro')return discard(()=>begin('HYDROGRAPHS',db.table.HYDROGRAPHS.findIndex(x=>same(x.tag,state.group))))
  if(a==='land-build'||a==='land-wash'){
   if(!item||changed)return feedback(t('请先应用用地记录。','Apply the land use before editing its functions.'))
   const id=state.values[0],s=a==='land-build'?'BUILDUP':'WASHOFF',i=db.table[s].findIndex(r=>same(r.rows[0].a[0],id))
   begin(s,i);if(i<0){state.id=id;draw()}return
  }
  if(a==='in-series')return discard(()=>{const id=state.series||'';finish();Flow7Editor.open('TIMESERIES',id)})
  if(a==='in-pat')return discard(()=>{
   const id=sec==='INFLOWS'?state.pattern:state.values[i]
   begin('PATTERNS',id?db.table.PATTERNS.findIndex(r=>same(r.tag,id)):-1)
  })
  if(a==='adc-natural')state.values=['0.10','0.35','0.53','0.66','0.75','0.82','0.87','0.92','0.95','0.98']
  if(a==='pattern-paste'){q('.a7-factors').hidden=false;q('.a7-factors textarea').focus();return}
  if(a==='pattern-hide'){q('.a7-factors').hidden=true;return}
  if(a==='pattern-fill'){
   const raw=q('.a7-factors textarea').value.trim()
   const values=raw.split(/[,\t\r\n ]+/)
   if(!raw||values.length!==state.values.length||values.some(x=>!finite(x)||+x<0)||/[,\t][ ]*[,\t]/.test(raw))
    return feedback(t('请按时段顺序给出完整非负倍数，所需数量 ','Provide all non-negative factors in time order. Expected ')+state.values.length)
   state.values=values
  }
  if(a==='adjust-clear'){
   if(!db.table.ADJUSTMENTS.length){state.values.fill(adjustments.indexOf(state.type)<2?'0':'1');draw();return}
   return ask(t('删除所有逐月修正，放弃本页草稿？','Remove all monthly adjustments and discard this draft?'),()=>{
    try{
     assertion(!running&&source===baseline,t('请重新打开工程。','Reopen this project.'))
     let text=baseline
     for(let j=db.table.ADJUSTMENTS.length-1;j>=0;j--){
      const b=create(text,en)
      text=b.proposed(b.draft('ADJUSTMENTS',j),true).apply()
     }
     edit(text,true);baseline=source;db=create(source,en);begin('ADJUSTMENTS',-1)
    }catch(ex){feedback(ex.message)}
   },t('清除所有修正','Clear all'))
  }
  if(a==='lid-name')state.values[8]=('LID_'+state.values[0]+'_'+state.values[1]+'_'+(state.index<0?db.table.LID_USAGE.length+1:state.index+1)).replace(/[^a-zA-Z0-9_-]/g,'_')+'.txt'
  if(['drain-auto','drain-calc','drain-use'].includes(a))return drainCalculate(b,i,a)
  if(a==='report-plus'||a==='report-minus'){
   const ids=db.ids(db.reportCategory(state.type)).filter(id=>up(id).includes(up(filter)))
   const subset=new Set(ids.map(key))
   state.items=state.items.filter(id=>!subset.has(key(id)))
   if(a==='report-plus')state.items.push(...ids)
  }
  if(a==='adjust-reset')state.values.fill(adjustments.indexOf(state.type)<2?'0':'1')
  if(a==='adc-full')state.values.fill('1')
  if(a==='series-open')return discard(()=>{const id=state.values[0];finish();Flow7Editor.open('TIMESERIES',id)})
  if(a==='pattern-open')return discard(()=>begin('PATTERNS',db.table.PATTERNS.findIndex(x=>same(x.tag,state.values[0]))))
  if(a==='save'&&noTemperature()&&item)return ask(t('仅移除本工程的气温来源？时序对象和外部文件将保留。','Remove the project temperature source? Time series and external files will be kept.'),()=>commit(false),t('确认无数据','Use no data'))
  if(a==='climate-pick'){
   const now=state
   api('pickInterface7',{kind:'CLIMATE'}).then(path=>{if(path&&sec==='TEMPERATURE'&&state.type==='FILE'&&!pending&&now===state&&d.isConnected&&baseline===source){state.values[0]=path;draw()}}).catch(ex=>feedback(ex.message))
   return
  }
  if(a==='save'&&resetWater72())return ask(t('移除当前自定义公式，恢复标准计算？','Remove this expression and use the standard equation?')+' · '+state.id+' / '+state.target,()=>commit(true),t('恢复标准公式','Use standard'))
  if(a==='save')return commit(false)
  if(a==='reset')return begin(sec,state.index)
  if(a==='delete'||a==='unlink'){
   try{db.proposed(state,true)}catch(e){feedback(e.message);return}
   return ask(t('从模型中移除 ','Remove from model · ')+item.tag+'?',()=>commit(true),t('确认移除','Remove'))
  }
  if(a==='duplicate'){
   const copy=JSON.parse(JSON.stringify(state,(k,v)=>['line','priorityLine','gageLine'].includes(k)?undefined:v))
   begin(sec,-1)
   if(['CONTROLS','HYDROGRAPHS','PATTERNS','SNOWPACKS','LID_CONTROLS',...pairs].includes(sec))copy.id=state.id
   else if(sec==='LID_USAGE'){copy.values[0]=state.values[0];copy.values[8]=''}
   else if(['POLLUTANTS','LANDUSES'].includes(sec))copy.values[0]=state.values[0]
   else if(sec==='RDII')copy.id=state.id
   else if(['AQUIFERS','GROUNDWATER'].includes(sec))copy.values[0]=state.values[0]
   copy.index=-1;state=copy;initialState='';draw();return
  }
  if(a==='add-when')state.when.push(db.newWhen())
  if(a==='add-yes'||a==='add-no')state[a.slice(4)].push(db.newAct())
  if(a?.startsWith('drop-'))state[a.slice(5)].splice(i,1)
  if(a==='response-add'){
   const row=db.response()
   for(const period of months){const speed=speeds.find(x=>!state.responses.some(q=>q.period===period&&q.speed===x));if(speed){Object.assign(row,{period,speed});break}}
   state.responses.push(row)
  }
  if(a==='response-drop')state.responses.splice(i,1)
  if(a==='copy-month')state.values.fill(state.values[0])
  if(a==='snow-add')state.snow.push(snowLine(b.dataset.surface))
  if(a==='snow-drop')state.snow.splice(i,1)
  if(a==='lid-add'){
   const order=lidSections[state.type],k=b.dataset.layer
   const at=state.layers.findIndex(r=>order.indexOf(r.kind)>order.indexOf(k))
   state.layers.splice(at<0?state.layers.length:at,0,lidLayer(state.type,k))
  }
  if(a==='lid-drop')state.layers.splice(i,1)
  if(a==='pair-remove')state.pairs.splice(i,1)
  if(a==='pair-add'){
   const id=db.ids(sec==='COVERAGES'?'LANDUSES':'POLLUTANTS').find(x=>!state.pairs.some(p=>same(p.id,x)))
   state.pairs.push({id:id||'',amount:''})
  }
  if(a==='report-clear')state.items=[]
  if(a==='token'){
   const area=q('textarea'),token=b.dataset.token
   area.setRangeText(token,area.selectionStart,area.selectionEnd,'end')
   if(token.endsWith('()'))area.setSelectionRange(area.selectionStart-1,area.selectionStart-1)
   area.focus();state.expr=area.value;preview();return
  }
  draw()
  if(a?.startsWith('add-')||a==='response-add'){
   const which={'add-when':'when','add-yes':'yes','add-no':'no','response-add':'responses'}[a]
   q('[data-field^="'+which+'.'+(state[which].length-1)+'."]')?.scrollIntoView({block:'nearest'})
  }
 }
 d.innerHTML='<header class="a7-top"><div><h2>'+t('高级模型编辑','Advanced model editor')+'</h2><small>SWMM 5.1.010</small></div>'+btn('table',t('转到数据表','Open table'))+btn('close',t('关闭','Close'))+'</header>'+
 '<nav class="a7-tabs"></nav><div class="a7-middle"><aside class="a7-side"><div class="a7-sidehead"><b class="a7-title"></b>'+btn('new',t('＋ 新建','+ New'),'a7-accent')+'</div><input class="a7-search" placeholder="'+t('查找记录','Find record')+'" aria-label="'+t('查找记录','Find record')+'"><div class="a7-list"></div></aside>'+
 '<main class="a7-body"><header><strong class="a7-mode"></strong>'+btn('duplicate',t('复制为新项','Duplicate'))+btn('delete',t('移除','Remove'),'a7-danger')+'</header><div class="a7-scroll"></div></main>'+
 '<aside class="a7-preview"><div class="a7-code"></div><h3>'+t('写入预览','Proposed lines')+'</h3><pre class="a7-plan"></pre><div role="status" class="a7-message"></div><details class="a7-original"><summary>'+t('当前原文','Current source')+'</summary><pre></pre></details></aside></div>'+
 '<footer><div class="a7-status" role="status"></div>'+btn('reset',t('还原表单','Reset form'))+btn('save',t('应用到模型','Apply to model'),'a7-primary')+'</footer>'+
 '<div class="a7-confirm" role="alertdialog" hidden><strong></strong>'+btn('decline',t('取消','Cancel'))+btn('agree','OK','a7-danger')+'</div>'
 document.body.append(d)
 d.addEventListener('input',e=>{
  const el=e.target
  if(el.closest('.a7-drain')){
   if(el.matches('.a7-head'))el.dataset.manual='1'
   drainReset(el.closest('.a7-drain'))
  }
  if(el.matches('.a7-search')){listFilter=el.value;drawList();return}
  if(el.matches('input[data-field],textarea[data-field]'))setField(el)
 })
 d.addEventListener('change',e=>{
  const el=e.target
  if(el.matches('.a7-drain-mode'))drainReset(el.closest('.a7-drain'))
  if(el.matches('[data-month72]')){inspectMonth=el.value;drawMonthly();return}
  if(el.matches('select[data-field]'))setField(el)
  if(el.matches('[data-report-id]')){
   state.items=state.items.filter(x=>!same(x,el.dataset.reportId))
   if(el.checked)state.items.push(el.dataset.reportId)
   q('.a7-count').textContent=t('已选 ','Selected ')+state.items.length;preview()
  }
 })
 d.addEventListener('keydown',e=>{
  if(e.key!=='F1')e.stopPropagation()
  if(e.ctrlKey&&!e.altKey&&['s','n','o','enter'].includes(e.key.toLowerCase()))e.preventDefault()
 })
 d.oncancel=e=>{e.preventDefault();if(pending)q('[data-act=decline]').click();else discard(finish)}
 d.onclick=click
 const initialIndex=target?db.table[sec0].findIndex(x=>same(x.rows[0].a[0],target)):0
 begin(sec0,db.table[sec0].length?Math.max(0,initialIndex):-1)
 d.showModal()
 return true
 function temperatureSource(){
  const records=db.table.TEMPERATURE,at=records.findIndex(x=>isTempSource(x))
  if(item&&isTempSource(item)||!item&&at<0)return ''
  const status=at<0?t('无数据','No data'):records[at].tag
  return '<div class="a7-source72"><b>'+t('气温来源','Temperature source')+' · '+esc(status)+'</b>'+
   btn('temp-source',t('编辑气温','Edit temperature'))+'</div>'
 }
 function isTempSource(entry){return ['TIMESERIES','FILE'].includes(up(entry?.rows[0].a[0]))}
 function noTemperature(){return sec==='TEMPERATURE'&&state.type==='NONE'}
 function snowTotal(){
  const dest=q('[data-snow-total]')
  if(!dest||sec!=='SNOWPACKS')return
  const fractions=state.snow.find(r=>r.type==='REMOVAL').values.slice(1,6)
  const sum=fractions.reduce((s,v)=>s+Number(v),0),complete=fractions.every(v=>finite(v)&&+v>=0&&+v<=1)
  const pct=x=>(+((x*100).toFixed(6)))+'%'
  dest.dataset.invalid=!complete||sum>1+1e-12
  dest.textContent=!complete?t('请检查五项清运比例。','Review all five removal fractions.'):
   t('清运分配合计 ','Total allocated ')+pct(sum)+' · '+(sum>1+1e-12?t('超过 100%','Above 100%'):
    t('未分配 ','Unallocated ')+pct(Math.max(0,1-sum)))
 }
 function monthlyControls(){
  const choices=months.map((key,i)=>'<option value="'+key+'" '+(inspectMonth===key?'selected':'')+'>'+
    (i?en?key:i+' 月':t('全年默认','All months'))+(state.responses.some(x=>x.period===key)?' *':'')+'</option>').join('')
  return '<section class="a7-month72"><label>'+t('按月核对响应','Review monthly responses')+
   '<select data-month72>'+choices+'</select></label><div data-month-summary></div></section>'
 }
 function monthlyRows(){
  if(!inspectMonth)return []
  return speeds.map(speed=>{
   const exact=state.responses.find(r=>r.period===inspectMonth&&r.speed===speed)
   const row=exact||state.responses.find(r=>r.period==='ALL'&&r.speed===speed)
   return {speed,row,exact}
  })
 }
 function drawMonthly(){
  const el=q('[data-month-summary]')
  if(!el)return
  const rows=monthlyRows()
  const valid=rows.every(({row})=>!row||finite(row.args[0])&&+row.args[0]>=0)
  const sum=rows.reduce((n,{row})=>n+(row?+row.args[0]:0),0)
  el.innerHTML=rows.map(({row,speed,exact})=>{
   const name=title(speed)
   let data=row?(exact?'':'ALL · ')+'R '+esc(row.args[0]||'—'):'—'
   return '<div><b>'+esc(name)+'</b><span>'+data+'</span>'+
    (exact?btn('month-jump',t('定位','Go to'),'','data-speed="'+speed+'"'):
     inspectMonth==='ALL'?'':btn('month-add',row?t('复制默认值','Copy default'):t('添加','Add'),'','data-speed="'+speed+'"'))+'</div>'
  }).join('')+'<strong>Σ R '+(valid&&Number.isFinite(sum)?Number(sum.toPrecision(9)):'—')+'</strong>'
 }
 function monthAction(action,b){
  const {speed,row,exact}=monthlyRows().find(v=>v.speed===b.dataset.speed)
  let index=state.responses.indexOf(exact)
  if(action==='month-add'&&!exact&&inspectMonth!=='ALL'){
   const next=db.response()
   next.speed=speed;next.period=inspectMonth
   if(row)next.args=row.args.slice()
   index=state.responses.push(next)-1
   draw()
  }
  if(index>=0)q('[data-field="responses.'+index+'.args.0"]')?.focus()
 }
}
// The 5.1.010 engine also accepts three RTK triplets on one line, with
// zero to three common loss terms. Preserve the numeric tokens verbatim.
// Keep the original line (and inline comment) on the first response only.
function readHydrograph({a,line}){
 const period=up(a[1]),speed=up(a[2])
 const entry=(speed,v,line)=>({period,speed,args:[...v,...Array(6-v.length).fill('')],line})
 if(speeds.includes(speed)&&a.length<=9)return [entry(speed,a.slice(3),line)]
 if(!months.includes(period)||a.length<11||a.length>14||!a.slice(2).every(finite))throw Error('unknown RTK syntax')
 if(a.slice(2).some(v=>+v<0)||+a[2]+ +a[5]+ +a[8]>1+1e-10)throw Error('invalid legacy RTK')
 return speeds.map((s,j)=>entry(s,[...a.slice(2+3*j,5+3*j),...a.slice(11)],j?undefined:line))
}
return Object.freeze({open,create,lidGroup})
})()
