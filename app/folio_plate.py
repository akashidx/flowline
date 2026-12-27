"""One decision, three scales. Original SWMM values and site geometry only."""
import math
from collections import OrderedDict
from datetime import datetime
from sheet import Sheet
from section_plate import fmt,small
from change_plate import _width,_clean
from folio_map import view,PAPER,PINE,JADE,RUST,BLUE,FADE
import section_axo
LIN='#afc5ba';MILK='#e7efe7';INK='#0a3233'
def value(x,dec=3):
    s=fmt(x,dec)
    return f'{x:.4g}' if len(s)>11 and x is not None else s
def signed(v,dec=3):return ('+'if v>0 else '')+value(v,dec)
def safe_name(v):
    s=_clean(str(v)).strip()
    return s if len(s)<=17 else s[:13]+'…'
def badge(n):return f'{n+1:02}'
def reason(section,en):
    rank=section['rank']
    failures=rank['flags'][section['selected']]
    if not failures:return ''
    items=[]
    for i,(k,cn,us,u) in enumerate([('surface_m3','表出','outflow',' m³'),('peak_lps','峰值','peak',' L/s'),('section_mm','厚度','depth',' mm')]):
        if k in failures:items.append((us if en else cn)+' > '+str(rank['limits'][i])+u)
    if 'risk'in failures:items.append('flooding worsens'if en else'溢流加重')
    return ('A excluded · ' if en else 'A 未通过筛选 · ')+' · '.join(items)

class Board(Sheet):
    def __init__(self,packet,en=False):
        self.groups=OrderedDict((k,[])for k in ['01 Paper','02 Terrain','03 Planting','04 Survey','05 Assembly','06 Impact','07 Type'])
        self.en=en
        self.packet=packet
        self.s=packet['section'];self.g=packet['ground'];self.p=packet['plan']
        self.base,self.a,self.b=self.s['runs']
        self.info=self.s['info'];self.zone=safe_name(self.s['zone'])
        self.title=self.t('一座花园，三种尺度','One garden at three scales')
        self.flag=bool(self.s['rank']['flags'][self.s['selected']])
        self.r(0,0,1680,1188,PAPER,g=1)
    def t(self,zh,en):return en if self.en else zh
    def put(self,x,y,s,size=15,ink=PINE,bold=False,align='start',maxw=None):
        s=_clean(str(s))
        if not s:return
        if maxw:size=min(size,round((maxw-1)*size/_width(s,size,bold),2))
        if size<10:raise ValueError('字段过长，请缩短分区名 / Long label: '+s[:48])
        self.text(x,y,s,size,ink,bold,align)
    def rule(self,x,r,y,c=LIN,sw=1):self.line([(x,y),(r,y)],c,sw,6)
    def chapter(self,x,y,i,zh,en,limit=340):
        self.put(x,y,f'{i:02}',19,RUST,True)
        self.put(x+39,y,self.t(zh,en),20,INK,True,maxw=limit-44)
    def key(self,x,y,text,color):
        self.r(x,y-10,10,10,color,g=6)
        self.put(x+18,y,text,13,FADE,True,maxw=145)
    def header(self):
        w=self.put;t=self.t;a=self.a
        self.r(42,32,8,15,RUST,g=6)
        w(60,46,'FLOWLINE   /   '+t('景观水文设计研究','LANDSCAPE HYDROLOGY'),15,JADE,True)
        w(42,108,self.title,49,INK,True,maxw=633)
        w(42,137,t('从全场布置，到原地面，再到花园的两层构造。','Site layout, existing ground and the two layers of a rain garden.'),15,FADE,False,maxw=613)
        w(695,47,t('方案 ','Option ')+f"{self.s['option']:02}"+'     /     '+t('分区 ','Parcel ')+self.zone+'     /     '+t('分块 ','Piece ')+str(self.s['part'])+'     /     A '+badge(self.s['selected']),16,PINE,True,maxw=630)
        w(1638,47,t('原降雨单场  /  概念设计','SINGLE EVENT  /  CONCEPT'),14,RUST,True,'end',293)
        for x,limit,zh,en,num,unit in [
          (695,281,'全场改造面积','Site interventions',value(sum(b['area_m2']for b in self.p['blocks']),2),'m²'),
          (995,295,'本区花园合计','Gardens in parcel',value(self.info['garden_m2'],2),'m²'),
          (1305,334,'本场降雨总量','Event rainfall',value(a['rain_mm']),'mm')]:
            self.rule(x,x+limit,63)
            w(x,106,num+' '+unit,34,JADE,True,maxw=limit-6)
            w(x,136,t(zh,en),15,FADE,True)
        self.rule(42,1638,156,PINE,1.6)
    def site(self):
        p=self.p;w=self.put;t=self.t;g=self.g
        self.chapter(42,194,1,'全场落位','Site placement')
        w(401,194,t('分区 ','Parcel ')+self.zone,14,JADE,True,'end',130)
        view(self,p,42,221,360,262)
        self.key(43,513,t('雨水花园','Rain gardens'),JADE)
        if any(i['method']=='deseal'for i in p['blocks']):self.key(225,513,t('去硬化','Depaving'),RUST)
        self.circle(48,533,5,PAPER,JADE,1.7,g=6)
        self.put(61,538,t('大圈为所选分块','Large ring · focus'),13,FADE,True)
        if p['protected'] or p['exclusions']:
            self.key(225,538,t('禁改或保护','Protected areas'),'#965c83')
            self.line([(225,538),(235,528)],PAPER,1.6,6)
        self.rule(42,402,560)
        w(42,593,t('分块与模型','Footprint & model'),17,INK,True)
        for j,(cn,en,v) in enumerate([
          ('所选分块','Selected piece',value(g['piece_m2'],2)+' m²'),
          ('本区分块 / 模型单元','Pieces / model units',str(self.s['parts'])+' / '+str(self.info['unit_count'])),
          ('硬地径流接入比例','Impervious runoff sent',value(self.a['pct'],5)+'%'),
          ('等效接水面积','Equivalent catchment',value(self.a['equivalent_m2'],2)+' m²')]):
            y=624+j*29
            w(42,y,t(cn,en),14,FADE,maxw=194)
            w(402,y,v,16,JADE if j>=2 else PINE,True,'end',150)
        w(42,742,t('圆圈仅定位。按实际排水条件核实接入比例。','Rings locate only. Verify the routed share.'),13,FADE,maxw=360)
    def land(self):
        self.chapter(436,194,2,'原地面与花园','Ground & garden')
        g=self.g
        if g.get('relief') and g.get('triangles'):
            import folio_land
            details=folio_land.draw(self,g,436,218,732,526,self.en)
        else:details={'drawn':False,'method':'no-terrain','exaggeration':None}
        self.land_info=details
        if not details['drawn']:
            from folio_map import detail
            view(self,self.p,437,222,451,460,True)
            detail(self,self.p,899,222,267,315)
            self.put(438,714,self.t('局部放大   /   水平投影','Parcel detail   /   XY plan'),16,JADE,True)
            self.put(438,739,self.t('缺少可用的原地面。图示仅表示位置，不判断坡向和进水。','No usable terrain. Placement only. Slope and inlet conditions remain unknown.'),15,RUST,True,maxw=720)
        self.put(1166,194,self.t('地形切块','Terrain study')if details['drawn']else self.t('平面定位','Plan only'),14,FADE,True,'end')
    def assembly(self):
        s=self.s;w=self.put;t=self.t
        self.chapter(1196,194,3,'花园构造','Section study')
        w(1638,194,'A '+badge(s['selected']),16,JADE,True,'end')
        # Move the component drawing onto its own PSD group without reordering labels.
        child=Sheet('A')
        section_axo.draw(child,1192,210,451,368,s,self.en)
        for g,ops in enumerate(child.groups.values(),1):
            if g>1:list(self.groups.values())[6 if g==7 else 4].extend(ops)
        self.rule(1196,1638,593)
        w(1196,624,t('本区花园表面出流','Parcel garden surface outflow'),16,INK,True)
        items=self.s['runs']
        hi=max(a['surface_m3'] for a in items)
        for j,(tag,item,col)in enumerate(zip([t('接水基准','Inflow base'),'A','B'],items,[BLUE,JADE,'#9c7958'])):
            y=654+31*j
            w(1196,y,tag+'  '+badge(s['picks'][j]),14,col,True,maxw=119)
            self.r(1321,y-10,175,9,MILK,g=6)
            amt=item['surface_m3']
            if hi>0 and amt>0:self.r(1321,y-10,175*amt/hi,9,col,g=6)
            w(1638,y,value(amt)+' m³',15,col,True,'end',134)
        w(1196,743,t('接入比例与面积相同，仅改变本区花园的层厚及围蓄高度。','Same inflow and area. Only soil and storage depths vary.'),13,FADE,maxw=440)
    def profile(self):
        g=self.g;w=self.put;t=self.t;line=g.get('line')
        if line and self.land_info['drawn']:
            self.chapter(42,808,4,'沿线查入口','Check the inlet')
            pts=line['points']
            w(402,808,t('原地面','Existing ground'),13,FADE,True,'end')
            length=line['length_m']
            low=min(p[1] for p in pts);high=max(p[1] for p in pts)
            den=max(high-low,.01)
            x=lambda p:52+337*p[0]/length
            y=lambda p:920-(p[1]-(low+high)*.5)*90/den
            path=[(x(p),y(p))for p in pts]
            self.r(42,851,360,140,'#edf1e9',g=1)
            self.poly([(52,991),*path,(389,991)],'#d0e3d7',g=2)
            for a,b in zip(path,path[1:]):
                self.line([a,b],RUST if b[1]<a[1]-1.e-7 else JADE,2.3,g=6)
            for j,side,align in [(0,'A','start'),(-1,'B','end')]:
                px,py=path[j]
                self.circle(px,py,5,JADE,PAPER,1.5,g=6)
                self.line([(px,856),(px,py-5)],'#809b90',.9,g=6)
                w(px,844,side+'  '+value(pts[j][1])+' m',14,PINE,True,align,158)
            w(42,1018,t('探查长度 ','Length ')+value(length,2)+' m',14,FADE,True,maxw=163)
            w(402,1018,t('最大回升 ','Max rise ')+value(line['rise_m'])+' m',14,RUST if line['rise_m'] else JADE,True,'end',179)
            exag=90*length/(337*den)
            w(42,1044,t('垂向 ×','Vertical ×')+f'{exag:.3g}'+t('  /  探查线不能认作进水线路。','  /  Probe only. Check the flow path.'),13,FADE,maxw=355)
        else:
            self.chapter(42,808,4,'先确认来水','Verify the inflow')
            w(42,845,t('同一花园，改接水比例','Vary the routed share'),15,JADE,True)
            for j,v in enumerate(self.packet['inflow']['runs']):
                y=888+39*j
                self.rule(42,402,y+9)
                w(42,y,value(v['pct'],5)+'%',16,PINE,True,maxw=145)
                w(402,y,value(v['surface_m3'])+' m³',16,PINE,True,'end',165)
            w(42,1004,t('上表为原构造的花园表出量。','Surface outflow at original layer depths.'),14,FADE,maxw=350)
            w(42,1036,t('回到接水试算定位入口，核实原地面与路缘开口。','Check existing grades and curb openings in Inflow.'),14,RUST,True,maxw=354)
    def runoff(self):
        t=self.t;w=self.put
        self.chapter(436,808,5,'全场径流过程','Site runoff')
        w(1009,808,'L/s',14,FADE,True,'end')
        series=[r['series']for r in self.s['runs']]
        clock=self.p['timing']
        keys=[p[0] for p in series[0]]
        if len(keys)<2 or any([p[0] for p in rr]!=keys for rr in series[1:]):raise ValueError('三个结果的保存时刻不一致 / Different saved times')
        lo=min(0,min(v for r in series for i,v in r))
        hi=max(1.e-8,max(v for r in series for i,v in r))
        x=lambda k:514+493*(k-keys[0])/(keys[-1]-keys[0])
        y=lambda v:967-99*(v-lo)/(hi-lo)
        for x0,tag,col,r in [(440,t('05 接水','05 Base'),BLUE,self.base),(654,'A  '+badge(self.s['selected']),JADE,self.a),(832,'B  '+badge(self.s['picks'][2]),'#9c7958',self.b)]:
            self.key(x0,840,tag+'   '+value(r['peak_lps']),col)
        for z in (lo,(lo+hi)/2,hi):
            self.rule(514,1007,y(z),LIN,.7)
            w(502,y(z)+4,value(z,1),12,FADE,False,'end',68)
        def path(j):return [(x(k),y(v))for k,v in series[j]]
        self.poly([(514,y(0)),*path(1),(1007,y(0))],'#d1e5db',g=2)
        for j,c,sw in [(2,'#9c7958',4.2),(0,BLUE,2.8),(1,JADE,1.65)]:
            self.line(path(j),c,sw,g=6)
        w(514,990,clock['first'].replace('T',' '),13,FADE,False,'start',218)
        w(1007,990,clock['last'].replace('T',' '),13,FADE,False,'end',218)
        diff=[v-a for (_,v),(_,a)in zip(series[1],series[0])]
        w(436,1019,t('同刻 A 减 05   ','A minus 05   ')+signed(min(diff))+' … '+signed(max(diff))+' L/s',14,PINE,True,maxw=294)
        scale=max(abs(min(diff)),abs(max(diff)),1.e-12)
        self.rule(743,1007,1015,FADE,.75)
        for k,d in zip(keys,diff):
            xt=743+264*(k-keys[0])/(keys[-1]-keys[0])
            if d:self.line([(xt,1015),(xt,1015-14*d/scale)],RUST if d>0 else JADE,min(3,200/len(keys)),g=6)
        sub=clock['n']>len(keys)
        tag=t('抽取关键时刻','Key samples shown')if sub else t('全部保存点','All saved points')
        w(436,1044,tag+f" {len(keys)}/{clock['n']}"+t('  /  原保存间隔 ','  /  Saved every ')+str(clock['step_s'])+t(' 秒。图例数值为各自保存峰值。',' s. Legend shows saved peaks.'),13,FADE,maxw=568)
    def table(self):
        t=self.t;w=self.put
        self.chapter(1040,808,6,'四步拆开看','Four different inputs')
        w(1638,808,t('同一场雨','Same event'),14,FADE,True,'end')
        for x,sj in [(1040,t('全场模型','Site model')),(1432,t('保存峰值 L/s','Saved peak L/s')),(1638,t('径流总量 m³','Runoff m³'))]:
            w(x,842,sj,14,FADE,True,'start'if x==1040 else'end')
        p=self.p;d=self.s
        self.rule(1040,1638,853)
        rows=[(t('现状','Existing'),p['baseline']['peak_lps'],p['baseline']['volume_m3']),
          (t('自动方案','Shortlist')+' '+f"{d['option']:02}",p['design']['peak_lps'],p['design']['volume_m3']),
          (t('选定接水档 05','Inflow base 05'),self.base['peak_lps'],self.base['runoff_m3']),
          (t('构造 A ','Section A ')+badge(d['selected']),self.a['peak_lps'],self.a['runoff_m3'])]
        for j,(label,rate,vol) in enumerate(rows):
            y=880+32*j;col=JADE if j==3 else BLUE if j==2 else PINE
            if j==3:self.r(1036,y-21,607,30,MILK,g=1)
            w(1040,y,label,16,col,True,maxw=216)
            w(1432,y,value(rate),17,col,True,'end',160)
            w(1638,y,value(vol,0 if d['resolution_m3']>=1 else 3),17,col,True,'end',175)
            self.rule(1040,1638,y+8)
        w(1040,1019,t('A 对接水基准  /  保存峰值变化 ','A vs 05   /   Saved peak change   ')+signed(self.a['peak_lps']-self.base['peak_lps'])+' L/s',15,JADE,True,maxw=595)
        w(1040,1044,t('全场报告分度约 ','Runoff resolution ≈ ')+f"{d['resolution_m3']:.3g}"+t(' m³。仅末两行可单独比较构造。',' m³. Only the final pair isolates layer changes.'),13,FADE,maxw=595)
    def footer(self):
        a=self.a;t=self.t;g=self.g;w=self.put
        self.rule(42,1638,1064,PINE,1.6)
        notes=[];route=g.get('line')
        if self.flag:notes.append(reason(self.s,self.en))
        if not a['routing']:notes.append(t('未检验管网','Routing off'))
        elif a.get('flooded'):notes.append(t('A 案有节点溢流，查全程报告','Flooding in A. Check full report'))
        elif any(r.get('flooded')for r in self.s['runs']):notes.append(t('有构造出现节点溢流','Some cases flood'))
        if route and route.get('excluded'):notes.append(t('探查线穿禁改区','Exclusion crossed'))
        if not route:notes.append(t('尚未核实地形剖线','Ground profile missing'))
        elif route.get('rise_m',0)>0:notes.append(t('原地面有回升，需核实入口','Ground rises. Check inlet'))
        uc=max(r['unconverged_pct']or 0 for r in self.s['runs'])
        if uc:notes.append(t('未收敛步最高 ','Unconverged steps up to ')+value(uc,2)+'%')
        self.notes=notes
        w(42,1099,t('设计复核','REVIEW'),15,RUST,True)
        w(153,1099,'   /   '.join(notes)or t('仍需核查入口、地质、排空与溢流条件。','Verify inlet, soil, drainage time and overflow.'),16,RUST,True,maxw=1429)
        w(42,1131,t('现状、自动方案和接水档包含不同设计调整。示意植物与剖面不用于定量，结果不代表真实积水范围。','Different design assumptions apply. Planting and sections are illustrative. This is not a flood extent map.'),13,FADE,maxw=943)
        w(1638,1131,'SWMM 5.1.010   /   A '+a['input_sha256'][:16]+'   /   05 '+self.base['input_sha256'][:16],13,PINE,True,'end',609)
        self.rule(42,1638,1150)
    def render(self):
        self.header();self.site();self.land();self.assembly()
        self.rule(42,1638,768,PINE,1.45)
        self.profile();self.runoff();self.table();self.footer()
        return self
def draw(packet,en=False):return Board(packet,en).render()
