;window.Pro7=(()=>{
'use strict'
const T=(zh,en)=>tr(zh,en),E=x=>esc(x??''),Q=s=>document.querySelector('#f7 '+s),A=s=>[...document.querySelectorAll('#f7 '+s)],B=(id,txt,style='')=>`<button class="op ${style}" type="button" id="${id}">${E(txt)}</button>`,doBtn=(key,txt)=>`<button class="op" data-act="${E(key)}">${E(txt)}</button>`
const note=(...a)=>Flow7.note(...a),safe=fn=>()=>Flow7.guarded(fn),option=(v,label,active)=>`<option value="${E(v)}" ${String(active)===String(v)?'selected':''}>${E(label)}</option>`,eq=(a,b)=>String(a).toUpperCase()===String(b).toUpperCase()
const ft=['CFS','GPM','MGD','CMS','LPS','MLD'],imperial=u=>ft.indexOf(u)<3
const opts=m=>Object.fromEntries(m.rows('OPTIONS').map(r=>[r[0]?.toUpperCase(),r[1]?.toUpperCase()]))
const base={blink:false,fly:true,confirmDelete:true,backup:false,tabs:false,elapsed:false,prompt:false,theme:'lagoon',showStandard:true,showMap:true,showObjects:true,showLegend:true,dense:false,remember:false,decimals:3,speed:400}
const pref=()=>[
 ['blink','选中对象闪烁','Blinking map highlighter'],['fly','悬停显示对象','Flyover map labeling'],['confirmDelete','确认移除单个对象','Confirm individual deletions'],['backup','打开 INP 时在同目录备份为 .bak','Back up opened INPs to .bak'],['tabs','保存 INP 时用制表符分隔字段','Tab-delimited project fields'],['elapsed','默认显示经过时间','Report elapsed time by default'],['prompt','退出或切换模型时提示保存结果','Prompt to save results on switch or exit'],['remember','在本机记住最近路径','Remember recent paths'],['showStandard','标准文件工具栏','Standard toolbar'],['showMap','地图缩放工具栏','Map toolbar'],['showObjects','绘图工具栏','Object toolbar'],['showLegend','显示地图图例','Map legends'],['dense','紧凑工具栏','Compact toolbar']
]
const prefixes={RAINGAGES:'RG',SUBCATCHMENTS:'S',JUNCTIONS:'J',OUTFALLS:'Out',DIVIDERS:'D',STORAGE:'ST',CONDUITS:'P',PUMPS:'PU',ORIFICES:'OR',WEIRS:'W',OUTLETS:'OL',LABELS:'L'}
const init={step:'00:05:00',units:'LPS',routing:'DYNWAVE',linkoffsets:'DEPTH',force:'H-W',infil:'HORTON',increment:1,area:5,width:500,slope:1,imperv:50,nimp:.014,nper:.15,simp:1.5,sper:4,pct:25,invert:0,depth:3,ponded:0,length:100,roughness:.013,shape:'CIRCULAR',g1:.6,g2:0,g3:0,g4:0,soil1:75,soil2:4,soil3:4,soil4:7,soil5:0,...Object.fromEntries(Object.entries(prefixes).map(([k,v])=>['prefix'+k,v]))}
const fields=()=>[
 ['units','流量单位','Flow units',ft],['routing','汇流方法','Routing',['STEADY','KINWAVE','DYNWAVE']],['linkoffsets','管段偏移','Offsets',['DEPTH','ELEVATION']],['force','压力管公式','Force main equation',['H-W','D-W']],['step','报告步长','Report step','time'],['infil','入渗方法','Infiltration',['HORTON','MODIFIED_HORTON','GREEN_AMPT','CURVE_NUMBER']],
 ['area','汇水面积','Area',1e-9],['width','特征宽度','Width',1e-9],['slope','坡度 %','Slope %',0],['imperv','不透水率 %','Impervious %',0,100],['nimp','不透水面糙率','Impervious n',0],['nper','透水面糙率','Pervious n',0],['simp','不透水面洼蓄','Impervious depression storage',0],['sper','透水面洼蓄','Pervious depression storage',0],['pct','不透水面无洼蓄比例 %','Zero storage %',0,100],
 ['soil1','入渗参数 1','Infiltration 1',0],['soil2','入渗参数 2','Infiltration 2',0],['soil3','入渗参数 3','Infiltration 3',0],['soil4','入渗参数 4','Infiltration 4',0],['soil5','入渗参数 5','Infiltration 5',0],
 ['invert','节点底高程','Invert elevation',-1e9],['depth','节点最大深度','Max depth',0],['ponded','积水面积','Ponded area',0],['length','管长','Length',.000001],['roughness','管道糙率','Conduit roughness',.0000001],['shape','管道断面','Conduit shape','CIRCULAR FORCE_MAIN FILLED_CIRCULAR RECT_CLOSED RECT_OPEN TRAPEZOIDAL TRIANGULAR PARABOLIC POWER HORIZ_ELLIPSE VERT_ELLIPSE ARCH EGG HORSESHOE GOTHIC CATENARY SEMIELLIPTICAL BASKETHANDLE SEMICIRCULAR RECT_TRIANGULAR RECT_ROUND MODBASKET DUMMY'.split(' ')],...[1,2,3,4].map(i=>['g'+i,'断面尺寸 '+i,'Geometry '+i,0]),['increment','编号步长','ID increment',1,1000000],...Object.keys(prefixes).map(k=>['prefix'+k,nm(k),nm(k),'prefix'])]
const opKeys={units:'FLOW_UNITS',routing:'FLOW_ROUTING',infil:'INFILTRATION',linkoffsets:'LINK_OFFSETS',force:'FORCE_MAIN_EQUATION',step:'REPORT_STEP'}
let settings={...base},future={...init},local={},clipboard=null,lastOffered=null,activeMenu='File'
const config=()=>settings,project=()=>({...local}),digits=(k,j)=>+(settings['d_'+k+'_'+j]??settings.decimals??3)
function validated(obj){
 let v={}
 for(let [k,z,en,kind,max=1e12] of fields()){
  if(!Object.hasOwn(obj,k))continue
  let s=String(obj[k]).trim()
  if(Array.isArray(kind)?kind.includes(s):kind==='prefix'?/^[\p{L}\d_-]{0,22}$/u.test(s):kind==='time'?/^\d{1,3}:[0-5]\d:[0-5]\d$/.test(s)&&+s.replaceAll(':','')>0:s!==''&&Number.isFinite(+s)&&+s>=kind&&+s<=max&&(k!=='increment'||Number.isInteger(+s)))v[k]=s
 }
 return v
}
function reset(){local={};clipboard=null;lastOffered=null}
function restore(v){local=validated(v||{})}
function load(input){
 let obj={}
 try{obj=JSON.parse(input.proConfig||'{}')||{}}catch{}
 settings={...base}
 for(const [k,x] of Object.entries({...obj,...input})){
  if(typeof base[k]==='boolean'&&typeof x==='boolean')settings[k]=x
  if((/^d_(node|link|sub)_\d+$/.test(k)||k==='decimals')&&/^[0-8]$/.test(x))settings[k]=+x
  if(k==='speed'&&[100,200,400,800,1500,3000].includes(+x))settings[k]=+x
  if(k==='theme'&&['lagoon','slate','marine','contrast'].includes(x))settings.theme=x
 }
 future={...init,...validated({...input,prefixJUNCTIONS:input.nid??'J',prefixCONDUITS:input.cid??'P',prefixRAINGAGES:input.gid??'RG',prefixSUBCATCHMENTS:input.sid??'S',...obj})}
 document.body.dataset.theme7=settings.theme
}
async function persist(view= settings,defaults=future){
 const v={...Flow7.config(),proConfig:JSON.stringify({...defaults,...view})}
 for(let k of Object.keys(v))if(Object.hasOwn(view,k)||Object.hasOwn(defaults,k))v[k]=view[k]??defaults[k]
 await Flow7.saveCfg(v)
}
function newId(s,group){
 const f={...future,...local},pref=f['prefix'+s]
 if(pref==null)return null
 const used=new Set(group.map(o=>o.id.toUpperCase()))
 for(let i=+f.increment;i<=1e15;i+=+f.increment)if(!used.has((pref+i).toUpperCase()))return pref+i
}
function newRow(s,row){
 const d={...future,...local}
 if(s==='SUBCATCHMENTS')row.splice(2,4,d.area,d.imperv,d.width,d.slope)
 else if(s==='SUBAREAS')row.splice(0,5,d.nimp,d.nper,d.simp,d.sper,d.pct)
 else if(s==='INFILTRATION'&&opts(model).INFILTRATION===d.infil)row=[d.soil1,d.soil2,d.soil3,d.soil4,d.soil5].slice(0,d.infil.endsWith('HORTON')?5:3)
 else if(s==='CONDUITS'){row[2]=d.length;row[3]=d.roughness}
 else if(s==='XSECTIONS')row=[d.shape,d.g1,d.g2,d.g3,d.g4,1]
 else if(s==='JUNCTIONS'){row[0]=d.invert;row[1]=d.depth;row[4]=d.ponded}
 else if(s==='STORAGE'){row[0]=d.invert;row[1]=d.depth}
 else if(s==='OUTFALLS')row[0]=d.invert
 else if(s==='DIVIDERS'){row[0]=d.invert;row[3]=d.depth;row[6]=d.ponded}
 return row
}
function updateOption(m,k,v){
 const r=m.rows('OPTIONS'),hit=r.find(o=>eq(o[0],k));if(hit)hit[1]=v;else r.push([k,v]);m.setRows('OPTIONS',r)
}
function applyDefaults(m,newProject=false,d=future){
 const old=opts(m)
 for(const [key,n] of Object.entries(opKeys))if(d[key]!=null&&(newProject||old[n]!==d[key]))updateOption(m,n,String(d[key]))
}
function convertOffsets(m,target){
 const was=opts(m).LINK_OFFSETS||'DEPTH'
 if(was===target)return []
 const invert=new Map(nodeSecs.flatMap(s=>m.rows(s).map(r=>[r[0].toUpperCase(),Number(r[1])])))
 let preview=[]
 for(let [s,columns] of [['CONDUITS',[5,6]],['ORIFICES',[4]],['WEIRS',[4]],['OUTLETS',[3]]]){
   let rows=m.rows(s)
   for(let r of rows){
    for(let [n,k] of columns.entries()){
     const z=invert.get(r[1+n]?.toUpperCase()),a=r[k]??'0',x=was==='ELEVATION'&&a==='*'?z:+a
     if(!Number.isFinite(z)||!Number.isFinite(x))throw Error(T('找不到节点底高程或偏移值无效','Missing invert or invalid offset')+' · '+r[0])
     const val=Number((target==='DEPTH'?x-z:x+z).toFixed(10))
     if(target==='DEPTH'&&val<0)throw Error(T('低于底高程，请先核对','Below invert, check first')+' · '+r[0])
     preview.push([r[0],r[1+n],a,val]);r[k]=String(val)
    }
   }
   if(rows.length)m.setRows(s,rows)
 }
 return preview
}
function choose(value){
 const flow=ft.includes(value),k=flow?'FLOW_UNITS':'LINK_OFFSETS'
 if(!flow&&!['ELEVATION','DEPTH'].includes(value))throw Error('Option')
 const now=opts(model)[k]||(flow?'CFS':'DEPTH'),before=source
 const v=Q('.f7view')
 if(!v)return
 Q('.f7pane h2').textContent=T('确认选项','Confirm setting')
 v.innerHTML=`<div class="f7card"><b>${k}　${E(now)}　→　${E(value)}</b><p>${flow?T('只更改流量单位声明，已有模型参数不自动换算。','Change the unit declaration. Existing numeric inputs are not converted.'):T('深度加上相接节点底高程得到绝对高程。取消勾选可保留原始数值。','Elevation equals depth plus invert. Uncheck to keep the entered numbers.')}</p>${flow?(imperial(now)!==imperial(value)?'<p class="p7warn">'+T('跨越公制与美制，请核查高程、面积、管长和雨量单位。','Unit system change. Check elevations, areas, lengths and rain units.')+'</p>':''):`<label><input type="checkbox" id="p7recalc" checked>${T('换算管道两端和调节构筑物偏移值','Recalculate conduit and regulator offsets')}</label>`}<div id="p7delta"></div><div class="f7row">${B('p7commit',T('应用并返回','Apply & return'),'go')}${doBtn('close',T('取消','Cancel'))}</div></div>`
 let editText
 function paint(){
  const m=Inp.parse(before);Q('#p7commit').disabled=true
  try{
   const preview=Q('#p7recalc')?.checked?convertOffsets(m,value):[]
   if(now!==value)updateOption(m,k,value)
   editText=now===value?before:m.text()
   Q('#p7delta').innerHTML=preview.length?`<p>${preview.length} ${T('处调整','adjustments')}</p><pre>${E(preview.slice(0,80).map(([l,n,a,b])=>l+' / '+n+'    '+a+' → '+b).join('\n'))}</pre>`:''
   Q('#p7commit').disabled=false;note('')
  }catch(x){note(x.message,true)}
 }
 if(!flow)Q('#p7recalc').onchange=paint
 paint()
 Q('#p7commit').onclick=()=>{if(source!==before)return note(T('模型已变化','Model changed'),true);Flow7.close();edit(editText,true);toast(k+' · '+value)}
}
async function toggleBar(k){
 if(!['showMap','showObjects','showStandard'].includes(k))throw Error('Toolbar')
 const next={...settings,[k]:!settings[k]}
 await persist(next);Flow7.close();toast(T('工具栏','Toolbar')+' · '+(next[k]?T('显示','Visible'):T('隐藏','Hidden')))
}

function preferences(v,prefs){
 const before=source
 const inp=opts(model),draft=prefs?{...settings}:{...future,...local}
 if(!prefs)for(let [k,n] of Object.entries(opKeys))if(inp[n]!=null)draft[k]=inp[n]
 const ctrl=([k,z,n,type,mx],val=draft[k])=>`<label><span>${E(T(z,n))}</span>${Array.isArray(type)?`<select data-p7="${k}">${type.map(x=>option(x,k==='theme'?T(({lagoon:'潟湖绿',marine:'海洋蓝',slate:'岩石灰',contrast:'高对比度'})[x],x):x,val)).join('')}</select>`:type==='bool'?`<input type="checkbox" data-p7="${k}" ${val?'checked':''}>`:`<input data-p7="${k}" type="${typeof type==='number'?'number':'text'}" step="${k==='increment'?'1':'any'}" ${typeof type==='number'?'min="'+type+'"':''} ${mx?'max="'+mx+'"':''} value="${E(val)}">`}</label>`
 const card=(title,rows,open=true)=>`<details class="p7group" ${open?'open':''}><summary>${E(title)}</summary><div class="p7form">${rows.map(row=>ctrl(row)).join('')}</div></details>`
 let precision=Array.from({length:9},(_,i)=>i),html=''
 if(prefs){
  html=card(T('常规选项','General options'),pref().map(a=>[...a,'bool']))+card(T('外观与动画','Appearance and animation'),[['theme','界面配色','Theme',['lagoon','marine','slate','contrast']],['decimals','默认小数位','Default decimals',precision],['speed','帧间隔 (ms)','Frame delay (ms)',[100,200,400,800,1500,3000]]])
  for(let [s,z,n,zz,ee] of [
   ['sub','汇水区','Subcatchments','降雨,积雪,蒸发,下渗,径流,地下水流,地下水位,土壤含水率','Precipitation,Snow depth,Evaporation,Infiltration,Runoff,Groundwater flow,Groundwater elevation,Soil moisture'],
   ['node','节点','Nodes','水深,水头,体积,侧向入流,总入流,溢流','Depth,Head,Volume,Lateral inflow,Total inflow,Flooding'],
   ['link','管段','Links','流量,水深,流速,体积,过水比','Flow,Depth,Velocity,Volume,Capacity']
  ]){
   const vars=meta?.vars[s]||zz.split(',').map((zh,i)=>({zh,en:ee.split(',')[i]}))
   let rows=vars.map(({zh,en},j)=>{let k='d_'+s+'_'+j;draft[k]??='—';return [k,zh,en,['—',...precision]]})
   html+=card(T(z+' · 小数位',n+' · Decimals'),rows,false)
  }
  html+=B('p7clear',T('清空最近路径记录','Clear recent paths'))
 }else{
  const a=fields()
  html=`<p class="hint">${T('尺寸按工程单位输入。默认值用于后续新增的对象，自动量算开启时图上实测值优先。','Enter project units. These values apply to new objects. Automatic measurements take precedence.')}</p>`+
     card(T('单位与计算方法','Units and methods'),a.slice(0,6))+card(T('汇水区属性','Subcatchments'),a.slice(6,15))+card(T('入渗参数 · 按 INP 字段顺序','Infiltration · INP order'),a.slice(15,20),false)+card(T('节点与管道','Nodes and conduits'),a.slice(20,30))+card(T('编号前缀 · 留空仅用数字','ID prefixes · leave blank for numbers'),a.slice(30),false)+
     `<div class="p7checks"><label><input id="p7global" type="checkbox">${T('同时保存为所有新工程的默认值','Save as defaults for future projects')}</label><label><input id="p7apply" type="checkbox" checked>${T('将单位与计算方法应用到当前模型','Apply units and methods to this model')}</label><label><input id="p7adjust" type="checkbox" checked>${T('切换偏移方式时换算已有管段','Recalculate existing offsets when convention changes')}</label></div>`
 }
 v.innerHTML=html+`<div class="f7row p7sticky">${B('f7reset',T('恢复初始值','Reset'))}${B('f7store',T('保存设置','Save settings'),'go')}</div>`
 if(prefs)Q('#p7clear').onclick=safe(async()=>{await api('pro7',{op:'clearRecent'});note(T('本机最近路径已清空','Recent paths cleared'))})
 Q('#f7reset').onclick=()=>A('[data-p7]').forEach(el=>{const k=el.dataset.p7;el[el.type==='checkbox'?'checked':'value']=(prefs?base:init)[k]??'—'})
 Q('#f7store').onclick=safe(async()=>{
  const next={}
  function invalid(el){el.closest('details').open=true;el.focus();throw Error(T('请检查填写内容','Check this field')+' · '+el.closest('label').textContent.trim())}
  for(const el of A('[data-p7]')){
    if(!el.checkValidity())invalid(el)
    const k=el.dataset.p7,val=el.type==='checkbox'?el.checked:el.value.trim()
    if(val!=='—')next[k]=val
  }
  if(prefs)await persist(next)
  else{
    const valid=validated(next)
    for(const el of A('[data-p7]'))if(valid[el.dataset.p7]==null)invalid(el)
    if(source!==before)throw Error(T('工程已更改，请重新打开','Project changed. Reopen this page.'))
    let m=Inp.parse(before),update=Q('#p7apply').checked
    if(update){
     if((inp.FLOW_UNITS||'CFS')!==valid.units&&!confirm(T('单位声明改变，已有输入数值不换算。继续？','Unit declaration changes without converting numeric input. Proceed?')))return note('')
     if(inp.INFILTRATION!==valid.infil&&m.rows('INFILTRATION').length&&!confirm(T('切换入渗方法需复核已有参数，继续？','Review infiltration values after changing method. Proceed?')))return note('')
     if(Q('#p7adjust').checked)convertOffsets(m,valid.linkoffsets)
     applyDefaults(m,false,valid)
    }
    if(Q('#p7global').checked)await persist(settings,valid)
    local=valid
    if(update&&m.text()!==before){Flow7.close();edit(m.text(),true);return toast(T('默认值已更新，请复核参数并重新计算','Defaults changed. Review parameters and re-run.'))}
  }
  note(T('已保存','Saved'))
 })
}
function units(v){
 const groups=[
  ['流量','Discharge',[['CFS · ft³/s',28.316846592],['GPM · US gal/min',.0630901964],['MGD · 10⁶ US gal/d',43.81263639],['CMS · m³/s',1000],['LPS · L/s',1],['MLD · 10⁶ L/d',11.574074074]],4],
  ['水深与长度','Lengths and depths',[['mm',.001],['cm',.01],['m',1],['km',1000],['in',.0254],['ft',.3048],['mi',1609.344]]],
  ['面积','Area',[['m²',1],['ha',10000],['km²',1e6],['ft²',.09290304],['ac',4046.8564224]]],
  ['容积','Volume',[['m³',1],['L',.001],['US gal',.003785411784],['ft³',.028316846592],['ac·ft',1233.48183754752]]],
  ['雨强与渗透率','Rainfall and infiltration',[['mm/h',1],['in/h',25.4],['mm/d',1/24],['in/d',25.4/24],['m/s',36e5]]],
  ['流速','Velocity',[['m/s',1],['ft/s',.3048],['km/h',1/3.6]]],
  ['浓度','Concentration',[['mg/L',1],['µg/L',.001],['g/m³',1],['kg/m³',1e3]]],
  ['质量','Mass',[['g',1],['kg',1e3],['lb',453.59237],['t',1e6]]],
  ['时间','Time',[['s',1],['min',60],['h',3600],['d',86400]]],
  ['温度','Temperature',[['°C',1,0],['°F',5/9,-32],['K',1,-273.15]]],
  ['坡度','Slope',[['%',.01],['‰',.001],['m/m',1],['ft/ft',1]]]
 ]
 v.innerHTML=`<div class="f7row"><select id="p7measure">${groups.map(([z,n],i)=>option(i,T(z,n),0)).join('')}</select><input id="p7number" aria-label="Value" type="number" value="1" step="0.1"><select id="p7base" aria-label="Units"></select></div><div class="f7stats"></div><p class="hint">${T('换算仅供查阅。用上下方向键微调，按 Page Up 或 Page Down 跨十步。','Reference only. Use arrow keys for single steps or Page Up and Page Down for ten steps.')}</p><div class="f7row">${ft.map(k=>doBtn('choice:'+k,k)).join('')}${doBtn('tables:181',T('查参数与单位','Units and reference'))}</div><div class="f7card">${T('CFS、GPM、MGD 采用英尺、英亩和英寸。CMS、LPS、MLD 采用米、公顷和毫米。地面坡度按百分比，管道坡度按落差除以长度。污染物单位依污染物定义，计数浓度不能直接换算为质量浓度。','CFS, GPM and MGD use feet, acres and inches. CMS, LPS and MLD use metres, hectares and millimetres. Surface slope uses percent. Pipe slope is fall divided by length. Counts cannot be converted directly to mass concentrations.')}</div>`
 const g=Q('#p7measure'),base=Q('#p7base'),val=Q('#p7number')
 function update(){
   const list=groups[g.value][2],u=list[base.value],a=(val.valueAsNumber+(u[2]||0))*u[1]
   Q('.f7stats').innerHTML=list.map(([n,x,b=0])=>`<div><small>${E(n)}</small><strong>${isFinite(a/x)?Number((a/x-b).toPrecision(10)):'—'}</strong></div>`).join('')
 }
 g.onchange=()=>{const [,,l,i=0]=groups[g.value];base.innerHTML=l.map(([n],j)=>option(j,n,i)).join('');update()}
 val.onkeydown=e=>{if(['PageUp','PageDown'].includes(e.key)){e.preventDefault();val.stepUp(e.key==='PageUp'?10:-10);update()}}
 base.onchange=val.oninput=update;g.onchange()
}
function hot(v){
 if(!meta?.job)return
 const n=meta.n
 v.insertAdjacentHTML('beforeend',`<div class="f7card"><strong>${T('导出指定报告时刻','Export a report period')}</strong><p>${T('从本次结果写入 HSF 2 格式。需要输出全部对象。长期连续模拟请优先使用上面的末态文件。','Write a format 2 HSF from this run. Report all objects. Prefer the full final state for continuous runs.')}</p><div class="f7row"><input id="p7frame" type="number" min="1" max="${n}" step="1" value="${Math.min(n,(cart.index||0)+1)}"><strong id="p7date"></strong>${B('p7hot',T('导出 HSF…','Export HSF…'),'go')}</div></div>`)
 const input=Q('#p7frame')
 input.oninput=()=>{let k=input.valueAsNumber-1,valid=Number.isInteger(k)&&k>=0&&k<n;Q('#p7hot').disabled=!valid;Q('#p7date').textContent=valid?new Date(Date.parse(meta.start+'Z')+k*meta.step*1000).toISOString().slice(0,19).replace('T',' '):'—'}
 input.oninput()
 Q('#p7hot').onclick=safe(async()=>{
  const ids=sections=>sections.flatMap(s=>model.rows(s).map(r=>r[0]))
  note(await api('pro7',{op:'snapshot',index:input.valueAsNumber-1,text:source,job:meta.job,ids:{sub:ids(['SUBCATCHMENTS']),node:ids(nodeSecs),link:ids(linkSecs),poll:ids(['POLLUTANTS'])}})||'')
 })
}

function captureObject(o){
 if(!o||!o.r?.length)throw Error(T('请先选择地图对象','Select a map object'))
 const sections=o.t==='link'?['XSECTIONS','LOSSES']:o.t==='sub'?['SUBAREAS','INFILTRATION','COVERAGES','LOADINGS','GROUNDWATER','GWF','LID_USAGE']:o.t==='node'?['DWF','INFLOWS','RDII','TREATMENT']:[]
 return {s:o.s,id:o.id,r:[...o.r],t:o.t,extras:Object.fromEntries(sections.map(s=>[s,model.rows(s).filter(r=>eq(r[0],o.id)).map(r=>r.slice(1))]))}
}
function copyObject(o){
 try{clipboard=captureObject(o);toast(T('已复制属性','Properties copied')+' · '+o.id)}catch(x){toast(x.message,true)}
}
function pasteObject(o){
 if(!clipboard||o.s!==clipboard.s)return toast(T('先复制同类型对象的属性','Copy an object of this type first'),true)
 Flow7.open('properties');properties(Q('.f7view'),clipboard,o)
}
function propertyCommand(mode){
 if(page!=='map')navigate('map')
 const a=cart.access7()
 if(mode==='copy'&&a.sel){copyObject(a.sel);Flow7.close();return}
 Flow7.show('properties')
 if(mode==='paste'&&clipboard)properties(Q('.f7view'),clipboard,a.sel)
}
function properties(v,clip=null,target=null){
 if(page!=='map')navigate('map')
 const a=cart.access7(),items=a.base.items.filter(o=>o.r?.length),before=source
 if(!items.length){v.innerHTML=doBtn('map',T('请先绘制对象','Draw objects first'));return}
 v.innerHTML=`<p class="hint">${T('保留目标编号、位置、标签和管段端点。勾选的附属表按源对象整体替换，包括空表。请检查引用与设施面积。','Retain the destination ID, coordinates, tag and link endpoints. Selected related records are replaced as a set, including empty sets.')}</p><div class="p7form"><label>${T('来源','Source')}<select id="f7from">${clipboard?option(-1,T('剪贴板','Clipboard')+' · '+clipboard.id,clip?-1:0):''}${items.map((o,i)=>option(i,nm(o.s)+' · '+o.id,clip?-1:items.indexOf(a.sel))).join('')}</select></label><label>${T('目标','Target')}<select id="f7to"></select></label></div><div class="f7row">${B('p7hold',T('复制到内部剪贴板','Copy properties'))}</div><div id="p7extras" class="p7checks"></div><div id="f7preview"></div>`
 const from=Q('#f7from'),to=Q('#f7to'),out=Q('#f7preview')
 let x
 function paint(){
  const y=items[+to.value]
  if(!to.value||!y){out.textContent=T('没有同类型目标，可先复制，再绘制对象。','No matching destination. Copy first, then draw another object.');return}
  const count=x.t==='link'?3:1
  let row=[...y.r.slice(0,count),...x.r.slice(count)]
  if(x.t==='sub'&&Q('#p7keep').checked)row.splice(1,2,...y.r.slice(1,3))
  if(x.s==='DIVIDERS')row[2]=y.r[2]
  const m=Inp.parse(before)
  m.setRows(x.s,m.rows(x.s).map(r=>eq(r[0],y.id)?row:r))
  const ds=[]
  for(const box of A('[data-extra7]:checked')){
    const k=box.dataset.extra7,old=m.rows(k),kept=old.filter(r=>!eq(r[0],y.id))
    const inserted=x.extras[k].map(r=>[y.id,...r])
    if(k==='LID_USAGE')for(const r of inserted)if(r[8]&&r[8]!=='*')r[8]='*'
    if(old.length!==kept.length||inserted.length){m.setRows(k,[...kept,...inserted]);ds.push(k+'   '+(old.length-kept.length)+' → '+inserted.length)}
  }
  out.innerHTML=`<div class="f7card"><strong>${E(y.id)}</strong><pre>${E(y.r.join('   '))}\n↓\n${E(row.join('   '))}\n${E(ds.join('\n'))}</pre>${B('f7paste',T('应用到目标','Paste properties'),'go')}</div>`
  Q('#f7paste').onclick=()=>{
    if(before!==source)return note(T('模型已更改','Model changed'),true)
    if(x.t==='sub'){
      if(eq(y.id,row[2]))return note(T('出口不能指向自身','Outlet cannot point to itself'),true)
      const used=m.rows('LID_USAGE').filter(r=>eq(r[0],y.id)).reduce((s,r)=>s+(+r[2])*(+r[3]),0)
      if(!(used<=+row[3]*(imperial(opts(m).FLOW_UNITS)?43560:10000)))return note(T('设施面积大于汇水面积','LID exceeds catchment area'),true)
    }
    Flow7.close();edit(m.text(),true);toast(T('已粘贴属性','Properties pasted')+' · '+y.id)
  }
 }
 function select(){
  x=from.value==='-1'?clipboard:captureObject(items[+from.value])
  to.innerHTML=items.map((o,i)=>o.s===x.s&&!eq(o.id,x.id)?option(i,o.id,items.indexOf(target)):'').join('')
  Q('#p7extras').innerHTML=(x.t==='sub'?`<label><input type="checkbox" checked id="p7keep">${T('保留雨量计与出口','Keep gage and outlet')}</label>`:'')+Object.entries(x.extras).map(([k,r])=>`<label><input type="checkbox" data-extra7="${k}" ${['XSECTIONS','LOSSES','SUBAREAS','INFILTRATION'].includes(k)?'checked':''}>${E(nm(k))} · ${r.length}</label>`).join('')
  paint()
 }
 Q('#p7hold').onclick=()=>{clipboard=x;note(T('已复制','Copied')+' · '+x.id)}
 Q('#p7extras').onchange=to.onchange=paint;from.onchange=select;select()
}
function copy(v){
 const list=[]
 const text=(k,data,ext='txt')=>{if(data)list.push({k,data,ext})}
 function graphic(title,svg){
  if(!svg)return
  list.push({k:title,svg:typeof svg==='string'?svg:svg.outerHTML})
 }
 const curr=page==='map'?'map':page==='results'?'chart':page==='atlas'?'atlas':''
 if(curr&&Flow7Print.drawable(curr))try{graphic(T('当前视图','Current view'),Flow7Print.capture(curr).vector)}catch{}
 const fig=window.Flow7Plots?.copyTarget?.()
 if(fig){graphic(T('活动图窗','Active chart'),fig.svg);text(T('图表数据','Chart data'),fig.text)}
 let table=document.querySelector('#workspace .rs-table table,#workspace .rs-report table,#workspace table')
 if(table)text(T('当前表格','Current table'),Array.from(table.rows,r=>Array.from(r.cells,c=>c.innerText).join('\t')).join('\r\n'))
 text('INP',source,'inp');text('RPT',runData?.report,'rpt')
 text(T('计算选项 TSV','Simulation options TSV'),model.rows('OPTIONS').map(r=>r.join('\t')).join('\r\n'))
 v.innerHTML=`<div class="f7row"><select id="p7dest">${list.map(({k},i)=>option(i,k,0)).join('')}</select><select id="p7format"></select></div><div class="f7row"><label><input type="radio" name="copy72" value="clip" checked> ${T('剪贴板','Clipboard')}</label><label><input type="radio" name="copy72" value="file"> ${T('文件','File')}</label>${B('copy72yes',T('确定','OK'),'go')}<button type="button" class="op" data-act="close" id="copy72no">${T('取消','Cancel')}</button></div><details><summary>${T('快捷操作','Quick actions')}</summary><div class="f7row">${B('f7clip',T('直接复制到剪贴板','Copy to clipboard'))}${B('f7text',T('直接保存副本','Save copy'))}</div></details><p class="hint" id="p7mode"></p><textarea class="f7raw" readonly></textarea><img id="p7thumb" alt="">`
 const sel=Q('#p7dest'),format=Q('#p7format'),raw=Q('.f7raw'),thumb=Q('#p7thumb')
 function prepare(){
  const {svg,data,ext}=list[sel.value]
  format.innerHTML=(svg?['png','bmp','emf','svg']:[ext]).map(k=>option(k,k.toUpperCase(),ext)).join('')
  raw.hidden=!!svg;thumb.hidden=!svg;raw.value=data||''
  if(svg)thumb.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)
  Q('#p7mode').textContent=svg?T('SVG 与 EMF 保留矢量图形。若图含照片底图或复杂效果，请选 PNG。','SVG and EMF retain vectors. Use PNG for photographs or unsupported effects.'):T('可选取部分文本，或复制全部内容。','Select a text range or copy everything.')
 }
 async function render(){
  await thumb.decode();const c=document.createElement('canvas'),w=thumb.naturalWidth||1200,h=thumb.naturalHeight||800
  const scale=Math.min(3,5000/w,5000/h,Math.sqrt(12000000/(w*h)))
  c.width=Math.max(1,Math.round(w*scale));c.height=Math.max(1,Math.round(h*scale));const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(thumb,0,0,c.width,c.height);return c
 }
 const send=(clipboard,leave=false)=>safe(async()=>{
   const {svg,data}=list[sel.value],ext=format.value
   let path
   if(svg&&ext!=='svg'){
    let c=await render()
    path=await api('pro7',{op:'image',format:ext,svg:ext==='emf'?svg:null,png:c.toDataURL(),clipboard})
   }else{
    const text=svg||(raw.selectionEnd>raw.selectionStart?raw.value.slice(raw.selectionStart,raw.selectionEnd):data)
    if(clipboard)await api('pro7',{op:'copyText',value:text})
    else path=await api('saveText',{text,ext,name:'Copy.'+ext})
   }
   note(clipboard?T('已复制','Copied'):path||'')
   if(leave&&(clipboard||path))setTimeout(()=>{if(v.isConnected&&v.querySelector('#copy72yes'))Flow7.close()},0)
 })
 Q('#copy72yes').onclick=()=>send(Q('input[name=copy72]:checked').value==='clip',true)()
 sel.onchange=prepare;prepare();Q('#f7clip').onclick=send(true);Q('#f7text').onclick=send(false)
}
let watcher=null,seq=0
function progress(start){
 const run=++seq;clearInterval(watcher)
 document.getElementById('runProgress7')?.remove()
 if(!start)return
 const el=document.createElement('aside');el.id='runProgress7'
 el.innerHTML=`<strong>${T('正在运行模拟','Running simulation')}</strong><span></span><progress max="100"></progress><div>${B('mini7',T('最小化','Minimize'))}${B('stop7',T('停止','Stop'))}</div>`
 document.body.append(el)
 el.querySelector('#mini7').onclick=()=>{el.classList.toggle('mini');el.querySelector('#mini7').innerText=el.classList.contains('mini')?T('展开','Expand'):T('最小化','Minimize')}
 el.querySelector('#stop7').onclick=()=>api('stop')
 let pending=false
 watcher=setInterval(async()=>{
   if(pending)return
   pending=true
   try{
    const {seconds:s,total}=await api('pro7',{op:'progress'})
    if(run===seq&&Number.isFinite(s)&&total>0){
     const pct=Math.min(100,Math.floor(100*s/total))
     el.querySelector('progress').value=pct
     el.querySelector('span').innerText=`${Math.floor(s/86400)} d  ${String(Math.floor(s/3600)%24).padStart(2,'0')}:${String(Math.floor(s/60)%60).padStart(2,'0')}  ·  ${pct}%`
    }
   }finally{pending=false}
 },300)
}
function wantsSave(){return !!(config().prompt&&meta?.job&&lastOffered!==meta.job)}
async function saveResults(){
 if(!meta?.job)throw Error(T('请先运行模型','Run the model first'))
 const job=meta.job,result=await api('pro7',{op:'saveResults',job,text:source,name})
 if(!result)return false
 lastOffered=job;toast(T('已保存 OUT、RPT 与索引 · ','Saved OUT, RPT and index · ')+result.saved);return true
}
async function loadResults(){
 if(running||changingBranch||savingInp||switchingModel)return
 const before=source
 if(!await offer())return
 const r=await api('pro7',{op:'loadResults',text:before})
 if(!r)return
 if(before!==source)throw Error(T('模型已变化，请重新加载','Model changed. Open the set again.'))
 runData=r;meta=r.meta;meta.job=r.job;lastOffered=r.job
 cart.clearResults();cart.index=0;cart.kind=meta.ids.sub.length?'sub':(meta.ids.node.length?'node':'link')
 Flow7.show('status7')
 navigate('map')
 toast(T('已恢复保存结果 · ','Restored results · ')+r.restored)
}
async function offer(){
 if(!wantsSave())return true
 if(!window.confirm(T('保存计算结果组（OUT、RPT 和 .flrun 索引）？取消将跳过结果导出。','Save OUT, RPT and .flrun index before leaving? Cancel skips result export.')))return true
 return saveResults()
}
function installMenu(){
 let el=document.getElementById('pro7')
 if(!el)return
 el.insertAdjacentHTML('afterend',btn('commands7','list-checks','',T('SWMM 菜单 · F8','SWMM menu · F8')))
 document.getElementById('commands7').onclick=()=>Flow7.open('menus')
}
function status(){
 let el=document.querySelector('#status span:nth-of-type(2)')
 if(!el)return
 const o=opts(model),f=o.FLOW_UNITS||'CFS',d=o.LINK_OFFSETS||'DEPTH'
 el.innerHTML=`<button id="p7flow">${E(f)} ▾</button> <button id="p7offset">${d==='DEPTH'?T('偏移深度','Depth'):T('偏移高程','Elevation')} ▾</button> <button id="p7length">${T('自动管长','Auto-length')} · ${cart.autoLength===null?T('新建时','New'):cart.autoLength?T('开','On'):T('关','Off')}</button> <button id="p7zoom" ${page!=='map'?'hidden':''} title="${T('缩放 · 单击显示全图','Zoom · click to fit')}" aria-label="${T('显示全图','Fit map')}">${page==='map'?cart.zoomPercent7?.()??100:100}%</button>`
 el.querySelector('#p7zoom').onclick=()=>document.getElementById('fit')?.click()
 el.querySelector('#p7length').title=T('新建时按比例测量。开启后也会跟随移动重新计算。','New measures new geometry only. On also updates lengths when objects move.')
 for(const [k,vals] of [['flow',ft],['offset',['DEPTH','ELEVATION']]]){
  const trigger=el.querySelector('#p7'+k)
  trigger.onclick=()=>popup(trigger,vals.map(u=>['sliders-horizontal',u+(u===f||u===d?' ✓':''),()=>{Flow7.open('menus');choose(u)}]))
 }
 el.querySelector('#p7length').onclick=async()=>{try{if(page!=='map')navigate('map');await Flow7Map.route(cart.autoLength?104:103);status()}catch(x){toast(x.message,true)}}
}
function menus(v){
 const rows=Flow7Catalog.filter(x=>x[0]==='main'),head=rows.filter(x=>x[4]==='group'&&!x[2].includes('→'))
 v.innerHTML=`<div class="p7tabs">${head.map(([,,a,b])=>`<button class="op ${a===activeMenu?'on':''}" data-menu="${a}">${T(b,a)}</button>`).join('')}</div><div class="p7commands"></div>`
 const box=Q('.p7commands')
 function draw(){
  A('[data-menu]').forEach(b=>b.classList.toggle('on',b.dataset.menu===activeMenu))
  box.innerHTML=rows.filter(r=>r[2].startsWith(activeMenu+' → ')&&r[4]!=='group').map(([,id,a,b,cmd])=>{
    const label=T(b,a).split(' → ').slice(1).join('  /  ')
    return `<button class="op" data-act="${E(cmd)}"><strong>${E(label)}</strong><small>${E(lang==='zh'?a.split(' → ').at(-1):b.split(' → ').at(-1))}</small></button>`
  }).join('')
  note(T('F8 打开菜单 · 所有命令都在 Flowline 内操作。','F8 opens menus. Commands run inside Flowline.'))
 }
 A('[data-menu]').forEach(b=>b.onclick=()=>{activeMenu=b.dataset.menu;draw()});draw()
}
document.addEventListener('keydown',e=>{if(e.key==='F8'&&!document.querySelector('dialog[open]')){e.preventDefault();Flow7.open('menus')}})

const tutorials=()=>[
 ['建立场地与坐标','Set up a site','先确定地图单位和尺寸。用两个已知控制点定位底图，检查一条已知距离。未确定单位时，面积和长度按输入值复核。','Set the map units and extent. Align the backdrop using two known points and check a distance before relying on calculated areas.',34],
 ['绘制管网','Draw the network','设置编号、糙率和初始断面。先画节点与排口，再从上游连接到下游。检查坡向和出水口水位。','Choose ID prefixes, roughness and initial sizes. Add nodes and outfalls first. Connect upstream to downstream, then check slope and outfall stage.',72],
 ['定义降雨','Enter rainfall','将时间序列关联到雨量计。核对间隔、强度或时段雨量、起止日期，并将雨量计分配给汇水区。','Assign the time series to a rain gage. Check interval, intensity versus volume and dates. Assign the gage to each catchment.',205],
 ['分配下垫面','Assign catchments','确定各汇水区排到哪里。核对面积、宽度、坡度、硬化率、透水面入渗和洼蓄量。为同一场地保存基准方案。','Check outlet, area, width, slope, imperviousness, infiltration and surface storage. Save an unchanged baseline for comparison.',162],
 ['设置并运行','Set options and run','模拟时段应包含降雨及退水过程。报告步长影响能看到的峰值。运行后先检查状态报告，出现错误先修正再比较。','Include the storm and recession in the simulation. Reporting intervals affect visible peaks. Run and inspect the status report before comparing scenarios.',139],
 ['检查积水和过载','Check flooding and surcharge','对照节点溢流量、水深和管段满流比例。查看关键时刻的剖面。节点溢流不是场地二维淹水范围。','Compare node flooding, depth and pipe capacity. Inspect a profile at the critical time. Node overflow alone does not determine the surface inundation boundary.',78],
 ['比较观测与模拟','Compare measurements','同一监测点须核对编号、单位和时区。优先检查降雨总量与峰现时刻，再讨论糙率与入渗参数。','Match identifiers, units and time zones. Check rain totals and peak timing before adjusting roughness or infiltration.',145],
 ['试做绿色设施','Test green infrastructure','先定义设施结构，再分配到汇水区。核对占地面积和汇入比例，用相同降雨复算后比较总量、峰值和溢流。','Define layers before assigning a practice to a catchment. Verify area and contributing fraction. Re-run with the same storm and compare volume, peak and flooding.',169],
 ['输出和复核','Review and export','保存模型，单独保存结果和引用文件。检查图例、时间和单位。打印预览可设置纸张、比例、页眉和分页。','Save the model, results and referenced files. Check legend, time and units. Inspect page setup and pagination before printing.',19]
]
function tutorial(v){
 v.innerHTML=`<p class="hint">${T('建议在溪畔社区副本中完成下列练习。每一课都能直接打开对应工具。','Work through these exercises in a Brookside copy. Each step opens its own tool.')}</p><div class="f7row">${B('p7demo',T('打开溪畔社区','Open Brookside'),'go')}${doBtn('lesson71',T('进入 30 步实操','Open 30 lessons'))}${doBtn('learn',T('学习中心','Learning centre'))}${doBtn('simulate',T('运行模型','Run model'))}</div>`+
 tutorials().map(([z,n,a,b,i],j)=>`<div class="f7card"><strong>0${j+1}　${T(z,n)}</strong><p>${T(a,b)}</p>${doBtn(Flow7Catalog[i-1][4],T('进入操作','Open tool'))}</div>`).join('')
 Q('#p7demo').onclick=()=>Flow7.leave(()=>example(1))
}
function topics(v){
 const catalog=Flow7Catalog.map((r,i)=>[i+1,r[2],r[3],r[4]]).filter(r=>r[3]!=='group')
 v.innerHTML=`<div class="f7row">${doBtn('helpIndex',T('304 个帮助主题','304 topics'))}${doBtn('tables',T('参数参考','Reference'))}${doBtn('lesson71',T('30 步实操','30 lessons'))}</div><div class="f7row"><input type="search" id="p7topics" placeholder="${T('搜功能、主题或原版名称','Search topics…')}">${doBtn('howto',T('常见操作','How do I…'))}${doBtn('tutorial7',T('实操','Tutorial'))}${doBtn('manual7',T('图解手册','Illustrated manual'))}</div><div id="p7matches"></div>`
 const input=Q('#p7topics')
 function draw(){
  const hits=catalog.filter(r=>r.join(' ').toLowerCase().includes(input.value.toLowerCase().trim()))
  Q('#p7matches').innerHTML=hits.map(([i,n,z,k])=>`<div class="f7item"><div><strong>${i}　${E(T(z,n))}</strong><small>${E(T(n,z))}</small>${lang==='zh'&&window.Flow7Guidance?.[i]?'<small>'+E(Flow7Guidance[i])+'</small>':''}</div>${doBtn(k,T('打开','Open'))}</div>`).join('')
  note(hits.length+' / '+catalog.length)
 }
 input.oninput=draw;draw()
}
function howto(v){
 const items=tutorials().concat([
  ['改流量单位','Change units','状态栏选取单位并确认。跨公英制时原始数据不会自动换算。','Use the status bar to change units. Numeric inputs do not convert across systems.',97],
  ['换算偏移值','Convert offsets','在状态栏切换深度或高程，核对换算表后确认。负深度需先核查两端底高程。','Switch convention in the status bar. Check the preview and verify inverts if depths would be negative.',112],
  ['按时刻保存初态','Save a period as initial state','输出全部对象并运行，在热启动中选报告时刻，另存 HSF。用同一拓扑的工程加载。','Report all objects. Run and select a report period in Hot start, then save an HSF. Restore it into the same topology.',15],
  ['定位计算报错','Locate a solver error','按错误编号查询。根据报告中的对象编号或行号定位数据，修改后重新运行。','Search the error code. Use the object ID or line number to find its record, then correct it and run again.',98],
  ['导出可编辑地图','Export an editable map','打开地图导出并选择图层。CAD 线稿用 DXF，排版用 SVG。检查模型单位和范围。','Select layers in Map export. Choose DXF for CAD linework or SVG for layout. Check units and bounds.',14],
  ['复用对象属性','Reuse object properties','右键复制，再选同类型目标粘贴。附表可能包含多个条目，应用前逐项核对。','Right-click to copy, then paste into the same object type. Inspect the related records before applying.',115],
  ['保存工作区','Save a workspace','从项目菜单保存工程包，恢复时重新计算。另行妥善保存外部文件。','Save a workspace from Project and re-run on restore. Keep referenced files separately.',11]
 ])
 v.innerHTML=items.map(([z,n,a,b,i])=>`<details class="p7group"><summary>${T(z,n)}</summary><p>${T(a,b)}</p>${i===11?B('p7book',T('查看项目命令','View Project commands')):doBtn(Flow7Catalog[i-1][4],T('进入操作','Open tool'))}</details>`).join('')
 Q('#p7book').onclick=()=>Flow7.leave(()=>document.getElementById('files').click())
}
return {topics,howto,tutorial,menus,installMenu,status,copy,properties,copyObject,pasteObject,propertyCommand,saveResults,loadResults,wantsSave,offer,progress,hot,units,preferences,newRow,newId,reset,load,project,restore,config,digits,applyDefaults,choose,toggleBar,convertOffsets}
})();
