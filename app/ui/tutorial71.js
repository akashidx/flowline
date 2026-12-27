/* Original Brookside exercises in the sequence of the SWMM 5.1 tutorial.
   Only built-in examples, project fields and local application commands are used.
   Course state has no file paths, model strings or readings and lives in memory. */
;window.Lesson71=(()=>{
 'use strict';
 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pair=(zh,en)=>[zh,en],fmt=n=>String(n).padStart(2,'0');
 const chapter=[
  [1,'认识场地','Set up'],[5,'在图上建模','Draw'],[10,'核对参数','Inputs'],
  [15,'水力对照','Routing'],[22,'追踪水质','Quality'],[28,'多场雨','Two storms']
 ];
 const rows=[];
 function step(action,zh,en,verb,btn,how,doEn,see,expect){
   rows.push({action,title:pair(zh,en),button:pair(verb,btn),how:pair(how,doEn),see:pair(see,expect)});
 }
 step('base','一场雨最后去了哪里？','Where does the rain go?','打开溪畔社区','Open Brookside',
  '先保存自己的工作，再打开教学模型。找出蓝色雨量计 RG1、绿色汇水区 S1 和最右侧排口 Out1。先猜一猜哪一个会最早出现流量。',
  'Save your work, then open the teaching project. Locate rain gage RG1, catchment S1 and the outfall Out1 at the right. Which should show flow first?',
  '雨量计记录雨强，汇水区产生径流，管网把水带到排口。练习使用虚构场地，所有对照值按随附模型计算。',
  'The gage supplies rainfall, the catchment produces runoff, and the network conveys it. The site is fictional. Reference results come from the bundled models.');
 step('summary','先清点这张场地图','Read the site inventory','打开项目摘要','Project summary',
  '在项目摘要中记下总汇水面积、节点和管段数。再回地图找 S1 的出流连线，对照它排往哪一口井。',
  'Record the total area and node and link counts in Project summary. Return to the map and follow the outlet line from S1 to a junction.',
  '12 个汇水区合计 29.0428 ha。11 个检查井加 1 个排口共 12 个节点，另有 11 条管道。S1 排入 J3。',
  'The 12 catchments cover 29.0428 ha. Eleven junctions and one outfall make 12 nodes. There are 11 conduits. S1 drains to J3.');
 step('opts:GENERAL','给雨量、长度和时间定单位','Check units and time','查看模拟选项','Simulation options',
  '在常规页确认流量单位 LPS 和入渗方法 HORTON。在日期页核对 2024 年 7 月 16 日 08:00 至 12:00，再看时间步长页。先不改值。',
  'Check LPS and HORTON on General. On Dates, verify 16 July 2024 from 08:00 to noon. Review Time steps without changing the entries.',
  '流量用 L/s，面积用 ha，管长用 m。报告每 5 分钟保存一次，水力演算步长设为 5 秒。保存点不包括内部每一小步。',
  'Flow is in L/s, catchment area in ha, length in m. The reporting interval is 5 minutes and the routing step setting is 5 seconds. Most internal steps are not stored.');
 step('map7:134','让地图能读出编号','Make IDs legible','地图显示选项','Map display',
  '在地图显示选项中查看节点编号、汇水区编号和管段编号。调整字号，放大 J3 附近，找出连向 J4 的管段。',
  'Inspect node, subcatchment and link ID switches. Adjust the text size, then zoom near J3. Identify the conduit towards J4.',
  '从 J3 至 J4 是 P3。未加载结果时箭头表示模型定义方向。显示管段流量时，负值可能让箭头反向。',
  'P3 runs from J3 to J4. Before a run, arrows show the model orientation. In a flow map, negative discharge can reverse an arrow.');
 step('draw:SUBCATCHMENTS','勾出一块汇水区','Trace a catchment','绘制汇水区','Draw catchment',
  '在教学副本图边空白处顺次点三个以上角点，点「闭合汇水区」。查看自动关联的雨量计和出口。按 Ctrl+Z 撤回本次绘图。',
  'In the teaching copy, click three or more corners in an empty margin. Choose Close polygon. Check the assigned gage and outlet, then undo once with Ctrl+Z.',
  '新分区会先接到附近节点。最近的井不一定是现场排水口。撤销后应回到 12 个分区。',
  'The new area initially drains to a nearby node. Verify the real outlet separately. Undo should restore 12 catchments.');
 step('draw:JUNCTIONS','为新支路放两个井点','Place two junctions','添加检查井','Add junction',
  '在空白处放一口井，按 Esc。再点地图工具栏的「节点」，在旁边放第二口井。记下两个编号，暂时保留。',
  'Place one junction in a blank area and press Esc. Choose Node on the map toolbar and place another nearby. Note both IDs and keep them for the next step.',
  '地图多出两个点。默认井底标高与最大深度必须逐项核对。两个点还没有管道连接，先不要运行。',
  'You have two new points. Their invert elevations and maximum depths still need checking. They are disconnected, so hold off running the model.');
 step('draw:CONDUITS','把井和管连成一条支路','Connect the junctions','连接管道','Draw conduit',
  '点第一口新井，再点第二口。要添加转角，可在两井之间先点一次空白处。检查起点和终点。练习后依次撤销新增管道和两个新井。',
  'Click the first new junction and then the second. An intermediate click in blank space adds a bend. Check the ends. Undo the conduit, then both new nodes.',
  '管道两端必须引用节点。折点改变平面路线，不会新建检查井。若不确定撤销顺序，重新打开教学模型。',
  'Both ends refer to nodes. A bend changes the drawn route without adding a junction. Reload the teaching model if your undo history differs.');
 step('draw:RAINGAGES','增加一只雨量计','Add a rain gage','布置雨量计','Place a gage',
  '在场地边缘单击放置雨量计，按 Esc。与 RG1 对比编号及引用的雨量序列。检查后撤销新增雨量计。',
  'Place a gage at the edge of the site and press Esc. Compare its ID and rainfall series reference with RG1, then undo the new gage.',
  '多一个雨量计图标并不会改变 S1 的降雨。还需要在 S1 属性中指定它，并让它使用有效的降雨记录。',
  'A second gage symbol alone does not change rainfall in S1. Assign the gage to S1 and supply valid rainfall data before using it.');
 step('map','移动井点后复核管长','Move a node and check length','选择与移动','Select and drag',
  '选中 J3，记下坐标和 P3 的管长。只在练习副本中轻拖 J3，查看 P3，再撤销。检查是否启用了自动长度。',
  'Select J3. Note its coordinates and the length of P3. In the practice copy, drag J3 slightly, inspect P3, then undo. Check the auto-length setting.',
  '原 J3 位于 (252, 413)，P3 长 101.9 m。自动长度开关影响移动时是否更新长度。恢复后核对原值。',
  'J3 starts at (252, 413) and P3 is 101.9 m long. Auto-length determines whether a move updates length. Check the original values after undo.');
 step('audit','核对对象属性，再开始算','Review model inputs','运行模型检查','Check inputs',
  '在地图点选 J3，找到属性中的井底标高 17.6 m 和最大深度 3 m。试填 3.1 后改回 3，再运行模型检查。若还有草图，回第 1 步重开示例。',
  'On the map, select J3. Find its invert of 17.6 m and maximum depth of 3 m. Try entering 3.1 and restore 3. Run the input checks. Reload step 1 if sketches remain.',
  '输入检查有助于找出漏填或断开的引用。即使没有报错，也要核实单位、流向和关键高程。',
  'Checks can expose missing entries and broken references. A clean check alone cannot establish correct units, directions or elevations.');
 step('data:SUBCATCHMENTS','把 S1 的数字换成场地面积','Translate S1 into square metres','查看汇水区表','Catchment data',
  '在 S1 行核对雨量计、出口、面积和不透水率。用 2.8924 ha 乘 10,000，再取其 25%。',
  'Read the gage, outlet, area and impervious percentage on row S1. Multiply 2.8924 ha by 10,000, then take 25% of the result.',
  'S1 使用 RG1，排往 J3。总面积 28,924 m²，其中不透水部分 7,231 m²。宽度 170.1 m 是汇流参数。',
  'S1 uses RG1 and drains to J3. Its 28,924 m² includes 7,231 m² of impervious area. Width 170.1 m is a runoff parameter.');
 step('plots:profile','读懂逆坡管段','Spot an adverse slope','查看纵剖面','Profile plot',
  '在地图选取两点，先 J8 后 J4，确认路径。对照两端井底，查看 P8 的长度与起终点偏移。',
  'Pick J8 and then J4 on the profile map and accept the route. Compare invert levels. Check length and end offsets on P8.',
  'P8 长 126.6 m，零偏移，沿定义方向从 16.1 m 升至 16.7 m。这个 0.6 m 逆坡会影响第 15 步选择演算方法。',
  'P8 is 126.6 m long with zero offsets. Its invert rises from 16.1 m to 16.7 m. This 0.6 m adverse slope matters in step 15.');
 step('editor:TIMESERIES','读出十分钟内下了多少雨','Read a ten-minute rainfall depth','查看降雨序列','Rainfall series',
  '打开 Storm 的点表，找 08:50 的 74。再看 RG1 使用 INTENSITY，记录间隔 0:10。算出这一段的雨深。',
  'In the Storm point table, find 74 at 08:50. RG1 uses INTENSITY with a 0:10 interval. Calculate the rainfall depth for that interval.',
  '74 mm/h 乘 10/60 h 约为 12.333 mm。原模型从 08:00 开始，10:00 这条记录为零。',
  '74 mm/h times 10/60 h gives about 12.333 mm. The original storm starts at 08:00 and its 10:00 record is zero.');
 step('as','留下可回到的基准','Keep a baseline','另存 INP','Save INP as',
  '先确认第 5 至 9 步的草图已撤销。若要保留练习，用新文件名另存 INP。可以从「项目 → 打开 INP」重新查看。',
  'Make sure the drawing exercises in steps 5–9 are undone. To keep your work, save under a new INP name. Reopen it through Project → Open INP.',
  'INP 存放模型输入。重新打开后要再运行才有结果。若曾修改其他参数，后续用专门的试算副本对照。',
  'An INP stores model inputs. Run it again to obtain results after reopening. Use the prepared comparison copies if you changed other inputs.');
 step('kin','为什么原支路不能直接跑运动波？','Why would kinematic routing fail?','打开运动波练习副本','Open kinematic copy',
  '用下方按钮打开独立副本。副本已将 J8 井底设为 17.1 m，演算方法设为 KINWAVE。核对新坡向后点「运行模拟」。后面第 16 至 20 步沿用该结果。',
  'Open the prepared copy. Its only changes are a J8 invert of 17.1 m and KINWAVE routing. Check the new slope and run the model. Keep this result through step 20.',
  '若只切换方法，P8 会触发 ERROR 115。练习副本由 17.1 m 降至 16.7 m，可正常计算。该标高只为比较方法而设，不能改动实测高程来消除报错。',
  'Changing the routing method alone triggers ERROR 115 on P8. The exercise drops from 17.1 to 16.7 m. This is a controlled experiment. Never alter surveyed levels just to clear an error.');
 step('tab:table','先对齐保存时刻','Line up the saved instants','查看数据表','Results table',
  '在按时间的数据表中选全系统、地表径流量。查第一行、最后一行和第 12 行。记录时刻与单位。',
  'In the table by time, select System and Runoff rate. Check the first row, the last row and row 12. Record the time and units.',
  '本例有 47 个保存点，从 08:05 至 11:55。第 12 行对应 09:00，径流约 3,275.839 L/s。起算时刻不在表内。',
  'There are 47 saved instants, 08:05 to 11:55. Row 12 is 09:00 with about 3,275.839 L/s. The simulation start is not a saved sample.');
 step('tab:report','先查水量平衡，再看最大出流','Check balance before peaks','查看运行报告','Run report',
  '搜索 Flow Routing Continuity，记录演算平衡误差。再找 Outfall Loading Summary，抄下 Out1 的 Max Flow 和 Total Volume。',
  'Find Flow Routing Continuity and note the routing error. Then read Max Flow and Total Volume for Out1 in Outfall Loading Summary.',
  '运动波副本的演算误差为 0.235%，排口报告峰 3,170.17 L/s，累计 10.031 百万升。第 21 步将用同一管网几何复核。',
  'The kinematic copy reports 0.235% routing error, 3,170.17 L/s at Out1 and 10.031 million litres in total. Keep these for step 21.');
 step('animation','定位峰值附近的分区','Locate the contributing areas','查看地图时钟','Map clock',
  '在地图下方选汇水区的地表径流量。把时间调到 09:00，再向后两步至 09:10，选取 S1 比较读数。',
  'On the map choose catchment runoff rate. Go to 09:00, move two saved steps forward to 09:10 and inspect S1.',
  'S1 在 09:10 的保存峰约 187.430 L/s，比全场的保存峰晚 10 分钟。不同分区峰值不能直接相加。',
  'S1 peaks at about 187.430 L/s at 09:10, ten minutes after the system peak. Peaks from different times cannot be added.');
 step('plots:line','把末端管流量画成线','Plot the last conduit','打开过程线','Open time series',
  '选管段 P11、流量。用时间游标找 09:00，记下报告时刻的最大值。再和第 17 步的排口报告峰比较。',
  'Choose link P11 and Flow rate. Move the cursor to 09:00 and note the maximum stored rate. Compare it with the outfall peak from step 17.',
  'P11 保存峰约 3,059.852 L/s。排口报告峰来自内部步的另一项统计。先分清对象和取样时钟再比较。',
  'P11 has a saved maximum of about 3,059.852 L/s. The outfall summary uses an internal-step statistic. Identify the object and sampling clock before comparing.');
 step('plots:profile','沿一条支路看水位','Follow a profile','打开纵剖面','Open profile',
  '在图窗点「在地图选取两点」。从 J8 到 Out1，先查看自动路径，再将时钟设为 09:00。核对哪一口井的井底已调整。',
  'In the profile view choose Pick two on map. Select J8 then Out1. Check the route, set the clock to 09:00 and identify the changed invert.',
  '依次经过 P8、P4、P5、P7、P11。J8 的井底为 17.1 m，保存水深约 0.332 m。井内水深不能当作街面积水深。',
  'The route follows P8, P4, P5, P7 and P11. J8 has an invert of 17.1 m and about 0.332 m saved depth. This does not measure street flooding.');
 step('dyn','只切换演算方法','Change routing only','打开同高程动态波副本','Open matched dynamic copy',
  '记下第 17、19 步的结果。打开同高程副本，确认 J8 仍为 17.1 m，方法已切换为 DYNWAVE，再运行。再查 Out1 和 P11。',
  'Keep your readings from steps 17 and 19. Open the matched copy, check J8 remains at 17.1 m and run DYNWAVE. Inspect Out1 and P11 again.',
  '动态波的 Out1 报告峰为 3,149.97 L/s，P11 保存峰约 3,036.816 L/s。这里只比较算法，井底保持相同，不能据此声称完成了工程改造。',
  'The dynamic Out1 peak is 3,149.97 L/s and the P11 saved peak about 3,036.816 L/s. This comparison changes the method while holding geometry fixed. It does not demonstrate a site improvement.');
 step('quality','从水量转向污染物质量','Switch to pollutant mass','打开水质与冲刷示例','Open Water quality',
  '另存需要保留的试算，再打开内置「水质与冲刷」。项目摘要中找污染物与用地。这个示例重新使用原始溪畔社区的高程。',
  'Keep any practice work you need, then open the Water quality demo. Find pollutants and land uses in Project summary. This model uses the original Brookside elevations.',
  '应各有一项，名称分别是 TSS 和 Urban。不要把第 21 步调整后的排口峰当作本例的流量。',
  'There is one pollutant, TSS, and one land use, Urban. Do not carry the modified outfall peak from step 21 into this example.');
 step('adv:POLLUTANTS','核对悬浮物单位','Check the solids unit','查看污染物','Pollutants',
  '选择 TSS，查看浓度单位并确认降雨中的输入浓度。若想练习新增，先记下原行，再用取消退出编辑器。',
  'Select TSS, read the concentration unit and check the rainfall concentration. To rehearse adding a row, note the original first and cancel rather than applying edits.',
  '浓度单位是 mg/L，示例雨水浓度为零。质量负荷还取决于流量与持续时间，不能把浓度数值直接写成千克。',
  'The unit is mg/L and rainfall concentration is zero. Mass loading also depends on flow and duration. A concentration value alone is not kilograms.');
 step('adv:LANDUSES','找出冲刷规则属于哪种用地','Identify the land-use class','查看土地利用','Land uses',
  '选 Urban，查看清扫设置。在副本中练习添加另一种用地名称后取消。留意什么名字会在后两步重复出现。',
  'Select Urban and inspect sweeping settings. Rehearse adding a class in the copy, then cancel. Follow the name Urban through the next two steps.',
  '命名用地后还要关联冲刷规则和覆盖比例。这里仅有 Urban，便于分清每条输入的作用。',
  'A land use needs a washoff rule and coverage assignment. A single class, Urban, makes that sequence easy to trace.');
 step('adv:WASHOFF','区分累积和冲刷','Separate buildup from washoff','查看冲刷规则','Washoff rules',
  '核对 Urban、TSS、EMC 与系数 75，再看污染物累积表。找出本例选择的浓度模型，不要补填不存在的累积量。',
  'Check Urban, TSS, EMC and coefficient 75. Inspect the buildup table too. Identify the concentration model without inventing a missing buildup mass.',
  '本例用事件平均浓度 75 mg/L，未单设累积函数。按该系数，1 m³ 地表水对应 75 g。这个演示值不适合作为场地实测值。',
  'This example uses an event mean concentration of 75 mg/L without a separate buildup function. At that value 1 m³ carries 75 g. Treat it as a demonstration input.');
 step('adv:COVERAGES','按分区分配用地','Assign coverage by catchment','查看用地覆盖','Land-use coverage',
  '核对 S1 的用地及百分比，再与第 11 步的不透水率对照。数一下 S1 至 S12 共有几条分配记录。',
  'Read the land use and percentage for S1. Compare with the impervious fraction from step 11. Count coverage assignments for S1 through S12.',
  '共有 12 条，每区均为 Urban 100%。S1 的不透水率仍为 25%。用地比控制污染物来源，硬化比例参与产流计算。',
  'There are 12 rows, each with 100% Urban. S1 is still 25% impervious. Coverage assigns a pollutant source while imperviousness affects runoff.');
 step('simulate','核算一场雨带走的 TSS','Check the TSS mass','运行当前模型','Run active model',
  '先看上方模型是否为水质示例，再运行。打开报告，先找 Subcatchment Washoff Summary 的 S1，再看 Outfall Loading Summary 的 Out1。',
  'Check that the Water quality demo is active, then run. In the report find S1 in Subcatchment Washoff Summary and Out1 in Outfall Loading Summary.',
  'S1 的 TSS 冲刷总质量为 55.775 kg，Out1 输出 752.111 kg。前者是一块地，后者承接多区。不要把两者之差当成处理量。',
  'S1 contributes 55.775 kg TSS, while Out1 releases 752.111 kg from multiple areas. Their difference is not a treatment estimate.');
 step('twice','把两场雨放进连续一天','Run two storms across one day','打开双雨练习副本','Open two-storm copy',
  '打开单独的 24 小时练习副本。查 Storm，第二场是第一场整体延后 8 小时，16:00 开始。核对次日 08:00 结束，再运行。',
  'Open the 24-hour exercise copy. Inspect Storm. The second storm repeats the first eight hours later, at 16:00. Confirm an 08:00 finish the next day and run.',
  '原高程、动态波，连续运行不重置土壤状态。保存 288 个时刻。RPT 总雨深 104.333 mm，第二场前保留第一场影响。',
  'This uses the original levels and dynamic wave routing, without resetting soil state. There are 288 saved instants and 104.333 mm of reported rainfall.');
 step('analytics:events','用两个事件读超越频率','Read a two-event exceedance plot','打开事件统计','Event statistics',
  '选全系统、地表径流量、独立事件、最大值。把值阈值填 1000 L/s，累计阈值填 0，最短分隔时间填 1 h。更新分析，切换事件表和超越频率。',
  'Choose System, Runoff rate, Independent events and Maximum. Set the value threshold to 1000 L/s, total threshold to 0 and minimum separation to 1 h. Apply, then compare the event table and Exceedance.',
  '保存峰为 3,275.839 与 4,047.725 L/s。两场中有一场达到较大的值，样本超越频率为 50%。一天的练习不足以估计重现期。',
  'Stored peaks are 3,275.839 and 4,047.725 L/s. One of the two reaches the higher value, giving 50% sample exceedance. One exercise day cannot establish return periods.');
 step('plots:line','把证据交给下一位设计师','Hand over the evidence','整理过程线','Prepare the chart',
  '选全系统地表径流量，点图表定制，加标题「两场等量雨 · 5 分钟保存」。另存 SVG 或在打印与复制中预览。把同一时段的 CSV 和报告一起核对。',
  'Plot System runoff rate and use Options to title it “Two equal storms · 5-minute samples”. Export SVG or preview via Print & copy. Check the CSV and report for the same period.',
  '应能读出 09:00 和 17:00 两个保存峰。交接时注明双场为合成试验、初始条件和报告步长。下一步可用真实观测核查偏差。',
  'The plot should show peaks at 09:00 and 17:00. State that this is a synthetic test and record initial conditions and reporting interval. Field observations can then test the model.');

 function exercise(text,kind){
   const wrong=()=>{throw Error('Brookside.inp')};
   if(!['kin','dyn','twice'].includes(kind))wrong();
   const model=Inp.parse(text),options=Object.fromEntries(model.rows('OPTIONS'));
   const rain=model.rows('TIMESERIES');
   if(options.FLOW_ROUTING!=='DYNWAVE'||options.START_DATE!=='07/16/2024'||
      options.END_DATE!=='07/16/2024'||options.START_TIME!=='08:00:00'||options.END_TIME!=='12:00:00'||
      options.FLOW_UNITS!=='LPS'||options.REPORT_STEP!=='00:05:00'||model.rows('JUNCTIONS').length!==11||
      model.rows('SUBCATCHMENTS').length!==12||model.rows('CONDUITS').length!==11||
      model.rows('POLLUTANTS').length||rain.length!==13||
      !rain.every(([id,date,time,value],i)=>id==='Storm'&&date==='07/16/2024'&&time===fmt(8+Math.floor(i/6))+':'+fmt(i%6*10)&&
        +value===[4,9,18,28,45,74,52,34,21,15,9,4,0][i]))wrong();
   // Local copy only, keep all non-exercise rows exactly as provided.
   if(kind!=='twice'){
     let seen=0;
     const next=text.replace(/^([ \t]*J8[ \t]+)16\.1(?=[ \t]+3[ \t]+)/gim,(_,prefix)=>{seen++;return prefix+'17.1'});
     if(seen!==1)wrong();
     return kind==='dyn'?next:next.replace(/^([ \t]*FLOW_ROUTING[ \t]+)DYNWAVE\b/im,'$1KINWAVE');
   }
   const rows=text.match(/^Storm[ \t]+07\/16\/2024[ \t]+(?:08|09|10):[^\r\n]+/gm);
   if(rows?.length!==13)wrong();
   const nl=text.includes('\r\n')?'\r\n':'\n',block=rows.join(nl);
   if(!text.includes(block))wrong();
   const copy=block.replace(/\b(08|09|10):/g,(_,hr)=>String(+hr+8)+':');
   return text.replace(block,block+nl+copy)
    .replace(/^([ \t]*END_DATE[ \t]+)07\/16\/2024/im,(_,prefix)=>prefix+'07/17/2024')
    .replace(/^([ \t]*END_TIME[ \t]+)12:00:00/im,(_,prefix)=>prefix+'08:00:00');
 }
 let at=0;
 const done=new Set();
 const specials={kin:'Brookside-KINWAVE.inp',dyn:'Brookside-DYNWAVE.inp',twice:'Brookside-TwoStorms.inp'};
 function render(v){
   const en=lang==='en',t=(cn,us)=>en?us:cn,tr=x=>x[+en];
   const q=s=>v.querySelector(s);
   function page(i){
     at=Math.max(0,Math.min(rows.length-1,i));
     const row=rows[at],n=at+1,group=chapter.findLast(c=>c[0]<=n);
     const choice=Object.hasOwn(specials,row.action);
     const sample=n<15?'Brookside.inp':n<=20?specials.kin:n===21?specials.dyn:n<=27?'WaterQuality.inp':specials.twice;
     const begins=['base','quality'].includes(row.action)||choice;
     const hasCopy=typeof name==='string'&&name===sample;
     const viewed=typeof meta==='object'?meta?.n:null;
     const withRun=(n>=16&&n<=20||n>=29);
     const act=(key,label,primary=false)=>'<button type="button" class="op'+(primary?' go':'')+'" data-act="'+key+'">'+escape(label)+'</button>';
     const on=(key,label,primary=false,disabled=false)=>'<button type="button" class="op'+(primary?' go':'')+'" data-l71="'+key+'" '+(disabled?'disabled':'')+'>'+escape(label)+'</button>';
     const chapters=chapter.map(([ii,cn,us],j)=>{
       const stop=chapter[j+1]?.[0]||31;
       const label=fmt(ii)+' – '+fmt(stop-1)+'   '+t(cn,us);
       return '<optgroup label="'+label+'">'+rows.slice(ii-1,stop-1).map((r,d)=>{
         const k=ii+d-1;
         return '<option value="'+k+'" '+(k===at?'selected':'')+'>'+(done.has(k)?'✓ ':'')+fmt(k+1)+'   '+escape(tr(r.title))+'</option>';
       }).join('')+'</optgroup>';
     }).join('');
     const firstPart=n<=14?0:n<21?14:n===21?20:n<=27?21:27;
     const jump=n>1&&n!==firstPart+1?on('sample',t('回到本组示例','Group setup')):'';
     const prompt=(!begins&&n>14&&!hasCopy)?
       t('当前名称与本组示例不同。请先确认工程，或用「回到本组示例」重新开始。','The active name differs from this example. Check your project or go to Group setup.'):
       (withRun&&!viewed)?
       t('尚无有效结果。打开本组副本后先运行，再回来核对。','No active results. Open this group’s copy and run it first.'):
       n>=5&&n<=9?t('请只在练习副本绘制。每次撤销后核对数量。','Draw only on a practice copy. Check counts after undo.'):
       begins?t('打开示例会切换当前工程。请先保留需要的工作。','Opening a sample switches projects. Keep any work you need first.'):
       t('示例读数仅用于核对，不会替换当前模型的结果。','Reference values do not replace the active results.');
     const aux={10:['map','返回地图查属性','Inspect on map'],1:['summary','看项目摘要','Project summary'],11:['data:INFILTRATION','入渗参数','Infiltration'],
       12:['data:CONDUITS','查管段','Check conduits'],13:['data:RAINGAGES','查看 RG1','Check RG1'],
       14:['open','打开 INP','Open INP'],15:['opts:GENERAL','核对方法','Check routing'],
       17:['tab:report:summary','查看汇总表','Summaries'],19:['tab:report','核对报告','Report'],
       21:['tab:report','核对报告','Report'],22:['summary','项目摘要','Project summary'],
       25:['adv:BUILDUP','查看累积','Buildup'],27:['tab:report','核对报告','Report'],
       28:['editor:TIMESERIES','核对雨型','Check storm'],29:['tab:line','与过程线对照','Time series'],
       30:['tab:report','核对报告','Report']}[n];
     const course=begins?on('open',tr(row.button),true):act(row.action,tr(row.button),true);
     const back=t('返回这里','Return here')+' · F7 → '+t('30 步实践课','30 lessons');
     v.innerHTML='<div id="lesson71" style="max-width:900px;margin:auto;overflow-wrap:anywhere">'+
       '<div class="f7row"><label style="flex:1;min-width:170px"><select id="l71step" style="width:100%" aria-label="'+
        t('练习目录','Step index')+'">'+chapters+'</select></label>'+
        '<strong style="font-size:13px;color:#126f66">'+t('已核对 ','Reviewed ')+done.size+' / 30</strong></div>'+
       '<div style="display:flex;gap:3px;margin:5px 0 15px" aria-hidden="true">'+
        rows.map((r,j)=>'<span style="height:4px;border-radius:3px;flex:1;background:'+(j===at?'#db7838':done.has(j)?'#138471':'#dde8ed')+'"></span>').join('')+'</div>'+
       '<article style="border:1px solid #cbdfdf;border-radius:13px;padding:16px 20px;background:#fff">'+
       '<div style="font-weight:600;letter-spacing:.035em;color:#13766d;font-size:13px">'+t(group[1],group[2])+'　'+fmt(n)+' / 30</div>'+
       '<h3 style="font-size:20px;margin:6px 0 11px;color:#163c4c;line-height:1.35">'+escape(tr(row.title))+'</h3>'+
       '<p style="line-height:1.65;margin:7px 0 12px">'+escape(tr(row.how))+'</p>'+
       '<div style="background:#edf7f4;padding:10px 14px;border-left:3px solid #23897d;border-radius:0 6px 6px 0;color:#164e4a;line-height:1.6;font-size:14px"><strong>'+
        t('核对结果','Check')+'</strong>　'+escape(tr(row.see))+'</div>'+
       '<div class="f7row" style="margin-top:15px">'+course+
         (aux?act(aux[0],t(aux[1],aux[2])):'')+
         (hasCopy&&(choice||withRun&&!viewed)?act('simulate',t('运行当前模型','Run active model')):'')+'</div>'+
       '<small style="display:block;color:#7a5629">'+prompt+'</small></article>'+
       '<div class="f7row" style="margin:12px 0"><span>'+on('prev',t('上一步','Back'),false,n===1)+'</span>'+
       '<label style="display:flex;align-items:center;gap:6px;color:#18695e;cursor:pointer"><input type="checkbox" id="l71done" '+(done.has(at)?'checked':'')+'>'+t('我已核对','Reviewed')+'</label>'+
       on('next',n===30?t('回到开头','First step'):t('下一步','Next'))+'<i style="flex:1"></i>'+jump+'</div>'+
       '<small style="display:block">'+escape(t('参照副本 ','Reference ')+sample)+' · '+
        t('当前 ','Active ')+escape(typeof name==='string'?name:'')+(viewed?' · '+viewed+t(' 个保存点',' saved instants'):'')+'</small>'+
       '<small style="display:block">'+back+' · '+t('进度只在本次打开软件期间保留。','Progress lasts for this session.')+'</small></div>';
     q('#l71step').onchange=e=>page(+e.target.value);
     q('#l71done').onchange=e=>{if(e.target.checked)done.add(at);else done.delete(at);page(at);q('#l71done').focus({preventScroll:true})};
     q('[data-l71=prev]').onclick=()=>page(at-1);
     q('[data-l71=next]').onclick=()=>page((at+1)%rows.length);
     if(q('[data-l71=sample]'))q('[data-l71=sample]').onclick=()=>page(firstPart);
     const start=q('[data-l71=open]');
     if(start)start.onclick=async()=>{
       try{
         start.disabled=true;
         if(!choice){await Flow7.leave(()=>example(row.action==='quality'?3:1));return}
         // The existing project-switch guard runs before loading any sample.
         await Flow7.leave(()=>replace(async()=>{
           const doc=await api('example',{index:1});
           if(!doc||doc.path||doc.name!=='Brookside.inp')return doc;
           try{return {...doc,text:exercise(doc.text,row.action),name:specials[row.action]}}
           catch{
             toast(t('内置示例内容与课程不符，保留刚打开的原示例，未生成练习变体。','This copy differs from the expected sample. The unmodified sample is open.'),true);
             return doc;
           }
         }));
       }catch(e){toast(e.message||String(e),true)}
       finally{start.disabled=false}
     };
     const panel=v.closest('.f7pane');if(panel)panel.scrollTop=0;
   }
   page(at);
 }
 return Object.freeze({render});
})();
