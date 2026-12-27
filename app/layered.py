"""Write layered RGB/8 PSD files locally, using Pillow and the standard library.

Reference: Adobe Photoshop File Formats Specification, PSD v1.
https://www.adobe.com/devnet-apps/photoshop/fileformatashtml/

The caller owns the original images and handles file selection and replacement.
No Photoshop installation, network connection or external codec is required.
"""
from __future__ import annotations

import functools
import math
import os
import re
import struct
from contextlib import nullcontext

from PIL import Image


# PackBits run packets become worthwhile at three identical bytes. A literal
# and a repeat packet both represent at most 128 bytes.
_RUN = re.compile(rb"(.)\1{2,}", re.DOTALL)
_U32 = struct.Struct(">I").pack


def _packbits(row: bytes) -> bytes:
    """Encode exactly one channel scan line."""
    out = bytearray()
    p = 0
    for run in _RUN.finditer(row):
        q = run.start()
        while p < q:
            n = min(q - p, 128)
            out.append(n - 1)
            out.extend(row[p:p+n])
            p += n
        groups, tail = divmod(run.end() - p, 128)
        value = row[p]
        if groups:
            out.extend(bytes((129, value)) * groups)
        if tail:
            out.extend((257 - tail if tail > 1 else 0, value))
        p = run.end()
    while p < len(row):
        n = min(len(row) - p, 128)
        out.append(n - 1)
        out.extend(row[p:p+n])
        p += n
    return bytes(out)


def _patch(fp, position, payload):
    end = fp.tell()
    fp.seek(position)
    fp.write(payload)
    fp.seek(end)


def _rle(fp, image, box, channels):
    """Write the compression flag, row lengths and channel-major PackBits data."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    start = fp.tell()
    fp.write(b"\x00\x01")
    fp.write(bytes(2 * height * len(channels)))
    lengths = []
    encode = functools.lru_cache(maxsize=128)(_packbits)
    # Stripe processing keeps memory bounded even for print-resolution pages.
    for channel in channels:
        for y in range(top, bottom, 96):
            stop = min(y + 96, bottom)
            data = image.crop((left, y, right, stop)).getchannel(channel).tobytes()
            block = bytearray()
            for pos in range(0, len(data), width):
                packed = encode(data[pos:pos+width])
                block.extend(packed)
                lengths.append(len(packed))
            fp.write(block)
    encode.cache_clear()
    # Explicit PackBits NOP keeps even alignment while leaving every byte
    # accounted for in the final scan line's compressed length.
    if (fp.tell() - start) % 2:
        fp.write(b"\x80")
        lengths[-1] += 1
    _patch(fp, start + 2, struct.pack(f">{len(lengths)}H", *lengths))
    return fp.tell() - start


def _resource(key, data):
    return b"8BIM" + struct.pack(">H2xI", key, len(data)) + data + bytes(len(data) % 2)


def _name_fields(name, index):
    # A Pascal name for legacy readers and an authoritative Unicode name.
    name = str(name).replace("\x00", "").strip() or f"Layer {index}"
    fallback = name.encode("ascii", "ignore").strip()[:255] or f"Layer {index}".encode()
    short = bytes((len(fallback),)) + fallback
    short += bytes(-len(short) % 4)
    encoded = name.encode("utf-16-be")
    full = _U32(len(encoded) // 2) + encoded
    full += bytes(-len(full) % 4)
    return (bytes(8) + short + b"8BIMluni" + _U32(len(full)) + full
            + b"8BIMlyid" + _U32(4) + _U32(index))


def _check(layers, dpi):
    items = tuple(layers)
    if not 1 <= len(items) <= 32767:
        raise ValueError("PSD 至少需要一个图层 / Missing or invalid PSD layer count")
    if not math.isfinite(float(dpi)) or not 0 < float(dpi) < 32768:
        raise ValueError("无效的输出分辨率 / Invalid PSD resolution")
    records = []
    for index, (name, image) in enumerate(items, 1):
        if not isinstance(image, Image.Image) or image.mode not in ("RGBA", "RGB"):
            raise ValueError("图层须使用 RGB 或 RGBA / Layers must use RGB or RGBA")
        if index == 1:
            size = image.size
            if not all(1 <= d <= 30000 for d in size):
                raise ValueError("PSD 单边尺寸须在 1 至 30000 像素之间 / Invalid PSD dimensions")
        if image.size != size:
            raise ValueError("全部图层须使用同一画布尺寸 / All layers must have the same canvas size")
        if image.mode == "RGB":
            image = image.convert("RGBA")
        box = image.getbbox(alpha_only=True)
        # Keep an entirely transparent layer editable as a one-pixel empty tile.
        box = box or (0, 0, 1, 1)
        records.append((image, box, _name_fields(name, index)))
    return records


def _write(fp, records, dpi):
    width, height = records[0][0].size
    merged = records[0][0].copy()
    full = (0, 0, width, height)
    for image, box, _ in records[1:]:
        left, top, right, bottom = box
        for y in range(top, bottom, 128):
            rect = (left, y, right, min(y + 128, bottom))
            merged.paste(Image.alpha_composite(merged.crop(rect), image.crop(rect)), rect)
    transparent = merged.getextrema()[3][0] < 255
    if transparent:
        # Adobe's merged color planes are matted against white. Per-layer color
        # data below always remain straight RGB with independent transparency.
        alpha = merged.getchannel("A")
        matte = Image.new("RGBA", merged.size, "white")
        matte.paste(merged, (0, 0), alpha)
        matte.putalpha(alpha)
        merged = matte
        del alpha, matte
    channels = "RGBA" if transparent else "RGB"
    fp.write(struct.pack(">4sH6xHIIHH", b"8BPS", 1, len(channels), height, width, 8, 3))
    fp.write(_U32(0))  # no color mode data for RGB
    fixed = round(float(dpi) * 65536)
    resolution = struct.pack(">IHHIHH", fixed, 1, 1, fixed, 1, 1)
    resources = _resource(1005, resolution) + _resource(1024, struct.pack(">H", len(records) - 1))
    fp.write(_U32(len(resources)) + resources)
    outer = fp.tell()
    fp.write(bytes(8))  # layer/mask length and layer info length
    fp.write(struct.pack(">h", -len(records) if transparent else len(records)))
    locations = []
    for _, (left, top, right, bottom), extra in records:
        fp.write(struct.pack(">iiiiH", top, left, bottom, right, 4))
        lengths = []
        for channel_id in (0, 1, 2, -1):
            fp.write(struct.pack(">h", channel_id))
            lengths.append(fp.tell())
            fp.write(bytes(4))
        locations.append(lengths)
        fp.write(b"8BIMnorm\xff\x00\x08\x00")
        fp.write(_U32(len(extra)) + extra)
    for (image, box, _), lengths in zip(records, locations):
        for band, pos in zip("RGBA", lengths):
            _patch(fp, pos, _U32(_rle(fp, image, box, band)))
    info_length = fp.tell() - outer - 8
    fp.write(bytes(-info_length % 4))
    info_length = fp.tell() - outer - 8
    fp.write(_U32(0))  # empty global layer mask
    _patch(fp, outer, struct.pack(">II", fp.tell() - outer - 4, info_length))
    _rle(fp, merged, full, channels)


def save_psd(path, layers, dpi=300):
    """Save (name, full-canvas Pillow image) pairs, ordered bottom to top.

    Accept a filesystem path or a seekable binary stream. Names use UTF-16.
    Layer pixels retain their alpha and positions. All layers are visible,
    normal-blended raster layers, including text rendered by the caller.
    """
    records = _check(layers, dpi)
    own_file = isinstance(path, (str, bytes, os.PathLike))
    with (open(path, "wb") if own_file else nullcontext(path)) as fp:
        if not fp.seekable() or not fp.writable():
            raise ValueError("需要可定位的二进制输出 / A writable, seekable stream is required")
        fp.seek(0)
        _write(fp, records, dpi)
        if not own_file:
            fp.truncate()
    return path

