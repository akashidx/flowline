"""A1 portrait output for Sheet layouts. 4 units/mm, positive y points down.
Requires sheet.py, native_psd.py, layered.py and their normal runtime dependencies.
No browser, host DTP program or network access.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from html import escape
from io import BytesIO
import math
from pathlib import Path
import re
import struct
import zlib

from PIL import Image, ImageColor
from sheet import Sheet, W as SW, H as SH, FONTS

MM = (594, 841)
W, H = (v * 4 for v in MM)
PT = 72 / 25.4
PAGE = (0, 0, W, H)
BAND = 4_000_000
FAMILIES = 'Microsoft YaHei, Segoe UI, sans-serif'
FILES = [str(FONTS / f) for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf')
         if (FONTS / f).is_file()]
FORMATS = ('pdf','png','svg','psd','native')
NS = ('xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')


def _clean(s):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(s))


def _txt(s):
    return re.sub('[ \t\r\n]+', ' ', _clean(s)).strip(' ')


def _color(col):
    if not col or col == 'none':
        return None
    rgb = ImageColor.getrgb(str(col))
    if len(rgb) != 3:
        raise ValueError('Use an RGB color for vector primitives, or use an RGBA image')
    return '#%02x%02x%02x' % rgb


def _n(v):
    if not math.isfinite(v):
        raise ValueError('Non-finite coordinate')
    return f'{v:.6f}'.rstrip('0').rstrip('.')


def _rect(x, y, w, h):
    if not all(math.isfinite(n) for n in (x,y,w,h)) or min(w,h) <= 0:
        raise ValueError('Expected a finite (x,y,width,height) with positive dimensions')
    return x, y, x + w, y + h


def _intersect(a,b):
    return max(a[0],b[0]), max(a[1],b[1]), min(a[2],b[2]), min(a[3],b[3])


def _empty(box):
    return box[2] <= box[0] or box[3] <= box[1]


def _px(dpi):
    if not math.isfinite(dpi) or dpi <= 0:
        raise ValueError('DPI must be positive and finite')
    wh = tuple(round(mm / 25.4 * dpi) for mm in MM)
    if min(wh) < 1 or max(wh) > 30000:
        raise ValueError('Resolution outside PSD limits')
    return wh


class _Op(tuple):
    """Retain the five-item Sheet command protocol and optional source crop."""
    clip = None
    image = None


@dataclass(frozen=True)
class _Asset:
    name: str
    data: bytes


def _image(path):
    if isinstance(path, Image.Image):
        im, name = path, Path(getattr(path,'filename','') or 'Image').stem
    else:
        if isinstance(path, (bytes,bytearray)):
            raw, name = bytes(path), 'Image'
        else:
            path = Path(path)
            raw, name = path.read_bytes(), path.stem
        with Image.open(BytesIO(raw), formats=['PNG']) as png:
            if getattr(png,'n_frames',1) != 1:
                raise ValueError('A static PNG is required')
            png.load()
            if png.mode == 'RGBA':
                return _Asset(_txt(name),raw)
            im = png.convert('RGBA')
    buf = BytesIO()
    im.convert('RGBA').save(buf, format='PNG')
    return _Asset(_txt(name), buf.getvalue())


def _copy(op, s=1, dx=0, dy=0, clip=None):
    t,p,c,l,w = op
    def pt(x,y):
        return x*s + dx, y*s + dy
    if t == 'text':
        x,y,text,size,bold,align = p
        if align not in ('start','middle','end') or size <= 0:
            raise ValueError('Expected a positive font size and start, middle or end alignment')
        q = (*pt(x,y), _txt(text), size*s, bool(bold), align)
    elif t == 'rect' or t == 'image':
        q = (*pt(*p[:2]), p[2]*s, p[3]*s)
    elif t == 'circle':
        q = (*pt(*p[:2]), p[2]*s)
    elif t in ('polygon','polyline'):
        q = tuple(pt(x,y) for x,y in p)
    else:
        raise ValueError('Unsupported Sheet command '+str(t))
    out = _Op((t, q, _color(c), _color(l), w*s))
    out.image = getattr(op,'image',None)
    inherited = getattr(op,'clip',None)
    if inherited is not None:
        a,b,d,e = inherited
        inner = (*pt(a,b),*pt(d,e))
        clip = _intersect(inner,clip) if clip is not None else inner
    out.clip = clip
    return out


def _group(names, g):
    if isinstance(g,str) and g in names:
        return g
    if isinstance(g,int) and 1 <= g <= len(names):
        return tuple(names)[g-1]
    raise ValueError(f'Unknown layer {g!r}')


def _groups(names, seq, default):
    if seq is None:
        return set(default)
    if isinstance(seq,(str,int)):
        seq = (seq,)
    return {_group(names,k) for k in seq}


class Poster(Sheet):
    width, height = W, H
    def __init__(self,title):
        super().__init__(_clean(title))
        self.groups['01 Paper'].clear()
        self.r(0, 0, W, H, '#ffffff', g=1)

    def add(self,g,typ,p,fill,line=None,w=1):
        self.groups[_group(self.groups,g)].append(_copy((typ,p,fill,line,w)))


    def dashed_line(self,pts,c='#d8e4e6',w=1,g=6,*,dash=14,gap=9):
        """Emit ordinary polylines so all Sheet backends preserve dash lengths through bends."""
        if not all(math.isfinite(v) and v>0 for v in (dash,gap,w)):
            raise ValueError('Line width, dash and gap must be positive and finite')
        points=iter(pts)
        start=next(points,None)
        if start is None:return
        active=True
        remaining=dash
        path=[start]
        for end in points:
            u,v=start
            dx,dy=end[0]-u,end[1]-v
            span=math.hypot(dx,dy)
            if not math.isfinite(span):
                raise ValueError('Non-finite dash coordinates')
            done=0.
            while done<span-1e-8:
                amount=min(remaining,span-done)
                done+=amount
                point=(u+dx*done/span,v+dy*done/span)
                if active:path.append(point)
                remaining-=amount
                if remaining<1e-8:
                    if active and len(path)>1:self.line(path,c,w,g)
                    active=not active
                    path=[point] if active else []
                    remaining=dash if active else gap
            start=end
        if active and len(path)>1:self.line(path,c,w,g)

    def image(self,path,x,y,w,h,g=3):
        """Place a PNG file, PNG bytes or a PIL image at the given destination rectangle."""
        key = _group(self.groups,g)
        _rect(x,y,w,h)
        op = _Op(('image',(x,y,w,h),None,None,1))
        op.image = _image(path)
        self.groups[key].append(op)
        return self

    def add_sheet(self,sheet,x,y,scale,*,crop=None,groups=None,exclude=None,
                  skip_paper=False,g=None):
        """Copy selected source groups. crop = source x,y,w,h. x,y locate crop's top left."""
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError('Scale must be positive and finite')
        src = getattr(sheet,'width',SW),getattr(sheet,'height',SH)
        u,v,w,h = (0,0,*src) if crop is None else crop
        _rect(u,v,w,h)
        dx,dy = x-u*scale, y-v*scale
        window = _intersect(_rect(x,y,w*scale,h*scale),
                            _rect(dx,dy,src[0]*scale,src[1]*scale))
        if _empty(_intersect(window,PAGE)):
            return self
        keep = _groups(sheet.groups,groups,sheet.groups) - _groups(sheet.groups,exclude,())
        if skip_paper:
            keep.discard(next(iter(sheet.groups)))
        if g is not None:
            target = _group(self.groups,g)
        for name,ops in list(sheet.groups.items()):
            if name not in keep:
                continue
            dest = self.groups.setdefault(name if g is None else target,[])
            for old in list(ops):
                op = _copy(old,scale,dx,dy,window)
                if not _empty(_intersect(_bounds(op),window)):
                    dest.append(op)
        return self

    def svg(self,only=None):
        only = _group(self.groups,only) if only is not None else None
        page = [f'<svg width="{MM[0]}mm" height="{MM[1]}mm" viewBox="0 0 {W} {H}" {NS}>',
                '<title>'+escape(self.title)+'</title>']
        clips, body = {}, []
        for i,(name,ops) in enumerate(self.groups.items(),1):
            if only is not None and name != only:
                continue
            body.append(f'<g id="layer{i:02d}" inkscape:groupmode="layer" '
                        f'inkscape:label="{escape(_clean(name))}" stroke-linejoin="round" stroke-linecap="round">')
            body.append(_elements(ops,clips))
            body.append('</g>')
        return ''.join(page)+_defs(clips)+''.join(body)+'</svg>'

    def pixels(self,dpi,only=None):
        """RGBA preview, optionally isolated to one named or numbered group."""
        only = _group(self.groups,only) if only is not None else None
        return _render(self,dpi,only=only)[0]

    def pdf(self,c):
        """Draw and finish one A1 page in a ReportLab canvas."""
        _pdf(self,c)

    def psd(self,path,dpi=100,native=True):
        result = self.save(Path(path).parent,Path(path).stem,dpi,('psd','native') if native else ('psd',))
        return result

    def save(self,folder,stem,dpi=100,formats=FORMATS):
        if isinstance(formats,str):
            formats = (formats,)
        fmt = {f.lower() for f in formats}
        if not fmt or fmt.difference(FORMATS):
            raise ValueError('Unknown format or empty selection')
        if 'native' in fmt:
            fmt.add('psd')
        if not stem or Path(stem).name != stem or stem in ('.','..'):
            raise ValueError('Use a filename stem without a directory')
        width,height = _px(dpi)
        folder = Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        paths = {ext:folder/(stem+'.'+ext) for ext in FORMATS[:-1] if ext in fmt}
        stats = dict(files={k:str(v) for k,v in paths.items()},width=width,height=height,
                     dpi=dpi,editable_text_layers=0,clipped_text_layers=0)
        if 'svg' in fmt:
            paths['svg'].write_text(self.svg(), encoding='utf-8')
        if 'pdf' in fmt:
            from reportlab.pdfgen import canvas
            c = canvas.Canvas(str(paths['pdf']), pagesize=tuple(mm*PT for mm in MM),
                              pageCompression=1,pdfVersion=(1,4))
            c.setTitle(self.title)
            c.setAuthor('Flowline SWMM Studio')
            self.pdf(c)
            c.save()
        if 'psd' in fmt:
            with paths['psd'].open('wb') as fp:
                merged,detail = _render(self,dpi,fp=fp,native='native' in fmt)
            stats.update(detail)
        elif 'png' in fmt:
            merged = self.pixels(dpi)
        if 'png' in fmt:
            merged.save(paths['png'],dpi=(dpi,dpi),compress_level=4)
        return stats


def _xywh(p):
    return ' '.join(f'{k}="{_n(v)}"' for k,v in zip(('x','y','width','height'),p))


def _defs(clips):
    lines = ['<defs>']
    for (x,y,r,b),key in clips.items():
        lines.append(f'<clipPath id="{key}" clipPathUnits="userSpaceOnUse">'
                     f'<rect {_xywh((x,y,r-x,b-y))}/></clipPath>')
    return ''.join(lines)+'</defs>'


def _elements(ops,clips):
    result = []
    for op in ops:
        t,p,col,stroke,sw = op
        a = ''
        clip = getattr(op,'clip',None)
        if clip is not None:
            code = clips.setdefault(clip,'crop'+str(len(clips)+1))
            a = f' clip-path="url(#{code})"'
        if t == 'text':
            x,y,text,size,bold,align = p
            result.append(f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}" '
                          f'font-family="{FAMILIES}" font-weight="{700 if bold else 400}" '
                          f'text-anchor="{align}" fill="{col}"{a}>{escape(text)}</text>')
        elif t == 'image':
            data = base64.b64encode(op.image.data).decode('ascii')
            result.append(f'<image {_xywh(p)} preserveAspectRatio="none"{a} '
                          f'xlink:href="data:image/png;base64,{data}"/>')
        else:
            if t == 'circle':
                geo = f'cx="{_n(p[0])}" cy="{_n(p[1])}" r="{_n(p[2])}"'
            elif t == 'rect':
                geo = _xywh(p)
            else:
                geo = 'points="'+' '.join(_n(x)+','+_n(y) for x,y in p)+'"'
            result.append(f'<{t} {geo} fill="{col or "none"}" stroke="{stroke or "none"}" '
                          f'stroke-width="{_n(sw)}"{a}/>')
    return ''.join(result)


def _pdf(poster,c):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.colors import HexColor
    from reportlab.lib.utils import ImageReader
    for name,file in [('FLR','msyh.ttc'),('FLB','msyhbd.ttc')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            path = FONTS/file
            if not path.is_file():
                path = FONTS/'simhei.ttf'
            pdfmetrics.registerFont(TTFont(name,str(path)))
    c.setPageSize(tuple(mm*PT for mm in MM))
    c.saveState()
    c.scale(PT/4,PT/4)
    c.setLineJoin(1)
    c.setLineCap(1)
    for ops in poster.groups.values():
        active = None
        for op in ops:
            t,p,col,line,sw = op
            clip = getattr(op,'clip',None)
            if active != clip:
                if active is not None:
                    c.restoreState()
                active = clip
                if clip is not None:
                    x,y,r,b = clip
                    c.saveState()
                    path = c.beginPath()
                    path.rect(x,H-b,r-x,b-y)
                    c.clipPath(path,stroke=0,fill=0)
            if col:
                c.setFillColor(HexColor(col))
            if line:
                c.setStrokeColor(HexColor(line))
                c.setLineWidth(sw)
            kw = dict(fill=int(bool(col)),stroke=int(bool(line)))
            if t == 'text':
                x,y,text,size,bold,align = p
                c.setFont('FLB' if bold else 'FLR',size)
                {'start':c.drawString,'middle':c.drawCentredString,
                 'end':c.drawRightString}[align](x,H-y,text)
            elif t == 'rect':
                x,y,w,h = p
                c.rect(x,H-y-h,w,h,**kw)
            elif t == 'circle':
                c.circle(p[0],H-p[1],p[2],**kw)
            elif t == 'image':
                x,y,w,h = p
                c.drawImage(ImageReader(BytesIO(op.image.data)),x,H-y-h,w,h,mask='auto')
            else:
                path = c.beginPath()
                path.moveTo(p[0][0],H-p[0][1])
                for x,y in p[1:]:
                    path.lineTo(x,H-y)
                if t == 'polygon':
                    path.close()
                c.drawPath(path,fillMode=1,**kw)
        if active is not None:
            c.restoreState()
    c.restoreState()
    c.showPage()


def _bounds(op, use_clip=True):
    """A conservative vector envelope, before raster fringe padding."""
    typ,p,_,stroke,sw = op
    pad = sw/2 if stroke else 0
    if typ == 'text':
        x,y,t,size,bold,anchor = p
        span = (1.75 * len(t) + 1) * size
        offset = span * {'start':0,'middle':.5,'end':1}[anchor]
        x0,y0,x1,y1 = x-offset-size*.55, y-size*1.65, x-offset+span+size*.55, y+size*.95
    elif typ in ('rect','image'):
        x0,y0,w,h = p
        x1,y1 = x0+w,y0+h
    elif typ == 'circle':
        x,y,r = p
        x0,y0,x1,y1 = x-r,y-r,x+r,y+r
    else:
        xs,ys = zip(*p)
        x0,y0,x1,y1 = min(xs),min(ys),max(xs),max(ys)
    box = x0-pad,y0-pad,x1+pad,y1+pad
    clip = getattr(op,'clip',None)
    return _intersect(box,clip) if use_clip and clip is not None else box


def _box_px(bounds, scale, pad=2):
    x,y,r,b = bounds
    sx,sy = scale
    return (math.floor(x*sx)-pad, math.floor(y*sy)-pad,
            math.ceil(r*sx)+pad, math.ceil(b*sy)+pad)


def _render_svg(width,height,body,clips):
    import resvg_py
    svg = (f'<svg {NS} width="{width}" height="{height}" '
           'stroke-linecap="round" stroke-linejoin="round">'+_defs(clips)+body+'</svg>')
    png = resvg_py.svg_to_bytes(svg_string=svg, width=width, font_files=FILES,
                                 skip_system_fonts=bool(FILES),font_family='Microsoft YaHei')
    with Image.open(BytesIO(png)) as im:
        return im.convert('RGBA')


def _translate(scale,x,y):
    return f'<g transform="translate({x} {y}) scale({scale[0]:.12f} {scale[1]:.12f})">'


@dataclass
class _Part:
    name: str
    ops: tuple = ()
    box: tuple = (0,0,0,0)
    tile: Image.Image | None = None
    tags: bytes = b''
    blend: bytes = b'norm'


def _text_tiles(ops,scale,page):
    """Pack small labels on scratch strips to load the font files once per batch."""
    def batch(items,width,height):
        body = []
        for op,box,row in items:
            x,y,r,b = box
            item = _Op(op)   # draw without clipping to identify partial labels
            body.append(_translate(scale,-x,row-y)+_elements((item,),{})+'</g>')
        atlas = _render_svg(width,height,''.join(body),{})
        for op,box,row in items:
            x,y,r,b = box
            img = atlas.crop((0,row,r-x,row+b-y))
            ink = img.getbbox(alpha_only=True)
            if ink is None:
                yield op,None,False
                continue
            glyph = ink[0]+x,ink[1]+y,ink[2]+x,ink[3]+y
            clip = getattr(op,'clip',None)
            bounds = page if clip is None else _intersect(_box_px(clip,scale,0),page)
            if _empty(_intersect(glyph,bounds)):
                yield op,None,False
                continue
            if ((clip is not None and (glyph[0] < clip[0]*scale[0] or glyph[1] < clip[1]*scale[1]
                                      or glyph[2] > clip[2]*scale[0] or glyph[3] > clip[3]*scale[1]))
                    or _intersect(glyph,page) != glyph):
                # A TySh point object would reveal the cropped part after editing.
                yield op,None,True
            else:
                yield op,_Part(op[1][2][:160],box=glyph,tile=img.crop(ink)),False

    items = []
    width = height = 0
    for op in ops:
        if op[0] != 'text' or not op[1][2]:
            continue
        box = _box_px(_bounds(op,False),scale,5)
        x,y,r,b = box
        if _empty(_intersect(_box_px(_bounds(op),scale),page)):
            continue
        w,h = r-x,b-y
        if w*h > BAND or max(w,h) > 30000:
            # The off-page overhang of a very long line only needs a small margin.
            box = _intersect(box,(-8,-8,page[2]+8,page[3]+8))
            x,y,r,b = box
            w,h = r-x,b-y
        if w*h > BAND:
            yield op,None,True
            continue
        if items and (max(width,w)*(height+h) > BAND or height+h > 12000):
            yield from batch(items,width,height)
            items = []
            width = height = 0
        items.append((op,box,height))
        width = max(width,w)
        height += h
    if items:
        yield from batch(items,width,height)


def _parts(poster,scale,page,native,only,grouped):
    if grouped:
        from native_psd import _open_group,_close_group,_type_tag
    records = []
    editable = clipped = 0
    for group,ops in poster.groups.items():
        if not ops or (only is not None and only != group):
            continue
        parts = []
        run = []
        def flush():
            if not run:
                return
            bounds = [_bounds(op) for op in run]
            xys = tuple(zip(*bounds))
            bbox = min(xys[0]),min(xys[1]),max(xys[2]),max(xys[3])
            box = _intersect(page,_box_px(bbox,scale))
            if not _empty(box):
                parts.append(_Part(f'{group} · {len(parts)+1:02d}',tuple(run),box))
            run.clear()
        tiles = {}
        if native:
            for op,part,partial in _text_tiles(ops,scale,page):
                tiles[id(op)] = (part,partial)
        for op in ops:
            if op[0] == 'image':
                flush()
                box = _intersect(_box_px(_bounds(op),scale,0),page)
                if not _empty(box):
                    parts.append(_Part(op.image.name,(op,),box))
            elif op[0] == 'text' and native:
                record,partial = tiles.get(id(op),(None,False))
                if partial:
                    clipped += 1
                    run.append(op)
                elif record is not None:
                    flush()
                    x,y,text,size,bold,align = op[1]
                    record.tags = _type_tag(editable,text,x*scale[0],y*scale[1],size*scale[0],
                                            bold,align,op[2])
                    parts.append(record)
                    editable += 1
            else:
                run.append(op)
        flush()
        if not parts:
            continue
        if grouped and (len(parts)>1 or parts[0].tags or parts[0].ops[0][0]=='image'):
            begin,end = _open_group(),_close_group(group)
            records.append(_Part(begin.name,tags=begin.tags,blend=begin.blend))
            records.extend(parts)
            records.append(_Part(end.name,tags=end.tags,blend=end.blend))
        else:
            if len(parts)==1:
                parts[0].name = group
            records.extend(parts)
    return records,dict(editable_text_layers=editable,clipped_text_layers=clipped)


def _bands(part,scale):
    if part.tile is not None:
        yield part.tile
        return
    left,top,right,bottom = part.box
    width = right-left
    rows = max(1,BAND//width)
    clips = {}
    content = _elements(part.ops,clips)
    for start in range(top,bottom,rows):
        height = min(rows,bottom-start)
        body = _translate(scale,-left,-start)+content+'</g>'
        yield _render_svg(width,height,body,clips)


def _psd_header(fp,parts,size,dpi):
    from layered import _resource, _name_fields, _U32
    width,height = size
    if not 1 <= len(parts) <= 32767:
        raise ValueError('PSD layer count outside format limits')
    fp.write(struct.pack('>4sH6xHIIHHI', b'8BPS',1,3,height,width,8,3,0))
    fixed = round(dpi*65536)
    resolution = struct.pack('>IHHIHH',fixed,1,1,fixed,1,1)
    resources = _resource(1005,resolution)+_resource(1024,struct.pack('>H',len(parts)-1))
    fp.write(_U32(len(resources))+resources)
    outer = fp.tell()
    fp.write(bytes(8)+struct.pack('>h',len(parts)))
    addresses = []
    for i,part in enumerate(parts,1):
        x,y,r,b = part.box
        fp.write(struct.pack('>iiiiH',y,x,b,r,4))
        addresses.append(fp.tell()+2)
        for ch in (0,1,2,-1):
            fp.write(struct.pack('>hI',ch,2))
        extra = _name_fields(part.name,i)+part.tags
        flags = 24 if _empty(part.box) else 8
        fp.write(b'8BIM'+part.blend+bytes((255,0,flags,0)))
        fp.write(_U32(len(extra))+extra)
    return outer,addresses


def _render(poster,dpi,fp=None,native=False,only=None):
    """Keep one full-page composite plus a bounded stripe and compressed layer data."""
    from layered import _rle, _patch, _U32
    size = _px(dpi)
    page = (0,0,*size)
    scale = size[0]/W, size[1]/H
    records,stats = _parts(poster,scale,page,native,only,fp is not None)
    merged = Image.new('RGBA',size)
    if fp is not None:
        outer,addresses = _psd_header(fp,records,size,dpi)
    for i,part in enumerate(records):
        if _empty(part.box):
            if fp is not None:
                fp.write(bytes(8))
            continue
        x,y,r,b = part.box
        if fp is not None:
            compressors = [zlib.compressobj(level=4) for _ in 'RGBA']
            packed = [bytearray(b'\0\2') for _ in 'RGBA']
        for tile in _bands(part,scale):
            merged.alpha_composite(tile,dest=(x,y))
            y += tile.height
            if fp is not None:
                for k,ch in enumerate('RGBA'):
                    packed[k].extend(compressors[k].compress(tile.getchannel(ch).tobytes()))
            del tile
        if y != b:
            raise ValueError('Unexpected raster height')
        if fp is not None:
            for k in range(4):
                packed[k].extend(compressors[k].flush())
                fp.write(packed[k])
                _patch(fp,addresses[i]+6*k,_U32(len(packed[k])))
            del packed,compressors
        part.tile = None
    if fp is not None:
        if merged.getextrema()[3][0] != 255:
            raise ValueError('PSD requires an opaque background. Keep the full 01 Paper layer.')
        fp.write(bytes(-(fp.tell()-outer-8)%4))
        info = fp.tell()-outer-8
        fp.write(_U32(0))
        _patch(fp,outer,struct.pack('>II',fp.tell()-outer-4,info))
        _rle(fp,merged,page,'RGB')
        stats.update(psd_records=len(records))
    return merged,stats
