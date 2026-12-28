# Flowline 7.0.1 · 在 Windows 上构建与复核

安装包版本为 7.0.1。桌面主程序及计算引擎沿用 7.0，更新了安装程序、卸载程序、随附图解与说明。只想使用软件，请下载 [Windows 安装包](https://github.com/akashidx/flowline/releases/download/v7.0.1/Flowline-7.0.1-Windows.zip)，按[安装说明](README.md#安装并跑通第一个模型)操作。下文供开发者使用。

| 目标 | 所需材料 |
| --- | --- |
| 检查源码与算例 | v7.0.1 源码，Python 3.11 |
| 运行桌面程序 | 另需已核验的求解器、离线资料、Windows 运行库和 Python 依赖 |
| 构建安装器并做完整回归 | 另需配套图集、练习、图解、运行时和许可清单，以及 .NET Framework 编译器。原生三维格式测试还需本机设计软件 |

[BUILDING.md](BUILDING.md)、`build.py` 和 `setup50` 记录早期流程。7.0 使用 [Flowline.spec](Flowline.spec) 冻结程序，使用 [setup70](setup70/README.md) 构建安装器。源码仓库与基础资源包可以运行开发版。发行套件的配套内容和运行时需要另外准备，以下步骤不保证逐字节复现官方安装包。

## 1. 检查源码

在路径较短、可写的本地新目录打开 PowerShell。以下各节默认从仓库根目录执行。使用 Windows 10/11 x64、64 位 CPython 3.11。保留 Git 检出的文本编码与换行，算例会按字节核验。

~~~powershell
git clone --branch v7.0.1 https://github.com/akashidx/flowline.git
Set-Location flowline
py -3.11 -B -X utf8 tools/source_check.py
~~~

这一步检查 Python 语法、界面文件引用、FoldedVale 示例和 8 个 INP 输入。它不会运行求解器或打开桌面窗口。

## 2. 恢复求解器、数据与基础手册

7.0 沿用 6.3 的 2025 年数据和基础手册。下载 [Flowline-6.3-Resources.zip](https://github.com/akashidx/flowline/releases/download/v6.3.0/Flowline-6.3-Resources.zip) 到仓库**上一级目录**，保持 ZIP 原样。查阅[第三方声明](THIRD_PARTY.md)和[许可范围](LICENSING.md)。

~~~powershell
py -3.11 -B -X utf8 tools/components.py ../Flowline-6.3-Resources.zip --install
py -3.11 -B -X utf8 tools/components.py
~~~

`--install` 先核对 [663 个文件的名称、长度和 SHA-256](tools/components.json)，只向空缺路径写入。已有完整资源时只执行第二行。成功后应显示 `663 files, 490,099,246 bytes`，并能找到 `app/engine/swmm5.exe`、`app/rain25.sqlite3`、`app/chm2025.sqlite3`、`app/climate/grid.sqlite`、`app/climate/soil.bin` 和 `offline-manual/`。应用无需原版 SWMM 图形程序、原版 CHM 或 `swmm5.dll`。

运行求解器需 WOW64 和 Visual C++ 2010 SP1 **x86** 运行库（10.0.40219.325 或更新的 10.0 版）。若需独立验证，以下命令会执行资源包中的 SWMM 命令行程序，在仓库上一级新建 `flowline-check-*` 保存输出。

~~~powershell
py -3.11 -I -S -B -X utf8 tools/source_check.py --data --engine --output ..
~~~

程序核对数据查询、8 个 OUT 文件摘要、去除运行时间信息的 RPT 摘要及示例出图。对照基准见 [reference/comparisons.json](reference/comparisons.json)。

## 3. 运行开发版

桌面界面还需要 .NET Framework 4.6.2+、Edge WebView2 Runtime 105+ 以及微软雅黑常规和粗体。建议独立虚拟环境，无需更改 PowerShell 执行策略。

~~~powershell
py -3.11 -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py -m pip check
& $py -B -X utf8 tools/source_check.py --desktop
& $py -B -X utf8 app/main.py
~~~

`--desktop` 检查版本、资源、导入和界面拼装，最后一行才打开窗口。Flowline 在 WebView2 中加载内存界面，无需本地 HTTP 服务器。运行「溪畔社区」应得到 47 个报告时刻。按 **F7** 打开专业工作台，按 **F8** 浏览原版菜单。

基础手册读取 `offline-manual/Guide.html`。若要在开发版中打开 7.0 图解，将[新版图解](https://github.com/akashidx/flowline/releases/download/v7.0.1/Flowline-7.0.1-Guide-zh.pdf)另存为 `app/Guide7.pdf`。本机设置、下载的 PDF 和测试输出不应提交。

## 4. 冻结桌面程序

沿用上一节定义的 `$py`。使用尚不存在的 `../freeze7` 目录。先确认 PyInstaller 正常完成，再复制与主程序同级的示例和手册。

~~~powershell
& $py -B -X utf8 -m PyInstaller --distpath ../freeze7/dist --workpath ../freeze7/tmp Flowline.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$target = (Resolve-Path ../freeze7/dist/Flowline).Path
Copy-Item -LiteralPath app/examples,app/blender,licenses -Destination $target -Recurse
Copy-Item -LiteralPath offline-manual/docs,offline-manual/Evidence.html,offline-manual/Guide.html,offline-manual/Guide.pdf -Destination $target -Recurse
if (Test-Path -LiteralPath app/Guide7.pdf) {
    Copy-Item -LiteralPath app/Guide7.pdf -Destination $target
}
~~~

`$target` 下应有 `Flowline.exe`、`_internal/`、`examples/`、`blender/`、`licenses/` 和手册。检查 `_internal/ui/` 与 `app/ui/` 对应，`_internal/engine/swmm5.exe` 与资源清单一致。完整的许可目录来自仓库的 `licenses/`，其中包括基础手册的声明。

## 5. 准备完整套件并回归

在独立目录 `../kit7` 准备套件副本。`Flowline/Flowline.exe` 位于第二层。`Flowline/` 内补齐图解、`Works.json` 和配套资料。与 `Flowline/` 同级放置 `Studio/`、`Atlas/`、`Hour2025/`、`Rain2025/`、`Tradeoff/`、`Gallery.html`、`Review.html` 等。缺少这些内容时，部分图集链接、跨软件练习和完整回归不可用。

发行构建以核验过的 6.3 套件副本为数据和运行时基础。先逐项核对依赖版本和二进制文件，再同步本次冻结的 `Flowline.exe`、`_internal/base_library.zip`、当前 `app/ui/` 的全部内容到 `_internal/ui/`，并更新示例、许可和 7.0 资料。若依赖不同，需重新核实来源与许可。排除旧 GUI、系统 DLL、用户设置、历史工程及本机路径记录。

测试在交互式 Windows 桌面执行。下面的 PowerShell 函数给每次测试分配新工作目录，等待进程退出，再检查结果。将 `$exe` 指向待测副本，保持输出与套件分离。

~~~powershell
$exe = (Resolve-Path ../kit7/Flowline/Flowline.exe).Path
function Invoke-FlowlineCheck {
    param([string[]] $Options)
    $run = (New-Item -ItemType Directory -Path ("../check7-" + [guid]::NewGuid())).FullName
    Write-Output $run
    $flags = @('--smoke-test') + $Options
    $job = Start-Process -FilePath $exe -ArgumentList $flags -WorkingDirectory $run -WindowStyle Hidden -Wait -PassThru
    if ($job.ExitCode -ne 0 -or (Test-Path "$run/smoke-error.txt") -or !(Test-Path "$run/smoke.json")) {
        throw "Check failed in $run"
    }
}
Invoke-FlowlineCheck -Options '--verify7','--verify-demos'
Invoke-FlowlineCheck -Options '--verify7','--compact7','no-shots'
Invoke-FlowlineCheck -Options '--routes7'
Invoke-FlowlineCheck -Options '--routes7','--compact7'
Invoke-FlowlineCheck -Options '--routes7','--en7'
Invoke-FlowlineCheck -Options '--routes7','--en7','--compact7'
Invoke-FlowlineCheck -Options '--parity7'
Invoke-FlowlineCheck -Options '--parity7','--compact7','--noshots7'
Invoke-FlowlineCheck -Options '--verify-phases'
~~~

核对各轮 `smoke.json` 及对应的 `desktop7.json`、`routes7.json`、`behaviors7.json`、`verification.json`。入口检查只确认工具或命令可达。专项测试还会验证操作结果。测试用临时路径代替部分文件对话框，系统打印设备需要单独验证。

仅在已安装且可调用 Blender 和 SketchUp 接口的环境追加两项测试。

~~~powershell
Invoke-FlowlineCheck -Options '--verify-field','--verify-yard-models'
Invoke-FlowlineCheck -Options '--verify-design'
~~~

若另有合法取得并核验的原版 5.1.010 DLL，可在空目录运行 [tests7/compare51.py](tests7/compare51.py)。三个位置参数依次为套件内 `Flowline` 目录、首轮 `--verify-demos` 生成的 `verification.json`、原版 `swmm5.dll` 的绝对路径。脚本编译 x86 测试程序，对每份算例执行两次，将原始 OUT 摘要对比写入 `reference51.json`。此步骤不使用 `tools/source_check.py` 生成的同名 JSON。

## 6. 构建 Windows 安装包

确认套件内容与分发许可后，在仓库根目录运行。

~~~powershell
& $py -B -X utf8 setup70/build.py ../kit7
~~~

构建脚本调用 .NET Framework 64 位 C# 编译器，核对求解器、界面、许可和指定运行时。产物位于新的 `setup70/build-*/` 目录，含 `Flowline-7.0.1-Windows.zip`、`Files.tsv` 和 `result.json`。预留套件大小三倍另加 64 MiB 的空间。安装器未经代码签名。

[安装器工程说明](setup70/README.md)列出了静态校验与并存规则。构建不会运行安装器。对每个拟发布的包还需实测组件条款确认、安装、快捷方式、示例启动、卸载和用户文件保留情况。实测范围见 [7.0.1 安装与卸载记录](https://github.com/akashidx/flowline/releases/download/v7.0.1/Flowline-7.0.1-Install-checks.json)。
