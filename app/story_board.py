"""One sheet from two registered model exports, with a cut through the design footprint."""
from pathlib import Path
from collections import OrderedDict
from datetime import datetime
from io import BytesIO
import math
import json
from PIL import Image
from change_plate import _Plate, _width,INK,GREEN,FADE,PAPER,WHITE,ORANGE,RULE,BLACK,W,H
from sheet import FONTS
from native_psd import save_editable_psd
from story_stats import describe,pointset,keytime,window
from paint_mesh import check

BASE='#445e80';TEAL='#007465';COPPER='#b34a24';BLUE='#284a7a';PALE='#e2ede5'
WARM='#f2e7d7';GRAPH='#c7dbd4';LABEL='#405f58';TICK='#c6d2c7'
FONT=14
DPI=150
MM=(841,594)
PLOTBOX=(54,192,902,562)
SECTIONBOX=(54,834,902,272)
RIGHT=994
END=1626
PH=223
PW=308
class Story(_Plate):
    def __init__(self,title,language):
        super().__init__(title)
        self.language=language
        self.en=language=='en'
        self.groups=OrderedDict(zip(('01 Paper','02 A | Reference','03 B | Revision','04 Land','05 Profile','06 Traces','07 Type'),self.groups.values()))
    def tr(self,zh,en):
        return en if self.en else zh
    def svg(self,only=None):
        data=super().svg(only)
        return data.replace(f'width="{W}" height="{H}" viewBox=',f'width="{MM[0]}mm" height="{MM[1]}mm" preserveAspectRatio="none" viewBox=',1)
    def pixels(self,dpi,only=None):
        import resvg_py
        w,h=[round(v*dpi/25.4) for v in MM]
        svg=self.svg(only).replace(f'width="{MM[0]}mm" height="{MM[1]}mm"',f'width="{w}" height="{h}"',1)
        fonts=[str(FONTS/f) for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf') if (FONTS/f).is_file()]
        png=resvg_py.svg_to_bytes(svg_string=svg,font_files=fonts,skip_system_fonts=bool(fonts),font_family='Microsoft YaHei')
        with Image.open(BytesIO(png)) as image:return image.convert('RGBA')
    def pdf(self,c):
        c.setPageSize(tuple(m*72/25.4 for m in MM))
        c.scale(MM[0]/420,MM[1]/297)
        from copy import copy
        from sheet import Sheet
        from reportlab.lib.utils import ImageReader
        from paint_plate import _WaitPage
        paper=copy(self)
        paper.groups=OrderedDict([('01 Paper',self.groups['01 Paper'])])
        Sheet.pdf(paper,_WaitPage(c))
        c.saveState()
        c.scale(72/25.4/4,72/25.4/4)
        for name in self.groups:
            if name not in self.assets:continue
            im,(x,y,w,h),_=self.assets[name]
            c.drawImage(ImageReader(im),x,H-y-h,width=w,height=h,mask='auto')
        c.restoreState()
        vectors=copy(self)
        vectors.groups=OrderedDict((k,v) for k,v in self.groups.items() if k not in self.assets and k!='01 Paper')
        Sheet.pdf(vectors,c)
    def rule(self,x,y,w,colour=RULE,weight=1):
        self.line([(x,y),(x+w,y)],colour,weight,g=6)
    def head(self,x,y,width,num,zh,en,extra):
        title=self.tr(zh,en)
        self.words(x,y,num,17,COPPER,True)
        self.words(x+32,y,title,19,INK,True,limit=width*.56)
        self.words(x+width,y,extra,14,LABEL,False,'end',width*.39)

def value(v,places=2,sign=False):
    if v is None:return '—'
    if not v:return '0'
    prefix=('+' if sign else '') if v>0 else '−'
    a=abs(v)
    if a>9999999 or a<.5*10**(-places):
        return prefix+f'{a:.3g}'
    return prefix+f'{a:,.{places}f}'

def stamp(s,iso):
    date,clock=iso.split('T')
    if not s['step']%60 and clock.endswith(':00'):clock=clock[:5]
    if s['start'][:10]!=keytime(s,s['n']-1)[:10]:return date[5:]+' '+clock
    return clock

def _header(p,d,m,proof):
    t=p.tr;txt=p.words
    p.r(0,0,16,H,INK,g=1)
    p.r(0,0,16,143,ORANGE,g=1)
    txt(54,40,t('场地研究     /     水文设计','SITE STUDY     /     HYDROLOGY')+'      +      FLOWLINE',14,TEAL,True,limit=485)
    txt(54,98,p.title,43,BLACK,True,limit=648)
    txt(55,127,t('地表透水化改造','SURFACE RETROFIT')+'    /    '+str(len(proof['changed']))+t(' 个汇水区',' zones')+'    /    '+d['time'][:10]+t(' 模拟',' model time'),15,FADE,False,limit=645)
    peak=d['system']
    q=peak['peak_delta_percent']
    cards=[(755,246,t('全场等效减铺','Impervious area removed')+' / m²',value(d['removed_m2']),COPPER),
           (1042,270,t('系统峰值变化','System peak change')+' / %',value(q,2,True),TEAL if q is not None and q<=0 else COPPER),
           (1350,276,t('区间径流量变化','Interval volume change')+' / m³',value(peak['volume_difference_m3'],2,True),TEAL if (peak['volume_difference_m3'] or 0)<=0 else COPPER)]
    for x,w,name,val,c in cards:
        p.line([(x-19,42),(x-19,116)],RULE,1.3)
        txt(x,63,name,15,LABEL,True,limit=w)
        txt(x,112,val,36,c,True,limit=w)
    foot=[(t('按原不透水率','Proportional') if proof['assumption']=='uniform' else t('仅硬化面','Paved only'))+'   /   '+value(proof['strength']*100,0)+'%',
          value(peak['a']['peak'])+' → '+value(peak['b']['peak'])+' '+d['unit'],
          stamp(m['series'],d['start'])+' – '+stamp(m['series'],d['last'])]
    for (x,w,*rest),label in zip(cards,foot):
        txt(x,134,label,13,LABEL,False,limit=w)
    p.rule(54,146,1572,INK,2)

def _photos(p,m,images,d):
    t=p.tr;txt=p.words;row=next(r for r in m['rows'] if r['id']==d['zone'])
    unit=d['unit'];series=m['series']
    box,pos=window((m['width'],m['height']),row,PW/PH)
    p.head(RIGHT,176,END-RIGHT,'03',t('场地局部 · 各自峰值','Local views · individual peaks'),'Local views · individual peaks',t('同一机位','Matched camera')+'    /    '+unit)
    for j,(image,letter,side,colour) in enumerate(zip(images,'AB',('a','b'),(BASE,TEAL))):
        x=RIGHT+(PW+16)*j;y=192
        p.r(x,y,PW,PH,'#e3e9e1',g=1)
        with Image.open(BytesIO(image)) as raw:
            check(raw.size==(m['width'],m['height']))
            crop=raw.convert('RGBA').crop(box)
            bg=Image.new('RGBA',crop.size,'#e3e9e1')
            bg.alpha_composite(crop)
            p.photo(bg.convert('RGB'),(x,y,PW,PH),j+2)
        px,py=x+pos[0]*PW,y+pos[1]*PH
        p.circle(px,py,9,None,WHITE,3,g=6)
        p.circle(px,py,9,None,INK,1,g=6)
        p.circle(px,py,3.5,COPPER,WHITE,1,g=6)
        direction=1 if px<x+PW/2 else -1
        dy=1 if py<y+PH/2 else -1
        ex=px+direction*36;ey=py+dy*36
        sw=min(85,max(39,13+_width(d['zone'],14,True)))
        sx=ex if direction==1 else ex-sw
        points=[(px+direction*7,py+dy*7),(ex,ey),(ex+direction*5,ey)]
        p.line(points,WHITE,3);p.line(points,INK,1.15)
        p.r(sx,ey-13,sw,26,INK,WHITE,1,g=6)
        txt(sx+sw/2,ey+5,d['zone'],14,WHITE,True,'middle',sw-6)
        p.r(x+9,y+9,30,30,colour,g=6)
        txt(x+24,y+31,letter,18,WHITE,True,'middle')
        stat=d['zone_values'][side]
        txt(x,445,value(stat['peak']),25,colour,True,limit=153)
        txt(x+PW,444,stamp(series,stat['peak_time'])+'   /   '+value(row[side],2)+'%',14,INK,True,'end',152)
        scale=m['scaleRight' if j else 'scale']
        spans=scale['colors']
        txt(x,471,value(scale['min'],1),13,FADE,False,limit=62)
        txt(x+PW,471,value(scale['max'],1),13,FADE,False,'end',62)
        each=(PW-130)/len(spans)
        for k,col in enumerate(spans):p.r(x+65+k*each,462,each+.1,8,col,g=6)
    msg=t('标记处为选区。各图依次标注径流峰值、首次峰时与不透水率。','Selected zone. Labels give peak runoff, first peak time and impervious cover.')
    if not m['sameScale']:msg=t('两图色标范围不同，请比较标注的峰值。时间后为不透水率。','Different scales. Compare peak figures directly. Percentages show impervious cover.')
    txt(RIGHT,496,msg,14,LABEL,False,limit=632)
    p.rule(RIGHT,514,632)
    return dict(pixel_box=list(box),anchor=list(pos),full_size=[m['width'],m['height']])

def _graph(p,top,caption,series,pair,d,stats):
    txt=p.words;t=p.tr
    index=d['index'];count=series['n']
    txt(RIGHT,top,caption,17,BLACK,True,limit=235)
    for x,val,c in [(1265,'A   '+value(stats['a']['value']),BASE),(1395,'B   '+value(stats['b']['value']),TEAL),(1532,'Δ  '+value(stats['difference'],2,True),INK)]:
        txt(x,top,val,15,c,True,'middle',122 if x!=1532 else 163)
    x=RIGHT+72;y=top+18;w=END-x-5;h=93
    bottom=y+h
    maxval=max(0,max(map(max,pair)));minval=min(0,min(map(min,pair)))
    mag=10**math.floor(math.log10(max(1.e-12,maxval-minval))) if minval!=maxval else 1.
    step=next(scale*mag for scale in (.2,.25,.5,1.,2.,2.5,5.,10.,20.) if (maxval-minval)/mag<=4*scale)
    lo=step*math.floor(minval/step);hi=step*math.ceil(maxval/step)
    if hi==lo:hi=step
    xx=lambda i:x+w*(i/(count-1) if count>1 else .5)
    yy=lambda q:y+h*(hi-q)/(hi-lo)
    for val in dict.fromkeys((hi,lo,(hi+lo)/2 if hi*lo==0 else 0)):
        level=yy(val)
        txt(x-10,level+4,value(val,0 if val==int(val) else 2),13,FADE,False,'end',60)
        p.rule(x,level,w,TICK if val else FADE,.75)
    take=pointset(pair,MathSlots,index)
    # The filled ribbon is between two observed series, never below a hydrograph.
    for l,r in zip(take,take[1:]):
        a,b=pair[0][l],pair[0][r];c,dv=pair[1][l],pair[1][r]
        x1,x2=xx(l),xx(r)
        A=(x1,yy(a));B=(x2,yy(b));C=(x1,yy(c));D=(x2,yy(dv))
        colour=lambda v:GRAPH if v>=0 else '#f0d6c3'
        if (a-c)*(b-dv)<0:
            ratio=(a-c)/(a-c+dv-b)
            M=(x1+ratio*(x2-x1),yy(a+ratio*(b-a)))
            p.poly([A,C,M],colour(a-c),g=5);p.poly([B,D,M],colour(b-dv),g=5)
        else:p.poly([A,B,D,C],colour(a-c+b-dv),g=5)
    vx=xx(index)
    p.line([(vx,y-4),(vx,bottom+3)],COPPER,1.1)
    for j,(row,clr) in enumerate(zip(pair,(BASE,TEAL))):
        p.line([(xx(i),yy(row[i])) for i in take],clr,2 if not j else 2.4)
        p.circle(vx,yy(row[index]),5-j*1.5,clr,WHITE,1.2,g=6)
    long=keytime(series,0)[:10]!=keytime(series,count-1)[:10]
    ticks=min(4 if long else 6,count)
    for k in range(ticks):
        i=round(k*(count-1)/max(1,ticks-1))
        align='middle' if ticks==1 else 'end' if k==ticks-1 else 'start' if k==0 else 'middle'
        txt(xx(i),bottom+20,stamp(series,keytime(series,i)),13,FADE,False,align,130 if long else 82)

MathSlots=540

def _water(p,d,m):
    t=p.tr;txt=p.words;series=m['series']
    p.head(RIGHT,547,632,'04','同一时刻的地表径流','Runoff at one report',stamp(series,d['time'])+'    /    '+d['unit']+'    /    #'+str(d['report']))
    p.r(RIGHT,562,632,36,PALE,g=4)
    for x,clr,s in [(1009,BASE,t('A  原方案','A  Reference')),(1178,TEAL,t('B  改造后','B  Retrofit'))]:
        p.rule(x,580,23,clr,3)
        txt(x+33,585,s,15,clr,True,limit=128)
    txt(1613,585,t('Δ  改造后减原方案','Δ  Retrofit minus reference'),14,INK,True,'end',247)
    _graph(p,631,t('汇水区  ','Catchment  ')+d['zone'],series,series['zones'][d['zone']],d,d['zone_values'])
    _graph(p,803,t('全场系统','Full system'),series,series['system'],d,d['system'])
    p.rule(RIGHT,957,632)
    txt(RIGHT,985,t('报告区间径流量','Runoff volume over saved interval')+'  /  m³',17,INK,True,limit=385)
    txt(END,985,t('相邻时刻梯形积分','Trapezoidal estimate'),14,LABEL,False,'end',240)
    for i,(name,stats) in enumerate([(d['zone'],d['zone_values']),(t('全场','System'),d['system'])]):
        base=1021+i*36
        if i:p.r(RIGHT,base-25,632,35,PALE,g=4)
        txt(RIGHT+9,base,name,15,INK,True,limit=142)
        for x,val,c in [(1300,'A    '+value(stats['a']['volume_m3']),BASE),(1450,'B    '+value(stats['b']['volume_m3']),TEAL),(1615,'Δ    '+value(stats['volume_difference_m3'],2,True),INK)]:
            txt(x,base,val,15,c,True,'end',147)
    txt(RIGHT,1097,t('仅统计首末报告时刻之间的径流。报告步长 ','Saved interval only. Step ')+str(d['step_s'])+t(' 秒，共 ',' s, ')+str(d['samples'])+t(' 个时刻。',' reports.'),14,LABEL,False,limit=632)

def draw(meta,images,paint,proof,section,zid,index,lang='zh',title=''):
    import story_plan,story_section
    d=describe(meta,proof,zid,index)
    p=Story(title or ('One storm, two surfaces' if lang=='en' else '一场雨，两种地表'),lang)
    _header(p,d,meta,proof)
    t=p.tr;txt=p.words
    p.head(54,176,902,'01','透水改造总平面','Surface retrofit plan',t('选区','Focus')+'   /   '+zid)
    registration=story_plan.render(p,paint,zid,section,PLOTBOX,lang)
    p.rule(54,774,902)
    p.head(54,808,902,'02','穿过改造面的地形剖面','Terrain through the intervention',t('剖切长度 ','Transect ')+value(section['length_m'],1)+' m')
    story_section.render(p,section,SECTIONBOX,lang)
    crop=_photos(p,meta,images,d)
    _water(p,d,meta)
    p.rule(54,1124,1572,INK,1.5)
    left=t('模拟结果。轴测中的植被和设施位置为示意。地形来自原场地模型。','Model results. Illustrative planting and facilities. Terrain from the source mesh.')
    txt(54,1156,left,14,LABEL,False,limit=735)
    txt(1626,1156,'A   '+proof['inputs'][0]+'     /     B   '+proof['inputs'][1]+'         •         A1    /    841 × 594 mm',14,INK,True,'end',791)
    return p,dict(measures=d,crop=crop,map_names=registration['names'])

def render(dest,p,lang):
    from sheet import pdf_book
    base='Flowline-Study-'+lang.upper()
    path=lambda ext:dest/(base+'.'+ext)
    path('svg').write_bytes(p.svg().encode('utf8'))
    pdf_book(path('pdf'),[p])
    with p.pixels(DPI) as image:
        check(image.size==(4967,3508))
        image.convert('RGB').save(path('png'),compress_level=4,dpi=(DPI,DPI))
    count=save_editable_psd(path('psd'),p,DPI)
    return dict(base=base,mm=MM,dpi=DPI,native_type=count)
