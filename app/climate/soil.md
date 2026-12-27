# 土壤背景数据 · ISRIC SoilGrids

这份离线数据用于初步了解区域土壤。土壤资料没有统一观测年。水分保持量和颗粒组成都是多年资料建立的统计预测。即便与 2025 年气象记录一起查看，仍应单独标注土壤数据的来源及适用范围。

## 如何判读

使用 WGS 84 经纬度，先经度后纬度，以十进制度输入。程序只在本机读取命中网格。记录同时列出格心及其到查询点的近似球面距离。距离描述位置关系，不能反映土壤预测误差。若有附近网格选项，请按地貌、土地利用、土层和扰动情况另行判断其可比性。

| 字段 | 表示的数值 | 单位 |
| --- | --- | --- |
| clayPct、siltPct、sandPct | 表层 0–5 cm 黏粒、粉粒、砂粒的模型均值 | 质量百分数 |
| wv33Pct | 33 kPa 吸力对应的表层体积含水率模型均值 | 体积百分数 |
| wv1500Pct | 1500 kPa 吸力对应的表层体积含水率模型均值 | 体积百分数 |
| 后缀 Q05Pct、Q95Pct | 同一吸力下体积含水率的第 5 和第 95 百分位 | 体积百分数 |

例如，读到 wv33Pct 为 28.4 时，表示该条件下的预测体积含水率为 0.284 m³/m³。两个分位数围成原模型的中央 90% 预测区间，区间宽意味着不确定性较大。该区间未计入项目现场与大网格之间的空间差异。含水率随吸力而变，不能将这些数值直接作为某场暴雨前的实际含水率、孔隙率、导水率或入渗速率。砂粉黏各值保留原图精度，没有强制归一化。

使用 SWMM 前应另行核实场地回填、压实、铺装、排水设施、地下水位、表层以下土壤及实测入渗等条件。程序不会由这些图层自动给出水文土壤组、曲线编号、饱和导水率或 Horton、Green-Ampt 参数。ISRIC 建议将模型用于全球至区域背景研究，详见 [SoilGrids 适用尺度与年代说明](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_04.html)。

## 空间范围和缺测

- [ISRIC SoilGrids 数据服务](https://docs.isric.org/globaldata/soilgrids/wcs.html) 原始产品标称 250 米，本包通过 WCS 提取并重投影成固定 0.025° 经纬网格。南北间距约 2.8 千米，东西间距随纬度变化。只代表服务端重采样的格点值，不能当作整个网格或场地的平均值。
- 矩形提取范围覆盖全国和相邻区域，经度为 72°E 至 136°E，纬度为 3°N 至 55°N。行列从西北角起算，包含北边界和西边界，不包含南边界和东边界。此矩形只用于栅格索引，不涉及行政边界。
- 城市、水域、冰川、裸地或其他位置可能缺值。各图层掩膜可能不同。命中空网格时，空值保持为空。若仅部分图层有值，缺失项也不补零。附近有效格不会替代当前坐标的值。原始掩膜、单位与分位数说明见 [ISRIC 图层说明](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html)。
- 本次提取中，141 个网格在 1500 kPa 下的含水率预测均值高于 33 kPa，方向与正常持水曲线相反。程序保留原值并标记 reversedWater，排除在附近参考网格之外。这类预测不宜用于工程设计。

## 引用与再使用

数据由 **ISRIC – World Soil Information** 提供。[ISRIC 数据许可说明](https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_02.html) 采用 [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) 许可。再发布时请保留署名、来源、许可链接和加工说明。此许可涉及 SoilGrids 数据。ISRIC 未审核或背书本软件。

本包于 2026 年 12 月 26 日从官方 WCS 截取固定区域，按服务端返回的 EPSG:4326 网格保存，将原始 Int16 编码分块无损压缩，读取时除以 10 输出百分数。未传送任何项目位置。soil.json 记录每个源图层的请求、时间、散列及有效数。数据方法相关文献如下。

- 土壤性质参考 Poggio 等，2021，[SoilGrids 2.0](https://doi.org/10.5194/soil-7-217-2021)。原图层见 [黏粒](https://maps.isric.org/generated/soilgrids/clay.html)、[粉粒](https://maps.isric.org/generated/soilgrids/silt.html)、[砂粒](https://maps.isric.org/generated/soilgrids/sand.html)。
- 水分保持量参考 Turek 等，2023，[全球土壤持水量预测](https://doi.org/10.1016/j.iswcr.2022.08.001) 和 [ISRIC 发布说明](https://isric.org/news/updated-soilgrids-and-wosis-web-platform-released)。原图层见 [33 kPa](https://maps.isric.org/generated/soilgrids/wv0033.html) 和 [1500 kPa](https://maps.isric.org/generated/soilgrids/wv1500.html)。

## Soil reference in English

ISRIC – World Soil Information supplies the SoilGrids data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please retain attribution, the source and licence links and a description of changes when redistributing the data.

The reference uses multi-year model predictions with no single observation year. The methods were published in 2021 for soil properties and in 2023 for water retention. The 2025 weather period does not apply to these layers. The fixed regional subset was retrieved from ISRIC WCS on 26 December 2026 and resampled by the service from nominal 250 m source grids to 0.025° WGS 84 cells. Local storage compresses the original integers losslessly. Values are divided by ten for display in percent.

Enter decimal longitude and latitude. The query uses the containing cell. Partial and masked cells keep their missing values. Nearby cells, when shown, are separate alternatives. Distances refer to grid centres. Clay, silt and sand are mass percentages for the upper 0–5 cm. Water retention at 33 and 1500 kPa is expressed in volumetric percent. The 5th and 95th percentiles describe the central 90% model prediction interval. Site differences can add uncertainty. Confirm local soils, compaction, groundwater and infiltration in the field. These layers do not determine hydraulic conductivity, runoff curve numbers, hydrologic soil groups or calibrated SWMM parameters.

The reversedWater flag identifies 141 cells where the predicted mean retention at 1500 kPa exceeds the predicted mean at 33 kPa. The extract preserves both source values and excludes these cells from nearby alternatives. Do not use flagged predictions for design.

