# Flowline 6.3 源码运行与验证

从仓库根目录打开 PowerShell。桌面应用面向 Windows 10 或 11 x64，使用 64 位 CPython 3.11。建议把源码放在较短、可写的本地路径中。没有桌面依赖时，也可以先验证数据和计算结果。

## 1　核查源代码

```powershell
py -3.11 -B -X utf8 tools/source_check.py
```

这一步只用 Python 标准库，检查 Python 和 PyInstaller 配置的语法、界面引用、栖谷里示例以及 8 个固定 INP 的摘要。若提示示例摘要不同，请核对检出时的换行设置。保留 `app/examples/`、`app/blender/` 下的原始字节。手工改动的工程请另存，验证时使用版本对应的示例。

## 2　恢复配套资源

从同一版本的 Releases 取得 `Flowline-6.3-Resources.zip`，放在仓库的上一级目录，保留原压缩包。先确认发布方、版本和文件摘要。以下各步无需访问网络。

```powershell
py -3.11 -B -X utf8 tools/components.py ../Flowline-6.3-Resources.zip
py -3.11 -B -X utf8 tools/components.py ../Flowline-6.3-Resources.zip --install
py -3.11 -B -X utf8 tools/components.py
```

第一行仅校验压缩包。第二行把资源补齐到当前源码目录，不写系统组件或注册表。第三行复查本地文件。脚本使用仓库中的 `tools/components.json` 校验每个文件的大小和 SHA-256，共 663 个文件，展开后 490,099,246 字节。

|目标路径|用途|
|---|---|
|`app/engine/swmm5.exe`|EPA SWMM 5.1.010 的 32 位命令行求解器|
|`app/rain25.sqlite3`|NASA POWER 2025 逐小时再分析格点|
|`app/chm2025.sqlite3`|CHM_PRE 2025 精细逐日格点|
|`app/climate/grid.sqlite`|NOAA CPC 2025 逐日格点|
|`app/climate/soil.bin`|表层土壤背景数据|
|`offline-manual/`|手册、图示、示例结果与相关说明，共 658 个文件|

请在没有其他进程改写的独立工作副本中操作。脚本拒绝额外条目、重名、链接、摘要不符和覆盖同名文件。全部条目校验通过后才开始写入，若磁盘等原因导致中途退出，已写入的文件会保留。使用新的干净检出目录重做即可。资源中的引擎、资料和第三方组件有各自的使用条件，详见 `licenses/` 与随附数据来源说明。

## 3　无需桌面依赖即可实算

Windows 需有 WOW64 以及 Microsoft Visual C++ 2010 SP1 **x86** 运行库，10.0.40219.325 或更新的 10.0 版。64 位 Python 无法替代求解器所需的 x86 运行环境。若缺少运行库，请使用受信任的微软安装介质，避免将其他软件的 DLL 复制到引擎目录。

```powershell
py -3.11 -I -S -B -X utf8 tools/source_check.py --data
py -3.11 -I -S -B -X utf8 tools/source_check.py --engine --output ..
```

- `--data` 先复查资源，再通过应用自己的数据读取模块查询三套降雨资料和一处表层土壤。
- `--engine` 只运行摘要固定的求解器及八个固定输入。每次在 `--output` 指定的已有目录下新建 `flowline-check-*`，保留每例的输入、报告、OUT 和汇总 `verification.json`。也可将两个选项放在同一条命令中。
- 每例对照 `reference/comparisons.json`，验证 OUT 全文件摘要、去除运行时钟后的 RPT 摘要、报告点数及分区数。另用应用的读数与绘图代码从 Brookside 实算结果生成 `Brookside/Landscape-zh.svg` 和 `Brookside/Landscape-en.svg`。该例应有 47 个报告点，12 个分区。未装 Pillow 时文字避让按近似字宽计算，最终排版请在桌面环境复核。

该核查使用配套的 EPA 命令行二进制文件，不编译 EPA 求解器。更换引擎后应单独建立相应版本的参考结果。

## 4　启动源码版桌面程序

准备 Microsoft Edge WebView2 Runtime 105 或以上、.NET Framework 4.6.2 或以上、微软雅黑常规与粗体。原生 SKP 和 BLEND 的读写另需相应兼容软件。普通模拟、矢量输出和分层 PSD 写出无需启动 Photoshop。

在隔离环境中准备 `requirements.txt` 指定的 pywebview、PyInstaller、Pillow、ReportLab、resvg-py 和 pyshp。下面的 pip 命令会使用本机配置的软件包来源，可能需要联网。

```powershell
py -3.11 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -B -X utf8 tools/source_check.py --desktop
.venv/Scripts/python.exe -B -X utf8 app/main.py
```

离线开发可将第二条换为以下命令，前提是已经备齐 Windows x64、Python 3.11 对应的所有依赖和传递依赖。资源包不含 Python 安装包或 wheel 库。

```powershell
.venv/Scripts/python.exe -m pip install --no-index --find-links ../wheels -r requirements.txt
```

`--desktop` 检查资源、固定的直接依赖版本、常用字体和运行库文件，导入应用并合成界面 HTML，不打开窗口。该命令无法确认 WebView2 实际启动或 DLL 的版本和签名。打开应用后可切换中英文、按 F1、打开雨水花园示例并运行。源码版偏好设置可能写入 `app/flowline.settings.json`，请勿提交本机偏好或个人工程。

## 5　构建桌面程序目录

在干净的源码工作区执行，避免放入用于内部回归的 `orig/` 或旧版 `Classic/`。比对脚本会将同名目录视为额外的本地开发输入。

```powershell
.venv/Scripts/python.exe -B -X utf8 build.py
```

`build.py` 使用 `Flowline.spec` 创建 `release-*/dist/Flowline/Flowline.exe`，并复制示例、离线手册与许可文件。日志和文件清单位于此次 `release-*/` 内，根目录的 `last-verified.txt` 记录本次完成的路径。传递到另一台测试机时须保留整个程序目录。在没有额外参考引擎的工作区中，构建成功不会自动运行八例对照，请单独完成第 3 步。

**交付范围**　这条路径构建应用程序目录。完整发行版另含 `Works.json`、`Studio/`、`Atlas/` 等图集和配套练习，依赖这些资产的图集浏览与练习需要完整发行目录。安装器构建还需要完整桌面交付物及其清单。上述步骤不会生成完整版安装器，也不保证与某次发行的程序二进制逐字节相同。若重新分发，请核对实际打包依赖、许可和运行组件，避免把开发机系统文件直接打包。

## 6　集成测试说明

早期专项验证（如 `blend56/`、`site57/`、`return_skp51/`）保留开发期的场景与目录假设。它们可供阅读和移植，运行需要对应样本、可选工具和额外测试依赖。涉及原生建模软件时请使用环境变量 `BLENDER_EXE`、`SKETCHUP_API` 指定本机受信任的程序和库路径。发行版图集关联页只能在包含完整图集的目录中使用。建议从前四节的校验流程开始。

请在 `offline-manual/` 下打开 Guide.html。docs 子目录内的 Markdown 为排版源稿。Guide.html、Evidence.html 中跳至 Tradeoff、Atlas、Studio 的 7 处链接需要完整桌面版。单独的练习 ZIP 无法补齐。reference/gallery.html 是发行目录用的模板。
