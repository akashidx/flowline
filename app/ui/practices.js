/* Flowline learning cards. Text only. Each pair is [zh, en].
   An empty code means that the concept is not an LID type in SWMM 5.1.010. */
(() => {
  'use strict';
  const manual = 'https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf';
  const jiangmen = 'https://www.pjq.gov.cn/attachment/0/261/261203/2827641.pdf';
  const swmm = (page, section) => ({
    title: '美国环保署 · SWMM 5.1 User’s Manual',
    url: manual + '#page=' + page,
    section
  });
  const cn = section => ({
    title: '江门市住建局 · 海绵城市设计指引和技术审查要点（试行，2022）',
    url: jiangmen, section
  });
  const epa = (name, slug, section) => ({
    title: 'US EPA · ' + name,
    url: 'https://www.epa.gov/system/files/documents/2021-11/bmp-' + slug + '.pdf',
    section
  });
  window.FLPracticeSources = {
    layers: swmm(292, '§3.3.14 · C.13–C.15 · [LID_CONTROLS] / [LID_USAGE]'),
    soils: swmm(48, '§3.2.2 Subcatchments · [SUBCATCHMENTS] / [SUBAREAS]'),
    store: swmm(51, '§3.2.6 Storage Units · §3.2.9 Flow Regulators'),
    cells: cn('§6.2.3 生物滞留设施 · §6.3 土壤、防渗、进水与渗排'),
    sponge: cn('§6.2.2 下沉式绿地与植草沟'),
    roofs: cn('§6.2.4 绿色屋顶'),
    porous: cn('§6.2.1 透水铺装'),
    trenches: cn('§2.2.12 渗透管渠 · §6.2.7 雨水渗透设施'),
    tanks: cn('§6.2.5 储水调蓄设施'),
    pipes: cn('§2.2.17 雨水断接技术'),
    ground: cn('§6.5.1 径流总量削减 · §6.3.1 土壤要求'),
    wet: cn('§2.2.8 雨水湿塘 · §6.2.5 储水调蓄设施'),
    dry: cn('§2.2.13 浅层调蓄池 · §6.2.5 储水调蓄设施'),
    bioEPA: epa('Bioretention (Rain Gardens)', 'bioretention-rain-gardens', 'pp. 1–3 · Siting, design and maintenance'),
    roofEPA: epa('Green Roofs', 'green-roofs', 'pp. 1–3 · Siting and maintenance'),
    paveEPA: epa('Permeable Pavements', 'permeable-pavements', 'pp. 2–5 · Base, underdrain and maintenance'),
    trenchEPA: epa('Infiltration Trench', 'infiltration-trench', 'pp. 1–3 · Hot spots, groundwater and maintenance'),
    swaleEPA: epa('Grassed Swales', 'grassed-swales', 'pp. 1–4 · Siting, design and maintenance'),
    wetEPA: epa('Wet Ponds', 'wet-ponds', 'pp. 1–4 · Permanent pool, spillway and maintenance'),
    dryEPA: epa('Dry Detention Ponds', 'dry-detention-ponds', 'pp. 1–3 · Siting, outlets and maintenance'),
    onLot: epa('On-Lot Treatment', 'on-lot-treatment', 'pp. 1–3 · Collection, pretreatment and overflow'),
    types: {
      title: 'US EPA · Types of Green Infrastructure',
      url: 'https://www.epa.gov/green-infrastructure/types-green-infrastructure',
      section: 'Bioretention (Rain Gardens) · Bioswales and Grassed Swales · Rainwater Harvesting'
    },
    maintenance: {
      title: 'US EPA · Green Infrastructure Installation, Operation, and Maintenance',
      url: 'https://www.epa.gov/green-infrastructure/green-infrastructure-installation-operation-and-maintenance',
      section: 'Installation · Operation and Maintenance'
    },
    waterButt: {
      title: 'County of San Diego · Rain Barrel Basics',
      url: 'https://www.sandiegocounty.gov/content/dam/sdc/dpw/WATERSHED_PROTECTION_PROGRAM/WatershedRebates/WRP/PDF/Rain_Barrel_Basics.pdf',
      section: 'p. 2 · Rain Barrel Maintenance Checklist'
    },
    redirect: {
      title: 'City of Portland · Downspout Disconnection',
      url: 'https://www.portland.gov/ppd/infrastructure/managing-rain-your-property/downspout-disconnect',
      section: 'How Downspout Disconnection Works · Summary of Downspout Disconnection Requirements'
    },
    removal: {
      title: 'North Carolina Department of Agriculture · Impervious Removal',
      url: 'https://www.ncagr.gov/soil-water/swcccap-imp-surface-design-manual/download?attachment=',
      section: '§§9.1–9.3 · Selection and soil preparation'
    }
  };
  window.FLPractices = [
    {
      id: 'bio', code: 'BC',
      name: ['生物滞留池', 'Bioretention cell'],
      intro: ['路边花池也能接雨。种植土下留一层碎石，石子间的空隙可以暂时存水。',
              'A planted bed takes runoff from the street. Gaps in a stone layer below the soil hold water temporarily.'],
      where: ['适合路缘带、停车场绿岛。先找低点，再看路缘开口能否把水送进去。',
              'Try a curb extension or parking island. Check that a curb opening can feed the low point.'],
      path: ['水从开口进入，先在表面浅蓄，再穿过土和碎石。水向原土下渗或由底部排水管导走。满时经溢流口排向下游。',
             'Water ponds briefly, then filters through soil into stone. It soaks into native soil or leaves by an underdrain. An overflow inlet takes excess downstream.'],
      watch: ['测池底、溢流口和排水管高程，查地下水位和土壤渗水速度。污染场地须先评估能否下渗。',
              'Survey the bed, overflow and drain levels. Test infiltration and check groundwater. Assess contamination before allowing seepage.'],
      care: ['雨后清入口泥沙，记录积水消退时间。退水变慢时检查表土和排水管。',
             'Clear inlet sediment after storms. Record how long water stands. Inspect the surface and underdrain if it takes longer to drain.'],
      model: ['BC 用表层、土层和碎石蓄水层。有底部排水管时再设 DRAIN 并核对去向。管中流出的水仍要计入下游。',
              'Use BC with surface, soil and storage layers. Set DRAIN if an underdrain exists and check its destination. Count that flow downstream.'],
      refs: ['cells','bioEPA','layers','types']
    },
    {
      id: 'garden', code: 'RG',
      name: ['雨水花园', 'Rain garden'],
      intro: ['把花境做成能接水的浅洼地。图纸上也常叫生物滞留，建模时要看土层下面有什么。',
              'Shape a planting bed into a shallow basin. The name may overlap with bioretention. Check the layers below the soil before choosing a model.'],
      where: ['适合庭院、屋面落水管旁的绿地。水应能离开建筑流入花园，并有通往下游的溢流路线。',
              'Use a garden or lawn downslope from a roof drain. Water should travel away from the building and have a clear overflow route.'],
      path: ['屋面或小径来水在花园里短暂停留，部分渗入土中，部分由植物和土表蒸散。超过蓄水深度的水从低口溢出。',
             'Roof or path runoff ponds briefly. Some enters the soil and some returns to the air through plants and evaporation. Excess spills over the low edge.'],
      watch: ['测可积水深度、土层厚度和入渗速率。沿水路确认哪些硬地会流进花园，只统计实际接入的面积。',
              'Measure ponding depth, soil depth and infiltration. Trace the paving that actually drains here before setting the contributing area.'],
      care: ['补植裸露处，清除入口沉积物。雨后记录最高水位和退水时间，再对照模型。',
             'Replant bare areas and clear deposits at the inlet. Compare observed high water and drawdown time with the model.'],
      model: ['RG 只有表层和土层。若有独立碎石层和底部排水管，按构造核对 BC。自动设计新增的是 RG，示例土壤参数需要现场复核。',
              'RG uses surface and soil only. For a stone bed with an underdrain, check BC. Auto design adds RG using example soil properties that need site checks.'],
      refs: ['cells','bioEPA','layers','types']
    },
    {
      id: 'roof', code: 'GR',
      name: ['绿色屋顶', 'Green roof'],
      intro: ['把一部分屋面做成有排水层的种植面。主要靠基质吸水和植物蒸散延缓出流。',
              'A planted roof holds rain in its growing medium and drains the excess. Plants and evaporation help restore storage.'],
      where: ['适合经专业复核能承受饱水重量、具备防水和检修条件的屋面。',
              'Use a roof with maintenance access, waterproofing and a professional check of the fully saturated load.'],
      path: ['雨落在植被和基质上，余水沿排水垫层进入雨水口。强雨时还要有独立的紧急排水路线。',
             'Rain falls on plants and growing medium. Excess travels through a drainage mat to roof outlets. Check a separate emergency overflow route.'],
      watch: ['量实际绿化面积、基质厚度、坡向与排水距离。面积要扣掉未种植的屋面。',
              'Measure planted area, medium depth, slope direction and drainage length. Exclude roof areas outside the planting.'],
      care: ['检查防水层、雨水口和溢流口，清除枯枝，及时补植裸露斑块。',
             'Check waterproofing, outlets and overflow openings. Clear debris and replant bare patches.'],
      model: ['GR 用表层、土层和 DRAINMAT 排水垫层。只接自身降雨时，不透水来流比例填 0。屋顶排水要接入后续水路。',
              'GR uses surface, soil and DRAINMAT. Set FromImp to 0 for direct rainfall only. Route roof drainage to the next part of the system.'],
      refs: ['roofs','roofEPA','layers']
    },
    {
      id: 'paving', code: 'PP',
      name: ['透水铺装', 'Permeable pavement'],
      intro: ['雨水穿过面层孔隙或砖缝，暂存在下方碎石中。要看整套铺装做法。',
              'Rain passes through pores or joints and collects in the stone base. Check the full pavement section.'],
      where: ['先看人行道、广场和低速停车位。车辆荷载、场地坡度和上游带泥量会影响选择。',
              'Consider walks, plazas and parking bays. Check traffic loads, slope and sediment washed in from nearby ground.'],
      path: ['雨水经面层进入基层，再向土里渗或由底部管道排走。孔隙堵塞或基层满水时，余水沿地表流向雨水口。',
             'Water passes through the surface into the base, then seeps into soil or drains through a pipe. If clogged or full, excess runs to a surface inlet.'],
      watch: ['分别测铺装面层和底土的渗水速度。查基层厚度、防渗层及排水出口，避免把面层透水率当成底土能力。',
              'Test surface and subgrade infiltration separately. Verify base depth, any liner and the drain outlet. Surface permeability alone cannot describe the soil.'],
      care: ['定期吸扫孔隙和接缝。暴雨后标出积水处，再测渗水速度并查堵塞。',
             'Vacuum the pores and joints. Mark ponding after storms, repeat infiltration tests and investigate clogging.'],
      model: ['用 PP 分开描述面层 PAVEMENT、基层 STORAGE 和可选排水管。按实际铺装面积布设，同一块地不要再重复计算去硬化。',
              'Use PP for PAVEMENT, STORAGE and an optional drain. Assign the paved footprint once and avoid double counting it as depaving.'],
      refs: ['porous','paveEPA','layers']
    },
    {
      id: 'trench', code: 'IT',
      name: ['渗透沟', 'Infiltration trench'],
      intro: ['这是一条填满碎石的蓄水沟。真正装水的是石子之间的空隙。',
              'A stone-filled trench holds runoff in the spaces between stones. Only the voids provide storage.'],
      where: ['适合能下渗的狭长地带。水中泥沙较多时先拦泥，污染风险高或地下水位浅时先评估场地。',
              'Consider narrow strips with infiltrating soils. Trap sediment first. Assess shallow groundwater and pollution risks before siting.'],
      path: ['来水经沉砂区进入碎石层，逐渐从沟底下渗。有排水管时一部分流向下游，满水后由旁通口分流。',
             'Runoff passes a sediment trap and fills the stone bed. It seeps through the bottom or drains through a pipe. A bypass carries excess when full.'],
      watch: ['测沟底渗水速度、季节性最高地下水位和碎石孔隙率。若沟底封闭且没有出水口，雨后很难恢复蓄水空间。',
              'Check bottom infiltration, seasonal high groundwater and stone voids. A sealed trench without an outlet may stay full.'],
      care: ['清理沉砂区，雨后从观察井记录水位下降过程。若退水持续变慢，检查积泥。',
             'Clear the sediment trap. Track water levels in an observation well after rain and investigate sediment if drainage slows.'],
      model: ['IT 用表层和蓄水层。STORAGE 的孔隙比是空隙体积除以固体体积。孔隙率 n 先写成小数，再用 n/(1−n) 换算。',
              'IT uses surface and storage. The STORAGE void ratio is void volume divided by solid volume. Convert porosity n, entered as a fraction, using n/(1−n).'],
      refs: ['trenches','trenchEPA','layers']
    },
    {
      id: 'swale', code: 'VS',
      name: ['植草沟', 'Vegetated swale'],
      intro: ['一条有纵坡的浅草沟，让水沿路慢慢流。沟内有机会下渗，也要能把余水送走。',
              'A shallow grass channel slows runoff along a slope. Some water may soak in, and the channel must convey the rest.'],
      where: ['适合道路侧带、绿道边缘和连续绿廊。先确认沟尾有出路，陡坡要核查冲刷。',
              'Consider verges, trail edges and continuous green strips. Confirm a downstream outlet and check erosion on steep ground.'],
      path: ['路面雨水分散进入草沟，沿草面向下游流。超过沟岸时水会漫出，需要查明它会经过哪里。',
             'Road runoff spreads into the channel and travels through grass to the outlet. Trace where water would go if it overtopped the banks.'],
      watch: ['测沟底起终高程、长度、横断面和植被覆盖。不要把横向边坡当成顺水方向的纵坡。',
              'Survey bed levels at both ends, length, cross section and cover. Distinguish bank slope from slope along the flow path.'],
      care: ['保持草面连续，清除路口和涵洞前的堵物，修补冲坏或踩实的沟底。',
             'Maintain grass cover, remove debris near crossings and culverts, and repair eroded or compacted sections.'],
      model: ['VS 用表层描述草沟。核对纵坡百分数、边坡水平与垂直之比和出流面宽度。若需分析涵洞顶托，另建明渠和管网。',
              'For VS check longitudinal slope in percent, horizontal-to-vertical side slope and outflow width. Model channels and culverts separately to study backwater.'],
      refs: ['sponge','swaleEPA','layers','types']
    },
    {
      id: 'barrel', code: 'RB',
      name: ['雨水桶', 'Rain barrel'],
      intro: ['用容器接住屋面雨水，留到雨后浇灌或缓慢排出。下次降雨前的空余容量最关键。',
              'Collect roof water for later irrigation or gradual release. Available space just before the next storm matters most.'],
      where: ['适合小屋面、庭院和有稳定非饮用水需求的地方。先落实谁来用水、什么时候排空。',
              'Consider small roofs and gardens with reliable non-potable demand. Plan who will use the water and when storage will be available again.'],
      path: ['雨水从落水管经过滤网进桶。底阀排水或取水腾出空间。满桶后，溢流管把水引到远离基础的排水点。',
             'A screened downspout feeds the barrel. Draw-off or a valve frees space. A full barrel overflows through a pipe to a drainage point away from foundations.'],
      watch: ['核对接入的屋面面积、可用容积、雨前水位和出水速度。满桶不能再次存下标称容量。',
              'Check connected roof area, usable volume, initial level and release rate. A full barrel has no spare capacity.'],
      care: ['清洗滤网，保持盖口防蚊，查漏水和溢流管。记录实际取水量。',
             'Clean screens, keep openings mosquito-proof and check leaks and overflow. Record the water actually used.'],
      model: ['RB 用蓄水层和排水设置。排水延时按雨停后的小时数填，填 0 表示持续开启。模型排出的水不能直接当成实际回用量。',
              'RB uses storage and a drain. Delay is in dry hours after rain. Zero keeps the drain open. Reported drain flow alone does not measure actual reuse.'],
      refs: ['tanks','waterButt','layers','types']
    },
    {
      id: 'disconnect', code: 'RD',
      name: ['屋面断接', 'Downspout disconnection'],
      intro: ['把原本直接接入管网的落水管改送绿地。屋面面积不变，改变的是水往哪里走。',
              'Redirect a downspout from a pipe to planted ground. The roof stays the same size, but its runoff takes a different route.'],
      where: ['适合有足够透水绿地、地势朝远离建筑方向下降的屋面周边。避免把水引向邻地。',
              'Look for pervious ground sloping away from buildings, with room to spread runoff. Avoid sending water onto neighboring property.'],
      path: ['落水管把水送到防冲刷的散水处，水铺开后进入土中。接不下的水要有通往下游的地表路线。',
             'The downspout discharges onto a protected spreader. Water fans out and enters the soil. Provide an overland route for any excess.'],
      watch: ['量每根管接的屋面面积、受水绿地大小和坡向。检查基础、地下室入口及低洼步道。',
              'Measure the roof area per downspout, receiving lawn area and slope. Check foundations, basement entrances and low paths.'],
      care: ['清理天沟和落水管，雨天观察出口有无冲刷、倒流或积水。',
             'Clear gutters and downspouts. During rain, look for scour, backflow or ponding near the outlet.'],
      model: ['RD 的 DRAIN 按 mm/h 或 in/h 填天沟和落水管的过水能力。送回本区绿地时，核对 ToPerv 和接水面积。屋面只计一次。',
              'RD uses DRAIN for gutter and downspout capacity in mm/h or in/h. Check ToPerv and available ground when returning flow to local soil. Count the roof area once.'],
      refs: ['pipes','redirect','layers']
    },
    {
      id: 'landscape', code: '',
      name: ['下凹绿地', 'Sunken green space'],
      intro: ['把草坪或花境做得比周边略低，让雨水临时停一停。是否能蓄水，取决于入水口和最低溢流边的位置。',
              'A lowered lawn or bed holds runoff briefly. Its inlet and lowest spill edge determine whether it can actually store water.'],
      where: ['适合能短时积水、且可绕行的庭院或公园绿地。主要出入口和无障碍通道要保持可达。',
              'Consider planted areas in parks and courtyards that can pond briefly. Keep entrances and accessible routes usable.'],
      path: ['雨水越过低路缘进入绿地，部分入渗，水位升到低口时排往下游。四周高边封住入口时，草坪只能接自身降雨。',
             'Runoff crosses a low curb and collects in the lawn. Some soaks in and excess leaves at the spill edge. A continuous raised curb can exclude outside runoff.'],
      watch: ['测入口、低点和溢流口高程。按不同水深量实际淹没面积，不能用全园面积乘最深水深。',
              'Survey inlet, low point and spill elevation. Measure flooded area at several depths. Multiplying total park area by maximum depth overstates irregular storage.'],
      care: ['保持开口畅通，查沉陷和裸地，雨后记录积水范围及消退时间。',
             'Keep openings clear, check settlement and bare soil, and record ponded area and drawdown time after storms.'],
      model: ['没有同名 LID。零散浅洼可用透水面洼蓄深度概化。有明确池形和出口时用调蓄节点。做了专门土层才按构造核对 RG 或 BC。',
              'There is no dedicated LID code. Use pervious depression storage for scattered hollows or a storage node for a defined basin and outlet. Check RG or BC for engineered beds.'],
      refs: ['sponge','soils','store','onLot']
    },
    {
      id: 'deseal', code: '',
      name: ['去硬化', 'Depaving'],
      intro: ['拆掉不再需要的硬铺装，恢复能吸水的土壤和植被。关键是压实的基层也要处理。',
              'Remove unnecessary paving and restore soil and vegetation that can absorb rain. Check the compacted layers beneath the old surface.'],
      where: ['优先找闲置停车位、过宽铺地或废弃小路。先核查车辆、消防、无障碍和地下管线需求。',
              'Start with unused parking, oversized plazas or redundant paths. Check access, emergency routes, accessibility and utilities.'],
      path: ['雨落在恢复的地面，一部分进入土中或留在浅洼里。水多时仍会沿坡流到下游雨水口。',
             'Some rainfall enters restored soil or collects in hollows. Excess still follows the slope to downstream drains.'],
      watch: ['实测拆除面积和改造后入渗能力。只换表面颜色、铺人造草皮或留下不透水底板，不能据此认定已恢复下渗。',
              'Measure the removed area and test infiltration afterward. A surface finish or turf over a sealed slab does not establish restored infiltration.'],
      care: ['保护新土免受车辆再次碾压，及时补植，雨后复测渗水和冲刷。',
             'Protect restored soil from traffic, replant where needed and recheck infiltration and erosion after rain.'],
      model: ['自动设计按扣除已有设施后的地表面积降低不透水率。总汇水面积不变，土壤参数也不会自动更新。若改成透水铺装，另核对 PP。',
              'Auto design reduces imperviousness on the non-LID area. Total catchment area and soil inputs stay unchanged. For a permeable pavement section, check PP.'],
      refs: ['ground','removal','soils','maintenance']
    },
    {
      id: 'pond', code: '',
      name: ['湿塘', 'Wet pond'],
      intro: ['平时保留水面的雨水塘。想让它调蓄暴雨，要看正常水面以上还留了多少可用空间。',
              'A wet pond keeps a permanent pool. Its storm storage depends on the space still available above the normal water level.'],
      where: ['适合有足够用地和来水维持常水面的场地。景观池若未接入雨水或水位已满，削峰作用可能很小。',
              'Look for enough land and inflow to sustain a pool. A decorative pond with no runoff connection or spare space may offer little peak reduction.'],
      path: ['来水先到便于清淤的沉砂区，再入主塘。水位上升后经出水口缓排，超量来水通过专门溢流通道下泄。',
             'Water first enters a sediment forebay, then the main pool. As levels rise, an outlet releases water gradually. A spillway passes excess flow.'],
      watch: ['测常水位、暴雨前水位、出水口和溢流口高程。核对池岸安全、下游水位与回水影响。',
              'Survey normal and pre-storm levels, outlet and spillway elevations. Check bank safety and whether downstream water can back up into the pond.'],
      care: ['查淤积、水质、岸坡冲刷和出口堵塞。清淤前复测塘底与可用容积。',
             'Check sediment, water quality, bank erosion and blocked outlets. Resurvey the bed and available volume before sediment removal.'],
      model: ['用独立的 STORAGE 调蓄节点输入水深与水面面积关系，填雨前水深，再接出流设施和溢流堰。不要把常水体积当成空库容。',
              'Use a STORAGE node with depth versus surface area and a pre-storm depth. Connect outlet controls and a spillway. The permanent pool already occupies storage.'],
      refs: ['wet','wetEPA','store']
    },
    {
      id: 'detention', code: '',
      name: ['干式调蓄池', 'Dry detention basin'],
      intro: ['平时基本无水，暴雨时暂存来水，再慢慢排出。即使下游峰值降低，整场排水总量也可能相近。',
              'Usually dry, this basin fills during storms and drains slowly. It may reduce the downstream peak while releasing a similar total volume.'],
      where: ['适合有足够空间、可控制出流的公园低地或独立池体。兼作活动场地时要另核对封闭、疏散和恢复开放条件。',
              'Consider a park low point or dedicated basin with a controlled outlet. If shared with recreation, plan closure, evacuation and reopening.'],
      path: ['上游来水在池内抬高水位，小孔缓慢放水。水位再升时，经较高的溢流堰或泄水通道排走。',
             'Upstream runoff raises the basin level. A small outlet releases it slowly. A higher weir or spillway takes excess as water rises.'],
      watch: ['量池底和出水口高程、孔口尺寸及各水深的水面面积。核对末次报告水位和下一场雨前还能存多少水。',
              'Measure floor and outlet levels, opening size and surface area at each depth. Check the final reported level and spare capacity before the next storm.'],
      care: ['雨后检查出水孔、拦污栅、沉积物和冲刷，记录排空时间。排水过慢先查堵塞及下游顶托。',
             'Inspect the outlet, trash screen, sediment and erosion after rain. Record emptying time and check for blockage or downstream backwater if it drains slowly.'],
      model: ['用 STORAGE 节点配孔口和堰。分别比较池前后流量、最高水位及溢流，延长模拟直到看清退水。地表径流峰值不能代替池出口峰值。',
              'Connect a STORAGE node to an orifice and weir. Check inflow, outflow, peak level and overflow through drawdown. The surface runoff peak is different from the outlet peak.'],
      refs: ['dry','dryEPA','store']
    }
  ];
})();
