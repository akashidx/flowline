<div align="center">

<img src="docs/img/flowline.png" width="88" alt="Flowline">

# Flowline 7.0

**景观雨洪分析与自动出图 · Stormwater design for landscape architects**

[中文官网](https://akashidx.github.io/flowline/) · [English website](https://akashidx.github.io/flowline/en.html) · [English quick start](#english) · [Windows 下载](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Windows.zip) · [7.0 中文图解](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Guide-zh.pdf)

Windows 10 / 11 x64　·　中文 / English　·　EPA SWMM 5.1.010　·　MIT OR Apache-2.0

</div>

雨水花园应该放在哪个汇水区？缩小占地，换一场雨，排口峰值还会降低吗？用 Flowline 导入场地，锁定改造前的基准，对比不同布局的径流和峰值，再把选定方案导出为图纸和可复算的模型。

[![溪畔社区的雨水花园轴测、设施剖面和场地分析](docs/img/site.jpg)](https://akashidx.github.io/flowline/)

## 7.0 新增了什么

7.0 保留了 6.3 的场地建模、自动设计与分析出图，新增了专业工作台。现在可以在同一个工程里检查地下水等参数、追踪节点溢流、对照实测资料，再回到场地调整布局。无需另装原版 SWMM 图形程序。

| 你想做的事 | 在 7.0 里试一试 |
| --- | --- |
| 找到熟悉的 SWMM 命令 | 按 **F8** 浏览原版菜单，或用 **F7 → 原版功能索引** 搜索中文名、英文名和 INP 区段。输入 `Aquifer` 即可找到含水层编辑器。 |
| 检查输入能否用于计算 | 在「输入数据预览」看降雨时序、曲线和天然河道断面。通过表单编辑含水层、地下水公式、积雪和海绵设施构造。 |
| 追踪哪个节点先溢流 | 在图表中对照过程线和纵剖面。按对象或变量制表，用事件统计筛选时段，并与实测资料对照。 |
| 留下可复核的结果 | 保存同名 OUT、RPT 和 `.flrun` 索引。需要续算时使用热启动文件。页面设置支持预览、保留设置和另存 PDF。 |
| 学会读模型 | 打开专业工作台的 30 步实践课，在编辑窗口按 **F1** 查字段和操作，再通过「错误与警告」按编号检索。 |

## 安装并跑通第一个模型

1. 下载 [**Flowline-7.0-Windows.zip**](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Windows.zip)（约 852 MiB）。内含应用、求解器、离线资料、示例和手册。GitHub 的 **Code → Download ZIP** 提供源码。
2. 安装器未签名。确认下载来源，核对 [SHA-256 清单](https://github.com/akashidx/flowline/releases/download/v7.0.0/SHA256.txt)，完整解压。双击 `Flowline-7.0-Setup.exe`，查看安装目录和组件条款，选择「立即安装」。7.0 使用独立目录，可与 6.3 并存。
3. 打开内置的「溪畔社区」示例，点击「运行模拟」。按 **F7 → 运行状态**，示例应有 **47 个报告时刻**。核对警告和连续性误差，返回地图拖动时间轴，选择汇水区查看径流。
4. 在「方案对比」中锁定基准。修改同一工程副本中的设施布设，保持降雨和模拟时段一致，再次计算。到「分析出图」预览对照图并导出分层 PSD。

[7.0 操作图解 · 94 页、91 幅截图](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Guide-zh.pdf) · [基础课程与设计工作流 · 沿用 6.3 的 500 页手册](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Guide-zh.pdf) · [查看全部发行附件](https://github.com/akashidx/flowline/releases/tag/v7.0.0)

**运行环境**　Windows 10 或 11 x64、WOW64、.NET Framework 4.6.2+、Edge WebView2 Runtime 105+、Visual C++ 2010 SP1 **x86**（10.0.40219.325 或更新的 10.0 版）和微软雅黑常规、粗体。安装后约占 1.3 GB，另留解压及工程空间。缺少运行库时可能需要联网。桌面界面使用 WebView2，本地计算无需打开网页。

## 相比原版 SWMM，景观设计师能多做什么

计算沿用 EPA SWMM 5.1.010。Flowline 将建模前的场地整理、计算中的方案对照，以及计算后的设计表达接在一起。

| 工作阶段 | 用同一个场地完成的操作 |
| --- | --- |
| 从三维模型开始 | 从 [SketchUp、Blender 或 OBJ](app/blender/README.md) 读取受雨面，按对象或坡向划分汇水区，检查单位、建议出口和接入管网的位置。 |
| 准备降雨 | 选择自有雨量序列，或在 2025 年格点资料中查询 NASA POWER 逐小时、NOAA CPC 和 CHM_PRE 逐日降水。 |
| 比较改造布局 | 锁定不可改造区域，试算候选布局，结合占地、径流量和峰值进行取舍。 |
| 交接设计成果 | 导出 INP、PDF 和分层 PSD。可把峰值按对象回传 Blender，或在 Photoshop 中继续排版。 |

| 一场雨，两种地表 | 一片场地，三场雨 | 一座花园，三种尺度 |
| --- | --- | --- |
| [![地表变化](docs/img/board1.webp)](docs/img/board1.webp) | [![多场比选](docs/img/board2.webp)](docs/img/board2.webp) | [![设施剖面](docs/img/board3.webp)](docs/img/board3.webp) |

三个独立案例沿用 6.3 教学资料。可下载[原幅面图纸 PDF](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Boards.pdf)、[协作练习](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Workshop-zh.pdf)和[模型与复算文件](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Examples.zip)。

**使用边界**　原生 SKP、BLEND 工作流需要自备兼容软件。生成分层 PSD 无需启动 Photoshop。方案推荐限于已试算的布局，图面不提供二维地表淹没求解。单年格点降水不能代替现场观测或独立推导设计重现期。实际项目请复核地形、边界条件和模型率定。

## 如何核对 7.0

- **功能对照**　[原版逐项对照表](reference/review51.csv) 列出 194 项可操作条目和 18 项菜单分组。中英文各两种窗口尺寸合计 776 次入口检查，另有 588 条专项操作记录。多个入口可共用工具，检查次数不等于独立功能数。
- **计算结果**　用相同输入比较 8 个算例的二进制结果。另对 11 组模型与时刻各核对两次，输出文件和热启动文件与原版记录逐字节相同。结论限于所列算例。
- **安装与卸载**　已在同一台具备运行依赖的 Windows 电脑上完成两轮安装、启动示例和卸载，核对快捷方式、注册信息和新增 INP 的保留情况。不同硬件、驱动和外部软件版本尚未穷举。

[74 页验收记录](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Verification.pdf) · [详细验证资料](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Evidence.zip) · [993 条控件和标签记录](reference/controls71.csv)

## 开发与复算

[7.0 源码标签](https://github.com/akashidx/flowline/tree/v7.0.0) · [构建与验证指南](BUILDING7.md) · [Windows 安装器工程](setup70/README.md)

```powershell
git clone --branch v7.0.0 https://github.com/akashidx/flowline.git
Set-Location flowline
py -3.11 -B -X utf8 tools/source_check.py
```

这一步仅检查源码、界面引用和固定算例。运行源码版还需按[构建指南](BUILDING7.md)恢复求解器、数据和依赖。完整发行套件另含图集、练习及 7.0 图解等资源。

## English

Flowline 7.0 is a bilingual Windows desktop app for landscape architects. Start with site geometry, compare runoff and outlet peaks across retrofit layouts, and deliver a SWMM project, print-ready PDF or layered PSD. EPA SWMM 5.1.010 runs locally. The desktop package includes the solver, offline data, examples and illustrated Chinese manuals.

**New in 7.0**　Press **F7** for the professional workspace or **F8** for the SWMM menus. Search the bilingual index, preview rainfall and cross sections, edit groundwater and low-impact development parameters, compare time series with measurements, review events, and save results or hot-start files. Use **F1** in editors for help.

1. [Download Windows x64](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Windows.zip), check the [SHA-256 manifest](https://github.com/akashidx/flowline/releases/download/v7.0.0/SHA256.txt), extract the archive and run `Flowline-7.0-Setup.exe`. The installer is unsigned. Review the component terms before installing. Switch to **English** in the top bar.
2. In the **Brookside** example, click **Run model**. Open **F7 → Run status** and check for **47 report periods**. Review the warnings and continuity errors, then select a catchment and move the map timeline.
3. Use **Compare** to lock a baseline. Keep the same storm, edit a design copy, run it again and compare the results before exporting.

**Requirements**　Windows 10/11 x64 with WOW64, .NET Framework 4.6.2+, WebView2 Runtime 105+, Visual C++ 2010 SP1 x86 and Microsoft YaHei. Native SketchUp and Blender workflows require compatible local software. Photoshop is optional for editing PSD files.

**Scope**　The [comparison](reference/review51.csv) covers 194 actionable entries. Eight reference cases matched the solver output. Further checks matched output and hot-start files across 11 model and time combinations. These results apply to the tested cases. Verify local rainfall, routing and calibration before using a design. Candidate layouts are compared within the tested set. Map colours do not represent a two-dimensional inundation simulation.

[Release files](https://github.com/akashidx/flowline/releases/tag/v7.0.0) · [Build and test](BUILDING7.md) · [Verification records](https://github.com/akashidx/flowline/releases/download/v7.0.0/Flowline-7.0-Evidence.zip)

## 贡献和许可 · Contributing and licensing

[报告问题 / Issues](https://github.com/akashidx/flowline/issues) · [贡献指南](CONTRIBUTING.md) · [许可范围](LICENSING.md) · [第三方声明](THIRD_PARTY.md)

Copyright © 2026 Flowline contributors. 原创程序、网站代码和仓库内原创说明文字可任选 [MIT](LICENSE-MIT) 或 [Apache-2.0](LICENSE-APACHE) 许可。第三方求解器、软件组件、数据、模型及图文资料保留各自条款。

Original code and original documentation text in this repository are dual-licensed under MIT OR Apache-2.0. Third-party software, datasets and media retain their respective terms. Flowline is independently developed and has no EPA endorsement.
