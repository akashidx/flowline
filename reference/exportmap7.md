> 模块开发记录。以下是对应开发阶段的验证条件，当前验收范围见 [桌面验收说明](desktop7.md) 与 [逐项对照](review51.csv)。

# 地图导出

按 **F7 → 原版功能索引 → 地图导出**。先选文件格式，核对图层、对象数、坐标范围和地图单位，再点 **另存为**。请选择新文件名。导出不改工程，也不要求先运行模型。

## 用溪畔社区试一次

1. 打开示例 `Brookside.inp`。在导出窗口选择 **DXF**，保留所有图层。默认应有 12 个汇水区、12 个节点、11 条管线、1 个雨量计。原示例没有手工地图文字。
2. 在 **检查井** 中选择空心圆、实心圆或实心方形。出流口、调蓄池和分流节点另用区分符号。要按对象查找，可勾选 **附加自动编号**。
3. 导出后需要将分区边界作为场地读回时，选择 `SUBCATCHMENTS` 为边界层，按需选 `ID_SUBCATCHMENTS` 为文字层。检查单位为米。此例对应 12 个分区，图形投影面积合计 290,428 m²。此数来自多边形，水文计算仍按模型面积参数执行。
4. 若显示有坐标缺失或无效，先核对警告中的编号。管线缺端点，或有无效折点时，整条管线会跳过。核对后可以明确接受部分导出。没有可用平面坐标时请先补齐几何。

**范围。** 从当前 INP 的地图范围和所选对象重绘全图。范围不足时向外扩至覆盖对象；未给出有效范围时按几何计算。标注在插图边缘另留空白。视口缩放、当前选择、背景图片、结果专题和动画时刻均不随图带出。符号与字高是排版尺寸，不表示真实设施大小。预览用于检查对象及其分布，最终 CAD 颜色、实心填充和字体还取决于接收端。

## 格式与边界

|格式|包含内容|使用注意|
|---|---|---|
|DXF|AC1021 文本，UTF-8，模型空间原始 XY。汇水区为闭合 LWPOLYLINE，管线为包含两端及折点的开口 LWPOLYLINE，保留 LABELS 文字|单位取自 MAP。米、英尺分别写入 INSUNITS 6、2，度或未定义时写 0。无坐标投影转换，不反推高程或真实测量长度。|
|MAP|按 SWMM 地图区段记录 MAP、COORDINATES、VERTICES、POLYGONS 及存在的 SYMBOLS、LABELS。管线折点不重复写入端节点。|固定导出全部可用地图对象。没有水文输入、管网连接表、底图或本机文件引用，单独文件不能运行。纯英文时为 ASCII，非 ASCII 时为 UTF-8，应先核对旧软件的编码支持。|
|EMF|Windows 增强型图元文件，220 mm 长边，以 GDI 记录线条、面、符号和 Unicode 文字，白底|适合插入文档。无独立 CAD 图层或模型坐标。目标机器缺少中文字体时会出现替代字形。|
|SVG|按对象类别分组，保留文字与可编辑线面|画布坐标，独立配色，不引用外部图片、字体文件或脚本。|
|PNG|白底合成图，长边 1440、2560 或 4096 px|按插图比例输出，不带地理配准信息。|

DXF 和 SVG 按 `SUBCATCHMENTS`、`CONDUITS`、`JUNCTIONS`、`OUTFALLS`、`RAINGAGES` 等模型对象类别分层。自定义文字在 `LABELS`。附加编号按类别写入 `ID_SUBCATCHMENTS`、`ID_NODES`、`ID_LINKS`、`ID_GAGES`。自动编号默认关闭。不要将编号层、井点符号或标注当成汇水区边界。实心圆使用带宽圆弧，部分读图器无法正确填充，可改用空心圆或实心方形。自动避让只调整附加标注，密集或大图请复查重叠。超过 5,000 个图形对象或 50,000 个几何点时跳过自动避让。

## 核对依据

- [EPA SWMM 5.1 用户手册 §7.13，第 122–123 页](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf#page=122) 说明全范围导出、三种文件、DXF 节点符号、实心圆兼容性以及标注规则。5.1.010 的静态窗体记录见 [swmm51-controls.csv](swmm51-controls.csv) 中的 `TMAPEXPORTFORM`。
- MAP 字段组织另参照 EPA 公开的 [SWMM-GUI v5.2.4 地图导出调用](https://github.com/USEPA/SWMM-GUI/blob/v5.2.4/Epaswmm5/Dmapexp.pas#L128-L142) 和 [同版 ExportMap 区段说明](https://github.com/USEPA/SWMM-GUI/blob/v5.2.4/Epaswmm5/Uexport.pas#L2103-L2299)。这里只用新版公开格式核对共同字段。当前实现自行生成文件，未验证 5.1.010 GUI 逐字节相同或完整导入往返。旧版对中文、字体、储水节点多边形及背景路径的行为不作保证。
- 核查没有打开原版 GUI、AutoCAD 或 Office。DXF 检验覆盖记录结构和本程序的场地读取器，不能代表所有 CAD 阅读器。EMF 实测通过 Windows 的 `SetEnhMetaFileBits`、`PlayEnhMetaFile` 在内存位图回放。未实测实体打印机和其他机器上的字体替换。

## 可重复检查

在项目根目录使用已具备项目依赖的 Windows Python 3.11 运行。

```powershell
python -B -X utf8 tests7/exportmap7_test.py
python -B -X utf8 tests7/exportmap7_view.py --preview
```

第一项在 `tests7/exportmap-check-*.local` 新建样本和 `audit.json`，涵盖 9 份内置 INP 和一个在溪畔社区上单独增加折点与中文标注的测试副本。核验三种检查井符号、英尺和度、编号层、中文文本、错误坐标、拒绝重复文件名、取消保存、PNG 尺寸和 Windows 矢量回放。此次 1440 × 1031 像素回放与 PNG 的非白区域边界相差最多 1 像素。

第二项在应用自带 WebView2 组件中进行双语交互测试。用独立文件选择桩将五种格式写至 `tests7/exportmap-view-*.local`，另验有遗漏时的确认、格式切换及重新打开。不会弹出用户文件选择器。
