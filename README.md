<div align="center">

<img src="docs/img/flowline.png" width="88" alt="Flowline">

# Flowline

**景观雨洪分析与自动出图 · Stormwater design for landscape architects**

[中文主页](https://akashidx.github.io/flowline/) · [English website](https://akashidx.github.io/flowline/en.html) · [下载 Windows 版](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Setup-Windows.zip) · [中文手册](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Guide-zh.pdf) · [构建与验证](BUILDING.md)

Windows 10 / 11 x64　·　中文 / English　·　EPA SWMM 5.1.010　·　MIT OR Apache-2.0

</div>

改造后，雨水会先流到哪一处？缩小雨水花园，换一场雨，原先的方案还有用吗？Flowline 让你在一张场地图上比较这些变化，从汇水分区追到排口，再把结果排成可编辑的图纸。

[![Flowline 中的溪畔社区雨水花园轴测与设施剖面](docs/img/site.jpg)](https://akashidx.github.io/flowline/#screens)

## 安装与第一次出图

1. 下载 **[Flowline-Setup-Windows.zip](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Setup-Windows.zip)**（890 MB）。安装包包含程序、求解器、离线降雨库、案例和 500 页中文手册。GitHub 绿色 Code 菜单里的 Download ZIP 是源码。
2. 这是未签名构建。下载后请核对来源及 [SHA-256 清单](https://github.com/akashidx/flowline/releases/download/v6.3.0/SHA256SUMS.txt)。完整解压，打开 `Flowline-Setup.exe`，检查安装位置和组件条款，再点击“立即安装”。受设备策略限制时请联系管理员。
3. 从[安装与第一次出图](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Quickstart-zh.pdf)开始。进入学习中心的“院子实算”，再打开“场地模型 → 试算栖谷里”，锁定 S2、S10，在三场雨下比较两种布局。

**系统要求**　Windows 10 或 11 x64、WOW64、.NET Framework 4.6.2+、WebView2 Runtime 105+、VC++ 2010 SP1 **x86**（10.0.40219.325 或更新的 10.0 版）和微软雅黑常规、粗体。安装约占 1.28 GB，另留解压与工程空间。缺件可能需联网获取。桌面界面使用 WebView2，核心分析在本地运行。当前只发布 Windows 版。

## 一个场地的工作流

| 设计问题 | 在 Flowline 里做什么 |
| --- | --- |
| 场地怎样汇水？ | 从 [Blender 或 SketchUp](app/blender/README.md) 带入场地几何，核对分区、坡向、单位与出口，生成并检查 SWMM 工程。 |
| 选哪一场雨？ | 按格点读取 NASA POWER 逐小时、NOAA CPC 和 CHM_PRE 逐日资料，或使用自己的雨量序列。 |
| 雨水花园放在哪里？ | 锁定不可改造区，比较已计算的候选布局，按占地、径流和峰值取舍。 |
| 哪个节点先溢流？ | 读取 SWMM 报告和时序，分别检查分区径流、节点溢流和排口流量。 |
| 如何交给下一位同事？ | 导出可复算的 INP、分析图 PDF 和分层 PSD。需要时回到建模软件核对几何或在 Photoshop 内继续排版。 |

[![改造前后](docs/img/compare.webp)](https://akashidx.github.io/flowline/#screens)

| [一场雨，两种地表](docs/img/board1.webp) | [一片场地，三场雨](docs/img/board2.webp) | [一座花园，三种尺度](docs/img/board3.webp) |
| --- | --- | --- |
| ![地表变化](docs/img/board1.webp) | ![多场比选](docs/img/board2.webp) | ![设施剖面](docs/img/board3.webp) |

三个独立教学案例。[原幅面图纸 PDF](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Boards.pdf) · [协作练习](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Workshop-zh.pdf) · [模型与复算文件](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Examples.zip) · [与原版 SWMM 实测对照](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-SWMM-Comparison-zh.pdf) · [专业需求调研](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Research-zh.pdf)

## 开发与复核

仓库包含 Python 桌面程序、双语界面、建模桥接脚本、出图代码、测试、Windows 安装器源码及产品主页。开发资源单独放在 [v6.3.0 Releases](https://github.com/akashidx/flowline/releases/tag/v6.3.0)，使用固定版本的 EPA 命令行求解器。先读 [BUILDING.md](BUILDING.md)。

```powershell
git clone --branch v6.3.0 https://github.com/akashidx/flowline.git
cd flowline
py -3.11 -B -X utf8 tools/source_check.py
```

将 [Flowline-6.3-Resources.zip](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-6.3-Resources.zip) 放到仓库的上一级目录，核实来源后在新的 Windows 工作副本里执行以下命令。

```powershell
py -3.11 -B -X utf8 tools/components.py ../Flowline-6.3-Resources.zip --install
py -3.11 -I -S -B -X utf8 tools/source_check.py --data --engine --output ..
```

此处的 `--install` 在代码目录内补齐并核对 663 个文件。第二步复算 8 个固定样例，核对 OUT 和去除时钟的 RPT 摘要，并生成中英文 SVG。普通构建输出程序目录。完整图集及部分手册外链依赖完整桌面发行包。发行版安装器曾做隔离解包检查，尚未在其他电脑上实装和卸载。

**适用边界**　原生 SKP 和 BLEND 工作流需要自备兼容软件，未捆绑三款设计宿主。部分高级设置需编辑 INP。推荐限于已试算的候选。图面没有二维地表淹没求解。2025 年单年降水格点不能替代现场观测或推导设计重现期。工程决策需复核当地资料、边界、率定和规范。

## English

Flowline is a bilingual Windows desktop application for landscape architects. Bring site geometry from Blender or SketchUp, inspect catchments and rainfall, compare retrofit options with EPA SWMM 5.1.010, and export drawings to PDF and layered PSD. The solver, data and illustrated Chinese manual are included in the desktop package. The host applications are separate.

[Download the Windows x64 build](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-Setup-Windows.zip) · [System requirements](https://akashidx.github.io/flowline/en.html#download) · [Checksums](https://github.com/akashidx/flowline/releases/download/v6.3.0/SHA256SUMS.txt)

Verify the unsigned ZIP, extract it fully and open `Flowline-Setup.exe`. Switch languages in the top right. The commands above check source files and run eight reference cases on Windows with Python 3.11 and the matching developer resources. The standard source build creates an application directory. Some Atlas and Studio examples require the full binary release. Model results need local validation. Flowline compares tested layouts and does not solve two-dimensional surface flooding.

## 贡献和许可 · Contributing and licensing

[报告问题](https://github.com/akashidx/flowline/issues) · [贡献指南](CONTRIBUTING.md) · [许可范围](LICENSING.md) · [第三方声明](THIRD_PARTY.md)

原创代码由你任选 [MIT](LICENSE-MIT) 或 [Apache-2.0](LICENSE-APACHE) 使用。第三方求解器、软件组件、数据和图文素材保留其各自条款。

Original code is dual-licensed under MIT OR Apache-2.0. Third-party software, datasets and media retain their respective terms.
