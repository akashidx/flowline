/* INP editor & line-preserving parser, SWMM 5.1.010.
   Section and option vocabulary follows USEPA/Stormwater-Management-Model v5.1.10. */
(() => {
'use strict';
const upper=x=>String(x??'').trim().toUpperCase(), sec=x=>upper(x).replace(/^\[|\]$/g,''),
 esc=x=>String(x??'').replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v])),
 tr=(s,l)=>s?.split('|')[l==='en'?1:0]||s?.split('|')[0]||'',
 orig=Symbol('line');
function scan(line){
  const tokens=[], starts=[];
  let i=0;
  while(i<line.length){
    if(line[i]===';')break;
    if(/\s/.test(line[i])){i++;continue}
    const start=i;
    let q=false;
    while(i<line.length){
      if(!q && /[\s;]/.test(line[i]))break;
      if(line[i]==='"')q=!q;
      i++;
    }
    tokens.push(line.slice(start,i));starts.push(start);
  }
  return {tokens,starts};
}
function parse(text=''){
  let source=String(text), eol=(source.match(/\r\n|\n|\r/)||['\n'])[0];
  const blocks=[], group=new Map();
  function load(){
    blocks.length=0;group.clear();
    let b={key:'',header:'',body:[]};blocks.push(b);
    for(const m of source.matchAll(/([^\r\n]*)(\r\n|\n|\r|$)/g)){
      if(!m[0])continue;
      const h=/^\s*\[([^\]\r\n]+)\]/.exec(m[1]);
      if(h){
        const key=sec(h[1]);
        b={key,header:m[0],body:[]};blocks.push(b);
        if(!group.has(key))group.set(key,[]);
        group.get(key).push(b);
      }else b.body.push({s:m[1],e:m[2],...scan(m[1])});
    }
  }
  load();
  const get=s=>group.get(sec(s))||[];
  function rows(s){
    const out=[];
    for(const b of get(s))for(const line of b.body)if(line.tokens.length){
      const copy=line.tokens.slice();Object.defineProperty(copy,orig,{value:line});out.push(copy);
    }
    return out;
  }
  function textNow(){
    if(source==null)source=blocks.map(b=>b.header+b.body.map(l=>l.s+l.e).join('')).join('');
    return source;
  }
  function setRows(section, input){
    const key=sec(section),list=input.filter(row=>row.some(v=>String(v??'').trim()));
    if(!key||/[\r\n\[\]]/.test(key))throw Error('Invalid section name');
    if(!get(key).length){
      if(!list.length)return;
      const t=textNow(),gap=t&&!/(?:\n|\r)$/.test(t)?eol:'';
      const b={key,header:gap+(t?eol:'')+'['+key+']'+eol,body:[]};
      group.set(key,[b]);blocks.push(b);
    }
    // Keep repeated sections, comments, whitespace and line endings. Match rows by
    // identity when possible, then exact values after callers have cloned an array.
    const parts=get(key),old=[];
    for(const b of parts)for(const line of b.body)if(line.tokens.length)old.push(line);
    const indices=new Map(old.map((line,i)=>[line,i]));
    const ends=new Map(),reserved=new Set(list.map(row=>indices.get(row[orig])).filter(i=>i!==undefined));
    if(list.length!==old.length){
      for(let i=old.length-1;i>=0;i--){
        const k=old[i].tokens.join('\0');
        if(reserved.has(i))continue; // An inserted duplicate must not borrow the original comment.
        if(!ends.has(k))ends.set(k,[]);
        ends.get(k).push(i);
      }
    }
    let last=-1;
    const targets=list.map(row=>{
      let idx=indices.get(row[orig]);
      if(idx===undefined&&ends.size){
        const q=ends.get(row.join('\0'));while(q?.length&&q.at(-1)<=last)q.pop();
        idx=q?.pop();
      }
      if(idx>last)return last=idx;
      return -1;
    });
    let pos=0,next=0;
    // Fill gaps between preserved rows in order.
    for(let j=0;j<=targets.length;j++){
      if(j<targets.length&&targets[j]<0)continue;
      const stop=j===targets.length?old.length:targets[j];
      while(pos<j&&next<stop)targets[pos++]=next++;
      pos=j+1;next=stop+1;
    }
    const data=list.map((row,i)=>{
      const tokens=row.map(v=>String(v??'').trim()).filter(Boolean),prior=old[targets[i]];
      if(prior&&tokens.length===prior.tokens.length&&tokens.every((s,j)=>s===prior.tokens[j]))return prior;
      let s=tokens.join('\t');
      if(prior){
        const {tokens:a,starts:p,s:t}=prior;
        let end=0;s='';
        for(let j=0;j<tokens.length;j++){
          if(j<p.length){
            const gap=t.slice(end,p[j]);
            s+=gap+tokens[j];end=p[j]+a[j].length;
          }else s+='\t'+tokens[j];
        }
        s+=t.slice(p.at(-1)+a.at(-1).length);
      }
      return {s,e:prior?.e??eol,...scan(s)};
    });
    let ri=0,oi=0;
    for(const b of parts){
      const body=[];
      for(const line of b.body){
        if(!line.tokens.length){body.push(line);continue}
        while(ri<data.length&&targets[ri]<0)body.push(data[ri++]);
        if(ri<data.length&&targets[ri]===oi)body.push(data[ri++]);
        oi++;
      }
      if(b===parts.at(-1)&&ri<data.length){
        let idx=body.length;while(idx>0&&!body[idx-1].s.trim())idx--;
        const blanks=body.splice(idx);
        while(ri<data.length)body.push(data[ri++]);
        for(const l of blanks)body.push(l);
      }
      if(body.length&&!/[\r\n]$/.test(b.header))b.header+=eol;
      for(let i=0;i<body.length-1;i++)if(!body[i].e)body[i].e=eol;
      b.body=body;
    }
    source=null;
  }
  // Move only this object's description and inline comment across sections.
  // Double-semicolon column headers, separators and other rows stay in place.
  function moveRow(section,row,to,newRow){
    const line=row?.[orig],b=get(section).find(part=>part.body.includes(line))
    if(!b||!newRow?.length||sec(section)===sec(to))throw Error('Invalid object conversion')
    const i=b.body.indexOf(line)
    let k=i
    while(k>0&&/^\s*;(?![;\-*=])/.test(b.body[k-1].s))k--
    const comments=b.body.splice(k,i-k+1)
    comments.pop()
    const tail=line.s.slice(line.starts.at(-1)+line.tokens.at(-1).length)
    source=null
    setRows(to,[...rows(to),newRow])
    const part=get(to).at(-1),pos=part.body.findLastIndex(x=>x.tokens.length)
    const target=part.body[pos]
    if(tail.trim()){target.s+=tail;Object.assign(target,scan(target.s))}
    part.body.splice(pos,0,...comments)
    source=null
  }
  return {
    rows,setRows,moveRow,text:textNow,
    sections:()=>Array.from(group.keys()),
    count:s=>get(s).reduce((n,b)=>n+b.body.reduce((m,l)=>m+(l.tokens.length?1:0),0),0),
    replace:s=>{source=String(s);eol=(source.match(/\r\n|\n|\r/)||[eol])[0];load()},
    get eol(){return eol}
  };
}

const groups=[
  ['项目与运行|Project & run','TITLE OPTIONS REPORT FILES'],
  ['降雨与气象|Rain & climate','RAINGAGES TIMESERIES EVAPORATION TEMPERATURE ADJUSTMENTS SNOWPACKS'],
  ['汇水与入渗|Hydrology','SUBCATCHMENTS SUBAREAS INFILTRATION LID_CONTROLS LID_USAGE AQUIFERS GROUNDWATER GWF'],
  ['节点与调蓄|Nodes & storage','JUNCTIONS OUTFALLS DIVIDERS STORAGE'],
  ['管网与控制|Links & controls','CONDUITS XSECTIONS LOSSES PUMPS ORIFICES WEIRS OUTLETS CONTROLS TRANSECTS'],
  ['入流与曲线|Inflows & curves','INFLOWS DWF PATTERNS RDII HYDROGRAPHS CURVES'],
  ['水质与用地|Water quality','POLLUTANTS LANDUSES COVERAGES LOADINGS BUILDUP WASHOFF TREATMENT'],
  ['空间与标注|Map & labels','MAP COORDINATES VERTICES POLYGONS SYMBOLS LABELS BACKDROP TAGS PROFILES']
];
const catalog=Object.create(null);
// Section key, Chinese & English names and field titles.
for(const line of (
'TITLE|标题|Title|说明|Description\n'+
'OPTIONS|模拟选项|Simulation options|选项,值|Option,Value\n'+
'REPORT|报告选项|Report settings|选项,值或对象列表|Option,Value or IDs\n'+
'FILES|接口文件|Interface files|读写,文件类型,路径|Mode,Type,Path\n'+
'RAINGAGES|雨量计|Rain gages|编号,降雨格式,间隔,积雪修正,数据源,序列或文件,站号,单位,开始日期|ID,Format,Interval,Snow factor,Source,Series or file,Station,Units,Start date\n'+
'TIMESERIES|时间序列|Time series|序列名,日期或时间,时间或数值,数值|Series,Date or time,Time or value,Value\n'+
'EVAPORATION|蒸发|Evaporation|方法,值|Method,Value\n'+
'TEMPERATURE|气温与融雪|Temperature|来源或项目,参数|Source or property,Parameter\n'+
'ADJUSTMENTS|气候修正|Climate adjustments|变量,一月,二月,三月,四月,五月,六月,七月,八月,九月,十月,十一月,十二月|Variable,Jan,Feb,Mar,Apr,May,Jun,Jul,Aug,Sep,Oct,Nov,Dec\n'+
'SNOWPACKS|积雪|Snow packs|名称,分区,最小融化系数,最大融化系数,基温,自由水比例,初始雪深,初始自由水,覆盖参数|Name,Surface,Min. melt,Max. melt,Base temp.,Free water ratio,Initial snow,Initial free water,Cover parameter\n'+
'SUBCATCHMENTS|子汇水区|Subcatchments|编号,雨量计,出流去向,面积,不透水率 %,宽度,坡度 %,路缘长度,积雪组|ID,Rain gage,Outlet,Area,Impervious %,Width,Slope %,Curb length,Snow pack\n'+
'SUBAREAS|地表分区|Subareas|汇水区,不透水区 n,透水区 n,不透水洼蓄,透水洼蓄,零洼蓄率 %,汇流去向,转输率 %|Subcatchment,Imperv. n,Perv. n,Imperv. storage,Perv. storage,Zero storage %,Route to,Routed %\n'+
'INFILTRATION|入渗|Infiltration|汇水区,最大入渗率,最小入渗率,衰减常数,干燥天数,最大入渗量|Subcatchment,Max. rate,Min. rate,Decay,Dry days,Max. volume\n'+
'LID_CONTROLS|低影响开发设施|LID controls|设施名,类型或层,参数 1,参数 2,参数 3,参数 4,参数 5,参数 6,参数 7|Control,Type or layer,Value 1,Value 2,Value 3,Value 4,Value 5,Value 6,Value 7\n'+
'LID_USAGE|设施布设|LID usage|汇水区,设施名,数量,单体面积,宽度,初始饱和度 %,不透水来流 %,流入透水区,报告文件,排水去向|Subcatchment,Control,Units,Unit area,Width,Initial sat. %,From imperv. %,To pervious,Report file,Drain to\n'+
'AQUIFERS|含水层|Aquifers|名称,孔隙率,萎蔫点,田间持水率,饱和导水率,导水率斜率,张力斜率,表层蒸发比例,下层蒸发深度,深层渗漏率,底部高程,地下水位,表层含水率,蒸发模式|Name,Porosity,Wilting point,Field capacity,Conductivity,K slope,Tension slope,Upper evap. fraction,Lower evap. depth,Groundwater loss,Bottom elev.,Water table,Upper moisture,Evap. pattern\n'+
'GROUNDWATER|地下水|Groundwater|汇水区,含水层,节点,地表高程,A1,B1,A2,B2,A3,固定水深,节点高程,底部高程,地下水位,表层含水率|Subcatchment,Aquifer,Node,Surface elev.,A1,B1,A2,B2,A3,Fixed depth,Node elev.,Bottom elev.,Water table,Upper moisture\n'+
'GWF|地下水方程|Groundwater equations|汇水区,流向,表达式|Subcatchment,Flow path,Expression\n'+
'JUNCTIONS|检查井|Junctions|编号,井底高程,最大深度,初始水深,超压水深,地面积水面积|ID,Invert elev.,Max. depth,Initial depth,Surcharge depth,Ponded area\n'+
'OUTFALLS|排放口|Outfalls|编号,底部高程,边界类型,水位或闸门,闸门或去向,排入汇水区|ID,Invert elev.,Type,Stage or gate,Gate or target,Route to\n'+
'DIVIDERS|分流节点|Dividers|编号,底部高程,分流管线,分流方式,参数 1,参数 2,参数 3,最大深度,初始水深,超压水深,积水面积|ID,Invert elev.,Diverted link,Type,Value 1,Value 2,Value 3,Max. depth,Initial depth,Surcharge depth,Ponded area\n'+
'STORAGE|调蓄池|Storage units|编号,底部高程,最大深度,初始水深,曲线形式,系数或曲线,指数,常量,积水面积,蒸发系数,吸力水头,饱和导水率,初始缺水率|ID,Invert elev.,Max. depth,Initial depth,Area type,Coeff. or curve,Exponent,Constant,Ponded area,Evap. factor,Suction head,Conductivity,Initial deficit\n'+
'CONDUITS|管渠|Conduits|编号,起点,终点,长度,曼宁糙率,入口偏移,出口偏移,初始流量,最大流量|ID,From node,To node,Length,Manning n,Inlet offset,Outlet offset,Initial flow,Max. flow\n'+
'XSECTIONS|断面形状|Cross sections|管线编号,形状,高度或断面,尺寸 2,尺寸 3,尺寸 4,并联数,涵洞代码|Link,Shape,Depth or section,Geometry 2,Geometry 3,Geometry 4,Barrels,Culvert\n'+
'LOSSES|局部损失|Losses|管渠,入口系数,出口系数,平均系数,止回阀,渗漏率|Conduit,Entry K,Exit K,Average K,Flap gate,Seepage\n'+
'PUMPS|泵|Pumps|编号,起点,终点,泵曲线,初始状态,启动水深,停泵水深|ID,From node,To node,Pump curve,Status,Startup depth,Shutoff depth\n'+
'ORIFICES|孔口|Orifices|编号,起点,终点,类型,偏移,流量系数,止回阀,开启时间 h|ID,From node,To node,Type,Offset,Coefficient,Flap gate,Open time h\n'+
'WEIRS|堰|Weirs|编号,起点,终点,类型,堰顶偏移,流量系数,止回阀,端部收缩数,端部系数,允许超压|ID,From node,To node,Type,Crest offset,Coefficient,Flap gate,Contractions,End coeff.,Surcharge\n'+
'OUTLETS|出流设施|Outlets|编号,起点,终点,偏移,关系,系数或曲线,指数或闸门,止回阀|ID,From node,To node,Offset,Relation,Coeff. or curve,Exponent or gate,Flap gate\n'+
'CONTROLS|控制规则|Control rules|关键字,条件或动作|Keyword,Condition or action\n'+
'TRANSECTS|自然河道断面|Transects|记录类型,参数|Record type,Parameters\n'+
'INFLOWS|外部入流|External inflows|节点,流量或污染物,时间序列,类型,单位换算,缩放系数,基线值,基线模式|Node,Constituent,Time series,Type,Units factor,Scale,Baseline,Pattern\n'+
'DWF|旱天入流|Dry weather flow|节点,流量或污染物,均值,模式 1,模式 2,模式 3,模式 4|Node,Constituent,Average,Pattern 1,Pattern 2,Pattern 3,Pattern 4\n'+
'PATTERNS|时间模式|Time patterns|模式名,周期或系数,系数|Name,Type or factor,Multiplier\n'+
'RDII|降雨入渗入流|RDII|节点,单位线组,面积|Node,Hydrograph,Area\n'+
'HYDROGRAPHS|单位线|Unit hydrographs|名称,月份或雨量计,响应类型,R,T,K,最大初损,恢复率,初始损失|Name,Month or gage,Response,R,T,K,Max. abstraction,Recovery,Initial loss\n'+
'CURVES|关系曲线|Curves|名称,类型或 X,X 或 Y,Y|Name,Type or X,X or Y,Y\n'+
'POLLUTANTS|污染物|Pollutants|名称,浓度单位,雨水浓度,地下水浓度,RDII 浓度,衰减系数,仅融雪,伴生污染物,伴生比例,旱流浓度,初始浓度|Name,Units,Rain,GW,RDII,Decay,Snow only,Co-pollutant,Co-fraction,DWF,Initial\n'+
'LANDUSES|土地利用|Land uses|名称,清扫间隔,可清除比例,距清扫天数|Name,Sweep interval,Available fraction,Last swept\n'+
'COVERAGES|用地覆盖|Coverages|汇水区,用地类型,面积占比 %|Subcatchment,Land use,Coverage %\n'+
'LOADINGS|初始累积量|Initial loads|汇水区,污染物,初始负荷|Subcatchment,Pollutant,Initial load\n'+
'BUILDUP|污染累积|Buildup|用地,污染物,公式,C1,C2,C3,基准|Land use,Pollutant,Function,C1,C2,C3,Normalizer\n'+
'WASHOFF|污染冲刷|Washoff|用地,污染物,公式,C1,C2,清扫效率 %,去除效率 %|Land use,Pollutant,Function,C1,C2,Sweep %,Removal %\n'+
'TREATMENT|水质处理|Treatment|节点,污染物,表达式|Node,Pollutant,Expression\n'+
'MAP|地图范围|Map|属性,数值 1,数值 2,数值 3,数值 4|Property,Value 1,Value 2,Value 3,Value 4\n'+
'COORDINATES|节点坐标|Coordinates|节点,X,Y|Node,X,Y\n'+
'VERTICES|管线折点|Vertices|管线,X,Y|Link,X,Y\n'+
'POLYGONS|汇水区边界|Polygons|汇水区,X,Y|Subcatchment,X,Y\n'+
'SYMBOLS|雨量计坐标|Symbols|雨量计,X,Y|Rain gage,X,Y\n'+
'LABELS|地图文字|Labels|X,Y,文字,锚点,字体,字号,粗体,斜体|X,Y,Label,Anchor,Font,Size,Bold,Italic\n'+
'BACKDROP|背景图|Backdrop|属性,文件或数值|Property,File or value\n'+
'TAGS|对象标签|Tags|对象类别,编号,标签|Type,ID,Tag\n'+
'PROFILES|纵剖面路径|Profiles|名称,管线序列|Name,Links'
).split('\n')){
  const [key,zh,en,fz,fe]=line.split('|');catalog[key]={zh,en,fz:fz.split(','),fe:fe.split(',')};
}
const name=(s,l)=>catalog[sec(s)]?.[l==='en'?'en':'zh']??sec(s);
const lidLayers={
 SURFACE:'表层高度,植被体积比,糙率,坡度 %,边坡比|Surface height,Vegetation fraction,Roughness,Slope %,Side slope',
 SOIL:'厚度,孔隙率,田间持水率,萎蔫点,导水率,导水率斜率,吸力水头|Thickness,Porosity,Field capacity,Wilting point,Conductivity,K slope,Suction head',
 STORAGE:'高度,孔隙比,渗漏率,堵塞系数|Height,Void ratio,Seepage,Clog factor',
 PAVEMENT:'厚度,孔隙比,不透水比例,渗透率,堵塞系数|Thickness,Void ratio,Impervious fraction,Permeability,Clog factor',
 DRAIN:'排水系数,指数,偏移,延迟 h|Coefficient,Exponent,Offset,Delay h',
 DRAINMAT:'厚度,孔隙率,糙率|Thickness,Void fraction,Roughness'
};
function option(model,k){return upper(model?.rows('OPTIONS').filter(a=>upper(a[0])===k).at(-1)?.[1])}
function fields(section,lang='zh',row,model){
  const s=sec(section), t=x=>tr(x,lang), a=(catalog[s]?.[lang==='en'?'fe':'fz']||[]).slice(),v=i=>upper(row?.[i]);
  if(s==='INFILTRATION'){
    const method=option(model,'INFILTRATION');
    if(method.includes('GREEN_AMPT'))return [a[0],...t('吸力水头,饱和导水率,初始缺水率|Suction head,Conductivity,Initial deficit').split(',')];
    if(method==='CURVE_NUMBER')return [a[0],...t('曲线数 CN,导水率（保留）,干燥天数|Curve number,Conductivity (unused),Dry days').split(',')];
  }
  if(!row)return a;
  if(s==='OUTFALLS'){
    a.splice(3,2,...(['FREE','NORMAL'].includes(v(2))?[]:[t('边界水位或引用|Stage or ID')]),t('止回阀|Flap gate'));
  }else if(s==='DIVIDERS'){
    a.splice(4,3,...(v(3)==='OVERFLOW'?[]:v(3)==='WEIR'?t('最小流量,最大水头,堰系数|Min. flow,Max. head,Coefficient').split(','):[v(3)==='TABULAR'?t('曲线|Curve'):t('截流量|Cutoff')]));
  }else if(s==='STORAGE'&&v(4)==='TABULAR')a.splice(5,3,t('面积曲线|Area curve'));
  else if(s==='OUTLETS'&&v(4).startsWith('TABULAR'))a.splice(5,2,t('出流曲线|Rating curve'));
  else if(s==='XSECTIONS'){
    if(v(1)==='CIRCULAR')a[2]=t('直径|Diameter');
    if(v(1).startsWith('RECT'))a[3]=t('宽度|Width');
    if(v(1)==='TRAPEZOIDAL')a.splice(3,3,...t('底宽,左边坡比,右边坡比|Bottom width,Left slope,Right slope').split(','));
  }else if(s==='WEIRS'&&v(3)==='ROADWAY')a.push(...t('道路宽度,路面|Road width,Surface').split(','));
  else if(s==='LID_CONTROLS'&&Object.hasOwn(lidLayers,v(1)))a.splice(2,7,...t(lidLayers[v(1)]).split(','));
  else if(s==='TIMESERIES')a.splice(1,3,...(v(1)==='FILE'?t('来源,路径|Source,Path'):row[1]?.includes('/')?t('日期,时间,数值|Date,Time,Value'):t('时间,数值|Time,Value')).split(','));
  else if(s==='CURVES')a.splice(1,3,...(Number.isFinite(Number(row[1]))?['X','Y']:[t('类型|Type'),'X','Y']));
  return a;
}

const yesNo='YES NO', opts=[
['计算方法|Methods',[
 ['FLOW_UNITS','流量单位|Flow units','CMS LPS MLD CFS GPM MGD'],
 ['FLOW_ROUTING','水力演算|Flow routing','DYNWAVE KINWAVE STEADY'],
 ['INFILTRATION','入渗方法|Infiltration method','HORTON MODIFIED_HORTON GREEN_AMPT MODIFIED_GREEN_AMPT CURVE_NUMBER'],
 ['ALLOW_PONDING','允许地面积水|Allow ponding',yesNo],
 ['LINK_OFFSETS','管线偏移定义|Link offsets','DEPTH ELEVATION'],
 ['FORCE_MAIN_EQUATION','压力管方程|Force main equation','H-W D-W']
]],
['模拟时段|Simulation period',[
 ['START_DATE','开始日期|Start date',null,'MM/DD/YYYY'],['START_TIME','开始时刻|Start time',null,'hh:mm:ss'],
 ['END_DATE','结束日期|End date',null,'MM/DD/YYYY'],['END_TIME','结束时刻|End time',null,'hh:mm:ss'],
 ['REPORT_START_DATE','报告起始日期|Report start date',null,'MM/DD/YYYY'],['REPORT_START_TIME','报告起始时刻|Report start time',null,'hh:mm:ss'],
 ['SWEEP_START','清扫开始|Sweep start',null,'MM/DD'],['SWEEP_END','清扫结束|Sweep end',null,'MM/DD'],
 ['DRY_DAYS','前期干旱天数|Antecedent dry days']
]],
['步长与并行|Time steps & threads',[
 ['REPORT_STEP','输出间隔|Reporting step',null,'hh:mm:ss'],['ROUTING_STEP','水力演算步长|Routing step',null,'hh:mm:ss'],
 ['WET_STEP','湿天步长|Wet weather step',null,'hh:mm:ss'],['DRY_STEP','干天步长|Dry weather step',null,'hh:mm:ss'],
 ['MINIMUM_STEP','最小步长 (s)|Minimum step (s)'],['VARIABLE_STEP','变步长系数|Variable step factor'],
 ['LENGTHENING_STEP','管渠延长步长 (s)|Lengthening step (s)'],['THREADS','计算线程数|Worker threads']
]],
['数值设置|Solver parameters',[
 ['INERTIAL_DAMPING','惯性项阻尼|Inertial damping','NONE PARTIAL FULL'],
 ['SLOPE_WEIGHTING','坡度加权|Slope weighting',yesNo],
 ['NORMAL_FLOW_LIMITED','正常流限制|Normal flow limit','SLOPE FROUDE BOTH'],
 ['MIN_SLOPE','最小坡度 %|Minimum slope %'],['MIN_SURFAREA','最小节点表面积|Min. surface area'],
 ['SKIP_STEADY_STATE','跳过稳定状态|Skip steady state',yesNo],['MAX_TRIALS','最大试算次数|Max. trials'],
 ['HEAD_TOLERANCE','水头收敛容差|Head tolerance'],['SYS_FLOW_TOL','系统流量容差 %|System flow tolerance %'],
 ['LAT_FLOW_TOL','侧向流量容差 %|Lateral flow tolerance %'],
 ['COMPATIBILITY','兼容模式|Compatibility','3 4 5'],['TEMPDIR','临时目录|Temporary directory']
]],
['忽略以下过程|Ignore processes',[
 ['IGNORE_RAINFALL','忽略降雨|Ignore rainfall',yesNo],['IGNORE_SNOWMELT','忽略融雪|Ignore snowmelt',yesNo],
 ['IGNORE_GROUNDWATER','忽略地下水|Ignore groundwater',yesNo],['IGNORE_RDII','忽略 RDII|Ignore RDII',yesNo],
 ['IGNORE_ROUTING','忽略水力演算|Ignore routing',yesNo],['IGNORE_QUALITY','忽略水质|Ignore quality',yesNo]
]]];
const reportOpts=[
 ['报告内容|Report contents',[
 ['INPUT','输入汇总|Input summary',yesNo],['CONTINUITY','连续性误差|Continuity',yesNo],
 ['FLOWSTATS','流量统计|Flow statistics',yesNo],['CONTROLS','控制动作|Control actions',yesNo]]],
 ['时间序列输出范围|Time series output',[
 ['SUBCATCHMENTS','子汇水区|Subcatchments'],['NODES','节点|Nodes'],['LINKS','管线|Links']]]
];
const descriptions={
 CMS:'立方米/秒|m³/s',LPS:'升/秒|L/s',MLD:'百万升/日|ML/day',CFS:'立方英尺/秒|ft³/s',GPM:'美制加仑/分|US gal/min',MGD:'百万美制加仑/日|Mgal/day',
 YES:'是|Yes',NO:'否|No',DYNWAVE:'动力波|Dynamic wave',KINWAVE:'运动波|Kinematic wave',STEADY:'恒定流|Steady flow',
 HORTON:'霍顿|Horton',MODIFIED_HORTON:'修正霍顿|Modified Horton',GREEN_AMPT:'格林–安普特|Green-Ampt',MODIFIED_GREEN_AMPT:'修正格林–安普特|Modified Green-Ampt',CURVE_NUMBER:'曲线数|Curve number',
 DEPTH:'相对深度|Depth',ELEVATION:'绝对高程|Elevation',NONE:'无|None',PARTIAL:'部分|Partial',FULL:'完全|Full',
 SLOPE:'坡度|Slope',FROUDE:'弗劳德数|Froude',BOTH:'两者|Both',
 BC:'生物滞留池|Bioretention',RG:'雨水花园|Rain garden',GR:'绿色屋顶|Green roof',IT:'渗透沟|Infiltration trench',
 PP:'透水铺装|Permeable pavement',RB:'雨水桶|Rain barrel',VS:'植草沟|Vegetated swale',RD:'屋面断接|Roof disconnection',
 SURFACE:'表层|Surface',SOIL:'土壤|Soil',STORAGE:'蓄水|Storage',PAVEMENT:'铺装|Pavement',DRAIN:'排水|Drain',DRAINMAT:'排水垫层|Drain mat'
};
const nodes=['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS'],links=['CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'];
const catalogs=Object.keys(catalog);
const id=x=>upper(x).replace(/^"|"$/g,'');
function check(model,lang='zh'){
 const t=x=>tr(x,lang),issues=[],all=Object.fromEntries(catalogs.map(k=>[k,model.rows(k)]));
 const add=(s,i,msg)=>issues.push({section:s,index:i,message:(all[s]?.[i]?.[0]?all[s][i][0]+' · ':'')+msg});
 const keys=secs=>new Set(secs.flatMap(s=>all[s].map(r=>id(r[0]))));
 const n=keys(nodes),sub=keys(['SUBCATCHMENTS']),gage=keys(['RAINGAGES']),xs=keys(['XSECTIONS']),ts=keys(['TIMESERIES']),lid=keys(['LID_CONTROLS']);
 for(const sections of [nodes,links,['RAINGAGES'],['SUBCATCHMENTS'],['LANDUSES'],['POLLUTANTS'],['OPTIONS'],['AQUIFERS']]){
   const seen=new Set();
   for(const s of sections)all[s].forEach((r,i)=>{
     const key=id(r[0]);if(seen.has(key))add(s,i,t('编号或选项重复|Duplicate ID or option'));seen.add(key);
   });
 }
 const mins={SUBCATCHMENTS:8,SUBAREAS:7,INFILTRATION:['CURVE_NUMBER','GREEN_AMPT','MODIFIED_GREEN_AMPT'].includes(option(model,'INFILTRATION'))?4:5,JUNCTIONS:2,OUTFALLS:3,STORAGE:6,DIVIDERS:4,CONDUITS:7,PUMPS:3,WEIRS:6,ORIFICES:6,OUTLETS:6,XSECTIONS:6,RAINGAGES:6,TIMESERIES:3,LID_CONTROLS:2,LID_USAGE:8,COORDINATES:3,VERTICES:3,POLYGONS:3,SYMBOLS:3,OPTIONS:2};
 for(const s of catalogs)all[s].forEach((r,i)=>{
   const problem=msg=>add(s,i,t(msg));
   if(r.some(v=>(v.match(/"/g)||[]).length%2))problem('双引号未闭合|Unclosed quote');
   if(Object.hasOwn(mins,s)&&r.length<mins[s]){problem('缺少必要字段|Missing required fields');return}
   if(links.includes(s)){
     for(const end of [1,2])if(!n.has(id(r[end])))add(s,i,t('找不到节点|Unknown node')+' '+r[end]);
     if(id(r[1])===id(r[2]))problem('起终点相同|Identical endpoints');
     if(s==='CONDUITS'&&!(+r[3]>0&&+r[4]>0))problem('长度与糙率必须大于 0|Length and roughness must be positive');
     if(['CONDUITS','WEIRS','ORIFICES'].includes(s)&&!xs.has(id(r[0])))problem('缺少断面数据|Missing cross section');
   }
   if(s==='SUBCATCHMENTS'){
     if(!gage.has(id(r[1]))&&id(r[1])!=='*')problem('找不到雨量计|Unknown rain gage');
     if(!n.has(id(r[2]))&&!sub.has(id(r[2]))&&id(r[2])!=='*')problem('找不到出流去向|Unknown outlet');
     if(!(+r[3]>=0&&+r[5]>=0&&+r[6]>=0))problem('面积、宽度或坡度无效|Invalid area, width or slope');
     if(!(+r[4]>=0&&+r[4]<=100))problem('不透水率应在 0–100 之间|Imperviousness must be 0–100');
   }
   if(['SUBAREAS','INFILTRATION','LID_USAGE','GROUNDWATER','GWF','COVERAGES','LOADINGS'].includes(s)&&!sub.has(id(r[0])))problem('找不到汇水区|Unknown subcatchment');
   if(s==='RAINGAGES'&&upper(r[4])==='TIMESERIES'&&!ts.has(id(r[5])))problem('找不到时间序列|Unknown time series');
   if(s==='RAINGAGES'&&upper(r[4])==='FILE'&&r.length<8)problem('文件来源需要站号和单位|File source needs station ID and units');
   if(s==='LID_USAGE'&&!lid.has(id(r[1])))problem('未定义设施|Unknown LID control');
   if(['COORDINATES','VERTICES','POLYGONS','SYMBOLS'].includes(s)&&!r.slice(1,3).every(v=>Number.isFinite(+v)))problem('坐标无效|Invalid coordinates');
   if(['INFLOWS','DWF','RDII','TREATMENT'].includes(s)&&!n.has(id(r[0])))problem('找不到节点|Unknown node');
   if(s==='OPTIONS'&&['SURCHARGE_METHOD','RULE_STEP'].includes(upper(r[0])))problem('此选项需要较新引擎|This option requires a newer solver');
 });
 const val=k=>option(model,k);
 const time=k=>{const date=val(k+'_DATE').split('/').map(Number),h=val(k+'_TIME').split(':').map(Number);return Date.UTC(date[2],date[0]-1,date[1],h[0]||0,h[1]||0,h[2]||0)};
 if(time('END')<=time('START'))add('OPTIONS',all.OPTIONS.findIndex(x=>upper(x[0])==='END_DATE'),t('结束时刻须晚于开始时刻|End must be after start'));
 return issues;
}
const choices={
  OPTIONS:{0:opts.flatMap(g=>g[1].map(d=>d[0])).join(' ')},REPORT:{0:reportOpts.flatMap(g=>g[1].map(d=>d[0])).join(' ')},
  FILES:{0:'USE SAVE',1:'RAINFALL RUNOFF HOTSTART RDII INFLOWS OUTFLOWS'},
  RAINGAGES:{1:'INTENSITY VOLUME CUMULATIVE',4:'TIMESERIES FILE',5:'@TIMESERIES',7:'MM IN'},
  EVAPORATION:{0:'CONSTANT MONTHLY TIMESERIES TEMPERATURE FILE RECOVERY DRY_ONLY'},
  TEMPERATURE:{0:'TIMESERIES FILE WINDSPEED SNOWMELT ADC'},ADJUSTMENTS:{0:'TEMP EVAP RAIN CONDUCTIVITY'},SNOWPACKS:{1:'PLOWABLE IMPERV PERV REMOVAL'},
  SUBCATCHMENTS:{1:'@RAINGAGES',2:'@nodes @SUBCATCHMENTS',8:'@SNOWPACKS'},
  SUBAREAS:{0:'@SUBCATCHMENTS',6:'OUTLET IMPERV PERV'},INFILTRATION:{0:'@SUBCATCHMENTS'},
  LID_CONTROLS:{1:'BC RG GR IT PP RB VS RD SURFACE SOIL STORAGE PAVEMENT DRAIN DRAINMAT'},
  LID_USAGE:{0:'@SUBCATCHMENTS',1:'@LID_CONTROLS',7:'1 0',9:'@nodes @SUBCATCHMENTS'},
  GROUNDWATER:{0:'@SUBCATCHMENTS',1:'@AQUIFERS',2:'@nodes'},GWF:{0:'@SUBCATCHMENTS',1:'LATERAL DEEP'},
  OUTFALLS:{2:'FREE NORMAL FIXED TIDAL TIMESERIES'},DIVIDERS:{2:'@links',3:'OVERFLOW CUTOFF TABULAR WEIR'},
  STORAGE:{4:'FUNCTIONAL TABULAR'},CONDUITS:{1:'@nodes',2:'@nodes'},
  XSECTIONS:{0:'@links',1:'CIRCULAR FILLED_CIRCULAR RECT_CLOSED RECT_OPEN TRAPEZOIDAL TRIANGULAR PARABOLIC POWER RECT_TRIANGULAR RECT_ROUND MODBASKETHANDLE HORIZ_ELLIPSE VERT_ELLIPSE ARCH EGG HORSESHOE GOTHIC CATENARY SEMIELLIPTICAL BASKETHANDLE SEMICIRCULAR IRREGULAR CUSTOM FORCE_MAIN DUMMY'},
  LOSSES:{0:'@CONDUITS',4:yesNo},PUMPS:{1:'@nodes',2:'@nodes',3:'@CURVES *',4:'ON OFF'},
  ORIFICES:{1:'@nodes',2:'@nodes',3:'SIDE BOTTOM',6:yesNo},WEIRS:{1:'@nodes',2:'@nodes',3:'TRANSVERSE SIDEFLOW V-NOTCH TRAPEZOIDAL ROADWAY',6:yesNo,9:yesNo,11:'PAVED GRAVEL'},
  OUTLETS:{1:'@nodes',2:'@nodes',4:'FUNCTIONAL/DEPTH FUNCTIONAL/HEAD TABULAR/DEPTH TABULAR/HEAD'},
  CONTROLS:{0:'RULE IF THEN AND OR ELSE PRIORITY'},TRANSECTS:{0:'NC X1 GR'},
  INFLOWS:{0:'@nodes',1:'FLOW @POLLUTANTS',2:'@TIMESERIES',3:'FLOW CONCEN MASS',7:'@PATTERNS'},
  DWF:{0:'@nodes',1:'FLOW @POLLUTANTS',3:'@PATTERNS',4:'@PATTERNS',5:'@PATTERNS',6:'@PATTERNS'},
  PATTERNS:{1:'MONTHLY DAILY HOURLY WEEKEND'},RDII:{0:'@nodes',1:'@HYDROGRAPHS'},HYDROGRAPHS:{1:'@RAINGAGES ALL JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC',2:'SHORT MEDIUM LONG'},
  CURVES:{1:'STORAGE DIVERSION TIDAL RATING CONTROL SHAPE PUMP1 PUMP2 PUMP3 PUMP4'},
  POLLUTANTS:{1:'MG/L UG/L #/L',6:yesNo,7:'@POLLUTANTS *'},
  COVERAGES:{0:'@SUBCATCHMENTS',1:'@LANDUSES'},LOADINGS:{0:'@SUBCATCHMENTS',1:'@POLLUTANTS'},
  BUILDUP:{0:'@LANDUSES',1:'@POLLUTANTS',2:'NONE POW EXP SAT EXT',6:'AREA CURB'},
  WASHOFF:{0:'@LANDUSES',1:'@POLLUTANTS',2:'NONE EXP RC EMC'},TREATMENT:{0:'@nodes',1:'@POLLUTANTS'},
  MAP:{0:'DIMENSIONS UNITS'},COORDINATES:{0:'@nodes'},VERTICES:{0:'@links'},POLYGONS:{0:'@SUBCATCHMENTS'},
  SYMBOLS:{0:'@RAINGAGES'},LABELS:{3:'@nodes'},TAGS:{0:'NODE LINK SUBCATCH GAGE'},PROFILES:{1:'@links'}
};
const help={
  TITLE:'标题和说明会出现在运行报告中。最多三行。|The first three lines appear in the run report.',
  REPORT:'输出范围可填 ALL、NONE 或空格分隔的对象编号。|For each output group enter ALL, NONE, or space-separated object IDs.',
  OPTIONS:'空白项使用引擎默认值。变更单位或入渗方法后，请同步调整模型数据。|Blank entries use solver defaults. After changing units or infiltration, update the model values.',
  TIMESERIES:'每行填序列名、可选日期、时间、数值。日期用 MM/DD/YYYY，时间可用 hh:mm 或经过小时。|Enter a series ID, optional MM/DD/YYYY, time (hh:mm or elapsed hours) and value.',
  RAINGAGES:'INTENSITY 表示每小时强度，VOLUME 为时段雨量，CUMULATIVE 为累计雨量。|INTENSITY is a rate per hour. VOLUME is a depth per interval. CUMULATIVE is a running depth.',
  SUBCATCHMENTS:'公制面积用公顷、长度用米，英制面积用英亩、长度用英尺。坡度填写百分数。|Use hectares and metres for SI, acres and feet for US. Enter slope as a percent.',
  LID_CONTROLS:'先定义设施名和类型，再用同一名称添加各层。点选单元格查看该层参数。|Set an ID and type, then add layers with the same ID. Select any cell to see its layer parameters.',
  LID_USAGE:'单体面积使用 m² 或 ft²。流入透水区填 1 或 0。无报告文件时用 * 占位。|Unit area is in m² or ft². Use 1 or 0 for routing to pervious land and * for no report file.',
  CURVES:'每条曲线首行填名称、类型、X、Y。后续行可省略类型。|Enter name, type, X and Y on the first row. The type can be omitted on later rows.',
  CONTROLS:'按 RULE、IF、THEN、ELSE、PRIORITY 的顺序逐行编写规则。|Write rules line by line with RULE, IF, THEN, ELSE and PRIORITY.',
  CONDUITS:'每条管渠都需在断面形状中设置同名断面。|Define a cross section with the same ID for each conduit.',
  XSECTIONS:'圆形管填写直径，矩形管填写高、宽。未使用的尺寸填 0。|Enter diameter for circular sections, height and width for rectangles. Fill unused dimensions with 0.',
  OUTFALLS:'FREE 与 NORMAL 不填水位，止回阀紧跟类型。其他类型先填水位或曲线、序列名。|For FREE or NORMAL put the gate after the type. Other types require a stage or reference first.',
  FILES:'USE 读取外部文件，SAVE 写出文件。含空格的路径请加双引号。|USE reads a file and SAVE writes one. Enclose paths containing spaces in double quotes.'
};


// Small preview of *input* pairs, independent of computed results.
function points(rows,series,times){
  const pts=[];let day=0;
  for(const row of rows){
    if(id(row[0])!==id(series)||upper(row[1])==='FILE')continue;
    let k=1;
    if(!times&&!Number.isFinite(+row[k]))k++;
    while(k<row.length-1){
      if(times&&row[k].includes('/')){
        const [m,d,y]=row[k++].split('/').map(Number);
        day=Date.UTC(y,m-1,d)/36e5;
      }
      let x=row[k++],y=+row[k++],label=x;
      if(!x)break;
      if(times){
        const [h,min,sec]=x.split(':').map(Number);x=day+h+(min||0)/60+(sec||0)/3600;
      }else x=+x;
      if(Number.isFinite(x)&&Number.isFinite(y))pts.push({x,y,label});
    }
  }
  return pts;
}
function plot(rows,series,times,t){
 const xy=points(rows,series,times);
 if(!xy.length)return '<span>'+t('当前序列无内嵌数值|No inline samples in this series')+'</span>';
 let lo=Infinity,hi=-Infinity,min=Infinity,max=-Infinity;
 for(const p of xy){lo=Math.min(lo,p.x);hi=Math.max(hi,p.x);min=Math.min(min,p.y);max=Math.max(max,p.y)}
 const x=p=>(12+(p.x-lo)/(hi-lo||1)*716).toFixed(2);
 const y=p=>(68-(p.y-min)/(max-min||1)*58).toFixed(2);
 const line=xy.filter((p,i)=>!(i%Math.ceil(xy.length/2500))||i===xy.length-1);
 const d=line.map(p=>x(p)+','+y(p)).join(' ');
 const circles=line.length>100?'':line.map(p=>'<circle cx="'+x(p)+'" cy="'+y(p)+'" r="3.1"><title>'+esc(p.label)+' · '+p.y+'</title></circle>').join('');
 return '<div class="ie-plot"><svg viewBox="0 0 740 78" preserveAspectRatio="none"><path d="M12 10H728 M12 39H728 M12 68H728" stroke="#dce7ea" fill="none"/><polyline points="'+d+'" stroke="#087e78" fill="none" stroke-width="2" vector-effect="non-scaling-stroke"/>'+circles+'</svg><div><span>'+esc(xy[0].label)+'</span><span>'+esc(xy.at(-1).label)+'</span></div></div><div><small>'+t('最小值|Min')+'</small><b>'+min+'</b><small>'+t('最大值|Max')+'</small><b>'+max+'</b></div>';
}
const paths={
 plus:'M12 5v14M5 12h14',minus:'M5 12h14',
 search:'M10 3a7 7 0 1 0 .01 0M15 15l6 6',
 check:'M12 2L3 6v6c0 4 4 8 9 10 5-2 9-6 9-10V6L12 2zM8 12l3 3 5-6',
 code:'M8 5l-6 7 6 7m8-14 6 7-6 7M14 3l-4 18',
 copy:'M9 9h11v12H9zM15 6V3H4v12h2',
 del:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 insert:'M5 4h14v5H5zM4 16h16M12 12v8',
 left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',
 upload:'M12 15V3M6 9l6-6 6 6M4 15v5h16v-5',
 download:'M12 3v12M6 9l6 6 6-6M4 15v5h16v-5',
 table:'M3 4h18v16H3zM3 10h18M3 15h18M9 4v16',
 tune:'M4 6h7m4 0h5M4 12h2m4 0h10M4 18h9m4 0h3M11 4v4h4V4zm-5 6v4h4v-4zm7 6v4h4v-4z',
 close:'M6 6l12 12M6 18L18 6'
};
const icon=k=>'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
function mount(root,{model,lang='zh',section='OPTIONS',onChange=()=>{},index=-1,onSection=()=>{},api}){
 const t=x=>tr(x,lang),n=s=>name(s,lang), attr=esc;
 root.innerHTML='<div class="ie"><div class="ie-side"><div class="ie-filter">'+icon('search')+'<input type="search" placeholder="'+t('查找区段或关键字|Find a section or key')+'"></div><label class="ie-toggle"><input type="checkbox"> '+t('只看已有数据|Hide empty sections')+'</label><div class="ie-nav"></div></div><div class="ie-right"><div class="ie-top"></div><div class="ie-page"></div></div></div>';
 const el=root.querySelector('.ie'),find=s=>el.querySelector(s),many=s=>el.querySelectorAll(s);
 window.Inp.command=command;
 const nav=find('.ie-nav'),top=find('.ie-top'),page=find('.ie-page');
 const btn=(action,label,ico='',cl='',extra='')=>'<button type="button" class="'+cl+'" data-do="'+action+'" '+extra+' title="'+attr(t(label))+'">'+(ico?icon(ico):'')+'<span>'+esc(t(label))+'</span></button>';
 let s=sec(section)||'OPTIONS', targeted=index, lastSec=s==='!'||s==='*'?'OPTIONS':s, showGrid=false,
     rows=[],pageN=0,query='',series='',selected=-1,pageSize=80,tabCols=0,hideBlank=false,visible=[];
 const formable=()=>s==='OPTIONS'||s==='REPORT';
 const isSeries=()=>s==='TIMESERIES'||s==='CURVES';
 const title=()=>s==='!'?t('模型检查|Model check'):s==='*'?t('INP 原文|INP source'):n(s);
 const keyLabel=()=>s==='!'||s==='*'?'':'<code>['+esc(s)+']</code>';
 const sectional=()=>!(s==='!'||s==='*');
 const navItems=()=>{
   const q=upper(find('.ie-filter input').value);
   const list=groups.map(([g,keys])=>[g,keys.split(' ')]);
   list.push(['其他区段|Other sections',model.sections().filter(k=>!catalog[k])]);
   nav.innerHTML=list.map(([group,keys])=>{
    const children=keys.map(k=>{
      const count=model.count(k);
      if(hideBlank&&!count&&k!==s)return '';
      if(q&&!upper([group,k,catalog[k]?.en,catalog[k]?.zh,...(k==='OPTIONS'?opts.flatMap(g=>g[1].flat()):[])].join(' ')).includes(q))return '';
      return '<button type="button" data-section="'+attr(k)+'" class="'+(s===k?'ie-active':'')+'" title="['+attr(k)+']"><span>'+esc(n(k))+'</span><small>'+count+'</small></button>';
    }).join('');
    return children?'<div class="ie-group">'+esc(t(group))+'</div>'+children:'';
   }).join('')||'<p>'+t('无匹配项|No match')+'</p>';
 };
 function activeCount(){
   const count=find('.ie-active small');if(count)count.textContent=String(model.count(s));
 }
 function announce(){
   onChange(model.text());
   activeCount();
 }
 function persist(){
   // A quoted empty token preserves subsequent columns while a field is being edited.
   // Blank draft rows are held only in this grid until they contain data.
   const normalized=[];
   for(const r of rows){
     if(!r.some(v=>String(v??'').trim()))continue;
     const line=r.map(v=>String(v??'').trim());while(line.length&&!line.at(-1))line.pop();
     for(let i=0;i<line.length;i++)if(!line[i])line[i]='""';
     Object.defineProperty(line,orig,{value:r[orig]});normalized.push(line);
   }
   model.setRows(s,normalized);
   announce();
 }
 // Range actions use row IDs in the displayed order. A refreshed filter invalidates the range.
 let showRange=null;
 function command(action='menu'){
   if(!el.isConnected||el.querySelector('dialog[open]'))return false;
   if(!find('.ie-table'))goto(sectional()?s:lastSec,-1,true);
   if(!showRange)return false;
   return showRange(action);
 }
 function rangeTools(box,ids,cols,tail,colLabel,pasteCells){
   let origin=null,corner=null,drag=null,focusLock=false;
   const cell=(i,j)=>box.querySelector('input[data-r="'+i+'"][data-c="'+j+'"]');
   const loc=el=>[+el.dataset.r,+el.dataset.c];
   const inCell=x=>x.closest?.('input[data-r]');
   const heading=find('.ie-context');
   const actions=[
     ['cut','剪切|Cut','Ctrl+X'],['copy','复制|Copy','Ctrl+C'],['paste','粘贴覆盖|Paste over','Ctrl+V'],
     ['insert','插入粘贴行|Insert pasted rows',''],['insertRow','在上方插入空行|Insert blank row above',''],['remove','删除所选行|Delete selected rows',''],
     ['shift','插入单元格 · 右移|Insert cells · shift right','']
   ];
   function bounds(){
     if(!origin||!corner)return null;
     const lo=Math.min(origin[1],corner[1]),hi=Math.max(origin[1],corner[1]);
     const a=ids.indexOf(origin[0]),b=ids.indexOf(corner[0]);
     if(a<0||b<0)return null;
     const list=ids.slice(Math.min(a,b),Math.max(a,b)+1);
     const first=list[0],label='R'+(first+1)+' C'+(lo+1)+' · '+list.length+' × '+(hi-lo+1);
     return {lo,hi,list,first,label,multi:list.length>1||hi!==lo};
   }
   function mark(to,extend=false,focus=false){
     if(!origin||!extend)origin=to;
     corner=to;
     const a=bounds();if(!a)return;
     const chosen=new Set(a.list);
     for(const x of box.querySelectorAll('input[data-r]'))x.parentElement.classList.toggle('ie-box7',chosen.has(+x.dataset.r)&&x.dataset.c>=a.lo&&x.dataset.c<=a.hi);
     selected=to[0];
     if(focus){
       focusLock=true;const inp=cell(...to);inp.focus();inp.setSelectionRange(0,0);focusLock=false;
     }
     if(a.multi)heading.textContent=a.label;
     else heading.textContent=(to[0]+1)+' · '+colLabel(...to)+(s==='LID_CONTROLS'&&descriptions[upper(rows[to[0]][1])]?' · '+t(descriptions[upper(rows[to[0]][1])]):'');
   }
   function text(a){
     return a.list.map(i=>Array.from({length:a.hi-a.lo+1},(_,j)=>{
       const k=a.lo+j;
       return tail===k?rows[i].slice(k).join(' '):String(rows[i][k]??'');
     }).join('\t')).join('\r\n');
   }
   function still(rev,body){
     return el.isConnected&&box.isConnected&&box.querySelector('tbody')===body&&model.text()===rev&&rangeCurrent();
   }
   function clearRange(a){
     for(const i of a.list){
       const r=rows[i];
       for(let j=a.lo;j<=a.hi&&j<r.length;j++)if(j===tail){r.splice(j);break}else r[j]='';
       while(r.length&&r.at(-1)==='')r.pop();
     }
     persist();grid();
   }
   function confirmChange(a,label,desc,work){
     const rev=model.text(),body=box.querySelector('tbody');
     const chosen=a.list.map(i=>String(i+1)).join(', ');
     modal(label,'<p>'+esc(a.label)+' · '+esc(n(s))+'</p><p>'+esc(t(desc))+'</p><small>'+esc(t('原行号|Source rows'))+' '+esc(chosen)+'</small><pre>'+esc(text(a))+'</pre>',
       ()=>{if(!still(rev,body))return t('筛选或数据已变化，请取消重试。|Filter or model changed. Cancel and try again.');work()},label);
   }
   function clipboard(a,cut){
     const data=text(a);
     if(!data.trim())return tableWarning(t('选区为空。|Empty range.'),true);
     const rev=model.text(),body=box.querySelector('tbody');
     const finish=()=>{
       if(!still(rev,body))return;
       if(!cut){heading.textContent=t('已复制 |Copied ')+a.label;return}
       confirmChange(a,'清空已复制的单元格|Clear copied cells','内容已复制。中间空格以空引号占位，整行清空会移除该记录，请核对关联对象。|Copied. Interior blanks use empty quotes. A fully cleared record is removed. Review related objects.',()=>clearRange(a));
     };
     const fallback=()=>{
       if(!still(rev,body))return;
       const dialog=modal('手动复制|Copy manually','<p>'+esc(t('剪贴板不可用。选区保持不变，请按 Ctrl+C 手动复制。|Clipboard unavailable. No cells cleared. Use Ctrl+C to copy.'))+'</p><textarea readonly>'+esc(data)+'</textarea>',()=>{},'完成|Done');
       const target=dialog.querySelector('textarea');target.focus();target.select();
     };
     try{
       if(window.pywebview?.api&&typeof api==='function'){api('pro7',{op:'copyText',value:data}).then(finish,fallback);return}
       if(navigator.clipboard?.writeText){navigator.clipboard.writeText(data).then(finish,fallback);return}
     }catch{}
     let copied=false;
     const ghost=document.createElement('textarea');ghost.value=data;ghost.className='ie-ghost7';el.append(ghost);
     try{ghost.select();copied=document.execCommand('copy')}catch{}finally{ghost.remove()}
     if(copied)finish();else fallback();
   }
   function pasteInto(a){
     const body=box.querySelector('tbody'),rev=model.text();
     const dialog=modal('粘贴覆盖|Paste over','<p>'+esc(n(s)+' · '+a.label)+'</p><p>'+esc(t('从选区左上角覆盖现有行，列之间用制表符。按 Ctrl+V 粘贴，追加整行请用“导入或粘贴”。|Paste with Ctrl+V from the top left, using tabs between columns. Use Import or paste to append whole rows.'))+'</p><textarea spellcheck="false"></textarea>',
       d=>{
         if(!still(rev,body))return t('数据已变化，请取消重试。|Data changed. Cancel and try again.');
         const v=d.querySelector('textarea').value;
         if(!v.trim())return t('请先粘贴内容。|Paste some values first.');
         return pasteCells(v,a.first,a.lo,true);
       },'覆盖|Replace');
     dialog.querySelector('textarea').focus();
   }
   function apply(action,a){
     if(!rangeCurrent())return;
     if(action==='insertRow'){
       query='';targeted=a?.first??rows.length;
       rows.splice(targeted,0,[]);grid();return;
     }
     if(action==='insert'&&(!rows.length||a)){
       const first=a?.first??0,lo=a?.lo??0,body=box.querySelector('tbody'),rev=model.text();
       const d=modal('插入粘贴行|Insert pasted rows','<p>'+esc(n(s))+' · R'+(first+1)+' C'+(lo+1)+'</p><p>'+
         esc(t('按 Ctrl+V 粘贴制表符分列的数据。每一行都会在目标行上方插入整行，从目标列填入。确认后清空筛选，原行不覆盖。|Use Ctrl+V to paste tab-separated data. Each line inserts one new row above the target, starting at the chosen column. This clears the filter and keeps existing records.'))+'</p>'+
         (lo?'<p>'+esc(t('左侧未填的字段用空引号暂占。请立即补全，包括对象编号。|The fields on the left use temporary empty quotes. Complete them, including the ID.'))+'</p>':'')+
         '<textarea spellcheck="false" aria-label="'+t('粘贴数据|Paste data')+'"></textarea>',dialog=>{
          if(!still(rev,body))return t('数据已变化，请取消重试。|Data changed. Cancel and try again.');
          const msg=pasteCells(dialog.querySelector('textarea').value,first,lo,true,false,true);
          if(!msg)dialog._cell=find('input[data-r="'+first+'"][data-c="'+lo+'"]');
          return msg;
         },'插入新行|Insert new rows');
       d.querySelector('textarea').focus();return;
     }
     if(!a){if(action==='paste')paste();return}
     if(action==='cut'||action==='copy')return clipboard(a,action==='cut');
     if(action==='paste')return pasteInto(a);
     if(action==='remove')return confirmChange(a,'删除所选行|Delete selected rows','将移除包含选区的整条记录。其他区段的引用不变。|Entire selected records will be removed. References in other sections remain unchanged.',()=>{
       for(const i of a.list.slice().reverse())rows.splice(i,1);
       persist();grid();
     });
     if(action==='shift'){
       const width=a.hi-a.lo+1;
       if(tail!=null||a.list.some(i=>a.lo>=rows[i].length)){
         tableWarning(t('此处不能右移。请在已有的独立字段前插入，或使用插入行。|Insert before existing separate fields or add a row instead.'),true);return
       }
       return confirmChange(a,'插入单元格|Insert cells','各行从选区左端起向右移动选区宽度，空引号暂时占位。请填写新值并核对字段位置。|Shift fields right by the selected width. Replace the temporary empty quotes and check column positions.',()=>{
         for(const i of a.list)rows[i].splice(a.lo,0,...Array(width).fill(''));
         persist();query='';targeted=a.first;grid();
         const x=find('[data-r="'+a.first+'"][data-c="'+a.lo+'"]');
         if(x){markAfterDialog(x);}
       });
     }
   }
   function markAfterDialog(x){
     // The model is rebuilt before the confirming modal closes. Record the
     // anchor now and ask the modal to restore actual keyboard focus.
     const d=find('.ie-modal[open]');
     if(d)d._cell=x;else x.focus();
   }
   function menu(action='menu',evt=null){
     if(!rangeCurrent())return false;
     if(!bounds()&&ids.length)mark([ids[0],0],false,true);
     const a=bounds(),d=document.createElement('dialog');d.className='ie-pop7';
     d.setAttribute('aria-label',t('表格编辑|Grid edit'));
     d.innerHTML='<div><b>'+esc(a?a.label:t('空表|Empty table'))+'</b><button type="button" data-close aria-label="'+t('关闭|Close')+'">×</button></div>'+
       actions.map(([key,label,hot])=>{
         const disabled=!a&&!['paste','insertRow'].includes(key)&&!(key==='insert'&&!rows.length)||key==='shift'&&tail!=null;
         return '<button type="button" data-command="'+key+'" '+(disabled?'disabled':'')+'><span>'+esc(t(label))+'</span><small>'+hot+'</small></button>';
       }).join('')+'<p>'+esc(t('按住 Shift 选取矩形，或用鼠标从一格拖至另一格。|Shift-select a rectangle or drag across cells.'))+'</p>';
     const anchor=a?cell(a.first,a.lo):box;
     const pos=anchor.getBoundingClientRect();
     el.append(d);d.showModal();
     d.style.left=Math.max(6,Math.min(evt?.clientX||pos.left,window.innerWidth-d.offsetWidth-8))+'px';
     d.style.top=Math.max(6,Math.min(evt?.clientY||pos.bottom,window.innerHeight-d.offsetHeight-8))+'px';
     const available=Array.from(d.querySelectorAll('[data-command]:enabled'));
     (available.find(x=>x.dataset.command===action)||available[0])?.focus();
     const close=()=>{d.close();d.remove()};
     d.oncancel=e=>{e.preventDefault();close()};
     d.onclick=e=>{
       const b=e.target.closest('button');if(!b&&e.target!==d)return;
       close();if(b?.dataset.command)apply(b.dataset.command,a);
     };
     d.onkeydown=e=>{
       if(!['ArrowUp','ArrowDown'].includes(e.key))return;
       e.preventDefault();available[(available.indexOf(document.activeElement)+(e.key==='ArrowUp'?-1:1)+available.length)%available.length]?.focus();
     };
     return true;
   }
   showRange=menu;
   box.querySelector('table').addEventListener('focusin',e=>{const x=inCell(e.target);if(!x||focusLock)return;
     const a=bounds();if(a?.multi&&a.list.includes(+x.dataset.r)&&+x.dataset.c>=a.lo&&+x.dataset.c<=a.hi)return;
     mark(loc(x))
   });
   box.onpointerdown=e=>{
     const x=inCell(e.target);if(!x||e.button!==0)return;
     if(e.shiftKey){e.preventDefault();mark(loc(x),true,true)}
     else mark(loc(x));
     drag={id:e.pointerId,to:x}
   };
   box.onpointerover=e=>{
     const x=inCell(e.target);
     if(!drag||e.pointerId!==drag.id||!(e.buttons&1)||!x||x===drag.to)return;
     drag.to=x;mark(loc(x),true,true);
   };
   box.onpointerup=box.onpointercancel=()=>{drag=null};
   box.querySelector('table').onclick=e=>{
     const h=e.target.closest('th');
     if(!h||h.classList.contains('ie-actions')||!ids.length)return;
     const tr=h.closest('tr'),i=tr.querySelector('[data-r]'),c=h.cellIndex-1;
     origin=i?[+i.dataset.r,0]:[ids[0],Math.max(c,0)];
     mark(i?[+i.dataset.r,cols-1]:[ids.at(-1),c<0?cols-1:c],true,true);
   };
   box.oncontextmenu=e=>{
     const x=inCell(e.target);
     if(!x||e.shiftKey)return;
     e.preventDefault();const a=bounds(),[i,j]=loc(x);
     if(!a||!a.list.includes(i)||j<a.lo||j>a.hi)mark([i,j],false,true);
     menu('menu',e)
   };
   box.oncopy=box.oncut=e=>{
     const x=inCell(e.target),a=bounds();
     if(!x||!a||!e.clipboardData||!a.multi&&x.selectionStart!==x.selectionEnd)return;
     e.preventDefault();if(!rangeCurrent())return;
     const data=text(a);if(!data.trim())return;
     e.clipboardData.setData('text/plain',data);
     if(e.type==='cut')confirmChange(a,'清空已复制的单元格|Clear copied cells','请先核对剪贴板。清空整行会移除该记录。|Check your clipboard first. Clearing a whole record removes it.',()=>clearRange(a));
   };
   return {
    select(e){const x=inCell(e.target);if(x&&bounds()?.multi)mark(loc(x))},
    paste(e){const a=bounds();if(!a?.multi)return false;
      e.preventDefault();if(rangeCurrent())pasteCells(e.clipboardData.getData('text/plain'),a.first,a.lo,false);return true},
    key(e){
      if(e.isComposing)return false;
      if(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10'){e.preventDefault();menu();return true}
      const a=bounds();
      if(e.key==='Escape'&&a){mark(loc(e.target));return true}
      const step={ArrowUp:[-1,0],ArrowDown:[1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[e.key];
      if(!step||!e.shiftKey||e.ctrlKey||e.altKey)return false;
      e.preventDefault();
      const [i,j]=corner||loc(e.target),z=ids.indexOf(i);
      mark([ids[Math.max(0,Math.min(ids.length-1,z+step[0]))],Math.max(0,Math.min(cols-1,j+step[1]))],true,true);
      return true;
    }
   };
 }
 function header(){
   const toggle=formable()?btn('toggle',showGrid?'表单|Form':'表格|Table',showGrid?'tune':'table'):'';
   top.innerHTML='<div><strong>'+esc(title())+'</strong>'+keyLabel()+'</div><div>'+toggle+(sectional()?'':btn('back','返回数据|Back to data','left'))+(s==='*'?'':btn('raw','INP 原文|INP source','code'))+(s==='!'?'':btn('check','检查模型|Check model','check'))+'</div>';
 }
 function goto(k,idx=-1,grid=false){
   s=sec(k);if(sectional())lastSec=s;
   pageN=0;query='';series='';selected=-1;showGrid=grid;targeted=idx;tabCols=0;
   onSection(s);render();
 }
 function render(){
   showRange=null;
   header();navItems();
   const active=find('.ie-active');
   if(active&&(active.offsetTop<nav.scrollTop||active.offsetTop+active.offsetHeight>nav.scrollTop+nav.clientHeight))active.scrollIntoView({block:'nearest'});
   page.scrollTop=0;
   if(s==='*'){sourceMode();return}
   if(s==='!'){validateMode();return}
   rows=model.rows(s);
   if(formable()&&!showGrid){form();return}
   grid();
 }
 function sourceMode(){
   page.innerHTML='<div class="ie-bar"><div class="ie-filter">'+icon('search')+'<input class="ie-find" type="search" placeholder="'+t('查找文本|Find text')+'"></div>'+btn('prevMatch','上一个|Previous','left','ie-small')+btn('nextMatch','下一个|Next','right','ie-small')+'<small class="ie-match"></small><span class="ie-flex"></span><small class="ie-loc"></small></div><div class="ie-source"><div></div><textarea autocorrect="off" autocomplete="off" spellcheck="false" wrap="off"></textarea></div>';
   const area=find('.ie-source textarea'),ln=find('.ie-source div'), locate=find('.ie-loc'), q=find('.ie-find');
   area.value=model.text();
   let num=0;
   function update(){
     const lines=area.value.split('\n');
     if(num!==lines.length){num=lines.length;ln.textContent=Array.from({length:num},(_,i)=>i+1).join('\n')}
     const row=area.value.slice(0,area.selectionStart).split('\n').length;
     locate.textContent=t('行|Line')+' '+row+' / '+num;
   }
   area.oninput=()=>{model.replace(area.value.replaceAll('\n',model.eol));announce();update();navItems()};
   area.onscroll=()=>{ln.scrollTop=area.scrollTop};
   area.onkeyup=area.onclick=area.onselect=update;
   function jump(i,len){
     const row=area.value.slice(0,i).split('\n').length;
     area.focus();area.setSelectionRange(i,i+len);
     area.scrollTop=Math.max(0,(row-3)*22);
     update();
   }
   const badge=find('.ie-match');
   badge.setAttribute('role','status');
   let matches=[],hit=-1,term='';
   function paintHit(){
     area.parentNode.style.setProperty('--ie-hit',hit<0?'-70px':(12+hit*22-area.scrollTop)+'px');
   }
   function clearFind(){term='';matches=[];hit=-1;badge.textContent='';paintHit()}
   q.oninput=clearFind;
   area.addEventListener('input',clearFind);
   area.addEventListener('scroll',paintHit);
   function search(dir){
     if(!q.value){clearFind();return}
     if(term!==q.value){
       term=q.value;matches=[];
       const escaped=term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
       for(const m of area.value.matchAll(new RegExp(escaped,'gi')))matches.push(m.index);
     }
     if(!matches.length){badge.textContent=t('未找到|No match');return}
     let i=dir>0?matches.findIndex(v=>v>=area.selectionEnd):matches.length-1;
     if(dir<0)while(i>=0&&matches[i]>=area.selectionStart)i--;
     if(i<0)i=dir>0?0:matches.length-1;
     const pos=matches[i];jump(pos,term.length);
     hit=area.value.slice(0,pos).split('\n').length-1;
     badge.textContent=(i+1)+' / '+matches.length;
     paintHit();
   }
   find('[data-do=prevMatch]').onclick=()=>search(-1);find('[data-do=nextMatch]').onclick=()=>search(1);
   // Enter belongs to the search field, even when search focuses a match.
   q.onkeydown=e=>{
     if(e.key!=='Enter'||e.ctrlKey||e.isComposing||e.keyCode===229)return;
     e.preventDefault();
     search(e.shiftKey?-1:1);
     q.focus({preventScroll:true});
   };
   update();
   if(targeted>0){const before=area.value.split('\n').slice(0,targeted-1).join('\n');jump(before.length+(before.length?1:0),0)}
   else {const i=area.value.toUpperCase().indexOf('['+lastSec+']');if(i>=0)jump(i,lastSec.length+2)}
 }
 function validateMode(){
   const issues=check(model,lang);
   page.innerHTML='<div class="ie-scroll"><div class="ie-validation"><b>'+esc(issues.length?t('建议检查以下项目|Review these items')+' · '+issues.length:t('未发现常见输入问题|No common input issues found'))+'</b><p>'+t('检查重复编号、常用字段、连通引用和部分参数。完整校验请运行模拟并查看引擎报告。|Checks duplicate IDs, required fields, references and selected ranges. Run the simulation for the full solver report.')+'</p>'+issues.map((p,i)=>'<button data-issue="'+i+'"><span>'+esc(n(p.section))+' · '+(p.index+1)+'</span><span>'+esc(p.message)+'</span>'+icon('right')+'</button>').join('')+'</div></div>';
   many('[data-issue]').forEach(b=>b.onclick=()=>{const x=issues[+b.dataset.issue];goto(x.section,x.index,true)});
 }
 function form(){
   const groups=s==='OPTIONS'?opts:reportOpts;
   const val=k=>rows.filter(v=>upper(v[0])===k).at(-1)?.slice(1).join(' ')||'';
   const label=v=>descriptions[v]?v+' · '+t(descriptions[v]):v;
   const sel=(k,p,x,v)=>{
     const arr=x.split(' ');
     if(v&&!arr.includes(upper(v)))arr.unshift(v);
     return '<select aria-label="'+attr(t(p))+'" data-opt="'+k+'"><option value="">'+t('引擎默认|Solver default')+'</option>'+arr.map(a=>'<option value="'+attr(a)+'" '+(upper(a)===upper(v)?'selected':'')+'>'+esc(label(a))+'</option>').join('')+'</select>';
   };
   const options=groups.map(([g,entries])=>'<div class="ie-optgroup"><h3>'+esc(t(g))+'</h3><div>'+entries.map(([k,p,x,placeholder])=>{
     const v=val(k);
     return '<label><div>'+esc(t(p))+'<small>'+k+'</small></div>'+(x?sel(k,p,x,v):
      '<input aria-label="'+attr(t(p))+'" data-opt="'+k+'" value="'+attr(v)+'" placeholder="'+attr(placeholder||(s==='REPORT'?'ALL / NONE / ID …':t('引擎默认|Solver default')))+'" '+(s==='REPORT'?'list="ie-output"':'')+'>')+'</label>';
   }).join('')+'</div></div>').join('');
   page.innerHTML='<div class="ie-help">'+esc(t(help[s]))+'</div><div class="ie-scroll"><div class="ie-forms">'+options+'</div></div><datalist id="ie-output"><option>ALL</option><option>NONE</option></datalist>';
   many('[data-opt]').forEach(e=>{
    e.oninput=()=>{
     const k=e.dataset.opt,v=e.value.trim();
     const i=rows.findLastIndex(row=>upper(row[0])===k);
     if(!v)rows=rows.filter(row=>upper(row[0])!==k);
     else {
       const vals=k==='TEMPDIR'&&v.includes(' ')&&!v.startsWith('"')?['"'+v+'"']:scan(v).tokens;
       if(i<0)rows.push([k,...vals]);else rows[i].splice(1,Infinity,...vals);
     }
     persist();
    };
   });
 }
 function grid(){
   const isLid=s==='LID_CONTROLS';
   const summary=help[s]?t(help[s]):s==='INFILTRATION'?t('当前入渗方法|Current method')+' · '+(option(model,'INFILTRATION')||'HORTON'):t('单击单元格直接编辑。跨列粘贴可用制表符分隔，行末可添加字段。|Click a cell to edit. Paste tab-separated cells or add extra columns as needed.');
   page.innerHTML='<div class="ie-help">'+esc(summary)+'</div><div class="ie-bar"><div class="ie-filter">'+icon('search')+'<input class="ie-query" type="search" value="'+attr(query)+'" placeholder="'+t('筛选当前数据|Filter records')+'"></div><span class="ie-flex"></span>'+
    (window.Flow7&&Flow7.linked(s)!=='data:'+s?btn('form7','图形编辑|Form','tune'):'')+(isLid?btn('templates','设施模板|LID templates','tune'):'')+
    (rows.length?btn('bulk','批量修改|Batch edit','tune'):'')+btn('paste',api?'导入或粘贴|Import or paste':'批量粘贴|Paste rows','upload')+btn('add','新增行|Add row','plus','ie-primary')+'</div>'+
    (isSeries()&&rows.length?'<div class="ie-preview"><div class="ie-series"></div><div class="ie-chart"></div></div>':'')+
    '<div class="ie-table"></div><div class="ie-foot"></div>';
   find('.ie-query').oninput=e=>{query=e.target.value;pageN=0;targeted=-1;fill()};
   if(targeted>=0)pageN=Math.floor(targeted/pageSize);
   fill();
   if(isSeries())updateSeries();
 }
 function updateSeries(){
   const a=find('.ie-series');if(!a)return;
   const names=Array.from(new Set(rows.map(r=>r[0]).filter(Boolean)));
   if(!names.includes(series))series=names[0]||'';
   a.innerHTML='<small>'+t('输入预览|Input preview')+'</small><select>'+names.map(k=>'<option '+(k===series?'selected':'')+'>'+esc(k)+'</option>').join('')+'</select>';
   a.querySelector('select').onchange=e=>{series=e.target.value;updateSeries()};
   find('.ie-chart').innerHTML=plot(rows,series,s==='TIMESERIES',t);
 }
 function matches(r,q){return !q||upper(r.join(' ')).includes(q)}
 function filtered(q){
   const result=[];
   rows.forEach((r,i)=>{if(matches(r,q))result.push(i)});
   return result;
 }
 function tableWarning(text,blocking=false){
   const hint=find('.ie-help'),msg=document.createElement('span');
   hint.querySelector('[data-filter-warning]')?.remove();
   msg.className='ie-error';msg.dataset.filterWarning='';msg.setAttribute('role',blocking?'alert':'status');
   msg.textContent=text+'　';hint.prepend(msg);hint.scrollTop=0;
 }
 // Never shift rows under a live editor. A multi-row command must either
 // address the exact indices on screen, including other pages, or do nothing.
 function rangeCurrent(){
   const q=upper(query);if(!q)return true;
   const current=filtered(q);
   if(current.length===visible.length&&current.every((i,k)=>i===visible[k]))return true;
   fill();
   tableWarning(current.length?
     t('筛选结果已刷新，本次操作未执行。请核对记录后重试。|Filter refreshed. Nothing was applied. Check the matching rows and try again.'):
     t('已无符合筛选的记录，本次操作未执行。请修改或清空筛选。|No rows still match. Nothing was applied. Change or clear the filter.'),true);
   return false;
 }
 function fill(){
   const box=find('.ie-table'),foot=find('.ie-foot'),q=upper(query);
   find('[data-paste-error]')?.remove();
   find('[data-filter-warning]')?.remove();
   const pending=new Set();
   visible=filtered(q);
   const total=Math.max(1,Math.ceil(visible.length/pageSize));
   pageN=Math.max(0,Math.min(pageN,total-1));
   const ids=visible.slice(pageN*pageSize,(pageN+1)*pageSize);
   const compact={TITLE:0,CONTROLS:1,TREATMENT:2,GWF:2,REPORT:1},tail=compact[s];
   let labels=fields(s,lang,null,model);
   if(isSeries()&&ids.length&&ids.every(i=>rows[i].length===rows[ids[0]].length&&!!rows[i][1]?.includes('/')===!!rows[ids[0]][1]?.includes('/')))labels=fields(s,lang,rows[ids[0]],model);
   const cols=tail!=null?tail+1:Math.max(tabCols,labels.length,2,...ids.map(i=>rows[i].length));
   const colLabel=(i,j)=>fields(s,lang,rows[i],model)[j]||labels[j]||t('参数 |Value ')+(j+1);
   let heads='',lists='';
   for(let j=0;j<cols;j++){
     const label=labels[j]||t('参数 |Value ')+(j+1);
     const width=tail===j?365:Math.min(260,Math.max(88,18+[...label].reduce((a,l)=>a+(l.charCodeAt(0)>255?14:8),0),...ids.map(i=>String(rows[i][j]||'').length*8+26)));
     heads+='<th style="min-width:'+width+'px">'+esc(label)+'</th>';
     const hint=Object.hasOwn(choices,s)?choices[s][j]:null;
     if(hint){
       const values=hint.split(' ').flatMap(h=>{
         if(!h.startsWith('@'))return [h];
         const groups=h==='@nodes'?nodes:h==='@links'?links:[h.slice(1)];
         return groups.flatMap(k=>model.rows(k).map(r=>r[0]));
       });
       lists+='<datalist id="ie-choices-'+j+'">'+Array.from(new Set(values)).slice(0,2000).map(v=>'<option value="'+attr(v)+'">'+(s==='LID_CONTROLS'&&descriptions[v]?esc(t(descriptions[v])):'')+'</option>').join('')+'</datalist>';
     }
   }
   const body=ids.map(i=>{
     const r=rows[i];let cells='';
     for(let j=0;j<cols;j++){
       const v=tail===j?r.slice(j).join(' '):r[j]??'';
       cells+='<td><input type="text" spellcheck="false" data-r="'+i+'" data-c="'+j+'" value="'+attr(v)+'" aria-label="'+attr(colLabel(i,j))+'" title="'+attr(colLabel(i,j))+'" '+(Object.hasOwn(choices,s)&&choices[s][j]?'list="ie-choices-'+j+'"':'')+'></td>';
     }
     return '<tr><th scope="row">'+(i+1)+'</th>'+cells+'<td class="ie-actions">'+btn('insert','下方插入|Insert below','insert','ie-small','data-i="'+i+'"')+btn('copy','复制行|Duplicate row','copy','ie-small','data-i="'+i+'"')+btn('del','移除行|Remove row','del','ie-small','data-i="'+i+'"')+'</td></tr>';
   }).join('');
   box.innerHTML='<table><thead><tr><th>#</th>'+heads+'<th class="ie-actions">'+(tail==null?btn('column','增加字段|Extra field','plus','ie-small'):'')+'</th></tr></thead><tbody>'+body+'</tbody></table>'+lists+
    (body?'':'<div class="ie-empty">'+(q?t('未找到符合条件的数据|No matching records'):t('暂无数据，点击“新增行”或批量粘贴。|This section is empty. Add a row or paste records.'))+'</div>');
   foot.innerHTML='<small>'+visible.length+' '+t('条记录|rows')+'</small><div class="ie-context"></div>'+btn('selection','选区|Selection','table')+'<span class="ie-flex"></span>'+(api&&visible.length?btn('csv','导出 CSV|Export CSV','download'):'')+btn('previous','上一页|Previous page','left','ie-small',pageN===0?'disabled':'')+'<small>'+(pageN+1)+' / '+total+'</small>'+btn('next','下一页|Next page','right','ie-small',pageN+1>=total?'disabled':'');
   const tools=rangeTools(box,ids,cols,tail,colLabel,pasteCells);
   box.querySelector('table').addEventListener('focusin',e=>{
     if(!e.target.hasAttribute('data-r'))return;
     const i=+e.target.dataset.r,j=+e.target.dataset.c;selected=i;
     find('.ie-context').textContent=(i+1)+' · '+colLabel(i,j)+(s==='LID_CONTROLS'&&descriptions[upper(rows[i][1])]?' · '+t(descriptions[upper(rows[i][1])]):'');
   });
   box.oninput=e=>{
     find('[data-paste-error]')?.remove();
     const input=e.target;if(!input.hasAttribute('data-r'))return;
     tools.select(e);
     const i=+input.dataset.r,j=+input.dataset.c,v=input.value.trim(),r=rows[i];
     while(r.length<j)r.push('');
     if(tail===j)r.splice(j,Infinity,...scan(v).tokens);
     else r[j]=v.includes(' ')&&!v.startsWith('"')?'"'+v+'"':v;
     persist();
     if(q){
       if(matches(r,q))pending.delete(i);else pending.add(i);
       const note=find('[data-filter-warning]');
       if(!pending.size)note?.remove();
       else if(note?.getAttribute('role')!=='status')
         tableWarning(t('有记录不再匹配。当前行仍可编辑，请重新筛选后批量操作。|Some rows no longer match. Finish editing and refresh the filter before acting on multiple rows.'));
     }
     if(isSeries())updateSeries();
   };
   box.onpaste=e=>{
     if(!e.target.hasAttribute('data-r')||!e.clipboardData)return;
     if(tools.paste(e))return;
     // Ignore one spreadsheet record terminator, never trailing tabs. A plain
     // single value still uses the native input selection and undo behaviour.
     const text=e.clipboardData.getData('text/plain').replace(/\r\n?/g,'\n').replace(/\n$/,'');
     if(!/[\n\t]/.test(text))return;
     e.preventDefault();
     if(!rangeCurrent())return;
     pasteCells(text,+e.target.dataset.r,+e.target.dataset.c,false,true);
   };
   function pasteCells(raw,i,j,inDialog,trimmed=false,inserting=false){
     const text=trimmed?raw:raw.replace(/\r\n?/g,'\n').replace(/\n$/,'');
     const first=visible.indexOf(i);
     const lines=text.split('\n'),changes=[];
     const stop=why=>{
       if(inDialog)return why;
       const hint=find('.ie-help'),msg=document.createElement('span');
       hint.querySelector('[data-paste-error]')?.remove();
       msg.className='ie-error';msg.dataset.pasteError='';msg.setAttribute('role','alert');
       msg.textContent=t('未粘贴。|Nothing pasted. ')+why+'　';
       hint.prepend(msg);hint.scrollTop=0;
     };
     const hasDelimiter=(token,delimiter=',')=>{
       let quoted=false;
       for(const ch of token){
         if(ch==='"')quoted=!quoted;
         if(ch===delimiter&&!quoted)return true;
       }
       return false;
     };
     // Validate the entire block before writing, even across filtered pages.
     if(inserting&&lines.length>10000)return stop(t('一次最多插入 10000 行。|Insert up to 10,000 rows at a time.'));
     if(!inserting&&(first<0||lines.length>visible.length-first))return stop(
       t('粘贴行数超过筛选后剩余的记录。请缩小范围，完整新记录请用导入窗口追加。|Too many rows for the remaining filtered records. Copy fewer rows or append complete records in the import dialog.'));
     for(const line of lines){
       if(inserting&&(/[\x00-\x08\x0b-\x1f]/.test(line)||hasDelimiter(line,';')))return stop(
         t('请先去掉注释和控制字符。|Remove comments and control characters first.'));
       const tabbed=line.includes('\t');
       const cells=tabbed?line.split('\t').map((v,c)=>{
         if(tail===j+c)return v.trim();
         v=v.trim();return /\s/.test(v)&&!v.startsWith('"')?'"'+v+'"':v;
       }):scan(line).tokens;
       if(!cells.length||cells.some(v=>!v||/^"\s*"$/.test(v)))return stop(
         t('选区含空单元格。请补齐数据，或分块粘贴后逐格清空。|The block contains empty cells. Fill them, or paste smaller blocks and clear cells individually.'));
       if(!tabbed&&cells.some(value=>hasDelimiter(value)))return stop(
         t('请用制表符分列。CSV 文件可在导入窗口追加。|Separate columns with tabs. Append CSV files in the import dialog.'));
       if((j===0&&cells[0].startsWith('['))||cells.some((v,c)=>(v.match(/"/g)||[]).length%2||(tail===j+c?scan(v).tokens.join(' ')!==v:scan(v).tokens[0]!==v)))return stop(
         t('请只粘贴数据，检查区段名、引号和分号。|Paste data only. Check for section headers, unmatched quotes or comment delimiters.'));
       if(j+cells.length>cols&&(tail==null||tabbed))return stop(
         t('数据超出表格列数。请核对起始列和数据宽度。|The data extends past the last column. Check the starting column and block width.'));
       if(inserting&&changes.length&&cells.length!==changes[0].length&&tail==null)return stop(
         t('请粘贴等列数的矩形数据。|Paste a rectangular block.'));
       changes.push(cells);
     }
     if(inserting){
       // Bind rows edited in this grid to their latest line objects before
       // inserting duplicates, so the existing inline comments stay in place.
       const saved=model.rows(s);
       let offset=0;
       for(let k=0;k<rows.length;k++)if(rows[k].some(v=>String(v??'').trim())){
         if(!saved[offset])return stop(t('行数有变，请重开此表。|Row count changed. Reopen the table.'));
         rows[k]=saved[offset++];
       }
       const added=changes.map(cells=>{
         const rest=tail!=null&&j+cells.length===tail+1;
         return Array(j).fill('""').concat(rest?cells.slice(0,-1).concat(scan(cells.at(-1)).tokens):cells);
       });
       rows.splice(i,0,...added);query='';targeted=i;persist();grid();
       if(j)tableWarning(t('请补全新行左侧的空引号字段。|Complete the empty quoted fields on the left of the new rows.'));
       return;
     }
     changes.forEach((cells,offset)=>{
       const r=rows[visible[first+offset]];
       while(r.length<j)r.push('');
       // Compact fields (e.g. a title) represent the entire remainder of a row.
       const rest=tail!=null&&j+cells.length>tail;
       r.splice(j,rest?r.length-j:cells.length,...(rest&&j+cells.length===tail+1?cells.slice(0,-1).concat(scan(cells.at(-1)).tokens):cells));
     });
     persist();targeted=i;grid();
   };
   box.onkeydown=e=>{
     if(!e.target.hasAttribute('data-r'))return;
     if(tools.key(e))return;
     const i=+e.target.dataset.r,j=+e.target.dataset.c;
     if(e.key==='Enter'&&!e.ctrlKey&&!e.isComposing){
       const next=ids[ids.indexOf(i)+(e.shiftKey?-1:1)];e.preventDefault();
       const focus=find('[data-r="'+next+'"][data-c="'+j+'"]');if(focus){focus.focus();focus.select()}else e.target.blur();
     }
   };
   if(targeted>=0){
     const input=find('[data-r="'+targeted+'"]');
     if(input){input.focus();input.select()}
     targeted=-1;
   }
 }


 function modal(label,contents,save,apply='添加|Add'){
   const d=document.createElement('dialog');
   d.className='ie-modal';
   d.innerHTML='<h2>'+esc(t(label))+'</h2>'+contents+'<div class="ie-error" role="alert"></div><div class="ie-end">'+btn('cancel','取消|Cancel')+btn('apply',apply,'','ie-primary')+'</div>';
   el.append(d);
   const close=()=>{d.close();d.remove()};
   d.querySelector('[data-do=cancel]').onclick=close;
   d.querySelector('[data-do=apply]').onclick=()=>{const msg=save(d);if(!msg){close();d._cell?.focus()}else d.querySelector('.ie-error').textContent=msg};
   d.oncancel=()=>d.remove();d.showModal();return d;
 }
 function csv(){
   if(!api||!visible.length)return;
   const escCsv=value=>'"'+String(value??'').replaceAll('"','""')+'"';
   const cols=Array.from(find('.ie-table thead tr').children).slice(1,-1).map(th=>th.textContent);
   const all=[cols,...visible.map(i=>rows[i])];
   const text=all.map(r=>r.map(escCsv).join(',')).join('\r\n')+'\r\n';
   return api('saveText',{name:s+'.csv',text,ext:'csv'});
 }
 function paste(){
   const modalTitle=api?'导入或粘贴|Import or paste':'批量粘贴|Paste rows';
   const dialog=modal(modalTitle,'<p>'+t('按列顺序追加完整记录，同名也会新增。支持 INP、制表符和 CSV。|Append complete rows in column order. Matching IDs also add rows. Use INP, tabs or CSV.')+'</p><div class="ie-bar">'+(api?btn('chooseCSV','选择 CSV 或 TXT|Choose CSV or TXT','upload'):'')+'<label style="flex-direction:row;align-items:center"><input type="checkbox"> '+t('跳过表头|Skip header')+'</label></div><textarea spellcheck="false" rows="8"></textarea>'+(isSeries()?'<label>'+t('文件缺少首列名称时，输入统一名称|Optional ID for data missing the first column')+'<input type="text"></label>':''),d=>{
    const skip=d.querySelector('[type=checkbox]').checked;
    const prefix=d.querySelector('[type=text]')?.value.trim();
    if(prefix&&/[\s;"\[\]]/.test(prefix))return t('名称中不能有空格或引号。|Use an ID without spaces or quotes.');
    const lines=d.querySelector('textarea').value.split(/\r\n?|\n/).filter(v=>v.trim()).slice(+skip);
    const data=[];
    for(const text of lines){
      if(!text.trim()||text.trim().startsWith(';'))continue;
      const split=text.includes('\t')?/\t/:/,(?=(?:[^"]*"[^"]*")*[^"]*$)/g;
      const cells=text.split(split);
      let values;
      if(cells.length===1)values=scan(text).tokens;
      else values=cells.map(x=>{
        x=x.trim();
        if(x.startsWith('"')&&x.endsWith('"'))x=x.slice(1,-1).replaceAll('""','"');
        if((/\s/.test(x)||x.includes(','))&&!x.startsWith('"'))x='"'+x+'"';
        return x;
      });
      if(prefix)values.unshift(prefix);
      if(s==='TIMESERIES'&&values.length===4&&!values[1])values.splice(1,1);
      if(s==='CURVES'&&values.length===4&&!values[1])values.splice(1,1);
      if(values.some(Boolean))data.push(values);
    }
    if(data.some(r=>!r[0]))return t('首列不能为空。请检查制表符和名称。|The first field is empty. Check the tabs and record names.');
    if(!data.length||data.some(r=>r[0].startsWith('[')))return t('仅粘贴数据行，请移除区段名。|Paste data rows only, without section headers.');
    query='';targeted=rows.length;for(const r of data)rows.push(r);persist();grid();
   },'追加到末尾|Append rows');
   if(api)dialog.querySelector('[data-do=chooseCSV]').onclick=async()=>{
     const content=await api('readCSV',{});
     if(content&&dialog.isConnected)dialog.querySelector('textarea').value=content;
   };
 }
 function templates(){
   const si=['CMS','LPS','MLD'].includes(option(model,'FLOW_UNITS'));
   const d=v=>si?v:Math.round(v/25.4*1e5)/1e5;
   const surface='SURFACE '+d(150)+' 0.1 0.1 1 0',soil='SOIL '+d(500)+' 0.45 0.25 0.10 '+d(15)+' 10 '+d(90),
     storage='STORAGE '+d(300)+' 0.75 '+d(6)+' 0',drain='DRAIN 0 0.5 0 0';
   const samples={
     RG:[surface,soil],BC:[surface,soil,storage,drain],
     GR:['SURFACE '+d(25)+' 0.1 0.1 1 0','SOIL '+d(120)+' 0.45 0.25 0.10 '+d(15)+' 10 '+d(90),'DRAINMAT '+d(30)+' 0.5 0.05'],
     IT:[surface,storage,drain],PP:['SURFACE '+d(3)+' 0 0.02 1 0','PAVEMENT '+d(125)+' 0.25 0 '+d(200)+' 0',storage,drain],
     RB:['STORAGE '+d(1000)+' 1 0 0','DRAIN '+d(5)+' 0 0 6'],VS:['SURFACE '+d(200)+' 0.1 0.2 1 3'],
     RD:['SURFACE '+d(2)+' 0 0.02 1 0',drain]
   };
   let k=1;while(rows.some(r=>id(r[0])==='LID'+k))k++;
   modal('新增设施模板|Add LID template','<p>'+t('预填示例参数。请按场地条件校核各层数据，再到“设施布设”填写位置与数量。|Example parameters are editable. Check the values against site conditions, then place units under LID usage.')+'</p><label>'+t('设施编号|Control ID')+' <input value="LID'+k+'"></label> <label>'+t('设施类型|Type')+' <select>'+Object.keys(samples).map(code=>'<option value="'+code+'">'+code+' · '+t(descriptions[code])+'</option>').join('')+'</select></label>',d=>{
    const code=d.querySelector('select').value,k=d.querySelector('input').value.trim();
    if(!k||/[\s;"\[\]]/.test(k)||rows.some(r=>id(r[0])===id(k)))return t('请输入不含空格的唯一编号。|Use a unique ID without spaces.');
    query='';targeted=rows.length;rows.push([k,code],...samples[code].map(line=>[k,...line.split(' ')]));persist();grid();
   });
 }
 function bulk(){
   const labels=fields(s,lang,null,model),targets=visible.slice();
   const d=modal('批量修改|Batch edit','<p>'+t('作用于当前筛选的全部记录（跨页）。修改编号后，其他区段的引用需另行更新。|Applies to all filtered rows across pages. Update any references separately if IDs change.')+' · '+targets.length+'</p><label>'+t('字段|Field')+' <select class="ie-col">'+Array.from({length:Math.max(2,labels.length,...targets.slice(0,pageSize).map(i=>rows[i].length))},(_,i)=>'<option value="'+i+'">'+esc(labels[i]||t('参数 |Value ')+(i+1))+'</option>').join('')+'</select></label> <label>'+t('操作|Action')+' <select class="ie-how"><option value="set">'+t('设为|Set to')+'</option><option value="multiply">'+t('乘以|Multiply by')+'</option><option value="add">'+t('增加|Add')+'</option></select></label> <label>'+t('数值|Value')+' <input size="12"></label>',d=>{
     const c=+d.querySelector('.ie-col').value,mode=d.querySelector('.ie-how').value,v=d.querySelector('input').value.trim();
     if(!v||scan(v).tokens.length!==1||v.includes(';'))return t('请输入一个合法的值。|Enter a single valid value.');
     if(targets.some(i=>rows[i].length<c))return t('部分行缺少前面的字段。请先筛选。|Some rows lack preceding fields. Narrow the filter first.');
     const changes=targets.map(i=>mode==='set'?v:mode==='multiply'?Number(rows[i][c])*Number(v):Number(rows[i][c])+Number(v));
     if(mode!=='set'&&changes.some(x=>!Number.isFinite(x)))return t('当前列含非数字，无法计算。|The field contains non-numeric values.');
     targets.forEach((i,j)=>{rows[i][c]=String(mode==='set'?v:+changes[j].toPrecision(12))});
     persist();grid();
   },'应用修改|Apply');
   if(d.querySelector('.ie-col').options.length>1)d.querySelector('.ie-col').selectedIndex=1;
 }
 el.onclick=e=>{
   const b=e.target.closest('button');if(!b||b.disabled||!el.contains(b))return;
   if(b.hasAttribute('data-section')){goto(b.dataset.section);return}
   const i=+b.dataset.i,d=b.dataset.do;
   if(d==='raw')goto('*');
   if(d==='check')goto('!');
   if(d==='back')goto(lastSec);
   if(d==='toggle')goto(s,-1,!showGrid);
   if(d==='form7')Flow7.go(Flow7.linked(s));
   if(d==='paste')paste();
   if(d==='selection')command();
   if((d==='csv'||d==='bulk')&&!rangeCurrent())return;
   if(d==='csv')csv();
   if(d==='bulk'&&visible.length)bulk();
   if(d==='templates')templates();
   if(d==='column'){tabCols=find('.ie-table thead tr').children.length-1;fill();find('.ie-table').scrollLeft=1e6}
   if(d==='previous'||d==='next'){pageN+=d==='previous'?-1:1;fill();find('.ie-table').scrollTop=0}
   if(d==='add'||d==='insert'||d==='copy'){
     query='';targeted=d==='add'?rows.length:i+1;
     rows.splice(targeted,0,d==='copy'?rows[i].slice():[]);
     if(d==='copy')persist();
     grid();
   }
   if(d==='del'){
     const remove=()=>{rows.splice(i,1);persist();targeted=-1;grid()};
     if(rows[i].some(Boolean))modal('移除行|Remove row','<p>'+esc(n(s))+' · '+(i+1)+'</p><pre>'+esc(rows[i].join('  '))+'</pre>',remove,'确认移除|Remove');else remove();
   }
 };
 find('.ie-filter input').oninput=navItems;
 find('.ie-toggle input').onchange=e=>{hideBlank=e.target.checked;navItems()};
 render();
 return {get section(){return s},goto,command};
}
// Smaller point tables use the same six commands while changes stay in their parent draft.
// These tables have fixed columns, so Insert shifts the selected columns DOWN.
function pointGrid(body,{get,put,loc,lang='zh',max=10000,warn,fixed=false}){
 const t=x=>tr(x,lang),inputs=Array.from(body.querySelectorAll('input'));
 if(!inputs.length)return;
 const start=loc(inputs[0])[0],last=loc(inputs.at(-1))[0],width=loc(inputs.at(-1))[1]+1,first=inputs[0];
 const blank=()=>Array(width).fill(''),data=()=>{const a=get();return a.length?a.map(r=>r.slice()):[blank()]};
 let a=null,b=null,drag=false,locked=false;
 const range=()=>({lo:Math.min(a[1],b[1]),hi:Math.max(a[1],b[1]),i:Math.min(a[0],b[0]),j:Math.max(a[0],b[0])});
 const area=()=>!!(a&&(a[0]!==b[0]||a[1]!==b[1]));
 function mark(x,extend=false,focus=false){
  if(!a||!extend)a=x;b=x;
  const {i,j,lo,hi}=range();
  for(const el of inputs){
   const [r,c]=loc(el);el.parentElement.classList.toggle('ie-point7',r>=i&&r<=j&&c>=lo&&c<=hi);
  }
  if(focus){locked=true;const el=inputs[(x[0]-start)*width+x[1]];el?.focus();el?.setSelectionRange(0,0);locked=false}
 }
 function change(cmd,source=''){
  if(!first.isConnected)return;
  const {i,j,lo,hi}=range(),n=j-i+1,list=data();
  if(fixed&&['row','delete','insert','shift'].includes(cmd))return;
  if(cmd==='delete')list.splice(i,n);
  if(cmd==='row')list.splice(i,0,blank());
  if(cmd==='shift'){
   if(list.length+n>max)return warn(t('插入后会超出点数上限。|Too many rows after insertion.'));
   const end=list.length;
   for(let k=0;k<n;k++)list.push(blank());
   for(let k=end-1;k>=i;k--)for(let c=lo;c<=hi;c++)list[k+n][c]=list[k][c];
  }
  if(cmd==='cut'||cmd==='shift')for(let k=i;k<=j;k++)for(let c=lo;c<=hi;c++)list[k][c]='';
  if(cmd==='paste'||cmd==='insert'){
    const rows=source.replace(/\r\n?/g,'\n').replace(/\n$/,'').split('\n').map(v=>v.split('\t').map(x=>x.trim()));
    if(!source.trim()||rows.some(v=>v.length+lo>width||v.length!==rows[0].length)||rows.length+i>max||fixed&&rows.length+i>list.length)
     return warn(t('请用制表符粘贴等列数的数据，勿超出点表。|Paste a rectangular, tab-delimited block within the point table.'));
    if(cmd==='insert'){
     if(rows.length+list.length>max)return warn(t('插入后会超出点数上限。|Too many rows after insertion.'));
     if(rows.some(v=>!v.some(Boolean)))return warn(t('请去掉空行。|Remove empty lines.'));
     list.splice(i,0,...rows.map(()=>blank()));
    }
    for(const [offset,v] of rows.entries()){
     if(!list[i+offset])list[i+offset]=blank();
     list[i+offset].splice(lo,v.length,...v);
    }
  }
  if(list.length>max)return warn(t('超过最大点数。|Point limit exceeded.'));
  if(!list.length)list.push(blank());
  put(list,Math.min(i,list.length-1))
 }
 function values(){
   const {lo,hi,i,j}=range();return data().slice(i,j+1).map(v=>v.slice(lo,hi+1).join('\t')).join('\r\n');
 }
 function menu(evt){
   const {i,j,lo,hi}=range(),node=document.createElement('dialog');
   node.className='ie-point-menu7';node.setAttribute('aria-label',t('点表编辑|Point table editing'));
   const items=[['cut','剪切|Cut'],['copy','复制|Copy'],['paste','粘贴|Paste'],['insert','插入粘贴行|Insert pasted rows'],['row','插入空行|Insert blank row'],['delete','删除行|Delete rows'],['shift','插入单元格 · 下移|Insert cells · shift down']];
   if(fixed)items.length=3;
   node.innerHTML='<strong>R'+(i+1)+' C'+(lo+1)+' · '+(j-i+1)+' × '+(hi-lo+1)+'</strong>'+items.map(([k,name])=>'<button type="button" data-ptdo="'+k+'">'+t(name)+'</button>').join('')+
    '<textarea hidden aria-label="'+t('粘贴数据|Paste data')+'"></textarea><button type="button" data-ptdo="apply" hidden>'+t('粘贴到草稿|Paste into draft')+'</button><button type="button" data-ptdo="cancel">'+t('取消|Cancel')+'</button>';
   document.body.append(node);node.showModal();
   const pos=inputs[(i-start)*width+lo].getBoundingClientRect();
   node.style.left=Math.max(5,Math.min(evt.clientX||pos.left,window.innerWidth-node.offsetWidth-8))+'px';
   node.style.top=Math.max(5,Math.min(evt.clientY||pos.bottom,window.innerHeight-node.offsetHeight-8))+'px';
   // Closing a modal can restore focus to an unrelated cell before change().
   // Keep the coordinates displayed in the menu until the edit is processed.
   const close=()=>{
     locked=true;
     try{node.close();node.remove();inputs[(j-start)*width+hi]?.focus({preventScroll:true})}
     finally{locked=false}
   };
   node.oncancel=e=>{e.preventDefault();close()};
   node.onclick=async e=>{
    const cmd=e.target.closest('button')?.dataset.ptdo,txt=node.querySelector('textarea');
    if(!cmd&&e.target!==node)return;
    if(cmd==='paste'||cmd==='insert'){
     for(const b of node.querySelectorAll('[data-ptdo]'))b.hidden=!['apply','cancel'].includes(b.dataset.ptdo);
     txt.dataset.mode=cmd;txt._revision=JSON.stringify(get());
     if(cmd==='insert'){
       node.querySelector('strong').textContent='R'+(i+1)+' C'+(lo+1)+' · '+t('上方按粘贴行数插入，未填列留空。|Insert rows above. Other columns stay blank.');
       node.querySelector('[data-ptdo=apply]').textContent=t('插入新行|Insert new rows');
     }
     txt.hidden=false;txt.focus();return
    }
    if(['cut','copy'].includes(cmd)){
     const data=values(),rev=JSON.stringify(get()),bounds=JSON.stringify(range());
     if(!data.trim()){close();return}
     try{if(window.pywebview?.api&&typeof api==='function')await api('pro7',{op:'copyText',value:data});else await navigator.clipboard.writeText(data)}
     catch{
      for(const b of node.querySelectorAll('[data-ptdo]'))b.hidden=b.dataset.ptdo!=='cancel';
      txt.value=data;txt.readOnly=true;txt.hidden=false;txt.focus();txt.select();
      node.querySelector('strong').textContent=t('按 Ctrl+C 复制。未清空。|Use Ctrl+C. Cells unchanged.');return
     }
     if(!first.isConnected||!node.isConnected||JSON.stringify(get())!==rev||JSON.stringify(range())!==bounds)return
    }
    close();
    if(cmd==='apply'){
      if(!first.isConnected||txt._revision!==JSON.stringify(get()))return warn(t('点表已变化，请重新选择。|The point table changed. Select again.'));
      change(txt.dataset.mode,txt.value);
    }
    if(['cut','shift','row','delete'].includes(cmd))change(cmd);
   };
 }
 const isInput=e=>e.target instanceof HTMLInputElement;
 body.onpointerdown=e=>{if(!isInput(e)||e.button!==0)return;drag=true;if(e.shiftKey)e.preventDefault();mark(loc(e.target),e.shiftKey,e.shiftKey)};
 body.onpointerover=e=>{if(!drag||!isInput(e)||!(e.buttons&1))return;mark(loc(e.target),true,true)};
 body.onpointerup=body.onpointercancel=()=>{drag=false};
 body.oncontextmenu=e=>{
   if(!isInput(e)||e.shiftKey)return;
   e.preventDefault();const x=loc(e.target),r=a?range():null;
   if(!r||x[0]<r.i||x[0]>r.j||x[1]<r.lo||x[1]>r.hi)mark(x);
   menu(e)
 };
 body.oncut=body.oncopy=e=>{
    if(!isInput(e)||!area()||!e.clipboardData)return;
    e.preventDefault();e.clipboardData.setData('text/plain',values());
    if(e.type==='cut')change('cut');
 };
 body.onpaste=e=>{
   if(!isInput(e)||!e.clipboardData)return;
   const str=e.clipboardData.getData('text/plain');
   if(!area()&&!/[\r\n\t]/.test(str))return;
   if(!area())mark(loc(e.target));
   e.preventDefault();change('paste',str);
 };
 // The transect editor retains the tbody between redraws. Replace prior
 // listeners on this element and keep the editor's existing handlers intact.
 body._gridAbort?.abort();
 const ctl=body._gridAbort=new AbortController();
 body.addEventListener('focusin',e=>{
   if(locked||!isInput(e))return;
   const x=loc(e.target),r=area()&&range();
   if(!r||x[0]<r.i||x[0]>r.j||x[1]<r.lo||x[1]>r.hi)mark(x);
 },{signal:ctl.signal});
 body.addEventListener('keydown',e=>{
  if(!isInput(e)||e.isComposing)return;
  if(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10'){e.preventDefault();if(!area())mark(loc(e.target));menu(e);return}
  const v={ArrowDown:[1,0],ArrowUp:[-1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[e.key];
  if(!v||!e.shiftKey||e.ctrlKey||e.altKey)return;
  const x=loc(e.target);if(!a)mark(x);
  e.preventDefault();e.stopImmediatePropagation();mark([Math.max(start,Math.min(last,x[0]+v[0])),Math.max(0,Math.min(width-1,x[1]+v[1]))],true,true);
 },{capture:true,signal:ctl.signal});
}
window.Inp={parse,name,fields,check,mount,pointGrid,command:()=>false,sections:catalogs.slice(),options:opts};
})();

