"""A3 garden section, range study, and garden-to-site water balance."""
from pathlib import Path
from collections import OrderedDict
import math, section_axo
from sheet import Sheet,pdf_book
from change_plate import _width,_clean
from native_psd import save_editable_psd

BASE='#f9f8f2';PINE='#153d3d';MID='#446562';LIGHT='#becfc6'
JADE='#077360';RUST='#b74b25';BLUE='#255d84';PALE='#e6efe7';DARK='#072d31'
def fmt(x,d=3):
    if x is None:return '—'
    if x==0:x=0.
    if 0<abs(x)<.5*10**(-d)or abs(x)>=1.e8:return f'{x:.3g}'
    return f'{x:,.{d}f}'
def small(x):
    return f'{x:.8g}'
def tone(v):
    return '#'+''.join(f'{round(a+(b-a)*v):02x}' for a,b in zip((229,240,231),(114,187,164)))

class Plate(Sheet):
    def __init__(self,d,en):
        self.groups=OrderedDict((k,[]) for k in ('01 Paper','02 Soil','03 Surface','04 Plants','05 Leaders','06 Results','07 Type'))
        self.d=d;self.en=en;self.runs=d['runs'];self.rows=d['all_runs'];self.a=d['picks'][1];self.b=d['picks'][2]
        self.title=self.t('雨水花园的九种构造','Nine rain garden sections')
        self.r(0,0,1680,1188,BASE,g=1)
    def t(self,cn,en):return en if self.en else cn
    def place(self,x,y,s,size=16,c=PINE,bold=False,anchor='start',limit=0):
        s=_clean(str(s))
        if not s:return
        if limit:size=min(size,round((limit-2)*size/_width(s,size,bold),2))
        if size<11:raise ValueError('图面字段过长 / Long label: '+s[:28])
        self.text(x,y,s,size,c,bold,anchor)
    def rule(self,l,r,y,c=LIGHT,w=1):self.line([(l,y),(r,y)],c,w)
    def head(self):
        d=self.d;w=self.place;t=self.t;i=d['info']
        self.r(52,39,7,16,RUST)
        w(69,54,'FLOWLINE / '+t('构造比选','SECTION STUDY'),16,JADE,True)
        w(52,111,self.title,43,DARK,True,limit=720)
        w(800,54,t('方案 ','Option ')+f"{d['option']:02}"+' / '+t('分区 ','Parcel ')+d['zone'],16,PINE,True,limit=420)
        w(1628,54,'A3 / '+d['source'][:12],15,MID,True,'end')
        for x,label,v in [(800,t('花园合计','Garden area'),fmt(i['garden_m2'],2)+' m²'),
          (1076,t('原降雨总量','Rain depth'),fmt(self.runs[0]['rain_mm'])+' mm'),
          (1353,t('硬地径流接入比例','Routed share'),fmt(i['original_pct'],5)+'%')]:
            w(x,93,v,27,JADE,True,limit=256);w(x,117,label,15,MID)
        self.rule(52,1628,137,PINE,1.5)
        w(52,174,'01',20,RUST,True)
        w(94,174,t('A 案构造分解','Section A · Exploded view'),21,PINE,True)
        w(740,174,t('单元数 ','Units ')+str(i['unit_count'])+' / A '+f'{self.a+1:02}',16,MID,True,'end')
        self.rule(52,740,190)
        section_axo.draw(self,52,196,690,568,d,self.en)
        self.line([(768,159),(768,764)],LIGHT,1)
    def matrix(self):
        d=self.d;w=self.place;t=self.t;rank=d['rank'];rows=self.rows
        w(800,174,'02',20,RUST,True)
        w(841,174,t('相同面积与接水比例','Same area and routing share'),21,PINE,True)
        w(1628,174,(t('入围 ','Eligible ') if any(r.get('flooded')for r in self.rows) else t('通过 ','Pass '))+str(len(rank['valid']))+' / 9',17,JADE if rank['valid']else RUST,True,'end')
        self.rule(800,1628,190)
        w(800,218,t('花园表面出流 / m³','Garden surface outflow / m³'),16,PINE,True)
        w(1628,218,t('表层蓄水高度向右增加，土层向下加厚','Surface depth increases right, soil depth increases down'),14,MID,False,'end',439)
        w(800,259,t('土层','Soil'),16,MID,True)
        for h in range(3):
            w(1010+h*247,259,small(rows[h]['height_mm'])+' mm',17,BLUE,True,'middle',204)
        v=[r['surface_m3']for r in rows];lo=min(v);hi=max(v)
        for i,r in enumerate(rows):
            k,j=divmod(i,3)
            x,y=892+247*j,275+114*k
            if j==0:w(800,y+56,small(r['soil_mm'])+' mm',16,RUST,True,limit=86)
            value=r['surface_m3']
            color=tone((value-lo)/(hi-lo) if hi>lo else .2)
            fail=rank['flags'][i]
            ref=(i==4)
            ink=RUST if fail else PINE
            self.r(x,y,236,104,'#eee9de'if fail else color,
                   RUST if fail else JADE if i==self.a else MID if i in (4,self.b)else None,3 if i==self.a else 1)
            letter=t('基准','Base') if ref else 'A' if i==self.a else 'B' if i==self.b else ''
            w(x+14,y+25,f'{i+1:02}'+(' / '+letter if letter else ''),15,ink,True)
            if fail:w(x+222,y+25,t('未通过','Excluded'),14,RUST,True,'end')
            elif i in rank['front']:
                self.poly([(x+212,y+12),(x+219,y+19),(x+212,y+26),(x+205,y+19)],JADE,g=6)
            w(x+118,y+66,fmt(value),28,ink,True,'middle',211)
            self.rule(x+19,x+217,y+86,'#fffdf5',4)
            if value>0:self.rule(x+19,x+19+198*value/hi,y+86,ink,4)
        w(800,640,t('深色表示表面出流量较大。','Darker cells have more surface outflow.'),15,MID,limit=340)
        w(1628,640,t('菱形标出表出、全场峰值、总高三项取舍中的非支配构造。','Diamonds mark trade-offs in outflow, peak and combined depth.'),14,MID,False,'end',474)
        self.rule(800,1628,657)
        lim=rank['limits']
        w(800,684,t('筛选上限','Limits'),16,PINE,True)
        unit=[' m³',' L/s',' mm']
        for i,(cn,en)in enumerate((('花园表出','Outflow'),('全场峰值','Site peak'),('两层总高','Combined'))):
            val=t('不限','Open') if lim[i]is None else small(lim[i])+unit[i]
            w(922+238*i,684,t(cn,en)+' / '+val,15,MID,limit=222)
        def delta(x,z):
            return ('+'if x-z>=.0005 else '')+fmt(x-z)
        base,a,b=self.runs
        summary= t('A 相对基准','A vs base')+'    '+t('表面出流 ','Outflow ')+delta(a['surface_m3'],base['surface_m3'])+' m³     /     '+t('全场峰值 ','Peak ')+delta(a['peak_lps'],base['peak_lps'])+' L/s'
        self.r(800,705,828,55,PALE)
        w(820,740,summary,19,JADE,True,limit=785)
    def table(self):
        w=self.place;t=self.t;d=self.d
        self.rule(52,1628,784,PINE,1.5)
        w(52,818,'03',20,RUST,True);w(94,818,t('同一场雨 · 花园与全场','Same storm · Garden and site'),21,PINE,True)
        w(1628,817,t('净增储水 = 末存 − 初存，初存可随土层厚度改变。','Storage gain = final − initial. Initial storage can change with soil depth.'),16,MID,False,'end',932)
        headers=[(52,t('构造','Section'),112),(375,t('表层 + 土层 / mm','Surface + soil / mm'),192),
          (548,t('进水 / m³','Inflow / m³'),152),(702,t('表出 / m³','Outflow / m³'),145),
          (852,t('初存 / m³','Initial / m³'),137),(1000,t('末存 / m³','Final / m³'),137),
          (1178,t('净增 / m³','Gain / m³'),162),(1414,t('全场峰值 / L/s','Site peak / L/s'),218),
          (1628,t('全场径流 / m³','Site runoff / m³'),203)]
        for j,(x,label,space)in enumerate(headers):w(x,853,label,15,MID,True,'end' if j else 'start',space)
        self.rule(52,1628,865)
        for idx,r in enumerate(self.runs):
            y=893+40*idx
            if idx==1:self.r(41,y-26,1598,39,PALE)
            k=d['picks'][idx]
            name=[t('基准','Base'),'A','B'][idx]+f' / {k+1:02}'
            vals=[name,small(r['height_mm'])+' + '+small(r['soil_mm'])]+[fmt(r[key],0 if key=='runoff_m3' and float(d['resolution_m3']).is_integer() and d['resolution_m3']>=1 else 3) for key in ('inflow_m3','surface_m3','initial_m3','storage_m3','retained_m3','peak_lps','runoff_m3')]
            for j,((x,_,space),v)in enumerate(zip(headers,vals)):
                color=RUST if j==0 and d['rank']['flags'][k]else JADE if idx==1 else PINE
                w(x,y,v,19,color,j in (0,6) or idx==1,'end' if j else 'start',space)
            self.rule(52,1628,y+13)
        self.foot()
    def foot(self):
        w=self.place;t=self.t;d=self.d;rank=d['rank']
        a=self.runs[1]
        warn=[]
        if not rank['valid']:warn.append(t('没有合格构造','No eligible cases'))
        elif rank['flags'][self.a]:warn.append(t('A 案未过筛选','A excluded'))
        if not a['routing']:warn.append(t('未评估管网','Routing off'))
        if any(r['worse']for r in self.rows):warn.append(t('有溢流风险加重的构造','Flood check failed for some cases'))
        elif a.get('flooded'):warn.append(t('A 案仍有节点溢流，查全程报告','A still floods. Check full report.'))
        elif any(r.get('flooded')for r in self.rows):warn.append(t('部分构造有节点溢流','Flooded nodes in some cases'))
        uc=max(r['unconverged_pct'] or 0 for r in self.rows)
        if uc:warn.append(t('未收敛步最高 ','Unconv. up to ')+fmt(uc,2)+'%')
        w(52,1023,t('表层理论空间','Surface capacity')+' / A '+fmt(a['capacity_m3'])+' m³',18,PINE,True,limit=630)
        w(52,1058,t('按面积 × 蓄水高度 × 可用体积占比估算。实际储水还与入渗和出流有关。','Area × storage depth × free fraction. Actual storage depends on water fluxes.'),15,MID,limit=670)
        line=d.get('line')
        caution=t('需补核来水路径、入口和安全溢流。','Check flow path, inlet and overflow.')
        if line and line.get('excluded'):caution=t('探查线穿越禁改区，请另核路径。','Probe crosses an exclusion. Check the route.')
        elif line and line['rise_m']>0:caution=t('原地面探查线有回升，先核入口。','Probe rises. Verify inlet levels.')
        w(52,1091,caution,16,RUST,True,limit=650)
        w(800,1023,' / '.join(warn) or t('仅限本场试算，详见核查记录。','Single storm. Review the model checks.'),18,RUST if warn else PINE,True,limit=828)
        interval=small(d['step_s'])+' s';gran=small(d['resolution_m3'])+' m³'
        unit=d['info']['garden_m2']*(.000254 if d['info']['flow_units']in ('CFS','GPM','MGD')else .00001)
        w(800,1058,t('峰值取保存点，每 ','Peak sampling ')+interval+t(' 一次。径流报告分度 ',' / Runoff reporting step ')+gran+t('，花园约 ',' / Garden ≈ ')+f'{unit:.4g} m³',15,MID,limit=828)
        w(800,1091,t('本区全部单元同时调整。只比本轮九案，不推断实际积水或工程安全。','All units here change together. Nine cases only. No flood depth or safety inferred.'),15,MID,limit=828)
        self.rule(52,1628,1117)
        w(52,1151,t('构造参数示意 · 另核竖向、排空与地质条件','Concept only · Verify grading, drain time and soil conditions'),15,MID,True,limit=730)
        w(1628,1151,'SWMM 5.1.010 / '+t('构造 A 输入 ','Input A ')+a['input_sha256'][:16],15,PINE,True,'end')
    def render(self):
        self.head();self.matrix();self.table()
        return self

def draw(doc,en=False):
    return Plate(doc,en).render()

def write(folder,doc,en=False):
    p=draw(doc,en)
    dest=Path(folder)
    names=['Section.'+ext for ext in ('svg','pdf','png','psd')]
    if any((dest/f).exists() or (dest/f).is_symlink()for f in names):raise FileExistsError('已有同名图纸 / File exists')
    (dest/names[0]).write_text(p.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
    pdf_book(dest/names[1],[p])
    with p.pixels(150)as img:img.save(dest/names[2],dpi=(150,150))
    save_editable_psd(dest/names[3],p,150)
    return names
