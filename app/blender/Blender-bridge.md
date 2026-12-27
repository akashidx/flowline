# Blender 场地与径流 · 2.2

在 Blender 中启用随软件提供的单文件插件 `swmm_bridge.py`，在三维视图按 **N** 打开侧栏，选择 **SWMM**。插件在 Blender 进程内工作。导出场地、读取结果表和查看已有设计时刻都不需要启动 Flowline 主程序。水文计算仍须在 SWMM 工程中完成。

## 在设计包里调整地表

1. 在集合 **01** 中选择原始地表。面板会显示可用来源数量、当前对象的不透水率和原出口。集合 03 的径流展示面与原面可能共享网格，请在 01 中编辑。
2. 选择「仅编辑此对象」，输入 0–100% 的不透水率，或勾选「沿用工程默认不透水率」。需要一次设置多块地表时，先选好它们，再用「编辑选中对象」。若混入植被或图示，整批操作会停止。
3. 点「导出场地 JSON」。已有分区标记时，默认导出当前视图层中全部可见且启用的分析面。无论误选植被、标注、展示面或刚取消选择，都不会更换这一范围。如果确实只需部分地表，在文件对话框勾选「仅导出选中来源」。
4. 将 JSON 按比例 **1** 导入场地页。核对面积、坡度、不透水率、管网接入和出口后重新计算。更改高程、单位、父对象变换、缩放或修改器时，导出按当前帧求值后的世界坐标换算为米。镜像缩放会调整三角形绕序。

**标记和改名**　对象显示名称可以修改。设计模型仍使用完整 SOURCE_NAME 匹配原场地，包含中文长名称和 SketchUp 回传后缀。复制对象会复制这些属性。若只是出图或备份，请隐藏副本或取消其分析面标记。重复来源、重复设计编号、水平投影三角网相同的叠放面都会阻止导出。不同三角划分及部分重叠仍需要人工核对。

**所有标记都不可用**　请展开 01 集合，检查场地对象和集合的可见状态，并确认至少有一个分析面启用。设计包不会自动退回到整场导出。在完全没有标记的普通旧工程中，插件仍可导出选中的可见地表。直接读取此类 .blend 时，后台先看选择，完全未选择才使用可见网格。

## 往返 SketchUp

如果要给**未改动几何**的原 SKP 生成结果副本，可以在导出对话框中指定最初的米制场地 JSON。插件用原始 JSON 逐个核对来源、顶点和面索引。若原坐标写入 Blender 的单精度网格后与当前世界坐标相符，插件会在新 JSON 恢复原始数值精度，并保留原有 SketchUp 来源信息。请选择新文件名。

如果已修改地形，清空「原始 JSON」后导出当前几何并重新计算。请在对应的新版场地模型上生成结果。旧模型仍保留旧高程和拓扑，不要把新方案结果作为旧 SKP 的计算结果。高精度核对不会替换当前编辑的不透水率。原始 JSON 缺失时仍可正常导出当前场地。

## 查看径流结果

- 选择「从峰值 CSV 着色」并打开场地页的 `SWMM-peaks-LPS.csv` 等结果文件。兼容 UTF-8 三列 `id,name,value` 和带 BOM 的文件。若有流量单位后缀，请保留。单位仅作标记，插件不会换算数值。
- 面板显示对象 ID、径流值和可用单位。可选 CSV 列 `units`、`volume_m3`、`runoff_mm`、`peak_time` 分别提供流量单位、径流体积、径流深和峰值时刻。可选 `geometry` 列使用导出 JSON 中该分区的 `blender.geometry`，不符会拒绝回传。普通三列 CSV 只核对来源名，不能证明网格、工程参数和计算版本仍一致。
- 设计包中第 1 帧代表每个对象自己的报告峰值。第 2 帧起是同步采样时刻。改动当前帧后，点「按当前帧着色」查看该时刻原有设计数据。点「显示峰值」恢复设计峰值。插件保留设计时快照，导入新峰值 CSV 不会生成新的同步时序。
- 颜色从蓝色经青色过渡到橙色，按本次匹配对象的相对流量由低到高显示。切换到实体视图后若颜色被挡住，请隐藏集合 **03**。着色改变对象视口颜色和结果属性，保留模型网格与材质。插件不会保存 .blend，不会同步重绘原有材质动画、标注或设计图。

## 从对照图定位改动对象

在 Blender 中打开 A 或 B 对应的 Landscape.blend 原件或字节完全一致的副本，进入对象模式。在「SWMM → 径流结果」中点「定位改动分区」，选取对照包里的 Comparison.json。正确读取随附样例时集合 01 中会同时选中 S6、S1、S2。按小键盘句点聚焦。若颜色盖住选中轮廓，可暂时关闭集合 03。

该操作会更换选择集，保留网格、参数与材质。它先核对当前文件的摘要、来源名、模型编号、不透水率和实际三角面位置。需要新版生成的两套设计，不支持旧版缺少网格定位记录的 BLEND。若打开后已挪动分区，请另存工作稿，再打开原件定位。

## English quick guide

Open **3D View → Sidebar → SWMM**. Edit source meshes in collection **01**. Use **Edit this object only** for a single imperviousness value or **Edit selected** for a batch. Exporting a tagged scene includes all visible enabled sources by default. Use **Only selected sources** for a subset. The exporter ignores display copies and design symbols. Hide or untag duplicates.

Export current world-space geometry in metres and import it at scale 1. For an unchanged SketchUp site, optionally select its original SWMM-Site/1 JSON to verify the mesh and restore source coordinate precision. Clear this reference after edits. Recalculate with the current geometry and parameters before returning results.

**Colour by peak CSV** accepts the existing UTF-8 id,name,value format. Name-only results cannot verify the model revision. Design frame 1 shows independent peaks. Frames 2 onward show synchronous samples when available. Choose **Show frame** after changing the frame. These are design snapshots. Hide collection 03 if it covers the source colours. The add-on leaves shaders and geometry unchanged and does not save the .blend.


## 把 A3 图上的时刻带回场地

在对应的 Landscape.blend 中打开三维视图右侧栏的 SWMM 面板。把 Comparison.json 指向「导出此刻对照」生成的清单，选择「定位 A3 同帧书签」。示例 Studio/Focus 的书签为 S6，第 13 个报告时刻 09:05。对应 Blender 帧 14，第一帧专门展示各区独立峰值。系统峰值 A、B 和各区峰值可以分别定位。输入报告步从 1 起算。

启用着色后，书签按导出时的 A、B 或 B − A 图层显示，普通跳转则使用同一时刻的 B − A。结束对照请用「结束对照并恢复颜色」。保持源模型和材质不变。抽稀动画没有保留的报告时刻不能精确定位，请在 Compare.html 读值。手动改变场地后应重新计算、导出两版，不能将旧结果套到新几何。

## Return to a sheet time in Blender

Use the matching Landscape.blend. Point the panel to Studio/Focus/Comparison.json and choose **Go to A3 bookmark**. S6 at report 13 is 09:05, Blender frame 14. Frame 1 displays independent local peaks. Bookmarks retain the selected A, B or B − A map. Ordinary jumps compare B − A. Use **End comparison and restore colours** afterwards. Missing frames in a decimated animation are rejected. Read them in Compare.html. Recalculate after editing the model.
