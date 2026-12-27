"""A single model TIN, projected into a landscape presentation drawing.
All displayed elevations refer to original ground in the model's own datum.
"""
from __future__ import annotations
import math
from math import cos,sin,hypot,dist,isfinite,radians,log10,floor,ceil,fsum,tau
from random import Random

PAPER='#fbfaf5'
INK='#083f40'
ORANGE='#c85024'
JADE='#00877c'
DIM='#47645d'
WIDTH,HEIGHT=732.,526.
_METHOD='Orthographic TIN, linear elevation bands and a ground-draped garden outline'
_MESH='地面与花园不匹配，请核对同一分区和原始高程 / Check the original ground, footprint and parcel registration'

def _ok(test):
    if not test:raise ValueError(_MESH)

def _mix(a,b,k):
    k=min(1.,max(0.,k))
    return '#'+''.join('%02x'%round(int(a[i:i+2],16)*(1-k)+int(b[i:i+2],16)*k) for i in (1,3,5))

def _color(k):
    stops=['#86bcae','#a7cab0','#c1d6ad','#d6deaf','#eadeac','#f1d399','#eeb178']
    p=min(len(stops)-1,max(0,k*(len(stops)-1)))
    i=min(len(stops)-2,int(p))
    return _mix(stops[i],stops[i+1],p-i)

def _edges(q):
    for i,p in enumerate(q):yield p,q[(i+1)%len(q)]

def _area(poly):
    p=poly[0]
    return .5*fsum(_det(p,a,b)for a,b in zip(poly[1:],poly[2:]))

def _det(p,a,b):return (a[0]-p[0])*(b[1]-p[1])-(a[1]-p[1])*(b[0]-p[0])

def _at(p,q,t):return tuple(a+(b-a)*t for a,b in zip(p,q))

def _plus(p,dx,dy):return p[0]+dx,p[1]+dy

def _clip(poly,side):
    if not poly:return []
    a=poly[-1];s=side(a);out=[]
    for b in poly:
        t=side(b)
        if s*t<0.:out.append(_at(a,b,s/(s-t)))
        if t>=0.:out.append(b)
        a=b;s=t
    return out

def _piece(triangles,outline):
    # Clip the original tilted triangles, interpolating Z on the intersected edges.
    # Do not triangulate a nonplanar garden as a single horizontal patch.
    _ok(3<=len(outline)<=256)
    area=_area(outline);_ok(abs(area)>1.e-9)
    ring=outline if area>0 else outline[::-1]
    _ok(all(_det(a,b,p)>=-1.e-7 for a,b in _edges(ring)for p in ring))
    cuts=[];surface=0.
    x0,y0=map(min,zip(*ring));x1,y1=map(max,zip(*ring))
    for tri in triangles:
        if all(p[0]<x0 for p in tri)or all(p[0]>x1 for p in tri)or all(p[1]<y0 for p in tri)or all(p[1]>y1 for p in tri):continue
        p=tri
        for a,b in _edges(ring):
            p=_clip(p,lambda v:_det(a,b,v))
            if len(p)<3:break
        if len(p)<3:continue
        value=abs(_area(p))
        if value<=1.e-11:continue
        if _area(p)<0:p=p[::-1]
        cuts.append(p);surface+=value
    _ok(cuts and abs(surface-abs(area))<max(1.e-6,abs(area)*1.e-8))
    # Order the actual boundary intersections by edge, including gradient breaks.
    rim=[]
    for a,b in _edges(ring):
        d=dist(a,b);_ok(d>1.e-8)
        samples=[]
        for piece in cuts:
            for p in piece:
                if abs(_det(a,b,p))>d*1.e-7:continue
                s=((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/d
                if -1.e-7<=s<d-1.e-7:samples.append((s,p))
        _ok(samples and min(t for t,p in samples)<=1.e-7)
        prev=None
        for s,p in sorted(samples,key=lambda r:r[0]):
            if prev is None or s-prev>1.e-7:rim.append(p)
            else:_ok(abs(p[2]-rim[-1][2])<=1.e-6)
            prev=s
    return cuts,rim,surface

def _normal(t):
    a,b,c=t
    det=_det(a,b,c);_ok(abs(det)>1.e-12)
    return (((b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]))/det,
            ((b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2]))/det)

def _border(tris):
    keys=set();verts={}
    for t in tris:
        _ok(len(t)==3 and all(len(p)==3 and all(isfinite(v)for v in p)for p in t))
        for p in t:
            k=p[:2];_ok(verts.setdefault(k,p)==p)
        for a,b in _edges(t):
            _ok((a,b)not in keys)
            keys.add((a,b))
    edge=[(a,b)for a,b in keys if (b,a)not in keys]
    pair=dict(edge)
    _ok(pair and len(pair)==len(edge) and set(pair)==set(pair.values()))
    start=u=min(pair);out=[]
    while u in pair:out.append(u);u=pair.pop(u)
    _ok(u==start and not pair and _area(out)>0)
    return out

def _bounds(points):
    x,y=zip(*points)
    return min(x),min(y),max(x),max(y)

def _height(t,p):
    a,b,c=t
    den=_det(a,b,c)
    u=_det(a,p,c)/den;v=_det(a,b,p)/den
    if min(u,v,1.-u-v)<-1.e-8:return
    return a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])

def _check_path(line,tris):
    if not line:return []
    src=line['points']
    _ok(len(src)>=2 and all(b[0]>a[0]for a,b in zip(src,src[1:])))
    xyz=[(x,y,z)for s,z,x,y in src]
    _ok(dist(line['start'],xyz[0][:2])<1.e-6 and dist(line['end'],xyz[-1][:2])<1.e-6)
    # Profiles come from the verified ground handoff. Check endpoints and units.
    for p in (xyz[0],xyz[-1]):
        _ok(any(h is not None and abs(h-p[2])<1.e-6 for h in (_height(t,p)for t in tris)))
    return xyz

class _View:
    def __init__(self,border,triangles,heights,line):
        lx,ly,rx,ry=_bounds([p[:2]for p in border])
        self.cx=(rx+lx)/2;self.cy=(ry+ly)/2
        self.z0,self.z1=heights;span=self.z1-self.z0
        extent=max(rx-lx,ry-ly)
        base=.078*extent
        self.base=base
        targets=[1.,1.25,1.5,2.,2.5,3.,4.,5.,6.,8.,10.,12.,15.,18.,20.,25.,30.,40.,50.]
        ideal=max(1.,min(50.,.152*extent/span))if span>1.e-7 else 1.
        normals=[_normal(t)for t in triangles]
        best=None
        for deg in range(0,360,6):
            co=cos(radians(deg));si=sin(radians(deg))
            horizontal=lambda p:(p[0]-self.cx)*co+(p[1]-self.cy)*si
            away=lambda p:(p[1]-self.cy)*co-(p[0]-self.cx)*si
            section=[(horizontal(p),away(p),p[2]-self.z0)for p in border]
            x0=min(t[0]for t in section);x1=max(t[0]for t in section)
            worst=min(gy*co-gx*si for gx,gy in normals)
            for tilt in (22,25,28,31,34,38,44,52,65,79,86):
                ct=cos(radians(tilt));st=sin(radians(tilt))
                # Positive projected area everywhere. No concealed reversed triangles.
                cap=.76*st/(-worst*ct) if worst<0 else 1.e9
                if cap<1:continue
                e=min((k for k in targets if k<=cap),key=lambda k:abs(log10(k/ideal)))
                v0=min(-y*st-z*ct*e for _,y,z in section)
                v1=max(-y*st+base*ct for _,y,z in section)
                w=x1-x0;h=v1-v0
                k=min(680./w,358./h)
                ratio=(w*k/680)*(h*k/358)
                face_area=k*k*abs(_area([(x,-y*st-z*ct*e)for x,y,z in section]))
                # Prefer an open foreground, a clear transect and a broad landform.
                score=ratio*3+face_area/64000.-abs(tilt-29)*.021-abs(log10(e/ideal))
                vis=[(b-a,c-d)for (a,c,_),(b,d,_)in _edges(section)if b>a]
                prop=1.-max(x for x,y in vis)/w
                rake=min(.35,sum(min(abs(y*st),.35*x)for x,y in vis)/w)
                score+=3.8*(min(prop,.38)+rake*.84)
                if line:
                    dx=abs(horizontal(line[0])-horizontal(line[-1]))*k
                    dy=abs((away(line[0])-away(line[-1]))*st+(line[0][2]-line[-1][2])*ct*e)*k
                    score+=1.12*min(dx/98,1)+.46*min(hypot(dx,dy)/145,1)
                    score-=max(0,46-dx)/35
                if best is None or score>best[0]:
                    best=(score,deg,tilt,co,si,ct,st,e,k,x0,x1,v0,v1)
        if best is None:raise _Unsuitable()
        score,self.angle,self.tilt,self.co,self.si,self.ct,self.st,self.e,self.k,l,r,t,b=best
        self.ox=361.-(l+r)*.5*self.k
        self.oy=247.-(t+b)*.5*self.k
        self.normals=normals

    def at(self,p,base=False):
        x,y=p[0]-self.cx,p[1]-self.cy
        dz=-self.base if base else (p[2]-self.z0)*self.e
        return (self.ox+self.k*(x*self.co+y*self.si),
                self.oy-self.k*((y*self.co-x*self.si)*self.st+dz*self.ct))

class _Unsuitable(Exception):pass

def _between(points,t):
    ds=[dist(p,q)for p,q in zip(points,points[1:])]
    goal=t*fsum(ds)
    for a,b,d in zip(points,points[1:],ds):
        if d and goal<=d:return _at(a,b,goal/d)
        goal-=d
    return points[-1]

def _inside(pt,poly):
    x,y=pt
    return sum((a[1]>y)!=(b[1]>y)and x<a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1])for a,b in _edges(poly))%2==1

def _near(p,a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    t=((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y or 1.)
    return dist(p,_at(a,b,max(0.,min(t,1.))))

def _norm(p):
    d=hypot(*p)
    return p[0]/d,p[1]/d

def _zfmt(value,digits=3):
    return f'{value:.{digits}f}' if abs(value)<1.e5 else format(value,'.7g')

class _Land:
    def __init__(self,ground,en):
        import relief_tin
        self.g=ground;self.en=en;self.ops=[]
        self.rng=Random(711219)
        self.rel=m=ground['relief']
        self.low=m['min_z'];self.high=m['max_z'];self.levels=m['levels']
        self.zdigits=max(1,min(8,-floor(log10(m['interval_m']))))if m['interval_m']>0 else 3
        _ok(all(self.low<z<self.high for z in self.levels)and self.levels==sorted(set(self.levels)))
        tris=[]
        for row in ground['triangles']:
            _ok(len(row)==3)
            a,b,c=map(tuple,row)
            tris.append((a,b,c)if _det(a,b,c)>0 else(a,c,b))
        self.tris=tris;self.boundary=_border(tris)
        _ok(ground.get('units','m')=='m')
        relief_tin._match(relief_tin._simple([tuple(p)for p in ground['ring']]),
                          [p[:2]for p in self.boundary])
        _ok(abs(abs(_area(ground['ring']))-_area(self.boundary))<=max(.000001,abs(_area(self.boundary))*1.e-8))
        _ok(abs(min(v[2]for t in tris for v in t)-self.low)<1.e-7 and
            abs(max(v[2]for t in tris for v in t)-self.high)<1.e-7)
        self.line=_check_path(ground.get('line'),tris)
        if len(tris)*(len(ground['garden'])+sum(map(len,ground.get('others',[]))))>3600000:
            raise _Unsuitable()
        self.cuts,self.rim,self.area=_piece(tris,ground['garden'])
        if self.line:
            _ok(min(_near(self.line[-1][:2],a[:2],b[:2])for a,b in _edges(self.rim))<1.e-6)
        self.view=v=_View(self.boundary,tris,(self.low,self.high),self.line)
        self.outer=list(map(v.at,self.boundary))
        # For concave parcels the orientation of individual faces alone is not
        # a guarantee against distant overlaps. The projected rim must be simple.
        try:relief_tin._simple(self.outer)
        except ValueError:raise _Unsuitable() from None
        self.garden=list(map(v.at,self.rim))
        self.probe=list(map(v.at,self.line))
        self.contours=[]
        self.labels=[]
        self.halos=[]
        self.stops=stops=[self.low,*self.levels,self.high]
        self.inks=[_color((.5*(a+b)-self.low)/(self.high-self.low)if self.high>self.low else .48)
                    for a,b in zip(stops,stops[1:])]

    def tr(self,zh,en):return en if self.en else zh

    def poly(self,g,p,c,stroke=None,width=1.):
        if len(p)>=3:self.ops.append((g,'polygon',p,c,stroke,width))

    def line_to(self,g,p,c,width):
        if len(p)>=2:self.ops.append((g,'polyline',p,None,c,width))

    def disc(self,g,p,r,c,stroke=None,width=1.):
        self.ops.append((g,'circle',(*p,r),c,stroke,width))

    def rect(self,g,x,y,w,h,c):
        self.ops.append((g,'rect',(x,y,w,h),c,None,1.))

    def text(self,x,y,label,size,color=INK,bold=True,anchor='start',limit=None):
        from change_plate import _width
        if limit:
            size=min(size,limit*size/max(.1,_width(label,size,bold)))
        self.ops.append((7,'text',(x,y,label,size,bold,anchor),color,None,1.))

    def cast(self):
        v=self.view
        base=[v.at(p,True)for p in self.boundary]
        for a,b,c in [(14,17,'#f2f0e7'),(10,14,'#ebeade'),(7,11,'#e2e2d4'),(4,8,'#d6dbce'),(2,5,'#c6cfbf')]:
            self.poly(2,[_plus(p,a,b)for p in base],c)
        front=[]
        for p,q in _edges(self.boundary):
            a,b=v.at(p),v.at(q)
            if b[0]-a[0]<=1.e-7:continue
            front.append((v.at(p,True),v.at(q,True),a,b))
        front.sort(key=lambda f:f[0][1]+f[1][1])
        rnd=self.rng
        for u,v,a,b in front:
            if len(self.ops)>16000:raise _Unsuitable()
            dx=b[0]-a[0]
            def pos(s,t):return _at(_at(a,b,s),_at(u,v,s),t)
            face=_mix('#926049','#c99c70',.53+(v[1]-u[1])/max(.01,dx)*.87)
            dark=_mix(face,'#3f2b29',.64);bright=_mix(face,'#f7e0b5',.75)
            self.poly(2,[a,b,v,u],face,face,.52)
            if dx>3.:
                # A continuous tonal falloff, with uncalibrated grain only.
                # No geological strata, soil classification or excavation depth.
                n=26
                for i in range(n):
                    t=i/n;tt=(i+1)/n
                    c=_mix(face,dark,.52*((1-t)**9)+.35*t**2)
                    self.poly(2,[pos(0,t),pos(1,t),pos(1,tt),pos(0,tt)],c,c,.66)
                for _ in range(round(abs(_area([a,b,v,u]))/53)):
                    t=rnd.uniform(.055,.96);s=rnd.uniform(.01,.99)
                    c=_mix(face,rnd.choice((dark,dark,bright)),rnd.uniform(.31,.78))
                    p=pos(s,t)
                    if dx>25 and rnd.random()>.65:
                        w=rnd.uniform(.6,2.9)/dx
                        h=w*dx*rnd.uniform(.25,.55)/max(.01,pos(s,1)[1]-pos(s,0)[1])
                        fleck=[pos(max(0.,min(1.,s+w*i)),max(.01,min(.99,t+h*j)))
                               for i,j in ((-.85,.2),(-.25,-.7),(.48,-.88),(1.,.12),(.39,.55),(-.45,.82))]
                        self.poly(2,fleck,c)
                    else:self.disc(2,p,rnd.uniform(.21,.78),c)
                self.line_to(2,[pos(0,.979),pos(1,.979)],bright,.53)
                self.line_to(2,[pos(0,.025),pos(1,.025)],dark,1.)
            self.line_to(2,[a,u,v,b],'#6e503f',.82)
        self.poly(2,self.outer,'#c8d9bb')

    def surface(self):
        from bisect import bisect_right
        v=self.view;pieces=0;rnd=self.rng
        for tri,(gx,gy)in zip(self.tris,v.normals):
            heights=[p[2]for p in tri]
            first=bisect_right(self.levels,min(heights));last=bisect_right(self.levels,max(heights))
            dx=(gx*v.co+gy*v.si)*v.e;dy=(gy*v.co-gx*v.si)*v.e
            light=(.78+.51*dx-.36*dy)/math.sqrt(1+dx*dx+dy*dy)-.78
            for j in range(first,last+1):
                poly=tri
                if j:poly=_clip(poly,lambda p:p[2]-self.levels[j-1])
                if j<len(self.levels):poly=_clip(poly,lambda p:self.levels[j]-p[2])
                if len(poly)<3:continue
                proj=list(map(v.at,poly));a=abs(_area(proj))
                if a<1.e-9:continue
                c=_mix(self.inks[j],PAPER if light>0 else '#414f3d',min(abs(light)*.38,.16))
                self.poly(2,proj,c,c,.62)
                pieces+=1
                if pieces>22000:raise _Unsuitable()
            # Faint granular lithograph texture sampled inside each face.
            a,b,c=map(v.at,tri)
            for _ in range(round(abs(_det(a,b,c))/445)):
                f,g=rnd.random(),rnd.random()
                if f+g>1:f,g=1-f,1-g
                p=(a[0]+f*(b[0]-a[0])+g*(c[0]-a[0]),a[1]+f*(b[1]-a[1])+g*(c[1]-a[1]))
                tone=_mix(self.inks[first],rnd.choice((PAPER,'#566f48')),rnd.uniform(.16,.38))
                self.disc(2,p,rnd.uniform(.19,.63),tone)
        self.bands=pieces
        for c in self.rel['contours']:
            z=c['z'];points=[v.at((x,y,z))for x,y in c['xy']]
            major=round(z/self.rel['interval_m'])%2==0
            self.contours.append((z,points,major))
            self.line_to(2,[_plus(a,0,.76)for a in points],'#f3ead0',1.13 if major else .72)
            self.line_to(2,points,'#5b7658' if major else '#88966e',1.02 if major else .62)
        self.line_to(2,self.outer+self.outer[:1],'#455f4b',1.25)
        for a,b in _edges(self.outer):
            if b[0]>a[0]:
                self.line_to(2,[_plus(p,0,-.84)for p in (a,b)],'#f3e0b4',.86)

    def tuft(self,p,h,kind,seed):
        rnd=self.rng
        tones=[('#155947','#669039','#b7c66a'),('#144f44','#348269','#85bc89'),
               ('#375428','#8d9c43','#ebca65'),('#19554b','#408466','#8dab54')][kind]
        self.poly(3,[_plus(p,h*.31*cos(j*tau/11),h*.099*sin(j*tau/11))for j in range(11)],'#064f40')
        if seed:
            for j in range(2):
                e=_plus(p,h*(j-.5)*rnd.uniform(.11,.49),-h*rnd.uniform(1.,1.33))
                self.line_to(3,[p,_plus(_at(p,e,.54),rnd.uniform(-2.,1.),0),e],'#42592c',.72)
                if kind==1:
                    for k in range(6):
                        self.disc(3,_plus(e,1.38*cos(k*tau/6),sin(k*tau/6)),1.04,'#fff4c8')
                    self.disc(3,e,.85,'#da7630')
                else:
                    for k in range(4):
                        a=_plus(e,0,k*.89)
                        self.line_to(3,[a,_plus(a,(1 if k%2 else -1)*1.5,-1.9)],'#bc6b2d',1.)
        for j in range(11):
            sign=(j-5)/5
            tail=_plus(p,sign*h*.085,.28)
            u=h*rnd.uniform(.65,1.02)
            crown=_plus(tail,h*.53*sign,-u*(1.-.69*abs(sign)))
            bend=_plus(tail,sign*h*.13,-u)
            path=[_at(_at(tail,bend,t),_at(bend,crown,t),t)for t in (0,.23,.5,.72,1.)]
            thickness=h*(.039 if kind!=1 else .061)
            edge=[_plus(path[idx],thickness*(.85 if idx==1 else 1.),thickness*sign)for idx in (1,2,3)]
            c=_mix(tones[0],tones[1],rnd.random())
            self.poly(3,path+edge[::-1],c)
            if j%2:self.line_to(3,path,_mix(tones[1],tones[2],rnd.random()),.53)

    def plants(self):
        v=self.view;g=self.garden
        # Only the selected garden is a filled footprint. Every base follows the TIN.
        for ring in self.g.get('others',[]):
            _,rim,_=_piece(self.tris,ring)
            xy=list(map(v.at,rim));self.line_to(3,xy+xy[:1],'#568b72',1.1)
        self.line_to(3,g+g[:1],PAPER,4.)
        self.poly(3,g,'#238576','#075949',1.17)
        self.line_to(3,g+g[:1],JADE,.86)
        a,b,c,d=_bounds(g)
        amount=abs(_area(g))
        if amount<40:
            self.plant_count=0;return
        n=max(5,min(27,round(math.sqrt(amount)*.38)))
        h=max(5.,min(23.,math.sqrt(amount)*.43))
        rnd=Random(816);self.rng=rnd
        accepted=[]
        for i in range(n*90):
            if len(accepted)==n:break
            p=(rnd.uniform(a,c),rnd.uniform(b,d))
            if not _inside(p,g)or min(_near(p,r,s)for r,s in _edges(g))<h*.09:continue
            if any(dist(p,q)<h*(.41 if i<30*n else .31)for q in accepted):continue
            if self.probe and min(_near(p,u,w)for u,w in zip(self.probe,self.probe[1:]))<8:continue
            accepted.append(p)
        for i,p in enumerate(sorted(accepted,key=lambda a:a[1])):
            self.tuft(p,min((p[1]-58)/1.4,h*rnd.uniform(.57,.98)),i%4,i%3==1)
        self.plant_count=len(accepted)
        for p,q in _edges(g):
            if p[0]<q[0]:
                self.line_to(3,[p,q],'#0b5f4b',1.25)
                self.line_to(3,[_plus(p,0,.79),_plus(q,0,.79)],'#dbe193',.68)

    def route(self):
        if not self.probe:return
        probes=self.probe
        a,b=probes[0],probes[-1]
        left_first=a[0]<b[0]
        for i,(p,tag,c,title)in enumerate(((a,'A',ORANGE,self.tr('观察点','Ground probe')),
                                            (b,'B',INK,self.tr('花园边缘','Garden edge')))):
            left=left_first if i==0 else not left_first
            value=self.line[0 if i==0 else -1][2]
            corner=(min(159.,max(36.,p[0]-20))if left else max(573.,min(696.,p[0]+20)),56.)
            u,y=corner
            elbow=(_at(corner,p,.77)[0],max(y+5,p[1]-37.))
            if tag=='B' and p[1]>110:
                # Keep the garden visible where the edge callout exits the plot.
                candidates=[(p[0]+dx,p[1]-43)for dx in (0,-14,14,-32,32)
                            if 20<=p[0]+dx<=712]
                def penalty(q):
                    return sum(_inside(_at(p,q,t),self.garden)for t in (.1,.22,.34,.5,.75))
                elbow=min(candidates,key=penalty)
            lead=[p,elbow,corner,(20. if left else 712.,y)]
            self.line_to(4,lead,PAPER,3.46)
            self.line_to(4,lead,c,1.04)
            self.halos.extend(zip(lead,lead[1:]))
            tx=20 if left else 712
            align='start' if left else 'end'
            self.text(tx,21,tag+'   '+title,15.75,c,True,align,165)
            self.text(tx,45,'Z  '+_zfmt(value)+' m',18.5,INK,True,align,174)
        self.line_to(4,probes,PAPER,5.7)
        self.line_to(4,probes,ORANGE,2.77)
        self.halos.extend(zip(probes,probes[1:]))
        for p,tag,c in ((a,'A',ORANGE),(b,'B',INK)):
            if dist(a,b)>33:
                self.disc(4,p,10.7,c,PAPER,1.88)
                self.text(p[0],p[1]+4.95,tag,13.8,PAPER,True,'middle')
            else:
                self.disc(4,p,min(4.,dist(a,b)*.35),c,PAPER,1.1)

    def contour_labels(self):
        from change_plate import _width
        occupied=list(self.garden)
        holes=self.halos+list(_edges(self.garden))+list(_edges(self.outer))
        placed=[]
        # Put small numerical annotations directly on genuine contour lines.
        for z,path,major in self.contours:
            if not major or len(placed)>=6:continue
            name=_zfmt(z,self.zdigits)
            w=_width(name,11.8,True)+7
            if w>72:continue
            if sum(dist(a,b)for a,b in zip(path,path[1:]))<w*1.7:continue
            for t in (.21,.72,.49,.29,.82,.39,.62):
                point=_between(path,t);x,y=point
                if y<90 or y>404:continue
                if not _inside(point,self.outer)or _inside(point,self.garden):continue
                if any(dist(point,p)<max(76,w*1.62)for p in placed):continue
                if any(dist(point,p)<47 for p in occupied):continue
                if any(_near(point,p,q)<w*.57+6 for p,q in holes):continue
                hue=_mix(_color((z-self.low)/(self.high-self.low)),PAPER,.6)
                self.rect(4,x-w/2,y-7.6,w,15.2,hue)
                self.text(x,y+4.31,name,11.8,'#405a43',True,'middle')
                placed.append(point);self.labels.append(z)
                break

    def legend(self):
        m=self.rel;v=self.view
        self.text(20,465,self.tr('原地面标高  /  m','Ground elevation  /  m'),14.,INK,True,'start',180)
        for col,a,b in zip(self.inks,self.stops,self.stops[1:]):
            f=lambda z:174.*(z-self.low)/(self.high-self.low)
            x0,x1=(f(a),f(b)) if self.high>self.low else (0.,174.)
            self.rect(4,20+x0,473,x1-x0+.05,8,col)
        digits=max(2,self.zdigits)
        if m['flat']:
            self.text(107,501,_zfmt(self.low,3),13.8,DIM,False,'middle',165.)
        else:
            self.text(20,502,_zfmt(self.low,digits),13.8,DIM,False,limit=80)
            self.text(194,502,_zfmt(self.high,digits),13.8,DIM,False,'end',80)
        self.disc(4,(231,461),5.3,JADE)
        self.text(245,467,self.tr('雨水花园','Rain garden')+f'   {self.area:,.2f} m²',16.,INK,True,limit=221)
        self.text(224,492,self.tr('点植为意向，切块底面仅作示意。','Concept planting and schematic base.'),12.2,DIM,False,limit=229)
        self.text(475,467,self.tr('垂向','Vertical')+f'   ×{v.e:g}',15.2,INK,True,limit=140)
        msg=self.tr('地面等高','Flat ground') if m['flat'] else self.tr('等高距  ','Interval  ')+f"{m['interval_m']:g} m"
        self.text(475,492,msg,13.6,DIM,False,limit=135)
        # A model axis, never a claim about geodetic north.
        dx,dy=_norm((v.si,-v.co*v.st));base=(664.,480.)
        tail=_plus(base,-15*dx,-15*dy);head=_plus(base,11*dx,11*dy)
        self.line_to(4,[tail,head],INK,1.1)
        crown=_plus(base,4*dx,4*dy)
        self.poly(4,[head,_plus(crown,-3.7*dy,3.7*dx),_plus(crown,3.7*dy,-3.7*dx)],INK)
        self.disc(4,tail,2.06,PAPER,INK,.95)
        self.text(664+27*dx,484+25*dy,'+Y',13.5,INK,True,'middle')

    def output(self,sheet,x,y,w,h):
        k=min(w/WIDTH,h/HEIGHT)
        ox=x+(w-WIDTH*k)*.5;oy=y+(h-HEIGHT*k)*.5
        def xy(p):return ox+k*p[0],oy+k*p[1]
        for g,kind,p,c,color,sw in self.ops:
            if kind=='text':sheet.text(*xy(p),p[2],p[3]*k,c,p[4],p[5],g=7)
            elif kind=='rect':sheet.r(*xy(p),p[2]*k,p[3]*k,c,g=g)
            elif kind=='circle':sheet.circle(*xy(p),p[2]*k,c,color,sw*k,g=g)
            elif kind=='polygon':sheet.poly([xy(a)for a in p],c,color,sw*k,g=g)
            else:sheet.line([xy(a)for a in p],color,sw*k,g=g)
        v=self.view
        return dict(drawn=True,method=_METHOD,exaggeration=v.e,azimuth_deg=(180-v.angle)%360,
                    elevation_deg=v.tilt,interval_m=self.rel['interval_m'],min_z=self.low,max_z=self.high,
                    garden_m2=self.area,triangles=len(self.tris),bands=self.bands,curves=len(self.contours),
                    labelled_z=self.labels,probe=bool(self.probe),planting='illustrative',base='schematic',
                    caption=self.tr('原地面三角网正交投影，花园边界贴地。','Orthographic terrain with a surface-draped garden boundary.'))

def draw(sheet,ground,x,y,width,height,en=False):
    """A transparent, vector-only drawing. Azimuth is clockwise from site +Y to the viewer."""
    skip=lambda why:dict(drawn=False,exaggeration=None,method=why)
    if not ground or not ground.get('triangles') or not ground.get('relief'):return skip('no-terrain')
    _ok(width>0 and height>0)
    if len(ground['triangles'])>20000:return skip('dense-mesh')
    try:
        land=_Land(ground,en)
        land.cast();land.surface();land.plants();land.route();land.contour_labels();land.legend()
    except _Unsuitable:return skip('projection-limit')
    return land.output(sheet,x,y,width,height)
