"""A3 comparison plates from registered axonometric artwork and paired SWMM values."""
from __future__ import annotations
import base64
from collections import OrderedDict
from copy import copy
from functools import lru_cache
from io import BytesIO
import math
from pathlib import Path
import re

from PIL import Image,ImageFont
from sheet import Sheet,FONTS,W,H,pdf_book
from native_psd import save_editable_psd

PAPER='#faf9f3';INK='#123c37';FADE='#526e65';RULE='#c9d5cd';WHITE='#fffefa'
GREEN='#087971';DARK='#095550';MINT='#e5efe9';SOFT='#e0e6df'
ORANGE='#b9512b';AMBER='#cb714b';PALE='#f4e6d9';BLACK='#102f2b'
DPI=150


@lru_cache(maxsize=2)
def _font(bold):
    return ImageFont.truetype(str(FONTS/('msyhbd.ttc' if bold else 'msyh.ttc')),160)


def _clean(s):
    return ' '.join(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]','',str(s)).split())


def _width(s,size,bold=True):
    return _font(bold).getlength(s)*size/160


class _Plate(Sheet):
    """Use Sheet for annotation vectors and keep each placed image in an isolated PSD group."""
    def __init__(self,title):
        super().__init__(title)
        self.groups=OrderedDict((key,[]) for key in ('01 Paper','02 Original','03 Revision',
            '04 Leaders','05 Measures','06 Dividers','07 Type'))
        self.assets={}
        self.callouts=[]
        self.r(0,0,W,H,PAPER,g=1)

    def words(self,x,y,text,size,colour=INK,bold=False,align='start',limit=None):
        s=_clean(text)
        if not s:return
        if limit and _width(s,size,bold)>limit-2:
            size=max(13,round(size*(limit-3)/_width(s,size,bold),1))
            if _width(s,size,bold)>limit-2:
                # Retain both ends of a long identifier, including its differentiating suffix.
                i=min(len(s)//2,80)
                while i and _width(s[:i]+'…'+s[-i:],size,bold)>limit-2:i-=1
                s=s[:i]+'…'+s[-i:] if i else '…'
        self.text(x,y,s,size,colour,bold,align)

    def photo(self,im,box,g):
        x,y,w,h=box
        k=min(w/im.width,h/im.height)
        u,v=im.width*k,im.height*k
        rect=(x+(w-u)/2,y+(h-v)/2,u,v)
        name=list(self.groups)[g-1]
        raw=BytesIO()
        im.save(raw,'PNG',compress_level=3)
        self.assets[name]=(im,rect,base64.b64encode(raw.getvalue()).decode('ascii'))
        self.r(*rect,None,g=g) # Sheet marks the layer as nonempty for native PSD export.
        return rect

    def svg(self,only=None):
        svg=super().svg(only).replace('<svg ','<svg xmlns:xlink="http://www.w3.org/1999/xlink" ',1)
        for name,(_,rect,data) in self.assets.items():
            if only and only!=name:continue
            x,y,w,h=rect
            start=svg.index('>',svg.index('<g id="layer'+name[:2]+'"'))+1
            end=svg.index('</g>',start)
            embed=f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" xlink:href="data:image/png;base64,{data}"/>'
            svg=svg[:start]+embed+svg[end:]
        return svg

    def pdf(self,c):
        from reportlab.lib.colors import HexColor
        from reportlab.lib.utils import ImageReader
        c.saveState()
        c.scale(72/25.4/4,72/25.4/4)
        c.setFillColor(HexColor(PAPER))
        c.rect(0,0,W,H,stroke=0,fill=1)
        for name in self.groups:
            if name not in self.assets:continue
            im,(x,y,w,h),_=self.assets[name]
            c.drawImage(ImageReader(im),x,H-y-h,width=w,height=h,mask='auto')
        c.restoreState()
        v=copy(self)
        v.groups=OrderedDict((n,ops) for n,ops in self.groups.items() if n not in self.assets and n!='01 Paper')
        Sheet.pdf(v,c)


def _num(v):
    if v is None or v=='':return None
    x=float(v)
    if not math.isfinite(x):raise ValueError('Non-finite value / 数值无效')
    return x


def _rows(raw,include=None):
    items=[]
    seen=set()
    for rec in raw:
        key=_clean(rec['id'])
        if not key or key.casefold() in seen:raise ValueError('Blank or repeated ID / 分区编号缺失或重复')
        seen.add(key.casefold())
        a,b=_num(rec['a']),_num(rec['b'])
        if a is None or b is None or min(a,b)<0 or max(a,b)>100:
            raise ValueError('Impervious percentage outside 0–100 / 不透水率超出范围')
        if abs(a-b)<1.e-9 and rec['id']!=include:continue
        area=_num(rec.get('model_m2',rec.get('area')))
        net=_num(rec.get('nonlid_m2'))
        if area is None or area<0 or (net is not None and not 0<=net<=area+1.e-5):
            raise ValueError('Invalid model area / 模型面积无效')
        qa,qb,x,y=(_num(rec.get(k))for k in ('qa','qb','x','y'))
        if (qa is not None and qa<0) or (qb is not None and qb<0):raise ValueError('Negative runoff / 径流峰值不能为负')
        point=(x,y) if x is not None and y is not None and 0<=x<=1 and 0<=y<=1 else None
        items.append(dict(id=key,source=rec['id'],num=f'{len(items)+1:02}',a=a,b=b,qa=qa,qb=qb,pos=point,
            area=(net if net is not None else area)*(a-b)/100,net=net is not None,
            delta=100*(qb-qa)/qa if qa and qb is not None else None))
    return items


def _signed(v):
    if v is None:return '—'
    if abs(v)<1.e-8:return '0%'
    sign='−' if v<0 else '+'
    return sign+(f'{abs(v):,.1f}' if abs(v)>=.05 else f'{abs(v):.2g}')+'%'


def _amount(v,digits=2):
    if v is None:return '—'
    if v and abs(v)<.5*10**(-digits):return '<'+str(10**(-digits))
    return f'{abs(v):,.{digits}f}'


def _pad(r,t):
    a,b,c,d=r
    return a-t,b-t,c+t,d+t


def _hits(u,v):
    return min(u[2],v[2])>max(u[0],v[0]) and min(u[3],v[3])>max(u[1],v[1])


def _cross(a,b,c,d):
    def turn(x,y,z):
        return (y[0]-x[0])*(z[1]-x[1])-(y[1]-x[1])*(z[0]-x[0])
    return turn(a,b,c)*turn(a,b,d)<0 and turn(c,d,a)*turn(c,d,b)<0


def _cut(line,rect):
    (x,y),(u,v)=line
    t0,t1=0.,1.
    for x0,delta,lo,hi in ((x,u-x,rect[0],rect[2]),(y,v-y,rect[1],rect[3])):
        if abs(delta)<1.e-7:
            if not lo<=x0<=hi:return False
        else:
            a=(lo-x0)/delta;b=(hi-x0)/delta
            t0=max(t0,min(a,b));t1=min(t1,max(a,b))
            if t0>t1:return False
    return True


def _leaders(p,rows,rect,im):
    """Dot stays exactly on the supplied anchor. Only the label and leader are movable."""
    ox,oy,w,h=rect
    points={r['id']:(ox+r['pos'][0]*w,oy+r['pos'][1]*h) for r in rows if r['pos']}
    mask=im.getchannel('A').resize((150,100),Image.Resampling.BOX)
    boxes=[]
    lines=[]
    def occupied(x,y):
        i,j=int((x-ox)/w*150),int((y-oy)/h*100)
        return 0 if i<0 or i>=150 or j<0 or j>=100 else mask.getpixel((i,j))/255
    for row in sorted(rows,key=lambda v:points.get(v['id'],(0,3000))[1]):
        if row['id'] not in points:continue
        start=points[row['id']]
        if any(math.dist(start,line[0])<19 for line in lines):continue
        x,y=start
        label=_signed(row['delta'])
        name=row['id']
        has_name=_width(name,18)<=105
        u=math.ceil(max(83,_width(label,18)+26))
        v=math.ceil(53+(_width(name,18)+14 if has_name else 0))
        bw,bh=u+v,40
        options=[]
        for d in (25,48,78,116,165,228,305,397,490):
            for i,j in ((-1,-1),(1,-1),(-1,1),(1,1),(-1,0),(1,0),(0,-1),(0,1)):
                px=x+i*d;py=y+j*d*.66
                cx=px+i*(bw/2-15);cy=py+j*bh/2
                card=(cx-bw/2,cy-bh/2,cx+bw/2,cy+bh/2)
                if card[0]<53 or card[1]<274 or card[2]>1068 or card[3]>930:continue
                if any(_hits(card,_pad(b,9))for b in boxes):continue
                if any(_hits(card,_pad((*pt,*pt),14))for pt in points.values()):continue
                if any(_cut(edge,_pad(card,5))for edge in lines):continue
                end=(cx-i*(bw/2-15),cy-j*bh/2) if j else (cx-i*bw/2,cy)
                segment=start,end
                if any(_cut(segment,_pad(box,6))for box in boxes):continue
                if any(_cross(*segment,*edge)for edge in lines):continue
                if any(math.dist(start,v)>19 and _cut(segment,_pad((*v,*v),12))for v in points.values()):continue
                covered=sum(occupied(cx+bw*s,cy+t) for s in (-.43,-.22,0,.22,.43)for t in (-12,0,12))/15
                cost=math.dist(start,end)+covered*157+(0 if i*j else 10)
                options.append((cost,card,segment))
        if not options:continue
        _,box,seg=min(options,key=lambda opt:opt[0])
        boxes.append(box);lines.append(seg)
        p.callouts.append(dict(id=name,box=box,line=seg))
        a,b,r,t=box
        cy=(b+t)/2
        colour=GREEN if row['delta'] is None or row['delta']<=0 else ORANGE
        p.line(seg,WHITE,5,4)
        p.line(seg,INK,1.8,4)
        p.circle(x,y,8,INK,WHITE,2.8,4)
        p.circle(x,y,3.2,WHITE,g=4)
        p.r(a-1.4,b-1.4,bw+2.8,bh+2.8,WHITE,g=4)
        p.r(a,b,v,bh,INK,g=4)
        p.r(a+v,b,u,bh,WHITE,g=4)
        p.r(a+v,b,u,bh,None,INK,1.4,g=4)
        p.words(a+24,cy+6,row['num'],15,'#b2ebd6',True,'middle',37)
        if has_name:p.words(a+46,cy+6,name,18,WHITE,True)
        p.words(r-u/2,cy+6,label,18,colour,True,'middle',u-8)


def _metric(p,y,name,a,b,cap,percent):
    def fmt(z):
        return '—' if z is None else _amount(z,2 if percent else 1)+('%' if percent else '')
    p.words(1115,y,name,16,FADE,False,limit=176)
    p.words(1438,y,fmt(a),20,ORANGE,True,'end',137)
    p.words(1469,y,'→',19,FADE,False,'middle')
    p.words(1622,y,fmt(b),21,GREEN,True,'end',124)
    x=1115;w=507
    for i,(value,c) in enumerate(((a,AMBER),(b,GREEN))):
        if value is None:continue
        yy=y+11+i*7
        p.r(x,yy,w,4.8,SOFT,g=5)
        if value and cap>0:p.r(x,yy,w*value/cap,4.8,c,g=5)


def _sheet(payload,rows,allrows,images,lang,index,count):
    zh=lang=='zh'
    def t(a,b):return a if zh else b
    total=math.fsum(row['area']for row in allrows)
    if abs(total)<1.e-8:total=0.
    flow=_clean(payload.get('flow','LPS'))
    net=bool(allrows) and all(row['net'] for row in allrows)
    same=bool(payload.get('sameScale',False))
    cap=max([0]+[v for r in allrows for v in (r['qa'],r['qb']) if v is not None])
    title=t('去硬化后的径流变化','Runoff after depaving') if allrows and all(r['area']>=0 for r in allrows) else t('地表与径流变化','Surface and runoff changes')
    p=_Plate(title)
    w=p.words
    p.r(0,0,14,H,INK,g=6)
    p.r(0,0,14,214,ORANGE,g=6)
    w(54,45,'F L O W L I N E',14,INK,True)
    p.line([(188,33),(188,45)],RULE,1.4,6)
    w(205,45,'DESIGN REVIEW',14,INK,True)
    w(1622,45,t('场地方案比较','SITE COMPARISON')+'     /     A3      ·      '+f'{index:02} / {count:02}',15,INK,True,'end')
    p.line([(54,64),(1624,64)],INK,1.7,6)
    w(50,144,title,58,INK,True,limit=1020)
    name_a=payload.get('nameA')or t('初稿','Original')
    name_b=payload.get('nameB')or t('改造稿','Revision')
    w(56,193,name_a,21,ORANGE,True,limit=425)
    w(501,193,'→',23,FADE,True,'middle')
    w(541,193,name_b,21,GREEN,True,limit=517)
    label=t('等效减铺面积','Equivalent area removed') if total>=0 else t('等效增铺面积','Equivalent area added')
    if count>1 or any(r['area']<0 for r in allrows) and any(r['area']>0 for r in allrows):
        label=t('全场等效净减铺面积','Site net removal (equivalent)') if total>0 else t('全场等效净增铺面积','Site net addition (equivalent)')
        if not total:label=t('全场等效铺装净变化','Net paved area change (equivalent)')
    w(1116,110,label,18,INK,True)
    w(1622,110,str(len(allrows))+t(' 个变更分区',' changed zone' if len(allrows)==1 else ' changed zones'),16,FADE,True,'end')
    w(1112,186,_amount(total),60,GREEN if total>=0 else ORANGE,True,limit=430)
    w(1622,184,'m²',31,INK,True,'end')
    p.line([(54,216),(1624,216)],INK,1.45,6)
    p.line([(1087,239),(1087,1108)],RULE,1.3,6)
    w(55,256,t('B   改造方案','B   REVISED SITE'),21,INK,True)
    w(1065,255,t('图中标注为分区径流峰值变化率','Labels show change in local peak runoff'),16,FADE,False,'end')
    rect=p.photo(images[1],(55,288,1008,628),3)
    _leaders(p,rows,rect,images[1])
    w(1115,255,t('分区比较','ZONE COMPARISON'),19,INK,True)
    w(1462,255,'A   '+t('初稿','Before'),16,ORANGE,True,'end')
    w(1622,255,'B   '+t('改造','After'),16,GREEN,True,'end')
    if not rows:
        w(1116,356,t('未发现不透水率变化','No change in impervious cover'),24,INK,True,limit=490)
    for j,item in enumerate(rows):
        y=282+j*244
        p.line([(1115,y),(1622,y)],RULE,1.25,6)
        p.r(1115,y+22,42,35,INK,g=5)
        w(1136,y+46,item['num'],17,WHITE,True,'middle',37)
        key=item['id']
        if _width(key,13)>247:
            # Keep the differentiating middle characters of long model IDs.
            split=(len(key)+1)//2
            w(1171,y+35,key[:split],14,INK,True,limit=249)
            w(1171,y+53,key[split:],14,INK,True,limit=249)
        else:w(1171,y+48,key,26,INK,True,limit=249)
        delta=item['delta']
        w(1622,y+48,_signed(delta),29,GREEN if delta is None or delta<=0 else ORANGE,True,'end',178)
        _metric(p,y+90,t('不透水率','Impervious cover'),item['a'],item['b'],100,True)
        _metric(p,y+151,t('径流峰值','Peak')+' / '+flow,item['qa'],item['qb'],cap,False)
        w(1115,y+216,t('等效减铺','Equivalent removal') if item['area']>=0 else t('等效增铺','Equivalent addition'),16,FADE)
        w(1622,y+216,_amount(item['area'])+' m²',21,INK,True,'end',263)
    p.line([(55,946),(1065,946)],RULE,1.3,6)
    p.line([(1115,1014),(1622,1014)],RULE,1.3,6)
    if same:
        p.photo(images[0],(54,958,235,153),2)
        tx=319
        top=t('A   初稿参照','A   ORIGINAL SITE')
    else:
        tx=55
        top=t('图面读法','READING THE PLAN')
    w(tx,985,top,18,INK,True)
    basis=(t('按扣除 LID 设施后的模型面积乘以不透水率之差，折算等效面积。','Equivalent area uses model area excluding LID × change in impervious fraction.') if net else
           t('按输入分区面积与不透水率之差折算等效面积。','Equivalent area uses the supplied zone area × change in impervious fraction.'))
    w(tx,1023,basis,16,FADE,False,limit=1060-tx)
    w(tx,1058,t('引线指向变更分区，实际铺装边界和施工量需现场核实。','Pins identify zones. Confirm paving limits and construction quantities on site.'),16,FADE,False,limit=1060-tx)
    if len(p.callouts)<len(rows):
        tail=t('部分锚点缺失或过密，请按右侧分区编号核对。','Some pins are missing or too close. Use the zone IDs at right.')
        if not same:tail=t('色标不统一或未经核实，仅示改造稿。','Scales differ or are unverified. Only the revision is shown. ')+tail
    elif not same:
        tail=t('两版色标未统一，仅展示改造稿。数值比较见右表。','Scales differ or are unverified. Only the revision is shown. Compare values at right.')
    else:
        tail=t('轴测图共用色标，按右表数值核对各分区。','Both views use the same scale. Read exact values at right.')
    w(tx,1093,tail,16,INK,False,limit=1060-tx)
    note=t('峰值变化率以初稿为基准。','Peak change is relative to the original.')
    if any(r['delta'] is None for r in rows):
        note=t('初稿峰值为零或缺少数据时，变化率用横线表示。','A dash means the original peak is zero or data are missing.')
    w(1115,1053,note,16,INK,True,limit=505)
    w(1115,1088,t('各区峰值时刻可能不同，不能相加。','Local peaks may occur at different times. Do not sum.'),16,FADE,False,limit=505)
    p.line([(54,1128),(1624,1128)],INK,1.3,6)
    w(55,1160,t('条形范围','Bar ranges')+'     /     0–100%     ·     0–'+_amount(cap,1)+' '+flow,14,FADE,False,limit=795)
    w(1622,1160,t('水文设计研究     /     地表与产流','LANDSCAPE HYDROLOGY     /     SURFACE & RUNOFF'),14,INK,True,'end')
    return p


def render(payload,images,dest,lang='zh'):
    """Write a four-format A3 plate, three changed catchments per page. Return relative basenames."""
    if len(images)!=2 or images[0].size!=images[1].size:
        raise ValueError('Expected two registered images of equal size / 需两张同尺寸配准图')
    ims=tuple(im if im.mode=='RGBA' else im.convert('RGBA')for im in images)
    if any(not im.getbbox() for im in ims):raise ValueError('Artwork is empty / 轴测底图为空')
    code='en' if str(lang).lower().startswith('en') else 'zh'
    rows=_rows(payload.get('rows',()))
    folder=Path(dest)
    folder.mkdir(exist_ok=True,parents=True)
    names=[]
    count=max(1,(len(rows)+2)//3)
    for j in range(count):
        p=_sheet(payload,rows[j*3:j*3+3],rows,ims,code,j+1,count)
        stem='Flowline-Changes-'+code.upper()+('' if count==1 else f'-{j+1:02}')
        files={ext:folder/(stem+'.'+ext)for ext in ('svg','pdf','png','psd')}
        files['svg'].write_text(p.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1),'utf8')
        pdf_book(files['pdf'],[p])
        p.pixels(DPI).convert('RGB').save(files['png'],dpi=(DPI,DPI),compress_level=5)
        save_editable_psd(files['psd'],p,DPI)
        names.extend(q.name for q in files.values())
    return names

