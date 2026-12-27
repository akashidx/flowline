> 模块开发记录。以下是对应开发阶段的验证条件，当前验收范围见 [桌面验收说明](desktop7.md) 与 [逐项对照](review51.csv)。

# 7.0 高级模型编辑与水力接口合并

依据是本仓库 [SWMM 5.1.010 窗体清单](swmm51-controls.csv)、[EPA 5.1 用户手册附录 C](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=211)、[EPA 的 v5.1.10 求解器源文件](https://github.com/USEPA/Stormwater-Management-Model/tree/v5.1.10/src)和本地引擎实算。清单用于确认原界面意图，字段和单位按本版读取器核对。未启动或自动操纵原版 GUI，没有逐项比对原版屏幕表现。

## 如何使用

在高级编辑中选择一类记录。左侧可搜索和新建，中间修改参数，右侧核对将写入的行，展开“当前原文”比较。点击“应用到模型”后进入当前工程的撤销历史。修改共享设施、含水层或单位线时先看右侧列出的关联变动。应用后需要重新运行才有新结果。

入口为 `Flow7Advanced.open()` 或 `Flow7Advanced.open('LID_CONTROLS')`。下面 23 个区段名均可直接传入。图形表单与既有表格共用工程原文，界面随软件中英文设置切换。窗口内只处理一个记录的草稿，切换前可取消。工作区运行中或原始文本已变化时拒绝写入。

另可调用 `Flow7Advanced.open('LID_GROUP','S6')` 打开按汇水区分组的布设清单。总占地按单元数量乘单个单元面积累计，接入比例针对同区非设施硬地。可维护多条布设，查看合计和剩余面积，复制、编辑或确认删除单条记录。存在其他布设时不提供直接覆盖整个分区的快捷写入。

### 调控与报告

| INP 区段 | 可编辑内容与边界 |
|---|---|
| CONTROLS | 规则名、IF、AND、OR、THEN、ELSE、多动作、PRIORITY。节点、管道、泵、孔口、堰、出流设施和模拟时钟按可用属性联动。支持对象互比、持续开闭时间、固定值、CONTROL 曲线、时间序列和三参数 PID。核对对象、时间、状态和设定范围。 |
| REPORT | NODES、LINKS、SUBCATCHMENTS 可选全部、不输出或逐项勾选，也可搜索、清空。INPUT、CONTINUITY、FLOWSTATS、CONTROLS 可开关。部分输出会影响依赖完整 OUT 的地图和分析。 |

参考原窗体 TCONTROLSFORM、TREPORTINGFORM 和 [controls.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/controls.c)、[report.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/report.c)。OR 的优先级高于 AND。此版本实测 `NODESTATS YES` 被当作节点选择并报错 209，因此没有把它列为可写开关。

### 海绵设施

[手册 C.13–C.15](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=246)与 [lid.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/lid.c) 对应 TLIDCONTROLDLG、TLIDGROUPDLG、TLIDUSAGEDLG。此引擎的 8 类代码为 BC 生物滞留、RG 雨水花园、GR 绿色屋顶、IT 渗沟、PP 透水铺装、RB 雨水桶、VS 植草沟和 RD 屋面断接。

| INP 区段 | 可编辑内容与边界 |
|---|---|
| LID_CONTROLS | 按类型组织构造层，支持增减可选层和查看层次示意。既有设施的类型固定，另建一项可选择其他类型。改名同步更新 LID_USAGE，仍有引用时不可删除。 |
| LID_USAGE | 汇水区、设施、数量、单体面积、出流宽度、初始饱和度、截接比例、是否回流透水区、详细报告路径与排水去向。表单同时显示本项和其余设施的面积与截接比例，核对总额、报告重名、去向同名及植草沟宽度。 |

- SURFACE 的高度、植被体积占比、糙率、坡度和边坡比。SOIL 的厚度、孔隙率、田间持水率、萎蔫点、导水率、导水率斜率和吸力水头。
- PAVEMENT 的厚度、孔隙比、不透水比例、渗透率和堵塞系数。STORAGE 的厚度、孔隙比、渗漏率和堵塞系数。DRAIN 的系数、指数、偏移和延迟。DRAINMAT 的厚度、孔隙率和糙率。
- 孔隙比是孔隙与固体之比，孔隙率是孔隙占总体积的比例。剖面仅示意层次。厚度按毫米或英寸，宽度按米或英尺，单体面积按平方米或平方英尺。面积检查采用 1 ha = 10,000 m²、1 ac = 43,560 ft²，严格限制总量不超汇水区面积。引擎内部另有单位常数及小数容差。
- 截接比例针对非设施区不透水面的径流，按整组设施计一次。数量为零时引擎跳过该行。布设表只描述分区级连接，不确定花园的平面坐标、土壤实测值或方案可建性。

### 入流与时段

| INP 区段 | 可编辑内容与边界 |
|---|---|
| INFLOWS | 节点、流量或污染物、序列、FLOW/CONCEN/MASS、单位系数、缩放、基线和基线模式。空序列按双引号占位，可只设基线。 |
| DWF | 节点、变量、均值和最多四个时段模式。防止同周期重复覆盖。 |
| PATTERNS | 逐月 12 项、周内 7 项、逐小时或周末 24 项。有倍数图、均值和首项填满。周日排第一，周末小时模式替代普通小时模式。 |
| HYDROGRAPHS | 单位线组、雨量计、全年或逐月、快中慢三类 R/T/K、最大初损、恢复率和初始损失。检查有效月份的 R 合计，曲线图仅示相对形状。 |
| RDII | 受水节点、单位线组和服务面积。改单位线组名时联动更新，仍在使用的组不可直接删除。 |

[手册 C.9](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=235)对应 TINFLOWSFORM、TPATTERNFORM 和 TUNITHYDFORM。直接入流与旱流的乘积、叠加和周末替代见 [inflow.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/inflow.c)。已有雨量计引用的时间序列不能再用作直接入流、控制、气温、蒸发或外部累积，见 [gage.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/gage.c) 的 gage_validate。

### 水质与用地

| INP 区段 | 可编辑内容与边界 |
|---|---|
| POLLUTANTS | MG/L、UG/L、#/L，降雨、地下水、RDII、旱流和初始浓度，衰减、融雪、伴生污染物与比例。检查自引用及循环。 |
| LANDUSES | 名称、清扫间隔、可清除比例和距上次清扫日数。 |
| BUILDUP | 用地与污染物、NONE、POW、EXP、SAT、EXT、各自系数、外部序列和面积或路缘长度基准。 |
| WASHOFF | NONE、EXP、RC、EMC，系数、指数、清扫和处理效率。效率填百分数。 |
| COVERAGES | 按汇水区编辑一项或多项用地及面积百分比，合计不超过 100%。 |
| LOADINGS | 按汇水区编辑多个污染物的单位面积初始负荷，使用 kg/ha、lb/ac 或相应计数单位。 |
| TREATMENT | 节点、污染物、R 去除比例或 C 出流浓度、函数与变量插入。校验同节点的 R_ 依赖、循环及缺少的处理式。 |

参考 [手册 C.10–C.12](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=240)、[landuse.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/landuse.c) 和 [treatmnt.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/treatmnt.c)。已被使用的污染物、用地或时段模式更名、删除及部分单位或周期变更需要先解除依赖。不会自动换算现存系数。

### 地下水与气象

| INP 区段 | 可编辑内容与边界 |
|---|---|
| AQUIFERS | 土壤含水率参数、导水率及斜率、张力斜率、上下层蒸发、深渗、底部标高、初始水位、含水率和逐月模式。改名联动 GROUNDWATER。 |
| GROUNDWATER | 汇水区、含水层、节点、地面标高、A1/B1/A2/B2/A3、固定水深、节点标高、分区初始条件。节点标高留空时用星号占位。 |
| GWF | 侧向或深层地下水公式、变量与函数插入。侧向公式与标准项叠加。 |
| TEMPERATURE | 序列或气象文件与起读日、逐月或文件风速、雨雪分界、前期气温权重、负融雪比、海拔、纬度、经度修正及两类地表各 10 项积雪消退曲线。 |
| EVAPORATION | 固定值、逐月、时间序列、气温推算、气象文件与蒸发皿系数、月恢复模式、仅干时蒸发。依赖气象文件的设置需先有 FILE 来源。 |
| ADJUSTMENTS | 温度、蒸发的逐月增量及雨量、导水率的逐月倍数。 |
| SNOWPACKS | 可清扫铺装、其他硬地、透水地，各有最小与最大融化系数、融雪基温、持水比例、初始雪水和自由水、清扫占比或全覆盖雪深。可加清运阈值及五项分配。 |

对应 TAQUIFERFORM、TGROUNDWATERFORM、TGWEQNFORM、TCLIMATOLOGYFORM 和 TSNOWPACKFORM。参见 [手册 C.1–C.2](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=211)、[C.17](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=257) 以及 [snow.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/snow.c) 和 [climate.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/climate.c)。分配到其他分区时要求目标具备另一积雪组和透水面积。设置气象文件仅检查路径写法，需用户确认证据、格式与日期。

## 单独的水力接口合并

`Flow7Combine.open()` 对应 TFILECOMBINEFORM 与 [EPA 手册第 171–172 页](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=171)。在两个上游模型中使用 `SAVE OUTFLOWS`，取各自保存的水力接口文本。选好两份文件后核对时间、单位、共享节点和警告，再保存一个全新的 .dat。下游模型用 `USE INFLOWS` 引用它。确认下游模型有对应入口 ID、污染物和时间范围，求解器可能忽略未匹配节点。不会替用户改工程或覆盖同名文件。

- [5.1.010 的 iface.c](https://github.com/USEPA/Stormwater-Management-Model/blob/v5.1.10/src/iface.c) 按头部列出的节点顺序读取各时段，程序会逐行验证编号和时标。限 UTF-8 或 ASCII 文本，单份最多 64 MiB、250 万个数据值，至少两个完整时刻。INP、二进制 OUT、热启动和降雨等其他文件无法合并。
- 两侧同名变量单位须一致。节点和污染物取并集，共有节点流量相加，浓度按流量加权。流量不超过 0.000001 时浓度记零。缺污染物的一侧按零浓度。反向流仅接受纯流量文件。
- 步长需为整倍数，首时刻落在同一较短步长网格上。按较短步长对流量和浓度分别线性内插，含记录中跳过的时刻。超出一侧实际时段时该侧补零。界面要求确认这些可能改变解释的处理。此为本实现的保守口径，未逐点对照旧 GUI 对错位与缺测的处理。

## 实测与未覆盖范围

在仓库根目录运行下列命令。引擎测试会先匹配主程序中声明的完整 SHA-256，然后仅在各自新建的 tests7 临时目录运行。WebView2 自测需 Windows 项目 Python 和 WebView2，使用隔离的离屏控件与测试回调，无外部鼠标或键盘操作。

```powershell
node tests7/inp_advanced7.js --engine
python -B -X utf8 tests7/inp_view7.py
python -B -X utf8 tests7/inp_view7.py --small
python -B -X utf8 tests7/combine_test.py --engine
python -B -X utf8 tests7/combine_view.py
python -B -X utf8 tests7/combine_view.py --small
```

- 高级编辑有 278 项纯脚本断言。10 份真实引擎输入覆盖控制规则、PID、曲线与时间序列动作、入流与水质、外部累积、气象与积雪、公英制 8 类设施以及从无到有的花园。运行报告无编号错误或警告。两套 LID 均在报告中读到全部 8 个改名后的设施，且取得单独明细。
- 水力接口合并用两个真实 5 分钟与 10 分钟上游模型和一个下游模型验证。输出共 48 个时刻、2 个入口。下游 OUT 两节点的侧向流量峰值约为 3031.31 与 3031.99 L/s，TSS 峰值为 75 与 50 mg/L。接口采样峰值与下游报告时刻值并不完全相同。另用合成数据覆盖闰日、重复、缺列、单位冲突、节点顺序、插值、浓度混合、拒绝覆盖和来源过期。
- 在 1280 × 785、840 × 617 两种离屏 WebView2 尺寸上，高级编辑各通过 519 项交互检查，合并界面各 69 项。合并的文件对话框由测试桩提供选择，未测试真实用户点击系统对话框。
- 扩展的中英 WebView2 测试 `tests7/inp_bilingual7.py` 在上述两种尺寸分别通过 1204 项检查，每种语言完成 33 次模型提交，包含独立设施组和气象、时间模式、报告筛选。相关对象、字段及验证边界见 [逐项记录](parity-inp.json)。
- 这些测试验证输入、运行和交互，不构成现场参数校准。没有对所有开关、公式及数据组合穷举。公式解析器仅支持 5.1 常用算式、数字指数和可识别变量，不能证明全时段无除零或取值域错误。旧式单位线、不规则引用、无法可靠回写的附加层或新版本字段需转到表格或原文。应用会复用原行间隔，保留无关原文和批注，已修改记录可能规范化关键字、占位符或续行。未实现原 GUI 外观逐像素复刻，也未新增 5.2 专属字段。
