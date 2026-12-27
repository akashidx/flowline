"""A3 paired-location plate for two registered, validated Flowline.paint/1 records.

XY geometry and model metrics remain separate. All intersection calculations
use the unrounded projected convex faces. No SWMM flows are estimated here.
"""
from collections import OrderedDict, defaultdict
from copy import copy
import math
from pathlib import Path

from change_plate import _Plate, _width, INK, FADE, WHITE, RULE, GREEN, ORANGE, DPI
from native_psd import save_editable_psd
from paint_mesh import signed, cross
from paint_plate import _WaitPage, _val, _clip, _line, _transform, _step, _mix
from plan_labels import (_Index, _bounds, _edges, _inner_boxes, _outer_boxes, _pad,
                         _contains, _cuts, _intrudes, _hit)
from sheet import Sheet, pdf_book

A = '#c55424'
B = '#146399'
COMMON = '#098174'
FRAME = '#5a4677'
DUSK = '#24453f'
MAIN = (54, 246, 920, 814)
LEFT = (958, 276, 1281, 536)
RIGHT = (1301, 276, 1624, 536)
NUM_ROWS = 6


def _require(ok):
    if not ok:
        raise ValueError('请使用同场地、同工程、同折算方式和强度的有效改造数据 / '
                         'Use valid paint records with matching site, model, conversion and strength')


def _num(q, sign=False):
    if abs(q) < 1.e-7:
        return '0'
    prefix = ('+' if sign else '') if q > 0 else '−'
    val = abs(q)
    if val < .005:
        return prefix + (f'{val:.3f}' if val >= .0005 else f'{val:.2g}')
    return prefix + (f'{val:,.2f}' if val < 1.e9 else f'{val:.4g}')


def _intersect(polygon, cutter):
    """Intersect CCW convex XY faces. Inputs in a single paint record partition its support."""
    for a, b in _edges(cutter):
        if len(polygon) < 3:
            return []
        out = []
        p = polygon[-1]
        s = cross(a, b, p)
        for q in polygon:
            t = cross(a, b, q)
            if s*t < 0:
                r = s/(s-t)
                out.append((p[0]+r*(q[0]-p[0]), p[1]+r*(q[1]-p[1])))
            if t >= 0:
                out.append(q)
            s, p = t, q
        polygon = out
    return polygon


def _faces(zone):
    if not zone:
        return []
    faces = []
    for part in zone['pieces']:
        points = [(p[0], p[1]) for p in part['xyz']]
        _require(1 <= part['alpha'] <= 255 and len(points) >= 3 and signed(points) > 0)
        faces.append((points, part['alpha']))
    return faces


def _overlap(left, right):
    if not left or not right:
        return [], 0., 0.
    if left == right:
        common = left
    else:
        index = _Index()
        x, y, r, b = _bounds([pt for ring, _ in right+left for pt in ring])
        factor = min(4000., max(480., 35*math.sqrt(len(right))))/max(r-x, b-y, 1.e-9)

        def box(ring):
            l, t, u, v = _bounds(ring)
            return ((l-x)*factor, (t-y)*factor, (u-x)*factor, (v-y)*factor)

        for ring, level in right:
            index.add(box(ring), (ring, level))
        common = []
        for poly, opacity in left:
            for _, (ring, level) in index.near(box(poly)):
                portion = _intersect(poly, ring)
                if len(portion) >= 3 and signed(portion) > 1.e-12:
                    common.append((portion, min(opacity, level)))
    areas = [signed(p) for p, _ in common]
    weighted = math.fsum(area * val/255 for area, (_, val) in zip(areas, common))
    return [q for q, _ in common], math.fsum(areas), weighted


def _analysis(before, after):
    _require(before.get('schema') == after.get('schema') == 'Flowline.paint/1'
             and before['units'] == after['units'] == 'm' and before['plan']
             and before['assumption'] in ('uniform', 'targeted')
             and 0 <= before['strength'] <= 1)
    for k in ('source','input_sha256','link_sha256','plan','assumption','strength'):
        _require(before.get(k) == after.get(k))
    left, right = ({z['id']:z for z in obj['zones']} for obj in (before, after))
    _require(len(left) == len(before['zones']) and len(right) == len(after['zones'])
             and (left or right) and left.keys() | right.keys() <= set(before['plan']))
    rows = []
    for key in before['plan']:
        a, b = left.get(key, {}), right.get(key, {})
        if not a and not b:
            continue
        if a and b:
            _require(all(a.get(k) == b.get(k) for k in ('before','zone_m2','lid_m2','nonlid_m2','model')))
        l, r = _faces(a), _faces(b)
        shared, common, alpha = _overlap(l, r)
        aa, ab = a.get('area_m2', 0.), b.get('area_m2', 0.)
        wa, wb = a.get('weighted_m2', 0.), b.get('weighted_m2', 0.)
        ra, rb = a.get('removed_m2', 0.), b.get('removed_m2', 0.)
        _require(common <= min(aa, ab)+1.e-5 and alpha <= min(wa, wb)+1.e-5)
        dw = max(0., wa+wb-2*alpha)
        rows.append(dict(id=key, left=l, right=r, shared=shared, common=common,
                         a=aa, b=ab, wa=wa, wb=wb, ra=ra, rb=rb, delta=rb-ra,
                         change=dw if dw > 1.e-7 else 0., weighted_overlap=alpha))
    rows.sort(key=lambda row: (-row['change'], -abs(row['delta']), -row['wa']-row['wb']))
    return rows


def _sum(rows):
    return {k:math.fsum(z[k] for z in rows) for k in
            ('a','b','common','wa','wb','weighted_overlap','ra','rb','delta','change')}


def _extent(rows):
    return _bounds([q for row in rows for ring, _ in row['left']+row['right'] for q in ring])


def _focus(rows):
    # A nearby receiving zone belongs in the same detail. Keep distant edits
    # legible on the main map rather than shrinking both detailed views to fit.
    ext = _extent(rows[:1])
    span = max(ext[2]-ext[0], ext[3]-ext[1])
    for other in rows[1:]:
        if not other['change'] or other['change'] < rows[0]['change']*.1:
            break
        box = _extent([other])
        merged = _bounds([(ext[0],ext[1]),(ext[2],ext[3]),(box[0],box[1]),(box[2],box[3])])
        if max(merged[2]-merged[0], merged[3]-merged[1]) < 2.45*span:
            ext = merged
    return ext


class _Move(_Plate):
    """Use compound paths for paint so that adjacent triangles leave no cracks."""
    def __init__(self, title):
        super().__init__(title)
        self.groups = OrderedDict(zip(('01 Paper','02 Survey grid','03 Terrain','04 Footprints',
                                       '05 Boundaries','06 Measures','07 Type'), self.groups.values()))
        self.r(0,0,0,0,None,g=4)
        self.ink = defaultdict(list)
        self.labels = {}
        self.maps = {}

    def svg(self, only=None):
        src = Sheet.svg(self, only)
        if only and only != '04 Footprints':
            return src
        start = src.index('>', src.index('<g id="layer04"')) + 1
        end = src.index('</g>', start)
        output = []
        for (view, tone), faces in self.ink.items():
            d = ''.join('M'+'L'.join(_val(x)+' '+_val(y) for x,y in ring)+'Z' for ring in faces)
            output.append(f'<path id="ink-{view}-{tone[1:]}" fill="{tone}" fill-rule="nonzero" stroke="none" d="{d}"/>')
        return src[:start] + ''.join(output) + src[end:]

    def pdf(self, c):
        from reportlab.lib.colors import HexColor
        page = copy(self)
        page.groups = OrderedDict(list(self.groups.items())[:3])
        Sheet.pdf(page, _WaitPage(c))
        c.saveState()
        c.scale(72/25.4/4, 72/25.4/4)
        for (_, tone), faces in self.ink.items():
            path = c.beginPath()
            for pts in faces:
                path.moveTo(pts[0][0], 1188-pts[0][1])
                for x,y in pts[1:]:
                    path.lineTo(x,1188-y)
                path.close()
            c.setFillColor(HexColor(tone))
            c.drawPath(path, stroke=0, fill=1, fillMode=1)
        c.restoreState()
        page.groups = OrderedDict(list(self.groups.items())[4:])
        Sheet.pdf(page,c)


def _terrain(p, terrain, view, box, xy):
    """A muted common TIN. Clip every triangle and interpolated contour to the viewport."""
    if not terrain:
        return None
    heights = [pt[2] for z in terrain.values() for pt in z['vertices']]
    if not heights or max(heights)-min(heights) < 1.e-8:
        return None
    lo, hi = min(heights), max(heights)
    pitch = _step((hi-lo)/18)/(2 if view != 'site' else 1)
    lines = []
    for item in terrain.values():
        vertices = item['vertices']
        for face in item['faces']:
            v = [vertices[i] for i in face]
            screen = [xy(*q[:2]) for q in v]
            clipped = _clip(screen, box)
            if len(clipped) < 3:
                continue
            h = [q[2] for q in v]
            f = (sum(h)/3-lo)/(hi-lo)
            p.poly(clipped, _mix('#bbd1c6','#e7edd5',f), g=3)
            for i in range(math.ceil(min(h)/pitch),math.ceil(max(h)/pitch)):
                z = pitch*i
                cuts = []
                for j in range(3):
                    if (h[j-1] <= z) != (h[j] <= z):
                        t = (z-h[j-1])/(h[j]-h[j-1])
                        cuts.append(tuple(a+t*(b-a) for a,b in zip(screen[j-1],screen[j])))
                if len(cuts) == 2:
                    line = _line(cuts, box)
                    if line and math.dist(*line) > .1:
                        lines.append((line, i % 5 == 0))
    for line, major in lines:
        p.line(line, '#8bae9d' if major else '#a9c1af', 1.16 if major else .7, 3)
    return pitch if lines else None


def _frame(p, xy, world, box):
    x,y = xy(world[0],world[3])
    r,b = xy(world[2],world[1])
    segments = []
    for edge in _edges([(x,y),(r,y),(r,b),(x,b)]):
        clipped = _line(edge, box)
        if not clipped:
            continue
        segments.append(clipped)
        (a,c),(u,v) = clipped
        n = max(1, round(math.dist(*clipped)/12))
        for j in range(n):
            seg = [(a+t*(u-a), c+t*(v-c)) for t in (j/n,(j+.62)/n)]
            p.line(seg, WHITE, 4.3, 5)
            p.line(seg, FRAME, 2.15, 5)
    return segments


def _labels(p, view, polygons, ink, box, guides, rows):
    selected = {z['id']:j for j,z in enumerate(rows)}
    occupied, busy = _Index(), _Index()
    labels = p.labels[view] = {}
    for key, ring in polygons.items():
        occupied.add(_bounds(ring), (key, ring))
    for guide in guides:
        busy.add(_pad(_bounds(guide), 4))

    def clear(guard, key, allow_paint=False):
        if not _contains(_pad(box,-4),guard) or next(busy.near(guard), None):
            return False
        if not allow_paint and any(_intrudes(mask,guard) for _,(mask,_) in ink.near(guard)):
            return False
        return not any(owner != key and _intrudes(ring, guard)
                       for _,(owner,ring) in occupied.near(guard))

    def assign(k, label, rect, size, leader=None, on_paint=False):
        l,t,r,b = rect
        if leader:
            p.line(leader,WHITE,4.5,5)
            p.line(leader,INK,1.35,5)
            p.circle(*leader[0],3,INK,WHITE,.9,5)
            busy.add(_pad(_bounds(leader),3))
        active = k in selected
        if (active or leader) and not on_paint:
            p.r(l,t,r-l,b-t,INK if active else WHITE,g=5)
        p.words((l+r)/2,(t+b)/2+size*.35,label,size,WHITE if active else INK, True, 'middle')
        busy.add(_pad(rect,2.5))
        labels[k] = rect

    pending = []
    for key, ring in sorted(polygons.items(), key=lambda q:selected.get(q[0],len(rows))):
        if len(labels) >= (100 if view == 'site' else 8):
            break
        if view != 'site' and key not in selected:
            continue
        bounds = _bounds(ring)
        label = key
        if _width(key,13) > 130:
            if key not in selected or (len(rows)>NUM_ROWS and selected[key]>=NUM_ROWS-1):
                continue
            label = f"#{selected[key]+1:02}"
        found = False
        for size in ((17,14,13) if view == 'site' else (14,13)):
            for rect in _inner_boxes(ring,bounds,max(34,_width(label,size)+14),size+8):
                guard = _pad(rect,1.5)
                if not clear(guard,key) or any(_cuts(edge,guard) for edge in _edges(ring)):
                    continue
                assign(key,label,rect,size)
                found = True
                break
            if found:
                break
        if not found and key in selected and view == 'site' and len(pending) < 12:
            pending.append((key,label,ring,bounds))
    for key,label,ring,bounds in pending:
        # White letters can sit wholly within one uninterrupted colour field.
        # Test the complete guarded box, so never hide a cut or shifted edge.
        found = False
        for rect in _inner_boxes(ring,bounds,max(32,_width(label,16)+10),22):
            guard = _pad(rect,1.)
            if not clear(guard,key,True) or any(_cuts(edge,guard) for edge in _edges(ring)):
                continue
            areas = defaultdict(float)
            for _,(part,kind) in ink.near(guard):
                clip = _clip(part,guard)
                if len(clip) >= 3:
                    areas[kind] += abs(signed(clip))
            area = (guard[2]-guard[0])*(guard[3]-guard[1])
            if max(areas['shared'], areas['left']-areas['shared'], areas['right']-areas['shared']) >= area-1.e-6:
                assign(key,label,rect,16,on_paint=True)
                found = True
                break
        if found:
            continue
        for rect,dot,pin in _outer_boxes(ring,bounds,max(34,_width(label,13)+14),22):
            if clear(_pad(rect,1.5),None) and clear(_pad(_bounds([dot,pin]),3),key):
                assign(key,label,rect,13,[dot,pin])
                break


def _map(p, doc, rows, view, box, tr, detail=None):
    xy, scale, world = tr
    l,t,r,b = box
    p.r(l,t,r-l,b-t,'#eef1e9',g=2)
    pitch = _step((128 if view=='site' else 90)/scale)
    for axis in (0,1):
        for tick in range(math.ceil(world[axis]/pitch),math.floor(world[axis+2]/pitch)+1):
            if axis:
                level = xy(0,tick*pitch)[1]
                segment = [(l,level),(r,level)]
            else:
                level = xy(tick*pitch,0)[0]
                segment = [(level,t),(level,b)]
            p.line(segment, '#dbe4da', .9, 2)
    polygons = {}
    painted = {z['id'] for z in rows}
    for key, ring in doc['plan'].items():
        pts = [xy(*q[:2]) for q in ring]
        clipped = _clip(pts,box)
        if len(clipped) < 3:
            continue
        polygons[key] = clipped
        p.poly(clipped, '#d2e1d2', g=3)
        for edge in _edges(pts):
            segment = _line(edge, box)
            if segment:
                p.line(segment, WHITE, 3.8, 5)
                p.line(segment, DUSK if key in painted else '#708f80',
                       1.65 if key in painted else 1., 5)
    ci = _terrain(p, doc.get('terrain'), view, box, xy)
    ink = _Index()
    # Stacking order is global per map. The final pass marks actual intersection
    # polygons, never a centroid proxy or estimates derived from area differences.
    for kind in (('left','right','shared') if view=='site' else (view,)):
        for row in rows:
            faces = row[kind]
            for item in faces:
                ring, strength = (item,255) if kind=='shared' else item
                pts = _clip([xy(*q) for q in ring],box)
                if len(pts) < 3:
                    continue
                if view == 'site':
                    tone = {'left':A, 'right':B, 'shared':COMMON}[kind]
                else:
                    start, end = ('#facd91',A) if kind=='left' else ('#92c8e8',B)
                    tone = _mix(start,end,strength/255.)
                p.ink[(view,tone)].append(pts)
                ink.add(_bounds(pts),(pts,kind))
    if view != 'site':
        # Both panels reserve the union of A and B, so their zone IDs stay
        # registered as paint moves between the two views.
        other = 'right' if view=='left' else 'left'
        for row in rows:
            for ring,_ in row[other]:
                pts = _clip([xy(*q) for q in ring],box)
                if len(pts) >= 3:
                    ink.add(_bounds(pts),(pts,other))
    frame = _frame(p,xy,detail,_pad(box,-2)) if detail else []
    _labels(p,view,polygons,ink,box,frame,rows)
    p.r(l,t,r-l,b-t,None,RULE,1.25,5)
    p.maps[view] = dict(rect=box, world=world, scale=scale, ci=ci)


def _scale(p,x,y,scale,width=100):
    length = _step(width/scale)
    size = length*scale
    p.r(x,y-8,size,7,INK,g=6)
    p.r(x,y-8,size*.5,7,GREEN,g=6)
    p.words(x+size+9,y+1,f'{length:g} m',14,INK,True,limit=100)


def _header(p, before, after, rows, sums, t):
    w = p.words
    p.r(0,0,14,1188,INK,g=6)
    p.r(0,0,14,196,ORANGE,g=6)
    w(54,44,'F L O W L I N E',14,INK,True)
    p.line([(187,31),(187,46)],RULE,1.4,6)
    w(206,44,'SITE DESIGN   /   3D REVISION',14,INK,True)
    w(1624,44,str(before['source'])+'    /    A3    ·    XY    /    m',15,INK,True,'end',630)
    p.line([(54,63),(1624,63)],INK,1.4,6)
    w(51,130,p.title,51,INK,True,limit=792)
    changed = sum(z['change'] > 1.e-7 for z in rows)
    if changed and not any(abs(z['delta'])>.000001 for z in rows):
        prefix = rows[0]['id']+'    /    ' if changed==1 and len(rows[0]['id'])<13 else ''
        note = prefix+t('笔触的位置或深浅有变，各区模型等效减铺量不变。',
                        'Paint location or opacity changed. Modelled removal is unchanged in every zone.')
    elif changed:
        major = sorted((z for z in rows if abs(z['delta'])>1.e-6), key=lambda z:-abs(z['delta']))[:2]
        note = t('等效减铺变化最大','Largest changes in modelled removal') + '    /    '
        note += '    ·    '.join(z['id']+'    '+_num(z['delta'],True)+' m²' for z in major)
        if _width(note,17,False)>775:
            note = t(f'{changed} 个分区的笔触有变。对照原稿 A 与改稿 B 的落位和模型折算量。',
                     f'Paint changed in {changed} zone' + ('s.' if changed!=1 else '.') + ' Compare the original A and revision B.')
    else:
        note = t('两版的有效笔触及不透明度分布一致。','Both versions have the same in-zone paint and opacity.')
    w(55,171,note,17,FADE,False,limit=790)
    for x,label,value,colour in [
            (881,t('加权差异面积','Weighted difference'),sums['change'],FRAME),
            (1263,t('等效减铺净变化','Net removal change'),sums['delta'],GREEN if sums['delta']>=0 else A)]:
        w(x,104,label+'    /    m²',17,INK,True,limit=345)
        w(x-3,164,_num(value, x>1000),46,colour,True,limit=353)
    p.line([(54,196),(1624,196)],INK,1.5,6)


def _plans(p, before, rows, t):
    w = p.words
    site = _bounds([pt[:2] for ring in before['plan'].values() for pt in ring])
    first = _transform(site,MAIN,22)
    focus = _focus(rows)
    left = _transform(focus,LEFT,32)
    right = _transform(focus,RIGHT,32)
    _map(p,before,rows,'site',MAIN,first,left[2])
    _map(p,before,rows,'left',LEFT,left)
    _map(p,before,rows,'right',RIGHT,right)
    w(54,228,'01',16,ORANGE,True)
    w(92,228,t('落位叠图','Footprint overlap'),21,INK,True,limit=316)
    count = len(p.labels['site'])
    total = len(before['plan'])
    if count < total:
        w(627,228,t('已标区名 ','Labels shown ')+f'{count} / {total}',14,FADE,False,'end',195)
    p.r(662,214,22,14,None,FRAME,1.7,g=6)
    w(696,228,t('局部范围','Detail extent'),15,FRAME,True,limit=149)
    w(920,228,'+Y ↑',15,INK,True,'end')
    w(958,228,'02',16,ORANGE,True)
    w(995,228,t('局部对照','Matched details'),21,INK,True,limit=335)
    ci = p.maps['left']['ci'] or p.maps['right']['ci']
    if ci:
        w(1623,228,t('等高距 ','Contours ')+f'{ci:g} m',14,FADE,True,'end',200)
    for x, tag, label, colour, start in [(958,'A',t('原稿','Original'),A,'#facd91'),
                                           (1301,'B',t('改稿','Revision'),B,'#92c8e8')]:
        w(x,263,tag+'    /    '+label,16,colour,True,limit=169)
        for i in range(13):
            p.r(x+186+10.5*i,252,10.8,11,_mix(start,colour,i/12),g=6)
    _scale(p,958,565,left[1],76)
    w(1624,566,t('同一范围与比例，颜色越深，不透明度越高。','Same extent and scale. Darker paint is more opaque.'),
      15,FADE,False,'end',482)
    _scale(p,54,848,first[1],96)
    for x,tone,label in [(264,A,t('仅原稿','A only')),(408,B,t('仅改稿','B only')),(545,COMMON,t('两版重叠','Shared'))]:
        p.r(x,834,23,15,tone,g=6)
        w(x+34,848,label,15,INK,True,limit=110)
    ci = p.maps['site']['ci']
    if ci:
        w(920,848,t('等高距 ','Contours ')+f'{ci:g} m',14,FADE,True,'end',181)


def _footprints(p, sums, t):
    w = p.words
    p.line([(54,872),(920,872)],RULE,1.4,6)
    w(54,905,'03',16,ORANGE,True)
    w(92,905,t('笔触水平投影','Paint footprint'),21,INK,True,limit=330)
    w(920,905,t('统计范围为汇水区内的非透明部分    /    m²',
                'All non-transparent paint inside zones    /    m²'),15,FADE,False,'end',491)
    columns = [(54, t('原稿独有','A only'), max(0.,sums['a']-sums['common']),A),
               (345,t('两版共有','Shared'),sums['common'],COMMON),
               (642,t('改稿独有','B only'),max(0.,sums['b']-sums['common']),B)]
    total = math.fsum(x[2] for x in columns)
    base = 54.
    for x,label,num,colour in columns:
        width = num/total*866 if total else 0.
        if width > 0:
            p.r(base,926,width,19,colour,g=6)
        base += width
        p.r(x,969,13,13,colour,g=6)
        w(x+25,982,label,15,INK,True,limit=114)
        w(x+266,984,_num(num),21,colour,True,'end',155)
    p.line([(54,1006),(920,1006)],RULE,1.1,6)
    w(54,1040,t('按不透明度加权后','Opacity-weighted area'),16,INK,True,limit=226)
    w(318,1041,'A    '+_num(sums['wa']),18,A,True,limit=192)
    w(538,1041,'B    '+_num(sums['wb']),18,B,True,limit=195)
    w(920,1041,'B − A    '+_num(sums['wb']-sums['wa'],True),16,INK,True,'end',180)


def _ledger(p, rows, sums, t):
    w = p.words
    p.line([(958,591),(1624,591)],RULE,1.4,6)
    w(958,627,'04',16,ORANGE,True)
    w(995,627,t('分区等效减铺','Modelled removal by zone'),21,INK,True,limit=445)
    w(1624,627,'m²',16,FADE,True,'end')
    listed = rows if len(rows)<=NUM_ROWS else rows[:NUM_ROWS-1]
    visible = [(z['id'],z,False) for z in listed]
    if len(rows) > len(listed):
        rest = rows[len(listed):]
        visible.append((t(f'其余 {len(rest)} 区',f'Other {len(rest)}'), _sum(rest),True))
    p.r(958,648,666,38,'#e2ebe2',g=6)
    for x,title,l in [(970,t('分区','Zone'),102),(1191,t('加权差异','Wtd. diff.'),105),
                      (1309,t('原稿 A','Original A'),106),(1422,t('改稿 B','Revision B'),105),
                      (1613,'B − A',98)]:
        w(x,673,title,14,INK,True,'start' if x==970 else 'end',l)
    unit = 267/len(visible) if len(visible)>4 else 64
    vmax = max(abs(v['delta']) for _,v,_ in visible)
    for j,(label,z,merged) in enumerate(visible):
        top = 686+j*unit
        base = top+unit/2.+6
        if j%2:
            p.r(958,top,666,unit,'#f0f2ea',g=6)
        if not merged and _width(label,13)>130:
            w(970,base-10,f'#{j+1:02}',13,INK,True,limit=97)
            w(970,base+8,label,13,FADE,False,limit=105)
        else:
            w(970,base,label,16,INK,True,limit=106)
        w(1191,base,_num(z['change']),15,FRAME,True,'end',109)
        w(1309,base,_num(z['ra']),15,INK,False,'end',110)
        w(1422,base,_num(z['rb']),15,INK,False,'end',105)
        colour = A if z['delta'] < -1.e-7 else GREEN if z['delta'] > 1.e-7 else FADE
        if vmax > 1.e-7:
            bar = 34*z['delta']/vmax
            mid = base-6
            p.line([(1467,mid-10),(1467,mid+10)],'#9cb2a5',1.,6)
            if bar:
                p.r(min(1467,1467+bar),mid-4,abs(bar),8,colour,g=6)
        w(1613,base,_num(z['delta'],True),15,colour,True,'end',107)
        p.line([(958,top+unit),(1624,top+unit)],RULE,1.,6)
    y = 686+unit*len(visible)
    p.r(958,y,666,47,INK,g=6)
    w(970,y+30,t('合计','Total'),16,WHITE,True,limit=86)
    for x,k,limit in [(1191,'change',112),(1309,'ra',110),(1422,'rb',105),(1613,'delta',157)]:
        w(x,y+30,_num(sums[k],k=='delta'),16,WHITE,True,'end',limit)
    if len(visible)<4:
        w(958,y+88,t('同一区内挪动笔触，可能只改变落位，减铺量保持不变。',
                      'A shift inside a zone can preserve its modelled removal.'),15,FADE,False,limit=657)
    w(958,1040,t('按加权差异排序。正值表示改稿的模型等效减铺更多。',
                 'Sorted by weighted difference. Positive B − A means more removal.'),15,FADE,False,limit=666)


def _sheet(before, after, lang='zh'):
    t = lambda zh,en: zh if lang=='zh' else en
    rows = _analysis(before,after)
    sums = _sum(rows)
    p = _Move(t('三维改图的落位与减铺','Paint location and removal'))
    p.rows, p.totals = rows, sums
    _header(p,before,after,rows,sums,t)
    _plans(p,before,rows,t)
    _footprints(p,sums,t)
    _ledger(p,rows,sums,t)
    p.line([(54,1068),(1624,1068)],INK,1.4,6)
    w = p.words
    w(54,1100,t('加权差异面积按两版不透明度之差的绝对值逐处积分。位置或深浅发生变化，即使总量相同也会计入。',
                'Weighted difference integrates the absolute opacity change at each location. It captures shifts even when total area is unchanged.'),
      15,INK,True,limit=1193)
    policy = (t('均匀分布','Uniform') if before['assumption']=='uniform' else t('指定硬化面','Targeted'))
    w(1624,1100,policy+'    /    '+t('强度 ','Strength ')+f"{before['strength']:.2%}",15,INK,True,'end',333)
    w(54,1134,t('等效减铺按分区参数折算，扣除现有低影响开发设施占地。仅比较区内设计量，未推算流量。',
                'Modelled removal excludes existing LID area. Only in-zone design quantities are compared. No flows are estimated.'),
      15,FADE,False,limit=1188)
    tags = [str(d.get('digest',''))[:8] for d in (before,after)]
    if all(tags):
        w(1624,1134,f'A   {tags[0]}     /     B   {tags[1]}',14,FADE,True,'end',324)
    return p


def write(dest, before, after, lang='zh'):
    """Write four A3 files to a new, existing export directory. Return relative names."""
    lang = 'en' if str(lang).lower().startswith('en') else 'zh'
    stem = 'Flowline-Move-' + lang.upper()
    files = {ext:Path(dest)/(stem+'.'+ext) for ext in ('svg','pdf','png','psd')}
    if any(path.exists() or path.is_symlink() for path in files.values()):
        raise FileExistsError('请使用新目录 / Choose a fresh destination')
    page = _sheet(before,after,lang)
    svg = page.svg().replace('width="1680" height="1188"', 'width="420mm" height="297mm"',1)
    with files['svg'].open('x',encoding='utf8') as stream:
        stream.write(svg)
    pdf_book(files['pdf'],[page])
    with files['png'].open('xb') as stream:
        page.pixels(DPI).convert('RGB').save(stream,format='PNG',dpi=(DPI,DPI),compress_level=5)
    with files['psd'].open('xb') as stream:
        save_editable_psd(stream,page,DPI)
    return [q.name for q in files.values()]

