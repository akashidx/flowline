;window.HelpDesk7=(()=>{
'use strict'
const T=(a,b)=>tr(a,b),E=x=>esc(String(x??'')),button=(k,s)=>`<button type="button" class="op mini" data-act="${E(k)}">${E(s)}</button>`
const hints=[
[1,'计算思路','Concepts','先核对汇水边界、降雨时段和出流路径，再选择需要模拟的过程。保存一份未改动的模型作比较。','Check the contributing area, storm period and outlet path. Select the processes to simulate and keep a baseline.'],
[8,'图形对象','Map objects','从对象列表或地图选取编号，检查坐标及关联对象。先建下游节点，再指定排向或连接端点。','Select an ID in the list or on the map. Check coordinates and dependencies. Define downstream nodes before assigning outlets.'],
[24,'气象','Climate','先确定数据来源和时段，再检查降雨间隔、风速及温度单位。按月输入时从一月排到十二月。','Check source, dates, rainfall interval, wind and temperature units. Monthly values run from January to December.'],
[32,'水文与设施','Hydrology and LID','先建立参数对象，再通过编号分配到汇水区。检查设施总占地和汇入比例，避免重复统计。','Define the parameter set before assigning its ID to catchments. Check the occupied area and capture fraction for double counting.'],
[41,'水力与控制','Hydraulics','核对上游和下游。控制规则按条件、动作和优先级填写，运行后对照启停时刻和设定值。','Check endpoints. Define conditions, actions and priorities. Inspect control times and settings after a run.'],
[51,'水质','Quality','先定义污染物和浓度单位。按土地利用设置累积和冲刷，再分配用地比例及初始量。','Define pollutants and concentration units. Set buildup and washoff by land use before assigning coverage and initial loads.'],
[58,'表格数据','Tabular inputs','先选择数据用途，核对时间顺序或横坐标，再查看预览。文件时序应随项目一起传递。','Choose the data type. Inspect time order or the x-axis and review the plot. Include external series when sharing a project.'],
[62,'算法','Methods','检查单位、入渗和演算方法。水力步长与报告步长作用不同，缩短报告步长不会修复水力不稳定。','Check units, infiltration and routing. The reporting interval controls saved results. Reduce routing steps separately when assessing instability.'],
[73,'窗口与菜单','Workspace','F7 打开工作台。在原版功能索引中输入中英文名称。地图工具栏可在首选项中恢复。','Press F7 and search the SWMM index in either language. Restore hidden toolbars in preferences.'],
[88,'视图与精度','View and precision','选对象、变量和报告时刻，再核对单位。屏幕小数位只改变显示精度。','Choose an object, variable and report period. Check units. Display decimals do not change calculated values.'],
[98,'工程数据','Projects','先另存副本，核对单位声明、地图单位和输入文件位置。模型与结果文件分别保存。','Save a copy. Check flow and map units and input paths. Save the model and results separately.'],
[107,'对象操作','Object tools','在地图选中对象再打开工具。批量修改前检查目标数，关闭后可以撤销本次模型编辑。','Select an object first. Inspect the affected count for group edits. Undo model changes after closing the tool.'],
[121,'地图','Map','先确定坐标范围和单位。底图需与场地使用相同坐标基准，用一段已知距离校核比例。','Set the extent and units first. Use a common coordinate system for backdrop and site. Check a known distance.'],
[138,'求解与诊断','Run and diagnose','运行后查看状态报告，先处理第一条错误。核对水量连续性、警告和步长，再解释峰值。','Inspect the status report. Resolve the first error, then check continuity, warnings and time steps before interpreting peaks.'],
[147,'读取结果','Results','确认输出范围包括所需对象。选择变量与时间窗，区分保存时刻最大值和报告中的计算峰值。','Check the report selection, variable and time range. Maxima over saved intervals can differ from routing-step peaks.'],
[158,'排版输出','Print and copy','先激活要输出的视图，在预览中检查纸张、缩放和分页，再保存或选择打印机。','Activate the desired view. Check paper, scale and pagination in preview before saving or selecting a printer.'],
[164,'文件交换','File exchange','核对读取或写出方向，检查起止时间、单位和对象编号。重新打开模型后检查外部路径。','Verify input versus output, period, units and IDs. Check external paths after reopening.'],
[177,'外接工具','External tools','在本机选择可信程序。核对宏展开后的命令，对比隔离副本后再取用改动。','Choose a trusted local program. Review expanded arguments. Compare the separate copy before accepting any changes.'],
[180,'单位和参数','Units and reference','确认参数列使用的制式、适用条件和量纲。表中数值用于初估，实际取值需要场地资料。','Check the unit system, dimensions and conditions. Use reference values as starting points and check against site data.'],
[197,'对象属性','Properties','选定记录，核对名称、连接和参数。应用后检查工程中的关联行并复算。','Select a record and verify name, connectivity and parameters. Inspect related records and run again.'],
[210,'专业编辑器','Editors','选择对象或参数组，核对每个页面的单位。应用后可在模型数据中检查对应的区段。','Select an object or parameter set. Inspect units on each page. Verify its section in Model data after applying.'],
[224,'图形选项','Graph options','选择图窗和数据序列，调整轴范围、单位和图例。检查预览后再导出。','Select the panel and series. Adjust axes, units and legend. Inspect the preview before exporting.'],
[229,'入渗与入流','Infiltration and inflows','核对全局入渗方法。入流区分流量和污染物，检查时序、缩放系数及基线。','Check the global infiltration method. Distinguish flow from pollutant inflows and verify series, scale and baseline.'],
[240,'应用与分配','Assignments','按编号关联对象，复核计算时间和单位。用地比例按同一汇水区统计。','Match IDs, units and period. Review land-use fractions within each catchment.'],
[249,'绿色设施','LID controls','选择设施类型，逐层设置参数。再到设施组分配数量和单元面积，复核排水去向。','Choose the practice type. Configure its layers, then assign number and unit area. Check the drain destination.'],
[260,'地图样式','Map options','检查符号、名称或注记开关。当前缩放过小时，标注可能受可见比例限制。','Check symbols, names and labels. Some labels appear only above their zoom threshold.'],
[270,'工程选项','Project settings','检查对象、输出范围及开始结束时刻。默认值对新对象生效，已有对象应分别复核。','Review objects, reporting selection and start and end times. Defaults affect new objects. Check existing ones separately.'],
[285,'时序和统计','Time and statistics','按对象及变量选择数据，检查采样间隔、统计时间窗和单位，保留输入与导出表以便复核。','Select objects and variables. Check intervals, period and units. Keep inputs and exported tables for review.'],
[299,'错误与警告','Diagnostics','用报告中的数字编号搜索，查看对象名或行号。修正后重新模拟，警告也要逐条核对。','Search for the numeric code from the report. Check the object or line, correct it and rerun. Review warnings as well.']]
const hint=i=>hints.findLast(h=>h[0]<=i)
function entry(i){
 const row=Flow7HelpIndex[i-1],r=row[3],cat=Number.isInteger(r)?Flow7Catalog[r-1]:null
 return [cat?cat[4]:r,cat?T(cat[3],cat[2]):T(row[1],row[2]),hint(i)]
}
function browse(v){
 const box=document.createElement('section')
 box.innerHTML=`<div class="f7row">${button('topics',T('功能索引','Command index'))}${button('tables:181',T('参数参考','Reference'))}${button('lesson71',T('30 步课程','30 lessons'))}</div>
 <p class="hint">${T('按 SWMM 5.1.010 的 304 个帮助目录条目组织。展开一项，查看操作提示或前往本软件对应功能。','Browse 304 topics organized by the SWMM 5.1.010 contents. Expand a topic for guidance and its local tool.')}</p>
 <div class="f7row"><input id="h7query" type="search" aria-label="Search" placeholder="${T('搜名称、英文术语或序号','Search by name or number')}"><select id="h7group"><option value="0">${T('所有主题','All topics')}</option>${hints.map(h=>`<option value="${h[0]}">${T(h[1],h[2])}</option>`).join('')}</select></div><section id="h7items"></section>`
 v.replaceChildren(box)
 const q=s=>box.querySelector(s)
 function redraw(){
   const k=+q('#h7group').value,words=q('#h7query').value.toLowerCase().trim().split(/\s+/)
   const list=Flow7HelpIndex.filter(([i,z,n])=>(!k||hint(i)[0]===k)&&words.every(w=>(i+' '+z+' '+n).toLowerCase().includes(w)))
   q('#h7items').innerHTML=list.map(([i,z,n,r])=>{
     const [route,label,h]=entry(i),memo=window.Flow7Guidance?.[r]
     return `<details class="p7group"><summary>${i}　${E(T(z,n))}　<small>${E(T(n,z))}</small></summary><p>${E(T(h[3],h[4]))}</p>${lang==='zh'&&memo?`<p>${E(memo)}</p>`:''}${button(route,'→ '+label)}</details>`
   }).join('')||E(T('没有找到匹配主题','No matching topics'))
   Flow7.note(list.length+' / '+Flow7HelpIndex.length)
 }
 q('#h7group').onchange=q('#h7query').oninput=redraw;redraw();q('#h7query').focus()
}
// Resolve the actual visible selector after navigation. The command that
// opened a multi-page editor can refer to a different tab by the time F1 fires.
function visibleTopic(top){
 const tab=selector=>top.querySelector(selector+'[aria-pressed="true"]')?.dataset.tab
 if(top.id==='o7-interface')return 242
 if(top.id==='note72'){
   const owner=top.parentElement?.closest('#advanced7,#fe7')
   return owner&&visibleTopic(owner)
 }
 if(top.id==='fg72item')return 294
 if(top.id==='fg72dlg')return ({object:289,variable:290,scatter:278,line:293,events:288})[top.dataset.mode]
 if(top.id==='advanced7')return ({AQUIFERS:211,GROUNDWATER:229,GWF:230,CONTROLS:44,INFLOWS:237,DWF:238,RDII:239,PATTERNS:291,HYDROGRAPHS:298,LANDUSES:244,POLLUTANTS:270,BUILDUP:246,WASHOFF:247,LOADINGS:240,COVERAGES:243,TREATMENT:297,TEMPERATURE:215,EVAPORATION:216,ADJUSTMENTS:220,SNOWPACKS:285,REPORT:277,LID_CONTROLS:250,LID_USAGE:259})[tab('.a7-subtabs [data-tab]')]
 if(top.id==='opt7')return ({GENERAL:280,DATES:281,STEPS:282,DYNAMIC:283,FILES:284})[tab('nav [data-tab]')]
 if(top.id==='fe7'||top.matches('.fe-zoom')){
   const parent=top.id==='fe7'?top:document.querySelector('#fe7[open]')
   return ({'[TITLE]':98,'[XSECTIONS]':222,'[CURVES]':223,'[TIMESERIES]':292,'[INFILTRATION]':232})[parent?.querySelector('header small')?.textContent.trim()]
 }
 if(top.id==='combine7')return 241
 if(top.matches('#dialog.ex7'))return 137
 if(top.matches('#dialog.m7'))return ({m7tabstyle:261,m7tabimage:212,m7tabextent:260,m7tablegend:248,m7tabquery:231,m7tablabel:265,m7tabdelete:231})[top.querySelector('[id^=m7tab][aria-pressed=true]')?.id]
 if(top.id==='f7'){
   if(top.dataset.page==='tools')return top.querySelector('#f7edittool #tn7')?295:179
   return ({prefs:96,defaults:273,copy:163})[top.dataset.page]
 }
 if(top.id==='f7selectRoute')return top.querySelector('input[type=search]')?294:271
 if(top.id==='flow7plots'){
   const panel=document.activeElement?.closest('.fp7panel')||top.querySelector('.fp7active')
   return ({line:293,scatter:278,object:289,variable:290,profile:154})[panel?.dataset.type]
 }
 if(top.id==='flow7analytics')return top.querySelector('#fa7calibration[aria-pressed=true]')?169:288
}
const specific={
 242:['核对接口类型和文件方向。读取已有数据和保存本次输出使用不同文件，检查路径、时段与单位后再确认。','Check the interface type and direction. Use separate files for existing inputs and new outputs. Review the paths, dates and units before accepting.'],
 137:['先选择导出格式，确认范围、地图单位和可见图层。另存后用接收程序核对坐标、文字和比例。','Choose an export format. Review the extent, map units and visible layers. Check coordinates, labels and scale in the receiving application.'],
 212:['选择底图后，按场地坐标设置边界或读取配准数据。用两个已知点检查比例和位置。','Choose a backdrop, then set the site bounds or load georeferencing. Use two known points to check position and scale.'],
 248:['先选对象和变量，检查分级、色带与单位。核对图例覆盖的数值范围。','Select an object type and variable. Check class limits, colors, units and the range represented by the legend.'],
 260:['按地图单位输入范围，核对左下角和右上角。改变显示范围不会转换原始模型坐标。','Set the bounds in map units. Check the lower left and upper right corners. Adjusting the extent does not convert model coordinates.'],
 265:['输入标注文字并选择地图位置。核对字号和显示比例，保留真实对象编号便于追溯。','Enter the label and choose its position. Check size and display scale, retaining the original object ID for reference.'],
 44:['按规则依次检查条件、执行动作与优先级。先核对被控对象编号，再预览写入的控制文本。','Check each condition, action and priority. Verify the target ID and review the rule text before applying.'],
 96:['选择显示和编辑偏好。调整显示精度后，用原始结果核对读数。','Choose display and editing preferences. Compare rounded displays against the original values.'],
 154:['选起点和终点，核对路径中的管号。运行前只能读几何，运行后切换保存时刻查看水位。','Choose both ends and check the link IDs. Before a run only geometry is available. After a run select saved times to inspect water levels.'],
 163:['先激活一个视图。复制前核对格式和范围，图形与数值表可用的格式不同。','Activate a view first. Check the format and range before copying. Charts and data tables offer different formats.'],
 179:['在本机工具清单中选择项目，检查程序来源和调用参数后再运行。','Select a local tool and verify its source and arguments before running it.'],
 211:['检查含水层的孔隙率、田间持水量和导水率。另在地下水连接中指定使用它的汇水区。','Check porosity, field capacity and conductivity. Assign the aquifer to a subcatchment in the groundwater connection.'],
 215:['选择气温来源，核对时序或气象文件的起止时间。另检查风速和融雪参数的单位。','Choose a temperature source and check its dates. Verify the units for wind and snowmelt parameters.'],
 216:['先选择蒸发来源，再检查速率单位和时段。核对是否只对干燥时段计算蒸发。','Select the evaporation source and check rate units and dates. Check whether evaporation applies only during dry periods.'],
 220:['从一月到十二月逐项核对。温度等调整量与降雨等倍率不能混用。','Check January through December in order. Distinguish offsets such as temperature from factors such as rainfall.'],
 222:['选择断面形状，按图核对尺寸及并行管数。检查断面使用的长度单位。','Choose a cross section and check the dimensions, length units and number of parallel barrels.'],
 223:['先选曲线类型，再按横、纵轴含义输入点列。核对预览和原始点表，特别留意泵曲线的坐标方向。','Choose the curve type before entering points. Compare axes and values with the source table, especially for pump curves.'],
 229:['将汇水区连接到含水层与受水节点，核对地表高程、地下水位及节点高程基准。','Connect the subcatchment to an aquifer and a receiving node. Check the datum for surface, groundwater and node elevations.'],
 230:['选择汇水区和地下水交换类型，检查公式中的变量、单位及括号。','Select the subcatchment and groundwater flow type. Check variables, units and parentheses in the equation.'],
 232:['先确认项目使用的入渗方法，再逐区核对参数名称和单位。不同方法的参数不能直接套用。','Check the project infiltration method first. Review parameter names and units for each subcatchment. Values depend on the method.'],
 237:['指定节点和流量或污染物，检查时序、基线、倍率与浓度或质量单位。','Choose a node and flow or pollutant. Check the series, baseline, multiplier and concentration or mass units.'],
 238:['选择节点与流量或污染物，设置平均值和时段模式，核对模式对平均值的影响。','Choose a node and flow or pollutant. Check the average value and the time patterns that modify it.'],
 239:['选受水节点、单位线组和受雨面积。核对公顷或英亩单位及雨量计时段。','Select the receiving node, unit hydrograph group and contributing area. Check hectares or acres and rain gage dates.'],
 240:['指定汇水区和污染物，输入模拟开始时的积累质量并核对单位。','Choose the subcatchment and pollutant. Check the initial buildup mass and its units.'],
 241:['选择两份汇流接口文件，核对流量单位、节点编号、记录时刻和水质列。请将合并结果另存。','Select two routing interface files. Check flow units, node IDs, timestamps and pollutant columns. Save the combined output separately.'],
 243:['按汇水区分配土地利用比例。核对每类面积占比和合计值。','Assign land use percentages by subcatchment and check each share and their total.'],
 244:['先定义用地类型与清扫参数，再分别配置污染物累积和冲刷。到用地占比页分配给汇水区。','Define a land use and sweeping settings. Check pollutant buildup and washoff, then assign percentages to subcatchments.'],
 246:['选择用地、污染物与累积函数，核对各项系数的含义及面积或路缘长度基准。','Choose land use, pollutant and buildup function. Check coefficient units and the basis in area or curb length.'],
 247:['指定用地、污染物和冲刷函数，按所选函数核对参数单位与去除率。','Select land use, pollutant and washoff function. Check the units for that function and review removal efficiencies.'],
 250:['选择设施类型，逐层检查厚度、孔隙与导水参数。到分区布设页确认数量和单元面积。','Choose the control type and review thickness, voids and conductivity by layer. Check the number and area of units under LID usage.'],
 259:['选择汇水区和设施，核对单元面积乘数量、分区可用面积及接收的不透水径流比例。','Choose the subcatchment and control. Compare area per unit times count with available area and check the fraction of impervious runoff treated.'],
 270:['核对污染物名称及浓度单位，再设置降雨、地下水等来源浓度和衰减。','Check the pollutant name and concentration units before reviewing source concentrations and decay.'],
 273:['核对自动编号及新对象默认属性。修改默认值后请另查已有对象。','Review automatic IDs and defaults for new objects. Check existing objects separately.'],
 277:['核对要保存的汇水区、节点与管段。缺少输出的对象无法从文件中恢复完整时序。','Check the subcatchments, nodes and links selected for output. An omitted series cannot be restored from that output.'],
 278:['为 X、Y 轴分别选择对象与变量，应用时间范围。每个点来自同一保存时刻，不能据散点推断因果。','Select an object and variable for each of X and Y. Apply the range. Each pair uses a common saved time and does not establish causation.'],
 280:['选择计算过程、入渗方法与管网演算方式。核对哪些过程可用，再设置时段和步长。','Choose processes, infiltration method and flow routing. Review enabled processes before setting dates and steps.'],
 281:['检查模拟起点、报告起点和结束时间。核对降雨时序是否覆盖这一时段。','Check the simulation start, reporting start and end time. Verify that rainfall covers the selected dates.'],
 282:['核对干时、湿时、管网演算和报告步长。缩短报告步长可增加保存点，但不能修复演算不稳定。','Check dry, wet, routing and reporting steps. A shorter reporting interval saves more points but cannot correct routing instability.'],
 283:['先确认选用动力波，再检查可变步长、收敛条件与迭代次数。运行后核对未收敛记录。','Confirm dynamic wave routing, then check variable steps, convergence settings and iteration count. Inspect non-convergence after the run.'],
 284:['选择接口文件类型和读写方向。核对项目单位、文件位置和时间范围，另存输出。','Choose the interface file type and read or write direction. Verify units, location and time range. Save outputs separately.'],
 285:['按可清扫铺装、其他硬地与透水地检查积雪参数，再核对移雪去向及比例。','Check snow parameters on plowable pavement, other impervious and pervious surfaces. Review removal destinations and fractions.'],
 288:['选择对象、变量、分组与统计量。设置阈值后点“更新分析”。切换选项也会更新分析。关闭会保留已应用的设置，放弃未提交的输入。','Choose object, variable, period and statistic. Apply the filters after editing thresholds. Changing a selector also updates the analysis. Closing keeps applied settings and discards pending entries.'],
 289:['选定单个对象，勾选要并排读取的变量，使用箭头调整列序。修改起止时刻后点“应用”。','Choose one object, select its variables and reorder the columns with the arrows. Apply the start and end times.'],
 290:['选定单个变量，勾选对象或从地图加一列，使用箭头调整对象次序。修改起止时刻后点“应用”。','Choose one variable and select objects or add a column from the map. Use the arrows to reorder objects. Apply the selected time range.'],
 291:['选择月、星期或小时等时段模式，依次填写倍率并检查顺序。','Choose a monthly, daily or hourly pattern and check each multiplier in order.'],
 292:['核对日期、时刻及数值的单位和顺序。用点表预览检查空档和异常值。','Check dates, times, units and order. Preview the input table to find gaps or unexpected values.'],
 293:['逐条选择对象和变量，点“增加对比序列”进行比较。修改起止时刻后点“应用”。图窗直接更新，关闭会丢弃本窗临时选择，收起则暂时保留。','Select an object and variable for each series. Use Compare series to add another. Apply the time range. Changes appear immediately. Close discards this view and Keep retains it temporarily.'],
 294:['点选地图上的单个对象，或输入编号查找。在列表核对编号后确认。取消会保留原选择。','Pick one object on the map or search by ID. Verify the ID in the list before accepting. Cancel keeps the previous selection.'],
 295:['核对工具名称、程序路径和参数。保存前检查调用对象，确认来源可信后再手动运行。','Check the tool name, executable path and arguments. Verify the target and its source before running the tool manually.'],
 297:['选择处理节点和污染物，区分出流浓度与去除比例，再检查表达式和单位。','Choose the treatment node and pollutant. Distinguish effluent concentration from removal fraction and check the expression and units.'],
 298:['选择雨量计和单位线组，核对月份、响应分量与 RTK 参数，再到 RDII 指定接收节点和面积。','Choose the rain gage and unit hydrograph group. Review months, response components and RTK values. Assign a receiving node and area in RDII.']
}
function contextual(top){
 if(!top)return false
 if(top.id==='h7context')return true
 const known={f7:73,advanced7:210,fe7:210,manage7:107,opt7:139,lidGroup7:258,combine7:241,flow7plots:152,flow7analytics:157,f7appearance:224,f7selectRoute:271,f7profileFile:271,fa7stage:105,fa7stationEdit:169,f7preview:161,m7moreEdit:231}
 let i=known[top.id]||(top.matches('.fp7')?158:top.matches('.fa7modal')?169:top.matches('.f7fig')?152:top.matches('.ar7')?196:top.matches('.ch7,.ch7extra')?296:top.matches('.ex7')?137:top.matches('.m7again')?231:top.querySelector('#m7tabstyle')?261:0)
 const route=top.id==='f7'?top.dataset.page:top.dataset.flowRoute
 if(route&&top.id!=='f7preview') i=Flow7HelpIndex.find(r=>entry(r[0])[0]===route)?.[0]||i
 i=visibleTopic(top)||i
 if(!i)return false
 const [k,label,h]=entry(i),memo=window.Flow7Guidance?.[Flow7HelpIndex[i-1][3]],d=document.createElement('dialog')
 const draft=top.id==='fg72dlg',item=top.id==='fg72item'
 const detail=draft?T('这里的更改暂不生效。选好对象、变量及保存时段后，点“确定”一次应用所有设置。取消或按 Esc 保留原窗口。','Edits here are provisional. Choose the objects, variables and time range. OK applies all changes at once. Cancel or Esc leaves the original window unchanged.'):
 item?T('选对象和变量，核对图例和纵轴。接受只会更新外层草稿。取消本条不会改变其他序列。','Select the object and variable and check the legend and axis. Accept updates the draft only. Cancel leaves other series intact.'):
 specific[i]?T(...specific[i]):{
  105:T('先暂存资料，模拟后在校准对照中选择对应变量和对象，再登记资料。','Stage observations before running. In Calibration, select the variable and object and register the staged data.'),
  169:T('核对站点编号、观测单位和时区。数据缺口保留为空，不能作为零。','Check station ID, units and time zone. Leave missing observations blank.'),
  271:T('先选上游起点、下游终点，再查找路径。检查沿途管段方向，保存路径后可在剖面工具中恢复。','Select upstream and downstream nodes and find a path. Verify link directions. Saved paths can be reopened in the profile tool.'),
  296:T('断面按从左岸到右岸输入距离和高程，先核对两岸的分界位置，再查看断面图。','Enter stations and elevations from left to right. Check bank stations, then inspect the cross-section plot.'),
  231:T('先圈选地图范围，按对象类型或标签过滤。预览实改数量，应用后再决定是否继续。','Outline the map area, filter by type or tag and inspect the affected count. Apply and choose whether to continue.')
 }[i]
 d.id='h7context'
 d.style.cssText='max-width:min(510px,85vw);padding:25px;color:#153a37;border:1px solid #a8c4bd;border-radius:14px;box-shadow:0 15px 64px #142c3744;line-height:1.7'
 d.innerHTML=`<small>FLOWLINE　/　F1</small><h2>${E(top.querySelector('h2,h3')?.innerText||top.getAttribute('aria-label')||label)}</h2><p>${E(detail||T(h[3],h[4]))}</p>${lang==='zh'&&memo?`<p>${E(memo)}</p>`:''}<p>${T('只关闭帮助即可继续刚才的操作。更多说明见 F7 → 帮助主题。','Close this help to resume editing. For more, press F7 and open Help topics.')}</p><div style="display:flex;gap:10px"><button class="op" id="h7book">${T('图解手册','Illustrated guide')}</button><button class="op go" autofocus>${T('继续操作','Resume')}</button></div>`
 d.dataset.topic=String(i)
 d.querySelector('small').textContent+=' · '+T(Flow7HelpIndex[i-1][1],Flow7HelpIndex[i-1][2])
 document.body.append(d);d.onclose=()=>d.remove()
 d.querySelector('.go').onclick=()=>d.close()
 d.querySelector('#h7book').onclick=()=>api('guide7').catch(err=>toast(err.message,true))
 d.showModal();return true
}
return {browse,contextual,entry}
})()
