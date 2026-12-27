# Flowline 7.0 · 第三方来源与许可 / Third-party notices

项目代码许可只适用于明确纳入的原创部分。下列组件、资料、图形及商标各有权利归属。分发时请保留随附的许可、署名、原始链接和改动说明。项目与下列机构无隶属或背书关系。

The project licence applies only to the original work it expressly covers. Retain the applicable notices, credits, links and descriptions of changes when sharing third-party material. No affiliation or endorsement is implied.

7.0 沿用 6.3 的基础资料与许可。功能索引和验证记录以英文 EPA SWMM 5.1.010 为对照，列出原版菜单名与操作观察以便互查。未随软件附带原版 GUI、CHM 或其安装程序。Flowline 截图和教学图纸的许可范围参见 [LICENSING.md](LICENSING.md)。

The reference tables identify EPA SWMM 5.1.010 commands for comparison. The original GUI, help file and installer are not included. The 6.3 resource pack and its notices still apply.

## 模型与软件 / Model and software

- **US EPA SWMM 5.1.010**　Windows 版调用原版命令行求解器。随附 [EPA 发行说明](licenses/EPA-SWMM.txt) 的使用条款将 SWMM 5 列为公共领域软件，无担保。许可范围不延伸至微软运行库。[EPA 项目](https://www.epa.gov/water-research/storm-water-management-model-swmm) · [官方源码](https://github.com/USEPA/Stormwater-Management-Model)  
  The Windows build uses the original command-line solver. EPA's release notes identify SWMM 5 as public-domain software provided without warranty. Microsoft runtimes have separate terms.
- **Python 与依赖 / Python and dependencies**　保留 [Python 许可](licenses/Python.txt) 及其 Windows 二进制附加条件。微软可分发代码的接收方与下游分发者须同意相关保护条款。[WebView2 接口](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49)、[OpenSSL](https://openssl-library.org/source/license/index.html) 版本及文件摘要见 [组件记录](licenses/Runtime-Sources.json)。其他组件见 [许可目录](licenses/)。  
  Keep the Python notices, including the additional Windows binary conditions. Require downstream distributors and external end users to accept the relevant Microsoft code protections. Preserve the SDK notices, dependency licences and [PyInstaller terms](https://pyinstaller.org/en/stable/license.html). WebView2 Runtime and Visual C++ 2010 SP1 x86 are separate prerequisites.
- **设计工具 / Design tools**　[Blender 脚本与作品说明](https://www.blender.org/support/faq/) 对调用 Python API 的脚本和普通模型输出分别说明。请保留脚本源码与对应的 GNU GPL 条款。[SketchUp 开发者支持](https://developer.sketchup.com/support) 说明了 SDK 获取要求。  
  Keep Blender API scripts with their source and applicable GNU GPL terms. Model files and renders are separate works. Blender, SketchUp, its SDK and Photoshop are not included. Use authorised local installations where needed.
- **图标与字体 / Icons and fonts**　界面摘用 [Lucide 0.468.0](https://github.com/lucide-icons/lucide/blob/0.468.0/LICENSE) 图标，包含 [Feather](https://github.com/feathericons/feather/blob/main/LICENSE) 衍生作品。保留 Lucide Contributors 和 Cole Bemis 的版权、ISC 与 MIT 声明。  
  Retain the Lucide and Feather credits and licence notices. Generated documents may contain embedded font subsets. They do not grant a standalone font licence. See [Microsoft font redistribution guidance](https://learn.microsoft.com/en-us/typography/fonts/font-faq).

## 气象、地名与土壤 / Weather, places and soils

[CC BY 4.0 署名许可](https://creativecommons.org/licenses/by/4.0/) 适用于下列明确标出的资料。转用时注明作者、来源、许可和改动，保留原有声明。  
For material marked CC BY 4.0, credit the creators, link the source and licence, keep existing notices and identify changes.

| 来源 / Source | 随附版本与改动 / Selection and changes |
| --- | --- |
| [NASA POWER](https://power.larc.nasa.gov/docs/referencing/) · [CC BY 4.0](https://nasa-power.s3.us-west-2.amazonaws.com/LICENSE.txt) | NASA Langley Research Center, POWER Data v10.0.0, funded by NASA Earth Science Division. MERRA-2 PRECTOTCORR accessed 2026-12-26. 截取区域，转为北京时间并按小时积分、重编码。Regional subset converted from UTC to UTC+08, integrated hourly and repacked. [记录 / Notes](licenses/Rain25-SOURCE.md) · [引用 / Citation](licenses/CITATION.cff) |
| [CHM_PRE V2.1.1](https://doi.org/10.5281/zenodo.20378336) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.20378336) | Hu Jinlong, Miao Chiyuan & Zhang Qi, Beijing Normal University, 2026. 2025 年逐日数据按块无损压缩，保留格心和缺测。Daily 2025 data repacked losslessly in tiles, retaining cell centres and missing values. [记录 / Notes](licenses/CHM_PRE-SOURCE.md) |
| NOAA CPC via [NOAA PSL](https://psl.noaa.gov/), Boulder, Colorado, USA | [日降水 / Precipitation](https://www.psl.noaa.gov/data/gridded/data.cpc.globalprecip.html) · [最高与最低气温 / Temperature](https://www.psl.noaa.gov/data/gridded/data.cpc.globaltemp.html). 区域摘录并转换为本地数据库。Regional subset repacked for local lookup. Flowline's adaptation is unofficial. [NOAA 声明 / Disclaimer](https://www.psl.noaa.gov/disclaimer/) |
| [ISRIC – World Soil Information](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_02.html) · CC BY 4.0 | [Poggio et al., 2021](https://doi.org/10.5194/soil-7-217-2021) · [Turek et al., 2023](https://doi.org/10.1016/j.iswcr.2022.08.001). SoilGrids 表层 0–5 cm，多年预测，截取、重投影及重采样至 0.025°。Regional topsoil model predictions reprojected and resampled to 0.025°. No single observation year. |
| [GeoNames](https://www.geonames.org/export/) · [CC BY 4.0](https://www.geonames.org/about.html) | 由 cities15000 筛选 2,337 条地名并整理别名。Filtered index of 2,337 place names and selected aliases. |

数据说明随相关资料保留。地名、土壤和 NOAA 数据的处理记录见气象资料目录中的 `places.json`、`soil.json`、`soil.md`、`sources.json`。NASA POWER 请求在发表或再分发时通知项目组，软件不代发通知。

Keep these metadata files with the corresponding datasets. NASA POWER requests notification of publication or redistribution. The application does not send notifications.
