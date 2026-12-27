/* Static model checks for SWMM 5.1.010.
   Scope: the input file. Connectivity is based on declared directions, independent
   of actual flows and control states. See USEPA/Stormwater-Management-Model v5.1.10
   flowrout.c, link.c, gage.c, subcatch.c, lid.c and project.c. */
(() => {
'use strict';
const clean=x=>String(x??'').trim().replace(/^"(.*)"$/,'$1'), key=x=>clean(x).toUpperCase();
const number=x=>/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?$/.test(clean(x))&&Number.isFinite(+clean(x))?+clean(x):NaN;
const fmt=x=>Number.isFinite(x)?String(Number(x.toPrecision(7))):'—';
const text=lang=>s=>s.split('|')[lang==='en'?1:0]||s.split('|')[0];
const levelLabels={error:'错误|Error',warning:'需复核|Review',note:'提示|Note'};
const groupLabels={network:'管网连通性|Network',profile:'管渠与断面|Conduits',runoff:'汇水与设施|Runoff & LID',rain:'降雨与时序|Rain & time',map:'空间数据|Geometry',input:'输入与选项|Inputs'};
const nodeKinds=['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'],linkKinds=['CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'];
const mi=(xs)=>xs.length>6?xs.slice(0,6).join(' · ')+' … (×'+xs.length+')':xs.join(' · ');
function duration(value,mult=3600){
 const s=clean(value),m=/^(\d+):(\d{1,2})(?::(\d{1,2}(?:\.\d+)?))?$/.exec(s);
 if(!m)return number(s)*mult;
 return +m[2]<60&&+(m[3]||0)<60?3600*(+m[1])+60*(+m[2])+(+m[3]||0):NaN;
}
function dateSeconds(value){
 const m=/^(\d{1,2})[\/-](\d{1,2})[\/-](\d{4})$/.exec(clean(value));if(!m)return NaN;
 const dt=new Date(Date.UTC(+m[3],+m[1]-1,+m[2]));
 return dt.getUTCMonth()===+m[1]-1&&dt.getUTCDate()===+m[2]?dt.getTime()/1000:NaN;
}
function flood(start,adj,...others){
 const queue=Array.from(start),seen=new Set(queue);
 const lists=[adj,...others];
 for(let i=0;i<queue.length;i++){
   const k=queue[i];
   for(const table of lists)for(const next of table.get(k)||[])if(!seen.has(next)){seen.add(next);queue.push(next)}
 }
 return seen;
}
// Iterative Kosaraju avoids call-stack limits for longitudinal networks.
function components(adj,rev){
 const end=[],seen=new Set(),groups=[];
 for(const k of adj.keys()){
   if(seen.has(k))continue;
   const stack=[[k,0]];seen.add(k);
   while(stack.length){
     const v=stack.at(-1),neighbors=adj.get(v[0]);
     if(v[1]>=neighbors.length){end.push(v[0]);stack.pop();continue}
     const w=neighbors[v[1]++];
     if(!seen.has(w)){seen.add(w);stack.push([w,0])}
   }
 }
 seen.clear();
 for(let j=end.length-1;j>=0;j--){
   const k=end[j];if(seen.has(k))continue;
   const group=[k];seen.add(k);
   for(let i=0;i<group.length;i++)for(const w of rev.get(group[i]))if(!seen.has(w)){seen.add(w);group.push(w)}
   if(group.length>1||adj.get(k).includes(k))groups.push(group);
 }
 return groups;
}
function cyclePath(group,adj){
 const members=new Set(group),seed=group[0];
 if(group.length===1)return [seed,seed];
 const next=adj.get(seed).find(k=>k!==seed&&members.has(k));
 const queue=[next],prev=new Map([[next,null]]);
 for(let i=0;i<queue.length&&!prev.has(seed);i++)for(const v of adj.get(queue[i])){
   if(members.has(v)&&!prev.has(v)){queue.push(v);prev.set(v,queue[i])}
 }
 const path=[seed];while(path.at(-1)!==next)path.push(prev.get(path.at(-1)));
 path.push(seed);return path.reverse();
}
function inspect(model,lang='zh',settings={}){
 const t=text(lang),issues=[],cache=new Map(),stats={nodes:0,links:0,subcatchments:0,gages:0,outfalls:0,components:0,loops:0,reachable:0,isolated:0,checkedLengths:0,checkedAreas:0,conduits:0,external:0};
 const percent=(v,d=20)=>Number.isFinite(number(v))?Math.min(500,Math.max(0,+v)):d;
 const lengthPct=percent(settings.lengthPct),areaPct=percent(settings.areaPct),geometry=settings.geometry!==false;
 function read(section){
   if(!cache.has(section))cache.set(section,model.rows(section).map((r,index)=>({section,index,r,id:clean(r[0]),k:key(r[0])})));
   return cache.get(section);
 }
 const ghost=(section,id='')=>({section,index:-1,id,r:[]});
 function emit(level,group,code,x,label,evidence,advice,fix){
   issues.push({level,group,code,section:x.section,index:x.index,id:x.id,title:t(label),evidence:String(evidence),advice:t(advice),...(fix?{fix}:{})});
 }
 const err=(...a)=>emit('error',...a),warn=(...a)=>emit('warning',...a),note=(...a)=>emit('note',...a);
 const duplicates=new Set();
 const collect=(ss,kind='error')=>{
   const m=new Map();
   for(const s of ss)for(const x of read(s)){
     if(!x.k){err('input','EMPTY_ID',x,'缺少编号|Missing ID',x.r.join(' '),'填写唯一编号。|Enter a unique ID.');continue}
     if(!m.has(x.k))m.set(x.k,x);
     else if(kind){
       const prev=m.get(x.k);duplicates.add(prev.section+'/'+x.k);duplicates.add(s+'/'+x.k);
       emit(kind,'input','DUPLICATE_ID',x,'编号重复|Duplicate ID','['+prev.section+'] #'+(prev.index+1)+'  ↔  ['+s+'] #'+(x.index+1),'核对这两行，分别设置唯一编号并更新引用。|Review both rows. Assign distinct IDs and update their references.');
     }
   }
   return m;
 };
 const nodes=collect(nodeKinds),links=collect(linkKinds),subs=collect(['SUBCATCHMENTS']),gages=collect(['RAINGAGES']),
 xs=collect(['XSECTIONS'],'warning'),curves=collect(['CURVES'],false),series=collect(['TIMESERIES'],false),opts=collect(['OPTIONS'],'warning');
 const val=(k,d='')=>key(opts.get(k)?.r[1])||d;
 const flow=val('FLOW_UNITS','CFS'),si=['CMS','LPS','MLD'].includes(flow),validUnits=si||['CFS','GPM','MGD'].includes(flow);
 const distUnit=validUnits?(si?'m':'ft'):'',areaUnit=validUnits?(si?'ha':'acre'):'';
 const mapUnits=read('MAP').filter(x=>x.k==='UNITS'),mapRow=mapUnits.at(-1),units=key(mapRow?.r[1]);
 const factor=({METERS:1,FEET:0.3048})[units],scale=validUnits&&factor&&mapUnits.length===1&&!duplicates.has('OPTIONS/FLOW_UNITS')?factor/(si?1:0.3048):null;
 const route=val('FLOW_ROUTING','KINWAVE'),dyn=['DYNWAVE','DW'].includes(route),tree=['STEADY','KINWAVE','XKINWAVE','KW','EKW'].includes(route);
 const enabled=val('IGNORE_ROUTING')!=='YES'&&route!=='NONE',offset=val('LINK_OFFSETS','DEPTH'),outletSet=new Set(read('OUTFALLS').map(x=>x.k));
 const treeActive=enabled&&tree,dynActive=enabled&&dyn;
 const optionTarget=k=>opts.get(k)||ghost('OPTIONS',k);
 Object.assign(stats,{nodes:nodes.size,links:links.size,subcatchments:subs.size,gages:gages.size,outfalls:outletSet.size,conduits:read('CONDUITS').length,flow,units,route,enabled,offset,lengthPct,areaPct,geometry,scale});
 if(!nodes.size&&!subs.size&&!links.size)note('input','EMPTY_MODEL',ghost('SUBCATCHMENTS'),'还没有可分析的对象|No model objects yet','0 '+t('节点 · 0 管线 · 0 汇水区|nodes · 0 links · 0 subcatchments'),'添加汇水区、雨量计或排水管网后再检查。|Add catchments and rainfall or a drainage network, then check again.');
 if(!opts.has('FLOW_UNITS'))note('input','DEFAULT_UNITS',optionTarget('FLOW_UNITS'),'未显式设置流量单位|No explicit flow units','FLOW_UNITS → CFS · ft · acre','5.1.010 默认采用美制。核实单位后再录入尺寸。|The 5.1.010 default is US customary. Confirm units before entering dimensions.');
 if(!validUnits)err('input','FLOW_UNITS',optionTarget('FLOW_UNITS'),'流量单位无法识别|Unknown flow units',flow,'选择 CMS、LPS、MLD、CFS、GPM 或 MGD，并核实已有数据。|Use CMS, LPS, MLD, CFS, GPM or MGD and verify existing values.');
 if(!['DEPTH','ELEVATION'].includes(offset))err('input','OFFSET_MODE',optionTarget('LINK_OFFSETS'),'偏移量定义不明|Unknown link offset mode',offset,'选择 DEPTH 或 ELEVATION，并核对所有管端数据。|Select DEPTH or ELEVATION and verify every link end.');
 if(!dyn&&!tree&&route!=='NONE')warn('input','ROUTING_MODE',optionTarget('FLOW_ROUTING'),'需核对演算方法|Verify routing method',route,'核对 5.1.010 支持的演算方法。已跳过与方法有关的约束。|Check 5.1.010 routing support. Method-specific constraints were skipped.');
 if(!enabled&&links.size)note('input','ROUTING_OFF',opts.get('IGNORE_ROUTING')||optionTarget('FLOW_ROUTING'),'水力演算已关闭|Routing disabled','FLOW_ROUTING = '+route+' · IGNORE_ROUTING = '+val('IGNORE_ROUTING','NO'),'核实是否只需产汇流结果。下列连通性结论按输入拓扑计算。|Confirm that runoff-only output is intended. Connectivity is based on the input graph.');
 if(val('IGNORE_RAINFALL')==='YES'&&subs.size)note('rain','RAIN_OFF',optionTarget('IGNORE_RAINFALL'),'降雨已忽略|Rainfall ignored','IGNORE_RAINFALL = YES','如要计算降雨径流，请复核模拟选项。|Review simulation options if rainfall runoff is needed.');
 const start=dateSeconds(val('START_DATE'))+duration(val('START_TIME','0')),end=dateSeconds(val('END_DATE'))+duration(val('END_TIME','0'));
 const wet=duration(val('WET_STEP')),report=duration(val('REPORT_STEP'));
 if(end<=start)err('input','DATE_RANGE',optionTarget('END_DATE'),'模拟结束不晚于开始|End is not after start',[val('START_DATE'),val('START_TIME'),'→',val('END_DATE'),val('END_TIME')].join(' '),'核实日期顺序和时刻，日期使用 MM/DD/YYYY。|Check dates and times using MM/DD/YYYY.');
 for(const k of ['WET_STEP','DRY_STEP','REPORT_STEP','ROUTING_STEP']){
   if(opts.has(k)&&!(duration(val(k),k==='ROUTING_STEP'?1:3600)>0))err('input','STEP',optionTarget(k),'步长无效|Invalid step',k+' = '+val(k),'输入正的步长，例如 00:01:00。|Use a positive interval such as 00:01:00.');
 }
 if(report>end-start&&end>start)warn('input','REPORT_SPAN',optionTarget('REPORT_STEP'),'报告间隔超过模拟时长|Report interval exceeds run',report+' s > '+fmt(end-start)+' s','减小输出步长，确保生成所需的报告时刻。|Use a shorter report step to capture the required output times.');
 for(const k of ['RULE_STEP','SURCHARGE_METHOD'])if(opts.has(k))err('input','NEWER_OPTION',optionTarget(k),'当前版本不支持此选项|Option unsupported by this build',k+' · 5.1.010','核对项目创建版本，并在副本中调整设置。|Check the authoring version and adjust a working copy.');
 const required={JUNCTIONS:2,OUTFALLS:3,DIVIDERS:4,STORAGE:6,CONDUITS:7,PUMPS:3,WEIRS:6,ORIFICES:6,OUTLETS:6,RAINGAGES:6,SUBCATCHMENTS:8,SUBAREAS:7,INFILTRATION:['GREEN_AMPT','MODIFIED_GREEN_AMPT','CURVE_NUMBER'].includes(val('INFILTRATION'))?4:5,TIMESERIES:3,LID_USAGE:8,XSECTIONS:6};
 for(const [s,count] of Object.entries(required))for(const x of read(s))if(x.r.length<count)err('input','SHORT_ROW',x,'字段数量不足|Missing fields',x.r.length+' / '+count+' · '+x.r.join(' '),'对照区段格式补齐所选类型所需的字段。|Complete all required fields for this record type.');
 // Map coordinates are optional. Never infer metres from the flow unit alone.
 const coords=new Map(),vertices=new Map(),polys=new Map(),bad=new Set(),seenSymbols=new Set();
 for(const [sec,table] of [['COORDINATES',nodes],['VERTICES',links],['POLYGONS',subs],['SYMBOLS',gages]]){
   for(const x of read(sec)){
     const k=x.k,a=number(x.r[1]),b=number(x.r[2]);
     if(!table.has(k)){warn('map','ORPHAN_COORD',x,'坐标缺少对应对象|Unmatched geometry','['+sec+'] '+x.id,'核对几何记录中的编号与对象名称。保留原始坐标以便追溯。|Match geometry IDs to their objects. Keep the source coordinates for review.');continue}
     if(!Number.isFinite(a)||!Number.isFinite(b)){
       warn('map','INVALID_XY',x,'坐标数值无效|Invalid coordinates',x.r.slice(1,3).join(' · '),'检查 X、Y 数值和坐标参考系。|Check X, Y and the coordinate reference system.');bad.add(sec+'/'+k);continue;
     }
     if(sec==='COORDINATES'||sec==='SYMBOLS'){
       const bag=sec==='COORDINATES'?coords:seenSymbols;
       if(bag.has(k)){
         warn('map','DUPLICATE_XY',x,'同一对象有多条坐标|Multiple coordinates for one object',x.r.join(' '),'核实坐标来源。存在重复定义时跳过关联长度计算。|Verify source coordinates. Affected lengths are not evaluated.');
         bad.add(sec+'/'+k);
       }
       if(sec==='COORDINATES')coords.set(k,[a,b]);else seenSymbols.add(k);
     }else{
       const table=sec==='VERTICES'?vertices:polys;
       if(!table.has(k))table.set(k,[]);table.get(k).push([a,b]);
     }
   }
 }
 if(geometry&&(!scale)&&(coords.size||polys.size))note('map','GEOMETRY_UNSCALED',mapRow||ghost('MAP','UNITS'),'已跳过平面量算|Plan comparisons skipped','MAP UNITS = '+(mapUnits.map(x=>x.r[1]).join(' / ')||'—')+' · '+flow,'仅对单位无重复、明确标注 METERS 或 FEET 且模型单位可识别的平面图进行比较。经纬度须先投影。|Only unique METERS or FEET map declarations with known model units are compared. Project geographic coordinates first.');
 const okPoint=k=>coords.has(k)&&!bad.has('COORDINATES/'+k);
 if(coords.size)for(const [k,x] of nodes)if(!coords.has(k)&&!bad.has('COORDINATES/'+k))note('map','NO_COORDINATE',x,'节点无平面坐标|Node has no coordinates','[COORDINATES] · '+x.id,'补充节点位置以便地图定位和长度检查。|Add a location for map display and length checks.');
 const incoming=new Map(),outgoing=new Map(),subReceivers=new Set(),adj=new Map(),rev=new Map();
 for(const k of nodes.keys()){adj.set(k,[]);rev.set(k,[]);incoming.set(k,[]);outgoing.set(k,[])}
 for(const x of read('SUBCATCHMENTS'))if(nodes.has(key(x.r[2])))subReceivers.add(key(x.r[2]));
 for(const sec of ['DWF','INFLOWS','RDII','TREATMENT'])for(const x of read(sec)){
   if(!nodes.has(x.k))err('input','NODE_REF',x,'节点引用不存在|Unknown node reference',x.id,'指定现有节点的编号。|Specify the ID of an existing node.');
   else if(sec!=='TREATMENT')subReceivers.add(x.k);
 }
 for(const x of read('GROUNDWATER'))subReceivers.add(key(x.r[2]));
 const trans=new Set(read('TRANSECTS').filter(v=>v.k==='X1').map(v=>key(v.r[1])));
 for(const [k,x] of xs)if(!links.has(k))err('profile','ORPHAN_XSECTION',x,'断面缺少对应管线|Cross section without a link',x.id,'核对断面所属管线编号。|Match the section to its link ID.');
 for(const [k,x] of links){
   const {r,section}=x,a=key(r[1]),b=key(r[2]),u=nodes.get(a),v=nodes.get(b),cross=xs.get(k),shape=key(cross?.r[1]);
   if(!u||!v)err('network','LINK_ENDPOINT',x,'引用了不存在的节点|Missing link endpoint',[!u?r[1]||'—':'',!v?r[2]||'—':''].filter(Boolean).join(' · '),'核对起点和终点编号。该管线未加入连通图。|Check both endpoint IDs. This link was excluded from connectivity.');
   else{
     adj.get(a).push(b);rev.get(b).push(a);incoming.get(b).push(x.id);outgoing.get(a).push(x.id);
     if(a===b)warn('network','SELF_LINK',x,'管线起终点相同|Link returns to its start',u.id+' → '+v.id,'核实是否误选了同一节点。|Check whether the same node was selected twice.');
     if(treeActive&&['ORIFICES','WEIRS','OUTLETS'].includes(section)&&u.section!=='STORAGE')err('network','REGULATOR_SOURCE',x,'调节设施上游不是调蓄池|Regulator does not start at storage',route+' · '+u.id+' ['+u.section+']','核对调节设施的上游节点或演算方法。|Review the upstream node and routing method.');
   }
   if(['CONDUITS','WEIRS','ORIFICES'].includes(section)&&!cross)err('profile','NO_XSECTION',x,'缺少断面|Missing cross section','[XSECTIONS] · '+x.id,'按实测形状和尺寸补充同编号断面。|Add a matching section using surveyed geometry.');
   if(cross){
     const xr=cross.r,y=number(xr[2]),width=number(xr[3]);
     if(['CIRCULAR','FILLED_CIRCULAR','FORCE_MAIN'].includes(shape)&&!(y>0))err('profile','DIAMETER',cross,'管径缺失或非正|Missing or nonpositive diameter',shape+' · D = '+(xr[2]||'—')+' '+distUnit,'查阅管线资料，输入正的实际直径。|Enter the verified positive pipe diameter.');
     if(['RECT_OPEN','RECT_CLOSED','TRIANGULAR','TRAPEZOIDAL','CUSTOM','EGG','HORSESHOE'].includes(shape)&&!(y>0))err('profile','SECTION_DEPTH',cross,'断面高度无效|Invalid section depth',shape+' · '+(xr[2]||'—'),'按断面资料填写正的高度。|Enter a positive section height.');
     if(['RECT_OPEN','RECT_CLOSED','TRIANGULAR'].includes(shape)&&!(width>0))err('profile','SECTION_WIDTH',cross,'断面宽度无效|Invalid section width',shape+' · '+(xr[3]||'—'),'核实断面宽度。|Check section width.');
     if(shape==='IRREGULAR'&&!trans.has(key(xr[2])))err('profile','MISSING_TRANSECT',cross,'找不到自然河道断面|Missing transect',xr[2]||'—','核对 TRANSECTS 中 X1 行的名称。|Check the X1 record in TRANSECTS.');
     if(shape==='CUSTOM'&&!curves.has(key(xr[3])))err('profile','MISSING_SHAPE_CURVE',cross,'找不到形状曲线|Missing shape curve',xr[3]||'—','在 CURVES 中定义形状曲线。|Define a shape curve under CURVES.');
     if(section==='CONDUITS'&&xr.length>6&&!(number(xr[6])>0))err('profile','BARRELS',cross,'并联管数无效|Invalid barrel count',xr[6],'核实并联管数并填写正整数。|Check the barrel count and enter a positive integer.');
   }
   if(section!=='CONDUITS')continue;
   const length=number(r[3]),rough=number(r[4]);
   if(!(rough>0))err('profile','ROUGHNESS',x,'糙率缺失或非正|Missing or nonpositive roughness','n = '+(r[4]||'—'),'按材质与敷设条件核实曼宁糙率。|Verify Manning roughness for the actual material and condition.');
   let drop=NaN;
   if(u&&v&&r.length>=7&&['DEPTH','ELEVATION'].includes(offset)){
     const z=[number(u.r[1]),number(v.r[1])],raw=r.slice(5,7);
     const heights=raw.map((s,j)=>offset==='ELEVATION'?(s==='*'?z[j]:number(s)):number(s)+z[j]);
     if(!heights.every(Number.isFinite))err('profile','OFFSET',x,'管端偏移量无效|Invalid offsets',offset+' · '+raw.join(' / '),'检查偏移量与节点高程。星号仅用于高程模式。|Check offsets and node inverts. Asterisks apply only to elevation mode.');
     else if(z.every(Number.isFinite)){
       if(heights.some((h,i)=>h<z[i]))warn('profile','OFFSET_LOW',x,'管底低于节点底部|Link below node invert',offset+' · '+raw.join(' / '),'核对偏移定义。坡向检查将低于节点底的值按节点底高程计算。|Check offset mode. Ends below the node invert are clamped for the slope check.');
       const ends=heights.map((h,i)=>Math.max(h,z[i]));drop=ends[0]-ends[1];
       const detail=u.id+' '+fmt(ends[0])+' → '+v.id+' '+fmt(ends[1])+' '+distUnit+' · Δz = '+fmt(drop)+' · '+offset;
       if(shape!=='DUMMY'&&drop< -1e-9)emit(treeActive&&cross?'error':'warning','profile','ADVERSE_SLOPE',x,'输入方向为反坡|Adverse input slope',detail,
         treeActive?'当前演算方法要求非虚拟管渠无反坡。核对管底、偏移及方向。|The selected method disallows adverse non-dummy conduits. Check elevations, offsets and direction.':'复核管底、偏移与方向。动力波允许反向流动，不宜仅据此翻转管线。|Check elevations, offsets and direction. Dynamic wave permits reverse flow, so this alone does not justify reversing a link.');
       if(shape!=='DUMMY'&&Math.abs(drop)<=1e-9)note('profile','LEVEL_CONDUIT',x,'管端等高|Level conduit',detail,'确认平坡是否符合设计。引擎可能应用最小高差。|Check the design grade. The solver may apply its minimum elevation drop.');
       if(length>0&&Math.abs(drop)>length)warn('profile','DROP_LENGTH',x,'高差大于管长|Drop exceeds length',fmt(Math.abs(drop))+' > '+fmt(length)+' '+distUnit,'检查量纲、节点高程与实测管长。|Check units, node elevations and surveyed length.');
     }
   }
   let plan=NaN;
   if(geometry&&scale&&okPoint(a)&&okPoint(b)&&!bad.has('VERTICES/'+k)){
     const path=[coords.get(a),...(vertices.get(k)||[]),coords.get(b)];
     plan=0;
     for(let j=1;j<path.length;j++)plan+=Math.hypot(path[j][0]-path[j-1][0],path[j][1]-path[j-1][1])*scale;
     if(plan===0)warn('map','ZERO_PLAN',x,'平面线长为零|Zero mapped length',u.id+' → '+v.id,'核实端点或折点是否重合。|Check for coincident endpoints and vertices.');
   }
   const reliable=!!u&&!!v&&!!cross&&!!shape&&['CONDUITS/'+k,'XSECTIONS/'+k,u?.section+'/'+a,v?.section+'/'+b,'OPTIONS/LINK_OFFSETS'].every(x=>!duplicates.has(x));
   const fix=reliable&&Number.isFinite(plan)&&plan>0&&Math.abs(drop)<=plan&&a!==b&&r.length>=7&&r[3]&&shape!=='DUMMY'&&shape!=='IRREGULAR'&&fmt(plan)!==r[3]?{column:3,before:r[3],after:fmt(plan),unit:distUnit}:null;
   if(!(length>0))err('profile','LENGTH',x,'管长缺失或非正|Missing or nonpositive length','L = '+(r[3]||'—')+' '+distUnit+(plan>0?' · '+t('平面|Plan')+' '+fmt(plan)+' '+distUnit:''),'应优先采用实测长度。确认图面比例与折点后才可考虑平面估算。|Prefer surveyed lengths. Use a plan estimate only after validating scale and bends.',fix);
   else if(plan>0&&Number.isFinite(plan)){
     stats.checkedLengths++;
     const diff=(length-plan)/plan*100;
     if(Math.abs(diff)>lengthPct+1e-9)warn('map','LENGTH_DIFF',x,'管长与平面线长差异较大|Length differs from plan',t('管长 |Length ')+fmt(length)+' '+distUnit+' · '+t('平面 |Plan ')+fmt(plan)+' '+distUnit+' · '+(diff>0?'+':'')+fmt(diff)+'%',
       '比较采用折点连线长度。核实示意图比例、竖向落差和弯管，优先保留实测数据。|The plan follows all vertices. Check scale, elevation changes and bends. Prefer surveyed values.',fix);
   }
 }


 // Reachability and cycles use only resolved endpoints. Separate the physical
 // component from the input orientation, especially for dynamic-wave projects.
 const reaches=flood(outletSet,rev),touches=flood(outletSet,adj,rev),visited=new Set();
 stats.reachable=reaches.size;
 for(const k of nodes.keys())if(!visited.has(k)){
   stats.components++;const component=flood([k],adj,rev);for(const member of component)visited.add(member);
 }
 if(nodes.size&&!outletSet.size){
   emit(dynActive&&links.size?'error':'warning','network','NO_OUTFALL',ghost('OUTFALLS'),'未定义排放口|No outfall defined',route+' · '+nodes.size+' '+t('个节点|nodes'),
      dynActive&&links.size?'动力波管网需要有效排放口。核对边界条件与出口节点。|A dynamic-wave network needs a valid outfall. Review terminal nodes and boundaries.':'核对终端是否采用隐式出流，或需单独定义排放边界。|Check whether implicit terminal discharge is intended or a boundary is missing.');
 }
 for(const [k,x] of nodes){
   const {section,r}=x,ins=incoming.get(k),outs=outgoing.get(k),degree=ins.length+outs.length;
   if(!Number.isFinite(number(r[1])))err('network','INVERT',x,'节点底高程无效|Invalid invert',r[1]||'—','用与项目一致的基准和长度单位填写高程。|Use the project datum and length units for elevation.');
   if(!degree){
     if(!subReceivers.has(k))stats.isolated++;
     if(!subReceivers.has(k))warn('network','ISOLATED_NODE',x,'没有连接的管线或已识别入流|Isolated node','0 '+t('进线 · 0 出线|incoming · 0 outgoing'),'核对管线端点、外部入流或独立汇水区用途。|Check link endpoints, external inflows and any intended standalone catchment.');
     else if(section!=='OUTFALLS')note('network','RECEIVER_ONLY',x,'接收入流但未连接管线|Inflow receiver without links',x.id,'核实此节点是否作为终端接收点。|Confirm that this is an intentional terminal receiver.');
   }else if(section!=='OUTFALLS'&&!reaches.has(k)&&outletSet.size){
     if(!touches.has(k))warn('network','DETACHED',x,'所在管网与排放口不连通|Component has no outfall',t('相邻管线 |Adjacent links ')+mi(ins.concat(outs)),'即使忽略管线方向也无通路。核对遗漏连接、边界或独立系统。|Even ignoring direction, there is no path. Check missing connections, boundaries or independent systems.');
     else emit(treeActive?'warning':'note','network','DIRECTION',x,'沿输入方向无法到达排放口|No directed route to outfall',t('出线 |Outgoing ')+(mi(outs)||'0')+' · '+route,'核实方向和终端边界。动力波可反向流动，输入方向本身不能证明实际流向。|Review link directions and terminal boundaries. Dynamic wave allows reverse flow, so input directions alone do not determine actual flow.');
   }
   const maxOut=section==='DIVIDERS'?2:section==='STORAGE'?Infinity:section==='OUTFALLS'?0:1;
   if(treeActive&&outs.length>maxOut)err('network','OUTLET_COUNT',x,'出线数量超出演算限制|Too many outgoing links',route+' · '+outs.length+' > '+maxOut+' · '+mi(outs),'核实节点类型与分流方式，或评估动力波演算。|Check node type and flow splitting or evaluate dynamic-wave routing.');
   if(section==='OUTFALLS'){
     if(dynActive&&degree>1)err('network','OUTFALL_DEGREE',x,'动力波排放口连接多条管线|Multiple links at a dynamic-wave outfall',mi(ins.concat(outs)),'核对是否应在排放口前设置汇合节点。|Review whether a junction is needed before the boundary.');
     const mode=key(r[2]),gate=['FREE','NORMAL'].includes(mode)?3:4;
     if(!['FREE','NORMAL','FIXED','TIDAL','TIMESERIES'].includes(mode))warn('network','OUTFALL_TYPE',x,'排放边界类型需复核|Review outfall type',mode||'—','核对 FREE、NORMAL、FIXED、TIDAL 或 TIMESERIES。|Check FREE, NORMAL, FIXED, TIDAL or TIMESERIES.');
     if(mode==='TIDAL'&&!curves.has(key(r[3]))||mode==='TIMESERIES'&&!series.has(key(r[3]))||mode==='FIXED'&&!Number.isFinite(number(r[3])))err('network','OUTFALL_STAGE',x,'排放边界值或引用无效|Invalid stage value or reference',mode+' · '+(r[3]||'—'),'核对固定水位、潮汐曲线或边界时间序列。|Check the fixed stage, tidal curve or stage time series.');
     if(r[gate+1]&&r[gate+1]!=='*'&&!subs.has(key(r[gate+1])))err('network','OUTFALL_ROUTE',x,'排放口回流汇水区不存在|Unknown outfall return catchment',r[gate+1],'核对排放去向的汇水区编号。|Verify the return catchment ID.');
   }
 }
 for(const group of components(adj,rev)){
   stats.loops++;
   const path=cyclePath(group,adj),ids=path.map(k=>nodes.get(k).id);
   const label=ids.length<=12?ids.join(' → '):ids.slice(0,6).join(' → ')+' → … → '+ids.slice(-3).join(' → ')+' ('+(ids.length-1)+')';
   emit(treeActive?'error':'note','network','DIRECTED_LOOP',nodes.get(path[0]),'存在有向环路|Directed cycle',label,treeActive?
    '当前演算方法要求有向无环管网，检查起终点或评估动力波。|This routing method requires an acyclic network. Check link ends or consider dynamic-wave routing.':
    '每个强连通分组展示一条环路。核对环路是否符合原设计，动力波可以处理环网。|One example per strongly connected group. Verify the intended loop. Dynamic wave supports looped networks.');
 }
 const linksToSub=new Map(),subBack=new Map(),roots=new Set(),closed=new Set(),self=new Set();
 for(const k of subs.keys()){linksToSub.set(k,[]);subBack.set(k,[])}
 const areas=collect(['SUBAREAS'],'warning'),infil=collect(['INFILTRATION'],'warning');
 for(const [k,x] of subs){
   const r=x.r,o=key(r[2]),g=key(r[1]),a=number(r[3]),p=number(r[4]),w=number(r[5]),sl=number(r[6]);
   if(!gages.has(g))err('rain','GAGE_REF',x,'找不到汇水区雨量计|Rain gage not found',r[1]||'—','核对雨量计编号及其数据来源。|Check the rain gage ID and its data source.');
   if(nodes.has(o)&&subs.has(o)){
     err('runoff','AMBIGUOUS_OUTLET',x,'出口同时指向节点和汇水区|Ambiguous catchment outlet',r[2],'为节点和汇水区分配不同编号并更新引用。|Use distinct node and catchment IDs and update references.');closed.add(k);
   }else if(nodes.has(o)){
     roots.add(k);
     if(outletSet.size&&!touches.has(o)&&enabled)warn('runoff','SUB_DETACHED',x,'汇水出口与排放口不连通|Catchment drains to a detached node',x.id+' → '+r[2],'核实接收节点所在管网是否具备独立排放条件。|Check whether the receiving network has an independent outlet.');
   }else if(o===k){
     self.add(k);
     note('runoff','SELF_DRAIN',x,'汇水区自排|Self-draining catchment',x.id+' → '+x.id,'自排可用于独立径流分析。如需进入管网，请指定接收节点。|Self-drainage is possible for runoff-only studies. Assign a receiving node for network routing.');
   }else if(subs.has(o)){linksToSub.get(k).push(o);subBack.get(o).push(k)}
   else{
     closed.add(k);err('runoff','SUB_OUTLET',x,'汇水区缺少有效出口|Catchment has no valid outlet',r[2]||'—','指定已定义的节点或另一个汇水区。|Assign an existing node or catchment.');
   }
   if(!(a>=0&&p>=0&&p<=100&&w>=0&&sl>=0))err('runoff','SUB_GEOMETRY',x,'汇水参数越界或缺失|Invalid catchment parameters',r.slice(3,7).join(' · '),'面积、宽度、坡度应非负，不透水率为 0 至 100%。|Use nonnegative area, width and slope with 0–100% imperviousness.');
   else if(!a||!w||!sl)note('runoff','ZERO_SUB_GEOMETRY',x,'面积、宽度或坡度为零|Zero area, width or slope',fmt(a)+' '+areaUnit+' · '+fmt(w)+' '+distUnit+' · '+fmt(sl)+'%','核对是否为特殊工况或完全由设施覆盖的汇水区。|Review special catchments and full LID coverage.');
   if(a>0&&val('IGNORE_RAINFALL')!=='YES'&&(!areas.has(k)||(!infil.has(k)&&p<100)))warn('runoff','SUB_DATA',x,'缺少地表或入渗记录|Missing surface or infiltration record',[!areas.has(k)?'[SUBAREAS]':'',!infil.has(k)&&p<100?'[INFILTRATION]':''].filter(Boolean).join(' · '),'检查透水面、设施覆盖和当前入渗方法，按需要补录。|Check pervious area, LID coverage and infiltration method. Add applicable records.');
   if(polys.has(k)&&!bad.has('POLYGONS/'+k)){
     const pts=polys.get(k),[bx,by]=pts[0];
     let twice=0;
     for(let j=0;j<pts.length;j++){
       const [x1,y1]=pts[j],[x2,y2]=pts[(j+1)%pts.length];twice+=(x1-bx)*(y2-by)-(x2-bx)*(y1-by);
     }
     if(!twice||pts.length<3)warn('map','POLYGON',x,'边界无法形成有效平面面积|No measurable polygon area',pts.length+' '+t('个点|vertices'),'核实点序、重复点和边界交叉。|Check vertex order, duplicates and self-intersections.');
     else if(geometry&&scale&&a>0){
       const plan=Math.abs(twice)*scale**2/2/(si?10000:43560),diff=(a-plan)/plan*100;
       stats.checkedAreas++;
       if(Math.abs(diff)>areaPct+1e-9)warn('map','AREA_DIFF',x,'汇水面积与图面有差异|Area differs from plan',t('模型 |Model ')+fmt(a)+' '+areaUnit+' · '+t('图面 |Plan ')+fmt(plan)+' '+areaUnit+' · '+(diff>0?'+':'')+fmt(diff)+'%',
         '图面面积按顶点顺序计算。核对图面投影、孔洞与划分边界，保留经核实的有效面积。|Area uses ordered vertices. Review projection, holes and boundaries. Retain the verified effective area.');
     }
   }
 }
 for(const group of components(linksToSub,subBack)){
   const path=cyclePath(group,linksToSub).map(k=>subs.get(k).id);for(const k of group)closed.add(k);
   warn('runoff','SUB_LOOP',subs.get(group[0]),'汇水区循环转流|Catchment routing cycle',path.length>12?mi(path):path.join(' → '),'此链路未连到节点。复核转流方向和实际排水出口。|This chain has no receiving node. Check runoff routing and intended drainage.');
 }
 const toNode=flood(roots,subBack),toSelf=flood(self,subBack);stats.subsToNodes=toNode.size;
 for(const [k,x] of subs)if(!toNode.has(k)&&!closed.has(k)&&!self.has(k)){
   emit(toSelf.has(k)?'note':'warning','runoff','SUB_UNREACHED',x,'转流链未接入节点|Routing chain has no receiving node',x.id+' → '+x.r[2],'沿下游汇水区检查自排、缺失出口或循环转流。|Check downstream catchments for self-drainage, missing outlets or loops.');
 }
 for(const s of ['SUBAREAS','INFILTRATION','LID_USAGE','GROUNDWATER','GWF','COVERAGES','LOADINGS'])for(const x of read(s))if(!subs.has(x.k))err('runoff','SUB_REF',x,'汇水区引用不存在|Unknown catchment',x.id,'核对首列汇水区编号。|Check the first-column catchment ID.');
 const uses=new Map(),controls=collect(['LID_CONTROLS'],false);
 for(const x of read('LID_USAGE')){
   const r=x.r,c=number(r[2]),a=number(r[3]),from=number(r[6]);
   if(!controls.has(key(r[1])))err('runoff','LID_REF',x,'设施名称不存在|Unknown LID control',r[1]||'—','核对 LID_CONTROLS 中的设施名称。|Check the name in LID_CONTROLS.');
   if(!uses.has(x.k))uses.set(x.k,{a:0,from:0});
   const u=uses.get(x.k);
   if(c>0&&a>=0&&from>=0){u.a+=c*a;u.from+=from}
 }
 for(const [k,u] of uses){
   const x=subs.get(k);if(!x)continue;
   const total=number(x.r[3])*(si?10000:43560);
   if(validUnits&&u.a>total*1.001)err('runoff','LID_AREA',x,'设施占地超过汇水面积|LID footprint exceeds catchment',fmt(u.a)+' > '+fmt(total)+' '+distUnit+'²','核对设施数量和单体面积。设施使用平方单位，汇水区使用 ha 或 acre。|Review unit counts and areas. LID uses square length units, catchments use ha or acres.');
   if(u.from>100.1)err('runoff','LID_SHARE',x,'设施分配比例合计过高|Excess total LID diversion',fmt(u.from)+'%','检查各设施分配的不透水面来流比例。|Review impervious runoff fractions assigned to the controls.');
 }
 // Only inline rainfall is inspected. No attempt to read files or execute models.
 const rainSeries=new Map();
 for(const [k,x] of gages){
   const r=x.r,method=key(r[1]),interval=duration(r[2]),kind=key(r[4]),sid=key(r[5]);
   if(!['VOLUME','CUMULATIVE','INTENSITY'].includes(method))err('rain','GAGE_METHOD',x,'降雨格式无效|Invalid rain format',r[1]||'—','选择 INTENSITY、VOLUME 或 CUMULATIVE。|Choose INTENSITY, VOLUME or CUMULATIVE.');
   if(!(interval>0))err('rain','GAGE_INTERVAL',x,'雨量计间隔无效|Invalid recording interval',r[2]||'—','填写正的时段，如 0:10。|Specify a positive interval such as 0:10.');
   if(kind==='TIMESERIES'){
     if(!series.has(sid)){err('rain','TS_REF',x,'雨量计缺少对应序列|Missing rain time series',r[5]||'—','在时间序列中建立并核实降雨记录。|Create or verify the rainfall series.');continue}
     if(!rainSeries.has(sid))rainSeries.set(sid,[]);
     const supports=rainSeries.get(sid);
     if(supports.length&&key(supports[0].r[1])!==method)err('rain','GAGE_CONFLICT',x,'共用序列的降雨格式不一致|Incompatible formats on a shared series',sid+' · '+supports[0].r[1]+' / '+method,'核实数据含义，必要时拆分序列。|Check the meaning of the values and separate series if needed.');
     supports.push(x);
     if(interval>0&&wet>interval)note('rain','WET_STEP',x,'湿天步长超过雨量记录间隔|Wet step exceeds rain interval',fmt(wet)+' s > '+fmt(interval)+' s','引擎可能缩短湿天步长。核实降雨和计算时间分辨率。|The solver may shorten the wet step. Check the time resolution.');
   }else if(kind==='FILE'){
     if(r.length<8||!['IN','MM'].includes(key(r[7])))err('rain','RAIN_FILE',x,'外部降雨文件参数不完整|Incomplete external rainfall record',r.slice(6,8).join(' · ')||'—','核对站号与雨量单位 IN 或 MM。|Verify station ID and depth units IN or MM.');
     stats.external++;
   }else err('rain','RAIN_SOURCE',x,'雨量数据源类型无效|Unknown rain source',kind||'—','选择 FILE 或 TIMESERIES。|Choose FILE or TIMESERIES.');
 }
 const times=new Map();
 for(const x of read('TIMESERIES')){
   if(!rainSeries.has(x.k))continue;
   if(!times.has(x.k))times.set(x.k,{last:null,base:null,minimum:Infinity,max:null,negative:false,unordered:false,mixed:false});
   const v=times.get(x.k);
   if(key(x.r[1])==='FILE'){stats.external++;v.external=true;continue}
   let i=1;
   while(i<x.r.length){
     if(/^\d{1,2}[\/-]\d{1,2}[\/-]\d{4}$/.test(x.r[i])){if(v.last!==null&&v.base==null)v.mixed=true;v.base=dateSeconds(x.r[i++])}
     const d=duration(x.r[i++]),rain=number(x.r[i++]);
     if(!(Number.isFinite(d)&&Number.isFinite(rain))||Number.isNaN(v.base)){
       warn('rain','TS_FORMAT',x,'无法解析降雨时刻或数值|Rain record could not be read',x.r.slice(0,5).join(' '),'按可选日期 MM/DD/YYYY、时刻、数值核对。其他日期格式交由引擎判断。|Verify optional MM/DD/YYYY, time and value. Other date formats need solver validation.');
       v.invalid=true;break;
     }
     const now=(v.base||0)+d;
     if(rain<0&&!v.negative){v.negative=true;warn('rain','NEGATIVE_RAIN',x,'降雨记录含负值|Negative rainfall value',x.r.join(' '),'核对负值是否为缺测标记，按原始数据说明处理。|Check whether this is a missing-data flag before making changes.')}
     if(v.last!=null&&!v.mixed){
       const dx=now-v.last;
       if(dx<=0&&!v.unordered){v.unordered=true;err('rain','TS_ORDER',x,'降雨时间重复或倒序|Repeated or descending rain time',x.r.join(' '),'检查日期、跨日记录和重复时刻。|Review dates, midnight crossings and duplicate timestamps.')}
       if(dx>0)v.minimum=Math.min(v.minimum,dx);
     }
     if(v.first==null)v.first=now;
     v.last=now;
   }
 }
 for(const [sid,v] of times){
   if(v.external||v.invalid||v.mixed||v.unordered)continue;
   for(const x of rainSeries.get(sid)){
     const interval=duration(x.r[2]),min=Math.round(v.minimum);
     if(Number.isFinite(min)&&min>0&&interval>0&&Math.round(interval)!==min)emit(interval>min?'error':'note','rain','RAIN_STEP',x,'雨量计间隔与最短记录间距不一致|Gage interval differs from shortest series step',fmt(interval)+' s · '+min+' s','核对雨量计记录间隔、缺测时段与序列采样频率。|Check the recording interval, missing periods and sampling rate.');
     if(v.base!=null&&Number.isFinite(start)&&Number.isFinite(end)&&end>start&&(v.first>=end||v.last+interval<=start))warn('rain','RAIN_OUTSIDE',x,'降雨记录与模拟时段不重叠|Rain records outside the run',x.r[5]+' · '+val('START_DATE')+' → '+val('END_DATE'),'核对降雨日期、时区和模拟起止时刻。|Check rain dates, time zone and simulation period.');
   }
 }
 if(stats.external)note('rain','RAIN_EXTERNAL',ghost('RAINGAGES'),'外部降雨数据未读取|External rainfall not read',stats.external+' '+t('条文件引用|file references'),'本页仅核对内嵌记录。请运行模拟并检查外部文件读取结果。|Only inline samples were checked. Run the model to verify file access.');
 const counts={error:0,warning:0,note:0};
 for(const x of issues)counts[x.level]++;
 const rank={error:0,warning:1,note:2};
 issues.sort((x,y)=>rank[x.level]-rank[y.level]);
 return {issues,stats,counts};
}


const escapeHTML=x=>String(x??'').replace(/[<>&"']/g,ch=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[ch]));
const glyphs={
 check:'M4 12l5 5L20 6',refresh:'M4 4v6h6M20 20v-6h-6M4 10a8 8 0 0 1 15-2M20 14a8 8 0 0 1-15 2',
 download:'M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5',
 search:'M10 3a7 7 0 1 0 .01 0M15 15l6 6',locate:'M12 2v5m0 10v5M2 12h5m10 0h5M12 4a8 8 0 1 0 .01 0M12 10a2 2 0 1 0 .01 0',
 tune:'M4 6h6m4 0h6M4 12h2m4 0h10M4 18h10m4 0h2M10 4v4h4V4zM6 10v4h4v-4zM14 16v4h4v-4z',
 error:'M12 3a9 9 0 1 0 .01 0M12 7v6m0 3v.1',warning:'M12 3 2 20h20zM12 9v4m0 3v.1',
 note:'M12 3a9 9 0 1 0 .01 0M12 8v.1m0 3v5',arrow:'M9 5l7 7-7 7',back:'M15 5l-7 7 7 7',
 edit:'M4 20l4-1L21 6l-3-3L5 16zM14 7l3 3M13 20h8',
 all:'M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11',network:'M3 3h6v6H3zM15 15h6v6h-6zM6 9v9h9M9 6h9v9'
};
const icon=k=>'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+glyphs[k]+'"/></svg>';
function csv(issues,lang){
 const t=text(lang);
 const header=['级别|Level','类别|Category','检查项|Finding','区段|Section','数据行|Record','对象|Object','依据|Evidence','建议|Recommendation','规则|Rule'].map(t);
 const value=x=>{
   const s=String(x??'');return '"'+(/^[\t\r\n ]*[=+\-@]/.test(s)?"'":'')+s.replaceAll('"','""')+'"';
 };
 return [header,...issues.map(x=>[t(levelLabels[x.level]),t(groupLabels[x.group]),x.title,x.section,x.index<0?'':x.index+1,x.id,x.evidence,x.advice,x.code])].map(r=>r.map(value).join(',')).join('\r\n')+'\r\n';
}
function mount(root,{model,lang='zh',api,onLocate,onChange,toast}){
 const t=text(lang),e=escapeHTML, sectionLabel=s=>window.Inp?.name?.(s,lang)||s;
 const btn=(cmd,label,ico,style='',extra='')=>'<button type="button" class="au-btn '+style+'" data-cmd="'+cmd+'" title="'+e(t(label))+'" aria-label="'+e(t(label))+'" '+extra+'>'+(ico?icon(ico):'')+'<span>'+e(t(label))+'</span></button>';
 let current=model,settings={lengthPct:20,areaPct:20,geometry:true},level='',group='',search='',page=0,focus=0,visible=[],data,version=0,initial=current.text();
 const pageSize=65;
 root.innerHTML='<div class="au"><div class="au-head"><div><h2>'+t('工程诊断|Model diagnostics')+'</h2><div class="au-sub"></div></div><div class="au-actions">'+
   btn('rules','检查设置|Check settings','tune')+btn('refresh','重新检查|Recheck','refresh')+btn('download','导出 CSV|Export CSV','download','au-primary')+'</div></div>'+
   '<div class="au-summary"></div><div class="au-body"><div class="au-left"><div class="au-tools"><div class="au-search">'+icon('search')+'<input type="search" aria-label="'+t('筛选结果|Filter findings')+'" placeholder="'+t('搜索对象、区段或问题|Find object, section or issue')+'"></div><select aria-label="'+t('类别|Category')+'"></select></div><div class="au-list"></div><div class="au-bottom"></div></div><div class="au-detail"></div></div></div>';
 const el=root.querySelector('.au'),find=s=>el.querySelector(s),all=s=>el.querySelectorAll(s);
 const head=find('.au-sub'),summary=find('.au-summary'),searchInput=find('.au-search input'),groups=find('.au-tools select'),list=find('.au-list'),bottom=find('.au-bottom'),detail=find('.au-detail');
 const say=(msg,err=false)=>{if(toast)toast(msg,err);else head.textContent=msg};
 function scan(reset=true){
   version++;data=inspect(current,lang,settings);initial=current.text();
   const {stats:s,issues}=data;
   const metric=(v,label)=>v+' '+t(label);
   head.textContent=[metric(s.nodes,'节点|nodes'),metric(s.links,'管线|links'),metric(s.subcatchments,'汇水区|catchments'),s.flow,s.route].join('  ·  ');
   groups.innerHTML='<option value="">'+t('所有类别|All categories')+'</option>'+Object.entries(groupLabels).map(([k,l])=>'<option value="'+k+'">'+e(t(l))+' ('+issues.filter(x=>x.group===k).length+')</option>').join('');
   if(reset){level='';group='';search='';searchInput.value=''}
   groups.value=group;page=focus=0;filter();
 }
 function cards(){
   const {counts,stats:s,issues}=data;
   const options=[['all',t('全部记录|All findings'),issues.length],...Object.keys(levelLabels).map(k=>[k,t(levelLabels[k]),counts[k]])];
   summary.innerHTML='<div class="au-levels">'+options.map(([k,label,n])=>'<button type="button" data-level="'+k+'" aria-pressed="'+((level||'all')===k)+'" class="au-level au-'+k+'">'+icon(k)+'<span>'+e(label)+'</span><b>'+n+'</b></button>').join('')+'</div><div class="au-quick"><span>'+icon('network')+t('沿输入方向到达排口|Directed reachability')+'</span><strong>'+s.reachable+' / '+s.nodes+'</strong></div>';
 }
 function filter(){
   const q=key(search);
   visible=data.issues.filter(x=>(!level||x.level===level)&&(!group||x.group===group)&&(!q||key([x.title,x.code,x.id,x.section,x.evidence,x.advice,sectionLabel(x.section)].join(' ')).includes(q)));
   focus=page=0;cards();fill();
 }
 const term=(x)=>x.id||sectionLabel(x.section);
 const label=x=>'<span class="au-tag au-'+x.level+'">'+icon(x.level)+e(t(levelLabels[x.level]))+'</span>';
 const objectHint=x=>sectionLabel(x.section)+(x.index>=0?' · #'+(x.index+1):'');
 function overview(x){
   if(!x||visible.length>2||!data.stats.links||data.stats.links>800||data.stats.nodes>900)return '';
   const nk=key(x.id),isNode=nodeKinds.includes(x.section)||x.section==='COORDINATES',
       isLink=linkKinds.includes(x.section)||['XSECTIONS','LOSSES','VERTICES'].includes(x.section);
   if(!isLink&&!isNode)return '';
   const coords=new Map(),segments=new Map(),shapes=[],ends=new Set(),outfalls=new Set(current.rows('OUTFALLS').map(r=>key(r[0])));
   const getSpot=r=>[number(r[1]),number(r[2])];
   for(const row of current.rows('COORDINATES')){const p=getSpot(row);if(p.every(Number.isFinite))coords.set(key(row[0]),p)}
   if(coords.size<2||current.count('VERTICES')>3000)return '';
   for(const row of current.rows('VERTICES')){
     const p=getSpot(row),k=key(row[0]);if(!p.every(Number.isFinite))continue;
     if(!segments.has(k))segments.set(k,[]);segments.get(k).push(p);
   }
   let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
   const ink=new Map();
   for(const type of linkKinds)for(const row of current.rows(type)){
     const k=key(row[0]),a=key(row[1]),b=key(row[2]);if(!coords.has(a)||!coords.has(b))continue;
     const points=[coords.get(a),...(segments.get(k)||[]),coords.get(b)],hot=isLink&&k===nk;
     if(hot){ends.add(a);ends.add(b)}
     for(const [px,py] of points){
       minX=Math.min(minX,px);minY=Math.min(minY,py);maxX=Math.max(maxX,px);maxY=Math.max(maxY,py);
     }
     ink.set(a,clean(row[1]));ink.set(b,clean(row[2]));
     shapes.push({points,hot,label:clean(row[0])});
   }
   if(!shapes.length||isLink&&!ends.size||isNode&&!coords.has(nk))return '';
   if(isNode){
     ends.add(nk);ink.set(nk,x.id);
     const [px,py]=coords.get(nk);minX=Math.min(minX,px);minY=Math.min(minY,py);maxX=Math.max(maxX,px);maxY=Math.max(maxY,py);
   }
   const scale=Math.min(450/(maxX-minX||1),188/(maxY-minY||1));
   const px=p=>[+(260+(p[0]-(minX+maxX)/2)*scale).toFixed(2),+(114-(p[1]-(minY+maxY)/2)*scale).toFixed(2)];
   const rows=shapes.sort((a,b)=>+a.hot-+b.hot).map(s=>'<polyline points="'+s.points.map(p=>px(p).join(',')).join(' ')+'" fill="none" stroke-linejoin="round" stroke="'+(s.hot?'#d87d30':'#6c9fa7')+'" stroke-width="'+(s.hot?5:2.25)+'"><title>'+e(s.label)+'</title></polyline>');
   const dots=[],labels=[];
   let top=true;
   for(const [k,id] of ink){
     const [cx,cy]=px(coords.get(k)),hot=ends.has(k),color=hot?'#cb6b1d':outfalls.has(k)?'#0a7870':'#336878';
     dots.push('<circle cx="'+cx+'" cy="'+cy+'" r="'+(hot?5.8:ink.size>100?2:4.4)+'" fill="'+color+'" stroke="#fff" stroke-width="1.5"><title>'+e(id)+'</title></circle>');
     if(hot||outfalls.has(k)&&ink.size<40){
       const dy=cy>185?-11:cy<35?21:top?-12:21;top=!top;
       labels.push('<text x="'+cx+'" y="'+(cy+dy)+'" text-anchor="middle" font-size="13" font-weight="600" stroke="#f7fafb" stroke-width="4" paint-order="stroke" fill="'+color+'">'+e(id.length<11?id:id.slice(0,8)+'…')+'</text>');
     }
   }
   return '<div class="au-sketch"><div><span>'+icon('network')+t('管网位置|Network location')+'</span><b>'+e(x.id)+'</b></div><svg viewBox="0 0 520 234" role="img" aria-label="'+e(x.title)+'">'+rows.join('')+dots.join('')+labels.join('')+'</svg></div>';
 }
 function fill(){
   const rows=visible.slice(page*pageSize,(page+1)*pageSize),active=visible[focus];
   const emptyMsg=data.issues.length?t('没有匹配的记录|No matching records'):t('本轮未发现需复核的项目|No findings in this check');
   list.innerHTML=rows.length?rows.map((x,i)=>{
     const idx=i+page*pageSize;
     return '<button type="button" class="au-row" data-record="'+idx+'" aria-current="'+(x===active)+'">'+label(x)+'<span class="au-cell"><b>'+e(x.title)+'</b><small>'+e(objectHint(x))+'</small></span><span class="au-id" title="'+e(term(x))+'">'+e(term(x))+'</span>'+icon('arrow')+'</button>';
   }).join(''):'<div class="au-empty"><div>'+icon(data.issues.length?'search':'check')+'</div><strong>'+emptyMsg+'</strong><p>'+(data.issues.length?t('更换筛选条件，或搜索其他对象编号。|Try a different filter or object ID.'):t('仍需运行模拟，检查引擎报告与水量平衡。|Run the simulation and review solver messages and water balance.'))+'</p>'+(data.issues.length?btn('reset','清除筛选|Clear filters','refresh'):'')+'</div>';
   list.scrollTop=0;
   const max=Math.max(1,Math.ceil(visible.length/pageSize));
   bottom.innerHTML='<span>'+visible.length+' / '+data.issues.length+' '+t('条记录|findings')+'</span><div>'+btn('previous','上一页|Previous','back','au-ico',page===0?'disabled':'')+'<span>'+(page+1)+' / '+max+'</span>'+btn('next','下一页|Next','arrow','au-ico',page>=max-1?'disabled':'')+'</div>';
   find('[data-cmd=download]').disabled=!api||!visible.length;
   paintDetail();
 }
 function coverage(){
   const s=data.stats,metric=(label,val)=>'<div><span>'+t(label)+'</span><b>'+e(val)+'</b></div>';
   return '<div class="au-cover"><h4>'+t('本次检查范围|Check coverage')+'</h4><div class="au-metrics">'+
    metric('连通分量|Components',s.components)+metric('排放口|Outfalls',s.outfalls)+metric('含环路分组|Cyclic groups',s.loops)+
    metric('接入节点的汇水区|Catchments to nodes',s.subsToNodes+' / '+s.subcatchments)+
    metric('管长比对|Lengths compared',s.checkedLengths+' / '+s.conduits)+metric('面积比对|Areas compared',s.checkedAreas+' / '+s.subcatchments)+'</div>'+
    '<p>'+t('可达性按输入端点和方向计算，含排放口自身。未模拟水力回流、泵闸状态和控制规则。|Reachability uses declared directions and includes outfalls themselves. Backflow, pump and gate settings and control rules are not simulated.')+'</p><p>'+
    (s.geometry?t('图面差异阈值 · 管长 |Plan thresholds · length ')+s.lengthPct+'%'+t('，面积 | · area ')+s.areaPct+'% · '+e(s.units||'—'):t('已关闭图面尺寸比对。|Plan comparisons are off.'))+'</p></div>';
 }
 function profile(x){
   if(x.section!=='CONDUITS'||x.index<0)return '';
   const s=data.stats,r=current.rows(x.section)[x.index],n=new Map();
   if(!r||r.length<7||!['DEPTH','ELEVATION'].includes(s.offset))return '';
   const a=key(r[1]),b=key(r[2]);
   for(const k of nodeKinds)for(const row of current.rows(k))if(key(row[0])===a||key(row[0])===b)n.set(key(row[0]),number(row[1]));
   const z=[a,b].map((k,i)=>s.offset==='DEPTH'?n.get(k)+Math.max(0,number(r[5+i])):r[5+i]==='*'?n.get(k):Math.max(n.get(k),number(r[5+i])));
   if(!z.every(Number.isFinite))return '';
   const d=z[0]-z[1],y1=49-19*Math.sign(d),y2=98-y1,unit=['CMS','LPS','MLD'].includes(s.flow)?'m':['CFS','GPM','MGD'].includes(s.flow)?'ft':'';
   const edge=(x,y)=>'<path d="M'+x+' 12V84" stroke="#d0dfe4" stroke-width="8" stroke-linecap="round"/><circle cx="'+x+'" cy="'+y+'" r="5" stroke="white" stroke-width="2" fill="#0a847b"/>';
   return '<div class="au-profile"><div><b>'+e(r[1])+'</b><small>'+fmt(z[0])+' '+unit+'</small></div><svg viewBox="0 0 176 96" role="img" aria-label="'+t('输入方向管底高程示意|Input invert sketch')+'"><path d="M10 22H166M10 48H166M10 74H166" stroke="#dbe6e9" stroke-dasharray="3 4"/><path d="M14 '+y1+'L162 '+y2+'" stroke="'+(d<0?'#d98338':'#0a847b')+'" stroke-width="4"/>'+edge(14,y1)+edge(162,y2)+'<path d="M75 81h25m-5-4 5 4-5 4" fill="none" stroke="#547783" stroke-width="1.6"/></svg><div><b>'+e(r[2])+'</b><small>'+fmt(z[1])+' '+unit+'</small></div><small>'+t('管底高程示意 · 非等比例|Invert sketch · not to scale')+'</small></div>';
 }
 function paintDetail(){
   detail.scrollTop=0;
   const x=visible[focus];
   list.querySelector('.au-sketch')?.remove();
   if(visible.length<=2&&list.clientHeight>212)list.insertAdjacentHTML('beforeend',overview(x));
   if(!x){detail.innerHTML=coverage();return}
   const r=x.index>=0?current.rows(x.section)[x.index]:null;
   detail.innerHTML='<div class="au-focus"><div class="au-split">'+label(x)+'<small>'+e(t(groupLabels[x.group]))+'</small></div><h3>'+e(x.title)+'</h3>'+
     '<div class="au-origin"><b>'+e(term(x))+'</b> <code>['+e(x.section)+']'+(x.index>=0?' #'+(x.index+1):'')+'</code></div>'+
     profile(x)+'<h4>'+t('依据|Evidence')+'</h4><p>'+e(x.evidence)+'</p>'+
     (r?'<pre>'+e(r.join('  '))+'</pre>':'')+'<h4>'+t('处理建议|Recommendation')+'</h4><p>'+e(x.advice)+'</p>'+
     '<div class="au-actions">'+(onLocate?btn('locate','定位数据|Locate record','locate','au-primary'):'')+
     (x.fix&&onChange?btn('preview','预览管长修改|Preview length change','edit'):'')+'</div></div>'+coverage();
 }
 function modal(title,body,button,apply,ackText){
   const d=document.createElement('dialog'),basis=version;d.className='au-modal';
   d.innerHTML='<h3>'+e(t(title))+'</h3>'+body+(ackText?'<label class="au-ack"><input type="checkbox" data-ack>'+e(t(ackText))+'</label>':'')+
     '<div class="au-msg"></div><div class="au-actions">'+btn('cancel','取消|Cancel','')+btn('apply',button,'','au-primary',ackText?'disabled':'')+'</div>';
   el.append(d);
   const close=()=>{d.close();d.remove()},find=s=>d.querySelector(s);
   const ok=find('[data-cmd=apply]'),ack=find('[data-ack]');
   if(ack)ack.onchange=()=>ok.disabled=!ack.checked;
   d.oncancel=evt=>{evt.preventDefault();close()};
   find('[data-cmd=cancel]').onclick=close;
   ok.onclick=async()=>{
     if(basis!==version||ack&&!ack.checked)return;
     ok.disabled=true;
     try{
       const problem=await apply(d);
       if(problem){find('.au-msg').textContent=problem;ok.disabled=false}
       else close();
     }catch(error){find('.au-msg').textContent=String(error.message||error);ok.disabled=false}
   };
   d.showModal();return d;
 }
 function rules(){
   modal('检查设置|Check settings','<p>'+t('连通性、反坡和断面检查始终执行。下列阈值仅用于筛查图面差异，不改变输入数据。|Network, grade and section checks always run. These thresholds only screen plan discrepancies and leave inputs unchanged.')+
    '</p><label class="au-ack"><input type="checkbox" data-geo '+(settings.geometry?'checked':'')+'>'+t('比较管长与汇水面积|Compare conduit lengths and catchment areas')+'</label><div class="au-pair">'+
    [['lengthPct','管长差异 %|Length difference %'],['areaPct','面积差异 %|Area difference %']].map(([k,l])=>'<label>'+t(l)+'<input type="number" min="0" max="500" step="any" name="'+k+'" value="'+settings[k]+'"></label>').join('')+'</div><p>'+
    t('差异率 =（输入值 − 图面值）÷ 图面值 × 100%。绝对值大于阈值时列入复核。图面长度计入折点，面积按边界顶点计算。仅支持已标注 METERS 或 FEET 的平面坐标。|Difference = (input − plan) ÷ plan × 100%. Values above the absolute threshold are flagged. Plan length includes vertices. Area uses polygon boundaries. Only METERS or FEET map units are supported.')+
    '</p><p>'+t('默认 20% 仅供筛查，可根据项目精度调整。|The 20% default is for screening. Adjust it to your data quality.')+'</p>','应用并检查|Apply & check',d=>{
      const lengthPct=d.querySelector('[name=lengthPct]').valueAsNumber,areaPct=d.querySelector('[name=areaPct]').valueAsNumber;
      if(![lengthPct,areaPct].every(x=>x>=0&&x<=500))return t('阈值需在 0–500 之间。|Enter thresholds between 0 and 500.');
      settings={lengthPct,areaPct,geometry:d.querySelector('[data-geo]').checked};scan(false);
   });
 }
 function preview(){
   const x=visible[focus],fix=x?.fix;
   if(!fix||!onChange||x.section!=='CONDUITS')return;
   const rows=current.rows(x.section),r=rows[x.index];
   if(!r||key(r[0])!==key(x.id)||r[3]!==fix.before||current.text()!==initial){say(t('数据已变化，请重新检查。|The data changed. Recheck first.'),true);return}
   const clone=window.Inp.parse(initial),list=clone.rows(x.section);list[x.index][3]=fix.after;
   clone.setRows(x.section,list);
   modal('复核管长修改|Review length change','<p><b>'+e(x.id)+'</b> · [CONDUITS] #'+(x.index+1)+'</p><div class="au-diff"><b>'+e(fix.before)+' '+fix.unit+'</b> → <b>'+e(fix.after)+' '+fix.unit+'</b></div><p>'+
     t('建议值来自平面折线，不含竖向高差。示意图或坐标尺度不可靠时，请保留原始管长。|The proposed value follows the mapped polyline and excludes vertical drop. Keep the original length for schematic or unscaled drawings.')+'</p><p>'+
     t('本次只修改这一根管渠的模型长度，可能改变水力结果。已有模拟结果将失效。修改后请重新运行。|Only this conduit length will change. Hydraulic results may change. Existing results will be cleared and another run is needed.')+'</p>',
     '确认修改此管长|Change this length',async()=>{
       if(current.text()!==initial)return t('数据已变化，请重新检查。|The data changed. Run the check again.');
       const done=await onChange(clone.text());if(done===false)return t('没有应用修改。|The edit was not applied.');
       current=clone;if(el.isConnected){scan(false);say(t('管长已更新，请重新运行模拟。|Length updated. Rerun the simulation.'))}
     },'我已核实坐标尺度和管线折点，并确认采用此平面长度。|I verified the map scale and vertices and accept the plan length.');
 }
 el.onclick=async evt=>{
   const b=evt.target.closest('button');if(!b||b.disabled||!el.contains(b)||b.closest('.au-modal'))return;
   const cmd=b.dataset.cmd;
   if(b.hasAttribute('data-level')){
     const k=b.dataset.level;level=k==='all'||level===k?'':k;filter();
   }
   if(b.hasAttribute('data-record')){
     focus=+b.dataset.record;all('.au-row').forEach(x=>x.setAttribute('aria-current',x===b?'true':'false'));paintDetail();
   }
   if(cmd==='rules')rules();
   if(cmd==='refresh'){scan(false);say(t('已重新检查当前输入。|Current inputs checked.'))}
   if(cmd==='reset'){level=group=search='';groups.value=searchInput.value='';filter()}
   if(cmd==='previous'||cmd==='next'){page+=cmd==='next'?1:-1;focus=page*pageSize;fill()}
   if(cmd==='locate'&&onLocate){const x=visible[focus];if(x)onLocate(x.section,x.id,x.index)}
   if(cmd==='preview')preview();
   if(cmd==='download'&&api&&visible.length){
     const n=visible.length;
     try{const p=await api('saveText',{name:'SWMM-audit.csv',text:csv(visible,lang),ext:'csv'});if(p)say(t('已导出 |Exported ')+n+t(' 条检查记录。| findings.'))}
     catch(error){say(String(error.message||error),true)}
   }
 };
 searchInput.oninput=()=>{search=searchInput.value.trim();filter()};
 groups.onchange=()=>{group=groups.value;filter()};
 list.onkeydown=event=>{
   if(!['ArrowDown','ArrowUp'].includes(event.key)||!visible.length)return;
   event.preventDefault();focus=Math.max(0,Math.min(visible.length-1,focus+(event.key==='ArrowUp'?-1:1)));
   const p=Math.floor(focus/pageSize);if(page!==p){page=p;fill()}
   const b=find('[data-record="'+focus+'"]');if(b){b.focus();b.click()}
 };
 scan();return {get data(){return data},destroy(){version++;find('dialog')?.close();el.remove()}};
}
window.Audit={inspect,mount,csv};
})();

