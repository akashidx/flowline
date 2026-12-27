"""Bounded, read-only PSD v1 RGB/8 layer reader for Flowline feedback.

Only two transparency channels are decoded. No resource, embedded object,
action, linked asset, composite image or script is rendered or executed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import struct
import zlib

from PIL import Image

MASK = 'FL_DESEAL'
BASE = '03 Catchments'
TYPE = '07 Type'
MAX_BYTES = 256 << 20
MAX_PIXELS = 18_000_000
MAX_LAYER_BLOCK = 48 << 20


class FeedbackError(ValueError):
    def __init__(self, code, zh, en):
        self.code, self.zh, self.en = code, zh, en
        super().__init__(zh + ' / ' + en)


def require(ok, code='psd_structure', zh='PSD 图层数据不完整或格式不受支持',
            en='Invalid or unsupported PSD layer data'):
    if not ok:
        raise FeedbackError(code, zh, en)


@dataclass
class Record:
    name: str
    box: tuple
    channels: dict
    opacity: int
    blend: bytes
    flags: int
    clipping: int
    masked: bool
    tags: set = field(default_factory=set)
    kind: int = 0
    fill: int = 255
    text: str = ''
    parent: object = None
    start: int = 0


class Reader:
    def __init__(self, fp):
        self.fp = fp
        self.end = fp.seek(0, 2)
        require(32 < self.end <= MAX_BYTES, 'file_size',
                '仅接受不超过 256 MiB 的 PSD 文件', 'PSD size must be at most 256 MiB')
        fp.seek(0)
        self.start = 0
        self.blocks = 0
        self.chars = 0

    def read(self, n):
        require(0 <= n <= MAX_LAYER_BLOCK and self.fp.tell() + n <= self.end)
        data = self.fp.read(n)
        require(len(data) == n)
        return data

    def unpack(self, fmt):
        return struct.unpack('>' + fmt, self.read(struct.calcsize('>' + fmt)))

    def num(self, fmt='I'):
        return self.unpack(fmt)[0]

    def move(self, pos):
        require(self.start <= pos <= self.end)
        self.fp.seek(pos)

    def skip(self, count):
        require(count >= 0)
        self.move(self.fp.tell() + count)

    def enter(self, length=None):
        if length is None:
            length = self.num()
        here = self.fp.tell()
        require(0 <= length <= self.end - here)
        old = self.start, self.end
        self.start, self.end = here, here + length
        return old

    def leave(self, old):
        self.move(self.end)
        self.start, self.end = old

    def left(self):
        return self.end - self.fp.tell()

    def tick(self):
        self.blocks += 1
        require(self.blocks <= 40_000)

    def resources(self):
        parent = self.enter()
        dpi = None
        while self.left():
            self.tick()
            require(self.read(4) == b'8BIM')
            key = self.num('H')
            n = self.num('B')
            self.skip(n + (n+1) % 2)
            length = self.num()
            if key == 1005:
                require(length == 16 and dpi is None)
                x, _, _, y, _, _ = self.unpack('IHHIHH')
                dpi = round(x / 65536)
                require(dpi in (150, 200, 300) and x == y and abs(x / 65536 - dpi) < .01,
                        'dpi', '请保留原图 150、200 或 300 dpi',
                        'Keep the original 150, 200 or 300 dpi')
            else:
                self.skip(length)
            self.skip(length % 2)
        self.leave(parent)
        require(dpi is not None, 'dpi', '文件缺少原始分辨率', 'Missing original PSD resolution')
        return dpi

    def layer(self):
        t, l, b, r, n = self.unpack('iiiiH')
        require(0 <= n <= 16)
        channels = {}
        for _ in range(n):
            ident, size = self.unpack('hI')
            require(ident not in channels and size >= 2)
            channels[ident] = size
        signature, blend, opacity, clip, flags, _ = self.unpack('4s4s4B')
        require(signature == b'8BIM')
        parent = self.enter()
        mask = self.num()
        self.skip(mask)
        self.skip(self.num())
        n = self.num('B')
        name = self.read(n).decode('mac_roman')
        self.skip(-(n+1) % 4)
        rec = Record(name, (l, t, r, b), channels, opacity, blend, flags, clip, bool(mask))
        while self.left() >= 12:
            self.tick()
            signature, key = self.unpack('4s4s')
            require(signature in (b'8BIM', b'8B64'))
            if key in (b'luni', b'iOpa', b'TySh', b'lsct', b'lsdk'):
                require(key not in rec.tags)
            rec.tags.add(key)
            container = self.enter()
            if key == b'luni':
                length = self.num()
                require(length <= 1024)
                rec.name = self.read(length*2).decode('utf-16-be').rstrip('\0')
            elif key == b'iOpa':
                rec.fill = self.num('B')
            elif key in (b'lsct', b'lsdk'):
                rec.kind = self.num()
                require(rec.kind in (0, 1, 2, 3))
            elif key == b'TySh':
                # Flat native Sheet titles use a short horizontal text descriptor.
                # Never parse the PostScript text engine data or read sidecar files.
                prefix = self.read(min(16384, self.left()))
                pos = prefix.find(b'Txt TEXT')
                if pos >= 0 and len(prefix) >= pos+12:
                    length = int.from_bytes(prefix[pos+8:pos+12], 'big')
                    self.chars += length
                    require(length <= 4096 and self.chars <= 200_000 and pos+12+length*2 <= len(prefix))
                    rec.text = prefix[pos+12:pos+12+length*2].decode('utf-16-be').rstrip('\0')
            self.leave(container)
        require(not self.read(self.left()).strip(b'\x00'))
        self.leave(parent)
        return rec

    def header(self):
        sig, version, channels, h, w, depth, color = self.unpack('4sH6xHIIHH')
        require((sig, version, depth, color) == (b'8BPS', 1, 8, 3) and channels in (3, 4),
                'psd_mode', '请使用 RGB 8 位保留图层的 PSD 文件',
                'Use a layered RGB 8-bit PSD file')
        require(1 <= w <= 5000 and 1 <= h <= 3600 and w*h <= MAX_PIXELS,
                'dimensions', '画布尺寸超出原图范围', 'Canvas dimensions outside the original range')
        self.skip(self.num())
        dpi = self.resources()
        require(w == round(420/25.4*dpi) and abs(h - w*1188/1680) < 1.1,
                'dimensions', '请勿裁切、旋转或重采样画布', 'Do not crop, rotate or resample the sheet')
        whole = self.enter()
        layer_section_end = self.end
        self.enter()
        layers = abs(self.num('h'))
        require(1 <= layers <= 1024, 'layers', '请保留原始图层，最多 1024 层',
                'Keep the original layers, at most 1024')
        records = [self.layer() for _ in range(layers)]
        groups = []
        for rec in records:
            rec.start = self.fp.tell()
            self.skip(sum(rec.channels.values()))
            if rec.kind == 3:
                require(len(groups) < 24)
                groups.append([])
                continue
            if rec.kind in (1, 2):
                require(groups)
                for child in groups.pop():
                    child.parent = rec
            if groups:
                groups[-1].append(rec)
        require(not groups and self.left() <= 3)
        # Refuse a cut-off file even if the selected layer itself is present.
        # Inspect the composite framing without decompressing its image bytes.
        layer_info = self.start, self.end
        self.start, self.end = whole
        self.move(layer_section_end)
        compression = self.num('H')
        if compression == 0:
            require(self.left() >= w*h*channels)
        elif compression == 1:
            lengths = self.unpack(str(channels*h) + 'H')
            require(min(lengths) > 0 and sum(lengths) <= self.left())
        else:
            require(compression in (2,3) and self.left() >= 8)
        self.start, self.end = layer_info
        return (w, h), dpi, records

    def alpha(self, layer, size):
        x, y, r, b = layer.box
        require(0 <= x < r <= size[0] and 0 <= y < b <= size[1],
                'layer_bounds', '图层为空或超出原图画布', 'Layer empty or extends beyond the canvas')
        bad = {b'TySh', b'tySh', b'SoLd', b'SoLE', b'PlLd', b'plLd', b'vmsk', b'vsms',
               b'vscg', b'vstk', b'vogk', b'lfx2', b'lfxs', b'lrFX', b'lmfx', b'SoCo',
               b'GdFl', b'PtFl', b'curv', b'levl', b'expA', b'hue2', b'blwh', b'vibA',
               b'brst', b'clrL', b'CgEd', b'selc', b'invr', b'grdm', b'mixr', b'phfl'}
        require(not layer.kind and layer.parent is None and not (layer.flags & 2) and
                layer.opacity == layer.fill == 255 and layer.blend == b'norm' and not layer.clipping
                and not layer.masked and not layer.tags.intersection(bad)
                and set(layer.channels) == {-1, 0, 1, 2}, 'layer_mode',
                '请使用可见的文档顶级普通透明像素层，图层与填充不透明度均为 100%，不加蒙版、效果或剪贴',
                'Use a visible top-level normal pixel layer at 100% opacity and fill, with no mask, effect or clipping')
        offset = layer.start
        for ident, length in layer.channels.items():
            if ident == -1:
                break
            offset += length
        self.move(offset)
        require(length <= MAX_LAYER_BLOCK)
        data = self.read(length)
        width, height = r-x, b-y
        raw = _decode(data, width, height)
        return Image.frombytes('L', (width, height), raw)


def _decode(data, width, height):
    expected = width * height
    mode = int.from_bytes(data[:2], 'big')
    stream = memoryview(data)[2:]
    if mode == 0:
        require(len(stream) == expected)
        return bytes(stream)
    if mode == 1:
        require(len(stream) >= 2*height)
        lengths = struct.unpack_from('>' + str(height) + 'H', stream)
        pos = 2*height
        require(sum(lengths) + pos == len(stream))
        out = bytearray()
        for i, count in enumerate(lengths):
            stop = pos + count
            endrow = (i+1)*width
            require(count <= 3*width + 2)
            while pos < stop:
                n = stream[pos]
                pos += 1
                if n < 128:
                    require(pos+n+1 <= stop)
                    out.extend(stream[pos:pos+n+1])
                    pos += n+1
                elif n > 128:
                    require(pos < stop)
                    out.extend(bytes([stream[pos]]) * (257-n))
                    pos += 1
                require(len(out) <= endrow)
            require(len(out) == endrow)
        return bytes(out)
    require(mode in (2, 3), 'compression', '不支持的 PSD 压缩方式', 'Unsupported PSD compression')
    decoder = zlib.decompressobj()
    raw = decoder.decompress(stream, expected+1)
    require(len(raw) == expected and decoder.eof and not decoder.unconsumed_tail
            and len(decoder.unused_data) <= 3 and not decoder.unused_data.strip(b'\x00'))
    if mode == 3:
        decoded = bytearray(raw)
        for start in range(0, len(decoded), width):
            value = decoded[start]
            for i in range(start+1, start+width):
                value = (value + decoded[i]) & 255
                decoded[i] = value
        return bytes(decoded)
    return raw


def read_layers(path):
    """Return canvas, dpi, unmodified type strings and two isolated alpha tiles."""
    try:
        with open(path, 'rb') as fp:
            parser = Reader(fp)
            size, dpi, records = parser.header()
            masks = [layer for layer in records if layer.name.strip().upper().startswith(MASK)]
            require(len(masks) == 1 and masks[0].name == MASK, 'mask_name',
                    '请在文档顶层新建唯一的普通像素层 FL_DESEAL',
                    'Add exactly one top-level pixel layer named FL_DESEAL')
            base = [layer for layer in records if layer.name == BASE]
            require(len(base) == 1, 'base_layer', '必须保留原始 03 Catchments 图层',
                    'Keep the original 03 Catchments layer')
            groups = [layer for layer in records if layer.name == TYPE]
            require(len(groups) == 1 and groups[0].kind in (1, 2) and groups[0].parent is None,
                    'type_group', '请选择原生文字 PSD，保留 07 Type 文字组',
                    'Use the native type PSD and keep the 07 Type group')
            texts = [r.text for r in records if r.parent is groups[0] and r.text]
            reference = parser.alpha(base[0], size)
            mask = parser.alpha(masks[0], size)
            require(mask.getbbox() is not None, 'empty_mask', 'FL_DESEAL 中尚未绘制改造范围',
                    'FL_DESEAL has no painted pixels')
            return size, dpi, texts, base[0].box, reference, masks[0].box, mask
    except (UnicodeError, struct.error, zlib.error, OverflowError) as exc:
        raise FeedbackError('psd_structure', 'PSD 数据损坏或格式不受支持',
                            'Corrupt or unsupported PSD structure') from exc
    except OSError as exc:
        raise FeedbackError('file', '无法读取所选 PSD 文件', 'Could not read the selected PSD') from exc

