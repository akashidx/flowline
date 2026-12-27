"""Return an alpha raster to a *new*, editable Flowline analysis PSD.

The caller selects an independent destination folder, supplies the exact current
Atlas and rasterizes the design on the matching page. No INP, source PSD or
design file is opened for writing. The only write is exclusive creation of path.
"""
from io import BytesIO
from math import fsum
from pathlib import Path

from PIL import Image, ImageChops

if __package__:
    from . import native_psd, ps_feedback, psd_mask
else:
    import native_psd
    import ps_feedback
    import psd_mask

# Actual Sheet.pixels() dimensions. resvg infers height from the 1680:1188
# viewBox, so e.g. the 300 dpi sheet is 3509 rows, not 3508.
_SIZES = {150: (2480, 1754), 300: (4961, 3509)}
PAGES = ('02-Impervious', '09-Landscape')
PAINT_RGB = (224, 87, 34)
MASK = psd_mask.MASK
_require = psd_mask.require


def size(dpi):
    """Width and height of the full A3 Sheet raster, in pixels."""
    _require(type(dpi) in (int, float) and dpi in _SIZES, 'dpi',
             '请选用 150 或 300 dpi', 'Use 150 or 300 dpi')
    return _SIZES[dpi]


def _destination(path, atlas):
    path = Path(path)
    _require(path.suffix.lower() == '.psd' and ':' not in path.name, 'destination',
             '请指定新建的 PSD 文件', 'Choose a new .psd file')
    folder = path.parent.resolve(strict=True)
    # Atlas.source is the INP *text*. The host knows the original project and
    # design paths and should check them too, or pass opt["source_paths"].
    sources = [getattr(getattr(atlas, 'out', None), 'path', None)]
    extra = (getattr(atlas, 'opt', None) or {}).get('source_paths') or ()
    sources.extend([extra] if isinstance(extra, (str, Path)) else extra)
    for source in sources:
        if source:
            _require(Path(source).resolve().parent != folder, 'destination',
                     '请使用独立的导出目录，避开原工程目录',
                     'Export into a separate folder outside the project directory')
    target = folder / path.name
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'文件已存在 / File already exists: {target.name}')
    return target


def _validate_stream(stream, atlas, page, dpi, mask, box, rings):
    """Check the actual encoded layer bytes with the application's own reader."""
    parser = psd_mask.Reader(stream)
    canvas, resolution, layers = parser.header()
    _require(canvas == mask.size and resolution == dpi)
    paint = [r for r in layers if r.name.strip().upper().startswith(MASK)]
    types = [r for r in layers if r.name == psd_mask.TYPE]
    base = [r for r in layers if r.name == psd_mask.BASE]
    _require(len(paint) == len(types) == len(base) == 1 and layers[-1] is paint[0]
             and paint[0].name == MASK and paint[0].box == box
             and types[0].kind in (1, 2) and types[0].parent is None)
    texts = [r.text for r in layers if r.parent is types[0] and r.text]
    ps_feedback._identify(atlas, texts, page)
    # The base itself is rasterized by native_psd from this same, unmodified
    # Sheet. Check its channel readability as well as the top layer's identity.
    parser.alpha(base[0], canvas)
    encoded = parser.alpha(paint[0], canvas)
    _require(ImageChops.difference(encoded, mask.crop(box)).getbbox() is None,
             'alpha', 'PSD 透明度与输入不符', 'PSD alpha differs from the input')
    _, painted = ps_feedback._measure(rings, box, encoded)
    inside = fsum(painted.values())
    hist = encoded.histogram()
    ink = sum(i * n for i, n in enumerate(hist)) / 255
    _require(inside > 1.e-6 and any(v > 1.e-7 for v in painted.values()), 'outside',
             '改造范围未覆盖任何汇水区', 'No design pixels intersect a mapped subcatchment')
    _require(inside <= ink + 1.e-5)
    return dict(mask_px=ink, inside_px=inside, outside_px=max(0., ink - inside),
                partial_pixels=sum(hist[1:255]), opaque_pixels=hist[255])


def write(path, atlas, page, dpi, mask):
    """Create a return PSD with editable native text and top-level FL_DESEAL.

    mask is the full-size, unpremultiplied opacity image (Pillow L): 0 is
    transparent, 255 opaque. No resize, threshold, clipping or colour-to-alpha
    conversion. Return JSON-compatible metadata. The parent directory must
    exist. Refuse existing output paths even if they appear during rendering.
    """
    target = _destination(path, atlas)
    canvas = size(dpi)
    dpi = int(dpi)
    _require(page in PAGES, 'page', '请选择 02 不透水率或 09 场地总图',
             'Use 02-Impervious or 09-Landscape')
    _require(isinstance(mask, Image.Image) and mask.mode == 'L' and mask.size == canvas,
             'dimensions', f'透明度图应为 {canvas[0]} × {canvas[1]} 全画幅灰度图',
             f'Expected a full-canvas {canvas[0]} × {canvas[1]} Pillow L image')
    box = mask.getbbox()
    _require(box is not None, 'empty_mask', '未检测到改造笔触', 'The return mask is empty')
    ps_feedback._validate_input(atlas)
    sheet = atlas.page(page)
    rings = ps_feedback._polygons(atlas, sheet, canvas)

    # Reuse native_psd's font descriptors, caches, source group ordering and
    # PackBits encoder. Only the new top layer is added to the artwork.
    records, merged, count = native_psd._prepare(sheet, dpi, None)
    _require(merged.size == canvas and count > 0, 'sheet',
             '底图尺寸或文字组不符', 'Unexpected sheet dimensions or missing native text')
    for record in records:
        if (b'TySh' in record.tags and
                (record.name.strip().upper().startswith(MASK)
                 or record.name in (psd_mask.TYPE, psd_mask.BASE))):
            # Project titles and subcatchment IDs may match reserved names.
            # Only rename that type layer, never its visible editable text.
            record.name = 'Text · ' + record.name
    tile = mask.crop(box)
    ink = Image.new('RGBA', tile.size, PAINT_RGB + (255,))
    ink.putalpha(tile)
    merged.alpha_composite(ink, dest=box[:2])
    records.append(native_psd._Layer(MASK, ink, box[:2]))
    del tile, ink
    with BytesIO() as stream:
        native_psd._write(stream, records, merged, dpi)
        del records, merged
        stats = _validate_stream(stream, atlas, page, dpi, mask, box, rings)
        with stream.getbuffer() as data, target.open('xb') as dest:
            if dest.write(data) != data.nbytes:
                raise OSError('PSD 写入不完整 / Incomplete PSD write')
            length = data.nbytes
    return dict(page_id=page, source=atlas.key, dpi=dpi, width=canvas[0], height=canvas[1],
                layer=MASK, editable_text_layers=count, mask_bounds=list(box),
                bytes=length, **stats)

