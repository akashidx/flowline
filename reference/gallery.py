"""Offline gallery for the files in this specific design study."""
from pathlib import Path
import json
def create(directory):
    where=Path(directory)
    pages=[]
    first='Studio/Design/'
    second='Studio/Revision/Design/'
    def add(code,name,path,cap,desc,files,mark='',pair=None):
        ref=path+'.png'
        for fn in [ref]+[n for _,n in files]:
            assert (where/fn.split('#')[0]).is_file(),fn
        pages.append(dict(id=code,name=name,g=group,src=ref,caption=cap,desc=desc,files=files,mark=mark,pair=pair))
    group='01　设计推演|01　DESIGN STUDIES'
    facts=['合成降雨示例。相对于原场地，全程径流总量下降 4.17%，报告时刻的系统径流峰值下降 0.95%。|Synthetic event. Relative to the original site, runoff volume fell 4.17% and the sampled peak fell 0.95%.',
       '以雨水花园为基准，S1、S2、S6 降低不透水率后，全程径流总量再降 2.80%，报告时刻系统径流峰值再降 7.75%。|The surface retrofit in S1, S2 and S6 reduces runoff volume by 2.80% and the sampled peak by 7.75% relative to the rain gardens.']
    labels=['雨水花园|Rain gardens','透水化试改|Surface retrofit']
    for i,d in enumerate([first,second]):
        stem=d+'Flowline-A1'
        add(['A','B'][i],['雨水花园方案|Rain garden design','透水化改造方案|Surface retrofit'][i],stem,
              ['14 个雨水花园　/　1,920 m²|14 rain gardens　/　1,920 m²','三个分区　/　3,244.72 → 2,993.25 L/s|Three catchments　/　3,244.72 → 2,993.25 L/s'][i],facts[i],
              [('A1 · PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),('INP',['Studio/RainGarden.inp','Studio/Revision/PostDesign.inp'][i]),('参数表|Values',d+'Parameters.csv')],labels[i],1-i)
    stem='Atlas/12-RainGarden'
    add('12','设施剖面与水量|Garden section',stem,'净蓄水变化　/　+436.70 m³|Storage change　/　+436.70 m³',
        'S2、S6 合计。设计拦蓄深度 150 mm，种植土 500 mm。图示水面用于说明过程。|S2 and S6 combined. Surface storage depth 150 mm and soil thickness 500 mm. The water level is illustrative.',
        [('A3 · PDF','Studio/Gardens/Flowline-A3.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),('水量表|Volumes','Atlas/RainGardens.csv')])
    for i,d in enumerate([first,second]):
        stem=d+'Landscape'
        add('3D',['场地轴测与模型|Model & axonometric','改造后模型|Revised site model'][i],stem,
        ['设计与计算共用分区编号|Shared catchment IDs','读取图上改造后的参数|Updated surface parameters'][i],
        '轴测植被和设施位置为示意。BLEND 和分析用 SKP 中可核对分区属性，PSD 改造范围须在 02 或 09 的平面图中绘制。|Symbolic planting and garden locations. Check properties in BLEND and SKP. Paint proposals on plans 02 or 09.',
        [('BLEND',stem+'.blend'),('SKP',d+'Analysis.skp'),('PSD',stem+'.psd'),('JSON',d+'ModelSite.json'),('参数表|Values',d+'Parameters.csv')],labels[i],7-(i+3))
    d='Studio/Comparison/'
    stem=d+'Flowline-Changes-ZH'
    add('Δ','改造定位与减铺量|Changes by catchment',stem,'S6 · S1 · S2　/　8,304.77 m²',
        '按扣除设施占地后的模型面积计算。打开滑动对照页，拖动轴测分隔线或选择分区查看变化。|Model area excludes LID footprints. Use Swipe comparison to move the divider or inspect a catchment.',
        [('滑动对照页|Swipe comparison',d+'Compare.html'),('PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),('CSV',d+'Changes.csv')])
    stem=d+'Flowline-Runoff-ZH'
    add('Q','径流过程与关键时刻|Runoff timing',stem,'09:00　→　S6  09:05　/　S1  09:10',
        '蓝线标出改造后系统峰时。读同一报告步的各区流量，再逐区核对局地峰时。|The blue line marks the system peak in B. Compare each zone at that time, then check its local peak.',
        [('同步时刻|Time series',d+'Compare.html#time'),('S6 · 09:05','Studio/Focus/Compare.html'),('PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),('CSV',d+'Hydrographs.csv')])
    group='02　场地与管网|02　SITE & NETWORK'
    cards=[
        ('09-Landscape','场地水文总图|Site water atlas','29.04 ha　/　12 个汇水区|29.04 ha　/　12 catchments','图上的 +Y 代表模型方向。打开改造 PSD，可查看在 Photoshop 中绘制的范围。|+Y is the model axis. Open the painted PSD to review the proposal mask.'),
        ('08-Comparison','方案比选|Design comparison','原场地 → 雨水花园|Original site → Rain gardens','地图按分区各自的峰值削减率着色。分区的峰值可能出现在不同时刻。|Colors show individual peak reductions. Peaks may occur at different times.'),
        ('07-Hydrograph','系统过程线|System response','报告间隔　/　5 min|Output interval　/　5 min','在同一时轴上比较降雨、地表径流与排口出流。|Compare rainfall, runoff and outfall flow on a shared time axis.'),
        ('01-Catchments','汇水分区|Catchment layout','汇水面积与排水路径|Contributing areas and flow paths','模型使用本地米制坐标。DXF 导入时指定米，GIS 需另行核实投影。|Local XY in metres. Import DXF in metres and confirm the projection before using GIS data.'),
        ('02-Impervious','不透水面|Impervious cover','图上绘制改造范围|Paint a surface proposal','在同尺寸 PSD 的 FL_DESEAL 图层作画，读回模型后重新计算。|Paint on FL_DESEAL in the original-sized PSD. Import the proposal and rerun.'),
        ('03-Slope','地表坡度|Catchment slopes','坡度与汇流方向|Slope and flow direction','每个汇水区使用一个坡度值。详细地形需查看测绘模型。|Each catchment has one slope parameter. Use surveyed terrain for detailed contours.'),
        ('04-Runoff','分区径流峰值|Peak runoff','各分区的最大保存值|Maximum saved rates','分区最大值相加通常不能代表系统的同时峰值。|Catchment peaks need not coincide with the system peak.'),
        ('05-Overflow','节点溢流|Node flooding','检查排水节点|Inspect drainage nodes','节点溢流量不能直接换算地面淹没范围。|Flooding rates at nodes do not establish surface inundation extent.'),
        ('06-Fill','管道充满度|Conduit fill','断面占用比例|Occupied cross section','请结合节点水头与运行报告判断管网受压状况。|Check node heads and the run report when assessing surcharge.')]
    for k,n,cap,note in cards:
        s='Atlas/'+k
        extra={'09':[('改造 PSD|Painted PSD','Studio/09-Landscape-painted.psd')],'08':[('CSV','Atlas/Comparison.csv')],'07':[('CSV','Atlas/System.csv')],'01':[('DXF','Atlas/Network.dxf'),('SKP','Atlas/Catchments.skp')],'02':[('改造 PSD|Painted PSD','Studio/02-Impervious-painted.psd')]}
        add(k[:2],n,s,cap,note,[('图集 PDF|Atlas PDF','Atlas/Flowline-A3.pdf'),('PSD',s+'.psd'),('SVG',s+'.svg')]+extra.get(k[:2],[('CSV','Atlas/Data.csv')]))
    group='03　2025 年降水|03　2025 RAINFALL'
    for k,d,n,c,m,f in [('11-Event','Hour2025/','60 小时降雨|60-hour event','82.5736 mm　/　60 h','NASA POWER 区域再分析，按北京时间取值。用于情景试验，不能替代实测或设计暴雨。|NASA POWER hourly reanalysis in UTC+8. Use for scenarios, not as observed or design rainfall.','Hourly2025.csv'),
                        ('10-Rainfall','Rain2025/','杭州降水历|Rain calendar','1,619.224 mm　/　365 d','杭州附近的 NOAA CPC 日降水格点。按天平均分配，只作年水量初筛。|NOAA CPC daily grid near Hangzhou. Daily totals are distributed uniformly for annual screening.','Daily2025.csv')]:
        s=d+k
        add(k[:2],n,s,c,m,[('A3 · PDF',d+'Flowline-A3.pdf'),('PSD',s+'.psd'),('SVG',s+'.svg'),('CSV',d+f)])
    if (where/'Studio/Paint/Paint.png').is_file():
        group='04　改造落位|04　PAINTED SITE'
        d='Studio/Paint/'
        stem=d+'Flowline-Paint-ZH'
        add('P','改造范围与面积|Paint footprint',stem,'S1 · S2 · S6　/　19,423.69 m²',
            '三维贴面记录完整投影，模型按透明度和改造方式折算。|The footprint follows the terrain. The model uses opacity and conversion settings.',
            [('PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),('DXF',d+'Paint.dxf'),('CSV',d+'Paint.csv')])
        add('3D','改造落位轴测|Paint on terrain',d+'Paint','FL_DESEAL　/　475',
            '暖橙表示实际笔触位置。设施与植物仅示意。|Orange indicates painted locations. Planting and facilities are illustrative.',
            [('BLEND',d+'Paint.blend'),('SKP',d+'Paint.skp'),('JSON',d+'Paint.json')])
        # Earlier build stages may still hold the 20-sheet set. Keep the
        # teaching links stable and append the entire study once available.
        if (where/'Studio/Study').is_dir():
            group='05　落位与复算|05　PLACEMENT & RESULTS'
            for case,code,title,movement,note in [
                ('Shift','M1','区内平移|Move within S2','+12 m, +6 m',
                 '移动 S2 的笔触。打开回传 PSD 查看新位置，在分区表核对减铺量。|Move the S2 mask. Inspect the returned PSD and check the converted areas in the zone table.'),
                ('Cross','M2','跨区平移|Move into S3','+106 m, −36 m',
                 '笔触从 S2 跨入 S3。分区外的部分不计入改造面积，需重新计算径流。|The S2 mask now reaches S3. Areas outside catchments are excluded. Rerun the model to update runoff.')]:
                d='Studio/Placement/'+case+'/'
                stem=d+'Flowline-Move-ZH'
                move=json.loads((where/(d+'Return.json')).read_text('utf8'))
                area=f"{move['totals']['removed_m2']:,.2f} m²"
                add(code,title,stem,f'ΔX, ΔY　{movement}　/　减铺 {area}|ΔX, ΔY　{movement}　/　Converted {area}',
                    note,[('A3 · PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),
                          ('回传 PSD|Mask PSD',d+'09-Landscape-FL_DESEAL.psd'),
                          ('分区表|Zones CSV',d+'Zones.csv'),('JSON',d+'Return.json')])
            d='Studio/Study/'
            stem=d+'Flowline-Study-ZH'
            study=json.loads((where/(d+'Study.json')).read_text('utf8'))
            m=study['values']['measures']
            add('A1','一场雨，两种地表|One storm, two surfaces',stem,
                f"{m['zone']}　/　{m['time'][11:16]}　/　A–A′  {study['section']['length_m']:,.1f} m",
                '沿 A–A′ 核对地形与改造位置，再比较同一时刻的分区和系统径流。剖面留白处缺少地形。|Follow A–A′ across the proposal, then compare zone and system runoff at the same instant. Profile gaps indicate missing terrain.',
                [('A1 · PDF',stem+'.pdf'),('PSD',stem+'.psd'),('SVG',stem+'.svg'),
                 ('剖面 DXF|Section DXF',d+'Section.dxf'),('剖面 CSV|Section CSV',d+'Section.csv'),
                 ('径流 CSV|Runoff CSV',d+'Runoff.csv'),('JSON',d+'Study.json')])
    import hashlib
    library=[dict(item,files=[p for p in item['files'] if '.html' not in p[1]])for item in pages]
    paths={path for p in library for path in [p['src'],*[j for _,j in p['files']]]}
    catalog=dict(schema='Flowline.works/1',pages=library,files={key:hashlib.sha256((where/key).read_bytes()).hexdigest() for key in sorted(paths)})
    (where/'Flowline/Works.json').write_text(json.dumps(catalog,ensure_ascii=False),'utf8')
    out=where/'Gallery.html'
    out.write_text(Path(__file__).with_name('gallery.html').read_text('utf8').replace('/*ITEMS*/',json.dumps(pages,ensure_ascii=False)),encoding='utf8')
    print('Gallery',len(pages),out)
if __name__=='__main__':
    import sys
    create(Path(sys.argv[1]))
