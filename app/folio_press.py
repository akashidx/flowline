"""Vector and layered print exports for one 840 × 594 mm landscape sheet."""
from __future__ import annotations
from copy import copy
from io import BytesIO
from pathlib import Path
import os
import re
import zlib

import resvg_py
from PIL import Image
import native_psd
from sheet import FONTS, W, H

__all__=['write']
MM=(840,594)
DPI=150
SIZE=tuple(round(length*DPI/25.4) for length in MM)
NAMES=('Folio.png','Folio.pdf','Folio.svg','Folio.psd')


def _copy(sheet):
    """Keep caller geometry unchanged and use SVG whitespace rules in all formats."""
    if (W,H)!=(1680,1188) or len(sheet.groups)!=7 or list(sheet.groups)[-1]!='07 Type':
        raise ValueError('请核对画布与七组图层 / Expected a landscape Sheet with 07 Type last')
    page=copy(sheet)
    page.groups=sheet.groups.copy()
    for name,ops in sheet.groups.items():
        if name!='07 Type':
            if any(op[0] not in ('rect','circle','polygon','polyline') for op in ops):
                raise ValueError('请把文字放在 07 Type / Place text in 07 Type')
            continue
        clean=[]
        for kind,p,fill,stroke,width in ops:
            if kind!='text':raise ValueError('07 Type 仅放文字 / Text only in 07 Type')
            x,y,text,size,bold,align=p
            text=re.sub(r'[ \t\r\n]+',' ',text).strip(' ')
            if not text: continue
            if align not in ('start','middle','end'):
                raise ValueError('无效文字锚点 / Invalid text anchor')
            clean.append((kind,(x,y,text,size,bold,align),fill,stroke,width))
        if not clean:raise ValueError('缺少可编辑文字 / No editable labels')
        page.groups[name]=clean
    return page


def _svg(page,layer=None):
    source=page.svg(layer)
    head,sep,tail=source.partition('>')
    if not sep or not head.startswith('<svg ') or 'viewBox="0 0 1680 1188"' not in head:
        raise ValueError('请检查 SVG 版心 / Invalid sheet viewBox')
    head=re.sub(r'\s+(?:width|height|preserveAspectRatio)="[^"]*"','',head)
    if layer is None:
        size=f'width="{MM[0]}mm" height="{MM[1]}mm"'
    else:
        # Round the two physical extents independently. resvg width-only mode
        # otherwise adds a 3509th row, shifting editable type caches by a pixel.
        size=f'width="{SIZE[0]}" height="{SIZE[1]}" preserveAspectRatio="none"'
    return head+' '+size+'>'+tail


def _pdf(stream,page):
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for tag,font in [('FLR','msyh.ttc'),('FLB','msyhbd.ttc')]:
        if tag not in pdfmetrics.getRegisteredFontNames():
            file=FONTS/font
            if not file.is_file():file=FONTS/'simhei.ttf'
            pdfmetrics.registerFont(TTFont(tag,str(file)))
    c=canvas.Canvas(stream,pagesize=(MM[0]*mm,MM[1]*mm),pageCompression=1)
    c.setTitle('Flowline | '+page.title)
    c.setAuthor('Flowline SWMM Studio')
    c.bookmarkPage('folio')
    c.addOutlineEntry(page.title,'folio')
    # Sheet.pdf() draws a full A3 on the current graphics transform and calls
    # showPage(). The parent graphics state doubles both text and vectors.
    c.scale(2.,2.)
    page.pdf(c)
    c.save()


class _Packed:
    """Read-only RGBA tile for the native_psd writer's strip-based RLE.

    Holding six full-sized 17 MP layers would occupy up to 400 MiB before
    text and preview compositing. Keep only independent compressed strips.
    """
    stripe=96
    def __init__(self,image,box):
        x,y,r,b=box
        self.size=(r-x,b-y)
        self.parts=[]
        for top in range(y,b,self.stripe):
            with image.crop((x,top,r,min(top+self.stripe,b))) as tile:
                self.parts.append(zlib.compress(tile.tobytes(),1))

    def crop(self,box):
        x,y,r,b=box
        if x or r!=self.size[0] or not 0<=y<b<=self.size[1]:
            raise ValueError('Expected a full-width PSD stripe')
        a=(y//self.stripe)*self.stripe
        raw=b''.join(zlib.decompress(self.parts[j])
                     for j in range(y//self.stripe,(b-1)//self.stripe+1))
        return Image.frombytes('RGBA',(r,b-y),raw[(y-a)*r*4:(b-a)*r*4])


def _layers(page):
    records=[]
    merged=None
    fonts=[str(FONTS/f)for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf')
           if (FONTS/f).is_file()]
    for name,ops in page.groups.items():
        if not ops:
            # A sheet with no terrain still retains each named source group.
            records.append(native_psd._Layer(name,Image.new('RGBA',(1,1))))
            continue
        with Image.open(BytesIO(resvg_py.svg_to_bytes(svg_string=_svg(page,name),
                font_files=fonts,skip_system_fonts=bool(fonts),font_family='Microsoft YaHei')))as source:
            if source.size!=SIZE:raise ValueError('绘图尺寸不符 / Unexpected raster extent')
            image=source if source.mode=='RGBA'else source.convert('RGBA')
            image.load()
            if merged is None:merged=image.copy()
            else:merged.alpha_composite(image)
            if name=='07 Type':
                labels=list(native_psd._stripes(ops,SIZE))
                native_psd._exact_cache(labels,image)
                records.extend((native_psd._open_group(),*labels,native_psd._close_group(name)))
            else:
                box=image.getbbox(alpha_only=True) or (0,0,1,1)
                records.append(native_psd._Layer(name,_Packed(image,box),box[:2]))
            if image is not source:image.close()
    if merged is None or merged.getextrema()[3][0]!=255:
        raise ValueError('底纸需要不透明 / Expected opaque paper')
    return records,merged


def write(folder,sheet):
    """Write exactly Folio.png/.pdf/.svg/.psd in a fresh destination."""
    root=Path(folder).resolve(strict=True)
    if not root.is_dir():raise NotADirectoryError(root)
    png,pdf,svg,psd=(root/name for name in NAMES)
    if any(os.path.lexists(root/name) for name in NAMES):
        raise FileExistsError('已有同名总图，请选择新目录 / Folio file already exists')
    page=_copy(sheet)
    vector=_svg(page)
    records,merged=_layers(page)
    with merged:
        with pdf.open('xb') as f:_pdf(f,page)
        with svg.open('x',encoding='utf8',newline='') as f:f.write(vector)
        with png.open('xb') as f:merged.save(f,format='PNG',dpi=(DPI,DPI))
        with psd.open('xb') as f:native_psd._write(f,records,merged,DPI)
    return list(NAMES)
