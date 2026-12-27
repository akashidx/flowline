# Flowline 场地建模 · Blender / SketchUp

## 用示例跑通一次

1. 在 Flowline 打开场地页。默认示例取自本目录的 `sample.json`，无需安装 Blender。装有 Blender 时也可以直接导入 `sample.blend`。
2. 核对四个分区，总投影面积约 4,608 m²。保留 50 mm/h 雨强和每区原有的不透水率。点击「生成 SWMM 项目」，在地图页点击「运行模拟」。
3. 返回场地页，把三维图右上角的指标换成「峰值径流」，在「导出场地结果」中导出峰值 CSV。该文件按**当前项目**导出，预览其他场地不会替换项目。表头为 `id,name,value`，分别为 SWMM 标识、原始对象名、各报告时刻中最大的径流流量。
4. 在 Blender 的偏好设置中打开插件页，从磁盘安装并启用单文件 `swmm_bridge.py`。也可在 Blender 文本编辑器打开它并运行脚本，仅在当前会话中使用。打开示例场景，在三维视图按 N 展开「SWMM」，选择「从峰值 CSV 着色」，载入导出的 CSV。可直接使用随附的 `sample-peaks-Lps.csv` 验证。
5. 匹配依据是对象名称。插件将当前窗口的三维视图切换到实体模式，按对象颜色显示，蓝色最低、青色居中、橙色最高。数值相同时全部为青色。选中对象可读 `swmm_result` 和 `swmm_id`。材质和网格不变，插件不会自动保存场景。对象颜色和自定义属性可撤销，视图设置可在着色菜单恢复。

### 已验证的示例

以 Blender 5.3.1 后台打开 `sample.blend`，读取四个网格和 42 个求值后的三角面。单位倍率 0.5，包含对象缩放、平移和简单细分修改器。SWMM 5.1.010 按 1 分钟报告步长输出 360 个时间点，径流深为 34.079 mm，径流水量平衡误差为 −0.015%。已将四区峰值导回 Blender 并读回对象属性。

| 分区 | 对象 | 投影面积 m² | 不透水率 % | 峰值 L/s |
| --- | --- | ---: | ---: | ---: |
| S1 | Courtyard | 1,716 | 42 | 21.39 |
| S2 | Green | 1,352 | 12 | 15.41 |
| S3 | Roof | 676 | 96 | 9.33 |
| S4 | Walk | 864 | 85 | 11.72 |

`sample.obj` 具有相同的地表轮廓，文件中没有分区不透水率。若要对照上述数值，须在参数表中按对象填写不透水率。示例场地和降雨均为合成数据。

## 接入自己的场地

- **直接读 .blend**。选择已保存的场景。应用调用本机 Blender 后台加载副本，禁用文件自动脚本，执行随附的导出脚本。优先使用当前视图层标记为 `swmm_zone` 的可见网格，否则使用已选可见网格，无选择时使用全部可见网格。找不到程序时，点「选择 Blender」定位可信的 `blender.exe`。请只使用可信来源的场景和程序。
- **读取 SketchUp .skp**。使用本地 SketchUp API，点顶部「SketchUp」选择 `SketchUp.exe` 或其目录中的 `SketchUpAPI.dll`。仅选择可信的本地安装。场地按组和组件整理，内部英寸换算为米。建议先在建模软件中准备仅含受雨面的副本，检查隐藏图层、组件位置、重叠和朝向。随附 `sample.skp` 的投影面积约 4,608 m²，有 4 个分区。未指定的不透水率沿用界面默认值。
- **从 Blender 导出场地 JSON**。按排水分区拆分网格，每个对象代表一个汇水区。选中地表，在 SWMM 面板点「编辑选中对象」，可标记来源，设置不透水率或沿用项目默认值。点击「导出场地 JSON」。带来源标记的场景默认导出可见且启用的全部来源，若需缩小范围，勾选「只导出选中来源」。导出器读取修改器求值后的三角面、世界变换和场景单位倍率。无单位时按每单位 1 m 处理。几何节点实例请先实现为网格。
- **导入 OBJ**。使用 Z 轴向上、XY 水平面、米制坐标。按 `o` 名称分区，无对象名时可用 `g` 组。复杂面先三角化。OBJ 不保存单位，毫米坐标应在导入前把倍率设为 0.001。倍率同时作用于 X、Y、Z，已转换为米的场地 JSON 和 .blend 通常取 1。
- **核验预览**。拖动旋转，滚轮缩放，Shift 加拖动平移。橙色圆点表示建议排水口，侧面仅用于展示高差。点击任一区或表格行读取低点坐标。三维图按三角面平均高程着色，超过 7,000 个面时简化显示，计算仍采用全部有效面。表格里可逐个修正坡度和宽度，清空后恢复几何估算值。分区不透水率可为 0 到 100%，清空该栏即可沿用全局默认值。更改参数后需要重新生成和运行。

## 按坡向划分连续地形

默认按对象建模。地形只有一个连续网格时，展开「按坡向划分」，选择最小分区面积、单个对象的分区数上限以及是否填洼。点击「划分预览」按当前参数重读源场景。建议先用「地形示例」体验，查看三色分区、排水点和带箭头的代表流路。修改分区参数后点「重新划分」，选择「按对象」可切回原模式。预览不会直接改变已打开的 SWMM 工程。

| 试验 | 结果 |
| --- | --- |
| 打开 `watershed.blend` 或 `watershed.json` | 单网格 Valley，589 个顶点，1,080 个三角面，总投影 13,500 m² |
| 最小面积 50 m²，分区上限 12，启用填洼 | 3 个 4,500 m² 的分区，填平 7 个顶点，最大填深 1.444 m |
| 关闭填洼 | 4 个分区，面积依次为 4,500、1,925、2,575 和 4,500 m²，其中一个出口位于内洼 |
| 启用填洼并将分区上限调成 2 | 两个分区，9,000 和 4,500 m²，总面积保持不变 |

用默认填洼方案、60% 不透水率和 50 mm/h 的合成降雨新建工程，经 SWMM 5.1.010 验证得到径流深 37.777 mm、径流平衡误差 −0.020%。三个分区同步相加后的报告时刻峰值为 175.529 L/s。

### 如何理解划分结果

- **适用表面**。每个对象应是一层连续且共享顶点的三角网。不同对象互不汇流。孔洞、未焊接的接缝和裁切边界可能被识别为出口。逐层叠加的道路、建筑外壳或多高程重叠面不适用。先整理地形，再校核建议出口。
- **坡向和洼地**。以共享边相连的顶点建图，流向由最大下降坡度确定。同高平坦区就近寻找下降路径。启用填洼时，从外边界按高程优先向内扩展，在计算流向的临时地形上抬升洼地。网格、面积和原始坡度不变。红色圆点表示缺乏自然出路的内洼。填洼不计算蓄水体积，关闭填洼也不会自动建立调蓄池。
- **分区和合并**。整块三角面按其路由面最低顶点归属分区，等高时优先选择剩余流路更短的顶点。沿共享边连通的面组合成区。小区优先按最低相邻鞍部合并，目标区保留原出口。断开的地形不能强制合并，最小面积和分区上限是目标值。代表流路绘出保留出口的一条上游分支，可能不覆盖已合并的支流。粗网格、三角化方向和平坦区的并列选择都会影响结果。
- **接管与回传**。选择「接入当前管网」可沿用已有项目的降雨和模拟时段，核对每区推荐的最近节点，检查坐标单位和重复受雨面积。回传时保留 INP 中 `SWMM_ZONE` 和 `SWMM_SOURCE` 注释。三维预览显示各区峰值。导出给 Blender 的 CSV 对同一对象先按报告时刻逐项求和，再取合计峰值，因此单个原网格只得到一个颜色。

填洼步骤参考 [Barnes 等的 Priority-Flood 方法](https://arxiv.org/abs/1511.04463)。网格分区和合并是本工具的近似实现，使用前请用实测出口、地形断面与现场排水路径复核。

## 计算边界

- 投影面积是有效三角面在 XY 平面投影的绝对面积之和。坡度是面坡降百分数按投影面积加权的均值。几乎水平的分区在 SWMM 中使用最低 0.01% 的初始坡度。宽度初估值为投影面积除以最低顶点到最远顶点的水平直线距离。最低点并列时按 X、Y 坐标顺序取一个。请结合真实流路校核宽度、坡度和出口。
- 输入应只包含外露且互不重叠的受雨表面。法线一致的封闭体尝试取向上表面，垂直面忽略。上下叠置、桥面、阳台、立体绿化及复杂法线可能导致投影重复。多个轮廓或有孔区域的平面图可能以凸包代替，面积仍按三角面求和。无法可靠处理的复杂表面请在 Blender 中拆分。
- 默认每个分区独立通向自由排口。模拟包含 1 小时等强降雨及 5 小时退水，雨量记录间隔 5 分钟，湿时步长 30 秒。初始 Horton 参数依次为 75、6 mm/h，衰减系数 4 h⁻¹，干燥时间 7 天，最大下渗量 0 表示不限。地面曼宁系数取不透水区 0.013、透水区 0.15，洼蓄深度分别取 1.5 和 4 mm，无洼蓄不透水比例 25%。这些参数须按场地校准。
- 此入口用于分区降雨径流估算。坡向划分不能推断地下管网或逐像元求解二维淹没。要研究管网水位和溢流，请连接实际的井、管道和排口，并替换合成降雨。回传 CSV 取报告时刻峰值，原始报告可能按更短的内部计算步长统计峰值。各区峰值发生时刻可以不同，不能直接相加作为系统峰值。
- 生成的 INP 在各汇水区行尾写入 `;SWMM_ZONE=` 注释保存原始对象名。外部编辑时保留注释。改名、删除注释、加载其他场地的结果或对 CSV 做自动格式化会影响匹配。颜色表示区间相对大小，未标定积水深度。

模型参数释义见 [EPA SWMM 5.1 用户手册](https://www.epa.gov/sites/default/files/2019-02/documents/epaswmm5_1_manual_master_8-2-15.pdf) 的汇水区与下渗参数说明。

---

## English · Run the example

1. Open the site tab in Flowline. The example uses `sample.json` and works without Blender. You can also open `sample.blend` directly with a local Blender installation.
2. Verify four zones totalling approximately 4,608 m². Keep 50 mm/h and the original zone percentages. Choose **Create SWMM project**, then **Run model**.
3. Return to the site tab, choose **Peak runoff**, then **Export peak CSV**. Export uses the active project's tagged catchments, even when previewing another file. The fields `id,name,value` carry the model ID, original mesh name and maximum runoff rate over saved report times.
4. In Blender's Add-ons preferences, install and enable `swmm_bridge.py` from disk. Alternatively, open the file in Blender's Text Editor and run the script for this session. Open the example scene, press N in the 3D View and choose **SWMM → Colour by results**. Pick the exported CSV or the supplied `sample-peaks-Lps.csv`.
5. The add-on matches editable meshes by object name. It sets Solid viewport shading to Object colour, from blue through cyan to amber. Equal values appear cyan. Inspect `swmm_result` and `swmm_id` on each object. Mesh geometry and materials remain intact. Nothing is saved automatically. Undo restores object changes. Restore the viewport mode separately if needed.

The example was tested in Blender 5.3.1 with a 0.5 unit scale, object transforms and subdivision. The 42 evaluated triangles yielded 4,608 m². SWMM 5.1.010 returned 360 one-minute records, 34.079 mm of runoff and −0.015% runoff continuity error. Peak rates in the table above are in L/s. The OBJ example has no custom percentages. Enter 42, 12, 96 and 85% for S1–S4 to reproduce the same scenario.

## English · Prepare your own surfaces

- **.blend** uses the saved scene in a separate Blender process with automatic script execution disabled. Only visible meshes in the current view layer are considered. Tagged meshes take priority, then the saved selection, then all visible meshes. Choose a trusted Blender executable with **Locate Blender** if needed. Use trusted inputs.
- **.skp** uses a local SketchUp API. Click **SketchUp** to choose a trusted `SketchUp.exe` or `SketchUpAPI.dll`. Areas use groups and components with internal inches converted to metres. Review hidden tags and overlapping surfaces. The included `sample.skp` contains four zones totalling about 4,608 m².
- **Site JSON** exports selected visible meshes from the SWMM panel. Use **Edit selected zones** to tag objects and assign impervious percentages. Choose **Export selected meshes**. Each mesh becomes one catchment. Evaluated triangles, world transforms and scene units are applied. One unit equals one metre in unitless scenes. Realise geometry node instances first.
- **OBJ** uses Z up, XY horizontal and metre coordinates. Separate zones by `o` names or by `g` groups when no object names exist. Triangulate complex faces first. Set the import multiplier to 0.001 for millimetres, or 1 for metre-based files and normal Blender inputs.
- **Preview** by dragging to rotate, scrolling to zoom, or holding Shift and dragging to pan. Orange dots show candidate outlets. Vertical skirts are for display. Elevation colours use triangle averages. Above 7,000 faces the display is simplified while calculations use all valid faces. Adjust slopes and widths per zone or clear them to restore estimates. Enter impervious percentages from 0 to 100. Clear a percentage to inherit the global value. Regenerate and rerun after edits.

## English · Delineate drainage zones

Choose **Terrain demo** or open a continuous surface and expand **Delineate**. Set minimum area, target maximum zones per mesh and optional depression filling. **Preview** and **Recalculate** re-read the source file. **By object** returns to the original grouping. The preview leaves the active project unchanged.

- The synthetic `watershed.blend` and `watershed.json` contain one 13,500 m² surface with 589 vertices and 1,080 triangles. With 50 m² minimum, 12 zones maximum and filling enabled, 7 vertices are filled up to 1.444 m. Three 4,500 m² catchments result. With filling disabled there are four zones, including an interior depression. Limiting the filled example to two zones gives 9,000 and 4,500 m².
- With 60% imperviousness and 50 mm/h rain, SWMM 5.1.010 returned 37.777 mm runoff, −0.020% continuity error and a synchronous peak of 175.529 L/s for the default filled case.
- Each mesh must be a single continuous layer. Holes and open seams can act as drainage boundaries. The method follows steepest downslope edges between vertices. Flat areas seek nearby downhill exits. Optional boundary-seeded priority flooding raises depressions only for determining flow direction. The input surface, area and measured slopes stay intact. Red dots mark internal sinks. Neither option models storage automatically.
- Each whole triangle follows its lowest routed vertex. Equal elevations favour shorter downstream routes. Connected groups with shared edges form catchments. Small groups merge at low saddles and the receiving outlet is retained. Disconnected regions can exceed the target count. The preview shows one representative upstream branch per retained outlet. Check outlets against surveyed surfaces and known drainage paths.
- **Connect to current network** keeps existing rainfall and dates. Check nearest-node suggestions, coordinate units and duplicate catchments. Preserve the `SWMM_ZONE` and `SWMM_SOURCE` comments. The display shows each zone's peak. The Blender CSV combines zones from the same source mesh at each report time before taking the maximum, yielding one value per original object.

## English · Assumptions and limits

- Area sums horizontal triangle projections. Slope is the projected-area-weighted mean gradient, with an initial model floor of 0.01%. Width starts as area divided by the longest horizontal straight-line distance from the lowest vertex. Ties at low vertices are resolved by X and Y order. Verify actual drainage paths and outlets.
- Provide exposed, non-overlapping rain surfaces. Closed meshes with consistent normals use upward faces where detected. Vertical faces are excluded. Stacked decks or inconsistent normals can double-count precipitation. Holes and disconnected outlines may use a convex hull on the plan map. Triangle areas still drive the calculation.
- Each zone drains independently to a free outfall. Uniform rain lasts one hour, with five subsequent dry hours. The rain interval is five minutes and the wet step 30 seconds. Initial Horton rates are 75 and 6 mm/h, decay 4 per hour, drying time seven days, no infiltration cap. Manning values are 0.013 and 0.15, depression storage 1.5 and 4 mm for impervious and pervious surfaces. A quarter of the impervious area has no depression storage. Calibrate these inputs.
- The model estimates catchment runoff. Terrain delineation does not infer underground networks or solve two-dimensional inundation. Add surveyed drainage structures and local rainfall before studying hydraulic response. The report may contain higher peaks from internal computation steps. Individual peaks can occur at different times.
- Keep the `;SWMM_ZONE=` comments in the INP and preserve mesh names. Select matching results. Returned colours are relative values across zones. They do not measure local water depth.
