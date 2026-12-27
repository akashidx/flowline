"""RGB/8 Photoshop export for Flowline Sheet. No Photoshop dependency.

TySh descriptors follow Adobe Photoshop File Formats Specification.
The point-type EngineData subset was checked against psd-tools and
ag-psd 34.3.0. No JavaScript package is needed by this module.
"""
from __future__ import annotations

import math
import os
import re
import struct
from contextlib import nullcontext
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from xml.sax.saxutils import escape

from PIL import Image, ImageColor

from layered import _name_fields, _patch, _resource, _rle, _U32, save_psd
from sheet import FONTS, W, H, n

_TYPE = '07 Type'
_FONT = 'MicrosoftYaHei'
_ALIGN = {'start': 0, 'end': 1, 'middle': 2}


def _token(val):
    """Photoshop text engine dictionary. Escape delimiters in either UTF-16 byte."""
    if isinstance(val, str):
        body = re.sub(rb'[()\\]', rb'\\\g<0>', val.encode('utf-16-be'))
        return b'(\xfe\xff' + body + b')'
    if isinstance(val, dict):
        return (b'<<\n' + b'\n'.join(b'/' + k.encode('ascii') + b' ' + _token(v)
                                     for k, v in val.items()) + b'\n>>')
    if isinstance(val, (list, tuple)):
        return b'[ ' + b' '.join(map(_token, val)) + b' ]'
    if isinstance(val, bool):
        return b'true' if val else b'false'
    if isinstance(val, int):
        return str(val).encode()
    if isinstance(val, float) and math.isfinite(val):
        return (f'{val:.7f}'.rstrip('0') + '0').encode()
    raise ValueError('Invalid text engine data')


@lru_cache(maxsize=6)
def _resources(font):
    # The default style is used if the user deletes every glyph then types again.
    ink = dict(Type=1, Values=[1., 0., 0., 0.])
    default = dict(Font=1, FontSize=12., FauxBold=False, FauxItalic=False,
                   AutoLeading=True, Leading=0., HorizontalScale=1., VerticalScale=1.,
                   Tracking=0, AutoKerning=True, Kerning=0, BaselineShift=0.,
                   FontCaps=0, FontBaseline=0, Underline=False, Strikethrough=False,
                   Ligatures=True, DLigatures=False, BaselineDirection=2, Tsume=0.,
                   StyleRunAlignment=2, Language=0, NoBreak=False, FillColor=ink,
                   StrokeColor=ink, FillFlag=True, StrokeFlag=False, FillFirst=True,
                   YUnderline=1, OutlineWidth=1., CharacterDirection=0, HindiNumbers=False,
                   Kashida=1, DiacriticPos=2)
    # For single-line point text the line-break sets are inactive.
    kinsoku = dict(NoStart='、。，．・：；？！’”）〕］｝〉》」』】', NoEnd='‘“（〔［｛〈《「『【',
                   Keep='―‥', Hanging='、。，．')
    values = dict(
        KinsokuSet=[dict(Name='PhotoshopKinsoku'+s, **kinsoku) for s in ('Hard', 'Soft')],
        MojiKumiSet=[dict(InternalName=f'Photoshop6MojiKumiSet{i}') for i in range(1, 5)],
        TheNormalStyleSheet=0, TheNormalParagraphSheet=0,
        ParagraphSheetSet=[dict(Name='Normal RGB', DefaultStyleSheet=0,
                                Properties=_paragraph(0))],
        StyleSheetSet=[dict(Name='Normal RGB', StyleSheetData=default)],
        FontSet=[dict(Name='AdobeInvisFont', Script=0, FontType=0, Synthetic=0),
                 dict(Name=font, Script=25, FontType=0, Synthetic=0)],
        SuperscriptSize=.583, SuperscriptPosition=.333, SubscriptSize=.583,
        SubscriptPosition=.333, SmallCapSize=.7)
    encoded = _token(values)
    return b'\n/ResourceDict ' + encoded + b'\n/DocumentResources ' + encoded


def _paragraph(align):
    return dict(Justification=align, FirstLineIndent=0., StartIndent=0.,
                EndIndent=0., SpaceBefore=0., SpaceAfter=0., AutoHyphenate=False,
                HyphenatedWordSize=6, PreHyphen=2, PostHyphen=2, ConsecutiveHyphens=8,
                Zone=36., WordSpacing=[.8, 1., 1.33], LetterSpacing=[0., 0., 0.],
                GlyphSpacing=[1., 1., 1.], AutoLeading=1.2, LeadingType=0,
                Hanging=False, Burasagari=False, KinsokuOrder=0, EveryLineComposer=False)


def _engine(text, font, size, rgb, justification):
    editor = text + '\r'
    length = len(editor.encode('utf-16-be')) // 2
    ink = dict(Type=1, Values=[1., *(v / 255 for v in rgb)])
    style = dict(Font=1, FontSize=float(size), AutoKerning=True, Kerning=0, FillColor=ink)
    adjust = dict(Axis=[1., 0., 1.], XY=[0., 0.])
    def paragraph(props):
        return dict(ParagraphSheet=dict(DefaultStyleSheet=0, Properties=props), Adjustments=adjust)
    def styles(data):
        return dict(StyleSheet=dict(StyleSheetData=data))
    base = dict(ShapeType=0, TransformPoint0=[1., 0.], TransformPoint1=[0., 1.],
                TransformPoint2=[0., 0.])
    shape = dict(ShapeType=0, Procession=0, Lines=dict(WritingDirection=0, Children=[]),
                 Cookie=dict(Photoshop=dict(ShapeType=0, PointBase=[0., 0.], Base=base)))
    blue = dict(Type=1, Values=[1., 0., 0., 1.])
    obj = dict(
        Editor=dict(Text=editor),
        ParagraphRun=dict(DefaultRunData=paragraph({}),
                          RunArray=[paragraph(_paragraph(justification))],
                          RunLengthArray=[length], IsJoinable=1),
        StyleRun=dict(DefaultRunData=styles({}), RunArray=[styles(style)],
                      RunLengthArray=[length], IsJoinable=2),
        GridInfo=dict(GridIsOn=False, ShowGrid=False, GridSize=18., GridLeading=22.,
                      GridColor=blue, GridLeadingFillColor=blue, AlignLineHeightToGridFlags=False),
        AntiAlias=4, UseFractionalGlyphWidths=True,
        Rendered=dict(Version=1, Shapes=dict(WritingDirection=0, Children=[shape])))
    return b'\n\n<<\n/EngineDict ' + _token(obj) + _resources(font) + b'\n>>'


def _key(code):
    return _U32(0 if len(code) == 4 else len(code)) + code


def _descriptor(class_id, props):
    body = b''.join(_key(key) + value for key, value in props)
    return _U32(1) + bytes(2) + _key(class_id) + _U32(len(props)) + body


def _enum(group, value):
    return b'enum' + _key(group) + _key(value)


def _warp():
    rect = _descriptor(b'Rctn', [(k, b'UntF#Pxl' + bytes(8))
                                 for k in (b'Top ', b'Left', b'Btom', b'Rght')])
    return struct.pack('>HI', 1, 16) + _descriptor(b'warp', [
        (b'warpStyle', _enum(b'warpStyle', b'warpNone')),
        (b'warpValue', b'doub' + bytes(8)),
        (b'warpPerspective', b'doub' + bytes(8)),
        (b'warpPerspectiveOther', b'doub' + bytes(8)),
        (b'warpRotate', _enum(b'Ornt', b'Hrzn')),
        (b'bounds', b'Objc' + rect),
        (b'uOrder', b'long' + bytes(4)), (b'vOrder', b'long' + bytes(4)),
    ]) + bytes(16)


_WARP = _warp()


def _tag(tag, data):
    data += bytes(-len(data) % 4)
    return b'8BIM' + tag + _U32(len(data)) + data


def _type_tag(index, text, x, y, size, bold, align, fill):
    string = (text + '\x00').encode('utf-16-be')
    font = _FONT + ('-Bold' if bold else '')
    data = _engine(text, font, size, ImageColor.getrgb(fill)[:3], _ALIGN[align])
    header = struct.pack('>H6dHI', 1, 1., 0., 0., 1., x, y, 50, 16)
    props = [
        (b'Txt ', b'TEXT' + _U32(len(string)//2) + string),
        (b'textGridding', _enum(b'textGridding', b'None')),
        (b'Ornt', _enum(b'Ornt', b'Hrzn')),
        (b'AntA', _enum(b'Annt', b'antiAliasSharp')),
        (b'TextIndex', b'long' + _U32(index)),
        (b'EngineData', b'tdta' + _U32(len(data)) + data),
    ]
    return _tag(b'TySh', header + _descriptor(b'TxLr', props) + _WARP)


@dataclass
class _Layer:
    name: str
    tile: Image.Image | None = None
    origin: tuple[int, int] = (0, 0)
    tags: bytes = b''
    blend: bytes = b'norm'


def _open_group():
    return _Layer('</Layer group>', tags=_tag(b'lsct', _U32(3)))


def _close_group(name):
    return _Layer(name, tags=_tag(b'lsct', _U32(2) + b'8BIMpass'), blend=b'pass')


def _raster(name, img):
    box = img.getbbox(alpha_only=True) or (0, 0, 1, 1)
    return _Layer(name, img.crop(box) if box != (0, 0, *img.size) else img, box[:2])


def _write(fp, records, merged, dpi):
    width, height = merged.size
    if not (1 <= len(records) <= 32767 and 1 <= width <= 30000 and 1 <= height <= 30000):
        raise ValueError('PSD dimensions or layer count outside format limits')
    if merged.getextrema()[3][0] != 255:
        raise ValueError('Sheet requires an opaque paper layer')
    fp.write(struct.pack('>4sH6xHIIHHI', b'8BPS', 1, 3, height, width, 8, 3, 0))
    fixed = round(dpi * 65536)
    resolution = struct.pack('>IHHIHH', fixed, 1, 1, fixed, 1, 1)
    resources = _resource(1005, resolution) + _resource(1024, struct.pack('>H', len(records) - 1))
    fp.write(_U32(len(resources)) + resources)
    outer = fp.tell()
    fp.write(bytes(8) + struct.pack('>h', len(records)))
    lengths = []
    for i, layer in enumerate(records, 1):
        x, y = layer.origin
        w, h = layer.tile.size if layer.tile else (0, 0)
        fp.write(struct.pack('>iiiiH', y, x, y + h, x + w, 4))
        lengths.append(fp.tell() + 2)
        for channel in (0, 1, 2, -1):
            fp.write(struct.pack('>hI', channel, 2))
        extra = _name_fields(layer.name, i) + layer.tags
        flags = 8 if layer.tile else 24
        fp.write(b'8BIM' + layer.blend + bytes((255, 0, flags, 0)))
        fp.write(_U32(len(extra)) + extra)
    for layer, address in zip(records, lengths):
        if layer.tile is None:
            fp.write(bytes(8))
            continue
        for i, channel in enumerate('RGBA'):
            count = _rle(fp, layer.tile, (0, 0, *layer.tile.size), channel)
            _patch(fp, address + i * 6, _U32(count))
    fp.write(bytes(-(fp.tell() - outer - 8) % 4))
    info_len = fp.tell() - outer - 8
    fp.write(_U32(0))
    _patch(fp, outer, struct.pack('>II', fp.tell() - outer - 4, info_len))
    _rle(fp, merged, (0, 0, width, height), 'RGB')


def _stripes(group, size, first_index=0):
    """Render many independent point labels at once. Group shifts are integral pixels."""
    import resvg_py
    width, height = size
    scale, sy = width / W, height / H
    files = [str(FONTS / q) for q in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf', 'segoeuib.ttf')
             if (FONTS / q).is_file()]

    def render(batch, rows):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{rows}">'
               + ''.join(item[0] for item in batch) + '</svg>')
        png = resvg_py.svg_to_bytes(svg_string=svg, font_files=files, skip_system_fonts=bool(files),
                                    font_family='Microsoft YaHei')
        with Image.open(BytesIO(png)) as source:
            atlas = source.convert('RGBA')
        for _, top, bottom, delta, label, tag in batch:
            y0, y1 = max(top, delta), min(bottom, height + delta)
            if y1 <= y0:
                raise ValueError('Label outside sheet')
            tile = atlas.crop((0, y0, width, y1))
            box = tile.getbbox(alpha_only=True)
            if not box:
                raise ValueError('Label has no visible glyphs')
            if ((box[1] == 0 and y0 > delta) or (box[3] == y1 - y0 and y1 < height + delta)):
                raise ValueError('Label exceeds allocated stripe')
            yield _Layer(label[:100], tile.crop(box), (box[0], box[1] + y0 - delta), tag)

    batch, rows = [], 0
    index = first_index
    for kind, p, color, _, _ in group:
        if kind != 'text':
            raise ValueError('Expected a pure text group')
        x, y, raw, size, bold, align = p
        # SVG text nodes collapse these four characters unless xml:space="preserve".
        label = re.sub(r'[ \t\r\n]+', ' ', raw).strip(' ')
        if not label:
            continue
        if '\0' in label:
            raise ValueError('Invalid null in point text')
        x, y = float(n(x)), float(n(y))
        font_size = size * scale
        if not math.isfinite(font_size) or not 0 < font_size <= 1296 * scale:
            raise ValueError('Invalid point size')
        stripe = math.ceil(2.5 * font_size + 12)
        if batch and ((rows + stripe) * width > 12000000 or rows + stripe > 15000):
            yield from render(batch, rows)
            batch, rows = [], 0
        delta = rows + math.ceil(1.6 * font_size + 5 - y * sy)
        svg = (f'<g transform="translate(0 {delta}) scale({scale} {sy})">'
               f'<text x="{x}" y="{y}" font-size="{size}" '
               f'font-family="Microsoft YaHei, Segoe UI, sans-serif" '
               f'font-weight="{700 if bold else 400}" text-anchor="{align}" '
               f'fill="{color}">{escape(label)}</text></g>')
        tag = _type_tag(index, label, x * scale, y * sy, font_size, bold, align, color)
        index += 1
        batch.append((svg, rows, rows + stripe, delta, label, tag))
        rows += stripe
    if batch:
        yield from render(batch, rows)


def _exact_cache(converted, source):
    """Recover exact RGBA including antialiasing edges for non-overlapping labels.

    The rasterizer rounds glyph edges at subpixel precision. Isolated labels
    can reuse original pixels; overlapping labels keep independent caches.
    """
    bounds = []
    for layer in converted:
        x, y = layer.origin
        bounds.append((max(0, x - 1), max(0, y - 1),
                       min(source.width, x + layer.tile.width + 1),
                       min(source.height, y + layer.tile.height + 1)))
    for i, (x, y, r, b) in enumerate(bounds):
        if any(i != j and x < x2 and x1 < r and y < y2 and y1 < b
               for j, (x1, y1, x2, y2) in enumerate(bounds)):
            continue
        tile = source.crop((x, y, r, b))
        box = tile.getbbox(alpha_only=True)
        if box:
            converted[i].origin = (x + box[0], y + box[1])
            converted[i].tile = tile.crop(box)


def _prepare(sheet, dpi, groups):
    records = []
    merged = None
    count = 0
    for order, (name, ops) in enumerate(sheet.groups.items(), 1):
        if not ops:
            continue
        original = sheet.pixels(dpi, name)
        if original.mode != 'RGBA':
            original = original.convert('RGBA')
        if merged is None:
            merged = original.copy()
        else:
            if original.size != merged.size:
                raise ValueError(f'Canvas size mismatch for {name}')
            merged.alpha_composite(original)
        if groups is None:
            # Later optional bitmap groups can carry opaque operation tokens.
            native = name == _TYPE or (
                order >= 8 and isinstance(ops, (tuple, list))
                and all(isinstance(op, (tuple, list)) and len(op) == 5
                        and op[0] == 'text' for op in ops))
        else:
            native = name in groups
        if native:
            converted = list(_stripes(ops, original.size, count))
            if converted:
                _exact_cache(converted, original)
                records.extend((_open_group(), *converted, _close_group(name)))
                count += len(converted)
                continue
        records.append(_raster(name, original))
    if not records:
        raise ValueError('Empty sheet')
    return records, merged, count


def save_editable_psd(path, sheet, dpi=150, *, mode='native', groups=None):
    """Write a Sheet locally, preserving all nonempty raster artwork groups.

    'native' writes one Photoshop point-type layer per displayed label in
    '07 Type' and any appended pure-text groups (position 8 onward). An
    explicit iterable of names in groups overrides automatic detection.
    All other nonempty groups retain their sheet.pixels() data and order.
    'raster' explicitly selects the original exporter.
    The return value is the count of editable labels, zero for raster output.
    Caller manages path selection. Rendering and descriptor validation precede
    opening the destination. Binary streams must be seekable and writable.
    """
    if not math.isfinite(dpi) or not 1 <= dpi <= 1800:
        raise ValueError('Invalid sheet resolution')
    if mode == 'raster':
        layers = [(k, sheet.pixels(dpi, k)) for k, ops in sheet.groups.items() if ops]
        save_psd(path, layers, dpi=dpi)
        return 0
    if mode != 'native':
        raise ValueError('Expected native or raster')
    if isinstance(groups, str):
        groups = (groups,)
    if groups is not None:
        groups = set(groups)
        unknown = groups.difference(sheet.groups)
        if unknown:
            raise ValueError('Unknown text group(s): ' + ', '.join(sorted(unknown)))
    records, merged, count = _prepare(sheet, dpi, groups)
    own = isinstance(path, (str, bytes, os.PathLike))
    with (open(path, 'wb') if own else nullcontext(path)) as fp:
        if not fp.seekable() or not fp.writable():
            raise ValueError('A writable seekable stream is required')
        fp.seek(0)
        _write(fp, records, merged, dpi)
        if not own:
            fp.truncate()
    return count

