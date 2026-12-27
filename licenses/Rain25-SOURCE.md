# 2025 中国区域逐小时降水格点库

## 数据来源与使用范围

采用 NASA Langley Research Center 的 [POWER 项目](https://power.larc.nasa.gov/) **NASA POWER Data v10，10.0.0**。项目由 NASA Earth Science Division 支持。数据提取于 2026 年 12 月 26 日。原始产品为 [NASA 推荐的公开分析用 Zarr 档案](https://power.larc.nasa.gov/docs/services/aws/)，具体使用 [MERRA-2 逐小时 UTC 时序库](https://nasa-power.s3.us-west-2.amazonaws.com/merra2/temporal/power_merra2_hourly_temporal_utc.zarr/.zmetadata) 的 **PRECTOTCORR** 变量。

它表示偏差校正后的地表总降水。每个数值对应一个经纬度格点所代表范围的模式再分析估计。数据未分离液态和固态降水，不等同于某个雨量站的实测雨量，也不是设计暴雨。空间分辨率为纬度 0.5°、经度 0.625°，约数十公里。一个格点可以覆盖多个城区。小尺度短历时暴雨可能被平滑，不能仅凭此库确定场地暴雨峰值或设计重现期。详见 [POWER 气象资料说明](https://power.larc.nasa.gov/docs/methodology/data/sources_meteorology/) 和 [NASA MERRA-2 资料手册](https://gmao.gsfc.nasa.gov/gmaoftp/mikeb/Harvey/MERRA2.README.pdf#page=30)。

查询使用纬度在 3° 至 55° N、经度在 72° 至 137° E 内的 WGS84 坐标。范围为矩形，包含邻国及海域，不提供行政区判断。每一坐标轴取距离最近的原生格点，正中时向北或向东取值。结果显示实际格点坐标及查询点至格点中心的球面距离。西侧边缘可能返回 71.875° E 的原生格点。纬向及经向各有 105 个中心，共 11,025 个格点，无空间插值。查询、筛选和模型引用均在本机完成。

## 时间和单位

每年按北京时间 UTC+08 组织。2025 年从 1 月 1 日 00 时开始，至次年 1 月 1 日 00 时结束，共 8,760 个一小时时段。时间戳表示时段开始。第一项对应 UTC 2024 年 12 月 31 日 16 时开始的一小时，末项对应 UTC 2025 年 12 月 31 日 15 时开始的一小时。[POWER 逐小时 API](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) 的默认地方太阳时 LST 与法定时区可能不同，此库统一从 UTC 换算。

源数据为小时平均率 mm/h，乘一小时得到该时段的降水深度 mm。格点库保留档案的 0.0001 mm 编码刻度，该刻度不代表观测精度。未知值保留为空，查询时段含未知值便不报告完整累计量或峰值。不得把缺测替换为零。使用公制 SWMM 雨量计时请采用 **VOLUME、1 小时记录间隔**，英制项目需要换为英寸。[EPA SWMM 水文参考手册](https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100NYRA.TXT) 说明了时段起时的时间序列约定。

## 复核样本

| 公开示例格点 | 北京时间全年累计 mm | 最大小时量 mm | 最大小时起时 |
|---|---:|---:|---|
| 北京附近 40° N、116.25° E | 1,001.8614 | 14.4677 | 07-29 06:00 |
| 乌鲁木齐附近 44° N、87.5° E | 327.3382 | 6.5986 | 05-03 09:00 |

两处共 17,520 个小时与 NASA POWER Hourly API v2.10.6 的 UTC 结果核对，单小时差值不超过 0.005 mm，符合 API 两位小数与源档四位小数之间的精度差异。将 728 个完整 UTC 日的小时量分别汇总，与 [POWER Daily API](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) v2.10.6 比较，按 00 至 23 时起时累计时，最大绝对差为 0.0065 mm。若将时间解读为时段结束，213 天差值超过 0.01 mm。两地逐时复核的太阳时分别为 UTC+08 和 UTC+06。

## 许可与变更

数据源的 [CITATION.cff](https://nasa-power.s3.us-west-2.amazonaws.com/CITATION.cff) 和 [LICENSE.txt](https://nasa-power.s3.us-west-2.amazonaws.com/LICENSE.txt) 标明 **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)**。保留署名、来源及许可链接，并指出变更后，可复制、改编和再分发。该许可适用于所引数据。引用时请保留项目名称、版本及访问日期。[POWER 引用指南](https://power.larc.nasa.gov/docs/referencing/) 还请求发表或转交他人时通知项目方。软件不会主动发送通知或任何项目坐标。NASA 未对本应用或特定工程用途作出背书。

本地加工包括地域和时段裁切、解码、UTC+08 换算、按一小时累计解释、无损重编码和索引。未进行时间插值、逐点校正、观测融合或缺测补零。SQLite 的 archive 表存放来源、版本及加工说明，objects 表保留源对象编号、ETag、字节范围与所取片段的 SHA-256。

---

# 2025 hourly precipitation over the China region

**Source and attribution.** NASA Langley Research Center, [Prediction Of Worldwide Energy Resources (POWER)](https://power.larc.nasa.gov/) Project, funded by the NASA Earth Science Division. NASA POWER Data v10, release 10.0.0, accessed 26 December 2026. The source is the [hourly UTC MERRA-2 Zarr archive](https://nasa-power.s3.us-west-2.amazonaws.com/merra2/temporal/power_merra2_hourly_temporal_utc.zarr/.zmetadata), field PRECTOTCORR, distributed through the [NASA POWER public datastore](https://registry.opendata.aws/nasa-power/).

This is bias-corrected total precipitation from a reanalysis. Liquid and frozen components have not been separated. The native grid is 0.5° in latitude by 0.625° in longitude. Small convective peaks may be smoothed. Treat the series as regional estimates. Use local observations and applicable design criteria for site-specific design.

The offline rectangle covers queries from 3° to 55° N and 72° to 137° E, including adjoining countries and seas. A nearest-centre lookup on each axis selects one of 11,025 original grid centres. A western-edge query may return a longitude of 71.875° E. No point requests leave the application.

Timestamps mark interval starts, with 8,760 hourly amounts for civil 2025 at UTC+08. A one-hour mean in mm/h integrated over one hour gives the interval depth in mm. Use VOLUME and a one-hour recording interval in a metric SWMM project. The first UTC interval starts at 16:00 on 31 December 2024 and the last at 15:00 on 31 December 2025. The [NASA hourly service](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) also offers local solar time, which can differ from the civil clock. Comparisons against 728 complete UTC dates from the [daily service](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) support the start-of-hour labels.

**Changes and reuse.** The original release is distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), per the provider's [citation file](https://nasa-power.s3.us-west-2.amazonaws.com/CITATION.cff) and [licence](https://nasa-power.s3.us-west-2.amazonaws.com/LICENSE.txt). The local derivative subsets space and time, converts UTC to UTC+08, integrates one-hour rates and re-encodes the original 0.0001 mm quantization losslessly. Unknown observations remain null. No interpolation or additional bias correction is applied. Retain credit, source and licence links, and indicate changes. See the [POWER referencing guide](https://power.larc.nasa.gov/docs/referencing/) for the project's request to notify the team of publication or redistribution. No notification is sent automatically and NASA endorsement is not implied.
