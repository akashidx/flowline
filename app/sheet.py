"""Editable SVG, vector PDF and layered PSD output for A-series landscape sheets."""
from collections import OrderedDict
from pathlib import Path
from html import escape
from io import BytesIO
import os,math,base64
W,H=1680,1188
FONTS=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
def fit(s,n):
    s=str(s)
    width=lambda s:sum(1.0 if ord(c)>255 else .58 for c in s)
    if width(s)<=n:return s
    while s and width(s)>n-1:s=s[:-1]
    return s+'…'
def n(x):return f'{x:.3f}'.rstrip('0').rstrip('.')
def f(v):return v or 'none'
class Sheet:
    def __init__(self,title):
        self.title=title
        self.groups=OrderedDict((k,[]) for k in ('01 Paper','02 Grid','03 Catchments','04 Network','05 Map labels','06 Charts','07 Type'))
        self.r(0,0,W,H,'#ffffff',g=1)
    def add(self,g,typ,p,fill,line=None,w=1):
        list(self.groups.values())[g-1].append((typ,p,fill,line,w))
    def r(self,x,y,w,h,c,line=None,sw=1,g=6):
        self.add(g,'rect',(x,y,w,h),c,line,sw)
    def circle(self,x,y,r,c,line=None,sw=1,g=4):
        self.add(g,'circle',(x,y,r),c,line,sw)
    def poly(self,pts,c,line=None,sw=1,g=3):
        if len(pts)>=3:self.add(g,'polygon',pts,c,line,sw)
    def line(self,pts,c='#d8e4e6',w=1,g=6):
        if len(pts)>=2:self.add(g,'polyline',pts,None,c,w)
    def text(self,x,y,s,size=16,c='#173647',bold=False,align='start',g=7,limit=0):
        if limit:s=fit(s,limit/size)
        self.add(g,'text',(x,y,str(s),size,bool(bold),align),c)
    def svg(self,only=None):
        lines=[f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">','<title>'+escape(self.title)+'</title>']
        for k,cmd in self.groups.items():
            if only and k!=only:continue
            lines.append(f'<g id="layer{k[:2]}" inkscape:groupmode="layer" inkscape:label="{k}" stroke-linejoin="round" stroke-linecap="round">')
            for t,p,col,st,sw in cmd:
                if t=='text':
                    x,y,s,size,bold,a=p
                    lines.append(f'<text x="{n(x)}" y="{n(y)}" font-size="{size}" font-family="Microsoft YaHei, Segoe UI, sans-serif" font-weight="{700 if bold else 400}" text-anchor="{a}" fill="{col}">{escape(s)}</text>')
                    continue
                if t in ('circle','rect'):
                    attr=' '.join(key+'="'+n(v)+'"' for key,v in zip(('cx','cy','r') if t=='circle' else ('x','y','width','height'),p))
                else:attr='points="'+' '.join(n(x)+','+n(y) for x,y in p)+'"'
                lines.append(f'<{t} {attr} fill="{f(col)}" stroke="{f(st)}" stroke-width="{n(sw)}"/>')
            lines.append('</g>')
        return ''.join(lines)+'</svg>'
    def pixels(self,dpi,only=None):
        from PIL import Image
        import resvg_py
        w=round(420/25.4*dpi)
        files=[str(q) for q in [FONTS/'msyh.ttc',FONTS/'msyhbd.ttc',FONTS/'segoeui.ttf',FONTS/'segoeuib.ttf'] if q.is_file()]
        data=resvg_py.svg_to_bytes(svg_string=self.svg(only),width=w,font_files=files,skip_system_fonts=bool(files),font_family='Microsoft YaHei')
        with Image.open(BytesIO(data)) as im:return im.convert('RGBA')
    def psd(self,p,dpi):
        from layered import save_psd
        layers=[(k,self.pixels(dpi,k)) for k,ops in self.groups.items() if ops]
        save_psd(p,layers,dpi=dpi)
    def pdf(self,c):
        from reportlab.lib.colors import toColor as HexColor
        scale=420*72/25.4/W
        c.saveState();c.scale(scale,scale);c.setLineJoin(1);c.setLineCap(1)
        for ops in self.groups.values():
            for t,p,col,line,sw in ops:
                if col:c.setFillColor(HexColor(col))
                if line:c.setStrokeColor(HexColor(line));c.setLineWidth(sw)
                kw=dict(fill=int(bool(col)),stroke=int(bool(line)))
                if t=='text':
                    x,y,s,size,bold,a=p;c.setFont('FLB' if bold else 'FLR',size)
                    {'start':c.drawString,'middle':c.drawCentredString,'end':c.drawRightString}[a](x,H-y,s)
                elif t=='rect':c.rect(p[0],H-p[1]-p[3],p[2],p[3],**kw)
                elif t=='circle':c.circle(p[0],H-p[1],p[2],**kw)
                else:
                    path=c.beginPath();path.moveTo(p[0][0],H-p[0][1])
                    for x,y in p[1:]:path.lineTo(x,H-y)
                    if t=='polygon':path.close()
                    c.drawPath(path,**kw)
        c.restoreState();c.showPage()

def pdf_book(path,sheets):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for name,file in [('FLR','msyh.ttc'),('FLB','msyhbd.ttc')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            q=FONTS/file
            if not q.is_file():q=FONTS/'simhei.ttf'
            pdfmetrics.registerFont(TTFont(name,str(q)))
    c=canvas.Canvas(str(path),pagesize=(420*72/25.4,297*72/25.4),pageCompression=1)
    c.setTitle('Flowline | '+sheets[0].title);c.setAuthor('Flowline SWMM Studio')
    for i,page in enumerate(sheets):
        c.bookmarkPage('sheet'+str(i));c.addOutlineEntry(page.title,'sheet'+str(i));page.pdf(c)
    c.save()

