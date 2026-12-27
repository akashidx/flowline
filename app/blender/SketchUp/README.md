# SketchUp 2022 场地导出与径流峰值回传

建议先打开建模文件的副本并保存，再导出场地。两座同名楼或者同一组件插入多次时，脚本会根据各自的实例路径和几何分别核对。旧版仅带名称的峰值表仍可预览。

## 从 SketchUp 到 Flowline

1. 在 SketchUp 中退出组或组件编辑。只保留参与计算的外露地表，隐藏室内楼板、地下层和重复覆盖的地面。可分别命名道路、屋顶和绿地。若只计算部分区域，请先选好顶层组或组件。
2. 在新会话中打开 Ruby 控制台，通常位于「扩展程序 → 开发人员」。运行下面一行，将示例路径替换成随软件提供的 `flowline_skp.rb` 的完整路径。路径使用正斜杠。每次会话加载一次即可，无需安装扩展或调整安全设置。

   ```ruby
   load 'G:/Flowline/blender/SketchUp/flowline_skp.rb'
   ```

3. 在「扩展程序 → Flowline • SWMM」中选择「导出可见场地 JSON」或「导出选中组或组件」。指定新文件名。导出只读，不覆盖已有文件。选中导出会递归包含所选顶层实例中的可见面，忽略单独选中的散面。
4. 在 Flowline 场地页导入这个 JSON，比例设为 **1**。核对单位、面积、坡度、宽度、不透水率、土壤及排水出口。可以保留每对象一个分区，也可以自动划分。将场地生成工程后，按场景设置降雨并运行计算。
5. 从同一工程的场地页导出峰值 CSV，保留文件名末尾的流量单位以及源对象名称中的核对信息。自动划分时，软件对同一来源各子分区在每一报告时刻的流量求和，再取总流量的最大值。

## 在模型中批量修改不透水率

沿用同一位置的 SKP 工作副本。若需要反复从 SketchUp 传参数，请从扩展导出的 JSON 建立第一份工程，保留对象上的来源标记和 INP 中的注释。单纯同名无法识别两份工程。

1. 退出组件编辑状态。选中顶层可见、未锁定的组或组件。在「扩展程序 → Flowline • SWMM」点「批量设置不透水率」。输入 **41.5** 表示 41.5%。参数写入所选实例，不改共享定义、材质或其他实例。检查确认框中的实例编号、继承数量和原值。可以用一次撤销恢复本批操作。
2. 完全透水时填写 **0**。要取消明确指定的数值，留空后确认，或点「清除选中实例不透水率」。未指定且无上级继承时 JSON 记录为空，参数同步保留原工程值。有明确值的子实例优先，操作影响到被锁定的子实例时会停止。
3. 在同一工作副本内完成保存，再导出一份新 JSON。将它以 1 倍导入 Flowline 的「场地模型」。选择「同步已有分区参数」，核对分区与面积，保留坡度同步关闭，应用修改并另存新的 INP。不得重复把同一份场地接入现有管网。
4. 重新运行，回到「场地模型」导出带当前标记的峰值 CSV。回到同一修订的 SketchUp 副本回传。如果改动几何、另存到新路径、改变组件名称或重建实例，请重新核对来源。旧结果可能因版本不符被拒绝。

**练习核对**　可放置两个来自同一定义的组件实例并分别设置 80% 和 24%。初次生成并计算后只改第一个实例到 41.5%。同步预览应只显示这个实例变更。若另一个也发生变化，请取消并检查顶层选择与属性继承。

## 直接读 SKP 的小练习

本机有兼容的 SketchUp 接口时，也可直接读 SKP 中由扩展写入的实例不透水率。此路径采用原生层级名称，遇到重名会附序号。Ruby 导出的 JSON 另有项目与实例标记。一个迭代项目请沿用同一来源方式。需要回传 CSV 到原 SketchUp 实例时，优先使用前面的 JSON 工作流。

1. 打开「项目 → 设计插件和示例」，找到 **SketchUp/Practice** 文件夹。用 Flowline 打开其中的 before.inp 并运行。这个教学场地只有 18 m²，其中两块屋面来自同一组件定义，第三块是花园。
2. 在「场地模型」按 1 倍导入 base.skp，点「同步已有分区参数」。核对没有变化后取消。再导入 saved.skp，重新同步并核对以下三行。保持坡度同步关闭。

| 分区 | 面积 m² | 原不透水率 → 修改后 | 报告时刻径流峰值 L/s |
|---|---:|---|---|
| S1 雨水花园 | 2 | 35% → 41.5% | 0.021106 → 0.021388 |
| S2 屋面 / 地表 A | 8 | 80% → 41.5% | 0.092137 → 0.085365 |
| S3 屋面 / 地表 A (2) | 8 | 24% → 24% | 0.082215 → 0.082215 |

3. 应用两行并另存新文件，运行。after.inp 是参考答案。S3 未被修改，表示同一组件的其他实例保留了原有参数。
4. 回到 before.inp，再分别试 cleared.skp 和 zero.skp。前者撤掉两处明确赋值，预览没有改动。后者把两处都设为 0%，预览应有两处修改。这些文件用于辨认参数行为，不代表真实构造。

![读取实例属性并核对修改范围](docs/hub_practice.png)

## 在 SketchUp 中核对

在原模型副本中选「扩展程序 → Flowline • SWMM → 回传 SWMM 峰值」。打开刚才的 CSV。核对项目标题、项目摘要、单位、来源、峰值和跳过原因。右上角可切换中文和英文。取消勾选不需要的项。按钮数字显示本次操作可处理的行数。

| 操作 | 适用对象 | 作用 |
| --- | --- | --- |
| 临时预览 | 已核实的可见路径、锁定对象、散面、可唯一匹配的旧格式行 | 按世界坐标绘制三角面和峰值标签。按 Esc 或单击结束。模型不变。 |
| 仅写属性 | 已核实且未锁定的组或组件，包括嵌套路径 | 按来源分别存放在各自最外层实例上。保留模型材质。 |
| 实例着色与属性 | 已核实、未锁定且没有子组、子组件或图像的顶层实例 | 新建颜色材质并赋给所选实例。原有面材质可能遮盖实例色，可先用预览查看。 |

写入需要二次确认。每次写入合并为一次可撤销操作。发生写入异常会请求 SketchUp 回滚。写入完成后可用 Ctrl+Z 撤销。脚本不会自动保存模型。脚本不更改共享定义、子实例、面材质或既有材质对象。重复写入会更新对应路径的属性，重新着色可能新增材质。

色阶按本次全部可预览记录的最小峰值至最大峰值分为 13 级，从蓝色经青色过渡到橙色。相同峰值显示青色。色阶表达相对径流峰值，不表示积水深度、雨量或风险等级。计算报告时刻之间可能存在更高的瞬时峰值。

## 从改造对照表选中源对象

1. 打开参与对照的原始 SKP 副本。保留出图时的文件内容，退出组编辑模式。在「扩展程序 → Flowline • SWMM」选择「选择不透水率变化的组和组件…」。
2. 选择对照包里的 Changes.csv。请将它与同一次导出的 Comparison.json 保存在一起。从原生 SKP 读取的场地还需选择对应 Design/Link.json。保持 Surfaces.json 与清单在原目录。
3. 核对列表并确认。溪畔示例应选中 S1、S2、S6。此步骤只更改选择集。需要调整参数时再使用「编辑」相关命令。若有标签隐藏、对象锁定、嵌套组件、同名来源或几何变化，请先核对原始模型。此功能只处理可见、未锁定、无下级实例的顶层组和组件，不能按相似名称或面积强行配对。

此命令已使用 SketchUp 随附的 Ruby 2.7.2 模拟宿主验证，尚未在原生视口验收。

## 核对范围与限制

- 项目键来自保存路径的摘要，文件不含完整的本机保存路径。另核对 [模型版本 GUID](https://ruby.sketchup.com/Sketchup/Model.html#guid-instance_method)。另存、移动文件、保存修改或换用其他项目后，应重新导出并计算。未保存的模型限定在本次会话的同一对象中使用。
- 组件出现位置按一串 [持久实体编号](https://ruby.sketchup.com/Sketchup/Entity.html#persistent_id-instance_method) 区分。脚本还核对来源名称、世界坐标三角面、面编号、面材质和不透水率。找不到原路径、几何改变、隐藏、冲突或校验失败的记录会跳过。写入前再次检查活动模型、所选行及其状态。若修改了模型、CSV 或项目参数，请关闭窗口并重新计算、核对。
- 通过 [组定义](https://ruby.sketchup.com/Sketchup/Group.html#definition-instance_method) 只读访问共享几何。按 [绘图元素路径的可见性](https://ruby.sketchup.com/Sketchup/Model.html#drawing_element_visible%3F-instance_method)、隐藏状态、标签及其文件夹过滤。可见性不等于当前视角下的无遮挡面，剖切或遮挡不会自动扣除重叠投影。脚本也不会根据材质名称猜测渗透参数。
- 同一路径直接拥有的面组成一个来源。未分组面合为 Surface。子组和组件各自另算。无水平投影的对象跳过。导出上限为 48 层、10 万个可见实例、50 万个三角面。模型过大时可先隐藏无关内容。
- 只有 `id,name,value` 三列的 UTF-8 峰值 CSV 即可使用。支持 BOM、带引号的名称和非负有限数值。由 `-peaks-LPS.csv` 等后缀识别单位。缺少单位时，写入前需指定单位。选择单位只添加标记，不进行换算。直接导入 .skp 或旧版生成的 CSV 可能仅含名称，例如随附的 `sample-peaks-Lps.csv`。此时只允许唯一名称临时预览，持久写入需从本脚本导出的 JSON 开始。
- 校验用于发现误配。它不会证明 CSV 数值真实，也不校验流量单位是否被手动改动、计算时降雨是否正确或其他独立对象是否发生变化。须使用自己生成的原始结果文件。

## 数据接口

场地沿用 `SWMM-Site/1`，来源为 `sketchup-ruby`。坐标以米表示，世界坐标 Z 轴向上。SketchUp 内部长度从英寸乘 0.0254 转为米，已逐层应用变换。镜像实例会翻转三角形顶点顺序。矩阵采用 SketchUp 列主序和英寸平移量，供核查时使用，读取顶点时无需再次应用矩阵。

| 字段 | 含义 |
| --- | --- |
| `project` | 项目摘要 id、版本摘要 revision、标题 title、保存状态 saved、可复用范围 scope。 |
| `sketchup` | Flowline-SU/3、导出范围、源单位、矩阵约定、显示单位编号、精度、面与实例统计。 |
| `zones[].name` | 可读名称和 ` ~SU3.项目.版本.路径.几何`。长名称只在此处缩短。此字段用于工程映射，勿修改或截断。 |
| `zones[].vertices / faces / imperv` | 世界坐标、零起始三角形索引、可选不透水率。读取当前实例或最近祖先的 `Flowline_SWMM` 字典 `imperv` 数值，范围为 0–100。缺省为空，由场地页填写。 |
| `zones[].sketchup` | 完整名称 label、持久编号路径 pidPath、来源摘要 sourceId、几何摘要 geometry、逐层 instancePath、累计 worldMatrix、镜像状态、材料清单、面索引段和上下投影面积。 |
| `faceRuns[]` | first 为首个三角形下标，count 为数量。front、back 和 inherited 分别引用材料清单中的正面、背面和最近祖先材质，空值表示未赋材质。 |

保存完整 JSON 用于追溯材料与变换。现有 `terrain.read_site` 直接读取通用字段，INP 中的 `SWMM_ZONE` 和 `SWMM_SOURCE` 注释保存名称映射。回传 CSV 的 name 使用分区前的完整来源名称。多分区结果 id 形如 `S3+S4`。编辑工程时保留这两个注释。

结果写入最外层实例的 `Flowline_SWMM` 属性字典。键 `result.<sourceId>` 对应 JSON 字符串，包含 id、完整名称、峰值 value、单位 units、指标 metric、颜色 rgb、核对信息 binding 及 pidPath。顶层实例的直属面同时兼容旧版平面属性 id、name、value、units、metric 和 rgb。选中单个顶层实例后，可用以下只读命令查看。

```ruby
obj = Sketchup.active_model.selection.first
p obj && obj.attribute_dictionary('Flowline_SWMM', false)&.to_h
```

## 验证范围

使用 SketchUp 2022 随附的 Ruby 2.7.2 与模拟 SketchUp 对象测试，另以 Edge 验证回传对话框的中英文、选择和操作回调。合成场地含 10 个来源、22 个三角面、42 平方米水平投影。SWMM 5.1.010 分别按 10 个对象和 11 个自动分区运行，每次 360 个报告时刻，均回传 10 个峰值。测试包括同名共享实例、旋转、非均匀缩放、镜像、几何变动、版本变动、旧表只读和写入中途异常回滚。未在 SketchUp 图形界面加载脚本，真实视口、材质显示和撤销行为尚需在模型副本上核验。

---

## English quick start

1. Save a model copy and exit group editing. Hide overlapping surfaces and any unrelated objects. Load `flowline_skp.rb` once per fresh session through the SketchUp Ruby Console, using the actual full path as shown above.
2. Under **Extensions → Flowline • SWMM**, export the visible site or just selected top-level instances to a new JSON file. Import that file at scale **1** in Flowline. Check hydrology, dimensions and outlets. Run the model and export the original peak CSV.
3. On the same saved revision choose **Return SWMM peaks**. Review the project, source paths, skipped rows, units and selected counts. Use **Preview** first. Press Esc to end preview.
4. **Attributes only** saves verified results on their outermost instances. Each nested occurrence gets its own record. **Colour & attributes** applies only to verified, unlocked top-level leaf instances. Existing face finishes may conceal the colours. Writes require confirmation, can be undone with Ctrl+Z and do not save the model.
5. Legacy name-only files allow preview for unique matches. Re-export the site and recalculate after moving or editing a project. Units are labels only. The checks help detect mismatches and cannot authenticate the CSV values. Testing used the bundled Ruby runtime, mocked SketchUp objects, Edge and SWMM 5.1.010. Native SketchUp viewport behaviour has not been verified.


## 同一时刻的版间对照

保持原场地已保存且与基准版吻合。取消选择以查看所有支持的分区，或先选中场地组。用「按报告时刻核对分区与系统径流…」选择 Studio/Focus/Changes.csv。保留同文件夹内的 Comparison.json 和 Hydrographs.csv。对话框预选 A3 同帧书签 S6、第 13 步。当前选择不含 S6 时会提示未套用。可改为系统峰、局部峰或手输报告编号。确认前核对系统、分区两组 A、B 及 B−A。该入口只操作视图和选择，不回写材质、参数或模型文件。

## Compare an exported report time

With the original matching site open, clear your selection or select site groups. Choose **Compare local and system runoff by report time** and Studio/Focus/Changes.csv. Keep Comparison.json and Hydrographs.csv beside it. The bookmark selects S6 at report 13 unless excluded by your selection. Choose system peaks, local peaks or a saved report number. Check both the system and local A, B and B−A values. Confirm to select and locate the source. This command leaves geometry, materials, parameters and files unchanged.
