"""Flowline local page composer. No printing, shell, external resources, or path supplied by the client.
Layout in PDF points, top-left origin. The preview uses the same measured text positions as PDF export.
"""
from __future__ import annotations
import base64, hashlib, math, re, threading
from io import BytesIO
from pathlib import Path

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from sheet import FONTS

MM=72/25.4
PAPERS={'A4':(210,297),'A3':(297,420),'Letter':(215.9,279.4),'Legal':(215.9,355.6)}
GFX={'map','chart','atlas'}
TYPES=GFX|{'rpt','inp'}
LOCK=threading.Lock()
BODY='FL7Report'
SANS='FL7Page'
MAX_PAGES=1000

def require(ok,msg='页面设置无效 / Invalid page settings'):
    if not ok:raise ValueError(msg)

def fonts():
    registered=pdfmetrics.getRegisteredFontNames()
    for name,files in [(SANS,['msyh.ttc','simhei.ttf']),(BODY,['consola.ttf','cour.ttf'])]:
        if name in registered:continue
        candidate=next((FONTS/f for f in files if (FONTS/f).is_file()),None)
        if candidate is not None:pdfmetrics.registerFont(TTFont(name,str(candidate)))
        elif name==SANS:raise ValueError('未找到微软雅黑或黑体 / Chinese system font missing')

def number(v,lo,hi):
    require(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi)
    return float(v)

def text(s,limit):
    require(type(s) is str and len(s)<=limit and not re.search(r'[\x00-\x08\x0b\x0e-\x1f\x7f]',s),
            '文字含不支持的字符或长度超限 / Unsupported characters or text length')
    return s

def image_data(data,w,h):
    prefix='data:image/png;base64,'
    require(type(data) is str and data.startswith(prefix) and len(data)<48*1024**2,'图形过大或非 PNG / Invalid or oversized PNG')
    try:
        buf=BytesIO(base64.b64decode(data[len(prefix):],validate=True))
        im=Image.open(buf,formats=['PNG'])
        require(im.size==(w,h) and getattr(im,'n_frames',1)==1 and im.mode in ('RGB','RGBA'))
        im.load()
        if im.mode=='RGBA':
            flat=Image.new('RGB',im.size,'white');flat.paste(im,mask=im.getchannel('A'));im=flat
        # Strip metadata and never hand the renderer an arbitrary file location.
        return ImageReader(Image.frombytes('RGB',im.size,im.tobytes()))
    except Exception as ex:
        raise ValueError('图形内容或尺寸无效 / Invalid PNG data or dimensions') from ex

def text_rows(raw,point,usable,auto):
    # Use a fixed-width Latin font for SWMM's aligned report columns. Keep all spaces,
    # explicit page separators and blank lines. CJK lines use a separate measured font.
    require(bool(raw.strip()),'内容为空 / Nothing to print')
    raw=raw.replace('\r\n','\n').replace('\r','\n')
    require(raw.count('\n')<150000 and raw.count('\f')<MAX_PAGES,'报告过长，请分段导出 / Split this long report first')
    mono=BODY if BODY in pdfmetrics.getRegisteredFontNames() else 'Courier'
    cell=pdfmetrics.stringWidth('0',mono,1)
    prepared=[]
    natural=0
    for part in raw.split('\f'):
        group=[]
        for line in part.splitlines():
            line=line.expandtabs(8)
            require(len(line)<=32768,'单行过长 / Input line too long')
            font=mono if line.isascii() else SANS
            width=cell*len(line) if font==mono else pdfmetrics.stringWidth(line,font,1)
            natural=max(natural,width)
            group.append((line,font,width))
        prepared.append(group)
    size=min(point,max(6,usable/(natural or 1))) if auto else point
    if abs(size-point)<1e-5:size=point
    wraps=0
    pages=[]
    for group in prepared:
        out=[]
        for rawline,font,width in group:
            if width*size<=usable+.001:out.append((rawline,font));continue
            wraps+=1
            start=0
            if font==mono:
                n=max(1,int(usable/(cell*size)))
                for p in range(0,len(rawline),n):out.append((rawline[p:p+n],font))
            else:
                advance=0.
                for pos,c in enumerate(rawline):
                    w=pdfmetrics.stringWidth(c,font,size)
                    if advance+w>usable:
                        out.append((rawline[start:pos],font));start=pos;advance=0.
                    advance+=w
                out.append((rawline[start:],font))
        pages.append(out)
    return pages,size,wraps

class Layout:
    def __init__(self,a):
        fonts()
        require(isinstance(a,dict))
        self.kind=a.get('kind');self.paper=a.get('paper','A4')
        require(self.kind in TYPES and self.paper in PAPERS)
        w,h=PAPERS[self.paper]
        if a.get('landscape') is True:w,h=h,w
        self.w,self.h=w*MM,h*MM
        margins=a.get('margins',[12,13,12,13])
        require(type(margins) is list and len(margins)==4)
        l,t,r,b=[number(v,0,120)*MM for v in margins]
        self.margins=(l,t,r,b)
        self.left=l;self.right=self.w-r
        self.head=text(a.get('header',''),128).strip()
        self.foot=text(a.get('footer',''),128).strip()
        self.num=a.get('numbers','br')
        self.ahead=a.get('headerAlign','l');self.afoot=a.get('footerAlign','l')
        require('\n' not in self.head+self.foot and '\r' not in self.head+self.foot and '\f' not in self.head+self.foot)
        require(self.num in ['none','tl','tc','tr','bl','bc','br'] and self.ahead in ('l','c','r') and self.afoot in ('l','c','r'))
        self.top=t+(26 if self.head or self.num[0]=='t' else 0)
        self.bottom=self.h-b-(22 if self.foot or self.num[0]=='b' else 0)
        self.usable=self.right-l
        height=self.bottom-self.top
        require(height>50*MM and self.usable>50*MM,'页边距过大，请至少留出 50 × 50 mm / Leave at least 50 × 50 mm for content')
        self.zone=[self.left,self.top,self.usable,height]
        self.count=1;self.wraps=0;self.size=None;self.dpi=None;self.image=None
        self.frame=a.get('frame') is True
        if self.kind in GFX:
            iw=a.get('width');ih=a.get('height')
            require(type(iw) is int and type(ih) is int and 1<=iw<=9600 and 1<=ih<=9600 and iw*ih<=16000000,
                    '图形尺寸无效或超过 1600 万像素 / Invalid graphic or over 16 megapixels')
            factor=number(a.get('scale',100),20,100)/100
            pad=4 if self.frame else 0
            k=min((self.usable-2*pad)/iw,(height-2*pad)/ih)*factor
            self.pixels=(iw,ih)
            self.image=[l+(self.usable-iw*k)/2,self.top+(height-ih*k)/2,iw*k,ih*k]
            self.dpi=round(72/k)
        else:
            source=text(a.get('text',''),5*1024*1024)
            pp=number(a.get('size',9),6,16)
            parts,self.size,self.wraps=text_rows(source,pp,self.usable-8,a.get('auto') is not False)
            self.leading=self.size*1.33
            lines=int((height-8)/self.leading)
            self.blocks=[]
            for part in parts:
                for index in range(0,max(len(part),1),lines):self.blocks.append(part[index:index+lines])
            self.count=len(self.blocks)
            require(self.count<=MAX_PAGES,'超过 1000 页，请分段导出 / Over 1000 pages. Split the text first.')
        self.page(1)

    def page(self,index):
        require(type(index) is int and 1<=index<=self.count)
        drawing=[]
        def put(x,y,s,point,font,ink):
            if s:
                drawing.append([x,y,s,point,'sans' if font==SANS else 'mono',ink,pdfmetrics.stringWidth(s,font,point)])
        for key,s,align,target,size in [('t',self.head,self.ahead,self.top-13,11),('b',self.foot,self.afoot,self.bottom+16,9)]:
            if self.num.startswith(key):
                ns=f'{index} / {self.count}'
                nsize=9;nwidth=pdfmetrics.stringWidth(ns,SANS,nsize)
                xp=self.left+(self.usable-nwidth)*{'l':0,'c':.5,'r':1}[self.num[1]]
                put(xp,target,ns,nsize,SANS,'#486574')
                # If both controls request the same side, keep the page number in its
                # requested slot and align the caption inside the remaining space.
                gap=13
                if self.num[1]=='c':
                    start,end=(xp+nwidth+gap,self.right) if align=='r' else (self.left,xp-gap)
                elif self.num[1]=='l':start,end=xp+nwidth+gap,self.right
                else:start,end=self.left,xp-gap
            else:start,end=self.left,self.right
            if not s:continue
            pt=min(size,(end-start)/(pdfmetrics.stringWidth(s,SANS,1)or 1))
            require(pt>=6,'页眉或页脚太长，请缩短文字或移动页码 / Shorten the header or footer, or move the page number.')
            dx=(end-start-pdfmetrics.stringWidth(s,SANS,pt))*{'l':0,'c':.5,'r':1}[align]
            put(start+dx,target,s,pt,SANS,'#143f45' if key=='t' else '#486574')
        if self.kind not in GFX:
            for j,(s,font) in enumerate(self.blocks[index-1]):
                put(self.left+4,self.top+4+self.size+j*self.leading,s,self.size,font,'#172e3c')
        return dict(page=index,total=self.count,width=self.w,height=self.h,
                    zone=self.zone,margins=self.margins,frame=self.frame,lines=drawing,image=self.image,
                    size=self.size,wrapped=self.wraps,dpi=self.dpi,head=bool(self.head or self.num[0]=='t'),foot=bool(self.foot or self.num[0]=='b'))

    def pdf(self,a):
        first=a.get('first',1);last=a.get('last',self.count)
        require(type(first) is int and type(last) is int and 1<=first<=last<=self.count,'页码范围无效 / Invalid page range')
        image=image_data(a.get('png'),*self.pixels) if self.image else None
        buf=BytesIO()
        c=canvas.Canvas(buf,pagesize=(self.w,self.h),pageCompression=1,invariant=1)
        c.setTitle('Flowline — '+self.kind.upper());c.setAuthor('Flowline');c.setCreator('Flowline SWMM Studio')
        for index in range(first,last+1):
            pg=self.page(index);c.setLineWidth(.55);c.setStrokeColorRGB(.66,.74,.75)
            if pg['head']:c.line(self.left,self.h-self.top+6,self.right,self.h-self.top+6)
            if pg['foot']:c.line(self.left,self.h-self.bottom-6,self.right,self.h-self.bottom-6)
            if self.frame:c.rect(self.left,self.h-self.bottom,self.usable,self.bottom-self.top)
            if image:
                x,y,w,h=self.image;c.drawImage(image,x,self.h-y-h,w,h)
            for x,y,s,pt,font,ink,_ in pg['lines']:
                c.setFillColor(ink)
                face=SANS if font=='sans' else BODY if BODY in pdfmetrics.getRegisteredFontNames() else 'Courier'
                c.setFont(face,pt);c.drawString(x,self.h-y,s)
            c.showPage()
        c.save()
        return buf.getvalue()

def dispatch(app,a):
    """Public API accepts print settings and graphic bytes or text, never a destination."""
    if isinstance(a,dict) and a.get('op') in ('deviceList','deviceInfo'):
        from printer7 import installed,capabilities
        return installed() if a['op']=='deviceList' else capabilities(a.get('device'))
    require(isinstance(a,dict) and a.get('op') in ('preview','save','printer'))
    with LOCK:
        layout=Layout(a)
        if a['op']=='preview':
            i=a.get('page',1)
            require(type(i) is int)
            return layout.page(min(layout.count,max(1,i)))
        if app._printing:raise RuntimeError('已有导出任务 / Export in progress')
        app._printing=True
        try:
            if a['op']=='printer':
                from printer7 import submit
                return submit(app,layout,a)
            data=layout.pdf(a)
            target=app._ask('pdf','Flowline PDF','Flowline-'+layout.kind.upper()+'.pdf')
            if not target:return None
            require(Path(target).suffix.lower()=='.pdf')
            try:
                with Path(target).open('xb') as f:f.write(data)
            except FileExistsError as ex:
                raise ValueError('请另选未使用的 PDF 文件名 / Choose a new PDF filename') from ex
            return dict(file=Path(target).name,count=a.get('last',layout.count)-a.get('first',1)+1,
                        size=len(data),sha256=hashlib.sha256(data).hexdigest())
        finally:app._printing=False
