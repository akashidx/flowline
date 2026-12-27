"""Offline SoilGrids surface-soil reference. Coordinates are WGS 84 lon, lat (degrees).
Values are percentages. Missing cells remain unavailable, never interpolated.
No network access, soil-class assignment, curve-number or infiltration conversion.
"""
import csv
import io
import json
import math
import struct
import zlib
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "climate"
MAGIC = b"FLSOIL1\0"
W, H, SCALE, TILE = 2560, 2080, 40, 64
WEST, NORTH, EAST, SOUTH = 72, 55, 136, 3
NCOL = (W + TILE - 1) // TILE
NROW = (H + TILE - 1) // TILE
N = TILE * TILE
NODATA = -32768
HEADER = struct.Struct("<8s4H")
OFFSETS = struct.Struct("<%dI" % (NROW * NCOL + 1))
FIELDS = ("clayPct", "siltPct", "sandPct", "wv33Pct", "wv33Q05Pct", "wv33Q95Pct",
          "wv1500Pct", "wv1500Q05Pct", "wv1500Q95Pct")
NBYTES = N * 2 * len(FIELDS)
SOURCE = "ISRIC – World Soil Information, SoilGrids"
LICENSE = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
SOURCE_URL = "https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_04.html"
_BAD = "土壤数据校验失败 / Invalid soil data"


def metadata():
    """Provenance, data coverage, licensing, quality checks and retrieval records."""
    return json.loads((ROOT / "soil.json").read_text(encoding="utf-8-sig"))


def _num(value):
    try:
        number = float(value)
        if not isinstance(value, bool) and math.isfinite(number):
            return number
    except (ValueError, TypeError, OverflowError):
        pass
    raise ValueError("请输入有限数值 / Expected a finite number")


def _point(lon, lat):
    x, y = _num(lon), _num(lat)
    if not (-180 <= x <= 180 and -90 <= y <= 90):
        raise ValueError("经纬度超出范围 / Invalid longitude or latitude")
    return x, y


def _idx(x, y):
    # Exact decimal boundaries map east and south, as in north-up raster indexing.
    col = math.floor((Decimal(str(x)) - WEST) * SCALE)
    row = math.floor((NORTH - Decimal(str(y))) * SCALE)
    return col, row


def _km(x, y, u, v):
    a = math.sin(math.radians((v-y)/2))**2
    b = math.cos(math.radians(y))*math.cos(math.radians(v))*math.sin(math.radians((u-x)/2))**2
    return 12742 * math.asin(math.sqrt(min(1.0, max(0.0, a+b))))


def _file():
    path = ROOT / "soil.bin"
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return path, stat.st_size, stat.st_mtime_ns


@lru_cache(maxsize=2)
def _offsets(src):
    path, size, _ = src
    with path.open("rb") as f:
        header, raw = f.read(HEADER.size), f.read(OFFSETS.size)
    if header != HEADER.pack(MAGIC, W, H, TILE, len(FIELDS)) or len(raw) != OFFSETS.size:
        raise ValueError(_BAD)
    offsets = OFFSETS.unpack(raw)
    if (offsets[0] != HEADER.size + OFFSETS.size or offsets[-1] != size or
            any(not 0 < b-a <= NBYTES+1024 for a,b in zip(offsets,offsets[1:]))):
        raise ValueError(_BAD)
    return offsets


@lru_cache(maxsize=32)
def _tile(src, tile):
    offsets = _offsets(src)
    first, last = offsets[tile:tile+2]
    with src[0].open("rb") as f:
        f.seek(first)
        block = f.read(last-first)
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(block, NBYTES+1)
    except zlib.error:
        raise ValueError(_BAD) from None
    if not decoder.eof or decoder.unused_data or len(raw) != NBYTES:
        raise ValueError(_BAD)
    return raw


def _sample(src, col, row):
    tile = (row//TILE)*NCOL + col//TILE
    i = row%TILE*TILE + col%TILE
    raw = _tile(src, tile)
    values = []
    for offset in range(i, NBYTES, N*2):
        encoded = raw[offset] | (raw[offset+N] << 8)
        if encoded == (NODATA & 65535):
            values.append(None)
        elif 0 <= encoded <= 1000:
            values.append(encoded / 10)
        else:
            raise ValueError(_BAD)
    return dict(zip(FIELDS, values))


def _record(src, x, y, col, row):
    rec = dict(available=False, lon=x, lat=y, centerLon=None, centerLat=None,
               distanceKm=None, step=1/SCALE, depth="0–5 cm", depthCm=[0,5],
               source=SOURCE, sourceUrl=SOURCE_URL, license=LICENSE, licenseUrl=LICENSE_URL,
               year=None, publicationYears=[2021,2023], crs="EPSG:4326", row=None, col=None,
               qualityFlags=[],
               **dict.fromkeys(FIELDS))
    if not (0 <= col < W and 0 <= row < H):
        return dict(rec, reason="outside")
    if src is None:
        return dict(rec, reason="missing")
    u = WEST + (col + 0.5)/SCALE
    v = NORTH - (row + 0.5)/SCALE
    values = _sample(src, col, row)
    n = sum(value is not None for value in values.values())
    rec.update(available=n>0, reason="ok" if n==len(FIELDS) else "partial" if n else "nodata",
               row=row, col=col, centerLon=round(u, 6), centerLat=round(v, 6),
               distanceKm=round(_km(x,y,u,v), 3), **values)
    # Separate source layers have different masks and prediction models.
    # Preserve the original values and flag inconsistent pairs for review.
    for lower, upper, flag in (
        ("wv1500Pct", "wv33Pct", "reversedWater"),
        ("wv33Q05Pct", "wv33Q95Pct", "reversed33Interval"),
        ("wv1500Q05Pct", "wv1500Q95Pct", "reversed1500Interval"),
    ):
        if rec[lower] is not None and rec[upper] is not None and rec[lower] > rec[upper]:
            rec["qualityFlags"].append(flag)
    return rec


def lookup(lon, lat):
    """Return only the containing cell. Use reason for no-data, outside or missing."""
    x, y = _point(lon, lat)
    return _record(_file(), x, y, *_idx(x, y))


def nearby(lon, lat, max_km=12, limit=3):
    """Other full cells within max_km of the input. Never replaces the requested cell."""
    x, y = _point(lon, lat)
    radius = _num(max_km)
    count = _num(limit)
    if not 0 < radius <= 50 or not count.is_integer() or not 1 <= count <= 50:
        raise ValueError("最大 50 千米，最多 50 项 / At most 50 km and 50 rows")
    col, row = _idx(x, y)
    src = _file()
    if not src or not (0 <= col < W and 0 <= row < H):
        return []
    # Conservative range for the latitude band of this fixed extract.
    dy = math.ceil(radius*SCALE/110) + 1
    dx = math.ceil(radius*SCALE/61) + 1
    candidates = []
    for j in range(max(0,row-dy), min(H,row+dy+1)):
        for i in range(max(0,col-dx), min(W,col+dx+1)):
            if (i,j)==(col,row):
                continue
            d = _km(x, y, WEST+(i+0.5)/SCALE, NORTH-(j+0.5)/SCALE)
            if d <= radius:
                candidates.append((d, j, i))
    choices = []
    for _,j,i in sorted(candidates):
        rec = _record(src, x, y, i, j)
        if rec["reason"] == "ok" and not rec["qualityFlags"]:
            choices.append(rec)
            if len(choices) >= count:
                break
    return choices


def csvfile(lon, lat, include_nearby=False):
    """UTF-8 CSV text. Nearby alternatives, when requested, are labelled separately."""
    target = lookup(lon, lat)
    records = [target] + (nearby(lon, lat) if include_nearby else [])
    stream = io.StringIO(newline="")
    fields = ("lon", "lat", "centerLon", "centerLat", "distanceKm", "reason", "step",
              "depth", *FIELDS, "source", "sourceUrl", "license", "licenseUrl", "crs")
    writer = csv.writer(stream)
    writer.writerow(["selection", *fields, "qualityFlags", "period"])
    for n, record in enumerate(records):
        writer.writerow(["nearby" if n else "requested", *(record[k] for k in fields),
                         "|".join(record["qualityFlags"]),
                         "multi-year predictions (methods published 2021 and 2023)"])
    return stream.getvalue()

