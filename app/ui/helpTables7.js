/* Offline read-only reference. HHC positions include the two branch titles.
   Source: EPA SWMM 5.1.010 installed help, TOC items 181–196, not HTML at runtime.
   Preserve the source's rounded nominal dimensions. Never derive input or defaults here. */
;window.HelpTables7=(()=>{
'use strict';
const T=s=>{const [z,e]=String(s).split('|');return e===undefined?z:tr(z,e)},
 escText=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
 tx=s=>escText(T(s));
const titles=['计量单位导览|Measurement guide','美制单位|US customary units','公制单位|SI units','参数表导览|Parameter guide',
 '土壤水力特性|Soil properties','SCS 径流曲线数|SCS runoff curve numbers','水文土壤组|Hydrologic soil groups',
 '地表洼蓄深度|Depression storage','曼宁 n · 地表|Manning n · surface flow','曼宁 n · 封闭管渠|Manning n · closed conduits',
 '曼宁 n · 明渠|Manning n · open channels','城市径流水质|Urban runoff quality','涵洞入口代码|Culvert codes',
 '涵洞入口损失系数|Culvert entrance loss','椭圆管规格|Elliptical pipe sizes','拱形管规格|Arch pipe sizes'];
const subjects=['','','SI','', 'Rawls et al. · 1983','SCS · TR-55 · 1986','NRCS · NEH 7 · 2009','ASCE · 1992','McCuen et al. · FHWA · 1996','ASCE · MOP 60 · 1982','ASCE · MOP 60 · 1982','US EPA · NURP · 1983','', 'FHWA · NHI-01-020 · 2005','ACPA · 2011','AISI · 1999'];
const terms=[
 ['汇水区面积|Subcatchment area','ac','ha'],['蓄水单元面积|Storage surface','ft²','m²'],['地面积水面积|Ponded area','ft²','m²'],
 ['毛管吸力水头|Suction head','in','mm'],['污染物浓度|Pollutant concentration','mg/L, µg/L, #/L','mg/L, µg/L, #/L'],
 ['入渗率衰减常数|Infiltration decay','1/h','1/h'],['污染物衰减常数|Pollutant decay','1/d','1/d'],
 ['洼蓄深度|Depression depth','in','mm'],['水深|Depth','ft','m'],['管径|Diameter','ft','m'],
 ['流量系数 · 孔口／堰|Discharge coefficient · orifice / weir','1  ·  (ft³/s)/ftⁿ','1  ·  (m³/s)/mⁿ'],
 ['高程|Elevation','ft','m'],['蒸发率|Evaporation','in/d','mm/d'],
 ['流量|Flow','CFS · ft³/s, GPM · US gal/min, MGD · 10⁶ US gal/d','CMS · m³/s, LPS · L/s, MLD · 10⁶ L/d'],
 ['水头|Hydraulic head','ft','m'],['导水率|Hydraulic conductivity','in/h','mm/h'],['入渗率|Infiltration rate','in/h','mm/h'],
 ['长度|Length','ft','m'],['曼宁糙率 n|Manning n','s/m^(1/3)','s/m^(1/3)'],
 ['污染累积|Pollutant buildup','质量／ac 或按长度|Mass/ac or per length','质量／ha 或按长度|Mass/ha or per length'],
 ['降雨强度|Rain rate','in/h','mm/h'],['时段雨量深度|Rain depth per interval','in','mm'],
 ['汇水区坡度|Subcatchment slope','%','%'],['断面坡度（单位表记法）|Section slope in units table','升高／水平距离|Rise/run','升高／水平距离|Rise/run'],
 ['清扫间隔|Sweeping interval','d','d'],['容积|Volume','ft³','m³'],['宽度|Width','ft','m']
];
const shortTitle=n=>titles[n-181],tab=(lead,note,heads,rows)=>({lead,note,heads,rows});
function index(n){
 const ids=n===181?[182,183]:Array.from({length:12},(_,i)=>185+i);
 const tips=n===181?[
  'CFS、GPM、MGD，面积用英亩或平方英尺|CFS, GPM, MGD. Check acres versus square feet.',
  'CMS、LPS、MLD，面积用公顷或平方米|CMS, LPS, MLD. Check hectares versus square metres.'
 ]:[
  '土壤质地、导水率、吸力和含水率|Texture, conductivity, suction and moisture',
  '按用地条件与土壤组查 CN|CN by soil group and land condition',
  '分清 A、B、C、D 的产流倾向|Compare runoff potential across A–D',
  '不透水面、草地和林地的参考深度|Typical detention depths on land surfaces',
  '辨别地表材料及植被覆盖|Surface material and vegetation',
  '比较管材、内衬和砌筑面|Pipe materials, linings and masonry',
  '区分衬砌渠、开挖渠、天然水道|Lined, excavated and natural channels',
  '历史降雨事件的平均浓度范围|Historical event mean concentration ranges',
  '逐号对照管形和入口构造|Match barrel and entrance detail to code',
  '按入口形式查局部损失系数|Entrance loss by inlet treatment',
  '短轴、长轴与横竖布置|Minor and major axes, orientation',
  '按编号查拱高和跨度|Rise and span by nominal code'
 ];
 return tab(n===181?'流量单位决定工程的基本单位制。先查模拟选项，再对照对象属性。|Start from the flow units in simulation options, then check object properties.':
    '按问题选取参考表。点表名可打开明细，编号沿用本机帮助目录。|Open a table by subject. Numbers refer to the local help contents.',
    n===181?'汇水区、地面积水与设施占地可能使用不同的面积单位。改变单位声明后需另核输入数值。|Catchments, ponding and facility footprints can use different area units. Recheck input values after changing the declared units.':
    '参考表用于复核量级。实际取值需结合场地试验、监测资料和适用规范。|Check orders of magnitude against site tests, monitoring and applicable standards.',
    ['编号|No.','主题|Topic','查什么|Use'],ids.map((id,i)=>[id,shortTitle(id),tips[i]]))
}
function units(us){
 return tab(us?'CFS、GPM 或 MGD 对应美制。水深为英尺，雨深为英寸。|CFS, GPM and MGD use US units. Hydraulic depths are in feet, rainfall depths in inches.':
    'CMS、LPS 或 MLD 对应公制。水深以米计，雨深以毫米计。|CMS, LPS and MLD use SI units. Hydraulic depths are in metres, rainfall depths in millimetres.',
    '孔口系数无量纲，堰系数的指数取决于公式。断面坡度在此沿用帮助单位表记法，梯形断面侧坡输入请按其字段规定的水平比竖直填写。|Orifice coefficients are dimensionless. The weir exponent depends on its formula. The units table lists rise/run, but a trapezoid side-slope field requires horizontal per vertical.',
    ['模型量|Quantity',us?'美制|US':'公制|SI',us?'对照 · 公制|Compare · SI':'对照 · 美制|Compare · US'],
    terms.map(([a,b,c])=>[a,us?b:c,us?c:b]))
}
const soils=['砂土|Sand','壤质砂土|Loamy sand','砂壤土|Sandy loam','壤土|Loam','粉壤土|Silt loam','砂质黏壤土|Sandy clay loam','黏壤土|Clay loam','粉质黏壤土|Silty clay loam','砂质黏土|Sandy clay','粉质黏土|Silty clay','黏土|Clay'];
const soilRows=[["4.74","1.93","0.437","0.062","0.024"],["1.18","2.40","0.437","0.105","0.047"],["0.43","4.33","0.453","0.190","0.085"],["0.13","3.50","0.463","0.232","0.116"],["0.26","6.69","0.501","0.284","0.135"],["0.06","8.66","0.398","0.244","0.136"],["0.04","8.27","0.464","0.310","0.187"],["0.04","10.63","0.471","0.342","0.210"],["0.02","9.45","0.430","0.321","0.221"],["0.02","11.42","0.479","0.371","0.251"],["0.01","12.60","0.475","0.378","0.265"]];
const cnRows=[
 '耕地 · 无保育措施|Cropland, no conservation','耕地 · 有保育措施|Cropland, conservation measures','牧地 · 状况差|Poor pasture','牧地 · 状况好|Good pasture',
 '草甸 · 状况好|Good meadow','疏林 · 覆盖差，无枯落物|Sparse woods, bare floor','林地 · 保护良好，有枯落物|Protected woodland with litter',
 '开敞绿地 · 草被 ≥ 75%|Open lawn, cover ≥ 75%','开敞绿地 · 草被 50–75%|Open lawn, cover 50–75%',
 '商业区 · 不透水率 85%|Business district, 85% impervious','工业区 · 不透水率 72%|Industrial, 72% impervious',
 ...['≤ 1/8 ac · 65%','1/4 ac · 38%','1/3 ac · 30%','1/2 ac · 25%','1 ac · 20%'].map(s=>'住宅 · '+s+'|Housing · '+s),
 '硬化停车场、屋面、车道|Paved parking, roofs and drives','有路缘及雨水管的铺装道路|Paved road with curbs and drains','碎石路|Gravel road','土路|Dirt road'
];
const cnNumbers=[["72","81","88","91"],["62","71","78","81"],["68","79","86","89"],["39","61","74","80"],["30","58","71","78"],["45","66","77","83"],["25","55","70","77"],["39","61","74","80"],["49","69","79","84"],["89","92","94","95"],["81","88","91","93"],["77","85","90","92"],["61","75","83","87"],["57","72","81","86"],["54","70","80","85"],["51","68","79","84"],["98","98","98","98"],["98","98","98","98"],["76","85","89","91"],["72","82","87","89"]];
const roughLabels={
 189:['平整沥青|Smooth asphalt','平整混凝土|Smooth concrete','普通混凝土衬面|Standard concrete lining','良好木面|Sound timber','水泥砂浆砖面|Mortared brick','陶土|Fired clay','铸铁|Cast iron','波纹金属管|Corrugated metal pipe','水泥碎石面|Cement rubble','无残茬休耕土|Fallow, bare','耕地 · 残茬 < 20%|Crop residue < 20%','耕地 · 残茬 > 20%|Crop residue > 20%','天然牧地|Natural range','低矮草原|Short prairie','密草|Dense grass','狗牙根草坪|Bermuda grass','林地 · 稀疏灌丛|Woods, light understory','林地 · 密灌丛|Woods, thick understory'],
 190:['石棉水泥管|Asbestos cement','砖砌管渠|Brick','铸铁 · 水泥内衬并封层|Cast iron, cement lined and sealed','整体混凝土 · 平滑模板|Cast concrete, smooth forms','整体混凝土 · 粗糙模板|Cast concrete, rough forms','混凝土管|Concrete pipe','波纹金属管 · 原面|Corrugated metal, plain','波纹金属管 · 铺底|Corrugated metal, paved bed','波纹金属管 · 沥青内衬|Corrugated metal, asphalt lining','光滑塑料管|Smooth plastic','陶土管|Clay pipe','陶土衬板|Clay liner panels'],
 191:['衬砌 · 沥青|Lined · asphalt','衬砌 · 砖|Lined · brick','衬砌 · 混凝土|Lined · concrete','衬砌 · 块石或抛石|Lined · rock','衬砌 · 植被|Lined · vegetation','开挖 · 顺直均匀土渠|Excavated · uniform earth','开挖 · 弯曲较均匀土渠|Excavated · winding earth','开挖 · 岩渠|Excavated · rock','开挖 · 缺少维护|Excavated · unmaintained','小型天然河道 · 较规则|Small stream · regular','小型天然河道 · 有深潭且不规则|Small stream · pools and irregular bed']
};
const roughValues={"189":["0.011","0.012","0.013","0.014","0.014","0.015","0.015","0.024","0.024","0.05","0.06","0.17","0.13","0.15","0.24","0.41","0.40","0.80"],"190":["0.011 – 0.015","0.013 – 0.017","0.011 – 0.015","0.012 – 0.014","0.015 – 0.017","0.011 – 0.015","0.022 – 0.026","0.018 – 0.022","0.011 – 0.015","0.011 – 0.015","0.011 – 0.015","0.013 – 0.017"],"191":["0.013 – 0.017","0.012 – 0.018","0.011 – 0.020","0.020 – 0.035","0.030 – 0.40","0.020 – 0.030","0.025 – 0.040","0.030 – 0.045","0.050 – 0.140","0.030 – 0.070","0.040 – 0.100"]};
function rough(n){
 const caution={
  189:'这些值用于坡面漫流。管渠或河道请查相应表格。|For surface runoff. Use a separate table for conduits and channels.',
  190:'表中波纹金属管采用 1/2 × 2 2/3 in 波纹。管内结垢、接缝与使用年限会改变糙率。|Metal entries use 1/2 × 2 2/3 in corrugations. Deposits, joints and age affect resistance.',
  191:'小型河道指洪水位顶宽小于 100 ft。植被衬砌上限在帮助中为 0.40，跨度较大，使用前务必核查现场。|Small stream rows refer to flood widths below 100 ft. The help gives 0.40 as the vegetation upper limit. Check this wide range against field conditions.'
 };
 return tab('曼宁 n 的量纲按帮助单位表记作 s/m^(1/3)。按材料、覆盖和维护状态比较。|The help lists n in s/m^(1/3). Compare material, cover and maintenance condition.',caution[n],
    ['表面或材料|Surface or material','曼宁 n|Manning n'],roughLabels[n].map((a,i)=>[a,roughValues[n][i]]))
}

function culvert(){
 const rows=[],add=(group,...detail)=>detail.forEach(entry=>rows.push([rows.length+1,group,entry]));
 const ends=['端墙 · 直角口|Square mouth in wall','端墙 · 承口|Socket end in wall','突出式承口|Projecting socket'];
 const head='端墙 90°|90° headwall',slope='顺边坡斜切|Cut to slope',extendsOut='突出式|Projecting',
       lip='薄壁突出|Projecting thin lip',plain='无斜面|Unbeveled',bevel='斜面 33.7°|33.7° bevel';
 add('混凝土圆管|Round concrete',...ends);
 add('波纹金属圆管|Corrugated round pipe','端墙|Headwall',slope,extendsOut);
 add('圆管 · 斜面环口|Round · beveled rim','斜面 45°|45° bevel',bevel);
 add('箱涵 · 外展翼墙|Box · flared wings','展开 30–75°|30–75° flare','展开 90° 或 15°|90° or 15° flare','平直 0°|0°, straight');
 add('箱涵 · 外展翼墙与顶斜面|Box · wings and crown bevel','45° · 0.43D','18–33.7° · 0.083D');
 add('箱涵 · 正交端墙|Box · square headwall','倒角 3/4 in|3/4 in chamfer','45° · 1/2 in/ft · 1:1','33.7° · 1 in/ft · 1:1.5');
 add('箱涵 · 斜交端墙|Box · skew wall',...['45°','30°','15°'].map(x=>x+' 斜交，倒角 3/4 in|'+x+' skew, 3/4 in chamfer'),'斜交 10–45°，斜面 45°|Skew 10–45°, 45° bevel');
 add('箱涵 · 翼墙无错位，顶倒角 3/4 in|Box · aligned wings, 3/4 in chamfer','45° · 1:1','8.4° · 3:1 *','18.4° · 3:1，入口斜交 30°|18.4° · 3:1, skew 30°');
 add('箱涵 · 错位翼墙，顶斜面|Box · offset wings and bevel','45° · 1:1 · 0.042D','33.7° · 1.5:1 · 0.083D','18.4° · 3:1 · 0.083D');
 add('波纹金属箱涵|Corrugated metal box',head,'厚壁突出|Projecting thick lip',lip);
 add('混凝土 · 横椭圆|Horizontal concrete ellipse',...ends);
 add('混凝土 · 竖椭圆|Vertical concrete ellipse',...ends);
 add('金属管拱 · R 18 in|Metal pipe arch · R 18 in',head,slope,extendsOut);
 add('金属管拱 · R 18 in|Metal pipe arch · R 18 in',extendsOut,plain,bevel);
 add('金属管拱 · R 31 in|Metal pipe arch · R 31 in',extendsOut,plain,bevel);
 add('波纹金属拱|Corrugated arch',head,slope,lip);
 add('圆涵 · 渐缩喉部|Round · tapered throat','光滑|Smooth','粗糙|Rough');
 add('椭圆端面 · 渐缩|Elliptic face · tapered','斜边|Bevel','直角边|Square',lip);
 add('矩形|Rectangle','渐缩入口喉部|Tapered throat');
 add('矩形混凝土|Concrete rectangle','侧向渐缩 · 较不利边缘|Side taper · less favorable','侧向渐缩 · 较有利边缘|Side taper · favorable','坡向渐缩 · 较不利边缘|Slope taper · less favorable','坡向渐缩 · 较有利边缘|Slope taper · favorable');
 return tab('涵洞入口代码按断面、端墙和边缘构造区分。代码用于识别入口控制关系，与管道规格号、损失系数分别核对。|Identify inlet control by shape, wall and edge. Check size codes and local loss factors separately.',
   '* 帮助原表 22 号同时列 8.4° 和 3:1，二者不一致。38 和 39 号描述也相同。请核对设计详图与涵洞资料，不能据此推定代码。|* Entry 22 pairs 8.4° with 3:1, which disagree. Entries 38 and 39 have matching descriptions. Verify the actual inlet geometry and culvert reference before choosing.',
   ['代码|Code','构造|Structure','入口细部|Inlet detail'],rows)
}
function losses(){
 const rows=[],add=(group,list)=>list.forEach(([d,k])=>rows.push([group,d,k]));
 const slope='与坡面齐平的斜切口|Miter cut to embankment',end='顺坡定型端节 *|Standard end section *',
 bevel='33.7° 或 45° 斜边|33.7° or 45° bevel',taper='侧向或坡向渐缩|Side or slope taper';
 add('混凝土管|Concrete pipe',[
 ['外伸承口|Socket projecting',.2],['外伸直切口|Square cut projecting',.5],['端墙处承口|Socket in wall',.2],
 ['端墙处直角边|Square lip in wall',.5],['端墙处圆角 D/12|Wall radius D/12',.2],[slope,.7],[end,.5],[bevel,.2],[taper,.2]]);
 add('波纹金属管或管拱|Corrugated metal pipe or pipe arch',[
 ['无端墙外伸|Projecting, no wall',.9],['端墙处直角边|Square lip in wall',.5],[slope,.7],[end,.5],[bevel,.2],[taper,.2]]);
 add('钢筋混凝土箱涵|Reinforced concrete box',[
 ['端墙无翼墙 · 三边直角|Wall without wings · square edges',.5],
 ['端墙无翼墙 · 三边圆角 D/12、B/12 或斜边|Wall without wings · D/12 or B/12 radii, or bevels',.2],
 ['翼墙 30–75° · 顶缘直角|Wings 30–75° · square crown',.4],
 ['翼墙 30–75° · 顶缘圆角 D/12 或斜边|Wings 30–75° · D/12 radius or beveled crown',.2],
 ['翼墙 10–25° · 顶缘直角|Wings 10–25° · square crown',.5],
 ['翼墙平行管壁 · 顶缘直角|Parallel wings · square crown',.7],[taper,.2]]);
 return tab('K 为无量纲局部损失系数。比较入口构造时，同时检查端墙、翼墙、倒角和外伸方式。|K is dimensionless. Match the wall, wings, bevel and projection before comparing losses.',
   '* 定型端节条目针对普通顺坡产品。闭合渐缩端节需按具体进水口另核。代码表与 K 表用途不同。|* The end-section rows cover ordinary fittings. Closed tapered products need separate checks. The code and loss tables serve different purposes.',
   ['材料与形状|Material and shape','入口条件|Inlet','K'],rows)
}
const ellipse=[["1","14","23","356","584"],["2","19","30","483","762"],["3","22","34","559","864"],["4","24","38","610","965"],["5","27","42","686","1067"],["6","29","45","737","1143"],["7","32","49","813","1245"],["8","34","53","864","1346"],["9","38","60","965","1524"],["10","43","68","1092","1727"],["11","48","76","1219","1930"],["12","53","83","1346","2108"],["13","58","91","1473","2311"],["14","63","98","1600","2489"],["15","68","106","1727","2692"],["16","72","113","1829","2870"],["17","77","121","1956","3073"],["18","82","128","2083","3251"],["19","87","136","2210","3454"],["20","92","143","2337","3632"],["21","97","151","2464","3835"],["22","106","166","2692","4216"],["23","116","180","2946","4572"]],arch=[["1","11","18","279","457"],["2","13.5","22","343","559"],["3","15.5","26","394","660"],["4","18","28.5","457","724"],["5","22.5","36.25","572","921"],["6","26.625","43.75","676","1111"],["7","31.3125","51.125","795","1299"],["8","36","58.5","914","1486"],["9","40","65","1016","1651"],["10","45","73","1143","1854"],["11","54","88","1372","2235"],["12","62","102","1575","2591"],["13","72","115","1829","2921"],["14","77.5","122","1969","3099"],["15","87.125","138","2213","3505"],["16","96.875","154","2461","3912"],["17","106.5","168.75","2705","4286"],["18","13","17","330","432"],["19","15","21","381","533"],["20","18","24","457","610"],["21","20","28","508","711"],["22","24","35","610","889"],["23","29","42","737","1067"],["24","33","49","838","1245"],["25","38","57","965","1448"],["26","43","64","1092","1626"],["27","47","71","1194","1803"],["28","52","77","1321","1956"],["29","57","83","1448","2108"],["30","31","40","787","1016"],["31","36","46","914","1168"],["32","41","53","1041","1346"],["33","46","60","1168","1524"],["34","51","66","1295","1676"],["35","55","73","1397","1854"],["36","59","81","1499","2057"],["37","63","87","1600","2210"],["38","67","95","1702","2413"],["39","71","103","1803","2616"],["40","75","112","1905","2845"],["41","79","117","2007","2972"],["42","83","128","2108","3251"],["43","87","137","2210","3480"],["44","91","142","2311","3607"],["45","55","73","1397","1854"],["46","57","76","1448","1930"],["47","59","81","1499","2057"],["48","61","84","1549","2134"],["49","63","87","1600","2210"],["50","65","92","1651","2337"],["51","67","95","1702","2413"],["52","69","98","1753","2489"],["53","71","103","1803","2616"],["54","73","106","1854","2692"],["55","75","112","1905","2845"],["56","77","114","1956","2896"],["57","79","117","2007","2972"],["58","81","123","2057","3124"],["59","83","128","2108","3251"],["60","85","131","2159","3327"],["61","87","137","2210","3480"],["62","89","139","2261","3531"],["63","91","142","2311","3607"],["64","93","148","2362","3759"],["65","95","150","2413","3810"],["66","97","152","2464","3861"],["67","100","154","2540","3912"],["68","101","161","2565","4089"],["69","103","167","2616","4242"],["70","105","169","2667","4293"],["71","107","171","2718","4343"],["72","109","178","2769","4521"],["73","111","184","2819","4674"],["74","113","186","2870","4724"],["75","115","188","2921","4775"],["76","118","190","2997","4826"],["77","119","197","3023","5004"],["78","121","199","3073","5055"],["79","112","159","2845","4039"],["80","114","162","2896","4115"],["81","116","168","2946","4267"],["82","118","170","2997","4318"],["83","120","173","3048","4394"],["84","122","179","3099","4547"],["85","124","184","3150","4674"],["86","126","187","3200","4750"],["87","128","190","3251","4826"],["88","130","195","3302","4953"],["89","132","198","3353","5029"],["90","134","204","3404","5182"],["91","136","206","3454","5232"],["92","138","209","3505","5309"],["93","140","215","3556","5461"],["94","142","217","3607","5512"],["95","144","223","3658","5664"],["96","146","225","3708","5715"],["97","148","231","3759","5867"],["98","150","234","3810","5944"],["99","152","236","3861","5994"],["100","154","239","3912","6071"],["101","156","245","3962","6223"],["102","158","247","4013","6274"]];
function sizes(ell){
 if(ell)return tab('横向椭圆的短轴为满管高度，长轴为最大宽度。竖向椭圆的短轴为最大宽度，长轴为满管高度。|For a horizontal ellipse, depth uses the minor axis and width the major. For a vertical ellipse those assignments reverse.',
   '给出完整轴长，不能按半轴输入。英寸和毫米均取帮助表的标称尺寸。|These are full axes, not radii. Inch and millimetre dimensions are the nominal values listed in the help.',
   ['规格号|Code','短轴 in|Minor in','长轴 in|Major in','短轴 mm|Minor mm','长轴 mm|Major mm'],ellipse);
 const family=n=>n<18?'混凝土|Concrete':n<30?'波纹钢 · 2 2/3 × 1/2 in|Steel · 2 2/3 × 1/2 in':n<45?'波纹钢 · 3 × 1 in|Steel · 3 × 1 in':n<79?'结构板 · R 18 in|Plate · R 18 in':'结构板 · R 31 in|Plate · R 31 in';
 return tab('102 种标称尺寸，按材料和转角半径分组。输入 # 加编号可精确定位一项，例如 #79。|102 nominal sizes grouped by material and corner radius. Enter # and the code to jump to a row, e.g. #79.',
   '拱高为满管深度，跨度为最大宽度。毫米列按帮助表取整。建模需使用匹配本工程的规格号，并核对求解报告和厂家尺寸。|Rise is full depth, span is maximum width. The help rounds millimetres. Verify the model code, solver report and supplier dimensions.',
   ['规格号|Code','管材或转角|Material / corner','拱高 in|Rise in','跨度 in|Span in','拱高 mm|Rise mm','跨度 mm|Span mm'],arch.map(([n,...a])=>[n,family(+n),...a]))
}

function table(n){
 if(n===181||n===184)return index(n);
 if(n===182||n===183)return units(n===182);
 if(n===185)return tab('K 为水力传导率，Ψ 为吸力水头。孔隙率、田间持水量和凋萎点均为体积分数。|K is conductivity, Ψ is suction head. Porosity, field capacity and wilting point are volume fractions.',
   '帮助表的拟合式为 Ψ = 3.237 × K^(−0.328)，R² = 0.9，仅适用原表英寸单位。公制换算时，1 in = 25.4 mm。土壤受扰动或压实时应另测。|The fit Ψ = 3.237 × K^(−0.328), R² = 0.9, uses the inch units shown. Use 25.4 mm per inch. Test disturbed or compacted soil separately.',
   ['土壤质地|Texture','K · in/h','Ψ · in','孔隙率|Porosity','田间持水量|Field capacity','凋萎点|Wilting point'],soils.map((a,i)=>[a,...soilRows[i]]));
 if(n===186)return tab('前期湿润条件 II。先核对土地利用和覆盖，再按水文土壤组 A 至 D 读曲线数。住宅行列出平均地块面积与不透水率。|Antecedent condition II. Match land use and cover to soil group A–D. Residential labels pair lot size and impervious share.',
   '住宅值假定屋面和车道主要排向道路，其余草坪状况良好。帮助另提部分暖区硬铺面可见 95，不能直接替换表值。区分综合 CN 与单独模拟的透水面。|Housing rows assume roofs and drives drain mainly to streets, with good lawn cover elsewhere. The help also mentions 95 for some warm-climate paving. Verify applicability and distinguish composite values from pervious-only inputs.',
   ['用地与覆盖|Land cover','A','B','C','D'],cnRows.map((a,i)=>[a,...cnNumbers[i]]));
 if(n===187)return tab('水文土壤组表示相对产流潜力，可用于选取 CN 参考列。导水率单位为英寸每小时。|Use the runoff potential group to read the relevant CN column. Conductivity is given in inches per hour.',
   '范围沿用帮助表，边界可能重合。质地只概括常见情形，分组还需结合限制层、地下水和土壤剖面。|Rounded ranges can share a boundary. Texture alone does not establish the group. Check restrictive layers, groundwater and the full profile.',
   ['组|Group','产流潜力|Runoff potential','典型条件|Typical texture','饱和导水率 in/h|Saturated K in/h'],[
    ['A','低|Low','黏粒 < 10%，砂或砾 > 90%|Clay < 10%, sand or gravel > 90%','> 1.42'],
    ['B','较低|Moderately low','黏粒 10–20%，砂 50–90%|Clay 10–20%, sand 50–90%','0.57 – 1.42'],
    ['C','较高|Moderately high','黏粒 20–40%，砂 < 50%|Clay 20–40%, sand < 50%','0.06 – 0.57'],
    ['D','高|High','黏粒 > 40%，砂 < 50%|Clay > 40%, sand < 50%','< 0.06']]);
 if(n===188)return tab('表示施加到地表分区的等效洼蓄深度。毫米列按每英寸 25.4 毫米换算。|Equivalent surface storage depth for subareas. The millimetre column is converted at 25.4 mm per inch.',
   '表面起伏、压实、铺装和维护会改变洼蓄深度。这里的数值不代表雨水花园的设计蓄水高度。|Microtopography, compaction and maintenance affect storage. Do not treat these depths as rain-garden berm heights.',
   ['地表|Surface','原表 in|Source in','换算 mm|Converted mm'],[
    ['不透水面|Impervious','0.05 – 0.10','1.27 – 2.54'],['草坪|Lawn','0.10 – 0.20','2.54 – 5.08'],['牧草地|Pasture','0.20','5.08'],['森林枯落物|Forest litter','0.30','7.62']]);
 if(n>=189&&n<=191)return rough(n);
 if(n===192)return tab('NURP 历史城市径流监测的事件平均浓度范围。总铜、总铅和总锌用 µg/L，其余七项用 mg/L。|Historical NURP event mean concentration ranges. The last three rows use µg/L. Other constituents use mg/L.',
   '资料为 1983 年美国调查汇总，不能替代本地监测或水质限值。1 mg/L = 1000 µg/L。|This US survey was reported in 1983. It is not a local measurement or a regulatory limit. 1 mg/L = 1000 µg/L.',
   ['污染物|Constituent','指标|Symbol','浓度范围|Range','单位|Units'],[
    ['总悬浮物|Suspended solids','TSS'],['生化需氧量|Biochemical oxygen demand','BOD'],['化学需氧量|Chemical oxygen demand','COD'],['总磷|Total phosphorus','P'],['溶解性磷|Soluble phosphorus','P'],['总凯氏氮|Kjeldahl nitrogen','TKN'],['亚硝态氮与硝态氮|Nitrite and nitrate N','NO₂/NO₃-N'],['总铜|Total copper','Cu'],['总铅|Total lead','Pb'],['总锌|Total zinc','Zn']
   ].map((a,i)=>[...a,["180 – 548","12 – 19","82 – 178","0.42 – 0.88","0.15 – 0.28","1.90 – 4.18","0.86 – 2.2","43 – 118","182 – 443","202 – 633"][i],i<7?'mg/L':'µg/L']));
 if(n===193)return culvert();
 if(n===194)return losses();
 return sizes(n===195)
}
const css=`#f7 .ht7{color:#183947;min-width:0;font-size:13px;line-height:1.5}
#f7 .ht7 .ht7nav,#f7 .ht7 .ht7title,#f7 .ht7 .ht7find{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
#f7 .ht7 .ht7nav{padding:10px;background:#f1f6f6;border-radius:10px}
#f7 .ht7 :is(select,input){min-width:0;flex:1 1 190px;width:auto;font:inherit;color:#183947;background:#fff;padding:6px 9px;border:1px solid #c6d8d8;border-radius:7px;min-height:35px}
#f7 .ht7 button{color:#105f5c;border-radius:7px;font-size:13px;font-weight:600;padding:7px 10px;border:1px solid #c8deda;background:#fff;cursor:pointer}
#f7 .ht7 button:disabled{color:#657d80;background:#e9efee;border-color:transparent;cursor:default}
#f7 .ht7 button:hover:not(:disabled){background:#dbf3ed;border-color:#8ac9bc}
#f7 .ht7 :is(button,input,select):focus-visible{outline:2px solid #0c8272;outline-offset:1px}
#f7 .ht7 .ht7title{justify-content:space-between;margin:18px 0 5px}
#f7 .ht7 .ht7title strong{font-size:19px}
#f7 .ht7 .ht7title span{color:#086a5c;font-size:12px;font-weight:600}
#f7 .ht7 .ht7lead{margin:5px 0 9px;color:#335469}
#f7 .ht7 .ht7note{padding:9px 12px;background:#eff8f5;border-left:3px solid #169986;color:#204e4b}
#f7 .ht7 .ht7review{background:#fff4e5;color:#773814;border-color:#b85822}
#f7 .ht7 .ht7cite{color:#557280;font-size:12px;margin:8px 0 14px;overflow-wrap:anywhere}
#f7 .ht7 .ht7find{margin:12px 0}
#f7 .ht7 output{padding:5px 9px;color:#08786a;font-weight:600;min-width:62px;text-align:right;font-variant-numeric:tabular-nums}
#f7 .ht7 .ht7frame{border:1px solid #d6e4e4;border-radius:9px;overflow:auto;max-height:clamp(240px,45vh,635px)}
#f7 .ht7 table{border-spacing:0;border-collapse:separate;width:100%;min-width:0;font-size:13px;color:#1c3c4c;background:#fff;font-variant-numeric:tabular-nums;text-align:left}
#f7 .ht7 table :is(td,th){padding:8px 11px;border:0;border-bottom:1px solid #e3eeee;text-align:left;overflow-wrap:anywhere;white-space:normal;line-height:1.45;background:transparent}
#f7 .ht7 table th{background:#e5f1ef;color:#1d524e;position:sticky;top:0;z-index:1;font-weight:650}
#f7 .ht7 table td:first-child{font-weight:600}
#f7 .ht7 table tr:nth-child(even){background:#f8fbfa}
#f7 .ht7 table tbody tr:hover{background:#edf8f4}
#f7 .ht7 td button{padding:0;border:0;text-align:left;background:transparent;text-decoration:underline;text-underline-offset:3px}
#f7 .ht7 .ht7bottom{margin:12px 0 0}`;
function render(v,number=181){
 const n=Number.isInteger(+number)&&+number>=181&&+number<=196?+number:181;
 const t=table(n),toc=n===181||n===184,owner=n<184?181:184;
 const button=(id,text,disabled=false)=>'<button type="button" data-ht7="'+id+'" '+(disabled?'disabled':'')+'>'+tx(text)+'</button>';
 const style=n===193||n===191?' ht7review':'';
 const label='查找表内文字、数值或 #编号|Find text, value or #code';
 v.innerHTML='<style>'+css+'</style><section class="ht7" aria-label="'+tx('参数与单位参考表|Parameter and unit tables')+'">'+
  '<div class="ht7nav">'+button(181,'计量单位|Units',n===181)+button(184,'参数总览|Parameters',n===184)+
  '<select aria-label="'+tx('切换参考主题|Select reference table')+'">'+titles.map((s,i)=>'<option value="'+(181+i)+'" '+(181+i===n?'selected':'')+'>'+(181+i)+' · '+tx(s)+'</option>').join('')+'</select>'+
  button(n-1,'上一表|Previous',n===181)+button(n+1,'下一表|Next',n===196)+'</div>'+
  '<div class="ht7title"><strong>'+tx(shortTitle(n))+'</strong><span>'+tx('只读 · 不写入模型|Read only · No model changes')+'</span></div>'+
  '<p class="ht7lead">'+tx(t.lead)+'</p><div class="ht7note'+style+'">'+tx(t.note)+'</div>'+
  '<div class="ht7cite">'+tx('来源|Source')+' · EPA SWMM 5.1.010 · '+tx('帮助目录|Help topic')+' '+n+
  (subjects[n-181]?' · '+escText(subjects[n-181]):'')+'</div>'+
  '<div class="ht7find"><input type="search" autocomplete="off" placeholder="'+tx(label)+'" aria-label="'+tx(label)+'"><output aria-live="polite"></output></div>'+
  '<div class="ht7frame"><table aria-label="'+tx(shortTitle(n))+'"><thead><tr>'+t.heads.map(h=>'<th scope="col">'+tx(h)+'</th>').join('')+
  '</tr></thead><tbody></tbody></table></div>'+
  (!toc?'<div class="ht7bottom">'+button(owner,'回到本组目录|Back to index')+'</div>':'')+'</section>';
 const host=v.querySelector('.ht7'),find=s=>host.querySelector(s),input=find('input');
 const update=()=>{
   const query=input.value.trim().toLowerCase(),match=/^#\s*(\d+)$/.exec(query);
   const body=t.rows.filter(r=>match?String(+match[1])===String(r[0]):r.join(' ').toLowerCase().includes(query));
   find('tbody').innerHTML=body.map(row=>'<tr>'+row.map((x,i)=>'<td>'+(toc&&i===1?button(row[0],x):tx(x))+'</td>').join('')+'</tr>').join('')||
      '<tr><td colspan="'+t.heads.length+'">'+tx('没有匹配记录，请检查单位或编号。|No matches. Check the unit or code.')+'</td></tr>';
   find('output').textContent=body.length+' / '+t.rows.length;find('.ht7frame').scrollTop=0
 };
 input.oninput=update;
 find('select').onchange=e=>render(v,+e.target.value);
 host.onclick=e=>{const el=e.target.closest('[data-ht7]');if(el&&!el.disabled)render(v,+el.dataset.ht7)};
 update();
 const pane=v.closest('.f7pane');if(pane)pane.scrollTop=0;
 return {number:n,rows:t.rows.length}
}
return {render}
})();
