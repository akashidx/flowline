"""Two printable A4 pages for a verified, synthetic Flowline.yard/1 export."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import math
import os
import re

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


# Fixed comparison, computed in SWMM 5.1.010 on the exact 60 min, 40 m² teaching inputs.
# Columns are FromImp, RG inflow volume, RG overflow volume, saved outfall peak, outfall volume.
_EXAMPLE = (
    (0, 1.2, 0., 3.609624147415161, 11.304068532286564),
    (50, 6.4556, 0., 2.1096153259277344, 6.0485966659329735),
    (100, 11.7108, 3.92, 3.5100502967834473, 4.713247840193188),
)
_W, _H = A4
_L, _R = 38, _W-38
_CW = _R-_L
_INK = '#17374A'
_TEA = '#00756D'
_SEA = '#DEEFEB'
_OLIVE = '#AECF97'
_TAN = '#E38036'
_PALE = '#F1F5F6'
_LINE = '#CFDDE0'
_GRAY = '#465F6D'
_OLD = '#57718D'
_LIGHT = '#FFFFFF'


def _check(ok):
    if not ok:
        raise ValueError('请用完整的院子实算结果生成附页 / Use a complete courtyard result')


def _fonts(en):
    # Read locally installed fonts. Only permit a subset inside this document.
    root = Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'
    families = [('segoeui.ttf','segoeuib.ttf'),('arial.ttf','arialbd.ttf')] if en else []
    families += [('msyh.ttc','msyhbd.ttc'),('msyh.ttc','msyh.ttc'),('simsun.ttc','simsun.ttc')]
    for regular,bold in families:
        names = []
        for file in (regular,bold):
            name='Yard66_'+file.replace('.','_')
            if name not in pdfmetrics.getRegisteredFontNames():
                if not (root/file).is_file():
                    break
                try:
                    font=TTFont(name,str(root/file))
                    os2=font.face.get_table('OS/2')
                    if (len(os2)<10 or int.from_bytes(os2[8:10],'big') not in (0,4,8)
                            or font.face._full_font):
                        break
                    pdfmetrics.registerFont(font)
                except (OSError,ValueError):
                    break
            names.append(name)
        if len(names)==2:
            return names
    if en:
        return ('Helvetica','Helvetica-Bold')
    raise ValueError('未找到允许文档嵌入的中文字体 / A local embeddable Chinese font is needed')


def _validate(d):
    _check(d['schema']=='Flowline.yard/1' and d['engine']=='5.1.010')
    m,a,c,x,y = (d[k] for k in ('minutes','area','capture','x','y'))
    _check(m in (15,30,60,120) and a in (10,20,40,60,80) and c in (0,25,50,75,100)
           and 5<=x<=25-a/10+1e-8 and 0<=y<=10 and d['step_s']==5
           and d['n']==12*(m+240) and d['rain_mm']==30 and d['intensity_mm_h']*m==1800)
    for scenario,foot,pct in [('current',0,0),('design',a,c)]:
        r=d[scenario]
        q=r['series']
        _check(len(q)==d['n'] and all(math.isfinite(v) and v>=0 for v in q)
               and r['peak_lps']==max(q)>0 and r['peak_s']==5*(q.index(max(q))+1)
               and abs(r['volume_m3']-(math.fsum(q)-q[-1]/2)*.005)<1e-6
               and abs(r['imperv_pct']-100*(400-foot)/(500-foot))<1e-7
               and r['garden_m2']==foot and r['capture_pct']==pct
               and r['rain_mm']==30 and r['evap_m3']==0 and abs(r['initial_m3']-foot*.045)<1e-7
               and abs(r['storage_change_m3']-r['final_m3']+r['initial_m3'])<1e-7
               and abs(r['volume_m3']-r['runoff_m3'])<=.005
               and abs(15-r['storage_change_m3']-r['infil_m3']-r['runoff_m3'])<=.002)
    r=d['design']
    lid=r['lid']
    _check(abs(r['captured_m2']-(400-a)*c/100)<1e-6 and abs(lid['direct_m3']-a*.03)<1e-6
           and abs(lid['paving_inflow_m3']+lid['direct_m3']-lid['inflow_m3'])<1e-6
           and abs(lid['inflow_mm']*a/1000-lid['inflow_m3'])<1e-6)
    for pct,arrival,overflow,peak,v in _EXAMPLE:
        if (m,a,c)==(60,40,pct):
            _check(all(abs(old-new)<.00049 for old,new in zip(
                (arrival,overflow,peak,v),(lid['inflow_m3'],lid['surface_m3'],r['peak_lps'],r['volume_m3']))))


class _Page:
    def __init__(self,c,en,data):
        self.c=c
        self.en=en
        self.fonts=_fonts(en)
        self.data=data

    def tr(self,zh,en):
        return en if self.en else zh

    def box(self,x,y,w,h,color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x,_H-y-h,w,h,stroke=0,fill=1)

    def line(self,x1,y1,x2,y2,color=_LINE,w=.6):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(w)
        self.c.line(x1,_H-y1,x2,_H-y2)

    def dot(self,x,y,r,color):
        self.c.setFillColor(HexColor(color))
        self.c.circle(x,_H-y,r,fill=1,stroke=0)

    def text(self,x,y,s,size=10,b=False,col=_INK,align='left',width=None):
        font=self.fonts[int(b)]
        sw=pdfmetrics.stringWidth(s,font,size)
        if width is not None and sw>width:
            factor=width/sw
            _check(factor>.87)
            size*=factor
            sw=width
        start=x-{'left':0,'right':sw,'mid':sw/2}[align]
        _check(start>5 and start+sw<_W-5 and 8<y<_H-8)
        self.c.setFont(font,size)
        self.c.setFillColor(HexColor(col))
        self.c.drawString(start,_H-y,s)

    def lines(self,x,y,w,h,s,size=10,leading=15,col=_INK):
        # Keep decimals, units, field names and closing punctuation together.
        tokens=(s.split(' ') if self.en else re.findall(
            r'[A-Za-z0-9_./%\[\]²³+-]+(?: (?:m²|m³|mm|L/s|m|s)\b)?|.',s))
        buf=''
        for part in tokens:
            candidate=buf+(' ' if self.en and buf else '')+part
            if (pdfmetrics.stringWidth(candidate,self.fonts[0],size)>w and buf
                    and part not in ('。','，','、','）','？','！')):
                self.text(x,y,buf.strip(),size,col=col,width=w)
                y+=leading
                h-=leading
                _check(h>=0)
                buf=part.lstrip()
            else:
                buf=candidate
        if buf.strip():
            self.text(x,y,buf.strip(),size,col=col,width=w)

    def top(self,page,title,subtitle):
        c=self.c
        key=f'yard{page}'
        c.bookmarkPage(key)
        c.addOutlineEntry(title,key)
        for i,h in enumerate((6,13,9,4)):
            self.box(_L+5*i,42-h,3,h,(_TAN if i==1 else _TEA))
        self.text(_L+25,42,'FLOWLINE',11,True,_TEA)
        self.text(_L+102,42,self.tr('院子实算    /    随行练习','COURTYARD    /    FIELD NOTES'),9,True,_GRAY)
        self.text(_R,42,f'0{page}   /   02',10,True,_TEA,'right')
        self.line(_L,55,_R,55)
        self.text(_L,88,title,23,True,width=_CW)
        self.text(_L,109,subtitle,10.3,col=_GRAY,width=_CW)
        self.line(_L,794,_R,794)
        self.text(_L,811,self.tr('教学场景   /   合成降雨   /   自由排口，无管网',
                                 'Teaching model   /   Synthetic storm   /   One free outfall, no pipes'),8.6,col=_GRAY)
        self.text(_R,811,'SWMM 5.1.010',8.6,True,_TEA,'right')

    def section(self,y,num,title,file):
        self.text(_L,y,num,11,True,_TEA)
        self.text(_L+26,y,title,13,True,width=_CW-210)
        self.text(_R,y,file,9.6,True,_TEA,'right',180)
        self.line(_L,y+9,_R,y+9)

    def fields(self,y,row,labels,widths,accent):
        self.box(_L,y,_CW,46,_PALE)
        x=_L
        for i,(field,label,width) in enumerate(zip(row,labels,widths)):
            if i in accent:
                self.box(x,y,width,46,_SEA)
            color=_TEA if i in accent else _INK
            self.text(x+width/2,y+15,label,8.5,False,_GRAY,'mid',width-5)
            self.text(x+width/2,y+34,field,10.5,True,color,'mid',width-7)
            x+=width

    def plan(self):
        d=self.data
        t=self.tr
        x0,y0,k=55,143,7.35
        w,h=25*k,20*k
        self.box(x0,y0,w,h,'#E3E8EA')
        for i in range(6,25,2):
            self.line(x0+k*i,y0,x0+k*i,y0+h,'#F8FAFA',.6)
        for j in range(2,20,2):
            self.line(x0+5*k,y0+k*j,x0+w,y0+k*j,'#F8FAFA',.6)
        self.box(x0,y0,5*k,h,_OLIVE)
        for j in range(5):
            for i in range(2):
                self.dot(x0+(1.25+2.5*i)*k,y0+(1.75+4*j)*k,5.2,'#8DB17B')
                self.dot(x0+(1.05+2.5*i)*k,y0+(1.53+4*j)*k,4.3,'#9BC08B')
        gx=x0+d['x']*k
        gy=y0+h-d['y']*k
        gw=k*d['area']/10
        self.box(gx,gy-10*k,gw,10*k,_TEA)
        self.box(gx+1.1,gy-10*k+1.1,gw-2.2,10*k-2.2,'#3AA092')
        for i in range(d['area']//10):
            for j in range(6):
                self.dot(gx+k*(i+.5),gy-k*(j*1.5+1.25),1.25,'#B5D9B8')
        self.dot(gx,gy,3.8,_LIGHT)
        self.dot(gx,gy,2.5,_TAN)
        self.line(x0,y0+h,x0+w,y0+h,_OLD,.75)
        self.text(x0+w/2,135,'25 m',9,True,_GRAY,'mid')
        self.text(x0-1,y0+h+14,'(0, 0)',8.3,col=_GRAY)
        self.text(x0+w/2+5,y0+h+15,t('南   1%','S   1%'),8.5,True,_TEA)
        self.line(x0+w/2,y0+h+4,x0+w/2,y0+h+16,_TEA,1.2)
        for s in (-1,1):
            self.line(x0+w/2+s*3,y0+h+12,x0+w/2,y0+h+16,_TEA,1.2)
        self.text(x0+w+15,y0+h/2+3,'20',8.5,True,_GRAY,'mid')
        self.text(x0+w+15,y0+h/2+13,'m',8.5,True,_GRAY,'mid')
        self.line(x0+w+5,y0,x0+w+5,y0+h,_OLD,.45)
        for yy in (y0,y0+h):
            self.line(x0+w+2,yy,x0+w+8,yy,_OLD,.6)
        xx=269
        self.text(xx,144,t('先在图上找三块地','Locate the three surfaces'),13,True)
        for i,(color,label,value) in enumerate([
            (_OLIVE,t('西侧保留绿地','Existing west strip'),100),
            ('#CBD6DC',t('剩余铺装','Remaining pavement'),400-d['area']),
            (_TEA,t('雨水花园 RG','Rain garden RG'),d['area'])]):
            y=169+i*22
            self.box(xx,y-8,8,8,color)
            self.text(xx+15,y,label,10.2)
            self.text(_R,y,f'{value} m²',10.6,True,align='right')
        self.line(xx,223,_R,223)
        self.dot(xx+4,239,3,_TAN)
        self.text(xx+15,243,t('花园西南角','Garden SW corner'),9.3,True,_GRAY)
        self.text(_R,243,f"({d['x']:.3f}, {d['y']:.3f}) m",9.5,True,_TEA,'right')
        self.lines(xx,264,_R-xx,42,t(
            f"从西南角向东 {d['area']//10} m、向北 10 m 画矩形。Layout.json 单独记位置。分区内只平移，面积和接入比例不变，计算就不变。",
            f"Draw {d['area']//10} m east and 10 m north. Layout.json stores the position. Moving it within this same catchment keeps results unchanged if area and capture stay fixed."),9.45,13.5,_GRAY)

    def first(self):
        t=self.tr
        d=self.data
        m,a,c=d['minutes'],d['area'],d['capture']
        r=d['design']
        lid=r['lid']
        self.top(1,t('从平面图读懂一个汇水分区','Read the courtyard as one catchment'),
                 t(f'本次设计   /   雨水花园 {a} m²    ·    接入 {c}%    ·    30 mm 等强雨，历时 {m} 分钟    ·    雨强 {d["intensity_mm_h"]} mm/h',
                   f'This design   /   {a} m² garden    ·    {c}% capture    ·    30 mm over {m} min    ·    {d["intensity_mm_h"]} mm/h'))
        self.plan()
        self.section(335,'01',t('对读现状和设计的分区行','Compare the catchment rows'),'[SUBCATCHMENTS]')
        self.lines(_L,365,_CW,19,t(
            '分别打开 current.inp 和 design.inp，搜索 Yard。下表按设计文件里的原顺序列出数值。',
            'Open current.inp and design.inp separately. Find Yard. The fields below follow the design file in order.'))
        self.fields(379, ['Yard','Rain','Free','0.05',f"{r['imperv_pct']:.12f}",'25','1','0'],
            ['ID','Gage','Outlet','ha','%Imperv','Width (m)','Slope %','Curb'],
            [51,53,54,50,128,71,64,_CW-471],{4,5})
        self.lines(_L,447,_CW,39,t(
            f'全院 25 × 20 = 500 m²，即 0.05 ha。南北流路长 20 m，等效汇流宽度 Width 取 500 ÷ 20 = 25 m。'
            f'现状硬地占 400 ÷ 500 = 80%。布置花园后，花园单独算。不透水率用剩余硬地除以扣掉花园后的面积。',
            'The 500 m² yard is 0.05 ha. Water travels 20 m south, so the effective runoff width is 500 ÷ 20 = 25 m. '
            'Pavement starts at 400 ÷ 500 = 80%. For the design, set the garden aside before computing the percentage.'))
        self.box(_L,490,_CW,32,_SEA)
        self.text(_L+11,511,t('设计不透水率','Design %Imperv'),10.3,True,_TEA)
        self.text(_R-11,511,f"(400 - {a}) ÷ (500 - {a}) × 100%  =  {400-a} ÷ {500-a} × 100%  =  {r['imperv_pct']:.2f}%",11,True,_TEA,'right',_CW-139)
        self.section(551,'02',t('看花园实际接到多少水','Trace the water entering the garden'),'[LID_USAGE]')
        self.fields(570,['Yard','Garden','1',str(a),'0','0',str(c),'0'],
            ['Subcat','LID','Number','Area (m²)','Width','InitSat','FromImp','ToPerv'],
            [62,70,61,71,59,61,72,_CW-456],{3,6})
        self.lines(_L,638,_CW,32,t(
            '这一行布置 1 个花园。此处 Width 是设施出流宽度，RG 满了从边缘溢出，填 0。InitSat 填 0 时土里仍有初始水分。最后的 0 让溢流水直接去排口。',
            'One garden. Its Width is 0 because RG spills over the edge. InitSat 0 still leaves moisture in the soil. The final 0 sends overflow to the outlet.'))
        self.lines(_L,684,_CW,32,t(
            f"FromImp 把剩余 {400-a} m² 铺装产生的径流接入 {c}%，折算来水面积 {r['captured_m2']:g} m²。还要加上直接落在花园的雨。去 Summary.json 找 design.lid，核对这两笔进水。",
            f"FromImp sends {c}% of runoff from {400-a} m² of pavement to the garden, equivalent to {r['captured_m2']:g} m² of paving. Add direct rain on the garden. Check design.lid in Summary.json."))
        self.box(_L,724,_CW,52,_INK)
        self.text(_L+12,744,t('花园进水量  =  自身降雨  +  铺装来水','Garden inflow  =  direct rain  +  pavement runoff'),10,True,_LIGHT)
        self.text(_L+12,764,f"{lid['inflow_m3']:.4f} m³   =   {lid['direct_m3']:.4f} m³   +   {lid['paving_inflow_m3']:.4f} m³",11.7,True,_LIGHT)
        self.text(_R-12,764,f"30 × {a} ÷ 1000 = {lid['direct_m3']:.2f} m³",9.7,True,_LIGHT,'right')
        self.c.showPage()

    def graph(self):
        t=self.tr
        d=self.data
        runs=(d['current'],d['design'])
        colors=(_OLD,_TEA)
        labels=(t('现状','Current'),t('设计','Design'))
        x,y,w,h=63,151,222,98
        end=d['minutes']+20
        highest=max(r['peak_lps'] for r in runs)
        q_top=math.ceil(highest*1.08)
        rain_end=x+w*d['minutes']/end
        self.text(x,139,'L/s',8.8,True,_GRAY)
        self.text(x+w,139,t('阴影为降雨时段','Shading marks rainfall'),8.8,col=_GRAY,align='right')
        self.box(x,y,rain_end-x,h,'#EAF2F7')
        self.line(rain_end,y,rain_end,y+h,_OLD,.65)
        for k in range(3):
            yy=y+h*(1-k/2)
            self.line(x,yy,x+w,yy,_LINE,.55)
            self.text(x-6,yy+3,f'{q_top*k/2:g}',8.4,col=_GRAY,align='right')
        for value in (0,d['minutes'],end):
            self.text(x+w*value/end,y+h+14,str(value),8.6,col=_GRAY,align='mid')
        for i,r in enumerate(runs):
            p=self.c.beginPath()
            p.moveTo(x,_H-y-h)
            for k,v in enumerate(r['series'][:end*12],1):
                p.lineTo(x+w*k/(end*12),_H-y-h+v*h/q_top)
            self.c.setLineWidth(1.6 if i==0 else 1.25)
            if i==0:
                self.c.setDash(4,2)
            self.c.setStrokeColor(HexColor(colors[i]))
            self.c.drawPath(p)
            self.c.setDash()
            endx=x+w*r['peak_s']/(end*60)
            if endx<=x+w:
                self.dot(endx,y+h-r['peak_lps']*h/q_top,2.5,colors[i])
        self.text(x+w/2,280,t('从开雨起算的分钟数','Minutes from start'),8.9,col=_GRAY,align='mid')
        xx=307
        self.text(xx,139,t('自由排口   /   全程','Free outfall   /   Full run'),10.6,True)
        self.line(xx,150,_R,150)
        pos=(_R-72,_R)
        for j,(label,color,tx) in enumerate(zip(labels,colors,pos)):
            self.text(tx,167,label,9.8,True,color,'right')
            stop=tx-pdfmetrics.stringWidth(label,self.fonts[1],9.8)-4
            if j==0:
                self.c.setDash(4,2)
            self.line(stop-16,164,stop,164,color,1.6)
            self.c.setDash()
        for j,(label,field,fmt) in enumerate([
            (t('峰值','Peak')+'  L/s','peak_lps','.3f'),
            (t('峰时','Peak time')+'  s','peak_s','d'),
            (t('排量','Volume')+'  m³','volume_m3','.4f'),
            (t('净增储水','Storage gain')+'  m³','storage_change_m3','.4f')]):
            yy=190+j*23
            self.line(xx,yy-15,_R,yy-15)
            self.text(xx,yy,label,9.1,col=_GRAY)
            for tx,color,r in zip(pos,colors,runs):
                self.text(tx,yy,format(r[field],fmt),10.1,True,color,'right')
        self.line(xx,269,_R,269)
        self.text(xx,283,t('曲线画到雨停后 20 分钟，表格含雨后 4 小时。','Plot ends 20 min after rain. Totals include 4 dry hours.'),8.55,col=_GRAY,width=_R-xx)

    def second(self):
        t=self.tr
        d=self.data
        a,m,c=d['area'],d['minutes'],d['capture']
        r=d['design']
        self.top(2,t('读峰值，也要算整场排量','Check the peak and the total volume'),
                 t(f'本次实算   /   {a} m² 花园    ·    接入 {c}%    ·    {m} 分钟降雨    ·    每侧保存 {d["n"]} 个时刻',
                   f'This run   /   {a} m² garden    ·    {c}% capture    ·    {m} min of rain    ·    {d["n"]} samples per case'))
        self.graph()
        self.section(314,'03',t('用保存值核对排口结果','Check the saved outfall flows'),'Yard.csv')
        self.lines(_L,344,_CW,38,t(
            f"在 design_lps 列找最大值 {r['peak_lps']:.3f} L/s。首次出现时，elapsed_s 为 {r['peak_s']} 秒。每 5 秒保存一次，间隔内可能还有更高值。排量从第 0 秒的零流量开始，把每两个相邻流量取平均，乘 5 秒，逐段相加再除以 1000，得到 m³。",
            f"The largest design_lps value is {r['peak_lps']:.3f} L/s. It first occurs at elapsed_s = {r['peak_s']}. A higher peak can fall between 5 s samples. Start with zero flow at 0 s. Average each pair of consecutive flows, multiply by 5 s, add the volumes and divide by 1000 for m³."))
        self.section(411,'04',t('算清雨停后留在院里的水','Account for water still in the yard'),'Summary.json  /  design.rpt')
        self.lines(_L,440,_CW,32,t(
            f"30 mm × 500 m² ÷ 1000 = 15 m³。查看设计报告 Runoff Quantity Continuity 的 mm 列，乘 0.5 就是全院 m³。报告里体积列取整较粗。花园分表的毫米数只乘花园面积再除以 1000。",
            f"30 mm × 500 m² ÷ 1000 = 15 m³. For Runoff Quantity Continuity, multiply mm by 0.5 for yard m³. The volume column rounds coarsely. For the garden table, multiply mm by {a} m² and divide by 1000."))
        self.box(_L,475,_CW,55,_SEA)
        self.text(_L+11,495,t('全院净增储水 = 末存 - 初存','Yard storage gain = final - initial')+'   (m³)',9.55,True,_TEA)
        self.text(_R-11,495,f"{r['storage_change_m3']:.4f} = {r['final_m3']:.4f} - {r['initial_m3']:.4f}",10.2,True,_TEA,'right')
        self.text(_L+11,517,t('降雨 ≈ 地表径流 + 入渗 + 净增储水','Rain ≈ runoff + infiltration + storage gain')+'   (m³)',9.55,True,_TEA)
        self.text(_R-11,517,f"15 ≈ {r['runoff_m3']:.4f} + {r['infil_m3']:.4f} + {r['storage_change_m3']:.4f}",10.2,True,_TEA,'right')
        diff=abs(r['integration_diff_m3'])*1000
        shown=t('不足 0.01 L','less than 0.01 L') if diff<.01 else f'{diff:.2f} L'
        self.lines(_L,552,_CW,32,t(
            f"本例蒸发设为 0。花园土层初存为 450 mm × 0.10 = 45 mm，已计入全院。末存包括土中水和积水，不能当作永久消纳。排口积分与地表径流相差 {shown}，含采样与舍入影响。",
            f"Evaporation is zero. Initial garden moisture (450 mm × 0.10 = 45 mm) counts in the yard. Final storage includes soil and ponded water. Some may drain later. Sampled outflow and reported runoff differ by {shown} due to sampling and rounding."))
        self.section(612,'05',t('接得更多，峰值就更小吗？','Does more capture lower the peak?'),'60 min    /    40 m²    /    30 mm')
        is_group=(a,m)==(40,60)
        if is_group and c in (0,50,100):
            note=t(f'三次独立实算采用同一雨时和面积。底色行与本次接入比例 {c}% 相同。',
                   f'Three model runs with the same duration and area. The shaded row matches this run at {c}% capture.')
        elif is_group:
            note=t(f'雨时和面积与本次相同。表中三次实算未列本次 {c}% 接入比例。',
                   f'These runs share your duration and area. Your {c}% capture setting is outside this table.')
        else:
            note=t('以下三次实算另用 60 分钟雨、40 m² 花园。上方是本次结果，不能直接混用。',
                   'Separate example with 60 min of rain and a 40 m² garden. Use the results above for your own run.')
        self.text(_L,640,note,9.55,col=_GRAY,width=_CW)
        labels=t(['接入比例','花园进水 m³','花园溢流 m³','排口峰值 L/s','排口排量 m³'],
                 ['Capture','RG inflow m³','RG overflow m³','Outlet peak L/s','Outlet volume m³'])
        ends=[_L+69,_L+173,_L+281,_L+389,_R-11]
        self.box(_L,649,_CW,22,_INK)
        for x,s in zip(ends,labels):
            self.text(x,664,s,9.05,True,_LIGHT,'right')
        for i,(pct,inflow,spill,pk,vol) in enumerate(_EXAMPLE):
            y=671+i*20
            match=is_group and pct==c
            self.box(_L,y,_CW,20,_SEA if match else (_PALE if i%2==0 else _LIGHT))
            for x,v in zip(ends,[f'{pct}%',f'{inflow:.4f}',f'{spill:.4f}',f'{pk:.3f}',f'{vol:.4f}']):
                self.text(x,y+14,v,9.5,match,_TEA if match else _INK,'right')
        self.box(_L,745,2.6,33,_TAN)
        self.lines(_L+11,756,_CW-11,25,t(
            '从 50% 提到 100%，花园有 3.92 m³ 溢出。排口总量继续减少，峰值却回升了。请回到院子实算，固定面积和雨时，只改接入比例再试。',
            'At 100% the garden spills 3.92 m³. Compared with 50%, the outlet volume falls but the peak rises. Try changing capture alone in the courtyard exercise.'),9.6,14.5)
        self.c.showPage()


def write(root: Path, data: dict, en: bool) -> Path:
    """Create one localized two-page PDF without replacing any existing file."""
    dest = Path(root)/'Walkthrough.pdf'
    if dest.exists():
        raise FileExistsError('已有操作附页 / Walkthrough.pdf already exists')
    _validate(data)
    stream=BytesIO()
    c=Canvas(stream,pagesize=A4,pageCompression=1)
    c.setCreator('Flowline SWMM Studio')
    c.setTitle('Flowline | Courtyard exercise' if en else 'Flowline | 院子实算操作附页')
    c.setAuthor('Flowline SWMM Studio')
    c.setSubject('Courtyard | SWMM 5.1.010')
    p=_Page(c,bool(en),data)
    p.first()
    p.second()
    c.save()
    with dest.open('xb') as f:
        f.write(stream.getvalue())
    return dest
