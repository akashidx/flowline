"""Vector landscape plan for the A1 story, in registered metric XY coordinates.

The drawing uses only the public primitives of change_plate._Plate. Layers
4–6 contain the site, paint and annotations respectively. Words stay in 07.
"""
from collections import defaultdict
from functools import lru_cache
import math

from change_plate import _width
from paint_plate import _clip
from plan_labels import (_Index, _edges, _bounds, _pad, _contains, _cuts, _intrudes, _rows,
                         _inner_boxes, _outer_boxes)

INK, MUTED, WHITE = '#123c37', '#506c63', '#fffef8'
PAPER, GROUND, GRID = '#faf9f3', '#edf0e8', '#d5ded5'
GREEN, DARK, CUT = '#087e73', '#12594f', '#284a7a'
RULE, ORANGE = '#c6d3c8', '#d95b2c'
RAMP = ('#67aaa3','#85bba5','#afcca8','#cdd9ab','#e0dfb0','#ece3b9','#f5eacb')


@lru_cache(maxsize=256)
def _channels(c):
    return tuple(int(c[i:i+2],16) for i in (1,3,5))


def _mix(a,b,r):
    r = min(1.,max(0.,r))
    return '#'+''.join(f'{round(x+(y-x)*r):02x}' for x,y in zip(_channels(a),_channels(b)))


def _tint(t,shade=0.):
    q = max(0.,min(1.,t))*(len(RAMP)-1)
    j = min(len(RAMP)-2,int(q))
    return _mix(_mix(RAMP[j],RAMP[j+1],q-j), DARK if shade<0 else WHITE,abs(shade))


def _nice(v):
    d = 10**math.floor(math.log10(v))
    return max(i*d for i in (1,2,5,10) if i*d <= v+1.e-9*d)


def _lerp(a,b,t):
    return tuple(x+t*(y-x) for x,y in zip(a,b))


def _at(a,u,t):
    return a[0]+u[0]*t,a[1]+u[1]*t


def _unit(a,b):
    length = math.dist(a,b)
    return ((b[0]-a[0])/length,(b[1]-a[1])/length) if length else (1.,0.)


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _clip_height(tri, z):
    """A real TIN face clipped above level z and its interpolated contour."""
    poly, line = [], []
    a = tri[-1]
    for b in tri:
        if (a[2] < z) != (b[2] < z):
            point = _lerp(a[:2],b[:2],(z-a[2])/(b[2]-a[2]))
            poly.append(point)
            line.append(point)
        if b[2] >= z:
            poly.append(b[:2])
        a = b
    return poly, line


def _triangle_contains(tri,rect):
    a,b,c = tri
    sign = 1 if _cross(a,b,c)>0 else -1
    x,y,r,d = rect
    return all(sign*_cross(u,v,pt)>=0 for u,v in _edges(tri)
               for pt in ((x,y),(x,d),(r,d),(r,y)))


def _compound(p, faces, colour):
    # Link closed subpaths to a common start with exactly retraced segments.
    # Both even-odd PDF fills and nonzero SVG fills retain all genuine holes.
    # No strokes or dilation, including at the tiny alpha strips near an edge.
    for start in range(0,len(faces),700):
        fragments = faces[start:start+700]
        origin = fragments[0][0]
        path = [origin]
        for face in fragments:
            path.extend(face)
            path.extend((face[0],origin))
        p.poly(path,colour,g=5)


def _hatch_segments(polygons,step):
    """Merge clipped intervals per diagonal so the hatch has no triangle seams."""
    segments = defaultdict(list)
    for ring in polygons:
        values = [x+y for x,y in ring]
        for band in range(math.ceil(min(values)/step),math.ceil(max(values)/step)):
            level = band*step
            hits = []
            for a,b in _edges(ring):
                x,y = sum(a),sum(b)
                if (x<=level)!=(y<=level):
                    hits.append(a[0]+(b[0]-a[0])*(level-x)/(y-x))
            if len(hits)>=2:
                segments[band].append((min(hits),max(hits)))
    for band, spans in segments.items():
        level = band*step
        merged = []
        for x,y in sorted(spans):
            if merged and x<=merged[-1][1]+1.e-6:
                merged[-1][1] = max(merged[-1][1],y)
            else:
                merged.append([x,y])
        for x,y in merged:
            if y-x>.6:
                yield [(x,level-x),(y,level-y)]


def _dash(p, a, b, col, width, on, gap, g=6):
    length = math.dist(a,b)
    if length<1.e-6:
        return
    u = _unit(a,b)
    n = max(1,round((length+gap)/(on+gap)))
    unit = length/(n*on+(n-1)*gap)
    for j in range(n):
        d = j*(on+gap)*unit
        p.line([_at(a,u,d),_at(a,u,d+unit*on)],col,width,g)


def _arrow(p, center, vector, length, c, g=6):
    a,b = _at(center,vector,-length*.5), _at(center,vector,length*.5)
    n = -vector[1],vector[0]
    q = _at(b,vector,-6.2)
    p.line([a,_at(b,vector,-3)],c,1.3,g)
    p.poly([b,_at(q,n,3.1),_at(q,vector,1.7),_at(q,n,-3.1)],c,g=g)


class _Plan:
    def __init__(self,p,doc,key,section,box,lang):
        self.p, self.doc, self.key = p,doc,key
        self.w = p.words
        self.t = lambda zh,en:en if str(lang).lower().startswith('en') else zh
        self.box = box
        x,y,w,h = box
        if w<690 or h<400:
            raise ValueError('Plan panel needs at least 690 × 400 units')
        self.chart = (x,y,x+w-155,y+h-47)
        l,t,r,b = self.chart
        self.legend = (r+13,t,x+w,b)
        self.active = {q['id'] for q in doc['zones']}
        if key not in doc['plan'] or doc.get('units')!='m':
            raise ValueError('This plan requires the selected metric catchment')
        a,c,d,e = _bounds([v[:2]for ring in doc['plan'].values()for v in ring])
        self.k = k = min((r-l-68)/max(d-a,1.e-9),(b-t-68)/max(e-c,1.e-9))
        mx,my,sx,sy = (a+d)/2,(c+e)/2,(l+r)/2,(b+t)/2
        self.xy = lambda coord:(sx+(coord[0]-mx)*k,sy-(coord[1]-my)*k)
        self.rings = {name:[self.xy(q) for q in ring] for name,ring in doc['plan'].items()}
        self.names = {}
        reserved = set(self.rings)
        for j,name in enumerate(self.rings,1):
            alias = name
            if _width(name,13)>86 or (name==self.key and _width('Focus '+name,13)>92):
                alias = f'#{j:02d}'
                while alias in reserved:
                    alias = '#'+alias
            self.names[name] = alias
        self.a, self.b = self.xy(section['a']),self.xy(section['b'])
        if math.dist(self.a,self.b)<1.e-6:
            raise ValueError('The two section endpoints must differ')
        self.u = _unit(self.a,self.b)
        self.ends = [_at(self.a,self.u,-18),_at(self.b,self.u,18)]
        self.obstacles, self.land, self.paint = _Index(),_Index(),_Index()
        self.labels, self.contours, self.slopes = {},[],[]
        self.heights, self.arrows, self.spots = [],[],[]
        self.caption_boxes = []
        self.terrain = doc.get('terrain') or {}
        elevations = [pt[2] for z in self.terrain.values() for pt in z['vertices']]
        self.low = min(elevations) if elevations else None
        self.high = max(elevations) if elevations else None
        self.span = (self.high-self.low) if elevations else 0.
        self.ci = _nice(self.span/32) if self.span>1.e-8 else None
        for name,ring in self.rings.items():
            self.land.add(_bounds(ring),(name,ring))
        for a,b in self.ends:
            self.obstacles.add((a-15,b-15,a+15,b+15))


    def _clear(self, rect, owner=None, keep_paint=True):
        if not _contains(_pad(self.chart,-2),rect):
            return False
        if _cuts(self.ends,_pad(rect,4.5)) or next(self.obstacles.near(rect),None):
            return False
        if keep_paint and any(_intrudes(ring,rect) for _,ring in self.paint.near(rect)):
            return False
        return not any(k!=owner and _intrudes(poly,rect)
                       for _,(k,poly) in self.land.near(rect))

    def _reserve(self,box,margin=2):
        self.caption_boxes.append(box)
        self.obstacles.add(_pad(box,margin))

    def grid(self):
        l,t,r,b = self.chart
        self.p.r(l,t,r-l,b-t,GROUND,g=4)
        pitch = _nice(124/self.k)
        x0,y0 = self.xy((0,0))
        step = self.k*pitch
        xs = [x0+i*step for i in range(math.ceil((l-x0)/step),math.floor((r-x0)/step)+1)]
        ys = [y0+i*step for i in range(math.ceil((t-y0)/step),math.floor((b-y0)/step)+1)]
        for x in xs:
            self.p.line([(x,t),(x,b)],GRID,.66,4)
        for y in ys:
            self.p.line([(l,y),(r,y)],GRID,.66,4)
            for x in xs:
                if not (l+4<x<r-4 and t+4<y<b-4):
                    continue
                self.p.line([(x-3.6,y),(x+3.6,y)],'#b8c9bd',.95,4)
                self.p.line([(x,y-3.6),(x,y+3.6)],'#b8c9bd',.95,4)
        self.pitch = pitch
        for key, ring in self.rings.items():
            self.p.poly(ring,'#cad8bd',WHITE,4.,4)

    def relief(self):
        if self.low is None:
            return
        p = self.p
        contours = []
        for name,z in self.terrain.items():
            points = z['vertices']
            for face in z['faces']:
                raw = [points[i] for i in face]
                a,b,c = raw
                det = _cross(a,b,c)
                if abs(det)<1.e-11:
                    continue
                gx = ((b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]))/det
                gy = ((b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2]))/det
                grade = math.hypot(gx,gy)
                # Northwest light accentuates existing gradients only.
                light = (1+14*(gx-gy))/math.sqrt(1+24**2*grade**2)
                shade = max(-.22,min(.16,(light-.92)*.34))
                tri = [(*self.xy(pt),pt[2]) for pt in raw]
                poly = [q[:2] for q in tri]
                h0,h1 = min(q[2] for q in tri),max(q[2] for q in tri)
                if not self.ci:
                    p.poly(poly,_tint(.5),g=4)
                    continue
                def colour(height):
                    return _tint((height-self.low)/self.span,shade)
                start_colour = colour(h0)
                p.poly(poly,start_colour,start_colour,.38,4)
                ci = self.ci
                if h1-h0<=1.e-9:
                    continue
                direction = -gx/grade, gy/grade
                self.slopes.append((name,poly,direction,grade))
                for step in range(math.floor(h0/ci)+1,math.ceil(h1/ci)):
                    level = step*ci
                    cap,line = _clip_height(tri,level)
                    if len(cap)>=3:
                        p.poly(cap,colour(level+ci*.38),g=4)
                    if len(line)!=2 or math.dist(*line)<.1:
                        continue
                    major = step%5==0
                    contours.append((line,major,colour(level),direction,poly))
                    if major and math.dist(*line)>48:
                        self.contours.append((name,line,level,colour(level)))
        for line,major,fill,down,tri in contours:
            c = _mix(fill,'#325e56',.48 if major else .24)
            p.line(line,c,1.0 if major else .54,4)
            # Intermittent downslope ticks follow the local gradient, not a flow path.
            if major and math.dist(*line)>38:
                n = int(math.dist(*line)/17)
                for j in range(n):
                    q = _lerp(*line,(j+.5)/n)
                    tip = _at(q,down,2.35)
                    if _triangle_contains(tri,(*tip,*tip)):
                        p.line([q,tip],c,.72,4)

    def footprint(self):
        p = self.p
        for zone in self.doc['zones']:
            inks = defaultdict(list)
            masks = []
            for f in zone['pieces']:
                face = [self.xy(pt) for pt in f['xyz']]
                masks.append(face)
                inks[f['alpha']].append(face)
                self.paint.add(_bounds(face),face)
            for level,faces in inks.items():
                _compound(p,faces,_mix('#ffd99a',ORANGE,level/255.))
            for line in _hatch_segments(masks,9.6):
                p.line(line,'#ffebc4',.87,5)
        for name,ring in self.rings.items():
            if name==self.key:
                continue
            p.line([*ring,ring[0]],DARK if name in self.active else '#678b78',
                   1.6 if name in self.active else .93,5)
        ring = self.rings[self.key]
        p.line([*ring,ring[0]],WHITE,5.6,5)
        p.line([*ring,ring[0]],INK,3.,5)

    def label(self):
        p = self.p
        pending = []
        def assign(key,box,size,leader=None):
            x,y,r,b = box
            selected = key==self.key
            strong = key in self.active or selected
            if leader:
                p.line(leader,WHITE,3.6,6)
                p.line(leader,INK,1.3,6)
                p.circle(*leader[0],3.1,INK,WHITE,.85,6)
                self.obstacles.add(_pad(_bounds(leader),3))
            if strong or leader:
                p.r(x,y,r-x,b-y,INK if strong else WHITE,
                    WHITE if selected else None,1.2,g=6)
                if selected:
                    p.r(x+1,y+1,3.5,b-y-2,'#ffac55',g=6)
            else:
                # A small ground-colour halo clears contour lines behind type.
                p.r(x+2,y+2,r-x-4,b-y-4,'#eef2df',g=6)
            self.w((x+r)/2+(1.5 if selected else 0.),(y+b)/2+.34*size,self.names[key],size,
                   WHITE if strong else INK,True,'middle')
            self.labels[key] = box
            self._reserve(box)
        for name,ring in sorted(self.rings.items(), key=lambda q:(q[0]!=self.key,q[0]not in self.active)):
            if len(self.labels)>=95:
                break
            lim = _bounds(ring)
            found = False
            for size in ((18,15,13) if name==self.key else (16,14,13)):
                width = max(34,_width(self.names[name],size)+(20 if name==self.key else 13))
                for rect in _inner_boxes(ring,lim,width,size+9):
                    safe = _pad(rect,1.5)
                    if not self._clear(safe,name) or any(_cuts(e,safe) for e in _edges(ring)):
                        continue
                    assign(name,rect,size)
                    found = True
                    break
                if found:
                    break
            if not found and (name==self.key or name in self.active) and len(pending)<10:
                # Narrow spaces beside nearly vertical transects can be missed
                # by the quick placement pass. Search those rows more tightly.
                l,t,r,b = lim
                tw = _width(self.names[name],13)+(11 if name==self.key else 9)
                for y in range(math.ceil(t+11),math.floor(b-11),2):
                    for a,d in _rows(ring,y):
                        for x in range(math.ceil(a+2),math.floor(d-tw-2),2):
                            rect = x,y-9.5,x+tw,y+9.5
                            safe = _pad(rect,1.)
                            if not self._clear(safe,name) or any(_cuts(e,safe) for e in _edges(ring)):
                                continue
                            assign(name,rect,13)
                            found = True
                            break
                        if found:
                            break
                    if found:
                        break
            if not found:
                pending.append((name,ring,lim))
        for name,ring,lim in pending[:18]:
            locations = _outer_boxes(ring,lim,max(36,_width(self.names[name],13)+16),22)
            for box,dot,pin in sorted(locations,key=lambda f:math.dist(f[1],f[2])):
                if self._clear(_pad(box,1.2)) and self._clear(_pad(_bounds((dot,pin)),3),name):
                    assign(name,box,13,[dot,pin])
                    break
            if name in self.labels or name not in self.active:
                continue
            # A crowded section may leave only painted land available. Keep
            # the entire tag inside one footprint so it never hides an edge.
            for box in _inner_boxes(ring,lim,max(35,_width(self.names[name],13)+16),22):
                guard = _pad(box,1.4)
                if not self._clear(guard,name,False) or any(_cuts(e,guard)for e in _edges(ring)):
                    continue
                target = (guard[2]-guard[0])*(guard[3]-guard[1])
                area = 0.
                for _,face in self.paint.near(guard):
                    clipped = _clip(face,guard)
                    if len(clipped)>=3:
                        area += .5*abs(math.fsum(_cross(clipped[0],a,b)
                           for a,b in zip(clipped[1:],clipped[2:])))
                if area >= target-1.e-6:
                    assign(name,box,13)
                    break

    def spot_levels(self):
        """Mark actual high/low vertices, leaving all painted footprints unobstructed."""
        if not self.ci:
            return
        land = [(key,v) for key,zone in self.terrain.items() for v in zone['vertices']]
        for level in (self.high,self.low):
            for key,v in land:
                if v[2]!=level:
                    continue
                dot = self.xy(v)
                x,y = dot
                text = f'{level:.2f} m'
                width = _width(text,13,False)+8
                for dx,dy in ((15,-15),(-15,-15),(15,15),(-15,15),(15,0),(-15,0),
                              (6,36),(-6,36),(6,-36),(-6,-36),(22,48),(-22,48),
                              (-27,-36),(27,36)):
                    pin = x+dx,y+dy
                    start = pin[0] + (2 if dx>0 else -2-width)
                    top = pin[1]-9.5
                    rect = (start,top,start+width,top+19)
                    if not self._clear(_pad(rect,1.)) or not self._clear(_pad(_bounds((dot,pin)),3),key):
                        continue
                    p=self.p
                    p.line([dot,pin],WHITE,3.,6)
                    p.line([dot,pin],DARK,1.1,6)
                    p.circle(x,y,3.35,WHITE,DARK,1.1,6)
                    p.circle(x,y,1.35,DARK,g=6)
                    p.r(start,top,width,19,WHITE,g=6)
                    self.w(start+4,top+14,text,13,DARK,False,limit=width)
                    self._reserve(rect,2)
                    self.obstacles.add(_pad(_bounds((dot,pin)),3.))
                    self.spots.append((key,level,dot))
                    break
                if self.spots and self.spots[-1][1]==level:
                    break

    def notes(self):
        p = self.p
        used = set()
        candidates = sorted(self.contours,key=lambda q:-math.dist(*q[1]))
        for key,line,level,fill in candidates:
            if key in used or len(used)>=9:
                continue
            text = f'{level:g}'
            width = _width(text,13)+8
            for f in (.5,.33,.67,.19,.81):
                x,y = _lerp(*line,f)
                box = (x-width/2,y-9,x+width/2,y+9)
                if not self._clear(_pad(box,3),key):
                    continue
                if any(_cuts(e,_pad(box,2))for e in _edges(self.rings[key])):
                    continue
                p.r(box[0],box[1],width,18,_mix(fill,WHITE,.23),g=6)
                self.w(x,y+4.2,text,13,DARK,True,'middle')
                self._reserve(box,5)
                self.heights.append((key,level,(x,y)))
                used.add(key)
                break
        used.clear()
        for key,tri,down,grade in sorted(self.slopes,key=lambda q:-q[3]):
            if key in used or len(used)>=12 or grade<1.e-5:
                continue
            a,b,c = tri
            for s,t in ((.33,.5),(.48,.33),(.24,.72),(.61,.5),(.23,.28),(.16,.5),(.37,.72)):
                center = _lerp(_lerp(a,b,t),c,s)
                x,y = center
                lim = (x-13,y-13,x+13,y+13)
                if not _triangle_contains(tri,lim) or not self._clear(_pad(lim,2),key):
                    continue
                _arrow(p,center,down,23,DARK)
                self.obstacles.add(_pad(lim,4))
                self.arrows.append((key,center,down))
                used.add(key)
                break

    def cut(self):
        p = self.p
        p.line(self.ends,WHITE,4.1,6)
        _dash(p,*self.ends,CUT,1.85,10,4)
        for center,pt,letter in zip(self.ends,(self.a,self.b),('A','A′')):
            p.circle(*pt,3.4,WHITE,CUT,1.6,6)
            p.circle(*center,13,CUT,WHITE,1.7,6)
            self.w(*_at(center,(0,1),5.2),letter,15,WHITE,True,'middle')
        p.r(self.chart[0],self.chart[1],self.chart[2]-self.chart[0],self.chart[3]-self.chart[1],
            None,RULE,.95,6)

    def legend_items(self):
        p, w, t = self.p,self.w,self.t
        l,top,r,b = self.legend
        x0,y0,width,height = self.box
        x,r = l+6,r-6
        # A positive model axis is always available. Do not infer true north.
        center = (x+38,top+42)
        cx,cy = center
        p.circle(cx,cy,23,None,'#9ab2a3',.85,6)
        for i in range(12):
            angle = i*math.pi/6
            v = math.cos(angle),math.sin(angle)
            p.line([_at(center,v,20 if i%3 else 17),_at(center,v,25)],INK,.75,6)
        p.poly([(cx,cy-29),(cx-7.8,cy+12),(cx,cy+6)],INK,g=6)
        p.poly([(cx,cy-29),(cx+7.8,cy+12),(cx,cy+6)],GREEN,g=6)
        p.circle(cx,cy,2.,WHITE,g=6)
        w(cx+38,cy+5,'+Y',18,INK,True)
        p.line([(x,top+82),(r,top+82)],RULE,1.,6)
        w(x,top+108,t('地形高程','Elevation')+'  /  m',15,INK,True,limit=r-x)
        lo,hi = self.low,self.high
        base = b-244
        start,end = top+126,base-11
        if self.ci:
            stops = 56
            for i in range(stops):
                p.r(x,start+(end-start)*i/stops,19,(end-start)/stops+.27,
                    _tint(1-(i+.5)/stops),g=6)
            p.r(x,start,19,end-start,None,'#99afa1',.8,6)
            values = [hi,lo]
            div = _nice(self.span/3.)
            for i in range(math.ceil(lo/div),math.floor(hi/div)+1):
                z = div*i
                if min(abs(z-q)for q in values)*(end-start)/self.span>=22:
                    values.append(z)
            for z in values:
                a = start+(end-start)*(hi-z)/self.span
                p.line([(x+16,a),(x+25,a)],DARK,.95,6)
                name = f'{z:.2f}' if z in (hi,lo) else f'{z:g}'
                w(x+32,a+4.7,name,14,INK if z in (hi,lo) else MUTED,z in (hi,lo),limit=r-x-32)
        else:
            w(x,start+23,t('无地形','No terrain') if lo is None else f'{lo:.2f} m',15,MUTED,True,limit=r-x)
        if self.ci:
            w(x,base+23,t('等高距 ','Interval ')+f'{self.ci:g} m',14,INK,True,limit=r-x)
            p.line([(x,base+46),(x+24,base+46)],'#4d7e68',1.25,6)
            for q in (5,13,21):
                p.line([(x+q,base+46),(x+q,base+49)],'#4d7e68',1.,6)
            w(x+33,base+51,t('计曲线 ','Index ')+f'{self.ci*5:g} m',13,MUTED,False,limit=r-x-33)
        if self.arrows:
            _arrow(p,(x+12,base+74),(.86,.51),22,DARK)
            w(x+33,base+79,t('局部坡向','Downslope'),13,MUTED,False,limit=r-x-33)
        p.line([(x,base+101),(r,base+101)],RULE,1.,6)
        w(x,base+127,t('透水改造','Depaving'),15,INK,True,limit=r-x)
        count = 22
        for i in range(count):
            p.r(x+i*(r-x)/count,base+139,(r-x)/count+.15,17,
                _mix('#ffd99a',ORANGE,(i+.5)/count),g=6)
        for line in _hatch_segments([[(x,base+139),(r,base+139),(r,base+156),(x,base+156)]],9.6):
            p.line(line,'#ffebc4',.87,6)
        w(x,base+177,t('不透明度','Opacity'),13,MUTED,False,limit=65)
        w(r,base+177,t('低 → 高','Low–high'),13,MUTED,False,'end',68)
        p.r(x,base+202,23,17,None,INK,2.5,6)
        w(x+33,base+216,t('选区 ','Focus ')+self.names[self.key],14,INK,True,limit=r-x-33)
        # The bar stays proportional to model metres on every page size.
        x,y = x0+8,y0+height-18
        m = _nice(175/self.k)
        length = m*self.k
        p.r(x,y-8,length,8,INK,g=6)
        p.r(x+length*.5,y-8,length*.5,8,GREEN,g=6)
        for dx in (0,length*.5,length):
            p.line([(x+dx,y-11),(x+dx,y+1)],INK,.85,6)
        w(x+length+12,y+1,f'{m:g} m',14,INK,True,limit=89)
        w(x0+width*.308,y+1,t('网格 ','Grid ')+f'{self.pitch:g} m',14,MUTED,False,limit=129)
        sx = x0+width*.51
        _dash(p,(sx,y-4),(sx+54,y-4),CUT,1.9,9,3.4)
        w(sx+67,y+1,t('剖线','Section')+'   A — A′',14,CUT,True,limit=143)
        total,count = len(self.rings),len(self.labels)
        text = t(f'汇水分区  {total}',f'{total} catchments') if total==count else t(f'已标分区  {count} / {total}',f'Labels  {count} / {total}')
        w(x0+width-6,y+1,text,14,INK,True,'end',min(174,width*.2))

    def draw(self):
        self.grid()
        self.relief()
        self.footprint()
        self.label()
        self.spot_levels()
        self.notes()
        self.cut()
        self.legend_items()
        return dict(scale=self.k,labels=self.labels,names=self.names,contours=self.ci,contour_labels=self.heights,
                    arrows=self.arrows,spots=self.spots,a=self.a,b=self.b,section_marks=self.ends,
                    plot=self.chart,legend=self.legend,caption_boxes=self.caption_boxes)


def render(p,paint,zone_id,section,box,lang='zh'):
    """Draw within box=(x,y,width,height). Return registration/label QA geometry."""
    return _Plan(p,paint,zone_id,section,box,lang).draw()

