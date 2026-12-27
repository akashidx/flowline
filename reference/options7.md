> 模块开发记录。以下是对应开发阶段的验证条件，当前验收范围见 [桌面验收说明](desktop7.md) 与 [逐项对照](review51.csv)。

# 5.1.010 模拟选项

在工程中打开模拟选项。先设置常规、日期和步长，再按需填写动态波和接口文件。右侧显示总时长、报告窗口、风险和待写入的字段。应用时一次写入编辑历史，取消不改模型。打开窗口期间若工程已改变，窗口会拒绝提交旧版本。

## 入口和覆盖

加载 `ui/opt7.css` 和 `ui/opt7.js` 后调用 `Flow7Options.open(tab)`。默认页为 GENERAL，可传页名、具体关键字或接口类型，大小写均可。例如 `Flow7Options.open('LINK_OFFSETS')` 定位管端偏移，`Flow7Options.open('HOTSTART')` 定位已有热启动引用。窗口占用或计算中返回 false。读取工程文本、切换数据表和应用修改分别复用桌面现有的 source、dataTab 和 edit。

对照 [5.1 窗体记录](swmm51-controls.csv) 的 TANALYSISOPTIONSFORM、TIFACEFILEFORM 与 [EPA 5.1 手册第 8.1 节](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=125)，保留五页的主要操作。表单覆盖 [5.1.010 选项表](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/keywords.c#L68-L87) 中 40 个 OPTIONS 项、2 个 REPORT 项及 FILES 六类引用。

| 页面 | 可编辑项 |
| --- | --- |
| GENERAL 常规 | FLOW_UNITS、LINK_OFFSETS、INFILTRATION、FLOW_ROUTING、MIN_SLOPE、ALLOW_PONDING，六个 IGNORE 开关分别对应降雨径流、融雪、地下水、RDII、水力和水质，另有 REPORT 的 INPUT、CONTROLS |
| DATES 日期 | START_DATE、START_TIME、REPORT_START_DATE、REPORT_START_TIME、END_DATE、END_TIME、SWEEP_START、SWEEP_END、DRY_DAYS |
| STEPS 时间步长 | REPORT_STEP、WET_STEP、DRY_STEP、ROUTING_STEP、SKIP_STEADY_STATE、SYS_FLOW_TOL、LAT_FLOW_TOL |
| DYNAMIC 动态波 | INERTIAL_DAMPING、NORMAL_FLOW_LIMITED、FORCE_MAIN_EQUATION、VARIABLE_STEP、MINIMUM_STEP、LENGTHENING_STEP、MIN_SURFAREA、MAX_TRIALS、HEAD_TOLERANCE、THREADS。折叠区另有 SLOPE_WEIGHTING、COMPATIBILITY |
| FILES 接口文件 | RAINFALL、RUNOFF、HOTSTART、RDII、INFLOWS、OUTFLOWS。逐行添加、选入、编辑、移除 |

TEMPDIR 保留原文，桌面运行时由 main.prepare 使用隔离目录。原表中其他报告设置仍由数据工作区管理。EVENTS 入口定位到日期页并提示引擎限制，不能生成 [EVENTS]、RULE_STEP 或 SURCHARGE_METHOD。连续时段可输入多场雨，需重置初始条件的独立场次应分开试算。

## 缺省与易错项

- “缺省”表示该项未显式写入模型。↺ 移除单项覆盖，“随模拟开始”移除起报日期与时刻两项，“本页用引擎缺省值”仅移除动态波常用十项。还原全部放弃窗口里的修改。动态波缺省操作不会删除兼容项。
- 依据 [project.c 的初始化](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/project.c#L776-L829)，未指定时使用 CFS、HORTON、KINWAVE、DEPTH。模拟起止默认均为 01/01/2004 零时，需要给出有效终点。起报早于模拟开始时引擎会截齐。日期按月/日/年，清扫季按平年的月/日。变更日期不移动序列。模型时钟不含时区换算。
- 湿天、干天、报告默认分别为 300、3600、900 秒。这三个字段的纯数值表示小时，编辑时按“天 + 时分秒”合并为总小时写入。水力与延长步长的纯数值表示秒，默认分别为 300 与 0。报告间隔不应小于水力步长。实际保存点数以 OUT 为准，短时峰值可能落在两个时刻之间。详见 [时间检查](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/project.c#L129-L163) 和 [选项读取](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/project.c#L514-L698)。
- 变步长系数输入 75 表示 75%，写为 0.75，0 关闭变步长。最小变步长默认 0.5 秒，受水力步长约束。最小面积、水头容差、最多迭代次数填 0 分别采用 12.566 平方英尺、0.005 英尺、8 次。参数单位随公英制联动。见 [dynwave.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/dynwave.c#L155-L169)。线程填 0 由引擎决定。
- 这份求解器省略 INERTIAL_DAMPING 时，实际结果与显式 FULL 相同。源码设为 SOME，其 [枚举值](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/enums.h#L465-L469) 与 [FULL_DAMPING](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/enums.h#L354-L357) 都为 2。不可把 GUI 模板的初始选项当作已有文件省略该项的运行效果。
- 过程勾选对应 IGNORE 写 NO。更换单位、偏移定义及部分模型公式需要确认影响，既有输入不会自动换算。切入恒定流或运动波时复用 Audit 检查反坡等冲突。仍可保存待修复的工程。Brookside 改用运动波会因 P8 反坡被求解器拒绝。
- 保留未改动行、换行符、未知字段、既有引号与行尾注释。移除带注释的设置会保留独立注释。重复或不完整的已知选项会锁定，宜先核对原文。不是对整个 INP 的语法认证。

## 接口边界

[iface.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/iface.c#L76-L145) 中降雨、径流、RDII 每类只有一个文件位置。热启动可各有一个 USE 和 SAVE。INFLOWS 只读，OUTFLOWS 只写。引用同名输入和输出、重复输出或与启用的 LID 报告重名会阻止接口改动。浏览读取经 pickHot7 或 pickInterface7，取消保留原路径。热启动浏览额外核对签名。其他文件的对象、时段和单位仍需按实际工程复查。使用 RUNOFF 会跳过地表径流重算。

新增 SAVE 使用普通文件名，支持 dat、txt、hsf、hot、rif、bin、int、ifc、rdi、rdii。桌面计算把接口文件暂存于运行目录，需从结果页另存。移除接口引用不删除实际文件。外部程序直接运行 INP 时应自行确认输出路径。

## 复核方法

从源码根目录执行 `node tests7/opt_test.js` 可验证九个配套 INP 原样往返及编辑边界。带 `--engine` 时只在 tests7 下新建隔离目录，并先校验 swmm5.exe 的 SHA-256 为 `217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530`。

本机 16 次短算合计 120 项检查通过。Brookside 47 个保存时刻，基准、显式 FULL、补齐全部 42 项、随模拟开始以及输出三种接口文件的 OUT 摘要前 12 位均为 `8a49baecbd5b`，PARTIAL 为 `62fa03ef269c`，NONE 为 `4d20783ffbf5`。再次读取热启动和径流并写出新末态成功。预期拒绝包括反坡 ERROR 115、清扫季 02/29 的 ERROR 213、[EVENTS]、EVENTS YES、RULE_STEP 和 SURCHARGE_METHOD 的 ERROR 205。

“5.1 界面示例值”单独恢复原版 5.1.010 界面另存 Brookside 时的动态波设置，包括 PARTIAL、0.75 和单线程。直接删去显式惯性项时本机求解器按 FULL 运行。这两个入口保留独立语义，不能据此推定所有原版项目均默认设置 PARTIAL。

开发环境执行 `python -B -X utf8 tests7/opt_view.py`，再加 `--small` 复测。WebView2 在 1280×785 和 840×617 各通过 181 项检查，含双语、风险确认、还原、只提交一次、过期工程拒绝、接口选择取消与保留原值。使用真实表单，文件选择和工程提交回调为隔离替身。未启动原版图形程序，未宣称所有模型数值等价。
