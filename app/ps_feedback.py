"""Propose changes to SWMM impervious percentages from an explicit design mask.

Read-only. Does not write an INP, launch an application or run a simulation.
Pair with psd_mask.py. Uses the actual Sheet operations from the live Atlas.
"""
from __future__ import annotations

import base64
from collections import defaultdict
from io import BytesIO
import math
import re

from PIL import Image, ImageDraw

if __package__:
    from .psd_mask import BASE, MASK, FeedbackError, require, read_layers
else:
    from psd_mask import BASE, MASK, FeedbackError, require, read_layers

PAGES = ('01-Catchments', '02-Impervious', '03-Slope', '04-Runoff', '05-Overflow',
         '06-Fill', '08-Comparison', '09-Landscape')
AREA_FACTORS = {'ha': 10000., 'ac': 4046.8564224}
MAP_FACTORS = {'FEET': .3048 ** 2, 'METERS': 1.}
SUPERSAMPLE = 4


def _identify(atlas, texts, page_id):
    normalized = [' '.join(s.split()) for s in texts]
    pages = [name for name in PAGES if f'FL {name.upper()} / A3' in normalized]
    board = any(s.startswith('PLATE ') and 'SWMM' in s for s in normalized)
    if board and any('L A N D S C A P E' in s for s in normalized):
        pages.append('09-Landscape')
    require(len(pages) == 1 and page_id in (None, pages[0]), 'page',
            '无法匹配图纸编号。请使用 01–06、08 或 09 原图并保留页码与页脚',
            'Cannot match sheet. Use an original sheet 01–06, 08 or 09 with its page ID and footer')
    if pages[0] == '09-Landscape':
        keys = [m[1] for s in normalized
                if (m := re.search(r'· ([0-9a-f]{10}) · [A-Z]+ / [A-Z]+$', s))]
    else:
        keys = [m[1] for s in normalized
                if (m := re.match(r'^(?:MODEL|模型) ([0-9a-f]{10}) / ', s))]
    require(keys == [atlas.key], 'source',
            '图纸的模型标记与当前工程不一致。请打开当时导出的 INP，或重新出图',
            'Model marker differs from the current INP. Open the exact exported project or export again')
    return pages[0]


def _ring(points):
    result = []
    for p in points:
        if not result or p != result[-1]:
            result.append(p)
    if len(result) > 1 and result[0] == result[-1]:
        result.pop()
    return result


def _area(points):
    ox, oy = points[0]
    return .5 * abs(math.fsum((x-ox)*(v-oy) - (u-ox)*(y-oy)
                             for (x,y), (u,v) in zip(points, points[1:]+points[:1])))


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])


def _simple(ring, k, budget):
    n = len(ring)
    require(n >= 3 and _area(ring) > 1.e-12, 'degenerate',
            f'{k} 的多边形面积为零或顶点不足', f'{k} has a degenerate polygon')
    require(len(set(ring)) == n, 'self_intersection',
            f'{k} 的多边形包含重复顶点', f'{k} has repeated polygon vertices')
    edges = []
    for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
        c = ring[(i+2) % n]
        if _cross(a, b, c) == 0:
            require((a[0]-b[0])*(c[0]-b[0]) + (a[1]-b[1])*(c[1]-b[1]) <= 0,
                    'self_intersection', f'{k} 的边界存在折返', f'{k} has a doubled-back edge')
        edges.append((min(a[0],b[0]), max(a[0],b[0]), min(a[1],b[1]), max(a[1],b[1]), i, a, b))
    active = []
    for left, right, top, bottom, i, a, b in sorted(edges):
        budget -= len(active)
        require(budget >= 0, 'geometry_size', '几何过于复杂，请简化边界',
                'Geometry too complex, simplify the boundaries')
        active = [q for q in active if q[0] >= left]
        for _, lo, hi, j, c, d in active:
            if bottom < lo or top > hi or abs(j-i) in (1,n-1):
                continue
            ab = _cross(a,b,c) * _cross(a,b,d)
            cd = _cross(c,d,a) * _cross(c,d,b)
            require(ab > 0 or cd > 0, 'self_intersection',
                    f'{k} 边界存在自相交', f'{k} polygon intersects itself')
        active.append((right,top,bottom,i,a,b))
    return budget


def _validate_input(a):
    rows = a.rows['SUBCATCHMENTS']
    ids = list(a.sub)
    require(len(ids) == len(rows) == len(set(k.casefold() for k in ids)), 'sub_ids',
            '汇水区编号重复或定义不完整', 'Duplicate or incomplete subcatchment records')
    require(0 < len(ids) <= 5000 and len(a.rows['POLYGONS']) <= 50_000,
            'geometry_size', '需要 1 至 5000 个汇水区及不超过 5 万个边界点',
            'Expected 1 to 5000 subcatchments and at most 50000 boundary vertices')
    require(set(a.poly) == set(ids) and sum(map(len, a.poly.values())) == len(a.rows['POLYGONS']),
            'geometry_missing', '汇水区与边界编号不一致，或有缺失坐标',
            'Missing coordinates or polygon IDs do not match subcatchments')
    require(a.flow in ('LPS','CMS','MLD','CFS','GPM','MGD') and a.areas in AREA_FACTORS
            and a.si == (a.flow in ('LPS','CMS','MLD')), 'units',
            '模型流量与面积单位不一致', 'Inconsistent flow and area units')
    lids = defaultdict(float)
    for row in a.rows['LID_USAGE']:
        require(len(row) >= 4 and row[0] in a.sub, 'lid', 'LID 汇水区或占地记录无效',
                'Invalid LID subcatchment or footprint')
        try:
            units, footprint = float(row[2]), float(row[3])
        except ValueError:
            units, footprint = -1, -1
        require(math.isfinite(footprint) and footprint >= 0 and units.is_integer() and units >= 0,
                'lid', 'LID 数量或面积无效', 'Invalid LID count or area')
        lids[row[0]] += units * footprint * (1 if a.si else .3048**2)
    budget = 2_000_000
    for k in ids:
        require(a.area[k] is not None and 0 < a.area[k] < 1.e10 and a.imp[k] is not None
                and 0 <= a.imp[k] <= 100, 'parameters',
                f'{k} 的面积或不透水率无效', f'{k} has invalid area or impervious percentage')
        require(lids[k] <= a.area[k]*AREA_FACTORS[a.areas] + 1.e-5, 'lid',
                f'{k} 的设施占地超过分区面积', f'LID footprint exceeds zone area in {k}')
        ring = _ring(a.poly[k])
        require(all(abs(x)<1.e12 and abs(y)<1.e12 for x,y in ring), 'coordinates',
                '输入坐标超出地图处理范围', 'Coordinates outside supported range')
        budget = _simple(ring, k, budget)
    return lids


def _polygons(a, sheet, size):
    from sheet import W, H, n
    # In all supported sheets a stroked fill in 03 Catchments is a subcatchment.
    # Compare every vertex with the source before relying on the operation order.
    drawings = [p for op,p,_,stroke,_ in sheet.groups.get(BASE, ()) if op == 'polygon' and stroke]
    require(len(drawings) == len(a.poly), 'geometry_count',
            '图纸边界数量与模型不符', 'Sheet polygon count differs from the model')
    source = [xy for ring in a.poly.values() for xy in ring]
    drawn = [xy for ring in drawings for xy in ring]
    xx, yy = zip(*source)
    u, v = zip(*drawn)
    x0, y0, u0, v0 = min(xx), max(yy), min(u), min(v)
    sx = (max(u)-u0)/(max(xx)-x0)
    sy = (max(v)-v0)/(y0-min(yy))
    require(sx > 0 and math.isclose(sx,sy,rel_tol=1.e-7), 'transform',
            '无法验证原始绘图比例', 'Cannot verify map transform')
    width, height = size
    result = {}
    for (key, ring), art in zip(a.poly.items(), drawings):
        require(len(ring) == len(art) and all(
            math.dist((u0+(x-x0)*sx, v0+(y0-y)*sy), point) < .001
            for (x,y), point in zip(ring, art)), 'transform',
            f'{key} 的图形坐标与分区顶点不一致', f'{key} drawn vertices differ from the model')
        pixels = _ring([(float(n(x))*width/W, float(n(y))*height/H) for x,y in art])
        require(len(pixels) >= 3 and _area(pixels) >= 36 and
                all(0 <= x <= width and 0 <= y <= height for x,y in pixels), 'small_zone',
                f'{key} 边界出图或小于 36 像素²，请提高分辨率或调整范围',
                f'{key} outside canvas or below 36 px². Increase resolution or adjust extents')
        result[key] = pixels
    return result


def _registration(sheet, dpi, size, box, reference):
    original = sheet.pixels(dpi, BASE).getchannel('A')
    require(original.size == size and original.getbbox() == box, 'registration',
            '03 Catchments 的尺寸或定位已变化，请从未变形的原图重做',
            '03 Catchments moved or resized. Use the untransformed original sheet')
    require(original.crop(box).tobytes() == reference.tobytes(), 'registration',
            '03 Catchments 边界像素与当前绘图不符，可能已改动分区或缩放图面',
            '03 Catchments coverage differs from the current drawing. Check boundaries and scale')


def _partial(row, x0, x1):
    """Integrate a constant-per-pixel alpha field along a horizontal segment."""
    lo, hi = int(x0), int(x1)
    if lo == hi:
        return (x1-x0)*row[lo]
    value = (lo+1-x0)*row[lo] + sum(row[lo+1:hi])
    if x1 > hi:
        value += (x1-hi)*row[hi]
    return value


def _measure(rings, box, mask):
    """Analytic horizontal integration, four subrows per pixel, half-open edges."""
    left, top, right, bottom = box
    data = memoryview(mask.tobytes())
    edges = defaultdict(list)
    samples = SUPERSAMPLE
    last = steps = 0
    for key, ring in rings.items():
        for (x,y),(u,v) in zip(ring, ring[1:]+ring[:1]):
            if v < y:
                x,y,u,v = u,v,x,y
            if y == v:
                continue
            start, end = math.ceil(y*samples-.5), math.ceil(v*samples-.5)
            if start >= end:
                continue
            steps += end-start
            require(steps <= 4_000_000, 'geometry_size',
                    '扫描线与边界交点过多，请简化图形', 'Too many scanline intersections')
            edges[start].append((end, key, x, y, (u-x)/(v-y)))
            last = max(last,end)
    active = []
    full, painted = defaultdict(float), defaultdict(float)
    for i in range(last):
        active = [entry for entry in active if entry[0] > i]
        active.extend(edges.get(i, ()))
        if not active:
            continue
        y = (i+.5)/samples
        raw = defaultdict(list)
        for _,key,x0,y0,slope in active:
            raw[key].append(x0+(y-y0)*slope)
        spans = []
        for key, xs in raw.items():
            xs.sort()
            require(len(xs) % 2 == 0)
            spans.extend((lo,hi,key) for lo,hi in zip(xs[::2],xs[1::2]) if hi > lo)
        offset = (i//samples - top)*mask.width
        row = data[offset:offset+mask.width] if top <= y < bottom else None
        end, prev = -1, ''
        for x0,x1,key in sorted(spans):
            require(x0 >= end-1.e-6, 'zone_overlap',
                    f'{prev} 与 {key} 图形重叠，无法唯一分配涂色',
                    f'{prev} and {key} polygons overlap. Paint cannot be assigned uniquely')
            end, prev = x1, key
            full[key] += (x1-x0)/samples
            lo, hi = max(x0,left), min(x1,right)
            if row is not None and lo < hi:
                painted[key] += _partial(row, lo-left, hi-left)/(255*samples)
    for key, ring in rings.items():
        exact = _area(ring)
        require(full[key] > 0 and abs(full[key]-exact)/exact <= .01, 'resolution',
                f'{key} 栅格面积与几何面积差异超过 1%，请提高分辨率',
                f'{key} sampled area differs from geometric area by over 1%. Increase resolution')
    return full, painted


def _thumbnail(rings, size, box, mask, detail=False):
    width = min(760, size[0])
    height = round(width*size[1]/size[0])
    sx, sy = width/size[0], height/size[1]
    canvas = Image.new('RGB', (width,height), '#f7faf9')
    draw = ImageDraw.Draw(canvas)
    for ring in rings.values():
        draw.polygon([(round(x*sx),round(y*sy)) for x,y in ring],
                     fill='#d5e7e5',outline='#46847f')
    x,y,r,b = box
    paint = mask.resize((max(1,round((r-x)*sx)),max(1,round((b-y)*sy))),Image.Resampling.BOX)
    canvas.paste('#ea7132',(round(x*sx),round(y*sy),round(x*sx)+paint.width,round(y*sy)+paint.height), paint)
    data = BytesIO()
    if detail:
        # Fit the whole mapped site, including unpainted zones. Excluded off-site strokes
        # stay visible on the full-sheet preview for checking alignment.
        xs,ys=zip(*(pt for ring in rings.values() for pt in ring))
        canvas=canvas.crop((max(0,int(min(xs)*sx)-7),max(0,int(min(ys)*sy)-7),
                            min(width,int(max(xs)*sx)+8),min(height,int(max(ys)*sy)+8)))
    canvas.save(data,format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(data.getvalue()).decode('ascii')


def conversion(assumption,area,available,coverage,strength,nonlid,before):
    request = (area if assumption == 'targeted' else available*coverage)*strength
    reduced = min(available, request)
    after = max(0., before - 100*reduced/nonlid) if nonlid else before
    after = min(before, round(after, 6)) if reduced > 0 else before
    reduced = (before-after)*nonlid/100
    return request,after,reduced

def read_feedback(path, atlas, *, page_id=None, strength=1.0, assumption='uniform', preview=True, geometry=None):
    """Return only a proposal. Never mutate the current INP or a design document.

    Read errors are FeedbackError (ValueError) with code, zh and en attributes.
    coverage is 0..1 and includes alpha. before/after are percent (0..100).
    area_m2 is equivalent model footprint. removed_m2 excludes existing LID land.
    """
    require(assumption in ('uniform','targeted') and type(strength) in (float,int)
            and 0 <= strength <= 1, 'mode', '改造强度应介于 0 和 1 之间',
            'Select uniform or targeted mode with strength between 0 and 1')
    size, dpi, texts, base_box, original, box, mask = read_layers(path)
    page_id = _identify(atlas, texts, page_id)
    lids = _validate_input(atlas)
    try:
        sheet = atlas.page(page_id)
    except (ValueError, StopIteration, KeyError, IndexError) as exc:
        raise FeedbackError('sheet', '无法重建图纸，请恢复相应模拟与基准，或使用 02 不透水率图纸',
                            'Cannot recreate sheet. Restore its run and baseline or use sheet 02') from exc
    rings = _polygons(atlas, sheet, size)
    try:
        _registration(sheet, dpi, size, base_box, original)
    except FeedbackError as error:
        if page_id != '09-Landscape' or error.code != 'registration':
            raise
        # Older exports include the long section and the hydrograph fill in 03.
        # Accept only a byte-exact reconstruction with or without the current base.
        import copy
        if __package__:
            from .boards import board
        else:
            from boards import board
        old = copy.copy(atlas)
        for comparison in ([atlas.compare, None] if atlas.compare else [None]):
            old.compare = comparison
            try:
                _registration(board(old,legacy_layers=True), dpi, size, base_box, original)
            except FeedbackError:
                continue
            break
        else:
            raise error
    full, painted = _measure(rings, box, mask)
    histogram = mask.histogram()
    ink = sum(i*v for i,v in enumerate(histogram))/255
    inside = math.fsum(painted.values())
    require(inside > 1.e-6, 'outside', '蒙版未覆盖任何汇水区',
            'No paint intersects a mapped subcatchment')
    require(inside <= ink + 1.e-5)
    outside = max(0., ink-inside)
    fraction = outside / ink
    partial = sum(histogram[1:255])/sum(histogram[1:])
    warnings = []
    def warn(code, zh, en, key=None):
        warnings.append(dict(code=code, zh=zh, en=en, id=key))
    if outside >= .01:
        warn('outside', f'{fraction:.2%} 加权涂色在汇水区外，已排除',
             f'{fraction:.2%} of weighted paint falls outside subcatchments and was excluded')
    if partial > .05:
        warn('partial_alpha', '半透明画笔按像素透明度加权，颜色不影响结果',
             'Semi-transparent paint contributes in proportion to pixel alpha, regardless of color')
    mapfactor = MAP_FACTORS.get(atlas.mapunit)
    if mapfactor is None:
        warn('map_units', '地图单位不明，仅按模型面积和图面比例折算',
             'Unknown map units. Only the model area and relative drawing coverage were used')
    if assumption == 'uniform':
        warn('uniform', '按区内不透水面均匀分布估算，不推断硬化面或设施的实际位置',
             'Assumes uniform impervious distribution. No actual pavement or LID locations inferred')
    else:
        warn('targeted', '按涂色全部位于非设施硬化面估算，请复核现状铺装与既有设施',
             'Assumes all painted land is non-LID pavement. Verify surfaces and existing facilities')
    rows = []
    for key, vertices in rings.items():
        pixels = painted[key]
        if pixels <= 1.e-7:
            continue
        coverage = min(1., pixels/full[key])
        total = atlas.area[key]*AREA_FACTORS[atlas.areas]
        nonlid = max(0., total-lids[key])
        before = atlas.imp[key]
        available = nonlid*before/100
        area = total*coverage
        geo = _area(_ring(atlas.poly[key]))*mapfactor if mapfactor is not None else None
        request,after,reduced = conversion(assumption,area,available,coverage,strength,nonlid,before)
        if request > available + 1.e-6:
            warn('capped', f'{key} 已按现有非设施不透水面积封顶',
                 f'{key} capped at existing non-LID impervious area', key)
        if lids[key] > 0:
            warn('lid', f'{key} 已从计算基数扣除现有设施面积，需核对位置',
                 f'{key} excludes LID area from the calculation. Verify its location', key)
        if geo is not None and abs(geo-total)/total > .05:
            warn('area_mismatch', f'{key} 图形与模型面积差异超过 5%，以模型面积折算',
                 f'{key} map and model areas differ by over 5%. Used the model area', key)
        if pixels < 4:
            warn('tiny_paint', f'{key} 涂色不足 4 个等效像素，请复核',
                 f'{key} covers fewer than 4 equivalent pixels. Review manually', key)
        if after >= before:
            warn('unchanged', f'{key} 没有可减少的不透水面积或变化过小',
                 f'{key} no convertible area or change below reporting precision', key)
        xs,ys = zip(*vertices)
        rows.append(dict(id=key, area_m2=area, zone_m2=total, lid_m2=lids[key], nonlid_m2=nonlid,
                         map_area_m2=geo, map_painted_m2=None if geo is None else geo*coverage,
                         coverage=coverage, coverage_pct=coverage*100, before=before, after=after,
                         reduction_pp=before-after, removed_m2=reduced, pixels=pixels,
                         bounds_px=[min(xs),min(ys),max(xs),max(ys)], changed=after < before))
    require(rows, 'outside', '改造面积不足以统计', 'Painted area too small to measure')
    totals = dict(area_m2=math.fsum(row['area_m2'] for row in rows),
                  removed_m2=math.fsum(row['removed_m2'] for row in rows),
                  changed=sum(row['changed'] for row in rows), touched=len(rows),
                  mask_px=ink, inside_px=inside, outside_px=outside, outside_fraction=fraction,
                  partial_fraction=partial)
    result = dict(schema='flowline.ps-feedback.v1', ok=True, layer=MASK, page_id=page_id,
                  source=atlas.key, dpi=dpi, width=size[0],height=size[1], map_unit=atlas.mapunit,
                  assumption=assumption, strength=strength, rows=rows, totals=totals,
                  warnings=warnings, mask_bounds=list(box))
    if geometry is not None:
        geometry(rings,box,mask)
    if preview:
        result['preview'] = _thumbnail(rings, size, box, mask)
        result['detail'] = _thumbnail(rings, size, box, mask, True)
    return result

