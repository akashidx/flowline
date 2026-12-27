"""Model TIN sections on a Flowline design plate.

Distances are plan distances in metres.  Z comes only from terrain triangles,
never from SWMM parameters, rendered meshes, or a line across a missing face.
Paint is a weight on that profile, not a proposed cut or a new grade.
"""
from __future__ import annotations

from bisect import bisect_right
import heapq
import math


def _number(v):
    if isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) or abs(v) >= 1e10:
        raise ValueError("Invalid coordinate / 坐标无效")
    return float(v)


def _point(v, ox, oy):
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ValueError("Expected XYZ / 需要三维坐标")
    return (_number(v[0]) - ox, _number(v[1]) - oy, _number(v[2]))


def _centroid(poly):
    """Area and centre of a convex brush piece, CW and CCW both accepted."""
    x, y, _ = poly[0]
    area = sx = sy = 0.
    for i in range(1, len(poly) - 1):
        a, b, _ = poly[i]
        c, d, _ = poly[i + 1]
        u = (a - x) * (d - y) - (b - y) * (c - x)
        area += u
        sx += u * ((a - x) + (c - x))
        sy += u * ((b - y) + (d - y))
    if area:
        return abs(area) / 2, x + sx / (3 * area), y + sy / (3 * area)


def _prepare(paint, key):
    if paint.get("units") != "m" or not paint.get("terrain"):
        raise ValueError("Metric TIN required / 缺少米制三角网")
    terrain = paint["terrain"]
    if key not in terrain or not terrain[key].get("vertices"):
        raise ValueError("No terrain in selected zone / 选区缺少地形")
    ox, oy, _ = _point(terrain[key]["vertices"][0], 0, 0)
    grids = []
    span = 1.
    for k, grid in terrain.items():
        vertices = [_point(v, ox, oy) for v in grid["vertices"]]
        faces = grid["faces"]
        for f in faces:
            if len(f) != 3 or any(type(i) is not int or not 0 <= i < len(vertices) for i in f):
                raise ValueError("Invalid TIN face / 三角网索引无效")
            a, b, c = (vertices[i] for i in f)
            if (b[0] - a[0]) * (c[1] - a[1]) == (b[1] - a[1]) * (c[0] - a[0]):
                raise ValueError("Degenerate TIN face / 地形三角形投影面积为零")
        if faces:
            span = max(span, max(max(abs(x), abs(y)) for x, y, _ in vertices))
            grids.append((k, vertices, faces))
    eps = max(1e-10, span * 1e-12)
    pieces, centres = [], []
    for zone in paint["zones"]:
        k = zone["id"]
        for pc in zone["pieces"]:
            a = pc["alpha"]
            if type(a) is not int or not 1 <= a <= 255:
                raise ValueError("Invalid paint alpha / 笔触权重无效")
            poly = [_point(v, ox, oy) for v in pc["xyz"]]
            if len(poly) < 3:
                raise ValueError("Invalid brush polygon / 笔触面无效")
            centre = _centroid(poly)
            if centre is None or centre[0] <= eps ** 2:
                continue
            pieces.append((k, a, poly))
            if k == key:
                area, x, y = centre
                centres.append((a * area, x, y))
    if not centres:
        raise ValueError("No positive paint in selected zone / 选区没有有效笔触")
    w = math.fsum(a for a, x, y in centres)
    cx = math.fsum(a * x for a, x, y in centres) / w
    cy = math.fsum(a * y for a, x, y in centres) / w
    # A disconnected mask or a hole can put its centroid outside the paint.
    nearest = min(centres, key=lambda c: (c[1] - cx) ** 2 + (c[2] - cy) ** 2)
    anchors = list(dict.fromkeys([(cx, cy), nearest[1:], max(centres)[1:]]))
    return (ox, oy), anchors, grids, pieces, eps


def _cut(poly, eps):
    """Section a convex polygon in local station, perpendicular, Z coordinates."""
    if all(v[1] > eps for v in poly) or all(v[1] < -eps for v in poly):
        return
    hits = []
    s0, t0, z0 = poly[-1]
    for s, t, z in poly:
        if abs(t) <= eps:
            hits.append((s, z))
        elif (t > eps and t0 < -eps) or (t < -eps and t0 > eps):
            r = t0 / (t0 - t)
            hits.append((s0 + r * (s - s0), z0 + r * (z - z0)))
        s0, t0, z0 = s, t, z
    if len(hits) >= 2:
        s, z = min(hits)
        e, h = max(hits)
        if e - s > eps:
            return s, e, z, h


def _envelope(intervals, eps):
    """Union of overlapping pieces. An edge shared by two pixel runs counts once."""
    starts = sorted(intervals)
    knots = sorted({v for s, e, a in starts for v in (s, e)})
    active, spans = [], []
    i = 0
    for s, e in zip(knots, knots[1:]):
        while i < len(starts) and starts[i][0] <= s:
            _, end, a = starts[i]
            heapq.heappush(active, (-a, end))
            i += 1
        while active and active[0][1] <= s:
            heapq.heappop(active)
        if active:
            a = -active[0][0]
            if spans and spans[-1][2] == a and s - spans[-1][1] <= eps:
                spans[-1] = (spans[-1][0], e, a)
            else:
                spans.append((s, e, a))
    return ([r[1] for r in spans], spans)


class _Ambiguous(Exception):
    pass


def _slice(grids, pieces, key, x, y, dx, dy, eps):
    def project(q):
        vx, vy, vz = q
        a, b = vx - x, vy - y
        return (a * dx + b * dy, b * dx - a * dy, vz)

    terrain, paint = [], {}
    for k, vertices, faces in grids:
        pts = [project(v) for v in vertices]
        for i, j, l in faces:
            a, b, c = pts[i], pts[j], pts[l]
            if (a[1] > eps and b[1] > eps and c[1] > eps or
                    a[1] < -eps and b[1] < -eps and c[1] < -eps):
                continue
            cut = _cut((a, b, c), eps)
            if cut:
                terrain.append((*cut, k))
    if not terrain:
        return
    for k, alpha, poly in pieces:
        cut = _cut([project(v) for v in poly], eps)
        if cut:
            paint.setdefault(k, []).append((cut[0], cut[1], alpha))
    if not paint.get(key):
        return
    envelopes = {k: _envelope(lst, eps) for k, lst in paint.items()}
    terrain.sort()
    start = terrain[0][0]
    last = start
    segments, gaps = [], []
    prev = None
    for s, e, z, h, k in terrain:
        if s < last - eps:
            # Shared diagonal: both triangles supply the same edge. A fold,
            # conflicting heights or two zones sharing a line need a new cut.
            if (prev and k == prev[4] and abs(s - prev[0]) <= eps and
                    abs(e - prev[1]) <= eps and abs(z - prev[2]) < 1e-7 and
                    abs(h - prev[3]) < 1e-7):
                continue
            raise _Ambiguous
        if s > last + eps:
            gaps.append([last - start, s - start])
        else:
            s = last
        if e <= s:
            continue
        prev = (s, e, z, h, k)
        last = e
        ends, spans = envelopes.get(k, ((), ()))
        n = bisect_right(ends, s)
        cursor = s

        def append(to, weight):
            nonlocal cursor
            if e - to <= eps:
                to = e
            if to - cursor > eps or (to == e and to > cursor):
                z0 = z + (h - z) * ((cursor - s) / (e - s))
                z1 = z + (h - z) * ((to - s) / (e - s))
                segments.append(dict(id=k, d0=cursor - start, d1=to - start,
                                     z0=z0, z1=z1, alpha=weight))
                cursor = to

        while n < len(spans) and spans[n][0] < e:
            u, v, alpha = spans[n]
            append(max(s, u), 0)
            append(min(e, v), alpha)
            n += 1
        append(e, 0)
    selected = [r for r in segments if r["id"] == key and r["alpha"]]
    if not selected:
        return
    painted = [r for r in segments if r["alpha"]]
    def length(rows, weighted=False):
        return math.fsum((r["d1"] - r["d0"]) * (r["alpha"] / 255 if weighted else 1.) for r in rows)
    weighted = length(selected, True)
    if weighted <= eps:
        return
    # Choose a station inside a painted run, irrespective of triangle tessellation.
    runs = []
    for r in selected:
        if runs and r["d0"] == runs[-1][1] and r["alpha"] == runs[-1][2]:
            runs[-1][1] = r["d1"]
        else:
            runs.append([r["d0"], r["d1"], r["alpha"]])
    run = max(runs, key=lambda q: (q[1] - q[0]) * q[2])
    d = (run[0] + run[1]) / 2
    row = next(r for r in selected if r["d0"] <= d <= r["d1"])
    z = row["z0"] + (row["z1"] - row["z0"]) * ((d - row["d0"]) / (row["d1"] - row["d0"]))
    total = last - start
    return start, dict(segments=segments, gaps=gaps, length_m=total,
                       min_z=min(min(r["z0"], r["z1"]) for r in segments),
                       max_z=max(max(r["z0"], r["z1"]) for r in segments),
                       covered_m=length(segments), painted_m=length(painted),
                       weighted_m=length(painted, True), selected_m=length(selected),
                       selected_weighted_m=weighted, target_d=d, target_z=z)


def solve(paint, zone_id, angle=None):
    """Return an A→A′ metric section. Angle is CCW from +X, modulo 180°.

    Auto compares transects passing through the weighted centre of the chosen
    mask, favouring known terrain on both sides and substantial brush coverage.
    Gaps are open horizontal station intervals [d0, d1], in metres from A.
    """
    try:
        origin, anchors, grids, pieces, eps = _prepare(paint, zone_id)
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed paint or TIN / 笔触或三角网格式不正确") from exc
    if angle is None:
        angles = range(-85, 91, 5)
    else:
        a = _number(angle) % 180
        angles = [a - 180 if a > 90 else a]
    for cx, cy in anchors:
        best = None
        for a in angles:
            dx, dy = (0., 1.) if a == 90 else (math.cos(math.radians(a)), math.sin(math.radians(a)))
            for offset in (0., 64 * eps, -64 * eps):
                x, y = cx - offset * dy, cy + offset * dx
                try:
                    hit = _slice(grids, pieces, zone_id, x, y, dx, dy, eps)
                except _Ambiguous:
                    continue
                if not hit:
                    if offset:
                        continue
                    break
                start, s = hit
                context = min(s["target_d"], s["length_m"] - s["target_d"])
                score = (s["covered_m"] + .36 * context + .95 * s["selected_weighted_m"]
                         + .55 * s["weighted_m"] - .3 * (s["length_m"] - s["covered_m"]))
                if s["gaps"]:
                    # Prefer a usable first and last station over a tangential
                    # sliver just behind a gap. Never trim a valid triangle.
                    edge = min(s["gaps"][0][0], s["length_m"] - s["gaps"][-1][1])
                    score -= 2 * max(0, .02 * s["length_m"] - edge)
                if best is None or score > best[0]:
                    def world(u):
                        return [origin[0] + x + (u + start) * dx,
                                origin[1] + y + (u + start) * dy]
                    s.update(zone_id=zone_id, angle=a, units="m", a=world(0), b=world(s["length_m"]),
                             target=world(s["target_d"]))
                    best = (score, s)
                break
        if best is not None:
            return best[1]
    raise ValueError("No unambiguous section across paint / 笔触处没有可用的唯一地形剖面")


def _mix(a, b, f):
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - f) + int(b[i:i + 2], 16) * f):02x}"
                         for i in (1, 3, 5))


def _step(v):
    unit = 10 ** math.floor(math.log10(v))
    return next(q * unit for q in (1., 2., 2.5, 5., 10.) if q * unit >= v)


def _num(z, digits=1):
    if abs(z) > 99999 or 0 < abs(z) < .0001:
        return f"{z:.3g}"
    return f"{z:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{z:.0f}"


def _blocks(rows):
    """Continuous pieces only. Never draw an outline across missing elevations."""
    groups = []
    for r in rows:
        last = groups[-1][-1] if groups else None
        if (not last or r["id"] != last["id"] or r["d0"] != last["d1"] or
                abs(r["z0"] - last["z1"]) > 1e-7):
            groups.append([])
        groups[-1].append(r)
    return groups


def _hatch(p, profile, floor, ink):
    """Short diagonal section strokes, clipped to each known trapezoid."""
    # Hatch lines have x + 0.62 y = k. Clip in (x,k) against the three
    # half-spaces y >= surface(x), y <= floor and x within this segment.
    slope, pitch = .62, 8.
    for (x0, y0), (x1, y1) in zip(profile, profile[1:]):
        if x1 <= x0:
            continue
        k0, k1 = x0 + slope * y0, x1 + slope * y1
        start = math.ceil(min(k0, k1) / pitch)
        stop = math.floor((x1 + slope * floor) / pitch)
        for i in range(start, stop + 1):
            k = i * pitch
            left, right = max(x0, k - slope * floor), x1
            if k < max(k0, k1) and k0 != k1:
                cross = x0 + (x1 - x0) * (k - k0) / (k1 - k0)
                if k1 > k0:
                    right = min(right, cross)
                else:
                    left = max(left, cross)
            if right - left > .05:
                p.line([(left, (k - left) / slope), (right, (k - right) / slope)], ink, .54, g=5)


def render(p, section, box=(54, 834, 902, 272), lang="zh"):
    """Draw on change_plate._Plate using vector groups 4–6 and editable type."""
    from change_plate import GREEN, INK, ORANGE, FADE, PAPER, _width
    cut_colour = "#284a7a"  # Matches the section line in story_plan.
    x, y, w, h = box
    if w < 640 or h < 205:
        raise ValueError("Section box too small / 剖面绘图区过小")
    zh = lang == "zh"
    key = section["zone_id"]
    length = section["length_m"]
    zlo, zhi = section["min_z"], section["max_z"]
    rows = section["segments"]
    rule = _mix(PAPER, GREEN, .22)
    grid = _mix(PAPER, GREEN, .16)
    mint = _mix(PAPER, GREEN, .1)
    r = p.words
    left, right, floor = x + 75, x + w - 37, y + h - 32
    high, low = y + 77, floor - 40
    sx = (right - left) / length
    relief = max(zhi - zlo, length * .0001, .000001)
    # Choose and apply the same displayed vertical exaggeration. A flat
    # profile has no unique exaggeration, so use true scale for it.
    max_ve = (low - high) / (sx * relief)
    factor = 10 ** (math.floor(math.log10(max_ve)) - 1)
    ve = math.floor(max_ve / factor) * factor if zhi != zlo else 1.
    sy = sx * ve
    middle = (low + high) / 2
    zero = zlo + (zhi - zlo) / 2

    def X(t):
        return left + t * sx

    def Y(z):
        return middle - (z - zero) * sy

    def orange(a):
        return _mix(PAPER, ORANGE, a / 255)

    # Z axis and colour key. The gradient shows opacity, not excavation depth.
    r(left - 20, y + 17, "Z (m)", 15, INK, True, "end")
    p.line([(left, y + 12), (left + 24, y + 12)], GREEN, 3, g=6)
    r(left + 32, y + 17, "原地形" if zh else "Terrain", 14, INK)
    tx = left + 106
    for j in range(5):
        p.r(tx + j * 7, y + 8, 7, 7, orange(51 * (j + 1)), g=6)
    r(tx + 43, y + 17, "笔触权重" if zh else "Paint weight", 14, INK)
    tx += 153
    if section["gaps"] and w >= 800:
        for u in (0, 16):
            p.r(tx + u, y + 8, 8, 8, mint, rule, .8, g=6)
        r(tx + 31, y + 17, "留白处无地形" if zh else "Gaps in terrain", 14, FADE)
    hr = x + w - 2
    scale = ("竖向" if zh else "Vertical") + " ×" + f"{ve:.3g}"
    r(hr, y + 17, scale, 15, INK, True, "end")
    sep = hr - _width(scale, 15, True) - 16
    p.line([(sep, y + 4), (sep, y + 19)], rule, 1.1, g=6)
    weighted = section["selected_weighted_m"]
    digits = max(1, 1 - math.floor(math.log10(weighted)))
    label = ("加权长度" if zh else "weighted") + f" {_num(weighted, digits)} m"
    slot = sep - 24 - (tx + 146 if section["gaps"] and w >= 800 else tx)
    left_label = sep - 16 - _width(label, 15, True)
    r(sep - 16, y + 17, label, 15, ORANGE, True, "end", slot)
    remaining = slot - _width(label, 15, True) - 7
    if remaining >= 30:
        r(left_label - 7, y + 17, key, 15, ORANGE, True, "end", remaining)

    # Scale ticks are in world units. The bottom of the hatch is just the
    # plot edge. It is deliberately not labelled as a zero elevation.
    step = _step(32 / sy)
    z_low = zero - (floor - 11 - middle) / sy
    z_high = zero + (middle - (y + 55)) / sy
    digits = max(0, 1 - math.floor(math.log10(step)))
    for i in range(math.ceil(z_low / step), math.floor(z_high / step) + 1):
        z = i * step
        v = Y(z)
        p.line([(left - 6, v), (right, v)], grid, .8, g=5)
        r(left - 20, v + 5, _num(z, digits), 14, FADE, False, "end", 54)

    for block in _blocks(rows):
        ident = block[0]["id"]
        profile = [(X(q["d0"]), Y(q["z0"])) for q in block]
        profile.append((X(block[-1]["d1"]), Y(block[-1]["z1"])))
        l, t = profile[0][0], profile[-1][0]
        p.poly(profile + [(t, floor), (l, floor)], mint, g=5)
        if len(rows) < 1500:
            _hatch(p, profile, floor - 25, _mix(PAPER, GREEN, .26))
        # Closed coloured strips avoid rounded caps projecting into holes.
        i = 0
        while i < len(block):
            a, j = block[i]["alpha"], i + 1
            while j < len(block) and block[j]["alpha"] == a:
                j += 1
            strip = profile[i:j + 1]
            if a:
                p.poly(strip + [(u, v + 14) for u, v in reversed(strip)],
                       _mix(PAPER, orange(a), .26), g=5)
            thickness = 3 if a else 1.35
            p.poly([(u, v - thickness) for u, v in strip] +
                   [(u, v + thickness) for u, v in reversed(strip)], orange(a) if a else GREEN, g=5)
            i = j
        if t - l > 33:
            r((l + t) / 2, floor - 8, ident, 15, ORANGE if ident == key else INK,
              True, "middle", t - l - 5)

    for q, text, u in ((rows[0]["z0"], "A", left), (rows[-1]["z1"], "A′", right)):
        v = Y(q)
        side = -1 if text == "A" else 1
        p.circle(u, v, 4.2, PAPER, cut_colour, 1.9, g=6)
        r(u + side * 3, v - 11, text, 18, cut_colour, True, "middle")

    # Label the selected brush on a separate band and attach it to its
    # measured elevation. A dogleg keeps it away from A and A′.
    u, v = X(section["target_d"]), Y(section["target_z"])
    alpha = next(q["alpha"] for q in rows if q["id"] == key and q["alpha"] and
                 q["d0"] <= section["target_d"] <= q["d1"])
    tag = f"{section['target_z']:.2f} m    ·    {_num(alpha * 100 / 255)}%"
    anchor = min(right - 118, max(left + 118, u))
    elbow = min(right - 15, max(left + 15, u))
    p.line([(u, v - 2), (elbow, v - 9), (elbow, y + 63), (anchor, y + 54)], ORANGE, 1.1, g=5)
    p.circle(u, v, 4.6, PAPER, ORANGE, 2.1, g=6)
    r(anchor, y + 47, tag, 16, ORANGE, True, "middle")

    p.line([(left, floor), (right, floor)], FADE, 1, g=6)
    r(left - 15, floor + 23, "距 A (m)" if zh else "A → (m)", 14, INK, True, "end")
    dx = _step(84 / sx)
    digits = max(0, 1 - math.floor(math.log10(dx)))
    for i in range(math.ceil(length / dx)):
        t = i * dx
        u = X(t)
        if right - u > 78:
            p.line([(u, floor), (u, floor + 5)], FADE, 1, g=6)
            r(u, floor + 23, _num(t, digits), 14, FADE, False, "middle", 76)
    p.line([(right, floor), (right, floor + 5)], INK, 1.2, g=6)
    r(right, floor + 23, _num(length, max(1, digits)), 14, INK, True, "middle", 72)
