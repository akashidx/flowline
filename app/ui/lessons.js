/* Short offline lessons. Content only. The host owns navigation and opening references.
   Text pairs are [zh, en]. Answers are zero-based indices. */
(() => {
  'use strict';
  const manual = 'https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf';
  const epa = section => ({ title: 'US EPA · SWMM 5.1 User’s Manual', url: manual, section });
  window.FLLessonSources = {
    gauge: epa('§ 3.2.1 Rain Gages · A.1 Units of Measurement · B.1 Rain Gage Properties'),
    land: epa('§ 3.2.2 Subcatchments · §§ 3.4.1–3.4.2 Surface Runoff and Infiltration'),
    lid: epa('§ 3.4.8 LID Representation · C.13 LID Control Editor · C.15 LID Usage Editor'),
    pipes: epa('§§ 3.2.3–3.2.4 Junction Nodes and Outfall Nodes · § 3.2.7 Conduits · § 9.5 Viewing Results with a Graph · Profile Plots'),
    flooding: epa('§ 3.4.6 Ponding and Pressurization · B.3 Junction Properties'),
    checks: epa('§ 8.4 Troubleshooting Results · §§ 9.1–9.3 Status, Summary and Time Series Results'),
    volumes: {
      title: 'USGS · Water Science School',
      url: 'https://water.usgs.gov/edu/activity-howmuchrain-metric.html',
      section: 'Rainfall calculator, metric units'
    },
    streams: {
      title: 'USGS · How Much Water Flows During a Storm?',
      url: 'https://www.usgs.gov/water-science-school/science/how-much-water-flows-during-a-storm',
      section: 'Peachtree Creek is typical of urban streams'
    },
    fit: {
      title: 'USACE · HEC-HMS Technical Reference Manual',
      url: 'https://www.hec.usace.army.mil/confluence/hmsdocs/hmstrm/calibration/calibration-summary-statistics',
      section: 'Calibration Summary Statistics · RMSE and RSR, equation 2'
    },
    validation: {
      title: 'USACE · HEC-HMS Technical Reference Manual',
      url: 'https://www.hec.usace.army.mil/confluence/hmsdocs/hmstrm/calibration/summary-of-the-calibration-procedure',
      section: 'Summary of the Calibration Procedure'
    }
  };

  window.FLLessons = [
    {
      id: 'rain', action: 'volume',
      title: ['院子里落了多少水？', 'How much water lands in a courtyard?'],
      intro: [
        '一座 1,000 m² 的院子收到 30 mm 的雨。设计花园前，先算清落在院里的水有多少。这里用几何换算，不需要运行模型。',
        'A 1,000 m² courtyard receives 30 mm of rain. Before sizing a garden, calculate how much water falls on the site. This is a geometry exercise.'
      ],
      steps: [
        { title: ['把雨深换成体积', 'Convert depth to volume'], text: [
          '1 mm 雨落在 1 m² 上就是 1 L。降雨均匀时，用水平投影面积（m²）乘雨深（mm），再除以 1,000。这里 1,000 × 30 ÷ 1,000 = 30 m³。',
          'One millimetre over one square metre gives one litre. For uniform rain, multiply plan area in m² by depth in mm and divide by 1,000. Here that gives 30 m³.'
        ] },
        { title: ['问清下了多久', 'Ask how long it rained'], text: [
          '雨深说的是一段时间累计下了多少。雨强说的是下得多快。10 分钟下 15 mm，这一段的平均雨强就是 15 ÷ (10/60) = 90 mm/h。',
          'Depth tells you how much fell over an interval. Intensity tells you how fast. A depth of 15 mm in 10 minutes gives an average of 15 ÷ (10/60) = 90 mm/h.'
        ] },
        { title: ['检查雨表', 'Check the rain file'], text: [
          '「场地模型 → 试算栖谷里」可查看示例。场地选案的 CSV 用 mm 填每段雨量，mm_h 填平均雨强。若时间标在段末，00:10 可以代表刚结束的 10 分钟。逐日总量无法还原短时峰值。',
          'Open 3D site → Try Folded Vale. In the site rain CSV, mm is depth per interval and mm_h is mean intensity. For end labels, 00:10 can mark the preceding ten minutes. Daily totals cannot recover short peaks.'
        ] }
      ],
      exercise: [
        '把院子面积减到 500 m²，雨深仍为 30 mm。先心算，再核对 15 m³。想想哪些水会入渗、暂存或流走。',
        'Halve the area to 500 m² and keep 30 mm of rain. Check your estimate against 15 m³. Which water might infiltrate, stay on site or flow away?'
      ],
      question: ['原院子里的 30 m³ 代表什么？', 'What do the original 30 m³ represent?'],
      options: [
        ['必须修建的蓄水池容积', 'Required storage tank capacity'],
        ['落在院子里的降雨体积', 'Rainfall volume over the courtyard'],
        ['从院子流出的径流总量', 'Total runoff leaving the courtyard']
      ],
      answer: 1,
      why: [
        '这一步只算降雨输入。地面吸收、洼地暂存、外部来水和排水过程都会影响流出量和所需蓄水空间。',
        'This calculation counts rainfall alone. Infiltration, surface storage, run-on from elsewhere and discharge over time affect both runoff and storage needs.'
      ],
      refs: ['volumes','gauge']
    },
    {
      id: 'terrain', action: 'site',
      title: ['哪片地的水会到这里？', 'Which surfaces drain here?'],
      intro: [
        '准备把树池改成雨水花园。它旁边是屋面和广场，真正能进花园的水取决于坡向、路缘和雨落管。',
        'A proposed rain garden sits beside a roof and a plaza. Slopes, kerbs and downpipes determine which water can reach it.'
      ],
      steps: [
        { title: ['沿水路往回找', 'Trace water back from the outlet'], text: [
          '选一个排水口，沿坡向往高处查。汇到同一个出口的一片地叫汇水区。路缘缺口能让水通过，连续高路缘可能使水绕行。分区要看水路，不能只按用地颜色划分。',
          'Start at an outlet and work upslope. Land draining to a common outlet forms a catchment. A kerb opening can admit runoff. A raised kerb can divert it. Follow the drainage path when drawing boundaries.'
        ] },
        { title: ['一场雨只算一次', 'Count each receiving surface once'], text: [
          '从 Blender 或 SketchUp 导入前，把屋面、铺装和绿地分开，裁掉被屋面遮住的受雨地面。用一段已知长度校核比例，再核对各区投影面积和排口位置。',
          'Before importing from Blender or SketchUp, separate roofs, paving and planting. Exclude sheltered ground from direct rainfall. Check scale against a known length, then check plan areas and outlets.'
        ] },
        { title: ['分开“受雨”和“能改”', 'Separate rainfall from permission to build'], text: [
          '在「场地模型 → 试算栖谷里」看 S2 和 S10。斜纹表示屋面禁止改造。它们仍有径流。示例给各区独立自由排口，未模拟雨落管接入真实市政管网。',
          'In 3D site → Try Folded Vale, hatching protects roofs S2 and S10 from changes. They still produce runoff. The exercise uses independent free outlets and omits actual downpipe and sewer connections.'
        ] }
      ],
      exercise: [
        '在图上找到 S2 和 S10，核对“已禁改 2 / 12”。假如 S2 雨落管直通街道，请在草图上把这条路径画出来，不要把这股水计入树池。',
        'Locate S2 and S10 and verify two protected zones out of twelve. Sketch a downpipe from S2 straight to the street. Exclude that runoff from the tree pit inflow.'
      ],
      question: ['屋面不能改造，应怎样处理？', 'How should a protected roof be handled?'],
      options: [
        ['保留屋面及实际排水去向，锁定改造', 'Keep the roof and drainage route, and protect the zone'],
        ['删去屋面，减少全场受雨面积', 'Delete the roof to reduce rainfall area'],
        ['把屋面和下方地面都设为直接受雨', 'Apply direct rainfall to both roof and covered ground']
      ],
      answer: 0,
      why: [
        '禁改只限制施工选址。删掉屋面会漏算雨水，同时保留上下两层直接受雨会重复计算。',
        'Protection restricts where work can occur. Removing the roof loses rainfall. Applying rain to both surfaces counts it twice.'
      ],
      refs: ['land','streams']
    },
    {
      id: 'runoff', action: 'results',
      title: ['峰值和总量各告诉你什么？', 'What do peak and volume tell you?'],
      intro: [
        '水来得最快时，每秒有多少升？整场有多少水需要处理？一张流量随时间变化的图，能帮助你分开这两个问题。',
        'How fast does water arrive at the busiest moment? How much arrives over the storm? A plot of flow against time helps answer both questions.'
      ],
      steps: [
        { title: ['从降雨到径流', 'From rainfall to runoff'], text: [
          '水可以渗入土壤、留在低洼处，或沿地面流走。沿地面流走的部分形成地表径流。雨停后，先前落下的水还可能在路上。',
          'Water can infiltrate soil, collect in depressions or move over the surface. That moving portion is surface runoff. Water can still be travelling after the rain stops.'
        ] },
        { title: ['读曲线的高度和面积', 'Read height and area'], text: [
          '过程线横轴是时间，纵轴是流量。最高点给峰值，曲线下的面积给总量。10 L/s 持续 100 秒，或 20 L/s 持续 50 秒，都流过 1 m³，后者峰值却翻倍。',
          'A hydrograph shows flow over time. Its height at the crest gives peak flow and the area underneath gives volume. Both 10 L/s for 100 seconds and 20 L/s for 50 seconds deliver 1 m³. The second peak is twice as high.'
        ] },
        { title: ['沿同一时刻比较', 'Compare at the same time'], text: [
          '保存手头工程。打开「项目 → 示例 · 溪畔社区管网」，运行模拟。在「结果分析 → 过程线 → 子汇水区」看 S1 的地表径流量，再用「增加对比序列」加入 S2。',
          'Save your work. Open Project → Demo · Brookside and run the model. Under Results → Time series → Subcatchment, select S1 and Runoff rate. Use Compare series to add S2.'
        ] }
      ],
      exercise: [
        '09:00 时 S1 和 S2 分别约为 184.71、312.55 L/s。再看 09:10，S1 才到 187.43 L/s 的记录峰值。试着把两个时刻的读数分别相加。',
        'At 09:00, S1 and S2 read about 184.71 and 312.55 L/s. S1 reaches its saved peak of 187.43 L/s at 09:10. Add the two readings separately at each time.'
      ],
      question: ['09:00 两区的同刻径流量合计约为多少？', 'What is the combined runoff rate at 09:00?'],
      options: [
        ['499.98 L/s', '499.98 L/s'],
        ['497.26 m³', '497.26 m³'],
        ['497.26 L/s', '497.26 L/s']
      ],
      answer: 2,
      why: [
        '184.71 + 312.55 = 497.26 L/s。499.98 把不同时间的峰值加在了一起。两区同刻之和仍是流量，流到管网排口还需要时间。',
        '184.71 + 312.55 = 497.26 L/s. The 499.98 figure adds peaks at different times. The sum is still a rate. Travel through the network affects the outfall response.'
      ],
      refs: ['land','streams','checks']
    },
    {
      id: 'measures', action: 'design',
      title: ['花园多大，接多少水？', 'Garden footprint or contributing area?'],
      intro: [
        '同一片广场，可以拆掉部分硬铺，也可以把铺装上的水引入花园。两种做法改变水路的方式不同。',
        'You could remove paving from a plaza or direct runoff from the paving into a garden. These interventions change different parts of the water path.'
      ],
      steps: [
        { title: ['先分清改变了什么', 'Identify what changes'], text: [
          '去硬化把部分不透水面改为透水面。雨水花园则有自己的占地、土层和表面暂存空间。要让远处的径流进花园，还得有连通的坡面或进水口。',
          'Depaving converts impervious cover to pervious cover. A rain garden has its own footprint, soil and surface storage. Runoff from elsewhere needs a connected slope or inlet to reach it.'
        ] },
        { title: ['核对单元数和面积', 'Check unit count and area'], text: [
          '打开「项目 → 示例 · 雨水花园」，到「模型数据 → 设施布设」看 S6。这里的低影响开发设施（LID）名叫 Garden，有 8 个单元，单体面积 150 m²，总占地为 1,200 m²。',
          'Open Project → Demo · Rain gardens. In Model data → LID usage, find S6. The low impact development (LID) control named Garden has 8 units of 150 m² each, occupying 1,200 m² in total.'
        ] },
        { title: ['追问来水的分母', 'Find the denominator'], text: [
          'S6 的“不透水来流”是 60%。它表示该区设施以外的不透水面中，有多少比例的面积把径流送到花园。花园处理后仍可能溢流。',
          'S6 shows 60% under From imperv. This is the share of the zone’s impervious area outside the facilities that routes runoff to the gardens. Water may still overflow.'
        ] }
      ],
      exercise: [
        '在同一表找 S2，核对 6 × 120 = 720 m²。在「低影响开发设施」看 Garden 的表面层和土层。用草图补上入口、暂存位置和满水后的去向。',
        'Find S2 in the same table and check 6 × 120 = 720 m². Inspect Garden’s surface and soil layers in LID controls. Sketch its inlet, temporary storage and overflow route.'
      ],
      question: ['S6 的 60% 可以直接说明什么？', 'What does the 60% in S6 describe?'],
      options: [
        ['花园占 S6 总面积的比例', 'Gardens as a share of the whole zone'],
        ['设施外不透水面向花园排水的面积比例', 'Share of non-LID impervious area draining to the gardens'],
        ['全场径流总量的削减比例', 'Reduction in total site runoff']
      ],
      answer: 1,
      why: [
        '占地看单元数乘单体面积。60% 是模型中安排的来水路径。能减少多少径流，要在同一场雨下对照计算。',
        'Footprint comes from unit count times unit area. The 60% specifies drainage connectivity. Quantifying runoff reduction requires a comparison under the same storm.'
      ],
      refs: ['lid','land']
    },
    {
      id: 'network', action: 'profile',
      title: ['顺着一条管线走到排口', 'Follow a pipe route to the outfall'],
      intro: [
        '看平面图知道井在哪里。要看水面离管顶和井口多远，先找对连接关系，再读纵剖面。',
        'The plan locates the manholes. To relate water level to pipe crowns and rims, trace the connections and inspect a profile.'
      ],
      steps: [
        { title: ['认清三个对象', 'Identify the network objects'], text: [
          '检查井在模型中是节点，连接两点的是管段，排口给出水离开系统时的下游条件。图上两条管线相交，只有按模型接到同一节点才在这里连通。',
          'A manhole is a node. A link connects nodes. An outfall sets the downstream condition. Pipes crossing on a map are connected there only if the model gives them a common node.'
        ] },
        { title: ['沿路径读水位', 'Read the profile'], text: [
          '切回「项目 → 示例 · 溪畔社区管网」并运行。打开「结果分析 → 纵剖面」，上游选 J1，下游选 Out1。移动时间滑块，看各井水头连线怎样变化。井内水深从井底量起。',
          'Run Project → Demo · Brookside again. Open Results → Profile, from J1 to Out1. Move the time slider to follow the hydraulic head line at the nodes. Depth in a manhole is measured up from its invert.'
        ] },
        { title: ['看完图再核报告', 'Check the report'], text: [
          '到「结果分析 → 运行报告」查错误、警告和 Continuity Error。连续性误差反映进水、出水与蓄水变化能否对上。若有异常，核实高程、连接、时间步和收敛情况。',
          'Under Results → Report, check errors, warnings and Continuity Error. This indicates how closely inflow, outflow and storage change balance. Investigate elevations, connections, time steps and convergence if results look suspect.'
        ] }
      ],
      exercise: [
        '追踪 J1 → J2 → J5 → J7 → J10 → Out1。「查看汇总表」可核对节点水深。5.1.010 公制报告末列有换算问题，查保存峰值要看 OUT 列。',
        'Trace J1 → J2 → J5 → J7 → J10 → Out1. Open Summary tables to check node depth. Use the OUT column for saved peaks. The last column of the original 5.1.010 metric depth report has a unit conversion issue.'
      ],
      question: ['在同一高程基准下，井底为 18.8 m，井内水深为 0.2 m，水面高程是多少？', 'The invert is at 18.8 m and the depth is 0.2 m. What is the water level on that datum?'],
      options: [
        ['19.0 m', '19.0 m'],
        ['18.6 m', '18.6 m'],
        ['0.2 m', '0.2 m']
      ],
      answer: 0,
      why: [
        '从井底向上加水深，得到 19.0 m。0.2 m 是井内水柱高度。还要知道井口及周围地面高程，才能继续判断水可能往哪里走。',
        'Add depth to invert elevation to get 19.0 m. The 0.2 m is the water column inside the manhole. Check the rim and surrounding terrain before tracing possible surface flow.'
      ],
      refs: ['pipes','checks']
    },
    {
      id: 'flood', action: 'diagnosis',
      title: ['井有溢流，路上会积多深？', 'Does a flooded node tell you street depth?'],
      intro: [
        '同一口井，报告显示溢流，曲线却全是零。先看计算和保存的时间间隔，再决定还需要哪些资料。',
        'A report flags flooding at a node but its plotted series stays at zero. Check when values were computed and when they were saved.'
      ],
      steps: [
        { title: ['换到指定前峰场', 'Use the front-loaded event'], text: [
          '本节用前峰教学雨。通过「项目 → 打开 INP」选择 Studio/StormReview/StormChecks/03-front/00-Reference.inp 并运行。它和溪畔社区默认示例的雨序不同。',
          'Use Project → Open INP to open Studio/StormReview/StormChecks/03-front/00-Reference.inp and run it. This teaching storm has a different rainfall sequence from the default Brookside demo.'
        ] },
        { title: ['核对 J8 的两个峰', 'Check the two J8 peaks'], text: [
          '在「结果分析 → 运行报告 → 查看汇总表 → 节点溢流汇总」看 J8。计算步统计的峰值为 148.56 L/s。每 5 分钟保存一次，47 个记录的最大值却是 0。短峰可能落在两次保存之间。',
          'Under Results → Report → Summary tables → Node Flooding Summary, inspect J8. The computational peak is 148.56 L/s. The maximum of 47 samples saved five minutes apart is zero. A short peak can fall between samples.'
        ] },
        { title: ['确认地表水去了哪里', 'Check where excess water goes'], text: [
          '本场未启用节点积水，还有未收敛提示。溢流量描述离开节点的水。要估算街道水深，需核实地面、路缘、回流和地表通道，并选用能表达这些过程的模型。',
          'Node ponding is off and this run includes a convergence warning. Overflow measures water leaving a node. Street depth requires terrain, kerbs, return paths and a model that represents surface flow.'
        ] }
      ],
      exercise: [
        '点 J8 编号进入节点复核。先保持水力设置，只缩短报告间隔，再看缩短水力步后的变化。保留警告，检查结果对步长是否敏感。',
        'Select J8 for a node check. Compare a shorter reporting interval with the original hydraulic settings first. Then inspect shorter routing steps. Keep the warnings and assess time-step sensitivity.'
      ],
      question: ['哪个说法能得到这次计算的支持？', 'Which statement does this run support?'],
      options: [
        ['记录全为零，所以模型没有溢流', 'All saved samples are zero, so the model never flooded'],
        ['J8 井内深 3 m，所以路面积水 3 m', 'A depth of 3 m inside J8 means 3 m on the street'],
        ['计算曾出现溢流，仍须复核数值和地表路径', 'Overflow occurred in the calculation. Check numerics and surface routes']
      ],
      answer: 2,
      why: [
        '保存曲线可能漏掉事件。井内水深以井底为起点，街面积水以路面为起点。即使启用给定面积的节点积水，也不能直接画出街区淹没范围。',
        'Saved curves can miss events. Manhole depth starts at the invert, street depth at the pavement. Even a specified ponding area at a node cannot map neighbourhood inundation by itself.'
      ],
      refs: ['checks','flooding']
    },
    {
      id: 'observed', action: 'observed',
      title: ['模型和观测差在哪里？', 'How do model and observations differ?'],
      intro: [
        '一条曲线看起来很像，峰值仍可能偏大或来得太早。用合成教学数据练习核查，不把它当成实地验证。',
        'Two curves can look similar even if one peaks too high or too early. Practise with synthetic readings. They cannot validate field performance.'
      ],
      steps: [
        { title: ['先对齐对象和时间', 'Match location and time'], text: [
          '重新运行原版溪畔社区示例。在「结果分析 → 过程线」把第一条设为子汇水区 S1 的地表径流量，选「试用合成观测样例」。真实记录要先核对测点、变量、单位、时钟及水位基准。',
          'Run the default Brookside demo. Under Results → Time series, set S1 Runoff rate as the first series and select Try synthetic readings. For real records, verify location, variable, units, clock and level datum.'
        ] },
        { title: ['数一数配上了几行', 'Count valid pairs'], text: [
          '点「添加观测」。全时段 47 个保存时刻只有 43 对有效值。空白时刻不补零，模型曲线也不能代替观测。若漏测峰顶，配对峰值可能低于真实峰值。',
          'Choose Add observations. Only 43 of 47 saved times have valid pairs. Leave gaps empty. Model values cannot replace observations. Missing the crest can lower the observed peak.'
        ] },
        { title: ['一次看清方向和大小', 'Check sign and magnitude'], text: [
          '在「配对图」看同刻差值。按模拟减观测，平均偏差约 +6.71 L/s，说明模拟平均偏高。均方根误差约 18.20 L/s，它更突出大误差，本身不表示方向。',
          'Open Review sheet. Differences are model minus observation. Mean bias is about +6.71 L/s, so the model runs high on average. RMSE is about 18.20 L/s. It gives larger errors more weight and carries no direction.'
        ] }
      ],
      exercise: [
        '用「配对检查表」核对两次峰值。模拟在 09:10 达峰，教学读数在 09:15 达峰。若真实工程要调参，另留一场未参与调参的雨作检验。',
        'Use Pair audit to compare peaks. The model peaks at 09:10 and the synthetic readings at 09:15. For a real calibration, reserve an independent storm to test the adjusted model.'
      ],
      question: ['峰现时差为 −5 分钟，代表什么？', 'What does a peak lag of −5 minutes mean here?'],
      options: [
        ['模拟峰出现得晚 5 分钟', 'The model peak is five minutes late'],
        ['模拟峰出现得早 5 分钟', 'The model peak is five minutes early'],
        ['模拟峰比观测低 5 L/s', 'The model peak is 5 L/s lower']
      ],
      answer: 1,
      why: [
        '09:10 减 09:15 等于 −5 分钟。峰时差比较到达时间。峰值大小另看流量差。若峰值并列，软件不指定唯一峰时差。',
        '09:10 minus 09:15 gives −5 minutes. Lag measures timing. Compare rates separately for peak magnitude. Tied maxima leave the lag undefined.'
      ],
      refs: ['fit','validation']
    },
    {
      id: 'choice', action: 'folded',
      title: ['保留坡道，还能削峰吗？', 'Can you keep the ramp and cut the peak?'],
      intro: [
        '栖谷里的东侧坡道需要保持通行。先看模型选中了哪里，再把现场要求带回下一轮试算。以下是虚构场地与合成雨的结果。',
        'The east ramp at Folded Vale must stay open. Inspect the first layouts, then add the access constraint. This exercise uses a fictional site and synthetic rain.'
      ],
      steps: [
        { title: ['固定可比较的条件', 'Hold the comparison steady'], text: [
          '「场地模型 → 试算栖谷里 → 先改设计条件」。保留 S2、S10 禁改，S4 上限 140 m²，总上限 480 m²，退距 1 m，单块至少 50 m²。三类都选，每类 8 案，两项最低削减率留 0。',
          'Choose 3D site → Try Folded Vale → Edit constraints. Protect S2 and S10. Keep S4 capped at 140 m², site limit 480 m², setback 1 m and minimum footprint 50 m². Use all three measures, 8 trials each and zero minimum reductions.'
        ] },
        { title: ['先问目标是什么', 'Choose the objective'], text: [
          '点「开始计算」。24 案中 7 案有过小地块，17 案进入计算。01 案峰值最低，约 465.30 L/s。02 案径流总量最低，约 970 m³。三案均在 S8 布置了花园。',
          'Start search. Seven of 24 layouts have undersized footprints, leaving 17 simulations. Option 01 has the lowest peak at about 465.30 L/s. Option 02 has the lowest volume at about 970 m³. All three cards place a garden in S8.'
        ] },
        { title: ['去剖面上看可行性', 'Inspect the proposed ground'], text: [
          '选回 01，点「查看平剖图」。S8 花园占地内的原地面高差达 0.634 m。模型假设平底、表面蓄水 0.15 m。先核对整平、溢流和通行，再决定是否保留。',
          'Return to 01 and choose View section. Existing relief across the S8 garden is 0.634 m. The model assumes a level bed with 0.15 m surface storage. Check grading, overflow and access before keeping it.'
        ] }
      ],
      exercise: [
        '若要保留首轮文件，先「导出全套」。关闭平剖图，点「禁改 S8 并调整条件」再算。16 案进入计算，新 01 案峰值约 450.21 L/s。S11 花园处仍有 0.423 m 高差。',
        'Use Export set to keep the first search. Close the sheet, choose Protect S8 and edit limits and rerun. Of 16 simulations, the new 01 peaks at about 450.21 L/s. Its S11 garden still spans 0.423 m of relief.'
      ],
      question: ['为什么锁住 S8 后，首案峰值反而更低？', 'Why can the first card have a lower peak after protecting S8?'],
      options: [
        ['新条件改变了有限次试算中的候选布局', 'The new constraint changed the layouts tested in a limited search'],
        ['S8 不再受雨，直接减少了降雨输入', 'Rainfall was removed from S8'],
        ['锁住越多分区，削峰必然越好', 'Protecting more zones always improves peak reduction']
      ],
      answer: 0,
      why: [
        '两轮降雨和现状相同，改造组合不同。有限次试算没有穷举所有位置。01 只是当轮编号，跨轮比较时要写清约束和实际布局。',
        'Rain and the reference stayed the same. The layouts changed. A limited search cannot test every location. Identify constraints and actual layouts when comparing across searches.'
      ],
      refs: ['lid','land']
    },
    {
      id: 'evidence', action: 'compare',
      title: ['把结论写到图纸上', 'Present a defensible design decision'],
      intro: [
        '评图时，先说比较了什么，再说改变了多少，最后交代还有什么没验证。沿用上一节保留 S8 的第二轮结果。',
        'Tell reviewers what was compared, how much changed and what still needs checking. Use the second Folded Vale search with S8 protected.'
      ],
      steps: [
        { title: ['锁定共同基准', 'Pin the reference'], text: [
          '选第二轮 01，点「采用并复算」。勾选「将现状锁定为对比基准」再创建副本。在「方案对比」确认旗标指向 Site-Storm。副本另存，保留原输入。',
          'Select 01 in the second search. Choose Use and run, keep Pin the reference for comparison checked and create a copy. In Compare, check that Site-Storm has the flag. Save the copy separately.'
        ] },
        { title: ['把单位和时段写完整', 'State units and time basis'], text: [
          '选「全模拟总量 · RPT」和 L/s。全场径流总量由 1070 降至 1010 m³，受报告舍入影响。每分钟保存的峰值由 481.129 降至 450.208 L/s，约降 6.43%。',
          'Choose Run totals · RPT and L/s. Whole-run site runoff falls from 1070 to 1010 m³ at report precision. The peak of one-minute samples falls from 481.129 to 450.208 L/s, about 6.43%.'
        ] },
        { title: ['把证据和限制放在一起', 'Pair evidence with limitations'], text: [
          '用「汇总 CSV」交代总量和峰值，用「时序 CSV」交代曲线。图上写明合成雨 52 mm、禁改区、480 m² 占地和原位高差。此场地按分区独立排水，未计算真实街道管网。',
          'Use Summary CSV for totals and peaks and Series CSV for the hydrographs. Label the 52 mm synthetic storm, protected zones, 480 m² footprint and existing relief. The zones drain independently. The actual sewer network is absent.'
        ] }
      ],
      exercise: [
        '写一句图注，包含场次、指标、变化和限制。例如“本次 52 mm 教学雨下，保留坡道的方案使全场地表径流记录峰值降低约 6.43%，道路积水仍需另行核查。”',
        'Draft a caption. For example, “Under this 52 mm teaching storm, the ramp-preserving layout reduced the sampled site runoff peak by about 6.43%. Street flooding requires a separate assessment.”'
      ],
      question: ['图上的 6.43% 可以怎样解释？', 'What does the 6.43% label describe?'],
      options: [
        ['所有暴雨的积水深度都减少 6.43%', 'Street depth fell by 6.43% in every storm'],
        ['本场的地表径流总量减少 6.43%', 'Total surface runoff fell by 6.43% in this storm'],
        ['本场的全场地表径流记录峰值减少 6.43%', 'The sampled site runoff peak fell by 6.43% in this storm']
      ],
      answer: 2,
      why: [
        '按现状峰值作分母，(481.129 − 450.208) ÷ 481.129 约为 6.43%。按报告总量计算，60 ÷ 1070 约为 5.61%。两项都不能直接换算成道路积水深度。',
        'The peak reduction is (481.129 − 450.208) ÷ 481.129, about 6.43%. The volume reduction is 60 ÷ 1070, about 5.61%. Neither rate determines street flood depth.'
      ],
      refs: ['checks','validation']
    }
  ];
})();
